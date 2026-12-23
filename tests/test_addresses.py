"""Page addresses without a trailing slash on Cloudflare Pages, and the sitemap every publish writes, from the outside: a CMS in
a temporary folder publishes a small site, and the built files are read the way Cloudflare Pages serves them.

    python3 -m unittest tests.test_addresses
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
PASSWORD = secrets.token_urlsafe(16)
SITE = 'https://harbor.example'


def request(method, path, body=None, headers=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=60)
    c.request(method, path, body=body, headers=headers or {})
    r = c.getresponse()
    raw = r.read()
    c.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, raw.decode('utf-8', 'replace')


def post(route, body=None):
    s, h, raw = request('POST', '/admin/api/' + route, json.dumps(body or {}), {'X-CMS': '1', 'Content-Type': 'application/json', 'Cookie': cookie[0]})
    if s != 200:
        raise AssertionError(f'{route}: {s} {raw}')
    if 'set-cookie' in h:
        cookie[0] = h['set-cookie'].split(';')[0]
    return json.loads(raw)


def page(rel, body, head=''):
    f = home / 'site' / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{rel}</title>{head}</head><body><main><h1>{rel}</h1>{body}</main></body></html>',
                 encoding='utf-8')


def built(rel):
    f = home / 'published' / rel
    return f.read_text(encoding='utf-8') if f.is_file() else None


def setUpModule():
    global home, port, proc, cookie
    cookie = ['']
    home = pathlib.Path(tempfile.mkdtemp(prefix='cms-addresses-test-'))
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CMS_', 'MYSQL', 'DOCS_', 'ADMIN_PATH', 'R2_', 'ANTHROPIC'))}
    with open(home / 'server.log', 'w') as log:
        proc = subprocess.Popen([sys.executable, str(CMS / 'server.py'), '--port', str(port), '--no-browser'], cwd=home, stdout=log, stderr=log,
                                env={**env, 'CMS_HOME': str(home), 'CMS_ALLOW_FILES': '1'})
    for _ in range(150):
        try:
            if request('GET', '/admin/api/setup/status')[0] == 200:
                break
        except OSError:
            pass
        time.sleep(.1)
    post('setup/admin', {'email': 'owner@example.com', 'password': PASSWORD, 'siteName': 'Harbor', 'language': 'en', 'audience': 'Sailors', 'purpose': 'To book a berth'})
    post('settings', {'siteUrl': SITE, 'liveIndexing': False})
    post('sitewide/settings', {'hostingProvider': 'cloudflare'})
    page('index.html', '<a href="/pricing/">Prices</a><a href="docs/index.html#top">Docs</a><a href="/plain.html">Plain</a>')
    page('pricing/index.html', '<img src="boat.png"><a href="../docs/">Docs</a><a href="#berths">Berths</a>', '<style>.a{background:url(sail.png)}</style>')
    (home / 'site/pricing/boat.png').write_bytes(b'boat')
    (home / 'site/pricing/sail.png').write_bytes(b'sail')
    page('docs/index.html', '<a href="start/">Start</a>')
    page('docs/start/index.html', '<a href="../">Up</a><a href="../../pricing/index.html">Prices</a>')
    page('plain.html', 'x')
    page('secret/index.html', 'x', '<meta name="robots" content="noindex">')
    post('urls/redirects', {'from': '/old-prices', 'to': '/pricing', 'code': 301})
    post('urls/slash', {'trailingSlash': False})
    post('publish', {'note': 'without a slash'})


def tearDownModule():
    proc.terminate()
    proc.wait(10)
    shutil.rmtree(home, ignore_errors=True)


class WithoutASlash(unittest.TestCase):
    def test_folder_pages_become_files_cloudflare_serves_without_a_slash(self):
        for rel in ('pricing', 'docs', 'docs/start', 'plain'):
            self.assertIsNotNone(built(rel + '.html'), rel)
            self.assertIsNone(built(rel + '/index.html'), rel)
            self.assertNotIn('http-equiv="refresh"', built(rel + '.html'))
        self.assertIsNotNone(built('index.html'))

    def test_links_canonicals_and_redirects_use_the_same_address(self):
        text = {rel: built(rel + '.html') for rel in ('index', 'pricing', 'docs', 'docs/start')}
        self.assertRegex(text['pricing'], rf'<link rel="?canonical"? href="?{SITE}/pricing["> ]')
        hrefs = {rel: re.findall(r'<a href="?([^"> ]+)', t) for rel, t in text.items()}
        self.assertEqual(hrefs['index'], ['/pricing', '/docs#top', '/plain'])
        self.assertEqual(hrefs['pricing'], ['/docs', '#berths'])
        self.assertEqual(hrefs['docs'], ['/docs/start'])
        self.assertEqual(hrefs['docs/start'], ['/docs', '/pricing'])
        self.assertIn('/old-prices  /pricing  301', built('_redirects'))

    def test_files_next_to_a_page_are_still_found(self):
        self.assertRegex(built('pricing.html'), r'src="?/pricing/boat\.')
        self.assertRegex(built('pricing.html'), r'url\([\'"]?/pricing/sail\.')
        self.assertTrue((home / 'published/pricing/boat.png').is_file())

    def test_this_server_answers_them_too(self):
        for path in ('/pricing', '/docs', '/docs/start'):
            s, _, text = request('GET', path)
            self.assertEqual((path, s), (path, 200))
            s, h, _ = request('GET', path + '/')
            self.assertEqual((s, h.get('location')), (301, path))

    def test_an_address_cannot_leave_the_site(self):
        (home / 'published.html').write_text('outside', encoding='utf-8')
        (home / 'outside.html').write_text('outside', encoding='utf-8')
        for path in ('/../published', '/%2e%2e/published', '/../outside', '/..%2foutside', '/pricing/../../outside', '/../outside.html', '/..%5coutside'):
            self.assertNotIn('outside', request('GET', path)[2], path)

    def test_a_sitemap_is_written_while_the_site_is_hidden(self):
        locs = re.findall(r'<loc>(.*?)</loc>', built('sitemap.xml'))
        for path in ('/', '/pricing', '/docs', '/docs/start', '/plain'):
            self.assertEqual(locs.count(SITE + path), 1, path)
        self.assertNotIn(SITE + '/secret', locs)
        self.assertIn('noindex', built('pricing.html'))
        self.assertEqual(built('robots.txt').split(), ['User-agent:', '*', 'Disallow:', '/'])


class ZWithASlash(unittest.TestCase):
    """Runs last: the setting goes back."""

    def test_going_back_to_a_slash(self):
        post('urls/slash', {'trailingSlash': True})
        post('publish', {'note': 'with a slash'})
        self.assertIsNotNone(built('pricing/index.html'))
        self.assertIn(f'<loc>{SITE}/pricing/</loc>', built('sitemap.xml'))
        self.assertIn('/old-prices  /pricing/  301', built('_redirects'))

        # and with nothing to list, the sitemap is empty but there
        for f in (home / 'site').rglob('*.html'):
            f.write_text(f.read_text(encoding='utf-8').replace('</title>', '</title><meta name="robots" content="noindex">', 1), encoding='utf-8')
        post('publish', {'note': 'nothing to list'})
        self.assertIn('</urlset>', built('sitemap.xml'))
        self.assertNotIn('<loc>', built('sitemap.xml'))


if __name__ == '__main__':
    unittest.main()
