"""Push the live site to GitHub: a copy of each environment's published site in a GitHub repository, whatever the host.

After every publish of an environment (switchable per environment) and on "Push now", the environment's published folder
becomes one commit on its branch ('main' for production, 'env/<id>' for the others by default), through the GitHub API
(features/_deploy_github.py: git blob SHAs worked out here, only new blobs sent, deleted files go). The commit message is
the publish note and who published. Pushes are listed with links to their commits; a failing push notifies once.

The token is a fine-grained personal access token saved encrypted (store.set_secret); the browser only ever sees its last
4 characters. An environment that needs sign-in is never pushed to a public repository unless someone said so for it.

    GET  /api/githubpush               the connection, repository, environments and the last pushes
    POST /api/githubpush/connect       {token, owner}
    POST /api/githubpush/disconnect
    GET  /api/githubpush/repos         the owner's repositories
    POST /api/githubpush/repo          {repo, create, private}
    POST /api/githubpush/settings      {envs: {id: {branch, auto, allowPublic}}}
    POST /api/githubpush/push          {env}: push now (a background job)
"""
import os
import sys
import threading
import time

from features import _deploy_github as gh
from features._deploy_http import DeployError, files_of

import delivery
import store

SECRET = 'GITHUB_PUSH_TOKEN'
SHARED_SECRET = 'DEPLOY_GITHUB_TOKEN'                 # the GitHub Pages host connection's token (features/deploy.py)
KEY, HISTORY, FAILING = 'githubpush/settings', 'githubpush/history', 'githubpush/failing'
PERMS = {'githubpush.manage': 'Connect GitHub and push the published site to it'}
CTX = None
_locks, _locks_lock = {}, threading.Lock()


def on_start(ctx):
    global CTX
    CTX = ctx
    health = sys.modules.get('features.health')
    if health and isinstance(getattr(health, 'KINDS', None), dict):
        health.KINDS.setdefault('github_push_failed', 'GitHub push failed')


def conf():
    c = {'owner': '', 'repo': '', 'private': None, 'envs': {}, **(store.get(KEY) or {})}
    c['envs'] = c.get('envs') or {}
    return c


def _save(c, note):
    store.put(KEY, {k: c[k] for k in ('owner', 'repo', 'private', 'envs')}, note=note)


def default_branch(env_id):
    return 'main' if env_id == CTX.PROD else f'env/{env_id}'


def env_conf(c, e):
    v = c['envs'].get(e['id']) or {}
    return {'branch': v.get('branch') or default_branch(e['id']), 'auto': v.get('auto', True) is not False,
            'allowPublic': bool(v.get('allowPublic'))}


def shared():
    """The GitHub Pages connection made in Hosting (features/deploy.py), if any: one GitHub connection serves both."""
    d = (store.get('deploy/settings') or {}).get('connections') or {}
    g = d.get('github')
    if not g or not store.secret(SHARED_SECRET):
        return None
    return {'owner': str((g.get('fields') or {}).get('owner') or ''), 'account': g.get('account', '')}


def token_source():
    return 'own' if store.secret(SECRET) else 'hosting' if shared() else ''


def conn(c=None):
    c = c or conf()
    token = store.secret(SECRET) or (store.secret(SHARED_SECRET) if shared() else None)
    if not token:
        return None
    out = {'token': token, 'owner': c['owner'] or (shared() or {}).get('owner', '')}
    if _test_base():
        out['_base'] = _test_base()
    return out


def _test_base():
    """Automated tests only (CMS_ALLOW_FILES=1): the address of a stub of the GitHub API."""
    return os.environ.get('CMS_TEST_GITHUB_API') if os.environ.get('CMS_ALLOW_FILES') == '1' else None


def _who(login):
    try:
        u = CTX.users().get(login) or {}
        return u.get('name') or login or 'someone'
    except Exception:
        return login or 'someone'


def _hist():
    return store.backend.get(HISTORY) or []


def _add_hist(row):
    with _locks_lock:
        h = _hist()
        h.insert(0, row)
        store.backend.put(HISTORY, h[:100])


def _notify_failure(env, message, name=''):
    failing = store.backend.get(FAILING) or {}
    if failing.get(env):
        return                                  # notify once per run of failures
    failing[env] = time.time()
    store.backend.put(FAILING, failing)
    health = sys.modules.get('features.health')
    if health and hasattr(health, 'notify'):
        try:
            health.notify('github_push_failed', f'Pushing {name or env} to GitHub failed', message, link='/admin/github')
        except Exception:
            pass


def _clear_failure(env):
    failing = store.backend.get(FAILING) or {}
    if failing.pop(env, None):
        store.backend.put(FAILING, failing)


def _lock(env):
    with _locks_lock:
        return _locks.setdefault(env, threading.Lock())


def push_env(env_id, by, trigger, note='', job=None):
    """Push one environment's published folder now. Returns the history row (ok or not); never raises."""
    c = conf()
    e = next((x for x in CTX.envs() if x['id'] == env_id), None)
    ec = env_conf(c, e) if e else {'branch': ''}
    row = {'id': f'{int(time.time() * 1000):x}', 'time': CTX.stamp(), 'env': env_id, 'envName': e['name'] if e else env_id,
           'branch': ec['branch'], 'repo': f'{c["owner"]}/{c["repo"]}' if c['repo'] else '', 'by': by, 'trigger': trigger,
           'ok': False, 'error': '', 'commit': '', 'url': '', 'uploaded': 0, 'deleted': 0, 'changed': False}
    try:
        if delivery.off():
            raise DeployError(delivery.WHY)
        if not e:
            raise DeployError('There is no such environment.')
        k = conn(c)
        if not k or not k['owner']:
            raise DeployError('Connect GitHub first.')
        c['owner'] = k['owner']
        if not c['repo']:
            raise DeployError('Choose the repository to push to.')
        folder = CTX.env_dir(env_id)
        if not folder.exists() or not any(folder.iterdir()):
            raise DeployError(f'Nothing is published to {e["name"]} yet.')
        with _lock(env_id):
            repo = gh.get_repo(k, c['owner'], c['repo'])
            if not repo:
                raise DeployError(f'The repository {c["owner"]}/{c["repo"]} is gone, or the token cannot see it.')
            if not repo.get('private') and e.get('auth') and not ec['allowPublic']:
                raise DeployError(f'{e["name"]} needs sign-in, and {c["owner"]}/{c["repo"]} is public: pushing would show it to '
                                  f'everyone. Make the repository private, or allow it for {e["name"]}.')
            msg = (note.strip() or f'Published to {e["name"]}') + f'\n\nPublished to {e["name"]} by {_who(by)} with Covation Labs CMS.'
            step = (lambda s, d, n: job.step(f'{s}', d, n)) if job else (lambda *a: None)
            res = gh.push(k, c['owner'], c['repo'], ec['branch'], files_of(folder), msg, step)
        row.update(ok=True, commit=res['commit'], url=res['url'], uploaded=res['uploaded'], deleted=res['deleted'], changed=res['changed'])
        _clear_failure(env_id)
        if res['changed']:
            store.log('pushed', 'github:' + env_id, f'Pushed {e["name"]} to GitHub {row["repo"]} ({ec["branch"]}, {res["commit"][:7]})')
    except DeployError as err:
        row['error'] = str(err)
        _notify_failure(env_id, str(err), row['envName'])
    except Exception as err:
        row['error'] = f'The push stopped unexpectedly ({type(err).__name__}).'
        sys.stderr.write(f'GitHub push of {env_id} failed: {type(err).__name__}\n')
        _notify_failure(env_id, row['error'], row['envName'])
    _add_hist(row)
    return row


def after_publish(env, entry, ctx):
    c = conf()
    if delivery.off() or not c['repo'] or not conn(c):
        return
    e = next((x for x in ctx.envs() if x['id'] == env), None)
    if not e or not env_conf(c, e)['auto']:
        return
    by, note = entry.get('user', ''), entry.get('note', '')
    branch = env_conf(c, e)['branch']

    def work(job):
        row = push_env(env, by, 'auto', note, job)
        done = {'state': 'done' if row['ok'] else 'failed',
                'note': row.get('error') or (f'{row.get("changed", 0)} files changed, commit {str(row.get("commit") or "")[:7]}'
                                             if row.get('changed') else 'Nothing changed: no new commit')}
        entry['github'] = {**entry.get('github', {}), **done}
        try:
            ctx.save_entry(entry)
        except Exception:
            pass
        return _job_result(row)
    j = ctx.jobs.start(f'Pushing {e["name"]} to GitHub', work, by)
    entry['github'] = {'job': j.id, 'repo': f'{c["owner"]}/{c["repo"]}', 'branch': branch}
    try:
        ctx.save_entry(entry)                          # the publish checklist follows the push from the log entry
    except Exception:
        pass


def planned(env):
    """(repo, branch) when a publish to env pushes to GitHub on its own, else None: the publish checklist shows the row."""
    try:
        c = conf()
        if not c['repo'] or not conn(c):
            return None
        e = next((x for x in CTX.envs() if x['id'] == env), None)
        ec = env_conf(c, e) if e else None
        return (f'{c["owner"]}/{c["repo"]}', ec['branch']) if ec and ec['auto'] else None
    except Exception:
        return None


def _job_result(row):
    if not row['ok']:
        raise RuntimeError(row['error'])
    return row


# ---------------------------------------------------------------- admin API

def _state():
    c = conf()
    src = token_source()
    st = store.secret_status().get(SECRET if src == 'own' else SHARED_SECRET) or {} if src else {}
    if not c['owner'] and src == 'hosting':
        c['owner'] = shared()['owner']
    hist = _hist()
    envs = []
    for e in CTX.envs():
        ec = env_conf(c, e)
        last = next((r for r in hist if r['env'] == e['id']), None)
        envs.append({'id': e['id'], 'name': e['name'], 'auth': bool(e.get('auth')), **ec, 'defaultBranch': default_branch(e['id']),
                     'published': CTX.env_dir(e['id']).exists(), 'last': last})
    return {'connected': bool(src), 'source': src, 'tokenLast4': st.get('last4', ''), 'tokenSaved': st.get('updated'), 'owner': c['owner'],
            'repo': c['repo'], 'private': c.get('private'),
            'repoUrl': f'https://github.com/{c["owner"]}/{c["repo"]}' if c['owner'] and c['repo'] else '',
            'envs': envs, 'history': hist[:30]}


def api_get(h, login):
    h.json(_state())


def api_connect(h, login):
    b = h.body_json()
    token, owner = str(b.get('token') or '').strip(), str(b.get('owner') or '').strip().lstrip('@')
    c = conf()
    existing = (conn(c) or {}).get('token')
    if not token and not existing:
        return h.fail('Paste the access token.')
    k = {'token': token or existing, 'owner': owner}
    if _test_base():
        k['_base'] = _test_base()
    try:
        gh.owner_of(k)
        who = gh.check(k)
    except DeployError as e:
        return h.fail(str(e))
    if not who['ok']:
        return h.fail(who['error'])
    if token:
        store.set_actor(login)
        store.set_secret(SECRET, token)
    if owner.lower() != (c['owner'] or (shared() or {}).get('owner', '')).lower():
        c.update(repo='', private=None)
    c['owner'] = owner
    _save(c, f'Connected GitHub ({who["account"]})')
    h.json({**_state(), 'account': who['account']})


def api_disconnect(h, login):
    store.set_actor(login)
    store.set_secret(SECRET, None)
    h.json(_state())


def api_repos(h, login):
    c = conf()
    k = conn(c)
    if not k:
        return h.fail('Connect GitHub first.')
    try:
        h.json({'repos': gh.list_repos(k, c['owner'], 500)})
    except DeployError as e:
        h.fail(str(e))


def api_repo(h, login):
    b = h.body_json()
    c = conf()
    k = conn(c)
    if not k:
        return h.fail('Connect GitHub first.')
    name = str(b.get('repo') or '').strip()
    if not gh.valid_repo(name):
        return h.fail('Repository names use letters, numbers, dots, dashes and underscores.')
    try:
        r = gh.get_repo(k, c['owner'], name)
        if b.get('create'):
            if r:
                return h.fail(f'{c["owner"]}/{name} already exists. Choose it from the list instead.')
            r = gh.create_repo(k, c['owner'], name, b.get('private', True) is not False,
                               'The published website, pushed by Covation Labs CMS')
        elif not r:
            return h.fail(f'There is no repository {c["owner"]}/{name}, or the token cannot see it.')
        for branch in {r.get('default_branch') or 'main', *(env_conf(c, e)['branch'] for e in CTX.envs())}:
            if not b.get('create') and gh.holds_cms(k, c['owner'], name, branch):
                return h.fail(gh.cms_words(c['owner'], name, branch))
    except DeployError as e:
        return h.fail(str(e))
    c.update(repo=r.get('name') or name, private=bool(r.get('private')))
    _save(c, f'GitHub repository: {c["owner"]}/{c["repo"]}')
    h.json(_state())


def api_settings(h, login):
    b = h.body_json()
    c = conf()
    ids = {e['id'] for e in CTX.envs()}
    for env_id, v in (b.get('envs') or {}).items():
        if env_id not in ids or not isinstance(v, dict):
            continue
        cur = dict(c['envs'].get(env_id) or {})
        if 'branch' in v:
            br = str(v['branch'] or '').strip()
            if br and not gh.valid_branch(br):
                return h.fail(f'"{br}" is not a branch name git accepts.')
            cur['branch'] = br
        if 'auto' in v:
            cur['auto'] = bool(v['auto'])
        if 'allowPublic' in v:
            cur['allowPublic'] = bool(v['allowPublic'])
        c['envs'][env_id] = cur
    branches = [env_conf(c, e)['branch'] for e in CTX.envs()]
    if len(set(branches)) != len(branches):
        return h.fail('Each environment needs its own branch.')
    _save(c, 'Changed GitHub push settings')
    h.json(_state())


def api_push(h, login):
    env = str(h.body_json().get('env') or '')
    if env not in [e['id'] for e in CTX.envs()]:
        return h.fail('There is no such environment.')
    if not conf()['repo'] or not conn():
        return h.fail('Connect GitHub and choose a repository first.')
    job = CTX.jobs.start(f'Pushing {env} to GitHub', lambda j: _job_result(push_env(env, login, 'manual', '', j)), login)
    h.json({'job': job.id})


ROUTES = {
    ('GET', 'githubpush'): ('githubpush.manage', api_get),
    ('POST', 'githubpush/connect'): ('githubpush.manage', api_connect),
    ('POST', 'githubpush/disconnect'): ('githubpush.manage', api_disconnect),
    ('GET', 'githubpush/repos'): ('githubpush.manage', api_repos),
    ('POST', 'githubpush/repo'): ('githubpush.manage', api_repo),
    ('POST', 'githubpush/settings'): ('githubpush.manage', api_settings),
    ('POST', 'githubpush/push'): ('githubpush.manage', api_push),
}
