"""Social links from Settings > General > Social media profiles, on every page.

1. Library blocks mark their list of social links with data-cms-social ("icons" or "cards"). Every build and preview
   fills it with the site's own profiles, in the order of social.NETWORKS, with names people can hear ("Acme on
   LinkedIn"). A network without a profile is left out. With no profiles at all a built page hides the list (the
   preview keeps the samples, so the block can still be seen while it is being placed).
2. Share buttons (data-lib-share) get the page's own address when the site's address is known, so they work without
   scripts; library.js does the same in the browser.
3. "Show social links in the footer": when the site footer (the shared "footer" part, or the page's last <footer>
   outside main and article) has no social links yet, a small row of the profiles is added at its end. A footer that
   already links to a network (the theme's own icons, a library footer, a text link to the profile) is left alone,
   so a row is never doubled. The row takes the footer's own text colour, so it fits any theme.

The icons are the library's (admin/design/lib/social.js, read once): plain inline SVG, no scripts, nothing loaded from
the networks.
"""
import html
import pathlib
import re

import social
from features import _formkit as fk

CTX = None
HERE = pathlib.Path(__file__).resolve().parent
ICONS_JS = HERE.parent / 'admin' / 'design' / 'lib' / 'social.js'
KEY = 'socialFooter'
STYLES = ('round', 'plain', 'filled', 'brand')
ALIGNS = ('center', 'start')
SETTINGS_DEFAULTS = {KEY: {}}
LINE = re.compile(r"^\s*\['(\w+)', '([^']*)', '(#[0-9A-Fa-f]{6})', '(.*)'\],\s*$", re.M)
_nets = {'key': None, 'list': []}


def on_start(ctx):
    global CTX
    CTX = ctx
    fk.CTX['ctx'] = ctx


def nets():
    """[(id, label, colour, svg inner)] from the library's social.js."""
    try:
        st = ICONS_JS.stat()
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        return []
    if key != _nets['key']:
        _nets['key'], _nets['list'] = key, LINE.findall(ICONS_JS.read_text(encoding='utf-8'))
    return _nets['list']


def icon(nid):
    inner = next((n[3] for n in nets() if n[0] == nid), '')
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{inner}</svg>'


def label(nid):
    return next((n[1] for n in nets() if n[0] == nid), None) or dict((n[0], n[1]) for n in social.NETWORKS).get(nid, nid).split(' (')[0]


def profiles():
    """[(id, url)] of the networks with a profile, in the order of Settings."""
    got = CTX.settings().get('social') or {}
    return [(nid, got[nid]) for nid in social.IDS if str(got.get(nid) or '').startswith('https://')]


def site_name():
    return (CTX.settings().get('siteName') or '').strip() or 'Us'


def setting():
    s = CTX.settings().get(KEY) or {}
    on = s.get('on')
    return {'on': True if on is None else bool(on), 'chosen': on is not None,
            'style': s.get('style') if s.get('style') in STYLES else 'round',
            'align': s.get('align') if s.get('align') in ALIGNS else 'center'}


def handle_of(url):
    m = re.match(r'https?://(?:www\.|m\.)?([^/?#]+)(/[^?#]*)?', url)
    if not m:
        return ''
    host, parts = m.group(1), [p for p in (m.group(2) or '').split('/') if p]
    last = html.unescape(parts[-1]) if parts else host
    if last.startswith('@'):
        return last
    return '@' + last if re.match(r'(x|twitter|instagram|tiktok|threads|github|dribbble|medium|t)\.', host) else last


# ---------------------------------------------------------------- 1. data-cms-social lists in library blocks

def items(mode, links, site):
    out = []
    for nid, url in links:
        name = html.escape(f'{site} on {label(nid)}', quote=True)
        href = html.escape(url, quote=True)
        if mode == 'cards':
            out.append(f'<li><a class="lib-socials__card" href="{href}" data-net="{nid}" aria-label="{name}" rel="me noopener">'
                       f'<span class="lib-socials__tile">{icon(nid)}</span><span class="lib-socials__name">{html.escape(label(nid))}</span>'
                       f'<span class="lib-socials__handle">{html.escape(handle_of(url))}</span><span class="lib-socials__go">Follow</span></a></li>')
        else:
            out.append(f'<li><a class="lib-socials__a" href="{href}" data-net="{nid}" aria-label="{name}" rel="me noopener">'
                       f'{icon(nid)}<span class="lib-socials__label">{html.escape(label(nid))}</span></a></li>')
    return ''.join(out)


def fill_lists(text, env):
    if 'data-cms-social=' not in text:
        return text
    links, site = profiles(), site_name()
    if not links and env == 'preview':
        return text                          # the samples stay while there is nothing to show instead

    out, pos = [], 0
    for s, e, a in fk.find_blocks(text, 'data-cms-social'):
        el = text[s:e]
        open_tag = re.match(r'<[^>]+>', el).group(0)
        name = re.match(r'<([a-zA-Z][\w-]*)', open_tag).group(1)
        if links:
            new = open_tag + items(a.get('data-cms-social', 'icons'), links, site) + f'</{name}>'
        else:
            new = (open_tag if re.search(r'\shidden(\s|>|=)', open_tag) else open_tag[:-1] + ' hidden>') + f'</{name}>'
        out.append(text[pos:s])
        out.append(new)
        pos = e
    out.append(text[pos:])
    return ''.join(out)


# ---------------------------------------------------------------- 2. share buttons get the page's address

SHARE = {
    'x': 'https://x.com/intent/post?url={u}&amp;text={t}',
    'linkedin': 'https://www.linkedin.com/sharing/share-offsite/?url={u}',
    'facebook': 'https://www.facebook.com/sharer/sharer.php?u={u}',
    'whatsapp': 'https://wa.me/?text={t}%20{u}',
    'email': 'mailto:?subject={t}&amp;body={u}',
}


def page_url(rel):
    s = CTX.settings()
    base = (s.get('customDomain') and 'https://' + s['customDomain']) or s.get('siteUrl') or ''
    if not re.match(r'https?://', base or ''):
        return ''
    path = rel.replace('\\', '/')
    if path.endswith('index.html'):
        path = path[:-len('index.html')]
    elif path.endswith('.html') and s.get('cleanUrls', True):
        path = path[:-5]
    return base.rstrip('/') + '/' + path.lstrip('/')


def fill_share(text, rel, env):
    if 'data-lib-share' not in text or env == 'preview':
        return text
    url = page_url(rel)
    if not url:
        return text
    from urllib.parse import quote
    title = re.search(r'<title[^>]*>(.*?)</title>', text, re.S | re.I)
    t = quote(html.unescape(re.sub(r'\s+', ' ', title.group(1)).strip()) if title else '', safe='')
    u = quote(url, safe='')

    def one(m):
        tpl = SHARE.get(m.group(2))
        if not tpl:
            return m.group(0)
        return re.sub(r'\shref="[^"]*"', ' href="' + tpl.format(u=u, t=t) + '"', m.group(0), count=1)
    return re.sub(r'<a\b([^>]*?)\sdata-share="(\w+)"[^>]*>', one, text)


# ---------------------------------------------------------------- 3. the row in the site footer

def css():
    brand = ''.join(f'.cms-socialbar [data-net="{n[0]}"]{{--net:{n[2]}}}' for n in nets())
    return fk.min_css('''
.cms-socialbar { box-sizing: border-box; width: 100%; max-width: var(--cms-container, 1240px); margin: 0 auto; padding: 18px var(--cms-gutter, 24px) 22px; display: flex; justify-content: center; }
.cms-socialbar--start { justify-content: flex-start; }
.cms-socialbar__list { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 10px; justify-content: inherit; }
.cms-socialbar__list > li { margin: 0 !important; padding: 0 !important; list-style: none; }
.cms-socialbar__list > li::before { content: none; }
.cms-socialbar__a { box-sizing: border-box; display: inline-grid; place-items: center; width: 40px; height: 40px; border-radius: 999px; border: 1px solid color-mix(in srgb, currentColor 24%, transparent);
  color: inherit; opacity: .85; text-decoration: none; background: transparent; transition: opacity .15s, border-color .15s, background-color .15s, transform .15s; }
.cms-socialbar__a:hover { opacity: 1; border-color: currentColor; transform: translateY(-1px); }
.cms-socialbar__a:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; opacity: 1; }
.cms-socialbar__a svg { width: 18px; height: 18px; display: block; }
.cms-socialbar--plain .cms-socialbar__list { gap: 4px; }
.cms-socialbar--plain .cms-socialbar__a { border-color: transparent; }
.cms-socialbar--plain .cms-socialbar__a:hover { border-color: transparent; background: color-mix(in srgb, currentColor 10%, transparent); }
.cms-socialbar--filled .cms-socialbar__a { opacity: 1; border-color: transparent; background: var(--cms-accent, currentColor); color: var(--cms-on-accent, #fff); }
.cms-socialbar--brand .cms-socialbar__a { opacity: 1; border-color: transparent; background: var(--net, currentColor); color: #fff; }
.cms-socialbar--filled .cms-socialbar__a:hover, .cms-socialbar--brand .cms-socialbar__a:hover { filter: brightness(.9); }
@media (prefers-reduced-motion: reduce) { .cms-socialbar__a { transition: none; } .cms-socialbar__a:hover { transform: none; } }
''') + brand


def row(links, site, style='round', align='center'):
    lis = ''.join(f'<li><a class="cms-socialbar__a" href="{html.escape(url, quote=True)}" data-net="{nid}" '
                  f'aria-label="{html.escape(f"{site} on {label(nid)}", quote=True)}" rel="me noopener">{icon(nid)}</a></li>' for nid, url in links)
    return (f'<div class="cms-socialbar cms-socialbar--{style}{" cms-socialbar--start" if align == "start" else ""}" data-cms-socialbar>'
            f'<ul class="cms-socialbar__list" aria-label="{html.escape(site, quote=True)} on social media">{lis}</ul></div>')


def footer_span(text):
    part = CTX.find_parts(text).get('footer')
    if part:
        return part
    from features import library
    return library.footer_span(text)


HREF = re.compile(r'''<a\b[^>]*\shref\s*=\s*["']https?://(?:www\.|m\.)?([^/"'?#:]+)''', re.I)


def networks_linked(fragment):
    """Networks the fragment links to: icon links (social.found) and any link to a network's address."""
    seen = set(social.found(fragment))
    for m in HREF.finditer(fragment):
        host = m.group(1).lower()
        for nid, _l, _h, domains, _n in social.NETWORKS:
            if any(host == d or host.endswith('.' + d) for d in domains):
                seen.add(nid)
    return seen


def add_to_footer(text):
    st = setting()
    if not st['on'] or 'data-cms-socialbar' in text:
        return text
    links = profiles()
    if not links:
        return text
    span = footer_span(text)
    if not span:
        return text
    s, e = span
    foot = text[s:e]
    if 'data-cms-social' in foot:
        return text
    linked = networks_linked(foot)
    if linked:
        hide = bool(CTX.settings().get('socialHideMissing'))
        mine = {nid for nid, _ in links}
        if not hide or (linked & mine) or (linked - set(social.found(foot))):
            return text                       # the footer already links to social profiles: never a second row
    close = foot.rfind('</')
    if close < 0:
        return text
    at = s + close
    text = text[:at] + row(links, site_name(), st['style'], st['align']) + text[at:]
    return fk.add_to_head(text, f'<style data-cms-socialbar>{css()}</style>')


# ---------------------------------------------------------------- the build

def transform_html(text, rel, env, ctx):
    if '<' not in text or not fk.is_page(rel, text):
        return text
    text = fill_lists(text, env)
    text = fill_share(text, rel, env)
    return add_to_footer(text)


# ---------------------------------------------------------------- Settings > General: the switch and its preview

def get_settings(handler, login):
    st = setting()
    links = profiles()
    handler.json({**st, 'profiles': len(links), 'css': css(),
                  'icons': {n[0]: icon(n[0]) for n in nets()}, 'labels': {n[0]: n[1] for n in nets()},
                  'site': site_name()})


def post_settings(handler, login):
    b = handler.body_json()
    cur = CTX.settings().get(KEY) or {}
    new = dict(cur)
    if 'on' in b:
        new['on'] = bool(b['on'])
    if b.get('style') in STYLES:
        new['style'] = b['style']
    if b.get('align') in ALIGNS:
        new['align'] = b['align']
    fk.save_settings(KEY, new)
    get_settings(handler, login)


ROUTES = {
    ('GET', 'socialbar/settings'): ('settings.manage', get_settings),
    ('POST', 'socialbar/settings'): ('settings.manage', post_settings),
}
