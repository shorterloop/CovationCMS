"""The library family, laid out again (2026-12-13): Labs and its three tools, Resources, Guides, White papers, the
Blog, its five topics, its authors.

One family look: a hero with a stage on ruled paper (reading) or graph paper (the tools), editorial rows whose cover
art is overlapped by the screen of the FlowDesk demo product where the idea lives, hairline indexes, true counts.
Each index has its own idea:
- blog: every post beside the place in the product it is about, with its own contents; topics as a count chart.
- categories: the topic explained, its posts or an honest "nothing yet" with what to read meanwhile, and the
  product screen the topic lives in (a window with its magnified detail).
- authors: two bylines that overlap, then who wrote what (a small matrix of true counts).
- author pages: a byline stamped on the latest cover, the articles on a dated line.
- resources: the shelf (the res-filters widget kept), and reading paths that end in the product.
- guides: the handbook as a book with its six chapters to open, then the plan and the review it leads to.
- white papers: the papers as spreads (the wp-filter widget kept), and the 70 percent the hidden factory names.
- labs: four verdicts dealt as cards, each tool with its live specimen.
- strategy prompts: write first, then reveal; the reveal is played by the reader.
- ost-app: a URL in, the shape of the tree out.
- career os: a win log that turns into a case, in the browser, nothing sent.
Words come from the pages (read from the built DOM) or, for the other items a listing shows, from those items' own
pages (the tables below, copied from them). Covers are the pages' own art, re-encoded from the copy's originals
into assets/images/library/. Screens are the FlowDesk demo product (assets/images/app/ and app/detail/library-*).
"""
import os
import re
from html import escape

from .. import dom
from .. import demo
from .. import icons as I

APP = 'assets/images/app/'
DET = 'assets/images/app/detail/'
LIB = 'assets/images/library/'
JS = 'assets/js/pages/library.js'


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _a(s):
    return escape(s, quote=True)


def _frontend():
    here = os.path.dirname(os.path.abspath(__file__))           # web2/tools/w2/redesign
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))), 'frontend')


_IC = None


def s(name):
    global _IC
    if _IC is None:
        _IC = I.load(_frontend())
    return I.svg(_IC, name)


# ------------------------------------------------------------------------------------------------ the catalogue
# Copied from the items' own pages (title as the blog index sets it, the standfirst, the date and read time the post
# shows, its section headings and their anchors).
POSTS = [
    dict(slug='your-business-model-canvas-is-outdated-here-s-how-to-fix-that',
         title='Your Business Model Canvas is outdated. Here’s how to fix that.',
         stand='You built it at its founding. Your customers have changed. Has your canvas caught up with them?',
         cat='continuous-discovery', author='kinshuk-kale', iso='2026-03-30', date='Mar 30, 2026', mins=8,
         cover='post-bmc', w=1280, h=604,
         cover_alt='A paper Business Model Canvas with a pen lying across it: the cover of the post.',
         toc=[('completing-the-canvas-once-is-how-discovery-debt-starts-accumulating', 'Completing the canvas once is how Discovery Debt starts accumulating'),
              ('the-nine-components-are-only-useful-if-they-re-alive', 'The nine components are only useful if they’re alive'),
              ('what-high-performing-product-teams-do-differently', 'What high-performing product teams do differently'),
              ('the-canvas-as-a-continuous-discovery-tool', 'The canvas as a continuous discovery tool'),
              ('three-questions-to-ask-about-your-canvas-today', 'Three questions to ask about your canvas today'),
              ('the-canvas-was-never-meant-to-be-finished', 'The canvas was never meant to be finished')],
         screen='business-model', detail='library-canvas', dw=1600, dh=800, where='Business model',
         box=(1230, 410, 2830, 1210),
         screen_alt='The business model canvas in the FlowDesk demo product: value propositions, customer relationships '
                    'and customer segments, each with its own items.'),
    dict(slug='your-roadmap-isn-t-failing-because-of-prioritization-it-s-a-structural-problem',
         title='Your roadmap isn’t failing because of prioritization. It’s a structural problem.',
         stand='Your last roadmap review looked perfect. So why didn’t the strategy survive the quarter?',
         cat='strategy-prioritization', author='kinshuk-kale', iso='2026-03-10', date='Mar 10, 2026', mins=7,
         cover='post-roadmap', w=1365, h=768,
         cover_alt='A roadmap pinned to a wall with sticky notes, tangled in glowing threads: the cover of the post.',
         toc=[('a-document-disconnected-from-strategy-is-just-a-feature-list-with-dates', 'A document disconnected from strategy is just a feature list with dates'),
              ('high-performing-teams-don-t-plan-better-they-operate-with-a-different-architecture', 'High-performing teams don’t plan better. They operate with a different architecture.'),
              ('if-you-can-t-answer-these-five-questions-the-structure-is-broken', 'If you can’t answer these five questions, the structure is broken'),
              ('the-30-isn-t-a-mystery', 'The 30% isn’t a mystery')],
         screen='roadmap', detail='library-roadmap', dw=1320, dh=1100, where='Roadmap',
         box=(700, 300, 2020, 1400),
         screen_alt='The FlowDesk 2026 roadmap in the demo product: the Now and Next lanes, each holding epics and '
                    'opportunities under its objective.'),
    dict(slug='product-strategy-framework-for-teams-who-want-to-build-with-confidence',
         title='Product strategy framework for teams who want to build with confidence',
         stand='What if the difference between a good product and a great product isn’t what you build, but how you decide what to build?',
         cat='strategy-prioritization', author='dinesh-rawat', iso='2025-12-24', date='Dec 24, 2025', mins=16,
         cover='post-strategy', w=1248, h=702,
         cover_alt='Three people at a board that links strategy, opportunities and solutions: the cover of the post.',
         toc=[('the-problem-with-traditional-product-strategy-approaches', 'The problem with traditional product strategy approaches'),
              ('what-makes-shorter-loop-s-strategy-framework-unique', 'What makes Shorter Loop’s strategy framework unique'),
              ('how-to-create-a-product-strategy-using-shorter-loop', 'How to create a product strategy using Shorter Loop'),
              ('using-shorter-loop-to-align-teams-and-scale-strategy', 'Using Shorter Loop to align teams and scale strategy'),
              ('to-conclude', 'Better decisions, not better ideas'),
              ('key-takeaways', 'Key takeaways')],
         screen='strategy-tree', detail='library-tree', dw=1300, dh=840, where='Strategy builder',
         box=(460, 350, 1760, 1190),
         screen_alt='The strategy builder in the FlowDesk demo product: the objective OBJ-1 branching into two '
                    'opportunities, each with the solution under it and its score.'),
]
POST = {p['slug']: p for p in POSTS}

CATS = [
    dict(slug='continuous-discovery', name='Continuous discovery', art='cat-discovery',
         desc='Discovery shouldn’t stop after kickoff. Practices for feedback, interviews, personas and Opportunity Solution Trees, all the way to decisions.'),
    dict(slug='strategy-prioritization', name='Strategy and prioritization', art='cat-strategy',
         desc='Strategy without prioritization is a wish list. Prioritization without strategy is busy work. Here is how to connect the two.'),
    dict(slug='product-leadership', name='Product leadership', art='cat-leadership',
         desc='Product leadership is a different job from product management. Skills, habits and judgment for PMs who grow into leaders.'),
    dict(slug='industry-perspectives', name='Industry perspectives', art='cat-industry',
         desc='Trends, benchmarks, conference guides and the voices worth following. Read it for context, not a checklist.'),
    dict(slug='shorter-loop', name='Shorter Loop', art='cat-shorterloop',
         desc='Product updates, feature deep-dives, honest comparisons and the thinking behind how we build Shorter Loop.'),
]
CAT = {c['slug']: c for c in CATS}
# each topic's art (the copy's own)
ART = {'continuous-discovery': (1600, 960), 'industry-perspectives': (1132, 768), 'product-leadership': (1132, 768),
       'shorter-loop': (1132, 768), 'strategy-prioritization': (1280, 768)}

AUTHORS = [
    dict(slug='kinshuk-kale', name='Kinshuk Kale', role='Founder, product and strategy', photo='author-kinshuk',
         first='Kinshuk'),
    dict(slug='dinesh-rawat', name='Dinesh Rawat', role='Co-founder, engineering and technology', photo='author-dinesh',
         first='Dinesh'),
]
AUTHOR = {a['slug']: a for a in AUTHORS}

PAPERS = {
    '/white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning': dict(
        cover='wp-sales-led', w=1600, h=900,
        toc=['Executive summary', 'The scale-up trap: How specialization kills the feedback loop',
             'Truth is expensive: The economic cost of deal-driven product',
             'Separating the signal: The three conflicting voices of B2B feedback',
             'Four predictable dysfunctions in a sales-led system',
             'The inevitable trajectory: Consequences of unaddressed dysfunction',
             'Symptoms, not systems: Common fixes that fail',
             'Systemic solutions: Principles for economically rational discovery',
             'Actionable patterns: Tools and tactics for system change',
             'Organizational design: Structuring for discovery capability', 'The CPO as guardian of the future',
             'Discovery frameworks', 'Discussion prompts', 'Bringing it all together']),
    '/white-papers/hidden-factory-internal-tools-failing': dict(
        cover='wp-hidden-factory', w=1280, h=720,
        toc=['Why internal tools fail', 'The captive audience myth', 'The hidden costs', 'From project to product',
             'Internal product-led growth', 'Continuous discovery for internal teams', 'Making the business case',
             'Getting started: From insight to action']),
}
HANDBOOK = dict(
    href='guides/product-leaders-handbook/index.html', cover='guide-handbook', w=596, h=848,
    title='The product leader’s handbook for clarity and action', mins=45,
    desc='A complete system for annual reviews, quarterly planning, and strategic discovery. Battle-tested frameworks, templates, and discussion prompts',
    # the chapters, each with the line the handbook itself gives it ("What this handbook covers")
    chapters=[('1-the-sticky-note-revolution', 'The sticky note revolution',
               'Product leadership isn’t just about having the right information or making the right decisions. '
               'It’s about having a reliable system to capture, connect, and act upon the countless threads that make up our role.'),
              ('2-personal-leadership-review', 'Personal leadership review', 'Examine your growth, impact, and evolution as a leader'),
              ('3-annual-product-review', 'Annual product review', 'Evaluate your product’s performance, impact, and evolution'),
              ('4-planning-rhythms', 'Planning rhythms', 'Connect annual vision to quarterly goals to monthly execution'),
              ('5-discovery-frameworks', 'Discovery frameworks', 'Turn insights into action with proven templates'),
              ('6-discussion-prompts', 'Discussion prompts', 'Facilitate strategic conversations that challenge the status quo')])

PAPER_TITLE = {
    '/white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning':
        ('Sales-led discovery: Solving the economic conflict between closing and learning', 20),
    '/white-papers/hidden-factory-internal-tools-failing': ('The hidden factory: Why your internal tools are failing', 15),
}

# the tools in Labs, as their own pages and the Labs index describe them
TOOLS = [
    ('strategy-prompts', 'Strategy Prompts', 'Real-time strategy sessions, structured for results'),
    ('forecast-wiz', 'Forecast Simulator', 'Monte Carlo revenue and cash forecasting from a node canvas.'),
    ('ost-app', 'Opportunity Tree Generator (OST-App)', 'Turn your landing page into a strategic roadmap'),
    ('career-os', 'Career OS', 'Noom for PM career advancement'),
]


# ------------------------------------------------------------------------------------------------ pieces

def crumb(rel, parents, current):
    a = ''.join('<a href="%s%s">%s</a><span aria-hidden="true">/</span>' % (rel, h, _e(t)) for t, h in parents)
    return ('<nav class="pg-crumb" aria-label="Breadcrumb">%s<span aria-current="page">%s</span></nav>'
            % (a, _e(current)))


def cover(rel, name, alt, w, h, cls='', eager=False):
    return ('<img class="lib-cover %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" %s decoding="async">'
            % (cls, rel, LIB, name, _a(alt), w, h, 'fetchpriority="high"' if eager else 'loading="lazy"'))


def pic(rel, folder, name, alt, w, h, cls='', eager=False):
    """A light capture and its dark twin; the global CSS shows the one for the theme."""
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    img = '<img class="%s %s" src="%s%s%s.webp" alt="%s" width="%d" height="%d" %s decoding="async">'
    return (img % (cls, 'w2-shot--light', rel, folder, name, _a(alt), w, h, load)
            + img % (cls, 'w2-shot--dark', rel, folder, name + '-dark', '', w, h, load))


def window(rel, name, label, alt, cls='', eager=False, inner=''):
    """A full app screen in a plain window frame."""
    return ('<figure class="lib-win %s"><figcaption class="lib-win__bar"><span class="lib-win__dots" aria-hidden="true">'
            '<span></span><span></span><span></span></span>FlowDesk · %s</figcaption><div class="lib-win__frame">%s%s</div></figure>'
            % (cls, _e(label), pic(rel, APP, name, alt, 1440, 900, 'lib-win__img', eager), inner))


def pins(points):
    """Numbered dots over a screen, placed in percent of it; the legend beside it says what each marks."""
    return ''.join('<span class="lib-pin" style="--x:%s%%;--y:%s%%" aria-hidden="true">%d</span>' % (x, y, i)
                   for i, (x, y) in enumerate(points, 1))


def legend(lines, cls=''):
    return ('<ol class="lib-pins %s">%s</ol>'
            % (cls, ''.join('<li><span class="lib-pin lib-pin--key" aria-hidden="true">%d</span><span>%s</span></li>' % (i, _e(t))
                            for i, t in enumerate(lines, 1))))


def shot(rel, name, label, alt, w, h, cls='', points=None, wide=False):
    """A detail crop of the FlowDesk demo product in a plain window, shown at no more than half its pixel width.
    A wide strip scrolls sideways on a phone instead of shrinking past reading."""
    frame = ('<div class="lib-win__frame">%s%s</div>' % (pic(rel, DET, name, alt, w, h, 'lib-win__img'), pins(points or [])))
    if wide:
        frame = ('<div class="lib-scrollx" tabindex="0" role="region" aria-label="%s, scrolls sideways">%s</div>'
                 % (_a('FlowDesk demo product, ' + label), frame))
    return ('<figure class="lib-win lib-shot %s" style="--mw:%dpx"><figcaption class="lib-win__bar"><span class="lib-win__dots" aria-hidden="true">'
            '<span></span><span></span><span></span></span>FlowDesk · %s</figcaption>%s</figure>'
            % (cls, w // 2, _e(label), frame))


def duo(rel, screen, label, alt, detail, dw, dh, box, detail_alt, cls='', points=None):
    """A full window with the region that proves the point marked, and that region magnified over it."""
    x0, y0, x1, y1 = box
    mark = ('--l:%.2f%%;--t:%.2f%%;--w:%.2f%%;--h:%.2f%%'
            % (100 * x0 / 2880, 100 * y0 / 1800, 100 * (x1 - x0) / 2880, 100 * (y1 - y0) / 1800))
    lw = min(62, max(40, 100 * (x1 - x0) / 2880 * .88 * 1.9))
    return ('<div class="lib-duo %s" style="--lw:%.0f%%"><div class="lib-duo__base">%s</div>'
            '<figure class="lib-duo__lens"><div class="lib-duo__glass">%s%s</div>'
            '<figcaption class="lib-duo__cap">%sThe marked part, magnified</figcaption></figure></div>'
            % (cls, lw, window(rel, screen, label, alt, inner='<span class="lib-duo__mark" style="%s" aria-hidden="true"></span>' % mark),
               pic(rel, DET, detail, detail_alt, dw, dh, 'lib-duo__img'), pins(points or []), s('search')))


def pair(rel, p, cls=''):
    """A post's cover with the screen of the product it is about sliding over it."""
    return ('<div class="lib-pair %s">%s<figure class="lib-pair__screen"><figcaption class="lib-win__bar">'
            '<span class="lib-win__dots" aria-hidden="true"><span></span><span></span><span></span></span>FlowDesk · %s</figcaption>'
            '<div class="lib-pair__frame">%s</div></figure></div>'
            % (cls, cover(rel, p['cover'], p['cover_alt'], p['w'], p['h'], 'lib-pair__cover'), _e(p['where']),
               pic(rel, DET, p['detail'], p['screen_alt'], p['dw'], p['dh'], 'lib-pair__img')))


def byline(rel, a, extra=''):
    au = AUTHOR[a]
    return ('<a class="lib-by" href="%sblog/authors/%s/index.html"><img class="lib-by__face" src="%s%s%s.webp" alt="" '
            'width="240" height="240" loading="lazy" decoding="async"><span>%s</span></a>%s'
            % (rel, a, rel, LIB, au['photo'], _e(au['name']), extra))


def entry(rel, p, n=None, hcls='lib-h2', head='h2'):
    """One post as an editorial row: the cover and the product screen, then its words and its contents."""
    href = '%sblog/%s/index.html' % (rel, p['slug'])
    c = CAT[p['cat']]
    toc = ''.join('<li><a href="%s#%s">%s</a></li>' % (href, i, _e(t)) for i, t in p['toc'])
    return (
        '<article class="lib-entry">'
        '<div class="lib-entry__media">%s</div>'
        '<div class="lib-entry__text">'
        '<p class="lib-meta"><a class="lib-tag" href="%sblog/categories/%s/index.html">%s</a>'
        '<time datetime="%s">%s</time><span>%d min read</span></p>'
        '<%s class="%s lib-entry__title"><a href="%s">%s</a></%s>'
        '<p class="lib-entry__stand">%s</p>'
        '<div class="lib-entry__toc"><p class="lib-entry__toc-h">In this post</p><ol>%s</ol></div>'
        '<div class="lib-entry__foot">%s<a class="lib-link" href="%s" target="_blank" rel="noopener">See it in the demo product</a></div>'
        '</div></article>'
        % (pair(rel, p), rel, c['slug'], _e(c['name']), p['iso'], _e(p['date']), p['mins'],
           head, hcls, href, _e(p['title']), head, _e(p['stand']), toc, byline(rel, p['author']),
           _a(demo.url('customer-support'))))


def heads(sec):
    return [_t(h) for h in sec.find_all(tag='h2')] if sec is not None else []


def close_of(main_el):
    c = main_el.find(cls='pg-close')
    if c is not None:
        c.remove()
    return c


def finish(main_el, html, close, extra_cls, js=False, rel='', slots=None):
    """Replace main's children with html; <div data-lib-slot="x"></div> marks where an original node goes back."""
    slots = slots or {}
    for node in slots.values():
        if node is not None:
            node.remove()
    for c in main_el.children:
        c.parent = None
    main_el.children = []
    if js:
        html += '<script src="%s%s" defer></script>' % (rel, JS)
    for n in dom.raw(html):
        main_el.append(n)
    for name, node in slots.items():
        spot = main_el.find(lambda x: x.attrs.get('data-lib-slot') == name)
        if spot is None:
            continue
        if node is None:
            spot.remove()
        else:
            spot.replace_with(node)
    if close is not None:
        main_el.append(close)
    main_el.add_class('lib', extra_cls)
    return True


def build(main_el, page):
    p = page.strip('/')
    if main_el.has_class('lib'):
        return False
    rel = '../' * len([x for x in p.split('/') if x])
    fn = globals().get({
        'blog': 'blog', 'blog/authors': 'authors', 'resources': 'resources', 'guides': 'guides',
        'white-papers': 'white_papers', 'labs': 'labs', 'labs/strategy-prompts': 'prompts',
        'labs/ost-app': 'ost', 'labs/career-os': 'career',
    }.get(p, ''))
    if fn is None and p.startswith('blog/categories/'):
        return category(main_el, p.split('/')[-1], rel)
    if fn is None and p.startswith('blog/authors/'):
        return author(main_el, p.split('/')[-1], rel)
    if fn is None:
        return False
    return fn(main_el, rel)


# ------------------------------------------------------------------------------------------------ the blog

CAT_MORE = {
    # the topic's own longer line (its page description on the copy)
    'continuous-discovery': 'Learn how top teams gather insights, validate ideas, and stay aligned with customer needs to build better products, faster.',
    'strategy-prioritization': 'Build roadmaps connected to outcomes, not opinions. Prioritization frameworks, OKR guides, and strategy templates for evidence-based product teams.',
    'product-leadership': 'Guides on stakeholder management, team building, PM career paths, and the judgment that separates good product leaders from great ones.',
    'industry-perspectives': 'Trends, benchmarks, conference guides, and the voices worth following in product management. This category is less about how-to and more about the landscape.',
    'shorter-loop': 'Product updates, feature announcements, competitor comparisons and everything else you need to evaluate or get more from Shorter Loop.',
}
# what each topic files, in its own words
CAT_COVERS = {
    'continuous-discovery': ['Feedback', 'Interviews', 'Personas', 'Opportunity Solution Trees'],
    'strategy-prioritization': ['Prioritization frameworks', 'OKR guides', 'Strategy templates'],
    'product-leadership': ['Stakeholder management', 'Team building', 'PM career paths', 'Judgment'],
    'industry-perspectives': ['Trends', 'Benchmarks', 'Conference guides', 'The voices worth following'],
    'shorter-loop': ['Product updates', 'Feature deep-dives', 'Honest comparisons', 'How we build Shorter Loop'],
}
# the screen of the demo product each topic lives in (none for the landscape)
CAT_SCREEN = {
    'continuous-discovery': ('feedback', 'Feedback', 'library-duo-feedback', 1036, 330, (160, 230, 1196, 560),
                             'The Feedback page in the FlowDesk demo product: six feedback items, their totals, and each item '
                             'with its type, who raised it and its comments.',
                             'The top of the Feedback page: six feedback items in total, all six unprocessed, and the tabs that sort them.',
                             'Feedback, interviews and documents land in one place, each item with its type and who raised it.',
                             'capabilities/feedback/index.html', 'How feedback works in Shorter Loop'),
    'strategy-prioritization': ('strategy-tree', 'Strategy builder', 'library-duo-tree', 830, 820, (470, 360, 1300, 1180),
                                'The strategy builder in the FlowDesk demo product: objectives branching into opportunities, '
                                'solutions and experiments.',
                                'One branch of the tree: the objective OBJ-1, the opportunity OPP-1 with its score of 280, and the '
                                'solution SOL-1 under it with its RICE score of 60.',
                                'Objectives, opportunities, solutions and experiments on one tree, each scored where it sits.',
                                'capabilities/strategize/index.html', 'How strategy works in Shorter Loop'),
    'product-leadership': ('roadmap', 'Roadmap', 'library-duo-roadmap', 1320, 560, (700, 300, 2020, 860),
                           'The FlowDesk 2026 roadmap in the demo product: Now, Next and Later lanes by objective, holding '
                           'opportunities and epics.',
                           'The Now and Next lanes of the first objective: the epic EP-1 now, the opportunity OPP-4 and the epic EP-5 next.',
                           'A roadmap by objective, Now, Next and Later, with every item tied to the opportunity or epic behind it.',
                           'solutions/product-leaders/index.html', 'Shorter Loop for product leaders'),
    'shorter-loop': ('dashboard', 'Home', 'library-duo-kpi', 840, 520, (220, 1280, 1060, 1800),
                     'The home page of the FlowDesk demo product: the seven-step strategy spine, a Feedback card and KPI '
                     'widgets such as the AI deflection rate of 33 percent against a target of 45.',
                     'The KPI widget AI deflection rate: 33 percent, up 2 on the previous period, against a target of 45, '
                     'with its trend from July to December.',
                     'The product, from the home page down: the strategy spine from Strategy to Deliver, then the numbers the team watches.',
                     'capabilities/index.html', 'Every capability'),
}
# what to read while a topic is empty: pages that exist, in their own words
CAT_MEANWHILE = {
    'product-leadership': [
        ('guides/product-leaders-handbook/index.html', 'Guide', 'The product leader’s handbook for clarity and action',
         'A complete system for annual reviews, quarterly planning, and strategic discovery.', 'guide-handbook', 596, 848),
        ('solutions/product-leaders/index.html', 'Solution', 'Shorter Loop for product leaders', 'See Shorter Loop for product leaders.', 'app:roadmap', 0, 0),
        ('white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning/index.html', 'White paper',
         'Sales-led discovery: Solving the economic conflict between closing and learning',
         'Its last chapters: organizational design, and the CPO as guardian of the future.', 'wp-sales-led', 1600, 900)],
    'industry-perspectives': [
        ('product-integrity-high-performing-organizations/index.html', 'Article', 'Product integrity in strong product organizations',
         'Published practices from Intercom, Amazon, GitLab, and Linear that map to parts of Product Integrity.', None, 0, 0),
        ('white-papers/hidden-factory-internal-tools-failing/index.html', 'White paper', 'The hidden factory: Why your internal tools are failing',
         'Why 70% of internal software fails to achieve adoption, and how treating employees as customers transforms outcomes.',
         'wp-hidden-factory', 1280, 720),
        ('product-decision-failure-modes/index.html', 'Article', 'Product decision failure modes',
         'Recurring ways decisions go wrong, and how to check.', None, 0, 0)],
    'shorter-loop': [
        ('compare/index.html', 'Comparison', 'How tools compare', 'Productboard, Aha!, Jira Product Discovery and more.', None, 0, 0),
        ('claude-shorter-loop-alternative/index.html', 'Comparison', 'Why not just use Claude?',
         'When an AI assistant is enough, and when it is not.', None, 0, 0),
        ('shorter-loop-alternatives/index.html', 'Comparison', 'Ask an AI to compare us', 'What it says, good or bad.', None, 0, 0)],
}


def _count(slug):
    return len([p for p in POSTS if p['cat'] == slug])


def _posts_word(n):
    return 'Nothing filed yet' if n == 0 else ('1 post' if n == 1 else '%d posts' % n)


def _topic_nav(rel, current=None):
    items = ['<li><a class="lib-topic%s" href="%sblog/index.html"%s>All posts<span>%d</span></a></li>'
             % (' is-on' if current is None else '', rel, ' aria-current="page"' if current is None else '', len(POSTS))]
    for c in CATS:
        on = c['slug'] == current
        items.append('<li><a class="lib-topic%s" href="%sblog/categories/%s/index.html"%s>%s<span>%d</span></a></li>'
                     % (' is-on' if on else '', rel, c['slug'], ' aria-current="page"' if on else '', _e(c['name']), _count(c['slug'])))
    return '<nav class="lib-topics" aria-label="Blog topics"><ul>%s</ul></nav>' % ''.join(items)


def _latest(rel, p, label='Latest post', head='h2'):
    href = '%sblog/%s/index.html' % (rel, p['slug'])
    return ('<article class="lib-latest"><a class="lib-latest__img" href="%s" tabindex="-1" aria-hidden="true">%s</a>'
            '<div class="lib-latest__body"><p class="lib-meta"><span class="lib-tag lib-tag--brand">%s</span>'
            '<time datetime="%s">%s</time><span>%d min read</span></p>'
            '<%s class="lib-h3 lib-latest__title"><a href="%s">%s</a></%s><p class="lib-latest__stand">%s</p>%s</div></article>'
            % (href, cover(rel, p['cover'], p['cover_alt'], p['w'], p['h'], 'lib-latest__cover', eager=True), _e(label),
               p['iso'], _e(p['date']), p['mins'], head, href, _e(p['title']), head, _e(p['stand']), byline(rel, p['author'])))


def blog(main_el, rel):
    hero = main_el.find(cls='blog-hero')
    if hero is None:
        return False
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='blog-hero__subtitle'))
    form = hero.find(tag='form')
    close = close_of(main_el)
    posts = sorted(POSTS, key=lambda p: p['iso'], reverse=True)
    mx = max(_count(c['slug']) for c in CATS) or 1
    H = []
    H.append(
        '<section class="lib-hero lib-hero--ruled" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<div class="lib-hero__form"><div data-lib-slot="form"></div></div>'
        '<ul class="lib-facts"><li><strong>%d</strong> posts</li><li><strong>%d</strong> authors</li><li><strong>%d</strong> topics</li></ul></div>'
        '<div class="lib-hero__stage">%s</div></div></section>'
        % (crumb(rel, [('Resources', 'resources/index.html')], 'Blog'), _e(h1), _e(lede),
           len(POSTS), len(AUTHORS), len(CATS), _latest(rel, posts[0])))
    H.append(
        '<section class="lib-band" aria-labelledby="lib-all"><div class="lib-wrap">'
        '<div class="lib-head"><h2 id="lib-all" class="lib-h2">Every post, beside the screen it is about</h2>'
        '<p class="lib-lede">Each post is about a decision product teams make. Each one sits beside the place that decision '
        'lives in Shorter Loop, shown in the FlowDesk demo product.</p></div>%s'
        '<div class="lib-entries">%s</div></div></section>'
        % (_topic_nav(rel), ''.join(entry(rel, p) for p in posts)))
    rows = []
    for c in CATS:
        n = _count(c['slug'])
        w, h = ART[c['slug']]
        rows.append(
            '<li class="lib-shelf__row"><img class="lib-shelf__art" src="%s%s%s.webp" alt="" width="%d" height="%d" loading="lazy" decoding="async">'
            '<div class="lib-shelf__text"><h3 class="lib-h3"><a href="%sblog/categories/%s/index.html">%s</a></h3><p>%s</p></div>'
            '<div class="lib-shelf__count%s"><span class="lib-bar"><span style="--v:%d%%"></span></span><span>%s</span></div></li>'
            % (rel, LIB, c['art'], w, h, rel, c['slug'], _e(c['name']), _e(c['desc']), ' is-empty' if n == 0 else '',
               round(100 * n / mx), _posts_word(n)))
    H.append(
        '<section class="lib-band lib-band--alt" id="lib-topics" aria-labelledby="lib-topics-h"><div class="lib-wrap">'
        '<div class="lib-head"><h2 id="lib-topics-h" class="lib-h2">Five topics, and what is filed under each</h2>'
        '<p class="lib-lede">The counts are the posts published so far. Two topics hold them all; three are still empty, '
        'and say so.</p></div><ul class="lib-shelf">%s</ul></div></section>' % ''.join(rows))
    people = []
    for a in AUTHORS:
        mine = [p for p in POSTS if p['author'] == a['slug']]
        people.append(
            '<li class="lib-person"><img class="lib-person__face" src="%s%s%s.webp" alt="%s" width="240" height="240" loading="lazy" decoding="async">'
            '<div><h3 class="lib-h3"><a href="%sblog/authors/%s/index.html">%s</a></h3><p>%s</p>'
            '<p class="lib-person__n">%s</p></div></li>'
            % (rel, LIB, a['photo'], _a(a['name']), rel, a['slug'], _e(a['name']), _e(a['role']),
               '1 article' if len(mine) == 1 else '%d articles' % len(mine)))
    H.append(
        '<section class="lib-band" aria-labelledby="lib-who"><div class="lib-wrap lib-who">'
        '<div><h2 id="lib-who" class="lib-h2">Written by the people who build Shorter Loop</h2>'
        '<p class="lib-lede">Every post carries a byline.</p>'
        '<p class="lib-more"><a class="lib-link" href="%sblog/authors/index.html">All authors</a></p></div>'
        '<ul class="lib-people">%s</ul></div></section>' % (rel, ''.join(people)))
    return finish(main_el, ''.join(H), close, 'lib--blog', slots={'form': form})


def category(main_el, slug, rel):
    head = main_el.find(cls='blog-cat-header')
    c = CAT.get(slug)
    if head is None or c is None:
        return False
    name = _t(head.find(tag='h1'))
    desc = _t(head.find(cls='blog-cat-description'))
    empty = main_el.find(cls='blog-cat-empty')
    ep = empty.find(tag='p') if empty is not None else None
    empty_line = ep.inner_html().strip() if ep is not None else 'Nothing is filed under this topic yet.'
    close = close_of(main_el)
    posts = sorted([p for p in POSTS if p['cat'] == slug], key=lambda p: p['iso'], reverse=True)
    n = len(posts)
    w, h = ART[slug]
    covers = ''.join('<li>%s</li>' % _e(x) for x in CAT_COVERS.get(slug, []))
    H = []
    H.append(
        '<section class="lib-hero lib-hero--topic" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<p class="lib-hero__body">%s</p>'
        '<ul class="lib-facts"><li><strong>%d</strong>%s</li>%s</ul></div>'
        '<figure class="lib-hero__stage lib-art"><img class="lib-art__img" src="%s%s%s.webp" alt="" width="%d" height="%d" fetchpriority="high" decoding="async">'
        '<figcaption class="lib-art__plate"><span>Topic</span><strong>%s</strong><span>%s</span></figcaption></figure>'
        '</div></section>'
        % (crumb(rel, [('Blog', 'blog/index.html'), ('Categories', 'blog/index.html#lib-topics')], name), _e(name), _e(desc),
           _e(CAT_MORE.get(slug, '')), n, ' posts so far' if n == 0 else (' post' if n == 1 else ' posts'),
           ('<li>Newest <strong>%s</strong></li>' % _e(posts[0]['date'])) if posts else '',
           rel, LIB, c['art'], w, h, _e(name), _e(_posts_word(n))))
    if posts:
        body = '<div class="lib-entries">%s</div>' % ''.join(entry(rel, p) for p in posts)
        title = 'The posts' if n > 1 else 'The post'
        intro = 'Newest first, each beside the screen of the product it is about.' if n > 1 else 'Beside the screen of the product it is about.'
    else:
        reads = []
        for href, kind, t, line, img, iw, ih in CAT_MEANWHILE.get(slug, []):
            if img and img.startswith('app:'):
                art = pic(rel, APP, img[4:], '', 1440, 900, 'lib-read__img lib-read__img--app')
            elif img:
                art = ('<img class="lib-read__img" src="%s%s%s.webp" alt="" width="%d" height="%d" loading="lazy" decoding="async">'
                       % (rel, LIB, img, iw, ih))
            else:
                art = '<span class="lib-read__icon" aria-hidden="true">%s</span>' % s('scale' if kind == 'Comparison' else 'book-open')
            reads.append('<li><a class="lib-read" href="%s%s">%s<span class="lib-read__text"><span class="lib-read__kind">%s</span>'
                         '<span class="lib-read__title">%s</span><span class="lib-read__line">%s</span></span></a></li>'
                         % (rel, href, art, _e(kind), _e(t), _e(line)))
        body = ('<div class="lib-empty"><p class="lib-empty__line">%s<span>%s</span></p><p class="lib-empty__sub">Until the first post here, '
                'these cover the same ground:</p><ul class="lib-reads">%s</ul></div>' % (s('inbox'), empty_line, ''.join(reads)))
        title = 'Nothing here yet, and what to read meanwhile'
        intro = 'The first post on this topic has not been published yet.'
    H.append(
        '<section class="lib-band" aria-labelledby="lib-posts"><div class="lib-wrap">%s'
        '<div class="lib-split lib-split--topic"><div class="lib-head"><h2 id="lib-posts" class="lib-h2">%s</h2><p class="lib-lede">%s</p></div>'
        '<div class="lib-covers"><p class="lib-covers__h">What this topic files</p><ul>%s</ul></div></div>%s</div></section>'
        % (_topic_nav(rel, slug), _e(title), _e(intro), covers, body))
    sc = CAT_SCREEN.get(slug)
    if sc:
        screen, label, det, dw, dh, box, alt, dalt, line, link, link_t = sc
        H.append(
            '<section class="lib-band lib-band--alt" aria-labelledby="lib-prod"><div class="lib-wrap lib-split lib-split--prod">'
            '<div><h2 id="lib-prod" class="lib-h2">Where this topic lives in the product</h2><p class="lib-lede">%s</p>'
            '<p class="lib-more"><a class="lib-link" href="%s%s">%s</a>'
            '<a class="lib-link" href="%s" target="_blank" rel="noopener">Open the FlowDesk demo product</a></p></div>%s</div></section>'
            % (_e(line), rel, link, _e(link_t), _a(demo.url('customer-support')),
               duo(rel, screen, label, alt, det, dw, dh, box, dalt)))
    return finish(main_el, ''.join(H), close, 'lib--topic')


def authors(main_el, rel):
    hero = main_el.find(cls='page-hero')
    if hero is None:
        return False
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='page-hero__lead'))
    bios = {}
    for card in main_el.find_all(cls='blog-authors-card'):
        bios[_t(card.find(cls='blog-authors-card-name'))] = _t(card.find(cls='blog-authors-card-role'))
    close = close_of(main_el)
    faces = ''.join('<figure class="lib-duet__face lib-duet__face--%d"><img src="%s%s%s.webp" alt="%s" width="240" height="240" '
                    'fetchpriority="high" decoding="async"><figcaption>%s</figcaption></figure>'
                    % (i, rel, LIB, a['photo'], _a(a['name']), _e(a['name'])) for i, a in enumerate(AUTHORS))
    H = []
    H.append(
        '<section class="lib-hero lib-hero--ruled" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<ul class="lib-facts"><li><strong>%d</strong> authors</li><li><strong>%d</strong> posts</li></ul></div>'
        '<div class="lib-hero__stage"><div class="lib-duet">%s</div></div></div></section>'
        % (crumb(rel, [('Blog', 'blog/index.html')], 'Authors'), _e(h1), _e(lede), len(AUTHORS), len(POSTS), faces))
    sheets = []
    for a in AUTHORS:
        mine = sorted([p for p in POSTS if p['author'] == a['slug']], key=lambda p: p['iso'], reverse=True)
        lst = ''.join('<li><a class="lib-mini" href="%sblog/%s/index.html">%s<span><span class="lib-mini__title">%s</span>'
                      '<span class="lib-mini__meta">%s · %d min read</span></span></a></li>'
                      % (rel, p['slug'], cover(rel, p['cover'], '', p['w'], p['h'], 'lib-mini__img'), _e(p['title']), _e(p['date']), p['mins'])
                      for p in mine)
        sheets.append(
            '<article class="lib-sheet"><img class="lib-sheet__face" src="%s%s%s.webp" alt="%s" width="240" height="240" loading="lazy" decoding="async">'
            '<div class="lib-sheet__text"><h2 class="lib-h2"><a href="%sblog/authors/%s/index.html">%s</a></h2><p class="lib-sheet__role">%s</p>'
            '<p class="lib-sheet__bio">%s</p></div><div class="lib-sheet__posts"><p class="lib-covers__h">%s</p><ul>%s</ul></div></article>'
            % (rel, LIB, a['photo'], _a(a['name']), rel, a['slug'], _e(a['name']), _e(a['role']), _e(bios.get(a['name'], '')),
               '1 article' if len(mine) == 1 else '%d articles' % len(mine), lst))
    H.append('<section class="lib-band" aria-label="The authors"><div class="lib-wrap lib-sheets">%s</div></section>' % ''.join(sheets))
    # who wrote what: true counts, authors by topic
    head = ''.join('<th scope="col">%s</th>' % _e(c['name']) for c in CATS)
    body = ''
    for a in AUTHORS:
        cells = ''
        for c in CATS:
            k = len([p for p in POSTS if p['author'] == a['slug'] and p['cat'] == c['slug']])
            cells += ('<td class="%s"><span class="lib-dot%s" aria-hidden="true"></span><span>%s</span></td>'
                      % ('is-on' if k else '', ' is-on' if k else '', k if k else '<span class="sr-only">0</span>'))
        body += '<tr><th scope="row">%s</th>%s</tr>' % (_e(a['name']), cells)
    H.append(
        '<section class="lib-band lib-band--alt" aria-labelledby="lib-matrix"><div class="lib-wrap">'
        '<div class="lib-head"><h2 id="lib-matrix" class="lib-h2">Who has written about what</h2>'
        '<p class="lib-lede">Posts by author and topic, as published so far. Three topics wait for their first post.</p></div>'
        '<div class="lib-matrix-wrap"><table class="lib-matrix"><thead><tr><td></td>%s</tr></thead><tbody>%s</tbody></table></div>'
        '%s</div></section>' % (head, body, _topic_nav(rel, '')))
    return finish(main_el, ''.join(H), close, 'lib--authors')


def _split_and(t):
    return [x.strip() for x in re.split(r',\s*(?:and\s+)?|\s+and\s+', t) if x.strip()]


def _profile(paras):
    """The facts an author's own about text states, set out beside it: years and field, the stack, what they look after.
    Read from the paragraphs themselves; nothing is shown when they do not say it in these words."""
    text = ' '.join(paras)
    yrs = re.search(r'more than (\d+) years of ([a-z ]+?) in (\w+): (.+?) on the server, (.+?) in the browser', text)
    care = re.search(r'looks after ([^.]+)\.', text)
    if not yrs and not care:
        return ''
    out = '<dl class="lib-profile">'
    if yrs:
        n, field, lang, server, browser = yrs.groups()
        out += ('<div class="lib-profile__fig"><dt>%s</dt><dd><span class="lib-profile__n">%s+</span> years</dd></div>'
                % (_e(field[:1].upper() + field[1:]), _e(n)))
        stack = [lang] + _split_and(server) + _split_and(browser)
        out += ('<div><dt>Stack</dt><dd><ul class="lib-names lib-names--chips">%s</ul></dd></div>'
                % ''.join('<li>%s</li>' % _e(t) for t in stack))
    if care:
        items = _split_and(care.group(1))
        out += ('<div><dt>Looks after</dt><dd><ul class="lib-profile__list">%s</ul></dd></div>'
                % ''.join('<li>%s</li>' % _e(t[:1].upper() + t[1:]) for t in items))
    return out + '</dl>'


def author(main_el, slug, rel):
    a = AUTHOR.get(slug)
    box = main_el.find(cls='pg-author')
    if a is None or box is None:
        return False
    name = _t(box.find(tag='h1'))
    role = _t(box.find(cls='pg-author__role'))
    facts = [(_t(d.find(tag='dt')), _t(d.find(tag='dd'))) for d in box.find(cls='pg-author__facts').find_all(tag='div')]
    worked = box.find(cls='pg-author__worked')
    worked_l = _t(worked.find(cls='pg-author__label')) if worked is not None else ''
    worked_t = [_t(li) for li in worked.find_all(tag='li')] if worked is not None else []
    social = box.find(cls='blog-author-social')
    main = box.find(cls='pg-author__main')
    lede = _t(main.find(cls='pg-author__lede'))
    paras = [_t(p) for p in main.children if not p.is_text and p.tag == 'p' and not p.has_class('pg-author__lede')]
    hs = [_t(h) for h in main.find_all(tag='h2')]
    close = close_of(main_el)
    mine = sorted([p for p in POSTS if p['author'] == slug], key=lambda p: p['iso'], reverse=True)
    latest = mine[0]
    topics = []
    for c in CATS:
        k = len([p for p in mine if p['cat'] == c['slug']])
        if k:
            topics.append('<li><a class="lib-topic" href="%sblog/categories/%s/index.html">%s<span>%d</span></a></li>'
                          % (rel, c['slug'], _e(c['name']), k))
    dl = ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(k), _e(v)) for k, v in facts)
    H = []
    H.append(
        '<section class="lib-hero lib-hero--ruled" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<div class="lib-bio"><img class="lib-bio__face" src="%s%s%s.webp" alt="%s" width="240" height="240" fetchpriority="high" decoding="async">'
        '<div><h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-bio__role">%s</p></div></div>'
        '<p class="lib-hero__lede">%s</p><dl class="lib-dl">%s</dl><div class="lib-social" data-lib-slot="social"></div></div>'
        '<div class="lib-hero__stage"><figure class="lib-stamp"><a href="%sblog/%s/index.html" tabindex="-1" aria-hidden="true">%s</a>'
        '<img class="lib-stamp__face" src="%s%s%s.webp" alt="" width="240" height="240" decoding="async">'
        '<figcaption><span class="lib-meta"><span class="lib-tag lib-tag--brand">Latest by %s</span><time datetime="%s">%s</time></span>'
        '<a class="lib-stamp__title" href="%sblog/%s/index.html">%s</a></figcaption></figure></div></div></section>'
        % (crumb(rel, [('Blog', 'blog/index.html'), ('Authors', 'blog/authors/index.html')], name),
           rel, LIB, a['photo'], _a(name), _e(name), _e(role), _e(lede), dl,
           rel, latest['slug'], cover(rel, latest['cover'], '', latest['w'], latest['h'], 'lib-stamp__cover', eager=True),
           rel, LIB, a['photo'], _e(a['first']), latest['iso'], _e(latest['date']), rel, latest['slug'], _e(latest['title'])))
    tags = ''.join('<li>%s</li>' % _e(t) for t in worked_t)
    H.append(
        '<section class="lib-band" aria-labelledby="lib-about"><div class="lib-wrap lib-split lib-split--about">'
        '<div><h2 id="lib-about" class="lib-h2">About %s</h2>%s</div>'
        '<div class="lib-aside">%s%s<p class="lib-covers__h">%s</p><ul class="lib-topics lib-topics--inline">%s</ul></div></div></section>'
        % (_e(a['first']), ''.join('<p class="lib-body">%s</p>' % _e(p) for p in paras), _profile(paras),
           ('<p class="lib-covers__h">%s</p><ul class="lib-names">%s</ul>' % (_e(worked_l), tags)) if tags else '',
           _e(hs[0] if hs else 'Writes about'), ''.join(topics)))
    H.append(
        '<section class="lib-band lib-band--alt" aria-labelledby="lib-arts"><div class="lib-wrap">'
        '<div class="lib-head"><h2 id="lib-arts" class="lib-h2">%s</h2><p class="lib-lede">Newest first, each beside the '
        'screen of the product it is about.</p></div><div class="lib-entries">%s</div></div></section>'
        % (_e(hs[1] if len(hs) > 1 else 'Articles'), ''.join(entry(rel, p) for p in mine)))
    return finish(main_el, ''.join(H), close, 'lib--author', slots={'social': social})


# ------------------------------------------------------------------------------------------------ resources, guides, papers

def _key(href):
    """'../white-papers/x/index.html' -> '/white-papers/x'"""
    h = re.sub(r'^(\.\./)+', '/', href.split('#')[0])
    return re.sub(r'/index\.html$', '', h)


def _item_cover(href):
    k = _key(href)
    if k in PAPERS:
        p = PAPERS[k]
        return p['cover'], p['w'], p['h'], p['toc']
    if k == '/guides/product-leaders-handbook':
        return HANDBOOK['cover'], HANDBOOK['w'], HANDBOOK['h'], [t for _i, t, _l in HANDBOOK['chapters']]
    return None, 0, 0, []


def _inside(toc):
    if not toc:
        return ''
    return ('<span class="lib-inside"><span class="lib-inside__n">%d sections</span><span class="lib-inside__from">From “%s” to “%s”</span></span>'
            % (len(toc), _e(toc[0]), _e(toc[-1])))


def _shelf_stage(rel, mins):
    hb = HANDBOOK
    sl = PAPERS['/white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning']
    hf = PAPERS['/white-papers/hidden-factory-internal-tools-failing']
    return ('<div class="lib-stack"><a class="lib-stack__b lib-stack__b--1" href="%swhite-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning/index.html">%s</a>'
            '<a class="lib-stack__b lib-stack__b--2" href="%swhite-papers/hidden-factory-internal-tools-failing/index.html">%s</a>'
            '<a class="lib-stack__b lib-stack__b--3" href="%s%s">%s</a></div>'
            '<p class="lib-stack__plate"><strong>%d</strong> minutes of reading across the three</p>'
            % (rel, cover(rel, sl['cover'], 'Sales-led discovery: the white paper’s cover, a balance between two quarters’ revenue.', sl['w'], sl['h'], eager=True),
               rel, cover(rel, hf['cover'], 'The hidden factory: the white paper’s cover, a worker dragging a chained adoption sign through a factory floor.', hf['w'], hf['h'], eager=True),
               rel, hb['href'], cover(rel, hb['cover'], 'The product leader’s handbook: the guide’s cover.', hb['w'], hb['h'], eager=True), mins))


PATHS = [
    ('Plan the year', 'For annual reviews and quarterly planning: the system first, then the framework, then a session with the team.',
     [('guides/product-leaders-handbook/index.html', 'Guide', 'The product leader’s handbook for clarity and action', 45),
      ('blog/product-strategy-framework-for-teams-who-want-to-build-with-confidence/index.html', 'Blog post',
       'Product strategy framework for teams who want to build with confidence', 16),
      ('labs/strategy-prompts/index.html', 'Free tool', 'Strategy Prompts: everyone writes before anyone speaks', 0)],
     ('library-duo-tree', 830, 820, 'Strategy builder', 'The strategy builder in the FlowDesk demo product: the objective OBJ-1, '
      'the opportunity OPP-1 and the solution SOL-1 under it, each with its score.')),
    ('When sales sets the roadmap', 'For B2B teams whose roadmap is shaped by deals: the economics, the structure, then the fix.',
     [('white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning/index.html', 'White paper',
       'Sales-led discovery: Solving the economic conflict between closing and learning', 20),
      ('blog/your-roadmap-isn-t-failing-because-of-prioritization-it-s-a-structural-problem/index.html', 'Blog post',
       'Your roadmap isn’t failing because of prioritization. It’s a structural problem.', 7),
      ('solutions/sales-led/index.html', 'Solution', 'Shorter Loop for sales-led teams', 0)],
     ('library-roadmap', 1320, 1100, 'Roadmap', 'The FlowDesk 2026 roadmap in the demo product: the Now and Next lanes, '
      'each holding epics and opportunities under its objective.')),
    ('Keep discovery going', 'For teams whose research stopped after kickoff, internal tools teams included.',
     [('blog/your-business-model-canvas-is-outdated-here-s-how-to-fix-that/index.html', 'Blog post',
       'Your Business Model Canvas is outdated. Here’s how to fix that.', 8),
      ('white-papers/hidden-factory-internal-tools-failing/index.html', 'White paper',
       'The hidden factory: Why your internal tools are failing', 15),
      ('capabilities/discover/index.html', 'Product', 'Discover: research that knows which decisions rest on it', 0)],
     ('library-duo-feedback', 1036, 330, 'Feedback', 'The top of the Feedback page in the FlowDesk demo product: six '
      'feedback items, all unprocessed, and the tabs that sort them.')),
]


STEP_SHOT = {'solutions/sales-led/index.html': (APP, 'opportunities'),
             'capabilities/discover/index.html': ('assets/images/product/', 'discover-library')}
# Strategy Prompts' reveal as the Labs page draws it: seven answers on one line, one far from the rest
SPREAD = [8, 14, 19, 52, 81, 88, 93]


def _track(hot=True, ends=None):
    dots = ''.join('<span class="lib-track__dot%s" style="--x:%d%%;--i:%d"></span>' % (' is-hot' if hot and x == 81 else '', x, i)
                   for i, x in enumerate(SPREAD))
    e = ('<span class="lib-track__ends"><span>%s</span><span>%s</span></span>' % (_e(ends[0]), _e(ends[1]))) if ends else ''
    return '<span class="lib-track"><span class="lib-track__line"></span>%s</span>%s' % (dots, e)


def _paths(rel):
    tabs, panels = [], []
    for i, (name, why, steps, prod) in enumerate(PATHS, 1):
        mins = sum(m for *_x, m in steps)
        tabs.append('<button type="button" role="tab" id="lib-path-%d" aria-controls="lib-pathp-%d" aria-selected="%s" tabindex="%d" class="lib-paths__tab">'
                    '<span class="lib-paths__name">%s</span><span class="lib-paths__mins">%d min of reading, then the product</span></button>'
                    % (i, i, 'true' if i == 1 else 'false', 0 if i == 1 else -1, _e(name), mins))
        st = []
        for k, (href, kind, title, m) in enumerate(steps, 1):
            c, cw, ch, _toc = _item_cover(href)
            if c is None:
                slug = _key(href).split('/')[-1]
                c, cw, ch = (POST[slug]['cover'], POST[slug]['w'], POST[slug]['h']) if slug in POST else (None, 0, 0)
            if c:
                art = cover(rel, c, '', cw, ch, 'lib-step__img')
            elif kind == 'Free tool':
                art = '<span class="lib-step__spec" aria-hidden="true">%s</span>' % _track()
            elif href in STEP_SHOT:
                folder, name = STEP_SHOT[href]
                art = '<span class="lib-step__shot">%s</span>' % pic(rel, folder, name, '', 1600, 1000, 'lib-step__img')
            else:
                art = '<span class="lib-step__icon" aria-hidden="true">%s</span>' % s('layers')
            st.append('<li class="lib-step"><span class="lib-step__n" aria-hidden="true">%d</span><a class="lib-step__card" href="%s%s">%s'
                      '<span class="lib-step__kind">%s%s</span><span class="lib-step__title">%s</span></a></li>'
                      % (k, rel, href, art, _e(kind), (' · %d min' % m) if m else '', _e(title)))
        det, dw, dh, where, alt = prod
        st.append('<li class="lib-step lib-step--prod"><span class="lib-step__n" aria-hidden="true">%s</span>'
                  '<a class="lib-step__card" href="%s" target="_blank" rel="noopener"><span class="lib-step__shot">%s</span>'
                  '<span class="lib-step__kind">In the product</span><span class="lib-step__title">%s, in the FlowDesk demo</span></a></li>'
                  % (s('arrow-right'), _a(demo.url('customer-support')), pic(rel, DET, det, alt, dw, dh, 'lib-step__img'), _e(where)))
        panels.append('<div role="tabpanel" id="lib-pathp-%d" aria-labelledby="lib-path-%d" class="lib-paths__panel"%s>'
                      '<p class="lib-paths__why">%s</p><ol class="lib-steps">%s</ol></div>'
                      % (i, i, '' if i == 1 else ' hidden', _e(why), ''.join(st)))
    return ('<div class="lib-paths" data-w2-tabs data-tab="1"><div class="lib-paths__tabs" role="tablist" aria-label="Reading paths">%s</div>%s</div>'
            % (''.join(tabs), ''.join(panels)))


def resources(main_el, rel):
    hero = main_el.find(cls='res-hero')
    grid_sec = main_el.find(cls='res-grid-section')
    if hero is None or grid_sec is None:
        return False
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='res-hero__subtitle'))
    filters = grid_sec.find(cls='res-filters')
    count = grid_sec.find(cls='res-results-count')
    grid = grid_sec.find(cls='res-grid')
    mins = 0
    for card in grid.find_all(cls='res-card'):
        c, cw, ch, toc = _item_cover(card.attrs.get('href', ''))
        img = card.find(tag='img')
        if c and img is not None:
            img.attrs.update({'src': '%s%s%s.webp' % (rel, LIB, c), 'width': str(cw), 'height': str(ch), 'loading': 'lazy', 'decoding': 'async'})
            for k in ('style', 'srcset', 'sizes'):
                img.attrs.pop(k, None)
        body = card.find(cls='res-card__content')
        if body is not None and toc:
            body.append(dom.raw(_inside(toc))[0])
        m = re.search(r'(\d+)\s*min', _t(card.find(cls='res-card__meta')))
        mins += int(m.group(1)) if m else 0
    n_wp = len([c for c in grid.find_all(cls='res-card') if c.attrs.get('data-type') == 'whitePaper'])
    n_g = len([c for c in grid.find_all(cls='res-card') if c.attrs.get('data-type') == 'guide'])
    more = main_el.find(cls='pg-more')
    groups = []
    if more is not None:
        mh2 = _t(more.find(tag='h2'))
        mp = _t(more.find(cls='pg-head').find(tag='p')) if more.find(cls='pg-head') is not None else ''
        for g in more.find_all(cls='pg-more__group'):
            items = ''.join('<li><a href="%s"><span class="lib-index__name">%s</span><span class="lib-index__line">%s</span></a></li>'
                            % (_a(a.attrs.get('href', '')), _e(_t(a.find(cls='pg-more__name'))), _e(_t(a.find(cls='pg-more__line'))))
                            for a in g.find_all(tag='a'))
            groups.append('<div class="lib-index__group"><h3 class="lib-h3">%s</h3><ul>%s</ul></div>' % (_e(_t(g.find(tag='h3'))), items))
    close = close_of(main_el)
    H = []
    H.append(
        '<section class="lib-hero lib-hero--ruled" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<ul class="lib-facts"><li><strong>%d</strong> white papers</li><li><strong>%d</strong> guide</li><li><strong>%d</strong> reading paths</li></ul>'
        '<div class="lib-hero__actions"><a class="btn btn--primary" href="#lib-shelf">Browse the library</a>'
        '<a class="btn btn--secondary" href="#lib-paths-h">Pick a reading path</a></div></div>'
        '<div class="lib-hero__stage">%s</div></div></section>'
        % (crumb(rel, [('Home', 'index.html')], 'Resources'), _e(h1), _e(lede), n_wp, n_g, len(PATHS), _shelf_stage(rel, mins)))
    H.append(
        '<section class="lib-band" id="lib-shelf" aria-labelledby="lib-shelf-h"><div class="lib-wrap">'
        '<div class="lib-head"><h2 id="lib-shelf-h" class="lib-h2">The shelf</h2><p class="lib-lede">Long reads for product leaders: '
        'the white papers and the guide, with how long each takes and what is inside.</p></div>'
        '<div data-lib-slot="filters"></div><div data-lib-slot="count"></div><div data-lib-slot="grid"></div></div></section>')
    H.append(
        '<section class="lib-band lib-band--alt" aria-labelledby="lib-paths-h"><div class="lib-wrap">'
        '<div class="lib-head"><h2 id="lib-paths-h" class="lib-h2">Three reading paths, each ending in the product</h2>'
        '<p class="lib-lede">Read in this order, then see the same idea as a screen in the FlowDesk demo product.</p></div>%s</div></section>'
        % _paths(rel))
    if groups:
        H.append(
            '<section class="lib-band" aria-labelledby="lib-more-h"><div class="lib-wrap">'
            '<div class="lib-head"><h2 id="lib-more-h" class="lib-h2">%s</h2><p class="lib-lede">%s</p></div>'
            '<div class="lib-index">%s</div></div></section>' % (_e(mh2), _e(mp), ''.join(groups)))
    # the filter bar finds its cards from its own section
    return finish(main_el, ''.join(H), close, 'lib--resources', slots={'filters': filters, 'count': count, 'grid': grid})


# guides: one reader's question per row, the part of the handbook that answers it, then the piece that goes further.
# Chapter purposes are the handbook's own ("What this handbook covers"); titles and read times are the items' own.
HB_HREF = 'guides/product-leaders-handbook/index.html'
QUESTIONS = [
    ('How did I grow as a leader this year?',
     [(HB_HREF + '#2-personal-leadership-review', 'Chapter 2: Personal leadership review', '')],
     [('labs/career-os/index.html', 'Career OS', 'Free tool. Log wins as they happen.')]),
    ('Did the product do what we planned?',
     [(HB_HREF + '#3-annual-product-review', 'Chapter 3: Annual product review', '')],
     [('blog/your-roadmap-isn-t-failing-because-of-prioritization-it-s-a-structural-problem/index.html'
       '#if-you-can-t-answer-these-five-questions-the-structure-is-broken',
       'Your roadmap isn’t failing because of prioritization. It’s a structural problem.',
       'Blog post, 7 min read. Five questions that show where the structure breaks.')]),
    ('How does the annual plan become this month’s work?',
     [(HB_HREF + '#4-planning-rhythms', 'Chapter 4: Planning rhythms', '')],
     [('blog/product-strategy-framework-for-teams-who-want-to-build-with-confidence/index.html',
       'Product strategy framework for teams who want to build with confidence', 'Blog post, 16 min read.')]),
    ('Which customer problem should we work on first?',
     [(HB_HREF + '#5-discovery-frameworks', 'Chapter 5: Discovery frameworks', '')],
     [('blog/your-business-model-canvas-is-outdated-here-s-how-to-fix-that/index.html',
       'Your Business Model Canvas is outdated. Here’s how to fix that.', 'Blog post, 8 min read.'),
      ('labs/ost-app/index.html', 'OST-App', 'Free tool. Draft a tree from your website.')]),
    ('How do we get an honest discussion in the room?',
     [(HB_HREF + '#6-discussion-prompts', 'Chapter 6: Discussion prompts', '')],
     [('labs/strategy-prompts/index.html', 'Strategy Prompts', 'Free tool. Every answer is revealed at once.')]),
    ('Why does discovery keep losing to the next deal?',
     [('white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning/index.html',
       'Sales-led discovery', 'White paper, 20 min read.')],
     [('solutions/sales-led/index.html', 'Shorter Loop for sales-led teams', '')]),
]


def _q_links(rel, items):
    return ''.join('<a class="lib-q__link" href="%s%s"><span class="lib-q__title">%s</span>%s</a>'
                   % (rel, h, _e(t), ('<span class="lib-q__note">%s</span>' % _e(n)) if n else '') for h, t, n in items)


def _guide_questions(rel):
    rows = ''.join('<tr><th scope="row" data-label="Your question">%s</th><td data-label="Read first">%s</td><td data-label="Then">%s</td></tr>'
                   % (_e(q), _q_links(rel, first), _q_links(rel, then)) for q, first, then in QUESTIONS)
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-q-h"><div class="lib-wrap">'
            '<div class="lib-head"><h2 id="lib-q-h" class="lib-h2">Start with your question</h2>'
            '<p class="lib-lede">The handbook takes 45 minutes end to end. If you came with one question, find it below, read that '
            'part, then the piece that goes further.</p></div>'
            '<div class="lib-q-wrap"><table class="lib-q"><thead><tr><th scope="col">Your question</th><th scope="col">Read first</th>'
            '<th scope="col">Then</th></tr></thead><tbody>%s</tbody></table></div></div></section>' % rows)


def _guide_templates(rel):
    """Chapter 5's four templates, each beside the screen of the FlowDesk demo product it becomes. The tall tree sits
    on its own column; the three wide screens stack beside it, so every screen shows at half its pixel width."""
    tiles = [
        ('vp', 'Persona and value proposition canvas', 'Jobs to be done, needs, pains, gains and the value proposition that answers them.',
         shot(rel, 'library-guide-vp', 'Value proposition', 'Part of the value proposition canvas in the FlowDesk demo product: the gains, '
              'such as deflection the team can raise without bracing for complaints, and the customer jobs, such as keeping '
              'satisfaction up while volume grows and headcount does not.', 1260, 680, cls='lib-shot--fill')),
        ('rank', 'Strategic discovery template', 'Rank opportunities by spread and intensity. Shorter Loop adds a third factor: '
         'the revenue behind each one.',
         shot(rel, 'library-guide-opps', 'Opportunities', 'The opportunities on the strategy board of the FlowDesk demo product, '
              'OPP-1 to OPP-5, from raising the deflection rate from 28 percent to 45 percent to warning the support lead before '
              'the customer escalates, each with its owner and team.', 1540, 500, cls='lib-shot--fill')),
        ('map', 'Opportunity-solution map', 'Solutions under each opportunity, each scored with RICE.',
         shot(rel, 'library-ost-branch', 'Strategy builder', 'One branch of the strategy builder in the FlowDesk demo product: the '
              'opportunity OPP-3, Stop losing accounts over AI accuracy, with an opportunity score of 240; the solution SOL-3 under '
              'it with a RICE score of 128; and the experiment EXP-3, Withhold billing and technical categories from auto-send, '
              'with a budget of $14K.', 840, 870)),
        ('exp', 'Experimentation template', 'One hypothesis per experiment, with its success metrics set before it runs.',
         shot(rel, 'library-guide-hypothesis', 'Experiment', 'The hypothesis of an experiment in the FlowDesk demo product: if '
              'high-confidence replies send without agent review, deflection rate rises toward 45 percent without reopened '
              'tickets rising.', 1540, 330, cls='lib-shot--fill')),
    ]
    body = ''.join('<div class="lib-tpl lib-tpl--%s"><h3 class="lib-h3">%s</h3><p class="lib-tpl__line">%s</p>%s</div>'
                   % (k, _e(t), _e(l), img) for k, t, l, img in tiles)
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-tpl-h"><div class="lib-wrap"><div class="lib-tpls">'
            '<div class="lib-head lib-tpls__head"><h2 id="lib-tpl-h" class="lib-h2">The templates in the product</h2>'
            '<p class="lib-lede">Chapter 5 gives four discovery templates that feed each other. The persona canvas informs strategic '
            'discovery, which shapes the solution map, which leads to experiments. In Shorter Loop each template is a screen, and '
            'the screens are linked. Shown in the FlowDesk demo product.</p></div>'
            '%s</div>'
            '<p class="lib-more"><a class="lib-link" href="%s%s#5-discovery-frameworks">Read chapter 5: Discovery frameworks</a>'
            '<a class="lib-link" href="%s" target="_blank" rel="noopener">Open the FlowDesk demo product</a></p></div></section>'
            % (body, rel, HB_HREF, _a(demo.url('customer-support'))))


def _guide_download(rel):
    items = [('file-text', 'The 60-page PDF of the handbook'), ('pen-square', 'Editable templates for Notion and Docs'),
             ('message-square', '30 discussion prompt cards'), ('list', 'A quick-reference cheat sheet')]
    return ('<section class="lib-band" aria-labelledby="lib-dl-h"><div class="lib-wrap">'
            '<div class="lib-head"><h2 id="lib-dl-h" class="lib-h2">What the download includes</h2>'
            '<p class="lib-lede">The handbook reads in full on its page. The download adds the working material. The download '
            'form on the handbook page asks for your name and work email.</p></div>'
            '<div class="lib-kit"><ul class="lib-kit__list">%s</ul>'
            '<a class="btn btn--secondary lib-kit__go" href="%s%s">Get the handbook</a></div></div></section>'
            % (''.join('<li><span class="lib-kit__icon" aria-hidden="true">%s</span><span>%s</span></li>' % (s(ic), _e(t)) for ic, t in items),
               rel, HB_HREF))


def guides(main_el, rel):
    hero = main_el.find(cls='guides-hero')
    if hero is None:
        return False
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='guides-hero__subtitle'))
    card = main_el.find(cls='guide-card')
    kind = _t(card.find(cls='guide-card__type')) if card is not None else 'Framework'
    gtitle = _t(card.find(cls='guide-card__title')) if card is not None else HANDBOOK['title']
    meta = _t(card.find(cls='guide-card__meta')) if card is not None else '45 min read'
    close = close_of(main_el)
    hb = HANDBOOK
    href = rel + hb['href']
    toc = ''.join('<li><a href="%s#%s"><span class="lib-book__n">%d</span>%s</a></li>' % (href, i, k, _e(t))
                  for k, (i, t, _l) in enumerate(hb['chapters'], 1))
    H = []
    H.append(
        '<section class="lib-hero lib-hero--ruled" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<ul class="lib-facts"><li><strong>1</strong> guide</li><li><strong>%d</strong> chapters</li><li>%s</li></ul>'
        '<div class="lib-hero__actions"><a class="btn btn--primary" href="%s">Read the handbook</a>'
        '<a class="btn btn--secondary" href="#lib-ch-h">See the chapters</a></div></div>'
        '<div class="lib-hero__stage"><div class="lib-book"><a class="lib-book__cover" href="%s" tabindex="-1" aria-hidden="true">%s</a>'
        '<nav class="lib-book__toc" aria-label="The handbook’s chapters"><p class="lib-book__h">Contents</p><ol>%s</ol></nav></div></div>'
        '</div></section>'
        % (crumb(rel, [('Resources', 'resources/index.html')], 'Guides'), _e(h1), _e(lede), len(hb['chapters']), _e(meta), href, href,
           cover(rel, hb['cover'], 'The cover of the product leader’s handbook for clarity and action.', hb['w'], hb['h'], 'lib-book__img', eager=True), toc))
    tabs = ''.join('<button type="button" role="tab" id="lib-ch-%d" aria-controls="lib-chp-%d" aria-selected="%s" tabindex="%d" class="lib-ch__tab">'
                   '<span class="lib-ch__n" aria-hidden="true">%d</span><span>%s</span></button>'
                   % (k, k, 'true' if k == 1 else 'false', 0 if k == 1 else -1, k, _e(t)) for k, (_i, t, _l) in enumerate(hb['chapters'], 1))
    panels = ''.join('<div role="tabpanel" id="lib-chp-%d" aria-labelledby="lib-ch-%d" class="lib-ch__panel"%s>'
                     '<p class="lib-ch__big" aria-hidden="true">%d</p><h3 class="lib-h3">%s</h3><p class="lib-ch__line">%s</p>'
                     '<a class="lib-link" href="%s#%s">Read chapter %d</a></div>'
                     % (k, k, '' if k == 1 else ' hidden', k, _e(t), _e(l), href, i, k) for k, (i, t, l) in enumerate(hb['chapters'], 1))
    H.append(
        '<section class="lib-band" aria-labelledby="lib-ch-h"><div class="lib-wrap">'
        '<div class="lib-split lib-split--guide"><div><p class="lib-meta"><span class="lib-tag lib-tag--brand">%s</span><span>%s</span></p>'
        '<h2 id="lib-ch-h" class="lib-h2 sl-mt"><a href="%s">%s</a></h2><p class="lib-lede">%s</p></div>'
        '<div class="lib-ch" data-w2-tabs data-tab="1"><div class="lib-ch__tabs" role="tablist" aria-label="Chapters">%s</div>'
        '<div class="lib-ch__panels">%s</div></div></div></div></section>'
        % (_e(kind), _e(meta), href, _e(gtitle), _e(hb['desc']), tabs, panels))
    H.append(_guide_questions(rel))
    # two chapters, two screens that answer each other: the plan, and the review of what it did
    H.append(
        '<section class="lib-band" aria-labelledby="lib-prod"><div class="lib-wrap">'
        '<div class="lib-head"><h2 id="lib-prod" class="lib-h2">The plan, and the review of what it did</h2>'
        '<p class="lib-lede">Two of the handbook’s chapters, beside the two screens of the FlowDesk demo product they correspond to.</p></div>'
        '<div class="lib-answer">'
        '<div class="lib-answer__text"><div class="lib-answer__row"><p class="lib-answer__k">Chapter 4 · Planning rhythms</p>'
        '<p class="lib-answer__q">%s.</p><p class="lib-answer__cap">The roadmap: Now, Next and Later, by objective.</p></div>'
        '<div class="lib-answer__row"><p class="lib-answer__k">Chapter 3 · Annual product review</p>'
        '<p class="lib-answer__q">%s.</p><p class="lib-answer__cap">The home page: the numbers the team set out to move, against their targets.</p></div>'
        '<p class="lib-more"><a class="lib-link" href="%s" target="_blank" rel="noopener">Open the FlowDesk demo product</a></p></div>'
        '<div class="lib-answer__pics">%s%s</div></div></div></section>'
        % (_e(hb['chapters'][3][2]), _e(hb['chapters'][2][2]), _a(demo.url('customer-support')),
           window(rel, 'roadmap', 'Roadmap', 'The FlowDesk 2026 roadmap in the demo product: Now, Next and Later lanes by objective, holding opportunities and epics.', 'lib-answer__a'),
           window(rel, 'dashboard', 'Home', 'The home page of the FlowDesk demo product: the strategy spine and KPI widgets such as the AI deflection rate of 33 percent against a target of 45.', 'lib-answer__b')))
    H.append(_guide_templates(rel))
    H.append(_guide_download(rel))
    rows = []
    for k, (t, m) in PAPER_TITLE.items():
        p = PAPERS[k]
        rows.append('<li><a class="lib-read" href="%s%s/index.html">%s<span class="lib-read__text"><span class="lib-read__kind">White paper · %d min read</span>'
                    '<span class="lib-read__title">%s</span><span class="lib-read__line">%d sections</span></span></a></li>'
                    % (rel, k.strip('/'), cover(rel, p['cover'], '', p['w'], p['h'], 'lib-read__img'), m, _e(t), len(p['toc'])))
    H.append(
        '<section class="lib-band lib-band--alt" aria-labelledby="lib-shelf-h"><div class="lib-wrap lib-split lib-split--about">'
        '<div><h2 id="lib-shelf-h" class="lib-h2">Also on the shelf</h2><p class="lib-lede">The white papers go deeper on one '
        'problem each.</p><p class="lib-more"><a class="lib-link" href="%sresources/index.html">Everything in Resources</a></p></div>'
        '<ul class="lib-reads">%s</ul></div></section>' % (rel, ''.join(rows)))
    return finish(main_el, ''.join(H), close, 'lib--guides')


OPPS = [('OPP-1', 'Raise the deflection rate from 28 percent to 45 percent', 'Support AI', 'In Progress', 1860000),
        ('OPP-2', 'Hold customer satisfaction steady while deflection rises', 'Analytics', 'In Progress', 720000),
        ('OPP-3', 'Stop losing accounts over AI accuracy', 'Support AI', 'To-Do', 940000),
        ('OPP-4', 'Stop two agents answering the same customer', 'Agent Experience', 'To-Do', 310000),
        ('OPP-5', 'Warn the support lead before the customer escalates', 'Analytics', 'To-Do', 420000)]


# white papers: which one is about your situation (each paper's own summary, read time and reader), the first moves
# each one ends with, and the test fixed in advance that the hidden factory asks for, beside the experiment's own gate.
SLD_HREF = 'white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning/index.html'
HF_HREF = 'white-papers/hidden-factory-internal-tools-failing/index.html'
COMPARE = [
    (SLD_HREF, 'Sales-led discovery', '20 min read', 'For product leaders',
     'Features get committed to close deals, and the customer interviews afterwards only confirm them.',
     'Discovery in a sales-led company is an economic problem, not a communication problem. The incentive structure makes '
     'truth expensive.',
     ['Protect a share of product capacity from quarter-end forecast pressure.',
      'Make the cost of bespoke deal support visible.',
      'Keep the economic buyer, the champion and the sales narrative apart in feedback.',
      'Design debriefs and joint calls so sales can close while product learns.']),
    (HF_HREF, 'The hidden factory', '15 min read', 'For IT leaders and product teams',
     'You build tools for your own employees, and nobody checks whether they use them six months later.',
     'Internal tools are funded as cost centers. Success is then measured by delivery on time and on budget, and nobody '
     'measures adoption.',
     ['Staged funding: validate before committing the full budget.',
      'A product owner who answers for adoption as well as delivery.',
      'Kill criteria: thresholds agreed in advance for retiring what isn’t working.']),
]


def _papers_compare(rel):
    rows = ''.join(
        '<tr><th scope="row"><a class="lib-cmp__name" href="%s%s">%s</a><span class="lib-cmp__meta">%s</span><span class="lib-cmp__meta">%s</span></th>'
        '<td data-label="Read it if">%s</td><td data-label="The argument">%s</td>'
        '<td data-label="What it proposes"><ul class="lib-cmp__list">%s</ul></td></tr>'
        % (rel, h, _e(n), _e(mins), _e(who), _e(rif), _e(arg), ''.join('<li>%s</li>' % _e(x) for x in prop))
        for h, n, mins, who, rif, arg, prop in COMPARE)
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-cmp-h"><div class="lib-wrap">'
            '<div class="lib-head"><h2 id="lib-cmp-h" class="lib-h2">Which paper to read first</h2>'
            '<p class="lib-lede">Each paper takes one situation. Start with the one that matches yours.</p></div>'
            '<div class="lib-cmp-wrap"><table class="lib-cmp"><thead><tr><th scope="col">Paper</th><th scope="col">Read it if</th>'
            '<th scope="col">The argument</th><th scope="col">What it proposes</th></tr></thead><tbody>%s</tbody></table></div>'
            '</div></section>' % rows)


def _papers_moves(rel):
    roles = [('As a PM', 'Name the pressure in the language of economic trade-offs. Propose structural fixes rather than '
                         'cultural appeals, and find allies in product ops, sales engineering and leadership.'),
             ('As a product leader', 'Protect capacity and protect learning, even when it makes you unpopular in some rooms.'),
             ('As an executive', 'Look beneath the revenue growth, and check if it compounds product-market fit or only sales effort.')]
    moves = [('The internal tool census', 'List every internal tool with its name, intended users, estimated active users and last '
                                          'update. Expect to find sprawl, unused tools and gaps in ownership.'),
             ('The adoption snapshot', 'Find the weekly active usage of your top five tools. If you can’t measure it, start '
                                       'tracking it now.')]
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-moves-h"><div class="lib-wrap">'
            '<div class="lib-head"><h2 id="lib-moves-h" class="lib-h2">First moves from each paper</h2>'
            '<p class="lib-lede">Both papers end with what to do first.</p></div>'
            '<div class="lib-moves"><div class="lib-moves__col"><h3 class="lib-h3"><a href="%s%s">Sales-led discovery</a></h3>'
            '<p class="lib-moves__sub">By where you sit</p><dl class="lib-roles">%s</dl></div>'
            '<div class="lib-moves__col"><h3 class="lib-h3"><a href="%s%s">The hidden factory</a></h3>'
            '<p class="lib-moves__sub">Two moves</p><ol class="lib-numbered">%s</ol></div></div>'
            '<figure class="lib-statement"><blockquote><p>“For your five largest internal tools, what is the daily active usage rate?”</p></blockquote>'
            '<figcaption>The hidden factory’s diagnostic question. The paper says most organizations cannot answer it.</figcaption></figure>'
            '</div></section>'
            % (rel, SLD_HREF, ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (_e(r), _e(l)) for r, l in roles),
               rel, HF_HREF, ''.join('<li><strong>%s.</strong> %s</li>' % (_e(t), _e(l)) for t, l in moves)))


def _papers_kill(rel):
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-kill-h"><div class="lib-wrap lib-split lib-split--shot">'
            '<div><h2 id="lib-kill-h" class="lib-h2">Kill criteria, written first</h2>'
            '<p class="lib-lede">The hidden factory asks for the test to be fixed before the result arrives. It calls it the kill '
            'switch, agreed before launch: “If adoption is below 30%% after 90 days, we will deprecate.”</p>'
            '<p class="lib-body">In Shorter Loop an experiment cannot start until it names at least one assumption to test. It also '
            'needs at least one success target with a number. When the experiment finishes, its results are added as evidence, and '
            'Sage rechecks the assumptions it tested.</p>'
            '<p class="lib-more"><a class="lib-link" href="%scapabilities/discover/index.html">How discovery works in Shorter Loop</a>'
            '<a class="lib-link" href="%s" target="_blank" rel="noopener">Open the FlowDesk demo product</a></p></div>%s</div></section>'
            % (rel, _a(demo.url('customer-support')),
               shot(rel, 'integrity-exp-gate', 'Experiment', 'Experiment EXP-215 in the FlowDesk demo product, Auto-send at a 0.88 '
                    'confidence threshold on five accounts, at the Planned stage, with the notice: before you can start this '
                    'experiment, choose at least one assumption to test and set at least one success target with a number.',
                    1347, 708)))


def white_papers(main_el, rel):
    hero = main_el.find(cls='wp-hero')
    bar = main_el.find(cls='wp-filter')
    grid = main_el.find(cls='wp-grid')
    if hero is None or bar is None or grid is None:
        return False
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='wp-hero__subtitle'))
    bar.tag = 'div'
    grid.tag = 'div'
    bh = bar.find(cls='wp-filter__title')
    if bh is not None:
        bh.tag = 'h2'
    mins = 0
    for card in grid.find_all(cls='wp-paper-card'):
        k = _key(card.attrs.get('href', ''))
        p = PAPERS.get(k)
        img = card.find(tag='img')
        if p and img is not None:
            img.attrs.update({'src': '%s%s%s.webp' % (rel, LIB, p['cover']), 'width': str(p['w']), 'height': str(p['h']),
                              'loading': 'lazy', 'decoding': 'async'})
            for k in ('style', 'srcset', 'sizes'):
                img.attrs.pop(k, None)
        body = card.find(cls='pg-paper__body')
        foot = card.find(cls='pg-paper__foot')
        if p and body is not None:
            lis = ''.join('<li>%s</li>' % _e(t) for t in p['toc'][:5])
            node = dom.raw('<div class="lib-paper__inside"><p class="lib-paper__h">Inside, %d sections</p><ol class="lib-paper__toc">%s</ol>%s</div>'
                           % (len(p['toc']), ''.join('<li>%s</li>' % _e(t) for t in p['toc'][:5]),
                              ('<p class="lib-paper__rest">and %d more</p>' % (len(p['toc']) - 5)) if len(p['toc']) > 5 else ''))[0]
            if foot is not None:
                body.insert(body.children.index(foot), node)
            else:
                body.append(node)
        if foot is not None:
            foot.tag = 'p'   # the reading time and the call to read, one line of the card's text
        m = re.search(r'(\d+)\s*min', _t(card.find(cls='pg-paper__meta')))
        mins += int(m.group(1)) if m else 0
        go = card.find(cls='pg-paper__go')
        if go is not None:
            go.children = [dom.text('Read the paper')]
    n = len(grid.find_all(cls='wp-paper-card'))
    close = close_of(main_el)
    sl = PAPERS['/white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning']
    hf = PAPERS['/white-papers/hidden-factory-internal-tools-failing']
    H = []
    H.append(
        '<section class="lib-hero lib-hero--ruled" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<ul class="lib-facts"><li><strong>%d</strong> papers</li><li><strong>%d</strong> minutes in all</li><li><strong>%d</strong> sections</li></ul>'
        '<div class="lib-hero__actions"><a class="btn btn--primary" href="#lib-browse">Browse the papers</a></div></div>'
        '<div class="lib-hero__stage"><div class="lib-spread"><a class="lib-spread__a" href="%swhite-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning/index.html">%s</a>'
        '<a class="lib-spread__b" href="%swhite-papers/hidden-factory-internal-tools-failing/index.html">%s</a></div></div></div></section>'
        % (crumb(rel, [('Resources', 'resources/index.html')], 'White papers'), _e(h1), _e(lede), n, mins,
           len(sl['toc']) + len(hf['toc']),
           rel, cover(rel, sl['cover'], 'The cover of Sales-led discovery: a balance between this quarter’s revenue and this quarter’s revenue.', sl['w'], sl['h'], eager=True),
           rel, cover(rel, hf['cover'], 'The cover of The hidden factory: a worker dragging a chained adoption sign across a factory floor.', hf['w'], hf['h'], eager=True)))
    H.append('<section class="lib-band" id="lib-browse" aria-label="Browse the papers"><div class="lib-wrap">'
             '<div data-lib-slot="bar"></div><div data-lib-slot="grid"></div></div></section>')
    H.append(_papers_compare(rel))
    # the hidden factory's own figure, drawn: 70 of every 100 internal tools
    # a 20 by 5 field on wide screens, 10 by 10 on narrow ones: the same hundred squares, seventy filled
    cells = ''.join('<rect class="%s" x="%d" y="%d" width="20" height="20" rx="3"/>'
                    % ('is-on' if i < 70 else 'is-off', (i // 5) * 24, (i % 5) * 24) for i in range(100))
    cells10 = ''.join('<rect class="%s" x="%d" y="%d" width="20" height="20" rx="3"/>'
                      % ('is-on' if i < 70 else 'is-off', (i % 10) * 24, (i // 10) * 24) for i in range(100))
    H.append(
        '<section class="lib-band" aria-labelledby="lib-70"><div class="lib-wrap lib-split lib-split--fig lib-split--fig-r">'
        '<figure class="lib-waffle" aria-labelledby="lib-70-cap">'
        '<svg class="lib-waffle__svg lib-waffle__svg--wide" viewBox="0 0 476 116" aria-hidden="true" focusable="false">%s</svg>'
        '<svg class="lib-waffle__svg lib-waffle__svg--sq" viewBox="0 0 236 236" aria-hidden="true" focusable="false">%s</svg>'
        '<figcaption id="lib-70-cap" class="lib-waffle__cap"><strong>70 of every 100</strong>: the share of internal software the paper says fails to achieve adoption.</figcaption></figure>'
        '<div class="lib-fig-text"><p class="lib-meta"><span class="lib-tag lib-tag--brand">From The hidden factory</span><span>15 min read</span></p>'
        '<h2 id="lib-70" class="lib-h2 sl-mt">Why 70%% of internal software fails to achieve adoption</h2>'
        '<p class="lib-lede">And how treating employees as customers transforms outcomes. A guide for IT leaders building software their '
        'people will actually use.</p><p class="lib-more"><a class="lib-link" href="%swhite-papers/hidden-factory-internal-tools-failing/index.html">Read The hidden factory</a></p></div>'
        '</div></section>' % (cells, cells10, rel))
    H.append(_papers_moves(rel))
    mx = max(o[4] for o in OPPS)
    trs = ''.join('<tr><th scope="row"><span class="lib-opp__key">%s</span>%s</th><td>%s</td><td><span class="lib-opp__st lib-opp__st--%s">%s</span></td>'
                  '<td class="lib-opp__v"><span class="lib-opp__bar" style="--v:%.0f%%" aria-hidden="true"></span>$%s</td></tr>'
                  % (k, _e(t), _e(team), 'on' if st == 'In Progress' else 'todo', _e(st), 100 * v / mx, '{:,}'.format(v))
                  for k, t, team, st, v in OPPS)
    H.append(
        '<section class="lib-band" aria-labelledby="lib-econ"><div class="lib-wrap">'
        '<div class="lib-head lib-head--split"><div><p class="lib-meta"><span class="lib-tag lib-tag--brand">From Sales-led discovery</span><span>20 min read</span></p>'
        '<h2 id="lib-econ" class="lib-h2 sl-mt">Truth is expensive: The economic cost of deal-driven product</h2></div>'
        '<p class="lib-lede">The paper argues for economically rational discovery. In Shorter Loop each opportunity carries its revenue '
        'impact, so the cost of a deal-driven bet sits beside the bet. Below, the FlowDesk demo product’s opportunities, as the app '
        'shows them, then the same five rebuilt and ordered by what they are worth.</p></div>'
        '<div class="lib-opps">%s'
        '<div class="lib-opp-card"><div class="lib-opp-card__head"><p>The same five, rebuilt</p>'
        '<button type="button" class="lib-sort" data-lib-sort aria-pressed="false">%sOrder by revenue impact</button></div>'
        '<div class="lib-opp-wrap"><table class="lib-opp"><thead><tr><th scope="col">Opportunity</th><th scope="col">Team</th><th scope="col">Status</th>'
        '<th scope="col">Revenue impact</th></tr></thead><tbody>%s</tbody></table></div></div></div></div></section>'
        % ('<figure class="lib-win lib-opps__shot"><figcaption class="lib-win__bar"><span class="lib-win__dots" aria-hidden="true">'
           '<span></span><span></span><span></span></span>FlowDesk · Strategy board · Opportunities</figcaption><div class="lib-win__frame">%s</div></figure>'
           % pic(rel, DET, 'library-opps', 'The opportunities list on the strategy board of the FlowDesk demo product: OPP-1 to OPP-5 with '
                 'their owners, team, status and revenue impact.', 2666, 514, 'lib-win__img'), s('arrow-up-down'), trs))
    H.append(_papers_kill(rel))
    return finish(main_el, ''.join(H), close, 'lib--papers', js=True, rel=rel, slots={'bar': bar, 'grid': grid})


# ------------------------------------------------------------------------------------------------ labs

def _spec(aside, name):
    """A tool's specimen, rebuilt from the Labs page's own: its caption, lines, dots, rows and verdict."""
    cap = [_t(x) for x in aside.find(cls='pm-toolkit-specimen-cap').find_all(tag='span')] if aside.find(cls='pm-toolkit-specimen-cap') else []
    intro = [_t(p) for p in aside.find(cls='pm-toolkit-specimen-intro').find_all(tag='p')] if aside.find(cls='pm-toolkit-specimen-intro') else []
    verdict = aside.find(cls='pm-toolkit-verdict')
    vhtml = ''
    if verdict is not None:
        p = verdict.find(tag='p')
        for em in p.find_all(cls='text-ember'):
            em.attrs = {'class': 'lib-spec__hot'}
        vhtml = p.inner_html().strip()
    out = ['<div class="lib-spec%s">' % (' lib-spec--draft' if aside.has_class('pm-toolkit-specimen--draft') else '')]
    if cap:
        out.append('<p class="lib-spec__cap"><span>%s</span><span>%s</span></p>' % (_e(cap[0]), _e(cap[1] if len(cap) > 1 else '')))
    if intro and aside.find(cls='pm-toolkit-spread') is not None:
        out.append('<p class="lib-spec__prompt">%s</p>' % _e(intro[0]))
    elif intro:
        out.append('<div class="lib-spec__quotes">%s</div>' % ''.join(
            '<p class="lib-spec__quote lib-spec__quote--%d">%s</p>' % (i, _e(q)) for i, q in enumerate(intro)))
    spread = aside.find(cls='pm-toolkit-spread')
    if spread is not None:
        ends = [_t(x) for x in spread.find(cls='pm-toolkit-spread-ends').find_all(tag='span')]
        out.append('<div class="lib-spec__track">%s</div>' % _track(True, ends))
    rows = aside.find_all(cls='pm-toolkit-row')
    if rows:
        vals = [(_t(r.find(cls='pm-toolkit-row-lbl')), _t(r.find(cls='pm-toolkit-row-val')), r.find(cls='pm-toolkit-bar')) for r in rows]
        ints = [int(v) for _l, v, b in vals if b is None and v.isdigit()]
        mx = max(ints) if ints else 1
        rr = []
        for lbl, v, bar in vals:
            if bar is not None:
                m = re.search(r'([\d.]+)%', bar.find(tag='i').attrs.get('style', '') if bar.find(tag='i') is not None else '')
                w = float(m.group(1)) if m else 0
                dim = ' is-dim' if bar.has_class('pm-toolkit-bar--dim') else ''
            elif v.isdigit():
                w, dim = 100 * int(v) / mx, ' is-count'
            else:
                w, dim = None, ''
            rr.append('<li><span class="lib-spec__lbl">%s</span>%s<span class="lib-spec__val">%s</span></li>'
                      % (_e(lbl), ('<span class="lib-spec__bar%s"><span style="--v:%.0f%%"></span></span>' % (dim, w)) if w is not None else '<span></span>', _e(v)))
        out.append('<ul class="lib-spec__rows">%s</ul>' % ''.join(rr))
    if vhtml:
        out.append('<p class="lib-spec__verdict">%s</p>' % vhtml)
    out.append('</div>')
    return ''.join(out)


def _more_tools(rel, here):
    items = ''.join('<li><a href="%slabs/%s/index.html"><span class="lib-index__name">%s</span><span class="lib-index__line">%s</span></a></li>'
                    % (rel, slug, _e(name), _e(line)) for slug, name, line in TOOLS if slug != here)
    return ('<section class="lib-band lib-band--alt" id="tools" aria-labelledby="lib-tools-h"><div class="lib-wrap lib-split lib-split--about">'
            '<div><h2 id="lib-tools-h" class="lib-h2">More free tools, no signup</h2><p class="lib-lede">Each takes something your team already '
            'believes and returns a figure you can argue with.</p><p class="lib-more"><a class="lib-link" href="%slabs/index.html">See every tool in Labs</a></p></div>'
            '<ul class="lib-index__group lib-tools-list">%s</ul></div></section>' % (rel, items))


HONEST = ('We build a product called Shorter Loop. It keeps a product decision traceable from the strategy that justified it down to '
          'the work that ships, and tells you where the evidence has gone missing. It costs money.')


def _twin(rel, name, label, alt):
    """A light screen half-covered by its dark twin, the seam draggable by the reader."""
    return ('<figure class="lib-twin" data-lib-twin><figcaption class="lib-win__bar"><span class="lib-win__dots" aria-hidden="true"><span></span><span></span>'
            '<span></span></span>FlowDesk · %s</figcaption><div class="lib-twin__frame">'
            '<img class="lib-twin__img" src="%s%s%s.webp" alt="%s" width="1440" height="900" loading="lazy" decoding="async">'
            '<img class="lib-twin__img lib-twin__img--dark" src="%s%s%s-dark.webp" alt="" width="1440" height="900" loading="lazy" decoding="async">'
            '<span class="lib-twin__seam" aria-hidden="true"></span></div>'
            '<label class="lib-twin__ctl"><span>Light</span><input type="range" min="0" max="100" value="50" aria-label="Move the seam between the light and the dark screen"><span>Dark</span></label></figure>'
            % (_e(label), rel, APP, name, _a(alt), rel, APP, name))


def labs(main_el, rel):
    hero = main_el.find(cls='pm-toolkit-hero')
    tools = main_el.find(cls='pm-toolkit-tools')
    if hero is None or tools is None:
        return False
    h1 = _t(hero.find(tag='h1'))
    lede = _t(hero.find(cls='pm-toolkit-hero-lede'))
    why = main_el.find(cls='pm-toolkit-why')
    why_k = _t(why.find(cls='eyebrow')) if why is not None else ''
    why_h = _t(why.find(tag='h2')) if why is not None else ''
    why_p = [_t(p) for p in why.find_all(tag='p') if not p.has_class('eyebrow')] if why is not None else []
    rows, deck = [], []
    live = soon = 0
    for k, art in enumerate(tools.find_all(tag='article')):
        name = _t(art.find(tag='h2'))
        status = _t(art.find(cls='pm-toolkit-status'))
        is_live = art.find(cls='pm-toolkit-status--live') is not None
        live += is_live
        soon += not is_live
        does = _t(art.find(cls='pm-toolkit-tool-does'))
        whyt = _t(art.find(cls='pm-toolkit-tool-why'))
        facts = [_t(li) for li in art.find(cls='pm-toolkit-facts').find_all(tag='li')]
        op = art.find(cls='pm-toolkit-open')
        a = op.find(tag='a') if op is not None else None
        if a is not None:
            act = '<a class="btn btn--secondary btn--sm" href="%s">%s</a>' % (_a(a.attrs.get('href', '')), _e(_t(a)))
        elif op is not None and _t(op):
            act = '<span class="lib-off">%s</span>' % _e(_t(op))
        else:
            act = ''
        aside = art.find(cls='pm-toolkit-specimen')
        spec = _spec(aside, name) if aside is not None else ''
        verdict = aside.find(cls='pm-toolkit-verdict') if aside is not None else None
        deck.append((name, _t(verdict) if verdict is not None else '', status, is_live))
        rows.append(
            '<article class="lib-tool" id="lib-tool-%d"><div class="lib-tool__text"><p class="lib-meta"><span class="lib-tag%s">%s</span></p>'
            '<h2 class="lib-h2 sl-mt">%s</h2><p class="lib-tool__does">%s</p><p class="lib-tool__why">%s</p>'
            '<ul class="lib-tool__facts">%s</ul><div class="lib-tool__act">%s</div></div>'
            '<div class="lib-tool__spec">%s</div></article>'
            % (k, ' lib-tag--live' if is_live else '', _e(status), _e(name), _e(does), _e(whyt),
               ''.join('<li>%s%s</li>' % (s('check'), _e(f)) for f in facts), act, spec))
    # the two tools with pages of their own that the list above does not carry
    extra = ''.join(
        '<li><a class="lib-read" href="%slabs/%s/index.html"><span class="lib-read__icon" aria-hidden="true">%s</span><span class="lib-read__text">'
        '<span class="lib-read__kind"><span class="lib-tag lib-tag--live">Live</span></span><span class="lib-read__title">%s</span>'
        '<span class="lib-read__line">%s</span></span></a></li>'
        % (rel, slug, s(icon), _e(name), _e(line)) for slug, name, line, icon in
        [('ost-app', 'Opportunity Tree Generator (OST-App)', 'Turn your landing page into a strategic roadmap', 'git-branch'),
         ('career-os', 'Career OS', 'Noom for PM career advancement', 'trending-up')])
    live += 2
    cards = ''.join('<li class="lib-deck__card" style="--k:%d"><p class="lib-deck__name"><span>%s</span><span class="lib-tag%s">%s</span></p>'
                    '<p class="lib-deck__verdict">%s</p></li>'
                    % (i, _e(n), ' lib-tag--live' if lv else '', _e(st), _e(v)) for i, (n, v, st, lv) in enumerate(deck))
    close = close_of(main_el)
    H = []
    H.append(
        '<section class="lib-hero lib-hero--graph" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<ul class="lib-facts"><li><strong>%d</strong> live</li><li><strong>%d</strong> in build</li><li>Nothing to install</li></ul>'
        '<div class="lib-hero__actions"><a class="btn btn--primary" href="#lib-tool-0">See the tools</a></div></div>'
        '<div class="lib-hero__stage"><div class="lib-deck" data-lib-deck><p class="lib-deck__h">What each tool says out loud</p>'
        '<ol class="lib-deck__cards">%s</ol><button type="button" class="lib-replay" data-lib-deck-next>%sNext tool</button></div></div>'
        '</div></section>'
        % (crumb(rel, [('Home', 'index.html')], 'Labs'), _e(h1), _e(lede), live, soon, cards, s('refresh-cw')))
    H.append('<section class="lib-band" aria-label="The tools"><div class="lib-wrap lib-tools">%s'
             '<div class="lib-also"><h2 class="lib-h2">Also in Labs</h2><ul class="lib-reads">%s</ul></div></div></section>'
             % (''.join(rows), extra))
    if why_p:
        H.append(
            '<section class="lib-band lib-band--alt" aria-labelledby="lib-why"><div class="lib-wrap lib-split lib-split--prod">'
            '<div><h2 id="lib-why" class="lib-h2">%s: %s</h2>%s'
            '<p class="lib-more"><a class="lib-link" href="%s" target="_blank" rel="noopener">Open the FlowDesk demo product</a></p></div>%s</div></section>'
            % (_e(why_k), _e(why_h[0].lower() + why_h[1:] if why_h else ''), ''.join('<p class="lib-body">%s</p>' % _e(p) for p in why_p),
               _a(demo.url('customer-support')),
               duo(rel, 'strategy-tree', 'Strategy builder', 'The strategy builder in the FlowDesk demo product: objectives branching '
                   'into opportunities, solutions and experiments.', 'library-duo-tree', 830, 820, (470, 360, 1300, 1180),
                   'One branch: the objective OBJ-1, the opportunity OPP-1 with its score, the solution SOL-1 under it.')))
    return finish(main_el, ''.join(H), close, 'lib--labs', js=True, rel=rel)


def _lt_hero(main_el):
    hero = main_el.find(cls='lt-hero')
    return _t(hero.find(tag='h1')), _t(hero.find(cls='lt-hero-lead'))


def _prompts_run(rel):
    moves = [('Reflect alone first', 'Each person writes an answer on their own for 5 to 10 minutes. This prevents groupthink and keeps '
              'the different views in the room.'),
             ('Share and discuss', 'Each person reads their answer out. Different readings of the same question show up here, and '
              'they are usually the useful part.'),
             ('Work toward consensus', 'Turn what you heard into specific conclusions someone can act on.')]
    tips = ['Make it safe to be curious. Remind people there are no stupid answers.',
            'Scope the discussion to one product effort.',
            'Keep a parking lot for topics that pull the room off course.',
            'For high-stakes planning, consider a trained facilitator.']
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-run-h"><div class="lib-wrap">'
            '<div class="lib-head"><h2 id="lib-run-h" class="lib-h2">Running the session well</h2>'
            '<p class="lib-lede">Pressing reveal is the easy part. The rest is how you run the room, and the handbook’s chapter on '
            'discussion prompts covers it.</p></div>'
            '<div class="lib-split lib-split--why"><ol class="lib-numbered lib-numbered--moves">%s</ol>'
            '<div><h3 class="lib-h3">Facilitation tips</h3><ul class="lib-tool__facts lib-tips">%s</ul>'
            '<p class="lib-more"><a class="lib-link" href="%s%s#6-discussion-prompts">Read chapter 6: Discussion prompts</a></p></div>'
            '</div></div></section>'
            % (''.join('<li><h3 class="lib-h3">%s</h3><p>%s</p></li>' % (_e(a), _e(b)) for a, b in moves),
               ''.join('<li>%s<span>%s</span></li>' % (s('check'), _e(x)) for x in tips), rel, HB_HREF))


def _prompts_four():
    cards = [('03', 'What would we stop doing if we had half the resources?'),
             ('07', 'What are we avoiding talking about in roadmap discussions?'),
             ('12', 'Where are we optimizing for comfort instead of impact?'),
             ('18', 'What would our customers say we’re getting wrong?')]
    return ('<section class="lib-band" aria-labelledby="lib-four-h"><div class="lib-wrap lib-split lib-split--areas">'
            '<div><h2 id="lib-four-h" class="lib-h2">Four prompts from the handbook</h2>'
            '<p class="lib-lede">The tool has 36 prompts. The handbook has its own deck of 30, each built around a tension, and '
            'chapter 6 prints four of them. They show the kind of question that splits a room.</p></div>'
            '<ul class="lib-prompts">%s</ul></div></section>'
            % ''.join('<li class="lib-prompts__card"><p class="lib-prompts__n">Prompt %s</p><p class="lib-prompts__q">“%s”</p></li>'
                      % (n, _e(q)) for n, q in cards))


def _prompts_where(rel):
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-where-h"><div class="lib-wrap">'
            '<div class="lib-head lib-head--split lib-head--top"><h2 id="lib-where-h" class="lib-h2">Where the answer goes</h2><div>'
            '<p class="lib-lede">Once the room agrees, put the answer where the next decision will find it.</p>'
            '<p class="lib-body">In Shorter Loop that place is the product vision: why the product exists, who it is for and what it '
            'should achieve. A target group in it can link to a persona.</p>'
            '<p class="lib-body">If the room did not agree, write the disagreement down as an assumption. The Assumptions page holds '
            'what the team believes but hasn’t proven. Each one shows a status, from Not checked yet to Backed by evidence, that '
            'changes as evidence comes in.</p></div></div>%s%s'
            '<p class="lib-more"><a class="lib-link" href="%scapabilities/strategize/index.html">How strategy works in Shorter Loop</a>'
            '<a class="lib-link" href="%scapabilities/discover/index.html">How discovery works in Shorter Loop</a></p></div></section>'
            % (shot(rel, 'library-prompts-vision', 'Product vision', 'The north star card of the product vision in the FlowDesk demo '
                    'product. The vision statement reads: Let support teams absorb growing ticket volume without growing headcount, '
                    'by resolving the routine automatically and giving agents their time back for the hard cases.', 2690, 540,
                    cls='lib-shot--full', points=[(29, 84), (34, 15)], wide=True),
               legend(['The vision statement: where the room’s answer goes.',
                       'Why the product exists, who it is for, and what it should achieve.']),
               rel, rel))


def prompts(main_el, rel):
    if main_el.find(cls='lt-hero') is None:
        return False
    h1, lede = _lt_hero(main_el)
    tool = main_el.find(cls='pg-tool')
    how_k = _t(tool.find(cls='eyebrow'))
    how_h = _t(tool.find(tag='h2'))
    does = _t(tool.find(cls='pg-tool__does'))
    whyp = [_t(p) for p in tool.find(cls='pg-tool__main').children if not p.is_text and p.tag == 'p' and not p.attrs.get('class')]
    facts = [_t(li) for li in tool.find(cls='pg-checks').find_all(tag='li')]
    spec = tool.find(cls='pg-tool__specimen')
    cap = [_t(x) for x in spec.find(cls='pg-tool__cap').find_all(tag='span')]
    prompt = _t(spec.find(cls='pg-tool__prompt'))
    ends = [_t(x) for x in spec.find(cls='pg-tool__ends').find_all(tag='span')]
    vp = spec.find(cls='pg-tool__verdict')
    for em in vp.find_all(cls='text-ember'):
        em.attrs = {'class': 'lib-spec__hot'}
    verdict = vp.inner_html().strip()
    close = close_of(main_el)
    sealed = ''.join('<li class="lib-seal" style="--i:%d" aria-label="Answer %d"><span class="lib-seal__who" aria-hidden="true">%d</span><span class="lib-seal__lines" aria-hidden="true">'
                     '<span></span><span></span></span>%s</li>' % (i, i + 1, i + 1, s('lock')) for i in range(len(SPREAD)))
    why_line = (whyp[0] if whyp else '').replace(' — ', ', ')
    first, _, rest = why_line.partition('. ')
    m = re.match(r'(\d+) prompts, (\d+) categories', facts[0]) if facts else None
    H = []
    H.append(
        '<section class="lib-hero lib-hero--graph" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<ul class="lib-facts">%s</ul><div class="lib-hero__actions"><a class="btn btn--primary" href="#lib-how">See how a session runs</a></div></div>'
        '<div class="lib-hero__stage"><div class="lib-reveal" data-lib-reveal>'
        '<p class="lib-spec__cap"><span>%s</span><span>%s</span></p><p class="lib-spec__prompt">%s</p>'
        '<ol class="lib-seals" aria-label="Seven answers, written before anyone speaks">%s</ol>'
        '<div class="lib-reveal__out"><div class="lib-spec__track">%s</div><p class="lib-spec__verdict">%s</p></div>'
        '<div class="lib-reveal__bar"><button type="button" class="btn btn--primary btn--sm" data-lib-reveal-btn aria-pressed="true">Reveal all at once</button>'
        '<span class="lib-reveal__note" role="status"></span></div></div></div></div></section>'
        % (crumb(rel, [('Labs', 'labs/index.html')], 'Strategy Prompts'), _e(h1), _e(lede),
           ''.join('<li>%s</li>' % _e(f) for f in facts), _e(cap[0]), _e(cap[1] if len(cap) > 1 else ''), _e(prompt), sealed,
           _track(True, ends), verdict))
    steps = [('Pick a prompt', 'message-square'), ('The room answers independently', 'lock'), ('All the answers reveal at once', 'eye')]
    H.append(
        '<section class="lib-band" id="lib-how" aria-labelledby="lib-how-h"><div class="lib-wrap">'
        '<div class="lib-head"><p class="lib-meta"><span class="lib-tag lib-tag--brand">%s</span></p><h2 id="lib-how-h" class="lib-h2 sl-mt">%s</h2>'
        '<p class="lib-lede">%s</p></div><ol class="lib-flow">%s</ol>'
        '<div class="lib-split lib-split--why"><blockquote class="lib-pull"><p>%s.</p></blockquote>'
        '<div><p class="lib-body">%s</p>%s</div></div></div></section>'
        % (_e(how_k), _e(how_h), _e(does),
           ''.join('<li class="lib-flow__step"><span class="lib-flow__icon" aria-hidden="true">%s</span><span class="lib-flow__n">Step %d</span>'
                   '<h3 class="lib-h3">%s</h3></li>' % (s(ic), i, _e(t)) for i, (t, ic) in enumerate(steps, 1)),
           _e(first), _e(rest),
           ('<dl class="lib-figs"><div><dt>Prompts</dt><dd>%s</dd></div><div><dt>Categories</dt><dd>%s</dd></div></dl>' % m.groups()) if m else ''))
    H.append(_prompts_run(rel))
    H.append(_prompts_four())
    H.append(_prompts_where(rel))
    H.append(
        '<section class="lib-band" aria-labelledby="lib-next"><div class="lib-wrap lib-split lib-split--prod">'
        '<div><h2 id="lib-next" class="lib-h2">Why a product company gives this away</h2><p class="lib-body">%s</p>'
        '<p class="lib-body">The objectives a leadership team argues about are where every bet in it starts, shown here in the FlowDesk demo product.</p>'
        '<p class="lib-more"><a class="lib-link" href="%s" target="_blank" rel="noopener">Open the FlowDesk demo product</a></p></div>%s</div></section>'
        % (_e(HONEST), _a(demo.url('customer-support')),
           _twin(rel, 'objectives', 'Strategy board · Objectives', 'The objectives on the strategy board of the FlowDesk demo product, '
                 'OBJ-1 to OBJ-3, shown in the light theme on one side of the seam and the dark theme on the other.')))
    H.append(_more_tools(rel, 'strategy-prompts'))
    return finish(main_el, ''.join(H), close, 'lib--tool', js=True, rel=rel)


OST_LEVELS = [
    ('Outcome', 'target', 'The result you want to achieve. Shorter Loop calls this level an objective.'),
    ('Opportunities', 'users', 'Customer problems or needs, drawn from evidence, that stand between you and the outcome.'),
    ('Solutions', 'lightbulb', 'Several options for each opportunity, each with assumptions of its own.'),
    ('Experiments', 'flask', 'Tests on the assumptions inside a solution, to find out whether they are true.'),
]


def _ost_levels():
    rows = []
    for i, (name, ic, line) in enumerate(OST_LEVELS):
        added = i == 3
        rows.append('<li class="lib-level%s" style="--d:%d"><span class="lib-level__icon" aria-hidden="true">%s</span>'
                    '<div class="lib-level__text"><h3 class="lib-h3">%s</h3><p>%s</p>%s</div></li>'
                    % (' lib-level--added' if added else '', i, s(ic), _e(name), _e(line),
                       '<p class="lib-level__tag"><span class="lib-tag lib-tag--brand">Added in Shorter Loop</span></p>' if added
                       else '<span class="lib-sr">Returned by OST-App.</span>'))
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-levels-h"><div class="lib-wrap lib-split lib-split--levels">'
            '<div class="lib-head"><h2 id="lib-levels-h" class="lib-h2">The tree, level by level</h2>'
            '<p class="lib-lede">An opportunity solution tree connects the outcome a team wants to change to the customer opportunities '
            'behind it. Under each opportunity sit the solutions that could meet it, and under each solution the experiments that test '
            'its assumptions. OST-App draws the top three levels. The fourth is the one that tells you which branch holds up.</p>'
            '<p class="lib-body">The shape exists so you can compare several solutions side by side. The risky assumptions then get '
            'tested with small experiments, before anyone writes production code.</p></div>'
            '<div class="lib-levels"><div class="lib-levels__bracket" aria-hidden="true"><span>Returned by OST-App</span></div>'
            '<ol class="lib-levels__list">%s</ol></div></div></section>' % ''.join(rows))


def _ost_draft(rel):
    steps = ['For each opportunity, capture several solution ideas. Don’t settle on the first one.',
             'Turn each idea into a testable hypothesis.',
             'Design an experiment that confirms or rules it out, with its success metric set before it starts.',
             'Score the solutions that survive with RICE: reach × impact × confidence ÷ effort.']
    return ('<section class="lib-band" aria-labelledby="lib-draft-h"><div class="lib-wrap">'
            '<h2 id="lib-draft-h" class="lib-h2">From draft to tested tree</h2>'
            '<div class="lib-split lib-split--why lib-split--draft"><div>'
            '<p class="lib-lede">A tree read from your website is built from what you say about your product. That makes it a quick '
            'first draft. It is also a set of guesses. In a working tree, opportunities are customer problems drawn from evidence, '
            'and your landing page is not evidence.</p>'
            '<p class="lib-body">The site can also be out of date. If the value proposition was written when the company started, '
            'the tree inherits it.</p>'
            '<figure class="lib-pull lib-pull--fig"><blockquote><p>“We believe that [action] will result in [outcome] because '
            '[reason].”</p></blockquote><figcaption>The hypothesis statement from the handbook’s experimentation template.</figcaption>'
            '</figure></div><div><p class="lib-body lib-body--first">Four steps turn the draft into a tree you can test:</p>'
            '<ol class="lib-numbered">%s</ol><p class="lib-source">From chapter 5 of the product leader’s handbook.</p>'
            '<p class="lib-more"><a class="lib-link" href="%s%s#5-discovery-frameworks">Read chapter 5: Discovery frameworks</a>'
            '<a class="lib-link" href="%sblog/your-business-model-canvas-is-outdated-here-s-how-to-fix-that/index.html">'
            'Your Business Model Canvas is outdated (8 min read)</a></p></div></div></div></section>'
            % (''.join('<li>%s</li>' % _e(x) for x in steps), rel, HB_HREF, rel))


def ost(main_el, rel):
    if main_el.find(cls='lt-hero') is None:
        return False
    h1, lede = _lt_hero(main_el)
    close = close_of(main_el)
    opp = ''.join('<li class="lib-ost__branch" style="--i:%d"><span class="lib-ost__node lib-ost__node--opp">Opportunity</span>'
                  '<span class="lib-ost__node lib-ost__node--sol">Solution</span></li>' % i for i in range(3))
    H = []
    H.append(
        '<section class="lib-hero lib-hero--graph" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<ul class="lib-facts"><li>Free</li><li>No signup</li><li>In seconds</li></ul>'
        '<div class="lib-hero__actions"><a class="btn btn--primary" href="#lib-ost-url">Try the preview</a></div></div>'
        '<div class="lib-hero__stage"><div class="lib-ost" data-lib-ost>'
        '<div class="lib-ost__in"><label for="lib-ost-url">Your website</label><div class="lib-ost__row">'
        '<input id="lib-ost-url" type="text" inputmode="url" autocomplete="off" spellcheck="false" placeholder="yourcompany.com">'
        '<button type="button" class="btn btn--primary btn--sm" data-lib-ost-go>Show the shape</button></div>'
        '<ul class="lib-ost__reads" aria-label="What it reads from the site"><li>Value proposition</li><li>Segments</li><li>Features</li></ul></div>'
        '<div class="lib-ost__tree"><span class="lib-ost__node lib-ost__node--root"><span class="lib-ost__kind">Outcome</span>'
        '<span class="lib-ost__site" data-lib-ost-site>yourcompany.com</span></span><ol class="lib-ost__branches">%s</ol></div>'
        '<p class="lib-ost__note" role="status">A preview of the shape it returns. Nothing is read or sent from this page.</p></div></div>'
        '</div></section>' % (crumb(rel, [('Labs', 'labs/index.html')], 'OST-App'), _e(h1), _e(lede), opp))
    ins = [('Value proposition', 'What your site promises'), ('Segments', 'Who it is for'), ('Features', 'What you ship')]
    outs = [('Outcome', 'The root of the tree'), ('Opportunities', 'The needs worth solving'), ('Solutions', 'What could meet them')]
    H.append(
        '<section class="lib-band" aria-labelledby="lib-io"><div class="lib-wrap lib-split lib-split--io">'
        '<div class="lib-head"><h2 id="lib-io" class="lib-h2">What goes in, what comes out</h2>'
        '<p class="lib-lede">Enter your URL and AI turns your value proposition, segments and features into an Opportunity Solution Tree (OST).</p></div>'
        '<div class="lib-io"><div class="lib-io__col"><p class="lib-covers__h">Read from your site</p><ul>%s</ul></div>'
        '<span class="lib-io__arrow" aria-hidden="true">%s</span>'
        '<div class="lib-io__col lib-io__col--out"><p class="lib-covers__h">Returned as a tree</p><ul>%s</ul></div></div></div></section>'
        % (''.join('<li><strong>%s</strong></li>' % _e(a) for a, _b in ins), s('arrow-right'),
           ''.join('<li><strong>%s</strong></li>' % _e(a) for a, _b in outs)))
    H.append(_ost_levels())
    H.append(_ost_draft(rel))
    H.append(
        '<section class="lib-band lib-band--alt" aria-labelledby="lib-prod"><div class="lib-wrap lib-split lib-split--prod">'
        '<div><h2 id="lib-prod" class="lib-h2">In Shorter Loop, the tree keeps going</h2><p class="lib-body">%s</p>'
        '<p class="lib-body">In the product the same tree runs from objectives to opportunities, solutions and experiments, each '
        'scored where it sits. This is the FlowDesk demo product.</p>'
        '<p class="lib-body">Each card on the tree carries its numbers, and a tag that shows how much evidence is behind it. '
        'Opportunities are scored from three things:</p>'
        '<ul class="lib-ticks"><li>how many customers have the problem;</li><li>how much it hurts them;</li>'
        '<li>how much revenue sits behind it.</li></ul>'
        '<p class="lib-body">Revenue comes straight from the accounts: each feedback item carries the revenue of the customer who '
        'sent it. Solutions are scored with RICE, and the Confidence column is set by the evidence state, not typed in.</p>%s'
        '<p class="lib-more"><a class="lib-link" href="%scapabilities/strategize/index.html">How strategy works in Shorter Loop</a>'
        '<a class="lib-link" href="%sblog/product-strategy-framework-for-teams-who-want-to-build-with-confidence/index.html">'
        'Product strategy framework (16 min read)</a>'
        '<a class="lib-link" href="%s" target="_blank" rel="noopener">Open the FlowDesk demo product</a></p></div>%s</div></section>'
        % (_e(HONEST), legend(['Opportunity score: 280 for OPP-1, from spread (S), intensity (I) and value (V).',
                               'RICE: 60 for SOL-1, from reach, impact, confidence and effort.']),
           rel, rel, _a(demo.url('customer-support')),
           duo(rel, 'strategy-tree', 'Strategy builder', 'The strategy builder in the FlowDesk demo product: objectives branching '
               'into opportunities, solutions and experiments.', 'library-duo-tree', 830, 820, (470, 360, 1300, 1180),
               'One branch: the objective OBJ-1, the opportunity OPP-1 with its score of 280, the solution SOL-1 under it.',
               points=[(54.5, 55), (54.5, 94.5)])))
    H.append(_more_tools(rel, 'ost-app'))
    return finish(main_el, ''.join(H), close, 'lib--tool', js=True, rel=rel)


CAREER_AREAS = [
    ('Leadership impact and growth', 'trending-up', 'Your key moments, the wins and the setbacks, and how you handled them.'),
    ('Team development', 'users', 'The ways you supported other people’s growth, formal and informal.'),
    ('Personal development', 'book-open', 'The technical and leadership skills you built, and what built them.'),
    ('Energy and satisfaction', 'activity', 'What fueled you, and what drained you.'),
    ('Relationships and network', 'message-square', 'How your relationships with team members, peers, mentors and stakeholders changed.'),
    ('Growth edges', 'compass', 'The fears, challenges and dilemmas you are working through.'),
]


def _career_areas(rel):
    return ('<section class="lib-band lib-band--alt" aria-labelledby="lib-areas-h"><div class="lib-wrap lib-split lib-split--areas">'
            '<div><h2 id="lib-areas-h" class="lib-h2">Six areas to log</h2>'
            '<p class="lib-lede">Six things are easy to forget by review time. Log them as they happen.</p>'
            '<p class="lib-source">The list is from chapter 2 of the product leader’s handbook.</p>'
            '<p class="lib-more"><a class="lib-link" href="%s%s#2-personal-leadership-review">Read chapter 2: Personal leadership review</a></p></div>'
            '<ol class="lib-areas">%s</ol></div></section>'
            % (rel, HB_HREF, ''.join('<li><span class="lib-areas__icon" aria-hidden="true">%s</span><div><h3 class="lib-h3">%s</h3><p>%s</p></div></li>'
                                     % (s(ic), _e(n), _e(d)) for n, ic, d in CAREER_AREAS)))


def _career_win(rel):
    return ('<section class="lib-band" aria-labelledby="lib-win-h"><div class="lib-wrap lib-split lib-split--win">'
            '<div><h2 id="lib-win-h" class="lib-h2">Write the win with its number</h2>'
            '<p class="lib-lede">Give each win four numbers: the target, the result, the trend and the effect on the wider goal. '
            'The handbook’s annual review reads every metric this way.</p>'
            '<div class="lib-ba"><div class="lib-ba__card"><p class="lib-ba__label">Before</p>'
            '<p class="lib-ba__text">“Worked on reducing resolution time.”</p></div>'
            '<div class="lib-ba__card lib-ba__card--after"><p class="lib-ba__label">After (an example, with numbers from the FlowDesk demo product)</p>'
            '<p class="lib-ba__text">“Cut median time-to-resolution to 5.6 hours, down 0.3 hours on the previous period. Target: 4 hours.”</p></div></div>'
            '<p class="lib-body">The second version also admits the target is not reached yet. That is part of why it reads as true.</p>'
            '<p class="lib-body">Log how you got there as well. The handbook says the most valuable lessons often come less from the '
            'outcome than from how you handled the situation.</p></div>'
            '<div class="lib-win-fig">%s<p class="lib-cap">Each KPI on the home page shows its value, its change on the previous period, '
            'its target and its trend.</p></div></div></section>'
            % shot(rel, 'library-career-kpi', 'Home', 'A KPI widget on the home page of the FlowDesk demo product: KPI-13, median '
                   'time-to-resolution, at 5.6 hours, down 0.3 on the previous period, against a target of 4 hours, with its trend '
                   'from July to December.', 850, 530))


def _career_review(rel):
    fields = [('Proudest achievement', ''), ('Most important lesson', ''),
              ('What energized me', '“Customer discovery sessions, mentoring junior PMs”'),
              ('Growth edge', '“Saying no to stakeholders without damaging relationships”')]
    return ('<section class="lib-band" aria-labelledby="lib-review-h"><div class="lib-wrap lib-split lib-split--about">'
            '<div><h2 id="lib-review-h" class="lib-h2">From log to annual review</h2>'
            '<p class="lib-lede">At review time, the case needs a shape. The handbook’s personal annual review template gives it four '
            'fields. A log kept through the year fills them without a scramble.</p>'
            '<p class="lib-body">Chapter 2 of the handbook turns the review into a plan for next year.</p>'
            '<p class="lib-more"><a class="lib-link" href="%s%s#2-personal-leadership-review">Read chapter 2: Personal leadership review</a></p></div>'
            '<figure class="lib-form"><figcaption class="lib-form__title">Personal annual review</figcaption><dl class="lib-form__fields">%s</dl>'
            '<p class="lib-form__foot">Sample entries from the handbook.</p></figure></div></section>'
            % (rel, HB_HREF, ''.join('<div class="lib-form__row"><dt>%s</dt><dd%s>%s</dd></div>'
                                     % (_e(k), '' if v else ' class="lib-form__blank"', _e(v) if v else '<span class="lib-sr">Left blank</span>')
                                     for k, v in fields)))


def career(main_el, rel):
    if main_el.find(cls='lt-hero') is None:
        return False
    h1, lede = _lt_hero(main_el)
    close = close_of(main_el)
    H = []
    H.append(
        '<section class="lib-hero lib-hero--graph" aria-labelledby="lib-title"><div class="lib-wrap lib-hero__grid">'
        '<div class="lib-hero__text">%s<h1 id="lib-title" class="lib-hero__title">%s</h1><p class="lib-hero__lede">%s</p>'
        '<ul class="lib-facts"><li>Noom for PM career advancement</li></ul>'
        '<div class="lib-hero__actions"><a class="btn btn--primary" href="#lib-win">Log a win</a></div></div>'
        '<div class="lib-hero__stage"><div class="lib-wins" data-lib-wins>'
        '<div class="lib-wins__in"><label for="lib-win">Today’s win</label><div class="lib-ost__row">'
        '<input id="lib-win" type="text" autocomplete="off" maxlength="140" placeholder="What did you move today?">'
        '<button type="button" class="btn btn--primary btn--sm" data-lib-win-add>Log it</button></div></div>'
        '<div class="lib-wins__cols"><div class="lib-wins__col"><p class="lib-covers__h">1 · Track impact</p>'
        '<ol class="lib-wins__log" data-lib-win-log><li class="lib-wins__empty">Your wins appear here.</li></ol></div>'
        '<div class="lib-wins__col"><p class="lib-covers__h">2 · Identify patterns</p><ul class="lib-wins__pat" data-lib-win-pat>'
        '<li class="lib-wins__empty">The words you keep coming back to.</li></ul></div></div>'
        '<div class="lib-wins__case"><p class="lib-covers__h">3 · Build the case</p><p class="lib-wins__line" data-lib-win-case>Log two wins and the case starts writing itself.</p></div>'
        '<p class="lib-ost__note" role="status" data-lib-win-note>In your browser only. Nothing is saved or sent.</p></div></div>'
        '</div></section>' % (crumb(rel, [('Labs', 'labs/index.html')], 'Career OS'), _e(h1), _e(lede)))
    habits = [('Track impact', 'activity', 'Every day: the win, while it is still specific.'),
              ('Identify patterns', 'search', 'Across weeks: what keeps coming back.'),
              ('Build an undeniable case', 'file-text', 'At review time: a promotion-ready narrative, not a scramble.')]
    H.append(
        '<section class="lib-band" aria-labelledby="lib-habits"><div class="lib-wrap">'
        '<div class="lib-head"><h2 id="lib-habits" class="lib-h2">From daily wins to a promotion-ready narrative</h2>'
        '<p class="lib-lede">%s</p></div><ol class="lib-flow">%s</ol></div></section>'
        % (_e(lede), ''.join('<li class="lib-flow__step"><span class="lib-flow__icon" aria-hidden="true">%s</span><span class="lib-flow__n">Step %d</span>'
                             '<h3 class="lib-h3">%s</h3><p>%s</p></li>' % (s(ic), i, _e(t), _e(d)) for i, (t, ic, d) in enumerate(habits, 1))))
    H.append(_career_areas(rel))
    H.append(_career_win(rel))
    H.append(
        '<section class="lib-band lib-band--alt" aria-labelledby="lib-prod"><div class="lib-wrap lib-split lib-split--prod">'
        '<div><h2 id="lib-prod" class="lib-h2">Impact your team can point to</h2><p class="lib-body">%s</p>'
        '<p class="lib-body">In the product every version carries its outcome, so what shipped and what it changed sit side by side. '
        'This is the FlowDesk demo product.</p>'
        '<p class="lib-more"><a class="lib-link" href="%scapabilities/deliver/index.html">How delivery works in Shorter Loop</a>'
        '<a class="lib-link" href="%s" target="_blank" rel="noopener">Open the FlowDesk demo product</a></p></div>%s</div></section>'
        % (_e(HONEST), rel, _a(demo.url('customer-support')),
           _twin(rel, 'versions', 'Versions', 'Versions in the FlowDesk demo product: four active bets, the next release REL-46 and the '
                 'outcome of each version, light theme on one side of the seam and dark on the other.')))
    H.append(_career_review(rel))
    H.append(_more_tools(rel, 'career-os'))
    return finish(main_el, ''.join(H), close, 'lib--tool', js=True, rel=rel)
