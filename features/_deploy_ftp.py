"""Any host that takes files over FTP: FTPS (FTP over TLS, explicit) by default, plain FTP only when asked for in words.
Plus an optional deploy hook: a URL that gets a POST with JSON after every deploy, for anything else.
Provider contract: features/_deploy_http.py.

Each environment has its own folder: the production folder, and for the others the folder pattern ({folder}-{env} by
default). Uploads are incremental: a manifest of SHA-256 hashes is kept in the CMS's own store, per environment and
server folder (never on the server, where the host could serve it); only changed files go up (to a temporary name, then
renamed, so nobody sees half a page) and files the CMS put there that went are deleted. With no stored manifest, it is
rebuilt once: from an old .cms-deploy.json an earlier version left in the folder (then deleted), else by listing the
folder (MLSD) and comparing files of the same size, else everything is uploaded once.
FTP cannot set a domain up: domain_state lists the records that point the domain at the host's address, and checks DNS.
"""
import ftplib
import hashlib
import hmac
import io
import json
import os
import posixpath
import re
import socket
import ssl
import time
import urllib.parse

from features import _hostkit as kit
from features._deploy_http import DeployError, request

OLD_MANIFEST = '.cms-deploy.json'      # earlier versions kept the manifest in the public folder: read once, then deleted
_MEM = {}                              # manifests when no CMS store is running (unit tests)
PLAIN = 'plain-ftp-unencrypted'

PROVIDER = {
    'id': 'other',
    'name': 'Other (FTP or FTPS)',
    'short': 'Any host that takes files over FTP. Encrypted (FTPS) unless you choose otherwise.',
    'fields': [
        {'key': 'host', 'label': 'FTP server', 'secret': False, 'required': True, 'placeholder': 'ftp.example-host.com',
         'help': 'Shown in your host\'s dashboard, often under FTP accounts.'},
        {'key': 'port', 'label': 'Port', 'secret': False, 'required': False, 'placeholder': '21', 'help': 'Leave empty for 21.'},
        {'key': 'user', 'label': 'FTP user name', 'secret': False, 'required': True,
         'help': 'Best: an FTP account your host lets you limit to the website\'s folders.'},
        {'key': 'password', 'label': 'FTP password', 'secret': True, 'required': True, 'help': 'Saved encrypted, never shown again.'},
        {'key': 'folder', 'label': 'Folder for the live site', 'secret': False, 'required': True, 'placeholder': '/public_html',
         'help': 'The folder your host serves the domain from.'},
        {'key': 'envFolders', 'label': 'Folders for other environments', 'secret': False, 'required': False,
         'placeholder': '{folder}-{env}',
         'help': '{folder} is the live site\'s folder and {env} the environment (qa, staging…). Leave empty for {folder}-{env}.'},
        {'key': 'target', 'label': 'The address your host gives you', 'secret': False, 'required': False,
         'placeholder': 'your-site.example-host.com or 203.0.113.10',
         'help': 'Where your domain should point, from your host\'s dashboard: a host name or an IP address. Used to show '
                 'the DNS records for your domain.'},
        {'key': 'security', 'label': 'Encryption', 'secret': False, 'required': False, 'placeholder': 'ftps',
         'help': f'Leave empty for FTPS (encrypted). Only if your host has no FTPS, type {PLAIN}: your password and every '
                 'file then cross the internet unencrypted, readable by anyone on the way.'},
        {'key': 'hook', 'label': 'Deploy hook (optional)', 'secret': False, 'required': False, 'placeholder': 'https://…',
         'help': 'A URL that gets a POST with JSON ({"event": "deploy", "environment", "url", "uploaded", "deleted", "time"}) '
                 'after every deploy, to start anything else (a cache purge, a build on your host).'},
        {'key': 'hookSecret', 'label': 'Deploy hook secret (optional)', 'secret': True, 'required': False,
         'help': 'If set, each hook request carries X-CMS-Signature: sha256=<HMAC-SHA256 of the body with this secret>.'},
    ],
    'docs': '',
    'domains': False,
}


def _plain(conn):
    return str(conn.get('security') or '').strip().lower() == PLAIN


def _address(conn):
    host, port = (conn.get('host') or '').strip(), str(conn.get('port') or '21').strip()
    if conn.get('_base'):
        u = urllib.parse.urlsplit(conn['_base'])
        host, port = u.hostname, str(u.port or 21)
    host = re.sub(r'^(s?ftps?|ftpes)://', '', host, flags=re.I).split('/')[0]
    if not host or not port.isdigit():
        raise DeployError('Enter the FTP server and port.')
    return host, int(port)


class _Session:
    """One FTP(S) connection, reconnected when the server drops it."""

    def __init__(self, conn):
        self.conn, self.ftp = conn, None

    def open(self):
        host, port = _address(self.conn)
        user, password = (self.conn.get('user') or '').strip(), self.conn.get('password') or ''
        if not user or not password:
            raise DeployError('Enter the FTP user name and password.')
        try:
            if _plain(self.conn):
                ftp = ftplib.FTP(timeout=60)
                ftp.connect(host, port)
                ftp.login(user, password)
            else:
                ca = (self.conn.get('_cafile') or os.environ.get('CMS_TEST_FTP_CAFILE')) if self.conn.get('_base') else None   # tests only
                ctx = ssl.create_default_context(cafile=ca)
                ftp = ftplib.FTP_TLS(context=ctx, timeout=60)
                ftp.connect(host, port)
                ftp.auth()
                ftp.login(user, password)
                ftp.prot_p()                         # the files are encrypted too, not only the password
            ftp.set_pasv(True)
        except ftplib.error_perm as e:
            code = str(e)[:3]
            if code == '530':
                raise DeployError('The FTP server refused the user name or password.')
            if code in ('500', '502', '504', '534') and not _plain(self.conn):
                raise DeployError('This FTP server does not offer FTPS (encrypted FTP). Ask your host to switch it on. '
                                  'Plain FTP is possible, but only if you choose it in words (see Encryption).')
            raise DeployError(f'The FTP server said no ({_words(e)}).')
        except ssl.SSLError as e:
            raise DeployError(f'The FTP server\'s certificate could not be checked ({type(e).__name__}). It must be valid for {host}.')
        except (OSError, EOFError, ftplib.Error) as e:
            raise DeployError(f'Could not reach the FTP server at {host}:{port} ({type(e).__name__}).', retry=True)
        self.ftp = ftp
        return ftp

    def do(self, fn, tries=3):
        last = None
        for attempt in range(tries):
            try:
                if self.ftp is None:
                    self.open()
                return fn(self.ftp)
            except ftplib.error_temp as e:            # 4xx: try again on a fresh connection
                last = DeployError(f'The FTP server was busy ({_words(e)}).', retry=True)
            except (OSError, EOFError) as e:
                last = DeployError(f'The FTP connection dropped ({type(e).__name__}).', retry=True)
            except ftplib.error_perm as e:
                raise DeployError(f'The FTP server said no ({_words(e)}).')
            self.close()
            time.sleep(min(10, 0.5 * 2 ** attempt))
        raise last

    def close(self):
        if self.ftp:
            try:
                self.ftp.quit()
            except Exception:
                try:
                    self.ftp.close()
                except Exception:
                    pass
        self.ftp = None


def _words(e):
    return re.sub(r'\s+', ' ', str(e))[:200]


def _folder(conn, env):
    base = '/' + (conn.get('folder') or '').strip().strip('/')
    if env.get('production'):
        return posixpath.normpath(base)
    pattern = (conn.get('envFolders') or '').strip() or '{folder}-{env}'
    f = pattern.replace('{folder}', base.rstrip('/') or '').replace('{env}', kit.slug(env['id'], 40))
    f = posixpath.normpath('/' + f.strip('/'))
    if f == posixpath.normpath(base):
        raise DeployError('Every environment needs its own folder: put {env} in the folders for other environments.')
    return f


def _mkdirs(ftp, path, made):
    parts, cur = [p for p in path.split('/') if p], ''
    for p in parts:
        cur += '/' + p
        if cur in made:
            continue
        try:
            ftp.mkd(cur)
        except ftplib.error_perm as e:
            if not str(e).startswith('550') and not str(e).startswith('521'):
                raise
        made.add(cur)


def check(conn):
    s = _Session(conn)
    try:
        ftp = s.open()
        ftp.pwd()
        _folder(conn, {'id': 'production', 'production': True})
        host, port = _address(conn)
        how = 'plain FTP, unencrypted' if _plain(conn) else 'FTPS, encrypted'
        return {'ok': True, 'account': f'{conn.get("user")} at {host} ({how})', 'error': ''}
    except DeployError as e:
        return {'ok': False, 'account': '', 'error': str(e)}
    finally:
        s.close()


def ensure_target(conn, env):
    """The environment's folder, created if missing. A folder holds nothing public until deploy() puts files in it."""
    folder = _folder(conn, env)
    s = _Session(conn)
    try:
        s.do(lambda ftp: _mkdirs(ftp, folder, set()))
    finally:
        s.close()
    host, _ = _address(conn)
    address = re.sub(r'^[a-z]+://', '', (conn.get('target') or '').strip().lower()).split('/')[0].rstrip('.')
    # 'host' is where the domain's record points (the web host's address), never the FTP server
    return {'id': folder, 'name': folder, 'folder': folder, 'ftpHost': host, 'host': address, 'url': ''}


def _manifest_key(conn, env, folder):
    host, port = _address(conn)
    ident = hashlib.sha256(f'{host}|{port}|{(conn.get("user") or "").strip()}|{folder}'.encode()).hexdigest()[:16]
    return f'deploy/ftp-manifest/{kit.slug(env["id"], 40)}-{ident}'


def _store():
    try:
        import store
        return store if store.backend is not None else None
    except Exception:
        return None


def load_manifest(key):
    """{path: sha256} of what the last deploy put in the folder, or None when nothing is stored."""
    st = _store()
    v = st.backend.get(key) if st else _MEM.get(key)
    return dict(v['files']) if isinstance(v, dict) and isinstance(v.get('files'), dict) else None


def save_manifest(key, files, env):
    row = {'files': files, 'time': int(time.time()), 'environment': env['id']}
    st = _store()
    if st:
        st.backend.put(key, row)                # quiet: no activity entry for every deploy
    else:
        _MEM[key] = row


def _read_old_manifest(ftp, folder):
    buf = io.BytesIO()
    try:
        ftp.retrbinary(f'RETR {folder}/{OLD_MANIFEST}', buf.write)
        data = json.loads(buf.getvalue() or b'{}')
        files = data.get('files') if isinstance(data, dict) else None
        return {str(k): str(v) for k, v in files.items()} if isinstance(files, dict) else None
    except (ftplib.error_perm, ValueError):
        return None


def _listing(ftp, folder):
    """{path: size} of every file under folder (MLSD), or None when the server has no MLSD."""
    out = {}

    def walk(path, rel):
        for name, facts in ftp.mlsd(path, facts=['type', 'size']):
            t = (facts.get('type') or '').lower()
            if name in ('.', '..') or t in ('cdir', 'pdir'):
                continue
            r = f'{rel}{name}'
            if t == 'dir':
                walk(f'{path}/{name}', r + '/')
            elif t == 'file' and not name.endswith('.cms-upload'):
                out[r] = int(facts.get('size') or -1)
    try:
        walk(folder, '')
    except ftplib.error_perm as e:
        if str(e)[:3] in ('500', '501', '502', '504'):
            return None
        if str(e)[:3] == '550':
            return {}
        raise
    return out


def _rebuild(s, folder, files, progress):
    """What the server already holds of files, when no manifest is stored: an old manifest file, else the listing.
    Returns ({path: sha256} known to be ours and current, how it was found)."""
    old = s.do(lambda ftp: _read_old_manifest(ftp, folder))
    if old is not None:
        return old, 'old manifest'
    listing = s.do(lambda ftp: _listing(ftp, folder))
    if listing is None:
        return {}, 'none'
    known, same = {}, [f for f in files if listing.get(f.path) == f.size]
    for i, f in enumerate(same):                # same size: download once and compare, so nothing is uploaded twice
        progress('Comparing with the files on the server', i, len(same))
        buf = io.BytesIO()
        try:
            s.do(lambda ftp: ftp.retrbinary(f'RETR {folder}/{f.path}', buf.write))
        except DeployError:
            continue
        if hashlib.sha256(buf.getvalue()).hexdigest() == f.sha256:
            known[f.path] = f.sha256
    return known, 'listing'


def _put(ftp, path, data):
    tmp = path + '.cms-upload'
    ftp.storbinary(f'STOR {tmp}', io.BytesIO(data))
    try:
        ftp.rename(tmp, path)
    except ftplib.error_perm:                        # some servers do not rename over a file
        try:
            ftp.delete(path)
        except ftplib.error_perm:
            pass
        ftp.rename(tmp, path)


def deploy(conn, target, env, files, progress):
    folder = target.get('folder') or _folder(conn, env)
    s = _Session(conn)
    try:
        progress('Checking what changed', 0, len(files))
        s.do(lambda ftp: _mkdirs(ftp, folder, set()))
        key = _manifest_key(conn, env, folder)
        old, found = load_manifest(key), 'stored'
        if old is None:
            old, found = _rebuild(s, folder, files, progress)
        new = {f.path: f.sha256 for f in files if f.path != OLD_MANIFEST}
        files = [f for f in files if f.path != OLD_MANIFEST]
        changed = [f for f in files if old.get(f.path) != new[f.path]]
        gone = sorted(set(old) - set(new))
        made = set()
        for i, f in enumerate(changed):
            progress('Uploading', i, len(changed))
            path = f'{folder}/{f.path}'
            data = f.read()

            def up(ftp, path=path, data=data):
                _mkdirs(ftp, posixpath.dirname(path), made)
                _put(ftp, path, data)
            s.do(up)
        for i, rel in enumerate(gone):
            progress('Removing deleted files', i, len(gone))

            def rm(ftp, rel=rel):
                try:
                    ftp.delete(f'{folder}/{rel}')
                except ftplib.error_perm:
                    pass                              # already gone
            s.do(rm)
        for d in sorted({posixpath.dirname(r) for r in gone if '/' in r}, key=lambda x: -x.count('/')):
            def rmd(ftp, d=d):
                try:
                    ftp.rmd(f'{folder}/{d}')
                except ftplib.error_perm:
                    pass                              # not empty: still used
            s.do(rmd)
        def rm_old(ftp):
            try:
                ftp.delete(f'{folder}/{OLD_MANIFEST}')   # left by an earlier version, where the host could serve it
            except ftplib.error_perm:
                pass
        s.do(rm_old)
        save_manifest(key, new, env)
    finally:
        s.close()
    domain = (env.get('domain') or '').strip().lower()
    result = {'url': f'https://{domain}/' if domain else '', 'id': hashlib.sha256(json.dumps(new, sort_keys=True).encode()).hexdigest()[:12],
              'uploaded': len(changed), 'skipped': len(files) - len(changed), 'deleted': len(gone), 'manifest': found}
    hook = (conn.get('hook') or '').strip()
    if hook:
        progress('Calling the deploy hook', 0, 1)
        result['hook'] = call_hook(conn, hook, env, result)
    return result


def call_hook(conn, url, env, result):
    if not re.match(r'^https?://', url, re.I) or (url.lower().startswith('http://') and not conn.get('_base')):
        raise DeployError('The deploy hook must be an https:// address.')
    body = json.dumps({'event': 'deploy', 'environment': env['id'], 'url': result.get('url', ''), 'uploaded': result['uploaded'],
                       'deleted': result['deleted'], 'files': result['uploaded'] + result['skipped'], 'time': int(time.time())}).encode()
    headers = {'Content-Type': 'application/json'}
    if conn.get('hookSecret'):
        headers['X-CMS-Signature'] = 'sha256=' + hmac.new(str(conn['hookSecret']).encode(), body, hashlib.sha256).hexdigest()
    try:
        request('POST', url, headers, body, raw=True, retries=2, ok=tuple(range(200, 300)))
        return 'called'
    except DeployError as e:
        raise DeployError(f'The files are on the server, but the deploy hook failed: {e}', e.status)


# ---------------------------------------------------------------- domains: FTP cannot set them, so show and check the records

def _resolve(name):
    try:
        canonical, aliases, ips = socket.gethostbyname_ex(name)
        return {'name': canonical.rstrip('.').lower(), 'ips': set(ips)}
    except (OSError, UnicodeError):
        return None


def _is_ip(v):
    try:
        socket.inet_pton(socket.AF_INET6 if ':' in v else socket.AF_INET, v)
        return True
    except OSError:
        return False


def _records(conn, domain):
    target = re.sub(r'^[a-z]+://', '', (conn.get('target') or '').strip().lower()).split('/')[0].rstrip('.')
    if not target:
        return target, []
    apex = kit.apex_of(domain) == domain
    if _is_ip(target):
        return target, [{'type': 'AAAA' if ':' in target else 'A', 'name': domain, 'value': target, 'note': ''}]
    if apex:
        return target, [{'type': 'ALIAS', 'name': domain, 'value': target,
                         'note': 'Called ALIAS, ANAME or CNAME flattening. If your DNS provider has none, use an A record with '
                                 'the IP address your host shows.'}]
    return target, [{'type': 'CNAME', 'name': domain, 'value': target, 'note': ''}]


def domain_status(conn, target, env, domain):
    try:
        domain = kit.clean_domain(domain)
    except ValueError as e:
        raise DeployError(str(e))
    want, records = _records(conn, domain)
    if not want:
        return {'status': 'error', 'records': [], 'error': 'Enter the address your host gives you (in the connection), '
                                                           'so the records for the domain can be shown.'}
    note = ' Also add the domain in your host\'s dashboard, so it serves this folder over HTTPS.'
    found = _resolve(domain)
    if not found:
        return {'status': 'pending', 'records': records, 'error': f'{domain} does not point anywhere yet.' + note}
    expect = {want} if _is_ip(want) else ((_resolve(want) or {}).get('ips') or set())
    if found['name'] == want or (expect and found['ips'] & expect):
        return {'status': 'active', 'records': records, 'error': ''}
    return {'status': 'pending', 'records': records, 'error': f'{domain} points somewhere else for now.' + note}


def attach_domain(conn, target, env, domain):
    return domain_status(conn, target, env, domain)
