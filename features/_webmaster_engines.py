"""Bing Webmaster Tools, IndexNow and the search engine provider registry, for features/webmaster.py.

Bing Webmaster API, JSON protocol, API key (BING_WEBMASTER_API_KEY, saved encrypted; one key per Bing user):
    https://learn.microsoft.com/en-us/bingwebmaster/getting-access
    https://learn.microsoft.com/en-us/dotnet/api/microsoft.bing.webmaster.api.interfaces.iwebmasterapi?view=bing-webmaster-dotnet
    GET  …/json/GetUserSites, GetUrlSubmissionQuota?siteUrl=, GetFeeds?siteUrl=, GetCrawlStats?siteUrl=, GetRankAndTrafficStats?siteUrl=
    POST …/json/AddSite {siteUrl}, VerifySite {siteUrl}, SubmitFeed {siteUrl, feedUrl}, SubmitUrlBatch {siteUrl, urlList} (500 a call)
    Errors are HTTP 400 with {"ErrorCode": 3, "Message": "InvalidApiKey"}. BING_API_BASE (tests only) points at a stub.
IndexNow (https://www.indexnow.org/documentation): POST {host, key, keyLocation, urlList} (10,000 a request) to
    INDEXNOW_ENDPOINT or https://api.indexnow.org/indexnow. 200 OK, 202 accepted while the key is checked, 400 bad request,
    403 key not valid, 422 URLs not on the host, 429 too many requests. Added, updated and deleted URLs may all be sent.
    The key and its file /<key>.txt are features/seo.py's (seo/settings → indexnow); this module builds on them.
"""
import datetime
import os
import re
import secrets
import threading
import time
import urllib.parse

from features import _webmaster_net as net
from features import _webmaster_state as st
from features._webmaster_state import WMError

BING_SECRET = 'BING_WEBMASTER_API_KEY'
BING_BATCH = 500
INDEXNOW_BATCH = 10000
INDEXNOW_CODES = {200: 'Submitted', 202: 'Accepted: IndexNow is still checking the key file', 400: 'Bad request',
                  403: 'Key not valid: the key file was not found on the site, or does not match',
                  422: 'Addresses do not belong to the host, or the key does not match', 429: 'Too many requests.'}
RETRY_DELAYS = (1, 4, 16)          # × the base delay (60 s, or CMS_WEBMASTER_BACKOFF in tests): 1 min, 4 min, 16 min


def _addresses(n):
    return f'{n} address' if n == 1 else f'{n} addresses'


def _backoff():
    try:
        return float(os.environ.get('CMS_WEBMASTER_BACKOFF') or 60)
    except ValueError:
        return 60.0


# ================================================================ provider registry

PROVIDERS = {}


def register(pid, name, capabilities, status, connect=None, test=None, submit=None, manual_url='', note=''):
    """Add a search engine. capabilities: performance, inspection, sitemaps, url_submit, deletions, crawl_stats, manual.
    connect/test/submit are callables or None; a provider with none of them is a link only and says so."""
    PROVIDERS[pid] = {'id': pid, 'name': name, 'capabilities': list(capabilities), 'status': status, 'connect': connect,
                      'test': test, 'submit': submit, 'manualUrl': manual_url, 'note': note}


def providers_public():
    out = []
    for p in PROVIDERS.values():
        try:
            s = p['status']() if p['status'] else {}
        except Exception as e:
            s = {'error': str(e)[:200]}
        out.append({'id': p['id'], 'name': p['name'], 'capabilities': p['capabilities'], 'manualUrl': p['manualUrl'], 'note': p['note'],
                    'manualOnly': not (p['connect'] or p['test'] or p['submit']), 'status': s})
    return out


# ================================================================ IndexNow (on top of features/seo.py)

def _seo():
    from features import seo
    return seo


_taken = []          # (time, urls) each time seo.py takes the URL registry's queue (urls/indexnow) for its ping


def watch_url_queue():
    """seo.py's after_publish empties the URL registry's queue (old and new addresses of moved pages, removed pages) into
    its IndexNow ping and logs only how many it sent. Wrap its _url_queue() so the exact list it sent can be recorded.
    Behaviour is unchanged: the wrapper returns what the original returns."""
    try:
        seo = _seo()
    except Exception:
        return
    orig = getattr(seo, '_url_queue', None)
    if not callable(orig) or getattr(orig, 'wm_watch', False):
        return

    def _url_queue():
        got = orig()
        with st.lock:
            _taken.append((time.time(), list(got or [])))
            del _taken[:-20]
        return got
    _url_queue.wm_watch = True
    seo._url_queue = _url_queue


def _queue_taken(since):
    with st.lock:
        got = [u for t, us in _taken if t >= since for u in us]
        _taken[:] = [x for x in _taken if x[0] < since]
    return got


def indexnow_endpoint():
    return _seo()._endpoint()


def indexnow_conf():
    return _seo().conf()['indexnow']


def indexnow_key_location():
    k = indexnow_conf().get('key') or ''
    return f'{st.live_url()}/{k}.txt' if k and st.live_url() else ''


def indexnow_status():
    c = indexnow_conf()
    key = c.get('key') or ''
    s = st.state()['indexnow']
    published = bool(key) and (st.CTX.PUBLISHED / f'{key}.txt').is_file()
    return {'enabled': bool(c.get('enabled')), 'hasKey': bool(key), 'key': key, 'keyLocation': indexnow_key_location(),
            'keyFilePublished': published,
            'endpointHost': urllib.parse.urlparse(indexnow_endpoint()).netloc, 'liveIndexing': st.CTX.settings()['liveIndexing'],
            'siteUrl': st.live_url(), 'lastSuccess': s.get('lastSuccess', ''), 'lastError': s.get('lastError', ''),
            'lastSubmission': s.get('lastSubmission', ''), 'verified': s.get('verified'), 'verifiedAt': s.get('verifiedAt', ''),
            'covers': ['Bing', 'Yandex', 'Seznam', 'Naver', 'Yep'], 'batchMax': INDEXNOW_BATCH,
            'note': 'Google does not take part in IndexNow; it finds new pages through the sitemap and links.'}


def indexnow_key(action):
    """generate (only when there is none) or rotate. The new key file goes live with the next publish."""
    seo = _seo()
    with seo._lock:
        c = seo.conf()
        k = c['indexnow']
        if action == 'rotate' or not k.get('key'):
            k['key'] = secrets.token_hex(16)
            k['enabled'] = True
            seo.save_conf(c)
            st.update_state('indexnow', verified=None, verifiedAt='')
            st.CTX.store.log('indexnow key', 'seo:indexnow', 'Made a new IndexNow key' if action == 'rotate' else 'Made an IndexNow key')
        elif action == 'enable':
            k['enabled'] = True
            seo.save_conf(c)
    return indexnow_status()


def indexnow_enable(on):
    seo = _seo()
    with seo._lock:
        c = seo.conf()
        c['indexnow']['enabled'] = bool(on)
        if on and not c['indexnow'].get('key'):
            c['indexnow']['key'] = secrets.token_hex(16)
        seo.save_conf(c)
    return indexnow_status()


def verify_key_file():
    """Fetch https://<site>/<key>.txt from the internet (SSRF-safe) and compare it with the key."""
    key = indexnow_conf().get('key') or ''
    if not key:
        raise WMError('There is no IndexNow key yet. Make one first.', code='no_key')
    loc = indexnow_key_location()
    if not loc:
        raise WMError('Set the site address in Settings first.', code='no_site_url')
    out = {'url': loc, 'key': key, 'ok': False, 'publishedHere': (st.CTX.PUBLISHED / f'{key}.txt').is_file()}
    try:
        r = net.safe_fetch(loc, max_bytes=4096, timeout=8)
    except net.FetchError as e:
        out['message'] = str(e)
        st.update_state('indexnow', verified=False, verifiedAt=st.CTX.stamp())
        return out
    body = r['body'].decode('utf-8', 'replace').strip()
    out.update({'status': r['status'], 'redirects': r['redirects'], 'contentType': r['contentType']})
    if r['status'] != 200:
        out['message'] = f'The site answered {r["status"]} for the key file.' + ('' if out['publishedHere'] else ' Publish the site to put it live.')
    elif body != key:
        out['message'] = 'The file is there but holds something else (an old key?). Publish the site to put the current key live.'
    else:
        out['ok'] = True
        out['message'] = 'The key file is live and matches.' + (' It is reached through a redirect.' if r['redirects'] else '')
    st.update_state('indexnow', verified=out['ok'], verifiedAt=st.CTX.stamp())
    return out


def _indexnow_post(urls, key):
    base = st.live_url()
    host = urllib.parse.urlsplit(base).hostname or ''
    body = {'host': host, 'key': key, 'keyLocation': f'{base}/{key}.txt', 'urlList': urls}
    try:
        status, _, _ = net.call_json('POST', indexnow_endpoint(), body=body, timeout=20)
        return status, None, {}
    except net.ApiError as e:
        return e.status, str(e), e.headers


def indexnow_submit(urls, trigger='manual', by='', retry_of='', attempt=0):
    """Send URLs of this site to IndexNow, 10,000 a request. 429 and 5xx are tried again later with backoff."""
    c = indexnow_conf()
    if not c.get('enabled') or not c.get('key'):
        raise WMError('Turn IndexNow on first (it makes a key).', code='indexnow_off')
    if not st.live_url():
        raise WMError('Set the site address in Settings first.', code='no_site_url')
    if not st.CTX.settings()['liveIndexing']:
        raise WMError('Search engines are asked to stay away from this site (Settings → Search engines). Nothing was sent.', code='noindex')
    host = urllib.parse.urlsplit(st.live_url()).hostname
    clean = list(dict.fromkeys(u for u in urls if urllib.parse.urlsplit(u).hostname == host))
    if not clean:
        raise WMError('None of these addresses are on the site’s own address.')
    entries = []
    for i in range(0, len(clean), INDEXNOW_BATCH):
        part = clean[i:i + INDEXNOW_BATCH]
        status, err, headers = _indexnow_post(part, c['key'])
        ok = status in (200, 202)
        msg = INDEXNOW_CODES.get(status) or (f'Could not reach IndexNow: {err}' if not status else f'IndexNow answered {status}: {err or ""}')
        retry = (status == 429 or status >= 500 or status == 0) and attempt < len(RETRY_DELAYS)
        if retry:
            delay = net.retry_after(headers, RETRY_DELAYS[attempt] * _backoff())
            msg += f' Trying again in {int(delay) if delay >= 1 else round(delay, 1)} s.'
        e = st.add_history('indexnow', 'urls', status, ok, msg, part, trigger=trigger, by=by, attempt=attempt + 1,
                           retryOf=retry_of, retrying=retry)
        entries.append(e)
        if ok:
            st.ok('indexnow', lastSubmission=st.CTX.stamp())
        else:
            st.bad('indexnow', msg)
        if retry:
            _schedule(lambda p=part, eid=retry_of or e['id'], a=attempt + 1: _retry(p, trigger, by, eid, a), delay)
    return entries


def _retry(urls, trigger, by, retry_of, attempt):
    try:
        entries = indexnow_submit(urls, trigger=trigger, by=by, retry_of=retry_of, attempt=attempt)
        if entries and all(x['ok'] for x in entries):
            st.notify('submission_completed', 'IndexNow accepted the pages on a later try', f'{_addresses(len(urls))}, attempt {attempt + 1}', '/admin/health/submit', email=True)
    except WMError:
        pass


def _schedule(fn, delay):
    t = threading.Timer(delay, fn)
    t.daemon = True
    t.start()


def after_publish(env, entry):
    """features/seo.py pings IndexNow first (its after_publish runs before ours, once, without retrying). Its result is
    recorded here with the real response code, and a 429 or 5xx is sent again with backoff. Production only."""
    if env != st.CTX.PROD:
        return
    since = time.time() - 300
    moved = _queue_taken(since)
    c = indexnow_conf()
    if not c.get('enabled'):
        return
    seo = _seo()
    try:
        site = seo.site_url()
    except Exception:
        site = st.live_url()
    if not site:
        return
    # The list seo.py sent, built the way it builds it: the published pages plus the registry's moved and removed
    # addresses on this host. If seo.py logs the list itself ('urlList' on its activity entry), that is used instead.
    own = urllib.parse.urlparse(site).netloc
    urls = sorted({seo.page_url(rel) for rel in entry.get('pages') or []} | {u for u in moved if urllib.parse.urlparse(u).netloc == own})[:INDEXNOW_BATCH]
    seen = set(st.state()['indexnow'].get('seenActivity') or [])
    rec = next((r for r in st.CTX.store.activity(5, target='seo:indexnow')
                if r.get('time', 0) >= since and r.get('id') not in seen and r.get('urls') is not None), None)
    if not rec:
        return
    st.update_state('indexnow', seenActivity=(list(seen) + [rec.get('id')])[-50:])
    if isinstance(rec.get('urlList'), list):
        urls = [str(u) for u in rec['urlList']][:INDEXNOW_BATCH]
    if not urls:
        return
    from_registry = sum(1 for u in urls if u in set(moved))
    status = rec.get('status') or 0
    ok = status in (200, 202) and not rec.get('error')
    msg = INDEXNOW_CODES.get(status) or f'IndexNow answered {status or "nothing"}: {rec.get("error") or ""}'
    retry = not ok and (status == 429 or status >= 500 or status == 0)
    if retry:
        msg += f' Trying again in {int(RETRY_DELAYS[0] * _backoff()) or 1} s.'
    e = st.add_history('indexnow', 'urls', status, ok, msg, urls, trigger='publish', by=entry.get('user', ''), attempt=1, retrying=retry,
                       publish=entry.get('id', ''), fromRegistry=from_registry)
    if ok:
        st.ok('indexnow', lastSubmission=st.CTX.stamp())
        st.notify('submission_completed', 'Search engines were told about the published pages', f'IndexNow accepted {_addresses(len(urls))}.', '/admin/health/submit', email=True)
    else:
        st.bad('indexnow', msg)
        if retry:
            _schedule(lambda: _retry(urls, 'publish', entry.get('user', ''), e['id'], 1), RETRY_DELAYS[0] * _backoff())


# ================================================================ Bing Webmaster Tools

def bing_base():
    return (os.environ.get('BING_API_BASE') or 'https://ssl.bing.com/webmaster/api.svc/json').rstrip('/')


def bing_key():
    return st.secret(BING_SECRET)


def bing_call(method, verb='GET', params=None, body=None):
    key = bing_key()
    if not key:
        raise WMError('Add a Bing Webmaster API key first.', 400, 'not_connected')
    q = urllib.parse.urlencode({**(params or {}), 'apikey': key})
    try:
        _, data, _ = net.call_json(verb, f'{bing_base()}/{method}?{q}', body=body, timeout=30)
    except net.ApiError as e:
        code = e.data.get('ErrorCode') if isinstance(e.data, dict) else None
        msg = e.data.get('Message') if isinstance(e.data, dict) else str(e)
        if code == 3 or msg == 'InvalidApiKey' or e.status == 401:
            was = st.state()['bing'].get('status')
            st.bad('bing', 'Bing did not accept the API key', status='invalid_key')
            if was != 'invalid_key':
                st.notify('integration_expired', 'Bing Webmaster Tools: the API key stopped working',
                          'Bing no longer accepts the saved key. Make a new one in Bing Webmaster Tools → Settings → API access.', '/admin/health/connections', email=True)
            raise WMError('Bing did not accept the API key. Make a new one in Bing Webmaster Tools → Settings → API access, then update it here.', 401, 'expired')
        if e.status == 429 or msg in ('ThrottleUser', 'ThrottleHost'):
            raise WMError('Bing’s limit for this key was reached. Try again later.', 429, 'quota')
        if msg in ('NotAuthorized', 'UserNotAuthorized'):
            raise WMError('This Bing account has not verified the site yet.', 403, 'not_verified')
        if e.status == 0:
            raise WMError('Bing could not be reached. Check the server’s internet connection.', 502, 'unreachable')
        st.bad('bing', f'{e.status}: {msg}')
        raise WMError(f'Bing answered {e.status}: {msg or "error"}', 502, 'bing_error')
    st.ok('bing', status='connected')
    return (data or {}).get('d') if isinstance(data, dict) else None


_DATE = re.compile(r'/Date\((-?\d+)([+-]\d{4})?\)/')


def bing_date(v):
    m = _DATE.match(str(v or ''))
    if not m:
        return str(v or '')[:25]
    return datetime.datetime.fromtimestamp(int(m.group(1)) / 1000, datetime.timezone.utc).strftime('%Y-%m-%d')


def bing_site_url():
    """The Bing site for this install: the one chosen, else the live address."""
    chosen = st.settings()['bing'].get('siteUrl')
    if chosen and st.belongs_to_site(chosen):
        return chosen
    return (st.live_url() + '/') if st.live_url() else ''


def bing_sites():
    out = []
    for s in bing_call('GetUserSites') or []:
        url = s.get('Url', '')
        out.append({'url': url, 'verified': bool(s.get('IsVerified')), 'thisSite': st.belongs_to_site(url),
                    'authCode': s.get('AuthenticationCode', '') if st.belongs_to_site(url) else ''})
    return out


def _same_site(a, b):
    return a.rstrip('/').lower() == b.rstrip('/').lower()


def bing_overview():
    site = bing_site_url()
    if not site:
        raise WMError('Set the site address in Settings first.', code='no_site_url')
    sites = bing_sites()
    mine = next((s for s in sites if _same_site(s['url'], site)), None) or next((s for s in sites if s['thisSite']), None)
    out = {'siteUrl': mine['url'] if mine else site, 'added': bool(mine), 'verified': bool(mine and mine['verified']),
           'otherSites': len([s for s in sites if not s['thisSite']]), 'quota': None, 'feeds': [], 'crawl': [], 'traffic': []}
    if mine and mine['verified']:
        out['quota'] = bing_quota(out['siteUrl'])
        out['feeds'] = [{'url': f.get('Url', ''), 'status': f.get('Status', ''), 'type': f.get('Type', ''), 'urlCount': f.get('UrlCount'),
                         'submitted': bing_date(f.get('Submitted')), 'lastCrawled': bing_date(f.get('LastCrawled'))}
                        for f in bing_call('GetFeeds', params={'siteUrl': out['siteUrl']}) or []]
        crawl = bing_call('GetCrawlStats', params={'siteUrl': out['siteUrl']}) or []
        out['crawl'] = sorted([{'date': bing_date(c.get('Date')), 'inIndex': c.get('InIndex'), 'crawled': c.get('CrawledPages'),
                                'errors': c.get('CrawlErrors'), 'code4xx': c.get('Code4xx'), 'code5xx': c.get('Code5xx'),
                                'blockedByRobots': c.get('BlockedByRobotsTxt'), 'inLinks': c.get('InLinks')} for c in crawl],
                              key=lambda r: r['date'])
        traffic = bing_call('GetRankAndTrafficStats', params={'siteUrl': out['siteUrl']}) or []
        out['traffic'] = sorted([{'date': bing_date(t.get('Date')), 'clicks': t.get('Clicks'), 'impressions': t.get('Impressions')}
                                 for t in traffic], key=lambda r: r['date'])
    elif mine:
        out['authCode'] = mine['authCode']
        out['metaPlaced'] = bool(mine['authCode']) and _seo().conf()['site'].get('bing') == mine['authCode']
    st.update_state('bing', siteUrl=out['siteUrl'], verified=out['verified'])
    return out


def bing_quota(site):
    q = bing_call('GetUrlSubmissionQuota', params={'siteUrl': site}) or {}
    return {'daily': q.get('DailyQuota'), 'monthly': q.get('MonthlyQuota')}


def bing_add_site(login):
    """AddSite, then put Bing's verification code in the site's head (Search & AI → Site-wide → Bing) for the next publish."""
    site = bing_site_url()
    if not site:
        raise WMError('Set the site address in Settings first.', code='no_site_url')
    bing_call('AddSite', 'POST', body={'siteUrl': site})
    sites = bing_sites()
    mine = next((s for s in sites if _same_site(s['url'], site)), None)
    placed = False
    if mine and mine['authCode'] and not mine['verified']:
        seo = _seo()
        with seo._lock:
            c = seo.conf()
            if c['site'].get('bing') != mine['authCode']:
                c['site']['bing'] = mine['authCode']
                seo.save_conf(c)
            placed = True
    s = st.settings()
    s['bing']['siteUrl'] = site
    st.save_settings(s, f'Bing site: {site}')
    return {'ok': True, 'siteUrl': site, 'verified': bool(mine and mine['verified']), 'metaPlaced': placed,
            'message': 'Added to Bing. Its verification tag is now in the site’s head: publish, then press Verify.' if placed and not (mine and mine['verified'])
            else 'The site is in Bing Webmaster Tools.'}


def bing_verify():
    site = bing_site_url()
    ok = bool(bing_call('VerifySite', 'POST', body={'siteUrl': site}))
    st.update_state('bing', verified=ok)
    return {'ok': ok, 'message': 'Bing verified the site.' if ok else 'Bing could not verify the site yet. Publish the site so the verification tag is live, then try again.'}


def bing_submit_sitemap(login, feed=''):
    site = bing_site_url()
    feed = feed or (st.live_url() + '/sitemap.xml')
    if not st.belongs_to_site(feed):
        raise WMError('The sitemap must be on this site’s own address')
    try:
        bing_call('SubmitFeed', 'POST', body={'siteUrl': site, 'feedUrl': feed})
    except WMError as e:
        st.add_history('bing', 'sitemap', e.status, False, str(e), [feed], by=login, target=feed)
        raise
    st.add_history('bing', 'sitemap', 200, True, 'Sitemap submitted to Bing. Bing reads it on its own schedule; this does not guarantee indexing.',
                   [feed], by=login, target=feed)
    st.update_state('bing', lastSubmission=st.CTX.stamp())
    return {'ok': True, 'feed': feed}


def bing_submit_urls(urls, login):
    site = bing_site_url()
    clean = list(dict.fromkeys(u for u in urls if st.belongs_to_site(u)))
    if not clean:
        raise WMError('None of these addresses are on this site.')
    quota = bing_quota(site)
    left = quota.get('daily')
    if left is not None and left <= 0:
        raise WMError('Bing’s URL submission quota for today is used up. IndexNow has no such daily quota.', 429, 'quota')
    send = clean[:min(BING_BATCH, left if left is not None else BING_BATCH)]
    try:
        bing_call('SubmitUrlBatch', 'POST', body={'siteUrl': site, 'urlList': send})
    except WMError as e:
        st.add_history('bing', 'urls', e.status, False, str(e), send, by=login)
        raise
    skipped = len(clean) - len(send)
    msg = f'Bing accepted {_addresses(len(send))} for crawling.' + (f' {skipped} were not sent: over today’s quota or the 500-a-batch limit.' if skipped else '')
    st.add_history('bing', 'urls', 200, True, msg, send, by=login)
    st.update_state('bing', lastSubmission=st.CTX.stamp())
    after = bing_quota(site)
    return {'ok': True, 'sent': len(send), 'skipped': skipped, 'quota': after, 'message': msg}


def bing_status():
    s = st.state()['bing']
    has = bool(bing_key())
    return {'configured': has, 'connected': has and s.get('status') != 'invalid_key', 'status': s.get('status') or ('connected' if has else 'not_connected'),
            'keyLast4': st.last4(BING_SECRET) if has else '', 'siteUrl': s.get('siteUrl') or bing_site_url(), 'verified': s.get('verified'),
            'lastSuccess': s.get('lastSuccess', ''), 'lastError': s.get('lastError', ''), 'lastSubmission': s.get('lastSubmission', '')}


def bing_test():
    sites = bing_sites()
    mine = [s for s in sites if s['thisSite']]
    return {'ok': True, 'message': f'Bing accepted the key. {len(sites)} site{"" if len(sites) == 1 else "s"} in this Bing account, {len(mine)} for this site'
            + (', verified.' if any(s['verified'] for s in mine) else '.' if not mine else ', not verified yet.')}


def bing_set_key(value, login):
    value = str(value or '').strip()
    if not re.fullmatch(r'[A-Za-z0-9]{16,128}', value):
        raise WMError('That does not look like a Bing Webmaster API key (letters and digits, from Settings → API access).')
    st.CTX.store.set_secret(BING_SECRET, value)
    st.update_state('bing', status='', lastError='')
    try:
        res = bing_test()
    except WMError as e:
        return {'ok': False, 'saved': True, 'message': str(e)}
    return {**res, 'saved': True}


def bing_remove(login):
    if BING_SECRET in st.CTX.store.secret_status():
        st.CTX.store.set_secret(BING_SECRET, None)
    st.update_state('bing', status='disconnected', lastError='')
    return {'ok': True}


# ================================================================ the registry's built-in providers

def _google_status():
    from features import _webmaster_google as g
    return g.status()


register('google', 'Google Search Console', ['performance', 'inspection', 'sitemaps'], _google_status,
         connect='oauth', test=lambda: __import__('features._webmaster_google', fromlist=['x']).test(),
         manual_url='https://search.google.com/search-console',
         note='Google finds new pages through the sitemap and links. Its Indexing API is only for job postings and livestreams, so it is not used.')
register('bing', 'Bing Webmaster Tools', ['sitemaps', 'url_submit', 'crawl_stats', 'traffic'], bing_status, connect='api_key', test=bing_test,
         submit=lambda urls, login: bing_submit_urls(urls, login), manual_url='https://www.bing.com/webmasters')
register('indexnow', 'IndexNow', ['url_submit', 'deletions'], indexnow_status, connect='key', test=verify_key_file,
         submit=lambda urls, login: indexnow_submit(urls, by=login), manual_url='https://www.indexnow.org/',
         note='One request tells Bing, Yandex, Seznam, Naver and Yep. Google does not take part.')
register('yandex', 'Yandex Webmaster', ['manual'], lambda: {'manualOnly': True}, manual_url='https://webmaster.yandex.com/',
         note='Manual link only: this CMS does not connect to Yandex Webmaster. New and changed pages already reach Yandex through IndexNow.')
register('naver', 'Naver Search Advisor', ['manual'], lambda: {'manualOnly': True}, manual_url='https://searchadvisor.naver.com/',
         note='Manual link only: this CMS does not connect to Naver Search Advisor. New and changed pages already reach Naver through IndexNow.')
