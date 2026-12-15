"""Collaboration, Integrations and Sage, laid out again (2026-12-13).

The words are each page's own, read from the built DOM; the structure is new. Each page has one live piece:

- /capabilities/collaboration: an agent-written document is checked in the hero (nine claims light up, eight are
  backed, one is contradicted by the exit interviews and dismissed), and the Solveo walk-through is a workspace window
  the reader steps through, from the strategy pages to the committed PRD.
- /capabilities/integrations: the app's "connect an app" picture rebuilt with the real logos (the four ways in, with
  their direction), and the catalogue of live apps rebuilt as the in-app catalogue the reader filters, beside the
  screenshot of the real one.
- /sage: the real FlowDesk answer replayed (the question typed, the limits, the test plan, 43 pieces of evidence,
  the follow-ups), and the five things an assistant must do as tabs that pan across the real captures.

Screenshots are the FlowDesk demo product (assets/images/app/), light and dark. Tokens and Geist only.
FAQ nodes, the Sage demo widget and the closing CTA are moved as they are.
"""
import os
import re
from html import escape

from .. import dom
from .. import icons as I

APP = 'assets/images/app/'
LOGOS = 'assets/images/logos/integrations/'
W, H = 1600, 1000


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def _pair(rel, name, alt, cls, eager=False):
    ld = 'eager' if eager else 'lazy'
    one = '<img class="%s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="%s" decoding="async">'
    return (one % (cls, 'w2-shot--light', rel, APP, name, _a(alt), W, H, ld)
            + one % (cls, 'w2-shot--dark', rel, APP, name + '-dark', '', W, H, ld))


def _crop(rel, name, alt, x, y, w, h, cls='', eager=False):
    """The region (x, y, w, h) of a 1600 by 1000 capture, in a frame of the region's own shape."""
    return ('<div class="c2-crop %s" style="--rx:%d;--ry:%d;--rw:%d;--rh:%d">%s</div>'
            % (cls, x, y, w, h, _pair(rel, name, alt, 'c2-crop__img', eager)))


def _whole(rel, uid, shots, label='See the whole screen'):
    """A disclosure under a crop: the full captures, for a reader who wants the whole screen."""
    imgs = ''.join('<figure class="c2-whole__fig">%s<figcaption>%s</figcaption></figure>'
                   % (_pair(rel, n, alt, 'c2-whole__img'), _e(cap)) for n, alt, cap in shots)
    return ('<div class="c2-whole-wrap"><button type="button" class="c2-more" data-w2-disclosure aria-expanded="false" '
            'aria-controls="%s"><span class="c2-more__open">%s</span><span class="c2-more__close">Hide the whole screen</span></button>'
            '<div class="c2-whole" id="%s" hidden>%s</div></div>' % (uid, _e(label), uid, imgs))


def _lede(sec):
    return [_t(p) for p in sec.find_all(tag='p') if 'rt-p' in (p.attrs.get('class') or '')]


def _h2(sec):
    return _t(sec.find(tag='h2'))


def _skel(widths, cls='c2-ln'):
    return ''.join('<span class="%s" style="--w:%d%%"></span>' % (cls, w) for w in widths)


def build(main_el, page):
    key = page.strip('/')
    if 'c2' in (main_el.attrs.get('class') or '').split():
        return False
    rel = '../' * len([p for p in key.split('/') if p])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)  # noqa: E731
    fn = {'capabilities/collaboration': collaboration, 'capabilities/integrations': integrations, 'sage': sage}.get(key)
    if fn is None:
        return False
    html, keep_after, close = fn(main_el, rel, s, ic)
    if html is None:
        return False
    nodes = [n for n in keep_after if not isinstance(n, tuple)]
    for k in keep_after:
        if isinstance(k, tuple) and len(k) > 2 and k[2] is not None:
            nodes.append(k[2])
    for n in nodes + ([close] if close is not None else []):
        n.remove()
    main_el.children = []
    for n in dom.raw(html):
        main_el.append(n)
    for n in keep_after:
        if not isinstance(n, tuple):
            main_el.append(n)
            continue
        for m in dom.raw(n[1]):
            main_el.append(m)
            if len(n) > 2 and n[2] is not None and not m.is_text:
                slot = m.find(lambda x: 'data-c2-faq' in x.attrs)
                if slot is not None:
                    slot.append(n[2])
    if close is not None:
        main_el.append(close)
    for n in dom.raw('<script src="%sassets/js/pages/caps2.js" defer></script>' % rel):
        main_el.append(n)
    main_el.add_class('c2')
    main_el.add_class({'capabilities/collaboration': 'c2--collab', 'capabilities/integrations': 'c2--int',
                       'sage': 'c2--sage'}[key])
    return True


def _sections(main_el):
    return [c for c in main_el.children if not c.is_text and c.tag == 'section']


def _is_faq(sec):
    return 'faq' in (sec.attrs.get('class') or '')


def _close(main_el):
    for c in _sections(main_el):
        if 'pg-close' in (c.attrs.get('class') or ''):
            return c
    return None


# ================================================================================================================
# Collaboration
# ================================================================================================================

def _doc(s, claim, of, total):
    """An agent-written document whose nine claims are pulled out and checked; the last one is contradicted."""
    # each line of skeleton text; a claim is a mark laid over part of a line (line, left, width)
    marks = [(0, 8, 46), (0, 60, 30), (1, 4, 52), (2, 30, 40), (3, 6, 34), (4, 48, 40), (5, 12, 44), (6, 0, 38)]
    lines = [88, 96, 92, 74, 94, 90, 60]
    body = []
    for i, w in enumerate(lines):
        ms = ''.join('<span class="c2-mark c2-mark--%d" style="--x:%d%%;--w:%d%%"></span>' % (k + 1, x, mw)
                     for k, (ln, x, mw) in enumerate(marks) if ln == i)
        body.append('<span class="c2-ln c2-ln--doc" style="--w:%d%%">%s</span>' % (w, ms))
    dots = ''.join('<span class="%s"></span>' % ('is-on' if i < of else '') for i in range(total))
    return (
        '<div class="c2-doc c2-doc--play">'
        '<div class="c2-doc__bar"><span class="c2-doc__where">%sDocumentation</span>'
        '<span class="c2-tag c2-tag--agent">%sWritten by an agent</span></div>'
        '<p class="c2-doc__title">The quarter’s accuracy review and exit interviews, summarized</p>'
        '<div class="c2-doc__body">%s'
        '<p class="c2-doc__claim"><span class="c2-doc__claimtext">%s</span></p>%s</div>'
        '<div class="c2-doc__note"><span class="c2-pill c2-pill--danger">Evidence disagrees</span>'
        '<span class="c2-doc__notetext">Exit interviews: %d of %d</span>'
        '<span class="c2-dots" aria-hidden="true">%s</span></div>'
        '<div class="c2-doc__foot">'
        '<span class="c2-doc__stat c2-doc__stat--1">%s9 claims pulled out</span>'
        '<span class="c2-doc__stat c2-doc__stat--2">%s8 kept</span>'
        '<span class="c2-doc__stat c2-doc__stat--3">%s1 dismissed</span></div>'
        '</div>'
        % (s('file-text'), s('bot'), ''.join(body[:4]), _e(claim), ''.join(body[4:]),
           of, total, dots, s('search'), s('check'), s('x')))


def collaboration(main_el, rel, s, ic):
    shell = main_el.find(cls='cap-hero-shell')
    secs = _sections(main_el)
    close = _close(main_el)
    faq = [x for x in secs if _is_faq(x)]
    body = [x for x in secs if x is not close and not _is_faq(x)]
    if shell is None or len(body) < 8:
        return None, [], None
    scattered, cheap, slop, handoff, attach, record, story, walk = body[:8]

    hero = shell.find(tag='section')
    crumb = hero.find(cls='pg-crumb')
    h1 = _t(hero.find(tag='h1'))
    lead = hero.find(cls='page-hero__lead')
    lede = [_t(p) for p in lead.find_all(tag='p') if 'page-hero__note' not in (p.attrs.get('class') or '')]
    ctas = hero.find(cls='page-hero__ctas')

    # the walk's words feed the hero document
    steps = []
    for panel in walk.find_all(cls='pg-walk__panel'):
        steps.append((_t(panel.find(cls='pg-walk__title')),
                      [p.inner_html() for p in panel.find_all(tag='p') if 'rt-p' in (p.attrs.get('class') or '')]))
    check = re.sub(r'<[^>]+>', '', ' '.join(steps[2][1])) if len(steps) > 2 else ''
    m = re.search(r'put it at (\d+) of (\d+)', check)
    of, total = (int(m.group(1)), int(m.group(2))) if m else (6, 21)
    claim = 'Most churned accounts had left over AI accuracy.'

    H = []
    H.append(
        '<section class="c2-hero" aria-labelledby="c2-title"><div class="c2-wrap c2-hero__grid">'
        '<div class="c2-hero__text">%s<h1 id="c2-title" class="c2-hero__title">%s</h1>'
        '<p class="c2-hero__lede">%s</p><div class="c2-actions">%s</div></div>'
        '<div class="c2-hero__stage">'
        '<figure class="c2-hero__fig" aria-label="An agent-written summary being checked: nine claims pulled out, eight kept, '
        'one contradicted by the exit interviews (%d of %d) and dismissed">%s</figure>'
        '<p class="c2-replay-row"><button type="button" class="c2-replay" data-w2-replay="c2-doc--play">%sPlay it again</button>'
        '<a class="c2-link" href="#c2-walk">How Solveo’s team got to a committed PRD</a></p>'
        '</div></div></section>'
        % (crumb.html() if crumb is not None else '', _e(h1), _e(lede[0] if lede else ''),
           ctas.inner_html() if ctas is not None else '', of, total, _doc(s, claim, of, total), s('rotate-ccw')))

    # ---- four documents in four places ----
    items = [_t(li.find(cls='lb-list__text') or li) for li in scattered.find_all(cls='lb-list__item')]
    rich = scattered.find(cls='lb-richtext')
    icons4 = ['presentation', 'book-open', 'file-text', 'message-square']
    places = ''.join('<li class="c2-place"><span class="c2-place__icon" aria-hidden="true">%s</span><span>%s</span></li>'
                     % (s(icons4[i % 4]), _e(t)) for i, t in enumerate(items))
    H.append(
        '<section class="c2-band c2-band--alt" aria-labelledby="c2-scatter"><div class="c2-wrap">'
        '<div class="c2-split"><div><h2 id="c2-scatter" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<div><ul class="c2-places">%s</ul><p class="c2-statement">%s</p></div></div></div></section>'
        % (_e(_h2(scattered)), _e(' '.join(_lede(scattered))), places, _e(_t(rich))))

    # ---- what a polished document shows, against what the team needs to know ----
    heads = [_t(c) for c in cheap.find(cls='cmp-row--head').find_all(cls='cmp-cell')]
    pairs = [(_t(r.find(cls='cmp-cell--before')), _t(r.find(cls='cmp-cell--after'))) for r in cheap.find_all(cls='cmp-group')]
    cl = _lede(cheap)
    rows = ''.join('<tr><td>%s</td><td class="c2-xl__mark" aria-hidden="true">%s</td><th scope="row">%s</th></tr>'
                   % (_e(a), s('search'), _e(b)) for a, b in pairs)
    H.append(
        '<section class="c2-band" aria-labelledby="c2-cheap"><div class="c2-wrap">'
        '<div class="c2-split c2-split--top"><div><h2 id="c2-cheap" class="c2-h2">%s</h2><p class="c2-lede">%s</p>'
        '<p class="c2-statement">%s</p></div>'
        '<table class="c2-xl"><thead><tr><th scope="col">%s</th><td aria-hidden="true"></td><th scope="col">%s</th></tr></thead>'
        '<tbody>%s</tbody></table></div></div></section>'
        % (_e(_h2(cheap)), _e(cl[0] if cl else ''), _e(cl[1] if len(cl) > 1 else ''), _e(heads[0]), _e(heads[1]), rows))

    # ---- workslop: the survey's 41 in a hundred, and the two hours ----
    proofs = []
    for art in slop.find_all(cls='lb-proof-band__item'):
        src = art.find(cls='lb-proof-band__source')
        proofs.append((_t(art.find(tag='h3')), _t(art.find(tag='p')), src.html() if src is not None else ''))
    pct = 41
    if proofs:
        mm = re.match(r'(\d+)%', proofs[0][0])
        pct = int(mm.group(1)) if mm else 41
    grid = ''.join('<span class="%s"></span>' % ('is-on' if i < pct else '') for i in range(100))
    figs = ''
    if len(proofs) >= 2:
        figs = (
            '<figure class="c2-slop__fig c2-slop__fig--grid"><div class="c2-waffle" role="img" aria-label="%d of 100 workers surveyed">%s</div>'
            '<figcaption><span class="c2-fig">%s</span><span class="c2-fig__text">%s</span><span class="c2-src">%s</span></figcaption></figure>'
            '<figure class="c2-slop__fig"><span class="c2-slop__clock" aria-hidden="true">%s</span>'
            '<figcaption><span class="c2-fig">%s</span><span class="c2-fig__text">%s</span><span class="c2-src">%s</span></figcaption></figure>'
            % (pct, grid, _e(proofs[0][0]), _e(proofs[0][1]), proofs[0][2],
               s('clock'), _e(proofs[1][0]), _e(proofs[1][1]), proofs[1][2]))
    eb = slop.find(cls='lb-proof-band__eyebrow')
    H.append(
        '<section class="c2-band c2-band--alt" aria-labelledby="c2-slop"><div class="c2-wrap">'
        '<div class="c2-split c2-split--slop"><div><h2 id="c2-slop" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<div class="c2-slop" role="group" aria-label="%s">%s</div></div></div></section>'
        % (_e(_h2(slop)), _e(' '.join(_lede(slop))), _a(_t(eb) if eb is not None else 'What the research says'), figs))

    # ---- every handoff turns into a rewrite ----
    hi = ['file-text', 'search', 'inbox', 'help-circle']
    hand = ''.join('<li class="c2-idx__item"><span class="c2-idx__icon" aria-hidden="true">%s</span><h3 class="c2-h3">%s</h3><p>%s</p></li>'
                   % (s(hi[i % 4]), _e(_t(a.find(tag='h3'))), _e(_t(a.find(tag='p'))))
                   for i, a in enumerate(handoff.find_all(cls='lb-feature-list__item')))
    H.append(
        '<section class="c2-band" aria-labelledby="c2-hand"><div class="c2-wrap">'
        '<div class="c2-split c2-split--top"><div><h2 id="c2-hand" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<ul class="c2-idx c2-idx--2">%s</ul></div></div></section>'
        % (_e(_h2(handoff)), _e(' '.join(_lede(handoff))), hand))

    # ---- attach every document to the decision it serves: five steps beside the strategy tree ----
    st = [(_t(a.find(tag='h3')), _t(a.find(cls='lb-card-trail__body'))) for a in attach.find_all(cls='lb-card-trail__step')]
    st_icons = ['target', 'users', 'list', 'scale', 'shield-check']
    rail = ''.join('<li class="c2-rail__stop"><span class="c2-rail__node" aria-hidden="true">%s</span>'
                   '<div><h3 class="c2-h3">%s</h3><p>%s</p></div></li>' % (s(st_icons[i % 5]), _e(h), _e(p))
                   for i, (h, p) in enumerate(st))
    H.append(
        '<section class="c2-band c2-band--alt" aria-labelledby="c2-attach"><div class="c2-wrap">'
        '<div class="c2-head c2-head--wide"><h2 id="c2-attach" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<div class="c2-split c2-split--attach"><ol class="c2-rail">%s</ol>'
        '<figure class="c2-shotcard">%s<figcaption class="c2-cap">The strategy builder in the FlowDesk demo product: '
        'objectives, opportunities and solutions, each one a page a document can start from.</figcaption>%s</figure>'
        '</div></div></section>'
        % (_e(_h2(attach)), _e(' '.join(_lede(attach))), rail,
           _crop(rel, 'strategy-tree', 'The strategy builder in the FlowDesk demo product: the objective “Increase the AI '
                 'deflection rate” above two opportunities, OPP-1 and OPP-3, and the solutions under them, SOL-1 and SOL-3, '
                 'each with its scores and evidence status.', 240, 190, 740, 470, 'c2-crop--tree'),
           _whole(rel, 'c2-whole-tree', [('strategy-tree', 'The whole strategy builder in the FlowDesk demo product: two '
                                          'objectives, five opportunities, their solutions, experiments and backlog items.',
                                          'Strategy builder, FlowDesk demo product')])))

    # ---- documents, PRDs and boards, connected: the record beside two app windows ----
    feats = [(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in record.find_all(cls='lb-feature-list__item')]
    f_icons = ['git-branch', 'pen-square', 'bot', 'search', 'file-text', 'layout-grid', 'history']
    fl = ''.join('<li class="c2-idx__item"><span class="c2-idx__icon" aria-hidden="true">%s</span><h3 class="c2-h3">%s</h3><p>%s</p></li>'
                 % (s(f_icons[i % 7]), _e(h), _e(p)) for i, (h, p) in enumerate(feats))
    H.append(
        '<section class="c2-band" aria-labelledby="c2-record"><div class="c2-wrap">'
        '<div class="c2-split c2-split--record"><div><h2 id="c2-record" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<figure class="c2-mag">%s%s'
        '<figcaption class="c2-cap">The PRDs list in the FlowDesk demo product, and a closer look at its last columns: each PRD '
        'is published with the opportunity and the persona it was drafted from.</figcaption></figure></div>'
        '<ul class="c2-idx c2-idx--4">%s</ul></div></section>'
        % (_e(_h2(record)), _e(' '.join(_lede(record))),
           _crop(rel, 'prds', 'The PRDs list in the FlowDesk demo product: three published PRDs, PRD-FD0300, PRD-FD0332 and '
                 'PRD-FD0331, each with its status, opportunity, persona and date.', 80, 56, 1500, 480, 'c2-mag__whole'),
           _crop(rel, 'prds', '', 965, 280, 600, 190, 'c2-mag__near'),
           fl))

    # ---- the Solveo walk: a workspace window the reader steps through ----
    tbl = story.find(tag='table')
    facts = ''
    if tbl is not None:
        trs = tbl.find_all(tag='tr')
        if len(trs) >= 2:
            ks = [_t(td) for td in trs[0].find_all(tag='td')]
            vs = [_t(td) for td in trs[1].find_all(tag='td')]
            facts = ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(k), _e(v)) for k, v in zip(ks, vs))
    tabs = ''.join(
        '<button type="button" role="tab" id="c2-step-%d" aria-controls="c2-stepp-%d" aria-selected="%s" tabindex="%d" class="c2-steps__tab">'
        '<span class="c2-steps__n" aria-hidden="true">%d</span><span>%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(t)) for i, (t, _p) in enumerate(steps, 1))
    panels = ''.join(
        '<div role="tabpanel" id="c2-stepp-%d" aria-labelledby="c2-step-%d" class="c2-steps__panel"%s>'
        '<p class="c2-steps__kicker">Step %d of %d</p><h3 class="c2-h3">%s</h3>%s</div>'
        % (i, i, '' if i == 1 else ' hidden', i, len(steps), _e(t), ''.join('<p>%s</p>' % p for p in ps))
        for i, (t, ps) in enumerate(steps, 1))
    H.append(
        '<section class="c2-band c2-band--alt" id="c2-walk" aria-labelledby="c2-story"><div class="c2-wrap">'
        '<div class="c2-split c2-split--story"><div><h2 id="c2-story" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<dl class="c2-facts">%s</dl></div>'
        '<div class="c2-walk" data-w2-tabs data-tab="1">'
        '<div class="c2-walk__side"><div class="c2-steps" role="tablist" aria-label="From a chosen solution to a committed PRD">%s</div>%s</div>'
        '%s</div></div></section>'
        % (_e(_h2(story)), _e(' '.join(_lede(story))), facts, tabs, panels, _window(s, claim, of, total)))

    return ''.join(H), faq, close


def _window(s, claim, of, total):
    """The Solveo workspace, drawn: the strategy pages, the agent's document, its claims, the board and the PRD."""
    tree = (
        '<nav class="c2-win__tree"><p class="c2-win__h">From strategy</p><ul>'
        '<li class="c2-tr c2-tr--1">%sObjective</li>'
        '<li class="c2-tr c2-tr--2">%sOPP-4</li>'
        '<li class="c2-tr c2-tr--3 c2-tr--sol">%sAuto-send by complexity</li>'
        '<li class="c2-tr c2-tr--4 c2-tr--epic">%sHand-off epic</li>'
        '<li class="c2-tr c2-tr--4"><span class="c2-ln" style="--w:70%%"></span></li>'
        '<li class="c2-tr c2-tr--4"><span class="c2-ln" style="--w:55%%"></span></li></ul>'
        '<p class="c2-win__h">Documents</p><ul>'
        '<li class="c2-tr c2-tr--doc">%sResearch summary</li>'
        '<li class="c2-tr c2-tr--prd">%sPRD v1</li></ul></nav>'
        % (s('target'), s('lightbulb'), s('rocket'), s('layers'), s('bot'), s('file-text')))
    p1 = (
        '<div class="c2-pane c2-pane--1"><p class="c2-pane__title">Auto-send by complexity</p>'
        '<p class="c2-pane__meta">Solution under OPP-4</p>'
        '<p class="c2-pane__sub">Child pages</p><ul class="c2-rows">'
        '<li>%sHand-off epic</li><li>%s<span class="c2-ln" style="--w:60%%"></span></li>'
        '<li>%s<span class="c2-ln" style="--w:48%%"></span></li></ul>'
        '<p class="c2-pane__flow">%sEdits here flow back to the artifacts</p></div>'
        % (s('layers'), s('layers'), s('layers'), s('refresh-cw')))
    p2 = (
        '<div class="c2-pane c2-pane--2"><div class="c2-pane__row"><p class="c2-pane__title">Research summary</p>'
        '<span class="c2-tag c2-tag--agent">%sWritten by an agent</span></div>'
        '<p class="c2-pane__meta">The quarter’s accuracy review and exit interviews, in one document</p>'
        '<div class="c2-pane__text">%s</div></div>'
        % (s('bot'), _skel([94, 88, 96, 70, 92, 84, 90, 58])))
    p3 = (
        '<div class="c2-pane c2-pane--3"><div class="c2-pane__row"><p class="c2-pane__title">Research summary</p>'
        '<span class="c2-pane__count">9 claims</span></div>'
        '<ul class="c2-claims">%s'
        '<li class="c2-claims__no"><span class="c2-claims__text">%s</span>'
        '<span class="c2-claims__why"><span class="c2-pill c2-pill--danger">Evidence disagrees</span>Exit interviews: %d of %d</span>'
        '<span class="c2-tag">Dismissed</span></li></ul></div>'
        % (''.join('<li><span class="c2-claims__ok">%s</span><span class="c2-ln" style="--w:%d%%"></span></li>'
                   % (s('check'), w) for w in [82, 70, 88, 64, 76, 90, 58, 72]), _e(claim), of, total))
    p4 = (
        '<div class="c2-pane c2-pane--4"><p class="c2-pane__title">Hand-off epic</p>'
        '<div class="c2-subtabs"><span>Overview</span><span class="is-on">Board</span><span>Notes</span></div>'
        '<div class="c2-board"><span class="c2-board__note c2-board__note--a">The AI passes a ticket over</span>'
        '<span class="c2-board__arrow">%s</span>'
        '<span class="c2-board__note c2-board__note--b">What the agent sees</span>'
        '<span class="c2-board__sketch">%s</span></div></div>'
        % (s('arrow-right'), _skel([80, 64, 72])))
    p5 = (
        '<div class="c2-pane c2-pane--5"><div class="c2-pane__row"><p class="c2-pane__title">PRD: auto-send by complexity</p>'
        '<span class="c2-pill c2-pill--success">Committed v1</span></div>'
        '<p class="c2-links"><span class="c2-chip">%sOPP-4</span><span class="c2-chip">%sSupport Team Lead</span>'
        '<span class="c2-chip">%sSolution outline</span></p>'
        '<ul class="c2-evid">'
        '<li><span class="c2-ln" style="--w:86%%"></span><span class="c2-pill c2-pill--success">Backed by evidence</span></li>'
        '<li><span class="c2-ln" style="--w:72%%"></span><span class="c2-pill c2-pill--success">Backed by evidence</span></li>'
        '<li><span class="c2-ln" style="--w:64%%"></span><span class="c2-pill c2-pill--warning">Needs support</span></li>'
        '<li><span class="c2-ln" style="--w:80%%"></span><span class="c2-pill c2-pill--success">Backed by evidence</span></li></ul></div>'
        % (s('lightbulb'), s('user'), s('rocket')))
    return ('<div class="c2-win" aria-hidden="true"><div class="c2-win__bar"><span class="c2-win__dots"><i></i><i></i><i></i></span>'
            '<span class="c2-win__crumb">Solveo</span></div>'
            '<div class="c2-win__body">%s<div class="c2-win__main">%s%s%s%s%s</div></div></div>'
            % (tree, p1, p2, p3, p4, p5))


# ================================================================================================================
# Integrations
# ================================================================================================================

CATEGORIES = [
    ('Issue trackers & delivery', ['Jira', 'Linear', 'GitHub', 'GitLab', 'Azure DevOps', 'Rally', 'Asana', 'ClickUp', 'monday.com']),
    ('PM platform import', ['Aha!', 'airfocus', 'Craft.io', 'ProdPad', 'Productboard', 'Roadmunk']),
    ('Docs & knowledge', ['Confluence', 'Google Drive', 'Notion', 'SharePoint & OneDrive']),
    ('Support & feedback', ['Canny', 'Freshdesk', 'Help Scout', 'Intercom', 'Pendo Feedback', 'ServiceNow', 'Zendesk']),
    ('Research & surveys', ['Dovetail']),
    ('Call & meeting intelligence', ['Fireflies.ai']),
    ('CRM & sales', ['HubSpot', 'Salesforce', 'Brevo']),
    ('Customer success', ['Planhat']),
    ('Product analytics', ['Amplitude', 'Mixpanel', 'PostHog']),
    ('Revenue & finance', ['ChartMogul', 'Stripe']),
    ('Communication', ['Slack']),
    ('Other apps', ['APIs', 'Webhook', 'Feedback widget']),
]


def _direction(desc):
    d = desc.lower()
    if d.startswith('two-way'):
        return 'Two-way sync', 'arrow-up-down'
    if d.startswith(('one-way', 'import', 'sync feedback from')):
        return 'Imports into Shorter Loop', 'arrow-right'
    if d.startswith('send '):
        return 'Sends out of Shorter Loop', 'arrow-up-right'
    return '', ''


def _slug(t):
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')


def _logo(rel, f, size=20, alt=''):
    return ('<img src="%s%s%s" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
            % (rel, LOGOS, f, _a(alt), size, size))


def integrations(main_el, rel, s, ic):
    top = main_el.find(cls='ip-section')
    close = _close(main_el)
    if top is None or top.find(cls='ip-hero') is None:
        return None, [], None
    hero = top.find(cls='ip-hero')
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='ip-hero__lead'))

    def logo_file(img):
        return os.path.basename(img.attrs.get('src', ''))

    paths = []
    for a in hero.find_all(cls='ip-path'):
        attrs = {k: v for k, v in a.attrs.items() if k not in ('class',)}
        go = _t(a.find(cls='ip-path__go'))
        go = re.sub(r'\s*[→]\s*$', '', go).strip()
        paths.append({'href': attrs.get('href', '#'), 'ext': 'data-w2-ext' in attrs,
                      'kicker': _t(a.find(cls='ip-path__kicker')), 'name': _t(a.find(tag='h3')),
                      'text': _t(a.find(tag='p')), 'go': go,
                      'logos': [logo_file(i) for i in a.find_all(tag='img')]})
    which = top.find(lambda n: n.attrs.get('id') == 'which')
    native = top.find(lambda n: n.attrs.get('id') == 'native')
    mcp = top.find(lambda n: n.attrs.get('id') == 'mcp')
    make = top.find(lambda n: n.attrs.get('id') == 'make')
    if len(paths) < 4 or None in (which, native, mcp, make):
        return None, [], None

    # the comparison table, read by column: one column per way in
    table = which.find(tag='table')
    cols = [_t(th) for th in table.find(tag='thead').find_all(tag='th')][1:]
    rows = []
    for tr in table.find(tag='tbody').find_all(tag='tr'):
        rows.append((_t(tr.find(tag='th')), [_t(td) for td in tr.find_all(tag='td')]))
    note = _t(which.find(cls='ip-note'))
    w_h2 = _t(which.find(tag='h2'))
    w_p = _t(which.find(cls='ip-section-head').find(tag='p'))

    def rail(sec):
        m = sec.find(cls='ip-rail__meta')
        return [x.strip() for x in (m.text_content() if m is not None else '').split('\n') if x.strip()]

    def prose(sec):
        pr = sec.find(cls='ip-prose')
        return _t(pr.find(tag='h2')), _t(pr.find(tag='p'))

    def tiles(node):
        out = []
        for tl in node.find_all(cls='ip-tile'):
            b = tl.find(tag='b')
            name = _t(b)
            desc = _t(b.parent.find(tag='span')) if b is not None else ''
            img = tl.find(tag='img')
            svg = tl.find(tag='svg')
            out.append((name, desc, logo_file(img) if img is not None else '', svg.html() if svg is not None and img is None else ''))
        return out

    ctas = close.find(cls='final-cta-buttons') if close is not None else None
    H = []

    # ---- hero: the app's "connect an app" picture, rebuilt with the real logos ----
    lands = ['Live KPIs', 'Feedback turned into opportunities', 'A synced backlog', 'The evidence Sage checks claims against']
    lanes = ''
    for i, pth in enumerate(paths[:4]):
        mark = (''.join(_logo(rel, f, 22) for f in pth['logos'][:4]) if pth['logos']
                else '<span class="c2-lane__glyph">%s</span>' % s('database'))
        lanes += ('<li class="c2-lane c2-lane--%d"><span class="c2-lane__src"><span class="c2-lane__logos">%s</span>'
                  '<span class="c2-lane__name">%s</span></span>'
                  '<span class="c2-lane__track"><span class="c2-lane__in"></span><span class="c2-lane__out"></span></span></li>'
                  % (i + 1, mark, _e(pth['name'].replace(' (Model Context Protocol)', ''))))
    got = ''.join('<li class="c2-got c2-got--%d">%s%s</li>' % (i + 1, s(ic_), _e(w)) for i, (w, ic_) in enumerate(zip(lands, ['trending-up', 'lightbulb', 'list', 'shield-check'])))
    H.append(
        '<section class="c2-hero" aria-labelledby="c2-title"><div class="c2-wrap c2-hero__grid">'
        '<div class="c2-hero__text"><h1 id="c2-title" class="c2-hero__title">%s</h1><p class="c2-hero__lede">%s</p>'
        '<div class="c2-actions">%s</div></div>'
        '<div class="c2-hero__stage"><figure class="c2-router c2-router--play" aria-label="Four ways in, one product: native '
        'integrations, MCP, Make, and the API, webhooks and CSV all bring data into your product, where it becomes live KPIs, '
        'feedback turned into opportunities, a synced backlog and evidence">'
        '<ul class="c2-lanes" aria-hidden="true">%s</ul>'
        '<div class="c2-node" aria-hidden="true"><span class="c2-node__mark">S</span><span class="c2-node__name">Your product</span></div>'
        '<ul class="c2-gots">%s</ul></figure>'
        '<p class="c2-replay-row"><button type="button" class="c2-replay" data-w2-replay="c2-router--play">%sPlay it again</button>'
        '<a class="c2-link" href="#which">Which way in fits a tool</a></p></div>'
        '</div></section>'
        % (_e(h1), _e(lede), ctas.inner_html() if ctas is not None else '', lanes, got, s('rotate-ccw')))

    # ---- pick by the source: the four ways in, one at a time ----
    anchors = ['#native', '#mcp', '#make', None]
    links = ['See the native apps', 'See what Sage and your agents do over MCP', 'See what Make covers', 'Read the API documentation']
    tabs = ''
    panels = ''
    for i, pth in enumerate(paths[:4]):
        logos = ''.join(_logo(rel, f, 18) for f in pth['logos'][:4]) or '<span class="c2-pick__glyph">%s</span>' % s('database')
        tabs += ('<button type="button" role="tab" id="c2-way-%d" aria-controls="c2-wayp-%d" aria-selected="%s" tabindex="%d" class="c2-pick__tab">'
                 '<span class="c2-pick__logos" aria-hidden="true">%s</span><span class="c2-pick__name">%s</span>'
                 '<span class="c2-pick__kicker">%s</span></button>'
                 % (i + 1, i + 1, 'true' if i == 0 else 'false', 0 if i == 0 else -1, logos, _e(cols[i] if i < len(cols) else pth['name']), _e(pth['kicker'])))
        dl = ''.join('<div class="c2-spec__row"><dt>%s</dt><dd>%s</dd></div>'
                     % (_e(label), ('<span class="c2-pill c2-pill--%s">%s</span>' % ('info' if 'Per' in vals[i] else 'neutral', _e(vals[i])))
                        if label == 'AI credits' else _e(vals[i]))
                     for label, vals in rows if i < len(vals))
        if anchors[i]:
            link = '<a class="c2-link" href="%s">%s</a>' % (anchors[i], _e(links[i]))
        else:
            link = ('<a class="c2-link" href="%s" target="_blank" rel="noopener noreferrer" data-w2-ext>%s<span class="sr-only"> (opens in a new tab)</span></a>'
                    % (_a(pth['href']), _e(links[i])))
        panels += ('<div role="tabpanel" id="c2-wayp-%d" aria-labelledby="c2-way-%d" class="c2-pick__panel"%s>'
                   '<div class="c2-pick__intro"><h3 class="c2-h3">%s</h3><p>%s</p><p class="c2-pick__go">%s</p>%s</div>'
                   '<dl class="c2-spec">%s</dl></div>'
                   % (i + 1, i + 1, '' if i == 0 else ' hidden', _e(pth['name']), _e(pth['text']), _e(pth['go']), link, dl))
    H.append(
        '<section class="c2-band c2-band--alt" id="which" aria-labelledby="c2-which"><div class="c2-wrap">'
        '<div class="c2-split c2-split--which"><div class="c2-head"><h2 id="c2-which" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>%s</div>'
        '<div class="c2-pick" data-w2-tabs data-w2-noauto data-tab="1"><div class="c2-pick__tabs" role="tablist" aria-label="Four ways to bring data in">%s</div>%s</div>'
        '<p class="c2-note">%s%s</p></div></section>'
        % (_e(w_h2), _e(w_p), _twoways(rel, s, w_p), tabs, panels, s('info'), _e(note)))

    # ---- native: the catalogue, beside the real one ----
    n_h2, n_p = prose(native)
    all_tiles = tiles(native)
    cat_of = {n: c for c, names in CATEGORIES for n in names}
    order = [c for c, _ in CATEGORIES]
    counts = {c: sum(1 for t in all_tiles if cat_of.get(t[0], 'Other apps') == c) for c in order}
    cards = ''
    rank = {n: i for i, n in enumerate(n for _c, names in CATEGORIES for n in names)}
    for name, desc, f, svg in sorted(all_tiles, key=lambda t: rank.get(t[0], 999)):
        cat = cat_of.get(name, 'Other apps')
        word, dic = _direction(desc)
        mark = _logo(rel, f, 24) if f else svg
        cards += ('<li class="c2-app" data-cat="%s" data-name="%s"><div class="c2-app__head"><span class="c2-app__mark%s" aria-hidden="true">%s</span>'
                  '<h3 class="c2-app__name">%s</h3></div><p class="c2-app__desc">%s</p>%s</li>'
                  % (_slug(cat), _a(name.lower()), '' if f else ' c2-app__mark--icon', mark, _e(name), _e(desc),
                     ('<p class="c2-app__dir">%s%s</p>' % (s(dic), _e(word))) if word else ''))
    cats = ('<li><button type="button" class="c2-cat is-on" data-cat="" aria-pressed="true"><span>All live apps</span><span class="c2-cat__n">%d</span></button></li>'
            % len(all_tiles)) + ''.join(
        '<li><button type="button" class="c2-cat" data-cat="%s" aria-pressed="false"><span>%s</span><span class="c2-cat__n">%d</span></button></li>'
        % (_slug(c), _e(c), counts[c]) for c in order if counts[c])
    meta = rail(native)
    H.append(
        '<section class="c2-band" id="native" aria-labelledby="c2-native"><div class="c2-wrap">'
        '<div class="c2-split c2-split--native"><div><h2 id="c2-native" class="c2-h2">%s</h2><p class="c2-lede">%s</p>'
        '<ul class="c2-facts-row">%s</ul></div>'
        '<figure class="c2-shotcard">%s<figcaption class="c2-cap">The integrations catalogue in the FlowDesk demo product: apps by '
        'category, each with what it syncs and a Link button. Below, the live apps, sorted the same way.</figcaption></figure></div>'
        '<div class="c2-cat-app" data-c2-catalogue>'
        '<div class="c2-cat-app__side"><label class="c2-search" for="c2-find"><span class="sr-only">Search the live apps</span>%s'
        '<input id="c2-find" type="search" placeholder="Search the live apps" autocomplete="off"></label>'
        '<ul class="c2-cats" aria-label="Categories">%s</ul></div>'
        '<div class="c2-cat-app__main"><p class="c2-cat-app__count" aria-live="polite"><output data-c2-count>%d</output> live apps</p>'
        '<ul class="c2-apps">%s</ul><p class="c2-cat-app__none" hidden>No live app matches that. Try another name, or reach it through Make.</p></div>'
        '</div></div></section>'
        % (_e(n_h2), _e(n_p), ''.join('<li>%s%s</li>' % (s('check'), _e(m)) for m in meta),
           _crop(rel, 'integrations', 'The integrations catalogue in the FlowDesk demo product: 103 apps in categories such as '
                 'issue trackers and delivery, support and feedback, and product analytics, beside the cards for Aha! and '
                 'airfocus, each with what it syncs and a Link button.', 100, 150, 900, 850)
           + _whole(rel, 'c2-whole-int', [('integrations', 'The whole integrations page in the FlowDesk demo product: tabs for '
                                           'apps, MCP, API keys and webhooks, the categories, an empty state that says no apps '
                                           'are connected yet, and the first app cards.', 'Integrations, FlowDesk demo product')]),
           s('search'), cats, len(all_tiles), cards))

    # ---- MCP: out to your systems, in from your agents ----
    m_h2, m_p = prose(mcp)
    groups = []
    for blk in mcp.find_all(cls='ip-block'):
        lab = _t(blk.find(cls='ip-group-label'))
        groups.append((lab, tiles(blk)))
    grp = ''.join('<li class="c2-mcp__grp"><span class="c2-mcp__label">%s</span><span class="c2-mcp__logos">%s</span></li>'
                  % (_e(lab), ''.join('<span class="c2-mcp__logo" title="%s">%s</span>' % (_a(n), _logo(rel, f, 22, n)) for n, _d, f, _s in ts if f))
                  for lab, ts in groups)
    sentences = [x.strip() for x in re.split(r'(?<=\.)\s+', m_p) if x.strip()]
    outw = next((x for x in sentences if x.startswith('Sage connects')), '')
    inw = next((x for x in sentences if x.startswith('Your AI agents')), '')
    rest = ' '.join(x for x in sentences if x not in (outw, inw))
    mp = paths[1]
    msent = [x.strip() for x in re.split(r'(?<=\.)\s+', mp['text']) if x.strip()]
    H.append(
        '<section class="c2-band c2-band--alt" id="mcp" aria-labelledby="c2-mcp"><div class="c2-wrap">'
        '<div class="c2-head c2-head--wide"><h2 id="c2-mcp" class="c2-h2">%s</h2><p class="c2-lede">%s</p>'
        '<ul class="c2-facts-row">%s</ul></div>'
        '<div class="c2-mcp">'
        '<div class="c2-mcp__side c2-mcp__side--out"><p class="c2-mcp__dir">%s%s</p><p class="c2-mcp__body">%s</p><ul class="c2-mcp__grps">%s</ul></div>'
        '<div class="c2-mcp__hub" aria-hidden="true"><span class="c2-mcp__arrow c2-mcp__arrow--out">%s</span>'
        '<span class="c2-node c2-node--sm"><span class="c2-node__mark">S</span><span class="c2-node__name">Shorter Loop</span></span>'
        '<span class="c2-mcp__arrow c2-mcp__arrow--in">%s</span></div>'
        '<div class="c2-mcp__side c2-mcp__side--in"><p class="c2-mcp__dir">%s%s</p>'
        '<p class="c2-mcp__body">%s</p></div></div>'
        '<figure class="c2-kpis">%s<figcaption class="c2-cap">KPIs on the home page of the FlowDesk demo product: AI deflection '
        'rate 33%% against a 45%% target, deflection accuracy 86%% and median time-to-resolution 5.6 hours, each with its trend.'
        '</figcaption></figure></div></section>'
        % (_e(m_h2), _e(rest), ''.join('<li>%s%s</li>' % (s('check'), _e(m)) for m in rail(mcp)),
           s('sparkles'), _e(outw), _e(msent[0] if msent else ''), grp, s('arrow-left'), s('arrow-left'), s('bot'), _e(inw),
           _e(' '.join(msent[1:])),
           _crop(rel, 'dashboard', 'KPI widgets in the FlowDesk demo product: AI deflection rate 33%, target 45%; deflection '
                 'accuracy 86%, target 91%; median time-to-resolution 5.6 hours, target 4 hours; each with a six-month chart.',
                 92, 625, 1480, 375)))

    # ---- Make: the long tail ----
    k_h2, k_p = prose(make)
    mk = paths[2]
    kinds = []
    mm = re.search(r':\s*(.*?)\.?$', mk['text'])
    if mm:
        kinds = [x.strip() for x in mm.group(1).split(',') if x.strip()]
    kind_icons = ['list', 'columns', 'activity', 'database']
    H.append(
        '<section class="c2-band" id="make" aria-labelledby="c2-make"><div class="c2-wrap">'
        '<div class="c2-split"><div><h2 id="c2-make" class="c2-h2">%s</h2><p class="c2-statement">%s</p>'
        '<ul class="c2-facts-row">%s</ul></div>'
        '<div class="c2-make"><div class="c2-make__hub"><span class="c2-make__logo">%s</span><span class="c2-make__fig">%s</span></div>'
        '<p class="c2-make__lede">%s</p><ul class="c2-make__kinds">%s</ul></div></div></div></section>'
        % (_e(k_h2), _e(k_p), ''.join('<li>%s%s</li>' % (s('check'), _e(m)) for m in rail(make)),
           _logo(rel, mk['logos'][0] if mk['logos'] else 'make.svg', 40, 'Make'), _e(mk['go']),
           _e(mk['text'].split(':')[0] + ':'),
           ''.join('<li>%s%s</li>' % (s(kind_icons[i % 4]), _e(k[0].upper() + k[1:])) for i, k in enumerate(kinds))))

    return ''.join(H), [], close



def _twoways(rel, s, lede):
    """The band's own example, drawn: one tool (HubSpot) reached two ways, the native sync on a schedule and MCP on a question."""
    if 'HubSpot' not in lede or 'MCP' not in lede:
        return ''
    batches = ''.join('<span class="c2-two__batch"><i></i><i></i><i></i></span>' for _ in range(4))
    return ('<figure class="c2-two" aria-label="The same tool reached two ways: HubSpot’s native feedback sync brings records in on a '
            'schedule; its MCP server lets Sage ask a specific question when a KPI or a claim needs a number.">'
            '<div class="c2-two__tool" aria-hidden="true"><span class="c2-two__logo">%s</span><span><b>HubSpot</b>'
            '<span class="c2-two__sub">The same tool, two ways in</span></span></div>'
            '<div class="c2-two__forks" aria-hidden="true"><span></span><span></span></div>'
            '<div class="c2-two__ways" aria-hidden="true">'
            '<div class="c2-two__way"><p class="c2-two__name">%sNative feedback sync</p><p class="c2-two__what">Brings records in on a schedule</p>'
            '<div class="c2-two__sched">%s</div></div>'
            '<div class="c2-two__way"><p class="c2-two__name">%sMCP server</p><p class="c2-two__what">Sage asks a specific question</p>'
            '<p class="c2-two__ask"><span class="c2-two__chip">A KPI</span><span class="c2-two__or">or</span><span class="c2-two__chip">A claim</span>'
            '%s<span class="c2-two__chip c2-two__chip--num">needs a number</span></p></div></div></figure>'
            % (_logo(rel, 'hubspot.png', 28), s('refresh-cw'), batches, s('sparkles'), s('arrow-right')))

# ================================================================================================================
# Sage
# ================================================================================================================

# the real FlowDesk answer (assets/images/app/sage-top.webp and sage.webp), word for word
ANSWER = {
    'q': 'Which roadmap items rest on assumptions that no evidence backs yet, and what should we test first?',
    'title': 'Which roadmap items rest on untested assumptions, and what to test first',
    'limits': ('Two limits on this answer.', 'The assumption-ranking step returned no data, so nothing here is ranked by a '
               'computed value-of-information score. The statement classification input wasn’t available either. The '
               'assumptions below are my own reading of the roadmap and opportunity text, checked against the documents I '
               'could retrieve. The test order is my judgement.'),
    'plan': ['Settle the deflection baseline (28% vs 33%).', 'Model CSAT at 45% deflection by complexity band.',
             'Run the category-exclusion experiment already in your workspace.', 'Refresh the evidence for EP-4.',
             'Check the cost-per-ticket link.', 'Backtest the alert threshold on historical CSAT and escalation data.'],
    'after': 'Items 1 and 2 use data you already hold, so they can start now. Item 3 is already set up as an experiment.',
    'evidence': 43,
    'follow': ['Which assumption would change our deflection plan most if it turned out to be wrong?',
               'What experiment would check whether deflection rate really tracks cost per ticket?',
               'How strong is the evidence that AI accuracy problems drove churn?'],
}
SAGE_TOP_ALT = ('A real Sage answer in the FlowDesk demo product: the question about roadmap items resting on untested '
                'assumptions, the two limits Sage states first, and a table of roadmap items, the assumption behind each, '
                'and what the evidence says.')
SAGE_END_ALT = ('The end of the same Sage answer in the FlowDesk demo product: a numbered test plan, a note that items 1 and 2 '
                'can start now, supporting evidence (43 items), three follow-up questions, and Accept, Reject, Edit and Save '
                'to product memory.')


def _answer(s):
    A = ANSWER
    plan = ''.join('<li data-c2-step><strong>%s</strong></li>' % _e(x) for x in A['plan'])
    fu = ''.join('<li><span class="c2-ans__chip">%s</span></li>' % _e(x) for x in A['follow'])
    return (
        '<div class="c2-ans" data-c2-answer>'
        '<div class="c2-ans__bar"><span class="c2-ans__crumb">FlowDesk<span aria-hidden="true">/</span>Sage</span></div>'
        '<div class="c2-ans__scroll" data-c2-scroll tabindex="0" role="region" aria-label="The answer, scrollable">'
        '<p class="c2-ans__q"><span class="c2-ans__typed" data-c2-type>%s</span></p>'
        '<div class="c2-ans__body">'
        '<p class="c2-ans__who" data-c2-step><span class="c2-ans__mark" aria-hidden="true">%s</span><strong>Sage</strong><span>3 min</span></p>'
        '<p class="c2-ans__fold" data-c2-step>%sSage thinking process <span>(8 steps, 3 min)</span></p>'
        '<p class="c2-ans__title" data-c2-step>%s</p>'
        '<p class="c2-ans__limits" data-c2-step><strong>%s</strong> %s</p>'
        '<ol class="c2-ans__plan">%s</ol>'
        '<p class="c2-ans__after" data-c2-step>%s</p>'
        '<p class="c2-ans__fold c2-ans__fold--ev" data-c2-step>%sSupporting evidence <span>(<b data-c2-count-to="%d">%d</b> items)</span></p>'
        '<div data-c2-step><p class="c2-ans__nv">Not verified this time</p><ul class="c2-ans__fu">%s</ul></div>'
        '<p class="c2-ans__fb" data-c2-step><span>Was this helpful?</span><span>%sAccept</span><span>%sReject</span>'
        '<span>%sEdit</span><span>Save to product memory</span></p>'
        '</div></div></div>'
        % (_e(A['q']), s('eye'), s('chevron-right'), _e(A['title']), _e(A['limits'][0]), _e(A['limits'][1]), plan,
           _e(A['after']), s('chevron-right'), A['evidence'], A['evidence'], fu, s('check'), s('x'), s('pencil')))


def sage(main_el, rel, s, ic):
    secs = _sections(main_el)
    close = _close(main_el)
    body = [x for x in secs if x is not close]
    if len(body) < 9 or main_el.find(cls='dw-sage') is None:
        return None, [], None
    hero, chain, general, reach, demo, ideas, five, built, story = body[:9]

    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='page-hero__lead'))
    ctas = hero.find(cls='page-hero__ctas')
    note = _t(hero.find(cls='page-hero__note'))
    H = []
    H.append(
        '<section class="c2-hero" aria-labelledby="c2-title"><div class="c2-wrap c2-hero__grid">'
        '<div class="c2-hero__text"><h1 id="c2-title" class="c2-hero__title">%s</h1><p class="c2-hero__lede">%s</p>'
        '<div class="c2-actions">%s</div><p class="c2-hero__note">%s</p></div>'
        '<div class="c2-hero__stage"><figure class="c2-hero__fig" aria-label="A real Sage answer in the FlowDesk demo product, '
        'replayed: the question, the two limits Sage states first, a six-step test plan, 43 pieces of supporting evidence '
        'and three follow-up questions">%s</figure>'
        '<p class="c2-replay-row"><button type="button" class="c2-replay" data-c2-replay>%sPlay it again</button>'
        '<a class="c2-link" href="#c2-demo">Pick a question yourself</a></p></div>'
        '</div></section>'
        % (_e(h1), _e(lede), ctas.inner_html() if ctas is not None else '', _e(note), _answer(s), s('rotate-ccw')))

    # ---- the chain: five questions, five tools, five teams ----
    c_h2 = _h2(chain)
    c_lede = _lede(chain)
    panel = chain.find(cls='lb-richtext')
    tool_logo = {'Salesforce': ['salesforce.png'], 'Amplitude': ['amplitude.svg'], 'Zendesk and Intercom': ['zendesk.png', 'intercom.png'],
                 'Salesforce again': ['salesforce.png']}
    steps = ''
    hand_logos = ''
    for i, art in enumerate(chain.find_all(cls='lb-card-trail__step')):
        kick = art.find(cls='lb-card-trail__kicker')
        spans = [_t(x) for x in kick.find_all(tag='span')] if kick is not None else []
        who = spans[-1] if spans else ''
        tool, _sep, team = who.partition(' · ')
        logos = tool_logo.get(tool)
        mark = (''.join(_logo(rel, f, 20) for f in logos) if logos else '<span class="c2-relay__glyph">%s</span>' % s('roadmap'))
        if tool != 'Salesforce again':
            hand_logos += '<span class="c2-byhand__logo">%s</span>' % mark
        steps += ('<li class="c2-relay__step"><div class="c2-relay__who"><span class="c2-relay__logos" aria-hidden="true">%s</span>'
                  '<span class="c2-relay__tool">%s</span><span class="c2-relay__team">%s</span></div>'
                  '<h3 class="c2-h3">%s</h3><p>%s</p></li>'
                  % (mark, _e(tool), _e(team), _e(_t(art.find(tag='h3'))), _e(_t(art.find_all(tag='p')[-1]))))
    H.append(
        '<section class="c2-band c2-band--alt" aria-labelledby="c2-chain"><div class="c2-wrap">'
        '<div class="c2-split c2-split--chain"><div class="c2-head"><h2 id="c2-chain" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<aside class="c2-byhand" aria-label="Done by hand"><span class="c2-byhand__logos" aria-hidden="true">%s</span>'
        '<p class="c2-byhand__text">%s</p></aside></div>'
        '<ol class="c2-relay">%s</ol></div></section>'
        % (_e(c_h2), _e(' '.join(c_lede)), hand_logos, _e(_t(panel)), steps))

    # ---- general AI answers with confidence ----
    g_items = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in general.find_all(cls='lb-list__item')]
    gl = ''.join('<li class="c2-flaw"><span class="c2-flaw__x" aria-hidden="true">%s</span><div><p class="c2-flaw__t">%s</p><p>%s</p></div></li>'
                 % (s('x'), _e(t), _e(d)) for t, d in g_items)
    H.append(
        '<section class="c2-band" aria-labelledby="c2-general"><div class="c2-wrap">'
        '<div class="c2-split c2-split--top"><div><h2 id="c2-general" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<ul class="c2-flaws">%s</ul></div></div></section>'
        % (_e(_h2(general)), _e(' '.join(_lede(general))), gl))

    # ---- reach and discipline: where people, general AI and the useful assistant sit ----
    rl = _lede(reach)
    H.append(
        '<section class="c2-band c2-band--alt" aria-labelledby="c2-reach"><div class="c2-wrap">'
        '<div class="c2-split"><div><h2 id="c2-reach" class="c2-h2">%s</h2><p class="c2-lede">%s</p><p class="c2-lede">%s</p>'
        '<p class="c2-statement">%s</p></div>'
        '<figure class="c2-quad" aria-label="Reach against discipline: people are careful but slow, general AI is fast but '
        'unaccountable, the useful assistant does both">'
        '<p class="c2-quad__y" aria-hidden="true">%sDiscipline: knows what it read, and what it didn’t</p>'
        '<div class="c2-quad__plot">'
        '<span class="c2-quad__pt c2-quad__pt--people"><b>People</b>Careful but slow</span>'
        '<span class="c2-quad__pt c2-quad__pt--ai"><b>General AI</b>Fast but unaccountable</span>'
        '<span class="c2-quad__pt c2-quad__pt--sage"><b>The useful assistant</b>Does both</span>'
        '</div>'
        '<figcaption class="c2-quad__x">Reach: reads everything your team knows%s</figcaption>'
        '</figure></div></div></section>'
        % (_e(_h2(reach)), _e(rl[0] if rl else ''), _e(rl[1] if len(rl) > 1 else ''), _e(rl[2] if len(rl) > 2 else ''),
           s('arrow-up'), s('arrow-right')))

    # ---- most ideas don't work ----
    first = ''.join(H)
    H = []
    costs = [_t(li) for li in ideas.find_all(cls='lb-list__item')]
    # the page's two research figures, each with its source (Microsoft, Booking.com)
    stats = ''.join(
        '<div class="c2-stat"><dt class="c2-stat__value">%s</dt><dd class="c2-stat__label">%s</dd>'
        '<dd class="c2-stat__source">%s</dd></div>'
        % (_e(_t(st.find(cls='lb-stat__value'))), _e(_t(st.find(cls='lb-stat__label'))), _e(_t(st.find(cls='lb-stat__source'))))
        for st in ideas.find_all(cls='lb-stat') if st.find(cls='lb-stat__value') is not None)
    H.append(
        '<section class="c2-band c2-band--alt" aria-labelledby="c2-ideas"><div class="c2-wrap">'
        '<div class="c2-split c2-split--top"><div><h2 id="c2-ideas" class="c2-h2">%s</h2><p class="c2-lede">%s</p>%s</div>'
        '<ul class="c2-costs">%s</ul></div></div></section>'
        % (_e(_h2(ideas)), _e(' '.join(_lede(ideas))), '<dl class="c2-stats">%s</dl>' % stats if stats else '',
           ''.join('<li>%s</li>' % _e(c) for c in costs)))

    # ---- five things: tabs that pan across the real answer ----
    f_lede = _lede(five)
    cards = [(_t(c.find(tag='h3')), _t(c.find_all(tag='p')[-1])) for c in five.find_all(cls='lb-card')]
    gate = main_el.find(cls='dw-sage__ta-row')
    g_title = _t(gate.find(cls='dw-sage__ta-title')) if gate is not None else ''
    g_reason = _t(gate.find(cls='dw-sage__ta-reason')) if gate is not None else ''
    g_btns = [_t(b) for b in gate.find_all(cls='dw-sage__ta-btn')] if gate is not None else []
    shows = ['In the FlowDesk answer: one table holds the roadmap items, the assumption behind each and what the evidence says, '
             'drawn from the roadmap, the August digest, a KPI record and customer interviews.',
             'In the FlowDesk answer: the plan says which tests can start now with data the team already holds, and which one is '
             'already set up as an experiment.',
             'In the demo below: before Sage reads a new source, it asks, and says why it wants the data.',
             'In the FlowDesk answer: before anything else, Sage says what it could not use and that the test order is its own judgement.',
             'In the FlowDesk answer: the evidence column says where a study contradicts the roadmap’s own assumption.']
    tabs = ''.join(
        '<button type="button" role="tab" id="c2-five-%d" aria-controls="c2-fivep-%d" aria-selected="%s" tabindex="%d" class="c2-steps__tab">'
        '<span class="c2-steps__n" aria-hidden="true">%d</span><span>%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(h)) for i, (h, _p) in enumerate(cards, 1))
    panels = ''.join(
        '<div role="tabpanel" id="c2-fivep-%d" aria-labelledby="c2-five-%d" class="c2-steps__panel"%s><h3 class="c2-h3">%s</h3><p>%s</p>'
        '<p class="c2-steps__shows">%s</p></div>'
        % (i, i, '' if i == 1 else ' hidden', _e(h), _e(p), _e(shows[i - 1] if i - 1 < len(shows) else ''))
        for i, (h, p) in enumerate(cards, 1))
    ask = ('<div class="c2-pan__ask"><div class="c2-gate"><p class="c2-gate__title">%s%s</p><p class="c2-gate__why">%s</p>'
           '<p class="c2-gate__btns">%s</p></div></div>'
           % (s('lock'), _e(g_title), _e(g_reason),
              ''.join('<span class="c2-gate__btn%s">%s</span>' % (' c2-gate__btn--quiet' if 'Don' in b else '', _e(b)) for b in g_btns)))
    H.append(
        '<section class="c2-band" aria-labelledby="c2-five"><div class="c2-wrap">'
        '<div class="c2-head c2-head--wide"><h2 id="c2-five" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<div class="c2-five" data-w2-tabs data-tab="1">'
        '<div class="c2-five__side"><div class="c2-steps" role="tablist" aria-label="Five things an assistant needs to do">%s</div>%s</div>'
        '<div class="c2-five__stage"><div class="c2-pan">'
        '<div class="c2-pan__shot c2-pan__shot--top">%s</div><div class="c2-pan__shot c2-pan__shot--end">%s</div>%s</div>%s</div>'
        '</div></div></section>'
        % (_e(_h2(five)), _e(' '.join(f_lede)), tabs, panels,
           _pair(rel, 'sage-top', SAGE_TOP_ALT, 'c2-pan__img'), _pair(rel, 'sage', SAGE_END_ALT, 'c2-pan__img'), ask,
           _whole(rel, 'c2-whole-sage', [('sage-top', SAGE_TOP_ALT, 'The top of the answer, FlowDesk demo product'),
                                         ('sage', SAGE_END_ALT, 'The end of the answer, FlowDesk demo product')],
                  'See both whole screens')))

    # ---- the demo, as it was (a script drives it) ----
    demo.attrs['id'] = demo.attrs.get('id') or 'c2-demo'
    H_demo = demo

    # ---- built on your evidence, with the questions people ask ----
    b_feats = [(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in built.find_all(cls='lb-feature-list__item')]
    acc = built.find(cls='lb-accordion')
    figs = ''
    for h, p in b_feats:
        nums = re.findall(r'([\d,]+\+)\s+(native integrations|through MCP|through Make)', p)
        if nums:
            figs = ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(w[0].upper() + w[1:]), _e(n)) for n, w in nums)
    b_icons = ['link', 'database', 'eye', 'bot']
    feats = ''.join('<li class="c2-idx__item"><span class="c2-idx__icon" aria-hidden="true">%s</span><h3 class="c2-h3">%s</h3><p>%s</p></li>'
                    % (s(b_icons[i % 4]), _e(h), _e(p)) for i, (h, p) in enumerate(b_feats))
    built_html = (
        '<section class="c2-band c2-band--alt" aria-labelledby="c2-built"><div class="c2-wrap">'
        '<div class="c2-split c2-split--builthead"><div class="c2-head"><h2 id="c2-built" class="c2-h2">%s</h2><p class="c2-lede">%s</p></div>'
        '<dl class="c2-figs">%s</dl></div>'
        '<div class="c2-split c2-split--top c2-split--built"><div><ul class="c2-idx">%s</ul></div>'
        '<div class="c2-built__faq" data-c2-faq></div></div></div></section>'
        % (_e(_h2(built)), _e(' '.join(_lede(built))), figs, feats))

    # ---- the answer was already in their CRM: link the evidence and watch the label change ----
    rows = [(_t(a.find(tag='h3')), _t(a.find(tag='p')), _t(a.find(cls='lb-evidence-chip')), _t(a.find(cls='lb-evidence-row__label')))
            for a in story.find_all(cls='lb-evidence-row')]
    st_l = _lede(story)
    story_html = ''
    if len(rows) >= 3:
        before, ev, after = rows[:3]
        m = re.search(r'(\d+) of (\d+)', ev[0])
        k, n = (int(m.group(1)), int(m.group(2))) if m else (5, 19)
        deals = ''.join('<span class="%s"></span>' % ('is-on' if i < k else '') for i in range(n))
        story_html = (
            '<section class="c2-band" aria-labelledby="c2-story"><div class="c2-wrap">'
            '<div class="c2-split"><div><h2 id="c2-story" class="c2-h2">%s</h2>%s</div>'
            '<article class="c2-claim"><p class="c2-claim__kind">%sClaim, stated by sales<span class="c2-claim__src">%s</span></p>'
            '<p class="c2-claim__title">%s</p>'
            '<p class="c2-claim__state"><span class="c2-claim__was"><span class="c2-pill c2-pill--warning">%s</span><span>%s</span></span>'
            '<span class="c2-claim__now"><span class="c2-pill c2-pill--success">%s</span><span>%s</span></span></p>'
            '<div class="c2-claim__ev" id="c2-claim-ev" hidden><p class="c2-claim__evk">%s%s<span class="c2-claim__src">%s</span></p><p class="c2-claim__evt">%s</p>'
            '<p class="c2-claim__evs">%s</p><div class="c2-deals" role="img" aria-label="%d of %d enterprise deals">%s</div></div>'
            '<button type="button" class="c2-replay c2-claim__btn" data-w2-disclosure aria-expanded="false" aria-controls="c2-claim-ev">'
            '<span class="c2-more__open">%sLink the CRM export</span><span class="c2-more__close">%sUnlink it</span></button>'
            '</article></div></div></section>'
            % (_e(_h2(story)), ''.join('<p class="c2-lede">%s</p>' % _e(x) for x in st_l),
               s('message-square'), _e(before[3]), _e(before[0]), _e(before[2]), _e(before[1]), _e(after[2]),
               '%s <span class="c2-claim__after">(%s)</span>' % (_e(after[1]), _e(after[3])) if after[3] else _e(after[1]),
               s('paperclip'), _e(ev[2]), _e(ev[3]), _e(ev[0]), _e(ev[1]), k, n, deals, s('link'), s('x')))

    return first, [H_demo, ('RAW', ''.join(H)), ('BUILT', built_html, acc), ('RAW', story_html)], close


