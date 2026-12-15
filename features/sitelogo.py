"""The site's own logo (Settings > Site logo), kept in the database like the site's name.

Publishing writes it to /_cms/logo.<ext> and puts it in place of the theme's logo: in the header, the navigation,
the mobile menu and the footer, wherever the theme marks its logo with a brand or logo class (or a link labelled
"home" with only a picture in it). The theme's own logo element is kept with its class, so it stays the size and
place the theme gives it; the uploaded picture is fitted inside it without being stretched. Pictures elsewhere on a
page (a row of customer logos) are never touched.
"""
import base64
import html
import re

CTX = None
RECORD = 'branding/logo'
EXT = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/svg+xml': 'svg'}

# class names that mark a theme's logo: brand, logo, site-logo, navbar-brand, site-footer__brand, brand__word ...
LOGO_CLASS = re.compile(r'^(?:[\w-]*?[_-])?(?:brand|logo)(?:[_-]+(?:link|wrap|wrapper|mark|word|img|image|icon|lockup|home))?$', re.I)
REGION = re.compile(r'<(header|footer|nav)\b|<(div|aside|section)\b(?=[^>]*\bdata-part=["\'](?:header|footer|mobile-menu|menu|nav|drawer)["\'])', re.I)


def on_start(ctx):
    global CTX
    CTX = ctx


def logo():
    """(path on the site, version, bytes, type) of the uploaded logo, or None."""
    rec = CTX.store.get(RECORD, None)
    if not rec or not rec.get('data') or rec.get('type') not in EXT:
        return None
    version = CTX.settings().get('siteLogo') or ''
    return f'_cms/logo.{EXT[rec["type"]]}', version, base64.b64decode(rec['data']), rec['type']


def pages(ctx):
    got = logo()
    return {got[0]: got[2]} if got else {}


# ---------------------------------------------------------------- finding the theme's logo

def _end_of(text, start, name):
    """Index just after the element that opens at start (nesting counted), or -1."""
    pat = re.compile(rf'<(/?){name}\b[^>]*?(/?)>', re.I)
    depth = 0
    for m in pat.finditer(text, start):
        if m.group(2):                      # <svg ... />
            if depth == 0:
                return m.end()
            continue
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return m.end()
    return -1


def _regions(text):
    out, i = [], 0
    while True:
        m = REGION.search(text, i)
        if not m:
            return out
        name = (m.group(1) or m.group(2)).lower()
        end = _end_of(text, m.start(), name)
        if end < 0:
            return out
        out.append((m.start(), end))
        i = end


def _classes(tag):
    m = re.search(r'\bclass\s*=\s*(["\'])(.*?)\1', tag, re.I | re.S)
    return m.group(2).split() if m else []


def _is_logo_holder(tag):
    if any(LOGO_CLASS.match(c) for c in _classes(tag)):
        return True
    label = re.search(r'\baria-label\s*=\s*(["\'])(.*?)\1', tag, re.I | re.S)
    return bool(tag[:2].lower() == '<a' and label and re.search(r'\b(home|logo)\b', label.group(2), re.I))


def _pictures(text, start, end):
    """Spans of the <svg> and <img> elements between start and end (outermost svgs only)."""
    spans, i = [], start
    while True:
        m = re.compile(r'<(svg|img)\b', re.I).search(text, i, end)
        if not m:
            return spans
        if m.group(1).lower() == 'img':
            e = text.find('>', m.end()) + 1
        else:
            e = _end_of(text, m.start(), 'svg')
        if e <= 0 or e > end:
            return spans
        spans.append((m.start(), e))
        i = e


HOME = re.compile(r'^(?:https?://[^/?#]+)?(?:\.{0,2}/)*(?:index\.html?)?(?:[?#].*)?$', re.I)


def _other_controls(text, start, end):
    """Spans of the buttons, and of the links that go somewhere other than the home page, between start and end: the
    picture in one of those (the envelope beside an email address, a LinkedIn icon) is an icon, never the logo."""
    out = []
    for m in re.compile(r'<(a|button)\b[^>]*>', re.I | re.S).finditer(text, start, end):
        name, tag = m.group(1).lower(), m.group(0)
        if name == 'a':
            h = re.search(r'\shref\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))', tag, re.I)
            href = next((g for g in h.groups() if g is not None), '').strip() if h else ''
            if HOME.match(href) or _is_logo_holder(tag):
                continue
        e = _end_of(text, m.start(), name)
        out.append((m.start(), e if 0 < e <= end else end))
    return out


def _logo_spans(text, labels=None):
    """Spans of the theme's logo pictures. labels, when given, collects the spans of logo links' aria-label values."""
    spans = set()
    for rs, re_ in _regions(text):
        for m in re.compile(r'<([a-zA-Z][\w-]*)\b[^>]*>', re.S).finditer(text, rs, re_):
            name = m.group(1).lower()
            if name in ('svg', 'img') and any(LOGO_CLASS.match(c) for c in _classes(m.group(0))):
                end = m.end() if name == 'img' else _end_of(text, m.start(), 'svg')
                if 0 < end <= re_:
                    spans.add((m.start(), end))           # <img class="logo">: the picture itself is marked
                continue
            if name in ('svg', 'img', 'use', 'path', 'symbol', 'image', 'g') or not _is_logo_holder(m.group(0)):
                continue
            end = _end_of(text, m.start(), name)
            if end < 0 or end > re_:
                continue
            icons = [] if name in ('a', 'button') else _other_controls(text, m.end(), end)   # site-footer__brand can hold more than the logo
            pics = [sp for sp in _pictures(text, m.end(), end) if not any(s <= sp[0] < e for s, e in icons)]
            for sp in pics:
                spans.add(sp)
            lab = re.search(r'\baria-label\s*=\s*(["\'])(.*?)\1', m.group(0), re.I | re.S)
            if pics and lab and labels is not None and name == 'a':
                labels.append((m.start() + lab.start(2), m.start() + lab.end(2), lab.group(2)))
    # keep the outermost only, in order
    out = []
    for sp in sorted(spans):
        if out and sp[0] < out[-1][1]:
            continue
        out.append(sp)
    return out


def _attr(tag, name):
    m = re.search(rf'\b{name}\s*=\s*(["\'])(.*?)\1', tag, re.I | re.S)
    return m.group(2) if m else None


def _swap(el, src, site):
    """The theme's picture, showing the uploaded logo instead: same element, same class, same box."""
    open_tag = re.match(r'<[^>]*>', el, re.S).group(0)
    label = _attr(open_tag, 'aria-label') or _attr(open_tag, 'alt') or ''
    name = html.escape(site + (' home' if re.search(r'\bhome\b', label, re.I) else ''), quote=True)
    if el[:4].lower() == '<img':
        tag = re.sub(r'\s(?:src|srcset|sizes|alt)\s*=\s*(["\']).*?\1', '', el, flags=re.I | re.S)   # width and height stay: the theme's size
        tag = re.sub(r'\s*/?>$', '', tag)
        cls = ' '.join(_classes(tag) + ['cms-logo'])
        tag = re.sub(r'\sclass\s*=\s*(["\']).*?\1', '', tag, flags=re.I | re.S)
        return f'{tag} class="{html.escape(cls, quote=True)}" src="{src}" alt="{name}">'
    # an inline svg: keep the element and its box, draw the logo in it
    tag = re.sub(r'\saria-label\s*=\s*(["\']).*?\1', '', open_tag, flags=re.I | re.S)
    if not re.search(r'\bviewBox\s*=', tag, re.I):
        tag = tag[:-1] + ' viewBox="0 0 120 32">' if not tag.endswith('/>') else tag[:-2] + ' viewBox="0 0 120 32">'
    tag = re.sub(r'\s*/>$', '>', tag)
    tag = tag[:-1] + f' aria-label="{name}">'
    if not re.search(r'\brole\s*=', tag, re.I):
        tag = tag[:-1] + ' role="img">'
    return f'{tag}<image href="{src}" x="0" y="0" width="100%" height="100%" preserveAspectRatio="xMinYMid meet"></image></svg>'


def transform_html(text, rel, env, ctx):
    got = logo()
    if not got or '<' not in text:
        return text
    path, version, _, _ = got
    src = '/' + path + (f'?v={version}' if version else '')
    site = CTX.settings().get('siteName') or 'Home'
    labels = []
    spans = _logo_spans(text, labels)
    if not spans:
        return text
    edits = [(s, e, _swap(text[s:e], src, site)) for s, e in spans]
    edits += [(s, e, html.escape(site + (' home' if re.search(r'\bhome\b', old, re.I) else ''), quote=True)) for s, e, old in labels]
    out, last = [], 0
    for s, e, new in sorted(set(edits)):
        if s < last:
            continue
        out.append(text[last:s])
        out.append(new)
        last = e
    out.append(text[last:])
    text = ''.join(out)
    if 'cms-logo' in text and 'data-cms-logo' not in text:
        style = '<style data-cms-logo>img.cms-logo{object-fit:contain;object-position:left center}</style>'
        text = re.sub(r'</head>', style + '</head>', text, count=1, flags=re.I) if re.search(r'</head>', text, re.I) else style + text
    return text
