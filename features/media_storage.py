"""Media storage: the site's pictures, videos, sound and documents in a bucket (R2, S3, S3-compatible, Bunny),
served from its CDN address.

Before the first upload (a file or a theme), the admin asks where files go: a bucket, or this server
(settings 'mediaStorage': '' until asked, 'local' or 'bucket'). With a bucket:

- Files are uploaded in the background as they arrive in site/: uploads, a theme's pictures, WebP conversions and
  image edits. Each object's name carries a hash of the file (media/photo.3f2a91c4e0.webp), so it never changes
  and is cached for a year. Nothing is ever deleted from the bucket: older publishes keep working.
- Every build (each publish, promote and environment) uploads what is still missing, then points the pages and
  stylesheets at the CDN address: src, srcset, poster, links to documents, og:image and CSS url(). The drafts and
  /preview/ keep /media/... so the editor and the image tools work on this server's copy.
- Only media goes: pictures, video, sound and PDF. Stylesheets, scripts and fonts stay with the site.
A file that could not be uploaded keeps its address on the site, which still holds it.
- Before a page is pointed at the bucket, each address is asked for (HEAD): the record of what was uploaded is only this
  CMS's memory, and a bucket can be emptied, replaced or served from a domain bound to another bucket. A file the address
  does not serve is uploaded again and asked for once more; one still not served keeps its address on the site.

The keys are saved like other keys in Settings (encrypted): MEDIA_PROVIDER, MEDIA_ENDPOINT, ... (see bucket.py).
Records: store 'media-storage/uploaded' {'target': where, 'keys': {object key: size}}.
"""
import concurrent.futures
import hashlib
import posixpath
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import bucket

MEDIA = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.svg', '.bmp',
         '.mp4', '.webm', '.mov', '.m4v', '.mp3', '.wav', '.ogg', '.m4a', '.pdf'}
TEXT = {'.html', '.htm', '.css'}
RECORD = 'media-storage/uploaded'
MODES = ('', 'local', 'bucket')
SETTINGS_DEFAULTS = {'mediaStorage': ''}
WORKERS = 8
SETTLE = 5                      # seconds a file must be unchanged before the background upload takes it
INTERVAL = 30                   # seconds between background looks at site/

CHECK_AGAIN = 6 * 3600         # seconds an address that answered is trusted before it is asked again

CTX = None
_record_lock = threading.Lock()
_sync_lock = threading.Lock()
_digests = {}                   # (rel, size, mtime_ns) -> sha1 of the file
state = {'last': 0, 'uploaded': 0, 'errors': [], 'running': False}


def mode(c=None):
    m = (c or CTX).settings().get('mediaStorage') or ''
    return m if m in MODES else ''


def active(c=None):
    return mode(c) == 'bucket' and bucket.configured()


# ---------------------------------------------------------------- what is in the bucket

def load_record(s):
    r = CTX.store.get(RECORD, None) or {}
    if r.get('target') != bucket.target_id(s):
        r = {'target': bucket.target_id(s), 'keys': {}}
    r.setdefault('keys', {})
    return r


def digest(path, rel):
    st = path.stat()
    k = (rel, st.st_size, st.st_mtime_ns)
    d = _digests.get(k)
    if d is None:
        h = hashlib.sha1()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
        d = _digests[k] = h.hexdigest()
        if len(_digests) > 50000:
            _digests.clear()
    return d


def media_files(root, settle=0):
    now = time.time()
    out = []
    for p in root.rglob('*'):
        if p.suffix.lower() not in MEDIA or not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part.startswith('.') for part in rel.split('/')):
            continue
        if settle and now - p.stat().st_mtime < settle:
            continue                                 # still being written
        out.append((rel, p))
    return out


def ensure_uploaded(files, s, progress=None):
    """Upload what the bucket does not hold yet. files: [(rel, path)]. Returns ({rel: object key}, [errors])."""
    with _record_lock:
        held = set(load_record(s)['keys'])
    mapping, todo, errors = {}, [], []
    for rel, p in files:
        try:
            key = bucket.object_key(rel, digest(p, rel), s)
        except OSError as e:
            errors.append(f'{rel}: {e}')
            continue
        if key in held:
            mapping[rel] = key
        else:
            todo.append((rel, p, key))
    done = {}

    def one(item):
        rel, p, key = item
        return rel, key, p.stat().st_size, bucket.put_file(p, key, s)

    if todo:
        with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
            for i, (rel, key, size, err) in enumerate(pool.map(one, todo)):
                if progress:
                    progress(i + 1, len(todo), rel)
                if err:
                    errors.append(f'{rel}: {err}')
                else:
                    mapping[rel] = key
                    done[key] = size
        if done:
            with _record_lock:
                r = load_record(s)
                r['keys'].update(done)
                CTX.store.put(RECORD, r)
    return mapping, errors


_served = {}                    # public address -> when it last answered with the file


def served(url):
    """The public address answers with the file. The check asks with a query of its own, so a 404 the CDN keeps from
    before the upload is not what answers."""
    t = _served.get(url)
    if t and time.time() - t < CHECK_AGAIN:
        return True
    probe = url + ('&' if '?' in url else '?') + 'cms-check=' + str(int(time.time()))
    ok = False
    for method, extra in (('HEAD', {}), ('GET', {'Range': 'bytes=0-0'})):   # GET for an address that does not take HEAD
        try:
            req = urllib.request.Request(probe, method=method, headers={'User-Agent': 'CovationLabsCMS/1 (storage check)', **extra})
            with urllib.request.urlopen(req, timeout=20) as r:
                ok = 200 <= r.status < 300
            break
        except urllib.error.HTTPError as e:
            if e.code not in (405, 501):
                break
        except (urllib.error.URLError, OSError, ValueError):
            break
    if ok:
        _served[url] = time.time()
    return ok


def verify(mapping, files, s):
    """Keep in mapping only the files the public address really serves. Returns (mapping, errors)."""
    state['fixed'] = 0
    if not mapping:
        return mapping, []
    rels = list(mapping)
    with concurrent.futures.ThreadPoolExecutor(WORKERS * 2) as pool:
        answers = list(pool.map(lambda rel: served(bucket.public_url(mapping[rel], s)), rels))
    missing = [rel for rel, ok in zip(rels, answers) if not ok]
    if not missing:
        return mapping, []
    with _record_lock:                                # the record was wrong about these: forget them, upload again
        r = load_record(s)
        for rel in missing:
            r['keys'].pop(mapping[rel], None)
        CTX.store.put(RECORD, r)
    paths = dict(files)
    again, errors = ensure_uploaded([(rel, paths[rel]) for rel in missing if rel in paths], s)
    with concurrent.futures.ThreadPoolExecutor(WORKERS * 2) as pool:
        now = list(pool.map(lambda rel: bool(again.get(rel)) and served(bucket.public_url(again[rel], s)), missing))
    still = [rel for rel, ok in zip(missing, now) if not ok]
    for rel in still:
        mapping.pop(rel, None)
    state['fixed'] = len(missing) - len(still)
    if still:
        errors.append(f'{len(still)} file{"s are" if len(still) != 1 else " is"} not served at {s["public_url"]}, even after '
                      f'uploading again (such as {still[0]}). Check that this address is the public domain of the bucket '
                      f'{s["bucket"]}. Those files stay on the site, where they still work.')
    return mapping, errors


def sync_site(progress=None, check=False):
    """Upload the drafts' media that the bucket does not hold yet. check: also ask the public address for every file the
    record says is there, and upload again what it does not serve (Upload now). Returns {'uploaded', 'held', 'errors'}."""
    s = bucket.settings()
    if not bucket.configured(s):
        return {'uploaded': 0, 'held': 0, 'errors': ['The storage is not set up']}
    if not _sync_lock.acquire(blocking=False):
        return None                                   # already running
    try:
        state['running'] = True
        files = media_files(CTX.SITE, settle=SETTLE)
        with _record_lock:
            before = len(load_record(s)['keys'])
        mapping, errors = ensure_uploaded(files, s, progress)
        if check:
            if progress:
                progress(0, 0, 'checking that every file answers at ' + s['public_url'])
            mapping, more = verify(mapping, files, s)
            errors += more
        with _record_lock:
            after = len(load_record(s)['keys'])
        state.update(last=time.time(), uploaded=after - before, errors=errors[:20])
        return {'uploaded': after - before, 'held': len(mapping), 'files': len(files), 'errors': errors[:20]}
    finally:
        state['running'] = False
        _sync_lock.release()


def _loop():
    while True:
        time.sleep(INTERVAL)
        try:
            if active():
                sync_site()
        except Exception as e:                        # never stop the loop
            state['errors'] = [f'{e.__class__.__name__}: {e}']


def on_start(c):
    global CTX
    CTX = c
    threading.Thread(target=_loop, name='media-storage', daemon=True).start()


# ---------------------------------------------------------------- pointing pages at the bucket

TAG = re.compile(r'<([a-zA-Z][\w:-]*)(\s[^<>]*?)?(/?)>', re.S)
ATTR = re.compile(r'''(\s(src|srcset|href|poster|content|data-src|data-srcset|data-poster|data-bg|data-background|imagesrcset)\s*=\s*)("[^"]*"|'[^']*'|[^\s"'=<>`]+)''', re.I)
STYLE_BLOCK = re.compile(r'(<style\b[^>]*>)(.*?)(</style>)', re.S | re.I)
SCRIPT_BLOCK = re.compile(r'<script\b[^>]*>.*?</script>', re.S | re.I)
CSS_URL = re.compile(r'''url\(\s*(['"]?)([^'")\s]+)\1\s*\)''', re.I)
SCHEME = re.compile(r'^[a-z][a-z0-9+.-]*:', re.I)


def own_hosts(c, env):
    s = c.settings()
    hosts = set()
    for u in (s.get('liveUrl'), s.get('siteUrl'), s.get('customDomain')):
        u = str(u or '').strip()
        if u:
            hosts.add((urllib.parse.urlparse(u if '//' in u else 'https://' + u).hostname or '').lower())
    for e in s.get('environments') or []:
        if e.get('domain'):
            hosts.add(str(e['domain']).lower())
    hosts.discard('')
    return hosts


class Rewriter:
    def __init__(self, mapping, s, hosts):
        self.mapping, self.s, self.hosts, self.count = mapping, s, hosts, 0

    def url(self, value, base):
        """value as written in a file under folder base, or None when it stays."""
        raw = value.strip()
        if not raw or raw.startswith('#'):
            return None
        u = raw
        if u.startswith('//') or SCHEME.match(u):
            p = urllib.parse.urlparse(u if not u.startswith('//') else 'https:' + u)
            if p.scheme not in ('http', 'https') or (p.hostname or '').lower() not in self.hosts:
                return None
            u = p.path or '/'
            if p.fragment:
                u += '#' + p.fragment
        path, _, frag = u.partition('#')
        path = path.split('?', 1)[0]
        path = urllib.parse.unquote(path)
        rel = posixpath.normpath(path.lstrip('/') if path.startswith('/') else posixpath.join(base, path))
        if rel.startswith('..') or rel == '.':
            return None
        if posixpath.splitext(rel)[1].lower() not in MEDIA:
            return None
        if frag and rel.lower().endswith('.svg'):
            return None                               # a sprite or filter: <use> and url(#) need the same origin
        key = self.mapping.get(rel)
        if not key:
            return None
        self.count += 1
        return bucket.public_url(key, self.s) + ('#' + frag if frag else '')

    def srcset(self, value, base):
        out = []
        for part in value.split(','):
            bits = part.strip().split(None, 1)
            if not bits:
                continue
            new = self.url(bits[0], base)
            out.append(' '.join([new or bits[0]] + bits[1:]))
        return ', '.join(out)

    def css(self, text, base):
        return CSS_URL.sub(lambda m: f'url({m.group(1)}{self.url(m.group(2), base) or m.group(2)}{m.group(1)})', text)

    def html(self, text, base):
        scripts = []

        def hide(m):                                   # inline scripts are left exactly as they are
            scripts.append(m.group(0))
            return f'\x00script{len(scripts) - 1}\x00'
        text = SCRIPT_BLOCK.sub(hide, text)
        text = STYLE_BLOCK.sub(lambda m: m.group(1) + self.css(m.group(2), base) + m.group(3), text)

        def tag(m):
            name, attrs = m.group(1).lower(), m.group(2) or ''
            if name in ('use', 'script') or not attrs:
                return m.group(0)
            if name == 'link' and re.search(r'''\brel\s*=\s*["']?[^"'>]*\b(stylesheet|modulepreload|manifest)\b''', attrs, re.I):
                return m.group(0)

            def attr(a):
                q = a.group(3)
                quote = q[0] if q[:1] in ('"', "'") else ''
                v = q[1:-1] if quote else q
                n = a.group(2).lower()
                new = self.srcset(v, base) if n.endswith('srcset') else self.url(v, base)
                if new is None or new == v:
                    return a.group(0)
                return f'{a.group(1)}{quote or chr(34)}{new}{quote or chr(34)}'
            attrs = ATTR.sub(attr, attrs)
            attrs = re.sub(r'''(\sstyle\s*=\s*)("[^"]*"|'[^']*')''', lambda s_: s_.group(1) + s_.group(2)[0] + self.css(s_.group(2)[1:-1], base) + s_.group(2)[0], attrs, flags=re.I)
            return f'<{m.group(1)}{attrs}{m.group(3)}>'
        text = TAG.sub(tag, text)
        return re.sub(r'\x00script(\d+)\x00', lambda m: scripts[int(m.group(1))], text)


last_build = {}


def build(folder, env, c):
    """Upload what this build needs and point its pages and stylesheets at the bucket."""
    global CTX
    CTX = CTX or c
    if env == 'preview' or not active(c):
        return
    s = bucket.settings()
    try:
        files = media_files(folder)
        step = getattr(c, 'pub_step', None)
        mapping, errors = ensure_uploaded(files, s, (lambda i, n, rel: step('Uploading media to the bucket', i, n)) if step else None)
        if step:
            step('Checking the media addresses')
        mapping, more = verify(mapping, files, s)     # only addresses that answer: never a page pointed at a 404
        errors += more
    except Exception as e:                            # a storage problem never stops a publish
        last_build[env] = {'time': time.time(), 'error': f'{e.__class__.__name__}: {e}'}
        return
    rw = Rewriter(mapping, s, own_hosts(c, env))
    changed = 0
    for p in folder.rglob('*'):
        ext = p.suffix.lower()
        if ext not in TEXT or not p.is_file():
            continue
        rel = p.relative_to(folder).as_posix()
        base = posixpath.dirname(rel)
        text = p.read_text(encoding='utf-8', errors='replace')
        new = rw.css(text, base) if ext == '.css' else rw.html(text, base)
        if new != text:
            p.write_text(new, encoding='utf-8')
            changed += 1
    last_build[env] = {'time': time.time(), 'files': len(mapping), 'references': rw.count, 'changed': changed,
                       'errors': errors[:20]}


def after_publish(env, entry, c):
    info = last_build.pop(env, None)
    if info and hasattr(c, 'save_entry'):
        entry['mediaStorage'] = {k: v for k, v in info.items() if k != 'time'}
        c.save_entry(entry)


# ---------------------------------------------------------------- admin API

FIELDS = {'provider': 'MEDIA_PROVIDER', 'endpoint': 'MEDIA_ENDPOINT', 'region': 'MEDIA_REGION', 'bucket': 'MEDIA_BUCKET',
          'accessKeyId': 'MEDIA_ACCESS_KEY_ID', 'secret': 'MEDIA_SECRET', 'publicUrl': 'MEDIA_PUBLIC_URL', 'folder': 'MEDIA_FOLDER'}
SECRET = ('MEDIA_ACCESS_KEY_ID', 'MEDIA_SECRET')


def _values(b):
    """The settings typed in the form; a secret left empty keeps the saved one."""
    out = {}
    for field, name in FIELDS.items():
        v = str(b.get(field) or '').strip()
        if name in SECRET and not v:
            v = bucket.get(name)
        out[name] = v[:500]
    return out


def _save_mode(c, m):
    with c.lock:
        s = c.load_json(c.DATA / 'settings.json', {})
        s['mediaStorage'] = m
        c.save_json(c.DATA / 'settings.json', s)


def get_storage(handler, login):
    c = CTX
    admin = c.can(login, 'settings.manage')
    out = {'mode': mode(c), 'configured': bucket.configured(), 'canManage': admin}
    if admin:
        st = bucket.status()
        saved = c.store.secret_status()
        with _record_lock:
            held = len(load_record(bucket.settings())['keys']) if st['configured'] else 0
        out.update(status=st, providers=bucket.PROVIDERS, bunnyRegions=bucket.BUNNY_REGIONS, held=held,
                   secrets={n: bool(bucket.get(n)) for n in SECRET}, fromEnvironment=[n for n in bucket.NAMES if bucket.get(n) and n not in saved],
                   sync={k: v for k, v in state.items()})
    else:
        out['status'] = {'configured': bucket.configured(), 'providerName': bucket.status()['providerName']}
    handler.json(out)


def post_test(handler, login):
    handler.json(bucket.check(bucket.settings(_values(handler.body_json()))))


def start_sync(c, login):
    def work(job):
        job.step('Uploading the site\'s media to the storage')
        _served.clear()                               # asked for: check every address again
        r = sync_site(lambda i, n, rel: job.step(f'Uploading {rel}', i, n), check=True)
        if r is None:
            job.step('An upload is already running')
            return {}
        if r['errors']:
            raise RuntimeError(f'{len(r["errors"])} problem{"s" if len(r["errors"]) != 1 else ""}: ' + '; '.join(r['errors'][:3]))
        fixed = state.get('fixed') or 0
        job.step(f'{r["uploaded"]} uploaded, {r["held"]} in the storage' +
                 (f', {fixed} that were missing from it uploaded again' if fixed else ''))
        return r
    return c.jobs.start('Uploading media to the storage', work, login).id


def post_save(handler, login):
    """Test the settings; when files can be written and read back, save them and start using the bucket."""
    c = CTX
    b = handler.body_json()
    values = _values(b)
    s = bucket.settings(values)
    res = bucket.check(s)
    if not res['ok'] and not (b.get('saveAnyway') and res.get('public') is False):
        return handler.json({**res, 'saved': False})
    for name, v in values.items():
        if v != (c.store.secret(name) or ''):
            c.store.set_secret(name, v or None)
    _save_mode(c, 'bucket')
    c.store.log('changed', 'settings', f'Media now goes to {bucket.PROVIDERS[s["provider"]]}: {s["bucket"]}, served from {s["public_url"]}')
    handler.json({**res, 'saved': True, 'job': start_sync(c, login)})


def post_mode(handler, login):
    c = CTX
    m = str(handler.body_json().get('mode') or '')
    if m not in ('local', 'bucket'):
        return handler.fail('Choose the storage or this server')
    if m == 'bucket' and not bucket.configured():
        return handler.fail('Set up the storage first')
    _save_mode(c, m)
    c.store.log('changed', 'settings', 'Media now stays on this server' if m == 'local' else 'Media goes to the storage again')
    handler.json({'ok': True, 'mode': m, 'job': start_sync(c, login) if m == 'bucket' else None})


def post_sync(handler, login):
    if not active():
        return handler.fail('The storage is not in use')
    handler.json({'ok': True, 'job': start_sync(CTX, login)})


ROUTES = {
    ('GET', 'media-storage'): ('site.view', get_storage),
    ('POST', 'media-storage/test'): ('settings.manage', post_test),
    ('POST', 'media-storage/save'): ('settings.manage', post_save),
    ('POST', 'media-storage/mode'): ('settings.manage', post_mode),
    ('POST', 'media-storage/sync'): ('settings.manage', post_sync),
}
