"""Home: the live demo, given its own band after the logos and the hero's second button, opened in the page.

Owner, 2026-12-13: "on home page we want to put extra emphasis" on "Experience ShorterLoop here".
The band is the app's own sample picker, rebuilt: the eight sample products the app offers (w2/demo.py
copies the app's list), each opening its sample in the app; FlowDesk, the product in every screenshot
on this site, is shown large with its home screen. Styles: assets/css/pages/home-demo.css.
"""
from html import escape

from . import dom
from . import demo as D

ARROW = ('<svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M7 17 17 7M8 7h9v9" '
         'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
CHECK = ('<svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m5 12 5 5L20 7" '
         'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
NEW_TAB = '<span class="sr-only"> (opens in a new tab)</span>'
TONES = ('teal', 'plum', 'blue')
TICKS = ('No signup, no form', 'Read-only, so click anything', 'Ask Sage your own questions')
# Real screens from FlowDesk, cut at native resolution (assets/images/app/detail/<name>(-dark).webp).
# The band: three screens stacked beside its words. (key, label, file, width, height, alt)
STACK = (
    ('roadmap', 'Roadmap', 'hubs-roadmap', 1210, 1030, 'FlowDesk roadmap: epics and opportunities under each objective'),
    ('feedback', 'Customer evidence', 'hubs-feedback', 1200, 520, 'Customer feedback in FlowDesk, with votes and the account it came from'),
    ('kpi', 'Outcome', 'outcomes-dashboard-kpi', 836, 515, 'The AI deflection rate KPI in FlowDesk: 33 percent against a 45 percent target'),
)
# The dialog: what is inside every sample, shown on FlowDesk.
# (label, file, width, height, alt, x, y): x and y are where its small window starts, in px at 0.42 scale.
INSIDE = (
    ('Strategy', 'hubs-tree', 860, 860, 'FlowDesk strategy tree: an objective, its opportunities and solutions', 0, 140),
    ('Customer evidence', 'hubs-feedback', 1200, 520, 'Customer feedback in FlowDesk', 0, 0),
    ('Roadmap', 'hubs-roadmap', 1210, 1030, 'FlowDesk roadmap by objective', 230, 100),
    ('Sage', 'integrity-sage-table', 1434, 530, 'Sage setting each roadmap item beside what the evidence says', 0, 0),
)


def _shot(name, w, h, alt, rel=''):
    """A light and a dark copy of one real screen."""
    return ('<img class="w2-shot--light" src="%sassets/images/app/detail/%s.webp" width="%d" height="%d" alt="%s" loading="lazy" decoding="async">'
            '<img class="w2-shot--dark" src="%sassets/images/app/detail/%s-dark.webp" width="%d" height="%d" alt="" loading="lazy" decoding="async">'
            % (rel, name, w, h, escape(alt), rel, name, w, h))


def _card(i, key, label, product, line, model, big=False):
    tags = '<span class="hl-card__tag">%s</span>' % escape(model)
    if key in D.AI:
        tags += '<span class="hl-card__tag hl-card__tag--ai">AI</span>'
    shot = ''
    if big:
        shot = ('<span class="hl-card__shot" aria-hidden="true">'
                '<img class="w2-shot--light" src="assets/images/app/detail/home-dashboard.webp" width="1680" height="1500" alt="" loading="lazy" decoding="async">'
                '<img class="w2-shot--dark" src="assets/images/app/detail/home-dashboard-dark.webp" width="1680" height="1500" alt="" loading="lazy" decoding="async">'
                '</span><span class="hl-card__note">The workspace in every screenshot on this site</span>')
    return ('<li class="hl-grid__item%s"><a class="hl-card%s" href="%s" target="_blank" rel="noopener" data-w2-ext data-w2-demo-key="%s">'
            '%s<span class="hl-card__top"><img class="hl-card__mark hl-card__mark--logo" src="assets/images/samples/%s.svg" width="40" height="40" alt="">'
            '<span class="hl-card__id"><span class="hl-card__name">%s</span><span class="hl-card__kind">%s</span></span>'
            '<span class="hl-card__go" aria-hidden="true">%s</span></span>'
            '<span class="hl-card__line">%s</span><span class="hl-card__tags">%s</span>%s</a></li>'
            % (' hl-grid__item--big' if big else '', ' hl-card--big' if big else '', escape(D.url(key)), escape(key),
               shot, escape(key), escape(product), escape(label), ARROW,
               escape(line), tags, NEW_TAB))


def band(main_el, head):
    """The demo band, right after the customer logos (or after the hero)."""
    shown = [s for s in D.SAMPLES if s[0] == D.SHOWN]
    rest = [s for s in D.SAMPLES if s[0] != D.SHOWN]
    cards = ''.join(_card(i, *s, big=True) for i, s in enumerate(shown))
    cards += ''.join(_card(i + 1, *s) for i, s in enumerate(rest))
    cards += ('<li class="hl-grid__item"><a class="hl-card hl-card--ask" href="%s" target="_blank" rel="noopener" data-w2-ext data-w2-demo-key="any">'
              '<span class="hl-card__top"><span class="hl-card__id"><span class="hl-card__name">Not sure which one?</span>'
              '<span class="hl-card__kind">Open the app’s picker: samples grouped by how each business makes money.</span></span>'
              '<span class="hl-card__go" aria-hidden="true">%s</span></span>%s</a></li>'
              % (escape(D.url()), ARROW, NEW_TAB))
    ticks = ''.join('<li>%s%s</li>' % (CHECK, t) for t in TICKS)
    intro = ('<div class="hl-intro"><div class="hl-intro__copy">'
             '<h2 class="hs__title hl-intro__title" id="hs-live-title">Skip the tour. Open a real workspace.</h2>'
             '<p class="hl-intro__lede">Eight sample products, each with its strategy, customer evidence, roadmap and Sage '
             'already set up. Pick the one closest to yours and click through it the way its own team would.</p>'
             '<div class="hl-intro__act">%s</div><ul class="hl-ticks">%s</ul></div>'
             '<figure class="hl-stack" aria-label="Screens from FlowDesk, one of the sample products">%s</figure></div>'
             % (opener('btn btn--primary btn--lg hl-cta', 'band'), ticks,
                ''.join('<span class="hl-stack__shot hl-stack__shot--%s"><span class="hl-stack__label">%s</span>%s</span>'
                        % (k, escape(label), _shot(name, w, h, alt)) for k, label, name, w, h, alt in STACK)))
    html = ('<section class="hs hs-live" aria-labelledby="hs-live-title"><div class="hs__inner">%s'
            '<div class="hl-picker"><div class="hl-picker__bar"><span class="hl-picker__title">Choose a sample product</span>'
            '<span class="hl-picker__count">%d sample products, each a complete workspace</span></div>'
            '<ul class="hl-grid">%s</ul></div></div></section>'
            % (intro, len(D.SAMPLES), cards))
    node = next(n for n in dom.raw(html) if not n.is_text)
    after = main_el.find(cls='brands') or main_el.find(cls='hero')
    if after is None:
        return
    after.parent.insert(after.parent.children.index(after) + 1, node)


def opener(cls, where):
    """The button that opens the live demo in the page (assets/js/tools/demo.js). Without the script it is what it
    was: the app's sample picker in a new tab."""
    return ('<a class="%s" href="%s" target="_blank" rel="noopener" data-w2-ext data-w2-demo-open data-cta="%s-experience">'
            '<span class="hero__live-dot" aria-hidden="true"></span>%s%s</a>'
            % (cls, escape(D.url()), where, escape(D.LABEL), NEW_TAB))


def hero_button(main_el):
    """Owner, 2026-12-13: the hero's "Book a demo" becomes the live demo, opened in the page. Booking a demo stays
    in the header, the menus and the closing band."""
    old = main_el.find(lambda n: n.attrs.get('data-cta') == 'hero-demo')
    if old is None:
        return
    node = next(n for n in dom.raw(opener('btn btn--secondary btn--lg hero__experience', 'hero')) if not n.is_text)
    old.replace_with(node)


# The picker's preview: three real FlowDesk screens laid over each other, each shown at under half its pixels.
COLLAGE = (
    ('back', 'home-dashboard', 1680, 1500, 'The FlowDesk home: its objectives, KPIs and what changed this week'),
    ('mid', 'hubs-roadmap', 1210, 1030, 'The FlowDesk roadmap, by objective'),
    ('front', 'integrity-sage-table', 1434, 530, 'Sage setting each FlowDesk roadmap item beside what the evidence says'),
)
INSIDE_PARTS = ('Strategy', 'Customer evidence', 'Roadmap', 'Sage')


def _logo(key, rel='', attr=''):
    """The sample's own mark (assets/images/samples: drawn for the fictional companies, see SOURCES.md)."""
    return ('<img class="w2-demo__logo" src="%sassets/images/samples/%s.svg" width="40" height="40" alt=""%s>'
            % (rel, escape(key), attr))


def _item(i, key, label, prod, line, model, rel=''):
    g = D.GROUPS[D.GROUP_OF[key]]
    ai = '<span class="w2-demo__ai">AI</span>' if key in D.AI else ''
    return ('<li><button type="button" class="w2-demo__item" data-w2-demo-key="%s" data-tone="%s" data-name="%s" data-kind="%s" '
            'data-line="%s" data-model="%s" data-metrics="%s" data-money="%s" data-ai="%s">'
            '%s<span class="w2-demo__id"><span class="w2-demo__name">%s%s</span><span class="w2-demo__kind">%s</span>'
            '<span class="w2-demo__line">%s</span></span><span class="w2-demo__go" aria-hidden="true">%s</span></button></li>'
            % (escape(key), TONES[i % 3], escape(prod), escape(label), escape(line), escape(g[0]), escape(g[1]), escape(g[2]),
               'true' if key in D.AI else 'false', _logo(key, rel), escape(prod), ai,
               escape(label if D.GROUP_OF[key] == 'saas' else '%s · %s' % (label, g[0])), escape(line), ARROW))


def dialog(rel=''):
    """The live demo in the page: pick a sample beside a preview of what opens, then the sample fills the window in the same
    dialog (assets/js/tools/demo.js, assets/css/tools/demo.css). rel: the path back to the site root, for the pictures."""
    order = sorted(D.SAMPLES, key=lambda x: (D.GROUP_ORDER.index(D.GROUP_OF[x[0]]), x[0] != D.SHOWN))
    saas = [x for x in order if D.GROUP_OF[x[0]] == 'saas']
    rest = [x for x in order if D.GROUP_OF[x[0]] != 'saas']
    g = D.GROUPS['saas']
    groups = ('<section class="w2-demo__group" aria-labelledby="w2-demo-g1"><h3 class="w2-demo__group-title" id="w2-demo-g1">'
              'Software sold to businesses</h3><p class="w2-demo__group-line">%s</p><ul class="w2-demo__list">%s</ul></section>'
              '<section class="w2-demo__group" aria-labelledby="w2-demo-g2"><h3 class="w2-demo__group-title" id="w2-demo-g2">'
              'Other ways of making money</h3><p class="w2-demo__group-line">Usage-based, consumer subscription, marketplace and e-commerce.</p>'
              '<ul class="w2-demo__list">%s</ul></section>'
              % (escape(g[2]), ''.join(_item(i, *x, rel=rel) for i, x in enumerate(saas)),
                 ''.join(_item(i + len(saas), *x, rel=rel) for i, x in enumerate(rest))))
    first = [x for x in D.SAMPLES if x[0] == D.SHOWN][0]
    fg = D.GROUPS[D.GROUP_OF[first[0]]]
    collage = ''.join('<span class="w2-demo__layer w2-demo__layer--%s">%s</span>' % (k, _shot(n, w, h, alt, rel))
                      for k, n, w, h, alt in COLLAGE)
    chips = ''.join('<li>%s%s</li>' % (CHECK, escape(x)) for x in INSIDE_PARTS)
    preview = (
        '<aside class="w2-demo__preview" aria-label="What opens">'
        '<figure class="w2-demo__collage">%s<figcaption class="w2-demo__pictured" data-w2-demo-pictured>Pictured: FlowDesk, this sample</figcaption></figure>'
        '<div class="w2-demo__detail">'
        '<p class="w2-demo__pv-head">%s'
        '<span><span class="w2-demo__pv-name" data-w2-demo-pv-name>%s</span><span class="w2-demo__pv-kind" data-w2-demo-pv-kind>%s</span></span></p>'
        '<p class="w2-demo__pv-line" data-w2-demo-pv-line>%s</p>'
        '<dl class="w2-demo__facts"><div><dt>How it makes money</dt><dd data-w2-demo-pv-money>%s</dd></div>'
        '<div><dt>The numbers it runs on</dt><dd data-w2-demo-pv-metrics>%s</dd></div></dl>'
        '<ul class="w2-demo__inside-list" aria-label="Inside every sample">%s</ul>'
        '<button type="button" class="btn btn--primary btn--lg w2-demo__open" data-w2-demo-go data-w2-demo-key="%s">'
        '<span data-w2-demo-go-label>Open %s</span>%s</button>'
        '<p class="w2-demo__fine">%sRead-only, nothing to sign up for. It opens right here.</p></div></aside>'
        % (collage, _logo(first[0], rel, ' data-w2-demo-pv-logo'), escape(first[2]), escape('%s · %s' % (first[1], fg[0])), escape(first[3]), escape(fg[2]), escape(fg[1]),
           chips, escape(first[0]), escape(first[2]),
           '<svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M5 12h14M13 6l6 6-6 6" fill="none" '
           'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
           '<svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="5" y="11" width="14" height="10" rx="2" fill="none" '
           'stroke="currentColor" stroke-width="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4" fill="none" stroke="currentColor" stroke-width="2"/></svg>'))
    close = ('<button type="button" class="w2-demo__close" data-w2-demo-close aria-label="Close">'
             '<svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 6l12 12M18 6 6 18" fill="none" '
             'stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>')
    steps = ''.join('<li><span class="w2-demo__step-n">%d</span>%s</li>' % (k, escape(t)) for k, t in enumerate(
        ('Pick the business closest to yours', 'It opens here in seconds', 'Click anything, or ask Sage'), 1))
    return (
        '<dialog class="w2-demo" data-w2-tool="demo" aria-labelledby="w2-demo-title" data-w2-demo-app="%s">'
        '<div class="w2-demo__pick" data-w2-demo-view="pick">'
        '<header class="w2-demo__head"><div class="w2-demo__intro">'
        '<h2 class="w2-demo__title" id="w2-demo-title">Try Shorter Loop on a product like yours</h2>'
        '<p class="w2-demo__lede">Eight sample companies, each a complete workspace with its own strategy, customer evidence, '
        'roadmap and Sage already filled in.</p><ol class="w2-demo__steps">%s</ol></div>%s</header>'
        '<div class="w2-demo__body"><div class="w2-demo__choose">%s'
        '<p class="w2-demo__any"><button type="button" class="w2-demo__anylink" data-w2-demo-key="any">Not sure which one? '
        'Open the app’s own picker%s</button></p></div>%s</div></div>'
        '<div class="w2-demo__stage" data-w2-demo-view="stage" hidden>'
        '<div class="w2-demo__bar"><button type="button" class="w2-demo__back" data-w2-demo-back>'
        '<svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M19 12H5M11 6l-6 6 6 6" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>All samples</button>'
        '<p class="w2-demo__now"><span class="hero__live-dot" aria-hidden="true"></span>'
        '<span class="w2-demo__now-name" data-w2-demo-name></span><span class="w2-demo__now-note">Sample workspace · read-only</span></p>'
        '<a class="w2-demo__ext" data-w2-demo-ext href="%s" target="_blank" rel="noopener">Open in a new tab%s</a>%s</div>'
        '<div class="w2-demo__frame" data-w2-demo-frame><div class="w2-demo__status" data-w2-demo-status role="status"></div></div>'
        '</div></dialog>'
        % (escape(D.url()), steps, close, groups, ARROW, preview, escape(D.url()), NEW_TAB, close))


def close_bands(web2):
    """Every page's closing band ("hs hs-cta pg-close") gets "Experience Shorter Loop" beside its Start free trial, opening
    the same dialog as home (owner, 2026-12-13). The page gets the dialog, its script and its stylesheet once. Bands with
    no trial button (a blog post's newsletter form) are left as they are. Returns the number of pages."""
    import glob
    import os
    import re
    done = 0
    for f in glob.glob(os.path.join(web2, '**', 'index.html'), recursive=True):
        rel_path = os.path.relpath(f, web2)
        top = rel_path.split(os.sep)[0]
        if rel_path == 'index.html' or top in ('assets', 'tools', 'docs'):
            continue
        depth = len(os.path.dirname(rel_path).split(os.sep))
        rel = '../' * depth
        page = open(f, encoding='utf-8').read()
        m = re.search(r'<section class="hs hs-cta pg-close.*?</section>', page, re.S)
        if not m or 'data-w2-demo-open' in m.group(0):
            continue
        band = m.group(0)
        trial = re.search(r'<a\b[^>]*app\.shorterloop\.com/register[^>]*>.*?</a>', band, re.S)
        if not trial:
            continue
        btn = opener('btn btn--secondary pg-close__experience', 'close')
        band2 = band[:trial.end()] + btn + band[trial.end():]
        new = page[:m.start()] + band2 + page[m.end():]
        if 'class="w2-demo"' not in new:
            tail = (dialog(rel) + '<script src="%sassets/js/tools/demo.js" defer></script>' % rel)
            new = new.replace('</main>', tail + '</main>', 1)
        link = '<link rel="stylesheet" href="%sassets/css/tools/demo.css">' % rel
        if link not in new:
            new = new.replace('</head>', link + '</head>', 1)
        open(f, 'w', encoding='utf-8').write(new)
        done += 1
    return done


def apply(main_el, head):
    hero_button(main_el)
    band(main_el, head)
    for n in dom.raw(dialog() + '<script src="assets/js/tools/demo.js" defer></script>'):
        if not n.is_text:
            main_el.append(n)
    for href in ('assets/css/tools/demo.css', 'assets/css/pages/home-demo.css'):
        css = next(n for n in dom.raw('<link rel="stylesheet" href="%s">' % href) if not n.is_text)
        main_el.insert(0, css)
