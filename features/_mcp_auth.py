"""Connections of AI apps (features/mcp.py): who connected what, what it may do, and the keys it signs in with.

The CMS is its own OAuth 2.1 authorization server. An app opens /_mcp/authorize, the person signs in to the admin and
chooses what the app may do there, and the app gets a key that acts as that person. An access token made in the admin
works the same way for programs that cannot open a browser.

    store 'mcp/connections/<id>'   one connection: the person, the app's name, its scopes, and SHA-256 hashes of its keys.
                                   No key is ever stored.

What a connection may do is never more than its person's role allows: every call goes through the admin's own
permission checks as that person. It stops working when the person is removed, changes their password, or disconnects it.
Codes live in memory for five minutes and work once. Registered apps are not stored at all: their client_id is the
registration itself, signed with the site's key, so strangers registering apps cannot fill the database.
"""
import base64
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import threading
import time
import urllib.parse

from features import _health_net as net

CTX = None
PREFIX = 'mcp/connections/'
SCOPES = ('read', 'write', 'code', 'publish', 'sites')      # read is always given
ACCESS_SECONDS = 3600
REFRESH_SECONDS = 60 * 86400                        # since the last use
CODE_SECONDS = 300
GRACE_SECONDS = 60                                  # a refresh token used twice within this: an answer got lost on the way
MAX_PER_USER = 50
TOKEN = re.compile(r'^cms_(at|rt|pat)_([0-9a-f]{16})_([A-Za-z0-9_-]{43})$')
LOOPBACK = ('127.0.0.1', 'localhost', '::1')
BAD_SCHEMES = {'javascript', 'data', 'vbscript', 'file', 'blob', 'about', 'view-source', 'filesystem', 'ftp', 'ws', 'wss', 'mailto', 'tel'}
_lock = threading.RLock()
SITES = None                                        # the other sites of this CMS (ee/sites/mcptools.py), when it can run several
_codes = {}                                         # sha256(code) -> what was allowed
UPLOAD_SECONDS = 900
_uploads = {}                                       # sha256(key) -> the upload it is for


class OAuthError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.status = code, status


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode()


def unb64(text):
    return base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def clean_name(text, fallback='An app'):
    return re.sub(r'\s+', ' ', re.sub(r'[\x00-\x1f\x7f<>]', ' ', str(text or ''))).strip()[:60] or fallback


# ---------------------------------------------------------------- what someone may allow

def allowed_scopes(login):
    """The scopes this person's role has any use for, so nobody is offered what they cannot do themselves."""
    perms = CTX.perms_of(login)
    out = ['read']
    if perms & {'pages.edit', 'pages.manage', 'blog.write', 'media.manage', 'seo.manage'}:
        out.append('write')
    if 'code.edit' in perms:
        out.append('code')
    if perms & {'publish', 'promote', 'blog.publish'}:
        out.append('publish')
    if SITES and SITES.on(login):
        out.append('sites')
    return out


def clean_scopes(scopes, login):
    asked = set(scopes if isinstance(scopes, (list, tuple)) else [])
    may = allowed_scopes(login)
    out = [s for s in SCOPES if s in may and (s in asked or s == 'read')]
    return out if 'write' in out else [s for s in out if s != 'code']      # code without write does nothing


# ---------------------------------------------------------------- apps

def _sign(payload):
    k = CTX.store._key()
    return b64(hmac.new(k if isinstance(k, bytes) else k.encode(), b'cms-mcp-client-v1.' + payload.encode(), hashlib.sha256).digest())


def check_redirect(uri):
    """A return address an app may use: https, this computer, or an app's own scheme (cursor://…). Else ValueError."""
    uri = str(uri or '')
    if len(uri) > 500 or re.search(r'[\s\x00-\x1f\x7f\\<>"]', uri):
        raise ValueError('That return address is not valid')
    u = urllib.parse.urlsplit(uri)
    if u.fragment or '#' in uri or u.username is not None or u.password is not None:
        raise ValueError('That return address is not valid')
    if u.scheme == 'https' and u.hostname:
        return uri
    if u.scheme == 'http' and u.hostname in LOOPBACK:
        return uri
    if u.scheme not in ('http', 'https') and u.scheme not in BAD_SCHEMES and re.fullmatch(r'[a-z][a-z0-9+.-]{1,60}', u.scheme or '') \
            and uri.startswith(u.scheme + ':/'):
        return uri
    raise ValueError('That return address is not allowed')


def register(body):
    """RFC 7591, without keeping anything: the client_id carries the registration and our signature over it."""
    uris = body.get('redirect_uris')
    if not isinstance(uris, list) or not 1 <= len(uris) <= 10:
        raise OAuthError('invalid_redirect_uri', 'Send 1 to 10 redirect_uris')
    try:
        uris = [check_redirect(x) for x in uris]
    except ValueError as e:
        raise OAuthError('invalid_redirect_uri', str(e))
    name = clean_name(body.get('client_name'))
    payload = b64(json.dumps({'n': name, 'r': uris}, separators=(',', ':'), ensure_ascii=False).encode('utf-8'))
    return {'client_id': f'app.{payload}.{_sign(payload)}', 'client_id_issued_at': int(time.time()), 'client_name': name,
            'redirect_uris': uris, 'grant_types': ['authorization_code', 'refresh_token'], 'response_types': ['code'],
            'token_endpoint_auth_method': 'none'}


_documents = {}                                     # client_id address -> (time, client)


def _document(cid):
    """A client ID metadata document: the client_id is the https address of a page describing the app."""
    u = urllib.parse.urlsplit(cid)
    if not u.hostname or u.path in ('', '/') or u.port not in (None, 443) or u.fragment or u.username is not None or len(cid) > 500:
        raise ValueError('The app did not say who it is in a way this site accepts')
    hit = _documents.get(cid)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    r = net.Fetcher({u.hostname}, (443,), max_bytes=64 * 1024).get(cid)
    try:
        if r.get('error') or r.get('status') != 200 or r.get('hops') or r.get('truncated'):
            raise ValueError
        doc = json.loads(r['body'])
        if doc['client_id'] != cid:
            raise ValueError
        client = {'id': cid, 'name': clean_name(doc.get('client_name'), u.hostname), 'redirects': [check_redirect(x) for x in doc['redirect_uris'][:20]],
                  'site': u.hostname}
    except (ValueError, KeyError, TypeError):
        raise ValueError(f'{u.hostname} did not answer with a valid description of the app')
    if len(_documents) > 200:
        _documents.clear()
    _documents[cid] = (time.time(), client)
    return client


def client(cid):
    cid = str(cid or '')
    if cid.startswith('https://'):
        return _document(cid)
    try:
        kind, payload, sig = cid.split('.')
        if kind != 'app' or not hmac.compare_digest(sig.encode(), _sign(payload).encode()):
            raise ValueError
        d = json.loads(unb64(payload))
        return {'id': cid, 'name': d['n'], 'redirects': d['r'], 'site': ''}
    except (ValueError, KeyError, TypeError):
        raise ValueError('This site does not know that app. Remove the connection in the app and add it again.')


def redirect_ok(registered, uri):
    if uri in registered:
        return True
    u = urllib.parse.urlsplit(uri)                  # an app on this computer picks a free port each time (RFC 8252)
    if u.scheme != 'http' or u.hostname not in LOOPBACK:
        return False
    bare = lambda x: (x.scheme, x.hostname, x.path, x.query)
    return any(bare(urllib.parse.urlsplit(r)) == bare(u) for r in registered)


# ---------------------------------------------------------------- asking, allowing, and the code

def check_request(q, endpoint):
    """The app's request, checked: its name and where the answer goes. ValueError says what is wrong, for the person."""
    c = client(q.get('client_id'))
    uri = str(q.get('redirect_uri') or '')
    if not uri and len(c['redirects']) == 1:
        uri = c['redirects'][0]
    check_redirect(uri)
    if not redirect_ok(c['redirects'], uri):
        raise ValueError('The app asked to send the answer to an address it did not register')
    if q.get('response_type') != 'code':
        raise ValueError('The app asked for something this site does not offer')
    if q.get('code_challenge_method') != 'S256' or not re.fullmatch(r'[A-Za-z0-9_-]{43}', str(q.get('code_challenge') or '')):
        raise ValueError('The app does not use the secure sign-in this site needs (PKCE)')
    if q.get('resource') and not same_resource(q['resource'], endpoint):
        raise ValueError('The app asked for access to another address than this site')
    u = urllib.parse.urlsplit(uri)
    local = u.hostname in LOOPBACK or u.scheme not in ('http', 'https')
    return {'client': c, 'redirect': uri, 'goesTo': 'this computer' if local else u.hostname, 'local': local}


def same_resource(a, endpoint):
    norm = lambda x: str(x).rstrip('/').lower()
    return norm(a) in (norm(endpoint), norm(endpoint.rsplit('/', 1)[0]))


def answer(uri, **params):
    u = urllib.parse.urlsplit(uri)
    extra = urllib.parse.urlencode({k: v for k, v in params.items() if v})
    return urllib.parse.urlunsplit(u._replace(query='&'.join(x for x in (u.query, extra) if x)))


def allow(q, req, login, scopes):
    code = secrets.token_urlsafe(32)
    with _lock:
        for k in [k for k, v in _codes.items() if v['until'] < time.time()]:
            _codes.pop(k)
        _codes[sha(code)] = {'until': time.time() + CODE_SECONDS, 'user': login, 'scopes': scopes, 'client': req['client'],
                             'redirect': req['redirect'], 'asked': bool(q.get('redirect_uri')), 'challenge': q['code_challenge'],
                             'goesTo': req['goesTo']}
    return code


def exchange(f, endpoint):
    """POST /_mcp/token"""
    if f.get('resource') and not same_resource(f['resource'], endpoint):
        raise OAuthError('invalid_target', 'These keys are only for ' + endpoint)
    if f.get('grant_type') == 'authorization_code':
        with _lock:
            c = _codes.pop(sha(str(f.get('code') or '')), None)          # one try, right or wrong
        if not c or c['until'] < time.time():
            raise OAuthError('invalid_grant', 'That code has expired or was used already')
        if f.get('client_id') != c['client']['id'] or (f.get('redirect_uri') != c['redirect'] and (c['asked'] or f.get('redirect_uri'))):
            raise OAuthError('invalid_grant', 'That code belongs to another request')
        verifier = str(f.get('code_verifier') or '')
        if not re.fullmatch(r'[A-Za-z0-9._~-]{43,128}', verifier) or \
                not hmac.compare_digest(b64(hashlib.sha256(verifier.encode()).digest()), c['challenge']):
            raise OAuthError('invalid_grant', 'The code verifier does not match')
        conn = create(c['user'], 'app', c['client']['name'], c['scopes'], client=c['client']['id'], goesTo=c['goesTo'])
        return _issue(conn)
    if f.get('grant_type') == 'refresh_token':
        return _refresh(f)
    raise OAuthError('unsupported_grant_type', 'Use authorization_code or refresh_token')


def _refresh(f):
    m = TOKEN.match(str(f.get('refresh_token') or ''))
    bad = OAuthError('invalid_grant', 'This connection has ended. Connect again.')
    if not m or m[1] != 'rt':
        raise bad
    with _lock:
        conn, h = load(m[2]), sha(f['refresh_token'])
        if not conn or not valid_person(conn) or f.get('client_id', conn.get('client')) != conn.get('client'):
            raise bad
        now_, cur, prev = time.time(), conn.get('refresh') or {}, conn.get('previous') or {}
        if hmac.compare_digest(h, cur.get('h', '')) and cur.get('until', 0) > now_:
            return _issue(conn)
        if hmac.compare_digest(h, prev.get('h', '')):
            if now_ - prev.get('at', 0) <= GRACE_SECONDS:
                return _issue(conn, keep_previous=True)
            end(conn, 'Disconnected {name}: an old key of it was used again, which can mean it was copied')
        raise bad


def _issue(conn, keep_previous=False):
    """New keys for a connection. The refresh key before stays good for a minute, in case the answer is lost."""
    now_ = time.time()
    at, rt = (f'cms_{k}_{conn["id"]}_{secrets.token_urlsafe(32)}' for k in ('at', 'rt'))
    with _lock:
        if conn.get('refresh') and not keep_previous:
            conn['previous'] = {'h': conn['refresh']['h'], 'at': now_}
        conn['refresh'] = {'h': sha(rt), 'until': now_ + REFRESH_SECONDS}
        conn['access'] = [x for x in conn.get('access') or [] if x['until'] > now_][-3:] + [{'h': sha(at), 'until': now_ + ACCESS_SECONDS}]
        save(conn)
    return {'access_token': at, 'token_type': 'Bearer', 'expires_in': ACCESS_SECONDS, 'refresh_token': rt, 'scope': ' '.join(conn['scopes'])}


def revoke(token):
    """RFC 7009: the app signs itself out."""
    m = TOKEN.match(str(token or ''))
    conn = load(m[2]) if m else None
    if conn and _holds(conn, m[1], sha(token)):
        end(conn, '{name} disconnected itself')


# ---------------------------------------------------------------- connections

def load(cid):
    return CTX.store.get(PREFIX + cid, None) if re.fullmatch(r'[0-9a-f]{16}', str(cid or '')) else None


def save(conn):
    CTX.store.put(PREFIX + conn['id'], conn)


def connections(login=None):
    out = [c for c in (CTX.store.get(k, None) for k in CTX.store.keys(PREFIX)) if c]
    return [c for c in out if login is None or c['user'] == login]


def create(login, kind, name, scopes, **extra):
    u = CTX.users().get(login)
    if not u:
        raise ValueError('That account is gone')
    with _lock:
        mine = connections(login)
        for c in mine:                                                    # keys that ran out make room
            if not alive(c):
                CTX.store.delete(PREFIX + c['id'])
        if sum(1 for c in mine if alive(c)) >= MAX_PER_USER:
            raise OAuthError('access_denied', f'{MAX_PER_USER} apps are connected already. Disconnect one first.')
        conn = {'id': secrets.token_hex(8), 'user': login, 'kind': kind, 'name': clean_name(name), 'scopes': scopes,
                'created': time.time(), 'used': 0, 'person': _person(u), **extra}
        save(conn)
    CTX.store.set_actor(login)
    CTX.store.log('connected', 'mcp:' + conn['id'], f'Connected {conn["name"]} ({", ".join(scopes)})' if kind == 'app'
                  else f'Made the access token {conn["name"]} ({", ".join(scopes)})')
    return conn


def personal_token(login, name, scopes, days):
    """An access token for a program without a browser. Shown once."""
    conn = create(login, 'token', name, scopes)
    token = f'cms_pat_{conn["id"]}_{secrets.token_urlsafe(32)}'
    conn['access'] = [{'h': sha(token), 'until': time.time() + days * 86400}]
    save(conn)
    return token, conn


def end(conn, why='Disconnected {name}'):
    with _lock:
        CTX.store.delete(PREFIX + conn['id'])
    if CTX.store.actor() == 'system':               # the app's own request: nobody is signed in on it
        CTX.store.set_actor(conn['user'])
    CTX.store.log('disconnected', 'mcp:' + conn['id'], why.format(name=conn['name']))


def _person(u):
    """Changes when the password does, or when the account is deleted and made again: the connection then ends."""
    return f'{u.get("created", "")}|{u.get("passwordChanged", "")}'


def valid_person(conn):
    u = CTX.users().get(conn['user'])
    return bool(u) and conn.get('person') == _person(u) and CTX.can(conn['user'], 'site.view')


def expires(conn):
    return (conn.get('refresh') or {}).get('until') or max((x['until'] for x in conn.get('access') or []), default=0)


def alive(conn):
    # a connection just made has no keys for a moment
    return valid_person(conn) and (expires(conn) > time.time() or (not conn.get('access') and time.time() - conn['created'] < 60))


def _holds(conn, kind, h):
    keys = [(conn.get('refresh') or {}).get('h', '')] if kind == 'rt' else [x['h'] for x in conn.get('access') or [] if x['until'] > time.time()]
    return any(hmac.compare_digest(h, k) for k in keys)


def authenticate(header):
    """The connection an Authorization header belongs to, or None."""
    kind, _, token = str(header or '').partition(' ')
    m = TOKEN.match(token.strip()) if kind.lower() == 'bearer' else None
    if not m or m[1] == 'rt':
        return None
    conn = load(m[2])
    if not conn or not _holds(conn, m[1], sha(token.strip())) or not valid_person(conn):
        return None
    if time.time() - (conn.get('used') or 0) > 300:
        with _lock:
            fresh = load(conn['id'])                # a refresh at the same moment must not lose its new keys
            if fresh:
                fresh['used'] = time.time()
                save(fresh)
    # what was allowed, within what the person's role allows today
    return {**conn, 'scopes': [s for s in conn['scopes'] if s in allowed_scopes(conn['user'])]}


def allow_upload(conn, name, args):
    """A key to send one file with, for a tool that takes it as data. Good for that tool with these arguments, once."""
    key = 'cms_up_' + secrets.token_urlsafe(32)
    with _lock:
        for k in [k for k, v in _uploads.items() if v['until'] < time.time()]:
            _uploads.pop(k)
        mine = [k for k, v in _uploads.items() if v['conn'] == conn['id']]
        for k in mine[:max(0, len(mine) - 19)]:
            _uploads.pop(k)
        _uploads[sha(key)] = {'until': time.time() + UPLOAD_SECONDS, 'conn': conn['id'], 'tool': name, 'args': args}
    return key


def take_upload(header):
    """(connection, what the key is for, give it back) or None. Given back when the file was refused, so it can be sent again."""
    kind, _, key = str(header or '').partition(' ')
    if kind.lower() != 'bearer':
        return None
    h = sha(key.strip())
    with _lock:
        up = _uploads.pop(h, None)
    conn = load(up['conn']) if up and up['until'] > time.time() else None
    if not conn or not alive(conn):
        return None

    def give_back():
        with _lock:
            _uploads[h] = up
    return {**conn, 'scopes': [s for s in conn['scopes'] if s in allowed_scopes(conn['user'])]}, up, give_back


def rename(old, new):
    with _lock:
        for c in connections(old):
            c['user'] = new
            save(c)
