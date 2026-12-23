"""The pictures in sitemap.xml: what a page is about, each picture once.

    python3 -m unittest tests.test_sitemap
"""
import pathlib
import re
import sys
import tempfile
import types
import unittest
from unittest import mock

CMS = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CMS))
from features import _urls_build as build  # noqa: E402

SITE = 'https://example.com'


def page(content, share=''):
    og = f'<meta property="og:image" content="{share}">' if share else ''
    return f'<html><head>{og}</head><body><header><img src="/img/menu.webp"></header><main>{content}</main><footer><img src="/img/foot.webp"></footer></body></html>'


def pictures(pages):
    """{path: the pictures the sitemap lists for it} for built pages given as {path: html}."""
    with tempfile.TemporaryDirectory() as d:
        reg = {'pages': {}}
        for path, text in pages.items():
            rel = (path.strip('/') + '/index.html').lstrip('/')
            f = pathlib.Path(d) / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding='utf-8')
            reg['pages'][path] = {'path': path, 'url': SITE + path, 'file': rel, 'inSitemap': True}
        ctx = types.SimpleNamespace(PROD='production', noindex=lambda env: False)
        with mock.patch.object(build, 'CTX', ctx), mock.patch.object(build.core, 'primary', lambda: SITE), \
                mock.patch.object(build.core, 'stamp_tz', lambda t: t):
            xml = build.sitemap_files(reg, pathlib.Path(d))['sitemap.xml']
    return {re.search(r'<loc>(.*?)</loc>', u).group(1)[len(SITE):]: [i[len(SITE):] for i in re.findall(r'<image:loc>(.*?)</image:loc>', u)]
            for u in re.findall(r'<url>(.*?)</url>', xml, re.S)}


class Pictures(unittest.TestCase):
    def test_header_and_footer_pictures_are_left_out(self):
        self.assertEqual(pictures({'/': page('<img src="/img/a.webp">')}), {'/': ['/img/a.webp']})

    def test_logos_and_icons_are_left_out(self):
        got = pictures({'/': page('<img src="/img/logos/acme.webp"><img src="/img/acme-logo.png"><img src="/img/x.svg"><img src="/img/logout-screen.png">')})
        self.assertEqual(got['/'], ['/img/logout-screen.png'])

    def test_the_dark_copy_of_a_picture_is_left_out(self):
        got = pictures({'/': page('<img src="/img/app.1111111111.webp"><img src="/img/app-dark.2222222222.webp"><img src="/img/cave-dark.webp">')})
        self.assertEqual(got['/'], ['/img/app.1111111111.webp', '/img/cave-dark.webp'])

    def test_a_picture_on_several_pages_is_listed_once(self):
        got = pictures({'/': page('<img src="/img/a.webp">'), '/b/': page('<img src="/img/a.webp"><img src="/img/b.webp">')})
        self.assertEqual(got, {'/': ['/img/a.webp'], '/b/': ['/img/b.webp']})

    def test_a_share_picture_belongs_to_its_own_page(self):
        got = pictures({'/blog/': page('<img src="/img/post.webp">'), '/blog/post/': page('', share='/img/post.webp')})
        self.assertEqual(got, {'/blog/': [], '/blog/post/': ['/img/post.webp']})


if __name__ == '__main__':
    unittest.main()
