"""Fast pages: every build (every environment) is minified, its pictures sized and lazy-loaded, the main picture and
fonts preloaded, blocking scripts deferred where that is safe, and text files precompressed (.gz) when asked.

Only the built copy changes; the drafts in site/ stay as people wrote them. Every minifier checks its own output
and leaves a file untouched when the check fails, so a build never breaks a page. Standard library only.
Settings: the store document 'perf/settings'. What the last build of each environment changed: 'perf/report'.
"""
import gzip
import io
import json
import re
import struct
import sys
import threading
import urllib.parse

CTX = None
_lock = threading.RLock()
DEFAULTS = {'minifyHtml': True, 'minifyCss': True, 'minifyJs': True, 'images': True, 'preload': True,
            'deferScripts': True, 'fontDisplay': True, 'gzip': False,
            # browsers keep stylesheets, scripts, fonts and pictures between visits: pages link them with ?v=<content hash>,
            # and Cloudflare Pages gets the caching rules in _headers
            'cacheAssets': True,
            # speed.py: critical CSS, Google Fonts hosted with the site, lazy embeds, skeletons, third-party scripts
            # that wait for the visitor, and the page size badge (off: it is for checking)
            'criticalCss': True, 'selfHostFonts': True, 'lazyEmbeds': True, 'skeletons': True, 'delayThirdParty': True,
            'pageSizeBadge': False}
TEXT_GZ = ('.html', '.htm', '.css', '.js', '.mjs', '.svg', '.xml', '.txt', '.json', '.webmanifest', '.ico')
SIZED_CSS = '<style data-cms-perf>:where(img[data-sized]){width:auto;height:auto}</style>'


def conf():
    return {**DEFAULTS, **(CTX.store.get('perf/settings', {}) or {})}


# ================================================================ picture sizes from file headers

def image_size(data, ext):
    """(width, height) from the file's own header, or None."""
    try:
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return struct.unpack('>II', data[16:24])
        if data[:6] in (b'GIF87a', b'GIF89a'):
            return struct.unpack('<HH', data[6:10])
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            kind = data[12:16]
            if kind == b'VP8 ':
                w, h = struct.unpack('<HH', data[26:30])
                return w & 0x3fff, h & 0x3fff
            if kind == b'VP8L':
                b = data[21:25]
                w = 1 + (((b[1] & 0x3f) << 8) | b[0])
                h = 1 + (((b[3] & 0xf) << 10) | (b[2] << 2) | ((b[1] & 0xc0) >> 6))
                return w, h
            if kind == b'VP8X':
                w = 1 + int.from_bytes(data[24:27], 'little')
                h = 1 + int.from_bytes(data[27:30], 'little')
                return w, h
        if data[:2] == b'\xff\xd8':
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xff:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                    h, w = struct.unpack('>HH', data[i + 5:i + 9])
                    return w, h
                if marker in (0xd8, 0x01) or 0xd0 <= marker <= 0xd7:
                    i += 2
                    continue
                i += 2 + struct.unpack('>H', data[i + 2:i + 4])[0]
        if ext == '.avif' or data[4:12] in (b'ftypavif', b'ftypavis'):
            j = data.find(b'ispe')
            if j > 0:
                return struct.unpack('>II', data[j + 8:j + 16])
        if ext == '.svg':
            head = data[:4000].decode('utf-8', 'replace')
            m = re.search(r'<svg\b[^>]*>', head, re.S)
            if not m:
                return None
            tag = m.group(0)
            num = lambda name: (re.search(rf'\s{name}\s*=\s*["\']\s*([\d.]+)\s*(px)?\s*["\']', tag) or [None, None])[1]
            w, h = num('width'), num('height')
            if w and h:
                return round(float(w)), round(float(h))
            vb = re.search(r'viewBox\s*=\s*["\']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', tag)
            if vb:
                return round(float(vb.group(1))), round(float(vb.group(2)))
    except (struct.error, IndexError, ValueError):
        return None
    return None


# ================================================================ HTML tags

ATTR = re.compile(r'''([^\s"'>/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?''')
RAW = ('script', 'style', 'textarea', 'pre', 'title')


def tags(text):
    """Every tag in order: (start, end, name, is_end_tag, attr_text). Skips comments and the insides of script/style."""
    i, n = 0, len(text)
    while i < n:
        j = text.find('<', i)
        if j < 0:
            return
        if text.startswith('<!--', j):
            k = text.find('-->', j + 4)
            i = n if k < 0 else k + 3
            continue
        m = re.match(r'<(/?)([a-zA-Z][a-zA-Z0-9-]*)', text[j:j + 40])
        if not m:
            i = j + 1
            continue
        k, q = j + m.end(), None
        while k < n:                                   # the end of the tag, minding quoted values
            ch = text[k]
            if q:
                if ch == q:
                    q = None
            elif ch in '"\'':
                q = ch
            elif ch == '>':
                break
            k += 1
        name = m.group(2).lower()
        yield j, k + 1, name, bool(m.group(1)), text[j + m.end():k]
        i = k + 1
        if not m.group(1) and name in ('script', 'style'):
            close = re.compile(rf'</{name}\s*>', re.I).search(text, i)
            i = close.start() if close else n


def attrs_of(attr_text):
    out = {}
    for m in ATTR.finditer(attr_text):
        k = m.group(1).lower()
        if k not in out:
            v = m.group(2) if m.group(2) is not None else m.group(3) if m.group(3) is not None else m.group(4)
            out[k] = v
    return out


def with_attrs(tag_text, add):
    """The tag with attributes added before its closing > (or />)."""
    extra = ''.join(f' {k}' if v is None else f' {k}="{v}"' for k, v in add.items())
    end = -2 if tag_text.endswith('/>') else -1
    return tag_text[:end].rstrip() + extra + tag_text[end:]


def local_file(folder, page_rel, src):
    if not src or src.startswith(('data:', 'blob:', '//')) or re.match(r'[a-z]+:', src, re.I):
        return None
    path = urllib.parse.unquote(urllib.parse.urlparse(src).path)
    base = page_rel.rsplit('/', 1)[0] + '/' if '/' in page_rel else ''
    rel = path.lstrip('/') if path.startswith('/') else base + path
    parts = []
    for seg in rel.split('/'):
        if seg == '..':
            parts and parts.pop()
        elif seg and seg != '.':
            parts.append(seg)
    f = folder.joinpath(*parts) if parts else None
    try:
        return f if f and f.is_file() and folder in f.resolve().parents else None
    except OSError:
        return None


# ================================================================ pictures, preloads, scripts

def _speed():
    return sys.modules.get('features.speed')


def tune_page(text, rel, folder, c, rep, font_cache):
    edits = []                         # (start, end, replacement)
    sp = _speed()
    try:
        hero_end = sp.fold(text)[0] if sp else 0      # pictures in the first section are never lazy-loaded
    except Exception:
        hero_end = 0
    stack = {'header': 0, 'nav': 0, 'footer': 0, 'picture': 0}
    lcp = None
    head_end = None
    inline_after = []                  # positions of inline classic scripts
    head_scripts = []
    in_head = True
    imgs = []
    first_poster = None
    for start, end, name, closing, attr_text in tags(text):
        if name in stack:
            stack[name] += -1 if closing else 1
            continue
        if closing:
            if name == 'head':
                head_end = start
                in_head = False
            continue
        if name == 'body':
            in_head = False
        a = attrs_of(attr_text)
        if name == 'script':
            typ = (a.get('type') or '').lower()
            if 'src' not in a and typ in ('', 'text/javascript', 'application/javascript'):
                inline_after.append(start)
            elif 'src' in a and in_head and 'async' not in a and 'defer' not in a and typ not in ('module',) and 'nomodule' not in a:
                head_scripts.append((start, end))
        elif name == 'img':
            imgs.append((start, end, a, bool(stack['header'] or stack['nav'] or stack['footer']), bool(stack['picture']), start < hero_end))
        elif name == 'video' and a.get('poster') and first_poster is None and not imgs:
            first_poster = a['poster']
    if c['images']:
        for start, end, a, chrome, in_picture, first_screen in imgs:
            add = {}
            f = local_file(folder, rel, a.get('src'))
            size = None
            if f:
                try:
                    with open(f, 'rb') as fh:
                        size = image_size(fh.read(65536 if f.suffix.lower() != '.svg' else 4000), f.suffix.lower())
                except OSError:
                    size = None
            if not a.get('width') and not a.get('height') and size and size[0] and size[1]:
                add['width'], add['height'] = str(size[0]), str(size[1])
                add['data-sized'] = None
                rep['dims'] += 1
            big = (size and size[0] >= 400) or (a.get('width', '').isdigit() and int(a['width']) >= 400) or (not size and not a.get('width'))
            if lcp is None and not chrome and big and first_poster is None:
                lcp = {**a, 'picture': in_picture}
                if 'fetchpriority' not in a:
                    add['fetchpriority'] = 'high'
                if a.get('loading') == 'lazy':          # never lazy-load the main picture
                    tag = text[start:end]
                    tag = re.sub(r'\sloading\s*=\s*["\']?lazy["\']?', '', tag)
                    edits.append((start, end, with_attrs(tag, add)))
                    rep['lcp'] += 1
                    continue
                rep['lcp'] += 1
            else:
                if 'loading' not in a and not chrome and not first_screen:
                    add['loading'] = 'lazy'
                    rep['lazy'] += 1
                if 'decoding' not in a:
                    add['decoding'] = 'async'
            if add:
                edits.append((start, end, with_attrs(text[start:end], add)))
    head_add = []
    if c['images'] and any('data-sized' in e[2] for e in edits):
        head_add.append(SIZED_CSS)
    if c['preload'] and head_end is not None:
        have = set(re.findall(r'<link[^>]+rel=["\']preload["\'][^>]*href=["\']([^"\']+)', text, re.I))
        q = lambda v: v.replace('"', '&quot;')
        if lcp and lcp.get('src') and lcp['src'] not in have and not lcp['src'].startswith('data:') and not lcp['picture']:
            extra = f' imagesrcset="{q(lcp["srcset"])}"' if lcp.get('srcset') else ''
            extra += f' imagesizes="{q(lcp["sizes"])}"' if lcp.get('sizes') else ''
            head_add.append(f'<link rel="preload" as="image" href="{q(lcp["src"])}"{extra} fetchpriority="high">')
            rep['preloads'] += 1
        elif first_poster and first_poster not in have:
            head_add.append(f'<link rel="preload" as="image" href="{q(first_poster)}" fetchpriority="high">')
            rep['preloads'] += 1
        for href in critical_fonts(text, rel, folder, font_cache):
            if href not in have:
                head_add.append(f'<link rel="preload" href="{href}" as="font" type="font/woff2" crossorigin>')
                rep['preloads'] += 1
    if c['deferScripts']:
        for start, end in head_scripts:
            if any(p > start for p in inline_after):      # an inline script after it may need it right away
                continue
            edits.append((start, end, with_attrs(text[start:end], {'defer': None})))
            rep['deferred'] += 1
    for start, end, new in sorted(edits, reverse=True):
        text = text[:start] + new + text[end:]
    if head_add:
        if SIZED_CSS in head_add:                       # first in head, so any rule of the theme wins over it
            head_add.remove(SIZED_CSS)
            m = re.search(r'<head\b[^>]*>', text, re.I)
            if m:
                text = text[:m.end()] + SIZED_CSS + text[m.end():]
        if head_add:
            k = text.lower().find('</head>')
            if k >= 0:
                text = text[:k] + '\n'.join(head_add) + '\n' + text[k:]
    return text


FACE = re.compile(r'@font-face\s*{([^}]*)}', re.I)


def critical_fonts(text, rel, folder, cache):
    """woff2 files of the font families the page's body text and main heading use: at most three."""
    css = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', text, re.S | re.I))
    for m in re.finditer(r'<link\b[^>]*>', text, re.I):
        a = attrs_of(m.group(0)[5:-1])
        if 'stylesheet' in (a.get('rel') or '').lower():
            f = local_file(folder, rel, a.get('href'))
            if f:
                if f not in cache:
                    cache[f] = (CTX.read(f), CTX.rel_of(f, folder))
                css += cache[f][0]
    faces = []
    for m in FACE.finditer(css):
        body = m.group(1)
        fam = re.search(r'font-family\s*:\s*["\']?([^;"\']+)', body)
        url = re.search(r'url\(\s*["\']?([^"\')]+\.woff2)', body)
        if fam and url:
            faces.append((fam.group(1).strip().lower(), url.group(1), _face_rank(body)))
    faces.sort(key=lambda f: f[2])                   # per family: the face for Latin text, upright, regular weight
    if not faces:
        return []
    rules = re.findall(r'([^{}]+){([^{}]*)}', css)
    root_vars = {}
    for sel, body in rules:
        for name, val in re.findall(r'(--[\w-]+)\s*:\s*([^;]+)', body):
            root_vars.setdefault(name, val)
    used = set()
    for sel, body in rules:
        if re.search(r'(^|[\s,>])(html|body|h1)\s*(,|$)', sel.strip().lower()):
            for fam in re.findall(r'font(?:-family)?\s*:\s*([^;]+)', body, re.I):
                for _ in range(3):                         # follow var(--font-sans) to its value
                    v = re.match(r'\s*var\(\s*(--[\w-]+)', fam)
                    if not v or v.group(1) not in root_vars:
                        break
                    fam = root_vars[v.group(1)]
                names = [x.strip().strip('"\'').lower() for x in fam.split(',')]
                used.update(n for n in names if n and not n.startswith('var('))
    out, seen = [], set()
    for fam, url, _ in faces:
        if fam in used and fam not in seen:
            seen.add(fam)
            if not url.startswith(('/', 'http')):        # relative to the stylesheet: make it site-root
                src = next((r for f, (t, r) in cache.items() if url in t), rel)     # else: a <style> of the page
                base = src.rsplit('/', 1)[0] + '/' if '/' in src else ''
                url = '/' + urllib.parse.urljoin(base, url).lstrip('/')
            out.append(url)
    return out[:3]


def _face_rank(body):
    """Lower is the face a page of Latin text needs first: Google Fonts lists Cyrillic and Vietnamese faces before it."""
    rng = re.search(r'unicode-range\s*:\s*([^;}]+)', body, re.I)
    latin = not rng or re.search(r'U\+0{0,4}(0|20)-0{0,2}(7F|FF)\b', rng.group(1), re.I) is not None
    italic = re.search(r'font-style\s*:\s*(italic|oblique)', body, re.I) is not None
    w = re.search(r'font-weight\s*:\s*(\d+)', body)
    weight = abs(int(w.group(1)) - 400) if w else 0
    return (0 if latin else 1, 1 if italic else 0, weight)


# ================================================================ minifiers

class Unsafe(Exception):
    pass


def _scan_css(s):
    """CSS as tokens: ('c', comment), ('s', string), ('u', url(...)), ('w', whitespace), ('x', other)."""
    out, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        if s.startswith('/*', i):
            j = s.find('*/', i + 2)
            if j < 0:
                raise Unsafe('unclosed comment')
            out.append(('c', s[i:j + 2]))
            i = j + 2
        elif ch in '"\'':
            j = i + 1
            while j < n and s[j] != ch:
                if s[j] == '\\':
                    j += 1
                elif s[j] == '\n':
                    raise Unsafe('unclosed string')
                j += 1
            if j >= n:
                raise Unsafe('unclosed string')
            out.append(('s', s[i:j + 1]))
            i = j + 1
        elif s[i:i + 4].lower() == 'url(':
            j = s.find(')', i)
            if j < 0:
                raise Unsafe('unclosed url')
            inner = s[i + 4:j].strip()
            if inner[:1] in '"\'':                       # quoted: let the string rule handle it
                out.append(('x', s[i:i + 4]))
                i += 4
            else:
                out.append(('u', 'url(' + inner + ')'))
                i = j + 1
        elif ch.isspace():
            j = i
            while j < n and s[j].isspace():
                j += 1
            out.append(('w', ' '))
            i = j
        else:
            j = i
            while j < n and not s[j].isspace() and s[j] not in '"\'' and not s.startswith('/*', j) and s[j:j + 4].lower() != 'url(':
                j += 2 if s[j] == '\\' else 1             # an escaped character stays with its backslash (.content-\[\'x\'\])
            j = min(j, n)
            out.append(('x', s[i:j]))
            i = j
    return out


def minify_css(s, font_display=True):
    toks = _scan_css(s)
    out = []
    for kind, t in toks:
        if kind == 'c':
            if t.startswith('/*!'):
                out.append(t)
            continue
        out.append(' ' if kind == 'w' else t)
    css = ''.join(out)
    # collapse spaces, then remove the ones that never matter: around { } ; , and after :
    parts = re.split(r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|url\([^)]*\))', css)
    for i in range(0, len(parts), 2):
        p = re.sub(r'\s+', ' ', parts[i])
        p = re.sub(r'\s*([{};,])\s*', r'\1', p)
        p = re.sub(r':\s+', ':', p)
        p = p.replace(';}', '}')
        parts[i] = p
    css = ''.join(parts).strip()
    if font_display:
        css = re.sub(r'@font-face{(?![^}]*font-display)([^}]*)}', lambda m: '@font-face{' + m.group(1) + ';font-display:swap}', css)
        css = css.replace('{;font-display', '{font-display')
    # sanity: the same braces outside strings and comments, and the same strings, as before
    after = _scan_css(css)
    braces = lambda toks: [ch for k, x in toks if k == 'x' for ch in x if ch in '{}']
    if braces(after) != braces(toks):
        raise Unsafe('braces changed')
    if sorted(x for k, x in toks if k == 's') != sorted(x for k, x in after if k == 's'):
        raise Unsafe('strings changed')
    return css


KEYWORDS_BEFORE_REGEX = {'return', 'typeof', 'instanceof', 'in', 'of', 'new', 'delete', 'void', 'throw', 'case', 'do', 'else', 'yield', 'await'}
PUNCT = set('{}()[];,<>+-*%&|^!~?:=./@#')


def _scan_js(s, i=0, until_brace=False):
    """JavaScript as tokens: (kind, text) with kind in w (spaces) n (line break) c (comment) s (string/template/regex) p (punctuation) i (word)."""
    out, n = [], len(s)
    depth = 0
    while i < n:
        ch = s[i]
        if until_brace:
            if ch == '{':
                depth += 1
            elif ch == '}':
                if depth == 0:
                    return out, i
                depth -= 1
        if ch in ' \t\r\n\f\v\u00a0\ufeff\u2028\u2029':
            j = i
            while j < n and s[j] in ' \t\r\n\f\v\u00a0\ufeff\u2028\u2029':
                j += 1
            chunk = s[i:j]
            out.append(('n' if ('\n' in chunk or '\r' in chunk or '\u2028' in chunk or '\u2029' in chunk) else 'w', chunk))
            i = j
        elif s.startswith('//', i):
            j = i
            while j < n and s[j] not in '\n\r\u2028\u2029':
                j += 1
            out.append(('c', s[i:j]))
            i = j
        elif s.startswith('/*', i):
            j = s.find('*/', i + 2)
            if j < 0:
                raise Unsafe('unclosed comment')
            out.append(('c', s[i:j + 2]))
            i = j + 2
        elif ch in '"\'':
            j = i + 1
            while j < n and s[j] != ch:
                if s[j] == '\\':
                    j += 1
                elif s[j] in '\n\r':
                    raise Unsafe('unclosed string')
                j += 1
            if j >= n:
                raise Unsafe('unclosed string')
            out.append(('s', s[i:j + 1]))
            i = j + 1
        elif ch == '`':
            j = i + 1
            while True:
                if j >= n:
                    raise Unsafe('unclosed template')
                if s[j] == '\\':
                    j += 2
                    continue
                if s[j] == '`':
                    break
                if s.startswith('${', j):
                    _, j = _scan_js(s, j + 2, until_brace=True)
                    if j >= n:
                        raise Unsafe('unclosed template expression')
                j += 1
            out.append(('s', s[i:j + 1]))
            i = j + 1
        elif ch == '/':
            prev = next((t for t in reversed(out) if t[0] not in 'wnc'), None)
            regex = prev is None or (prev[0] == 'p' and prev[1][-1] not in ')]') or (prev[0] == 'i' and prev[1] in KEYWORDS_BEFORE_REGEX)
            if regex:
                j, cls = i + 1, False
                while True:
                    if j >= n or s[j] in '\n\r':
                        raise Unsafe('unclear regex')
                    if s[j] == '\\':
                        j += 2
                        continue
                    if s[j] == '[':
                        cls = True
                    elif s[j] == ']':
                        cls = False
                    elif s[j] == '/' and not cls:
                        break
                    j += 1
                j += 1
                while j < n and (s[j].isalnum() or s[j] in '_$'):
                    j += 1
                out.append(('s', s[i:j]))
                i = j
            else:
                out.append(('p', ch))
                i += 1
        elif ch.isalnum() or ch in '_$\\' or ord(ch) > 127:
            j = i
            while j < n and (s[j].isalnum() or s[j] in '_$\\' or (ord(s[j]) > 127 and s[j] not in '\u00a0\ufeff\u2028\u2029')):
                j += 1
            if j < n and s[j] == '.' and s[i:j].isdigit():                 # 1.5, 1.e3
                j += 1
                while j < n and (s[j].isalnum() or (s[j] in '+-' and s[j - 1] in 'eE')):
                    j += 1
            out.append(('i', s[i:j]))
            i = j
        else:
            if ch == '.' and i + 1 < n and s[i + 1].isdigit():               # .5
                j = i + 1
                while j < n and (s[j].isalnum() or (s[j] in '+-' and s[j - 1] in 'eE')):
                    j += 1
                out.append(('i', s[i:j]))
                i = j
                continue
            out.append(('p', ch))
            i += 1
    if until_brace:
        return out, n
    return out


def _significant(toks):
    return [(k, t) for k, t in toks if k not in 'wnc' or (k == 'c' and _keep_comment(t))]


def _keep_comment(t):
    return t.startswith('/*!') or '@license' in t or '@preserve' in t or t.startswith('//#') or t.startswith('//@')


def minify_js(s):
    """Comments, indentation and spaces next to punctuation out; then line breaks out wherever that keeps the meaning (_join_lines)."""
    toks = _scan_js(s)
    out = []
    for k, t in toks:
        if k == 'c':
            if _keep_comment(t):
                out.append(('c', t))
            elif '\n' in t:
                out.append(('n', '\n'))
            else:
                out.append(('w', ' '))
        else:
            out.append((k, t))
    merged = []                                 # runs of space and line breaks: one line break or one space
    for k, t in out:
        if k in 'wn' and merged and merged[-1][0] in 'wn':
            if k == 'n' or merged[-1][0] == 'n':
                merged[-1] = ('n', '\n')
            continue
        merged.append(('n', '\n') if k == 'n' else ('w', ' ') if k == 'w' else (k, t))
    res = []
    for idx, (k, t) in enumerate(merged):
        if k == 'w':
            a = res[-1] if res else None
            b = merged[idx + 1] if idx + 1 < len(merged) else None
            if a is None or b is None or a[0] == 'n' or b[0] == 'n':
                continue
            if a[0] == 'p' or b[0] == 'p':
                at, bt = a[1], b[1]
                if (at[-1] in '+-' and bt[0] in '+-') or (at[-1] == '/' or bt[0] == '/'):
                    res.append((k, t))
                elif a[0] == 'i' and bt[0] == '.' and re.fullmatch(r'\d+', at):
                    res.append((k, t))
                elif a[0] == 'c' or b[0] == 'c':
                    res.append((k, t))
                continue
            res.append((k, t))
        elif k == 'n':
            if res and res[-1][0] != 'n':
                res.append((k, t))
        else:
            res.append((k, t))
    while res and res[-1][0] in 'wn':
        res.pop()
    res = _join_lines(res)
    js = ''.join(t for _, t in res)
    if _significant(_scan_js(js)) != [('p', t) if k == 'P' else (k, t) for k, t in _significant(res)] \
            or [x for x in _significant(res) if x[0] != 'P'] != _significant(toks):
        raise Unsafe('tokens changed')
    return js


# Words after which a line break must stay: the next line may belong to them (var, else, class, get ...).
JS_WORDS = {'break', 'case', 'catch', 'class', 'const', 'continue', 'debugger', 'default', 'delete', 'do', 'else', 'export',
            'extends', 'finally', 'for', 'function', 'if', 'import', 'in', 'instanceof', 'let', 'new', 'return', 'switch',
            'throw', 'try', 'typeof', 'var', 'void', 'while', 'with', 'yield', 'async', 'await', 'of', 'static', 'get',
            'set', 'from', 'as', 'enum', 'implements', 'interface', 'package', 'private', 'protected', 'public'}
VALUE_WORDS = {'this', 'null', 'true', 'false', 'super', 'undefined'}
# Reserved words that can never end a statement: the next line always belongs to them.
DROP_WORDS = {'case', 'catch', 'class', 'const', 'default', 'delete', 'do', 'else', 'export', 'extends', 'finally', 'for',
              'function', 'if', 'import', 'in', 'instanceof', 'new', 'switch', 'try', 'typeof', 'var', 'void', 'while', 'with'}
CONT_AFTER = set('{([,;:?=<>!~*%&|^./+-')           # a statement never ends right after these
CONT_BEFORE = set(')]},;.?:=*%&|^<>')                # nor right before these


def _join_lines(res):
    """Line breaks out of minified JavaScript. A break goes where the code can't end a statement; becomes ';' where
    JavaScript would put one there itself (automatic semicolon insertion); and stays where that can't be told."""
    out, opens, closer = [], [], {}
    for idx, (k, t) in enumerate(res):
        if k != 'n':
            if k == 'p' and t == '(':
                opens.append(_prev_sig(out, len(out)))
            elif k == 'p' and t == ')':
                closer[len(out)] = opens.pop() if opens else None
            out.append((k, t))
            continue
        a = out[-1] if out else None
        jb = next((x for x in range(idx + 1, len(res)) if res[x][0] not in 'wn'), None)
        b = res[jb] if jb is not None else None
        owner = closer.get(len(out) - 1) if a == ('p', ')') else None
        verdict = _break_verdict(out, a, b, res[jb + 1] if b and jb + 1 < len(res) else None, owner)
        if verdict == 'semi':
            out.append(('P', ';'))
        elif verdict == 'keep':
            out.append(('n', '\n'))
        elif a and b and _must_space(a, b):
            out.append(('w', ' '))
    return out


def _prev_sig(out, end):
    """Index of the last token before end that is not a space or a line break."""
    k = end - 1
    while k >= 0 and out[k][0] in 'wn':
        k -= 1
    return k if k >= 0 else None


def _value_end(tok):
    k, t = tok
    return k == 's' or (k == 'i' and (t not in JS_WORDS or t in VALUE_WORDS))


def _header(out, owner):
    """The ( ) just closed belong to if / for / with / switch / catch or a function's parameters."""
    if owner is None:
        return False
    t = out[owner]
    if t[0] != 'i':
        return False
    before = _prev_sig(out, owner)
    if before is not None and out[before] == ('p', '.'):
        return False
    if t[1] in ('if', 'for', 'with', 'switch', 'catch', 'function'):
        return True
    return before is not None and (out[before] == ('i', 'function') or out[before] == ('p', '*'))


def _break_verdict(out, a, b, after_b, owner=None):
    if a is None or b is None or a[0] == 'c' or b[0] == 'c':
        return 'keep'
    doubled_a = a[0] == 'p' and a[1] in '+-' and len(out) > 1 and out[-2] == a        # x++ / x-- ends a statement
    doubled_b = b[0] == 'p' and b[1] in '+-' and after_b == b                         # ++x / --x starts one
    after_dot = len(out) > 1 and _prev_sig(out, len(out) - 1) is not None and out[_prev_sig(out, len(out) - 1)] == ('p', '.')
    if a[0] == 'p' and a[1] in CONT_AFTER and not doubled_a:
        return 'drop'
    if b[0] == 'p' and b[1] in CONT_BEFORE:
        return 'drop'
    b_starts = (b[0] == 'i' and b[1] not in ('in', 'instanceof', 'of', 'from', 'as')) or (b[0] == 's' and b[1][0] in '"\'') \
        or doubled_b or (b[0] == 'p' and b[1] in '!~' and after_b != ('p', '='))
    if a[0] == 'i' and not after_dot:
        if a[1] in ('return', 'break', 'continue'):
            return 'semi' if b_starts or (b[0] == 'p' and b[1] in '([+-') else 'keep'
        if a[1] in DROP_WORDS:
            return 'drop'
        if a[1] in JS_WORDS and a[1] not in VALUE_WORDS:
            return 'keep'
    if a == ('p', ')'):
        if _header(out, owner):
            return 'drop'
        if owner is not None and out[owner] == ('i', 'while'):
            return 'keep'                                                              # while (...) body, or the end of do ... while
    elif a == ('p', '}'):
        if b[0] == 'i' and b[1] in ('else', 'catch', 'finally', 'while'):
            return 'drop'
        if b_starts:
            return 'semi'
        if b[0] == 'p' and b[1] in '([' or (b[0] == 'p' and b[1] in '+-' and not doubled_b):
            return 'drop'
        return 'keep'
    elif not (a == ('p', ']') or a[0] in 'is' or doubled_a):
        return 'keep'
    # a ends a value: x, 1, 'x', ], ), x++
    if b_starts:
        return 'semi'
    if doubled_a:
        return 'keep'
    if b[0] == 'p' and b[1] in '([':
        return 'drop'
    if b[0] == 'p' and b[1] in '+-' and not doubled_b:
        return 'drop'
    if b[0] == 's' and b[1][0] == '`':
        return 'drop'
    return 'keep'


def _must_space(a, b):
    at, bt = a[1], b[1]
    if a[0] in 'is' and b[0] in 'is' and not (a[0] == 's' and at[0] in '"\'`') and not (b[0] == 's' and bt[0] in '"\'`'):
        return True
    if a[0] == 'p' and b[0] == 'p':
        return (at in '+-' and bt in '+-') or at == '/' or bt == '/' or (at == '<' and bt == '!') or (at == '-' and bt == '>')
    return (at == '/' and b[0] == 's') or (a[0] == 'i' and re.fullmatch(r'\d+', at) is not None and bt[:1] == '.')


VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
# Elements whose edges a space never shows at: space next to their tags goes. (Not li: lists drawn inline-block keep it.)
BLOCK = {'html', 'head', 'body', 'main', 'header', 'footer', 'nav', 'section', 'article', 'aside', 'div', 'p', 'h1', 'h2',
         'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'dl', 'dt', 'dd', 'table', 'thead', 'tbody', 'tfoot', 'tr', 'td', 'th', 'caption',
         'colgroup', 'col', 'form', 'fieldset', 'legend', 'figure', 'figcaption', 'blockquote', 'pre', 'hr', 'br', 'address',
         'details', 'summary', 'dialog', 'menu', 'meta', 'link', 'title', 'script', 'style', 'noscript', 'template', 'base',
         'source', 'track', 'hgroup', 'search', 'optgroup', 'option'}


def minify_html(text, c, rep):
    """Spaces collapse (never removed between words or inline elements); comments go; <pre>, <textarea>, scripts and
    styles keep their insides, minified only when safe. Inside <head>, space between tags goes."""
    out, i, n = [], 0, len(text)
    in_head = False
    last_block = True                    # the tag before this text is a block (or the start of the file)
    while i < n:
        j = text.find('<', i)
        chunk = text[i:j if j >= 0 else n]
        if chunk:
            if in_head and not chunk.strip():
                pass
            else:
                t = re.sub(r'\s+', ' ', chunk)               # no line breaks: a run of spaces is one space
                nm = re.match(r'<(/?)([a-zA-Z][a-zA-Z0-9-]*)', text[j:j + 40]) if j >= 0 else None
                if last_block or (out and out[-1].endswith(' ')):
                    t = t.lstrip(' ')
                if j < 0 or (nm and nm.group(2).lower() in BLOCK) or text.startswith('<!', j):
                    t = t.rstrip(' ')
                out.append(t)
        if j < 0:
            break
        if text.startswith('<!--', j):
            k = text.find('-->', j + 4)
            end = n if k < 0 else k + 3
            com = text[j:end]
            if com.startswith('<!--[if') or com.startswith('<!--<![') or com.startswith('<!--!'):
                out.append(com)
            i = end
            continue
        if text.startswith('<!', j) or text.startswith('<?', j):
            k = text.find('>', j)
            out.append(text[j:(n if k < 0 else k + 1)])
            i = n if k < 0 else k + 1
            continue
        m = re.match(r'<(/?)([a-zA-Z][a-zA-Z0-9-]*)', text[j:j + 40])
        if not m:
            out.append('<')
            i = j + 1
            continue
        k, q = j + m.end(), None
        while k < n:
            ch = text[k]
            if q:
                if ch == q:
                    q = None
            elif ch in '"\'':
                q = ch
            elif ch == '>':
                break
            k += 1
        tag_text = text[j:k + 1]
        name = m.group(2).lower()
        last_block = name in BLOCK
        # spaces inside the tag, outside quoted values; inside values where line breaks never matter
        parts = re.split(r'("[^"]*"|\'[^\']*\')', tag_text)
        for p in range(0, len(parts), 2):
            parts[p] = re.sub(r'\s+', ' ', parts[p]).replace(' >', '>')
            if p + 1 < len(parts) and re.search(r'(?:^|\s)(?:class|style|srcset|sizes|rel|d|points|viewBox|transform|content)=$', parts[p], re.I):
                parts[p + 1] = parts[p + 1][0] + re.sub(r'\s+', ' ', parts[p + 1][1:-1]).strip() + parts[p + 1][-1]
        out.append(''.join(parts))
        i = k + 1
        closing = bool(m.group(1))
        if name == 'head':
            in_head = not closing
        if not closing and name in ('script', 'style', 'pre', 'textarea'):
            close = re.compile(rf'</{name}\s*>', re.I).search(text, i)
            end = close.start() if close else n
            inner = text[i:end]
            if name == 'style' and c['minifyCss'] and inner.strip():
                try:
                    inner = minify_css(inner, c['fontDisplay'])
                except Unsafe as e:
                    rep['skipped'].append(f'inline style: {e}')
            elif name == 'script' and inner.strip():
                a = attrs_of(tag_text[len(m.group(0)):-1])
                typ = (a.get('type') or '').lower()
                if typ in ('application/ld+json', 'application/json', 'importmap'):
                    try:
                        inner = json.dumps(json.loads(inner), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
                    except ValueError:
                        pass
                elif typ in ('', 'text/javascript', 'application/javascript', 'module') and c['minifyJs']:
                    try:
                        inner = minify_js(inner)
                    except Unsafe as e:
                        rep['skipped'].append(f'inline script: {e}')
            out.append(inner)
            i = end
    return ''.join(out).strip()


# ================================================================ the build step

def build(folder, env, ctx):
    c = conf()
    rep = {'env': env, 'time': CTX.stamp(), 'html': [0, 0], 'css': [0, 0], 'js': [0, 0], 'pages': 0, 'dims': 0, 'lazy': 0,
           'lcp': 0, 'preloads': 0, 'deferred': 0, 'gz': 0, 'gzBytes': [0, 0], 'skipped': []}
    font_cache = {}
    sp = _speed()
    speed_cache, fonts_memo = {}, {}
    if sp:
        rep.update(sp.new_report())
        if c['selfHostFonts']:
            try:
                sp.host_fonts_in_css(folder, c, rep, fonts_memo)
            except Exception as e:
                rep['skipped'].append(f'Google Fonts in stylesheets: {e}')
    for f in CTX.walk(folder, {'.css'}):
        if not c['minifyCss'] or f.name.endswith('.min.css'):
            continue
        before = CTX.read(f)
        try:
            after = minify_css(before, c['fontDisplay'])
        except Unsafe as e:
            rep['skipped'].append(f'{CTX.rel_of(f, folder)}: {e}')
            continue
        if len(after) < len(before) or after != before:
            f.write_text(after, encoding='utf-8')
        rep['css'][0] += len(before.encode())
        rep['css'][1] += len(after.encode())
    for f in CTX.walk(folder, {'.js', '.mjs'}):
        if not c['minifyJs'] or f.name.endswith('.min.js'):
            continue
        before = CTX.read(f)
        try:
            after = minify_js(before)
        except (Unsafe, RecursionError) as e:
            rep['skipped'].append(f'{CTX.rel_of(f, folder)}: {e}')
            continue
        f.write_text(after, encoding='utf-8')
        rep['js'][0] += len(before.encode())
        rep['js'][1] += len(after.encode())
    step = getattr(ctx, 'pub_step', None)              # the publish dialog's progress
    pages_ = CTX.walk(folder, CTX.PAGE_EXT)
    for i, f in enumerate(pages_):
        if step and i % 10 == 0:
            step('Making the pages fast: images, fonts, minifying', i, len(pages_))
        rel = CTX.rel_of(f, folder)
        before = CTX.read(f)
        text = before
        if sp and c['selfHostFonts']:                    # first, so the fonts it hosts get preloaded below
            try:
                text = sp.font_links(text, folder, rel, rep, fonts_memo)
            except Exception as e:
                rep['skipped'].append(f'{sp.address(rel)}: Google Fonts {type(e).__name__}')
        text = tune_page(text, rel, folder, c, rep, font_cache) if (c['images'] or c['preload'] or c['deferScripts']) else text
        if sp:
            try:
                text = sp.tune(text, rel, folder, c, rep, speed_cache, fonts_memo=fonts_memo)
            except Exception as e:                       # never let a page break the build
                rep['skipped'].append(f'{sp.address(rel)}: {type(e).__name__}: {e}')
        if c['minifyHtml']:
            try:
                text = minify_html(text, c, rep)
            except Exception as e:                       # never let a page break the build
                rep['skipped'].append(f'{rel}: {e}')
        if text != before:
            f.write_text(text, encoding='utf-8')
        rep['pages'] += 1
        rep['html'][0] += len(before.encode())
        rep['html'][1] += len(text.encode())
    if c['cacheAssets']:
        step and step('Versioning stylesheets, scripts and pictures for browser caching')
        try:
            version_assets(folder, rep)
            write_headers(folder, env)
        except Exception as e:                            # never let caching break the build
            rep['skipped'].append(f'Asset versions: {type(e).__name__}: {e}')
    if c['gzip']:
        for f in CTX.walk(folder):
            if f.suffix.lower() in TEXT_GZ and f.stat().st_size > 1024:
                data = f.read_bytes()
                buf = io.BytesIO()
                with gzip.GzipFile(filename='', mode='wb', fileobj=buf, compresslevel=9, mtime=0) as gz:
                    gz.write(data)
                z = buf.getvalue()
                if len(z) < len(data) * 0.9:
                    f.with_name(f.name + '.gz').write_bytes(z)
                    rep['gz'] += 1
                    rep['gzBytes'][0] += len(data)
                    rep['gzBytes'][1] += len(z)
    with _lock:
        all_reps = dict(CTX.store.get('perf/report', {}) or {})
        all_reps[env] = rep
        CTX.store.put('perf/report', all_reps)


# ================================================================ browser caching: ?v=<hash> and _headers

ASSET_EXT = {'.css', '.js', '.mjs', '.woff2', '.woff', '.ttf', '.otf', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.svg', '.ico'}
HASHED_NAME = re.compile(r'[.-][0-9a-f]{8,}\.[a-z0-9]+$')
ATTR_REF = re.compile(r'''(<(?:link|script|img|source|image|use|input)\b[^>]*?\s(?:href|src|xlink:href)\s*=\s*)(["'])([^"'<>]+)\2''', re.I)
CSS_URL = re.compile(r'''url\(\s*(["']?)([^)"']+)\1\s*\)''', re.I)
HEADERS_MARK = '# Written by Covation Labs CMS at publish (Speed > browser caching).'
CACHE_RULES = (           # (paths, Cache-Control): pages link these with ?v=<hash>, so a publish reaches every browser at once
    (('/*.css', '/*.js', '/*.mjs'), 'public, max-age=3600, stale-while-revalidate=86400'),
    (('/*.woff2', '/*.woff', '/*.ttf', '/*.otf'), 'public, max-age=604800, stale-while-revalidate=2592000'),
    (('/*.png', '/*.jpg', '/*.jpeg', '/*.gif', '/*.webp', '/*.avif', '/*.svg', '/*.ico'), 'public, max-age=86400, stale-while-revalidate=604800'),
)


def _local(ref, base_dir, folder):
    """The file a same-site address points at, or None."""
    if not ref or ref.startswith(('data:', '#', 'mailto:', 'javascript:')) or '?' in ref or '#' in ref:
        return None
    u = urllib.parse.urlsplit(ref)
    if u.scheme or u.netloc:
        return None
    path = urllib.parse.unquote(u.path)
    full = (folder / path.lstrip('/')) if path.startswith('/') else (base_dir / path)
    try:
        full = full.resolve()
        full.relative_to(folder.resolve())
    except (ValueError, OSError):
        return None
    return full if full.suffix.lower() in ASSET_EXT and full.is_file() else None


def version_assets(folder, rep):
    """Add ?v=<content hash> to every stylesheet, script, font and picture a page or stylesheet of this site links, so a
    browser can keep them (see CACHE_RULES) and still gets the new file right after a publish changes it."""
    import hashlib
    hashes = {}

    def ver(p):
        k = str(p)
        if k not in hashes:
            hashes[k] = hashlib.sha1(p.read_bytes()).hexdigest()[:10]
        return hashes[k]

    def add(ref, p):
        return ref if HASHED_NAME.search(p.name) else f'{ref}?v={ver(p)}'
    n = 0
    for f in CTX.walk(folder, {'.css'}):          # stylesheets first: their hash then covers the fonts and pictures they use
        text = CTX.read(f)

        def css_ref(m):
            nonlocal n
            p = _local(m.group(2).strip(), f.parent, folder)
            if not p or p.suffix.lower() == '.css':
                return m.group(0)
            n += 1
            return f'url({m.group(1)}{add(m.group(2).strip(), p)}{m.group(1)})'
        new = CSS_URL.sub(css_ref, text)
        if new != text:
            f.write_text(new, encoding='utf-8')
    for f in CTX.walk(folder, CTX.PAGE_EXT):
        text = CTX.read(f)

        def html_ref(m):
            nonlocal n
            p = _local(m.group(3).strip(), f.parent, folder)
            if not p:
                return m.group(0)
            n += 1
            return f'{m.group(1)}{m.group(2)}{add(m.group(3).strip(), p)}{m.group(2)}'
        new = ATTR_REF.sub(html_ref, text)
        new = re.sub(r'(<style\b[^>]*>)(.*?)(</style>)', lambda m: m.group(1) + CSS_URL.sub(
            lambda u: (lambda p: u.group(0) if not p else f'url({u.group(1)}{add(u.group(2).strip(), p)}{u.group(1)})')(
                _local(u.group(2).strip(), f.parent, folder)), m.group(2)) + m.group(3), new, flags=re.S | re.I)
        if new != text:
            f.write_text(new, encoding='utf-8')
    rep['versioned'] = n


def write_headers(folder, env):
    """Cloudflare Pages reads _headers: caching for the versioned files, and the Markdown copies served as Markdown
    and kept out of search results. A _headers of the site's own goes first; rules it already has are not repeated."""
    try:
        from . import _urls_core as core
        host = core.host()
    except Exception:
        host = ''
    if host != 'cloudflare':
        return
    f = folder / '_headers'
    own = CTX.read(f) if f.is_file() else ''
    if HEADERS_MARK in own:
        own = own.split(HEADERS_MARK)[0]
    has_cache = 'cache-control' in own.lower()
    have = {line.strip() for line in own.splitlines() if line.startswith('/')}
    lines = [HEADERS_MARK]
    if not has_cache:
        for paths, value in CACHE_RULES:
            for p in paths:
                if p not in have:
                    lines += [p, f'  Cache-Control: {value}']
    if '/*.md' not in have:
        lines += ['/*.md', '  Content-Type: text/markdown; charset=utf-8', '  X-Robots-Tag: noindex']
    f.write_text((own.rstrip('\n') + '\n\n' if own.strip() else '') + '\n'.join(lines) + '\n', encoding='utf-8')


# ================================================================ admin API

def get_perf(h, login):
    h.json({'settings': conf(), 'reports': CTX.store.get('perf/report', {}) or {}})


def post_perf(h, login):
    b = h.body_json()
    with _lock:
        c = conf()
        for k in DEFAULTS:
            if k in b:
                c[k] = bool(b[k])
        CTX.store.put('perf/settings', c)
    get_perf(h, login)


ROUTES = {
    ('GET', 'perf'): ('seo.manage', get_perf),
    ('POST', 'perf'): ('settings.manage', post_perf),
}


def on_start(ctx):
    global CTX
    CTX = ctx
