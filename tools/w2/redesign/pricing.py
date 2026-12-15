"""/pricing, laid out again (2026-12-13, second round).

The owner found the first round bulky: long paragraphs, a wall of text in side tabs. A council of three (buyer
comprehension, creative direction, copy) read the page and the app's own plan screen; this is what they agreed:

- hero: the headline beside the plan, and the plan is the proof. Annual or monthly, then a headcount you drag
  from 1 to 500: the dots fill, the price does not move, each person's share falls.
- included: eight lines, each opens its FlowDesk screen; the screens are one fanned deck, the picked one in front.
  The list plays itself (autotabs). Under it, what the app itself lists as unlimited on every product.
- why per product: the decision chain drawn twice, per seat (broken where nobody has a seat) and per product.
  Beside it, the honest line (small teams may pay less) and the break-even comparisons.
- what counts as one product: your organization over two products (the copy's banking examples), the four rules
  beside it, and the products times the price.
- extras: a receipt. The plan, then what costs extra on top of it, and from what.
- the video band, the questions and the closing band are built by their own passes and stay.

Every fact on the old page is kept somewhere (the council's fact table); words cut are logged in parity-exempt.
Screens: assets/images/app/pricing/, FlowDesk at 1280 by 800, the left rail cropped off, light and dark.
Tokens and Geist only.
"""
import re
from html import escape

from .. import dom
from .. import icons as I
from .convert import _t, _e, _a, _rel, _frontend

SHOTS = 'assets/images/app/pricing/'

# name on the page, icon, screen (None: drawn in HTML), what it is (the old descriptions, cut to one line)
INCLUDED = [
    ('Strategize', 'target', 'strategy',
     'Objectives, opportunities, solutions, assumptions and experiments, for deciding what is worth building.'),
    ('Roadmaps', 'roadmap', 'roadmap', 'Evidence-backed roadmaps, with a view for each audience.'),
    ('Product discovery', 'search', 'discovery', 'Problems, customers, assumptions and experiments, and what the evidence says about each.'),
    ('Feedback', 'message-square', 'feedback', 'Collection, customer segments, portals, clustering and evidence links.'),
    ('Deliver', 'rocket', 'deliver', 'Story maps, versions, releases and prioritization, connected to Jira, GitHub, Linear and other delivery tools.'),
    ('Integrations', 'link', 'integrations', 'Every native connector we build is included.'),
    ('EU data residency', 'lock', None, 'Customer data is hosted in Frankfurt by default.'),
    ('AI credits', 'sparkles', None, '50,000 AI credits a month, about $150 of AI usage at cost.'),
]
ALTS = {
    'strategy': 'The strategy builder in the FlowDesk demo product: two objectives branching into opportunities, solutions, experiments and backlog items.',
    'roadmap': 'The roadmap "FlowDesk 2026" in the FlowDesk demo product: epics and opportunities in Now, Next and Later lanes under two objectives.',
    'discovery': 'Assumptions in the FlowDesk demo product: the ones Sage suggests from the roadmap, and four counts: test these first, evidence inconclusive, backed by evidence, without an experiment.',
    'feedback': 'Feedback in the FlowDesk demo product: totals, then ideas and pain points with their votes and the account each came from.',
    'deliver': 'Version VER-203 in the FlowDesk demo product: its hypothesis, success criteria, scope and properties.',
    'integrations': 'Integrations in the FlowDesk demo product: 103 apps by category, from issue trackers to CRM and product analytics.',
}
# what the app's plan screen lists under "Unlimited on every product" (settings/plans, 2026-12-13)
UNLIMITED = ['People', 'Teams', 'Objectives', 'Opportunities', 'Solutions', 'Experiments', 'Epics', 'Personas',
             'Feedback items', 'Feedback givers', 'Collections', 'Themes', 'Visions', 'Business models']
# the decision chain, in the copy's own order ("Why does access matter this much?")
CHAIN = [('Support', 'brings the evidence', False), ('Product', 'makes the decision', True),
         ('Engineering', 'changes its shape', True), ('Leadership', 'understands the bet', False),
         ('Everyone', 'changes what they believe', False)]
EXTRAS = [('life-buoy', 'Dedicated support', 'A named person or agreed support capacity reserved for your team.'),
          ('shield-check', 'Contractual service guarantees', 'SLAs, response-time commitments or other guarantees that need reserved capacity.'),
          ('database', 'Dedicated infrastructure', 'Isolated or customer-specific hosting and infrastructure.')]
APP_ANNUAL_MONTH, APP_ANNUAL_YEAR, APP_FREE = 417, 5000, '3 months free'
MINUS = ('<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
         'aria-hidden="true" focusable="false"><path d="M5 12h14"/></svg>')


def build(main_el, page):
    if main_el.find(cls='pr-hero') is not None:
        return False
    ic = I.load(_frontend())
    return pricing(main_el, page, lambda n: I.svg(ic, n))


def _money(v):
    return '{:,.0f}'.format(v) if float(v).is_integer() else '{:,.2f}'.format(v)


def pricing(main_el, page, s):
    rel = _rel(page)
    top = main_el.find(cls='pg-pricing-top')
    faq = main_el.find(lambda n: n.tag == 'section' and n.has_class('pg-faqx', 'pg-faq', 'faq-section', 'cap-faq'))
    close = main_el.find(lambda n: n.tag == 'section' and n.has_class('pg-close'))
    if top is None:
        return False

    # ---- the plan: the words and the prices come from the page ----
    h1n = top.find(tag='h1')
    accent = h1n.find(cls='text-ember')
    h1_b = _t(accent)
    h1_a = _t(h1n)[:-len(h1_b)].strip() if h1_b else _t(h1n)
    checks = [_t(li) for li in top.find(cls='pg-checks').find_all(tag='li')]
    cta = top.find(cls='pricing-cta')
    trial = cta.find(lambda n: n.tag == 'a' and 'data-trial' in n.attrs)
    trial_href = trial.attrs.get('href', 'https://app.shorterloop.com/register')
    plans, prices = [], {}
    for lab in top.find_all(cls='hs-plan'):
        inp = lab.find(tag='input')
        key = inp.attrs.get('value', '')
        annual = 'Yearly' in key
        price = int(_t(lab.find(cls='hs-plan__price')).replace('$', '').replace(',', '').strip())
        tag = _t(lab.find(cls='hs-tag'))
        pid = 'pr-plan-%s' % ('annual' if annual else 'monthly')
        prices['annual' if annual else 'monthly'] = (price, tag)
        plans.append('<label class="hs-plan pr-seg__opt" for="%s"><input id="%s" class="hs-plan__radio pr-seg__radio" type="radio" '
                     'name="pg-plan" value="%s" data-pr-price="%d" data-pr-cycle="%s"%s>'
                     '<span class="pr-seg__name">%s</span>%s</label>'
                     % (pid, pid, _a(key), price, 'annual' if annual else 'monthly', ' checked' if annual else '',
                        'Annual' if annual else 'Monthly', '<span class="pr-seg__tag">%s</span>' % _e(tag) if tag else ''))
    if 'annual' not in prices or 'monthly' not in prices:
        return False
    # the app's plan screen is the price list (settings/plans, 2026-12-13): $5,000 a product a year billed annually,
    # shown as $417 a month, three months free; $600 a month billed monthly. The owner: prices match the app.
    pa, free, year = APP_ANNUAL_MONTH, APP_FREE, APP_ANNUAL_YEAR
    pm = prices['monthly'][0]
    plans = [re.sub(r'data-pr-price="\d+"', 'data-pr-price="%d"' % pa, x, 1) if 'Yearly' in x else x for x in plans]
    plans = [re.sub(r'<span class="pr-seg__tag">[^<]*</span>', '<span class="pr-seg__tag">%s</span>' % free, x) for x in plans]
    n0 = 12
    share0 = _money(pa / n0)

    # ---- included: the lines, their panels, the deck ----
    tabs, panels, cards = [], [], []
    for i, (name, icon, shot, say) in enumerate(INCLUDED):
        k = i + 1
        on = i == 0
        tabs.append('<button type="button" role="tab" id="pr-inc-%d" aria-controls="pr-incp-%d" aria-selected="%s" tabindex="%d" '
                    'class="pr-line"><span class="pr-line__icon" aria-hidden="true">%s</span><span class="pr-line__name">%s</span>'
                    '<span class="pr-line__val">Included</span></button>'
                    % (k, k, 'true' if on else 'false', 0 if on else -1, s(icon), _e(name)))
        panels.append('<div role="tabpanel" id="pr-incp-%d" aria-labelledby="pr-inc-%d" class="pr-inc__panel"%s>'
                      '<h3>%s</h3><p>%s</p></div>' % (k, k, '' if on else ' hidden', _e(name), _e(say)))
        if shot:
            body = ''.join('<img class="pr-card__img %s" src="%s%s%s%s.webp" alt="" width="1600" height="1047" loading="%s" decoding="async">'
                           % (cls, rel, SHOTS, shot, sfx, 'eager' if k <= 2 else 'lazy')
                           for cls, sfx in (('w2-shot--light', ''), ('w2-shot--dark', '-dark')))
        elif name.startswith('EU'):
            body = ('<div class="pr-card__html pr-eu"><p class="pr-card__bar"><span>Data residency</span></p>'
                    '<div class="pr-eu__body"><span class="pr-eu__mark">%s</span><p class="pr-eu__city">Frankfurt</p>'
                    '<p class="pr-eu__note">Where your product data is hosted, by default.</p></div></div>' % s('lock'))
        else:
            body = ('<div class="pr-card__html pr-ai"><p class="pr-card__bar"><span>AI credits</span><span class="pr-ai__pill">%s50k</span></p>'
                    '<div class="pr-ai__body"><p class="pr-ai__fig">50,000<span>credits a month, in every product</span></p>'
                    '<p class="pr-ai__cost">About $150 of AI usage at cost.</p>'
                    '<p class="pr-ai__head">A typical month</p><ul class="pr-ai__list">'
                    '<li><b>60</b> integrity checks</li><li><b>300</b> Sage answers</li><li><b>100</b> new documents</li></ul>'
                    '<p class="pr-ai__note">Sized from real usage, as a guard against runaway automation. Near the ceiling we reach out; '
                    'we never quietly throttle you.</p></div></div>' % s('database'))
        cards.append('<div class="pr-card%s" data-pos="%d" data-k="%d">%s</div>'
                     % ('' if shot else ' pr-card--html', i, k, body))

    # ---- why per product: the chain, per seat and per product ----
    def chain(seat):
        out = []
        for i, (who, does, has) in enumerate(CHAIN):
            lit = has or not seat
            if i:
                broke = seat and not (has and CHAIN[i - 1][2])
                out.append('<span class="pr-chain__link%s" aria-hidden="true"></span>' % (' is-broken' if broke else ''))
            out.append('<li class="pr-chain__node%s"><span class="pr-chain__who">%s</span><span class="pr-chain__does">%s</span></li>'
                       % ('' if lit else ' is-off', _e(who),
                          ('Has a seat' if has else 'No seat') if seat else _e(does)))
        return ''.join(out)

    # ---- what counts as a product: the organization over two products ----
    inside = ['Feedback', 'Research', 'Opportunities', 'Roadmaps', 'Documents', 'Delivery work', 'Evidence']
    def sheet(name, note, teams):
        return ('<div class="pr-sheet"><p class="pr-sheet__head"><span class="pr-sheet__name">%s</span>'
                '<span class="pr-sheet__price">$<span data-pr-fig>%d</span> a month</span></p>'
                '<p class="pr-sheet__note">%s</p>%s'
                '<div class="pr-sheet__in"><p>Stays inside this product</p><ul>%s</ul></div></div>'
                % (_e(name), pa, _e(note),
                   '<ul class="pr-sheet__teams">%s</ul>' % ''.join('<li>%s%s</li>' % (s('users'), _e(t)) for t in teams) if teams else '',
                   ''.join('<li>%s</li>' % _e(x) for x in inside)))

    pi_href = rel + 'product-integrity/index.html'
    comps = [('Productboard', 'productboard-alternative'), ('Aha!', 'aha-alternative'),
             ('Jira Product Discovery', 'jira-product-discovery-alternative'), ('Asana', 'asana-alternative')]
    comp_links = ', '.join('<a class="pr-link" href="%s%s/index.html">%s</a>' % (rel, h, _e(n)) for n, h in comps)

    html = (
        # ---- hero ----
        '<section class="pr-hero" aria-labelledby="pr-title"><div class="pr-wrap pr-hero__grid">'
        '<div class="pr-hero__text"><h1 id="pr-title" class="pr-title">%(h1a)s <span class="pr-title__2">%(h1b)s</span></h1>'
        '<p class="pr-lede">One price per product covers every capability, everyone who works on it and 50,000 AI credits a month.</p>'
        '<ul class="pr-checks">%(checks)s</ul></div>'
        '<div class="pg-plan pr-plan" data-pr-plan data-pr-yr="%(yrn)d">'
        '<div class="pr-plan__top"><p class="pr-plan__title">One product plan</p>'
        '<div class="hs-plans pr-seg" role="radiogroup" aria-label="Billing period">%(plans)s</div></div>'
        '<p class="pr-price"><span class="pr-price__cur">$</span><span class="pr-price__fig" data-pr-fig>%(pa)d</span>'
        '<span class="pr-price__per">per product a month<br><span data-pr-billed>billed annually</span></span></p>'
        '<p class="pr-plan__year" data-pr-year>$%(year)s a year for each product. %(free)s.</p>'
        '<div class="pr-heads" style="--n:%(n0)d">'
        '<div class="pr-heads__row"><label class="pr-heads__label" for="pr-heads-n">People on this product</label>'
        '<output class="pr-heads__n" for="pr-heads-n" data-pr-n>%(n0)d</output></div>'
        '<input class="pr-heads__range" type="range" id="pr-heads-n" min="1" max="500" step="1" value="%(n0)d" aria-describedby="pr-heads-cap">'
        '<div class="pr-heads__field" aria-hidden="true"><span class="pr-heads__lit"></span><span class="pr-heads__rest"></span></div>'
        '<dl class="pr-heads__sum"><div><dt>The price</dt><dd>$<span data-pr-fig>%(pa)d</span> a month</dd></div>'
        '<div><dt>Each person’s share</dt><dd class="pr-heads__share">$<span data-pr-share>%(share)s</span> a month</dd></div></dl>'
        '<p id="pr-heads-cap" class="pr-heads__cap">A product with 5 people and a product with 500 people cost the same.</p></div>'
        '<div class="pr-plan__cta"><a class="btn btn--primary" href="%(trial)s" data-w2-ext="" data-trial>Start free trial</a>'
        '<a class="btn btn--secondary" href="%(rel)sdemo/index.html">Book a demo</a></div>'
        '</div></div></section>'

        # ---- included ----
        '<section class="pr-band pr-band--alt pr-inc" aria-labelledby="pr-inc-h"><div class="pr-wrap">'
        '<div class="pr-head"><h2 id="pr-inc-h">If we build it once and you use it forever, it’s included.</h2>'
        '<p class="pr-intro">No tiers. The only things that cost extra are the ones that cost us every month: a person, '
        'a guarantee, dedicated infrastructure.</p></div>'
        '<div class="pr-inc__grid" data-w2-tabs data-tab="1">'
        '<div class="pr-inc__side"><div class="pr-inc__list" role="tablist" aria-orientation="vertical" aria-label="What the plan includes">%(tabs)s</div>'
        '<p class="pr-inc__also">Also documents, whiteboards, dashboards, collaborative notes and SSO, for everyone on your team.</p></div>'
        '<div class="pr-inc__main">%(panels)s<div class="pr-deck" aria-hidden="true">%(cards)s</div></div></div>'
        '<div class="pr-unl"><p class="pr-unl__title">Unlimited on every product</p><ul class="pr-unl__list">%(unl)s</ul></div>'
        '</div></section>'

        # ---- why per product ----
        '<section class="pr-band pr-why" aria-labelledby="pr-why-h"><div class="pr-wrap">'
        '<div class="pr-head"><h2 id="pr-why-h">Why we price per product</h2>'
        '<p class="pr-intro">Charging you to add your own colleagues to your own tool is a toll booth. We took it down.</p></div>'
        '<div class="pr-chains">'
        '<div class="pr-chain pr-chain--seat"><p class="pr-chain__label">Per seat</p><ol class="pr-chain__row">%(seat)s</ol>'
        '<p class="pr-chain__say">Whoever has no seat can’t see the reasoning, so the chain breaks.</p></div>'
        '<div class="pr-chain pr-chain--product"><p class="pr-chain__label">Per product</p><ol class="pr-chain__row">%(prod)s</ol>'
        '<p class="pr-chain__say">Everyone sees the same chain of reasoning. Keeping it intact is what we call Product Integrity. '
        '<a class="pr-link" href="%(pi)s">What is Product Integrity?</a></p></div></div>'
        '<div class="pr-why__foot">'
        '<div class="pr-note"><h3>Not cheaper for every team</h3><p>Small teams may pay less with a per-seat tool. Larger '
        'cross-functional teams often benefit more from a flat product price.</p></div>'
        '<div class="pr-note"><h3>Already paying for another product tool?</h3><p>We’ve worked out the break-even points against '
        '%(comps)s and others, including the cases where staying put is cheaper.</p>'
        '<a class="btn btn--secondary btn--sm" href="%(rel)scompare/index.html">See how we compare</a></div></div>'
        '</div></section>'

        # ---- what counts as one product ----
        '<section class="pr-band pr-band--alt pr-unit" aria-labelledby="pr-unit-h"><div class="pr-wrap">'
        '<div class="pr-head"><h2 id="pr-unit-h">What counts as one product</h2>'
        '<p class="pr-intro">Something with one vision, one business model and one shared body of product data. It may have '
        'several teams, modules or workstreams.</p></div>'
        '<div class="pr-unit__grid">'
        '<figure class="pr-org"><div class="pr-org__top"><p class="pr-org__name">%(bld)sYour organization</p>'
        '<p class="pr-org__say">Org-wide themes and the org roadmap: each theme a band, every product’s objectives inside it. '
        'Most tools charge enterprise rates for this. It’s in the one price.</p></div>'
        '<div class="pr-org__products">%(sheet1)s%(sheet2)s</div>'
        '<figcaption class="pr-org__cap">A banking platform with separate teams for payments, cards and lending can still be one '
        'product. A consumer banking app and a separately sold merchant payments platform would normally be two.</figcaption></figure>'
        '<div class="pr-unit__side"><dl class="pr-rules">'
        '<div><dt>Access</dt><dd>People see only the products you give them. An engineer on payments doesn’t browse the lending '
        'roadmap; your VP of Product works across all three.</dd></div>'
        '<div><dt>Data</dt><dd>Feedback, research, opportunities, roadmaps, documents, delivery work and product evidence stay '
        'inside their product.</dd></div>'
        '<div><dt>Shared</dt><dd>Only your organization’s strategic themes, so leadership sees how each product contributes to '
        'the same priorities.</dd></div>'
        '<div><dt>Not yet</dt><dd>Portfolio-wide evidence search. We’ll build it if enough of you need it.</dd></div>'
        '<div><dt>People</dt><dd>No limit on how many people or teams work on a product. Access costs nothing.</dd></div></dl>'
        '<div class="pr-total" data-pr-total><p class="pr-total__label" id="pr-total-l">Your products</p>'
        '<div class="pr-total__row"><div class="pr-step" role="group" aria-labelledby="pr-total-l">'
        '<button type="button" class="pr-step__btn" data-pr-step="-1" aria-label="One product fewer">%(minus)s</button>'
        '<output class="pr-step__n" data-pr-count aria-live="polite">2</output>'
        '<button type="button" class="pr-step__btn" data-pr-step="1" aria-label="One product more">%(plus)s</button></div>'
        '<p class="pr-total__sum"><b>$<span data-pr-sum>%(sum2)s</span></b> <span data-pr-sum-per>a month, billed annually</span></p></div>'
        '</div></div></div>'
        '</div></section>'

        # ---- extras ----
        '<section class="pr-band pr-add" aria-labelledby="pr-add-h"><div class="pr-wrap pr-add__grid">'
        '<div class="pr-head"><h2 id="pr-add-h">The only things that cost extra</h2>'
        '<p class="pr-intro">Optional. You need none of them to use Shorter Loop. We charge separately only when you ask us to '
        'take on a recurring cost for your account.</p></div>'
        '<div class="pr-bill"><div class="pr-bill__plan"><p class="pr-bill__row"><b>One product plan</b>'
        '<span>$<span data-pr-fig>%(pa)d</span> a month</span></p>'
        '<p class="pr-bill__sub">Every capability, unlimited people, integrations, SSO, EU data residency and 50,000 AI credits.</p></div>'
        '<p class="pr-bill__sep">On top of the plan, only if you ask</p><ul class="pr-bill__extras">%(extras)s</ul>'
        '<div class="pr-bill__foot"><p class="pr-bill__from">From <b>$500</b> per product a month, in addition to the plan</p>'
        '<p class="pr-bill__note">Scoped with you: the final price depends on what you need. No commitment.</p>'
        '<a class="btn btn--primary" href="%(rel)scontact/index.html">Talk to us</a></div></div>'
        '</div></section>'
    ) % dict(
        h1a=_e(h1_a), h1b=_e(h1_b), checks=''.join('<li>%s%s</li>' % (s('check'), _e(c)) for c in checks),
        plans=''.join(plans), pa=pa, year=_money(year), yrn=year, free=_e(free), n0=n0, share=share0, trial=_a(trial_href), rel=rel,
        tabs=''.join(tabs), panels=''.join(panels), cards=''.join(cards),
        unl=''.join('<li>%s</li>' % _e(u) for u in UNLIMITED),
        seat=chain(True), prod=chain(False), pi=pi_href, comps=comp_links,
        bld=s('layout-grid'),
        sheet1=sheet('Banking platform', 'One vision, one business model, one body of product data.', ['Payments', 'Cards', 'Lending']),
        sheet2=sheet('Merchant payments platform', 'Sold separately, so it is its own product.', []),
        minus=MINUS, plus=s('plus'), sum2=_money(pa * 2),
        extras=''.join('<li><span class="pr-bill__icon" aria-hidden="true">%s</span><div><h3>%s</h3><p>%s</p></div></li>'
                       % (s(i), _e(n), _e(d)) for i, n, d in EXTRAS),
    )

    for n in main_el.children:
        n.parent = None
    main_el.children = []
    for n in dom.raw(html):
        main_el.append(n)
    if faq is not None:
        main_el.append(faq)
    for n in dom.raw('<script src="%sassets/js/pages/pricing.js" defer></script>' % rel):
        main_el.append(n)
    if close is not None:
        main_el.append(close)
    main_el.add_class('pr')
    main_el.attrs['data-pr-monthly'] = str(pm)
    main_el.attrs['data-pr-year'] = str(year)
    return True
