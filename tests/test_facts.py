"""Facts (features/facts.py): marks in a page, and what happens to pages when a fact changes, from the outside.

    python3 -m unittest discover tests
"""
import http.server
import json
import pathlib
import sys
import threading
import unittest
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from features import _fact_sources as sources  # noqa: E402
from features import facts  # noqa: E402
from tests import test_mcp as base  # noqa: E402

PRICE = {'price': {'id': 'price', 'name': 'Price', 'value': '$600'}}


def page(body, head=''):
    return f'<!doctype html><html><head><title>T</title>{head}</head><body>{body}</body></html>'


class Marks(unittest.TestCase):
    def fill(self, text):
        return facts.fill(text, PRICE)

    def test_the_value_goes_in(self):
        self.assertEqual(self.fill('<p>From <span data-cms-fact="price">$500</span> a month</p>'), '<p>From <span data-cms-fact="price">$600</span> a month</p>')
        self.assertEqual(self.fill('<p><span data-cms-fact="price"></span></p>'), '<p><span data-cms-fact="price">$600</span></p>')

    def test_what_is_around_the_words_stays(self):
        self.assertEqual(self.fill('<span data-cms-fact="price"><strong style="color:red">$500</strong></span>'),
                         '<span data-cms-fact="price"><strong style="color:red">$600</strong></span>')
        self.assertEqual(self.fill('<span data-cms-fact="price">$<b>500</b></span>'), '<span data-cms-fact="price">$600</span>')

    def test_a_value_is_words_and_never_markup(self):
        got = facts.fill('<span data-cms-fact="x">a</span>', {'x': {'value': r'<script>1</script> & \1'}})
        self.assertEqual(got, r'<span data-cms-fact="x">&lt;script&gt;1&lt;/script&gt; &amp; \1</span>')
        self.assertEqual(facts.fill(got, {'x': {'value': r'<script>1</script> & \1'}}), got)

    def test_broken_marks_never_reach_into_the_page(self):
        for text in ('<p><span data-cms-fact="price">$500</p><p>The rest</p>', '<p><span data-cms-fact="price">$500</p><p>More <span>words</span></p>',
                     '<div data-cms-fact="price"><p>A whole section</p></div>', '<span data-cms-fact="gone">$1</span>'):
            self.assertEqual(self.fill(text), text)

    def test_visitors_get_only_the_words(self):
        self.assertEqual(facts.unmark('<p>From <span data-cms-fact="price">$500</span></p>'), '<p>From $500</p>')
        self.assertEqual(facts.unmark('<strong class="big" data-cms-fact="price">$500</strong>'), '<strong class="big">$500</strong>')
        self.assertEqual(facts.unmark('<span data-cms-fact="a">1</span><span data-cms-fact="b">2</span>', 'a'), '1<span data-cms-fact="b">2</span>')

    def test_typed_by_hand(self):
        for text, want in (('costs $500 a month', True), ('costs $500.', True), ('($500)', True), ('$500/month', True), ('$500,000', False), ('$500.50', False),
                           ('$5000', False), ('US$500', False), ('A$500', False)):
            self.assertEqual(bool(facts.typed('$500').search(text)), want, text)
        self.assertIsNone(facts.typed('5'))


def price(pid, amount, interval='year', count=1, currency='usd', product='prod_plan', name='One plan', active=True, default=''):
    return {'id': pid, 'object': 'price', 'active': active, 'currency': currency, 'unit_amount': amount, 'unit_amount_decimal': str(amount), 'nickname': None,
            'recurring': {'interval': interval, 'interval_count': count, 'usage_type': 'licensed'} if interval else None, 'transform_quantity': None,
            'product': {'id': product, 'name': name, 'active': True, 'default_price': default or None}}


KEY = 'rk_test_' + 'madeup0000'
OUTSIDE = {'prices': [], 'csv': '', 'type': 'text/csv', 'status': 200, 'asked': []}


class Outside(http.server.BaseHTTPRequestHandler):
    """Stripe and a spreadsheet, as far as facts need them."""

    def do_GET(self):
        path, _, q = self.path.partition('?')
        if path == '/v1/prices':
            OUTSIDE['asked'].append((self.command, self.headers.get('Authorization')))
            ok = self.headers.get('Authorization') == 'Bearer ' + KEY
            q = dict(urllib.parse.parse_qsl(q))
            rows = [p for p in OUTSIDE['prices'] if p['active']]
            if q.get('starting_after'):
                rows = rows[[p['id'] for p in rows].index(q['starting_after']) + 1:]
            out, status, kind = {'data': rows[:2], 'has_more': len(rows) > 2}, 200 if ok else 401, 'application/json'      # two to a page
            body = json.dumps(out if ok else {'error': {'message': 'Invalid API Key'}}).encode()
        else:
            body, status, kind = OUTSIDE['csv'].encode(), OUTSIDE['status'], OUTSIDE['type']
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class Words(unittest.TestCase):
    def words(self, amount, currency='usd', interval='year', count=1, show='billed', whole=False):
        return sources.words({'amount': str(amount), 'currency': currency, 'interval': interval, 'count': count}, {'show': show, 'whole': whole})

    def test_amounts(self):
        for args, want in (((500000,), '$5,000'), ((500000, 'usd', 'year', 1, 'month', True), '$417'), ((500000, 'usd', 'year', 1, 'month'), '$416.67'),
                           ((3450, 'usd', 'month'), '$34.50'), ((60000, 'usd', 'month', 1, 'year'), '$7,200'), ((30000, 'usd', 'month', 3, 'month'), '$100'),
                           ((5000, 'jpy'), '¥5,000'), ((1500, 'chf'), 'CHF 15'), ((1500, 'kwd'), 'KWD 1.500'), ((0,), '$0'), (('0.5',), '$0.01')):
            self.assertEqual(self.words(*args), want, args)
        with self.assertRaises(sources.SourceError):
            self.words(100, interval='week', show='month')

    def test_sheet_links(self):
        base_ = 'https://docs.google.com/spreadsheets/d/'
        for link, want in ((base_ + 'abc_1/edit?gid=7#gid=7', base_ + 'abc_1/export?format=csv&gid=7'), (base_ + 'abc_1/edit', base_ + 'abc_1/export?format=csv'),
                           (base_ + 'e/xyz/pubhtml?gid=3&single=true', base_ + 'e/xyz/pub?output=csv&gid=3&single=true'), ('https://example.com/a.csv', 'https://example.com/a.csv')):
            self.assertEqual(sources.sheet_csv(link), want)
        for bad in ('', 'file:///etc/passwd', 'B2', 'https://docs.google.com/document/d/x/edit', base_ + 'a/edit#gid=1%26x'):
            with self.assertRaises(sources.SourceError, msg=bad):
                sources.sheet_csv(bad)

    def test_keys(self):
        self.assertEqual(sources.key_problem(KEY), '')
        for bad in ('sk_live_' + 'x' * 20, 'pk_live_' + 'x' * 20, 'hello', ''):
            self.assertTrue(sources.key_problem(bad))

    def test_changes_that_wait(self):
        for old, new, waits in (('$500', '$600', False), ('$500', '$1,000', False), ('$500', '$1,001', True), ('$500', '$5', True), ('$500', '$0', True),
                                ('$500', 'Free', True), ('ten', 'twelve', False)):
            self.assertEqual(bool(facts.odd(old, new)), waits, (old, new))


def setUpModule():
    global outside
    outside = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Outside)
    threading.Thread(target=outside.serve_forever, daemon=True).start()
    base.setUpModule({'CMS_STRIPE_API': f'http://127.0.0.1:{outside.server_port}', 'CMS_CRAWL_ALLOW_PRIVATE': '1'})


def tearDownModule():
    base.tearDownModule()
    outside.shutdown()
    outside.server_close()


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owner = base.owner
        base.owner.post('mcp/switch', {'on': True})

    def new(self, path, body, head=''):
        return self.owner.post('pages/new', {'path': path, 'html': page(body, head)})['path']

    def source(self, rel):
        return self.owner.get('page?path=' + urllib.parse.quote(rel))

    def write(self, rel, text, note=''):
        s, _, raw = base.request('POST', f'/admin/api/page?path={rel}&note={note}', text.encode(), {'X-CMS': '1', 'Cookie': self.owner.cookie})
        self.assertEqual(s, 200, raw)

    def add(self, name, value):
        return self.owner.post('facts/save', {'name': name, 'value': value})['fact']['id']


class Pages(Site):
    def test_a_script_closed_with_an_odd_tag_is_not_words(self):
        fid = self.add('Odd price', '$731')
        page = self.new('odd', '<p>Hello</p><script>var price = "$731"</script\t\n x>')
        at = next(f for f in self.owner.get('facts?where=1')['facts'] if f['id'] == fid)
        self.assertEqual(([p['path'] for p in at['typed']], [p['path'] for p in at['hidden']]), ([], [page]))

    def test_a_change_reaches_every_page_and_is_a_change_to_publish(self):
        fid = self.add('Plan price', '$500')
        a, b = self.new('fa', f'<p>From <span data-cms-fact="{fid}"></span></p>'), self.new('fb', f'<h1>Only <span data-cms-fact="{fid}">old</span></h1>')
        c = self.new('fc', '<p>Also $500</p>', '<meta name="description" content="Just $500">')
        self.assertIn('>$500</span>', self.source(a))
        self.assertIn('>$500</span>', self.source(b))
        self.owner.post('publish', {'note': 'first'})
        self.assertIn('<p>From $500</p>', self.owner.page('/admin/preview/fa/'))
        at = next(f for f in self.owner.get('facts?where=1')['facts'] if f['id'] == fid)
        self.assertEqual(([p['path'] for p in at['on']], [p['path'] for p in at['typed']], [p['path'] for p in at['hidden']]), ([a, b], [c], [c]))

        r = self.owner.post('facts/save', {'id': fid, 'value': '$600'})
        self.assertEqual((r['pages'], [p['path'] for p in r['old']]), ([a, b], [c]))
        at = next(f for f in self.owner.get('facts?where=1')['facts'] if f['id'] == fid)
        self.assertEqual((at['was'], at['typed'], at['hidden'], [p['path'] for p in at['old']]), (['$500'], [], [], [c]))
        waiting = {p['path']: p['status'] for p in self.owner.get('pages')}
        self.assertEqual((waiting[a], waiting[b], waiting[c]), ('changed', 'changed', 'published'))
        self.assertIn('$500', base.request('GET', '/fa/')[2].decode())              # nobody sees it before a publish
        self.owner.post('publish', {'note': 'second'})
        out = base.request('GET', '/fa/')[2].decode()
        self.assertIn('$600', out)
        self.assertNotIn('data-cms-fact', out)

    def test_an_old_value_never_comes_back(self):
        fid = self.add('Seats', 'ten')
        rel = self.new('fd', f'<p><span data-cms-fact="{fid}"></span> seats</p>')
        old = self.source(rel)
        self.owner.post('facts/save', {'id': fid, 'value': 'twelve'})
        for note in ('', 'restored'):                                     # an editor left open; an earlier version
            self.write(rel, old.replace('</span> seats', f'</span> seats {note}!'), note)
            self.assertIn('>twelve</span>', self.source(rel))

    def test_undo_in_activity_brings_the_pages_back(self):
        fid = self.add('Trial', '14 days')
        rel = self.new('fe', f'<p><span data-cms-fact="{fid}"></span></p>')
        base.Person(base.EDITOR).post('facts/save', {'id': fid, 'value': '30 days'})     # someone else, so it is an entry of its own
        self.assertIn('>30 days</span>', self.source(rel))
        undo = lambda: self.owner.post('activity/revert', {'id': next(e for e in self.owner.get('activity') if e['target'] == f'doc:facts/{fid}' and e['revertible'])['id']})
        undo()
        self.assertIn('>14 days</span>', self.source(rel))

    def test_undoing_a_new_fact_leaves_the_words(self):
        fid = self.add('Short lived', 'soon')
        rel = self.new('fh', f'<p><span data-cms-fact="{fid}"></span></p>')
        entry = next(e for e in self.owner.get('activity') if e['target'] == f'doc:facts/{fid}')
        self.owner.post('activity/revert', {'id': entry['id']})
        self.assertIn('<p>soon</p>', self.source(rel))

    def test_deleting_leaves_the_words(self):
        fid = self.add('Office', 'Pune')
        rel = self.new('ff', f'<p>In <span data-cms-fact="{fid}"></span></p>')
        self.assertEqual(self.owner.post('facts/delete', {'id': fid})['pages'], [rel])
        self.assertIn('<p>In Pune</p>', self.source(rel))

    def test_what_is_refused(self):
        self.add('Taken', 'x1')
        for bad, words in (({'name': 'No value'}, 'a value'), ({'value': '1'}, 'a name'), ({'name': 'taken', 'value': '2'}, 'already'), ({'id': 'nope', 'value': '2'}, 'No such')):
            s, out = self.owner.call('POST', 'facts/save', bad)
            self.assertEqual(s, 400, out)
            self.assertIn(words, out['error'])
        self.assertEqual(base.Person(base.REVIEWER).call('POST', 'facts/save', {'name': 'A', 'value': 'b'})[0], 403)
        self.assertEqual(base.Person(base.EDITOR).call('POST', 'facts/save', {'name': 'By an editor', 'value': 'b'})[0], 200)

    def test_an_ai_app(self):
        app = base.connect(self.owner, ['read', 'write'])
        fid = app.ok('set_fact', name='Rating', value='4.7')['id']
        rel = self.new('fg', '<p>Rated by people</p>')
        app.ok('edit_page', path=rel, edits=[{'old_text': 'Rated', 'new_text': f'Rated <span data-cms-fact="{fid}"></span>'}])
        self.assertEqual(app.ok('set_fact', id=fid, value='4.8')['changed_pages'], [rel])
        self.assertIn('>4.8</span>', self.source(rel))
        self.assertEqual(next(f for f in app.ok('list_facts')['facts'] if f['id'] == fid)['on'], [rel])
        reads = base.connect(self.owner, ['read'])
        self.assertNotIn('set_fact', str(reads.rpc('tools/list')[1]))


class Sources(Site):
    """Facts that follow Stripe or a spreadsheet, and publishing only the value."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        OUTSIDE['prices'] = [price('p0', 100, product='prod_x', name='Other'), price('p1', 60000, 'month'), price('p2', 480000)]
        cls.owner.post('facts/stripe', {'key': KEY})

    def fact(self, fid):
        return next(f for f in self.owner.get('facts?where=1')['facts'] if f['id'] == fid)

    def check(self, fid):
        return self.owner.post('facts/check', {'id': fid})['checked'][0]

    def live(self, path):
        return base.request('GET', path)[2].decode()

    def follow(self, name, **source):
        return self.owner.post('facts/save', {'name': name, 'source': {'kind': 'stripe', 'price': 'p2', **source}})['fact']

    def test_only_the_value_goes_out(self):
        OUTSIDE['prices'] = [price('p1', 60000, 'month'), price('p2', 480000)]
        f = self.follow('Yearly')
        self.assertEqual(f['value'], '$4,800')
        rel = self.new('sa', f'<h1>Old words</h1><p><b data-cms-fact="{f["id"]}"></b> a year</p>')
        other = self.new('sb', f'<p><span data-cms-fact="{f["id"]}"></span></p>')
        self.owner.post('publish', {'paths': [rel]})
        self.write(rel, self.source(rel).replace('Old words', 'Unfinished words'))
        OUTSIDE['prices'] = [price('p1', 60000, 'month'), price('p9', 500000), price('p2', 480000, active=False)]       # as Stripe does it: a new price
        got = self.check(f['id'])
        self.assertEqual((got['was'], got['value'], got['pages'], got.get('published')), ('$4,800', '$5,000', [rel, other], None))
        self.assertIn('$4,800', self.live('/sa/'))
        env = self.fact(f['id'])['envs'][-1]
        self.assertEqual(([p['path'] for p in env['behind']], [p['path'] for p in env['missing']]), ([rel], [other]))

        out = self.owner.post('facts/publish', {'ids': [f['id']]})['published']
        self.assertEqual(out[-1]['pages'], [rel])
        page_ = self.live('/sa/')
        self.assertIn('<b>$5,000</b>', page_)
        self.assertIn('Old words', page_)                                        # the other edit still waits
        self.assertNotIn('data-cms-fact', page_)
        self.assertEqual(base.request('GET', '/sb/')[0], 404)                    # and so does the new page
        waiting = {p['path']: p['status'] for p in self.owner.get('pages')}
        self.assertEqual((waiting[rel], waiting[other]), ('changed', 'new'))
        self.assertEqual(self.owner.post('facts/publish', {'ids': [f['id']]})['published'], [])
        self.owner.post('publish', {'paths': [rel]})
        self.assertIn('Unfinished words', self.live('/sa/'))

    def test_by_itself_but_not_a_big_jump(self):
        OUTSIDE['prices'] = [price('p2', 480000)]
        f = self.follow('By itself', auto=True, show='month', whole=True)
        self.assertEqual(f['value'], '$400')
        rel = self.new('sc', f'<p><span data-cms-fact="{f["id"]}"></span></p>')
        self.owner.post('publish', {'paths': [rel]})
        OUTSIDE['prices'] = [price('p3', 500000)]
        self.assertTrue(self.check(f['id'])['published'])
        self.assertIn('$417', self.live('/sc/'))
        OUTSIDE['prices'] = [price('p4', 5000)]                                  # two noughts short
        got = self.check(f['id'])
        self.assertIn('big change', got['held'])
        self.assertIn('$417', self.live('/sc/'))
        self.assertIn('big change', self.fact(f['id'])['check']['held'])
        self.owner.post('facts/publish', {'ids': [f['id']]})
        self.assertEqual((self.fact(f['id'])['check']['held'], '$4<' in self.live('/sc/')), ('', True))

    def test_stripe_in_doubt_keeps_the_value(self):
        OUTSIDE['prices'] = [price('p2', 480000)]
        f = self.follow('In doubt')
        for prices, words in (([price('p2', 480000), price('p5', 300000)], '2 active prices'), ([], 'no active price')):
            OUTSIDE['prices'] = prices
            self.assertIn(words, self.check(f['id'])['error'])
            self.assertEqual((self.fact(f['id'])['value'], words in self.fact(f['id'])['check']['error']), ('$4,800', True))
        OUTSIDE['prices'] = [price('p2', 480000, default='p5'), price('p5', 300000, default='p5')]
        self.assertEqual(self.check(f['id'])['value'], '$3,000')
        self.assertEqual(self.fact(f['id'])['check']['error'], '')

    def test_a_spreadsheet(self):
        link = f'http://127.0.0.1:{outside.server_port}/sheet.csv'
        OUTSIDE.update(csv='Name,Value\r\nTrial,"14 days"\r\nSeats,\r\nTotal,#REF!\r\n', type='text/csv', status=200)
        f = self.owner.post('facts/save', {'name': 'Trial length', 'source': {'kind': 'sheet', 'url': link, 'cell': '$b$2'}})['fact']
        self.assertEqual((f['value'], f['source']['cell']), ('14 days', 'B2'))
        for cell, words in (('B3', 'empty'), ('Z99', 'empty'), ('B4', 'error'), ('2B', 'letter')):
            s, out = self.owner.call('POST', 'facts/save', {'id': f['id'], 'source': {'kind': 'sheet', 'url': link, 'cell': cell}})
            self.assertEqual(s, 400)
            self.assertIn(words, out['error'])
        OUTSIDE['csv'] = 'Name,Value\nTrial,<b>30</b> days\n'
        self.assertEqual(self.check(f['id'])['value'], '<b>30</b> days')
        self.assertIn('&lt;b&gt;30&lt;/b&gt; days', self.source(self.new('sd', f'<p><span data-cms-fact="{f["id"]}"></span></p>')))
        OUTSIDE['type'] = 'text/html'                                            # a page asking to sign in
        self.assertIn('not open to read', self.check(f['id'])['error'])
        self.assertEqual(self.fact(f['id'])['value'], '<b>30</b> days')

    def test_what_a_connected_fact_refuses(self):
        OUTSIDE['prices'] = [price('p2', 480000)]
        f = self.follow('Connected')
        s, out = self.owner.call('POST', 'facts/save', {'id': f['id'], 'value': '$1'})
        self.assertEqual((s, 'follows Stripe' in out['error']), (400, True))
        self.assertEqual(self.owner.post('facts/save', {'id': f['id'], 'name': 'Renamed'})['fact']['source'], f['source'])
        self.assertEqual(base.Person(base.EDITOR).call('POST', 'facts/stripe', {'remove': True})[0], 403)
        self.assertEqual(base.Person(base.REVIEWER).call('POST', 'facts/publish', {'ids': [f['id']]})[0], 403)
        free = self.owner.post('facts/save', {'id': f['id'], 'value': '$1', 'source': None})['fact']
        self.assertEqual((free['value'], 'source' in free), ('$1', False))

    def test_the_key(self):
        for bad in ('sk_test_' + 'x' * 12, 'rk_test_' + 'wrong00000'):
            self.assertEqual(self.owner.call('POST', 'facts/stripe', {'key': bad})[0], 400)
        self.assertTrue(self.owner.get('facts?where=1')['stripe']['connected'])   # the good one is still there
        self.assertNotIn(KEY, json.dumps([self.owner.get('facts?where=1'), self.owner.get('facts/sources'), self.owner.get('activity')]))
        self.assertEqual({a[0] for a in OUTSIDE['asked']}, {'GET'})

    def test_with_a_test_environment(self):
        self.owner.post('settings', {'environments': [{'id': 'qa', 'name': 'QA'}]})
        self.addCleanup(self.owner.post, 'settings', {'environments': []})
        OUTSIDE['prices'] = [price('p2', 480000)]
        f = self.follow('Two places')
        rel = self.new('sf', f'<p>First words <span data-cms-fact="{f["id"]}"></span></p>')
        self.owner.post('publish', {'paths': [rel]})
        self.owner.post('publish/promote', {'from': 'qa'})
        self.write(rel, self.source(rel).replace('First words', 'Second words'))
        self.owner.post('publish', {'paths': [rel]})                             # QA is ahead of production
        editor = base.Person(base.EDITOR)
        self.assertEqual(editor.call('POST', 'facts/save', {'id': f['id'], 'source': {**f['source'], 'auto': True}})[0], 400)       # it would go live for them
        OUTSIDE['prices'] = [price('p7', 540000)]
        self.check(f['id'])
        self.assertEqual([[p['path'] for p in e['behind']] for e in self.fact(f['id'])['envs']], [[rel], [rel]])
        self.assertEqual(editor.call('POST', 'facts/publish', {'ids': [f['id']], 'envs': ['production']})[0], 400)
        self.assertEqual([e['env'] for e in editor.post('facts/publish', {'ids': [f['id']], 'envs': ['qa']})['published']], ['qa'])
        self.assertIn('$4,800', self.live('/sf/'))
        self.assertEqual([e['env'] for e in self.owner.post('facts/publish', {'ids': [f['id']]})['published']], ['production'])
        self.assertIn('First words $5,400', self.live('/sf/'))                   # what QA is ahead with did not come along
        self.owner.post('publish/promote', {'from': 'qa'})
        self.assertIn('Second words $5,400', self.live('/sf/'))

    def test_an_ai_app_changes_a_price(self):
        OUTSIDE['prices'] = [price('p2', 480000)]
        f = self.follow('For the app')
        rel = self.new('se', f'<p><span data-cms-fact="{f["id"]}"></span></p>')
        self.owner.post('publish', {'paths': [rel]})
        OUTSIDE['prices'] = [price('p6', 600000)]
        app = base.connect(self.owner, ['read', 'write', 'publish'])
        self.assertEqual(app.ok('check_facts', id=f['id'])['checked'][0]['value'], '$6,000')
        row = next(x for x in app.ok('list_facts')['facts'] if x['id'] == f['id'])
        self.assertEqual((row['follows']['kind'], row['environments'][-1]['shows_another_value_on']), ('stripe', [rel]))
        app.ok('publish_facts', ids=[f['id']], environments=[e['id'] for e in row['environments']])
        self.assertIn('$6,000', self.live('/se/'))
        self.assertNotIn("'name': 'publish_facts'", str(base.connect(self.owner, ['read', 'write']).rpc('tools/list')[1]))


if __name__ == '__main__':
    unittest.main()
