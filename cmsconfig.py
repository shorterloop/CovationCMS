"""cms-config.py: how the CMS reaches its MySQL database, and the key that encrypts the keys saved in Settings.

It holds the one thing that cannot live in the database: how to reach it. Setup
writes it; everything else is in MySQL. The CMS reads it without running it: only NAME = 'value' lines count.
Settings already in the process environment (CMS_DB_NAME and so on, for Docker or a service manager) win over it."""
import ast
import os
import re

FILE_NAME = 'cms-config.py'
# Where the file is kept: CMS_CONFIG_FILE when set; else on the persistent volume a host mounts (Railway sets
# RAILWAY_VOLUME_MOUNT_PATH), so it is still there after a restart or a new deploy; else next to the cms folder.
VOLUME_VARS = ('RAILWAY_VOLUME_MOUNT_PATH', 'CMS_VOLUME')


def location(home):
    import pathlib
    if os.environ.get('CMS_CONFIG_FILE'):
        return pathlib.Path(os.environ['CMS_CONFIG_FILE']).expanduser()
    vol = next((os.environ[k] for k in VOLUME_VARS if os.environ.get(k)), '')
    if vol:
        path = pathlib.Path(vol).expanduser() / FILE_NAME
        old = pathlib.Path(home) / FILE_NAME
        if not path.exists() and old.is_file():          # a file written before the volume was added: moved onto it
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(old.read_bytes())
                os.chmod(path, 0o600)
            except OSError:
                return old
        return path
    return pathlib.Path(home) / FILE_NAME
# name in the file -> name the CMS uses inside
NAMES = {'DB_NAME': 'CMS_DB_NAME', 'DB_USER': 'CMS_DB_USER', 'DB_PASSWORD': 'CMS_DB_PASSWORD',
         'TABLE_PREFIX': 'CMS_DB_PREFIX', 'DB_TLS': 'CMS_DB_TLS', 'SECRET_KEY': 'CMS_SECRET_KEY',
         'ADMIN_PATH': 'CMS_ADMIN_PATH', 'TRUST_PROXY': 'CMS_TRUST_PROXY',
         'DOCS_ORIGIN': 'CMS_DOCS_ORIGIN', 'DOCS_PATH': 'CMS_DOCS_PATH',
         'FRONT_SITE': 'CMS_FRONT_SITE', 'FILES_IN_DB': 'CMS_FILES_IN_DB'}
INSIDE = {v: k for k, v in NAMES.items()}
NAME = re.compile(r'^[A-Z][A-Z0-9_]*$')


def read(path):
    """{NAME: 'value'} from the file; {} when there is none."""
    try:
        tree = ast.parse(path.read_text(encoding='utf-8'), str(path))
    except FileNotFoundError:
        return {}
    except (SyntaxError, ValueError) as e:
        raise SystemExit(f'{path} cannot be read: {e}')
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and NAME.match(node.targets[0].id):
            try:
                v = ast.literal_eval(node.value)
            except ValueError:
                continue
            if isinstance(v, (str, int)) and not isinstance(v, bool):
                out[node.targets[0].id] = str(v)
    return out


def split_host(host):
    """DB_HOST: 'localhost', 'localhost:3307' or 'localhost:/tmp/mysql.sock' -> (host, port, socket)."""
    host = (host or '').strip()
    if ':/' in host:
        h, sock = host.split(':/', 1)
        return h or 'localhost', '', '/' + sock
    if host.count(':') == 1 and host.rsplit(':', 1)[1].isdigit():
        h, port = host.rsplit(':', 1)
        return h, port, ''
    return host, '', ''


def join_host(host, port, socket):
    host = host or 'localhost'
    if socket:
        return f'{host}:{socket}'
    if port and str(port) != '3306':
        return f'{host}:{port}'
    return host


def inside(values):
    """File names -> the names the CMS uses (CMS_DB_HOST, CMS_DB_PORT, CMS_DB_SOCKET from DB_HOST)."""
    out = {}
    for k, v in values.items():
        if k == 'DB_HOST':
            out['CMS_DB_HOST'], out['CMS_DB_PORT'], out['CMS_DB_SOCKET'] = split_host(v)
        else:
            out[NAMES.get(k, k)] = v
    return out


def apply(path):
    """Load the file into the process environment. Values already there win."""
    for k, v in inside(read(path)).items():
        os.environ.setdefault(k, v)


def render(values):
    """The file's text, set out like wp-config.php."""
    v = dict(values)
    line = lambda name, note='': f'{name} = {v.pop(name, "")!r}' + (f'    # {note}' if note else '')
    out = ['# Covation Labs CMS configuration. Setup wrote it.',
           '# It holds what the CMS needs before it can reach its database; everything else is in MySQL.',
           '# Keep it private: only its owner can read it, and the CMS never serves it.', '',
           '# ** Database settings ** #', line('DB_NAME'), line('DB_USER'), line('DB_PASSWORD'),
           line('DB_HOST', 'add :port or :/path/to/mysql.sock if needed'), line('TABLE_PREFIX'),
           line('DB_TLS', 'preferred, required, verify or off'), '',
           '# ** Encryption key ** #',
           '# Encrypts the keys saved in Settings. Without it they cannot be read: back this file up with the database.',
           line('SECRET_KEY')]
    if v:
        out += ['', '# ** Other settings ** #'] + [line(k) for k in sorted(v)]
    return '\n'.join(out) + '\n'


def write(path, updates):
    """Set values, given by the names the CMS uses inside (CMS_DB_NAME…); None removes one. Owner-only file.
    The new values take effect in the process at once."""
    current = inside(read(path))
    for k, val in updates.items():
        if val is None:
            current.pop(k, None)
        else:
            if '\n' in str(val) or '\r' in str(val):
                raise ValueError('A setting cannot contain a line break')
            current[k] = str(val)
    out = {}
    for k, val in current.items():
        if k in ('CMS_DB_HOST', 'CMS_DB_PORT', 'CMS_DB_SOCKET'):
            continue
        out[INSIDE.get(k, k)] = val
    if any(current.get(k) for k in ('CMS_DB_HOST', 'CMS_DB_PORT', 'CMS_DB_SOCKET')):   # never a made-up localhost
        out['DB_HOST'] = join_host(current.get('CMS_DB_HOST', ''), current.get('CMS_DB_PORT', ''), current.get('CMS_DB_SOCKET', ''))
    tmp = path.with_name(path.name + '.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(render(out))
        f.flush()
        os.fsync(f.fileno())                    # on the disk before the host can stop the process
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    try:
        dfd = os.open(path.parent, os.O_RDONLY)   # and the new name too
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass
    for k, val in updates.items():
        if val is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = str(val)
    if 'CMS_DB_HOST' in updates or 'CMS_DB_PORT' in updates or 'CMS_DB_SOCKET' in updates:
        for k in ('CMS_DB_HOST', 'CMS_DB_PORT', 'CMS_DB_SOCKET'):
            os.environ[k] = current.get(k, '')
