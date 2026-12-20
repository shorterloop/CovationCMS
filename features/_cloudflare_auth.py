"""Signing in to Cloudflare instead of pasting tokens: one sign-in for Cloudflare Pages and Cloudflare DNS (features/deploy.py).

Cloudflare is the OAuth 2.0 server; this CMS is an app ("OAuth client") that someone registers once in their own Cloudflare
account (Manage Account > OAuth clients) and whose ID and secret they enter here.

    authorize   https://dash.cloudflare.com/oauth2/auth     code flow, PKCE S256, state in a cookie and tied to the person
    token       https://dash.cloudflare.com/oauth2/token    code, then refresh_token: the refresh token changes each time
    revoke      https://dash.cloudflare.com/oauth2/revoke
    docs        https://developers.cloudflare.com/fundamentals/oauth/

The access token is used exactly as a pasted API token is. It is renewed here, by one thread at a time, while at least half of
its life or half an hour is left, so it outlives a long deploy.

Another site of this CMS (ee/sites) has no sign-in of its own: it asks the CMS that runs it, which answers only when its owner
shared the connection. 'deploy/cloudflare' holds what is not secret; the app's secret and the tokens are saved encrypted.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from features._deploy_http import UA, DeployError, request

CTX = None
SHARING = None                      # ee/sites/feature.py: a function that says whether this CMS runs several sites now
DASH, API = 'https://dash.cloudflare.com', 'https://api.cloudflare.com/client/v4'
CALLBACK = '/_connect/cloudflare'
KEY, APP_SECRET, TOKENS = 'deploy/cloudflare', 'CLOUDFLARE_APP_SECRET', 'CLOUDFLARE_SIGN_IN'
# The names are from GET /client/v4/oauth/scopes; offline_access is what gives a refresh token.
SCOPES = {'account-settings.read': 'Account Settings: Read', 'page.read': 'Pages: Read', 'page.write': 'Pages: Write',
          'zone.read': 'Zone: Read', 'dns.read': 'DNS: Read', 'dns.write': 'DNS: Write'}
NEEDED = ('account-settings.read', 'page.write', 'zone.read', 'dns.write')
AGAIN = 'Sign in to Cloudflare again in Settings › Hosting and domain.'
_pending = {}                       # state -> {login, verifier, until}
_lock = threading.RLock()


def test_base(name):
    return os.environ.get('CMS_DEPLOY_BASE_' + name) if os.environ.get('CMS_ALLOW_FILES') == '1' else None


def dash():
    return (test_base('CFAUTH') or DASH).rstrip('/')


def api_base():
    return (test_base('CLOUDFLARE') or API).rstrip('/')


# ---------------------------------------------------------------- what is kept

def saved():
    return CTX.store.get(KEY, {}) or {}


def save(note='', **changes):
    c = {**saved(), **changes}
    CTX.store.put(KEY, c, note)
    return c


def _tokens():
    try:
        return json.loads(CTX.store.secret(TOKENS) or '{}')
    except ValueError:
        return {}


def _keep(t, old=None):
    """Saved without an Activity entry: this happens every hour or so."""
    life = t.get('expires_in')
    life = int(life) if str(life or '').isdigit() else 3600
    row = {'access': t['access_token'], 'refresh': t.get('refresh_token') or (old or {}).get('refresh', ''), 'life': life, 'until': time.time() + life}
    CTX.store.backend.put_secret(TOKENS, {'value': CTX.store.encrypt(json.dumps(row)), 'last4': '', 'updated': time.time(), 'by': CTX.store.actor()})
    return row


# ---------------------------------------------------------------- talking to Cloudflare's sign-in

class Refused(DeployError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _form(path, fields, basic=None):
    h = {'User-Agent': UA, 'Accept': 'application/json', 'Content-Type': 'application/x-www-form-urlencoded'}
    if basic:
        pair = ':'.join(urllib.parse.quote(x, safe='') for x in basic)
        h['Authorization'] = 'Basic ' + base64.b64encode(pair.encode()).decode()
    req = urllib.request.Request(dash() + path, urllib.parse.urlencode(fields).encode(), h)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read()[:4000])
        except ValueError:
            d = {}
        d = d if isinstance(d, dict) else {}
        if e.code >= 500 or e.code == 429 or not d.get('error'):
            raise DeployError('Cloudflare\'s sign-in did not answer as expected. Try again in a moment.', e.code, retry=True)
        raise Refused(str(d['error']), str(d.get('error_description') or d['error'])[:300])
    except (OSError, ValueError):
        raise DeployError('Could not reach Cloudflare\'s sign-in. Try again in a moment.', retry=True)


def _ask(path, **fields):
    """As our app. Which way an app proves itself is chosen when it is registered, so both are tried."""
    cid, sec = saved().get('clientId', ''), CTX.store.secret(APP_SECRET) or ''
    try:
        return _form(path, {**fields, 'client_id': cid, 'client_secret': sec})
    except Refused as e:
        if e.code != 'invalid_client':
            raise
    try:
        return _form(path, fields, (cid, sec))
    except Refused as e:
        if e.code == 'invalid_client':
            raise Refused(e.code, 'Cloudflare does not know this client ID and secret. Check them under Manage Account › OAuth clients, and save them again.')
        raise


# ---------------------------------------------------------------- a token to work with

def own_token():
    with _lock:
        c, t = saved(), _tokens()
        if not c.get('connected'):
            raise DeployError('Not signed in to Cloudflare. ' + AGAIN)
        if not t.get('access'):
            raise DeployError('The saved Cloudflare sign-in cannot be opened. ' + AGAIN)
        left = t['until'] - time.time()
        if left > min(1800, t['life'] / 2):
            return t['access']
        try:
            if not t['refresh']:
                raise Refused('invalid_grant', '')
            return _keep(_ask('/oauth2/token', grant_type='refresh_token', refresh_token=t['refresh']), t)['access']
        except Refused as e:
            msg = ('Cloudflare ended the sign-in. ' if e.code == 'invalid_grant' else f'Cloudflare refused to renew the sign-in: {e}. ') + AGAIN
            if c.get('error') != msg:
                save(error=msg)
            if left > 60:
                return t['access']
            raise DeployError(msg)
        except DeployError:
            if left > 60:                              # not now: what we have still works
                return t['access']
            raise


def from_main():
    """This is another site of a CMS: the connection its owner shares, or {'shared': False}."""
    req = urllib.request.Request(CTX.PANEL_HOME + '/_sites/cloudflare', headers={'X-CMS-Panel': os.environ.get('CMS_PANEL_TOKEN', '')})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=45) as r:
            return json.loads(r.read())
    except (OSError, ValueError):
        return {'shared': False}


def for_site():
    """The other side of from_main()."""
    c = saved()
    out = {'shared': bool(c.get('connected') and c.get('shared')), 'name': CTX.settings().get('siteName', '')}
    if out['shared']:
        out['accounts'] = c.get('accounts') or []
        try:
            out['token'] = own_token()
        except DeployError as e:
            out['error'] = str(e)
        if test_base('CLOUDFLARE'):
            out['base'] = api_base()
    return out


def conn():
    """What the Cloudflare calls need: {'token'}. '_error' says why there is none; the calls then raise it."""
    if not CTX.PANEL_HOME:
        try:
            return {'token': own_token(), '_signIn': True}
        except DeployError as e:
            return {'token': '', '_signIn': True, '_error': str(e)}
    got = from_main()
    out = {'token': got.get('token', ''), '_signIn': True, '_shared': True}
    if not out['token']:
        out['_error'] = got.get('error') or 'The main site no longer shares its Cloudflare connection. Its owner can share it again, or paste a token here.'
    if got.get('base') and os.environ.get('CMS_ALLOW_FILES') == '1':
        out['_base'] = got['base']
    return out


def ready():
    """Is there a sign-in to use (it may have ended meanwhile)?"""
    return bool(from_main().get('shared')) if CTX.PANEL_HOME else bool(saved().get('connected'))


def accounts():
    return (from_main() if CTX.PANEL_HOME else saved()).get('accounts') or []


# ---------------------------------------------------------------- the screen

def redirect_uri(h):
    return h.base_url() + CALLBACK


def view(h=None):
    if CTX.PANEL_HOME:
        got = from_main()
        return {'mode': 'shared', 'connected': bool(got.get('shared')), 'accounts': got.get('accounts') or [], 'error': got.get('error', ''),
                'from': got.get('name', ''), 'main': f'{CTX.PANEL_URL}{CTX.PANEL_APP}/settings/domain'}
    c = saved()
    out = {k: c.get(k) for k in ('clientId', 'redirect', 'by', 'since')}
    out.update(mode='own', app=bool(c.get('clientId')) and bool(CTX.store.secret(APP_SECRET)), connected=bool(c.get('connected')),
               accounts=c.get('accounts') or [], error=c.get('error') or '', shared=bool(c.get('shared')), canShare=bool(SHARING and SHARING()),
               permissions=list(SCOPES.values()))
    if h:
        out['here'] = redirect_uri(h)
    return out


def save_app(h, login):
    b = h.body_json()
    cid, sec = str(b.get('clientId') or '').strip(), str(b.get('secret') or '').strip()
    if not cid or len(cid) > 200 or not cid.isascii() or any(x.isspace() for x in cid):
        raise ValueError('Enter the client ID')
    c = saved()
    if not sec and not (c.get('clientId') == cid and CTX.store.secret(APP_SECRET)):
        raise ValueError('Enter the client secret')
    if c.get('connected') and c.get('clientId') != cid:
        raise ValueError('Remove the Cloudflare connection first: it belongs to the app that is saved now.')
    if sec:
        CTX.store.set_secret(APP_SECRET, sec)
    save('Saved the Cloudflare app', clientId=cid, redirect=redirect_uri(h), error='')


def start(h, login):
    """The address to send the person to, and the cookie that ties the answer to this browser."""
    c = saved()
    if CTX.PANEL_HOME or not c.get('clientId') or not CTX.store.secret(APP_SECRET):
        raise ValueError('Enter the app\'s client ID and secret first')
    if c.get('redirect') != redirect_uri(h):
        raise ValueError(f'The app was registered for {c.get("redirect", "").removesuffix(CALLBACK)}. Open the CMS there to sign in, '
                         f'or add {redirect_uri(h)} as a redirect URL in Cloudflare and save the app again here.')
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    with _lock:
        for k in [k for k, v in _pending.items() if v['until'] < time.time()]:
            _pending.pop(k)
        _pending[state] = {'login': login, 'verifier': verifier, 'until': time.time() + 600}
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    q = {'response_type': 'code', 'client_id': c['clientId'], 'redirect_uri': c['redirect'], 'scope': ' '.join([*SCOPES, 'offline_access']),
         'state': state, 'code_challenge': challenge, 'code_challenge_method': 'S256'}
    cookie = f'cms_cf_state={state}; Path={CALLBACK}; HttpOnly; SameSite=Lax; Max-Age=600' + ('; Secure' if h.secure() else '')
    return dash() + '/oauth2/auth?' + urllib.parse.urlencode(q), cookie


def callback(h, done):
    """Cloudflare sends the person back. done(login) runs after a sign-in that worked."""
    h.is_app = True
    if CTX.PANEL_HOME or h.admin_off_here():
        return h.send('Not found', 'text/plain; charset=utf-8', 404)
    q, login = h.query(), h.user()
    state, cookie = q.get('state', ''), h.cookie('cms_cf_state') or ''
    with _lock:
        p = _pending.pop(state, None)
    back = lambda: h.redirect('/admin/settings/domain?cloudflare=1', [('Set-Cookie', f'cms_cf_state=; Path={CALLBACK}; Max-Age=0')])
    if not p or not login or p['login'] != login or p['until'] < time.time() or not hmac.compare_digest(state.encode(), cookie.encode()) \
            or not CTX.can(login, 'settings.manage'):
        return back()                                  # not a sign-in that this person started here: nothing is changed or said
    CTX.store.set_actor(login)
    try:
        finish(q, p, login)
        done(login)
    except DeployError as e:
        save(error=str(e))
    return back()


def finish(q, p, login):
    c = saved()
    if q.get('error'):
        if q['error'] == 'access_denied':
            raise DeployError('The sign-in was cancelled in Cloudflare. Nothing changed.')
        why = str(q.get('error_description') or q['error'])[:300]
        raise DeployError(f'Cloudflare did not allow it: {why}' + (f' Check that the app has these permissions: {", ".join(SCOPES.values())}.' if q['error'] == 'invalid_scope' else ''))
    t = _ask('/oauth2/token', grant_type='authorization_code', code=q.get('code', ''), redirect_uri=c['redirect'], code_verifier=p['verifier'])
    if not t.get('access_token'):
        raise DeployError('Cloudflare did not finish the sign-in. Try again.')
    given = str(t.get('scope') or '').split()
    lacks = [SCOPES[s] for s in NEEDED if given and s not in given]
    if lacks:
        raise DeployError(f'Cloudflare did not give these permissions: {", ".join(lacks)}. Add them to the app, then sign in again and leave them on.')
    r = request('GET', api_base() + '/accounts?per_page=50', {'Authorization': 'Bearer ' + t['access_token']}, retries=1, timeout=20)
    accts = [{'id': str(a.get('id', '')), 'name': str(a.get('name', ''))[:120]} for a in (r.get('result') or []) if a.get('id')]
    if not accts:
        raise DeployError('That sign-in gives access to no Cloudflare account. Sign in again and choose the account with your domain.')
    with _lock:
        _keep(t)
        save('Signed in to Cloudflare', connected=True, accounts=accts, error='', by=login, since=CTX.stamp())
    CTX.store.log('hosting', 'hosting:cloudflare', 'Signed in to Cloudflare')


def share(on):
    if not saved().get('connected') or CTX.PANEL_HOME:
        raise ValueError('Sign in to Cloudflare first')
    save('Changed who may use the Cloudflare connection', shared=bool(on))
    CTX.store.log('hosting', 'hosting:cloudflare', 'Other sites may ' + ('now' if on else 'no longer') + ' use the Cloudflare connection')


def sign_out():
    """Ends the sign-in, at Cloudflare too. The app stays saved, so signing in again is one click."""
    if CTX.PANEL_HOME:
        return
    with _lock:
        t = _tokens()
        if saved().get('connected') and (t.get('refresh') or t.get('access')):
            try:
                _ask('/oauth2/revoke', token=t.get('refresh') or t['access'])
            except DeployError:
                pass                                   # forgotten here all the same; Cloudflare lists it under Manage OAuth authorizations
        CTX.store.backend.put_secret(TOKENS, None)
        save('Signed out of Cloudflare', connected=False, accounts=[], error='', shared=False)
    CTX.store.log('hosting', 'hosting:cloudflare', 'Signed out of Cloudflare')
