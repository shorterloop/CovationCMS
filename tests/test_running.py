"""Starting, stopping and signing in, from the outside: sign-ins outlive a restart, a setup code can be given, the control
panel's status, stopping with the parent, and a copy that stays on this server."""
import http.client
import http.server
import json
import os
import pathlib
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.parse

CMS = pathlib.Path(__file__).resolve().parent.parent
PASSWORD = secrets.token_urlsafe(16)
HTTPS = {'X-Forwarded-Proto': 'https'}
OWNER = {'email': 'owner@example.com', 'password': PASSWORD, 'siteName': 'Harbor', 'language': 'en'}


class Names(unittest.TestCase):
    def test_a_name_stays_in_the_data_folder(self):
        sys.path.insert(0, str(CMS))
        self.addCleanup(sys.path.remove, str(CMS))
        import store
        with tempfile.TemporaryDirectory() as d:
            data = pathlib.Path(d) / 'cms-data'
            data.mkdir()
            (pathlib.Path(d) / 'outside.json').write_text('{"a": 1}')
            (pathlib.Path(d) / 'cms-data-old').mkdir()
            b = store.FileBackend(data)
            b.put('blog/posts/one', {'a': 2})
            self.assertEqual(b.get('blog/posts/one'), {'a': 2})
            self.assertEqual(b.keys('blog/'), ['blog/posts/one'])
            for name in ('../outside', 'blog/../../outside', '../cms-data-old/x', str(pathlib.Path(d) / 'outside')):
                self.assertIsNone(b.get(name))
                self.assertRaises(ValueError, b.put, name, {})
                self.assertRaises(ValueError, b.delete, name)
            self.assertEqual((pathlib.Path(d) / 'outside.json').read_text(), '{"a": 1}')


class Docs(unittest.TestCase):
    def test_the_docs_host_gets_no_session_and_headers_stay_on_one_line(self):
        sys.path.insert(0, str(CMS))
        self.addCleanup(sys.path.remove, str(CMS))
        import docsproxy
        got = []

        class Origin(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                got.append(self.headers.get('Cookie'))
                self.wfile.write(b'HTTP/1.0 200 OK\r\nX-Note: one\r\n Set-Cookie: not=mine\r\nContent-Length: 2\r\n\r\nok')

        class Front(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                docsproxy.forward(self)

            def log_message(self, *a):
                pass

        servers = origin, front = [http.server.HTTPServer(('127.0.0.1', 0), x) for x in (Origin, Front)]
        for s in servers:
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
        with unittest.mock.patch.object(docsproxy, 'ORIGIN', urllib.parse.urlparse(f'http://127.0.0.1:{origin.server_port}')), \
                socket.create_connection(('127.0.0.1', front.server_port), 10) as c:
            c.sendall(b'GET /docs HTTP/1.0\r\nHost: a\r\nCookie: theme=dark; __Host-cms_session=one; cms_session=two;cms_state=three; lang=en\r\n\r\n')
            raw = b''.join(iter(lambda: c.recv(9999), b''))
        self.assertEqual(got, ['theme=dark; lang=en'])
        self.assertIn(b'\r\nX-Note: one Set-Cookie: not=mine\r\n', raw)


class Running(unittest.TestCase):
    def setUp(self):
        self.home = pathlib.Path(tempfile.mkdtemp(prefix='cms-running-test-'))
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.proc = None
        self.addCleanup(lambda: self.proc and self.proc.poll() is None and (self.proc.kill(), self.proc.wait()))

    def start(self, **env):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.port = s.getsockname()[1]
        base = {k: v for k, v in os.environ.items() if not k.startswith(('CMS_', 'MYSQL', 'DATABASE_URL', 'DOCS_', 'RAILWAY_'))}
        with open(self.home / 'server.log', 'a') as log:
            self.proc = subprocess.Popen([sys.executable, str(CMS / 'server.py'), '--port', str(self.port), '--no-browser'], cwd=self.home,
                                         stdin=subprocess.PIPE, stdout=log, stderr=log,
                                         env={**base, 'CMS_HOME': str(self.home), 'CMS_ALLOW_FILES': '1', 'CMS_STOP_WITH_PARENT': '1', **env})
        self.addCleanup(self.proc.stdin.close)
        for _ in range(200):
            try:
                if self.ask('GET', 'setup/status')[0] == 200:
                    return
            except OSError:
                pass
            time.sleep(.05)
        self.fail((self.home / 'server.log').read_text())

    def stop(self):
        self.proc.stdin.close()
        self.assertEqual(self.proc.wait(20), 0, (self.home / 'server.log').read_text())

    def ask(self, method, route, body=None, cookie='', headers=None):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=30)
        c.request(method, '/admin/api/' + route, json.dumps(body) if body is not None else None,
                  {'X-CMS': '1', 'Content-Type': 'application/json', 'Cookie': cookie, **(headers or {})})
        r = c.getresponse()
        raw = r.read()
        c.close()
        self.cookies = [v.split(';')[0] for k, v in r.getheaders() if k.lower() == 'set-cookie']
        return r.status, json.loads(raw or b'{}')

    def test_sign_ins(self):
        self.start()
        s, out = self.ask('POST', 'setup/admin', OWNER)
        self.assertEqual(s, 200, (out, (self.home / 'server.log').read_text()))
        first = self.cookies[0]
        self.assertTrue(first.startswith('cms_session='))
        self.assertEqual(self.ask('POST', 'login', {'username': OWNER['email'], 'password': PASSWORD}, headers=HTTPS)[0], 200)
        safe = self.cookies[0]
        self.assertTrue(safe.startswith('__Host-cms_session='))
        token = safe.split('=', 1)[1]
        self.assertNotIn(token, ''.join(p.read_text('utf-8', 'ignore') for p in self.home.rglob('*') if p.is_file()))
        self.stop()
        self.start()
        self.assertEqual(self.ask('GET', 'me', cookie=first)[0], 200, 'signed out by a restart')
        self.assertEqual(self.ask('GET', 'me', cookie=safe)[0], 200)
        # another address under the same domain can set a cookie called cms_session, never a __Host- one
        self.assertEqual(self.ask('GET', 'me', cookie='cms_session=' + token)[0], 401)
        self.assertEqual(self.ask('GET', 'me', cookie='cms_session=' + token + '; ' + first)[0], 401)
        account = self.ask('GET', 'account', cookie=safe)[1]['sessions']
        self.assertEqual([s['current'] for s in account].count(True), 1)
        self.assertEqual(self.ask('POST', 'account/sessions/end', {'others': True}, cookie=safe)[1]['ended'], 1)
        self.assertEqual(self.ask('GET', 'me', cookie=first)[0], 401)
        self.assertEqual(self.ask('POST', 'logout', {}, cookie=safe)[0], 200)
        self.stop()
        self.start()
        self.assertEqual(self.ask('GET', 'me', cookie=safe)[0], 401, 'signed in again by a restart')

    def test_under_a_control_panel(self):
        token = secrets.token_hex(16)
        self.start(CMS_PANEL_TOKEN=token, CMS_SETUP_CODE='abc123def456', CMS_DELIVERY='off', CMS_PUBLIC_URL='https://harbor.example.com')
        for wrong in ({}, {'X-CMS-Panel': 'no'}, {'X-CMS-Panel': 'é'}):
            self.assertEqual(self.ask('GET', 'panel/status', headers={k: v.encode('utf-8') for k, v in wrong.items()})[0], 404)
        st = self.ask('GET', 'panel/status', headers={'X-CMS-Panel': token})[1]
        self.assertTrue(st['ready'] and st['setupNeeded'])
        self.assertEqual(st['problems'], [])
        self.assertNotIn('ABC123DEF456', (self.home / 'server.log').read_text().upper())
        away = {'X-Forwarded-For': '203.0.113.9'}
        self.assertEqual(self.ask('POST', 'setup/admin', {**OWNER, 'code': 'nope'}, headers=away)[0], 400)
        self.assertEqual(self.ask('POST', 'setup/admin', {**OWNER, 'code': 'ABC123def456'}, headers=away)[0], 200)
        me = self.cookies[0]
        self.assertTrue(me.startswith('__Host-'))                     # the public address is HTTPS
        s, out = self.ask('POST', 'publish', {'note': 'x'}, cookie=me)
        self.assertEqual(s, 200, (out, (self.home / 'server.log').read_text()[-3000:]))
        st = self.ask('GET', 'panel/status', headers={'X-CMS-Panel': token})[1]
        self.assertTrue(st['published'])
        self.assertFalse(st['setupNeeded'])
        entry = self.ask('GET', 'publish/log', cookie=me)[1][0]
        self.assertTrue(all('copy' in x['note'] for x in entry['search'].values()), entry)

    def test_no_status_without_a_control_panel(self):
        self.start()
        self.assertEqual(self.ask('GET', 'panel/status', headers={'X-CMS-Panel': ''})[0], 404)


if __name__ == '__main__':
    unittest.main()
