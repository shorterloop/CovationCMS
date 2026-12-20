"""Draft site transfers and checks. Multi-site database backups live in ee/sites/mcptools.py."""
import base64
import hashlib
import io
import re
import tempfile
import threading
import urllib.parse
import zipfile
from html.parser import HTMLParser

import themes
from features import _mcp_tools as tools
from features._mcp_tools import STR, INT, ToolError, tool


@tool('list_themes', 'List themes', 'Installed themes, including the active draft theme.', tools.PAGED)
def list_themes(s, a):
    return tools.cut([{k: v for k, v in t.items() if k != 'report'} for t in s.api('GET', 'themes') if not t['hidden']], a)


def page_zip(html, source=None):
    if not re.search(r'<(?:html|head|body|title|main|section|div|p|h1)\b', html, re.I):
        raise ToolError('Expected an HTML page or a ZIP archive.')
    if source:
        # Unlike a <base> tag this keeps #section navigation in the preview.
        base = urllib.parse.urlsplit(source)._replace(query='', fragment='').geturl()

        def absolute(url):
            if not url or url.startswith('#') or urllib.parse.urlsplit(url).scheme:
                return url
            return tools.htmllib.escape(urllib.parse.urljoin(base, tools.htmllib.unescape(url)), quote=True)

        html = themes.rewrite_urls(html, absolute)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('index.html', html)
    return buf.getvalue()


@tool('import_site', 'Import a site as a theme',
      'Give one of html, data (base64 ZIP) or url (public HTTPS ZIP or single HTML page). '
      'A web page keeps remote assets. For a self-contained website use ZIP. Does not change drafts or publish.',
      {'name': STR, 'html': STR, 'data': STR, 'url': STR}, ['name'], 'code', 'themes.manage', open_world=True)
def import_site(s, a):
    if sum(bool(a.get(k)) for k in ('html', 'data', 'url')) != 1 or not a['name'].strip():
        raise ToolError('Give a theme name and exactly one of html, data or url.')
    if a.get('html'):
        raw = page_zip(a['html'])
    elif a.get('url'):
        r = tools.download(a['url'])
        raw = r['body']
        if not zipfile.is_zipfile(io.BytesIO(raw)):
            try:
                raw = page_zip(raw.decode('utf-8-sig'), r['final'])
            except UnicodeDecodeError:
                raise ToolError('Expected a UTF-8 HTML page or ZIP.')
    else:
        raw = tools.decode_data(a['data'])
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        raise ToolError('Invalid ZIP archive.')
    result = s.api('POST', 'themes/upload', {'name': a['name']}, raw=raw)
    return {'id': result['id'], 'pages': len(result['report']['pages']), 'applied': False,
            'preview': s.link('/admin/theme-preview/' + urllib.parse.quote(result['id'], safe='') + '/')}


@tool('apply_theme', 'Replace drafts with a theme',
      'Only when requested. Replaces all draft pages and styles. Old drafts go to Trash. Does not publish.',
      {'id': STR}, ['id'], 'code', 'themes.manage', destructive=True)
def apply_theme(s, a):
    if not any(t['id'] == a['id'] and not t['hidden'] for t in s.api('GET', 'themes')):
        raise ToolError('Choose an installed theme from list_themes.')
    s.api('POST', 'themes/use', body={'id': a['id']})
    return {'applied': a['id'], 'preview': s.preview('index.html'), 'published': False}


# Keep one private temporary ZIP per site process. Reading another chunk must not
# compress the entire site again or mix in edits made after the first call.
_export_lock = threading.Lock()
_snapshot = None


def expire(file):
    global _snapshot
    with _export_lock:
        if _snapshot and _snapshot[0] is file:
            file.close()
            _snapshot = None


@tool('export_site', 'Export a static site',
      'ZIP of drafts (default) or published files. Returns base64 chunks. Pass next_offset as offset with sha256 to continue.',
      {'what': {'type': 'string', 'enum': ['drafts', 'published']}, 'offset': INT, 'sha256': STR}, (), 'code', 'code.edit')
def export_site(s, a):
    what, start = a.get('what', 'drafts'), a.get('offset', 0)
    global _snapshot
    with _export_lock:
        key = (s.login, what)
        if not start:
            f = tempfile.TemporaryFile()
            try:
                tools.CTX.export_zip(f, what)
                size = f.tell()
                f.seek(0)
                checksum = hashlib.sha256()
                for block in iter(lambda: f.read(1024 * 1024), b''):
                    checksum.update(block)
                digest = checksum.hexdigest()
            except Exception:
                f.close()
                raise
            if _snapshot:
                _snapshot[0].close()
                _snapshot[4].cancel()
            timer = threading.Timer(900, expire, args=(f,))
            timer.daemon = True
            _snapshot = (f, key, digest, size, timer)
            timer.start()
        if start and (not _snapshot or _snapshot[1:3] != (key, a.get('sha256'))):
            raise ToolError('Pass the original sha256. If the export expired, restart from offset 0.')
        f, _, digest, size, _ = _snapshot
        if start >= size:
            raise ToolError('Offset beyond the end of the ZIP.')
        f.seek(start)
        chunk = f.read(48 * 1024)
    out = {'what': what, 'bytes': size, 'sha256': digest, 'data': base64.b64encode(chunk).decode()}
    if start + len(chunk) < size:
        out['next_offset'] = start + len(chunk)
    return out


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        for key in (('src', 'href') if tag == 'link' else ('src', 'poster')):
            if d.get(key):
                self.urls.add(d[key])


@tool('validate_site', 'Check draft pages', 'Page integrity, broken local links and missing local assets. No external requests.', tools.PAGED)
def validate_site(s, a):
    seo = tools.feature('seo')
    if not seo:
        raise ToolError('The site checks feature is unavailable.')
    pages = seo.site_pages()
    known = seo.known_paths(pages)
    issues = []
    if 'index.html' not in pages:
        issues.append({'path': '/', 'severity': 'error', 'code': 'no-home', 'message': 'Missing homepage'})
    for row in seo.run_checks()['pages']:
        path = row['path']
        for issue in row['issues']:
            issues.append({'path': path, **{k: issue[k] for k in ('severity', 'code', 'message')}})
        assets = Assets()
        assets.feed(pages[path])
        for url in sorted(assets.urls):
            local = seo.resolve_local(path, url)
            if local is not None and not seo.exists(local, known):
                issues.append({'path': path, 'severity': 'error', 'code': 'missing-asset', 'message': f'Missing /{local}'})
    return {'pages': len(pages), 'errors': sum(i['severity'] == 'error' for i in issues), **tools.cut(issues, a)}
