"""Categories for blog posts and resources, shared by both (features/blog.py loads it; files starting with _ are not features).

Stored through the store, next to the blog's other documents:

    blog/categories            [{id, slug, name, description, cover, coverAlt, seoTitle, seoDescription, noindex}]  posts, in order
    blog/resource-categories   the same for resources
    blog/category-moves        {'posts': {old slug: category id, or '' for the list's home}, 'resources': {...}}
    blog/categories-migrated   {time, moved}: the one-time move of older posts and resources into a category

A post's or resource's 'categories' list holds slugs; the first is its main (primary) category, the rest are extra.
Tags are different: free keywords, many per post, each with a plain list page and no settings of its own.

A category keeps its id when it is renamed, so its pages keep their record in the URL registry (blog.page_ids): the
registry sees the address change and redirects the old one. Merging and deleting send the old address to where the posts
went (push_redirects), and a small redirect page stays at the old address for hosts without redirect rules.
"""
import re
import secrets

COLLS = ('posts', 'resources')
KEYS = {'posts': 'blog/categories', 'resources': 'blog/resource-categories'}
MOVES = 'blog/category-moves'
MIGRATED = 'blog/categories-migrated'
DEFAULT = {'slug': 'uncategorised', 'name': 'Uncategorised'}
# A resource's type becomes its category the first time (guide -> Guides), so older resources land somewhere sensible.
TYPE_CATS = {'guide': 'Guides', 'ebook': 'E-books', 'template': 'Templates', 'webinar': 'Webinars', 'report': 'Reports',
             'checklist': 'Checklists', 'case-study': 'Case studies', 'video': 'Videos', 'tool': 'Tools', 'whitepaper': 'White papers'}
FIELDS = ('name', 'slug', 'description', 'cover', 'coverAlt', 'seoTitle', 'seoDescription', 'noindex')
RESERVED = {'page', 'feed', 'feed.xml', 'feed.json', 'search', 'category', 'tag', 'author', 'type'}


def B():
    from features import blog
    return blog


def check(coll):
    if coll not in COLLS:
        raise ValueError('Categories are for blog posts and resources')
    return coll


def norm(c):
    slug = B().slugify(c.get('slug') or c.get('name') or '')[:80]
    return {'id': str(c.get('id') or ('c-' + slug))[:40], 'slug': slug, 'name': str(c.get('name') or B().nice_name(slug)).strip()[:80],
            'description': str(c.get('description') or '').strip()[:600], 'cover': str(c.get('cover') or ''),
            'coverAlt': str(c.get('coverAlt') or '')[:200], 'seoTitle': str(c.get('seoTitle') or '').strip()[:120],
            'seoDescription': str(c.get('seoDescription') or '').strip()[:300], 'noindex': bool(c.get('noindex'))}


def raw(coll):
    return B().sget(KEYS[check(coll)], []) or []


def listing(coll):
    """The categories in their order, each with an id (older lists had none)."""
    out, seen = [], set()
    for c in raw(coll):
        if not isinstance(c, dict):
            continue
        c = norm(c)
        if c['slug'] and c['slug'] not in seen:
            seen.add(c['slug'])
            out.append(c)
    return out


def save(coll, cats, note):
    B().sput(KEYS[coll], [norm(c) for c in cats], note)


def by_slug(coll, slug):
    return next((c for c in listing(coll) if c['slug'] == slug), None)


def by_id(coll, cid):
    c = next((c for c in listing(coll) if c['id'] == cid), None)
    if not c:
        raise ValueError('That category no longer exists')
    return c


def name_of(coll, slug):
    c = by_slug(coll, slug)
    return c['name'] if c else B().nice_name(slug)


def moves():
    d = B().sget(MOVES, {}) or {}
    return {c: dict(d.get(c) or {}) for c in COLLS}


def counts(coll):
    """{slug: {'all': n, 'live': n, 'main': n}}: every post in it, the published ones, and those where it is the main one."""
    out = {}
    for it in B().items(coll):
        for i, s in enumerate(it.get('categories') or []):
            d = out.setdefault(s, {'all': 0, 'live': 0, 'main': 0})
            d['all'] += 1
            d['live'] += it['status'] == 'published' and bool(it.get('slug'))
            d['main'] += i == 0
    return out


def with_counts(coll):
    """The list for the admin: known categories in order, then any slug a post uses that is not in the list yet."""
    cats, n = listing(coll), counts(coll)
    known = {c['slug'] for c in cats}
    cats += [norm({'slug': s}) for s in n if s not in known]
    st = B().settings()
    base = st['bases'][coll]
    for c in cats:
        k = n.get(c['slug'], {})
        c.update(count=k.get('all', 0), live=k.get('live', 0), main=k.get('main', 0), url=f'/{base}/category/{c["slug"]}/')
    return cats


def clean(data, cur=None):
    """A category from the admin, checked."""
    blog = B()
    c = dict(cur or {})
    for k in FIELDS:
        if k in data:
            c[k] = data[k]
    c['name'] = re.sub(r'\s+', ' ', str(c.get('name') or '')).strip()[:80]
    if not c['name']:
        raise ValueError('Name the category')
    c['slug'] = blog.slugify(c.get('slug') or c['name'])[:80]
    if not c['slug'] or c['slug'] in RESERVED:
        raise ValueError('Choose another address for this category')
    for k in ('cover',):
        c[k] = blog.safe_url(str(c.get(k) or '')) or ''
    return norm(c)


def _move_items(coll, fn, note):
    """fn(categories) -> new categories, for every post or resource; returns how many changed. Keeps updatedAt: moving a
    post between categories is not an edit of the post."""
    blog = B()
    n = 0
    for it in blog.items(coll):
        old = list(it.get('categories') or [])
        new = list(dict.fromkeys(x for x in fn(old) if x))
        if new != old:
            blog.write_item(coll, {**it, 'categories': new[:10]}, note)
            n += 1
    return n


def _record_move(coll, old_slug, target_id, cats, old_id=None):
    m = moves()
    mc = m[coll]
    for k, v in list(mc.items()):            # earlier moves into the removed category follow it
        if old_id and v == old_id:
            mc[k] = target_id
    mc[old_slug] = target_id
    live = {c['slug'] for c in cats}
    m[coll] = {k: v for k, v in mc.items() if k not in live}
    B().sput(MOVES, m, 'Category addresses moved')


def _tidy_moves(coll, cats):
    m = moves()
    live = {c['slug'] for c in cats}
    ids = {c['id'] for c in cats}
    keep = {k: (v if (v == '' or v in ids) else '') for k, v in m[coll].items() if k not in live}
    if keep != m[coll]:
        m[coll] = keep
        B().sput(MOVES, m, 'Category addresses moved')


# ---------------------------------------------------------------- operations (the admin API calls these)

def create(coll, data):
    cats = listing(coll)
    c = clean(data)
    if any(x['slug'] == c['slug'] for x in cats):
        raise ValueError(f'There is already a category at /{c["slug"]}/')
    c['id'] = 'c' + secrets.token_hex(5)
    cats.append(c)
    save(coll, cats, f'Category {c["name"]} added')
    _tidy_moves(coll, cats)
    return c


def quick_add(coll, name):
    """From the post settings: add a category by name, or return the one with that address."""
    blog = B()
    name = str(name or '').strip()[:80]
    s = blog.slugify(name)
    if not s:
        raise ValueError('Name the category')
    have = by_slug(coll, s)
    if have:
        return have
    return create(coll, {'name': name, 'slug': s})


def update(coll, cid, data):
    cats = listing(coll)
    cur = by_id(coll, cid)
    c = clean(data, cur)
    c['id'] = cur['id']
    if c['slug'] != cur['slug']:
        if any(x['slug'] == c['slug'] for x in cats if x['id'] != cid):
            raise ValueError(f'There is already a category at /{c["slug"]}/')
        old = cur['slug']
        _move_items(coll, lambda cs: [c['slug'] if x == old else x for x in cs], 'Category renamed')
        cats = [c if x['id'] == cid else x for x in cats]
        save(coll, cats, f'Category {cur["name"]} renamed to {c["name"]}')
        _record_move(coll, old, cid, cats)
    else:
        cats = [c if x['id'] == cid else x for x in cats]
        save(coll, cats, f'Category {c["name"]} changed')
    return c


def reorder(coll, ids):
    cats = listing(coll)
    pos = {str(i): n for n, i in enumerate(ids or [])}
    cats = [c for _, c in sorted(enumerate(cats), key=lambda x: (pos.get(x[1]['id'], len(pos) + x[0])))]
    save(coll, cats, 'Categories reordered')
    return cats


def merge(coll, from_ids, into_id):
    """Every post in the categories from_ids moves to into_id (in the same place: a main category stays main), and they go."""
    cats = listing(coll)
    into = by_id(coll, into_id)
    gone = [by_id(coll, i) for i in dict.fromkeys(from_ids or []) if i != into_id]
    if not gone:
        raise ValueError('Choose the categories to merge into this one')
    slugs = {c['slug'] for c in gone}
    n = _move_items(coll, lambda cs: [into['slug'] if x in slugs else x for x in cs], f'Merged into {into["name"]}')
    cats = [c for c in cats if c['slug'] not in slugs]
    save(coll, cats, f'Merged {", ".join(c["name"] for c in gone)} into {into["name"]}')
    for c in gone:
        _record_move(coll, c['slug'], into['id'], cats, c['id'])
    return {'moved': n, 'into': into, 'removed': [c['name'] for c in gone]}


def delete(coll, cid, move_to=''):
    """Delete a category. Its posts move to move_to (a category id), or keep their other categories (none left: uncategorised)."""
    cats = listing(coll)
    c = by_id(coll, cid)
    target = by_id(coll, move_to) if move_to else None
    if target and target['id'] == cid:
        raise ValueError('Choose another category to move the posts to')
    left_bare = any(it.get('categories') == [c['slug']] for it in B().items(coll))
    fallback = ''
    if not target and left_bare and c['slug'] != DEFAULT['slug']:
        fallback = ensure_default(coll)['slug']           # a post left with no category is in Uncategorised
        cats = listing(coll)
    def move(cs):
        if c['slug'] not in cs:
            return cs
        return [x for x in ((target['slug'] if target else '') if x == c['slug'] else x for x in cs) if x] or [fallback]
    n = _move_items(coll, move, f'Category {c["name"]} deleted')
    cats = [x for x in cats if x['id'] != cid]
    save(coll, cats, f'Category {c["name"]} deleted')
    _record_move(coll, c['slug'], target['id'] if target else '', cats, c['id'])
    return {'moved': n, 'to': target['name'] if target else ''}


def replace_all(coll, rows):
    """The older list editor sends the whole list ({slug, name, description, was}); fields it does not know are kept."""
    blog = B()
    cur = listing(coll)
    out, seen = [], set()
    for r in rows or []:
        s = blog.slugify(r.get('slug') or r.get('name'))
        if not s or s in seen:
            continue
        seen.add(s)
        was = blog.slugify(r.get('was') or '') or s
        base = next((c for c in cur if c['slug'] == was), None) or next((c for c in cur if c['slug'] == s), None) or {}
        c = norm({**base, 'slug': s, 'name': str(r.get('name') or blog.nice_name(s)).strip()[:80],
                  'description': str(r.get('description') if 'description' in r else base.get('description', '')).strip()[:600],
                  'id': base.get('id') or ('c' + secrets.token_hex(5))})
        out.append(c)
        if was != s:
            _move_items(coll, lambda cs, was=was, s=s: [s if x == was else x for x in cs], 'Category renamed')
    blog.sput(KEYS[coll], out, 'Blog categories')
    for r in rows or []:
        was, s = blog.slugify(r.get('was') or ''), blog.slugify(r.get('slug') or r.get('name'))
        if was and s and was != s:
            _record_move(coll, was, next(c['id'] for c in out if c['slug'] == s), out)
    return out


def ensure_default(coll):
    c = by_slug(coll, DEFAULT['slug'])
    if c:
        return c
    cats = listing(coll)
    c = norm({**DEFAULT, 'id': 'c' + secrets.token_hex(5)})
    cats.append(c)
    save(coll, cats, 'Category Uncategorised added')
    return c


def migrate():
    """Once: every post and resource gets a category. Posts without one go to Uncategorised, resources to their type
    (a guide to Guides). Categories posts use that were never in the list join it. Addresses do not change."""
    blog = B()
    if blog.sget(MIGRATED):
        return None
    moved = 0
    for coll in COLLS:
        cats = listing(coll)
        known = {c['slug'] for c in cats}
        for s in counts(coll):
            if s not in known:
                cats.append(norm({'slug': s, 'id': 'c' + secrets.token_hex(5)}))
                known.add(s)
        for it in blog.items(coll):
            if it.get('categories'):
                continue
            if coll == 'resources':
                name = TYPE_CATS.get(it.get('type'), 'Resources')
            else:
                name = DEFAULT['name']
            s = blog.slugify(name)
            if s not in known:
                cats.append(norm({'slug': s, 'name': name, 'id': 'c' + secrets.token_hex(5)}))
                known.add(s)
            blog.write_item(coll, {**it, 'categories': [s]}, 'Given a category')
            moved += 1
        if cats != listing(coll) or any('id' not in c for c in raw(coll) if isinstance(c, dict)):
            save(coll, cats, 'Categories set up')
    blog.sput(MIGRATED, {'time': blog.iso(), 'moved': moved}, 'Categories set up')
    return moved


# ---------------------------------------------------------------- addresses

def page_ids(st, rels):
    """{rel: lasting id} for the category and home pages among rels, so the URL registry follows a rename (and redirects)."""
    out = {}
    for coll in COLLS:
        b = re.escape(st['bases'][coll])
        ids = {c['slug']: c['id'] for c in listing(coll)}
        home = re.compile(rf'^{b}/(?:page/(\d+)/)?index\.html$')
        cat = re.compile(rf'^{b}/category/([^/]+)/(?:page/(\d+)/)?index\.html$')
        for rel in rels:
            m = home.match(rel)
            if m:
                out[rel] = f'bloghome:{coll}' + (f':{m.group(1)}' if m.group(1) else '')
                continue
            m = cat.match(rel)
            if m and m.group(1) in ids:
                out[rel] = f'blogcat:{coll}:{ids[m.group(1)]}' + (f':{m.group(2)}' if m.group(2) else '')
    return out


def target_of(coll, cid, st):
    """The address an old category address goes to: the category with that id, or the list's home."""
    b = st['bases'][coll]
    c = next((x for x in listing(coll) if x['id'] == cid), None) if cid else None
    return (f'/{b}/category/{c["slug"]}/', f'blogcat:{coll}:{c["id"]}') if c else (f'/{b}/', f'bloghome:{coll}')


def stubs(coll, st):
    """{rel: redirect page} at every old category address (a page that lives there now wins)."""
    blog = B()
    b = st['bases'][coll]
    live = {c['slug'] for c in listing(coll)}
    out = {}
    for old, cid in moves()[coll].items():
        if old in live:
            continue
        to, _ = target_of(coll, cid, st)
        out[f'{b}/category/{old}/index.html'] = blog.redirect_page(to)
    return out


def push_redirects(user=''):
    """Old category addresses answer 301 to where their posts went (merge, delete, rename), through the URL registry."""
    try:
        from features import _urls_core as core
    except Exception:
        return 0
    if not getattr(core, 'CTX', None):
        return 0
    blog = B()
    st = blog.settings()
    added = 0
    with core.lock:
        reg, rd = core.sync(user=user)
        cur = core.current_keys(reg)
        by_from = {x['from']: x for x in rd['rules']}
        for coll in COLLS:
            b = st['bases'][coll]
            live = {c['slug'] for c in listing(coll)}
            for old, cid in moves()[coll].items():
                if old in live:
                    continue
                frm = core.key_of_rel(f'{b}/category/{old}/index.html')
                to, pid = target_of(coll, cid, st)
                to = core.key_of_rel(to.strip('/') + '/index.html')
                if frm in cur or pid not in reg['pages'] or frm == to:
                    continue
                x = by_from.get(frm)
                if x and (x.get('kind') == 'manual' or (x.get('to') == to and x.get('code') == 301)):
                    continue
                if x:
                    x.update(to=to, code=301, page=pid, changed=core.now())
                else:
                    x = {'id': 'r' + secrets.token_hex(5), 'from': frm, 'to': to, 'code': 301, 'kind': 'auto', 'page': pid,
                         'created': core.now(), 'by': user or 'system', 'note': f'Category {old} moved'}
                    rd['rules'].append(x)
                    by_from[frm] = x
                added += 1
        if added:
            core.collapse(rd['rules'])
            core.save(core.RULES, rd)
            core.sync(user=user)
    return added
