"""/design-partner, laid out again (2026-12-13).

The page's words are its own (read from the built DOM after every copy fix has run); the structure is new:
the hero puts the real product beside the invitation, "your mess" is set large as the page's one type moment,
the four questions sit beside screenshots of the part of the product each one tests, the bargain is one
ledger read across, the three steps run into the twelve-month term, and the application keeps its form
untouched. Screenshots are the FlowDesk demo product (assets/images/home/), light and dark.
"""
import re
from html import escape

from . import dom

HOME = 'assets/images/home/'
# question area -> (screenshot, alt text)
AREA_SHOTS = {
    'Discovery': ('library', 'Library of interviews, support digests and documents, each read and analysed'),
    'Reasoning': ('assumption-map', 'Assumption map: what the team believes, placed by importance and evidence'),
    'Roadmapping': ('version', 'A version with its hypothesis, success criteria and scope'),
    'Learning': ('assessment', 'Assessment: what happened, what changed in our understanding, what to do next'),
}
SHOT_SIZES = {'strategy-tree': (2400, 1500), 'library': (2400, 1500), 'assumption-map': (2400, 1500),
              'version': (2400, 1500), 'assessment': (1520, 1020)}
DARK = ('strategy-tree', 'library', 'assumption-map', 'version')   # assessment has no clean dark capture


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _inner(n):
    return n.inner_html().strip() if n is not None else ''


def _shot(rel, name, alt, cls='', loading='lazy'):
    w, h = SHOT_SIZES[name]
    img = ('<img class="dp-shot__img %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="%s" decoding="async">')
    out = img % ('w2-shot--light' if name in DARK else '', rel, HOME, name, escape(alt), w, h, loading)
    if name in DARK:
        out += img % ('w2-shot--dark', rel, HOME, name + '-dark', '', w, h, loading)
    return '<div class="dp-shot %s">%s</div>' % (cls, out)


def design_partner(main_el, page):
    secs = [s for s in main_el.children if not s.is_text and s.tag == 'section']
    if len(secs) < 11 or main_el.find(cls='dp-hero') is not None:
        return
    rel = '../' * len([p for p in page.strip('/').split('/') if p])
    hero, why, build, areas, bargain, steps, term, advocacy, quote, wrong, apply_ = secs[:11]

    # ---- the words, as the page has them ----
    h1 = _t(hero.find(tag='h1'))
    hero_ps = [p for p in hero.find(cls='page-hero__lead').find_all(tag='p')]
    lede = [_inner(p) for p in hero_ps[:2]]
    note = _t(hero_ps[2]) if len(hero_ps) > 2 else ''

    why_h2 = _t(why.find(tag='h2'))
    why_ps = [p for p in why.find(cls='lb-richtext').find_all(tag='p')]
    why_intro = _inner(why_ps[0])
    mess = [m.strip() for m in re.split(r'(?<=\.)\s+', _t(why_ps[1])) if m.strip()]
    why_close = _t(why_ps[2]) if len(why_ps) > 2 else ''

    build_h2 = _t(build.find(tag='h2'))
    build_ps = [_inner(p) for p in build.find(cls='lb-richtext').find_all(tag='p')]
    test_title = _t(build.find_all(tag='header')[-1].find(tag='p'))
    tests = [_t(li) for li in build.find(tag='ul').find_all(tag='li')]

    rows = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in areas.find_all(tag='li')]

    barg_h2 = _t(bargain.find(tag='h2'))
    barg_lede = _t(bargain.find(cls='lead'))
    sides = bargain.find_all(tag='ol')
    side_titles = [_t(h) for h in bargain.find_all(tag='h2')[1:3]]
    you, we = ([_t(li) for li in o.find_all(tag='li')] for o in sides[:2])

    cards = []
    for c in steps.find_all(cls='lb-card'):
        cards.append((_t(c.find(cls='eyebrow')), _t(c.find(cls='lb-card__title')), _t(c.find(cls='lb-card__body'))))

    term_h2 = _t(term.find(tag='h2'))
    term_p = _t(term.find(cls='lb-richtext'))

    adv_h2 = _t(advocacy.find(tag='h2'))
    adv_lede = _t(advocacy.find(cls='lead'))
    adv = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in advocacy.find_all(tag='li')]

    q_h2 = _t(quote.find(tag='h2'))
    q_lede = _t(quote.find(cls='lead'))
    q_text = quote.find(cls='testimonial-text').find(tag='p').inner_html()
    q_paras = [p.strip() for p in re.split(r'(?:<br\s*/?>\s*){2}', q_text) if p.strip()]
    q_img = quote.find(tag='img')
    q_name = _t(quote.find(cls='author-name'))
    q_role = _t(quote.find(cls='author-title'))

    wrong_h2 = _t(wrong.find(tag='h2'))
    wrong_items = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in wrong.find_all(tag='li')]

    app_h2 = _t(apply_.find(tag='h2'))
    app_lede = _t(apply_.find(cls='lead'))
    form = apply_.find(tag='form')
    fine = form.find(cls='lb-form__fineprint')
    after = [s.strip() for s in re.split(r'(?<=\.)\s+', _t(fine)) if s.strip()] if fine is not None else []
    if fine is not None:
        fine.remove()

    # ---- the page ----
    H = []
    H.append(
        '<section class="dp-hero" aria-labelledby="dp-title"><div class="dp-wrap dp-hero__grid" data-enter>'
        '<div class="dp-hero__text">'
        '<h1 id="dp-title" class="dp-hero__title">%s</h1>%s'
        '<div class="dp-actions"><a class="btn btn--primary btn--lg" href="#apply">Apply to be a design partner</a>'
        '<a class="btn btn--secondary btn--lg" href="#terms">Read the terms</a></div>'
        '<p class="dp-hero__note"><span class="dp-status"><span class="dp-status__dot" aria-hidden="true"></span>Applications open</span> %s</p></div>'
        '%s</div></section>'
        % (_e(h1), ''.join('<p class="dp-hero__lede">%s</p>' % p for p in lede), _e(note),
           _shot(rel, 'strategy-tree', 'FlowDesk strategy canvas: objectives, opportunities and solutions with their scores',
                 'dp-shot--hero', 'eager')))

    H.append(
        '<section class="dp-band dp-mess" aria-labelledby="dp-why"><div class="dp-wrap">'
        '<div class="dp-mess__head"><h2 id="dp-why" class="dp-h2">%s</h2><p class="dp-lede">%s</p></div>'
        '<ul class="dp-mess__list">%s</ul>'
        '<p class="dp-mess__close">%s</p></div></section>'
        % (_e(why_h2), why_intro, ''.join('<li>%s</li>' % _e(m) for m in mess), _e(why_close)))

    H.append(
        '<section class="dp-band dp-band--alt" aria-labelledby="dp-build"><div class="dp-wrap dp-split">'
        '<div><h2 id="dp-build" class="dp-h2">%s</h2>%s</div>'
        '<div class="dp-tests"><h3 class="dp-h3">%s</h3><ul class="dp-rules">%s</ul></div>'
        '</div></section>'
        % (_e(build_h2), ''.join('<p class="dp-lede">%s</p>' % p for p in build_ps), _e(test_title),
           ''.join('<li>%s</li>' % _e(x) for x in tests)))

    tabs, panels = [], []
    for i, (area, q) in enumerate(rows):
        name, alt = AREA_SHOTS.get(area, ('strategy-tree', area))
        on = i == 0
        tabs.append('<button type="button" role="tab" id="dp-tab-%d" aria-controls="dp-panel-%d" aria-selected="%s" '
                    'tabindex="%d" class="dp-q"><span class="dp-q__area">%s</span><span class="dp-q__text">%s</span></button>'
                    % (i, i, 'true' if on else 'false', 0 if on else -1, _e(area), _e(q)))
        panels.append('<div role="tabpanel" id="dp-panel-%d" aria-labelledby="dp-tab-%d" class="dp-panel"%s>%s</div>'
                      % (i, i, '' if on else ' hidden', _shot(rel, name, alt)))
    H.append(
        '<section class="dp-band" aria-labelledby="dp-areas"><div class="dp-wrap">'
        '<h2 id="dp-areas" class="dp-h2 dp-h2--narrow">Four questions we can only answer inside a real team.</h2>'
        '<div class="dp-agenda" data-w2-tabs><div class="dp-agenda__list" role="tablist" aria-label="Questions">%s</div>'
        '<div class="dp-agenda__view">%s</div></div></div></section>'
        % (''.join(tabs), ''.join(panels)))

    labels = [escape(t.rstrip('.')) for t in side_titles[:2]]
    ledger = ''.join('<tr><td class="dp-ledger__n" aria-hidden="true">%d</td><td data-label="%s">%s</td><td data-label="%s">%s</td></tr>'
                     % (i + 1, labels[0], _e(a), labels[1], _e(b)) for i, (a, b) in enumerate(zip(you, we)))
    H.append(
        '<section class="dp-band dp-band--alt" id="terms" aria-labelledby="dp-bargain"><div class="dp-wrap">'
        '<div class="dp-head"><h2 id="dp-bargain" class="dp-h2">%s</h2><p class="dp-lede">%s</p></div>'
        '<table class="dp-ledger"><thead><tr><td aria-hidden="true"></td><th scope="col">%s</th><th scope="col">%s</th></tr></thead>'
        '<tbody>%s</tbody></table></div></section>'
        % (_e(barg_h2), _e(barg_lede), _e(side_titles[0]), _e(side_titles[1]), ledger))

    step_html = ''.join('<li class="dp-step"><span class="dp-step__n" aria-hidden="true">%d</span>'
                        '<p class="dp-step__kind">%s</p><h3 class="dp-h3">%s</h3><p>%s</p></li>'
                        % (i + 1, _e(k), _e(t), _e(b)) for i, (k, t, b) in enumerate(cards))
    H.append(
        '<section class="dp-band" aria-labelledby="dp-how"><div class="dp-wrap">'
        '<h2 id="dp-how" class="dp-h2">How the partnership runs.</h2>'
        '<ol class="dp-steps">%s</ol>'
        '<div class="dp-term"><div class="dp-term__text"><h3 class="dp-h3 dp-term__title">%s</h3><p>%s</p></div>'
        '<ol class="dp-term__line" aria-label="The design-partner term">'
        '<li class="dp-term__stop"><span class="dp-term__dot" aria-hidden="true"></span><strong>Before you join</strong>'
        '<span>Period, support and commercial terms agreed</span></li>'
        '<li class="dp-term__stop dp-term__stop--run"><span class="dp-term__dot" aria-hidden="true"></span>'
        '<strong>The design-partner period</strong><span>Live work, regular sessions, early access</span></li>'
        '<li class="dp-term__stop"><span class="dp-term__dot" aria-hidden="true"></span><strong>Afterwards</strong>'
        '<span>What happens next, already agreed</span></li></ol></div>'
        '</div></section>'
        % (step_html, _e(term_h2), _e(term_p)))

    img = ''
    if q_img is not None:
        img = ('<img class="dp-voice__photo" src="%sassets/images/people/jeroen-bezemer-coolprofs.webp" alt="" '
               'width="480" height="600" loading="lazy" decoding="async">' % rel)
    H.append(
        '<section class="dp-band dp-band--alt" aria-labelledby="dp-practice"><div class="dp-wrap dp-voice">'
        '<div class="dp-voice__side"><h2 id="dp-practice" class="dp-h2">%s</h2><p class="dp-lede">%s</p>'
        '<div class="dp-voice__who">%s<p><strong>%s</strong><span>%s</span></p></div></div>'
        '<blockquote class="dp-voice__quote">%s</blockquote></div></section>'
        % (_e(q_h2), _e(q_lede), img, _e(q_name), _e(q_role), ''.join('<p>%s</p>' % p for p in q_paras)))

    def items(lst, cls):
        return ''.join('<li class="%s"><p class="dp-item__title">%s</p><p>%s</p></li>' % (cls, _e(a), _e(b)) for a, b in lst)
    H.append(
        '<section class="dp-band" aria-labelledby="dp-rules"><div class="dp-wrap">'
        '<h2 id="dp-rules" class="dp-h2">Ground rules, written down before you apply.</h2>'
        '<div class="dp-split dp-split--even">'
        '<div><h3 class="dp-h3">%s</h3><p class="dp-sub">%s</p><ul class="dp-items">%s</ul></div>'
        '<div><h3 class="dp-h3">%s</h3><ul class="dp-items">%s</ul></div>'
        '</div></div></section>'
        % (_e(adv_h2), _e(adv_lede), items(adv, 'dp-item dp-item--ask'), _e(wrong_h2), items(wrong_items, 'dp-item dp-item--no')))

    H.append(
        '<section class="dp-band dp-band--alt" id="apply" aria-labelledby="dp-apply"><div class="dp-wrap dp-apply">'
        '<div class="dp-apply__side"><h2 id="dp-apply" class="dp-h2">%s</h2><p class="dp-lede">%s</p>'
        '<h3 class="dp-h3">After you apply</h3><ol class="dp-after">%s</ol></div>'
        '<div class="dp-apply__form" data-form-slot></div></div></section>'
        % (_e(app_h2), _e(app_lede), ''.join('<li>%s</li>' % _e(s) for s in after)))

    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    main_el.add_class('dp')
    main_el.find(cls='dp-apply__form').append(form)
    _fields(form)


# A question as a label makes "… is required." read badly: these say what to do instead.
MESSAGES = {
    'dp-product': 'Tell us what you are building and who it is for.',
    'dp-decision': 'Tell us the decision you are struggling with.',
    'dp-email': 'Enter the email address we should write back to.',
}


def _fields(form):
    """The form takes the app's field look (w2-fields): a hint sits under its box, as a
    Material hint does, and the required mark is drawn by the stylesheet, not typed."""
    form.add_class('w2-fields')
    for field in form.find_all(cls='lb-form__field'):
        lab = field.find(tag='label')
        if lab is not None and field.tag != 'fieldset':
            t = _t(lab)
            if t.endswith('*'):
                lab.children = [dom.text(_e(t.rstrip('* ').strip()))]
        ctl0 = field.find(pred=lambda n: n.tag in ('input', 'textarea', 'select'))
        if ctl0 is not None and ctl0.attrs.get('id') in MESSAGES:
            ctl0.attrs['data-w2-msg'] = MESSAGES[ctl0.attrs['id']]
        hint = field.find(cls='lb-form__hint')
        ctl = field.find(pred=lambda n: n.tag in ('input', 'textarea', 'select'))
        if hint is not None and ctl is not None and field.tag != 'fieldset':
            hint.remove()
            field.append(hint)
            hid = (ctl.attrs.get('id') or 'dp') + '-hint'
            hint.attrs['id'] = hid
            ctl.attrs['aria-describedby'] = hid
