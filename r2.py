"""Copy a built site to a Cloudflare R2 bucket (S3 API, AWS Signature V4), one folder per environment.

Keys: <R2_SITE_PREFIX>/<environment>/<path>. Only files that changed are uploaded. Files this CMS uploaded before and
that are gone are deleted; nothing else in the bucket is ever touched (a manifest of what was uploaded is kept).
"""
import datetime
import hashlib
import hmac
import json
import mimetypes
import pathlib
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from envfile import get

HASHED = ('.woff2', '.woff', '.ttf', '.otf')


def settings():
    endpoint = get('R2_ENDPOINT').rstrip('/')
    bucket = get('R2_BUCKET')
    if endpoint and bucket and endpoint.endswith('/' + bucket):        # some .env files put the bucket in the endpoint
        endpoint = endpoint[: -len(bucket) - 1]
    return {'endpoint': endpoint, 'bucket': bucket, 'key': get('R2_ACCESS_KEY_ID'), 'secret': get('R2_SECRET_ACCESS_KEY'),
            'public': get('R2_PUBLIC_BASE_URL').rstrip('/'), 'prefix': get('R2_SITE_PREFIX', 'cms-site').strip('/')}


def configured():
    s = settings()
    return all((s['endpoint'], s['bucket'], s['key'], s['secret']))


def status():
    s = settings()
    return {'configured': configured(), 'bucket': s['bucket'], 'prefix': s['prefix'], 'publicBase': s['public'],
            'endpointHost': urllib.parse.urlparse(s['endpoint']).hostname or ''}


def folder(env):
    s = settings()
    return f'{s["prefix"]}/{env}/' if s['prefix'] else f'{env}/'


# ---------------------------------------------------------------- AWS Signature V4

def _h(key, msg):
    return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()


def sign(method, host, path, query, headers, payload_hash, key, secret, now, region='auto', service='s3'):
    """Returns the Authorization header. path is already URI-encoded; headers are lower-case names."""
    amz_date = now.strftime('%Y%m%dT%H%M%SZ')
    day = amz_date[:8]
    q = '&'.join(f'{urllib.parse.quote(k, safe="-_.~")}={urllib.parse.quote(str(v), safe="-_.~")}' for k, v in sorted(query.items()))
    names = sorted(headers)
    canonical_headers = ''.join(f'{n}:{" ".join(str(headers[n]).split())}\n' for n in names)
    signed = ';'.join(names)
    canonical = '\n'.join([method, path, q, canonical_headers, signed, payload_hash])
    scope = f'{day}/{region}/{service}/aws4_request'
    to_sign = '\n'.join(['AWS4-HMAC-SHA256', amz_date, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    k = _h(_h(_h(_h(('AWS4' + secret).encode(), day), region), service), 'aws4_request')
    signature = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    return f'AWS4-HMAC-SHA256 Credential={key}/{scope}, SignedHeaders={signed}, Signature={signature}'


def request(method, key='', body=b'', query=None, extra=None, timeout=60):
    s = settings()
    u = urllib.parse.urlparse(s['endpoint'])
    path = '/' + s['bucket'] + ('/' + urllib.parse.quote(key, safe='/~') if key else '')
    payload_hash = hashlib.sha256(body).hexdigest()
    now = datetime.datetime.now(datetime.timezone.utc)
    headers = {'host': u.netloc, 'x-amz-content-sha256': payload_hash, 'x-amz-date': now.strftime('%Y%m%dT%H%M%SZ')}
    for k, v in (extra or {}).items():
        headers[k.lower()] = v
    auth = sign(method, u.netloc, path, query or {}, headers, payload_hash, s['key'], s['secret'], now)
    url = f'{u.scheme}://{u.netloc}{path}' + ('?' + urllib.parse.urlencode(sorted((query or {}).items()), quote_via=urllib.parse.quote) if query else '')
    send_headers = {k: v for k, v in headers.items() if k != 'host'}
    send_headers['Authorization'] = auth
    req = urllib.request.Request(url, data=body if method in ('PUT', 'POST') else None, method=method, headers=send_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _error(data):
    try:
        root = ET.fromstring(data)
        return ' '.join(x.text or '' for x in root if x.tag.split('}')[-1] in ('Code', 'Message')).strip()
    except ET.ParseError:
        return data[:200].decode('utf-8', 'replace')


def check():
    """A read-only test of the keys: list one object under the CMS folder."""
    if not configured():
        return {'ok': False, 'message': 'R2 is not set up: add R2_ENDPOINT, R2_BUCKET, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY to .env.'}
    try:
        code, data = request('GET', query={'list-type': '2', 'max-keys': '1', 'prefix': folder('')[:-1]}, timeout=20)
    except urllib.error.URLError as e:
        return {'ok': False, 'message': f'Could not reach R2: {e.reason}'}
    if code == 200:
        return {'ok': True, 'message': f'Connected to bucket {settings()["bucket"]}. Environments go in {folder("<environment>")}.'}
    return {'ok': False, 'message': f'R2 answered {code}: {_error(data)}'}


# ---------------------------------------------------------------- sync

def cache_control(rel):
    ext = pathlib.PurePosixPath(rel).suffix.lower()
    if ext in ('.html', '.htm', '.xml', '.txt', '.json', '') or rel in ('CNAME',):
        return 'public, max-age=0, must-revalidate'
    if ext in HASHED or '/_v/' in rel:
        return 'public, max-age=31536000, immutable'
    return 'public, max-age=86400, stale-while-revalidate=604800'


def content_type(rel):
    t = mimetypes.guess_type(rel)[0] or 'application/octet-stream'
    if t.startswith('text/') or t in ('application/javascript', 'application/json', 'image/svg+xml', 'application/xml'):
        t += '; charset=utf-8'
    if rel.endswith('.webmanifest'):
        t = 'application/manifest+json; charset=utf-8'
    return t


def sync(site_dir, env, manifest, progress=None):
    """Upload site_dir to <prefix>/<env>/. manifest is (load, save): what was uploaded last time, kept in the database.
    Returns {'uploaded', 'deleted', 'unchanged', 'errors'}."""
    if not configured():
        return None
    site_dir = pathlib.Path(site_dir)
    load_manifest, save_manifest = manifest
    old = load_manifest() or {}
    files = {p.relative_to(site_dir).as_posix(): p for p in sorted(site_dir.rglob('*')) if p.is_file() and not p.name.endswith('.gz')
             and not any(part.startswith('.') for part in p.relative_to(site_dir).parts)}
    sums = {rel: hashlib.md5(p.read_bytes()).hexdigest() for rel, p in files.items()}
    todo = [rel for rel in files if old.get(rel) != sums[rel]]
    gone = [rel for rel in old if rel not in files]
    base = folder(env)
    result = {'uploaded': 0, 'deleted': 0, 'unchanged': len(files) - len(todo), 'errors': [], 'folder': base}
    done = dict((k, v) for k, v in old.items() if k in files and v == sums.get(k))

    def put(rel):
        body = files[rel].read_bytes()
        code, data = request('PUT', base + rel, body, extra={'content-type': content_type(rel), 'cache-control': cache_control(rel)})
        return rel, code, data

    def delete(rel):
        code, data = request('DELETE', base + rel)
        return rel, code, data

    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, (rel, code, data) in enumerate(pool.map(put, todo), 1):
            if code in (200, 201):
                result['uploaded'] += 1
                done[rel] = sums[rel]
            else:
                result['errors'].append(f'{rel}: {code} {_error(data)}')
            if progress:
                progress(i, len(todo), rel)
        for rel, code, data in pool.map(delete, gone):
            if code in (200, 204, 404):
                result['deleted'] += 1
            else:
                result['errors'].append(f'delete {rel}: {code} {_error(data)}')
                done[rel] = old[rel]
    save_manifest(done)
    return result
