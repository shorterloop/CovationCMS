"""AI apps (features/mcp.py), tested from the outside: starts the CMS in a temporary folder and talks to it as an app does.

    python3 -m unittest discover tests
"""
import base64
import hashlib
import io
import zipfile
import http.client
import json
import os
import pathlib
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse

CMS = pathlib.Path(__file__).resolve().parent.parent
OWNER, EDITOR, REVIEWER = 'owner@example.com', 'editor@example.com', 'reviewer@example.com'
PASSWORD = secrets.token_urlsafe(16)
MODERN = '2026-07-28'
BACK = 'http://127.0.0.1:4711/callback'


def setUpModule(extra=None):
    global home, port, proc, owner
    home = tempfile.mkdtemp(prefix='cms-mcp-test-')
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CMS_', 'MYSQL', 'DOCS_', 'ADMIN_PATH', 'R2_'))}
    log = open(os.path.join(home, 'server.log'), 'w')
    proc = subprocess.Popen([sys.executable, str(CMS / 'server.py'), '--port', str(port), '--no-browser'], cwd=home, stdout=log, stderr=log,
                            env={**env, 'CMS_HOME': home, 'CMS_ALLOW_FILES': '1', **(extra or {})})
    log.close()
    for _ in range(150):
        try:
            if request('GET', '/admin/api/setup/status')[0] == 200:
                break
        except OSError:
            pass
        time.sleep(.1)
    owner = Person()
    owner.post('setup/admin', {'email': OWNER, 'password': PASSWORD, 'siteName': 'Test site', 'language': 'en'})
    for login, role in ((EDITOR, 'editor'), (REVIEWER, 'reviewer')):
        owner.post('users', {'login': login, 'role': role, 'password': PASSWORD, 'name': login.split('@')[0]})


def tearDownModule():
    proc.terminate()
    proc.wait(10)
    shutil.rmtree(home, ignore_errors=True)


def request(method, path, body=None, headers=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=60)
    c.request(method, path, body=body, headers=headers or {})
    r = c.getresponse()
    raw = r.read()
    c.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, raw


class Person:
    """Someone signed in to the admin."""

    def __init__(self, login=None, password=None):
        self.cookie = ''
        if login:
            self.post('login', {'username': login, 'password': password or PASSWORD})

    def call(self, method, route, body=None):
        s, h, raw = request(method, '/admin/api/' + route, json.dumps(body) if body is not None else ('' if method == 'POST' else None),
                            {'X-CMS': '1', 'Content-Type': 'application/json', 'Cookie': self.cookie})
        if 'set-cookie' in h:
            self.cookie = h['set-cookie'].split(';')[0]
        return s, json.loads(raw) if raw[:1] in b'{[' else raw.decode('utf-8', 'replace')

    def post(self, route, body):
        s, out = self.call('POST', route, body)
        if s != 200:
            raise AssertionError(f'{route}: {s} {out}')
        return out

    def page(self, path):
        return request('GET', path, headers={'Cookie': self.cookie})[2].decode('utf-8', 'replace')

    def get(self, route):
        s, out = self.call('GET', route)
        if s != 200:
            raise AssertionError(f'{route}: {s} {out}')
        return out


def form(path, **fields):
    s, _, raw = request('POST', path, urllib.parse.urlencode(fields), {'Content-Type': 'application/x-www-form-urlencoded'})
    return s, json.loads(raw)


def register(name='Test app', uris=(BACK,)):
    s, _, raw = request('POST', '/_mcp/register', json.dumps({'client_name': name, 'redirect_uris': list(uris)}), {'Content-Type': 'application/json'})
    return s, json.loads(raw)


def asking(cid, verifier, redirect=BACK, **more):
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    return {'client_id': cid, 'redirect_uri': redirect, 'response_type': 'code', 'code_challenge': challenge, 'code_challenge_method': 'S256',
            'resource': f'http://127.0.0.1:{port}/_mcp', 'state': 'xyz', **more}


def connect(person, scopes, name='Test app'):
    """The whole sign-in, as an app and a person do it."""
    cid, verifier = register(name)[1]['client_id'], secrets.token_urlsafe(48)
    to = person.post('mcp/answer', {'request': asking(cid, verifier), 'allow': True, 'scopes': scopes})['redirect']
    got = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(to).query))
    s, keys = form('/_mcp/token', grant_type='authorization_code', code=got['code'], redirect_uri=BACK, client_id=cid, code_verifier=verifier)
    assert s == 200, keys
    return App(keys['access_token'], keys, cid)


class App:
    """A connected app. Speaks the 2026-07-28 protocol, or the one before it with modern=False."""

    def __init__(self, token, keys=None, cid=''):
        self.token, self.keys, self.cid = token, keys or {}, cid

    def rpc(self, method, params=None, modern=True, headers=None, rid=1, **kw):
        params = dict(params or {})
        h = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'Authorization': 'Bearer ' + self.token}
        if modern:
            params['_meta'] = {'io.modelcontextprotocol/protocolVersion': MODERN, 'io.modelcontextprotocol/clientInfo': {'name': 't', 'version': '1'},
                               'io.modelcontextprotocol/clientCapabilities': {}}
            h |= {'MCP-Protocol-Version': MODERN, 'Mcp-Method': method}
            if 'name' in params:
                h['Mcp-Name'] = params['name']
        h |= headers or {}
        msg = {'jsonrpc': '2.0', 'id': rid, 'method': method, 'params': params}
        if rid is None:
            msg.pop('id')
        s, hh, raw = request('POST', '/_mcp', json.dumps(msg), {k: v for k, v in h.items() if v is not None})
        return s, json.loads(raw) if raw else None

    def tools(self):
        return {t['name'] for t in self.rpc('tools/list')[1]['result']['tools']}

    def use(self, name, /, **args):
        """(worked, the facts or the error, the long text)"""
        s, out = self.rpc('tools/call', {'name': name, 'arguments': args})
        r = out['result']
        text = r['content'][0]['text']
        return (False, text, '') if r['isError'] else (True, json.loads(text), r['content'][1]['text'] if len(r['content']) > 1 else '')

    def ok(self, name, /, **args):
        ok, facts, text = self.use(name, **args)
        assert ok, facts
        return (facts, text) if text else facts


class A_Off(unittest.TestCase):
    def test_nothing_answers_until_switched_on(self):
        for method, path in (('POST', '/_mcp'), ('GET', '/_mcp'), ('GET', '/_mcp/authorize'), ('POST', '/_mcp/register'), ('POST', '/_mcp/token'),
                             ('GET', '/.well-known/oauth-protected-resource'), ('GET', '/.well-known/oauth-authorization-server')):
            self.assertEqual(request(method, path, '{}' if method == 'POST' else None)[0], 404, path)
        self.assertEqual(Person(EDITOR).call('POST', 'mcp/switch', {'on': True})[0], 403)
        self.assertTrue(owner.post('mcp/switch', {'on': True})['on'])


class B_SignIn(unittest.TestCase):
    def test_discovery(self):
        s, h, raw = request('POST', '/_mcp', '{}')
        self.assertEqual(s, 401)
        where = h['www-authenticate'].split('resource_metadata="')[1].split('"')[0]
        meta = json.loads(request('GET', urllib.parse.urlsplit(where).path)[2])
        self.assertEqual(meta['resource'], f'http://127.0.0.1:{port}/_mcp')
        server = json.loads(request('GET', '/.well-known/oauth-authorization-server')[2])
        self.assertEqual(server['issuer'], meta['authorization_servers'][0])
        self.assertEqual(server['code_challenge_methods_supported'], ['S256'])

    def test_authorize_goes_to_the_admin(self):
        s, h, _ = request('GET', '/_mcp/authorize?client_id=a&state=b&evil=c')
        self.assertEqual((s, h['location']), (302, '/admin/mcp?connect=1&client_id=a&state=b'))

    def test_what_the_person_sees_and_deny(self):
        cid = register('Claude')[1]['client_id']
        q = asking(cid, 'v' * 50)
        self.assertEqual(owner.get('mcp/request?' + urllib.parse.urlencode(q)), {'name': 'Claude', 'site': '', 'goesTo': 'this computer', 'local': True})
        to = owner.post('mcp/answer', {'request': q, 'allow': False})['redirect']
        self.assertIn('error=access_denied', to)
        self.assertIn('state=xyz', to)

    def test_bad_requests_are_refused(self):
        cid, v = register()[1]['client_id'], 'v' * 50
        for change in ({'client_id': cid[:-2] + 'xx'}, {'redirect_uri': 'https://evil.example/'}, {'code_challenge_method': 'plain'}, {'code_challenge': ''},
                       {'response_type': 'token'}, {'resource': 'https://other.example/_mcp'}, {'redirect_uri': 'http://127.0.0.1:4711/other'}):
            s, out = owner.call('POST', 'mcp/answer', {'request': {**asking(cid, v), **change}, 'allow': True, 'scopes': ['read']})
            self.assertEqual(s, 400, change)
        self.assertEqual(Person().call('POST', 'mcp/answer', {'request': asking(cid, v), 'allow': True})[0], 401)

    def test_return_addresses(self):
        for bad in ('javascript:alert(1)', 'http://evil.example/cb', 'data:text/html,x', 'https://a@evil.example/', 'https://x.example/#f', '', 'file:///etc/passwd'):
            self.assertEqual(register(uris=[bad])[0], 400, bad)
        for good in ('https://claude.ai/api/mcp/auth_callback', 'cursor://anysphere.cursor-mcp/oauth/callback', 'http://localhost/callback'):
            self.assertEqual(register(uris=[good])[0], 201, good)
        cid = register(uris=['http://localhost/callback'])[1]['client_id']          # a program picks its port each time
        owner.get('mcp/request?' + urllib.parse.urlencode(asking(cid, 'v' * 50, 'http://localhost:53111/callback')))

    def test_codes_work_once_and_need_the_verifier(self):
        cid, v = register()[1]['client_id'], secrets.token_urlsafe(48)

        def code():
            to = owner.post('mcp/answer', {'request': asking(cid, v), 'allow': True, 'scopes': []})['redirect']
            return urllib.parse.parse_qs(urllib.parse.urlsplit(to).query)['code'][0]
        base = {'grant_type': 'authorization_code', 'redirect_uri': BACK, 'client_id': cid}
        one = code()
        self.assertEqual(form('/_mcp/token', code=one, code_verifier='w' * 50, **base)[1]['error'], 'invalid_grant')
        self.assertEqual(form('/_mcp/token', code=one, code_verifier=v, **base)[1]['error'], 'invalid_grant')
        self.assertEqual(form('/_mcp/token', code=code(), code_verifier=v, **{**base, 'redirect_uri': BACK + 'x'})[1]['error'], 'invalid_grant')
        s, keys = form('/_mcp/token', code=code(), code_verifier=v, **base)
        self.assertEqual((s, keys['scope']), (200, 'read'))

    def test_refresh_and_revoke(self):
        a = connect(owner, ['read'])
        s, new = form('/_mcp/token', grant_type='refresh_token', refresh_token=a.keys['refresh_token'], client_id=a.cid)
        self.assertEqual(s, 200)
        self.assertNotEqual(new['refresh_token'], a.keys['refresh_token'])
        self.assertEqual(App(new['access_token']).rpc('tools/list')[0], 200)
        self.assertEqual(form('/_mcp/token', grant_type='refresh_token', refresh_token=new['refresh_token'], client_id='someone')[0], 400)
        self.assertEqual(App(new['refresh_token']).rpc('tools/list')[0], 401)          # a refresh key is no access key
        self.assertEqual(form('/_mcp/revoke', token=new['refresh_token'])[0], 200)
        self.assertEqual(App(new['access_token']).rpc('tools/list')[0], 401)

    def test_no_key_is_stored(self):
        a = connect(owner, ['read'])
        for p in pathlib.Path(home, 'cms-data').rglob('*'):
            if p.is_file():
                data = p.read_bytes()
                self.assertNotIn(a.token.encode(), data, p)
                self.assertNotIn(a.keys['refresh_token'].encode(), data, p)

    def test_access_tokens(self):
        t = owner.post('mcp/token', {'name': 'Nightly job', 'scopes': ['write'], 'days': 30})
        self.assertIn('edit_page', App(t['token']).tools())
        self.assertNotIn('token', json.dumps([c for c in owner.get('mcp')['connections'] if c['id'] == t['connection']['id']]).replace('"kind": "token"', ''))
        self.assertEqual(owner.call('POST', 'mcp/token', {'name': 'x', 'scopes': [], 'days': 9999})[0], 400)
        owner.post('mcp/disconnect', {'id': t['connection']['id']})
        self.assertEqual(App(t['token']).rpc('tools/list')[0], 401)

    def test_new_password_disconnects(self):
        login = 'changes@example.com'
        owner.post('users', {'login': login, 'role': 'editor', 'password': PASSWORD})
        p = Person(login)
        a = connect(p, ['read'])
        self.assertEqual(a.rpc('tools/list')[0], 200)
        p.post('password', {'current': PASSWORD, 'password': secrets.token_urlsafe(18)})
        self.assertEqual(a.rpc('tools/list')[0], 401)

    def test_removed_person_disconnects(self):
        login = 'leaves@example.com'
        owner.post('users', {'login': login, 'role': 'editor', 'password': PASSWORD})
        a = connect(Person(login), ['read'])
        owner.post('users/delete', {'login': login})
        self.assertEqual(a.rpc('tools/list')[0], 401)

    def test_others_connections(self):
        a = connect(Person(EDITOR), ['read'], 'Editors app')
        row = next(c for c in owner.get('mcp')['connections'] if c['name'] == 'Editors app')
        self.assertFalse(row['mine'])
        self.assertEqual(owner.call('POST', 'mcp/access', {'id': row['id'], 'scopes': ['write']})[0], 400)
        self.assertNotIn('Editors app', [c['name'] for c in Person(REVIEWER).get('mcp')['connections']])
        self.assertEqual(Person(REVIEWER).call('POST', 'mcp/disconnect', {'id': row['id']})[0], 400)
        owner.post('mcp/disconnect', {'id': row['id']})
        self.assertEqual(a.rpc('tools/list')[0], 401)


class C_Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = connect(owner, ['read'])

    def test_modern(self):
        s, out = self.app.rpc('server/discover')
        r = out['result']
        self.assertEqual((s, r['resultType'], r['cacheScope']), (200, 'complete', 'private'))
        self.assertIn(MODERN, r['supportedVersions'])
        self.assertIn('io.modelcontextprotocol/serverInfo', r['_meta'])
        r = self.app.rpc('tools/list')[1]['result']
        self.assertEqual(r['resultType'], 'complete')
        self.assertIsInstance(r['ttlMs'], int)

    def test_guidelines(self):
        owner.post('guidelines', {'audience': 'Bakers', 'purpose': 'To sell ovens', 'voice': '- Never shout', 'words': [{'avoid': 'synergy'}]})
        app = connect(owner, ['read', 'write'])
        got = app.ok('get_guidelines')
        self.assertIn('Never shout', json.dumps(got))
        app.ok('set_audience', path='index.html', audience='Journalists', purpose='')
        self.assertIn('Journalists', json.dumps(app.ok('get_guidelines', path='/')))
        self.assertIn('call get_guidelines', json.dumps(self.app.rpc('server/discover')[1]))
        owner.post('guidelines/voice', {'on': True, 'guide': 'Explain how it works.'})
        app.ok('set_audience', path='index.html', audience='', purpose='', type='docs')
        got = json.dumps(app.ok('get_guidelines', path='/'))
        self.assertIn('Explain how it works.', got)
        self.assertIn('Documentation', got)
        owner.post('guidelines/voice', {'on': False})
        got = app.ok('check_page', path='index.html')                            # no key here: it says so, and does not pass
        self.assertIn('Claude', got['not_checked'])

    def test_edit_guidelines(self):
        owner.post('guidelines', {'audience': 'Bakers', 'purpose': 'To sell ovens', 'content': '- An oven is $500', 'words': [{'avoid': 'synergy', 'times': 2}]})
        owner.post('guidelines/voice', {'on': True, 'guide': 'Explain how it works.', 'facts': '- Price: $500 a month.', 'repeats': 5})
        app = connect(owner, ['read', 'write'])
        app.ok('edit_guidelines', section='facts', edits=[{'old_text': '$500', 'new_text': '$417'}])
        app.ok('edit_guidelines', section='content', edits=[{'old_text': '$500', 'new_text': '$417'}])
        app.ok('edit_guidelines', section='layout', text='- One column')
        got = app.ok('get_guidelines')['guidelines']
        for x in ('Price: $417 a month.', 'An oven is $417', 'One column', 'Explain how it works.', 'synergy'):
            self.assertIn(x, got)
        self.assertNotIn('$500', got)
        v, g = owner.get('guidelines/voice'), owner.get('guidelines')['site']           # the rest is as it was
        self.assertEqual((v['on'], v['repeats'], len(v['dimensions']) > 5), (True, 5, True))
        self.assertEqual((g['audience'], g['words'][0]['times']), ('Bakers', 2))
        for wrong in ({'section': 'facts'}, {'section': 'facts', 'text': 'x', 'edits': [{'old_text': '$417', 'new_text': 'x'}]}, {'section': 'words', 'text': 'x'},
                      {'section': 'facts', 'edits': [{'old_text': 'not there', 'new_text': 'x'}]}, {'section': 'audience', 'text': ''}, {'section': 'layout', 'text': 'x' * 8001}):
            self.assertFalse(app.use('edit_guidelines', **wrong)[0], wrong)
        self.assertEqual(app.ok('get_guidelines')['guidelines'], got)
        self.assertFalse(connect(owner, ['read']).use('edit_guidelines', section='layout', text='x')[0])
        owner.post('guidelines/voice', {'on': False})

    def test_modern_headers_must_match(self):
        for h in ({'Mcp-Method': None}, {'Mcp-Method': 'tools/call'}, {'MCP-Protocol-Version': None}, {'MCP-Protocol-Version': '2025-11-25'}):
            s, out = self.app.rpc('tools/list', headers=h)
            self.assertEqual((s, out['error']['code']), (400, -32020), h)
        s, out = self.app.rpc('tools/call', {'name': 'get_site'}, headers={'Mcp-Name': 'publish'})
        self.assertEqual((s, out['error']['code']), (400, -32020))
        encoded = '=?base64?' + base64.b64encode(b'get_site').decode() + '?='
        self.assertEqual(self.app.rpc('tools/call', {'name': 'get_site'}, headers={'Mcp-Name': encoded})[0], 200)

    def test_modern_errors(self):
        s, out = self.app.rpc('resources/list')
        self.assertEqual((s, out['error']['code']), (404, -32601))
        s, out = self.app.rpc('initialize')
        self.assertEqual(s, 404)
        s, out = self.app.rpc('tools/list', modern=False, headers={'MCP-Protocol-Version': '2030-01-01'})
        self.assertEqual((s, out['error']['code']), (400, -32022))
        self.assertIn(MODERN, out['error']['data']['supported'])

    def test_before(self):
        for v in ('2025-11-25', '2025-06-18', '2025-03-26'):
            r = self.app.rpc('initialize', {'protocolVersion': v, 'capabilities': {}, 'clientInfo': {'name': 't', 'version': '1'}}, modern=False)[1]['result']
            self.assertEqual((r['protocolVersion'], r['serverInfo']['name']), (v, 'covation-cms'))
        self.assertEqual(self.app.rpc('initialize', {'protocolVersion': '2024-11-05'}, modern=False)[1]['result']['protocolVersion'], '2025-11-25')
        self.assertEqual(self.app.rpc('notifications/initialized', modern=False, rid=None), (202, None))
        self.assertEqual(self.app.rpc('ping', modern=False)[1]['result'], {})
        r = self.app.rpc('tools/list', modern=False, headers={'MCP-Protocol-Version': '2025-06-18'})[1]['result']
        self.assertEqual(list(r), ['tools'])
        s, out = self.app.rpc('nope', modern=False)
        self.assertEqual((s, out['error']['code']), (200, -32601))

    def test_http(self):
        h = {'Authorization': 'Bearer ' + self.app.token, 'Content-Type': 'application/json'}
        s, _, raw = request('POST', '/_mcp', json.dumps([{'jsonrpc': '2.0', 'id': 1, 'method': 'ping'}, {'jsonrpc': '2.0', 'method': 'notifications/x'}]), h)
        self.assertEqual((s, len(json.loads(raw))), (200, 1))
        self.assertEqual(request('POST', '/_mcp', 'nonsense', h)[0], 400)
        self.assertEqual(request('POST', '/_mcp', '{"a":1}', h)[0], 400)
        self.assertEqual(request('GET', '/_mcp', headers=h)[0], 405)
        self.assertEqual(request('DELETE', '/_mcp', headers=h)[0], 405)
        self.assertEqual(self.app.rpc('tools/list', headers={'Origin': 'https://evil.example'})[0], 403)
        self.assertEqual(self.app.rpc('tools/list', headers={'Origin': f'http://127.0.0.1:{port}'})[0], 200)

    def test_arguments(self):
        for args in ({'path': 5}, {}, {'path': 'index.html', 'evil': 1}, {'path': 'index.html', 'format': 'pdf'}, {'path': 'index.html', 'offset': -1},
                     {'path': '../cms-data/settings.json'}, {'path': 'nope.html'}):
            self.assertFalse(self.app.use('get_page', **args)[0], args)
        self.assertEqual(self.app.rpc('tools/call', {'name': 'nope'})[1]['error']['code'], -32602)


class D_Tools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.read = connect(owner, ['read'], 'Reader')
        cls.write = connect(owner, ['read', 'write'], 'Writer')
        cls.all = connect(owner, ['read', 'write', 'code', 'publish'], 'Everything')

    def test_scopes_and_roles(self):
        self.assertIn('get_site', self.read.tools())
        self.assertNotIn('edit_page', self.read.tools())
        self.assertFalse(self.read.use('edit_page', path='index.html', edits=[{'old_text': 'a', 'new_text': 'b'}])[0])
        self.assertNotIn('publish', self.write.tools())
        self.assertNotIn('edit_file', self.write.tools())
        self.assertLess(self.write.tools(), self.all.tools())
        reviewer = connect(Person(REVIEWER), ['read', 'write', 'code', 'publish'])      # asks for more than the role has
        self.assertNotIn('edit_page', reviewer.tools())
        self.assertNotIn('edit_file', reviewer.tools())

    def test_role_change_counts_at_once(self):
        login = 'demoted@example.com'
        owner.post('users', {'login': login, 'role': 'admin', 'password': PASSWORD})
        a = connect(Person(login), ['write', 'code'])
        self.assertIn('edit_file', a.tools())
        owner.post('users', {'login': login, 'role': 'reviewer'})
        self.assertNotIn('edit_file', a.tools())
        self.assertFalse(a.use('edit_file', path='x.css', content='a{}')[0])

    def test_every_read_tool_answers(self):
        site = self.read.ok('get_site')
        self.assertEqual(site['site'], 'Test site')
        pages = self.read.ok('list_pages')
        self.assertGreater(pages['total'], 0)
        first = self.read.ok('list_pages', limit=1)
        self.assertEqual((len(first['items']), first['next_offset']), (1, 1))
        facts, html = self.read.ok('get_page', path='index.html')
        self.assertIn('<html', html)
        self.assertEqual(self.read.ok('get_page', path='/')[0]['path'], 'index.html')
        self.assertNotIn('<', self.read.ok('get_page', path='index.html', format='text')[1][:50])
        self.assertGreater(self.read.ok('search_site', query=facts['title'].split()[0])['total'], 0)
        for name, args in (('list_posts', {}), ('list_posts', {'collection': 'glossary'}), ('list_post_options', {}), ('list_media', {}), ('list_changes', {}),
                           ('list_page_versions', {'path': 'index.html'}), ('get_publish_status', {})):
            self.read.ok(name, **args)

    def test_page_life(self):
        w = self.write
        made = w.ok('create_page', path='services/consulting', title='Consulting & more', copy_from='index.html')
        path = made['path']
        facts, html = w.ok('get_page', path=path)
        self.assertEqual(facts['title'], 'Consulting & more')
        self.assertFalse(w.use('edit_page', path=path, edits=[{'old_text': 'not there at all', 'new_text': 'x'}])[0])
        self.assertFalse(w.use('edit_page', path=path, edits=[{'old_text': '<', 'new_text': 'x'}])[0])
        w.ok('edit_page', path=path, edits=[{'old_text': '</title>', 'new_text': ' edited</title>'}])
        self.assertIn('Consulting &amp; more edited</title>', w.ok('get_page', path=path)[1])
        w.ok('set_page_seo', path=path, description='A description from an app')
        self.assertEqual(w.ok('get_page', path=path)[0]['search_details']['description'], 'A description from an app')
        w.ok('set_page_seo', path=path, key_facts=['Consulting costs $417 a month.', 'It takes a week.'])
        seen = w.ok('get_page', path=path)[0]['search_details']
        self.assertEqual((seen['facts'], seen['description']), (['Consulting costs $417 a month.', 'It takes a week.'], 'A description from an app'))
        self.assertFalse(w.use('set_page_seo', path=path, key_facts=['x' * 301])[0])
        self.assertIn('A description from an app', owner.page('/admin/preview/services/consulting'))
        self.assertIn(path, [c['path'] for c in w.ok('list_changes')['items']])
        versions = w.ok('list_page_versions', path=path)['items']
        self.assertTrue(versions)
        w.ok('restore_page_version', path=path, version=versions[-1]['id'])
        w.ok('rename_page', path=path, to='services/advice')
        new = next(p['path'] for p in w.ok('list_pages')['items'] if 'advice' in p['path'])
        w.ok('delete_page', path=new)
        self.assertFalse(w.use('get_page', path=new)[0])

    def test_scripts_need_the_code_scope(self):
        path = self.write.ok('create_page', path='safe', title='Safe', copy_from='index.html')['path']
        for bad in ('<script>fetch("/admin/api/users")</script>', '<img src=x onerror=alert(1)>', '<a href="java&#115;cript:alert(1)">x</a>',
                    '<a href=" java\nscript:alert(1)">x</a>', '<iframe srcdoc="<b>x</b>"></iframe>', '<svg/onload=alert(1)>', '<SCRIPT SRC=//evil.example/x.js></SCRIPT>',
                    '<base href="https://evil.example/">', '<object data="x"></object>', '<script>alert(1)', '<a href="data:text/html,x">x</a>',
                    '<form><button formaction="javascript:x()">b</button></form>', '<!-- --!><img src=x onerror=alert(2)>'):
            ok, why, _ = self.write.use('edit_page', path=path, edits=[{'old_text': '</body>', 'new_text': bad + '</body>'}])
            self.assertFalse(ok, bad)
            self.assertIn('code', why)
        self.write.ok('edit_page', path=path, edits=[{'old_text': '</body>', 'new_text': '<p>one = two</p><script type="application/ld+json">{"a":1}</script></body>'}])
        self.assertFalse(self.write.use('create_page', path='bad', title='x', html='<html><head><title></title></head><body onload=x()></body></html>')[0])
        self.all.ok('edit_page', path=path, edits=[{'old_text': '</body>', 'new_text': '<script>let a=1</script></body>'}])
        self.write.ok('delete_page', path=path)

    def test_posts(self):
        w, a = self.write, self.all
        made = w.ok('save_post', title='Hello from an app', body='<p>First words.</p><h2>More</h2><script>alert(1)</script>', tags=['news'], seo_description='Short')
        self.assertEqual(made['status'], 'draft')
        facts, body = w.ok('get_post', id=made['id'])
        self.assertNotIn('<script', body)
        self.assertIn('First words.', body)
        self.assertFalse(w.use('save_post', id=made['id'], status='published')[0])
        w.ok('save_post', id=made['id'], body_edits=[{'old_text': 'First words.', 'new_text': 'Second words.'}])
        facts, body = w.ok('get_post', id=made['id'])
        self.assertIn('Second words.', body)
        self.assertEqual((facts['tags'], facts['seo']['description']), (['news'], 'Short'))
        self.assertEqual(a.ok('save_post', id=made['id'], status='published')['status'], 'published')
        # without the publish scope a live post does not change: the new words wait in the editor
        r = w.ok('save_post', id=made['id'], title='Changed title')
        self.assertIn('waits in the editor', r['note'])
        r = w.ok('save_post', id=made['id'], excerpt='Changed excerpt')
        facts, body = w.ok('get_post', id=made['id'])
        self.assertEqual((facts['title'], facts['excerpt']), ('Changed title', 'Changed excerpt'))
        self.assertIn('Second words.', body)
        live = owner.get(f'blog/item?coll=posts&id={made["id"]}')['item']
        self.assertEqual((live['title'], live['status']), ('Hello from an app', 'published'))
        self.assertFalse(w.use('save_post', id=made['id'], status='draft')[0])
        self.assertFalse(w.use('delete_post', id=made['id'])[0])
        a.ok('delete_post', id=made['id'])

    def test_posts_are_cleaned(self):
        bad = '<p onclick=x()>a</p><img src=x onerror=alert(1)><a href="javascript:x()">b</a><iframe srcdoc="<script>1</script>"></iframe>'
        for coll, field in (('posts', 'body'), ('glossary', 'body'), ('glossary', 'definition')):
            made = self.write.ok('save_post', collection=coll, title='Cleaned', **{field: bad})
            it = owner.get(f'blog/item?coll={coll}&id={made["id"]}')['item']
            for word in ('onclick', 'onerror', 'javascript:', 'srcdoc', '<script'):
                self.assertNotIn(word, it.get(field) or '', (coll, field))

    def test_media(self):
        png = base64.b64encode(b'\x89PNG\r\n\x1a\n' + bytes.fromhex('0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082')).decode()
        m = self.write.ok('upload_media', name='dot.png', data=png, alt='A dot')
        row = next(x for x in self.write.ok('list_media', query='dot')['items'] if x['path'] == m['path'])
        self.assertEqual((row['alt'], row['kind']), ('A dot', 'image'))
        self.write.ok('set_media_alt', path=m['path'], alt='One dot')
        svg = base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><script>alert(2)</script></svg>').decode()
        self.assertFalse(self.write.use('upload_media', name='x.svg', data=svg)[0])
        for url in ('http://example.com/a.png', 'https://127.0.0.1/a.png', 'https://localhost/a.png', 'https://169.254.169.254/latest/meta-data/', 'https://[::1]/a.png'):
            self.assertFalse(self.write.use('upload_media', name='a.png', url=url)[0], url)
        self.assertFalse(self.write.use('upload_media', name='../../evil.py', data=png)[0])

    def test_code(self):
        self.all.ok('edit_file', path='assets/app-test.css', content='a{color:red}')
        self.all.ok('edit_file', path='assets/app-test.css', edits=[{'old_text': 'red', 'new_text': 'blue'}])
        self.assertEqual(self.all.ok('get_file', path='assets/app-test.css')[1], 'a{color:blue}')
        self.assertFalse(self.all.use('edit_file', path='assets/app-test.css', content='x')[0])
        self.assertFalse(self.all.use('edit_file', path='../cms-data/settings.json', content='{}')[0])
        self.assertGreater(self.all.ok('list_files', query='css')['total'], 0)
        self.assertFalse(self.write.use('discard_changes', path='assets/app-test.css')[0])
        self.all.ok('discard_changes', path='assets/app-test.css')

    def test_publish(self):
        path = self.all.ok('create_page', path='from-an-app', title='From an app', copy_from='index.html')['path']
        site = self.all.ok('get_site')
        r = self.all.ok('publish', paths=[path], note='From the test')
        self.assertEqual(r['published_to'], site['publish_goes_to'])
        self.assertNotIn(path, [c['path'] for c in self.all.ok('list_changes')['items']])
        self.assertFalse(self.all.use('publish', paths=[])[0])
        self.assertFalse(self.all.use('publish', environment='nope')[0])

    def test_publishing_keeps_blank_lines_in_code_samples(self):
        sample = '<pre><code><b>one</b>\n\n<b>two</b>\n  \n  <b>three</b></code></pre>'
        path = self.all.ok('create_page', path='code-sample', title='Sample', copy_from='index.html')['path']
        _, old = self.all.ok('get_page', path=path)
        self.all.ok('edit_page', path=path, edits=[{'old_text': old, 'new_text':
                    '<!doctype html>\n<html lang="en"><head>\n<title>Sample</title>\n<link rel="canonical" href="/code-sample/">\n'
                    f'<meta property="og:title" content="Sample">\n<meta property="og:url" content="/code-sample/">\n</head>\n<body><main>{sample}</main></body></html>\n'}])
        self.all.ok('publish', paths=[path], note='A code sample')
        self.assertIn(sample, request('GET', '/code-sample/')[2].decode().replace('\r\n', '\n'))

    def test_the_log_names_person_and_app(self):
        self.write.ok('create_page', path='logged', title='Logged', copy_from='index.html')
        rows = owner.get('activity')
        rows = rows if isinstance(rows, list) else rows.get('items') or rows.get('entries')
        self.assertTrue([r for r in rows if r.get('via') == 'Writer' and r['user'] == OWNER], rows[:3])
        self.assertFalse([r for r in rows if 'cms_' in json.dumps(r)])


class D_Transfer(unittest.TestCase):
    def test_url_capture(self):
        from features._mcp_recovery import page_zip
        html = '<html><body><a href="#faq">FAQ</a><a href="/panel/apply">Join</a><img src="logo.svg"></body></html>'
        raw = page_zip(html, 'https://example.org/research/?private=value')
        page = zipfile.ZipFile(io.BytesIO(raw)).read('index.html').decode()
        self.assertIn('href="#faq"', page)
        self.assertIn('https://example.org/panel/apply', page)
        self.assertIn('https://example.org/research/logo.svg', page)
        self.assertNotIn('private=value', page)

    def test_round_trip(self):
        reader = connect(owner, ['read'], 'Read drafts')
        app = connect(owner, ['read', 'write', 'code'], 'Site recovery')
        self.assertFalse({'apply_theme', 'import_site', 'export_site'} & reader.tools())
        self.assertIn('validate_site', reader.tools())
        html = '<html><head><title>Recovered</title></head><body><h1>Research</h1><a href="/gone/">X</a><img src="/missing.jpg"></body></html>'
        before = app.ok('get_page', path='/')[0]['title']
        self.assertFalse(app.use('import_site', name='bad', data='YWJj')[0])
        self.assertFalse(app.use('import_site', name='bad', url='http://localhost/')[0])
        self.assertFalse(app.use('apply_theme', id='absent')[0])
        self.assertFalse(app.use('import_site', name='bad', html=html, url='https://example.com/')[0])
        self.assertFalse(app.use('import_site', name='bad', url='https://127.0.0.1/')[0])
        t = app.ok('import_site', name='Research', html=html)
        self.assertEqual(app.ok('get_page', path='/')[0]['title'], before)
        self.assertIn(t['id'], [x['id'] for x in reader.ok('list_themes')['items']])
        app.ok('apply_theme', id=t['id'])
        self.assertEqual(app.ok('get_page', path='/')[0]['title'], 'Recovered')
        issues = reader.ok('validate_site')
        self.assertTrue({'missing-asset', 'link-broken'} <= {i['code'] for i in issues['items']}, issues)
        app.ok('edit_file', path='large.js', content='//' + secrets.token_hex(60000))
        out = app.ok('export_site')
        self.assertIn('next_offset', out)
        self.assertFalse(app.use('export_site', offset=out['next_offset'], sha256='wrong')[0])
        data = base64.b64decode(out['data'])
        while 'next_offset' in out:
            out = app.ok('export_site', offset=out['next_offset'], sha256=out['sha256'])
            data += base64.b64decode(out['data'])
        self.assertEqual(hashlib.sha256(data).hexdigest(), out['sha256'])
        self.assertIn(b'Research', zipfile.ZipFile(io.BytesIO(data)).read('index.html'))
        self.assertEqual(app.ok('import_site', name='Copy', data=base64.b64encode(data).decode())['pages'], 1)


class E_OwnDomain(unittest.TestCase):
    def test_nothing_answers_on_the_sites_own_domain(self):
        owner.post('settings', {**owner.get('settings'), 'customDomain': 'www.harbor.example'})
        for method, path in (('POST', '/_mcp'), ('GET', '/_mcp/authorize'), ('POST', '/_mcp/token'), ('GET', '/.well-known/oauth-authorization-server')):
            self.assertEqual(request(method, path, '{}' if method == 'POST' else None, {'Host': 'www.harbor.example'})[0], 404, path)


if __name__ == '__main__':
    unittest.main()
