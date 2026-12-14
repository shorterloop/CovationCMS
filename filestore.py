"""The site's files in MySQL, so a host whose disk is emptied on every deploy (Railway, Render, a container without a
volume) loses nothing: the pages, the theme files, uploaded themes, history, trash, test environments and the published
site, kept in <prefix>files.

The disk stays the working copy: the CMS reads and writes its files there as before. At start, every file the database
holds and the disk lacks is written back (restore). Then a background loop copies new and changed files into the database
and removes the ones deleted from the disk, every few seconds, and once more when the process is told to stop (SIGTERM).
A file is stored in parts of 4 MB, its first part written last, so a file whose first part is in the table is complete.

On with MySQL; CMS_FILES_IN_DB=0 (FILES_IN_DB = '0' in cms-config.py) turns it off.
"""
import hashlib
import os
import signal
import sys
import threading
import time

PART = 4 * 1024 * 1024
EVERY = 5                     # seconds between two passes
SKIP_NAMES = {'.DS_Store', '.git', '__pycache__', 'node_modules', 'Thumbs.db'}

state = {'on': False, 'backend': None, 'home': None, 'roots': [], 'skip': [], 'index': {}, 'lock': threading.Lock(),
         'thread': None, 'last': '', 'error': '', 'restored': 0, 'files': 0, 'bytes': 0}


def wanted():
    return os.environ.get('CMS_FILES_IN_DB', '1').strip().lower() not in ('0', 'no', 'off', 'false')


def table(p):
    return (f"""CREATE TABLE IF NOT EXISTS {p}files (
            path VARCHAR(700) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
            part INT NOT NULL DEFAULT 0,
            data LONGBLOB NOT NULL,
            size BIGINT NOT NULL DEFAULT 0,
            mtime BIGINT NOT NULL DEFAULT 0,
            sha CHAR(40) NOT NULL DEFAULT '',
            parts INT NOT NULL DEFAULT 1,
            PRIMARY KEY (path, part)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")


def _rel(p):
    return p.relative_to(state['home']).as_posix()


def _skipped(p):
    return any(p == s or s in p.parents for s in state['skip'])


def walk():
    """{path relative to the CMS home: (size, mtime in ns)} for every file kept."""
    out = {}
    for root in state['roots']:
        if not root.is_dir():
            continue
        for d, dirs, files in os.walk(root):
            dp = type(root)(d)
            dirs[:] = [x for x in dirs if x not in SKIP_NAMES and not x.startswith('.incoming-') and not _skipped(dp / x)]
            for f in files:
                if f in SKIP_NAMES or f.endswith('.part-upload'):
                    continue
                p = dp / f
                try:
                    st = p.stat()
                except OSError:
                    continue
                out[_rel(p)] = (st.st_size, st.st_mtime_ns)
    return out


def _sha(p):
    h = hashlib.sha1()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _covered(rel):
    """The file is under a folder kept here: only those are ever removed from the database."""
    p = state['home'] / rel
    return any(r == p or r in p.parents for r in state['roots']) and not _skipped(p)


def _load_index(b):
    rows = b.q(f'SELECT path, size, mtime, sha, parts FROM {b.p}files WHERE part = 0')
    return {r['path']: (int(r['size']), int(r['mtime']), r['sha'], int(r['parts'])) for r in rows if _covered(r['path'])}


def _put(b, rel, p, size, mtime, sha):
    parts = max(1, -(-size // PART))
    b.x(f'DELETE FROM {b.p}files WHERE path = %s', (rel,))
    with open(p, 'rb') as f:
        first = f.read(PART)
        for i in range(1, parts):                        # the first part last: its row says the file is complete
            b.x(f'INSERT INTO {b.p}files (path, part, data) VALUES (%s, %s, %s)', (rel, i, f.read(PART)))
    b.x(f'INSERT INTO {b.p}files (path, part, data, size, mtime, sha, parts) VALUES (%s, 0, %s, %s, %s, %s, %s)',
        (rel, first, size, mtime, sha, parts))
    return parts


def restore(replace=False):
    """Write back every file the database holds and the disk lacks. Returns how many were written.
    replace: the database's files win (setup took a database that already holds a site): a file on the disk that differs
    is overwritten, and one the database does not hold is removed, so the fresh disk's starter pages never cover the site."""
    b = state['backend']
    index = _load_index(b)
    n, failed = 0, set()
    state['restore_total'], state['restore_done'] = len(index), 0
    if replace and index:
        for rel in walk():
            if rel not in index:
                try:
                    (state['home'] / rel).unlink()
                except OSError:
                    pass
    for rel, (size, mtime, sha, parts) in index.items():
        state['restore_done'] += 1
        p = state['home'] / rel
        if p.exists():
            if not replace or not p.is_file():
                continue
            try:
                if p.stat().st_size == size and _sha(p) == sha:
                    os.utime(p, ns=(mtime, mtime))
                    continue
            except OSError:
                pass
        if '..' in rel.split('/') or rel.startswith('/'):
            failed.add(rel)
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + '.part-upload')
        try:
            with open(tmp, 'wb') as f:
                for i in range(parts):
                    rows = b.q(f'SELECT data FROM {b.p}files WHERE path = %s AND part = %s', (rel, i))
                    if not rows:
                        raise OSError(f'part {i} is missing')
                    data = rows[0]['data']
                    f.write(data if isinstance(data, (bytes, bytearray)) else str(data).encode())
            os.replace(tmp, p)
            os.utime(p, ns=(mtime, mtime))
            n += 1
        except OSError as e:
            tmp.unlink(missing_ok=True)
            failed.add(rel)                                   # kept in the database, never taken for a deleted file
            print(f'Could not restore {rel} from the database: {e}', flush=True)
    state['index'] = {k: v for k, v in _load_index(b).items() if k not in failed}
    state['restored'] = n
    return n


def sync_once():
    """Copy new and changed files into the database and remove deleted ones. Returns (stored, removed)."""
    b = state['backend']
    with state['lock']:
        disk, index = walk(), state['index']
        stored = removed = 0
        for rel, (size, mtime) in disk.items():
            had = index.get(rel)
            if had and had[0] == size and had[1] == mtime:
                continue
            p = state['home'] / rel
            try:
                sha = _sha(p)
                st = p.stat()
                if (st.st_size, st.st_mtime_ns) != (size, mtime):
                    continue                                  # still being written: the next pass takes it
                if had and had[2] == sha and had[0] == size:
                    b.x(f'UPDATE {b.p}files SET mtime = %s WHERE path = %s AND part = 0', (mtime, rel))
                    index[rel] = (size, mtime, sha, had[3])
                    continue
                parts = _put(b, rel, p, size, mtime, sha)
                index[rel] = (size, mtime, sha, parts)
                stored += 1
            except FileNotFoundError:
                continue
        for rel in [r for r in index if r not in disk]:
            b.x(f'DELETE FROM {b.p}files WHERE path = %s', (rel,))
            index.pop(rel, None)
            removed += 1
        state['files'] = len(index)
        state['bytes'] = sum(v[0] for v in index.values())
        state['last'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        return stored, removed


def _loop():
    while True:
        try:
            sync_once()
            state['error'] = ''
        except Exception as e:                                # the database is away for a moment: try again next pass
            state['error'] = str(e)[:300]
        time.sleep(EVERY)


def start(backend, home, roots, skip=(), replace=False):
    """Restore, then keep the database up to date in the background. backend: the MySQL store. replace: see restore."""
    if state['on'] or getattr(backend, 'name', '') != 'mysql' or not wanted():
        return False
    backend.x(table(backend.p))
    state.update(on=True, backend=backend, home=home, roots=list(roots), skip=list(skip), restoring=True)
    try:
        n = restore(replace)
    finally:
        state['restoring'] = False
    if n:
        print(f'Restored {n} file{"s" if n != 1 else ""} from the database.', flush=True)
    state['thread'] = threading.Thread(target=_loop, name='files-to-db', daemon=True)   # its first pass copies what is new
    state['thread'].start()
    return True


def last_copy():
    """One more pass before the process ends, so a change made just before a deploy is kept."""
    if not state['on'] or state.get('restoring'):       # half restored: the disk is not the site yet, copy nothing
        return
    try:
        stored, removed = sync_once()
        print(f'Files kept in the database ({stored} copied, {removed} removed) before stopping.', flush=True)
    except Exception as e:
        print(f'The last copy of the files to the database failed: {e}', flush=True)


def on_stop():
    """From the main thread at start: a host stops the old deploy with SIGTERM; take the last copy, then end. It is set
    even before the database is connected, since setup can turn the files on later from a request."""
    def stop(signum, frame):
        last_copy()
        sys.exit(0)
    try:
        signal.signal(signal.SIGTERM, stop)
    except ValueError:                                        # not the main thread
        pass


def status():
    return {'on': state['on'], 'files': state['files'], 'bytes': state['bytes'], 'last': state['last'],
            'error': state['error'], 'restored': state['restored'], 'restoring': bool(state.get('restoring'))}
