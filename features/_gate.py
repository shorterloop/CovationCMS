"""Gated downloads: a resource whose file is handed out only after its form is sent.

    The page          has the form (data-cms-form, with the resource's id) and never the file's address.
    The published site never holds the file: build() takes a gated resource's own file (/media/…) out of every build,
                      so it is not published, deployed or uploaded to the media bucket. It stays in the CMS's site folder.
    Sending the form  the forms feature stores the lead, then asks form_sent() here, which answers a signed link:
                      <cms>/_blog/download?r=<resource>&l=<lead>&f=<form>&e=<expiry>&s=<signature>
                      HMAC-SHA256 with a key made from the site's secret, valid 24 hours, tied to that resource, form and lead.
    The link          GET /_blog/download (public, like the forms endpoint) checks the signature, the expiry, that the resource
                      is still published and gated by that form, and that the lead exists; then sends the file and records
                      the download on the lead (forms/submissions/<form>/<lead> -> downloads).

A link to another site can only be kept off the page: whoever has that address can open it without the form.
Gating a file takes it off the published site, so other pages that link to it straight would break: linked_from()
lists them, and the resource editor shows that list under "Before the download" (GET /api/blog/gate-links).
"""
import hashlib
import hmac
import html as htmllib
import mimetypes
import re
import time
import urllib.parse

import apppath

TTL = 24 * 3600
PATH = '/_blog/download'
ID = re.compile(r'^[A-Za-z0-9_-]{1,64}$')


def B():
    from features import blog
    return blog


def esc(s):
    return htmllib.escape(str(s or ''), quote=True)


def _secret():
    k = B().ctx.store._key()
    return hmac.new(k if isinstance(k, bytes) else k.encode('utf-8'), b'cms-download-v1', hashlib.sha256).digest()


def sign(rid, lid, fid, exp):
    return hmac.new(_secret(), f'{rid}\n{lid}\n{fid}\n{int(exp)}'.encode('utf-8'), hashlib.sha256).hexdigest()


def gated(it):
    """The form id that gates this resource, or ''."""
    from features import _collection_pages as cp
    g = it.get('gate') or ''
    return g if g and it.get('link') and g in cp.forms() else ''


def local_rel(link):
    """The site-folder path of a resource's own file (/media/guide.pdf -> media/guide.pdf), or '' for a link elsewhere."""
    link = str(link or '').strip()
    if not link.startswith('/') or link.startswith('//'):
        return ''
    rel = urllib.parse.unquote(link.split('#')[0].split('?')[0]).lstrip('/')
    if not rel or rel.endswith('/') or '..' in rel.split('/') or rel.lower().endswith(('.html', '.htm')):
        return ''
    return rel


ATTR = re.compile(r'''\b(?:href|src|data-src|poster|action|content)\s*=\s*(?:"([^"]*)"|'([^']*)')''', re.I)


def _same_file(value, page_rel, rel, host):
    """Whether an address written on page_rel (a site-folder path) points at the site file rel."""
    v = htmllib.unescape(str(value or '')).strip()
    if not v or v.startswith(('#', 'mailto:', 'tel:', 'data:', 'javascript:')):
        return False
    u = urllib.parse.urlsplit(urllib.parse.urljoin('/' + page_rel.lstrip('/'), v))
    if u.netloc and u.netloc.lower() != host:
        return False
    return urllib.parse.unquote(u.path).lstrip('/') == rel


def linked_from(link, skip_id='', limit=12):
    """Where else the site links to a resource's own file: the pages people made and every other post, resource or
    glossary entry. Gating the file takes it off the published site, so those links would stop working.
    Answers {'places': [{'title', 'url', 'kind', 'status'}], 'total': n}."""
    rel = local_rel(link)
    if not rel:
        return {'places': [], 'total': 0}
    blog = B()
    c = blog.ctx
    host = urllib.parse.urlsplit(blog.absu('/')).netloc.lower()
    places = []
    for p in c.walk(c.SITE, c.PAGE_EXT):
        page = c.rel_of(p)
        text = c.read(p)
        if rel.rsplit('/', 1)[-1].lower() not in urllib.parse.unquote(text).lower():
            continue                                           # quick: the file's name is not on the page at all
        if any(_same_file(m.group(1) if m.group(1) is not None else m.group(2), page, rel, host) for m in ATTR.finditer(text)):
            addr = '/' + re.sub(r'(^|/)index[.]html?$|[.]html?$', '', page).strip('/')     # addresses, never file names
            m = re.search(r'<title[^>]*>(.*?)</title>', text, re.I | re.S)
            places.append({'title': htmllib.unescape(m.group(1)).strip() if m else addr, 'url': addr, 'kind': 'page', 'status': 'published'})
    st = blog.settings()
    names = {'posts': 'post', 'resources': 'resource', 'glossary': 'glossary entry'}
    for coll in ('posts', 'resources', 'glossary'):
        for it in blog.items(coll):
            if it.get('id') == skip_id or it.get('status') == 'deleted':
                continue
            found = coll == 'resources' and local_rel(it.get('link')) == rel and not gated(it)
            # its cover or its picture for social sites is the file
            picture = rel in (local_rel(it.get('cover')), local_rel((it.get('seo') or {}).get('ogImage')))
            found = found or picture
            if not found:
                body = ' '.join(str(it.get(k) or '') for k in ('body', 'definition', 'excerpt'))
                if rel.rsplit('/', 1)[-1].lower() in urllib.parse.unquote(body).lower():
                    page = (blog.url_of(coll, it, st) if it.get('slug') else '/').lstrip('/') + 'index.html'
                    found = any(_same_file(m.group(1) if m.group(1) is not None else m.group(2), page, rel, host)
                                for m in ATTR.finditer(body)) or ('"/' + rel + '"') in body or ('"' + urllib.parse.quote('/' + rel) + '"') in body
            if found:
                places.append({'title': it.get('title') or 'Untitled', 'url': blog.url_of(coll, it, st) if it.get('slug') else '',
                               'kind': names[coll], 'status': it.get('status') or 'draft', 'picture': picture})
    return {'places': places[:limit], 'total': len(places)}


def base(handler):
    """Where the CMS answers the public: the forms endpoint's address when one is set, else the address this request came to."""
    from features import forms
    ep = (forms.conf().get('endpoint') or '').strip().rstrip('/')
    if ep:
        return apppath.below(ep, handler.base_url())
    return handler.public_url()


# ---------------------------------------------------------------- hooks

def form_sent(ctx, form, entry, values, handler):
    """Called by the forms feature after a real (not spam) submission is stored: a signed link when the form gates a resource."""
    rid = (values.get('_resource') or [''])[0]
    if not rid or not ID.match(rid):
        return {}
    blog = B()
    it = blog._items.get('resources', {}).get(rid)
    if not it or it['status'] != 'published' or gated(it) != form['id']:
        return {}
    exp = int(time.time()) + TTL
    q = urllib.parse.urlencode({'r': rid, 'l': entry['id'], 'f': form['id'], 'e': exp, 's': sign(rid, entry['id'], form['id'], exp)})
    typ = blog.RESOURCE_TYPES.get(it.get('type'), 'Resource')
    label = it.get('cta') or ('Download' if typ in ('E-book', 'Template', 'Checklist', 'Report', 'Guide') else 'Open')
    return {'download': f'{base(handler)}{PATH}?{q}', 'downloadLabel': label, 'downloadExpires': exp}


def build(folder, env, ctx):
    """A gated resource's own file is never in a build (published folder, environments, deploys, the media bucket)."""
    root = folder.resolve()
    for it in B().items('resources'):
        rel = local_rel(it.get('link')) if gated(it) else ''
        if not rel:
            continue
        p = (folder / rel).resolve()
        if root in p.parents and p.is_file():
            p.unlink()


# ---------------------------------------------------------------- the link

def _page(handler, status, title, text, back=''):
    body = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="robots" content="noindex"><title>{esc(title)}</title></head>'
            '<body style="font:16px/1.5 system-ui,sans-serif;max-width:36rem;margin:4rem auto;padding:0 1.25rem;color:#222">'
            f'<h1 style="font-size:1.4rem">{esc(title)}</h1><p>{esc(text)}</p>'
            + (f'<p><a href="{esc(back)}">Back to the page</a></p>' if back else '') + '</body></html>')
    return handler.send(body, 'text/html; charset=utf-8', status, headers=[('X-Robots-Tag', 'noindex'), ('Cache-Control', 'no-store')])


def download(handler):
    try:
        return _download(handler)
    except Exception:
        import sys
        import traceback
        sys.stderr.write(f'gated download failed: {traceback.format_exc()}\n')
        return _page(handler, 500, 'The download could not start', 'Please try again in a minute.')


def _download(handler):
    blog = B()
    q = handler.query()
    rid, lid, fid, sig = q.get('r', ''), q.get('l', ''), q.get('f', ''), q.get('s', '')
    try:
        exp = int(q.get('e', ''))
    except ValueError:
        exp = 0
    if not all(ID.match(x) for x in (rid, lid, fid)) or not exp or not re.fullmatch(r'[0-9a-f]{64}', sig) \
            or not hmac.compare_digest(sig, sign(rid, lid, fid, exp)):
        return _page(handler, 403, 'This download link is not valid', 'Fill in the form on the page again to get a new link.')
    it = blog._items.get('resources', {}).get(rid)
    st = blog.settings()
    back = blog.absu(blog.url_of('resources', it, st)) if it and it.get('slug') else ''
    if exp < time.time():
        return _page(handler, 410, 'This download link has expired', 'Links work for 24 hours. Fill in the form on the page again to get a new one.', back)
    if not it or it['status'] != 'published' or gated(it) != fid:
        return _page(handler, 404, 'This download is no longer available', 'It was taken down or changed.', back)
    from features import forms
    key = forms.sub_key(fid, lid)
    lead = blog.ctx.store.get(key)
    if not lead or lead.get('spam'):
        return _page(handler, 403, 'This download link is not valid', 'Fill in the form on the page again to get a new link.', back)
    link = it['link'].strip()
    rel = local_rel(link)
    if rel:
        site = blog.ctx.SITE.resolve()
        p = (site / rel).resolve()
        if site not in p.parents or not p.is_file():
            return _page(handler, 404, 'This download is no longer available', 'The file is missing. Please let the site know.', back)
    elif not re.match(r'^https?://', link, re.I):
        return _page(handler, 404, 'This download is no longer available', 'It was taken down or changed.', back)
    # the download, on the lead
    with blog.lock:
        lead = blog.ctx.store.get(key) or lead
        lead['downloads'] = (lead.get('downloads') or [])[-49:] + [{'resource': rid, 'title': it['title'], 'time': blog.ctx.stamp()}]
        blog.ctx.store.put(key, lead)
    if not rel:
        return handler.redirect(link, headers=[('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex'), ('Referrer-Policy', 'no-referrer')])
    data = p.read_bytes()
    name = p.name
    ascii_name = re.sub(r'[^A-Za-z0-9._-]+', '-', name) or 'download'
    ctype = mimetypes.guess_type(name)[0] or 'application/octet-stream'
    return handler.send(data, ctype, 200, headers=[
        ('Content-Disposition', f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{urllib.parse.quote(name)}'),
        ('Cache-Control', 'private, no-store'), ('X-Robots-Tag', 'noindex'), ('X-Content-Type-Options', 'nosniff'),
        ('Referrer-Policy', 'no-referrer')])


PUBLIC = {('GET', PATH): download}
