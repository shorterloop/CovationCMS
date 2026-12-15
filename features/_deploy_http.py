"""Shared by the deploy providers (features/_deploy_<id>.py): HTTP to a host's API, and the provider contract.

Provider contract. Each features/_deploy_<id>.py is one place a published site can be put (Cloudflare Pages, Netlify,
Vercel, Firebase Hosting, AWS S3 + CloudFront, GitHub Pages, FTP...). features/deploy.py finds them all and runs them.
A provider module holds:

    PROVIDER = {
        'id': 'cloudflare',                       # also the module's file name
        'name': 'Cloudflare Pages',
        'short': 'Free static hosting on Cloudflare's network.',
        'fields': [                               # what the person pastes to connect; secret ones are saved encrypted
            {'key': 'token', 'label': 'API token', 'secret': True, 'help': 'How to make one, with the exact permissions.',
             'placeholder': '', 'required': True},
            {'key': 'account', 'label': 'Account ID', 'secret': False, 'help': '...', 'required': True},
        ],
        'docs': 'https://...',                    # the host's guide to making the token
        'domains': True,                          # the host can be given a custom domain through its API
    }

    def check(conn) -> {'ok': bool, 'account': str (who the token belongs to, for people), 'error': str}
    def ensure_target(conn, env) -> target                 # find or create the host's project/site/bucket for one environment
    def deploy(conn, target, env, files, progress) -> {'url': str, 'id': str, 'uploaded': int, 'skipped': int}
    def attach_domain(conn, target, env, domain) -> domain_state     # idempotent: adding an added domain is fine
    def domain_status(conn, target, env, domain) -> domain_state
    def detach_domain(conn, target, env, domain) -> None             # optional

  conn    the saved connection: {field key: value}, secrets already decrypted (server side only, never sent to the browser,
          never logged). conn['_base'] may hold an API address that replaces the host's real one; it is set only in tests.
  env     {'id': 'production' | 'qa' | ..., 'name': 'QA', 'production': bool, 'domain': 'qa.example.com' or ''}
          Every environment of the CMS gets its own project/site/bucket on the host, named from conn['project'] or the
          site name: '<base>' for production and '<base>-<env id>' for the others, so each can carry its own domain.
  target  a JSON-able dict the provider makes and reads back later ({'id', 'name', 'url' (the host's own address), ...});
          deploy.py stores it per environment and passes it back unchanged.
          To change it later, the result of deploy(), attach_domain() or domain_status() may carry 'target': {...}
          (e.g. {'distribution': 'E2...'} made by the first deploy); deploy.py merges those keys into the stored target.
          JSON-able values only, never a secret: keys naming a token, secret, password or key are dropped.
  files   a list of DeployFile (below): the environment's published folder, every file, with clean addresses already made
  progress(stage: str, done: int, total: int)  stage is words for people: 'Checking what changed', 'Uploading', ...
  domain_state  {'status': 'active' | 'pending' | 'error', 'records': [{'type', 'name', 'value', 'note'}], 'error': str}
          records are what must exist at the DNS provider (CNAME, TXT for verification...), exactly as the host asks.

Errors: raise DeployError('words a person can act on'). Never put a token, a signature or a secret in the message.
"""
import hashlib
import json
import random
import time
import urllib.error
import urllib.request

UA = 'CovationLabsCMS-deploy/1'


class DeployError(Exception):
    """A deploy problem described for people (no secrets, no stack traces). status: the HTTP status, if any."""
    def __init__(self, message, status=None, retry=False):
        super().__init__(message)
        self.status = status
        self.retry = retry


class DeployFile:
    """One published file. path has no leading slash ('index.html', 'about/index.html', '_cms/logo.png')."""
    __slots__ = ('path', 'full', 'size', '_sha1', '_sha256', '_md5')

    def __init__(self, path, full):
        self.path, self.full = path, full
        self.size = full.stat().st_size
        self._sha1 = self._sha256 = self._md5 = None

    def read(self):
        return self.full.read_bytes()

    def _hash(self):
        data = self.read()
        self._sha1, self._sha256, self._md5 = (hashlib.sha1(data).hexdigest(), hashlib.sha256(data).hexdigest(),
                                               hashlib.md5(data).hexdigest())

    @property
    def sha1(self):
        if self._sha1 is None:
            self._hash()
        return self._sha1

    @property
    def sha256(self):
        if self._sha256 is None:
            self._hash()
        return self._sha256

    @property
    def md5(self):
        if self._md5 is None:
            self._hash()
        return self._md5


def files_of(folder):
    """Every file under a published folder, as DeployFile, sorted; dot-files kept (.nojekyll), nothing outside the folder."""
    folder = folder.resolve()
    out = []
    for p in sorted(folder.rglob('*')):
        if p.is_file() and not p.is_symlink():
            out.append(DeployFile(p.relative_to(folder).as_posix(), p))
    return out


def request(method, url, headers=None, body=None, *, timeout=60, retries=4, raw=False, ok=(200, 201, 202, 204)):
    """One call to a host's API. body: dict/list (sent as JSON), bytes, or None. Returns parsed JSON (or bytes with raw=True).
    Retries 429 and 5xx answers and dropped connections with backoff (honouring Retry-After). Other answers raise DeployError
    carrying the host's own message, cut short."""
    h = {'User-Agent': UA, 'Accept': 'application/json'}
    h.update(headers or {})
    data = body
    if isinstance(body, (dict, list)):
        data = json.dumps(body).encode()
        h.setdefault('Content-Type', 'application/json')
    last = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                payload = r.read()
                if r.status not in ok:
                    raise DeployError(f'The host answered {r.status}.', r.status)
                if raw:
                    return payload
                return json.loads(payload) if payload.strip() else {}
        except urllib.error.HTTPError as e:
            text = e.read()[:2000].decode('utf-8', 'replace')
            if e.code in ok:
                return text if raw else (json.loads(text) if text.strip() else {})
            last = DeployError(_say(e.code, text), e.code, retry=e.code == 429 or e.code >= 500)
            if not last.retry or attempt == retries:
                raise last
            wait = e.headers.get('Retry-After') if e.headers else None
            delay = float(wait) if wait and wait.replace('.', '', 1).isdigit() else min(30, 1.5 * 2 ** attempt)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = DeployError(f'Could not reach the host ({type(e).__name__}).', retry=True)
            if attempt == retries:
                raise last
            delay = min(30, 1.5 * 2 ** attempt)
        time.sleep(delay * (0.75 + random.random() / 2))
    raise last


def _say(status, text):
    """The host's own error words when it gives them, else the status, for people."""
    msg = ''
    try:
        j = json.loads(text)
        for k in ('message', 'error_description', 'error', 'errors', 'detail'):
            v = j.get(k) if isinstance(j, dict) else None
            if isinstance(v, dict):
                v = v.get('message') or json.dumps(v)[:200]
            if isinstance(v, list) and v:
                v = v[0].get('message') if isinstance(v[0], dict) else str(v[0])
            if v:
                msg = str(v)
                break
    except Exception:
        msg = ''
    words = {401: 'The token was refused. Check it, or make a new one.', 403: 'The token is missing a permission this needs.',
             404: 'The host could not find that project or account.', 429: 'The host asked us to slow down.'}
    base = words.get(status, f'The host answered {status}.')
    return f'{base} ({msg[:300]})' if msg else base


def target_name(conn, env, limit=58):
    """The host project for one environment: '<base>' for production, '<base>-<env id>' for the others.
    Lower-case letters, digits and dashes, at most limit characters (the base is cut, never the environment)."""
    import re
    clean = lambda t: re.sub(r'[^a-z0-9]+', '-', str(t or '').lower()).strip('-')
    base = clean(conn.get('project')) or 'site'
    if env.get('production') or env.get('id') == 'production':
        return base[:limit].strip('-') or 'site'
    tail = '-' + (clean(env.get('id')) or 'env')
    return (base[:max(1, limit - len(tail))].strip('-') or 'site') + tail


def multipart(fields):
    """A multipart/form-data body: fields is [(name, value: str | bytes, filename or None)]. Returns (body, content type)."""
    import secrets as _s
    boundary = '----cms' + _s.token_hex(12)
    out = []
    for name, value, filename in fields:
        disp = f'form-data; name="{name}"' + (f'; filename="{filename}"' if filename else '')
        head = f'--{boundary}\r\nContent-Disposition: {disp}\r\n'
        head += 'Content-Type: application/octet-stream\r\n\r\n' if filename else '\r\n'
        out += [head.encode(), value if isinstance(value, bytes) else str(value).encode(), b'\r\n']
    out.append(f'--{boundary}--\r\n'.encode())
    return b''.join(out), f'multipart/form-data; boundary={boundary}'
