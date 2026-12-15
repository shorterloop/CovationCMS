"""Google Search Console for features/webmaster.py: OAuth 2.0 web flow, properties, Search Analytics, sitemaps, URL Inspection.

OAuth: the CMS's own Google client (Settings → Sign-in; GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET) and the same redirect address
as Google sign-in, /api/auth/google/callback; server.py hands a callback whose state starts with "wm." to this module.
Incremental consent (include_granted_scopes): Connect asks for webmasters.readonly (read reports, inspect URLs);
"Allow sitemap submission" later asks for webmasters (full), which sitemaps.submit needs. The refresh token is saved
encrypted (GSC_REFRESH_TOKEN) and never leaves the server; access tokens live in memory only.

Documented endpoints used:
    https://accounts.google.com/o/oauth2/v2/auth, https://oauth2.googleapis.com/token, https://oauth2.googleapis.com/revoke
        https://developers.google.com/identity/protocols/oauth2/web-server
    GET  https://www.googleapis.com/webmasters/v3/sites                                         sites.list
    POST https://www.googleapis.com/webmasters/v3/sites/{siteUrl}/searchAnalytics/query         searchanalytics.query
    GET  https://www.googleapis.com/webmasters/v3/sites/{siteUrl}/sitemaps                      sitemaps.list
    PUT  https://www.googleapis.com/webmasters/v3/sites/{siteUrl}/sitemaps/{feedpath}           sitemaps.submit
    POST https://searchconsole.googleapis.com/v1/urlInspection/index:inspect                    urlInspection.index.inspect
        https://developers.google.com/webmaster-tools/v1/api_reference_index
The Indexing API is never used: Google allows it only for JobPosting and BroadcastEvent (livestream) pages.

GOOGLE_API_BASE (tests only) sends every one of these to a local stub instead.
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import base64
import datetime
import json
import os
import secrets
import time
import urllib.parse

from features import _webmaster_net as net
from features import _webmaster_state as st
from features._webmaster_state import WMError

SCOPE_READ = 'https://www.googleapis.com/auth/webmasters.readonly'
SCOPE_FULL = 'https://www.googleapis.com/auth/webmasters'
SECRET = 'GSC_REFRESH_TOKEN'
STATE_PREFIX = 'wm.'
MAX_DAYS = 16 * 30 + 6          # Search Console keeps about 16 months of data
DELAY_DAYS = 2                  # final data is usually 2-3 days behind
RANGES = {'7d': 7, '28d': 28, '3m': 90, '6m': 180, '12m': 365}
DIMENSIONS = ('date', 'page', 'query', 'country', 'device')
ROW_LIMIT = 1000                # rows per table asked for (the API allows up to 25,000 per request)
INSPECT_DAILY = 2000            # URL Inspection: 2,000 a day per property

_pending = {}                   # state -> {login, upgrade, next, expires}
_token = {}                     # access token in memory: {value, expires, scopes}
_cache = {}                     # (property, kind, args) -> (time, data)


def _base():
    return (os.environ.get('GOOGLE_API_BASE') or '').rstrip('/')


def auth_url():
    return (_base() + '/o/oauth2/v2/auth') if _base() else 'https://accounts.google.com/o/oauth2/v2/auth'


def token_url():
    return (_base() + '/token') if _base() else 'https://oauth2.googleapis.com/token'


def revoke_url():
    return (_base() + '/revoke') if _base() else 'https://oauth2.googleapis.com/revoke'


def wm_api():
    return (_base() + '/webmasters/v3') if _base() else 'https://www.googleapis.com/webmasters/v3'


def inspect_url():
    return (_base() + '/v1/urlInspection/index:inspect') if _base() else 'https://searchconsole.googleapis.com/v1/urlInspection/index:inspect'


def client():
    g = st.CTX.config()['google']
    return g.get('clientId') or '', g.get('clientSecret') or ''


def configured():
    cid, sec = client()
    return bool(cid and sec)


def connected():
    return bool(st.secret(SECRET))


def scopes():
    return st.state()['google'].get('scopes') or []


def can_submit_sitemaps():
    return SCOPE_FULL in scopes()


def redirect_uri(h):
    return h.base_url() + '/api/auth/google/callback'


# ---------------------------------------------------------------- OAuth web flow

def start(h, login, upgrade=False, nxt=''):
    if not configured():
        raise WMError('Google is not set up for this CMS yet. Add the OAuth client ID and secret in Settings → Sign-in first.', code='no_client')
    cid, _ = client()
    state = STATE_PREFIX + secrets.token_urlsafe(24)
    now = time.time()
    for k in [k for k, v in _pending.items() if v['expires'] < now]:
        _pending.pop(k, None)
    nxt = apppath.internal(nxt)                        # the tab to return to, as the browser had it
    nxt = nxt if isinstance(nxt, str) and nxt.startswith('/admin/health/') and '//' not in nxt else '/admin/health/connections'
    _pending[state] = {'login': login, 'upgrade': upgrade, 'next': nxt, 'expires': now + 600}
    scope = ['openid', 'email', SCOPE_FULL if upgrade else SCOPE_READ]
    params = {'client_id': cid, 'redirect_uri': redirect_uri(h), 'response_type': 'code', 'scope': ' '.join(scope),
              'access_type': 'offline', 'include_granted_scopes': 'true', 'prompt': 'consent', 'state': state}
    account = st.state()['google'].get('account')
    if account:
        params['login_hint'] = account
    cookie = f'cms_wm_state={state}; Path=/api/auth/google; HttpOnly; SameSite=Lax; Max-Age=600' + ('; Secure' if h.secure() else '')
    h.redirect(auth_url() + '?' + urllib.parse.urlencode(params), [('Set-Cookie', cookie)])


def callback(h):
    """GET /api/auth/google/callback with a state starting "wm.": Search Console connect, not sign-in."""
    q = h.query()
    state = q.get('state', '')
    pend = _pending.pop(state, None)
    cookie = h.cookie('cms_wm_state') or ''
    clear = 'cms_wm_state=; Path=/api/auth/google; Max-Age=0'
    login = h.user()
    nxt = (pend or {}).get('next') or '/admin/health/connections'

    def back(**params):
        return h.redirect(nxt + '?' + urllib.parse.urlencode(params), [('Set-Cookie', clear)])

    import hmac
    if not pend or not cookie or not hmac.compare_digest(cookie, state) or pend['expires'] < time.time():
        return back(google_error='The connection request expired or did not come from this browser. Try Connect again.')
    if not login or login != pend['login'] or not st.CTX.can(login, 'webmaster.connect'):
        return back(google_error='Sign in as the person who pressed Connect, then try again.')
    if q.get('error'):
        msg = 'Google access was not given.' if q['error'] == 'access_denied' else f'Google answered: {q["error"][:80]}'
        return back(google_error=msg)
    cid, sec = client()
    try:
        _, tok, _ = net.call_json('POST', token_url(), form={'code': q.get('code', ''), 'client_id': cid, 'client_secret': sec,
                                                            'redirect_uri': redirect_uri(h), 'grant_type': 'authorization_code'}, timeout=20)
    except net.ApiError as e:
        st.bad('google', f'Token exchange failed ({e.status}): {e}')
        return back(google_error='Google did not accept the connection. Check the client ID, secret and redirect address in Google Cloud.')
    tok = tok or {}
    granted = sorted(set((tok.get('scope') or '').split()))
    if SCOPE_READ not in granted and SCOPE_FULL not in granted:
        return back(google_error='Search Console access was not ticked on Google’s screen. Connect again and allow it.')
    refresh = tok.get('refresh_token')
    if refresh:
        st.CTX.store.set_secret(SECRET, refresh)
    elif not connected():
        return back(google_error='Google did not send a long-lived token. Remove the CMS’s access at myaccount.google.com/permissions, then connect again.')
    _token.update({'value': tok.get('access_token', ''), 'expires': time.time() + int(tok.get('expires_in') or 3000) - 60, 'scopes': granted})
    account = _email(tok.get('id_token', '')) or st.state()['google'].get('account', '')
    st.update_state('google', status='connected', scopes=granted, account=account, connectedAt=st.CTX.stamp(), connectedBy=login,
                    lastSuccess=st.CTX.stamp(), lastError='')
    _cache.clear()
    st.CTX.store.log('connected', 'webmaster:google', f'Connected Google Search Console ({account or "Google account"})'
                     + (' with sitemap submission' if SCOPE_FULL in granted else ', read-only'))
    return back(google='connected' if not pend['upgrade'] else 'upgraded')


def _email(id_token):
    try:
        payload = id_token.split('.')[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        return str(claims.get('email') or '')[:200] if claims.get('email_verified', True) else ''
    except Exception:
        return ''


def access_token():
    if _token.get('value') and _token.get('expires', 0) > time.time():
        return _token['value']
    refresh = st.secret(SECRET)
    if not refresh:
        raise WMError('Google Search Console is not connected.', 400, 'not_connected')
    cid, sec = client()
    try:
        _, tok, _ = net.call_json('POST', token_url(), form={'client_id': cid, 'client_secret': sec, 'refresh_token': refresh,
                                                            'grant_type': 'refresh_token'}, timeout=20)
    except net.ApiError as e:
        err = (e.data or {}).get('error') if isinstance(e.data, dict) else ''
        if err in ('invalid_grant', 'unauthorized_client', 'invalid_client') or e.status in (400, 401):
            was = st.state()['google'].get('status')
            st.bad('google', 'Google no longer accepts the saved access: it was revoked, expired or the client changed.', status='expired')
            if was != 'expired':
                st.notify('integration_expired', 'Google Search Console needs reconnecting',
                          'Google no longer accepts the saved access (revoked or expired). Connect it again.', '/admin/health/connections', email=True)
            raise WMError('Google no longer accepts the saved access (it was revoked or expired). Connect Search Console again.', 401, 'expired')
        raise WMError(f'Google’s sign-in service {e} ({e.status or "no answer"}). Try again in a minute.', 502, 'unreachable')
    tok = tok or {}
    granted = sorted(set((tok.get('scope') or '').split())) or scopes()
    _token.update({'value': tok.get('access_token', ''), 'expires': time.time() + int(tok.get('expires_in') or 3000) - 60, 'scopes': granted})
    if granted != scopes():
        st.update_state('google', scopes=granted)
    return _token['value']


def disconnect(login):
    """Revoke the token at Google and forget it here."""
    refresh = st.secret(SECRET)
    revoked = None
    if refresh:
        try:
            net.call_json('POST', revoke_url(), form={'token': refresh}, timeout=15)
            revoked = True
        except net.ApiError as e:
            revoked = e.status == 400          # 400: Google already forgot it
    if SECRET in st.CTX.store.secret_status():
        st.CTX.store.set_secret(SECRET, None)
    _token.clear()
    _cache.clear()
    st.update_state('google', status='disconnected', scopes=[], account='', lastError='', disconnectedAt=st.CTX.stamp(), disconnectedBy=login)
    st.CTX.store.log('disconnected', 'webmaster:google', 'Disconnected Google Search Console' + ('' if revoked is not False else ' (Google could not be told; remove access at myaccount.google.com/permissions)'))
    return {'ok': True, 'revoked': revoked}


# ---------------------------------------------------------------- API calls

def api(method, url, body=None, timeout=30):
    for attempt in (0, 1):
        tok = access_token()
        try:
            _, data, _ = net.call_json(method, url, body=body, headers={'Authorization': 'Bearer ' + tok}, timeout=timeout)
            st.ok('google', status='connected')
            return data
        except net.ApiError as e:
            if e.status == 401 and attempt == 0:
                _token.clear()                      # expired access token: refresh once and try again
                continue
            raise _explain(e)
    raise WMError('Google did not accept the request.', 502)


def _explain(e):
    msg = str(e)
    if e.status == 401:
        was = st.state()['google'].get('status')
        st.bad('google', msg, status='expired')
        if was != 'expired':
            st.notify('integration_expired', 'Google Search Console needs reconnecting', 'Google refused the saved access.', '/admin/health/connections', email=True)
        return WMError('Google refused the saved access. Connect Search Console again.', 401, 'expired')
    if e.status == 403:
        st.bad('google', msg)
        if 'insufficient' in msg.lower() or 'scope' in msg.lower():
            return WMError('This needs the permission to submit sitemaps. Press “Allow sitemap submission” and approve it on Google’s screen.', 403, 'needs_full_scope')
        return WMError(f'Google says this account may not use this property: {msg}. Check that the property is verified and that this Google account is an owner or full user in Search Console.', 403, 'not_verified')
    if e.status == 429:
        st.bad('google', msg)
        return WMError('Google’s quota for Search Console was reached. Wait a few minutes (URL Inspection allows 2,000 checks a day per property).', 429, 'quota')
    if e.status == 404:
        return WMError(f'Google did not find this: {msg}', 404, 'not_found')
    if e.status == 0:
        return WMError('Google could not be reached. Check the server’s internet connection.', 502, 'unreachable')
    st.bad('google', msg)
    return WMError(f'Google answered {e.status}: {msg}', 502, 'google_error')


def _enc(v):
    return urllib.parse.quote(v, safe='')


def property_matches(site_url):
    """A property this install may use: one for its own domain (sc-domain:) or a URL prefix on its own host."""
    hosts = st.site_hosts()
    if not hosts:
        return False
    if site_url.startswith('sc-domain:'):
        d = site_url[len('sc-domain:'):].lower().strip('.')
        return any(h == d or h.endswith('.' + d) for h in hosts)
    h = (urllib.parse.urlsplit(site_url).hostname or '').lower()
    return h in hosts


def list_sites():
    data = api('GET', wm_api() + '/sites') or {}
    out = []
    for s in data.get('siteEntry') or []:
        url, level = s.get('siteUrl', ''), s.get('permissionLevel', '')
        out.append({'siteUrl': url, 'permissionLevel': level, 'verified': level in ('siteOwner', 'siteFullUser', 'siteRestrictedUser'),
                    'thisSite': property_matches(url),
                    'kind': 'Domain property' if url.startswith('sc-domain:') else 'URL-prefix property'})
    out.sort(key=lambda x: (not x['thisSite'], not x['verified'], x['siteUrl']))
    return out


def chosen_property():
    if not connected():
        raise WMError('Google Search Console is not connected.', 400, 'not_connected')
    p = st.settings()['google'].get('property') or ''
    if not p:
        raise WMError('Choose the Search Console property for this site first.', 400, 'no_property')
    if not property_matches(p):
        raise WMError('The chosen property is not for this site’s domain. Choose another one.', 400, 'no_property')
    return p


def set_property(site_url):
    sites = list_sites()
    row = next((s for s in sites if s['siteUrl'] == site_url), None)
    if not row:
        raise WMError('That property is not in this Google account.')
    if not row['thisSite']:
        raise WMError('That property is for another domain. Only properties for this site’s own domain can be used.')
    s = st.settings()
    s['google']['property'] = site_url
    s['google']['permissionLevel'] = row['permissionLevel']
    st.save_settings(s, f'Search Console property: {site_url}')
    _cache.clear()
    return row


# ---------------------------------------------------------------- Search Analytics

def date_range(rng, start='', end=''):
    today = datetime.date.today()
    last = today - datetime.timedelta(days=DELAY_DAYS)
    earliest = today - datetime.timedelta(days=MAX_DAYS)
    if rng == 'custom':
        try:
            a, b = datetime.date.fromisoformat(start), datetime.date.fromisoformat(end)
        except ValueError:
            raise WMError('Choose a start and an end date')
        if a > b:
            a, b = b, a
        clipped = a < earliest
        a, b = max(a, earliest), min(b, today)
        return a, b, clipped
    days = RANGES.get(rng, 28)
    a = max(last - datetime.timedelta(days=days - 1), earliest)
    return a, last, False


def query(prop, a, b, dimensions, row_limit=ROW_LIMIT, kind='web'):
    key = (prop, tuple(dimensions), a.isoformat(), b.isoformat(), row_limit, kind)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    body = {'startDate': a.isoformat(), 'endDate': b.isoformat(), 'dimensions': list(dimensions), 'type': kind,
            'rowLimit': max(1, min(int(row_limit), 25000)), 'dataState': 'final'}
    data = api('POST', f'{wm_api()}/sites/{_enc(prop)}/searchAnalytics/query', body) or {}
    rows = [{'keys': r.get('keys') or [], 'clicks': r.get('clicks', 0), 'impressions': r.get('impressions', 0),
             'ctr': r.get('ctr', 0), 'position': r.get('position', 0)} for r in data.get('rows') or []]
    _cache[key] = (time.time(), rows)
    return rows


def _row(r, dim):
    k = r['keys'][0] if r['keys'] else ''
    out = {'key': k, 'clicks': int(r['clicks']), 'impressions': int(r['impressions']), 'ctr': round(r['ctr'], 4), 'position': round(r['position'], 1)}
    if dim == 'page':
        out['address'] = st.address_of(k)
    return out


def performance(rng='28d', start='', end='', kind='web'):
    """Everything the performance screen shows, from five Search Analytics requests (one per dimension)."""
    prop = chosen_property()
    a, b, clipped = date_range(rng, start, end)
    by = {d: [_row(r, d) for r in query(prop, a, b, [d], 25000 if d == 'date' else ROW_LIMIT, kind)] for d in DIMENSIONS}
    series = sorted(by['date'], key=lambda r: r['key'])
    clicks = sum(r['clicks'] for r in series)
    impressions = sum(r['impressions'] for r in series)
    # Position averaged by impressions, as Search Console does for the property total.
    position = (sum(r['position'] * r['impressions'] for r in series) / impressions) if impressions else None
    totals = {'clicks': clicks, 'impressions': impressions, 'ctr': (clicks / impressions) if impressions else None,
              'position': round(position, 1) if position is not None else None}
    avg_ctr = totals['ctr'] or 0
    pages, queries = by['page'], by['query']
    low_ctr_threshold = max(avg_ctr / 2, 0.005)
    return {
        'property': prop, 'start': a.isoformat(), 'end': b.isoformat(), 'range': rng, 'type': kind, 'clipped': clipped,
        'totals': totals, 'series': series,
        'topPages': sorted(pages, key=lambda r: (-r['clicks'], -r['impressions']))[:50],
        'zeroClickPages': sorted([r for r in pages if r['clicks'] == 0 and r['impressions'] > 0], key=lambda r: -r['impressions'])[:50],
        'topQueries': sorted(queries, key=lambda r: (-r['clicks'], -r['impressions']))[:50],
        'lowCtrQueries': sorted([r for r in queries if r['impressions'] >= 100 and r['ctr'] < low_ctr_threshold and r['position'] <= 20],
                                key=lambda r: -r['impressions'])[:50],
        'lowCtrRule': {'minImpressions': 100, 'ctrBelow': round(low_ctr_threshold, 4)},
        'strikingQueries': sorted([r for r in queries if 5 <= r['position'] <= 20], key=lambda r: -r['impressions'])[:50],
        'countries': sorted(by['country'], key=lambda r: -r['clicks'])[:30],
        'devices': sorted(by['device'], key=lambda r: -r['clicks']),
        'rowsAsked': ROW_LIMIT, 'rowsReturned': {d: len(by[d]) for d in DIMENSIONS},
        'limits': limits(),
    }


def table(dim, rng='28d', start='', end='', kind='web'):
    if dim not in DIMENSIONS:
        raise WMError('Choose date, page, query, country or device')
    prop = chosen_property()
    a, b, clipped = date_range(rng, start, end)
    rows = [_row(r, dim) for r in query(prop, a, b, [dim], 25000 if dim == 'date' else ROW_LIMIT, kind)]
    return {'property': prop, 'dimension': dim, 'start': a.isoformat(), 'end': b.isoformat(), 'clipped': clipped, 'rows': rows}


def limits():
    return {'delayDays': DELAY_DAYS, 'months': 16, 'rowLimit': ROW_LIMIT, 'apiRowMax': 25000, 'inspectPerDay': INSPECT_DAILY,
            'notes': ['Search Console data is usually 2–3 days behind; the newest days are left out until they are final.',
                      'Google keeps about 16 months of data. Older dates cannot be asked for.',
                      f'Tables show the top {ROW_LIMIT:,} rows Google returns for each dimension.',
                      'Google hides rare and personal queries, so query rows add up to less than the totals.',
                      'Position is the average position of the site’s top result, weighted by impressions.']}


# ---------------------------------------------------------------- sitemaps

def sitemaps():
    prop = chosen_property()
    data = api('GET', f'{wm_api()}/sites/{_enc(prop)}/sitemaps') or {}
    out = []
    for s in data.get('sitemap') or []:
        contents = s.get('contents') or []
        out.append({'path': s.get('path', ''), 'lastSubmitted': s.get('lastSubmitted', ''), 'lastDownloaded': s.get('lastDownloaded', ''),
                    'isPending': bool(s.get('isPending')), 'isIndex': bool(s.get('isSitemapsIndex')), 'type': s.get('type', ''),
                    'warnings': int(s.get('warnings') or 0), 'errors': int(s.get('errors') or 0),
                    'submitted': sum(int(c.get('submitted') or 0) for c in contents)})
    return {'property': prop, 'sitemaps': out, 'canSubmit': can_submit_sitemaps(), 'default': st.live_url() + '/sitemap.xml' if st.live_url() else ''}


def submit_sitemap(path, login):
    prop = chosen_property()
    path = str(path or '').strip() or (st.live_url() + '/sitemap.xml')
    if not st.belongs_to_site(path) or not property_matches(prop):
        raise WMError('The sitemap must be on this site’s own address')
    if not can_submit_sitemaps():
        raise WMError('Submitting a sitemap needs one more permission. Press “Allow sitemap submission” and approve it on Google’s screen.', 403, 'needs_full_scope')
    try:
        api('PUT', f'{wm_api()}/sites/{_enc(prop)}/sitemaps/{_enc(path)}')
    except WMError as e:
        st.add_history('google', 'sitemap', e.status, False, str(e), [path], by=login, target=path)
        raise
    st.add_history('google', 'sitemap', 200, True, 'Sitemap submitted. Google reads it on its own schedule; this does not guarantee indexing.',
                   [path], by=login, target=path)
    st.update_state('google', lastSubmission=st.CTX.stamp())
    return {'ok': True, 'path': path}


# ---------------------------------------------------------------- URL Inspection

def inspect(page, login):
    prop = chosen_property()
    url = st.url_for(page)
    if not property_matches(prop) or not st.belongs_to_site(url):
        raise WMError('That address is not on this site')
    data = api('POST', inspect_url(), {'inspectionUrl': url, 'siteUrl': prop, 'languageCode': 'en'}) or {}
    res = data.get('inspectionResult') or {}
    ix = res.get('indexStatusResult') or {}
    out = {'url': url, 'address': st.address_of(url), 'time': st.CTX.stamp(), 'link': res.get('inspectionResultLink', ''),
           'verdict': ix.get('verdict', ''), 'coverageState': ix.get('coverageState', ''), 'indexingState': ix.get('indexingState', ''),
           'robotsTxtState': ix.get('robotsTxtState', ''), 'pageFetchState': ix.get('pageFetchState', ''),
           'lastCrawlTime': ix.get('lastCrawlTime', ''), 'crawledAs': ix.get('crawledAs', ''),
           'googleCanonical': ix.get('googleCanonical', ''), 'userCanonical': ix.get('userCanonical', ''),
           'sitemaps': ix.get('sitemap') or [], 'referringUrls': (ix.get('referringUrls') or [])[:10],
           'richResults': ((res.get('richResultsResult') or {}).get('verdict') or '')}
    out['indexed'] = out['verdict'] == 'PASS'
    with st.lock:
        allx = st.get('webmaster/inspections', {}) or {}
        allx[out['address']] = out
        if len(allx) > 500:
            for k in sorted(allx, key=lambda k: allx[k].get('time', ''))[:len(allx) - 500]:
                allx.pop(k, None)
        st.CTX.store.put('webmaster/inspections', allx)
    return out


def status():
    s = st.state()['google']
    return {'configured': configured(), 'connected': connected(), 'status': s.get('status') or ('connected' if connected() else 'not_connected'),
            'account': s.get('account', ''), 'scopes': s.get('scopes') or [], 'canSubmitSitemaps': can_submit_sitemaps(),
            'property': st.settings()['google'].get('property', ''), 'lastSuccess': s.get('lastSuccess', ''), 'lastError': s.get('lastError', ''),
            'lastSubmission': s.get('lastSubmission', ''), 'connectedAt': s.get('connectedAt', ''), 'connectedBy': s.get('connectedBy', ''),
            'tokenLast4': st.last4(SECRET) if connected() else ''}


def test():
    sites = list_sites()
    prop = st.settings()['google'].get('property', '')
    ours = [s for s in sites if s['thisSite']]
    msg = f'Connected. {len(sites)} propert{"y" if len(sites) == 1 else "ies"} in this Google account, {len(ours)} for this site.'
    if prop and not any(s['siteUrl'] == prop for s in sites):
        msg += ' The chosen property is no longer in this account.'
    return {'ok': True, 'message': msg}
