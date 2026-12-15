"""GitHub Pages through the GitHub REST API (no git, no gh CLI). Provider contract: features/_deploy_http.py.
Also the GitHub client that features/github_push.py ("Push the live site to GitHub") uses: one kind of connection for both.

Connect: a fine-grained personal access token (saved encrypted) and the user or organisation that owns the repositories.
Every CMS environment is its own repository: '<base>' for production, '<base>-<env id>' for the others, created if missing.
Deploy: one commit through the Git Data API. Each file's git blob SHA-1 is worked out here; only blobs the branch does not
already hold are sent; then a tree of exactly the published files (so deleted files go), a commit and the branch moved
to it. Pages is switched on for that branch. The CNAME file always matches the environment's domain and .nojekyll is
always there (so /_cms/ is served). Custom domain: the Pages API's cname, then HTTPS enforced once the certificate is ready.
"""
import base64
import hashlib
import re
import urllib.parse

from features import _hostkit as kit
from features._deploy_http import DeployError, request

API = 'https://api.github.com'
GITHUB_A = ['185.199.108.153', '185.199.109.153', '185.199.110.153', '185.199.111.153']
GITHUB_AAAA = ['2606:50c0:8000::153', '2606:50c0:8001::153', '2606:50c0:8002::153', '2606:50c0:8003::153']
BRANCH = 'main'
CERT_READY = ('approved', 'issued', 'uploaded')
CERT_FAILED = ('errored', 'bad_authz', 'authorization_revoked', 'destroy_pending')

TOKEN_HELP = ('On GitHub, open Settings › Developer settings › Personal access tokens › Fine-grained tokens › Generate new token. '
              'Resource owner: the user or organisation below. Repository access: All repositories, or only the site\'s '
              'repositories once they exist. Repository permissions: Contents: Read and write; Pages: Read and write; '
              'Administration: Read and write only if the CMS should create the repositories itself (otherwise create them '
              'first and leave it off). Metadata: Read-only is added by GitHub. Saved encrypted, never shown again.')

PROVIDER = {
    'id': 'github',
    'name': 'GitHub Pages',
    'short': 'Free hosting from a GitHub repository. Each environment gets its own repository, and needs its own domain: '
             'without one, GitHub serves the site under /<repository>/, where its addresses do not work.',
    'fields': [
        {'key': 'token', 'label': 'Fine-grained personal access token', 'secret': True, 'required': True,
         'placeholder': 'github_pat_…', 'help': TOKEN_HELP},
        {'key': 'owner', 'label': 'User or organisation', 'secret': False, 'required': True, 'placeholder': 'your-name',
         'help': 'Who owns the repositories: your GitHub user name, or an organisation you belong to.'},
        {'key': 'project', 'label': 'Name for the repositories', 'secret': False, 'required': False,
         'help': 'Production gets this name, other environments get it followed by their name (my-site-qa). '
                 'Leave empty to use the site\'s name.'},
        {'key': 'visibility', 'label': 'New repositories are', 'secret': False, 'required': False, 'placeholder': 'public',
         'help': 'public or private. On free GitHub plans Pages only works from public repositories. The website itself '
                 'is public either way once published.'},
    ],
    'docs': 'https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens',
    'domains': True,
}


class VirtualFile:
    """A file the provider adds to what is published (CNAME, .nojekyll), shaped like DeployFile."""
    __slots__ = ('path', 'data', 'size')

    def __init__(self, path, data):
        self.path, self.data, self.size = path, data, len(data)

    def read(self):
        return self.data


# ---------------------------------------------------------------- the GitHub client (also used by github_push.py)

def api_base(conn):
    return (conn.get('_base') or API).rstrip('/')


def gh(conn, method, path, body=None, **kw):
    token = (conn.get('token') or '').strip()
    if not token:
        raise DeployError('Enter the GitHub access token.')
    headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'}
    try:
        return request(method, api_base(conn) + path, headers, body, **kw)
    except DeployError as e:
        if e.status == 401:
            raise DeployError('GitHub refused the token. It may have expired: make a new one.', 401)
        if e.status == 403 and 'rate limit' in str(e).lower():
            raise DeployError('GitHub\'s rate limit was reached. Try again in an hour.', 403, retry=True)
        raise


def git_blob_sha(data):
    """The SHA-1 git gives a file's contents (what `git hash-object` prints)."""
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def owner_of(conn):
    o = (conn.get('owner') or '').strip().lstrip('@')
    if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})', o):
        raise DeployError('Enter the GitHub user or organisation that owns the repositories.')
    return o


def valid_repo(name):
    return bool(re.fullmatch(r'[A-Za-z0-9._-]{1,100}', name or '')) and name not in ('.', '..')


def valid_branch(name):
    return bool(name) and len(name) <= 200 and re.fullmatch(r'[A-Za-z0-9._/-]+', name) and '..' not in name \
        and not name.startswith(('/', '-', '.')) and not name.endswith(('/', '.lock', '.')) and '//' not in name


def me(conn):
    return gh(conn, 'GET', '/user')


def get_repo(conn, owner, repo):
    try:
        return gh(conn, 'GET', f'/repos/{owner}/{repo}')
    except DeployError as e:
        if e.status == 404:
            return None
        raise


def create_repo(conn, owner, repo, private, description='Website published by Covation Labs CMS'):
    login = me(conn).get('login', '')
    body = {'name': repo, 'private': bool(private), 'auto_init': False, 'description': description, 'has_issues': False,
            'has_wiki': False, 'has_projects': False}
    try:
        if login.lower() == owner.lower():
            return gh(conn, 'POST', '/user/repos', body)
        return gh(conn, 'POST', f'/orgs/{owner}/repos', body)
    except DeployError as e:
        if e.status in (403, 404):
            raise DeployError(f'The token may not create repositories for {owner}. Give it Administration: Read and write, '
                              f'or create the repository {owner}/{repo} on GitHub yourself.', e.status)
        if e.status == 422:
            raise DeployError(f'GitHub did not accept the repository name {repo}. ({e})', 422)
        raise


def list_repos(conn, owner, limit=1000):
    """The owner's repositories the token can see, newest first: [{name, private, default_branch, html_url}]."""
    login = me(conn).get('login', '')
    out, page = [], 1
    path = '/user/repos?affiliation=owner,organization_member&sort=pushed' if login.lower() == owner.lower() else f'/orgs/{owner}/repos?sort=pushed'
    while len(out) < limit:
        rows = gh(conn, 'GET', f'{path}&per_page=100&page={page}')
        if not isinstance(rows, list):
            break
        out += [{'name': r['name'], 'private': bool(r.get('private')), 'defaultBranch': r.get('default_branch') or 'main',
                 'url': r.get('html_url', '')} for r in rows
                if (r.get('owner') or {}).get('login', owner).lower() == owner.lower()]
        if len(rows) < 100:
            break
        page += 1
    return out


def _ref(conn, owner, repo, branch):
    try:
        r = gh(conn, 'GET', f'/repos/{owner}/{repo}/git/ref/heads/{urllib.parse.quote(branch, safe="/")}')
        return (r.get('object') or {}).get('sha')
    except DeployError as e:
        if e.status in (404, 409):              # 409: the repository is empty
            return None
        raise


CMS_FILES = {'server.py', 'store.py', 'features', 'admin'}       # at the top of the repository this CMS itself is installed from


def is_cms(names):
    return CMS_FILES <= set(names)


def holds_cms(conn, owner, repo, branch):
    """True when the branch is the code of this CMS. A push makes a branch hold only the website, so it would delete that code,
    and a server that is deployed from the branch would stop."""
    head = _ref(conn, owner, repo, branch)
    return bool(head) and is_cms(e.get('path') for e in gh(conn, 'GET', f'/repos/{owner}/{repo}/git/trees/{head}').get('tree') or [])


def cms_words(owner, repo, branch):
    return (f'{owner}/{repo} ({branch}) holds the code of this CMS. Pushing the website there would delete it and stop the CMS. '
            'Choose another repository for the website.')


def push(conn, owner, repo, branch, files, message, progress=lambda *a: None):
    """Make the branch hold exactly files, as one commit. Returns {'commit', 'url', 'uploaded', 'skipped', 'deleted',
    'changed'}; changed is False (and no commit is made) when the branch already holds exactly these files."""
    if not valid_branch(branch):
        raise DeployError(f'"{branch}" is not a branch name git accepts.')
    progress('Checking what changed', 0, len(files))
    head = _ref(conn, owner, repo, branch)
    remote, have, base_tree = {}, set(), None
    if head and holds_cms(conn, owner, repo, branch):
        raise DeployError(cms_words(owner, repo, branch), 409)
    if head:
        commit = gh(conn, 'GET', f'/repos/{owner}/{repo}/git/commits/{head}')
        base_tree = (commit.get('tree') or {}).get('sha')
        tree = gh(conn, 'GET', f'/repos/{owner}/{repo}/git/trees/{base_tree}?recursive=1')
        if not tree.get('truncated'):
            for e in tree.get('tree') or []:
                if e.get('type') == 'blob':
                    remote[e['path']] = e['sha']
                    have.add(e['sha'])
    entries, uploaded, skipped = [], 0, 0
    empty_repo = head is None and not _has_commits(conn, owner, repo)
    for i, f in enumerate(files):
        data = f.read()
        sha = git_blob_sha(data)
        if sha not in have:
            progress('Uploading', i, len(files))
            if empty_repo:                   # the Git Data API needs one commit first: the Contents API makes it
                gh(conn, 'PUT', f'/repos/{owner}/{repo}/contents/{urllib.parse.quote(f.path)}',
                   {'message': 'Start the site', 'content': base64.b64encode(data).decode(), 'branch': branch})
                empty_repo = False
                head = _ref(conn, owner, repo, branch)
                base_tree = (gh(conn, 'GET', f'/repos/{owner}/{repo}/git/commits/{head}').get('tree') or {}).get('sha') if head else None
            else:
                r = gh(conn, 'POST', f'/repos/{owner}/{repo}/git/blobs', {'content': base64.b64encode(data).decode(), 'encoding': 'base64'})
                if r.get('sha') != sha:
                    raise DeployError(f'GitHub stored {f.path} differently from what was sent. Try again.')
            have.add(sha)
            uploaded += 1
        else:
            skipped += 1
        entries.append({'path': f.path, 'mode': '100644', 'type': 'blob', 'sha': sha})
    deleted = len(set(remote) - {f.path for f in files})
    progress('Making the commit', 0, 1)
    tree = gh(conn, 'POST', f'/repos/{owner}/{repo}/git/trees', {'tree': entries})
    if head and tree.get('sha') == base_tree:
        return {'commit': head, 'url': _commit_url(owner, repo, head), 'uploaded': 0, 'skipped': len(files), 'deleted': 0, 'changed': False}
    commit = gh(conn, 'POST', f'/repos/{owner}/{repo}/git/commits', {'message': message, 'tree': tree['sha'], 'parents': [head] if head else []})
    if head:
        try:
            gh(conn, 'PATCH', f'/repos/{owner}/{repo}/git/refs/heads/{urllib.parse.quote(branch, safe="/")}', {'sha': commit['sha'], 'force': False})
        except DeployError as e:
            if e.status == 422:
                raise DeployError(f'Someone else changed the {branch} branch while this was pushing. Push again.', 422)
            raise
    else:
        gh(conn, 'POST', f'/repos/{owner}/{repo}/git/refs', {'ref': f'refs/heads/{branch}', 'sha': commit['sha']})
    return {'commit': commit['sha'], 'url': _commit_url(owner, repo, commit['sha']), 'uploaded': uploaded, 'skipped': skipped,
            'deleted': deleted, 'changed': True}


def _has_commits(conn, owner, repo):
    try:
        gh(conn, 'GET', f'/repos/{owner}/{repo}/commits?per_page=1')
        return True
    except DeployError as e:
        if e.status in (404, 409):
            return False
        raise


def _commit_url(owner, repo, sha):
    return f'https://github.com/{owner}/{repo}/commit/{sha}'


# ---------------------------------------------------------------- the provider contract

def check(conn):
    try:
        owner = owner_of(conn)
        login = me(conn).get('login', '')
        if login.lower() != owner.lower():
            gh(conn, 'GET', f'/orgs/{owner}')
        return {'ok': True, 'account': login if login.lower() == owner.lower() else f'{login} (in {owner})', 'error': ''}
    except DeployError as e:
        if e.status == 404:
            return {'ok': False, 'account': '', 'error': 'GitHub has no organisation by that name, or the token cannot see it.'}
        return {'ok': False, 'account': '', 'error': str(e)}


def _need_domain(conn, env):
    """GitHub Pages serves a site without its own domain under https://<owner>.github.io/<repository>/, where the
    site's addresses (/about/, /_cms/…) point outside it: the site would be broken. So an environment needs a domain."""
    if not (env.get('domain') or '').strip():
        name = env.get('name') or env['id']
        where = 'Settings › Hosting and domain' if env.get('production') else 'Settings › Advanced › Environments'
        raise DeployError(f'{name} has no domain. Without one, GitHub Pages shows the site at '
                          f'https://{owner_of(conn).lower()}.github.io/{kit.target_name(conn, env, 100)}/, where its pages, '
                          f'pictures and styles would not load. Give {name} a domain in {where}, then deploy.')


def ensure_target(conn, env):
    """Find or create the environment's repository. It stays empty (nothing published) until deploy().
    An environment without a domain is refused (see _need_domain)."""
    _need_domain(conn, env)
    owner = owner_of(conn)
    repo = kit.target_name(conn, env, 100)
    r = get_repo(conn, owner, repo)
    if not r:
        private = str(conn.get('visibility') or 'public').strip().lower() == 'private'
        r = create_repo(conn, owner, repo, private)
    return {'id': f'{owner}/{r.get("name") or repo}', 'name': r.get('name') or repo, 'owner': owner, 'repo': r.get('name') or repo,
            'branch': BRANCH, 'private': bool(r.get('private')), 'url': f'https://{env["domain"].strip().lower()}/',
            'host': f'{owner.lower()}.github.io'}       # where the domain's CNAME points


def site_files(files, env):
    """What goes in the branch: the published files, the CNAME file for the environment's domain (only), and .nojekyll."""
    out = [f for f in files if f.path not in ('CNAME', '.nojekyll')]
    domain = (env.get('domain') or '').strip().lower()
    if domain:
        out.append(VirtualFile('CNAME', (domain + '\n').encode()))
    out.append(VirtualFile('.nojekyll', b''))
    return sorted(out, key=lambda f: f.path)


def _pages(conn, owner, repo):
    try:
        return gh(conn, 'GET', f'/repos/{owner}/{repo}/pages')
    except DeployError as e:
        if e.status == 404:
            return None
        raise


def deploy(conn, target, env, files, progress):
    _need_domain(conn, env)
    owner, repo, branch = target['owner'], target['repo'], target.get('branch') or BRANCH
    res = push(conn, owner, repo, branch, site_files(files, env), f'Publish {env.get("name") or env["id"]} from Covation Labs CMS', progress)
    progress('Switching on GitHub Pages', 0, 1)
    pages = _pages(conn, owner, repo)
    source = {'branch': branch, 'path': '/'}
    if not pages:
        try:
            pages = gh(conn, 'POST', f'/repos/{owner}/{repo}/pages', {'build_type': 'legacy', 'source': source})
        except DeployError as e:
            if e.status == 422 and target.get('private'):
                raise DeployError('GitHub Pages is not available for private repositories on this GitHub plan. Make the '
                                  'repository public, or use a paid plan.', 422)
            if e.status == 409:              # already switched on (a race): read it again
                pages = _pages(conn, owner, repo) or {}
            else:
                raise
    elif (pages.get('source') or {}).get('branch') != branch or (pages.get('source') or {}).get('path') != '/':
        gh(conn, 'PUT', f'/repos/{owner}/{repo}/pages', {'source': source, 'cname': pages.get('cname')})
    url = f'https://{env["domain"].strip().lower()}/'
    return {'url': url, 'id': res['commit'], 'uploaded': res['uploaded'], 'skipped': res['skipped'], 'commit': res['url']}


def records_for(owner, domain):
    if kit.apex_of(domain) == domain:
        return [{'type': 'A', 'name': domain, 'value': ip, 'note': 'Add all four.'} for ip in GITHUB_A] + \
               [{'type': 'AAAA', 'name': domain, 'value': ip, 'note': 'Optional: for IPv6 visitors.'} for ip in GITHUB_AAAA]
    return [{'type': 'CNAME', 'name': domain, 'value': f'{owner.lower()}.github.io', 'note': ''}]


def _state(conn, target, domain, pages):
    records = records_for(target['owner'], domain)
    if not pages:
        return {'status': 'pending', 'records': records, 'error': 'Publish to this environment first: GitHub Pages is switched on then.'}
    if (pages.get('cname') or '').lower() != domain:
        return {'status': 'pending', 'records': records, 'error': f'GitHub Pages is not set to {domain} yet.'}
    cert = (pages.get('https_certificate') or {}).get('state', '')
    if cert in CERT_FAILED:
        return {'status': 'error', 'records': records,
                'error': (pages.get('https_certificate') or {}).get('description') or 'GitHub could not issue the HTTPS certificate. Check the records, then remove the domain and add it again.'}
    if cert in CERT_READY:
        if not pages.get('https_enforced'):
            try:
                gh(conn, 'PUT', f'/repos/{target["owner"]}/{target["repo"]}/pages', {'cname': domain, 'https_enforced': True})
            except DeployError as e:
                return {'status': 'pending', 'records': records, 'error': f'The certificate is ready; HTTPS could not be switched on yet. ({e})'}
        return {'status': 'active', 'records': records, 'error': ''}
    return {'status': 'pending', 'records': records,
            'error': 'Waiting for the records to show and GitHub to issue the HTTPS certificate (minutes, sometimes a day).'}


def attach_domain(conn, target, env, domain):
    domain = _domain(domain)
    pages = _pages(conn, target['owner'], target['repo'])
    if pages and (pages.get('cname') or '').lower() != domain:
        gh(conn, 'PUT', f'/repos/{target["owner"]}/{target["repo"]}/pages', {'cname': domain})
        pages = _pages(conn, target['owner'], target['repo'])
    return _state(conn, target, domain, pages)


def domain_status(conn, target, env, domain):
    domain = _domain(domain)
    return _state(conn, target, domain, _pages(conn, target['owner'], target['repo']))


def detach_domain(conn, target, env, domain):
    pages = _pages(conn, target['owner'], target['repo'])
    if pages and pages.get('cname'):
        gh(conn, 'PUT', f'/repos/{target["owner"]}/{target["repo"]}/pages', {'cname': None})


def _domain(domain):
    try:
        return kit.clean_domain(domain)
    except ValueError as e:
        raise DeployError(str(e))
