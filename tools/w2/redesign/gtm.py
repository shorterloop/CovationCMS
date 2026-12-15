"""Solutions by go-to-market motion (round 2, 2026-12-13).

Nine pages share one copy template (how you work today, what it costs, a better way, four stages, what stays).
Round 1 gave five of them their own hero over one shared middle; the owner found the middle too alike. Now every
page has its own hero and its own middle, each drawn from its subject:

- solutions/sales-led: the scale (hero), the roadmap as a deal ledger, a T-account of what an ask brings and what
  it costs, the opportunities list with its revenue column magnified, the stages as a CRM pipeline.
- sales-led-teams: two FlowDesk asks folding into one problem (hero), the ask relayed from prospect to engineering,
  five tickets that all say Urgent, the asks and the problem as two windows, the stages as a staircase.
- solutions/enterprise-led: the revenue map (hero), a QBR timeline that repeats, one product forking into custom
  ones, the renewal commitment redlined from feature to outcome, the stages beside the screens they use.
- solutions/founder-led: the vision read for its assumptions (hero), the founder's memo with its routing slip and
  the next idea on top, one person at the hub, the vision and the assumptions as answering windows, the stages
  as a memo with the app in its margin.
- solutions/product-led-growth: the votes weighed (hero), a changelog, a funnel of users and customers, a feedback
  item magnified, the round-1 stage dial (now the only one).
- solutions/engineering-led: the trace (hero), the rebuild as a Gantt bar, a tight grouping off target, the RFC
  with two new fields beside the strategy tree, the stages as a commit log.
- solutions/data-led: a FlowDesk KPI paired with what customers said (hero), the 6% drop on a chart, the blind
  spots, the experiments board and one experiment, the stages as notebook cells.
- solutions/delivery-led: the backlog with its why (hero), a sprint board, output against outcome, the backlog
  and the bet, the stages as lanes that start in turn.
- solutions/product-agencies: a client spec read requirement by requirement (hero), the sign-off sheet, a risk
  register, the client's documents with their claims magnified, the stages as two swimlanes.

Round 3 (half-empty sections): no heading sits alone over empty width. sales-led-teams adds the asks up beside "the sum of
what deals asked for" and sets its two windows beside the approach; sales-led's cost is a ledger (gains under the heading,
five costs two to a row); data-led's approach sits beside its windows; enterprise-led's redlined clause and its questions
sit beside the approach; delivery-led's board shows what the sprint is measured by; every founder-led stage has a margin.

Screenshots are the FlowDesk demo product (assets/images/app/, 2880x1800) and native-resolution detail crops
(assets/images/app/detail/gtm-*). Tokens and Geist only.
"""
import os
import re
from html import escape

from .. import demo
from .. import dom
from .. import icons as I

APP = 'assets/images/app/'
DET = 'assets/images/app/detail/'
LOGOS = 'assets/images/logos/integrations/'

SHOT_ALT = {
    'opportunities': 'The opportunities list in the FlowDesk demo product: five customer problems, each with its team, status and revenue impact.',
    'feedback': 'The Feedback page in the FlowDesk demo product: ideas and pain points from named customer accounts, with votes, totals and segment activity.',
    'roadmap': 'The FlowDesk 2026 roadmap in the demo product: Now, Next and Later lanes grouped by objective, holding opportunities and epics.',
    'assumptions': 'The Assumptions page in the FlowDesk demo product: assumptions Sage suggests from the roadmap, four counts of what to test, and a table with each assumption\'s evidence label.',
    'strategy-tree': 'The strategy builder in the FlowDesk demo product: two objectives, the opportunities under them, a solution under each, and the experiments that test them.',
    'sage-top': 'A Sage answer in the FlowDesk demo product: the question about roadmap items resting on untested assumptions, then a table of each item, the assumption behind it and what the evidence says.',
    'evidence-data': 'Evidence data in the FlowDesk demo product: uploaded documents such as a PRD, an OKR doc, CSAT research and meeting notes, each with its processing status.',
    'version': 'A version in the FlowDesk demo product: Ticket complexity classifier with its hypothesis, one success criterion, its scope and its activity.',
    'experiment': 'An experiment in the FlowDesk demo product: auto-send at a 0.88 confidence threshold on five accounts, with its stages, what it needs before it can start, and its hypothesis.',
    'experiments': 'The Experiments board in the FlowDesk demo product: planned, running, reviewing and finished experiments, such as a cohort check on whether deflection rate drives renewal.',
    'integrations': 'The integrations catalog in the FlowDesk demo product: categories of tools on the left, such as CRM, product analytics and support, and app cards to link.',
    'solutions': 'The solutions list in the FlowDesk demo product: five solutions, each with the version that delivers it, its team and its status.',
    'release': 'A release in the FlowDesk demo product: AI deflection v2 launch, with its description, the two versions in scope and its activity.',
    'vision': 'The product vision in the FlowDesk demo product: the vision statement, and who it is for, what they need, what is built and what the company gains.',
    'backlog': 'The product backlog in the FlowDesk demo product: five epics, from a retrieval-augmented deflection pipeline to proactive account satisfaction alerting, each with its status.',
}

# detail crops at native resolution: source capture and box in its 2880x1800 pixels (tools: scratch crop.py)
DETAIL = {
    'gtm-opp-revenue': ('opportunities', (2040, 380, 2740, 880),
                        'Close-up of the FlowDesk opportunities list: each problem\'s status and revenue impact, from $1,860,000 down to $310,000.'),
    'gtm-opp-titles': ('opportunities', (400, 380, 1440, 880),
                       'Close-up of the FlowDesk opportunities: OPP-1 to OPP-5, each a customer problem, such as stop two agents answering the same customer.'),
    'gtm-fb-vote': ('feedback', (160, 1150, 1400, 1390),
                    'Close-up of one FlowDesk feedback item: ISSUE-1, the deflection engine quoted the wrong refund policy, 7 votes, a pain point from Velox.'),
    'gtm-kpi': ('dashboard', (220, 1288, 1060, 1800),
                'The AI deflection rate KPI in the FlowDesk demo product: 33 percent, up 2 on the previous period, against a target of 45 percent, with its chart from July to December.'),
    'gtm-tree-branch': ('strategy-tree', (440, 340, 1290, 1180),
                        'Close-up of the FlowDesk strategy tree: objective OBJ-1, increase the AI deflection rate, then opportunity OPP-1 under it, then solution SOL-1, the AI deflection engine v2.'),
    'gtm-labels': ('assumptions', (160, 1360, 1580, 1800),
                   'Close-up of the FlowDesk assumptions table: each assumption with its importance and its evidence label, such as Evidence disagrees and No evidence found.'),
    'gtm-evidence-files': ('evidence-data', (300, 620, 1260, 1500),
                           'Close-up of FlowDesk\'s uploaded documents: a PRD, a persona doc, an OKR doc, CSAT research, a product strategy, a roadmap, a competitive brief and a sales deck summary.'),
    'gtm-release-head': ('release', (120, 190, 1300, 480),
                         'Close-up of a FlowDesk release: REL-46, AI deflection v2 launch, with 2 versions, 2 scope items and a target of Dec 30, 2026.'),
    'gtm-version-criteria': ('version', (140, 850, 1560, 1180),
                             'Close-up of a FlowDesk version\'s success criteria: average deflection rate reaches the H1 target of 35% and deflection accuracy reaches 88%.'),
    # round 4 (content pass, 2026-12-13)
    'gtm-fb-senders': ('feedback', (150, 630, 1250, 1400),
                       'Three feedback items in the FlowDesk demo product, each with its type and the customer who sent it: people at Forma Analytics, Nortech Cloud and Velox.'),
    'gtm-sage-suggests': ('assumptions', (160, 256, 2840, 1000),
                          'Sage\'s suggested assumptions in the FlowDesk demo product: Sage suggests 52 assumptions from the roadmap, opportunities and personas. '
                          'Each says where Sage found it, with Dismiss and Add as assumption, and nothing is added until someone accepts it.'),
    'gtm-versions-tally': ('versions', (160, 388, 2840, 585),
                           'The version counts in the FlowDesk demo product: four active bets, none waiting for results, 0 of 1 bets paid off with 1 inconclusive, '
                           'and the next release, REL-46, planned for Dec 30, 2026.'),
    # W2, round 4: product-led growth, engineering-led, data-led, delivery-led
    'gtm-exp-interview': ('experiments', (176, 1300, 796, 1800),
                          'Close-up of the FlowDesk experiments board: an analytics cohort check asking whether deflection rate drives renewal, '
                          'and agent interviews asking whether duplicate responses are still the top complaint.'),
    'gtm-doc-unread': ('evidence-data', (190, 1290, 2810, 1610),
                       'Two rows of FlowDesk\'s uploaded documents: a competitive brief marked Ready, and a sales deck summary marked Not Read, with the '
                       'note that Sage couldn\'t tell what kind of document it is, and buttons to try reading again or ask Sage to read it anyway.'),
    'gtm-sage-baseline': ('sage-top', (1090, 1034, 2502, 1393),
                          'Close-up of a Sage answer in the FlowDesk demo product: for OPP-1, raise deflection from 28% to 45%, Sage reads the '
                          'assumption that 28% is the true baseline, and notes that sources conflict: the roadmap and an August digest say 28%, a '
                          'KPI record shows 33%, and customer interviews cite 31% and 24%.'),
    'gtm-exp-gate': ('experiment', (160, 190, 2840, 900),
                     'The top of a FlowDesk experiment: Auto-send at a 0.88 confidence threshold on five accounts, planned, with the steps Planned, '
                     'Running, Reviewing results and Finished, and a notice that before it can start it needs at least one assumption to test '
                     'and at least one success target with a number.'),
    'gtm-versions-bets': ('versions', (165, 715, 2715, 1270),
                          'Close-up of FlowDesk\'s versions: three solutions, each with one version and its bet, status, exposure, outcome and release, '
                          'such as VER-203, a ticket complexity classifier, done, partially exposed, with an inconclusive outcome.'),
    # an existing crop (made for asana-alternative), reused: 678 by 592
    'compare-version-activity': ('version', (2150, 1205, 2828, 1797),
                                 'The activity of a FlowDesk version, newest first: verdict, hypothesis inconclusive; exposure changed from not exposed '
                                 'to partial; assessment started; status changed from planned to in progress; version created.'),
    # an existing crop (made for the outcomes pages), reused: 2672 by 570
    'outcomes-roadmap-lane': ('roadmap', (164, 300, 2836, 870),
                              'The FlowDesk 2026 roadmap in the demo product, close up: Now reads committed, in motion; Next reads validated, queued; Later reads directional. '
                              'The Deflection quality lane holds EP-1, OPP-4, EP-5, OPP-2 and EP-3 across them.'),
}

# today's roles -> icon
ROLE_ICON = {
    'prospect': 'user', 'sales': 'handshake', 'product': 'roadmap', 'engineering': 'box',
    'enterprise customer': 'landmark', 'account manager': 'handshake', 'next qbr': 'calendar',
    'founder': 'lightbulb', 'next month': 'calendar', 'free user': 'user', 'team': 'users', 'release': 'rocket',
    'engineer': 'file-text', 'architecture review': 'check-circle', 'customers': 'users',
    'dashboard': 'activity', 'analyst': 'search', 'result': 'trending-up', 'stakeholder': 'user',
    'product owner': 'list', 'sprint review': 'check-circle', 'client': 'landmark', 'agency': 'handshake', 'launch': 'rocket',
}

# PLG keeps round 1's stage dial: the part of each capture a stage shows (left, top, width, as % of the capture)
CROP = {
    'integrations': (6, 8, 70), 'opportunities': (5.5, 6, 75), 'evidence-data': (6, 7.5, 70), 'experiments': (5.5, 6, 74),
}
PAGES = {
    'solutions/sales-led': 'sales', 'sales-led-teams': 'slt', 'solutions/enterprise-led': 'ent',
    'solutions/founder-led': 'founder', 'solutions/product-led-growth': 'plg', 'solutions/engineering-led': 'eng',
    'solutions/data-led': 'data', 'solutions/delivery-led': 'deliv', 'solutions/product-agencies': 'agency',
}


def _crop(name):
    left, top, width = CROP[name]
    z = 100.0 / width
    k = z / (z - 1)
    return round(left * k, 2), round(top * k, 2), round(z, 3)


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')



# ---------------------------------------------------------------------------------------------------------
# the page's words
# ---------------------------------------------------------------------------------------------------------

def _read(main_el):
    secs = [s for s in main_el.children if not s.is_text and s.tag == 'section']
    W = {'secs': secs}
    for s in secs:
        if s.has_class('page-hero'):
            W['hero'] = s
        elif s.has_class('pg-close'):
            W['close'] = s
        elif s.find(cls='lb-card-trail') is not None:
            W['today'] = s
        elif s.find(cls='lb-callout') is not None:
            W['shift'] = s
        elif s.find(tag='table') is not None:
            W['stages'] = s
        elif s.find(cls='lb-list--arrow') is not None:
            W['keeps'] = s
        elif s.find(cls='lb-list') is not None:
            W['problem'] = s
        elif s.find(tag='a') is not None and 'white-papers' in (s.find(tag='a').attrs.get('href') or ''):
            W['paper'] = s
    return W


def _head(sec):
    return _t(sec.find(tag='h2')), [_t(p) for p in sec.find_all(tag='p') if 'rt-p' in p.classes()]


# ---------------------------------------------------------------------------------------------------------
# heroes: one live piece per motion
# ---------------------------------------------------------------------------------------------------------

def _bar(s, area):
    return ('<div class="gt-win__bar"><span class="gt-win__mark" aria-hidden="true">FL</span><span class="gt-win__crumb">'
            'FlowDesk<span aria-hidden="true">/</span>%s</span><span class="gt-win__tag">Demo product</span></div>' % _e(area))


def _hero_sales(s, W):
    step1 = W['steps'][0][1]
    q = W['questions']
    rows = [('inbox', 'Support ticket', 'Renewing this quarter'), ('activity', 'Call transcript', 'Up for expansion'),
            ('file-text', 'Interview note', 'Existing customer'), ('message-square', 'Call log', 'New business')]
    ev = ''.join('<li class="gt-ev gt-ev--%d"><span class="gt-ev__icon">%s</span><span class="gt-ev__kind">%s</span>'
                 '<span class="gt-ev__acct">%s</span></li>' % (i + 1, s(ic), _e(k), _e(a)) for i, (ic, k, a) in enumerate(rows))
    piece = (
        '<figure class="gt-live gt-scale" aria-labelledby="gt-scale-cap">'
        '<div class="gt-scale__rig" aria-hidden="true"><span class="gt-scale__beam"></span><span class="gt-scale__post"></span></div>'
        '<div class="gt-scale__pans">'
        '<div class="gt-pan gt-pan--ask"><div class="gt-card">'
        '<p class="gt-card__kind">%sThe deal ask</p><p class="gt-card__quote">%s</p>'
        '<p class="gt-card__foot"><span class="gt-pill gt-pill--warning">Deal size attached</span></p></div></div>'
        '<div class="gt-pan gt-pan--base"><div class="gt-card">'
        '<p class="gt-card__kind">%sEvidence from every account</p><ul class="gt-evs">%s</ul></div></div>'
        '</div>'
        '<figcaption id="gt-scale-cap" class="gt-live__cap">%s<span><strong>%s</strong> %s</span></figcaption>'
        '</figure>'
        % (s('handshake'), _e(step1), s('users'), ev, s('scale'), _e(q[0]), _e(q[1])))
    return piece, True


def _hero_ent(s, W):
    step1 = W['steps'][0][1]
    m = re.search(r'“(.*)”', step1)
    ask = m.group(1) if m else step1
    # the two requests in the QBR quote
    m2 = re.search(r'need (.*?) and (?:a )?(.*?) by renewal', ask)
    reqs = [m2.group(1), m2.group(2)] if m2 else ['SAML groups', 'custom audit export']
    reqs = [r[0].upper() + r[1:] for r in reqs]
    # the base: one account is a third of the revenue (6 x 4 grid, the big tile takes 8 of 24 cells)
    tiles = [('3 / span 2', '1 / span 2', 1), ('5', '1 / span 2', 0), ('6', '1', 1), ('6', '2', 0), ('3', '3 / span 2', 1),
             ('4 / span 2', '3', 0), ('6', '3', 1), ('4', '4', 1), ('5', '4', 0), ('6', '4', 1)]
    small = ''.join('<span class="gt-tile gt-tile--%d%s" style="grid-column:%s;grid-row:%s"></span>'
                    % (i + 1, ' gt-tile--shared' if sh else '', c, r) for i, (c, r, sh) in enumerate(tiles))
    tabs = ''.join(
        '<button type="button" role="tab" id="gt-req-%d" aria-controls="gt-reqp-%d" aria-selected="%s" tabindex="%d" class="gt-seg__tab">%s</button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _e(r)) for i, r in enumerate(reqs, 1))
    outs = [('success', 'users', 'Other accounts asked for something similar.'), ('warning', 'user', 'Only this account asked for it.')]
    panels = ''.join(
        '<p role="tabpanel" id="gt-reqp-%d" aria-labelledby="gt-req-%d" class="gt-base__out gt-base__out--%s"%s>%s%s</p>'
        % (i, i, tone, '' if i == 1 else ' hidden', s(ic), _e(w)) for i, (tone, ic, w) in enumerate(outs, 1))
    piece = (
        '<figure class="gt-live gt-base" data-w2-tabs data-w2-noauto data-tab="1" aria-labelledby="gt-base-cap">'
        '<div class="gt-base__head"><p class="gt-card__kind">%sAt the QBR, one enterprise customer asks</p>'
        '<div class="gt-seg" role="tablist" aria-label="Requests from the QBR">%s</div></div>'
        '<div class="gt-base__map" aria-hidden="true">'
        '<span class="gt-tile gt-tile--big"><span class="gt-tile__name">Enterprise customer</span>'
        '<span class="gt-tile__note">A third of the revenue</span></span>%s</div>'
        '%s'
        '<figcaption id="gt-base-cap" class="gt-live__cap gt-live__cap--quiet">%s<span>Every account you serve, sized by revenue. '
        'Pick a request to see which serve one account and which serve the whole base.</span></figcaption>'
        '</figure>'
        % (s('landmark'), tabs, small, panels, s('layout-grid')))
    return piece, False


def _hero_founder(s, W):
    q = W['questions']
    claims = [(1, 'We can raise the deflection rate from 28% to 45% while average CSAT stays at or above 4.2/5.', 'danger', 'Evidence disagrees'),
              (1, 'Customers who get a correct AI-deflected answer are more satisfied than customers whose ticket an agent handles.', 'neutral', 'No evidence found'),
              (2, 'Agents take a median of 6.2 hours to resolve a ticket, so today’s process is too slow.', 'quiet', 'Not checked yet')]
    rows = ''.join(
        '<li class="gt-claim gt-claim--%d"><span class="gt-pin" aria-hidden="true">%d</span><span class="gt-claim__text">%s</span>'
        '<span class="gt-pill gt-pill--%s">%s</span></li>' % (i + 1, n, _e(c), tone, _e(lab)) for i, (n, c, tone, lab) in enumerate(claims))
    piece = (
        '<figure class="gt-live gt-memo" aria-labelledby="gt-memo-cap">%s'
        '<div class="gt-memo__body">'
        '<p class="gt-memo__kind">%sNorth star</p>'
        '<p class="gt-memo__text">Let support teams absorb growing ticket volume without growing headcount, by '
        '<mark class="gt-mk gt-mk--1">resolving the routine automatically<span class="gt-pin" aria-hidden="true">1</span></mark> and '
        '<mark class="gt-mk gt-mk--2">giving agents their time back for the hard cases<span class="gt-pin" aria-hidden="true">2</span></mark>.</p>'
        '<p class="gt-memo__read">%sWhat it depends on</p>'
        '<ul class="gt-claims">%s</ul></div>'
        '<figcaption id="gt-memo-cap" class="gt-live__cap">%s<span><strong>%s</strong> %s</span></figcaption>'
        '</figure>'
        % (_bar(s, 'Product vision'), s('sparkles'), s('sparkles'), rows, s('help-circle'), _e(q[0]), _e(q[1])))
    return piece, True


def _hero_plg(s, W):
    st = W['steps']
    m = re.search(r'“(.*)”', st[0][1])
    ask = m.group(1) if m else st[0][1]
    votes = re.search(r'(\d+) votes', st[1][1])
    n = votes.group(1) if votes else '300'
    tabs = ''.join(
        '<button type="button" role="tab" id="gt-vote-%d" aria-controls="gt-votep-%d" aria-selected="%s" tabindex="%d" class="gt-seg__tab">%s</button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, w) for i, w in enumerate(['Count the votes', 'Weigh by who pays'], 1))
    favor = W.get('favor', 'Vote counts favor the largest group, and most of that group will never pay.')
    panels = ('<p role="tabpanel" id="gt-votep-1" aria-labelledby="gt-vote-1" class="gt-votes__say">%s%s</p>'
              '<p role="tabpanel" id="gt-votep-2" aria-labelledby="gt-vote-2" class="gt-votes__say" hidden>%s%s</p>'
              % (s('roadmap'), _e(st[1][1]), s('circle-dollar'), _e(favor)))
    piece = (
        '<figure class="gt-live gt-votes" data-w2-tabs data-w2-noauto data-tab="1" aria-labelledby="gt-votes-cap">'
        '<div class="gt-votes__item"><span class="gt-votes__up">%s<span>%s</span></span>'
        '<div><p class="gt-votes__title">%s</p><p class="gt-votes__meta"><span class="gt-tag">Idea</span>%s in the feedback widget</p></div></div>'
        '<div class="gt-seg" role="tablist" aria-label="How to read the votes">%s</div>'
        '<div class="gt-votes__bar" aria-hidden="true"><span class="gt-votes__part gt-votes__part--free"><span>Free accounts</span></span>'
        '<span class="gt-votes__part gt-votes__part--paid"></span></div>'
        '<p class="gt-votes__total" aria-hidden="true">%s votes</p>'
        '%s'
        '<div class="gt-votes__after" aria-hidden="true"><span class="gt-votes__line"><span class="gt-votes__ship">Shipped</span></span></div>'
        '<figcaption id="gt-votes-cap" class="gt-live__cap">%s<span><strong>%s</strong> %s</span></figcaption>'
        '</figure>'
        % (s('arrow-up'), n, _e(ask), _e(st[0][0]), tabs, n, panels, s('trending-up'), _e(st[2][1]), _e(st[3][1])))
    return piece, False


def _hero_eng(s, W):
    st = W['steps']
    m = re.search(r'“(.*)”', st[0][1])
    rfc = m.group(1).rstrip('.') if m else st[0][1]
    q = W['questions']
    t1 = [('file-text', 'RFC', 'The technical bet', rfc, 'neutral', 'Design is sound'),
          ('target', '', 'Customer problem it serves', 'None named', 'danger', ''),
          ('trending-up', '', 'Objective it moves', 'None named', 'danger', '')]
    t2 = [('box', 'EP-1', 'The work', 'Retrieval-augmented deflection pipeline', 'info', 'Now'),
          ('lightbulb', 'SOL-1', 'Solution', 'AI deflection engine v2 on a retrieval-augmented pipeline', 'neutral', ''),
          ('target', 'OPP-1', 'Customer problem it serves', 'Raise the deflection rate from 28 percent to 45 percent', 'neutral', ''),
          ('trending-up', 'OBJ-1', 'Objective it moves', 'Increase the AI deflection rate', 'neutral', '')]

    def chain(rows, ok):
        out = []
        for i, (ic, key, lev, name, tone, chip) in enumerate(rows):
            empty = name == 'None named'
            out.append(
                '<li class="gt-node gt-node--%d%s"><span class="gt-node__icon">%s</span><span class="gt-node__lev">%s</span>'
                '<span class="gt-node__name">%s%s</span>%s</li>'
                % (i + 1, ' gt-node--empty' if empty else '', s(ic), _e(lev),
                   ('<span class="gt-key">%s</span>' % _e(key)) if key else '', _e(name),
                   ('<span class="gt-pill gt-pill--%s">%s</span>' % (tone, _e(chip))) if chip else ''))
        return '<ol class="gt-chain gt-chain--%s">%s</ol>' % ('ok' if ok else 'gap', ''.join(out))

    tabs = ''.join(
        '<button type="button" role="tab" id="gt-tr-%d" aria-controls="gt-trp-%d" aria-selected="%s" tabindex="%d" class="gt-seg__tab">%s</button>'
        % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, w) for i, w in enumerate(['The RFC', 'A FlowDesk epic'], 1))
    piece = (
        '<figure class="gt-live gt-trace" data-w2-tabs data-w2-noauto data-tab="1" aria-labelledby="gt-trace-cap">'
        '<div class="gt-trace__head"><p class="gt-card__kind">%sTrace it back</p>'
        '<div class="gt-seg" role="tablist" aria-label="Pick the work to trace">%s</div></div>'
        '<div role="tabpanel" id="gt-trp-1" aria-labelledby="gt-tr-1" class="gt-trace__panel">%s</div>'
        '<div role="tabpanel" id="gt-trp-2" aria-labelledby="gt-tr-2" class="gt-trace__panel" hidden>%s</div>'
        '<figcaption id="gt-trace-cap" class="gt-live__cap">%s<span><strong>%s</strong> %s</span></figcaption>'
        '</figure>'
        % (s('git-branch'), tabs, chain(t1, False), chain(t2, True), s('help-circle'), _e(q[0]), _e(q[1])))
    return piece, False



# ---------------------------------------------------------------------------------------------------------
# pictures
# ---------------------------------------------------------------------------------------------------------

def _pair(rel, name, alt, cls, eager=False):
    """A full FlowDesk screen, light and dark."""
    load = 'eager' if eager else 'lazy'
    img = '<img class="%s %s" src="%s%s%s.webp" alt="%s" width="2880" height="1800" loading="%s" decoding="async">'
    return (img % (cls, 'w2-shot--light', rel, APP, name, _a(alt), load)
            + img % (cls, 'w2-shot--dark', rel, APP, name + '-dark', '', load))


def _det(rel, name, cls, eager=False):
    """A detail crop at native resolution, light and dark."""
    src, (x0, y0, x1, y1), alt = DETAIL[name]
    load = 'eager' if eager else 'lazy'
    img = '<img class="%s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" loading="%s" decoding="async">'
    return (img % (cls, 'w2-shot--light', rel, DET, name, _a(alt), x1 - x0, y1 - y0, load)
            + img % (cls, 'w2-shot--dark', rel, DET, name + '-dark', '', x1 - x0, y1 - y0, load))


def _nw(name):
    """Show a crop no wider than half its pixels (sharp at 2x)."""
    _, (x0, y0, x1, y1), _ = DETAIL[name]
    return '--nw:%dpx' % ((x1 - x0) // 2)


def _lens(name):
    """Where a detail crop sits in its full capture, as % custom properties."""
    _, (x0, y0, x1, y1), _ = DETAIL[name]
    return '--lx:%.2f%%;--ly:%.2f%%;--lw:%.2f%%;--lh:%.2f%%' % (x0 / 28.8, y0 / 18.0, (x1 - x0) / 28.8, (y1 - y0) / 18.0)


def _demo_link(words='FlowDesk demo product'):
    return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (_a(demo.url('customer-support')), _e(words))


def _pins(pins):
    """Numbered pins over a picture: (n, x%, y%)."""
    return ''.join('<span class="gt-pinmark" style="--x:%s%%;--y:%s%%" aria-hidden="true">%d</span>' % (x, y, n) for n, x, y in pins)


def _duo(C, back, det, cap, pins=(), back_pins=(), mod=''):
    """A full window with its magnified detail laid over it; a lens on the window shows where the detail comes from."""
    rel = C['rel']
    return (
        '<figure class="gt-duo%s">'
        '<div class="gt-duo__back">%s<span class="gt-duo__lens" style="%s" aria-hidden="true"></span>%s</div>'
        '<div class="gt-duo__front" style="%s">%s%s</div>'
        '<figcaption class="gt-figcap">%s</figcaption></figure>'
        % (' gt-duo--' + mod if mod else '', _pair(rel, back, SHOT_ALT[back], 'gt-duo__img'), _lens(det), _pins(back_pins),
           _nw(det), _det(rel, det, 'gt-duo__img'), _pins(pins), cap))


def _stack(C, back, front, back_tag, front_tag, cap, pins_back=(), pins_front=(), mod=''):
    """Two screens that answer each other: the front one slides over the back one at an offset."""
    rel, s = C['rel'], C['s']
    return (
        '<figure class="gt-stack%s">'
        '<div class="gt-stack__win gt-stack__win--back"><p class="gt-stack__tag">%s%s</p><div class="gt-stack__shot">%s%s</div></div>'
        '<div class="gt-stack__win gt-stack__win--front"><p class="gt-stack__tag">%s%s</p><div class="gt-stack__shot">%s%s</div></div>'
        '<figcaption class="gt-figcap">%s</figcaption></figure>'
        % (' gt-stack--' + mod if mod else '', s(back_tag[0]), _e(back_tag[1]), _pair(rel, back, SHOT_ALT[back], 'gt-stack__img'),
           _pins(pins_back), s(front_tag[0]), _e(front_tag[1]), _pair(rel, front, SHOT_ALT[front], 'gt-stack__img'), _pins(pins_front), cap))


def _questions(C, cls=''):
    """The two questions before you commit, numbered as the pins that point at them."""
    qs = ''.join('<li class="gt-ask"><span class="gt-pin gt-pin--lg" aria-hidden="true">%d</span><p>%s</p></li>' % (i + 1, _e(q))
                 for i, q in enumerate(C['questions']) if q)
    return ('<div class="gt-asks %s"><p class="gt-asks__title">%s%s</p><ol class="gt-asks__list">%s</ol></div>'
            % (cls, C['s']('help-circle'), _e(C['q_title']), qs))


def _logo(C, f, cls='gt-logo'):
    return '<img class="%s" src="%s%s%s" alt="" width="20" height="20" loading="lazy" decoding="async">' % (cls, C['rel'], LOGOS, f)


# ---------------------------------------------------------------------------------------------------------
# section frames
# ---------------------------------------------------------------------------------------------------------

def _ledes(ps, cls='gt-lede'):
    return ''.join('<p class="%s">%s</p>' % (cls, _e(p)) for p in ps if p)


def _band(hid, inner, alt=False, mod=''):
    return ('<section class="gt-band%s%s" aria-labelledby="%s"><div class="gt-wrap">%s</div></section>'
            % (' gt-band--alt' if alt else '', ' ' + mod if mod else '', hid, inner))


def _h2(hid, text):
    return '<h2 id="%s" class="gt-h2">%s</h2>' % (hid, _e(text))


def _stage_name(raw):
    m = re.match(r'(\d+)\s*·\s*(.*)', raw)
    return (m.group(1), m.group(2)) if m else ('', raw)


def _keeps(C, mod='', logos=None, extra='', alt=True):
    s = C['s']

    def item(t):
        lg = ''
        for name, f in (logos or {}).items():
            if re.search(r'\b%s\b' % re.escape(name), t):
                lg = _logo(C, f, 'gt-keep__logo')
        return '<li class="gt-keep">%s%s<p>%s</p></li>' % (s('check'), lg, _e(t))
    return _band('gt-keeps', '<div class="gt-keeps-wrap%s"><div><h2 id="gt-keeps" class="gt-h2">%s</h2><ul class="gt-keeps">%s</ul></div>%s</div>'
                 % (' ' + mod if mod else '', _e(C['kp_h2']), ''.join(item(t) for t in C['kept']), extra), alt=alt)


def _paper(C):
    paper = C.get('paper')
    if paper is None:
        return ''
    pa = paper.find(tag='a')
    return ('<div class="gt-paper"><span class="gt-paper__icon" aria-hidden="true">%s</span><div class="gt-paper__text">'
            '<h3 class="gt-paper__title">%s</h3><p>%s</p></div><a href="%s" class="btn btn--secondary">%s</a></div>'
            % (C['s']('book-open'), _e(_t(paper.find(tag='h2'))), _e(_t(paper.find(cls='lead'))),
               _a(pa.attrs.get('href', '')), _e(_t(pa))))


def _dl(C, change, does, cls='gt-dl'):
    return ('<dl class="%s"><dt>%s</dt><dd>%s</dd><dt class="gt-dl__brand">%s</dt><dd>%s</dd></dl>'
            % (cls, _e(C['heads'][1]), _e(change), _e(C['heads'][2]), _e(does)))


# ---------------------------------------------------------------------------------------------------------
# new heroes (pages that had none in round 1)
# ---------------------------------------------------------------------------------------------------------

def _hero_slt(s, W):
    asks = [('IDEA-3', 'Idea', 'Real-time presence indicator on tickets', 'FA', 'Forma Analytics'),
            ('ISSUE-2', 'Pain point', 'Two agents sent different answers to one customer', 'NC', 'Nortech Cloud')]
    cards = ''.join(
        '<li class="gq-ask gq-ask--%d"><p class="gq-ask__top"><span class="gt-key">%s</span><span class="gt-tag">%s</span></p>'
        '<p class="gq-ask__title">%s</p><p class="gq-ask__who"><span class="gq-av" aria-hidden="true">%s</span>%s</p></li>'
        % (i + 1, k, t, _e(title), av, _e(acct)) for i, (k, t, title, av, acct) in enumerate(asks))
    items = ''.join('<li><span class="gq-item__dot" aria-hidden="true"></span>%s</li>' % _e(a[2]) for a in asks)
    tabs = ''.join(
        '<button type="button" role="tab" id="gq-m-%d" aria-controls="gq-mp-%d" aria-selected="%s" tabindex="%d" class="gt-seg__tab">%s</button>'
        % (i, i, 'true' if i == 2 else 'false', 0 if i == 2 else -1, w) for i, w in enumerate(['As two asks', 'As one problem'], 1))
    q = W['questions']
    piece = (
        '<figure class="gt-live gq-merge" data-w2-tabs data-w2-noauto data-tab="2" aria-labelledby="gq-merge-cap">'
        '<div class="gq-merge__head"><p class="gt-card__kind">%sTwo asks from two FlowDesk accounts</p>'
        '<div class="gt-seg" role="tablist" aria-label="How to read the asks">%s</div></div>'
        '<div class="gq-merge__body"><ul class="gq-asks">%s</ul><span class="gq-merge__join" aria-hidden="true">%s</span>'
        '<div role="tabpanel" id="gq-mp-1" aria-labelledby="gq-m-1" class="gq-out gq-out--two" hidden>'
        '<p class="gq-out__label">%sOn the roadmap</p><ul class="gq-items">%s</ul><p class="gq-out__note">Two items, one per ask.</p></div>'
        '<div role="tabpanel" id="gq-mp-2" aria-labelledby="gq-m-2" class="gq-out gq-out--one">'
        '<p class="gq-out__label">%sThe problem behind them</p>'
        '<div class="gq-opp"><p class="gq-opp__top"><span class="gt-key">OPP-4</span><span class="gt-pill gt-pill--neutral">To-Do</span></p>'
        '<p class="gq-opp__title">Stop two agents answering the same customer</p>'
        '<dl class="gq-opp__dl"><div><dt>Revenue impact</dt><dd>$310,000</dd></div><div><dt>Team</dt><dd>Agent Experience</dd></div></dl></div></div>'
        '</div>'
        '<figcaption id="gq-merge-cap" class="gt-live__cap">%s<span><strong>%s</strong> %s</span></figcaption>'
        '</figure>'
        % (s('users'), tabs, cards, s('chevron-right'), s('roadmap'), items, s('target'), s('help-circle'), _e(q[0]), _e(q[1])))
    return piece, False


def _hero_data(s, W, rel):
    q = W['questions']
    rows = [('ISSUE-1', '7', 'Deflection engine quoted the wrong refund policy', 'Pain point'),
            ('IDEA-4', '0', 'Deflection in languages other than English', 'Idea')]
    why = ''.join(
        '<li class="gd-why__item gd-why__item--%d"><span class="gd-why__votes"><span class="gt-vh">Votes: </span>%s%s</span>'
        '<span class="gd-why__text"><span class="gd-why__title"><span class="gt-key">%s</span>%s</span>'
        '<span class="gd-why__meta"><span class="gt-tag">%s</span>Velox</span></span></li>'
        % (i + 1, s('arrow-up'), v, k, _e(t), kind) for i, (k, v, t, kind) in enumerate(rows))
    piece = (
        '<figure class="gt-live gd-pair" aria-labelledby="gd-pair-cap">'
        '<div class="gd-pair__num" style="%s">%s</div>'
        '<div class="gd-pair__why"><p class="gt-card__kind">%sWhat customers said about the deflection engine</p><ul class="gd-why">%s</ul></div>'
        '<figcaption id="gd-pair-cap" class="gt-live__cap">%s<span><strong>%s</strong> %s</span></figcaption>'
        '</figure>'
        % (_nw('gtm-kpi'), _det(rel, 'gtm-kpi', 'gd-pair__img', eager=True), s('message-square'), why, s('help-circle'), _e(q[0]), _e(q[1])))
    return piece, True


def _hero_deliv(s, W, rel):
    q = W['questions']
    m = re.search(r'“(.*?)”', W['steps'][0][1])
    ticket = (m.group(1) if m else 'Add export to PDF').rstrip('.')
    o1, o2 = ('OBJ-1', 'Increase the AI deflection rate'), ('OBJ-2', 'Reduce the time it takes an agent to resolve a ticket')
    rows = [('EP-1', 'Retrieval-augmented deflection pipeline', o1), ('EP-3', 'Complexity classification and routing guardrails', o1),
            ('EP-4', 'Collaborative ticket workspace', o2), ('EP-5', 'Proactive account satisfaction alerting', o2),
            ('Ticket', ticket, None)]

    def table(why):
        li = []
        for k, t, o in rows:
            if why:
                cell = (('<span class="gv-row__why"><span class="gt-key">%s</span>%s</span>' % (o[0], _e(o[1])))
                        if o else '<span class="gv-row__why"><span class="gt-pill gt-pill--danger">Links to nothing</span></span>')
            else:
                cell = '<span class="gv-row__why"><span class="gt-pill gt-pill--neutral">To-Do</span></span>'
            li.append('<li class="gv-row%s"><span class="gt-key">%s</span><span class="gv-row__title">%s</span>%s</li>'
                      % (' gv-row--none' if not o else '', k, _e(t), cell))
        return '<ul class="gv-back__list">%s</ul>' % ''.join(li)
    tabs = ''.join(
        '<button type="button" role="tab" id="gv-b-%d" aria-controls="gv-bp-%d" aria-selected="%s" tabindex="%d" class="gt-seg__tab">%s</button>'
        % (i, i, 'true' if i == 2 else 'false', 0 if i == 2 else -1, w) for i, w in enumerate(['Status only', 'With the why'], 1))
    piece = (
        '<figure class="gt-live gv-back" data-w2-tabs data-w2-noauto data-tab="2" aria-labelledby="gv-back-cap">'
        '<div class="gv-back__head"><p class="gt-card__kind"><img class="gt-logo" src="%s%sjira.svg" alt="" width="16" height="16">Epics from Jira</p>'
        '<div class="gt-seg" role="tablist" aria-label="How to read the backlog">%s</div></div>'
        '<div role="tabpanel" id="gv-bp-1" aria-labelledby="gv-b-1" class="gv-back__panel" hidden>%s</div>'
        '<div role="tabpanel" id="gv-bp-2" aria-labelledby="gv-b-2" class="gv-back__panel">%s</div>'
        '<figcaption id="gv-back-cap" class="gt-live__cap">%s<span><strong>%s</strong> %s</span></figcaption>'
        '</figure>'
        % (rel, LOGOS, tabs, table(False), table(True), s('help-circle'), _e(q[0]), _e(q[1])))
    return piece, False


def _hero_agency(s, W):
    q = W['questions']
    m = re.search(r'(\d+)-page spec', W['steps'][0][1])
    pages = m.group(1) if m else '40'
    reqs = [('3.1', 'success', 'Backed by evidence'), ('3.2', 'warning', 'No evidence found'),
            ('4.1', 'success', 'Backed by evidence'), ('4.4', 'warning', 'No evidence found')]
    lines = []
    for i, (n, tone, lab) in enumerate(reqs):
        lines.append('<li class="ga-line ga-line--txt" aria-hidden="true"><span></span><span></span></li>')
        lines.append('<li class="ga-req ga-req--%d ga-req--%s"><span class="ga-req__n">Requirement %s</span><span class="ga-req__bar" aria-hidden="true"></span>'
                     '<span class="gt-pill gt-pill--%s">%s</span></li>' % (i + 1, tone, n, tone, lab))
    piece = (
        '<figure class="gt-live ga-spec" aria-labelledby="ga-spec-cap">'
        '<div class="ga-spec__page"><p class="ga-spec__kind">%sThe client\'s spec<span>%s pages</span></p>'
        '<ul class="ga-spec__lines">%s</ul><span class="ga-spec__scan" aria-hidden="true"></span></div>'
        '<figcaption id="ga-spec-cap" class="gt-live__cap">%s<span><strong>%s</strong> %s</span></figcaption>'
        '</figure>'
        % (s('file-text'), pages, ''.join(lines), s('help-circle'), _e(q[0]), _e(q[1])))
    return piece, True


HEROES = {'sales': _hero_sales, 'ent': _hero_ent, 'founder': _hero_founder, 'plg': _hero_plg, 'eng': _hero_eng, 'slt': _hero_slt}
HEROES_REL = {'data': _hero_data, 'deliv': _hero_deliv}
HEROES_TOO = {'agency': _hero_agency}
HERO_LABEL = {
    'sales': 'A deal ask weighed against evidence from every account',
    'ent': 'One enterprise customer’s requests set against the whole customer base',
    'founder': 'The FlowDesk vision statement, read for what it depends on',
    'plg': 'A feature request with 300 votes, counted and then weighed by who pays',
    'eng': 'A piece of work traced back to the customer problem it serves',
    'slt': 'Two asks from two FlowDesk accounts, read as one customer problem',
    'data': 'A FlowDesk KPI beside what customers said about it',
    'deliv': 'FlowDesk epics from Jira, each with the reason it exists',
    'agency': 'A client spec, read requirement by requirement for the evidence behind it',
}
HERO_NOTE = {
    'sales': 'Illustrative.',
    'founder': 'From the %s.',
    'eng': 'The RFC is this page’s example. The epic comes from the %s.',
    'slt': 'Illustrative, built from items in the %s.',
    'data': 'From the %s.',
    'deliv': 'Epics from the %s, plus this page’s example ticket.',
    'agency': 'Illustrative.',
    'ent': 'Illustrative.',
    'plg': 'Illustrative.',
}


# ---------------------------------------------------------------------------------------------------------
# middles: one per page
# ---------------------------------------------------------------------------------------------------------

def _mid_sales(C):
    s, H = C['s'], []
    # today: the roadmap as a deal ledger
    rows = ''.join(
        '<tr><td class="gs-led__n">%d</td><th scope="row" class="gs-led__who">%s%s</th><td><h3 class="gs-led__line%s">%s</h3></td></tr>'
        % (i + 1, s(ROLE_ICON.get(r.lower(), 'user')), _e(r), ' gs-led__line--quote' if '“' in line else '', _e(line))
        for i, (r, line) in enumerate(C['steps']))
    H.append(_band('gt-today',
        '<div class="gt-split gt-split--mid"><div>%s%s</div>'
        '<figure class="gs-led"><table class="gs-led__t"><thead><tr><th scope="col"><span class="gt-vh">Step</span></th>'
        '<th scope="col">Who</th><th scope="col">What happens</th></tr></thead><tbody>%s</tbody>'
        '<tfoot><tr><td></td><th scope="row">Total</th><td>The roadmap</td></tr></tfoot></table></figure></div>'
        % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), rows), alt=True))

    # the problem: a T-account. What an ask brings, what it costs
    brings = ['A customer with money has a problem.', 'The deal closes.']
    ins = ''.join('<li class="gs-t__in"><span class="gs-t__sign" aria-hidden="true">+</span><p>%s</p></li>' % _e(b) for b in brings)
    outs = ''.join('<li class="gs-t__out"><span class="gs-t__sign" aria-hidden="true">−</span><div><h3 class="gt-h3">%s</h3><p>%s</p></div></li>'
                   % (_e(t), _e(d)) for t, d in C['symptoms'])
    # the heading and the two gains share the left side; the five costs fill the right, two to a row
    H.append(_band('gt-problem',
        '<div class="gs-t"><div class="gs-t__lead">%s<p class="gt-statement">%s</p>'
        '<div class="gs-t__col gs-t__col--in"><p class="gs-t__label"><span class="gs-t__count">%d</span>What the ask brings</p><ul class="gs-t__list">%s</ul></div></div>'
        '<div class="gs-t__col gs-t__col--out"><p class="gs-t__label"><span class="gs-t__count">%d</span>What it costs</p><ul class="gs-t__list">%s</ul></div></div>'
        % (_h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), len(brings), ins, len(C['symptoms']), outs)))

    # the shift: the opportunities list, its revenue column magnified over it
    H.append(_band('gt-shift',
        '<div class="gt-split gt-split--shift"><div>%s%s%s</div>%s</div>'
        % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), _questions(C),
           _duo(C, 'opportunities', 'gtm-opp-revenue',
                'Each FlowDesk problem with what it is worth. From the %s.' % _demo_link(),
                pins=[(2, 50, 8)], back_pins=[(1, 30, 26)])), alt=True))

    # the stages: a CRM pipeline, one column per stage
    cols = []
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        cols.append('<li class="gs-pipe__stage"><h3 class="gs-pipe__head"><span class="gs-pipe__n">Stage %s</span>%s</h3>%s</li>'
                    % (_e(n), _e(name), _dl(C, change, does)))
    H.append(_band('gt-stages', '<div class="gt-head">%s%s</div><ol class="gs-pipe">%s</ol>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), ''.join(cols))))
    H += _sales_more(C)
    H.append(_keeps(C, 'gt-keeps-wrap--paper', {'Jira': 'jira.svg'}, _paper(C)))
    return H


def _slt_sum(C):
    """The heading taken at its word: the asks in the first paragraph, added up, and the total is the roadmap."""
    s = C['s']
    lede = C['td_lede'][0] if C['td_lede'] else ''
    m1 = re.search(r'big prospect needs (.*?)\.', lede)
    m2 = re.search(r'renewal hinges on (.*?)\.', lede)
    up = lambda t: t[0].upper() + t[1:]
    q = re.search(r'“(.*?)”', C['steps'][0][1]) if C['steps'] else None
    rows = [('user', 'Big prospect', up(m1.group(1) if m1 else 'SSO and a custom report'), 'warning', 'Needed to sign' if q else 'New deal'),
            ('rotate-ccw', 'Renewal', up(m2.group(1) if m2 else 'an integration'), 'info', 'The renewal hinges on it')]
    li = ''.join(
        '<li class="gq-sum__row"><span class="gq-sum__op" aria-hidden="true">%s</span><span class="gq-sum__icon" aria-hidden="true">%s</span>'
        '<span class="gq-sum__text"><span class="gq-sum__who">%s</span><span class="gq-sum__ask">%s</span></span>'
        '<span class="gt-pill gt-pill--%s">%s</span></li>' % ('+' if i else '', s(ic), _e(who), _e(ask), tone, _e(pill))
        for i, (ic, who, ask, tone, pill) in enumerate(rows))
    li += ('<li class="gq-sum__row gq-sum__row--next"><span class="gq-sum__op" aria-hidden="true">+</span>'
           '<span class="gq-sum__icon" aria-hidden="true">%s</span><span class="gq-sum__text"><span class="gq-sum__who">After it ships</span>'
           '<span class="gq-sum__ask">The next ask</span></span></li>' % s('plus'))
    return ('<figure class="gq-sum" aria-labelledby="gq-sum-cap"><p class="gt-card__kind">%sWhat deals asked for</p><ol class="gq-sum__rows">%s</ol>'
            '<p class="gq-sum__total"><span class="gq-sum__op" aria-hidden="true">=</span><span class="gq-sum__icon" aria-hidden="true">%s</span>'
            '<span class="gq-sum__ask">The roadmap</span></p>'
            '<figcaption id="gq-sum-cap" class="gt-figcap">The asks in this section, added up. Illustrative.</figcaption></figure>'
            % (s('handshake'), li, s('roadmap')))


def _mid_slt(C):
    s, H = C['s'], []
    # today: the asks added up beside the words, then the ask relayed from the prospect to engineering
    stops = ''.join(
        '<li class="gq-relay__stop"><span class="gq-relay__icon" aria-hidden="true">%s</span><p class="gq-relay__who">%s</p>'
        '<h3 class="gq-relay__line%s">%s</h3></li>'
        % (s(ROLE_ICON.get(r.lower(), 'user')), _e(r), ' gq-relay__line--quote' if '“' in line else '', _e(line))
        for r, line in C['steps'])
    H.append(_band('gt-today', '<div class="gt-split gt-split--sum"><div>%s%s</div>%s</div><ol class="gq-relay gq-relay--after">%s</ol>'
                   % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), _slt_sum(C), stops), alt=True))

    # the problem: five tickets, every one of them urgent
    tix = ''.join(
        '<li class="gq-tix__card"><p class="gq-tix__top"><span class="gt-pill gt-pill--danger">Urgent</span>'
        '<span class="gq-tix__deal">%sDeal size attached</span></p><h3 class="gt-h3">%s</h3><p>%s</p></li>'
        % (s('paperclip'), _e(t), _e(d)) for t, d in C['symptoms'])
    H.append(_band('gt-problem',
        '<div class="gt-split gt-split--mid"><div class="gt-sticky">%s<p class="gt-statement">%s</p></div><ul class="gq-tix">%s</ul></div>'
        % (_h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), tix)))

    # the shift: the asks, and the problem behind them, as two windows on the left; the words and the questions beside them
    H.append(_band('gt-shift',
        '<div class="gt-split gt-split--flip"><div class="gt-split__text">%s%s%s</div>%s</div>'
        % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), _questions(C),
           _stack(C, 'feedback', 'opportunities', ('message-square', 'The asks'), ('target', 'The problems behind them'),
                  'Feedback from named accounts, and the problems it points at, with what each is worth. From the %s.' % _demo_link(),
                  pins_front=[(1, 30, 26), (2, 86, 26)])), alt=True))

    # the stages: a staircase; stop on any step
    steps = []
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        steps.append('<li class="gq-stairs__step gq-stairs__step--%d"><div class="gq-stairs__card"><h3 class="gq-stairs__name">'
                     '<span class="gq-stairs__n">Stage %s</span>%s</h3>%s</div><span class="gq-stairs__riser" aria-hidden="true"></span></li>'
                     % (i, _e(n), _e(name), _dl(C, change, does)))
    H.append(_band('gt-stages', '<div class="gt-head">%s%s</div><ol class="gq-stairs">%s</ol>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), ''.join(steps))))
    H.append(_keeps(C, '', {'Jira': 'jira.svg'}))
    return H


def _mid_ent(C):
    s, H = C['s'], []
    # today: an escalation ladder, and the next QBR brings it round again
    stops = ''.join(
        '<li class="ge-esc__step"><span class="ge-esc__icon" aria-hidden="true">%s</span><div><p class="ge-esc__who">%s</p>'
        '<h3 class="ge-esc__line%s">%s</h3></div></li>'
        % (s(ROLE_ICON.get(r.lower(), 'user')), _e(r), ' ge-esc__line--quote' if '“' in line else '', _e(line))
        for r, line in C['steps'])
    H.append(_band('gt-today', '<div class="gt-split gt-split--mid"><div>%s%s</div><div class="ge-esc"><ol class="ge-esc__list">%s</ol>'
                   '<span class="ge-esc__back" aria-hidden="true">%s</span></div></div>'
                   % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), stops, s('rotate-ccw')), alt=True))

    # the problem: one product forks into custom ones
    branches = ''.join('<li class="ge-fork__branch"><h3 class="gt-h3">%s</h3><p>%s</p></li>' % (_e(t), _e(d)) for t, d in C['symptoms'])
    H.append(_band('gt-problem',
        '<div class="gt-split gt-split--mid"><div class="gt-sticky">%s<p class="gt-statement">%s</p></div>'
        '<div class="ge-fork"><p class="ge-fork__root">%sOne product</p><ul class="ge-fork__list">%s</ul></div></div>'
        % (_h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), s('box'), branches)))

    # the shift: the renewal commitment, redlined from a feature to an outcome
    m = re.search(r'“(.*)”', C['steps'][0][1])
    ask = m.group(1) if m else C['steps'][0][1]
    q = C['questions']
    contract = (
        '<figure class="ge-contract" aria-labelledby="ge-contract-cap">'
        '<div class="ge-contract__page"><p class="ge-contract__kind">%sRenewal commitment</p>'
        '<p class="ge-contract__clause"><span class="ge-contract__no">4.2</span><span><del><span class="gt-vh">Struck out: </span>%s</del> '
        '<ins><span class="gt-vh">Written in: </span>The outcome these requests are for, checked at the next QBR.</ins></span></p>'
        '<p class="ge-contract__lines" aria-hidden="true"><span></span><span></span><span></span></p></div>'
        '<div class="ge-contract__review"><p class="gt-asks__title">%s%s</p>'
        '<ol class="ge-contract__notes"><li class="ge-note ge-note--1"><span class="gt-pin gt-pin--lg" aria-hidden="true">1</span><p>%s</p></li>'
        '<li class="ge-note ge-note--2"><span class="gt-pin gt-pin--lg" aria-hidden="true">2</span><p>%s</p></li></ol></div>'
        '<figcaption id="ge-contract-cap" class="gt-figcap">A renewal commitment, redlined from a feature to an outcome. Illustrative.</figcaption></figure>'
        % (s('file-text'), _e(ask), s('help-circle'), _e(C['q_title']), _e(q[0]), _e(q[1])))
    # the words on the left, the redlined clause and its two questions on the right
    H.append(_band('gt-shift', '<div class="gt-split gt-split--contract"><div>%s%s</div>%s</div>'
                   % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), contract), alt=True))
    H.append(_ent_accounts(C))

    # the stages: each beside the screen it uses
    figs = [
        ('duo', 'evidence-data', 'gtm-evidence-files', 'The documents uploaded to the FlowDesk demo, magnified.'),
        ('det', None, 'gtm-opp-titles', 'Requests grouped into problems: FlowDesk\'s opportunities.'),
        ('det', None, 'gtm-labels', 'Each assumption carries what the evidence says.'),
        ('det', None, 'gtm-release-head', 'A FlowDesk release, with its versions and target date.'),
    ]
    rows = []
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        kind, back, det, cap = figs[min(i, 3)]
        fig = (_duo(C, back, det, cap, mod='stage') if kind == 'duo' else
               '<figure class="ge-zig__fig" style="%s"><div class="ge-zig__shot">%s</div><figcaption class="gt-figcap">%s</figcaption></figure>'
               % (_nw(det), _det(C['rel'], det, 'ge-zig__img'), _e(cap)))
        rows.append('<li class="ge-zig__row"><div class="ge-zig__text"><h3 class="ge-zig__name"><span class="ge-zig__n" aria-hidden="true">%s</span>'
                    '<span class="gt-vh">Stage %s: </span>%s</h3>%s</div>%s</li>' % (_e(n), _e(n), _e(name), _dl(C, change, does), fig))
    H.append(_band('gt-stages', '<div class="gt-head">%s%s</div><ol class="ge-zig">%s</ol>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), ''.join(rows)), alt=True))
    H += _ent_more(C)
    H.append(_keeps(C))
    return H


def _mid_founder(C):
    s, H = C['s'], []
    st = C['steps']
    # today: the founder's memo, routed, and the next one already on top
    route = ''.join('<li class="gf-route__row"><span class="gf-route__who">%s</span><h3 class="gf-route__line">%s</h3><span class="gf-route__tick">%s</span></li>'
                    % (_e(r), _e(line), s('check')) for r, line in st[1:3])
    H.append(_band('gt-today',
        '<div class="gt-split gt-split--mid"><div>%s%s</div><div class="gf-memos">'
        '<article class="gf-memo gf-memo--old"><p class="gf-memo__from">%s%s</p><h3 class="gf-memo__ask">%s</h3>'
        '<p class="gf-memo__slip">Routing</p><ol class="gf-route">%s</ol></article>'
        '<article class="gf-memo gf-memo--new"><p class="gf-memo__from">%s%s</p><h3 class="gf-memo__ask">%s</h3></article>'
        '</div></div>'
        % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), s('lightbulb'), _e(st[0][0]), _e(st[0][1]), route,
           s('calendar'), _e(st[3][0]), _e(st[3][1])), alt=True))

    # the problem: one person at the hub
    spokes = ''.join('<li class="gf-hub__spoke gf-hub__spoke--%d"><h3 class="gt-h3">%s</h3><p>%s</p></li>' % (i + 1, _e(t), _e(d))
                     for i, (t, d) in enumerate(C['symptoms']))
    lines = ''.join('<line x1="50" y1="50" x2="%s" y2="%s"/>' % xy for xy in [(17, 17), (83, 17), (17, 50), (83, 50), (50, 83)])
    H.append(_band('gt-problem',
        '<div class="gt-head">%s<p class="gt-statement">%s</p></div>'
        '<div class="gf-hub"><svg class="gf-hub__lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">%s</svg>'
        '<p class="gf-hub__core"><span class="gf-hub__icon" aria-hidden="true">%s</span>Founder</p><ul class="gf-hub__list">%s</ul></div>'
        % (_h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), lines, s('lightbulb'), spokes)))

    # the shift: the vision, and the assumptions under it
    H.append(_band('gt-shift',
        '<div class="gt-split gt-split--shift"><div>%s%s%s</div>%s</div>'
        % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), _questions(C),
           _stack(C, 'vision', 'assumptions', ('sparkles', 'The idea'), ('help-circle', 'What it depends on'),
                  'FlowDesk\'s vision, and the assumptions Sage found under it, each with what the evidence says. From the %s.' % _demo_link(),
                  pins_back=[(1, 40, 32)], pins_front=[(2, 46, 85)], mod='tall')), alt=True))
    H.append(_founder_checked(C))

    # the stages: a memo, with the app in its margin
    # every stage has something in the margin: three app crops, and between them the evidence a claim collects
    margin = {0: 'gtm-evidence-files', 1: 'gtm-labels', 3: 'gtm-version-criteria'}
    notes = {0: 'Documents uploaded to the FlowDesk demo.', 1: 'The labels a watched assumption can carry, in the FlowDesk demo.',
             3: 'A FlowDesk version\'s target, agreed before launch.'}

    def evidence_note():
        kinds = [('file-text', 'Interview notes'), ('inbox', 'Support tickets'), ('activity', 'Analytics')]
        chips = ''.join('<li class="gf-ev__kind">%s%s</li>' % (s(ic), _e(k)) for ic, k in kinds)
        return ('<figure class="gf-doc__note gf-ev"><div class="gf-ev__flow"><ul class="gf-ev__kinds" aria-label="Evidence">%s</ul>'
                '<span class="gf-ev__join" aria-hidden="true"></span>'
                '<div class="gf-ev__claim"><p class="gf-ev__label">%sThe riskiest assumption</p>'
                '<p class="gf-ev__flag">Flagged when the evidence contradicts it</p><span class="gt-pill gt-pill--danger">Evidence disagrees</span></div></div>'
                '<figcaption class="gt-figcap">Evidence attaching to an assumption. Illustrative.</figcaption></figure>'
                % (chips, s('help-circle')))

    items = []
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        if i in margin:
            side = ('<figure class="gf-doc__note%s" style="%s"><div class="gf-doc__shot">%s</div><figcaption class="gt-figcap">%s</figcaption></figure>'
                    % (' gf-doc__note--top' if i == 0 else '', _nw(margin[i]), _det(C['rel'], margin[i], 'gf-doc__img'), _e(notes[i])))
        else:
            side = evidence_note() if i == 2 else ''
        items.append('<li class="gf-doc__item%s"><div class="gf-doc__body"><h3 class="gf-doc__name"><span class="gf-doc__n">Stage %s</span>%s</h3>'
                     '<p><strong>%s.</strong> %s</p><p><strong>%s.</strong> %s</p></div>%s</li>'
                     % (' gf-doc__item--note' if side else '', _e(n), _e(name), _e(C['heads'][1]), _e(change), _e(C['heads'][2]), _e(does), side))
    H.append(_band('gt-stages', '<div class="gt-head">%s%s</div><div class="gf-doc"><ol class="gf-doc__list">%s</ol></div>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), ''.join(items)), alt=True))
    H += _founder_more(C)
    H.append(_keeps(C, '', None, _paper(C) and '<div class="gt-keeps-paper">%s</div>' % _paper(C), alt=False))
    return H


def _mid_plg(C):
    s, H = C['s'], []
    # today: a changelog
    entries = []
    for i, (r, line) in enumerate(C['steps']):
        extra = ''
        if i == 2:
            extra = '<span class="gt-pill gt-pill--success">Shipped</span>'
        if i == 3:
            extra = ('<svg class="gp-log__spark" viewBox="0 0 120 32" aria-hidden="true"><path d="M2 22 L20 21 L38 22 L56 21 L74 22 L92 21 L118 22"/>'
                     '<line x1="56" y1="4" x2="56" y2="30"/></svg>')
        entries.append('<li class="gp-log__entry%s"><p class="gp-log__who">%s%s</p><h3 class="gp-log__line">%s</h3>%s</li>'
                       % (' gp-log__entry--last' if i == 3 else '', s(ROLE_ICON.get(r.lower(), 'user')), _e(r), _e(line), extra))
    H.append(_band('gt-today', '<div class="gt-split gt-split--mid"><div>%s%s</div><ol class="gp-log">%s</ol></div>'
                   % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), ''.join(entries)), alt=True))

    # the problem: a funnel of users and customers
    syms = ''.join('<li class="gp-sym"><h3 class="gt-h3">%s</h3><p>%s</p></li>' % (_e(t), _e(d)) for t, d in C['symptoms'])
    H.append(_band('gt-problem',
        '<div class="gt-split gt-split--mid"><div>%s<p class="gt-statement">%s</p>'
        '<figure class="gp-funnel"><div class="gp-funnel__band gp-funnel__band--users"><span>Users</span><span class="gp-funnel__note">%sMost of the votes</span></div>'
        '<div class="gp-funnel__band gp-funnel__band--pay"><span>Customers</span><span class="gp-funnel__note">%sThe revenue</span></div>'
        '<figcaption class="gt-figcap">Who gives the feedback, and who pays. Illustrative.</figcaption></figure></div>'
        '<ul class="gp-syms">%s</ul></div>'
        % (_h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), s('arrow-up'), s('circle-dollar'), syms)))

    # the shift: a feedback item magnified over the feedback page
    H.append(_band('gt-shift',
        '<div class="gt-split gt-split--shift"><div>%s%s%s</div>%s</div>'
        % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), _questions(C),
           _duo(C, 'feedback', 'gtm-fb-vote', 'Each request shows who sent it. From the %s.' % _demo_link(),
                pins=[(1, 50, 78)], mod='wide')), alt=True))

    # the stages: round 1's dial, the only one now
    stages = ['integrations', 'opportunities', 'evidence-data', 'experiments']
    tabs, panels = [], []
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        tabs.append(
            '<button type="button" role="tab" id="gt-st-%d" aria-controls="gt-stp-%d" aria-selected="%s" tabindex="%d" class="gt-dial__tab">'
            '<span class="gt-dial__n" aria-hidden="true">%s</span><span class="gt-dial__name"><span class="gt-vh">Stage %s: </span>%s</span></button>'
            % (i, i, 'true' if i == 0 else 'false', 0 if i == 0 else -1, _e(n), _e(n), _e(name)))
        cap = stages[min(i, 3)]
        fx, fy, z = _crop(cap)
        panels.append(
            '<div role="tabpanel" id="gt-stp-%d" aria-labelledby="gt-st-%d" class="gt-stage"%s>'
            '<div class="gt-stage__text"><h3 class="gt-stage__title">Stage %s: %s</h3>%s</div>'
            '<div class="gt-stage__screen" style="--fx:%s%%;--fy:%s%%;--z:%s">%s</div></div>'
            % (i, i, '' if i == 0 else ' hidden', _e(n), _e(name), _dl(C, change, does, 'gt-dl gt-dl--stage'), fx, fy, z,
               _pair(C['rel'], cap, SHOT_ALT[cap], 'gt-stage__img')))
    H.append(_plg_signals(C))
    H.append(_band('gt-stages', '<div class="gt-head">%s%s</div><div class="gt-dial" data-w2-tabs data-tab="1">'
                   '<div class="gt-dial__track" role="tablist" aria-label="%s">%s</div>%s</div>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), _a(C['st_h2']), ''.join(tabs), ''.join(panels)), alt=True))
    H.append(_plg_upgraders(C))
    H.append(_keeps(C))
    return H


def _mid_eng(C):
    s, H = C['s'], []
    st = C['steps']
    # today: the rebuild as a Gantt bar
    rows = ''.join(
        '<li class="gn-gantt__row gn-gantt__row--%d"><p class="gn-gantt__who">%s%s</p><div class="gn-gantt__lane"><div class="gn-gantt__bar">'
        '<h3 class="gn-gantt__line">%s</h3></div></div></li>' % (i + 1, s(ROLE_ICON.get(r.lower(), 'user')), _e(r), _e(line))
        for i, (r, line) in enumerate(st))
    H.append(_band('gt-today', '<div class="gt-head gt-head--wide">%s%s</div><ol class="gn-gantt">%s</ol>'
                   % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), rows), alt=True))

    # the problem: a tight grouping, off target
    rings = ''.join('<circle cx="100" cy="100" r="%d"/>' % r for r in (92, 66, 40))
    hits = ''.join('<circle class="gn-hit" cx="%s" cy="%s" r="5"/>' % xy for xy in [(166, 34), (176, 42), (161, 47), (172, 27), (181, 35)])
    syms = ''.join('<li class="gn-sym"><h3 class="gt-h3">%s</h3><p>%s</p></li>' % (_e(t), _e(d)) for t, d in C['symptoms'])
    H.append(_band('gt-problem',
        '<div class="gt-split gt-split--target"><figure class="gn-target"><svg viewBox="0 0 200 200" aria-hidden="true">'
        '<g class="gn-rings">%s</g><circle class="gn-bull" cx="100" cy="100" r="14"/><g class="gn-hits">%s</g></svg>'
        '<figcaption class="gn-target__cap"><span class="gn-target__key gn-target__key--bull">The customer problem</span>'
        '<span class="gn-target__key gn-target__key--hit">The work, tightly grouped</span></figcaption></figure>'
        '<div>%s<p class="gt-statement">%s</p><ul class="gn-syms">%s</ul></div></div>'
        % (rings, hits, _h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), syms)))

    # the shift: the RFC with two new fields, beside the tree where the answers live
    m = re.search(r'“(.*)”', st[0][1])
    rfc = m.group(1).rstrip('.') if m else st[0][1]
    q = C['questions']
    card = (
        '<figure class="gn-rfc" aria-labelledby="gn-rfc-cap"><p class="gn-rfc__kind">%sRFC</p><p class="gn-rfc__title">%s</p>'
        '<dl class="gn-rfc__fields"><div><dt>Architecture review</dt><dd><span class="gt-pill gt-pill--success">Approved</span></dd></div>'
        '<div><dt>Design</dt><dd>%s</dd></div>'
        '<div class="gn-rfc__new"><dt><span class="gt-pin" aria-hidden="true">1</span>%s</dt><dd class="gn-rfc__empty">Named before review</dd></div>'
        '<div class="gn-rfc__new"><dt><span class="gt-pin" aria-hidden="true">2</span>%s</dt><dd class="gn-rfc__empty">Linked as evidence</dd></div></dl>'
        '<figcaption id="gn-rfc-cap" class="gt-figcap">This page\'s example RFC, with the %s added as fields.</figcaption></figure>'
        % (s('file-text'), _e(rfc), _e(st[1][1].split('. ', 1)[-1]), _e(q[0]), _e(q[1]), _e(C['q_title'][0].lower() + C['q_title'][1:])))
    H.append(_band('gt-shift', '<div class="gt-head">%s%s</div><div class="gt-split gt-split--rfc">%s%s</div>'
                   % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), card,
                      _duo(C, 'strategy-tree', 'gtm-tree-branch',
                           'Where the first answer lives: an objective, the customer problem under it, the solution that serves it. From the %s.' % _demo_link(),
                           mod='tall')), alt=True))

    # the stages: a commit log
    commits = []
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        logo = ''
        commits.append('<li class="gn-log__commit"><span class="gn-log__node" aria-hidden="true"></span><h3 class="gn-log__name">'
                       '<span class="gt-tag">Stage %s</span>%s</h3>%s%s</li>' % (_e(n), _e(name), _dl(C, change, does, 'gt-dl gt-dl--row'), logo))
    H.append(_eng_rfc(C))
    H.append(_band('gt-stages', '<div class="gt-split gt-split--mid"><div class="gt-sticky">%s%s</div><ol class="gn-log">%s</ol></div>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), ''.join(commits)), alt=True))
    H.append(_eng_people(C))
    H.append(_keeps(C, '', {'MCP': 'mcp_server.png'}, _paper(C) and '<div class="gt-keeps-paper">%s</div>' % _paper(C)))
    return H


def _mid_data(C):
    s, H = C['s'], []
    st = C['steps']
    # today: the drop on a chart, and the guesses after it
    m = re.search(r'(\d+)%', st[0][1])
    drop = m.group(1) if m else '6'
    marks = [150, 250, 380, 560]
    dots = ''.join('<line class="gd-chart__mark" x1="%d" y1="18" x2="%d" y2="130"/>' % (x, x) for x in marks)
    pins = _pins([(i + 1, round(x / 6.0, 2), 12.9) for i, x in enumerate(marks)])
    steps = ''.join('<li class="gd-steps__step"><p class="gd-steps__who"><span class="gt-pin" aria-hidden="true">%d</span>%s</p><h3 class="gd-steps__line">%s</h3></li>'
                    % (i + 1, _e(r), _e(line)) for i, (r, line) in enumerate(st))
    H.append(_band('gt-today',
        '<div class="gt-head gt-head--wide">%s%s</div><figure class="gd-chart" aria-labelledby="gd-chart-cap"><div class="gd-chart__plot">'
        '<svg viewBox="0 0 600 140" class="gd-chart__svg" aria-hidden="true"><g class="gd-chart__grid"><line x1="0" y1="60" x2="600" y2="60"/>'
        '<line x1="0" y1="95" x2="600" y2="95"/><line x1="0" y1="130" x2="600" y2="130"/></g>%s'
        '<path class="gd-chart__line" d="M0 64 L40 62 L80 65 L120 61 L150 63 L170 92 L200 99 L250 98 L300 100 L380 97 L420 99 L470 98 L520 100 L560 98 L600 99"/>'
        '</svg>%s<span class="gd-chart__drop" aria-hidden="true">−%s%%</span>'
        '</div><ol class="gd-steps">%s</ol><figcaption id="gd-chart-cap" class="gt-figcap">Activation, before and after the new onboarding. Illustrative.</figcaption></figure>'
        % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), dots, pins, drop, steps), alt=True))

    # the problem: what the data shows, and the reason it leaves blank
    blanks = ''.join('<li class="gd-blank"><span class="gd-blank__q" aria-hidden="true">?</span><div><h3 class="gt-h3">%s</h3><p>%s</p></div></li>'
                     % (_e(t), _e(d)) for t, d in C['symptoms'])
    H.append(_band('gt-problem', '<div class="gt-split gt-split--mid"><div class="gt-sticky">%s<p class="gt-statement">%s</p></div><ul class="gd-blanks">%s</ul></div>'
                   % (_h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), blanks)))

    # the shift: the experiments board, and one experiment written as a hypothesis
    H.append(_band('gt-shift', '<div class="gt-split gt-split--shift"><div>%s%s%s</div>%s</div>'
                   % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), _questions(C),
                      _stack(C, 'experiments', 'experiment', ('flask', 'The tests'), ('lightbulb', 'One test, with its reason written first'),
                             'Experiments in the %s, and one of them: the hypothesis comes before the test starts.' % _demo_link(),
                             pins_front=[(1, 30, 82), (2, 36, 60)], mod='tall')), alt=True))

    # the stages: notebook cells, a question in, an answer out
    logos = ['amplitude.svg', 'mixpanel.svg', 'posthog.svg', 'pendo.png']
    cells = []
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        lg = ('<span class="gd-cell__logos">%s</span>' % ''.join(_logo(C, f) for f in logos)) if i == 0 else ''
        cells.append('<li class="gd-cell"><p class="gd-cell__gutter" aria-hidden="true">%s</p><div class="gd-cell__in"><h3 class="gd-cell__name">'
                     '<span class="gt-vh">Stage %s: </span>%s</h3><p class="gd-cell__label">%s</p><p>%s</p></div>'
                     '<div class="gd-cell__out"><p class="gd-cell__label gd-cell__label--brand">%s%s</p><p>%s</p>%s</div></li>'
                     % (_e(n), _e(n), _e(name), _e(C['heads'][1]), _e(change), s('sparkles'), _e(C['heads'][2]), _e(does), lg))
    H.append(_data_numbers(C))
    H.append(_band('gt-stages', '<div class="gt-head">%s%s</div><ol class="gd-cells">%s</ol>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), ''.join(cells)), alt=True))
    H.append(_data_targets(C))
    H.append(_data_reads(C))
    H.append(_keeps(C, alt=False))
    return H


def _mid_deliv(C):
    s, H = C['s'], []
    st = C['steps']
    # today: the sprint board
    cols = [('Backlog', st[0:2]), ('Sprint', st[2:3]), ('Done', st[3:4])]
    board = ''.join(
        '<div class="gv-board__col gv-board__col--%d"><p class="gv-board__name">%s<span>%d</span></p><ol class="gv-board__cards">%s</ol></div>'
        % (n + 1, _e(name), len(items), ''.join('<li class="gv-board__card%s"><p class="gv-board__who">%s%s</p><h3 class="gv-board__line">%s</h3></li>'
                                                % (' gv-board__card--done' if name == 'Done' else '', s(ROLE_ICON.get(r.lower(), 'user')), _e(r), _e(line))
                                                for r, line in items))
        for n, (name, items) in enumerate(cols))
    # under Sprint and Done: what the sprint is measured by, as the first paragraph lists it
    m = re.search(r'Success is (.*?)\.', C['td_lede'][0] if C['td_lede'] else '')
    counted = [x.strip() for x in re.split(r',\s*|\s+and\s+', m.group(1)) if x.strip()] if m else []
    icons = ['trending-up', 'layers', 'calendar']
    report = ('<div class="gv-board__report"><p class="gv-board__name gv-board__name--report">%sWhat the sprint is measured by</p>'
              '<ul class="gv-board__metrics">%s</ul></div>'
              % (s('activity'), ''.join('<li>%s%s</li>' % (s(icons[i % 3]), _e(c[0].upper() + c[1:])) for i, c in enumerate(counted)))) if counted else ''
    H.append(_band('gt-today', '<div class="gt-split gt-split--mid"><div>%s%s</div><div class="gv-board" role="group" aria-label="The sprint board">%s%s</div></div>'
                   % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), board, report), alt=True))

    # the problem: output goes up, the outcome line stays unknown
    syms = ''.join('<li class="gv-sym"><h3 class="gt-h3">%s</h3><p>%s</p></li>' % (_e(t), _e(d)) for t, d in C['symptoms'])
    H.append(_band('gt-problem',
        '<div class="gt-head">%s<p class="gt-statement">%s</p></div><div class="gt-split gt-split--chart">'
        '<figure class="gv-lines" aria-labelledby="gv-lines-cap"><svg viewBox="0 0 320 200" aria-hidden="true">'
        '<line class="gv-lines__axis" x1="10" y1="186" x2="310" y2="186"/>'
        '<path class="gv-lines__out" d="M10 160 L60 150 L110 132 L160 118 L210 96 L260 80 L310 58"/>'
        '<path class="gv-lines__res" d="M10 128 L60 128 L110 129 L160 128 L210 128 L260 128 L310 128"/></svg>'
        '<p class="gv-lines__key"><span class="gv-lines__k gv-lines__k--out">Output: velocity, story points, releases</span>'
        '<span class="gv-lines__k gv-lines__k--res">Outcome: not measured</span></p>'
        '<figcaption id="gv-lines-cap" class="gt-figcap">What gets counted, and what does not. Illustrative.</figcaption></figure>'
        '<ul class="gv-syms">%s</ul></div>'
        % (_h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), syms)))

    # the shift: the backlog, and one item written as a bet
    H.append(_band('gt-shift', '<div class="gt-split gt-split--shift"><div>%s%s%s</div>%s</div>'
                   % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), _questions(C),
                      _stack(C, 'backlog', 'version', ('list', 'The work'), ('target', 'The bet behind it'),
                             'The backlog in the %s, and a version: its hypothesis and the success criterion it has to meet.' % _demo_link(),
                             pins_front=[(1, 30, 37), (2, 40, 63)], mod='tall')), alt=True))

    # the stages: lanes that start in turn and keep running
    lanes = []
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        extra = _logo(C, 'jira.svg', 'gt-logo gv-lane__logo') if 'Jira' in name else ''
        lanes.append('<li class="gv-lane gv-lane--%d"><h3 class="gv-lane__name"><span class="gv-lane__n">Stage %s</span>%s%s</h3>'
                     '<div class="gv-lane__bar">%s</div></li>' % (i, _e(n), _e(name), extra, _dl(C, change, does, 'gt-dl gt-dl--row')))
    H.append(_deliv_bet(C))
    H.append(_band('gt-stages', '<div class="gt-head">%s%s</div><ol class="gv-lanes">%s</ol>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), ''.join(lanes)), alt=True))
    H.append(_deliv_after(C))
    H.append(_deliv_where(C))
    H.append(_keeps(C, '', {'Jira': 'jira.svg'}, alt=False))
    return H


def _mid_agency(C):
    s, H = C['s'], []
    st = C['steps']
    # today: the sign-off sheet
    rows = []
    for i, (r, line) in enumerate(st):
        if i == 3 and '. ' in line:
            a, b = line.split('. ', 1)
            mark = '<span class="ga-sign__mark ga-sign__mark--ok">%s<span class="gt-vh">Done</span></span>' % s('check')
            body = '<h3 class="ga-sign__line">%s. <span class="ga-sign__bad">%s</span></h3>' % (_e(a), _e(b))
            mark += '<span class="ga-sign__mark ga-sign__mark--bad">%s<span class="gt-vh">Not met</span></span>' % s('x')
        else:
            mark = '<span class="ga-sign__mark ga-sign__mark--ok">%s<span class="gt-vh">Done</span></span>' % s('check')
            body = '<h3 class="ga-sign__line">%s</h3>' % _e(line)
        rows.append('<li class="ga-sign__row"><p class="ga-sign__who">%s</p>%s<span class="ga-sign__marks">%s</span></li>' % (_e(r), body, mark))
    H.append(_band('gt-today', '<div class="gt-split gt-split--mid"><div>%s%s</div><figure class="ga-sign" aria-label="The project, signed off step by step">'
                   '<p class="ga-sign__head">%sProject sign-off</p><ol class="ga-sign__rows">%s</ol></figure></div>'
                   % (_h2('gt-today', C['td_h2']), _ledes(C['td_lede']), s('file-text'), ''.join(rows)), alt=True))

    # the problem: a risk register
    trs = ''.join('<tr><th scope="row">%s</th><td>%s</td></tr>' % (_e(t), _e(d)) for t, d in C['symptoms'])
    H.append(_band('gt-problem', '<div class="gt-split gt-split--mid"><div class="gt-sticky">%s<p class="gt-statement">%s</p></div>'
                   '<div class="ga-risk"><table class="ga-risk__t"><caption class="ga-risk__cap">%sRisk register</caption>'
                   '<thead><tr><th scope="col">Risk</th><th scope="col">What happens</th></tr></thead><tbody>%s</tbody></table></div></div>'
                   % (_h2('gt-problem', C['pr_h2']), _e(C['pr_lede'][0] if C['pr_lede'] else ''), s('alert-triangle'), trs)))

    # the shift: the client's documents, their claims magnified
    H.append(_band('gt-shift', '<div class="gt-split gt-split--shift"><div>%s%s%s</div>%s</div>'
                   % (_h2('gt-shift', C['sh_h2']), _ledes(C['sh_lede']), _questions(C),
                      _duo(C, 'assumptions', 'gtm-labels',
                           'Assumptions behind FlowDesk\'s work, each with what the evidence says. From the %s.' % _demo_link(),
                           pins=[(1, 3, 42), (2, 74, 31)], mod='broad')), alt=True))

    # the stages: two swimlanes, the client's side and Shorter Loop's
    cells = ['<p class="ga-swim__corner" aria-hidden="true"></p>',
             '<p class="ga-swim__lane">%sWith the client</p>' % s('users'),
             '<p class="ga-swim__lane ga-swim__lane--brand">%sIn Shorter Loop</p>' % s('sparkles')]
    for i, (raw, change, does) in enumerate(C['rows']):
        n, name = _stage_name(raw)
        cells.append('<h3 class="ga-swim__head"><span class="ga-swim__n">Stage %s</span>%s</h3>' % (_e(n), _e(name)))
        cells.append('<div class="ga-swim__cell"><p class="ga-swim__tag">%s</p><p>%s</p></div>' % (_e(C['heads'][1]), _e(change)))
        cells.append('<div class="ga-swim__cell ga-swim__cell--brand"><p class="ga-swim__tag">%s</p><p>%s</p></div>' % (_e(C['heads'][2]), _e(does)))
    H.append(_band('gt-stages', '<div class="gt-head">%s%s</div><div class="ga-swim">%s</div>'
                   % (_h2('gt-stages', C['st_h2']), _ledes(C['st_lede']), ''.join(cells))))
    H += _agency_more(C)
    H.append(_keeps(C, alt=False))
    return H


# ---------------------------------------------------------------------------------------------------------
# round 4 (content pass, 2026-12-13): general parts any page here can use, then the sections they build.
#   _shot        one detail crop on its own, at most half its pixel width; pins; a sideways-scrolling frame under 640px
#                for crops 2,600px wide and more (scroll=True); a right-edge fade for a crop that cuts text off (fade=True)
#   _roles       cards in a 2-column grid: an icon, a name (h3), then label/text pairs
#   _objections  what a buyer raises, each answered, in 2-column cards (an odd last card spans both); logos optional
#   _steps       a strip of steps, numbered by pins that match the pins on a picture; kicker, title, body, foot
#   _schedule    label/text rows, two to a line: a data schedule
#   _exchange    a two-column table (one side says, you answer) that stacks into pairs on a phone
#   _more        one link on its own line under a section, 44px tall
# ---------------------------------------------------------------------------------------------------------

def _shot(C, name, cap, pins=(), mod='', scroll=False, fade=False):
    """One detail crop on its own, never wider than half its pixels."""
    cls = ' '.join(['gt-shot'] + (['gt-shot--scroll'] if scroll else []) + (['gt-shot--fade'] if fade else []) + ([mod] if mod else []))
    frame = ('<div class="gt-shot__frame" tabindex="0" role="region" aria-label="Screenshot from the FlowDesk demo product">'
             if scroll else '<div class="gt-shot__frame">')
    return ('<figure class="%s" style="%s">%s<div class="gt-shot__pic">%s%s</div></div><figcaption class="gt-figcap">%s</figcaption></figure>'
            % (cls, _nw(name), frame, _det(C['rel'], name, 'gt-shot__img'), _pins(pins), cap))


def _roles(C, items, mod=''):
    """(icon, name, [(label, text), ...]) as cards, two to a row."""
    s = C['s']
    li = ''.join(
        '<li class="gt-role"><h3 class="gt-role__name"><span class="gt-role__icon" aria-hidden="true">%s</span>%s</h3><dl class="gt-role__dl">%s</dl></li>'
        % (s(ic), _e(name), ''.join('<dt>%s</dt><dd>%s</dd>' % (_e(k), _e(v)) for k, v in pairs)) for ic, name, pairs in items)
    return '<ul class="gt-roles%s">%s</ul>' % (' ' + mod if mod else '', li)


def _objections(C, items, mod=''):
    """(objection, answer as HTML, logo files) as cards, two to a row."""
    out = []
    for q, a, logos in items:
        lg = ('<span class="gt-obj__logos">%s</span>' % ''.join(_logo(C, f) for f in logos)) if logos else ''
        out.append('<div class="gt-obj"><dt class="gt-obj__q">%s</dt><dd class="gt-obj__a">%s<p>%s</p></dd></div>' % (_e(q), lg, a))
    return '<dl class="gt-objs%s">%s</dl>' % (' ' + mod if mod else '', ''.join(out))


def _steps(items, mod=''):
    """(pin, kicker, title, body HTML, foot HTML) as a strip of cards. The pin numbers match pins on a picture nearby."""
    li = []
    for n, kick, title, body, foot in items:
        li.append('<li class="gt-step">%s<h3 class="gt-step__title">%s%s</h3><p class="gt-step__body">%s</p>%s</li>'
                  % (('<span class="gt-pin gt-pin--lg" aria-hidden="true">%d</span>' % n) if n else '',
                     ('<span class="gt-step__kick">%s</span>' % _e(kick)) if kick else '', _e(title), body,
                     ('<p class="gt-step__foot">%s</p>' % foot) if foot else ''))
    return '<ol class="gt-steps gt-steps--%d%s">%s</ol>' % (len(items), ' ' + mod if mod else '', ''.join(li))


def _schedule(rows, mod=''):
    """(label, text HTML) rows, two to a line."""
    return '<dl class="gt-sched%s">%s</dl>' % (' ' + mod if mod else '',
                                               ''.join('<div class="gt-sched__row"><dt>%s</dt><dd>%s</dd></div>' % (_e(k), v) for k, v in rows))


def _exchange(heads, rows, mod=''):
    """(what one side says, the answer as HTML) as a two-column table."""
    trs = ''.join('<tr><th scope="row">%s</th><td data-label="%s">%s</td></tr>' % (_e(a), _a(heads[1]), b) for a, b in rows)
    return ('<div class="gt-xt%s"><table class="gt-xt__t"><thead><tr><th scope="col">%s</th><th scope="col">%s</th></tr></thead><tbody>%s</tbody></table></div>'
            % (' ' + mod if mod else '', _e(heads[0]), _e(heads[1]), trs))


def _link(href, words):
    return '<a class="gt-link" href="%s">%s</a>' % (_a(href), _e(words))


def _more(C, href, words):
    return '<p class="gt-more"><a class="gt-link" href="%s">%s%s</a></p>' % (_a(href), _e(words), C['s']('arrow-right'))


def _ps(ps, cls='gt-lede'):
    """Paragraphs already in HTML (links inside)."""
    return ''.join('<p class="%s">%s</p>' % (cls, p) for p in ps if p)


# ---- solutions/sales-led ----

def _sales_more(C):
    s, rel = C['s'], C['rel']
    roles = [
        ('handshake', 'Account executive', [('Keeps doing', 'Logs calls and notes in Salesforce or HubSpot.'),
                                            ('Gets', 'Their notes reach product tied to the contact and the account. If they want to look, they can '
                                                     'join as viewers to read the roadmap and ask Sage if a problem is already planned.')]),
        ('calendar', 'Account manager', [('Keeps doing', 'Owns the renewal.'),
                                         ('Gets', 'Each account with its ARR, plan and renewal date, and the account’s value next to every request it raised.')]),
        ('target', 'Product manager', [('Keeps doing', 'Scopes the work and ships it.'),
                                       ('Gets', 'Links each new ask to an opportunity, with the accounts, revenue impact and quotes behind it.')]),
        ('layers', 'Head of product', [('Keeps doing', 'Sets direction.'),
                                       ('Gets', 'Objectives for retention, expansion and new business, and every roadmap item showing which one it serves.')]),
    ]
    who = _band('gs-who',
        '<div class="gt-split gt-split--lean"><div>%s%s%s</div>%s</div>'
        % (_h2('gs-who', 'Who uses what'),
           _ledes(['Reps keep logging calls in the CRM. What they log reaches product with the account attached, and each role below gets '
                   'one view it didn’t have.']),
           _roles(C, roles),
           _shot(C, 'gtm-fb-senders', 'Feedback items, each with its type and the customer who sent it. From the %s.' % _demo_link(),
                 fade=True, mod='gs-who__shot')), alt=True)

    objs = [
        ('“Reps won’t log asks in another tool.”',
         'They don’t have to. Notes and call logs sync from Salesforce or HubSpot, and tickets from Zendesk, Intercom or Freshdesk.',
         ['salesforce.png', 'hubspot.png', 'zendesk.png', 'intercom.png']),
        ('“We record our calls in Gong.”',
         'Gong isn’t connected yet. It’s %s. Today, transcripts come in from Fireflies.ai, and recordings you upload are transcribed '
         'with timestamps and speakers.' % _link(rel + 'capabilities/discover/index.html', 'listed as coming soon'),
         ['fireflies.png']),
        ('“A rep’s summary isn’t the customer talking.”',
         'Agreed. On a call, your own people are recognized by name and email domain, and only the customer’s words count as customer evidence.',
         []),
        ('“One big account will drown out the rest.”',
         'Each customer counts once, however often they ask. Revenue still shows: each opportunity lists the revenue of the accounts behind it. '
         'See %s.' % _link(rel + 'solutions/enterprise-led/index.html#accounts-count-once', 'how accounts are counted'),
         []),
        ('“We can’t buy a seat for every rep.”',
         'Pricing is per product, not per seat: $500 a month billed annually, or $600 billed monthly. A product with 5 people and a product '
         'with 500 people cost the same.',
         []),
    ]
    obj = _band('gs-objections', '<div class="gt-head">%s%s</div>%s'
                % (_h2('gs-objections', 'Objections from sales'),
                   _ledes(['What sales leaders raise before a trial, and our answers. One answer is a no.']), _objections(C, objs)))
    return [who, obj]


# ---- solutions/enterprise-led ----

def _ent_accounts(C):
    rows = [('Largest account', 9), ('Second account', 2), ('Third account', 1), ('Fourth account', 1)]
    trs = ''.join(
        '<tr><th scope="row">%s</th><td><span class="ge-tally__marks" aria-hidden="true">%s</span><span class="ge-tally__n">%d</span></td>'
        '<td><span class="ge-tally__voice">1</span></td></tr>' % (_e(who), '<span class="ge-tally__mark"></span>' * n, n) for who, n in rows)
    fig = ('<figure class="ge-tally" aria-labelledby="ge-tally-cap"><table class="ge-tally__t"><thead><tr><th scope="col">Account</th>'
           '<th scope="col">Mentions</th><th scope="col">Voices</th></tr></thead><tbody>%s</tbody>'
           '<tfoot><tr><th scope="row">Total</th><td><span class="ge-tally__n">%d</span></td><td><span class="ge-tally__sum">%d</span></td></tr></tfoot></table>'
           '<figcaption id="ge-tally-cap" class="gt-figcap">Many mentions from one account, counted as one voice. Illustrative.</figcaption></figure>'
           % (trs, sum(n for _, n in rows), len(rows)))
    return _band('accounts-count-once',
        '<div class="gt-split gt-split--lean gt-split--center"><div>%s%s</div>%s</div>'
        % (_h2('accounts-count-once', 'Accounts count once'),
           _ledes(['A third of the revenue doesn’t make a third of the evidence. When Shorter Loop weighs evidence, it counts customers, and each customer once.',
                   'Three interviews and two tickets from the same customer count as one voice. Ten quotes from one call are one source.',
                   'When enterprise evidence backs an idea and mid-market evidence keeps contradicting it, the integrity review raises it: '
                   'Evidence that splits by segment.',
                   'Shorter Loop also lists where you’re thin: customer groups with fewer than three pieces of evidence, and statements with no '
                   'evidence from the segment they name.',
                   'Revenue still counts where it should. Each opportunity shows the revenue of the accounts behind it.']), fig))


def _ent_more(C):
    s, rel = C['s'], C['rel']
    stops = [
        (1, '', 'Before', _e('Ask Sage for the account’s open requests, and how many other accounts share the problem behind each.'), ''),
        (2, '', 'At the QBR', _e('Walk through the roadmap with each lane’s meaning on screen. In the FlowDesk demo product the lanes read Now, '
                                 '“committed, in motion”; Next, “validated, queued”; Later, “directional”. Export it as a PDF if they want a copy.'), ''),
        (3, '', 'After', _e('Link each request to the problem it points at. The request stays linked as feedback, so you can show the account '
                            'what came of it.'), ''),
    ]
    qbr = _band('ge-qbr',
        '<div class="gt-head">%s%s</div>%s<p class="ge-loop">%sNext QBR opens with results</p>%s'
        % (_h2('ge-qbr', 'A QBR cycle'),
           _ledes(['The QBR stays your meeting. Shorter Loop changes what you bring into it and what you write down afterwards.']),
           _steps(stops), s('rotate-ccw'),
           _shot(C, 'outcomes-roadmap-lane', 'Now, Next and Later, each with what it promises. From the %s.' % _demo_link(),
                 pins=[(2, 18.6, 10.5)], scroll=True, mod='gt-shot--after')))

    alert = (
        '<figure class="ge-alert" aria-labelledby="ge-alert-cap">'
        '<p class="ge-alert__item">%sEpic: <strong>Custom audit export</strong></p>'
        '<div class="ge-alert__call"><p class="ge-alert__title">%sNew evidence disagrees with work in progress</p>'
        '<p class="ge-alert__msg">Evidence added since the work started goes against an assumption this epic depends on.</p>'
        '<p class="ge-alert__field"><span class="ge-alert__label">Reason</span><span class="ge-alert__value">The renewal contract names this export.</span></p>'
        '<p class="ge-alert__acts"><span class="ge-alert__btn">Keep anyway</span><span class="ge-alert__btn ge-alert__btn--ghost">Cancel</span></p></div>'
        '<figcaption id="ge-alert-cap" class="gt-figcap">An evidence alert, with a reason being added. Illustrative, drawn from the app’s alert.</figcaption>'
        '</figure>' % (s('box'), s('alert-triangle')))
    kept = _band('ge-kept',
        '<div class="gt-split gt-split--contract"><div>%s%s</div>%s</div>'
        % (_h2('ge-kept', 'Commitments kept anyway'),
           _ledes(['Sometimes the renewal needs the feature as written, whatever the interviews say. Shorter Loop won’t stop you building it. '
                   'It asks you to say why.',
                   'When new evidence turns against work already in progress, an alert appears at the top of the epic, feature or version. It offers '
                   'two choices: Review, or Keep anyway. Keep anyway won’t save without a one-line reason.']), alert), alt=True)

    rows = [
        ('Hosting', 'Railway’s Frankfurt region in Germany, on every plan.'),
        ('Model training', 'Not used to train models, ours or our AI provider’s.'),
        ('AI processing', 'When Sage reads a document, the relevant text goes to the model provider through one gateway we run. The providers are '
                          'Anthropic and OpenAI, in the US.'),
        ('Access', 'Each product is an access boundary. People see only the products they’re given.'),
        ('Sign-in', 'Single sign-on with SAML: Okta, Microsoft Entra ID, OneLogin, Google Workspace or any SAML 2.0 provider. Included in the plan.'),
        ('Leaving', 'Export everything at any time. We delete your data on request, backups included once they expire.'),
        ('Audits', 'Shorter Loop is not currently SOC 2 certified. The SOC 2 Type I audit started in November 2026. A SOC 2 or ISO 27001 report '
                   'you can read is expected in Q1 2027.'),
        ('Contracts', 'We sign a DPA with any customer who asks.'),
    ]
    data = _band('ge-data', '<div class="gt-head">%s%s</div>%s%s'
                 % (_h2('ge-data', 'Your customers’ data'),
                    _ledes(['QBR notes and contracts hold your customers’ words and numbers. Here is where they go, and what isn’t in place yet.']),
                    _schedule([(k, _e(v)) for k, v in rows]), _more(C, rel + 'security/index.html', 'Read the security page')))
    return [qbr, kept, data]


# ---- solutions/founder-led ----

def _founder_checked(C):
    s = C['s']
    parts = [('message-square', 'The sentence from your memo, quoted'), ('file-text', 'The evidence, quoted and opened at the passage'),
             ('help-circle', 'The reason it was raised')]
    verdicts = [('warning', 'Assumption stated as fact'), ('warning', 'Stronger than the evidence'), ('neutral', 'Out of date'),
                ('danger', 'Evidence points the other way')]
    card = ('<div class="gf-check"><p class="gf-check__lead">The integrity review lists the problems it finds. Each one shows:</p>'
            '<ul class="gf-check__parts">%s</ul><p class="gf-check__sub">Four it can raise in a memo</p><ul class="gf-check__verdicts">%s</ul></div>'
            % (''.join('<li><span class="gf-check__icon" aria-hidden="true">%s</span>%s</li>' % (s(ic), _e(t)) for ic, t in parts),
               ''.join('<li><span class="gt-pill gt-pill--%s">%s</span></li>' % (tone, _e(v)) for tone, v in verdicts)))
    return _band('gf-checked',
        '<div class="gt-split gt-split--center"><div>%s%s</div>%s</div>'
        % (_h2('gf-checked', 'What gets checked'),
           _ledes(['Upload a strategy memo or a board deck and the integrity review reads the statements in it.',
                   'Your own documents can’t vouch for themselves. Strategy documents, PRDs and decision logs count as one origin together, however '
                   'many there are. Customer evidence or outside research has to agree.',
                   'When the review finds nothing, it says it hasn’t raised a problem. It never says the memo was checked and found fine.']), card))


def _founder_more(C):
    s, rel = C['s'], C['rel']
    weeks = [
        (1, 'Week 1', 'Read what exists',
         _e('Upload the last strategy memo, the board deck and the planning docs. Look at what the review raised.'),
         _e('The founder: nothing beyond the documents.')),
        (2, 'Week 2', 'Name what the next idea depends on',
         _e('Sage suggests assumptions from the roadmap, opportunities and personas, each showing where Sage found it. Nothing is added until '
            'someone accepts it.'),
         _e('The founder: picks the assumption that would hurt most if it’s wrong.')),
        (3, 'Week 3', 'Test it cheaply',
         _e('Plan a small experiment on that assumption, with the number that would count as success.'),
         _e('The founder: agrees the target before the test starts.')),
        (4, 'Week 4', 'Decide with the result',
         _e('When the experiment finishes, its results are added as evidence, and the assumption’s status updates, for example to Backed by '
            'evidence or Evidence disagrees.'),
         _e('The founder: makes the call, with the result in hand.')),
    ]
    month = _band('gf-month',
        '<div class="gt-head">%s%s</div>%s%s'
        % (_h2('gf-month', 'The first month'),
           _ledes(['A suggested first month. Some tests take longer than a week, but the order holds.']), _steps(weeks),
           _shot(C, 'gtm-sage-suggests', 'Sage suggests 52 assumptions for FlowDesk, each showing where Sage found it. From the %s.' % _demo_link(),
                 pins=[(2, 41.5, 7.5)], scroll=True, mod='gt-shot--after')))

    ways = [('search', 'Find evidence', 'Drafts a question to Sage. It sends only when you do.'),
            ('check-circle', 'Accept risk', 'Asks for a one-line reason before it saves.')]
    instinct = _band('gf-instinct',
        '<div class="gt-split gt-split--center"><div>%s<p class="gt-statement">Founders sometimes know before the evidence does.</p></div><div>%s'
        '<ul class="gf-ways">%s</ul>%s</div></div>'
        % (_h2('gf-instinct', 'Building on instinct'),
           _ledes(['Shorter Loop leaves room for that.',
                   'An epic, feature or version with no evidence behind it carries an alert with two ways forward.']),
           ''.join('<li class="gf-way"><p class="gf-way__name">%s%s</p><p>%s</p></li>' % (s(ic), _e(n), _e(d)) for ic, n, d in ways),
           _ps([_e('Each version’s outcome then shows how the bet went.'),
                _e('Before product-market fit, $500 a month is a real cost. The ') + _link(rel + 'shorter-loop-return-on-investment/index.html',
                                                                                        'return-on-investment calculator')
                + _e(' works out whether it pays, with your numbers.')])), alt=True)
    return [month, instinct]


# ---- solutions/product-agencies ----

def _agency_more(C):
    s, rel = C['s'], C['rel']
    clients = ''.join(
        '<li class="ga-ws__client"><p class="ga-ws__name">%s%s</p><p class="ga-ws__what">Its own feedback, research, roadmap and documents</p>'
        '<ul class="ga-ws__people"><li class="gt-tag">Your team: Editor</li><li class="gt-tag">Their team: Viewer</li></ul></li>'
        % (s('lock'), _e(n)) for n in ('Client A', 'Client B', 'Client C'))
    diagram = ('<div><figure class="ga-ws" aria-labelledby="ga-ws-cap"><p class="ga-ws__org">%sYour agency<span class="gt-tag">Strategic themes: shared</span></p>'
               '<ul class="ga-ws__clients">%s</ul>'
               '<figcaption id="ga-ws-cap" class="gt-figcap">One product per client, each its own boundary. Illustrative.</figcaption></figure>'
               '<p class="ga-ws__foot">Each client product costs $500 a month billed annually, or $600 billed monthly. Every capability and '
               '50,000 AI credits a month are included.</p></div>' % (s('users'), clients))
    clients_band = _band('ga-clients',
        '<div class="gt-split gt-split--even"><div>%s%s</div>%s</div>'
        % (_h2('ga-clients', 'One product per client'),
           _ledes(['Each client gets its own product in Shorter Loop: its own feedback, research, roadmap and documents, kept apart from every other client’s.',
                   'Products are access boundaries. Someone given access to one product sees that product and nothing else, so one client never sees '
                   'another’s work. The only thing shared across products is your organization’s strategic themes, so keep client names out of them.',
                   'Your own people get access to each client they work on, and switch between them.',
                   'Invite the client’s whole team at no extra cost. Stakeholders get the Viewer role: they see everything and can ask Sage, but '
                   'can’t change anything.']), diagram), alt=True)

    legend = ('<ol class="gt-legend"><li><span class="gt-pin gt-pin--lg" aria-hidden="true">1</span>Bets that paid off: 0 of 1</li>'
              '<li><span class="gt-pin gt-pin--lg" aria-hidden="true">2</span>1 inconclusive</li></ol>')
    handover = _band('ga-handover',
        '<div class="gt-split gt-split--lean"><div>%s%s</div><div><p class="gt-statement gt-statement--top">An inconclusive result is shown as '
        'inconclusive. That is what makes the results that did pay off believable to a client.</p>%s</div></div>%s'
        % (_h2('ga-handover', 'Results at handover'),
           _ledes(['The risk register above ends with no evidence for the next contract. The versions page is that evidence.',
                   'Each version records what it should change and the success criteria it has to meet, written before launch.',
                   'The versions page counts the active bets, the ones waiting for results and the bets that paid off. That’s the page to open at '
                   'the phase review. Client viewers can open it themselves.']), legend,
           _shot(C, 'gtm-versions-tally', 'FlowDesk’s version counts. From the %s.' % _demo_link(),
                 pins=[(1, 61.2, 25), (2, 59.6, 73)], scroll=True, mod='gt-shot--after')))

    rows = [
        ('“We’ve already done the research.”',
         _e('Good. Upload it with the brief, and Sage reads both. Where the research disagrees with the spec, the integrity review flags it and quotes both.')),
        ('“Testing will push the launch date.”',
         _e('Only the riskiest guesses get tested, by talking to five users or running a quick test. The rest of the spec goes ahead on schedule.')),
        ('“Just build what’s in the spec.”',
         _e('That’s the client’s call, and the build goes ahead. The assumption behind the requirement keeps its status, such as ')
         + '<span class="gt-pill gt-pill--neutral">No evidence found</span>'
         + _e('. If usage is low after launch, both sides can see which guess it was.')),
        ('“Our research can’t sit in an agency’s tool.”',
         _e('It sits in the client’s own product, apart from your other clients. How it’s stored and handled is on the ')
         + _link(rel + 'security/index.html', 'security page') + '.'),
        ('“Our developers work in Jira.”',
         _e('They keep working there. Jira syncs both ways, so the backlog and the bets behind it stay in step. The other trackers are on the ')
         + _link(rel + 'solutions/delivery-led/index.html', 'delivery-led page') + '.'),
    ]
    push = _band('ga-pushback', '<div class="gt-head">%s%s</div>%s'
                 % (_h2('ga-pushback', 'When the client pushes back'),
                    _ledes(['What clients say when you propose testing the spec, and what you can show them.']),
                    _exchange(['The client says', 'What you show them'], rows)), alt=True)
    return [clients_band, handover, push]


# ---- W2, round 4: product-led growth (gp-), engineering-led (gn-), data-led (gd-), delivery-led (gv-) ----

def _io(C, cols, mod=''):
    """Two equal cards side by side: (tone, icon, title, logos, [items as HTML])."""
    s = C['s']
    out = []
    for tone, ic, title, logos, items in cols:
        lg = ('<span class="gt-io__logos">%s</span>' % ''.join(_logo(C, f) for f in logos)) if logos else ''
        out.append('<div class="gt-io__col gt-io__col--%s"><h3 class="gt-io__head"><span class="gt-io__icon" aria-hidden="true">%s</span>%s</h3>%s'
                   '<ul class="gt-io__list">%s</ul></div>'
                   % (tone, s(ic), _e(title), lg, ''.join('<li>%s</li>' % it for it in items)))
    return '<div class="gt-io%s">%s</div>' % (' ' + mod if mod else '', ''.join(out))


def _plg_signals(C):
    rel = C['rel']
    rows = [
        ('message-square', 'What users ask for', ['intercom.png', 'zendesk.png', 'canny.png', 'pendo.png', 'slack.svg'],
         'Intercom, Zendesk, Canny, Pendo Feedback, Slack',
         'Ideas and issues in one feedback list. Each keeps the person and account it came from, and a link back to the original. '
         'Or collect them on Shorter Loop’s own board and in-product widget.'),
        ('circle-dollar', 'What the account is worth', ['planhat.png', 'hubspot.png', 'stripe.svg', 'chartmogul.svg'],
         'Planhat, HubSpot, Stripe, ChartMogul',
         'Accounts and their contacts beside every request. Planhat brings customers with their health and revenue. Stripe brings MRR and ARR '
         'in as KPIs. ChartMogul brings MRR, ARR, churn and customers, with twelve months of history.'),
        ('activity', 'What people do in the product', ['mixpanel.svg', 'amplitude.svg', 'posthog.svg'],
         'Mixpanel, Amplitude, PostHog',
         'Mixpanel funnels as KPIs, kept current. Amplitude and PostHog analytics beside the work they should inform. Sage reads aggregate '
         'figures, never session recordings or user-level data.'),
    ]
    trs = ''.join(
        '<tr><th scope="row"><span class="gp-sig__icon" aria-hidden="true">%s</span>%s</th>'
        '<td data-label="Where it lives today"><span class="gp-sig__logos">%s</span><span class="gp-sig__tools">%s</span></td>'
        '<td data-label="What it becomes in Shorter Loop">%s</td></tr>'
        % (C['s'](ic), _e(sig), ''.join(_logo(C, f) for f in logos), _e(tools), _e(does)) for ic, sig, logos, tools, does in rows)
    table = ('<div class="gp-sig"><table class="gp-sig__t"><thead><tr><th scope="col">The signal</th><th scope="col">Where it lives today</th>'
             '<th scope="col">What it becomes in Shorter Loop</th></tr></thead><tbody>%s</tbody></table>'
             '<p class="gp-sig__foot">%sAnything else reaches Shorter Loop through Make, the REST API, webhooks or a CSV upload.</p></div>'
             % (trs, _logo(C, 'make.svg')))
    notes = _ps([_e('If your self-serve accounts aren’t in a CRM, upload them as a CSV or bring them in from Planhat or HubSpot. '
                    'Stripe and ChartMogul give revenue totals, not each account.'),
                 _e('Free users’ requests stay in the same list with their votes. Weighing adds who pays beside the count; it doesn’t remove the count.')],
                'gp-sig__note')
    link = _ps(['For teams that read funnels more than feedback, the %s pairs each drop in a metric with what customers said.'
                % _link(rel + 'solutions/data-led/index.html', 'data-led page')], 'gt-lede gp-sig__more')
    return _band('gp-signals', '<div class="gt-head">%s%s</div>%s<div class="gp-sig__notes">%s</div>%s'
                 % (_h2('gp-signals', 'Where each signal comes from'),
                    _ledes(['A vote count needs two more columns before it can rank anything. One says what the account pays; the other, what its '
                            'people did in the product. Both usually live in tools you already run.']), table, notes, link))


def _plg_upgraders(C):
    rel = C['rel']
    steps = [
        (1, '', 'Write down the belief', _e('For example: accounts upgrade once a second person starts using the product. It sits as an '
                                            'assumption under the opportunity it supports.'), ''),
        (2, '', 'Choose who takes part', _e('Pick the people by name, or take a cohort or a customer segment. Run it as interviews or a survey.'), ''),
        (3, '', 'Record what you heard', _e('Interview notes and call transcripts attach as evidence, next to the assumption they test.'), ''),
    ]
    return _band('gp-upgraders',
        '<div class="gt-split gt-split--lean gp-up"><div>%s%s%s%s</div>%s</div>'
        % (_h2('gp-upgraders', 'Asking upgraders why'),
           _ledes(['Stage 2 asks you to talk to a handful of accounts that upgraded and a handful that stalled. In Shorter Loop that round of '
                   'calls is an experiment. What you hear updates the assumptions it was set up to test.']),
           _steps(steps, 'gt-steps--gap'),
           _ps(['The experiment can’t start without a success target, and its result moves the assumption. %s'
                % _link(rel + 'solutions/data-led/index.html#gd-targets', 'See how on the data-led page')], 'gt-lede gp-up__end'),
           _shot(C, 'gtm-exp-interview', 'Two experiments FlowDesk has planned: a cohort check in its analytics and a round of interviews. '
                 'From the %s.' % _demo_link(), mod='gp-up__shot')))


def _eng_rfc(C):
    steps = [
        (1, '', 'Kept as written', _e('The file you upload is never changed, and you can always download it.'), ''),
        (2, '', 'Read and dated', _e('Sage works out what kind of document it is and dates it. When it can’t tell, it says so and waits for you.'), ''),
        (3, '', 'Read for claims', _e('Sage pulls out each specific statement and where it sits in the document. Nobody has to review them one by one.'), ''),
        (4, '', 'Checked against customers', _e('The integrity review raises what customer evidence disputes, quoting both the RFC and the evidence.'), ''),
        (5, '', 'Rechecked as evidence arrives', _e('New interviews and tickets recheck the assumptions they touch, and an alert appears on the epic, '
                                                   'feature or version that rests on them.'), ''),
    ]
    return _band('gn-rfc', '<div class="gt-head">%s%s</div>%s%s'
                 % (_h2('gn-rfc', 'What happens to an RFC'),
                    _ledes(['Stage 0 starts with an upload. Here is what Shorter Loop does with the document, and what it leaves alone.']),
                    _steps(steps, 'gt-steps--gap'),
                    _shot(C, 'gtm-doc-unread', 'When Sage can’t tell what a document is, it asks you instead of guessing. From the %s.' % _demo_link(),
                          pins=[(2, 87.6, 44)], scroll=True, mod='gt-shot--after')))


def _eng_people(C):
    rows = [
        ('Engineer', _e('Opens an epic and reads the customer problem and the feedback behind it before building. Keeps working in Jira, '
                        'GitHub, GitLab or Linear.')),
        ('Tech lead or architect', _e('Uploads the RFC and design docs, and reads what the integrity review raised in them before the architecture review.')),
        ('Product manager', _e('Owns the opportunities: each customer problem, the evidence under it and the solutions linked to it.')),
        ('CTO or founder', _e('Reads each objective with the problems and solutions under it. Asks Sage which roadmap items rest on assumptions '
                              'no evidence backs yet.')),
    ]
    agents = ('<p class="gn-agents">%s<span><strong>Coding agents.</strong> Claude Code, Codex and Cursor build from the same strategy through '
              'the Shorter Loop MCP server.</span></p>' % _logo(C, 'mcp_server.png'))
    return _band('gn-people', '<div class="gt-head">%s%s</div>%s%s<div class="gt-split gt-split--even gn-people__notes">%s</div>'
                 % (_h2('gn-people', 'Engineers, leads and agents'),
                    _ledes(['Engineers stay in their tracker. The people who decide what gets built read the same customer problem they do.']),
                    _exchange(['Role', 'What they do in Shorter Loop'], rows, 'gn-people__t'), agents,
                    _ps([_e('Security, upgrades and platform work can name the objective they serve instead of a customer problem. When an item '
                            'has nothing behind it, Sage says so, and you can still ship it.'),
                         _e('The whole team can join: the price is per product, with no limit on people. Viewers see everything and can ask Sage, '
                            'but can’t change anything.')], 'gn-people__note')))


def _data_numbers(C):
    plan = ('<div class="gd-vs__plan"><p class="gd-vs__label">What the plan says</p><p class="gd-vs__opp"><span class="gt-key">OPP-1</span>'
            'Raise the deflection rate from 28 percent to 45 percent</p><p class="gd-vs__src">On the FlowDesk roadmap, and in an August digest.</p></div>')
    shot = _shot(C, 'gtm-sage-baseline', 'Sage’s answer in the %s: the roadmap item, the assumption behind it, and the sources that disagree.'
                 % _demo_link(), mod='gd-vs__shot')
    return _band('gd-numbers', '<div class="gt-head">%s%s</div>'
                 '<div class="gd-vs">%s<span class="gd-vs__arrow" aria-hidden="true">%s</span><div class="gd-vs__ev"><p class="gd-vs__label">'
                 'What the evidence says</p>%s</div></div>%s'
                 % (_h2('gd-numbers', 'Numbers that disagree'),
                    _ledes(['A data-led team trusts its numbers, so a wrong one travels far. Ask Sage and it sets the numbers your plans state '
                            'beside the ones your KPIs and interviews record.']),
                    plan, C['s']('arrow-right'), shot,
                    _ledes(['In the FlowDesk demo, Sage was asked which roadmap items rest on untested assumptions. The first test it proposed was '
                            'to settle the deflection baseline, 28% against 33%, before anything else.'], 'gt-lede gd-vs__after')))


def _data_targets(C):
    rel = C['rel']
    steps = [
        (1, '', 'Planned', _e('Name the assumptions the experiment tests. Then set at least one success target with a number, such as above 60% '
                              'with at least 50 responses. Until both are there, it can’t start.'), ''),
        (2, '', 'Running', _e('The A/B test runs in your testing tool, as it does today. When you need the reason behind the number, the same '
                              'experiment can be an interview or a survey.'), ''),
        (3, '', 'Reviewing results', _e('Enter what you measured. Each target shows whether it meets the bar, and says so when the minimum '
                                        'sample isn’t reached yet.'), ''),
        (4, '', 'Finished', _e('Record the result as Met the target, Missed the target or Inconclusive. The results are added as evidence, and Sage rechecks '
                               'the assumptions the experiment tested.'), ''),
    ]
    after = ('<div class="gt-split gt-split--lean gt-split--center gd-after"><div>%s</div><div><p class="gt-statement gt-statement--top">'
             'A linked metric is not the same as a causal effect.</p>%s</div></div>'
             % (_ledes(['A metric moves after a release, and the release gets the credit. Shorter Loop keeps the intended outcome, what shipped '
                        'and the change you saw in one record. It also records what else changed at the same time. The verdict stays with the team.']),
                _more(C, rel + 'solutions/know-what-changed-after-you-shipped/index.html', 'See how a release review keeps them apart')))
    return _band('gd-targets', '<div class="gt-head">%s%s</div>%s%s%s%s'
                 % (_h2('gd-targets', 'Success targets before tests'),
                    _ledes(['Stage 2 asks for the hypothesis before the test. The experiment page holds you to it, one status at a time.']),
                    _shot(C, 'gtm-exp-gate', 'A planned experiment in the %s, waiting for an assumption and a success target before it can start.'
                          % _demo_link(), scroll=True, mod='gd-targets__shot'),
                    _steps(steps, 'gt-steps--gap'),
                    _ledes(['A missed target is a result too. On the FlowDesk board, an alerting backtest on historical CSAT data finished as '
                            'Missed the target. It stays on the board with that label.'], 'gt-lede gd-missed'),
                    after))


def _data_reads(C):
    cols = [
        ('in', 'arrow-down', 'Comes in', ['mixpanel.svg', 'amplitude.svg', 'posthog.svg', 'stripe.svg', 'chartmogul.svg', 'mcp_server.png'],
         [_e('Funnels from Mixpanel, as KPIs whose numbers stay current.'),
          _e('Product analytics from Amplitude and PostHog, next to the work they should inform.'),
          _e('Revenue: MRR and ARR from Stripe as KPIs, and ChartMogul’s SaaS metrics.'),
          _e('A single number over MCP, when a KPI needs it. A product admin picks which tools Sage may call.')]),
        ('out', 'eye-off', 'Stays out', [],
         [_e('Session recordings.'),
          _e('User-level data. Analytics arrive as aggregate figures.'),
          _e('Any source you haven’t approved. Sage asks before it reads a new one, for one question or for good.'),
          _e('Model training. None of it is used to train models.')]),
    ]
    return _band('gd-reads', '<div class="gt-head">%s%s</div>%s%s'
                 % (_h2('gd-reads', 'What Sage reads from analytics'),
                    _ledes(['Product data is the most sensitive thing a data-led team owns. Here is what Sage reads from your analytics tools, and what it never sees.']),
                    _io(C, cols), _ledes(['Each product is its own data boundary, and customer data is hosted in Frankfurt by default.'], 'gt-lede gt-io__foot')),
                 alt=True)


def _deliv_bet(C):
    cards = ('<div class="gv-ver"><div class="gv-ver__card"><p class="gv-ver__head">%sA Jira version</p><p>A set of features released together. It ends '
             'up as a date bucket for whatever is ready, and scope follows the calendar. Nothing in it says what the slice was meant to prove.</p></div>'
             '<span class="gv-ver__arrow" aria-hidden="true">%s</span>'
             '<div class="gv-ver__card gv-ver__card--sl"><p class="gv-ver__head">%sA Shorter Loop version</p><p>A slice of one solution, with the bet '
             'it has to prove written on it. Beside its status: who can see it so far, and whether the bet paid off.</p></div></div>'
             % (_logo(C, 'jira.svg'), C['s']('arrow-right'), C['s']('target')))
    return _band('gv-bet', '<div class="gt-head">%s%s</div>%s%s%s'
                 % (_h2('gv-bet', 'A version is a bet'), _ledes(['Delivery teams already plan in versions. The difference is what a version holds.']),
                    cards,
                    _ledes(['A release is a separate decision. It can carry versions from any solution, and moving its date doesn’t change what’s in them.'],
                           'gt-lede gv-ver__release'),
                    _shot(C, 'gtm-versions-bets', 'Versions in the %s, each under its solution, with its status, exposure, outcome and release.'
                          % _demo_link(), scroll=True, mod='gt-shot--after')))


def _deliv_after(C):
    s = C['s']
    nodes = [
        ('Before it ships', 'Write the hypothesis and success criteria. They stay as written, so nobody can move the bar once results arrive. '
                            'Without a hypothesis, the version shows a reminder, and Sage can draft one.'),
        ('Assessment starts', 'You choose when: once the full scope ships, once the items you marked as minimum testable ship, or when you confirm it.'),
        ('The days are counted', 'Shorter Loop counts from the start and flags versions that have gone too long without an outcome.'),
        ('The team records a verdict', 'With it goes the evidence behind it. If the result is unclear, mark it inconclusive and say what you saw.'),
        ('Choose the next decision', 'One of the five on the right, recorded on the version.'),
    ]
    tl = ''.join('<li class="gv-tl__node"><h3 class="gv-tl__title">%s</h3><p>%s</p></li>' % (_e(t), _e(d)) for t, d in nodes)
    nexts = ['Investigate', 'Continue the rollout', 'Create the next version', 'Stop the solution', 'Go back to the opportunity']
    side = ('<div class="gv-after__side">%s<div class="gv-next"><p class="gv-next__title">%sThe next decision</p><ul class="gv-next__list">%s</ul></div></div>'
            % (_shot(C, 'compare-version-activity',
                     'One FlowDesk version’s activity, newest first: a verdict of hypothesis inconclusive, exposure changed to partial, assessment '
                     'started, status moved to in progress, version created. From the %s.' % _demo_link(), mod='gv-after__shot'),
               s('git-branch'), ''.join('<li>%s</li>' % _e(n) for n in nexts)))
    return _band('gv-after', '<div class="gt-split gt-split--lean"><div>%s%s<ol class="gv-tl">%s</ol></div>%s</div>'
                 % (_h2('gv-after', 'Measuring after release'),
                    _ledes(['Stage 2 says to check the metric the work was meant to move. On a version, that check starts on a date you choose '
                            'and runs until someone records a verdict.']), tl, side))


def _deliv_where(C):
    cols = [
        ('out', 'list', 'In your tracker', ['jira.svg', 'azure_devops.svg', 'github.png', 'gitlab.svg', 'linear.png', 'clickup.svg', 'monday.svg', 'rally.jpg'],
         [_e('Tickets, sprints and boards'), _e('Day-to-day status'), _e('Your workflows')]),
        ('in', 'target', 'In Shorter Loop', [],
         [_e('The objective, opportunity and solution each epic serves'), _e('Versions, the bet each one carries, and releases'),
          _e('Value and effort for each backlog item, kept apart, and a line marking what this period funds'),
          _e('The release plan, the runbook and what you will tell customers')]),
    ]
    return _band('gv-where', '<div class="gt-head">%s</div>%s<div class="gt-split gt-split--even gv-where__notes">%s</div>'
                 % (_h2('gv-where', 'What lives where'), _io(C, cols),
                    _ledes(['Jira, Azure DevOps, GitHub, GitLab, ClickUp and monday.com sync both ways. Linear and Rally import one way. Status '
                            'stays current while the integration is connected.',
                            'How soon it is useful depends on how fast you connect what you have. For a ten-person team that has typically taken '
                            'about five days.'])), alt=True)


MIDDLES = {'sales': _mid_sales, 'slt': _mid_slt, 'ent': _mid_ent, 'founder': _mid_founder, 'plg': _mid_plg,
           'eng': _mid_eng, 'data': _mid_data, 'deliv': _mid_deliv, 'agency': _mid_agency}


# ---------------------------------------------------------------------------------------------------------
# the page
# ---------------------------------------------------------------------------------------------------------

def build(main_el, page):
    key = PAGES.get(page.strip('/'))
    if key is None or main_el.find(cls='gt-hero') is not None:
        return False
    W = _read(main_el)
    need = ('hero', 'today', 'problem', 'shift', 'stages', 'keeps', 'close')
    if any(k not in W for k in need):
        return False
    rel = '../' * len([p for p in page.strip('/').split('/') if p])
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)

    hero = W['hero']
    crumb = hero.find(cls='pg-crumb')
    if crumb is not None:
        crumb_html = crumb.html()
    else:
        crumb_html = ('<nav class="pg-crumb" aria-label="Breadcrumb"><span>Solutions</span><span aria-hidden="true">/</span>'
                      '<span aria-current="page">%s</span></nav>' % _e(_t(hero.find(cls='eyebrow')).split('·')[-1].strip() or 'Sales-led teams'))
    h1 = _t(hero.find(tag='h1'))
    lede = [_t(p) for p in hero.find(cls='page-hero__lead').find_all(tag='p')]
    ctas = hero.find(cls='page-hero__ctas')
    note = _t(hero.find(cls='page-hero__note'))

    today = W['today']
    td_h2, td_lede = _head(today)
    steps = []
    for a in today.find_all(cls='lb-card-trail__step'):
        k = [_t(x) for x in a.find(cls='lb-card-trail__kicker').find_all(tag='span')]
        steps.append((k[-1] if k else '', _t(a.find(tag='h3'))))
    W['steps'] = steps

    prob = W['problem']
    pr_h2, pr_lede = _head(prob)
    symptoms = [(_t(li.find(cls='lb-list__text')), _t(li.find(cls='lb-list__desc'))) for li in prob.find_all(cls='lb-list__item')]
    for t, d in symptoms:
        if t.startswith('Free users set the roadmap'):
            W['favor'] = d

    shift = W['shift']
    sh_h2, sh_lede = _head(shift)
    callout = shift.find(cls='lb-callout')
    q_title = _t(callout.find(cls='lb-callout__title'))
    q_body = _t(callout.find(cls='lb-callout__body'))
    questions = [x.strip() for x in re.split(r'(?<=\?)\s+', q_body) if x.strip()]
    W['questions'] = questions if len(questions) >= 2 else [q_body, '']

    stg = W['stages']
    st_h2, st_lede = _head(stg)
    heads = [_t(th) for th in stg.find(tag='thead').find_all(tag='th')]
    if len(heads) < 3:
        heads = ['Stage', 'What changes', 'What Shorter Loop does']
    rows = []
    for tr in stg.find(tag='tbody').find_all(tag='tr'):
        cells = [c for c in tr.children if not c.is_text and c.tag in ('th', 'td')]
        rows.append(tuple(_t(c) for c in cells[:3]))

    keeps = W['keeps']
    C = dict(s=s, rel=rel, key=key, steps=steps, td_h2=td_h2, td_lede=td_lede, pr_h2=pr_h2, pr_lede=pr_lede, symptoms=symptoms,
             sh_h2=sh_h2, sh_lede=sh_lede, q_title=q_title, questions=W['questions'], st_h2=st_h2, st_lede=st_lede, heads=heads,
             rows=rows, kp_h2=_t(keeps.find(tag='h2')), kept=[_t(li.find(cls='lb-list__text')) for li in keeps.find_all(cls='lb-list__item')],
             paper=W.get('paper'))

    # ---- hero ----
    if key in HEROES:
        piece, replay = HEROES[key](s, W)
    elif key in HEROES_REL:
        piece, replay = HEROES_REL[key](s, W, rel)
    else:
        piece, replay = HEROES_TOO[key](s, W)
    hn = HERO_NOTE.get(key, '')
    hnote = ('<p class="gt-hero__src">%s</p>' % (hn % _demo_link() if '%s' in hn else _e(hn))) if hn else ''
    H = ['<section class="gt-hero" aria-labelledby="gt-title"><div class="gt-wrap gt-hero__grid">'
         '<div class="gt-hero__text">%s<h1 id="gt-title" class="gt-hero__title">%s</h1>'
         '<p class="gt-hero__lede">%s</p><div class="gt-actions">%s</div>%s</div>'
         '<div class="gt-hero__stage gt-hero__stage--%s" role="group" aria-label="%s">%s<div class="gt-hero__foot">%s%s</div></div>'
         '</div></section>'
         % (crumb_html, _e(h1), _e(' '.join(lede)), ctas.inner_html() if ctas is not None else '',
            ('<p class="gt-hero__note">%s</p>' % _e(note)) if note else '', key, _a(HERO_LABEL[key]), piece, hnote,
            ('<button type="button" class="gt-replay" data-w2-replay="gt-live">%sPlay it again</button>' % s('rotate-ccw')) if replay else '')]
    H += MIDDLES[key](C)

    close = W['close']
    close.remove()
    main_el.children = []
    for n in dom.raw(''.join(H)):
        main_el.append(n)
    main_el.append(close)
    main_el.add_class('gt', 'gt--' + key)
    return True
