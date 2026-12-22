"""Visualizations through AI apps (features/_mcp_visuals.py), from the outside.

    python3 -m unittest discover tests
"""
import base64
import html
import json
import re
import unittest

from tests import test_mcp as base
from tests.test_visuals import FIELDS, FRAME, WIDGET, zipped

FILES = [{'path': 'visual.json', 'content': json.dumps(WIDGET['visual_json'])}, {'path': 'widget.js', 'content': WIDGET['widget_js']},
         {'path': 'widget.css', 'content': WIDGET['widget_css']}, {'path': 'static.html', 'content': '<div class="ask">{{question}}</div>'}]
CELLS = [['Quarter', '2026'], ['Q1', '51'], ['Q2', '74']]
PAGE = ('<!doctype html><html><head><title>T</title><script>var a = "</div><b>";</script></head><body><main><p>One</p><p>Two <a href="/">link</a></p>'
        '<!-- <i>hidden</i> --><h2>Three</h2><ul><li>Four<p>Loose<div>Five</div></li></ul></main></body></html>')


class Visuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.setUpModule()
        cls.owner = base.owner
        cls.owner.post('mcp/switch', {'on': True})
        cls.read = base.connect(cls.owner, ['read'], 'Reader')
        cls.write = base.connect(cls.owner, ['read', 'write'], 'Writer')
        cls.code = base.connect(cls.owner, ['read', 'write', 'code'], 'Coder')
        cls.live = base.connect(cls.owner, ['read', 'write', 'publish'], 'Publisher')

    @classmethod
    def tearDownClass(cls):
        base.tearDownModule()

    def page(self, name):
        return self.code.ok('create_page', path=name, title='T', html=PAGE)['path']

    def refused(self, app, says, name, /, **args):
        ok, text, _ = app.use(name, **args)
        self.assertFalse(ok, text)
        self.assertIn(says, text)

    def test_who_gets_which_tools(self):
        place, upload = {'place_visualization', 'customise_visualization'}, {'upload_visualization'}
        self.assertIn('list_visualizations', self.read.tools())
        self.assertFalse((place | upload) & self.read.tools())
        self.assertTrue(place <= self.write.tools())
        self.assertFalse(upload & self.write.tools())
        self.assertTrue(place | upload <= self.code.tools())
        self.refused(self.write, 'may not do this', 'upload_visualization', name='No', files=FILES)

    def test_library(self):
        charts = next(v for v in self.read.ok('list_visualizations')['visualizations'] if v['id'] == 'charts')
        self.assertIn('pie', [k['id'] for k in charts['kinds']])
        self.assertIn('column', charts['example_cells'])

    def test_upload_and_replace(self):
        v = self.code.ok('upload_visualization', files=FILES + [{'path': 'notes.md', 'content': 'x'}], description='Asks')
        self.assertEqual((v['name'], v['description'], v['shown'], v['files_left_out']), ('Ask', 'Asks', 'in the page', ['notes.md']))
        self.assertEqual([f['key'] for f in v['fields']], [f['key'] for f in FIELDS])
        self.refused(self.code, f'give id "{v["id"]}"', 'upload_visualization', files=FILES)
        self.refused(self.code, 'already one called Charts', 'upload_visualization', files=FILES, name='charts')
        new = self.code.ok('upload_visualization', id=v['id'], name='Ask again', data=base64.b64encode(zipped(new_js='1', new_html='<p>New</p>')).decode())
        self.assertEqual((new['id'], new['name'], new['description'], new['files']), (v['id'], 'Ask again', 'Asks', ['new.js']))

    def test_a_whole_document(self):
        v = self.code.ok('upload_visualization', name='Framed', files=[{'path': 'index.html', 'content': FRAME.decode()}])
        self.assertEqual(v['shown'], 'in a frame')

    def test_uploads_that_are_refused(self):
        up = 'upload_visualization'
        self.refused(self.code, 'one of them', up, name='X')
        self.refused(self.code, 'one of them', up, name='X', files=FILES, data='YWJj')
        self.refused(self.code, 'same path', up, name='X', files=[FILES[1], {**FILES[1], 'path': './widget.js'}])
        self.refused(self.code, 'cannot be used', up, name='X', files=[{'path': '../../evil.js', 'content': '1'}, FILES[1]])
        self.refused(self.code, '.zip', up, name='X', data='YWJj')
        self.refused(self.code, 'https', up, name='X', url='http://example.com/a.zip')
        self.refused(self.code, 'could not be fetched', up, name='X', url='https://127.0.0.1/a.zip')
        self.refused(self.code, 'No such', up, id='absent', files=FILES)
        self.assertNotIn('X', [v['name'] for v in self.read.ok('list_visualizations')['visualizations']])

    def send(self, key, data):
        s, _, raw = base.request('POST', '/_mcp/upload', data, {'Authorization': f'Bearer {key}', 'Content-Type': 'application/octet-stream'})
        return s, json.loads(raw)

    def test_a_file_from_the_computer(self):
        start = 'start_visualization_upload'
        self.assertNotIn(start, self.write.tools())
        up = self.code.ok(start, name='Sent')
        self.assertTrue(up['send_to'].endswith('/_mcp/upload'))
        self.assertEqual(self.send(up['key'], b'not a zip')[0], 400)            # and may be sent again
        s, v = self.send(up['key'], zipped(**WIDGET))
        self.assertEqual((s, v['name'], v['shown']), (200, 'Sent', 'in the page'))
        self.assertEqual(self.send(up['key'], zipped(**WIDGET))[0], 401)
        s, v = self.send(self.code.ok(start, id=v['id'], name='Sent again')['key'], FRAME)
        self.assertEqual((s, v['name'], v['shown']), (200, 'Sent again', 'in a frame'))
        self.assertEqual(self.send('cms_up_wrong', b'x')[0], 401)
        self.assertEqual(self.send(self.code.token, b'x')[0], 401)              # the app's own key is not for this
        self.assertEqual(base.request('POST', '/_mcp/upload', b'x', {'Origin': 'https://evil.example', 'Authorization': 'Bearer x'})[0], 403)

    def test_an_upload_key_ends_with_what_the_app_may_do(self):
        app = base.connect(self.owner, ['read', 'write', 'code'], 'Short lived')
        first, second = (app.ok('start_visualization_upload', name='Late')['key'] for _ in range(2))
        row = next(c for c in self.owner.get('mcp')['connections'] if c['name'] == 'Short lived')
        self.owner.post('mcp/access', {'id': row['id'], 'scopes': ['read', 'write']})
        s, out = self.send(first, zipped(**WIDGET))
        self.assertEqual((s, 'may not do this' in out['error']), (400, True))
        self.owner.post('mcp/disconnect', {'id': row['id']})
        self.assertEqual(self.send(second, zipped(**WIDGET))[0], 401)

    def test_on_a_page(self):
        at = self.page('charted')
        first = self.write.ok('place_visualization', path=at, visualization='charts', after='<p>One</p>', settings={'title': 'A & "B"', 'cells': CELLS})
        self.assertEqual(first['number'], 1)
        second = self.write.ok('place_visualization', path=at, visualization='charts', after='<h2>Three</h2>', settings={'kind': 'pie'})
        self.assertEqual(second['number'], 2)
        self.write.ok('customise_visualization', path=at, number=1, settings={'kind': 'bar'})
        here = self.read.ok('list_visualizations', path=at)
        self.assertEqual([(p['number'], p['settings']['kind'], p['settings']['title']) for p in here['placed_here']], [(1, 'bar', 'A & "B"'), (2, 'pie', '')])
        self.assertEqual(here['placed_here'][0]['settings']['cells'], CELLS)
        self.assertIn('/charted', next(v for v in here['visualizations'] if v['id'] == 'charts')['used_on'])
        source = self.read.ok('get_page', path=at)[1]
        self.assertRegex(source, r'<p>One</p>\s*<figure data-cms-visual="charts"')
        shown = self.owner.page('/admin/preview/charted/')
        self.assertIn('cmsv--bar', shown)
        self.assertIn('>74</td>', shown)
        self.refused(self.write, 'are 2 visualizations', 'customise_visualization', path=at, number=3, settings={})
        self.refused(self.write, 'inside another one', 'place_visualization', path=at, visualization='charts', after=re.search(r'<figcaption>.*?</figcaption>', source)[0])

    def test_an_uploaded_one_without_code_access(self):
        v = self.code.ok('upload_visualization', name='Asked', files=FILES)
        at = self.page('asked')
        put = self.write.ok('place_visualization', path=at, visualization=v['id'], after='<p>One</p>', settings={'values': {'question': '<b>Why</b>?'}})
        self.assertEqual(put['settings']['values']['question'], '<b>Why</b>?')
        now = self.write.ok('customise_visualization', path=at, number=1, settings={'values': {'size': 'Large'}})['settings']['values']
        self.assertEqual((now['question'], now['size']), ('<b>Why</b>?', 'Large'))
        self.assertIn('&lt;b&gt;Why&lt;/b&gt;?', self.owner.page('/admin/preview/asked/'))
        self.refused(self.write, 'no field "colour"', 'customise_visualization', path=at, number=1, settings={'values': {'colour': 'red'}})
        self.refused(self.write, 'no setting "question"', 'customise_visualization', path=at, number=1, settings={'question': 'x'})
        self.refused(self.write, 'not an address', 'customise_visualization', path=at, number=1, settings={'values': {'to': 'javascript:alert(1)'}})

    def test_where_it_cannot_stand(self):
        at = self.page('spots')
        before = self.read.ok('get_page', path=at)[1]
        for after, says in (('<p>Tw', 'inside <p>'), ('>link', 'inside <p>'), ('<h2>Three', 'inside <h2>'), ('<h2', 'inside a tag'), ('<i>hidden</i>', 'comment'),
                            ('var a = "</div>', 'script'), ('</head>', 'outside the page'), ('<title>T</title>', 'outside the page'), ('nowhere', '0 times'), ('<p>', '3 times')):
            self.refused(self.write, says, 'place_visualization', path=at, visualization='charts', after=after)
        self.refused(self.write, 'Say where', 'place_visualization', path=at, visualization='charts')
        self.refused(self.write, 'no visualization "gone"', 'place_visualization', path=at, visualization='gone', after='<p>One</p>')
        self.refused(self.write, '“many”', 'place_visualization', path=at, visualization='charts', after='<p>One</p>', settings={'cells': [['', 'A'], ['x', 'many']]})
        self.refused(self.write, 'one of them', 'place_visualization', visualization='charts', after='<p>One</p>')
        self.assertEqual(self.read.ok('get_page', path=at)[1], before)
        self.write.ok('place_visualization', path=at, visualization='charts', after='<div>Five</div>')      # the <p> before it ended by itself

    def test_in_a_post(self):
        it = self.write.ok('save_post', title='Numbers', body='<p>First</p><p>Last</p>')
        self.write.ok('place_visualization', id=it['id'], visualization='charts', settings={'cells': CELLS})
        self.assertEqual(self.write.ok('place_visualization', id=it['id'], visualization='charts', after='<p>First</p>', settings={'title': 'Up here'})['number'], 1)
        self.write.ok('customise_visualization', id=it['id'], number=2, settings={'title': 'Down there'})
        self.assertEqual([p['settings']['title'] for p in self.read.ok('list_visualizations', id=it['id'])['placed_here']], ['Up here', 'Down there'])
        body = self.read.ok('get_post', id=it['id'])[1]
        self.assertRegex(body, r'<p>First</p>\s*<div class="cms-html"><figure data-cms-visual="charts"')
        self.assertTrue(json.loads(html.unescape(re.search(r'data-settings="([^"]*)"', body)[1])))

    def test_a_live_post_waits_for_a_person(self):
        it = self.live.ok('save_post', title='Out now', body='<p>Live</p>', status='published')
        put = self.write.ok('place_visualization', id=it['id'], visualization='charts')
        self.assertIn('waits in the editor', put['note'])
        self.assertNotIn('data-cms-visual', self.owner.get(f'blog/item?coll=posts&id={it["id"]}')['item']['body'])
        self.assertEqual(self.write.ok('place_visualization', id=it['id'], visualization='charts')['number'], 2)


if __name__ == '__main__':
    unittest.main()
