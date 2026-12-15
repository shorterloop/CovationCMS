"""A small HTML tree that remembers where everything is in the text, for changing one part of a page and nothing else.

Tree(text) gives nodes with their positions: s (start of the start tag), o (end of it), c (start of the end tag) and e (end
of the end tag). Changes are collected as (start, end, new text) and applied together by apply(), so the rest of the page
stays byte for byte as it was.
"""
import html as htmllib
import re
from html.parser import HTMLParser

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
SILENT = {'script', 'style', 'svg', 'template', 'noscript'}
CLOSES = {'li': {'li'}, 'p': {'p'}, 'dt': {'dt', 'dd'}, 'dd': {'dt', 'dd'}, 'tr': {'tr', 'td', 'th'}, 'td': {'td', 'th'}, 'th': {'td', 'th'},
          'option': {'option'}}
BLOCK = {'p', 'div', 'ul', 'ol', 'section', 'article', 'header', 'footer', 'nav', 'aside', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'figure',
         'blockquote', 'table', 'pre', 'form', 'main', 'hr', 'dl'}


class Node:
    __slots__ = ('tag', 'attrs', 's', 'o', 'c', 'e', 'parent', 'kids')

    def __init__(self, tag, attrs, s, o, parent):
        self.tag, self.attrs, self.s, self.o, self.c, self.e, self.parent, self.kids = tag, attrs, s, o, o, o, parent, []

    def up(self):
        n = self.parent
        while n is not None and n.tag != '#root':
            yield n
            n = n.parent

    def walk(self):
        for k in self.kids:
            yield k
            yield from k.walk()

    def inside(self, other):
        return other is not None and other.s <= self.s and self.e <= other.e

    @property
    def cls(self):
        return self.attrs.get('class', '')


class Tree(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.src = text
        self.lines = [0] + [m.end() for m in re.finditer('\n', text)]
        self.root = Node('#root', {}, 0, 0, None)
        self.root.c = self.root.e = len(text)
        self.cur = self.root
        self.feed(text)
        self.close()
        while self.cur is not self.root:
            self.cur.c = self.cur.e = len(text)
            self.cur = self.cur.parent

    def at(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        s = self.at()
        shut = CLOSES.get(tag)
        if shut and self.cur.tag in shut:
            self._shut(s, s)
        elif self.cur.tag == 'p' and tag in BLOCK:         # a <p> ends where a block starts
            self._shut(s, s)
        n = Node(tag, {k: (v if v is not None else '') for k, v in attrs}, s, s + len(self.get_starttag_text() or ''), self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.cur.tag == tag:
            self._shut(self.cur.o, self.cur.o)

    def _shut(self, c, e):
        self.cur.c, self.cur.e = c, e
        self.cur = self.cur.parent

    def handle_endtag(self, tag):
        s = self.at()
        if tag in VOID or not any(n.tag == tag for n in [self.cur, *self.cur.up()]):
            return
        while self.cur.tag != tag:
            self._shut(s, s)
        self._shut(s, self.src.find('>', s) + 1)

    # ---- reading

    def all(self, *tags, within=None):
        return [n for n in (within or self.root).walk() if not tags or n.tag in tags]

    def first(self, *tags, within=None):
        return next((n for n in (within or self.root).walk() if n.tag in tags), None)

    def inner(self, n):
        return self.src[n.o:n.c]

    def outer(self, n):
        return self.src[n.s:n.e]

    def own(self, n):
        """The text written directly in n: [(start, end)], not the text of the elements in it."""
        out, at = [], n.o
        for k in n.kids:
            out.append((at, k.s))
            at = k.e
        out.append((at, n.c))
        return [(a, b) for a, b in out if b > a and self.src[a:b].strip() and '<!--' not in self.src[a:b]]

    def _words(self, n):
        if n.tag in SILENT:
            return ''
        parts, at = [], n.o
        for k in n.kids:
            parts.append(self.src[at:k.s])
            parts.append(self._words(k) if k.tag not in VOID else ' ' if k.tag in ('br', 'hr') else '')
            if k.tag in BLOCK or k.tag in ('li', 'td', 'th', 'time'):
                parts.append(' ')
            at = k.e
        parts.append(self.src[at:n.c])
        return ''.join(parts)

    def text(self, n):
        return re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<!--.*?-->', '', self._words(n), flags=re.S))).strip()


def esc(v):
    return htmllib.escape(str(v if v is not None else ''), quote=False)


def esc_attr(v):
    return htmllib.escape(str(v if v is not None else ''), quote=True)


def same(t):
    """Text reduced to its letters and numbers: how two wordings are compared (quotes, capitals and spaces do not count)."""
    return re.sub(r'[\W_]+', '', htmllib.unescape(str(t or '')).lower())


def open_tag(tree, n, **change):
    """n's start tag with attributes set (or taken out with None). Attribute names written data_x mean data-x."""
    raw = tree.src[n.s:n.o]
    for k, v in change.items():
        k = k.replace('_', '-')
        pat = re.compile(r'\s' + re.escape(k) + r'(?:\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>"\']+))?(?=[\s/>])', re.I)
        new = '' if v is None else f' {k}="{esc_attr(v)}"'
        if pat.search(raw):
            raw = pat.sub(lambda m: new, raw, count=1)
        elif new:
            cut = len(raw) - (2 if raw.endswith('/>') else 1)
            raw = raw[:cut].rstrip() + new + raw[cut:]
    return raw


def apply(text, edits):
    """text with edits [(start, end, new)] made. An edit inside another one is dropped: the outer one has the last word."""
    keep, reach = [], -1
    for s, e, new in sorted(set(edits), key=lambda x: (x[0], -x[1])):
        if s < reach or (keep and (s, e) == keep[-1][:2] and s != e):
            continue
        keep.append((s, e, new))
        reach = max(reach, e)
    for s, e, new in reversed(keep):
        text = text[:s] + new + text[e:]
    return text
