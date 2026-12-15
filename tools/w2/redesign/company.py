"""Company pages, laid out again (2026-12-13): about-us, terms-and-conditions, privacy-policy.

About us tells the company's story the way the product tells a bet's: the assumption baked into the old name is
rated live in the hero (it flips to "Evidence disagrees" and Prodeasy becomes Shorter Loop), the three things we got
wrong sit in the app's assumption register, the four handoffs of "the premise got bigger" are tabs over the FlowDesk
screens they pass between, the values are a ledger of what each costs, the small-team hypothesis is a hypothesis
card backed by the team's own account, and the boring facts are the app's properties panel. Every word is the
page's own (read from the built DOM); careers.py reads .pg-faces, article.pg-member and the values' rowheaders
from the built page, so those keep their markup.

The legal pages keep every word of their text. They become a reading document: a 68ch column, a contents rail
whose bars show each section's length and fill as it is read, the current section marked, a link on every
heading, "Last updated" shown plainly and a print layout.
"""
import os
import re
from html import escape

from .. import dom
from .. import icons as I

APP = 'assets/images/app/'


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _inner(n):
    return n.inner_html().strip() if n is not None else ''


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def build(main_el, page):
    p = page.strip('/')
    if p == 'about-us':
        return about(main_el, page)
    if p in ('terms-and-conditions', 'privacy-policy'):
        return legal(main_el, page)
    return False


# ------------------------------------------------------------------------------------------------ about us

SHOTS = {
    'evidence-data': ('Evidence data', 'Evidence data in the FlowDesk demo product: uploaded documents such as a PRD, '
                      'a persona doc and an OKR doc, each with its processing status.'),
    'strategy-tree': ('Strategy builder', 'The strategy builder in the FlowDesk demo product: objectives branching into '
                      'opportunities, solutions and experiments.'),
    'roadmap': ('Roadmap', 'The FlowDesk 2026 roadmap in the demo product: Now, Next and Later lanes by objective, '
                'holding opportunities and epics.'),
    'backlog': ('Product backlog', 'The product backlog in the FlowDesk demo product: epics EP-1 to EP-5 with their status.'),
    'versions': ('Versions', 'Versions in the FlowDesk demo product: four active bets, the next release REL-46, '
                 'and the outcome of each version.'),
}
HANDOFFS = [('evidence-data', 'strategy-tree'), ('strategy-tree', 'roadmap'), ('roadmap', 'backlog'), ('backlog', 'versions')]


def _win(rel, name, cls, alt=True):
    label, text = SHOTS[name]
    img = ('<img class="co-win__img co-win__img--' + name + ' %s" src="%s%s%s.webp" alt="%s" width="1600" height="1000" '
           'loading="lazy" decoding="async">')
    return ('<figure class="co-win %s"><figcaption class="co-win__bar"><span class="co-win__dots" aria-hidden="true">'
            '<span></span><span></span><span></span></span>%s</figcaption><div class="co-win__frame">%s%s</div></figure>'
            % (cls, _e(label), img % ('w2-shot--light', rel, APP, name, _a(text if alt else '')),
               img % ('w2-shot--dark', rel, APP, name + '-dark', '')))


def _sec(main_el, title):
    for s in main_el.children:
        if not s.is_text and s.tag == 'section':
            h = s.find(tag='h2')
            if h is not None and _t(h) == title:
                return s
    return None


def about(main_el, page):
    if main_el.find(cls='co-hero') is not None:
        return
    secs = [s for s in main_el.children if not s.is_text and s.tag == 'section']
    hero = main_el.find(cls='page-hero')
    story = _sec(main_el, 'How Prodeasy became Shorter Loop')
    premise = _sec(main_el, 'The original premise got bigger.')
    values = _sec(main_el, 'Some things didn’t change.')
    team = _sec(main_el, 'The team.')
    facts = _sec(main_el, 'The boring facts.')
    close = main_el.find(cls='pg-close')
    if None in (hero, story, premise, values, team, facts, close):
        return False
    rel = '../' * len([x for x in page.strip('/').split('/') if x])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)

    # ---- hero ----
    h1 = _t(hero.find(tag='h1'))
    lede = [_inner(p) for p in hero.find(cls='page-hero__lead').find_all(tag='p')]
    faces = hero.find(cls='pg-faces')
    if faces is not None:
        faces.remove()

    # ---- story ----
    st_h2 = _t(story.find(tag='h2'))
    st_lede = [_inner(p) for p in story.find(cls='lead').find_all(tag='p')]
    st_rich = story.find(cls='lb-richtext')
    st_big = _inner(st_rich.find(cls='rt-p--large'))
    st_body = [_inner(p) for p in st_rich.find_all(tag='p') if not p.has_class('rt-p--large')]
    wrong_title = _t(story.find(cls='pg-lessons__title'))
    lessons = [(_t(li.find(cls='pg-lessons__name')), _t(li.find_all(tag='p')[-1])) for li in story.find(cls='pg-lessons__list').find_all(tag='li')]
    then = story.find(cls='pg-then')
    then_big = _inner(then.find(cls='rt-p--large'))
    then_body = [_inner(p) for p in then.find(cls='lb-richtext').find_all(tag='p') if not p.has_class('rt-p--large')]
    cmp_heads = [_t(c) for c in then.find(cls='cmp-row--head').find_all(cls='cmp-cell')]
    cmp_pairs = [(_t(g.find(cls='cmp-cell--before')), _t(g.find(cls='cmp-cell--after'))) for g in then.find_all(cls='cmp-group')]
    renamed = next((x for x in then_body if 'Prodeasy' in x), '')
    easy = re.search(r'that (product management could somehow be made easy)', re.sub(r'<[^>]+>', '', renamed))
    easy = (easy.group(1)[0].upper() + easy.group(1)[1:] + '.') if easy else ''
    learned = re.search(r'(Product work involves .*?months\.)', re.sub(r'<[^>]+>', '', renamed))
    learned = learned.group(1) if learned else ''

    # ---- premise ----
    pr_h2 = _t(premise.find(tag='h2'))
    pr_rich = premise.find(cls='lb-richtext')
    pr_big = _inner(pr_rich.find(cls='rt-p--large'))
    pr_body = _t(next(p for p in pr_rich.find_all(tag='p') if not p.has_class('rt-p--large')))
    define = _inner(premise.find(cls='pg-define'))
    sents = [x.strip() for x in re.split(r'(?<=\.)\s+', pr_body) if x.strip()]
    pr_first = sents[0] if sents else ''
    pr_moves = [x for x in sents if 'becomes' in x]
    pr_last = next((x for x in sents if x.startswith('At every handoff')), '')

    # ---- values ----
    va_h2 = _t(values.find(tag='h2'))
    va_lede = [_inner(p) for p in values.find(cls='lead').find_all(tag='p')]
    va_body = _inner(values.find(cls='lb-stacked').find(cls='lb-richtext').find(tag='p'))
    led = values.find(cls='pg-ledger')
    led_heads = [_t(c) for c in led.find(cls='pg-ledger__head').find_all(tag='span')]
    rows = []
    for r in led.find_all(cls='pg-ledger__row'):
        cells = [c for c in r.children if not c.is_text]
        lab = cells[2].find(cls='pg-ledger__label')
        lab_t = _t(lab)
        if lab is not None:
            lab.remove()
        rows.append((_t(cells[0].find(tag='h3')), _t(cells[1]), lab_t, _t(cells[2])))

    # ---- team ----
    tm_h2 = _t(team.find(tag='h2'))
    tm_lede = [_t(p) for p in team.find(cls='lead').find_all(tag='p')]
    members = team.find_all(cls='pg-member')
    for m in members:
        m.remove()
    claim = _t(team.find(cls='pg-team__claim'))
    story_ps = [_inner(p) for p in team.find(cls='pg-team__story').find_all(tag='p')]
    more = _inner(team.find(cls='pg-team__more'))
    hyp = next((x for x in tm_lede if 'hypothesis' in x), '')
    small = next((x for x in tm_lede if x != hyp), '')

    # ---- facts ----
    fa_h2 = _t(facts.find(tag='h2'))
    fa_lede = [_inner(p) for p in facts.find(cls='lead').find_all(tag='p')]
    fa_rows = [(_t(d.find(tag='dt')), _t(d.find(tag='dd'))) for d in facts.find(cls='pg-facts').find_all(tag='div')]
    fa_icon = {'Incorporated': 'file-text', 'Funding': 'scale', 'Team': 'users', 'Data residency': 'database'}

    H = []
    # hero: the words, and the assumption in our old name being rated
    H.append(
        '<section class="co-hero" aria-labelledby="co-title"><div class="co-wrap co-hero__grid">'
        '<div class="co-hero__text"><h1 id="co-title" class="co-hero__title">%s</h1>'
        '<p class="co-hero__lede">%s</p><div class="co-hero__faces"></div></div>'
        '<div class="co-hero__stage">'
        '<article class="co-card co-card--hero" aria-label="The assumption in our old name, rated">'
        '<header class="co-card__head"><span class="co-card__kind">%sAssumption in our name</span>'
        '<span class="co-state"><span class="co-pill co-pill--neutral co-state__was" aria-hidden="true">Not checked yet</span>'
        '<span class="co-pill co-pill--danger co-state__now">Evidence disagrees</span></span></header>'
        '<p class="co-card__title">%s</p>'
        '<ol class="co-card__log">'
        '<li class="co-log co-later co-later--1"><span class="co-log__mark co-log__mark--info" aria-hidden="true">%s</span>'
        '<span class="co-log__when">What we learned</span><span class="co-log__what">%s</span></li></ol>'
        '<footer class="co-card__foot co-later co-later--3"><span class="co-rename">'
        '<s class="co-rename__old">Prodeasy</s>%s<span class="co-rename__new">'
        '<svg class="co-rename__mark" aria-hidden="true" viewBox="0 0 32 20"><use href="#logo-mark"></use></svg>Shorter Loop</span></span></footer>'
        '</article>'
        '<p class="co-hero__replay"><button type="button" class="co-replay" data-w2-replay="co-card--hero">%sPlay it again</button>'
        '<a class="co-link" href="#co-story">How we got here</a></p>'
        '</div></div></section>'
        % (_e(h1), lede[0] if lede else '', s('lightbulb'), _e(easy), s('inbox'), _e(learned),
           s('arrow-right'), s('rotate-ccw')))

    # how Prodeasy became Shorter Loop: the register of what we got wrong
    reg = ''.join(
        '<tr><th scope="row">%s</th><td>%s</td>'
        '<td class="co-reg__state"><span class="co-pill co-pill--danger">Evidence disagrees</span></td></tr>'
        % (_e(n), _e(d)) for n, d in lessons)
    xl = ''.join('<tr><td data-label="%s">%s</td><td class="co-xl__arrow" aria-hidden="true">%s</td><th scope="row" data-label="%s">%s</th></tr>'
                 % (_a(cmp_heads[0]), _e(a), s('arrow-right'), _a(cmp_heads[1]), _e(b)) for a, b in cmp_pairs)
    H.append(
        '<section class="co-band co-band--alt" id="co-story" aria-labelledby="co-story-h"><div class="co-wrap">'
        '<div class="co-split"><div><h2 id="co-story-h" class="co-h2">%s</h2>%s</div>'
        '<div><p class="co-statement">%s</p>%s</div></div>'
        '<figure class="co-reg" aria-labelledby="co-reg-h">'
        '<figcaption class="co-reg__top"><h3 id="co-reg-h" class="co-h3">%s</h3>'
        '<span class="co-reg__count">%d assumptions</span></figcaption>'
        '<div class="co-reg__scroll"><table class="co-reg__table"><thead><tr><th scope="col">What we did</th><th scope="col">What we learned</th>'
        '<th scope="col">Evidence</th></tr></thead><tbody>%s</tbody></table></div></figure>'
        '<div class="co-split co-split--then"><div><p class="co-statement">%s</p>%s</div>'
        '<table class="co-xl"><thead><tr><th scope="col">%s</th><td aria-hidden="true"></td><th scope="col">%s</th></tr></thead>'
        '<tbody>%s</tbody></table></div>'
        '</div></section>'
        % (_e(st_h2), ''.join('<p class="co-lede">%s</p>' % x for x in st_lede), st_big,
           ''.join('<p class="co-body">%s</p>' % x for x in st_body),
           _e(wrong_title), len(lessons), reg,
           then_big, ''.join('<p class="co-body">%s</p>' % x for x in then_body),
           _e(cmp_heads[0]), _e(cmp_heads[1]), xl))

    # the premise got bigger: the four handoffs over the screens they pass between
    tabs = ''.join(
        '<button type="button" role="tab" id="co-hand-%d" aria-controls="co-handp-%d" aria-selected="%s" tabindex="%d" class="co-hand__tab">'
        '<span class="co-hand__node" aria-hidden="true"></span><span>%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _e(m)) for i, m in enumerate(pr_moves, 1))
    panels = ''.join(
        '<div role="tabpanel" id="co-handp-%d" aria-labelledby="co-hand-%d" class="co-hand__panel"%s>'
        '<div class="co-stack">%s%s<span class="co-seam" aria-hidden="true">%s</span></div></div>'
        % (i, i, '' if i == 1 else ' hidden', _win(rel, a, 'co-win--back', alt=True), _win(rel, b, 'co-win--front'), s('alert-triangle'))
        for i, (a, b) in enumerate(HANDOFFS[:len(pr_moves)], 1))
    H.append(
        '<section class="co-band" aria-labelledby="co-premise"><div class="co-wrap">'
        '<div class="co-split"><div><h2 id="co-premise" class="co-h2">%s</h2></div>'
        '<div><p class="co-statement">%s</p><p class="co-body">%s</p></div></div>'
        '<div class="co-hand" data-w2-tabs data-tab="1">'
        '<div class="co-hand__side"><div class="co-hand__tabs" role="tablist" aria-label="Where the reasoning can disappear">%s</div>'
        '<p class="co-hand__note">%s%s</p></div>'
        '<div class="co-hand__panels">%s</div></div>'
        '<blockquote class="co-define">%s</blockquote>'
        '</div></section>'
        % (_e(pr_h2), pr_big, _e(pr_first), tabs, s('alert-triangle'), _e(pr_last), panels, define))

    # some things didn't change: the values, with what each costs
    lrows = ''.join(
        '<div class="co-ledger__row" role="row"><div role="rowheader"><h3>%s</h3></div>'
        '<div role="cell" class="co-ledger__means"><span class="co-ledger__label" aria-hidden="true">%s</span><p>%s</p></div>'
        '<div role="cell" class="co-ledger__cost"><p><span class="co-ledger__label co-ledger__label--cost">%s</span> %s</p></div></div>'
        % (_e(h), _e(led_heads[1]), _e(m), _e(lt), _e(c)) for h, m, lt, c in rows)
    H.append(
        '<section class="co-band co-band--alt" aria-labelledby="co-values"><div class="co-wrap">'
        '<div class="co-split"><div><h2 id="co-values" class="co-h2">%s</h2>%s</div><div><p class="co-body co-body--first">%s</p></div></div>'
        '<div class="co-ledger" role="table" aria-label="Our values and what they cost us">'
        '<div class="co-ledger__head" role="row">%s</div>%s</div>'
        '</div></section>'
        % (_e(va_h2), ''.join('<p class="co-lede">%s</p>' % x for x in va_lede), va_body,
           ''.join('<span role="columnheader">%s</span>' % _e(x) for x in led_heads), lrows))

    # the team: portraits, then the hypothesis with the team's own account behind it
    H.append(
        '<section class="co-band" id="co-team" aria-labelledby="co-team-h"><div class="co-wrap">'
        '<div class="co-head"><h2 id="co-team-h" class="co-h2">%s</h2><p class="co-lede">%s</p></div>'
        '<div class="pg-team pg-team--portraits co-team"><div class="pg-team__grid co-team__grid"></div></div>'
        '<div class="co-split co-split--hyp">'
        '<article class="co-card co-card--hyp" aria-labelledby="co-hyp-h">'
        '<header class="co-card__head"><span class="co-card__kind">%sHypothesis</span>'
        '<span class="co-pill co-pill--success">Backed by evidence</span></header>'
        '<p class="co-card__title">%s</p>'
        '<p class="co-card__verdict" id="co-hyp-h">%s%s</p></article>'
        '<div class="co-hyp__story">%s<p class="co-more">%s</p></div></div>'
        '</div></section>'
        % (_e(tm_h2), _e(small), s('flask'), _e(hyp), s('check-circle'), _e(claim),
           ''.join('<p class="co-body">%s</p>' % x for x in story_ps), more))

    # the boring facts: the app's properties panel
    props = ''.join('<div class="co-props__row"><dt>%s%s</dt><dd>%s</dd></div>' % (s(fa_icon.get(k, 'info')), _e(k), _e(v))
                    for k, v in fa_rows)
    H.append(
        '<section class="co-band co-band--alt" aria-labelledby="co-facts"><div class="co-wrap co-split co-split--facts">'
        '<div><h2 id="co-facts" class="co-h2">%s</h2>%s</div>'
        '<div class="co-props"><p class="co-props__title">Properties</p><dl class="co-props__list">%s</dl></div>'
        '</div></section>'
        % (_e(fa_h2), ''.join('<p class="co-lede">%s</p>' % x for x in fa_lede), props))

    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    if faces is not None:
        main_el.find(cls='co-hero__faces').append(faces)
    grid = main_el.find(cls='co-team__grid')
    for m in members:
        grid.append(m)
    main_el.append(close)
    main_el.add_class('rd-company', 'co-about')
    return True


# ------------------------------------------------------------------------------------------------ legal

def _words(n):
    return len(_t(n).split())


def legal(main_el, page):
    if main_el.find(cls='lg-doc') is not None:
        return
    art = main_el.find(cls='pg-legal')
    h1 = main_el.find(tag='h1')
    if art is None or h1 is None:
        return False
    p = page.strip('/')
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)
    title = _inner(h1)
    meta = main_el.find(cls='wpp-meta-item')
    updated = _t(meta)

    blocks = [c for c in art.children if not c.is_text]
    for b in blocks:
        b.remove()
    # group the blocks: a preamble, then one section per h2 holding its h3s
    pre, secs = [], []
    for b in blocks:
        if b.tag == 'h2':
            secs.append([b])
        elif secs:
            secs[-1].append(b)
        else:
            pre.append(b)
    total = sum(_words(b) for b in blocks)
    lens = [sum(_words(b) for b in sec) for sec in secs]
    top = max(lens) if lens else 1
    toc = []
    for sec, n in zip(secs, lens):
        h = sec[0]
        toc.append('<li class="lg-toc__item"><a class="lg-toc__link" href="#%s" data-lg-sec="%s"><span class="lg-toc__text">%s</span>'
                   '<span class="lg-toc__len" style="--w:%.3f" aria-hidden="true"><span class="lg-toc__fill"></span></span></a>'
                   % (h.attrs['id'], h.attrs['id'], _inner(h), max(n / top, .06)))
        subs = [b for b in sec if b.tag == 'h3']
        if subs:
            toc.append('<ul class="lg-toc__sub">%s</ul>' % ''.join(
                '<li><a class="lg-toc__link lg-toc__link--sub" href="#%s">%s</a></li>' % (b.attrs['id'], _inner(b)) for b in subs))
        toc.append('</li>')
    # every heading carries a link to itself
    for b in blocks:
        if b.tag in ('h2', 'h3') and b.attrs.get('id'):
            b.add_class('lg-h')
            for n in dom.raw('<a class="lg-anchor" href="#%s" aria-label="Link to %s">%s</a>' % (b.attrs['id'], _a(_t(b)), s('link'))):
                b.append(n)
    minutes = max(1, round(total / 230))
    docs = [('terms-and-conditions', 'Terms and conditions'), ('privacy-policy', 'Privacy policy')]
    switch = ''.join('<a class="lg-docs__link" href="../%s/index.html"%s>%s</a>' % (k, ' aria-current="page"' if k == p else '', v)
                     for k, v in docs)
    other = next((k, v) for k, v in docs if k != p)
    html = (
        '<section class="lg-head" aria-labelledby="lg-title"><div class="lg-wrap">'
        '<nav class="lg-docs" aria-label="Legal documents">%s</nav>'
        '<h1 id="lg-title" class="lg-title">%s</h1>'
        '<ul class="lg-meta"><li class="lg-meta__updated">%s<span>%s</span></li><li>%s<span>%d sections</span></li>'
        '<li>%s<span>About %d minutes to read</span></li>'
        '<li class="lg-meta__print"><button type="button" class="lg-print" data-lg-print hidden>%sPrint or save as PDF</button></li></ul>'
        '</div></section>'
        '<div class="lg-wrap lg-layout">'
        '<nav class="lg-rail" aria-label="Contents" data-lg-rail>'
        '<button type="button" class="lg-rail__toggle" aria-expanded="false" aria-controls="lg-toc" hidden>'
        '<span class="lg-rail__label">Contents</span><span class="lg-rail__now" data-lg-now></span>%s</button>'
        '<span class="lg-rail__progress" aria-hidden="true"><span class="lg-rail__bar" data-lg-all></span></span>'
        '<p class="lg-rail__title">Contents</p>'
        '<ol class="lg-toc" id="lg-toc">%s</ol>'
        '<p class="lg-rail__top"><a class="lg-link" href="#lg-title">Back to the top</a></p></nav>'
        # set the folded rail and the print button before first paint, so the page does not jump when company.js runs
        '<script>(function(r){var t=r.querySelector(".lg-rail__toggle"),p=document.querySelector("[data-lg-print]");'
        'r.classList.add("is-js");if(t)t.hidden=false;if(p&&window.print)p.hidden=false})(document.querySelector("[data-lg-rail]"))</script>'
        '<article class="lg-doc"><div class="lg-pre"></div>%s'
        '<footer class="lg-end"><p>Also read: <a class="lg-link" href="../%s/index.html">%s</a></p></footer></article></div>'
        '<script src="../assets/js/pages/company.js" defer></script>'
        % (switch, title, s('clock'), _e(updated), s('list'), len(secs), s('eye'), minutes, s('file-text'),
           s('chevron-down'), ''.join(toc),
           ''.join('<section class="lg-sec" aria-labelledby="%s" data-lg-id="%s"></section>' % (sec[0].attrs['id'], sec[0].attrs['id'])
                   for sec in secs),
           other[0], other[1]))
    main_el.children = []
    for n in dom.raw(html):
        main_el.append(n)
    prebox = main_el.find(cls='lg-pre')
    if pre:
        for b in pre:
            prebox.append(b)
    else:
        prebox.remove()
    boxes = main_el.find_all(cls='lg-sec')
    for box, sec in zip(boxes, secs):
        for b in sec:
            box.append(b)
    main_el.remove_class('wpp-main')
    main_el.add_class('rd-company', 'lg')
    return True
