"""The store in MySQL, in plain tables: <prefix>users, <prefix>options (one row per setting),
<prefix>secrets (encrypted keys), <prefix>documents (all other data, by key) and <prefix>activity (who changed what).

Reads are cached for a moment, because settings are read many times per request; the CMS runs as one process, and
its own writes update the cache at once.
"""
import json
import threading
import time

import mysql

SCHEMA_VERSION = 1
CACHE_SECONDS = 2.0


def tables(p):
    return [
        f"""CREATE TABLE IF NOT EXISTS {p}options (
            option_name VARCHAR(191) NOT NULL PRIMARY KEY,
            option_value LONGTEXT NOT NULL,
            updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        f"""CREATE TABLE IF NOT EXISTS {p}users (
            login VARCHAR(191) NOT NULL PRIMARY KEY,
            name VARCHAR(255) NOT NULL DEFAULT '',
            role VARCHAR(40) NOT NULL DEFAULT 'editor',
            data LONGTEXT NOT NULL,
            created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
            updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        f"""CREATE TABLE IF NOT EXISTS {p}secrets (
            name VARCHAR(100) NOT NULL PRIMARY KEY,
            value TEXT NOT NULL,
            last4 VARCHAR(8) NOT NULL DEFAULT '',
            updated DOUBLE NOT NULL,
            updated_by VARCHAR(191) NOT NULL DEFAULT ''
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        f"""CREATE TABLE IF NOT EXISTS {p}documents (
            doc_key VARCHAR(191) NOT NULL PRIMARY KEY,
            value LONGTEXT NOT NULL,
            updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        f"""CREATE TABLE IF NOT EXISTS {p}activity (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            time DOUBLE NOT NULL,
            user VARCHAR(191) NOT NULL,
            kind VARCHAR(20) NOT NULL,
            action VARCHAR(60) NOT NULL,
            target VARCHAR(191) NOT NULL,
            summary TEXT NOT NULL,
            before_value LONGTEXT NULL,
            after_value LONGTEXT NULL,
            extra LONGTEXT NULL,
            reverted_at DOUBLE NULL,
            reverted_by VARCHAR(191) NULL,
            KEY target_time (target, time),
            KEY user_time (user, time)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        # Forgot your password? Add a row here (login = your email or username, new_password = the new one, as plain text)
        # and sign in with it: the CMS hashes it, then deletes the row. See README "Forgot your password".
        f"""CREATE TABLE IF NOT EXISTS {p}password_reset (
            login VARCHAR(191) NOT NULL PRIMARY KEY,
            new_password VARCHAR(255) NOT NULL,
            created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    ]


def connect(cfg):
    return mysql.connect(host=cfg.get('host') or '127.0.0.1', port=int(cfg.get('port') or 3306), user=cfg.get('user') or '',
                         password=cfg.get('password') or '', database=cfg.get('name') or '', unix_socket=cfg.get('socket') or '',
                         tls=cfg.get('tls') or 'preferred')


def check(cfg):
    """Connect, report what is there. Raises mysql.Error with a readable message."""
    db = connect(cfg)
    try:
        p = prefix(cfg)
        have = {r['t'] for r in db.query('SELECT table_name AS t FROM information_schema.tables WHERE table_schema = DATABASE()')}
        mine = [t for t in ('options', 'users', 'secrets', 'documents', 'activity') if p + t in have]
        users = db.query(f'SELECT COUNT(*) AS n FROM {p}users')[0]['n'] if p + 'users' in have else 0
        return {'version': db.server_version, 'secure': db.secure, 'tables': mine, 'users': users}
    finally:
        db.close()


def prefix(cfg):
    p = cfg.get('prefix') if cfg.get('prefix') is not None else 'cms_'
    if not all(c.isalnum() or c == '_' for c in p):
        raise ValueError('The table prefix may only use letters, digits and _')
    return p


class MySQLBackend:
    name = 'mysql'

    def __init__(self, cfg, data):
        self.cfg, self.data, self.p = cfg, data, prefix(cfg)
        self.local = threading.local()
        self.cache, self.cache_lock = {}, threading.RLock()
        db = self.db()
        for sql in tables(self.p):
            db.execute(sql)
        db.execute(f"INSERT IGNORE INTO {self.p}options (option_name, option_value) VALUES ('_schema', %s)", (str(SCHEMA_VERSION),))

    # -- connections: one per thread, reconnected when the server dropped it
    def db(self):
        c = getattr(self.local, 'conn', None)
        if c is None:
            c = self.local.conn = connect(self.cfg)
            self.local.used = time.time()
        elif time.time() - self.local.used > 60:
            try:
                c.ping()
            except mysql.Error:
                c = self.local.conn = connect(self.cfg)
        self.local.used = time.time()
        return c

    def run(self, fn):
        try:
            return fn(self.db())
        except mysql.ConnectionLost:
            self.local.conn = None
            return fn(self.db())

    def q(self, sql, params=None):
        return self.run(lambda d: d.query(sql, params))

    def x(self, sql, params=None):
        return self.run(lambda d: d.execute(sql, params))

    # -- cache
    def _cached(self, key):
        with self.cache_lock:
            hit = self.cache.get(key)
            if hit and time.time() - hit[0] < CACHE_SECONDS:
                return True, hit[1]
        return False, None

    def _remember(self, key, value):
        with self.cache_lock:
            self.cache[key] = (time.time(), json.loads(json.dumps(value)) if value is not None else None)

    # -- documents
    def get(self, key):
        ok, v = self._cached(key)
        if ok:
            return json.loads(json.dumps(v)) if v is not None else None
        if key == 'settings':
            rows = self.q(f"SELECT option_name, option_value FROM {self.p}options WHERE option_name NOT LIKE '\\_%%'")
            v = {r['option_name']: json.loads(r['option_value']) for r in rows} or None
        elif key == 'users':
            rows = self.q(f'SELECT login, name, role, data FROM {self.p}users ORDER BY login')
            v = {r['login']: {**json.loads(r['data']), 'name': r['name'], 'role': r['role']} for r in rows} or None
            if v:
                for u in v.values():
                    if not u.get('name'):
                        u.pop('name', None)
        else:
            rows = self.q(f'SELECT value FROM {self.p}documents WHERE doc_key = %s', (key,))
            v = json.loads(rows[0]['value']) if rows else None
        self._remember(key, v)
        return v

    def put(self, key, value):
        if key == 'settings':
            def work(d):
                d.execute('START TRANSACTION')
                try:
                    have = {r['option_name'] for r in d.query(f"SELECT option_name FROM {self.p}options WHERE option_name NOT LIKE '\\_%%'")}
                    for k, v in value.items():
                        d.execute(f'INSERT INTO {self.p}options (option_name, option_value) VALUES (%s, %s) '
                                  'ON DUPLICATE KEY UPDATE option_value = VALUES(option_value)', (k, json.dumps(v, ensure_ascii=False)))
                    for k in have - set(value):
                        d.execute(f'DELETE FROM {self.p}options WHERE option_name = %s', (k,))
                    d.execute('COMMIT')
                except Exception:
                    d.execute('ROLLBACK')
                    raise
            self.run(work)
        elif key == 'users':
            def work(d):
                d.execute('START TRANSACTION')
                try:
                    have = {r['login'] for r in d.query(f'SELECT login FROM {self.p}users')}
                    for login, u in value.items():
                        rest = {k: v for k, v in u.items() if k not in ('name', 'role')}
                        d.execute(f'INSERT INTO {self.p}users (login, name, role, data) VALUES (%s, %s, %s, %s) '
                                  'ON DUPLICATE KEY UPDATE name = VALUES(name), role = VALUES(role), data = VALUES(data)',
                                  (login, u.get('name') or '', u.get('role') or 'editor', json.dumps(rest, ensure_ascii=False)))
                    for login in have - set(value):
                        d.execute(f'DELETE FROM {self.p}users WHERE login = %s', (login,))
                    d.execute('COMMIT')
                except Exception:
                    d.execute('ROLLBACK')
                    raise
            self.run(work)
        else:
            self.x(f'INSERT INTO {self.p}documents (doc_key, value) VALUES (%s, %s) ON DUPLICATE KEY UPDATE value = VALUES(value)',
                   (key, json.dumps(value, ensure_ascii=False)))
        self._remember(key, value)

    def delete(self, key):
        if key == 'settings':
            self.x(f"DELETE FROM {self.p}options WHERE option_name NOT LIKE '\\_%%'")
        elif key == 'users':
            self.x(f'DELETE FROM {self.p}users')
        else:
            self.x(f'DELETE FROM {self.p}documents WHERE doc_key = %s', (key,))
        self._remember(key, None)

    def keys(self, prefix=''):
        like = prefix.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        out = [r['doc_key'] for r in self.q(f'SELECT doc_key FROM {self.p}documents WHERE doc_key LIKE %s ORDER BY doc_key', (like,))]
        for special in ('settings', 'users'):
            if special.startswith(prefix) and self.get(special) is not None:
                out.append(special)
        return sorted(out)

    # -- secrets
    def secrets(self):
        ok, v = self._cached('\0secrets')
        if ok:
            return v
        v = {r['name']: {'value': r['value'], 'last4': r['last4'], 'updated': r['updated'], 'by': r['updated_by']}
             for r in self.q(f'SELECT name, value, last4, updated, updated_by FROM {self.p}secrets')}
        self._remember('\0secrets', v)
        return v

    def put_secret(self, name, row):
        if row is None:
            self.x(f'DELETE FROM {self.p}secrets WHERE name = %s', (name,))
        else:
            self.x(f'INSERT INTO {self.p}secrets (name, value, last4, updated, updated_by) VALUES (%s, %s, %s, %s, %s) '
                   'ON DUPLICATE KEY UPDATE value = VALUES(value), last4 = VALUES(last4), updated = VALUES(updated), '
                   'updated_by = VALUES(updated_by)', (name, row['value'], row.get('last4', ''), row['updated'], row.get('by', '')))
        with self.cache_lock:
            self.cache.pop('\0secrets', None)

    # -- activity
    CORE = ('id', 'time', 'user', 'kind', 'action', 'target', 'summary', 'before', 'after', 'revertedAt', 'revertedBy')

    def _row(self, r):
        e = {'id': r['id'], 'time': r['time'], 'user': r['user'], 'kind': r['kind'], 'action': r['action'], 'target': r['target'],
             'summary': r['summary'], 'before': json.loads(r['before_value']) if r['before_value'] is not None else None,
             'after': json.loads(r['after_value']) if r['after_value'] is not None else None}
        if r['reverted_at']:
            e['revertedAt'], e['revertedBy'] = r['reverted_at'], r['reverted_by']
        if r['extra']:
            e.update(json.loads(r['extra']))
        return e

    def add_activity(self, e):
        extra = {k: v for k, v in e.items() if k not in self.CORE}
        def work(d):
            d.execute(f'INSERT INTO {self.p}activity (time, user, kind, action, target, summary, before_value, after_value, extra) '
                      'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)',
                      (e['time'], e['user'], e['kind'], e['action'], e['target'][:191], e.get('summary') or '',
                       json.dumps(e.get('before'), ensure_ascii=False) if 'before' in e else None,
                       json.dumps(e.get('after'), ensure_ascii=False) if 'after' in e else None,
                       json.dumps(extra, ensure_ascii=False) if extra else None))
            return d.insert_id
        return self.run(work)

    def update_activity(self, eid, **ch):
        sets, vals = [], []
        for k, v in ch.items():
            col = {'after': 'after_value', 'time': 'time', 'summary': 'summary', 'revertedAt': 'reverted_at', 'revertedBy': 'reverted_by'}.get(k)
            if col:
                sets.append(f'{col} = %s')
                vals.append(json.dumps(v, ensure_ascii=False) if k == 'after' else v)
        if sets:
            self.x(f'UPDATE {self.p}activity SET {", ".join(sets)} WHERE id = %s', (*vals, eid))

    def last_activity(self, user, target):
        rows = self.q(f'SELECT * FROM {self.p}activity WHERE target = %s ORDER BY id DESC LIMIT 1', (target,))
        return self._row(rows[0]) if rows and rows[0]['user'] == user else None

    def activity(self, limit=50, before_id=None, target=None, user=None):
        where, vals = [], []
        if before_id:
            where.append('id < %s')
            vals.append(int(before_id))
        if target:
            if target.endswith('*'):
                where.append('target LIKE %s')
                vals.append(target[:-1].replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%')
            else:
                where.append('target = %s')
                vals.append(target)
        if user:
            where.append('user = %s')
            vals.append(user)
        sql = f'SELECT * FROM {self.p}activity' + (' WHERE ' + ' AND '.join(where) if where else '') + ' ORDER BY id DESC LIMIT %s'
        return [self._row(r) for r in self.q(sql, (*vals, int(limit)))]

    def activity_entry(self, eid):
        rows = self.q(f'SELECT * FROM {self.p}activity WHERE id = %s', (int(eid),))
        return self._row(rows[0]) if rows else None
