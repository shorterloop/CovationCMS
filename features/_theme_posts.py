"""Posts, resources and glossary terms that a theme brought as finished pages, held in the CMS like the ones written in it.

A theme's blog is often a folder of pages (/blog/my-post/index.html). Each one becomes an item in Blog, Resources or
Glossary that stays linked to its page: item['page'] is the file in site/, and the page keeps the theme's own design.

  find()     the pages that are posts, resources or terms and have no item yet
  adopt()    makes their items, with the categories and authors the theme has pages for
  refresh()  the page was changed (in the page editor, or by a new theme): the item follows
  saved()    the item was changed in the CMS: the page follows, only where the item differs
  removed()  the item was deleted, or is a draft again: the page leaves the site and is kept until it is wanted again

The text of a page is edited as a post when it sits in one element (paragraphs, headings, lists...). Blocks with the
theme's own markup become HTML cards. On saving, every block that did not change keeps the page's exact source. A page
built from many different sections (a white paper with charts) keeps its text in the page editor; its title, summary,
picture, date, category and search texts are edited here all the same.

Lists the theme wrote by hand (the blog's home, category and author pages) follow when the site is built: _theme_lists.py.
"""
import datetime
import hashlib
import json
import math
import posixpath
import re
import urllib.parse

from features._theme_tree import Tree, apply, esc, esc_attr, open_tag, same

INDEX = 'blog/theme-pages'            # {'categories': {coll: {slug: rel}}, 'authors': {slug: rel}}: the theme's own list pages
KEPT = 'blog/page-kept/'              # a page taken off the site with its item (draft, deleted), until it comes back
POST_DIRS = ('blog', 'news', 'articles', 'insights', 'posts', 'journal', 'stories')
RESOURCE_DIRS = {'white-papers': 'whitepaper', 'whitepapers': 'whitepaper', 'white-paper': 'whitepaper', 'guides': 'guide', 'guide': 'guide',
                 'ebooks': 'ebook', 'e-books': 'ebook', 'reports': 'report', 'webinars': 'webinar', 'case-studies': 'case-study',
                 'checklists': 'checklist'}
NOT_ITEMS = {'author', 'authors', 'category', 'categories', 'tag', 'tags', 'topic', 'topics', 'page', 'search', 'archive', 'archives', 'feed',
             'type', 'types', 'index', 'all', 'latest', 'new'}
CAT_DIRS = ('categories', 'category', 'topics', 'topic')
AUTHOR_DIRS = ('authors', 'author')
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
TAIL = re.compile(r'\b(?:[\w-]*(?:author|share|related|newsletter|comments|next-post|prev-post)[\w-]*)\b', re.I)
SIMPLE = {'p', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'blockquote', 'strong', 'b', 'em', 'i', 'a', 'br', 'hr', 'code', 'pre', 'u', 's', 'sub',
          'sup', 'mark', 'small', 'img', 'figure', 'figcaption'}
MAX_BODY = 250_000


def B():
    from features import blog
    return blog


def C():
    return B().ctx


def digest(text):
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:16]


# ================================================================ addresses and dates

def rel_at(href, base_rel):
    """The page file a link on base_rel goes to ('' for other sites), and the part after #."""
    href = (href or '').strip()
    u = urllib.parse.urlparse(href)
    if u.scheme or u.netloc:
        live = urllib.parse.urlparse(C().settings().get('liveUrl') or '')
        if not live.netloc or u.netloc != live.netloc or u.scheme not in ('http', 'https'):
            return '', ''
    elif not u.path:
        return (base_rel if u.fragment else ''), u.fragment
    path = urllib.parse.unquote(u.path)
    if not path.startswith('/'):
        path = '/' + posixpath.dirname(base_rel) + '/' + path
    end = path.endswith('/')
    path = posixpath.normpath(path).lstrip('/')
    if path in ('', '.'):
        return 'index.html', u.fragment
    if end or '.' not in posixpath.basename(path):
        flat = C().SITE / (path + '.html')
        return (path + '.html' if flat.is_file() else path + '/index.html'), u.fragment
    return path, u.fragment


def absolute(v, base_rel):
    """A relative address on base_rel as one from the site's root; others as they are."""
    v = (v or '').strip()
    if not v or v.startswith(('/', '#', 'data:')) or re.match(r'^[a-z][a-z0-9+.-]*:', v, re.I):
        return v
    u = urllib.parse.urlparse(v)
    if not u.path:
        return v
    path = posixpath.normpath('/' + posixpath.dirname(base_rel) + '/' + u.path)
    path = '/' + path.lstrip('/') + ('/' if u.path.endswith('/') else '')
    if path.endswith('/index.html'):
        path = path[:-len('index.html')]
    return path + ('?' + u.query if u.query else '') + ('#' + u.fragment if u.fragment else '')


def ours(v, base_rel):
    """The address of a picture from the site's root, also when the page gives it with the site's domain (og:image does)."""
    v = absolute(v, base_rel)
    m = re.match(r'https?://[^/]+(/[^?#]+)', v, re.I)
    return m.group(1) if m and (B().ctx.SITE / urllib.parse.unquote(m.group(1)).lstrip('/')).is_file() else v


def rooted(markup, base_rel):
    """markup with its relative addresses written from the site's root."""
    def one(m):
        return f'{m.group(1)}{m.group(2)}{esc_attr(absolute(m.group(3).replace("&amp;", "&"), base_rel))}{m.group(2)}'

    def many(m):
        parts = [p.strip().split(None, 1) for p in m.group(3).split(',') if p.strip()]
        return f'{m.group(1)}{m.group(2)}' + ', '.join(' '.join([absolute(p[0], base_rel), *p[1:]]) for p in parts) + m.group(2)
    markup = re.sub(r'(\s(?:href|src|poster)\s*=\s*)(["\'])([^"\']*)\2', one, markup)
    return re.sub(r'(\ssrcset\s*=\s*)(["\'])([^"\']*)\2', many, markup)


DATE_FORMS = (lambda d: f'{MONTHS[d.month - 1]} {d.day}, {d.year}', lambda d: f'{MONTHS[d.month - 1][:3]} {d.day}, {d.year}',
              lambda d: f'{d.day} {MONTHS[d.month - 1]} {d.year}', lambda d: f'{d.day} {MONTHS[d.month - 1][:3]} {d.year}',
              lambda d: f'{MONTHS[d.month - 1]} {d.day:02d}, {d.year}', lambda d: f'{MONTHS[d.month - 1][:3]} {d.day:02d}, {d.year}',
              lambda d: d.isoformat(), lambda d: f'{d.day:02d}/{d.month:02d}/{d.year}', lambda d: f'{d.month:02d}/{d.day:02d}/{d.year}')


def day(v):
    m = re.match(r'\s*(\d{4})-(\d\d)-(\d\d)', str(v or ''))
    try:
        return datetime.date(*map(int, m.groups())) if m else None
    except ValueError:
        return None


def noon(d):
    """A day as a moment: midday UTC, so it is the same day wherever it is read, and never later than now."""
    return min(f'{d.isoformat()}T12:00:00Z', B().iso())


def redate(text, old, new):
    """text with the day old written as the day new, in the same form ('Mar 30, 2026' stays short)."""
    if old and new and old != new:
        for f in DATE_FORMS:
            if f(old) in text:
                return text.replace(f(old), f(new))
    return text


# ================================================================ reading a page

def meta(tree, *names):
    for n in tree.all('meta'):
        if (n.attrs.get('name') or n.attrs.get('property') or '').lower() in names:
            return n.attrs.get('content', '').strip(), n
    return '', None


def main_of(tree):
    return tree.first('main') or tree.first('article') or tree.first('body') or tree.root


def has_up(n, *tags):
    return any(u.tag in tags for u in n.up())


def content_of(tree, main):
    """The one element that holds the page's running text, or None when the text is spread over many sections."""
    total = sum(len(tree.text(p)) for p in tree.all('p', within=main)) or 1
    best = None
    for n in tree.all('div', 'section', 'article', within=main):
        direct = [k for k in n.kids if k.tag == 'p']
        if len(direct) < 3:
            continue
        share = sum(len(tree.text(p)) for p in tree.all('p', within=n)) / total
        if share >= .6 and (best is None or n.inside(best)):
            best = n
    if best is None or best.c - best.o > MAX_BODY or tree.own(best):
        return None
    return best


def units(tree, box):
    """(blocks, tail) of the text's element: the blocks people edit, and what the theme adds after them (the author's box)."""
    kids = list(box.kids)
    cut = len(kids)
    while cut and (kids[cut - 1].tag in ('aside', 'footer', 'nav', 'form', 'script', 'style')
                   or kids[cut - 1].tag in ('section', 'div') and TAIL.search(kids[cut - 1].cls)):
        cut -= 1
    return kids[:cut], kids[cut:]


def is_simple(tree, n):
    for x in [n, *n.walk()]:
        if x.tag not in SIMPLE or x.attrs.get('class') or x.attrs.get('style'):
            return False
    return True


def as_body(tree, box, rel):
    """The blocks as the post's HTML: plain ones as they are, the theme's own as HTML cards."""
    out = []
    for n in units(tree, box)[0]:
        if n.tag in ('script', 'style', 'link'):
            continue
        raw = rooted(tree.outer(n), rel)
        out.append(raw if is_simple(tree, n) else f'<div class="cms-html">{raw}</div>')
    return B().clean_html('\n'.join(out))


def mark_of(markup):
    """What a block says, however its markup is spelled: two blocks with the same mark are the same block."""
    t = Tree(markup)
    top = t.root.kids[0] if len(t.root.kids) == 1 else None
    if top is None or 'cms-html' in top.cls.split() or not is_simple(t, top):
        links = sorted(x.attrs.get('href') or x.attrs.get('src') or '' for x in t.all('a', 'img', 'iframe', 'video'))
        return 'H|' + same(t.text(t.root)) + '|' + '|'.join(links)
    out = []
    names = {'b': 'strong', 'i': 'em'}
    for x in [top, *top.walk()]:
        if x.tag == 'p' and x is not top:
            continue
        out.append(names.get(x.tag, x.tag) + ':' + (x.attrs.get('href') or x.attrs.get('src') or '')
                   + (':' + same(t.text(x)) if x.tag in ('strong', 'b', 'em', 'i', 'a', 'li', 'code') else ''))
    return 'S|' + re.sub(r'\s+', ' ', t.text(top)).strip() + '|' + ','.join(out)


def read(text, rel, coll):
    """What the page says, as an item's fields, and where each thing is ('at', for writing it back). None when it has no heading."""
    t = Tree(text)
    main = main_of(t)
    h1 = t.first('h1', within=main)
    if h1 is None or not t.text(h1):
        return None
    box = content_of(t, main)
    out, at = {'title': t.text(h1)}, {'tree': t, 'main': main, 'h1': h1, 'box': box}
    head = next((u for u in h1.up() if u.tag in ('header', 'section', 'article') and not (box and box.inside(u) and u.tag == 'article')), None)
    if head is None or (box is not None and box.inside(head)):
        head = h1.parent
        while head.parent is not None and head.parent.inside(main) and head.parent is not main and not (box and box.inside(head.parent)):
            head = head.parent
    at['head'] = head
    outside = [n for n in head.walk() if not (box and n.inside(box))]
    # the summary: the first full sentence after the heading
    ex = next((n for n in outside if n.tag == 'p' and n.s > h1.s and len(t.text(n)) >= 30 and not has_up(n, 'nav', 'form', 'aside', 'figure')
               and not TAIL.search(n.cls + ' ' + (n.parent.cls if n.parent else ''))), None)
    desc, _ = meta(t, 'description')
    at['excerpt'] = ex
    out['excerpt'] = t.text(ex) if ex is not None else desc
    # the day
    times = [n for n in outside if n.tag == 'time' and day(n.attrs.get('datetime'))]
    published, _ = meta(t, 'article:published_time')
    ld = ' '.join(t.inner(n) for n in t.all('script') if 'ld+json' in n.attrs.get('type', ''))
    jd = re.search(r'"datePublished"\s*:\s*"([^"]+)"', ld)
    at['times'] = times
    out['date'] = (day(times[0].attrs['datetime']) if times else None) or day(published) or (day(jd.group(1)) if jd else None)
    mins = re.search(r'\b(\d{1,3})\s*min(?:ute)?s?\b', t.text(head))
    out['minutes'] = int(mins.group(1)) if mins else 0
    # category and authors: links to the theme's own pages for them
    cat, label = None, ''
    writers = []
    for n in outside:
        if n.tag != 'a':
            continue
        r, _f = rel_at(n.attrs.get('href'), rel)
        p = r.split('/')
        words = t.text(n)
        if len(p) >= 3 and p[-3] in CAT_DIRS and words and not cat:
            cat, at['cat'] = (B().slugify(p[-2]), words), n
        elif len(p) >= 3 and p[-3] in AUTHOR_DIRS and words and p[-2] not in [w[0] for w in writers]:
            writers.append((B().slugify(p[-2]), words))
    if not cat and h1.parent is not None:
        n = next((k for k in h1.parent.kids if k is not h1 and re.search(r'label|eyebrow|kicker|category', k.cls, re.I) and 2 < len(t.text(k)) <= 40), None)
        if n is not None:
            label, at['label'] = t.text(n), n
    out['category'], out['label'], out['writers'] = cat, label, writers
    if not writers:
        by, _ = meta(t, 'article:author', 'author')
        if by and not by.startswith('http'):
            out['writers'] = [(B().slugify(by), by)]
    # the picture
    imgs = [n for n in t.all('img', within=main) if n.s > h1.s and not (box and n.inside(box)) and has_up(n, 'figure') and n.attrs.get('src')]
    og, _ = meta(t, 'og:image')
    at['cover'] = imgs[0] if imgs and (box is None and imgs[0].inside(head) or box is not None and imgs[0].s < box.s) else None
    if at['cover'] is not None:
        out['cover'], out['coverAlt'] = absolute(at['cover'].attrs['src'], rel), at['cover'].attrs.get('alt', '')
    else:
        out['cover'], out['coverAlt'] = ours(og, rel), meta(t, 'og:image:alt')[0]
    title = t.first('title')
    robots, _ = meta(t, 'robots')
    out['seo'] = {'title': t.text(title) if title is not None else '', 'description': desc, 'ogImage': ours(og, rel), 'noindex': 'noindex' in robots.lower()}
    out['body'] = as_body(t, box, rel) if box is not None else ''
    out['at'] = at
    return out


# ================================================================ finding them

def folder_kind(folder):
    """(coll, resource type) for a folder of pages at the top of the site, or None."""
    st = B().settings()
    if folder == st['bases']['posts'] or folder in POST_DIRS:
        return 'posts', ''
    if folder == st['bases']['glossary'] or folder in ('glossary', 'dictionary'):
        return 'glossary', ''
    if folder in RESOURCE_DIRS:
        return 'resources', RESOURCE_DIRS[folder]
    if folder == st['bases']['resources']:
        return 'resources', 'guide'
    return None


def files_in(folder):
    """The pages one step inside a folder: {slug: rel}."""
    out = {}
    try:
        for p in sorted(folder.iterdir()):
            if p.is_dir() and (p / 'index.html').is_file():
                out[p.name] = C().rel_of(p / 'index.html')
            elif p.suffix.lower() == '.html' and p.stem != 'index':
                out[p.stem] = C().rel_of(p)
    except OSError:
        pass
    return out


def held():
    """{page: (coll, item)} for every item that has a page of the theme."""
    blog = B()
    return {it['page']: (coll, it) for coll in blog.COLLS for it in blog.items(coll) if it.get('page')}


_looked = {}                  # rel -> (mtime, size) of pages that were read and are not posts


def find():
    """[(coll, type, rel)] of the theme's pages with no item yet."""
    have, out = held(), []
    try:
        tops = [p for p in C().SITE.iterdir() if p.is_dir() and not p.name.startswith('.')]
    except OSError:
        return []
    for d in sorted(tops):
        kind = folder_kind(d.name)
        if not kind:
            continue
        for slug, rel in files_in(d).items():
            if slug in NOT_ITEMS or rel in have or (kind[0] == 'glossary' and len(slug) == 1):
                continue
            p = C().SITE / rel
            sig = (p.stat().st_mtime_ns, p.stat().st_size)
            if _looked.get(rel) != sig:
                out.append((kind[0], kind[1], rel, sig))
    return out


def looks_like_item(coll, got, text):
    """A post has a date, an author, a category or says it is an article. A landing page in the same folder does not."""
    if coll != 'posts':
        return True
    return bool(got['date'] or got['writers'] or got['category'] or re.search(r'property=["\']og:type["\'][^>]*content=["\']article', text, re.I))


def adopt(login='theme'):
    """Make an item for every page find() gives. Returns {coll: how many}."""
    found = find()
    if not found:
        return {}
    who = C().store.actor()
    C().store.set_actor(login)            # in the activity log it is the theme's doing, not that of whoever opened the list
    try:
        return take_in(found, login)
    finally:
        C().store.set_actor(who)


def take_in(found, login):
    blog, made = B(), {}
    tell_folders({rel.split('/')[0] for _c, _t, rel, _s in found})
    for coll, typ, rel, sig in found:
        text = C().read(C().SITE / rel)
        got = None if re.search(r'<meta[^>]+http-equiv=["\']refresh', text, re.I) else read(text, rel, coll)
        if not got or not looks_like_item(coll, got, text):
            _looked[rel] = sig
            continue
        slug = rel.rsplit('/', 2)[-2] if rel.endswith('/index.html') else rel.rsplit('/', 1)[-1].rsplit('.', 1)[0]
        old = next((i for i in blog.items(coll) if i.get('slug') == slug and not i.get('page')), None)     # imported before: the same post
        it = dict(old) if old else blog.blank(coll, login)
        fill(coll, it, got, text, rel, typ)
        when = got['date'] or datetime.date.fromtimestamp((C().SITE / rel).stat().st_mtime)
        it.update(slug=slug, status='published', page=rel, publishAt=noon(when))
        if not old:
            it['createdAt'] = it['publishAt']
        it['was'] = {k: it.get(k) for k in ('title', 'excerpt', 'cover', 'categories', 'authors', 'publishAt', 'minutes', 'type')}
        it['updatedAt'], it['updatedBy'] = blog.iso(), login
        blog.write_item(coll, it, 'Brought in from the theme')
        made[coll] = made.get(coll, 0) + 1
    if made:
        what = ', '.join(f'{n} {blog.COLLS[c]["one"]}{"s" if n != 1 else ""}' for c, n in made.items())
        C().store.log('added', 'blog:theme', f'The theme\'s pages are in the CMS now: {what}')
    return made


def fill(coll, it, got, text, rel, typ=''):
    """The item's fields from what its page says."""
    blog = B()
    it.update(title=got['title'][:300], cover=got['cover'], coverAlt=got['coverAlt'], minutes=got['minutes'], pageBody=got['at']['box'] is not None,
              pageSum=digest(text), bodyDoc=None)
    it['body'] = got['body']
    if coll == 'glossary':
        it['definition'] = f'<p>{esc(got["excerpt"])}</p>' if got['excerpt'] else ''
    else:
        it['excerpt'] = got['excerpt'][:2000]
    it['seo'] = {**it['seo'], **got['seo']}
    if typ:
        it['type'] = typ
    if coll in ('posts', 'resources'):
        name = got['category'] or ((blog.slugify(got['label']), got['label']) if got['label'] else None)
        if name and name[0] and same(name[1]) != same(blog.RESOURCE_TYPES.get(it.get('type'), '')):
            need_category(coll, *name)
            it['categories'] = [name[0]] + [c for c in it['categories'] if c not in (name[0], 'uncategorised')]
        elif coll == 'resources' and not it['categories']:
            label = blog.cats.TYPE_CATS.get(it.get('type'), 'Resources')
            need_category(coll, blog.slugify(label), label)
            it['categories'] = [blog.slugify(label)]
    if coll == 'posts' and got['writers']:
        it['authors'] = [need_author(s, n) for s, n in got['writers']]


# ---- the theme's own category and author pages

def index_pages():
    d = B().sget(INDEX, {}) or {}
    return {'categories': d.get('categories') or {}, 'authors': d.get('authors') or {}}


def need_category(coll, slug, name, description=''):
    cats = B().cats
    lst = cats.listing(coll)
    if any(c['slug'] == slug for c in lst):
        return
    lst.append(cats.norm({'slug': slug, 'name': name, 'description': description, 'id': 'c-' + slug}))
    cats.save(coll, lst, f'Category {name} from the theme')


def need_author(slug, name, **more):
    """The author's slug: one that is there (the same address or the same name), or a new profile."""
    blog = B()
    lst = blog.authors()
    a = next((x for x in lst if x['slug'] == slug), None) or next((x for x in lst if same(x.get('name')) == same(name)), None)
    new = {k: v for k, v in more.items() if v}
    if a is None:
        lst.append({'slug': slug, 'name': name, 'title': '', 'bio': '', 'avatar': '', 'login': '', 'links': {}, **new})
        blog.sput('blog/authors', lst, f'Author {name} from the theme')
        return slug
    gaps = {k: v for k, v in new.items() if not a.get(k)}
    if gaps:
        a.update(gaps)
        blog.sput('blog/authors', lst, f'Author {name} from the theme')
    return a['slug']


def tell_folders(folders):
    """Categories and authors the theme has pages for, with their words and faces. Remembered, so links go to those pages."""
    blog, idx = B(), index_pages()
    for folder in folders:
        kind = folder_kind(folder)
        if not kind or kind[0] == 'glossary':
            continue
        coll = kind[0]
        for d in CAT_DIRS:
            for slug, rel in files_in(C().SITE / folder / d).items():
                t = Tree(C().read(C().SITE / rel))
                h1 = t.first('h1', within=main_of(t))
                if h1 is None:
                    continue
                p = next((n for n in t.all('p', within=main_of(t)) if n.s > h1.s and len(t.text(n)) >= 40), None)
                s = blog.slugify(slug)
                need_category(coll, s, t.text(h1), t.text(p) if p is not None else '')
                idx['categories'].setdefault(coll, {})[s] = rel
        for d in AUTHOR_DIRS:
            for slug, rel in files_in(C().SITE / folder / d).items():
                t = Tree(C().read(C().SITE / rel))
                main = main_of(t)
                h1 = t.first('h1', within=main)
                if h1 is None:
                    continue
                role = next((n for n in t.all('p', 'div', 'span', within=main) if re.search(r'role|job|position', n.cls, re.I) and t.text(n)), None)
                bio = next((n for n in t.all('p', within=main) if n.s > h1.s and len(t.text(n)) >= 60), None)
                face = next((n for n in t.all('img', within=main) if same(n.attrs.get('alt')) == same(t.text(h1))), None) or t.first('img', within=main)
                links = {}
                for a in t.all('a', within=main):
                    href = a.attrs.get('href', '')
                    for k, pat in (('linkedin', r'https://(?:www\.)?linkedin\.com/in/'), ('x', r'https://(?:www\.)?(?:x|twitter)\.com/')):
                        if re.match(pat, href) and k not in links:
                            links[k] = href
                s = need_author(blog.slugify(slug), t.text(h1), title=t.text(role) if role is not None else '', bio=t.text(bio) if bio is not None else '',
                                avatar=absolute(face.attrs.get('src'), rel) if face is not None else '', links=links)
                idx['authors'][s] = rel
    if idx != index_pages():
        blog.sput(INDEX, idx, 'The theme\'s category and author pages')


def category_page(coll, slug):
    """The theme's own page for a category, when it has one ('' otherwise)."""
    rel = index_pages()['categories'].get(coll, {}).get(slug, '')
    return rel if rel and (C().SITE / rel).is_file() else ''


def author_page(slug):
    rel = index_pages()['authors'].get(slug, '')
    return rel if rel and (C().SITE / rel).is_file() else ''


def category_url(coll, slug):
    rel = category_page(coll, slug)
    return C().page_url(rel) if rel else f'/{B().settings()["bases"][coll]}/category/{slug}/'


def author_url(slug):
    rel = author_page(slug)
    return C().page_url(rel) if rel else f'/{B().settings()["bases"]["posts"]}/author/{slug}/'


# ================================================================ the page follows its item

def page_file(it):
    return C().SITE / it['page']


def on_site(it):
    return bool(it.get('page')) and page_file(it).is_file()


def kept(it):
    return (C().store.get(KEPT + it['id'], None) or {}).get('text') or ''


def page_text(it):
    """The page as it is: in site/, or kept while the item is a draft."""
    return C().read(page_file(it)) if on_site(it) else kept(it)


def keep(it, text):
    C().store.backend.put(KEPT + it['id'], {'page': it['page'], 'text': text})       # directly: the activity log has the item's own entry


def drop_kept(it):
    if C().store.get(KEPT + it['id'], None):
        C().store.backend.delete(KEPT + it['id'])


def saved(coll, it, login=''):
    """it was written: its page says the same, and is on the site only while it is published. Returns True when it changed the page."""
    if not it.get('page'):
        return False
    live, f = it['status'] == 'published', page_file(it)
    here = f.is_file()
    text = C().read(f) if here else kept(it)
    if not text:
        return False                   # the theme took its page away: the CMS makes the page from the item (blog.build_pages)
    new = write(text, it, coll)
    it['pageSum'] = digest(new)
    who = login or it.get('updatedBy') or 'cms'
    if live:
        if not here or new != text:
            C().write_text(f, new, who, f'{B().COLLS[coll]["one"]} changed' if here else f'{B().COLLS[coll]["one"]} published')
        drop_kept(it)
        return not here or new != text
    keep(it, new)
    if here:
        C().keep_version(f, who, 'taken off the site')
        f.unlink()
        tidy(f.parent)
    return here


def tidy(d):
    """An empty folder left by a page goes too."""
    try:
        while d != C().SITE and not any(d.iterdir()):
            d.rmdir()
            d = d.parent
    except OSError:
        pass


def removed(coll, it, login=''):
    """The item was deleted: its page leaves the site and is kept, so undoing the deletion brings both back."""
    if it.get('page') and on_site(it):
        f = page_file(it)
        keep(it, C().read(f))
        C().keep_version(f, login or 'cms', 'deleted')
        f.unlink()
        tidy(f.parent)


def refresh(coll, it):
    """The page changed outside Blog (the page editor, a theme): the item's fields from the page as it is now. Returns it."""
    if not on_site(it):
        return it
    if it['status'] != 'published':        # its page was put back (a discarded change, a restored page): so is the item
        it = {**it, 'status': 'published', 'pageSum': ''}
        drop_kept(it)
    text = C().read(page_file(it))
    if digest(text) == it.get('pageSum'):
        return it
    got = read(text, it['page'], coll)
    if not got:
        return it
    blog = B()
    new = json.loads(json.dumps({k: v for k, v in it.items() if k != 'bodyDoc'}))
    fill(coll, new, got, text, it['page'])
    if got['date'] and got['date'] != day(it.get('publishAt')):
        new['publishAt'] = noon(got['date'])
    changed = {k for k in new if k not in ('pageSum', 'bodyDoc') and new[k] != it.get(k)}
    if changed:
        new['updatedAt'] = blog.iso()
    elif it.get('bodyDoc'):
        new['bodyDoc'] = it['bodyDoc']
    C().store.backend.put(blog.KEYS[coll] + it['id'], new)           # the page's own entry is in the activity log already
    blog._items[coll][it['id']] = new
    blog.bump()
    return new


def moved(old, new):
    """A page got another address (Pages, or URLs): its item goes along."""
    blog = B()
    for coll in blog.COLLS:
        for it in blog.items(coll):
            if it.get('page') == old:
                slug = new.rsplit('/', 2)[-2] if new.endswith('/index.html') and '/' in new[:-11] else new.rsplit('/', 1)[-1].rsplit('.', 1)[0]
                blog.sput(blog.KEYS[coll] + it['id'], {**it, 'page': new, 'slug': blog.slugify(slug, 200)}, 'Address changed')
                blog.reload_key(blog.KEYS[coll] + it['id'])


def page_deleted(rel):
    """A page is about to be deleted in Pages: its item goes with it. Bringing either one back brings both back."""
    blog = B()
    for coll in blog.COLLS:
        for it in [i for i in blog.items(coll) if i.get('page') == rel]:
            if on_site(it):
                keep(it, C().read(page_file(it)))
            C().store.delete(blog.KEYS[coll] + it['id'], note=f'Its page {rel} was deleted')
            blog._items[coll].pop(it['id'], None)
            blog.bump()


# ---- writing the differences into the page

def set_meta(tree, edits, key, value, attr='name'):
    """<meta> key = value, replaced where it is or added to <head>. An empty value takes it out."""
    n = next((x for x in tree.all('meta') if (x.attrs.get('name') or x.attrs.get('property') or '').lower() == key), None)
    if n is not None:
        edits.append((n.s, n.o, open_tag(tree, n, content=value) if value else ''))
    elif value:
        head = tree.first('head')
        if head is not None:
            edits.append((head.c, head.c, f'<meta {attr}="{key}" content="{esc_attr(value)}">\n'))


def set_inner(edits, n, new):
    edits.append((n.o, n.c, new))


def minutes_of(body):
    return max(1, math.ceil(B().words(body) / 225))


def write(text, it, coll):
    """The page with the item's fields in it. Only what differs from what the page says is touched."""
    blog, rel = B(), it['page']
    got = read(text, rel, coll)
    if not got:
        return text
    at, t, edits = got['at'], got['at']['tree'], []
    h1 = at['h1']
    if it['title'] and it['title'] != got['title'][:300]:
        accent = next((k for k in h1.kids if k.tag in ('span', 'em', 'strong') and k is h1.kids[-1]), None)
        tail = t.text(accent) if accent is not None else ''
        if tail and it['title'].endswith(tail) and it['title'] != tail:
            set_inner(edits, h1, esc(it['title'][:-len(tail)]) + t.outer(accent))       # the theme's coloured end of the heading stays
        else:
            set_inner(edits, h1, esc(it['title']))
        for n in t.all('span', 'li', 'a', within=at['main']):
            if n.attrs.get('aria-current') == 'page' and has_up(n, 'nav', 'ol') and same(t.text(n)) not in same(it['title']):
                set_inner(edits, n, esc(it['title']))
    summary = blog.plain(it.get('definition')) if coll == 'glossary' else it.get('excerpt') or ''
    if at['excerpt'] is not None and summary and summary != got['excerpt'][:2000]:
        set_inner(edits, at['excerpt'], esc(summary))
    old_day, new_day = got['date'], day(it.get('publishAt'))
    if old_day and new_day and old_day != new_day:
        for n in at['times']:
            if day(n.attrs['datetime']) == old_day:
                edits.append((n.s, n.o, open_tag(t, n, datetime=new_day.isoformat())))
                set_inner(edits, n, redate(t.inner(n), old_day, new_day))
        if meta(t, 'article:published_time')[0]:
            set_meta(t, edits, 'article:published_time', new_day.isoformat(), 'property')
    write_category(t, edits, at, got, it, coll)
    if coll == 'posts':
        write_author(t, edits, at, got, it, rel)
    if at['cover'] is not None and (it.get('cover'), it.get('coverAlt') or '') != (got['cover'], got['coverAlt']):
        n = at['cover']
        if not it.get('cover'):
            fig = next((u for u in n.up() if u.tag == 'figure'), n)
            edits.append((fig.s, fig.e, ''))
        elif it['cover'] != got['cover']:
            w, h = (re.findall(r'(\d+)', blog.size_attrs(it['cover']) or '') + [None, None])[:2]
            edits.append((n.s, n.o, open_tag(t, n, src=it['cover'], alt=it.get('coverAlt') or '', srcset=None, sizes=None, **({'width': w, 'height': h} if h else {}))))
        else:
            edits.append((n.s, n.o, open_tag(t, n, alt=it.get('coverAlt') or '')))
    write_search(t, edits, got, it, rel)
    if at['box'] is not None and it.get('body') != got['body']:
        write_body(t, edits, at, got, it, rel)
    return apply(text, edits)


def write_category(t, edits, at, got, it, coll):
    blog, new = B(), (it.get('categories') or [''])[0]
    if not new or coll == 'glossary':
        return
    name = blog.cats.name_of(coll, new)
    if at.get('cat') is not None and new != got['category'][0]:
        n = at['cat']
        edits.append((n.s, n.o, open_tag(t, n, href=category_url(coll, new))))
        set_inner(edits, n, esc(name))
    elif at.get('label') is not None and new != blog.slugify(got['label']) and same(got['label']) != same(blog.RESOURCE_TYPES.get(it.get('type'), '')):
        set_inner(edits, at['label'], esc(name))


def write_author(t, edits, at, got, it, rel):
    """Another author: the name, face, role and the box about them."""
    blog, new = B(), (it.get('authors') or [''])[0]
    old = got['writers'][0] if got['writers'] else None
    if not new or not old:
        return
    was, now = blog.author_of(need_slug(old)), blog.author_of(new)
    if was['slug'] == now['slug']:
        return
    page, main = author_page(was['slug']) or '-', at['main']
    for n in [x for x in main.walk()]:
        words = t.text(n)
        if n.tag == 'a' and rel_at(n.attrs.get('href'), rel)[0] == page:
            edits.append((n.s, n.o, open_tag(t, n, href=author_url(now['slug']))))
            if not n.kids:
                first = was['name'].split()[0]
                set_inner(edits, n, esc(now['name'] if same(words) == same(was['name']) else words.replace(first, now['name'].split()[0])))
        elif n.tag == 'img' and same(n.attrs.get('alt')) == same(was['name']):
            if now.get('avatar'):
                edits.append((n.s, n.o, open_tag(t, n, src=now['avatar'], alt=now['name'], srcset=None)))
            else:
                edits.append((n.s, n.o, ''))
        elif not n.kids and was.get('title') and same(words) == same(was['title']):
            set_inner(edits, n, esc(now.get('title') or ''))
        elif n.tag == 'p' and was.get('bio') and same(words) == same(was['bio']):
            set_inner(edits, n, esc(now.get('bio') or ''))
        elif n.tag == 'a' and TAIL.search(' '.join(u.cls for u in n.up() if u.inside(main))) and re.match(r'https://(?:www\.)?(linkedin\.com/in/|x\.com/|twitter\.com/)', n.attrs.get('href', '')):
            href = (now.get('links') or {}).get('linkedin' if 'linkedin' in n.attrs['href'] else 'x')
            edits.append((n.s, n.o, open_tag(t, n, href=href)) if href else (n.s, n.e, ''))
    if meta(t, 'article:author')[0]:
        set_meta(t, edits, 'article:author', now['name'], 'property')


def need_slug(writer):
    a = next((x for x in B().authors() if x['slug'] == writer[0] or same(x.get('name')) == same(writer[1])), None)
    return a['slug'] if a else writer[0]


def write_search(t, edits, got, it, rel):
    """The title, description, sharing picture and robots tag in <head>."""
    new, old = it.get('seo') or {}, got['seo']
    if new.get('title') and new['title'] != old['title']:
        n = t.first('title')
        if n is not None:
            set_inner(edits, n, esc(new['title']))
        for key, attr in (('og:title', 'property'), ('twitter:title', 'name')):
            if meta(t, key)[1] is not None:
                set_meta(t, edits, key, new['title'], attr)
    if new.get('description') and new['description'] != old['description']:
        set_meta(t, edits, 'description', new['description'])
        for key, attr in (('og:description', 'property'), ('twitter:description', 'name')):
            if meta(t, key)[1] is not None:
                set_meta(t, edits, key, new['description'], attr)
    pic = new.get('ogImage') or ''
    if pic != old['ogImage']:
        live = (C().settings().get('liveUrl') or '').rstrip('/')
        full = live + pic if pic.startswith('/') and live else pic
        for key, attr in (('og:image', 'property'), ('twitter:image', 'name')):
            set_meta(t, edits, key, full, attr)
        for key in ('og:image:width', 'og:image:height', 'og:image:alt', 'twitter:image:alt'):
            if meta(t, key)[1] is not None:
                set_meta(t, edits, key, '')
    if bool(new.get('noindex')) != old['noindex']:
        set_meta(t, edits, 'robots', 'noindex' if new.get('noindex') else '')
    if new.get('canonical'):
        n = next((x for x in t.all('link') if 'canonical' in x.attrs.get('rel', '').split()), None)
        if n is not None and n.attrs.get('href') != new['canonical']:
            edits.append((n.s, n.o, open_tag(t, n, href=new['canonical'])))


def write_body(t, edits, at, got, it, rel):
    """The post's text in the page. A block that is still there keeps the page's own source, so its design stays."""
    blog, box = B(), at['box']
    blocks, tail = units(t, box)
    mine, quiet = {}, []
    for n in blocks:
        if n.tag in ('script', 'style', 'link'):
            quiet.append(t.outer(n))
            continue
        raw = rooted(t.outer(n), rel)
        seen = blog.clean_html(raw if is_simple(t, n) else f'<div class="cms-html">{raw}</div>')
        mine.setdefault(mark_of(seen), []).append(t.outer(n))
    body = Tree(it.get('body') or '')
    out, fresh, pos = [], [], 0
    for n in body.root.kids:
        loose = body.src[pos:n.s].strip()
        if loose and not loose.startswith('<!--'):
            out.append(f'<p>{loose}</p>')
        pos = n.e
        raw = body.outer(n)
        had = mine.get(mark_of(raw))
        if had:
            out.append(had.pop(0))
        else:
            fresh.append(len(out))
            out.append(raw)
    used = set(re.findall(r'\sid="([^"]+)"', ''.join(x for i, x in enumerate(out) if i not in fresh)))
    for i in fresh:
        x = blog.fill_image_sizes(blog.theme_cards(blog.render_body(out[i])))
        x = re.sub(r'^<div class="cms-html">(.*)</div>$', r'\1', x.strip(), flags=re.S)
        for m in re.finditer(r'<h([23])((?:\s[^>]*)?)>(.*?)</h\1>', x, re.S):
            if ' id=' not in m.group(2):
                base = hid = blog.slugify(blog.plain(m.group(3)))[:60] or 'section'
                n = 2
                while hid in used:
                    hid, n = f'{base}-{n}', n + 1
                used.add(hid)
                x = x.replace(m.group(0), f'<h{m.group(1)}{m.group(2)} id="{hid}">{m.group(3)}</h{m.group(1)}>', 1)
        out[i] = f'<div class="blg-prose">{x}</div>' if re.search(r'class="[^"]*\bcms-', x) else x
    content = ''.join(quiet) + ''.join(out)
    edits.append((box.o, tail[0].s if tail else box.c, content))
    contents_list(t, edits, at, content)
    if it.get('minutes') and it['minutes'] != got['minutes'] and got['minutes']:
        for n in at['head'].walk():
            if not n.inside(box):
                for s, e in t.own(n):
                    new = re.sub(r'\b\d{1,3}(\s*min)', lambda m: f'{it["minutes"]}{m.group(1)}', t.src[s:e], count=1)
                    if new != t.src[s:e]:
                        edits.append((s, e, new))


def contents_list(t, edits, at, content):
    """The theme's "On this page" list, written again from the headings."""
    box = at['box']
    heads = [(int(m.group(1)), m.group(2), B().plain(m.group(3))) for m in re.finditer(r'<h([2-4])[^>]*\sid="([^"]+)"[^>]*>(.*?)</h\1>', content, re.S)]
    for lst in t.all('ul', 'ol', within=at['main']):
        rows = [k for k in lst.kids if k.tag == 'li']
        links = [t.first('a', within=k) for k in rows]
        if lst.inside(box) or len(rows) < 2 or not all(a is not None and a.attrs.get('href', '').startswith('#') for a in links):
            continue
        old = {m.group(2): int(m.group(1)) for m in re.finditer(r'<h([2-4])[^>]*\sid="([^"]+)"', t.inner(box))}
        levels = [old.get(a.attrs['href'][1:]) for a in links]
        if sum(1 for x in levels if x) < len(rows) / 2:
            continue                                    # a list of something else
        sample = {}
        for lvl, row in zip(levels, rows):
            sample.setdefault(lvl, row)
        new = []
        for lvl, hid, words in heads:
            if lvl not in sample:
                continue
            row = sample[lvl]
            a = t.first('a', within=row)
            leaf = a
            while leaf.kids and len(leaf.kids) == 1 and not t.own(leaf):
                leaf = leaf.kids[0]
            new.append(t.src[row.s:a.s] + open_tag(t, a, href='#' + hid) + t.src[a.o:leaf.o] + esc(words) + t.src[leaf.c:row.e])
        edits.append((lst.o, lst.c, ''.join(new)))
        return
