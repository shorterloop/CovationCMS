"""The lists of posts and resources a theme wrote by hand, kept in step with the CMS when the site is built.

On the theme's blog home, resources page, category and author pages, every card that leads to a post is found (the biggest
element that leads to that one post only). Then, in the built page:
  - a post changed in the CMS (title, summary, picture, date, category) changes on its card
  - a post that is a draft again or deleted loses its card
  - a post written in the CMS gets a card, in its place by date: a copy of the theme's own card with the new post's words.
    What belongs to the copied post alone (its screenshots, its contents list) is left out
  - the counts next to categories and over the list follow

The drafts in site/ are not changed: the page editor shows the list as the theme wrote it, the preview and the site show it
filled in.
"""
import json
import re

from features import _theme_posts as tp
from features._theme_tree import Tree, apply, esc, open_tag, same

NOTHING = re.compile(r'\bnothing (?:is )?(?:here|filed|published)|\bno (?:posts|articles|resources) yet|not been published yet', re.I)
NOUN = r'(posts?|articles?|resources?|white papers?|guides?|e-?books?|reports?|case studies|case study)'
NOUN_TYPE = (('white paper', 'whitepaper'), ('guide', 'guide'), ('ebook', 'ebook'), ('e-book', 'ebook'), ('report', 'report'), ('case stud', 'case-study'))


def B():
    from features import blog
    return blog


class Site:
    """What a build needs to know about the posts, resources and the theme's list pages."""

    def __init__(self):
        blog = self.blog = B()
        st = self.st = blog.settings()
        ctx = blog.ctx
        self.live, self.by_rel, self.folders, self.lists = {}, {}, {}, {}
        held = tp.held()
        for coll in ('posts', 'resources'):
            self.live[coll] = blog.sorted_live(coll)
            for it in self.live[coll]:
                self.by_rel[it.get('page') or blog.url_of(coll, it, st).strip('/') + '/index.html'] = (coll, it)
        idx = tp.index_pages()
        self.cats = {rel: (coll, slug) for coll, m in idx['categories'].items() for slug, rel in m.items()}
        self.writers = {rel: slug for slug, rel in idx['authors'].items()}
        for rel, (coll, _it) in held.items():
            if coll in self.live and '/' in rel:
                self.folders[rel.split('/')[0]] = coll
        for c in self.live:
            if (ctx.SITE / st['bases'][c] / 'index.html').is_file():
                self.folders.setdefault(st['bases'][c], c)
        for folder, coll in self.folders.items():
            kind = tp.folder_kind(folder)
            self.lists[f'{folder}/index.html'] = (coll, 'type', kind[1]) if coll == 'resources' and folder != st['bases']['resources'] and kind else (coll, '', '')
            for d in tp.AUTHOR_DIRS:
                self.lists[f'{folder}/{d}/index.html'] = (coll, 'writers', '')
        for rel, (coll, slug) in self.cats.items():
            self.lists[rel] = (coll, 'cat', slug)
        for rel, slug in self.writers.items():
            self.lists[rel] = ('posts', 'writer', slug)
        self.renamed = [(coll, it) for coll, it in held.values() if it.get('was') and it['title'] != it['was'].get('title') and it['status'] == 'published']
        self.theme_items = bool(held)

    def wanted(self, coll, kind, value):
        lst = self.live[coll]
        if kind == 'cat':
            return [i for i in lst if value in (i.get('categories') or [])]
        if kind == 'writer':
            return [i for i in lst if value in (i.get('authors') or [])]
        if kind == 'type':
            return [i for i in lst if i.get('type') == value]
        return lst

    def gone(self, rel):
        """A link to a post that is not on the site any more."""
        p = rel.split('/')
        return len(p) == 3 and p[0] in self.folders and p[2] == 'index.html' and p[1] not in tp.NOT_ITEMS and rel not in self.by_rel \
            and not (self.blog.ctx.SITE / rel).is_file()


_site = {'key': None, 'site': None}


def site():
    blog = B()
    key = (blog._version[0], blog.ctx.settings().get('liveUrl'))
    if _site['key'] != key:
        _site.update(key=key, site=Site())
    return _site['site']


# ================================================================ cards

class Card:
    __slots__ = ('node', 'rel', 'coll', 'it')

    def __init__(self, node, rel, coll, it):
        self.node, self.rel, self.coll, self.it = node, rel, coll, it


def cards_of(t, main, base, s):
    """Every card on the page: the biggest element that leads to one post and no other."""
    at = {}
    for a in t.all('a', within=main):
        rel, frag = tp.rel_at(a.attrs.get('href'), base)
        if rel and rel != base and not frag and (rel in s.by_rel or s.gone(rel)):
            at.setdefault(rel, []).append(a)
    marks = [(a.s, rel) for rel, lst in at.items() for a in lst]
    h1 = t.first('h1', within=main)
    out, seen = [], set()
    for rel, anchors in at.items():
        for a in anchors:
            n = a
            for u in a.up():
                if u is main or not u.inside(main) or u.tag in ('section', 'main', 'nav', 'ul', 'ol', 'body') or (h1 is not None and h1.inside(u)):
                    break
                if any(r != rel and u.s <= x < u.e for x, r in marks):
                    break
                n = u
                if u.tag in ('article', 'li'):
                    break
            if n.s in seen or any(c.node.s <= n.s < c.node.e for c in out):
                continue
            seen.add(n.s)
            coll, it = s.by_rel.get(rel, (s.folders.get(rel.split('/')[0]), None))
            out = [c for c in out if not (n.s <= c.node.s < n.e)]
            out.append(Card(n, rel, coll, it))
    return sorted(out, key=lambda c: c.node.s)


def groups_of(cards):
    """Cards side by side in one element, of the same kind."""
    out = {}
    for c in cards:
        out.setdefault((c.node.parent.s, c.node.tag, (c.node.cls.split() or [''])[0]), []).append(c)
    return list(out.values())


def facts(coll, it, was=False):
    """What a card can say about an item. was: as the theme's card says it (before any change in the CMS)."""
    blog, st = B(), B().settings()
    src = {**it, **(it.get('was') or {})} if was and it.get('page') else it
    cat = (src.get('categories') or [''])[0]
    cat = '' if cat == 'uncategorised' else cat
    who = blog.author_of(src['authors'][0]) if coll == 'posts' and src.get('authors') else None
    return {'title': src.get('title') or '', 'excerpt': src.get('excerpt') or blog.clip(src.get('body'), 180), 'cover': src.get('cover') or '',
            'day': tp.day(src.get('publishAt')), 'minutes': src.get('minutes') or blog.reading_minutes(it), 'url': blog.url_of(coll, it, st),
            'cat': cat, 'catName': blog.cats.name_of(coll, cat) if cat else '', 'who': who, 'type': src.get('type') or '',
            'typeName': blog.RESOURCE_TYPES.get(src.get('type'), '') if coll == 'resources' else '', 'alt': it.get('coverAlt') or ''}


def words_set(t, n):
    return {same(t.text(x)) for x in [n, *n.walk()] if t.text(x)}


def refill(t, card, it, base, others=None):
    """The card's markup for the item it. others: the words on the other cards, to tell the theme's own words (the same on
    every card) from what belongs to one post. None: the card's own post was changed, so nothing is left out."""
    blog, n0 = B(), card.node
    old = facts(card.coll, card.it, was=True)
    new = facts(card.coll, it)
    copy = it is not card.it
    edits, dead = [], []
    title, summed, pictured = same(old['title']), False, False
    theme_words = set.intersection(*others) if others else None
    fresh_cover = new['cover'] or ((blog.sget('seo/settings', {}) or {}).get('site') or {}).get('image') or ''

    def drop(n):
        """n, and what held only n."""
        while n.parent is not None and n is not n0 and n.parent is not n0 and len(n.parent.kids) == 1 and not t.own(n.parent):
            n = n.parent
        if n is not n0:
            dead.append(n)
            edits.append((n.s, n.e, ''))

    for n in [n0, *n0.walk()]:
        if any(n.inside(d) for d in dead):
            continue
        change = {}
        if 'data-search' in n.attrs and copy:
            change['data_search'] = ' '.join(x for x in (new['title'], new['excerpt'], new['catName']) if x).lower()
        if 'data-type' in n.attrs and copy and new['type'] != old['type']:
            change['data_type'] = new['type']
        href = n.attrs.get('href') if n.tag == 'a' else None
        if href:
            rel, frag = tp.rel_at(href, base)
            if rel == card.rel and not frag and copy:
                change['href'] = new['url']
            elif rel in site().cats or (rel.split('/')[-3:-2] or [''])[0] in tp.CAT_DIRS:
                if new['cat'] != old['cat']:
                    if not new['cat']:
                        drop(n)
                        continue
                    change['href'] = tp.category_url(card.coll, new['cat'])
            elif rel in site().writers and new['who'] and old['who'] and new['who']['slug'] != old['who']['slug']:
                change['href'] = tp.author_url(new['who']['slug'])
        if n.tag in ('ol', 'ul') and copy:
            rows = [k for k in n.kids if k.tag == 'li']
            links = [t.first('a', within=k) for k in rows]
            if rows and all(a is not None and tp.rel_at(a.attrs.get('href'), base) == (card.rel, tp.rel_at(a.attrs.get('href'), base)[1]) and tp.rel_at(a.attrs.get('href'), base)[1]
                            for a in links):
                heads = [h for h in blog.heading_ids(it.get('body') or '')[1] if h[0] == 2][:6]
                if len(heads) < 2:
                    box = n.parent if n.parent is not n0 and len(n.parent.kids) <= 2 else n
                    drop(box)
                else:
                    a = links[0]
                    edits.append((n.o, n.c, ''.join(t.src[rows[0].s:a.s] + open_tag(t, a, href=f'{new["url"]}#{hid}') + esc(w) + t.src[a.c:rows[0].e] for _l, hid, w in heads)))
                    dead.append(n)
                continue
        if n.tag == 'img':
            face = old['who'] and (same(n.attrs.get('alt')) == same(old['who']['name']) or any(u.tag == 'a' and tp.rel_at(u.attrs.get('href'), base)[0] in site().writers for u in n.up() if u.inside(n0)))
            if face:
                if new['who'] and old['who'] and new['who']['slug'] != old['who']['slug']:
                    if new['who'].get('avatar'):
                        edits.append((n.s, n.o, open_tag(t, n, src=new['who']['avatar'], srcset=None)))
                    else:
                        edits.append((n.s, n.o, ''))
                continue
            if not pictured:
                pictured = True
                if new['cover'] != old['cover']:
                    if fresh_cover:
                        size = re.findall(r'\d+', blog.size_attrs(fresh_cover) or '')
                        dims = {'width': size[0], 'height': size[1]} if len(size) == 2 else {}
                        edits.append((n.s, n.o, open_tag(t, n, src=fresh_cover, alt=new['alt'] if n.attrs.get('alt') else '', srcset=None, sizes=None, **dims)))
                    else:
                        drop(n)
            elif copy:
                fig = next((u for u in n.up() if u.inside(n0) and u is not n0 and u.tag in ('figure', 'picture')), n)
                if not any(same(t.text(x)) == title for x in fig.walk()):
                    drop(fig)
            continue
        if change:
            edits.append((n.s, n.o, open_tag(t, n, **change)))
        words = t.text(n)
        if not words or n is n0 and n.tag != 'a':
            continue
        w = same(words)
        leaf = not any(t.text(k) for k in n.kids)
        if w == title:
            if not any(same(t.text(k)) == title for k in n.kids) and (copy or new['title'] != old['title']):
                edits.append((n.o, n.c, esc(new['title'])))
            continue
        if n.tag in ('p', 'span', 'div') and not summed and (w == same(old['excerpt']) or copy and leaf and n.tag == 'p' and len(words) >= 30):
            summed = True
            if copy or new['excerpt'] != old['excerpt']:
                if new['excerpt']:
                    edits.append((n.o, n.c, esc(new['excerpt'])))
                else:
                    drop(n)
            continue
        if n.tag == 'time' and new['day']:
            if tp.day(n.attrs.get('datetime')) and new['day'] != old['day']:
                edits.append((n.s, n.o, open_tag(t, n, datetime=new['day'].isoformat())))
        if leaf and old['catName'] and w == same(old['catName']):
            if new['cat'] != old['cat']:
                if new['cat']:
                    edits.append((n.o, n.c, esc(new['catName'])))
                else:
                    drop(n)
            continue
        if leaf and old['who'] and w == same(old['who']['name']):
            if new['who'] and new['who']['slug'] != old['who']['slug']:
                edits.append((n.o, n.c, esc(new['who']['name'])))
            continue
        if leaf and old['typeName'] and w == same(old['typeName']):
            if new['typeName'] != old['typeName']:
                edits.append((n.o, n.c, esc(new['typeName'])))
            continue
        done = False
        for a, b in t.own(n):
            was = t.src[a:b]
            now_ = tp.redate(was, old['day'], new['day'])
            dated = bool(old['day'] and any(f(old['day']) in was for f in tp.DATE_FORMS))
            timed = re.search(r'\b\d{1,3}\s*min\b', was)
            if timed and (copy or new['minutes'] != old['minutes']):
                now_ = re.sub(r'\b\d{1,3}(\s*min\b)', lambda m: f'{new["minutes"]}{m.group(1)}', now_, count=1)
            done = done or dated or bool(timed)
            if now_ != was:
                edits.append((a, b, now_))
        if copy and leaf and not done and theme_words is not None and w not in theme_words:
            drop(n)
    # What is left with nothing in it (a frame whose pictures all went) goes too.
    for n in sorted((n for n in n0.walk() if n.kids and not any(n.inside(d) for d in dead)), key=lambda n: n.s):
        if not any(n.inside(d) for d in dead) and not t.own(n) and all(any(k.inside(d) for d in dead) for k in n.walk() if not k.kids):
            edits[:] = [x for x in edits if not (n.s <= x[0] and x[1] <= n.e)]
            dead.append(n)
            edits.append((n.s, n.e, ''))
    s, e = n0.s, n0.e
    return apply(t.src[s:e], [(a - s, b - s, x) for a, b, x in edits if s <= a and b <= e])


# ================================================================ the page

def sync(text, rel):
    """The page with its lists as the CMS has them."""
    if '<a' not in text:
        return text
    s = site()
    if not s.theme_items:
        return text
    spec = s.lists.get(rel)
    if not spec and not any(it['slug'] in text for _c, it in s.renamed):
        return text
    t = Tree(text)
    main = tp.main_of(t)
    cards = cards_of(t, main, rel, s)
    if not spec:                                   # any other page: a link to a post that has a new title says the new title
        edits = [(c.node.s, c.node.e, retitle(t, c)) for c in cards if c.it and any(c.it is it for _c, it in s.renamed)]
        return apply(text, edits) if edits else text
    coll, kind, value = spec
    groups = groups_of(cards)
    edits, touched = [], False
    main_group = max((g for g in groups if any(c.coll == coll for c in g)), key=lambda g: (len(g), len(t.outer(g[0].node))), default=None) if kind != 'writers' else None
    wanted = s.wanted(coll, kind, value)
    for g in groups:
        live = [c for c in g if c.it is not None]
        want = []
        if g is main_group:
            want = wanted
        elif kind == 'writers' and live and len({(c.it.get('authors') or [''])[0] for c in live}) == 1:
            want = s.wanted('posts', 'writer', (live[0].it.get('authors') or [''])[0])
        elif len(g) == 1 and re.search(r'\b(?:latest|newest)\b', t.text(g[0].node), re.I) and wanted:
            first = wanted[0]
            c = g[0]
            if c.it is None:
                model = next((x for x in cards if x.it is not None and x.coll == coll), None)
                if model is None:
                    continue
                c.it = {**model.it, 'was': None}
            if first is not c.it:
                edits.append((c.node.s, c.node.e, refill(t, c, first, rel)))
                touched = True
                continue
        shown = {id(c.it) for c in live}
        extra = [i for i in want if id(i) not in shown]
        new = []
        for c in g:
            if c.it is None or g is main_group and left(c.it, kind, value):
                touched = True
                continue
            new.append((c.it, refill(t, c, c.it, rel) if changed(c.it) else t.outer(c.node)))
        if extra and live:
            touched = True
            model = live[0]
            others = [words_set(t, c.node) for c in live if c is not model] or others_for(s, coll, model, t, rel)
            falls = all((a.it.get('publishAt') or '') >= (b.it.get('publishAt') or '') for a, b in zip(live, live[1:]))
            for it in extra:
                made = refill(t, model, it, rel, others or [words_set(t, model.node)])
                i = next((k for k, (x, _m) in enumerate(new) if (x.get('publishAt') or '') < (it.get('publishAt') or '')), len(new)) if falls else 0
                new.insert(i, (it, made))
        body = ''.join(m for _i, m in new)
        s0, e0 = g[0].node.s, g[-1].node.e
        if len(g) > 1 and any(t.src[a.node.e:b.node.s].strip() for a, b in zip(g, g[1:])):      # something sits between the cards: one by one
            extra_html = ''.join(m for i, m in new if id(i) not in shown)
            for k, c in enumerate(g):
                own = next((m for i, m in new if i is c.it), '')
                edits.append((c.node.s, c.node.e, (extra_html if k == 0 else '') + own))
        elif body != t.src[s0:e0]:
            edits.append((s0, e0, body))
    if main_group is None and wanted and kind in ('cat', 'writer', 'type', ''):
        filled = fill_empty(t, main, s, coll, wanted, rel)
        if filled:
            edits += filled
            touched = True
    text = listed(apply(text, edits) if edits else text, rel, s, coll, wanted)
    return counts(text, rel, s, spec) if touched or len(wanted) != len([i for i in wanted if i.get('page')]) else text


LD = re.compile(r'(<script\b[^>]*application/ld\+json[^>]*>)(.*?)(</script>)', re.S | re.I)


def listed(text, rel, s, coll, wanted):
    """The list's structured data (what search engines read: blogPost, itemListElement) names the same posts as the list."""
    def entry_rel(x):
        at = x.get('url') or (x.get('item') if isinstance(x.get('item'), str) else (x.get('item') or {}).get('url')) or x.get('@id') if isinstance(x, dict) else ''
        return tp.rel_at(str(at).split('#')[0], rel)[0] if at else ''

    def named(x, it, fresh):
        """The entry x for the post it. fresh: x belongs to another post."""
        box = x['item'] if isinstance(x.get('item'), dict) else x
        url = s.blog.absu(s.blog.url_of(coll, it, s.st))
        old = box.get('url') or x.get('item') or ''
        out = json.loads(json.dumps(x))
        box = out['item'] if isinstance(out.get('item'), dict) else out
        for k in ('headline', 'name'):
            if k in box:
                box[k] = it['title']
        if 'description' in box:
            box['description'] = it.get('excerpt') or s.blog.clip(it.get('body'), 180)
        if 'datePublished' in box:
            box['datePublished'] = str(it.get('publishAt') or '')[:10]
        if fresh:
            for k in ('dateModified', 'image', 'wordCount', 'keywords', 'articleSection'):
                box.pop(k, None)
            if it.get('cover'):
                box['image'] = s.blog.absu(it['cover'])
            if 'author' in box:
                who = [s.blog.author_of(a) for a in it.get('authors') or []]
                box['author'] = [{'@type': 'Person', 'name': a['name'], 'url': s.blog.absu(tp.author_url(a['slug']))} for a in who]
            out = json.loads(json.dumps(out).replace(json.dumps(old)[1:-1], json.dumps(url)[1:-1])) if old else out
        return out

    def walk(x):
        if isinstance(x, list):
            return [walk(y) for y in x]
        if not isinstance(x, dict):
            return x
        x = {k: walk(v) for k, v in x.items()}
        for k in ('blogPost', 'itemListElement', 'hasPart'):
            lst = x.get(k)
            if not isinstance(lst, list) or x.get('@type') == 'BreadcrumbList':
                continue
            have = {entry_rel(y) for y in lst}
            if not any(r in s.by_rel or s.gone(r) for r in have if r):
                continue
            new = []
            for y in lst:
                r = entry_rel(y)
                it = s.by_rel.get(r, (None, None))[1]
                if s.gone(r):
                    continue
                new.append(named(y, it, False) if it and changed(it) else y)
            model = next((y for y in lst if entry_rel(y) in s.by_rel or s.gone(entry_rel(y))), None)
            rels = {id(i): r for r, (_c, i) in s.by_rel.items()}
            new = [named(model, it, True) for it in wanted if rels.get(id(it)) not in have] + new
            for i, y in enumerate(new, 1):
                if isinstance(y, dict) and 'position' in y:
                    y['position'] = i
            x[k] = new
        return x

    def one(m):
        if not re.search(r'"(?:blogPost|itemListElement|hasPart)"', m.group(2)):
            return m.group(0)
        try:
            data = json.loads(m.group(2))
        except ValueError:
            return m.group(0)
        new = walk(data)
        return m.group(0) if new == data else m.group(1) + json.dumps(new, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + m.group(3)
    return LD.sub(one, text)


def left(it, kind, value):
    """The item was in this category (or by this author, of this type) when the theme came, and is not any more."""
    field = {'cat': 'categories', 'writer': 'authors', 'type': 'type'}.get(kind)
    was = (it.get('was') or {}).get(field) if field else None
    now = it.get(field) if field else None
    return bool(was) and (value in was and value not in (now or []) if isinstance(was, list) else was == value and now != value)


def changed(it):
    was = it.get('was') or {}
    return any(k in was and (was[k] or '') != (it.get(k) or '') for k in ('title', 'excerpt', 'cover', 'categories', 'authors', 'publishAt', 'minutes', 'type'))


def retitle(t, c):
    old, edits = same(c.it['was']['title']), []
    n0 = c.node
    for n in [n0, *n0.walk()]:
        if same(t.text(n)) == old and not any(same(t.text(k)) == old for k in n.kids):
            edits.append((n.o - n0.s, n.c - n0.s, esc(c.it['title'])))
    return apply(t.outer(n0), edits)


_pages = {}


def list_tree(s, rel):
    f = B().ctx.SITE / rel
    try:
        sig = f.stat().st_mtime_ns
    except OSError:
        return None
    if _pages.get(rel, (0,))[0] != sig:
        _pages[rel] = (sig, Tree(B().ctx.read(f)))
    return _pages[rel][1]


def others_for(s, coll, model, t, rel):
    """The words on cards like this one on the theme's other list pages, when this page has only one."""
    first = (model.node.cls.split() or [''])[0]
    for other, spec in s.lists.items():
        if other == rel or spec[0] != coll:
            continue
        o = list_tree(s, other)
        if o is None:
            continue
        same_kind = [c for c in cards_of(o, tp.main_of(o), other, s) if c.node.tag == model.node.tag and (c.node.cls.split() or [''])[0] == first and c.it is not model.it]
        if same_kind:
            return [words_set(o, c.node) for c in same_kind]
    return []


def fill_empty(t, main, s, coll, wanted, rel):
    """A category the theme made with nothing in it, now that it has a post: the list from a category page that has one."""
    hole = next((n for n in t.all('div', 'section', 'p', within=main) if re.search(r'\bempty|-empty\b', n.cls) or n.tag == 'p' and NOTHING.search(t.text(n)) and not tp.has_up(n, 'header')), None)
    if hole is None:
        return []
    for other, spec in s.lists.items():
        if other == rel or spec[0] != coll or spec[1] == 'writers':
            continue
        o = list_tree(s, other)
        if o is None:
            continue
        om = tp.main_of(o)
        gs = [g for g in groups_of(cards_of(o, om, other, s)) if any(c.it is not None for c in g)]
        if not gs:
            continue
        g = max(gs, key=lambda g: (len(g), len(o.outer(g[0].node))))
        model = next(c for c in g if c.it is not None)
        box = model.node.parent
        others = [words_set(o, c.node) for c in g if c is not model and c.it is not None] or others_for(s, coll, model, o, other) or [words_set(o, model.node)]
        html = ''.join(refill(o, model, it, other, others) for it in wanted)
        edits = [(hole.s, hole.e, tp.rooted(o.src[box.s:box.o] + html + o.src[box.c:box.e], other))]
        if spec[1] == 'cat':                                  # "Nothing here yet" over the list: the words the other category has there
            for n in t.all('h2', 'h3', 'p', within=main):
                if n.inside(hole) or not NOTHING.search(t.text(n)):
                    continue
                twin = next((x for x in o.all(n.tag, within=om) if x.cls == n.cls and not NOTHING.search(o.text(x))
                             and (not n.attrs.get('id') or x.attrs.get('id') == n.attrs['id'])
                             and (x.parent.cls if x.parent else '') == (n.parent.cls if n.parent else '')), None)
                if twin is not None:
                    edits.append((n.o, n.c, o.inner(twin)))
        return edits
    return []


def counts(text, rel, s, spec):
    """'3 posts', the number next to a category, and 'Newest Mar 10, 2026'."""
    t = Tree(text)
    main = tp.main_of(t)
    coll, kind, value = spec
    edits = []
    h1 = t.first('h1', within=main)

    def scope(n):
        """The category or author a number is about: the nearest element that leads to just one of them."""
        for u in [n, *n.up()]:
            if not u.inside(main) or u is main or u.tag in ('section', 'header') or h1 is not None and h1.inside(u):
                break
            found = {tp.rel_at(a.attrs.get('href'), rel)[0] for a in ([u] if u.tag == 'a' else t.all('a', within=u))}
            lists = {r for r in found if r in s.lists}
            if len(lists) == 1 and u.tag in ('a', 'li', 'article', 'tr', 'div'):
                return s.lists[lists.pop()]
            if len(lists) > 1:
                break
        return spec

    def total(sp, noun=''):
        lst = s.wanted(*sp)
        typ = next((x for w, x in NOUN_TYPE if noun.lower().startswith(w)), '')
        return len([i for i in lst if i.get('type') == typ]) if typ and sp[0] == 'resources' else len(lst)

    def put(s0, e0, words, n):
        edits.append((s0, e0, words))

    # A row for each category, with its number and maybe a bar: one that said "Nothing filed yet" gets the words of the others.
    rows = [(n, scope(n), re.fullmatch(r'\s*\d+\s+' + NOUN + r'\s*', t.text(n), re.I), n.parent) for n in main.walk()
            if not n.kids and (NOTHING.search(t.text(n)) or re.fullmatch(r'\s*\d+\s+' + NOUN + r'\s*', t.text(n), re.I))]
    rows = [x for x in rows if x[1] != spec and x[1][1] == 'cat']
    full = next((x for x in rows if x[2]), None)
    most = max([total(x[1]) for x in rows] or [0])
    if full:
        for n, sp, said, box in rows:
            k, noun = total(sp), full[2].group(1)
            if not said and k and n.tag == full[0].tag:
                put(n.o, n.c, f'{k} {number(noun, k)}', n)
                if box.cls != full[3].cls and set(box.cls.split()) > set(full[3].cls.split()):
                    put(box.s, box.o, open_tag(t, box, **{'class': full[3].cls}), box)
            for b in box.walk():
                bar = re.fullmatch(r'\s*(--[\w-]+|width)\s*:\s*[\d.]+%\s*;?\s*', b.attrs.get('style') or '')
                if bar and most:
                    put(b.s, b.o, open_tag(t, b, style=f'{bar.group(1)}:{round(100 * k / most)}%'), b)

    for n in main.walk():
        if n.tag in ('script', 'style', 'svg') or tp.has_up(n, 'svg'):
            continue
        if n.tag == 'a' and n.kids and tp.rel_at(n.attrs.get('href'), rel)[0] in s.lists:
            last = n.kids[-1]
            if not last.kids and re.fullmatch(r'\d+', t.text(last)):
                sp = s.lists[tp.rel_at(n.attrs['href'], rel)[0]]
                if sp[1] != 'writers':
                    put(last.o, last.c, str(total(sp)), n)
                continue
        for a, b in t.own(n):
            was = t.src[a:b]
            m = re.fullmatch(r'(\s*)(\d+)(\s+)' + NOUN + r'(\s*(?:so far)?\s*)', was, re.I)
            if m:
                k = total(scope(n), m.group(4))
                put(a, b, f'{m.group(1)}{k}{m.group(3)}{number(m.group(4), k)}{m.group(5)}', n)
        if n.tag in ('strong', 'b', 'span') and not n.kids and re.fullmatch(r'\s*\d+\s*', t.inner(n)):
            m = re.match(r'\s*' + NOUN + r'\b', t.src[n.e:n.e + 40], re.I)
            if m:
                k = total(scope(n), m.group(1))
                put(n.o, n.c, str(k), n)
                a = n.e + m.start(1)
                put(a, a + len(m.group(1)), number(m.group(1), k), n)
        if re.search(r'\b(?:newest|latest|updated)\b', t.src[max(0, n.s - 24):n.s], re.I) and not n.kids and not any(u.tag == 'a' for u in n.up()):
            lst = s.wanted(*spec)
            if lst and n.tag in ('strong', 'b', 'span', 'time'):
                for it in [i for i in lst if i.get('page')] + [x for _c, x in s.by_rel.values()]:
                    new = tp.redate(t.inner(n), tp.day(it.get('publishAt')), tp.day(lst[0].get('publishAt')))
                    if new != t.inner(n):
                        put(n.o, n.c, new, n)
                        break
    return apply(text, edits) if edits else text


def number(noun, n):
    """'post' or 'posts', as the number asks, in the case it was written."""
    low = noun.lower()
    one = 'case study' if low.startswith('case stud') else low.rstrip('s')
    many = 'case studies' if one == 'case study' else one + 's'
    out = one if n == 1 else many
    return out.capitalize() if noun[:1].isupper() else out
