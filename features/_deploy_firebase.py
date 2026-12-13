"""Firebase Hosting through its REST API (no Firebase CLI). Provider contract: features/_deploy_http.py.

Connect: a service-account key (the JSON file Google gives), saved encrypted. The access token comes from a JWT signed
here with RS256 (features/_rs256.py) and swapped at Google's token endpoint; it lives in memory for under an hour.
Every CMS environment is its own Hosting site in the project: '<base>' for production, '<base>-<env id>' for the others.
Deploy: versions.create -> populateFiles (SHA-256 of each gzipped file) -> upload only the files Firebase lacks ->
finalize -> releases.create. Custom domains: the Hosting customDomains API; the DNS records are the ones Firebase asks for.
"""
import hashlib
import json
import threading
import time
import urllib.parse

from features import _hostkit as kit
from features import _rs256
from features._deploy_http import DeployError, request

API = 'https://firebasehosting.googleapis.com'
TOKEN_URI = 'https://oauth2.googleapis.com/token'
SCOPES = 'https://www.googleapis.com/auth/firebase.hosting https://www.googleapis.com/auth/cloud-platform'
BATCH = 1000                         # populateFiles takes at most this many files per call

PROVIDER = {
    'id': 'firebase',
    'name': 'Firebase Hosting',
    'short': 'Google\'s static hosting. Each environment gets its own Hosting site in your Firebase project.',
    'fields': [
        {'key': 'serviceAccount', 'label': 'Service account key (JSON)', 'secret': True, 'required': True, 'multiline': True,
         'placeholder': '{ "type": "service_account", "project_id": … }',
         'help': 'In the Google Cloud console for your Firebase project, open IAM & Admin › Service accounts and create a '
                 'service account with one role: Firebase Hosting Admin (roles/firebasehosting.admin). Open it, choose Keys › '
                 'Add key › Create new key › JSON, and paste the whole file here. It is saved encrypted and '
                 'never shown again.'},
        {'key': 'firebaseProject', 'label': 'Firebase project ID', 'secret': False, 'required': False,
         'help': 'Leave empty to use the project the key belongs to.'},
        {'key': 'project', 'label': 'Name for the Hosting sites', 'secret': False, 'required': False,
         'help': 'Production gets this name, other environments get it followed by their name (my-site-qa). '
                 'Leave empty to use the site\'s name. Firebase site names are shared by everyone, so pick one nobody has.'},
    ],
    'docs': 'https://firebase.google.com/docs/hosting/api-deploy',
    'domains': True,
}

_tokens = {}
_lock = threading.Lock()


def _account(conn):
    raw = conn.get('serviceAccount') or ''
    try:
        sa = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except Exception:
        raise DeployError('The service account key is not valid JSON. Paste the whole file Google gave you.')
    if not isinstance(sa, dict) or sa.get('type') != 'service_account' or not sa.get('client_email') or not sa.get('private_key'):
        raise DeployError('That is not a service account key. In Google Cloud, create a JSON key for a service account.')
    return sa


def _project(conn, sa=None):
    p = (conn.get('firebaseProject') or (sa or _account(conn)).get('project_id') or '').strip()
    if not p or not all(c.isalnum() or c in '-:.' for c in p):
        raise DeployError('Enter the Firebase project ID (shown in the Firebase console under Project settings).')
    return p


def _api(conn):
    return (conn.get('_base') or API).rstrip('/') + '/v1beta1/'


def _token(conn):
    sa = _account(conn)
    try:
        key = _rs256.load_pem(sa['private_key'])
    except ValueError as e:
        raise DeployError(str(e))
    cache_key = hashlib.sha256((sa['client_email'] + '|' + str(sa.get('private_key_id')) + '|' + str(conn.get('_base'))).encode()).hexdigest()
    with _lock:
        tok = _tokens.get(cache_key)
        if tok and tok[1] > time.time() + 120:
            return tok[0]
    uri = (conn['_base'].rstrip('/') + '/token') if conn.get('_base') else TOKEN_URI     # never a token_uri from the file
    now = int(time.time())
    assertion = _rs256.jwt_rs256({'iss': sa['client_email'], 'scope': SCOPES, 'aud': TOKEN_URI, 'iat': now, 'exp': now + 3600},
                                 key, sa.get('private_key_id'))
    body = urllib.parse.urlencode({'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer', 'assertion': assertion}).encode()
    try:
        r = request('POST', uri, {'Content-Type': 'application/x-www-form-urlencoded'}, body)
    except DeployError as e:
        if e.status in (400, 401):
            raise DeployError('Google refused the service account key. It may have been deleted or disabled: make a new key.', e.status)
        raise
    if not r.get('access_token'):
        raise DeployError('Google did not give an access token for that key.')
    with _lock:
        _tokens[cache_key] = (r['access_token'], time.time() + int(r.get('expires_in') or 3600))
    return r['access_token']


def _call(conn, method, path, body=None, **kw):
    url = path if path.startswith('http') else _api(conn) + path
    return request(method, url, {'Authorization': 'Bearer ' + _token(conn)}, body, **kw)


def _site_id(conn, env):
    sid = kit.target_name(conn, env, 30)
    if len(sid) < 6:
        sid = (sid + '-site')[:30]
    return sid


def check(conn):
    try:
        sa = _account(conn)
        project = _project(conn, sa)
        _call(conn, 'GET', f'projects/{project}/sites?pageSize=1')
        return {'ok': True, 'account': f'{sa["client_email"]} (project {project})', 'error': ''}
    except DeployError as e:
        if e.status == 403:
            return {'ok': False, 'account': '', 'error': 'The service account needs the Firebase Hosting Admin role on this project.'}
        if e.status == 404:
            return {'ok': False, 'account': '', 'error': 'Firebase has no project with that ID, or Hosting is not set up in it yet.'}
        return {'ok': False, 'account': '', 'error': str(e)}


def _sites(conn, project):
    out, token = [], ''
    while True:
        r = _call(conn, 'GET', f'projects/{project}/sites?pageSize=100' + (f'&pageToken={urllib.parse.quote(token)}' if token else ''))
        out += r.get('sites') or []
        token = r.get('nextPageToken') or ''
        if not token:
            return out


def _target(site, project):
    sid = site['name'].rsplit('/', 1)[-1]
    return {'id': sid, 'name': sid, 'project': project, 'url': site.get('defaultUrl') or f'https://{sid}.web.app'}


def ensure_target(conn, env):
    """Find or create the environment's Hosting site. A new site holds nothing and shows nothing until deploy()."""
    project = _project(conn)
    sid = _site_id(conn, env)
    for s in _sites(conn, project):
        if s.get('name', '').rsplit('/', 1)[-1] == sid:
            return _target(s, project)
    try:
        site = _call(conn, 'POST', f'projects/{project}/sites?siteId={sid}', {})
    except DeployError as e:
        if e.status == 409:
            raise DeployError(f'The Firebase site name "{sid}" is taken by someone else. Set another name for the Hosting sites.', 409)
        if e.status == 400:
            raise DeployError(f'Firebase did not accept "{sid}" as a site name, or the project has reached its site limit. ({e})', 400)
        raise
    return _target(site, project)


def _config():
    return {
        'cleanUrls': True,                       # /about serves about/index.html; nobody sees .html
        'trailingSlashBehavior': 'ADD',          # the CMS's addresses end with a slash: /about/
        'headers': [
            {'glob': '**/*.@(html|htm)', 'headers': {'Cache-Control': kit.cache_control('index.html')}},
            {'glob': '/', 'headers': {'Cache-Control': kit.cache_control('index.html')}},
            {'regex': r'^/_cms/.*[.-][0-9a-f]{8,}\.[a-z0-9]+$', 'headers': {'Cache-Control': kit.cache_control('_cms/a.0123456789.js')}},
        ],
    }


def deploy(conn, target, env, files, progress):
    site = target['id']
    progress('Preparing the files', 0, len(files))
    by_hash, manifest = {}, {}
    for i, f in enumerate(files):
        data = kit.gz(f.read())
        h = hashlib.sha256(data).hexdigest()
        manifest['/' + f.path] = h
        by_hash[h] = (f.path, data) if len(data) < 2_000_000 else (f.path, None)
        if i % 50 == 0:
            progress('Preparing the files', i, len(files))
    version = _call(conn, 'POST', f'sites/{site}/versions', {'config': _config(), 'labels': {'cms-environment': kit.slug(env['id'], 60)}})
    vname = version.get('name') or ''
    if '/versions/' not in vname:
        raise DeployError('Firebase did not create a new version of the site.')
    try:
        progress('Checking what changed', 0, len(manifest))
        need, upload_url, items = set(), '', list(manifest.items())
        for i in range(0, len(items), BATCH):
            r = _call(conn, 'POST', f'{vname}:populateFiles', {'files': dict(items[i:i + BATCH])})
            need.update(r.get('uploadRequiredHashes') or [])
            upload_url = r.get('uploadUrl') or upload_url
            progress('Checking what changed', min(i + BATCH, len(items)), len(items))
        if need:
            if not upload_url or not (conn.get('_base') or (urllib.parse.urlparse(upload_url).hostname or '').endswith('.googleapis.com')):
                raise DeployError('Firebase did not say where to upload the files.')
            for i, h in enumerate(sorted(need)):
                if h not in by_hash:
                    raise DeployError('Firebase asked for a file this site does not have.')
                path, data = by_hash[h]
                if data is None:
                    data = kit.gz(next(f for f in files if f.path == path).read())
                progress('Uploading', i, len(need))
                _call(conn, 'POST', f'{upload_url.rstrip("/")}/{h}', data, raw=True, timeout=300)
        progress('Finishing', len(need), len(need))
        _call(conn, 'PATCH', f'{vname}?update_mask=status', {'status': 'FINALIZED'})
        release = _call(conn, 'POST', f'sites/{site}/releases?versionName={urllib.parse.quote(vname, safe="/")}',
                    {'message': f'Published from the CMS ({env.get("name") or env["id"]})'})
    except Exception:
        try:                                   # leave no half-made version behind
            _call(conn, 'PATCH', f'{vname}?update_mask=status', {'status': 'ABANDONED'}, retries=0)
        except Exception:
            pass
        raise
    return {'url': target.get('url') or f'https://{site}.web.app', 'id': (release.get('name') or vname).rsplit('/', 1)[-1],
            'uploaded': len(need), 'skipped': len(manifest) - len(need)}


def _records(groups):
    out = []
    for g in groups or []:
        for r in g.get('records') or []:
            if r.get('requiredAction', 'ADD') in ('ADD', 'NONE'):
                out.append({'type': r.get('type', ''), 'name': (r.get('domainName') or g.get('domainName') or '').rstrip('.'),
                            'value': r.get('rdata', ''), 'note': '' if r.get('requiredAction', 'ADD') == 'ADD' else 'Already in place.'})
    return out


def _state(cd):
    recs = _records((cd.get('requiredDnsUpdates') or {}).get('desired'))
    recs += _records((((cd.get('cert') or {}).get('verification') or {}).get('dns') or {}).get('desired'))
    seen, records = set(), []
    for r in recs:
        k = (r['type'], r['name'], r['value'])
        if k not in seen:
            seen.add(k)
            records.append(r)
    for r in [x for x in (cd.get('requiredDnsUpdates') or {}).get('discovered') or [] for x in x.get('records') or []]:
        if r.get('requiredAction') == 'REMOVE':
            records.append({'type': r.get('type', ''), 'name': (r.get('domainName') or '').rstrip('.'), 'value': r.get('rdata', ''),
                            'note': 'Remove this record: it points the domain somewhere else.'})
    host, own, cert = cd.get('hostState', ''), cd.get('ownershipState', ''), (cd.get('cert') or {}).get('state', '')
    issues = [i.get('message') for i in cd.get('issues') or [] if i.get('message')]
    if host == 'HOST_ACTIVE' and own == 'OWNERSHIP_ACTIVE' and cert == 'CERT_ACTIVE':
        return {'status': 'active', 'records': records, 'error': ''}
    if host == 'HOST_CONFLICT' or own == 'OWNERSHIP_MISMATCH':
        return {'status': 'pending', 'records': records,
                'error': 'The domain still points somewhere else, or another Firebase project holds it. Add the records above and remove the ones marked.'}
    return {'status': 'pending', 'records': records, 'error': '; '.join(issues)[:300]}


def _cd_path(conn, target, domain):
    return f'projects/{target.get("project") or _project(conn)}/sites/{target["id"]}/customDomains'


def attach_domain(conn, target, env, domain):
    domain = _domain(domain)
    path = _cd_path(conn, target, domain)
    try:
        _call(conn, 'POST', f'{path}?customDomainId={domain}', {})
    except DeployError as e:
        if e.status != 409:
            if e.status == 400:
                raise DeployError(f'Firebase did not accept {domain}. ({e})', 400)
            raise
    return domain_status(conn, target, env, domain)


def domain_status(conn, target, env, domain):
    domain = _domain(domain)
    try:
        cd = _call(conn, 'GET', f'{_cd_path(conn, target, domain)}/{domain}')
    except DeployError as e:
        if e.status == 404:
            return {'status': 'error', 'records': [], 'error': f'{domain} is not added to this Firebase site yet.'}
        raise
    return _state(cd)


def detach_domain(conn, target, env, domain):
    domain = _domain(domain)
    try:
        _call(conn, 'DELETE', f'{_cd_path(conn, target, domain)}/{domain}')
    except DeployError as e:
        if e.status != 404:
            raise


def _domain(domain):
    try:
        return kit.clean_domain(domain)
    except ValueError as e:
        raise DeployError(str(e))
