"""Netlify, through its file digest deploy API, with no Node.js and no CLI.

    who            GET   /user
    site           GET   /sites?name=<name>&filter=all ; POST /sites (or /{team}/sites) {name}
    deploy         POST  /sites/{site}/deploys {files: {"/path": sha1}, async: true} -> {id, required: [sha1]}
                   GET   /sites/{site}/deploys/{deploy}   state: preparing -> prepared/uploading/uploaded -> ready | error
    upload         PUT   /deploys/{deploy}/files/{path}   (application/octet-stream), only the files Netlify asked for
    custom domain  PATCH /sites/{site} {custom_domain}; POST /sites/{site}/ssl (Let's Encrypt, once DNS points at Netlify)

Netlify answers which files it does not hold (by SHA1): only those are uploaded. A deploy made through the API is
published when it is ready; one that fails never replaces the live site.
"""
import time
import urllib.parse

from features._deploy_http import DeployError, request, target_name

API = 'https://api.netlify.com/api/v1'
APEX_IP = '75.2.60.5'                # Netlify's load balancer, for a domain's root at an outside DNS provider

PROVIDER = {
    'id': 'netlify',
    'name': 'Netlify',
    'short': 'Static hosting with deploy previews.',
    'fields': [
        {'key': 'token', 'label': 'Personal access token', 'secret': True, 'required': True, 'placeholder': 'Paste the token',
         'help': 'In Netlify: User settings › Applications › Personal access tokens › New access token. Give it a name '
                 '(for example "CMS") and an expiry you are happy with. Netlify tokens have no narrower permissions: '
                 'it acts as you, on the teams you belong to.'},
        {'key': 'team', 'label': 'Team slug', 'secret': False, 'required': False, 'placeholder': 'your-team',
         'help': 'Only if the sites should belong to a team other than your own: Team settings › General › Team details › Team slug.'},
    ],
    'docs': 'https://docs.netlify.com/api-and-cli-guides/api-guides/get-started-with-api/',
    'domains': True,
    'address': '<project>.netlify.app',
}


def _api(conn):
    return (conn.get('_base') or API).rstrip('/')


def _call(conn, method, path, body=None, *, headers=None, **kw):
    h = {'Authorization': f'Bearer {conn.get("token", "")}'}
    h.update(headers or {})
    return request(method, _api(conn) + path, h, body, **kw)


def check(conn):
    try:
        u = _call(conn, 'GET', '/user', retries=1, timeout=20) or {}
    except DeployError as e:
        return {'ok': False, 'account': '', 'error': str(e)}
    return {'ok': True, 'account': u.get('full_name') or u.get('slug') or u.get('email') or 'Netlify account', 'error': ''}


def _target(s):
    host = (s.get('default_domain') or f'{s["name"]}.netlify.app').lower()
    return {'id': s['id'], 'name': s['name'], 'url': f'https://{host}', 'host': host}


def ensure_target(conn, env):
    name = target_name(conn, env, 63)
    for s in _call(conn, 'GET', f'/sites?name={urllib.parse.quote(name)}&filter=all&per_page=100') or []:
        if s.get('name') == name:
            return _target(s)
    team = str(conn.get('team') or '').strip()
    path = f'/{urllib.parse.quote(team)}/sites' if team else '/sites'
    try:
        s = _call(conn, 'POST', path, {'name': name})
    except DeployError as e:
        if e.status == 422:
            raise DeployError(f'The name {name} is taken on Netlify (site names are shared by everyone). Choose another project name.', 422)
        raise
    return _target(s)


def _wait(conn, site, dep, want, stage, progress):
    deadline = time.time() + float(conn.get('_wait') or 600)
    while True:
        d = _call(conn, 'GET', f'/sites/{site}/deploys/{dep}')
        state = d.get('state')
        if state == 'error':
            raise DeployError(f'Netlify could not finish the deploy ({str(d.get("error_message") or "no reason given")[:200]}). The live site is unchanged.')
        if state in want:
            return d
        if time.time() > deadline:
            raise DeployError('Netlify is taking too long. The deploy may still go live; check again in a few minutes.')
        progress(stage, 0, 1)
        time.sleep(float(conn.get('_poll') or 2))


def deploy(conn, target, env, files, progress):
    site = target['id']
    progress('Checking what changed', 0, len(files))
    digest = {'/' + f.path: f.sha1 for f in files}
    d = _call(conn, 'POST', f'/sites/{site}/deploys', {'files': digest, 'async': True}, timeout=120)
    dep = d['id']
    if d.get('state') in (None, 'preparing', 'new', 'pending_review') and not d.get('required'):
        d = _wait(conn, site, dep, ('prepared', 'uploading', 'uploaded', 'ready'), 'Checking what changed', progress)
    required = set(d.get('required') or [])
    todo, seen = [], set()
    for f in files:
        if f.sha1 in required and f.sha1 not in seen:
            seen.add(f.sha1)
            todo.append(f)
    progress('Uploading', 0, len(todo))
    for i, f in enumerate(todo, 1):
        _call(conn, 'PUT', f'/deploys/{dep}/files/{urllib.parse.quote(f.path)}', f.read(),
              headers={'Content-Type': 'application/octet-stream'}, timeout=300)
        progress('Uploading', i, len(todo))
    progress('Putting it live', 0, 1)
    d = _wait(conn, site, dep, ('ready',), 'Putting it live', progress)
    return {'url': d.get('ssl_url') or target['url'], 'id': dep, 'uploaded': len(todo), 'skipped': len(files) - len(todo)}


def _apex(domain):
    try:
        from features.sitewide import apex_of
        return apex_of(domain) == domain
    except Exception:
        return domain.count('.') == 1


def _records(target, domain):
    if _apex(domain):
        return [{'type': 'A', 'name': domain, 'value': APEX_IP,
                 'note': f'Or, if your DNS provider has it, an ALIAS (ANAME) record to apex-loadbalancer.netlify.com.'}]
    return [{'type': 'CNAME', 'name': domain, 'value': target['host'], 'note': ''}]


def attach_domain(conn, target, env, domain):
    _call(conn, 'PATCH', f'/sites/{target["id"]}', {'custom_domain': domain})
    return domain_status(conn, target, env, domain)


def domain_status(conn, target, env, domain):
    s = _call(conn, 'GET', f'/sites/{target["id"]}') or {}
    if (s.get('custom_domain') or '').lower() != domain:
        return {'status': 'error', 'records': _records(target, domain), 'error': 'The domain is not on the site. Add it again.'}
    if s.get('ssl') and (s.get('ssl_url') or '').lower().startswith(f'https://{domain}'):
        return {'status': 'active', 'records': _records(target, domain), 'error': ''}
    try:                                        # asks Netlify for the certificate: works once the DNS records point at Netlify
        _call(conn, 'POST', f'/sites/{target["id"]}/ssl', retries=0, timeout=30)
        s = _call(conn, 'GET', f'/sites/{target["id"]}') or {}
        if s.get('ssl'):
            return {'status': 'active', 'records': _records(target, domain), 'error': ''}
    except DeployError:
        pass
    return {'status': 'pending', 'records': _records(target, domain), 'error': ''}


def detach_domain(conn, target, env, domain):
    _call(conn, 'PATCH', f'/sites/{target["id"]}', {'custom_domain': None})
