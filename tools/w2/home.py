"""The home page below the logos, reorganised with the Angular app's own patterns.

Each function takes the page's <main> and rebuilds one section in place: a short head (overline, title,
one sentence), then the section's content arranged so it reads at a glance, with the copy's live pieces
moved in whole (the feature tours, Sage's session, the integrity loop, the price, the method loop, the
reviews and the integration logos). The long versions live on the capability, pricing and solution
pages, which each section links to.

The look is web2.css section 11, the behaviour site.js "home sections". It borrows only what the app has:
  .hs__head       the app's page head: overline, title and one line left, an action right
  .hs-tabs        the app's tab row (.sl-tab-row): 13px labels, brand underline, a count badge
  .hs-seg         the app's segmented switch (.sl-seg): a 32px control, the chosen item in brand tint
  .hs-chip        the app's filter chip (.sl-chip)
  .hs-card        the app's card (.sl-card): surface, hairline border, large radius
  .hs-tag         the app's quiet tag (.sl-tag)
"""
import re

from . import dom


def _txt(n):
    return re.sub(r'\s+', ' ', n.text_content()).strip() if n is not None else ''


def _section(main_el, starts):
    """The <section> whose first h2 starts with `starts`."""
    for sec in main_el.find_all(tag='section'):
        h = sec.find(tag='h2')
        if h is not None and _txt(h).startswith(starts):
            return sec
    return None


def _build(html, parts=None):
    """One element from `html`; each <i data-part="name"></i> in it is replaced by parts[name]."""
    node = next(n for n in dom.raw(html) if not n.is_text)
    for name, moved in (parts or {}).items():
        slot = node.find(lambda n: n.attrs.get('data-part') == name)
        if moved is None:
            slot.remove()
        else:
            moved.remove()
            slot.replace_with(moved)
    return node


def _head(eyebrow, title, lede='', title_id='', aside=''):
    """The app's page head: overline, title and one line on the left; `aside` (an action) on the right."""
    return ('<header class="hs__head"><div class="hs__head-text"><p class="hs__eyebrow">%s</p>'
            '<h2 class="hs__title"%s>%s</h2>%s</div>%s</header>'
            % (eyebrow, ' id="%s"' % title_id if title_id else '', title,
               '<p class="hs__lede">%s</p>' % lede if lede else '',
               '<div class="hs__head-aside">%s</div>' % aside if aside else ''))


def _sentence(s):
    """'Product Strategy' and 'DISCOVERY' as the app writes labels: sentence case."""
    s = s.strip()
    return s[:1].upper() + s[1:].lower() if s else s


def _tabs(prefix, labels, cls='hs-tabs', item='hs-tabs__tab', attr='data-tab', label=''):
    """A tablist; panels carry ids `<prefix>-panel-N` and are labelled by `<prefix>-tab-N`."""
    return ('<div class="%s" role="tablist" aria-label="%s">%s</div>'
            % (cls, label, ''.join(
                '<button type="button" class="%s" role="tab" id="%s-tab-%d" aria-controls="%s-panel-%d" '
                'aria-selected="%s" tabindex="%d" %s>%s</button>'
                % (item, prefix, i, prefix, i, 'true' if i == 0 else 'false', 0 if i == 0 else -1, attr, text)
                for i, text in enumerate(labels))))


def _panel(prefix, i, inner, attr='data-tab-panel', cls=''):
    return ('<div class="%s" role="tabpanel" id="%s-panel-%d" aria-labelledby="%s-tab-%d" %s>%s</div>'
            % (cls, prefix, i, prefix, i, attr, inner))


# ---- 1. Product theater: the comparison, with the agents layer one switch away -------------------------

def theater(main_el):
    """Owner, 2026-12-13 (from the owner's mock-up, then made lighter): the five fixes as a list that opens one at a
    time, beside a FlowDesk strategy board. The open fix lights the records that do it (the rest stay as outlines)
    and one card under the board holds the proof. "Show what agents add" sits on the board's toolbar and brings an
    amber notice into the app. The board is a picture (aria-hidden): every word it illustrates is in the list."""
    sec = _section(main_el, 'Free your team from product theater.')
    if sec is None:
        return
    items = []
    for row in (r for r in sec.find_all(cls='vs-cols__row') if not r.has_class('vs-cols__head')):
        cells = {c: row.find(cls='vs-cols__cell--' + c) for c in ('problem', 'middle', 'solution')}
        title = lambda c: cells[c].find(cls='vs-cols__title').inner_html().strip() if cells[c] is not None else ''
        agents = cells['middle']
        items.append((title('solution'), title('problem'),
                      _txt(agents.find(cls='vs-cols__body') or agents) if agents is not None else ''))
    lis = []
    for i, (fix, problem, agents) in enumerate(items):
        low = problem[:1].lower() + problem[1:] if problem[1:2].islower() else problem
        lis.append(
            '<li class="th__item%s">'
            '<h3 class="th__q"><button type="button" class="th__tab" id="th-tab-%d" aria-expanded="%s" aria-controls="th-more-%d">'
            '<span class="th__tab-t">%s</span><span class="th__tab-w" aria-hidden="true">%s</span></button></h3>'
            '<div class="th__more" id="th-more-%d" role="region" aria-labelledby="th-tab-%d">'
            '<p class="th__instead">Instead of <s>%s</s></p>%s</div></li>'
            % (' is-on' if i == 0 else '', i, 'true' if i == 0 else 'false', i, fix, fix, i, i, low,
               '<p class="hs-vs__agents th__agents"><span class="hs-vs__agents-label">With agents</span> %s</p>' % agents
               if agents else ''))
    switch = ('<button type="button" class="hs-switch th__switch" role="switch" aria-checked="false" aria-controls="hs-vs-rows" data-agents hidden>'
              '<span class="hs-switch__track" aria-hidden="true"><span class="hs-switch__thumb"></span></span>'
              'Show what agents add</button>')
    copy = ('<div class="th__copy"><h2 class="hs__title" id="hs-theater-title">Free your team from product theater.</h2>'
            '<p class="hs__lede">Roadmaps, reviews and status decks turn into theater when keeping up appearances replaces '
            'deciding and learning. Adding agents makes it worse.</p>'
            '<ol class="th__list" id="hs-vs-rows" aria-label="What Shorter Loop does instead of product theater">%s</ol></div>'
            % ''.join(lis))
    new = _build('<section class="hs hs-theater th" aria-labelledby="hs-theater-title"><div class="hs__inner th__grid">%s%s'
                 '</div></section>' % (copy, _stage(items, switch)))
    sec.replace_with(new)


# The board is FlowDesk, the sample product (the same records as the app shots in Explore). Each record lights for
# the fixes it shows (the numbers in `on`).
TH_CARDS = (
    ('feedback', 'Feedback', 'ISSUE-1', 'Deflection engine quoted the wrong refund policy', 'Pain point &#183; 7 votes', '1 4'),
    ('objective', 'Objective', 'OBJ-1', 'Increase the AI deflection rate', 'Alignment &#183; High', '0'),
    ('opportunity', 'Opportunity', 'OPP-1', 'Raise the deflection rate from 28 percent to 45 percent', '280 opp score', '0 1'),
    ('solution', 'Solution', 'SOL-1', 'AI deflection engine v2 on a retrieval-augmented pipeline', '60 RICE', '0 2'),
    ('experiment', 'Experiment', 'EXP-1', 'Auto-send at a 0.88 confidence threshold on five accounts', 'Prototype test &#183; Planned', '2'),
    ('backlog', 'Backlog', 'EP-1', 'Retrieval-augmented deflection pipeline', 'Healthy', '0'),
)


def _stage(items, switch):
    cards = ''.join('<div class="th__card th__card--%s" data-on="%s"><p class="th__card-top"><span class="th__type">%s</span>'
                    '<span class="th__key">%s</span></p><p class="th__card-title">%s</p><p class="th__card-meta">%s</p>%s</div>'
                    % (kind, on, label, key, title, meta,
                       '<span class="th__flag">Evidence disagrees</span>' if kind == 'solution' else '')
                    for kind, label, key, title, meta, on in TH_CARDS)
    kpi = ('<div class="th__card th__card--kpi" data-on="3"><p class="th__card-top"><span class="th__type">KPI</span>'
           '<span class="th__key">KPI-11</span></p><p class="th__kpi"><span>AI deflection rate</span><b>33%</b>'
           '<span class="th__kpi-to">target 45%</span><span class="th__kpi-up">+2 vs prev</span></p>'
           '<span class="th__meter"><span class="th__meter-fill"></span><span class="th__meter-goal"></span></span></div>')
    chain = '<span class="th__chain">%s</span>' % '<span class="th__arrow">&#8594;</span>'.join(
        '<span class="th__chip">%s</span>' % k for k in ('EP-1', 'SOL-1', 'OPP-1', 'OBJ-1'))
    proofs = (
        ('Traced to the goal', chain),
        ('Worth solving', '<span class="th__row"><span class="th__chip">OPP-1</span>280 opp score</span>'
                          '<span class="th__row"><span class="th__chip">ISSUE-1</span>7 votes</span>'),
        ('<span class="th__state">Evidence disagrees</span>', '<span class="th__quote">We can raise the deflection rate from 28% '
                          'to 45% while average CSAT stays at or above 4.2/5.</span>'),
        ('Checked against the KPI', '<span class="th__chain"><span class="th__chip">EP-1</span><span class="th__arrow">&#8594;</span>'
                                    '<span class="th__chip">KPI-11</span></span><span class="th__row">33% against a 45% target</span>'),
        ('Based on', '<span class="th__row"><span class="th__chip">ISSUE-1</span>Deflection engine quoted the wrong refund policy</span>'
                     '<span class="th__row"><span class="th__chip">ISSUE-2</span>Two agents sent different answers to one customer</span>'),
    )
    proof = ''.join('<div class="th__note" data-th-for="%d"><p class="th__proof-top"><svg class="th__mark" '
                    'viewBox="0 0 32 20"><use href="#logo-mark"></use></svg>%s</p><div class="th__proof-body">%s</div></div>'
                    % (i, head, body) for i, (head, body) in enumerate(proofs))
    alerts = ''.join('<p class="th__alert" data-th-for="%d"><svg class="th__alert-icon" viewBox="0 0 20 20"><path d="M10 3 2 17h16z'
                     'M10 8v4M10 14.5v.5"/></svg><span><b>With agents</b> %s</span></p>' % (i, ag)
                     for i, (_, _, ag) in enumerate(items) if ag)
    return ('<div class="th__stage" data-th-stage data-step="0"><div class="th__app">'
            '<div class="th__bar"><p class="th__crumb" aria-hidden="true"><span class="th__logo"><svg viewBox="0 0 32 20">'
            '<use href="#logo-mark"></use></svg></span><span class="th__ws">FlowDesk</span><span class="th__sep">/</span>'
            '<span class="th__page">Strategy builder</span></p>%s</div>'
            '<div class="th__alerts" aria-hidden="true"><div class="th__alerts-in">%s</div></div>'
            '<div class="th__board" aria-hidden="true">%s%s</div></div>'
            '<div class="th__notes" aria-hidden="true">%s</div></div>' % (switch, alerts, cards, kpi, proof))


# ---- 2. Explore: the app's tab row, one tab per capability --------------------------------------------

CAPABILITIES = ('Decide what’s worth building.', 'Find the problems that matter.', 'Ship smaller bets. Learn faster.')


def explore(main_el):
    intro = _section(main_el, 'Everything your product team does, backed by reasoning.')
    caps = [_section(main_el, h) for h in CAPABILITIES]
    if intro is None or None in caps:
        return
    labels = []
    for sec in caps:
        first = sec.find(cls='lb-feature-tour')
        count = len(first.find_all(cls='lb-feature-tour__tab')) if first is not None else 0
        labels.append('%s<span class="hs-tabs__count">%d</span>' % (_sentence(_txt(sec.find(cls='eyebrow'))), count)
                      if count else _sentence(_txt(sec.find(cls='eyebrow'))))
    new = _build(
        '<section class="hs hs-explore"><div class="hs__inner">%s<div class="xp" data-xp>%s%s</div></div></section>'
        % (_head('Explore Shorter Loop', 'Everything your product team does, backed by reasoning.',
                 'Discovery, strategy, roadmaps and delivery, with the evidence, assumptions and decisions connected.'),
           _tabs('xp', labels, attr='data-xp-tab', label='Explore Shorter Loop'),
           ''.join(_panel('xp', i, '', attr='data-xp-panel', cls='xp__panel') for i in range(len(caps)))))
    slots = new.find_all(lambda n: 'data-xp-panel' in n.attrs)
    assert len(slots) == len(caps)
    for sec, slot in zip(caps, slots):
        for child in list(sec.children):
            slot.append(child)
        sec.remove()
        # under the section's title and its tab, each capability's title is a subheading
        for h in slot.find_all(tag='h2'):
            h.tag = 'h3'
    intro.replace_with(new)


# ---- 3. Sage -----------------------------------------------------------------------------------------

def sage(main_el):
    sec = _section(main_el, 'Sage helps you investigate')
    if sec is None:
        return
    traits = ''.join('<li><strong>%s</strong><span>%s</span></li>'
                     % (li.find(cls='lb-list__text').inner_html().strip(), li.find(cls='lb-list__desc').inner_html().strip())
                     for li in sec.find_all(cls='lb-list__item'))
    new = _build(
        '<section class="hs hs-sage"><div class="hs__inner hs-sage__grid"><div class="hs-sage__intro">%s'
        '<ul class="hs-sage__traits">%s</ul></div><div class="hs-sage__demo"><i data-part="demo"></i></div>'
        '</div></section>'
        % (_head('Sage', 'Sage pushes back when the evidence is missing.',
                 'Ask what matters, what changed or what to do next. Sage compares the evidence, makes a '
                 'recommendation and shows the reasoning behind it.'), traits),
        {'demo': sec.find(cls='sage-widget')})
    # the session's own subheads follow the section's h2 (they were h4, a level skipped); home.css keeps their look
    for h in new.find_all(tag='h4'):
        h.tag = 'h3'
        h.add_class('hs-sage__sub')
    sec.replace_with(new)


# ---- 4. Product integrity: the three steps beside the head, the loop across the page ------------------

def integrity(main_el):
    sec = _section(main_el, 'When what you know changes')
    if sec is None:
        return
    new = _build(
        '<section class="hs hs-integrity"><div class="hs__inner"><div class="hs-integrity__top">%s'
        '<ol class="hs-integrity__steps"><li><b>Assumptions</b><span>under every plan</span></li>'
        '<li><b>New evidence</b><span>from research, feedback, documents and product data</span></li>'
        '<li><b>Checked again</b><span>and each plan’s status updated</span></li></ol></div>'
        '<div class="hs-card hs-integrity__viz"><i data-part="viz"></i></div></div></section>'
        % _head('Product integrity', 'When what you know changes, does your roadmap change with it?',
                'Each decision stays connected to the evidence behind it, so you see which plans still hold up and '
                'which need another look.'),
        {'viz': sec.find(cls='lb-viz')})
    # the loop's own eyebrow and title would repeat the head above it (build.py: ?embed)
    for fr in new.find_all(tag='iframe'):
        src = fr.attrs.get('src', '')
        if 'assets/vis/' in src and '?' not in src:
            fr.attrs['src'] = src.replace('#', '?embed#', 1) if '#' in src else src + '?embed'
    sec.replace_with(new)


# ---- 5. Pricing: the price, who it covers, what a product holds; then what counts as a product ---------

ROLES = (('Support', 'brings evidence', None), ('Product', 'makes choices', 'product makes choices'),
         ('Engineering', 'shapes the work', None), ('Leadership', 'understands the bet',
                                                    'leadership needs to understand the bet'))


TRIAL_PLANS = {'annual': 'oneplan-USD-Yearly', 'monthly': 'oneplan-USD-Monthly'}


def pricing(main_el):
    sec = _section(main_el, 'One price per product.')
    if sec is None:
        return
    anchors = {_txt(a): a for a in sec.find(cls='lead').find_all(tag='a')}
    roi = next((a for t, a in anchors.items() if 'return on investment' in t), None)

    def role_text(words, link_text):
        a = anchors.get(link_text)
        if a is None:
            return words
        return '<a class="hs-link" href="%s">%s</a>' % (a.attrs.get('href', '#'), words)

    roles = ''.join('<li><span class="hs-loop__icon">%s</span><b>%s</b><span>%s</span></li>'
                    % (_icon(name), name, role_text(words, link)) for name, words, link in ROLES)

    # both prices on view, the annual one first and marked as the pick (the copy kept them as two states of a switch)
    plans = []
    states = sec.find(cls='w2-states')
    for st in (states.find_all(lambda n: 'data-w2-state' in n.attrs) if states is not None else []):
        on = st.find(lambda n: n.tag == 'button' and n.has_class('on'))
        save = st.find(cls='pricing-save')
        saving = _txt(save) if save is not None and 'hidden' not in save.attrs.get('style', '') else ''
        # each plan is a radio: picking one points "Start free trial" at the app's trial for that plan
        # (register?startTrialFor=<plan>; the plan keys are the app's PRICING_PLANS / the backend's PLAN_TYPES)
        key = TRIAL_PLANS.get(_txt(on).lower(), TRIAL_PLANS['annual'])
        plans.append('<label class="hs-plan"><input class="hs-plan__radio" type="radio" name="hs-plan" value="%s"%s>'
                     '<span class="hs-plan__name"><b>%s</b>%s</span>'
                     '<span class="hs-plan__price"><span class="hs-plan__cur">$</span>%s</span>'
                     '<span class="hs-plan__per">%s</span></label>'
                     % (key, ' checked' if key == TRIAL_PLANS['annual'] else '', _txt(on),
                        '<span class="hs-tag hs-tag--ok">%s</span>' % saving if saving else '',
                        _txt(st.find(cls='pricing-figure')), _txt(st.find(cls='pricing-per'))))
    plan_label = _txt(states.find(cls='pricing-plan')) if states is not None else 'Product based pricing'

    card_sec = None
    for s in main_el.find_all(tag='section'):
        t = s.find(cls='lb-card__title')
        if t is not None and _txt(t) == 'What counts as a product?':
            card_sec = s
    body = card_sec.find(cls='lb-card__body') if card_sec is not None else None
    workspace, holds, examples = '', [], []
    if body is not None:
        paras = [p for p in body.find_all(tag='p') if _txt(p)]
        workspace = next((_txt(p) for p in paras if p.find(tag='strong') is None), '')
        m = re.search(r'Its (.+?) all belong to that product', workspace)
        if m:
            holds = [w.strip() for w in re.split(r',\s*(?:and\s+)?|\s+and\s+', m.group(1)) if w.strip()]
        for tr in body.find_all(tag='tr'):
            tds = tr.find_all(tag='td')
            if len(tds) == 3:
                examples.append((_txt(tds[0]), _txt(tds[1]),
                                 [_sentence_first(x) for x in re.split(r',\s*', _txt(tds[2])) if x.strip()]))
    holds_html = ''.join('<li class="hs-tag">%s</li>' % _sentence_first(w) for w in holds)

    ex_tabs = _tabs('hs-ex', [c for c, _, _ in examples], cls='hs-seg', item='hs-seg__item',
                    attr='data-example-tab', label='Example company')
    ex_panels = ''.join(_panel('hs-ex', i,
                               '<div class="hs-product__row"><p class="hs-product__label">One product</p>'
                               '<p class="hs-product__box hs-product__box--one">%s</p></div>'
                               '<div class="hs-product__row"><p class="hs-product__label">%d separate products</p>'
                               '<ul class="hs-product__many">%s</ul></div>'
                               % (one, len(many), ''.join('<li class="hs-product__box">%s</li>' % x for x in many)),
                               attr='data-example-panel', cls='hs-product__compare')
                        for i, (_, one, many) in enumerate(examples))

    for a in sec.find(cls='pricing-cta').find_all(tag='a') if sec.find(cls='pricing-cta') is not None else []:
        a.children[:] = [dom.raw(_sentence(_txt(a)))[0]]
        href = a.attrs.get('href', '')
        if href.rstrip('/').endswith('/register'):
            a.attrs['href'] = '%s?startTrialFor=%s' % (href, TRIAL_PLANS['annual'])
            a.attrs['data-trial'] = None
    new = _build(
        '<section class="hs hs-pricing"><div class="hs__inner">%s'
        '<div class="hs-card hs-price">'
        '<div class="hs-price__plan"><p class="hs-price__label" id="hs-plans-label">%s</p>'
        '<div class="hs-plans" role="radiogroup" aria-labelledby="hs-plans-label">%s</div><i data-part="cta"></i></div>'
        '<div class="hs-price__team"><p class="hs-price__label">Everyone who works on the product, no seat fees</p>'
        '<ul class="hs-price__roles">%s</ul></div>'
        '<div class="hs-price__foot">%s%s</div>'
        '</div>'
        '<div class="hs-product">'
        '<div class="hs-product__rule"><h3>What counts as a product?</h3>'
        '<p>It is a product if it has its own:</p>'
        '<ul class="hs-product__checks"><li>customers</li><li>goals</li><li>roadmap</li></ul>'
        '<p class="hs-product__note">Nothing in one product can be seen or used from another.</p></div>'
        '<div class="hs-product__examples" data-examples>%s%s</div>'
        '</div></div></section>'
        % (_head('Pricing', 'One price per product. Everyone who works on it can join.',
                 'You pay per product, not per seat, so the whole team works in the same system.'),
           _sentence(plan_label), ''.join(plans), roles,
           '<div class="hs-price__holds"><p class="hs-price__label">Each product holds its own</p><ul>%s</ul></div>'
           % holds_html if holds_html else '',
           '<p class="hs-price__roi">Weighing the cost? <a class="hs-link" href="%s">How to think about return on '
           'investment</a></p>' % roi.attrs.get('href', '#') if roi is not None else '',
           ex_tabs if examples else '', ex_panels),
        {'cta': sec.find(cls='pricing-cta')})
    sec.replace_with(new)
    if card_sec is not None:
        card_sec.remove()


def _sentence_first(s):
    s = s.strip()
    return s[:1].upper() + s[1:]


# ---- 6. Opinionated: your method runs through one loop; your operating model, before and after ---------

# Line icons for the home sections (24px grid, 2px stroke, round joins: the icon set the app uses)
STEP_ICONS = {
    'Support': '<path d="M4 14v-3a8 8 0 0 1 16 0v3"/><path d="M18 19a2 2 0 0 1-2 2h-3"/>'
               '<rect x="3" y="13" width="4" height="6" rx="1.5"/><rect x="17" y="13" width="4" height="6" rx="1.5"/>',
    'Product': '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
    'Engineering': '<path d="M8 8l-4 4 4 4"/><path d="M16 8l4 4-4 4"/><path d="M14 5l-4 14"/>',
    'Leadership': '<path d="M4 18l6-6 4 4 6-8"/><path d="M15 8h5v5"/>',
    'Decision': '<path d="M12 3v18"/><path d="M5 7h11l3 3-3 3H5z"/>',
    'Outcome': '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="0.5"/>',
    'Evidence': '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>',
    'Adjust': '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
}


def _icon(name):
    return ('<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>' % STEP_ICONS.get(name, ''))


def method(main_el):
    sec = _section(main_el, 'Most product decisions are made before')
    if sec is None:
        return
    loop = sec.find(cls='method-loop')
    methods = [_txt(li) for li in loop.find(cls='method-loop__methods').find_all(tag='li')] if loop is not None else []
    labels = [_txt(t) for t in loop.find_all(cls='method-loop__label')] if loop is not None else []
    # the diagram broke each description into lines (tspans): join them with a space
    details = [' '.join(_txt(ts) for ts in t.find_all(tag='tspan')) or _txt(t)
               for t in loop.find_all(cls='method-loop__detail')] if loop is not None else []
    hub = ' '.join(_txt(loop.find(cls=c)) for c in ('method-loop__hub-title', 'method-loop__hub-detail')) \
        if loop is not None else 'Shorter Loop links every step'
    steps = ''.join('<li class="hs-loop__step"><span class="hs-loop__icon">%s</span><b>%s</b><span>%s</span></li>'
                    % (_icon(n), n, d) for n, d in zip(labels, details))

    names, panels = [], []
    for i, card in enumerate(sec.find_all(cls='lb-card--linked')):
        name = _txt(card.find(cls='lb-card__title'))
        now = card.find(cls='lb-card__subtitle')
        fix = card.find(cls='lb-card__desc')
        names.append(name)
        panels.append(_panel('hs-model', i,
                             '<p class="hs-models__when">Today</p><p class="hs-models__now"><s>%s</s></p>'
                             '%s<a class="hs__more" href="%s">How it works for %s teams</a>'
                             % (now.inner_html().strip() if now is not None else '',
                                '<p class="hs-models__when hs-models__when--fix">With Shorter Loop</p>'
                                '<p class="hs-models__fix">%s</p>' % fix.inner_html().strip() if fix is not None else '',
                                card.attrs.get('href', '#'),
                                name.lower() if name != 'Product-led growth' else 'product-led'),
                             attr='data-model-panel', cls='hs-models__panel'))
    new = _build(
        '<section class="hs hs-method"><div class="hs__inner">%s'
        '<div class="hs-card hs-method__card">'
        '<div class="hs-method__loop"><p class="hs-price__label">Your method</p>'
        '<ul class="hs-loop__methods">%s</ul>'
        '<p class="hs-loop__into">Each one runs through the same loop</p>'
        '<div class="hs-loop"><ol class="hs-loop__steps" aria-label="%s">%s</ol>'
        '<p class="hs-loop__back" aria-hidden="true"><span>%s</span></p></div></div>'
        '<div class="hs-models" data-models><p class="hs-price__label">Your operating model</p>%s'
        '<div class="hs-models__panels">%s</div></div>'
        '</div></div></section>'
        % (_head('Opinionated? Heck yeah!', 'Decisions are made before you can know if they’re right. What matters is '
                 'how soon you find out.',
                 'Opinionated? Heck yeah! Continuous discovery, OSTs, RICE, Scrum, Shape Up or your own way: use '
                 'whatever helps.'),
           ''.join('<li class="hs-tag">%s</li>' % m for m in methods),
           hub + ': ' + ', '.join(labels) + ', and round again', steps, hub,
           _tabs('hs-model', names, cls='hs-chips', item='hs-chip', attr='data-model-tab', label='Operating model'),
           ''.join(panels)))
    sec.replace_with(new)


# ---- 7. Reviews, 8. Integrations, 9. The last call ---------------------------------------------------

def reviews(main_el):
    """The copy's ticker (each review twice, one review twice more) becomes a reader: every reviewer listed once,
    the chosen review in full beside the list."""
    sec = main_el.find(cls='social-proof-section')
    if sec is None:
        return
    items, seen = [], set()
    for card in sec.find_all(cls='testimonial-card'):
        title = _txt(card.find(cls='testimonial-card__title'))
        who = _txt(card.find(cls='author-name'))
        if (title, who) in seen:
            continue
        seen.add((title, who))
        src = card.find(cls='testimonial-card__source')
        source = _txt(src.find(tag='span')) if src is not None else ''
        stars = card.find(cls='testimonial-card__stars')
        rating = (stars.attrs.get('aria-label') or '').split('/')[0] if stars is not None else ''
        text = card.find(cls='testimonial-text')
        paras = [p for p in text.find_all(tag='p') if not p.has_class('testimonial-card__title')] if text else []
        body = ''.join('<p>%s</p>' % p.inner_html().strip() for p in paras)
        items.append((who, source, rating, title, body))

    def stars_html(r):
        try:
            v = float(r)
        except ValueError:
            return ''
        return ('<span class="hs-stars hs-stars--%s" role="img" aria-label="Rated %s out of 5">\u2605\u2605\u2605\u2605\u2605</span>'
                % ('45' if v < 5 else '5', ('%g' % v)))

    labels = ['<span class="hs-rev__row"><b>%s</b>%s</span><span class="hs-rev__title">%s</span>'
              % (who, stars_html(r), title) for who, _, r, title, _ in items]
    panels = ''.join(_panel('hs-rev', i,
                            '<p class="hs-rev__meta"><span class="hs-tag">%s</span>%s<span>%s</span></p>'
                            '<p class="hs-rev__quote">\u201c%s\u201d</p><div class="hs-rev__body">%s</div>'
                            '<div class="hs-rev__foot"><p class="hs-rev__who">%s<span>Review on %s</span></p>%s</div>'
                            % (src, stars_html(r), '%g / 5' % float(r) if r else '', title, body, who, src,
                               '<button type="button" class="hs-rev__next" data-review-next aria-controls="hs-rev-panel-%d">'
                               'Next review</button>' % ((i + 1) % len(items)) if len(items) > 1 else ''),
                            attr='data-review-panel', cls='hs-rev__panel')
                     for i, (who, src, r, title, body) in enumerate(items))
    new = _build(
        '<section class="hs hs-reviews"><div class="hs__inner">%s'
        '<div class="hs-card hs-rev" data-reviews>%s<div class="hs-rev__panels">%s</div></div></div></section>'
        % (_head('Reviews', 'What product teams say about Shorter Loop.',
                 '%d reviews from %s, in the reviewers’ own words.'
                 % (len(items), ' and '.join(sorted({it[1] for it in items}, key=lambda x: -sum(it[1] == x for it in items))))),
           _tabs('hs-rev', labels, cls='hs-rev__list', item='hs-rev__item', attr='data-review-tab',
                 label='Reviewers'), panels))
    lst = new.find(cls='hs-rev__list')
    if lst is not None:
        lst.attrs['aria-orientation'] = 'vertical'
    sec.replace_with(new)


def integrations(main_el):
    sec = _section(main_el, 'Connect the systems where product context already lives.')
    if sec is None:
        return
    all_link = sec.find(lambda n: n.tag == 'a' and 'integrations' in n.attrs.get('href', ''))
    figures = re.findall(r'(\d+\+)\s+([^,.]+?)(?:,| and |\.)', _txt(sec.find(cls='rt-p--large')) + '.')
    stats = ''.join('<li><b>%s</b><span>%s</span></li>' % (n, w.strip()) for n, w in figures)
    if all_link is not None:
        all_link.children[:] = []
        all_link.append(dom.raw('See all integrations')[0])
        all_link.attrs['class'] = 'hs__more'
    new = _build(
        '<section class="hs hs-integrations"><div class="hs__inner">%s<i data-part="grid"></i></div></section>'
        % _head('Integrations', 'Connect the systems where product context already lives.',
                'Support conversations, research, customer data and delivery work, in the same decision context.',
                aside='<ul class="hs-integrations__stats">%s</ul><i data-part="all"></i>' % stats),
        {'grid': sec.find(cls='home-logo-grid'), 'all': all_link})
    sec.replace_with(new)


def last_call(main_el):
    sec = main_el.find(cls='final-cta-section')
    if sec is None:
        return
    partner = sec.find(lambda n: n.tag == 'a' and 'design-partner' in n.attrs.get('href', ''))
    buttons = sec.find(cls='final-cta-buttons')
    if buttons is not None:
        for a in buttons.find_all(tag='a'):
            a.attrs['class'] = re.sub(r'btn--white', 'btn--primary',
                                      re.sub(r'btn--outline-white', 'btn--secondary', a.attrs.get('class', '')))
    new = _build(
        '<section class="hs hs-cta"><div class="hs__inner"><div class="hs-card hs-cta__card">'
        '<div class="hs-cta__text"><p class="hs__eyebrow">Your next bet</p>'
        '<h2 class="hs__title">Try Shorter Loop on a <s class="hs-cta__strike">hunch</s> real product decision.</h2>'
        '<p class="hs__lede">Bring the evidence you already have and see what to do next, without rebuilding the context.</p>'
        '</div><div class="hs-cta__act"><i data-part="buttons"></i><i data-part="trust"></i>'
        '<p class="hs__note">Want to help shape what comes next? <i data-part="partner"></i>.</p></div>'
        '</div></div></section>',
        {'buttons': buttons, 'trust': sec.find(cls='trust-signals'), 'partner': partner})
    sec.replace_with(new)


def apply(main_el):
    theater(main_el)
    explore(main_el)
    sage(main_el)
    integrity(main_el)
    pricing(main_el)
    method(main_el)
    from . import reviews as RV  # the reviews wall (tools/w2/reviews.py); home.reviews() is no longer used
    RV.apply(main_el, _head, _build)
    integrations(main_el)
    last_call(main_el)
    from . import home_demo  # the live demo band and hero link (owner, 2026-12-13)
    home_demo.apply(main_el, _head)
    hero_tidy(main_el)
    stage(main_el)
    register(main_el)


# ---- The redesign (owner, 2026-12-13): the story's order, and the register that follows the reader -----------
# Each section keeps its words; the small label that sat above its heading becomes its entry in "On this page",
# a bar under the header that marks where the reader is (assets/js/home.js; assets/css/pages/home.css).

REGISTER = (
    ('hs-theater', 'theater', 'Product theater'),
    ('hs-explore', 'explore', 'Explore'),
    ('hs-sage', 'sage', 'Sage'),
    ('hs-integrity', 'integrity', 'Product integrity'),
    ('hs-integrations', 'integrations', 'Integrations'),
    ('hs-live', 'workspaces', 'Sample workspaces'),
    ('hs-method', 'method', 'Your method'),
    ('hs-reviews', 'reviews', 'Reviews'),
    ('hs-pricing', 'pricing', 'Pricing'),
)


CHECK = ('<svg class="hs-check" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" '
         'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 5 5L20 7"/></svg>')


def hero_tidy(main_el):
    """The category becomes the lede's first sentence (no label above the h1); the last call's trust lines get drawn
    ticks instead of a typed check mark, and its buttons the large size of the hero's."""
    hero = main_el.find(cls='hero')
    cat = hero.find(cls='hero__category') if hero is not None else None
    lead = hero.find(cls='hero__lead') if hero is not None else None
    if cat is not None and lead is not None:
        name = _txt(cat).rstrip('.')
        cat.remove()
        lead.insert(0, next(n for n in dom.raw('<strong class="hero__lead-name">%s.&#32;</strong>' % name) if not n.is_text))
    cta = main_el.find(cls='hs-cta')
    if cta is None:
        return
    for sig in cta.find_all(cls='trust-signal'):
        words = _txt(sig).lstrip('\u2713\u2714 ').strip()
        sig.children[:] = list(dom.raw(CHECK + words))
    for a in cta.find_all(tag='a'):
        if a.has_class('btn') and not a.has_class('btn--lg'):
            a.add_class('btn--lg')


def register(main_el):
    kids = main_el.children
    secs = []
    for cls, sid, label in REGISTER + (('hs-cta', 'start', ''),):
        sec = next((n for n in kids if not n.is_text and n.tag == 'section' and n.has_class(cls)), None)
        if sec is None:
            continue
        sec.attrs['id'] = sid
        for eb in sec.find_all(cls='hs__eyebrow'):
            if eb.tag == 'p':
                eb.remove()
        secs.append((sec, sid, label))
    if not secs:
        return
    # the story: the problem, the product at work, what it connects to, then try it, then the method, proof and price
    at = min(kids.index(sec) for sec, _, _ in secs)
    for sec, _, _ in secs:
        sec.remove()
    for k, (sec, _, _) in enumerate(secs):
        main_el.insert(at + k, sec)
    items = ''.join('<li><a class="hm-reg__link" href="#%s"><span class="hm-reg__dot" aria-hidden="true"></span>%s</a></li>'
                    % (sid, label) for _, sid, label in secs if label)
    nav = next(n for n in dom.raw(
        '<nav class="hm-reg" aria-label="On this page" data-hm-reg><div class="hm-reg__inner">'
        '<span class="hm-reg__label" aria-hidden="true">On this page</span><ol class="hm-reg__list">%s</ol></div></nav>'
        % items) if not n.is_text)
    main_el.insert(at, nav)
    # set before the bar is drawn, so it never flashes in the flow while home.js (deferred) loads
    for n in dom.raw('<script>document.documentElement.classList.add("hm-js")</script>'):
        if not n.is_text:
            main_el.insert(at, n)
    for n in dom.raw('<link rel="stylesheet" href="assets/css/pages/home.css">'):
        if not n.is_text:
            main_el.insert(2, n)
    for n in dom.raw('<script src="assets/js/home.js" defer></script>'):
        if not n.is_text:
            main_el.append(n)


# ---- Explore: each feature's screen paired with a closer look from the same FlowDesk workspace ------------
# main shot -> (crop in assets/images/app/detail, chip words read off that crop, alt for the crop)
PAIRS = {
    'strategy-tree': ('hubs-tree', 'Traced to the goal',
                      'One branch of the canvas: the objective, the opportunity under it and the solution under that'),
    'objectives': ('outcomes-dashboard-kpi', '33% against a 45% target',
                   'KPI card for the AI deflection rate: 33 percent, up 2 on the previous period, target 45 percent'),
    'opportunities': ('gtm-opp-revenue', '$1.86M at stake',
                      'Opportunities by status with the revenue each one affects'),
    'solutions': ('integrity-assume-rows', 'Evidence disagrees',
                  'Two required assumptions under a solution, one where the evidence disagrees and one with none found'),
    'library': ('hubs-feedback', 'Pain points customers raised',
                'Two customer feedback items marked as pain points, with their votes'),
    'persona': ('library-canvas', 'Value propositions',
                'Value proposition canvas: value propositions, customer relationships and customer segments'),
    'assumption-map': ('outcomes-assumptions-table', '6 to test first',
                       'Assumptions table: six important assumptions with little evidence, to test first'),
    'version': ('gtm-version-criteria', 'Done means 35%',
                'Success criterion: average deflection rate reaches the H1 target of 35% and accuracy reaches 88%'),
    'release': ('outcomes-roadmap-now-next', 'In Now on the roadmap',
                'Roadmap lanes Now and Next, with the deflection pipeline epic committed in Now'),
    'assessment': ('integrity-version-verdict', 'Verdict: inconclusive',
                   'Assessment activity: verdict hypothesis inconclusive, exposure moved from not exposed to partial'),
}
# the copy's own picture alts (build.home_shots swaps in the FlowDesk captures by these after this step)
SHOT_ALTS = (('Product strategy tree', 'strategy-tree'), ('List top strategic objectives', 'objectives'),
             ('List of strategic opportunities', 'opportunities'), ('List of strategic solutions', 'solutions'),
             ('Discovery library list', 'library'), ('Customer persona mapping', 'persona'),
             ('Shorter Loop Discovery Health Dashboard', 'assumption-map'), ('Plan solution versions', 'version'),
             ('Release planning screen', 'release'), ('assess the release outcomes', 'assessment'))
NEXT = ('Next: Discovery', 'Next: Delivery', None)


def stage(main_el):
    """Each feature's framed screen gets a second, closer screen from the same workspace, overlapping its corner,
    with a chip naming what it shows; a link at the end of each capability leads on to the next one."""
    from html import escape
    from PIL import Image
    import os
    root = os.path.join(os.path.dirname(__file__), '..', '..')
    sec = main_el.find(cls='hs-explore')
    if sec is None:
        return
    for vis in sec.find_all(cls='lb-feature-tour__visual'):
        img = vis.find(cls='lb-screenshot__image')
        if img is None:
            continue
        alt0 = img.attrs.get('alt', '')
        name = next((k for a, k in SHOT_ALTS if alt0.startswith(a)), None)
        if name not in PAIRS or vis.find(cls='xp-inset') is not None:
            continue
        crop, chip, alt = PAIRS[name]
        src = 'assets/images/app/detail/%s.webp' % crop
        w, h = Image.open(os.path.join(root, src)).size
        shape = 'wide' if w / h >= 3 else 'mid' if w / h >= 1.6 else 'box'
        if w >= 2400:                        # a whole-page strip: show its left half, where the reading starts
            shape += ' xp-inset--zoom'
        dark = os.path.exists(os.path.join(root, src.replace('.webp', '-dark.webp')))
        pic = ('<img class="xp-inset__img w2-shot--light" src="%s" width="%d" height="%d" alt="%s" loading="lazy" decoding="async">'
               % (src, w, h, escape(alt)))
        if dark:
            pic += ('<img class="xp-inset__img w2-shot--dark" src="%s" width="%d" height="%d" alt="%s" loading="lazy" decoding="async">'
                    % (src.replace('.webp', '-dark.webp'), w, h, escape(alt)))
        vis.add_class('xp-stage')
        vis.append(next(n for n in dom.raw(
            '<figure class="xp-inset xp-inset--%s" style="--nw:%d"><figcaption class="xp-inset__chip">'
            '<span class="xp-inset__dot" aria-hidden="true"></span>%s</figcaption>%s</figure>'
            % (shape, w, escape(chip), pic)) if not n.is_text))
    panels = sec.find_all(lambda n: 'data-xp-panel' in n.attrs)
    for i, panel in enumerate(panels):
        if i >= len(NEXT):
            break
        link = ('<p class="xp-next"><button type="button" class="xp-next__btn" data-xp-next="%d" aria-controls="xp-panel-%d">%s</button></p>'
                % (i + 1, i + 1, NEXT[i])
                if NEXT[i] else
                '<p class="xp-next"><a class="xp-next__btn" href="#workspaces">Open a sample workspace</a></p>')
        for copy in panel.find_all(cls='lb-feature-tour__copy'):
            copy.append(next(n for n in dom.raw(link) if not n.is_text))
