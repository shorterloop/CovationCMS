"""Hosting: every publish goes up to the chosen static host by itself (Settings › Hosting and domain).

The host providers are features/_deploy_<id>.py (the contract is in features/_deploy_http.py); every one that defines
PROVIDER is found here, so a new host needs no change to this file. The person connects once (pastes a token), picks a
project name, and from then on:

  * every CMS environment has its own project/site on the host: '<base>' for production, '<base>-<env id>' for the others,
    made by ensure_target (nobody makes them by hand);
  * after every publish, promote or going back (after_publish), "Deploy now" and "Retry", the environment's published
    folder is deployed: one deploy at a time per environment, queued, as a background job with stages and progress,
    uploading only what the host does not hold yet. A failed deploy leaves the previous version live and sends one
    notification (Website health);
  * the production domain (Settings customDomain) and each environment's own domain are added on the host, and their
    status is polled until the host says they are active, with the DNS records the host asks for. When the domain's DNS is
    on Cloudflare, an optional Cloudflare DNS connection adds those records itself (features/_dns_cloudflare.py);
  * Cloudflare, for hosting and DNS both, can be connected by signing in there instead of pasting tokens
    (features/_cloudflare_auth.py). A connection made that way has 'signIn': True and no secret of its own;
  * an environment that needs sign-in is never put on a public host unless the owner ticks "make it public" for it.

Storage: the connection's secret fields are saved with store.set_secret (encrypted); the browser only sees their last four
characters. The rest lives in the store: 'deploy/settings' (connections without secrets, project name, choices) and
'deploy/state/<provider>/<env>' (the host project, the domain's state, the deploy history; quiet: no activity entries).
Test mode only (CMS_ALLOW_FILES=1): CMS_DEPLOY_BASE_<PROVIDER>, CMS_DEPLOY_BASE_CFDNS and CMS_DEPLOY_BASE_DOH point the API
calls at stub servers, and CMS_DEPLOY_POLL / CMS_DEPLOY_WAIT shorten the waits.
"""
import delivery
import importlib
import os
import pathlib
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse

from features import _cloudflare_auth as cfauth
from features import _deploy_http as http
from features import _dns_cloudflare as cfdns

HERE = pathlib.Path(__file__).resolve().parent
CTX = None
PICKER = ('cms', 'cloudflare', 'firebase', 'vercel', 'netlify', 'aws', 'github', 'other')
PROD = 'production'
HISTORY = 25
DEPLOY_TIMEOUT = 30 * 60
SETTINGS_KEY = 'deploy/settings'
QUEUE_KEY = 'deploy/queue'
DNS_SECRET = 'DEPLOY_DNS_CLOUDFLARE_TOKEN'
TRIGGERS = {'publish': 'Published', 'promote': 'Moved on', 'rollback': 'Went back', 'manual': 'Deploy now', 'retry': 'Retry',
            'connect': 'Connected', 'project': 'New project name', 'public': 'Made public',
            'restart': 'Restarted after the server restarted'}

_mods = {}                 # provider id -> module
_load_errors = []
_qlock = threading.RLock()
_queue = {}                # env id -> {'job': Job, 'pending': (trigger, by) or None, 'provider': id}
_dom_lock = threading.Lock()
_poller = None
_setup_job = None           # the last 'Setting up hosting' job (projects, domains, first deploys after connecting)


def test_mode():
    return os.environ.get('CMS_ALLOW_FILES') == '1'


def _num(name, default):
    try:
        return float(os.environ[name]) if test_mode() and os.environ.get(name) else default
    except ValueError:
        return default


# ================================================================ providers

def discover():
    """Import every features/_deploy_*.py that defines PROVIDER (new files are picked up on the next call)."""
    for f in sorted(HERE.glob('_deploy_*.py')):
        if f.stem == '_deploy_http' or any(getattr(m, '__file__', '') == str(f) for m in _mods.values()):
            continue
        try:
            m = importlib.import_module(f'features.{f.stem}')
        except Exception:
            msg = f'{f.name}: {traceback.format_exc(limit=2)}'
            if msg not in _load_errors:
                _load_errors.append(msg)
                sys.stderr.write(f'Host provider {f.name} did not load:\n{traceback.format_exc()}\n')
            continue
        p = getattr(m, 'PROVIDER', None)
        if isinstance(p, dict) and p.get('id') and all(callable(getattr(m, fn, None)) for fn in ('check', 'ensure_target', 'deploy')):
            _mods[str(p['id'])] = m
    return _mods


def meta(pid):
    p = _mods[pid].PROVIDER
    fields = [{k: f.get(k, '') for k in ('key', 'label', 'secret', 'required', 'help', 'placeholder', 'multiline')} for f in p.get('fields', [])]
    m = _mods[pid]
    return {'id': pid, 'name': p.get('name', pid), 'short': p.get('short', ''), 'fields': fields, 'docs': p.get('docs', ''),
            'domains': bool(p.get('domains')) and callable(getattr(m, 'attach_domain', None)), 'address': p.get('address', ''),
            'protects': callable(getattr(m, 'protect', None))}


def candidates(pick):
    """The providers that serve one choice of the Domain screen's host picker ('other': every provider not in the picker)."""
    discover()
    known = [x for x in PICKER if x not in ('cms', 'other')]
    if pick == 'cms' or pick not in PICKER:
        return []
    if pick == 'other':
        return sorted(p for p in _mods if not any(p == k or p.startswith(k + '-') for k in known))
    return sorted((p for p in _mods if p == pick or p.startswith(pick + '-')), key=lambda p: (p != pick, p))


# ================================================================ saved settings and secrets

def conf():
    c = CTX.store.get(SETTINGS_KEY, {}) or {}
    c.setdefault('connections', {})
    c.setdefault('auto', True)
    c.setdefault('public', {})
    c.setdefault('dns', {})
    c.setdefault('project', '')
    return c


def save_conf(c, note=''):
    CTX.store.put(SETTINGS_KEY, c, note)


def secret_name(pid, key):
    return 'DEPLOY_' + re.sub(r'[^A-Z0-9]+', '_', f'{pid}_{key}'.upper())


def pick():
    s = CTX.settings()
    return s.get('hostingProvider') or 'cms'


def active(pk=None):
    """The connected provider serving the host chosen in the picker, or None."""
    c = conf()
    for pid in candidates(pk or pick()):
        if pid in c['connections']:
            return pid
    return None


def project_base():
    c = conf()
    return c.get('project') or CTX.slug(CTX.settings().get('siteName') or 'site')[:40] or 'site'


def conn_of(pid):
    """The connection with its secrets, for the provider calls only (never sent to the browser, never logged)."""
    c = conf()['connections'].get(pid)
    if c is None:
        return None
    out = dict(c.get('fields') or {})
    for f in _mods[pid].PROVIDER.get('fields', []):
        if f.get('secret') and not c.get('signIn'):
            out[f['key']] = CTX.store.secret(secret_name(pid, f['key'])) or ''
    if c.get('signIn'):
        out.update(cfauth.conn())
    out['project'] = str(out.get('project') or '').strip() or project_base()     # a provider may ask for it as a field
    out['_site'] = CTX.settings().get('siteName', '')
    base = os.environ.get('CMS_DEPLOY_BASE_' + re.sub(r'[^A-Z0-9]', '_', pid.upper())) if test_mode() else None
    if base:
        out['_base'] = base
        out['_poll'], out['_wait'] = 0.05, _num('CMS_DEPLOY_WAIT', 600)
    return out


def missing_key(pid, conn):
    """A secret field the provider needs is empty: say why, instead of sending the host an empty key."""
    prov = _mods[pid].PROVIDER
    if conn.get('_error'):
        raise http.DeployError(conn['_error'])
    for f in prov.get('fields', []):
        if f.get('secret') and f.get('required') and not conn.get(f['key']):
            where = 'Settings › Hosting and domain'
            if CTX.store.secret_unreadable(secret_name(pid, f['key'])):
                raise http.DeployError(f'The saved {prov["name"]} {f["label"]} cannot be opened: it was saved with an encryption '
                                       f'key this server no longer has. Enter the {f["label"]} again in {where}, then retry.')
            raise http.DeployError(f'No {prov["name"]} {f["label"]} is saved. Enter it in {where}, then retry.')


def dns_conn():
    tok = CTX.store.secret(DNS_SECRET)
    if not tok and (conf()['dns'].get('off') or not cfauth.ready()):
        return None
    out = {'token': tok} if tok else cfauth.conn()
    return dns_base(out)


def _plain_keys():
    """Connection fields that are not secret with any host (owner, user, host, region…): people see them as they typed them."""
    secret, plain = set(), set()
    for m in list(_mods.values()):
        for f in m.PROVIDER.get('fields', []):
            (secret if f.get('secret') else plain).add(f.get('key'))
    return plain - secret


def scrub(text, *conns):
    """Words for people: no secret, no .html (pages are named by their address)."""
    text = str(text or '')
    keep = _plain_keys() | {'project', 'account', 'team'}
    for c in conns:
        for k, v in (c or {}).items():
            if v and isinstance(v, str) and len(v) >= 4 and not k.startswith('_') and k not in keep:
                text = text.replace(v, '••••')
    text = re.sub(r'(?<![\w/.-])/?([\w./-]*?)index\.html?\b', lambda m: '/' + m.group(1), text)
    text = re.sub(r'(?<![\w/.-])/?([\w./-]+)\.html?\b', lambda m: '/' + m.group(1) + '/', text)
    return text[:600]


# ================================================================ environments

def envs():
    out = []
    for e in CTX.envs():
        prod = e['id'] == PROD
        out.append({'id': e['id'], 'name': e['name'], 'production': prod, 'auth': bool(e.get('auth')) and not prod,
                    'domain': (e.get('domain') or '').strip().lower()})
    return out


def env_of(env_id):
    return next((e for e in envs() if e['id'] == env_id), None)


def eligible(e, pid=None):
    """May this environment go on the host? Ones behind sign-in stay here unless the owner made them public there."""
    if not e['auth']:
        return True
    return bool(conf()['public'].get(e['id']))


def state_key(pid, env_id):
    return f'deploy/state/{pid}/{env_id}'


def env_state(pid, env_id):
    st = CTX.store.get(state_key(pid, env_id), {}) or {}
    st.setdefault('history', [])
    st.setdefault('domain', {})
    return st


def save_state(pid, env_id, st):
    CTX.store.put(state_key(pid, env_id), st)


def ensure(pid, e, conn=None):
    """The host project for one environment, made on first use (and again when the project name changes)."""
    st = env_state(pid, e['id'])
    base = project_base()
    if st.get('target') and st.get('base') == base:
        return st['target']
    conn = conn or conn_of(pid)
    t = _mods[pid].ensure_target(conn, {**e})
    st = env_state(pid, e['id'])
    if st.get('target') and st.get('base') != base:
        st['domain'] = {}                     # a new project: its domain is added again
    st['target'], st['base'] = t, base
    save_state(pid, e['id'], st)
    if e['production']:
        _remember_address(t)
    return t


def _remember_address(t):
    """The production project's own address is what the domain's CNAME points at (Settings › Hosting and domain, step 3)."""
    host = t.get('host') or urllib.parse.urlparse(t.get('url') or '').hostname or ''
    if not host:
        return
    s = CTX.load_json(CTX.DATA / 'settings.json', {})
    if s.get('cnameTarget') != host:
        s['cnameTarget'] = host
        CTX.save_json(CTX.DATA / 'settings.json', s)


# ================================================================ deploying

def notify(title, body):
    try:
        from features import health
        health.notify('deploy_failed', title, body, '/admin/settings/domain')
    except Exception:
        pass


def enqueue(env_id, trigger, by=''):
    """Start a deploy of env_id, or queue one behind the running deploy. Returns the job id."""
    delivery.check()
    pid = active()
    if not pid:
        raise ValueError('Connect a host first')
    e = env_of(env_id)
    if not e:
        raise ValueError(f'There is no environment called {env_id}')
    if not eligible(e):
        raise ValueError(f'{e["name"]} needs sign-in, so it stays on this server. Tick "Make it public" to put it on the host.')
    with _qlock:
        q = _queue.get(env_id)
        if q and q['job'] and q['job'].state == 'running' and not q.get('closed'):
            q['pending'] = (trigger, by)
            _remember(env_id, pending={'trigger': trigger, 'by': by, 'since': CTX.stamp()})
            return q['job'].id
        q = _queue[env_id] = {'pending': (trigger, by), 'provider': pid, 'job': None}
        _remember(env_id, pending={'trigger': trigger, 'by': by, 'since': CTX.stamp()}, running=None)
        q['job'] = CTX.jobs.start(f'Deploying {e["name"]} to {_mods[pid].PROVIDER.get("name", pid)}', lambda job: _work(job, env_id), by)
        return q['job'].id


def _remember(env_id, clear=False, stage=None, **parts):
    """The queue as the store keeps it ('deploy/queue': {env: {'pending': {...}, 'running': {...}}}), so a deploy that was
    waiting or running when the server stopped starts again after it restarts (see resume()). Written on every change of
    state and of stage, never per file."""
    try:
        with _qlock:
            q = CTX.store.get(QUEUE_KEY, {}) or {}
            row = q.get(env_id) or {}
            if clear:
                q.pop(env_id, None)
            else:
                for k, v in parts.items():
                    if v is None:
                        row.pop(k, None)
                    else:
                        row[k] = v
                if stage is not None and row.get('running'):
                    row['running']['stage'] = stage
                if row:
                    q[env_id] = row
                else:
                    q.pop(env_id, None)
            CTX.store.put(QUEUE_KEY, q)
    except Exception:
        sys.stderr.write(f'Could not save the deploy queue:\n{traceback.format_exc(limit=2)}\n')


def leftovers():
    """At start, before anything can be deployed: what the queue held when the server stopped. The store's copy is emptied."""
    q = CTX.store.get(QUEUE_KEY, {}) or {}
    if q:
        CTX.store.put(QUEUE_KEY, {})
    return q


def resume(q):
    """After a restart: every deploy that was queued or running starts again, marked as restarted."""
    out = []
    for env_id, row in q.items():
        was = row.get('running') or row.get('pending') or {}
        try:
            out.append(enqueue(env_id, 'restart', was.get('by', '')))
        except ValueError as err:              # no host any more, or the environment is gone or private: say so in its history
            pid = active()
            if pid and env_of(env_id):
                st = env_state(pid, env_id)
                st['history'] = ([{'id': os.urandom(5).hex(), 'time': CTX.stamp(), 'trigger': 'restart', 'by': was.get('by', ''),
                                   'state': 'failed', 'provider': pid, 'error': scrub(str(err)), 'seconds': 0}] + st['history'])[:HISTORY]
                save_state(pid, env_id, st)
    return out


def _work(job, env_id):
    runs, last = 0, None
    while True:
        with _qlock:
            q = _queue.get(env_id) or {}
            nxt = q.get('pending')
            q['pending'] = None
            if not nxt:
                q['closed'] = True                 # a deploy asked for from now on starts a new job
                _remember(env_id, clear=True)
                break
            _remember(env_id, pending=None, running={'trigger': nxt[0], 'by': nxt[1], 'since': CTX.stamp(), 'stage': 'Starting'})
        trigger, by = nxt
        pid = active()
        e = env_of(env_id)
        if not pid or not e or not eligible(e):
            continue
        runs += 1
        last = deploy_once(job, pid, e, trigger, by)
    went_live(env_id, job, last)
    if last and last['state'] == 'failed':
        raise RuntimeError(last['error'])         # the job shows failed
    return {'env': env_id, 'runs': runs, 'url': (last or {}).get('url', '')}


def went_live(env_id, job, last):
    """After the deploy of the publishes that started this job: tell search engines (features after_live), or, when it
    failed, note on their checklist that nothing new is live."""
    try:
        entries = [x for x in CTX.publish_log()[:30] if x.get('env') == env_id and (x.get('hosting') or {}).get('job') == job.id
                   and not x.get('announced')]
    except Exception:
        return
    for x in reversed(entries):
        x['hosting'] = {**x['hosting'], 'state': 'done' if last and last.get('state') == 'done' else 'failed'}
        if last and last.get('state') == 'done':
            job.step('Telling search engines')
            CTX.features.after_live(env_id, x, CTX)
        else:
            x['announced'] = True
            if env_id == CTX.PROD:
                for k in ('indexnow', 'bing', 'google'):
                    x.setdefault('search', {})[k] = {'state': 'skipped', 'note': 'The deploy failed, so nothing new is live'}
            try:
                CTX.save_entry(x)
            except Exception:
                pass


SECRETISH = re.compile(r'token|secret|password|passwd|credential|auth|(^|_)key$|Key$', re.I)


def _target_update(res, conn=None):
    """The 'target' keys a provider hands back after a deploy or a domain check, safe to store: JSON-able, no secrets."""
    t = res.get('target') if isinstance(res, dict) else None
    if not isinstance(t, dict):
        return {}
    secrets = {v for k, v in (conn or {}).items() if isinstance(v, str) and len(v) >= 4 and not k.startswith('_')
               and k not in ('project', 'account', 'team', 'region')}
    out = {}
    for k, v in t.items():
        if not isinstance(k, str) or SECRETISH.search(k):
            continue
        try:
            text = http.json.dumps(v)
        except (TypeError, ValueError):
            continue
        if any(s in text for s in secrets):
            continue
        out[k] = v
    return out


def merge_target(pid, env_id, res, conn=None):
    """Merge a result's 'target' into the stored target of one environment; returns the stored target."""
    upd = _target_update(res, conn)
    st = env_state(pid, env_id)
    if upd and st.get('target') is not None:
        st['target'].update(upd)
        save_state(pid, env_id, st)
    return st.get('target') or {}


def deploy_once(job, pid, e, trigger, by):
    started = time.time()
    entry = {'id': os.urandom(5).hex(), 'time': CTX.stamp(), 'trigger': trigger, 'by': by or '', 'state': 'running',
             'provider': pid}
    conn = None
    tmp = None
    deadline = started + _num('CMS_DEPLOY_TIMEOUT', DEPLOY_TIMEOUT)

    def progress(stage, done=0, total=0):
        if time.time() > deadline:
            raise http.DeployError(f'The deploy took longer than {int((deadline - started) // 60) or 1} minutes and was stopped. The site that was live stays live.')
        if stage != job.message:
            _remember(e['id'], stage=str(stage))
        job.step(str(stage), done, total)

    try:
        conn = conn_of(pid)
        missing_key(pid, conn)
        folder = CTX.env_dir(e['id'])
        if not folder.is_dir() or not any(folder.iterdir()):
            raise http.DeployError(f'Nothing is published to {e["name"]} yet. Publish first.')
        progress('Getting the project ready')
        target = ensure(pid, e, conn)
        progress('Copying the published site')
        tmp = pathlib.Path(tempfile.mkdtemp(prefix='cms-deploy-'))
        with CTX.lock:                             # a publish replaces the folder: copy it whole, between publishes
            shutil.copytree(folder, tmp / 'site', symlinks=False)
        files = http.files_of(tmp / 'site')
        entry['files'] = len(files)
        try:
            res = _mods[pid].deploy(conn, target, {**e}, files, progress)
        except http.DeployError as err:
            if err.status != 404:
                raise
            st = env_state(pid, e['id'])          # the project was removed on the host: make it again, once
            st.pop('target', None)
            save_state(pid, e['id'], st)
            target = ensure(pid, e, conn)
            res = _mods[pid].deploy(conn, target, {**e}, files, progress)
        target = merge_target(pid, e['id'], res, conn) or target
        entry.update(state='done', uploaded=int(res.get('uploaded', 0)), skipped=int(res.get('skipped', 0)),
                     url=str(res.get('url') or target.get('url') or ''), deployId=str(res.get('id') or ''))
        job.step(f'Live: {entry["uploaded"]} uploaded, {entry["skipped"]} unchanged', 1, 1)
    except Exception as err:
        msg = str(err) if isinstance(err, (http.DeployError, ValueError)) else f'Something went wrong ({type(err).__name__}).'
        if not isinstance(err, (http.DeployError, ValueError)):
            sys.stderr.write(f'Deploy of {e["id"]} failed:\n{traceback.format_exc(limit=4)}\n')
        entry.update(state='failed', error=scrub(msg, conn))
        job.log(entry['error'])
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    entry['seconds'] = round(time.time() - started, 1)
    st = env_state(pid, e['id'])
    st['history'] = ([entry] + st['history'])[:HISTORY]
    save_state(pid, e['id'], st)
    if entry['state'] == 'failed':
        name = _mods[pid].PROVIDER.get('name', pid)
        notify(f'{e["name"]} did not go up to {name}', f'{entry["error"]} The version that was live before stays live. Open Settings › Hosting and domain to retry.')
        return entry
    try:
        sync_domain(pid, e, conn)
    except Exception:
        sys.stderr.write(f'Domain check after deploy failed:\n{traceback.format_exc(limit=3)}\n')
    return entry


# ================================================================ domains

def sync_domain(pid, e, conn=None, force=False):
    """Add the environment's domain on the host when it is new or changed, then read its status."""
    m = _mods.get(pid)
    if not m or not callable(getattr(m, 'attach_domain', None)) or not eligible(e):
        return None
    with _dom_lock:
        st = env_state(pid, e['id'])
        want = e['domain'] if not e['production'] else (CTX.settings().get('customDomain') or '').strip().lower()
        d = st.get('domain') or {}
        if not st.get('target'):
            return d
        conn = conn or conn_of(pid)
        try:
            if d.get('name') and d['name'] != want and callable(getattr(m, 'detach_domain', None)) and d.get('attached'):
                try:
                    m.detach_domain(conn, st['target'], {**e}, d['name'])
                except http.DeployError:
                    pass
            if not want:
                st['domain'] = {}
                save_state(pid, e['id'], st)
                return {}
            if d.get('name') != want or not d.get('attached') or force and d.get('status') == 'error':
                d = {'name': want, 'attached': False, 'since': time.time()}
                ds = m.attach_domain(conn, st['target'], {**e}, want)
                d['attached'] = True
            elif d.get('status') != 'active' or force:
                ds = m.domain_status(conn, st['target'], {**e}, want)
            else:
                return d
            st['target'].update(_target_update(ds, conn))
            d.update(status=ds.get('status') or 'pending', records=_records(ds.get('records') or [], want),
                     error=scrub(ds.get('error') or '', conn), checked=time.time())
            d.setdefault('since', time.time())
        except http.DeployError as err:
            d.update(name=want, status='error', error=scrub(str(err), conn), checked=time.time())
        st['domain'] = d
        save_state(pid, e['id'], st)
    auto_dns(pid, e)
    return d


def _records(recs, domain):
    try:
        from features.sitewide import apex_of
        apex = apex_of(domain)
    except Exception:
        apex = '.'.join(domain.split('.')[-2:])
    out = []
    for r in recs:
        name = str(r.get('name') or '').strip().rstrip('.').lower()
        if name in ('', '@'):
            name = apex
        elif not (name == apex or name.endswith('.' + apex)):
            name = f'{name}.{apex}'
        out.append({'type': str(r.get('type') or '').upper(), 'name': name, 'value': str(r.get('value') or '').rstrip('.'),
                    'note': str(r.get('note') or '')})
    return out


def auto_dns(pid, e, confirmed=()):
    """With Cloudflare DNS connected: add the records the host asked for. Conflicts wait for the owner."""
    dc = dns_conn()
    if not dc:
        return None
    st = env_state(pid, e['id'])
    d = st.get('domain') or {}
    if not d.get('records') or d.get('status') == 'active' and not confirmed:
        return None
    c = conf()
    made = c['dns'].setdefault('made', {})
    try:
        res = cfdns.apply(dc, d['records'], made, set(confirmed))
    except http.DeployError as err:
        res = {'done': [], 'conflicts': [], 'error': scrub(str(err), dc)}
    c = conf()
    c['dns']['made'] = {**c['dns'].get('made', {}), **made}
    save_conf(c)
    st = env_state(pid, e['id'])
    st.setdefault('domain', {})['dns'] = {'done': [{k: r.get(k) for k in ('type', 'name', 'value', 'state')} for r in res['done']],
                                          'conflicts': res['conflicts'], 'error': res['error'], 'time': time.time()}
    save_state(pid, e['id'], st)
    return res


def poll_once():
    pid = active()
    if not pid or delivery.off():
        return
    for e in envs():
        if not eligible(e):
            continue
        st = env_state(pid, e['id'])
        if not st.get('target'):
            continue
        d = st.get('domain') or {}
        want = e['domain'] if not e['production'] else (CTX.settings().get('customDomain') or '').strip().lower()
        if (d.get('name') or '') != want:
            sync_domain(pid, e)
        elif d.get('status') == 'pending':
            age = time.time() - d.get('since', time.time())
            every = _num('CMS_DEPLOY_POLL', 60) if age < 3600 else 600
            if time.time() - d.get('checked', 0) >= every:
                sync_domain(pid, e)


def _poll_loop():
    while True:
        time.sleep(max(0.5, _num('CMS_DEPLOY_POLL', 60)))
        try:
            poll_once()
        except Exception:
            sys.stderr.write(f'Hosting domain check failed:\n{traceback.format_exc(limit=3)}\n')


def setup(pid, by, trigger='connect'):
    """After connecting (or a new project name): make every environment's project, add domains, deploy what is published."""
    def work(job):
        conn = conn_of(pid)
        made = []
        for e in envs():
            if not eligible(e):
                continue
            job.step(f'Getting {e["name"]} ready on the host')
            try:
                ensure(pid, e, conn)
                made.append(e['id'])
            except http.DeployError as err:
                st = env_state(pid, e['id'])
                st['setupError'] = scrub(str(err), conn)
                save_state(pid, e['id'], st)
                continue
            st = env_state(pid, e['id'])
            if st.pop('setupError', None):
                save_state(pid, e['id'], st)
            sync_domain(pid, e, conn)
            folder = CTX.env_dir(e['id'])
            if folder.is_dir() and any(folder.iterdir()):
                enqueue(e['id'], trigger, by)
        return {'envs': made}
    global _setup_job
    _setup_job = CTX.jobs.start('Setting up hosting', work, by)
    return _setup_job.id


# ================================================================ hooks

def on_start(ctx):
    global CTX, _poller
    CTX = cfauth.CTX = ctx
    for key in ('deploy/state/', QUEUE_KEY):
        if key not in ctx.store.QUIET:
            ctx.store.QUIET = tuple(ctx.store.QUIET) + (key,)
    discover()
    if _poller is None:
        _poller = threading.Thread(target=_poll_loop, daemon=True, name='hosting-domains')
        _poller.start()

        try:
            left = leftovers()
        except Exception:
            left = {}
            sys.stderr.write(f'Could not read the deploy queue:\n{traceback.format_exc(limit=3)}\n')

        def later():
            time.sleep(_num('CMS_DEPLOY_RESUME_DELAY', 3))     # the server is listening by then
            try:
                resume(left)
            except Exception:
                sys.stderr.write(f'Could not restart the deploy queue:\n{traceback.format_exc(limit=3)}\n')
        if left:
            threading.Thread(target=later, daemon=True, name='hosting-resume').start()


def after_publish(env, entry, ctx):
    pid = active()
    if not pid or not conf()['auto']:
        return
    e = env_of(env)
    if not e or not eligible(e):
        return
    trigger = 'rollback' if entry.get('rollback') else 'promote' if entry.get('promoted') else 'publish'
    try:
        job = enqueue(env, trigger, entry.get('user', ''))
    except ValueError:
        return
    entry['hosting'] = {'provider': pid, 'job': job}
    try:
        ctx.save_entry(entry)
    except Exception:
        pass


def on_purge(ctx):
    with _qlock:
        _queue.clear()


# ================================================================ admin API

def _secret_view(pid):
    status = CTX.store.secret_status()
    out = {}
    for f in _mods[pid].PROVIDER.get('fields', []):
        if f.get('secret'):
            s = status.get(secret_name(pid, f['key']))
            out[f['key']] = {'set': bool(s), 'last4': (s or {}).get('last4') or '',
                             'unreadable': bool(s) and CTX.store.secret_unreadable(secret_name(pid, f['key']))}
    return out


def _job_view(env_id):
    q = _queue.get(env_id)
    if not q or not q.get('job'):
        return None
    j = q['job'].public()
    if j['state'] != 'running' and time.time() - (q['job'].finished or 0) > 30:
        return None
    return {'id': j['id'], 'state': j['state'], 'stage': j['message'], 'done': j['done'], 'total': j['total'],
            'seconds': j['seconds'], 'queued': bool(q.get('pending')) and j['state'] == 'running'}


def status(h, login, pk=None):
    discover()
    c = conf()
    pk = pk if pk in PICKER else pick()
    pid = active(pk)
    cands = candidates(pk)
    conns = {}
    for p in cands:
        x = c['connections'].get(p)
        if x:
            conns[p] = {'signIn': bool(x.get('signIn')), 'account': x.get('account', ''), 'fields': {k: v for k, v in (x.get('fields') or {}).items()},
                        'secrets': _secret_view(p), 'checked': x.get('checked', ''), 'ok': x.get('ok', True),
                        'error': x.get('error', ''), 'by': x.get('by', ''), 'since': x.get('since', '')}
    out_envs = []
    for e in envs():
        row = {**e, 'eligible': eligible(e), 'public': bool(c['public'].get(e['id'])),
               'published': CTX.env_dir(e['id']).is_dir() and any(CTX.env_dir(e['id']).iterdir()) if CTX.env_dir(e['id']).exists() else False}
        if e['production']:
            row['domain'] = (CTX.settings().get('customDomain') or '').strip().lower()
        if pid:
            st = env_state(pid, e['id'])
            t = st.get('target') or {}
            row['target'] = {'name': t.get('name', ''), 'url': t.get('url', '')} if t else None
            row['setupError'] = st.get('setupError', '')
            d = st.get('domain') or {}
            row['domainState'] = {k: d.get(k) for k in ('name', 'status', 'records', 'error', 'dns')} if d else None
            row['history'] = st['history'][:10]
            row['job'] = _job_view(e['id']) if pid == active() else None
        out_envs.append(row)
    dom = (CTX.settings().get('customDomain') or '').strip().lower()
    try:
        from features.sitewide import apex_of
        apexes = sorted({apex_of(d) for d in [dom] + [e['domain'] for e in envs()] if d})
    except Exception:
        apexes = []
    dns_status = CTX.store.secret_status().get(DNS_SECRET)
    on_cf = None
    if apexes and pid:
        doh = os.environ.get('CMS_DEPLOY_BASE_DOH') if test_mode() else None
        on_cf = any(cfdns.on_cloudflare(a, doh) for a in apexes)
    cf = cfauth.view(h)
    by_sign_in = not dns_status and cf['connected'] and not c['dns'].get('off')
    return {'pick': pk, 'cloudflare': cf, 'providers': [meta(p) for p in cands], 'active': pid, 'connections': conns,
            'project': project_base(), 'projectSet': bool(c.get('project')), 'auto': c['auto'], 'envs': out_envs,
            'dns': {'connected': bool(dns_status) or by_sign_in, 'signIn': by_sign_in, 'last4': (dns_status or {}).get('last4', ''), 'onCloudflare': on_cf,
                    'zones': c['dns'].get('zones', []), 'help': cfdns.HELP},
            'setup': bool(_setup_job and _setup_job.state == 'running'),
            'canManage': CTX.can(login, 'settings.manage'), 'canDeploy': CTX.can(login, 'publish'),
            'errors': [x.split(':')[0] for x in _load_errors]}


def get_status(h, login):
    h.json(status(h, login, h.query().get('pick')))


def _clean_project(v):
    v = re.sub(r'[^a-z0-9-]+', '-', str(v or '').lower()).strip('-')[:40].strip('-')
    if not v:
        raise ValueError('Enter a project name: lower-case letters, digits and dashes')
    return v


def post_connect(h, login):
    b = h.body_json()
    pid = str(b.get('provider') or '')
    pk = str(b.get('pick') or pick())
    discover()
    if pid not in _mods or pid not in candidates(pk):
        raise ValueError('Choose a host from the list')
    c = conf()
    old = c['connections'].get(pid) or {}
    given = b.get('fields') if isinstance(b.get('fields'), dict) else {}
    sign_in = bool(b.get('signIn')) and pid == 'cloudflare'
    if sign_in and str(given.get('account') or '') not in [a['id'] for a in cfauth.accounts()]:
        raise ValueError('Sign in to Cloudflare first, then choose an account')
    plain, secrets = {}, {}
    for f in _mods[pid].PROVIDER.get('fields', []):
        if sign_in and f.get('secret'):
            continue
        v = str(given.get(f['key']) or '').strip()
        if f.get('secret'):
            v = v or (CTX.store.secret(secret_name(pid, f['key'])) or '')
            secrets[f['key']] = v
        else:
            v = v if f['key'] in given else str((old.get('fields') or {}).get(f['key']) or '')
            plain[f['key']] = v[:300]
        if f.get('required') and not v:
            raise ValueError(f'Enter the {f["label"]}')
    if plain.get('project'):
        plain['project'] = c['project'] = _clean_project(plain['project'])
    elif 'project' in b:
        c['project'] = _clean_project(b['project'])
    trial = {**plain, **secrets, 'project': c.get('project') or project_base(), **(cfauth.conn() if sign_in else {})}
    if test_mode() and os.environ.get('CMS_DEPLOY_BASE_' + re.sub(r'[^A-Z0-9]', '_', pid.upper())):
        trial['_base'] = os.environ['CMS_DEPLOY_BASE_' + re.sub(r'[^A-Z0-9]', '_', pid.upper())]
    try:
        res = _mods[pid].check(trial) or {}
    except Exception as err:
        if not isinstance(err, http.DeployError):
            sys.stderr.write(f'Checking the {pid} connection failed:\n{traceback.format_exc(limit=4)}\n')
        res = {'ok': False, 'error': str(err) if isinstance(err, http.DeployError) else 'Could not check the connection.'}
    if not res.get('ok'):
        return h.fail(scrub(res.get('error') or 'The host refused the connection.', trial), 400)
    for k, v in secrets.items():
        if v != (CTX.store.secret(secret_name(pid, k)) or ''):
            CTX.store.set_secret(secret_name(pid, k), v)
    c['connections'][pid] = {'fields': plain, 'account': scrub(res.get('account', ''), trial)[:120], 'checked': CTX.stamp(),
                             'ok': True, 'error': '', 'by': login, 'since': old.get('since') or CTX.stamp()}
    if sign_in:
        c['connections'][pid]['signIn'] = True
        replace_pasted(c, trial)
    save_conf(c, f'Connected {_mods[pid].PROVIDER.get("name", pid)}')
    if pk != pick():
        s = CTX.load_json(CTX.DATA / 'settings.json', {})
        s['hostingProvider'] = pk
        CTX.save_json(CTX.DATA / 'settings.json', s)
    CTX.store.log('hosting', 'hosting:' + pid, f'Connected {_mods[pid].PROVIDER.get("name", pid)}')
    job = setup(pid, login)
    h.json({**status(h, login, pk), 'job': job})


def replace_pasted(c, conn):
    """Signed in to Cloudflare: the pasted tokens go. The one for DNS only when the sign-in reaches all of its domains."""
    if CTX.store.secret_status().get(secret_name('cloudflare', 'token')):
        CTX.store.set_secret(secret_name('cloudflare', 'token'), None)
    if CTX.store.secret_status().get(DNS_SECRET):
        have = cfdns.check(dns_base(conn))
        if have.get('ok') and set(c['dns'].get('zones') or ['?']) <= set(have['zones']):
            CTX.store.set_secret(DNS_SECRET, None)
            c['dns'].pop('off', None)


def dns_base(conn):
    return {**conn, '_base': os.environ['CMS_DEPLOY_BASE_CFDNS']} if test_mode() and os.environ.get('CMS_DEPLOY_BASE_CFDNS') else conn


def post_cloudflare_app(h, login):
    cfauth.save_app(h, login)
    h.json(status(h, login))


def post_cloudflare_start(h, login):
    to, cookie = cfauth.start(h, login)
    h.json({'url': to}, headers=[('Set-Cookie', cookie)])


def post_cloudflare_share(h, login):
    cfauth.share(bool(h.body_json().get('on')))
    h.json(status(h, login))


def signed_in(login):
    """After signing in (again): what was waiting for it goes on."""
    c = conf()
    x = c['connections'].get('cloudflare')
    if x and x.get('signIn'):
        known = (x.get('fields') or {}).get('account') in [a['id'] for a in cfauth.accounts()]
        x.update(ok=known, checked=CTX.stamp(), error='' if known else 'This sign-in does not include the account the site is in. Sign in again and choose that account.')
        save_conf(c)
    pid = active()
    if pid:
        threading.Thread(target=lambda: [auto_dns(pid, e) for e in envs() if eligible(e)], daemon=True, name='hosting-dns').start()


def public_callback(h):
    return cfauth.callback(h, signed_in)


PUBLIC = {('GET', cfauth.CALLBACK): public_callback}


def post_check(h, login):
    pid = str(h.body_json().get('provider') or '') or active()
    c = conf()
    if pid not in c['connections'] or pid not in _mods:
        raise ValueError('That host is not connected')
    conn = conn_of(pid)
    try:
        res = _mods[pid].check(conn) or {}
    except Exception as err:
        res = {'ok': False, 'error': str(err) if isinstance(err, http.DeployError) else 'Could not check the connection.'}
    c = conf()
    x = c['connections'][pid]
    x.update(checked=CTX.stamp(), ok=bool(res.get('ok')), error='' if res.get('ok') else scrub(res.get('error'), conn))
    if res.get('ok') and res.get('account'):
        x['account'] = scrub(res['account'], conn)[:120]
    save_conf(c)
    h.json({**status(h, login), 'check': {'ok': x['ok'], 'error': x['error'], 'account': x.get('account', '')}})


def post_disconnect(h, login):
    pid = str(h.body_json().get('provider') or '')
    c = conf()
    if pid not in c['connections']:
        raise ValueError('That host is not connected')
    gone = c['connections'].pop(pid)
    save_conf(c, 'Removed a host connection')
    if gone.get('signIn'):
        cfauth.sign_out()
    if pid in _mods:
        for f in _mods[pid].PROVIDER.get('fields', []):
            if f.get('secret'):
                CTX.store.set_secret(secret_name(pid, f['key']), None)
    CTX.store.log('hosting', 'hosting:' + pid, f'Removed the connection to {_mods[pid].PROVIDER.get("name", pid) if pid in _mods else pid}. Nothing was deleted on the host.')
    h.json(status(h, login))


def post_settings(h, login):
    b = h.body_json()
    c = conf()
    changed_project = False
    if 'project' in b:
        v = _clean_project(b['project'])
        changed_project = v != project_base()
        c['project'] = v
        for x in c['connections'].values():          # a provider that asks for the name as a field follows it
            if 'project' in (x.get('fields') or {}):
                x['fields']['project'] = v
    if 'auto' in b:
        c['auto'] = bool(b['auto'])
    newly_public = []
    if isinstance(b.get('public'), dict):
        for env_id, on in b['public'].items():
            e = env_of(str(env_id))
            if not e or not e['auth']:
                continue
            if on and not c['public'].get(e['id']):
                newly_public.append(e['id'])
            if on:
                c['public'][e['id']] = {'by': login, 'time': CTX.stamp()}
            else:
                c['public'].pop(e['id'], None)
    save_conf(c, 'Changed hosting settings')
    if newly_public:
        CTX.store.log('hosting', 'hosting', 'Allowed ' + ', '.join(newly_public) + ' to be public on the host')
    pid, job = active(), None
    if pid and changed_project:
        job = setup(pid, login, 'project')
    elif pid:
        for env_id in newly_public:
            if CTX.env_dir(env_id).is_dir():
                job = enqueue(env_id, 'public', login)
    h.json({**status(h, login), 'job': job})


def post_run(h, login):
    b = h.body_json()
    env_id = str(b.get('env') or '')
    trigger = 'retry' if b.get('retry') else 'manual'
    job = enqueue(env_id, trigger, login)
    h.json({**status(h, login), 'job': job})


def post_domain(h, login):
    env_id = str(h.body_json().get('env') or '')
    pid = active()
    e = env_of(env_id)
    if not pid or not e:
        raise ValueError('Connect a host first')
    if not env_state(pid, env_id).get('target'):
        ensure(pid, e)
    sync_domain(pid, e, force=True)
    h.json(status(h, login))


def post_dns_connect(h, login):
    b = h.body_json()
    sign_in, tok = bool(b.get('signIn')), str(b.get('token') or '').strip()
    if sign_in and not cfauth.ready():
        raise ValueError('Sign in to Cloudflare first')
    if not tok and not sign_in:
        raise ValueError('Paste the Cloudflare DNS token')
    trial = dns_base(cfauth.conn() if sign_in else {'token': tok})
    res = cfdns.check(trial)
    if not res.get('ok'):
        return h.fail(scrub(res.get('error') or 'Cloudflare refused the token.', trial), 400)
    if not sign_in:
        CTX.store.set_secret(DNS_SECRET, tok)
    c = conf()
    c['dns'].pop('off', None)
    c['dns'].update(zones=res.get('zones', [])[:50], by=login, since=CTX.stamp())
    save_conf(c, 'Connected Cloudflare DNS')
    CTX.store.log('hosting', 'hosting:dns', 'Connected Cloudflare DNS')
    pid = active()
    if pid:
        for e in envs():
            if eligible(e):
                auto_dns(pid, e)
    h.json(status(h, login))


def post_dns_disconnect(h, login):
    pasted = bool(CTX.store.secret_status().get(DNS_SECRET))
    if pasted:
        CTX.store.set_secret(DNS_SECRET, None)
    c = conf()
    c['dns'] = {'made': c['dns'].get('made', {})}
    if cfauth.ready():
        if pasted or CTX.PANEL_HOME or (c['connections'].get('cloudflare') or {}).get('signIn'):
            c['dns']['off'] = True                      # the sign-in stays, for hosting; DNS is left alone
        else:
            cfauth.sign_out()
    save_conf(c, 'Removed Cloudflare DNS')
    CTX.store.log('hosting', 'hosting:dns', 'Removed the Cloudflare DNS connection. No DNS record was deleted.')
    h.json(status(h, login))


def post_dns_apply(h, login):
    b = h.body_json()
    env_id = str(b.get('env') or '')
    pid, e = active(), env_of(env_id)
    if not pid or not e:
        raise ValueError('Connect a host first')
    if not dns_conn():
        raise ValueError('Connect Cloudflare DNS first')
    replace = [str(x) for x in (b.get('replace') or []) if isinstance(x, str)][:20]
    st = env_state(pid, env_id)
    known = {x['id'] for x in ((st.get('domain') or {}).get('dns') or {}).get('conflicts', [])}
    if any(r not in known for r in replace):
        raise ValueError('That record is not one we asked about. Check again.')
    res = auto_dns(pid, e, replace)
    if replace:
        CTX.store.log('hosting', 'hosting:dns', f'Replaced {len(replace)} DNS record(s) for {env_id} after confirming')
    out = status(h, login)
    out['dnsResult'] = res
    h.json(out)


ROUTES = {
    ('GET', 'deploy/status'): ('publish', get_status),
    ('POST', 'deploy/run'): ('publish', post_run),
    ('POST', 'deploy/connect'): ('settings.manage', post_connect),
    ('POST', 'deploy/check'): ('settings.manage', post_check),
    ('POST', 'deploy/disconnect'): ('settings.manage', post_disconnect),
    ('POST', 'deploy/settings'): ('settings.manage', post_settings),
    ('POST', 'deploy/domain'): ('settings.manage', post_domain),
    ('POST', 'deploy/cloudflare/app'): ('settings.manage', post_cloudflare_app),
    ('POST', 'deploy/cloudflare/start'): ('settings.manage', post_cloudflare_start),
    ('POST', 'deploy/cloudflare/share'): ('settings.manage', post_cloudflare_share),
    ('POST', 'deploy/dns/connect'): ('settings.manage', post_dns_connect),
    ('POST', 'deploy/dns/disconnect'): ('settings.manage', post_dns_disconnect),
    ('POST', 'deploy/dns/apply'): ('settings.manage', post_dns_apply),
}
