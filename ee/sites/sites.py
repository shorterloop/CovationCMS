"""What can be done with a site: create, bring in, pause, copy, back up, update, delete. Each site is a folder
(sites/<name>/, a normal CMS_HOME that also runs on its own), its own database with its own database user, and a process.

    panel.db  panel-key          what the panel knows, and the key that seals the database administrator's password
    sites/<name>/                the site's folder, with its cms-config.py
    backups/<name>/*.zip
    code/<version>/              the CMS as it was when a site was created or updated: each site runs from one of these,
                                 so pulling new code changes nothing until you press Update
    logs/<name>.log
"""
import datetime
import hashlib
import json
import os
import pathlib
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.parse

import backups
import cmsconfig
import dbsetup
import mysql
import mysqlstore
import registry
import runner
import store

CMS = pathlib.Path(__file__).resolve().parent.parent.parent
NOT_CODE = {'.git', '.github', 'website', 'docs', 'tests', 'ee/sites', '.docs-local', '.taste-skill'}
TRASH_DAYS, NIGHTLY_DAYS, UPDATE_DAYS, NIGHTLY_HOUR = 30, 14, 30, 2
OWN_NAME = re.compile(r'cms\d+[a-z0-9]{1,20}')         # the databases and users this panel makes: it never drops another
DOMAIN = re.compile(r'(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}')


def _rmtree(folder):
    """Delete a folder. On Windows a file that was just in use can stay locked for a moment."""
    for _ in range(50):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(.1)
    raise ValueError(f'{folder} could not be removed completely')


def lock_home(home):
    """Held while the sites in this folder run, or None when another process has it: two would start every site twice."""
    f = open(home / 'panel.lock', 'a+')
    try:
        if os.name == 'nt':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


class Sites:
    """main: the CMS that runs these sites, when that is not the control panel but a site itself (feature.py, Main)."""

    def __init__(self, home, port, main=None):
        self.main = main
        self.home = pathlib.Path(home).resolve()
        for d in ('sites', 'backups', 'code', 'logs'):
            (self.home / d).mkdir(parents=True, exist_ok=True)
            os.chmod(self.home / d, 0o700)
        self.reg = registry.Registry(self.home / 'panel.db')
        self.key = self._key()
        self.port = port
        self.files_mode = os.environ.get('CMS_ALLOW_FILES') == '1'      # automated tests only, as in the CMS
        self.version, self.version_info = self._this_version()
        self.code_lock = threading.Lock()
        self.run = runner.Runner(self._launch, self._earlier, lambda sid, port: self.reg.update(sid, port=port), self._heard)

    def _key(self):
        p = self.home / 'panel-key'
        if not p.exists():
            with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as f:
                f.write(secrets.token_hex(32))
        return bytes.fromhex(p.read_text().strip())

    # ---------------------------------------------------------------- addresses

    def base(self):
        return (self.reg.get('base') or f'http://localhost:{self.port}').rstrip('/')

    def base_host(self):
        return urllib.parse.urlsplit(self.base()).hostname or 'localhost'

    def apart(self):
        """Each site at an address of its own (harbor.cms.example.com) instead of below the CMS's (cms.example.com/harbor).
        The control panel has no site of its own at its address, and always does it that way."""
        return not self.main or bool(self.reg.get('apart'))

    def below(self, site):
        """'/harbor' when the site is at the CMS's own address, else ''."""
        return '' if self.apart() or self.main.reserved(site['slug']) else '/' + site['slug']

    def address(self, site):
        """Where the site runs: the address its links start with. Its admin's path comes behind it."""
        u = urllib.parse.urlsplit(self.base())
        return self.base() if self.below(site) else f'{u.scheme}://{site["slug"]}.{u.netloc}'

    def admin_url(self, site):
        path = self.below(site) or (self.main.admin if self.main else json.loads(site['seen']).get('adminPath') or '/admin')
        return self.address(site) + path

    def at_path(self, path):
        """The site a path of the CMS's own address is for, or None."""
        site = self.reg.one('SELECT * FROM sites WHERE slug = ?', path.split('/', 2)[1]) if path.startswith('/') else None
        return site if site and site['state'] in ('running', 'paused') and self.below(site) else None

    def set_base(self, url):
        url = str(url or '').strip().rstrip('/')
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ('http', 'https') or not u.hostname or u.path or u.query or u.username \
                or not (u.hostname == 'localhost' or DOMAIN.fullmatch(u.hostname)):
            raise ValueError('Enter an address such as https://sites.example.com')
        self.reg.put('base', url.lower())

    def at(self, host):
        """The site a host name is for, or None."""
        base = '.' + self.base_host()
        if host.endswith(base):
            site = self.reg.one('SELECT * FROM sites WHERE slug = ?', host[:-len(base)])
        else:
            sid = self.reg.site_at(host)
            site = self.reg.site(sid) if sid else None
        return site if site and site['state'] in ('running', 'paused') else None

    def _heard(self, sid, st):
        """A running site told us how it is: which domains are its own, and what to show on the Sites screen."""
        site = self.reg.site(sid)
        hosts = []
        if not site['copy'] and site['state'] in ('running', 'paused'):
            d = str(st.get('domain') or '').lower()
            hosts = [d, d[4:] if d.startswith('www.') else 'www.' + d] if d else []
            hosts += [str(x).lower() for x in st.get('testDomains') or []]
            base = self.base_host()
            hosts = [h for h in dict.fromkeys(hosts) if DOMAIN.fullmatch(h) and h != base and not h.endswith('.' + base)]
        own = self.main.domains() if self.main else set()
        taken = {**self.reg.claim(sid, [h for h in hosts if h not in own]), **{h: self.main.name() for h in hosts if h in own}}
        seen = {k: st.get(k) for k in ('siteName', 'setupNeeded', 'adminPath', 'domain', 'published', 'problems')}
        seen['taken'] = taken
        if seen != json.loads(site['seen']):
            self.reg.update(sid, seen=json.dumps(seen))

    # ---------------------------------------------------------------- the code

    def _code_files(self):
        apart = {str(p) for p in self.main.folders()} if self.main else set()       # the CMS's own site, should it be in here
        for d, dirs, files in os.walk(CMS):
            rel = pathlib.Path(d).relative_to(CMS).as_posix()
            at = '' if rel == '.' else rel + '/'
            dirs[:] = sorted(x for x in dirs if at + x not in NOT_CODE and x not in ('__pycache__', 'node_modules')
                             and os.path.join(d, x) not in apart)
            for f in sorted(files):
                if f not in ('cms-config.py', '.DS_Store') and not f.endswith('.pyc') and not f.startswith('.env'):
                    yield at + f

    def _this_version(self):
        h = hashlib.sha256()
        for rel in self._code_files():
            h.update(rel.encode() + b'\0' + hashlib.sha256((CMS / rel).read_bytes()).digest())
        info = {'date': '', 'commit': (os.environ.get('RAILWAY_GIT_COMMIT_SHA') or '')[:7]}     # a host without git
        try:
            out = subprocess.run(['git', '-C', str(CMS), 'log', '-1', '--format=%h %cs'], capture_output=True, text=True, timeout=10)
            if out.returncode == 0:
                info['commit'], info['date'] = out.stdout.split()
                if subprocess.run(['git', '-C', str(CMS), 'status', '--porcelain'], capture_output=True, text=True, timeout=10).stdout.strip():
                    info['commit'] += ' with changes ' + h.hexdigest()[:4]
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        return h.hexdigest()[:12], info

    def keep_code(self):
        """A copy of the code this panel came with, for sites to run from. Made once per version."""
        with self.code_lock:
            to = self.home / 'code' / self.version
            if not to.is_dir():
                tmp = self.home / 'code' / ('.making-' + secrets.token_hex(4))
                for rel in self._code_files():
                    (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(CMS / rel, tmp / rel)
                (tmp / 'version.json').write_text(json.dumps({**self.version_info, 'kept': time.time()}), encoding='utf-8')
                os.replace(tmp, to)
            return self.version

    def describe_version(self, v):
        try:
            info = json.loads((self.home / 'code' / v / 'version.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            info = self.version_info if v == self.version else {}
        return ' · '.join(x for x in (info.get('date'), info.get('commit') or v) if x)

    def drop_old_code(self):
        used = {self.version} | {s[k] for s in self.reg.sites() for k in ('version', 'previous')}
        with self.code_lock:
            for d in (self.home / 'code').iterdir():
                if d.name not in used:
                    shutil.rmtree(d, ignore_errors=True)

    # ---------------------------------------------------------------- the database server

    def mysql_settings(self):
        m = self.reg.get('mysql')
        if m and m.get('own'):                               # the CMS's own connection, as it is now
            return self.main.database()
        return {**m, 'password': store.decrypt(m['password'], self.key)} if m else None

    def set_mysql(self, cfg):
        """An account that may create databases and users. Tried out for real before it is kept."""
        self.try_mysql(admin := self._admin(cfg))
        self.reg.put('mysql', {**admin, 'password': store.encrypt(admin['password'], self.key)})

    def use_own_mysql(self):
        """The CMS's own connection, when its user may create databases and users too. True when it does."""
        admin = self.main.database()
        try:
            if not admin:
                return False
            self.try_mysql(admin)
        except (ValueError, mysql.Error):
            return False
        self.reg.put('mysql', {'own': True})
        return True

    def _admin(self, cfg):
        host, port, socket = cmsconfig.split_host(cfg.get('host') or 'localhost')
        return {'host': host, 'port': port or '3306', 'socket': socket, 'user': str(cfg.get('user') or '').strip(),
                'password': str(cfg.get('password') or ''), 'tls': 'preferred'}

    def try_mysql(self, admin):
        trial = 'cms0check' + secrets.token_hex(5)
        try:
            made = dbsetup.create_with_admin({**admin, 'name': trial, 'user': trial, 'password': secrets.token_urlsafe(24), 'prefix': 'cms_'},
                                             admin['user'], admin['password'])
        except ValueError:
            try:
                self._drop(admin, trial)                     # it may create databases but not users: leave nothing behind
            except mysql.Error:
                pass
            raise
        self._drop(admin, trial)
        if not made['ok']:
            raise ValueError(made['message'])

    def needs_mysql(self):
        return not self.files_mode and not self.reg.get('mysql')

    def _drop(self, admin, name):
        if not OWN_NAME.fullmatch(name):
            raise ValueError(f'{name} is not a database this control panel made')
        db = mysqlstore.connect({**admin, 'name': ''})
        try:
            db.execute(f'DROP DATABASE IF EXISTS `{name}`')
            for host in ('localhost', '127.0.0.1', '::1') if dbsetup.is_local(admin) else ('%',):
                db.execute('DROP USER IF EXISTS %s@%s', (name, host))
        finally:
            db.close()

    def _new_database(self, site):
        """A database and a user only for this site: what goes wrong in one site cannot reach another's data."""
        if self.files_mode and not self.reg.get('mysql'):
            return None
        admin = self.mysql_settings()
        if not admin:
            raise ValueError('Connect the database server first, in Settings')
        name = f'cms{site["id"]}{re.sub("[^a-z0-9]", "", site["slug"])[:8]}{secrets.token_hex(4)}'
        self.reg.update(site['id'], db_name=name, db_user=name)          # before it exists: a stop here still cleans it up
        cfg = {**{k: admin[k] for k in ('host', 'port', 'socket', 'tls')}, 'name': name, 'user': name,
               'password': secrets.token_urlsafe(24), 'prefix': 'cms_'}
        made = dbsetup.create_with_admin(cfg, admin['user'], admin['password'])
        if not made['ok']:
            raise ValueError(made['message'])
        return cfg

    def _write_config(self, folder, cfg, kept):
        values = {'SECRET_KEY': secrets.token_hex(32), **{k: v for k, v in kept.items() if k in backups.KEPT_CONFIG and v}}
        if cfg:
            values.update(DB_NAME=cfg['name'], DB_USER=cfg['user'], DB_PASSWORD=cfg['password'], TABLE_PREFIX=cfg['prefix'], DB_TLS=cfg['tls'],
                          DB_HOST=cmsconfig.join_host(cfg['host'], cfg['port'], cfg['socket']))
        with os.fdopen(os.open(folder / cmsconfig.FILE_NAME, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as f:
            f.write(cmsconfig.render(values))

    def folder(self, site):
        return self.home / 'sites' / site['slug']

    def _launch(self, sid, code):
        site = self.reg.site(sid)
        folder = self.folder(site)
        env = runner.environment(
            CMS_HOME=str(folder), CMS_CONFIG_FILE=str(folder / cmsconfig.FILE_NAME), CMS_PANEL_TOKEN=site['token'],
            CMS_SETUP_CODE=site['setup_code'], CMS_PUBLIC_URL=self.address(site), CMS_TRUST_PROXY='1', CMS_FILES_IN_DB='0',
            CMS_STOP_WITH_PARENT='1', CMS_STOP_WAIT=str(runner.STOP_SECONDS - 5), CMS_DELIVERY='off' if site['copy'] else 'on',
            **(self.main.tell_site(self, site) if self.main else {}))
        args = ['--template', site['template']] if site['template'] else []
        return self.home / 'code' / (code or site['version']), folder, env, self.home / 'logs' / (site['slug'] + '.log'), args

    def _earlier(self, sid):
        site = self.reg.site(sid)
        return site['port'], site['token']

    # ---------------------------------------------------------------- making a site

    def templates(self):
        out = []
        for d in sorted((CMS / 'templates').iterdir()):
            if d.is_dir():
                try:
                    out.append({'id': d.name, 'name': json.loads((d / 'template.json').read_text(encoding='utf-8')).get('name') or d.name.title()})
                except (OSError, ValueError):
                    out.append({'id': d.name, 'name': d.name.title()})
        return out

    def _make(self, name, who, what, fill, job, **more):
        """A new site: its row, folder and database, filled by fill(folder, database settings) -> settings to keep, then
        started. When any of it fails nothing is left behind."""
        name = ' '.join(str(name or '').split())[:80]
        if not name:
            raise ValueError('Enter a name for the site')
        slug = self.reg.free_slug(name, self.main.taken if self.main else None)
        site = self.reg.add_site(name, slug, version=self.keep_code(), **more)
        sid, folder = site['id'], self.folder(site)
        try:
            if folder.exists():
                raise ValueError(f'There is already a folder {folder}')
            folder.mkdir(parents=True)
            os.chmod(folder, 0o700)
            job.step('Making its database')
            cfg = self._new_database(site)
            kept = fill(folder, cfg)
            self._write_config(folder, cfg, kept or {})
            job.step('Starting the site')
            self.reg.update(sid, state='running')
            self.run.start(sid)
        except Exception as e:
            self.run.stop(sid)
            self._remove(self.reg.site(sid))
            self.reg.log(who, None, f'{name} was not created: {e}')
            raise
        self.reg.log(who, sid, what)
        return {'id': sid}

    def create(self, job, who, name, template=''):
        if template and template not in {t['id'] for t in self.templates()}:
            raise ValueError('There is no such template')
        return self._make(name, who, 'Created', lambda folder, cfg: None, job, template=template)

    def copy_backup(self, job, who, sid, backup, name):
        """Restoring never overwrites a site: the backup becomes a new one, which can then take over."""
        src = self.backup_path(sid, backup)

        def fill(folder, cfg):
            job.step('Putting the backup back')
            return backups.restore(src, folder, cfg)['config']
        site, made = self.reg.site(sid), time.strftime('%d %b %Y, %H:%M', time.strptime(backup[:15], '%Y%m%d-%H%M%S'))
        return self._make(name, who, f'Restored from the backup of {site["name"]} made on {made}', fill, job, copy=1)

    def bring_in(self, job, who, name, folder='', database=None):
        """A site that runs somewhere else, from its folder on this server or from its database. The original is only read."""
        if folder:
            src = pathlib.Path(folder).expanduser().resolve()
            if src == self.home or self.home in src.parents or src in self.home.parents:
                raise ValueError('Choose a folder outside this control panel\'s own')
            config, cfg = backups.read_home(src)
        else:
            src, config = None, {}
            host, port, socket = cmsconfig.split_host(str(database.get('host') or 'localhost'))
            cfg = {'host': host, 'port': port, 'socket': socket, 'user': str(database.get('user') or '').strip(), 'tls': 'preferred',
                   'password': str(database.get('password') or ''), 'name': str(database.get('name') or '').strip(),
                   'prefix': str(database.get('prefix') or 'cms_').strip()}
            if not cfg['name']:
                raise ValueError('Enter the database name')
        if cfg:
            try:
                found = mysqlstore.check(cfg)
            except mysql.Error as e:
                raise ValueError(dbsetup.failure(cfg, e)['message'])
            if 'options' not in found['tables']:
                raise ValueError(f'There is no site in the database {cfg["name"]} with the table prefix {cfg["prefix"]}')
        elif not self.files_mode:
            raise ValueError('That site keeps its data in files. Open its admin and connect a database there first.')

        def fill(to, new):
            job.step('Copying the files')
            n = 0
            if src:
                for rel, p in backups.files_of(src):
                    (to / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p, to / rel)
                    n += 1
            if cfg and not (to / 'site').is_dir():
                n = backups.files_from_database(cfg, to)
            if not (to / 'site').is_dir():
                raise ValueError('The pages of that site were not found. Bring it in from its folder instead.')
            job.log(f'Copied {n} files')
            kept = dict(config)
            if cfg:
                if not new:
                    raise ValueError('Connect the database server first, in Settings')
                kept['SECRET_KEY'] = kept.get('SECRET_KEY') or backups.secret_key(cfg)
                job.step('Copying the database')
                # Through a file on the disk, so a large database does not have to fit in memory.
                part = to / '.copy.jsonl'
                try:
                    with open(part, 'w', encoding='utf-8', newline='\n') as f:
                        rows = backups.dump(cfg, f.write)
                    with open(part, encoding='utf-8', newline='\n') as f:
                        if backups.load(new, f) != rows:
                            raise ValueError('The database was not copied completely. Try again.')
                finally:
                    part.unlink(missing_ok=True)
                backups.settle(new)
            return kept
        return self._make(name, who, 'Brought in from ' + (str(src) if src else f'the database {cfg["name"]}'), fill, job, copy=1)

    # ---------------------------------------------------------------- everyday

    def pause(self, who, sid):
        with self.run.lock(sid):
            self._only(sid, 'running')
            self.reg.update(sid, state='paused')
            self.run.stop(sid)
            self.reg.log(who, sid, 'Paused')

    def resume(self, who, sid):
        with self.run.lock(sid):
            self._only(sid, 'paused')
            self.reg.update(sid, state='running')
            self.reg.log(who, sid, 'Started')
            self.run.start(sid)

    def restart(self, who, sid):
        with self.run.lock(sid):
            self._only(sid, 'running')
            self.run.stop(sid)
            self.reg.log(who, sid, 'Restarted')
            self.run.start(sid)

    def rename(self, who, sid, name):
        name = ' '.join(str(name or '').split())[:80]
        if not name:
            raise ValueError('Enter a name for the site')
        old = self.reg.site(sid)['name']
        self.reg.update(sid, name=name)
        self.reg.log(who, sid, f'Renamed from {old}')

    def make_main(self, who, sid):
        """A copy becomes the real site: its domain leads here, and publishing goes to the hosts it is connected to."""
        with self.run.lock(sid):
            site = self._only(sid, 'running')
            if not site['copy']:
                raise ValueError('This is already the main site')
            d = str(json.loads(site['seen']).get('domain') or '')
            owner = d and self.reg.site_at(d)
            if owner and owner != sid:
                raise ValueError(f'{d} is used by {self.reg.site(owner)["name"]}. Delete that site, or take the domain out of its settings, first.')
            self.run.stop(sid)
            self.reg.update(sid, copy=0)
            self.reg.log(who, sid, 'Made the main site')
            self.run.start(sid)

    def _only(self, sid, *states):
        site = self.reg.site(sid)
        if site['state'] not in states:
            raise ValueError({'trash': 'This site is in the trash', 'paused': 'This site is paused', 'running': 'This site is already running',
                              'making': 'This site is still being created'}[site['state']])
        return site

    # ---------------------------------------------------------------- deleting

    def delete(self, job, who, sid):
        with self.run.lock(sid):
            self._only(sid, 'running', 'paused')
            job.step('Stopping the site')
            self.run.stop(sid)
            job.step('Making a last backup')
            try:
                self.backup(sid, 'deleted')
            except Exception as e:                          # nothing is lost: its folder and database stay for 30 days
                self.reg.log(who, sid, f'The last backup failed: {e}')
            self.reg.claim(sid, [])
            self.reg.update(sid, state='trash', deleted=time.time())
            self.reg.log(who, sid, 'Deleted')

    def undelete(self, who, sid):
        with self.run.lock(sid):
            if self.reg.site(sid)['state'] != 'trash':
                raise ValueError('This site is not in the trash')
            self.reg.update(sid, state='running', deleted=None)
            self.reg.log(who, sid, 'Taken out of the trash')
            self.run.start(sid)

    def _remove(self, site):
        """For good: the database, the folder, the backups, the log."""
        if site['db_name']:
            self._drop(self.mysql_settings(), site['db_name'])
        for d in (self.folder(site), self.home / 'backups' / site['slug']):
            if d.exists():
                _rmtree(d)
        for f in (self.home / 'logs').glob(site['slug'] + '.log*'):
            f.unlink(missing_ok=True)
        self.reg.forget_site(site['id'])

    def purge(self, who, sid):
        with self.run.lock(sid):
            site = self.reg.site(sid)
            if site['state'] != 'trash':
                raise ValueError('Delete the site first')
            self._remove(site)
            self.reg.log(who, None, f'Removed {site["name"]} for good')

    # ---------------------------------------------------------------- backups

    def _settings_of(self, site):
        config = cmsconfig.read(self.folder(site) / cmsconfig.FILE_NAME)
        inside = cmsconfig.inside(config)
        return config, {k: inside.get('CMS_DB_' + k.upper(), '') for k in mysqlstore_keys} if site['db_name'] else None

    def backup(self, sid, why):
        with self.run.lock(sid):
            site, until = self.reg.site(sid), time.time() + 60
            while self.run.port(sid) and time.time() < until and (runner.ask(self.run.port(sid), site['token']) or {}).get('busy'):
                time.sleep(.5)                              # a publish is running: the backup should hold all of it
            config, cfg = self._settings_of(site)
            name = f'{time.strftime("%Y%m%d-%H%M%S")}-{why}.zip'
            path = backups.make(self.home / 'backups' / site['slug'] / name, self.folder(site), cfg, config, site=site['name'],
                                version=site['version'], why=why)
            self.reg.put(f'backup-problem:{sid}', '')
            return path.name

    def list_backups(self, site):
        out = []
        for p in (self.home / 'backups' / site['slug']).glob('*.zip'):
            m = re.fullmatch(r'(\d{8}-\d{6})-(\w+)', p.stem)
            if m:
                out.append({'name': p.name, 'time': time.mktime(time.strptime(m[1], '%Y%m%d-%H%M%S')), 'why': m[2], 'size': p.stat().st_size})
        return sorted(out, key=lambda b: b['name'], reverse=True)

    def backup_path(self, sid, name):
        site = self.reg.site(sid)
        if name not in {b['name'] for b in self.list_backups(site)}:
            raise ValueError('There is no such backup')
        return self.home / 'backups' / site['slug'] / name

    def delete_backup(self, who, sid, name):
        self.backup_path(sid, name).unlink()
        self.reg.log(who, sid, f'Deleted the backup {name}')

    def nightly(self, now=None):
        """Once a night: a backup of every site, old backups and old trash removed."""
        now = now or time.time()
        for site in self.reg.sites():
            sid = site['id']
            if site['state'] in ('running', 'paused'):
                try:
                    self.backup(sid, 'nightly')
                except Exception as e:
                    self.reg.put(f'backup-problem:{sid}', f'The backup of {time.strftime("%d %b")} failed: {e}')
                    self.reg.log('', sid, f'The nightly backup failed: {e}')
                for b in self.list_backups(site)[1:]:        # the newest always stays
                    if now - b['time'] > {'nightly': NIGHTLY_DAYS, 'update': UPDATE_DAYS}.get(b['why'], 10 ** 6) * 86400:
                        (self.home / 'backups' / site['slug'] / b['name']).unlink(missing_ok=True)
            elif site['state'] == 'trash' and now - site['deleted'] > TRASH_DAYS * 86400:
                try:
                    self.purge('', sid)
                except Exception as e:
                    self.reg.log('', sid, f'Could not be removed for good: {e}')
        self.drop_old_code()

    def night_watch(self):
        if not self.reg.get('nightly'):                      # a new control panel: the first night is tonight
            self.reg.put('nightly', datetime.date.today().isoformat())
        while not self.run.ending.wait(60):
            n = datetime.datetime.now()
            if n.hour >= NIGHTLY_HOUR and self.reg.get('nightly') != n.strftime('%Y-%m-%d'):
                self.reg.put('nightly', n.strftime('%Y-%m-%d'))
                self.nightly()

    # ---------------------------------------------------------------- updates

    def update(self, job, who, sid, back=False):
        """Run the site on the code this panel came with (or, back, on the one before). It goes back by itself when it does
        not start, or when a feature that worked no longer loads."""
        with self.run.lock(sid):
            site = self._only(sid, 'running', 'paused')
            old, new = site['version'], site['previous'] if back else self.keep_code()
            if not new or new == old:
                raise ValueError('There is no earlier version to go back to' if back else f'{site["name"]} is up to date')
            job.step(f'{site["name"]}: making a backup')
            self.backup(sid, 'update')
            if site['state'] == 'paused':
                self.reg.update(sid, version=new, previous=old)
                self.reg.log(who, sid, f'Updated to {self.describe_version(new)} while paused')
                return
            job.step(f'{site["name"]}: starting the new version' if not back else f'{site["name"]}: starting the earlier version')
            had = set(json.loads(site['seen']).get('problems') or [])
            self.run.stop(sid)
            try:
                st = self.run.start(sid, new)
                broken = [x for x in st.get('problems') or [] if x not in had]
                if broken:
                    raise runner.Failed(broken[0])
            except runner.Failed as e:
                self.run.stop(sid)
                self.reg.log(who, sid, f'The update to {self.describe_version(new)} failed: {e} It went back to the version before.')
                self.run.start(sid)
                raise runner.Failed(f'{site["name"]} went back to the version it had. The update failed: {e}')
            self.reg.update(sid, version=new, previous=old)
            self.reg.put(f'stay:{sid}', old if back else '')         # someone went back from it: not updated to it by itself
            self.reg.log(who, sid, f'{"Went back" if back else "Updated"} to {self.describe_version(new)}')

    def update_all(self, job, who):
        """One after another. The first one that fails stops the rest."""
        todo = [s for s in self.reg.sites() if s['state'] in ('running', 'paused') and s['version'] != self.version]
        for i, s in enumerate(todo):
            job.step(f'Updating {s["name"]}', i, len(todo))
            try:
                self.update(job, who, s['id'])
            except Exception as e:
                rest = len(todo) - i - 1
                raise ValueError(str(e) + (f' {rest} other site{"s were" if rest != 1 else " was"} left as {"they were" if rest != 1 else "it was"}.' if rest else ''))

    # ---------------------------------------------------------------- the panel starts and stops

    def start(self):
        for s in self.reg.sites():
            if s['state'] == 'making':                      # the panel stopped in the middle of creating it
                try:
                    self._remove(s)
                    self.reg.log('', None, f'{s["name"]} was not finished when the control panel stopped, so it was removed')
                except Exception as e:
                    self.reg.log('', s['id'], f'It was not finished, and could not be removed: {e}')
        self.run.start_all([s['id'] for s in self.reg.sites() if s['state'] == 'running'])
        threading.Thread(target=self.night_watch, daemon=True, name='nights').start()

    def show(self, s, full=False):
        """A site as the screen gets it. The setup link only while nobody owns the site yet."""
        if full and self.run.port(s['id']):                 # its own page: how it is now, not ten seconds ago
            st = runner.ask(self.run.port(s['id']), s['token'])
            if st and not st.get('starting'):
                self._heard(s['id'], st)
                s = self.reg.site(s['id'])
        seen, info = json.loads(s['seen']), self.run.state(s['id'])
        admin, shared = self.admin_url(s), bool(self.below(s))
        d = seen.get('domain') or ''
        own = bool(d) and self.reg.site_at(d) == s['id']
        out = {'id': s['id'], 'name': s['name'], 'state': s['state'], 'running': info['state'], 'error': info['error'], 'copy': bool(s['copy']),
               'address': admin if shared else self.address(s), 'admin': admin, 'domain': d,
               'live': f'https://{d}' if own else '' if shared else self.address(s),        # '': visitors have no way to it yet
               'taken': seen.get('taken') or {}, 'published': seen.get('published'), 'problems': seen.get('problems') or [],
               'backupProblem': self.reg.get(f'backup-problem:{s["id"]}') or '', 'outdated': s['version'] != self.version,
               'setupNeeded': bool(seen.get('setupNeeded')), 'deleted': s['deleted'],
               'setup': admin + '#setup=' + s['setup_code'].upper() if seen.get('setupNeeded') else ''}
        if full:
            out.update(version=self.describe_version(s['version']), previous=self.describe_version(s['previous']) if s['previous'] else '',
                       folder=str(self.folder(s)), created=s['created'], backups=self.list_backups(s), events=self.reg.events(s['id'], 30))
        return out


mysqlstore_keys = ('host', 'port', 'socket', 'user', 'password', 'name', 'prefix', 'tls')
