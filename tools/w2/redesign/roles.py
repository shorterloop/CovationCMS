"""Solutions by role (product ops, product leaders, product managers, product teams), laid out again (2026-12-13).

The four pages are siblings with the same ten parts (hero, the job, where it breaks, the mechanism, the stack,
the people around the role, Sage, the honest limit, the product underneath, the close). They share one quiet
system (main.rl, assets/css/pages/roles.css); each role gets its own hero, a live HTML piece of the product drawn
from that role's own copy, and its own way of showing the FlowDesk demo captures (assets/images/app/):

- product ops: Sage's operating-model check plays once, drawing each broken connection; the strategy board's
  objectives, opportunities and solutions lie as three windows of one structure; the integrations catalog sits
  beside the stack; Sage's scope (shared objects cross products, raw feedback stays inside) is drawn as a diagram.
- product leaders: the portfolio as status, then as reasoning (the reader flips it); the three ways to inspect the
  portfolio each show a close-up that changes with the tab; Sage's answer lies over the real Sage answer in FlowDesk.
- product managers: one context, four artifacts (PRD, roadmap item, Jira epic, stakeholder update) the reader
  switches between; the work's six steps as a loop; three crops from evidence to PRD.
- product teams: the disagreement map, seen from each seat; the strategy builder with three pins for the three
  ways the context is carried; Sage's answer over the experiments board.

The words are the page's own, read from the built DOM; lines reworded or set aside are listed in the module's
parity.json (scratch) for the owner. Tokens and Geist only.
"""
import os
import re
from html import escape

from .. import demo
from .. import dom
from .. import icons as I

APP = 'assets/images/app/'
LOGOS = 'assets/images/logos/integrations/'


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


def _img(rel, name, alt, cls='', eager=False, w=1600, h=1000):
    """The light capture and its dark twin; the global CSS shows the one for the theme."""
    load = 'loading="eager" fetchpriority="high"' if eager else 'loading="lazy"'
    tpl = '<img class="rl-img %s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" %s decoding="async">'
    return (tpl % (cls, 'w2-shot--light', rel, APP, name, _a(alt), w, h, load)
            + tpl % (cls, 'w2-shot--dark', rel, APP, name + '-dark', '', w, h, load))

def _crop(rel, name, alt, box, cls='', w=1600, h=1000):
    """A frame showing only the region box=(x0, y0, x1, y1) of the capture (fractions), magnified to fill it."""
    x0, y0, x1, y1 = box
    ar = (x1 - x0) * w / ((y1 - y0) * h)
    style = '--ar:%.4f;--w:%.3f%%;--l:%.3f%%;--t:%.3f%%' % (ar, 100 / (x1 - x0), -100 * x0 / (x1 - x0), -100 * y0 / (y1 - y0))
    return '<div class="rl-cropbox %s" style="%s">%s</div>' % (cls, style, _img(rel, name, alt, w=w, h=h))


# ---------------------------------------------------------------- reading the page

def _head(sec):
    h2 = sec.find(tag='h2')
    lead = sec.find(cls='lead')
    return _t(h2), _t(lead) if lead is not None else ''


def _items(sec):
    out = []
    for art in sec.find_all(tag='article'):
        h3 = art.find(tag='h3')
        p = art.find(tag='p')
        if h3 is not None:
            out.append((_t(h3), _t(p)))
    return out


def _read(main_el):
    secs = [s for s in main_el.children if not s.is_text and s.tag == 'section']
    if len(secs) < 10:
        return None
    hero, job, breaks, mech, stack, around, sage, limit, under = secs[:9]
    close = secs[-1]
    d = {'close': close}
    d['crumb'] = hero.find(cls='pg-crumb')
    d['h1'] = _t(hero.find(tag='h1'))
    d['lede'] = _t(hero.find(cls='page-hero__lead'))
    d['ctas'] = hero.find(cls='page-hero__ctas')
    d['note'] = _t(hero.find(cls='page-hero__note'))
    for k, s in (('job', job), ('breaks', breaks), ('mech', mech), ('around', around), ('under', under)):
        d[k] = (_head(s), _items(s))
    cols = stack.find_all(cls='sol-stack-column')
    core = stack.find(cls='sol-stack-core')
    core_name = _t(core.find(tag='strong')) if core is not None else 'Shorter Loop'
    core_objs = _t(core)[len(core_name):].strip() if core is not None else ''
    d['stack'] = {
        'head': _head(stack),
        'cols': [(_t(c.find(tag='p')), [_t(x) for x in c.find_all(cls='sol-stack-pill')]) for c in cols],
        'core': (core_name, [x.strip() for x in core_objs.split('·') if x.strip()]),
        'body': _t(stack.find(cls='sol-stack-body')),
    }
    d['sage'] = {
        'head': _head(sage),
        'prompt': _t(sage.find(cls='sol-sage-prompt')),
        'answer': _t(sage.find(cls='sol-sage-answer')),
        'sources': [_t(x) for x in sage.find_all(cls='sol-source')],
    }
    d['limit'] = (_t(limit.find(tag='h2')), _t(limit.find(tag='p')))
    return d


# ---------------------------------------------------------------- per role: what the copy says, set out

# the honest limit, split into what the product does and what stays with people (the page's own words)
LIMITS = {
    'product-ops': (
        ['Common product objects', 'Integrations', 'Connected evidence', 'Portfolio visibility'],
        ['Which practices every team should use', 'Whether an organizational standard is worth enforcing',
         'Which decisions belong centrally versus inside individual product teams'],
        'Product Ops still has to design the operating model.'),
    'product-leaders': (
        ['Make evidence, assumptions, trade-offs, delivery state, and outcomes easier to inspect'],
        ['The organization’s risk tolerance', 'Genuine strategic trade-offs',
         'How much uncertainty leadership should accept'],
        'Those are leadership decisions.'),
    'product-managers': (
        ['Organize evidence', 'Expose assumptions', 'Generate artifacts', 'Keep context connected'],
        ['Which customer problem deserves attention', 'Which trade-off is acceptable',
         'When the evidence is strong enough for your specific situation'],
        'Those decisions still require a product manager.'),
    'product-teams': (
        ['Reduce information loss', 'Make reasoning easier to inspect'],
        ['Resolve a disagreement that requires judgment', 'Replace a design critique',
         'Make engineering trade-offs for the team', 'Create trust between functions'],
        'The software should make those conversations better informed, not make them unnecessary.'),
}
LIMIT_WORDS = {
    'product-ops': ('Shorter Loop can provide', 'It cannot decide'),
    'product-leaders': ('Shorter Loop can', 'It cannot decide'),
    'product-managers': ('Shorter Loop can help', 'It cannot decide'),
    'product-teams': ('Shorter Loop can', 'It cannot'),
}

# ---------------------------------------------------------------- shared parts

DETAIL = APP + 'detail/'


def _det(rel, name, alt, w, h, cls=''):
    """A native-resolution detail cut from the raw 2880-wide capture (assets/images/app/detail/), light and dark."""
    tpl = '<img class="rl-img %s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
    return (tpl % (cls, 'w2-shot--light', rel, DETAIL, name, _a(alt), w, h)
            + tpl % (cls, 'w2-shot--dark', rel, DETAIL, name + '-dark', '', w, h))


def _det2x(rel, name, alt, w, h, cls=''):
    """A detail drawn at half its pixel size (2x), so close-ups cut from the same captures read at one scale on every screen."""
    pic = _det(rel, name, alt, w // 2, h // 2, cls)
    for n in (name, name + '-dark'):
        pic = pic.replace('%s.webp" alt=' % n, '%s.webp" srcset="%s%s%s.webp %dw" sizes="%dpx" alt=' % (n, rel, DETAIL, n, w, w // 2), 1)
    return pic


def _hero(d, piece, role, extra=''):
    crumb = d['crumb'].html() if d['crumb'] is not None else ''
    return ('<section class="rl-hero rl-hero--%s" aria-labelledby="rl-title"><div class="rl-wrap rl-hero__grid">'
            '<div class="rl-hero__text">%s<h1 id="rl-title" class="rl-hero__title">%s</h1>'
            '<p class="rl-hero__lede">%s</p><div class="rl-actions">%s</div>'
            '<p class="rl-hero__note">%s</p></div>'
            '<div class="rl-stage">%s%s</div></div></section>'
            % (role, crumb, _e(d['h1']), _e(d['lede']), d['ctas'].inner_html() if d['ctas'] is not None else '',
               _e(d['note']), piece, extra))


def _band(id_, inner, alt=False, cls=''):
    return ('<section class="rl-band%s %s" aria-labelledby="%s"><div class="rl-wrap">%s</div></section>'
            % (' rl-band--alt' if alt else '', cls, id_, inner))


def _h(id_, h2, lede, cls=''):
    return ('<div class="rl-head %s"><h2 id="%s" class="rl-h2">%s</h2>%s</div>'
            % (cls, id_, _e(h2), ('<p class="rl-lede">%s</p>' % _e(lede)) if lede else ''))


def _n(i):
    return '<span class="rl-num" aria-hidden="true">%d</span>' % i


# ---- the job, four ways ----

POLES = [  # product ops: "The job sits between systems, teams, and leadership." Each job by the side it serves.
    ('Systems', 'database', ['Product systems', 'Information flow']),
    ('Teams', 'users', ['Shared product language', 'Useful standards', 'Team usefulness']),
    ('Leadership', 'compass', ['Portfolio visibility']),
]


def _job_poles(d, s):
    (h2, lede), items = d['job']
    by = dict(items)
    cols = ''.join(
        '<div class="rl-pole"><p class="rl-pole__name"><span class="rl-pole__icon" aria-hidden="true">%s</span>%s</p><ul>%s</ul></div>'
        % (s(ic), _e(name), ''.join('<li><h3 class="rl-h3">%s</h3><p>%s</p></li>' % (_e(j), _e(by.get(j, ''))) for j in jobs if j in by))
        for name, ic, jobs in POLES)
    fig = ('<div class="rl-poles"><p class="rl-poles__hub"><span class="rl-poles__mark" aria-hidden="true">%s</span>Product Ops</p>'
           '<div class="rl-poles__cols">%s</div></div>' % (s('settings'), cols))
    return _band('rl-job', _h('rl-job', h2, lede, 'rl-head--wide') + fig, alt=True)


def _job_ring(d, s):
    """Product leaders: the six parts of the job as one cycle; the reader steps round it."""
    import math
    (h2, lede), items = d['job']
    n = len(items)
    tabs, panels = [], []
    for i, (a, b) in enumerate(items, 1):
        ang = math.radians(-90 + (i - 1) * 360 / n)
        x, y = 50 + 41 * math.cos(ang), 50 + 41 * math.sin(ang)
        tabs.append('<button type="button" role="tab" id="rl-ring-%d" aria-controls="rl-ringp-%d" aria-selected="%s" tabindex="%d" '
                    'class="rl-ring__node" style="--x:%.2f%%;--y:%.2f%%">%s<span>%s</span></button>'
                    % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, x, y, _n(i), _e(a)))
        panels.append('<div role="tabpanel" id="rl-ringp-%d" aria-labelledby="rl-ring-%d" class="rl-ring__panel"%s>'
                      '<h3 class="rl-h3">%s</h3><p>%s</p></div>' % (i, i, '' if i == 1 else ' hidden', _e(a), _e(b)))
    fig = ('<div class="rl-ring" data-w2-tabs data-w2-noauto data-tab="1"><div class="rl-ring__track" aria-hidden="true"></div>'
           '<div class="rl-ring__nodes" role="tablist" aria-label="The parts of the job">%s</div>'
           '<div class="rl-ring__centre">%s</div></div>' % (''.join(tabs), ''.join(panels)))
    return _band('rl-job', '<div class="rl-split rl-split--ring">%s%s</div>' % (_h('rl-job', h2, lede), fig), alt=True)


def _job_track(d, s, back):
    """Product managers: six stops on one line, and the line coming back to the start."""
    (h2, lede), items = d['job']
    lis = ''.join('<li class="rl-track__stop">%s<h3 class="rl-h3">%s</h3><p>%s</p></li>' % (_n(i), _e(a), _e(b))
                  for i, (a, b) in enumerate(items, 1))
    return _band('rl-job', _h('rl-job', h2, lede, 'rl-head--wide')
                 + '<div class="rl-track"><ol class="rl-track__stops">%s</ol>'
                   '<p class="rl-track__back"><span class="rl-track__arc" aria-hidden="true"></span>%s<span>%s</span></p></div>'
                 % (lis, s('rotate-ccw'), _e(back)), alt=True)


def _job_loop(d, s):
    (h2, lede), items = d['job']
    lis = ''.join('<li class="rl-loop__step"><span class="rl-loop__n" aria-hidden="true">%d</span>'
                  '<h3 class="rl-h3">%s</h3><p>%s</p></li>' % (i, _e(a), _e(b)) for i, (a, b) in enumerate(items, 1))
    return _band('rl-job', _h('rl-job', h2, lede, 'rl-head--wide') + '<ol class="rl-loop">%s</ol>' % lis, alt=True)


# ---- where it breaks: each role's own picture of the break, then the four breaks ----

def _break_list(items, keyed=False, cls=''):
    return '<ol class="rl-breaks %s">%s</ol>' % (cls, ''.join(
        '<li class="rl-break">%s<div><h3 class="rl-h3">%s</h3><p>%s</p></div></li>'
        % (_n(i) if keyed else '', _e(a), _e(b)) for i, (a, b) in enumerate(items, 1)))


def _sys_pill(name, rel, s, extra=''):
    in_icons = {'support': 'inbox', 'research': 'search', 'crm': 'users', 'analytics': 'activity',
                'product analytics': 'activity', 'customer feedback': 'message-square', 'design': 'pen-square'}
    logos = {'Jira': 'jira.svg', 'Azure DevOps': 'azure_devops.svg', 'Linear': 'linear.png'}
    if name in logos:
        mark = '<img src="%s%s%s" alt="" width="20" height="20" loading="lazy" decoding="async">' % (rel, LOGOS, logos[name])
    else:
        key = next((k for k in in_icons if name.lower().startswith(k)), None)
        mark = s(in_icons[key] if key else 'layers')
    return '<li class="rl-sys %s">%s<span>%s</span></li>' % (extra, mark, _e(name))


def _breaks_ops(d, rel, s):
    """The stack as it is: evidence on one side, delivery on the other, and what sits between kept by hand."""
    (h2, lede), items = d['breaks']
    st = d['stack']
    left, right = (st['cols'] + [('', []), ('', [])])[:2]
    mid = [(1, 'Objectives and roadmaps', 'pencil', 'Kept in step by hand'),
           (2, 'One discovery method for every team', 'lock', 'Process enforcement'),
           (3, 'Slides, spreadsheets and roadmap fields', 'copy', 'A second system of work'),
           (4, 'A dashboard that looks complete', 'layout-grid', 'No linked evidence behind it')]
    cards = ''.join('<li class="rl-limbo rl-limbo--%d">%s<p class="rl-limbo__name">%s%s</p><p class="rl-limbo__why">%s</p></li>'
                    % (i, _n(i), s(ic), _e(t), _e(w)) for i, t, ic, w in mid)
    fig = ('<figure class="rl-broken" aria-label="Where the product operating system breaks: what sits between the evidence systems and the delivery systems is kept by hand">'
           '<div class="rl-broken__col"><p class="rl-map__label">%s</p><ul class="rl-map__sys">%s</ul></div>'
           '<div class="rl-broken__gap" aria-hidden="true">%s</div>'
           '<ul class="rl-broken__mid">%s</ul>'
           '<div class="rl-broken__gap" aria-hidden="true">%s</div>'
           '<div class="rl-broken__col"><p class="rl-map__label">%s</p><ul class="rl-map__sys">%s</ul></div></figure>'
           % (_e(left[0]), ''.join(_sys_pill(x, rel, s) for x in left[1]), s('x'), cards, s('x'),
              _e(right[0]), ''.join(_sys_pill(x, rel, s) for x in right[1])))
    return _band('rl-breaks', _h('rl-breaks', h2, lede, 'rl-head--wide') + fig + _break_list(items, True, 'rl-breaks--grid'))


def _breaks_press(d, s):
    """Product leaders: the decision, and what is left of it by the time it reaches the portfolio review."""
    (h2, lede), items = d['breaks']
    layers = [('target', 'Objective', 'The outcome it is meant to change'),
              ('file-text', 'Evidence', 'Which evidence supports the opportunity'),
              ('help-circle', 'Assumptions', 'Which assumptions remain untested'),
              ('scale', 'Trade-off', 'Why it was chosen over another investment')]
    lis = ''.join('<li>%s<span class="rl-press__k">%s</span><span>%s</span></li>' % (s(ic), _e(k), _e(v)) for ic, k, v in layers)
    fig = ('<figure class="rl-press" data-press="open" aria-label="A product decision, and what a portfolio review sees of it">'
           '<div class="rl-seg" role="group" aria-label="Show">'
           '<button type="button" class="rl-seg__btn" aria-pressed="true" data-rl-press="open">The decision</button>'
           '<button type="button" class="rl-seg__btn" aria-pressed="false" data-rl-press="shut">What the review sees</button></div>'
           '<div class="rl-press__card"><div class="rl-press__layers"><ul>%s</ul></div>'
           '<div class="rl-press__row"><span class="rl-press__cell rl-press__cell--title">Guided onboarding</span>'
           '<span class="rl-pill rl-pill--success">On track</span>'
           '<span class="rl-press__cell">%sTarget date</span><span class="rl-press__cell">%sScore</span></div></div>'
           '<figcaption class="rl-press__cap">A title, a status, a target date, and perhaps a score: enough to track activity, '
           'not enough to judge whether the investment still makes sense.</figcaption></figure>'
           % (lis, s('clock'), s('star')))
    # the heading beside the decision it is about, then the four breaks across the page under them
    return _band('rl-breaks', '<div class="rl-split rl-split--press">%s%s</div>%s'
                 % (_h('rl-breaks', h2, lede), fig, _break_list(items, False, 'rl-breaks--grid rl-breaks--under')))


def _breaks_star(d, rel, s):
    """Product managers: every tool holds a slice, and the PM carries the context between them."""
    import math
    (h2, lede), items = d['breaks']
    ins = [('message-square', 'Feedback'), ('users', 'Interviews'), ('activity', 'Analytics'), ('landmark', 'Sales context')]
    outs = [('file-text', 'PRD'), ('roadmap', 'Roadmap item'), (None, 'Jira epic'), ('presentation', 'Stakeholder deck')]
    nodes, lines = [], []
    for side, group in ((-1, ins), (1, outs)):
        for j, (ic, label) in enumerate(group):
            ang = math.radians(180 - 54 + j * 36) if side < 0 else math.radians(-54 + j * 36)
            x, y = 50 + 40 * math.cos(ang), 50 + 42 * math.sin(ang)
            mark = s(ic) if ic else '<img src="%s%sjira.svg" alt="" width="16" height="16">' % (rel, LOGOS)
            nodes.append('<li class="rl-star__node rl-star__node--%s" style="--x:%.1f%%;--y:%.1f%%">%s<span>%s</span></li>'
                         % ('in' if side < 0 else 'out', x, y, mark, _e(label)))
            lines.append('<line x1="50" y1="50" x2="%.1f" y2="%.1f"/>' % (x, y))
    fig = ('<figure class="rl-star" aria-label="Feedback, interviews, analytics and sales context on one side; PRD, roadmap item, Jira epic and stakeholder deck on the other; the PM carries the context between them">'
           '<svg class="rl-star__lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">%s</svg>'
           '<ul class="rl-star__nodes">%s</ul>'
           '<p class="rl-star__pm"><span class="rl-star__mark" aria-hidden="true">%s</span>The PM, carrying the context</p></figure>'
           % (''.join(lines), ''.join(nodes), s('user')))
    # the heading sits over the four breaks, beside the star it describes
    return _band('rl-breaks', '<div class="rl-split rl-split--star"><div class="rl-star-side">%s%s</div>%s</div>'
                 % (_h('rl-breaks', h2, lede), _break_list(items, False, 'rl-breaks--tight'), fig))


def _breaks_relay(d, s):
    """Product teams: what is left of the evidence each time the work changes hands."""
    (h2, lede), items = d['breaks']
    steps = [('message-square', 'Interview', 'The original evidence, with its nuance', 3),
             ('file-text', 'Short insight', 'A summary of it', 2),
             ('inbox', 'Feature request', 'Detached from the source', 1),
             ('git-branch', 'Epic', 'What to build', 0)]
    lost = ['The nuance', 'The original evidence', 'The opportunity, the assumptions, the expected outcome']
    out = []
    for i, (ic, name, has, lines) in enumerate(steps):
        out.append('<li class="rl-relay__card" style="--lines:%d"><p class="rl-relay__name">%s%s</p><p class="rl-relay__has">%s</p>'
                   '<span class="rl-relay__lines" aria-hidden="true"></span></li>' % (lines, s(ic), _e(name), _e(has)))
        if i < len(lost):
            out.append('<li class="rl-relay__drop" aria-label="Lost on the way: %s">%s<span>%s</span></li>' % (_a(lost[i].lower()), s('x'), _e(lost[i])))
    fig = '<figure class="rl-relay" aria-label="From an interview to an epic: what is lost at each handoff"><ol>%s</ol></figure>' % ''.join(out)
    return _band('rl-breaks', _h('rl-breaks', h2, lede, 'rl-head--wide') + fig + _break_list(items, False, 'rl-breaks--grid'))


# ---- the stack, three ways ----

def _map(st, rel, s, cls=''):
    cols = st['cols']
    left = cols[0] if cols else ('', [])
    right = cols[1] if len(cols) > 1 else ('', [])
    core_name, objs = st['core']
    return ('<div class="rl-map %s">'
            '<div class="rl-map__col"><p class="rl-map__label">%s</p><ul class="rl-map__sys">%s</ul></div>'
            '<div class="rl-map__core"><p class="rl-map__name">%s</p><ol class="rl-map__objs">%s</ol></div>'
            '<div class="rl-map__col"><p class="rl-map__label">%s</p><ul class="rl-map__sys">%s</ul></div></div>'
            % (cls, _e(left[0]), ''.join(_sys_pill(x, rel, s) for x in left[1]), _e(core_name),
               ''.join('<li>%s</li>' % _e(o) for o in objs), _e(right[0]), ''.join(_sys_pill(x, rel, s) for x in right[1])))


def _stack_map(d, rel, s):
    st = d['stack']
    h2, lede = st['head']
    return _band('rl-stack', _h('rl-stack', h2, lede, 'rl-head--wide') + _map(st, rel, s)
                 + '<p class="rl-body rl-stack__body">%s</p>' % _e(st['body']))


def _stack_layers(d, rel, s):
    """Product leaders: the portfolio view in the middle layer, between the inputs above and delivery below."""
    st = d['stack']
    h2, lede = st['head']
    cols = st['cols']
    left = cols[0] if cols else ('', [])
    right = cols[1] if len(cols) > 1 else ('', [])
    core_name, objs = st['core']
    chain = ''.join('<li>%s</li>' % _e(o) for o in objs)
    fig = ('<div class="rl-strata">'
           '<div class="rl-strata__row"><p class="rl-map__label">%s</p><ul class="rl-strata__sys">%s</ul></div>'
           '<div class="rl-strata__core"><p class="rl-map__name">%s</p><ol class="rl-strata__chain">%s</ol></div>'
           '<div class="rl-strata__row"><p class="rl-map__label">%s</p><ul class="rl-strata__sys">%s</ul></div></div>'
           % (_e(left[0]), ''.join(_sys_pill(x, rel, s) for x in left[1]), _e(core_name), chain,
              _e(right[0]), ''.join(_sys_pill(x, rel, s) for x in right[1])))
    return _band('rl-stack', '<div class="rl-split rl-split--strata"><div>%s<p class="rl-body">%s</p></div>%s</div>'
                 % (_h('rl-stack', h2, lede), _e(st['body']), fig))


def _stack_tabs(d, rel, s):
    """Product managers: the tools as the browser tabs a PM switches between, Shorter Loop the one holding the context."""
    st = d['stack']
    h2, lede = st['head']
    cols = st['cols']
    left = cols[0] if cols else ('', [])
    right = cols[1] if len(cols) > 1 else ('', [])
    core_name, objs = st['core']

    def tab(name, on=False):
        return _sys_pill(name, rel, s, 'rl-btab' + (' rl-btab--on' if on else ''))
    strip = ''.join(tab(x) for x in left[1]) + tab(core_name, True) + ''.join(tab(x) for x in right[1])
    fig = ('<figure class="rl-browser" aria-label="%s, %s and %s: the tabs a PM switches between">'
           '<div class="rl-browser__bar" aria-hidden="true"><span></span><span></span><span></span></div>'
           '<ul class="rl-browser__tabs">%s</ul>'
           '<div class="rl-browser__page"><p class="rl-browser__label">%s</p><ol class="rl-browser__chain">%s</ol>'
           '<p class="rl-browser__ends"><span>%s%s</span><span>%s%s</span></p></div></figure>'
           % (_a(left[0]), _a(core_name), _a(right[0]), strip, _e(core_name),
              ''.join('<li>%s</li>' % _e(o) for o in objs), s('arrow-left'), _e(left[0]), _e(right[0]), s('arrow-right')))
    return _band('rl-stack', _h('rl-stack', h2, lede, 'rl-head--wide') + fig + '<p class="rl-body rl-stack__body">%s</p>' % _e(st['body']))


# ---- the people around the role, four ways ----

SEAT_ICONS = {'product managers': 'user', 'product leaders': 'compass', 'product ops': 'settings',
              'engineering': 'git-branch', 'customer-facing teams': 'message-square', 'executives': 'landmark',
              'design and research': 'pen-square'}


def _around(d, s, kind):
    (h2, lede), items = d['around']
    if kind == 'rows':
        rows = ''.join('<div class="rl-seat"><dt><span class="rl-seat__icon" aria-hidden="true">%s</span>%s</dt><dd>%s</dd></div>'
                       % (s(SEAT_ICONS.get(a.lower(), 'user')), _e(a), _e(b)) for a, b in items)
        body = '<div class="rl-split rl-split--around">%s<dl class="rl-seats">%s</dl></div>' % (_h('rl-around', h2, lede), rows)
    elif kind == 'strip':
        cols = ''.join('<div class="rl-strip__col"><dt><span class="rl-seat__icon" aria-hidden="true">%s</span>%s</dt><dd>%s</dd></div>'
                       % (s(SEAT_ICONS.get(a.lower(), 'user')), _e(a), _e(b)) for a, b in items)
        body = _h('rl-around', h2, lede, 'rl-head--wide') + '<dl class="rl-strip">%s</dl>' % cols
    elif kind == 'handoff':
        rows = ''.join('<div class="rl-hand"><dt>%s<span class="rl-seat__icon" aria-hidden="true">%s</span>%s</dt><dd>%s</dd></div>'
                       % ('<span class="rl-hand__line" aria-hidden="true"></span>', s(SEAT_ICONS.get(a.lower(), 'user')), _e(a), _e(b))
                       for a, b in items)
        body = ('<div class="rl-split rl-split--around">%s<div class="rl-hands"><p class="rl-hands__from">%sYour product context</p>'
                '<dl>%s</dl></div></div>' % (_h('rl-around', h2, lede), s('layers'), rows))
    else:  # quad: four functions round one context
        cells = ''.join('<div class="rl-quad__cell rl-quad__cell--%d"><dt><span class="rl-seat__icon" aria-hidden="true">%s</span>%s</dt><dd>%s</dd></div>'
                        % (i, s(SEAT_ICONS.get(a.lower(), 'user')), _e(a), _e(b)) for i, (a, b) in enumerate(items[:4], 1))
        body = (_h('rl-around', h2, lede, 'rl-head--wide')
                + '<div class="rl-quad"><dl class="rl-quad__grid">%s</dl><p class="rl-quad__hub" aria-hidden="true">%s<span>Shared product context</span></p></div>'
                % (cells, s('layers')))
    return _band('rl-around', body, alt=True)


# ---- Sage ----

def _ask(sg, s, rel, cls=''):
    """Sage's answer as the app shows it: the question, the answer, the sources it read."""
    srcs = ''.join('<li>%s%s</li>' % (s('file-text'), _e(x)) for x in sg['sources'])
    return ('<article class="rl-ask %s" aria-label="An example Sage answer">'
            '<p class="rl-ask__q">%s</p>'
            '<div class="rl-ask__a"><p class="rl-ask__who">%sSage</p><p>%s</p></div>'
            '<div class="rl-ask__src"><p class="rl-ask__src-title">Sources</p><ul>%s</ul></div></article>'
            % (cls, _e(sg['prompt']), s('sparkles'), _e(sg['answer']), srcs))


def _sage(d, s, rel, picture):
    sg = d['sage']
    h2, lede = sg['head']
    return _band('rl-sage', '<div class="rl-split rl-split--sage">%s<div class="rl-sage__stage">%s</div></div>'
                 % (_h('rl-sage', h2, lede), picture))


# ---- the honest limit and the product underneath, in one ledger ----

# the product underneath: where each capability is shown in full, and the FlowDesk screen that holds it
CAP_LINK = [
    ('sage', 'sage/index.html', 'sage-top'),
    ('engineering integrations', 'capabilities/integrations/index.html', 'integrations'),
    ('connected toolchain', 'capabilities/integrations/index.html', 'integrations'),
    ('connected execution', 'capabilities/deliver/index.html', 'backlog'),
    ('feedback and research', 'capabilities/feedback/index.html', 'feedback'),
    ('feedback and opportunities', 'capabilities/feedback/index.html', 'feedback'),
    ('opportunities and evidence', 'capabilities/discover/index.html', 'opportunities'),
    ('opportunity solution trees', 'capabilities/strategize/index.html', 'strategy-tree'),
    ('assumption', 'capabilities/discover/index.html', 'assumptions'),
    ('prioritization and roadmaps', 'capabilities/roadmap/index.html', 'roadmap'),
    ('objectives and portfolio roadmap', 'capabilities/roadmap/index.html', 'roadmap'),
    ('cross-product', 'capabilities/roadmap/index.html', 'objectives'),
    ('prds', 'capabilities/collaboration/index.html', 'prds'),
    ('shared product model', 'capabilities/strategize/index.html', 'strategy-tree'),
]
SCREEN_ALT = {
    'sage-top': 'Sage in the FlowDesk demo product answering “Which roadmap items rest on assumptions that no evidence backs yet, and what should we test first?”, with a table of roadmap items, the assumption behind each and what the evidence says.',
    'integrations': 'The integrations catalog in the FlowDesk demo product: 103 apps in categories such as issue trackers and delivery, support and feedback, research and surveys, CRM and sales, and product analytics.',
    'backlog': 'The product backlog in the FlowDesk demo product: epics EP-1 to EP-5, each with its status.',
    'feedback': 'Feedback in the FlowDesk demo product: totals, then feedback items such as “Two agents sent different answers to one customer”, each tagged idea or pain point with the customer who raised it.',
    'opportunities': 'Opportunities on the strategy board of the FlowDesk demo product: OPP-1 to OPP-5, each with its team, status and revenue impact.',
    'strategy-tree': 'The strategy builder in the FlowDesk demo product: objectives at the top, the opportunities under them, then solutions, experiments and backlog items.',
    'assumptions': 'The Assumptions page in the FlowDesk demo product: Sage’s suggested assumptions, four counts of what to test first, and the table where one assumption reads Evidence disagrees.',
    'roadmap': 'The FlowDesk 2026 roadmap in the demo product: Now, Next and Later lanes by objective, holding opportunities and epics.',
    'objectives': 'Objectives on the strategy board of the FlowDesk demo product: OBJ-1 to OBJ-3, each with its team and alignment.',
    'prds': 'The PRDs list in the FlowDesk demo product: three published PRDs, each with its opportunity and persona.',
}


# the close-up each capability row shows (native crops, drawn at 2x)
SCREEN_DET = {
    'sage-top': ('roles-sage-table', 'Close up, a Sage answer in the FlowDesk demo product: the table “Roadmap items and the assumptions behind '
                 'them”, with what the evidence says for each, such as “Sources conflict on the baseline.”', 1415, 590),
    'integrations': ('roles-integrations-apps', 'Close up, the integrations catalog in the FlowDesk demo product: 37 apps available to connect, '
                     'such as Aha!, airfocus, Amplitude and Asana, each with how it syncs.', 2102, 635),
    'backlog': ('outcomes-backlog-keys', 'Close up, the product backlog in the FlowDesk demo product: epics EP-1 to EP-5, such as '
                'Retrieval-augmented deflection pipeline.', 1060, 512),
    'feedback': ('outcomes-feedback-pair', 'Close up, feedback in the FlowDesk demo product: “Two agents sent different answers to one customer” '
                 'and “Deflection engine quoted the wrong refund policy”, each a pain point with the customer who raised it.', 1337, 520),
    'opportunities': ('outcomes-opps-keys', 'Close up, the opportunities in the FlowDesk demo product: OPP-1 to OPP-5, such as “Stop two agents '
                      'answering the same customer”.', 1337, 515),
    'strategy-tree': ('roles-tree-branch', 'Close up, the strategy builder in the FlowDesk demo product: opportunity OPP-1 with its opportunity '
                      'score, the solution SOL-1 under it with its RICE score, and under that its backlog items and experiment EXP-1.', 865, 900),
    'assumptions': ('roles-assumption-rows', 'Close up, the Assumptions page in the FlowDesk demo product: six to test first, and the table, where '
                    '“We can raise the deflection rate from 28% to 45% while average CSAT stays at or above 4.2/5” reads Evidence disagrees.',
                    1330, 772),
    'roadmap': ('outcomes-roadmap-now-next', 'Close up, the FlowDesk 2026 roadmap in the demo product: the Deflection quality lane, with EP-1 in '
                'Now and OPP-4 and EP-5 in Next.', 1866, 570),
    'objectives': ('outcomes-objectives-keys', 'Close up, the objectives in the FlowDesk demo product: OBJ-1 Increase the AI deflection rate, '
                   'OBJ-2 Reduce the time it takes an agent to resolve a ticket, OBJ-3 Keep CSAT at or above 4.2 as automation grows.', 1536, 343),
    'prds': ('roles-prds-keys', 'Close up, the PRDs list in the FlowDesk demo product: three published PRDs, such as PRD-FD0332 Proactive '
             'CSAT alerting.', 1826, 423),
}
ONE_X = {'roles-tree-branch'}


def _ledger(d, role, rel, s):
    h2, _p = d['limit']
    can, cannot, last = LIMITS[role]
    w_can, w_not = LIMIT_WORDS[role]
    (uh, ulede), items = d['under']
    rows, shots = [], []
    for i, (a, b) in enumerate(items, 1):
        href, shot = next(((h, sc) for k, h, sc in CAP_LINK if k in a.lower()), ('', 'roadmap'))
        name = ('<a class="rl-cap__link" href="%s%s">%s%s</a>' % (rel, href, _e(a), s('arrow-right'))) if href else _e(a)
        rows.append('<li class="rl-cap%s" data-rl-cap="%d"><p class="rl-cap__name">%s</p><p class="rl-cap__text">%s</p></li>'
                    % (' is-on' if i == 1 else '', i, name, _e(b)))
        name_, alt_, w_, h_ = SCREEN_DET[shot]
        # the strategy canvas is captured at 60% zoom: its close-up stays at 1x
        pic = _det(rel, name_, alt_, w_, h_, 'rl-img--tree') if name_ in ONE_X else _det2x(rel, name_, alt_, w_, h_)
        shots.append('<div class="rl-explore__shot rl-explore__shot--%d%s"><div class="rl-explore__win">%s</div></div>'
                     % (i, ' is-on' if i == 1 else '', pic))
    ledger = ('<div class="rl-ledger"><div class="rl-ledger__side rl-ledger__side--can"><p class="rl-ledger__label">%s%s</p>'
              '<ul class="rl-ledger__can">%s</ul></div>'
              '<div class="rl-ledger__side rl-ledger__side--not"><p class="rl-ledger__label">%s%s</p><ul class="rl-ledger__not">%s</ul>%s</div></div>'
              % (s('check'), _e(w_can), ''.join('<li>%s<span>%s</span></li>' % (s('check'), _e(x)) for x in can), s('user'), _e(w_not),
                 ''.join('<li>%s</li>' % _e(x) for x in cannot),
                 ('<p class="rl-ledger__last">%s</p>' % _e(last)) if last != h2 else ''))
    # the words beside the screen of the capability in focus; the capabilities as a row of cards under both
    explore = ('<div class="rl-explore rl-explore--n%d" data-cap="1"><div class="rl-explore__text"><h3 class="rl-h3 rl-explore__title">%s</h3>'
               '<p class="rl-body">%s</p></div>'
               '<div class="rl-explore__frame" aria-hidden="false">%s</div><ul class="rl-caps">%s</ul></div>'
               % (len(rows), _e(uh), _e(ulede), ''.join(shots), ''.join(rows)))
    return _band('rl-limit', _h('rl-limit', h2, '', 'rl-head--wide') + ledger + explore, alt=True)


# ---------------------------------------------------------------- product ops

def _ops(d, rel, s):
    sg = d['sage']
    # the check: each finding of Sage's answer drawn as the connection that broke
    ans = re.split(r'(?<=\.)\s+', sg['answer'])
    first = ans[0] if ans else ''
    finds = ans[1:4]
    last = ' '.join(ans[4:])
    src = [x.split('·') for x in sg['sources']]

    def node(label, icon, cls=''):
        return '<span class="rl-node %s">%s<span>%s</span></span>' % (cls, s(icon), _e(label))

    jira = '<img src="%s%sjira.svg" alt="" width="16" height="16">' % (rel, LOGOS)
    chains = [
        node('Customer evidence', 'inbox', 'rl-node--missing') + '<span class="rl-link rl-link--broken" aria-hidden="true">%s</span>' % s('x')
        + '<span class="rl-node rl-node--pair">%s<span>Roadmap initiative</span><span class="rl-node__x2">×2</span></span>' % s('roadmap'),
        node('Opportunity', 'lightbulb', 'rl-node--missing') + '<span class="rl-link rl-link--broken" aria-hidden="true">%s</span>' % s('x')
        + node('Product objective', 'target') + '<span class="rl-link" aria-hidden="true"></span>' + node('Delivery work', 'git-branch'),
        '<span class="rl-node">%s<span>Jira delivery status</span></span>' % jira
        + '<span class="rl-link rl-link--dup" aria-hidden="true"></span>'
        + node('Roadmap status, typed by hand', 'pencil', 'rl-node--warn'),
    ]
    rows = ''.join(
        '<li class="rl-gap rl-check__later rl-check__later--%d"><div class="rl-chain" aria-hidden="true">%s</div>'
        '<p class="rl-gap__what">%s</p><p class="rl-gap__src">%s<span>%s</span><span class="rl-gap__tag">%s</span></p></li>'
        % (i + 1, chains[i], _e(finds[i] if i < len(finds) else ''), s('file-text'),
           _e(src[i][0].strip() if i < len(src) else ''), _e(src[i][1].strip() if i < len(src) and len(src[i]) > 1 else ''))
        for i in range(3))
    piece = ('<figure class="rl-check" aria-label="Sage checks the product operating model across teams">'
             '<p class="rl-check__q">%s</p>'
             '<div class="rl-check__a rl-check__later rl-check__later--0"><span class="rl-mark" aria-hidden="true">%s</span><p>%s</p></div>'
             '<ol class="rl-check__rows">%s</ol>'
             '<p class="rl-check__foot rl-check__later rl-check__later--4">%s</p></figure>'
             % (_e(sg['prompt']), s('sparkles'), _e(first), rows, _e(last)))
    extra = ('<p class="rl-stage__foot"><button type="button" class="rl-replay" data-w2-replay="rl-check">%sRun the check again</button></p>'
             % s('rotate-ccw'))
    H = [_hero(d, piece, 'ops', extra)]
    H.append(_job_poles(d, s))
    H.append(_breaks_ops(d, rel, s))

    # the shared layer and the stack, one section: the same map, mended; then the catalog with its categories close up
    (h2, lede), items = d['mech']
    st = d['stack']
    sh2, slede = st['head']
    moves = ''.join('<li><h3 class="rl-h3">%s%s</h3><p>%s</p></li>' % (_n(i), _e(a), _e(b)) for i, (a, b) in enumerate(items, 1))
    pair = ('<figure class="rl-loupe rl-loupe--cats"><div class="rl-loupe__win">%s</div>'
            '<div class="rl-loupe__lens">%s</div></figure>'
            % (_img(rel, 'integrations', SCREEN_ALT['integrations']),
               _det(rel, 'roles-integrations-cats', 'Close up, the integrations catalog’s categories in the FlowDesk demo product: '
                    'all apps 103, issue trackers and delivery 9, support and feedback 9, research and surveys 6, CRM and sales 4, '
                    'product analytics 6, and more.', 460, 1320)))
    H.append(_band('rl-mech', _h('rl-mech', h2, lede, 'rl-head--wide') + _map(st, rel, s, 'rl-map--mended')
                   + '<ol class="rl-moves">%s</ol>' % moves
                   + '<div class="rl-split rl-split--stack"><div><h3 class="rl-h3 rl-statement">%s</h3><p class="rl-body">%s</p>'
                     '<p class="rl-body">%s</p></div>%s</div>' % (_e(sh2), _e(slede), _e(st['body']), pair), alt=True))
    H.append(_around(d, s, 'rows'))

    # Sage, by scope: shared objects cross products, raw feedback and research stay inside each one
    prods = ''.join(
        '<div class="rl-scope__prod rl-scope__prod--%d"><p class="rl-scope__name">%s%s</p>'
        '<ul class="rl-scope__raw"><li>%sRaw feedback</li><li>%sResearch</li></ul></div>'
        % (i, s('box'), n, s('lock'), s('lock')) for i, n in enumerate(('One product', 'Another product'), 1))
    scope = ('<figure class="rl-scope" aria-labelledby="rl-scope-cap">'
             '<div class="rl-scope__grid">%s<div class="rl-scope__band"><p class="rl-scope__label">%sPortfolio view</p>'
             '<ul class="rl-scope__shared"><li>Themes</li><li>Objectives</li><li>Roadmap investments</li><li>Delivery state</li></ul></div></div>'
             '<figcaption id="rl-scope-cap" class="rl-scope__cap"><span class="rl-key rl-key--shared">Shared product objects: compared across products</span>'
             '<span class="rl-key rl-key--raw">Raw feedback and research: stay inside each product</span></figcaption></figure>'
             % (prods, s('layers')))
    H.append(_sage(d, s, rel, scope))
    H.append(_ledger(d, 'product-ops', rel, s))
    return H


# ---------------------------------------------------------------- product leaders

LEAD_ROWS = [  # from the page's own Sage answer: what a status field shows, and what changed underneath
    ('Guided onboarding', [('success', 'Strong evidence for the opportunity'),
                           ('warning', 'Still depends on an untested activation assumption')]),
    ('Enterprise reporting', [('info', 'New customer evidence broadens the problem beyond CSV export')]),
    ('Permissions overhaul', [('success', 'Progressing in delivery'),
                              ('warning', 'Part of its scope no longer maps to the activation objective')]),
]



def _leaders(d, rel, s):
    sg = d['sage']
    tone_icon = {'success': 'check-circle', 'warning': 'alert-triangle', 'info': 'inbox'}
    rows = ''.join(
        '<li class="rl-inv"><div class="rl-inv__head"><p class="rl-inv__name">%s</p>'
        '<span class="rl-pill rl-pill--success rl-inv__status">On track</span>'
        '<span class="rl-pill rl-pill--warning rl-inv__flag">Review</span></div>'
        '<div class="rl-inv__why"><ul>%s</ul></div></li>'
        % (_e(n), ''.join('<li class="rl-why rl-why--%s">%s<span>%s</span></li>' % (t, s(tone_icon[t]), _e(w)) for t, w in why))
        for n, why in LEAD_ROWS)
    last = re.split(r'(?<=\.)\s+', sg['answer'])[-1]
    piece = ('<figure class="rl-port" data-view="status" aria-label="Three product investments, by status and by reasoning">'
             '<div class="rl-port__bar"><p class="rl-port__title">%sProduct investments</p>'
             '<div class="rl-seg" role="group" aria-label="Show the portfolio by">'
             '<button type="button" class="rl-seg__btn" aria-pressed="true" data-rl-view="status">Status</button>'
             '<button type="button" class="rl-seg__btn" aria-pressed="false" data-rl-view="reasoning">Reasoning</button></div></div>'
             '<ul class="rl-port__rows">%s</ul>'
             '<p class="rl-port__foot" aria-live="polite"><span class="rl-port__foot-status">Every status field reads on track.</span>'
             '<span class="rl-port__foot-why">%s</span></p></figure>'
             % (s('layers'), rows, _e(last)))
    H = [_hero(d, piece, 'leaders')]
    H.append(_job_ring(d, s))
    H.append(_breaks_press(d, s))

    # three ways to inspect the portfolio, each a close-up that changes with the tab
    (h2, lede), items = d['mech']
    shots = [_det(rel, *SCREEN_DET['strategy-tree'], cls='rl-img--tree'),
             _det2x(rel, 'roles-versions-bets', 'Close up, versions in the FlowDesk demo product: four active bets, none waiting for '
                    'results, and each version listed under the solution it carries, such as VER-204 AI deflection engine v2 (RAG).', 1550, 870),
             _det2x(rel, *SCREEN_DET['assumptions'])]
    tabs = ''.join(
        '<button type="button" role="tab" id="rl-in-%d" aria-controls="rl-inp-%d" aria-selected="%s" tabindex="%d" class="rl-tab">'
        '%s<span class="rl-tab__title">%s</span></button>'
        '<div role="tabpanel" id="rl-inp-%d" aria-labelledby="rl-in-%d" class="rl-tab__panel"%s><p>%s</p></div>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _n(i), _e(a), i, i, '' if i == 1 else ' hidden', _e(b))
        for i, (a, b) in enumerate(items, 1))
    frames = ''.join('<div class="rl-screens__shot rl-screens__shot--%d"><div class="rl-screens__win">%s</div></div>' % (i, pic)
                     for i, pic in enumerate(shots, 1))
    H.append(_band('rl-mech', _h('rl-mech', h2, lede, 'rl-head--wide')
                   + '<div class="rl-screens" data-w2-tabs data-w2-noauto data-tab="1"><div class="rl-screens__tabs" role="tablist" aria-label="Ways to inspect the portfolio">%s</div>'
                     '<div class="rl-screens__frame">%s</div></div>' % (tabs, frames), alt=True))
    H.append(_stack_layers(d, rel, s))
    H.append(_around(d, s, 'strip'))
    pic = ('<div class="rl-over">%s<div class="rl-over__back">%s</div></div>'
           % (_ask(sg, s, rel), _det(rel, 'roles-sage-table', 'Close up, a real Sage answer in the FlowDesk demo product: the table “Roadmap items '
                                     'and the assumptions behind them”, with each roadmap item, the assumption Sage read into it and what the evidence says, '
                                     'such as “Sources conflict on the baseline.”', 1415, 590)))
    H.append(_sage(d, s, rel, pic))
    H.append(_ledger(d, 'product-leaders', rel, s))
    return H


# ---------------------------------------------------------------- product managers

PM_CTX = [  # the context Sage drafts from, in the page's own words
    ('obj', 'target', 'Activation objective'),
    ('opp', 'lightbulb', 'Onboarding opportunity'),
    ('int', 'message-square', '5 customer interviews'),
    ('fun', 'activity', 'Activation funnel'),
    ('use', 'flask', 'Guided setup usability test'),
]



def _pm(d, rel, s):
    sg = d['sage']

    def ref(k):
        ic, label = next((i, l) for kk, i, l in PM_CTX if kk == k)
        return '<span class="rl-ref rl-ref--%s">%s%s</span>' % (k, s(ic), _e(label))

    unknown = 'Whether guidance improves activation rather than simply making the flow easier to complete.'
    jira = '<img src="%s%sjira.svg" alt="" width="16" height="16">' % (rel, LOGOS)
    arts = [
        ('PRD', '<div class="rl-doc"><p class="rl-doc__kind">%sPRD</p><p class="rl-doc__title">Guided onboarding experiment</p>'
                '<dl class="rl-doc__fields"><div class="rl-f"><dt>Objective</dt><dd>%s</dd></div>'
                '<div class="rl-f"><dt>Problem</dt><dd>%s</dd></div>'
                '<div class="rl-f"><dt>Evidence</dt><dd>%s%s%s</dd></div>'
                '<div class="rl-f rl-f--flag"><dt>%sStill untested</dt><dd>%s</dd></div>'
                '<div class="rl-f"><dt>Scope</dt><dd>The first version as an experiment rather than a full rollout.</dd></div></dl></div>'
                % (s('file-text'), ref('obj'), ref('opp'), ref('int'), ref('fun'), ref('use'), s('alert-triangle'), _e(unknown))),
        ('Roadmap item', '<div class="rl-doc"><p class="rl-doc__kind">%sRoadmap: Now</p>'
                         '<div class="rl-card"><p class="rl-doc__title">Guided onboarding experiment</p>'
                         '<dl class="rl-doc__fields"><div class="rl-f"><dt>Objective</dt><dd>%s</dd></div>'
                         '<div class="rl-f"><dt>Opportunity</dt><dd>%s</dd></div>'
                         '<div class="rl-f"><dt>Evidence</dt><dd>%s%s%s</dd></div>'
                         '<div class="rl-f rl-f--flag"><dt>%sAssumption</dt><dd>One important assumption remains untested.</dd></div></dl></div></div>'
                         % (s('roadmap'), ref('obj'), ref('opp'), ref('int'), ref('fun'), ref('use'), s('alert-triangle'))),
        ('Jira epic', '<div class="rl-doc"><p class="rl-doc__kind">%sJira epic</p><p class="rl-doc__title">Guided onboarding experiment</p>'
                      '<dl class="rl-doc__fields"><div class="rl-f"><dt>Why this work</dt><dd>%s%s</dd></div>'
                      '<div class="rl-f"><dt>Tested by</dt><dd>%s</dd></div>'
                      '<div class="rl-f rl-f--flag"><dt>%sSuccess criteria</dt><dd>%s</dd></div></dl></div>'
                      % (jira, ref('obj'), ref('opp'), ref('use'), s('alert-triangle'), _e(unknown))),
        ('Stakeholder update', '<div class="rl-doc"><p class="rl-doc__kind">%sUpdate</p><p class="rl-doc__title">Guided onboarding: where we are</p>'
                               '<div class="rl-doc__prose"><p>We are scoping the first version as an experiment rather than a full rollout. '
                               'It is grounded in the %s, the %s, %s, %s and %s.</p>'
                               '<p class="rl-f--flag-line">%sStill untested: %s</p></div></div>'
                               % (s('mail'), ref('obj'), ref('opp'), ref('int'), ref('fun'), ref('use'), s('alert-triangle'), _e(unknown[0].lower() + unknown[1:]))),
    ]
    tabs = ''.join('<button type="button" role="tab" id="rl-art-%d" aria-controls="rl-artp-%d" aria-selected="%s" tabindex="%d" class="rl-seg__btn">%s</button>'
                   % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _e(n)) for i, (n, _h_) in enumerate(arts, 1))
    panels = ''.join('<div role="tabpanel" id="rl-artp-%d" aria-labelledby="rl-art-%d" class="rl-art__panel"%s>%s</div>'
                     % (i, i, '' if i == 1 else ' hidden', h) for i, (_n, h) in enumerate(arts, 1))
    ctx = ''.join('<li class="rl-ctx rl-ctx--%s">%s<span>%s</span></li>' % (k, s(i), _e(l)) for k, i, l in PM_CTX)
    piece = ('<figure class="rl-art" data-w2-tabs data-w2-noauto data-tab="1" aria-label="One product context, four artifacts">'
             '<div class="rl-art__ctx"><p class="rl-art__label">The context, kept once</p><ul>%s</ul></div>'
             '<div class="rl-art__main"><div class="rl-seg rl-seg--tabs" role="tablist" aria-label="Artifacts drawn from it">%s</div>%s</div>'
             '</figure>' % (ctx, tabs, panels))
    H = [_hero(d, piece, 'pm')]
    H.append(_job_track(d, s, 'The next decision starts from what the team now knows'))
    H.append(_breaks_star(d, rel, s))

    # from evidence to artifact: three strips of the real screens, each the part the sentence is about, at full size
    (h2, lede), items = d['mech']
    strips = [('roles-feedback-issues', 2077, 500, 'Close up, Feedback in the FlowDesk demo product: “Two agents sent different answers to one customer” '
               'and “Deflection engine quoted the wrong refund policy”, each a pain point with the customer who raised it.'),
              ('roles-assumptions-suggest', 2675, 375, 'Close up, the Assumptions page in the FlowDesk demo product: Sage suggests 52 assumptions '
               'from the roadmap, opportunities and personas, each with where it was found, Dismiss and Add as assumption.'),
              ('roles-prds-rows', 2677, 350, 'Close up, the PRDs list in the FlowDesk demo product: three published PRDs, each with its '
               'opportunity, such as OPP-1, and its persona, such as The Support Lead.')]
    lis = ''.join('<li class="rl-pipe__step"><div class="rl-pipe__text">%s<h3 class="rl-h3">%s</h3><p>%s</p></div>'
                  '<figure class="rl-pipe__shot">%s</figure></li>'
                  % (_n(i), _e(a), _e(b), _det(rel, n, alt, w, h_)) for i, ((n, w, h_, alt), (a, b)) in enumerate(zip(strips, items), 1))
    H.append(_band('rl-mech', _h('rl-mech', h2, lede, 'rl-head--wide') + '<ol class="rl-pipe">%s</ol>' % lis, alt=True))
    H.append(_stack_tabs(d, rel, s))
    H.append(_around(d, s, 'handoff'))
    pic = ('<div class="rl-over">%s<div class="rl-over__back">%s</div></div>'
           % (_ask(sg, s, rel), _det(rel, 'roles-prds-head', 'Close up, the PRDs page in the FlowDesk demo product: product requirement '
                                     'documents drafted from an opportunity, a persona and a solution outline, three of them published, such as '
                                     'PRD-FD0332 Proactive CSAT alerting.', 1350, 800)))
    H.append(_sage(d, s, rel, pic))
    H.append(_ledger(d, 'product-managers', rel, s))
    return H


# ---------------------------------------------------------------- product teams

def _teams(d, rel, s):
    sg = d['sage']
    src = sg['sources']   # Workspace admin interviews, Session recordings, Guided setup prototype, Engineering dependency note

    def leaf(text, icon, seats, cls=''):
        return ('<div class="rl-leaf %s" data-seat="%s">%s<span>%s</span></div>' % (cls, seats, s(icon), _e(text)))

    seats = [('all', 'Whole team'), ('pm', 'Product'), ('design', 'Design and research'), ('eng', 'Engineering')]
    btns = ''.join('<button type="button" class="rl-seg__btn" aria-pressed="%s" data-rl-seat="%s">%s</button>'
                   % ('true' if k == 'all' else 'false', k, _e(n)) for k, n in seats)
    piece = ('<figure class="rl-tree" data-seat="all" aria-label="What the team agrees on and still disagrees about, before building">'
             '<div class="rl-tree__bar"><p class="rl-tree__title">Look at it as</p><div class="rl-seg" role="group" aria-label="Look at it as">%s</div></div>'
             '<div class="rl-tree__body">'
             '<div class="rl-tnode rl-tnode--root" data-seat="pm design eng"><span class="rl-pill rl-pill--success">Agreed</span>'
             '<p>Workspace admins experience setup friction</p></div>'
             '<div class="rl-tree__fork" aria-hidden="true"></div>'
             '<div class="rl-tree__cols">'
             '<div class="rl-tree__col"><div class="rl-tnode" data-seat="pm design"><span class="rl-pill rl-pill--warning">Explanation 1</span>'
             '<p>Uncertainty about configuration order</p></div>%s%s</div>'
             '<div class="rl-tree__col"><div class="rl-tnode" data-seat="pm eng"><span class="rl-pill rl-pill--warning">Explanation 2</span>'
             '<p>Repeated permission errors</p></div>%s%s</div>'
             '</div></div>'
             '<p class="rl-tree__next" data-seat="pm design eng">%sSeparate those assumptions before treating the initiative as one solution.</p>'
             '</figure>'
             % (btns,
                leaf(src[0] if src else 'Workspace admin interviews', 'message-square', 'design'),
                leaf((src[2] if len(src) > 2 else 'Guided setup prototype') + ': addresses this one', 'pen-square', 'design pm', 'rl-leaf--sol'),
                leaf(src[1] if len(src) > 1 else 'Session recordings', 'monitor', 'design eng'),
                leaf((src[3] if len(src) > 3 else 'Engineering dependency note') + ': the permissions dependency would remain', 'git-branch', 'eng pm', 'rl-leaf--dep'),
                s('arrow-right')))
    H = [_hero(d, piece, 'teams')]
    H.append(_job_loop(d, s))
    H.append(_breaks_relay(d, s))

    # the strategy builder with three pins, and the pinned branch magnified beside it
    (h2, lede), items = d['mech']
    pins = [(31, 40.5), (31, 58.5), (38, 79)]
    pin_html = ''.join('<span class="rl-pin" style="--px:%.1f%%;--py:%.1f%%" aria-hidden="true">%d</span>' % (x, y, i)
                       for i, (x, y) in enumerate(pins, 1))
    lis = ''.join('<li><span class="rl-pin rl-pin--key" aria-hidden="true">%d</span><div><h3 class="rl-h3">%s</h3><p>%s</p></div></li>'
                  % (i, _e(a), _e(b)) for i, (a, b) in enumerate(items, 1))
    shot = ('<figure class="rl-pinned"><div class="rl-pinned__frame">%s%s<span class="rl-pinned__ring" aria-hidden="true"></span></div>'
            '<div class="rl-pinned__lens">%s</div></figure>'
            % (_img(rel, 'strategy-tree', 'The strategy builder in the FlowDesk demo product: objectives at the top, the opportunities under them, '
                    'then solutions, then experiments and backlog items. Pin 1 marks an opportunity, pin 2 the solution under it, pin 3 the experiment under that.'),
               pin_html,
               _det(rel, 'roles-tree-branch', 'Close up, one branch of the strategy builder in the FlowDesk demo product: the opportunity '
                    '“Raise the deflection rate from 28 percent to 45 percent” (OPP-1, at risk), the solution under it, “AI deflection engine v2 on a '
                    'retrieval-augmented pipeline” (SOL-1), and under that its backlog items and the experiment “Auto-send at a 0.88 confidence '
                    'threshold on five accounts” (EXP-1).', 865, 900)))
    H.append(_band('rl-mech', '%s<div class="rl-split rl-split--pinned"><ol class="rl-pinkeys">%s</ol>%s</div>'
                   % (_h('rl-mech', h2, lede, 'rl-head--wide'), lis, shot), alt=True))
    H.append(_stack_map(d, rel, s))
    H.append(_around(d, s, 'quad'))
    pic = ('<div class="rl-over">%s<div class="rl-over__back">%s</div></div>'
           % (_ask(sg, s, rel), _det(rel, 'roles-experiments-cols', 'Close up, the Experiments board in the FlowDesk demo product: five planned, '
                                     'such as the prototype test “Auto-send at a 0.88 confidence threshold on five accounts”, and one running, the analytics '
                                     'experiment “v2 validation-set accuracy runs”.', 1307, 890)))
    H.append(_sage(d, s, rel, pic))
    H.append(_ledger(d, 'product-teams', rel, s))
    return H



def link_demo(close):
    """"Explore the demo" in the closing line opens the FlowDesk sample, the product in the screenshots."""
    for t in close.iter():
        if t.is_text and 'the demo' in (t.text or '') and t.parent is not None and t.parent.tag in ('p', 'div'):
            a, b = t.text.split('the demo', 1)
            t.replace_with(*dom.raw('%s<a class="pg-demo-link" href="%s" target="_blank" rel="noopener">the demo</a>%s'
                                    % (escape(a, quote=False), escape(demo.url('customer-support')), escape(b, quote=False))))
            return


ROLES = {'solutions/product-ops': ('product-ops', _ops), 'solutions/product-leaders': ('product-leaders', _leaders),
         'solutions/product-managers': ('product-managers', _pm), 'solutions/product-teams': ('product-teams', _teams)}


def build(main_el, page):
    key = page.strip('/')
    if key not in ROLES or main_el.find(cls='rl-hero') is not None:
        return False
    d = _read(main_el)
    if d is None:
        return False
    role, fn = ROLES[key]
    rel = '../' * len([p for p in key.split('/') if p])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)
    H = fn(d, rel, s)
    close = d['close']
    link_demo(close)
    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H) + '<script src="%sassets/js/pages/roles.js" defer></script>' % rel):
        main_el.append(n)
    main_el.append(close)
    main_el.add_class('rl')
    main_el.add_class('rl--' + role)
    return True
