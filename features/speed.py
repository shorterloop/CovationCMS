"""Speed of published pages, on top of perf.py's minifying: critical CSS, Google Fonts hosted with the site, lazy embeds
with skeletons, third-party scripts that wait for the visitor, and the page size badge.

Critical CSS: for each page, the rules its first screen needs (the header, the navigation, the first section and the
one after it, and everything before them) are found by matching the page's own stylesheets against those elements,
in pure Python. They go inline in <head>, right before each stylesheet's link, and the stylesheet itself loads without
holding the page back (rel="preload" ... onload, with a <noscript> link). Matching judges the last part of each
selector only and ignores states (:hover, [aria-expanded]), and any class the page's scripts mention counts as
possibly there, so it keeps too much rather than too little. A page whose critical CSS would be over CRITICAL_MAX, or
that cannot be matched, keeps its normal stylesheet links.

perf.build() calls tune() on every page of a build, after perf's own picture work and before minifying. The draft
preview (/admin/preview/) gets everything except critical CSS and font hosting, through transform_html().
Settings live in perf's 'perf/settings' (criticalCss, selfHostFonts, lazyEmbeds, skeletons, delayThirdParty,
pageSizeBadge).
"""
import gzip
import hashlib
import posixpath
import re
import urllib.parse
import urllib.request

from features import _formkit as kit

CTX = None
CRITICAL_MAX = 50 * 1024             # inline critical CSS above this (bytes, minified): keep the blocking links
FIRST_FLIGHT = 14 * 1024             # what a server sends before its first wait for the browser (TCP's first window)
JS_TEXT = ('', 'text/javascript', 'application/javascript', 'module')
SK_CSS = ('<style data-cms-sk>@media (scripting:enabled){[data-sk]{background-color:rgba(127,127,127,.14);'
          'background-color:color-mix(in srgb,currentColor 9%,transparent);animation:cms-sk 1.6s ease-in-out infinite}}'
          '@keyframes cms-sk{50%{opacity:.6}}@media (prefers-reduced-motion:reduce){[data-sk]{animation:none}}'
          '@media (scripting:none){iframe[data-cms-src],video[data-cms-src]{display:none}}</style>')

# Third-party scripts that cost a lot and draw nothing the visitor needs at once: they wait for the first interaction
# (or a few seconds after the page has loaded). Scripts behind the cookie banner are never touched.
LATER_HOSTS = (
    'googletagmanager.com', 'google-analytics.com', 'googleadservices.com', 'googleads.g.doubleclick.net',
    'connect.facebook.net', 'static.hotjar.com', 'script.hotjar.com', 'clarity.ms', 'snap.licdn.com',
    'analytics.tiktok.com', 'static.ads-twitter.com', 'bat.bing.com', 'cdn.segment.com', 'js.hs-scripts.com',
    'js.hs-analytics.net', 'js.usemessages.com', 'cdn.mxpnl.com', 'cdn.amplitude.com', 'widget.intercom.io',
    'js.intercomcdn.com', 'embed.tawk.to', 'client.crisp.chat', 'js.driftt.com', 'code.tidio.co',
    'static.zdassets.com', 'wchat.freshchat.com', 'cdn.livechatinc.com', 'cdn.onesignal.com', 'static.klaviyo.com',
    'cdn.heapanalytics.com', 'cdn.mouseflow.com', 'widget.manychat.com', 'chimpstatic.com')
GOOGLE_FONTS = re.compile(r'^https?://fonts\.googleapis\.com/css2?\?', re.I)
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'

# The one small script every page gets (at the end of <body>): skeletons off when their content loads, embeds and
# videos loaded when they come near the screen (one IntersectionObserver), waiting third-party scripts started on the
# first interaction, and the page size badge loaded when it is on. B is replaced by 1 or 0 (the setting).
LOADER = r'''(function(d,w,me){var q=function(s){return d.querySelectorAll(s)};
var done=function(e){var t=e.target;if(t&&t.nodeType==1&&t.hasAttribute('data-sk')&&!t.hasAttribute('data-cms-src'))t.removeAttribute('data-sk')};
['load','error','loadeddata'].forEach(function(n){d.addEventListener(n,done,true)});
q('img[data-sk]').forEach(function(i){if(i.complete)i.removeAttribute('data-sk')});
var go=function(el){var s=el.getAttribute('data-cms-src');el.removeAttribute('data-cms-src');
if(el.tagName=='VIDEO'){if(s)el.src=s;el.querySelectorAll('source[data-cms-src]').forEach(function(x){x.src=x.getAttribute('data-cms-src');x.removeAttribute('data-cms-src')});el.load();
if(el.hasAttribute('data-cms-autoplay')){el.autoplay=true;var p=el.play();if(p&&p.catch)p.catch(function(){})}}else el.src=s};
var els=q('[data-cms-src]:not(source)');
if(els.length){if('IntersectionObserver' in w){var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){io.unobserve(e.target);go(e.target)}})},{rootMargin:'300px 0px'});els.forEach(function(e){io.observe(e)})}else els.forEach(go)}
var later=q('script[type="text/plain"][data-cms-later]');
if(later.length){var ran=0,EV=['pointerdown','keydown','touchstart','scroll','wheel','mousemove'],run=function(){if(ran)return;ran=1;
EV.forEach(function(n){w.removeEventListener(n,run,{passive:true})});
later.forEach(function(o){var s=d.createElement('script');for(var i=0;i<o.attributes.length;i++){var a=o.attributes[i];if(a.name!='type'&&a.name!='data-cms-later'&&a.name!='data-src')s.setAttribute(a.name,a.value)}
if(o.hasAttribute('data-src')){s.src=o.getAttribute('data-src');s.async=false}else s.text=o.text;o.parentNode.replaceChild(s,o)})};
EV.forEach(function(n){w.addEventListener(n,run,{passive:true,once:true})});
var idle=function(){(w.requestIdleCallback||setTimeout)(run)};if(d.readyState=='complete')setTimeout(idle,5000);else w.addEventListener('load',function(){setTimeout(idle,5000)})}
var k='cms-pagesize',u=location.search,ss=null,on=B;try{ss=w.sessionStorage;if(/[?&]pagesize=(0|off|no)\b/.test(u))ss.setItem(k,'off');else if(/[?&]pagesize\b/.test(u))ss.setItem(k,'on');var v=ss.getItem(k);if(v)on=v=='on'}catch(e){}
if(on&&me){try{performance.setResourceTimingBufferSize(1000)}catch(e){}var add=function(){var s=d.createElement('script');s.src=me.getAttribute('data-src');s.async=true;d.head.appendChild(s)};
var later2=function(){(w.requestIdleCallback||setTimeout)(add)};if(d.readyState=='complete')later2();else w.addEventListener('load',later2)}
})(document,window,document.currentScript)'''


def on_start(ctx):
    global CTX
    CTX = ctx


def conf():
    from features import perf
    return perf.conf()


def _min_loader(badge):
    js = re.sub(r'\n', '', LOADER).replace('on=B;', f'on={1 if badge else 0};')
    return js


def pages(ctx):
    return {'_cms/pagesize.js': kit.min_js(kit.asset('pagesize.js')), '_cms/css.js': CSS_JS}


# Deferred stylesheets switch themselves on with an inline onload. A host that sends a Content-Security-Policy without
# 'unsafe-inline' for scripts blocks that handler, and the page would keep only its first-screen styles. This file
# (same origin, so script-src 'self' allows it) switches them on too; where onload already did, it finds nothing.
CSS_JS = "document.querySelectorAll('link[rel=preload][as=style][data-cms-defer]').forEach(function(l){l.rel='stylesheet'})\n"



def transform_html(text, rel, env, ctx):
    """Only the draft preview: a build gets the same (and critical CSS) from perf.build() through tune()."""
    if env != 'preview' or not kit.is_page(rel, text) or 'data-cms-speed' in text:
        return text
    rep = new_report()
    return tune(text, rel, None, conf(), rep, {}, critical=False)


def address(rel):
    """A page as people know it: / for the home page, about/ for about/index.html (never the file name)."""
    if rel == 'index.html':
        return 'home page'
    if rel.endswith('/index.html'):
        return rel[:-len('index.html')]
    return re.sub(r'\.html?$', '', rel)


def new_report():
    return {'critical': 0, 'criticalBytes': 0, 'criticalKept': 0, 'criticalFallback': [], 'embeds': 0, 'videos': 0, 'later': 0,
            'skeletons': 0, 'fonts': 0, 'fontFiles': 0, 'held': 0}


# ================================================================ the page as elements

def _perf():
    from features import perf
    return perf


VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
CHROME_PARTS = re.compile(r'^(header|nav|footer|mobile-menu|menu|drawer|cookie-notice|icons)$', re.I)
HERO = re.compile(r'(?:^|[-_])(hero|banner|masthead|jumbotron|splash|intro)(?:$|[-_])', re.I)


def elements(text):
    """Every element as (start, end_of_start_tag, end_of_element, name, attrs, parent), in document order."""
    perf = _perf()
    out, stack = [], []
    for start, end, name, closing, attr_text in perf.tags(text):
        if closing:
            for k in range(len(stack) - 1, -1, -1):
                if out[stack[k]][3] == name:
                    for j in stack[k:]:
                        out[j][2] = end
                    del stack[k:]
                    break
            continue
        a = perf.attrs_of(attr_text)
        el = [start, end, end, name, a, stack[-1] if stack else None]
        out.append(el)
        if name not in VOID and not attr_text.rstrip().endswith('/'):
            stack.append(len(out) - 1)
        elif name in ('script', 'style'):        # perf.tags skipped their insides; their end tag still closes them
            stack.append(len(out) - 1)
    for j in stack:
        out[j][2] = len(text)
    return out


def _classes(a):
    return (a.get('class') or '').split()


def _heroish(a):
    """The element is marked as a hero by its id or a class (hero, page-hero, hero-section; not hero__title)."""
    return bool(HERO.search(a.get('id') or '')) or any(HERO.search(c) and '__' not in c for c in _classes(a)) \
        or (a.get('data-part') or '').lower() == 'hero'


def _is_chrome(el):
    a = el[4]
    return el[3] in ('header', 'nav', 'footer', 'aside') or bool(CHROME_PARTS.match(a.get('data-part') or ''))


def fold(text, els=None):
    """(hero_end, css_end): where the first section (the hero) ends, and where the block after it ends. Everything
    before css_end is what the first screen can show, on a phone or a wide screen."""
    els = els if els is not None else elements(text)
    if not els:
        return len(text), len(text)
    body = next((i for i, e in enumerate(els) if e[3] == 'body'), None)
    main = next((i for i, e in enumerate(els) if e[3] == 'main' or (e[4].get('role') == 'main')), None)
    first = (main + 1) if main is not None else (body + 1 if body is not None else 0)
    inside_chrome = set()
    for i, e in enumerate(els):
        if e[5] is not None and (e[5] in inside_chrome or _is_chrome(els[e[5]])):
            inside_chrome.add(i)
    skip = {'script', 'style', 'link', 'meta', 'template', 'noscript', 'svg', 'symbol', 'a'}
    hero = None
    for i in range(first, len(els)):
        e = els[i]
        if i in inside_chrome or _is_chrome(e) or e[3] in skip:
            continue
        a = e[4]
        if e[3] in ('section', 'article') or _heroish(a):
            hero = i
            break
    if hero is None:                                   # no section: the first block of the page
        for i in range(first, len(els)):
            e = els[i]
            if i not in inside_chrome and not _is_chrome(e) and e[3] not in skip and e[3] not in ('main', 'body', 'html', 'head'):
                hero = i
                break
    if hero is None:
        return len(text), len(text)
    h = els[hero]
    for j in range(hero + 1, len(els)) if not _heroish(h[4]) else ():   # a hero inside the first section (a page wrapper)
        e = els[j]
        if e[0] >= h[2]:
            break
        if _heroish(e[4]) and e[2] - e[0] > 200:
            h = e
            break
    hero_end = h[2]
    css_end = hero_end
    for e in els:                                       # the block after the hero (seen next to it on a wide screen)
        if e[0] >= hero_end and e[3] not in skip and e[3] not in VOID:
            css_end = max(hero_end, e[2])
            break
    return hero_end, css_end


# ================================================================ CSS as rules

class Bad(Exception):
    pass


def _skip_ws(css, i):
    n = len(css)
    while i < n:
        if css[i].isspace():
            i += 1
        elif css.startswith('/*', i):
            j = css.find('*/', i + 2)
            if j < 0:
                return n
            i = j + 2
        else:
            break
    return i


def _until(css, i, stops):
    """Index of the first character of stops at this level (outside strings, comments, () and []), or len(css)."""
    n, depth = len(css), 0
    while i < n:
        ch = css[i]
        if ch == '\\':                                   # an escaped character (.content-\[\'x\'\])
            i += 2
            continue
        if ch in '"\'':
            j = i + 1
            while j < n and css[j] != ch:
                j += 2 if css[j] == '\\' else 1
            i = j + 1
            continue
        if css.startswith('/*', i):
            j = css.find('*/', i + 2)
            i = n if j < 0 else j + 2
            continue
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth = max(0, depth - 1)
        elif depth == 0 and ch in stops:
            return i
        i += 1
    return n


def _close(css, i):
    """Index of the } matching the { at i."""
    n, depth = len(css), 0
    while i < n:
        ch = css[i]
        if ch == '\\':                                   # an escaped character (.content-\[\'x\'\])
            i += 2
            continue
        if ch in '"\'':
            j = i + 1
            while j < n and css[j] != ch:
                j += 2 if css[j] == '\\' else 1
            i = j + 1
            continue
        if css.startswith('/*', i):
            j = css.find('*/', i + 2)
            i = n if j < 0 else j + 2
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise Bad('unclosed block')


def parse_css(css):
    """[('rule', selector, body) | ('at', name, prelude, body or None)] at the top level of css."""
    out, i, n = [], 0, len(css)
    while True:
        i = _skip_ws(css, i)
        if i >= n:
            return out
        if css[i] == '}' or css[i] == ';':
            i += 1
            continue
        if css.startswith('<!--', i) or css.startswith('-->', i):
            i += 4 if css[i] == '<' else 3
            continue
        if css[i] == '@':
            m = re.match(r'@(-?[\w-]+)', css[i:i + 80])
            if not m:
                raise Bad('bad at-rule')
            j = _until(css, i, '{;}')
            prelude = css[i + m.end():j].strip()
            if j >= n or css[j] in ';}':
                out.append(('at', m.group(1).lower(), prelude, None))
                i = j + 1
                continue
            k = _close(css, j)
            out.append(('at', m.group(1).lower(), prelude, css[j + 1:k]))
            i = k + 1
            continue
        j = _until(css, i, '{;}')
        if j >= n:
            return out
        if css[j] != '{':
            i = j + 1
            continue
        k = _close(css, j)
        out.append(('rule', css[i:j].strip(), css[j + 1:k]))
        i = k + 1


def split_top(s, sep=','):
    out, i, start = [], 0, 0
    while True:
        j = _until(s, i, sep)
        out.append(s[start:j])
        if j >= len(s):
            return out
        i = start = j + 1


def _strip_parens(s):
    """s without pseudo-classes and pseudo-elements (and their arguments) and without [attribute] parts."""
    out, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        if ch == '\\' and i + 1 < n:
            out.append(s[i:i + 2])
            i += 2
            continue
        if ch == '[':
            depth = 0
            while i < n:
                if s[i] == '[':
                    depth += 1
                elif s[i] == ']':
                    depth -= 1
                    if depth == 0:
                        break
                elif s[i] in '"\'':
                    q = s[i]
                    i += 1
                    while i < n and s[i] != q:
                        i += 2 if s[i] == '\\' else 1
                i += 1
            i += 1
            continue
        if ch == ':':
            i += 1
            if i < n and s[i] == ':':
                i += 1
            while i < n and (s[i].isalnum() or s[i] in '-_'):
                i += 1
            if i < n and s[i] == '(':
                depth = 0
                while i < n:
                    if s[i] == '(':
                        depth += 1
                    elif s[i] == ')':
                        depth -= 1
                        if depth == 0:
                            break
                    i += 1
                i += 1
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


ESC = re.compile(r'\\([0-9a-fA-F]{1,6}\s?|.)', re.S)


def _unescape(s):
    def one(m):
        g = m.group(1)
        if re.fullmatch(r'[0-9a-fA-F]{1,6}\s?', g):
            try:
                return chr(int(g.strip(), 16))
            except (ValueError, OverflowError):
                return ''
        return g
    return ESC.sub(one, s)


IDENT = r'(?:\\[0-9a-fA-F]{1,6}\s?|\\.|[\w-]|[^\x00-\x7f])+'
_compound_cache = {}


def rightmost(sel):
    """(tag, ids, classes) of the last compound selector of one complex selector, states and attributes left out.
    None when the selector only applies while someone hovers or presses something."""
    got = _compound_cache.get(sel)
    if got is not None:
        return got or None
    s = sel.strip()
    if (':hover' in s or ':active' in s) and ':not(' not in s and ':has(' not in s:
        _compound_cache[sel] = ()
        return None
    s = _strip_parens(s)
    if not s.strip() or re.search(r'[\s>+~]$', s):          # the last part was only a state (.a :is(.b, .c)): anything
        _compound_cache[sel] = (None, (), ())
        return _compound_cache[sel]
    s = re.split(r'(?:\s*[>+~]\s*|\s+)(?=[^>+~\s])', s.strip())[-1] if s.strip() else ''
    s = s.strip().lstrip('>+~ ')
    tag = None
    m = re.match(r'(?:[\w-]*\|)?(' + IDENT + r'|\*)', s)
    if m and not s.startswith(('.', '#')):
        tag = None if m.group(1) == '*' else _unescape(m.group(1)).lower()
    ids = tuple(_unescape(x) for x in re.findall(r'#(' + IDENT + ')', s))
    classes = tuple(_unescape(x) for x in re.findall(r'\.(' + IDENT + ')', s))
    got = (tag, ids, classes)
    _compound_cache[sel] = got
    return got


# ================================================================ which rules the first screen needs

class Page:
    """The elements of a page's first screen, and the classes its scripts may add."""

    def __init__(self, els, css_end, js_tokens, js_prefixes, extra=()):
        self.items, self.spans = [], []
        self.by_class, self.by_id, self.by_tag = {}, {}, {}
        for e in els:
            if e[0] >= css_end and e[3] not in ('html', 'body') and not any(s <= e[0] < t for s, t in extra):
                continue
            if e[3] in ('head', 'meta', 'link', 'title', 'base', 'script', 'style', 'noscript'):
                continue
            a = e[4]
            item = (e[3], a.get('id') or '', set(_classes(a)))
            k = len(self.items)
            self.items.append(item)
            self.spans.append((e[0], e[2]))
            self.by_tag.setdefault(e[3], []).append(k)
            if item[1]:
                self.by_id.setdefault(item[1], []).append(k)
            for c in item[2]:
                self.by_class.setdefault(c, []).append(k)
        self.js, self.prefixes = js_tokens, js_prefixes
        self._cache = {}

    def js_class(self, c):
        return c in self.js or any(c.startswith(p) for p in self.prefixes)

    def matches(self, sel):
        if sel in self._cache:
            return self._cache[sel]
        ok = False
        for one in split_top(sel):
            if not one.strip():
                continue
            rm = rightmost(one)
            if rm is None:
                continue
            if self._compound(*rm):
                ok = True
                break
        self._cache[sel] = ok
        return ok

    def spans_of(self, sel):
        """(start, end) of every element the selector's last part matches."""
        out = []
        for one in split_top(sel):
            rm = rightmost(one) if one.strip() else None
            if rm:
                out += [self.spans[k] for k in self._compound(*rm, every=True)]
        return out

    def _compound(self, tag, ids, classes, every=False):
        hard = [c for c in classes if not self.js_class(c)]
        if ids:
            cand = self.by_id.get(ids[0], [])
        elif hard:
            cand = self.by_class.get(hard[0], [])
        elif tag:
            cand = self.by_tag.get(tag, [])
        else:
            return range(len(self.items)) if every else True
        found = []
        for k in cand:
            t, i, cl = self.items[k]
            if tag and t != tag:
                continue
            if any(x != i for x in ids):
                continue
            if all(c in cl for c in hard):
                if not every:
                    return True
                found.append(k)
        return found if every else False


def fixed_selectors(css, out):
    """Selectors of the rules that pin an element to the screen (position: fixed), at any depth."""
    for node in parse_css(css):
        if node[0] == 'rule':
            if re.search(r'(^|[;{\s])position\s*:\s*fixed', node[2], re.I):
                out.append(node[1])
        elif node[3] and node[1] in BLOCK_AT:
            fixed_selectors(node[3], out)
    return out


BLOCK_AT = {'media', 'supports', 'container', 'layer', 'scope', 'document', '-moz-document', 'starting-style'}
KEEP_AT = {'font-face', 'property', 'counter-style', 'font-feature-values', 'font-palette-values', 'namespace'}
STATEMENT_AT = {'layer', 'namespace'}


def _has_custom_props(body):
    return re.search(r'(^|[;{\s])--[\w-]+\s*:', body) is not None


def _global_selector(sel):
    """Every part targets tags, attributes or :root, not classes or ids ([data-theme=dark], :root, html)."""
    for one in split_top(sel):
        rm = rightmost(one)
        if rm is None or rm[1] or rm[2]:
            return False
    return True


def pick(nodes, page, out, imports, ctx):
    """Append to out the CSS text of the nodes the first screen needs. imports collects @import lines to keep."""
    for node in nodes:
        if node[0] == 'rule':
            _, sel, body = node
            if '{' in body:                                       # nested CSS: keep it whole when any part matches
                inner = [x for x in parse_css(body) if x[0] == 'rule']
                if page.matches(sel) or any(page.matches(re.sub(r'&', '', x[1]) or '*') for x in inner):
                    out.append(f'{sel}{{{body}}}')
                continue
            if page.matches(sel) or (_has_custom_props(body) and _global_selector(sel)):
                out.append(f'{sel}{{{body}}}')
            continue
        _, name, prelude, body = node
        bare = name.split('-', 2)[-1] if name.startswith('-') else name
        if name == 'charset' or name == 'page':
            continue
        if name == 'import':
            got = ctx['import'](prelude)
            if got is None:
                imports.append(f'@import {prelude};')
            else:
                out.append(got)
            continue
        if body is None:
            if name in STATEMENT_AT:
                out.append(f'@{name} {prelude};')
            continue
        if bare == 'keyframes':
            ctx['keyframes'].append((len(out), prelude, f'@{name} {prelude}{{{body}}}'))
            out.append(None)                                   # decided once every rule is in
            continue
        if name in KEEP_AT:
            out.append(f'@{name} {prelude}{{{body}}}' if prelude else f'@{name}{{{body}}}')
            continue
        if name in BLOCK_AT:
            if name == 'media' and re.fullmatch(r'\s*(only\s+)?print\s*', prelude, re.I):
                continue
            inner = []
            pick(parse_css(body), page, inner, imports, ctx)
            inner = [x for x in inner if x is not None]
            if inner:
                out.append(f'@{name} {prelude}{{{"".join(inner)}}}' if prelude else f'@{name}{{{"".join(inner)}}}')
            elif name == 'layer' and prelude:                  # keep the order the layers were named in
                out.append(f'@layer {prelude};')
            continue
        out.append(f'@{name} {prelude}{{{body}}}')              # an at-rule this does not know: keep it


def critical_of(css, page, rewrite, importer):
    """The CSS the first screen needs from one stylesheet (already rewritten for where it will sit)."""
    ctx = {'keyframes': [], 'import': importer}
    out, imports = [], []
    pick(parse_css(css), page, out, imports, ctx)
    used = ' '.join(x for x in out if x)
    for pos, name, text in ctx['keyframes']:
        if re.search(r'(?<![\w-])' + re.escape(name.strip().strip('"\'')) + r'(?![\w-])', used):
            out[pos] = text
    return ''.join(imports) + rewrite(''.join(x for x in out if x))


# ================================================================ addresses inside CSS

URL = re.compile(r'url\(\s*(["\']?)([^"\')]*)\1\s*\)', re.I)


def site_path(base_rel, ref):
    """The site path (no leading /) ref points at from the file base_rel, or None for other sites and data."""
    ref = ref.strip()
    if not ref or ref.startswith(('data:', '#', '//')) or re.match(r'^[a-z][a-z0-9+.-]*:', ref, re.I):
        return None
    path, tail = re.match(r'^([^?#]*)(.*)$', ref, re.S).groups()
    if path.startswith('/'):
        p = posixpath.normpath(path.lstrip('/')) if path.strip('/') else ''
    else:
        p = posixpath.normpath(posixpath.join(posixpath.dirname(base_rel), path))
    if p.startswith('..'):
        return None
    return (p if p != '.' else '') + tail


def page_ref(page_rel, target):
    """target (a site path) as an address written in page_rel: relative, so it works in a sub-folder (the QA copy at
    /env/qa/), except on the not-found page, which is shown at any address."""
    if posixpath.basename(page_rel) == '404.html' or page_rel.startswith('404/'):
        return '/' + target
    base = posixpath.dirname(page_rel)
    path, tail = re.match(r'^([^?#]*)(.*)$', target, re.S).groups()
    rel = posixpath.relpath(path or '.', base or '.')
    if path.endswith('/') and not rel.endswith('/'):
        rel += '/'
    return rel + tail


def rewriter(sheet_rel, page_rel):
    def fix(css):
        def one(m):
            q, ref = m.group(1), m.group(2)
            t = site_path(sheet_rel, ref)
            if t is None:
                return m.group(0)
            return f'url({q}{page_ref(page_rel, t)}{q})'
        return URL.sub(one, css)
    return fix


# ================================================================ Google Fonts, hosted with the site

def _font_cache():
    d = CTX.DATA / 'cache' / 'fonts'
    d.mkdir(parents=True, exist_ok=True)
    return d


def _fetch(url, timeout=8):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/css,*/*;q=0.1'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def google_fonts(url, folder, rep, memo):
    """The @font-face rules of a Google Fonts stylesheet with the font files copied into folder/_cms/fonts/ and
    pointed at /_cms/fonts/..., or None when they can't be fetched (the page then keeps the link)."""
    if url in memo:
        return memo[url]
    memo[url] = None
    cache = _font_cache()
    key = hashlib.sha1(url.encode()).hexdigest()[:16]
    cf = cache / f'{key}.css'
    try:
        css = cf.read_text(encoding='utf-8') if cf.is_file() else _fetch(url).decode('utf-8')
        if '@font-face' not in css:
            return None
        if not cf.is_file():
            cf.write_text(css, encoding='utf-8')
        dest = folder / '_cms' / 'fonts'
        dest.mkdir(parents=True, exist_ok=True)
        files = {}

        def local(m):
            src = m.group(2)
            if not src.startswith('https://fonts.gstatic.com/'):
                raise Bad('font file elsewhere')
            if src not in files:
                ext = posixpath.splitext(urllib.parse.urlparse(src).path)[1] or '.woff2'
                name = hashlib.sha1(src.encode()).hexdigest()[:16] + ext
                cached = cache / name
                if not cached.is_file():
                    data = _fetch(src, timeout=15)
                    if len(data) < 100:
                        raise Bad('empty font')
                    cached.write_bytes(data)
                (dest / name).write_bytes(cached.read_bytes())
                files[src] = name
                rep['fontFiles'] += 1
            return f'url(/_cms/fonts/{files[src]})'
        out = URL.sub(local, css)
        out = re.sub(r'/\*.*?\*/', '', out, flags=re.S)
        memo[url] = out
        rep['fonts'] += 1
        return out
    except Exception as e:                     # offline, blocked, odd answer: keep Google's link
        rep['criticalFallback'].append(f'Google Fonts not copied: {type(e).__name__}')
        return None


def host_fonts_in_css(folder, c, rep, memo):
    """@import of Google Fonts inside the site's stylesheets: the font faces go in the file instead."""
    for f in CTX.walk(folder, {'.css'}):
        text = CTX.read(f)
        if 'fonts.googleapis.com' not in text:
            continue
        rel = CTX.rel_of(f, folder)
        faces, changed = [], False

        def one(m):
            nonlocal changed
            url = m.group(2) or m.group(3)
            got = google_fonts(url.replace('&amp;', '&'), folder, rep, memo)
            if got is None:
                return m.group(0)
            changed = True
            faces.append(_rel_urls(got, rel))
            return ''
        text2 = re.sub(r'@import\s+(?:url\(\s*(["\']?)(https?://fonts\.googleapis\.com/[^"\')]+)\1\s*\)|["\'](https?://fonts\.googleapis\.com/[^"\']+)["\'])[^;]*;',
                       one, text, flags=re.I)
        if changed:
            last = 0
            for m in re.finditer(r'@import[^;]*;|@charset[^;]*;', text2):
                last = m.end()
            text2 = text2[:last] + ''.join(faces) + text2[last:]
            f.write_text(text2, encoding='utf-8')


def _rel_urls(css, file_rel):
    """/_cms/fonts/x addresses as seen from file_rel (a stylesheet: relative, so a sub-folder copy works)."""
    base = posixpath.dirname(file_rel)
    return re.sub(r'url\(/(_cms/fonts/[^)]+)\)', lambda m: f'url({posixpath.relpath(m.group(1), base or ".")})', css)


# ================================================================ the page

def _js_tokens(text, els, rel, folder, cache):
    """Words in the page's scripts' strings (and framework attributes): classes the scripts may add."""
    srcs = []
    for m in re.finditer(r'<script\b([^>]*)>(.*?)</script\s*>', text, re.S | re.I):
        a = _perf().attrs_of(m.group(1))
        if (a.get('type') or '').lower() not in JS_TEXT:
            continue
        if a.get('src'):
            f = _perf().local_file(folder, rel, a['src']) if folder else None
            if f:
                if f not in cache:
                    cache[f] = CTX.read(f)
                srcs.append(cache[f])
        else:
            srcs.append(m.group(2))
    tokens, prefixes = set(), set()
    for s in srcs:
        key = ('js', hash(s))
        if key not in cache:
            tk, px = set(), set()
            for lit in re.findall(r"'((?:\\.|[^'\\\n])*)'|\"((?:\\.|[^\"\\\n])*)\"|`((?:\\.|[^`\\])*)`", s):
                lit = ''.join(lit)
                for w in re.findall(r'[A-Za-z_-][\w-]*', lit):
                    tk.add(w)
                if re.search(r'[A-Za-z][\w]*[-_]$', lit) and ' ' not in lit:
                    px.add(re.search(r'([A-Za-z_-][\w-]*[-_])$', lit).group(1))
            cache[key] = (tk, px)
        tokens |= cache[key][0]
        prefixes |= cache[key][1]
    for e in els:
        for k, v in e[4].items():
            if v and (k.startswith((':', 'x-', 'v-', '@', 'data-')) or k in ('ng-class', 'class:list')):
                tokens.update(re.findall(r'[A-Za-z_-][\w-]*', v))
    prefixes = {p for p in prefixes if len(p) >= 3}
    return tokens, prefixes


def _sheet_text(folder, sheet_rel, cache):
    f = folder / sheet_rel
    if f not in cache:
        cache[f] = CTX.read(f)
    return cache[f]


def critical_css(text, rel, folder, els, css_end, c, rep, cache, fonts_memo):
    """(new page text, bytes inlined) with critical CSS, or (text, 0) when it is better left alone."""
    perf = _perf()
    head_end = text.lower().find('</head')
    if head_end < 0:
        return text, 0
    links = []
    nos = 0
    for start, end, name, closing, attr_text in perf.tags(text[:head_end]):
        if name == 'noscript':
            nos += -1 if closing else 1
            continue
        if closing or name != 'link' or nos:
            continue
        a = perf.attrs_of(attr_text)
        rels = (a.get('rel') or '').lower().split()
        if 'stylesheet' not in rels or 'alternate' in rels or a.get('onload') or a.get('disabled') is not None:
            continue
        media = (a.get('media') or '').strip().lower()
        if media in ('print', 'only print', 'speech'):
            continue
        f = perf.local_file(folder, rel, a.get('href'))
        if not f or f.suffix.lower() != '.css':
            if (a.get('href') or '') and not GOOGLE_FONTS.match(a.get('href') or ''):
                return text, 0                  # another site's stylesheet: its rules can't be matched here
            continue
        links.append((start, end, a, CTX.rel_of(f, folder)))
    if not links:
        return text, 0
    tokens, prefixes = _js_tokens(text, els, rel, folder, cache)
    # elements pinned to the screen (a cookie notice, a chat button) show on the first screen wherever they are
    pinned = []
    try:
        for _, _, _, sheet_rel in links:
            fixed_selectors(_sheet_text(folder, sheet_rel, cache), pinned)
        for m in re.finditer(r'<style\b[^>]*>(.*?)</style\s*>', text, re.S | re.I):
            fixed_selectors(m.group(1), pinned)
    except (Bad, RecursionError) as e:
        rep['criticalFallback'].append(f'{address(rel)}: {e}')
        return text, 0
    extra = []
    if pinned:
        whole = Page(els, len(text), tokens, prefixes)
        for sel in pinned:
            extra += [sp for sp in whole.spans_of(sel) if sp[0] >= css_end]
    page = Page(els, css_end, tokens, prefixes, extra)
    pieces, total = [], 0
    for start, end, a, sheet_rel in links:
        seen = {sheet_rel}

        def importer(prelude, base=sheet_rel, depth=[0]):
            m = re.match(r'''\s*(?:url\(\s*(["']?)([^"')]+)\1\s*\)|(["'])([^"']+)\3)\s*(.*)$''', prelude, re.S)
            if not m:
                return None
            ref, cond = (m.group(2) or m.group(4)), m.group(5).strip()
            if GOOGLE_FONTS.match(ref):
                return None
            target = site_path(base, ref)
            if target is None or target in seen or not (folder / target).is_file() or depth[0] > 4:
                return None
            seen.add(target)
            depth[0] += 1
            try:
                inner = critical_of(_sheet_text(folder, target, cache), page, rewriter(target, rel),
                                    lambda p, b=target: importer(p, b))
            finally:
                depth[0] -= 1
            lay = re.search(r'layer(?:\(([^)]*)\))?', cond)
            sup = re.search(r'supports\(((?:[^()]|\([^()]*\))*)\)', cond)
            media = re.sub(r'layer(\([^)]*\))?|supports\((?:[^()]|\([^()]*\))*\)', '', cond).strip()
            if media:
                inner = f'@media {media}{{{inner}}}'
            if sup:
                inner = f'@supports ({sup.group(1)}){{{inner}}}'
            if lay:
                inner = f'@layer {lay.group(1) or ""}{{{inner}}}'.replace('@layer {', '@layer{')
            return inner
        try:
            crit = critical_of(_sheet_text(folder, sheet_rel, cache), page, rewriter(sheet_rel, rel), importer)
            crit = perf.minify_css(crit, c['fontDisplay']) if crit.strip() else ''
        except (Bad, perf.Unsafe, RecursionError) as e:
            rep['criticalFallback'].append(f'{address(rel)}: {sheet_rel} ({e})')
            return text, 0
        media = a.get('media')
        if crit and media and media.strip().lower() not in ('all', 'screen'):
            crit = f'@media {media}{{{crit}}}'
        total += len(crit.encode())
        pieces.append((start, end, a, crit))
    if total > CRITICAL_MAX:
        rep['criticalFallback'].append(f'{address(rel)}: {total // 1024} KB of first-screen styles, over {CRITICAL_MAX // 1024} KB')
        return text, 0
    q = _esc
    old_text = text
    for start, end, a, crit in sorted(pieces, key=lambda p: p[0], reverse=True):
        href = q(a.get('href'))
        media = f' media="{q(a["media"])}"' if a.get('media') else ''
        extra = ''.join(f' {k}="{q(v)}"' for k, v in a.items() if k in ('crossorigin', 'integrity', 'referrerpolicy', 'nonce') and v is not None)
        new = (f'<style data-cms-critical>{crit}</style>' if crit else '') + \
              f'<link rel="preload" as="style" href="{href}"{media}{extra} data-cms-defer onload="this.onload=null;this.rel=\'stylesheet\'">' + \
              f'<noscript><link rel="stylesheet" href="{href}"{media}{extra}></noscript>'
        text = text[:start] + new + text[end:]
    # Worth it only when it saves more than it adds: the page then fits the first flight from the server, or the
    # stylesheets it stops waiting for are at least twice the CSS it carries. Otherwise (a small stylesheet that the
    # first screen needs most of) the links stay as they were.
    gz = lambda t: len(gzip.compress(t.encode('utf-8'), 6))
    sheets_gz = sum(gz(_sheet_text(folder, sheet_rel, cache)) for _, _, _, sheet_rel in links)
    crit_gz = gz(''.join(p[3] for p in pieces))
    if gz(text) > FIRST_FLIGHT and crit_gz * 2 > sheets_gz:
        rep['criticalKept'] = rep.get('criticalKept', 0) + 1
        return old_text, 0
    if pieces and '/_cms/css.js' not in text:
        text = re.sub(r'</head\s*>', '<script src="/_cms/css.js" async></script></head>', text, count=1, flags=re.I)
    return text, total


def _host_of(src):
    try:
        return (urllib.parse.urlparse(src if not src.startswith('//') else 'https:' + src).hostname or '').lower()
    except ValueError:
        return ''


def _later_host(host):
    return any(host == h or host.endswith('.' + h) for h in LATER_HOSTS)


def _esc(v):
    """An attribute value as read from the page (entities kept as written) back inside double quotes."""
    return (v or '').replace('"', '&quot;')


def _attrs_html(a, drop=()):
    return ''.join(f' {k}' if v is None else f' {k}="{_esc(v)}"' for k, v in a.items() if k not in drop)


def lazy_parts(text, els, hero_end, c, rep):
    """Embeds and videos below the first section wait for the screen; heavy third-party scripts wait for the visitor."""
    edits = []
    for i, e in enumerate(els):
        start, tag_end, end, name, a = e[0], e[1], e[2], e[3], e[4]
        if name == 'iframe' and c['lazyEmbeds'] and start >= hero_end:
            src = a.get('src') or ''
            if not src or src.startswith(('about:', 'javascript:', 'data:')) or 'srcdoc' in a or (a.get('loading') or '') == 'eager' \
                    or 'data-cms-src' in a:
                continue
            na = {k: v for k, v in a.items() if k != 'src'}
            na['data-cms-src'] = src
            if c['skeletons']:
                na['data-sk'] = None
            orig = text[start:end]
            edits.append((start, end, f'<iframe{_attrs_html(na)}></iframe><noscript>{orig}</noscript>'))
            rep['embeds'] += 1
        elif name == 'video' and c['lazyEmbeds'] and start >= hero_end:
            sized = (a.get('width') and a.get('height')) or a.get('poster')
            if not sized or 'data-cms-src' in a:
                continue
            if 'autoplay' in a:
                inner = text[tag_end:end]
                if not a.get('src') and not re.search(r'<source\b[^>]*\ssrc=', inner, re.I):
                    continue
                na = {k: v for k, v in a.items() if k not in ('src', 'autoplay', 'preload')}
                if a.get('src'):
                    na['data-cms-src'] = a['src']
                else:
                    na['data-cms-src'] = ''
                na['data-cms-autoplay'] = None
                na['preload'] = 'none'
                if c['skeletons'] and not a.get('poster'):
                    na['data-sk'] = None
                inner2 = re.sub(r'(<source\b[^>]*?\s)src(\s*=)', r'\1data-cms-src\2', inner, flags=re.I)
                edits.append((start, end, f'<video{_attrs_html(na)}>{inner2}<noscript>{text[start:end]}</noscript>'))
                rep['videos'] += 1
            elif (a.get('preload') or '').lower() not in ('none',):
                na = dict(a)
                na['preload'] = 'none'
                edits.append((start, tag_end, f'<video{_attrs_html(na)}>'))
                rep['videos'] += 1
    if c['delayThirdParty']:
        for m in re.finditer(r'<script\b([^>]*)>(.*?)</script\s*>', text, re.S | re.I):
            a = _perf().attrs_of(m.group(1))
            typ = (a.get('type') or '').lower()
            if typ not in ('', 'text/javascript', 'application/javascript') or 'data-cms-consent-default' in a or 'data-cms-keep' in a:
                continue
            src, body = a.get('src') or '', m.group(2)
            if src:
                if not _later_host(_host_of(src)):
                    continue
                na = {k: v for k, v in a.items() if k not in ('src', 'type', 'async', 'defer')}
                new = f'<script type="text/plain" data-cms-later data-src="{_esc(src)}"{_attrs_html(na)}></script>'
            else:
                hosts = re.findall(r'(?:https?:)?//([a-z0-9.-]+\.[a-z]{2,})', body, re.I)
                if not hosts or not any(_later_host(h.lower()) for h in hosts) or not re.search(r'createElement|\.src\s*=|insertBefore|appendChild', body):
                    continue
                na = {k: v for k, v in a.items() if k != 'type'}
                new = f'<script type="text/plain" data-cms-later{_attrs_html(na)}>{body}</script>'
            edits.append((m.start(), m.end(), new))
            rep['later'] += 1
    for start, end, new in sorted(edits, key=lambda x: x[0], reverse=True):
        text = text[:start] + new + text[end:]
    return text


INLINE_MAX = 8 * 1024                # a blocking script at the end of <body> this small goes into the page itself
LIBRARY_HOSTS = {'code.jquery.com', 'cdn.jsdelivr.net', 'cdnjs.cloudflare.com', 'unpkg.com', 'ajax.googleapis.com',
                 'stackpath.bootstrapcdn.com', 'maxcdn.bootstrapcdn.com'}       # where themes load jQuery, sliders ...


def hold_for_scripts(text, els, rep, folder=None, rel='', cache=None):
    """A theme script at the end of <body> that runs before the page is drawn (no defer) often draws the first screen
    (shows a page, starts a slider). Without blocking stylesheets the browser would draw before it runs and then move
    everything: so the first paint waits until the parser is past it (<link rel=expect>, Chromium). A small one is put
    in the page, so that wait costs no trip to the server; a bigger one is fetched early (<link rel=preload>)."""
    body = next((e for e in els if e[3] == 'body'), None)
    if body is None:
        return text
    last = None
    for e in els:
        if e[3] == 'script' and e[0] > body[0]:
            a = e[4]
            typ = (a.get('type') or '').lower()
            if a.get('src') and typ in ('', 'text/javascript', 'application/javascript') and 'async' not in a and 'defer' not in a \
                    and (not re.match(r'^(https?:)?//', a['src']) or _host_of(a['src']) in LIBRARY_HOSTS):
                last = e
    if last is None:
        return text
    code = None
    f = _perf().local_file(folder, rel, last[4]['src']) if folder is not None else None
    if f and f.stat().st_size <= INLINE_MAX and not set(last[4]) - {'src', 'type'}:
        if f not in cache:
            cache[f] = CTX.read(f)
        code = cache[f]
        if re.search(r'</script|<!--|currentScript|sourceMappingURL', code, re.I):
            code = None
    if code is not None:
        text = text[:last[0]] + f'<script>{code}</script><template id="cms-parsed"></template>' + text[last[2]:]
        pre = '<link rel="expect" href="#cms-parsed" blocking="render">'
    else:
        text = text[:last[2]] + '<template id="cms-parsed"></template>' + text[last[2]:]
        pre = f'<link rel="expect" href="#cms-parsed" blocking="render"><link rel="preload" as="script" href="{_esc(last[4]["src"])}">'
    k = text.lower().find('</head')
    if k >= 0:
        text = text[:k] + pre + text[k:]
    rep['held'] += 1
    return text


def font_links(text, folder, rel, rep, memo):
    """<link> to Google Fonts in <head>: the font faces inline, the files hosted with the site."""
    perf = _perf()
    head_end = text.lower().find('</head')
    if head_end < 0:
        return text
    edits, done = [], 0
    for start, end, name, closing, attr_text in perf.tags(text[:head_end]):
        if closing or name != 'link':
            continue
        a = perf.attrs_of(attr_text)
        href = (a.get('href') or '').replace('&amp;', '&')
        if 'stylesheet' in (a.get('rel') or '').lower().split() and GOOGLE_FONTS.match(href):
            got = google_fonts(href, folder, rep, memo)
            if got is not None:
                css = re.sub(r'url\(/(_cms/fonts/[^)]+)\)', lambda m: f'url({page_ref(rel, m.group(1))})', got)
                try:
                    css = perf.minify_css(css)
                except perf.Unsafe:
                    pass
                edits.append((start, end, f'<style data-cms-fonts>{css}</style>'))
                done += 1
    for start, end, new in reversed(edits):
        text = text[:start] + new + text[end:]
    if done and not re.search(r'fonts\.googleapis\.com/css', text):
        text = re.sub(r'<link\b[^>]*\brel=["\']?(?:preconnect|dns-prefetch)["\']?[^>]*\bhref=["\']https://fonts\.(?:googleapis|gstatic)\.com/?["\'][^>]*>', '', text, flags=re.I)
        text = re.sub(r'<link\b[^>]*\bhref=["\']https://fonts\.(?:googleapis|gstatic)\.com/?["\'][^>]*\brel=["\']?(?:preconnect|dns-prefetch)["\']?[^>]*>', '', text, flags=re.I)
    return text


def _skeleton_images(text, els, hero_end):
    """Lazy pictures below the first section with a size: a skeleton until they load."""
    edits = []
    for e in els:
        if e[3] != 'img' or e[0] < hero_end:
            continue
        a = e[4]
        if (a.get('loading') or '') != 'lazy' or 'data-sk' in a or not (a.get('width') and a.get('height')):
            continue
        edits.append((e[0], e[1], _perf().with_attrs(text[e[0]:e[1]], {'data-sk': None})))
    for start, end, new in reversed(edits):
        text = text[:start] + new + text[end:]
    return text, len(edits)


def tune(text, rel, folder, c, rep, cache, critical=True, fonts_memo=None):
    """Everything this feature does to one page. folder is the build folder (None in the draft preview)."""
    if 'data-cms-speed' in text or not re.search(r'<body\b', text, re.I):
        return text
    fonts_memo = {} if fonts_memo is None else fonts_memo
    els = elements(text)
    hero_end, css_end = fold(text, els)
    text = lazy_parts(text, els, hero_end, c, rep)
    els = elements(text)
    hero_end, css_end = fold(text, els)
    if c['skeletons']:
        text, n = _skeleton_images(text, els, hero_end)
        rep['skeletons'] += n
        if n:
            els = elements(text)
            hero_end, css_end = fold(text, els)
    if critical and folder is not None and c.get('criticalCss'):
        try:
            text2, size = critical_css(text, rel, folder, els, css_end, c, rep, cache, fonts_memo)
        except Exception as e:                      # never let one page break a publish
            rep['criticalFallback'].append(f'{address(rel)}: {type(e).__name__}')
            text2, size = text, 0
        if size or text2 != text:
            rep['critical'] += 1
            rep['criticalBytes'] += size
            text = text2
            els = elements(text)
            text = hold_for_scripts(text, els, rep, folder, rel, cache)
    if 'data-sk' in text or 'data-cms-src' in text:
        k = text.lower().find('</head')
        if k >= 0:
            text = text[:k] + SK_CSS + text[k:]
    loader = f'<script data-cms-speed data-src="/_cms/pagesize.js">{_min_loader(c.get("pageSizeBadge"))}</script>'
    mark = text.rfind('<!-- cms-custom-body -->')     # the site's own body-end code stays the last thing on the page
    return text[:mark] + loader + text[mark:] if mark >= 0 else kit.add_to_body_end(text, loader)

