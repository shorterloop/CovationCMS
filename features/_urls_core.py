"""URL registry: the one record of every page's address, canonical, history, redirects and sitemap state.

Stored through the store (MySQL in production, files in tests), written raw so the activity log gets one readable line per
change (store.log) instead of a copy of the whole registry:

    urls/registry     {'pages': {id: record}, 'primary', 'slash', 'host', 'domains': [...], 'init'}
    urls/redirects    {'rules': [{id, from, to, code, kind, page, created, by, note}]}
    urls/migrations   {'items': [{id, time, user, kind, summary, ...}]}   newest first, for rollback
    urls/published    what the live site answers: pages {key: path}, rules {from: {to, code}}, gone [keys], old hosts
    urls/published-previous   the same for the version before (Publishing > go back)
    urls/indexnow     addresses to tell IndexNow about after the next production publish

A page's key is its address without the trailing slash and without .html ('/' for the home page, '/about', '/blog/x').
Its path is the address as served, following the trailing-slash setting ('/about/' or '/about').
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import datetime
import hashlib
import html as htmllib
import json
import posixpath
import re
import secrets
import threading
import time
import urllib.parse

CTX = None
lock = threading.RLock()
REG, RULES, MIGS, LIVE, LIVE_PREV, QUEUE = ('urls/registry', 'urls/redirects', 'urls/migrations', 'urls/published',
                                            'urls/published-previous', 'urls/indexnow')
FOLDER_SLASH_HOSTS = ('netlify', 'github', 'aws', 'other')   # these hosts add a slash to folder pages
FLAT_HOSTS = ('cloudflare',)                                  # about.html is served at /about, also next to a folder about/: folder pages go flat
STUB_HOSTS = ('aws', 'github', 'other')                                      # no redirect rules: meta-refresh pages
HOST_NAMES = {'cms': 'This server', 'cloudflare': 'Cloudflare Pages', 'firebase': 'Firebase Hosting', 'vercel': 'Vercel',
              'netlify': 'Netlify', 'aws': 'AWS S3 + CloudFront', 'github': 'GitHub Pages', 'other': 'Another host'}
LOCAL = {'localhost', '127.0.0.1', '::1', '0.0.0.0'}
BLOG_COLLS = ('posts', 'resources', 'glossary')
KEEP_MIGRATIONS = 200
_ver = [0]


def setup(ctx):
    global CTX
    CTX = ctx


def now():
    return CTX.stamp()


def load(key, default):
    v = CTX.store.get(key)
    return json.loads(json.dumps(default)) if v is None else v


def save(key, value):
    CTX.store.backend.put(key, value)
    _ver[0] += 1
    _conf['s'] = None


# ---------------------------------------------------------------- settings (cached for a second: page_url asks often)

_conf = {'t': 0.0, 's': None}


def conf():
    t = time.monotonic()
    if _conf['s'] is None or t - _conf['t'] > 1.0:
        _conf['s'], _conf['t'] = CTX.settings(), t
    return _conf['s']


def forget():
    _conf['s'] = None


def slash():
    return bool(conf().get('trailingSlash', True))


def host():
    h = conf().get('hostingProvider') or 'cms'
    return h if h in HOST_NAMES else 'cms'


def primary(s=None):
    """https://<custom domain> when one is set, else the site address from Settings. Never an admin, preview or env host."""
    s = s or conf()
    d = str(s.get('customDomain') or '').strip().lower()
    if d:
        return 'https://' + d
    return str(s.get('siteUrl') or '').strip().rstrip('/')


def host_of(url):
    try:
        return (urllib.parse.urlparse(url).hostname or '').lower().rstrip('.')
    except ValueError:
        return ''


def url_form(u, rel=''):
    """The served form of a page address (server.page_url asks): '/about/' with slashes, '/about' without.
    Without slashes, folder pages keep theirs on hosts that always add one to a folder."""
    if u == '/' or not u.endswith('/'):
        return u
    if slash():
        return u
    if rel.endswith(('/index.html', '/index.htm')) and host() in FOLDER_SLASH_HOSTS:
        return u
    return u.rstrip('/')


def key_of(path):
    """'/about/', '/about', '/about.html', 'about/index.html' -> '/about'. Query and fragment are dropped."""
    p = urllib.parse.unquote(str(path or '')).split('#', 1)[0].split('?', 1)[0]
    p = '/' + re.sub(r'/{2,}', '/', p).lstrip('/')
    low = p.lower()
    if low.endswith(('/index.html', '/index.htm')):
        p = p[:p.rfind('/') + 1]
    elif low.endswith(('.html', '.htm')):
        p = p.rsplit('.', 1)[0]
    return p.rstrip('/') or '/'


def key_of_rel(rel):
    return key_of('/' + rel)


def page_like(key):
    """A key that can be a page (no file extension in the last part)."""
    return '.' not in key.rsplit('/', 1)[-1]


def default_path(key):
    """The served form of a key that is not a known page: the trailing-slash setting."""
    if key == '/' or not page_like(key):
        return key
    return key + '/' if slash() else key


def skip_rel(rel):
    name = posixpath.basename(rel)
    return name in ('404.html', '404.htm') or CTX.shadowed_by_app(rel) or CTX.hidden(rel)


def site_hosts(reg=None):
    """Hosts whose absolute links are this site's own: the primary domain, its www/apex twin, the site address,
    test environments, earlier primary domains and local addresses."""
    s = conf()
    out = set(LOCAL)
    for u in (primary(s), s.get('siteUrl') or ''):
        h = host_of(u)
        if h:
            out.add(h)
    d = str(s.get('customDomain') or '').lower()
    if d:
        out |= {d, d[4:] if d.startswith('www.') else 'www.' + d}
    for e in s.get('environments') or []:
        if e.get('domain'):
            out.add(str(e['domain']).lower())
    try:
        h = host_of(CTX.config().get('publicUrl') or '')
        if h:
            out.add(h)
    except Exception:
        pass
    for x in (reg or registry()).get('domains') or []:
        h = host_of(x.get('url') or '')
        if h:
            out.add(h)
    out.discard('')
    return out


def split(u):
    """A link as (kind, host, path, tail): kind 'abs' (with a host), 'root' (/...) or 'rel'. None for #, mailto: and the like."""
    s = str(u or '').strip()
    if not s or s[0] in '#?' or re.match(r'^(mailto|tel|sms|javascript|data|blob):', s, re.I):
        return None
    m = re.match(r'^(?:(https?:)?//([^/?#]*))?([^?#]*)(.*)$', s, re.I | re.S)
    scheme, netloc, path, tail = m.groups()
    if netloc is not None:
        hostname = netloc.rsplit('@', 1)[-1]
        hostname = hostname[1:].split(']')[0] if hostname.startswith('[') else hostname.split(':')[0]
        return ('abs', hostname.lower().rstrip('.'), path or '/', tail)
    if re.match(r'^[a-z][a-z0-9+.-]*:', s, re.I):
        return None
    return ('root' if path.startswith('/') else 'rel', '', path, tail)


def resolve_key(href, base_rel, hosts):
    """The key a link points at on this site, with its kind and tail, or None (another site, an anchor, mailto:...)."""
    sp = split(href)
    if not sp:
        return None
    kind, h, path, tail = sp
    if kind == 'abs' and h not in hosts:
        return None
    if kind == 'rel':
        if not path:
            return None
        joined = posixpath.normpath(posixpath.join(posixpath.dirname(base_rel), path))
        if joined.startswith('..'):
            return None
        if path.endswith('/') and not joined.endswith('/'):
            joined += '/'
        path_ = '/' + ('' if joined == '.' else joined)
    else:
        path_ = path
    if apppath.is_app(path_) or path_.startswith(('/api/', '/_')):
        return None
    return kind, h, key_of(path_), tail, path


# ---------------------------------------------------------------- reading pages

TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.S | re.I)
META = re.compile(r'<meta\b[^>]*>', re.I)
LINK = re.compile(r'<link\b[^>]*>', re.I)
ATTR = re.compile(r'([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*("([^"]*)"|\'([^\']*)\'|([^\s>]+))', re.S)
HREF = re.compile(r'(\shref\s*=\s*)(["\'])(.*?)\2', re.I | re.S)


def attrs(tag):
    return {m.group(1).lower(): htmllib.unescape(m.group(3) if m.group(3) is not None else m.group(4) if m.group(4) is not None else m.group(5) or '')
            for m in ATTR.finditer(tag)}


def is_stub(text):
    """A redirect page (meta refresh at 0 seconds): the blog's moved posts, the .html stubs, our own stubs."""
    head = text[:4000]
    for m in META.finditer(head):
        a = attrs(m.group(0))
        if a.get('http-equiv', '').lower() == 'refresh' and re.match(r'^\s*0\s*[;,]', a.get('content', '')):
            return True
    return False


def robots_noindex(text):
    for m in META.finditer(text[:200000]):
        a = attrs(m.group(0))
        if a.get('name', '').lower() in ('robots', 'googlebot') and 'noindex' in a.get('content', '').lower() \
                and 'data-cms-env' not in m.group(0):
            return True
    return False


def canonicals(text):
    out = []
    for m in LINK.finditer(text[:300000]):
        a = attrs(m.group(0))
        if 'canonical' in a.get('rel', '').lower().split():
            out.append(a.get('href', ''))
    return out


def page_meta(text):
    t = TITLE.search(text)
    title = htmllib.unescape(re.sub(r'\s+', ' ', t.group(1)).strip()) if t else ''
    return title, robots_noindex(text), canonicals(text)


def digest(text):
    return hashlib.sha1(text.encode('utf-8', 'replace')).hexdigest()[:16]


def content_digest(text):
    """A page's own content, for the sitemap's lastmod: the words, links and pictures of <main> (else the body), not the
    header, menu, footer, scripts or styles every page shares, so a site-wide change does not mark every page changed."""
    m = re.search(r'<main\b[^>]*>(.*)</main>', text, re.I | re.S)
    body = m.group(1) if m else (re.search(r'<body\b[^>]*>(.*)</body>', text, re.I | re.S) or re.search(r'(.*)', text, re.S)).group(1)
    if not m:
        body = re.sub(r'<(header|nav|footer)\b.*?</\1\s*>', ' ', body, flags=re.I | re.S)
    body = re.sub(r'<(script|style|noscript|template|svg)\b.*?</\1\s*>', ' ', body, flags=re.I | re.S)
    kept = re.findall(r'\s(?:href|src|alt)\s*=\s*["\']([^"\']*)', body)
    words = re.sub(r'<[^>]+>', ' ', body)
    words = re.sub(r'\?v=[0-9a-f]{10}', '', re.sub(r'\s+', ' ', htmllib.unescape(words)).strip())
    return digest(words + '\n' + '\n'.join(re.sub(r'\?v=[0-9a-f]{10}', '', k) for k in kept))


# ---------------------------------------------------------------- the registry

def registry():
    reg = load(REG, {'pages': {}, 'domains': []})
    reg.setdefault('pages', {})
    reg.setdefault('domains', [])
    return reg


def rules_doc():
    d = load(RULES, {'rules': []})
    d.setdefault('rules', [])
    return d


def migrations():
    return load(MIGS, {'items': []}).get('items', [])


def add_migration(m):
    d = load(MIGS, {'items': []})
    m = {'id': 'm' + secrets.token_hex(5), 'time': now(), **m}
    d['items'] = [m] + d.get('items', [])[:KEEP_MIGRATIONS - 1]
    save(MIGS, d)
    return m


def update_migration(mid, **changes):
    d = load(MIGS, {'items': []})
    for m in d.get('items', []):
        if m['id'] == mid:
            m.update(changes)
    save(MIGS, d)


def log(action, target, summary):
    try:
        CTX.store.log(action, target, summary)
    except Exception:
        pass


def notify(kind, title, body=''):
    """The health core's in-app notice (features/health.py notify): 'url_changed', 'canonical_updated', 'sitemap_regenerated'."""
    try:
        from features import health
        fn = getattr(health, 'notify', None)
        if fn:
            fn(kind, title, body, '/admin/health/urls')
    except Exception:
        pass


def blog_items():
    """Blog posts, resources and glossary terms: {'posts:<id>': {coll, item, rel}} for every item with a slug."""
    try:
        from features import blog
        st = blog.settings()
        out = {}
        for coll in BLOG_COLLS:
            for it in blog.items(coll):
                if it.get('slug') and not it.get('page'):          # a page of the theme is followed as the file it is
                    out[f'{coll}:{it["id"]}'] = {'coll': coll, 'item': it, 'rel': blog.url_of(coll, it, st).strip('/') + '/index.html'}
        return out
    except Exception:
        return {}


def feature_page_ids(rels):
    """Lasting ids features give the pages they make ({rel: id}, from a feature's page_ids(ctx, rels)), so a page whose
    address changes (a renamed blog category) keeps one record and its old address redirects."""
    out = {}
    for m in getattr(getattr(CTX, 'features', None), 'modules', []) or []:
        fn = getattr(m, 'page_ids', None)
        if fn:
            try:
                out.update({r: str(i) for r, i in (fn(CTX, rels) or {}).items() if r in rels})
            except Exception:
                pass
    return out


def live_src():
    return CTX.ENV_SRC / CTX.PROD


def live_files():
    src = live_src()
    return {CTX.rel_of(p, src): p for p in CTX.walk(src, CTX.PAGE_EXT)} if src.exists() else {}


def new_id():
    return 'p' + secrets.token_hex(5)


def abs_url(path, prim=None):
    prim = primary() if prim is None else prim
    return (prim + path) if prim else ''


def served(r):
    """The page is meant to be on the site (present and not taken down)."""
    return r.get('present') and not r.get('unpublished')


def history_keys(r):
    return [h['key'] for h in r.get('history') or [] if h.get('key')]


def sync(publishing=False, user='', rewrite=False, rollback=False):
    """Bring the registry in step with the drafts, the pages features make and what production holds.
    publishing: production was just built (records what is live, last-change times, IndexNow, what this server answers).
    rewrite: a person is here (API, Settings): a domain change rewrites the drafts' links to the old domain."""
    with lock:
        forget()
        reg, rd = registry(), rules_doc()
        s = conf()
        t = now()
        prim, sl, hst = primary(s), slash(), host()
        changed_any = False
        if not reg.get('init'):
            reg.update(init=t, primary=prim, slash=sl, host=hst, settingsSeen={'customDomain': s.get('customDomain', ''), 'siteUrl': s.get('siteUrl', '')})
        else:
            if reg.get('primary', '') != prim:
                domain_changed(reg, reg.get('primary', ''), prim, user, rewrite)
            elif rewrite and reg.get('pendingRewrite'):
                rewrite_old_domain(reg, user)
            if reg.get('slash') != sl or reg.get('host') != hst:
                old_sl, old_h = reg.get('slash'), reg.get('host')
                reg['slash'], reg['host'] = sl, hst
                if old_sl != sl:
                    m = add_migration({'kind': 'slash', 'user': user, 'from': old_sl, 'to': sl,
                                       'summary': f'Trailing slash: {"with" if old_sl else "without"} → {"with" if sl else "without"}'})
                    log('url changed', 'urls:slash', f'Page addresses now end {"with" if sl else "without"} a slash ({m["id"]})')
                    notify('canonical_updated', 'Canonical addresses updated', f'Page addresses now end {"with" if sl else "without"} a slash. Canonicals, links and the sitemap follow at the next publish.')
            reg['settingsSeen'] = {'customDomain': s.get('customDomain', ''), 'siteUrl': s.get('siteUrl', '')}
        pages = reg['pages']
        drafts = {}
        for p in CTX.walk(CTX.SITE, CTX.PAGE_EXT):
            rel = CTX.rel_of(p)
            if not skip_rel(rel):
                drafts[rel] = p
        made = {}
        try:
            fp = CTX.feature_pages()
        except Exception:
            fp = {}
        for rel, text in fp.items():
            if rel.endswith(tuple(CTX.PAGE_EXT)) and isinstance(text, str) and not skip_rel(rel) and not is_stub(text):
                made[rel] = text
        lf = live_files()
        blog = blog_items()
        blog_by_rel = {v['rel']: k for k, v in blog.items() if v['item'].get('status') == 'published'}
        by_file = {}
        for pid, r in pages.items():
            if r.get('kind') == 'file' and r.get('present'):
                by_file.setdefault(r['file'], pid)
        seen = set()

        def upsert(pid, kind, rel, text):
            r = pages.get(pid)
            fresh = r is None
            if fresh:
                r = pages[pid] = {'id': pid, 'kind': kind, 'created': t, 'history': [], 'liveKeys': [], 'changed': t}
            title, noi, canons = page_meta(text)
            key, path = key_of_rel(rel), CTX.page_url(rel)
            if r.get('key') and r['key'] != key:
                r['history'].append({'key': r['key'], 'path': r.get('path', ''), 'from': r.get('since') or r.get('created'),
                                     'until': t, 'live': r['key'] in (r.get('liveKeys') or []), 'how': 'slug changed' if kind != 'file' else 'moved'})
                r['since'] = t
                r['changed'] = t
                log('url changed', 'urls:' + pid, f'{title or rel}: {r["key"]} → {key}')
            if kind in BLOG_COLLS and pid in blog:
                r['item'] = blog[pid]['item']['id']
                r['coll'] = kind
            if r.get('present') is False:
                r['changed'] = t
            r.update(kind=kind, file=rel, key=key, path=path, title=title or r.get('title', ''), noindex=noi, present=True,
                     canonicalOverride=override_of(canons, r, key, rel))
            r.pop('deletedAt', None)
            if fresh and rel in lf and not r.get('unpublished'):
                r['liveKey'], r['liveFile'] = key, rel
                r['liveKeys'] = [key]
                r['published'] = t
            seen.add(pid)

        for rel, p in drafts.items():
            pid = by_file.get(rel) or new_id()
            upsert(pid, 'file', rel, CTX.read(p))
        made_ids = feature_page_ids(list(made))
        for rel, text in made.items():
            pid = blog_by_rel.get(rel) or made_ids.get(rel) or 'made:' + rel
            if pid != 'made:' + rel and pid not in pages and ('made:' + rel) in pages:
                pages[pid] = {**pages.pop('made:' + rel), 'id': pid}     # a made page that now has a lasting id keeps its record
            if pid in seen:
                continue
            upsert(pid, pid.split(':', 1)[0] if pid in blog else 'made', rel, text)
        for pid in list(pages):
            r = pages[pid]
            if pid in seen:
                continue
            was = r.get('present')
            if r.get('kind') in BLOG_COLLS and pid in blog:          # the item is there but not published (a draft again)
                r['present'] = True
                r['unpublished'] = True
                r['file'] = blog[pid]['rel']
                if was is False:
                    r.pop('deletedAt', None)
                continue
            if r.get('kind') == 'made' and not r.get('liveKeys'):
                pages.pop(pid)                                       # a list page that never went live: nothing to keep
                continue
            r['present'] = False
            if was:
                r['changed'] = t
                r.setdefault('deletedAt', t)
        # blog items published again
        for pid, v in blog.items():
            r = pages.get(pid)
            if r and v['item'].get('status') == 'published' and r.get('unpublished') and not r.get('unpublishedByUrls'):
                r.pop('unpublished', None)
        if publishing:
            publish_state(reg, rd, lf, t, rollback=rollback)
        ensure_rules(reg, rd, user)
        unlisted = CTX.features.unlisted(CTX)                            # hidden from search in Search & AI
        for pid, r in pages.items():
            r['status'] = status_of(r)
            r['url'] = abs_url(r.get('path', ''), prim) if r.get('path') else ''
            listable = served(r) and not r.get('noindex') and r.get('file') not in unlisted and not CTX.shadowed_by_app(r.get('file', ''))
            r['indexable'] = bool(listable and s.get('liveIndexing', True))
            r['inSitemap'] = bool(listable and r.get('liveKey') and r.get('liveKey') == r.get('key') and not r.get('canonicalOverride') and prim)
        save(REG, reg)
        save(RULES, rd)
        return reg, rd


def override_of(canons, r, key, rel):
    """A canonical the owner chose that names another address (kept as it is); '' when it is the page's own."""
    hosts = site_hosts()
    own = {key, *history_keys(r)}
    for href in canons:
        if not href.strip():
            continue
        got = resolve_key(href, rel, hosts)
        if got is None:
            return href.strip()                         # another site
        if got[2] not in own:
            return href.strip()
    return ''


def status_of(r):
    if not r.get('present'):
        return 'deleted'
    if r.get('unpublished'):
        return 'unpublished'
    if r.get('liveKey'):
        return 'published'
    return 'draft'


def pending_of(r):
    """What the next publish changes about this page's address, in words, or ''."""
    if not r.get('present'):
        return 'Still live until you publish' if r.get('liveKey') else ''
    if r.get('unpublished'):
        return 'Still live until you publish' if r.get('liveKey') else ''
    if not r.get('liveKey'):
        return 'Goes live when you publish'
    if r['liveKey'] != r.get('key'):
        return 'New address goes live when you publish'
    return ''


def publish_state(reg, rd, lf, t, rollback=False):
    """Production was built (or put back): what is live now, last-change times, the IndexNow queue."""
    pages = reg['pages']
    src = live_src()
    live_keys = {}
    for rel in lf:
        if skip_rel(rel):
            continue
        live_keys.setdefault(key_of_rel(rel), rel)
    added, removed = [], []
    for pid, r in pages.items():
        before = r.get('liveKey')
        rel = r.get('file')
        on = bool(r.get('present') and not r.get('unpublished') and rel in lf)
        if on:
            text = CTX.unmark(CTX.read(lf[rel]))
            if is_stub(text):
                on = False
        if on:
            r['liveKey'], r['liveFile'] = r['key'], rel
            if r['key'] not in r.setdefault('liveKeys', []):
                r['liveKeys'].append(r['key'])
            r.setdefault('published', t)
            h, ch = digest(text), content_digest(text)
            if h != r.get('hash'):
                r['hash'] = h
            if 'chash' not in r:                    # first publish with content hashes: lastmod stays as it was
                r['chash'] = ch
                r.setdefault('lastmod', t)
            elif ch != r['chash']:
                r['chash'] = ch
                r['lastmod'] = t
            if before != r['key']:
                added.append(r['key'])
                if before:
                    removed.append(before)
        else:
            r['liveKey'] = None
            r['liveFile'] = None
            if before:
                removed.append(before)
    q = load(QUEUE, {'urls': []})
    prim = primary()
    if prim and not rollback:
        urls = q.get('urls', []) + [prim + default_or_form(k, reg) for k in added + removed]
        q['urls'] = sorted(set(urls))[:10000]
        save(QUEUE, q)


def default_or_form(key, reg):
    for r in reg['pages'].values():
        if r.get('key') == key and r.get('present'):
            return r.get('path') or default_path(key)
    return default_path(key)


def current_keys(reg):
    """key -> page id for every page meant to be served at its key now."""
    out = {}
    for pid, r in reg['pages'].items():
        if served(r) and r.get('key'):
            out.setdefault(r['key'], pid)
    return out


def ensure_rules(reg, rd, user=''):
    """Redirects follow the pages: every earlier live address of a page goes straight to its address now (no chains),
    a page's own address is never redirected away, and redirects of removed pages go (their addresses answer 410)."""
    cur = current_keys(reg)
    rules = rd['rules']
    keep = []
    for x in rules:
        if x['from'] in cur and cur[x['from']] != x.get('page', ''):
            log('redirect removed', 'urls:redirect', f'Removed the redirect from {x["from"]}: a page lives there again')
            continue
        if x['from'] in cur:
            continue
        if x.get('kind') == 'auto':
            r = reg['pages'].get(x.get('page', ''))
            if not r or not served(r):
                continue
        keep.append(x)
    by_from = {x['from']: x for x in keep}
    for pid, r in reg['pages'].items():
        if not served(r):
            continue
        for k in (r.get('liveKeys') or []) + [h['key'] for h in r.get('history') or [] if h.get('live')]:
            if k == r['key'] or k in cur:
                continue
            x = by_from.get(k)
            if x and x.get('kind') == 'manual':
                continue
            if x and x.get('to') == r['key'] and x.get('code') == 301:
                continue
            if x:
                x.update(to=r['key'], code=301, page=pid, changed=now())
            else:
                x = {'id': 'r' + secrets.token_hex(5), 'from': k, 'to': r['key'], 'code': 301, 'kind': 'auto', 'page': pid,
                     'created': now(), 'by': user or 'system', 'note': f'{r.get("title") or r["key"]} moved'}
                keep.append(x)
                by_from[k] = x
    collapse(keep)
    rd['rules'] = keep


def internal(to):
    return isinstance(to, str) and to.startswith('/')


def collapse(rules):
    """A -> B -> C becomes A -> C and B -> C. A loop is marked (never followed)."""
    by_from = {x['from']: x for x in rules}
    for x in rules:
        x.pop('loop', None)
        if x.get('code') != 301 or not internal(x.get('to')):
            continue
        seen, to = {x['from']}, x['to']
        while internal(to) and to in by_from and by_from[to].get('code') == 301:
            if to in seen:
                x['loop'] = True
                break
            seen.add(to)
            to = by_from[to]['to']
        if not x.get('loop') and to != x['to']:
            x['to'] = to
    return rules


def chain_from(rules, start):
    """The addresses a redirect from start passes through, for loop checks."""
    by_from = {x['from']: x for x in rules}
    out, k = [], start
    while internal(k) and k in by_from and len(out) < 50:
        out.append(k)
        k = by_from[k].get('to')
        if k in out:
            out.append(k)
            return out, True
    out.append(k)
    return out, False


# ---------------------------------------------------------------- links in the drafts

def link_fixer(base_rel, fn, hosts, prim, host_only=None):
    """fn(key) -> new path (served form) or None. host_only: old hosts whose links move to the primary domain as they are."""
    def fix(val):
        got = resolve_key(val, base_rel, hosts)
        if got is None:
            return None
        kind, h, key, tail, raw_path = got
        new = fn(key)
        if new is None:
            if kind == 'abs' and host_only and h in host_only and prim:
                return prim + (raw_path or '/') + tail
            return None
        if kind == 'abs':
            return (prim + new if prim else new) + tail
        return new + tail
    return fix


def rewrite_links(text, base_rel, fix):
    """Rewrite href="..." and content="<absolute or root address>" values; returns (text, count)."""
    n = [0]

    def sub(m):
        val = m.group(3)
        if m.group(1).strip().lower().startswith('content') and not re.match(r'^(https?:)?//|^/', val.strip()):
            return m.group(0)
        out = fix(htmllib.unescape(val))
        if out is None or out == val:
            return m.group(0)
        n[0] += 1
        return m.group(1) + m.group(2) + htmllib.escape(out, quote=True).replace('&amp;', '&') + m.group(2)
    text = re.sub(r'(\s(?:href|content)\s*=\s*)(["\'])(.*?)\2', sub, text, flags=re.I | re.S)
    return text, n[0]


def draft_texts():
    """(rel, path or None, text) for every draft page and every page a feature makes."""
    out = []
    for p in CTX.walk(CTX.SITE, CTX.PAGE_EXT):
        out.append((CTX.rel_of(p), p, CTX.read(p)))
    have = {r for r, _, _ in out}
    try:
        for rel, text in CTX.feature_pages().items():
            if rel not in have and rel.endswith(tuple(CTX.PAGE_EXT)) and isinstance(text, str) and not is_stub(text):
                out.append((rel, None, text))
    except Exception:
        pass
    return out


def links_to(keys, skip_rel_=None):
    """Pages (drafts and made pages) that link to any of keys: [{file, address, title, count, made}]."""
    keys = set(keys)
    hosts = site_hosts()
    out = []
    for rel, p, text in draft_texts():
        if rel == skip_rel_:
            continue
        n = 0
        for m in re.finditer(r'<a\b[^>]*?\shref\s*=\s*(["\'])(.*?)\1', text, re.I | re.S):
            got = resolve_key(htmllib.unescape(m.group(2)), rel, hosts)
            if got and got[2] in keys:
                n += 1
        if n:
            title = page_meta(text)[0]
            out.append({'file': rel, 'address': key_of_rel(rel), 'title': title, 'count': n, 'made': p is None})
    return out


def update_draft_links(mapping, user, note, host_only=None):
    """Point links in the drafts (pages and shared parts) at new addresses. mapping: {old key: new key}.
    Returns the draft files changed. Pages made from content (blog posts) follow at publish (transform_html)."""
    reg = registry()
    hosts = site_hosts(reg)
    prim = primary()
    forms = {r['key']: r['path'] for r in reg['pages'].values() if r.get('present') and r.get('key')}

    def fn(key):
        if key in mapping:
            nk = mapping[key]
            return forms.get(nk) or default_path(nk)
        return None
    changed = []
    for p in CTX.walk(CTX.SITE, CTX.PAGE_EXT):
        rel = CTX.rel_of(p)
        text = CTX.read(p)
        new, n = rewrite_links(text, rel, link_fixer(rel, fn, hosts, prim, host_only))
        if n and new != text:
            CTX.write_text(p, new, user, note)
            changed.append({'file': rel, 'links': n})
    parts = CTX.DATA / 'parts'
    if parts.exists():
        for p in parts.glob('*.html'):
            text = CTX.read(p)
            new, n = rewrite_links(text, 'index.html', link_fixer('index.html', fn, hosts, prim, host_only))
            if n and new != text:
                p.write_text(new, encoding='utf-8')
                changed.append({'file': 'part:' + p.stem, 'links': n})
    return changed


# ---------------------------------------------------------------- domain changes

def domain_changed(reg, old, new, user, rewrite):
    reg['primary'] = new
    if old:
        reg['domains'] = [d for d in reg['domains'] if d.get('url') != old] + [{'url': old, 'until': now()}]
    reg['domains'] = [d for d in reg['domains'] if d.get('url') != new]
    m = add_migration({'kind': 'domain', 'user': user, 'from': old, 'to': new, 'settings': reg.get('settingsSeen') or {},
                       'summary': f'Primary domain: {old or "(none)"} → {new or "(none)"}'})
    log('url changed', 'urls:domain', f'Primary domain changed to {new or "(none)"} ({m["id"]}): canonicals, the sitemap and structured data follow at the next publish')
    notify('canonical_updated', 'Canonical addresses updated', f'The primary domain is now {new or "not set"}. Canonicals, structured data and the sitemap follow at the next publish.')
    reg['pendingRewrite'] = m['id']
    if rewrite:
        rewrite_old_domain(reg, user)


def rewrite_old_domain(reg, user):
    """Absolute links in the drafts to an earlier primary domain point at the new one."""
    old_hosts = {host_of(d.get('url', '')) for d in reg.get('domains') or []} - {host_of(primary())} - {''}
    mid = reg.pop('pendingRewrite', None)
    if not old_hosts or not primary():
        return []
    changed = update_draft_links({}, user, 'links moved to the new domain', host_only=old_hosts)
    if mid and changed:
        update_migration(mid, files=changed)
    return changed


def old_hosts(reg):
    """Earlier primary domains this server redirects to the new one: never the primary itself, a test environment,
    the address the CMS runs at, or a local address."""
    s = conf()
    now_hosts = {host_of(primary(s))}
    d = str(s.get('customDomain') or '').lower()
    if d:
        now_hosts |= {d, d[4:] if d.startswith('www.') else 'www.' + d}
    envs = {str(e.get('domain') or '').lower() for e in s.get('environments') or []}
    try:
        app = {host_of(CTX.config().get('publicUrl') or '')}
    except Exception:
        app = set()
    out = set()
    for x in reg.get('domains') or []:
        h = host_of(x.get('url', ''))
        if h and h not in now_hosts and h not in envs and h not in app and h not in LOCAL:
            out.add(h)
    return sorted(out)


def stamp_tz(t):
    """A stored local time as a W3C datetime with the offset (sitemap lastmod)."""
    try:
        return datetime.datetime.fromisoformat(t).astimezone().isoformat(timespec='seconds')
    except (TypeError, ValueError):
        return ''
