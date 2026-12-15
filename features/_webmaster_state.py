"""What features/webmaster.py keeps, and the small helpers its parts share.

Store documents (never a secret in any of them):
    webmaster/settings     choices people make: the Search Console property, the Bing site, automatic IndexNow. Logged in Activity.
    webmaster/state        connection status: connected, expired or revoked, last success, last error, the Google account
                           and the scopes it granted. Updated often, so kept out of Activity.
    webmaster/history      every submission (IndexNow, Bing URL batches, sitemaps), newest first, with the real response codes.
    webmaster/psi          PageSpeed snapshots per page address, newest first, for trends.
    webmaster/inspections  the last URL Inspection result per page address.
Secrets (encrypted by store.set_secret, never sent to the browser, logged or emailed; shown as the last 4 characters):
    GSC_REFRESH_TOKEN, BING_WEBMASTER_API_KEY, PAGESPEED_API_KEY.
"""
import secrets
import threading
import time
import urllib.parse

CTX = None
lock = threading.RLock()
QUIET_KEYS = ('webmaster/state', 'webmaster/history', 'webmaster/psi', 'webmaster/inspections')
HISTORY_FULL = 50          # entries that keep every address they sent
HISTORY_MAX = 300


class WMError(Exception):
    """An error the admin shows as it is. code lets the screen offer the right next step."""

    def __init__(self, message, status=400, code=''):
        super().__init__(message)
        self.status, self.code = status, code


def store():
    return CTX.store


def get(key, default=None):
    v = CTX.store.get(key)
    return default if v is None else v


def settings():
    s = get('webmaster/settings', {}) or {}
    s.setdefault('google', {})
    s.setdefault('bing', {})
    s.setdefault('indexnow', {})
    s['indexnow'].setdefault('auto', True)
    return s


def save_settings(s, note=''):
    with lock:
        CTX.store.put('webmaster/settings', s, note)


def state():
    s = get('webmaster/state', {}) or {}
    for k in ('google', 'bing', 'indexnow', 'psi', 'ai'):
        s.setdefault(k, {})
    return s


def update_state(provider, **values):
    with lock:
        s = state()
        s[provider].update(values)
        CTX.store.put('webmaster/state', s)
        return s[provider]


def ok(provider, **extra):
    return update_state(provider, lastSuccess=CTX.stamp(), lastError='', **extra)


def bad(provider, message, **extra):
    return update_state(provider, lastError=str(message)[:300], lastErrorAt=CTX.stamp(), **extra)


def secret(name):
    return CTX.envfile.get(name)


def last4(name):
    st = CTX.store.secret_status().get(name) or {}
    if st:
        return st.get('last4') or ''
    import os
    v = os.environ.get(name, '').strip()
    return v[-4:] if len(v) > 8 else ''


# ---------------------------------------------------------------- the site this install runs

def live_url():
    return CTX.settings()['liveUrl'].rstrip('/')


def site_hosts():
    """Host names of this install's site: its address and custom domain, with and without www."""
    s = CTX.settings()
    hosts = set()
    for v in (s.get('liveUrl') or '', s.get('customDomain') or ''):
        h = urllib.parse.urlsplit(v if '://' in v else 'https://' + v).hostname if v else ''
        if h:
            h = h.lower()
            hosts |= {h, h[4:] if h.startswith('www.') else 'www.' + h}
    return hosts


def belongs_to_site(url):
    h = (urllib.parse.urlsplit(url).hostname or '').lower()
    return bool(h) and h in site_hosts()


def page_rows():
    """Every live page: its address (/about, never a file name) and full URL."""
    base = live_url()
    out = []
    for p in CTX.walk(CTX.SITE, CTX.PAGE_EXT):
        rel = CTX.rel_of(p)
        if p.name == '404.html' or CTX.shadowed_by_app(rel):
            continue
        addr = CTX.page_url(rel)
        out.append({'rel': rel, 'address': addr.rstrip('/') or '/', 'url': (base + addr) if base else ''})
    try:
        for rel in CTX.feature_pages():
            if rel.endswith(('.html', '.htm')) and not any(r['rel'] == rel for r in out) and not CTX.shadowed_by_app(rel):
                addr = CTX.page_url(rel)
                out.append({'rel': rel, 'address': addr.rstrip('/') or '/', 'url': (base + addr) if base else ''})
    except Exception:
        pass
    out.sort(key=lambda r: (r['address'] != '/', r['address']))
    return out


def url_for(page):
    """A page given as an address (/about), a file (about.html) or a full URL of this site -> its full live URL."""
    page = str(page or '').strip()
    if not page:
        raise WMError('Choose a page')
    base = live_url()
    if not base:
        raise WMError('Set the site address in Settings first: search engines need the live address.', code='no_site_url')
    if '://' in page:
        if not belongs_to_site(page):
            raise WMError('That address is not on this site')
        return page
    if page.endswith(('.html', '.htm')):
        return base + CTX.page_url(page.lstrip('/'))
    addr = '/' + page.strip('/')
    return base + (addr + '/' if addr != '/' else '/')


def address_of(url):
    """https://www.example.com/about/ -> /about"""
    p = urllib.parse.urlsplit(url).path or '/'
    return p.rstrip('/') or '/'


# ---------------------------------------------------------------- history of submissions

def add_history(provider, kind, status, ok_, message, urls=(), trigger='manual', by='', **extra):
    """One request to an engine. 'addresses' is every address actually sent (moved, removed and changed pages alike);
    the newest HISTORY_FULL entries keep the whole list, older ones keep the first 8 ('sample') and the count."""
    urls = list(urls)
    addresses = [address_of(u) for u in urls]
    entry = {'id': secrets.token_hex(6), 'time': CTX.stamp(), 'provider': provider, 'kind': kind, 'status': status,
             'ok': bool(ok_), 'message': str(message)[:300], 'count': len(urls), 'addresses': addresses,
             'sample': addresses[:8], 'trigger': trigger, 'by': by or CTX.store.actor(), **extra}
    with lock:
        h = get('webmaster/history', []) or []
        h.insert(0, entry)
        for old in h[HISTORY_FULL:]:
            old.pop('addresses', None)
        CTX.store.put('webmaster/history', h[:HISTORY_MAX])
    return entry


def update_history(eid, **values):
    with lock:
        h = get('webmaster/history', []) or []
        for e in h:
            if e.get('id') == eid:
                e.update(values)
                CTX.store.put('webmaster/history', h)
                return e
    return None


def history(provider=None, limit=100):
    h = get('webmaster/history', []) or []
    return [e for e in h if not provider or e.get('provider') == provider][:limit]


# ---------------------------------------------------------------- in-app notifications (the health core's notify())

def notify(kind, title, body='', link='', email=False):
    """The health centre's notification (features/health.py notify(); kinds submission_completed, integration_expired),
    when it is installed; always an Activity entry as well. email asks health to mail it when its email settings want it."""
    try:
        for m in CTX.features.modules:
            fn = getattr(m, 'notify', None)
            if m.__name__ == 'features.health' and callable(fn):
                fn(kind, title, body, link, email=email)
                break
    except Exception:
        pass
    try:
        CTX.store.log('webmaster', 'webmaster:' + kind, title + (f': {body}' if body else ''))
    except Exception:
        pass


def now():
    return time.time()
