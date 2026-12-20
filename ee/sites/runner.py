"""Runs one CMS process per site: starts it with only its own settings, asks how it is, starts it again when it dies, and
stops it cleanly. A site never inherits this process's environment: on a host that gives a database address to every
process (Railway's MYSQL_URL), all sites would otherwise share one database.
"""
import collections
import http.client
import json
import os
import pathlib
import socket
import subprocess
import sys
import threading
import time

PASS = ('PATH', 'HOME', 'USER', 'USERPROFILE', 'LANG', 'LANGUAGE', 'TZ', 'TMPDIR', 'TEMP', 'TMP', 'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATHEXT',
        'APPDATA', 'LOCALAPPDATA', 'SSL_CERT_FILE', 'SSL_CERT_DIR', 'HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY', 'CMS_ALLOW_FILES')
START_SECONDS = 180                     # a site that has not answered by then did not start
STOP_SECONDS = 60                       # what a publish or another job gets to finish
LOG_BYTES = 2 * 1024 * 1024
# Ctrl+C in the terminal reaches only the control panel, which then stops its sites properly.
APART = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}


def environment(**more):
    env = {k: v for k, v in os.environ.items() if k.upper() in PASS or k.upper().startswith('LC_')}
    return {**env, 'PYTHONUNBUFFERED': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONIOENCODING': 'utf-8', **more}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def ask(port, token, timeout=5):
    """The site's own report (server.py, get_panel_status), or None when it does not answer as this site."""
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        c.request('GET', '/admin/api/panel/status', headers={'X-CMS-Panel': token, 'Host': '127.0.0.1'})
        r = c.getresponse()
        data = json.loads(r.read())
        return data if r.status == 200 else {'starting': True} if data.get('starting') else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        c.close()


def tell(port, token, route, body, seconds=30):
    """Something only we may ask of a site: route is panel/enter, panel/leave or panel/tool (server.py). Returns its answer."""
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=seconds)
    try:
        c.request('POST', '/admin/api/' + route, json.dumps(body), {'X-CMS-Panel': token, 'X-CMS': '1', 'Host': '127.0.0.1', 'Content-Type': 'application/json'})
        r = c.getresponse()
        data = json.loads(r.read())
    except (OSError, ValueError, http.client.HTTPException):
        raise Failed('The site did not answer. Try again in a moment.')
    finally:
        c.close()
    if r.status == 404:
        raise Failed('This site runs an older version. Update it first.')
    if r.status != 200:
        raise Failed(str(data.get('error') or 'The site did not answer'))
    return data


class Failed(Exception):
    """The site did not start. The message is for the Sites screen."""


class Process:
    """One running CMS."""

    def __init__(self, code, home, env, log, args=()):
        self.port, self.token, self.log_path = free_port(), env['CMS_PANEL_TOKEN'], pathlib.Path(log)
        self.tail = collections.deque(maxlen=60)
        self.started = time.time()
        self.proc = subprocess.Popen([sys.executable, str(pathlib.Path(code) / 'server.py'), '--port', str(self.port), '--no-browser', *args],
                                     cwd=str(home), **APART, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        self.reader = threading.Thread(target=self._keep_log, daemon=True, name=f'log-{self.port}')
        self.reader.start()

    def _keep_log(self):
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.log_path, 'ab')
        for line in self.proc.stdout:
            self.tail.append(line.decode('utf-8', 'replace').rstrip())
            if f.tell() > LOG_BYTES:
                f.close()
                os.replace(self.log_path, self.log_path.with_name(self.log_path.name + '.1'))
                f = open(self.log_path, 'ab')
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ').encode() + line)
            f.flush()
        f.close()

    def alive(self):
        return self.proc.poll() is None

    def wait_ready(self, seconds=START_SECONDS):
        until = time.time() + seconds
        while time.time() < until:
            if not self.alive():
                self.reader.join(2)
                raise Failed('It stopped while starting. ' + self.reason())
            st = ask(self.port, self.token)
            if st and not st.get('starting'):
                if st.get('error'):
                    raise Failed('It started with an error: ' + st['error'])
                return st
            time.sleep(.1)
        raise Failed(f'It did not answer within {seconds} seconds. ' + self.reason())

    def reason(self):
        lines = [x for x in self.tail if x.strip() and not x.startswith(('GET ', 'POST '))]
        return ('The last line of its log: ' + lines[-1][:300]) if lines else 'Its log is empty.'

    def stop(self, seconds=STOP_SECONDS):
        """Closing its input asks it to stop (server.py, watch_stop); it finishes what runs first."""
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        for end in (self.proc.terminate, self.proc.kill):
            try:
                self.proc.wait(seconds)
                break
            except subprocess.TimeoutExpired:
                end()
                seconds = 10
        self.proc.wait(10)
        self.reader.join(5)


def wait_gone(port, token, seconds=STOP_SECONDS + 15):
    """An earlier process of this site (the panel was killed) may still be finishing: two at once would write over each other."""
    until = time.time() + seconds
    while port and ask(port, token, 2):
        if time.time() > until:
            raise Failed(f'An earlier process of this site is still running on port {port}. Stop it, then start the site again.')
        time.sleep(.2)


class Runner:
    """Keeps the sites that should run running. `launch(site_id)` gives (code folder, home, environment, log file, arguments)."""

    def __init__(self, launch, earlier, on_port, on_status):
        self.launch, self.earlier, self.on_port, self.on_status = launch, earlier, on_port, on_status
        self.procs, self.info, self.locks = {}, {}, collections.defaultdict(threading.RLock)
        self.wanted, self.guard, self.ending = set(), threading.Lock(), threading.Event()
        threading.Thread(target=self._watch, daemon=True, name='watch').start()

    def lock(self, sid):
        """One thing at a time per site: start, stop, update, back up."""
        with self.guard:
            return self.locks[sid]

    def _info(self, sid, **values):
        self.info[sid] = {**self.info.get(sid, {'state': 'stopped', 'error': '', 'fails': 0, 'retry': 0}), **values}

    def start(self, sid, code=None):
        """Start the site and wait until it is ready. code: try this version instead of its own."""
        with self.lock(sid):
            self.wanted.add(sid)
            if sid in self.procs and self.procs[sid].alive():
                return self.procs[sid].wait_ready()
            self._info(sid, state='starting', error='')
            p = None
            try:
                wait_gone(*self.earlier(sid))
                folder, home, env, log, args = self.launch(sid, code)
                p = self.procs[sid] = Process(folder, home, env, log, args)
                self.on_port(sid, p.port)
                st = p.wait_ready()
                self._info(sid, state='running', error='', retry=0)
                self.on_status(sid, st)
                return st
            except Exception as e:
                if p:
                    self.procs.pop(sid, None)
                    p.stop(1)
                fails = self.info[sid]['fails'] + 1
                self._info(sid, state='problem', error=str(e), fails=fails, retry=time.time() + min(300, 2 ** fails))
                raise e if isinstance(e, Failed) else Failed(str(e))

    def stop(self, sid):
        self.wanted.discard(sid)                 # before the lock: the watcher must not start it again
        with self.lock(sid):
            self.wanted.discard(sid)
            p = self.procs.get(sid)
            self._info(sid, state='stopping' if p else 'stopped', error='', fails=0)
            if p:
                p.stop()
                self.procs.pop(sid, None)
                self.on_port(sid, 0)             # surely gone: nothing to wait for at the next start
            self._info(sid, state='stopped')

    def port(self, sid):
        p = self.procs.get(sid)
        return p.port if p and p.alive() and self.info.get(sid, {}).get('state') == 'running' else None

    def state(self, sid):
        return self.info.get(sid, {'state': 'stopped', 'error': '', 'fails': 0, 'retry': 0})

    def start_all(self, sids, at_once=4):
        sids = collections.deque(sids)
        self.wanted.update(sids)

        def work():
            while sids and not self.ending.is_set():
                try:
                    self.start(sids.popleft())
                except (Failed, IndexError):
                    pass                         # shown in the Sites screen, and tried again by the watcher
        for _ in range(min(at_once, len(sids))):
            threading.Thread(target=work, daemon=True).start()

    def stop_all(self):
        self.ending.set()
        threads = [threading.Thread(target=self.stop, args=(sid,)) for sid in list(self.procs)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    def _watch(self):
        """Every second: a site that died starts again, sooner the first time than after many failures. Every 10 seconds a
        running site is asked for its domains and state."""
        asked = collections.defaultdict(float)
        while not self.ending.wait(1):
            for sid in list(self.wanted):
                lock, info = self.lock(sid), self.state(sid)
                if not lock.acquire(blocking=False):
                    continue                     # being started, stopped or updated
                try:
                    p = self.procs.get(sid)
                    if sid not in self.wanted:
                        continue
                    if p and p.alive():
                        if time.time() - asked[sid] >= 10:
                            asked[sid] = time.time()
                            threading.Thread(target=self._check, args=(sid, p), daemon=True).start()
                        if info['fails'] and time.time() - p.started > 60:
                            self._info(sid, fails=0)
                        continue
                    if p:
                        self.procs.pop(sid, None)
                        self._info(sid, state='problem', error='It stopped by itself. ' + p.reason())
                    if time.time() >= self.state(sid)['retry'] and self.state(sid)['state'] == 'problem':
                        self._info(sid, state='starting')
                        threading.Thread(target=self._again, args=(sid,), daemon=True).start()
                finally:
                    lock.release()

    def _again(self, sid):
        try:
            with self.lock(sid):
                if sid in self.wanted and not self.ending.is_set():
                    self.start(sid)
        except Failed:
            pass

    def _check(self, sid, p):
        st = ask(p.port, p.token, 10)
        if st and not st.get('starting') and self.procs.get(sid) is p:
            self.on_status(sid, st)
