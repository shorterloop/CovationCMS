"""Media: WebP uploads, responsive sizes, an image editor's saves, and converting the site's JPEG and PNG files to WebP.

Pictures are turned into WebP in the browser before they are uploaded (canvas), so the server needs nothing extra.
When a JPEG or PNG still arrives (an old browser, the API), the server converts it if `cwebp` or Pillow is there,
otherwise it keeps the file as it is. SVG, GIF, ICO, video, sound and PDF files are stored exactly as sent.

Data (records in ctx.store; picture files on disk):
    store media/meta/<path>         alt text, focal point, where the original is, how it was converted, per file of site/
    store media/conversions         what "Convert to WebP" changed, so it can be undone
    cms-data/media-originals/       the files as they were before conversion or editing (for editing again and undo)
    cms-data/media-history/         earlier versions of files replaced by the image editor
Uploads, edits, replaces, renames, conversions and deletes are written to the activity log (ctx.store.log).
"""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import tempfile
import time
import urllib.parse
import secrets

SETTINGS_DEFAULTS = {'media': {'webp': True, 'quality': 82, 'maxSize': 2560, 'widths': [480, 960, 1600]}}

IMAGE_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.svg', '.ico'}
CONVERTIBLE = {'.png', '.jpg', '.jpeg'}
ALLOWED = IMAGE_EXT | {'.mp4', '.webm', '.mov', '.mp3', '.wav', '.pdf'}
REF_EXT = {'.html', '.htm', '.css', '.js', '.json', '.webmanifest', '.xml', '.md', '.txt'}   # never .svg: SVGs stay as they are
VARIANT = re.compile(r'^(.+)-(\d{2,4})w\.webp$')
MAX_UPLOAD = 300 * 1024 * 1024
MAX_IMAGE = 60 * 1024 * 1024


# ---------------------------------------------------------------- files and formats

def sniff(head):
    """The real format of a file from its first bytes."""
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'png'
    if head.startswith(b'\xff\xd8\xff'):
        return 'jpeg'
    if head[:6] in (b'GIF87a', b'GIF89a'):
        return 'gif'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'webp'
    if head[:4] == b'RIFF' and head[8:12] == b'WAVE':
        return 'wav'
    if head[4:8] == b'ftyp':
        brand = head[8:12]
        if brand in (b'avif', b'avis'):
            return 'avif'
        if brand == b'qt  ':
            return 'mov'
        return 'mp4'
    if head[4:8] in (b'moov', b'mdat', b'wide', b'free'):
        return 'mov'
    if head.startswith(b'\x1a\x45\xdf\xa3'):
        return 'webm'
    if head.startswith(b'ID3') or head[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'):
        return 'mp3'
    if head.startswith(b'%PDF-'):
        return 'pdf'
    if head[:4] == b'\x00\x00\x01\x00':
        return 'ico'
    text = head.lstrip(b'\xef\xbb\xbf').lstrip().lower()
    if text.startswith((b'<?xml', b'<svg', b'<!--', b'<!doctype svg')) and b'<svg' in head.lower():
        return 'svg'
    return ''


FORMAT_EXT = {'png': {'.png'}, 'jpeg': {'.jpg', '.jpeg'}, 'gif': {'.gif'}, 'webp': {'.webp'}, 'avif': {'.avif'},
              'svg': {'.svg'}, 'ico': {'.ico'}, 'mp4': {'.mp4', '.mov'}, 'mov': {'.mov', '.mp4'}, 'webm': {'.webm'},
              'mp3': {'.mp3'}, 'wav': {'.wav'}, 'pdf': {'.pdf'}}


def dimensions(p):
    """(width, height) of a picture, read from its header, or (0, 0)."""
    try:
        with open(p, 'rb') as f:
            head = f.read(64 * 1024)
    except OSError:
        return 0, 0
    try:
        kind = sniff(head[:64])
        if kind == 'png':
            return struct.unpack('>II', head[16:24])
        if kind == 'gif':
            return struct.unpack('<HH', head[6:10])
        if kind == 'webp':
            chunk = head[12:16]
            if chunk == b'VP8 ':
                w, h = struct.unpack('<HH', head[26:30])
                return w & 0x3fff, h & 0x3fff
            if chunk == b'VP8L':
                b = head[21:25]
                return 1 + (((b[1] & 0x3f) << 8) | b[0]), 1 + (((b[3] & 0xf) << 10) | (b[2] << 2) | ((b[1] & 0xc0) >> 6))
            if chunk == b'VP8X':
                return 1 + int.from_bytes(head[24:27], 'little'), 1 + int.from_bytes(head[27:30], 'little')
        if kind == 'jpeg':
            i = 2
            while i < len(head) - 9:
                if head[i] != 0xff:
                    i += 1
                    continue
                marker = head[i + 1]
                if marker in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                    h, w = struct.unpack('>HH', head[i + 5:i + 9])
                    return w, h
                if marker in (0xd8, 0x01) or 0xd0 <= marker <= 0xd7:
                    i += 2
                    continue
                i += 2 + struct.unpack('>H', head[i + 2:i + 4])[0]
        if kind == 'svg':
            text = head.decode('utf-8', 'replace')
            tag = re.search(r'<svg\b[^>]*>', text, re.I | re.S)
            if tag:
                attrs = tag.group(0)
                w = re.search(r'\swidth=["\']\s*([\d.]+)(px)?\s*["\']', attrs)
                h = re.search(r'\sheight=["\']\s*([\d.]+)(px)?\s*["\']', attrs)
                if w and h:
                    return round(float(w.group(1))), round(float(h.group(1)))
                vb = re.search(r'viewBox=["\']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', attrs)
                if vb:
                    return round(float(vb.group(1))), round(float(vb.group(2)))
        if kind == 'ico':
            w, h = head[6] or 256, head[7] or 256
            return w, h
    except (struct.error, IndexError, ValueError):
        pass
    return 0, 0


def converter():
    """What the server can turn JPEG and PNG into WebP with: 'cwebp', 'pillow' or ''."""
    if shutil.which('cwebp'):
        return 'cwebp'
    try:
        if importlib.util.find_spec('PIL') is not None:
            from PIL import features as _f  # noqa: F401
            from PIL import Image  # noqa: F401
            return 'pillow'
    except Exception:
        pass
    return ''


def server_webp(src, dest, quality=82, max_size=0, width=0):
    """Convert src (JPEG/PNG/WebP) to WebP at dest on the server. width resizes to that width. Raises if it cannot."""
    tool = converter()
    w, h = dimensions(src)
    with open(src, 'rb') as f:
        png = sniff(f.read(64)) == 'png'          # temp uploads have no suffix: go by the bytes
    target, target_h = width, 0
    if not width and max_size and max(w, h) > max_size:
        target, target_h = (max_size, 0) if w >= h else (0, max_size)
    if tool == 'cwebp':
        cmd = ['cwebp', '-quiet', '-q', str(int(quality)), '-metadata', 'icc', '-m', '5']
        if png:
            cmd += ['-alpha_q', '100']
        if target or target_h:
            cmd += ['-resize', str(target), str(target_h)]
        cmd += [str(src), '-o', str(dest)]
        r = subprocess.run(cmd, capture_output=True, timeout=180)
        if r.returncode != 0 or not dest.exists():
            raise RuntimeError((r.stderr or b'cwebp failed').decode('utf-8', 'replace')[:300])
        if png:        # drawings and screenshots are often smaller lossless
            alt = dest.with_name(dest.name + '.ll')
            cmd2 = [c for c in cmd if c not in ('-alpha_q', '100')]
            cmd2[cmd2.index('-q'):cmd2.index('-q') + 2] = ['-lossless', '-z', '6']
            cmd2[-1] = str(alt)
            r2 = subprocess.run(cmd2, capture_output=True, timeout=180)
            if r2.returncode == 0 and alt.exists() and alt.stat().st_size < dest.stat().st_size:
                os.replace(alt, dest)
            elif alt.exists():
                alt.unlink()
        return
    if tool == 'pillow':
        from PIL import Image, ImageOps
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode not in ('RGB', 'RGBA'):
                im = im.convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
            if target or target_h:
                nw = target or round(im.width * target_h / im.height)
                nh = target_h or round(im.height * target / im.width)
                im = im.resize((nw, nh), Image.LANCZOS)
            im.save(dest, 'WEBP', quality=int(quality), method=5)
            if png:
                alt = dest.with_name(dest.name + '.ll')
                im.save(alt, 'WEBP', lossless=True, method=5)
                if alt.stat().st_size < dest.stat().st_size:
                    os.replace(alt, dest)
                else:
                    alt.unlink()
        return
    raise RuntimeError('This server has no WebP converter (install cwebp or Pillow), so the picture was kept as it is')


# ---------------------------------------------------------------- metadata

META = 'media/meta/'
CONVERSIONS = 'media/conversions'


def load_meta(ctx):
    """{path: record} for every file that has one."""
    return {k[len(META):]: ctx.store.get(k, {}) for k in ctx.store.keys(META)}


def get_meta(ctx, rel):
    return ctx.store.get(META + rel, {}) or {}


def update_meta(ctx, rel, **changes):
    with ctx.lock:
        entry = dict(get_meta(ctx, rel))
        for k, v in changes.items():
            if v is None:
                entry.pop(k, None)
            else:
                entry[k] = v
        if entry:
            ctx.store.put(META + rel, entry)
        else:
            ctx.store.delete(META + rel)
        return entry


def move_meta(ctx, old_rel, new_rel):
    with ctx.lock:
        entry = get_meta(ctx, old_rel)
        if entry:
            ctx.store.put(META + new_rel, entry)
            ctx.store.delete(META + old_rel)


def log(ctx, action, rel, summary, **extra):
    try:
        ctx.store.log(action, 'media:' + rel, summary, **extra)
    except Exception:
        pass


def media_settings(ctx):
    s = {**SETTINGS_DEFAULTS['media'], **(ctx.settings().get('media') or {})}
    s['quality'] = max(40, min(100, int(s.get('quality') or 82)))
    s['maxSize'] = max(320, min(8000, int(s.get('maxSize') or 2560)))
    s['widths'] = sorted({max(120, min(4000, int(w))) for w in (s.get('widths') or []) if str(w).isdigit()})[:5]
    s['webp'] = bool(s.get('webp', True))
    return s


def variants_of(ctx, p):
    """The smaller WebP sizes of a picture that sit next to it: [(width, path)]."""
    out = []
    stem = p.stem
    for f in p.parent.glob(f'{glob_escape(stem)}-*w.webp'):
        m = VARIANT.match(f.name)
        if m and m.group(1) == stem:
            out.append((int(m.group(2)), f))
    return sorted(out)


def glob_escape(s):
    return re.sub(r'([*?\[])', r'[\1]', s)


def is_variant(p, names):
    m = VARIANT.match(p.name)
    if not m:
        return False
    base = m.group(1)
    return any(n.startswith(base + '.') and n != p.name for n in names)


def original_dir(ctx):
    return ctx.DATA / 'media-originals'


def safe_name(name, keep_ext=True):
    stem, ext = os.path.splitext(pathlib.PurePosixPath(urllib.parse.unquote(name or '')).name)
    stem = re.sub(r'[^a-z0-9]+', '-', stem.lower()).strip('-') or 'file'
    return stem, ext.lower()


def free_path(folder, stem, ext, taken=None):
    dest, i = folder / f'{stem}{ext}', 1
    while dest.exists() or (taken and dest in taken):
        dest, i = folder / f'{stem}-{i}{ext}', i + 1
    return dest


# ---------------------------------------------------------------- references in the drafts

TOKEN_END = r'(?=[?#"\'\s),;<>\\]|$)'


def ref_files(ctx):
    return [p for p in ctx.walk(ctx.SITE) if p.suffix.lower() in REF_EXT]


def resolve_ref(ctx, token, file_rel):
    """The site path a reference in file_rel points at, or ''."""
    t = token.split('?')[0].split('#')[0]
    live = (ctx.settings().get('liveUrl') or '').rstrip('/')
    if live and t.startswith(live + '/'):
        t = t[len(live):]
    elif re.match(r'^[a-z][a-z0-9+.-]*:', t, re.I) or t.startswith('//'):
        return ''
    if t.startswith('/'):
        rel = t.lstrip('/')
    else:
        base = pathlib.PurePosixPath(file_rel).parent
        parts = []
        for part in (base / t).parts:
            if part == '..':
                if parts:
                    parts.pop()
            elif part not in ('.', ''):
                parts.append(part)
        rel = '/'.join(parts)
    return urllib.parse.unquote(rel)


def rewrite_refs(ctx, old_rel, new_rel, user, note='media'):
    """Point every reference to old_rel in the drafts at new_rel (same folder). Returns the files changed."""
    old_name, new_name = pathlib.PurePosixPath(old_rel).name, pathlib.PurePosixPath(new_rel).name
    assert pathlib.PurePosixPath(old_rel).parent == pathlib.PurePosixPath(new_rel).parent
    pattern = re.compile(r'[^\s"\'()<>,;=\\]*' + re.escape(old_name) + TOKEN_END)
    pattern_enc = re.compile(r'[^\s"\'()<>,;=\\]*' + re.escape(urllib.parse.quote(old_name)) + TOKEN_END) \
        if urllib.parse.quote(old_name) != old_name else None
    changed = []
    for f in ref_files(ctx):
        text = ctx.read(f)
        if old_name not in text and (not pattern_enc or urllib.parse.quote(old_name) not in text):
            continue
        frel = ctx.rel_of(f)
        js = f.suffix.lower() in ('.js', '.json', '.webmanifest')

        def swap(m, name=old_name):
            tok = m.group(0)
            target = resolve_ref(ctx, tok, frel)
            if target != old_rel and not (js and resolve_ref(ctx, '/' + tok.lstrip('./'), frel) == old_rel):
                return tok
            i = tok.rfind(name)
            return tok[:i] + (new_name if name == old_name else urllib.parse.quote(new_name)) + tok[i + len(name):]
        new = pattern.sub(swap, text)
        if pattern_enc:
            new = pattern_enc.sub(lambda m: swap(m, urllib.parse.quote(old_name)), new)
        if new != text:
            ctx.write_text(f, new, user, note)
            changed.append(frel)
    return changed


def usage_counts(ctx, items):
    """{path: [files that mention it]} for every media path, from one read of the text files."""
    texts = [(ctx.rel_of(f), ctx.read(f)) for f in ctx.walk(ctx.SITE, ctx.TEXT_EXT) if f.suffix.lower() != '.svg']
    out = {rel: [] for rel in items}
    names = {}
    for rel in items:
        names.setdefault(pathlib.PurePosixPath(rel).name, []).append(rel)
    exts = sorted({pathlib.PurePosixPath(n).suffix[1:] for n in names if '.' in n}, key=len, reverse=True)
    if exts:                    # each text read once for the file names in it, not once per file: pages × files was slow
        dot = re.compile(r'\.(?:' + '|'.join(map(re.escape, exts)) + r')(?![\w])', re.I)
        stop = set('/\\ \t\r\n"\'()<>,;=?#*`|')
        for frel, t in texts:
            found = set()
            for m in dot.finditer(t):              # from each extension back to where the name starts
                j = m.start()
                while j > 0 and t[j - 1] not in stop:
                    j -= 1
                found.add(t[j:m.end()])
            found |= {urllib.parse.unquote(x) for x in found if '%' in x}
            for n in found:
                for rel in names.get(n, ()):
                    if frel != rel:
                        out[rel].append(frel)
    for fn in _hooks('media_uses'):                 # records that show pictures: blog posts, categories, authors…
        for rel, places in fn(list(items), ctx).items():
            out.setdefault(rel, []).extend(places)
    return out


def _hooks(name):
    """Other features' media hooks: media_uses(rels, ctx) -> {rel: [places]}, on_media_rename(old, new, login, ctx) -> [places]."""
    import features
    return [getattr(m, name) for m in features.modules if hasattr(m, name)]


# ---------------------------------------------------------------- uploads

def read_upload(handler, dest_dir, limit):
    """Stream the request body into a temp file in dest_dir. Returns (path, size, first bytes)."""
    n = int(handler.headers.get('Content-Length') or 0)
    if n <= 0:
        raise ValueError('The file is empty')
    if n > limit:
        raise ValueError(f'The file is larger than {limit // (1024 * 1024)} MB')
    dest_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.upload-', dir=str(dest_dir))
    head, left = b'', n
    with os.fdopen(fd, 'wb') as f:
        while left:
            chunk = handler.rfile.read(min(left, 1 << 20))
            if not chunk:
                break
            if len(head) < 64:
                head += chunk[:64 - len(head)]
            f.write(chunk)
            left -= len(chunk)
    if left:
        os.unlink(tmp)
        raise ValueError('The upload stopped before the end')
    os.chmod(tmp, 0o644)                   # mkstemp makes 0600; hosts the site is copied to must read it
    return pathlib.Path(tmp), n, head


def check_format(head, ext):
    kind = sniff(head)
    if not kind or ext not in FORMAT_EXT.get(kind, set()):
        if kind:
            raise ValueError(f'This file is really {kind.upper()}, not {ext}. Rename it to .{kind.replace("jpeg", "jpg")} and upload it again.')
        raise ValueError(f'This is not a {ext} file the site can show')
    return kind


# What makes an SVG run code when someone opens it on the site's own domain: scripts, event handlers,
# javascript: links, embedded HTML and entities. The site logo refuses the same (features/sitewide.py).
SVG_ACTIVE = re.compile(rb'<script|<foreignobject|javascript:|\son[a-z]+\s*=|<iframe|<embed|<object|<!entity|<handler|data:text/html', re.I)


def check_svg(data):
    if SVG_ACTIVE.search(data):
        raise ValueError('This SVG holds a script or embedded page, which would run for anyone who opens it on your site. '
                         'Export it again as a plain picture, or upload a PNG or WebP.')


def describe(ctx, p, meta=None, uses=None):
    rel = ctx.rel_of(p)
    m = meta.get(rel, {}) if meta is not None else get_meta(ctx, rel)
    w, h = dimensions(p) if p.suffix.lower() in IMAGE_EXT else (0, 0)
    item = {'path': rel, 'url': '/' + rel, 'name': p.name, 'size': p.stat().st_size, 'kind': ctx.media_kind(p.suffix),
            'modified': ctx.mtime(p), 'folder': '' if '/' not in rel else str(pathlib.PurePosixPath(rel).parent),
            'format': p.suffix.lower().lstrip('.').replace('jpg', 'jpeg'), 'width': w, 'height': h,
            'alt': m.get('alt', ''), 'focal': m.get('focal'), 'converted': m.get('converted'),
            'original': bool(m.get('original') and (original_dir(ctx) / m['original']).exists()),
            'variants': [{'width': vw, 'path': ctx.rel_of(v), 'url': '/' + ctx.rel_of(v)} for vw, v in variants_of(ctx, p)]}
    if uses is not None:
        item['usedIn'] = uses.get(rel, [])
    return item


def get_media(handler, login):
    ctx = handler.ctx
    files = ctx.walk(ctx.SITE, ctx.MEDIA_EXT)
    names_by_dir = {}
    for p in files:
        names_by_dir.setdefault(p.parent, set()).add(p.name)
    shown = [p for p in files if not is_variant(p, names_by_dir[p.parent])]
    meta = load_meta(ctx)
    uses = usage_counts(ctx, [ctx.rel_of(p) for p in shown])
    out = [describe(ctx, p, meta, uses) for p in shown]
    handler.json(sorted(out, key=lambda m: m['modified'], reverse=True))


def get_media_info(handler, login):
    ctx = handler.ctx
    handler.json({'settings': media_settings(ctx), 'serverConvert': converter(), 'convertible': len(convertible(ctx))})


def post_media_settings(handler, login):
    ctx = handler.ctx
    b = handler.body_json()
    cur = media_settings(ctx)
    for k in ('webp',):
        if k in b:
            cur[k] = bool(b[k])
    if 'quality' in b:
        cur['quality'] = int(b['quality'])
    if 'maxSize' in b:
        cur['maxSize'] = int(b['maxSize'])
    if 'widths' in b:
        cur['widths'] = [int(w) for w in b['widths'] if str(w).strip().isdigit()]
    with ctx.lock:
        s = ctx.load_json(ctx.DATA / 'settings.json', {})
        s['media'] = cur
        ctx.save_json(ctx.DATA / 'settings.json', s)
    handler.json(media_settings(ctx))


def replace_upload(handler, login, rel, ext):
    """Replace Media › Replace file: a video, sound or document gets a new file under the same name. Pictures are not
    replaced this way: they have WebP sizes and descriptions made for the old picture."""
    ctx = handler.ctx
    dest = ctx.site_path(rel)
    if not dest or not dest.is_file():
        raise ValueError('That file is not there any more')
    if dest.suffix.lower() != ext:
        raise ValueError(f'Choose a {dest.suffix.lower()} file: the new file must be the same type as the one it replaces')
    if ext in IMAGE_EXT:
        raise ValueError('To change a picture, upload the new one and choose it on the page')
    before = dest.stat().st_size
    tmp, n, head = read_upload(handler, dest.parent, MAX_UPLOAD)
    try:
        check_format(head, ext)
        with ctx.lock:
            os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()
    rel = ctx.rel_of(dest)
    log(ctx, 'replaced', rel, f'Replaced {dest.name} ({before} → {n} bytes)')
    item = describe(ctx, dest)
    item.update(ok=True, replaced=True, before=before)
    handler.json(item)


def post_media_upload(handler, login):
    """A file for the library. The browser has already turned JPEG and PNG pictures into WebP;
    from=<name>&before=<bytes> say what it was. A JPEG or PNG is converted here when the server can."""
    ctx = handler.ctx
    q = handler.query()
    stem, ext = safe_name(q.get('name', ''))
    if ext not in ALLOWED:
        raise ValueError(f'{ext or "This file type"} cannot be uploaded. Allowed: {", ".join(sorted(ALLOWED))}')
    if q.get('replace'):                       # a new file at the same address: every page that uses it keeps working
        return replace_upload(handler, login, urllib.parse.unquote(q['replace']), ext)
    folder = ctx.site_path(q.get('folder') or 'media')
    if not folder:
        raise ValueError('Choose another folder')
    tmp, n, head = read_upload(handler, folder, MAX_UPLOAD)
    temps = [tmp]
    try:
        if check_format(head, ext) == 'svg':
            check_svg(tmp.read_bytes())
        s = media_settings(ctx)
        converted, keep_original, why = None, None, ''
        if q.get('from'):
            converted = {'from': pathlib.PurePosixPath(urllib.parse.unquote(q['from'])).name[:120],
                         'before': int(q.get('before') or 0) or None, 'after': n, 'by': 'browser'}
        if ext in CONVERTIBLE and s['webp'] and q.get('keep') != '1' and converter():
            out = tmp.with_name(tmp.name + '.webp')
            temps.append(out)
            try:
                server_webp(tmp, out, s['quality'], s['maxSize'])
                converted = {'from': f'{stem}{ext}', 'before': n, 'after': out.stat().st_size, 'by': converter()}
                keep_original, tmp, ext = tmp, out, '.webp'
            except Exception:                  # a damaged or unusual file: keep it exactly as it was sent
                why = 'The server could not read this picture to make a WebP, so it was kept as it is'
        with ctx.lock:
            dest = free_path(folder, stem, ext)
            os.replace(tmp, dest)
        rel = ctx.rel_of(dest)
        changes = {'converted': converted}
        if keep_original:
            orig = original_dir(ctx) / pathlib.PurePosixPath(rel).parent / f'{stem}{pathlib.Path(converted["from"]).suffix}'
            orig = free_path(orig.parent, orig.stem, orig.suffix) if orig.exists() else orig
            orig.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(keep_original), orig)
            changes['original'] = orig.relative_to(original_dir(ctx)).as_posix()
        elif ext in CONVERTIBLE and s['webp']:
            changes['notConverted'] = True
        if any(v is not None for v in changes.values()):
            update_meta(ctx, rel, **changes)
        if keep_original and s['widths']:
            make_server_variants(ctx, dest, s)
        item = describe(ctx, dest)
        item['ok'] = True
        item['kept'] = bool(ext in CONVERTIBLE and s['webp'])
        if why:
            item['note'] = why
        c = converted or {}
        log(ctx, 'uploaded', rel, f'Uploaded {dest.name}' + (f' (from {c["from"]}, {c.get("before") or "?"} → {c["after"]} bytes)' if c else ''))
        handler.json(item)
    finally:
        for f in temps:
            if f.exists() and f.name.startswith('.upload-'):
                f.unlink()


def make_server_variants(ctx, p, s):
    w, _ = dimensions(p)
    for vw in s['widths']:
        if vw < w * 0.9:
            try:
                server_webp(p, p.with_name(f'{p.stem}-{vw}w.webp'), s['quality'], width=vw)
            except Exception:
                pass


def media_file(ctx, rel, exts=None):
    p = ctx.site_path(rel, exts or ctx.MEDIA_EXT)
    if not p or not p.is_file():
        raise ValueError('No such file')
    return p


def post_media_original(handler, login):
    """Keep the file a picture was made from (before WebP or editing) for editing it again."""
    ctx = handler.ctx
    q = handler.query()
    p = media_file(ctx, q.get('path'), IMAGE_EXT)
    stem, ext = safe_name(q.get('name', ''))
    if ext not in CONVERTIBLE | {'.webp', '.gif', '.avif', '.bmp', '.tif', '.tiff', '.heic', '.heif'}:
        raise ValueError('Only pictures are kept as originals')
    d = original_dir(ctx) / pathlib.PurePosixPath(ctx.rel_of(p)).parent
    tmp, n, head = read_upload(handler, d, MAX_IMAGE)
    dest = free_path(d, p.stem, ext)
    os.replace(tmp, dest)
    update_meta(ctx, ctx.rel_of(p), original=dest.relative_to(original_dir(ctx)).as_posix())
    handler.json({'ok': True})


def get_media_original(handler, login):
    """The best file to edit: the original kept at upload, else the file itself."""
    ctx = handler.ctx
    p = media_file(ctx, handler.query().get('path'), IMAGE_EXT)
    m = get_meta(ctx, ctx.rel_of(p))
    o = original_dir(ctx) / m['original'] if m.get('original') else None
    src = o if o and o.is_file() else p
    kind = sniff(src.read_bytes()[:64])
    ctype = {'png': 'image/png', 'jpeg': 'image/jpeg', 'webp': 'image/webp', 'gif': 'image/gif', 'avif': 'image/avif'}.get(kind, 'application/octet-stream')
    handler.send(src.read_bytes(), ctype, headers=[('X-Original', '1' if src != p else '0')])


def post_media_variant(handler, login):
    """A smaller WebP size of a picture, made by the browser: <name>-<width>w.webp next to it."""
    ctx = handler.ctx
    q = handler.query()
    p = media_file(ctx, q.get('path'), IMAGE_EXT)
    try:
        w = int(q.get('w') or 0)
    except ValueError:
        w = 0
    if not 16 <= w <= 4000:
        raise ValueError('Give the width of the size')
    tmp, n, head = read_upload(handler, p.parent, MAX_IMAGE)
    try:
        check_format(head, '.webp')
        os.replace(tmp, p.with_name(f'{p.stem}-{w}w.webp'))
    finally:
        if tmp.exists():
            tmp.unlink()
    handler.json({'ok': True, 'path': ctx.rel_of(p.with_name(f'{p.stem}-{w}w.webp'))})


def drop_variants(ctx, p, keep=()):
    for w, v in variants_of(ctx, p):
        if w not in keep:
            v.unlink()


def post_media_meta(handler, login):
    ctx = handler.ctx
    b = handler.body_json()
    p = media_file(ctx, b.get('path'))
    changes = {}
    if 'alt' in b:
        changes['alt'] = str(b['alt'] or '').strip()[:300] or None
    if 'focal' in b:
        f = b['focal']
        changes['focal'] = [round(max(0, min(1, float(f[0]))), 3), round(max(0, min(1, float(f[1]))), 3)] if f else None
    entry = update_meta(ctx, ctx.rel_of(p), **changes)
    handler.json({'ok': True, **entry})


def post_media_rename(handler, login):
    ctx = handler.ctx
    b = handler.body_json()
    p = media_file(ctx, b.get('path'))
    name = str(b.get('name') or '').strip()
    if name.lower().endswith(p.suffix.lower()):
        name = name[:-len(p.suffix)]
    stem, _ = safe_name(name + p.suffix)
    if stem == p.stem:
        return handler.json({'ok': True, 'path': ctx.rel_of(p), 'changed': []})
    with ctx.lock:
        dest = free_path(p.parent, stem, p.suffix)
        old_rel, new_rel = ctx.rel_of(p), ctx.rel_of(dest)
        old_variants = variants_of(ctx, p)
        p.rename(dest)
        for w, v in old_variants:
            v.rename(dest.with_name(f'{dest.stem}-{w}w.webp'))
        move_meta(ctx, old_rel, new_rel)
        changed = rewrite_refs(ctx, old_rel, new_rel, login, 'renamed-picture')
        for w, v in old_variants:
            changed += [c for c in rewrite_refs(ctx, ctx.rel_of(v), ctx.rel_of(dest.with_name(f'{dest.stem}-{w}w.webp')), login, 'renamed-picture') if c not in changed]
        for fn in _hooks('on_media_rename'):
            pairs = [(old_rel, new_rel)] + [(ctx.rel_of(v), ctx.rel_of(dest.with_name(f'{dest.stem}-{w}w.webp'))) for w, v in old_variants]
            for a, b_ in pairs:
                changed += [c for c in fn(a, b_, login, ctx) if c not in changed]
    log(ctx, 'renamed', new_rel, f'Renamed {old_rel} to {new_rel}; {len(changed)} files point at the new name', changed=changed)
    handler.json({'ok': True, 'path': new_rel, 'url': '/' + new_rel, 'changed': changed})


def post_media_replace(handler, login):
    """Put an edited picture in place of path. A different format gets the new extension, and every reference in the
    drafts follows. The version before goes to cms-data/media-history. Sizes are made again by the browser."""
    ctx = handler.ctx
    q = handler.query()
    p = media_file(ctx, q.get('path'), IMAGE_EXT)
    if p.suffix.lower() == '.svg':
        raise ValueError('SVG files are not edited here')
    tmp, n, head = read_upload(handler, p.parent, MAX_IMAGE)
    try:
        kind = sniff(head)
        if kind not in ('webp', 'png', 'jpeg'):
            raise ValueError('Send a WebP, PNG or JPEG picture')
        new_ext = {'webp': '.webp', 'png': '.png', 'jpeg': '.jpg'}[kind]
        old_rel = ctx.rel_of(p)
        hist = ctx.DATA / 'media-history' / old_rel.replace('/', '__')
        with ctx.lock:
            hist.mkdir(parents=True, exist_ok=True)
            before = hist / f'{time.strftime("%Y%m%d-%H%M%S")}{p.suffix}'
            shutil.copy2(p, before)
            meta = get_meta(ctx, old_rel)
            if not meta.get('original'):          # the first edit keeps the file as it was, for editing again
                o = original_dir(ctx) / pathlib.PurePosixPath(old_rel).parent / p.name
                o = free_path(o.parent, o.stem, o.suffix) if o.exists() else o
                o.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, o)
                update_meta(ctx, old_rel, original=o.relative_to(original_dir(ctx)).as_posix())
            drop_variants(ctx, p)
            if p.suffix.lower() in ({new_ext} | ({'.jpeg'} if new_ext == '.jpg' else set())):
                dest = p
                os.replace(tmp, dest)
                changed = []
            else:
                dest = free_path(p.parent, p.stem, new_ext)
                os.replace(tmp, dest)
                new_rel = ctx.rel_of(dest)
                move_meta(ctx, old_rel, new_rel)
                changed = rewrite_refs(ctx, old_rel, new_rel, login, 'edited-picture')
                p.unlink()
            update_meta(ctx, ctx.rel_of(dest), edited=ctx.stamp())
        log(ctx, 'replaced', ctx.rel_of(dest), f'Edited {old_rel}' + (f', now {ctx.rel_of(dest)}; {len(changed)} files follow' if ctx.rel_of(dest) != old_rel else ''),
            revertible=True, previous=before.relative_to(ctx.DATA).as_posix(), previousPath=old_rel,
            original=(get_meta(ctx, ctx.rel_of(dest)).get('original') or ''), changed=changed)
    finally:
        if tmp.exists():
            tmp.unlink()
    handler.json({'ok': True, 'path': ctx.rel_of(dest), 'url': '/' + ctx.rel_of(dest), 'oldPath': old_rel, 'changed': changed,
                  **describe(ctx, dest)})


def post_media_delete(handler, login):
    ctx = handler.ctx
    p = media_file(ctx, handler.body_json().get('path'))
    with ctx.lock:
        for _, v in variants_of(ctx, p):
            ctx.to_trash(v, 'media')
        rel = ctx.rel_of(p)
        ctx.to_trash(p, 'media')
        ctx.store.delete(META + rel)
    log(ctx, 'deleted', rel, f'Deleted {rel} (in cms-data/trash/media)')
    handler.json({'ok': True})


# ---------------------------------------------------------------- converting the site's pictures to WebP

def convertible(ctx):
    return [p for p in ctx.walk(ctx.SITE) if p.suffix.lower() in CONVERTIBLE]


def get_media_convertible(handler, login):
    ctx = handler.ctx
    files = convertible(ctx)
    uses = usage_counts(ctx, [ctx.rel_of(p) for p in files])
    out = []
    for p in files:
        w, h = dimensions(p)
        out.append({'path': ctx.rel_of(p), 'url': '/' + ctx.rel_of(p), 'size': p.stat().st_size, 'width': w, 'height': h,
                    'usedIn': uses.get(ctx.rel_of(p), [])})
    handler.json({'files': out, 'serverConvert': converter(), 'settings': media_settings(ctx)})


def convert_one(ctx, p, webp_tmp, login, by):
    """Put webp_tmp (already WebP) in place of the JPEG/PNG p: keep p as the original, follow references."""
    old_rel = ctx.rel_of(p)
    before = p.stat().st_size
    with ctx.lock:
        dest = free_path(p.parent, p.stem, '.webp')
        os.replace(webp_tmp, dest)
        new_rel = ctx.rel_of(dest)
        orig = original_dir(ctx) / old_rel
        orig = free_path(orig.parent, orig.stem, orig.suffix) if orig.exists() else orig
        orig.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), orig)
        move_meta(ctx, old_rel, new_rel)
        update_meta(ctx, new_rel, original=orig.relative_to(original_dir(ctx)).as_posix(),
                    converted={'from': p.name, 'before': before, 'after': dest.stat().st_size, 'by': by})
        changed = rewrite_refs(ctx, old_rel, new_rel, login, 'pictures-to-webp')
        entry = {'id': secrets.token_hex(5), 'time': ctx.stamp(), 'user': login, 'from': old_rel, 'to': new_rel,
                 'original': orig.relative_to(original_dir(ctx)).as_posix(), 'before': before,
                 'after': dest.stat().st_size, 'files': changed, 'by': by}
        history = ctx.store.get(CONVERSIONS, [])
        history.insert(0, entry)
        ctx.store.put(CONVERSIONS, history[:2000])
    log(ctx, 'converted', new_rel, f'{old_rel} → {new_rel}: {before} → {entry["after"]} bytes; {len(changed)} files follow',
        revertible=True, conversion=entry['id'], original=entry['original'])
    return entry


def post_media_convert(handler, login):
    """Convert one JPEG/PNG of the site to WebP. The body is the WebP the browser made; an empty body asks the server."""
    ctx = handler.ctx
    q = handler.query()
    p = media_file(ctx, q.get('path'))
    if p.suffix.lower() not in CONVERTIBLE:
        raise ValueError('Only JPEG and PNG files are converted')
    n = int(handler.headers.get('Content-Length') or 0)
    if n:
        tmp, n, head = read_upload(handler, p.parent, MAX_IMAGE)
        try:
            check_format(head, '.webp')
        except ValueError:
            tmp.unlink()
            raise
        by = 'browser'
    else:
        if not converter():
            raise ValueError('This server cannot convert pictures. Convert them in the browser.')
        fd, name = tempfile.mkstemp(prefix='.upload-', suffix='.webp', dir=str(p.parent))
        os.close(fd)
        tmp = pathlib.Path(name)
        os.chmod(tmp, 0o644)
        s = media_settings(ctx)
        server_webp(p, tmp, s['quality'], s['maxSize'])
        by = converter()
        if tmp.stat().st_size >= p.stat().st_size and max(dimensions(p)) <= s['maxSize']:
            webp = tmp.stat().st_size
            tmp.unlink()
            return handler.json({'kept': True, 'path': ctx.rel_of(p), 'webp': webp, 'size': p.stat().st_size})
    try:
        entry = convert_one(ctx, p, tmp, login, by)
    finally:
        if tmp.exists():
            tmp.unlink()
    if by != 'browser':
        s = media_settings(ctx)
        if s['widths']:
            make_server_variants(ctx, ctx.SITE / entry['to'], s)
    handler.json(entry)


def post_media_convert_all(handler, login):
    """Convert every JPEG/PNG of the site on the server, as a background job with progress."""
    ctx = handler.ctx
    if not converter():
        raise ValueError('This server cannot convert pictures. Convert them in the browser.')
    s = media_settings(ctx)
    files = convertible(ctx)

    def work(job):
        done, saved, errors, kept = [], 0, [], []
        job.step('Converting pictures to WebP', 0, len(files))
        for i, p in enumerate(files):
            job.step(f'Converting {ctx.rel_of(p)}', i, len(files))
            try:
                fd, name = tempfile.mkstemp(prefix='.upload-', suffix='.webp', dir=str(p.parent))
                os.close(fd)
                tmp = pathlib.Path(name)
                os.chmod(tmp, 0o644)
                try:
                    server_webp(p, tmp, s['quality'], s['maxSize'])
                    if tmp.stat().st_size >= p.stat().st_size and max(dimensions(p)) <= s['maxSize']:
                        kept.append(ctx.rel_of(p))
                        job.log(f'{ctx.rel_of(p)}: kept, WebP would be heavier')
                        continue
                    e = convert_one(ctx, p, tmp, login, converter())
                finally:
                    if tmp.exists():
                        tmp.unlink()
                done.append(e)
                saved += e['before'] - e['after']
                job.log(f'{e["from"]} → {e["to"]}: {e["before"]} → {e["after"]} bytes, {len(e["files"])} files changed')
            except Exception as err:
                errors.append(f'{ctx.rel_of(p)}: {err}')
                job.log(f'{ctx.rel_of(p)}: {err}')
        job.step(f'Converted {len(done)} of {len(files)} pictures, saved {saved // 1024} KB', len(files), len(files))
        return {'converted': len(done), 'saved': saved, 'errors': errors, 'kept': len(kept), 'ids': [e['id'] for e in done]}
    job = ctx.jobs.start('Converting pictures to WebP', work, login)
    handler.json({'job': job.id, 'total': len(files)})


def get_media_conversions(handler, login):
    handler.json(handler.ctx.store.get(CONVERSIONS, [])[:300])


def post_media_convert_undo(handler, login):
    """Put the JPEG/PNG back where a conversion made a WebP, and point the references back at it."""
    ctx = handler.ctx
    ids = handler.body_json().get('ids') or []
    out = []
    with ctx.lock:
        history = ctx.store.get(CONVERSIONS, [])
        for e in [x for x in history if x['id'] in ids and not x.get('undone')]:
            orig = original_dir(ctx) / e['original']
            webp = ctx.SITE / e['to']
            if not orig.is_file():
                out.append({'id': e['id'], 'error': 'The original is gone'})
                continue
            back = ctx.SITE / e['from']
            if back.exists():
                back = free_path(back.parent, back.stem, back.suffix)
            back.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(orig, back)
            back_rel = ctx.rel_of(back)
            changed = rewrite_refs(ctx, e['to'], back_rel, login, 'undo-webp') if webp.exists() else []
            if webp.exists():
                for _, v in variants_of(ctx, webp):
                    ctx.to_trash(v, 'media')
                ctx.to_trash(webp, 'media')
            move_meta(ctx, e['to'], back_rel)
            update_meta(ctx, back_rel, converted=None)
            e['undone'] = ctx.stamp()
            out.append({'id': e['id'], 'path': back_rel, 'files': changed})
            log(ctx, 'unconverted', back_rel, f'{e["to"]} → {back_rel} again; {len(changed)} files follow')
        ctx.store.put(CONVERSIONS, history)
    handler.json({'undone': out})


CTX = None


def on_start(ctx):
    global CTX
    CTX = ctx


def _with_ctx(fn):
    def run(handler, login):
        handler.ctx = CTX
        return fn(handler, login)
    run.__name__ = fn.__name__
    return run


ROUTES = {
    ('GET', 'media'): ('site.view', _with_ctx(get_media)),
    ('GET', 'media/info'): ('site.view', _with_ctx(get_media_info)),
    ('POST', 'media/settings'): ('media.manage', _with_ctx(post_media_settings)),
    ('POST', 'media/upload'): ('media.manage', _with_ctx(post_media_upload)),
    ('POST', 'media/original'): ('media.manage', _with_ctx(post_media_original)),
    ('GET', 'media/original'): ('site.view', _with_ctx(get_media_original)),
    ('POST', 'media/variant'): ('media.manage', _with_ctx(post_media_variant)),
    ('POST', 'media/meta'): ('media.manage', _with_ctx(post_media_meta)),
    ('POST', 'media/rename'): ('media.manage', _with_ctx(post_media_rename)),
    ('POST', 'media/replace'): ('media.manage', _with_ctx(post_media_replace)),
    ('POST', 'media/delete'): ('media.manage', _with_ctx(post_media_delete)),
    ('GET', 'media/convertible'): ('site.view', _with_ctx(get_media_convertible)),
    ('POST', 'media/convert'): ('media.manage', _with_ctx(post_media_convert)),
    ('POST', 'media/convert-all'): ('media.manage', _with_ctx(post_media_convert_all)),
    ('GET', 'media/conversions'): ('site.view', _with_ctx(get_media_conversions)),
    ('POST', 'media/convert/undo'): ('media.manage', _with_ctx(post_media_convert_undo)),
}
