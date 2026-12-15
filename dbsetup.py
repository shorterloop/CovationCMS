"""Getting a MySQL database ready, for setup and for moving an older site into MySQL.

check(cfg) tries the connection and, when the database does not exist yet, creates it with the same account.
When that account may not create databases, or does not exist, create_with_admin(cfg, user, password) does it once
with an administrator account (root, usually), which is used for those few statements and never kept.
When nothing answers at the address, mysql_help(cfg) says whether MySQL is installed on this computer and how to
install or start it, for this computer's system.
"""
import os
import pathlib
import platform
import re
import shutil

import mysql
import mysqlstore

LOCAL = {'localhost', '127.0.0.1', '::1', ''}
NAME_RE = re.compile(r'[A-Za-z0-9_$-]{1,64}')
USER_RE = re.compile(r'[A-Za-z0-9_.@-]{1,32}')


def _ident(name):
    if not NAME_RE.fullmatch(name or ''):
        raise ValueError('Use letters, numbers, _ , $ or - for the database name (at most 64)')
    return '`' + name.replace('`', '``') + '`'


def _server(cfg):
    """The same connection without a database: to create one."""
    return mysqlstore.connect({**cfg, 'name': ''})


def is_local(cfg):
    return bool(cfg.get('socket')) or (cfg.get('host') or '').strip().lower() in LOCAL


def check(cfg):
    """{'ok': True, version, secure, tables, users, created} or {'ok': False, 'code', 'message', …} for the setup screen."""
    try:
        return {'ok': True, 'created': False, **mysqlstore.check(cfg)}
    except mysql.Error as e:
        code = getattr(e, 'code', 0)
        if code == 1049:
            return _create_missing(cfg)
        return failure(cfg, e)
    except (OSError, ValueError) as e:
        return {'ok': False, 'code': 'error', 'message': str(e)}


def _create_missing(cfg):
    name = cfg.get('name') or ''
    try:
        db = _server(cfg)
    except mysql.Error as e:
        return failure(cfg, e)
    try:
        db.execute(f'CREATE DATABASE IF NOT EXISTS {_ident(name)} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
    except mysql.Error as e:
        return {'ok': False, 'code': 'cannot_create', 'needsAdmin': True,
                'message': f'There is no database called {name} yet, and the user {cfg.get("user")} may not create one. '
                           f'Create it once with an administrator account (below), or ask your host to create it.',
                'detail': str(e)}
    finally:
        db.close()
    try:
        return {'ok': True, 'created': True, **mysqlstore.check(cfg)}
    except mysql.Error as e:
        return failure(cfg, e)


def failure(cfg, e):
    code = getattr(e, 'code', 0)
    where = cfg.get('socket') or f'{cfg.get("host") or "localhost"}:{cfg.get("port") or 3306}'
    if code == 2003:
        out = {'ok': False, 'code': 'unreachable', 'message': f'Nothing answered at {where}.'}
        if is_local(cfg):
            out['mysql'] = mysql_help(cfg)
            out['message'] += ' ' + ('MySQL is installed on this computer but is not running.' if out['mysql']['installed']
                                     else 'MySQL does not seem to be installed on this computer yet.')
        else:
            out['message'] += ' Check the host and port, and that the database server accepts connections from this computer.'
        return out
    if code == 1045:
        return {'ok': False, 'code': 'denied', 'needsAdmin': is_local(cfg),
                'message': f'MySQL did not accept the username {cfg.get("user")} with that password. Check them, or, if this user '
                           'does not exist yet, create it with an administrator account (below).'}
    if code in (1044, 1142, 1227):
        return {'ok': False, 'code': 'no_rights', 'needsAdmin': True,
                'message': f'The user {cfg.get("user")} cannot open a database called {cfg.get("name")}: it does not exist yet, or this user has no access to it. '
                           'Create it (and give the user access) in one step with an administrator account below.'}
    return {'ok': False, 'code': 'error', 'message': str(e)}


def create_with_admin(cfg, admin_user, admin_password):
    """Create the database and the CMS's user, and give that user the database, with an administrator account.
    The administrator's password is used here only and never saved."""
    name, user, password = cfg.get('name') or '', cfg.get('user') or '', cfg.get('password') or ''
    if not USER_RE.fullmatch(user):
        raise ValueError('Use letters, numbers, dots, dashes or _ for the database username (at most 32)')
    if not admin_user:
        raise ValueError('Enter the administrator username (often root)')
    db_name = _ident(name)
    try:
        db = mysqlstore.connect({**cfg, 'name': '', 'user': admin_user, 'password': admin_password})
    except mysql.Error as e:
        if getattr(e, 'code', 0) == 1045:
            raise ValueError(f'MySQL did not accept the administrator {admin_user} with that password')
        raise ValueError(failure(cfg, e)['message'])
    made_user = False
    try:
        db.execute(f'CREATE DATABASE IF NOT EXISTS {db_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
        hosts = ['localhost', '127.0.0.1', '::1'] if is_local(cfg) else ['%']
        for host in hosts:
            exists = db.query('SELECT COUNT(*) AS n FROM mysql.user WHERE user = %s AND host = %s', (user, host))[0]['n']
            if not exists:
                db.execute('CREATE USER %s@%s IDENTIFIED BY %s', (user, host, password))
                made_user = True
            db.execute(f'GRANT ALL PRIVILEGES ON {db_name}.* TO %s@%s', (user, host))
    except mysql.Error as e:
        raise ValueError(f'The administrator account could not set this up: {e}')
    finally:
        db.close()
    result = check(cfg)
    if not result['ok'] and result.get('code') == 'denied' and not made_user:
        result['message'] = (f'The user {user} already exists with another password. Use its password, '
                             'or choose a new username so a fresh one is made.')
    result['madeUser'] = made_user
    return result


# ---- is MySQL here, and how to get it running

_PLACES = ['/usr/local/mysql/bin/mysqld', '/opt/homebrew/bin/mysqld', '/usr/local/bin/mysqld', '/usr/sbin/mysqld', '/usr/bin/mysqld',
           '/opt/homebrew/bin/mariadbd', '/usr/local/bin/mariadbd', '/usr/sbin/mariadbd', '/usr/bin/mariadbd']


def _installed():
    for name in ('mysqld', 'mariadbd'):
        p = shutil.which(name)
        if p:
            return p
    for p in _PLACES:
        if os.path.exists(p):
            return p
    for pattern in ('/opt/homebrew/opt/mysql*/bin/mysqld', '/usr/local/opt/mysql*/bin/mysqld', '/opt/homebrew/opt/mariadb*/bin/mariadbd'):
        found = sorted(pathlib.Path('/').glob(pattern.lstrip('/')))
        if found:
            return str(found[-1])
    if platform.system() == 'Windows':
        for base in (os.environ.get('ProgramFiles', r'C:\Program Files'), os.environ.get('ProgramFiles(x86)', '')):
            if base:
                found = sorted(pathlib.Path(base).glob('MySQL/MySQL Server */bin/mysqld.exe'))
                if found:
                    return str(found[-1])
    return ''


def _linux_family():
    try:
        text = pathlib.Path('/etc/os-release').read_text()
    except OSError:
        return 'linux'
    ids = ' '.join(re.findall(r'^(?:ID|ID_LIKE)="?([^"\n]+)', text, re.M)).lower()
    for fam in ('debian', 'ubuntu', 'fedora', 'rhel', 'centos', 'arch', 'suse', 'alpine'):
        if fam in ids:
            return {'ubuntu': 'debian', 'centos': 'rhel'}.get(fam, fam)
    return 'linux'


def mysql_help(cfg=None):
    """What the setup screen shows when nothing answers on this computer: install or start steps for its system."""
    system = platform.system()
    path = _installed()
    homebrew = bool(shutil.which('brew'))
    if system == 'Darwin':
        os_name = 'macOS'
        if path:
            steps = ([{'text': 'Start MySQL and keep it running after restarts:', 'code': 'brew services start mysql'}] if homebrew and ('/homebrew/' in path or '/usr/local/opt' in path)
                     else [{'text': 'Open System Settings, find MySQL at the bottom, and press Start MySQL Server.'},
                           {'text': 'Or start it from Terminal:', 'code': 'sudo /usr/local/mysql/support-files/mysql.server start'}])
        else:
            steps = ([{'text': 'Install MySQL with Homebrew (already on this Mac):', 'code': 'brew install mysql'},
                      {'text': 'Start it, now and after every restart:', 'code': 'brew services start mysql'},
                      {'text': 'Make the CMS its own database and user (type this, then the lines Setup shows on the previous screen):', 'code': 'mysql -u root'}]
                     if homebrew else
                     [{'text': 'Download the free MySQL Community Server for macOS (choose the "ARM" file on Apple silicon, "x86" on Intel), open it and follow the installer.',
                       'link': 'https://dev.mysql.com/downloads/mysql/'},
                      {'text': 'The installer asks for a root password: choose one and keep it. You can use it below to create the CMS\'s database.'},
                      {'text': 'MySQL then starts by itself. You can stop or start it in System Settings → MySQL.'}])
    elif system == 'Windows':
        os_name = 'Windows'
        steps = ([{'text': 'Start MySQL: open Services (press Windows, type "services"), find MySQL80, and press Start.'}] if path else
                 [{'text': 'Download the MySQL Installer for Windows and run it. Choose "Server only".', 'link': 'https://dev.mysql.com/downloads/installer/'},
                  {'text': 'Keep the defaults. When it asks for a root password, choose one and keep it: you can use it below to create the CMS\'s database.'},
                  {'text': 'Or, with winget in PowerShell:', 'code': 'winget install Oracle.MySQL'}])
    else:
        fam = _linux_family()
        os_name = {'debian': 'Ubuntu / Debian', 'fedora': 'Fedora', 'rhel': 'Red Hat / CentOS', 'arch': 'Arch Linux', 'suse': 'openSUSE', 'alpine': 'Alpine'}.get(fam, 'Linux')
        install = {'debian': 'sudo apt update && sudo apt install -y mysql-server', 'fedora': 'sudo dnf install -y community-mysql-server',
                   'rhel': 'sudo dnf install -y mysql-server', 'arch': 'sudo pacman -S --needed mariadb && sudo mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql',
                   'suse': 'sudo zypper install -y mariadb', 'alpine': 'sudo apk add mariadb mariadb-client && sudo /etc/init.d/mariadb setup'}.get(fam, 'sudo apt install -y mysql-server')
        service = 'mariadb' if fam in ('arch', 'suse', 'alpine') else ('mysqld' if fam in ('fedora', 'rhel') else 'mysql')
        start = f'sudo systemctl enable --now {service}' if fam != 'alpine' else 'sudo rc-service mariadb start && sudo rc-update add mariadb'
        steps = ([{'text': 'Start MySQL, now and after every restart:', 'code': start}] if path else
                 [{'text': 'Install MySQL:', 'code': install}, {'text': 'Start it, now and after every restart:', 'code': start},
                  {'text': 'Open MySQL as its administrator to make the CMS a database and user (or use the form below):', 'code': 'sudo mysql'}])
    return {'os': os_name, 'installed': bool(path), 'path': path, 'steps': steps,
            'docker': 'docker run -d --name cms-mysql -p 3306:3306 -e MYSQL_ROOT_PASSWORD=choose-a-strong-password --restart unless-stopped mysql:8.4'}
