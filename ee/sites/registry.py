"""What the control panel knows: customers, sites, their addresses, who may sign in here, and what happened. One SQLite file,
panel.db, in the panel's folder. It holds no site content and no database password: those are in each site's own folder.
"""
import json
import os
import re
import secrets
import sqlite3
import threading
import time

TABLES = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active', created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL REFERENCES customers(id),
    slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
    state TEXT NOT NULL,                       -- making, running, paused, trash: what it should be
    copy INTEGER NOT NULL DEFAULT 0,           -- a copy: no domain of its own, nothing sent to other servers
    template TEXT NOT NULL DEFAULT '',
    version TEXT NOT NULL DEFAULT '', previous TEXT NOT NULL DEFAULT '',
    db_name TEXT NOT NULL DEFAULT '', db_user TEXT NOT NULL DEFAULT '',
    token TEXT NOT NULL, setup_code TEXT NOT NULL,
    port INTEGER NOT NULL DEFAULT 0,           -- where it last ran: an earlier process may still be stopping there
    seen TEXT NOT NULL DEFAULT '{}',           -- its last answer, shown while it is stopped
    created REAL NOT NULL, deleted REAL);
CREATE TABLE IF NOT EXISTS addresses (host TEXT PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id), since REAL NOT NULL);
CREATE TABLE IF NOT EXISTS people (email TEXT PRIMARY KEY, salt TEXT NOT NULL, hash TEXT NOT NULL, rounds INTEGER NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (fingerprint TEXT PRIMARY KEY, email TEXT NOT NULL, expires REAL NOT NULL, safe INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS access (            -- who got an account in a site from the CMS that runs it (feature.py)
    site_id INTEGER NOT NULL, email TEXT NOT NULL, role TEXT NOT NULL,
    given INTEGER NOT NULL,                    -- 1: chosen on the site's page. 0: they may open every site
    PRIMARY KEY (site_id, email));
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, time REAL NOT NULL, who TEXT NOT NULL, site_id INTEGER, what TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_site ON events (site_id, id);
"""
# Names that would be confusing or are used for something else in front of the base address.
RESERVED = {'www', 'admin', 'api', 'mail', 'smtp', 'ftp', 'ns', 'ns1', 'ns2', 'sites', 'panel', 'static', 'assets', 'localhost', 'trash'}


class Registry:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        os.chmod(path, 0o600)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript(TABLES)
        if not self.one('SELECT id FROM customers'):
            self.run("INSERT INTO customers (id, name, created) VALUES (1, 'Our sites', ?)", time.time())

    def all(self, sql, *args):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql, *args):
        return next(iter(self.all(sql, *args)), None)

    def run(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args)

    # ---- settings
    def get(self, name, default=None):
        row = self.one('SELECT value FROM settings WHERE name = ?', name)
        return json.loads(row['value']) if row else default

    def put(self, name, value):
        self.run('INSERT INTO settings VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value', name, json.dumps(value))

    # ---- sites
    def sites(self):
        return self.all('SELECT * FROM sites ORDER BY name COLLATE NOCASE, id')

    def site(self, sid):
        row = self.one('SELECT * FROM sites WHERE id = ?', int(sid or 0))
        if not row:
            raise ValueError('There is no such site')
        return row

    def free_slug(self, wanted, taken=None):
        base = re.sub(r'[^a-z0-9]+', '-', wanted.lower()).strip('-')[:40].strip('-') or 'site'
        if base in RESERVED:
            base += '-site'
        slug, n = base, 2
        while self.one('SELECT id FROM sites WHERE slug = ?', slug) or taken and taken(slug):
            slug, n = f'{base}-{n}', n + 1
        return slug

    def add_site(self, name, slug, **more):
        row = {'customer_id': 1, 'slug': slug, 'name': name, 'state': 'making', 'token': secrets.token_hex(24),
               'setup_code': secrets.token_hex(16), 'created': time.time(), **more}
        try:
            cur = self.run(f'INSERT INTO sites ({", ".join(row)}) VALUES ({", ".join("?" * len(row))})', *row.values())
        except sqlite3.IntegrityError:
            raise ValueError(f'Another site already uses the address name "{slug}"')
        return self.site(cur.lastrowid)

    def update(self, sid, **values):
        self.run(f'UPDATE sites SET {", ".join(k + " = ?" for k in values)} WHERE id = ?', *values.values(), sid)

    def forget_site(self, sid):
        with self.lock:
            self.run('BEGIN')
            for sql in ('DELETE FROM addresses WHERE site_id = ?', 'DELETE FROM access WHERE site_id = ?', 'DELETE FROM sites WHERE id = ?'):
                self.run(sql, sid)
            self.run('COMMIT')

    # ---- addresses: a domain belongs to one site
    def claim(self, sid, hosts):
        """These are the site's own domains now. Returns the ones that belong to another site: {host: its name}."""
        taken = {}
        with self.lock:
            mine = {r['host'] for r in self.all('SELECT host FROM addresses WHERE site_id = ?', sid)}
            for host in mine - set(hosts):
                self.run('DELETE FROM addresses WHERE host = ?', host)
            for host in set(hosts) - mine:
                other = self.one('SELECT s.name FROM addresses a JOIN sites s ON s.id = a.site_id WHERE a.host = ?', host)
                if other:
                    taken[host] = other['name']
                else:
                    self.run('INSERT INTO addresses VALUES (?, ?, ?)', host, sid, time.time())
        return taken

    def site_at(self, host):
        row = self.one('SELECT site_id FROM addresses WHERE host = ?', host)
        return row['site_id'] if row else None

    # ---- what happened
    def log(self, who, site_id, what):
        self.run('INSERT INTO events (time, who, site_id, what) VALUES (?, ?, ?, ?)', time.time(), who, site_id, what)

    def events(self, site_id=None, limit=50):
        if site_id:
            return self.all(f'SELECT time, who, what FROM events WHERE site_id = ? ORDER BY id DESC LIMIT {int(limit)}', site_id)
        return self.all('SELECT e.time, e.who, e.what, s.name AS site FROM events e LEFT JOIN sites s ON s.id = e.site_id '
                        f'ORDER BY e.id DESC LIMIT {int(limit)}')
