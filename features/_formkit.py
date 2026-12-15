"""Helpers shared by the forms, FAQ, consent and analytics features (not a feature: the loader skips _ files)."""
import html as htmllib
import json
import pathlib
import re
from html.parser import HTMLParser

ASSETS = pathlib.Path(__file__).resolve().parent.parent / 'assets'
CTX = {}            # the server module, set by on_start of each feature


def ctx():
    return CTX['ctx']


def esc(s):
    return htmllib.escape(str(s if s is not None else ''), quote=True)


def deep_merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = deep_merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def get_settings(key, defaults):
    return deep_merge(defaults, ctx().settings().get(key) or {})


def save_settings(key, value):
    c = ctx()
    with c.lock:
        s = c.load_json(c.DATA / 'settings.json', {})
        s[key] = value
        c.save_json(c.DATA / 'settings.json', s)


def asset(name):
    return (ASSETS / name).read_text(encoding='utf-8')


def min_css(css):
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    css = re.sub(r'\s+', ' ', css)
    css = re.sub(r'\s*([{};,>])\s*', r'\1', css)
    css = re.sub(r':\s+', ':', css)          # never the space before a ':' (".a :where(b)" is a descendant)
    return css.replace(';}', '}').strip()


def min_js(js):
    """Only safe squeezing: comment lines and indentation. The source files are written for it (no // inside strings)."""
    out = []
    for line in js.splitlines():
        s = line.strip()
        if not s or s.startswith('//'):
            continue
        out.append(s)
    return '\n'.join(out)


# ---- finding our blocks in a page

def find_blocks(text, attr):
    """[(start, end, attrs)] for every element carrying attr (e.g. data-cms-form), outermost only, matching tags by depth."""
    out, pos = [], 0
    opener = re.compile(r'<([a-zA-Z][\w-]*)\b[^>]*\s' + re.escape(attr) + r'\s*=\s*["\'][^"\']*["\'][^>]*>')
    while True:
        m = opener.search(text, pos)
        if not m:
            return out
        tag = m.group(1).lower()
        depth, i = 1, m.end()
        tok = re.compile(r'<(/?)' + re.escape(tag) + r'\b[^>]*?(/?)>', re.I)
        while depth:
            t = tok.search(text, i)
            if not t:
                i = len(text)
                break
            if t.group(1):
                depth -= 1
            elif not t.group(2):
                depth += 1
            i = t.end()
        a = {}
        for am in re.finditer(r'([\w:-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', m.group(0)):
            a[am.group(1).lower()] = htmllib.unescape(am.group(2) if am.group(2) is not None else am.group(3))
        out.append((m.start(), i, a))
        pos = i


def replace_blocks(text, attr, render):
    """Replace every block by render(attrs) (None keeps it). Returns (text, [attrs of blocks found])."""
    found = []
    for s, e, a in reversed(find_blocks(text, attr)):
        found.append(a)
        new = render(a)
        if new is not None:
            text = text[:s] + new + text[e:]
    return text, list(reversed(found))


def is_page(rel, text):
    """True only for HTML pages: the server also runs transforms on feature-made files such as _cms/*.js in preview."""
    r = (rel or '').lower()
    if r and not r.endswith(('.html', '.htm', '/')):
        return False
    return bool(re.search(r'<(html|head|body)\b', text[:4000], re.I))


def add_to_head(text, snippet, first=False):
    """Put snippet at the end of <head> (or right after <meta charset> when first)."""
    if first:
        m = re.search(r'<meta[^>]+charset[^>]*>', text, re.I) or re.search(r'<head\b[^>]*>', text, re.I)
        if m:
            return text[:m.end()] + snippet + text[m.end():]
    m = re.search(r'</head\s*>', text, re.I)
    if m:
        return text[:m.start()] + snippet + text[m.start():]
    return snippet + text


def add_to_body_end(text, snippet):
    i = text.lower().rfind('</body')
    return text[:i] + snippet + text[i:] if i >= 0 else text + snippet


def has_marker(text, marker):
    return marker in text


# ---- rich text from the admin: only harmless markup survives

ALLOWED = {'p': (), 'br': (), 'strong': (), 'b': (), 'em': (), 'i': (), 'u': (), 'code': (), 'ul': (), 'ol': (), 'li': (),
           'a': ('href', 'title', 'target', 'rel'), 'h3': (), 'h4': ()}
VOID = {'br'}


class _Clean(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'iframe', 'object', 'template'):
            self.skip += 1
            return
        if self.skip or tag not in ALLOWED:
            return
        keep = []
        for k, v in attrs:
            if k not in ALLOWED[tag] or v is None:
                continue
            if k == 'href':
                v = v.strip()
                if not re.match(r'^(https?:|mailto:|tel:|/|#)', v, re.I):
                    continue
            if k == 'target' and v != '_blank':
                continue
            keep.append(f' {k}="{esc(v)}"')
        if tag == 'a' and any(k.startswith(' target') for k in keep):
            keep.append(' rel="noopener"')
        self.out.append(f'<{tag}{"".join(keep)}>')
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'iframe', 'object', 'template'):
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag not in ALLOWED or tag in VOID or tag not in self.stack:
            return
        while self.stack:
            t = self.stack.pop()
            self.out.append(f'</{t}>')
            if t == tag:
                break

    def handle_data(self, data):
        if not self.skip:
            self.out.append(esc(data).replace('&#x27;', "'"))


def clean_html(text, limit=20000):
    p = _Clean()
    p.feed(str(text or '')[:limit])
    p.close()
    return ''.join(p.out) + ''.join(f'</{t}>' for t in reversed(p.stack))


def text_of(html_text):
    return re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', ' ', html_text or ''))).strip()


def new_id(name, taken):
    base = re.sub(r'[^a-z0-9]+', '-', str(name).lower()).strip('-')[:40] or 'item'
    i, out = 2, base
    while out in taken:
        out = f'{base}-{i}'
        i += 1
    return out


def json_script(data):
    """JSON that is safe inside <script>."""
    return json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
