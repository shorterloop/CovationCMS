"""The Sites control panel (ee/sites), from the outside: sites kept apart, stopped, broken, copied, backed up, updated and
deleted. With files always; with MySQL too when CMS_TEST_MYSQL is host:port,user,password of a server it may use.
"""
import http.client
import http.server
import json
import os
import pathlib
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile

CMS = pathlib.Path(__file__).resolve().parent.parent
PASSWORD = secrets.token_urlsafe(18)
ME = 'boss@example.com'
MYSQL = os.environ.get('CMS_TEST_MYSQL', '')


class Router(unittest.TestCase):
    def test_a_header_stays_on_one_line(self):
        for p in (str(CMS), str(CMS / 'ee' / 'sites')):
            sys.path.insert(0, p)
            self.addCleanup(sys.path.remove, p)
        import router

        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.wfile.write(b'HTTP/1.0 200 OK\r\nX-Note: one\r\n Set-Cookie: not=mine\r\nContent-Length: 2\r\n\r\nok')

        class Front(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                router.forward(self, site.server_port)

            def log_message(self, *a):
                pass

        servers = site, front = [http.server.HTTPServer(('127.0.0.1', 0), x) for x in (Site, Front)]
        for s in servers:
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
        with socket.create_connection(('127.0.0.1', front.server_port), 10) as c:
            c.sendall(b'GET / HTTP/1.0\r\nHost: a\r\n\r\n')
            raw = b''.join(iter(lambda: c.recv(9999), b''))
        self.assertIn(b'\r\nX-Note: one Set-Cookie: not=mine\r\n', raw)
        self.assertTrue(raw.endswith(b'\r\n\r\nok'), raw)


class Panel:
    """A control panel of its own, and someone who uses it."""

    def __init__(self, code, home, files):
        self.code, self.home, self.files, self.cookie = code, home, files, ''
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.port = s.getsockname()[1]
        self.start()

    def start(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('CMS_', 'MYSQL', 'DATABASE_URL', 'DOCS_', 'RAILWAY_'))}
        env.update({'MYSQL_URL': 'mysql://wrong:wrong@127.0.0.1:1/shared', 'PYTHONDONTWRITEBYTECODE': '1'})   # must not reach a site
        if self.files:
            env['CMS_ALLOW_FILES'] = '1'
        self.log = open(self.home.parent / 'panel.log', 'a')
        self.proc = subprocess.Popen([sys.executable, str(self.code / 'ee' / 'sites' / 'panel.py'), '--home', str(self.home), '--port', str(self.port)],
                                     stdout=self.log, stderr=self.log, env=env)
        self.until(lambda: self.ask('GET', '/admin/api/state')[0] == 200, 'the control panel did not start')

    def kill(self):
        self.proc.kill()
        self.proc.wait()
        self.log.close()

    def until(self, check, what, seconds=60):
        end = time.time() + seconds
        while time.time() < end:
            try:
                r = check()
                if r:
                    return r
            except OSError:
                pass
            time.sleep(.1)
        raise AssertionError(what + '\n' + (self.home.parent / 'panel.log').read_text()[-3000:])

    def ask(self, method, path, body=None, host='localhost', cookie='', **headers):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=60)
        try:
            data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
            c.request(method, path, data, {'Host': f'{host}:{self.port}', 'X-CMS': '1', 'Cookie': cookie, **{k.replace('_', '-'): v for k, v in headers.items()}})
            r = c.getresponse()
            raw = r.read()
            self.headers = r.headers
            return r.status, raw
        finally:
            c.close()

    def api(self, route, body=None, ok=200):
        s, raw = self.ask('POST' if body is not None else 'GET', '/admin/api/' + route, body, cookie=self.cookie)
        if self.headers.get('Set-Cookie'):
            self.cookie = self.headers['Set-Cookie'].split(';')[0]
        assert s == ok, (route, s, raw[:500])
        return json.loads(raw)

    def do(self, route, body, fails=False):
        """Something that runs in the background: waits for it. Returns its result, or its error when it should fail."""
        job = self.api(route, body)['job']
        j = self.until(lambda: (lambda x: x if x['state'] != 'running' else None)(self.api('job?id=' + job)), route + ' took too long', 180)
        assert (j['state'] == 'failed') == fails, (route, j)
        return j['error'] if fails else j['result']

    def site(self, sid):
        return self.api(f'site?id={sid}')

    def slug(self, sid):
        return re.match(r'http://([^.]+)\.', self.site(sid)['address'])[1]

    def create(self, name):
        sid = self.do('sites/create', {'name': name})['id']
        return Site(self, sid).own(name)


class Site:
    def __init__(self, panel, sid, cookie=''):
        self.panel, self.id, self.cookie = panel, sid, cookie
        self.host = panel.slug(sid) + '.localhost'
        self.folder = panel.home / 'sites' / panel.slug(sid)

    def own(self, name):
        """The first account, made with the setup link."""
        link = self.panel.site(self.id)['setup']
        code = link.split('#setup=')[1]
        self.email = re.sub('[^a-z]', '', name.lower()) + '@example.com'
        who = {'email': self.email, 'password': PASSWORD, 'siteName': name, 'language': 'en'}
        assert self.raw('POST', '/admin/api/setup/admin', {**who, 'code': 'wrong'})[0] == 400
        s, out = self.raw('POST', '/admin/api/setup/admin', {**who, 'code': code})
        assert s == 200, out
        self.cookie = self.panel.headers['Set-Cookie'].split(';')[0]
        return self

    def raw(self, method, path, body=None, **kw):
        return self.panel.ask(method, path, body, host=self.host, cookie=kw.pop('cookie', self.cookie), **kw)

    def write(self, text):
        page = self.folder / 'site' / 'index.html'
        page.write_text(f'<!doctype html><html><head><title>{text}</title></head><body><h1>{text}</h1></body></html>', encoding='utf-8')
        s, out = self.raw('POST', '/admin/api/publish', {'note': 'test'})
        assert s == 200, out
        return self

    def home_page(self):
        return self.raw('GET', '/', cookie='')[1].decode()

    def signed_in(self):
        return self.raw('GET', '/admin/api/me')[0] == 200


class Base:
    files = True

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix='cms-sites-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.p = self.panel(CMS)

    def panel(self, code):
        p = Panel(code, self.tmp / 'home', self.files)
        self.addCleanup(self.close, p)
        p.api('setup', {'email': ME, 'password': PASSWORD})
        if not self.files:
            host, user, password = MYSQL.split(',')
            p.api('settings/database', {'host': host, 'user': user, 'password': password})
        return p

    def close(self, p):
        if p.proc.poll() is None:
            if not self.files:                                  # leave no databases behind
                for s in p.api('state')['sites']:
                    p.do('site/delete', {'id': s['id'], 'name': s['name']})
                for s in p.api('state')['trash']:
                    p.do('site/purge', {'id': s['id'], 'name': s['name']})
            p.kill()
        time.sleep(1.5)                                          # the sites notice, and let go of their files

    def test_apart(self):
        p = self.p
        a, b = p.create('Harbor').write('Harbor home'), p.create('Basin').write('Basin home')
        self.assertIn('Harbor home', a.home_page())
        self.assertIn('Basin home', b.home_page())
        # people: an account and a sign-in of one site mean nothing in the other
        self.assertTrue(a.signed_in() and b.signed_in())
        self.assertEqual(b.raw('GET', '/admin/api/me', cookie=a.cookie)[0], 401)
        self.assertEqual(b.raw('POST', '/admin/api/login', {'username': a.email, 'password': PASSWORD}, cookie='')[0], 401)
        self.assertNotIn(b'harbor', b.raw('GET', '/admin/api/users')[1].lower())
        # the control panel's own sign-in, and its API, are not the sites'
        self.assertEqual(a.raw('GET', '/admin/api/me', cookie=p.cookie)[0], 401)
        self.assertEqual(p.ask('GET', '/admin/api/settings', cookie=a.cookie)[0], 401)
        self.assertEqual(a.raw('GET', '/admin/api/panel/status', X_CMS_Panel='x')[0], 404)
        # nothing of one is in the folder of the other, and no setting of the server reached them
        for s, other in ((a, b'Basin home'), (b, b'Harbor home')):
            for f in s.folder.rglob('*'):
                if f.is_file():
                    self.assertNotIn(other, f.read_bytes(), f)
        # a visitor cannot say where they come from
        self.assertEqual(a.raw('POST', '/admin/api/login', {'username': 'x@y.zz', 'password': 'x'}, cookie='', X_Forwarded_For='203.0.113.7')[0], 401)
        # pictures and large uploads go through whole
        big = secrets.token_bytes(3_000_000)
        (a.folder / 'published' / 'big.bin').write_bytes(big)
        self.assertEqual(a.raw('GET', '/big.bin')[1], big)
        self.assertEqual(a.raw('POST', '/admin/api/login', b'', Transfer_Encoding='chunked')[0], 411)
        # a setup link works once
        self.assertEqual(p.site(a.id)['setup'], '')
        self.assertEqual(p.ask('GET', '/', host='nobody.localhost')[0], 302)      # this computer: the control panel itself
        # a paused site is away, the other is not
        p.do('site/pause', {'id': a.id})
        self.assertEqual(a.raw('GET', '/')[0], 503)
        self.assertIn('Basin home', b.home_page())
        p.do('site/start', {'id': a.id})
        self.assertIn('Harbor home', a.home_page())
        self.assertTrue(a.signed_in(), 'a restart signed people out')

    def test_broken(self):
        p = self.p
        a, b = p.create('Harbor').write('Harbor home'), p.create('Basin').write('Basin home')
        # killed: it comes back by itself
        pid = self.pid(a)
        self.kill(pid)
        p.until(lambda: self.pid(a) not in (None, pid) and 'Harbor home' in a.home_page(), 'the site did not come back')
        self.assertTrue(a.signed_in())
        # unable to start: the other goes on, and the screen says why
        config = a.folder / 'cms-config.py'
        kept = config.read_bytes()
        config.write_text('this is not python (')
        p.do('site/restart', {'id': a.id}, fails=True)
        s = p.site(a.id)
        self.assertEqual(s['running'], 'problem')
        self.assertTrue(s['error'])
        self.assertEqual(a.raw('GET', '/')[0], 503)
        self.assertIn('Basin home', b.home_page())
        config.write_bytes(kept)
        p.until(lambda: 'Harbor home' in a.home_page(), 'it was not tried again')
        # the control panel is killed: its sites stop too, and the next one starts them
        pids = [self.pid(a), self.pid(b)]
        p.kill()
        p.until(lambda: not any(map(self.lives, pids)), 'the sites went on without the control panel')
        p.start()
        p.until(lambda: 'Harbor home' in a.home_page() and 'Basin home' in b.home_page(), 'the sites did not start again')
        self.assertTrue(a.signed_in())
        self.assertEqual(p.api('state')['me'], ME)

    def test_backup_restore_delete(self):
        p = self.p
        a = p.create('Harbor').write('Version one')
        p.do('site/backup', {'id': a.id})
        a.write('Version two')
        backup = p.site(a.id)['backups'][0]
        with zipfile.ZipFile(p.home / 'backups' / 'harbor' / backup['name']) as z:
            raw = b''.join(z.read(n) for n in z.namelist() if n in ('backup.json', 'database.jsonl') or n.startswith('home/cms-data'))
            self.assertFalse([n for n in z.namelist() if 'cms-config' in n or 'sessions' in n])
        if not self.files:
            self.assertNotIn(re.search(r"DB_PASSWORD = '(.+)'", (a.folder / 'cms-config.py').read_text())[1].encode(), raw)
        self.assertEqual(p.ask('GET', f'/admin/api/backup/download?id={a.id}&backup={backup["name"]}', cookie=p.cookie)[1][:2], b'PK')
        self.assertEqual(p.ask('GET', f'/admin/api/backup/download?id={a.id}&backup=../../panel.db', cookie=p.cookie)[0], 400)
        c = Site(p, p.do('site/restore', {'id': a.id, 'backup': backup['name'], 'name': 'Harbor again'})['id'], a.cookie)
        self.assertIn('Version one', c.home_page())
        self.assertIn('Version two', a.home_page())
        self.assertTrue(p.site(c.id)['copy'])
        p.do('site/backup', {'id': c.id})                        # the copy holds what the backup held, to the byte
        again = p.home / 'backups' / c.folder.name / p.site(c.id)['backups'][0]['name']
        before, after = self.contents(p.home / 'backups' / 'harbor' / backup['name']), self.contents(again)
        self.assertEqual([k for k in before if before[k] != after.get(k)], [])
        self.assertFalse(c.signed_in())
        self.assertEqual(c.raw('POST', '/admin/api/login', {'username': a.email, 'password': PASSWORD}, cookie='')[0], 200)
        c.cookie = p.headers['Set-Cookie'].split(';')[0]
        # a copy sends nothing out
        self.assertEqual(c.raw('POST', '/admin/api/publish', {'note': 'x'})[0], 200)
        self.assertIn(b'is a copy', c.raw('GET', '/admin/api/publish/log')[1])
        p.do('site/main', {'id': c.id})
        self.assertFalse(p.site(c.id)['copy'])
        # deleted, brought back, removed for good
        self.assertEqual(p.ask('POST', '/admin/api/site/delete', {'id': a.id, 'name': 'harbor'}, cookie=p.cookie)[0], 400)
        p.do('site/delete', {'id': a.id, 'name': 'Harbor'})
        self.assertEqual(a.raw('GET', '/', X_Forwarded_For='203.0.113.7')[0], 302)       # no base address yet: the panel's door
        self.assertIn('Version one', c.home_page())
        p.do('site/undelete', {'id': a.id})
        self.assertIn('Version two', a.home_page())
        p.do('site/delete', {'id': a.id, 'name': 'Harbor'})
        p.do('site/purge', {'id': a.id, 'name': 'Harbor'})
        self.assertFalse(a.folder.exists() or (p.home / 'backups' / 'harbor').exists())
        self.assertIn('Version one', c.home_page())
        self.bring_in(c)

    def contents(self, path):
        """Every page, picture and row in a backup; not who is signed in, nor the settings of its server."""
        with zipfile.ZipFile(path) as z:
            out = {n: z.read(n) for n in z.namelist() if n.startswith('home/')}
            for line in z.read('database.jsonl').decode().splitlines() if 'database.jsonl' in z.namelist() else ():
                x = json.loads(line)
                if 'table' in x:
                    table = x['table']
                elif x['row'].get('doc_key') not in ('sessions', 'cms-config'):
                    out[table, json.dumps(x['row'], sort_keys=True)] = 1
        self.assertGreater(len(out), 10)
        return out

    def bring_in(self, src):
        """A copy of a site that runs outside this control panel: its folder, taken from here."""
        p = self.p
        outside = self.tmp / 'outside'
        shutil.copytree(src.folder, outside)
        d = Site(p, p.do('sites/bring-in', {'name': 'Moved', 'folder': str(outside)})['id'])
        self.assertIn('Version one', d.home_page())
        self.assertTrue(p.site(d.id)['copy'])
        self.assertIn('is not the folder of a site', p.do('sites/bring-in', {'name': 'No', 'folder': str(outside / 'site')}, fails=True))
        self.assertEqual({s['name'] for s in p.api('state')['sites']}, {'Harbor again', 'Moved'})      # the failed one left nothing
        self.assertEqual(len(list((p.home / 'sites').iterdir())), 2)

    def test_updates(self):
        """The panel's own code changes under it, as after a git pull."""
        code = self.tmp / 'code'
        shutil.copytree(CMS, code, ignore=shutil.ignore_patterns('.git', 'docs', 'website', 'tests', 'node_modules', '__pycache__', '.claude'))
        self.p.kill()
        time.sleep(1)
        shutil.rmtree(self.tmp / 'home')
        p = self.p = self.panel(code)
        a, b = p.create('Harbor').write('Harbor home'), p.create('Basin').write('Basin home')
        first = p.site(a.id)['version']
        server = code / 'server.py'
        good = server.read_bytes()

        def pull(text):
            p.kill()
            server.write_bytes(text)
            p.start()
            p.until(lambda: 'Harbor home' in a.home_page() and 'Basin home' in b.home_page(), 'the sites did not start')
        pull(b'raise SystemExit("broken release")\n' + good)
        self.assertTrue(p.site(a.id)['outdated'])
        self.assertEqual(p.site(a.id)['version'], first)
        error = p.do('sites/update', {}, fails=True)               # the first one fails and goes back; the rest is not tried
        self.assertIn('went back to the version it had', error)
        self.assertIn('1 other site was left', error)
        self.assertEqual({p.site(s.id)['version'] for s in (a, b)}, {first})
        self.assertIn('Harbor home', a.home_page())
        self.assertIn('Basin home', b.home_page())
        pull(good + b'\n# a newer release\n')
        p.do('sites/update', {})
        self.assertFalse(p.site(a.id)['outdated'] or p.site(b.id)['outdated'])
        self.assertIn('Harbor home', a.home_page())
        self.assertEqual([x['why'] for x in p.site(a.id)['backups']][0], 'update')
        p.do('site/update', {'id': a.id, 'back': True})
        self.assertEqual(p.site(a.id)['version'], first)
        self.assertIn('Harbor home', a.home_page())

    def test_the_panel_itself(self):
        p = self.p
        mine = p.cookie
        for route in ('site?id=1', 'settings', 'job?id=x', 'backup/download?id=1'):
            self.assertEqual(p.ask('GET', '/admin/api/' + route)[0], 401, route)
        for route in ('sites/create', 'settings/database', 'people/add', 'site/delete', 'password'):
            self.assertEqual(p.ask('POST', '/admin/api/' + route, {})[0], 401, route)
        self.assertEqual(p.ask('POST', '/admin/api/setup', {'email': 'x@y.zz', 'password': PASSWORD})[0], 403)
        self.assertEqual(p.ask('POST', '/admin/api/sites/create', {'name': 'x'}, cookie=mine, X_CMS='0')[0], 403)
        for path in ('/admin/../server.py', '/admin/%2e%2e/server.py', '/sites-ui/..%2fpanel.py', '/sites-ui/../registry.py'):
            self.assertNotIn(b'import', p.ask('GET', path)[1], path)
        self.assertEqual(p.ask('GET', '/admin/common.js')[0], 200)
        # only this computer asks which domains are known
        self.assertEqual(p.ask('GET', '/_sites/domain?domain=localhost')[0], 200)
        self.assertEqual(p.ask('GET', '/_sites/domain?domain=evil.example.com')[0], 404)
        self.assertEqual(p.ask('GET', '/_sites/domain?domain=localhost', X_Forwarded_For='203.0.113.7')[0], 404)
        # its own address: other names lead nowhere for other computers, and cookies are strict over HTTPS
        p.do('settings/address', {'base': 'https://sites.example.com'})
        away = {'X_Forwarded_For': '203.0.113.7', 'X_Forwarded_Proto': 'https'}
        self.assertEqual(p.ask('GET', '/', host='other.example.com', **away)[0], 404)
        self.assertEqual(p.ask('GET', '/admin', host='sites.example.com', **away)[0], 200)
        self.assertEqual(p.ask('POST', '/admin/api/login', {'email': ME, 'password': PASSWORD}, host='sites.example.com', **away)[0], 200)
        c = p.headers['Set-Cookie']
        self.assertTrue(c.startswith('__Host-cms_sites=') and c.endswith('; Secure'), c)
        for _ in range(5):
            self.assertEqual(p.ask('POST', '/admin/api/login', {'email': ME, 'password': 'no'}, host='sites.example.com', **away)[0], 400)
        self.assertEqual(p.ask('POST', '/admin/api/login', {'email': ME, 'password': PASSWORD}, host='sites.example.com', **away)[0], 429)
        for base in ('ftp://x.com', 'https://x.com/path', 'nonsense', 'https://a b.com'):
            p.api('settings/address', {'base': base}, ok=400)
        # a second person, removed again: signed out at once
        p.api('people/add', {'email': 'two@example.com', 'password': PASSWORD})
        p.api('people/remove', {'email': 'two@example.com'})
        p.api('people/remove', {'email': ME}, ok=400)
        # one control panel per folder
        twice = subprocess.run([sys.executable, str(CMS / 'ee' / 'sites' / 'panel.py'), '--home', str(p.home), '--port', '0'], capture_output=True, text=True, timeout=30)
        self.assertIn('already runs', twice.stderr)

    def test_domains(self):
        p = self.p
        p.do('settings/address', {'base': 'https://sites.example.com'})
        ids = [p.do('sites/create', {'name': n})['id'] for n in ('Harbor', 'Basin')]
        sites = []
        for sid, n in zip(ids, ('Harbor', 'Basin')):
            s = p.site(sid)
            self.assertEqual(s['address'], f'https://{n.lower()}.sites.example.com')
            host, code = n.lower() + '.sites.example.com', s['setup'].split('#setup=')[1]
            self.assertEqual(p.ask('POST', '/admin/api/setup/admin', {'email': 'o@example.com', 'password': PASSWORD, 'siteName': n, 'language': 'en', 'code': code}, host=host)[0], 200)
            cookie = p.headers['Set-Cookie'].split(';')[0]
            self.assertTrue(cookie.startswith('__Host-'))
            (p.home / 'sites' / n.lower() / 'site' / 'index.html').write_text(f'<html><body>{n} home</body></html>')
            self.assertEqual(p.ask('POST', '/admin/api/publish', {}, host=host, cookie=cookie)[0], 200)
            sites.append((sid, host, cookie))
        a, b = sites

        def domain(site, value):
            s, out = p.ask('POST', '/admin/api/settings', {'customDomain': value}, host=site[1], cookie=site[2])
            self.assertEqual(s, 200, out)
        domain(a, 'harbor.example.org')
        p.until(lambda: b'Harbor home' in p.ask('GET', '/', host='harbor.example.org')[1], 'the domain does not lead to its site')
        self.assertEqual(p.ask('GET', '/_sites/domain?domain=harbor.example.org')[0], 200)
        # the second to ask for a domain does not get it, nor one under the control panel's address
        domain(b, 'harbor.example.org')
        p.until(lambda: p.site(b[0])['taken'], 'the conflict is not shown')
        self.assertEqual(p.site(b[0])['taken'], {'harbor.example.org': 'Harbor', 'www.harbor.example.org': 'Harbor'})
        self.assertIn(b'Harbor home', p.ask('GET', '/', host='harbor.example.org')[1])
        domain(b, 'harbor.sites.example.com')
        p.until(lambda: p.site(b[0])['domain'] == 'harbor.sites.example.com', 'not asked again')
        self.assertIn(b'Harbor home', p.ask('GET', '/', host='harbor.sites.example.com')[1])

    # ---- processes
    def pid(self, site):
        port = self.p.until(lambda: self.port(site), 'no port')
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        try:
            c.request('GET', '/admin/api/panel/status', headers={'X-CMS-Panel': self.row(site)['token']})
            return json.loads(c.getresponse().read()).get('pid')
        except (OSError, ValueError, http.client.HTTPException):
            return None
        finally:
            c.close()

    def row(self, site):
        import sqlite3
        db = sqlite3.connect(str(self.p.home / 'panel.db'))
        try:
            db.row_factory = sqlite3.Row
            return dict(db.execute('SELECT * FROM sites WHERE id = ?', (site.id,)).fetchone())
        finally:
            db.close()

    def port(self, site):
        return self.row(site)['port']

    def kill(self, pid):
        if os.name == 'nt':
            subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
        else:
            os.kill(pid, 9)

    def lives(self, pid):
        if os.name == 'nt':
            return str(pid) in subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True).stdout
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


class WithFiles(Base, unittest.TestCase):
    pass


@unittest.skipUnless(MYSQL, 'set CMS_TEST_MYSQL to try it with MySQL')
class WithMySQL(Base, unittest.TestCase):
    files = False

    def sql(self, text, user=None, password=None, name=''):
        sys.path.insert(0, str(CMS))
        import mysqlstore
        host, admin, secret = MYSQL.split(',')
        db = mysqlstore.connect({'host': host.split(':')[0], 'port': host.split(':')[1], 'user': user or admin,
                                 'password': password if user else secret, 'name': name, 'prefix': 'cms_', 'tls': 'preferred', 'socket': ''})
        try:
            return db.query(text)
        finally:
            db.close()

    def test_databases_apart(self):
        p = self.p
        a, b = p.create('Harbor'), p.create('Basin')
        cfg = dict(re.findall(r"(DB_\w+) = '(.*)'", (a.folder / 'cms-config.py').read_text()))
        other = self.row(b)['db_name']
        self.assertTrue(self.sql('SELECT * FROM cms_users', cfg['DB_USER'], cfg['DB_PASSWORD'], cfg['DB_NAME']))
        with self.assertRaises(Exception) as e:
            self.sql(f'SELECT * FROM `{other}`.cms_users', cfg['DB_USER'], cfg['DB_PASSWORD'], cfg['DB_NAME'])
        self.assertRegex(str(e.exception), 'denied')
        shown = [list(r.values())[0] for r in self.sql('SHOW DATABASES', cfg['DB_USER'], cfg['DB_PASSWORD'], cfg['DB_NAME'])]
        self.assertNotIn(other, shown)
        self.assertNotIn(MYSQL.split(',')[2].encode(), (p.home / 'panel.db').read_bytes())
        # removed for good: the database and its user are gone
        p.do('site/delete', {'id': a.id, 'name': 'Harbor'})
        p.do('site/purge', {'id': a.id, 'name': 'Harbor'})
        self.assertFalse(self.sql(f"SELECT 1 FROM mysql.user WHERE user = '{cfg['DB_USER']}'"))
        self.assertFalse(self.sql(f"SHOW DATABASES LIKE '{cfg['DB_NAME']}'"))

    def test_bring_in_from_a_database(self):
        """A site that keeps its files in its database too (Railway): only the connection is needed."""
        p = self.p
        a = p.create('Harbor').write('Kept in MySQL')
        cfg = dict(re.findall(r"(DB_\w+) = '(.*)'", (a.folder / 'cms-config.py').read_text()))
        home = self.tmp / 'railway'
        shutil.copytree(a.folder, home)
        host, admin, secret = MYSQL.split(',')
        env = {k: v for k, v in os.environ.items() if not k.startswith(('CMS_', 'MYSQL'))}
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        p.do('site/pause', {'id': a.id})
        one = subprocess.Popen([sys.executable, str(CMS / 'server.py'), '--port', str(port), '--no-browser'], stdin=subprocess.PIPE, cwd=home, stdout=self.p.log, stderr=self.p.log,
                               env={**env, 'CMS_HOME': str(home), 'CMS_CONFIG_FILE': str(home / 'cms-config.py'), 'CMS_FILES_IN_DB': '1', 'CMS_STOP_WITH_PARENT': '1'})
        try:
            q = "SELECT table_rows FROM information_schema.tables WHERE table_name = 'cms_files'"
            p.until(lambda: self.sql(q, cfg['DB_USER'], cfg['DB_PASSWORD'], cfg['DB_NAME']), 'no files in the database')
        except Exception:
            one.kill()
            raise
        one.stdin.close()
        one.wait(30)
        d = Site(p, p.do('sites/bring-in', {'name': 'From Railway', 'host': host, 'database': cfg['DB_NAME'], 'user': cfg['DB_USER'],
                                            'password': cfg['DB_PASSWORD'], 'prefix': 'cms_'})['id'])
        self.assertIn('Kept in MySQL', d.home_page())
        self.assertEqual(d.raw('POST', '/admin/api/login', {'username': a.email, 'password': PASSWORD})[0], 200)


if __name__ == '__main__':
    unittest.main()
