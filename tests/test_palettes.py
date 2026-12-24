"""Colour themes (features/palettes.py): finding a site's colours, putting a theme on them, and keeping light and dark apart.

    python3 -m unittest discover tests
"""
import http.server
import json
import os
import pathlib
import re
import sys
import threading
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from features import _palettes as pal  # noqa: E402
from tests import test_mcp as base  # noqa: E402

CSS = """:root,[data-theme='light']{--page:#f4f7fb;--surface:#fcfdff;--card:#ffffff;--hairline:#e4e6ea;--border:#dde0e4;--text-strong:#1d2229;--text:#31363d;--muted:#5a5e65;
--brand:#445dad;--brand-soft-line:#8ba5df;--logo-ink:#0c0c0b;--color-bg-page:var(--page);--color-brand-fill:var(--brand);--on-brand:#fff;--success:#296944}
[data-theme='dark']{--color-bg-page:#141619;--page:var(--color-bg-page);--surface:#1b1d20;--card:#202225;--hairline:#242629;--border:#2b2c30;--text-strong:#e7e8eb;--text:#bfc1c6;--muted:#94969b}
body{background:var(--color-bg-page);color:var(--text)}"""
PAGE = '<!doctype html><html data-theme="light"><head><title>T</title><link rel="stylesheet" href="/look.css"></head><body><h1>Hello</h1></body></html>'
asked = []


class Claude(http.server.BaseHTTPRequestHandler):
    answer = {}

    def do_POST(self):
        asked.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
        raw = json.dumps({'id': 'm', 'type': 'message', 'role': 'assistant', 'model': 'claude-opus-5-5', 'stop_reason': 'end_turn',
                          'content': [{'type': 'text', 'text': json.dumps(Claude.answer)}], 'usage': {'input_tokens': 1000, 'output_tokens': 1000}}).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):
        pass


def setUpModule():
    global stub
    stub = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Claude)
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    before = {k: os.environ.get(k) for k in ('ANTHROPIC_API_KEY', 'ANTHROPIC_BASE_URL')}
    os.environ.update(ANTHROPIC_API_KEY='test', ANTHROPIC_BASE_URL=f'http://127.0.0.1:{stub.server_address[1]}')
    try:
        base.setUpModule()
    finally:
        for k, v in before.items():
            os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)
    site = pathlib.Path(base.home) / 'site'
    site.mkdir(exist_ok=True)
    (site / 'index.html').write_text(PAGE, encoding='utf-8')
    (site / 'look.css').write_text(CSS, encoding='utf-8')


def tearDownModule():
    base.tearDownModule()
    stub.shutdown()
    stub.server_close()


def site_of(css):
    light, darks, sels = pal.read_vars(css)
    sel = max(darks, key=lambda s: len(darks[s]), default='')
    return {'light': pal._side(light), 'dark': pal._side({**light, **darks[sel]}) if sel else None, 'sel': sel, 'lightSel': sels}


class Colours(unittest.TestCase):
    def test_numbers_there_and_back(self):
        for c in ((68, 93, 173), (0, 0, 0), (255, 255, 255), (196, 80, 28)):
            self.assertEqual(pal.to_rgb(pal.to_lab(c)), c)
        self.assertEqual(pal.parse('rgba(1, 2, 3, .5)'), (1, 2, 3, .5))
        self.assertEqual(pal.parse('#fff'), (255, 255, 255, 1))
        self.assertEqual(pal.parse('color-mix(in srgb, #000 50%, #fff)')[:3], (128, 128, 128))
        self.assertIsNone(pal.parse('10px'))

    def test_every_ready_made_theme_can_be_read(self):
        for t in pal.ready_made():
            for look in ('light', 'dark'):
                c = {k: pal.parse(v) for k, v in t[look].items()}
                self.assertEqual(set(c), set(pal.THEME_ROLES))
                for text, backs, least in (('heading', 'page section card soft', 7), ('body', 'page section card soft', 4.5), ('quiet', 'page section card soft', 4.5),
                                           ('link', 'page section card soft brandTint', 4.5), ('onBrand', 'brandFill', 4.5)):
                    for b in backs.split():
                        self.assertGreaterEqual(pal.contrast(c[text], c[b]), least, f'{t["name"]} {look}: {text} on {b}')

    def test_text_that_cannot_be_read_is_moved(self):
        side = {'page': '#ffffff', 'body': '#eeeeee', 'brandFill': '#ffee00', 'onBrand': '#ffffff'}
        out, n = pal.readable(side)
        self.assertGreaterEqual(pal.contrast(pal.parse(out['body']), (255, 255, 255)), 4.5)
        self.assertGreaterEqual(pal.contrast(pal.parse(out['onBrand']), pal.parse(out['brandFill'])), 4.5)
        self.assertEqual(out['brandFill'], '#ffee00')
        self.assertEqual(n, 2)


class Reading(unittest.TestCase):
    def test_finds_the_colours_of_both_looks(self):
        s = site_of(CSS)
        self.assertTrue(pal.usable(s))
        now = pal.current(s)
        self.assertEqual((now['light']['page'], now['dark']['page']), ('#f4f7fb', '#141619'))
        self.assertEqual((now['light']['brandFill'], now['dark']['brandFill']), ('#445dad', '#445dad'))

    def test_the_sites_own_colours_change_nothing(self):
        s = site_of(CSS)
        self.assertEqual(pal.variables(s, pal.current(s)), {'light': {}, 'dark': {}})

    def test_says_which_variables_a_colour_moves(self):
        s = site_of(CSS)
        u, now = pal.uses(s), pal.current(s)
        for look in ('light', 'dark'):
            for role in now[look]:
                moved = set(pal.variables(s, {look: {role: '#ff0000'}})[look])
                if look == 'dark':                          # dark also repeats what light changes; nothing changed there
                    self.assertFalse(pal.variables(s, {look: {role: '#ff0000'}})['light'])
                self.assertEqual(moved, set(u[look][role]), (look, role))

    def test_relatives_follow_and_logos_do_not(self):
        s = site_of(CSS)
        v = pal.variables(s, {'light': {'brandFill': '#17653c', 'border': '#ddd0c0'}})['light']
        self.assertEqual(v['--brand'], '#17653c')
        self.assertGreater(pal.parse(v['--brand-soft-line'])[1], pal.parse(v['--brand-soft-line'])[2])      # was blue, is green
        self.assertNotIn('--logo-ink', v)
        self.assertGreater(pal.to_lab(pal.parse(v['--hairline']))[0], pal.to_lab(pal.parse(v['--border']))[0])   # still the lighter line
        self.assertNotIn('--page', v)

    def test_light_never_reaches_dark(self):
        s = site_of(CSS)
        v = pal.variables(s, {'light': {'page': '#fff0e0', 'body': '#402010', 'brandFill': '#aa2200'}})
        for n, x in v['light'].items():
            self.assertEqual(v['dark'][n], s['dark']['vals'][n])
        self.assertEqual(v['dark']['--page'], 'var(--color-bg-page)')
        v = pal.variables(s, {'dark': {'page': '#001020'}})
        self.assertEqual(v['light'], {})
        self.assertEqual(v['dark']['--color-bg-page'], '#001020')

    def test_dark_by_device_by_class_and_not_at_all(self):
        for dark, sel in (('@media (prefers-color-scheme: dark){:root{--page:#111;--text:#eee}}', '@media'), ('.dark{--page:#111;--text:#eee}', '.dark')):
            s = site_of(':root{--page:#fff;--text:#222;--brand:#0055cc}' + dark)
            self.assertEqual(s['sel'], sel)
            css = pal.stylesheet(s, **pal.variables(s, {'light': {'page': '#fafafa'}, 'dark': {'page': '#101418'}}))
            self.assertIn(':root { --page: #fafafa; }', css)
            self.assertIn('--page: #101418;', css.split('\n')[1])
        s = site_of(':root{--c-bg:#fff;--c-text:#222;--c-brand:#0055cc}')
        self.assertTrue(pal.usable(s))
        self.assertIsNone(s['dark'])

    def test_only_plain_colours_are_kept(self):
        self.assertEqual(pal.clean({'light': {'other': '#111111'}}), {})
        for bad in ('red;}', 'var(--x)', '#12', 'url(x)'):
            with self.assertRaises(ValueError):
                pal.clean({'light': {'page': bad}})


class FromOutside(unittest.TestCase):
    def test_pick_save_and_see_it_on_the_page(self):
        o = base.owner
        got = o.get('design/palettes')
        self.assertTrue(got['usable'])
        self.assertEqual(got['dark'], "[data-theme='dark']")
        forest = next(p for p in got['ready'] if p['id'] == 'forest')
        out = o.post('design/settings', {'settings': {'palette': forest}})
        self.assertEqual(out['settings']['palette']['light'], forest['light'])
        page = o.page('/admin/preview/index.html')
        style = re.search(r'<style id="cms-design">(.*?)</style>', page, re.S)[1]
        light, dark = [x for x in style.split('\n') if '{' in x][:2]
        self.assertIn(f'--page: {forest["light"]["page"]};', light)
        self.assertTrue(dark.startswith("[data-theme='dark'] {"), dark)
        self.assertIn(f'--color-bg-page: {forest["dark"]["page"]};', dark)
        self.assertEqual(o.get('design/settings')['settings']['palette']['id'], 'forest')
        o.post('design/settings', {'settings': {}})
        self.assertNotIn('cms-design', o.page('/admin/preview/index.html'))

    def test_one_variable_in_one_look(self):
        css = base.owner.post('design/css', {'settings': {'varsLight': {'--text': '#123456'}}})['css']
        self.assertIn(":root, [data-theme='light'] { --text: #123456; }", css)
        self.assertIn("[data-theme='dark'] { --text: #bfc1c6; }", css)

    def test_keep_and_remove(self):
        o = base.owner
        p = o.post('design/palettes/save', {'name': 'Mine <b>', 'light': {'page': '#ffffff'}})['palette']
        self.assertEqual(p['name'], 'Mine b')
        self.assertEqual(o.get('design/palettes')['saved'], [p])
        self.assertEqual(o.post('design/palettes/delete', {'id': p['id']})['saved'], [])
        self.assertEqual(o.call('POST', 'design/palettes/save', {'name': '', 'light': {'page': '#ffffff'}})[0], 400)

    def test_claude_makes_themes(self):
        good = pal.build(150, .1)
        weak = {**good, 'light': {**good['light'], 'body': '#f0f0f0'}}
        Claude.answer = {'themes': [{'name': 'Moss', 'why': 'Green.', **weak}, {'name': 'Broken', 'why': '', 'light': {'page': 'green'}, 'dark': {}}]}
        out = base.owner.post('design/palettes/ai', {'ask': 'deep green', 'base': {'light': {'page': '#abcdef'}}})
        self.assertEqual([t['name'] for t in out['themes']], ['Moss'])
        self.assertGreater(out['themes'][0]['adjusted'], 0)
        self.assertGreaterEqual(pal.contrast(pal.parse(out['themes'][0]['light']['body']), pal.parse(good['light']['page'])), 4.5)
        sent = asked[-1]
        self.assertIn('deep green', sent['messages'][0]['content'])
        self.assertIn('#abcdef', sent['messages'][0]['content'])
        self.assertEqual(sent['output_config']['format']['type'], 'json_schema')
        Claude.answer = {'themes': []}
        self.assertEqual(base.owner.call('POST', 'design/palettes/ai', {'ask': 'x'})[0], 502)
        self.assertEqual(base.owner.call('POST', 'design/palettes/ai', {'ask': ' '})[0], 400)

    def test_who_may(self):
        reviewer = base.Person(base.REVIEWER)
        self.assertEqual(reviewer.call('POST', 'design/palettes/save', {'name': 'x', 'light': {'page': '#ffffff'}})[0], 403)
        self.assertEqual(reviewer.call('POST', 'design/palettes/ai', {'ask': 'x'})[0], 403)


if __name__ == '__main__':
    unittest.main()
