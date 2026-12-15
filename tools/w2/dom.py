"""A small HTML tree: parse, walk, change and write HTML with the standard library only.

Text is kept exactly as written in the source (entities stay entities), so writing a tree back
never double-escapes. Attribute values are unescaped when read and escaped again when written.
"""
from html import escape, unescape
from html.parser import HTMLParser

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
RAW = {'script', 'style'}
# Elements a new block of this kind closes (enough for the markup the copy uses).
AUTOCLOSE = {'p': {'p'}, 'li': {'li'}, 'option': {'option'}, 'dt': {'dt', 'dd'}, 'dd': {'dt', 'dd'},
             'tr': {'tr'}, 'td': {'td', 'th'}, 'th': {'td', 'th'}}
BLOCKS_CLOSING_P = {'address', 'article', 'aside', 'blockquote', 'details', 'div', 'dl', 'fieldset', 'figcaption',
                    'figure', 'footer', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'hr', 'main', 'nav',
                    'ol', 'p', 'pre', 'section', 'table', 'ul'}


class Node:
    __slots__ = ('tag', 'attrs', 'children', 'parent', 'text')

    def __init__(self, tag, attrs=None, text=None):
        self.tag = tag          # None for text, '#root' for a fragment
        self.attrs = attrs if attrs is not None else {}
        self.children = []
        self.parent = None
        self.text = text        # raw HTML text for text nodes

    # ---- tree ------------------------------------------------------------------------------------
    def append(self, n):
        if n.parent:
            n.parent.children.remove(n)
        n.parent = self
        self.children.append(n)
        return n

    def insert(self, i, n):
        if n.parent:
            n.parent.children.remove(n)
        n.parent = self
        self.children.insert(i, n)
        return n

    def remove(self):
        if self.parent:
            self.parent.children.remove(self)
            self.parent = None

    def replace_with(self, *nodes):
        p = self.parent
        i = p.children.index(self)
        p.children.pop(i)
        self.parent = None
        for k, n in enumerate(nodes):
            if n.parent:
                n.parent.children.remove(n)
            n.parent = p
            p.children.insert(i + k, n)

    def unwrap(self):
        """Put the children where this element was."""
        self.replace_with(*list(self.children))

    def wrap(self, tag, attrs=None):
        w = Node(tag, attrs or {})
        self.replace_with(w)
        w.append(self)
        return w

    # ---- reading ----------------------------------------------------------------------------------
    @property
    def is_text(self):
        return self.tag is None

    def classes(self):
        return (self.attrs.get('class') or '').split()

    def has_class(self, *names):
        c = self.classes()
        return any(n in c for n in names)

    def add_class(self, *names):
        c = self.classes()
        for n in names:
            if n not in c:
                c.append(n)
        self.attrs['class'] = ' '.join(c)

    def remove_class(self, *names):
        c = [x for x in self.classes() if x not in names]
        if c:
            self.attrs['class'] = ' '.join(c)
        else:
            self.attrs.pop('class', None)

    def iter(self):
        """Every node below this one, depth first, in document order."""
        stack = list(reversed(self.children))
        while stack:
            n = stack.pop()
            yield n
            if n.children:
                stack.extend(reversed(n.children))

    def elements(self):
        return (n for n in self.iter() if n.tag and n.tag != '#root')

    def find_all(self, pred=None, tag=None, cls=None):
        out = []
        for n in self.elements():
            if tag and n.tag != tag:
                continue
            if cls and cls not in n.classes():
                continue
            if pred and not pred(n):
                continue
            out.append(n)
        return out

    def find(self, pred=None, tag=None, cls=None):
        for n in self.elements():
            if tag and n.tag != tag:
                continue
            if cls and cls not in n.classes():
                continue
            if pred and not pred(n):
                continue
            return n
        return None

    def ancestors(self):
        p = self.parent
        while p is not None:
            yield p
            p = p.parent

    def closest(self, pred):
        n = self
        while n is not None:
            if n.tag and pred(n):
                return n
            n = n.parent
        return None

    def text_content(self):
        if self.is_text:
            return unescape(self.text)
        if self.tag in RAW:
            return ''
        return ''.join(c.text_content() for c in self.children)

    def element_children(self):
        return [c for c in self.children if c.tag]

    # ---- writing ----------------------------------------------------------------------------------
    def html(self):
        out = []
        self._write(out)
        return ''.join(out)

    def inner_html(self):
        out = []
        for c in self.children:
            c._write(out)
        return ''.join(out)

    def _write(self, out):
        if self.tag is None:
            out.append(self.text)
            return
        if self.tag == '#comment':
            out.append('<!--' + self.text + '-->')
            return
        if self.tag == '#root':
            for c in self.children:
                c._write(out)
            return
        out.append('<' + self.tag)
        for k, v in self.attrs.items():
            if v is None:
                out.append(' ' + k)
            else:
                out.append(' %s="%s"' % (k, escape(str(v), quote=True)))
        out.append('>')
        if self.tag in VOID:
            return
        for c in self.children:
            c._write(out)
        out.append('</' + self.tag + '>')


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.root = Node('#root')
        self.cur = self.root

    def _open(self, tag, attrs):
        # Implied end tags, so <p> and <li> nest the way a browser builds them.
        closes = AUTOCLOSE.get(tag, set())
        if tag in BLOCKS_CLOSING_P:
            closes = closes | {'p'}
        if closes and self.cur.tag in closes:
            self.cur = self.cur.parent
        n = Node(tag, {k: v for k, v in attrs})
        self.cur.append(n)
        return n

    def handle_starttag(self, tag, attrs):
        n = self._open(tag, attrs)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self._open(tag, attrs)

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is None or n.tag == '#root':
            return
        self.cur = n.parent

    def handle_data(self, data):
        if self.cur.tag in RAW:
            self.cur.append(Node(None, text=data))
        else:
            self.cur.append(Node(None, text=data.replace('<', '&lt;').replace('>', '&gt;') if '<' in data else data))

    def handle_entityref(self, name):
        self.cur.append(Node(None, text='&%s;' % name))

    def handle_charref(self, name):
        self.cur.append(Node(None, text='&#%s;' % name))

    def handle_comment(self, data):
        pass  # React's <!-- --> markers and the like carry nothing

    def handle_decl(self, decl):
        pass


def parse(html):
    p = _Parser()
    p.feed(html)
    p.close()
    return p.root


def el(tag, attrs=None, *children):
    n = Node(tag, dict(attrs or {}))
    for c in children:
        if isinstance(c, str):
            n.append(Node(None, text=escape(c, quote=False)))
        elif c is not None:
            n.append(c)
    return n


def text(s):
    return Node(None, text=escape(s, quote=False))


def raw(html):
    """Parsed nodes of an HTML string, as a list."""
    return list(parse(html).children)
