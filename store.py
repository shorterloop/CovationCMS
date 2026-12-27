"""Where the CMS keeps its data: a MySQL database or, until one is set up, JSON files in cms-data/.

    store.get('settings', {})                    a document by key; keys look like paths: 'blog/posts/abc'
    store.put('settings', value)                 saved, and written to the activity log (who, when, what) with a way back
    store.delete('blog/posts/abc')
    store.keys('blog/posts/')                    every key under a prefix
    store.secret('R2_SECRET_ACCESS_KEY')         a key saved in Settings (encrypted at rest), or None
    store.set_secret(name, value) / store.secret_status()
    store.log(action, target, summary)           an entry in the activity log for things that are not documents
    store.activity(limit, before_id, target)     the log, newest first
    store.revert(entry_id, user)                 put a document back as it was before that change

MySQL tables (prefix from the database settings, cms_ by default): users, options (one row per setting, as many CMSs
does), secrets, documents (everything else), activity. Binary files (pages, media, fonts, themes) stay on disk.
"""
import base64
import hashlib
import hmac
import json
import os
import pathlib
import secrets as _secrets
import threading
import time

_local = threading.local()
_lock = threading.RLock()
backend = None                  # FileBackend or MySQLBackend
DATA = None
QUIET = ('r2/', 'media-storage/', 'jobs', 'sessions', 'rate/', 'forms/submissions/', 'publish-log', 'perf/', 'media/meta/', 'seo/pagespeed', 'team/invites', 'theme-meta/', 'grammar/', 'resets/', 'branding/logo', 'mcp/', 'fact-checks')     # not worth an activity entry
COALESCE_SECONDS = 120          # the same person saving the same thing again within this time updates one entry
REDACT = ('hash', 'password', 'secret', 'token', 'apiKey', 'api_key', 'clientSecret')
SENTINEL = '__kept__'
NOISE = ('lastLogin', 'previousLogin', 'lastSeen', 'lastActive')     # changes only to these are not worth a log entry


def actor():
    return getattr(_local, 'user', '') or 'system'


def set_actor(user):
    _local.user = user or ''


def via():
    """The AI app acting for the person on this request (features/mcp.py), or ''."""
    return getattr(_local, 'via', '')


def set_via(name):
    _local.via = name or ''


def _with_via(e):
    return {**e, 'via': via()} if via() else e


# ---------------------------------------------------------------- encryption of saved keys (stdlib only)

SAVE_KEY = None          # set by the server: writes CMS_SECRET_KEY into cms-config.py


def _key():
    """The key that encrypts saved keys: SECRET_KEY in cms-config.py (or CMS_SECRET_KEY in the environment), made the first time it is needed."""
    k = os.environ.get('CMS_SECRET_KEY', '').strip()
    if not k:
        k = _secrets.token_hex(32)
        if SAVE_KEY:
            SAVE_KEY(k)
        else:
            os.environ['CMS_SECRET_KEY'] = k
    return bytes.fromhex(k)


def _stream(key, nonce, n):
    out, i = b'', 0
    while len(out) < n:
        out += hmac.new(key, nonce + i.to_bytes(8, 'big'), hashlib.sha256).digest()
        i += 1
    return out[:n]


def encrypt(text, key=None):
    key, nonce = key or _key(), _secrets.token_bytes(16)
    data = text.encode()
    body = bytes(a ^ b for a, b in zip(data, _stream(key[:16] + key, nonce, len(data))))
    mac = hmac.new(key, nonce + body, hashlib.sha256).digest()[:16]
    return 'v1:' + base64.b64encode(nonce + mac + body).decode()


def decrypt(blob, key=None):
    raw = base64.b64decode(blob[3:])
    nonce, mac, body = raw[:16], raw[16:32], raw[32:]
    key = key or _key()
    if not hmac.compare_digest(mac, hmac.new(key, nonce + body, hashlib.sha256).digest()[:16]):
        raise ValueError('A saved key could not be read: SECRET_KEY in cms-config.py changed')
    return bytes(a ^ b for a, b in zip(body, _stream(key[:16] + key, nonce, len(body)))).decode()


# ---------------------------------------------------------------- file backend

def _replace(tmp, p):
    """tmp becomes p. Windows refuses while another request reads p: try again for a moment."""
    for left in range(50, -1, -1):
        try:
            return tmp.replace(p)
        except PermissionError:
            if not left:
                raise
            time.sleep(.02)


class FileBackend:
    name = 'files'

    def __init__(self, data):
        self.data = data

    def _path(self, key):
        base = os.path.abspath(self.data)
        p = os.path.abspath(os.path.join(base, key + '.json'))
        if not p.startswith(base + os.sep):
            raise ValueError('That name is outside the data folder')
        return pathlib.Path(p)

    def get(self, key):
        try:
            return json.loads(self._path(key).read_text(encoding='utf-8'))
        except (FileNotFoundError, ValueError):
            return None

    def put(self, key, value):
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + '.tmp')
        tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')
        _replace(tmp, p)

    def delete(self, key):
        try:
            self._path(key).unlink()
        except FileNotFoundError:
            pass

    def keys(self, prefix=''):
        base = self.data / prefix if prefix.endswith('/') else self.data / os.path.dirname(prefix)
        if not base.exists():
            return []
        out = []
        for p in base.rglob('*.json'):
            k = p.relative_to(self.data).as_posix()[:-5]
            if k.startswith(prefix) and not k.startswith(('environments/', 'themes/', 'trash/', 'history/')) \
                    and k not in ('db', 'secrets') and '/.' not in '/' + k:
                out.append(k)
        return sorted(out)

    # secrets: cms-data/secrets.json holds encrypted values
    def secrets(self):
        return self.get('secrets') or {}

    def put_secret(self, name, row):
        with _lock:
            s = self.secrets()
            if row is None:
                s.pop(name, None)
            else:
                s[name] = row
            self.put('secrets', s)
            os.chmod(self._path('secrets'), 0o600)

    # activity: one JSON line per entry, newest last
    def _log(self):
        return self.data / 'activity.jsonl'

    def add_activity(self, e):
        with _lock:
            rows = self._read_log()
            e['id'] = (rows[-1]['id'] + 1) if rows else 1
            with open(self._log(), 'a', encoding='utf-8') as f:
                f.write(json.dumps(e, ensure_ascii=False) + '\n')
            st = self._log().stat()
            self._cache = ((st.st_size, st.st_mtime_ns), rows + [json.loads(json.dumps(e))])
            return e['id']

    def _read_log(self):
        """The whole log, read again only when the file changed. Callers copy before changing an entry."""
        try:
            st = self._log().stat()
        except FileNotFoundError:
            return []
        sig, cached = getattr(self, '_cache', None) or (None, None)
        if sig == (st.st_size, st.st_mtime_ns):
            return cached
        rows = [json.loads(x) for x in self._log().read_text(encoding='utf-8').splitlines() if x.strip()]
        self._cache = ((st.st_size, st.st_mtime_ns), rows)
        return rows

    def update_activity(self, eid, **changes):
        with _lock:
            rows = [dict(r) for r in self._read_log()]
            for r in rows:
                if r['id'] == eid:
                    r.update(changes)
            tmp = self._log().with_name('activity.jsonl.tmp')
            tmp.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows[-20000:]), encoding='utf-8')
            _replace(tmp, self._log())

    def last_activity(self, user, target):
        for r in reversed(self._read_log()[-50:]):
            if r.get('target') == target:
                return r if r.get('user') == user else None
        return None

    def activity(self, limit=50, before_id=None, target=None, user=None):
        rows = self._read_log()
        out = []
        for r in reversed(rows):
            if before_id and r['id'] >= before_id:
                continue
            if target and not (r.get('target') == target or (target.endswith('*') and r.get('target', '').startswith(target[:-1]))):
                continue
            if user and r.get('user') != user:
                continue
            out.append(dict(r))
            if len(out) >= limit:
                break
        return out

    def activity_entry(self, eid):
        r = next((r for r in self._read_log() if r['id'] == eid), None)
        return dict(r) if r else None


# ---------------------------------------------------------------- the store

def init(data, db_settings=None):
    """Pick the backend: MySQL when cms-data/db.json (or DB_* in the environment) says so, else files."""
    global backend, DATA
    DATA = data
    if db_settings:
        import mysqlstore
        backend = mysqlstore.MySQLBackend(db_settings, data)
    else:
        backend = FileBackend(data)
    return backend


def get(key, default=None):
    v = backend.get(key)
    return default if v is None else v


def keys(prefix=''):
    return backend.keys(prefix)


def _redact(v):
    if isinstance(v, dict):
        return {k: (SENTINEL if any(r.lower() in k.lower() for r in REDACT) and v[k] not in (None, '') else _redact(x)) for k, x in v.items()}
    if isinstance(v, list):
        return [_redact(x) for x in v]
    return v


def _quiet(v):
    if isinstance(v, dict):
        return {k: _quiet(x) for k, x in v.items() if k not in NOISE}
    if isinstance(v, list):
        return [_quiet(x) for x in v]
    return v


def _unredact(old, current):
    """old with every kept-back secret taken from current, so going back never restores or loses a password."""
    if isinstance(old, dict):
        cur = current if isinstance(current, dict) else {}
        return {k: (cur.get(k) if x == SENTINEL else _unredact(x, cur.get(k))) for k, x in old.items()}
    if isinstance(old, list):
        cur = current if isinstance(current, list) else []
        return [_unredact(x, cur[i] if i < len(cur) else None) for i, x in enumerate(old)]
    return old


def _summary(before, after):
    if before is None:
        return 'Created'
    if after is None:
        return 'Deleted'
    if isinstance(before, dict) and isinstance(after, dict):
        changed = [k for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)]
        if not changed:
            return 'No change'
        added = [k for k in changed if k not in before]
        gone = [k for k in changed if k not in after]
        rest = [k for k in changed if k not in added and k not in gone]
        parts = []
        if rest:
            parts.append('Changed ' + ', '.join(rest[:6]) + (f' and {len(rest) - 6} more' if len(rest) > 6 else ''))
        if added:
            parts.append('Added ' + ', '.join(added[:6]) + (f' and {len(added) - 6} more' if len(added) > 6 else ''))
        if gone:
            parts.append('Removed ' + ', '.join(gone[:6]) + (f' and {len(gone) - 6} more' if len(gone) > 6 else ''))
        return '; '.join(parts)
    return 'Changed'


def _record(key, before, after, note=''):
    if key.startswith(QUIET) or key in ('secrets', 'activity'):
        return
    b, a = _redact(before), _redact(after)
    if _quiet(b) == _quiet(a):
        return
    user, t = actor(), time.time()
    last = backend.last_activity(user, 'doc:' + key)
    if last and last.get('kind') == 'doc' and (last.get('via') or '') == via() and t - last['time'] < COALESCE_SECONDS and not last.get('revertedAt') \
            and not getattr(_local, 'undoing', False):          # an undo is an entry of its own: what follows the log has to see it
        backend.update_activity(last['id'], after=a, time=t, summary=note or _summary(last.get('before'), a))
        return
    backend.add_activity(_with_via({'time': t, 'user': user, 'kind': 'doc', 'action': 'deleted' if after is None else 'saved',
                                    'target': 'doc:' + key, 'summary': note or _summary(before, after), 'before': b, 'after': a}))


def put(key, value, note=''):
    with _lock:
        before = backend.get(key)
        backend.put(key, value)
        _record(key, before, value, note)


def delete(key, note=''):
    with _lock:
        before = backend.get(key)
        if before is None:
            return
        backend.delete(key)
        _record(key, before, None, note)


def log(action, target, summary, coalesce=False, **extra):
    """An activity entry for something that is not a document: a page saved, a publish, a picture uploaded.
    extra may carry what is needed to go back (for a page: the version id, with revertible=True).
    coalesce: the same person changing the same thing again within a couple of minutes (autosave) stays one entry,
    which still goes back to before the first of those saves."""
    user, t = actor(), time.time()
    if coalesce:
        last = backend.last_activity(user, target)
        if last and last.get('kind') == 'event' and (last.get('via') or '') == via() and last.get('action') == action and t - last['time'] < COALESCE_SECONDS \
                and not last.get('revertedAt'):           # an edit never folds into "created": that entry undoes the whole page
            backend.update_activity(last['id'], time=t)
            return last['id']
    return backend.add_activity(_with_via({'time': t, 'user': user, 'kind': 'event', 'action': action,
                                           'target': target, 'summary': summary, **extra}))


def activity(limit=50, before_id=None, target=None, user=None):
    return backend.activity(limit, before_id, target, user)


REVERTERS = {}                  # kind or target prefix -> fn(entry, user): how to go back for events (pages, publishes)
UNDO_CHECKS = {}                # document key -> fn(new_value, user) -> a reason it must not happen, or None


def undo_problem(e):
    """Why this entry can't be undone from the Activity page, or None."""
    if e.get('revertedAt'):
        return 'That change was already undone'
    if e.get('kind') == 'doc':
        if e.get('before') is None and '/' not in e['target'][4:]:
            return 'This made one of the site\'s own records; it cannot be removed'
        return None
    fn = next((f for p, f in REVERTERS.items() if e.get('target', '').startswith(p)), None)
    return None if fn and e.get('revertible') else 'This change cannot be undone from here'


def revert(eid, user):
    e = backend.activity_entry(int(eid))
    if not e:
        raise ValueError('No such change')
    problem = undo_problem(e)
    if problem:
        raise ValueError(problem)
    if e.get('kind') == 'doc':
        key = e['target'][4:]
        current = backend.get(key)
        before = e.get('before')
        new = None if before is None else _unredact(before, current)
        check = UNDO_CHECKS.get(key)
        problem = check and check(new, user)
        if problem:
            raise ValueError(problem)
        set_actor(user)
        _local.undoing = True
        try:
            if new is None:
                delete(key, note=f'Undid change #{e["id"]}')
            else:
                put(key, new, note=f'Undid change #{e["id"]}')
        finally:
            _local.undoing = False
    else:
        fn = next((f for p, f in REVERTERS.items() if e.get('target', '').startswith(p)), None)
        fn(e, user)
    backend.update_activity(e['id'], revertedAt=time.time(), revertedBy=user)
    return e


# ---------------------------------------------------------------- saved keys

def secret(name):
    try:
        row = backend.secrets().get(name)
        return decrypt(row['value']) if row else None
    except Exception:
        return None


def secret_unreadable(name):
    """The key is saved but cannot be opened: it was encrypted with another SECRET_KEY (one lost with an emptied disk)."""
    try:
        row = backend.secrets().get(name)
    except Exception:
        return False
    if not row:
        return False
    try:
        decrypt(row['value'])
        return False
    except Exception:
        return True


def set_secret(name, value):
    if value in (None, ''):
        backend.put_secret(name, None)
        log('removed key', 'secret:' + name, f'Removed {name}')
        return
    value = str(value).strip()
    backend.put_secret(name, {'value': encrypt(value), 'last4': value[-4:] if len(value) > 8 else '',
                              'updated': time.time(), 'by': actor()})
    log('saved key', 'secret:' + name, f'Saved {name}')


def secret_status():
    """Which keys are saved, never their values: {name: {'last4', 'updated', 'by'}}."""
    return {k: {x: v.get(x) for x in ('last4', 'updated', 'by')} for k, v in backend.secrets().items()}
