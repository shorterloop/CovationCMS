"""Themes: install a theme from a zip and turn a plain HTML theme into a CMS theme.

A CMS theme is a folder:
    template.json     name, description, layouts, blockStyles
    site/             the starting site (pages, CSS, JS, fonts, pictures)
    layouts/*.html    starting points for new pages ({{title}} and {{description}} are filled in)
    blocks/*.html     sections people can insert; the first comment holds name, category, description

A zip that already has template.json is installed as it is. Any other folder of HTML pages is converted:
    - asset paths become site-root paths (/css/site.css), so pages work at any depth
    - header, footer, nav and anything repeated on most pages become shared parts (data-part="...")
    - every section of every page becomes a block
    - every page becomes a layout, plus a "Blank page" that keeps the shared parts and empties the content
"""
import html as htmllib
import io, json, pathlib, posixpath, re, shutil, zipfile
from html.parser import HTMLParser

MAX_FILES = 5000
MAX_BYTES = 800 * 1024 * 1024
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
SKIP_TAGS = {'script', 'style', 'noscript', 'template', 'link', 'meta'}
STATE_CLASSES = re.compile(r'\b(active|current|is-active|is-current|selected|current-menu-item|current_page_item)\b')


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', str(text).lower()).strip('-')[:60] or 'item'


# ---------------------------------------------------------------- an outline of an HTML page

class Outline(HTMLParser):
    """Every element with its exact start and end offset in the text, and its parent."""

    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.starts = [0] + [m.end() for m in re.finditer('\n', text)]
        self.nodes, self.stack = [], []
        self.feed(text)
        self.close()
        end = len(text)
        for i in self.stack:                         # elements never closed end where the text ends
            self.nodes[i]['end'] = end

    def at(self):
        line, col = self.getpos()
        return self.starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        start = self.at()
        tag_end = self.text.find('>', start) + 1
        node = {'tag': tag, 'attrs': dict(attrs), 'start': start, 'tag_end': tag_end, 'end': tag_end,
                'parent': self.stack[-1] if self.stack else None, 'children': []}
        self.nodes.append(node)
        i = len(self.nodes) - 1
        if node['parent'] is not None:
            self.nodes[node['parent']]['children'].append(i)
        if tag not in VOID:
            self.stack.append(i)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.nodes[self.stack[-1]]['tag'] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        pos = self.at()
        for k in range(len(self.stack) - 1, -1, -1):
            if self.nodes[self.stack[k]]['tag'] == tag:
                for j in self.stack[k:]:
                    self.nodes[j]['end'] = self.text.find('>', pos) + 1 if j == self.stack[k] else pos
                del self.stack[k:]
                return

    def first(self, tag):
        return next((i for i, n in enumerate(self.nodes) if n['tag'] == tag), None)

    def html(self, i):
        n = self.nodes[i]
        return self.text[n['start']:n['end']]

    def inner(self, i):
        n = self.nodes[i]
        close = self.text.rfind('</', n['tag_end'], n['end'])
        return n['tag_end'], close if close != -1 else n['end']

    def kids(self, i):
        return [c for c in self.nodes[i]['children'] if self.nodes[c]['tag'] not in SKIP_TAGS]


def without_state(html):
    """Drop per-page highlight classes (active, current) so a shared part never highlights the wrong page."""
    html = re.sub(r'\saria-current="[^"]*"', '', html)
    return re.sub(r'class="([^"]*)"', lambda m: 'class="' + ' '.join(STATE_CLASSES.sub('', m.group(1)).split()) + '"', html)


def normalize(html):
    html = re.sub(r'\saria-current="[^"]*"', '', html)
    html = re.sub(r'class="([^"]*)"', lambda m: 'class="' + ' '.join(STATE_CLASSES.sub('', m.group(1)).split()) + '"', html)
    return re.sub(r'\s+', ' ', html).strip()


def visible_text(html):
    text = re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style)[\s\S]*?</\1>', ' ', html))
    return re.sub(r'\s+', ' ', htmllib.unescape(text)).strip()


def label_of(node, html):
    m = re.search(r'<h[1-4][^>]*>([\s\S]*?)</h[1-4]>', html)
    if m and visible_text(m.group(1)):
        return visible_text(m.group(1))[:48]
    a = node['attrs']
    if a.get('aria-label'):
        return a['aria-label'][:48]
    words = visible_text(html).split()
    if len(words) >= 2:
        short = ' '.join(words[:7])
        return short[:48] + ('…' if len(words) > 7 or len(short) > 48 else '')
    if a.get('id'):
        return a['id'].replace('-', ' ').replace('_', ' ')[:48].capitalize()
    if a.get('class'):
        return a['class'].split()[0].replace('-', ' ').replace('_', ' ')[:48].capitalize()
    return node['tag'].capitalize()


def hidden_classes(site):
    """Classes the theme's CSS hides outright, such as .page { display: none } in a one-page site whose script shows
    one page at a time. Rules inside @media only hide things at some widths, so they do not count."""
    out = set()
    for f in sorted(site.rglob('*.css'))[:60]:
        try:
            css = f.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        css = re.sub(r'/\*[\s\S]*?\*/', '', css)
        css = re.sub(r'@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}', '', css)
        for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', css):
            if re.search(r'(^|;)\s*display\s*:\s*none', m.group(2)):
                for sel in m.group(1).split(','):
                    one = re.fullmatch(r'\s*[a-z]*\.([\w-]+)\s*', sel)
                    if one:
                        out.add(one.group(1))
    return out


def page_name(rel):
    """index.html -> Home page, about/index.html -> About, blog/first-post.html -> Blog › First post."""
    parts = rel.rsplit('.', 1)[0].split('/')
    if parts[-1] == 'index':
        parts = parts[:-1]
    if not parts:
        return 'Home page'
    words = [re.sub(r'[-_]+', ' ', x).strip() for x in parts]
    return ' › '.join(w[:1].upper() + w[1:] for w in words if w)


def view_name(node):
    """The name of one page of a one-page site, from its id: page-home -> Home."""
    a = node['attrs']
    raw = a.get('id') or a.get('data-page') or a.get('data-route') or ''
    raw = re.sub(r'^(page|view|route|screen|tab|section)[-_]|[-_](page|view|section)$', '', raw)
    raw = re.sub(r'[-_]+', ' ', raw).strip()
    return raw[:1].upper() + raw[1:] if raw else ''


# ---------------------------------------------------------------- paths

ATTR_URL = re.compile(r'(\s(?:src|href|poster|data-src|data-background|data-bg)\s*=\s*)(["\'])(.*?)\2', re.I | re.S)
SRCSET = re.compile(r'(\ssrcset\s*=\s*)(["\'])(.*?)\2', re.I | re.S)
EXTERNAL = re.compile(r'^([a-z][a-z0-9+.-]*:|//|/|#|\{\{|\$\{|\?)', re.I)


def absolutize(text, rel, root):
    """Relative asset and page paths become site-root paths, when the file exists in the theme."""
    base = posixpath.dirname(rel)

    def fix(url):
        url = url.strip()
        if not url or EXTERNAL.match(url):
            return url
        path, sep, rest = re.split(r'([?#])', url, maxsplit=1) if re.search(r'[?#]', url) else [url, '', '']
        if not path:                            # "#pricing" or "?page=2": a link within the same page stays as it is
            return url
        resolved = posixpath.normpath(posixpath.join(base, path))
        if resolved.startswith('..'):
            return url
        target = root / resolved
        if not target.exists() and not (root / (resolved + '.html')).exists():
            return url
        slash = '/' if path.endswith('/') and resolved != '.' else ''      # "about/" stays a folder address
        return '/' + ('' if resolved == '.' else resolved) + slash + (sep + rest if sep else '')

    return rewrite_urls(text, fix)


def rewrite_urls(text, fix):
    text = ATTR_URL.sub(lambda m: m.group(1) + m.group(2) + fix(m.group(3)) + m.group(2), text)
    text = SRCSET.sub(lambda m: m.group(0) if 'data:' in m.group(3) else m.group(1) + m.group(2) + ', '.join(
        ' '.join([fix(p.strip().split(' ')[0])] + p.strip().split(' ')[1:]) for p in m.group(3).split(',') if p.strip()
    ) + m.group(2), text)
    return text


# ---------------------------------------------------------------- converting a plain theme

def top_level(outline):
    """The page's main pieces: body children, looking inside one wrapper div if the theme has one."""
    body = outline.first('body')
    if body is None:
        return []
    kids = outline.kids(body)
    for _ in range(2):
        real = [k for k in kids if outline.nodes[k]['tag'] not in ('svg',) or 'symbol' not in outline.html(k)]
        if len(real) == 1 and outline.nodes[real[0]]['tag'] in ('div',) and outline.kids(real[0]):
            kids = [k for k in kids if k != real[0]] + outline.kids(real[0])
        else:
            break
    return kids


PART_HINT = re.compile(r'\b(header|footer|navbar|nav|topbar|top-bar|masthead|site-header|site-footer|menu|offcanvas|drawer|announcement)\b', re.I)


def part_name(node, used):
    tag, a = node['tag'], node['attrs']
    hint = ' '.join([a.get('id', ''), a.get('class', ''), a.get('role', '')])
    if tag in ('header', 'footer', 'nav'):
        name = tag
    elif re.search(r'banner|header|masthead|topbar|top-bar', hint, re.I):
        name = 'header'
    elif re.search(r'contentinfo|footer', hint, re.I):
        name = 'footer'
    elif re.search(r'nav|menu|drawer|offcanvas', hint, re.I):
        name = 'menu'
    elif tag == 'svg':
        name = 'icons'
    else:
        name = slug(a.get('id') or (a.get('class') or tag).split()[0])
    base, i = name, 2
    while name in used:
        name, i = f'{base}-{i}', i + 1
    used.add(name)
    return name


def make_blocks(root, texts, redirects=()):
    """Write root/blocks/: each section of each page's content. Returns (count, content ranges per page, warnings)."""
    blocks_dir = root / 'blocks'
    notes = []
    site = root / 'site'
    blocks_dir.mkdir(exist_ok=True)
    seen, count = set(), 0
    content_ranges = {}
    hidden = hidden_classes(site)
    for rel, t in texts.items():
        if rel in redirects:
            continue
        o = Outline(t)
        main = o.first('main')
        if main is not None:
            items = o.kids(main)
            while len(items) == 1 and o.kids(items[0]) and len(o.kids(items[0])) > 1 and o.nodes[items[0]]['tag'] == 'div':
                items = o.kids(items[0])
            content_ranges[rel] = o.inner(main)
        else:
            items = [k for k in top_level(o) if 'data-part' not in o.nodes[k]['attrs'] and o.nodes[k]['tag'] not in ('svg',)]
            if items:
                content_ranges[rel] = (o.nodes[items[0]]['start'], o.nodes[items[-1]]['end'])
            notes.append(f'{rel} has no <main> element; its content was taken from between the shared parts.')
        # One-page sites: a hidden "page" that the theme's script shows holds the real sections. Its sections are the
        # blocks, so a block added in the editor lands inside a page and shows on the live site.
        listed = []
        for k in items:
            n = o.nodes[k]
            a = n['attrs']
            routed = (set((a.get('class') or '').split()) & hidden or 'hidden' in a
                      or re.search(r'display\s*:\s*none', a.get('style') or ''))
            kids = o.kids(k)
            if routed and len(kids) > 1:
                view = view_name(n) or label_of(n, o.html(k))
                listed += [(c, view) for c in kids]
            else:
                listed.append((k, None))
        for k, view in listed:
            category = view if view and rel == 'index.html' else f'{page_name(rel)} › {view}' if view else page_name(rel)
            html = o.html(k)
            if len(visible_text(html)) < 20 and '<img' not in html and '<video' not in html:
                continue
            norm = normalize(html)
            if norm in seen or count >= 300:
                continue
            seen.add(norm)
            count += 1
            label = label_of(o.nodes[k], html)
            (blocks_dir / f'{count:03d}-{slug(label)}.html').write_text(
                f'<!--\nname: {label}\ncategory: {category}\ndescription: From {rel}\n-->\n{html}\n', encoding='utf-8')
    return count, content_ranges, notes



def load_meta(root):
    """A theme's template.json. The server replaces this and save_meta: uploaded themes keep it in the database."""
    f = root / 'template.json'
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else None


def save_meta(root, meta):
    (root / 'template.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf-8')


def refresh_blocks(root):
    """Make an installed theme's blocks again from its pages, with the current rules."""
    site = root / 'site'
    texts = {p.relative_to(site).as_posix(): p.read_text(encoding='utf-8', errors='replace')
             for p in sorted(site.rglob('*.htm*')) if p.suffix.lower() in ('.html', '.htm')
             and not any(x.startswith('.') for x in p.relative_to(site).parts)}
    redirects = {rel for rel, t in texts.items() if re.search(r'http-equiv=["\']refresh', t, re.I)}
    old = root / 'blocks'
    if old.exists():
        shutil.rmtree(old)
    count = make_blocks(root, texts, redirects)[0]
    meta = load_meta(root)
    if meta is not None:
        meta.setdefault('imported', {})['blocks'] = count
        save_meta(root, meta)
    return count


def convert(root, name, progress=None):
    """Turn a folder of HTML pages into a CMS theme. Returns (template.json data, report).
    progress(message, done, total) hears what is happening, for the upload screen."""
    say = progress or (lambda *a: None)
    site = root / 'site'
    pages = sorted((p for p in site.rglob('*.htm*') if p.suffix.lower() in ('.html', '.htm')
                    and not any(x.startswith('.') for x in p.relative_to(site).parts)),
                   key=lambda p: (p.relative_to(site).as_posix() != 'index.html', len(p.parts), p.as_posix()))
    report = {'pages': [], 'parts': [], 'blocks': 0, 'layouts': 0, 'warnings': []}
    if not pages:
        raise ValueError('The theme has no HTML pages')
    texts = {}
    for i, p in enumerate(pages):
        rel = p.relative_to(site).as_posix()
        say(f'Reading pages: {rel}', i + 1, len(pages))
        t = absolutize(p.read_text(encoding='utf-8', errors='replace'), rel, site)
        texts[rel] = t
        report['pages'].append(rel)
    redirects = {rel for rel, t in texts.items() if re.search(r'http-equiv=["\']refresh', t, re.I)}

    # 1. Shared parts: header/footer/nav-like pieces, and anything repeated on most pages.
    say('Finding shared parts: header, footer, menus', 0, 0)
    candidates = {}                                   # normalized key -> {'pages': set, 'node', 'html'}
    for rel, t in texts.items():
        if rel in redirects:
            continue
        o = Outline(t)
        for k in top_level(o):
            n = o.nodes[k]
            if n['tag'] in ('main', 'script') or 'data-part' in n['attrs']:
                continue
            html = o.html(k)
            hinted = n['tag'] in ('header', 'footer', 'nav') or PART_HINT.search(
                ' '.join([n['attrs'].get('id', ''), n['attrs'].get('class', ''), n['attrs'].get('role', '')]))
            cls = STATE_CLASSES.sub('', n['attrs'].get('class') or '').split()
            key = (n['tag'], n['attrs'].get('id', ''), cls[0] if cls else '')
            c = candidates.setdefault(key, {'pages': {}, 'hinted': False, 'node': n, 'norm': set()})
            c['pages'][rel] = html
            c['hinted'] = c['hinted'] or bool(hinted)
            c['norm'].add(normalize(html))
    used, parts = set(), []
    for key, c in candidates.items():
        real = len(texts) - len(redirects)
        many = len(c['pages']) >= max(2, (real + 1) // 2)
        same = len(c['norm']) == 1
        if (c['hinted'] and (many or real == 1)) or (many and same and len(visible_text(next(iter(c['pages'].values())))) > 0):
            canonical = c['pages'].get('index.html') or next(iter(c['pages'].values()))
            parts.append({'name': part_name(c['node'], used), 'pages': c['pages'], 'html': canonical, 'varied': not same})
    for part in parts:
        tagged = re.sub(r'^<([a-zA-Z0-9-]+)', lambda m: f'{m.group(0)} data-part="{part["name"]}"',
                        without_state(part['html']), count=1)
        for rel, html in part['pages'].items():
            texts[rel] = texts[rel].replace(html, tagged, 1)
        report['parts'].append({'name': part['name'], 'pages': len(part['pages'])})
        if part['varied']:
            report['warnings'].append(f'The {part["name"]} differed a little between pages (for example the highlighted '
                                      f'menu link). Every page now uses the version from '
                                      f'{"index.html" if "index.html" in part["pages"] else next(iter(part["pages"]))}.')

    # 2. Blocks: each section of each page's content.
    say('Breaking pages into blocks', 0, 0)
    report['blocks'], content_ranges, notes = make_blocks(root, texts, redirects)
    report['warnings'] += notes

    # 3. Layouts: a blank page, and one per page.
    layouts_dir = root / 'layouts'
    layouts_dir.mkdir(exist_ok=True)
    layouts = []

    def as_layout(t):
        t = re.sub(r'<title([^>]*)>[\s\S]*?</title>', r'<title\1>{{title}}</title>', t, count=1)
        t = re.sub(r'(<meta[^>]+name=["\']description["\'][^>]+content=["\'])[^"\']*', r'\1{{description}}', t, count=1)
        return t

    first = next((rel for rel in texts if rel in content_ranges), None)
    if first:
        s, e = content_ranges[first]
        blank = texts[first][:s] + '\n<section>\n  <h1>{{title}}</h1>\n  <p>Add blocks to build this page.</p>\n</section>\n' + texts[first][e:]
        (layouts_dir / 'blank.html').write_text(as_layout(blank), encoding='utf-8')
        layouts.append({'name': 'Blank page', 'file': 'blank.html',
                        'description': 'The header, footer and other shared parts, with an empty page between them.'})
    for rel, t in [(r, t) for r, t in texts.items() if r not in redirects][:30]:
        f = f'page-{slug(rel.rsplit(".", 1)[0])}.html'
        (layouts_dir / f).write_text(as_layout(t), encoding='utf-8')
        layouts.append({'name': f'Copy of {rel}', 'file': f, 'description': f'Starts with everything on {rel}.'})
    report['layouts'] = len(layouts)
    if len(texts) > 30:
        report['warnings'].append(f'Layouts were made from the first 30 of {len(texts)} pages. Every page can still be '
                                  'copied with Duplicate.')

    # 4. Save the converted pages.
    say(f'Saving {len(texts)} pages', 0, 0)
    for rel, t in texts.items():
        (site / rel).write_text(t, encoding='utf-8')
    meta = {'name': name, 'description': f'Imported theme with {len(texts)} page{"s" if len(texts) != 1 else ""}.',
            'version': '1', 'author': '', 'blockStyles': [], 'layouts': layouts, 'imported': report}
    return meta, report


# ---------------------------------------------------------------- installing a zip

def safe_extract(data, dest, progress=None):
    try:
        z = zipfile.ZipFile(data if isinstance(data, pathlib.Path) else io.BytesIO(data))   # bytes, or a zip on disk
    except zipfile.BadZipFile:
        raise ValueError('That is not a zip file')
    infos = [i for i in z.infolist() if not i.is_dir()
             and not any(x.startswith(('.', '__MACOSX')) for x in pathlib.PurePosixPath(i.filename).parts)]
    if len(infos) > MAX_FILES:
        raise ValueError(f'The zip has more than {MAX_FILES} files')
    if sum(i.file_size for i in infos) > MAX_BYTES:
        raise ValueError('The theme is larger than 800 MB unzipped')
    names = [pathlib.PurePosixPath(i.filename) for i in infos]
    tops = {n.parts[0] for n in names}
    strip = 1 if len(tops) == 1 and all(len(n.parts) > 1 for n in names) else 0
    for i, (info, n) in enumerate(zip(infos, names)):
        if progress and (i % 10 == 0 or i == len(infos) - 1):
            progress(f'Unpacking: {n.name}', i + 1, len(infos))
        parts = n.parts[strip:]
        if not parts or any(p in ('..', '') for p in parts) or n.is_absolute():
            continue
        target = (dest / pathlib.PurePosixPath(*parts)).resolve()
        if dest.resolve() not in target.parents:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with z.open(info) as src, open(target, 'wb') as out:
            shutil.copyfileobj(src, out)


def escapes(root):
    """Do pages under root point at files above it (../assets/...)?"""
    for page in root.rglob('*.html'):
        rel = page.relative_to(root).as_posix()
        for m in ATTR_URL.finditer(page.read_text(encoding='utf-8', errors='replace')):
            url = m.group(3).strip()
            if url and not EXTERNAL.match(url):
                if posixpath.normpath(posixpath.join(posixpath.dirname(rel), url.split('?')[0].split('#')[0])).startswith('..'):
                    return True
    return False


def find_site_root(folder):
    """The folder that holds the website: wherever its home page is, however the zip is arranged.
    Built output (dist/, build/, public/) wins over sources. If pages use files above that folder, go up."""
    if (folder / 'template.json').exists():
        return folder, True
    if (folder / 'site' / 'index.html').exists() and (folder / 'blocks').is_dir():
        return folder, True
    candidates = sorted(folder.rglob('index.html'), key=lambda p: (
        0 if any(x in ('dist', 'build', 'public', '_site', 'out', 'www', 'docs') for x in p.relative_to(folder).parts) else 1,
        len(p.relative_to(folder).parts)))
    if not candidates:
        candidates = sorted(folder.rglob('*.htm*'), key=lambda p: len(p.relative_to(folder).parts))
    if not candidates:
        if (folder / 'package.json').exists():
            raise ValueError('This looks like source code that needs a build step. Build it, then upload the output folder '
                             '(often dist/ or build/).')
        raise ValueError('The zip has no HTML pages')
    root = candidates[0].parent
    while root != folder and escapes(root):
        root = root.parent
    return root, False


def install(data, name, themes_dir, progress=None):
    themes_dir.mkdir(parents=True, exist_ok=True)
    base, i = slug(name), 2
    theme_id = base
    while (themes_dir / theme_id).exists():
        theme_id, i = f'{base}-{i}', i + 1
    work = themes_dir / f'.incoming-{theme_id}'
    shutil.rmtree(work, ignore_errors=True)
    try:
        raw = work / 'raw'
        raw.mkdir(parents=True)
        safe_extract(data, raw, progress)
        if progress:
            progress('Finding the website in the zip', 0, 0)
        root, native = find_site_root(raw)
        dest = work / 'theme'
        if native:
            shutil.copytree(root, dest)
            if not (dest / 'site').is_dir():
                raise ValueError('template.json was found, but there is no site/ folder next to it')
            meta = json.loads((dest / 'template.json').read_text(encoding='utf-8'))
            report = {'pages': [p.relative_to(dest / 'site').as_posix() for p in (dest / 'site').rglob('*.html')],
                      'parts': [], 'blocks': len(list((dest / 'blocks').glob('*.html'))) if (dest / 'blocks').exists() else 0,
                      'layouts': len(meta.get('layouts', [])), 'warnings': [], 'native': True}
        else:
            shutil.copytree(root, dest / 'site', ignore=shutil.ignore_patterns('.*', 'node_modules', '__MACOSX'))
            if not (dest / 'site' / 'index.html').exists():
                home = sorted((dest / 'site').rglob('index.html'), key=lambda p: len(p.parts))
                if home:
                    to = '/' + home[0].parent.relative_to(dest / 'site').as_posix() + '/'
                    (dest / 'site' / 'index.html').write_text(
                        f'<!doctype html><html><head><meta charset="utf-8"><title>Home</title>'
                        f'<meta http-equiv="refresh" content="0; url={to}"></head><body><a href="{to}">Home</a></body></html>\n')
            meta, report = convert(dest, name, progress)
            (dest / 'template.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf-8')
        dest.rename(themes_dir / theme_id)
        return theme_id, report
    finally:
        shutil.rmtree(work, ignore_errors=True)
