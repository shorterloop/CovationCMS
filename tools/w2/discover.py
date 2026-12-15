"""/capabilities/discover, laid out again (2026-12-13).

The page's words are its own (read from the built DOM); the structure is new. The hero is a live claim card that
re-rates once as new research arrives. The persona story becomes a complete-versus-backed chart. "Open the twelve"
is a stepper over a field of twelve dots. The pipeline is a rail of five stations, the four labels a specimen beside
the app's assumption map, and the sources a wall of the real logos beside the Library. Health is the app's attention
list, "Ask it twice" a scorecard you tick, and the February story ends on the three team sizes. Screenshots are the
FlowDesk demo product (assets/images/product/discover-*), light and dark. Tokens and Geist only.
"""
import os
import re
from html import escape

from . import dom
from . import icons as I

PRODUCT = 'assets/images/product/'
LOGOS = 'assets/images/logos/integrations/'


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _shot(rel, name, alt, w, h, cls=''):
    img = '<img class="dc-shot__img %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
    return ('<div class="dc-shot %s">%s%s</div>'
            % (cls, img % ('w2-shot--light', rel, PRODUCT, name, _a(alt), w, h),
               img % ('w2-shot--dark', rel, PRODUCT, name + '-dark', '', w, h)))


def _head(sec):
    return _t(sec.find(tag='h2')), [_t(p) for p in sec.find_all(tag='p') if 'rt-p' in p.attrs.get('class', '')]


def _rich(sec):
    r = sec.find(cls='lb-richtext')
    return [_t(p) for p in r.find_all(tag='p')] if r is not None else []


# the twelve dots: (kind of source, customer it came from); a customer appears in several sources
DOTS = [('note', 0), ('ticket', 0), ('thread', 0), ('ticket', 1), ('note', 1), ('thread', 1),
        ('note', 2), ('ticket', 2), ('ticket', 2), ('thread', 3), ('note', 3), ('ticket', 3)]
DOT_ICON = {'note': 'file-text', 'ticket': 'inbox', 'thread': 'message-square'}
DOT_WORD = {'note': 'Call note', 'ticket': 'Ticket', 'thread': 'Slack thread'}
# step 1: scattered; step 2: four customers; steps 3 and 4: the same four in the mid-market lane
SCATTER = [(8, 22), (31, 12), (55, 26), (79, 14), (20, 48), (44, 56), (68, 44), (90, 52), (12, 80), (36, 86), (60, 76), (84, 84)]
CLUSTER = [(18, 36), (42, 36), (66, 36), (86, 36)]          # customer centres, step 2
LANE = [(12, 72), (30, 72), (48, 72), (66, 72)]             # customer centres, steps 3 and 4
OFFS = [(-4, -6), (4, -6), (0, 6)]                          # three sources around a centre


def _dots(ic):
    seen = {}
    out = []
    for i, (kind, cust) in enumerate(DOTS):
        k = seen.get(cust, 0)
        seen[cust] = k + 1
        ox, oy = OFFS[k]
        c2, c3 = CLUSTER[cust], LANE[cust]
        x1, y1 = SCATTER[i]
        style = ('--x1:%d%%;--y1:%d%%;--x2:%.1f%%;--y2:%d%%;--x3:%.1f%%;--y3:%d%%'
                 % (x1, y1, c2[0] + ox * .9, c2[1] + oy, c3[0] + ox * .9, c3[1] + oy))
        out.append('<span class="dc-dot dc-dot--%s" style="%s" title="%s">%s</span>'
                   % (kind, style, DOT_WORD[kind], I.svg(ic, DOT_ICON[kind])))
    rings = ''.join('<span class="dc-ring" style="--x2:%d%%;--y2:%d%%;--x3:%d%%;--y3:%d%%"></span>'
                    % (CLUSTER[c][0], CLUSTER[c][1] - 2, LANE[c][0], LANE[c][1] - 2) for c in range(4))
    return rings + ''.join(out)


def discover(main_el, page):
    secs = [s for s in main_el.children if not s.is_text and s.tag == 'section']
    shell = main_el.find(cls='cap-hero-shell')
    if shell is None or len(secs) < 12 or main_el.find(cls='dc-hero') is not None:
        return
    rel = '../' * len([p for p in page.strip('/').split('/') if p])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)
    persona, worth, roadmap, pipeline, labels, six, personas, sources, health, ask, feb, close = secs[:11] + [secs[-1]]

    # ---- hero ----
    hero = shell.find(tag='section')
    crumb = hero.find(cls='pg-crumb')
    h1 = _t(hero.find(tag='h1'))
    lede = [_t(p) for p in hero.find(cls='page-hero__lead').find_all(tag='p')]
    ctas = hero.find(cls='page-hero__ctas')

    # the February story feeds the hero's card and closes the page
    feb_h2, feb_lede = _head(feb)
    feb_rich = _rich(feb)
    feb_rows = [(_t(a.find(cls='lb-evidence-row__label')), _t(a.find(tag='h3')), _t(a.find(cls='lb-inline-richtext')),
                 _t(a.find(cls='lb-evidence-chip'))) for a in feb.find_all(tag='article')]
    claim, arrive, changed, flagged = feb_rows[:4]

    H = []
    H.append(
        '<section class="dc-hero" aria-labelledby="dc-title"><div class="dc-wrap dc-hero__grid">'
        '<div class="dc-hero__text">%s<h1 id="dc-title" class="dc-hero__title">%s</h1>'
        '<p class="dc-hero__lede">%s</p><p class="dc-hero__kicker">%s</p>'
        '<div class="dc-actions">%s</div></div>'
        '<div class="dc-hero__stage">'
        '<article class="dc-claim" aria-label="A claim re-rated by new research">'
        '<header class="dc-claim__head"><span class="dc-claim__kind">%sClaim</span>'
        '<span class="dc-state">'
        '<span class="dc-pill dc-pill--success dc-state__was" aria-hidden="true">%s</span>'
        '<span class="dc-pill dc-pill--warning dc-state__now">%s</span></span></header>'
        '<h2 class="dc-claim__title">%s</h2>'
        '<ol class="dc-claim__log">'
        '<li class="dc-log"><span class="dc-log__mark dc-log__mark--success" aria-hidden="true"></span>'
        '<span class="dc-log__when">%s</span><span class="dc-log__what">%s</span></li>'
        '<li class="dc-log dc-claim__later dc-claim__later--1"><span class="dc-log__mark dc-log__mark--info" aria-hidden="true">%s</span>'
        '<span class="dc-log__when">%s</span><span class="dc-log__what"><strong>%s</strong> %s</span></li>'
        '<li class="dc-log dc-claim__later dc-claim__later--2"><span class="dc-log__mark dc-log__mark--warning" aria-hidden="true"></span>'
        '<span class="dc-log__when">%s</span><span class="dc-log__what">%s</span>'
        '<span class="dc-cut" aria-hidden="true"><span class="dc-cut__part dc-cut__part--yes">Under 50 agents</span>'
        '<span class="dc-cut__part dc-cut__part--no">Above 200 agents</span></span></li></ol>'
        '<footer class="dc-claim__foot dc-claim__later dc-claim__later--3">%s<span>%s</span>'
        '<span class="dc-pill dc-pill--warning">%s</span></footer></article>'
        '<p class="dc-hero__replay"><button type="button" class="dc-replay" data-w2-replay="dc-claim">%sPlay it again</button>'
        '<a class="dc-link" href="#dc-feb">How the team answered</a></p>'
        '</div></div></section>'
        % (crumb.html() if crumb is not None else '', _e(h1), _e(lede[0]), _e(lede[1] if len(lede) > 1 else ''),
           ctas.inner_html() if ctas is not None else '',
           s('sparkles'), _e(claim[3]), _e(changed[3]), _e(claim[1]),
           _e(claim[0]), _e(claim[2]),
           s('inbox'), _e(arrive[0]), _e(arrive[1]), _e(arrive[2]),
           _e(changed[0]), _e(changed[1]),
           s('git-branch'), _e(flagged[1]), _e(flagged[3]),
           s('rotate-ccw')))

    # ---- the most complete persona: complete vs backed ----
    p_h2, p_lede = _head(persona)
    p_rich = _rich(persona)
    people = [('Head of Support', 95, 0, 9), ('Support Team Lead', 80, 7, 9), ('IT Administrator', 60, 1, 4)]
    rows = ''.join(
        '<li class="dc-pchart__row%s"><p class="dc-pchart__name">%s</p>'
        '<div class="dc-pchart__bars">'
        '<div class="dc-bar dc-bar--complete"><span class="dc-bar__track"><span class="dc-bar__fill" style="--v:%d%%"></span></span>'
        '<span class="dc-bar__val">%d%% complete</span></div>'
        '<div class="dc-bar dc-bar--backed"><span class="dc-bar__track"><span class="dc-bar__fill" style="--v:%d%%"></span></span>'
        '<span class="dc-bar__val">%d of %d claims backed</span></div></div></li>'
        % (' dc-pchart__row--lead' if i == 0 else '', _e(n), c, c, round(100 * b / t), b, t)
        for i, (n, c, b, t) in enumerate(people))
    H.append(
        '<section class="dc-band dc-band--alt" aria-labelledby="dc-persona"><div class="dc-wrap dc-split">'
        '<div><h2 id="dc-persona" class="dc-h2">%s</h2><p class="dc-lede">%s</p><p class="dc-body">%s</p></div>'
        '<figure class="dc-pchart" aria-labelledby="dc-pchart-cap">'
        '<figcaption id="dc-pchart-cap" class="dc-pchart__legend">'
        '<span class="dc-key dc-key--complete">Complete: how much was written</span>'
        '<span class="dc-key dc-key--backed">Backed: how much the research supports</span></figcaption>'
        '<ul class="dc-pchart__rows">%s</ul></figure></div></section>'
        % (_e(p_h2), _e(p_lede[0] if p_lede else ''), _e(' '.join(p_rich)), rows))

    # ---- research is worth what it changes: a translation ----
    w_h2, w_lede = _head(worth)
    pairs = [(_t(r.find(cls='cmp-cell--before')), _t(r.find(cls='cmp-cell--after'))) for r in worth.find_all(cls='cmp-group')]
    heads = [_t(c) for c in worth.find(cls='cmp-row--head').find_all(cls='cmp-cell')]
    trs = ''.join('<tr><td data-label="%s">%s</td><td class="dc-xl__arrow" aria-hidden="true">%s</td><th scope="row" data-label="%s">%s</th></tr>'
                  % (_a(heads[0]), _e(a), s('arrow-right'), _a(heads[1]), _e(b)) for a, b in pairs)
    H.append(
        '<section class="dc-band" aria-labelledby="dc-worth"><div class="dc-wrap">'
        '<div class="dc-head"><h2 id="dc-worth" class="dc-h2">%s</h2><p class="dc-lede">%s</p></div>'
        '<table class="dc-xl"><thead><tr><th scope="col">%s</th><td aria-hidden="true"></td><th scope="col">%s</th></tr></thead>'
        '<tbody>%s</tbody></table></div></section>'
        % (_e(w_h2), _e(w_lede[0] if w_lede else ''), _e(heads[0]), _e(heads[1]), trs))

    # ---- open the twelve: the page's one interactive moment ----
    r_h2, r_lede = _head(roadmap)
    r_rich = _rich(roadmap)
    steps = [(_t(a.find(cls='lb-evidence-row__label')), _t(a.find(tag='h3')), _t(a.find(cls='lb-inline-richtext')),
              _t(a.find(cls='lb-evidence-chip'))) for a in roadmap.find_all(tag='article')]
    tones = ['neutral', 'info', 'warning', 'danger']
    tabs = ''.join(
        '<button type="button" role="tab" id="dc-step-%d" aria-controls="dc-stepp-%d" aria-selected="%s" tabindex="%d" class="dc-steps__tab">'
        '<span class="dc-steps__n" aria-hidden="true">%d</span><span>%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(st[3]))
        for i, st in enumerate(steps, 1))
    panels = ''.join(
        '<div role="tabpanel" id="dc-stepp-%d" aria-labelledby="dc-step-%d" class="dc-steps__panel"%s>'
        '<p class="dc-steps__kicker">%s</p><h3 class="dc-h3">%s</h3><p>%s</p></div>'
        % (i, i, '' if i == 1 else ' hidden', _e(st[0]), _e(st[1]), _e(st[2]))
        for i, st in enumerate(steps, 1))
    chips = ''.join('<span class="dc-pill dc-pill--%s dc-field__chip dc-field__chip--%d">%s</span>' % (tones[i], i + 1, _e(st[3]))
                    for i, st in enumerate(steps))
    H.append(
        '<section class="dc-band dc-band--alt" aria-labelledby="dc-twelve"><div class="dc-wrap">'
        '<div class="dc-split dc-split--twelve"><div class="dc-head"><h2 id="dc-twelve" class="dc-h2">%s</h2><p class="dc-lede">%s</p></div>%s</div>'
        '<div class="dc-twelve" data-w2-tabs data-tab="1">'
        '<div class="dc-twelve__side"><div class="dc-steps" role="tablist" aria-label="Open the twelve requests">%s</div>%s</div>'
        '<div class="dc-field" aria-hidden="true">'
        '<div class="dc-field__bar"><span class="dc-field__item">%sOn the roadmap: the feature twelve customers asked for</span>'
        '<span class="dc-field__chips">%s</span></div>'
        '<div class="dc-field__plot">'
        '<span class="dc-lane dc-lane--ent"><span class="dc-lane__name">Enterprise</span><span class="dc-lane__note">The claim was written for this segment</span></span>'
        '<span class="dc-lane dc-lane--mid"><span class="dc-lane__name">Mid-market</span></span>'
        '<span class="dc-late"><span class="dc-late__name">%sNew interviews, after the roadmap was set</span></span>'
        '%s</div>'
        '<div class="dc-field__legend"><span>%sCall note</span><span>%sTicket</span><span>%sSlack thread</span></div>'
        '</div></div></div></section>'
        % (_e(r_h2), _e(r_lede[0] if r_lede else ''), _room(' '.join(r_rich), s), tabs, panels,
           s('target'), chips, s('alert-triangle'), _dots(ic),
           s(DOT_ICON['note']), s(DOT_ICON['ticket']), s(DOT_ICON['thread'])))

    # ---- the pipeline: five stations, the last loops back ----
    pl_h2, pl_lede = _head(pipeline)
    st_icons = ['upload', 'clock', 'file-text', 'link', 'refresh-cw']
    stations = ''.join(
        '<li class="dc-rail__stop%s"><span class="dc-rail__node" aria-hidden="true">%s</span>'
        '<span class="dc-rail__n">Step %d</span><h3 class="dc-h3">%s</h3><p>%s</p></li>'
        % (' dc-rail__stop--loop' if i == 4 else '', s(st_icons[i]), i + 1, _e(_t(a.find(tag='h3'))),
           _e(_t(a.find_all(tag='p')[-1])))
        for i, a in enumerate(pipeline.find_all(tag='article')))
    H.append(
        '<section class="dc-band" aria-labelledby="dc-pipe"><div class="dc-wrap">'
        '<div class="dc-head"><h2 id="dc-pipe" class="dc-h2">%s</h2><p class="dc-lede">%s</p></div>'
        '<ol class="dc-rail">%s</ol>'
        '<p class="dc-rail__loop" aria-hidden="true">%sEvery new source runs the line again</p></div></section>'
        % (_e(pl_h2), _e(pl_lede[0] if pl_lede else ''), stations, s('rotate-ccw')))

    # ---- four labels beside the app's map, then the rulebook ----
    l_h2, l_lede = _head(labels)
    defs = [(_t(a.find(cls='lb-evidence-chip')), _t(a.find(tag='h3'))) for a in labels.find_all(tag='article') if a.find(cls='lb-evidence-chip') is not None]
    lt = {'Backed by evidence': 'success', 'Evidence disagrees': 'danger', 'Evidence inconclusive': 'warning', 'No evidence found': 'neutral'}
    spec = ''.join('<li class="dc-spec__row"><span class="dc-pill dc-pill--lg dc-pill--%s">%s</span><p>%s</p></li>'
                   % (lt.get(n, 'neutral'), _e(n), _e(d)) for n, d in defs)
    rules = ''.join('<li class="dc-rule"><h3 class="dc-h3">%s</h3><p>%s</p></li>'
                    % (_e(_t(it.find(tag='h3'))), _e(_t(it.find(tag='p')))) for it in labels.find_all(cls='lb-feature-list__item'))
    H.append(
        '<section class="dc-band dc-band--alt" aria-labelledby="dc-labels"><div class="dc-wrap">'
        '<div class="dc-split dc-split--labels"><div><h2 id="dc-labels" class="dc-h2">%s</h2><p class="dc-lede">%s</p>'
        '<ul class="dc-spec">%s</ul></div>%s</div>'
        '<h3 class="dc-rules__title">How a claim earns its label</h3><ul class="dc-rules">%s</ul></div></section>'
        % (_e(l_h2), _e(l_lede[0] if l_lede else ''), spec,
           _shot(rel, 'discover-assumption-map',
                 'The Assumptions page in the FlowDesk demo product: counts of what to test first, then the assumption map, '
                 'with each assumption placed by importance and strength of evidence and coloured by the same labels.', 1600, 1172),
           rules))

    # ---- six things: a hairline index ----
    six_h2 = _t(six.find(tag='h2'))
    six_icons = ['link', 'user', 'scale', 'list', 'search', 'git-branch']
    items = ''.join('<li class="dc-six__item"><span class="dc-six__icon" aria-hidden="true">%s</span><h3 class="dc-h3">%s</h3><p>%s</p></li>'
                    % (s(six_icons[i % 6]), _e(_t(c.find(tag='h3'))), _e(_t(c.find(tag='p'))))
                    for i, c in enumerate(six.find_all(cls='lb-card')))
    H.append(
        '<section class="dc-band" aria-labelledby="dc-six"><div class="dc-wrap">'
        '<h2 id="dc-six" class="dc-h2">%s</h2><ul class="dc-six">%s</ul></div></section>' % (_e(six_h2), items))

    # ---- personas built from the research ----
    pe_h2, pe_lede = _head(personas)
    pe_rich = _rich(personas)
    H.append(
        '<section class="dc-band dc-band--alt" aria-labelledby="dc-personas"><div class="dc-wrap">'
        '<div class="dc-split dc-split--persona"><div><h2 id="dc-personas" class="dc-h2">%s</h2><p class="dc-lede">%s</p></div>'
        '<div><dl class="dc-figs"><div><dt>Feedback items</dt><dd>207</dd></div><div><dt>Exit interviews</dt><dd>21</dd></div>'
        '<div><dt>Exit interviews she came up in</dt><dd>14</dd></div></dl><p class="dc-body">%s</p></div></div>'
        '%s</div></section>'
        % (_e(pe_h2), _e(pe_lede[0] if pe_lede else ''), _e(' '.join(pe_rich)),
           _shot(rel, 'discover-persona-canvas',
                 'A persona canvas in the FlowDesk demo product: The Frontline Agent, with a quote, two jobs to be done, '
                 'and the needs, pains, gains and potential opportunities that follow from them.', 1600, 800, 'dc-shot--wide')))

    # ---- sources: the real logos, then the Library ----
    so_h2, so_lede = _head(sources)
    so_rows = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in sources.find_all(cls='lb-list__item')]
    soon = _rich(sources)
    logo_for = {'Google Drive': 'google_drive.svg', 'Dropbox': 'dropbox.svg', 'Box': 'box.svg', 'Zoom': 'zoom.svg',
                'Slack': 'slack.svg', 'Teams': 'microsoft_teams.svg', 'HubSpot': 'hubspot.webp', 'Salesforce': 'salesforce.webp',
                'Fireflies.ai': 'fireflies.webp', 'Dovetail': 'dovetail.svg', 'Gong': 'gong.webp', 'Fathom': 'fathom.svg',
                'Grain': 'grain.webp', 'Zoom calls': 'zoom.svg', 'Delighted': 'delighted.svg', 'Maze': 'maze.svg',
                'SurveyMonkey': 'surveymonkey.svg', 'Typeform': 'typeform.svg', 'UserTesting': 'usertesting.svg'}
    kind_icon = {'Documents': 'file-text', 'Recordings': 'activity'}

    def chip(name):
        f = logo_for.get(name)
        img = ('<img src="%s%s%s" alt="" width="20" height="20" loading="lazy" decoding="async">' % (rel, LOGOS, f)) if f else ''
        return '<li class="dc-logo">%s<span>%s</span></li>' % (img, _e(name))

    def names(desc):
        found = [n for n in logo_for if re.search(r'\b%s\b' % re.escape(n), desc) and n != 'Zoom calls']
        if 'OneDrive' in desc:
            found.insert(1, 'OneDrive')
        return found

    src_rows = []
    for kind, desc in so_rows:
        tools = names(desc)
        if kind in kind_icon or not tools:
            body = '<p class="dc-src__desc">%s</p>' % _e(desc)
        else:
            m = re.search(r'(Channels .*|notes and call logs.*)', desc)
            note = (m.group(1)[0].upper() + m.group(1)[1:]) if m else ''
            if kind == 'Research tools':
                note = 'Transcripts from Fireflies.ai, research docs from Dovetail'
            body = '<ul class="dc-logos">%s</ul>%s' % (''.join(chip(n) for n in tools),
                                                         ('<p class="dc-src__desc">%s</p>' % _e(note)) if note else '')
        src_rows.append('<li class="dc-src"><p class="dc-src__kind">%s%s</p>%s</li>'
                        % (s(kind_icon[kind]) if kind in kind_icon else '', _e(kind), body))
    soon_names = []
    if soon:
        m = re.search(r':\s*(.*?)\.?$', soon[0])
        soon_names = [x.strip() for x in (m.group(1) if m else '').split(',') if x.strip()]
    H.append(
        '<section class="dc-band" aria-labelledby="dc-sources"><div class="dc-wrap">'
        '<div class="dc-head dc-head--wide"><h2 id="dc-sources" class="dc-h2">%s</h2><p class="dc-lede">%s</p></div>'
        '<div class="dc-split dc-split--sources"><ul class="dc-srcs">%s</ul><div class="dc-srcside">%s%s</div></div>'
        '<div class="dc-soon"><p class="dc-soon__title">Coming soon</p><ul class="dc-logos dc-logos--soon">%s</ul></div>'
        '</div></section>'
        % (_e(so_h2), _e(so_lede[0] if so_lede else ''), ''.join(src_rows),
           _shot(rel, 'discover-library',
                 'The Library in the FlowDesk demo product: 24 items such as support digests, a Slack thread, PRDs, churn interviews '
                 'and board decks, each with its type, where it came from, its two reading steps and its date.', 1600, 1000),
           _imports(s), ''.join(chip(n) for n in soon_names)))

    # ---- Health: the attention list ----
    he_h2, he_lede = _head(health)
    watch = [_t(li) for li in health.find_all(cls='lb-list__item')]
    # Solveo's Health page as the page described it before: what needed a person that week
    live = [('Important decisions with weak evidence', '3 roadmap items', 'alert-triangle', 'warning'),
            ('Claims where the evidence conflicts', '1 claim', 'alert-circle', 'danger'),
            ('Findings that differ between customer groups', '1 finding', 'git-branch', 'warning'),
            ('Customer groups you know too little about', '2 groups', 'users', 'info'),
            ('Research questions still unanswered', '2 questions', 'help-circle' if 'help-circle' in ic else 'search', 'info')]
    att = ''.join('<li class="dc-att__row"><span class="dc-att__icon dc-att__icon--%s">%s</span><span class="dc-att__words">%s</span>'
                  '<span class="dc-att__count">%s</span><span class="dc-att__act">Review</span></li>'
                  % (tone, s(icn), _e(w), _e(c)) for w, c, icn, tone in live)
    watched = ''.join('<li class="%s">%s%s</li>' % ('is-on' if w in [x[0] for x in live] else '', s('check'), _e(w)) for w in watch)
    H.append(
        '<section class="dc-band dc-band--alt" aria-labelledby="dc-health"><div class="dc-wrap">'
        '<div class="dc-split dc-split--health"><div><h2 id="dc-health" class="dc-h2">%s</h2><p class="dc-lede">%s</p>'
        '<h3 class="dc-rules__title">What Health watches for</h3><ul class="dc-watch">%s</ul></div>'
        '<figure class="dc-att" aria-label="Health for Solveo, a B2B customer-support platform: five things that need a person this week">'
        '<div class="dc-att__head"><p class="dc-att__title">Needs you this week</p><p class="dc-att__sub">Solveo</p></div>'
        '<ul class="dc-att__rows">%s</ul></figure></div></div></section>'
        % (_e(he_h2), _e(he_lede[0] if he_lede else ''), watched, att))

    # ---- ask it twice: a scorecard you tick ----
    a_h2, a_lede = _head(ask)
    a_rich = _rich(ask)
    qs = [(_t(li.find(tag='strong')), _t(li.find(cls='lb-list__desc'))) for li in ask.find_all(cls='lb-list__item')]
    btns = ask.find(cls='lb-buttons')
    qrows = ''.join(
        '<tr><th scope="row"><span class="dc-q__n" aria-hidden="true">%d</span><span class="dc-q__t">%s</span><span class="dc-q__d">%s</span></th>'
        '<td><input type="checkbox" id="dc-q%d-a" aria-label="%s: Shorter Loop"></td>'
        '<td><input type="checkbox" id="dc-q%d-b" aria-label="%s: the tool you use today"></td></tr>'
        % (i, _e(q), _e(d), i, _a(q), i, _a(q)) for i, (q, d) in enumerate(qs, 1))
    H.append(
        '<section class="dc-band" aria-labelledby="dc-ask"><div class="dc-wrap dc-split dc-split--ask">'
        '<div><h2 id="dc-ask" class="dc-h2">%s</h2><p class="dc-lede">%s</p><p class="dc-body">%s</p>'
        '<div class="dc-actions">%s</div></div>'
        '<div class="dc-score" data-w2-tally><table class="dc-q"><thead><tr><th scope="col">Read both answers. Tick each one that did it.</th>'
        '<th scope="col">Shorter Loop</th><th scope="col">Today’s tool</th></tr></thead><tbody>%s</tbody>'
        '<tfoot><tr><th scope="row">Questions answered</th><td><output data-w2-tally-col="1">0 of %d</output></td>'
        '<td><output data-w2-tally-col="2">0 of %d</output></td></tr></tfoot></table></div></div></section>'
        % (_e(a_h2), _e(a_lede[0] if a_lede else ''), _e(' '.join(a_rich)), btns.inner_html() if btns is not None else '',
           qrows, len(qs), len(qs)))

    # ---- February: the outcome by team size ----
    lanes = [('Under 50 agents', 'Auto-send on by default', 'success'),
             ('50 to 200 agents', 'A research question went out', 'info'),
             ('Above 200 agents', 'Auto-send became opt-in', 'warning')]
    feb_all = ' '.join(feb_rich)
    k = feb_all.find('Nobody had to remember')
    feb_main, feb_note = (feb_all[:k].strip(), feb_all[k:].strip()) if k > 0 else (feb_all, '')
    lane_html = ''.join('<li class="dc-out__lane dc-out__lane--%s"><span class="dc-out__size">%s</span><span class="dc-out__what">%s</span></li>'
                        % (t, _e(a), _e(b)) for a, b, t in lanes)
    tl = ''.join('<li class="dc-tl__row"><span class="dc-tl__when">%s</span><div><h3 class="dc-h3">%s</h3><p>%s</p></div></li>'
                 % (_e(w), _e(h), _e(p)) for w, h, p, _c in feb_rows[:4])
    H.append(
        '<section class="dc-band dc-band--alt" id="dc-feb" aria-labelledby="dc-feb-h"><div class="dc-wrap">'
        '<div class="dc-split dc-split--feb"><div><h2 id="dc-feb-h" class="dc-h2">%s</h2><p class="dc-lede">%s</p>'
        '<ol class="dc-tl">%s</ol></div>'
        '<div class="dc-out"><p class="dc-body dc-out__lede">%s</p><ol class="dc-out__lanes">%s</ol>%s</div></div></div></section>'
        % (_e(feb_h2), _e(feb_lede[0] if feb_lede else ''), tl, _e(feb_main), lane_html,
           ('<p class="dc-out__note">%s<span>%s</span></p>' % (s('history'), _e(feb_note))) if feb_note else ''))

    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    main_el.append(close)
    main_el.add_class('dc')



def _room(text, s):
    """The question in the planning meeting, and the two ways the room goes (the band's own closing sentences)."""
    parts = [x.strip() for x in re.split(r'(?<=\.)\s+(?=The team that)', text) if x.strip()]
    rows = ''.join('<li class="dc-room__row dc-room__row--%s"><span class="dc-room__mark" aria-hidden="true">%s</span><span>%s</span></li>'
                   % ('keep' if i == 0 else 'lose', s('check') if i == 0 else s('clock'), _e(p)) for i, p in enumerate(parts))
    return ('<figure class="dc-room"><blockquote class="dc-room__q"><p>“How do you know?”</p></blockquote>'
            '<figcaption class="dc-room__who">Asked in the planning meeting</figcaption><ul class="dc-room__rows">%s</ul></figure>' % rows)


def _imports(s):
    """How every import is read, from the band's lede: dated to the conversation, classed three ways, one click to change."""
    kinds = ('Customer evidence', 'Secondary research', 'The team’s own')
    return ('<div class="dc-imports" aria-label="How each import is read">'
            '<div class="dc-imports__row">%s<p><strong>Dated to the conversation</strong><span>When it happened, not when it synced</span></p></div>'
            '<div class="dc-imports__row">%s<p><strong>Classed as one of three</strong><span class="dc-imports__kinds">%s</span>'
            '<span>Change the class with one click</span></p></div></div>'
            % (s('calendar'), s('tag'), ''.join('<span class="dc-pill dc-pill--neutral">%s</span>' % _e(k) for k in kinds)))

def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(here))), 'frontend')
