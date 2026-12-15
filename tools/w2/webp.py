"""Every PNG, JPEG and GIF the site serves becomes a lossless WebP, and every link to it follows.

    python3 tools/w2/webp.py          # on its own, over the built folder
    build.py runs write(WEB2) last, so a rebuild (which copies PNGs and JPEGs back into assets/media) stays WebP.

Lossless only: every pixel is kept (cwebp -lossless -exact; gif2webp for GIFs, which keeps the animation).
A file is swapped only when the WebP is smaller; otherwise the original stays and is listed.

Left alone, on purpose:
  assets/images/og/      social cards: several social sites still show no preview for a WebP card
  assets/icon-192.png    the touch icon, which some devices only take as a PNG
  docs/, tools/, .impeccable/ and loose files at the top level, which the site never links to

Conversions are cached by the source's hash in tools/.webp-cache, so a rebuild does not encode again."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
from urllib.parse import unquote

WEB2 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.path.join(WEB2, 'tools', '.webp-cache')
RASTER = ('.png', '.jpg', '.jpeg', '.gif')
KEEP_DIRS = ('assets/images/og',)
KEEP_FILES = ('assets/icon-192.png',)
TEXT = ('.html', '.css', '.js', '.json', '.webmanifest', '.xml', '.svg', '.txt')
SKIP_TOP = ('docs', 'tools', '.impeccable', 'node_modules', '.git')
EXT = re.compile(r'''\.(?:png|jpe?g|gif)(?=[?#"'\s),\\`]|$)''', re.I)
STOP = set(''' \t\r\n"'()<>,=\\`''')


def _rel(path):
    return os.path.relpath(path, WEB2).replace(os.sep, '/')


def _encode(src, out):
    """Write a lossless WebP of src to out. True when it worked."""
    gif = src.lower().endswith('.gif')
    tool = shutil.which('gif2webp' if gif else 'cwebp')
    if tool:
        cmd = ([tool, '-quiet', '-m', '6', src, '-o', out] if gif else
               [tool, '-quiet', '-lossless', '-exact', '-z', '9', '-metadata', 'icc', '-mt', src, '-o', out])
        return subprocess.run(cmd, capture_output=True).returncode == 0 and os.path.exists(out)
    try:
        from PIL import Image
    except ImportError:
        return False
    im = Image.open(src)
    kw = {'lossless': True, 'quality': 100, 'method': 6, 'exact': True}
    if 'icc_profile' in im.info:
        kw['icc_profile'] = im.info['icc_profile']
    if getattr(im, 'is_animated', False):
        kw['save_all'] = True
    im.save(out, 'WEBP', **kw)
    return True


def _webp_for(src):
    """The cached lossless WebP of src, or None when it is not smaller (or could not be made)."""
    data = open(src, 'rb').read()
    key = hashlib.sha1(data).hexdigest()
    hit, miss = os.path.join(CACHE, key + '.webp'), os.path.join(CACHE, key + '.skip')
    if os.path.exists(hit):
        return hit
    if os.path.exists(miss):
        return None
    os.makedirs(CACHE, exist_ok=True)
    tmp = hit + '.tmp'
    ok = _encode(src, tmp)
    if ok and os.path.getsize(tmp) < len(data):
        os.replace(tmp, hit)
        return hit
    if os.path.exists(tmp):
        os.remove(tmp)
    open(miss, 'w').close()
    return None


def _rasters():
    for dirpath, dirs, files in os.walk(os.path.join(WEB2, 'assets')):
        rel = _rel(dirpath)
        if any(rel == k or rel.startswith(k + '/') for k in KEEP_DIRS):
            dirs[:] = []
            continue
        for f in files:
            p = os.path.join(dirpath, f)
            if f.lower().endswith(RASTER) and _rel(p) not in KEEP_FILES:
                yield p


def convert():
    """Swap each raster for its WebP. Returns (converted {old abs path: new abs path}, kept, bytes before, after)."""
    done, kept, before, after = {}, [], 0, 0
    for src in sorted(_rasters()):
        dest = os.path.splitext(src)[0] + '.webp'
        if os.path.exists(dest):
            kept.append((_rel(src), 'a WebP of that name already exists'))
            continue
        webp = _webp_for(src)
        if not webp:
            kept.append((_rel(src), 'WebP not smaller'))
            continue
        before += os.path.getsize(src)
        after += os.path.getsize(webp)
        shutil.copyfile(webp, dest)
        os.remove(src)
        done[src] = dest
    return done, kept, before, after


def _text_files():
    for dirpath, dirs, files in os.walk(WEB2):
        if dirpath == WEB2:
            dirs[:] = [d for d in dirs if d not in SKIP_TOP]
        for f in files:
            if f.lower().endswith(TEXT):
                yield os.path.join(dirpath, f)


def _targets(ref, here):
    """Where a reference written in the file at `here` may point (JS and JSON paths are read from the page)."""
    path = unquote(ref.split('#')[0].split('?')[0])
    if path.startswith('/'):
        return [os.path.join(WEB2, path.lstrip('/'))]
    out = [os.path.normpath(os.path.join(os.path.dirname(here), path))]
    bare = re.sub(r'^(?:\./|\.\./)+', '', path)
    out.append(os.path.normpath(os.path.join(WEB2, bare)))
    return out


def relink():
    """Point every local link to a PNG, JPEG or GIF that is now a WebP at the WebP. Returns (files, links) changed."""
    files = links = 0
    for p in _text_files():
        try:
            text = open(p, encoding='utf-8').read()
        except (UnicodeDecodeError, OSError):
            continue
        n = [0]

        def swap(ref):
            if '://' in ref or ref.startswith(('//', 'data:')):
                return ref
            for t in _targets(ref, p):
                if not os.path.exists(t) and os.path.exists(os.path.splitext(t)[0] + '.webp') \
                        and os.path.commonpath([t, WEB2]) == WEB2:
                    n[0] += 1
                    return ref[:ref.rfind('.')] + '.webp'
            return ref

        # Find each extension, then walk back to where its path starts (a regex that scans forward for the
        # path is quadratic on long unbroken strings such as inline base64).
        parts, last = [], 0
        for m in EXT.finditer(text):
            start = m.start()
            while start > last and text[start - 1] not in STOP:
                start -= 1
            if start == m.start():
                continue
            ref = text[start:m.end()]
            parts.append(text[last:start])
            parts.append(swap(ref))
            last = m.end()
        parts.append(text[last:])
        new = ''.join(parts)
        if n[0]:
            open(p, 'w', encoding='utf-8').write(new)
            files += 1
            links += n[0]
    return files, links


def write(root=None):
    """Convert, then relink. Returns a one-line summary for the build log."""
    done, kept, before, after = convert()
    files, links = relink()
    msg = '%d converted (%d kB to %d kB), %d links in %d files' % (len(done), before // 1024, after // 1024, links, files)
    if kept:
        msg += ' | kept as they were: ' + ', '.join('%s (%s)' % k for k in kept)
    return msg


if __name__ == '__main__':
    print('images as lossless WebP:', write())
    sys.exit(0)
