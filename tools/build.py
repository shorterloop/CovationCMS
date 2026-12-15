#!/usr/bin/env python3
"""Build web2: a static, redesigned shorterloop.com that opens from disk (file://).

    python3 tools/build.py

Reads (never writes):
  ../shorterloop.com-mirror   the copy of shorterloop.com: page payloads, images, stylesheets
  ../frontend                 the Angular app: design tokens, fonts, icons
  tools/harvest/*.json        each page's content with every click state (tools/harvest.js)
Writes: web2's pages (index.html, <page>/index.html) and assets/.

Python 3 standard library only.
"""
import base64
import hashlib
import json
import os
import re
import shutil
import sys
from html import escape, unescape
from urllib.parse import urlparse, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from w2 import css as C          # noqa: E402
from w2 import dom               # noqa: E402
from w2 import icons as I        # noqa: E402
from w2 import rsc               # noqa: E402
from w2 import shell             # noqa: E402
from w2 import tools as T        # noqa: E402
from w2 import polish            # noqa: E402
from w2 import home              # noqa: E402
from w2 import pages             # noqa: E402
from w2 import careers as CAREERS  # noqa: E402
from w2 import security as SECURITY  # noqa: E402
from w2 import feedback as FEEDBACK  # noqa: E402
from w2 import ledes as LEDES  # noqa: E402
from w2 import readable as READABLE  # noqa: E402
from w2 import home_demo as HOME_DEMO  # noqa: E402
from w2 import faq as FAQ  # noqa: E402
from w2 import register as REGISTER  # noqa: E402
from w2 import autotabs as AUTOTABS  # noqa: E402
from w2 import videos as VIDEOS  # noqa: E402
from w2 import crumbs as CRUMBS  # noqa: E402
from w2 import og as OG  # noqa: E402
from w2 import webp as WEBP  # noqa: E402

WEB2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.dirname(WEB2)
MIRROR = os.path.join(BASE, 'shorterloop.com-mirror')
SITE = os.path.join(MIRROR, 'site')
FRONTEND = os.path.join(BASE, 'frontend')
HARVEST = os.path.join(WEB2, 'tools', 'harvest')
ASSETS = os.path.join(WEB2, 'assets')
LIVE = 'https://shorterloop.com'

MANIFEST = json.load(open(os.path.join(MIRROR, 'manifest.json')))
FILES = MANIFEST['files']
REDIRECTS = MANIFEST.get('redirects', {})
PAGES = sorted(k for k, v in FILES.items() if v.get('kind') == 'html' and v.get('status') == 200)
PAGE_SET = set(PAGES)
ICONS = I.load(FRONTEND)

report = {'missing_assets': set(), 'live_links': set(), 'copied': 0}


# ---- paths ------------------------------------------------------------------------------------------

def out_file(page):
    return 'index.html' if page == '/' else page.strip('/') + '/index.html'


def rel_from(page, target):
    """Relative path from page's index.html to a file path inside web2 (e.g. 'assets/x.css')."""
    depth = 0 if page == '/' else page.strip('/').count('/') + 1
    return '../' * depth + target


def page_href(from_page, path, frag=''):
    return rel_from(from_page, out_file(path)) + frag


def slug(page):
    return 'index' if page == '/' else page.strip('/').replace('/', '__')


# ---- assets -----------------------------------------------------------------------------------------

EXT = {'image/avif': 'avif', 'image/webp': 'webp', 'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif',
       'image/svg+xml': 'svg', 'image/x-icon': 'ico', 'application/pdf': 'pdf', 'text/plain; charset=utf-8': 'txt',
       'text/html; charset=utf-8': 'html', 'video/mp4': 'mp4'}
_copied = {}


def asset_entry(url):
    """The copy's manifest entry for a URL as a page wrote it, or None."""
    u = unescape(url.strip())
    if u.startswith('//'):
        u = 'https:' + u
    for key in (u, u.split('#')[0]):
        if key in FILES and FILES[key].get('kind') == 'asset':
            return key, FILES[key]
    p = urlparse(u)
    if p.netloc in ('shorterloop.com', 'www.shorterloop.com'):
        key = p.path + (('?' + p.query) if p.query else '')
        if key in FILES:
            return key, FILES[key]
    if u.startswith('/_next/image'):
        # the nearest width the copy holds
        q = dict(x.split('=', 1) for x in u.split('?', 1)[1].split('&') if '=' in x)
        src = q.get('url')
        w = int(q.get('w', '0') or 0)
        best = None
        for k, v in FILES.items():
            if k.startswith('/_next/image?') and ('url=' + src + '&') in k:
                kw = int(re.search(r'[?&]w=(\d+)', k).group(1))
                if best is None or (kw >= w and (best[0] < w or kw < best[0])) or (best[0] < w and kw > best[0]):
                    best = (kw, k, v)
        if best:
            return best[1], best[2]
    return None


def _resize(src, dest, width):
    """Scale a large original down to the width the page asked for (needs Pillow; optional)."""
    try:
        from PIL import Image
    except ImportError:
        return False
    im = Image.open(src)
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(dest, 'WEBP', quality=86, method=6)
    return True


def copy_asset(url, folder='media'):
    """Copy the file behind url into web2/assets/<folder>/ once; returns its web2 path or None."""
    hit = asset_entry(url)
    resize = None
    if not hit:
        # A CDN image asked for at a size the copy does not hold: the copy keeps the original.
        bare = unescape(url).split('?')[0]
        if bare in FILES and FILES[bare].get('kind') == 'asset':
            m = re.search(r'[?&]w=(\d+)', unescape(url))
            hit = (unescape(url), FILES[bare])
            resize = int(m.group(1)) if m else None
    if not hit:
        report['missing_assets'].add(url)
        return None
    key, v = hit
    if key in _copied:
        return _copied[key]
    src = os.path.join(SITE, v['file'])
    if not os.path.exists(src):
        report['missing_assets'].add(url)
        return None
    ext = EXT.get(v.get('type', ''), '')
    if not ext:
        ext = os.path.splitext(urlparse(key).path)[1].lstrip('.') or 'bin'
    base = os.path.splitext(os.path.basename(urlparse(key).path))[0] or 'file'
    if key.startswith('/_next/image'):
        m = re.search(r'url=([^&]+)', key)
        inner = unquote(m.group(1)) if m else key
        base = os.path.splitext(os.path.basename(urlparse(inner).path))[0]
        w = re.search(r'[?&]w=(\d+)', key)
        base += '-w' + (w.group(1) if w else '')
    base = re.sub(r'[^A-Za-z0-9_-]+', '-', base)[:60].strip('-') or 'file'
    name = '%s-%s.%s' % (base, hashlib.sha1(key.encode()).hexdigest()[:8], ext)
    dest_rel = 'assets/%s/%s' % (folder, name)
    dest = os.path.join(WEB2, dest_rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if resize and _resize(src, dest[:-len(ext)] + 'webp', resize):
        dest_rel = dest_rel[:-len(ext)] + 'webp'
    else:
        shutil.copyfile(src, dest)
    report['copied'] += 1
    _copied[key] = dest_rel
    return dest_rel


# ---- links ------------------------------------------------------------------------------------------

def cf_email(hexstr):
    b = bytes.fromhex(hexstr)
    return ''.join(chr(x ^ b[0]) for x in b[1:])


def rewrite_href(page, href):
    """(new href, is_external) for a link written on `page`."""
    h = unescape(href.strip())
    if not h or h.startswith(('#', 'mailto:', 'tel:', 'javascript:')):
        return href, False
    if h.startswith('/cdn-cgi/l/email-protection'):
        return 'mailto:' + cf_email(h.split('#', 1)[1]), False
    p = urlparse(h)
    internal = (not p.scheme and h.startswith('/')) or p.netloc in ('shorterloop.com', 'www.shorterloop.com')
    if not internal:
        return h, True
    path = unquote(p.path) or '/'
    if len(path) > 1:
        path = path.rstrip('/')
    path = REDIRECTS.get(path, path)
    frag = ('#' + p.fragment) if p.fragment else ''
    if path in PAGE_SET:
        q = ('?' + p.query) if p.query else ''
        return page_href(page, path) + q + frag, False
    # A file the copy holds (llms-full.txt, a PDF…): copied beside the pages.
    hit = asset_entry(path)
    if hit and not path.startswith('/api/'):
        dest = copy_asset(path, 'files')
        if dest:
            return rel_from(page, dest) + frag, False
    report['live_links'].add(path)
    return LIVE + path + (('?' + p.query) if p.query else '') + frag, True


# ---- content ----------------------------------------------------------------------------------------

DROP_ATTRS = {'data-nimg', 'data-precedence', 'data-rh', 'data-sentry-component', 'data-sentry-element',
              'data-sentry-source-file', 'fetchpriority', 'data-w2-synth'}


def fix_srcset(page, v, folder='media'):
    parts = []
    for item in [x.strip() for x in v.split(',') if x.strip()]:
        bits = item.split()
        dest = copy_asset(bits[0], folder)
        if dest:
            parts.append(' '.join([rel_from(page, dest)] + bits[1:]))
    return ', '.join(parts)


def fix_style_urls(page, style):
    def sub(m):
        u = m.group(2)
        if u.startswith('data:') or u.startswith('#'):
            return m.group(0)
        dest = copy_asset(u)
        return 'url(%s)' % (rel_from(page, dest) if dest else u)
    return re.sub(r'url\((["\']?)([^)"\']+)\1\)', sub, style)


def unique_ids(root):
    """States repeat their markup: give each hidden state's ids a suffix so ids stay unique."""
    for st in root.find_all(lambda n: 'data-w2-state' in n.attrs):
        k = st.attrs['data-w2-state']
        if 'hidden' not in st.attrs:
            continue
        ids = {}
        for n in st.elements():
            if 'id' in n.attrs:
                new = '%s--s%s' % (n.attrs['id'], k)
                ids[n.attrs['id']] = new
                n.attrs['id'] = new
        if not ids:
            continue
        for n in st.elements():
            for a in ('aria-controls', 'aria-labelledby', 'aria-describedby', 'for', 'list'):
                if a in n.attrs and n.attrs[a]:
                    n.attrs[a] = ' '.join(ids.get(x, x) for x in n.attrs[a].split())
            if n.tag == 'a' and (n.attrs.get('href') or '').startswith('#') and n.attrs['href'][1:] in ids:
                n.attrs['href'] = '#' + ids[n.attrs['href'][1:]]


def clean(page, root):
    for n in list(root.elements()):
        if n.parent is None:
            continue
        if n.tag == 'script' and n.attrs.get('type') != 'application/ld+json':
            n.remove()
            continue
        if n.tag in ('link', 'meta', 'noscript', 'template'):
            n.remove()
            continue
        for a in list(n.attrs):
            if a in DROP_ATTRS or a.startswith('data-sentry'):
                del n.attrs[a]
        if n.tag == 'img':
            st = n.attrs.get('style', '')
            st = re.sub(r'color:\s*transparent;?', '', st).strip()
            if st:
                n.attrs['style'] = st
            else:
                n.attrs.pop('style', None)
            src = n.attrs.get('src')
            if src and not src.startswith('data:'):
                dest = copy_asset(src)
                n.attrs['src'] = rel_from(page, dest) if dest else src
            if n.attrs.get('srcset'):
                n.attrs['srcset'] = fix_srcset(page, n.attrs['srcset']) or None
                if not n.attrs['srcset']:
                    del n.attrs['srcset']
            n.attrs.setdefault('loading', 'lazy')
            n.attrs.setdefault('decoding', 'async')
            if 'alt' not in n.attrs:
                n.attrs['alt'] = ''
        if n.tag == 'source':
            if n.attrs.get('srcset'):
                n.attrs['srcset'] = fix_srcset(page, n.attrs['srcset'])
            if n.attrs.get('src'):
                dest = copy_asset(n.attrs['src'])
                if dest:
                    n.attrs['src'] = rel_from(page, dest)
        if n.tag in ('video', 'audio') and n.attrs.get('poster'):
            dest = copy_asset(n.attrs['poster'])
            if dest:
                n.attrs['poster'] = rel_from(page, dest)
        if n.tag in ('image', 'use') and (n.attrs.get('href') or n.attrs.get('xlink:href', '')).startswith(('/', 'http')):
            k = 'href' if n.attrs.get('href') else 'xlink:href'
            dest = copy_asset(n.attrs[k])
            if dest:
                n.attrs[k] = rel_from(page, dest)
        if 'style' in n.attrs and 'url(' in (n.attrs['style'] or ''):
            n.attrs['style'] = fix_style_urls(page, n.attrs['style'])
        if n.tag == 'a' and n.attrs.get('href') is not None:
            new, ext = rewrite_href(page, n.attrs['href'])
            n.attrs['href'] = new
            if n.attrs.get('target') == '_blank':
                n.attrs['rel'] = 'noopener noreferrer'
            if ext and not new.startswith(LIVE):
                n.attrs.setdefault('data-w2-ext', '')
        if n.tag == 'span' and n.has_class('__cf_email__') and n.attrs.get('data-cfemail'):
            addr = cf_email(n.attrs['data-cfemail'])
            n.children = []
            n.append(dom.text(addr))
            n.remove_class('__cf_email__')
            del n.attrs['data-cfemail']
    unique_ids(root)


# ---- page assembly ----------------------------------------------------------------------------------

def head_meta(page):
    """Title, description, social cards, canonical and structured data from the copy's page."""
    src = open(os.path.join(SITE, FILES[page]['file']), encoding='utf-8').read()
    head = src[:src.find('</head>')]
    tree = dom.parse(head)
    out = {'title': '', 'tags': [], 'ld': [], 'css': []}
    t = tree.find(tag='title')
    out['title'] = t.text_content() if t else 'Shorter Loop'
    for m in tree.find_all(tag='meta'):
        n = m.attrs.get('name') or m.attrs.get('property') or ''
        if n in ('description', 'keywords', 'robots', 'author') or n.startswith(('og:', 'twitter:', 'article:')):
            out['tags'].append(m)
    for l in tree.find_all(tag='link'):
        if l.attrs.get('rel') == 'canonical':
            out['tags'].append(l)
    body = src[src.find('<body'):]
    for m in re.finditer(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>', src):
        # the organisation's profiles match the footer (shell.SOCIAL): GitHub removed at the user's request
        out['ld'].append(re.sub(r'"sameAs":\[[^\]]*\]',
                                lambda _m: '"sameAs":' + json.dumps([h for _, h, _ in shell.SOCIAL]), m.group(1)))
    # The stylesheets the page loaded, in order.
    for m in re.finditer(r'<link[^>]+href="(/_next/static/css/[^"?]+)[^"]*"[^>]*>', src):
        tag = m.group(0)
        if 'stylesheet' in tag and m.group(1) not in out['css']:
            out['css'].append(m.group(1))
    del body
    return out


def render_page(page, content_html, meta, tools_needed, css_files, data_scripts):
    r = lambda p: rel_from(page, p)  # noqa: E731
    title = meta['title']
    tags = '\n'.join('  ' + t.html() for t in meta['tags'])
    ld = '\n'.join('  <script type="application/ld+json">%s</script>' % x for x in meta['ld'])
    blocks = '\n'.join('  <link rel="stylesheet" href="%s">' % r('assets/css/blocks/' + os.path.basename(f))
                       for f in css_files)
    tool_js = '\n'.join('  <script src="%s" defer></script>' % r('assets/js/tools/%s.js' % t) for t in tools_needed)
    data = '\n'.join(data_scripts)
    return shell.page(page=page, title=title, tags=tags, ld=ld, blocks=blocks, tool_js=tool_js, data=data,
                      content=content_html, r=r, href=lambda p, frag='': page_href(page, p, frag),
                      icons=ICONS, nav=NAV, footer=FOOTER)


EM_DASHES = {}
for _e in json.load(open(os.path.join(WEB2, 'tools', 'w2', 'dashes.json'))):
    EM_DASHES.setdefault(_e['file'], []).append(_e)

DASH_FIXES = (
    ("backlog - task and project", "backlog: task and project"),
    ("backlog - board and item", "backlog: board and item"),
    ("Docs, decks and research files - where most scale-ups keep their docs, decks and research.",
     "Docs, decks and research files, where most scale-ups keep them."),
    ("SaaS metrics - MRR, ARR, churn and customers - with", "SaaS metrics (MRR, ARR, churn and customers) with"),
    ("Stripe revenue - MRR, ARR and subscription counts - as KPIs", "Stripe revenue (MRR, ARR and subscription counts) as KPIs"),
    ("Two-way sync with Shorter Loop - manage", "Two-way sync with Shorter Loop: manage"),
    ("feature factory - good at", "feature factory: good at"),
    ("care about - retention, conversion, revenue - do not", "care about (retention, conversion, revenue) do not"),
    ("Start the trial - connect Claude", "Start the trial, then connect Claude"),
    ("Example - type your numbers above", "Example: type your numbers above"),
    ("No commitment - we", "No commitment: we"),
    (">All Posts<", ">All posts<"),  # sentence case
)


# The home tour shows the real product: FlowDesk, a demo product built in the app from the customer-support pack.
# Each old marketing picture (found by its alt) becomes a light and a dark capture; CSS shows the one for the theme.
HOME_SHOTS = {
    'Product strategy tree': ('strategy-tree', 'Strategy canvas: objectives, opportunities, solutions and experiments with their scores'),
    'List top strategic objectives.': ('objectives', 'Objectives list with team and alignment'),
    'List of strategic opportunities': ('opportunities', 'Opportunities ranked by revenue impact, spread, intensity and value'),
    'List of strategic solutions': ('solutions', 'Solutions with their versions and RICE scores: reach, impact, confidence and effort'),
    'Discovery library list': ('library', 'Library of interviews, support digests and documents, each read and analysed'),
    'Customer persona mapping: gains, pains, and jobs to be done': ('persona', 'Persona map: jobs to be done, needs, pains and gains'),
    'Shorter Loop Discovery Health Dashboard': ('assumption-map', 'Assumption map: importance against strength of evidence'),
    'Plan solution versions in shorter loop': ('version', 'A version with its hypothesis, success criteria and scope'),
    'Release planning screen in Shorter': ('release', 'Release plan: versions in scope, launch tasks and owners'),
    'assess the release outcomes': ('assessment', 'Assessment: what happened, what changed in our understanding, what to do next'),
}


def home_shots(html):
    from PIL import Image
    for old_alt, (name, alt) in HOME_SHOTS.items():
        light = os.path.join(ASSETS, 'images', 'home', name + '.webp')
        if not os.path.exists(light):
            continue
        m = re.search(r'<img class="lb-screenshot__image"[^>]*alt="%s"[^>]*>' % re.escape(old_alt), html)
        if not m:
            continue
        w, h = Image.open(light).size
        img = lambda f, cls: ('<img class="lb-screenshot__image %s" loading="lazy" decoding="async" alt="%s" '
                              'src="assets/images/home/%s" width="%d" height="%d">') % (cls, alt, f, w, h)
        # A picture with no dark capture shows its light one in both themes.
        if os.path.exists(os.path.join(ASSETS, 'images', 'home', name + '-dark.webp')):
            new = img(name + '.webp', 'w2-shot--light')
            new += img(name + '-dark.webp', 'w2-shot--dark')   # only one of the two renders; both describe it
        else:
            new = img(name + '.webp', '').replace('lb-screenshot__image "', 'lb-screenshot__image"')
        html = html[:m.start()] + new + html[m.end():]
    return html

NOT_FOUND_LINKS = (
    ('Product', (('capabilities/index.html', 'How Shorter Loop works', 'Strategy, discovery, roadmap and delivery in one place'),
                 ('sage/index.html', 'Sage', 'The assistant that answers from your evidence'),
                 ('capabilities/integrations/index.html', 'Integrations', 'Bring in your data and evidence'))),
    ('Solutions', (('solutions/product-managers/index.html', 'Product managers', 'Decisions you can defend'),
                   ('solutions/product-leaders/index.html', 'Product leaders', 'A portfolio you can explain'),
                   ('solutions/product-ops/index.html', 'Product ops', 'One way of working, kept honest'))),
    ('Read', (('blog/index.html', 'Blog', 'Writing on product decisions'),
              ('guides/index.html', 'Guides', 'Long-form playbooks'),
              ('resources/index.html', 'Resources', 'Everything we publish, in one place'))),
    ('Company', (('pricing/index.html', 'Pricing', 'Annual and monthly plans, no seat counting'),
                 ('about-us/index.html', 'About us', 'Who builds Shorter Loop and why'),
                 ('contact/index.html', 'Contact', 'Talk to the team'))),
)


def write_not_found():
    """404.html at the site root: what the host serves for a page that does not exist."""
    page = '/'
    groups = ''.join(
        '<div class="pg-more__group"><h2 class="pg-more__h">%s</h2><ul>%s</ul></div>' % (
            title, ''.join('<li><a href="%s"><span class="pg-more__name">%s</span><span class="pg-more__line">%s</span></a></li>'
                           % (href, name, line) for href, name, line in links))
        for title, links in NOT_FOUND_LINKS)
    body = (
        '<section class="section pg-404"><div class="hs__inner">'
        '<p class="pg-404__code">Error 404</p>'
        '<h1>We could not find that page.</h1>'
        '<p class="pg-404__lede">It may have moved when we rebuilt the site, or the link has a typo. '
        'These are the pages most people are looking for.</p>'
        '<div class="pg-404__actions"><a class="btn btn--primary btn--lg" href="index.html">Go to the home page</a>'
        '<a class="btn btn--secondary btn--lg" href="contact/index.html">Tell us what you were looking for</a></div>'
        '<div class="pg-more__grid pg-404__grid">%s</div></div></section>') % groups
    meta = {'title': 'Page not found | Shorter Loop',
            'tags': [n for n in dom.raw('<meta name="robots" content="noindex">') if not n.is_text], 'ld': []}
    html = render_page(page, ('pg pg-404-page', body), meta, [], [], [])
    open(os.path.join(WEB2, '404.html'), 'w', encoding='utf-8').write(html)


# ---- stylesheets -------------------------------------------------------------------------------------

def light_colours():
    """#hex -> var(--token) for the app's light values that a component stylesheet may hard-code."""
    pref = ['--brand', '--brand-text', '--brand-tint', '--brand-border', '--text-strong', '--text', '--text-muted',
            '--page', '--surface', '--sunken', '--hairline', '--border', '--success-text', '--success-tint',
            '--success-border', '--warn-text', '--warn-tint', '--warn-border', '--band-blocked-bg',
            '--band-blocked-fg', '--st-blocked', '--st-done', '--ember-light']
    toks = shell.TOKENS_LIGHT
    out = {}
    for name in pref:
        v = toks.get(name, '').lower()
        if re.fullmatch(r'#[0-9a-f]{6}', v) and v not in out:
            out[v] = 'var(%s)' % name
    out.pop('#ffffff', None)
    return out


def build_css(all_classes, css_used):
    families = {C.family(c) for c in all_classes}
    colours = light_colours()
    os.makedirs(os.path.join(ASSETS, 'css', 'blocks'), exist_ok=True)
    sizes = {}
    for f in sorted(css_used):
        src = open(os.path.join(SITE, f.lstrip('/')), encoding='utf-8').read()
        items = C.parse(src)
        items = C.prune(items, all_classes, families)
        items = C.transform(items, colours)
        items = C.drop_unused_keyframes(items, C.used_keyframes(items))
        text = shell.unzoom(compact(C.write(items)))
        text = re.sub(r'url\((["\']?)(/[^)"\']+)\1\)', lambda m: _css_url(m.group(2)), text)
        head = '/* web2 blocks: %s from the shorterloop.com copy, moved onto the app design system by tools/build.py. Generated: do not edit. */\n' % os.path.basename(f)
        open(os.path.join(ASSETS, 'css', 'blocks', os.path.basename(f)), 'w').write(head + text + '\n')
        sizes[os.path.basename(f)] = len(text)
    return sizes


def compact(text):
    """web1's density: the copy's large fixed paddings and gaps (64px and up) shrink to 60%."""
    def scale(m):
        v = int(m.group(1))
        return '%dpx' % (round(v * 0.6 / 4) * 4) if v >= 64 else m.group(0)
    return re.sub(r'((?:padding|margin)(?:-top|-bottom|-block(?:-start|-end)?)?|gap|row-gap):([^;{}]*)',
                  lambda m: m.group(1) + ':' + re.sub(r'(?<![\w.-])(\d{2,3})px', scale, m.group(2)), text)


def _css_url(u):
    dest = copy_asset(u)
    return 'url(../../%s)' % dest[len('assets/'):] if dest else 'url(%s)' % (LIVE + u)


def build_fonts():
    base = os.path.join(FRONTEND, 'projects', 'covation', 'src', 'assets', 'styles', 'fonts')
    faces = [('Geist', 'geist-sans/Geist-Regular.woff2', 400), ('Geist', 'geist-sans/Geist-Medium.woff2', 500),
             ('Geist', 'geist-sans/Geist-SemiBold.woff2', 600), ('Geist Mono', 'geist-mono/GeistMono-Regular.woff2', 400),
             ('Geist Mono', 'geist-mono/GeistMono-Medium.woff2', 500)]
    out = ['/* Geist and Geist Mono from the Angular app (frontend/projects/covation/src/assets/styles/fonts),\n'
           '   embedded so they load from file:// (browsers block font files read from disk). Generated. */']
    for fam, f, w in faces:
        data = base64.b64encode(open(os.path.join(base, f), 'rb').read()).decode()
        out.append("@font-face{font-family:'%s';src:url(data:font/woff2;base64,%s) format('woff2');font-weight:%d;"
                   "font-style:normal;font-display:block}" % (fam, data, w))
    out.append(FALLBACK_FACES)
    open(os.path.join(ASSETS, 'css', 'fonts.css'), 'w').write('\n'.join(out) + '\n')


# Fallback faces shaped like Geist (no jump when Geist arrives): while the embedded fonts decode, text is laid out
# in Arial or Courier New scaled to Geist's width (size-adjust, from the average advance of a sample line per weight,
# measured with fontTools) and given Geist's ascent, descent and line gap (0.92, 0.22, 0.10 em), so the swap to
# Geist moves nothing. tokens.css puts them after Geist in --font-sans and --font-mono.
def _fb(family, srcs, weight, size):
    k = 100 / size
    return ("@font-face{font-family:'%s';src:%s;font-weight:%d;font-style:normal;size-adjust:%.2f%%;"
            "ascent-override:%.2f%%;descent-override:%.2f%%;line-gap-override:%.2f%%}"
            % (family, ','.join("local('%s')" % n for n in srcs), weight, size, 92 * k, 22 * k, 10 * k))


_ARIAL = ('Arial', 'ArialMT', 'Liberation Sans', 'Arimo')
_ARIAL_BOLD = ('Arial Bold', 'Arial-BoldMT', 'Liberation Sans Bold', 'Arimo Bold')
_COURIER = ('Courier New', 'CourierNewPSMT', 'Liberation Mono', 'Cousine')
FALLBACK_FACES = '\n'.join([
    _fb('Geist Fallback', _ARIAL, 400, 104.59), _fb('Geist Fallback', _ARIAL, 500, 106.81),
    _fb('Geist Fallback', _ARIAL_BOLD, 600, 102.76), _fb('Geist Mono Fallback', _COURIER, 400, 99.98),
    _fb('Geist Mono Fallback', _COURIER, 500, 99.98)])
FONT_STACKS = (("--font-sans:'Geist', sans-serif", "--font-sans:'Geist', 'Geist Fallback', sans-serif"),
               ("--font-mono:'Geist Mono', ui-monospace, monospace",
                "--font-mono:'Geist Mono', 'Geist Mono Fallback', ui-monospace, monospace"))


def font_stacks(path):
    t = open(path).read()
    for o, n in FONT_STACKS:
        t = t.replace(o, n)
    open(path, 'w').write(t)


def copy_visualizations():
    """Embedded visualisations: their fonts come from web2's embedded fonts, not the copy's server."""
    os.makedirs(os.path.join(ASSETS, 'vis'), exist_ok=True)
    for name in shell.VIS_FILES:
        src = open(os.path.join(SITE, 'visualizations', name), encoding='utf-8').read()
        src = re.sub(r'@font-face\s*\{[^}]*\}', '', src)
        src = src.replace('</head>', '<link rel="stylesheet" href="../css/fonts.css">\n</head>', 1)
        # one type family across web2: Geist for the visualisation's headings too
        src = re.sub(r"--display:\s*Georgia[^;]*;", "--display: 'Geist', system-ui, sans-serif;", src)
        src = src.replace('font-weight: 400; font-size: clamp(1.9rem', 'font-weight: 600; font-size: clamp(1.9rem')
        # The page around it passes its theme in the address (#theme=dark), because a page opened
        # from disk cannot reach into its frame. It follows changes while it is open.
        boot = ("<script>(function(){function t(){var m=/theme=(dark|light)/.exec(location.hash);"
                "if(m)document.documentElement.setAttribute('data-theme',m[1]);}t();"
                "addEventListener('hashchange',function(){t();var b=document.getElementById('theme');"
                "if(b)b.textContent=document.documentElement.getAttribute('data-theme')==='dark'?'Light':'Dark';});})();</script>\n")
        src = src.replace('<head>', '<head>\n' + boot, 1)
        # Embedded under a page's own heading (the home page asks with ?embed), it drops its eyebrow and title.
        src = src.replace('</head>', '<script>if(/[?&]embed\\b/.test(location.search))'
                          'document.documentElement.setAttribute(\'data-embed\',\'\');</script>\n'
                          '<style>:root[data-embed] .stage>.eyebrow,:root[data-embed] .stage>h1{display:none}'
                          ':root[data-embed] .stage{padding:24px 24px 20px}:root[data-embed] .flow{margin-top:0}'
                          # one row: the cards, then a footer under a hairline (what is happening, the controls, the promise)
                          '@media (min-width:861px){:root[data-embed] .stage{flex-direction:row;flex-wrap:wrap;'
                          'align-items:center;column-gap:24px;row-gap:16px;padding:28px 28px 20px}'
                          ':root[data-embed] .flow{flex:1 0 100%;padding-bottom:4px;border-bottom:1px solid var(--line)}'
                          ':root[data-embed] .loop{height:46px}'
                          ':root[data-embed] .caption{flex:1 1 320px;min-height:2.9em;max-width:none;text-align:left;'
                          'font-size:14px;line-height:1.45}'
                          ':root[data-embed] .promise{order:3;margin:0;padding:6px 14px;font-size:13px}'
                          ':root[data-embed] .controls{order:2}'
                          ':root[data-embed] .dot{width:20px;height:4px}}</style>\n'
                          '</head>', 1)
        open(os.path.join(ASSETS, 'vis', name), 'w', encoding='utf-8').write(src)


# ---- main -------------------------------------------------------------------------------------------

NAV = None
FOOTER = None


def main():
    global NAV, FOOTER
    for d in ('assets/media', 'assets/files', 'assets/css/blocks'):
        p = os.path.join(WEB2, d)
        if os.path.isdir(p):
            shutil.rmtree(p)
    os.makedirs(os.path.join(ASSETS, 'css'), exist_ok=True)
    os.makedirs(os.path.join(ASSETS, 'js', 'tools'), exist_ok=True)

    shell.PAGE_PATHS.update(PAGES)
    shell.ASSET = copy_asset
    NAV, FOOTER = shell.read_chrome(SITE, HARVEST, ICONS)
    CAREERS.prepare(shell, FOOTER)  # /careers is live but not in the copy: a page path and a footer link
    VIDEOS.prepare(shell, FOOTER)  # /videos: the channel's videos (tools/w2/videos.py)
    shell.write_tokens(FRONTEND, os.path.join(ASSETS, 'css', 'tokens.css'))
    font_stacks(os.path.join(ASSETS, 'css', 'tokens.css'))  # the Geist-shaped fallbacks (FALLBACK_FACES)
    build_fonts()
    for name in ('icon.svg', 'icon-192.png', 'favicon.ico'):
        shutil.copyfile(os.path.join(SITE, name), os.path.join(ASSETS, name))
    os.makedirs(os.path.join(ASSETS, 'media', 'web1'), exist_ok=True)
    for src, name in shell.WEB1_MEDIA.items():
        shutil.copyfile(os.path.join(shell.WEB1, src), os.path.join(ASSETS, 'media', 'web1', name))

    all_classes = set()
    css_used = []
    built = {}
    for page in PAGES:
        hv = json.load(open(os.path.join(HARVEST, slug(page) + '.json')))
        root = dom.parse(hv['html'])
        main_el = root.find(tag='main')
        meta = head_meta(page)
        for f in meta['css']:
            if f not in css_used:
                css_used.append(f)
        # Widgets that compute what they show: their data, their script.
        tools_needed, data_scripts = T.apply(page, main_el, os.path.join(SITE, page.strip('/'), 'index.rsc')
                                             if page != '/' else os.path.join(SITE, 'index.rsc'), ICONS)
        shell.forms(page, main_el, ICONS)
        shell.embeds(page, main_el, ICONS)
        polish.apply(page, main_el, ICONS)
        for fr in main_el.find_all(tag='iframe'):
            if fr.attrs.get('src', '').startswith('__VIS__/'):
                fr.attrs['src'] = rel_from(page, 'assets/vis/' + fr.attrs['src'][8:]) + '#theme=light'
        clean(page, main_el)
        if page == '/':
            # web1's hero replaces the copy's hero. The copy's lede and app preview are not kept: the
            # user removed them for good (tools/parity-exempt.json lists the lines).
            hero = main_el.find(cls='page-hero')
            w1 = dom.raw(shell.web1_hero(lambda p, frag='': page_href(page, p, frag), lambda p: rel_from(page, p)))
            for c in ('eyebrow', 'display-headline', 'page-hero__ctas', 'page-hero__trust'):
                n = hero.find(cls=c)
                if n is not None:
                    n.remove()
            hero.add_class('w2-preview')
            for n in w1:
                if not n.is_text:
                    g2 = n.find(lambda x: x.tag == 'a' and 'g2.com' in x.attrs.get('href', ''))
                    if g2 is not None:
                        g2.attrs['title'] = 'Reviews from product teams on G2.'
            # the copy's hero is dropped: its lede and app preview were removed at the user's request
            hero.replace_with(*list(w1))
            # the customer logos, redrawn as a brand wall with each company's own logo
            logos = main_el.find(cls='trusted-by-section')
            logos.replace_with(*dom.raw(shell.brand_wall(lambda p: rel_from(page, p))))
            # the home page's own sections, redrawn from the copy's words (w2/home.py)
            home.apply(main_el)
        else:
            # every other page, arranged with the home page's patterns (w2/pages.py)
            LEDES.apply(page, main_el)  # short hero ledes first, so heroes built from the lede read the short one (w2/ledes.py)
            pages.apply(page, main_el)
        polish.img_sizes(main_el)
        polish.local_videos(main_el, lambda t, pg=page: rel_from(pg, t))
        for n in main_el.elements():
            all_classes.update(n.classes())
        content = main_el.inner_html()
        cls = ' '.join(main_el.classes())
        built[page] = (content, cls, meta, tools_needed, data_scripts)

    for page, (content, cls, meta, tools_needed, data_scripts) in built.items():
        html = render_page(page, (cls, content), meta, tools_needed, meta['css'], data_scripts)
        html = polish.nofollow(html)  # links to other sites carry rel="nofollow"
        for o, n in (('deprioritised', 'deprioritized'), ('licence', 'license'), ('>2 months free<', '>Two months free<'), ('an engineer , architect', 'an engineer, architect'), ('Structured data name: ', ''), ('Smart backlog &amp; experiment execution', 'Versions, releases and the backlog'), ('Customer feedback &amp; opportunity discovery', 'Research that knows which decisions rest on it'), ('Bryar &amp; Car<', 'Bryar &amp; Carr<'), ('No credit card required"<', 'No credit card required<')):
            html = html.replace(o, n)  # audit spellings, tool data included
        for o, n in DASH_FIXES:  # spaced hyphens used as dashes (audit)
            html = html.replace(o, n)
        for e in EM_DASHES.get(out_file(page), ()):  # em dashes on marketing pages, edited line by line
            if e['old'] in html:
                html = html.replace(e['old'], e['new'], 1)
            else:
                report.setdefault('dash_misses', []).append((out_file(page), e['old'][:60]))
        if page == '/':
            html = home_shots(html)
        # sales-led-teams is the same page as solutions/sales-led: one canonical, one link target
        html = html.replace('href="https://shorterloop.com/sales-led-teams"', 'href="https://shorterloop.com/solutions/sales-led"')
        html = html.replace('../../sales-led-teams/index.html', '../../solutions/sales-led/index.html')
        dest = os.path.join(WEB2, out_file(page))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        open(dest, 'w', encoding='utf-8').write(html)

    write_not_found()
    VIDEOS.write_page(render_page, built.get('/capabilities/strategize'), WEB2, dom, polish)  # /videos (tools/w2/videos.py)
    CAREERS.write(render_page, built.get('/about-us'), WEB2, polish)
    SECURITY.write(WEB2)  # /security: the redesigned body in place of the mirror's (tools/w2/security.py)
    FEEDBACK.write(WEB2)  # /capabilities/feedback: the redesigned body above the walkthrough (tools/w2/feedback.py)
    print('faqs redrawn:', FAQ.write(WEB2))  # every FAQ in one design, after every other module (tools/w2/faq.py)
    print('page titles sized by length:', LEDES.size_h1(WEB2))  # the h1's size step (tools/w2/ledes.py, web2.css section 18)
    print('hero eyebrows and two-part titles:', LEDES.eyebrows(WEB2))  # tools/w2/ledes.py, web2.css section 18
    print('long paragraphs made readable (paragraphs, pages, lists):', READABLE.write(WEB2))  # tools/w2/readable.py, web2.css section 21
    print('closing bands given Experience Shorter Loop:', HOME_DEMO.close_bands(WEB2))  # tools/w2/home_demo.py, assets/css/tools/demo.css
    print('video bands and players:', VIDEOS.write(WEB2))  # players in place, bands, help links (tools/w2/videos.py)
    print('tab sets that play themselves on:', len(AUTOTABS.write(WEB2)), 'pages')  # tools/w2/autotabs.py
    print('split heroes levelled on:', AUTOTABS.write_herofit(WEB2), 'pages')  # assets/js/tools/herofit.js
    print('breadcrumbs added:', CRUMBS.write(WEB2))  # every inner page without one (tools/w2/crumbs.py)
    _reg, _miss = REGISTER.write(WEB2)  # last, once every band is in: On this page on inner pages (tools/w2/register.py)
    print('On this page added:', len(_reg), 'pages | labels missing:', _miss)
    og_done, og_missing = OG.stamp(WEB2)  # social cards from tools/og/shoot.js (tools/w2/og.py)
    print('social cards:', og_done, '| pages without a card (run node tools/og/shoot.js):', og_missing)
    copy_visualizations()
    all_classes.update(T.EXTRA_CLASSES)
    sizes = build_css(all_classes, css_used)
    # Shell images (logo, menu previews) are copied by shell.
    for u in shell.SHELL_ASSETS:
        copy_asset(u)
    # Last: PNG, JPEG and GIF files become lossless WebP and every link follows (tools/w2/webp.py)
    print('images as lossless WebP:', WEBP.write(WEB2))

    print('pages', len(built), '| assets copied', report['copied'], '| css files', len(sizes),
          '| css kB', sum(sizes.values()) // 1024)
    if report['missing_assets']:
        print('missing assets:', len(report['missing_assets']))
        for u in sorted(report['missing_assets'])[:30]:
            print('   ', u[:140])
    if report.get('dash_misses'):
        print('em-dash edits that no longer match:', report['dash_misses'])
    if LEDES.MISSES:
        print('hero lede rules that found nothing (w2/ledes.py):', LEDES.MISSES)
    print('links to the live site:', len(report['live_links']), sorted(report['live_links']))
    json.dump({'missing_assets': sorted(report['missing_assets']), 'live_links': sorted(report['live_links'])},
              open(os.path.join(WEB2, 'tools', 'build-report.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
