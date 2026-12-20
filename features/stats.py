"""Analytics: the site's own visitor statistics, counted without cookies and shown in the admin (README "Analytics").

    /_cms/s.js     the script published with every page of the chosen environments (assets/stats.js)
    /_cms/e        POST: where it sends page views, time on page, events and Web Vitals (public, like the forms endpoint)
    /admin/api/stats/...   the figures for the admin screen (admin/sections/stats.js)

Privacy: a visitor is sha256(salt of the day | environment | IP | user agent); the salt is replaced at midnight (the old
one is gone), and the IP and user agent are never stored. Storage and queries: _stats_db.py. Words: _stats_parse.py.
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import clientip  # noqa: E402  (the visitor's address behind proxies: TRUST_PROXY)
import collections
import csv
import datetime
import hashlib
import io
import ipaddress
import json
import re
import secrets
import sys
import threading
import time
import traceback
import urllib.parse

from features import _formkit as kit
from features import _stats_db as sdb
from features import _stats_geo as geo
from features import _stats_parse as P
from features._formkit import esc

PERMS = {'analytics.view': 'See website analytics'}
ROLE_PERMS = {r: {'analytics.view'} for r in ('designer', 'editor', 'author', 'reviewer')}
KEY = 'siteStats'
DEFAULTS = {'enabled': True, 'envs': ['production'], 'mode': 'cookieless', 'respectGpc': False, 'ignoreAdmins': True,
            'endpoint': '', 'allowedOrigins': [], 'rawDays': 90, 'keepMonths': 25, 'timezone': 'UTC', 'goals': [],
            'email': {'frequency': 'off', 'to': []}}
SETTINGS_DEFAULTS = {KEY: DEFAULTS}
COLLECT = '/_cms/e'
SCRIPT = '_cms/s.js'
MAX_BODY = 4096
RATE = 120                    # requests a minute from one visitor
VISIT_GAP = 1800              # seconds without activity that end a visit
MAX_DUR = 1800                # seconds one page can count as seen
VITALS_DAYS = 28              # Web Vitals cover the last 28 days of the period
NOT_FOUND = ('404.html', '404/index.html')
COUNTRY_HEADERS = ('CF-IPCountry', 'X-Vercel-IP-Country', 'CloudFront-Viewer-Country', 'X-Country-Code', 'X-AppEngine-Country',
                   'Fastly-Geo-Country', 'X-Geo-Country')
VITAL_LIMITS = {'lcp': 120000, 'fcp': 120000, 'ttfb': 120000, 'inp': 60000}
# Google's thresholds (good up to the first, poor above the second); CLS is stored x1000
THRESHOLDS = {'lcp': (2500, 4000), 'inp': (200, 500), 'cls': (100, 250), 'fcp': (1800, 3000), 'ttfb': (800, 1800)}
VITAL_NAMES = {'lcp': 'Largest Contentful Paint', 'inp': 'Interaction to Next Paint', 'cls': 'Cumulative Layout Shift',
               'fcp': 'First Contentful Paint', 'ttfb': 'Time to First Byte'}
EPOCH = datetime.date(1970, 1, 1)

LOCK = threading.RLock()
FLUSH = threading.Lock()
VISITS = {}                              # visitor hash -> the visit going on: {'dims', 'day', 'env', 'last', 'id', 'iday', 'path'}
PAGES = collections.OrderedDict()        # (visitor hash, page view id from the script) -> (row id, day)
PENDING, PENDING_BY_ID, UPDATES = [], {}, []
RATES = {}
SALT = {}
COUNTS = collections.Counter()           # what was not counted since the server started, and why
STATE = {'engine': None, 'backend': None, 'seq': 0, 'leads': None, 'started': time.time()}


def ctx():
    return kit.ctx()


def conf():
    c = kit.get_settings(KEY, DEFAULTS)
    c['email'] = {**DEFAULTS['email'], **(c.get('email') or {})}
    return c


def engine():
    b = ctx().store.backend
    if STATE['backend'] is not b:              # first use, or the site moved from files to MySQL
        STATE['engine'], STATE['backend'] = sdb.engine_for(b), b
    return STATE['engine']


def backend():
    return ctx().store.backend


# ================================================================ days in the site's time zone

def tz():
    name = conf().get('timezone') or 'UTC'
    try:
        import zoneinfo
        return zoneinfo.ZoneInfo(name)
    except Exception:
        return datetime.timezone.utc


def local(ts):
    dt = datetime.datetime.fromtimestamp(ts, tz())
    return (dt.date() - EPOCH).days, dt.hour


def today():
    return local(time.time())[0]


def day_of(iso):
    try:
        return (datetime.date.fromisoformat(str(iso)[:10]) - EPOCH).days
    except ValueError:
        return None


def iso(day):
    return (EPOCH + datetime.timedelta(days=int(day))).isoformat()


# ================================================================ the page script

def endpoint():
    base = conf()['endpoint'].strip().rstrip('/')
    if not base:
        try:
            from features import forms
            base = forms.conf()['endpoint'].strip().rstrip('/')
        except Exception:
            base = ''
    if not base and (ctx().settings().get('hostingProvider') or 'cms') != 'cms':
        base = (ctx().config().get('publicUrl') or '').strip().rstrip('/')
    return apppath.below(base, ctx().config().get('publicUrl')) + COLLECT if base else COLLECT


def configured_address():
    """The address set for visits: this setting, else the forms' address, else the CMS's public address. '' when none."""
    base = conf()['endpoint'].strip().rstrip('/')
    if not base:
        try:
            from features import forms
            base = forms.conf()['endpoint'].strip().rstrip('/')
        except Exception:
            base = ''
    return base or (ctx().config().get('publicUrl') or '').strip().rstrip('/')


def hosting():
    """Where the published site is served: {'elsewhere', 'provider' (its name, '' when not connected), 'envs' sent there}."""
    pick = ctx().settings().get('hostingProvider') or 'cms'
    out = {'elsewhere': pick != 'cms', 'provider': '', 'envs': {'production'} if pick != 'cms' else set()}
    try:
        from features import deploy
        pid = deploy.active() if deploy.CTX else None
        if pid:
            out.update(elsewhere=True, provider=deploy.meta(pid)['name'])
            out['envs'] = {e['id'] for e in deploy.envs() if e['production'] or deploy.eligible(e)}
    except Exception:
        pass
    return out


def address_missing(env=None):
    """True when the pages of env (any env when None) go to another host and nothing says where their visits should go:
    the script would send them to the host, which does not keep them. Never guessed: the person fills the address in."""
    ho = hosting()
    if not ho['elsewhere'] or configured_address():
        return False
    return env is None or env in ho['envs']


def address_offer(h):
    """The address the admin is used at, offered (never set) as the one that receives visits, when visitors can reach it:
    https, a real host name, not this site's own domain. Returns (address or '', why it is not offered)."""
    u = urllib.parse.urlparse(h.base_url())
    host = (u.hostname or '').lower()
    shown = f'{u.scheme}://{u.netloc}'
    try:
        ip = ipaddress.ip_address(host)
        private = ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        private = False
    s = ctx().settings()
    own = {d.lower().removeprefix('www.') for d in [s.get('customDomain') or ''] + [e.get('domain') or '' for e in ctx().envs()] if d}
    if not host or host == 'localhost' or host.endswith(('.localhost', '.local', '.internal')) or '.' not in host or private:
        return '', f'This CMS is open at {shown}, which visitors cannot reach.'
    if host.removeprefix('www.') in own:
        return '', ''
    if not (u.scheme == 'https' or h.secure()):
        return '', f'This CMS is open at {shown} without https, so a site on https cannot send to it.'
    return f'https://{u.netloc}', ''


def address_state(h):
    ho = hosting()
    if not address_missing():
        return {'missing': False}
    offer, why = address_offer(h)
    where_ = f'on {ho["provider"]}' if ho['provider'] else 'on another host'
    return {'missing': True, 'provider': ho['provider'], 'offer': offer, 'why': why,
            'sentence': f'Your site is hosted {where_}, so its pages need this CMS\'s public address to send visits to; '
                        f'until it is filled in, published pages do not count visits.'}


def counting(env):
    s = conf()
    return bool(s['enabled'] and env in s['envs'])


def transform_html(text, rel, env, c):
    if env == 'preview' or not kit.is_page(rel, text) or 'data-cms-stats' in text or not counting(env) or address_missing(env):
        return text
    s = conf()
    a = f' data-cms-stats data-e="{esc(endpoint())}" data-env="{esc(env)}"'
    if s['respectGpc']:
        a += ' data-gpc'
    if (rel or '').lower() in NOT_FOUND:
        a += ' data-nf'
    if s['mode'] == 'consent':
        tag = f'<script type="text/plain" data-cms-consent="analytics" data-src="/{SCRIPT}"{a}></script>'
    else:
        tag = f'<script src="/{SCRIPT}" defer{a}></script>'
    return kit.add_to_head(text, tag)


def pages(c):
    return {SCRIPT: kit.min_js(kit.asset('stats.js')).replace('\n', '')}       # every line of it ends in ; , { or }


def needs_consent():
    """For analytics.categories_in_use(): the banner offers Analytics while counting waits for consent."""
    s = conf()
    return bool(s['enabled'] and s['envs'] and s['mode'] == 'consent')


# ================================================================ taking a visit

def origin_of(url):
    u = urllib.parse.urlparse(url or '')
    return f'{u.scheme}://{u.netloc}'.lower() if u.scheme in ('http', 'https') and u.netloc else ''


def allowed_origins(h):
    try:
        from features import forms
        out = set(forms.allowed_origins(h))
    except Exception:
        out = {origin_of(f'http://{h.headers.get("Host", "")}'), origin_of(f'https://{h.headers.get("Host", "")}')}
    out |= {origin_of(o) for o in conf().get('allowedOrigins') or []}
    out |= deployed_origins()
    out.discard('')
    return out


def deployed_origins():
    """The host projects' own addresses (such as my-site.pages.dev), where the deployed pages also send from."""
    hit = STATE.get('deployed')
    if hit and time.time() - hit[0] < 30:
        return hit[1]
    out = set()
    try:
        from features import deploy
        pid = deploy.active() if deploy.CTX else None
        for e in (deploy.envs() if pid else []):
            out.add(origin_of((deploy.env_state(pid, e['id']).get('target') or {}).get('url') or ''))
    except Exception:
        pass
    out.discard('')
    STATE['deployed'] = (time.time(), out)
    return out


def client_ip(h):
    """The visitor's address. A proxy's header is believed only when the request came from a private or local address."""
    if clientip.hops():
        return clientip.visitor(h)                  # TRUST_PROXY set: X-Forwarded-For, counted from the end
    peer = h.client_address[0]
    try:
        p = ipaddress.ip_address(peer)
        behind = p.is_private or p.is_loopback or p in ipaddress.ip_network('100.64.0.0/10')
    except ValueError:
        behind = False
    if behind:
        for k in ('CF-Connecting-IP', 'True-Client-IP', 'X-Real-IP', 'Fly-Client-IP', 'X-Forwarded-For'):
            v = (h.headers.get(k) or '').split(',')[0].strip()
            if v:
                return v[:64]
    return peer


def header_country(h):
    for k in COUNTRY_HEADERS:
        v = (h.headers.get(k) or '').strip().upper()
        if re.fullmatch(r'[A-Z]{2}', v) and v not in ('XX', 'T1', 'ZZ') and v in geo.NAMES:
            return v
    return ''


def day_salt(day):
    with LOCK:
        if SALT.get('day') == day:
            return SALT['v']
        doc = backend().get('stats/salt') or {}
        if doc.get('day') != day:
            doc = {'day': day, 'v': secrets.token_hex(16)}      # yesterday's salt is overwritten: gone
            backend().put('stats/salt', doc)
        SALT.clear()
        SALT.update(doc)
        return doc['v']


def rate_ok(key, now):
    with LOCK:
        if len(RATES) > 20000:
            RATES.clear()
        w = RATES.get(key)
        if not w or now - w[0] > 60:
            RATES[key] = [now, 1]
            return True
        w[1] += 1
        return w[1] <= RATE


def new_id(now):
    with LOCK:
        STATE['seq'] = (STATE['seq'] + 1) % 1000
        return int(now * 1000) * 1000 + STATE['seq']


def enqueue(row):
    with LOCK:
        PENDING.append(row)
        PENDING_BY_ID[row['id']] = row


def change(rid, day, set_=None, max_=None):
    with LOCK:
        row = PENDING_BY_ID.get(rid)
        if row is not None:                    # not written yet: change it in place
            row.update(set_ or {})
            for k, v in (max_ or {}).items():
                row[k] = max(row.get(k) or 0, v)
            return
        UPDATES.append((rid, day, {'set': set_ or {}, 'max': max_ or {}}))


def flush():
    """Write what came in. Runs every second in its own thread, and before every query."""
    with FLUSH:
        with LOCK:
            rows, ups = PENDING[:], UPDATES[:]
            PENDING.clear(), PENDING_BY_ID.clear(), UPDATES.clear()
        if not rows and not ups:
            return
        try:
            e = engine()
            if rows:
                e.insert(rows)
            if ups:
                e.update(ups)
        except Exception:
            sys.stderr.write(f'analytics: could not save visits:\n{traceback.format_exc(limit=3)}\n')
            with LOCK:                          # keep them for the next try, within reason
                if len(PENDING) + len(rows) < 50000:
                    PENDING[:0] = rows
                    PENDING_BY_ID.update({r['id']: r for r in rows})
                    UPDATES[:0] = ups


def _int(v, lo, hi):
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return None
    return n if lo <= n <= hi else None


def collect(h):
    origin = ''
    try:
        status, origin = _collect(h)
    except Exception:
        sys.stderr.write(f'analytics collect failed:\n{traceback.format_exc(limit=4)}\n')
        status = 204
    h.log_request = lambda *a, **k: None          # a visit is not worth a line in the server log
    h.send_response(status)
    h.send_header('Content-Length', '0')
    h.send_header('Cache-Control', 'no-store')
    h.send_header('Vary', 'Origin')
    if origin:
        h.send_header('Access-Control-Allow-Origin', origin)
    h.end_headers()


def _collect(h):
    n = int(h.headers.get('Content-Length') or 0)
    if n > MAX_BODY or n < 0:
        COUNTS['too big'] += 1
        return 413, ''
    raw = h.rfile.read(n) if n else b''
    origin = h.headers.get('Origin') or origin_of(h.headers.get('Referer') or '')
    allowed = allowed_origins(h)
    if not origin or origin_of(origin) not in allowed:
        COUNTS['other site'] += 1
        return 403, ''
    s = conf()
    if not s['enabled']:
        return 204, origin
    ua = h.headers.get('User-Agent') or ''
    if P.is_bot(ua):
        COUNTS['bot'] += 1
        return 204, origin
    if s['respectGpc'] and (h.headers.get('Sec-GPC') == '1' or h.headers.get('DNT') == '1'):
        COUNTS['privacy signal'] += 1
        return 204, origin
    if s['ignoreAdmins'] and h.user():
        COUNTS['signed in'] += 1
        return 204, origin
    try:
        o = json.loads(raw.decode('utf-8'))
    except ValueError:
        o = None
    env = str(o.get('v') or '') if isinstance(o, dict) else ''
    if not isinstance(o, dict) or env not in s['envs'] or env not in ctx().env_ids():
        COUNTS['not valid'] += 1
        return 400, origin
    now = time.time()
    day, hour = local(now)
    salt = day_salt(day)
    ip = client_ip(h)
    if not rate_ok(hashlib.sha256(f'{salt}|rate|{ip}'.encode()).hexdigest()[:16], now):
        COUNTS['too many'] += 1
        return 429, origin
    vh = int(hashlib.sha256(f'{salt}|{env}|{ip}|{ua}'.encode()).hexdigest()[:15], 16)
    t = o.get('t')
    if t == 'p':
        ok = pageview(h, o, env, vh, ua, now, day, hour, own_hosts(allowed))
    elif t == 'l':
        ok = leave(o, vh, now, day)
    elif t == 'e':
        ok = event(o, env, vh, ua, now, day, hour)
    else:
        ok = False
    if not ok:
        COUNTS['not valid'] += 1
        return 400, origin
    return 204, origin


def own_hosts(allowed):
    """The site's own hosts: a link from one of its pages to another is not a source."""
    return {P.host_of(o) for o in allowed} - {''}


def base_row(rid, ts, day, hour, env, kind, vh, path, ua, width, lang):
    return {'id': rid, 'day': day, 'hour': hour, 'ts': int(ts), 'env': env, 'kind': kind, 'vh': vh, 'entry': 0, 'ex': 0, 'nf': 0,
            'path': path, 'name': '', 'dur': 0, 'scroll': 0, 'lcp': None, 'inp': None, 'cls': None, 'fcp': None, 'ttfb': None,
            'device': P.device(ua, width), 'browser': P.browser(ua), 'os': P.system(ua), 'screen': P.screen(width) if width else '',
            'lang': P.lang(lang)}


def pageview(h, o, env, vh, ua, now, day, hour, own):
    width = _int(o.get('w'), 1, 10000)
    pid = str(o.get('i') or '')[:12]
    if not width or not re.fullmatch(r'[a-z0-9]{4,12}', pid):
        return False
    path = P.clean_path(o.get('u'))
    qs = urllib.parse.parse_qs(str(o.get('q') or '').lstrip('?')[:2000], max_num_fields=60)    # only these four are kept
    utm = {k: (qs.get(k) or [''])[0][:100] for k in ('utm_source', 'utm_medium', 'utm_campaign', 'ref')}
    rid = new_id(now)
    row = base_row(rid, now, day, hour, env, 1, vh, path, ua, width, o.get('l'))
    row['nf'] = 1 if o.get('n') else 0
    with LOCK:
        st = VISITS.get(vh)
        if not st or now - st['last'] > VISIT_GAP or st['day'] != day or st['env'] != env:
            dims = P.source(str(o.get('r') or '')[:500], utm, own)
            dims.update({'utm_source': utm['utm_source'].strip().lower()[:64], 'utm_medium': utm['utm_medium'].strip().lower()[:64],
                         'utm_campaign': utm['utm_campaign'].strip().lower()[:64],
                         'country': header_country(h) or geo.from_zone(o.get('z')), 'ref': dims['ref'][:100]})
            st = VISITS[vh] = {'dims': dims, 'day': day, 'env': env, 'land': path, 'n': 0, 'seen': set()}
            row['entry'] = 1
        elif st.get('id'):
            change(st['id'], st['iday'], set_={'ex': 0})
        row.update(st['dims'])
        row['ex'] = 1
        st.update(last=now, id=rid, iday=day, path=path, n=st.get('n', 0) + 1)
        if len(st.setdefault('seen', set())) < 60:
            st['seen'].add(path)
        PAGES[(vh, pid)] = (rid, day)
        while len(PAGES) > 200000:
            PAGES.popitem(last=False)
    enqueue(row)
    return True


def leave(o, vh, now, day):
    pid = str(o.get('i') or '')[:12]
    with LOCK:
        hit = PAGES.get((vh, pid))
        st = VISITS.get(vh)
        if st and st['day'] == day:
            st['last'] = now
    if not hit:
        return True                              # a page view from before a restart: nothing to add to
    mx = {}
    d = _int(o.get('d'), 0, 86400000)                     # milliseconds the page was on screen
    if d is not None:
        mx['dur'] = min(round(d / 1000), MAX_DUR)
    sc = _int(o.get('s'), 0, 10 ** 6)
    if sc is not None:
        mx['scroll'] = min(sc, 100)
    for m, top in VITAL_LIMITS.items():
        v = _int(o.get(m), 1, top)                          # 0 or missing: not measured on this page view
        if v is not None:
            mx[m] = v
    try:
        c = float(o.get('cls'))
        if 0 <= c <= 10:
            mx['cls'] = int(round(c * 1000))
    except (TypeError, ValueError):
        pass
    if mx:
        change(hit[0], hit[1], max_=mx)
    return True


def event(o, env, vh, ua, now, day, hour):
    kind = {'c': 2, 'o': 3, 'd': 4, 'f': 5}.get(o.get('k'))
    if not kind:
        return False
    name = P.clean_link(o.get('x')) if kind in (3, 4) else P.clean_name(o.get('x'))
    if not name:
        return False
    row = base_row(new_id(now), now, day, hour, env, kind, vh, P.clean_path(o.get('u')), ua, 0, '')
    row['name'] = name[:190]
    with LOCK:
        st = VISITS.get(vh)
        if st and st['day'] == day:
            row.update(st['dims'])
            st['last'] = now
        else:
            row.update({'channel': 'direct', 'source': '', 'ref': '', 'utm_source': '', 'utm_medium': '', 'utm_campaign': '', 'country': ''})
    enqueue(row)
    return True


def lead_source(h, page=''):
    """For features/forms.py: where the person sending a form came from, read from the visit the counter is following
    (the same daily code from address and browser; nothing is kept on their device). None when there is no such visit:
    counting is off, they did not accept analytics, their browser asked not to be followed, they are signed in to the
    admin, or the visit started before counting. page: the form's page ('/contact' or the Referer)."""
    s = conf()
    if not s['enabled'] or (s['respectGpc'] and (h.headers.get('Sec-GPC') == '1' or h.headers.get('DNT') == '1')):
        return None
    page = str(page or '')
    path = ''
    if page.startswith('/'):
        path = P.clean_path(page[:300])
    elif urllib.parse.urlparse(page).path not in ('', '/'):
        path = P.clean_path(urllib.parse.urlparse(page).path[:300])
    now = time.time()
    day, _ = local(now)
    salt, ip, ua = day_salt(day), client_ip(h), h.headers.get('User-Agent') or ''
    best = None
    with LOCK:
        for env in s['envs']:
            st = VISITS.get(int(hashlib.sha256(f'{salt}|{env}|{ip}|{ua}'.encode()).hexdigest()[:15], 16))
            if not st or st['day'] != day or now - st.get('last', 0) > VISIT_GAP:
                continue
            if path and path not in st.get('seen', ()):      # the same address and browser, but not the visit that showed this form
                continue
            if not best or st['last'] > best['last']:
                best = st
        if not best:
            return None
        d = dict(best['dims'])
        return {'channel': d.get('channel') or 'direct', 'source': d.get('source') or '', 'ref': d.get('ref') or '',
                'utm_source': d.get('utm_source') or '', 'utm_medium': d.get('utm_medium') or '', 'utm_campaign': d.get('utm_campaign') or '',
                'landing': best.get('land') or '', 'page': path or best.get('path') or '', 'pages': int(best.get('n') or 0), 'env': best['env']}


def source_words(f):
    """A lead's 'from' for people: [[label, value]], the stored ids never shown."""
    if not f:
        return []
    camp = ' / '.join(x for x in (f.get('utm_campaign'), f.get('utm_source'), f.get('utm_medium')) if x)
    out = [['Channel', P.CHANNELS.get(f.get('channel'), f.get('channel') or '')], ['Source', f.get('source') or f.get('ref') or 'None (typed or bookmarked)'],
           ['Campaign', camp], ['Landing page', f.get('landing') or ''], ['Form page', f.get('page') or ''],
           ['Pages viewed before sending', str(f.get('pages') or '')]]
    return [x for x in out if x[1]]


PUBLIC = {('POST', COLLECT): collect}


# ================================================================ adding up days, deleting old ones

def state():
    return backend().get('stats/state') or {}


def rolled_through():
    return int(state().get('rolled') or 0)


def maintain(force=False):
    """Add up finished days (from 1 a.m. the day after), then delete what is older than the settings keep."""
    flush()
    e = engine()
    now_day, hour = local(time.time())
    target = now_day - 1 if hour >= 1 else now_day - 2
    done = rolled_through()
    if target > done:
        for day in sorted(e.raw_days(done + 1, target)):
            e.rollup(day)
        backend().put('stats/state', {**state(), 'rolled': target, 'rolledAt': ctx().stamp()})
        done = target
    s = conf()
    raw_before = min(now_day - max(1, int(s['rawDays'])) + 1, done + 1)
    roll_before = now_day - int(max(1, int(s['keepMonths'])) * 30.44)
    e.purge(raw_before, roll_before)


def wipe():
    flush()
    with LOCK:
        VISITS.clear(), PAGES.clear()
    engine().wipe()
    backend().put('stats/state', {'rolled': today() - 1, 'wiped': ctx().stamp()})


# ================================================================ answering the admin

def parse_query(q):
    """(from day, to day, env, filters) from ?from=YYYY-MM-DD&to=...&env=...&page=/about&country=DE"""
    t = today()
    preset = {'today': 1, 'yesterday': 1, '7d': 7, '30d': 30, '90d': 90, '12m': 365}.get(q.get('range') or '')
    if preset and not (q.get('range') == 'custom'):
        b = t - 1 if q['range'] == 'yesterday' else t
        a = b - preset + 1
    else:
        b = day_of(q.get('to')) if q.get('to') else t
        a = day_of(q.get('from')) if q.get('from') else (b or t) - 29
    if a is None or b is None:
        raise ValueError('Choose dates like 2026-03-31')
    b = min(b, t)
    a = max(min(a, b), b - 800)
    env = q.get('env') or ''
    if env and env not in ctx().env_ids():
        env = ''
    filters = [(k, q[k][:190]) for k in sorted(sdb.FILTER_COL) + sorted(sdb.EVENT_FILTERS) if q.get(k)]
    return a, b, env, filters


def detail_from():
    """The first day that still has details (page views and events), and whether older days have totals only."""
    b = engine().bounds()
    first = b.get('rawFirst') or today()
    return first, bool(b.get('rollFirst') and b['rollFirst'] < first)


def breakdown(dim, a, b, env, filters, limit=None):
    e = engine()
    if filters:
        return e.raw_breakdown(a, b, env, filters, dim, limit)
    r = rolled_through()
    wide = (limit * 4 + 100) if limit else None
    parts = []
    if a <= r:
        parts.append(e.roll_breakdown(a, min(b, r), env, dim, wide))
    if b > r:
        parts.append(e.raw_breakdown(max(a, r + 1), b, env, [], dim, wide))
    return sdb.merge(parts, limit)


def totals(a, b, env, filters):
    rows = breakdown('', a, b, env, filters)
    m = rows[0] if rows else {'visitors': 0, 'n': 0, 'visits': 0, 'bounces': 0, 'dur': 0}
    visits = m['visits']
    return {'visitors': m['visitors'], 'pageviews': m['n'], 'visits': visits,
            'viewsPerVisit': round(m['n'] / visits, 2) if visits else None,
            'bounceRate': round(m['bounces'] / visits, 4) if visits else None,
            'avgDuration': round(m['dur'] / visits) if visits else None}


def series(a, b, env, filters):
    e = engine()
    if a == b:
        if filters or a > rolled_through():
            rows = e.raw_series(a, b, env, filters, 'hour')
        else:
            rows = e.roll_breakdown(a, b, env, 'hour', None)
        by = {int(r['v']): r for r in rows}
        return 'hour', [{'key': f'{iso(a)}T{hh:02d}', 'label': f'{hh:02d}:00', 'visitors': by.get(hh, {}).get('visitors', 0),
                         'pageviews': by.get(hh, {}).get('n', 0), 'visits': by.get(hh, {}).get('visits', 0)} for hh in range(24)]
    r = rolled_through()
    rows = []
    if filters:
        rows = e.raw_series(a, b, env, filters, 'day')
    else:
        if a <= r:
            rows += e.roll_series(a, min(b, r), env)
        if b > r:
            rows += e.raw_series(max(a, r + 1), b, env, [], 'day')
    by = {int(x['v']): x for x in rows}
    days = [{'day': d, 'visitors': by.get(d, {}).get('visitors', 0), 'pageviews': by.get(d, {}).get('n', 0),
             'visits': by.get(d, {}).get('visits', 0)} for d in range(a, b + 1)]
    if b - a <= 92:
        return 'day', [{'key': iso(x['day']), 'label': iso(x['day']), 'visitors': x['visitors'], 'pageviews': x['pageviews'],
                        'visits': x['visits']} for x in days]
    weeks = collections.OrderedDict()
    for x in days:
        start = x['day'] - (EPOCH + datetime.timedelta(days=x['day'])).weekday()
        w = weeks.setdefault(start, {'key': iso(max(start, a)), 'label': iso(max(start, a)), 'visitors': 0, 'pageviews': 0, 'visits': 0})
        for k in ('visitors', 'pageviews', 'visits'):
            w[k] += x[k]
    return 'week', list(weeks.values())


def label(dim, v):
    if dim == 'country':
        return geo.name(v) if v else 'Unknown'
    if dim == 'channel':
        return P.CHANNELS.get(v, v or 'Unknown')
    if dim == 'device':
        return P.DEVICE_LABELS.get(v, v or 'Unknown')
    if dim == 'screen':
        return P.SCREEN_LABELS.get(v, v or 'Unknown')
    if dim == 'hour':
        return f'{int(v):02d}:00'
    if dim in ('source', 'ref'):
        return v or 'Direct'
    if dim in ('utm_source', 'utm_medium', 'utm_campaign'):
        return v or '(none)'
    return v if v not in (None, '') else '(none)'


def rows_out(dim, rows):
    out = []
    for r in rows:
        v = r['v']
        out.append({'v': v, 'label': label(dim, v), 'visitors': r['visitors'], 'n': r['n'], 'visits': r['visits'],
                    'bounceRate': round(r['bounces'] / r['visits'], 4) if r['visits'] else None,
                    'avgTime': round(r['dur'] / r['n']) if r['n'] else None})
    return out


def leads(a, b):
    """Form submissions kept in Leads (not spam) between two days, by page. Read from the forms' own records."""
    hit = STATE['leads']
    if not hit or time.time() - hit[0] > 60:
        items = []
        try:
            from features import forms
            for fid, f in forms.all_forms().items():
                for sub in forms.load_subs(fid):
                    if not sub.get('spam'):
                        items.append((str(sub.get('time') or '')[:10], P.clean_path(urllib.parse.urlparse(sub.get('page') or '').path or '/'), f.get('name') or fid,
                                      sub.get('from') if isinstance(sub.get('from'), dict) else None))
        except Exception:
            pass
        hit = STATE['leads'] = (time.time(), items)
    lo, hi = iso(a), iso(b)
    sel = [x for x in hit[1] if lo <= x[0] <= hi]
    by_page = collections.Counter(x[1] for x in sel)
    return {'count': len(sel), 'byPage': [{'v': k, 'n': n} for k, n in by_page.most_common(10)]}


CONV_DIMS = {'channel': ('channel', 'visitors'), 'source': ('source', 'visitors'), 'utm_campaign': ('utm_campaign', 'visitors'),
             'entry': ('landing', 'visits')}


def conversions(dim, a, b, env, limit=None):
    """Leads by where their visit came from (channel, source, campaign) or the page it started on, beside the visitors
    (visits for landing pages) from there: the rate is leads per visitor. Leads with no counted visit are told apart."""
    leads(a, b)
    lo, hi = iso(a), iso(b)
    key, per = CONV_DIMS[dim]
    sel = [x for x in STATE['leads'][1] if lo <= x[0] <= hi]
    # a lead known only from what the browser sent with the form ('partial') has no first page and no environment
    has = lambda f: bool(f) and not (f.get('partial') and dim == 'entry')
    known = [x[3] for x in sel if has(x[3]) and (not env or x[3].get('env') == env)]
    unknown = sum(1 for x in sel if not has(x[3])) if not env else 0
    n = collections.Counter(str(f.get(key) or '') for f in known)
    base = {r['v']: r for r in breakdown(dim, a, b, env, [], None)}
    rows = []
    for v, c in n.most_common():
        r = base.get(v) or {}
        vis = r.get(per) or 0
        rows.append({'v': v, 'label': label(dim, v), 'leads': c, per: vis,
                     'rate': round(c / vis, 4) if vis else None})
    return {'rows': rows[:limit] if limit else rows, 'more': bool(limit and len(rows) > limit), 'unknown': unknown, 'per': per,
            'total': len(known) + unknown}


def goals(a, b, env, filters, visitors):
    out = []
    for g in conf()['goals']:
        dim = 'page' if g['type'] == 'page' else 'event'
        if filters:
            rows = [r for r in engine().raw_breakdown(a, b, env, filters, dim, None) if r['v'] == g['value']]
        else:
            r_ = rolled_through()
            parts = []
            if a <= r_:
                parts.append(engine().roll_breakdown(a, min(b, r_), env, dim, None, val=g['value']))
            if b > r_:
                parts.append([r for r in engine().raw_breakdown(max(a, r_ + 1), b, env, [], dim, None) if r['v'] == g['value']])
            rows = sdb.merge(parts)
        conv = rows[0]['visitors'] if rows else 0
        out.append({**g, 'conversions': conv, 'rate': round(conv / visitors, 4) if visitors else None})
    return out


def realtime(env=''):
    cut = time.time() - 300
    with LOCK:
        live = [st for st in VISITS.values() if st.get('last', 0) >= cut and (not env or st['env'] == env)]
    pages = collections.Counter(st.get('path') or '/' for st in live)
    return {'visitors': len(live), 'pages': [{'v': p, 'visitors': n} for p, n in pages.most_common(10)]}


def installed():
    """Which environments' published pages carry the script, and whether visits have come in."""
    c = ctx()
    out = []
    for e in c.envs():
        if e['id'] not in conf()['envs']:
            continue
        try:
            home = (c.env_dir(e['id']) / 'index.html')
            live = home.exists() and 'data-cms-stats' in home.read_text(encoding='utf-8', errors='replace')
        except Exception:
            live = False
        out.append({'env': e['id'], 'name': e['name'], 'live': live})
    return out


def has_data():
    b = engine().bounds()
    return bool(b.get('rawFirst') or b.get('rollFirst'))


def summary(q):
    flush()
    a, b, env, filters = parse_query(q)
    span = b - a + 1
    pa, pb = a - span, a - 1
    cur, prev = totals(a, b, env, filters), totals(pa, pb, env, filters)
    bucket, ser = series(a, b, env, filters)
    _, pser = series(pa, pb, env, filters)
    notes = []
    first, older = detail_from()
    if filters and a < first and older:
        notes.append(f'Filtered figures start on {iso(first)}: details are kept for {conf()["rawDays"]} days.')
    ld, pld = (leads(a, b), leads(pa, pb)) if not filters else ({'count': None, 'byPage': []}, {'count': None})
    gl = goals(a, b, env, filters, cur['visitors'])
    pgl = goals(pa, pb, env, filters, prev['visitors'])
    for g, pg in zip(gl, pgl):
        g['prev'] = pg['conversions']
    s = conf()
    return {'range': {'from': iso(a), 'to': iso(b), 'days': span, 'prevFrom': iso(pa), 'prevTo': iso(pb), 'bucket': bucket, 'today': iso(today())},
            'env': env, 'filters': [{'dim': d, 'v': v, 'label': label(d, v)} for d, v in filters],
            'totals': cur, 'previous': prev, 'series': ser, 'prevSeries': pser,
            'leads': {**ld, 'prev': pld['count']}, 'goals': gl, 'realtime': realtime(env), 'notes': notes, 'detailFrom': iso(first),
            'setup': {'installed': installed(), 'hasData': has_data(), 'endpoint': endpoint(), 'mode': s['mode'], 'enabled': s['enabled'],
                      'hostedElsewhere': hosting()['elsewhere'], 'envs': s['envs']},
            'environments': [{'id': e['id'], 'name': e['name']} for e in ctx().envs() if e['id'] in s['envs']]}


def vitals(q):
    flush()
    a, b, env, filters = parse_query(q)
    a = max(a, b - VITALS_DAYS + 1)            # like Google's field data: the last 28 days (and a year stays fast)
    e, r = engine(), rolled_through()
    rows = []
    if filters:
        rows = e.raw_vitals(a, b, env, filters)
    else:
        if a <= r:
            rows += e.roll_vitals(a, min(b, r), env)
        if b > r:
            rows += e.raw_vitals(max(a, r + 1), b, env, [])
    overall, per = collections.defaultdict(dict), collections.defaultdict(lambda: collections.defaultdict(dict))
    for m, path, bk, n in rows:
        overall[m][bk] = overall[m].get(bk, 0) + n
        per[path][m][bk] = per[path][m].get(bk, 0) + n

    def out(m, hist):
        v, n = sdb.p75(hist)
        if v is None:
            return None
        good, poor = THRESHOLDS[m]
        rating = 'good' if v <= good else 'poor' if v > poor else 'needs-improvement'
        dist = {'good': 0, 'needs-improvement': 0, 'poor': 0}
        for bk, k in hist.items():
            x = sdb.bucket_value(bk)
            dist['good' if x <= good else 'poor' if x > poor else 'needs-improvement'] += k
        value = round(v / 1000, 3) if m == 'cls' else round(v)
        return {'p75': value, 'n': n, 'rating': rating, 'dist': dist}

    rank = {'poor': 2, 'needs-improvement': 1, 'good': 0}
    pages = []
    for path, ms in per.items():
        item = {'v': path, 'metrics': {m: out(m, h) for m, h in ms.items()}}
        rated = [x for x in item['metrics'].values() if x]
        if not rated:
            continue
        item['n'] = max(x['n'] for x in rated)
        item['worst'] = max((x['rating'] for x in rated), key=rank.get)
        pages.append(item)
    pages.sort(key=lambda p: (-rank[p['worst']], -p['n']))          # the worst band first, the busiest pages of it first
    return {'from': iso(a), 'to': iso(b), 'overall': {m: out(m, overall[m]) for m in sdb.VITALS if overall.get(m)}, 'pages': pages[:int(q.get('limit') or 25)],
            'names': VITAL_NAMES, 'thresholds': {m: [t[0] / 1000, t[1] / 1000] if m == 'cls' else list(t) for m, t in THRESHOLDS.items()}}


DIM_OK = set(sdb.DIMS) - {''}


def api_summary(h, login):
    try:
        d = summary(h.query())
        d['setup']['address'] = address_state(h)
        h.json(d)
    except ValueError as e:
        h.fail(str(e))


def api_breakdown(h, login):
    q = h.query()
    dim = q.get('dim', '')
    if dim not in DIM_OK:
        return h.fail('Unknown table')
    try:
        flush()
        a, b, env, filters = parse_query(q)
        limit = max(1, min(int(q.get('limit') or 10), 1000))
        rows = breakdown(dim, a, b, env, filters, limit + 1)
    except ValueError as e:
        return h.fail(str(e))
    h.json({'dim': dim, 'rows': rows_out(dim, rows[:limit]), 'more': len(rows) > limit})


def api_conversions(h, login):
    q = h.query()
    dim = q.get('dim', '')
    if dim not in CONV_DIMS:
        return h.fail('Unknown table')
    try:
        flush()
        a, b, env, _ = parse_query(q)
        h.json({'dim': dim, **conversions(dim, a, b, env, max(1, min(int(q.get('limit') or 10), 1000)))})
    except ValueError as e:
        h.fail(str(e))


def api_vitals(h, login):
    try:
        h.json(vitals(h.query()))
    except ValueError as e:
        h.fail(str(e))


def api_realtime(h, login):
    h.json(realtime(h.query().get('env') or ''))


HEADERS = {'page': 'Page', 'entry': 'Entry page', 'exit': 'Exit page', 'notfound': 'Address not found', 'channel': 'Channel',
           'source': 'Source', 'ref': 'Referrer', 'utm_source': 'Campaign source', 'utm_medium': 'Campaign medium',
           'utm_campaign': 'Campaign', 'country': 'Country', 'device': 'Device', 'browser': 'Browser', 'os': 'System',
           'screen': 'Screen size', 'lang': 'Language', 'hour': 'Hour', 'event': 'Event', 'outbound': 'Outbound link',
           'download': 'Download', 'form': 'Form', 'vitals': 'Page'}


def safe_cell(v):
    """A spreadsheet must never run a cell as a formula."""
    if isinstance(v, (int, float)) or v is None:
        return '' if v is None else v
    v = str(v)
    return "'" + v if v[:1] in ('=', '+', '-', '@', '\t', '\r', '|', '%') else v


def api_export(h, login):
    q = h.query()
    dim = q.get('dim', '')
    conv = q.get('conv') == '1'
    if (conv and dim not in CONV_DIMS) or (not conv and dim not in DIM_OK and dim not in ('vitals', 'series')):
        return h.fail('Unknown table')
    try:
        flush()
        a, b, env, filters = parse_query(q)
    except ValueError as e:
        return h.fail(str(e))
    buf = io.StringIO()
    w = csv.writer(buf)
    if conv:
        c = conversions(dim, a, b, env)
        per = 'Visits' if c['per'] == 'visits' else 'Visitors'
        w.writerow([{'entry': 'Landing page'}.get(dim, HEADERS[dim]), 'Leads', per, 'Leads per ' + per.lower()[:-1]])
        for r in c['rows']:
            w.writerow([safe_cell(r['label']), r['leads'], r[c['per']], '' if r['rate'] is None else f'{r["rate"] * 100:.1f}%'])
        if c['unknown']:
            w.writerow(['No counted visit', c['unknown'], '', ''])
        dim = 'leads-by-' + {'entry': 'landing-page', 'utm_campaign': 'campaign'}.get(dim, dim)
    elif dim == 'series':
        _, ser = series(a, b, env, filters)
        w.writerow(['Date', 'Visitors', 'Page views', 'Visits'])
        for x in ser:
            w.writerow([safe_cell(x['key']), x['visitors'], x['pageviews'], x['visits']])
    elif dim == 'vitals':
        v = vitals({**q, 'limit': '1000'})
        w.writerow(['Page'] + [f'{m.upper()} p75' for m in sdb.VITALS] + ['Samples'])
        for p in v['pages']:
            w.writerow([safe_cell(p['v'])] + [(p['metrics'].get(m) or {}).get('p75', '') for m in sdb.VITALS] + [p['n']])
    else:
        rows = rows_out(dim, breakdown(dim, a, b, env, filters, 5000))
        extra = ['Code'] if dim in ('country', 'lang', 'channel', 'device', 'screen') else []
        w.writerow([HEADERS.get(dim, dim)] + extra + ['Visitors', 'Page views' if sdb.DIMS[dim][0] == 1 else 'Count', 'Visits', 'Bounce rate'])
        for r in rows:
            w.writerow([safe_cell(r['label'])] + ([safe_cell(r['v'])] if extra else []) + [r['visitors'], r['n'], r['visits'],
                       '' if r['bounceRate'] is None else f'{r["bounceRate"] * 100:.1f}%'])
    name = f'analytics-{dim}-{iso(a)}-to-{iso(b)}.csv'
    body = ('﻿' + buf.getvalue()).encode('utf-8')
    h.send(body, 'text/csv; charset=utf-8', headers=[('Content-Disposition', f'attachment; filename="{name}"')])


def api_settings_get(h, login):
    c = ctx()
    s = conf()
    try:
        from features import consent
        banner = consent.conf()['enabled']
    except Exception:
        banner = False
    h.json({'settings': s, 'environments': [{'id': e['id'], 'name': e['name']} for e in c.envs()], 'endpoint': endpoint(),
            'canManage': c.can(login, 'settings.manage'), 'canTools': c.can(login, 'analytics.manage'),
            'email': c.mailer.status()['configured'], 'banner': banner, 'collect': COLLECT,
            'notCounted': dict(COUNTS), 'since': datetime.datetime.fromtimestamp(STATE['started']).isoformat(timespec='seconds'),
            'detailFrom': iso(detail_from()[0]), 'rolledThrough': iso(rolled_through()) if rolled_through() else '',
            'backend': engine().name, 'address': address_state(h)})


def clean_settings(b, old):
    ids = set(ctx().env_ids())
    s = dict(old)
    if 'enabled' in b:
        s['enabled'] = bool(b['enabled'])
    if 'envs' in b:
        s['envs'] = [e for e in (b.get('envs') or []) if e in ids][:20]
    if 'mode' in b:
        s['mode'] = 'consent' if b['mode'] == 'consent' else 'cookieless'
    for k in ('respectGpc', 'ignoreAdmins'):
        if k in b:
            s[k] = bool(b[k])
    if 'endpoint' in b:
        e = str(b.get('endpoint') or '').strip().rstrip('/')
        if e and not re.fullmatch(r'https?://[^\s/"<>]+', e):
            raise ValueError('The address that receives visits is like https://cms.example.com (no path)')
        s['endpoint'] = e
    if 'allowedOrigins' in b:
        out = []
        for o in b.get('allowedOrigins') or []:
            o = origin_of(str(o).strip())
            if o and o not in out:
                out.append(o)
        s['allowedOrigins'] = out[:30]
    if 'rawDays' in b:
        s['rawDays'] = max(7, min(int(b['rawDays'] or 90), 730))
    if 'keepMonths' in b:
        s['keepMonths'] = max(1, min(int(b['keepMonths'] or 25), 120))
    if 'timezone' in b:
        name = str(b.get('timezone') or 'UTC').strip()[:64]
        try:
            import zoneinfo
            zoneinfo.ZoneInfo(name)
        except Exception:
            raise ValueError(f'"{name}" is not a time zone this server knows (try Europe/London or America/New_York)')
        s['timezone'] = name
    if 'goals' in b:
        goals_, seen = [], set()
        for g in (b.get('goals') or [])[:30]:
            t = 'event' if g.get('type') == 'event' else 'page'
            v = P.clean_path(g.get('value')) if t == 'page' else P.clean_name(g.get('value'))
            name = P.clean_name(g.get('name')) or v
            if not v or (t, v) in seen:
                continue
            seen.add((t, v))
            goals_.append({'id': str(g.get('id') or secrets.token_hex(4))[:12], 'name': name, 'type': t, 'value': v})
        s['goals'] = goals_
    if 'email' in b:
        em = b.get('email') or {}
        to = [x.strip() for x in (em.get('to') or []) if re.fullmatch(r'[^\s@<>"]{1,64}@[^\s@<>"]{1,190}\.[^\s@<>"]{2,24}', x.strip())]
        s['email'] = {'frequency': em.get('frequency') if em.get('frequency') in ('off', 'weekly', 'monthly') else 'off', 'to': to[:20]}
    return s


def api_settings_save(h, login):
    try:
        s = clean_settings(h.body_json(), conf())
    except (ValueError, TypeError) as e:
        return h.fail(str(e))
    kit.save_settings(KEY, s)
    ctx().store.log('saved', 'analytics', 'Changed the analytics settings')
    h.json({'settings': conf(), 'endpoint': endpoint(), 'address': address_state(h)})


def api_delete(h, login):
    if (h.body_json() or {}).get('confirm') != 'delete':
        return h.fail('Confirm with {"confirm": "delete"}')
    wipe()
    ctx().store.log('deleted', 'analytics', 'Deleted all analytics data')
    h.json({'ok': True})


def api_email(h, login):
    s = conf()
    if not ctx().mailer.status()['configured']:
        return h.fail('Email is not set up yet (Settings › Email).')
    if not s['email']['to']:
        return h.fail('Add someone to send the summary to, and save.')
    kind = s['email']['frequency'] if s['email']['frequency'] != 'off' else 'weekly'
    try:
        send_summary(kind, s['email']['to'])
    except Exception as e:
        return h.fail(f'The email could not be sent: {e}'[:300])
    h.json({'ok': True, 'to': s['email']['to']})


ROUTES = {
    ('GET', 'stats/summary'): ('analytics.view', api_summary),
    ('GET', 'stats/breakdown'): ('analytics.view', api_breakdown),
    ('GET', 'stats/vitals'): ('analytics.view', api_vitals),
    ('GET', 'stats/conversions'): ('analytics.view', api_conversions),
    ('GET', 'stats/realtime'): ('analytics.view', api_realtime),
    ('GET', 'stats/export'): ('analytics.view', api_export),
    ('GET', 'stats/settings'): ('analytics.view', api_settings_get),
    ('POST', 'stats/settings'): ('settings.manage', api_settings_save),
    ('POST', 'stats/delete'): ('settings.manage', api_delete),
    ('POST', 'stats/email'): ('settings.manage', api_email),
}


# ================================================================ the emailed summary

def _pct(cur, prev):
    if not prev:
        return ''
    ch = (cur - prev) / prev * 100
    return f' ({"+" if ch >= 0 else ""}{ch:.0f}%)'


def send_summary(kind, to):
    t = today()
    if kind == 'monthly':
        first = (EPOCH + datetime.timedelta(days=t)).replace(day=1)
        b = (first - EPOCH).days - 1
        a = (first.replace(day=1) - datetime.timedelta(days=1)).replace(day=1)
        a = (a - EPOCH).days
        title = f'{(EPOCH + datetime.timedelta(days=a)).strftime("%B %Y")}'
    else:
        b = t - (EPOCH + datetime.timedelta(days=t)).weekday() - 1           # last Sunday
        a = b - 6
        title = f'Week of {iso(a)}'
    q = {'from': iso(a), 'to': iso(b)}
    sm = summary(q)
    cur, prev = sm['totals'], sm['previous']
    pages_ = rows_out('page', breakdown('page', a, b, '', [], 5))
    sources = rows_out('source', breakdown('source', a, b, '', [], 5))
    site = ctx().settings().get('siteName') or 'Website'
    base = (ctx().config().get('publicUrl') or '').rstrip('/')
    link = f'{base}{apppath.APP}/analytics?from={iso(a)}&to={iso(b)}' if base else ''
    lines = [('Visitors', cur['visitors'], prev['visitors']), ('Page views', cur['pageviews'], prev['pageviews']),
             ('Visits', cur['visits'], prev['visits']), ('Leads', sm['leads']['count'] or 0, sm['leads']['prev'] or 0)]
    text = f'{site}: analytics, {title}\n\n' + '\n'.join(f'{k}: {v:,}{_pct(v, p)}' for k, v, p in lines)
    text += '\n\nTop pages:\n' + '\n'.join(f'  {r["label"]}: {r["visitors"]:,} visitors' for r in pages_)
    text += '\n\nTop sources:\n' + '\n'.join(f'  {r["label"]}: {r["visitors"]:,} visitors' for r in sources)
    if link:
        text += f'\n\nOpen analytics: {link}'
    row = 'padding:6px 16px 6px 0'
    html_ = (f'<div style="font-family:system-ui,sans-serif;color:#2A2D3A"><p style="color:#5E6272">{esc(site)} · analytics</p>'
             f'<h2 style="margin:0 0 12px;color:#3B4268">{esc(title)}</h2><table>'
             + ''.join(f'<tr><td style="{row}">{esc(k)}</td><td style="{row}"><b>{v:,}</b>{esc(_pct(v, p))}</td></tr>' for k, v, p in lines)
             + '</table><h3>Top pages</h3><ol>' + ''.join(f'<li>{esc(r["label"])}: {r["visitors"]:,} visitors</li>' for r in pages_)
             + '</ol><h3>Top sources</h3><ol>' + ''.join(f'<li>{esc(r["label"])}: {r["visitors"]:,} visitors</li>' for r in sources) + '</ol>'
             + (f'<p><a href="{esc(link)}">Open analytics</a></p>' if link else '') + '</div>')
    ctx().mailer.send(to, f'{site}: analytics, {title}', html_, text)
    return a, b


def mail_due():
    s = conf()['email']
    if s['frequency'] == 'off' or not s['to'] or not ctx().mailer.status()['configured']:
        return
    t = today()
    d = EPOCH + datetime.timedelta(days=t)
    _, hour = local(time.time())
    if hour < 8:
        return
    if s['frequency'] == 'weekly':
        key = f'week-{iso(t - d.weekday())}'
    else:
        key = f'month-{d.strftime("%Y-%m")}'
    st = state()
    if st.get('mailed') == key:
        return
    backend().put('stats/state', {**st, 'mailed': key})       # claimed first: never twice, even if sending fails
    try:
        send_summary(s['frequency'], s['to'])
    except Exception:
        sys.stderr.write(f'analytics summary email failed:\n{traceback.format_exc(limit=3)}\n')


# ================================================================ start, purge

def rebuild():
    """Visits going on when the server stopped, so they go on instead of counting twice."""
    now = time.time()
    day = today()
    try:
        rows = engine().recent(int(now - VISIT_GAP), day - 1)
    except Exception:
        return
    with LOCK:
        for r in rows:
            vh = int(r['vh'])
            st = VISITS.get(vh)
            if not st or st['day'] != int(r['day']):
                st = VISITS[vh] = {'dims': {k: r.get(k) or '' for k in sdb.VISIT_DIMS if k not in ('device', 'browser', 'os', 'screen', 'lang')},
                                   'day': int(r['day']), 'env': r['env'], 'land': '', 'n': 0, 'seen': set()}
            if int(r.get('kind') or 1) != 1:
                continue
            if int(r.get('entry') or 0):
                st['land'] = r['path']
            st['n'] += 1
            st['seen'].add(r['path'])
            st.update(last=int(r['ts']), id=int(r['id']), iday=int(r['day']), path=r['path'])


def loop():
    n = 0
    while True:
        time.sleep(1)
        n += 1
        flush()
        if n % 60 == 0:
            cut = time.time() - VISIT_GAP
            with LOCK:
                for k in [k for k, st in VISITS.items() if st.get('last', 0) < cut]:
                    VISITS.pop(k, None)
        if n % 600 == 5:
            try:
                maintain()
                mail_due()
            except Exception:
                sys.stderr.write(f'analytics maintenance failed:\n{traceback.format_exc(limit=3)}\n')


def on_start(c):
    kit.CTX['ctx'] = c
    try:
        engine()
        rebuild()
    except Exception:
        sys.stderr.write(f'analytics did not start its storage:\n{traceback.format_exc(limit=3)}\n')
    threading.Thread(target=loop, daemon=True, name='analytics').start()


def on_purge(c):
    try:
        wipe()
    except Exception:
        pass
