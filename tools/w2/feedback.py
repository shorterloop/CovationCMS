"""/capabilities/feedback, redesigned: noise becoming a problem, told with the Solveo case's own numbers.

pages.py renders the page from the mirror; this module then swaps everything in <main> above the
walkthrough (section.pg-walk-section, which stays pages.py's with its tabs, as do the FAQ and the
closing call to action) for the new design. Every line of the mirror's copy is kept.

  hero      the title, and the sorter: seven complaints from the case gather into one cluster (once, on load)
  weight    "Feedback arrives from every direction": four notes, the same weight each, no problem named
  noise     "Faster sorting gives you confident noise": what a request tells you beside what the decision needs
  slice     "a small, loud slice": 100 dots for the 1% and the 90%, and the 80% against 8% gap
  chain     "Planning turns into a negotiation": the four costs as a chain that ends in the lost account
  funnel    "Treat each request as evidence": the five steps, each with where Solveo stood at it
  bento     "One list, grouped by problem": six features, each with a small piece of the product
  case      "From 207 feedback items": the case file, then the walkthrough follows

Every number in a picture comes from the page: the case text, and the walkthrough's own screenshots
(the vote counts of FB-212, FB-208, FB-201 and the segment panel's 94, 71 and 42 items).
"""
import os
import re
from html import escape as e

from w2 import icons as I

OUT = os.path.join('capabilities', 'feedback', 'index.html')
LOGOS = '../../assets/images/logos/integrations/'
SOURCES = (('zendesk.webp', 'Zendesk'), ('intercom.webp', 'Intercom'), ('freshdesk.webp', 'Freshdesk'),
           ('helpscout.webp', 'Help Scout'), ('hubspot.webp', 'HubSpot'), ('canny.webp', 'Canny'),
           ('pendo.webp', 'Pendo'), ('slack.svg', 'Slack'))

# the sorter's notes: the case's own words (walkthrough steps 2 and 3)
REPORTED = ('The AI told a customer their refund was approved when it wasn’t',
            'An invented returns policy', 'A wrong delivery date', 'A callback promised that nobody could make')
ASKED = ('Limit auto-send to simple tickets', 'Switch the AI off for some queues', 'Show a confidence score')

NOTES = (  # the four kinds of note, and where each sits
    ('Votes on a portal', 'Wish lists from the customers who post most'),
    ('Sales notes in the CRM', 'Sales notes written while trying to close a deal'),
    ('Leadership', 'Leadership ideas logged as customer requests'),
    ('Escalation', '“A major account asked for it” as the tiebreaker'))

TRANSLATE = (('Someone wants a specific fix', 'The problem behind the fix'), ('Who wrote in', 'Who has the problem'),
             ('How many people voted', 'Whether other evidence agrees'),
             ('The words one customer used', 'Every wording of the same complaint, read together'))

COSTS = (('inbox', 'The PM becomes a request clerk', 'Triage, tagging and replies fill the week. There is no time left to find the problem behind the requests.'),
         ('trending-up', 'The roadmap follows whoever pushes hardest', 'Sales escalations and executive ideas win, because nobody can show what the quieter customers need.'),
         ('copy', 'The same complaint is triaged twelve times', 'Customers describe one problem in different words, and each version is handled on its own.'),
         ('alert-triangle', 'The request ships and the account leaves anyway', 'The team built the fix a customer asked for. The problem behind it turned out to be a different one.'))

STEPS = (('Collect it in one place', 'Support, sales, product tools and your own customer board feed one list, each item tagged with its source.', '207 items from Zendesk and Intercom'),
         ('Group it by the problem', 'Requests that describe the same problem sit together, whatever words the customer used.', '38 items in the largest cluster'),
         ('Check who is raising it', 'See which segments the feedback comes from, and whether they are the customers you’re building for.', '45% of the activity from enterprise accounts'),
         ('Turn it into an opportunity', 'A problem that holds up becomes an opportunity, with every feedback item still linked to it.', 'OPP-4, with all 38 items linked'),
         ('Test it against other evidence', 'Interviews, analytics and documents back the opportunity or contradict it, before anyone writes a spec.', '9 of 12 claims backed'))


def logo(f, name, cls='pg-fb-logo'):
    return '<span class="%s"><img src="%s%s" alt="%s" width="28" height="28" loading="lazy" decoding="async"></span>' % (cls, LOGOS, f, e(name))


def h2(id_, before, em, after):
    return '<h2 class="display-headline hs__title" id="%s">%s<span class="text-ember">%s</span>%s</h2>' % (id_, e(before), e(em), e(after))


def band(id_, inner, alt=False, extra=''):
    return ('<section class="section pg-band%s pg-fb-sec%s" aria-labelledby="%s"><div class="container">%s</div></section>'
            % (' pg-alt' if alt else '', extra, id_, inner))


def head(h, lede, cls=''):
    return '<header class="pg-head pg-fb-head%s">%s<div class="lead"><p>%s</p></div></header>' % ((' ' + cls) if cls else '', h, e(lede))


def hero(ic):
    s = lambda n: I.svg(ic, n)
    notes = ''.join('<li class="pg-fb-note pg-fb-note--bug" style="--i:%d"><span class="pg-fb-note__kind">%sReported</span>%s</li>' % (k, s('alert-circle'), e(t))
                    for k, t in enumerate(REPORTED))
    notes += ''.join('<li class="pg-fb-note pg-fb-note--ask" style="--i:%d"><span class="pg-fb-note__kind">%sAsked for</span>%s</li>' % (k + 4, s('message-square'), e(t))
                     for k, t in enumerate(ASKED))
    sorter = (
        '<div class="pg-fb-sorter" role="group" aria-labelledby="fb-sorter-title">'
        '<div class="pg-fb-sorter__bar"><p class="pg-fb-sorter__title" id="fb-sorter-title">Solveo’s feedback, read together</p>'
        '<span class="pg-fb-sorter__from">%s%s</span></div>'
        '<div class="pg-fb-sorter__body"><ul class="pg-fb-notes">%s</ul>'
        '<div class="pg-fb-sorter__join" aria-hidden="true"><svg viewBox="0 0 40 200" preserveAspectRatio="none">'
        '<path d="M0 10 C 24 10, 16 100, 40 100"/><path d="M0 55 C 24 55, 18 100, 40 100"/><path d="M0 100 L 40 100"/>'
        '<path d="M0 145 C 24 145, 18 100, 40 100"/><path d="M0 190 C 24 190, 16 100, 40 100"/></svg></div>'
        '<div class="pg-fb-cluster"><p class="pg-fb-cluster__k">%sCluster · 38 items</p>'
        '<p class="pg-fb-cluster__problem">AI answers are confidently wrong on medium and high complexity tickets</p>'
        '<p class="pg-fb-cluster__opp"><span class="pg-fb-cluster__id">OPP-4</span>9 of 12 claims backed</p></div>'
        '</div></div>') % (logo('zendesk.webp', 'Zendesk', 'pg-fb-logo pg-fb-logo--sm'), logo('intercom.webp', 'Intercom', 'pg-fb-logo pg-fb-logo--sm'),
                           notes, s('layers'))
    return (
        '<div class="cap-hero-shell cap-section-bg--primary"><section class="page-hero pg-fb-hero" aria-labelledby="fb-h1"><div class="container pg-fb-hero__grid">'
        '<div class="page-hero__content"><nav class="pg-crumb" aria-label="Breadcrumb"><a href="../../capabilities/index.html">Product</a><span aria-hidden="true">/</span>'
        '<span aria-current="page">Customer feedback management</span></nav>'
        '<h1 class="display-headline" id="fb-h1">Turn scattered requests into the customer problems <span class="text-ember">worth solving.</span></h1>'
        '<div class="page-hero__lead"><p>Bring feedback from support, sales and product tools into one list, grouped by the problem behind it, with the customers raising each one.</p>'
        '<p class="page-hero__note">An anonymized example from a real customer workspace you can open and inspect.</p></div>'
        '<div class="page-hero__ctas"><a href="https://app.shorterloop.com/register" class="btn btn--primary btn--lg" target="_blank" rel="noopener noreferrer" data-w2-ext="">Start free trial<span class="sr-only"> (opens in a new tab)</span></a>'
        '<a href="../../demo/index.html" class="btn btn--secondary btn--lg">Book a demo</a></div></div>'
        '%s</div></section></div>') % sorter


def weight(ic):
    s = lambda n: I.svg(ic, n)
    cards = ''.join(
        '<li class="pg-fb-in"><span class="pg-fb-in__src">%s</span><p class="pg-fb-in__text">%s</p>'
        '<div class="pg-fb-in__meta"><span class="pg-fb-in__label">Weight</span><span class="pg-fb-in__bar" aria-hidden="true"></span></div>'
        '<div class="pg-fb-in__meta"><span class="pg-fb-in__label">Problem behind it</span><span class="pg-fb-in__slot">Not known</span></div></li>'
        % (e(src), e(t)) for src, t in NOTES)
    return band('fb-weight', (
        '<div class="pg-fb-split"><div>%s<p class="pg-fb-body">Support tickets sit in Zendesk, sales notes in the CRM, votes on a portal, interview notes in a document somewhere. A product manager reads them one at a time. When planning comes around, the request with the most votes, the biggest account or the most senior sponsor goes in.</p></div>'
        '<div><ul class="pg-fb-ins">%s</ul><p class="pg-fb-verdict">%sEvery source arrives with the same weight. None of them says which problem the customer actually has.</p></div></div>')
        % (h2('fb-weight', 'Feedback arrives from every direction, and the ', 'loudest request', ' sets the roadmap.'), cards, s('help-circle')), alt=True)


def noise(ic):
    s = lambda n: I.svg(ic, n)
    rows = ''.join('<tr><td>%s</td><td class="pg-fb-tr__arrow" aria-hidden="true">%s</td><th scope="row">%s</th></tr>' % (e(a), s('arrow-right'), e(b))
                   for a, b in TRANSLATE)
    return band('fb-noise', (
        '<div class="pg-fb-split"><div>%s<p class="pg-fb-body">Feedback tools now summarize, cluster and rank requests with AI. Give them a pile of wish lists and escalations and they will still return a clean pattern, because finding patterns is what they are built to do. Nothing in the output says whether the pattern is real.</p>'
        '<p class="pg-fb-body">A vote count measures who wrote in. A product decision needs three other things: the problem behind the requests, the customers who have it, and other evidence that agrees.</p></div>'
        '<div class="pg-fb-tr"><table><thead class=\"sr-only\"><tr><th scope="col">What a request tells you</th><td></td><th scope="col">What the decision needs</th></tr></thead><tbody>%s</tbody></table></div></div>')
        % (h2('fb-noise', 'Faster sorting gives you ', 'confident noise', '.'), rows))


def slice_(ic):
    dots = ''.join('<span class="pg-fb-dot%s"></span>' % (' pg-fb-dot--one' if k == 0 else (' pg-fb-dot--some' if k < 10 else '')) for k in range(100))
    return band('fb-slice', (
        '%s'
        '<div class="pg-fb-research" data-fb-reveal><p class="pg-fb-research__label">What the research says</p><div class="pg-fb-research__grid">'
        '<figure class="pg-fb-stat"><div class="pg-fb-dots" role="img" aria-label="Of 100 people in an online community, 1 creates most of the contributions and 90 read and never contribute.">%s</div>'
        '<div class="pg-fb-stat__copy"><h3 class="pg-fb-stat__n">1%%</h3><p>of users in online communities create most of the contributions. 90%% read and never contribute.</p>'
        '<p class="pg-fb-legend"><span class="pg-fb-legend__i"><span class="pg-fb-key pg-fb-key--one"></span>1%% create</span> <span class="pg-fb-legend__i"><span class="pg-fb-key pg-fb-key--some"></span>9%% add a little</span> <span class="pg-fb-legend__i"><span class="pg-fb-key pg-fb-key--none"></span>90%% only read</span></p>'
        '<a class="pg-fb-source" href="https://www.nngroup.com/articles/participation-inequality/" data-w2-ext="" rel="nofollow">Jakob Nielsen, Nielsen Norman Group | 2006</a></div></figure>'
        '<figure class="pg-fb-stat"><div class="pg-fb-gap" role="img" aria-label="80%% of companies believed they delivered a superior customer experience; 8%% of their customers agreed.">'
        '<div class="pg-fb-gap__row"><span class="pg-fb-gap__name">Companies</span><span class="pg-fb-gap__track"><span class="pg-fb-gap__fill" style="--w:80%%"></span></span><span class="pg-fb-gap__v">80%%</span></div>'
        '<div class="pg-fb-gap__row"><span class="pg-fb-gap__name">Their customers</span><span class="pg-fb-gap__track"><span class="pg-fb-gap__fill pg-fb-gap__fill--low" style="--w:8%%"></span></span><span class="pg-fb-gap__v">8%%</span></div></div>'
        '<div class="pg-fb-stat__copy"><h3 class="pg-fb-stat__n">80%%</h3><p>of 362 companies believed they delivered a superior customer experience. 8%% of their customers agreed.</p>'
        '<a class="pg-fb-source" href="https://www.bain.com/insights/closing-the-delivery-gap/" data-w2-ext="" rel="nofollow">Bain &amp; Company, Closing the delivery gap | 2005</a></div></figure>'
        '</div></div>') % (head(h2('fb-slice', 'The customers who write in are ', 'a small, loud slice', ' of the ones you have.'),
                                'Most customers never post, vote or comment. The few who do shape the picture, and companies tend to trust that picture more than their customers do.',
                                'pg-fb-head--side'), dots), alt=True)


def chain(ic):
    s = lambda n: I.svg(ic, n)
    links = ''.join('<li class="pg-fb-link%s"><span class="pg-fb-link__icon">%s</span><h3>%s</h3><p>%s</p></li>'
                    % (' pg-fb-link--end' if k == 3 else '', s(icn), e(t), e(p)) for k, (icn, t, p) in enumerate(COSTS))
    return band('fb-chain', head(h2('fb-chain', 'Planning turns into ', 'a negotiation', ' nobody can settle.'),
                                 'In our experience, the cost shows up in the product team’s week long before it shows up in churn.')
                + '<ol class="pg-fb-chain">%s</ol>' % links)


def funnel(ic):
    rows = ''.join(
        '<li class="pg-fb-stage" style="--k:%d"><span class="pg-fb-stage__n">%02d</span><div class="pg-fb-stage__copy"><h3>%s</h3><p>%s</p></div>'
        '<div class="pg-fb-stage__case"><span class="pg-fb-stage__bar" aria-hidden="true"></span><span class="pg-fb-stage__fact"><span class="pg-fb-stage__who">Solveo</span>%s</span></div></li>'
        % (k, k + 1, e(t), e(p), e(f)) for k, (t, p, f) in enumerate(STEPS))
    return band('fb-funnel', head(h2('fb-funnel', 'Treat each request as evidence about a problem, and ', 'check it', ' before it reaches the roadmap.'),
                                  'Keep listening everywhere. Change what happens after the feedback arrives.')
                + '<ol class="pg-fb-funnel">%s</ol>' % rows, alt=True)


def bento(ic):
    s = lambda n: I.svg(ic, n)
    logos = ''.join(logo(f, n) for f, n in SOURCES)
    tiles = [
        ('pg-fb-tile--sources', 'Every source in one list', 'Connect Zendesk, Intercom, Freshdesk, Help Scout, HubSpot, Canny, Pendo, Slack and more, or upload CSV and JSON. Each item keeps a link back to the original.',
         '<div class="pg-fb-wall">%s<span class="pg-fb-file">CSV</span><span class="pg-fb-file">JSON</span></div>' % logos),
        ('pg-fb-tile--board', 'A board and a widget for your customers', 'Invite customers to vote, comment and post on your board, or embed the feedback widget in your product.',
         '<ul class="pg-fb-board" aria-hidden="true">'
         '<li><span class="pg-fb-vote">%s31</span>AI sent a confident wrong answer on a refund dispute</li>'
         '<li><span class="pg-fb-vote">%s24</span>Let us limit auto-send to simple tickets</li>'
         '<li><span class="pg-fb-vote">%s18</span>Hand-off to an agent loses the conversation thread</li></ul>' % (s('arrow-up'), s('arrow-up'), s('arrow-up'))),
        ('pg-fb-tile--similar', 'Find similar', 'Open any item to see others that describe the same thing, each with a percentage match. Someone posting a near-duplicate is nudged to vote on the existing item.',
         '<div class="pg-fb-sim" aria-hidden="true"><p class="pg-fb-sim__src"><span class="pg-fb-id">FB-212</span>Refund approved when it wasn’t</p>'
         '<ul><li><span>Invented returns policy</span><span class="pg-fb-sim__m" style="--m:88%"></span></li>'
         '<li><span>Wrong delivery date</span><span class="pg-fb-sim__m" style="--m:74%"></span></li>'
         '<li><span>Callback nobody could make</span><span class="pg-fb-sim__m" style="--m:66%"></span></li></ul></div>'),
        ('pg-fb-tile--clusters', 'Clusters, drafted by AI and checked by you', 'Generate clusters from your feedback, or build them by hand. Summarize turns a cluster into a short summary and the problem it describes. You decide what gets published.',
         '<ol class="pg-fb-states" aria-hidden="true"><li class="is-done">%sDrafted</li><li class="is-done">%sReviewed</li><li class="is-now">%sPublished by you</li></ol>' % (s('sparkles'), s('check'), s('user'))),
        ('pg-fb-tile--segments', 'Segment activity', 'See which customer segments are most engaged, which need attention, and what each one raises most.',
         '<ul class="pg-fb-seg" aria-hidden="true">'
         '<li><span class="pg-fb-seg__name">Enterprise (200+ agents)</span><span class="pg-fb-seg__bar" style="--w:100%"></span><span class="pg-fb-seg__v">94</span></li>'
         '<li><span class="pg-fb-seg__name">Mid-market</span><span class="pg-fb-seg__bar" style="--w:76%"></span><span class="pg-fb-seg__v">71</span></li>'
         '<li><span class="pg-fb-seg__name">SMB</span><span class="pg-fb-seg__bar" style="--w:45%"></span><span class="pg-fb-seg__v">42</span></li></ul>'),
        ('pg-fb-tile--linked', 'Linked both ways', 'Turn an item or a cluster into an opportunity, epic, feature or story. The Feedback tab on each one lists the items behind it.',
         '<div class="pg-fb-links" aria-hidden="true"><span class="pg-fb-chip">Feedback</span><span class="pg-fb-links__arrow">%s</span>'
         '<span class="pg-fb-chip pg-fb-chip--brand">Opportunity</span><span class="pg-fb-links__arrow">%s</span>'
         '<span class="pg-fb-chip">Epic, feature, story</span></div>' % (s('arrow-left-right') if 'arrow-left-right' in ic else s('arrow-right'), s('arrow-right'))),
    ]
    shot = app_shot(ic)
    cells = ''.join('<li class="pg-fb-tile %s"><div class="pg-fb-tile__visual">%s</div><h3>%s</h3><p>%s</p></li>' % (c, v, e(t), e(p)) for c, t, p, v in tiles)
    return band('fb-bento', head(h2('fb-bento', 'One list, grouped by problem, linked to ', 'every decision', ' it shapes.'),
                                 'Feedback in Shorter Loop sits next to the opportunities and delivery work it informs. Each item shows what it fed, and each opportunity shows the items behind it.')
                + shot + '<ul class="pg-fb-bento">%s</ul>' % cells)


WEB2 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FRESH_ALT = ('The Feedback inbox in the FlowDesk demo: ideas and pain points from customers, each with its votes, who raised it '
             'and when, with the List, Gallery and Clusters views and the segment activity panel.')
SHOT_ALT = ('The Feedback inbox: ideas and issues from customers with votes, linked to the backlog, '
            'with totals for new, unprocessed and linked feedback.')


def app_shot(ic):
    """The real Feedback inbox, captured fresh from the FlowDesk demo in the app (assets/images/app/feedback.webp
    and its -dark twin, for dark mode); else the inbox the copy shipped with."""
    from PIL import Image  # noqa: E402  (the build already uses Pillow for media)
    app = os.path.join(WEB2, 'assets', 'images', 'app')
    if os.path.exists(os.path.join(app, 'feedback.webp')):
        folder, rel, name, alt = app, 'app', 'feedback.webp', FRESH_ALT
    else:
        folder, rel, name, alt = os.path.join(WEB2, 'assets', 'images', 'product'), 'product', 'feedback.webp', SHOT_ALT
    w, h = Image.open(os.path.join(folder, name)).size
    dark = name.replace('.webp', '-dark.webp')
    img = '<img class="pg-app__img%s" src="../../assets/images/' + rel + '/%s" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
    if os.path.exists(os.path.join(folder, dark)):
        pic = (img % (' w2-shot--light', name, e(alt), w, h)) + (img % (' w2-shot--dark', dark, e(alt), w, h))
    else:
        pic = img % ('', name, e(alt), w, h)
    return '<figure class="pg-app pg-fb-shot"><div class="pg-app__frame">%s</div></figure>' % pic


def case(ic):
    return band('fb-case', (
        '<div class="pg-fb-case">%s'
        '<table class="pg-fb-facts"><caption class="sr-only">The Solveo case</caption>'
        '<thead class=\"sr-only\"><tr><th scope="col">Company</th><th scope="col">Customers</th><th scope="col">Feedback items</th><th scope="col">Sources</th></tr></thead>'
        '<tbody><tr><td data-k="Company">B2B customer-support platform</td><td data-k="Customers" class="pg-fb-facts__n">214</td>'
        '<td data-k="Feedback items" class="pg-fb-facts__n">207</td><td data-k="Sources"><span class="pg-fb-facts__src">%s%s<span>Zendesk, Intercom</span></span></td></tr></tbody></table></div>')
        % (head(h2('fb-case', 'From 207 feedback items to the ', 'one problem', ' behind the churn.'),
                'Solveo sells a customer-support platform with AI answers to 214 B2B customers. The board asked the product team why accounts were leaving. The answer was already in the feedback, spread across Zendesk and Intercom and filed under a dozen different requests. Every step below happened in Shorter Loop.'),
           logo('zendesk.webp', '', 'pg-fb-logo pg-fb-logo--sm'), logo('intercom.webp', '', 'pg-fb-logo pg-fb-logo--sm')),
        alt=True, extra=' pg-fb-casehead')


def body(ic):
    return hero(ic) + weight(ic) + noise(ic) + slice_(ic) + chain(ic) + funnel(ic) + bento(ic) + case(ic)


# The walkthrough's five steps, each shown as two captures of the FlowDesk demo product laid over each other: a full
# window at the back, a close crop in front. (back, front, front's pixel size, back alt, front alt, caption)
WALK_SHOTS = [
    ('integrations', 'library-duo-feedback', (1036, 330),
     'Integrations page of the FlowDesk demo product in Shorter Loop, listing the support and feedback tools it connects to',
     'The Feedback page totals in the FlowDesk demo product, with its New, Rising and Top lists',
     'Integrations in the FlowDesk demo product, where support and feedback tools connect, and the Feedback page’s totals with its New, Rising and Top lists.'),
    ('feedback', 'gtm-fb-vote', (1240, 240),
     'Feedback list of the FlowDesk demo product in Shorter Loop, with each item’s votes, status and category',
     'Feedback item ISSUE-1, “Deflection engine quoted the wrong refund policy”, with seven votes',
     'The Feedback list in the FlowDesk demo product, and ISSUE-1: the deflection engine quoted the wrong refund policy, with seven votes.'),
    ('opportunities', 'outcomes-feedback-pair', (1337, 520),
     'Opportunities list of the FlowDesk demo product in Shorter Loop',
     'Two feedback items from different accounts in the FlowDesk demo product, ISSUE-2 and ISSUE-1',
     'Two pain points from different accounts in the FlowDesk demo product, over the opportunities they point to.'),
    ('sage', 'integrity-sage-suggest', (1416, 274),
     'Sage in the FlowDesk demo product, answering from the workspace’s evidence',
     'Sage’s suggestions: statements it found in an objective and a solution of the FlowDesk demo product',
     'Sage in the FlowDesk demo product: an answer built from the workspace’s evidence, and statements it found in an objective and a solution.'),
    ('evidence-data', 'integrity-assume-rows', (1368, 345),
     'Evidence documents of the FlowDesk demo product in Shorter Loop',
     'Two assumptions checked against the evidence: one marked Evidence disagrees, one marked No evidence found',
     'The FlowDesk demo product’s evidence documents, and assumptions checked against them: one marked “Evidence disagrees”, one “No evidence found”.'),
]
WALK_SLOT = re.compile(r'<div class="container"><div class="lb-stacked[^"]*"><div class="lb-slot">(?:<figure\b.*?</figure>)?</div></div></div>', re.S)


def _pair(src, w, h, alt, cls):
    return ('<img class="%s w2-shot--light" src="%s.webp" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
            '<img class="%s w2-shot--dark" src="%s-dark.webp" alt="" width="%d" height="%d" loading="lazy" decoding="async">'
            % (cls, src, e(alt), w, h, cls, src, w, h))


def walk_shots(html):
    """Put a two-capture collage in each walkthrough step, in place of the step's old picture or empty slot."""
    n = [0]

    def sub(m):
        i = n[0]
        n[0] += 1
        if i >= len(WALK_SHOTS):
            return m.group(0)
        back, front, (fw, fh), balt, falt, cap = WALK_SHOTS[i]
        return ('<figure class="pg-walk__duo pg-walk__duo--%d">'
                '<div class="pg-walk__back">%s</div><div class="pg-walk__front">%s</div>'
                '<figcaption class="pg-walk__cap">%s</figcaption></figure>'
                % (i + 1, _pair('../../assets/images/app/' + back, 1440, 900, balt, 'pg-walk__img'),
                   _pair('../../assets/images/app/detail/' + front, fw // 2, fh // 2, falt, 'pg-walk__img'), e(cap, quote=False)))

    i = html.find('pg-walk-section')
    j = html.find('</section>', i)
    if i < 0 or j < 0:
        return html
    return html[:i] + WALK_SLOT.sub(sub, html[i:j]) + html[j:]


def write(web2):
    path = os.path.join(web2, OUT)
    html = open(path, encoding='utf-8').read()
    m = re.search(r'<main\b[^>]*>', html)
    w = re.search(r'<section class="[^"]*\bpg-walk-section\b[^"]*">', html)
    if not m or not w:
        raise SystemExit('feedback.py: <main> or the walkthrough is missing from ' + OUT)
    ic = I.load(os.path.join(os.path.dirname(web2), 'frontend'))
    html = walk_shots(html[:m.end()] + body(ic) + html[w.start():])
    tag = '<script src="../../assets/js/tools/fb-page.js" defer></script>'
    if tag not in html:
        html = re.sub(r'(<script src="\.\./\.\./assets/js/components\.js" defer></script>)', r'\1\n  ' + tag, html, count=1)
    open(path, 'w', encoding='utf-8').write(html)
