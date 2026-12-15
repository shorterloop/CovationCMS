"""Solutions by outcome, laid out again (2026-12-13): four sibling pages, one quiet system.

The words are the pages' own (read from the built DOM). Every page has the same eight parts: a hero whose live HTML
piece plays the page's own illustrative example once, the four ways the outcome goes wrong beside a sticky heading,
the chain of questions as a thread, the mechanism beside two overlapping FlowDesk captures, Sage's answer with
sources you press to see which sentence each one backs, the limit as a statement, the before and after of the
example, and the capabilities over crops of the screens that hold them.

Each hero dramatises its outcome:
  investments  the bet opened up: what €420k rests on, row by row, down to the untested assumption
  evidence     a feature request followed down the trail to the opportunity and the next step it changed
  strategy     the thread pulled from objective to Jira epic, the scope that drifted off it, and the reader decides
  shipped      expected against observed: 48% to 54% on a chart, the concurrent change two days later, the claim re-read
Screenshots are the FlowDesk demo product (assets/images/app/), light and dark. Tokens and Geist only.
"""
import os
import re
from html import escape

from .. import dom
from . import roles
from .. import icons as I

APP = 'assets/images/app/'
PRODUCT = 'assets/images/product/'
LOGOS = 'assets/images/logos/integrations/'


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _cap(s):
    return s[:1].upper() + s[1:]


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


# ---------------------------------------------------------------- pictures

def _pair(rel, folder, name, alt, w, h, eager=False):
    load = 'eager' if eager else 'lazy'
    img = '<img class="oc-img %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="%s" decoding="async">'
    return (img % ('w2-shot--light', rel, folder, name, _a(alt), w, h, load)
            + img % ('w2-shot--dark', rel, folder, name + '-dark', '', w, h, load))


def _crop(rel, name, region, alt, cls='', folder=APP, size=(1600, 1000)):
    """The region (x, y, w, h) of a capture, in a frame of the region's own shape."""
    x, y, w, h = region
    W, H = size
    style = 'aspect-ratio:%d/%d;--cw:%.2f%%;--cx:%.2f%%;--cy:%.2f%%' % (w, h, W / w * 100, x / w * 100, y / h * 100)
    return '<div class="oc-crop %s" style="%s">%s</div>' % (cls, style, _pair(rel, folder, name, alt, W, H))


def _logo(rel, f, name):
    return ('<li class="oc-logo"><img src="%s%s%s" alt="" width="20" height="20" loading="lazy" decoding="async"><span>%s</span></li>'
            % (rel, LOGOS, f, _e(name)))


# ---------------------------------------------------------------- per-page settings

PATH_ICONS = {
    'Objective': 'target', 'Opportunity': 'lightbulb', 'Evidence': 'file-text', 'Assumptions': 'help-circle',
    'Expected value': 'trending-up', 'Uncertainty': 'alert-circle', 'Source': 'inbox', 'Customer context': 'users',
    'Observation': 'eye', 'Interpretation': 'scale', 'Decision': 'check-circle', 'Roadmap work': 'roadmap',
    'Delivery work': 'git-branch', 'Outcome': 'activity', 'Intended outcome': 'target', 'Release': 'rocket',
    'Observed change': 'trending-up', 'Alternative explanations': 'git-branch', 'Attribution evidence': 'link',
    'Decision update': 'refresh-cw',
}

PAGES = {
    'solutions/make-better-product-investments': {
        'key': 'invest',
        'links': [['Objective', 'Observed problem'], ['Key assumption', 'Counter-evidence'], ['Supporting evidence', 'Proposed solution'],
                  [], ['Experiment']],
        'problem': ['lightbulb', 'help-circle', 'file-text', 'lock'],
        'mech': {
            'back': ('sage-top', (560, 40, 1040, 650), 'Sage in the FlowDesk demo product answering “Which roadmap items rest on assumptions '
                     'that no evidence backs yet, and what should we test first?”: it states two limits on the answer, '
                     'then lists roadmap items, the assumption behind each and what the evidence says.'),
            'front': ('assumptions', (64, 130, 900, 560),
                      'The Assumptions page in the FlowDesk demo product: Sage suggests 52 assumptions found in the '
                      'roadmap, opportunities and personas, each with Dismiss and Add as assumption, above the counts '
                      'of what to test first.', 'Assumptions'),
        },
        'front_det': ('roles-assumption-rows', 'Close up, the Assumptions page in the FlowDesk demo product: six assumptions to test '
                      'first, and the table, where “We can raise the deflection rate from 28% to 45% while average CSAT stays at or '
                      'above 4.2/5” reads Evidence disagrees and the next two read No evidence found.', 1330, 772),
        'feature_icons': ['inbox', 'search', 'git-branch'],
        'marks': [
            ('onboarding complaints appear across support conversations and interviews', [0]),
            ('first-week activation drops sharply during setup', [1]),
            ('Five interviews suggest that some admins are unsure what to configure next', [0]),
            ('The usability test shows that people can complete the guided flow', [2]),
            ('it does not show that the flow improves activation', [2, 3]),
        ],
        'caps': [
            ('outcomes-opps-rows', 'Close up, the opportunities on the strategy board of the FlowDesk demo product: OPP-1 to OPP-5, such as '
             'Raise the deflection rate from 28 percent to 45 percent, each with its team, status and revenue impact.', 2669, 515),
            ('outcomes-assumptions-table', 'Close up, the Assumptions page in the FlowDesk demo product: six to test first, five without an '
             'experiment, and the table where each assumption shows its importance, its evidence status, the team decision and what uses it.',
             2675, 677),
            ('outcomes-tree-scores', 'Close up, the strategy builder in the FlowDesk demo product: opportunities OPP-1 and OPP-3 with opportunity '
             'scores of 280 and 240, and the solutions under them with RICE scores of 60 and 128.', 1259, 484, 'oc-img--narrow'),
            ('outcomes-roadmap-lane', 'Close up, the FlowDesk 2026 roadmap in the demo product: the Deflection quality lane across Now, Next and '
             'Later, holding epics and opportunities such as EP-1 Retrieval-augmented deflection pipeline.', 2672, 570),
        ],
    },
    'solutions/connect-customer-evidence-to-decisions': {
        'key': 'evidence',
        'pair': 'lens',
        'lens': ('outcomes-feedback-pair', 'Close up, two feedback items in the FlowDesk demo product: “Two agents sent different answers to one customer” '
                 'and “Deflection engine quoted the wrong refund policy”, each a pain point with the customer who raised it.', 1337, 520),
        'bars': True,
        'links': [['Customer context'], ['Underlying opportunity'], ['Observed behavior'], ['Observed behavior'], ['Interpretation']],
        'problem': ['users', 'file-text', 'link', 'refresh-cw'],
        'mech': {
            'back': ('evidence-data', (60, 60, 1240, 760), 'Evidence data in the FlowDesk demo product: uploaded documents such as a PRD, '
                     'a persona doc, CSAT research and meeting notes, each with its uploader, artifact and processing '
                     'status, and one Sage has not read yet.'),
            'front': ('feedback', (80, 40, 880, 560),
                      'Feedback in the FlowDesk demo product: totals, then feedback items such as “Two agents sent '
                      'different answers to one customer” and “Deflection engine quoted the wrong refund policy”, each '
                      'with its type and the customer it came from.', 'Feedback'),
        },
        'feature_icons': ['inbox', 'lightbulb', 'git-branch'],
        'marks': [
            ('uncertainty about configuration order', [0]),
            ('support conversations', [0]),
            ('five interviews with new workspace admins', [1]),
            ('session recordings also show a separate permissions failure that causes abandonment', [3]),
            ('supports an onboarding problem', [2]),
        ],
        'caps': [
            ('outcomes-feedback-pair', 'Close up, Feedback in the FlowDesk demo product: “Two agents sent different answers to one customer” and '
             '“Deflection engine quoted the wrong refund policy”, each a pain point with the customer who raised it.', 1337, 520),
            ('outcomes-opps-keys', 'Close up, the opportunities in the FlowDesk demo product: OPP-1 to OPP-5, such as “Stop two agents answering '
             'the same customer”.', 1337, 515),
            ('roles-assumption-rows', 'Close up, the Assumptions page in the FlowDesk demo product: six to test first, and the table where “We can '
             'raise the deflection rate from 28% to 45% while average CSAT stays at or above 4.2/5” reads Evidence disagrees.', 1330, 772),
            ('roles-sage-table', 'Close up, a Sage answer in the FlowDesk demo product: the table “Roadmap items and the assumptions behind them”, '
             'with what the evidence says for each, such as “Sources conflict on the baseline.”', 1415, 590),
        ],
    },
    'solutions/keep-strategy-connected-to-delivery': {
        'key': 'strategy',
        'links': [['Objective'], ['Opportunity'], ['Original decision'], ['Scope change'], ['Current concern', 'Decision needed']],
        'problem': ['target', 'git-branch', 'activity', 'copy'],
        'mech': {
            'back': ('strategy-tree', (100, 170, 1100, 720), 'The strategy builder in the FlowDesk demo product: two objectives, the '
                     'opportunities that could move them, the solutions under each and the experiments and backlog '
                     'items beneath.'),
            'front': ('backlog', (64, 70, 1100, 360),
                      'The product backlog in the FlowDesk demo product: epics EP-1 to EP-5, such as Retrieval-'
                      'augmented deflection pipeline, each with its status.', 'Backlog'),
        },
        'back_det': ('roles-tree-branch', 'Close up, the strategy builder in the FlowDesk demo product: opportunity OPP-1, Raise the deflection '
                     'rate from 28 percent to 45 percent, with the solution SOL-1 under it and, under that, its backlog items and the experiment '
                     'EXP-1, Auto-send at a 0.88 confidence threshold on five accounts.', 865, 900),
        'front_det': ('outcomes-backlog-keys', 'Close up, the product backlog in the FlowDesk demo product: epics EP-1 to EP-5, such as '
                      'Retrieval-augmented deflection pipeline and Confidence scoring and auto-send control.', 1060, 512),
        'feature_icons': ['link', 'refresh-cw', 'git-branch'],
        'marks': [
            ('still linked to the activation objective', [0]),
            ('its current scope has shifted toward admin controls', [2]),
            ('were not part of the original opportunity', [1]),
            ('still supports the enterprise retention objective', [0]),
            ('the latest customer evidence suggests the underlying need is broader than CSV export', [3]),
            ('Delivery is progressing in both cases', [2]),
        ],
        'caps': [
            ('outcomes-objectives-keys', 'Close up, the objectives in the FlowDesk demo product: OBJ-1 Increase the AI deflection rate, OBJ-2 Reduce '
             'the time it takes an agent to resolve a ticket, OBJ-3 Keep CSAT at or above 4.2 as automation grows.', 1536, 343),
            ('outcomes-solutions-rows', 'Close up, the solutions in the FlowDesk demo product: SOL-1 to SOL-5, each with the version that carries it, '
             'such as VER-204 for the AI deflection engine v2.', 1836, 517),
            ('outcomes-roadmap-now-next', 'Close up, the FlowDesk 2026 roadmap in the demo product: the Deflection quality lane, with EP-1 '
             'Retrieval-augmented deflection pipeline in Now and OPP-4 Stop two agents answering the same customer and EP-5 in Next.', 1866, 570),
            None,                                   # the engineering tools' logos
        ],
        'deck_backs': [
            ('objectives', 'Objectives on the strategy board of the FlowDesk demo product: OBJ-1 to OBJ-3, each with its owner, team and alignment.'),
            ('solutions', 'Solutions on the strategy board of the FlowDesk demo product: SOL-1 to SOL-5, each with the version that tests it.'),
            ('roadmap', 'The FlowDesk 2026 roadmap in the demo product: Now, Next and Later lanes by objective, holding opportunities and epics.'),
            ('integrations', 'The integrations catalog in the FlowDesk demo product: 103 apps in categories such as issue trackers and delivery, '
             'support and feedback, and product analytics.'),
        ],
    },
    'solutions/know-what-changed-after-you-shipped': {
        'key': 'shipped',
        'pair': 'answer',
        'pair_imgs': (('Recorded on the version before it shipped', 'outcomes-version-criteria', 'Close up, a version’s success criterion in the FlowDesk '
                       'demo product: average deflection rate reaches the H1 target of 35% and deflection accuracy reaches 88%.', 1887, 300),
                      ('What the KPI on the home page shows now', 'outcomes-dashboard-kpi', 'Close up, the AI deflection rate KPI on the FlowDesk demo '
                       'product’s home page: 33%, up 2 on the previous reading, against a target of 45%, with its trend from July to December.', 836, 515)),
        'links': [['Intended outcome'], ['Release'], ['Concurrent change', 'Segment change'], ['Experiment'], ['Experiment', 'Current interpretation']],
        'problem': ['target', 'trending-up', 'link', 'eye-off'],
        'mech': {
            'back': ('version', (60, 40, 1200, 750), 'A version in the FlowDesk demo product: “Ticket complexity classifier + 0.82 '
                     'confidence threshold”, built for solution SOL-3, with its hypothesis, its success criterion (average '
                     'deflection rate reaches 35% and deflection accuracy 88%) and its scope.'),
            'front': ('dashboard', (100, 700, 980, 300),
                      'KPI widgets on the FlowDesk demo product’s home page: AI deflection rate 33% against a target '
                      'of 45%, deflection accuracy 86% against 91%, and median time-to-resolution 5.6 hours against '
                      '4, each with its trend since July.', 'Home'),
        },
        'feature_icons': ['target', 'link', 'scale'],
        'marks': [
            ('Activation increased from 48% to 54%', [0]),
            ('after the release', [0, 1]),
            ('coincided with a change in trial qualification', [2]),
            ('the customer mix shifted toward smaller accounts', [3]),
            ('A controlled experiment was not run', [4]),
        ],
        'caps': [
            ('outcomes-objectives-keys', 'Close up, the objectives in the FlowDesk demo product, such as OBJ-3 Keep CSAT at or above 4.2 as '
             'automation grows.', 1536, 343),
            ('outcomes-release-head', 'Close up, release REL-46 in the FlowDesk demo product: AI deflection v2 launch, two versions, two scope '
             'items, target Dec 30, 2026.', 1170, 340),
            ('outcomes-experiment-head', 'Close up, an experiment in the FlowDesk demo product: the prototype test “Auto-send at a 0.88 confidence '
             'threshold on five accounts”, planned, with its stages.', 1370, 416),
            ('outcomes-sage-plan', 'Close up, the end of a Sage answer in the FlowDesk demo product: a numbered test plan, starting with “Settle the '
             'deflection baseline (28% vs 33%)”.', 1460, 889),
        ],
    },
}


# ---------------------------------------------------------------- reading the page

def _rows(el):
    return [(_t(r.find(cls='sol-decision-label')), _t(r.find(cls='sol-decision-desc')))
            for r in el.find_all(cls='sol-decision-row')]


def _read(main_el):
    secs = [s for s in main_el.children if not s.is_text and s.tag == 'section']
    hero, prob, path, mech, sage, limit, ex, caps = secs[:8]
    close = secs[-1]
    d = {'close': close}
    d['crumb'] = hero.find(cls='pg-crumb')
    d['h1'] = _t(hero.find(tag='h1'))
    d['lede'] = _t(hero.find(cls='page-hero__lead'))
    ctas = hero.find(cls='page-hero__ctas')
    d['ctas'] = ctas.inner_html() if ctas is not None else ''
    d['note'] = _t(hero.find(cls='page-hero__note'))

    def head(sec):
        return _t(sec.find(tag='h2')), _t(sec.find(cls='lead'))

    d['prob'] = head(prob) + ([(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in prob.find_all(tag='article')],)
    d['path'] = head(path) + (_rows(path), [_t(n) for n in path.find_all(cls='sol-flow-node')])
    d['mech'] = head(mech) + ([(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in mech.find_all(tag='article')],)
    d['sage'] = head(sage) + (_t(sage.find(cls='sol-sage-prompt')), _t(sage.find(cls='sol-sage-answer')),
                              [_t(s) for s in sage.find_all(cls='sol-source')])
    d['limit'] = (_t(limit.find(tag='h2')), _t(limit.find(tag='p')))
    before, after = ex.find_all(tag='article')[:2]
    d['ex'] = head(ex)
    d['before'] = {
        'label': _t(before.find(tag='h3')), 'title': _t(before.find(cls='sol-example-title')),
        'tags': [_t(s) for s in before.find_all(cls='sol-tag')],
        'copy': _t(before.find(cls='sol-card-copy')), 'qs': [_t(li) for li in before.find_all(tag='li')],
        'signal': _t(before.find(cls='sol-signal')),
    }
    d['after'] = {
        'label': _t(after.find(tag='h3')), 'title': _t(after.find(cls='sol-example-title')),
        'rows': _rows(after), 'signal': _t(after.find(cls='sol-signal')),
    }
    d['caps'] = head(caps) + ([(_t(a.find(tag='h3')), _t(a.find(tag='p'))) for a in caps.find_all(tag='article')],)
    return d


# ---------------------------------------------------------------- the four heroes

def _stage(inner, cls, label):
    return ('<div class="oc-stage">%s'
            '<p class="oc-stage__foot"><span>Illustrative demo data, not a customer result.</span>'
            '<button type="button" class="oc-replay" data-w2-replay="%s">%sPlay it again</button></p></div>'
            % (inner, cls, label))


def _hero_invest(d, s, rel):
    b, rows = d['before'], dict(d['after']['rows'])
    tags = b['tags']
    prio = next((x for x in tags if 'priority' in x.lower()), '')
    rice = next((x for x in tags if x.upper().startswith('RICE')), '')
    stake = next((x for x in tags if ':' in x and not x.upper().startswith('RICE')), '')
    stake_label, stake_fig = (stake.split(':', 1) + [''])[:2]
    exp = rows.get('Experiment', '')
    exp_done, exp_gap = (re.split(r'(?<=\.)\s+', exp, 1) + [''])[:2]
    plan = [
        ('ok', 'check-circle', 'Observed problem', rows.get('Observed problem', ''), ''),
        ('ok', 'check-circle', 'Supporting evidence', rows.get('Supporting evidence', ''), ''),
        ('ok', 'check-circle', 'Experiment', exp_done, ''),
        ('gap', 'help-circle', 'Key assumption', rows.get('Key assumption', ''), 'Untested'),
        ('gap', 'help-circle', 'Experiment', exp_gap, ''),
        ('bad', 'alert-triangle', 'Counter-evidence', rows.get('Counter-evidence', ''), ''),
    ]
    li = ''.join(
        '<li class="oc-rest oc-rest--%s oc-later" style="--d:%d"><span class="oc-rest__icon">%s</span>'
        '<span class="oc-rest__label">%s%s</span><span class="oc-rest__text">%s</span></li>'
        % (tone, i, s(icon), _e(lab), (' <span class="oc-pill oc-pill--warning">%s</span>' % _e(pill)) if pill else '', _e(txt))
        for i, (tone, icon, lab, txt, pill) in enumerate(plan, 1) if txt)
    card = (
        '<article class="oc-case oc-play" aria-label="An investment case opened up: what the estimate rests on">'
        '<header class="oc-case__head"><span class="oc-kind">%sRoadmap item</span>'
        '<span class="oc-pill oc-pill--neutral">%s</span></header>'
        '<p class="oc-case__title">%s</p>'
        '<div class="oc-case__stake"><p class="oc-fig"><span class="oc-fig__n">%s</span><span class="oc-fig__l">%s</span></p>'
        '<span class="oc-tag">%s</span></div>'
        '<p class="oc-case__rests">What it rests on</p><ol class="oc-case__rows">%s</ol>'
        '<footer class="oc-case__foot oc-later" style="--d:%d">%s<span><strong>%s</strong> %s</span></footer></article>'
        % (s('roadmap'), _e(prio), _e(b['title']), _e(stake_fig.strip()), _e(stake_label.strip()), _e(rice), li,
           len(plan) + 1, s('scale'), _e('Current decision'), _e(rows.get('Current decision', ''))))
    return _stage(card, 'oc-case', s('rotate-ccw'))


def _hero_evidence(d, s, rel):
    b, rows = d['before'], dict(d['after']['rows'])
    n = re.search(r'\d+', next((x for x in b['tags'] if re.search(r'\d', x)), '0'))
    count = int(n.group(0)) if n else 0
    dots = ''.join('<span class="oc-vote" style="--i:%d"></span>' % i for i in range(min(count, 40)))
    steps = [('Sources', 'inbox'), ('Customer context', 'users'), ('Observed behavior', 'eye'),
             ('Interpretation', 'scale'), ('Underlying opportunity', 'lightbulb'), ('Next step', 'flask')]
    li = ''.join(
        '<li class="oc-hop oc-later%s" style="--d:%d"><span class="oc-hop__node">%s</span>'
        '<span class="oc-hop__label">%s</span><span class="oc-hop__text">%s</span></li>'
        % (' oc-hop--goal' if lab == 'Underlying opportunity' else '', i, s(ic), _e(lab), _e(rows.get(lab, '')))
        for i, (lab, ic) in enumerate(steps, 1) if rows.get(lab))
    card = (
        '<article class="oc-trail oc-play" aria-label="A feature request followed to the opportunity and the next step">'
        '<header class="oc-req"><span class="oc-kind">%sFeature request</span>'
        '<p class="oc-req__title">%s</p>'
        '<p class="oc-req__votes"><span class="oc-votes" aria-hidden="true">%s</span><span>%s</span></p>'
        '<p class="oc-req__tags">%s</p></header>'
        '<div class="oc-trail__body"><span class="oc-trail__spark" aria-hidden="true"></span><ol class="oc-trail__hops">%s</ol></div>'
        '<footer class="oc-trail__foot oc-later" style="--d:%d">%s<span><strong>Opportunity</strong> %s</span></footer></article>'
        % (s('message-square'), _e(b['title']), dots, _e(b['tags'][0] if b['tags'] else ''),
           ''.join('<span class="oc-tag">%s</span>' % _e(x) for x in b['tags'][1:]), li, len(steps) + 1,
           s('check-circle'), _e(d['after']['title'])))
    return _stage(card, 'oc-trail', s('rotate-ccw'))


def _hero_strategy(d, s, rel):
    rows = dict(d['after']['rows'])
    status = rows.get('Current status', '')
    m = re.search(r'(\d+)%', status)
    pct = int(m.group(1)) if m else 0
    nodes = [('Objective', 'target'), ('Opportunity', 'lightbulb'), ('Original decision', 'check-circle')]
    li = ''.join(
        '<li class="oc-knot oc-later" style="--d:%d"><span class="oc-knot__node">%s</span>'
        '<span class="oc-knot__label">%s</span><span class="oc-knot__text">%s</span></li>'
        % (i, s(ic), _e(lab), _e(rows.get(lab, ''))) for i, (lab, ic) in enumerate(nodes, 1))
    link = rows.get('Delivery link', '')
    epic = link.split(':', 1)[1].strip().rstrip('.') if ':' in link else link
    li += ('<li class="oc-knot oc-knot--epic oc-later" style="--d:4"><span class="oc-knot__node oc-knot__node--logo">'
           '<img src="%s%sjira.svg" alt="" width="18" height="18"></span>'
           '<span class="oc-knot__label">%s</span><span class="oc-knot__text">%s</span>'
           '<span class="oc-bar" aria-hidden="true"><span class="oc-bar__fill" style="--v:%d%%"></span></span>'
           '<span class="oc-knot__meta">%s</span></li>' % (rel, LOGOS, _e('Delivery link'), _e(link), pct, _e(status)))
    ask = rows.get('Decision needed', '')
    opts = [o.strip().rstrip('.') for o in re.split(r',\s*(?:or\s+)?|\s+or\s+', ask) if o.strip()]
    keys = ['keep', 'split', 'remove']
    btns = ''.join('<button type="button" class="oc-choice" aria-pressed="false" data-oc-pick="%s">%s</button>'
                   % (keys[i] if i < 3 else 'opt%d' % i, _e(_cap(o))) for i, o in enumerate(opts))
    card = (
        '<article class="oc-thread oc-play" data-oc-choice="" aria-label="A roadmap item&#8217;s thread from objective to delivery">'
        '<header class="oc-thread__head"><span class="oc-kind">%sRoadmap item</span><p class="oc-thread__title">%s</p></header>'
        '<ol class="oc-thread__knots">%s</ol>'
        '<div class="oc-drift oc-later" style="--d:5"><span class="oc-drift__elbow" aria-hidden="true"></span>'
        '<p class="oc-drift__label">%s%s</p><p class="oc-drift__text">%s</p>'
        '<p class="oc-drift__concern"><strong>%s</strong> %s</p>'
        '<span class="oc-drift__split">%sSeparate investment</span></div>'
        '<div class="oc-decide oc-later" style="--d:6" role="group" aria-labelledby="oc-decide-l">'
        '<p id="oc-decide-l" class="oc-decide__label">%s</p><div class="oc-decide__opts">%s</div></div></article>'
        % (s('roadmap'), _e(d['after']['title']), li,
           s('git-branch'), _e('Scope change'), _e(rows.get('Scope change', '')),
           _e('Current concern'), _e(rows.get('Current concern', '')), s('layers'),
           _e('Decision needed'), btns))
    return _stage(card, 'oc-thread', s('rotate-ccw'))


def _hero_shipped(d, s, rel):
    b, rows = d['before'], dict(d['after']['rows'])
    obs = rows.get('Observed change', '')
    nums = [int(x) for x in re.findall(r'(\d+)%', obs)]
    lo, hi = (nums + [0, 0])[:2]
    rel_day = re.search(r'on ([A-Z][a-z]+ \d+)', rows.get('Release', ''))
    chg_day = re.search(r'on ([A-Z][a-z]+ \d+)', rows.get('Concurrent change', ''))
    rel_day = rel_day.group(1) if rel_day else ''
    chg_day = chg_day.group(1) if chg_day else ''
    dd = lambda x: int(re.search(r'\d+', x).group(0)) if x else 0
    gap = dd(chg_day) - dd(rel_day)                         # days between the release and the other change
    span = 28                                               # "the following four weeks"
    x0, x1 = 8.0, 92.0
    xc = x0 + (x1 - x0) * gap / span
    top, bot = hi + 2, lo - 4                               # the plot's range, around the two readings
    y = lambda v: (top - v) / (top - bot) * 100
    grid = ''.join('<span class="oc-plot__grid" style="--y:%.1f%%"><span>%d%%</span></span>' % (y(v), v)
                   for v in range(bot + 1, top + 1, 5))
    tags = b['tags']
    claim_win = tags[-1] if tags else ''
    plot = (
        '<div class="oc-plot" role="img" aria-label="Activation was %d%% at the release on %s and %d%% four weeks later; '
        'trial qualification rules changed on %s.">%s'
        '<span class="oc-plot__mark oc-plot__mark--release" style="--x:%.1f%%"><span>Release, %s</span></span>'
        '<span class="oc-plot__mark oc-plot__mark--other oc-later" style="--x:%.1f%%;--d:3"><span>%s</span></span>'
        '<svg class="oc-plot__line" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
        '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/></svg>'
        '<span class="oc-plot__pt" style="--x:%.1f%%;--y:%.1f%%"></span><span class="oc-plot__val" style="--x:%.1f%%;--y:%.1f%%">%d%%</span>'
        '<span class="oc-plot__pt oc-plot__pt--b" style="--x:%.1f%%;--y:%.1f%%"></span>'
        '<span class="oc-plot__val oc-plot__val--b" style="--x:%.1f%%;--y:%.1f%%">%d%%</span>'
        '<span class="oc-plot__axis"><span>%s</span><span>Four weeks later</span></span></div>'
        % (lo, rel_day, hi, chg_day, grid, x0, _e(rel_day), xc,
           _e('Trial qualification rules changed, %s' % chg_day), x0, y(lo), x1, y(hi), x0, y(lo), x0, y(lo), lo, x1, y(hi), x1, y(hi), hi,
           _e(rel_day)))
    facts = [('Segment change', 'users'), ('Experiment', 'flask')]
    fl = ''.join('<li class="oc-fact oc-later" style="--d:%d">%s<span><strong>%s</strong> %s</span></li>'
                 % (i, s(ic), _e(lab), _e(rows.get(lab, ''))) for i, (lab, ic) in enumerate(facts, 4))
    card = (
        '<article class="oc-review oc-play" aria-label="A release reviewed: what was expected, what changed, and what else changed">'
        '<header class="oc-review__head"><span class="oc-kind">%sRelease review</span>'
        '<p class="oc-review__title">%s</p>'
        '<p class="oc-review__expect"><strong>%s</strong> %s</p></header>'
        '<div class="oc-claim"><p class="oc-claim__text">%s</p>'
        '<p class="oc-claim__tags">%s<span class="oc-verdict"><span class="oc-pill oc-pill--success oc-verdict__was" aria-hidden="true">%s</span>'
        '<span class="oc-pill oc-pill--warning oc-verdict__now">Not established</span></span></p></div>'
        '%s<ul class="oc-facts">%s</ul>'
        '<footer class="oc-review__foot oc-later" style="--d:6">%s<span><strong>%s</strong> %s</span></footer></article>'
        % (s('rocket'), _e(d['after']['title']), _e('Intended outcome'), _e(rows.get('Intended outcome', '')),
           _e(b['title']), ''.join('<span class="oc-tag">%s</span>' % _e(x) for x in tags[:-1]), _e(claim_win),
           plot, fl, s('scale'), _e('Current interpretation'), _e(rows.get('Current interpretation', ''))))
    return _stage(card, 'oc-review', s('rotate-ccw'))


HEROES = {'invest': _hero_invest, 'evidence': _hero_evidence, 'strategy': _hero_strategy, 'shipped': _hero_shipped}


# ---------------------------------------------------------------- the build

def _marked(answer, marks):
    out, pos = [], 0
    for phrase, srcs in marks:
        i = answer.find(phrase, pos)
        if i < 0:
            continue
        out.append(_e(answer[pos:i]))
        out.append('<mark class="oc-mark" data-src="%s">%s</mark>' % (' '.join(str(x) for x in srcs), _e(phrase)))
        pos = i + len(phrase)
    out.append(_e(answer[pos:]))
    return ''.join(out)


# ---------------------------------------------------------------- round 2: each page's own lower half

DETAIL = APP + 'detail/'


def _det(rel, name, alt, w, h, cls=''):
    """A detail cut at native resolution from the raw 2880-wide capture (assets/images/app/detail/)."""
    img = ('<img class="oc-img %s %s" src="%s%s%s.webp" srcset="%s%s%s.webp %dw" sizes="%dpx" alt="%s" width="%d" height="%d" '
           'loading="lazy" decoding="async">')
    # drawn at 2x: half its pixel size in CSS pixels on every screen
    return (img % (cls, 'w2-shot--light', rel, DETAIL, name, rel, DETAIL, name, w, w // 2, _a(alt), w // 2, h // 2)
            + img % (cls, 'w2-shot--dark', rel, DETAIL, name + '-dark', rel, DETAIL, name + '-dark', w, w // 2, '', w // 2, h // 2))


def _n(i):
    return '<span class="oc-num" aria-hidden="true">%d</span>' % i


def _head(id_, h2, lead, cls=''):
    return ('<div class="oc-head %s"><h2 id="%s" class="oc-h2">%s</h2><p class="oc-lede">%s</p></div>'
            % (cls, id_, _e(h2), _e(lead)))


# ---- the chain of questions, a picture per page ----

def _path_invest(d, s, rel):
    """A formula against a structure: RICE folds the case into one number; the six questions keep it open."""
    h2, lead, prow, _f = d['path']
    rice = next((x for x in d['before']['tags'] if x.upper().startswith('RICE')), 'RICE: 8.4')
    fig = rice.split(':', 1)[1].strip() if ':' in rice else rice
    qs = ''.join('<li class="oc-form__row"><span class="oc-form__icon" aria-hidden="true">%s</span><div><h3 class="oc-h3">%s</h3><p>%s</p></div></li>'
                 % (s(PATH_ICONS.get(lab, 'link')), _e(lab), _e(q)) for lab, q in prow)
    return ('<section class="oc-band" aria-labelledby="oc-path"><div class="oc-wrap">%s'
            '<div class="oc-versus"><figure class="oc-formula" aria-label="The same case as a formula: one RICE score of %s">'
            '<p class="oc-formula__k">RICE</p><p class="oc-formula__n">%s</p>'
            '<ul class="oc-formula__parts" aria-hidden="true"><li>Reach</li><li>Impact</li><li>Confidence</li><li>Effort</li></ul>'
            '<figcaption>A score can help compare options, but it does not expose the assumptions or tell you whether they are well supported.</figcaption></figure>'
            '<span class="oc-versus__or" aria-hidden="true">%s</span>'
            '<ol class="oc-form" aria-label="The same case as a structure">%s</ol></div></div></section>'
            % (_head('oc-path', h2, lead, 'oc-head--wide'), _a(fig), _e(fig), s('arrow-right'), qs))


def _path_evidence(d, s, rel):
    """What the customer said or did, kept apart from what the team made of it."""
    h2, lead, prow, _f = d['path']
    half = len(prow) // 2

    def col(rows, start):
        return ''.join('<li class="oc-zone__row">%s<div><h3 class="oc-h3">%s</h3><p>%s</p></div></li>'
                       % (_n(i), _e(lab), _e(q)) for i, (lab, q) in enumerate(rows, start))
    return ('<section class="oc-band" aria-labelledby="oc-path"><div class="oc-wrap">%s'
            '<div class="oc-zones"><div class="oc-zone oc-zone--said"><p class="oc-zone__label">%sThe signal, as it arrived</p><ol>%s</ol></div>'
            '<div class="oc-zones__line" aria-hidden="true"><span>Interpretation starts here</span></div>'
            '<div class="oc-zone oc-zone--made"><p class="oc-zone__label">%sWhat the team made of it</p><ol start="%d">%s</ol></div></div>'
            '</div></section>'
            % (_head('oc-path', h2, lead, 'oc-head--wide'), s('message-square'), col(prow[:half], 1), s('scale'), half + 1,
               col(prow[half:], half + 1)))


def _path_strategy(d, s, rel):
    """Six layers from intent to outcome, and the outcome running back to the objective."""
    h2, lead, prow, _f = d['path']
    rows = ''.join('<li class="oc-layer-row oc-layer-row--%d"><span class="oc-layer-row__node" aria-hidden="true">%s</span>'
                   '<h3 class="oc-h3">%s</h3><p>%s</p></li>' % (i, s(PATH_ICONS.get(lab, 'link')), _e(lab), _e(q))
                   for i, (lab, q) in enumerate(prow, 1))
    return ('<section class="oc-band" aria-labelledby="oc-path"><div class="oc-wrap oc-split oc-split--strata">%s'
            '<div class="oc-strata"><ol>%s</ol><p class="oc-strata__back">%s<span>What happened after the work shipped goes back to the reasoning it started from.</span></p></div>'
            '</div></section>' % (_head('oc-path', h2, lead), rows, s('corner-down-left')))


def _path_shipped(d, s, rel):
    """Intention, observation and attribution kept in three columns; the decision update reads across them."""
    h2, lead, prow, _f = d['path']
    by = dict(prow)
    cols = [('Intention', 'target', ['Intended outcome', 'Release']),
            ('Observation', 'eye', ['Observed change', 'Alternative explanations']),
            ('Attribution', 'scale', ['Attribution evidence'])]
    out = ''.join('<div class="oc-tri__col oc-tri__col--%d"><p class="oc-tri__label">%s%s</p><ul>%s</ul></div>'
                  % (i, s(ic), _e(name), ''.join('<li><h3 class="oc-h3">%s</h3><p>%s</p></li>' % (_e(k), _e(by.get(k, ''))) for k in keys if k in by))
                  for i, (name, ic, keys) in enumerate(cols, 1))
    last = prow[-1] if prow else ('', '')
    return ('<section class="oc-band" aria-labelledby="oc-path"><div class="oc-wrap">%s'
            '<div class="oc-tri">%s<div class="oc-tri__foot">%s<div><h3 class="oc-h3">%s</h3><p>%s</p></div></div></div></div></section>'
            % (_head('oc-path', h2, lead, 'oc-head--wide'), out, s('refresh-cw'), _e(last[0]), _e(last[1])))


PATHS = {'invest': _path_invest, 'evidence': _path_evidence, 'strategy': _path_strategy, 'shipped': _path_shipped}


# ---- the mechanism: two screens that answer each other ----

def _mech(d, s, rel, cfg):
    h2, lead, feats = d['mech']
    fl = ''.join('<li class="oc-move"><span class="oc-move__icon">%s</span><h3 class="oc-h3">%s</h3><p>%s</p></li>'
                 % (s(cfg['feature_icons'][i % 3]), _e(h), _e(p)) for i, (h, p) in enumerate(feats))
    kind = cfg.get('pair', 'overlap')
    if kind == 'answer':        # shipped: what success was meant to be, and what the KPI shows now
        a, b = cfg['pair_imgs']
        pics = ('<div class="oc-answer"><figure class="oc-answer__a"><figcaption>%s%s</figcaption><div class="oc-window">%s</div></figure>'
                '<span class="oc-answer__link" aria-hidden="true"></span>'
                '<figure class="oc-answer__b"><figcaption>%s%s</figcaption><div class="oc-window">%s</div></figure></div>'
                % (s('target'), _e(a[0]), _det(rel, a[1], a[2], a[3], a[4]), s('activity'), _e(b[0]), _det(rel, b[1], b[2], b[3], b[4])))
    elif kind == 'lens':        # evidence: the evidence screen, with one source close up over it
        back, back_region, back_alt = cfg['mech']['back']
        lens = cfg['lens']
        pics = ('<div class="oc-lensed"><figure class="oc-lensed__back"><div class="oc-window">%s</div></figure>'
                '<figure class="oc-lensed__lens"><div class="oc-window">%s</div></figure></div>'
                % (_crop(rel, back, back_region, back_alt), _det(rel, *lens)))
    else:                       # one screen sliding over another
        back, back_region, back_alt = cfg['mech']['back']
        fname, fregion, falt, _w = cfg['mech']['front']
        fd, bd = cfg.get('front_det'), cfg.get('back_det')
        front = _det(rel, *fd) if fd else _crop(rel, fname, fregion, falt)
        backp = _det(rel, *bd) if bd else _crop(rel, back, back_region, back_alt)
        pics = ('<div class="oc-mech__pics"><figure class="oc-layer oc-layer--back"><div class="oc-window">%s</div></figure>'
                '<figure class="oc-layer oc-layer--front"><div class="oc-window">%s</div></figure></div>'
                % (backp, front))
    # the heading sits in the column of moves, beside the two screens it describes (not over an empty half)
    return ('<section class="oc-band oc-band--alt" id="mechanism" aria-labelledby="oc-mech"><div class="oc-wrap">'
            '<div class="oc-mech oc-mech--%s"><div class="oc-mech__side">%s<ul class="oc-moves">%s</ul></div>%s</div></div></section>'
            % (kind, _head('oc-mech', h2, lead), fl, pics))


# ---- Sage, with sources you press (and, where the sources are counted, the counts drawn) ----

def _sage(d, s, rel, cfg):
    h2, lead, prompt, answer, srcs = d['sage']
    counts = [int(m.group(1)) if m else 0 for m in (re.match(r'(\d+)\s', x) for x in srcs)]
    top = max(counts) if counts else 0
    bars = cfg.get('bars') and top
    sb = []
    for i, src in enumerate(srcs):
        parts = [p.strip() for p in src.split('·')]
        bar = ('<span class="oc-src__bar" style="--v:%.1f%%" aria-hidden="true"></span>' % (counts[i] / top * 100)) if bars and counts[i] else ''
        sb.append('<li><button type="button" class="oc-src" aria-pressed="false" data-oc-src="%d">'
                  '<span class="oc-src__t">%s</span>%s%s</button></li>'
                  % (i, _e(parts[0]), ''.join(('<span class="oc-pill oc-pill--warning">%s</span>' if p == 'Untested' else '<span class="oc-src__d">%s</span>') % _e(p)
                                               for p in parts[1:]), bar))
    return ('<section class="oc-band" aria-labelledby="oc-sage"><div class="oc-wrap oc-split oc-split--sage">'
            '<div><h2 id="oc-sage" class="oc-h2">%s</h2><p class="oc-lede">%s</p>'
            '<p class="oc-hint">%sPress a source to see the part of the answer it backs.</p></div>'
            '<div class="oc-chat%s" data-oc-on="">'
            '<p class="oc-chat__q">%s</p>'
            '<div class="oc-chat__a"><p class="oc-chat__who">%sSage</p><p class="oc-chat__text">%s</p>'
            '<p class="oc-chat__srcl" id="oc-srcl">Sources</p><ul class="oc-srcs" aria-labelledby="oc-srcl">%s</ul></div></div>'
            '</div></section>'
            % (_e(h2), _e(lead), s('info'), ' oc-chat--bars' if bars else '', _e(prompt), s('sparkles'),
               _marked(answer, cfg['marks']), ''.join(sb)))


# ---- the example: the record as the old tool shows it, each unanswered question tied to the row that answers it ----

def _before(d, s, rel, key):
    b = d['before']
    tags = b['tags']
    if key == 'evidence':       # a feature request: its votes
        n = re.search(r'\d+', next((x for x in tags if re.search(r'\d', x)), '0'))
        count = int(n.group(0)) if n else 0
        dots = ''.join('<span class="oc-vote"></span>' for _ in range(min(count, 40)))
        return ('<div class="oc-was__card oc-was__card--request"><p class="oc-kind">%sFeature request</p><p class="oc-was__title">%s</p>'
                '<p class="oc-was__votes"><span class="oc-votes" aria-hidden="true">%s</span><strong>%s</strong></p><p class="oc-was__tags">%s</p></div>'
                % (s('message-square'), _e(b['title']), dots, _e(tags[0] if tags else ''),
                   ''.join('<span class="oc-tag">%s</span>' % _e(x) for x in tags[1:])))
    if key == 'strategy':       # a Jira epic: its progress
        pct = next((int(m.group(1)) for m in (re.search(r'(\d+)%', x) for x in tags) if m), 0)
        return ('<div class="oc-was__card oc-was__card--epic"><p class="oc-kind"><img src="%s%sjira.svg" alt="" width="16" height="16">Epic</p>'
                '<p class="oc-was__title">%s</p><div class="oc-was__bar" role="img" aria-label="%d%% complete"><span style="--v:%d%%"></span></div>'
                '<p class="oc-was__tags">%s</p></div>'
                % (rel, LOGOS, _e(b['title']), pct, pct, ''.join('<span class="oc-tag">%s</span>' % _e(x) for x in tags)))
    if key == 'shipped':        # a release note: the claim and its badge
        return ('<div class="oc-was__card oc-was__card--note"><p class="oc-kind">%sRelease note</p><p class="oc-was__title oc-was__title--claim">%s</p>'
                '<p class="oc-was__tags">%s</p></div>'
                % (s('rocket'), _e(b['title']), ''.join(('<span class="oc-pill oc-pill--success">%s</span>' if x.lower() == 'successful' else '<span class="oc-tag">%s</span>') % _e(x) for x in tags)))
    return ('<div class="oc-was__card oc-was__card--item"><p class="oc-kind">%sRoadmap item</p><p class="oc-was__title">%s</p><p class="oc-was__tags">%s</p></div>'
            % (s('roadmap'), _e(b['title']), ''.join('<span class="oc-tag">%s</span>' % _e(x) for x in tags)))


def _example(d, s, rel, cfg):
    h2, lead = d['ex']
    b, a = d['before'], d['after']
    links = cfg.get('links', [])
    labels = [k for k, _v in a['rows']]
    qs = []
    for i, q in enumerate(b['qs']):
        rows = [labels.index(k) for k in (links[i] if i < len(links) else []) if k in labels]
        if rows:
            qs.append('<li><button type="button" class="oc-q" aria-pressed="false" data-oc-q="%s">%s<span>%s</span></button></li>'
                      % (' '.join(str(r) for r in rows), s('help-circle'), _e(q)))
        else:
            qs.append('<li><span class="oc-q oc-q--open">%s<span>%s</span><em>Still open</em></span></li>' % (s('help-circle'), _e(q)))
    dl = ''.join('<div class="oc-rec__row" data-oc-row="%d"><dt>%s</dt><dd>%s</dd></div>' % (i, _e(k), _e(v)) for i, (k, v) in enumerate(a['rows']))
    return ('<section class="oc-band" id="example" aria-labelledby="oc-ex"><div class="oc-wrap">%s'
            '<div class="oc-ex" data-oc-ask="">'
            '<article class="oc-was" aria-labelledby="oc-was-h"><h3 id="oc-was-h" class="oc-ex__label">%s</h3>%s'
            '<p class="oc-was__copy">%s</p><p class="oc-was__qh">What it does not say <span>Press a question to see where the record answers it.</span></p>'
            '<ul class="oc-was__qs">%s</ul><p class="oc-ex__signal">%s</p></article>'
            '<article class="oc-rec" aria-labelledby="oc-rec-h"><h3 id="oc-rec-h" class="oc-ex__label oc-ex__label--brand">%s</h3>'
            '<div class="oc-rec__card"><p class="oc-rec__title">%s</p><dl class="oc-rec__rows">%s</dl></div>'
            '<p class="oc-ex__signal oc-ex__signal--brand">%s</p></article></div></div></section>'
            % (_head('oc-ex', h2, lead, 'oc-head--wide'), _e(b['label']), _before(d, s, rel, cfg['key']), _e(b['copy']),
               ''.join(qs), _e(b['signal']), _e(a['label']), _e(a['title']), dl, _e(a['signal'])))


# ---- the capabilities: each page shows them its own way, at a size that can be read ----

def _caps_tabs(d, s, rel, cfg):
    """Investments: the capabilities as tabs across the top, one close-up the width of the page under them."""
    h2, lead, cards = d['caps']
    tabs, panels, frames = [], [], []
    for i, (h, p) in enumerate(cards, 1):
        tabs.append('<button type="button" role="tab" id="oc-cap-%d" aria-controls="oc-capp-%d" aria-selected="%s" tabindex="%d" class="oc-ctab">'
                    '%s<span>%s</span></button>' % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _n(i), _e(h)))
        panels.append('<div role="tabpanel" id="oc-capp-%d" aria-labelledby="oc-cap-%d" class="oc-capp"%s><p>%s</p></div>'
                      % (i, i, '' if i == 1 else ' hidden', _e(p)))
        frames.append('<div class="oc-cshot oc-cshot--%d"><div class="oc-window">%s</div></div>' % (i, _det(rel, *cfg['caps'][i - 1])))
    return ('<section class="oc-band oc-band--alt" aria-labelledby="oc-caps"><div class="oc-wrap">%s'
            '<div class="oc-cscreens" data-w2-tabs data-w2-noauto data-tab="1"><div class="oc-cscreens__tabs" role="tablist" aria-label="Capabilities">%s</div>'
            '%s<div class="oc-cscreens__frame">%s</div></div></div></section>'
            % (_head('oc-caps', h2, lead, 'oc-head--wide'), ''.join(tabs), ''.join(panels), ''.join(frames)))


def _caps_chain(d, s, rel, cfg):
    """Evidence: the signal's way through the product, four close-ups in order."""
    h2, lead, cards = d['caps']
    lis = ''.join('<li class="oc-chainshot">%s<figure class="oc-chainshot__pic"><div class="oc-window">%s</div></figure>'
                  '<h3 class="oc-h3">%s</h3><p>%s</p></li>' % (_n(i), _det(rel, *cfg['caps'][i - 1]), _e(h), _e(p))
                  for i, (h, p) in enumerate(cards, 1))
    return ('<section class="oc-band oc-band--alt" aria-labelledby="oc-caps"><div class="oc-wrap">%s<ol class="oc-chainshots">%s</ol></div></section>'
            % (_head('oc-caps', h2, lead, 'oc-head--wide'), lis))


def _caps_deck(d, s, rel, cfg):
    """Strategy: the capabilities as tabs beside one close-up, which changes with the tab."""
    h2, lead, cards = d['caps']
    tabs, wins = [], []
    for i, (h, p) in enumerate(cards, 1):
        tabs.append('<button type="button" role="tab" id="oc-dk-%d" aria-controls="oc-dkp-%d" aria-selected="%s" tabindex="%d" class="oc-ctab">'
                    '%s<span>%s</span></button><div role="tabpanel" id="oc-dkp-%d" aria-labelledby="oc-dk-%d" class="oc-ctab__panel"%s><p>%s</p></div>'
                    % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _n(i), _e(h), i, i, '' if i == 1 else ' hidden', _e(p)))
        shot = cfg['caps'][i - 1]
        if shot is None:
            inner = ('<div class="oc-deck__logos"><ul class="oc-logos">%s</ul><p>%sDelivery status from the engineering system</p></div>'
                     % (''.join(_logo(rel, f, n) for f, n in (('jira.svg', 'Jira'), ('azure_devops.svg', 'Azure DevOps'), ('linear.png', 'Linear'))),
                        s('refresh-cw')))
        else:
            inner = _det(rel, *shot)
        # the whole screen the close-up comes from, behind it, so the stage shows where the part lives
        back = cfg.get('deck_backs', [None] * 4)[i - 1]
        under = ('<div class="oc-window oc-deck__back">%s</div>' % _pair(rel, APP, back[0], back[1], 1600, 1000)) if back else ''
        wins.append('<div class="oc-cshot oc-cshot--%d">%s<div class="oc-window oc-deck__front">%s</div></div>' % (i, under, inner))
    # the heading and the tabs in one column; the close-up on the app's dotted canvas beside them, the height of both
    return ('<section class="oc-band oc-band--alt" aria-labelledby="oc-caps"><div class="oc-wrap">'
            '<div class="oc-deck" data-w2-tabs data-w2-noauto data-tab="1"><div class="oc-deck__side">%s'
            '<div class="oc-cscreens__tabs" role="tablist" aria-label="Capabilities">%s</div></div>'
            '<div class="oc-cscreens__frame oc-deck__stage">%s</div></div></div></section>'
            % (_head('oc-caps', h2, lead), ''.join(tabs), ''.join(wins)))


def _caps_history(d, s, rel, cfg):
    """Shipped: the decision's history read down a time line, before the result to after it."""
    h2, lead, cards = d['caps']
    marks = ['Before the result is known', 'What shipped', 'What tested it', 'What it now supports']
    lis = ''.join('<li class="oc-hist__stop"><p class="oc-hist__when">%s</p><div class="oc-hist__text"><h3 class="oc-h3">%s</h3><p>%s</p></div>'
                  '<figure class="oc-hist__pic"><div class="oc-window">%s</div></figure></li>'
                  % (_e(marks[i - 1] if i <= len(marks) else ''), _e(h), _e(p), _det(rel, *cfg['caps'][i - 1]))
                  for i, (h, p) in enumerate(cards, 1))
    return ('<section class="oc-band oc-band--alt" aria-labelledby="oc-caps"><div class="oc-wrap">%s<ol class="oc-hist">%s</ol></div></section>'
            % (_head('oc-caps', h2, lead, 'oc-head--wide'), lis))


CAPS = {'invest': _caps_tabs, 'evidence': _caps_chain, 'strategy': _caps_deck, 'shipped': _caps_history}


def build(main_el, page):
    cfg = PAGES.get(page.strip('/'))
    if cfg is None or main_el.find(cls='oc-hero') is not None:
        return False
    secs = [s for s in main_el.children if not s.is_text and s.tag == 'section']
    if len(secs) < 9 or main_el.find(cls='sol-sage-panel') is None:
        return False
    rel = '../' * len([p for p in page.strip('/').split('/') if p])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)
    d = _read(main_el)
    key = cfg['key']
    H = []

    # ---- hero ----
    H.append(
        '<section class="oc-hero" aria-labelledby="oc-title"><div class="oc-wrap oc-hero__grid">'
        '<div class="oc-hero__text">%s<h1 id="oc-title" class="oc-hero__title">%s</h1>'
        '<p class="oc-hero__lede">%s</p><div class="oc-actions">%s</div>'
        '<p class="oc-hero__note">%s<span>%s</span></p></div>%s</div></section>'
        % (d['crumb'].html() if d['crumb'] is not None else '', _e(d['h1']), _e(d['lede']), d['ctas'],
           s('info'), _e(d['note']), HEROES[key](d, s, rel)))

    # ---- what goes wrong: a sticky heading beside four plain rows ----
    h2, lead, items = d['prob']
    rows = ''.join('<li class="oc-wrong"><span class="oc-wrong__icon">%s</span><h3 class="oc-h3">%s</h3><p>%s</p></li>'
                   % (s(cfg['problem'][i % 4]), _e(h), _e(p)) for i, (h, p) in enumerate(items))
    H.append(
        '<section class="oc-band oc-band--alt" id="problem" aria-labelledby="oc-problem"><div class="oc-wrap oc-split oc-split--sticky">'
        '<div class="oc-sticky"><h2 id="oc-problem" class="oc-h2">%s</h2><p class="oc-lede">%s</p></div>'
        '<ul class="oc-wrongs">%s</ul></div></section>' % (_e(h2), _e(lead), rows))

    # ---- the chain of questions, the mechanism, Sage: each page its own picture ----
    H.append(PATHS[key](d, s, rel))
    H.append(_mech(d, s, rel, cfg))
    H.append(_sage(d, s, rel, cfg))

    # ---- the limit, said plainly ----
    h2, p = d['limit']
    H.append(
        '<section class="oc-band oc-band--alt oc-band--limit" aria-labelledby="oc-limit"><div class="oc-wrap oc-limit">'
        '<span class="oc-limit__icon">%s</span><h2 id="oc-limit" class="oc-h2">%s</h2><div class="oc-limit__body"><p class="oc-limit__text">%s</p></div>'
        '</div></section>' % (s('alert-circle'), _e(h2), _e(p)))

    H.append(_example(d, s, rel, cfg))
    H.append(CAPS[key](d, s, rel, cfg))

    close = d['close']
    roles.link_demo(close)
    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    main_el.append(close)
    for n in dom.raw('<script src="%sassets/js/pages/outcomes.js" defer></script>' % rel):
        main_el.append(n)
    main_el.add_class('oc', 'oc--' + key)
    return True
