"""A site as one .zip file: its folder, its database tables and the key that opens its saved keys. The same file restores it,
moves it or copies it. Made while the site runs: the database is read as it was at one moment.

    backup.json      when, why, the version, and how many files and rows are inside (checked after a restore)
    home/...         the site's folder, without what it can make again
    database.jsonl   one line per table ({"table", "create"}), then one per row

It holds password fingerprints and saved keys: keep it as safe as the server. It never holds the database password.
"""
import base64
import decimal
import hashlib
import hmac
import json
import os
import pathlib
import re
import shutil
import time
import zipfile

import cmsconfig
import mysqlstore
import store

ROOTS = ('site', 'published', 'published.previous', 'environments', 'cms-data')
SKIP_DIRS = {'.git', '__pycache__', 'node_modules'}
PACKED = {'.webp', '.jpg', '.jpeg', '.png', '.gif', '.avif', '.mp4', '.webm', '.mov', '.mp3', '.woff', '.woff2', '.zip', '.gz', '.pdf'}
# Never copied: the files' second home (they are in the folder), and rows that hold a password in plain text for a moment.
NOT_ROWS = ('password_reset',)
NOT_TABLES = ('files',)
# Settings that belong to the server a site ran on, not to the site.
KEPT_CONFIG = ('SECRET_KEY', 'ADMIN_PATH')
BATCH = 200


def files_of(home):
    """(path inside home, path) of every file worth keeping."""
    home = pathlib.Path(home)
    for root in ROOTS:
        for d, dirs, files in os.walk(home / root):
            rel = pathlib.Path(d).relative_to(home).as_posix()
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith('.incoming-') and f'{rel}/{x}' != 'cms-data/cache']
            for f in files:
                if not f.endswith(('.part-upload', '.tmp')) and f'{rel}/{f}' != 'cms-data/sessions.json':
                    yield f'{rel}/{f}', pathlib.Path(d) / f


# ---------------------------------------------------------------- the database

def tables_of(db, prefix):
    """This site's tables. Another site may share the database under a longer prefix (cms_ and cms_two_): not its tables."""
    names = [r['t'] for r in db.query('SELECT table_name AS t FROM information_schema.tables WHERE table_schema = DATABASE()')]
    mine = [t for t in names if t.startswith(prefix)]
    others = [t[:-len('options')] for t in mine if t.endswith('options') and t != prefix + 'options' and t[:-len('options')] + 'users' in names]
    return sorted(t for t in mine if not any(t.startswith(o) for o in others))


def _out(v):
    if isinstance(v, (bytes, bytearray)):
        return {'b': base64.b64encode(v).decode()}
    return {'d': str(v)} if isinstance(v, decimal.Decimal) else v


def _in(v):
    if isinstance(v, dict):
        return base64.b64decode(v['b']) if 'b' in v else decimal.Decimal(v['d'])
    return v


def dump(cfg, write):
    """Every table as lines of text. Returns {table without its prefix: rows}."""
    p, counts = mysqlstore.prefix(cfg), {}
    db = mysqlstore.connect(cfg)
    try:
        db.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        for t in tables_of(db, p):
            name = t[len(p):]
            if name in NOT_TABLES:
                continue
            create = db.query(f'SHOW CREATE TABLE `{t}`')[0]['Create Table']
            write(json.dumps({'table': name, 'create': create.replace(f'`{t}`', '`{table}`', 1)}) + '\n')
            counts[name] = 0
            if name in NOT_ROWS:
                continue
            keys = ', '.join(f'`{r["Column_name"]}`' for r in db.query(f'SHOW KEYS FROM `{t}`') if r['Key_name'] == 'PRIMARY')
            while True:
                rows = db.query(f'SELECT * FROM `{t}` {"ORDER BY " + keys if keys else ""} LIMIT {BATCH} OFFSET {counts[name]}')
                for r in rows:
                    write(json.dumps({'row': {k: _out(v) for k, v in r.items()}}, ensure_ascii=False) + '\n')
                counts[name] += len(rows)
                if len(rows) < BATCH:
                    break
    finally:
        db.close()
    return counts


def load(cfg, lines):
    """The reverse, into an empty database. Returns the rows written per table."""
    p, counts = mysqlstore.prefix(cfg), {}
    db = mysqlstore.connect(cfg)
    try:
        if tables_of(db, p):
            raise ValueError('That database is not empty')
        db.execute('SET SESSION foreign_key_checks = 0')
        table, rows, size = '', [], 0

        def flush():
            if rows:
                cols = list(rows[0])
                one = '(' + ', '.join(['%s'] * len(cols)) + ')'
                db.execute(f'INSERT INTO `{p}{table}` ({", ".join(f"`{c}`" for c in cols)}) VALUES ' + ', '.join([one] * len(rows)),
                           [_in(r[c]) for r in rows for c in cols])
                counts[table] += len(rows)
            rows.clear()
        for line in lines:
            x = json.loads(line)
            if 'table' in x:
                flush()
                table, size = x['table'], 0
                if not re.fullmatch(r'[A-Za-z0-9_]+', table):
                    raise ValueError('The backup has a table with an unusual name')
                counts[table] = 0
                db.execute(x['create'].replace('`{table}`', f'`{p}{table}`', 1))
            else:
                if rows and (len(rows) >= BATCH or size + len(line) > 1 << 20):
                    flush()
                    size = 0
                rows.append(x['row'])
                size += len(line)
        flush()
    finally:
        db.close()
    return counts


def document(cfg, key):
    db = mysqlstore.connect(cfg)
    try:
        rows = db.query(f'SELECT value FROM {mysqlstore.prefix(cfg)}documents WHERE doc_key = %s', (key,))
        return json.loads(rows[0]['value']) if rows else None
    finally:
        db.close()


def settle(cfg):
    """After a copy: nobody is signed in to it, no waiting deploy starts, and no setting of the old server is left."""
    db = mysqlstore.connect(cfg)
    try:
        db.execute(f"DELETE FROM {mysqlstore.prefix(cfg)}documents WHERE doc_key IN ('sessions', 'deploy/queue', 'cms-config')")
    finally:
        db.close()


# ---------------------------------------------------------------- backups

def make(dest, home, cfg, config, **about):
    """Write the backup of the site in home to dest. cfg: its database, or None when it keeps its data in files."""
    dest = pathlib.Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + '.part')
    try:
        fd = os.open(part, os.O_RDWR | os.O_CREAT | os.O_TRUNC | getattr(os, 'O_BINARY', 0), 0o600)
        with os.fdopen(fd, 'w+b') as raw, zipfile.ZipFile(raw, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            rows = {}
            if cfg:                                       # before the files: a page the database knows of is then never missing
                with z.open('database.jsonl', 'w', force_zip64=True) as f:
                    rows = dump(cfg, lambda text: f.write(text.encode('utf-8')))
            n = 0
            for rel, p in files_of(home):
                try:
                    z.write(p, 'home/' + rel, zipfile.ZIP_STORED if p.suffix.lower() in PACKED else zipfile.ZIP_DEFLATED)
                    n += 1
                except FileNotFoundError:
                    pass                                  # deleted while we read
            z.writestr('backup.json', json.dumps({'format': 1, 'made': time.time(), 'files': n, 'rows': rows, 'database': bool(cfg),
                                                  'config': {k: v for k, v in config.items() if k in KEPT_CONFIG}, **about}, indent=1))
        os.replace(part, dest)
    finally:
        part.unlink(missing_ok=True)
    return dest


def about(path):
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read('backup.json'))


def restore(path, home, cfg):
    """Put a backup into an empty folder and an empty database. Returns its backup.json. Raises when anything is missing."""
    home = pathlib.Path(home).resolve()
    with zipfile.ZipFile(path) as z:
        info = json.loads(z.read('backup.json'))
        if info['database'] != bool(cfg):
            raise ValueError('This backup keeps its data in ' + ('a database' if info['database'] else 'files') + ', and this control panel does not')
        n = 0
        for item in z.infolist():
            if not item.filename.startswith('home/') or item.is_dir():
                continue
            to = (home / item.filename[5:]).resolve()
            if home not in to.parents:
                raise ValueError('The backup has a file with an unusual name')
            to.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as src, open(to, 'wb') as out:      # reading checks each file's checksum
                shutil.copyfileobj(src, out, 1 << 20)
            t = time.mktime((*item.date_time, 0, 0, -1))
            os.utime(to, (t, t))
            n += 1
        if cfg:
            with z.open('database.jsonl') as f:
                rows = load(cfg, (line.decode('utf-8') for line in f))
            if rows != info['rows']:
                raise ValueError('The database in the backup is not complete')
            settle(cfg)
        if n != info['files']:
            raise ValueError('Files are missing from the backup')
    return info


# ---------------------------------------------------------------- a site that runs somewhere else

def read_home(folder):
    """What the folder of a CMS says: ({setting: value} as in cms-config.py, its database or None)."""
    folder = pathlib.Path(folder)
    if not (folder / 'site').is_dir() and not (folder / 'cms-data').is_dir():
        raise ValueError(f'{folder} is not the folder of a site: it should hold site/ and cms-data/')
    values = cmsconfig.read(folder / cmsconfig.FILE_NAME)
    inside = cmsconfig.inside(values)
    if not inside.get('CMS_DB_NAME'):
        return values, None
    return values, {k: inside.get('CMS_DB_' + k.upper(), '') for k in ('host', 'port', 'socket', 'user', 'password', 'name', 'prefix', 'tls')}


def secret_key(cfg):
    """The key the site keeps in its database, sealed with the database password (server.py, config_to_db)."""
    sealed = (document(cfg, 'cms-config') or {}).get('CMS_SECRET_KEY')
    if not sealed:
        return ''
    seal = hmac.new(('cms-config:' + (cfg.get('password') or '')).encode(), (cfg.get('user') or '').encode(), hashlib.sha256).digest()
    try:
        return store.decrypt(sealed, seal)
    except (ValueError, TypeError):
        return ''


def files_from_database(cfg, home):
    """Write the files a site keeps in its database (filestore.py) into home. Returns how many."""
    home, p, n = pathlib.Path(home).resolve(), mysqlstore.prefix(cfg), 0
    db = mysqlstore.connect(cfg)
    try:
        if p + 'files' not in tables_of(db, p):
            return 0
        for r in db.query(f'SELECT path, parts FROM {p}files WHERE part = 0'):
            to = (home / r['path']).resolve()
            if home not in to.parents or r['path'].split('/')[0] not in ROOTS:
                continue
            to.parent.mkdir(parents=True, exist_ok=True)
            with open(to, 'wb') as f:
                for i in range(int(r['parts'])):
                    got = db.query(f'SELECT data FROM {p}files WHERE path = %s AND part = %s', (r['path'], i))
                    if not got:
                        raise ValueError(f'{r["path"]} is not complete in that database')
                    f.write(got[0]['data'])
            n += 1
    finally:
        db.close()
    return n
