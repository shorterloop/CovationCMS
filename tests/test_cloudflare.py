"""Signing in to Cloudflare (features/_cloudflare_auth.py), from the outside, against a stand-in for Cloudflare: its sign-in, the
accounts, the Pages projects and the DNS records. With several sites too.
"""
import base64
import hashlib
import http.server
import json
import pathlib
import secrets
import threading
import unittest
import urllib.parse

from tests import test_sites_inside as inside

ANN, PASSWORD = inside.ANN, inside.PASSWORD
SCOPES = 'account-settings.read page.read page.write zone.read dns.read dns.write offline_access'


class Cloudflare(http.server.BaseHTTPRequestHandler):
    """One person, the account acc1 with the domain example.com."""

    def log_message(self, *a):
        pass

    def answer(self, data, status=200):
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def no(self, message, status):
        self.answer({'success': False, 'errors': [{'message': message}]}, status)

    def do(self):
        s, path = self.server, urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(path.query))
        raw = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        s.calls.append(f'{self.command} {path.path}')
        if path.path.startswith('/oauth2/'):
            return self.sign_in(path.path, dict(urllib.parse.parse_qsl(raw.decode())))
        key = (self.headers.get('Authorization') or '')[7:]
        if not key or key not in s.access and key != s.pasted:
            return self.no('Authentication error', 403)
        body = json.loads(raw) if raw[:1] == b'{' else {}
        parts = path.path.strip('/').split('/')
        if path.path == '/user/tokens/verify':
            return self.ok({'status': 'active'}) if key == s.pasted else self.no('Invalid API Token', 401)
        if path.path == '/accounts':
            return self.ok(s.accounts)
        if parts[0] == 'accounts' and len(parts) == 2:
            return self.ok({'id': parts[1], 'name': 'Harbor Inc'})
        if parts[0] == 'accounts' and parts[-1] == 'projects':
            if self.command == 'GET':
                return self.ok(list(s.projects.values()))
            s.projects[body['name']] = {'id': body['name'], 'name': body['name'], 'subdomain': body['name'] + '.pages.dev'}
            return self.ok(s.projects[body['name']])
        if 'projects' in parts:
            p = s.projects.get(parts[4])
            if not p:
                return self.no('Project not found', 404)
            if len(parts) > 5 and parts[5] == 'domains':
                return self.ok({'name': body.get('name') or parts[-1], 'status': 'pending'})
            return self.ok(p)
        if path.path == '/zones':
            return self.ok([{'id': 'z1', 'name': 'example.com'}] if q.get('name', 'example.com') == 'example.com' else [])
        if parts[0] == 'zones':
            if self.command == 'GET':
                return self.ok([r for r in s.records if r['name'] == q.get('name')])
            s.records.append({**body, 'id': secrets.token_hex(4)})
            return self.ok(s.records[-1])
        self.no('Not here', 404)

    do_GET = do_POST = do_PATCH = do_DELETE = do

    def ok(self, result):
        self.answer({'success': True, 'result': result})

    def sign_in(self, path, f):
        s = self.server
        if s.down:
            return self.answer({}, 503)
        basic = 'Basic ' + base64.b64encode(b'app:s3cret-of-the-app').decode()
        posted = (f.get('client_id'), f.get('client_secret')) == ('app', 's3cret-of-the-app')
        if not (posted if s.way == 'post' else self.headers.get('Authorization') == basic):
            return self.answer({'error': 'invalid_client'}, 401)
        if path == '/oauth2/revoke':
            s.access.clear()
            s.refresh.clear()
            return self.answer({})
        if f['grant_type'] == 'authorization_code':
            ask = s.codes.pop(f['code'], None)
            made = base64.urlsafe_b64encode(hashlib.sha256(f['code_verifier'].encode()).digest()).rstrip(b'=').decode()
            if not ask or ask['redirect_uri'] != f['redirect_uri'] or ask['code_challenge'] != made:
                return self.answer({'error': 'invalid_grant'}, 400)
        elif f['refresh_token'] not in s.refresh:
            return self.answer({'error': 'invalid_grant', 'error_description': 'gone'}, 400)
        else:
            s.refresh.remove(f['refresh_token'])                    # each works once
        a, r = 'access-' + secrets.token_hex(8), 'refresh-' + secrets.token_hex(8)
        s.access.add(a)
        s.refresh.add(r)
        self.answer({'access_token': a, 'refresh_token': r, 'expires_in': s.life, 'scope': s.scope, 'token_type': 'bearer'})


class WithCloudflare(inside.Base, unittest.TestCase):
    @property
    def env(self):
        cf = self.cf = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Cloudflare)
        cf.calls, cf.access, cf.refresh, cf.codes, cf.projects, cf.records = [], set(), set(), {}, {}, []
        cf.scope, cf.life, cf.way, cf.down, cf.pasted = SCOPES, 36000, 'post', False, 'pasted-token-1234'
        cf.accounts = [{'id': 'acc1', 'name': 'Harbor Inc'}]
        threading.Thread(target=cf.serve_forever, daemon=True).start()
        self.addCleanup(cf.server_close)
        self.addCleanup(cf.shutdown)
        at = f'http://127.0.0.1:{cf.server_port}'
        return {'CMS_ALLOW_FILES': '1', 'CMS_DEPLOY_BASE_CFAUTH': at, 'CMS_DEPLOY_BASE_CLOUDFLARE': at, 'CMS_DEPLOY_BASE_CFDNS': at,
                'CMS_DEPLOY_BASE_DOH': at, 'CMS_DEPLOY_POLL': '1'}

    def app(self, **more):
        return self.me.api('deploy/cloudflare/app', {'clientId': 'app', 'secret': 's3cret-of-the-app', **more})

    def status(self, host='localhost'):
        return self.me.api('deploy/status?pick=cloudflare', host=host)

    def check(self, host='localhost'):
        # Windows, with files: a save fails while the setup in the background has the same file open
        s, raw = self.cms.until(lambda: (lambda got: got if got[0] != 500 else None)(
            self.me.raw('POST', '/admin/api/deploy/check', {'provider': 'cloudflare'}, host=host)), 'the check kept failing', 20)
        self.assertEqual(s, 200, raw)
        return json.loads(raw)['check']

    def leave(self):
        """To Cloudflare: what it is asked, and the cookie the answer needs."""
        to = urllib.parse.urlsplit(self.me.api('deploy/cloudflare/start', {})['url'])
        self.assertEqual(to.path, '/oauth2/auth')
        return dict(urllib.parse.parse_qsl(to.query)), self.cms.headers['Set-Cookie'].split(';')[0]

    def come_back(self, q, cookie, who=None, **more):
        code = secrets.token_hex(8)
        self.cf.codes[code] = q
        answer = {'state': q['state'], **(more or {'code': code})}
        s, _ = self.cms.ask('GET', '/_connect/cloudflare?' + urllib.parse.urlencode(answer), cookie=(who or self.me).jar['localhost'] + '; ' + cookie)
        self.assertEqual(s, 302)

    def sign_in(self, **more):
        self.come_back(*self.leave(), **more)
        return self.status()['cloudflare']

    def connect(self, host='localhost', ok=200, **more):
        return self.me.api('deploy/connect', {'provider': 'cloudflare', 'pick': 'cloudflare', 'signIn': True, 'fields': {'account': 'acc1'}, **more}, ok, host=host)

    def test_signing_in_replaces_the_tokens(self):
        me, cf = self.me, self.cf
        me.api('settings', {'customDomain': 'www.example.com'})
        me.api('deploy/connect', {'provider': 'cloudflare', 'pick': 'cloudflare', 'project': 'harbor', 'fields': {'token': cf.pasted, 'account': 'acc1'}})
        me.api('deploy/dns/connect', {'token': cf.pasted})
        st = self.status()
        self.assertEqual((st['connections']['cloudflare']['signIn'], st['dns']['signIn'], st['dns']['connected']), (False, False, True))
        me.api('deploy/cloudflare/start', {}, 400)                                  # no app yet
        me.api('deploy/cloudflare/app', {'clientId': 'app'}, 400)
        got = self.app()
        self.assertTrue(got['cloudflare']['app'])
        self.assertNotIn('s3cret', json.dumps(got))
        q, cookie = self.leave()
        self.assertEqual((q['scope'], q['code_challenge_method'], q['redirect_uri']), (SCOPES, 'S256', f'http://localhost:{self.cms.port}/_connect/cloudflare'))
        self.come_back(q, cookie)
        st = self.status()
        self.assertEqual((st['cloudflare']['connected'], st['cloudflare']['accounts']), (True, cf.accounts))
        self.assertFalse(st['connections']['cloudflare']['signIn'])                 # nothing is switched over unasked
        cf.records.clear()
        self.connect()
        st = self.status()
        self.assertEqual((st['connections']['cloudflare']['signIn'], st['dns']['signIn'], st['project']), (True, True, 'harbor'))
        self.assertFalse(st['connections']['cloudflare']['secrets']['token']['set'])
        cf.pasted = ''                                                              # deleted in Cloudflare: nothing here needs it
        self.assertTrue(self.check()['ok'])
        self.cms.until(lambda: any(r['name'] == 'www.example.com' for r in cf.records), 'the DNS record was not added')
        keys = [k.encode() for k in (*cf.access, *cf.refresh, 's3cret-of-the-app')]
        for p in pathlib.Path(self.cms.home).rglob('*'):                            # no key is readable on the disk
            if p.is_file():
                data = p.read_bytes()
                self.assertFalse([k for k in keys if k in data], p)
        me.api('deploy/disconnect', {'provider': 'cloudflare'})
        st = self.status()
        self.assertEqual((st['cloudflare']['connected'], st['cloudflare']['app'], st['dns']['connected'], cf.refresh), (False, True, False, set()))

    def test_dns_can_be_left_alone(self):
        me = self.me
        self.app()
        self.sign_in()
        self.connect(project='harbor')
        self.assertTrue(self.status()['dns']['signIn'])
        self.assertFalse(me.api('deploy/dns/disconnect', {})['dns']['connected'])
        self.assertTrue(self.check()['ok'])                                         # hosting keeps the sign-in
        self.assertTrue(me.api('deploy/dns/connect', {'signIn': True})['dns']['signIn'])

    def test_only_who_started_it_can_finish_it(self):
        me, cf = self.me, self.cf
        me.api('users', {'login': ANN, 'role': 'admin', 'password': PASSWORD, 'name': 'Ann'})
        ann = self.cms.sign_in('login', {'username': ANN, 'password': PASSWORD})
        self.app()
        on = lambda: self.status()['cloudflare']['connected']
        q, cookie = self.leave()
        self.come_back(q, cookie, who=ann)                                          # someone else's browser
        self.assertFalse(on())
        self.come_back(q, cookie)                                                   # and the state is used up
        self.assertFalse(on())
        q, cookie = self.leave()
        self.come_back(q, 'cms_cf_state=other')
        self.assertFalse(on())
        self.assertFalse([c for c in cf.calls if c == 'POST /oauth2/token'])
        q, cookie = self.leave()
        self.come_back({**q, 'code_challenge': 'x'}, cookie)
        self.assertFalse(on())
        me.api('users', {'login': 'ed@example.com', 'role': 'editor', 'password': PASSWORD, 'name': 'Ed'})
        ed = self.cms.sign_in('login', {'username': 'ed@example.com', 'password': PASSWORD})
        for route in ('app', 'start', 'share'):
            ed.api('deploy/cloudflare/' + route, {}, 403)
        self.assertTrue(self.sign_in()['connected'])

    def test_what_goes_wrong_is_said(self):
        cf = self.cf
        self.app()
        self.assertIn('cancelled', self.sign_in(error='access_denied')['error'])
        self.assertIn('DNS: Write', self.sign_in(error='invalid_scope', error_description='not allowed')['error'])
        cf.scope = SCOPES.replace('dns.write ', '')
        got = self.sign_in()
        self.assertIn('did not give these permissions: DNS: Write', got['error'])
        self.assertFalse(got['connected'])
        cf.scope, cf.accounts = SCOPES, []
        self.assertIn('no Cloudflare account', self.sign_in()['error'])
        cf.accounts = [{'id': 'acc1', 'name': 'Harbor Inc'}]
        self.app(secret='wrong')
        self.assertIn('does not know this client ID', self.sign_in()['error'])
        cf.way = 'basic'                                                            # an app registered to prove itself the other way
        self.app()
        got = self.sign_in()
        self.assertEqual((got['connected'], got['error']), (True, ''))

    def test_the_token_is_renewed_and_an_ended_sign_in_is_said(self):
        cf = self.cf
        self.app()
        cf.life = 1                                                                 # over by the next call or the one after
        self.sign_in()
        first = set(cf.refresh)
        self.connect(project='harbor')
        self.cms.until(lambda: self.check()['ok'] and not first & cf.refresh, 'it was not renewed')
        cf.down = True
        self.cms.until(lambda: not self.check()['ok'], 'it did not notice')
        self.assertIn('Try again', self.check()['error'])
        cf.down = False
        self.assertTrue(self.check()['ok'])                                         # a hiccup does not end it
        cf.refresh.clear()
        self.cms.until(lambda: not self.check()['ok'], 'it did not notice')
        self.assertIn('Cloudflare ended the sign-in', self.check()['error'])
        cf.life = 36000
        self.sign_in()
        st = self.status()
        self.assertEqual((st['connections']['cloudflare']['ok'], st['cloudflare']['error']), (True, ''))

    def test_other_sites_use_it_only_when_it_is_shared(self):
        cms, me, cf = self.cms, self.me, self.cf
        self.on()
        self.app()
        sid = self.create('Basin')
        host = me.open(sid)
        view = lambda: self.status(host)['cloudflare']
        self.sign_in()
        self.connect(project='harbor')
        cms.until(lambda: 'harbor' in cf.projects, 'no project was made')
        self.assertEqual((view()['mode'], view()['connected']), ('shared', False))
        self.connect(host, 400)
        me.api('deploy/cloudflare/start', {}, 400, host=host)
        self.assertEqual(cms.ask('GET', '/_sites/cloudflare')[0], 404)                # nobody else can ask for it
        self.assertTrue(me.api('deploy/cloudflare/share', {'on': True})['cloudflare']['shared'])
        got = view()
        self.assertEqual((got['connected'], got['from'], got['accounts']), (True, 'Harbor', cf.accounts))
        self.assertNotIn('access-', json.dumps(self.status(host)))
        self.connect(host, project='harbor')                                          # the name of the first site's project
        state = lambda: next(e for e in self.status(host)['envs'] if e['production'])
        cms.until(lambda: 'already a project called harbor' in (state()['setupError'] or ''), 'it took the project of another site')
        me.api('deploy/settings', {'project': 'basin'}, host=host)
        cms.until(lambda: 'basin' in cf.projects, 'no project was made')
        me.api('deploy/cloudflare/share', {'on': False})
        self.assertFalse(view()['connected'])
        self.assertIn('no longer shares', self.check(host)['error'])
        self.assertTrue(self.check()['ok'])


if __name__ == '__main__':
    unittest.main()
