"""A page as Markdown, for AI agents: /<page>/index.md next to /<page>/index.html (features/seo.py writes them at publish).

markdown(html, url) gives YAML front matter (title, description, the page's address, language, last change) and the
page's main content: the <main> element when the page has one, else the body without its site header, navigation and
footer. Headings, paragraphs, links (made absolute), bold, italic, code, lists (nested), tables, quotes, code blocks,
images with their alt text, definition lists and details. Scripts, styles, forms, hidden parts and decoration are left out.

Only the standard library: html.parser builds a small tree, which is then written out.
"""
import html as htmllib
import json
import re
import urllib.parse
from html.parser import HTMLParser

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
DROP = {'script', 'style', 'noscript', 'template', 'svg', 'canvas', 'iframe', 'object', 'embed', 'form', 'button', 'input',
        'select', 'textarea', 'label', 'dialog', 'video', 'audio', 'map', 'head', 'title', 'meta', 'link'}
CHROME = {'nav', 'footer'}                 # left out everywhere: menus and footers repeat on every page
BLOCK = {'p', 'div', 'section', 'article', 'main', 'header', 'aside', 'figure', 'figcaption', 'h1', 'h2', 'h3', 'h4', 'h5',
         'h6', 'ul', 'ol', 'li', 'blockquote', 'pre', 'table', 'thead', 'tbody', 'tfoot', 'tr', 'td', 'th', 'hr', 'dl', 'dt',
         'dd', 'details', 'summary', 'address', 'hgroup', 'body', 'html', 'center', 'caption', 'picture'}
CLOSES_P = BLOCK - {'figcaption', 'td', 'th', 'li', 'dt', 'dd', 'summary', 'caption', 'picture'}
MAX_HTML = 3_000_000


class Node:
    __slots__ = ('tag', 'attrs', 'kids', 'parent')

    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.kids, self.parent = tag, dict(attrs or {}), [], parent


class _Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self.cur = Node('#root')

    def handle_starttag(self, tag, attrs):
        if tag == 'p' or (tag in CLOSES_P and self.cur.tag == 'p'):
            if self.cur.tag == 'p':                # <p> does not nest: an open one ends here
                self.cur = self.cur.parent
        if tag == 'li':
            self._close_upto('li', {'ul', 'ol'})
        if tag in ('dt', 'dd'):
            self._close_upto(('dt', 'dd'), {'dl'})
        if tag in ('td', 'th'):
            self._close_upto(('td', 'th'), {'tr'})
        if tag == 'tr':
            self._close_upto('tr', {'table', 'thead', 'tbody', 'tfoot'})
        n = Node(tag, [(k, v or '') for k, v in attrs], self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(Node(tag, [(k, v or '') for k, v in attrs], self.cur))

    def _close_upto(self, tags, stop):
        tags = (tags,) if isinstance(tags, str) else tags
        n = self.cur
        while n is not None and n.tag not in stop and n.tag != '#root':
            if n.tag in tags:
                self.cur = n.parent
                return
            n = n.parent

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != '#root':
            if n.tag == tag:
                self.cur = n.parent
                return
            n = n.parent                          # a stray end tag: ignored

    def handle_data(self, data):
        self.cur.kids.append(data)


def _find(n, tag):
    for k in n.kids:
        if isinstance(k, Node):
            if k.tag == tag:
                return k
            f = _find(k, tag)
            if f:
                return f
    return None


def _hidden(n):
    a = n.attrs
    if 'hidden' in a or a.get('aria-hidden') == 'true' or n.tag in DROP or n.tag in CHROME:
        return True
    st = a.get('style', '').replace(' ', '').lower()
    if 'display:none' in st or 'visibility:hidden' in st:
        return True
    return a.get('role') in ('navigation', 'contentinfo', 'banner') and n.tag != 'main'


def _text_of(n):
    out = []
    for k in n.kids:
        out.append(k if isinstance(k, str) else ('' if _hidden(k) else _text_of(k)))
    return ''.join(out)


def _esc(t):
    t = t.replace('\\', '\\\\').replace('*', '\\*').replace('`', '\\`')
    return re.sub(r'(?m)^(\s*)([#>+-]|\d+\.)(?=\s)', r'\1\\\2', t)


class Writer:
    def __init__(self, base):
        self.base = base

    def url(self, u):
        u = (u or '').strip()
        if not u or u.lower().startswith(('javascript:', 'data:')):
            return ''
        if u.startswith('#'):
            return u
        try:
            return urllib.parse.urljoin(self.base, u) if self.base else u
        except ValueError:
            return u

    def img_src(self, n):
        a = n.attrs
        src = a.get('src', '')
        if not src or src.startswith('data:'):
            src = a.get('data-src') or (a.get('srcset') or a.get('data-srcset') or '').split(',')[0].strip().split(' ')[0]
        return self.url(src) if src and not src.startswith('data:') else ''

    # ---- inline
    def inline(self, n):
        parts = []
        prev_el = False
        for k in n.kids:
            if isinstance(k, str):
                parts.append(_esc(re.sub(r'\s+', ' ', k)))
                prev_el = False
                continue
            if _hidden(k):
                continue
            if prev_el and parts and parts[-1][-1:].strip() and k.tag not in ('sup', 'sub', 'wbr'):
                parts.append(' ')                 # two elements side by side (labels, buttons, cards): keep their words apart
            prev_el = True
            t = k.tag
            if t == 'br':
                parts.append('  \n')
            elif t == 'img':
                alt = re.sub(r'\s+', ' ', k.attrs.get('alt', '')).strip()
                src = self.img_src(k)
                if alt and src:
                    parts.append(f'![{alt.replace("]", "")}]({src})')
            elif t == 'a':
                inner = self.inline(k).strip()
                href = self.url(k.attrs.get('href', ''))
                if inner and href and not href.startswith('#'):
                    parts.append(f'[{inner}]({href.replace(" ", "%20").replace(")", "%29")})')
                else:
                    parts.append(inner)
            elif t in ('strong', 'b'):
                inner = self.inline(k).strip()
                parts.append(f'**{inner}**' if inner else '')
            elif t in ('em', 'i', 'cite'):
                inner = self.inline(k).strip()
                parts.append(f'*{inner}*' if inner else '')
            elif t == 'code' or t == 'kbd' or t == 'samp':
                inner = re.sub(r'\s+', ' ', _text_of(k)).strip()
                tick = '``' if '`' in inner else '`'
                parts.append(f'{tick}{inner}{tick}' if inner else '')
            elif t in ('s', 'del', 'strike'):
                inner = self.inline(k).strip()
                parts.append(f'~~{inner}~~' if inner else '')
            elif t == 'sup':
                parts.append('^' + self.inline(k).strip())
            elif t in BLOCK:                      # a block inside inline text: its words, on one line
                parts.append(' ' + self.inline(k) + ' ')
            else:
                parts.append(self.inline(k))
        s = ''.join(parts)
        s = re.sub(r'[ \t]+', ' ', s)
        return re.sub(r' *\n *', '\n', s)

    # ---- blocks
    def blocks(self, n, depth=0):
        """The node's content as a list of Markdown blocks."""
        out, run = [], Node('#run')

        def flush():
            if run.kids:
                t = self.inline(run).strip()
                if t:
                    out.append(t)
                run.kids = []
        for k in n.kids:
            if isinstance(k, str) or (isinstance(k, Node) and k.tag not in BLOCK and not _hidden(k) and not self._has_block(k)):
                run.kids.append(k)
                continue
            if _hidden(k):
                continue
            flush()
            out.extend(self.block(k, depth))
        flush()
        return [b for b in out if b and b.strip()]

    def _has_block(self, n):
        return any(isinstance(k, Node) and (k.tag in BLOCK or self._has_block(k)) for k in n.kids if not (isinstance(k, Node) and _hidden(k)))

    def block(self, k, depth):
        t = k.tag
        if t in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            text = self.inline(k).replace('\n', ' ').strip()
            return [f'{"#" * int(t[1])} {text}'] if text else []
        if t == 'p' or t in ('summary', 'figcaption', 'dt', 'caption'):
            text = self.inline(k).strip()
            if not text:
                return self.blocks(k, depth)
            return [f'**{text}**' if t in ('summary', 'dt') else f'*{text}*' if t in ('figcaption', 'caption') else text]
        if t in ('ul', 'ol'):
            return [self.list(k, depth)]
        if t == 'blockquote':
            inner = '\n\n'.join(self.blocks(k, depth))
            return ['\n'.join('> ' + line if line else '>' for line in inner.split('\n'))] if inner else []
        if t == 'pre':
            code = _text_of(k).strip('\n')
            c = _find(k, 'code')
            lang = ''
            for cls in ((c.attrs.get('class') if c else '') or k.attrs.get('class', '')).split():
                if cls.startswith(('language-', 'lang-')):
                    lang = cls.split('-', 1)[1]
            fence = '````' if '```' in code else '```'
            return [f'{fence}{lang}\n{code}\n{fence}'] if code.strip() else []
        if t == 'hr':
            return ['---']
        if t == 'table':
            return [self.table(k)]
        if t == 'dd':
            return [': ' + b for b in self.blocks(k, depth)]
        if t == 'img':
            s = self.inline(_wrap(k)).strip()
            return [s] if s else []
        return self.blocks(k, depth)

    def list(self, n, depth):
        ordered = n.tag == 'ol'
        try:
            i = int(n.attrs.get('start') or 1)
        except ValueError:
            i = 1
        lines = []
        for li in n.kids:
            if not isinstance(li, Node) or li.tag != 'li' or _hidden(li):
                continue
            mark = f'{i}.' if ordered else '-'
            pad = ' ' * (len(mark) + 1)
            body = self.blocks(li, depth + 1)
            if not body:
                continue
            first, rest = body[0], body[1:]
            item = mark + ' ' + first.replace('\n', '\n' + pad)
            for b in rest:                        # a nested list right under the item, anything else after a blank line
                sep = '\n' if re.match(r'(- |\d+\. )', b) else '\n\n'
                item += sep + '\n'.join(pad + line if line else '' for line in b.split('\n'))
            lines.append(item)
            i += 1
        return '\n'.join(lines)

    def table(self, n):
        rows = []

        def walk(x):
            for k in x.kids:
                if isinstance(k, Node) and not _hidden(k):
                    if k.tag == 'tr':
                        cells = [c for c in k.kids if isinstance(c, Node) and c.tag in ('td', 'th')]
                        rows.append([(self.inline(c).replace('\n', ' ').replace('|', '\\|').strip(), c.tag == 'th') for c in cells])
                    elif k.tag in ('thead', 'tbody', 'tfoot'):
                        walk(k)
        walk(n)
        rows = [r for r in rows if r]
        if not rows:
            return ''
        width = max(len(r) for r in rows)
        rows = [r + [('', False)] * (width - len(r)) for r in rows]
        head, body = rows[0], rows[1:]
        out = ['| ' + ' | '.join(c for c, _ in head) + ' |', '|' + '---|' * width]
        out += ['| ' + ' | '.join(c for c, _ in r) + ' |' for r in body]
        cap = _find(n, 'caption')
        return (f'*{self.inline(cap).strip()}*\n\n' if cap else '') + '\n'.join(out)


def _wrap(k):
    w = Node('#x')
    w.kids = [k]
    return w


def _meta(text, name, attr='name'):
    for m in re.finditer(r'<meta\b[^>]*>', text, re.I):
        tag = m.group(0)
        if re.search(rf'\b{attr}\s*=\s*["\']{re.escape(name)}["\']', tag, re.I):
            c = re.search(r'\bcontent\s*=\s*("([^"]*)"|\'([^\']*)\')', tag, re.I)
            if c:
                return htmllib.unescape(c.group(2) if c.group(2) is not None else c.group(3)).strip()
    return ''


def markdown(text, url='', lastmod=''):
    """The page as Markdown with front matter. url: the page's own address (links and images are made absolute with it)."""
    if len(text) > MAX_HTML:
        text = text[:MAX_HTML]
    tree = _Tree()
    try:
        tree.feed(text)
        tree.close()
    except Exception:                             # html.parser is lenient; a broken page still gives what was read
        pass
    root = tree.root
    title = re.sub(r'\s+', ' ', htmllib.unescape(m.group(1))).strip() if (m := re.search(r'<title[^>]*>(.*?)</title>', text, re.I | re.S)) else ''
    desc = _meta(text, 'description')
    lang = (m.group(1) if (m := re.search(r'<html\b[^>]*\blang\s*=\s*["\']([^"\']+)', text, re.I)) else '')
    canon = (m.group(1) if (m := re.search(r'<link\b[^>]*rel\s*=\s*["\']canonical["\'][^>]*href\s*=\s*["\']([^"\']+)', text, re.I)) else '')
    page = canon or url
    main = _find(root, 'main') or _find(root, 'body') or root
    if main.tag != 'main':                        # no <main>: the body without the site header
        main.kids = [k for k in main.kids if not (isinstance(k, Node) and k.tag == 'header')]
    body = '\n\n'.join(Writer(page or url).blocks(main))
    body = re.sub(r'\n{3,}', '\n\n', body).strip()
    fm = ['---']
    for k, v in (('title', title), ('description', desc), ('url', page), ('lang', lang), ('lastmod', lastmod)):
        if v:
            fm.append(f'{k}: {json.dumps(v, ensure_ascii=False)}')
    fm.append('---')
    return '\n'.join(fm) + '\n\n' + body + '\n'
