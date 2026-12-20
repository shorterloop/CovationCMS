"""Length limits: how many words the headline, buttons, cards and so on may have. Part of the site guidelines (features/guidelines.py).

A limit comes from the design, so the theme gives the starting values ("limits" in its template.json). The site can change
each one, switch it off, make it strict, add limits of its own, or switch all of them off. Only what the site changed is
kept (guidelines/limits in the store), so another theme brings its own values along.

They are on from the start when the theme gives any. A theme without them (an uploaded website) has them off, with START as a
proposal.

Counting needs no AI. Which part an element is, is worked out here for the check and in admin/limits.js for the counters in
the editors: keep kind() and partOf() the same.
"""
import re

from . import _guidelines_check as check

CTX = None
MOST = 500
# id, name, what it is, most words
START = [('headline', 'Main headline', 'The big heading of a page', 12), ('title', 'Post title', 'The title of a post, resource or term', 16),
         ('heading', 'Section heading', 'Headings further down the page', 10), ('intro', 'Intro', 'The text under a headline', 30),
         ('button', 'Button', 'The words on a button', 4), ('card', 'Text in a card', 'Each paragraph in a card', 30)]
CLASSES = {'title': ['blg-title']}                         # parts known by a class the CMS itself gives
BUTTON = re.compile(r'(?:^|[-_])(?:btn|button|cta)(?:$|[-_])', re.I)
CARD = re.compile(r'(?:^|[-_])card(?:$|[-_])', re.I)
LEAD = re.compile(r'(?:^|[-_])(?:lead|lede|intro|subtitle|subhead|subheading|standfirst|tagline)(?:$|[-_])', re.I)
CLASS = re.compile(r'^-?[_a-zA-Z][\w-]{0,60}$')
ENDS_P = set('address article aside blockquote details div dl fieldset figure footer form h1 h2 h3 h4 h5 h6 header hr main nav ol p pre section table ul'.split())


def words(text):
    return sum(any(c.isalnum() for c in w) for w in str(text or '').split())


# ---------------------------------------------------------------- the values

def number(v):
    try:
        return min(max(int(v or 0), 0), MOST)
    except (TypeError, ValueError):
        return 0


def names(v):
    """Class names, from a list or from what somebody typed: ".lead, .intro"."""
    found = [x.lstrip('.') for x in (v if isinstance(v, list) else re.split(r'[\s,]+', str(v or ''))) if isinstance(x, str) and x.strip('.')]
    return [x for x in dict.fromkeys(found) if CLASS.match(x)][:20]


def values(d):
    return {'on': d.get('on') is not False, 'max': number(d.get('max')), 'min': number(d.get('min')), 'strict': d.get('strict') is True}


def theme():
    """(the theme's name, its limits by part). A theme is somebody else's file: what does not fit is left out."""
    try:
        d = CTX.template_dir(CTX.settings().get('template') or '')
        meta = (CTX.theme_meta(d) if d else None) or {}
    except (ValueError, OSError):
        meta = {}
    raw, out = meta.get('limits'), {}
    for k, v in list(raw.items())[:40] if isinstance(raw, dict) else []:
        k = str(k)[:40]
        v = {'on': False} if v is False else {'max': v} if isinstance(v, int) and not isinstance(v, bool) else v
        if not isinstance(v, dict) or not re.match(r'^[a-z][a-z0-9-]*$', k) or k.startswith('own-'):
            continue
        if k not in [s[0] for s in START] and not (names(v.get('classes')) and check.squash(v.get('name'))):
            continue                                       # a part of its own needs a name and a way to find it
        out[k] = v
    return check.squash(meta.get('name'))[:80], out


def mine():
    return CTX.store.get('guidelines/limits', {}) or {}


def get():
    """{'on', 'theme': its name when it gives limits, 'parts': every part with what counts now and, under 'start', the theme's values}"""
    name, given = theme()
    m, parts = mine(), []
    changed = m.get('parts') or {}
    rows = [{'id': k, 'name': n, 'hint': hint, 'classes': CLASSES.get(k, []) + names((given.get(k) or {}).get('classes')), 'start': values({'max': most, **(given.get(k) or {})})}
            for k, n, hint, most in START]
    for r in rows:                                         # a theme that only gives a least would otherwise get our most below it
        if (given.get(r['id']) or {}).get('min') and 'max' not in given[r['id']] and r['start']['max'] < r['start']['min']:
            r['start']['max'] = 0
    rows += [{'id': k, 'name': check.squash(v['name'])[:80], 'hint': check.squash(v.get('hint'))[:160], 'classes': names(v['classes']), 'start': values(v)}
             for k, v in given.items() if k not in [s[0] for s in START]]
    for r in rows:
        parts.append({**r, **r['start'], **(changed.get(r['id']) or {})})
    for i, o in enumerate(m.get('own') or []):
        parts.append({'id': f'own-{i}', 'hint': '', 'own': True, **o})
    return {'on': m['on'] if 'on' in m else bool(given), 'theme': name if given else '', 'parts': parts}


def active():
    """The parts that have a limit now; none when limits are off."""
    d = get()
    return [p for p in d['parts'] if d['on'] and p['on'] and (p['max'] or p['min'])]


def save(b):
    now, parts, own = {p['id']: p for p in get()['parts'] if not p.get('own')}, {}, []

    def right(v, name):
        if v['min'] and v['max'] and v['min'] > v['max']:
            raise ValueError(f'{name}: the least is more than the most')
        return v
    for r in b.get('parts') or []:
        p = now.get(str(r.get('id'))) if isinstance(r, dict) else None
        if p:
            v = right(values(r), p['name'])
            diff = {k: v[k] for k in v if v[k] != p['start'][k]}
            if diff:
                parts[p['id']] = diff
    for r in (b.get('own') or [])[:60]:
        name = check.squash(r.get('name'))[:80] if isinstance(r, dict) else ''
        if not name and not (isinstance(r, dict) and check.squash(r.get('classes'))):
            continue
        cls = names(r.get('classes'))
        if not name or not cls:
            raise ValueError(f'{name or "A limit of your own"}: give it a name and the class it has on the page, such as .quote')
        v = right(values(r), name)
        if not v['max'] and not v['min']:
            raise ValueError(f'{name}: say how many words it may have')
        own.append({'name': name, 'classes': cls, **v})
    CTX.store.put('guidelines/limits', {'on': b.get('on') is True, 'parts': parts, 'own': own}, note='Length limits' + ('' if b.get('on') is True else ' switched off'))


def said(p):
    if p['max'] and p['min']:
        return f'{p["min"]} to {p["max"]} words'
    return f'at most {p["max"]} word{"" if p["max"] == 1 else "s"}' if p['max'] else f'at least {p["min"]} word{"" if p["min"] == 1 else "s"}'


def as_text():
    """The limits as lines for Claude."""
    rows = [f'- {p["name"]}' + (f' (class {", ".join(p["classes"])})' if p['classes'] else f' ({p["hint"].lower()})' if p['hint'] else '') + f': {said(p)}' for p in active()]
    return '\n'.join(['These are for words on the page, not for search titles and descriptions.'] + rows) if rows else ''


# ---------------------------------------------------------------- measuring a page

def kind(tag, cls, inside, before, parts, opens=False):
    """The part an element is, or None. cls: its classes; inside: [(tag, classes)] it sits in; before: the tag of the element
    just before it; opens: it opens something (aria-expanded), so it is no call to action."""
    for p in sorted(parts, key=lambda p: not p.get('own')):
        if set(p['classes']) & set(cls):
            return p
    by = {p['id']: p for p in parts}
    if tag == 'h1':
        return by.get('headline')
    if tag in ('h2', 'h3'):
        return by.get('heading')
    if tag in ('a', 'button'):
        return by.get('button') if not opens and (any(BUTTON.search(c) for c in cls) or tag == 'button' and not cls) else None
    if tag == 'p':
        if any(CARD.search(c) for _, cs in inside for c in cs):
            return by.get('card')
        if any(LEAD.search(c) for c in cls) or before == 'h1' and not any(t == 'article' for t, _ in inside):
            return by.get('intro')
    return None


class Measure(check.Outline):
    """Reads a page like the check does, and keeps the words of every part that has a limit."""

    def __init__(self, parts, post=False):
        super().__init__(post)
        self.parts, self.els, self.found, self.last = parts, [], [], ''

    def handle_starttag(self, tag, attrs):
        if self.skip:
            return super().handle_starttag(tag, attrs)
        if tag in ENDS_P and self.open and self.open[-1][0] == 'p':
            self.handle_endtag('p')                        # <p> without its end
        shared, depth = self.where() is self.shared, len(self.open)
        super().handle_starttag(tag, attrs)
        if self.skip or tag == 'meta':
            return
        if tag in check.BLOCK or tag == 'br':
            self.add(' ')
        before = self.els[-1]['last'] if self.els else self.last
        if self.els:
            self.els[-1]['last'] = tag
        else:
            self.last = tag
        if len(self.open) > depth:
            a = {k: v or '' for k, v in attrs}
            cls = a.get('class', '').split()
            part = kind(tag, cls, [(e['tag'], e['cls']) for e in self.els], before, self.parts, 'aria-expanded' in a)
            self.els.append({'tag': tag, 'cls': cls, 'part': part, 'text': [], 'last': '', 'shared': shared or self.where() is self.shared})

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        while len(self.els) > len(self.open):
            self.done(self.els.pop())
        if tag in check.BLOCK and not self.skip:
            self.add(' ')

    def handle_data(self, data):
        super().handle_data(data)
        if not self.skip:
            self.add(data)

    def add(self, text):
        for e in self.els:
            if e['part']:
                e['text'].append(text)

    def done(self, e):
        if e['part']:
            self.found.append((e['part'], check.squash(''.join(e['text'])), e['shared']))


def measure(html, parts, post=False):
    """[(part, its words, in the header, menu or footer)]"""
    p = Measure(parts, post)
    p.feed(str(html or ''))
    p.close()
    while p.els:
        p.done(p.els.pop())
    return p.found


def findings(html, parts, post=False):
    """What is too long or too short: [(in a shared part, finding)]. An empty part is not too short: it shows nothing."""
    out = []
    for p, text, shared in measure(html, parts, post) if parts else []:
        n = words(text)
        over, under = p['max'] and n > p['max'], p['min'] and 0 < n < p['min']
        if not over and not under:
            continue
        by = n - p['max'] if over else p['min'] - n
        out.append((shared, {'topic': 'length', 'must': p['strict'], 'quote': text[:150] + ('…' if len(text) > 150 else ''), 'rule': p['name'],
                             'problem': f'This has {n} word{"" if n == 1 else "s"}. The {"most" if over else "least"} is {p["max"] if over else p["min"]}.',
                             'fix': f'Make it {by} word{"" if by == 1 else "s"} {"shorter" if over else "longer"}.'}))
    return out
