"""Small helpers shared by the Firebase, AWS, GitHub and FTP deploy providers (features/_deploy_*.py).

    base_name(conn)                 'my-site': conn['project'], else the site's name, as a host-safe name
    target_name(conn, env)          'my-site' for production, 'my-site-qa' for the others
    cache_control(path)             long for fingerprinted files, short for pages, an hour for the rest
    content_type(path)              the MIME type the file is served with
    apex_of(domain)                 'example.co.uk' for 'www.example.co.uk'
"""
import gzip
import mimetypes
import re
import sys

FINGERPRINTED = re.compile(r'[.-][0-9a-f]{8,}\.[a-z0-9]+$|[.-][0-9A-Za-z_]{10,}\.(?:js|css|woff2?)$', re.I)
TWO_PART = {'co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'me.uk', 'com.au', 'net.au', 'org.au', 'co.nz', 'co.in', 'net.in', 'org.in',
            'co.jp', 'com.br', 'com.mx', 'co.za', 'com.sg', 'com.tr', 'co.kr', 'com.cn', 'com.hk', 'co.il', 'com.ar'}
EXTRA_TYPES = {'.webmanifest': 'application/manifest+json', '.woff2': 'font/woff2', '.woff': 'font/woff', '.avif': 'image/avif',
               '.webp': 'image/webp', '.svg': 'image/svg+xml', '.xml': 'application/xml', '.txt': 'text/plain',
               '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.ico': 'image/x-icon',
               '.map': 'application/json', '.md': 'text/markdown'}


def slug(text, maxlen=63):
    s = re.sub(r'[^a-z0-9]+', '-', str(text or '').lower()).strip('-')
    return s[:maxlen].strip('-')


def site_name():
    srv = sys.modules.get('server') or sys.modules.get('__main__')
    try:
        return srv.settings().get('siteName') or ''
    except Exception:
        return ''


def base_name(conn, maxlen=40):
    return slug(conn.get('project') or site_name() or 'site', maxlen) or 'site'


def target_name(conn, env, maxlen=63):
    """'<base>' for production, '<base>-<env id>' for every other environment."""
    eid = slug(env['id'], 20)
    base = base_name(conn, maxlen - (0 if env.get('production') else len(eid) + 1))
    return base if env.get('production') else f'{base}-{eid}'


def is_page(path):
    return path.endswith(('.html', '.htm'))


def cache_control(path):
    if is_page(path):
        return 'public, max-age=0, must-revalidate'
    name = path.rsplit('/', 1)[-1]
    if path.startswith('_cms/') and FINGERPRINTED.search(name):
        return 'public, max-age=31536000, immutable'
    return 'public, max-age=3600'


def content_type(path):
    ext = ('.' + path.rsplit('.', 1)[-1].lower()) if '.' in path.rsplit('/', 1)[-1] else ''
    t = EXTRA_TYPES.get(ext) or mimetypes.guess_type('x' + ext)[0] or 'application/octet-stream'
    if t.startswith('text/') or t in ('application/json', 'application/xml', 'application/manifest+json', 'image/svg+xml'):
        t += '; charset=utf-8'
    return t


def gz(data):
    """Gzip with a fixed timestamp: the same bytes always give the same hash."""
    return gzip.compress(data, compresslevel=9, mtime=0)


def apex_of(domain):
    parts = domain.split('.')
    n = 3 if '.'.join(parts[-2:]) in TWO_PART else 2
    return '.'.join(parts[-n:])


def clean_domain(domain):
    d = str(domain or '').strip().lower()
    d = re.sub(r'^[a-z]+://', '', d).split('/')[0].split(':')[0].rstrip('.')
    if not re.fullmatch(r'(?=.{3,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}', d):
        raise ValueError('That is not a domain name, like www.example.com.')
    return d
