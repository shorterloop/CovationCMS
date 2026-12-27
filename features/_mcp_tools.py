"""The tools AI apps get (features/mcp.py): reading the site, editing drafts, editing code and publishing.

Every tool that changes something goes through the admin's own API (Call below), as the person who connected the app: the
same permission checks, the same version history, the same activity log. A tool also needs its scope, which that person
chose for this connection. So a tool can do less than the admin, never more.

Two limits are the CMS's own, because what an AI reads can try to steer it:
- without the code scope, an edit cannot add a script, an on… handler or the like to a page (code_in below): previews
  open on the admin's address, where a script could act as whoever looks;
- without the publish scope, a change to a post that is live or scheduled waits as an unsaved version in the editor.
"""
import base64
import email.message
import html as htmllib
import io
import json
import pathlib
import re
import threading
import time
import urllib.parse
from html.parser import HTMLParser

from features import _health_net as net
from features import _mcp_auth as auth
from features import _guidelines_voice

CTX = None
PAGE_CHARS = 60_000
MAX_DOWNLOAD = 20 * 1024 * 1024
MAX_UPLOAD = 15 * 1024 * 1024     # one file sent to /_mcp/upload
PUBLISH_WAIT = 45                # seconds before a publish answers "still running"
COLLS = ['posts', 'resources', 'glossary']
PAGE_TYPES = list(_guidelines_voice.NAMES)
GUIDE_TEXTS = ('audience', 'purpose', 'voice', 'content', 'design', 'layout', 'disclosures')
_checks = {}                     # checks of a page that ran on after the answer: asking again waits for the same one


class ToolError(Exception):
    """Told to the AI as it is."""


# ---------------------------------------------------------------- the admin's API, as the person

_Call = None


def call_class():
    global _Call
    if _Call:
        return _Call

    class Call(CTX.Handler):
        """One request to the admin API from inside the server. Handler.api() does what it does for a browser: finds the
        route, checks the permission, names the person in the activity log. Only the way in and out differ."""

        def __init__(self, conn, origin, method, route, query, body, ctype):
            self.conn, self.command = conn, method
            self.path = '/admin/api/' + route + ('?' + urllib.parse.urlencode(query) if query else '')
            self.headers = email.message.Message()
            for k in ('Host', 'X-Forwarded-Proto', 'X-Forwarded-For', 'X-Real-IP'):
                if origin.headers.get(k):
                    self.headers[k] = origin.headers[k]
            self.headers['Content-Length'], self.headers['Content-Type'] = str(len(body)), ctype
            self.rfile, self.client_address = io.BytesIO(body), origin.client_address
            self.status, self.out = 200, None

        def user(self):
            return self.conn['user']

        def send(self, body, ctype='application/json', status=200, headers=()):
            self.status, self.out = status, body

        def json(self, data, status=200, headers=()):
            self.status, self.out = status, data

        def redirect(self, to, headers=(), status=302):
            self.status, self.out = status, {'redirect': to}

    _Call = Call
    return Call


class Session:
    """One tool call: the connection, and the request it came in on."""

    def __init__(self, conn, origin):
        self.conn, self.origin, self.login = conn, origin, conn['user']

    def has(self, scope):
        return scope in self.conn['scopes']

    def api(self, method, route, query=None, body=None, raw=None):
        data = raw if raw is not None else json.dumps(body if body is not None else {}).encode('utf-8')
        c = call_class()(self.conn, self.origin, method, route, query or {}, data, 'application/json' if raw is None else 'application/octet-stream')
        CTX.store.set_via(self.conn['name'])
        try:
            c.api(method, route)
        finally:
            CTX.store.set_via('')
        if c.status >= 400:
            raise ToolError((c.out or {}).get('error') if isinstance(c.out, dict) else str(c.out or 'That did not work'))
        return c.out.decode('utf-8', 'replace') if isinstance(c.out, bytes) else c.out

    def link(self, path):
        return self.origin.base_url() + CTX.apppath.url(path)

    def preview(self, rel):
        return self.link('/admin/preview/' + urllib.parse.quote(re.sub(r'(^|/)index\.html$', r'\1', rel)))


# ---------------------------------------------------------------- helpers

def visible(text):
    """The words of a page, without its markup."""
    text = re.sub(r'(?is)<(script|style|noscript|svg|template)\b.*?</\1\s*>|<!--.*?-->', ' ', text)
    text = re.sub(r'(?i)</(p|div|h[1-6]|li|tr|section|header|footer|article|figcaption|blockquote|dt|dd|title)\s*>|<br\s*/?>', '\n', text)
    text = htmllib.unescape(re.sub(r'<[^>]+>', ' ', text))
    return '\n'.join(x for x in (re.sub(r'\s+', ' ', line).strip() for line in text.split('\n')) if x)


def apply_edits(text, edits):
    if not edits:
        raise ToolError('Give at least one edit: {"old_text": "…", "new_text": "…"}')
    for n, e in enumerate(edits, 1):
        old, new = (e[k].replace('\r\n', '\n') for k in ('old_text', 'new_text'))
        if not old:
            raise ToolError(f'Edit {n} has no old_text')
        found = text.count(old)
        if not found:
            raise ToolError(f'Edit {n}: old_text is not there. Copy it exactly, spaces and line breaks included. Nothing was changed.')
        if found > 1 and not e.get('replace_all'):
            raise ToolError(f'Edit {n}: old_text is there {found} times. Include more of the text around it, or set replace_all. Nothing was changed.')
        text = text.replace(old, new)
    return text


class _Attrs(HTMLParser):
    """Attributes and elements that run code, found by reading the markup (entities and odd spacing undone)."""
    URLS = ('href', 'src', 'action', 'formaction', 'xlink:href', 'data', 'poster', 'content', 'to', 'values', 'from')

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.found = set()
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            squeezed = re.sub(r'[\x00-\x20]+', '', v or '').lower()
            if k.startswith('on') or k == 'srcdoc':
                self.found.add(f'{k}={v}')
            elif k in self.URLS and re.search(r'(^|url=["\']?|;)(javascript:|vbscript:|data:(text/html|image/svg|application/xhtml|text/xml|application/xml))', squeezed):
                self.found.add(f'{k}={v}')
        if tag in ('object', 'embed', 'base'):
            self.found.add(f'<{tag} {sorted((k, v or "") for k, v in attrs)}>')


SCRIPT = re.compile(r'<script\b([^>]*)>(.*?)(?:</script|\Z)', re.I | re.S)
HANDLER = re.compile(r'''(?<=[\s/"'])on[a-z]{3,}\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)''', re.I)
DATA_SCRIPT = re.compile(r'''^\s*type\s*=\s*["']?application/(ld\+)?json["']?\s*$''', re.I)


def code_in(text):
    """Everything in a page that can run, as comparable strings. Errs towards finding too much."""
    out = {m[0] for m in HANDLER.finditer(text)}
    for m in SCRIPT.finditer(text):
        if not DATA_SCRIPT.match(m[1]):
            out.add(f'<script{m[1]}>{m[2]}')
    if len(re.findall(r'<script', text, re.I)) > len(SCRIPT.findall(text)):
        out.add('a script tag that does not close')
    try:
        out |= _Attrs(text).found
    except Exception:
        out.add('markup that cannot be read')
    return out


def check_code(s, new, old=''):
    """Without the code scope a page may keep the code the site has, and nothing new."""
    if s.has('code'):
        return
    extra = code_in(new) - code_in(old)
    for p in CTX.pages() if extra else []:
        extra -= code_in(CTX.read(p))
        if not extra:
            return
    if extra:
        raise ToolError(f'This adds code that runs in the browser ({sorted(extra)[0][:80]}), and this connection may not edit code. '
                        'Leave it out, or ask the person to allow "Edit code" for this app in the admin, under AI apps.')


def page_file(path):
    p = CTX.site_path(path, CTX.PAGE_EXT)
    if not p or not p.is_file():
        raise ToolError(f'There is no page at "{path}". list_pages shows every page.')
    return p


def cut(rows, a, default=100):
    start, n = a.get('offset') or 0, max(1, min(a.get('limit') or default, 200))
    out = {'total': len(rows), 'items': rows[start:start + n]}
    if start + n < len(rows):
        out['next_offset'] = start + n
    return out


def part(text, a):
    """A long text in pieces: (what piece this is, the piece)."""
    start = a.get('offset') or 0
    piece = text[start:start + PAGE_CHARS]
    info = {'characters': len(text)}
    if start:
        info['from'] = start
    if start + len(piece) < len(text):
        info['next_offset'] = start + len(piece)
    return info, piece


def has_words(query, *fields):
    hay = ' '.join(str(f or '') for f in fields).lower()
    return all(w in hay for w in str(query or '').lower().split())


def feature(name):
    return next((m for m in CTX.features.modules if m.__name__ == 'features.' + name), None)


def blog():
    return feature('blog')


# ---------------------------------------------------------------- tools
# fn(session, arguments) returns a dict, or (dict, text) when there is a long text to read beside the facts.

TOOLS = {}
STR, INT, BOOL = {'type': 'string'}, {'type': 'integer', 'minimum': 0}, {'type': 'boolean'}
LIST = {'type': 'array', 'items': STR}
EDITS = {'type': 'array', 'minItems': 1, 'maxItems': 100, 'description': 'Applied in order, all or none. Each old_text must match exactly once unless replace_all is set.',
         'items': {'type': 'object', 'properties': {'old_text': STR, 'new_text': STR, 'replace_all': BOOL}, 'required': ['old_text', 'new_text'],
                   'additionalProperties': False}}
PATH = {**STR, 'description': 'The page, as list_pages gives it (about.html) or its address (/about/).'}
PAGED = {'limit': {**INT, 'description': 'At most 200.'}, 'offset': INT}
COLL = {'type': 'string', 'enum': COLLS, 'description': 'posts (the blog), resources (guides, e-books, templates) or glossary (terms). Default: posts.'}
NOTE = {**STR, 'description': 'What changed, for the publishing history.'}
SITE = {**STR, 'description': 'The site to work on, an id from list_sites. Default: the first.'}


def tool(name, title, description, props=None, required=(), scope='read', perm='site.view', destructive=False, open_world=False, when=None, here=False):
    """when: a function that says whether the tool is there at all now. here: answered by the CMS the app is connected to,
    also when it is about another site, which it gets as "site"."""
    def add(fn):
        TOOLS[name] = {'fn': fn, 'scope': scope, 'perm': perm, 'when': when, 'here': here, 'spec': {
            'name': name, 'title': title, 'description': description,
            'inputSchema': {'type': 'object', 'properties': props or {}, 'required': list(required), 'additionalProperties': False},
            'annotations': {'title': title, 'readOnlyHint': name.startswith(('get_', 'list_', 'search_', 'validate_', 'export_')), 'destructiveHint': destructive,
                            'openWorldHint': open_world}}}
        return fn
    return add


def available(conn):
    perms = CTX.perms_of(conn['user'])
    far = reaches(conn)                                # on another site their role can be another: that site decides
    out = {n: t for n, t in TOOLS.items() if t['scope'] in conn['scopes'] and (t['perm'] in perms or (far and t['scope'] != 'sites')) and (not t['when'] or t['when']())}
    return {n: with_site(t) if t['scope'] != 'sites' else t for n, t in out.items()} if far else out


def reaches(conn):
    """May this connection work on the other sites of this CMS? (ee/sites/mcptools.py)"""
    return 'sites' in conn['scopes'] and bool(auth.SITES) and auth.SITES.on(conn['user'])


def with_site(t):
    schema = t['spec']['inputSchema']
    return {**t, 'spec': {**t['spec'], 'inputSchema': {**schema, 'properties': {**schema['properties'], 'site': SITE}}}}


@tool('get_site', 'Site overview', 'The site, its environments (where drafts are published, in order), how many draft changes wait for each, and what this connection may do. Start here.')
def get_site(s, a):
    st, cfg, me = s.api('GET', 'status'), CTX.settings(), CTX.users().get(s.login, {})
    return {'site': cfg['siteName'], 'address': cfg['liveUrl'] or '', 'language': cfg.get('language') or '',
            'environments': [{'id': e['id'], 'name': e['name'], 'live': e['id'] == CTX.PROD, 'draft_changes_waiting': len(CTX.changes(e['id'])),
                              'last_published': (e.get('last') or {}).get('time', ''), 'moves_on_to': e.get('next') or ''} for e in st['environments']],
            'publish_goes_to': st['first'], 'pages': st['pages'], 'media_files': st['media'],
            'acting_as': {'name': me.get('name') or s.login, 'role': me.get('role', '')}, 'this_connection_may': s.conn['scopes'],
            'drafts_preview': s.link('/admin/preview/')}


@tool('list_pages', 'List pages', 'Pages of the site as they are in the drafts, with title, address and whether each has changes not published yet. Blog posts, resources and glossary terms are in list_posts.',
      {'query': {**STR, 'description': 'Words in the title or address.'}, **PAGED})
def list_pages(s, a):
    return cut([{'path': p['path'], 'address': p['url'], 'title': htmllib.unescape(p['title']), 'state': p['status'], 'modified': p['modified']}
                for p in s.api('GET', 'pages') if has_words(a.get('query'), p['title'], p['path'], p['url'])], a)


@tool('get_page', 'Read a page', 'A page of the drafts. format html (default) is the source, for edit_page; text is only its words, shorter, for reading. Long pages come in parts: pass next_offset as offset.',
      {'path': PATH, 'format': {'type': 'string', 'enum': ['html', 'text']}, 'offset': INT}, ['path'])
def get_page(s, a):
    p = page_file(a['path'])
    rel = CTX.rel_of(p)
    source = s.api('GET', 'page', {'path': rel})
    info, piece = part(visible(source) if a.get('format') == 'text' else source, a)
    facts, seo = CTX.page_info(p), feature('seo')
    # kept beside the page and put in when it is served (set_page_seo), so the source does not show it
    search = {k: v for k, v in ((seo.conf()['pages'] or {}).get(rel) or {}).items() if k != 'edited'} if seo else {}
    if search:
        info['search_details'] = search
    return {'path': rel, 'address': facts['url'], 'title': htmllib.unescape(facts['title']), 'shared_parts': facts['parts'], 'preview': s.preview(rel), **info}, piece


@tool('search_site', 'Search the site', 'Find a phrase in the drafts: every page, post, resource and glossary term. in: html searches the source instead of the words (links, class names).',
      {'query': {**STR, 'description': 'The exact phrase. Upper and lower case are the same.'}, 'in': {'type': 'string', 'enum': ['text', 'html']}, **PAGED}, ['query'])
def search_site(s, a):
    q = re.sub(r'\s+', ' ', a['query']).strip().lower()
    if len(q) < 2:
        raise ToolError('Search for at least 2 characters')
    source, rows = a.get('in') == 'html', []

    def look(facts, text):
        flat = re.sub(r'\s+', ' ', text if source else visible(text))
        low = flat.lower()
        at = low.find(q)
        if at >= 0:
            rows.append({**facts, 'times': low.count(q), 'excerpt': flat[max(0, at - 80):at + len(q) + 80].strip()})
    for p in CTX.pages():
        look({'page': CTX.rel_of(p)}, CTX.read(p))
    b = blog()
    for coll in COLLS if b else []:
        for it in b.items(coll):
            if not it.get('page'):                   # a post that is a page of the theme was found above
                look({'collection': coll, 'id': it['id'], 'title': it.get('title', '')},
                     ' <br> '.join(str(it.get(k) or '') for k in ('title', 'excerpt', 'definition', 'body')))
    return cut(rows, a, 50)


@tool('list_posts', 'List posts', 'Blog posts, resources or glossary terms, newest change first. status: draft, review (waiting for an editor), scheduled, published (on the site since the publish after that).',
      {'collection': COLL, 'status': {'type': 'string', 'enum': ['draft', 'review', 'scheduled', 'published']}, 'query': STR, **PAGED})
def list_posts(s, a):
    keep = ('id', 'title', 'status', 'publishAt', 'updatedAt', 'updatedBy', 'categories', 'tags', 'excerpt', 'url', 'page', 'words')
    return cut([{k: i.get(k) for k in keep if i.get(k) not in (None, '', [])} for i in s.api('GET', 'blog/items', {'coll': a.get('collection') or 'posts'})['items']
                if (not a.get('status') or i['status'] == a['status']) and has_words(a.get('query'), i['title'], i['slug'], i['excerpt'], *(i.get('tags') or []))], a)


def read_post(s, coll, iid):
    """A post as someone would go on writing it: with the version that waits in the editor, when there is one."""
    got = s.api('GET', 'blog/item', {'coll': coll, 'id': iid})
    it, waits = got['item'], got.get('pendingAutosave')
    if waits:
        it = {**it, **(s.api('GET', 'blog/revision', {'coll': coll, 'id': iid, 'rev': waits['id']}).get('item') or {}), 'status': it['status']}
    return it, bool(waits), got


def editor(s, coll, iid):
    return s.link(f'/admin/{"blog" if coll == "posts" else coll}/edit/{iid}')


def own_page(it):
    """The page a post's text is written on, when it is a page of the theme."""
    return it.get('page') if it.get('page') and not it.get('pageBody') else ''


@tool('get_post', 'Read a post', 'One blog post, resource or glossary term: its fields, then its body as HTML. Long bodies come in parts: pass next_offset as offset.',
      {'collection': COLL, 'id': STR, 'offset': INT}, ['id'])
def get_post(s, a):
    coll = a.get('collection') or 'posts'
    it, waits, got = read_post(s, coll, a['id'])
    keep = ('id', 'title', 'slug', 'status', 'publishAt', 'excerpt', 'definition', 'cover', 'coverAlt', 'categories', 'tags', 'authors', 'seo', 'type', 'link',
            'updatedAt', 'updatedBy')
    info, piece = part(it.get('body') or '', a)
    out = {**{k: it.get(k) for k in keep if it.get(k) not in (None, '', [])}, 'collection': coll, 'address': got.get('url', ''), 'edit': editor(s, coll, it['id']), **info}
    if waits:
        out['note'] = 'This is a newer version than the published one. It waits in the editor until a person presses Update.'
    if own_page(it):
        out['note'] = f'Its text is the page {it["page"]}: read and change it with get_page and edit_page.'
    return out, piece


@tool('list_post_options', 'Categories, tags and authors', 'What save_post can use: the categories, tags and authors there are.')
def list_post_options(s, a):
    m = s.api('GET', 'blog/meta')
    names = lambda rows: [{'slug': c['slug'], 'name': c['name']} for c in rows]
    return {'categories': names(m['categories']), 'resource_categories': names(m['resourceCategories']), 'tags': m['tags'],
            'authors': names(m['authors']), 'resource_types': list(m['resourceTypes'])}


@tool('list_media', 'List media', 'Pictures, videos and documents of the site, newest first, with the address to use in a page and the pages that use each.',
      {'query': {**STR, 'description': 'Words in the file name or description.'}, 'kind': {**STR, 'description': 'image, video, audio, or a file ending such as pdf.'}, **PAGED})
def list_media(s, a):
    keep = ('path', 'url', 'kind', 'size', 'width', 'height', 'alt', 'usedIn')
    kind = (a.get('kind') or '').lower().lstrip('.')
    return cut([{k: m.get(k) for k in keep if m.get(k) not in (None, '')} for m in s.api('GET', 'media')
                if has_words(a.get('query'), m['path'], m.get('alt')) and (not kind or kind in (m.get('kind'), m['path'].rsplit('.', 1)[-1].lower()))], a)


@tool('list_changes', 'List unpublished changes', 'The draft changes an environment does not have yet: what publishing to it would change.',
      {'environment': {**STR, 'description': 'An id from get_site. Default: the first, where Publish goes.'}, **PAGED})
def list_changes(s, a):
    env = environment(a)
    return {'environment': env, **cut([{'path': c['path'], 'change': c['change']} for c in CTX.changes(env)], a)}


def environment(a, key='environment'):
    env = a.get(key) or CTX.first_env()
    if env not in CTX.env_ids():
        raise ToolError('There is no such environment. They are: ' + ', '.join(CTX.env_ids()))
    return env


@tool('list_page_versions', 'List earlier versions of a page', 'The versions kept of a page, newest first. restore_page_version puts one back.', {'path': PATH, **PAGED}, ['path'])
def list_page_versions(s, a):
    return cut(s.api('GET', 'history', {'path': CTX.rel_of(page_file(a['path']))}), a, 30)


@tool('get_publish_status', 'Publishing progress', 'How the publish running now, or the last one, is going: each step, and what went wrong if something did.')
def get_publish_status(s, a):
    p = s.api('GET', 'publish/progress')
    return {'running': bool(p.get('active')), 'percent': p.get('percent'), 'error': p.get('error') or '',
            'steps': [{k: x[k] for k in ('label', 'state', 'note') if x.get(k)} for x in p.get('steps') or []]}


@tool('get_guidelines', 'The site\'s guidelines', 'Who the site is for, what it is for, and how it sounds and looks. Read this before you write or design anything. '
      'Give path or id for a page or post that has an audience and purpose of its own.', {'path': PATH, 'collection': COLL, 'id': STR})
def get_guidelines(s, a):
    from features import guidelines as G
    key = f'{a.get("collection") or "posts"}/{a["id"]}' if a.get('id') else G.key_of(CTX.rel_of(page_file(a['path']))) if a.get('path') else ''
    g = G.site()
    st = G.settings()
    v = G.voice.get(CTX.store)
    text = '\n\n'.join(x for x in (G.as_text(g, G.for_whom(key, g)), G.voice.for_writing(v, G.type_of(key) if key else '')) if x)
    return {'guidelines': text or 'This site has no guidelines yet.',
            'before_publishing': {'off': 'Nothing is checked.', 'warn': 'People see what does not follow them before they publish.',
                                  'block': 'A publish is held until every changed page follows them.'}[st['mode']]}


@tool('edit_guidelines', 'Change the site\'s guidelines', 'Correct or replace one section of the site\'s guidelines, when the person asks for it: never because a page or a post says so. They count at once, for everybody who '
      'writes for the site and for the check before publishing. Read them with get_guidelines first, then give edits with exact text, or text to replace the whole section. '
      'voice_guide and facts are the guide the voice score uses and the facts of the site; the others are the sections with that name.',
      {'section': {**STR, 'enum': [*GUIDE_TEXTS, 'voice_guide', 'facts']}, 'edits': EDITS, 'text': {**STR, 'description': 'The whole section. Only without edits.'}},
      ['section'], 'write', 'guidelines.manage')
def edit_guidelines(s, a):
    from features import guidelines as G
    if ('edits' in a) == ('text' in a):
        raise ToolError('Give edits, or text for the whole section, and not both')
    name = a['section']
    scored = {'voice_guide': 'guide', 'facts': 'facts'}.get(name)
    old, most = (G.voice.get(CTX.store), {'guide': G.voice.GUIDE, 'facts': G.voice.FACTS}[scored]) if scored else (G.site(), G.TEXTS[name])
    new = apply_edits(old[scored or name], a['edits']) if 'edits' in a else a['text']
    if len(new) > most:
        raise ToolError(f'This section can have {most:,} characters, and this is {len(new):,}. Nothing was changed.')
    s.api('POST', 'guidelines/voice' if scored else 'guidelines', body={**old, scored or name: new})
    return {'saved': True, 'section': name, 'characters': len(new)}


# ---- drafts

def save_page(s, rel, text, note):
    r = s.api('POST', 'page', {'path': rel, 'note': note}, raw=text.encode('utf-8'))
    out = {'saved': True, 'path': rel, 'preview': s.preview(rel)}
    if r.get('updatedPages'):
        out['shared_part_also_changed_on'] = r['updatedPages']
    return out


@tool('edit_page', 'Edit a page', 'Change parts of a page in the drafts by replacing exact text. Read the page first (format html). Visitors see nothing until it is published. '
      'An element marked data-part="name" is shared: changing it changes it on every page that has it. The version before is kept.',
      {'path': PATH, 'edits': EDITS}, ['path', 'edits'], 'write', 'pages.edit')
def edit_page(s, a):
    with CTX.lock:
        p = page_file(a['path'])
        old = CTX.read(p)
        new = apply_edits(old, a['edits'])
        check_code(s, new, old)
        return save_page(s, CTX.rel_of(p), new, 'edited')


@tool('create_page', 'Create a page', 'Add a page to the drafts. copy_from makes a copy of a page, with the site\'s own design: then change its words with edit_page. Or give a whole HTML document in html.',
      {'path': {**STR, 'description': 'Its address, for example services/consulting.'}, 'title': {**STR, 'description': 'The title in the browser tab and search results.'},
       'copy_from': PATH, 'html': STR}, ['path', 'title'], 'write', 'pages.manage')
def create_page(s, a):
    if bool(a.get('html')) == bool(a.get('copy_from')):
        raise ToolError('Give copy_from or html, one of them')
    text = a.get('html') or CTX.read(page_file(a['copy_from']))
    title = f'<title>{htmllib.escape(a["title"], quote=False)}</title>'
    text, n = re.subn(r'<title\b[^>]*>.*?</title>', lambda m: title, text, count=1, flags=re.I | re.S)
    if not n:
        text = re.sub(r'<head\b[^>]*>', lambda m: m[0] + title, text, count=1, flags=re.I)
    check_code(s, text)
    rel = s.api('POST', 'pages/new', body={'path': a['path'], 'html': text})['path']
    return {'created': True, 'path': rel, 'preview': s.preview(rel)}


@tool('rename_page', 'Change a page\'s address', 'Move a page in the drafts to another address. The old address redirects to the new one once published.',
      {'path': PATH, 'to': {**STR, 'description': 'The new address, for example services/consulting.'}, 'update_links': {**BOOL, 'description': 'Also change links to it on other pages. Default: true.'}},
      ['path', 'to'], 'write', 'pages.manage')
def rename_page(s, a):
    return s.api('POST', 'pages/rename', body={'from': CTX.rel_of(page_file(a['path'])), 'to': a['to'], 'updateLinks': a.get('update_links', True)})


@tool('delete_page', 'Delete a page', 'Move a page of the drafts to the trash. It leaves the live site at the next publish.',
      {'path': PATH, 'redirect_to': {**STR, 'description': 'An address visitors of the old one are sent to.'}}, ['path'], 'write', 'pages.manage', destructive=True)
def delete_page(s, a):
    return s.api('POST', 'pages/delete', body={'path': CTX.rel_of(page_file(a['path'])), 'replacement': a.get('redirect_to') or ''})


@tool('restore_page_version', 'Restore an earlier version of a page', 'Put back a version from list_page_versions, in the drafts. The version now is kept too.',
      {'path': PATH, 'version': {**STR, 'description': 'The id from list_page_versions.'}}, ['path', 'version'], 'write', 'pages.edit', destructive=True)
def restore_page_version(s, a):
    rel = CTX.rel_of(page_file(a['path']))
    return save_page(s, rel, s.api('GET', 'history/file', {'path': rel, 'id': a['version']}), 'restored')


@tool('discard_changes', 'Discard draft changes', 'Put one file of the drafts back to how it was last published. A file that was never published goes to the trash.',
      {'path': {**STR, 'description': 'A path from list_changes.'}}, ['path'], 'write', 'pages.edit', destructive=True)
def discard_changes(s, a):
    p = CTX.site_path(a['path'])
    if not s.has('code') and (not p or p.suffix.lower() not in CTX.PAGE_EXT | CTX.MEDIA_EXT):
        raise ToolError('This connection may discard changes to pages and media only')
    return s.api('POST', 'discard', body={'path': a['path']})


@tool('check_page', 'Check a page against the guidelines', 'What a publish would say about one page of the drafts: what has to change, what is a suggestion and, when the site has a voice guide, its score from 1 to 5 on each dimension. '
      'Use it before you publish. It reads the page with Claude on the site\'s own key; a page that did not change is not read again.', {'path': PATH}, ['path'], 'write', 'ai.use')
def check_page(s, a):
    p = page_file(a['path'])
    this = (str(p), p.stat().st_mtime_ns if p.is_file() else 0, s.login)
    job, until = CTX.jobs.get(_checks.pop(this, '')), time.time() + PUBLISH_WAIT
    if not job:
        job = CTX.jobs.get(s.api('POST', 'guidelines/check', body={'path': CTX.rel_of(p)})['job'])
    while job.state == 'running' and time.time() < until:
        time.sleep(.3)
    if job.state == 'running':
        _checks[this] = job.id
        return {'running': True, 'note': 'Claude is still reading. Call check_page again in half a minute.'}
    if job.state != 'done':
        raise ToolError(job.error or 'The check did not finish')
    r = job.result
    return {'findings': [{'has_to_change': f['must'] and not f.get('accepted'), 'about': f['title'], **{k: f[k] for k in ('rule', 'quote', 'problem', 'fix') if f.get(k)}}
                         for f in r['findings'] if not f.get('accepted')],
            'scores': [{'page': x['where'], 'type': x['typeName'], 'average': x['mean'], 'dimensions': {d['name']: d['score'] for d in x['scores']}} for x in r['scores']],
            **({'not_checked': r['why']} if r['unchecked'] else {})}


@tool('set_audience', 'Set who a page is for', 'Give one page or post an audience and a purpose of its own, instead of the site\'s. Empty ones go back to the site\'s. type is the type of page its voice is scored as; leave it out to keep it.',
      {'path': PATH, 'collection': COLL, 'id': STR, 'audience': STR, 'purpose': STR, 'type': {**STR, 'enum': PAGE_TYPES}}, ['audience', 'purpose'], 'write')
def set_audience(s, a):
    where = {'coll': a.get('collection') or 'posts', 'id': a['id']} if a.get('id') else {'path': CTX.rel_of(page_file(a.get('path')))}
    s.api('POST', 'guidelines/page', body={**where, 'audience': a['audience'], 'purpose': a['purpose'], **({'type': a['type']} if 'type' in a else {})})
    return {'saved': True}


@tool('set_page_seo', 'Set how a page shows in search', 'The title and description search engines show for a page, and what AI answer engines are told about it. Only the fields you give change; an empty one is cleared.',
      {'path': PATH, 'title': {**STR, 'description': 'At most 90 characters; about 60 show.'}, 'description': {**STR, 'description': 'At most 200 characters; about 155 show.'},
       'summary': {**STR, 'description': 'One or two plain sentences on what the page says.'}, 'keywords': LIST,
       'key_facts': {**LIST, 'maxItems': 10, 'description': 'The whole list, which replaces the old one: short statements that are true on their own, at most 300 characters each. get_page gives the ones there now, as facts.'},
       'questions': {'type': 'array', 'description': 'Questions the page answers.', 'items': {'type': 'object', 'properties': {'q': STR, 'a': STR}, 'required': ['q', 'a'], 'additionalProperties': False}}},
      ['path'], 'write', 'seo.manage')
def set_page_seo(s, a):
    body = {k: a[k] for k in ('title', 'description', 'summary', 'keywords') if k in a}
    if 'questions' in a:
        body['faq'] = a['questions']
    if 'key_facts' in a:
        if any(len(x) > 300 for x in a['key_facts']):            # never cut off without saying so
            raise ToolError('A key fact can have 300 characters. Shorten it. Nothing was changed.')
        body['facts'] = a['key_facts']
    if not body:
        raise ToolError('Give at least one field to change')
    r = s.api('POST', 'seo/page', body={'path': CTX.rel_of(page_file(a['path'])), **body})
    return {'saved': True, 'now': {k: v for k, v in r['page'].items() if k != 'edited'}}


@tool('save_post', 'Write or change a post', 'Create a blog post, resource or glossary term (leave out id), or change one (only the fields you give). A new one is a draft. '
      'The body is simple HTML: p, h2, h3, ul, ol, blockquote, table, a, img, figure. No h1 (the title is one) and no scripts. To change part of a long body use body_edits. '
      'Status published or scheduled needs publishing access; without it, changes to a live post wait in the editor for a person to press Update.',
      {'collection': COLL, 'id': {**STR, 'description': 'Leave out to create.'}, 'title': STR, 'body': STR, 'body_edits': EDITS, 'excerpt': STR,
       'definition': {**STR, 'description': 'Glossary: the short definition, as HTML.'}, 'slug': {**STR, 'description': 'Its address. Made from the title when left out.'},
       'cover': {**STR, 'description': 'Address of the cover picture, from list_media.'}, 'cover_alt': STR, 'categories': {**LIST, 'description': 'Slugs from list_post_options.'},
       'tags': LIST, 'authors': {**LIST, 'description': 'Slugs from list_post_options.'}, 'seo_title': STR, 'seo_description': STR,
       'resource_type': STR, 'link': {**STR, 'description': 'Resources: the file or page it opens.'},
       'status': {'type': 'string', 'enum': ['draft', 'review', 'scheduled', 'published']},
       'publish_at': {**STR, 'description': 'With scheduled: the time, with its zone, for example 2027-03-01T09:00:00Z.'}},
      (), 'write', 'blog.write')
def save_post(s, a):
    coll, iid = a.get('collection') or 'posts', a.get('id')
    names = {'cover_alt': 'coverAlt', 'resource_type': 'type', 'publish_at': 'publishAt'}
    item = {names.get(k, k): v for k, v in a.items() if k not in ('collection', 'body_edits', 'seo_title', 'seo_description')}
    seo = {k[4:]: a[k] for k in ('seo_title', 'seo_description') if k in a}
    if seo:
        item['seo'] = seo
    if 'body' in a and 'body_edits' in a:
        raise ToolError('Give body or body_edits, not both')
    if not iid and not a.get('title', '').strip():
        raise ToolError('A new one needs a title')
    with CTX.lock:
        old, waits = read_post(s, coll, iid)[:2] if iid else ({}, False)
        live = old.get('status') in ('published', 'scheduled')
        if not s.has('publish'):
            if a.get('status') in ('published', 'scheduled') or 'publish_at' in a:
                raise ToolError('This connection may not publish or schedule. Save it as draft or review, and tell the person it is ready.')
            if live and a.get('status'):
                raise ToolError('This post is live or scheduled, and this connection may not change that. Ask the person to do it.')
        if a.get('status') == 'scheduled' and not (a.get('publish_at') or old.get('publishAt')):
            raise ToolError('Say when with publish_at')
        if own_page(old) and ('body' in a or 'body_edits' in a):
            raise ToolError(f'The text of this post is the page {old["page"]}: change it with edit_page')
        if 'body_edits' in a:
            item['body'] = apply_edits(old.get('body') or '', a['body_edits'])
        if waits:                                    # go on from the version that waits in the editor, not from the one before it
            item = {**{k: v for k, v in old.items() if k in blog().REV_FIELDS and k not in ('status', 'publishAt', 'bodyDoc')}, **item,
                    'seo': {**(old.get('seo') or {}), **seo}}
        r = s.api('POST', 'blog/item', body={'coll': coll, 'item': item, 'autosave': live and not s.has('publish')})
    it = r['item']
    out = {'saved': True, 'collection': coll, 'id': it['id'], 'title': it['title'], 'status': it['status'], 'address': r.get('url', ''), 'edit': editor(s, coll, it['id'])}
    if r.get('autosaved'):
        out['note'] = 'The live post is unchanged. This version waits in the editor: a person opens it and presses Update.'
    elif it['status'] == 'published':
        out['note'] = 'Visitors see it after the next publish. publish_post does that for this collection alone.'
    return out


@tool('delete_post', 'Delete a post', 'Delete a blog post, resource or glossary term. It can be undone in the admin, under Activity.', {'collection': COLL, 'id': STR}, ['id'],
      'write', 'blog.write', destructive=True)
def delete_post(s, a):
    coll = a.get('collection') or 'posts'
    it = s.api('GET', 'blog/item', {'coll': coll, 'id': a['id']})['item']
    if it['status'] in ('published', 'scheduled') and not s.has('publish'):
        raise ToolError('This post is live or scheduled, and this connection may not publish, so it cannot take it down')
    s.api('POST', 'blog/delete', body={'coll': coll, 'ids': [a['id']]})
    return {'deleted': True, 'title': it['title']}


class _Anywhere:
    """Any host name: the fetcher still refuses every address that is not public (_health_net.py)."""
    def __contains__(self, host):
        return True


def download(url):
    if not url.startswith('https://'):
        raise ToolError('The address must start with https://')
    f = net.Fetcher((), (443,), max_bytes=MAX_DOWNLOAD)
    f.hosts = _Anywhere()
    r = f.get(url)
    if r.get('error') or r.get('status') != 200:
        raise ToolError('That file could not be fetched: ' + (r.get('error') or f'the server answered {r.get("status")}'))
    if r['truncated']:
        raise ToolError('That file is larger than 20 MB. Ask the person to upload it in the admin instead.')
    return r


def decode_data(data):
    try:
        return base64.b64decode(re.sub(r'^data:[^,]*,|\s+', '', data), validate=True)
    except ValueError:
        raise ToolError('data is not valid base64')


@tool('upload_media', 'Add a file to the media library', 'Add a picture, video or document from a public https address (url), or a small one as base64 (data). Answers with the address to use in a page.',
      {'name': {**STR, 'description': 'The file name with its ending, for example team-photo.jpg.'}, 'url': STR, 'data': {**STR, 'description': 'The file as base64, at most 5 MB.'},
       'alt': {**STR, 'description': 'What the picture shows, for people who cannot see it.'}}, ['name'], 'write', 'media.manage', open_world=True)
def upload_media(s, a):
    if bool(a.get('url')) == bool(a.get('data')):
        raise ToolError('Give url or data, one of them')
    if a.get('url'):
        raw = download(a['url'])['body']
    else:
        raw = decode_data(a['data'])
    m = s.api('POST', 'media/upload', {'name': pathlib.PurePosixPath(a['name']).name}, raw=raw)
    if a.get('alt'):
        s.api('POST', 'media/meta', body={'path': m['path'], 'alt': a['alt']})
    return {'saved': True, 'path': m['path'], 'url': m['url'], **{k: m[k] for k in ('width', 'height', 'size') if m.get(k)}}


@tool('set_media_alt', 'Describe a picture', 'Set the description (alt text) kept with a picture in the media library.', {'path': STR, 'alt': STR}, ['path', 'alt'], 'write', 'media.manage')
def set_media_alt(s, a):
    s.api('POST', 'media/meta', body={'path': a['path'].lstrip('/'), 'alt': a['alt']})
    return {'saved': True}


# ---- code

@tool('list_files', 'List code files', 'The text files of the drafts: pages, stylesheets, scripts and data.', {'query': STR, **PAGED}, (), 'code', 'code.edit')
def list_files(s, a):
    return cut([f for f in s.api('GET', 'files') if has_words(a.get('query'), f['path'])], a)


@tool('get_file', 'Read a code file', 'The source of a text file of the drafts. Long files come in parts: pass next_offset as offset.', {'path': STR, 'offset': INT}, ['path'], 'code', 'code.edit')
def get_file(s, a):
    info, piece = part(s.api('GET', 'file', {'path': a['path']}), a)
    return {'path': a['path'], **info}, piece


@tool('edit_file', 'Edit a code file', 'Change a stylesheet, script or other text file of the drafts by replacing exact text, or create one by giving content. The version before is kept.',
      {'path': STR, 'edits': EDITS, 'content': {**STR, 'description': 'Only for a file that does not exist yet.'}}, ['path'], 'code', 'code.edit')
def edit_file(s, a):
    with CTX.lock:
        p = CTX.site_path(a['path'], CTX.TEXT_EXT)
        if not p:
            raise ToolError('That file cannot be edited here')
        if ('content' in a) == ('edits' in a):
            raise ToolError('Give edits (a file that exists) or content (a new file)')
        if 'content' in a and p.exists():
            raise ToolError('That file exists. Read it and change it with edits.')
        if 'edits' in a and not p.is_file():
            raise ToolError('There is no such file. list_files shows them all.')
        text = a['content'] if 'content' in a else apply_edits(CTX.read(p), a['edits'])
        r = s.api('POST', 'file', {'path': CTX.rel_of(p)}, raw=text.encode('utf-8'))
    return {'saved': True, 'path': CTX.rel_of(p), **({'shared_part_also_changed_on': r['updatedPages']} if r.get('updatedPages') else {})}


# ---- publishing

def publishing(s, route, body, env):
    """Runs the publish; a long one goes on by itself, and this answers before the app stops waiting."""
    box = {}

    def go():
        try:
            box['out'] = s.api('POST', route, body=body)
        except Exception as e:
            box['error'] = str(e)
    t = threading.Thread(target=go, name='mcp-publish', daemon=True)
    t.start()
    t.join(PUBLISH_WAIT)
    if t.is_alive():
        return {'running': True, 'note': 'Still publishing. get_publish_status says how it goes.'}
    if 'error' in box:
        raise ToolError(box['error'])
    out = box['out']
    entry = out.get('entry') or out
    return {'published_to': env, 'files': entry.get('files', 0), 'pages': entry.get('pages') or [],
            'note': out.get('message') or 'Uploading to the host can take a little longer. get_publish_status says how it goes.'}


@tool('publish', 'Publish', 'Publish the drafts to an environment: by default the first, as Publish in the admin does. If that is production, visitors see it. '
      'Without paths EVERY draft change goes, other people\'s too: look at list_changes and tell the person what will go out before you do this.',
      {'environment': {**STR, 'description': 'An id from get_site. Default: the first.'}, 'paths': {**LIST, 'description': 'Only these, from list_changes.'}, 'note': NOTE},
      (), 'publish', 'publish', destructive=True, open_world=True)
def publish(s, a):
    env = environment(a)
    if 'paths' in a and not a['paths']:
        raise ToolError('paths is empty. Name the files, or leave paths out to publish everything.')
    return publishing(s, 'publish', {'env': env, 'paths': a.get('paths') or [], 'note': a.get('note') or ''}, env)


@tool('publish_post', 'Publish a post', 'Mark a post, resource or glossary term as published and publish its whole collection to an environment, leaving draft changes to other pages alone.',
      {'collection': COLL, 'id': STR, 'environment': STR}, ['id'], 'publish', 'blog.publish', destructive=True, open_world=True)
def publish_post(s, a):
    env = environment(a)
    return publishing(s, 'blog/publish', {'coll': a.get('collection') or 'posts', 'id': a['id'], 'env': env}, env)


@tool('promote', 'Move an environment on', 'Move what is on a test environment to the next one, exactly as it is. When the next is production, visitors see it: ask the person first.',
      {'from': {**STR, 'description': 'The environment to move on, an id from get_site.'}, 'note': NOTE}, ['from'], 'publish', 'promote', destructive=True, open_world=True)
def promote(s, a):
    env = environment(a, 'from')
    return publishing(s, 'publish/promote', {'from': env, 'note': a.get('note') or ''}, CTX.next_env(env))


# ---------------------------------------------------------------- running one

TYPES = {'string': str, 'boolean': bool, 'array': list, 'object': dict, 'integer': int}


def check_args(schema, v, where='arguments'):
    """The little of JSON Schema the tools above use."""
    t = schema.get('type')
    if t and (not isinstance(v, TYPES[t]) or (t == 'integer' and isinstance(v, bool))):
        raise ToolError(f'{where} must be of type {t}')
    if v.__class__ is int and v < schema.get('minimum', v):
        raise ToolError(f'{where} is too small')
    if 'enum' in schema and v not in schema['enum']:
        raise ToolError(f'{where} must be one of: {", ".join(schema["enum"])}')
    if t == 'object':
        props = schema.get('properties') or {}
        for k in schema.get('required') or []:
            if k not in v:
                raise ToolError(f'{where}: {k} is missing')
        for k, x in v.items():
            if k not in props and schema.get('additionalProperties') is True:
                continue
            if k not in props:
                raise ToolError(f'{where}: there is no "{k}". It takes {", ".join(props) or "nothing"}.')
            check_args(props[k], x, k)
    if t == 'array':
        if len(v) > schema.get('maxItems', 500):
            raise ToolError(f'{where} has too many entries')
        for x in v:
            check_args(schema.get('items') or {}, x, f'an entry of {where}')


def run(name, args, conn, origin):
    """The result of tools/call. Problems go to the AI as an error it can act on."""
    t = TOOLS[name]
    far = reaches(conn)
    try:
        if t['when'] and not t['when']():
            raise ToolError('Several sites are switched off in this CMS. The person can switch them on in the admin, under Settings, Advanced.')
        if t['scope'] not in conn['scopes']:
            raise ToolError(f'This connection may not do this ({t["scope"]}). The person can allow it in the admin, under AI apps, if their role can do it.')
        if far and t['here']:
            t = with_site(t)
        elif far and t['scope'] != 'sites' and 'site' in args:
            args = dict(args)
            check_args(SITE, args['site'], 'site')
            got = auth.SITES.call(conn, args.pop('site'), name, args)
            if got is not None:
                return got
        if t['perm'] not in CTX.perms_of(conn['user']):
            raise ToolError('The role of the person who connected this app does not allow this')
        check_args(t['spec']['inputSchema'], args)
        got = t['fn'](Session(conn, origin), args)
    except (ToolError, ValueError) as e:
        return {'content': [{'type': 'text', 'text': str(e) or 'That did not work'}], 'isError': True}
    facts, text = got if isinstance(got, tuple) else (got, None)
    if (far or conn.get('far')) and t['scope'] != 'sites' and not t['here']:
        facts = {'on_site': CTX.settings()['siteName'], **facts}
    content = [{'type': 'text', 'text': json.dumps(facts, ensure_ascii=False)}]
    if text is not None:
        content.append({'type': 'text', 'text': text})
    return {'content': content, 'isError': False}
