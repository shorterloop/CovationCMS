"""web2's frame around every page: the header with its menus, the mobile drawer, the footer, the
cookie note, the theme switch; plus the design tokens, and the treatment of forms and embeds.

The header, its mega menus and the drawer are web1's (web1/index.html), word for word, with links
pointed at web2's pages. The footer's wording comes from the copy of shorterloop.com. The theme
switch sits in the footer, so the header stays identical to web1's.
"""
import json
import os
import re
from html import escape

from . import dom
from . import icons as I

LIVE = 'https://shorterloop.com'
SHELL_ASSETS = []
ASSET = None  # set by build.py: copies an image into web2 and returns its path
TOKENS_LIGHT = {}


# ---- tokens -------------------------------------------------------------------------------------------

def _scss_to_css(src, palette, scss_vars):
    out = []
    for line in src.splitlines():
        # strip // comments outside strings and url()
        i = 0
        q = None
        depth = 0
        cut = None
        while i < len(line):
            c = line[i]
            if q:
                if c == q:
                    q = None
            elif c in '"\'':
                q = c
            elif c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
            elif c == '/' and line[i:i + 2] == '//' and depth == 0:
                cut = i
                break
            i += 1
        out.append(line[:cut] if cut is not None else line)
    s = '\n'.join(out)
    s = re.sub(r'@use[^;]*;|@import[^;]*;', '', s)
    s = re.sub(r'@function[^{]*\{[^}]*\}', '', s)
    s = re.sub(r'#\{brand\((\d+)\)\}', lambda m: palette[m.group(1)], s)
    s = re.sub(r'#\{\$([\w-]+)\}', lambda m: scss_vars[m.group(1)], s)

    def _rgba(m):
        c, a = m.group(1).strip(), m.group(2).strip()
        bm = re.match(r'brand\((\d+)\)', c)
        if bm:
            c = palette[bm.group(1)]
        c = c.lstrip('#')
        if len(c) == 3:
            c = ''.join(ch * 2 for ch in c)
        return 'rgba(%d, %d, %d, %s)' % (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)
    s = re.sub(r'#\{rgba\(((?:brand\(\d+\))|#[0-9a-fA-F]{3,6}),\s*([\d.]+)\)\}', _rgba, s)
    s = re.sub(r'#\{brand\((\d+)\)\}|brand\((\d+)\)', lambda m: palette[m.group(1) or m.group(2)], s)
    s = s.replace('body.dark-theme,\n', '').replace('body.dark-theme,', '')
    return s


def write_tokens(frontend, dest):
    src_dir = os.path.join(frontend, 'projects', 'covation', 'src')
    var_src = open(os.path.join(src_dir, 'variable.scss')).read()
    pal = re.search(r'\$brandPalette:\s*\(([\s\S]*?)contrast', var_src).group(1)
    palette = dict(re.findall(r'(\d+):\s*(#[0-9a-fA-F]{6})', pal))
    scss_vars = {}
    for name in ('fontRegular', 'fontMono', 'btn-border-radius', 'btn-min-height'):
        m = re.search(r'\$' + re.escape(name) + r':\s*([^;]+);', var_src)
        scss_vars[name] = m.group(1).strip()
    tokens = _scss_to_css(open(os.path.join(src_dir, 'theme', '_tokens.scss')).read(), palette, scss_vars)
    from . import css as C
    items = C.parse(tokens)
    for it in items:
        if isinstance(it, C.Rule) and any(s.startswith(':root') for s in it.selectors):
            for p, v, _ in it.decls:
                TOKENS_LIGHT.setdefault(p, v)
    app = C.write(items)
    open(dest, 'w').write(
        '/* Design tokens of the Angular app (frontend/projects/covation/src/theme/_tokens.scss),\n'
        '   compiled to CSS by tools/build.py; then web2\'s own scale for a marketing site. Generated. */\n'
        + unzoom(app + '\n' + WEB2_TOKENS + '\n' + mirror_tokens(set(TOKENS_LIGHT))) + '\n')


# web2's additions. Type: the app's 12-24px scale plus display sizes for a marketing site.
# Sizes and spacing are kept as compact as web1's: its 1320px container, and short section padding.
WEB2_TOKENS = """
/* ---- web2: type scale (ten steps) ---- */
:root{
  --fs-12:.75rem;--fs-13:.8125rem;--fs-14:.875rem;--fs-16:1rem;--fs-18:1.125rem;--fs-20:1.25rem;
  --fs-h3:clamp(1.125rem,1rem + .4vw,1.375rem);
  --fs-h2:clamp(1.5rem,1.15rem + 1.15vw,2.125rem);
  --fs-h1:clamp(1.875rem,1.3rem + 2vw,3rem);
  --fs-display:clamp(2.125rem,1.3rem + 3.2vw,3.75rem);
  --lh-display:1.05;--lh-heading:1.15;--lh-body:1.5;
  --measure:68ch;
  /* layout */
  --container:1320px;--container-narrow:760px;
  --gutter:clamp(16px,4vw,40px);
  --header-h:64px;
  --section-y:clamp(40px,4vw,56px);
  --section-gap:clamp(24px,3vw,40px);
  /* the copy's own token names, pointed at web2's */
  --font-headline:var(--font-sans);--font-display:var(--font-sans);--font-body:var(--font-sans);
  --font-heldane-display:var(--font-sans);--font-instrument-sans:var(--font-sans);
  --fw-regular:400;--fw-medium:500;--fw-semibold:600;--fw-display:600;--fw-heading:600;--fw-strong:600;
  --tracking-display:var(--tracking-title);--tracking-tight:var(--tracking-title);--tracking-caps:var(--tracking-overline);
  --text-display:var(--fs-display);--text-h1:var(--fs-h1);--text-h2:var(--fs-h2);--text-h3:var(--fs-h3);
  --text-h4:var(--fs-18);--text-lead:var(--fs-18);--text-body:var(--fs-16);--text-small:var(--fs-14);
  --text-meta:var(--fs-13);--text-eyebrow:var(--fs-12);--text-label:var(--fs-13);--text-stat:var(--fs-h2);
  --text-display-xl:var(--fs-display);--text-display-l:var(--fs-h1);--text-display-m:var(--fs-h2);
  --text-heading-1:var(--fs-h2);--text-heading-2:var(--fs-h3);--text-heading-3:var(--fs-18);
  --text-body-l:var(--fs-18);--text-body-s:var(--fs-14);--text-caption:var(--fs-12);--text-code:var(--fs-13);
  --lh-display-xl:1.05;--lh-display-l:1.1;--lh-display-m:1.15;--lh-heading-1:1.25;--lh-heading-2:1.25;
  --lh-heading-3:1.4;--lh-body-l:1.55;--lh-body-s:1.5;--lh-label:1.4;--lh-caption:1.4;--lh-code:1.5;
  --section-padding:var(--section-y);
  --hero-padding-top:clamp(32px,4vw,56px);--hero-padding-bottom:clamp(32px,4vw,56px);
  --container-max:var(--container);--container-narrow-max:var(--container-narrow);
  --visual-wide:min(94vw,1400px);
  --radius-xs:var(--radius-md);--radius-xl:var(--radius-lg);--radius-2xl:var(--radius-lg);--radius-full:var(--radius-pill);
  /* the large steps are pulled in so sections sit as close as web1's */
  --space-0:0;--space-10:32px;--space-12:40px;--space-16:48px;--space-20:56px;--space-24:64px;--space-32:88px;
  --transition-fast:150ms ease;--transition-base:240ms ease;--transition-slow:400ms ease;
  --ease-out:cubic-bezier(.2,.8,.2,1);
  /* web1's accent: the ember mark under the headline's second line */
  --mark:var(--color-brand-mark);
}
"""


def mirror_tokens(app_names):
    """Tokens the copy's components use that the app does not define (ink bands, greys, logo)."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
                        'shorterloop.com-mirror', 'site', '_next', 'static', 'css', 'df0f0326a6e0e9df.css')
    from . import css as C
    items = C.parse(open(path).read())
    light, dark = {}, {}
    for it in items:
        if not isinstance(it, C.Rule):
            continue
        sel = ','.join(it.selectors)
        target = dark if 'dark' in sel else light if (':root' in sel or 'light' in sel) else None
        if target is None:
            continue
        for p, v, _ in it.decls:
            if p.startswith('--') and p not in app_names and not re.search(r'font|text-|lh-|fw-|tracking|radius|space-|container|section|hero|visual|transition', p):
                target.setdefault(p, v)
    w = lambda d: ';'.join('%s:%s' % kv for kv in d.items())  # noqa: E731
    return ('/* ---- tokens only the copy\'s components use (from its stylesheet) ---- */\n'
            ':root,[data-theme=\'light\']{%s}\n[data-theme=\'dark\']{%s}' % (w(light), w(dark)))


# ---- reading the copy's header and footer --------------------------------------------------------------

def _txt(n):
    return re.sub(r'\s+', ' ', n.text_content()).strip() if n else ''


def read_chrome(site, harvest, icons):
    src = open(os.path.join(site, 'index.html'), encoding='utf-8').read()
    tree = dom.parse(src[src.find('<body'):])
    nav = {}
    navel = tree.find(tag='nav', cls='nav')
    # top bar order
    bar = []
    for n in navel.find(cls='nav-links').element_children():
        if n.has_class('nav-link-wrapper'):
            bar.append(('menu', _txt(n.find(tag='button'))))
        elif n.tag == 'a' and n.has_class('nav-link') and 'app.shorterloop.com' not in n.attrs.get('href', ''):
            bar.append(('link', _txt(n), n.attrs['href']))
    nav['bar'] = bar
    login = navel.find(lambda x: x.tag == 'a' and x.attrs.get('href', '').endswith('/login'))
    trial = navel.find(lambda x: x.tag == 'a' and x.attrs.get('href', '').endswith('/register'))
    nav['login'] = (_txt(login), login.attrs['href'])
    nav['trial'] = (_txt(trial), trial.attrs['href'])

    # Product Integrity
    pimm = navel.find(cls='pimm')
    nav['integrity'] = {
        'standfirst': _txt(pimm.find(cls='pimm-standfirst')),
        'rows': [{'href': a.attrs['href'], 'num': _txt(a.find(cls='pimm-num')), 'label': _txt(a.find(cls='pimm-label')),
                  'desc': _txt(a.find(cls='pimm-desc'))} for a in pimm.find_all(cls='pimm-row')]}
    # Product
    loop = navel.find(cls='loop-mega-menu')
    nav['product'] = {
        'core_label': _txt(loop.find(cls='loop-label')),
        'core': [{'href': a.attrs['href'], 'label': _txt(a.find(cls='loop-node-label'))} for a in loop.find_all(cls='loop-node')],
        'hub': {'href': loop.find(cls='loop-center-hub').attrs['href'], 'label': _txt(loop.find(cls='loop-hub-ai-label'))},
        'foundation_label': _txt(loop.find(cls='loop-sidebar-header')),
        'foundation': [{'href': a.attrs['href'], 'title': _txt(a.find(cls='loop-feature-title')),
                        'sub': _txt(a.find(cls='loop-feature-sub'))} for a in loop.find_all(cls='loop-feature-item')],
    }
    # Solutions
    sol = navel.find(cls='solutions-mega-menu')
    sections = []
    for s in sol.find_all(cls='solutions-menu-section'):
        sections.append({'label': _txt(s.find(cls='solutions-section-label')),
                         'sublabel': _txt(s.find(cls='solutions-section-sublabel')),
                         'items': [{'href': a.attrs['href'], 'label': _txt(a.find(tag='span'))}
                                   for a in s.find_all(cls='solutions-menu-item')]})
    previews = {}
    navjson = json.load(open(os.path.join(harvest, '_nav.json')))
    for href, h in navjson.get('solutions', {}).items():
        if not h:
            continue
        p = dom.parse(h)
        cta = p.find(cls='solutions-preview-cta')
        previews[href] = {
            'title': _txt(p.find(cls='solutions-preview-title')),
            'desc': _txt(p.find(cls='solutions-preview-desc')),
            'benefits_label': _txt(p.find(cls='solutions-benefits-label')),
            'benefits': [_txt(b.find_all(tag='span')[-1]) for b in p.find_all(cls='solutions-benefit-item')],
            'cta': (re.sub(r'\s*→\s*$', '', _txt(cta)), cta.attrs.get('href')) if cta else None,
        }
    nav['solutions'] = {'sections': sections, 'previews': previews}
    # Resources
    rmm = navel.find(cls='rmm-container')
    pillars = [{'href': a.attrs['href'], 'title': _txt(a.find(cls='rmm-pillar__title')),
                'tagline': _txt(a.find(cls='rmm-pillar__tagline'))} for a in rmm.find_all(cls='rmm-pillar')]
    panels = []
    for p in rmm.find_all(cls='rmm-panel'):
        hero = p.find(cls='rmm-panel__hero')
        img = p.find(tag='img')
        cta = p.find(cls='rmm-panel__cta')
        if img:
            SHELL_ASSETS.append(img.attrs['src'])
        panels.append({'href': hero.attrs.get('href') if hero is not None and hero.tag == 'a' else None,
                       'heading': _txt(p.find(cls='rmm-panel__heading')),
                       'subtitle': _txt(p.find(cls='rmm-panel__subtitle')),
                       'desc': _txt(p.find(cls='rmm-panel__desc')),
                       'img': img.attrs['src'] if img else None,
                       'cta': (re.sub(r'\s*→\s*$', '', _txt(cta)), cta.attrs['href']) if cta else None})
    nav['resources'] = {'pillars': pillars, 'panels': panels}

    # Footer
    ft = tree.find(tag='footer', cls='footer')
    email = ft.find(cls='footer-contact-link')
    cf = ft.find(cls='__cf_email__')
    addr = ''
    if cf is not None:
        b = bytes.fromhex(cf.attrs['data-cfemail'])
        addr = ''.join(chr(x ^ b[0]) for x in b[1:])
    footer = {
        'name': _txt(ft.find(cls='footer-brand-name')),
        'tagline': _txt(ft.find(cls='footer-tagline')),
        'email': addr,
        'social': [(a.attrs.get('aria-label'), a.attrs['href']) for a in ft.find_all(cls='footer-social-link')],
        'columns': [{'title': _txt(c.find(cls='footer-nav-title')),
                     'links': [(_txt(a), a.attrs['href']) for a in c.find_all(tag='a')]}
                    for c in ft.find_all(cls='footer-nav-column')],
        'copyright': _txt(ft.find(cls='footer-copyright')),
        'legal': [(_txt(a), a.attrs.get('href')) for a in ft.find(cls='footer-legal').element_children()],
    }
    del email
    return nav, footer


# ---- rendering ---------------------------------------------------------------------------------------

PRODUCT_ICONS = {'/capabilities/strategize': 'target', '/capabilities/discover': 'search', '/capabilities/roadmap': 'map',
                 '/capabilities/deliver': 'rocket', '/capabilities/feedback': 'message-square', '/sage': 'sparkles',
                 '/capabilities/collaboration': 'users', '/capabilities/integrations': 'layers'}
RESOURCE_ICONS = {'/white-papers': 'file-text', '/compare': 'scale', '/guides': 'book-open', '/design-partner': 'handshake'}


def _a(href_fn, page, href, inner, cls='', extra=''):
    """A link from the copy's href: internal pages become relative paths."""
    h, cur = _href(href_fn, page, href)
    attrs = ' class="%s"' % cls if cls else ''
    if cur:
        attrs += ' aria-current="page"'
    return '<a href="%s"%s%s>%s</a>' % (escape(h), attrs, extra, inner)


def _href(href_fn, page, href):
    if href.startswith('/'):
        path = href.split('#')[0].rstrip('/') or '/'
        if path in PAGE_PATHS:
            return href_fn(path), path == page
        return LIVE + href, False
    return href, False


PAGE_PATHS = set()


def theme_switch(icons, cls=''):
    opts = (('system', 'System', 'theme-system'), ('light', 'Light', 'theme-light'), ('dark', 'Dark', 'theme-dark'))
    btns = ''.join(
        '<button type="button" class="theme-switch__btn" role="radio" aria-checked="false" data-theme-mode="%s" '
        'aria-label="Use %s theme" title="%s">%s</button>' % (m, l.lower(), l, I.svg(icons, ic))
        for m, l, ic in opts)
    return '<div class="theme-switch %s" role="radiogroup" aria-label="Theme" data-theme-switch>%s</div>' % (cls, btns)


def chev(icons):
    return I.svg(icons, 'chevron-down', 'i i--chev')


_PROJECTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
# web1 is read-only; on 2026-12-14 its folder carried its CMS name again (hero-kill-bad-bets), so either name works
WEB1 = next((os.path.join(_PROJECTS, d) for d in ('web1', 'hero-kill-bad-bets')
             if os.path.exists(os.path.join(_PROJECTS, d, 'index.html'))), os.path.join(_PROJECTS, 'web1'))
# web1's poster and films, copied by build.py into web2/assets/media/web1/
WEB1_MEDIA = {'media/poster.webp': 'poster.webp', 'media/film-1280.mp4': 'film-1280.mp4',
              'shorter-loop-homepage-film.mp4': 'shorter-loop-homepage-film.mp4'}
_WEB1_SRC = None


def web1_source():
    global _WEB1_SRC
    if _WEB1_SRC is None:
        _WEB1_SRC = open(os.path.join(WEB1, 'index.html'), encoding='utf-8').read()
    return _WEB1_SRC


def web1_links(html, href, r):
    """web1's links to shorterloop.com point at web2's own pages; its media at web2's copy of them."""
    def sub(m):
        h = m.group(1)
        if h.startswith(LIVE):
            path = h[len(LIVE):].split('#')[0].split('?')[0].rstrip('/') or '/'
            if path in PAGE_PATHS:
                return 'href="%s"' % escape(href(path))
        return m.group(0)
    html = re.sub(r'href="([^"]+)"', sub, html)
    for src, name in WEB1_MEDIA.items():
        html = html.replace('"%s"' % src, '"%s"' % r('assets/media/web1/' + name))
    return html


def header(page, nav, icons, href, r):
    """web1's header, mega menus and drawer, word for word: the same options, groups and links."""
    src = web1_source()
    block = src[src.find('<a class="skip"'):src.find('<main')]
    from w2 import videos  # lazy: videos imports nothing from here, but keep the chrome free of import cycles
    return videos.menu(web1_links(block.strip() + '\n', href, r), href)


def web1_hero(href, r):
    """web1's hero (headline, copy, buttons, the cards and the film) for the home page."""
    src = web1_source()
    a = src.find('<section class="hero"')
    b = src.find('</section>', src.find('</figure>', a)) + len('</section>')
    return web1_links(src[a:b], href, r)


# The companies the copy names under its hero, with their own logos (assets/images/logos/, see
# SOURCES.md there). Each has a light and, where its ink is dark, a dark version; `h` is its optical
# height in units of the wall's logo size, so a tall square mark and a long wordmark weigh the same.
BRANDS = [
    ('untappd', 'Untappd', 'untappd.svg', 'untappd-dark.svg', 205, 33, 0.80),
    ('sprinklr', 'Sprinklr', 'sprinklr.svg', 'sprinklr-dark.svg', 221, 50, 1.03),
    ('mihoyo', 'miHoYo', 'mihoyo.webp', None, 356, 124, 1.30),
    ('lithic', 'Lithic', 'lithic.svg', 'lithic-dark.svg', 100, 16, 0.74),
    ('r1', 'R1 RCM', 'r1-rcm.webp', 'r1-rcm-dark.webp', 927, 662, 1.20),
    ('qnu', 'QNu Labs', 'qnu-labs.svg', 'qnu-labs-dark.svg', 488, 111, 0.85),
    ('cimpress', 'Cimpress', 'cimpress.svg', 'cimpress-dark.svg', 170, 34, 1.00),
    ('hexagon', 'Hexagon', 'hexagon.svg', 'hexagon-dark.svg', 379, 117, 1.20),
    ('ascendion', 'Ascendion', 'ascendion.svg', 'ascendion-dark.svg', 156, 36, 0.92),
]


def brand_wall(r):
    """The customer logos under the home hero: one short line, then the logos on a quiet brick wall."""
    def img(f, alt, w, h, cls):
        return ('<img class="brands__logo%s" src="%s" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
                % (cls, escape(r('assets/images/logos/' + f)), escape(alt), w, h))
    cells = ''
    for key, name, light, dark, w, h, oh in BRANDS:
        logos = img(light, name, w, h, '')
        if dark:
            logos = img(light, name, w, h, ' brands__logo--light') + img(dark, '', w, h, ' brands__logo--dark')
        cells += '<li class="brands__cell brands__cell--%s" style="--oh:%s;--ar:%s">%s</li>' % (
            key, oh, round(w / h, 3), logos)
    return ('<section class="brands" aria-labelledby="brands-title"><div class="brands__inner">'
            '<h2 class="brands__title" id="brands-title">Built for teams who refuse to do theater.</h2>'
            '<ul class="brands__wall" role="list">%s</ul></div></section>') % cells


SOCIAL = [
    ('LinkedIn', 'https://linkedin.com/company/shorterloop', 'linkedin'),
    ('X', 'https://x.com/ShorterLoop', 'x'),
    ('YouTube', 'https://www.youtube.com/@shorterloop', 'youtube'),
    ('Instagram', 'https://instagram.com/shorterloop', 'instagram'),
    ('Facebook', 'https://facebook.com/shorterloop', 'facebook'),
    ('Product Hunt', 'https://www.producthunt.com/products/shorterloop', 'producthunt'),
]


def footer(page, ft, icons, href):
    e = escape
    a = lambda h, inner, cls='', extra='': _a(href, page, h, inner, cls, extra)  # noqa: E731
    cols = ''.join('<div class="site-footer__col"><h2 class="site-footer__title">%s</h2><ul>%s</ul></div>' % (
        e(c['title']), ''.join('<li>%s</li>' % a(h, e(t)) for t, h in c['links'])) for c in ft['columns'])
    # Shorter Loop's social profiles, as its own sites list them (the copy's footer also linked GitHub,
    # which the user removed). Each opens in a new tab; polish.nofollow adds rel="nofollow".
    social = ''.join('<a class="icon-btn" href="%s" target="_blank" rel="noopener noreferrer" aria-label="%s (opens in a new tab)">%s</a>'
                     % (e(h), e(l), I.svg(icons, k)) for l, h, k in SOCIAL)
    legal = ''
    for t, h in ft['legal']:
        if h:
            legal += a(h, e(t))
        else:
            legal += '<button type="button" class="link-btn" data-cookie-open>%s</button>' % e(t)
    logo = ('<svg class="brand__mark" viewBox="0 0 32 20" aria-hidden="true" focusable="false"><use href="#logo-mark"></use></svg>'
            '<svg class="brand__word" viewBox="0 0 108 20" aria-hidden="true" focusable="false"><use href="#logo-word"></use></svg>'
            '<span class="sr-only">%s</span>') % e(ft['name'])
    return ('<footer class="site-footer"><div class="site-footer__inner">'
            '<div class="site-footer__brand"><a class="brand" href="%s">%s</a><p class="site-footer__tagline">%s</p>'
            '<a class="site-footer__email" href="mailto:%s">%s%s</a><div class="site-footer__social">%s</div></div>'
            '<nav class="site-footer__nav" aria-label="Footer">%s</nav></div>'
            '<div class="site-footer__bottom"><p>%s</p><div class="site-footer__legal">%s</div>'
            '<div class="site-footer__theme"><span>Theme</span>%s</div></div></footer>\n'
            '<dialog class="w2-dialog" id="cookie-dialog" aria-labelledby="cookie-title">'
            '<form method="dialog"><div class="w2-dialog__head"><span class="w2-dialog__icon">%s</span><h2 id="cookie-title" class="w2-dialog__title">Cookie settings</h2></div>'
            '<p>This copy of shorterloop.com sets no cookies and loads no analytics or tracking. '
            'The only thing it keeps is your theme choice (System, Light or Dark), saved in this browser\'s local storage.</p>'
            '<p class="w2-dialog__quote"><span class="w2-dialog__quote-label">On shorterloop.com the notice reads</span>'
            'We use analytics cookies (PostHog and Microsoft Clarity) to see how this site is used. They load only if you accept. '
            '%s</p><p class="w2-dialog__note">There you choose Decline or Accept.</p>'
            '<div class="w2-dialog__foot"><button class="btn btn--primary" value="close">Close</button></div></form></dialog>\n') % (
        href('/'), logo, e(ft['tagline']), e(ft['email']), I.svg(icons, 'mail'), e(ft['email']), social, cols,
        e(ft['copyright']), legal, theme_switch(icons), I.svg(icons, 'cookie'), a('/privacy-policy', 'Privacy policy', 'text-link'))


LOGO_SPRITE = None


def logo_sprite():
    global LOGO_SPRITE
    if LOGO_SPRITE is None:
        p = os.path.join(WEB1, 'index.html')
        src = open(p, encoding='utf-8').read()
        m = re.search(r'<svg width="0" height="0"[\s\S]*?</svg>', src)
        LOGO_SPRITE = m.group(0).replace('class="sr-only"', 'class="sr-only" style="position:absolute"')
    return LOGO_SPRITE


# Big screens: past 1600px wide, the whole page is scaled up (CSS zoom) so a 2560 or 3024px window
# shows the 1600px design larger instead of a small island in empty space. The scale also stays
# within the window's height (900px of design), and never goes above 2. Narrower windows are left
# alone. Viewport units are divided by the same scale (unzoom), or zoom would scale them twice.
SCALE_BOOT = ("(function(){var h=document.documentElement;function z(){"
              "var s=Math.max(1,Math.min(innerWidth/1600,innerHeight/900,2));s=Math.round(s*100)/100;"
              "h.style.setProperty('--zoom',s);h.style.zoom=s>1?s:'';}z();addEventListener('resize',z);})();")
VIEWPORT_UNIT = re.compile(r'(?<![\w.#-])(\d*\.?\d+)(vw|vh|svh|dvh|lvh|vmin|vmax)\b')


def unzoom(css):
    """Divide every viewport unit in declarations by the page scale (see SCALE_BOOT)."""
    if 'var(--zoom' in css:
        return css
    return re.sub(r':([^;{}]*)', lambda m: ':' + VIEWPORT_UNIT.sub(r'calc(\1\2 / var(--zoom, 1))', m.group(1)), css)


# The font gate (no jump when Geist arrives): until the embedded fonts have decoded, the page is laid out but not
# shown, so the first frame a visitor sees is already set in Geist; headings set in a fallback face and then in Geist
# wrap differently and jumped. It shows the page when the four faces are ready, after 300 ms at most, and does
# nothing without the Font Loading API. It sits after the last stylesheet, so its @font-face rules exist.
FONT_GATE = ('  <style>html.fg body{visibility:hidden}</style>\n'
             "  <script>(function(){var d=document.documentElement,f=document.fonts;if(!f||!f.load)return;"
             "d.classList.add('fg');var n=2,t,go=function(){clearTimeout(t);d.classList.remove('fg')},one=function(){--n||go()};"
             "t=setTimeout(go,300);document.addEventListener('DOMContentLoaded',one);"
             "Promise.all(['400','500','600'].map(function(w){return f.load(w+' 16px Geist')})"
             ".concat(f.load('400 12px \"Geist Mono\"'))).then(one,one)})()</script>\n")
THEME_BOOT = ("(function(){try{var p=localStorage.getItem('theme-preference')||'light';"
              "var d=p==='dark'||(p==='system'&&window.matchMedia('(prefers-color-scheme: dark)').matches);"
              "var h=document.documentElement;h.setAttribute('data-theme',d?'dark':'light');h.setAttribute('data-theme-pref',p);}catch(e){}})();")


def page(page, title, tags, ld, blocks, tool_js, data, content, r, href, icons, nav, footer):
    main_cls, body = content
    return ('<!DOCTYPE html>\n<html lang="en" data-theme="light">\n<head>\n'
            '  <meta charset="utf-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '  <meta name="theme-color" content="#f4f7fb" media="(prefers-color-scheme: light)">\n'
            '  <meta name="theme-color" content="#141619" media="(prefers-color-scheme: dark)">\n'
            '  <title>%s</title>\n%s\n'
            '  <script>%s</script>\n'
            '  <link rel="icon" href="%s" type="image/svg+xml">\n'
            '  <link rel="stylesheet" href="%s">\n  <link rel="stylesheet" href="%s">\n  <link rel="stylesheet" href="%s">\n'
            '%s\n  <link rel="stylesheet" href="%s">\n' + FONT_GATE +
            '  <script src="%s" defer></script>\n  <script src="%s" defer></script>\n  <script src="%s" defer></script>\n%s\n%s\n'
            '</head>\n<body>\n%s\n%s'
            '<main id="main" tabindex="-1" class="%s">%s</main>\n%s%s\n</body>\n</html>\n') % (
        escape(title), tags, THEME_BOOT + SCALE_BOOT, r('assets/icon.svg'),
        r('assets/css/fonts.css'), r('assets/css/tokens.css'), r('assets/css/base.css'),
        blocks, r('assets/css/web2.css'),
        r('assets/js/site.js'), r('assets/js/leads.js'), r('assets/js/components.js'), tool_js, ld,
        logo_sprite(), header(page, nav, icons, href, r), escape(main_cls), body,
        footer_html(page, footer, icons, href), data)


def footer_html(page, ft, icons, href):
    return footer(page, ft, icons, href)


# ---- forms and embeds --------------------------------------------------------------------------------

FORM_PAGES = {'contact-form': '/contact', 'lb-form': '/design-partner', 'compare-form': '/shorter-loop-alternatives'}


def forms(page, main, icons):
    """Forms that need shorterloop.com's servers: kept, validated here, sent from the live page.

    Nothing is sent from this copy. On a valid submit the form says so and links to the same form on
    shorterloop.com."""
    for f in main.find_all(tag='form'):
        live = page
        for cls, p in FORM_PAGES.items():
            if f.has_class(cls):
                live = p
        f.attrs['data-w2-form'] = ''
        f.attrs['data-w2-live'] = LIVE + live
        f.attrs['novalidate'] = None
        f.attrs.pop('action', None)
        f.attrs.pop('method', None)
        note = dom.raw('<p class="w2-form-note" data-w2-form-note hidden role="status"></p>')
        f.append(note[0])


def embeds(page, main, icons):
    for fr in main.find_all(tag='iframe'):
        src = fr.attrs.get('src', '')
        title = fr.attrs.get('title') or 'Embedded content'
        if 'youtube.com/embed/' in src:
            vid = re.search(r'/embed/([\w-]+)', src).group(1)
            card = dom.raw(
                '<div class="w2-video" data-w2-video="%s">'
                '<a class="w2-video__link" href="https://www.youtube.com/watch?v=%s" rel="noopener noreferrer" target="_blank">'
                '<span class="w2-video__play">%s</span><span class="w2-video__text"><span class="w2-video__title">Watch the video on YouTube</span>'
                '<span class="w2-video__note">Opens youtube.com in a new tab</span></span></a></div>' % (
                    escape(vid), escape(vid), I.svg(icons, 'play'))
            )[0]
            fr.replace_with(card)
        elif 'scheduler.zoom.us' in src:
            card = dom.raw(
                '<div class="w2-booking"><span class="w2-booking__icon">%s</span>'
                '<div class="w2-booking__text"><p class="w2-booking__title">Pick a time on Zoom</p>'
                '<p class="w2-booking__note">The booking calendar opens on Zoom\'s site in a new tab.</p></div>'
                '<a class="btn btn--primary btn--lg" href="%s" rel="noopener noreferrer" target="_blank">Open the booking calendar%s</a></div>' % (
                    I.svg(icons, 'calendar'), escape(src.split('?')[0]), I.svg(icons, 'external-link'))
            )[0]
            fr.replace_with(card)
        elif src.startswith('/visualizations/'):
            name = os.path.basename(src)
            fr.attrs['src'] = '__VIS__/' + name
            VIS_FILES.add(name)
            fr.attrs['loading'] = 'lazy'
            fr.attrs['title'] = title


VIS_FILES = set()
