"""The Product Integrity family, laid out again (2026-12-13): product-integrity, product-decision-failure-modes,
product-integrity-high-performing-organizations, failure-ontology and org-chart.

One family idea runs through all five: the thread of reasoning. It is drawn as a line that holds between the parts
of a decision and breaks where the reasoning is lost. Each page spends it differently:

  * product-integrity: the hero is a relay of five handoffs whose thread breaks once, on load; the six links Shorter
    Loop keeps are a stepper beside the FlowDesk screen that holds each one.
  * product-decision-failure-modes: the 52 modes are drawn as a specimen chart, one cell per mode in its category's
    column; a cell opens that mode in the catalog.
  * failure-ontology: the catalog is a map, the six decisions on one line with the three cross-cutting groups as
    layers under all six, after the chain from working condition to consequence.
  * product-integrity-high-performing-organizations and org-chart: Read mode, a 68ch column beside a sticky contents
    rail, side notes in the margin. The org chart is drawn as one, with the six areas pinned where they live.

Words are the pages' own, read from the built DOM. Script-driven tools (fo-modes, fo-sheet, fo-scan, org-diag, the
w2-states accordions) and the FAQ nodes are moved intact. Screenshots are the FlowDesk demo product, light and dark.
"""
import math
import os
import re
from html import escape

from .. import demo
from .. import dom
from .. import icons as I

APP = 'assets/images/app/'


# ---- small helpers ---------------------------------------------------------------------------------------------
def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _ih(n):
    """Inner HTML of a paragraph, links and emphasis kept."""
    return n.inner_html().strip() if n is not None else ''


def _secs(main_el):
    return [s for s in main_el.children if not s.is_text and s.tag in ('section', 'header', 'nav', 'div')]


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))                  # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def _ctas(node, cls='ig-actions'):
    return '<div class="%s">%s</div>' % (cls, node.inner_html()) if node is not None else ''


# ---- round 2: native-resolution details, shown in pairs ---------------------------------------------------------
# Each detail was cut with PIL from the raw 2880 by 1800 captures (2x of a 1440 by 900 window), never scaled, and is
# shown at most at half its pixel width: the app's own text size, sharp on a 2x screen and never enlarged.
# key: (pixel width, pixel height, the screen it was cut from, its box on that screen in % (x, y, w, h)).
DETAIL = 'assets/images/app/detail/integrity-'
DETAILS = {
    'ev-files': (1088, 666, 'evidence-data', (6.2, 28.11, 37.81, 37.04)),
    'sage-table': (1434, 530, 'sage-top', (37.4, 56.88, 49.79, 29.43)),
    'sage-suggest': (1416, 274, 'assumptions', (5.79, 39.68, 49.17, 15.21)),
    'assume-rows': (1368, 345, 'assumptions', (5.79, 74.74, 47.52, 19.18)),
    'roadmap-lane': (1190, 1030, 'roadmap', (5.79, 16.87, 41.32, 57.21)),
    'opp-board': (1291, 518, 'opportunities', (5.37, 6.28, 44.83, 28.77)),
    'version-head': (1273, 310, 'version', (5.37, 10.58, 44.21, 17.2)),
    'version-scope': (1190, 198, 'version', (5.79, 75.73, 41.32, 11.04)),
    'version-crit': (1368, 232, 'version', (5.79, 48.94, 47.52, 12.9)),
    'version-verdict': (676, 416, 'version', (74.79, 67.46, 23.47, 23.15)),
    'sage-actions': (1101, 446, 'sage', (37.4, 56.55, 38.22, 24.8)),
    'exp-gate': (1347, 708, 'experiment', (5.37, 10.91, 46.78, 39.35)),
}
DEMO_NOTE = 'FlowDesk demo product'
FADE = {'sage-table'}   # cut mid-row at the foot: it fades out rather than stopping on half a line


def _det(rel, key, alt, cls=''):
    """One detail image, light and dark, never shown wider than half its pixel width."""
    w, h = DETAILS[key][:2]
    img = '<img class="ig-det__img %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
    if key in FADE:
        cls += ' ig-det--fade'
    return ('<span class="ig-det %s" style="--nw:%d">%s%s</span>'
            % (cls.strip(), w, img % ('w2-shot--light', rel, DETAIL, key, _a(alt), w, h),
               img % ('w2-shot--dark', rel, DETAIL, key + '-dark', '', w, h)))


def _demo_link(label='Open FlowDesk in the live demo'):
    return ('<a class="ig-link ig-demo" href="%s" target="_blank" rel="noopener">%s</a>'
            % (_a(demo.url('customer-support')), _e(label)))


def _pair(rel, s, a, b, knot, cap, cls=''):
    """Two screens that answer each other: card a, a thread with its knot, card b offset below it.
    a, b = (detail key, where it is in the app, alt)."""
    def card(x, side):
        key, where, alt = x
        return ('<div class="ig-pair__card ig-pair__card--%s"><p class="ig-pair__where">%s</p>%s</div>'
                % (side, _e(where), _det(rel, key, alt)))
    return ('<figure class="ig-pair %s"><div class="ig-pair__grid">%s<div class="ig-pair__thread"><span class="ig-pair__knot">%s%s</span></div>%s'
            '<p class="ig-cap ig-pair__cap">%s %s</p></div></figure>'
            % (cls.strip(), card(a, 'a'), s('link'), _e(knot), card(b, 'b'), _e(cap), _demo_link()))


def _loupe(rel, key, full_alt, det_alt, label, cap, cls='', fw=66, dw=40):
    """The whole window with one region lit, and that region at native size laid over its corner."""
    w, h, screen, (x, y, rw, rh) = DETAILS[key]
    full = ('<img class="ig-loupe__img %s" src="%s%s%s.webp" alt="%s" width="2880" height="1800" loading="lazy" decoding="async">')
    return ('<figure class="ig-loupe %s"><div class="ig-loupe__stage" style="--x:%.2f%%;--y:%.2f%%;--w:%.2f%%;--h:%.2f%%;--fw:%d%%;--dw:%d%%">'
            '<div class="ig-loupe__full">%s%s<span class="ig-loupe__lit" aria-hidden="true"></span>'
            '<span class="ig-loupe__reach" aria-hidden="true"></span></div>'
            '<div class="ig-loupe__det"><p class="ig-pair__where">%s</p>%s</div></div>'
            '<figcaption class="ig-cap">%s %s</figcaption></figure>'
            % (cls.strip(), x, y, rw, rh, fw, dw, full % ('w2-shot--light', rel, APP, screen, _a(full_alt)),
               full % ('w2-shot--dark', rel, APP, screen + '-dark', ''), _e(label), _det(rel, key, det_alt), _e(cap), _demo_link()))


# ---- product-integrity: the same product model, the link being shown lit -------------------------------------------
def _model(lede):
    """The six things the lede says Shorter Loop keeps in one product model, as a loop on a 600 by 240 grid: evidence,
    claims and decisions above; roadmap bets, delivery work and outcomes below. Each of the six links below is an edge
    (5: new evidence back to the decisions, 6: outcomes back to the claims); the one being shown is lit."""
    names = [('ev', 'Evidence', 90, 62), ('cl', 'Claims', 300, 62), ('de', 'Decisions', 510, 62),
             ('be', 'Roadmap bets', 510, 206), ('wo', 'Delivery work', 300, 206), ('ou', 'Outcomes', 90, 206)]
    low = lede.lower()
    if not all(n.lower() in low for _k, n, _x, _y in names):
        return ''
    edges = [(1, 'M139 62H258', (198, 62)), (2, 'M342 62H460', (401, 62)), (3, 'M510 84V184', (510, 134)),
             (4, 'M446 206H362', (404, 206)), (5, 'M90 44C120 -4 480 -4 510 44', (300, 9)),
             (0, 'M238 206H142', None), (6, 'M118 188L272 84', (195, 136))]
    lit = {1: 'ev cl', 2: 'cl de', 3: 'de be', 4: 'be wo', 5: 'ev cl de', 6: 'wo ou cl'}
    paths = ''.join('<path class="ig-model__e ig-model__e--%d" d="%s" marker-end="url(#ig-model-arr)"/>' % (k, d) for k, d, _m in edges)
    nums = ''.join('<span class="ig-model__n ig-model__n--%d" style="--x:%.2f%%;--y:%.2f%%">%d</span>' % (k, m[0] / 6, m[1] / 2.4, k)
                   for k, _d, m in edges if m)
    nodes = ''.join('<span class="ig-model__node" data-on="%s" style="--x:%.2f%%;--y:%.2f%%">%s</span>'
                    % (' '.join(str(k) for k, v in lit.items() if key in v.split()), x / 6, y / 2.4, _e(n))
                    for key, n, x, y in names)
    return ('<figure class="ig-model" aria-hidden="true"><p class="ig-model__title">The same product model</p>'
            '<div class="ig-model__map"><svg viewBox="0 0 600 240" aria-hidden="true"><defs>'
            '<marker id="ig-model-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
            '<path class="ig-model__head" d="M0 0L10 5L0 10z"/></marker>'
            '<marker id="ig-model-arr-on" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
            '<path class="ig-model__head ig-model__head--on" d="M0 0L10 5L0 10z"/></marker></defs>'
            '%s</svg>%s%s</div></figure>' % (paths, nodes, nums))


# ---- product-integrity ---------------------------------------------------------------------------------------
def _pi(main_el, page, rel, s):
    secs = _secs(main_el)
    (hero, trail, means, senses, tools, hasint, follow, stages, handoff, symptoms, notdemand, insl, principles,
     purpose, test) = secs[:15]
    close = secs[-1]
    H = []

    # ---- hero: the words, and the relay of five handoffs whose thread breaks ----
    h1 = _t(hero.find(tag='h1'))
    lede = [_ih(p) for p in hero.find(cls='page-hero__lead').find_all(tag='p')]
    ctas = hero.find(cls='page-hero__ctas')
    t_h2 = _t(trail.find(tag='h2'))
    t_lede = _t(trail.find(cls='lead'))
    steps = []
    for a in trail.find_all(cls='lb-card-trail__step'):
        k = _t(a.find(cls='lb-card-trail__kicker'))
        k = re.sub(r'^\d+\s*', '', k)
        lost = 'Link lost' in k
        steps.append((k.replace('Link lost', '').strip(), lost, _t(a.find(tag='h3'))))
    t_end = _t(trail.find(cls='rt-subhead'))
    ic_for = {'Research': 'search', 'Roadmap': 'git-branch', 'Engineering': 'layers', 'Delivery': 'zap',
              'Reporting': 'activity'}
    relay = ''.join(
        '<li class="ig-relay__stop%s" style="--i:%d"><span class="ig-relay__node" aria-hidden="true">%s</span>'
        '<div class="ig-relay__words"><p class="ig-relay__name">%s%s</p><p class="ig-relay__what">%s</p></div></li>'
        % (' ig-relay__stop--lost' if lost else '', i, s(ic_for.get(k, 'link')), _e(k),
           ' <span class="ig-pill ig-pill--danger">Link lost</span>' if lost else '', _e(w))
        for i, (k, lost, w) in enumerate(steps))
    H.append(
        '<section class="ig-hero" aria-labelledby="ig-title"><div class="ig-wrap ig-hero__grid">'
        '<div class="ig-hero__text"><nav class="pg-crumb ig-crumb" aria-label="Breadcrumb"><a href="%sindex.html">Home</a>'
        '<span aria-hidden="true">/</span><span aria-current="page">Product integrity</span></nav>'
        '<h1 id="ig-title" class="ig-hero__title">%s</h1>%s%s</div>'
        '<div class="ig-hero__stage"><article class="ig-relay" aria-labelledby="ig-relay-h">'
        '<h2 id="ig-relay-h" class="ig-relay__title">%s</h2><p class="ig-relay__lede">%s</p>'
        '<ol class="ig-relay__stops">%s</ol><p class="ig-relay__end">%s%s</p></article>'
        '<p class="ig-replay-row"><button type="button" class="ig-replay" data-w2-replay="ig-relay">%sPlay it again</button></p>'
        '</div></div></section>'
        % (rel, _e(h1), ''.join('<p class="ig-hero__lede">%s</p>' % p for p in lede), _ctas(ctas),
           _e(t_h2), _e(t_lede), relay, s('link'), _e(t_end), s('rotate-ccw')))

    # ---- what it means: the statement, the five questions as a ladder, the callout as a side note ----
    m_h2 = _t(means.find(tag='h2'))
    m_st = _t(means.find(cls='pg-statement'))
    qs = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in means.find_all(cls='lb-list__item')]
    co = means.find(cls='lb-callout')
    ladder = ''.join('<li class="ig-ladder__rung"><h3 class="ig-h3">%s</h3><p>%s</p></li>' % (_e(q), _e(d)) for q, d in qs)
    H.append(
        '<section class="ig-band" aria-labelledby="ig-means"><div class="ig-wrap ig-split ig-split--means">'
        '<div><h2 id="ig-means" class="ig-h2">%s</h2><p class="ig-statement">%s</p>'
        '<aside class="ig-note" aria-label="Note"><p class="ig-note__title">%s%s</p><p>%s</p></aside></div>'
        '<ol class="ig-ladder" aria-label="The questions a decision with integrity can answer">%s</ol></div></section>'
        % (_e(m_h2), _e(m_st), s('info'), _e(_t(co.find(cls='lb-callout__title'))), _e(_t(co.find(cls='lb-callout__body'))), ladder))

    # ---- two senses: structural and intellectual, and where they overlap ----
    se_h2 = _t(senses.find(tag='h2'))
    se_lede = _t(senses.find(cls='lead'))
    cards = senses.find_all(cls='lb-card')
    without = [_t(p) for p in senses.find(cls='lb-richtext').find_all(tag='p')]

    def sense(c, name, note, cls):
        lis = ''.join('<li>%s</li>' % _e(_t(li)) for li in c.find_all(tag='li'))
        return ('<div class="ig-sense ig-sense--%s"><p class="ig-sense__name">%s</p><h3 class="ig-h3">%s</h3>'
                '<ul class="ig-ticks">%s</ul><p class="ig-sense__without">%s%s</p></div>'
                % (cls, name, _e(_t(c.find(tag='h3'))), lis, s('alert-triangle'), _e(note)))
    # the heading beside the venn of the two senses; the two senses as cards under both
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-senses"><div class="ig-wrap">'
        '<div class="ig-split ig-split--senses"><div class="ig-head"><h2 id="ig-senses" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>'
        '<figure class="ig-venn" aria-label="Structural and intellectual integrity overlap in product integrity">'
        '<span class="ig-venn__c ig-venn__c--a"><span>Structural integrity</span></span>'
        '<span class="ig-venn__c ig-venn__c--b"><span>Intellectual integrity</span></span>'
        '<span class="ig-venn__mid">%s</span></figure></div>'
        '<div class="ig-senses ig-senses--two">%s%s</div></div></section>'
        % (_e(se_h2), _e(se_lede), _e(without[2] if len(without) > 2 else ''),
           sense(cards[0], 'Structural integrity', without[0], 'a'), sense(cards[1], 'Intellectual integrity', without[1], 'b')))

    # ---- most tools manage an artifact: the translation ----
    to_h2 = _t(tools.find(tag='h2'))
    to_lede = [_t(p) for p in tools.find(cls='lead').find_all(tag='p')]
    head = tools.find(cls='cmp-row--head')
    hb, ha = _t(head.find(cls='cmp-cell--before')), _t(head.find(cls='cmp-cell--after'))
    rows = [(_t(g.find(cls='cmp-cell--before')), _t(g.find(cls='cmp-cell--after'))) for g in tools.find_all(cls='cmp-group')]
    trs = ''.join('<tr><td data-label="%s">%s</td><td class="ig-xl__arrow" aria-hidden="true">%s</td><th scope="row" data-label="%s">%s</th></tr>'
                  % (_a(hb), _e(b), s('arrow-right'), _a(ha), _e(a)) for b, a in rows)
    H.append(
        '<section class="ig-band" aria-labelledby="ig-tools"><div class="ig-wrap ig-split ig-split--tools">'
        '<div><h2 id="ig-tools" class="ig-h2">%s</h2>%s</div>'
        '<table class="ig-xl"><thead><tr><th scope="col">%s</th><td aria-hidden="true"></td><th scope="col">%s</th></tr></thead>'
        '<tbody>%s</tbody></table></div></section>'
        % (_e(to_h2), ''.join('<p class="ig-lede">%s</p>' % _e(p) for p in to_lede), _e(hb), _e(ha), trs))

    # ---- when a decision has integrity: three tests ----
    hi_h2 = _t(hasint.find(tag='h2'))
    hi_st = _t(hasint.find(cls='pg-statement'))
    tests = []
    for i, c in enumerate(hasint.find_all(cls='lb-card'), 1):
        body = c.find(cls='lb-card__body')
        p = body.find(tag='p')
        over = _t(body.find(cls='pg-overline'))
        items = [_t(li) for li in body.find_all(tag='li')]
        quoted = all(x.startswith('“') for x in items)
        lis = ''.join('<li%s>%s</li>' % (' class="ig-said"' if quoted else '', _e(x)) for x in items)
        tests.append('<li class="ig-test"><span class="ig-test__n" aria-hidden="true">%d</span><h3 class="ig-h3">%s</h3>'
                     '<p class="ig-test__p">%s</p><p class="ig-test__over">%s</p><ul class="%s">%s</ul></li>'
                     % (i, _e(_t(c.find(tag='h3'))), _e(_t(p)), _e(over), 'ig-saids' if quoted else 'ig-ticks', lis))
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-hasint"><div class="ig-wrap">'
        '<div class="ig-head"><h2 id="ig-hasint" class="ig-h2">%s</h2><p class="ig-statement">%s</p></div>'
        '<ol class="ig-tests">%s</ol></div></section>' % (_e(hi_h2), _e(hi_st), ''.join(tests)))

    # ---- follow one decision: two timelines, one thread holds and one frays ----
    f_h2 = _t(follow.find(tag='h2'))
    f_lede = _t(follow.find(cls='lead'))
    panels = follow.find_all(cls='lb-panel')

    def line(p, kind):
        title = _t(p.find(tag='h2'))
        out = []
        frayed = False
        for li in p.find_all(cls='lb-list__item'):
            lab = _t(li.find(cls='lb-list__text'))
            if lab == 'Handoff':
                frayed = True
            lab = 'Bet' if lab == 'BET' else lab
            out.append('<li class="ig-tl__row%s"><span class="ig-tl__lab">%s</span><p>%s</p></li>'
                       % (' is-frayed' if frayed and kind == 'stack' else '', _e(lab), _e(_t(li.find(cls='lb-list__desc')))))
        mark = s('link') if kind == 'kept' else s('alert-triangle')
        return ('<div class="ig-tl ig-tl--%s"><h3 class="ig-tl__title">%s%s</h3><ol class="ig-tl__rows">%s</ol></div>'
                % (kind, mark, _e(title), ''.join(out)))

    def thread(p, kind):
        """The same timeline at a glance: one stop per step on one line, the line fraying from the handoff on."""
        title = _t(p.find(tag='h2'))
        stops, frayed = [], False
        for li in p.find_all(cls='lb-list__item'):
            lab = _t(li.find(cls='lb-list__text'))
            if lab == 'Handoff':
                frayed = True
            lab = 'Bet' if lab == 'BET' else lab
            stops.append('<li class="ig-thread__stop%s"><span>%s</span></li>' % (' is-frayed' if frayed and kind == 'stack' else '', _e(lab)))
        mark = s('link') if kind == 'kept' else s('alert-triangle')
        return ('<div class="ig-thread ig-thread--%s"><p class="ig-thread__name">%s%s</p><ol class="ig-thread__stops" style="--n:%d">%s</ol></div>'
                % (kind, mark, _e(title), len(stops), ''.join(stops)))
    H.append(
        '<section class="ig-band" aria-labelledby="ig-follow"><div class="ig-wrap">'
        '<div class="ig-split ig-split--follow"><div class="ig-head"><h2 id="ig-follow" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>'
        '<figure class="ig-threads" aria-hidden="true">%s%s</figure></div>'
        '<div class="ig-tls">%s%s</div></div></section>'
        % (_e(f_h2), _e(f_lede), thread(panels[0], 'kept'), thread(panels[1], 'stack'), line(panels[0], 'kept'), line(panels[1], 'stack')))

    # ---- the same reasoning across five stages: one thread, five stops ----
    st_h2 = _t(stages.find(tag='h2'))
    st_lede = [_ih(p) for p in stages.find(cls='lead').find_all(tag='p')]
    cols = []
    for st in stages.find(cls='w2-states').find_all(lambda n: n.attrs.get('data-w2-state') is not None):
        act = st.find(cls='lb-tabs__tab--active')
        name = re.sub(r'^\d+', '', _t(act)).replace('WITH INTEGRITY', '').strip()
        pan = st.find(cls='lb-tabs__panel')
        lead = _t(pan.find(tag='p'))
        lis = ''.join('<li>%s</li>' % _e(_t(li)) for li in pan.find_all(tag='li'))
        cols.append('<li class="ig-stage"><span class="ig-stage__dot" aria-hidden="true"></span><h3 class="ig-h3">%s</h3>'
                    '<p class="ig-stage__lead">%s</p><ul class="ig-ticks ig-ticks--sm">%s</ul></li>' % (_e(name), _e(lead), lis))
    # the lede's own chain, drawn beside it: discovery to outcomes, and outcomes back into the claims and decisions
    lede_txt = re.sub(r'<[^>]+>', '', ' '.join(st_lede))
    cyc = [('Discovery', 'creates or changes claims', 'search'), ('Decisions', 'depend on those claims', 'scale'),
           ('Roadmap bets', 'encode the decisions', 'roadmap'), ('Delivery', 'tests the bet in the real world', 'zap'),
           ('Outcomes', 'change the claims and decisions that follow', 'activity')]
    cycle = ''
    if all(w.lower() in lede_txt.lower() for _n, w, _i in cyc):
        cycle = ('<figure class="ig-cycle" aria-hidden="true"><ol class="ig-cycle__rows">%s</ol></figure>'
                 % ''.join('<li class="ig-cycle__row"><span class="ig-cycle__node">%s</span><span class="ig-cycle__words">'
                           '<span class="ig-cycle__name">%s</span><span class="ig-cycle__what">%s</span></span></li>'
                           % (s(ic), _e(n), _e(w)) for n, w, ic in cyc))
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-stages"><div class="ig-wrap">'
        '<div class="ig-split ig-split--stages"><div class="ig-head"><h2 id="ig-stages" class="ig-h2">%s</h2>%s</div>%s</div>'
        '<ol class="ig-stages">%s</ol></div></section>'
        % (_e(st_h2), ''.join('<p class="ig-lede">%s</p>' % p for p in st_lede), cycle, ''.join(cols)))

    # ---- the seams: a ring of six stages with a seam at every handoff ----
    ho_h2 = _t(handoff.find(tag='h2'))
    ho_ps = [_t(p) for p in handoff.find(cls='lead').find_all(tag='p')]
    rungs = [(_t(r.find(cls='lb-loop__from')), _t(r.find(cls='lb-loop__to'))) for r in handoff.find_all(cls='lb-loop__rung')]
    names = [rungs[0][0]] + [b for _x, b in rungs]
    seam_head = _t(handoff.find(cls='lb-loop__heading'))
    seam_cap = _t(handoff.find(cls='lb-loop__caption'))
    H.append(
        '<section class="ig-band" aria-labelledby="ig-handoff"><div class="ig-wrap ig-split ig-split--seams">'
        '<div><h2 id="ig-handoff" class="ig-h2">%s</h2>%s<p class="ig-pull">%s</p></div>%s</div></section>'
        % (_e(ho_h2), ''.join('<p class="ig-body">%s</p>' % _e(p) for p in ho_ps), _e(seam_cap), _ring(names, seam_head)))

    # ---- symptoms: the accordion stays as written (faq.py draws it after render) ----
    sy_h2 = _t(symptoms.find(tag='h2'))
    sy_lede = _t(symptoms.find(cls='lead'))
    acc = symptoms.find(cls='lb-accordion')
    acc.remove()
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-symptoms"><div class="ig-wrap ig-split ig-split--sym">'
        '<div><h2 id="ig-symptoms" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div><div class="ig-acc" id="ig-acc-slot"></div>'
        '</div></section>' % (_e(sy_h2), _e(sy_lede)))

    # ---- not a demand for certainty: what it is not, what it is ----
    nd_h2 = _t(notdemand.find(tag='h2'))
    nd_lede = _t(notdemand.find(cls='lead'))
    lists = notdemand.find_all(cls='lb-list')
    nots = ''
    for li in lists[0].find_all(cls='lb-list__item'):
        d = li.find(cls='lb-list__desc')
        nots += '<li>%s<span>%s%s</span></li>' % (s('x'), _e(_t(li.find(cls='lb-list__text'))),
                                                   ('<span class="ig-nots__d">%s</span>' % _e(_t(d))) if d is not None else '')
    iss = ''.join('<li>%s<span>%s</span></li>' % (s('check'), _e(_t(li))) for li in lists[1].find_all(cls='lb-list__item'))
    H.append(
        '<section class="ig-band" aria-labelledby="ig-notdemand"><div class="ig-wrap ig-split ig-split--nd">'
        '<div><h2 id="ig-notdemand" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>'
        '<div class="ig-nd"><ul class="ig-nots">%s</ul><ul class="ig-iss">%s</ul></div></div></section>'
        % (_e(nd_h2), _e(nd_lede), nots, iss))

    # ---- in Shorter Loop: six links; each tab shows the two FlowDesk screens the link joins, or a screen and its detail ----
    in_h2 = _t(insl.find(tag='h2'))
    in_lede = _t(insl.find(cls='lead'))
    links = [(_t(tr.find_all(tag='td')[1]), _t(tr.find_all(tag='td')[2])) for tr in insl.find_all(tag='tr')]
    figs = [
        _pair(rel, s,
              ('ev-files', 'Evidence data', 'The Evidence data page in the FlowDesk demo product: uploaded research files such as '
               'flowdesk_01_prd.md, flowdesk_02_persona_doc.md and flowdesk_04_csat_research.md.'),
              ('sage-table', 'Sage', 'Sage in the FlowDesk demo product: a table of roadmap items, the assumption read into each, '
               'and what the evidence says. For one item the sources conflict on the baseline; for another the January 2025 CSAT '
               'study contradicts the claim.'),
              'Read by Sage', 'Left, research uploaded to the ' + DEMO_NOTE + '. Right, Sage sets each roadmap item\'s assumption '
              'beside what that evidence says, including where a study contradicts it.'),
        _loupe(rel, 'sage-suggest',
               'The Assumptions page in the ' + DEMO_NOTE + ': Sage\'s suggested assumptions, four count tiles and the table '
               'of assumptions with their evidence labels.',
               'Two of Sage\'s suggested assumptions, each with the item it was found in: an objective, "Reduce the time it '
               'takes an agent to resolve a ticket", and a solution, "Confidence scoring on every generated reply".',
               'Each claim names the decision it was found in',
               'The Assumptions page in the ' + DEMO_NOTE + '. Sage suggests the assumptions it finds in the roadmap, '
               'opportunities and personas; nothing is added until the team accepts one.', fw=60, dw=56),
        _loupe(rel, 'roadmap-lane',
               'The FlowDesk 2026 roadmap in the ' + DEMO_NOTE + ': Now, Next and Later columns, with the objectives '
               'Deflection quality and Agent throughput as lanes holding opportunities and epics.',
               'The Now column of the FlowDesk 2026 roadmap: EP-1 Retrieval-augmented deflection pipeline in the Deflection '
               'quality lane; OPP-3 Stop losing accounts over AI accuracy and EP-4 Collaborative ticket workspace in the Agent '
               'throughput lane.',
               'Each bet sits in the lane of the objective it serves',
               'The FlowDesk 2026 roadmap in the ' + DEMO_NOTE + ': Now is committed and in motion, Next is validated and '
               'queued, Later is directional.'),
        _pair(rel, s,
              ('version-head', 'A version', 'Version VER-203 in the FlowDesk demo product: Ticket complexity classifier + 0.82 '
               'confidence threshold, built for solution SOL-3, April 16 to June 4, 2026.'),
              ('version-scope', 'Its scope', 'The scope of the same version: one feature, FE-3 Category and complexity guardrails '
               'on auto-send.'),
              'In scope', 'A version in the ' + DEMO_NOTE + ' names the solution it was built for and the work in its scope.'),
        _pair(rel, s,
              ('assume-rows', 'Assumptions', 'Two assumptions on the FlowDesk Assumptions page: "We can raise the deflection rate '
               'from 28% to 45% while average CSAT stays at or above 4.2/5", labelled Evidence disagrees, and one labelled No '
               'evidence found.'),
              ('opp-board', 'Strategy board', 'The FlowDesk strategy board: OPP-1 Raise the deflection rate from 28 percent to 45 '
               'percent, and OPP-2 Hold customer satisfaction steady while deflection rises.'),
              'Used by', 'In the ' + DEMO_NOTE + ' the first assumption is labelled Evidence disagrees, and its Used by column '
              'names the bet that rests on it: Raise the deflection rate from 28 percent to 45 percent.'),
        _pair(rel, s,
              ('version-crit', 'Success criteria', 'The success criterion of version VER-203: average deflection rate reaches the '
               'H1 target of 35% and deflection accuracy reaches 88%.'),
              ('version-verdict', 'Activity', 'The activity of the same version: Verdict: Hypothesis inconclusive, then exposure '
               'changed from Not exposed to Partial, and assessment started.'),
              'Assessed', 'The same version in the ' + DEMO_NOTE + ': the criterion it set out to meet, and the verdict the team '
              'recorded against its hypothesis.', 'ig-pair--clear'),
    ]
    tabs = ''.join(
        '<button type="button" role="tab" id="ig-link-%d" aria-controls="ig-linkp-%d" aria-selected="%s" tabindex="%d" class="ig-links__tab">'
        '<span class="ig-links__n" aria-hidden="true">%d</span><span class="ig-links__name">%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(name)) for i, (name, _d) in enumerate(links, 1))
    pans = ''.join(
        '<div role="tabpanel" id="ig-linkp-%d" aria-labelledby="ig-link-%d" class="ig-links__panel"%s>'
        '<p class="ig-links__d">%s</p>%s</div>' % (i, i, '' if i == 1 else ' hidden', _e(d), fig)
        for i, ((_n, d), fig) in enumerate(zip(links, figs), 1))
    H.append(
        '<section class="ig-band ig-band--alt ig-insl" aria-labelledby="ig-insl"><div class="ig-wrap">'
        '<div class="ig-split ig-split--insl"><div class="ig-head"><h2 id="ig-insl" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>%s</div>'
        '<div class="ig-links" data-w2-tabs data-tab="1"><div class="ig-links__list" role="tablist" aria-label="Six links Shorter Loop keeps">%s</div>'
        '<div class="ig-links__stage">%s</div></div></div></section>' % (_e(in_h2), _e(in_lede), _model(in_lede), tabs, pans))

    # ---- principles beside Sage's answer: the whole window, and the part where the team accepts, rejects or edits ----
    pr = [_t(p) for p in principles.find(cls='lb-richtext').find_all(tag='p')]
    H.append(
        '<section class="ig-band" aria-label="How Shorter Loop keeps the reasoning"><div class="ig-wrap ig-split ig-split--pr">'
        '<ul class="ig-rules">%s</ul>%s</div></section>'
        % (''.join('<li>%s</li>' % _e(p) for p in pr),
           _loupe(rel, 'sage-actions',
                  'The end of a Sage answer in the ' + DEMO_NOTE + ': the conversation list and memory on the left, a numbered '
                  'test plan, supporting evidence and follow-up questions on the right.',
                  'The foot of the answer: Supporting evidence (43 items), three questions marked Not verified this time, and '
                  'Was this helpful? Accept, Reject, Edit, Save to product memory.',
                  'The team decides what Sage\'s answer is worth',
                  'A Sage answer in the ' + DEMO_NOTE + ' ends with the evidence behind it and the choice to accept, reject, '
                  'edit or save it to product memory.')))

    # ---- what it is for: the four surprises, then the point ----
    pu_h2 = _t(purpose.find(tag='h2'))
    pu_st = _t(purpose.find(cls='pg-statement'))
    rich = purpose.find_all(cls='lb-richtext')
    first = _t(rich[0].find(tag='p'))
    sents = re.findall(r'[^.]+\.', first)
    surprises, rest = [x.strip() for x in sents[:4]], ' '.join(x.strip() for x in sents[4:])
    after = [_ih(p) for p in rich[1].find_all(tag='p')]
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-purpose"><div class="ig-wrap">'
        '<div class="ig-head"><h2 id="ig-purpose" class="ig-h2">%s</h2><p class="ig-statement">%s</p></div>'
        '<div class="ig-split ig-split--purpose"><div><ul class="ig-surprises">%s</ul><p class="ig-body ig-body--ink">%s</p></div>'
        '<div>%s</div></div></div></section>'
        % (_e(pu_h2), _e(pu_st), ''.join('<li>%s</li>' % _e(x) for x in surprises), _e(rest),
           ''.join('<p class="ig-body">%s</p>' % p for p in after)))

    # ---- test one decision: tick the links you can reach ----
    te_h2 = _t(test.find(tag='h2'))
    te_lede = _t(test.find(cls='lead'))
    btns = test.find(cls='lb-buttons')
    items = [_t(li) for li in test.find_all(cls='lb-list__item')]
    checks = ''.join('<li class="ig-try__row"><input type="checkbox" id="ig-try-%d"><label for="ig-try-%d">%s</label></li>'
                     % (i, i, _e(x)) for i, x in enumerate(items[:-1], 1))
    H.append(
        '<section class="ig-band" aria-labelledby="ig-test"><div class="ig-wrap ig-split ig-split--test">'
        '<div><h2 id="ig-test" class="ig-h2">%s</h2><p class="ig-lede">%s</p>%s</div>'
        '<div class="ig-try"><p class="ig-try__title">Try it on one roadmap item. Tick each link you can reach.</p>'
        '<ol class="ig-try__rows">%s</ol><p class="ig-try__end">%s%s</p></div></div></section>'
        % (_e(te_h2), _e(te_lede), _ctas(btns), checks, s('alert-triangle'), _e(items[-1])))

    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    slot = main_el.find(lambda n: n.attrs.get('id') == 'ig-acc-slot')
    slot.attrs.pop('id', None)
    slot.append(acc)
    main_el.append(close)
    main_el.add_class('ig')
    main_el.add_class('ig--pi')


def _ring(names, center):
    """Six stages on a ring; each handoff between them is a seam (a gap in the thread)."""
    n = len(names)
    cx, cy, r = 200, 200, 150
    pts = [(cx + r * math.sin(2 * math.pi * k / n), cy - r * math.cos(2 * math.pi * k / n)) for k in range(n)]
    arcs = []

    def arc(t0, t1, k):
        x0, y0 = cx + r * math.sin(t0), cy - r * math.cos(t0)
        x1, y1 = cx + r * math.sin(t1), cy - r * math.cos(t1)
        return '<path class="ig-ring__arc" style="--k:%d" d="M%.1f %.1f A%d %d 0 0 1 %.1f %.1f"/>' % (k, x0, y0, r, r, x1, y1)
    for k in range(n):
        t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        mid = (t0 + t1) / 2
        arcs.append(arc(t0 + .24, mid - .09, k) + arc(mid + .09, t1 - .24, k))
    seams = ''.join('<circle class="ig-ring__seam" cx="%.1f" cy="%.1f" r="5"/>'
                    % (cx + r * math.sin(2 * math.pi * (k + .5) / n), cy - r * math.cos(2 * math.pi * (k + .5) / n)) for k in range(n))
    labels = ''.join('<li class="ig-ring__stop" style="--x:%.1f%%;--y:%.1f%%;--k:%d"><span>%s</span></li>'
                     % (x / 4, y / 4, k, _e(nm)) for k, (nm, (x, y)) in enumerate(zip(names, pts)))
    return ('<figure class="ig-ring" aria-label="%s: %s">'
            '<svg class="ig-ring__svg" viewBox="0 0 400 400" aria-hidden="true">%s%s</svg>'
            '<ol class="ig-ring__stops" aria-hidden="true">%s</ol><p class="ig-ring__mid" aria-hidden="true">%s</p></figure>'
            % (_a(center), _a(', '.join(names)), ''.join(arcs), seams, labels, _e(center)))


# ---- the failure catalog, shared by the two failure pages --------------------------------------------------------
def _catalog(main_el):
    """The modes and groups as the catalog tool has them: groups [(key, label)], modes [(num, name, key, id)]."""
    box = main_el.find(lambda n: n.attrs.get('data-w2-tool') == 'fo-modes')
    groups = [(h.attrs.get('data-group'), _t(h)) for h in box.find_all(cls='fo-cluster-hd')]
    modes = []
    for m in box.find_all(cls='fo-mode'):
        b = m.find(cls='fo-mode__btn')
        modes.append((_t(m.find(cls='fo-mode__num')), _t(m.find(cls='fo-mode__name')), m.attrs.get('data-group'),
                      b.attrs.get('aria-controls')))
    return box, groups, modes


def _index(sec):
    """The nine index cells: (label, name, description, count)."""
    return [(_t(c.find(cls='fo-cell__n')), _t(c.find(tag='h3')), _t(c.find(cls='fo-cell__desc')), _t(c.find(cls='fo-cell__count')))
            for c in sec.find_all(cls='fo-cell')]


def _tool_block(box):
    """The catalog with its own filters and count, moved as one piece (fo-modes.js reads them from the list's parent)."""
    par = box.parent
    showing = par.find(cls='fo-showing')
    filters = par.find(cls='fo-filters')
    wrap = dom.raw('<div class="ig-catalog"></div>')[0]
    for n in (showing, filters, box):
        if n is not None:
            n.remove()
            wrap.append(n)
    return wrap


def _crumb(rel):
    return ('<nav class="pg-crumb ig-crumb" aria-label="Breadcrumb"><a href="%sproduct-integrity/index.html">Product integrity</a>'
            '<span aria-hidden="true">/</span><span aria-current="page">Decision failure modes</span></nav>' % rel)


def _specimen(groups, modes, index):
    """52 cells, one per mode, in its group's column: the catalog drawn as a chart of itself."""
    cols = []
    names = dict(groups)
    for c, (key, label) in enumerate(groups):
        ms = [m for m in modes if m[2] == key]
        cross = c >= 6
        cells = ''.join(
            '<li style="--r:%d"><a class="ig-spec__cell" href="#%s" data-ig-mode="%s" data-ig-name="%s" aria-label="%s %s">%s</a></li>'
            % (r, mid, mid, _a(nm), _a(num), _a(nm), _e(num)) for r, (num, nm, _k, mid) in enumerate(ms))
        n = index[c][0] if c < len(index) else str(c + 1)
        cols.append('<div class="ig-spec__col%s" style="--c:%d"><ol class="ig-spec__cells" aria-label="%s: %d modes">%s</ol>'
                    '<p class="ig-spec__lab"><span class="ig-spec__num" aria-hidden="true">%s</span><span class="ig-spec__gname">%s</span>'
                    '<span class="ig-spec__count">%d</span></p></div>'
                    % (' ig-spec__col--cross' if cross else '', c, _a(names[key]), len(ms), cells, _e(n if n not in ('—', 'A', 'B') else str(c + 1)),
                       _e(label), len(ms)))
    return ('<figure class="ig-spec" aria-label="The %d failure modes by group; each opens in the catalog below">'
            '<p class="ig-spec__read" aria-live="polite"><span class="ig-spec__code" data-ig-read-code>%d</span>'
            '<span class="ig-spec__name" data-ig-read-name>failure modes. Point at one to read its name; select it to open it.</span></p>'
            '<div class="ig-spec__cols">%s<span class="ig-spec__split" aria-hidden="true">Across all six</span></div></figure>'
            % (len(modes), len(modes), ''.join(cols)))


# ---- product-decision-failure-modes ---------------------------------------------------------------------------------
def _pdfm(main_el, page, rel, s):
    secs = _secs(main_el)
    hero, stats, defn, levels, index_s, cat, spec, scan, careful, orgintro, structure, diag, close, faq = secs[:14]
    box, groups, modes = _catalog(main_el)
    index = _index(index_s)
    by_num = {m[0]: m[3] for m in modes}
    H = []

    # ---- hero: the words and the 52 as a specimen ----
    h1 = _t(hero.find(tag='h1'))
    lede = [_ih(p) for p in hero.find(cls='page-hero__lead').find_all(tag='p')]
    figs = [(_t(it.find(cls='stat-value')), _t(it.find(cls='stat-label'))) for it in stats.find_all(cls='stat-item')]
    H.append(
        '<section class="ig-hero ig-hero--spec" aria-labelledby="ig-title"><div class="ig-wrap ig-hero__grid">'
        '<div class="ig-hero__text">%s<h1 id="ig-title" class="ig-hero__title">%s</h1>%s'
        '<dl class="ig-figs">%s</dl><p class="ig-hero__go"><a class="ig-link" href="#ig-catalog-h">Open the catalog</a></p></div>'
        '<div class="ig-hero__stage ig-hero__stage--plain">%s</div></div></section>'
        % (_crumb(rel), _e(h1), ''.join('<p class="ig-hero__lede">%s</p>' % p for p in lede),
           ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(l), _e(v)) for v, l in figs), _specimen(groups, modes, index)))

    # ---- what a failure mode is: a decision and the seven things it can lose contact with ----
    d_h2 = _t(defn.find(tag='h2'))
    d_ps = [_t(p) for p in defn.find(cls='lead').find_all(tag='p')]
    d_lab = _t(defn.find(cls='lb-list__eyebrow'))
    d_items = [_t(li) for li in defn.find_all(cls='lb-list__item')]
    H.append(
        '<section class="ig-band" aria-labelledby="ig-defn"><div class="ig-wrap ig-split">'
        '<div><h2 id="ig-defn" class="ig-h2">%s</h2><p class="ig-statement">%s</p>%s</div>%s</div></section>'
        % (_e(d_h2), _e(d_ps[0]), ''.join('<p class="ig-body">%s</p>' % _e(p) for p in d_ps[1:]), _contact(d_lab, d_items)))

    # ---- two levels: the document, inside the room ----
    l_h2 = _t(levels.find(tag='h2'))
    l_head = levels.find(cls='section-header')
    l_lede = [_t(p) for p in l_head.find(cls='lead').find_all(tag='p')]
    pans = levels.find_all(cls='lb-panel')

    def lvl(p):
        return (_t(p.find(cls='eyebrow')), _t(p.find(tag='h2')), _t(p.find(cls='lead')),
                [_t(li) for li in p.find_all(cls='lb-list__item')])
    one, two = lvl(pans[0]), lvl(pans[1])
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-levels"><div class="ig-wrap ig-split ig-split--levels">'
        '<div><div class="ig-head"><h2 id="ig-levels" class="ig-h2">%s</h2><p class="ig-lede">%s</p><p class="ig-statement">%s</p></div>'
        '<div class="ig-room__walls ig-room__walls--out"><p class="ig-room__kicker">%s</p><h3 class="ig-h3">%s</h3><p class="ig-room__q">%s</p>'
        '<ul class="ig-ticks">%s</ul></div></div>'
        '<div class="ig-room ig-room--stage"><div class="ig-room__doc"><p class="ig-room__kicker">%s%s</p><h3 class="ig-h3">%s</h3><p class="ig-room__q">%s</p>'
        '<ul class="ig-doc-lines">%s</ul></div></div></div></section>'
        % (_e(l_h2), _e(l_lede[0]), _e(l_lede[1] if len(l_lede) > 1 else ''),
           _e(two[0]), _e(two[1]), _e(two[2]), ''.join('<li>%s</li>' % _e(x) for x in two[3]),
           s('file-text'), _e(one[0]), _e(one[1]), _e(one[2]), ''.join('<li>%s</li>' % _e(x) for x in one[3])))

    # ---- the nine questions: six decisions, three across them; each row filters the catalog ----
    i_h2 = _t(index_s.find(tag='h2'))
    i_lede = _t(index_s.find(cls='lead'))
    rows = []
    for c, ((key, _label), (n, name, desc, count)) in enumerate(zip(groups, index)):
        rows.append('<li><a class="ig-qrow" href="#ig-catalog-h" data-ig-filter="%s"><span class="ig-qrow__n">%d</span>'
                    '<span class="ig-qrow__name">%s</span><span class="ig-qrow__desc">%s</span><span class="ig-qrow__count">%s</span></a></li>'
                    % (_a(key), c + 1, _e(name), _e(desc), _e(count)))
    H.append(
        '<section class="ig-band" aria-labelledby="ig-index"><div class="ig-wrap ig-split ig-split--index">'
        '<div><h2 id="ig-index" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>'
        '<div><p class="ig-qgroup">Six decisions</p><ol class="ig-qrows">%s</ol>'
        '<p class="ig-qgroup">Across all six</p><ol class="ig-qrows" start="7">%s</ol></div></div></section>'
        % (_e(i_h2), _e(i_lede), ''.join(rows[:6]), ''.join(rows[6:])))

    # ---- the catalog, as the tool has it ----
    c_h2 = _t(cat.find(tag='h2'))
    c_lede = _t(cat.find(cls='lead'))
    block = _tool_block(box)
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-catalog-h"><div class="ig-wrap">'
        '<div class="ig-head ig-head--wide"><h2 id="ig-catalog-h" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>'
        '<div class="ig-slot" data-ig-slot="catalog"></div></div></section>' % (_e(c_h2), _e(c_lede)))

    # ---- the specimen brief ----
    sp_h2 = _t(spec.find(tag='h2'))
    sp_lede = _t(spec.find(cls='lead'))
    sheet = spec.find(cls='fo-sheet')
    sheet.remove()
    H.append(
        '<section class="ig-band" aria-labelledby="ig-spec-h"><div class="ig-wrap">'
        '<div class="ig-head ig-head--wide"><h2 id="ig-spec-h" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>'
        '<div class="ig-slot ig-slot--sheet" data-ig-slot="sheet"></div></div></section>' % (_e(sp_h2), _e(sp_lede)))

    # ---- the scanner, then what the document cannot answer ----
    sc_h2 = _t(scan.find(tag='h2'))
    sc_lede = _t(scan.find(cls='lead'))
    phase = scan.find(cls='fo-phase')
    phase.remove()
    table = scan.find(tag='table')
    heads = [_t(th) for th in table.find_all(tag='th')]
    def cell(k, td):
        tag = '<th scope="row" data-label="%s">%s</th>' if k == 0 else '<td data-label="%s">%s</td>'
        return tag % (_a(heads[k]), _e(_t(td)))
    trs = ''.join('<tr>%s</tr>' % ''.join(cell(k, td) for k, td in enumerate(tr.find_all(tag='td')))
                  for tr in table.find(tag='tbody').find_all(tag='tr'))
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-scan-h"><div class="ig-wrap">'
        '<div class="ig-head ig-head--wide"><h2 id="ig-scan-h" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>'
        '<div class="ig-slot" data-ig-slot="scan"></div>'
        '<table class="ig-ledger"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div></section>'
        % (_e(sc_h2), _e(sc_lede), ''.join('<th scope="col">%s</th>' % _e(h) for h in heads), trs))

    # ---- read findings carefully ----
    ca_h2 = _t(careful.find(tag='h2'))
    ca_ps = [_t(p) for p in careful.find(cls='lead').find_all(tag='p')]
    ca_lab = _t(careful.find(cls='lb-list__eyebrow'))
    ca_items = [_t(li) for li in careful.find_all(cls='lb-list__item')]
    H.append(
        '<section class="ig-band" aria-labelledby="ig-careful"><div class="ig-wrap ig-split">'
        '<div><h2 id="ig-careful" class="ig-h2">%s</h2>%s</div>'
        '<div class="ig-cannot"><p class="ig-cannot__title">%s%s</p><ul>%s</ul></div></div></section>'
        % (_e(ca_h2), ''.join('<p class="ig-body">%s</p>' % _e(p) for p in ca_ps), s('file-text'), _e(ca_lab),
           ''.join('<li>%s%s</li>' % (s('help-circle'), _e(x)) for x in ca_items)))

    # ---- structure: the intro as reading, then the six arrangements (kept), mode chips open the catalog ----
    o_h2 = _t(orgintro.find(tag='h2'))
    o_ps = [_ih(p) for p in orgintro.find(cls='lead').find_all(tag='p')]
    st_h2 = _t(structure.find(tag='h2'))
    st_ps = [_t(p) for p in structure.find(cls='lead').find_all(tag='p')]
    arr = structure.find(cls='lb-org-arrangements')
    arr.remove()
    for li in arr.find_all(cls='lb-org-arrangements__mode'):
        sp = [c for c in li.children if not c.is_text]
        num = _t(sp[0]) if sp else ''
        if num in by_num:
            for c in list(li.children):
                c.remove()
            for n in dom.raw('<a class="ig-chip" href="#%s" data-ig-mode="%s"><span>%s</span><span>%s</span></a>'
                             % (by_num[num], by_num[num], _e(num), _e(_t(sp[1]) if len(sp) > 1 else ''))):
                li.append(n)
    for lab in arr.find_all(cls='lb-org-arrangements__label'):
        txt = _t(lab).replace('Diagnostic - run this week', 'Diagnostic: run this week')
        for c in list(lab.children):
            c.remove()
        lab.append(dom.text(_e(txt)))
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-org"><div class="ig-wrap ig-split ig-split--org">'
        '<div class="ig-sticky"><h2 id="ig-org" class="ig-h2">%s</h2>%s</div>'
        '<div><h3 class="ig-h3 ig-arr-title">%s</h3>%s<div class="ig-slot" data-ig-slot="arr"></div></div></div></section>'
        % (_e(o_h2), ''.join('<p class="ig-body">%s</p>' % p for p in o_ps), _e(st_h2),
           ''.join('<p class="ig-body">%s</p>' % _e(p) for p in st_ps)))

    # ---- the diagnostic, as the tool has it ----
    dg_h2 = _t(diag.find(tag='h2'))
    dg_lede = _t(diag.find(cls='lead'))
    od = diag.find(cls='org-diag')
    od.remove()
    _diag_side(od, rel, s)
    quiz = od.find(cls='org-quiz')
    if quiz is not None:
        col = dom.raw('<div class="ig-diag-main"><div class="ig-head"><h2 id="ig-diag" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div></div>'
                      % (_e(dg_h2), _e(dg_lede)))[0]
        at = od.children.index(quiz)
        quiz.remove()
        col.append(quiz)
        od.insert(at, col)
        head = ''
    else:
        head = '<div class="ig-head ig-head--wide"><h2 id="ig-diag" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>' % (_e(dg_h2), _e(dg_lede))
    H.append(
        '<section class="ig-band" aria-labelledby="ig-diag"><div class="ig-wrap">%s'
        '<div class="ig-slot ig-slot--diag" data-ig-slot="diag"></div></div></section>' % head)

    close.remove()
    faq.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    _fill(main_el, {'catalog': block, 'sheet': sheet, 'scan': phase, 'arr': arr, 'diag': od})
    main_el.append(faq)
    main_el.append(close)
    main_el.add_class('ig')
    main_el.add_class('ig--fm')


def _diag_side(od, rel, s):
    """The diagnostic's readout beside the questions and, under both, two FlowDesk screens that answer each other: an
    assumption the evidence disagrees with, and the bet that uses it."""
    out = od.find(cls='org-readout')
    side = dom.raw('<div class="ig-diag-side"></div>')[0]
    if out is not None:
        out.remove()
        side.append(out)
    for n in dom.raw('<div class="ig-diag-shot"><p class="ig-diag-shot__cap">How to do this in Shorter Loop</p>%s</div>' % _pair(
            rel, s,
            ('assume-rows', 'Assumptions', 'Two assumptions on the FlowDesk Assumptions page: "We can raise the deflection rate '
             'from 28% to 45% while average CSAT stays at or above 4.2/5", labelled Evidence disagrees, and one labelled No '
             'evidence found.'),
            ('opp-board', 'Strategy board', 'The FlowDesk strategy board: OPP-1 Raise the deflection rate from 28 percent to 45 '
             'percent, and OPP-2 Hold customer satisfaction steady while deflection rises.'),
            'Used by', 'In the ' + DEMO_NOTE + ' an assumption carries its evidence label and names the bet that uses it.'
            )):
        shot = n
    od.append(side)
    od.append(shot)


def _fill(main_el, nodes):
    for k, n in nodes.items():
        slot = main_el.find(lambda x: x.attrs.get('data-ig-slot') == k)
        slot.attrs.pop('data-ig-slot', None)
        slot.append(n)


def _contact(label, items):
    """A decision in the middle, held by threads to the things it can lose contact with."""
    n = len(items)
    pts = [(50 + 40 * math.sin(2 * math.pi * k / n), 50 - 38 * math.cos(2 * math.pi * k / n)) for k in range(n)]
    lines = ''.join('<line x1="50" y1="50" x2="%.1f" y2="%.1f" style="--k:%d"/>' % (x, y, k) for k, (x, y) in enumerate(pts))
    pills = ''.join('<li style="--x:%.1f%%;--y:%.1f%%;--k:%d">%s</li>' % (x, y, k, _e(t)) for k, (t, (x, y)) in enumerate(zip(items, pts)))
    return ('<figure class="ig-contact"><figcaption class="ig-contact__title">%s</figcaption>'
            '<div class="ig-contact__map"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">%s</svg>'
            '<span class="ig-contact__core" aria-hidden="true">A decision</span><ul class="ig-contact__items">%s</ul></div></figure>'
            % (_e(label), lines, pills))


# ---- failure-ontology ----------------------------------------------------------------------------------------------
def _fo(main_el, page, rel, s):
    secs = _secs(main_el)
    mast, trace, system, cat, review, related, close = secs[:7]
    box, groups, modes = _catalog(main_el)
    index = _index(system)
    H = []

    # ---- hero: the words, then the map of the catalog: six decisions on one line, three layers under them ----
    h1 = _t(mast.find(tag='h1'))
    stand = _t(mast.find(cls='fo-standfirst'))
    figs = [(_t(it.find(cls='stat-value')), _t(it.find(cls='stat-label'))) for it in mast.find_all(cls='stat-item')]
    stops = []
    for c, ((key, _l), (n, name, desc, count)) in enumerate(zip(groups[:6], index[:6])):
        k = len([m for m in modes if m[2] == key])
        stops.append('<li class="ig-map__stop" style="--c:%d"><a class="ig-map__go" href="#ig-catalog-h" data-ig-filter="%s">'
                     '<span class="ig-map__node" aria-hidden="true">%d</span><span class="ig-map__name">%s</span>'
                     '<span class="ig-map__dots" aria-hidden="true">%s</span><span class="ig-map__count">%s</span></a>'
                     '<p class="ig-map__desc">%s</p></li>'
                     % (c, _a(key), c + 1, _e(name), '<i></i>' * k, _e(count), _e(desc)))
    layers = []
    for c, ((key, _l), (n, name, desc, count)) in enumerate(zip(groups[6:], index[6:])):
        k = len([m for m in modes if m[2] == key])
        layers.append('<li class="ig-map__layer ig-map__layer--%d"><a class="ig-map__go" href="#ig-catalog-h" data-ig-filter="%s">'
                      '<span class="ig-map__name">%s</span><span class="ig-map__dots" aria-hidden="true">%s</span>'
                      '<span class="ig-map__count">%s</span></a><p class="ig-map__desc">%s</p></li>'
                      % (c, _a(key), _e(name), '<i></i>' * k, _e(count), _e(desc)))
    # the 52 as dots, one group after another: the six decisions in brand, the three cross-cutting groups in teal
    grp = ['<span class="ig-figs__grp%s">%s</span>' % (' ig-figs__grp--x' if c >= 6 else '', '<i></i>' * len([m for m in modes if m[2] == key]))
           for c, (key, _l) in enumerate(groups)]
    dots = '<span class="ig-figs__row">%s</span><span class="ig-figs__row">%s</span>' % (''.join(grp[:6]), ''.join(grp[6:]))
    tiles = []
    for k, (v, l) in enumerate(figs):
        if k == 0 and v == str(len(modes)):
            tiles.append('<div class="ig-figs__tile ig-figs__tile--lead"><dt>%s</dt><dd><span class="ig-figs__v">%s</span>'
                         '<span class="ig-figs__dots" aria-hidden="true">%s</span></dd></div>' % (_e(l), _e(v), dots))
        else:
            tiles.append('<div class="ig-figs__tile"><dt>%s</dt><dd>%s</dd></div>' % (_e(l), _e(v)))
    H.append(
        '<section class="ig-hero ig-hero--map" aria-labelledby="ig-title"><div class="ig-wrap">'
        '<div class="ig-mast ig-mast--split"><div class="ig-mast__text">%s<h1 id="ig-title" class="ig-hero__title ig-hero__title--wide">%s</h1>'
        '<p class="ig-hero__lede">%s</p></div><dl class="ig-figs ig-figs--panel">%s</dl></div>'
        '<figure class="ig-map" aria-label="The catalog as a map: six product decisions in order, and three groups that run across all six. '
        'Select one to show its modes in the catalog.">'
        '<ol class="ig-map__line">%s</ol><ul class="ig-map__layers">%s</ul></figure></div></section>'
        % (_crumb(rel).replace('Decision failure modes', 'Failure ontology'), _e(h1), _e(stand),
           ''.join(tiles), ''.join(stops), ''.join(layers)))

    # ---- the system around the decision: reading beside the chain from condition to consequence ----
    sy_h2 = _t(system.find(tag='h2'))
    sy_ps = [_ih(p) for p in system.find_all(cls='lead')]
    chain_p = next((p for p in sy_ps if '→' in p), '')
    m = re.search(r':\s*(.+?)\.?$', re.sub(r'<[^>]+>', '', chain_p))
    links = [x.strip() for x in m.group(1).split('→')] if m else []
    chain = ''.join('<li class="ig-chain__stop%s"><span class="ig-chain__dot" aria-hidden="true"></span><span>%s</span></li>'
                    % (' ig-chain__stop--mode' if x == 'failure mode' else '', _e(x[:1].upper() + x[1:])) for x in links)
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-system"><div class="ig-wrap ig-split ig-split--read">'
        '<div class="ig-sticky"><h2 id="ig-system" class="ig-h2">%s</h2>'
        '<figure class="ig-chain" aria-label="The chain a recurring product problem often follows"><ol>%s</ol>'
        '<p class="ig-chain__dir"><span>%sLook backward for the conditions</span><span>Look forward at what happened%s</span></p></figure></div>'
        '<div class="ig-prose">%s</div></div></section>'
        % (_e(sy_h2), chain, s('rotate-ccw'), s('arrow-right'), ''.join('<p>%s</p>' % p for p in sy_ps)))

    # ---- the brief: a failure leaves a trace in writing ----
    tr_h2 = _t(trace.find(tag='h2'))
    tr_lede_n = trace.find(cls='lead')
    tr_lede = _ih(tr_lede_n)
    tr_txt = _t(tr_lede_n)
    sheet = trace.find(cls='fo-sheet')
    sheet.remove()
    out = sheet.find(cls='fo-readout')
    if out is not None:            # the readout under the brief, where the brief's column had room to spare
        out.remove()
        sheet.append(out)

    def items(pat):
        m = re.search(pat, tr_txt)
        if not m:
            return []
        xs = [x.strip() for x in re.split(r',\s*(?:and |or )?|\s+and\s+', m.group(1)) if x.strip()]
        return [x[:1].upper() + x[1:] for x in xs]
    seen = items(r'The (CRO.+?) appear in the document')
    cause = items(r'The cause could involve (.+?)\.')
    side = ''
    if seen and cause:
        side = ('<figure class="ig-tc" aria-label="What the brief shows, and what it cannot"><div class="ig-tc__col ig-tc__col--seen">'
                '<p class="ig-tc__h">%sAppear in the document</p><ul>%s</ul></div>'
                '<div class="ig-tc__col ig-tc__col--cause"><p class="ig-tc__h">%sThe cause could involve</p><ul>%s</ul></div></figure>'
                % (s('file-text'), ''.join('<li>%s<span>%s</span></li>' % (s('check'), _e(x)) for x in seen),
                   s('help-circle'), ''.join('<li><span>%s</span></li>' % _e(x) for x in cause)))
    H.append(
        '<section class="ig-band" aria-labelledby="ig-trace"><div class="ig-wrap">'
        '<div class="ig-split ig-split--trace"><div class="ig-head"><h2 id="ig-trace" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>%s</div>'
        '<div class="ig-slot ig-slot--sheet ig-slot--brief" data-ig-slot="sheet"></div></div></section>' % (_e(tr_h2), tr_lede, side))

    # ---- the catalog ----
    c_h2 = _t(cat.find(tag='h2'))
    block = _tool_block(box)
    H.append(
        '<section class="ig-band ig-band--alt" aria-labelledby="ig-catalog-h"><div class="ig-wrap">'
        '<div class="ig-head ig-head--wide"><h2 id="ig-catalog-h" class="ig-h2">%s</h2></div>'
        '<div class="ig-slot" data-ig-slot="catalog"></div></div></section>' % _e(c_h2))

    # ---- document review ----
    rv_h2 = _t(review.find(tag='h2'))
    rv_ps = [_t(p) for p in review.find_all(cls='lead')]
    phase = review.find(cls='fo-phase')
    phase.remove()
    H.append(
        '<section class="ig-band" aria-labelledby="ig-review"><div class="ig-wrap">'
        '<div class="ig-split ig-split--review"><div><h2 id="ig-review" class="ig-h2">%s</h2><p class="ig-lede">%s</p></div>'
        '<div><p class="ig-body ig-body--first">%s</p><p class="ig-body">%s</p></div></div>'
        '<div class="ig-slot ig-slot--scan" data-ig-slot="scan"></div>'
        '<div class="ig-across"><h3 class="ig-h3 ig-across__h">Across documents, in the FlowDesk demo</h3>%s</div></div></section>'
        % (_e(rv_h2), _e(rv_ps[0]), _e(rv_ps[1] if len(rv_ps) > 1 else ''), _e(rv_ps[2] if len(rv_ps) > 2 else ''),
           _pair(rel, s,
                 ('sage-table', 'Sage, across the uploaded evidence', 'Sage in the FlowDesk demo product: a table of roadmap items, '
                  'the assumption read into each, and what the evidence says. For one item the sources conflict on the baseline; '
                  'for another the January 2025 CSAT study contradicts the claim.'),
                 ('assume-rows', 'Assumptions', 'Two assumptions on the FlowDesk Assumptions page: "We can raise the deflection rate '
                  'from 28% to 45% while average CSAT stays at or above 4.2/5", labelled Evidence disagrees, and one labelled No '
                  'evidence found.'),
                 'Checked against evidence',
                 'In the ' + DEMO_NOTE + ', Sage reads the roadmap against the uploaded documents it can retrieve and says where '
                 'sources conflict or a study contradicts a claim. On the Assumptions page each assumption carries its evidence '
                 'label, such as Evidence disagrees.')))

    # ---- related reading ----
    rl = ''.join('<li><a class="ig-next" href="%s">%s</a></li>' % (_a(a.attrs.get('href', '')), _e(_t(a)))
                 for a in related.find_all(tag='a'))
    H.append('<nav class="ig-band ig-band--tight" aria-labelledby="ig-related"><div class="ig-wrap">'
             '<h2 id="ig-related" class="ig-h3 ig-related__h">Related</h2><ul class="ig-nexts">%s</ul></div></nav>' % rl)

    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    _fill(main_el, {'catalog': block, 'sheet': sheet, 'scan': phase})
    main_el.append(close)
    main_el.add_class('ig')
    main_el.add_class('ig--fo')


# ---- reading pages: a contents rail beside a 68ch column ----------------------------------------------------------
def _rail(items, label='On this page'):
    return ('<nav class="ig-rail" aria-label="%s"><p class="ig-rail__title">%s</p><ol>%s</ol></nav>'
            % (_a(label), _e(label), ''.join('<li><a href="#%s">%s</a></li>' % (i, _e(t)) for i, t in items)))


def _beads(names, threaded):
    """The habits as beads: apart, or on one thread."""
    beads = ''.join('<li style="--k:%d"><span class="ig-bead" aria-hidden="true"></span><span>%s</span></li>' % (k, _e(n))
                    for k, n in enumerate(names))
    return '<ol class="ig-beads%s">%s</ol>' % (' ig-beads--thread' if threaded else '', beads)


def _single(rel, key, where, alt, cap):
    """One FlowDesk detail on its own, with where it lives in the app. A tall one is held to a smaller width."""
    w, h = DETAILS[key][:2]
    return ('<figure class="ig-one"><div class="ig-one__card"><p class="ig-pair__where">%s</p>%s</div>'
            '<figcaption class="ig-cap">%s %s</figcaption></figure>'
            % (_e(where), _det(rel, key, alt, 'ig-det--tall' if h > w * .6 else ''), _e(cap), _demo_link()))


def _idea_fig(rel, s, name):
    """Where each recurring idea can be seen in the FlowDesk demo product (only where the app honestly does it)."""
    n = name.lower()
    if 'real problem' in n:
        return _single(rel, 'opp-board', 'Strategy board', 'The FlowDesk strategy board: Opportunities are the customer problems '
                       'and needs worth solving; OPP-1 Raise the deflection rate from 28 percent to 45 percent, OPP-2 Hold customer '
                       'satisfaction steady while deflection rises.',
                       'In the ' + DEMO_NOTE + ', opportunities are kept as the customer problems and needs worth solving.')
    if 'reasoning visible' in n:
        return _pair(rel, s,
                     ('sage-table', 'Sage', 'Sage in the FlowDesk demo product: each roadmap item, the assumption read into it, and '
                      'what the evidence says.'),
                     ('sage-actions', 'The foot of the answer', 'The foot of the same answer: Supporting evidence (43 items), '
                      'questions marked Not verified this time, and Accept, Reject, Edit, Save to product memory.'),
                     'Open to challenge', 'In the ' + DEMO_NOTE + ', Sage writes down the assumption it read into each roadmap '
                     'item and the evidence behind it; the team can accept, reject or edit the answer.')
    if 'uncertainty' in n:
        return _single(rel, 'exp-gate', 'An experiment', 'Experiment EXP-215 in the FlowDesk demo product: Auto-send at a 0.88 '
                       'confidence threshold on five accounts, Planned, with the notice Before you can start this experiment: choose '
                       'at least one assumption to test; set at least one success target with a number.',
                       'In the ' + DEMO_NOTE + ', a small test of auto-send on five accounts cannot start until it names the '
                       'assumption it tests and a success target with a number.')
    if 'strategy connected' in n:
        return _single(rel, 'roadmap-lane', 'Roadmap', 'The Now column of the FlowDesk 2026 roadmap, with the objectives Deflection '
                       'quality and Agent throughput as lanes: EP-1 Retrieval-augmented deflection pipeline; OPP-3 Stop losing '
                       'accounts over AI accuracy; EP-4 Collaborative ticket workspace.',
                       'In the ' + DEMO_NOTE + ', the roadmap is laid out by objective, so each piece of work sits in the lane of '
                       'the objective it serves.')
    if 'shipping' in n:
        return _pair(rel, s,
                     ('version-crit', 'Success criteria', 'The success criterion of a FlowDesk version: average deflection rate '
                      'reaches the H1 target of 35% and deflection accuracy reaches 88%.'),
                     ('version-verdict', 'Activity', 'The activity of the same version: Verdict: Hypothesis inconclusive, then '
                      'exposure changed from Not exposed to Partial.'),
                     'Assessed', 'In the ' + DEMO_NOTE + ', a version states what it should achieve, and the team records a '
                     'verdict on its hypothesis.', 'ig-pair--clear')
    if 'evidence changes' in n:
        return _single(rel, 'assume-rows', 'Assumptions', 'Two assumptions on the FlowDesk Assumptions page: "We can raise the '
                       'deflection rate from 28% to 45% while average CSAT stays at or above 4.2/5", labelled Evidence disagrees, '
                       'and one labelled No evidence found.',
                       'In the ' + DEMO_NOTE + ', each assumption shows what the evidence says about it now; the label changes '
                       'when new evidence comes in.')
    return ''


def _hpo(main_el, page, rel, s):
    secs = _secs(main_el)
    hero, isnot, companies, ideas, chain, close = secs[:6]
    H = []
    h1 = _t(hero.find(tag='h1'))
    lede = [_ih(p) for p in hero.find(cls='page-hero__lead').find_all(tag='p')]

    n_h2 = _t(isnot.find(tag='h2'))
    n_st = _t(isnot.find(cls='pg-statement'))
    n_lede = _t(isnot.find(cls='lead'))
    n_note = _t(isnot.find(cls='lb-callout'))
    c_h2 = _t(companies.find(tag='h2'))
    c_lede = _t(companies.find(cls='lead'))
    i_h2 = _t(ideas.find(tag='h2'))
    i_lede = _t(ideas.find(cls='lead'))
    heads = chain.find_all(cls='lb-header')
    ch = [(_t(h.find(tag='h2')), _t(h.find(cls='lead'))) for h in heads]
    rail = _rail([('ig-not', n_h2), ('ig-cos', c_h2), ('ig-ideas', i_h2), ('ig-chain-h', ch[0][0])])

    # ---- hero: the claim, set as an essay opens ----
    H.append('<section class="ig-hero ig-hero--read" aria-labelledby="ig-title"><div class="ig-wrap ig-read-hero">'
             '<nav class="pg-crumb ig-crumb" aria-label="Breadcrumb"><a href="%sproduct-integrity/index.html">Product integrity</a>'
             '<span aria-hidden="true">/</span><span aria-current="page">In strong product organizations</span></nav>'
             '<h1 id="ig-title" class="ig-hero__title ig-hero__title--read">%s</h1>%s</div></section>'
             % (rel, _e(h1), ''.join('<p class="ig-hero__lede">%s</p>' % p for p in lede)))

    # ---- the essay ----
    body = []
    body.append('<section class="ig-chapter" aria-labelledby="ig-not"><h2 id="ig-not" class="ig-h2">%s</h2>'
                '<p class="ig-statement">%s</p><p class="ig-body">%s</p>'
                '<aside class="ig-note ig-note--margin" aria-label="Note"><p class="ig-note__title">%s%s</p></aside></section>'
                % (_e(n_h2), _e(n_st), _e(n_lede), s('scale'), _e(n_note)))
    cos = []
    for card in companies.find_all(cls='lb-card'):
        name = _t(card.find(tag='h3'))
        sub = _t(card.find(cls='lb-card__subtitle'))
        ps = card.find(cls='lb-card__body').find_all(tag='p')
        text = [p for p in ps if not _t(p).startswith(('Source', 'and '))]
        src = [p for p in ps if _t(p).startswith(('Source', 'and '))]
        maps = text[1:] if len(text) > 1 else []
        cos.append('<article class="ig-co"><h3 class="ig-co__name">%s</h3><p class="ig-co__quote">%s</p>%s%s<p class="ig-co__src">%s%s</p></article>'
                   % (_e(name), _e(sub), '<p class="ig-body">%s</p>' % _ih(text[0]) if text else '',
                      ''.join('<p class="ig-co__maps">%s<span>%s</span></p>' % (s('link'), _ih(p)) for p in maps),
                      s('file-text'), ' '.join(_ih(p) for p in src)))
    body.append('<section class="ig-chapter" aria-labelledby="ig-cos"><h2 id="ig-cos" class="ig-h2">%s</h2><p class="ig-body">%s</p>%s</section>'
                % (_e(c_h2), _e(c_lede), ''.join(cos)))
    idea_list = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in ideas.find_all(cls='lb-list__item')]
    tabs, pans = [], []
    for k, (name, desc) in enumerate(idea_list, 1):
        tabs.append('<button type="button" role="tab" id="ig-idea-%d" aria-controls="ig-ideap-%d" aria-selected="%s" tabindex="%d" '
                    'class="ig-ideas__tab"><span class="ig-ideas__dot" aria-hidden="true"></span><span>%s</span></button>'
                    % (k, k, 'true' if k == 1 else 'false', 0 if k == 1 else -1, _e(name)))
        pans.append('<div role="tabpanel" id="ig-ideap-%d" aria-labelledby="ig-idea-%d" class="ig-ideas__panel"%s>'
                    '<p class="ig-ideas__d">%s</p>%s</div>' % (k, k, '' if k == 1 else ' hidden', _e(desc), _idea_fig(rel, s, name)))
    body.append('<section class="ig-chapter" aria-labelledby="ig-ideas"><h2 id="ig-ideas" class="ig-h2">%s</h2><p class="ig-body">%s</p>'
                '<div class="ig-ideas" data-w2-tabs><div class="ig-ideas__list" role="tablist" aria-label="Ideas that keep recurring">%s</div>'
                '<div class="ig-ideas__stage">%s</div></div></section>' % (_e(i_h2), _e(i_lede), ''.join(tabs), ''.join(pans)))
    habits = ['Problem framing', 'Decision records', 'Small releases', 'Experimentation', 'Roadmaps', 'Outcome reviews']
    body.append('<section class="ig-chapter" aria-labelledby="ig-chain-h"><h2 id="ig-chain-h" class="ig-h2">%s</h2><p class="ig-body">%s</p>'
                '<figure class="ig-beadfig" aria-label="Six habits taught apart, then the same six on one thread">%s%s</figure>'
                '<h2 class="ig-h2 ig-h2--follow">%s</h2><p class="ig-body">%s</p></section>'
                % (_e(ch[0][0]), _e(ch[0][1]), _beads(habits, False), _beads(habits, True), _e(ch[1][0]), _e(ch[1][1])))
    H.append('<div class="ig-band ig-band--read"><div class="ig-wrap ig-read">%s<div class="ig-read__col">%s</div></div></div>'
             % (rail, ''.join(body)))

    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    main_el.append(close)
    main_el.add_class('ig')
    main_el.add_class('ig--read')


def _orgchart(areas):
    """An illustrative org chart (the functions the page's own example names), drawn on a 600 by 380 grid, with the six
    areas to review pinned where each one sits. A pin or a key opens that area in the accordion below."""
    W, Hh = 600.0, 380.0
    boxes = [('Leadership', 300, 40, 140), ('Sales', 80, 150, 100), ('Product', 230, 150, 100), ('Engineering', 380, 150, 110),
             ('Support', 530, 150, 100), ('Design', 250, 262, 90), ('Research', 370, 262, 90)]
    lines = ('<path class="ig-oc__rep" d="M300 60V105M80 105H530M80 105V130M230 105V130M380 105V130M530 105V130"/>'
             '<path class="ig-oc__dot" d="M246 244L234 171M374 244L380 171M296 262H324"/>'
             '<path class="ig-oc__ask" d="M131 150H175" marker-end="url(#ig-oc-arr)"/>'
             '<path class="ig-oc__sig" d="M530 171C530 360 150 360 196 174" marker-end="url(#ig-oc-arr2)"/>')
    defs = ('<defs><marker id="ig-oc-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
            '<path d="M0 0L10 5L0 10z" class="ig-oc__head"/></marker>'
            '<marker id="ig-oc-arr2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
            '<path d="M0 0L10 5L0 10z" class="ig-oc__head2"/></marker></defs>')
    box_html = ''.join('<span class="ig-oc__box%s" style="--x:%.2f%%;--y:%.2f%%;--w:%.2f%%">%s</span>'
                       % (' ig-oc__box--craft' if n in ('Design', 'Research') else '', x / W * 100, y / Hh * 100, w / W * 100, n)
                       for n, x, y, w in boxes)
    spots = [(300, 84), (388, 40), (230, 117), (310, 262), (346, 313), (153, 132)]
    pins = ''.join('<button type="button" class="ig-oc__pin" data-ig-org="%d" style="--x:%.2f%%;--y:%.2f%%" aria-label="%d. %s">%d</button>'
                   % (k, x / W * 100, y / Hh * 100, k, _a(areas[k - 1]), k) for k, (x, y) in enumerate(spots, 1) if k <= len(areas))
    keys = ''.join('<li><button type="button" class="ig-oc__key" data-ig-org="%d"><span class="ig-oc__n" aria-hidden="true">%d</span>'
                   '<span>%s</span></button></li>' % (k, k, _e(a)) for k, a in enumerate(areas, 1))
    return ('<figure class="ig-oc" aria-label="An illustrative org chart: leadership above sales, product, engineering and support, '
            'with design and research working with product and engineering, a request from sales to product and a route from '
            'support back to product. The six areas to review are pinned where they sit; each opens below.">'
            '<div class="ig-oc__chart"><svg class="ig-oc__svg" viewBox="0 0 600 380" aria-hidden="true">%s%s</svg>%s%s</div>'
            '<ol class="ig-oc__keys">%s</ol></figure>' % (defs, lines, box_html, pins, keys))


# ---- org-chart ------------------------------------------------------------------------------------------------------
def _org(main_el, page, rel, s):
    hero = main_el.find(cls='wpp-hero')
    layout = main_el.find(cls='wpp-main-layout')
    close = [c for c in main_el.children if not c.is_text and c.has_class('pg-close')][0]
    label = _t(hero.find(cls='wpp-hero-label'))
    h1 = _t(hero.find(tag='h1'))
    intro = [_ih(p) for p in hero.find(cls='org-hero__intro').find_all(tag='p')]
    article = layout.find(cls='wpp-article')
    secs = [x for x in article.children if not x.is_text and x.tag == 'section']
    further = article.find(cls='org-further')
    areas = []
    st = article.find(lambda n: n.attrs.get('data-w2-state') == '0')
    for h in st.find_all(cls='org-acc__head'):
        areas.append(_t(h.find(cls='org-acc__title')))
    items = []
    for x in secs:
        h2 = x.find(tag='h2')
        items.append((h2.attrs.get('id'), _t(h2)))
        x.attrs['class'] = 'ig-chapter'
        h2.attrs['class'] = 'ig-h2'
        for pr in x.find_all(cls='prose'):
            pr.add_class('ig-prose')
    for x in secs:
        if _t(x.find(tag='h2')).startswith('What software can support'):
            hon = x.find(cls='org-honest')
            par = hon.parent if hon is not None else None
            if par is not None:
                fig = dom.raw('<div class="ig-org-fig">%s</div>' % _pair(
                    rel, s,
                    ('ev-files', 'Evidence data', 'The Evidence data page in the FlowDesk demo product: uploaded research files such '
                     'as flowdesk_01_prd.md, flowdesk_02_persona_doc.md and flowdesk_04_csat_research.md.'),
                    ('sage-table', 'Sage', 'Sage in the FlowDesk demo product: each roadmap item, the assumption read into it, and '
                     'what the evidence says, including where a study contradicts the claim.'),
                    'Read by Sage', 'Shared records in the ' + DEMO_NOTE + ': research uploaded once, read against the roadmap '
                    'items it bears on.'))[0]
                par.insert(par.children.index(hon) + 1, fig)
    for od in article.find_all(cls='org-diag'):
        _diag_side(od, rel, s)
    if further is not None:
        further.remove()
    links = ''
    if further is not None:
        links = ''.join('<li><a class="ig-next" href="%s">%s</a></li>' % (_a(a.attrs.get('href', '')), _e(_t(a)))
                        for a in further.find_all(tag='a'))
    chart = _orgchart(areas)
    H = ['<section class="ig-hero ig-hero--org" aria-labelledby="ig-title"><div class="ig-wrap ig-hero__grid">'
         '<div class="ig-hero__text"><nav class="pg-crumb ig-crumb" aria-label="Breadcrumb"><a href="%sproduct-integrity/index.html">Product integrity</a>'
         '<span aria-hidden="true">/</span><span aria-current="page">%s</span></nav>'
         '<h1 id="ig-title" class="ig-hero__title">%s</h1>%s</div>%s</div></section>'
         % (rel, _e(label[:1].upper() + label[1:].lower()), _e(h1), ''.join('<p class="ig-hero__lede">%s</p>' % p for p in intro), chart),
         '<div class="ig-band ig-band--read"><div class="ig-wrap ig-read">%s<div class="ig-read__col" id="ig-read-col"></div></div></div>'
         % _rail(items)]
    if links:
        H.append('<nav class="ig-band ig-band--tight" aria-labelledby="ig-related"><div class="ig-wrap">'
                 '<h2 id="ig-related" class="ig-h3 ig-related__h">Further reading</h2><ul class="ig-nexts">%s</ul></div></nav>' % links)
    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    col = main_el.find(lambda n: n.attrs.get('id') == 'ig-read-col')
    col.attrs.pop('id', None)
    for x in secs:
        x.remove()
        col.append(x)
    main_el.append(close)
    main_el.add_class('ig')
    main_el.add_class('ig--read')
    main_el.add_class('ig--org')


# ---- entry ------------------------------------------------------------------------------------------------------
def build(main_el, page):
    p = page.strip('/')
    if 'ig' in main_el.classes():
        return False
    rel = '../' * len([x for x in p.split('/') if x])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)  # noqa: E731
    fn = {'product-integrity': _pi, 'product-decision-failure-modes': _pdfm, 'failure-ontology': _fo,
          'product-integrity-high-performing-organizations': _hpo, 'org-chart': _org}.get(p)
    if fn is None:
        return False
    fn(main_el, page, rel, s)
    main_el.append(dom.raw('<script src="%sassets/js/pages/integrity.js" defer></script>' % rel)[0])
    return True
