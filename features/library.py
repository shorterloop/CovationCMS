"""Our components: menus made with the mega menu builder, heroes made with the hero builder, and putting a header
on every page.

A built menu is kept as its plan (what the builder edits) and the HTML it makes, under library/menus/<id>. The HTML
is library markup (data-lib="nav", data-lib-menu="<id>"), published with /cms-library.css and /cms-library.js.
"Use as the site header" makes it the shared part "header" (data-part) on every page: it replaces the part where a
page has it, else the page's own top <header>, else (when asked) goes in at the top of the body.
"""
import datetime
import re
from html.parser import HTMLParser

CTX = {}
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
UNSAFE = re.compile(r'<\s*(script|iframe|object|embed)\b|\son[a-z]+\s*=|javascript:', re.I)


def on_start(ctx):
    CTX['m'] = ctx


def _id(text):
    s = re.sub(r'[^a-z0-9]+', '-', str(text or '').lower()).strip('-')[:48]
    return s or 'menu'


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def _menus(ctx):
    out = []
    for k in ctx.store.keys('library/menus/'):
        m = ctx.store.get(k) or {}
        if m.get('id'):
            out.append(m)
    return sorted(out, key=lambda m: m.get('saved', ''), reverse=True)


def _clean_html(html):
    html = str(html or '').strip()
    if not html.startswith('<') or len(html) > 400_000:
        raise ValueError('That could not be read')
    if UNSAFE.search(html):
        raise ValueError('A menu or footer cannot hold scripts or event handlers')
    return html


class HeaderFinder(HTMLParser):
    """The page's own top header: the first <header> or library header not inside main, article or footer."""

    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.starts = [0] + [m.end() for m in re.finditer('\n', text)]
        self.stack, self.found, self.body, self.cur = [], None, None, None
        self.feed(text)
        self.close()

    def at(self):
        line, col = self.getpos()
        return self.starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag == 'body' and self.body is None:
            self.body = self.text.find('>', self.at()) + 1
        if tag in VOID:
            return
        a = dict(attrs)
        if self.cur:
            if tag == self.cur['tag']:
                self.cur['depth'] += 1
        elif self.found is None and (tag == 'header' or a.get('data-lib') == 'nav') \
                and not any(t in ('main', 'article', 'footer', 'aside', 'template') for t in self.stack):
            self.cur = {'tag': tag, 'depth': 1, 'start': self.at()}
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass
        if self.cur and tag == self.cur['tag']:
            self.cur['depth'] -= 1
            if self.cur['depth'] == 0:
                self.found = (self.cur['start'], self.text.find('>', self.at()) + 1)
                self.cur = None


def header_span(text):
    try:
        f = HeaderFinder(text)
        return f.found, f.body
    except Exception:
        return None, None


def as_part(html, name):
    """Mark the menu's root element as the shared part name."""
    m = re.match(r'\s*<([a-zA-Z][\w-]*)([^>]*)>', html)
    if not m:
        raise ValueError('That menu could not be read')
    attrs = re.sub(r'\sdata-part="[^"]*"', '', m.group(2))
    return html[:m.start(2)] + f' data-part="{name}"' + attrs + html[m.end(2):]


class IdFinder(HTMLParser):
    """Elements with an id in a header being replaced: the template's script may look them up."""

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.found = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id') and re.match(r'^[A-Za-z][\w:.-]*$', a['id']) and tag not in ('script', 'style', 'template', 'link', 'meta'):
            self.found.append((tag, a['id']))


def with_keep(new, old):
    """Keep empty stand-ins for the replaced header's ids (hidden), so the template's script still finds them."""
    try:
        ids = IdFinder(old).found
    except Exception:
        ids = []
    have = set(re.findall(r'\sid="([^"]+)"', new))
    keep = ''.join(f'<{t} id="{i}">' if t in VOID else f'<{t} id="{i}"></{t}>' for t, i in ids if i not in have)
    if not keep:
        return new
    i = new.rfind('</')
    return new[:i] + f'<div class="lib-keep" hidden aria-hidden="true">{keep}</div>' + new[i:]


def plan_header(ctx, html, name, add_missing):
    """What putting the header on every page would do: [(path, title, how, new_text)]."""
    out = []
    for p in ctx.pages():
        rel = ctx.rel_of(p)
        text = ctx.read(p)
        if '<html' not in text.lower():
            continue
        title = re.search(r'<title[^>]*>(.*?)</title>', text, re.S | re.I)
        title = re.sub(r'\s+', ' ', title.group(1)).strip() if title else rel
        part = ctx.find_parts(text).get(name)
        if part:
            out.append((rel, title, 'part', text[:part[0]] + with_keep(html, text[part[0]:part[1]]) + text[part[1]:]))
            continue
        found, body = header_span(text)
        if found:
            out.append((rel, title, 'header', text[:found[0]] + with_keep(html, text[found[0]:found[1]]) + text[found[1]:]))
        elif add_missing and body:
            out.append((rel, title, 'added', text[:body] + '\n' + html + text[body:]))
        else:
            out.append((rel, title, 'none', None))
    return out


class FooterFinder(HTMLParser):
    """The page's own bottom footer: the last <footer> or library footer not inside main, article, aside or another
    footer (a blog card's footer is not the site's)."""

    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.starts = [0] + [m.end() for m in re.finditer('\n', text)]
        self.stack, self.found, self.cur = [], None, None
        self.feed(text)
        self.close()

    def at(self):
        line, col = self.getpos()
        return self.starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        a = dict(attrs)
        if self.cur:
            if tag == self.cur['tag']:
                self.cur['depth'] += 1
        elif (tag == 'footer' or a.get('data-lib') == 'footer') \
                and not any(t in ('main', 'article', 'aside', 'template', 'footer', 'section') for t in self.stack):
            self.cur = {'tag': tag, 'depth': 1, 'start': self.at()}
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass
        if self.cur and tag == self.cur['tag']:
            self.cur['depth'] -= 1
            if self.cur['depth'] == 0:
                self.found = (self.cur['start'], self.text.find('>', self.at()) + 1)
                self.cur = None


def footer_span(text):
    try:
        return FooterFinder(text).found
    except Exception:
        return None


def plan_footer(ctx, html, name, add_missing):
    """What putting the footer on every page would do: [(path, title, how, new_text)]."""
    out = []
    for p in ctx.pages():
        rel = ctx.rel_of(p)
        text = ctx.read(p)
        if '<html' not in text.lower():
            continue
        title = re.search(r'<title[^>]*>(.*?)</title>', text, re.S | re.I)
        title = re.sub(r'\s+', ' ', title.group(1)).strip() if title else rel
        part = ctx.find_parts(text).get(name)
        if part:
            out.append((rel, title, 'part', text[:part[0]] + with_keep(html, text[part[0]:part[1]]) + text[part[1]:]))
            continue
        found = footer_span(text)
        end = text.lower().rfind('</body')
        if found:
            out.append((rel, title, 'footer', text[:found[0]] + with_keep(html, text[found[0]:found[1]]) + text[found[1]:]))
        elif add_missing and end >= 0:
            # above the scripts at the end of the body, so they still run after it
            m = re.search(r'(\s*<script\b[^>]*>(?:.|\n)*?</script>\s*)+$', text[:end], re.I)
            at = m.start() if m else end
            out.append((rel, title, 'added', text[:at] + '\n' + html + '\n' + text[at:]))
        else:
            out.append((rel, title, 'none', None))
    return out


# ---- routes

def get_menus(handler, login):
    handler.json({'menus': _menus(CTX['m'])})


def get_menu(handler, login):
    m = CTX['m'].store.get('library/menus/' + _id(handler.query().get('id')))
    if not m:
        return handler.fail('That menu is no longer here', 404)
    handler.json(m)


def post_menus(handler, login):
    ctx = CTX['m']
    b = handler.body_json()
    plan = b.get('menu') or {}
    if not isinstance(plan, dict):
        raise ValueError('That menu could not be read')
    name = str(plan.get('name') or 'Main menu').strip()[:80]
    mid = _id(plan.get('id') or name)
    if not plan.get('id'):                  # a new menu never replaces another one with the same name
        base, n = mid, 2
        while ctx.store.get('library/menus/' + mid):
            mid, n = f'{base}-{n}', n + 1
    html = _clean_html(b.get('html'))
    plan['id'], plan['name'] = mid, name
    html = re.sub(r'data-lib-menu="[^"]*"', f'data-lib-menu="{mid}"', html, count=1)
    rec = {'id': mid, 'name': name, 'menu': plan, 'html': html, 'user': login, 'saved': _now()}
    ctx.store.put('library/menus/' + mid, rec, note=f'Saved menu {name}')
    handler.json(rec)


def post_menus_delete(handler, login):
    ctx = CTX['m']
    mid = _id(handler.body_json().get('id'))
    ctx.store.delete('library/menus/' + mid, note=f'Deleted menu {mid}')
    handler.json({'ok': True})


# ---- heroes made with the hero builder: library/heroes/<id> = {id, name, hero (the plan), html, user, saved}

def _heroes(ctx):
    out = [ctx.store.get(k) or {} for k in ctx.store.keys('library/heroes/')]
    return sorted([h for h in out if h.get('id')], key=lambda h: h.get('saved', ''), reverse=True)


def get_heroes(handler, login):
    handler.json({'heroes': _heroes(CTX['m'])})


def get_hero(handler, login):
    h = CTX['m'].store.get('library/heroes/' + _id(handler.query().get('id')))
    if not h:
        return handler.fail('That hero is no longer here', 404)
    handler.json(h)


def post_heroes(handler, login):
    ctx = CTX['m']
    b = handler.body_json()
    plan = b.get('hero') or {}
    if not isinstance(plan, dict):
        raise ValueError('That hero could not be read')
    name = str(plan.get('name') or 'My hero').strip()[:80]
    hid = _id(plan.get('id') or name)
    if hid == 'menu':
        hid = 'hero'
    if not plan.get('id'):                  # a new hero never replaces another one with the same name
        base, n = hid, 2
        while ctx.store.get('library/heroes/' + hid):
            hid, n = f'{base}-{n}', n + 1
    html = str(b.get('html') or '').strip()
    if not html.startswith('<') or len(html) > 400_000:
        raise ValueError('That hero could not be read')
    if UNSAFE.search(html):
        raise ValueError('A hero cannot hold scripts, frames or event handlers')
    plan['id'], plan['name'] = hid, name
    html = re.sub(r'data-lib-hero="[^"]*"', f'data-lib-hero="{hid}"', html, count=1)
    rec = {'id': hid, 'name': name, 'hero': plan, 'html': html, 'user': login, 'saved': _now()}
    ctx.store.put('library/heroes/' + hid, rec, note=f'Saved hero {name}')
    handler.json(rec)


def post_heroes_delete(handler, login):
    ctx = CTX['m']
    hid = _id(handler.body_json().get('id'))
    ctx.store.delete('library/heroes/' + hid, note=f'Deleted hero {hid}')
    handler.json({'ok': True})


def post_header(handler, login):
    """Put a header on every page as the shared part. dryRun answers with what would change."""
    ctx = CTX['m']
    b = handler.body_json()
    name = re.sub(r'[^a-z0-9-]+', '-', str(b.get('part') or 'header').lower()).strip('-') or 'header'
    html = as_part(_clean_html(b.get('html')), name)
    plan = plan_header(ctx, html, name, bool(b.get('addMissing')))
    rows = [{'path': rel, 'title': title, 'how': how} for rel, title, how, _ in plan]
    if b.get('dryRun'):
        return handler.json({'pages': rows})
    changed = []
    for rel, title, how, text in plan:
        if text is None:
            continue
        p = ctx.site_path(rel, ctx.PAGE_EXT)
        if p and ctx.read(p) != text:
            ctx.write_text(p, text, login, 'site header')
            changed.append(rel)
    f = ctx.part_file(name)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(html, encoding='utf-8')
    ctx.store.log('edited', 'part:' + name, f'Put the menu on {len(changed)} page{"s" if len(changed) != 1 else ""} as the shared "{name}"')
    handler.json({'pages': rows, 'changed': changed})


def post_footer(handler, login):
    """Put a footer on every page as the shared part "footer". dryRun answers with what would change."""
    ctx = CTX['m']
    b = handler.body_json()
    name = re.sub(r'[^a-z0-9-]+', '-', str(b.get('part') or 'footer').lower()).strip('-') or 'footer'
    html = as_part(_clean_html(b.get('html')), name)
    plan = plan_footer(ctx, html, name, bool(b.get('addMissing')))
    rows = [{'path': rel, 'title': title, 'how': how} for rel, title, how, _ in plan]
    if b.get('dryRun'):
        return handler.json({'pages': rows})
    changed = []
    for rel, title, how, text in plan:
        if text is None:
            continue
        p = ctx.site_path(rel, ctx.PAGE_EXT)
        if p and ctx.read(p) != text:
            ctx.write_text(p, text, login, 'site footer')
            changed.append(rel)
    f = ctx.part_file(name)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(html, encoding='utf-8')
    ctx.store.log('edited', 'part:' + name, f'Put the footer on {len(changed)} page{"s" if len(changed) != 1 else ""} as the shared "{name}"')
    handler.json({'pages': rows, 'changed': changed})


ROUTES = {
    ('GET', 'library/menus'): ('site.view', get_menus),
    ('GET', 'library/menu'): ('site.view', get_menu),
    ('POST', 'library/menus'): ('blocks.manage', post_menus),
    ('POST', 'library/menus/delete'): ('blocks.manage', post_menus_delete),
    ('POST', 'library/header'): ('pages.edit', post_header),
    ('POST', 'library/footer'): ('pages.edit', post_footer),
    ('GET', 'library/heroes'): ('site.view', get_heroes),
    ('GET', 'library/hero'): ('site.view', get_hero),
    ('POST', 'library/heroes'): ('blocks.manage', post_heroes),
    ('POST', 'library/heroes/delete'): ('blocks.manage', post_heroes_delete),
}
