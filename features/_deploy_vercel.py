"""Vercel, through its REST API, with no Node.js and no CLI.

    who            GET  /v2/user
    project        GET  /v9/projects/{name} ; POST /v11/projects {name, framework: null}
    deployment     POST /v13/deployments?skipAutoDetectionConfirmation=1
                        {name, project, target: 'production', files: [{file, sha (SHA1), size}], projectSettings: {framework: null}}
                   400 {error: {code: 'missing_files', missing: [sha1]}} names the files Vercel does not hold yet
    upload         POST /v2/files   x-vercel-digest: <sha1>, the file as the body (only the missing ones)
    wait           GET  /v13/deployments/{id}   readyState: QUEUED -> BUILDING -> READY | ERROR | CANCELED
    custom domain  POST /v10/projects/{project}/domains {name}; GET /v9/projects/{project}/domains/{name};
                   POST /v9/projects/{project}/domains/{name}/verify; GET /v6/domains/{name}/config (the records Vercel wants)

A team's projects need its Team ID (?teamId=). A deployment becomes the production one only once READY: a failed one leaves
the live site as it was. Publish writes vercel.json (clean addresses, the trailing slash, redirects) when the host is Vercel.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from features._deploy_http import UA, DeployError, request, target_name

API = 'https://api.vercel.com'
CNAME = 'cname.vercel-dns.com'
APEX_IP = '76.76.21.21'

PROVIDER = {
    'id': 'vercel',
    'name': 'Vercel',
    'short': 'Static hosting with a global network.',
    'fields': [
        {'key': 'token', 'label': 'Access token', 'secret': True, 'required': True, 'placeholder': 'Paste the token',
         'help': 'In Vercel: Account Settings › Tokens › Create Token. Scope: the team (or your personal account) that '
                 'will own the projects; choose an expiry. Vercel tokens have no narrower permissions.'},
        {'key': 'team', 'label': 'Team ID', 'secret': False, 'required': False, 'placeholder': 'team_…',
         'help': 'Only for a team: Team Settings › General › Team ID. Leave empty for your personal account.'},
    ],
    'docs': 'https://vercel.com/docs/rest-api#creating-an-access-token',
    'domains': True,
    'address': '<project>.vercel.app',
}


def _api(conn):
    return (conn.get('_base') or API).rstrip('/')


def _q(conn, path):
    team = str(conn.get('team') or '').strip()
    if not team:
        return path
    return path + ('&' if '?' in path else '?') + 'teamId=' + urllib.parse.quote(team)


def _call(conn, method, path, body=None, *, headers=None, **kw):
    h = {'Authorization': f'Bearer {conn.get("token", "")}'}
    h.update(headers or {})
    return request(method, _api(conn) + _q(conn, path), h, body, **kw)


def check(conn):
    try:
        u = (_call(conn, 'GET', '/v2/user', retries=1, timeout=20) or {}).get('user') or {}
        name = u.get('name') or u.get('username') or u.get('email') or 'Vercel account'
        team = str(conn.get('team') or '').strip()
        if team:
            t = _call(conn, 'GET', f'/v2/teams/{urllib.parse.quote(team)}', retries=1, timeout=20) or {}
            name = f'{t.get("name") or team} (team)'
    except DeployError as e:
        return {'ok': False, 'account': '', 'error': str(e)}
    return {'ok': True, 'account': name, 'error': ''}


def _target(p):
    host = f'{p["name"]}.vercel.app'
    return {'id': p['id'], 'name': p['name'], 'url': f'https://{host}', 'host': host}


def ensure_target(conn, env):
    name = target_name(conn, env, 100)
    try:
        return _target(_call(conn, 'GET', f'/v9/projects/{name}'))
    except DeployError as e:
        if e.status != 404:
            raise
    try:
        return _target(_call(conn, 'POST', '/v11/projects', {'name': name, 'framework': None}))
    except DeployError as e:
        if e.status == 409:
            raise DeployError(f'Vercel already has a project called {name} that this token cannot use. Choose another project name.', 409)
        raise


def _create(conn, body):
    """POST /v13/deployments, reading the whole answer: a missing_files answer lists every file Vercel lacks."""
    url = _api(conn) + _q(conn, '/v13/deployments?skipAutoDetectionConfirmation=1')
    data = json.dumps(body).encode()
    for attempt in range(5):
        req = urllib.request.Request(url, data=data, method='POST', headers={
            'Authorization': f'Bearer {conn.get("token", "")}', 'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read() or b'{}'), None
        except urllib.error.HTTPError as e:
            text = e.read().decode('utf-8', 'replace')
            try:
                err = (json.loads(text) or {}).get('error') or {}
            except ValueError:
                err = {}
            if e.code == 400 and err.get('code') == 'missing_files':
                return None, list(err.get('missing') or [])
            if (e.code == 429 or e.code >= 500) and attempt < 4:
                wait = e.headers.get('Retry-After') if e.headers else None
                time.sleep(float(wait) if wait and wait.isdigit() else min(20, 1.5 * 2 ** attempt))
                continue
            words = {401: 'The token was refused. Check it, or make a new one.', 403: 'The token cannot deploy to this project or team.'}
            msg = words.get(e.code, f'Vercel answered {e.code}.')
            raise DeployError(f'{msg} ({str(err.get("message"))[:300]})' if err.get('message') else msg, e.code)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            if attempt == 4:
                raise DeployError(f'Could not reach Vercel ({type(e).__name__}).', retry=True)
            time.sleep(1.5 * 2 ** attempt)
    raise DeployError('Vercel kept asking us to wait. Try again in a few minutes.')


def deploy(conn, target, env, files, progress):
    progress('Checking what changed', 0, len(files))
    body = {'name': target['name'], 'project': target['id'], 'target': 'production',
            'files': [{'file': f.path, 'sha': f.sha1, 'size': f.size} for f in files],
            'projectSettings': {'framework': None, 'buildCommand': None, 'installCommand': None, 'outputDirectory': None},
            'meta': {'source': 'Covation Labs CMS', 'environment': env.get('id', '')}}
    d, missing = _create(conn, body)
    uploaded = 0
    if missing is not None:
        want = set(missing)
        todo, seen = [], set()
        for f in files:
            if f.sha1 in want and f.sha1 not in seen:
                seen.add(f.sha1)
                todo.append(f)
        progress('Uploading', 0, len(todo))
        for i, f in enumerate(todo, 1):
            _call(conn, 'POST', '/v2/files', f.read(), timeout=300,
                  headers={'Content-Type': 'application/octet-stream', 'x-vercel-digest': f.sha1, 'Content-Length': str(f.size)})
            progress('Uploading', i, len(todo))
        uploaded = len(todo)
        d, missing = _create(conn, body)
        if missing:
            raise DeployError(f'Vercel still misses {len(missing)} files after the upload. Try again.')
    progress('Putting it live', 0, 1)
    deadline = time.time() + float(conn.get('_wait') or 600)
    while (d.get('readyState') or d.get('status')) not in ('READY', 'ERROR', 'CANCELED'):
        if time.time() > deadline:
            raise DeployError('Vercel is taking too long. The deployment may still go live; check again in a few minutes.')
        time.sleep(float(conn.get('_poll') or 2))
        d = _call(conn, 'GET', f'/v13/deployments/{d["id"]}')
    state = d.get('readyState') or d.get('status')
    if state != 'READY':
        why = (d.get('errorMessage') or d.get('errorCode') or '').strip()
        raise DeployError(f'Vercel could not finish the deployment{f" ({why[:200]})" if why else ""}. The live site is unchanged.')
    alias = [a for a in (d.get('alias') or []) if a.endswith('.vercel.app')]
    url = f'https://{alias[0]}' if alias else target['url']
    return {'url': url, 'id': d.get('id', ''), 'uploaded': uploaded, 'skipped': len(files) - uploaded}


def _apex(domain):
    try:
        from features.sitewide import apex_of
        return apex_of(domain) == domain
    except Exception:
        return domain.count('.') == 1


def _records(conn, domain, pd, project=''):
    recs = []
    try:
        cfg = _call(conn, 'GET', f'/v6/domains/{domain}/config?projectIdOrName={urllib.parse.quote(str(project))}', retries=1) or {}
    except DeployError:
        cfg = {}
    if _apex(domain):
        ips = sorted(cfg.get('recommendedIPv4') or [], key=lambda x: x.get('rank', 9))
        ip = (ips[0].get('value') or [APEX_IP])[0] if ips else APEX_IP
        recs.append({'type': 'A', 'name': domain, 'value': ip, 'note': ''})
    else:
        names = sorted(cfg.get('recommendedCNAME') or [], key=lambda x: x.get('rank', 9))
        recs.append({'type': 'CNAME', 'name': domain, 'value': (names[0].get('value') if names else CNAME).rstrip('.'), 'note': ''})
    for v in (pd or {}).get('verification') or []:
        recs.append({'type': v.get('type') or 'TXT', 'name': (v.get('domain') or '').rstrip('.'), 'value': v.get('value') or '',
                     'note': 'Proves the domain is yours: it is used by another Vercel account or project.'})
    return recs, cfg


def _state(conn, target, domain, pd):
    recs, cfg = _records(conn, domain, pd, target['id'])
    if not pd.get('verified'):
        return {'status': 'pending', 'records': recs, 'error': ''}
    if cfg.get('misconfigured', True):
        return {'status': 'pending', 'records': recs, 'error': ''}
    return {'status': 'active', 'records': recs, 'error': ''}


def attach_domain(conn, target, env, domain):
    try:
        _call(conn, 'POST', f'/v10/projects/{target["id"]}/domains', {'name': domain})
    except DeployError as e:
        if e.status != 409:
            raise
        try:                                  # 409 means on this project already, or on another project: only the first is fine
            _call(conn, 'GET', f'/v9/projects/{target["id"]}/domains/{domain}', retries=0)
        except DeployError:
            raise DeployError(f'{domain} is already used by another Vercel project. Remove it there first. ({e})', 409)
    return domain_status(conn, target, env, domain)


def domain_status(conn, target, env, domain):
    try:
        pd = _call(conn, 'GET', f'/v9/projects/{target["id"]}/domains/{domain}') or {}
    except DeployError as e:
        if e.status == 404:
            return {'status': 'error', 'records': [], 'error': 'The domain is not on the project. Add it again.'}
        raise
    if not pd.get('verified'):
        try:
            pd = _call(conn, 'POST', f'/v9/projects/{target["id"]}/domains/{domain}/verify', retries=0) or pd
        except DeployError:
            pass                                  # not verifiable yet: the TXT record is not there
    return _state(conn, target, domain, pd)


def detach_domain(conn, target, env, domain):
    try:
        _call(conn, 'DELETE', f'/v9/projects/{target["id"]}/domains/{domain}')
    except DeployError as e:
        if e.status != 404:
            raise
