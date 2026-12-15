"""/capabilities, /product-integrity-architecture and /break-even, laid out again (2026-12-13, round 2).

- Product overview (/capabilities): the whole product as one connected system. The hero is the FlowDesk home with
  its strategy spine rebuilt in HTML over it; each stage of the spine opens the explorer below, where the seven
  stages (Strategy, Feedback, Opportunities, Solutions, Experiments, Roadmap, Deliver) each show their FlowDesk
  screen with a magnified detail and lead to the capability page that covers them. The six habits sit under the
  three integrity properties they protect, and the layers underneath (integrations, evidence, documents) are a stack
  of the app's screens beside the loop of what stays connected.
- Architecture (/product-integrity-architecture): the mechanism as a diagram the reader steps through. One paragraph
  from a research PDF runs through the four steps (read, graph, check, status); the two inputs are the two screens
  they come from; the four statuses are a grid of evidence for and against beside the app's labels; the limits sit
  beside Sage stating the limits of its own answer; the short version is a note with a copy button.
- Break-even (/break-even): the calculator is the first screen, unchanged in its workings (assets/js/tools/
  break-even.js reads #contrib, #rate, #products, #growth, #excluded, .be-chart, .be-verdict, .be-stat b). Around it,
  hubs.js writes the arithmetic out from the same inputs, draws the three years, and fills a seat map of who gets a
  login. No number here is ours except our own published price. Round 3 adds a key to the five fields (a 3 by 2 grid of
  field cards), what one product includes (with the stage row of the FlowDesk home, detail/hubs-be-stages, which scrolls
  sideways under 640px) and what the arithmetic assumes, ending on the comparison pages and the ROI calculator.

Words come from the built pages (read from the DOM); screenshots are the FlowDesk demo product
(assets/images/app/, detail crops in assets/images/app/detail/hubs-*), light and dark. Tokens and Geist only.
"""
import os
import re
from html import escape

from .. import demo
from .. import dom
from .. import icons as I

APP = 'assets/images/app/'
DETAIL = 'assets/images/app/detail/'
_IC = {}


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def _s(name):
    if 'ic' not in _IC:
        _IC['ic'] = I.load(_frontend())
    return I.svg(_IC['ic'], name)


def _secs(main_el):
    return [c for c in main_el.children if not c.is_text and c.tag in ('section', 'div', 'header')]


def _imgs(rel, path, name, alt, w, h, eager=False, cls='hb-img'):
    """A capture and its dark twin; global CSS shows the one for the theme."""
    load = 'loading="eager" fetchpriority="high"' if eager else 'loading="lazy"'
    one = '<img class="%s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" %s decoding="async">'
    return (one % (cls, 'w2-shot--light', rel, path, name, _a(alt), w, h, load)
            + one % (cls, 'w2-shot--dark', rel, path, name + '-dark', '', w, h, load))


def _win(rel, name, alt, cls='', eager=False):
    """A full FlowDesk window (2880 by 1800)."""
    return '<div class="hb-win %s">%s</div>' % (cls, _imgs(rel, APP, name, alt, 2880, 1800, eager))


def _det(rel, name, alt, size, cls=''):
    """A detail cut at native resolution from the raw capture."""
    return '<div class="hb-win hb-win--detail %s">%s</div>' % (cls, _imgs(rel, DETAIL, name, alt, size[0], size[1]))


def _duo(rel, full, full_alt, det, det_alt, size, cls='', cap=''):
    """A window with its magnified detail laid over its corner."""
    fade = ' hb-fade' if det in FADE else ''
    return ('<figure class="hb-duo %s"><div class="hb-duo__stage">%s%s</div>%s</figure>'
            % (cls, _win(rel, full, full_alt, 'hb-duo__full'), _det(rel, det, det_alt, size, 'hb-duo__detail' + fade),
               ('<figcaption class="hb-cap">%s</figcaption>' % cap) if cap else ''))


# details whose text runs on past the cut: they fade out at the right edge
FADE = {'hubs-feedback', 'hubs-integrations', 'hubs-prds', 'hubs-reading', 'hubs-opps'}


SIZES = {'hubs-vision': (1340, 380), 'hubs-feedback': (1200, 520), 'hubs-opps': (1000, 500), 'hubs-tree': (860, 860),
         'hubs-experiments': (1340, 400), 'hubs-roadmap': (1210, 1030), 'hubs-versions': (1050, 810),
         'hubs-prds': (1020, 360), 'hubs-integrations': (1120, 780), 'hubs-reading': (1120, 380),
         'hubs-labels': (1350, 470), 'hubs-limits': (1500, 680), 'hubs-files': (1120, 525),
         'hubs-be-stages': (2600, 224)}


def _demo_link(text):
    return ('<a class="hb-link" href="%s" target="_blank" rel="noopener">%s</a>'
            % (_a(demo.url('customer-support')), _e(text)))


def build(main_el, page):
    p = page.strip('/')
    if main_el.find(cls='hb-hero') is not None:
        return False
    rel = '../' * len([x for x in p.split('/') if x])
    fn = {'capabilities': _capabilities, 'product-integrity-architecture': _architecture, 'break-even': _break_even}.get(p)
    if fn is None:
        return False
    return fn(main_el, rel)


def _finish(main_el, html, close, cls, rel, js=False):
    if close is not None:
        close.remove()
    main_el.children = []
    for n in dom.raw(html):
        main_el.append(n)
    if close is not None:
        main_el.append(close)
    if js:
        for n in dom.raw('<script src="%sassets/js/pages/hubs.js" defer></script>' % rel):
            main_el.append(n)
    main_el.add_class('hb', cls)


# --------------------------------------------------------------------------------------------------------------
# Product overview
# --------------------------------------------------------------------------------------------------------------

# the seven stages of the app's strategy spine, as FlowDesk's home shows them: count, state, how full the bar is
SPINE = [('Strategy', 3, 'content', 85), ('Feedback', 6, 'progress', 55), ('Opportunities', 5, 'content', 85),
         ('Solutions', 5, 'content', 85), ('Experiments', 7, 'content', 85), ('Roadmap', 1, 'progress', 55),
         ('Deliver', 5, 'progress', 55)]


def _capabilities(main_el, rel):
    secs = _secs(main_el)
    hero = main_el.find(cls='page-hero')
    loop = next((s for s in secs if s.find(cls='caps-loop') is not None), None)
    habits = main_el.find(cls='caps-narrative-section')
    model = next((s for s in secs if s.find(cls='caps-flow') is not None), None)
    close = main_el.find(cls='pg-close')
    if hero is None or loop is None or habits is None or model is None:
        return False

    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='page-hero__lead'))
    facts = [_t(li) for li in hero.find(cls='caps-hero-facts').find_all(tag='li')]
    cta = close.find(cls='btn--primary') if close is not None else None

    cards = {}
    for c in loop.find_all(cls='caps-card'):
        key = c.attrs.get('href', '').split('/')[-2]
        cards[key] = {'href': c.attrs.get('href'), 'h3': _t(c.find(tag='h3')), 'p': _t(c.find(cls='caps-card-desc')),
                      'name': _t(c.find(cls='caps-card-kicker')).split('/')[-1].strip()}
    panels = {}
    for pn in habits.find_all(cls='pg-vtabs__panel'):
        btn = pn.find(cls='btn')
        hc = pn.find(cls='caps-habit-card')
        src = hc.find(tag='a')
        prot = _t(pn.find(cls='caps-integrity-card').find(tag='span'))
        prop, _, why = prot.partition('. ')
        panels[pn.attrs.get('id')] = {
            'h3': _t(pn.find(tag='h3')), 'p': _t(pn.find(tag='p')), 'li': [_t(li) for li in pn.find_all(tag='li')],
            'href': btn.attrs.get('href'), 'btn': _t(btn), 'habit': _t(hc.find(tag='h4')), 'story': _t(hc.find(tag='p')),
            'src': src.html() if src is not None else '', 'prop': prop.strip(), 'why': why.strip()}
    tabs_names = {b.attrs.get('aria-controls'): _t(b).lstrip('0123456789').strip()
                  for b in habits.find_all(cls='pg-vtabs__tab')}

    def trim(text):     # the card's last line points at an example the hub does not hold
        return re.sub(r'\s*The example below follows[^.]*\.\s*$', '', text)

    H = []
    # ---- hero: the FlowDesk home, its spine rebuilt over it ----
    spine = ''.join(
        '<li><a class="hb-spine__stage hb-spine__stage--%s" href="#hb-explore" data-hb-stage="%d">'
        '<span class="hb-spine__top"><span class="hb-spine__dot" aria-hidden="true"></span><span class="hb-spine__n">%02d</span>'
        '<span class="hb-spine__count" aria-label="%d items">%d</span></span>'
        '<span class="hb-spine__name">%s</span>'
        '<span class="hb-spine__bar" aria-hidden="true"><span style="--v:%d%%"></span></span></a></li>'
        % (state, i + 1, i + 1, n, n, _e(name), v) for i, (name, n, state, v) in enumerate(SPINE))
    H.append(
        '<section class="hb-hero hb-band" aria-labelledby="hb-title"><div class="hb-wrap hb-hero__grid">'
        '<div class="hb-hero__text">'
        '<nav class="pg-crumb" aria-label="Breadcrumb"><a href="%sindex.html">Home</a><span aria-hidden="true">/</span>'
        '<span aria-current="page">Product</span></nav>'
        '<h1 id="hb-title" class="hb-hero__title">%s</h1><p class="hb-hero__lede">%s</p>'
        '<ul class="hb-facts">%s</ul>'
        '<div class="hb-actions">%s%s</div></div>'
        '<div class="hb-hero__stage">%s'
        '<div class="hb-spine" role="group" aria-labelledby="hb-spine-t">'
        '<div class="hb-spine__head"><p class="hb-spine__title" id="hb-spine-t">Your strategy spine</p>'
        '<span class="hb-spine__have">4/7 have content</span></div>'
        '<ol class="hb-spine__stages">%s</ol>'
        '</div><p class="hb-cap hb-hero__cap">FlowDesk’s home in the demo product, its spine rebuilt beside it. Pick a stage to open it below.</p>'
        '</div></div></section>'
        % (rel, _e(h1), _e(lede), ''.join('<li>%s%s</li>' % (_s('check'), _e(f)) for f in facts),
           cta.html() if cta is not None else '', demo.button('btn btn--secondary', industry='customer-support'),
           _win(rel, 'dashboard', 'The home page of FlowDesk, the demo product: the strategy spine from strategy and feedback '
                'through opportunities, solutions, experiments and roadmap to delivery, with how much each holds, and the '
                'KPIs below it: AI deflection rate 33 percent against a 45 percent target, deflection accuracy 86 percent, '
                'median time to resolution 5.6 hours.', 'hb-hero__win', eager=True),
           spine))

    # ---- the explorer: seven stages, each a screen and its detail, each leading to its capability ----
    stages = [
        ('Strategy', cards.get('strategize'), 'vision',
         'The product vision in the FlowDesk demo product: the vision statement, then who it is for, what they need, '
         'what they build and what they gain.',
         'hubs-vision', 'Close-up of the vision’s needs: higher AI deflection without losing customer trust, accurate routing '
         'of complex tickets to people, a way to see an account souring before the customer escalates, and a ticket '
         'workspace where two agents cannot collide.'),
        ('Feedback', cards.get('feedback'), 'feedback',
         'The Feedback page in the FlowDesk demo product: totals, then the newest feedback items, ideas and pain points, '
         'each with the customer who raised it.',
         'hubs-feedback', 'Close-up of two feedback items: ISSUE-2, two agents sent different answers to one customer, '
         'and ISSUE-1, the deflection engine quoted the wrong refund policy, with seven votes.'),
        ('Opportunities', dict(panels.get('discover', {}), name=tabs_names.get('discover', 'Discover')), 'opportunities',
         'The opportunities list in the FlowDesk demo product: five opportunities with their team, status and revenue impact.',
         'hubs-opps', 'Close-up of the five opportunities, from OPP-1, raise the deflection rate from 28 percent to 45 '
         'percent, to OPP-5, warn the support lead before the customer escalates.'),
        ('Solutions', cards.get('deliver'), 'solutions',
         'The solutions list in the FlowDesk demo product: five solutions, each with the version planned for it, its '
         'team and its status.',
         'hubs-tree', 'Close-up of the strategy tree: the objective to increase the AI deflection rate, the opportunity '
         'under it to raise the rate from 28 to 45 percent, and the solution that serves it, an AI deflection engine v2 '
         'on a retrieval-augmented pipeline.'),
        ('Experiments', dict(panels.get('strategize', {}), name=tabs_names.get('strategize', 'Strategize')), 'experiments',
         'The experiments board in the FlowDesk demo product: planned, running, reviewing results and finished.',
         'hubs-experiments', 'Close-up of the finished column: an alerting backtest on historical CSAT data, marked as '
         'having missed its target.'),
        ('Roadmap', cards.get('roadmap'), 'roadmap',
         'The FlowDesk 2026 roadmap in the demo product: Now, Next and Later, in swimlanes for deflection quality and '
         'agent throughput, holding epics and opportunities.',
         'hubs-roadmap', 'Close-up of the roadmap’s Now column: a retrieval-augmented deflection pipeline epic under '
         'deflection quality; an opportunity and an epic under agent throughput.'),
        ('Deliver', dict(panels.get('deliver', {}), name=tabs_names.get('deliver', 'Deliver')), 'versions',
         'The Versions page in the FlowDesk demo product: four active bets, the next release REL-46, and each version '
         'under its solution with status, exposure, outcome and release.',
         'hubs-versions', 'Close-up of versions grouped by solution: VER-204, AI deflection engine v2, under SOL-1, down '
         'to VER-207, proactive CSAT alerting v1, under SOL-5.'),
    ]
    tabs, pans = [], []
    for i, (name, c, full, falt, det, dalt) in enumerate(stages, 1):
        c = c or {}
        href = c.get('href', '')
        cap = c.get('name') or ''
        label = c.get('btn') or ('Explore ' + cap)
        label = label[0].upper() + label[1:].lower() if label else label
        tabs.append(
            '<button type="button" role="tab" id="hb-tab-%d" aria-controls="hb-stage-%d" aria-selected="%s" tabindex="%d" '
            'class="hb-xtab"><span class="hb-xtab__n" aria-hidden="true">%02d</span><span class="hb-xtab__name">%s</span></button>'
            % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(name)))
        pans.append(
            '<div role="tabpanel" id="hb-stage-%d" aria-labelledby="hb-tab-%d" class="hb-xpanel"%s>'
            '<div class="hb-xpanel__text"><p class="hb-xpanel__cap">%s<span>%s</span></p>'
            '<h3 class="hb-h3">%s</h3><p class="hb-body">%s</p>'
            '<a class="btn btn--secondary hb-xpanel__go" href="%s">%s</a></div>%s</div>'
            % (i, i, '' if i == 1 else ' hidden', _s('layers'), _e(cap), _e(c.get('h3', '')), _e(trim(c.get('p', ''))),
               _a(href), _e(label),
               _duo(rel, full, falt, det, dalt, SIZES[det], 'hb-duo--%d' % i)))
    lh2 = _t(loop.find(tag='h2'))
    llede = _t(loop.find(cls='lead'))
    ret = _t(loop.find(cls='caps-loop-return'))
    proof = [(_t(d.find(tag='strong')), _t(d.find(tag='span'))) for d in loop.find_all(cls='caps-proof-item')]
    # the lede's loop beside it: research to strategy to delivery to the next decision, outcomes coming back as evidence
    chain = [('Research', 'search'), ('can change', None), ('Strategy', 'target'), ('can shape', None), ('Delivery', 'zap'),
             ('outcomes can change', None), ('The next decision', 'scale')]
    loop_fig, rail_ret = '', '<p class="hb-x__return">%s<span>%s</span></p>' % (_s('rotate-ccw'), _e(ret))
    if all(w.lower() in llede.lower() for w, _i in chain):
        loop_fig = ('<figure class="hb-chain"><ol class="hb-chain__rows" aria-hidden="true">%s</ol>'
                    '<figcaption class="hb-chain__back">%s<span>%s</span></figcaption></figure>'
                    % (''.join('<li class="hb-chain__stop"><span class="hb-chain__node">%s</span><span>%s</span>%s</li>'
                               % (_s(i), _e(w), '<span class="hb-chain__lead"></span>' if k in (0, len(chain) - 1) else '')
                               if i else '<li class="hb-chain__verb">%s</li>' % _e(w) for k, (w, i) in enumerate(chain)),
                       _s('rotate-ccw'), _e(ret)))
        rail_ret = ''
    H.append(
        '<section class="hb-band hb-band--alt" id="hb-explore" aria-labelledby="hb-explore-h"><div class="hb-wrap">'
        '<div class="hb-split hb-split--explore"><div class="hb-head"><h2 id="hb-explore-h" class="hb-h2">%s</h2><p class="hb-lede">%s</p></div>%s</div>'
        '<div class="hb-x" data-w2-tabs data-tab="1">'
        '<div class="hb-x__rail%s"><div class="hb-x__tabs" role="tablist" aria-label="The seven stages">%s</div>%s</div>'
        '<div class="hb-x__panels">%s</div></div>'
        '<p class="hb-fine hb-x__foot">Every screen on this page is FlowDesk, the sample product in the live demo. %s</p>'
        '<dl class="hb-proof">%s</dl></div></section>'
        % (_e(lh2), _e(llede), loop_fig, '' if rail_ret else ' hb-x__rail--bare', ''.join(tabs), rail_ret, ''.join(pans),
           _demo_link('Open it and walk the same stages'),
           ''.join('<div class="hb-proof__item"><dt>%s</dt><dd>%s</dd></div>' % (_e(a), _e(b)) for a, b in proof)))

    # ---- habits: six capabilities under the three properties they protect ----
    hh2 = _t(habits.find(tag='h2'))
    hlede = _t(habits.find(cls='lead'))
    intro = habits.find(cls='caps-integrity-intro')
    ih3 = _t(intro.find(tag='h3'))
    ip = _t(intro.find(cls='caps-integrity-copy').find(tag='p'))
    props = [(_t(a.find(tag='h4')), _t(a.find(tag='p'))) for a in intro.find_all(cls='caps-principle')]
    note = intro.find(cls='caps-integrity-note')
    note_p = _t(note.find(tag='p'))
    note_a = note.find(tag='a')
    order = ['strategize', 'roadmap', 'discover', 'sage', 'feedback', 'deliver']
    icons = {'Traceable': 'git-branch', 'Honest': 'scale', 'Current': 'refresh-cw'}
    cols = []
    for prop, pdef in props:
        items = []
        for k in order:
            d = panels.get(k)
            if not d or d['prop'] != prop:
                continue
            items.append(
                '<li class="hb-habit"><a class="hb-habit__cap" href="%s">%s</a>'
                '<h4 class="hb-habit__title">%s</h4>'
                '<blockquote class="hb-habit__story"><p><strong>%s</strong> %s</p></blockquote>'
                '<p class="hb-habit__src">%s</p><p class="hb-habit__why">%s</p></li>'
                % (_a(d['href']), _e(tabs_names.get(k, k.title())), _e(d['h3']), _e(d['habit']), _e(d['story']),
                   d['src'], _e(d['why'])))
        cols.append('<div class="hb-prop"><div class="hb-prop__head"><h3 class="hb-h3 hb-prop__title">'
                    '<span class="hb-prop__icon" aria-hidden="true">%s</span>%s</h3><p>%s</p></div><ul class="hb-habits">%s</ul></div>'
                    % (_s(icons.get(prop, 'check')), _e(prop), _e(pdef), ''.join(items)))
    H.append(
        '<section class="hb-band" aria-labelledby="hb-habits-h"><div class="hb-wrap">'
        '<div class="hb-split hb-split--habits"><div><h2 id="hb-habits-h" class="hb-h2">%s</h2><p class="hb-lede">%s</p></div>'
        '<div><h3 class="hb-h3 hb-habits__intro">%s</h3><p class="hb-body">%s</p></div></div>'
        '<div class="hb-props">%s</div>'
        '<p class="hb-scale">%s <a class="hb-link" href="%s">%s</a></p></div></section>'
        % (_e(hh2), _e(hlede), _e(ih3), _e(ip), ''.join(cols), _e(note_p),
           _a(note_a.attrs.get('href', '')) if note_a is not None else '',
           _e(_t(note_a).replace('→', '').strip()) if note_a is not None else ''))

    # ---- underneath: what stays connected, and the three layers it runs on ----
    mh2 = _t(model.find(tag='h2'))
    mlede = _t(model.find(cls='lead'))
    flow_t = _t(model.find(cls='caps-band').find(tag='h3'))
    flow = [_t(li.find(cls='caps-pill')) for li in model.find(cls='caps-flow').find_all(tag='li')]
    mcards = {}
    for c in model.find_all(cls='caps-card'):
        key = c.attrs.get('href', '').split('/')[-2]
        mcards[key] = {'href': c.attrs.get('href'), 'h3': _t(c.find(tag='h3')), 'p': _t(c.find(cls='caps-card-desc')),
                       'cta': _t(c.find(cls='caps-card-cta')).replace('→', '').strip()}
    disc = cards.get('discover', {})
    layers = [
        ('integrations', 'Integrations', mcards.get('integrations', {}), 'hubs-integrations',
         'The integrations catalog in the FlowDesk demo product: Apps, MCP, API keys and Webhooks, then 103 apps in '
         'categories such as issue trackers and delivery, docs and knowledge, support and feedback.'),
        ('discover', 'Discover', dict(disc, cta='Explore Discover'), 'hubs-labels',
         'Assumptions in the FlowDesk demo product, each with its evidence label: one where the evidence disagrees, '
         'two where no evidence was found.'),
        ('collaboration', 'Document Hub', mcards.get('collaboration', {}), 'hubs-prds',
         'The PRDs list in the FlowDesk demo product: three published PRDs, among them the FlowDesk H2 2025 PRD for the '
         'AI deflection engine v2, the collaborative workspace and proactive CSAT alerting.'),
    ]
    rows, planes = [], []
    for i, (key, name, d, img, alt) in enumerate(layers, 1):
        rows.append('<li class="hb-layer" data-hb-layer="%d"><p class="hb-layer__name">%s</p><h3 class="hb-h3">%s</h3>'
                    '<p class="hb-card-text">%s</p><a class="hb-link" href="%s">%s</a></li>'
                    % (i, _e(name), _e(d.get('h3', '')), _e(trim(d.get('p', ''))), _a(d.get('href', '')),
                       _e(d.get('cta', 'Explore ' + name))))
        planes.append('<div class="hb-plane hb-plane--%d"><span class="hb-plane__tag">%s</span>%s</div>'
                      % (i, _e(name), _det(rel, img, alt, SIZES[img], 'hb-fade' if img in FADE else '')))
    ring = ''.join('<li style="--i:%d">%s</li>' % (i, _e(f)) for i, f in enumerate(flow))
    H.append(
        '<section class="hb-band hb-band--alt" aria-labelledby="hb-model-h"><div class="hb-wrap">'
        '<div class="hb-split hb-split--model"><div><h2 id="hb-model-h" class="hb-h2">%s</h2><p class="hb-lede">%s</p></div>'
        '<figure class="hb-ring" aria-labelledby="hb-ring-t"><figcaption id="hb-ring-t" class="hb-ring__title">%s</figcaption>'
        '<ol class="hb-ring__nodes" style="--n:%d">%s</ol><span class="hb-ring__loop" aria-hidden="true">%s</span></figure></div>'
        '<div class="hb-under"><ol class="hb-layers">%s</ol><div class="hb-planes" aria-hidden="false">%s</div></div>'
        '</div></section>'
        % (_e(mh2), _e(mlede), _e(flow_t), len(flow), ring, _s('rotate-ccw'), ''.join(rows), ''.join(planes)))

    _finish(main_el, ''.join(H), close, 'hb-caps', rel, js=True)
    main_el.remove_class('caps-page')


# --------------------------------------------------------------------------------------------------------------
# Product integrity architecture
# --------------------------------------------------------------------------------------------------------------

LABELS = {'corroborated': ('Backed by evidence', 'success'), 'contradicted': ('Evidence disagrees', 'danger'),
          'claimed': ('Evidence inconclusive', 'warning'), 'unsupported': ('No evidence found', 'neutral')}


def _pill(state):
    w, tone = LABELS[state]
    return '<span class="hb-pill hb-pill--%s">%s</span>' % (tone, _e(w))


def _architecture(main_el, rel):
    secs = _secs(main_el)
    by = {}
    for s in secs:
        h = s.find(tag='h2')
        if h is not None:
            by[_t(h)] = s
    hero = main_el.find(cls='page-hero')
    close = main_el.find(cls='pg-close')

    def sec(start):
        return next((v for k, v in by.items() if k.startswith(start)), None)

    read, para, statuses, tools, limits, short = (sec('What gets read'), sec('One paragraph'), sec('Four evidence'),
                                                 sec('The tools'), sec('What this doesn'), sec('The short version'))
    if None in (hero, read, para, statuses, tools, limits, short):
        return False

    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='page-hero__lead'))
    cta = close.find(cls='btn--primary') if close is not None else None

    H = []
    H.append(
        '<section class="hb-hero hb-band" aria-labelledby="hb-title"><div class="hb-wrap hb-hero__grid">'
        '<div class="hb-hero__text">'
        '<nav class="pg-crumb" aria-label="Breadcrumb"><a href="%sproduct-integrity/index.html">Product integrity</a>'
        '<span aria-hidden="true">/</span><span aria-current="page">Architecture</span></nav>'
        '<h1 id="hb-title" class="hb-hero__title">%s</h1><p class="hb-hero__lede">%s</p>'
        '<ol class="hb-order" aria-label="On this page">'
        '<li><a href="#hb-read">What gets read</a></li><li><a href="#hb-steps">One paragraph, step by step</a></li>'
        '<li><a href="#hb-status">The four statuses</a></li><li><a href="#hb-limits">Its limits</a></li></ol>'
        '<div class="hb-actions">%s%s</div></div>'
        '<div class="hb-hero__stage hb-hero__stage--pia">%s</div></div></section>'
        % (rel, _e(h1), _e(lede), cta.html() if cta is not None else '',
           demo.button('btn btn--secondary', industry='customer-support'),
           _duo(rel, 'evidence-data',
                'Evidence data in the FlowDesk demo product: uploaded documents such as the PRD, persona doc, OKR doc and '
                'CSAT research, each with its processing status.',
                'hubs-reading',
                'Close-up of one document Sage did not read: the sales deck summary is marked Not Read, and a note says '
                'Sage has not read this document yet because it could not tell what kind of document it is.',
                SIZES['hubs-reading'], 'hb-duo--hero',
                'Each document shows whether Sage read it. This one it could not, and it says so.')))

    # ---- what gets read: two inputs, the two screens they come from ----
    cards = read.find_all(cls='lb-card')
    ins = []
    for c in cards:
        bits = [b.strip() for b in re.split(r'<br\s*/?>\s*<br\s*/?>', c.find(cls='lb-card__desc').inner_html())]
        txt = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', b)).strip() for b in bits]
        ins.append((_t(c.find(tag='h3')), txt[0] if txt else '', txt[1] if len(txt) > 1 else ''))
    steps = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in read.find_all(cls='lb-list__item')]
    runs = _t(read.find(cls='lb-callout'))
    shots = [('hubs-files', 'Documents brought into the FlowDesk demo product: Markdown files such as the PRD, persona doc, '
              'OKR doc, CSAT research and product strategy, each uploaded as a file.', 'snapshot', 'file-text'),
             ('hubs-opps', 'Opportunities the FlowDesk team wrote in the demo product, OPP-1 to OPP-5.', 'live', 'zap')]
    inputs = ''.join(
        '<li class="hb-input hb-input--%s"><div class="hb-input__text"><p class="hb-input__kind">%s<span>%s</span></p>'
        '<h3 class="hb-h3">%s</h3><p class="hb-card-text">%s</p></div>%s</li>'
        % (sh[2], _s(sh[3]), _e(c[2]), _e(c[0]), _e(c[1]), _det(rel, sh[0], sh[1], SIZES[sh[0]]))
        for c, sh in zip(ins, shots))
    H.append(
        '<section class="hb-band hb-band--alt" id="hb-read" aria-labelledby="hb-read-h"><div class="hb-wrap">'
        '<div class="hb-head"><h2 id="hb-read-h" class="hb-h2">%s</h2></div>'
        '<ul class="hb-inputs">%s</ul>'
        '<div class="hb-merge" aria-hidden="true"><span></span>%s<span></span></div></div></section>'
        % (_e(_t(read.find(tag='h2'))), inputs,
           '<span class="hb-merge__word">%sOne pipeline for both</span>' % _s('git-branch')))

    # ---- one paragraph through the four steps ----
    quote = _t(para.find(cls='lb-quote__text')).strip('"“”')
    srcfile = _t(para.find(cls='lb-quote__author'))
    claims = [_t(li.find(tag='span')) for li in para.find(cls='pg-claims__list').find_all(tag='li')]
    verdict = _t(para.find(cls='lb-richtext'))
    # where each of the four claims sits in the paragraph's own words
    marks = [('Enterprise buyers churn', 1), ('because onboarding takes too long', 2),
             ('Shortening setup to under a day', 3), ('will cut first-year churn by roughly a third', 4)]
    qhtml = _e(quote)
    for words, k in marks:
        qhtml = qhtml.replace(_e(words), '<mark class="hb-c hb-c--%d"><span class="hb-c__n" aria-hidden="true">%d</span>%s</mark>'
                              % (k, k, _e(words)), 1)
    states = ['corroborated', 'unsupported', 'unsupported', 'unsupported']
    checks = ['One piece of evidence supports it', 'Nothing linked behind it', 'Nothing linked behind it', 'Nothing linked behind it']
    crow = ''.join(
        '<li class="hb-claim hb-claim--%s"><span class="hb-claim__n" aria-hidden="true">%d</span>'
        '<span class="hb-claim__text">%s</span>'
        '<span class="hb-claim__src">%s%s</span>'
        '<span class="hb-claim__check">%s%s</span>'
        '<span class="hb-claim__state">%s</span></li>'
        % ('ok' if st == 'corroborated' else 'none', i + 1, _e(c), _s('paperclip'), _e(srcfile),
           _s('check' if st == 'corroborated' else 'search'), _e(chk), _pill(st))
        for i, (c, st, chk) in enumerate(zip(claims, states, checks)))
    # where the four claims end up, beside the verdict that sums them up (the states step 4 shows)
    tally = ('<figure class="hb-tally" aria-hidden="true"><ol class="hb-tally__claims">%s</ol><ul class="hb-tally__key">'
             '<li class="hb-tally__k hb-tally__k--ok">%s<span>%s</span>%s</li><li class="hb-tally__k hb-tally__k--none">%s<span>%s</span>%s</li>'
             '</ul></figure>'
             % (''.join('<li class="hb-tally__c hb-tally__c--%s"><span class="hb-tally__box">%d</span><span class="hb-tally__t">%s</span></li>'
                        % ('ok' if st == 'corroborated' else 'none', i + 1, _e(c))
                        for i, (c, st) in enumerate(zip(claims, states))),
                _s('check'), _e(checks[0]), _pill('corroborated'), _s('search'), _e(checks[1]), _pill('unsupported')))
    icons = ['file-text', 'share-2', 'search', 'tag']
    tabs = ''.join(
        '<button type="button" role="tab" id="hb-st-%d" aria-controls="hb-sp-%d" aria-selected="%s" tabindex="%d" class="hb-node">'
        '<span class="hb-node__icon" aria-hidden="true">%s</span><span class="hb-node__n">Step %d</span>'
        '<span class="hb-node__name">%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _s(icons[i - 1]), i, _e(t))
        for i, (t, _d) in enumerate(steps, 1))
    pans = ''.join(
        '<div role="tabpanel" id="hb-sp-%d" aria-labelledby="hb-st-%d" class="hb-steptext"%s><h3 class="hb-h3">%s</h3><p class="hb-body">%s</p></div>'
        % (i, i, '' if i == 1 else ' hidden', _e(t), _e(d)) for i, (t, d) in enumerate(steps, 1))
    H.append(
        '<section class="hb-band" id="hb-steps" aria-labelledby="hb-steps-h"><div class="hb-wrap">'
        '<div class="hb-head"><h2 id="hb-steps-h" class="hb-h2">%s</h2>'
        '<p class="hb-lede">One paragraph from %s, through the four steps. Pick a step.</p></div>'
        '<div class="hb-pipe" data-w2-tabs data-w2-noauto data-tab="1">'
        '<div class="hb-pipe__nodes" role="tablist" aria-label="The four steps">%s</div>'
        '<div class="hb-pipe__body"><div class="hb-pipe__text">%s</div>'
        '<figure class="hb-doc" aria-label="The paragraph and its four claims at this step">'
        '<p class="hb-doc__file">%s%s</p><blockquote class="hb-doc__quote"><p>“%s”</p></blockquote>'
        '<ol class="hb-claims">%s</ol></figure></div></div>'
        '<div class="hb-split hb-split--verdict"><div><p class="hb-verdict">%s</p>'
        '<p class="hb-runs">%s<span>%s</span></p></div>%s</div></div></section>'
        % (_e(_t(para.find(tag='h2'))), _e(srcfile), tabs, pans, _s('file-text'), _e(srcfile), qhtml, crow,
           _e(verdict), _s('clock'), _e(runs), tally))

    # ---- four statuses: evidence for, evidence against ----
    defs = {}
    for g in statuses.find_all(cls='cmp-group'):
        defs[_t(g.find(cls='cmp-cell--before')).lower()] = _t(g.find(cls='cmp-cell--after'))
    defs['unsupported'] = re.sub(r'\s*Claimed was never looked into;[^.]*\.', ' Nothing turned up.', defs.get('unsupported', '')).strip()
    defs['claimed'] = 'Evidence was found, but not enough to decide either way.'
    note = _t(statuses.find(cls='lb-richtext'))
    cell = lambda st, cls: ('<div class="hb-grid4__cell hb-grid4__cell--%s">%s<p>%s</p></div>'
                            % (cls, _pill(st), _e(defs.get(st, ''))))
    H.append(
        '<section class="hb-band hb-band--alt" id="hb-status" aria-labelledby="hb-status-h"><div class="hb-wrap">'
        '<div class="hb-head"><h2 id="hb-status-h" class="hb-h2">%s</h2></div>'
        '<div class="hb-split hb-split--status">'
        '<figure class="hb-grid4" aria-label="The four statuses by the evidence for and against a claim">'
        '<p class="hb-grid4__y" aria-hidden="true">Evidence against it</p><p class="hb-grid4__x" aria-hidden="true">Evidence for it</p>'
        '<div class="hb-grid4__cells">%s%s%s%s</div></figure>'
        '<div><p class="hb-statement">%s</p>%s</div></div></div></section>'
        % (_e(_t(statuses.find(tag='h2'))),
           cell('contradicted', 'tl'), cell('claimed', 'tr'), cell('unsupported', 'bl'), cell('corroborated', 'br'),
           _e(note),
           _duo(rel, 'assumptions', 'The Assumptions page in the FlowDesk demo product: Sage’s suggested assumptions, the '
                'counts of what to test first, and the table of assumptions with their evidence labels.',
                'hubs-labels', 'Close-up of the assumptions table: one assumption where the evidence disagrees and two where '
                'no evidence was found, each marked required.', SIZES['hubs-labels'], 'hb-duo--status',
                'The same labels on FlowDesk’s assumptions, in the demo product.')))

    # ---- the tools ----
    tp = [_t(x) for x in tools.find(cls='lb-richtext').find_all(tag='p')]
    tbtn = tools.find(cls='btn')
    doors = ['REST API', 'Webhooks', 'An integration layer you extend']
    H.append(
        '<section class="hb-band" aria-labelledby="hb-tools-h"><div class="hb-wrap hb-split hb-split--tools">'
        '<div><h2 id="hb-tools-h" class="hb-h2">%s</h2><p class="hb-lede">%s</p><p class="hb-body">%s</p>'
        '<ul class="hb-doors">%s</ul>'
        '<div class="hb-actions"><a class="btn btn--secondary" href="%s">See what connects</a></div></div>%s</div></section>'
        % (_e(_t(tools.find(tag='h2'))), _e(tp[0] if tp else ''), _e(tp[1] if len(tp) > 1 else ''),
           ''.join('<li>%s%s</li>' % (_s('link'), _e(d)) for d in doors),
           _a(tbtn.attrs.get('href', '') if tbtn is not None else ''),
           _duo(rel, 'integrations', 'The integrations page in the FlowDesk demo product: categories of apps on the left, '
                'and the apps available to connect, such as Aha!, airfocus, Amplitude and Asana.',
                'hubs-integrations', 'Close-up of the integrations page: tabs for Apps, MCP, API keys and Webhooks; 103 apps, '
                '37 available to connect, in categories such as issue trackers and delivery, PM platform import, docs and '
                'knowledge, OKR and strategy, and support and feedback.', SIZES['hubs-integrations'], 'hb-duo--tools')))

    # ---- what it doesn't do ----
    lims = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in limits.find_all(cls='lb-list__item')]
    H.append(
        '<section class="hb-band hb-band--alt" id="hb-limits" aria-labelledby="hb-limits-h"><div class="hb-wrap hb-split hb-split--limits">'
        '<div><h2 id="hb-limits-h" class="hb-h2">%s</h2><ul class="hb-limits">%s</ul></div>'
        '<figure class="hb-sage">%s<figcaption class="hb-cap">Sage in the FlowDesk demo product, asked which roadmap items rest '
        'on assumptions no evidence backs yet. Its answer opens with what it could not do. %s</figcaption></figure>'
        '</div></section>'
        % (_e(_t(limits.find(tag='h2'))),
           ''.join('<li><span class="hb-limits__icon" aria-hidden="true">%s</span><h3 class="hb-h3">%s</h3><p class="hb-card-text">%s</p></li>'
                   % (_s('x'), _e(a), _e(b)) for a, b in lims),
           _det(rel, 'hubs-limits', 'Sage’s answer in the FlowDesk demo product to: which roadmap items rest on assumptions '
                'that no evidence backs yet, and what should we test first? It begins: Two limits on this answer. The '
                'assumption-ranking step returned no data, so nothing here is ranked by a computed value-of-information score.',
                SIZES['hubs-limits'], 'hb-sage__shot'),
           _demo_link('Read the whole answer in the demo')))

    # ---- the short version, ready to forward ----
    sp = [_t(x) for x in short.find(cls='lb-callout').find_all(tag='p')]
    H.append(
        '<section class="hb-band" aria-labelledby="hb-short-h"><div class="hb-wrap hb-split hb-split--short">'
        '<div><h2 id="hb-short-h" class="hb-h2">%s</h2><p class="hb-lede">Two paragraphs, for whoever sent you here.</p></div>'
        '<figure class="hb-note"><div class="hb-note__head"><p class="hb-note__to">%sShorter Loop, in short</p>'
        '<button type="button" class="hb-copy" data-hb-copy="hb-short-text">%s<span>Copy</span></button></div>'
        '<div id="hb-short-text" class="hb-note__body">%s</div></figure></div></section>'
        % (_e(_t(short.find(tag='h2'))), _s('mail'), _s('file-text'), ''.join('<p>%s</p>' % _e(x) for x in sp)))

    _finish(main_el, ''.join(H), close, 'hb-pia', rel, js=True)


# --------------------------------------------------------------------------------------------------------------
# Break-even
# --------------------------------------------------------------------------------------------------------------

# break-even, round 3 (2026-12-13): the key to the five fields, what one product includes, what the sums assume
BE_FIELDS = [
    ('People who need to contribute', 'The people your current tool bills for. The comparison pages name that seat a maker '
     '(Productboard), a user (Aha! and Asana) or a creator (Jira Product Discovery). Leave out read-only viewers.'),
    ('What your current tool charges per contributor', 'The monthly rate on your invoice after discounts, not the list price. '
     'If you pay yearly, divide the yearly seat price by 12.'),
    ('Separate products you run', 'Count products, not teams. Several teams can share one product; a product has its own '
     'vision, business model and product data.'),
    ('Contributors you’ll add per year', 'The people your hiring plan adds who would need a seat. Zero if headcount is flat.'),
    ('People priced out today', 'The people who would read customer evidence if a seat were free. This box changes no sum. '
     'It fills the login chart further down.'),
]
BE_INCLUDED = [
    'Every capability (strategy, roadmaps, discovery, feedback and delivery), with no higher tier to buy.',
    'Unlimited people on the product.',
    '50,000 AI credits a month.',
    'Every native connector, SSO, and EU data residency in Frankfurt.',
]
BE_ASSUMED = [
    ('Annual billing.', 'If you pay monthly, use $600 in place of $500. Break-even is then $600 × products ÷ your rate, '
     'rounded up.'),
    ('A steady price on our side.', 'The price you start on is the price you renew on.'),
    ('The same hiring each year.', 'Year two adds your yearly number once; year three adds it twice.'),
    ('The same number of products', 'for all three years.'),
]
BE_LEFT_OUT = [
    ('Upgrades on your current tool,', 'such as a higher tier or add-ons.'),
    ('Switching.', 'The comparison pages say what comes across when you switch, and what doesn’t.'),
    ('The people priced out.', 'The login chart counts them. No sum puts a price on them.'),
]


def _break_even(main_el, rel):
    tool = main_el.find(cls='be-tool')
    head = main_el.find(cls='be-hero')
    close = main_el.find(cls='pg-close')
    bsecs = main_el.find_all(cls='be-section')
    if tool is None or head is None or len(bsecs) < 2:
        return False
    h1 = _t(head.find(tag='h1'))
    lede = _t(head.find(cls='be-standfirst'))
    why, flat = bsecs[0], bsecs[1]
    fine = _t(close.find(cls='pg-fine')) if close is not None else ''

    tool.remove()
    tool.add_class('hb-tool')
    H = []
    H.append(
        '<section class="hb-hero hb-hero--tool hb-band" aria-labelledby="hb-title"><div class="hb-wrap">'
        '<div class="hb-tool-head"><div>'
        '<nav class="pg-crumb" aria-label="Breadcrumb"><a href="%spricing/index.html">Pricing</a><span aria-hidden="true">/</span>'
        '<span aria-current="page">Break-even calculator</span></nav>'
        '<h1 id="hb-title" class="hb-hero__title">%s</h1><p class="hb-hero__lede">%s</p></div>'
        '<p class="hb-tool-head__safe">%sNothing entered here leaves your browser.</p></div>'
        '<div id="hb-tool-slot"></div>'
        '<div class="hb-work" data-hb-work aria-live="polite">'
        '<div class="hb-work__sums"><h2 class="hb-h3">The arithmetic, in front of you</h2>'
        '<ol class="hb-sums"><li class="hb-sum hb-sum--them"><span class="hb-sum__who">Your current tool</span>'
        '<span class="hb-sum__math" data-hb="them-math"></span></li>'
        '<li class="hb-sum hb-sum--sl"><span class="hb-sum__who">Shorter Loop</span>'
        '<span class="hb-sum__math" data-hb="sl-math"></span></li>'
        '<li class="hb-sum hb-sum--be"><span class="hb-sum__who">Break-even</span>'
        '<span class="hb-sum__math" data-hb="be-math"></span></li></ol></div>'
        '<figure class="hb-years"><figcaption class="hb-h3">Each of the next three years</figcaption>'
        '<div class="hb-years__plot" data-hb="years"></div>'
        '<p class="hb-years__key"><span class="hb-key hb-key--them">Your current tool</span>'
        '<span class="hb-key hb-key--sl">Shorter Loop</span></p></figure></div>'
        '</div></section>' % (rel, _e(h1), _e(lede), _s('lock')))

    # what to type in each box: a key to the five fields, one card per field (round 3, 2026-12-13)
    cards = ''.join('<li class="hb-field"><p class="hb-field__label">%s</p><p class="hb-card-text">%s</p></li>' % (_e(a), _e(b))
                    for a, b in BE_FIELDS)
    H.append(
        '<section class="hb-band hb-band--alt hb-band--key" aria-labelledby="hb-key-h"><div class="hb-wrap">'
        '<ul class="hb-fields"><li class="hb-fields__head"><h2 id="hb-key-h" class="hb-h2">What to type in each box</h2>'
        '<p class="hb-lede">The verdict rests on five numbers. Here is where to find each one.</p></li>%s</ul>'
        '</div></section>' % cards)

    # why we won't publish their price: six sources, six numbers, none of them ours to print
    wp = [_t(x) for x in why.find_all(tag='p')]
    m = re.search(r'\$(\d+) per product per month billed annually, \$(\d+) monthly', fine)
    annual, monthly = (m.group(1), m.group(2)) if m else ('500', '600')
    tags = ''.join('<li class="hb-tag hb-tag--q"><span class="hb-tag__src">Source %d</span><span class="hb-tag__v">?</span></li>' % i
                   for i in range(1, 7))
    H.append(
        '<section class="hb-band" aria-labelledby="hb-why-h"><div class="hb-wrap hb-split hb-split--why">'
        '<div><h2 id="hb-why-h" class="hb-h2">%s</h2><p class="hb-body">%s</p><p class="hb-body">%s</p></div>'
        '<figure class="hb-tags" aria-label="Six sources, six different numbers for the same plan; one number we publish">'
        '<ul class="hb-tags__six">%s</ul>'
        '<p class="hb-tags__cap">Six sources, six different numbers for the same plan.</p>'
        '<div class="hb-ours"><p class="hb-ours__who">The one we publish</p>'
        '<p class="hb-ours__price"><span class="hb-ours__v">$%s</span><span class="hb-ours__per">per product per month, billed annually</span></p>'
        '<p class="hb-ours__more">$%s monthly · unlimited people</p></div></figure></div></section>'
        % (_e(_t(why.find(tag='h2'))), _e(wp[0] if wp else ''), _e(wp[1] if len(wp) > 1 else ''), tags, annual, monthly))

    # what one product includes: the flat line's side of the comparison, with the stages of one FlowDesk product
    inc = ''.join('<li><span class="hb-limits__icon hb-limits__icon--ok" aria-hidden="true">%s</span><p class="hb-card-text">%s</p></li>'
                  % (_s('check'), t) for t in BE_INCLUDED)
    H.append(
        '<section class="hb-band hb-band--alt" aria-labelledby="hb-inc-h"><div class="hb-wrap">'
        '<div class="hb-split hb-split--inc"><div><h2 id="hb-inc-h" class="hb-h2">What one product includes</h2>'
        '<p class="hb-lede">The flat line on the chart is the whole bill for one product. Before you set it against a seat rate, '
        'check what sits on each side.</p>'
        '<h3 class="hb-h3 hb-inc__title">Included, at $%s per product per month billed annually</h3>'
        '<ul class="hb-limits hb-limits--inc">%s</ul></div>'
        '<div class="hb-inc__side">'
        '<div class="hb-box"><h3 class="hb-h3">Charged separately, only if you ask</h3>'
        '<p class="hb-card-text">Dedicated support, contractual service guarantees and dedicated infrastructure. '
        'Scoped with you, from $%s per product per month.</p></div>'
        '<div class="hb-box"><h3 class="hb-h3">Not built yet</h3>'
        '<p class="hb-card-text">Searching raw feedback across several products.</p></div>'
        '<p class="hb-body">Then check your current tool the same way. If a feature you rely on sits on a higher plan, '
        'use that plan’s rate.</p></div></div>'
        '<figure class="hb-stages"><div class="hb-stages__scroll" tabindex="0" role="group" aria-label="The seven stages of one '
        'FlowDesk product, scrolls sideways on small screens">%s</div>'
        '<figcaption class="hb-cap">The seven stages of one product, from strategy to delivery, in the FlowDesk demo product. '
        'All seven come with the one price.</figcaption></figure>'
        '</div></section>'
        % (annual, inc, annual,
           _det(rel, 'hubs-be-stages', 'The strategy spine on the home page of the FlowDesk demo product: seven stages, Strategy, '
                'Feedback, Opportunities, Solutions, Experiments, Roadmap and Deliver, each with its count of items and a progress bar.',
                SIZES['hubs-be-stages'], 'hb-stages__win')))

    # the flat line: who gets a login
    fp = [_t(x) for x in flat.find_all(tag='p')]
    pull = _t(flat.find(tag='blockquote'))
    H.append(
        '<section class="hb-band" aria-labelledby="hb-flat-h"><div class="hb-wrap">'
        '<div class="hb-split hb-split--flat"><div><h2 id="hb-flat-h" class="hb-h2">%s</h2><p class="hb-lede">%s</p>'
        '<blockquote class="hb-pull"><p>%s</p></blockquote>'
        '<p class="hb-body">%s</p><p class="hb-body">%s</p></div>'
        '<figure class="hb-seats" data-hb-seats aria-labelledby="hb-seats-cap">'
        '<figcaption id="hb-seats-cap" class="hb-h3">Who gets a login, from your numbers above</figcaption>'
        '<div class="hb-seats__row"><p class="hb-seats__name">Priced per seat</p><p class="hb-seats__sum" data-hb="seat-sum"></p>'
        '<div class="hb-seats__dots" data-hb="seat-dots" aria-hidden="true"></div></div>'
        '<div class="hb-seats__row"><p class="hb-seats__name">Priced per product</p><p class="hb-seats__sum" data-hb="flat-sum"></p>'
        '<div class="hb-seats__dots" data-hb="flat-dots" aria-hidden="true"></div></div>'
        '<p class="hb-seats__key"><span class="hb-key hb-key--in">Has a login</span><span class="hb-key hb-key--out">Priced out</span></p>'
        '</figure></div>'
        '%s</div></section>'
        % (_e(_t(flat.find(tag='h2'))), _e(fp[0] if fp else ''), _e(pull), _e(fp[1] if len(fp) > 1 else ''),
           _e(fp[2] if len(fp) > 2 else ''),
           _duo(rel, 'feedback', 'The Feedback page in the FlowDesk demo product: totals, then the newest feedback items, '
                'ideas and pain points, each with the customer who raised it.',
                'hubs-feedback', 'Close-up of two feedback items: two agents sent different answers to one customer, and '
                'the deflection engine quoted the wrong refund policy.', SIZES['hubs-feedback'], 'hb-duo--flat',
                'What a login opens: what customers said, here in FlowDesk, the demo product. %s'
                % _demo_link('Open it'))))

    # what the arithmetic assumes, what it leaves out, and where the comparison pages and the ROI calculator come in
    def ledger(rows):
        return ''.join('<li><p class="hb-card-text"><b>%s</b> %s</p></li>' % (a, b) for a, b in rows)
    H.append(
        '<section class="hb-band hb-band--alt" aria-labelledby="hb-asm-h"><div class="hb-wrap">'
        '<div class="hb-head"><h2 id="hb-asm-h" class="hb-h2">What the arithmetic assumes</h2>'
        '<p class="hb-lede">The sums are short on purpose. These are the assumptions inside them, and the costs they leave out.</p></div>'
        '<div class="hb-ledger"><div><h3 class="hb-h3">Assumed</h3><ul class="hb-ledger__list">%s</ul></div>'
        '<div><h3 class="hb-h3">Not in the sums</h3><ul class="hb-ledger__list">%s</ul></div></div>'
        '<p class="hb-fine hb-ledger__fine">The difference figures are the gap either way. Below break-even, the figure is how much '
        'more Shorter Loop would cost than your current tool.</p>'
        '<div class="hb-box hb-box--next"><p class="hb-body">The pages <a class="hb-link" href="%scompare/index.html">comparing us '
        'with Productboard, Aha!, Jira Product Discovery and Asana</a> each set out this sum. Where a page has a calculator, it '
        'opens at a starting rate so its chart isn’t empty.</p>'
        '<p class="hb-body">A starting rate isn’t a price we quote. Type the rate from your invoice and break-even moves. '
        'Below it, the tool you have costs less. The question then is whether finding out sooner is worth what Shorter Loop '
        'costs a year. <a class="hb-link" href="%sshorter-loop-return-on-investment/index.html">The ROI calculator works that '
        'out.</a></p></div>'
        '</div></section>' % (ledger(BE_ASSUMED), ledger(BE_LEFT_OUT), rel, rel))

    if close is not None:
        close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    slot = main_el.find(pred=lambda n: not n.is_text and n.attrs.get('id') == 'hb-tool-slot')
    slot.replace_with(tool)
    if close is not None:
        main_el.append(close)
    for n in dom.raw('<script src="%sassets/js/pages/hubs.js" defer></script>' % rel):
        main_el.append(n)
    main_el.add_class('hb', 'hb-be')
    main_el.remove_class('be-page')
