"""Cloudflare Pages, through its Direct Upload API (what `wrangler pages deploy` does), with no Node.js and no CLI.

    upload token   GET  /accounts/{account}/pages/projects/{project}/upload-token        -> {jwt}
    what changed   POST /pages/assets/check-missing   {hashes}                           (Bearer jwt)
    upload         POST /pages/assets/upload          [{key, value (base64), metadata: {contentType}, base64: true}]
    remember       POST /pages/assets/upsert-hashes   {hashes}
    deployment     POST /accounts/{account}/pages/projects/{project}/deployments   multipart: manifest {"/path": hash}, branch,
                   _redirects and _headers as files
    project        GET/POST /accounts/{account}/pages/projects[/{project}]
    custom domain  POST /accounts/{account}/pages/projects/{project}/domains {name}; GET .../domains/{name}

Only files Cloudflare does not hold yet are uploaded: every file is named by its BLAKE3 key (as wrangler names it) and
Cloudflare answers which keys it is missing. A deployment goes live only when it is complete: a failed one leaves the live site as it was.
Clean addresses: Pages serves about/index.html at /about/ and sends /about there itself, so the about.html pointer pages
that Publish leaves for old links are left out (Pages also sends /about.html to /about, then /about/).
"""
import base64
import hashlib
import json
import mimetypes
import time

from features._blake3 import hexdigest
from features._deploy_http import DeployError, multipart, request, target_name

API = 'https://api.cloudflare.com/client/v4'
MAX_FILE = 25 * 1024 * 1024          # Pages refuses larger files
MAX_FILES = 20000                    # Pages' file limit per deployment (free plan)
BUCKET_BYTES = 40 * 1024 * 1024      # one upload request holds at most this much (base64)
BUCKET_FILES = 1000
SPECIAL = ('_redirects', '_headers')   # read by Pages from the deployment request, not served as files
SKIP = ('_routes.json', '_worker.js')  # would turn the project into a Functions project: never sent

PROVIDER = {
    'id': 'cloudflare',
    'name': 'Cloudflare Pages',
    'short': 'Free static hosting on Cloudflare\'s network.',
    'fields': [
        {'key': 'token', 'label': 'API token', 'secret': True, 'required': True, 'placeholder': 'Paste the token',
         'help': 'In the Cloudflare dashboard: My Profile › API Tokens › Create Token › Create Custom Token. Permissions: '
                 'Account › Cloudflare Pages › Edit. Account Resources: Include › your account. Nothing else is needed.'},
        {'key': 'account', 'label': 'Account ID', 'secret': False, 'required': True, 'placeholder': '32 letters and digits',
         'help': 'In the Cloudflare dashboard, open Workers & Pages: the Account ID is on the right. Or copy it from the '
                 'address bar: dash.cloudflare.com/<account ID>/...'},
    ],
    'docs': 'https://developers.cloudflare.com/fundamentals/api/get-started/create-token/',
    'domains': True,
    'address': '<project>.pages.dev',
}


def _api(conn):
    return (conn.get('_base') or API).rstrip('/')


def _call(conn, method, path, body=None, *, token=None, headers=None, **kw):
    if conn.get('_error'):
        raise DeployError(conn['_error'])
    h = {'Authorization': f'Bearer {token or conn.get("token", "")}'}
    h.update(headers or {})
    r = request(method, _api(conn) + path, h, body, **kw)
    if isinstance(r, dict) and r.get('success') is False:
        errs = r.get('errors') or [{}]
        raise DeployError(str(errs[0].get('message') or 'Cloudflare refused the request.')[:300])
    return r.get('result') if isinstance(r, dict) and 'result' in r else r


def _acct(conn):
    a = str(conn.get('account') or '').strip()
    if not a or not a.replace('-', '').isalnum():
        raise DeployError('Enter your Cloudflare Account ID.')
    return a


def check(conn):
    try:
        acct = _acct(conn)
        _call(conn, 'GET', f'/accounts/{acct}/pages/projects?per_page=1', retries=1, timeout=20)
    except DeployError as e:
        return {'ok': False, 'account': '', 'error': str(e)}
    name = ''
    try:
        name = (_call(conn, 'GET', f'/accounts/{acct}', retries=0, timeout=15) or {}).get('name') or ''
    except DeployError:
        pass                                   # reading the account's name needs another permission: not required
    return {'ok': True, 'account': name or f'Account {acct[:6]}…', 'error': ''}


def _target(conn, p):
    sub = p.get('subdomain') or f'{p["name"]}.pages.dev'
    return {'id': p.get('id') or p['name'], 'name': p['name'], 'url': f'https://{sub}', 'host': sub,
            'branch': p.get('production_branch') or 'main'}


def ensure_target(conn, env):
    acct, name = _acct(conn), target_name(conn, env)
    try:
        there = _call(conn, 'GET', f'/accounts/{acct}/pages/projects/{name}')
    except DeployError as e:
        if e.status != 404:
            raise
        there = None
    if there and conn.get('_shared'):               # the account is the main site's: this one may be another site, live
        raise DeployError(f'There is already a project called {name} in this Cloudflare account. Choose another project name.', 409)
    if there:
        return _target(conn, there)
    try:
        p = _call(conn, 'POST', f'/accounts/{acct}/pages/projects', {'name': name, 'production_branch': 'main'})
    except DeployError as e:
        if e.status == 409:
            raise DeployError(f'Cloudflare already has a project called {name} that this token cannot use. Choose another project name.', 409)
        raise
    return _target(conn, p)


_keys = {}                     # (sha1 of the content, extension) -> asset key: BLAKE3 in pure Python is slow, so once only


def _hash(data, path):
    """The asset's key, exactly as wrangler makes it (workers-utils/src/asset-hash.ts): BLAKE3 of the file as base64 followed
    by its extension without the dot (Node's extname: none for '.nojekyll'), as hex, cut to 32 characters."""
    name = path.rsplit('/', 1)[-1]
    dot = name.rfind('.')
    ext = name[dot + 1:] if dot > 0 else ''
    memo = (hashlib.sha1(data).hexdigest(), ext)
    key = _keys.get(memo)
    if key is None:
        key = hexdigest(base64.b64encode(data) + ext.encode('utf-8'))[:32]
        if len(_keys) > 50000:
            _keys.clear()
        _keys[memo] = key
    return key


def _is_pointer(f, names):
    """about.html left by Publish to send old links on to about/index.html."""
    if not f.path.endswith('.html') or f.path.endswith('/index.html') or f.path == 'index.html' or f.size > 4000:
        return False
    if f.path[:-5] + '/index.html' not in names:
        return False
    head = f.read()[:4000].decode('utf-8', 'replace').lower()
    return 'http-equiv="refresh"' in head


def _people(path):
    """A file's address for people: pages without .html."""
    if path == 'index.html':
        return '/'
    if path.endswith('/index.html'):
        return '/' + path[:-10]
    return '/' + (path[:-5] + '/' if path.endswith('.html') else path)


def deploy(conn, target, env, files, progress):
    acct, project = _acct(conn), target['name']
    names = {f.path for f in files}
    special, served = {}, []
    for f in files:
        if f.path in SPECIAL:
            special[f.path] = f.read()
        elif f.path in SKIP or _is_pointer(f, names):
            continue
        else:
            served.append(f)
    if len(served) > MAX_FILES:
        raise DeployError(f'The site has {len(served)} files; Cloudflare Pages takes at most {MAX_FILES}.')
    big = [f for f in served if f.size > MAX_FILE]
    if big:
        raise DeployError(f'{_people(big[0].path)} is larger than 25 MB, which Cloudflare Pages does not take. Make it smaller or host it elsewhere.')

    progress('Checking what changed', 0, len(served))
    keys = {}
    for i, f in enumerate(served):
        keys[f.path] = _hash(f.read(), f.path)
        if i % 200 == 0:
            progress('Checking what changed', i, len(served))
    jwt = {'v': _call(conn, 'GET', f'/accounts/{acct}/pages/projects/{project}/upload-token')['jwt']}

    def with_jwt(path, body):
        for attempt in range(2):
            try:
                return _call(conn, 'POST', path, body, token=jwt['v'], timeout=120)
            except DeployError as e:
                if e.status != 401 or attempt:
                    raise
                jwt['v'] = _call(conn, 'GET', f'/accounts/{acct}/pages/projects/{project}/upload-token')['jwt']

    hashes = sorted(set(keys.values()))
    missing = set(with_jwt('/pages/assets/check-missing', {'hashes': hashes}) or [])
    todo, seen = [], set()
    for f in served:
        k = keys[f.path]
        if k in missing and k not in seen:
            seen.add(k)
            todo.append(f)
    done = 0
    progress('Uploading', 0, len(todo))
    bucket, size = [], 0

    def flush():
        nonlocal bucket, size, done
        if bucket:
            with_jwt('/pages/assets/upload', [x for x, _ in bucket])
            done += len(bucket)
            progress('Uploading', done, len(todo))
        bucket, size = [], 0

    for f in todo:
        data = base64.b64encode(f.read()).decode()
        if bucket and (size + len(data) > BUCKET_BYTES or len(bucket) >= BUCKET_FILES):
            flush()
        ctype = mimetypes.guess_type(f.path)[0] or 'application/octet-stream'
        bucket.append(({'key': keys[f.path], 'value': data, 'metadata': {'contentType': ctype}, 'base64': True}, f.path))
        size += len(data)
    flush()
    progress('Saving the new version', 0, 1)
    try:
        with_jwt('/pages/assets/upsert-hashes', {'hashes': hashes})
    except DeployError:
        pass                                  # only speeds up the next deploy: never worth failing this one

    manifest = {'/' + f.path: keys[f.path] for f in served}
    fields = [('manifest', json.dumps(manifest), None), ('branch', target.get('branch') or 'main', None)]
    fields += [(name, data, name) for name, data in special.items()]
    body, ctype = multipart(fields)
    d = _call(conn, 'POST', f'/accounts/{acct}/pages/projects/{project}/deployments', body,
              headers={'Content-Type': ctype}, timeout=120)
    dep_id = d.get('id', '')
    progress('Putting it live', 0, 1)
    deadline = time.time() + float(conn.get('_wait') or 600)
    while True:
        stage = d.get('latest_stage') or {}
        if stage.get('status') == 'failure':
            raise DeployError(f'Cloudflare could not finish the deployment ({stage.get("name") or "deploy"} step failed). The live site is unchanged.')
        if stage.get('name') == 'deploy' and stage.get('status') == 'success':
            break
        if time.time() > deadline:
            raise DeployError('Cloudflare is taking too long to finish the deployment. It may still go live; check again in a few minutes.')
        time.sleep(float(conn.get('_poll') or 2))
        d = _call(conn, 'GET', f'/accounts/{acct}/pages/projects/{project}/deployments/{dep_id}')
    return {'url': target['url'], 'id': dep_id, 'uploaded': len(todo), 'skipped': len(served) - len(todo)}


def _apex(domain):
    try:
        from features.sitewide import apex_of
        return apex_of(domain) == domain
    except Exception:
        return domain.count('.') == 1


def _records(target, domain, d=None):
    recs = [{'type': 'CNAME', 'name': domain, 'value': target['host'],
             'note': 'At the domain\'s root, this works only when the domain\'s DNS is on Cloudflare (CNAME flattening).'
                     if _apex(domain) else ''}]
    v = (d or {}).get('validation_data') or {}
    if v.get('method') == 'txt' and v.get('txt_name') and v.get('txt_value') and v.get('status') != 'active':
        recs.append({'type': 'TXT', 'name': v['txt_name'].rstrip('.'), 'value': v['txt_value'], 'note': 'Proves the domain is yours, for the certificate.'})
    return recs


def _state(target, domain, d):
    st = (d or {}).get('status') or 'pending'
    err = ((d or {}).get('verification_data') or {}).get('error_message') or ((d or {}).get('validation_data') or {}).get('error_message') or ''
    status = 'active' if st == 'active' else 'error' if st in ('error', 'blocked', 'deactivated') else 'pending'
    return {'status': status, 'records': _records(target, domain, d), 'error': err if status == 'error' else ''}


def attach_domain(conn, target, env, domain):
    acct = _acct(conn)
    try:
        _call(conn, 'POST', f'/accounts/{acct}/pages/projects/{target["name"]}/domains', {'name': domain})
    except DeployError as e:
        if e.status is None or e.status >= 500 or e.status in (401, 403):
            raise
        try:                                  # the API documents no "already added" error: added already if the project has it
            _call(conn, 'GET', f'/accounts/{acct}/pages/projects/{target["name"]}/domains/{domain}', retries=0)
        except DeployError:
            raise e
    return domain_status(conn, target, env, domain)


def domain_status(conn, target, env, domain):
    acct = _acct(conn)
    try:
        d = _call(conn, 'GET', f'/accounts/{acct}/pages/projects/{target["name"]}/domains/{domain}')
    except DeployError as e:
        if e.status == 404:
            return {'status': 'error', 'records': _records(target, domain), 'error': 'The domain is not on the project. Add it again.'}
        raise
    return _state(target, domain, d)


def detach_domain(conn, target, env, domain):
    try:
        _call(conn, 'DELETE', f'/accounts/{_acct(conn)}/pages/projects/{target["name"]}/domains/{domain}')
    except DeployError as e:
        if e.status != 404:
            raise
