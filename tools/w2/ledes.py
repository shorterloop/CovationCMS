"""Short hero ledes on inner pages (the user, 2026-12-13: "hero sub heading lets make shorter not big everywhere").

Runs on each page's <main> before pages.apply, so the modules that build their own hero from the copy's lede
(discover.py, partner.py, paper.py) read the short one. Each rule names the start of a hero paragraph as the copy
has it and what replaces it: new words, or None to drop the paragraph. A rule that finds nothing is reported, never
silent. A note (the anonymized-example line) gets .page-hero__note and is set small.

The lines replaced here are listed under "hero_ledes_shortened" in tools/parity-exempt.json.
"""
import re

from w2 import dom

NOTE = 'note:'
DROP_PART = 'drop-part'  # (DROP_PART, start): drop the <br>-separated line of the paragraph that starts so  # a replacement that starts with this is set as the small note under the lede

ANON = NOTE + 'An anonymized example from a real customer workspace you can open and inspect.'

RULES = {
    'about-us': [
        # the line pages.py puts first ("We built Shorter Loop because…") stays the lede; Prodeasy is in the timeline
        ('Shorter Loop is a product integrity system for teams making decisions', None),
    ],
    'capabilities': [
        ('Shorter Loop keeps the reasoning behind product decisions connected',
         'See why each bet exists and how it turned out: Shorter Loop connects the reasoning from customer evidence through strategy to delivery.'),
    ],
    'capabilities/collaboration': [
        ('Shorter Loop keeps your documents, PRDs and whiteboards',
         'Documents, PRDs and whiteboards sit next to the strategy they belong to, and Sage checks what each one claims against your evidence.'),
        ('This page uses an anonymized example', ANON),
    ],
    'capabilities/deliver': [
        ('Once a team has chosen a solution',
         'Split each chosen solution into versions such as Pilot, Prove, Expand and Mature, then group versions into releases, each linked to the strategy it serves.'),
        ('Each release carries its own plan', None),
        ('This page uses an anonymized customer example',
         NOTE + 'An anonymized customer example. You can inspect the backlog scores, assumptions and decisions in the demo.'),
    ],
    'capabilities/discover': [
        ('Bring interviews, call recordings, surveys',
         'Bring interviews, calls, surveys, tickets and CRM notes into one place. Sage ties each claim to its source and flags research that changes a decision.'),
    ],
    'capabilities/integrations': [
        ('Your metrics sit in analytics and billing',
         'Bring in metrics, customer conversations and delivery work, and use them: live KPIs, feedback turned into opportunities, a synced backlog, and the evidence Sage checks claims against.'),
    ],
    'capabilities/roadmap': [
        ('Put objectives, opportunities, solutions, epics and features on one roadmap',
         'Objectives, opportunities, solutions, epics and features on one roadmap, each linked to the objective and the opportunity behind it.'),
        ('This page uses an anonymized customer example',
         NOTE + 'An anonymized customer example. You can inspect the theme, objective and delivery links in the demo.'),
    ],
    'capabilities/strategize': [
        ('In Shorter Loop, a strategy is a set of linked objects',
         'A strategy is a set of linked objects: an objective, its opportunities, their solutions and the experiments that test them. Sage drafts; your team decides.'),
        ('This page uses an anonymized example',
         NOTE + 'An anonymized example from a real customer workspace you can open and inspect. Its figures come from that workspace.'),
    ],
    'design-partner': [
        ('We’re choosing a small number of product teams',
         'We’re choosing a few product teams to run real work through Shorter Loop and find where it falls short.'),
        ('We aren’t looking for companies willing to say', 'We want teams willing to find where it doesn’t work.'),
        ('This is not a beta waitlist', 'Not a beta waitlist: a working relationship with the people building it.'),
    ],
    'how-you-work': [
        ('Every company decides in its own way',
         'Every company decides in its own way. Pick the one that sounds like yours and see how Shorter Loop fits on day one.'),
    ],
    'product-decision-failure-modes': [
        ('Product decisions often fail in recurring ways', None),
        ('Product decisions go wrong in the same 52 ways',
         'Product decisions go wrong in the same 52 ways. Here is each one, how to spot it in a brief, and what makes it likely.'),
    ],
    'product-integrity': [
        ('Product teams make decisions with incomplete information',
         'Product integrity keeps evidence, assumptions, decisions, delivery and outcomes connected, so teams can see why a bet was made and when to review it.'),
    ],
    'product-integrity-architecture': [
        ('You were probably sent here',
         'You were probably sent here to check whether this is real. Here is the mechanism, in order, with an example and its limits.'),
    ],
    'product-integrity-high-performing-organizations': [
        ('Product Integrity is our name for keeping the reasoning',
         'Product Integrity is our name for practices that strong product organizations already use. We did not invent them.'),
        ('Organizations with strong product disciplines', None),
    ],
    'sage': [
        ('Sage reads what your team already knows',
         'Sage reads what your team already knows, asks before reaching into anything new, and answers with the evidence attached. Watch it answer three real questions.'),
    ],
    'shorter-loop-return-on-investment': [
        ('This page puts a number on it',
         'Put a number on that wait: three steps, about five minutes, using numbers you already have.'),
    ],
    'solutions/connect-customer-evidence-to-decisions': [
        ('Customer evidence usually enters the organization',
         'Support tickets, sales calls, interviews, surveys and analytics stay connected to the opportunities and decisions they inform, so you can see what the evidence supports.'),
    ],
    'solutions/data-led': [
        ('Shorter Loop works with the analytics you already have',
         'Connect Amplitude, Mixpanel, PostHog or Pendo, and link every drop in a metric to what customers said about it.'),
    ],
    'solutions/engineering-led': [
        ('Shorter Loop works with teams where engineering drives',
         'Bring in your RFCs, design docs and customer feedback, and see which technical bets have a customer problem behind them.'),
    ],
    'solutions/enterprise-led': [
        ('Shorter Loop works with the way you run large accounts',
         'Connect your CRM, bring in QBR notes and contract commitments, and see which requests serve one account and which serve the whole base.'),
    ],
    'solutions/founder-led': [
        ('Shorter Loop works with the way your company decides today',
         'Upload the strategy memos and board decks you already have, and see which parts of the plan have evidence behind them.'),
    ],
    'solutions/keep-strategy-connected-to-delivery': [
        ('Objectives, opportunities, roadmap items, epics, and features often live',
         'Shorter Loop keeps objectives, opportunities, roadmap items, epics and features connected, so teams can see why work exists and whether it still serves the strategy.'),
    ],
    'solutions/know-what-changed-after-you-shipped': [
        ('Shipping tells you that work was completed',
         'Shipping tells you the work is done, not whether it worked. Shorter Loop keeps the objective, release, metrics and follow-up evidence together.'),
    ],
    'solutions/make-better-product-investments': [
        ('Most product investments are approved',
         'See what an investment depends on before committing capacity: Shorter Loop connects its objective, evidence, assumptions, expected value and delivery work.'),
    ],
    'solutions/product-agencies': [
        ('Shorter Loop works with the way agencies run projects',
         'Bring in the client’s brief and research, and see which requirements in the spec have evidence behind them before the build starts.'),
    ],
    'solutions/product-leaders': [
        ('Product leaders have to decide where to invest',
         'Decide where to invest, where to stop and where teams need help, from the reasoning behind the portfolio rather than status updates alone.'),
    ],
    'solutions/product-led-growth': [
        ('Shorter Loop works with the self-serve motion',
         'Connect your feedback, analytics and CRM, and see which requests come from accounts that pay, and which from accounts that never will.'),
    ],
    'solutions/product-managers': [
        ('Product managers move constantly between',
         'Customer evidence, opportunities, assumptions, roadmaps, PRDs and delivery stay connected, so you work from one context instead of rebuilding it each time.'),
    ],
    'solutions/product-ops': [
        ('Product Ops has to make product work coherent',
         'Make product work coherent across tools and teams, while every team keeps the specialist systems that already work for them.'),
    ],
    'solutions/product-teams': [
        ('Product work crosses functions',
         'Research, product, design and engineering each see the reasoning they need, without waiting for another handoff document.'),
    ],
    'solutions/sales-led': [
        ('Shorter Loop works with the way you sell today',
         'Connect your CRM and support tool, and see which requests come from customers who pay, renew and grow.'),
    ],
    'sales-led-teams': [
        ('Shorter Loop works with the way you sell today',
         'Connect your CRM and support tool, and see which requests come from customers who pay, renew and grow.'),
    ],
    # heroes that are not .page-hero__lead
    'org-chart': [
        ('Organizational structure affects who can set priorities',
         'Reporting lines, rewards, workload and decision rights shape which evidence reaches a decision and who can challenge it.'),
        ('When the same problem recurs across projects', None),
        ('This page describes six areas to examine',
         'Six areas to examine, the failures tied to each, and what to change, including where software helps and where it can’t.'),
    ],
    'failure-ontology': [
        # one paragraph in the copy, its three parts joined by <br>
        ('A weak product decision rarely appears from nowhere',
         'This catalog maps 52 recurring failure modes, from the conditions around a decision to the artifacts and consequences it leaves.'),
    ],
    'aha-alternative': [
        ('Nobody searches this phrase for an introduction to Aha',
         'The useful question isn’t what Aha! is. It’s whether you can keep the strategic structure that matters and lose the administration around it.'),
    ],
    'productboard-alternative': [
        ('Nobody searches this phrase to be talked out of it',
         'Skip the introduction. What you’re working out is whether moving is worth the disruption, and whether you’ll do this again in eighteen months.'),
    ],
    'jira-product-discovery-alternative': [
        ('Jira should remain the source of truth for delivery',
         'Jira stays the source of truth for delivery. The question is whether its idea-to-issue model covers the work before delivery and the learning after.'),
    ],
    'asana-alternative': [
        ('Most people who search this are comparing work management tools',
         'Asana is a work management tool, and we aren’t one. This page is for the narrower case: your product work lives there and has stopped working.'),
    ],
    'claude-shorter-loop-alternative': [
        # one paragraph of short lines joined by <br>: only the long middle line goes, the rest stay as written
        ('Half the teams we talk to', (DROP_PART, 'Claude can draft, analyse, summarise')),
    ],
    'compare': [
        ('The products below share features',
         'These products share features but are built around different ideas. Each comparison says where Shorter Loop is weaker and when switching isn’t worth it.'),
    ],
    'break-even': [
        ('We won’t quote anyone else’s price',
         'We won’t quote anyone else’s price. You have the invoice: put your number in and we’ll do the arithmetic in front of you.'),
    ],
    'labs': [
        ('Every tool here takes something a product team already believes',
         'Each tool takes something your team already believes and returns a figure you can argue with. Free, with nothing to install.'),
    ],
    'labs/forecast-wiz': [
        ('Build a revenue model out of connected nodes',
         'Build a revenue model from connected nodes, give every input a range, and run it 10,000 times for probabilities you can plan against.'),
    ],
    'labs/ost-app': [
        ('Stop staring at a blank whiteboard',
         'Enter your URL and AI turns your value proposition, segments and features into an Opportunity Solution Tree (OST) in seconds.'),
    ],
    'blog/categories/continuous-discovery': [
        ('Most teams discover customer needs at the start',
         'Discovery shouldn’t stop after kickoff. Practices for feedback, interviews, personas and Opportunity Solution Trees, all the way to decisions.'),
    ],
    'blog/categories/industry-perspectives': [
        ('Trends, benchmarks, conference guides',
         'Trends, benchmarks, conference guides and the voices worth following. Read it for context, not a checklist.'),
    ],
    'blog/categories/product-leadership': [
        ('Product management is a craft',
         'Product leadership is a different job from product management. Skills, habits and judgment for PMs who grow into leaders.'),
    ],
    'blog/categories/shorter-loop': [
        ('Product updates, feature deep-dives',
         'Product updates, feature deep-dives, honest comparisons and the thinking behind how we build Shorter Loop.'),
    ],
    'blog/categories/strategy-prioritization': [
        ('Strategy without prioritization is a wish list',
         'Strategy without prioritization is a wish list. Prioritization without strategy is busy work. Here is how to connect the two.'),
    ],
}

MISSES = []


def _norm(s):
    return re.sub(r'\s+', ' ', s.replace('’', "'").replace('‘', "'")).strip()


def apply(page, main_el):
    key = page.strip('/')
    rules = RULES.get(key)
    if not rules:
        return
    # a paragraph, or a lede written straight into its .page-hero__lead with no <p>
    ps = main_el.find_all(lambda n: n.tag == 'p' or (n.has_class('page-hero__lead') and n.find(tag='p') is None))
    for start, new in rules:
        want = _norm(start)
        hit = next((p for p in ps if _norm(p.text_content()).startswith(want)), None)
        if hit is None:
            MISSES.append((key, start))
            continue
        if new is None:
            hit.remove()
            continue
        if isinstance(new, tuple) and new[0] == DROP_PART:
            if not _drop_part(hit, _norm(new[1])):
                MISSES.append((key, new[1]))
            continue
        note = new.startswith(NOTE)
        if note:
            new = new[len(NOTE):]
            hit.add_class('page-hero__note')
        for c in list(hit.children):
            c.remove()
        for n in dom.raw(new):
            hit.append(n)


def _drop_part(p, want):
    """Remove the line of a <br>-joined paragraph that starts with want, with the <br> after it."""
    line, lines = [], []
    for c in list(p.children):
        line.append(c)
        if c.tag == 'br':
            lines.append(line)
            line = []
    lines.append(line)
    for ln in lines:
        words = _norm(''.join(c.text_content() for c in ln if c.tag != 'br'))
        if words.startswith(want):
            for c in ln:
                c.remove()
            return True
    return False


# ---- the page title's size step --------------------------------------------------------------------------------------
# Inner h1s take the home headline's type (web2.css section 18) at a size that suits their length: a title of up to
# 40 characters at the full size, 41 to 56 one step down (w2-h1--m), longer ones two steps (w2-h1--l). CSS cannot
# count characters, so the build writes the step on the h1. Runs over the built pages; running it again changes nothing.

H1_STEPS = ((56, 'w2-h1--l'), (40, 'w2-h1--m'))


def size_h1(web2):
    import glob
    import os
    done = 0
    for f in glob.glob(os.path.join(web2, '**', 'index.html'), recursive=True):
        rel = os.path.relpath(f, web2)
        if rel == 'index.html' or rel.split(os.sep)[0] in ('assets', 'tools', 'docs'):
            continue
        html = open(f, encoding='utf-8').read()
        a = html.find('<main')
        m = re.compile(r'<h1\b([^>]*)>(.*?)</h1>', re.S).search(html, a if a >= 0 else 0)
        if not m or 'hero__title' in m.group(1).split('class="')[-1].split('"')[0].split():
            continue
        from html import unescape
        n = len(_norm(unescape(re.sub(r'<[^>]+>', ' ', m.group(2)))))
        step = next((c for limit, c in H1_STEPS if n > limit), '')
        attrs = m.group(1)
        cm = re.search(r'\sclass="([^"]*)"', attrs)
        classes = [c for c in (cm.group(1).split() if cm else []) if c not in ('w2-h1--m', 'w2-h1--l')]
        if step:
            classes.insert(0, step)
        value = (' class="%s"' % ' '.join(classes)) if classes else ''
        attrs = (attrs[:cm.start()] + value + attrs[cm.end():]) if cm else attrs + value
        new = '<h1%s>%s</h1>' % (attrs, m.group(2))
        if new != m.group(0):
            html = html[:m.start()] + new + html[m.end():]
            open(f, 'w', encoding='utf-8').write(html)
            done += 1
    return done


# ---- hero eyebrows and two-part titles ------------------------------------------------------------------------------
# Owner, 2026-12-13: every inner hero opens like home's: a short mono line in brand colour above the h1 ("THE PRODUCT
# INTEGRITY SYSTEM"), and a title in two parts shows its second part on its own line in brand colour ("Ship good ones
# faster."). Pages that already carry a label above the title keep its words and take the same look. Blog posts keep
# their category and reading time, which already do the job. Runs over the built pages; running it again changes nothing.

EYEBROWS = {
    'about-us': 'About Shorter Loop',
    'aha-alternative': 'Aha! alternative',
    'asana-alternative': 'Asana alternative',
    'jira-product-discovery-alternative': 'Jira Product Discovery alternative',
    'productboard-alternative': 'Productboard alternative',
    'claude-shorter-loop-alternative': 'Shorter Loop with Claude',
    'shorter-loop-alternatives': 'Shorter Loop alternatives',
    'compare': 'Compare',
    'blog': 'Blog',
    'blog/authors': 'Our authors',
    'blog/authors/dinesh-rawat': 'Author',
    'blog/authors/kinshuk-kale': 'Author',
    'blog/categories/continuous-discovery': 'Blog category',
    'blog/categories/industry-perspectives': 'Blog category',
    'blog/categories/product-leadership': 'Blog category',
    'blog/categories/shorter-loop': 'Blog category',
    'blog/categories/strategy-prioritization': 'Blog category',
    'break-even': 'Pricing calculator',
    'capabilities': 'Capabilities',
    'capabilities/collaboration': 'Capabilities · Collaboration',
    'capabilities/deliver': 'Capabilities · Deliver',
    'capabilities/discover': 'Capabilities · Discover',
    'capabilities/feedback': 'Capabilities · Feedback',
    'capabilities/integrations': 'Capabilities · Integrations',
    'capabilities/roadmap': 'Capabilities · Roadmap',
    'capabilities/strategize': 'Capabilities · Strategize',
    'careers': 'Careers',
    'demo': 'Book a demo',
    'design-partner': 'Design partners',
    'failure-ontology': 'Product Integrity · Failure ontology',
    'guides': 'Guides and templates',
    'how-you-work': 'Solutions · How you work',
    'labs': 'Shorter Loop Labs',
    'labs/career-os': 'Labs · Career OS',
    'labs/forecast-wiz': 'Labs · Forecast Wiz',
    'labs/ost-app': 'Labs · Opportunity solution tree',
    'labs/strategy-prompts': 'Labs · Strategy prompts',
    'org-chart': 'Product Integrity · Org failure modes',
    'pricing': 'Pricing',
    'privacy-policy': 'Legal',
    'terms-and-conditions': 'Legal',
    'product-decision-failure-modes': 'Product Integrity · Decision failure modes',
    'product-integrity': 'Product Integrity',
    'product-integrity-architecture': 'Product Integrity · Architecture',
    'product-integrity-high-performing-organizations': 'Product Integrity in practice',
    'product-management': 'Product management',
    'resources': 'Resource hub',
    'sage': 'Sage · AI assistant',
    'sales-led-teams': 'Solutions · Sales-led',
    'shorter-loop-return-on-investment': 'Return on investment',
    'solutions/sales-led': 'Solutions · Sales-led',
    'solutions/data-led': 'Solutions · Data-led',
    'solutions/delivery-led': 'Solutions · Delivery-led',
    'solutions/engineering-led': 'Solutions · Engineering-led',
    'solutions/enterprise-led': 'Solutions · Enterprise-led',
    'solutions/founder-led': 'Solutions · Founder-led',
    'solutions/product-led-growth': 'Solutions · Product-led growth',
    'solutions/product-agencies': 'Solutions · For product agencies',
    'solutions/product-leaders': 'Solutions · For product leaders',
    'solutions/product-managers': 'Solutions · For product managers',
    'solutions/product-ops': 'Solutions · For product ops',
    'solutions/product-teams': 'Solutions · For product teams',
    'solutions/connect-customer-evidence-to-decisions': 'Solutions · By goal',
    'solutions/keep-strategy-connected-to-delivery': 'Solutions · By goal',
    'solutions/know-what-changed-after-you-shipped': 'Solutions · By goal',
    'solutions/make-better-product-investments': 'Solutions · By goal',
    'white-papers': 'White papers',
    'booking-confirmation': 'What to expect',
}
# labels already above a title: they keep their words and take the eyebrow's look
EXISTING_LABEL = re.compile(r'(<(?:p|span)\b[^>]*class=")((?:eyebrow|wpp-hero-label|pg-hero__overline)\b[^"]*)(")')
SPLIT = re.compile(r'^(.+?[.:?!])\s+(\S.*)$', re.S)


def _accent(inner):
    """The h1's second part in brand colour, when the title is plain text in two parts."""
    if '<' in inner:
        return inner
    m = SPLIT.match(inner.strip())
    if not m or len(m.group(2)) < 4:
        return inner
    return '%s <span class="w2-h1-accent">%s</span>' % (m.group(1), m.group(2))


def _is_post(key):
    return key.startswith('blog/') and not key.startswith(('blog/authors', 'blog/categories'))


def eyebrows(web2):
    import glob
    import os
    from html import escape
    h1_re = re.compile(r'<h1\b([^>]*)>(.*?)</h1>', re.S)
    done = 0
    for f in glob.glob(os.path.join(web2, '**', 'index.html'), recursive=True):
        rel = os.path.relpath(f, web2)
        if rel == 'index.html' or rel.split(os.sep)[0] in ('assets', 'tools', 'docs'):
            continue
        key = os.path.dirname(rel).replace(os.sep, '/')
        html = open(f, encoding='utf-8').read()
        a = max(html.find('<main'), 0)
        m = h1_re.search(html, a)
        if not m or re.search(r'class="(?:[^"]*\s)?hero__title[\s"]', m.group(1)):
            continue
        new = html[:m.start()] + '<h1%s>%s</h1>' % (m.group(1), _accent(m.group(2))) + html[m.end():]
        start, off = m.start(), max(a, m.start() - 900)
        before = new[off:start]
        if 'w2-eyebrow' not in before and not _is_post(key):
            if EXISTING_LABEL.search(before):
                before = EXISTING_LABEL.sub(lambda x: x.group(1) + x.group(2) + ' w2-eyebrow' + x.group(3), before, count=1)
                new = new[:off] + before + new[start:]
            elif key in EYEBROWS:
                new = new[:start] + '<p class="w2-eyebrow">%s</p>' % escape(EYEBROWS[key]) + new[start:]
        if new != html:
            open(f, 'w', encoding='utf-8').write(new)
            done += 1
    return done
