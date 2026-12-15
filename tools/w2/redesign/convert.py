"""/demo, /pricing and /how-you-work, laid out again (2026-12-13).

The words are the pages' own (read from the built DOM after every other transform); the structure is new.

- demo: the booking card is the hero, set as a call invitation (the Zoom scheduler node is moved in as is).
  "What happens on the call" is a stack of three FlowDesk windows; the step the reader picks comes to the front.
- pricing: the approved plan card stays at the top. "Why per product" gets a headcount you drag from 1 to 500
  while the price does not move. "What's included" is a receipt where every line says Included and opens the
  screen it pays for. The questions, add-ons, FAQ and closing band keep their scripts.
- how-you-work: the eight ways of working are the hero's index. "Work the way you work" is the app's seven-stage
  spine as switches over one roadmap item: switch the parts off and Sage flags the item, but it still ships.

Screens are the FlowDesk demo product (assets/images/app/), light and dark. Tokens and Geist only.
"""
import os
import re
from html import escape

from .. import dom
from .. import icons as I
from .. import demo as demo_mod

APP = 'assets/images/app/'


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _inner(n):
    return n.inner_html().strip() if n is not None else ''


def _rel(page):
    return '../' * len([p for p in page.strip('/').split('/') if p])


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def _crop(rel, name, alt, box, cls='', eager=False):
    """A FlowDesk screen cropped to the region that proves the sentence: box = (x, y, w, h) of the 1600x1000 capture."""
    x, y, w, h = box
    style = '--cw:%.3f%%;--cl:%.3f%%;--ct:%.3f%%;--ca:%d/%d' % (160000 / w, -100 * x / w, -100 * y / h, w, h)
    load = 'eager' if eager else 'lazy'
    img = '<img class="cv-crop__img %s" src="%s%s%s.webp" alt="%s" width="1600" height="1000" loading="%s" decoding="async">'
    return ('<div class="cv-crop %s" style="%s">%s%s</div>'
            % (cls, style, img % ('w2-shot--light', rel, APP, name, _a(alt), load),
               img % ('w2-shot--dark', rel, APP, name + '-dark', '', load)))


def build(main_el, page):
    p = page.strip('/')
    if os.environ.get('W2_CONVERT_OFF'):         # for comparing against the old layout
        return False
    fn = {'demo': demo, 'pricing': pricing, 'how-you-work': how_you_work}.get(p)
    if fn is None or main_el.find(cls='cv-hero') is not None:
        return False
    ic = I.load(_frontend())
    return fn(main_el, page, lambda n: I.svg(ic, n))


def _finish(main_el, html, keep_last=(), script=None, page=''):
    for n in main_el.children:
        n.parent = None
    main_el.children = []
    for n in dom.raw(html):
        main_el.append(n)
    # moved nodes are put back where their slots are
    for n in keep_last:
        if n is not None:
            main_el.append(n)
    if script:
        for n in dom.raw('<script src="%sassets/js/pages/convert.js" defer></script>' % _rel(page)):
            main_el.append(n)
    main_el.add_class('cv')


def _fill(main_el, slots):
    for name, node in slots.items():
        slot = main_el.find(lambda x, nm=name: x.attrs.get('data-cv-slot') == nm)
        if slot is None:
            continue
        if node is None:
            slot.remove()
            continue
        if node.parent is not None:
            node.remove()
        slot.replace_with(node)


# ---------------------------------------------------------------------------------------------------------------
# demo: the invitation, then the call as a stack of three screens

DEMO_SHOTS = [
    ('roadmap', (80, 60, 1410, 940),
     'The roadmap "FlowDesk 2026" in the FlowDesk demo product: the bets in Now, Next and Later lanes under two objectives, '
     'deflection quality and agent throughput, each an opportunity or an epic.'),
    ('sage-top', (560, 60, 900, 600),
     'Sage answering in the FlowDesk demo product: "Which roadmap items rest on assumptions that no evidence backs yet, and '
     'what should we test first?", with the limits of the answer and a table of roadmap items, the assumption read into '
     'each and what the evidence says.'),
    ('sage', (560, 40, 900, 600),
     'The end of the same Sage answer in the FlowDesk demo product: a numbered test plan, from settling the deflection '
     'baseline first to backtesting the alert threshold last, each with the reason for its place.'),
]


def _pair_img(rel, name, alt, cls, eager=False, w=2880, h=1800, base=APP):
    """A light capture and its dark twin; the global CSS shows the one for the theme."""
    load = 'eager' if eager else 'lazy'
    one = '<img class="%s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="%s" decoding="async">'
    return (one % (cls, 'w2-shot--light', rel, base, name, _a(alt), w, h, load)
            + one % (cls, 'w2-shot--dark', rel, base, name + '-dark', '', w, h, load))


def _ext(a_html):
    """An anchor that opens a new tab says so: the external mark and the words for screen readers."""
    return a_html.replace('</a>', '%s<span class="sr-only"> (opens in a new tab)</span></a>' % EXT, 1)


EXT = ('<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
       'stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M15 3h6v6"/><path d="M10 14 21 3"/>'
       '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>')


def demo(main_el, page, s):
    rel = _rel(page)
    sched = main_el.find(cls='lb-zoom-scheduler')
    box = main_el.find(cls='pg-demo')
    hero = main_el.find(cls='page-hero')
    if sched is None or box is None or hero is None:
        return False
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='page-hero__lead'))
    when = _t(box.find(cls='eyebrow'))
    h2 = _t(box.find(tag='h2'))
    steps = [(_t(li.find(tag='h3')), _t(li.find(tag='p'))) for li in box.find(cls='pg-steps').find_all(tag='li')]
    checks = [_t(li) for li in box.find(cls='pg-checks').find_all(tag='li')]
    person = box.find(cls='pg-person')
    photo = person.find(tag='img').attrs.get('src', '') if person is not None else ''
    meet, name, role = (_t(person.find(cls=c)) for c in ('pg-person__label', 'pg-person__name', 'pg-person__role'))
    alt = box.find(cls='pg-demo__alt')
    sched.attrs.pop('style', None)

    check_li = ''.join('<li>%s%s</li>' % (s('check'), _e(c)) for c in checks)
    tabs = ''.join(
        '<button type="button" role="tab" id="cv-step-%d" aria-controls="cv-stepp-%d" aria-selected="%s" tabindex="%d" '
        'class="cv-steps__tab"><span class="cv-steps__n" aria-hidden="true">%d</span><span>%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(t)) for i, (t, _b) in enumerate(steps, 1))
    panels = ''.join(
        '<div role="tabpanel" id="cv-stepp-%d" aria-labelledby="cv-step-%d" class="cv-steps__panel"%s><p>%s</p></div>'
        % (i, i, '' if i == 1 else ' hidden', _e(b)) for i, (_t2, b) in enumerate(steps, 1))
    wins = ''.join(
        '<figure class="cv-win cv-win--%d"><figcaption class="cv-win__bar"><span class="cv-win__n" aria-hidden="true">%d</span>'
        '<span>%s</span></figcaption>%s</figure>'
        % (i, i, _e(t), _crop(rel, n, a, b)) for i, ((n, b, a), (t, _b)) in enumerate(zip(DEMO_SHOTS, steps), 1))

    # the samples: the app's own list, FlowDesk (the product in every screen on this page) first
    order = [x for x in demo_mod.SAMPLES if x[0] == 'customer-support'] + [x for x in demo_mod.SAMPLES if x[0] != 'customer-support']
    tiles = []
    for key, label, prod, line, model in order:
        link = ('<a class="cv-sample__go" href="%s" target="_blank" rel="noopener">Open %s%s'
                '<span class="sr-only"> (opens in a new tab)</span></a>' % (_a(demo_mod.url(key)), _e(prod), EXT))
        if key == 'customer-support':
            tiles.append(
                '<li class="cv-sample cv-sample--lead"><div class="cv-sample__text"><p class="cv-sample__kind">%s</p>'
                '<h3 class="cv-sample__name">%s</h3><p class="cv-sample__line">%s</p>'
                '<p class="cv-sample__meta"><span class="cv-sample__model">%s</span><span>The product in every screen on this page</span></p>%s</div>'
                '<figure class="cv-twin" aria-label="FlowDesk home, light and dark">'
                '<img class="cv-twin__img cv-twin__img--light" src="%s%sdashboard.webp" alt="Home in the FlowDesk sample product, '
                '&ldquo;Welcome, Tim&rdquo;: the seven-stage strategy spine, a Feedback card in progress and KPI widgets." '
                'width="2880" height="1800" loading="lazy" decoding="async">'
                '<img class="cv-twin__img cv-twin__img--dark" src="%s%sdashboard-dark.webp" alt="" width="2880" height="1800" '
                'loading="lazy" decoding="async"></figure></li>'
                % (_e(label), _e(prod), _e(line), _e(model), link, rel, APP, rel, APP))
        else:
            tiles.append('<li class="cv-sample"><p class="cv-sample__kind">%s</p><h3 class="cv-sample__name">%s</h3>'
                         '<p class="cv-sample__line">%s</p><p class="cv-sample__meta"><span class="cv-sample__model">%s</span></p>%s</li>'
                         % (_e(label), _e(prod), _e(line), _e(model), link))
    tiles.append('<li class="cv-sample cv-sample--call"><p class="cv-sample__kind">Rather see your own data?</p>'
                 '<h3 class="cv-sample__name">Book the call</h3><p class="cv-sample__line">%s</p>'
                 '<a class="cv-sample__go" href="#cv-book">Pick a time%s</a></li>' % (_e(lede), s('arrow-up')))

    now_btn = _ext(demo_mod.button(cls='btn btn--primary btn--lg'))
    html = (
        '<section class="cv-hero cv-dhero" aria-labelledby="cv-title"><div class="cv-wrap">'
        '<div class="cv-dhero__head"><h1 id="cv-title" class="cv-title">%(h1)s</h1>'
        '<p class="cv-lede">Open a sample product yourself right now, or book a call with us on your own data.</p></div>'
        '<div class="cv-doors">'
        '<article class="cv-door cv-door--now" aria-labelledby="cv-now-h">'
        '<p class="cv-door__when">%(zap)s<span>Right now, in a new tab</span></p>'
        '<div class="cv-door__body"><h2 id="cv-now-h" class="cv-door__h">Try it yourself</h2>'
        '<p class="cv-door__p">Open one of the app&rsquo;s eight sample products. It is read-only, so nothing you click changes it, '
        'and there is no password to set.</p>'
        '<ul class="cv-checks cv-checks--col"><li>%(chk)sA fictional company, already set up</li><li>%(chk)sEight industries to choose from</li>'
        '<li>%(chk)sOn your own, at your own pace</li></ul>'
        '<div class="cv-door__cta">%(now)s<a class="cv-door__more" href="#cv-samples">Or choose a sample</a></div></div>'
        '<div class="cv-door__peek" aria-hidden="true">%(peek)s</div>'
        '</article>'
        '<span class="cv-or" aria-hidden="true">or</span>'
        '<aside class="cv-door cv-door--call cv-invite" id="cv-book" aria-labelledby="cv-call-door-h">'
        '<p class="cv-door__when">%(clock)s<span>%(when)s</span></p>'
        '<div class="cv-door__body"><h2 id="cv-call-door-h" class="cv-door__h">Book a call with us</h2>'
        '<p class="cv-door__p">%(lede)s</p><ul class="cv-checks cv-checks--col">%(checks)s</ul></div>'
        '<div class="cv-invite__book"><i data-cv-slot="sched"></i></div>'
        '<div class="cv-invite__host"><img class="cv-invite__photo" src="%(photo)s" alt="" width="48" height="48" decoding="async">'
        '<p class="cv-invite__who"><span class="cv-invite__meet">%(meet)s</span><span class="cv-invite__name">%(name)s</span>'
        '<span class="cv-invite__role">%(role)s</span></p></div>'
        '<i data-cv-slot="alt"></i></aside></div></div></section>'
        # the samples
        '<section class="cv-band cv-band--alt cv-samples" id="cv-samples" aria-labelledby="cv-samples-h"><div class="cv-wrap">'
        '<div class="cv-head"><h2 id="cv-samples-h">Open a sample product</h2>'
        '<p class="cv-intro">These are the app&rsquo;s own sample products, each a fictional company. Pick one and it opens straight '
        'away in a new tab, read-only.</p></div>'
        '<ul class="cv-samples__grid">%(tiles)s</ul></div></section>'
        # the call
        '<section class="cv-band cv-call" aria-labelledby="cv-call-h"><div class="cv-wrap">'
        '<div class="cv-call__grid" data-w2-tabs data-tab="1">'
        '<div class="cv-call__head"><h2 id="cv-call-h">%(h2)s</h2></div>'
        '<div class="cv-steps" role="tablist" aria-label="%(h2a)s">%(tabs)s</div>'
        '<div class="cv-stack" data-cv-pick>%(wins)s</div>'
        '<div class="cv-call__panels">%(panels)s<p class="cv-call__book"><a class="btn btn--secondary" href="#cv-book">'
        'Book the call</a></p></div>'
        '</div></div></section>'
    ) % dict(h1=_e(h1), zap=s('zap'), chk=s('check'), now=now_btn, clock=s('clock'), when=_e(when), lede=_e(lede),
             checks=check_li, photo=_a(photo), meet=_e(meet), name=_e(name), role=_e(role), tiles=''.join(tiles),
             h2=_e(h2), h2a=_a(h2), tabs=tabs, wins=wins, panels=panels,
             peek=_pair_img(rel, 'dashboard', '', 'cv-door__peekimg', eager=True))
    if alt is not None:
        alt.attrs['class'] = 'cv-invite__alt'
    _finish(main_el, html, script=True, page=page)
    _fill(main_el, {'sched': sched, 'alt': alt})
    return True


# ---------------------------------------------------------------------------------------------------------------
# pricing: the plan, the headcount that changes nothing, the receipt, the questions, the add-ons

INC_SHOTS = {
    'Strategize': ('strategy-tree', (60, 40, 1440, 900),
                   'The strategy builder in the FlowDesk demo product: a tree from two objectives to their opportunities, '
                   'solutions and experiments, each node with its status and score.'),
    'Roadmaps': ('roadmap', (80, 60, 1440, 900),
                 'The roadmap "FlowDesk 2026" in the FlowDesk demo product, in Now, Next and Later lanes by objective.'),
    'Product discovery': ('assumptions', (60, 30, 1440, 900),
                          'The Assumptions page in the FlowDesk demo product: assumptions Sage suggests from the roadmap, '
                          'four count tiles and the table with each assumption’s evidence label.'),
    'Feedback': ('feedback', (90, 30, 1440, 900),
                 'The Feedback page in the FlowDesk demo product: totals, then feedback items with their type, votes and source.'),
    'Deliver': ('release', (60, 40, 1440, 900),
                'Release REL-46 "AI deflection v2 launch" in the FlowDesk demo product: its description, the two versions '
                'in scope, the target date and the activity log.'),
    'Integrations': ('integrations', (440, 360, 1024, 640),
                     'The integrations catalog in the FlowDesk demo product: app categories and app cards such as Aha!, '
                     'airfocus, Amplitude and Asana, each ready to connect.'),
    'AI Credits': ('sage-top', (480, 56, 1120, 700),
                   'A Sage answer in the FlowDesk demo product to "Which roadmap items rest on assumptions that no '
                   'evidence backs yet, and what should we test first?"'),
}
INC_ICONS = {'Strategize': 'target', 'Roadmaps': 'roadmap', 'Product discovery': 'search', 'Feedback': 'message-square',
             'Deliver': 'rocket', 'Integrations': 'link', 'EU data residency': 'lock', 'AI Credits': 'sparkles'}


def pricing(main_el, page, s):
    rel = _rel(page)
    top = main_el.find(cls='pg-pricing-top')
    why = main_el.find(cls='pg-why')
    inc = main_el.find(cls='pg-inc')
    qa = main_el.find(cls='pg-qa')
    add = main_el.find(cls='pg-addons')
    faq = main_el.find(lambda n: n.tag == 'section' and n.has_class('pg-faqx', 'pg-faq', 'faq-section', 'cap-faq'))
    close = main_el.find(lambda n: n.tag == 'section' and n.has_class('pg-close'))
    if None in (top, why, inc, qa, add):
        return False

    # ---- the plan (approved): the words, the two radios, the trial buttons as they are ----
    h1n = top.find(tag='h1')
    accent = h1n.find(cls='text-ember')
    h1_b = _t(accent)
    h1_a = _t(h1n)[:-len(h1_b)].strip() if h1_b else _t(h1n)
    lede = _t(top.find(cls='pg-pricing-top__lede'))
    checks = [_t(li) for li in top.find(cls='pg-checks').find_all(tag='li')]
    plan_title = _t(top.find(cls='pg-plan__title'))
    plan_sub = _t(top.find(cls='pg-plan__sub'))
    plan_note = _t(top.find(cls='pg-plan__note'))
    cta = top.find(cls='pricing-cta')
    plans = []
    prices = {}
    for i, lab in enumerate(top.find_all(cls='hs-plan')):
        inp = lab.find(tag='input')
        key = inp.attrs.get('value', '')
        pid = 'cv-plan-%s' % ('annual' if 'Yearly' in key else 'monthly' if 'Monthly' in key else i)
        price = _t(lab.find(cls='hs-plan__price')).replace('$', '').strip()
        per = _t(lab.find(cls='hs-plan__per'))
        prices[pid] = (price, per)
        tag = lab.find(cls='hs-tag')
        plans.append('<label class="hs-plan" for="%s"><input id="%s" class="hs-plan__radio" type="radio" name="pg-plan" '
                     'value="%s" data-cv-price="%s" data-cv-per="%s"%s>'
                     '<span class="hs-plan__name"><b>%s</b>%s</span><span class="hs-plan__price"><span class="hs-plan__cur">$</span>%s</span>'
                     '<span class="hs-plan__per">%s</span></label>'
                     % (pid, pid, _a(key), _a(price), _a(per), ' checked' if 'checked' in inp.attrs else '',
                        _e(_t(lab.find(tag='b'))), tag.html() if tag is not None else '', _e(price), _e(per)))
    first_price, first_per = next(iter(prices.values()), ('500', ''))
    for pid in prices:
        if 'annual' in pid:
            first_price, first_per = prices[pid]

    # ---- why per product, and the headcount ----
    why_h2 = _t(why.find(tag='h2'))
    why_lede = _t(why.find(cls='hs__lede'))
    why_body = ''.join(p.html() for p in why.find(cls='pg-why__body').find_all(tag='p'))
    faq_same = ''
    if faq is not None:
        m = re.search(r"[^.]*\b5 people\b[^.]*\.", _t(faq))
        faq_same = m.group(0).strip() if m else ''
    n0 = 12
    share0 = '%.2f' % (int(first_price.replace(',', '')) / n0) if first_price.replace(',', '').isdigit() else ''

    # ---- the receipt ----
    inc_h2 = _t(inc.find(tag='h2'))
    inc_lede = _t(inc.find(cls='hs__lede'))
    items = [(_t(li.find(tag='b')), _inner(li.find(tag='b').parent.find(tag='span'))) for li in inc.find_all(cls='pg-inc__item')]
    tail = inc.find(cls='pg-inc__tail')
    tail_html = ''
    if tail is not None:
        for sp in tail.find_all(cls='text-ember'):
            sp.attrs['class'] = 'cv-receipt__all'
        tail_html = _inner(tail)
    sw = inc.find(cls='pg-switch')
    sw_q = _t(sw.find(cls='pg-switch__q')) if sw is not None else ''
    sw_a = _inner(sw.find(cls='pg-switch__a')) if sw is not None else ''
    compare = sw.find(tag='a', pred=lambda n: n.has_class('btn')) if sw is not None else None
    if compare is None and sw is not None:
        compare = [a for a in sw.find_all(tag='a') if 'compare/' in a.attrs.get('href', '')]
        compare = compare[0] if compare else None

    lines = []
    panels = []
    for i, (name, say) in enumerate(items, 1):
        lines.append(
            '<button type="button" role="tab" id="cv-inc-%d" aria-controls="cv-incp-%d" aria-selected="%s" tabindex="%d" '
            'class="cv-line"><span class="cv-line__icon" aria-hidden="true">%s</span><span class="cv-line__name">%s</span>'
            '<span class="cv-line__lead" aria-hidden="true"></span><span class="cv-line__val">Included</span></button>'
            % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, s(INC_ICONS.get(name, 'check')), _e(name)))
        shot = INC_SHOTS.get(name)
        if shot is not None:
            pic = _crop(rel, shot[0], shot[2], shot[1], 'cv-viewer__shot')
        else:
            pic = ('<div class="cv-viewer__plain" aria-hidden="true"><span class="cv-viewer__mark">%s</span>'
                   '<span class="cv-viewer__word">Frankfurt</span></div>' % s(INC_ICONS.get(name, 'lock')))
        panels.append('<div role="tabpanel" id="cv-incp-%d" aria-labelledby="cv-inc-%d" class="cv-viewer__panel"%s>'
                      '<div class="cv-viewer__text"><h3>%s</h3><p>%s</p></div>%s</div>'
                      % (i, i, '' if i == 1 else ' hidden', _e(name), say, pic))

    # ---- the questions: the side tabs site.js drives, moved as they are ----
    qa_h2 = _t(qa.find(tag='h2'))
    vt = qa.find(lambda n: 'data-vtabs' in n.attrs)

    # ---- the add-ons ----
    ad_h2 = _t(add.find(tag='h2'))
    ad_label = _t(add.find(cls='hs__eyebrow'))
    ad_body = ''.join(p.html() for p in add.find(cls='pg-addons__body').find_all(tag='p'))
    ad_list = ''.join('<li><h3>%s</h3><p>%s</p></li>' % (_e(_t(li.find(tag='b'))), _e(_t(li.find(tag='span'))))
                      for li in add.find(cls='pg-addons__list').find_all(tag='li'))
    railn = add.find(cls='pg-addons__rail')
    r_from = _t(railn.find(cls='hs__eyebrow'))
    r_fig = _t(railn.find(cls='pg-addons__price').find(tag='b'))
    r_per = _t(railn.find(cls='pg-addons__price').find(tag='span'))
    r_note = _t(railn.find(cls='pg-addons__note'))
    r_cta = railn.find(tag='a')
    r_commit = _t(railn.find(cls='pg-addons__commit'))

    html = (
        # the plan
        '<section class="cv-hero cv-phero" aria-labelledby="cv-title"><div class="cv-wrap cv-phero__grid">'
        '<div class="cv-phero__text"><h1 id="cv-title" class="cv-title">%(h1a)s <span class="cv-title__2">%(h1b)s</span></h1>'
        '<p class="cv-lede">%(lede)s</p><ul class="cv-checks">%(checks)s</ul></div>'
        '<div class="hs-card pg-plan cv-plan"><div class="pg-plan__head"><p class="pg-plan__title">%(pt)s</p>'
        '<p class="pg-plan__sub">%(ps)s</p></div>'
        '<div class="hs-plans" role="radiogroup" aria-label="Billing period">%(plans)s</div>'
        '<i data-cv-slot="cta"></i><p class="pg-plan__note">%(pn)s</p></div>'
        '</div></section>'
        # why, and the headcount
        '<section class="cv-band cv-band--alt cv-why" aria-labelledby="cv-why-h"><div class="cv-wrap cv-split">'
        '<div><h2 id="cv-why-h">%(why_h2)s</h2><p class="cv-intro">%(why_lede)s</p>'
        '<div class="cv-prose">%(why_body)s</div></div>'
        '<figure class="cv-heads" data-cv-heads style="--n:%(n0)d">'
        '<div class="cv-heads__row"><label class="cv-heads__label" for="cv-heads-n">People on this product</label>'
        '<output class="cv-heads__n" for="cv-heads-n" data-cv-heads-n>%(n0)d</output></div>'
        '<input class="cv-heads__range" type="range" id="cv-heads-n" min="1" max="500" step="1" value="%(n0)d" '
        'aria-describedby="cv-heads-cap">'
        '<div class="cv-heads__field" aria-hidden="true"><span class="cv-heads__lit"></span><span class="cv-heads__rest"></span></div>'
        '<dl class="cv-heads__sum">'
        '<div><dt>Price of the product</dt><dd class="cv-heads__fig"><span class="cv-heads__cur">$</span>'
        '<span data-cv-heads-price>%(price)s</span></dd><dd class="cv-heads__per" data-cv-heads-per>%(per)s</dd></div>'
        '<div><dt>Each person’s share</dt><dd class="cv-heads__fig cv-heads__fig--share"><span class="cv-heads__cur">$</span>'
        '<span data-cv-heads-share>%(share)s</span></dd><dd class="cv-heads__per">a month</dd></div></dl>'
        '<figcaption id="cv-heads-cap" class="cv-heads__cap">%(same)s</figcaption></figure>'
        '</div></section>'
        # the receipt
        '<section class="cv-band cv-inc" aria-labelledby="cv-inc-h"><div class="cv-wrap">'
        '<div class="cv-head"><h2 id="cv-inc-h">%(inc_h2)s</h2><p class="cv-intro">%(inc_lede)s</p></div>'
        '<div class="cv-inc__grid" data-w2-tabs data-tab="1">'
        '<div class="cv-receipt"><p class="cv-receipt__head"><span>%(pt)s</span><span>Per month</span></p>'
        '<div class="cv-receipt__lines" role="tablist" aria-orientation="vertical" aria-label="What the plan includes">%(lines)s</div>'
        '<p class="cv-receipt__tail">%(tail)s</p>'
        '<p class="cv-receipt__total"><span>Total</span><span class="cv-receipt__sum"><b>$<span data-cv-total-price>%(price)s</span></b> <span data-cv-total-per>%(per)s</span></span></p></div>'
        '<div class="cv-viewer">%(panels)s</div></div>'
        '<div class="cv-switch"><div><h3 class="cv-switch__q">%(sw_q)s</h3><p class="cv-switch__a">%(sw_a)s</p></div>'
        '<i data-cv-slot="compare"></i></div>'
        '</div></section>'
        # the questions
        '<section class="cv-band cv-band--alt cv-qa" aria-labelledby="cv-qa-h"><div class="cv-wrap">'
        '<div class="cv-head"><h2 id="cv-qa-h">%(qa_h2)s</h2></div><i data-cv-slot="vtabs"></i></div></section>'
        # the add-ons: the receipt's other side
        '<section class="cv-band cv-add" aria-labelledby="cv-add-h"><div class="cv-wrap cv-add__grid">'
        '<div><p class="cv-add__label">%(ad_label)s</p><h2 id="cv-add-h">%(ad_h2)s</h2><div class="cv-prose">%(ad_body)s</div></div>'
        '<div class="cv-add__card"><ul class="cv-add__list">%(ad_list)s</ul>'
        '<div class="cv-add__rail"><p class="cv-add__from">%(r_from)s</p><p class="cv-add__price"><b>%(r_fig)s</b> <span>%(r_per)s</span></p>'
        '<p class="cv-add__note">%(r_note)s</p><i data-cv-slot="r_cta"></i><p class="cv-add__commit">%(r_commit)s</p></div></div>'
        '</div></section>'
    ) % dict(h1a=_e(h1_a), h1b=_e(h1_b), lede=_e(lede), checks=''.join('<li>%s%s</li>' % (s('check'), _e(c)) for c in checks),
             pt=_e(plan_title), ps=_e(plan_sub), plans=''.join(plans), pn=_e(plan_note),
             why_h2=_e(why_h2), why_lede=_e(why_lede), why_body=why_body, n0=n0, price=_e(first_price), per=_e(first_per),
             share=share0, same=_e(faq_same),
             inc_h2=_e(inc_h2), inc_lede=_e(inc_lede), lines=''.join(lines), tail=tail_html, panels=''.join(panels),
             sw_q=_e(sw_q), sw_a=sw_a, qa_h2=_e(qa_h2), ad_label=_e(ad_label), ad_h2=_e(ad_h2), ad_body=ad_body,
             ad_list=ad_list, r_from=_e(r_from), r_fig=_e(r_fig), r_per=_e(r_per), r_note=_e(r_note), r_commit=_e(r_commit))
    if compare is not None:
        compare.attrs['class'] = 'btn btn--secondary'
    _finish(main_el, html, keep_last=(faq, close), script=True, page=page)
    _fill(main_el, {'cta': cta, 'compare': compare, 'vtabs': vt, 'r_cta': r_cta})
    if close is not None:                      # the closing band stays last, after the script tag
        main_el.append(close)
    return True


# ---------------------------------------------------------------------------------------------------------------
# how-you-work: the spine magnified over FlowDesk home, the eight ways each opened onto its first stage in the
# product, then the spine as switches over one roadmap item, beside the roadmap and Sage's reading of it

SPINE = [('Strategy', 'target', 'Objective'), ('Feedback', 'message-square', 'Feedback'),
         ('Opportunities', 'lightbulb', 'Opportunity'), ('Solutions', 'layers', 'Solution'),
         ('Experiments', 'flask', 'Experiment'), ('Roadmap', 'roadmap', None), ('Deliver', 'rocket', None)]

# Each way of working, in the words of its own page under solutions/: how the roadmap gets made today (four beats,
# each with who does it), and the first change its page proposes (stage 1) with the FlowDesk screen it happens on.
WAYS = {
    'sales-led': (
        [('Prospect', '“We need SSO and a custom report to sign.”'), ('Sales', 'Brings the ask to product, with the deal size attached.'),
         ('Product', 'Scopes it and moves it up the roadmap.'), ('Engineering', 'Ships it. The deal closes. Next ask.')],
        'Group asks by problem', 'Product links each new ask to a problem before scoping it.',
        'Sage looks across the wishes and finds the problem that would take care of them, then shows the accounts, revenue and '
        'quotes behind it.',
        ('opportunities', (80, 60, 1500, 440), 'Opportunities in the FlowDesk demo product: OPP-1 to OPP-5, each with its team, '
         'status and revenue impact.')),
    'enterprise-led': (
        [('Enterprise customer', 'At the QBR: “We need SAML groups and a custom audit export by renewal.”'),
         ('Account manager', 'Escalates it as a renewal risk.'), ('Product', 'Moves both ahead of the planned work.'),
         ('Next QBR', 'Another account, another list.')],
        'Find the shared problem', 'Before accepting a request, look for the problem behind it across accounts.',
        'Sage groups requests from different accounts by the problem behind them, with the revenue and quotes behind each problem.',
        ('feedback', (90, 60, 1250, 760), 'Feedback in the FlowDesk demo product: ideas and pain points from different accounts, '
         'such as “Two agents sent different answers to one customer”.')),
    'founder-led': (
        [('Founder', 'Back from a conference: “We need an AI assistant by Q2.”'), ('Product', 'Writes the spec and moves it to the top of the roadmap.'),
         ('Engineering', 'Drops the current work and starts building.'), ('Next month', 'A new idea arrives before the last one ships.')],
        'Write down the bet', 'For each big idea, record what it depends on and why it was chosen.',
        'Every roadmap item can carry the claims it depends on and the reason for the decision. Each claim shows one of four labels, '
        'from Backed by evidence to No evidence found.',
        ('assumptions', (90, 560, 1490, 440), 'Assumptions in the FlowDesk demo product: four counts above a table where each '
         'assumption has its evidence label, one Evidence disagrees and two No evidence found, and the roadmap items that use it.')),
    'product-led-growth': (
        [('Free user', 'Posts in the feedback widget: “Add dark mode.”'), ('Team', 'Sees 300 votes and puts it on the roadmap.'),
         ('Release', 'Ships it. Free users are happy.'), ('Next month', 'Conversion to paid hasn’t moved.')],
        'Weigh requests by value', 'Rank requests by who asks for them as well as how many.',
        'Sage groups requests by the problem behind them and ranks each problem by how many accounts have it, how much it hurts and '
        'what those accounts are worth.',
        ('opportunities', (700, 160, 900, 380), 'Opportunities in the FlowDesk demo product, the revenue impact of each beside its '
         'status: from $310,000 to $1,860,000.')),
    'engineering-led': (
        [('Engineer', 'Writes an RFC: “Rebuild sync on an event stream.”'), ('Architecture review', 'Approves it. The design is sound.'),
         ('Team', 'Spends two quarters on the rebuild.'), ('Customers', 'Notice nothing. They were asking for something else.')],
        'Name the problem in the RFC', 'Each RFC names the customer problem it serves.',
        'Opportunities link to the solutions that address them, so every technical bet shows the problem it’s for and the evidence '
        'behind that problem.',
        ('strategy-tree', (180, 170, 1400, 720), 'The strategy builder in the FlowDesk demo product: objectives branching into '
         'opportunities, the solutions under each and the experiments and backlog items below them.')),
    'delivery-led': (
        [('Stakeholder', 'Files a ticket: “Add export to PDF.”'), ('Product owner', 'Refines it and ranks it in the backlog.'),
         ('Team', 'Estimates, builds and ships it in the sprint.'), ('Sprint review', 'Done. Velocity up. Next ticket.')],
        'Link work to its reason', 'Each new epic names the problem or goal it serves.',
        'Objectives link to roadmap items and to the metric each item should move, so every epic shows why it exists. Jira keeps '
        'the status. Shorter Loop keeps the why.',
        ('roadmap', (80, 230, 1420, 700), 'The roadmap “FlowDesk 2026” in the FlowDesk demo product: epics and opportunities in '
         'Now, Next and Later lanes under two objectives, deflection quality and agent throughput.')),
    'data-led': (
        [('Dashboard', 'Activation drops 6% after the new onboarding.'), ('Analyst', 'Slices the funnel and finds the step where users leave.'),
         ('Team', 'Guesses why, ships a fix, runs an A/B test.'), ('Result', 'Flat. Next guess.')],
        'Add the reason', 'Bring support tickets, reviews and interview notes in next to the numbers.',
        'Sage links feedback to the metric it explains: who complained, about which step, and what those accounts are worth.',
        ('dashboard', (150, 120, 1420, 760), 'Home in the FlowDesk demo product: the Feedback stage in progress with six feedback '
         'items, above the KPI widgets for AI deflection rate, deflection accuracy and time to resolution.')),
    'product-agencies': (
        [('Client', 'Sends a 40-page spec and a launch date.'), ('Agency', 'Estimates, signs the statement of work and staffs the team.'),
         ('Team', 'Builds to spec, sprint by sprint.'), ('Launch', 'Delivered on time. Usage is low. Nobody knows why.')],
        'Raise the guesses early', 'Before signing the scope, review the unsupported requirements with the client.',
        'Each claim shows its status and its source document, so the conversation is about the client’s own material.',
        ('evidence-data', (90, 270, 1420, 600), 'Evidence data in the FlowDesk demo product: the documents uploaded for Sage to '
         'read, a PRD, a persona doc, an OKR doc and research, each with its processing status.')),
}


def how_you_work(main_el, page, s):
    rel = _rel(page)
    secs = [n for n in main_el.children if not n.is_text and n.tag == 'section']
    hero = main_el.find(cls='page-hero')
    cards = main_el.find(cls='pg-cells')
    close = main_el.find(lambda n: n.tag == 'section' and n.has_class('pg-close'))
    if hero is None or cards is None or len(secs) < 3:
        return False
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='page-hero__lead'))
    ctas = hero.find(cls='page-hero__ctas')
    note = _t(hero.find(cls='page-hero__note'))
    pick = cards.closest(lambda n: n.tag == 'section')
    pick_q = _t(pick.find(cls='eyebrow'))
    pick_h2 = _t(pick.find(tag='h2'))
    ways = [(a.attrs.get('href', ''), _t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in cards.find_all(tag='a')]
    see = [x for x in secs if not x.has_class('page-hero') and x is not pick and x is not close][-1]
    see_h2 = _t(see.find(tag='h2'))
    see_ps = [_t(x) for x in see.find(cls='lead').find_all(tag='p')]
    inspect = ('<a class="cv-inspect" href="%s" target="_blank" rel="noopener">Inspect FlowDesk in the live demo%s'
               '<span class="sr-only"> (opens in a new tab)</span></a>' % (_a(demo_mod.url('customer-support')), EXT))

    # ---- the eight ways: a list to pick from, each opening onto its first stage in the product ----
    tabs, panels = [], []
    for i, (href, name, line) in enumerate(ways, 1):
        slug = href.rstrip('/').split('/')[-2] if href.endswith('index.html') else href.rstrip('/').split('/')[-1]
        tabs.append('<button type="button" role="tab" id="cv-way-%d" aria-controls="cv-wayp-%d" aria-selected="%s" tabindex="%d" '
                    'class="cv-way"><span class="cv-way__name">%s</span><span class="cv-way__line">%s</span></button>'
                    % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _e(name), _e(line)))
        w = WAYS.get(slug)
        body = ''
        if w is not None:
            beats, st_name, st_change, st_does, (shot, box, alt) = w
            beat_li = ''.join('<li class="cv-beat"><span class="cv-beat__who">%s</span><span class="cv-beat__what">%s</span></li>'
                              % (_e(who), _e(what)) for who, what in beats)
            body = ('<div class="cv-wayp__today"><h4 class="cv-wayp__label">How the roadmap gets made today</h4>'
                    '<ol class="cv-beats">%s</ol></div>'
                    '<div class="cv-wayp__first"><div class="cv-wayp__words">'
                    '<h4 class="cv-wayp__label">The first change, stage 1: %s</h4>'
                    '<dl class="cv-wayp__dl"><div><dt>What changes</dt><dd>%s</dd></div>'
                    '<div><dt>What Shorter Loop does</dt><dd>%s</dd></div></dl>'
                    '</div><figure class="cv-wayp__shot">%s</figure>'
                    '<a class="cv-wayp__more" href="%s">All four stages for %s teams%s</a></div>'
                    % (beat_li, _e(st_name.lower()), _e(st_change), _e(st_does),
                       _crop(rel, shot, alt, box, 'cv-wayp__crop'),
                       _a(href), _e(name.lower() if name != 'Product agencies' else 'agency'), s('arrow-right')))
        panels.append('<div role="tabpanel" id="cv-wayp-%d" aria-labelledby="cv-way-%d" class="cv-wayp"%s>'
                      '<h3 class="cv-wayp__h">%s</h3>%s</div>'
                      % (i, i, '' if i == 1 else ' hidden', _e(line), body))

    stages = []
    for i, (name, icn, kind) in enumerate(SPINE, 1):
        if kind:
            stages.append('<li><button type="button" class="cv-stage" aria-pressed="false" data-cv-part="%d">'
                          '<span class="cv-stage__n" aria-hidden="true">%02d</span><span class="cv-stage__name">%s</span>'
                          '<span class="cv-stage__sw" aria-hidden="true"></span></button></li>' % (i, i, _e(name)))
        else:
            stages.append('<li><span class="cv-stage cv-stage--base"><span class="cv-stage__n" aria-hidden="true">%02d</span>'
                          '<span class="cv-stage__name">%s</span><span class="cv-stage__lock">%s<span class="sr-only">always on</span></span></span></li>'
                          % (i, _e(name), s('check')))
    chips = ''.join('<li class="cv-item__link cv-item__link--%d">%s%s</li>' % (i, s(icn), _e(kind))
                    for i, (name, icn, kind) in enumerate(SPINE, 1) if kind)

    spine_alt = ('Home in the FlowDesk demo product, “Welcome, Tim”: the strategy spine of seven stages, Strategy, Feedback, '
                 'Opportunities, Solutions, Experiments, Roadmap and Deliver, each with its count, above a Feedback card.')
    html = (
        '<section class="cv-hero cv-whero" aria-labelledby="cv-title"><div class="cv-wrap cv-whero__grid">'
        '<div class="cv-whero__text"><h1 id="cv-title" class="cv-title">%(h1)s</h1><p class="cv-lede">%(lede)s</p>'
        '<div class="cv-actions"><i data-cv-slot="ctas"></i></div><p class="cv-note">%(note)s</p></div>'
        '<figure class="cv-mag" aria-labelledby="cv-mag-cap">'
        '<div class="cv-mag__stage"><div class="cv-mag__win">%(home)s</div>'
        '<div class="cv-mag__lens">%(spine)s</div></div>'
        '<figcaption id="cv-mag-cap" class="cv-mag__cap"><span>Seven parts, one spine: home in the FlowDesk demo product, '
        'its strategy spine magnified.</span>%(inspect)s</figcaption></figure>'
        '</div></section>'
        # the ways
        '<section class="cv-band cv-band--alt cv-ways" aria-labelledby="cv-ways-h"><div class="cv-wrap">'
        '<div class="cv-head"><h2 id="cv-ways-h">%(pick_h2)s</h2><p class="cv-intro">%(pick_q)s</p></div>'
        '<div class="cv-ways__grid" data-w2-tabs data-w2-noauto data-tab="1">'
        '<div class="cv-ways__list" role="tablist" aria-orientation="vertical" aria-label="Ways of working">%(tabs)s</div>'
        '<div class="cv-ways__panels">%(panels)s</div></div></div></section>'
        # the switches
        '<section class="cv-band cv-own" aria-labelledby="cv-own-h"><div class="cv-wrap">'
        '<div class="cv-own__head"><h2 id="cv-own-h">%(see_h2)s</h2><p class="cv-intro">%(p1)s</p></div>'
        '<div class="cv-setup is-none" data-cv-setup>'
        '<div class="cv-setup__spine"><p class="cv-setup__label" id="cv-setup-l">Switch on the parts your team uses</p>'
        '<ol class="cv-spine" aria-labelledby="cv-setup-l">%(stages)s</ol></div>'
        '<div class="cv-setup__stage">'
        '<article class="cv-item" aria-label="A roadmap item in the FlowDesk demo product" aria-live="polite">'
        '<p class="cv-item__where">%(road)s<span>FlowDesk 2026</span><span class="cv-item__lane">Next</span></p>'
        '<p class="cv-item__title"><span class="cv-item__key">EP-2</span>Confidence scoring and auto-send control</p>'
        '<p class="cv-item__sub">Behind it</p>'
        '<ul class="cv-item__links">%(chips)s<li class="cv-item__none">%(warn)s<span>Sage: nothing behind this item yet</span></li></ul>'
        '<p class="cv-item__foot"><span class="cv-item__ship">%(rocket)sShips as planned</span></p>'
        '</article>'
        '<p class="cv-setup__say">%(p2)s</p>'
        '</div></div>'
        '<figure class="cv-answer" aria-labelledby="cv-answer-cap">'
        '<div class="cv-answer__stage"><div class="cv-answer__plan">%(roadmap)s</div>'
        '<div class="cv-answer__check">%(table)s</div></div>'
        '<figcaption id="cv-answer-cap" class="cv-answer__cap"><p><span class="cv-answer__k">The plan.</span> The roadmap “FlowDesk 2026” in '
        'the FlowDesk demo product, EP-2 in the Next lane.</p><p><span class="cv-answer__k">The check.</span> Asked which roadmap items '
        'rest on assumptions no evidence backs yet, Sage lists each item, the assumption it reads into it and what the evidence says.</p>'
        '</figcaption></figure>'
        '</div></section>'
    ) % dict(h1=_e(h1), lede=_e(lede), note=_e(note), pick_h2=_e(pick_h2), pick_q=_e(pick_q),
             tabs=''.join(tabs), panels=''.join(panels), inspect=inspect,
             home=_pair_img(rel, 'dashboard', spine_alt, 'cv-mag__img', eager=True),
             spine=_pair_img(rel, 'convert-spine', '', 'cv-mag__lensimg', eager=True, w=2540, h=380, base=APP + 'detail/'),
             see_h2=_e(see_h2), p1=_e(see_ps[0] if see_ps else ''), p2=_e(' '.join(see_ps[1:])),
             stages=''.join(stages), chips=chips, road=s('roadmap'), warn=s('alert-triangle'), rocket=s('rocket'),
             roadmap=_pair_img(rel, 'roadmap', 'The roadmap “FlowDesk 2026” in the FlowDesk demo product: Now, Next and Later lanes '
                               'under two objectives, deflection quality and agent throughput; EP-2 “Confidence scoring and '
                               'auto-send control” sits in Next.', 'cv-answer__img'),
             table=_pair_img(rel, 'convert-sage-table', 'Part of a Sage answer in the FlowDesk demo product: a table of roadmap '
                             'items, the assumption Sage reads into each, and what the evidence says; for OPP-1 and EP-1, '
                             '“Sources conflict on the baseline”.', 'cv-answer__img', w=1440, h=615, base=APP + 'detail/'))
    _finish(main_el, html, keep_last=(close,), script=True, page=page)
    _fill(main_el, {'ctas': ctas})
    if close is not None:
        main_el.append(close)
    return True
