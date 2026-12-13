"""Site-wide settings that every published page wears: the favicon, the colour mode, the title's prefix and suffix,
and where the static site is hosted (Settings › Branding and Settings › Domain).

- Favicon: one square PNG, ICO or SVG, kept in the database (record 'branding/favicon') like the site logo. The upload
  is turned into every size browsers and phones ask for (16, 32 and 48 in favicon.ico; 32, 180, 192 and 512 PNGs), in
  pure Python, once, when it is uploaded. Publishing writes them under /_cms/ (and /favicon.ico and
  /apple-touch-icon.png when the theme has none), a web manifest, and puts the links in every page's <head> in place
  of the theme's own icon links.
- Colour mode: theme (as the theme does it), light, dark, auto (the visitor's device) or switch (a toggle button that
  remembers the visitor's choice). The theme's own dark colours are used when it has them; otherwise a dark palette is
  worked out from its CSS custom properties. A small script at the top of <head> sets the mode before anything paints.
- Title: a prefix and/or a suffix ("About | Acme Studio") on every page's <title> and og:title, never twice.

Settings are ordinary keys in the settings (SETTINGS_DEFAULTS below). A setting change is noticed by Publishing through
_cms/site-settings.txt, a small file whose content follows the site-wide settings.
"""
import base64
import colorsys
import hashlib
import html
import json
import re
import socket
import struct
import zlib

from features import _themekit as tk

CTX = None
RECORD = 'branding/favicon'
FAVICON_MAX = 512 * 1024
MAX_SIDE = 1024
MODES = ('theme', 'light', 'dark', 'auto', 'switch')
SEPARATORS = ('|', '–', '—', '·', '-', '/', '•')
PROVIDERS_IDS = ('cms', 'cloudflare', 'firebase', 'vercel', 'netlify', 'aws', 'github', 'other')
SETTINGS_DEFAULTS = {'hostingProvider': 'cms', 'favicon': '', 'colourMode': 'theme', 'titlePrefix': '', 'titleSuffix': '',
                     'titleSeparator': '|', 'titleSkipHome': False}
FINGERPRINT = '_cms/site-settings.txt'


def on_start(ctx):
    global CTX
    CTX = ctx


def conf():
    s = CTX.settings()
    out = {k: s.get(k, v) for k, v in SETTINGS_DEFAULTS.items()}
    if out['colourMode'] not in MODES:
        out['colourMode'] = 'theme'
    if out['hostingProvider'] not in PROVIDERS_IDS:
        out['hostingProvider'] = 'cms'
    if out['titleSeparator'] not in SEPARATORS:
        out['titleSeparator'] = '|'
    return out


# ================================================================ pictures, in pure Python

class Unsupported(ValueError):
    pass


PNG_SIG = b'\x89PNG\r\n\x1a\n'


def png_size(data):
    if data[:8] != PNG_SIG or data[12:16] != b'IHDR':
        return None
    return struct.unpack('>II', data[16:24])


def png_decode(data):
    """(width, height, RGBA bytes) of a PNG. Raises Unsupported for interlaced pictures."""
    if data[:8] != PNG_SIG:
        raise Unsupported('Not a PNG')
    i, idat, plte, trns = 8, [], None, None
    w = h = depth = ctype = interlace = None
    while i + 8 <= len(data):
        n, kind = struct.unpack('>I4s', data[i:i + 8])
        chunk = data[i + 8:i + 8 + n]
        i += 12 + n
        if kind == b'IHDR':
            w, h, depth, ctype, _, _, interlace = struct.unpack('>IIBBBBB', chunk)
        elif kind == b'PLTE':
            plte = chunk
        elif kind == b'tRNS':
            trns = chunk
        elif kind == b'IDAT':
            idat.append(chunk)
        elif kind == b'IEND':
            break
    if not w or not h:
        raise Unsupported('The PNG has no size')
    if interlace:
        raise Unsupported('Interlaced PNG')
    chans = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if not chans or depth not in (1, 2, 4, 8, 16) or (depth < 8 and ctype not in (0, 3)) or (depth == 16 and ctype == 3):
        raise Unsupported('Unusual PNG')
    raw = zlib.decompress(b''.join(idat))
    bits = chans * depth
    stride = (w * bits + 7) // 8
    bpp = max(1, bits // 8)
    out = bytearray(stride * h)
    prev = bytearray(stride)
    pos = 0
    for y in range(h):
        f = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if f == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif f == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, prev))
        elif f == 3:
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((left + prev[x]) >> 1)) & 255
        elif f == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out[y * stride:(y + 1) * stride] = line
        prev = line
    # to RGBA, 8 bits
    rgba = bytearray(w * h * 4)
    if depth == 16:
        out = out[0::2]                                   # the high byte of each sample
        depth = 8
    if depth < 8:
        per = 8 // depth
        mask = (1 << depth) - 1
        samples = bytearray(w * h)
        for y in range(h):
            row = out[y * stride:(y + 1) * stride]
            for x in range(w):
                byte = row[x // per]
                samples[y * w + x] = (byte >> (8 - depth * (x % per + 1))) & mask
        if ctype == 0:
            scale = 255 // mask
            samples = bytearray(v * scale for v in samples)
        out, chans = samples, 1
    if ctype == 6:
        return w, h, bytes(out[:w * h * 4])
    if ctype == 2:
        tr = struct.unpack('>HHH', trns)[0:3] if trns and len(trns) >= 6 else None
        rgba[0::4], rgba[1::4], rgba[2::4] = out[0::3], out[1::3], out[2::3]
        rgba[3::4] = b'\xff' * (w * h)
        if tr:
            for p in range(w * h):
                if (out[p * 3], out[p * 3 + 1], out[p * 3 + 2]) == tuple(v & 255 for v in tr):
                    rgba[p * 4 + 3] = 0
        return w, h, bytes(rgba)
    if ctype == 4:
        rgba[0::4] = rgba[1::4] = rgba[2::4] = out[0::2]
        rgba[3::4] = out[1::2]
        return w, h, bytes(rgba)
    if ctype == 0:
        rgba[0::4] = rgba[1::4] = rgba[2::4] = out[:w * h]
        rgba[3::4] = b'\xff' * (w * h)
        return w, h, bytes(rgba)
    # palette
    if not plte:
        raise Unsupported('Palette PNG without a palette')
    pal = [tuple(plte[i:i + 3]) + ((trns[i // 3] if trns and i // 3 < len(trns) else 255),) for i in range(0, len(plte), 3)]
    for p, v in enumerate(out[:w * h]):
        rgba[p * 4:p * 4 + 4] = bytes(pal[v] if v < len(pal) else (0, 0, 0, 255))
    return w, h, bytes(rgba)


def png_encode(w, h, rgba):
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xffffffff)
    stride = w * 4
    raw = bytearray()
    prev = bytes(stride)
    for y in range(h):
        line = rgba[y * stride:(y + 1) * stride]
        up = bytes((a - b) & 255 for a, b in zip(line, prev))          # the "Up" filter: smaller files for icons
        raw += b'\x02' + up
        prev = line
    return PNG_SIG + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + \
        chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b'')


def _weights(n, m):
    """For each of m output positions: [(source index, weight)], averaging the area it covers (or interpolating, upwards)."""
    out = []
    if m <= n:
        scale = n / m
        for i in range(m):
            a, b = i * scale, (i + 1) * scale
            taps, j = [], int(a)
            while j < b and j < n:
                cover = min(b, j + 1) - max(a, j)
                if cover > 1e-9:
                    taps.append((j, cover / scale))
                j += 1
            out.append(taps)
    else:
        scale = n / m
        for i in range(m):
            x = (i + .5) * scale - .5
            j = max(0, min(n - 1, int(x // 1)))
            f = min(1.0, max(0.0, x - j))
            k = min(n - 1, j + 1)
            out.append([(j, 1 - f), (k, f)] if k != j and f > 0 else [(j, 1.0)])
    return out


def resize(w, h, rgba, size, _planes=None):
    """A square size×size RGBA picture from w×h RGBA, colours weighted by their opacity (no dark fringes)."""
    if size == w and size == h:
        return bytes(rgba)
    n = w * h
    if _planes is None:
        a = [rgba[p * 4 + 3] / 255 for p in range(n)]
        _planes = [[rgba[p * 4 + c] * a[p] for p in range(n)] for c in range(3)] + [a]
    ch = _planes
    wx, wy = _weights(w, size), _weights(h, size)
    # across
    mid = []
    for plane in ch:
        rows = []
        for y in range(h):
            base = y * w
            rows.append([sum(plane[base + j] * k for j, k in taps) for taps in wx])
        mid.append(rows)
    # down
    out = bytearray(size * size * 4)
    for y, taps in enumerate(wy):
        for x in range(size):
            al = sum(mid[3][j][x] * k for j, k in taps)
            p = (y * size + x) * 4
            if al <= 1e-6:
                continue
            for c in range(3):
                v = sum(mid[c][j][x] * k for j, k in taps) / al
                out[p + c] = max(0, min(255, int(v + .5)))
            out[p + 3] = max(0, min(255, int(al * 255 + .5)))
    return bytes(out)


class Resizer:
    """Every size from one picture: a large picture is brought to 512 once, then each size is made from that."""
    def __init__(self, w, h, rgba):
        if w > 512:
            rgba, w, h = resize(w, h, rgba, 512), 512, 512
        self.w, self.h, self.rgba = w, h, rgba
        a = [rgba[p * 4 + 3] / 255 for p in range(w * h)]
        self.planes = [[rgba[p * 4 + c] * a[p] for p in range(w * h)] for c in range(3)] + [a]

    def __call__(self, size):
        return resize(self.w, self.h, self.rgba, size, self.planes)


def ico_pack(pngs):
    """favicon.ico holding PNG pictures ({size: png bytes}), as every browser since 2007 reads them."""
    sizes = sorted(pngs)
    head = struct.pack('<HHH', 0, 1, len(sizes))
    off = 6 + 16 * len(sizes)
    entries, body = b'', b''
    for s in sizes:
        d = pngs[s]
        entries += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(d), off + len(body))
        body += d
    return head + entries + body


def ico_entries(data):
    if data[:4] != b'\x00\x00\x01\x00':
        return None
    n = struct.unpack('<H', data[4:6])[0]
    out = []
    for i in range(min(n, 64)):
        w, h, _, _, _, bpp, size, off = struct.unpack('<BBBBHHII', data[6 + i * 16:22 + i * 16])
        if off + size > len(data) or size == 0:
            return None
        out.append({'w': w or 256, 'h': h or 256, 'bpp': bpp, 'data': data[off:off + size]})
    return out


def bmp_decode(d, w, h):
    """The picture in an ICO's BMP entry (32 or 24 bits a pixel) as RGBA, or None."""
    hdr, bw, bh2, planes, bpp = struct.unpack('<IiiHH', d[:16])
    if bpp not in (24, 32):
        return None
    bh = abs(bh2) // 2
    if bw != w or bh != h:
        w, h = bw, bh
    stride = ((w * bpp + 31) // 32) * 4
    px = d[hdr:]
    mask_stride = ((w + 31) // 32) * 4
    mask = px[stride * h:]
    rgba = bytearray(w * h * 4)
    for y in range(h):
        sy = h - 1 - y
        row = px[sy * stride:(sy + 1) * stride]
        for x in range(w):
            if bpp == 32:
                b, g, r, a = row[x * 4:x * 4 + 4]
            else:
                b, g, r = row[x * 3:x * 3 + 3]
                a = 255
                if mask:
                    mb = mask[sy * mask_stride + x // 8] if sy * mask_stride + x // 8 < len(mask) else 0
                    if mb >> (7 - x % 8) & 1:
                        a = 0
            rgba[(y * w + x) * 4:(y * w + x) * 4 + 4] = bytes((r, g, b, a))
    return w, h, bytes(rgba)


SVG_BAD = rb'<script|<foreignobject|javascript:|\son[a-z]+\s*=|<iframe|<embed|<object|xlink:href\s*=\s*["\']\s*(?:https?:|//)|\shref\s*=\s*["\']\s*(?:https?:|//)|@import|<!entity'


def svg_box(data):
    text = data[:4096].decode('utf-8', 'replace')
    m = re.search(r'<svg\b[^>]*>', text, re.I | re.S)
    if not m:
        return None
    tag = m.group(0)
    vb = re.search(r'viewBox\s*=\s*["\']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', tag, re.I)
    if vb:
        return float(vb.group(1)), float(vb.group(2))
    wm, hm = re.search(r'\swidth\s*=\s*["\']([\d.]+)(px)?["\']', tag), re.search(r'\sheight\s*=\s*["\']([\d.]+)(px)?["\']', tag)
    if wm and hm:
        return float(wm.group(1)), float(hm.group(1))
    return None


SIZES = {'icon-32.png': 32, 'apple-touch-icon.png': 180, 'icon-192.png': 192, 'icon-512.png': 512}
ICO_SIZES = (16, 32, 48)


def make_icons(data, ctype):
    """Check an upload and make every file the favicon needs: {'files': {name: bytes}, 'kind', 'side', 'notes'}.
    Raises ValueError with what to do when the upload can't be used."""
    if not data:
        raise ValueError('The file is empty')
    if len(data) > FAVICON_MAX:
        raise ValueError(f'The favicon must be {FAVICON_MAX // 1024} KB or smaller. Export it at 512 × 512 pixels.')
    notes, files = [], {}
    if ctype == 'image/svg+xml':
        if b'<svg' not in data[:2048].lower():
            raise ValueError('This file is not an SVG picture')
        if re.search(SVG_BAD, data.lower()):
            raise ValueError('This SVG holds scripts or outside links. Export it again as a plain picture, or upload a PNG.')
        box = svg_box(data)
        if box and abs(box[0] - box[1]) > max(box) * .02:
            raise ValueError(f'The picture is {box[0]:g} × {box[1]:g}. A favicon must be square: make the canvas square and export it again.')
        files['favicon.svg'] = data
        notes.append('An SVG covers browser tabs. Phones need a PNG for the home screen: upload a 512 × 512 PNG to have both.')
        return {'files': files, 'kind': 'svg', 'side': int(box[0]) if box else 0, 'notes': notes}
    if ctype in ('image/x-icon', 'image/vnd.microsoft.icon'):
        ents = ico_entries(data)
        if not ents:
            raise ValueError('This file is not an ICO picture')
        files['favicon.ico'] = data
        best = max(ents, key=lambda e: e['w'])
        pic = None
        try:
            if best['data'][:8] == PNG_SIG:
                pic = png_decode(best['data'])
            else:
                pic = bmp_decode(best['data'], best['w'], best['h'])
        except (Unsupported, struct.error, zlib.error, IndexError):
            pic = None
        if pic and pic[0] != pic[1]:
            raise ValueError(f'The picture is {pic[0]} × {pic[1]}. A favicon must be square.')
        if not pic:
            notes.append('The ICO is used as it is. Upload a 512 × 512 PNG to get icons for phones too.')
            return {'files': files, 'kind': 'ico', 'side': best['w'], 'notes': notes}
        w, h, rgba = pic
        kind = 'ico'
    elif ctype == 'image/png':
        size = png_size(data)
        if not size:
            raise ValueError('This file is not a PNG picture')
        w, h = size
        if w != h:
            raise ValueError(f'The picture is {w} × {h}. A favicon must be square: 512 × 512 is best.')
        if w < 16:
            raise ValueError('The picture is smaller than 16 × 16. Upload 512 × 512.')
        if w > MAX_SIDE:
            raise ValueError(f'The picture is {w} × {h}. Export it at 512 × 512 (at most {MAX_SIDE} × {MAX_SIDE}).')
        try:
            w, h, rgba = png_decode(data)
        except (Unsupported, zlib.error, struct.error, IndexError):
            files['icon-32.png'] = data              # can't be read here: used as it is
            notes.append('This PNG is saved interlaced or in an unusual format, so it is used as it is, at one size. '
                         'Export it again as a plain PNG to get every size.')
            return {'files': files, 'kind': 'png', 'side': w, 'notes': notes}
        kind = 'png'
    else:
        raise ValueError('Upload a PNG, ICO or SVG picture')
    if w < 180:
        notes.append(f'The picture is {w} × {h}, so the icons for phones are enlarged from it and may look soft. 512 × 512 is best.')
    sized = Resizer(w, h, rgba)
    for name, side in SIZES.items():
        files[name] = png_encode(side, side, sized(side))
    if kind != 'ico':
        files['favicon.ico'] = ico_pack({s: files['icon-32.png'] if s == 32 else png_encode(s, s, sized(s)) for s in ICO_SIZES})
    return {'files': files, 'kind': kind, 'side': w, 'notes': notes}


def favicon():
    """{'version', 'kind', 'files': {name: bytes}, 'notes'} of the uploaded favicon, or None."""
    rec = CTX.store.get(RECORD, None)
    if not rec or not rec.get('files'):
        return None
    files = {k: base64.b64decode(v) for k, v in rec['files'].items()}
    return {'version': rec.get('version', ''), 'kind': rec.get('kind', ''), 'files': files, 'notes': rec.get('notes', []),
            'side': rec.get('side', 0), 'size': rec.get('size', 0), 'updated': rec.get('updated', '')}


def manifest(fav):
    s = CTX.settings()
    name = s.get('siteName') or 'Website'
    icons = []
    v = f'?v={fav["version"]}' if fav['version'] else ''
    for f, side in (('icon-192.png', 192), ('icon-512.png', 512)):
        if f in fav['files']:
            icons.append({'src': f'/_cms/{f}{v}', 'sizes': f'{side}x{side}', 'type': 'image/png'})
    if 'favicon.svg' in fav['files']:
        icons.append({'src': f'/_cms/favicon.svg{v}', 'sizes': 'any', 'type': 'image/svg+xml'})
    m = {'name': name, 'short_name': name if len(name) <= 12 else name.split()[0][:12], 'start_url': '/', 'display': 'browser', 'icons': icons}
    try:
        kit = tk.get(CTX)
        for key, field in (('accent', 'theme_color'), ('bg', 'background_color')):
            c = (kit.get('resolved') or {}).get(key) or ''
            if re.fullmatch(r'#[0-9a-fA-F]{3,8}', c):
                m[field] = c
    except Exception:
        pass
    return json.dumps(m, ensure_ascii=False, indent=2) + '\n'


def pages(ctx):
    fav = favicon()
    if not fav:
        return {}
    out = {f'_cms/{k}': v for k, v in fav['files'].items()}
    out['_cms/site.webmanifest'] = manifest(fav)
    # the places browsers look without being told; a file of the theme's own there wins (feature_pages skips it)
    if 'favicon.ico' in fav['files']:
        out['favicon.ico'] = fav['files']['favicon.ico']
    if 'apple-touch-icon.png' in fav['files']:
        out['apple-touch-icon.png'] = fav['files']['apple-touch-icon.png']
    return out


ICON_LINK = re.compile(r'\s*<link\b(?=[^>]*\brel\s*=\s*["\']?(?:shortcut\s+icon|icon|apple-touch-icon(?:-precomposed)?|mask-icon|manifest|fluid-icon)\b)[^>]*>', re.I)
ICON_META = re.compile(r'\s*<meta\b(?=[^>]*\bname\s*=\s*["\']?(?:msapplication-TileImage|msapplication-config)\b)[^>]*>', re.I)


def favicon_head(fav):
    v = f'?v={fav["version"]}' if fav['version'] else ''
    f = fav['files']
    out = []
    if 'favicon.ico' in f:
        out.append(f'<link rel="icon" href="/_cms/favicon.ico{v}" sizes="48x48">')
    if 'favicon.svg' in f:
        out.append(f'<link rel="icon" href="/_cms/favicon.svg{v}" type="image/svg+xml">')
    if 'icon-32.png' in f:
        out.append(f'<link rel="icon" href="/_cms/icon-32.png{v}" type="image/png" sizes="32x32">')
    if 'apple-touch-icon.png' in f:
        out.append(f'<link rel="apple-touch-icon" href="/_cms/apple-touch-icon.png{v}">')
    out.append(f'<link rel="manifest" href="/_cms/site.webmanifest{v}">')
    return ''.join(out)


# ================================================================ colour mode

def parse_color(v):
    """(r, g, b, a) with r, g, b 0-255 and a 0-1, or None."""
    v = (v or '').strip().lower()
    m = re.fullmatch(r'#([0-9a-f]{3,8})', v)
    if m:
        hx = m.group(1)
        if len(hx) in (3, 4):
            hx = ''.join(c * 2 for c in hx)
        if len(hx) not in (6, 8):
            return None
        a = int(hx[6:8], 16) / 255 if len(hx) == 8 else 1.0
        return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), a
    m = re.fullmatch(r'rgba?\(\s*([\d.]+%?)[\s,]+([\d.]+%?)[\s,]+([\d.]+%?)(?:\s*[,/]\s*([\d.]+%?))?\s*\)', v)
    if m:
        def ch(x):
            return float(x[:-1]) * 2.55 if x.endswith('%') else float(x)
        a = m.group(4)
        alpha = (float(a[:-1]) / 100 if a.endswith('%') else float(a)) if a else 1.0
        return int(round(ch(m.group(1)))), int(round(ch(m.group(2)))), int(round(ch(m.group(3)))), alpha
    m = re.fullmatch(r'hsla?\(\s*([\d.]+)(?:deg)?[\s,]+([\d.]+)%[\s,]+([\d.]+)%(?:\s*[,/]\s*([\d.]+%?))?\s*\)', v)
    if m:
        r, g, b = colorsys.hls_to_rgb(float(m.group(1)) / 360 % 1, float(m.group(3)) / 100, float(m.group(2)) / 100)
        a = m.group(4)
        alpha = (float(a[:-1]) / 100 if a.endswith('%') else float(a)) if a else 1.0
        return int(r * 255 + .5), int(g * 255 + .5), int(b * 255 + .5), alpha
    return {'white': (255, 255, 255, 1.0), 'black': (0, 0, 0, 1.0)}.get(v)


def fmt_color(r, g, b, a=1.0):
    r, g, b = (max(0, min(255, int(round(x)))) for x in (r, g, b))
    return f'#{r:02x}{g:02x}{b:02x}' if a >= .999 else f'rgb({r} {g} {b} / {round(a, 3)})'


def luminance(rgb):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return .2126 * lin(r) + .7152 * lin(g) + .0722 * lin(b)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + .05) / (min(la, lb) + .05)


def _hls(c):
    return colorsys.rgb_to_hls(c[0] / 255, c[1] / 255, c[2] / 255)


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h, max(0, min(1, l)), max(0, min(1, s)))
    return r * 255, g * 255, b * 255


NAME_ON = re.compile(r'(^|-)on-|contrast|inverse|white|black')
NAME_BORDER = re.compile(r'border|line|divider|rule|stroke|outline|separator|track|ring')
NAME_BG = re.compile(r'(^|-)(bg|background|surface|canvas|paper|page|tint|hover|card|panel|raised|sunken|subtle|film|overlay|'
                     r'backdrop|well|wash|light|base|fill|field|input|code-bg|highlight|selection)(-|$)')
NAME_TEXT = re.compile(r'text|ink|fg|foreground|heading|title|copy|muted|caption|strong|link|focus|label|icon|mark|accent-text')
NAME_RAISED = re.compile(r'surface|card|panel|raised|popover|elevated|dialog|modal|menu')
NAME_SKIP = re.compile(r'shadow|scrim|font|size|radius|space|gap|width|height|ease|duration|z-|blur|opacity')


def derive_dark(light):
    """A dark palette for the theme's light colour variables ({name: value} -> {name: value})."""
    parsed = {k: parse_color(v) for k, v in light.items() if not NAME_SKIP.search(k[2:].lower())}
    parsed = {k: c for k, c in parsed.items() if c}
    out, kinds = {}, {}
    for k, c in parsed.items():
        name = k[2:].lower()
        h, l, s = _hls(c)
        if NAME_ON.search(name):
            kind = 'keep'
        elif NAME_BORDER.search(name) and l > .5:
            kind = 'border'
        elif NAME_BG.search(name) and l > .5:
            kind = 'surface'
        elif s >= .3 and .18 < l < .78:
            kind = 'accent-text' if NAME_TEXT.search(name) else 'accent'
        elif l >= .55:
            kind = 'surface'
        else:
            kind = 'text'
        kinds[k] = kind
        if kind == 'keep':
            continue
        if kind == 'surface' and NAME_RAISED.search(name):
            nl, ns = .15 + (1 - l) * .5, s * (.55 if s > .3 else .35)      # cards sit a little lighter than the page
            nl = min(nl, .3)
        elif kind == 'surface':
            nl, ns = .09 + (1 - l) * .6, s * (.55 if s > .3 else .35)
            nl = min(nl, .3)
        elif kind == 'border':
            nl, ns = .2 + (1 - l) * .45, s * .3
            nl = min(nl, .36)
        elif kind == 'text':
            nl, ns = .97 - l * .75, s * .5
        elif kind == 'accent-text':
            nl, ns = max(l, .7), min(1, s * .9)
        else:
            nl, ns = min(max(l + .07, .5), .64), s * .92
        out[k] = fmt_color(*_rgb(h, nl, ns), c[3])
    # make sure text reads on the page background
    bg_name = next((k for k in ('--bg', '--background', '--color-bg', '--surface', '--page') if k in out), None) or \
        next((k for k, kind in kinds.items() if kind == 'surface'), None)
    bg = parse_color(out[bg_name]) if bg_name else (18, 20, 24, 1)
    for k, kind in kinds.items():
        if kind not in ('text', 'accent-text') or k not in out:
            continue
        c = parse_color(out[k])
        h, l, s = _hls(c)
        while contrast(c, bg) < 4.5 and l < .98:
            l += .03
            c = tuple(int(x) for x in _rgb(h, l, s)) + (c[3],)
        out[k] = fmt_color(*c[:3], c[3])
    return out


DARK_SEL = re.compile(r'^(?::root|html|body)?\s*(?:\.(dark|dark-mode|dark-theme|theme-dark|is-dark|night)|'
                      r'\[(data-theme|data-mode|data-color-scheme|data-bs-theme|data-scheme|data-color-mode)\s*=\s*["\']?(dark)["\']?\])$', re.I)
ROOTISH = re.compile(r'^(:root|html|body|:root\s*,\s*html|html\s*,\s*body|:root\s*,\s*body)$', re.I)
_palette_cache = {}


def theme_palette():
    """What the theme's CSS says about colours: light variables, its own dark variables (and how it turns them on),
    and the body's colours when they are written as plain colours."""
    folder = CTX.SITE
    sig = tk.signature(CTX, folder)
    if _palette_cache.get('sig') == sig:
        return _palette_cache['val']
    rules = []
    pages = tk.page_files(CTX, folder)[:1]
    sheets, inline = [], []
    for p in pages:
        s = tk._Scan()
        try:
            s.feed(CTX.read(p))
            s.close()
        except Exception:
            continue
        for href in s.sheets:
            f = tk.resolve_href(folder, p, href)
            if f and f not in sheets:
                sheets.append(f)
        inline += s.styles
    if not sheets:
        sheets = tk.css_files(CTX, folder)[:6]
    seen = set()

    def add(f, depth=0):
        if f in seen or depth > 2:
            return
        seen.add(f)
        try:
            r, imps = tk.parse_css(CTX.read(f))
        except Exception:
            return
        for imp in imps:
            g = tk.resolve_href(folder, f, imp)
            if g:
                add(g, depth + 1)
        rules.extend(r)
    for f in sheets:
        add(f)
    for css in inline:
        try:
            rules.extend(tk.parse_css(css)[0])
        except Exception:
            pass
    light, dark, hook, via = {}, {}, None, None
    body = {}
    for sel, decls, media in rules:
        sels = [x.strip() for x in tk.selectors(sel)]
        dark_media = 'prefers-color-scheme' in media.replace(' ', '') and 'dark' in media
        vars_ = {k: v for k, v in decls.items() if k.startswith('--')}
        if dark_media and any(ROOTISH.match(x) for x in sels):
            if vars_:
                dark.update(vars_)
                via = via or 'media'
            continue
        m = next((DARK_SEL.match(x) for x in sels if DARK_SEL.match(x)), None)
        if m and vars_ and not media:
            dark.update(vars_)
            el = 'body' if sel.strip().lower().startswith('body') else 'html'
            hook = {'el': el, 'class': m.group(1)} if m.group(1) else {'el': el, 'attr': m.group(2).lower(), 'value': 'dark'}
            via = 'class'
            continue
        if media:
            continue
        if all(ROOTISH.match(x) or x in (':root', 'html', 'body') for x in sels):
            light.update(vars_)
            if 'body' in sels or 'html' in sels:
                for k in ('background-color', 'background', 'color'):
                    if k in decls:
                        body[k] = decls[k]
    safe = lambda d: {k: tk.safe(v) for k, v in d.items() if re.fullmatch(r'--[\w-]{1,60}', k) and tk.safe(v)}
    val = {'light': safe(light), 'dark': safe(dark), 'via': via, 'hook': hook, 'body': {k: tk.safe(v) for k, v in body.items() if tk.safe(v)}}
    _palette_cache.update(sig=sig, val=val)
    return val


def colour_css(mode, pal=None):
    """The stylesheet a colour mode needs, or ''."""
    pal = pal or theme_palette()
    rules = []
    dark = dict(pal['dark']) if pal['dark'] else derive_dark(pal['light'])
    if mode in ('dark', 'auto', 'switch'):
        decl = ''.join(f'{k}:{v};' for k, v in dark.items())
        rules.append(f'html[data-cms-scheme="dark"]{{color-scheme:dark;{decl}}}')
        # a body painted with plain colours (no variables): give it dark ones too
        bg = pal['body'].get('background-color') or pal['body'].get('background') or ''
        fg = pal['body'].get('color') or ''
        extra = ''
        if bg and 'var(' not in bg and parse_color(bg):
            extra += 'background-color:' + derive_dark({'--bg': bg})['--bg'] + ';'
        if fg and 'var(' not in fg and parse_color(fg):
            extra += 'color:' + derive_dark({'--text': fg})['--text'] + ';'
        if not pal['light'] and not pal['dark'] and not extra:
            extra = 'background-color:#14161b;color:#e6e7ea;'
        if extra:
            rules.append(f'html[data-cms-scheme="dark"] body{{{extra}}}')
    if mode in ('light', 'auto', 'switch') and pal['via'] == 'media' and pal['light']:
        # the theme turns dark by itself on dark devices: this keeps it light when light is chosen
        decl = ''.join(f'{k}:{v};' for k, v in pal['light'].items())
        rules.append(f'html[data-cms-scheme="light"]{{color-scheme:light;{decl}}}')
    elif mode in ('light', 'auto', 'switch'):
        rules.append('html[data-cms-scheme="light"]{color-scheme:light}')
    return ''.join(rules).replace('</', '<\\/')


def colour_script(mode, hook):
    """Runs first in <head>: picks light or dark before anything paints, so there is no flash."""
    h = json.dumps(hook or {}, separators=(',', ':'))
    return ('<script data-cms-scheme>(function(){var d=document.documentElement,m=' + json.dumps(mode) + ',h=' + h + ','
            'k="cms-colour-mode",q=window.matchMedia?matchMedia("(prefers-color-scheme: dark)"):null;'
            'function own(){if(m!=="switch")return null;try{var v=localStorage.getItem(k);return v==="dark"||v==="light"?v:null}catch(e){return null}}'
            'function want(){var o=own();return m==="dark"?"dark":m==="light"?"light":o?o:(q&&q.matches?"dark":"light")}'
            'function hookOn(t){var el=h.el==="body"?document.body:d;if(!el)return;'
            'if(h.class)el.classList.toggle(h.class,t==="dark");'
            'else if(h.attr){if(t==="dark")el.setAttribute(h.attr,"dark");else if(el.getAttribute(h.attr)==="dark")el.removeAttribute(h.attr)}}'
            'function apply(t){d.setAttribute("data-cms-scheme",t);hookOn(t);'
            'if(h.el==="body"&&!document.body)document.addEventListener("DOMContentLoaded",function(){hookOn(t)})}'
            'apply(want());'
            'if(q&&(m==="auto"||m==="switch")){var f=function(){if(!own())apply(want())};q.addEventListener?q.addEventListener("change",f):q.addListener(f)}'
            'window.cmsColourMode={get:function(){return d.getAttribute("data-cms-scheme")},'
            'set:function(t){try{localStorage.setItem(k,t)}catch(e){}apply(t)}}})()</script>')


TOGGLE_CSS = ('.cms-scheme-toggle{position:fixed;left:16px;bottom:16px;z-index:2147483000;width:44px;height:44px;border-radius:50%;'
              'display:grid;place-items:center;padding:0;cursor:pointer;background:Canvas;color:CanvasText;'
              'border:1px solid color-mix(in srgb,CanvasText 22%,transparent);box-shadow:0 2px 10px rgb(0 0 0 / .18)}'
              '.cms-scheme-toggle:hover{background:color-mix(in srgb,CanvasText 8%,Canvas)}'
              '.cms-scheme-toggle:focus-visible{outline:3px solid Highlight;outline-offset:2px}'
              '.cms-scheme-toggle svg{width:20px;height:20px;display:block}'
              'html[data-cms-scheme="dark"] .cms-scheme-toggle .cms-moon,html:not([data-cms-scheme="dark"]) .cms-scheme-toggle .cms-sun{display:none}'
              '@media print{.cms-scheme-toggle{display:none}}')


def toggle_html():
    sun = ('<svg class="cms-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true" focusable="false">'
           '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>')
    moon = ('<svg class="cms-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
            '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>')
    return ('<button type="button" class="cms-scheme-toggle" data-cms-scheme-toggle aria-pressed="false" aria-label="Dark mode" title="Dark mode">'
            + moon + sun + '</button>'
            '<script>(function(){var b=document.querySelector("[data-cms-scheme-toggle]"),c=window.cmsColourMode;if(!b||!c)return;'
            'function s(){var on=c.get()==="dark";b.setAttribute("aria-pressed",on?"true":"false")}'
            's();b.addEventListener("click",function(){c.set(c.get()==="dark"?"light":"dark");s()});'
            'new MutationObserver(s).observe(document.documentElement,{attributes:true,attributeFilter:["data-cms-scheme"]})})()</script>')


# ================================================================ title prefix and suffix

def _clean_part(v, sep_chars=''.join(SEPARATORS) + ':'):
    return re.sub(rf'^[\s{re.escape(sep_chars)}]+|[\s{re.escape(sep_chars)}]+$', '', str(v or ''))[:80]


def format_title(title, c, home):
    t = re.sub(r'\s+', ' ', title or '').strip()
    if not t or (home and c['titleSkipHome']):
        return None
    pre, suf, sep = c['titlePrefix'].strip(), c['titleSuffix'].strip(), c['titleSeparator']
    out, low = t, t.lower()
    if suf and suf.lower() not in low:
        out = f'{out} {sep} {suf}'
    if pre and pre.lower() not in low:
        out = f'{pre} {sep} {out}'
    return out if out != t else None


TITLE = re.compile(r'(<title\b[^>]*>)(.*?)(</title\s*>)', re.I | re.S)


def _meta_spans(text, key):
    """(start, end, content) of <meta property|name=key content=...> tags."""
    out = []
    for m in re.finditer(r'<meta\b[^>]*>', text, re.I):
        tag = m.group(0)
        if re.search(rf'\b(?:property|name)\s*=\s*["\']{re.escape(key)}["\']', tag, re.I):
            c = re.search(r'\bcontent\s*=\s*(["\'])(.*?)\1', tag, re.I | re.S)
            if c:
                out.append((m.start() + c.start(2), m.start() + c.end(2), c.group(2)))
    return out


def apply_title(text, rel, c):
    if not (c['titlePrefix'].strip() or c['titleSuffix'].strip()):
        return text
    home = rel in ('index.html', 'index.htm')
    m = TITLE.search(text)
    if m:
        new = format_title(html.unescape(m.group(2)), c, home)
        if new:
            text = text[:m.start(2)] + html.escape(new, quote=False) + text[m.end(2):]
    for key in ('og:title', 'twitter:title'):
        for s, e, old in reversed(_meta_spans(text, key)):
            new = format_title(html.unescape(old), c, home)
            if new:
                text = text[:s] + html.escape(new, quote=True) + text[e:]
    return text


# ================================================================ every page

def _is_page(rel, text):
    r = (rel or '').lower()
    return (not r or r.endswith(('.html', '.htm', '/'))) and bool(re.search(r'<head\b', text[:6000], re.I))


def transform_html(text, rel, env, ctx):
    if not _is_page(rel, text):
        return text
    c = conf()
    text = apply_title(text, rel, c)
    head_first, head_end, body_end = '', '', ''
    fav = favicon()
    if fav:
        text = ICON_LINK.sub('', text)
        text = ICON_META.sub('', text)
        head_end += favicon_head(fav)
    mode = c['colourMode']
    if mode != 'theme' and 'data-cms-scheme' not in text:
        pal = theme_palette()
        css = colour_css(mode, pal)
        if mode != 'light' or css:
            head_first += colour_script(mode, pal['hook'] if mode != 'light' else None)
        if css:
            head_end += f'<style data-cms-colour>{css}</style>'
        if mode == 'switch':
            head_end += f'<style data-cms-colour-toggle>{TOGGLE_CSS}</style>'
            body_end += toggle_html()
    if head_first:
        m = re.search(r'<meta[^>]+charset[^>]*>', text, re.I) or re.search(r'<head\b[^>]*>', text, re.I)
        if m:
            text = text[:m.end()] + head_first + text[m.end():]
    if head_end:
        m = re.search(r'</head\s*>', text, re.I)
        if m:
            text = text[:m.start()] + head_end + text[m.start():]
    if body_end:
        i = text.lower().rfind('</body')
        text = text[:i] + body_end + text[i:] if i >= 0 else text + body_end
    return text


def fingerprint():
    """Changes whenever a site-wide setting that shapes the published pages changes."""
    c = conf()
    parts = {k: c[k] for k in ('favicon', 'colourMode', 'titlePrefix', 'titleSuffix', 'titleSeparator', 'titleSkipHome')}
    try:
        from features import seo
        parts['seo'] = seo.conf()
    except Exception:
        pass
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def generated(src, env, ctx):
    out = {FINGERPRINT: 'Site-wide settings the pages were published with (Settings and Search & AI).\n'
                        f'Version: {fingerprint()}\n'}
    if conf()['hostingProvider'] == 'github':
        out['.nojekyll'] = ''                 # GitHub Pages: serve /_cms/ (Jekyll would hide folders starting with _)
    return out


# ================================================================ hosting: where the static site lives

GITHUB_A = ['185.199.108.153', '185.199.109.153', '185.199.110.153', '185.199.111.153']
GITHUB_AAAA = ['2606:50c0:8000::153', '2606:50c0:8001::153', '2606:50c0:8002::153', '2606:50c0:8003::153']
TWO_PART = {'co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'me.uk', 'com.au', 'net.au', 'org.au', 'co.nz', 'co.in', 'net.in', 'org.in',
            'co.jp', 'com.br', 'com.mx', 'co.za', 'com.sg', 'com.tr', 'co.kr', 'com.cn', 'com.hk', 'co.il', 'com.ar'}


def apex_of(domain):
    parts = domain.split('.')
    n = 3 if '.'.join(parts[-2:]) in TWO_PART else 2
    return '.'.join(parts[-n:])


def providers(base_host):
    """What each host needs. Values that vary per site say where to find them; none are made up."""
    here = base_host or 'this server'
    return [
        {'id': 'cms', 'name': 'This CMS server', 'short': 'This server shows the published site itself. Nothing to upload.',
         'target': {'label': 'This server\'s address', 'placeholder': here, 'hint': 'The address this CMS runs at, without https://. On Railway, the custom domain value Railway shows under Settings › Networking.'},
         'sub': {'type': 'CNAME', 'value': '{target}'},
         'apex': [{'type': 'ALIAS', 'value': '{target}', 'check': True, 'note': 'Called ALIAS, ANAME or CNAME flattening by DNS providers. If yours has none, use an A record with this server\'s IP address, shown in your host\'s dashboard.'}],
         'steps': ['Add the record above at your DNS provider.',
                   'If your host (Railway, Render, Fly.io…) asks, add the domain there too, so it serves the site over HTTPS.'],
         'deploy': None, 'docs': ''},
        {'id': 'cloudflare', 'name': 'Cloudflare Pages', 'short': 'Free static hosting on Cloudflare\'s network.',
         'target': {'label': 'Your Pages address', 'placeholder': 'your-project.pages.dev', 'hint': 'Shown at the top of your Pages project.'},
         'sub': {'type': 'CNAME', 'value': '{target}'},
         'apex': [{'type': 'auto', 'value': '', 'note': 'Your domain\'s DNS must be on Cloudflare. Cloudflare adds the record itself when you add the domain in step 2.'}],
         'steps': ['In the Cloudflare dashboard, open Workers & Pages and choose your Pages project.',
                   'Open Custom domains › Set up a custom domain, and enter the domain.',
                   'If your DNS is elsewhere, add the CNAME above there.'],
         'deploy': {'commands': ['npx wrangler pages deploy {folder} --project-name={project}'],
                    'note': 'Needs Node.js. The first time, wrangler asks you to sign in to Cloudflare.'},
         'docs': 'https://developers.cloudflare.com/pages/configuration/custom-domains/'},
        {'id': 'firebase', 'name': 'Firebase Hosting', 'short': 'Google\'s static hosting.',
         'target': None,
         'sub': {'type': 'shown', 'value': '', 'note': 'Firebase shows the records to add (a TXT record to prove the domain is yours, then A records) when you add the domain. Use exactly those values.'},
         'apex': [{'type': 'shown', 'value': '', 'note': 'Shown in your Firebase console.'}],
         'steps': ['In the Firebase console, open Hosting and choose Add custom domain.',
                   'Enter the domain. Firebase shows the DNS records to add.',
                   'Add them at your DNS provider. Firebase sets up HTTPS once it sees them (this can take a few hours).'],
         'deploy': {'commands': ['firebase deploy --only hosting'],
                    'note': 'Needs the Firebase CLI (npm install -g firebase-tools). In firebase.json, set "public" to the folder you unzipped: {"hosting": {"public": "site"}}.'},
         'docs': 'https://firebase.google.com/docs/hosting/custom-domain'},
        {'id': 'vercel', 'name': 'Vercel', 'short': 'Static hosting with a global network.',
         'target': None,
         'sub': {'type': 'CNAME', 'value': 'cname.vercel-dns.com', 'check': True, 'note': 'Vercel may show a value just for your project. If it does, use that one.'},
         'apex': [{'type': 'A', 'value': '76.76.21.21', 'check': True, 'note': 'Vercel may show another address for your project. If it does, use that one.'}],
         'steps': ['In Vercel, open your project, then Settings › Domains.',
                   'Add the domain. Vercel shows the records it expects.',
                   'Add them at your DNS provider.'],
         'deploy': {'commands': ['npx vercel deploy {folder} --prod'], 'note': 'Needs Node.js. The first time, it asks you to sign in and link a project.'},
         'docs': 'https://vercel.com/docs/domains/working-with-domains/add-a-domain'},
        {'id': 'netlify', 'name': 'Netlify', 'short': 'Static hosting with deploy previews.',
         'target': {'label': 'Your Netlify address', 'placeholder': 'your-site.netlify.app', 'hint': 'Shown on your site\'s overview in Netlify.'},
         'sub': {'type': 'CNAME', 'value': '{target}'},
         'apex': [{'type': 'ALIAS', 'value': 'apex-loadbalancer.netlify.com', 'check': True, 'note': 'Or an A record to 75.2.60.5. Check both in your Netlify dashboard under Domain management.'}],
         'steps': ['In Netlify, open your site, then Domain management › Add a domain.',
                   'Enter the domain and confirm.',
                   'Add the records above at your DNS provider (or use Netlify DNS, which adds them for you).'],
         'deploy': {'commands': ['npx netlify deploy --prod --dir {folder}'], 'note': 'Needs Node.js. The first time, it asks you to sign in and pick the site.'},
         'docs': 'https://docs.netlify.com/domains-https/custom-domains/'},
        {'id': 'aws', 'name': 'AWS S3 + CloudFront', 'short': 'Files in an S3 bucket, served by CloudFront.',
         'target': {'label': 'Your CloudFront address', 'placeholder': 'd1234abcd.cloudfront.net', 'hint': 'The distribution\'s domain name, in the CloudFront console.'},
         'sub': {'type': 'CNAME', 'value': '{target}'},
         'apex': [{'type': 'ALIAS', 'value': '{target}', 'check': True, 'note': 'In Route 53: an A record with Alias on, pointing at the CloudFront distribution. Elsewhere: ALIAS or ANAME, if your DNS provider has it.'}],
         'steps': ['In AWS Certificate Manager (region us-east-1), request a certificate for the domain and validate it.',
                   'In CloudFront, edit the distribution: add the domain under Alternate domain names and choose that certificate.',
                   'Add the record above at your DNS provider.'],
         'deploy': {'commands': ['aws s3 sync {folder} s3://{bucket} --delete', 'aws cloudfront create-invalidation --distribution-id {distribution} --paths "/*"'],
                    'note': 'Needs the AWS CLI, signed in. The second command makes CloudFront show the new files at once.'},
         'docs': 'https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/CNAMEs.html'},
        {'id': 'github', 'name': 'GitHub Pages', 'short': 'Free hosting from a GitHub repository.',
         'target': {'label': 'Your GitHub Pages address', 'placeholder': 'your-name.github.io', 'hint': 'Your user or organisation name, then .github.io.'},
         'sub': {'type': 'CNAME', 'value': '{target}'},
         'apex': [{'type': 'A', 'value': a} for a in GITHUB_A] + [{'type': 'AAAA', 'value': a, 'optional': True} for a in GITHUB_AAAA],
         'steps': ['In the repository on GitHub, open Settings › Pages.',
                   'Under Custom domain, enter the domain and save. Tick Enforce HTTPS once it is offered.',
                   'Add the records above at your DNS provider.'],
         'deploy': {'commands': ['npx gh-pages --dist {folder} --dotfiles'],
                    'note': 'Needs Node.js and git, run inside a clone of the repository. Publishing adds the CNAME file that GitHub Pages reads, and a .nojekyll file so the /_cms/ folder is served.'},
         'docs': 'https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site'},
        {'id': 'other', 'name': 'Other', 'short': 'Any host that serves files.',
         'target': {'label': 'The address your host gives you', 'placeholder': 'your-site.example-host.com', 'hint': 'Shown in your host\'s dashboard.'},
         'sub': {'type': 'CNAME', 'value': '{target}'},
         'apex': [{'type': 'A', 'value': '', 'check': True, 'note': 'The IP address shown in your host\'s dashboard (or ALIAS to the address above, if your DNS provider has it).'}],
         'steps': ['Add the domain in your host\'s dashboard.', 'Add the record above at your DNS provider.'],
         'deploy': {'commands': [], 'note': 'Upload the files in the zip with your host\'s tool, SFTP or rsync, keeping the folders as they are.'},
         'docs': ''},
    ]


def _lookup(name):
    try:
        canonical, aliases, ips = socket.gethostbyname_ex(name)
        return {'name': canonical.rstrip('.').lower(), 'ips': sorted(set(ips))}
    except (OSError, UnicodeError):
        return None


def dns_check(h):
    """Does the domain point at the chosen host, and does it show the website?"""
    s = CTX.settings()
    c = conf()
    domain = s.get('customDomain') or ''
    if not domain:
        return {'ok': False, 'message': 'Enter the domain and save first.'}
    prov = c['hostingProvider']
    base_host = (urllib_host(h.base_url()) or '')
    target = s.get('cnameTarget') or (base_host if prov == 'cms' else '')
    apex = apex_of(domain) == domain
    found = _lookup(domain)
    lines, ok = [], False
    if not found:
        return {'ok': False, 'domain': domain, 'message': f'{domain} does not point anywhere yet. Add the record at your DNS provider. New records can take up to an hour to show (sometimes longer).'}
    expect_ips, expect_name = set(), ''
    if apex and prov == 'github':
        expect_ips = set(GITHUB_A)
    elif apex and prov == 'vercel':
        expect_ips = {'76.76.21.21'}
    elif not apex and prov == 'vercel':
        expect_name = 'cname.vercel-dns.com'
    elif target and target not in ('localhost', '127.0.0.1'):
        expect_name = target
    if expect_ips:
        ok = bool(set(found['ips']) & expect_ips)
        lines.append(f'{domain} points to {", ".join(found["ips"])}' + ('' if ok else f'. Expected {", ".join(sorted(expect_ips))}') + '.')
    elif expect_name:
        t = _lookup(expect_name)
        ok = found['name'] == expect_name.lower() or bool(t and set(found['ips']) & set(t['ips']))
        lines.append(f'{domain} points to {expect_name}.' if ok else
                     f'{domain} points to {", ".join(found["ips"])}, not to {expect_name}' + (f' ({", ".join(t["ips"])})' if t else '') + '.')
    else:
        ok = True
        lines.append(f'{domain} points to {", ".join(found["ips"])}. Check that this matches what your host\'s dashboard shows.')
    routing = CTX.check_routing(domain, True)
    lines.append(routing['message'])
    return {'ok': ok and routing.get('ok', False), 'domain': domain, 'message': ' '.join(lines), 'dnsOk': ok, 'siteOk': routing.get('ok', False)}


def urllib_host(url):
    import urllib.parse
    return urllib.parse.urlparse(url or '').hostname or ''


# ================================================================ admin API

def state(h):
    c = conf()
    s = CTX.settings()
    fav = favicon()
    out = {**c, 'customDomain': s.get('customDomain', ''), 'cnameTarget': s.get('cnameTarget', ''), 'siteName': s.get('siteName', ''),
           'separators': list(SEPARATORS), 'providers': providers(urllib_host(h.base_url())), 'cmsAddress': h.base_url(),
           'apex': apex_of(s['customDomain']) if s.get('customDomain') else '', 'favicon': None}
    if fav:
        f = fav['files']
        pick = 'icon-32.png' if 'icon-32.png' in f else 'favicon.svg' if 'favicon.svg' in f else 'favicon.ico'
        ctype = {'png': 'image/png', 'svg': 'image/svg+xml', 'ico': 'image/x-icon'}[pick.rsplit('.', 1)[1]]
        out['favicon'] = {'version': fav['version'], 'kind': fav['kind'], 'side': fav['side'], 'notes': fav['notes'], 'files': sorted(f),
                          'tab': f'data:{ctype};base64,' + base64.b64encode(f[pick]).decode(),
                          'touch': ('data:image/png;base64,' + base64.b64encode(f['apple-touch-icon.png']).decode()) if 'apple-touch-icon.png' in f else ''}
    pal = theme_palette()
    out['palette'] = {'themeDark': bool(pal['dark']), 'via': pal['via'], 'vars': len(pal['light'])}
    out['pages'] = page_list()
    return out


def page_list(limit=60):
    """The draft pages' titles and descriptions, for the title and search result previews."""
    try:
        from features import seo
        sc = seo.conf()
    except Exception:
        sc = {'pages': {}, 'site': {}}
    out = []
    files = sorted(CTX.walk(CTX.SITE, CTX.PAGE_EXT), key=lambda p: (CTX.rel_of(p) not in ('index.html', 'index.htm'), CTX.rel_of(p)))
    for p in files[:limit]:
        rel = CTX.rel_of(p)
        if rel.rsplit('/', 1)[-1] == '404.html':
            continue
        text = CTX.read(p)[:20000]
        m = TITLE.search(text)
        d = _meta_spans(text, 'description')
        desc = html.unescape(d[0][2]) if d else ''
        desc = desc or ((sc.get('pages') or {}).get(rel) or {}).get('summary', '') or (sc.get('site') or {}).get('description', '')
        out.append({'path': rel, 'title': re.sub(r'\s+', ' ', html.unescape(m.group(2))).strip() if m else '', 'description': desc})
    return out


def get_state(h, login):
    h.json(state(h))


def post_settings(h, login):
    b = h.body_json()
    s = CTX.load_json(CTX.DATA / 'settings.json', {})
    if 'colourMode' in b:
        if b['colourMode'] not in MODES:
            raise ValueError('Choose a colour mode from the list')
        s['colourMode'] = b['colourMode']
    for k in ('titlePrefix', 'titleSuffix'):
        if k in b:
            v = _clean_part(b[k])
            if re.search(r'[<>]', v):
                raise ValueError('The title can\'t hold < or >')
            s[k] = v
    if 'titleSeparator' in b:
        if b['titleSeparator'] not in SEPARATORS:
            raise ValueError('Choose a separator from the list')
        s['titleSeparator'] = b['titleSeparator']
    if 'titleSkipHome' in b:
        s['titleSkipHome'] = bool(b['titleSkipHome'])
    if 'hostingProvider' in b:
        if b['hostingProvider'] not in PROVIDERS_IDS:
            raise ValueError('Choose where the site is hosted')
        s['hostingProvider'] = b['hostingProvider']
    if 'customDomain' in b:
        s['customDomain'] = CTX.clean_domain(b['customDomain'])
    if 'cnameTarget' in b:
        s['cnameTarget'] = CTX.clean_domain(b['cnameTarget'])
    CTX.save_json(CTX.DATA / 'settings.json', s)
    CTX.store.log('settings', 'site-wide', 'Changed site-wide settings: ' + ', '.join(sorted(k for k in b if k in SETTINGS_DEFAULTS or k in ('customDomain', 'cnameTarget'))))
    h.json(state(h))


FAV_TYPES = {'image/png', 'image/svg+xml', 'image/x-icon', 'image/vnd.microsoft.icon'}


def post_favicon(h, login):
    ctype = (h.headers.get('Content-Type') or '').split(';')[0].strip().lower()
    if ctype not in FAV_TYPES:
        raise ValueError('Upload a PNG, ICO or SVG picture')
    if int(h.headers.get('Content-Length') or 0) > FAVICON_MAX:
        raise ValueError(f'The favicon must be {FAVICON_MAX // 1024} KB or smaller. Export it at 512 × 512 pixels.')
    data = h.body_bytes(limit=FAVICON_MAX)
    made = make_icons(data, ctype)
    version = hashlib.sha256(data).hexdigest()[:12]
    CTX.store.put(RECORD, {'version': version, 'kind': made['kind'], 'side': made['side'], 'notes': made['notes'], 'size': len(data),
                           'files': {k: base64.b64encode(v).decode() for k, v in made['files'].items()},
                           'updated': CTX.stamp(), 'by': login})
    s = CTX.load_json(CTX.DATA / 'settings.json', {})
    s['favicon'] = version
    CTX.save_json(CTX.DATA / 'settings.json', s)
    CTX.store.log('branding', 'favicon', 'Uploaded a new favicon')
    h.json(state(h))


def post_favicon_delete(h, login):
    CTX.store.delete(RECORD)
    s = CTX.load_json(CTX.DATA / 'settings.json', {})
    s['favicon'] = ''
    CTX.save_json(CTX.DATA / 'settings.json', s)
    CTX.store.log('branding', 'favicon', 'Removed the favicon')
    h.json(state(h))


def get_colour_css(h, login):
    """The dark and light styles for the settings card's preview, whatever mode is saved."""
    pal = theme_palette()
    h.json({'css': colour_css('switch', pal), 'hook': pal['hook']})


def get_dns(h, login):
    h.json(dns_check(h))


ROUTES = {
    ('GET', 'sitewide'): ('settings.manage', get_state),
    ('POST', 'sitewide/settings'): ('settings.manage', post_settings),
    ('POST', 'sitewide/favicon'): ('settings.manage', post_favicon),
    ('POST', 'sitewide/favicon/delete'): ('settings.manage', post_favicon_delete),
    ('GET', 'sitewide/colour-css'): ('settings.manage', get_colour_css),
    ('GET', 'sitewide/dns'): ('settings.manage', get_dns),
}
