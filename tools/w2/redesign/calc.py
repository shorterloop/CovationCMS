"""Product management, the ROI calculator and the forecast simulator, laid out again (2026-12-13).

The words are each page's own (read from the built DOM after every other transform); the structure is new.

- /product-management: the h1 promises "what to build, why, and whether it worked"; the hero pins those three
  phrases onto the parts of one real version in the FlowDesk demo product (scope, hypothesis, verdict). The six
  decisions are the page's one bold idea: a loop the reader walks, a ring whose arc follows the chosen decision and
  whose dashed return from six to one is the page's own "revisit any decision". The shared workspace sentence is
  itself the tab row over five FlowDesk screens, and the review questions are a decision-review card to tick.
- /shorter-loop-return-on-investment: the calculator keeps its markup and script (dw-roi.js) and takes the site's
  tokens; beside it, the result becomes the hero: the wait drawn on a month line and priced, then a running bill
  of every step, both read live from the calculator. The dropped metrics are struck through in a ledger. Round 3 adds
  the four formulas worked with the page's example (a rail), who holds each number (beside the head of version VER-203,
  detail/integrity-version-head) and the two calculators beside the one published price.
- /labs/forecast-wiz: the result is the hero: "84% of runs" set large over fifty drawn runs, eight of them ending
  at zero cash (16%), which the reader can run again. The compounding claim is drawn from its own arithmetic
  (1.02 to the twelfth), the six outputs each carry a small glyph of what they show, and the hand-off to Shorter
  Loop sits beside the FlowDesk assumptions screen.

Screenshots are the FlowDesk demo product (assets/images/app/), light and dark. Tokens and Geist only.
The calculator, the email form and the closing CTA are moved as they are.
"""
import math
import os
import re
from html import escape

from .. import dom
from .. import icons as I
from .. import demo as demo_mod

APP = 'assets/images/app/'
CW, CH = 1600, 1000


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _inner(n):
    return re.sub(r'\s+', ' ', n.inner_html()).strip() if n is not None else ''


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def _pair(rel, name, alt, cls='', eager=False):
    ld = 'eager' if eager else 'lazy'
    one = '<img class="%s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="%s" decoding="async">'
    return (one % (cls, 'w2-shot--light', rel, APP, name, _a(alt), CW, CH, ld)
            + one % (cls, 'w2-shot--dark', rel, APP, name + '-dark', '', CW, CH, ld))


def _crop(rel, name, alt, box, cls=''):
    """A FlowDesk screen cropped to the region that proves the sentence: box = (x, y, w, h) in 1600 by 1000 units of the
    2880 by 1800 capture, so a crop is shown at no more than its captured size."""
    x, y, w, h = box
    style = '--cw:%.3f%%;--cl:%.3f%%;--ct:%.3f%%;--ca:%d/%d' % (160000 / w, -100 * x / w, -100 * y / h, w, h)
    img = ('<img class="cl-crop__img %s" src="%s%s%s.webp" alt="%s" width="2880" height="1800" loading="lazy" decoding="async">')
    return ('<div class="cl-crop2 %s" style="%s">%s%s</div>'
            % (cls, style, img % ('w2-shot--light', rel, APP, name, _a(alt)), img % ('w2-shot--dark', rel, APP, name + '-dark', '')))


def _detail(rel, name, alt, w, h, cls=''):
    one = '<img class="%s %s" src="%s%sdetail/%s.webp" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
    return one % (cls, 'w2-shot--light', rel, APP, name, _a(alt), w, h) + one % (cls, 'w2-shot--dark', rel, APP, name + '-dark', '', w, h)


def _sections(main_el):
    return [c for c in main_el.children if not c.is_text and c.tag == 'section']


def _close(main_el):
    for c in main_el.find_all(tag='section'):
        if 'pg-close' in (c.attrs.get('class') or ''):
            return c
    return None


def _btn(a_html, extra):
    """An existing CTA anchor, as it is, with one more class."""
    return re.sub(r'class="([^"]*)"', lambda m: 'class="%s %s"' % (m.group(1), extra), a_html, count=1)


def build(main_el, page):
    key = page.strip('/')
    if 'cl' in (main_el.attrs.get('class') or '').split():
        return False
    fn = {'product-management': product_management, 'shorter-loop-return-on-investment': roi,
          'labs/forecast-wiz': forecast}.get(key)
    if fn is None:
        return False
    rel = '../' * len([p for p in key.split('/') if p])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)  # noqa: E731
    out = fn(main_el, rel, s)
    if out is None:
        return False
    html, keep, mod = out[:3]
    main_el.children = []
    for n in dom.raw(html):
        main_el.append(n)
    # a node a script drives goes back into its slot as it is
    for attr, node in (out[3] if len(out) > 3 else {}).items():
        slot = main_el.find(pred=lambda n: attr in n.attrs)
        if slot is not None and node is not None:
            slot.append(node)
    for n in keep:
        if n is not None:
            main_el.append(n)
    for n in dom.raw('<script src="%sassets/js/pages/calc.js" defer></script>' % rel):
        main_el.append(n)
    main_el.remove_class('wpp-main', 'pmp-page', 'lt-page')
    main_el.add_class('cl')
    main_el.add_class(mod)
    return True


# ================================================================================================================
# Product management
# ================================================================================================================

# where each of the h1's three phrases sits on the version screen (x, y, w, h in the 1600 by 1000 capture)
PINS = [('why', 'Why', (92, 302, 1066, 161), 'tr'),
        ('what', 'What to build', (92, 742, 1066, 140), 'tr'),
        ('whether', 'Whether it worked', (1200, 722, 362, 56), 'tl')]

# the shared-workspace sentence, word by word, and the FlowDesk screen for each
WORKSPACE = [
    ('product discovery', 'assumptions', 'The Assumptions page in the FlowDesk demo product: Sage suggests assumptions found in '
     'the roadmap, opportunities and personas; four counts (test these first 6, evidence inconclusive 0, backed by evidence 0, '
     'without an experiment 5); and a table where the first assumption is labelled Evidence disagrees.'),
    ('feedback', 'feedback', 'The Feedback page in the FlowDesk demo product: totals for feedback, unprocessed items and links '
     'to the backlog, then recent ideas and pain points such as “Two agents sent different answers to one customer”.'),
    ('prioritization', 'strategy-tree', 'The strategy builder in the FlowDesk demo product: two objectives branching into '
     'opportunities, the solutions under them with their RICE scores, and the experiments and backlog items below.'),
    ('roadmaps', 'roadmap', 'The roadmap “FlowDesk 2026” in the FlowDesk demo product: Now, Next and Later lanes for two '
     'objectives, Deflection quality and Agent throughput, holding opportunities and epics.'),
    ('delivery planning', 'versions', 'The Versions page in the FlowDesk demo product: four active bets, the next release '
     'REL-46, and each version listed under its solution with status, exposure, outcome and release.'),
]


# where each of the six decisions sits in the FlowDesk demo product (box in 1600 by 1000 units)
DEC_SHOTS = [
    ('opportunities', (100, 200, 820, 300), 'Opportunities in the FlowDesk demo product: the customer problems worth solving, '
     'OPP-1 “Raise the deflection rate from 28 percent to 45 percent” to OPP-5 “Warn the support lead before the customer escalates”.'),
    ('personas', (90, 150, 860, 330), 'Personas in the FlowDesk demo product: two personas, The Support Lead and a support agent, '
     'with their segments, four jobs to be done and twelve insights.'),
    ('roadmap', (380, 170, 860, 320), 'The roadmap in the FlowDesk demo product: Now (committed, in motion), Next (validated, '
     'queued) and Later (directional), with epics and opportunities in each.'),
    ('solutions', (230, 250, 800, 260), 'Solutions in the FlowDesk demo product: SOL-1 to SOL-5, each with the version that '
     'tests it, such as VER-203 for the ticket complexity classifier.'),
    ('experiments', (100, 210, 820, 400), 'The experiments board in the FlowDesk demo product: planned prototype tests such as '
     '“Auto-send at a 0.88 confidence threshold on five accounts” and one running analytics experiment.'),
    (None, None, 'The activity of version VER-203 in the FlowDesk demo product, the ticket complexity classifier: its latest '
     'entry is the verdict “Hypothesis inconclusive”.'),
]


def _paras(sec):
    return [_inner(p) for p in sec.find_all(tag='p') if 'rt-p' in (p.attrs.get('class') or '')]


def _ring():
    """The loop of six decisions: a track, a brand arc that follows the chosen decision, chevrons clockwise,
    and the return from six to one drawn dashed."""
    cx = cy = 200
    r = 150
    chev = ''
    for i in range(6):
        th = -60 + 60 * i
        x, y = cx + r * math.cos(math.radians(th)), cy + r * math.sin(math.radians(th))
        chev += ('<path class="cl-ring__chev%s" d="M-4 -5 L3 0 L-4 5" transform="translate(%.1f %.1f) rotate(%d)"/>'
                 % (' cl-ring__chev--back' if i == 5 else '', x, y, th + 90))
    a0, a1 = math.radians(210), math.radians(270)
    ret = ('M %.1f %.1f A %d %d 0 0 1 %.1f %.1f' % (cx + r * math.cos(a0), cy + r * math.sin(a0), r, r,
                                                     cx + r * math.cos(a1), cy + r * math.sin(a1)))
    svg = ('<svg class="cl-ring__svg" viewBox="0 0 400 400" aria-hidden="true" focusable="false">'
           '<circle class="cl-ring__track" cx="200" cy="200" r="150"/>'
           '<circle class="cl-ring__arc" cx="200" cy="200" r="150" pathLength="600" transform="rotate(-90 200 200)"/>'
           '<path class="cl-ring__back" d="%s"/>%s</svg>' % (ret, chev))
    nodes = ''
    for i in range(6):
        th = math.radians(-90 + 60 * i)
        nodes += ('<span class="cl-ring__node cl-ring__node--%d" data-cl-pick="%d" data-vnext style="left:%.2f%%;top:%.2f%%">%d</span>'
                  % (i + 1, i + 1, (cx + r * math.cos(th)) / 4, (cy + r * math.sin(th)) / 4, i + 1))
    return svg, nodes


def _dec_shot(rel, i):
    if i > len(DEC_SHOTS):
        return ''
    name, box, alt = DEC_SHOTS[i - 1]
    pic = (_crop(rel, name, alt, box, 'cl-dec__crop') if name
           else '<div class="cl-dec__detail">%s</div>' % _detail(rel, 'calc-verdict', alt, 685, 330, 'cl-dec__img'))
    return ('<figure class="cl-dec__shot">%s<figcaption class="cl-dec__where">Where it sits in the FlowDesk demo product</figcaption>'
            '</figure>' % pic)


def _doc_scale(statement, s):
    """The closing statement on artifacts beside a figure drawn from its own words: the documentation a small,
    reversible change needs next to what a major investment needs. Only when the statement still says so."""
    plain = re.sub(r'<[^>]+>', '', statement)
    if not statement:
        return ''
    if not all(w in plain for w in ('brief note', 'alternatives, assumptions, and reasons for committing',
                                    'small, easily reversed change', 'major investment', 'when those reasons change')):
        return '<p class="cl-statement">%s</p>' % statement
    lines = ''.join('<li class="cl-scale__line"><span class="cl-scale__dot"></span>%s</li>' % w
                    for w in ('Alternatives', 'Assumptions', 'Reasons for committing'))
    return (
        '<div class="cl-art-close"><p class="cl-statement">%s</p>'
        '<div class="cl-scale" aria-hidden="true">'
        '<div class="cl-scale__row"><p class="cl-scale__what">A small, easily reversed change</p>'
        '<ul class="cl-scale__doc cl-scale__doc--note"><li class="cl-scale__line"><span class="cl-scale__dot"></span>A brief note</li></ul></div>'
        '<div class="cl-scale__row"><p class="cl-scale__what">A major investment</p>'
        '<ul class="cl-scale__doc cl-scale__doc--full">%s</ul></div>'
        '<p class="cl-scale__foot">%sReview the document when those reasons change</p></div></div>'
        % (statement, lines, s('refresh-cw') or s('activity')))


def product_management(main_el, rel, s):
    hero = main_el.find(cls='wpp-hero')
    art = main_el.find(cls='wpp-article')
    close = _close(main_el)
    if hero is None or art is None or close is None:
        return None
    secs = [c for c in art.children if not c.is_text and c.tag == 'section']
    if len(secs) < 8:
        return None
    involves, delivery, six, practice, artifacts, integrity, review, explore = secs[:8]

    h1 = _t(hero.find(tag='h1'))
    inv = _paras(involves)
    cta = close.find(cls='cap-final-cta-buttons')
    trial = next((a for a in cta.find_all(tag='a') if 'btn--primary' in (a.attrs.get('class') or '')), None) if cta else None

    H = []
    # ---- the page's chapters, under the hero, so a long read can be scanned and jumped ----
    chapters = [('cl-involves', involves), ('cl-delivery', delivery), ('cl-six-h', six), ('cl-artifacts', artifacts),
                ('cl-integrity', integrity), ('cl-review', review)]
    toc = ('<nav class="cl-wrap" aria-label="On this page"><div class="cl-toc"><p class="cl-toc__h">On this page</p>'
           '<ul class="cl-toc__list">%s</ul></div></nav>'
           % ''.join('<li><a class="cl-toc__a" href="#%s">%s</a></li>' % (k, _e(_t(sec.find(tag='h2')))) for k, sec in chapters))
    # ---- hero: the three phrases of the h1, pinned onto one version ----
    pins = ''
    for k, word, (x, y, w, h), side in PINS:
        pins += ('<span class="cl-pin cl-pin--%s cl-pin--%s" style="--x:%.2f%%;--y:%.2f%%;--w:%.2f%%;--h:%.2f%%">'
                 '<span class="cl-pin__box" aria-hidden="true"></span><span class="cl-pin__chip">%s</span></span>'
                 % (k, side, 100 * x / CW, 100 * y / CH, 100 * w / CW, 100 * h / CH, _e(word)))
    H.append(
        '<section class="cl-hero cl-hero--pm" aria-labelledby="cl-title"><div class="cl-wrap cl-hero__grid">'
        '<div class="cl-hero__text"><h1 id="cl-title" class="cl-hero__title">%s</h1>'
        '<p class="cl-hero__lede">%s</p>'
        '<div class="cl-actions">%s<a class="btn btn--secondary btn--lg" href="#cl-loop-h">Walk the six decisions</a></div></div>'
        '<figure class="cl-pinned" aria-labelledby="cl-pinned-cap"><div class="cl-pinned__frame">%s%s</div>'
        '<figcaption id="cl-pinned-cap" class="cl-cap">One version in the FlowDesk demo product: its hypothesis says why, '
        'its scope says what to build, and its verdict says whether it worked. <a class="cl-demo" href="%s" target="_blank" '
        'rel="noopener">Inspect it in the live demo<span class="sr-only"> (opens in a new tab)</span></a></figcaption></figure>'
        '</div>%s</section>'
        % (_e(h1), inv[0] if inv else '', _btn(trial.html(), 'btn--lg') if trial is not None else '',
           _pair(rel, 'version', 'A version in the FlowDesk demo product: VER-203, “Ticket complexity classifier + 0.82 confidence '
                 'threshold”, with its hypothesis, one success criterion, a scope of one feature, and an activity log whose '
                 'latest entry is the verdict “Hypothesis inconclusive”.', 'cl-pinned__img', eager=True), pins,
           _a(demo_mod.url('customer-support')), toc))

    # ---- what product management involves: who brings what into a decision ----
    who = [('users', 'Customer-facing teams', 'Evidence from sales and support'),
           ('eye', 'Designers', 'How people will use a solution'),
           ('database', 'Engineers', 'What is feasible')]
    rows = ''.join('<li class="cl-into__row"><span class="cl-into__icon" aria-hidden="true">%s</span>'
                   '<span class="cl-into__who">%s</span><span class="cl-into__what">%s</span></li>'
                   % (s(i), _e(a), _e(b)) for i, a, b in who)
    H.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-involves"><div class="cl-wrap cl-split">'
        '<div><h2 id="cl-involves" class="cl-h2">%s</h2>%s</div>'
        '<figure class="cl-into" aria-label="The work is shared: what each group brings to a product decision">'
        '<ul class="cl-into__rows">%s</ul>'
        '<svg class="cl-into__join" viewBox="0 0 300 56" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
        '<path d="M50 0 C50 32 150 24 150 56"/><path d="M150 0 V56"/><path d="M250 0 C250 32 150 24 150 56"/></svg>'
        '<p class="cl-into__decision">%sThe decision<span>The product manager brings these together</span></p></figure>'
        '</div></section>'
        % (_e(_t(involves.find(tag='h2'))), ''.join('<p class="cl-body">%s</p>' % p for p in inv[1:]), rows, s('target')))

    # ---- good delivery still needs a reason: shipped, then the verdict; two explanations ----
    dl = _paras(delivery)
    H.append(
        '<section class="cl-band" aria-labelledby="cl-delivery"><div class="cl-wrap">'
        '<div class="cl-split cl-split--delivery"><div><h2 id="cl-delivery" class="cl-h2">%s</h2><p class="cl-lede">%s</p>%s</div>'
        '<div class="cl-delivery__side"><div class="cl-fork"><p class="cl-fork__why">Two possible explanations</p>'
        '<ul class="cl-fork__list">'
        '<li><span>The problem mattered less than expected</span><a class="cl-link" href="#cl-loop-h" data-cl-pick="1">Decision 1: which problem</a></li>'
        '<li><span>The solution did not address the reason people were struggling</span>'
        '<a class="cl-link" href="#cl-loop-h" data-cl-pick="4">Decision 4: which solution</a></li></ul></div>'
        '<figure class="cl-shipped" aria-labelledby="cl-shipped-cap">'
        '<div class="cl-shipped__stage">'
        '<div class="cl-shipped__rel"><p class="cl-shipped__tag cl-shipped__tag--ok">%sReleased on its target date</p>'
        '<div class="cl-shipped__frame">%s<span class="cl-shipped__ring" aria-hidden="true"></span></div></div>'
        '<div class="cl-shipped__ver"><p class="cl-shipped__tag">%sThen the verdict</p>'
        '<div class="cl-shipped__frame">%s</div></div></div>'
        '<figcaption id="cl-shipped-cap" class="cl-cap">In the FlowDesk demo product, release REL-45 shipped the ticket complexity '
        'classifier and is marked Released, target date Jun 4, 2026. The version it shipped, VER-203, records its verdict: '
        'hypothesis inconclusive.</figcaption></figure>'
        '</div></div></div></section>'
        % (_e(_t(delivery.find(tag='h2'))), dl[0] if dl else '', ''.join('<p class="cl-body">%s</p>' % p for p in dl[1:]),
           s('check-circle'),
           _detail(rel, 'calc-released', 'Releases in the FlowDesk demo product: REL-47 and REL-46 planned, and REL-45 '
                   '“v3.1.0, Ticket complexity classifier” released, target date Jun 4, 2026, one version, one item, 3 of 3 '
                   'launch tasks done.', 1635, 345, 'cl-shipped__img'),
           s('activity'),
           _detail(rel, 'calc-verdict', 'The activity of version VER-203 in the FlowDesk demo product: “Verdict: Hypothesis '
                   'inconclusive”, then “Exposure: Not exposed to Partial”, both by Tim Admin on Dec 13, 2026.', 685, 330,
                   'cl-shipped__img')))

    # ---- the six decisions: the loop ----
    sx = _paras(six)
    example = sx[3] if len(sx) > 3 else ''
    m = re.match(r'(Worked example:)\s*(.*)', re.sub(r'<[^>]+>', '', example))
    ex_label, ex_text = (m.group(1).rstrip(':'), m.group(2)) if m else ('Worked example', example)
    ex_text = ex_text[:1].upper() + ex_text[1:]
    decisions = []
    for li in practice.find_all(cls='pg-acc'):
        rows = []
        for r in li.find_all(cls='pg-acc__row'):
            rows.append((_t(r.find(cls='pg-acc__label')), [_inner(p) for p in r.find(cls='pg-acc__text').find_all(tag='p')]))
        decisions.append((_t(li.find(cls='pg-acc__title')), _t(li.find(cls='pg-acc__summary')), rows))
    svg, nodes = _ring()
    tabs = ''.join(
        '<button type="button" role="tab" id="cl-tab-%d" aria-controls="cl-panel-%d" aria-selected="%s" tabindex="%d" class="cl-loop__tab">'
        '<span class="cl-loop__n" aria-hidden="true">%d</span><span class="cl-loop__q">%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(q)) for i, (q, _s, _r) in enumerate(decisions, 1))
    panels = []
    for i, (q, summ, rws) in enumerate(decisions, 1):
        cols, ex = [], ''
        for label, ps in rws:
            body = [p for p in ps if not p.startswith('In the example')]
            exs = [p for p in ps if p.startswith('In the example')]
            if exs:
                ex = exs[0]
            cols.append('<div class="cl-dec__col"><h4 class="cl-dec__label">%s</h4>%s</div>'
                        % (_e(label), ''.join('<p>%s</p>' % p for p in body)))
        panels.append(
            '<div role="tabpanel" id="cl-panel-%d" aria-labelledby="cl-tab-%d" class="cl-dec"%s tabindex="0">'
            '<div class="cl-dec__top"><div class="cl-dec__head"><h3 class="cl-h3 cl-dec__q">%s</h3><p class="cl-dec__sum">%s</p></div>'
            '%s</div>'
            '<div class="cl-dec__cols">%s</div>%s</div>'
            % (i, i, '' if i == 1 else ' hidden', _e(q), _e(summ), _dec_shot(rel, i), ''.join(cols),
               ('<p class="cl-dec__ex"><span class="cl-dec__exlabel">%s</span>%s</p>' % (_e(ex_label), ex)) if ex else ''))
    obj = re.search(r'objective is to ([^.]+)\.', ex_text)
    obj = obj.group(1)[0].upper() + obj.group(1)[1:] if obj else ''
    H.append(
        '<section class="cl-band cl-band--alt cl-six" aria-labelledby="cl-six-h"><div class="cl-wrap">'
        '<div class="cl-split cl-split--six"><div><h2 id="cl-six-h" class="cl-h2">%s</h2><p class="cl-lede">%s</p>%s</div>'
        '<div>%s<p class="cl-note"><span class="cl-note__label">%s</span>%s</p></div></div>'
        '<div class="cl-loop" data-w2-tabs data-tab="1">'
        '<div class="cl-loop__top">'
        '<div class="cl-ring">%s%s<p class="cl-ring__centre" aria-hidden="true"><span>Objective</span>%s'
        '<span>%s</span></p></div>'
        '<div class="cl-loop__side"><h2 id="cl-loop-h" class="cl-h2 cl-loop__title">%s</h2>'
        '<div class="cl-loop__tabs" role="tablist" aria-label="Six decisions">%s</div></div></div>'
        '%s</div></div></section>'
        % (_e(_t(six.find(tag='h2'))), sx[0] if sx else '', ''.join('<p class="cl-body">%s</p>' % p for p in sx[1:2]),
           ''.join('<p class="cl-body">%s</p>' % p for p in sx[2:3]),
           _e(ex_label), _e(ex_text), svg, nodes, _e(obj), _e(ex_label), _e(_t(practice.find(tag='h2'))),
           tabs, ''.join(panels)))

    # ---- what artifacts should preserve: a hairline index ----
    ap = _paras(artifacts)
    terms = []
    for li in artifacts.find(cls='pg-terms').find_all(tag='li'):
        term = li.find(tag='strong')
        rest = _t(li)[len(_t(term)):].strip()
        terms.append((_t(term), rest[0].upper() + rest[1:] if rest else ''))
    a_icons = ['git-branch', 'user', 'scale', 'file-text', 'flask', 'activity']
    idx = ''.join('<li class="cl-idx__item"><span class="cl-idx__icon" aria-hidden="true">%s</span><h3 class="cl-h3">%s</h3><p>%s</p></li>'
                  % (s(a_icons[i % 6]), _e(t), _e(d)) for i, (t, d) in enumerate(terms))
    H.append(
        '<section class="cl-band" aria-labelledby="cl-artifacts"><div class="cl-wrap">'
        '<div class="cl-head cl-head--split"><h2 id="cl-artifacts" class="cl-h2">%s</h2><p class="cl-lede">%s</p></div>'
        '<ul class="cl-idx">%s</ul>%s</div></section>'
        % (_e(_t(artifacts.find(tag='h2'))), ap[0] if ap else '', idx, _doc_scale(ap[1] if len(ap) > 1 else '', s)))

    # ---- product integrity: the workspace sentence is the tab row ----
    ip = _paras(integrity)
    last = re.sub(r'\s+', ' ', ip[4]) if len(ip) > 4 else ''
    first, _, after = last.partition('. ')
    words = '|'.join(re.escape(w) for w, _n, _al in WORKSPACE)
    parts = re.split('(%s)' % words, first)
    vis, k = [], 0
    for part in parts:
        hit = next((j for j, (w, _n, _al) in enumerate(WORKSPACE) if w == part), None)
        if hit is None:
            if part:
                vis.append('<span class="cl-sent__glue" aria-hidden="true">%s</span>' % _e(part))
            continue
        k += 1
        vis.append('<button type="button" role="tab" id="cl-ws-%d" aria-controls="cl-wsp-%d" aria-selected="%s" tabindex="%d" '
                   'class="cl-sent__tab">%s</button>' % (k, k, 'true' if k == 1 else 'false', 0 if k == 1 else -1, _e(part)))
    ws_panels = ''.join(
        '<div role="tabpanel" id="cl-wsp-%d" aria-labelledby="cl-ws-%d" class="cl-ws__panel"%s>%s</div>'
        % (j, j, '' if j == 1 else ' hidden', _pair(rel, n, al, 'cl-ws__img')) for j, (_w, n, al) in enumerate(WORKSPACE, 1))
    H.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-integrity"><div class="cl-wrap">'
        '<div class="cl-head cl-head--wide"><h2 id="cl-integrity" class="cl-h2">%s</h2><p class="cl-lede">%s</p></div>'
        '<div class="cl-cols2"><div>%s</div><div>%s</div></div>'
        '<div class="cl-ws" data-w2-tabs data-tab="1">'
        '<p class="sr-only">%s.</p>'
        '<div class="cl-sent" role="tablist" aria-label="Parts of the shared workspace">%s<span class="cl-sent__glue" aria-hidden="true">.</span></div>'
        '<div class="cl-ws__stack"><span class="cl-ws__sheet cl-ws__sheet--2" aria-hidden="true"></span>'
        '<span class="cl-ws__sheet cl-ws__sheet--1" aria-hidden="true"></span><div class="cl-ws__win">%s</div></div>'
        '<p class="cl-body cl-ws__after">%s</p></div></div></section>'
        % (_e(_t(integrity.find(tag='h2'))), ip[0] if ip else '',
           '<p class="cl-body">%s</p>' % ip[1] if len(ip) > 1 else '',
           ''.join('<p class="cl-body">%s</p>' % p for p in ip[2:4]), _e(first), ''.join(vis), ws_panels, _e(after)))

    # ---- review one decision: a card to tick in the meeting ----
    rp = _paras(review)
    qs = []
    for li in review.find(cls='pg-steps').find_all(tag='li'):
        t = _t(li)
        q, sep, rest = t.partition('? ')
        qs.append((q + '?', rest) if sep else (t, ''))
    checks = ''.join(
        '<li class="cl-card__q"><input type="checkbox" id="cl-q%d"><label for="cl-q%d"><strong>%s</strong> %s</label></li>'
        % (i, i, _e(q), _e(r)) for i, (q, r) in enumerate(qs, 1))
    H.append(
        '<section class="cl-band" aria-labelledby="cl-review"><div class="cl-wrap cl-split cl-split--review">'
        '<div><h2 id="cl-review" class="cl-h2">%s</h2><p class="cl-lede">%s</p>%s</div>'
        '<div class="cl-card" role="group" aria-label="A decision review card">'
        '<p class="cl-card__head">%sOne item your team is building or considering</p>'
        '<ul class="cl-card__qs">%s</ul>'
        '<dl class="cl-card__foot"><div><dt>Next action</dt><dd></dd></div><div><dt>Owner</dt><dd></dd></div>'
        '<div><dt>Review date</dt><dd></dd></div></dl></div>'
        '</div></section>'
        % (_e(_t(review.find(tag='h2'))), rp[0] if rp else '', ''.join('<p class="cl-body">%s</p>' % p for p in rp[1:]),
           s('target'), checks))

    # ---- explore ----
    links = []
    for li in explore.find_all(tag='li'):
        a = li.find(tag='a')
        d = li.find(cls='link-list__desc')
        links.append('<li><a class="cl-go" href="%s"><span class="cl-go__t">%s</span><span class="cl-go__d">%s</span></a></li>'
                     % (_a(a.attrs.get('href', '')), _e(_t(a)), _e(_t(d))))
    H.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-explore"><div class="cl-wrap">'
        '<h2 id="cl-explore" class="cl-h2">%s</h2><ul class="cl-gos">%s</ul></div></section>'
        % (_e(_t(explore.find(tag='h2'))), ''.join(links)))

    close.remove()
    return ''.join(H), [close], 'cl--pm'


# ================================================================================================================
# ROI
# ================================================================================================================

def _wait(could, knew):
    """The month line of Step 1: when the first sign appeared, when the team knew, and the wait between."""
    top = max(6, int(math.ceil(knew)) + 1)
    ticks = ''.join('<span class="cl-wait__tick" style="--at:%.3f">%d</span>' % (m / top, m) for m in range(top + 1))
    return ('<div class="cl-wait" data-cl-wait style="--could:%.4f;--knew:%.4f" aria-hidden="true">'
            '<div class="cl-wait__labels"><span class="cl-wait__label cl-wait__label--could">First sign</span>'
            '<span class="cl-wait__label cl-wait__label--knew">Knew</span></div>'
            '<div class="cl-wait__track"><span class="cl-wait__build"></span><span class="cl-wait__gap"></span>'
            '<span class="cl-wait__mark cl-wait__mark--could"></span>'
            '<span class="cl-wait__mark cl-wait__mark--knew"></span></div>'
            '<div class="cl-wait__ticks" data-cl-ticks>%s</div>'
            '<p class="cl-wait__axis">Months after the work started</p></div>'
            % (could / top, knew / top, ticks))


# the four formulas (dw-roi.js calc(), r1-r4) worked with the calculator's own example
ROI_FORMULAS = [
    ('Step 1', 'One bet', 'Months late × what one month of the goal is worth.', '(5 − 2) × $40,000', '= $120,000', ''),
    ('Step 2', 'What misses leave', 'Engineer-days of upkeep a week × 52 × the cost of one engineer-day.', '1 × 52 × $800',
     '= $41,600 a year', ''),
    ('Step 3', 'Your whole roadmap', 'Bets found out late × the typical cost of finding out late, plus the upkeep from step 2.',
     '4 × $120,000 + $41,600', '= $521,600', 'shown as about $520,000'),
    ('Break-even', 'What it must do', 'Annual price ÷ monthly value of the goal × 30.', '$6,000 ÷ $40,000 × 30', '= 4.5',
     'shown as 5 days sooner'),
]
ROI_WHO = [
    ('Finance', 'What one month of the goal is worth: the yearly revenue it adds or protects, divided by 12. The fully loaded '
     'cost of one engineer-day.'),
    ('Your engineering lead', 'The days a week spent keeping low-use features alive: bugs, support, docs and upgrades.'),
    ('Product', 'Bets shipped last year, how many moved their metric, and how many were found out late. A metric counts as '
     'moved only if someone checked.'),
    ('Whoever ran the bet', 'When the work started, when it stopped or changed course, and when the first sign appeared.'),
]


def roi(main_el, rel, s):
    secs = _sections(main_el)
    close = _close(main_el)
    tool = main_el.find(pred=lambda n: n.attrs.get('data-w2-tool') == 'dw-roi')
    if len(secs) < 4 or close is None or tool is None:
        return None
    hero, calc_sec, left_out, uncounted = secs[:4]

    h1 = _t(hero.find(tag='h1'))
    lede = [_inner(p) for p in hero.find(cls='page-hero__lead').find_all(tag='p')]

    rich = calc_sec.find(cls='lb-richtext')
    rps = [p for p in rich.children if not p.is_text and p.tag == 'p']
    sooner = _t(rps[0]) if rps else ''
    depends = _t(rps[1]) if len(rps) > 1 else ''
    does = _t(rps[2]) if len(rps) > 2 else ''
    point = _t(rich.find(cls='rt-subhead'))
    mech = [_t(li) for li in rich.find(tag='ul').find_all(tag='li')]

    cap = tool.find(cls='dw-roi__caption')
    if cap is not None:
        cap.remove()
    tool.remove()

    out = []
    # ---- hero: the words, the calculator, and beside them the result as it grows ----
    lines = [('p1', 'One bet', '$120,000'), ('p2', 'What misses leave', '$41,600 / yr'),
             ('p3', 'Your whole roadmap', 'about $520,000'), ('p4', 'Break-even', '')]
    dl = ''.join('<div class="cl-bill__line cl-bill__line--%s is-example" data-cl-line="%s"><dt>%s</dt>'
                 '<dd><span data-cl-val>%s</span></dd></div>'
                 % (k, k, _e(lab), _e(v)) for k, lab, v in lines)
    out.append(
        '<section class="cl-hero cl-hero--roi" aria-labelledby="cl-title"><div class="cl-wrap cl-roi">'
        '<div class="cl-roi__text"><h1 id="cl-title" class="cl-hero__title">%s</h1>%s</div>'
        '<div class="cl-roi__calc" id="cl-calc" data-cl-calc><h2 class="sr-only">ROI calculator</h2></div>'
        '<aside class="cl-bill has-example" aria-labelledby="cl-bill-title">'
        '<div class="cl-bill__head"><p id="cl-bill-title" class="cl-bill__title">Finding out late</p>'
        '<p class="cl-bill__note">%sYour numbers only. Nothing you type leaves your browser.</p></div>'
        '<div class="cl-bill__hero is-example" data-cl-hero aria-live="polite">'
        '<p class="cl-bill__what" data-cl-what>Three months late</p>'
        '<p class="cl-bill__fig" data-cl-fig>$120,000</p>'
        '<p class="cl-bill__tag" data-cl-tag>Example: a retention goal worth $40,000 a month</p></div>'
        '%s'
        '<dl class="cl-bill__lines">%s</dl><p class="cl-bill__key">Dotted figures are examples until you fill in that step.</p></aside>'
        '</div></section>'
        % (_e(h1), '<div class="cl-roi__lede">%s</div>' % ''.join('<p class="cl-hero__lede">%s</p>' % p for p in lede),
           s('lock'), _wait(2, 5), dl))

    # ---- the four formulas: each line of the bill, worked with the page's own example (round 3, 2026-12-13) ----
    stops = ''.join(
        '<li class="cl-rail__stop"><span class="cl-rail__node cl-rail__node--n" aria-hidden="true">%d</span>'
        '<p class="cl-rail__n">%s</p><h3 class="cl-h3">%s</h3><p class="cl-formula">%s</p>'
        '<p class="cl-worked"><code class="cl-worked__sum">%s</code><code class="cl-worked__eq">%s</code>%s</p></li>'
        % (i + 1, _e(k), _e(lab), _e(f), _e(sm), _e(eq), ('<span class="cl-worked__shown">%s</span>' % _e(sh)) if sh else '')
        for i, (k, lab, f, sm, eq, sh) in enumerate(ROI_FORMULAS))
    out.append(
        '<section class="cl-band" aria-labelledby="cl-formulas"><div class="cl-wrap">'
        '<div class="cl-head"><h2 id="cl-formulas" class="cl-h2">The four formulas</h2>'
        '<p class="cl-lede">Each figure in the bill comes from one line of arithmetic. Here are all four, worked with the page’s '
        'example numbers. Check them before you type your own.</p></div>'
        '<ol class="cl-rail cl-rail--formulas">%s</ol>'
        '<p class="cl-cap cl-formulas__note">Step 3’s typical cost starts at your Step 1 result. Lower it if that bet was one of '
        'your biggest. The Summary tab prints every formula again, with your numbers in it.</p>'
        '</div></section>' % stops)

    # ---- how much sooner: the mechanism beside the app, one assumption magnified ----
    m_icons = ['file-text', 'sparkles', 'alert-circle', 'shield-check']
    mlist = ''.join('<li class="cl-mech__item"><span class="cl-mech__icon" aria-hidden="true">%s</span><p>%s</p></li>'
                    % (s(m_icons[i % 4]), _e(t)) for i, t in enumerate(mech))
    out.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-sooner"><div class="cl-wrap">'
        '<div class="cl-head"><h2 id="cl-sooner" class="cl-h2">%s</h2><p class="cl-lede">%s</p></div>'
        '<div class="cl-split cl-split--mech"><div><h3 class="cl-h3">%s</h3><ul class="cl-mech">%s</ul></div>'
        '<figure class="cl-mag">'
        '<div class="cl-frame cl-mag__win">%s</div>'
        '<div class="cl-mag__row" aria-hidden="true">'
        '<div class="cl-mag__cols"><span>Assumption</span><span>Evidence</span><span>Used by</span></div>'
        '<div class="cl-mag__cells"><span class="cl-mag__text">We can raise the deflection rate from 28%% to 45%% while average '
        'CSAT stays at or above 4.2/5.</span><span><span class="cl-pill cl-pill--danger">Evidence disagrees</span></span>'
        '<span class="cl-mag__used">Raise the deflection rate from 28 percent to 45 percent <b>+2</b></span></div></div>'
        '<figcaption class="cl-cap">The Assumptions page in the FlowDesk demo product, with its first row magnified: '
        'an assumption the evidence disagrees with, and the bets that rest on it.</figcaption></figure></div>'
        '<p class="cl-statement">%s</p></div></section>'
        % (_e(sooner), _e(depends), _e(does), mlist,
           _pair(rel, 'assumptions', 'The Assumptions page in the FlowDesk demo product: Sage’s suggested assumptions, four counts '
                 '(test these first 6, evidence inconclusive 0, backed by evidence 0, without an experiment 5), and a table whose '
                 'first assumption, “We can raise the deflection rate from 28% to 45% while average CSAT stays at or above 4.2/5”, '
                 'is labelled Evidence disagrees and is used by three roadmap items.'), _e(point)))

    # ---- what we left out: a ledger of struck numbers ----
    lo_lede = _t(left_out.find(cls='lead'))
    struck = []
    for li in left_out.find_all(cls='lb-list__item'):
        name = _t(li.find(tag='strong'))
        rest = _t(li)[len(name):].strip()
        if '. ' in name:
            name, more = name.split('. ', 1)
            name += '.'
            rest = (more + ' ' + rest).strip()
        struck.append((name, rest))
    lo_end = _t(left_out.find(cls='lb-richtext'))
    rows = ''.join('<li class="cl-struck__row"><h3 class="cl-h3 cl-struck__name"><s>%s</s></h3><p>%s</p></li>' % (_e(a), _e(b))
                   for a, b in struck)
    out.append(
        '<section class="cl-band" aria-labelledby="cl-left"><div class="cl-wrap cl-split cl-split--struck">'
        '<div class="cl-struck__side"><h2 id="cl-left" class="cl-h2">%s</h2><p class="cl-lede">%s</p>'
        '<p class="cl-statement cl-statement--side">%s</p></div>'
        '<ul class="cl-struck">%s</ul></div></section>'
        % (_e(_t(left_out.find(tag='h2'))), _e(lo_lede), _e(lo_end), rows))

    # ---- who holds each number: the version's own head beside the people to ask ----
    who = ''.join('<li class="cl-who__row"><h3 class="cl-h3">%s</h3><p>%s</p></li>' % (_e(a), _e(t)) for a, t in ROI_WHO)
    out.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-holds"><div class="cl-wrap cl-split cl-split--holds">'
        '<div class="cl-holds__side"><div><h2 id="cl-holds" class="cl-h2">Who holds each number</h2>'
        '<p class="cl-lede">Every input is a number someone in your company already has. Most take one message to get.</p></div>'
        '<figure class="cl-holds__fig"><div class="cl-frame">%s</div>'
        '<figcaption class="cl-cap">A version in the FlowDesk demo product, with its planned dates. A record like this is where '
        'Step 1’s dates come from.</figcaption></figure>'
        '<p class="cl-statement cl-statement--side cl-holds__end">If nobody can give you one of these, write down why. '
        'That gap is a finding in itself.</p></div>'
        '<ul class="cl-who">%s</ul>'
        '</div></section>'
        % (_detail(rel, 'integrity-version-head', 'The head of version VER-203 in the FlowDesk demo product: “Ticket complexity '
                   'classifier + 0.82 confidence threshold”, built for solution SOL-3, from Apr 16, 2026 to Jun 4, 2026.', 1273, 310),
           who))

    # ---- what we count but do not price, and where the idea comes from ----
    un = [_t(li) for li in uncounted.find_all(cls='lb-list__item')]
    ur = uncounted.find(cls='lb-richtext')
    ups = [p for p in ur.children if not p.is_text and p.tag == 'p']
    higher = _t(ups[0]) if ups else ''
    idea = _inner(ups[1]) if len(ups) > 1 else ''
    foot = _inner(ups[2]) if len(ups) > 2 else ''
    sub = _t(ur.find(tag='h3'))
    zero = ''.join('<li class="cl-zero__row"><span>%s</span><span class="cl-pill cl-pill--neutral">Not priced</span></li>' % _e(t) for t in un)
    out.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-unpriced"><div class="cl-wrap cl-split">'
        '<div><h2 id="cl-unpriced" class="cl-h2">%s</h2><ul class="cl-zero">%s</ul>'
        '<p class="cl-zero__more">%s%s</p></div>'
        '<div class="cl-idea"><h3 class="cl-h3">%s</h3><p class="cl-body">%s</p><p class="cl-foot">%s</p></div>'
        '</div></section>'
        % (_e(_t(uncounted.find(tag='h2'))), zero, s('trending-up'), _e(higher), _e(sub), idea, foot))

    # ---- two calculators, one price: this page beside /break-even and /pricing ----
    out.append(
        '<section class="cl-band" aria-labelledby="cl-two"><div class="cl-wrap">'
        '<div class="cl-head"><h2 id="cl-two" class="cl-h2">Two calculators, one price</h2>'
        '<p class="cl-lede">This page asks whether finding out sooner pays for Shorter Loop. The break-even calculator asks whether '
        'Shorter Loop costs less than the per-seat tool you pay for now.</p></div>'
        '<ul class="cl-two">'
        '<li class="cl-two__card cl-two__card--here"><p class="cl-two__meta">You are here</p><p class="cl-two__t">This calculator</p>'
        '<p class="cl-two__d">Price against the cost of a late answer.</p></li>'
        '<li><a class="cl-two__card cl-two__card--go" href="%sbreak-even/index.html"><p class="cl-two__meta">Pricing</p>'
        '<p class="cl-two__t">Break-even calculator <span aria-hidden="true">%s</span></p>'
        '<p class="cl-two__d">Price against your current tool’s seat rate. Below break-even, the per-seat tool is cheaper, '
        'and that page says so.</p></a></li></ul>'
        '<p class="cl-body cl-two__price">Both use the <a href="%spricing/index.html">published price</a>, $500 per product per '
        'month billed annually or $600 billed monthly, with unlimited people. This calculator uses the annual price. If you pay '
        'monthly, do the break-even step with 12 × $600 = $7,200 in place of $6,000.</p>'
        '<p class="cl-cap">The <a href="%scompare/index.html">comparison pages</a> set out the break-even sum against Productboard, '
        'Aha!, Jira Product Discovery and Asana.</p>'
        '</div></section>' % (rel, s('arrow-right'), rel, rel))

    close.remove()
    return ''.join(out), [close], 'cl--roi', {'data-cl-calc': tool}


# ================================================================================================================
# Forecast simulator
# ================================================================================================================

def _runs(n=50, fails=8, seed=11):
    """Fifty drawn runs of cash over 24 months: `fails` of them reach zero and stop (the copy's 16%), the rest
    reach month 24 (its 84%). An illustration of an example result, not a model."""
    import random
    rnd = random.Random(seed)
    X = lambda m: 40 + m * 540 / 24          # noqa: E731
    Y = lambda c: 250 - c * 105              # noqa: E731
    order = list(range(n))
    rnd.shuffle(order)
    failing = set(order[:fails])
    paths, ends = [], []
    for i in range(n):
        walk, w = [], 0.0
        for m in range(25):
            w += rnd.gauss(0, .035)
            walk.append(w * min(1, m / 4))
        if i in failing:
            f = rnd.randint(8, 22)
            q = rnd.uniform(.8, 1.6)
            pts = []
            for m in range(f + 1):
                c = max(0.0, 1 - (m / f) ** q + walk[m] * (1 - m / f))
                pts.append((X(m), Y(c if m < f else 0)))
            ends.append((X(f), Y(0)))
            kind = 'fail'
        else:
            e = rnd.uniform(.35, 1.95)
            a = rnd.uniform(.55, 1.05)
            b = e - 1 + a
            pts = []
            for m in range(25):
                t = m / 24
                c = 1 - a * t + b * t * t + walk[m] * (1 - t * .3)
                pts.append((X(m), Y(max(.08, c))))
            kind = 'live'
        d = ' '.join('%.1f,%.1f' % p for p in pts)
        paths.append('<polyline class="cl-run cl-run--%s" style="--i:%d" pathLength="1" points="%s"/>' % (kind, i, d))
    dots = ''.join('<circle class="cl-run__end" style="--i:%d" cx="%.1f" cy="%.1f" r="3.5"/>' % (k, x, y) for k, (x, y) in enumerate(ends))
    grid = ''.join('<line class="cl-sim__grid" x1="%.1f" y1="18" x2="%.1f" y2="250"/>' % (X(m), X(m)) for m in (6, 12, 18))
    return ('<svg class="cl-sim__svg" viewBox="0 0 600 270" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
            '%s<line class="cl-sim__zero" x1="40" y1="250" x2="580" y2="250"/>'
            '<line class="cl-sim__m24" x1="580" y1="10" x2="580" y2="250"/>%s%s</svg>' % (grid, ''.join(paths), dots))


def _glyph(i):
    """A small picture of what each of the six answers looks like."""
    g = [
        '<path class="g-fill" d="M4 36 C24 34 40 26 60 8 L60 30 C40 33 24 35 4 36Z"/><path class="g-line" d="M4 36 C24 34.5 40 30 60 20"/>',
        '<path class="g-line" d="M4 8 H18 V12 H30 V18 H42 V22 H60"/><path class="g-dash" d="M4 38 H60"/>',
        '<rect class="g-track" x="4" y="18" width="56" height="8" rx="4"/><rect class="g-bar" x="4" y="18" width="15.7" height="8" rx="4"/>'
        '<path class="g-tick" d="M19.7 13 V31"/>',
        '<rect class="g-bar" x="12" y="6" width="40" height="6" rx="2"/><rect class="g-soft" x="20" y="16" width="24" height="6" rx="2"/>'
        '<rect class="g-soft" x="25" y="26" width="14" height="6" rx="2"/><rect class="g-soft" x="28" y="36" width="8" height="4" rx="2"/>',
        '<path class="g-dash" d="M6 4 V38 H60"/><circle class="g-dot" cx="18" cy="28" r="4"/><circle class="g-dot g-dot--2" cx="34" cy="18" r="4"/>'
        '<circle class="g-dot g-dot--3" cx="50" cy="10" r="4"/>',
        '<rect class="g-soft" x="4" y="6" width="56" height="5" rx="1"/><rect class="g-track" x="4" y="15" width="56" height="5" rx="1"/>'
        '<rect class="g-track" x="4" y="24" width="56" height="5" rx="1"/><rect class="g-track" x="4" y="33" width="56" height="5" rx="1"/>'
        '<path class="g-dash" d="M22 6 V38 M40 6 V38"/>',
    ][i % 6]
    return '<svg class="cl-glyph" viewBox="0 0 64 44" aria-hidden="true" focusable="false">%s</svg>' % g


def forecast(main_el, rel, s):
    secs = _sections(main_el)
    close = _close(main_el)
    if len(secs) < 10 or close is None:
        return None
    hero, problem, how, get, who, gate, bridge, faq, tools = secs[:9]
    form = gate.find(tag='form')
    if form is None:
        return None

    def h2(sec):
        return _t(sec.find(tag='h2'))

    def lead(sec):
        box = sec.find(cls='lt-band-lead') or sec.find(cls='lt-lead') or sec.find(cls='lt-hero-lead')
        return _t(box)

    # ---- hero: the result is the hero ----
    eyebrow = _t(hero.find(cls='eyebrow'))
    h1 = _t(hero.find(tag='h1'))
    ctas = hero.find(cls='lt-hero-ctas')
    anchors = [a for a in ctas.find_all(tag='a')] if ctas is not None else []
    acts = ''
    sim_link = ''
    for a in anchors:
        if not sim_link and 'btn--secondary' not in (a.attrs.get('class') or ''):
            sim_link = a.html()
        if 'btn--secondary' in (a.attrs.get('class') or ''):
            a.attrs['class'] += ' btn--lg'
            a.attrs['href'] = '#how'
        acts += a.html()
    note = _t(hero.find(cls='lt-hero-note'))
    head = _t(hero.find(cls='lt-frame-headline'))
    m = re.search(r'(\d+%)', head)
    pct = m.group(1) if m else '84%'
    before, _, after = head.partition(pct)
    stats = [(_t(d.find(cls='lt-frame-stat-label')), _t(d.find(cls='lt-frame-stat-value')))
             for d in hero.find(cls='lt-frame-stats').find_all(tag='div') if d.find(cls='lt-frame-stat-label') is not None]
    tone = {'Survives to M24': 'ok', 'Bankruptcy risk': 'risk'}
    readout = ''.join('<div class="cl-sim__stat cl-sim__stat--%s"><dt>%s</dt><dd>%s</dd></div>' % (tone.get(k, 'plain'), _e(k), _e(v))
                      for k, v in stats)
    ticks = ''.join('<span style="--at:%.4f">M%d</span>' % ((40 + m * 540 / 24) / 600, m) for m in (0, 6, 12, 18, 24))
    out = []
    out.append(
        '<section class="cl-hero cl-hero--fw" aria-labelledby="cl-title"><div class="cl-wrap cl-hero__grid cl-hero__grid--fw">'
        '<div class="cl-hero__text"><nav class="cl-crumb" aria-label="Breadcrumb"><a href="%slabs/index.html">Labs</a>'
        '<span aria-hidden="true">/</span><span aria-current="page">%s</span></nav>'
        '<h1 id="cl-title" class="cl-hero__title">%s</h1><p class="cl-hero__lede">%s</p>'
        '<div class="cl-actions">%s</div><p class="cl-hero__note">%s</p></div>'
        '<figure class="cl-sim" aria-labelledby="cl-sim-verdict">'
        '<p class="cl-sim__verdict" id="cl-sim-verdict"><span class="cl-sim__lead">%s</span> '
        '<span class="cl-sim__pct">%s</span> <span class="cl-sim__lead">%s</span></p>'
        '<div class="cl-sim__chart"><div class="cl-sim__plot">%s'
        '<span class="cl-sim__label cl-sim__label--zero">Cash runs out</span>'
        '<span class="cl-sim__label cl-sim__label--m24">Month 24</span></div>'
        '<div class="cl-sim__ticks" aria-hidden="true">%s</div></div>'
        '<dl class="cl-sim__stats">%s</dl>'
        '<figcaption class="cl-sim__foot"><span>An example result. Each line is one run; fifty of the 10,000 are drawn.</span>'
        '<button type="button" class="cl-replay" data-w2-replay="cl-sim__plot">%sRun it again</button></figcaption></figure>'
        '</div></section>'
        % (rel, _e(eyebrow), _e(h1), _e(lead(hero)), acts, _e(note),
           _e(before.strip()), _e(pct), _e(after.strip()), _runs(), ticks, readout, s('rotate-ccw')))

    # ---- the problem: compounding, drawn from its own arithmetic ----
    cards = [(_t(c.find(cls='lt-stat-value')), _t(c.find(cls='lt-band-body')), _t(c.find(cls='lt-source')))
             for c in problem.find_all(cls='lt-band-card')]
    comp = next((c for c in cards if c[0] == 'Compounding'), None)
    facts = [c for c in cards if c is not comp]
    bars = ''
    for mth in range(1, 13):
        v = (1.02 ** mth - 1) * 100
        lab = ('<span class="cl-comp__v">%d%%</span>' % round(v)) if mth in (1, 12) else ''
        bars += ('<li class="cl-comp__bar%s" style="--v:%.2f;--i:%d">%s<span class="cl-comp__m">%d</span></li>'
                 % (' cl-comp__bar--end' if mth == 12 else '', v / 27, mth, lab, mth))
    fact_html = ''.join('<li class="cl-fact"><p class="cl-fact__v">%s</p><p class="cl-fact__t">%s</p><p class="cl-fact__src">%s</p></li>'
                        % (_e(a), _e(b), _e(c)) for a, b, c in facts)
    out.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-problem"><div class="cl-wrap cl-split cl-split--problem">'
        '<div><h2 id="cl-problem" class="cl-h2">%s</h2><p class="cl-lede">%s</p><ul class="cl-facts">%s</ul></div>'
        '<figure class="cl-comp" aria-labelledby="cl-comp-cap"><p class="cl-comp__title">%s</p>'
        '<p id="cl-comp-cap" class="cl-comp__text">%s</p>'
        '<ol class="cl-comp__bars" aria-hidden="true">%s</ol>'
        '<p class="cl-comp__axis" aria-hidden="true">Month</p><p class="cl-fact__src">%s: 1.02 to the power of 12 is 1.27</p></figure>'
        '</div></section>'
        % (_e(h2(problem)), _e(lead(problem)), fact_html, _e(comp[0]) if comp else '', _e(comp[1]) if comp else '',
           bars, _e(comp[2]) if comp else 'Arithmetic'))

    # ---- how it works: four steps on a line ----
    steps = [(_t(c.find(cls='lt-step-num')), _t(c.find(tag='h3')), _t(c.find(cls='lt-card-body'))) for c in how.find_all(cls='lt-card')]
    st_icons = ['layers', 'scale', 'refresh-cw', 'trending-up']
    rail = ''.join('<li class="cl-rail__stop%s"><span class="cl-rail__node" aria-hidden="true">%s</span>'
                   '<p class="cl-rail__n">%s</p><h3 class="cl-h3">%s</h3><p>%s</p></li>'
                   % (' cl-rail__stop--run' if i == 2 else '', s(st_icons[i % 4]), _e(n), _e(t), _e(b))
                   for i, (n, t, b) in enumerate(steps))
    out.append(
        '<section class="cl-band" id="how" aria-labelledby="cl-how"><div class="cl-wrap">'
        '<div class="cl-head"><h2 id="cl-how" class="cl-h2">%s</h2><p class="cl-lede">%s</p></div>'
        '<ol class="cl-rail">%s</ol></div></section>' % (_e(h2(how)), _e(lead(how)), rail))

    # ---- six answers: each with a glyph of what it shows ----
    answers = [(_t(c.find(tag='h3')), _t(c.find(cls='lt-card-body'))) for c in get.find_all(cls='lt-card')]
    idx = ''.join('<li class="cl-idx__item cl-idx__item--glyph">%s<h3 class="cl-h3">%s</h3><p>%s</p></li>'
                  % (_glyph(i), _e(t), _e(b)) for i, (t, b) in enumerate(answers))
    out.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-get"><div class="cl-wrap">'
        '<div class="cl-head"><h2 id="cl-get" class="cl-h2">%s</h2><p class="cl-lede">%s</p></div>'
        '<ul class="cl-idx cl-idx--glyphs">%s</ul></div></section>' % (_e(h2(get)), _e(lead(get)), idx))

    # ---- who it is for ----
    rows = ''.join('<li class="cl-who__row"><h3 class="cl-h3">%s</h3><p>%s</p></li>'
                   % (_e(_t(r.find(cls='lt-row-label'))), _e(_t(r.find(cls='lt-card-body')))) for r in who.find_all(cls='lt-row'))
    out.append(
        '<section class="cl-band" aria-labelledby="cl-who"><div class="cl-wrap cl-split cl-split--who">'
        '<h2 id="cl-who" class="cl-h2">%s</h2><ul class="cl-who">%s</ul></div></section>' % (_e(h2(who)), rows))

    # ---- the model lives in your browser: the form beside what an email changes ----
    g_lead = _t(gate.find(cls='lt-gate-lead'))
    g_note = _t(gate.find(cls='lt-gate-note'))
    cols = []
    for blk in gate.find(cls='lt-gate-lists').children:
        if blk.is_text:
            continue
        title = _t(blk.find(cls='lt-gate-list-title'))
        items = [_t(li) for li in blk.find_all(tag='li')]
        cols.append((title, [re.sub(r'^✓\s*', '', x) for x in items]))
    ledger = ''.join('<div class="cl-gate__col cl-gate__col--%d"><p class="cl-gate__title">%s</p><ul>%s</ul></div>'
                     % (i, _e(t), ''.join('<li>%s%s</li>' % (s('check'), _e(x)) for x in xs)) for i, (t, xs) in enumerate(cols))
    form.remove()
    out.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-gate"><div class="cl-wrap cl-split cl-split--gate">'
        '<div><h2 id="cl-gate" class="cl-h2">%s</h2><p class="cl-lede">%s</p><div class="cl-gate__form" data-cl-form></div>'
        '<p class="cl-hero__note">%s</p></div>'
        '<div class="cl-gate">%s</div></div></section>'
        % (_e(h2(gate)), _e(g_lead), _e(g_note), ledger))

    # ---- after the forecast: three states beside the FlowDesk assumptions screen ----
    states = [(_t(c.find(cls='lt-tag')), _t(c.find(tag='h3')), _t(c.find(cls='lt-band-body'))) for c in bridge.find_all(cls='lt-band-card')]
    st_tone = {'Assumed': 'warning', 'Evidenced': 'success', 'Reference': 'info'}
    st_html = ''.join('<li class="cl-state"><span class="cl-pill cl-pill--%s">%s</span><h3 class="cl-h3">%s</h3><p>%s</p></li>'
                      % (st_tone.get(a, 'neutral'), _e(a), _e(b), _e(c)) for a, b, c in states)
    b_btn = bridge.find(cls='lt-bridge-cta')
    out.append(
        '<section class="cl-band" aria-labelledby="cl-bridge"><div class="cl-wrap">'
        '<div class="cl-head cl-head--wide"><h2 id="cl-bridge" class="cl-h2">%s</h2><p class="cl-lede">%s</p></div>'
        '<div class="cl-bridge"><ol class="cl-states">%s</ol><div class="cl-actions">%s</div>'
        '<figure class="cl-cropfig"><div class="cl-crop" id="cl-crop">%s</div>'
        '<figcaption class="cl-cap">Assumptions in the FlowDesk demo product: each one tracked, with what the evidence says. '
        '<button type="button" class="cl-more" data-cl-whole aria-expanded="false" aria-controls="cl-crop">'
        '<span class="cl-more__open">See the whole screen</span><span class="cl-more__close">Show the part that matters</span>'
        '</button></figcaption></figure></div></div></section>'
        % (_e(h2(bridge)), _e(lead(bridge)), st_html, b_btn.inner_html() if b_btn is not None else '',
           _pair(rel, 'assumptions', 'The Assumptions page in the FlowDesk demo product: four counts (test these first 6, evidence '
                 'inconclusive 0, backed by evidence 0, without an experiment 5) above a table of assumptions with their importance, '
                 'evidence label (one Evidence disagrees, two No evidence found), team decision and the roadmap items that use them.',
                 'cl-crop__img')))

    # ---- questions ----
    qa = ''.join('<div class="cl-qa__row"><dt>%s</dt><dd>%s</dd></div>'
                 % (_e(_t(r.find(cls='lt-question'))), _e(_t(r.find(cls='lt-card-body')))) for r in faq.find_all(cls='lt-row'))
    out.append(
        '<section class="cl-band cl-band--alt" aria-labelledby="cl-faq"><div class="cl-wrap cl-split cl-split--who">'
        '<h2 id="cl-faq" class="cl-h2">%s</h2><dl class="cl-qa">%s</dl></div></section>' % (_e(h2(faq)), qa))

    # ---- more free tools ----
    links = ''
    for a in tools.find_all(cls='lt-card--link'):
        links += ('<li><a class="cl-go" href="%s"><span class="cl-go__t">%s</span><span class="cl-go__d">%s</span></a></li>'
                  % (_a(a.attrs.get('href', '')), _e(_t(a.find(cls='lt-family-name'))), _e(_t(a.find(cls='lt-card-body')))))
    more = tools.find(cls='lt-family-more')
    more_a = more.find(tag='a') if more is not None else None
    out.append(
        '<section class="cl-band" aria-labelledby="cl-tools"><div class="cl-wrap">'
        '<div class="cl-tools__head"><h2 id="cl-tools" class="cl-h2">%s</h2>%s</div>'
        '<ul class="cl-gos cl-gos--3">%s</ul></div></section>'
        % (_e(h2(tools)), ('<a class="cl-link" href="%s"><span>%s</span></a>' % (_a(more_a.attrs.get('href', '')), _e(_t(more_a))))
           if more_a is not None else '', links))

    close.remove()
    page = ''.join(out)
    # The tool is behind an email-code gate (/access: "Your email is required to operate this tool"), so the lines
    # that said running it needs no email were false as shipped. Logged in parity-exempt (2026-12-13).
    for was, now in TRUTH:
        if _e(was) not in page:
            print('forecast-wiz: line not found, left as is:', was[:60])
        page = page.replace(_e(was), _e(now))
    page = page.replace('<div class="cl-gate__form" data-cl-form></div>',
                        '<div class="cl-gate__form cl-actions">%s</div>' % sim_link)
    return page, [close], 'cl--fw', {}


# Forecast simulator copy that contradicted the email gate, and what the page says instead.
TRUTH = [
    ('The model lives in your browser. Close the tab and it is gone.',
     'One email opens the simulator, and every other Labs tool.'),
    ('That is the only thing an email changes \u2014 somewhere to keep it, and a link you can send. '
     'Running it, reading it and exporting it never needs one.',
     'You verify a work email once, with a code. There is no account or password. '
     'The same email keeps saved models and a link you can send.'),
    ('We do not share your email. No drip campaign \u2014 one message with your link.',
     'We do not share your email. No drip campaign.'),
    ('No email needed', 'After one email'),
    ('All of it free, all of it exportable. We gate saving, never the answer.',
     'All of it free, all of it exportable.'),
    ('Yes, including the export. An email only buys you saving and sharing. We would rather you used it and told someone.',
     'Yes, including the export. You verify your email once to open it; there is no account or password.'),
    ('Nowhere, unless you save. The model runs in your browser and stays there. Saved models sit in the EU, in Frankfurt.',
     'Your email goes to Shorter Loop to send the code. Saved models sit in the EU, in Frankfurt.'),
    ('Small tools, no signup.', 'Small tools, one email.'),
]
