"""/capabilities/strategize, /roadmap and /deliver, laid out again (2026-12-13).

Three siblings on one quiet system (bands, heads, shot frames, crops with "see the whole screen"), each with its
own hero and centerpiece, built from the page's own words and numbers (read from the built DOM):

- Strategize: the hero is the top opportunity's five solutions; two experiments read out against their bars and one
  solution is left worth building. The centerpiece is the seven-step walk, each step on a crop of the FlowDesk screen
  it happened on, the experiments as a readout table. The vision, business model and value proposition canvases are
  a stack of windows the reader brings forward.
- Roadmap: the hero is Solveo's Q1 2026 roadmap, two teams' cards whose reasons meet in one unverified claim, which
  February's evidence knocks over. The centerpiece is a FlowDesk roadmap card opened to its chain of reasons, then the
  year as a month rail. The spreadsheet comparison is drawn as the spreadsheet.
- Deliver: the hero races one large batch against the same work in versions, feedback arriving after each version.
  The centerpiece is the solution-by-version matrix the reader flips between scope (versions) and timing (release 1).
  The five-step loop is a ring; the walk runs on the FlowDesk version, release and assessment screens.

Screenshots are the FlowDesk demo product (assets/images/app/, light and dark). Tokens and Geist only. FAQ sections,
the closing CTA, the video and the lifecycle links are moved as they are.
"""
import os
import re
from html import escape

from .. import dom
from .. import icons as I

APP = 'assets/images/app/'
HOME = 'assets/images/home/'
LOGOS = 'assets/images/logos/integrations/'
_IC = {}


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _ih(n):
    return n.inner_html().strip() if n is not None else ''


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def _s(name):
    if 'ic' not in _IC:
        _IC['ic'] = I.load(_frontend())
    return I.svg(_IC['ic'], name)


def _secs(main_el):
    return [c for c in main_el.children if not c.is_text and c.tag in ('section', 'div')]


def _by_h2(secs, start):
    for s in secs:
        h = s.find(tag='h2')
        if h is not None and _t(h).startswith(start):
            return s
    return None


def _lead(sec):
    return [p for p in sec.find_all(tag='p') if 'rt-p' in p.attrs.get('class', '')]


def _rich(sec):
    r = sec.find(cls='lb-richtext')
    return [p for p in r.find_all(tag='p')] if r is not None else []


def _imgs(rel, name, alt, w=1600, h=1000, cls='cp-shot__img', eager=False, dark=True, base=APP):
    load = 'eager' if eager else 'lazy'
    img = '<img class="%s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="%s" decoding="async">'
    if not dark:
        return img % (cls, '', rel, base, name, _a(alt), w, h, load)
    return (img % (cls, 'w2-shot--light', rel, base, name, _a(alt), w, h, load)
            + img % (cls, 'w2-shot--dark', rel, base, name + '-dark', '', w, h, load))


def _shot(rel, name, alt, cap='', cls=''):
    """The whole screen, framed."""
    return ('<figure class="cp-shot %s"><div class="cp-shot__frame">%s</div>%s</figure>'
            % (cls, _imgs(rel, name, alt), ('<figcaption class="cp-cap">%s</figcaption>' % cap) if cap else ''))


def _crop(rel, name, alt, region, cap, uid, full_alt, cls='', dark=True, size=(1600, 1000), base=APP):
    """The region of the screen that proves the sentence, with the whole screen one click away."""
    x, y, w, h = region
    ar = (w * size[0]) / (h * size[1])
    style = '--x:%.4f;--y:%.4f;--w:%.4f;--h:%.4f;--ar:%.3f' % (x, y, w, h, ar)
    return ('<figure class="cp-shot cp-shot--crop %s">'
            '<div class="cp-shot__frame cp-crop" style="%s">%s</div>'
            '<figcaption class="cp-cap"><span>%s</span>'
            '<button type="button" class="cp-more" data-w2-disclosure aria-expanded="false" aria-controls="%s">'
            '%s<span>See the whole screen</span></button></figcaption>'
            '<div class="cp-shot__full" id="%s" hidden><div class="cp-shot__frame">%s</div></div></figure>'
            % (cls, style, _imgs(rel, name, alt, size[0], size[1], 'cp-crop__img', dark=dark, base=base), cap, uid,
               _s('eye'), uid, _imgs(rel, name, full_alt, size[0], size[1], dark=dark, base=base)))


def _pill(tone, text, cls=''):
    return '<span class="cp-pill cp-pill--%s %s">%s</span>' % (tone, cls, _e(text))


STATE_TONE = {'Backed by evidence': 'success', 'Evidence disagrees': 'danger', 'Evidence inconclusive': 'warning',
              'No evidence found': 'neutral', 'Not checked yet': 'neutral'}


def _hero_text(shell):
    hero = shell.find(tag='section')
    crumb = hero.find(cls='pg-crumb')
    lead = hero.find(cls='page-hero__lead')
    ps = lead.find_all(tag='p') if lead is not None else []
    ctas = hero.find(cls='page-hero__ctas')
    return (crumb.html() if crumb is not None else '', _t(hero.find(tag='h1')),
            [_t(p) for p in ps if 'page-hero__note' not in p.attrs.get('class', '')],
            [_t(p) for p in ps if 'page-hero__note' in p.attrs.get('class', '')],
            ctas.inner_html() if ctas is not None else '')


def _hero(mod, crumb, h1, lede, note, ctas, stage):
    return ('<section class="cp-hero cp-hero--%s" aria-labelledby="cp-title"><div class="cp-wrap cp-hero__grid">'
            '<div class="cp-hero__text">%s<h1 id="cp-title" class="cp-hero__title">%s</h1>'
            '<p class="cp-hero__lede">%s</p><div class="cp-actions">%s</div>%s</div>'
            '<div class="cp-hero__stage">%s</div></div></section>'
            % (mod, crumb, _e(h1), _e(lede), ctas, ('<p class="cp-hero__note">%s</p>' % _e(note)) if note else '', stage))


def _replay(cls, link_href, link_text):
    return ('<p class="cp-hero__replay"><button type="button" class="cp-replay" data-w2-replay="%s">%sPlay it again</button>'
            '<a class="cp-link" href="%s">%s</a></p>' % (cls, _s('rotate-ccw'), link_href, _e(link_text)))


def _index(items, icons=None, cls=''):
    """A hairline index: title and line, no cards."""
    out = []
    for i, (h, p) in enumerate(items):
        ic = ('<span class="cp-index__icon" aria-hidden="true">%s</span>' % _s(icons[i % len(icons)])) if icons else ''
        out.append('<li class="cp-index__item">%s<h3 class="cp-h3">%s</h3><p>%s</p></li>' % (ic, _e(h), _e(p)))
    return '<ul class="cp-index %s%s">%s</ul>' % (cls, ' cp-index--icons' if icons else '', ''.join(out))


def _cmp(sec):
    heads = [_t(c) for c in sec.find(cls='cmp-row--head').find_all(cls='cmp-cell')]
    pairs = [(_t(g.find(cls='cmp-cell--before')), _t(g.find(cls='cmp-cell--after'))) for g in sec.find_all(cls='cmp-group')]
    return heads, pairs


def _xl(heads, pairs):
    """Before and after, read across."""
    trs = ''.join('<tr><td data-label="%s">%s</td><td class="cp-xl__arrow" aria-hidden="true">%s</td>'
                  '<th scope="row" data-label="%s">%s</th></tr>'
                  % (_a(heads[0]), _e(a), _s('arrow-right'), _a(heads[1]), _e(b)) for a, b in pairs)
    return ('<table class="cp-xl"><thead><tr><th scope="col">%s</th><td aria-hidden="true"></td><th scope="col">%s</th></tr></thead>'
            '<tbody>%s</tbody></table>' % (_e(heads[0]), _e(heads[1]), trs))


def _band(alt, sid, inner, cls=''):
    return ('<section class="cp-band%s %s" aria-labelledby="%s"><div class="cp-wrap">%s</div></section>'
            % (' cp-band--alt' if alt else '', cls, sid, inner))


def _head(sid, h2, ledes, cls=''):
    return ('<div class="cp-head %s"><h2 id="%s" class="cp-h2">%s</h2>%s</div>'
            % (cls, sid, _e(h2), ''.join('<p class="cp-lede">%s</p>' % l for l in ledes)))


def _faq(main_el):
    for c in ('pg-faqx', 'cap-faq', 'faq-section', 'pg-faq'):
        n = main_el.find(pred=lambda x, c=c: x.tag == 'section' and x.has_class(c))
        if n is not None:
            return n
    return None


def _finish(main_el, html, keep_after, mod):
    main_el.children = []
    for n in dom.raw(html):
        main_el.append(n)
    for n in keep_after:
        if n is not None:
            main_el.append(n)
    main_el.add_class('cp', 'cp--' + mod)


# ======================================================================================================
# Strategize
# ======================================================================================================

def strategize(main_el, page, rel):
    secs = _secs(main_el)
    shell = main_el.find(cls='cap-hero-shell')
    ship = _by_h2(secs, 'You ship')
    ost = _by_h2(secs, 'Start with the outcome')
    changes = _by_h2(secs, 'What changes when')
    practice = _by_h2(secs, 'Turn this way')
    played = _by_h2(secs, 'Here’s how this played')
    board = _by_h2(secs, 'From three board objectives')
    walk = main_el.find(cls='pg-walk-section')
    story = main_el.find(cls='capability-story')
    close = main_el.find(cls='pg-close')
    if None in (shell, ship, ost, changes, practice, board, walk, close):
        return False

    crumb, h1, lede, notes, ctas = _hero_text(shell)

    # ---- the walk's words ----
    panels = walk.find_all(cls='pg-walk__panel')
    steps = []
    for p in panels:
        title = _t(p.find(cls='pg-walk__title'))
        paras = [_t(x) for x in p.find_all(tag='p') if 'rt-p' in x.attrs.get('class', '')]
        cap = _t(p.find(tag='figcaption'))
        steps.append((title, paras, cap, p))
    sols = [(_t(a.find(tag='h3')), _t(a.find(cls='lb-evidence-chip'))) for a in panels[4].find_all(cls='lb-evidence-row')]
    xps = []
    for art in panels[5].find_all(tag='article'):
        name = _t(art.find(tag='h2'))
        rows = [(_t(r.find(cls='lb-metric-delta__label')), _t(r.find(cls='lb-metric-delta__value')))
                for r in art.find_all(cls='lb-metric-delta__row')]
        xps.append((name, rows))
    xp = dict(xps)

    # ---- hero: five solutions, two experiments, one worth building ----
    def reopen(rows):
        for lab, val in rows:
            if lab.startswith('Reopens'):
                return lab, val
        return None, None

    def bar_row(lab, val, bar_max=25.0):
        m = re.search(r'([\d.]+)%', val)
        t = re.search(r'≤\s*([\d.]+)', lab)
        v = float(m.group(1)) if m else 0
        lim = float(t.group(1)) if t else 0
        ok = v <= lim
        name = lab.split('(')[0].strip()
        return ('<div class="cp-xp__m cp-xp__m--%s"><span class="cp-xp__lab">%s</span>'
                '<span class="cp-xp__bar" style="--v:%.0f%%;--t:%.0f%%" aria-hidden="true"><span class="cp-xp__fill"></span>'
                '<span class="cp-xp__lim"></span></span><span class="cp-xp__val">%s%s <span class="cp-xp__bar-note">bar ≤ %s%%</span></span></div>'
                % ('pass' if ok else 'fail', _e(name), 100 * v / bar_max, 100 * lim / bar_max,
                   _s('check' if ok else 'x'), _e(val), ('%g' % lim)))

    def other_row(lab, val):
        name = lab.split('(')[0].strip().rstrip(',')
        bar = re.search(r'\(bar ([^)]*)\)', lab)
        fail = 'CSAT' in lab
        return ('<div class="cp-xp__m cp-xp__m--%s cp-xp__m--plain"><span class="cp-xp__lab">%s</span>'
                '<span class="cp-xp__val">%s%s%s</span></div>'
                % ('fail' if fail else 'pass', _e(name), _s('x' if fail else 'check'), _e(val),
                   (' <span class="cp-xp__bar-note">bar %s</span>' % _e(bar.group(1))) if (bar and fail) else ''))

    order = {'Lower the threshold': 1, 'Auto-send by complexity': 2}
    rows = []
    others = 0
    for name, state in sols:
        key = next((k for k in xp if name.startswith(k)), None)
        tone = STATE_TONE.get(state, 'neutral')
        if key:
            n = order.get(key, 1)
            r_lab, r_val = reopen(xp[key])
            extra = ''.join(other_row(l, v) for l, v in xp[key] if not l.startswith('Reopens') and not l.startswith('Deflection'))
            block = ('<div class="cp-xp cp-xp--%d"><p class="cp-xp__kind">%sExperiment</p>%s%s</div>'
                     % (n, _s('flask'), bar_row(r_lab, r_val) if r_lab else '', extra))
            cls = 'cp-sol cp-sol--tested cp-sol--%d %s' % (n, 'cp-sol--win' if tone == 'success' else 'cp-sol--lose')
        else:
            others += 1
            block = ''
            cls = 'cp-sol cp-sol--rest cp-sol--rest-%d' % others
        rows.append('<li class="%s"><div class="cp-sol__row"><span class="cp-sol__name">%s</span>%s</div>%s</li>'
                    % (cls, _e(name), _pill(tone, state, 'cp-sol__state'), block))
    win = next((n for n, s in sols if STATE_TONE.get(s) == 'success'), '')
    s5 = steps[4][1]
    stage = (
        '<figure class="cp-tree" aria-labelledby="cp-tree-cap">'
        '<header class="cp-tree__root"><span class="cp-tree__icon" aria-hidden="true">%s</span>'
        '<span class="cp-tree__kind">Top opportunity</span><span class="cp-tree__meta">%s</span></header>'
        '<ol class="cp-tree__list">%s</ol>'
        '<footer class="cp-tree__foot">%s<span>%s</span></footer>'
        '<figcaption id="cp-tree-cap" class="cp-visually-hidden">%s %s</figcaption></figure>'
        % (_s('target'), _e(s5[0].split('.')[0] if s5 else ''), ''.join(rows), _s('check-circle'),
           _e('The solution worth building: ' + win) if win else '',
           _e(' '.join(s5)), _e(steps[5][1][0] if steps[5][1] else '')))
    H = [_hero('st', crumb, h1, lede[0] if lede else '', notes[0] if notes else '', ctas,
               stage + _replay('cp-tree', '#cp-walk', 'Follow the whole decision'))]

    # ---- you ship, but nothing moves ----
    sh_lead = _lead(ship)
    items = [(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in ship.find_all(cls='lb-feature-list__item')]
    H.append(_band(True, 'cp-ship',
                   '<div class="cp-split cp-split--ship"><div>%s%s</div>%s</div>'
                   % (_head('cp-ship', _t(ship.find(tag='h2')), [_ih(sh_lead[0])] if sh_lead else []),
                      ''.join('<p class="cp-statement">%s</p>' % _ih(p) for p in sh_lead[1:]),
                      _index(items, ['layers', 'activity', 'inbox']))))

    # ---- the tree: the app's builder, named where it stands ----
    o_lead = _lead(ost)
    o_rich = _rich(ost)
    rich_html = _ih(o_rich[0]) if o_rich else ''
    rich_parts = [x.strip() for x in re.split(r'(?:<br\s*/?>\s*){1,2}', rich_html) if x.strip()]
    pins = [('Objective', 31.4, 24.0, 'OBJ-1 Increase the AI deflection rate'),
            ('Opportunity', 30.6, 42.6, 'OPP-1 Raise the deflection rate from 28 percent to 45 percent'),
            ('Solution', 30.6, 60.7, 'SOL-1 AI deflection engine v2 on a retrieval-augmented pipeline'),
            ('Experiment', 31.0, 86.0, 'EXP-1 Auto-send at a 0.88 confidence threshold on five accounts')]
    pin_html = ''.join('<li class="cp-pin cp-pin--%d" style="--px:%.1f%%;--py:%.1f%%"><span class="cp-pin__label"><strong>%s</strong> <span>%s</span></span></li>'
                       % (i + 1, x, y, _e(k), _e(v)) for i, (k, x, y, v) in enumerate(pins))
    dots = ''.join('<span class="cp-pin__dot cp-pin--%d" style="--px:%.1f%%;--py:%.1f%%"></span>' % (i + 1, x, y)
                   for i, (k, x, y, v) in enumerate(pins))
    H.append(_band(False, 'cp-ost',
                   '<div class="cp-split cp-split--ost"><div>%s</div><div class="cp-ost__why">%s</div></div>'
                   '<figure class="cp-pinned"><div class="cp-pinned__stage"><div class="cp-shot__frame cp-pinned__frame">%s</div>'
                   '<span class="cp-pinned__dots" aria-hidden="true">%s</span></div><ul class="cp-pins" aria-label="What the tree holds, top to bottom">%s</ul>'
                   '<figcaption class="cp-cap">The strategy builder in the FlowDesk demo product: one objective traced down to the experiments that test it.</figcaption></figure>'
                   % (_head('cp-ost', _t(ost.find(tag='h2')), [_ih(p) for p in o_lead]),
                      ''.join('<p class="cp-body">%s</p>' % x for x in rich_parts[:-1])
                      + ('<p class="cp-statement">%s</p>' % rich_parts[-1] if rich_parts else ''),
                      _imgs(rel, 'strategy-tree',
                            'The strategy builder in the FlowDesk demo product: two objectives, OBJ-1 Increase the AI deflection rate '
                            'and OBJ-2 Reduce the time it takes an agent to resolve a ticket, each branching into opportunities, '
                            'solutions with their RICE scores, backlog items and experiments.'),
                      dots, pin_html)))

    # ---- what changes: a translation ----
    heads, pairs = _cmp(changes)
    c_lead = _lead(changes)
    H.append(_band(True, 'cp-changes', _head('cp-changes', _t(changes.find(tag='h2')), [_ih(p) for p in c_lead], 'cp-head--wide')
                   + _xl(heads, pairs)))

    # ---- everyday practice: the loop, then the canvases above it ----
    links = [(_t(a.find(tag='h3')), _t(a.find_all(tag='p')[-1])) for a in practice.find_all(cls='lb-card-trail__step')]
    link_icons = ['target', 'search', 'layers', 'flask', 'rocket', 'trending-up']
    chain = ''.join('<li class="cp-loop__stop"><span class="cp-loop__node" aria-hidden="true">%s</span><h3 class="cp-h3">%s</h3><p>%s</p></li>'
                    % (_s(link_icons[i % 6]), _e(h), _e(p)) for i, (h, p) in enumerate(links))
    canv = [('vision', 'Product vision', 'Why the product exists, who it is for, and what it should achieve.',
             'The Product vision page in the FlowDesk demo product: the north star statement “Let support teams absorb growing '
             'ticket volume without growing headcount”, then who it is for, what they need, what is built and the business objectives.'),
            ('business-model', 'Business model', 'Map how your product creates, delivers, and captures value.',
             'The business model canvas in the FlowDesk demo product: key partners, activities, resources, value propositions, '
             'customer relationships, channels and customer segments, each filled in for FlowDesk.'),
            ('value-prop', 'Value proposition', 'Match what your product offers to the jobs, pains and gains of your customers.',
             'The value proposition canvas VP-1 “FlowDesk - support leads” in the FlowDesk demo product: products and services, '
             'gain creators and pain relievers against the support lead’s gains, pains and customer jobs.')]
    tabs = ''.join('<button type="button" role="tab" id="cp-cv-%d" aria-controls="cp-cvp-%d" aria-selected="%s" tabindex="%d" class="cp-seg__tab">%s</button>'
                   % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _e(n)) for i, (_f, n, _l, _alt) in enumerate(canv, 1))
    cpanels = ''.join('<div role="tabpanel" id="cp-cvp-%d" aria-labelledby="cp-cv-%d" class="cp-stack__note"%s><p>%s</p></div>'
                      % (i, i, '' if i == 1 else ' hidden', _e(l)) for i, (_f, _n, l, _alt) in enumerate(canv, 1))
    wins = ''.join('<div class="cp-stack__win cp-stack__win--%d"><div class="cp-shot__frame">%s</div></div>'
                   % (i, _imgs(rel, f, alt)) for i, (f, _n, _l, alt) in enumerate(canv, 1))
    p_rich = _rich(practice)
    H.append(_band(False, 'cp-practice',
                   _head('cp-practice', _t(practice.find(tag='h2')), [_ih(p) for p in p_rich], 'cp-head--wide')
                   + '<ol class="cp-loop">%s</ol>' % chain
                   + '<div class="cp-canvases" data-w2-tabs data-tab="1">'
                     '<div class="cp-canvases__side"><h3 class="cp-h3">Vision, business model and value proposition</h3>'
                     '<div class="cp-seg" role="tablist" aria-label="Strategy canvases in the FlowDesk demo product">%s</div>%s'
                     '<p class="cp-meta">Canvases from the FlowDesk demo product.</p></div>'
                     '<div class="cp-stack">%s</div></div>' % (tabs, cpanels, wins)))

    # ---- the walk: seven steps, each on the screen it happened on ----
    b_lead = _lead(board)
    facts = [_t(td) for td in board.find_all(tag='td')]
    fact = dict(zip(facts[:len(facts) // 2], facts[len(facts) // 2:]))
    pl_lead = _lead(played) if played is not None else []
    shots = [
        ('objectives', (0.05, 0.212, 0.94, 0.20), 'The objectives list in the FlowDesk demo product: OBJ-1 to OBJ-3 with their team and alignment.',
         'The Strategy board in the FlowDesk demo product, listing three objectives: Increase the AI deflection rate, Reduce the time it takes '
         'an agent to resolve a ticket, and Keep CSAT at or above 4.2 as automation grows.'),
        ('feedback', (0.04, 0.12, 0.74, 0.50), 'Feedback in the FlowDesk demo product: each item with its votes, type and the customer who sent it.',
         'The Feedback page in the FlowDesk demo product: totals, then feedback items such as “Two agents sent different answers to one customer” '
         'and “Deflection engine quoted the wrong refund policy”, each with votes and the account that raised it.'),
        ('opportunities', (0.04, 0.21, 0.80, 0.30), 'Opportunities in the FlowDesk demo product, each with its team and status.',
         'The Strategy board in the FlowDesk demo product, listing five opportunities, OPP-1 to OPP-5, with their team, status and revenue impact.'),
        ('opportunities', (0.20, 0.21, 0.80, 0.30), 'The revenue impact column of the same list: $1,860,000 behind OPP-1, $940,000 behind OPP-3.',
         'The Strategy board in the FlowDesk demo product, listing five opportunities with their status and revenue impact, from $310,000 to $1,860,000.'),
        ('solutions', (0.04, 0.21, 0.96, 0.30), 'Solutions in the FlowDesk demo product, each with the versions that deliver it and its status.',
         'The Strategy board in the FlowDesk demo product, listing five solutions, SOL-1 to SOL-5, each with its version, team and status.'),
        ('experiment', (0.04, 0.06, 0.95, 0.30), 'An experiment in the FlowDesk demo product: Auto-send at a 0.88 confidence threshold on five accounts, with its stepper.',
         'An experiment in the FlowDesk demo product, “Auto-send at a 0.88 confidence threshold on five accounts”: planned, running, reviewing '
         'results and finished, what it needs before it starts, and its hypothesis.'),
        ('strategy-tree', (0.05, 0.17, 0.66, 0.70), 'The strategy builder in the FlowDesk demo product: an objective traced to its experiments.',
         'The strategy builder in the FlowDesk demo product: objectives, opportunities, solutions, backlog items and experiments on one canvas.'),
    ]
    tabs = ''.join(
        '<button type="button" role="tab" id="cp-w-%d" aria-controls="cp-wp-%d" aria-selected="%s" tabindex="%d" class="cp-steps__tab">'
        '<span class="cp-steps__n" aria-hidden="true">%d</span><span>%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(st[0])) for i, st in enumerate(steps, 1))
    wp = []
    for i, (title, paras, cap, _p) in enumerate(steps, 1):
        body = ''.join('<p>%s</p>' % _e(x) for x in paras)
        if cap:
            body += '<p>%s</p>' % _e(cap)
        extra = ''
        if i == 5:
            extra = ('<ul class="cp-chips">%s</ul>'
                     % ''.join('<li><span class="cp-chips__name">%s</span>%s</li>' % (_e(n), _pill(STATE_TONE.get(s, 'neutral'), s))
                               for n, s in sols))
        if i == 6:
            labs = []
            for _n, rws in xps:
                for l, _v in rws:
                    base = l.split(',')[0].split('(')[0].strip()
                    if base not in [x[0] for x in labs]:
                        labs.append((base, l))
            head = ''.join('<th scope="col">%s</th>' % _e(n) for n, _r in xps)
            trs = []
            for i_row in range(max(len(r) for _n, r in xps)):
                cells = []
                lab = ''
                for _n, rws in xps:
                    if i_row < len(rws):
                        l, v = rws[i_row]
                        lab = lab or l
                        ok = True
                        m = re.search(r'([\d.]+)%', v)
                        if '≤' in l and m:
                            ok = float(m.group(1)) <= float(re.search(r'≤\s*([\d.]+)', l).group(1))
                        elif 'CSAT' in l:
                            ok = False
                        tone = '' if l.startswith('Deflection') else (' cp-read--pass' if ok else ' cp-read--fail')
                        cells.append('<td class="cp-read%s"><span class="cp-read__lab">%s</span><span class="cp-read__val">%s</span></td>'
                                     % (tone, _e(l), _e(v)))
                    else:
                        cells.append('<td></td>')
                trs.append('<tr>%s</tr>' % ''.join(cells))
            extra = ('<table class="cp-readout"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (head, ''.join(trs)))
        nm, region, cap2, full = shots[i - 1]
        pic = _crop(rel, nm, cap2, region, _e(cap2), 'cp-wfull-%d' % i, full)
        wp.append('<div role="tabpanel" id="cp-wp-%d" aria-labelledby="cp-w-%d" class="cp-steps__panel"%s>'
                  '<p class="cp-steps__count">Step %d of %d</p><h3 class="cp-h3">%s</h3><div class="cp-steps__words">%s</div>%s%s</div>'
                  % (i, i, '' if i == 1 else ' hidden', i, len(steps), _e(title), body, extra, pic))
    figs = ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(k), _e(fact[k])) for k in list(fact)[1:])
    H.append(
        '<section class="cp-band cp-band--alt" id="cp-walk" aria-labelledby="cp-walk-h"><div class="cp-wrap">'
        '<div class="cp-split cp-split--walk-head">%s<div><p class="cp-meta cp-figs__who">%s</p><dl class="cp-figs">%s</dl></div></div>'
        '<div class="cp-steps" data-w2-tabs data-tab="1"><div class="cp-steps__side"><div class="cp-steps__list" role="tablist" aria-label="Solveo’s planning cycle, step by step">%s</div>'
        '</div><div class="cp-steps__panels">%s</div></div></div></section>'
        % (_head('cp-walk-h', _t(board.find(tag='h2')), [_ih(p) for p in b_lead] + [_ih(p) for p in pl_lead]),
           _e('Solveo · ' + fact.get('Company', '')), figs, tabs, ''.join(wp)))

    # ---- the board asked: the trace, the video, the lifecycle ----
    keep = []
    if story is not None:
        cl = story.find(cls='cs-closing')
        video = story.find(cls='cs-figure')
        life = story.find(cls='cs-lifecycle')
        trace = ['The objective', 'The original assumption', 'The evidence that changed it', 'The alternatives considered',
                 'The experiment', 'The work that shipped', 'The metric that moved']
        if cl is not None:
            H.append(
                '<section class="cp-band" aria-labelledby="cp-board"><div class="cp-wrap cp-split cp-split--board">'
                '<div><h2 id="cp-board" class="cp-h2">%s</h2><p class="cp-lede">%s</p>'
                '<ol class="cp-trace" aria-hidden="true">%s</ol></div><div class="cp-board__video" id="cp-video-slot"></div></div></section>'
                % (_e(_t(cl.find(tag='h2'))), _e(_t(cl.find(tag='p'))),
                   ''.join('<li><span class="cp-trace__dot"></span>%s</li>' % _e(x) for x in trace)))
        if video is not None or life is not None:
            keep = [video, life]
    return H, keep, close


# ======================================================================================================
# Roadmap
# ======================================================================================================

def roadmap(main_el, page, rel):
    secs = _secs(main_el)
    shell = main_el.find(cls='cap-hero-shell')
    most = _by_h2(secs, 'Most roadmaps record')
    job = _by_h2(secs, 'A roadmap’s main job')
    four = _by_h2(secs, 'Four in ten')
    remember = _by_h2(secs, 'When the reasons aren’t')
    sheet = _by_h2(secs, 'A spreadsheet is a good place')
    bets = _by_h2(secs, 'Treat the roadmap')
    built = _by_h2(secs, 'Your roadmap is built')
    story = main_el.find(cls='capability-story')
    faq = _faq(main_el)
    close = main_el.find(cls='pg-close')
    if None in (shell, most, job, four, remember, sheet, bets, built, story, faq, close):
        import sys; print('caps roadmap missing', [n for n, v in zip('shell most job four remember sheet bets built story faq close'.split(), (shell, most, job, four, remember, sheet, bets, built, story, faq, close)) if v is None], file=sys.stderr)
        return False
    crumb, h1, lede, notes, ctas = _hero_text(shell)
    walk = story.find(cls='pg-walk-section')
    life = story.find(cls='cs-lifecycle')
    wpanels = walk.find_all(cls='pg-walk__panel')
    cards = [(_t(c.find(cls='cs-cards__title')), _t(c.find(cls='cs-cards__note')), _t(c.find(cls='cs-cards__label')))
             for c in walk.find_all(cls='cs-cards__card')]

    # ---- hero: two teams' cards, one claim under both ----
    def card(i, title, meta, label):
        m = re.match(r'(.*?\.)\s*(.*)$', meta)
        size, why = (m.group(1), m.group(2)) if m else (meta, '')
        return ('<article class="cp-rcard cp-rcard--%d"><p class="cp-rcard__team">%s</p><p class="cp-rcard__title">%s</p><p class="cp-rcard__meta">%s</p>'
                '<p class="cp-rcard__why">%s<span>%s</span></p>'
                '<span class="cp-swap cp-rcard__state">%s%s</span></article>'
                % (i, _e(label), _e(title), _e(size), _s('corner-down-right'), _e(why),
                   _pill('info', 'Planned', 'cp-swap__was'), _pill('danger', 'Stopped with a reason', 'cp-swap__now')))
    p3 = wpanels[1] if len(wpanels) > 1 else None
    p6 = wpanels[3] if len(wpanels) > 3 else None
    lead3 = _t(p3.find(cls='cs-rail__lead')) if p3 is not None else ''
    stage = (
        '<figure class="cp-dup" aria-labelledby="cp-dup-cap">'
        '<header class="cp-dup__bar"><span class="cp-dup__theme">%s<span>THM-1 Reduce churn</span></span><span class="cp-dup__when">Q1 2026</span></header>'
        '<div class="cp-dup__cards">%s</div>'
        '<svg class="cp-dup__lines" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">'
        '<path d="M25 0 V20 H50 V40" pathLength="1"/><path d="M75 0 V20 H50 V40" pathLength="1"/></svg>'
        '<div class="cp-dup__claim"><span class="cp-dup__kind">%sThe claim under both</span>'
        '<p class="cp-dup__text">Onboarding difficulty was causing churn</p>'
        '<span class="cp-swap">%s%s</span></div>'
        '<p class="cp-dup__news">%s<span><strong>February 2026</strong> The churning accounts had already completed onboarding.</span></p>'
        '<figcaption id="cp-dup-cap" class="cp-dup__foot">%s</figcaption></figure>'
        % (_s('layers'), ''.join(card(i + 1, t, m, lb) for i, (t, m, lb) in enumerate(cards[:2])), _s('sparkles'),
           _pill('neutral', 'Unverified', 'cp-swap__was'), _pill('danger', 'Evidence disagrees', 'cp-swap__now'),
           _s('inbox'), _e('Two teams were funding six weeks of engineering against the same unverified claim.')))
    H = [_hero('rm', crumb, h1, lede[0] if lede else '', notes[0] if notes else '', ctas,
               stage + _replay('cp-dup', '#cp-year', 'Read how the year went'))]

    # ---- the reasons live somewhere else ----
    m_lead = _lead(most)
    m_rich = _rich(most)
    places = [('presentation', 'A strategy deck'), ('file-text', 'A discovery doc'), (None, 'An epic description in Jira'),
              ('users', 'Whoever was in the room')]

    def place(ic, w):
        mark = (_s(ic) if ic else '<img src="%s%sjira.svg" alt="" width="16" height="16" loading="lazy" decoding="async">' % (rel, LOGOS))
        return '<li class="cp-where__place"><span class="cp-where__mark">%s</span>%s</li>' % (mark, _e(w))
    H.append(_band(True, 'cp-most',
                   '<div class="cp-split cp-split--most"><div>%s%s</div>'
                   '<figure class="cp-where" aria-label="An item in Now, and the four places its reasons live">'
                   '<p class="cp-where__q">%sWhy is this item in Now?</p><ul class="cp-where__places">%s</ul></figure></div>'
                   % (_head('cp-most', _t(most.find(tag='h2')), [_ih(p) for p in m_lead]),
                      ''.join('<p class="cp-body">%s</p>' % _ih(p) for p in m_rich if _t(p) not in [_t(x) for x in m_lead]), _s('help-circle'),
                      ''.join(place(i, w) for i, w in places))))

    # ---- the job: what reviews check, and what they should ----
    j_lead = _lead(job)
    ths = [_t(x) for x in job.find_all(tag='th')]
    tds = [_t(x) for x in job.find_all(tag='td')]
    rows = list(zip(tds[0::2], tds[1::2]))
    agenda = ''.join('<tr><td>%s<span>%s</span></td><td>%s<span>%s</span></td></tr>'
                     % (_s('check'), _e(a), _s('help-circle'), _e(b)) for a, b in rows)
    H.append(_band(False, 'cp-job',
                   '<div class="cp-split cp-split--job"><div>%s</div><div>%s'
                   '<table class="cp-agenda"><thead><tr><th scope="col">%s</th><th scope="col">%s</th></tr></thead><tbody>%s</tbody></table>'
                   '<p class="cp-statement">%s</p></div></div>'
                   % (_head('cp-job', _t(job.find(tag='h2')), [_ih(p) for p in j_lead[:1]]),
                      ''.join('<p class="cp-body">%s</p>' % _ih(p) for p in j_lead[1:2] + j_lead[3:]),
                      _e(ths[0] if ths else ''), _e(ths[1] if len(ths) > 1 else ''), agenda,
                      _e(_t(j_lead[2])) if len(j_lead) > 2 else '')))

    # ---- four in ten: the survey, drawn ----
    stats = []
    for card_el in four.find_all(tag='h3'):
        p = card_el.parent.find(tag='p')
        stats.append((_t(card_el), _t(p)))
    f_rich = [_ih(p) for p in four.find_all(tag='p') if _t(p) not in [s[1] for s in stats]]

    def waffle(v_main, v_two=None):
        n1 = round(v_main)
        n2 = round(v_two) if v_two is not None else 0
        cells = ''.join('<span class="cp-waffle__c%s"></span>' % (' cp-waffle__c--a' if i < n1 else ' cp-waffle__c--b' if i < n1 + n2 else '')
                        for i in range(100))
        return '<span class="cp-waffle" aria-hidden="true">%s</span>' % cells
    src = _t(four.find(cls='lb-proof-band__source'))
    one_sys = re.search(r'([\d.]+)%\s*keep them in one system', stats[0][1]) if stats else None
    s_html = ''
    if len(stats) >= 2:
        v1 = float(stats[0][0].rstrip('%'))
        v1b = float(one_sys.group(1)) if one_sys else None
        v2 = float(stats[1][0].rstrip('%'))
        s_html = ('<div class="cp-survey">'
                  '<figure class="cp-stat"><div class="cp-stat__fig">%s<p class="cp-stat__n">%s</p></div><figcaption>%s'
                  '<span class="cp-stat__key"><span class="cp-key cp-key--a">%s in several tools</span>%s</span></figcaption></figure>'
                  '<figure class="cp-stat"><div class="cp-stat__fig">%s<p class="cp-stat__n">%s</p></div><figcaption>%s</figcaption></figure></div>'
                  % (waffle(v1, v1b), _e(stats[0][0]), _e(stats[0][1]), _e(stats[0][0]),
                     ('<span class="cp-key cp-key--b">%s%% in one system</span>' % _e(one_sys.group(1))) if one_sys else '',
                     waffle(v2), _e(stats[1][0]), _e(stats[1][1])))
        if src:
            s_html += '<p class="cp-meta cp-survey__src">Source: %s</p>' % _e(src)
    H.append(_band(True, 'cp-four',
                   _head('cp-four', _t(four.find(tag='h2')), [], 'cp-head--wide') + s_html
                   + '<div class="cp-split cp-split--four"><div>%s</div><p class="cp-statement">%s</p></div>'
                   % (''.join('<p class="cp-body">%s</p>' % x for x in f_rich[:-1]), f_rich[-1] if f_rich else '')))

    # ---- people have to remember: five moments ----
    r_lead = _lead(remember)
    moments = [(_t(li.find(tag='strong')) or _t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc')))
               for li in remember.find_all(cls='lb-list__item')]
    tl = ''.join('<li class="cp-tl__row"><span class="cp-tl__when">%s</span><p>%s</p></li>' % (_e(w), _e(d)) for w, d in moments)
    H.append(_band(False, 'cp-remember',
                   '<div class="cp-split cp-split--remember"><div>%s</div><ol class="cp-tl">%s</ol></div>'
                   % (_head('cp-remember', _t(remember.find(tag='h2')), [_ih(p) for p in r_lead]), tl)))

    # ---- the spreadsheet, drawn as a spreadsheet ----
    s_lead = _lead(sheet)
    heads, pairs = _cmp(sheet)
    grid = ''.join('<tr><th scope="row" class="cp-sheet__n">%d</th><td class="cp-sheet__has">%s</td>'
                   '<td class="cp-sheet__cant"><span class="cp-sheet__note" aria-hidden="true"></span>%s</td></tr>'
                   % (i + 2, _e(a), _e(b)) for i, (a, b) in enumerate(pairs))
    H.append(_band(True, 'cp-sheet',
                   '<div class="cp-split cp-split--sheet"><div>%s</div>'
                   '<figure class="cp-sheet" aria-label="The comparison as a spreadsheet: what it has, and what it can’t tell you">'
                   '<div class="cp-sheet__bar"><span class="cp-sheet__file">%s<span>Roadmap_Q3_v7_final</span></span>'
                   '<span class="cp-sheet__fx" aria-hidden="true">fx</span></div>'
                   '<div class="cp-sheet__scroll" tabindex="0" role="region" aria-label="The spreadsheet"><table class="cp-sheet__grid"><thead><tr><td class="cp-sheet__corner" aria-hidden="true"></td>'
                   '<th scope="col" class="cp-sheet__col"><span aria-hidden="true">A</span></th><th scope="col" class="cp-sheet__col"><span aria-hidden="true">B</span></th></tr>'
                   '<tr><th scope="row" class="cp-sheet__n">1</th><th scope="col" class="cp-sheet__h">%s</th><th scope="col" class="cp-sheet__h">%s</th></tr></thead>'
                   '<tbody>%s</tbody></table></div></figure></div>'
                   % (_head('cp-sheet', _t(sheet.find(tag='h2')), [_ih(p) for p in s_lead]), _s('layout-grid'),
                      _e(heads[0]), _e(heads[1]), grid)))

    # ---- current bets with their reasons: a FlowDesk card, opened ----
    b_lead = _lead(bets)
    b_rich = _rich(bets)
    chain = [(_t(a.find(tag='h3')), _t(a.find_all(tag='p')[-1])) for a in bets.find_all(cls='lb-card-trail__step')]
    fd = ['OBJ-1 Increase the AI deflection rate', 'OPP-1 Raise the deflection rate from 28 percent to 45 percent',
          'SOL-1 AI deflection engine v2 on a retrieval-augmented pipeline', 'EP-1 Retrieval-augmented deflection pipeline']
    chain_html = ''.join('<li class="cp-chain__row%s"><span class="cp-chain__lvl">%s</span><span class="cp-chain__mean">%s</span>'
                         '<span class="cp-chain__item">%s</span></li>'
                         % (' cp-chain__row--this' if i == len(chain) - 1 else '', _e(h), _e(p), _e(fd[i] if i < len(fd) else ''))
                         for i, (h, p) in enumerate(chain))
    H.append(_band(False, 'cp-bets',
                   _head('cp-bets', _t(bets.find(tag='h2')), [_ih(p) for p in b_lead], 'cp-head--wide')
                   + '<div class="cp-open">'
                     '<div class="cp-open__shot"><div class="cp-shot__frame cp-crop" style="--x:.04;--y:.10;--w:.92;--h:.72;--ar:2.044">%s'
                     '<span class="cp-open__ring" aria-hidden="true"></span></div></div>'
                     '<figure class="cp-chain" aria-labelledby="cp-chain-cap"><p class="cp-chain__head">%s<span>EP-1 opened</span></p>'
                     '<ol class="cp-chain__rows">%s</ol><figcaption id="cp-chain-cap" class="cp-meta">One card on the FlowDesk demo roadmap, '
                     'opened: the chain of reasons above it.</figcaption></figure></div>'
                     '<p class="cp-statement cp-bets__close">%s</p>'
                     % (_imgs(rel, 'roadmap', 'The roadmap “FlowDesk 2026” in the FlowDesk demo product: Now, Next and Later columns, swimlanes '
                              'Deflection quality and Agent throughput, holding opportunities such as OPP-4 and epics such as EP-1 '
                              'Retrieval-augmented deflection pipeline.', cls='cp-crop__img'),
                        _s('roadmap'), chain_html, ' '.join(_ih(p) for p in b_rich))))

    # ---- built from the work already there: three windows ----
    bl = _lead(built)
    feats = [(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in built.find_all(cls='lb-feature-list__item')]
    if not feats:
        feats = [(_t(h), _t(h.parent.find(tag='p'))) for h in built.find_all(tag='h3')]
    H.append(_band(True, 'cp-built',
                   '<div class="cp-split cp-split--built"><div>%s<p class="cp-limit">%s<span>%s</span></p></div>'
                   '<div class="cp-windows" aria-label="Screens from the FlowDesk demo product">'
                   '<div class="cp-windows__w cp-windows__w--1"><div class="cp-shot__frame">%s</div></div>'
                   '<div class="cp-windows__w cp-windows__w--2"><div class="cp-shot__frame">%s</div></div>'
                   '<div class="cp-windows__w cp-windows__w--3"><div class="cp-shot__frame">%s</div></div>'
                   '<p class="cp-meta cp-windows__cap">Opportunities, the backlog and the roadmap in the FlowDesk demo product: the same items, placed in time.</p></div></div>%s'
                   % (_head('cp-built', _t(built.find(tag='h2')), [_ih(bl[0])] if bl else []), _s('info'),
                      _ih(bl[1]) if len(bl) > 1 else '',
                      _imgs(rel, 'opportunities', 'The opportunities list in the FlowDesk demo product: OPP-1 to OPP-5 with team, status and revenue impact.'),
                      _imgs(rel, 'backlog', 'The product backlog in the FlowDesk demo product: epics EP-1 to EP-5, each with status, effort and value.'),
                      _imgs(rel, 'roadmap', 'The roadmap “FlowDesk 2026” in the FlowDesk demo product, with the Backlog button that lists 13 items still to place.'),
                      _index(feats, ['layers', 'columns', 'backlog', 'refresh-cw', 'link', 'share-2'], 'cp-index--3'))))

    # ---- the year on one roadmap: a month rail ----
    wsteps = []
    for p in wpanels:
        wsteps.append((_t(p.find(cls='pg-walk__step')), _t(p.find(cls='pg-walk__title')), _t(p.find(cls='cs-rail__lead')),
                       [_t(x) for x in p.find_all(tag='p') if not x.attrs.get('class') and not x.parent.has_class('cs-cards__note')],
                       _t(p.find(tag='figcaption')),
                       [(_t(c.find(cls='cs-stats__val')), _t(c.find(cls='cs-stats__lbl'))) for c in p.find_all(cls='cs-stats__cell')]))
    obj = [('OBJ-1', 'Reduce early churn in the first 90 days to 12%', 'Retention team'),
           ('OBJ-11', 'Shorten setup time for new accounts', 'Platform team')]
    pics = [
        '<div class="cp-mini"><p class="cp-mini__head">%s<span>THM-1 Reduce churn</span><span class="cp-meta">Theme, product objectives</span></p>'
        '<ul class="cp-mini__rows">%s</ul></div>'
        % (_s('layers'), ''.join('<li><span class="cp-mini__key">%s</span><span>%s</span><span class="cp-mini__own">%s</span></li>'
                                 % (_e(k), _e(t), _e(o)) for k, t, o in obj)),
        '<div class="cp-pair">%s<p class="cp-pair__same">%sBoth plans: onboarding difficulty was causing churn</p></div>'
        % (''.join('<div class="cp-pair__card"><p class="cp-rcard__team">%s</p><p class="cp-rcard__title">%s</p><p class="cp-rcard__meta">%s</p></div>'
                   % (_e(lb), _e(t), _e(m)) for t, m, lb in cards[:2]), _s('git-branch')),
        '<ol class="cp-levels">%s</ol>'
        % ''.join('<li class="cp-levels__row cp-levels__row--%d"><span class="cp-levels__who">%s</span><span class="cp-levels__what">%s</span></li>'
                  % (i + 1, _e(a), _e(b)) for i, (a, b) in enumerate([('A board', 'Themes'), ('Leadership', 'Objectives'),
                                                                      ('Product teams', 'Epics'), ('Engineers', 'Features')])),
        '<ul class="cp-states">%s</ul>'
        % ''.join('<li>%s</li>' % _pill(t, w) for t, w in [('info', 'Planned'), ('warning', 'In progress'),
                                                           ('danger', 'Stopped with a reason'), ('success', 'Shipped, being assessed')]),
        '<div class="cp-share"><p class="cp-mini__head">%s<span>THM-1 Reduce churn</span><span class="cp-meta">Priority high</span></p>'
        '<p class="cp-share__lab">Investment share</p><p class="cp-share__bar" aria-hidden="true"><span style="--v:55%%"></span></p>'
        '<p class="cp-share__n">55%%</p></div>' % _s('layers'),
        '<div class="cp-meter"><p class="cp-share__lab">The churn objective, August 2026</p>'
        '<p class="cp-meter__track" aria-hidden="true"><span class="cp-meter__fill" style="--v:75%%"></span><span class="cp-meter__target" style="--t:60%%"></span></p>'
        '<dl class="cp-meter__nums"><div><dt>Now</dt><dd>15%%</dd></div><div><dt>Target</dt><dd>12%%</dd></div></dl></div>',
    ]
    tabs = ''.join('<button type="button" role="tab" id="cp-y-%d" aria-controls="cp-yp-%d" aria-selected="%s" tabindex="%d" class="cp-rail__tab">'
                   '<span class="cp-rail__when">%s</span><span class="cp-rail__title">%s</span></button>'
                   % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _e(w), _e(t)) for i, (w, t, _l, _p, _n, _f) in enumerate(wsteps, 1))
    yp = ''.join('<div role="tabpanel" id="cp-yp-%d" aria-labelledby="cp-y-%d" class="cp-year__panel"%s>'
                 '<div class="cp-year__words"><h3 class="cp-h3">%s</h3>%s%s%s</div><div class="cp-year__pic">%s%s</div></div>'
                 % (i, i, '' if i == 1 else ' hidden', _e(t), ('<p class="cp-year__lead">%s</p>' % _e(l)) if l else '',
                    ''.join('<p>%s</p>' % _e(x) for x in ps),
                    ('<dl class="cp-figs cp-year__figs">%s</dl>' % ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(b), _e(a)) for a, b in figs))
                    if figs else '', pics[i - 1] if i - 1 < len(pics) else '',
                    ('<p class="cp-meta cp-year__said">%s</p>' % _e(c)) if c else '')
                 for i, (w, t, l, ps, c, figs) in enumerate(wsteps, 1))
    H.append('<section class="cp-band" id="cp-year" aria-labelledby="cp-year-h"><div class="cp-wrap">'
             '<div class="cp-head cp-head--wide"><h2 id="cp-year-h" class="cp-h2">Solveo’s year on one roadmap</h2></div>'
             '<div class="cp-year" data-w2-tabs data-tab="1"><div class="cp-rail" role="tablist" aria-label="Solveo’s roadmap, January to August 2026">%s</div>%s</div>'
             '</div></section>' % (tabs, yp))
    return H, [faq, life], close


# ======================================================================================================
# Deliver
# ======================================================================================================

def deliver(main_el, page, rel):
    secs = _secs(main_el)
    shell = main_el.find(cls='cap-hero-shell')
    sprints = _by_h2(secs, 'Teams work in sprints')
    separate = _by_h2(secs, 'What goes into each version')
    bigger = _by_h2(secs, 'The bigger the batch')
    launch = _by_h2(secs, 'A big launch')
    plan = _by_h2(secs, 'Plan each solution')
    belong = _by_h2(secs, 'Versions belong to solutions')
    pilot = _by_h2(secs, 'From a validated pilot')
    walk = main_el.find(cls='pg-walk-section')
    trio = next((s for s in secs if s.find(cls='pg-trio__title') is not None), None)
    faq = _faq(main_el)
    close = main_el.find(cls='pg-close')
    if None in (shell, sprints, separate, bigger, launch, plan, belong, pilot, walk, trio, faq, close):
        import sys; print('caps deliver missing', [n for n, v in zip('shell sprints separate bigger launch plan belong pilot walk trio faq close'.split(), (shell, sprints, separate, bigger, launch, plan, belong, pilot, walk, trio, faq, close)) if v is None], file=sys.stderr)
        return False
    crumb, h1, lede, notes, ctas = _hero_text(shell)

    # the four batch stages and the five loop steps, from the page
    stages = [(_t(li.find(tag='strong')) or _t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc')))
              for li in sprints.find_all(cls='lb-list__item')]
    loop = [(_t(a.find(tag='h3')), _t(a.find_all(tag='p')[-1])) for a in plan.find_all(cls='lb-card-trail__step')]
    vnames = ['Pilot', 'Prove', 'Expand', 'Mature']
    s_lead = _lead(sprints)
    first_fb = ''
    m = re.search(r'(the first real customer feedback arrives after the last feature ships)', ' '.join(_t(p) for p in s_lead))
    if m:
        first_fb = m.group(1)[0].upper() + m.group(1)[1:] + '.'
    learn = next((p for h, p in loop if h.startswith('Learn')), '')

    # ---- hero: one batch against the same work in versions ----
    segs = ''.join('<span class="cp-race__seg cp-race__seg--%d"><span class="cp-race__fill"></span><span class="cp-race__name">%s</span>'
                   '<span class="cp-race__fb" aria-hidden="true">%s</span></span>' % (i + 1, _e(v), _s('message-square'))
                   for i, v in enumerate(vnames))
    bsegs = ''.join('<span class="cp-race__bseg"><span class="cp-race__name">%s</span></span>' % _e(n) for n, _d in stages[:3])
    stage = (
        '<figure class="cp-race" aria-labelledby="cp-race-cap">'
        '<div class="cp-race__lane cp-race__lane--batch"><p class="cp-race__title">One large batch</p>'
        '<div class="cp-race__track"><span class="cp-race__bfill"></span>%s'
        '<span class="cp-race__fb cp-race__fb--end" aria-hidden="true">%s</span></div>'
        '<p class="cp-race__note">%s</p></div>'
        '<div class="cp-race__lane cp-race__lane--ver"><p class="cp-race__title">The same solution, in versions</p>'
        '<div class="cp-race__track">%s</div><p class="cp-race__note">%s</p></div>'
        '<div class="cp-race__sprints" aria-hidden="true">%s</div>'
        '<p class="cp-race__legend"><span>%sCustomer feedback</span><span class="cp-race__sprint-key">Two-week sprints, the same in both</span></p>'
        '<figcaption id="cp-race-cap" class="cp-visually-hidden">One large batch: the plan, the sprints and the launch, with customer feedback only at the end. '
        'The same solution in four versions, Pilot, Prove, Expand and Mature, with customer feedback after each one.</figcaption></figure>'
        % (bsegs, _s('message-square'), _e(first_fb), segs, _e(learn),
           ''.join('<span></span>' for _ in range(12)), _s('message-square')))
    H = [_hero('dl', crumb, h1, lede[0] if lede else '', notes[0] if notes else '', ctas,
               stage + _replay('cp-race', '#cp-matrix', 'See how versions and releases split'))]

    # ---- sprints, and one launch: four stations ----
    s_rich = _rich(sprints)
    st_icons = ['list', 'refresh-cw', 'rocket', 'lightbulb']
    stations = ''.join('<li class="cp-batch__stop cp-batch__stop--%d"><span class="cp-batch__node" aria-hidden="true">%s</span>'
                       '<h3 class="cp-h3">%s</h3><p>%s</p></li>' % (i + 1, _s(st_icons[i % 4]), _e(n), _e(d))
                       for i, (n, d) in enumerate(stages))
    # beside the words: the sprints iterate, finished stories pile up, one launch, feedback only after it
    piles = ''.join('<span class="cp-pile__sprint">%s</span>' % ('<i></i>' * n) for n in range(1, 7))
    pile = ('<figure class="cp-pile" aria-labelledby="cp-pile-cap">'
            '<p class="cp-pile__title">Iterative sprints, one delivery</p>'
            '<div class="cp-pile__chart" aria-hidden="true">'
            '<span class="cp-pile__hold">None of it reaches customers yet</span>'
            '<div class="cp-pile__sprints">%s</div>'
            '<span class="cp-pile__launch">%s</span><span class="cp-pile__fb">%s</span></div>'
            '<div class="cp-pile__axis" aria-hidden="true"><span>Two-week sprints: finished stories pile up</span>'
            '<span>One launch</span><span>First real feedback</span></div>'
            '<figcaption id="cp-pile-cap" class="cp-visually-hidden">Two-week sprints finish stories that pile up, none of them reaching customers, '
            'until the whole solution ships in one launch; the first real customer feedback arrives after it.</figcaption></figure>'
            % (piles, _s('rocket'), _s('message-square')))
    H.append(_band(True, 'cp-sprints',
                   '<div class="cp-split cp-split--sprints">%s%s</div>'
                   % (_head('cp-sprints', _t(sprints.find(tag='h2')), [_ih(p) for p in s_lead]), pile)
                   + '<ol class="cp-batch">%s</ol><p class="cp-body cp-batch__jira">%s</p>'
                   % (stations, ' '.join(_ih(p) for p in s_rich))))

    # ---- two decisions: the matrix the reader flips (centerpiece) ----
    sep_lead = _lead(separate)
    heads, pairs = _cmp(separate)
    ths = [_t(x) for x in belong.find_all(tag='th')]
    tds = [_t(x) for x in belong.find_all(tag='td')]
    ncol = len(ths) or 5
    mrows = [tds[i:i + ncol] for i in range(0, len(tds), ncol)]
    b_rich = [p for p in belong.find_all(tag='p') if 'Release 1 takes' in _t(p)]
    rel_note = _t(b_rich[0]) if b_rich else ''
    tone = {'Shipped': 'success', 'In release 1': 'info', 'In progress': 'warning', 'Planned': 'neutral', 'Later': 'later'}

    def cell(r, c, v):
        in_r1 = v == 'In release 1'
        waits = (r == len(mrows) - 1 and c == 1)
        return ('<td class="cp-mx__cell cp-mx__cell--%s%s%s"><span class="cp-mx__v">%s</span>%s</td>'
                % (tone.get(v, 'neutral'), ' cp-mx__cell--r1' if in_r1 else '', ' cp-mx__cell--waits' if waits else '', _e(v),
                   '<span class="cp-mx__wait">Waits for a later release</span>' if waits else ''))
    body = ''.join('<tr class="cp-mx__row"><th scope="row">%s</th>%s</tr>' % (_e(r[0]), ''.join(cell(ri, ci, v) for ci, v in enumerate(r[1:], 1)))
                   for ri, r in enumerate(mrows))
    side = [('Version', [p[0] for p in pairs]), ('Release', [p[1] for p in pairs])]
    tabs = ''.join('<button type="button" role="tab" id="cp-mx-%d" aria-controls="cp-mxp-%d" aria-selected="%s" tabindex="%d" class="cp-seg__tab">%s</button>'
                   % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _e(n)) for i, (n, _l) in enumerate(side, 1))
    mpanels = ''.join('<div role="tabpanel" id="cp-mxp-%d" aria-labelledby="cp-mx-%d" class="cp-mx__panel"%s><ul class="cp-mx__facts">%s</ul>%s</div>'
                      % (i, i, '' if i == 1 else ' hidden', ''.join('<li>%s%s</li>' % (_s('check'), _e(x)) for x in l),
                         ('<p class="cp-mx__note">%s</p>' % _e(rel_note)) if i == 2 else '')
                      for i, (_n, l) in enumerate(side, 1))
    H.append('<section class="cp-band" id="cp-matrix" aria-labelledby="cp-sep"><div class="cp-wrap">'
             '%s<div class="cp-mx" data-w2-tabs data-w2-noauto data-tab="1"><div class="cp-mx__side">'
             '<div class="cp-seg" role="tablist" aria-label="Read the plan as">%s</div>%s</div>'
             '<div class="cp-mx__table" tabindex="0" role="region" aria-label="Versions by solution"><table class="cp-mx__grid"><caption class="cp-meta">Three solutions, each in four versions</caption>'
             '<thead><tr>%s</tr></thead><tbody>%s</tbody></table></div></div></div></section>'
             % ('<div class="cp-split cp-split--headside">%s<div class="cp-headside">%s</div></div>'
                % (_head('cp-sep', _t(separate.find(tag='h2')), []), ''.join('<p class="cp-lede">%s</p>' % _ih(p) for p in sep_lead)),
                tabs, mpanels,
                ''.join('<th scope="col">%s</th>' % _e(x) for x in ths), body))

    # ---- the bigger the batch: three findings with their sources ----
    bg_lead = _lead(bigger)
    finds = [(_t(it.find(tag='h3')), _t(it.find(tag='p')), _t(it.find(cls='lb-proof-band__source'))) for it in bigger.find_all(cls='lb-proof-band__item')]
    H.append(_band(True, 'cp-bigger',
                   '<div class="cp-split cp-split--bigger">%s<dl class="cp-finds cp-finds--stack">%s</dl></div>'
                   % (_head('cp-bigger', _t(bigger.find(tag='h2')), [_ih(p) for p in bg_lead]),
                      ''.join('<div class="cp-finds__item"><dt class="cp-finds__n">%s</dt><dd><p>%s</p><p class="cp-finds__src">%s</p></dd></div>'
                              % (_e(n), _e(d), _e(s)) for n, d, s in finds))))

    # ---- a big launch: four costs ----
    l_lead = _lead(launch)
    costs = [(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in launch.find_all(cls='lb-feature-list__item')]
    if not costs:
        costs = [(_t(h), _t(h.parent.find(tag='p'))) for h in launch.find_all(tag='h3')]
    H.append(_band(False, 'cp-launch',
                   '<div class="cp-split cp-split--launch"><div>%s</div>%s</div>'
                   % (_head('cp-launch', _t(launch.find(tag='h2')), [_ih(p) for p in l_lead]),
                      _index(costs, ['users', 'pause', 'calendar', 'layers'], 'cp-index--2'))))

    # ---- the loop: five steps on a ring ----
    p_lead = _lead(plan)
    l_icons = ['git-branch', 'pen-square', 'rocket', 'eye', 'refresh-cw']
    ring = ''.join('<li class="cp-ring__stop cp-ring__stop--%d"><span class="cp-ring__node" aria-hidden="true">%s</span>'
                   '<div><h3 class="cp-h3">%s</h3><p>%s</p></div></li>' % (i + 1, _s(l_icons[i % 5]), _e(h), _e(p))
                   for i, (h, p) in enumerate(loop))
    H.append(_band(True, 'cp-plan',
                   '<div class="cp-split cp-split--plan"><div>%s</div><div class="cp-ring"><span class="cp-ring__circle" aria-hidden="true"></span>'
                   '<ol class="cp-ring__stops">%s</ol></div></div>'
                   % (_head('cp-plan', _t(plan.find(tag='h2')), [_ih(p) for p in p_lead]), ring)))

    # ---- versions belong to solutions: features and three windows ----
    bl_lead = _lead(belong)
    feats = [(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in belong.find_all(cls='lb-feature-list__item')]
    if not feats:
        feats = [(_t(h), _t(h.parent.find(tag='p'))) for h in belong.find_all(tag='h3')]
    jira = next((_ih(p) for p in belong.find_all(tag='p') if 'does not replace Jira' in _t(p)), '')
    H.append(_band(False, 'cp-belong',
                   '<div class="cp-split cp-split--belong"><div>%s<p class="cp-limit">%s<span>%s</span></p></div>'
                   '<div class="cp-windows cp-windows--deliver" aria-label="Screens from the FlowDesk demo product">'
                   '<div class="cp-windows__w cp-windows__w--1"><div class="cp-shot__frame">%s</div></div>'
                   '<div class="cp-windows__w cp-windows__w--2"><div class="cp-shot__frame">%s</div></div>'
                   '<div class="cp-windows__w cp-windows__w--3"><div class="cp-shot__frame">%s</div></div>'
                   '<p class="cp-meta cp-windows__cap">Versions, releases and one release in the FlowDesk demo product.</p></div></div>%s'
                   % (_head('cp-belong', _t(belong.find(tag='h2')), [_ih(p) for p in bl_lead]), _s('info'), jira,
                      _imgs(rel, 'versions', 'The Versions page in the FlowDesk demo product: 4 active bets, the next release REL-46 planned '
                            'for Dec 30, 2026, and five versions grouped by solution, each with status, exposure, outcome and release.'),
                      _imgs(rel, 'releases', 'The Releases list in the FlowDesk demo product: REL-45 to REL-47, each with status, target date, '
                            'versions, work items and launch tasks.'),
                      _imgs(rel, 'release', 'Release REL-46 “AI deflection v2 launch” in the FlowDesk demo product: two versions in its scope, '
                            'its target date, links to feature flags, analytics, release notes and the issue tracker, and its activity.'),
                      _index(feats, ['map', 'git-branch', 'layers', 'calendar', 'list', 'link'], 'cp-index--3'))))

    # ---- the walk: from a validated pilot, on the FlowDesk screens ----
    pi_lead = _lead(pilot)
    facts = [_t(td) for td in pilot.find_all(tag='td')]
    fact = dict(zip(facts[:len(facts) // 2], facts[len(facts) // 2:]))
    wpanels = walk.find_all(cls='pg-walk__panel')
    shots = [
        ('versions', (0.04, 0.16, 0.95, 0.56), 'Versions in the FlowDesk demo product: four active bets, each version with its bet, status, exposure and outcome.',
         'The Versions page in the FlowDesk demo product: five versions grouped by solution, each with its bet, status, exposure, outcome and release.', APP, (1600, 1000), True),
        ('version', (0.04, 0.08, 0.70, 0.40), 'Version VER-203 in the FlowDesk demo product: its hypothesis and its dates.',
         'Version VER-203 “Ticket complexity classifier + 0.82 confidence threshold” in the FlowDesk demo product: hypothesis, success '
         'criteria, scope, properties and the activity log ending in “Verdict: Hypothesis inconclusive”.', APP, (1600, 1000), True),
        ('version', (0.04, 0.48, 0.70, 0.40), 'The same version’s success criterion and its scope, one feature tied to release v3.1.0.',
         'Version VER-203 in the FlowDesk demo product, showing its success criterion, “Average deflection rate reaches the H1 target of 35% '
         'and deflection accuracy reaches 88%”, and its scope.', APP, (1600, 1000), True),
        ('release', (0.04, 0.08, 0.70, 0.60), 'Release REL-46 in the FlowDesk demo product: two versions in its scope and the date it targets.',
         'Release REL-46 “AI deflection v2 launch” in the FlowDesk demo product: description, version scope with VER-204 and VER-205, links '
         'and activity.', APP, (1600, 1000), True),
        ('assessment', (0.0, 0.0, 1.0, 1.0), 'An assessment in the FlowDesk demo product: hypothesis inconclusive, two evidence items, what happened, '
         'what changed in our understanding, and the next step, continue rollout.',
         'An assessment in the FlowDesk demo product: hypothesis inconclusive, two evidence items, what happened, what changed in our '
         'understanding, and the next step, continue rollout.', HOME, (1520, 1020), False),
    ]
    tabs = ''.join(
        '<button type="button" role="tab" id="cp-w-%d" aria-controls="cp-wp-%d" aria-selected="%s" tabindex="%d" class="cp-steps__tab">'
        '<span class="cp-steps__n" aria-hidden="true">%d</span><span>%s</span></button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, i, _e(_t(p.find(cls='pg-walk__title')))) for i, p in enumerate(wpanels, 1))
    wp = []
    for i, p in enumerate(wpanels, 1):
        paras = ''.join('<p>%s</p>' % _e(_t(x)) for x in p.find_all(tag='p') if 'rt-p' in x.attrs.get('class', ''))
        cap = _t(p.find(tag='figcaption'))
        nm, region, cap2, full, base, size, dark = shots[i - 1] if i - 1 < len(shots) else shots[-1]
        if nm == 'assessment':
            pic = ('<figure class="cp-shot"><div class="cp-shot__frame">%s</div><figcaption class="cp-cap">%s</figcaption></figure>'
                   % (_imgs(rel, nm, cap2, size[0], size[1], dark=False, base=base), 'The assessment in the FlowDesk demo product.'))
        else:
            pic = _crop(rel, nm, cap2, region, _e(cap2), 'cp-wfull-%d' % i, full, dark=dark, size=size, base=base)
        wp.append('<div role="tabpanel" id="cp-wp-%d" aria-labelledby="cp-w-%d" class="cp-steps__panel"%s>'
                  '<p class="cp-steps__count">Step %d of %d</p><h3 class="cp-h3">%s</h3><div class="cp-steps__words">%s%s</div>%s</div>'
                  % (i, i, '' if i == 1 else ' hidden', i, len(wpanels), _e(_t(p.find(cls='pg-walk__title'))), paras,
                     ('<p class="cp-steps__said">%s</p>' % _e(cap)) if cap else '', pic))
    keys = list(fact)
    figs = ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(k), _e(fact[k])) for k in keys if k in ('Pilot accounts', 'Releases so far'))
    who = ' · '.join(_e(fact[k]) for k in keys if k in ('Solution',))
    H.append(
        '<section class="cp-band cp-band--alt" id="cp-walk" aria-labelledby="cp-walk-h"><div class="cp-wrap">'
        '<div class="cp-split cp-split--walk-head">%s<div><p class="cp-meta cp-figs__who">Solveo · %s · %s</p><dl class="cp-figs cp-figs--2">%s</dl></div></div>'
        '<div class="cp-steps" data-w2-tabs data-tab="1"><div class="cp-steps__side"><div class="cp-steps__list" role="tablist" aria-label="Solveo’s versions, step by step">%s</div>'
        '</div><div class="cp-steps__panels">%s</div></div></div></section>'
        % (_head('cp-walk-h', _t(pilot.find(tag='h2')), [_ih(p) for p in pi_lead]), _e(fact.get('Company', '')), who, figs, tabs, ''.join(wp)))

    # ---- fund before you deliver: three decisions beside the backlog ----
    blocks = []
    for k, h in enumerate(trio.find_all(cls='pg-trio__title')):
        par = h.parent
        ps = ''.join('<p>%s</p>' % _ih(p) for p in par.find_all(tag='p'))
        tag = 'h2' if k == 0 else 'h3'
        blocks.append('<div class="cp-fund__block"><%s %sclass="cp-%s">%s</%s><div class="cp-fund__words">%s</div></div>'
                      % (tag, 'id="cp-fund" ' if k == 0 else '', tag, _e(_t(h)), tag, ps))
    # the cutline, drawn: candidates ranked on value and effort kept apart, the capacity line, the work below it
    # still on the page, and the top item flagged for the assumption under it
    def pips(n):
        return ''.join('<i class="%s"></i>' % ('on' if k < n else '') for k in range(5))
    ranked = [(5, 2), (4, 2), (4, 3), (3, 2), (3, 4), (2, 3)]
    cut_rows = []
    for k, (v, f) in enumerate(ranked):
        if k == 4:
            cut_rows.append('<li class="cp-cut__line"><span>Cutline: the capacity available for the period</span></li>')
        flag = ('<span class="cp-cut__flag">%sRests on an unsupported assumption</span>' % _s('alert-triangle')) if k == 0 else ''
        cut_rows.append('<li class="cp-cut__row%s"><span class="cp-cut__n">%d</span><span class="cp-cut__item"><span class="cp-cut__name"></span>%s</span>'
                        '<span class="cp-cut__pips cp-cut__pips--v">%s</span><span class="cp-cut__pips">%s</span></li>'
                        % (' cp-cut__row--below' if k >= 4 else '', k + 1, flag, pips(v), pips(f)))
    cut = ('<figure class="cp-cut" aria-labelledby="cp-cut-cap"><div class="cp-cut__head" aria-hidden="true"><span>Candidate work</span>'
           '<span>Value</span><span>Effort</span></div><ol class="cp-cut__rows" aria-hidden="true">%s</ol>'
           '<p class="cp-cut__foot" aria-hidden="true">Below the line: still visible, with its reasoning</p>'
           '<figcaption id="cp-cut-cap" class="cp-visually-hidden">Candidate work ranked by value and effort, kept in separate columns. '
           'A cutline marks what the capacity for the period funds; the work below it stays visible with its reasoning. '
           'The top-ranked item is flagged because it rests on an unsupported assumption.</figcaption></figure>' % ''.join(cut_rows))
    pics = [_crop(rel, 'backlog', 'The product backlog in the FlowDesk demo product: epics EP-1 to EP-5 with effort and value kept in separate columns.',
                  (0.04, 0.06, 0.92, 0.38), 'The backlog in the FlowDesk demo product: effort and value, each in its own column.',
                  'cp-fund-full-1', 'The product backlog in the FlowDesk demo product: epics EP-1 to EP-5, each with owner, team, status, effort and value.'),
            cut,
            _crop(rel, 'prds', 'PRDs in the FlowDesk demo product: three published PRDs, each linked to an opportunity and a persona.',
                  (0.04, 0.06, 0.95, 0.46), 'PRDs in the FlowDesk demo product, each tied to the opportunity and persona behind it.',
                  'cp-fund-full-2', 'The PRDs page in the FlowDesk demo product: three published PRDs, such as “Proactive CSAT alerting”, '
                  'with their opportunity, persona and date.')]
    H.append(_band(True, 'cp-fund', '<div class="cp-fundrows">%s</div>'
                   % ''.join('<div class="cp-fundrow">%s<div class="cp-fundrow__pic">%s</div></div>' % (b, pics[k])
                             for k, b in enumerate(blocks))))
    return H, [faq], close


BUILDERS = {'capabilities/strategize': ('st', strategize), 'capabilities/roadmap': ('rm', roadmap),
            'capabilities/deliver': ('dl', deliver)}


def build(main_el, page):
    key = page.strip('/')
    if key not in BUILDERS or main_el.find(cls='cp-hero') is not None:
        return False
    mod, fn = BUILDERS[key]
    rel = '../' * len([p for p in key.split('/') if p])
    out = fn(main_el, page, rel)
    if not out:
        return False
    H, keep, close = out
    for n in keep + [close]:
        if n is not None and n.parent is not None:
            n.remove()
    html = ''.join(H)
    _finish(main_el, html, [], mod)
    if mod == 'st':
        slot = main_el.find(pred=lambda n: n.attrs.get('id') == 'cp-video-slot')
        video, life = keep[0], keep[1]
        if slot is not None and video is not None:
            slot.append(video)
        if life is not None:
            wrap = dom.raw('<div class="capability-story cp-life"></div>')[0]
            wrap.append(life)
            main_el.append(wrap)
    else:
        for n in keep:
            if n is None:
                continue
            if n.has_class('cs-lifecycle'):
                wrap = dom.raw('<div class="capability-story cp-life"></div>')[0]
                wrap.append(n)
                main_el.append(wrap)
            else:
                main_el.append(n)
    main_el.append(close)
    return True
