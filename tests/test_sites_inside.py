"""Several sites inside one CMS (ee/sites/feature.py), from the outside: off it changes nothing; on, the first site stays as it
was, the others answer below its address or at their own, and one sign-in opens what a person may open and no more. With files always;
with MySQL too when CMS_TEST_MYSQL is host:port,user,password of a server it may use.
"""
import http.client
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
import time
import unittest

CMS = pathlib.Path(__file__).resolve().parent.parent
PASSWORD = secrets.token_urlsafe(18)
ME, ANN = 'boss@example.com', 'ann@example.com'
MYSQL = os.environ.get('CMS_TEST_MYSQL', '')


class Running:
    """A CMS of its own, and whoever asks it something."""

    def __init__(self, tmp, admin='/admin', **env):
        self.tmp, self.admin, self.more = tmp, admin, env
        self.home, self.sites = tmp / 'home', tmp / 'cms-sites'
        (self.home / 'site').mkdir(parents=True, exist_ok=True)
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.port = s.getsockname()[1]
        self.start()

    def start(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('CMS_', 'MYSQL', 'DATABASE_URL', 'DB_', 'DOCS_', 'RAILWAY_'))}
        env.update({'CMS_HOME': str(self.home), 'CMS_SITES_HOME': str(self.sites), 'CMS_ADMIN_PATH': self.admin, 'CMS_STOP_WITH_PARENT': '1',
                    'PYTHONDONTWRITEBYTECODE': '1', **self.more})
        if 'CMS_SITES_HOME' in self.more and not self.more['CMS_SITES_HOME']:
            env.pop('CMS_SITES_HOME')
        self.log = open(self.tmp / 'cms.log', 'a')
        self.proc = subprocess.Popen([sys.executable, str(CMS / 'server.py'), '--host', '127.0.0.1', '--port', str(self.port), '--no-browser'],
                                     stdin=subprocess.PIPE, stdout=self.log, stderr=self.log, env=env)
        self.until(lambda: self.ask('GET', self.admin + '/api/setup/status')[0] == 200, 'the CMS did not start')

    def stop(self):
        """As a deploy stops it: told to, and waited for."""
        if self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait(60)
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
        raise AssertionError(what + '\n' + (self.tmp / 'cms.log').read_text(encoding='utf-8', errors='replace')[-3000:])

    def ask(self, method, path, body=None, host='localhost', cookie='', **headers):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=60)
        try:
            c.request(method, path, body if body is None or isinstance(body, bytes) else json.dumps(body).encode(),
                      {'Host': f'{host}:{self.port}', 'X-CMS': '1', 'Cookie': cookie, **{k.replace('_', '-'): v for k, v in headers.items()}})
            r = c.getresponse()
            raw = r.read()
            self.headers = r.headers
            return r.status, raw
        finally:
            c.close()

    def sign_in(self, route, body):
        s, raw = self.ask('POST', f'{self.admin}/api/{route}', body)
        assert s == 200, (route, s, raw[:300])
        return Person(self, self.headers['Set-Cookie'].split(';')[0])


class Person:
    """Someone signed in at the first site, going from site to site as a browser does."""

    def __init__(self, cms, cookie):
        self.cms, self.jar = cms, {'localhost': cookie}

    def raw(self, method, path, body=None, host='localhost', **kw):
        return self.cms.ask(method, path, body, host=host, cookie=self.jar.get(host, ''), **kw)

    def api(self, route, body=None, ok=200, host='localhost'):
        s, raw = self.raw('GET' if body is None else 'POST', f'{self.cms.admin}/api/{route}', body, host=host)
        assert s == ok, (route, s, raw[:500])
        return json.loads(raw)

    def do(self, route, body, fails=False):
        job = self.api(route, body)['job']
        j = self.cms.until(lambda: (lambda x: x if x['state'] != 'running' else None)(self.api('sites/job?id=' + job)), route + ' took too long', 180)
        assert (j['state'] == 'failed') == fails, (route, j)
        return j['error'] if fails else j['result']

    def open(self, sid):
        """Follow the switcher to a site. Returns its host when that signed the person in, else the status of the answer."""
        s, _ = self.raw('GET', f'/_sites/go?id={sid}')
        if s != 302:
            return s
        to = re.match(r'http://([^:/]+):\d+(/.*)', self.cms.headers['Location'])
        self.last = to[2]
        s, _ = self.cms.ask('GET', to[2], host=to[1])
        if s == 302 and self.cms.headers.get('Set-Cookie'):
            self.jar[to[1]] = self.cms.headers['Set-Cookie'].split(';')[0]
            return to[1]
        return self.cms.headers.get('Location')

    def inside(self, host):
        return self.raw('GET', self.cms.admin + '/api/me', host=host)[0] == 200


class Base:
    admin, env = '/admin', {}

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix='cms-inside-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.cms = Running(self.tmp, self.admin, **self.env)
        self.addCleanup(self.close)
        self.me = self.cms.sign_in('setup/admin', {'email': ME, 'password': PASSWORD, 'siteName': 'Harbor', 'language': 'en'})

    def close(self):
        self.cms.stop()
        time.sleep(.5)

    apart = True                # each site at an address of its own; OneAddress below is the other way, and what a new install gets

    def on(self):
        self.me.api('sites/on', {'base': f'http://localhost:{self.cms.port}'})
        if self.apart:
            self.me.do('sites/settings/apart', {'apart': True})

    def create(self, name):
        return self.me.do('sites/sites/create', {'name': name, 'audience': 'Sailors', 'purpose': 'To sell berths'})['id']

    def app(self, person, *scopes):
        """An AI app (features/mcp.py), connected by this person with an access token. Its calls come in at the first site."""
        key = person.api('mcp/token', {'name': 'Claude', 'scopes': ['read', *scopes], 'days': 30})['token']

        def rpc(method, params, **kw):
            s, raw = self.cms.ask('POST', '/_mcp', {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}, Authorization='Bearer ' + key, **kw)
            self.assertEqual(s, 200, raw)
            return json.loads(raw)['result']

        def use(name, fails=False, /, **args):
            r = rpc('tools/call', {'name': name, 'arguments': args})
            self.assertEqual(r['isError'], fails, r)
            return r['content'][0]['text'] if fails else json.loads(r['content'][0]['text'])
        use.rpc, use.tools = rpc, lambda: {t['name']: t['inputSchema']['properties'] for t in rpc('tools/list', {})['tools']}
        return use

    def person(self, login=ANN, role='editor'):
        self.me.api('users', {'login': login, 'password': PASSWORD, 'role': role})
        return self.cms.sign_in('login', {'username': login, 'password': PASSWORD})


class WithFiles(Base, unittest.TestCase):
    env = {'CMS_ALLOW_FILES': '1'}

    def test_off_changes_nothing(self):
        cms, me = self.cms, self.me
        self.assertFalse(me.api('me')['sites'])
        self.assertFalse(me.api('sites/state')['on'])
        self.assertEqual(me.api('sites/menu'), {'sites': []})
        self.assertFalse(cms.sites.exists())
        self.assertEqual(cms.ask('GET', '/_sites/go?id=1')[0], 404)
        self.assertEqual(cms.ask('GET', '/_sites/menu?who=' + ME)[0], 404)
        me.api('sites/sites/create', {'name': 'Basin'}, ok=404)
        # every name leads to the one site, as before
        self.assertEqual(cms.ask('GET', '/admin/api/setup/status', host='basin.localhost')[0], 200)
        self.assertNotIn('modules', self.person().api('me'))

    def test_the_first_site_stays_as_it_was(self):
        cms, me = self.cms, self.me
        before = {f: f.read_bytes() for f in (cms.home / 'site').rglob('*') if f.is_file()}
        self.on()
        sid = self.create('Basin')
        self.assertTrue(me.api('me')['sites'])
        self.assertEqual(me.api('me')['settings']['siteName'], 'Harbor')
        self.assertEqual(before, {f: f.read_bytes() for f in (cms.home / 'site').rglob('*') if f.is_file()})
        host = me.open(sid)
        self.assertEqual(host, 'basin.localhost')
        self.assertEqual(me.api('me', host=host)['settings']['siteName'], 'Basin')
        self.assertEqual(me.api('me', host=host)['role'], 'owner')
        about = me.api('guidelines', host=host)['site']
        self.assertEqual((about['audience'], about['purpose']), ('Sailors', 'To sell berths'))
        me.api('sites/sites/create', {'name': 'Cove', 'audience': 'Sailors', 'purpose': ' '}, ok=400)
        # a page of one is not in the other, and the answer of a site comes through as the site gave it
        page = cms.sites / 'sites' / 'basin' / 'site' / 'index.html'
        page.write_text('<!doctype html><html><head><title>Basin home</title></head><body><h1>Basin home</h1></body></html>', encoding='utf-8')
        me.api('publish', {'note': 'test'}, host=host)
        self.assertIn(b'Basin home', cms.ask('GET', '/', host=host)[1])
        self.assertEqual(len(cms.headers.get_all('X-Content-Type-Options')), 1)
        self.assertNotIn(b'Basin home', cms.ask('GET', '/')[1])
        self.assertIn(b'There is no site here', cms.ask('GET', '/', host='nobody.localhost')[1])
        self.assertNotIn(b'There is no site here', cms.ask('GET', '/', host='www.localhost')[1])
        # off again: the others stop, the first is the only one; on again: they are back
        me.do('sites/off', {})
        self.assertFalse(me.api('me')['sites'])
        self.assertNotIn(b'Basin home', cms.ask('GET', '/', host=host)[1])
        self.on()
        cms.until(lambda: cms.ask('GET', '/', host=host)[0] == 200, 'the site did not come back')
        self.assertIn(b'Basin home', cms.ask('GET', '/', host=host)[1])
        # and they come back by themselves when the CMS is started again
        cms.stop()
        self.assertFalse(self.answers(cms.port))
        cms.start()
        cms.until(lambda: cms.ask('GET', '/', host=host)[0] == 200, 'the site did not start with the CMS')
        self.assertTrue(me.inside(host))

    def answers(self, port):
        with socket.socket() as s:
            return s.connect_ex(('127.0.0.1', port)) == 0

    def test_one_sign_in(self):
        cms, me = self.cms, self.me
        self.on()
        basin, cove = self.create('Basin'), self.create('Cove')
        ann = self.person()
        # nobody without a sign-in, and nobody who was not given the site
        self.assertEqual(cms.ask('GET', f'/_sites/go?id={basin}')[0], 302)
        self.assertEqual(cms.headers['Location'], f'/admin?site={basin}')
        self.assertEqual(ann.open(basin), 403)
        self.assertEqual(ann.open(999), 403)
        self.assertEqual([x['name'] for x in ann.api('sites/menu')['sites']], ['Harbor'])
        ann.api('sites/state', ok=403)
        ann.api('sites/site/access', {'id': basin, 'login': ANN, 'role': 'admin'}, ok=403)
        # given one site, with a role of its own there
        me.api('sites/site/access', {'id': basin, 'login': ANN, 'role': 'designer'})
        host = ann.open(basin)
        self.assertEqual(host, 'basin.localhost')
        self.assertEqual(ann.api('me', host=host)['role'], 'designer')
        self.assertEqual(ann.open(cove), 403)
        # the switcher, there and here
        menu = ann.api('sites/menu', host=host)
        self.assertEqual([(x['name'], x['current']) for x in menu['sites']], [('Harbor', False), ('Basin', True)])
        self.assertEqual(menu['all'], '')
        self.assertEqual(len(me.api('sites/menu')['sites']), 3)
        self.assertTrue(me.api('sites/menu')['all'])
        # a ticket works once, and only at the site it is for
        self.assertIn('error=', self.again(ann.last, host))
        ann.raw('GET', f'/_sites/go?id={basin}')
        ticket = cms.headers['Location'].split(str(cms.port))[1]
        self.assertIn('error=', self.again(ticket, 'cove.localhost'))
        # a sign-in of one site means nothing in another
        self.assertEqual(cms.ask('GET', '/admin/api/me', host='cove.localhost', cookie=ann.jar[host])[0], 401)
        # nobody outside can do what only the CMS may ask of a site
        for route, body in (('panel/enter', {'login': 'x@example.com', 'role': 'owner'}), ('panel/leave', {'login': ANN})):
            self.assertEqual(cms.ask('POST', '/admin/api/' + route, body, host=host)[0], 404)
            self.assertEqual(cms.ask('POST', '/admin/api/' + route, body, host=host, X_CMS_Panel='x')[0], 404)
            self.assertEqual(cms.ask('POST', '/admin/api/' + route, body)[0], 404)
        # another role; then no longer
        me.api('sites/site/access', {'id': basin, 'login': ANN, 'role': 'editor'})
        self.assertEqual(ann.api('me', host=host)['role'], 'editor')
        me.api('sites/site/access', {'id': basin, 'login': ANN, 'role': ''})
        self.assertFalse(ann.inside(host))
        self.assertEqual(ann.open(basin), 403)

    def again(self, path, host):
        self.cms.ask('GET', path, host=host)
        self.assertIsNone(self.cms.headers.get('Set-Cookie'))
        return self.cms.headers.get('Location') or ''

    def test_who_leaves_here_leaves_everywhere(self):
        cms, me = self.cms, self.me
        self.on()
        sid = self.create('Basin')
        ann, bob = self.person(role='admin'), self.person('bob@example.com')
        me.api('sites/site/access', {'id': sid, 'login': 'bob@example.com', 'role': 'editor'})
        host = ann.open(sid)
        self.assertEqual(ann.api('me', host=host)['role'], 'admin')
        bob.open(sid)
        self.assertTrue(ann.inside(host) and bob.inside(host))
        # someone the site has on its own list is not ours to remove
        me.open(sid)
        me.api('users', {'login': 'guest@example.com', 'password': PASSWORD, 'role': 'editor'}, host=host)
        # a role here is the role there, for who may open every site
        me.api('users', {'login': ANN, 'role': 'owner'})
        cms.until(lambda: ann.api('me', host=host)['role'] == 'owner', 'the new role did not reach the site', 40)
        me.api('users', {'login': ANN, 'role': 'editor'})
        me.api('users/delete', {'login': 'bob@example.com'})
        cms.until(lambda: not ann.inside(host) and not bob.inside(host), 'they can still open the site', 40)
        self.assertEqual(ann.open(sid), 403)
        self.assertTrue(me.inside(host))
        left = json.dumps(me.api('users', host=host))
        self.assertIn('guest@example.com', left)
        self.assertNotIn('bob@example.com', left)

    def test_a_new_email_takes_no_access_along(self):
        cms, me = self.cms, self.me
        self.on()
        sid = self.create('Basin')
        ann, bob = self.person(), self.person('bob@example.com')
        me.api('sites/site/access', {'id': sid, 'login': 'bob@example.com', 'role': 'editor'})
        me.do('sites/site/pause', {'id': sid})                          # so nothing can be told to the site meanwhile
        me.api('users/delete', {'login': 'bob@example.com'})
        ann.api('account/profile', {'email': 'bob@example.com', 'current': PASSWORD})
        me.do('sites/site/start', {'id': sid})
        self.assertEqual(ann.open(sid), 403)

    def test_mcp_recovery(self):
        self.me.api('mcp/switch', {'on': True})
        self.on()
        site = str(self.create('Basin'))
        use = self.app(self.me, 'write', 'sites', 'code')
        self.assertNotIn('restore_backup', self.app(self.me, 'code').tools())
        self.assertIn('primary', use('create_backup', True, site='0'))
        self.assertIn('no such backup', use('restore_backup', True, site=site, backup='missing', name='Archive'))
        t = use('import_site', site=site, name='Panel', html='<html><head><title>Panel</title></head><body>Draft</body></html>')
        use('apply_theme', site=site, id=t['id'])
        backup = use('create_backup', site=site)['backup']
        self.assertIn(backup, [b['name'] for b in use('list_backups', site=site)['items']])
        restored = use('restore_backup', site=site, backup=backup, name='Archive')
        self.assertNotEqual(restored['id'], site)
        for sid in (site, restored['id']):
            self.assertEqual(use('get_page', site=sid, path='/')['title'], 'Panel')
        self.assertNotEqual(use('get_page', site='0', path='/')['title'], 'Panel')

    def test_visualizations_of_another_site(self):
        self.me.api('mcp/switch', {'on': True})
        self.on()
        site = str(self.create('Drawn'))
        use = self.app(self.me, 'write', 'sites', 'code')
        files = [{'path': 'a.js', 'content': '1'}, {'path': 'a.html', 'content': '<p>Hi</p>'}]
        self.assertEqual(use('upload_visualization', site=site, name='Theirs', files=files)['on_site'], 'Drawn')
        key = use('start_visualization_upload', site=site, name='Sent there')['key']
        s, raw = self.cms.ask('POST', '/_mcp/upload', b'<!doctype html><html><body>x</body></html>', Authorization='Bearer ' + key)
        self.assertEqual((s, json.loads(raw)['on_site']), (200, 'Drawn'))
        names = lambda sid: {v['name'] for v in use('list_visualizations', site=sid)['visualizations']}
        self.assertTrue({'Theirs', 'Sent there'} <= names(site))
        self.assertFalse({'Theirs', 'Sent there'} & names('0'))

    def test_an_ai_app_makes_a_site_and_works_on_it(self):
        cms, me = self.cms, self.me
        me.api('mcp/switch', {'on': True})
        self.assertNotIn('sites', [s['id'] for s in me.api('mcp')['scopes']])                  # nothing new while there is one site
        self.on()
        self.assertIn('sites', [s['id'] for s in me.api('mcp')['scopes']])
        plain = self.app(me, 'write', 'publish')                                                # an app that was not given the other sites
        self.assertFalse({'list_sites', 'create_site'} & set(plain.tools()))
        self.assertNotIn('site', plain.tools()['edit_page'])
        self.assertIn('may not do this', plain('create_site', True, name='Basin', audience='a', purpose='b'))
        use = self.app(me, 'write', 'publish', 'sites')
        self.assertIn('site', use.tools()['edit_page'])
        self.assertIn('several sites', use.rpc('initialize', {'protocolVersion': '2025-11-25'})['instructions'])
        self.assertIn('purpose is missing', use('create_site', True, name='Basin', audience='Sailors'))
        made = use('create_site', name='Basin', audience='Sailors', purpose='To sell berths')
        self.assertIn('already a site', use('create_site', True, name='basin ', audience='Sailors', purpose='To sell berths'))
        self.assertIn('already a site', use('create_site', True, name='Harbor', audience='Sailors', purpose='To sell berths'))
        self.assertEqual([(s['id'], s['name']) for s in use('list_sites')['sites']], [('0', 'Harbor'), (made['id'], 'Basin')])
        self.assertIn('Sailors', use('get_guidelines', site=made['id'])['guidelines'])
        # what it does goes to the site it names, and nowhere else
        ours = (cms.home / 'site' / 'index.html').read_text(encoding='utf-8')
        got = use('create_page', site='Basin', path='berths', title='Berths', html='<!doctype html><html><head><title>x</title></head><body><h1>Berths for sale</h1></body></html>')
        self.assertEqual(got['on_site'], 'Basin')
        self.assertIn('basin.localhost', json.dumps(got))
        self.assertTrue((cms.sites / 'sites' / 'basin' / 'site' / 'berths.html').is_file() or (cms.sites / 'sites' / 'basin' / 'site' / 'berths' / 'index.html').is_file())
        self.assertNotIn('berths', json.dumps(use('list_pages')))
        self.assertEqual((use('get_site')['on_site'], use('get_site', site='0')['on_site'], use('get_site', site='Basin')['on_site']), ('Harbor', 'Harbor', 'Basin'))
        use('publish', site=made['id'])
        self.assertIn(b'Berths for sale', cms.ask('GET', '/berths/', host='basin.localhost')[1])
        self.assertEqual(ours, (cms.home / 'site' / 'index.html').read_text(encoding='utf-8'))
        host = me.open(int(made['id']))
        self.assertIn('Claude', json.dumps(me.api('activity', host=host)))                      # under the person's name, with the app beside it
        self.assertIn('may not edit code', use('create_page', True, site='Basin', path='x', title='X', html='<html><head></head><body><script>1</script></body></html>'))
        self.assertIn('no site called', use('get_site', True, site='Cove'))
        me.do('sites/site/pause', {'id': int(made['id'])})
        self.assertIn('paused', use('get_site', True, site='Basin'))
        me.do('sites/off', {})
        self.assertNotIn('list_sites', use.tools())
        self.assertNotIn('on_site', use('get_site'))

    def test_an_ai_app_reaches_only_the_sites_its_person_may_open(self):
        cms, me = self.cms, self.me
        me.api('mcp/switch', {'on': True})
        self.on()
        basin = self.create('Basin')
        self.create('Cove')
        ann = self.person()
        self.assertNotIn('sites', [s['id'] for s in ann.api('mcp')['scopes']])
        me.api('sites/site/access', {'id': basin, 'login': ANN, 'role': 'reviewer'})
        use = self.app(ann, 'write', 'sites')
        self.assertEqual([s['name'] for s in use('list_sites')['sites']], ['Harbor', 'Basin'])
        self.assertFalse({'create_site', 'create_backup', 'list_backups', 'restore_backup'} & set(use.tools()))
        self.assertIn('role', use('create_backup', True, site='Basin'))
        self.assertIn('role', use('create_site', True, name='New', audience='a', purpose='b'))
        self.assertIn('no site called', use('get_site', True, site='Cove'))
        self.assertIn('role', use('create_page', True, site='Basin', path='x', title='X', copy_from='/'))      # an editor here, a reviewer there
        me.api('sites/site/access', {'id': basin, 'login': ANN, 'role': ''})
        use('get_site')
        self.assertNotIn('list_sites', use.tools())
        self.assertTrue(use('get_site', True, site='Basin'))
        for host in ('localhost', 'basin.localhost'):                                           # nobody else may ask a site this way
            self.assertEqual(cms.ask('POST', '/admin/api/panel/tool', {'login': ME, 'tool': 'get_site', 'arguments': {}, 'scopes': ['read']}, host=host)[0], 404)

    def test_a_site_cannot_take_the_first_ones_domain(self):
        cms, me = self.cms, self.me
        me.api('settings', {'customDomain': 'harbor.example.com'})
        self.on()
        sid = self.create('Basin')
        host = me.open(sid)
        me.api('settings', {'customDomain': 'harbor.example.com'}, host=host)
        cms.until(lambda: me.api(f'sites/site?id={sid}')['taken'], 'the domain is not reported as taken', 40)
        self.assertEqual(list(me.api(f'sites/site?id={sid}')['taken'].values())[0], 'Harbor')
        me.api('settings', {'customDomain': 'basin.example.com'}, host=host)
        cms.until(lambda: b'Harbor' not in cms.ask('GET', '/', host='basin.example.com')[1] and me.api(f'sites/site?id={sid}')['domain'] == 'basin.example.com',
                  'the domain does not lead to the site', 40)


class Browser:
    """One person's browser at the CMS's address: every cookie goes to every site there, as in life."""

    def __init__(self, cms, cookie):
        self.cms, self.jar = cms, dict([cookie.split('=', 1)])

    def ask(self, method, path, body=None, **kw):
        got = self.cms.ask(method, path, body, cookie='; '.join(f'{k}={v}' for k, v in self.jar.items()), **kw)
        for line in self.cms.headers.get_all('Set-Cookie') or []:
            name, value = line.split(';')[0].split('=', 1)
            self.jar[name] = value
        return got

    def open(self, sid):
        """Through the switcher. Returns the path of the site's admin."""
        s, _ = self.ask('GET', f'/_sites/go?id={sid}')
        assert s == 302, s
        to = self.cms.headers['Location'].split(str(self.cms.port), 1)[1]
        s, _ = self.ask('GET', to)
        assert s == 302, s
        return self.cms.headers['Location']

    def api(self, at, route, body=None, ok=200):
        s, raw = self.ask('GET' if body is None else 'POST', f'{at}/api/{route}', body)
        assert s == ok, (at, route, s, raw[:400])
        return json.loads(raw)


class OneAddress(Base, unittest.TestCase):
    """Every site is managed at the address of the CMS, and no visitor sees a website there."""
    admin, env, apart = '/cms', {'CMS_ALLOW_FILES': '1'}, False

    def setUp(self):
        super().setUp()
        self.web = Browser(self.cms, self.me.jar['localhost'])

    def page(self, slug, name, body):
        (self.cms.sites / 'sites' / slug / 'site' / name).write_text(
            f'<!doctype html><html><head><title>{slug}</title></head><body>{body}</body></html>', encoding='utf-8')

    def test_the_sites_open_below_the_address(self):
        cms, web = self.cms, self.web
        self.on()
        basin, cove = self.create('Basin'), self.create('Cove')
        self.assertEqual((web.open(basin), web.open(cove)), ('/basin', '/cove'))
        self.assertEqual([web.api(at, 'me')['settings']['siteName'] for at in ('/cms', '/basin', '/cove')], ['Harbor', 'Basin', 'Cove'])
        self.assertEqual(web.ask('GET', '/basin')[0], 200)
        self.assertIn(b'/basin/app.js', web.ask('GET', '/basin/pages')[1])
        self.assertEqual(web.api('/basin', 'sites/menu')['sites'][0]['url'], f'http://localhost:{cms.port}/cms')
        self.assertEqual(web.api('/basin', 'me')['settings']['viewUrl'], '/basin/env/production/')
        row = next(s for s in web.api('/cms', 'sites/state')['sites'] if s['id'] == basin)
        self.assertEqual((row['live'], row['admin']), ('', f'http://localhost:{cms.port}/basin'))
        # signing out of one leaves the others signed in
        web.api('/cove', 'logout', {})
        self.assertEqual([web.ask('GET', at + '/api/me')[0] for at in ('/cms', '/basin', '/cove')], [200, 200, 401])

    def test_visitors_see_no_website_there(self):
        cms, web = self.cms, self.web
        self.on()
        at = web.open(self.create('Basin'))
        self.page('basin', 'index.html', '<h1>Basin home</h1>')
        web.api(at, 'publish', {'note': 'test'})
        for path in ('/basin', '/basin/', '/basin/index.html', '/basin/preview/', '/basin/env/production/', '/basin/env/production/index.html'):
            s, raw = cms.ask('GET', path)
            self.assertNotIn(b'Basin home', raw, path)
            if s == 200:
                self.assertIn('noindex', cms.headers['X-Robots-Tag'])
        self.assertIn(b'Basin home', web.ask('GET', '/basin/env/production/')[1])          # who signed in can look at what is published
        self.assertNotIn(b'Basin home', web.ask('GET', '/')[1])
        # at its own domain it is the website, without the admin
        web.api(at, 'settings', {'customDomain': 'basin.example.com'})
        cms.until(lambda: b'Basin home' in cms.ask('GET', '/', host='basin.example.com')[1], 'the domain does not lead to the site', 40)
        self.assertEqual(cms.ask('GET', '/basin', host='basin.example.com')[0], 404)
        self.assertEqual(web.api(at, 'me')['settings']['siteName'], 'Basin')

    def test_the_address_of_the_cms_as_domain_locks_nobody_out(self):
        self.on()
        at = self.web.open(self.create('Basin'))
        self.web.ask('POST', at + '/api/settings', {'customDomain': 'localhost'})
        self.assertEqual(self.web.ask('GET', at + '/api/me')[0], 200)

    def test_sign_ins_are_kept_apart(self):
        cms, web = self.cms, self.web
        self.on()
        basin, cove = self.create('Basin'), self.create('Cove')
        web.open(basin), web.open(cove)
        first, b, c = web.jar['cms_session'], web.jar[f'cms_session-s{basin}'], web.jar[f'cms_session-s{cove}']
        self.assertEqual(len({first, b, c}), 3)
        me = lambda at, cookie: cms.ask('GET', at + '/api/me', cookie=cookie)[0]
        self.assertEqual(me('/basin', f'cms_session-s{basin}={b}'), 200)
        for at, cookie in (('/basin', f'cms_session={first}'), ('/basin', f'cms_session={b}'), ('/basin', f'cms_session-s{cove}={c}'),
                           ('/basin', f'cms_session-s{basin}={c}'), ('/cms', f'cms_session-s{basin}={b}'), ('/cms', f'cms_session={b}')):
            self.assertEqual(me(at, cookie), 401, (at, cookie.split('=')[0]))
        # over https, with the name browsers protect
        cms.ask('GET', f'/_sites/go?id={basin}', cookie=f'cms_session={first}')
        to = cms.headers['Location'].split(str(cms.port), 1)[1]
        cms.ask('GET', to, X_Forwarded_Proto='https')
        self.assertRegex(cms.headers['Set-Cookie'], rf'^__Host-cms_session-s{basin}=[^;]+; Path=/; .*Secure$')
        # nobody outside can do what only the CMS may ask of a site
        for route in ('panel/enter', 'panel/leave', 'panel/tool'):
            self.assertEqual(cms.ask('POST', '/basin/api/' + route, {'login': 'x@example.com', 'role': 'owner'}, X_CMS_Panel='x')[0], 404)

    def test_google_comes_back_to_the_site_that_asked(self):
        cms, web = self.cms, self.web
        self.on()
        basin = self.create('Basin')
        web.open(basin)
        web.jar[f'cms_state-s{basin}'] = 'abc'
        # the answer of the site itself: it knows the state, and has no client to trade the code with
        web.ask('GET', '/api/auth/google/callback?state=abc&error=denied')
        self.assertIn('/basin?error=', cms.headers['Location'])
        web.ask('GET', '/api/auth/google/callback?state=other&error=denied')
        self.assertIn('/cms?error=', cms.headers['Location'])

    def test_drafts_find_their_own_files(self):
        cms, web = self.cms, self.web
        self.on()
        web.open(self.create('Basin'))
        self.page('basin', 'index.html', '<form action="/_forms/submit"></form><img src="/media/a.txt">')
        media = cms.sites / 'sites' / 'basin' / 'site' / 'media'
        media.mkdir(exist_ok=True)
        (media / 'a.txt').write_text('of basin', encoding='utf-8')
        at = f'http://localhost:{cms.port}'
        self.assertIn(b'src="/basin/preview/media/a.txt"', web.ask('GET', '/basin/preview/')[1])
        s, _ = web.ask('GET', '/media/a.txt?v=1', Referer=at + '/basin/preview/')               # as a script or srcset asks
        self.assertEqual((s, cms.headers['Location']), (302, '/basin/preview/media/a.txt?v=1'))
        self.assertEqual(web.ask('GET', '/basin/preview/media/a.txt')[1], b'of basin')
        web.ask('GET', '/media/a.txt', Referer=at + '/basin/env/staging/about/')
        self.assertEqual(cms.headers['Location'], '/basin/env/staging/media/a.txt')
        for kw in ({}, {'Referer': at + '/cms/preview/'}, {'Referer': 'http://else.example/basin/preview/'}, {'Referer': at + '/basin/', 'Sec_Fetch_Mode': 'navigate'}):
            self.assertNotEqual(web.ask('GET', '/media/a.txt', **kw)[0], 302, kw)

    def test_what_answers_without_a_sign_in(self):
        """Forms, the visit counter, invitations, AI apps: at the CMS's address, below the site's name."""
        cms, web = self.cms, self.web
        self.on()
        at = web.open(self.create('Basin'))
        base = f'http://localhost:{cms.port}'
        s, raw = cms.ask('GET', '/basin/_team/invite?token=x')
        self.assertIn('error', json.loads(raw))
        self.assertIn('application/json', cms.headers['Content-Type'])
        self.assertIn(b"'/basin/_team/invite?", cms.ask('GET', '/basin/invite.js')[1])
        self.assertIn('application/json', (cms.ask('GET', '/cms/_team/invite?token=x'), cms.headers['Content-Type'])[1])
        web.api(at, 'stats/settings', {'endpoint': base})
        self.assertEqual(web.api(at, 'stats/settings')['endpoint'], base + '/basin/_cms/e')
        self.assertNotIn(cms.ask('POST', '/basin/_cms/e', {})[0], (404, 405))
        self.assertNotIn(cms.ask('POST', '/basin/_forms/submit', {})[0], (404, 405))
        # from a draft, the way to other sites still leads to the CMS itself
        self.assertNotEqual(web.ask('GET', '/_sites/go?id=99', Referer=base + '/basin/preview/')[0], 404)
        # an AI app finds its way to this site, and not to the first one
        self.assertEqual(cms.ask('POST', '/basin/_mcp', {})[0], 404)
        web.api(at, 'mcp/switch', {'on': True})
        self.assertEqual(cms.ask('POST', '/_mcp', {})[0], 404)
        self.assertEqual(cms.ask('POST', '/basin/_mcp', {})[0], 401)
        self.assertIn(f'"{base}/.well-known/oauth-protected-resource/basin/_mcp"', cms.headers['WWW-Authenticate'])
        r = json.loads(cms.ask('GET', '/.well-known/oauth-protected-resource/basin/_mcp')[1])
        self.assertEqual((r['resource'], r['authorization_servers']), (base + '/basin/_mcp', [base + '/basin']))
        for path in ('/.well-known/oauth-authorization-server/basin', '/basin/.well-known/oauth-authorization-server'):
            r = json.loads(cms.ask('GET', path)[1])
            self.assertEqual((r['issuer'], r['token_endpoint']), (base + '/basin', base + '/basin/_mcp/token'))
        key = web.api(at, 'mcp/token', {'name': 'Claude', 'scopes': ['read'], 'days': 30})['token']
        s, raw = cms.ask('POST', '/basin/_mcp', {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'get_site', 'arguments': {}}},
                         Authorization='Bearer ' + key)
        self.assertIn('Basin', json.loads(raw)['result']['content'][0]['text'])

    def test_a_name_that_is_taken(self):
        (self.cms.home / 'site' / 'guides').mkdir()
        (self.cms.home / 'site' / 'pricing.html').write_text('x', encoding='utf-8')
        self.on()
        paths = [self.web.open(self.create(name)) for name in ('Guides', 'Pricing', 'cms', 'Media')]
        self.assertEqual(paths, ['/guides-2', '/pricing-2', '/cms-2', '/media-2'])

    def test_to_an_address_of_its_own_and_back(self):
        me, web = self.me, self.web
        self.on()
        sid = self.create('Basin')
        self.assertEqual(web.open(sid), '/basin')
        me.do('sites/settings/apart', {'apart': True})
        self.assertTrue(me.api('sites/settings')['apart'])
        host = me.open(sid)
        self.assertEqual(host, 'basin.localhost')
        self.assertTrue(me.inside(host))
        self.assertEqual(self.cms.ask('GET', '/basin/api/me')[0], 404)
        me.do('sites/settings/apart', {'apart': False})
        self.assertEqual(web.open(sid), '/basin')


class Moved(Base, unittest.TestCase):
    """The admin at another path, as it often is on a server."""
    admin, env = '/cms', {'CMS_ALLOW_FILES': '1'}

    def test_everything_moves_with_it(self):
        self.on()
        sid = self.create('Basin')
        self.assertIn('/cms/api/auth/site', (self.me.raw('GET', f'/_sites/go?id={sid}'), self.cms.headers['Location'])[1])
        host = self.me.open(sid)
        self.assertTrue(self.me.inside(host))
        self.assertTrue(self.me.api('sites/menu', host=host)['sites'][0]['url'].endswith('/cms'))
        s, js = self.cms.ask('GET', '/cms/ee/sites/section.js')
        self.assertEqual(s, 200)
        self.assertNotIn(b"'/admin/common.js'", js)
        for bad in ('/cms/ee/sites/../feature.py', '/cms/ee/sites/%2e%2e/feature.py', '/cms/ee/sites/feature.py', '/cms/ee/../server.py'):
            self.assertEqual(self.cms.ask('GET', bad)[0], 404, bad)


@unittest.skipUnless(MYSQL, 'CMS_TEST_MYSQL is not set')
class WithMySQL(Base, unittest.TestCase):
    """The CMS's own connection makes the databases of the other sites, when it may."""

    @property
    def env(self):
        host, user, password = MYSQL.split(',')
        self.name = 'cms_inside_' + secrets.token_hex(4)
        sys.path.insert(0, str(CMS))
        self.addCleanup(sys.path.remove, str(CMS))
        self.sql(f'CREATE DATABASE `{self.name}`')
        self.addCleanup(self.sql, f'DROP DATABASE `{self.name}`')
        host, port = host.split(':')
        return {'CMS_DB_HOST': host, 'CMS_DB_PORT': port, 'CMS_DB_USER': user, 'CMS_DB_PASSWORD': password, 'CMS_DB_NAME': self.name}

    def sql(self, text):
        import mysqlstore
        host, user, password = MYSQL.split(',')
        db = mysqlstore.connect({'host': host.split(':')[0], 'port': host.split(':')[1], 'user': user, 'password': password, 'name': '',
                                 'prefix': 'cms_', 'tls': 'preferred', 'socket': ''})
        try:
            return db.query(text) if text.startswith('S') else db.execute(text)
        finally:
            db.close()

    def test_own_connection(self):
        me = self.me
        self.on()
        self.assertFalse(me.api('sites/state')['needsDatabase'])
        self.assertTrue(me.api('sites/settings')['mysql']['own'])
        sid = self.create('Basin')
        self.assertTrue(me.inside(me.open(sid)))
        self.assertNotIn(MYSQL.split(',')[2].encode(), (self.cms.sites / 'panel.db').read_bytes())
        me.api('mcp/switch', {'on': True})
        use = self.app(me, 'write', 'sites')
        made = use('create_site', name='Cove', audience='Sailors', purpose='To sell berths')
        self.assertEqual(use('get_site', site=made['id'])['on_site'], 'Cove')
        me.do('sites/site/delete', {'id': sid, 'name': 'Basin'})
        me.do('sites/site/purge', {'id': sid, 'name': 'Basin'})


if __name__ == '__main__':
    unittest.main()
