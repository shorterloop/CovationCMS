"""URLs at publish time: canonicals, og:url, structured-data addresses and internal links on every page; the layout for
addresses without a trailing slash; the sitemap; redirect files for the host in use; and what this server answers
(301, 410, the trailing-slash rule, an earlier domain)."""
import html as htmllib
import json
import posixpath
import re
import shutil
import sys
import time
import traceback
import urllib.parse

from features import _urls_core as core

CTX = None
SITEMAP_MAX_URLS = 50000
SITEMAP_MAX_BYTES = 45 * 1024 * 1024          # under the protocol's 50 MB, with room for the XML around the rows
CLOUDFLARE_MAX = 2000                         # Cloudflare Pages: 2,000 static redirects per _redirects file
LD = re.compile(r'(<script\b[^>]*\btype\s*=\s*["\']application/ld\+json["\'][^>]*>)(.*?)(</script>)', re.I | re.S)
URL_KEYS = {'url', '@id', 'item', 'mainEntityOfPage'}
STUB = ('<!doctype html><html><head><meta charset="utf-8"><title>Moved</title><link rel="canonical" href="{canon}">'
        '<meta http-equiv="refresh" content="0; url={to}"><meta name="robots" content="noindex">'
        '<script>location.replace({js}+location.search+location.hash)</script></head>'
        '<body><p>This page moved to <a href="{to}">{shown}</a>.</p></body></html>\n')
# The 404 page of a static host, on production: the redirects again, for whatever the host's own rules did not catch
# (an address past Cloudflare's 2,000 rules, a host with no redirect file, a stub the host does not serve). The visitor
# goes on at once; search engines are told by the stubs and the host's rules.
FALLBACK_MARK = 'data-cms-redirects'
FALLBACK = ('<script ' + FALLBACK_MARK + '>(function(){{var M={map};var p=location.pathname;try{{p=decodeURI(p)}}catch(e){{}}'
            'var k=p.replace(/\\/index\\.html?$/i,"/").replace(/\\.html?$/i,"").replace(/\\/+$/,"")||"/";'
            'var t=M[k]||M[k.toLowerCase()];if(!t)return;'
            'location.replace(t+(t.indexOf("?")<0?location.search:"")+(t.indexOf("#")<0?location.hash:""))}})()</script>')
_state = {'v': None, 'ver': None, 't': 0.0}
_last_sync = [0.0]
_stash = {}
_live = {'doc': None, 'ver': None}


def setup(ctx):
    global CTX
    CTX = ctx


# ---------------------------------------------------------------- what the transforms need, cached

def state():
    t = time.monotonic()
    v = _state['v']
    if v and _state['ver'] == core._ver[0] and t - _state['t'] < 3:
        return v
    reg, rd = core.registry(), core.rules_doc()
    prim = core.primary()
    hosts = core.site_hosts(reg)
    forms, by_rel = {}, {}
    for r in reg['pages'].values():
        if r.get('present') and r.get('key'):
            if core.served(r):
                forms.setdefault(r['key'], r.get('path') or core.default_path(r['key']))
            by_rel[r.get('file')] = r
    v = {'prim': prim, 'primhost': core.host_of(prim), 'hosts': hosts, 'forms': forms, 'by_rel': by_rel,
         'redirects': {x['from']: x for x in rd['rules'] if not x.get('loop')}}
    _state.update(v=v, ver=core._ver[0], t=t)
    return v


def target_of(key, st):
    """Where a link to key should point now: (path or absolute URL, is_external) or None when it stays."""
    x = st['redirects'].get(key)
    if x and key not in st['forms'] and x.get('code') == 301 and x.get('to'):
        if not core.internal(x['to']):
            return x['to'], True
        key = x['to']
        return st['forms'].get(key) or core.default_path(key), False
    if key in st['forms']:
        return st['forms'][key], False
    return None


def fix_link(val, rel, st):
    got = core.resolve_key(val, rel, st['hosts'])
    if got is None:
        return None
    kind, h, key, tail, raw = got
    tgt = target_of(key, st)
    if tgt is None:
        if kind == 'abs' and st['prim'] and h != st['primhost']:
            return st['prim'] + (raw or '/') + tail                  # an earlier domain, an environment, localhost
        return None
    new, external = tgt
    if external:
        return new
    if kind == 'rel':
        x = st['redirects'].get(key)
        if not (x and key not in st['forms']):
            return None                                          # about.html and friends: clean_build points them
        return new + tail
    if kind == 'abs':
        return (st['prim'] + new if st['prim'] else new) + tail
    return None if new + tail == val else new + tail


def fix_links(text, rel, st):
    def sub_tag(m):
        tag = m.group(0)
        a = core.attrs(tag)
        if tag[:5].lower() == '<link' and set(a.get('rel', '').lower().split()) & {'canonical', 'stylesheet', 'icon', 'preload',
                                                                                    'modulepreload', 'preconnect', 'dns-prefetch', 'manifest'}:
            return tag
        return core.HREF.sub(lambda h: _swap(h, rel, st), tag)
    return re.sub(r'<(?:a|area|link)\b[^>]*>', sub_tag, text, flags=re.I)


def _swap(m, rel, st):
    out = fix_link(htmllib.unescape(m.group(3)), rel, st)
    if out is None:
        return m.group(0)
    return m.group(1) + m.group(2) + out.replace('"', '%22') + m.group(2)


def head_end(text):
    i = text.lower().find('</head>')
    return i if i >= 0 else 0


def fix_head(text, rel, st):
    """Exactly one canonical: the page's own absolute address on the primary domain (query dropped), unless the page
    names another address on purpose. og:url says the same. A noindex page never gets a canonical it did not have."""
    r = st['by_rel'].get(rel)
    own_key = core.key_of_rel(rel)
    own_path = CTX.page_url(rel)
    prim = st['prim']
    own = prim + own_path if prim else ''
    selfkeys = {own_key, *(core.history_keys(r) if r else [])}
    spans, keep, had_self = [], None, False
    for m in core.LINK.finditer(text):
        a = core.attrs(m.group(0))
        if 'canonical' not in a.get('rel', '').lower().split():
            continue
        spans.append((m.start(), m.end()))
        href = a.get('href', '').strip()
        if not href:
            continue
        got = core.resolve_key(href, rel, st['hosts'])
        if got is None:
            keep = keep or href
            continue
        k = got[2]
        x = st['redirects'].get(k)
        k2 = x['to'] if x and k not in st['forms'] and x.get('code') == 301 and core.internal(x.get('to')) else k
        if k in selfkeys or k2 in selfkeys:
            had_self = True
            continue
        if keep is None:
            keep = (prim + (st['forms'].get(k2) or core.default_path(k2))) if prim else href
    noidx = core.robots_noindex(text)
    if keep is None and own and (had_self or not noidx):
        keep = own
    og_spans, og_val = [], None
    for m in core.META.finditer(text):
        a = core.attrs(m.group(0))
        if a.get('property', '').lower() == 'og:url':
            og_spans.append((m.start(), m.end()))
            og_val = og_val or a.get('content', '')
    has_og = bool(re.search(r'<meta\b[^>]*\bproperty\s*=\s*["\']og:', text, re.I))
    og = keep or (fix_link(og_val, rel, st) or og_val if og_val else None)
    add_canon = f'<link rel="canonical" href="{htmllib.escape(keep)}">' if keep else ''
    add_og = f'<meta property="og:url" content="{htmllib.escape(og)}">' if og and (has_og or keep) else ''
    cuts = sorted(spans + og_spans)
    if not cuts and not add_canon and not add_og:
        return text, keep
    at = cuts[0][0] if cuts else head_end(text)
    out, pos = [], 0
    for s, e in cuts:
        out.append(text[pos:s])
        if s == at:
            out.append('\n'.join(x for x in (add_canon, add_og) if x))
        pos = e
    out.append(text[pos:])
    new = ''.join(out)
    if not cuts:
        new = text[:at] + '\n'.join(x for x in (add_canon, add_og) if x) + '\n' + text[at:]
    if new.count('\n\n') > text.count('\n\n'):          # only in the head: a blank line in the body can be part of a code sample
        i = head_end(new)
        new = re.sub(r'\n[ \t]*\n(?=[ \t]*<)', '\n', new[:i]) + new[i:]
    return new, keep


def fix_ld(text, rel, st, canon):
    """Structured data names the page by the same address as its canonical; other addresses on this site follow moves."""
    own_key = core.key_of_rel(rel)
    r = st['by_rel'].get(rel)
    selfkeys = {own_key, *(core.history_keys(r) if r else [])}

    def ld_url(v):
        got = core.resolve_key(v, rel, st['hosts'])
        if got is None or got[0] == 'rel':
            return None
        kind, h, key, tail, raw = got
        if key in selfkeys and canon and canon.startswith(st['prim'] or '\0'):
            frag = tail[tail.find('#'):] if '#' in tail else ''
            return canon + frag
        return fix_link(v, rel, st)

    def sub(m):
        try:
            data = json.loads(m.group(2))
        except ValueError:
            return m.group(0)
        changed = [False]

        def walk(o):
            if isinstance(o, dict):
                for k, v in list(o.items()):
                    if isinstance(v, str) and k in URL_KEYS:
                        nv = ld_url(v)
                        if nv and nv != v:
                            o[k] = nv
                            changed[0] = True
                    elif isinstance(v, (dict, list)):
                        walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(data)
        if not changed[0]:
            return m.group(0)
        return m.group(1) + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + m.group(3)
    return LD.sub(sub, text)


def transform_html(text, rel, env, ctx):
    if '</head>' not in text[:400000].lower() or core.is_stub(text):
        return text
    if env != 'preview' and time.monotonic() - _last_sync[0] > 15:
        try:
            core.sync()
        except Exception:
            sys.stderr.write('urls: sync before build failed:\n' + traceback.format_exc())
        _last_sync[0] = time.monotonic()
    st = state()
    if env != 'preview':
        text = fix_links(text, rel, st)
    text, canon = fix_head(text, rel, st)
    return fix_ld(text, rel, st, canon)


# ---------------------------------------------------------------- the build

def stub(canon, to):
    js = json.dumps(to).replace('<', '\\u003c')
    return STUB.format(canon=htmllib.escape(canon), to=htmllib.escape(to), shown=htmllib.escape(to), js=js)


def fallback_key(path):
    """The form the 404 page's script looks an address up by: no index.html, no .html, no trailing slash."""
    k = '/' + str(path).strip().strip('/')
    k = re.sub(r'/index\.html?$', '/', k, flags=re.I)
    k = re.sub(r'\.html?$', '', k, flags=re.I)
    return k.rstrip('/') or '/'


def write_fallback(folder, live):
    """Put the live redirects into the built 404.html (made when the site has none), for every static host."""
    if core.host() == 'cms':
        return 0                                            # this server answers with real 301s itself
    m = {}
    for frm, x in live['rules'].items():
        if x.get('code') != 301 or not x.get('to'):
            continue
        k = fallback_key(frm)
        if k == '/' or (core.internal(x['to']) and fallback_key(x['to']) == k):
            continue
        m.setdefault(k, x['to'])
        m.setdefault(k.lower(), x['to'])
    nf = folder / '404.html'
    if nf.is_file():
        text = nf.read_text(encoding='utf-8', errors='replace')
        text = re.sub(r'<script ' + FALLBACK_MARK + r'>.*?</script>', '', text, flags=re.S)
    elif m:
        text = ('<!doctype html><html><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>Not found</title>'
                '</head><body><h1>Page not found</h1><p><a href="/">Go to the home page</a></p></body></html>\n')
    else:
        return 0
    if m:
        script = FALLBACK.format(map=json.dumps(m, separators=(',', ':'), sort_keys=True).replace('<', '\\u003c'))
        head = re.search(r'<head\b[^>]*>', text, re.I)
        text = text[:head.end()] + script + text[head.end():] if head else script + text
    drop(nf)
    nf.write_text(text, encoding='utf-8')
    return len(m)


def drop(p):
    for q in (p, p.with_name(p.name + '.gz'), p.with_name(p.name + '.br')):
        if q.is_file():
            q.unlink()


def move_page(a, b):
    drop(b)
    a.replace(b)
    for ext in ('.gz', '.br'):
        x = a.with_name(a.name + ext)
        if x.is_file():
            x.replace(b.with_name(b.name + ext))


def built_pages(folder):
    out = {}
    for p in CTX.walk(folder, CTX.PAGE_EXT):
        rel = CTX.rel_of(p, folder)
        if core.skip_rel(rel):
            continue
        out[rel] = p
    return out


def flatten(folder):
    """Without a trailing slash, about/index.html goes back to about.html (served at /about on every host). On Cloudflare
    Pages the site's own folder pages (pricing/index.html) become pricing.html too: it adds a slash to every folder."""
    if core.host() in core.FLAT_HOSTS:
        flatten_folders(folder)
        return
    prefix = CTX.STUB.split('{url}')[0][:60]
    for rel, p in list(built_pages(folder).items()):
        stem = rel.rsplit('.', 1)[0]
        inner = folder / stem / 'index.html'
        if not rel.endswith('.html') or posixpath.basename(rel) == 'index.html' or not inner.is_file():
            continue
        if CTX.page_url(rel).endswith('/'):
            continue
        try:
            head = p.read_text(encoding='utf-8', errors='replace')[:400]
        except OSError:
            continue
        if not head.startswith(prefix):
            continue
        move_page(inner, p)
        d = folder / stem
        try:
            d.rmdir()
        except OSError:
            pass


def flatten_folders(folder):
    pages = {rel: p for rel, p in built_pages(folder).items() if rel.endswith('/index.html') and not CTX.page_url(rel).endswith('/')}
    todo = []
    for rel, p in pages.items():
        flat = folder / (posixpath.dirname(rel) + '.html')
        try:
            if flat.is_file() and not core.is_stub(flat.read_text(encoding='utf-8', errors='replace')[:4000]):
                continue                                # a page of its own lives there
            text = p.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        todo.append((rel, p, flat, text))
    st = state()
    for rel, p, flat, text in todo:                     # every address first, while all the files are still where the links say
        base = posixpath.dirname(rel)
        new = CTX.themes.absolutize(text, rel, folder)
        new = CTX.CSS_URL.sub(lambda m: f'url({m.group(1)}/{posixpath.normpath(posixpath.join(base, m.group(2)))}{m.group(1)})', new)
        if new != text:
            new = fix_links(new, rel, st)
            drop(p)                                     # with its compressed copies, made from the old text
            p.write_text(new, encoding='utf-8')
    for rel, p, flat, text in todo:
        move_page(p, flat)
        try:
            p.parent.rmdir()
        except OSError:
            pass                                        # blog/ keeps its posts


def rewrite_stubs(folder, st):
    """Redirect pages say where they go with an absolute canonical and the page's served address (no extra hop)."""
    prim = st['prim']
    for rel, p in built_pages(folder).items():
        try:
            text = p.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        if len(text) > 4000 or not core.is_stub(text):
            continue
        m = re.search(r'http-equiv=["\']refresh["\'][^>]*content=["\']\s*0\s*[;,]\s*url\s*=\s*([^"\']+)["\']', text, re.I)
        if not m:
            continue
        to = htmllib.unescape(m.group(1)).strip()
        got = core.resolve_key(to, rel, st['hosts'])
        if got is None:
            continue
        tgt = target_of(got[2], st)
        path = tgt[0] if tgt else core.default_path(got[2])
        if tgt and tgt[1]:
            canon = to_ = path
        else:
            canon, to_ = (prim + path if prim else path), path
        new = stub(canon, to_)
        if new != text:
            drop(p)
            p.write_text(new, encoding='utf-8')


def drop_unpublished(folder):
    reg = core.registry()
    for r in reg['pages'].values():
        if not (r.get('present') and r.get('unpublished') and r.get('kind') == 'file'):
            continue
        rel = r['file']
        stem = rel.rsplit('.', 1)[0]
        cands = [rel]
        if posixpath.basename(rel) != 'index.html':
            cands += [stem + '/index.html', stem + '.html']
        for c in cands:
            drop(folder / c)
        d = folder / stem
        if d.is_dir():
            try:
                d.rmdir()
            except OSError:
                pass


def live_doc(folder, reg, rd):
    """What production answers once this build is live: its pages, its redirects and its gone addresses."""
    pages = {}
    for rel, p in built_pages(folder).items():
        try:
            head = p.read_text(encoding='utf-8', errors='replace')[:4000]
        except OSError:
            continue
        if core.is_stub(head):
            continue
        k = core.key_of_rel(rel)
        pages.setdefault(k, None)
    by_key = {}
    for r in reg['pages'].values():
        if core.served(r) and r.get('key') in pages:
            by_key.setdefault(r['key'], r.get('path'))
    for k in pages:
        pages[k] = by_key.get(k) or core.default_path(k)
    rules = {}
    for x in rd['rules']:
        if x['from'] in pages or x.get('loop'):
            continue
        to = x.get('to') or ''
        if x.get('code') == 301 and core.internal(to):
            to = pages.get(to) or by_key.get(to) or core.default_path(to)
        rules[x['from']] = {'to': to, 'code': x.get('code', 301), 'id': x['id']}
    gone = set()
    for r in reg['pages'].values():
        if r.get('liveKey') and core.served(r):
            continue
        for k in (r.get('liveKeys') or []) + [h['key'] for h in r.get('history') or [] if h.get('live')]:
            if k not in pages and k not in rules:
                gone.add(k)
    return {'time': core.now(), 'primary': core.primary(), 'slash': core.slash(), 'host': core.host(),
            'oldHosts': core.old_hosts(reg), 'pages': pages, 'rules': rules, 'gone': sorted(gone)}


def verify(folder, reg):
    """After the build: what each live page really carries (canonicals, og:url), for the checks."""
    for rel, p in built_pages(folder).items():
        try:
            text = p.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        if core.is_stub(text[:4000]):
            continue
        k = core.key_of_rel(rel)
        for r in reg['pages'].values():
            if r.get('key') == k and r.get('liveKey') == k:
                ogs = [core.attrs(m.group(0)).get('content', '') for m in core.META.finditer(text)
                       if core.attrs(m.group(0)).get('property', '').lower() == 'og:url']
                r['built'] = {'canonicals': core.canonicals(text), 'ogUrl': ogs, 'noindex': core.robots_noindex(text)}
                break


def write_stubs(folder, live):
    """S3 and GitHub Pages have no redirect rules: the old address gets a page that says where it went."""
    if core.host() not in core.STUB_HOSTS:
        return
    prim = live['primary']
    for frm, x in live['rules'].items():
        if x['code'] != 301 or frm == '/' or not core.page_like(frm):
            continue
        base = frm.strip('/')
        if (folder / base / 'index.html').exists() or (folder / (base + '.html')).exists():
            continue
        to = x['to']
        canon = to if not core.internal(to) else (prim + to if prim else to)
        f = folder / (base + '.html') if (not live['slash'] and core.host() == 'github') else folder / base / 'index.html'
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(stub(canon, to), encoding='utf-8')


def build(folder, env, ctx):
    try:
        _build(folder, env)
    except Exception:
        sys.stderr.write('urls: build step failed (the publish goes on):\n' + traceback.format_exc())


def _build(folder, env):
    core.forget()
    if not core.slash():
        flatten(folder)
    drop_unpublished(folder)
    if env != CTX.PROD:
        rewrite_stubs(folder, state())
        return
    reg, rd = core.sync(publishing=True)
    _last_sync[0] = time.monotonic()
    st = state()
    rewrite_stubs(folder, st)
    live = live_doc(folder, reg, rd)
    write_stubs(folder, live)
    write_fallback(folder, live)
    verify(folder, reg)
    core.save(core.REG, reg)
    prev = core.load(core.LIVE, None)
    if prev and prev.get('time') != live['time']:
        core.save(core.LIVE_PREV, prev)
    core.save(core.LIVE, live)
    _live.update(doc=live, ver=None)
    files = sitemap_files(reg, folder)
    files.update(host_files(live, reg))
    _stash['files'] = files
    n = sum(1 for r in reg['pages'].values() if r.get('inSitemap'))
    if live.get('pages') != (prev or {}).get('pages') or live.get('primary') != (prev or {}).get('primary'):
        core.notify('sitemap_regenerated', 'Sitemap regenerated', f'{n} address{"es" if n != 1 else ""} on {live["primary"] or "the site"}.')


def generated(src, env, ctx):
    if env != CTX.PROD:
        return {}
    try:
        if src.resolve() != (CTX.ENV_SRC / CTX.PROD).resolve():
            return {}
    except OSError:
        return {}
    files = _stash.pop('files', None)
    if files is None:
        reg = core.registry()
        files = sitemap_files(reg)
    return files


# ---------------------------------------------------------------- sitemap

SITEMAP_IMAGES = 1000             # Google reads up to 1,000 images for one address
IMG_SRC = re.compile(r'<img\b[^>]*?\ssrc\s*=\s*["\']([^"\'<>]+)["\']', re.I)
OG_IMAGE = re.compile(r'<meta\b[^>]*?property\s*=\s*["\']og:image["\'][^>]*?content\s*=\s*["\']([^"\'<>]+)["\']'
                      r'|<meta\b[^>]*?content\s*=\s*["\']([^"\'<>]+)["\'][^>]*?property\s*=\s*["\']og:image["\']', re.I)
NOT_PHOTO = re.compile(r'\.(svg|ico|gif)(\?|$)|/(logos?|icons?|favicons?)/|[/_-](logo|icon|favicon)s?([._-][^/]*)?$', re.I)
PIC_STEM = re.compile(r'(\.[0-9a-f]{10})?\.\w+(\?.*)?$')      # what follows a picture's name: the cache version and the extension
HREFLANG = re.compile(r'<link\b[^>]*?rel\s*=\s*["\']alternate["\'][^>]*>', re.I)
SITEMAP_XSL = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Written by Covation Labs CMS: shows sitemap.xml as a table in a browser. Search engines read the XML and ignore this. -->
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:s="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:image="http://www.google.com/schemas/sitemap-image/1.1" xmlns:xhtml="http://www.w3.org/1999/xhtml">
<xsl:output method="html" encoding="UTF-8" indent="yes"/>
<xsl:template match="/">
<html lang="en"><head><meta charset="utf-8"/><meta name="robots" content="noindex"/><title>Sitemap</title>
<style>body{font:15px/1.5 system-ui,sans-serif;margin:32px;color:#1d2330}h1{font-size:22px;margin:0 0 4px}p{color:#5b6372;margin:0 0 20px}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #e3e6ec;vertical-align:top}
th{font-size:13px;color:#5b6372;font-weight:600}a{color:#2b4bb9;text-decoration:none}a:hover{text-decoration:underline}.n{white-space:nowrap;color:#5b6372}</style></head>
<body><h1>Sitemap</h1>
<xsl:choose>
<xsl:when test="s:sitemapindex">
<p><xsl:value-of select="count(s:sitemapindex/s:sitemap)"/> sitemaps. This file is for search engines; it is shown here as a table.</p>
<table><tr><th>Sitemap</th><th>Last change</th></tr>
<xsl:for-each select="s:sitemapindex/s:sitemap"><tr><td><a href="{s:loc}"><xsl:value-of select="s:loc"/></a></td><td class="n"><xsl:value-of select="substring(s:lastmod,1,10)"/></td></tr></xsl:for-each>
</table></xsl:when>
<xsl:otherwise>
<p><xsl:value-of select="count(s:urlset/s:url)"/> pages. This file is for search engines; it is shown here as a table.</p>
<table><tr><th>Page</th><th>Pictures</th><th>Languages</th><th>Last change</th></tr>
<xsl:for-each select="s:urlset/s:url"><tr><td><a href="{s:loc}"><xsl:value-of select="s:loc"/></a></td>
<td class="n"><xsl:value-of select="count(image:image)"/></td><td class="n"><xsl:value-of select="count(xhtml:link)"/></td>
<td class="n"><xsl:value-of select="substring(s:lastmod,1,10)"/></td></tr></xsl:for-each>
</table></xsl:otherwise></xsl:choose></body></html>
</xsl:template></xsl:stylesheet>
'''


def _built_page(folder, rel):
    """The built file of a page, wherever the slash setting put it."""
    if not folder or not rel:
        return ''
    stem = rel[:-len('/index.html')] if rel.endswith('/index.html') else rel.rsplit('.', 1)[0]
    for cand in (rel, stem + '.html', stem + '/index.html'):
        f = folder / cand
        if f.is_file():
            try:
                return f.read_text(encoding='utf-8', errors='replace')
            except OSError:
                return ''
    return ''


def _page_extras(text, url):
    """(share pictures, other pictures, hreflang alternates) of a built page, for the image and language extensions of the
    sitemap. Header, menu and footer pictures, logos and icons are left out, and so is the dark twin of a picture
    (photo-dark.webp next to photo.webp)."""
    main = re.search(r'<main\b[^>]*>(.*)</main>', text, re.I | re.S)
    body = main.group(1) if main else re.sub(r'<(header|nav|footer)\b.*?</\1\s*>', ' ', text, flags=re.I | re.S)
    share, imgs, seen = [], [], set()
    for m in list(OG_IMAGE.finditer(text)) + list(IMG_SRC.finditer(body)):
        src = htmllib.unescape((m.group(1) or (m.group(2) if m.re is OG_IMAGE else '') or '').strip())
        if not src or src.startswith('data:'):
            continue
        a = re.sub(r'\?v=[0-9a-f]{10}$', '', urllib.parse.urljoin(url, src))      # the browser-cache version is not part of the picture
        if not a.startswith(('http://', 'https://')) or a in seen or NOT_PHOTO.search(urllib.parse.urlsplit(a).path):
            continue                                # logos, icons and spacers are not pictures people search for
        seen.add(a)
        (share if m.re is OG_IMAGE else imgs).append(a)
    stems = {PIC_STEM.sub('', a) for a in seen}
    imgs = [a for a in imgs if not (re.search(r'[-_]dark$', PIC_STEM.sub('', a), re.I) and PIC_STEM.sub('', a)[:-5] in stems)]
    langs = []
    for m in HREFLANG.finditer(text[:200000]):
        tag = m.group(0)
        hl = re.search(r'hreflang\s*=\s*["\']([^"\']+)', tag, re.I)
        hr = re.search(r'href\s*=\s*["\']([^"\']+)', tag, re.I)
        if hl and hr:
            langs.append((hl.group(1).strip(), urllib.parse.urljoin(url, htmllib.unescape(hr.group(1).strip()))))
    return share, imgs, langs


def sitemap_files(reg, folder=None):
    """sitemap.xml (an index of sitemap-N.xml past 50,000 addresses or 50 MB): every address search engines may list,
    with its last real change, its pictures (Google's image extension; each picture once) and its language versions (hreflang), and
    sitemap.xsl, which shows it as a table in a browser. No changefreq or priority: Google and Bing ignore them. Every
    publish writes it, also with no page to list and while the whole site is hidden from search engines (robots.txt and
    the noindex tags still keep them away): without one, a host can go on answering with an old copy."""
    prim = core.primary()
    seen, pages, rows = set(), [], []
    any_img = any_lang = False
    for r in sorted(reg['pages'].values(), key=lambda r: (r.get('path') != '/', r.get('path') or '')):
        url = r.get('url')
        if not r.get('inSitemap') or not url or url in seen:
            continue
        seen.add(url)
        pages.append((r, url, _page_extras(_built_page(folder, r.get('file')), url) if folder else ([], [], [])))
    # A picture that several pages show is listed once: on the page that shares it, else on the first page that shows it.
    owner = {}
    for which in (0, 1):
        for r, url, extras in pages:
            for i in extras[which]:
                owner.setdefault(i, url)
    for r, url, (share, imgs, langs) in pages:
        lm = core.stamp_tz(r.get('lastmod') or r.get('published') or '')
        imgs = [i for i in share + imgs if owner[i] == url][:SITEMAP_IMAGES]
        any_img, any_lang = any_img or bool(imgs), any_lang or bool(langs)
        row = f'  <url>\n    <loc>{htmllib.escape(url)}</loc>' + (f'\n    <lastmod>{lm}</lastmod>' if lm else '')
        row += ''.join(f'\n    <xhtml:link rel="alternate" hreflang="{htmllib.escape(hl)}" href="{htmllib.escape(hr)}"/>' for hl, hr in langs)
        row += ''.join(f'\n    <image:image><image:loc>{htmllib.escape(i)}</image:loc></image:image>' for i in imgs)
        rows.append((row + '\n  </url>', lm))
    ns = ' xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"' + \
        (' xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"' if any_img else '') + \
        (' xmlns:xhtml="http://www.w3.org/1999/xhtml"' if any_lang else '')
    xsl = '<?xml-stylesheet type="text/xsl" href="/sitemap.xsl"?>\n'
    head = f'<?xml version="1.0" encoding="UTF-8"?>\n{xsl}<urlset{ns}>\n'
    foot = '\n</urlset>\n'
    parts, cur, size = [], [], 0
    for row, lm in rows:
        if cur and (len(cur) >= SITEMAP_MAX_URLS or size + len(row) > SITEMAP_MAX_BYTES):
            parts.append(cur)
            cur, size = [], 0
        cur.append((row, lm))
        size += len(row.encode('utf-8')) + 1
    parts.append(cur)
    if len(parts) == 1:
        return {'sitemap.xml': head + '\n'.join(r for r, _ in parts[0]) + foot, 'sitemap.xsl': SITEMAP_XSL}
    out, idx = {}, []
    for i, part in enumerate(parts, 1):
        name = f'sitemap-{i}.xml'
        out[name] = head + '\n'.join(r for r, _ in part) + foot
        lm = max((x for _, x in part if x), default='')
        idx.append(f'  <sitemap><loc>{htmllib.escape(prim)}/{name}</loc>' + (f'<lastmod>{lm}</lastmod>' if lm else '') + '</sitemap>')
    out['sitemap.xml'] = ('<?xml version="1.0" encoding="UTF-8"?>\n' + xsl + '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                          + '\n'.join(idx) + '\n</sitemapindex>\n')
    out['sitemap.xsl'] = SITEMAP_XSL
    return out


# ---------------------------------------------------------------- redirect files for the host in use

def own_file(name):
    f = CTX.ENV_SRC / CTX.PROD / name
    return CTX.read(f) if f.is_file() else ''


def host_rules(live):
    """(from path, to, code) for every live redirect, in the served form."""
    out = []
    for frm, x in sorted(live['rules'].items()):
        if x['code'] != 301:
            continue
        out.append((frm if frm == '/' or not core.page_like(frm) else core.default_path(frm), x['to']))
    return out


def host_files(live, reg):
    h = core.host()
    prim = live['primary']
    olds = live['oldHosts']
    rules = host_rules(live)
    note = '# Written by Covation Labs CMS at publish, from the URL registry. Edit redirects in Website health > URLs.\n'
    if h == 'netlify':
        lines = [f'https://{o}/* {prim}/:splat 301!' for o in olds if prim]
        lines += [f'{f}  {t}  301!' for f, t in rules]           # ! : the rule wins over a file left at the old address
        own = own_file('_redirects')
        return {'_redirects': (own.rstrip('\n') + '\n\n' if own.strip() else '') + note + '\n'.join(lines) + '\n'}
    if h == 'cloudflare':
        lines = []
        for f, t in rules:
            lines.append(f'{f}  {t}  301')
            alt = f.rstrip('/') if f.endswith('/') and f != '/' else (f + '/' if core.page_like(f) and f != '/' else '')
            if alt and alt != t:
                lines.append(f'{alt}  {t}  301')
        extra = ''
        if len(lines) > CLOUDFLARE_MAX:
            extra = f'# {len(lines) - CLOUDFLARE_MAX} more redirects did not fit (Cloudflare Pages takes 2,000): add them as Bulk Redirects.\n'
            lines = lines[:CLOUDFLARE_MAX]
        if olds:
            extra += ''.join(f'# {o} -> {prim}: Cloudflare Pages has no domain redirects here. Add a Bulk Redirect or a Redirect Rule for {o}.\n' for o in olds)
        own = own_file('_redirects')
        return {'_redirects': (own.rstrip('\n') + '\n\n' if own.strip() else '') + note + extra + '\n'.join(lines) + '\n'}
    if h == 'vercel':
        try:
            cfg = json.loads(own_file('vercel.json') or '{}')
        except ValueError:
            cfg = {}
        reds = list(cfg.get('redirects') or [])
        reds += [{'source': '/:path*', 'has': [{'type': 'host', 'value': o}], 'destination': f'{prim}/:path*', 'statusCode': 301}
                 for o in olds if prim]
        reds += [{'source': f, 'destination': t, 'statusCode': 301} for f, t in rules]
        cfg.update(cleanUrls=True, trailingSlash=bool(live['slash']), redirects=reds)
        return {'vercel.json': json.dumps(cfg, indent=2) + '\n'}
    if h == 'firebase':
        try:
            cfg = json.loads(own_file('firebase.json') or '{}')
        except ValueError:
            cfg = {}
        hosting = cfg.get('hosting') if isinstance(cfg.get('hosting'), dict) else {}
        hosting.setdefault('public', '.')
        hosting.setdefault('ignore', ['firebase.json', '**/.*', '**/node_modules/**'])
        reds = [r for r in hosting.get('redirects') or [] if not r.get('cms')]
        reds += [{'source': f, 'destination': t, 'type': 301} for f, t in rules]
        hosting.update(cleanUrls=True, trailingSlash=bool(live['slash']), redirects=reds)
        cfg['hosting'] = hosting
        return {'firebase.json': json.dumps(cfg, indent=2) + '\n'}
    return {}


HOST_NOTES = {
    'cms': 'This server answers moved addresses with a real 301, removed pages with 410 Gone, and sends an earlier domain to the new one.',
    'netlify': 'Publish writes _redirects with real 301s (forced, so they win over old files). Netlify cannot answer 410: removed pages get its 404. '
               'An earlier domain redirects once it is added to the site as a domain alias.',
    'cloudflare': 'Publish writes _redirects with real 301s (2,000 at most; past that, the 404 page sends visitors on). Cloudflare Pages cannot answer 410 from _redirects: removed pages get its 404. '
                  'An earlier domain needs a Bulk Redirect or Redirect Rule in the Cloudflare dashboard.',
    'vercel': 'Publish writes vercel.json with real 301s, the trailing-slash rule, and host redirects for an earlier domain (add that domain to the project). '
              'Removed pages get Vercel\'s 404, not 410.',
    'firebase': 'Publish writes firebase.json (run firebase deploy from the published folder) with real 301s and the trailing-slash rule. '
                'Removed pages get the 404 page, not 410. An earlier domain: add it in the Firebase console and choose "Redirect" to the new one.',
    'aws': 'S3 and CloudFront have no redirect file here: each moved address gets a small page with a canonical and an instant meta refresh. '
           'Search engines follow it, but a true 301 needs S3 object redirect rules or a CloudFront function. Removed pages get the bucket\'s 404.',
    'github': 'GitHub Pages has no redirect file: each moved address gets a small page with a canonical and an instant meta refresh. '
              'A true 301 is not possible on GitHub Pages. Removed pages get its 404.',
    'other': 'Each moved address gets a small page with a canonical and an instant meta refresh. For true 301s and 410s, add rules on your host.',
}
FALLBACK_NOTE = ('The published 404 page also carries every redirect: a moved address the host does not answer still sends the '
                 'visitor on, on any host.')

OLD_DOMAIN_GUIDE = {
    'cms': 'Point {old} at this server too: it answers every address there with a 301 to the same address on {new}.',
    'netlify': 'In Netlify, add {old} as a domain alias of this site. Publish writes a rule that sends every address there to {new} with a 301.',
    'cloudflare': 'In Cloudflare, add a Bulk Redirect (or a Redirect Rule) from {old}/* to {new}/$1 with status 301, keeping the path.',
    'vercel': 'In Vercel, add {old} to the project. Publish writes a host redirect that sends every address there to {new} with a 301.',
    'firebase': 'In the Firebase console (Hosting > Add custom domain), add {old} and choose "Redirect" to {new}.',
    'aws': 'Make an S3 bucket named {old} set to "Redirect requests for an object" to {new} (https), with CloudFront and the DNS for {old} in front.',
    'github': 'GitHub Pages serves one domain per site. Keep {old} on a host that can redirect (for example Cloudflare: a redirect rule to {new}).',
    'other': 'On the host that serves {old}, add a permanent (301) redirect of every address to the same address on {new}.',
}


# ---------------------------------------------------------------- this server: 301, 410, the trailing slash, an earlier domain

def live():
    d = _live['doc']
    if d is None:
        d = _live['doc'] = core.load(core.LIVE, {})
    return d


def public_answer(h, path, head):
    doc = live()
    if not doc:
        return None
    q = ('?' + h.path.split('?', 1)[1]) if '?' in h.path else ''
    hostname = h.request_host()
    prim = doc.get('primary') or ''
    if hostname and hostname in (doc.get('oldHosts') or []) and prim:
        return redirect(h, prim + path + q)
    raw = urllib.parse.unquote(path)
    key = core.key_of(raw)
    pages = doc.get('pages') or {}
    x = (doc.get('rules') or {}).get(key)
    if x and key not in pages and (core.page_like(key) or raw.lower().endswith(('.html', '.htm')) or key == raw):
        if x['code'] == 410:
            return gone(h)
        to = x['to']
        return redirect(h, to + (q if '?' not in to else ''))
    want = pages.get(key)
    if want is not None and (core.page_like(key) or raw.lower().endswith(('.html', '.htm'))):
        if raw != want and raw != want + 'index.html':
            if raw.lower().endswith(('.html', '.htm')) or raw.rstrip('/') == want.rstrip('/'):
                return redirect(h, want + q)
        if raw.endswith(('/index.html', '/index.htm')) and want != raw:
            return redirect(h, want + q)
        if not want.endswith('/') and want != '/':
            base = CTX.PUBLISHED / want.lstrip('/')
            if base.is_dir() and (base / 'index.html').is_file() and not (CTX.PUBLISHED / (want.lstrip('/') + '.html')).is_file():
                return want + '/'                       # served without the slash: no redirect to the folder
        return None
    if key in set(doc.get('gone') or []) and not h.resolve(CTX.PUBLISHED, path):
        return gone(h)
    return None


def redirect(h, to):
    h.redirect(to, headers=[('Cache-Control', 'public, max-age=3600')], status=301)   # an hour: a rollback reaches browsers
    return True


def gone(h):
    nf = CTX.PUBLISHED / '404.html'
    body = nf.read_bytes() if nf.is_file() else b'<!doctype html><meta charset="utf-8"><title>Gone</title><p>This page has been removed.</p>'
    h.send(body, 'text/html; charset=utf-8', 410, headers=[('X-Robots-Tag', 'noindex'), ('Cache-Control', 'no-cache')])
    return True


def after_publish(env, entry, ctx):
    if env != CTX.PROD or not entry.get('rollback'):
        return
    cur, prev = core.load(core.LIVE, None), core.load(core.LIVE_PREV, None)
    if prev:
        core.save(core.LIVE, prev)
        if cur:
            core.save(core.LIVE_PREV, cur)
        _live.update(doc=prev)
    core.sync(publishing=True, rollback=True)


def forget_live():
    _live['doc'] = None
