"""Media storage: put the site's pictures, videos, sound and documents in a bucket and serve them from its CDN address.

Providers: Cloudflare R2, Amazon S3 and other S3-compatible services (AWS Signature V4, signed with r2.sign), and
Bunny Storage (its own API, an AccessKey header). The settings are keys saved in Settings (encrypted in the database),
read with envfile.get, so the server's environment can set them too:

    MEDIA_PROVIDER      r2 | s3 | s3compat | bunny
    MEDIA_ENDPOINT      R2/S3-compatible: https://<account>.r2.cloudflarestorage.com, https://nyc3.digitaloceanspaces.com, ...
                        Bunny: the storage region's host (storage.bunnycdn.com, uk.storage.bunnycdn.com, ...)
    MEDIA_REGION        S3 and S3-compatible (us-east-1, eu-central-1, ...); R2 uses auto
    MEDIA_BUCKET        the bucket; Bunny: the storage zone name
    MEDIA_ACCESS_KEY_ID S3 kinds only
    MEDIA_SECRET        the secret access key; Bunny: the storage zone password
    MEDIA_PUBLIC_URL    the address files are served from: https://media.example.com (a custom domain, CloudFront, a pull zone)
    MEDIA_FOLDER        optional folder inside the bucket

Objects are only ever added: a file's name carries a hash of its content (media/photo.3f2a91c4e0.webp), so it can be
cached for a year, and older publishes, environments and going back keep working.
"""
import datetime
import hashlib
import mimetypes
import posixpath
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request

import r2
from envfile import get

PROVIDERS = {
    'r2': 'Cloudflare R2',
    's3': 'Amazon S3',
    's3compat': 'S3-compatible storage',
    'bunny': 'Bunny Storage',
}
BUNNY_REGIONS = ['storage.bunnycdn.com', 'uk.storage.bunnycdn.com', 'ny.storage.bunnycdn.com', 'la.storage.bunnycdn.com',
                 'sg.storage.bunnycdn.com', 'se.storage.bunnycdn.com', 'br.storage.bunnycdn.com', 'jh.storage.bunnycdn.com',
                 'syd.storage.bunnycdn.com']
NAMES = ('MEDIA_PROVIDER', 'MEDIA_ENDPOINT', 'MEDIA_REGION', 'MEDIA_BUCKET', 'MEDIA_ACCESS_KEY_ID', 'MEDIA_SECRET',
         'MEDIA_PUBLIC_URL', 'MEDIA_FOLDER')
BUCKET_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{1,62}$')
REGION = re.compile(r'^[a-z0-9-]{2,40}$')


def settings(values=None):
    """The settings, from values (a form being tested) or from the saved keys."""
    v = values if values is not None else {n: get(n) for n in NAMES}
    s = {k[6:].lower(): str(v.get(k) or '').strip() for k in NAMES}
    s['endpoint'] = s['endpoint'].rstrip('/')
    s['public_url'] = s['public_url'].rstrip('/')
    s['folder'] = s['folder'].strip('/')
    if s['provider'] == 'r2':
        s['region'] = 'auto'
    elif s['provider'] == 's3':
        s['region'] = s['region'] or 'us-east-1'
        s['endpoint'] = ''
    elif s['provider'] == 's3compat':
        s['region'] = s['region'] or 'us-east-1'
    elif s['provider'] == 'bunny':
        s['endpoint'] = re.sub(r'^https?://', '', s['endpoint'] or BUNNY_REGIONS[0]).split('/')[0]
    return s


def problems(s):
    """What is missing or wrong in settings s, as sentences; [] when they can be used."""
    out = []
    p = s['provider']
    if p not in PROVIDERS:
        return ['Choose where to store files']
    if p == 'bunny':
        if not s['bucket']:
            out.append('Enter the storage zone name')
        if not s['secret']:
            out.append('Enter the storage zone password')
        if s['endpoint'] not in BUNNY_REGIONS:
            out.append('Choose the storage zone region')
    else:
        if not BUCKET_NAME.match(s['bucket']):
            out.append('Enter the bucket name')
        if not s['access_key_id'] or not s['secret']:
            out.append('Enter the access key ID and the secret access key')
        if p in ('r2', 's3compat'):
            u = urllib.parse.urlparse(s['endpoint'])
            if not u.hostname or not (u.scheme == 'https' or u.scheme == 'http' and local_host(u.hostname)):
                out.append('Enter the S3 API endpoint, starting with https://')
        if p in ('s3', 's3compat') and not REGION.match(s['region']):
            out.append('Enter the region, such as us-east-1')
    u = urllib.parse.urlparse(s['public_url'])
    if u.scheme not in ('https', 'http') or not u.hostname or u.query or u.fragment:
        out.append('Enter the public address files are served from, such as https://media.example.com')
    if s['folder'] and not re.fullmatch(r'[A-Za-z0-9._/-]{1,100}', s['folder']):
        out.append('The folder may use letters, numbers, dots, dashes, underscores and slashes')
    return out


def local_host(host):
    """MinIO and the like on this machine or a private network may be plain http."""
    return host in ('localhost', '127.0.0.1', '::1') or host.endswith(('.internal', '.local'))


def configured(s=None):
    return not problems(s or settings())


def target_id(s=None):
    """Changes when files would go somewhere else: then everything is uploaded again."""
    s = s or settings()
    return hashlib.sha1('|'.join((s['provider'], s['endpoint'], s['region'], s['bucket'], s['folder'])).encode()).hexdigest()[:12]


def status():
    s = settings()
    return {'configured': configured(s), 'provider': s['provider'], 'providerName': PROVIDERS.get(s['provider'], ''),
            'bucket': s['bucket'], 'publicUrl': s['public_url'], 'folder': s['folder'], 'region': s['region'],
            'endpoint': s['endpoint']}


# ---------------------------------------------------------------- object names and addresses

def object_key(rel, digest, s=None):
    """media/photo.webp with content hash 3f2a91c4e0... -> <folder>/media/photo.3f2a91c4e0.webp"""
    s = s or settings()
    stem, ext = posixpath.splitext(rel)
    key = f'{stem}.{digest[:10]}{ext.lower()}'
    return f'{s["folder"]}/{key}' if s['folder'] else key


def public_url(key, s=None):
    s = s or settings()
    return s['public_url'] + '/' + urllib.parse.quote(key, safe='/~')


def content_type(name):
    return r2.content_type(name)


CACHE = 'public, max-age=31536000, immutable'


# ---------------------------------------------------------------- requests

def _s3_location(s, key):
    """(scheme, host, path) for a key: path-style on R2 and S3-compatible services, virtual-hosted on Amazon S3."""
    quoted = urllib.parse.quote(key, safe='/~')
    if s['provider'] == 's3':
        return 'https', f'{s["bucket"]}.s3.{s["region"]}.amazonaws.com', '/' + quoted
    u = urllib.parse.urlparse(s['endpoint'])
    return u.scheme, u.netloc, f'/{s["bucket"]}/{quoted}'


def _open(req, timeout):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def request(method, key, s, body=None, path=None, headers=None, timeout=120):
    """One request for an object. body is bytes, or path names a file to stream. Returns (status, response bytes)."""
    extra = {k.lower(): v for k, v in (headers or {}).items()}
    length = len(body) if body is not None else (path.stat().st_size if path is not None else 0)
    if s['provider'] == 'bunny':
        url = f'https://{s["endpoint"]}/{urllib.parse.quote(s["bucket"])}/{urllib.parse.quote(key, safe="/~")}'
        send = {'AccessKey': s['secret']}          # Bunny serves each file with the type its name gives
        if method == 'PUT':
            send['Content-Length'] = str(length)
            send['Content-Type'] = 'application/octet-stream'
    else:
        scheme, host, p = _s3_location(s, key)
        payload_hash = (hashlib.sha256(body).hexdigest() if body is not None else _file_sha256(path) if path is not None
                        else hashlib.sha256(b'').hexdigest())
        now = datetime.datetime.now(datetime.timezone.utc)
        signed = {'host': host, 'x-amz-content-sha256': payload_hash, 'x-amz-date': now.strftime('%Y%m%dT%H%M%SZ'), **extra}
        auth = r2.sign(method, host, p, {}, signed, payload_hash, s['access_key_id'], s['secret'], now, region=s['region'])
        url = f'{scheme}://{host}{p}'
        send = {k: v for k, v in signed.items() if k != 'host'}
        send['Authorization'] = auth
        if method == 'PUT':
            send['Content-Length'] = str(length)
    if path is not None:
        with open(path, 'rb') as f:
            return _open(urllib.request.Request(url, data=f, method=method, headers=send), timeout)
    return _open(urllib.request.Request(url, data=body if method == 'PUT' else None, method=method, headers=send), timeout)


def _error(code, data):
    text = r2._error(data) if data[:1] == b'<' else data[:200].decode('utf-8', 'replace').strip()
    return f'{code}: {text}' if text else str(code)


def put_file(path, key, s=None):
    """Upload the file at path as key. Returns None when it worked, else what went wrong."""
    s = s or settings()
    headers = {'content-type': content_type(key)}
    if s['provider'] != 'bunny':
        headers['cache-control'] = CACHE          # Bunny's pull zone sets its own cache time
    try:
        code, data = request('PUT', key, s, path=path, headers=headers)
    except (urllib.error.URLError, OSError) as e:
        return f'could not reach the storage: {getattr(e, "reason", e)}'
    return None if code in (200, 201) else _error(code, data)


def check(s=None):
    """Write, read back through the public address, and delete a small test file. {'ok', 'message', 'public'}"""
    s = s or settings()
    bad = problems(s)
    if bad:
        return {'ok': False, 'message': '. '.join(bad) + '.'}
    name = f'.cms-check-{secrets.token_hex(4)}.txt'
    key = f'{s["folder"]}/{name}' if s['folder'] else name
    body = b'Covation Labs CMS storage check\n'
    try:
        code, data = request('PUT', key, s, body=body, headers={'content-type': 'text/plain; charset=utf-8'}, timeout=30)
    except (urllib.error.URLError, OSError) as e:
        return {'ok': False, 'message': f'Could not reach {PROVIDERS[s["provider"]]}: {getattr(e, "reason", e)}'}
    if code not in (200, 201):
        hint = ' Check the keys, and that they may write to this bucket.' if code in (401, 403) else \
            ' Check the bucket name and the endpoint.' if code == 404 else ''
        return {'ok': False, 'message': f'{PROVIDERS[s["provider"]]} refused the test file ({_error(code, data)}).{hint}'}
    public, note = False, ''
    try:
        req = urllib.request.Request(public_url(key, s), headers={'User-Agent': 'CovationLabsCMS/1 (storage check)'})
        with urllib.request.urlopen(req, timeout=20) as r:
            public = r.read() == body
            if not public:
                note = f' The public address answered, but with something else.'
    except urllib.error.HTTPError as e:
        note = f' But {s["public_url"]} answered {e.code} for it: make the bucket public through that address.'
    except (urllib.error.URLError, OSError) as e:
        note = f' But {s["public_url"]} could not be reached ({getattr(e, "reason", e)}).'
    try:
        request('DELETE', key, s, timeout=30)
    except (urllib.error.URLError, OSError):
        pass
    if public:
        return {'ok': True, 'public': True, 'message': f'Connected. Files go to {s["bucket"]}{"/" + s["folder"] if s["folder"] else ""} and are served from {s["public_url"]}.'}
    return {'ok': False, 'public': False, 'message': f'The test file was written to {s["bucket"]}.{note}'}


mimetypes.add_type('image/webp', '.webp')
mimetypes.add_type('image/avif', '.avif')
