"""Compare pages, laid out again (2026-12-13): the hub, "Ask an AI", and the five "alternative" pages.

These are decision pages, so every idea here helps a buyer decide. Each comparison page already marks its own
claims (check it yourself, our number, our opinion, where we lose); the hero turns those marks into a ledger you
can open, so "where we lose" is the first thing you can read. Then each page has one idea of its own:
Productboard traces one feature back and forward through both models; Jira Product Discovery tries to link a story
as its epic's parent; Aha! shows what the import token carries and what you rebuild; Asana marks a piece of work
done and lets you see the bet was not proven; Claude is a bill of materials you tick. The hub lights the centre of
each tool's model on one chain and plots the break-even points its own cards quote; "Ask an AI" keeps its live form
and sets the answers as a conversation. The Shorter Loop side is always the FlowDesk demo product: full windows
from assets/images/app and sharp detail crops in assets/images/app/detail/compare-*.

Every word is the page's own (read from the built DOM); the calculators (cmp-calc), the quiz (cmp-quiz) and the
"Ask an AI" form (compare-form) are moved as they are, since scripts drive them.
"""
import os
import re
from html import escape

from .. import demo
from .. import dom
from .. import icons as I

APP = 'assets/images/app/'
DETAIL = 'assets/images/app/detail/'
LOGOS = 'assets/images/logos/integrations/'

KINDS = [('fact', 'Check it yourself', 'check-circle'), ('ours', 'Our number', 'scale'),
         ('view', 'Our opinion', 'message-square'), ('lose', 'Where we lose', 'alert-triangle')]
KIND = {k: (n, i) for k, n, i in KINDS}
KIND_LABEL = {}

COMPETITORS = {
    'productboard-alternative': ('Productboard', 'productboard.png'),
    'aha-alternative': ('Aha!', 'aha.png'),
    'jira-product-discovery-alternative': ('Jira Product Discovery', 'jira.svg'),
    'asana-alternative': ('Asana', 'asana.svg'),
    'claude-shorter-loop-alternative': ('Claude', None),
}


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _inner(n):
    if n is None:
        return ''
    h = n.inner_html().strip()
    h = re.sub(r'(<br\s*/?>\s*)+$', '', h)
    return h.replace(' class="cmp-link"', ' class="cx-link"')


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def _demo_link(text='the FlowDesk demo'):
    return '<a class="cx-link" href="%s" target="_blank" rel="noopener">%s</a>' % (_a(demo.url('customer-support')), _e(text))


# ------------------------------------------------------------------------------------------------ pictures

def _pair(src_light, src_dark, alt, w, h, cls, eager=False):
    load = 'eager" fetchpriority="high' if eager else 'lazy'
    img = '<img class="%s %s" src="%s" alt="%s" width="%d" height="%d" loading="%s" decoding="async">'
    return (img % (cls, 'w2-shot--light', src_light, _a(alt), w, h, load)
            + img % (cls, 'w2-shot--dark', src_dark, '', w, h, load))


def _win(rel, name, label, alt, cls='', eager=False):
    """A full app window (2880 x 1800 capture) with a title bar."""
    return ('<figure class="cx-win %s"><figcaption class="cx-win__bar"><span class="cx-win__dots" aria-hidden="true">'
            '<span></span><span></span><span></span></span><span class="cx-win__label">%s</span></figcaption>'
            '<div class="cx-win__frame">%s</div></figure>'
            % (cls, _e(label), _pair(rel + APP + name + '.webp', rel + APP + name + '-dark.webp', alt, 1440, 900,
                                     'cx-win__img', eager)))


# detail crops cut at native resolution (tools: scratch/compare/crop.py); sizes are the files' pixels
CROPS = {'opp-titles': (1036, 508), 'kpi': (828, 512), 'tree-chain': (1264, 1196), 'version-head': (1956, 648),
         'version-activity': (678, 592), 'assume-first': (1364, 376), 'sage-table': (1448, 1088),
         'backlog-rows': (1588, 512), 'roadmap-now': (1196, 260)}


def _crop(rel, key, alt, cls='', eager=False):
    w, h = CROPS[key]
    return ('<div class="cx-crop cx-crop--%s %s">%s</div>'
            % (key, cls, _pair(rel + DETAIL + 'compare-' + key + '.webp', rel + DETAIL + 'compare-' + key + '-dark.webp',
                               alt, w // 2, h // 2, 'cx-crop__img', eager)))


def _crumb(rel, here, parent=('Compare', 'compare/index.html')):
    return ('<nav class="pg-crumb" aria-label="Breadcrumb"><a href="%s%s">%s</a><span aria-hidden="true">/</span>'
            '<span aria-current="page">%s</span></nav>' % (rel, parent[1], _e(parent[0]), _e(here)))


# ------------------------------------------------------------------------------------------------ dispatch

def build(main_el, page):
    p = page.strip('/')
    if main_el.find(cls='cx-hero') is not None:
        return None
    rel = '../' * len([x for x in p.split('/') if x])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)  # noqa: E731
    if p == 'compare':
        H = hub(main_el, rel, s)
    elif p == 'shorter-loop-alternatives':
        H = alternatives(main_el, rel, s)
    elif p in COMPETITORS:
        H = competitor(main_el, p, rel, s)
    else:
        return False
    if H is None:
        return False
    close = main_el.find(cls='pg-close')
    keep = H.pop('keep', [])
    html = H['html'] + '<script src="%sassets/js/pages/compare.js" defer></script>' % rel
    for _slot, n in keep:
        n.remove()
    if close is not None:
        close.remove()
    main_el.children = []
    nodes = dom.raw(html)
    for n in nodes:
        main_el.append(n)
    # move the script-driven widgets into their slots, as they are
    for slot_id, node in keep:
        slot = main_el.find(lambda x: not x.is_text and x.attrs.get('data-cx-slot') == slot_id)
        if slot is not None:
            slot.append(node)
    if close is not None:
        main_el.append(close)
    main_el.add_class('cx')
    return True


# ------------------------------------------------------------------------------------------------ shared parts

def _marks(sec):
    out = []
    for m in sec.find_all(cls='cmp-mark'):
        kind = next((k for k, _n, _i in KINDS if m.has_class('cmp-mark--' + k)), 'view')
        ps = [p for p in m.find_all(tag='p')]
        html = ' '.join(_inner(p) for p in ps if _t(p))
        if html:
            out.append((kind, html, ' '.join(_t(p) for p in ps)))
    return out


def _marks_html(marks, s):
    if not marks:
        return ''
    return ('<aside class="cx-marks" aria-label="How far to trust this section">%s</aside>'
            % ''.join('<div class="cx-mark cx-mark--%s"><p class="cx-mark__kind">%s%s</p><p class="cx-mark__text">%s</p></div>'
                      % (k, s(KIND[k][1]), _e(KIND[k][0]), h) for k, h, _t2 in marks))


def _body_nodes(sec):
    b = sec.find(cls='cmp-claim__body')
    return [c for c in b.children if not c.is_text and c.tag != 'h2'] if b is not None else []


def _prose(nodes):
    out = []
    for n in nodes:
        if n.tag == 'p':
            if _t(n):
                out.append('<p class="cx-p">%s</p>' % _inner(n))
        elif n.tag == 'h3':
            if _t(n):
                out.append('<h3 class="cx-h3">%s</h3>' % _inner(n))
        elif n.tag == 'ul':
            out.append('<ul class="cx-ul">%s</ul>' % ''.join('<li>%s</li>' % _inner(li) for li in n.find_all(tag='li')))
    return ''.join(out)


def _band(i, h2, lede='', feature='', prose='', marks='', alt=False, cls='', extra='', aside=''):
    """A section. With no full-width feature, the heading and the text share a row with what sits beside them
    (an aside built from the section's own words, or its trust marks), so the right half is never left empty."""
    head = '<div class="cx-head"><h2 id="cx-h%d" class="cx-h2">%s</h2>%s</div>' % (i, _e(h2), lede)
    if aside or (not feature and marks):
        side = aside or marks
        main = head + ('<div class="cx-prose">%s</div>' % prose if prose else '') + (marks if aside and marks else '')
        body = ('<div class="cx-split cx-split--%s"><div class="cx-split__main">%s</div><div class="cx-split__side">%s</div></div>%s'
                % ('aside' if aside else 'trust', main, side, feature))
    else:
        if feature and lede:
            # a heading over a full-width picture: the title on the left, its lede on the right
            head = head.replace('<div class="cx-head">', '<div class="cx-head cx-head--split">', 1)
        body = head + feature + (('<div class="cx-grid%s"><div class="cx-prose">%s</div>%s</div>'
                                  % ('' if marks else ' cx-grid--solo', prose, marks)) if (prose or marks) else '')
    return ('<section class="cx-band%s %s" id="cx-s%d" aria-labelledby="cx-h%d"><div class="cx-wrap">%s%s</div></section>'
            % (' cx-band--alt' if alt else '', cls, i, i, body, extra))


def _lede(html):
    return '<p class="cx-lede">%s</p>' % html if html else ''


def _ledger(sections, marks_by_sec, intro, s):
    counts = {k: 0 for k, _n, _i in KINDS}
    rows = {k: [] for k, _n, _i in KINDS}
    for i, (sec_title, marks) in enumerate(zip(sections, marks_by_sec)):
        for k, _h, text in marks:
            counts[k] += 1
            rows[k].append('<li><a class="cx-ledger__item" href="#cx-s%d"><span class="cx-ledger__sec">%s</span>'
                           '<span class="cx-ledger__text">%s</span></a></li>' % (i, _e(sec_title), _e(text)))
    first = 'lose' if counts['lose'] else next(k for k, _n, _i in KINDS if counts[k])
    order = [k for k, _n, _i in KINDS if counts[k]]
    tabs = ''.join(
        '<button type="button" role="tab" id="cx-lt-%s" aria-controls="cx-lp-%s" aria-selected="%s" tabindex="%d" '
        'class="cx-ledger__tab cx-ledger__tab--%s" data-cx-kind="%s"><span class="cx-ledger__icon" aria-hidden="true">%s</span>'
        '<span class="cx-ledger__name">%s</span><span class="cx-ledger__n">%d</span></button>'
        % (k, k, 'true' if k == first else 'false', 0 if k == first else -1, k, k, s(KIND[k][1]), _e(KIND_LABEL.get(k, KIND[k][0])), counts[k])
        for k in order)
    panels = ''.join(
        '<div role="tabpanel" id="cx-lp-%s" aria-labelledby="cx-lt-%s" class="cx-ledger__panel"%s><ol class="cx-ledger__list">%s</ol></div>'
        % (k, k, '' if k == first else ' hidden', ''.join(rows[k])) for k in order)
    return ('<div class="cx-ledger" data-w2-tabs data-w2-noauto data-tab="%d">'
            '<p class="cx-ledger__intro">%s</p>'
            '<div class="cx-ledger__tabs" role="tablist" aria-label="The marks on this page">%s</div>%s</div>'
            % (order.index(first) + 1, intro, tabs, panels))


def _concede(sec, s):
    """'What X does better than us': each strong lead (or h3) and its text, as a list of concessions."""
    items, intro = [], []
    nodes = _body_nodes(sec)
    k = 0
    while k < len(nodes):
        n = nodes[k]
        if n.tag == 'h3':
            body = _inner(nodes[k + 1]) if k + 1 < len(nodes) and nodes[k + 1].tag == 'p' else ''
            items.append((_t(n), body))
            k += 2
            continue
        st = n.find(tag='strong') if n.tag == 'p' else None
        if st is not None and _t(n).startswith(_t(st)):
            rest = _inner(n)
            rest = re.sub(r'^\s*<strong>.*?</strong>\s*', '', rest, count=1, flags=re.S)
            items.append((_t(st).rstrip('.'), rest))
        elif n.tag == 'p' and _t(n):
            intro.append(_inner(n))
        k += 1
    lis = ''.join('<li class="cx-concede__item"><span class="cx-concede__icon" aria-hidden="true">%s</span>'
                  '<h3 class="cx-h3">%s</h3><p>%s</p></li>' % (s('alert-triangle'), _e(a), b) for a, b in items)
    return intro, '<ul class="cx-concede">%s</ul>' % lis


def _switch(sec, name, s):
    cols = sec.find(cls='cmp-split')
    if cols is None:
        return ''
    out = []
    for j, col in enumerate([c for c in cols.children if not c.is_text]):
        h3 = _t(col.find(tag='h3'))
        lis = [li for li in col.find_all(tag='li')]
        kind = 'no' if col.has_class('cmp-split__no') else 'yes'
        boxes = ''.join('<li><label class="cx-switch__item"><input type="checkbox" data-cx-tick="%s">'
                        '<span class="cx-switch__box" aria-hidden="true">%s</span><span>%s</span></label></li>'
                        % (kind, s('check'), _inner(li)) for li in lis)
        out.append('<div class="cx-switch__col cx-switch__col--%s" role="group" aria-labelledby="cx-sw-%d">'
                   '<h3 class="cx-h3" id="cx-sw-%d">%s</h3><ul class="cx-switch__list">%s</ul></div>' % (kind, j, j, _e(h3), boxes))
    n_yes = len(cols.find_all(lambda x: not x.is_text and x.tag == 'li' and not any(a.has_class('cmp-split__no') for a in x.ancestors())))
    n_no = len(cols.find(cls='cmp-split__no').find_all(tag='li')) if cols.find(cls='cmp-split__no') is not None else 0
    return ('<div class="cx-switch" data-cx-switch><p class="cx-switch__how">Tick what is true for your team.</p>'
            '<div class="cx-switch__cols">%s</div>'
            '<p class="cx-switch__tally" aria-live="polite"><span><output data-cx-count="yes">0</output> of %d reasons to switch</span>'
            '<span><output data-cx-count="no">0</output> of %d reasons to stay with %s</span></p></div>'
            % (''.join(out), n_yes, n_no, _e(name)))


def _calc_frame(slot):
    return '<div class="cx-calc" data-cx-slot="%s"></div>' % slot


def _close_ctas(main_el):
    c = main_el.find(cls='pg-close')
    a = c.find(lambda x: not x.is_text and x.tag == 'a' and 'app.shorterloop.com/register' in x.attrs.get('href', '')) if c else None
    return re.sub(r'<svg.*?</svg>', '', a.html(), flags=re.S) if a is not None else ''


def _hero(rel, crumb_name, h1, lede_html, stage, ctas='', note='', cls=''):
    return ('<section class="cx-hero %s" aria-labelledby="cx-title"><div class="cx-wrap cx-hero__grid">'
            '<div class="cx-hero__text">%s<h1 id="cx-title" class="cx-hero__title">%s</h1>'
            '<div class="cx-hero__lede">%s</div>%s%s</div>'
            '<div class="cx-hero__stage">%s</div></div></section>'
            % (cls, _crumb(rel, crumb_name), _e(h1), lede_html,
               ('<div class="cx-actions">%s</div>' % ctas) if ctas else '',
               ('<p class="cx-hero__note">%s</p>' % _e(note)) if note else '', stage))


# ------------------------------------------------------------------------------------------------ competitor pages

def competitor(main_el, p, rel, s):
    hero = main_el.find(cls='cmp-hero')
    secs = [x for x in main_el.find_all(tag='section') if x.has_class('cmp-claim')]
    if hero is None or not secs:
        return None
    name, logo = COMPETITORS[p]
    h1 = _t(hero.find(tag='h1'))
    lede = re.sub(r'\s*<br\s*/?>\s*', ' ', _inner(hero.find(cls='cmp-standfirst'))).replace(' <strong>', '<strong>')
    intro = _t(hero.find(cls='cmp-legend__intro'))
    verified = _t(hero.find(cls='cmp-verified'))
    titles = [_t(x.find(tag='h2')) for x in secs]
    for it in hero.find_all(cls='cmp-legend__item'):
        k = next((k for k, _n, _i in KINDS if it.has_class('cmp-legend__item--' + k)), None)
        if k and _t(it):
            KIND_LABEL[k] = _t(it)
    marks = [_marks(x) for x in secs]
    ledger = _ledger(titles, marks, _e(intro), s)
    vs = ''
    if logo:
        vs = ('<p class="cx-vs"><span class="cx-vs__logo"><img src="%s%s%s" alt="" width="20" height="20" decoding="async"></span>'
              '<span>%s</span><span class="cx-vs__x" aria-hidden="true">/</span><span>Shorter Loop</span></p>'
              % (rel, LOGOS, logo, _e(name)))
    else:
        vs = ('<p class="cx-vs"><span class="cx-vs__logo cx-vs__logo--icon" aria-hidden="true">%s</span><span>%s</span>'
              '<span class="cx-vs__x" aria-hidden="true">+</span><span>Shorter Loop</span></p>' % (s('sparkles'), _e(name)))
    stage = vs + ledger
    ctas = _close_ctas(main_el)
    H = [_hero(rel, name if name != 'Claude' else 'Claude and Shorter Loop', h1, lede, stage, ctas, verified)]
    H.append(_toc(p) + _glance(p, name, logo, rel, s))
    keep = []
    fn = {'productboard-alternative': _productboard, 'aha-alternative': _aha,
          'jira-product-discovery-alternative': _jira, 'asana-alternative': _asana,
          'claude-shorter-loop-alternative': _claude}[p]
    body = fn(secs, marks, rel, s, keep, name)
    H.append(body)
    return {'html': ''.join(H), 'keep': keep}


def _generic(i, sec, marks, s, alt=False, feature='', lede_n=1, cls=''):
    nodes = _body_nodes(sec)
    led = ''.join(_lede(_inner(n)) for n in nodes[:lede_n] if n.tag == 'p')
    rest = nodes[lede_n:] if led else nodes
    return _band(i, _t(sec.find(tag='h2')), led, feature, _prose(rest), _marks_html(marks[i], s), alt, cls)


def _concede_band(i, sec, marks, s, alt=False):
    intro, lst = _concede(sec, s)
    return _band(i, _t(sec.find(tag='h2')), ''.join(_lede(x) for x in intro), lst, '', _marks_html(marks[i], s), alt,
                 'cx-band--concede')


def _switch_band(i, sec, marks, s, name, alt=False):
    return _band(i, _t(sec.find(tag='h2')), '', _switch(sec, name, s), '', _marks_html(marks[i], s), alt, 'cx-band--switch')


def _calc_band(i, sec, marks, s, keep, alt=False, lede_n=1):
    calc = sec.find(cls='cmp-calc')
    if calc is not None:
        keep.append(('calc', calc))
        calc.remove()
    nodes = _body_nodes(sec)
    led = ''.join(_lede(_inner(n)) for n in nodes[:lede_n] if n.tag == 'p')
    prose = _prose(nodes[lede_n:])
    # the heading and the words in the left column, the calculator beside them from the top
    return _band(i, _t(sec.find(tag='h2')), led, '', prose, _marks_html(marks[i], s), alt, 'cx-band--calc',
                 aside=_calc_frame('calc') if calc is not None else '')


def _figures(pairs):
    return '<dl class="cx-figs">%s</dl>' % ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(a), _e(b)) for a, b in pairs)


def _promises(text, s):
    """'Export whenever, deleted on request, never used to train models, no export paywall.' as four kept promises."""
    parts = [x.strip().rstrip('.') for x in re.split(r'[.,]\s+', text.strip()) if x.strip()]
    return '<ul class="cx-promises">%s</ul>' % ''.join('<li>%s<span>%s</span></li>' % (s('shield-check'), _e(x[0].upper() + x[1:]))
                                                     for x in parts if x)


# ---- at a glance: every row restates a claim the page makes further down, and links to it ----
# (topic, them, us, edge, section index); edge: them | us | depends | both

PRICE_US = '<strong>$500</strong> a product a month, billed yearly. Unlimited people.'
NO_SOC2 = 'Not SOC 2 certified today. SSO, EU data residency in Frankfurt and a signed DPA as standard.'

GLANCE = {
    'productboard-alternative': [
        ('Built around', 'The insight: capture it, tag it, link it to a feature, prioritise it.',
         'The opportunity: the problem, the outcome, the riskiest assumption, and whether the number moved.', 'depends', 1),
        ('After release', 'The loop closes at release. Whether the number moved happens somewhere else.',
         'Objective, roadmap item and metric are linked in the data, so you can see whether the work moved the number.', 'us', 2),
        ('Pricing model', 'Per maker. Viewers are free.', PRICE_US, 'depends', 4),
        ('Cost at 12 contributors', 'About <strong>$8,496</strong> a year.',
         '<strong>$6,000</strong> a year. Break-even is at 9 contributors.', 'us', 4),
        ('Security reviews', 'Holds certifications we don’t yet, SOC 2 among them.', NO_SOC2, 'them', 3),
        ('Connectors', 'More native connectors.', 'Fewer, but two-way and field-mapped. Zapier beyond them, and shallower there.', 'them', 3),
        ('Track record', 'Founded 2014. More reviews, case studies and people who have used it.', 'Fewer of each.', 'them', 3),
        ('Moving over', 'Stays behind: which evidence justified which feature, and the prioritisation scores.',
         'Paste a token: features, companies, users and notes arrive in minutes. About five days for a ten-person team to be running.',
         'depends', 5),
    ],
    'aha-alternative': [
        ('Built around', 'The goal and the initiative, with almost every object configurable.',
         'A fixed hierarchy: fewer shapes, enforced, and questions that have answers.', 'depends', 0),
        ('Querying strategy', 'Models strategy in more shapes than we do.',
         'Objective, roadmap item and metric are linked in the data, so we can flag a roadmap item that no longer traces back to anything.', 'us', 1),
        ('Strategy modelling depth', 'Multi-level goal hierarchies and more object types.', 'Not close.', 'them', 2),
        ('Capacity and financial planning', 'Forecasting and capacity planning across many teams.', 'No answer here.', 'them', 2),
        ('Pricing model', 'Per user, with some capabilities set by tier.', PRICE_US, 'depends', 3),
        ('Cost at 12 contributors', 'About <strong>$14,112</strong> a year.',
         '<strong>$6,000</strong> a year. Break-even is at 6 contributors.', 'us', 3),
        ('Security reviews', 'Holds certifications we don’t yet, SOC 2 among them.', NO_SOC2, 'them', 2),
        ('Track record', 'Since 2013, with more reviews and case studies.', 'Fewer of each.', 'them', 2),
        ('Moving over', 'Stays behind: completed work. Goals, initiatives and releases are rebuilt here.',
         'Paste an API key: epics, features, requirements as user stories, custom fields mapped. About five days to be running.',
         'depends', 4),
    ],
    'jira-product-discovery-alternative': [
        ('Built around', 'Idea capture next to delivery, natively inside Jira.',
         'Evidence, opportunities, assumptions, objectives, roadmap bets and outcome measures.', 'depends', 0),
        ('Links between items', 'Anything can link to anything. Links don’t set a direction or prevent cycles.',
         'A fixed hierarchy: fewer shapes, enforced, and questions that have answers.', 'us', 1),
        ('Who holds what', 'State: where the work sits in the workflow.', 'Intent: the problem, the objective and the metric the work is for.', 'both', 2),
        ('Price', 'Costs less for most teams under about forty contributors.', PRICE_US, 'them', 3),
        ('Delivery', 'Ideas become issues in the same system, with no integration between.',
         'Two-way Jira sync with field and status mapping. Connected to Jira, not inside it.', 'them', 4),
        ('Administration', 'One identity provider, one bill, one admin surface.', 'One more system for IT to manage.', 'them', 4),
        ('Security reviews', 'SOC 2 among other certifications.', NO_SOC2, 'them', 4),
        ('Moving over', 'Keep working there.', 'No migration: connect Jira, and put strategy and discovery here.', 'both', 5),
    ],
    'asana-alternative': [
        ('Built around', 'The task: someone owns it, it’s due Friday, everyone sees where it stands.',
         'The product bet: a hypothesis, success criteria and a verdict.', 'depends', 0),
        ('Work across the company', 'Campaigns, onboarding, IT requests, event planning, across every team.',
         'None of it, and never will.', 'them', 3),
        ('Product discovery', 'Not among its documented use cases.',
         'Customer evidence, opportunities, assumptions, objectives, roadmap bets, delivery work and outcome measures.', 'us', 1),
        ('Whether it worked', 'A task is done or not done.', 'A version is done, and then gets a verdict: “Hypothesis inconclusive”.', 'us', 2),
        ('Automation', 'Visual trigger-and-action rules, more flexible than ours.', 'Less flexible.', 'them', 3),
        ('Pricing model', 'Per user. Cheaper below about ten product contributors.', PRICE_US, 'depends', 1),
        ('Cost at 12 contributors', 'About <strong>$3,600</strong> a year.',
         '<strong>$6,000</strong> a year. Break-even is at 20 contributors, so on price alone, stay.', 'them', 1),
        ('Security reviews', 'Public company, with certifications we don’t hold yet, SOC 2 among them.', NO_SOC2, 'them', 3),
        ('Moving over', 'Keep it for the rest of the company.',
         'No native connector: CSV or the REST API. Most teams start fresh. About five days to be running.', 'both', 4),
    ],
}

# the short names of each page's sections, for the bar that follows the reader down the page
TOC = {
    'productboard-alternative': ['Built around', 'The real difference', 'Outcomes', 'Where they win', 'Pricing', 'Migration', 'Should you switch?'],
    'aha-alternative': ['Built around', 'Querying strategy', 'Where they win', 'Pricing', 'Migration', 'Should you switch?'],
    'jira-product-discovery-alternative': ['Built around', 'Links', 'State and intent', 'Pricing', 'Where they win', 'Migration', 'Should you switch?'],
    'asana-alternative': ['Built around', 'Keep Asana', 'What a task can’t hold', 'Where they win', 'Migration', 'Should you switch?'],
}


def _toc(p):
    names = TOC.get(p)
    if not names:
        return ''
    items = ['<li><a href="#cx-glance">At a glance</a></li>'] + ['<li><a href="#cx-s%d">%s</a></li>' % (k, _e(n)) for k, n in enumerate(names)]
    return ('<nav class="cx-toc" aria-label="On this page"><div class="cx-wrap"><ol class="cx-toc__list">%s</ol></div></nav>'
            % ''.join(items))


def _glance(p, name, logo, rel, s):
    rows = GLANCE.get(p)
    if not rows:
        return ''
    short = {'jira-product-discovery-alternative': 'JPD'}.get(p, name)
    edge_name = {'them': '%s leads' % short, 'us': 'Shorter Loop leads', 'depends': 'Depends on your team', 'both': 'Use both'}
    n = {k: sum(1 for r in rows if r[3] == k) for k in ('them', 'us', 'depends', 'both')}
    bar = ''.join('<span class="cx-glance__seg cx-glance__seg--%s" style="--n:%d"></span>' % (k, n[k]) for k in ('them', 'us', 'depends', 'both') if n[k])
    tally = ''.join('<li class="cx-glance__count cx-glance__count--%s"><strong>%d</strong> %s</li>' % (k, n[k], _e(edge_name[k]))
                    for k in ('them', 'us', 'depends', 'both') if n[k])
    them_head = ('<img src="%s%s%s" alt="" width="20" height="20" decoding="async">' % (rel, LOGOS, logo)) if logo else ''
    body = ''.join(
        '<tr class="cx-glance__row cx-glance__row--%s"><th scope="row"><a class="cx-glance__topic" href="#cx-s%d">%s%s</a></th>'
        '<td data-label="%s">%s</td><td data-label="Shorter Loop">%s</td>'
        '<td class="cx-glance__edge"><span class="cx-edge cx-edge--%s">%s</span></td></tr>'
        % (edge, sec, _e(topic), s('arrow-down'), _a(name), them, us, edge, _e(edge_name[edge]))
        for topic, them, us, edge, sec in rows)
    return ('<section class="cx-band cx-band--glance" id="cx-glance" aria-labelledby="cx-glance-h"><div class="cx-wrap">'
            '<div class="cx-glance__head"><div class="cx-head"><h2 id="cx-glance-h" class="cx-h2">%s and Shorter Loop, side by side</h2>'
            '<p class="cx-lede">Every row is a claim made further down this page. Follow a row to the section that backs it.</p></div>'
            '<div class="cx-glance__score"><div class="cx-glance__bar" aria-hidden="true">%s</div><ul class="cx-glance__tally">%s</ul></div></div>'
            '<div class="cx-glance__wrap"><table class="cx-glance">'
            '<caption class="sr-only">%s and Shorter Loop compared on %d points, with who leads on each</caption>'
            '<thead><tr><th scope="col">What you’re weighing</th><th scope="col"><span class="cx-glance__who">%s%s</span></th>'
            '<th scope="col"><span class="cx-glance__who"><span class="cx-glance__sl" aria-hidden="true">%s</span>Shorter Loop</span></th>'
            '<th scope="col">Who leads</th></tr></thead><tbody>%s</tbody></table></div>'
            '%s</div></section>'
            % (_e(name), bar, tally, _e(name), len(rows), them_head, _e(name), s('target'), body,
               '<p class="cx-glance__note">Costs at 12 contributors use the calculator’s starting rate. Put the rate from your own '
               'invoice in the calculator below.</p>' if any(r[0].startswith('Cost at') for r in rows) else ''))


# ---- Productboard ----

def _productboard(secs, marks, rel, s, keep, name):
    built, asked, outcome, better, price, move, switch = secs[:7]
    H = [_generic(0, built, marks, s, alt=True, lede_n=1)]

    # 1: the two organising ideas, side by side
    nodes = _body_nodes(asked)
    ps = [n for n in nodes if n.tag == 'p']
    loop = ['Capture', 'Tag', 'Link to a feature', 'Prioritise']
    qs = ['What problem is this?', 'What outcome would solving it produce?', 'What’s the riskiest assumption underneath it?',
          'Did the thing we shipped move the number?']
    models = ('<div class="cx-models">'
              '<figure class="cx-model"><figcaption><span class="cx-model__k">%s</span><span class="cx-model__name">Organised around the insight</span></figcaption>'
              '<ol class="cx-model__loop">%s</ol><p class="cx-model__out">%s</p></figure>'
              '<figure class="cx-model cx-model--sl"><figcaption><span class="cx-model__k">Shorter Loop</span><span class="cx-model__name">Organised around the opportunity</span></figcaption>'
              '<ol class="cx-model__qs">%s</ol><p class="cx-model__out">%s</p></figure></div>'
              % (_e(name), ''.join('<li>%s</li>' % _e(x) for x in loop), _e('A system for processing demand.'),
                 ''.join('<li>%s</li>' % _e(x) for x in qs), _e('Keeps asking whether the backlog is right.')))
    H.append(_band(1, _t(asked.find(tag='h2')), _lede(_inner(ps[0])), models,
                   ''.join('<p class="cx-p">%s</p>' % _inner(x) for x in ps[1:]), _marks_html(marks[1], s), False, 'cx-band--models'))

    # 2: trace one feature back and forward: the page's interactive idea, proven by the demo
    nodes = _body_nodes(outcome)
    ps = [n for n in nodes if n.tag == 'p']
    trace = (
        '<div class="cx-traceblock"><div class="cx-trace" data-w2-tabs data-w2-noauto data-tab="2">'
        '<div class="cx-seg" role="tablist" aria-label="Trace a feature">'
        '<button type="button" role="tab" id="cx-tr-1" aria-controls="cx-trp-1" aria-selected="false" tabindex="-1">%sTrace it back</button>'
        '<button type="button" role="tab" id="cx-tr-2" aria-controls="cx-trp-2" aria-selected="true" tabindex="0">Trace it forward%s</button></div>'
        '<div role="tabpanel" id="cx-trp-1" aria-labelledby="cx-tr-1" class="cx-trace__say" hidden><p>You can trace a feature back to the feedback that asked for it.</p><p class="cx-trace__sub">Both models do this.</p></div>'
        '<div role="tabpanel" id="cx-trp-2" aria-labelledby="cx-tr-2" class="cx-trace__say"><p>You can’t trace it forward to whether it worked.</p><p class="cx-trace__sub">Only one model has a layer where the outcome lives.</p></div>'
        '<div class="cx-trace__rows">'
        '<div class="cx-path cx-path--insight"><p class="cx-path__name">Organised around the insight</p><ol class="cx-path__line">'
        '<li class="cx-stop cx-stop--back">Feedback</li><li class="cx-stop cx-stop--here">Feature</li><li class="cx-stop cx-stop--fwd">Release</li>'
        '<li class="cx-stop cx-stop--gap">%s<span>Whether the number moved happens somewhere else</span></li></ol></div>'
        '<div class="cx-path cx-path--sl"><p class="cx-path__name">Organised around the opportunity</p><ol class="cx-path__line">'
        '<li class="cx-stop cx-stop--back">Evidence</li><li class="cx-stop cx-stop--here">Roadmap item</li><li class="cx-stop cx-stop--fwd">Objective</li>'
        '<li class="cx-stop cx-stop--fwd cx-stop--end">%s<span>The metric that says whether it worked</span></li></ol></div>'
        '</div></div>'
        '<figure class="cx-proof cx-proof--kpi">%s%s<figcaption>%s</figcaption></figure></div>'
        % (s('rotate-ccw'), s('arrow-right'), s('help-circle'), s('check-circle'),
           _crop(rel, 'opp-titles', 'The opportunities list in the FlowDesk demo product: OPP-1 “Raise the deflection rate from 28 percent '
                 'to 45 percent”, then OPP-2 to OPP-5.', 'cx-proof__back'),
           _crop(rel, 'kpi', 'KPI-11 “AI deflection rate” on the FlowDesk home page: 33 percent, up 2 on the previous period, '
                 'against a target of 45 percent, with its line chart from July to December.', 'cx-proof__front'),
           'In %s, OPP-1 sets out to raise deflection from 28 to 45 percent, and KPI-11 on the home page says where it stands: 33 percent against the 45 percent target.'
           % _demo_link()))
    rest = nodes[len(ps[:2]):] if len(ps) >= 2 else nodes
    # the first two paragraphs are the trace itself; the rest (the link in the data, the fixed hierarchy, portfolios) follows
    first_two = [x for x in nodes if x.tag == 'p'][:2]
    rest = [x for x in nodes if x not in first_two]
    H.append(_band(2, _t(outcome.find(tag='h2')), _lede(_inner(first_two[1])) if len(first_two) > 1 else '', trace,
                   _prose(rest), _marks_html(marks[2], s), True, 'cx-band--trace'))
    H.append(_concede_band(3, better, marks, s))
    H.append(_calc_band(4, price, marks, s, keep, alt=True))

    # 5: migration as a manifest of what crosses and what does not
    H.append(_migration_pb(5, move, marks, s))
    H.append(_switch_band(6, switch, marks, s, name, alt=True))
    return ''.join(H)


def _split_h3(sec):
    """Body nodes grouped under their h3: [(None, [nodes before the first h3]), (h3 text, [nodes]), ...]."""
    groups = [(None, [])]
    for n in _body_nodes(sec):
        if n.tag == 'h3':
            groups.append((_t(n), []))
        else:
            groups[-1][1].append(n)
    return groups


def _migration_pb(i, sec, marks, s):
    g = dict((k or '', v) for k, v in _split_h3(sec))
    top = [n for n in g.get('', []) if n.tag == 'p']
    cross = [('Features', ''), ('Companies', ''), ('Users', ''),
             ('Notes', 'Land in our documentation tool under a Productboard parent page'),
             ('Updates', 'The webhook is created and managed for you')]
    stays = [('The reasoning underneath your features', 'Which piece of evidence justified which bet, and how strongly'),
             ('Prioritisation scoring', 'Computed from their inputs and not ours')]
    manifest = ('<div class="cx-manifest">'
                '<div class="cx-manifest__col cx-manifest__col--in"><h3 class="cx-h3">%sComes across with the token</h3><ul>%s</ul></div>'
                '<div class="cx-manifest__col cx-manifest__col--out"><h3 class="cx-h3">%sWhat doesn’t come across</h3><ul>%s</ul></div></div>'
                % (s('check-circle'), ''.join('<li><span class="cx-manifest__what">%s</span>%s</li>' % (_e(a), ('<span class="cx-manifest__how">%s</span>' % _e(b)) if b else '') for a, b in cross),
                   s('x'), ''.join('<li><span class="cx-manifest__what">%s</span><span class="cx-manifest__how">%s</span></li>' % (_e(a), _e(b)) for a, b in stays)))
    two = g.get('Two numbers, and they’re different', [])
    leave = g.get('How you leave, if you do', [])
    leave_ps = [n for n in leave if n.tag == 'p']
    help_link = leave_ps[-1] if leave_ps and leave_ps[-1].find(tag='a') is not None else None
    prose = (_prose(top[1:]) + '<h3 class="cx-h3">What doesn’t come across</h3>' + _prose(g.get('What doesn’t come across', []))
             + '<h3 class="cx-h3">Then disconnect us and cancel them</h3>' + _prose(g.get('Then disconnect us and cancel them', []))
             + '<h3 class="cx-h3">Two numbers, and they’re different</h3>'
             + _figures([('To import your data', 'Minutes'), ('For a ten-person team to be genuinely running', 'About five days')])
             + '<p class="cx-p">The limit there isn’t our importer. It’s how quickly you can point us at your document corpus.</p>'
             + '<h3 class="cx-h3">How you leave, if you do</h3>' + _promises(_t(leave_ps[0]).split(' We’d')[0], s)
             + '<p class="cx-p">We’d rather tell you that now than have you find it out later.</p>'
             + ('<p class="cx-p">%s</p>' % _inner(help_link) if help_link is not None else ''))
    return _band(i, _t(sec.find(tag='h2')), _lede(_inner(top[0])) if top else '', manifest, prose, _marks_html(marks[i], s),
                 False, 'cx-band--move')


# ---- Aha! ----

def _aha(secs, marks, rel, s, keep, name):
    built, query, better, price, move, switch = secs[:6]
    H = [_generic(0, built, marks, s, alt=True)]
    pair = ('<figure class="cx-magnify">%s%s<figcaption>%s</figcaption></figure>'
            % (_win(rel, 'strategy-tree', 'Strategy builder',
                    'The strategy builder in the FlowDesk demo product: two objectives branch into opportunities, solutions, '
                    'experiments and backlog items, each card linked to the one above it.', 'cx-magnify__win'),
               _crop(rel, 'tree-chain', 'A close-up of the FlowDesk strategy tree: objective OBJ-1 “Increase the AI deflection rate” '
                     'links to opportunities OPP-1 and OPP-3, each to a solution (SOL-1, SOL-3), and those to experiments and backlog items.',
                     'cx-magnify__lens'),
               'The strategy builder in %s: objective OBJ-1 links down to the opportunities, solutions and experiments that serve it. '
               'Each line is a link in the data.' % _demo_link()))
    H.append(_generic(1, query, marks, s, feature=pair))
    H.append(_concede_band(2, better, marks, s, alt=True))
    H.append(_calc_band(3, price, marks, s, keep, lede_n=2))

    # 4: what the token carries
    nodes = _body_nodes(move)
    ps = [n for n in nodes if n.tag == 'p']
    rows = [('carry', 'Epics', 'Epics'), ('carry', 'Features', 'Features'), ('carry', 'Requirements', 'User stories'),
            ('carry', 'Custom fields', 'Discovered and mapped'), ('rebuild', 'Goals', 'Rebuilt here'),
            ('rebuild', 'Initiatives', 'Rebuilt here'), ('rebuild', 'Releases', 'Rebuilt here'), ('stay', 'Completed work', 'Stays in Aha!')]
    legend = [('carry', 'Comes across, open items from the products you select'), ('rebuild', 'The strategy layer: what you rebuild here'),
              ('stay', 'Stays in Aha!')]
    mapping = ('<figure class="cx-map" aria-labelledby="cx-map-cap"><div class="cx-map__head"><span><img src="%s%saha.png" alt="" width="20" height="20" decoding="async">In Aha!</span>'
               '<span>In Shorter Loop</span></div><ol class="cx-map__rows">%s</ol>'
               '<figcaption id="cx-map-cap" class="cx-map__legend">%s</figcaption></figure>'
               % (rel, LOGOS,
                  ''.join('<li class="cx-map__row cx-map__row--%s"><span class="cx-map__from">%s</span><span class="cx-map__line" aria-hidden="true"></span>'
                          '<span class="cx-map__to">%s</span></li>' % (k, _e(a), _e(b)) for k, a, b in rows),
                  ''.join('<span class="cx-key cx-key--%s">%s</span>' % (k, _e(t)) for k, t in legend)))
    rest = ps[1:]
    prose = ''
    for n in rest:
        st = n.find(tag='strong')
        lead = _t(st) if st is not None else ''
        if lead.startswith('Two numbers'):
            prose += ('<h3 class="cx-h3">Two numbers</h3>'
                      + _figures([('To import', 'Minutes'), ('For a ten-person team to be genuinely running', 'About five days')])
                      + '<p class="cx-p">The constraint is how fast you connect your document corpus, not our importer.</p>')
        elif lead.startswith('How you leave'):
            prose += '<h3 class="cx-h3">How you leave, if you do</h3>' + _promises(_t(n).split('.', 1)[1], s)
        else:
            prose += '<p class="cx-p">%s</p>' % _inner(n)
    H.append(_band(4, _t(move.find(tag='h2')), _lede(_inner(ps[0])), '', prose, _marks_html(marks[4], s), True, 'cx-band--map',
                   aside=mapping))
    H.append(_switch_band(5, switch, marks, s, name))
    return ''.join(H)


# ---- Jira Product Discovery ----

def _jira(secs, marks, rel, s, keep, name):
    built, links, state, price, better, move, switch = secs[:7]
    H = [_generic(0, built, marks, s, alt=True)]

    nodes = _body_nodes(links)
    ps = [n for n in nodes if n.tag == 'p']
    graph = (
        '<div class="cx-links" data-w2-tabs data-w2-noauto data-tab="1">'
        '<div class="cx-seg" role="tablist" aria-label="Link the story back to the epic">'
        '<button type="button" role="tab" id="cx-lk-1" aria-controls="cx-lkp-1" aria-selected="true" tabindex="0">A Jira issue link</button>'
        '<button type="button" role="tab" id="cx-lk-2" aria-controls="cx-lkp-2" aria-selected="false" tabindex="-1">A fixed hierarchy</button></div>'
        '<div class="cx-links__stage"><ol class="cx-links__tree" aria-label="An epic, a feature under it, a story under that feature">'
        '<li class="cx-links__node cx-links__node--epic"><span class="cx-links__kind">Epic</span>The epic you started from</li>'
        '<li class="cx-links__node cx-links__node--feature"><span class="cx-links__kind">Feature</span>Under the epic</li>'
        '<li class="cx-links__node cx-links__node--story"><span class="cx-links__kind">Story</span>Under that feature</li></ol>'
        '<svg class="cx-links__arc" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
        '<path d="M0 86 C 60 86, 60 14, 0 14" vector-effect="non-scaling-stroke"/></svg>'
        '<span class="cx-links__tag" aria-hidden="true">%s<span class="cx-links__tag-a">Parent of the epic</span><span class="cx-links__tag-b">Refused</span></span></div>'
        '<div role="tabpanel" id="cx-lkp-1" aria-labelledby="cx-lk-1" class="cx-links__say">'
        '<p><strong>Accepted.</strong> A Jira link records that two things are related, not how, and not which way round.</p>'
        '<p class="cx-links__q">Which of these forty items serve the objective we set in January? <span>Nobody can compute it.</span></p></div>'
        '<div role="tabpanel" id="cx-lkp-2" aria-labelledby="cx-lk-2" class="cx-links__say" hidden>'
        '<p><strong>Refused.</strong> Fewer shapes, enforced.</p>'
        '<p class="cx-links__q">Which of these forty items serve the objective we set in January? <span>A question that has an answer.</span></p></div>'
        '</div>' % s('x'))
    H.append(_band(1, _t(links.find(tag='h2')), _lede(_inner(ps[0])), '', _prose(ps[1:]), _marks_html(marks[1], s), False, 'cx-band--links',
                   aside=graph))

    # 2: state lives in Jira, intent lives here: two screens that answer each other
    pair = ('<figure class="cx-answer"><div class="cx-answer__a"><p class="cx-answer__k">%sState: where the work sits</p>%s</div>'
            '<div class="cx-answer__sync" aria-hidden="true">%s</div>'
            '<div class="cx-answer__b"><p class="cx-answer__k">%sIntent: what the work is for</p>%s</div><figcaption>%s</figcaption></figure>'
            % (s('list'), _crop(rel, 'backlog-rows', 'The product backlog in the FlowDesk demo product: epics EP-1 to EP-5, '
                                 'each with its owner, team and a To-Do status.'),
               s('refresh-cw'), s('target'),
               _crop(rel, 'version-head', 'Version VER-203 in the FlowDesk demo product, “Ticket complexity classifier + 0.82 confidence threshold”: '
                     'built for solution SOL-3, April 16 to June 4, 2026, with its hypothesis.'),
               'Both from %s: a work item’s status, which Jira keeps, and a version with the solution it was built for and the hypothesis it tests.' % _demo_link()))
    H.append(_generic(2, state, marks, s, alt=True, feature=pair))
    nodes = _body_nodes(price)
    ps = [n for n in nodes if n.tag == 'p']
    H.append(_band(3, _t(price.find(tag='h2')), '<p class="cx-statement">%s</p>' % _inner(ps[0]), '',
                   _prose(ps[1:]) + '<p class="cx-p"><a class="cx-link" href="%sbreak-even/index.html">Find the exact crossover with your own rate</a></p>' % rel,
                   _marks_html(marks[3], s).replace('Put your own rate in below.', 'Put your own rate in the calculator.'), False, 'cx-band--price'))
    H.append(_concede_band(4, better, marks, s, alt=True))
    nodes = _body_nodes(move)
    ps = [n for n in nodes if n.tag == 'p']
    flow = ('<div class="cx-keep"><div class="cx-keep__side"><img src="%s%sjira.svg" alt="" width="28" height="28" decoding="async">'
            '<p class="cx-keep__name">Jira</p><p>Keep working there</p></div>'
            '<div class="cx-keep__wire" aria-hidden="true">%s</div>'
            '<div class="cx-keep__side cx-keep__side--sl"><span class="cx-keep__mark" aria-hidden="true">%s</span>'
            '<p class="cx-keep__name">Shorter Loop</p><p>Put strategy and discovery here</p></div></div>' % (rel, LOGOS, s('link'), s('target')))
    H.append(_band(5, _t(move.find(tag='h2')), '<p class="cx-statement">%s</p>' % _inner(ps[0]), '',
                   _prose(ps[1:]), '', False, 'cx-band--keep', aside=flow))
    H.append(_switch_band(6, switch, marks, s, name, alt=True))
    return ''.join(H)


# ---- Asana ----

def _asana(secs, marks, rel, s, keep, name):
    built, notreplace, cant, better, move, switch = secs[:6]
    H = [_generic(0, built, marks, s, alt=True)]

    # 1: two systems, two jobs, then the price box
    nodes = _body_nodes(notreplace)
    ps = [n for n in nodes if n.tag == 'p']
    calc = notreplace.find(cls='cmp-calc')
    if calc is not None:
        keep.append(('calc', calc))
        calc.remove()
    teams = ['Marketing', 'Operations', 'Hiring', 'Other teams']
    objs = ['Customer evidence', 'Opportunities', 'Assumptions', 'Objectives', 'Roadmap bets', 'Delivery work', 'Outcome measures']
    jobs = ('<div class="cx-jobs"><div class="cx-jobs__col"><p class="cx-jobs__k"><img src="%s%sasana.svg" alt="" width="20" height="20" decoding="async">Asana keeps</p>'
            '<ul>%s</ul></div><div class="cx-jobs__col cx-jobs__col--sl"><p class="cx-jobs__k">%sThe product team, in Shorter Loop</p><ul>%s</ul></div></div>'
            % (rel, LOGOS, ''.join('<li>%s</li>' % _e(x) for x in teams), s('target'), ''.join('<li>%s</li>' % _e(x) for x in objs)))
    feature = '<div class="cx-calcrow"><div class="cx-prose">%s</div>%s</div>' % (_prose(ps[2:]), _calc_frame('calc'))
    H.append(_band(1, _t(notreplace.find(tag='h2')), _lede(_inner(ps[0])) + _lede(_inner(ps[1])), feature, '', '', False, 'cx-band--jobs',
                   aside=jobs))

    # 2: done is not right: mark the work done and read the verdict
    nodes = _body_nodes(cant)
    ps = [n for n in nodes if n.tag == 'p']
    bet = (
        '<div class="cx-bet"><label class="cx-bet__switch"><input type="checkbox" class="cx-bet__input">'
        '<span class="cx-bet__track" aria-hidden="true"></span><span>Mark the work done</span></label>'
        '<div class="cx-bet__pair">'
        '<article class="cx-task" aria-label="The work as a task"><p class="cx-card__k">As a task</p>'
        '<p class="cx-task__row"><span class="cx-task__tick" aria-hidden="true">%s</span><span class="cx-task__title">Category and complexity guardrails on auto-send</span></p>'
        '<dl class="cx-card__dl"><div><dt>Owner</dt><dd>Someone owns it</dd></div><div><dt>Due</dt><dd>Friday</dd></div>'
        '<div><dt>Status</dt><dd><span class="cx-pill cx-pill--neutral cx-was">To do</span><span class="cx-pill cx-pill--success cx-now">Done</span></dd></div></dl>'
        '<p class="cx-card__end"><span class="cx-was">A task can be done or not done.</span><span class="cx-now">Done.</span></p></article>'
        '<article class="cx-betcard" aria-label="The same work as a bet, version VER-203 in the FlowDesk demo"><p class="cx-card__k">As a bet, in Shorter Loop</p>'
        '<p class="cx-betcard__id">VER-203 · Version</p><h3 class="cx-h3">Ticket complexity classifier + 0.82 confidence threshold</h3>'
        '<dl class="cx-card__dl"><div><dt>Hypothesis</dt><dd>If incoming tickets are classified as low, medium or high complexity for the deflection engine, and the auto-send '
        'confidence threshold rises from 0.78 to 0.82, customers will be comfortable raising their deflection rate without more incorrect auto-sent responses.</dd></div>'
        '<div><dt>Success criteria</dt><dd>Average deflection rate reaches the H1 target of 35%% and deflection accuracy reaches 88%%.</dd></div>'
        '<div><dt>Status</dt><dd><span class="cx-pill cx-pill--info cx-was">In progress</span><span class="cx-pill cx-pill--success cx-now">Done</span></dd></div>'
        '<div><dt>Verdict</dt><dd><span class="cx-was cx-muted">Assessment started</span><span class="cx-pill cx-pill--warning cx-now">Hypothesis inconclusive</span></dd></div></dl>'
        '<p class="cx-card__end"><span class="cx-was">A product bet is right or wrong, and you only find out afterwards.</span>'
        '<span class="cx-now">Done, and the hypothesis is inconclusive.</span></p></article></div></div>'
        % s('check'))
    proof = ('<figure class="cx-magnify cx-magnify--version">%s%s<figcaption>%s</figcaption></figure>'
             % (_win(rel, 'version', 'Version VER-203',
                     'Version VER-203 in the FlowDesk demo product: its hypothesis, one success criterion, the feature in scope, '
                     'properties, links and the activity log.', 'cx-magnify__win'),
                _crop(rel, 'version-activity', 'The activity log of version VER-203: “Verdict: Hypothesis inconclusive” at the top, '
                      'then exposure changed from not exposed to partial, assessment started, and status changed from planned to in progress.',
                      'cx-magnify__lens'),
                'The bet above is version VER-203 in %s. Its status is Done; its activity log ends on the verdict.' % _demo_link()))
    H.append(_band(2, _t(cant.find(tag='h2')), _lede(_inner(ps[0])), bet, _prose(ps[1:]), _marks_html(marks[2], s), True,
                   'cx-band--bet', proof))
    H.append(_concede_band(3, better, marks, s))
    nodes = _body_nodes(move)
    ps = [n for n in nodes if n.tag == 'p']
    two = ps[-1] if ps and ps[-1].find(tag='strong') is not None else None
    prose = _prose([x for x in ps[1:] if x is not two])
    fig = ''
    if two is not None:
        fig = ('<div class="cx-keyfig"><span class="cx-keyfig__icon" aria-hidden="true">%s</span>%s</div>'
               % (s('clock'), _figures([('For a ten-person team to be running. The constraint is connecting your document corpus.', 'About five days')])))
    H.append(_band(4, _t(move.find(tag='h2')), '<p class="cx-statement">%s</p>' % _inner(ps[0]), '', prose, '', True, 'cx-band--asana-move',
                   aside=fig))
    H.append(_switch_band(5, switch, marks, s, name))
    return ''.join(H)


# ---- Claude ----

def _claude(secs, marks, rel, s, keep, name):
    draft, changes, more, maintains, point, cost, quiz, switch = secs[:8]
    H = [_generic(0, draft, marks, s, alt=True, lede_n=2)]

    # 1: four questions, then the internal product you may already run
    g = _split_h3(changes)
    top = [n for n in g[0][1] if n.tag == 'p']
    qs = [n for n in top if n.find(tag='strong') is not None and _t(n) == _t(n.find(tag='strong'))]
    before = [n for n in top if n not in qs]
    idx = top.index(qs[0]) if qs else len(top)
    pre = [n for n in top[:idx]]
    post = [n for n in top[idx + len(qs):]]
    qlist = '<ol class="cx-questions">%s</ol>' % ''.join('<li>%s<span>%s</span></li>' % (s('help-circle'), _e(_t(q))) for q in qs)
    inv_title, inv = g[1] if len(g) > 1 else ('', [])
    inv_ps = [n for n in inv if n.tag == 'p']
    kit = []
    claim = ''
    inv_html = ''
    for n in inv_ps:
        t = _t(n)
        if t.startswith('Shared prompts'):
            kit = [x.strip() for x in re.split(r'\.\s+', t.rstrip('.')) if x.strip()]
        elif n.find(tag='strong') is not None and t == _t(n.find(tag='strong')):
            claim = t
        else:
            inv_html += '<p class="cx-p">%s</p>' % _inner(n)
    inventory = ('<div class="cx-inventory"><h3 class="cx-h3">%s</h3><ul class="cx-kit">%s</ul>%s</div>'
                 % (_e(inv_title), ''.join('<li>%s</li>' % _e(x) for x in kit), inv_html))
    H.append(_band(1, _t(changes.find(tag='h2')), _lede(_inner(pre[0])),
                   '<div class="cx-asks"><div>%s</div><div>%s</div></div>' % (''.join('<p class="cx-p">%s</p>' % _inner(x) for x in pre[1:]) + qlist,
                                                                   ''.join('<p class="cx-p">%s</p>' % _inner(x) for x in post) + inventory),
                   '', '', False, 'cx-band--asks', ('<p class="cx-statement cx-statement--end">%s</p>' % _e(claim)) if claim else ''))

    # 2: the ladder, then the bill of materials you tick
    nodes = _body_nodes(more)
    ps_before, ladder, ps_after, stack = [], None, [], None
    for n in nodes:
        if n.tag == 'ul' and ladder is None:
            ladder = n
        elif n.tag == 'p':
            (ps_after if ladder is not None else ps_before).append(n)
        elif n.has_class('cmp-embed'):
            stack = n
    rungs = []
    for li in (ladder.find_all(tag='li') if ladder is not None else []):
        st = li.find(tag='strong')
        head = _t(st).rstrip('.')
        rungs.append((head, _inner(li)))
    tabs = ''.join('<button type="button" role="tab" id="cx-rg-%d" aria-controls="cx-rgp-%d" aria-selected="%s" tabindex="%d" class="cx-rung">'
                   '<span class="cx-rung__n">Rung %d</span><span class="cx-rung__name">%s</span></button>'
                   % (k, k, 'true' if k == 1 else 'false', 0 if k == 1 else -1, k, _e(h[0].upper() + h[1:])) for k, (h, _r) in enumerate(rungs, 1))
    panels = ''.join('<div role="tabpanel" id="cx-rgp-%d" aria-labelledby="cx-rg-%d" class="cx-rung__panel"%s><p>%s</p></div>'
                     % (k, k, '' if k == 1 else ' hidden', r) for k, (_h, r) in enumerate(rungs, 1))
    ladder_html = ('<div class="cx-ladder" data-w2-tabs data-tab="1"><div class="cx-ladder__rungs" role="tablist" aria-label="The ladder">%s</div>%s</div>'
                   % (tabs, panels))
    bom = ''
    if stack is not None:
        left = [_t(li) for li in stack.find_all(cls='claude-stack__item')]
        notes = [_t(n) for n in stack.find_all(cls='claude-stack__note')]
        titles = [_t(n) for n in stack.find_all(cls='claude-stack__title')]
        n_left = len(left) - 2
        items = left[:n_left]
        bom = ('<div class="cx-bom" data-cx-bom><div class="cx-bom__col"><p class="cx-bom__title">%s</p>'
               '<p class="cx-bom__how">Tick each part your team already runs.</p>'
               '<ul class="cx-bom__list">%s</ul>'
               '<p class="cx-bom__tally" aria-live="polite">You run <output data-cx-bom-n>0</output> of %d. %s</p></div>'
               '<div class="cx-bom__vs" aria-hidden="true">vs.</div>'
               '<div class="cx-bom__col cx-bom__col--sl"><p class="cx-bom__title">%s</p><ul class="cx-bom__stack"><li>Claude</li><li class="cx-bom__sl">Shorter Loop</li></ul>'
               '<p class="cx-bom__note">%s</p></div></div>'
               % (_e(titles[0] if titles else 'Build it yourself'),
                  ''.join('<li><label class="cx-bom__item"><input type="checkbox"><span class="cx-switch__box" aria-hidden="true">%s</span><span>%s</span></label></li>'
                          % (s('check'), _e(x)) for x in items),
                  len(items), _e(notes[0] if notes else ''),
                  _e(titles[1] if len(titles) > 1 else 'Claude + Shorter Loop'), _e(notes[1] if len(notes) > 1 else '')))
    sub = ''.join(('<blockquote class="cx-keyclaim"><p>%s</p></blockquote>' if x.find(tag='strong') is not None and _t(x) == _t(x.find(tag='strong'))
                   else '<p class="cx-p">%s</p>') % _inner(x) for x in ps_after)
    H.append(_band(2, _t(more.find(tag='h2')), _lede(_inner(ps_before[0])) if ps_before else '',
                   ladder_html + '<div class="cx-ladder__after">%s</div>' % sub
                   + '<h3 class="cx-h3 cx-bom__h">The full bill of materials, both ways</h3>' + bom, '', '', True, 'cx-band--ladder'))

    # 3: what Shorter Loop maintains: the states, the six checks, and the claim beside its evidence
    g = _split_h3(maintains)
    top = g[0][1]
    ps = [n for n in top if n.tag == 'p']
    states = [('success', 'Backed by evidence'), ('danger', 'Evidence disagrees'), ('warning', 'Evidence inconclusive'), ('neutral', 'No evidence found')]
    st_html = '<ul class="cx-states" aria-label="Claim states">%s</ul>' % ''.join('<li class="cx-pill cx-pill--%s">%s</li>' % (t, _e(n)) for t, n in states)
    checks_title, checks = g[1] if len(g) > 1 else ('', [])
    check_items = []
    for ul in [n for n in checks if n.tag == 'ul']:
        for li in ul.find_all(tag='li'):
            st = li.find(tag='strong')
            rest = re.sub(r'^\s*<strong>.*?</strong>', '', _inner(li), count=1, flags=re.S)
            check_items.append((_t(st), rest))
    icons = ['alert-circle', 'help-circle', 'link', 'clock', 'history', 'git-branch']
    six = ('<h3 class="cx-h3">%s</h3><ul class="cx-six">%s</ul>'
           % (_e(checks_title), ''.join('<li><span class="cx-six__icon" aria-hidden="true">%s</span><p><strong>%s</strong>%s</p></li>'
                                       % (s(icons[k % 6]), _e(a), b) for k, (a, b) in enumerate(check_items))))
    pair = ('<figure class="cx-answer cx-answer--sage"><div class="cx-answer__a"><p class="cx-answer__k">%sThe assumption, and its state</p>%s</div>'
            '<div class="cx-answer__b"><p class="cx-answer__k">%sSage, on what the evidence says</p>%s</div><figcaption>%s</figcaption></figure>'
            % (s('target'), _crop(rel, 'assume-first', 'The assumptions table in the FlowDesk demo product: the first assumption, raising the deflection rate from '
                                   '28% to 45% while average CSAT stays at or above 4.2, is required and marked “Evidence disagrees”; the next is marked “No evidence found”.'),
               s('sparkles'), _crop(rel, 'sage-table', 'Sage’s answer in the FlowDesk demo product to which roadmap items rest on untested assumptions: '
                                    'for OPP-1 and EP-1 it reads the assumption that 28% is the true baseline and says the sources conflict, '
                                    'a stored KPI record shows 33% and interviews cite 31% and 24%.'),
               'Both from %s: the assumption behind OPP-1 is marked “Evidence disagrees”, and Sage, asked which roadmap items rest on untested assumptions, '
               'says why: the sources conflict on the baseline.' % _demo_link()))
    prose = '<p class="cx-p">%s</p>' % _inner(ps[0]) + st_html + ''.join('<p class="cx-p">%s</p>' % _inner(x) for x in ps[1:])
    H.append(_band(3, _t(maintains.find(tag='h2')), '', pair, prose + six, _marks_html(marks[3], s), False, 'cx-band--maintains'))

    # 4: point Claude at Shorter Loop: four rules on the wire
    nodes = _body_nodes(point)
    ps = [n for n in nodes if n.tag == 'p']
    rules_idx = [k for k, n in enumerate(ps) if re.match(r'(Everything Claude writes|Writes are idempotent|Human edits establish)', _t(n))]
    rules = '<ul class="cx-wire">%s</ul>' % ''.join('<li><span class="cx-wire__icon" aria-hidden="true">%s</span><p>%s</p></li>'
                                                   % (s(['shield-check', 'refresh-cw', 'user'][j % 3]), _inner(ps[k])) for j, k in enumerate(rules_idx))
    other = [n for k, n in enumerate(ps) if k not in rules_idx]
    H.append(_band(4, _t(point.find(tag='h2')), '<p class="cx-statement">%s</p>' % _inner(other[0]),
                   ''.join('<p class="cx-lede">%s</p>' % _inner(x) for x in other[1:2]) + rules,
                   ''.join('<p class="cx-p">%s</p>' % _inner(x) for x in other[2:]), _marks_html(marks[4], s), True, 'cx-band--wire'))

    # 5: what this costs
    nodes = _body_nodes(cost)
    H.append(_band(5, _t(cost.find(tag='h2')), '',
                   _figures([('Per product, per month, billed annually. Unlimited people.', '$500'), ('Your Claude bill', 'Stays')]),
                   _prose(nodes), _marks_html(marks[5], s), False, 'cx-band--cost'))

    # 6: the quiz, kept as it is
    qz = quiz.find(cls='cmp-quiz')
    if qz is not None:
        keep.append(('quiz', qz))
        qz.remove()
    nodes = _body_nodes(quiz)
    ps = [n for n in nodes if n.tag == 'p']
    H.append(_band(6, _t(quiz.find(tag='h2')), _lede(_inner(ps[0])) if ps else '',
                   '<div class="cx-quizrow"><div class="cx-prose">%s<p class="cx-quiz__private">%s%s</p></div>'
                   '<div class="cx-quiz" data-cx-slot="quiz"></div></div>'
                   % (''.join('<p class="cx-p">%s</p>' % _inner(x) for x in ps[1:-1]), s('lock'), _e(_t(ps[-1])) if len(ps) > 1 else ''),
                   '', '', True, 'cx-band--quiz'))
    H.append(_switch_band(7, switch, marks, s, name))
    return ''.join(H)


# ------------------------------------------------------------------------------------------------ the hub

HUB_TOOLS = [
    # (key, name, logo, the centre nodes, the word the page uses for it, comparison page)
    ('productboard', 'Productboard', 'productboard.png', ['evidence'], 'customer insight', 'productboard-alternative'),
    ('aha', 'Aha!', 'aha.png', ['objective'], 'goals and initiatives', 'aha-alternative'),
    ('jpd', 'Jira Product Discovery', 'jira.svg', ['idea', 'delivery'], 'ideas beside delivery work', 'jira-product-discovery-alternative'),
    ('asana', 'Asana', 'asana.svg', ['delivery'], 'tasks', 'asana-alternative'),
    ('sl', 'Shorter Loop', None, ['evidence', 'objective', 'opportunity', 'idea', 'delivery', 'outcome'], 'the product decision', None),
]
CHAIN = [('evidence', 'Evidence', 'inbox'), ('objective', 'Objective', 'target'), ('opportunity', 'Opportunity', 'lightbulb'),
         ('idea', 'Solution and its assumptions', 'flask'), ('delivery', 'Delivery work', 'layers'), ('outcome', 'Outcome', 'trending-up')]


# the chain the hub's "main difference" paragraph walks through, step by step, in its own words
SPINE = [('inbox', 'Evidence', 'Supports an opportunity'),
         ('lightbulb', 'Opportunity', 'Connects to a proposed solution'),
         ('flask', 'Solution', 'And the assumptions underneath it'),
         ('layers', 'Delivery', 'Approved work moves into delivery'),
         ('trending-up', 'After release', 'What happened, against what the team expected')]


def _spine(s):
    steps = ''.join('<li class="cx-spine__step%s"><span class="cx-spine__icon" aria-hidden="true">%s</span>'
                    '<span class="cx-spine__name">%s</span><span class="cx-spine__note">%s</span>%s</li>'
                    % (' cx-spine__step--end' if k == len(SPINE) - 1 else '', s(icn), _e(name), _e(note),
                       '<span class="cx-spine__vs" aria-hidden="true"><span>Expected</span><span>Happened</span></span>'
                       if k == len(SPINE) - 1 else '')
                    for k, (icn, name, note) in enumerate(SPINE))
    return ('<figure class="cx-spine" aria-labelledby="cx-spine-cap">'
            '<figcaption id="cx-spine-cap" class="cx-spine__cap"><span class="cx-spine__k">%sShorter Loop</span>'
            '<span class="cx-spine__t">Starts with the product decision</span></figcaption>'
            '<div class="cx-spine__body"><ol class="cx-spine__steps">%s</ol>'
            '<div class="cx-spine__rail"><p class="cx-spine__pin">%s<span>Objective and success measure</span></p>'
            '<p class="cx-spine__hold">Remain attached</p></div></div></figure>'
            % (s('target'), steps, s('target')))


def _lanes(pts, rel, maxx=25):
    """Where each per-seat price meets ours: one lane per tool, split at its break-even point."""
    rows = ''.join(
        '<li class="cx-lane" style="--x:%.2f%%"><span class="cx-lane__who"><img src="%s%s%s" alt="" width="20" height="20" decoding="async">%s</span>'
        '<span class="cx-lane__track"><span class="cx-lane__them" aria-hidden="true"></span><span class="cx-lane__us" aria-hidden="true"></span>'
        '<span class="cx-lane__mark" aria-hidden="true"></span><span class="cx-lane__at"><span class="sr-only">Break-even </span>%s</span></span></li>'
        % (100.0 * v / maxx, rel, LOGOS, logo, _e(nm), _e(label)) for v, nm, logo, label in sorted(pts))
    ticks = ''.join('<span style="--x:%.2f%%">%d</span>' % (100.0 * t / maxx, t) for t in (0, 5, 10, 15, 20, 25))
    return ('<figure class="cx-lanes" aria-labelledby="cx-cross-cap"><figcaption id="cx-cross-cap" class="cx-lanes__cap">'
            '<strong>Where each price meets ours</strong>'
            '<span>Contributors on one product. Below a tool’s mark, it costs less than Shorter Loop; above it, Shorter Loop costs less.</span>'
            '<span class="cx-lanes__key" aria-hidden="true"><span class="cx-lanes__sw cx-lanes__sw--them">They cost less</span>'
            '<span class="cx-lanes__sw cx-lanes__sw--us">We cost less</span></span></figcaption>'
            '<ol class="cx-lanes__list">%s</ol><div class="cx-lanes__axis" aria-hidden="true"><span class="cx-lanes__axis-k">Contributors</span>'
            '<span class="cx-lanes__ticks">%s</span></div></figure>' % (rows, ticks))


def _chips(p, rel, s):
    """'Compare specific alternatives: Asana, Aha!, …' with each link set as a logo chip; the commas stay for screen readers."""
    logos = {'asana-alternative': 'asana.svg', 'aha-alternative': 'aha.png', 'jira-product-discovery-alternative': 'jira.svg',
             'productboard-alternative': 'productboard.png'}
    html = _inner(p)
    m = re.match(r'^(.*?:)\s*(.*?)\.?$', html, re.S)
    if not m:
        return '<p class="cx-p">%s</p>' % html
    lead, rest = m.group(1), m.group(2)
    out = []
    for part in re.split(r'(<a\b[^>]*>.*?</a>)', rest, flags=re.S):
        a = re.match(r'<a\b[^>]*href="([^"]*)"[^>]*>(.*?)</a>', part, re.S)
        if a:
            key = a.group(1).split('/')[-2] if '/' in a.group(1) else ''
            mark = ('<img src="%s%s%s" alt="" width="20" height="20" decoding="async">' % (rel, LOGOS, logos[key])) if key in logos \
                else '<span class="cx-chip__icon" aria-hidden="true">%s</span>' % s('sparkles')
            out.append('<a class="cx-chip" href="%s">%s<span>%s</span>%s</a>' % (a.group(1), mark, a.group(2), s('arrow-right')))
        elif part.strip():
            out.append('<span class="cx-chips__sep">%s</span>' % part.strip())
    return ('<p class="cx-chips"><span class="cx-chips__lead">%s</span> %s<span class="cx-chips__sep">.</span></p>'
            % (lead, ' '.join(out)))


def _pricing_models(cards, s, rel):
    """The two pricing models the commercial section describes, against the two team shapes it names."""
    seats = []
    for _key, nm, logo, _c, _w, _p in HUB_TOOLS[:4]:
        card = cards.get(nm) or cards.get(nm.rstrip('!'))
        if card and card[0]:
            seats.append('<li><img src="%s%s%s" alt="" width="16" height="16" decoding="async">%s <strong>%s</strong></li>'
                         % (rel, LOGOS, logo, _e(nm), _e(card[0][0])))

    def people(n, priced=False):
        return '<span class="cx-pm__people%s">%s</span>' % (' cx-pm__people--priced' if priced else '',
                                                           '<span class="cx-pm__p"></span>' * n)

    def product(n):
        return ('<span class="cx-pm__product"><span class="cx-pm__tag">%s</span>%s</span>' % (s('tag'), people(n)))

    def verdict(tone, words):
        return '<span class="cx-pm__verdict cx-pm__verdict--%s">%s</span>' % (tone, _e(words))

    rows = [('Many people contribute to one product', product(10), verdict('good', 'Can cost less'),
             people(10, True), verdict('bad', 'Can cost more')),
            ('A small group manages several products', product(3) + product(3) + product(3), verdict('bad', 'Can cost more'),
             people(3, True), verdict('good', 'May cost less'))]
    body = ''.join('<tr><th scope="row">%s</th><td><span class="cx-pm__cell"><span class="cx-pm__pic" aria-hidden="true">%s</span>%s</span></td>'
                   '<td><span class="cx-pm__cell"><span class="cx-pm__pic" aria-hidden="true">%s</span>%s</span></td></tr>'
                   % (_e(r), a, va, b, vb) for r, a, va, b, vb in rows)
    return ('<figure class="cx-pm" aria-labelledby="cx-pm-cap"><figcaption id="cx-pm-cap" class="cx-pm__cap">'
            '<strong>Per product or per seat</strong><span>Two team shapes, priced two ways.</span></figcaption>'
            '<table class="cx-pm__table"><thead><tr><td></td>'
            '<th scope="col"><span class="cx-pm__model"><span class="cx-pm__sl" aria-hidden="true">%s</span>Per product</span>'
            '<span class="cx-pm__sub">Shorter Loop, unlimited users</span></th>'
            '<th scope="col"><span class="cx-pm__model">Per seat</span><span class="cx-pm__sub">Every contributor is a seat</span></th></tr></thead>'
            '<tbody>%s</tbody></table>'
            '<div class="cx-pm__seats"><p class="cx-pm__seats-k">How the per-seat tools compared here charge</p><ul>%s</ul></div>'
            '<p class="cx-pm__key" aria-hidden="true"><span class="cx-pm__key-p"></span>A person<span class="cx-pm__key-t">%s</span>A price you pay</p></figure>'
            % (s('target'), body, ''.join(seats), s('tag')))


def hub(main_el, rel, s):
    hero = main_el.find(cls='chub-hero')
    secs = [x for x in main_el.find_all(tag='section') if x.has_class('chub-section')]
    band = main_el.find(cls='chub-band')
    if hero is None or len(secs) < 5:
        return None
    h1 = _t(hero.find(tag='h1'))
    stand = _t(hero.find(cls='chub-standfirst'))
    stamp = _t(hero.find(cls='chub-stamp'))
    diff, models, commercial, method, wrong = secs[:5]

    # the lead's sentence for each tool, read from the page
    lead = _t(diff.find(cls='lead'))
    said = {}
    for key, nm, _l, _c, _w, _p in HUB_TOOLS[:4]:
        m = re.search(r'(%s starts with [^.]*\.)' % re.escape(nm), lead)
        said[key] = m.group(1) if m else ''
    sl_ps = [_t(p) for p in diff.find(cls='chub-prose').find_all(tag='p')]
    said['sl'] = sl_ps[0].split('. ')[0] + '.' if sl_ps else ''
    cards = {}
    for a in models.find_all(cls='chub-card'):
        nm = _t(a.find(cls='chub-card__name'))
        rows = a.find(cls='chub-card__rows')
        bs = [_t(b) for b in rows.find_all(tag='b')] if rows is not None else []
        cards[nm] = (bs, _t(a.find(cls='chub-card__verdict')), a.attrs.get('href', ''))

    tabs, panels = [], []
    for k, (key, nm, logo, centre, word, page) in enumerate(HUB_TOOLS, 1):
        mark = ('<img src="%s%s%s" alt="" width="20" height="20" decoding="async">' % (rel, LOGOS, logo)) if logo else \
               '<span class="cx-hub__sl" aria-hidden="true">%s</span>' % s('target')
        tabs.append('<button type="button" role="tab" id="cx-ht-%d" aria-controls="cx-hp-%d" aria-selected="%s" tabindex="%d" class="cx-hub__tab">%s<span>%s</span></button>'
                    % (k, k, 'true' if k == 1 else 'false', 0 if k == 1 else -1, mark, _e(nm)))
        card = cards.get(nm) or cards.get(nm.rstrip('!'))
        if card:
            bs, verdict, href = card
            body = ('<p class="cx-hub__say">%s</p><p class="cx-hub__verdict">%s</p>'
                    '<p class="cx-hub__price"><span>They charge %s</span><span>Break-even %s</span></p>'
                    '<a class="cx-link" href="%s">Read the comparison</a>'
                    % (_e(said.get(key, '')), _e(verdict), _e(bs[0] if bs else ''), _e(bs[1] if len(bs) > 1 else ''), _a(href)))
        else:
            body = ('<p class="cx-hub__say">%s</p><p class="cx-hub__verdict">%s</p>'
                    % (_e(said.get(key, '')), _e(' '.join(sl_ps[0].split('. ')[1:]) if sl_ps else '')))
        panels.append('<div role="tabpanel" id="cx-hp-%d" aria-labelledby="cx-ht-%d" class="cx-hub__panel"%s>%s</div>'
                      % (k, k, '' if k == 1 else ' hidden', body))
    nodes = ''.join('<li class="cx-chain__node" data-node="%s"><span class="cx-chain__icon" aria-hidden="true">%s</span>'
                    '<span class="cx-chain__name">%s</span>%s</li>'
                    % (n, s(icn), _e(label), ''.join('<span class="cx-chain__word cx-chain__word--%s">%s</span>' % (key, _e(word))
                                                     for key, _nm, _l, centre, word, _p in HUB_TOOLS if n in centre and key != 'sl'))
                    for n, label, icn in CHAIN)
    stage = ('<div class="cx-hub" data-w2-tabs data-tab="1"><p class="cx-hub__q">What is each tool built to hold?</p>'
             '<div class="cx-hub__tabs" role="tablist" aria-label="Pick a tool">%s</div>'
             '<div class="cx-hub__body"><ol class="cx-chain" aria-label="The chain of product work">%s</ol><div class="cx-hub__panels">%s</div></div></div>'
             % (''.join(tabs), nodes, ''.join(panels)))
    H = [_hero(rel, 'Compare', h1, '<p>%s</p>' % _e(stand), stage, _close_ctas(main_el), stamp, 'cx-hero--hub')
         .replace(_crumb(rel, 'Compare'), _crumb(rel, 'Compare', ('Resources', 'resources/index.html')))]

    # 1: the main difference: the pull quote, the prose, then the three links proven by three details
    pull = _t(diff.find(cls='chub-pull'))
    figs = band.find_all(cls='chub-figure') if band is not None else []
    note = _t(band.find(cls='chub-band__note')) if band is not None else ''
    lens = [('assume-first', 'Assumptions in the FlowDesk demo product: raising the deflection rate from 28% to 45% while CSAT holds is '
             'marked “Evidence disagrees”; the next assumption, “No evidence found”.'),
            ('roadmap-now', 'The FlowDesk 2026 roadmap: the objective lane “Deflection quality”, with epic EP-1 “Retrieval-augmented '
             'deflection pipeline” in Now.'),
            ('kpi', 'KPI-11 “AI deflection rate” on the FlowDesk home page: 33 percent against a target of 45 percent, with its chart.')]
    trip = ''.join('<li class="cx-lens"><p class="cx-lens__word"><strong>%s</strong> %s</p>%s</li>'
                   % (_e(_t(f.find(cls='chub-figure__value'))), _e(_t(f.find(cls='meta'))), _crop(rel, lens[k][0], lens[k][1]))
                   for k, f in enumerate(figs[:3]))
    prose = ''.join('<p class="cx-p">%s</p>' % _inner(p) for p in diff.find(cls='chub-prose').find_all(tag='p'))
    H.append(_band(1, _t(diff.find(tag='h2')), '<blockquote class="cx-pull"><p>%s</p></blockquote>' % _e(pull), '', prose, '', True,
                   'cx-band--diff',
                   '<ol class="cx-lenses">%s</ol><p class="cx-lenses__note">%s %s</p>' % (trip, _e(note),
                                                                                          'Each detail is from %s.' % _demo_link()),
                   aside=_spine(s)))

    # 2: the product models: the cards, and where each price crosses ours
    ps = [p for p in models.find_all(tag='p') if p.has_class('chub-p')]
    grid = []
    pts = []
    for key, nm, logo, _c, _w, page in HUB_TOOLS[:4]:
        card = cards.get(nm) or cards.get(nm.rstrip('!'))
        if not card:
            continue
        bs, verdict, href = card
        num = re.search(r'(\d+)', bs[1] if len(bs) > 1 else '')
        unit = (bs[1].split()[-1] if len(bs) > 1 else '')
        if num:
            pts.append((int(num.group(1)), nm, logo, bs[1]))
        grid.append('<li class="cx-tool"><article class="cx-tool__card" aria-labelledby="cx-tool-%s"><h3 class="cx-tool__head" id="cx-tool-%s">'
                    '<img src="%s%s%s" alt="" width="24" height="24" decoding="async"><span class="cx-tool__name">%s</span></h3>'
                    '<p class="cx-tool__verdict">%s</p>'
                    '<dl class="cx-tool__meta"><div><dt>They charge</dt><dd>%s</dd></div><div><dt>Break-even</dt><dd>%s</dd></div></dl>'
                    '<a class="cx-tool__go" href="%s">Read the comparison<span class="sr-only"> with %s</span>%s</a></article></li>'
                    % (key, key, rel, LOGOS, logo, _e(nm), _e(verdict), _e(bs[0] if bs else ''), _e(bs[1] if len(bs) > 1 else ''),
                       _a(href), _e(nm), s('arrow-right')))
    links = [p for p in ps if p.find(tag='a') is not None]
    plain = [p for p in ps if p.find(tag='a') is None]
    # after the lanes: the method on the left, where to go next on the right (the links as logo chips)
    nxt = ''.join(_chips(p, rel, s) if re.match(r'\s*Compare specific', _t(p)) else '<p class="cx-p">%s</p>' % _inner(p) for p in links)
    after = ('<div class="cx-after"><div class="cx-after__main">%s</div><div class="cx-after__next">%s</div></div>'
             % (''.join('<p class="cx-after__say">%s%s</p>' % (s('scale') if k == 0 else '', _inner(p)) for k, p in enumerate(plain[1:])), nxt))
    H.append(_band(2, _t(models.find(tag='h2')), _lede(_inner(plain[0])) if plain else '',
                   '<ul class="cx-tools">%s</ul>%s' % (''.join(grid), _lanes(pts, rel)), '', '', False, 'cx-band--tools', after))

    # 3: commercial model: the words on the left, the two pricing models against the two team shapes on the right
    leads = [p for p in commercial.find_all(tag='p')]
    btn = commercial.find(cls='chub-ctas')
    H.append(_band(3, _t(commercial.find(tag='h2')), _lede(_inner(leads[0])) if leads else '',
                   '', ''.join('<p class="cx-p">%s</p>' % _inner(p) for p in leads[1:])
                   + ('<div class="cx-actions">%s</div>' % btn.inner_html().replace('btn--primary', 'btn--secondary') if btn is not None else ''),
                   '', True, 'cx-band--commercial', aside=_pricing_models(cards, s, rel)))

    # 4: how we write these comparisons: five rules
    mp = method.find(tag='p')
    rules = [li for li in method.find_all(tag='li')]
    icons = ['search', 'scale', 'rotate-ccw', 'check-circle', 'tag']
    H.append(_band(4, _t(method.find(tag='h2')), _lede(_inner(mp)),
                   '<ol class="cx-rules">%s</ol>' % ''.join('<li><span class="cx-rules__icon" aria-hidden="true">%s</span><p>%s</p></li>'
                                                            % (s(icons[k % 5]), _inner(li)) for k, li in enumerate(rules)),
                   '', '', False, 'cx-band--rules'))

    # 5: when Shorter Loop is the wrong choice
    wl = wrong.find(cls='lead')
    reasons = []
    for p in wrong.find_all(tag='p'):
        b = p.find(tag='b')
        if b is not None:
            rest = re.sub(r'^\s*<b>.*?</b>\s*', '', _inner(p), count=1, flags=re.S)
            reasons.append((_t(b), rest))
    H.append(_band(5, _t(wrong.find(tag='h2')), _lede(_inner(wl)),
                   '<ul class="cx-concede cx-concede--wrong">%s</ul>' % ''.join(
                       '<li class="cx-concede__item"><span class="cx-concede__icon" aria-hidden="true">%s</span><h3 class="cx-h3">%s</h3><p>%s</p></li>'
                       % (s('alert-triangle'), _e(a), b) for a, b in reasons), '', '', True, 'cx-band--concede'))
    return {'html': ''.join(H)}


# ------------------------------------------------------------------------------------------------ Ask an AI

def alternatives(main_el, rel, s):
    man = main_el.find(cls='compare-manifesto')
    tool = main_el.find(cls='compare-tool-section')
    recent = main_el.find(cls='compare-recent-section')
    if man is None or tool is None:
        return None
    h1 = _t(man.find(tag='h1'))
    body = [p for p in man.find(cls='compare-manifesto-body').find_all(tag='p')]
    texts = [_t(p) for p in body]
    form = tool.find(tag='form')
    disc = tool.find(cls='compare-disclaimer')
    t_title = _t(tool.find(cls='compare-tool-title'))
    t_sub = _t(tool.find(cls='compare-tool-subtitle'))
    ctas = _close_ctas(main_el)

    # hero: the manifesto, beside revenue and the outcome it should move
    pair = ('<figure class="cx-outcome">%s%s<figcaption><span class="cx-outcome__words">%s</span>%s</figcaption></figure>'
            % (_crop(rel, 'opp-titles', 'The opportunities list in the FlowDesk demo product: OPP-1 “Raise the deflection rate from 28 percent '
                     'to 45 percent”, then OPP-2 to OPP-5.', 'cx-outcome__back', eager=True),
               _crop(rel, 'kpi', 'KPI-11 “AI deflection rate” on the FlowDesk home page: 33 percent against a target of 45 percent.',
                     'cx-outcome__front', eager=True),
               'Outcome. Revenue. Value.', ' An opportunity, and the outcome it should move, in %s.' % _demo_link()))
    lede = '<p>%s</p>' % _inner(body[0])
    stage = pair
    H = [_hero(rel, 'Shorter Loop alternatives', h1, lede, stage, ctas, '', 'cx-hero--alt')]

    # the manifesto, as a short statement band
    rest = body[1:]
    q_idx = next((k for k, t in enumerate([_t(p) for p in rest]) if t.startswith('Why is there no comparison')), len(rest))
    lines = ''.join('<p class="cx-p">%s</p>' % _inner(p) for p in rest[:q_idx])
    why = rest[q_idx] if q_idx < len(rest) else None
    ans = rest[q_idx + 1] if q_idx + 1 < len(rest) else None
    H.append('<section class="cx-band cx-band--alt cx-band--manifesto" aria-labelledby="cx-why"><div class="cx-wrap cx-manifesto">'
             '<div class="cx-manifesto__lines">%s</div><div class="cx-manifesto__why"><h2 id="cx-why" class="cx-h2">%s</h2>'
             '<p class="cx-statement">%s</p></div></div></section>'
             % (lines, _e(_t(why)) if why is not None else '', _inner(ans).replace('<em>', '').replace('</em>', '') if ans is not None else ''))

    # the form, moved as it is, in a sentence card
    H.append('<section class="cx-band cx-band--ask" id="cx-ask" aria-labelledby="cx-ask-h"><div class="cx-wrap cx-ask">'
             '<div class="cx-ask__head"><h2 id="cx-ask-h" class="cx-h2">%s</h2><p class="cx-lede">%s</p></div>'
             '<div class="cx-ask__card" data-cx-slot="form"></div><div class="cx-ask__disc" data-cx-slot="disc"></div></div></section>'
             % (_e(t_title), _e(t_sub)))
    keep = [('form', form)]
    if disc is not None:
        keep.append(('disc', disc))

    # recent comparisons: a conversation wall
    if recent is not None:
        cards = []
        for c in recent.find_all(cls='compare-query-card'):
            vs = _t(c.find(cls='compare-query-competitor'))
            prov = c.find(cls='compare-query-provider')
            dot = prov.find(cls='w2-dot') if prov is not None else None
            when = _t(c.find(cls='compare-query-time'))
            q = _t(c.find(cls='compare-query-question'))
            r = c.find(cls='compare-query-response')
            cards.append('<li class="cx-chat"><p class="cx-chat__meta"><span class="cx-chat__vs">%s</span><span class="cx-chat__when">%s</span></p>'
                         '<p class="cx-chat__q">%s</p><div class="cx-chat__a"><p class="cx-chat__who">%s%s</p><p class="cx-chat__text">%s</p></div></li>'
                         % (_e(vs), _e(when), _e(q), dot.html() if dot is not None else '', _e(_t(prov).strip()),
                            _inner(r).replace('\n', ' ') if r is not None else ''))
        H.append('<section class="cx-band" aria-labelledby="cx-recent"><div class="cx-wrap"><div class="cx-head"><h2 id="cx-recent" class="cx-h2">%s</h2>'
                 '<p class="cx-lede">%s</p></div><ul class="cx-chats">%s</ul></div></section>'
                 % (_e(_t(recent.find(cls='compare-recent-title'))), _e(_t(recent.find(cls='compare-recent-subtitle'))), ''.join(cards)))
    return {'html': ''.join(H), 'keep': keep}
