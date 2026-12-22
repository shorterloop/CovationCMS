"""Visualizations for AI apps (features/visuals.py): see the library, add to it, and put one on a page or post.

Files go in through the admin's own upload, with its checks. What a page or post keeps is the marker the admin makes."""
import io
import zipfile
from html.parser import HTMLParser

from features import _custom_visuals as custom
from features import _formkit as kit
from features import _mcp_auth as auth
from features import _mcp_tools as tools
from features import visuals
from features._mcp_tools import COLL, PATH, STR, ToolError, tool

PLACE = {'path': PATH, 'collection': COLL, 'id': {**STR, 'description': 'For a post, resource or term: its id, instead of path.'}}
SETTINGS = {'type': 'object', 'additionalProperties': True, 'description':
            'For Charts: kind, title, intro, source, cells (rows of texts, the first row holds the headings), stacked, prefix, suffix, showTable, tableLabel, colors. '
            'For the others: values, an object with the fields list_visualizations shows, and description, for people who cannot see it. What you leave out keeps its default.'}


# ---------------------------------------------------------------- the page or post

def open_place(s, a):
    """(its HTML, save(html), is it a post). Call it with CTX.lock held."""
    if bool(a.get('path')) == bool(a.get('id')):
        raise ToolError('Give path for a page, or id for a post, one of them')
    if a.get('path'):
        p = tools.page_file(a['path'])
        return tools.CTX.read(p), lambda text: tools.save_page(s, tools.CTX.rel_of(p), text, 'visualization'), False
    coll = a.get('collection') or 'posts'
    it = tools.read_post(s, coll, a['id'])[0]
    if tools.own_page(it):
        raise ToolError(f'The text of this post is the page {it["page"]}: give that as path')
    return it.get('body') or '', lambda text: tools.save_post(s, {'collection': coll, 'id': a['id'], 'body': text}), True


def there(text):
    """What is placed in it, in order: [(start, end, id, settings or None when it can't be drawn)]."""
    have, out = visuals.library(), []
    for start, end, attrs in kit.find_blocks(text, visuals.ATTR):
        got = visuals.placed(attrs, have)
        out.append((start, end, attrs.get(visuals.ATTR, ''), got[1] if got else None))
    return out


def check_keys(t, given):
    """The admin drops what it does not know. An AI should hear that it got a name wrong."""
    known = list(visuals.settings_of(t, {}, strict=False))
    wrong = [k for k in given if k not in known]
    if wrong:
        raise ToolError(f'{t["name"]} has no setting "{wrong[0]}". It takes {", ".join(known)}.')
    if 'values' in given:
        keys = [f['key'] for f in t['fields']]
        if not isinstance(given['values'], dict):
            raise ToolError('values must be an object')
        wrong = [k for k in given['values'] if k not in keys]
        if wrong:
            raise ToolError(f'{t["name"]} has no field "{wrong[0]}". It has {", ".join(keys) or "none"}.')


def marker(s, vid, given, now=None):
    """(what the page keeps, the settings), checked and made by the admin."""
    t = visuals.library().get(vid)
    if not t:
        raise ToolError(f'There is no visualization "{vid}". list_visualizations shows them all.')
    check_keys(t, given)
    want = {**(now or {}), **given}
    if now and 'values' in given:
        want['values'] = {**now.get('values', {}), **given['values']}
    r = s.api('POST', 'visuals/preview', body={'id': vid, 'settings': want})
    return r['marker'], r['settings']


class _Where(HTMLParser):
    """Which elements are open where the probe stands. at stays None inside a tag, a comment or a script."""
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
    ENDS_P = {'address', 'article', 'aside', 'blockquote', 'div', 'dl', 'fieldset', 'footer', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header',
              'hr', 'main', 'nav', 'ol', 'p', 'pre', 'section', 'table', 'ul'}
    PROBE = 'cms-probe'

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.open, self.at, self.body = [], None, False
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == self.PROBE:
            self.at = list(self.open)
        elif tag == 'body':
            self.open, self.body = ['body'], True
        elif tag not in self.VOID:
            if tag in self.ENDS_P and self.open[-1:] == ['p']:
                self.open.pop()
            self.open.append('visual' if any(k == visuals.ATTR for k, _ in attrs) else tag)

    def handle_startendtag(self, tag, attrs):
        if tag not in ('svg', 'path') and tag not in self.VOID:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        names = [tag, 'visual'] if tag == 'figure' else [tag]
        for i in range(len(self.open) - 1, -1, -1):
            if self.open[i] in names:
                del self.open[i:]
                return


NOT_IN = ('p', 'a', 'button', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'head', 'title', 'svg', 'select', 'textarea', 'template', 'noscript', 'visual')


def check_spot(text, pos):
    w = _Where(f'{text[:pos]}<{_Where.PROBE}>{text[pos:]}')
    if w.at is None or (w.body and 'body' not in w.at):
        raise ToolError('A visualization cannot stand there: that is inside a tag, a script or a comment, or outside the page\'s body. End after with a closing tag such as </p>.')
    bad = next((t for t in w.at if t in NOT_IN), '')
    if bad:
        raise ToolError(f'A visualization cannot stand inside {"another one" if bad == "visual" else f"<{bad}>"}. Let after end with a closing tag outside it.')


# ---------------------------------------------------------------- tools

@tool('list_visualizations', 'List visualizations', 'The library: Charts, and the ones people uploaded, each with the fields that can be set and where it is used. '
      'With path (a page) or id (a post) also those placed there, numbered, with their settings.', PLACE)
def list_visualizations(s, a):
    r = s.api('GET', 'visuals')
    out = {'visualizations': [{'id': v['id'], 'name': v['name'], 'description': v['description'], 'used_on': r['usedOn'].get(v['id'], []),
                               **({'kinds': r['kinds'], 'example_cells': r['samples']} if v['id'] == 'charts' else {'fields': v['fields'], 'files': v['files']})}
                              for v in r['visuals']]}
    if a.get('path') or a.get('id'):
        with tools.CTX.lock:
            text = open_place(s, a)[0]
        out['placed_here'] = [{'number': n, 'visualization': vid, 'settings': now} for n, (_, _, vid, now) in enumerate(there(text), 1)]
    return out


@tool('upload_visualization', 'Upload a visualization', 'Add one to the library, or replace the files of one (id): everywhere it is used gets the new files at the next publish. '
      'Give one of files, data or url. For a file on the computer you work on, call start_visualization_upload instead. In the page: one classic script (.js, bundled, not a module), usually one .css, one .html fragment that shows without the script, and visual.json. '
      'In a frame: one whole HTML document. visual.json: {"name", "description", "fields": [{"key", "label", "type", "default"}]}; types: ' + ', '.join(custom.FIELD_TYPES) + '. '
      '{{key}} in the HTML becomes the value. The script finds its places with document.querySelectorAll(`[data-visual="${document.currentScript.dataset.visual}"]`) and reads '
      'JSON.parse(el.dataset.values). Its script runs on the site: upload only what the person asked for. It is on no page until place_visualization.',
      {'name': {**STR, 'description': 'Its name in the library. Default: the one in visual.json.'}, 'description': {**STR, 'description': 'What it shows, for people who cannot see it.'},
       'id': {**STR, 'description': 'Only to replace the files of this one.'},
       'files': {'type': 'array', 'minItems': 1, 'maxItems': custom.MAX_FILES, 'description': 'The built files as text.',
                 'items': {'type': 'object', 'properties': {'path': STR, 'content': STR}, 'required': ['path', 'content'], 'additionalProperties': False}},
       'data': {**STR, 'description': 'A .zip or .html file as base64, at most 5 MB.'}, 'url': {**STR, 'description': 'A public https address of a .zip or .html file.'}},
      (), 'code', 'code.edit', destructive=True, open_world=True)
def upload_visualization(s, a):
    if sum(bool(a.get(k)) for k in ('files', 'data', 'url')) != 1:
        raise ToolError('Give files, data or url, one of them')
    if a.get('files'):
        names = [f['path'].removeprefix('./') for f in a['files']]
        if len(set(names)) < len(names):
            raise ToolError('Two files have the same path')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            for name, f in zip(names, a['files']):
                z.writestr(name, f['content'])
        raw = buf.getvalue()
    elif a.get('data'):
        raw = tools.decode_data(a['data'])
    else:
        raw = tools.download(a['url'])['body']
    filename = 'upload.html' if raw.lstrip()[:1] == b'<' else 'upload.zip'
    with tools.CTX.lock:
        if not a.get('id'):                            # an app that tries again must not fill the library with copies
            name = visuals.line(a.get('name'), 80) or custom.unpack(raw, filename)[0]['name']
            same = next((t for t in visuals.library().values() if name and t['name'].lower() == name.lower()), None)
            if same:
                raise ToolError(f'There is already one called {same["name"]}. ' + ('Give this one another name.' if same['id'] == 'charts' else
                                f'To replace its files give id "{same["id"]}", or give this one another name.'))
        v = s.api('POST', 'visuals/upload', {'file': filename, **{k: a[k] for k in ('name', 'id') if a.get(k)}}, raw=raw)
        left = v['left']
        if a.get('description') or (a.get('id') and a.get('name')):
            v = s.api('POST', 'visuals/save', body={'id': v['id'], 'name': a.get('name') or v['name'], 'description': a.get('description') or v['description']})
    return {'saved': True, 'id': v['id'], 'name': v['name'], 'description': v['description'], 'shown': 'in a frame' if v['framed'] else 'in the page',
            'fields': v['fields'], 'files': v['files'], **({'files_left_out': left} if left else {}), 'library': s.link('/admin/visuals')}


@tool('start_visualization_upload', 'Upload a visualization from a file', 'For apps that can run commands: gives an address and a key to send one .zip or .html file of the computer to, '
      'as it is, up to 15 MB. The file then goes through upload_visualization, whose description says what belongs in it. The key works once, for 15 minutes.',
      {k: v for k, v in tools.TOOLS['upload_visualization']['spec']['inputSchema']['properties'].items() if k in ('name', 'description', 'id')},
      (), 'code', here=True, destructive=True)
def start_visualization_upload(s, a):
    key, to = auth.allow_upload(s.conn, 'upload_visualization', a), s.origin.public_url() + '/_mcp/upload'
    return {'send_to': to, 'key': key, 'minutes': auth.UPLOAD_SECONDS // 60,
            'command': f'curl -sS -H "Authorization: Bearer {key}" -H "Content-Type: application/octet-stream" --data-binary "@FILE.zip" "{to}"',
            'note': 'Put the path of the file in place of FILE.zip. The answer is the visualization, or says what is wrong with the file: then mend it and send it again.'}


@tool('place_visualization', 'Put a visualization on a page or post', 'Add one from the library to a page (path) or a post (id), with settings of its own, in the drafts. '
      'To take one off, remove its <figure data-cms-visual> with edit_page or save_post.',
      {'visualization': {**STR, 'description': 'An id from list_visualizations.'}, **PLACE, 'settings': SETTINGS,
       'after': {**STR, 'description': 'It comes right after this exact text of the HTML, which must be there once. In a post it may be left out: then it comes last.'}},
      ['visualization'], 'write')
def place_visualization(s, a):
    with tools.CTX.lock:
        text, save, post = open_place(s, a)
        after = (a.get('after') or '').replace('\r\n', '\n')
        if not after and not post:
            raise ToolError('Say where with after: read the page first (get_page, format html) and copy the text it should follow')
        found = text.count(after) if after else 1
        if found != 1:
            raise ToolError(f'The text in after is there {found} times. ' + ('Include more of the text before it.' if found else 'Copy it exactly, spaces and line breaks included.'))
        pos = text.index(after) + len(after) if after else len(text)
        check_spot(text, pos)
        mark, now = marker(s, a['visualization'], a.get('settings') or {})
        out = save(text[:pos] + (f'<div class="cms-html">{mark}</div>' if post else mark) + text[pos:])
        number = 1 + sum(start < pos for start, *_ in there(text))
    return {**out, 'number': number, 'settings': now}


@tool('customise_visualization', 'Change a visualization on a page or post', 'Change the settings of one that is on a page (path) or in a post (id), in the drafts. '
      'Only the settings you give change, and only there.',
      {**PLACE, 'number': {'type': 'integer', 'minimum': 1, 'description': 'Which one, from placed_here in list_visualizations.'}, 'settings': SETTINGS},
      ['number', 'settings'], 'write')
def customise_visualization(s, a):
    with tools.CTX.lock:
        text, save, _ = open_place(s, a)
        have = there(text)
        if a['number'] > len(have):
            raise ToolError(f'There {"is 1 visualization" if len(have) == 1 else f"are {len(have)} visualizations"} here')
        start, end, vid, now = have[a['number'] - 1]
        mark, now = marker(s, vid, a['settings'], now)
        out = save(text[:start] + mark + text[end:])
    return {**out, 'number': a['number'], 'settings': now}
