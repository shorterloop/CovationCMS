#!/usr/bin/env python3
"""The Sites control panel: several separate sites on one server, from one screen.

    python3 ee/sites/panel.py --home /srv/cms-sites            then open http://localhost:8700
    python3 ee/sites/panel.py --home /srv/cms-sites adduser you@example.com

It answers every address: its own is the Sites screen, a site's address goes to that site's process (router.py). Put Caddy
or nginx in front for HTTPS. Not needed to run a single site: that is `python3 server.py`, as ever.
"""
import argparse
import getpass
import hashlib
import hmac
import json
import os
import pathlib
import re
import secrets
import shutil
import signal
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
CMS = HERE.parent.parent
sys.path[:0] = [str(HERE), str(CMS)]

import clientip  # noqa: E402
import jobs  # noqa: E402
import mysql  # noqa: E402
import registry  # noqa: E402
import router  # noqa: E402
import runner  # noqa: E402
from sites import Sites  # noqa: E402

ROUNDS = 600_000
SESSION_HOURS = 12
BODY_LIMIT = 1 << 20
ASSETS = {'.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.png': 'image/png', '.ico': 'image/x-icon'}
SECURITY = (('X-Frame-Options', 'DENY'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'same-origin'),
            ('X-Robots-Tag', 'noindex, nofollow'),
            ('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
                                        "base-uri 'none'; form-action 'self'"))
SITES = None                                         # the one Sites of this process
SETUP_CODE = secrets.token_hex(4).upper()            # printed; the first account needs it from another computer
tries, tries_lock = {}, threading.Lock()             # who typed a wrong password: {address or email: (count, until)}
setup_lock = threading.Lock()


class Denied(Exception):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


# ---------------------------------------------------------------- people

def hashed(password, salt, rounds=ROUNDS):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), rounds).hex()


def fingerprint(token):
    return hashlib.sha256(token.encode()).hexdigest()


def set_person(reg, address, password):
    address = address.strip().lower()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', address):
        raise ValueError('Enter an email address')
    if not 12 <= len(password) <= 200 or len(set(password.lower())) < 5:
        raise ValueError('Use a password of at least 12 characters that is not the same few repeated')
    if address.split('@')[0] in password.lower():
        raise ValueError('Leave your email out of your password')
    salt = secrets.token_hex(16)
    reg.run('INSERT INTO people VALUES (?, ?, ?, ?, ?) ON CONFLICT(email) DO UPDATE SET salt = excluded.salt, hash = excluded.hash, '
            'rounds = excluded.rounds', address, salt, hashed(password, salt), ROUNDS, time.time())
    reg.run('DELETE FROM sessions WHERE email = ?', address)
    return address


def check_tries(*keys):
    with tries_lock:
        for k in [k for k, (n, until) in tries.items() if until < time.time()]:
            tries.pop(k)
        for k in keys:
            n, until = tries.get(k, (0, 0))
            if n >= (30 if k.startswith('who:') else 5):     # many for a person: a stranger must not lock them out with a few
                raise Denied(f'Too many tries. Wait {int(until - time.time()) // 60 + 1} minutes.', 429)


def wrong_try(*keys):
    with tries_lock:
        for k in keys:
            tries[k] = (tries.get(k, (0, 0))[0] + 1, time.time() + 600)


# ---------------------------------------------------------------- the server

class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = 'CovationSites', ''
    timeout = 120                                    # a connection that says nothing for this long is closed

    def log_message(self, fmt, *args):
        pass

    def answer(self):
        host = self.host()
        try:
            if self.path.startswith('/_sites/domain?') and clientip.same_computer(self):
                return self.domain_known()
            site = SITES.at(host)
            if site:
                if site['state'] == 'paused':
                    return router.paused(self)
                port = SITES.run.port(site['id'])
                return router.forward(self, port) if port else router.starting(self)
            if not (host == SITES.base_host() or not SITES.reg.get('base') or clientip.same_computer(self)):
                return router.unknown(self)
            self.panel()
        except (ConnectionError, TimeoutError):
            self.close_connection = True
    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = answer

    def host(self):
        h = (self.headers.get('Host') or '').strip().lower()
        return (h[1:].split(']')[0] if h.startswith('[') else h.split(':')[0]).rstrip('.')

    def domain_known(self):
        """Caddy asks before it gets a certificate for a name ("on-demand TLS"), so nobody can make it ask for thousands."""
        d = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('domain', [''])[0].lower()
        known = d == SITES.base_host() or SITES.at(d)
        self.send(b'yes' if known else b'no', 'text/plain', 200 if known else 404)

    def send(self, body, kind, status=200, headers=()):
        self.send_response_only(status)
        for k, v in (('Content-Type', kind), ('Content-Length', str(len(body))), ('Connection', 'close'), *SECURITY, *headers):
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)
        self.close_connection = True

    def json(self, data, status=200, headers=()):
        self.send(json.dumps(data).encode(), 'application/json', status, [('Cache-Control', 'no-store'), *headers])

    # ---- the screen
    def panel(self):
        u = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(u.path)
        self.query = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if path.startswith('/admin/api/'):
            return self.api(path[len('/admin/api/'):])
        if self.command not in ('GET', 'HEAD'):
            return self.json({'error': 'Not found'}, 404)
        if path == '/':
            return self.send(b'', 'text/plain', 302, [('Location', '/admin')])
        for start, folder in (('/sites-ui/', HERE / 'ui'), ('/admin/', CMS / 'admin')):
            if path.startswith(start) and '\0' not in path:
                f = (folder / path[len(start):]).resolve()
                if folder.resolve() in f.parents and f.suffix in ASSETS and f.is_file():
                    return self.send(f.read_bytes(), ASSETS[f.suffix], 200, [('Cache-Control', 'no-cache')])
        if path == '/admin' or path.startswith('/admin/'):
            return self.send((HERE / 'ui' / 'index.html').read_bytes(), 'text/html; charset=utf-8', 200, [('Cache-Control', 'no-store')])
        router.unknown(self)

    # ---- who is signed in
    def secure(self):
        return router.scheme(self) == 'https'

    def cookie_name(self):
        return '__Host-cms_sites' if self.secure() else 'cms_sites'

    def token(self):
        for part in (self.headers.get('Cookie') or '').split(';'):
            k, _, v = part.strip().partition('=')
            if k == self.cookie_name():
                return v
        return ''

    def person(self):
        row = SITES.reg.one('SELECT email, safe FROM sessions WHERE fingerprint = ? AND expires > ?', fingerprint(self.token()), time.time())
        return row['email'] if row and bool(row['safe']) == self.secure() else None

    def sign_in(self, address):
        token = secrets.token_urlsafe(32)
        SITES.reg.run('DELETE FROM sessions WHERE expires < ?', time.time())
        SITES.reg.run('INSERT INTO sessions VALUES (?, ?, ?, ?)', fingerprint(token), address, time.time() + SESSION_HOURS * 3600, int(self.secure()))
        return [('Set-Cookie', self.cookie(token, SESSION_HOURS * 3600))]

    def cookie(self, token, age):
        return f'{self.cookie_name()}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={age}' + ('; Secure' if self.secure() else '')

    # ---- the API
    OPEN = {('GET', 'state'), ('POST', 'setup'), ('POST', 'login')}

    def api(self, route):
        try:
            if self.command not in ('GET', 'POST') or not re.fullmatch(r'[a-z/-]+', route):
                raise Denied('Not found', 404)
            fn = getattr(self, f'{self.command.lower()}_{route.replace("/", "_").replace("-", "_")}', None)
            if not fn:
                raise Denied('Not found', 404)
            self.body = {}
            if self.command == 'POST':
                n = router.body_length(self)
                if n is None or n > BODY_LIMIT:
                    raise Denied('The request could not be read', 413)
                raw = self.rfile.read(n)
                if self.headers.get('X-CMS') != '1':            # a page elsewhere cannot send this header with your cookie
                    raise Denied('Not allowed', 403)
                self.body = json.loads(raw or b'{}')
                if not isinstance(self.body, dict):
                    raise ValueError('The request could not be read')
            self.who = self.person()
            if not self.who and (self.command, route) not in self.OPEN:
                raise Denied('Sign in first', 401)
            fn()
        except Denied as e:
            self.json({'error': str(e)}, e.status)
        except (ValueError, TypeError, runner.Failed, mysql.Error) as e:
            self.json({'error': str(e)}, 400)
        except (ConnectionError, TimeoutError):
            raise
        except Exception as e:
            traceback.print_exc()
            self.json({'error': f'Something went wrong: {e}'}, 500)

    def text(self, name):
        return str(self.body.get(name) or '')

    def sid(self):
        return SITES.reg.site(int(self.body.get('id') or self.query.get('id') or 0))['id']

    def job(self, title, fn):
        self.json({'job': jobs.start(title, fn, self.who).id})

    def get_state(self):
        reg = SITES.reg
        if not reg.one('SELECT email FROM people'):
            return self.json({'setup': True, 'codeNeeded': not clientip.same_computer(self)})
        if not self.who:
            return self.json({'signIn': True})
        rows = [SITES.show(s) for s in reg.sites() if s['state'] != 'making']
        self.json({'me': self.who, 'sites': [r for r in rows if r['state'] != 'trash'], 'trash': [r for r in rows if r['state'] == 'trash'],
                   'needsDatabase': SITES.needs_mysql(), 'templates': SITES.templates(), 'version': SITES.describe_version(SITES.version),
                   'base': SITES.base()})

    def post_setup(self):
        ip = 'setup:' + clientip.visitor(self)
        with setup_lock:                                        # two at once must not both become the first
            if SITES.reg.one('SELECT email FROM people'):
                raise Denied('This control panel is already set up', 403)
            if not clientip.same_computer(self):
                check_tries(ip)
                if not hmac.compare_digest(self.text('code').strip().upper().encode(), SETUP_CODE.encode()):
                    wrong_try(ip)
                    raise ValueError('Enter the setup code from the terminal or log the control panel runs in.')
            who = set_person(SITES.reg, self.text('email'), self.text('password'))
        SITES.reg.log(who, None, 'Set up the control panel')
        self.json({}, headers=self.sign_in(who))

    def post_login(self):
        who, password = self.text('email').strip().lower(), self.text('password')[:200]
        keys = ('ip:' + clientip.visitor(self), 'who:' + who)
        check_tries(*keys)
        row = SITES.reg.one('SELECT * FROM people WHERE email = ?', who) or {'salt': '00' * 16, 'hash': '', 'rounds': ROUNDS}
        if not hmac.compare_digest(hashed(password, row['salt'], row['rounds']), row['hash']):
            wrong_try(*keys)
            raise Denied('That email and password don\'t match.', 400)
        with tries_lock:
            for k in keys:
                tries.pop(k, None)
        self.json({}, headers=self.sign_in(who))

    def post_logout(self):
        SITES.reg.run('DELETE FROM sessions WHERE fingerprint = ?', fingerprint(self.token()))
        self.json({}, headers=[('Set-Cookie', self.cookie('', 0))])

    # ---- sites
    def get_site(self):
        self.json(SITES.show(SITES.reg.site(self.sid()), full=True))

    def get_job(self):
        j = jobs.get(self.query.get('id', ''))
        if not j:
            raise Denied('The control panel was restarted. Look at the site to see how far it came.', 404)
        self.json({k: v for k, v in j.public().items() if k != 'log'})

    def post_sites_create(self):
        who, name, template = self.who, self.text('name'), self.text('template')
        self.job('Creating the site', lambda job: SITES.create(job, who, name, template))

    def post_sites_bring_in(self):
        who, name, folder = self.who, self.text('name'), self.text('folder').strip()
        db = None if folder else {'name': self.text('database'), **{k: self.text(k) for k in ('host', 'user', 'password', 'prefix')}}
        self.job('Bringing the site in', lambda job: SITES.bring_in(job, who, name, folder, db))

    def post_site_restore(self):
        who, sid, backup, name = self.who, self.sid(), self.text('backup'), self.text('name')
        SITES.backup_path(sid, backup)
        self.job('Restoring the backup', lambda job: SITES.copy_backup(job, who, sid, backup, name))

    def post_site_backup(self):
        who, sid = self.who, self.sid()

        def run(job):
            job.step('Making a backup')
            SITES.backup(sid, 'manual')
            SITES.reg.log(who, sid, 'Made a backup')
        self.job('Backing up', run)

    def _simple(self, title, fn):
        who, sid = self.who, self.sid()

        def run(job):
            job.step('This takes a few seconds')
            fn(who, sid)
        self.job(title, run)

    def post_site_pause(self):
        self._simple('Pausing the site', SITES.pause)

    def post_site_start(self):
        self._simple('Starting the site', SITES.resume)

    def post_site_restart(self):
        self._simple('Restarting the site', SITES.restart)

    def post_site_main(self):
        self._simple('Making it the main site', SITES.make_main)

    def post_site_undelete(self):
        self._simple('Bringing the site back', SITES.undelete)

    def post_site_update(self):
        who, sid, back = self.who, self.sid(), bool(self.body.get('back'))
        self.job('Going back' if back else 'Updating the site', lambda job: SITES.update(job, who, sid, back))

    def post_sites_update(self):
        who = self.who
        self.job('Updating all sites', lambda job: SITES.update_all(job, who))

    def post_site_rename(self):
        SITES.rename(self.who, self.sid(), self.text('name'))
        self.json({})

    def typed(self):
        sid = self.sid()
        if self.text('name').strip() != SITES.reg.site(sid)['name']:
            raise ValueError('Type the name of the site exactly')
        return sid

    def post_site_delete(self):
        who, sid = self.who, self.typed()
        self.job('Deleting the site', lambda job: SITES.delete(job, who, sid))

    def post_site_purge(self):
        self.typed()
        self._simple('Removing the site for good', SITES.purge)

    def post_backup_delete(self):
        SITES.delete_backup(self.who, self.sid(), self.text('backup'))
        self.json({})

    def get_backup_download(self):
        sid, name = self.sid(), self.query.get('backup', '')
        path = SITES.backup_path(sid, name)
        SITES.reg.log(self.who, sid, f'Downloaded the backup {name}')
        with open(path, 'rb') as f:
            self.send_response_only(200)
            for k, v in (('Content-Type', 'application/zip'), ('Content-Length', str(os.fstat(f.fileno()).st_size)), ('Cache-Control', 'no-store'),
                         ('Content-Disposition', f'attachment; filename="{SITES.reg.site(sid)["slug"]}-{name}"'), ('Connection', 'close'), *SECURITY):
                self.send_header(k, v)
            self.end_headers()
            shutil.copyfileobj(f, self.wfile, 1 << 18)
        self.close_connection = True

    # ---- settings
    def get_settings(self):
        m = SITES.reg.get('mysql')
        db = {'host': m.get('socket') or f'{m["host"]}:{m["port"]}', 'user': m['user']} if m else None
        self.json({'base': SITES.base(), 'mysql': db, 'home': str(SITES.home), 'me': self.who, 'events': SITES.reg.events(limit=100),
                   'people': SITES.reg.all('SELECT email, created FROM people ORDER BY email')})

    def post_settings_address(self):
        SITES.set_base(self.text('base'))
        who = self.who
        SITES.reg.log(who, None, f'Changed the address to {SITES.base()}')

        def run(job):                                       # each site knows its own public address
            for s in SITES.reg.sites():
                if s['state'] == 'running':
                    job.step(f'Restarting {s["name"]}')
                    SITES.restart(who, s['id'])
        self.job('Changing the address', run)

    def post_settings_database(self):
        SITES.set_mysql({k: self.text(k) for k in ('host', 'user', 'password')})
        SITES.reg.log(self.who, None, 'Connected the database server')
        self.json({})

    def post_people_add(self):
        if SITES.reg.one('SELECT email FROM people WHERE email = ?', self.text('email').strip().lower()):
            raise ValueError('That person is already here')
        SITES.reg.log(self.who, None, 'Added ' + set_person(SITES.reg, self.text('email'), self.text('password')))
        self.json({})

    def post_people_remove(self):
        who = self.text('email')
        if who == self.who:
            raise ValueError('You cannot remove yourself')
        SITES.reg.run('DELETE FROM sessions WHERE email = ?', who)
        SITES.reg.run('DELETE FROM people WHERE email = ?', who)
        SITES.reg.log(self.who, None, 'Removed ' + who)
        self.json({})

    def post_password(self):
        key = 'who:' + self.who
        check_tries(key)
        row = SITES.reg.one('SELECT * FROM people WHERE email = ?', self.who)
        if not hmac.compare_digest(hashed(self.text('current')[:200], row['salt'], row['rounds']), row['hash']):
            wrong_try(key)
            raise ValueError('Your current password is not right')
        set_person(SITES.reg, self.who, self.text('password'))
        self.json({}, headers=self.sign_in(self.who))


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128
    allow_reuse_address = os.name != 'nt'

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            traceback.print_exc()


def only_one(home):
    """Two panels on one folder would start every site twice."""
    f = open(home / 'panel.lock', 'a+')
    try:
        if os.name == 'nt':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(f'A control panel already runs on {home}')
    return f


def main():
    global SITES
    ap = argparse.ArgumentParser(description='Several separate CMS sites on one server, from one screen.')
    ap.add_argument('--home', default=os.environ.get('CMS_SITES_HOME') or str(pathlib.Path.home() / 'cms-sites'),
                    help='the folder that holds the sites and their backups')
    ap.add_argument('--port', type=int, default=int(os.environ.get('PORT') or 8700))
    ap.add_argument('--host', default='127.0.0.1', help='0.0.0.0 to answer other computers directly, for example in a container')
    ap.add_argument('command', nargs='?', choices=['adduser'], help='adduser: add a person, or give them a new password')
    ap.add_argument('email', nargs='?')
    args = ap.parse_args()
    home = pathlib.Path(args.home).expanduser().resolve()
    if home == CMS or CMS in home.parents:
        sys.exit('Choose a --home outside the CMS\'s own folder: that folder is replaced when you update.')
    home.mkdir(parents=True, exist_ok=True)
    if args.command == 'adduser':
        try:
            print('Saved', set_person(registry.Registry(home / 'panel.db'), args.email or input('Email: '), getpass.getpass('Password: ')))
        except ValueError as e:
            sys.exit(str(e))
        return
    keep = only_one(home)
    try:
        server = Server((args.host, args.port), Handler)
    except OSError:
        sys.exit(f'Port {args.port} is in use')
    SITES = Sites(home, args.port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    SITES.start()
    print(f'Sites: http://localhost:{args.port}   (folder {home})')
    if not SITES.reg.one('SELECT email FROM people'):
        print(f'From another computer, the setup asks for this code: {SETUP_CODE}')
    sys.stdout.flush()
    end = threading.Event()
    signal.signal(signal.SIGTERM, lambda *a: end.set())
    try:
        while not end.wait(1):
            pass
    except KeyboardInterrupt:
        pass
    print('Stopping the sites…', flush=True)
    SITES.run.stop_all()
    server.shutdown()
    keep.close()


if __name__ == '__main__':
    main()
