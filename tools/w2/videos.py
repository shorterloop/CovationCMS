"""Videos: every video on the Shorter Loop YouTube channel, played in the page, never by sending people to youtube.com.

Runs after every other module (build.py, after FAQ.write):
- `write_page` writes /videos, all the channel's videos grouped by what they are for, with a filter and a search.
- `write` swaps the link cards the build made for embedded YouTube videos (`.w2-video`) for the player, adds a
  "See it in the app" band of the videos that fit a page (PLACES), and links each page's FAQ to the matching part
  of the help centre (help.shorterloop.com).
- `prepare` adds /videos to the page paths and the footer's Resources column; `menu` adds Videos and the help
  centre to the Resources menu's "Read" group (the header is web1's, copied word for word by shell.py).

The player (assets/js/tools/video.js, web2.css §20) is a picture and a play button until pressed, so a page loads
nothing from YouTube. Pressed on a published site, it loads youtube-nocookie.com's player in place and plays.
YouTube refuses to play inside a page opened from a file on disk (it needs the site's address, error 153), so
there the player says so and offers youtube.com instead of pretending.

The list comes from the channel's uploads (youtube.com/@ShorterLoop, 85 videos, 20 of them Shorts) plus the
strategy video the copy embeds (unlisted on the channel). Thumbnails are local copies in assets/images/videos/.
"""
import glob
import json
import os
import re
from html import escape

CHANNEL = 'https://www.youtube.com/@ShorterLoop'
HELP = 'https://help.shorterloop.com/'
PAGE = '/videos'
URL = 'https://shorterloop.com/videos'
TITLE = 'Videos | Shorter Loop'
DESC = 'Product tours, how-to guides, customer stories and events from the Shorter Loop channel, all playable here.'

# group key -> (heading, one line)
GROUPS = [
    ('tour', 'Product tours', 'What Shorter Loop does, from a two-minute overview to the full hour-long demo.'),
    ('howto', 'How-to guides', 'One task each: set it up, then use it.'),
    ('customers', 'Customer stories', 'Product leaders on how their teams use Shorter Loop.'),
    ('events', 'Events and roundtables', 'Recorded sessions with product leaders, investors and practitioners.'),
    ('shorts', 'Shorts', 'Under a minute each.'),
    ('prodeasy', 'From Prodeasy', 'Shorter Loop grew out of an earlier product called Prodeasy. These are its videos.'),
]
TOPICS = {'strategy': 'Strategy', 'discovery': 'Discovery', 'feedback': 'Feedback', 'roadmaps': 'Roadmaps',
          'delivery': 'Delivery', 'collaboration': 'Collaboration', 'integrations': 'Integrations',
          'admin': 'Admin and security'}

# (id, title as on YouTube, length, group, topic or None, Short?)
VIDEOS = [
    ('HDVptOauNew', 'Your Entire Product Strategy in One View — Strategy Builder in Shorter Loop', '4:45', 'tour', 'strategy', False),
    ('A8dY0fh-K1k', 'Break your strategy down to features.', None, 'tour', 'strategy', False),
    ('KEYN79zmbMQ', 'Shorter Loop Just Got Smarter — Board Views, Hierarchy & UI Upgrades', '5:35', 'tour', None, False),
    ('-CTfI4FfO6w', 'Unveiling Shorter Loop - The Complete On-Demand Demo for Scaleups and Enterprises', '1:00:30', 'tour', None, False),
    ('1lRT5cXUmSg', 'Shorter Loop: Revolutionize Your End-to-End Product Management Game', '4:04', 'tour', None, False),
    ('5Er-QHMELoM', 'Scale Faster with Shorter Loop: All-in-One Product Management for Rapid, Data-Driven Growth', '1:11', 'tour', None, False),
    ('bd_kPraMpak', 'AI in Action: How Shorter Loop 2.0 Redefines Product Management', '0:33', 'tour', None, False),
    ('vRDl9Lb52Hk', 'Craft Winning Strategies with Shorter Loop’s Strategize Capability', '0:51', 'tour', 'strategy', False),
    ('ZYsUqVxri1Q', "Discover your Product's full potential in Shorter Loop | New and Upgraded", '0:51', 'tour', 'discovery', False),
    ('pO9jnWwOMW0', 'Simplify Product Backlog and Task Prioritization to Deliver Faster', '0:51', 'tour', 'delivery', False),
    ('VlQGluqSpns', "From Idea to Launch: A Guided Tour of Shorter Loop's Discovery Process", '0:30', 'tour', 'discovery', False),
    ('dQVbpmd_zUk', 'Measure and Learn with Shorter Loop: A Comprehensive Dashboard for Deep Analytics', '0:22', 'tour', None, False),
    ('vsPtgFdaQJA', 'Shorter Loop Wiki: Master Your Product Development Journey', '0:17', 'tour', 'collaboration', False),
    ('K_AauA9hrA0', 'Shorter Loop', None, 'tour', None, False),

    ('_sHP9NkC0LQ', 'How to Use the Strategy Board for Effective Product Management', '1:27', 'howto', 'strategy', False),
    ('2-G8ShnsuzM', 'Test, Learn, and Build with Detailed Experiments in Strategy Board', '0:53', 'howto', 'strategy', False),
    ('TMRrvKOiLYU', 'How-to Create the Product Vision', '0:47', 'howto', 'strategy', False),
    ('4cfdjO1qLtk', 'Discover the Future of Product Vision with Shorter Loop - How-To Video on Product Vision Canvas', '0:39', 'howto', 'strategy', False),
    ('9Qa_WnZKgi0', 'How to Create the Business Model', '1:00', 'howto', 'strategy', False),
    ('3stTUWWJYr0', "Create Your Business Blueprint and Flawless GTM with Shorter Loop's Business Model", '0:52', 'howto', 'strategy', False),
    ('prEjgcmIY54', 'How to Build the Value Proposition', '0:50', 'howto', 'strategy', False),
    ('YiCSRcnbzRs', 'Communicate the Unique Benefits of your Product with Shorter Loop: How-To Video on Value Proposition', '0:48', 'howto', 'strategy', False),
    ('CvFc55STfAY', 'How do I create a new User Persona from scratch in Shorter Loop?', '0:59', 'howto', 'discovery', False),
    ('VU52gandzyQ', 'How-to Create the Personas', '0:51', 'howto', 'discovery', False),
    ('1iS-C9oRfT0', 'Create Powerful Personas with Integrated Value Propositions in Shorter Loop', '0:25', 'howto', 'discovery', False),
    ('y3Cy9lhNw-A', 'Segment, Analyze, and Create Perfect User Personas for Clearer Strategies', '0:53', 'howto', 'discovery', False),
    ('DP25pgy5oFk', 'Unlocking the Magic of User Journey Maps with Shorter Loop', '0:36', 'howto', 'discovery', False),
    ('hHutaOOFK8Y', 'Bring Your Ideas To Life with Shorter Loop - How-To Video on Idea Manager', '0:45', 'howto', 'feedback', False),
    ('x0tDTy3Fky4', 'How-to Create User Segments and Steps to connect to Idea Manager Effortlessly', '0:51', 'howto', 'feedback', False),
    ('CvO-zErYCOE', 'How to Build Scalable Roadmaps in Shorter Loop', '8:15', 'howto', 'roadmaps', False),
    ('DC1bbMYBO74', 'Plan Roadmaps with Precision: Organize, Align, and Turn Strategies into Action', '0:17', 'howto', 'roadmaps', False),
    ('-TLRmH2H9Oo', 'Map Your Product’s Journey from Strategy to Execution with User Story Maps', '0:16', 'howto', 'roadmaps', False),
    ('KFL0g5T_XoU', 'How to create the Story Map', '0:44', 'howto', 'roadmaps', False),
    ('36IZNJbxVos', 'Master Agile Backlog Management in Minutes with Shorter Loop', '0:30', 'howto', 'delivery', False),
    ('GnxGWZ6MDik', 'How to Prioritize what to build next in your Product | Shorter Loop Prioritization Matrix', '0:28', 'howto', 'delivery', False),
    ('E8KS1seObsw', 'Learn how-to Collaborate Effortlessly in Real-time with Shorter Loop', '0:28', 'howto', 'collaboration', False),
    ('LEwsemB10b4', 'Collaborate & Track Changes Effortlessly with Shorter Loop’s Real-Time Version Control', '0:08', 'howto', 'collaboration', False),
    ('mK--jV_qhsI', 'How to Set Up 2-Way Jira Sync with Shorter Loop: Quick & Easy Guide!', '0:22', 'howto', 'integrations', False),
    ('PRMoZbJOnVs', 'Shorter Loop + HubSpot — One-Way Ticket Sync | Bring Support Tickets into Your Product Workflow', '1:36', 'howto', 'integrations', False),
    ('K7cU7RDtg80', 'Now connect any web based app with Shorter Loop through APIs and Webhooks', '0:29', 'howto', 'integrations', False),
    ('uzU7bA9kmE8', 'Shorter Loop Sign-in Security: Set Up 2FA, Passkeys & Sessions', '4:58', 'howto', 'admin', False),
    ('tSdWhg-Il74', 'How to set up Okta SSO for Shorter Loop (SAML 2.0)', '5:42', 'howto', 'admin', False),
    ('_t_2uxSOx4A', 'Frictionless Billing & Seat Management in Shorter Loop — Trial, Upgrade & Payments Explained', '5:10', 'howto', 'admin', False),

    ('AEMDCv5o_x8', 'Shorter Loop | Customer Speaks | Why CEO Camilla Ramberg Loves Shorter Loop?', '3:00', 'customers', None, False),
    ('XycLH6lN42g', 'Shorter Loop Customer Testimonials - USA, UK, EMEA, APAC, LATAM, India | Customer Success Story', '2:16', 'customers', None, False),
    ('eJ-fkxLFpKg', 'Anurag Khar (Partner KPMG) Shares Use Cases in Product Management | Shorter Loop CXO SummitJan292025', '9:22', 'customers', None, False),
    ('IqCPAWVTmRo', 'How Shorter Loop can Transform GupShup’s Product Management with Data', '1:02', 'customers', None, False),

    ('ONl08Ch0rxg', 'ShorterLoop.com | Wes Bush | Speaker| What should SaaS companies do 2 drive Product-Led Growth?', '21:22', 'events', None, False),
    ('An9vSTgbxck', 'Achieving Product Success with Continuous Discovery and Shorter Loop', '1:28:39', 'events', 'discovery', False),
    ('y4DBxie476M', 'Breaking the Silos: Why End to End Product Management Tool is Better than Point Based Product Man…', '1:44:08', 'events', None, False),
    ('rZoYVUpFNrA', 'Product Manager Interview Hacks: A Roundtable For Product Leaders', '1:55:35', 'events', None, False),
    ('ToF56sqW7IU', 'A Roundtable For Product Leaders: Product Manager Interview Hacks', '1:53:41', 'events', None, False),
    ('z3h5y4QSlu0', 'Teaser: Product Manager Interview Hacks, A Roundtable for Product Professionals', '0:57', 'events', None, False),
    ('8xUjTD6nByE', 'Virtual RoundTable | Recession Strategies for Product Leaders', '1:31:59', 'events', None, False),
    ('KgJpU6LsdEI', 'Virtual RoundTable | Recession Strategies for Product Leaders', '1:26:45', 'events', None, False),
    ('vDW0GlRO9-I', 'Webinar | Emotional Intelligence in Product & Project Management', '56:18', 'events', None, False),
    ('rQKnqAGxvAo', 'Shorter Loop | Dec 12 Global Event | Seize the Competitive Advantage by AI-Backed Product Management', '2:14:22', 'events', None, False),
    ('1ri_KPI0wt0', 'Seize the Competitive Advantage With AI-Backed Product Management', '2:36:25', 'events', None, False),
    ('q4yV5Ig3J7s', 'Seize the Competitive Advantage With AI-Backed Product Management', '2:16:04', 'events', None, False),
    ('GNx92l9JREU', 'Seize the Competitive Advantage With AI-Backed Product Management', '4:11', 'events', None, False),
    ('y08r3BBWV7E', 'Seize the Competitive Advantage With AI-Backed Product Management', '4:33', 'events', None, False),
    ('tHiTDqHuIaQ', 'Shorter Loop | Register Now: Dec 12th Event | Seize the Competitive Advantage with AI-Product Mgmt', '1:03', 'events', None, False),
    ('xPqDkQIJwJw', 'Master the Art and Science of Product Management', '0:21', 'events', None, False),

    ('OgSVPxUTjl4', 'Shorter Loop User Testimonial _Arindam Das Product Leader | 2025 | Customer Stories', '1:08', 'shorts', None, True),
    ('C2C6nZi0w2o', 'Shorter Loop User Testimonial_Archana Kamlakar | 2025 | Customer Stories', '2:41', 'shorts', None, True),
    ('fCfWOMoFK6w', 'Welcome Note by KPMG Partner, Anurag Khare|Shorter Loop Product Transformation CXO Event, Jan292025', '1:59', 'shorts', None, True),
    ('jkuFx1V0Kno', 'Minimize Risks with Continuous Discovery #shorts #productmanagement', '0:52', 'shorts', 'discovery', True),
    ('NUyguzHb0BQ', 'Basics of Continuous Discovery in Product Management #shorts   #productsuccess', '0:29', 'shorts', 'discovery', True),
    ('rDhLkoA-f20', 'How AI Enhances Theme Classification in Idea Manager #shorts #AI #Productivity', '0:44', 'shorts', 'feedback', True),
    ('IPKV6fPOPl0', 'Plan Your Time Intervals in Roadmap with Shorter Loop #Shorts #ProductManagement #RoadmapPlanning', '0:18', 'shorts', 'roadmaps', True),
    ('eb5o1NTXWis', 'How Shorter Loop Uses Analytics for Product Data Visualization #Shorts #Analytics #ProductManagement', '0:17', 'shorts', None, True),
    ('SLv_kyFT_Lo', 'How Shorter Loop Transforms Product Management #Shorts #ProductManagement #Agile #ShorterLoop', '0:54', 'shorts', None, True),
    ('17uae5rb0y8', 'Insatiable Curiosity Wins PMInterview #shorts #productmanager', '0:31', 'shorts', None, True),
    ('hY7BKd3o5sU', 'Learn why Communication is necessary for PM Interviews  #startup #productmanager #interview', '0:34', 'shorts', None, True),
    ('nxz6owLAJAw', 'Short-Term Tactics vs. Long-Term Goals in a Recession #shorts #productmanagement #recession', '0:48', 'shorts', None, True),
    ('FmDGa9kewx0', 'Shorter Loop Persona', '0:07', 'shorts', 'discovery', True),
    ('MjDA1v4W2J0', 'Shorter Loop', '0:08', 'shorts', None, True),
    ('58hCNsja_-o', '"May the festival of lights, Diwali, bring immense joy, prosperity, and success to one and all".', '0:07', 'shorts', None, True),
    ('2wGeilAOrww', 'Do you want to reduce uncertainty in your business or product development?- Prodeasy', '0:06', 'shorts', None, True),
    ('GlIDm3DA9Ao', 'Persona Spectrum - Prodeasy', '0:41', 'shorts', 'discovery', True),
    ('hv0fW_EzXzU', 'Prodeasy- All-in-One Product Management Platform.mp4', '0:35', 'shorts', None, True),
    ('OlABOQvIJzw', 'Prodeasy wishing Merry Christmas (Square).mp4', '0:13', 'shorts', None, True),
    ('LZo4w57Fpjg', 'Prodeasy wishing Merry Christmas.mp4', '0:13', 'shorts', None, True),

    ('Uk-DiXWhjow', 'Prodeasy Prodcast Episode 1 - Teresa Torres', '15:52', 'prodeasy', 'discovery', False),
    ('TzU3K3XkIAc', 'Persona Canvas – How To Make Better Decisions About Your Customers - Prodeasy', '3:12', 'prodeasy', 'discovery', False),
    ('FqAvSZcwj7s', 'A Product Management Platform for Teams of All Sizes - Prodeasy', '3:45', 'prodeasy', None, False),
]
BY_ID = {v[0]: v for v in VIDEOS}

# videos that stand in a page's own copy where it used to stream an mp4 (polish.py EMBEDS). They are on the channel
# but not in the /videos library: each belongs to its page. Same fields as VIDEOS; lengths from YouTube (2026-12-14).
EMBEDS = [
    ('5OFy25_LIgo', 'Booking Confirmation', '4:10', 'tour', None, False),
    ('NL6EwIf9ZkA', 'Product Strategy', '0:36', 'tour', 'strategy', False),
]
EMBED_BY_ID = {v[0]: v for v in EMBEDS}

# page -> (heading, the videos that fit, in order, [(help centre path, label)])
PLACES = {
    '/capabilities/strategize': ('See strategy in the app', ['HDVptOauNew', 'vRDl9Lb52Hk', '_sHP9NkC0LQ', '2-G8ShnsuzM', 'TMRrvKOiLYU'],
                                 [('strategize', 'Strategize'), ('strategy-builder-7805280f0', 'Strategy Builder'), ('objectives-4380283f0', 'Objectives'), ('product-vision-4142833f0', 'Product vision')]),
    '/capabilities/discover': ('See discovery in the app', ['VlQGluqSpns', 'ZYsUqVxri1Q', 'CvFc55STfAY', 'y3Cy9lhNw-A', 'DP25pgy5oFk'],
                               [('discover', 'Discover'), ('user-persona', 'Personas'), ('opportunities-4849534f0', 'Opportunities')]),
    '/capabilities/feedback': ('See feedback in the app', ['hHutaOOFK8Y', 'x0tDTy3Fky4', 'PRMoZbJOnVs'],
                               [('feedback-manager', 'Feedback Manager'), ('hubspot-integration', 'HubSpot integration')]),
    '/capabilities/roadmap': ('See roadmaps in the app', ['CvO-zErYCOE', 'DC1bbMYBO74', '-TLRmH2H9Oo', 'KFL0g5T_XoU'],
                              [('roadmaps-10645873f0', 'Roadmaps')]),
    '/capabilities/deliver': ('See delivery in the app', ['pO9jnWwOMW0', '36IZNJbxVos', 'GnxGWZ6MDik', 'mK--jV_qhsI'],
                              [('jira-integration', 'Jira integration'), ('capabilities', 'Capabilities')]),
    '/capabilities/collaboration': ('See collaboration in the app', ['E8KS1seObsw', 'LEwsemB10b4', 'vsPtgFdaQJA'],
                                    [('capabilities', 'Capabilities')]),
    '/capabilities/integrations': ('See the integrations in the app', ['mK--jV_qhsI', 'PRMoZbJOnVs', 'K7cU7RDtg80', 'tSdWhg-Il74'],
                                   [('product-integrations-4050515f0', 'Product integrations'), ('jira-integration', 'Jira'), ('hubspot-integration', 'HubSpot'), ('webhook-integration', 'Webhooks')]),
    '/capabilities': ('Watch Shorter Loop at work', ['HDVptOauNew', 'KEYN79zmbMQ', '-CTfI4FfO6w'],
                      [('getting-started', 'Getting started'), ('where-should-i-start-in-shorter-loop', 'Where to start')]),
    '/security': ('See the security settings', ['uzU7bA9kmE8', 'tSdWhg-Il74'],
                  [('security-11428143f0', 'Security'), ('two-factor-authentication-11428224f0', 'Two-factor authentication'), ('sso-saml-11428225f0', 'SSO with SAML')]),
    '/pricing': ('See billing and seats', ['_t_2uxSOx4A'],
                 [('how-do-i-increase-the-number-of-seats-on-my-subscription', 'Add seats'), ('account-settings', 'Account settings')]),
    '/demo': ('Watch the on-demand demo first', ['-CTfI4FfO6w', 'HDVptOauNew', 'KEYN79zmbMQ'],
              [('getting-started', 'Getting started')]),
}

PLAY = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5.5v13l11-6.5z" fill="currentColor"/></svg>')
EXT = ('<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
       'stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M15 3h6v6"/><path d="M10 14 21 3"/>'
       '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>')
SEARCH = ('<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
          'stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>')


def clean(title):
    """YouTube's title, read as a title: no hashtags or file names, and the site's punctuation (no dashes or bars)."""
    t = re.sub(r'\s*#\w+', '', title)
    t = re.sub(r'\.mp4$', '', t)
    t = re.sub(r'\s*_\s*', ': ', t).strip().strip('".').strip()
    t = re.sub(r'\s*\|\s*|\s+[—–-]\s+|-\s+(?=Prodeasy)|(?<=\?)-\s*|(?<=Prodeasy)-\s+', ' · ', t)
    t = re.sub(r'\s+', ' ', t).strip(' ·')
    t = re.sub(r'^(?:Shorter Loop|ShorterLoop\.com) · (?=.)', '', t)   # the channel's name before the title
    return t


def spoken(length):
    """'1:00:30' -> '1 hour', '4:45' -> '5 minutes', '0:22' -> '22 seconds' (for the play button's name)."""
    if not length:
        return ''
    parts = [int(p) for p in length.split(':')]
    s = parts[-1] + 60 * parts[-2] + (3600 * parts[0] if len(parts) == 3 else 0)
    if s >= 3600:
        h = round(s / 3600 * 2) / 2
        return '%s hour%s' % (('%g' % h), '' if h == 1 else 's')
    if s >= 60:
        m = round(s / 60)
        return '%d minute%s' % (m, '' if m == 1 else 's')
    return '%d seconds' % s


def player(vid, up, featured=False, picks=None, auto=False, title=None):
    """The player: the video's picture and a play button until pressed (video.js loads YouTube's player then).
    auto: on a published site it starts by itself, muted, while it is in view (video.js); title names it for people."""
    v = BY_ID.get(vid) or EMBED_BY_ID[vid]
    title, length, short = title or clean(v[1]), v[2], v[5]
    name = 'Play: %s%s' % (title, (' (%s)' % spoken(length)) if length else '')
    return ('<div class="w2-yt%s%s" data-w2-yt="%s" data-w2-yt-title="%s"%s>'
            '<button type="button" class="w2-yt__start" data-w2-part="video" aria-label="%s">'
            '<img class="w2-yt__img" src="%sassets/images/videos/%s.webp" alt="" loading="lazy" decoding="async" width="%d" height="%d">'
            '<span class="w2-yt__play" aria-hidden="true">%s</span>%s</button></div>') % (
        ' w2-yt--short' if short else '', ' w2-yt--feature' if featured else '', vid, escape(title),
        ' data-w2-yt-auto' if auto else '', escape(name), up, vid,
        360 if short else 640, 640 if short else 360, PLAY,
        '<span class="w2-yt__len" aria-hidden="true">%s</span>' % length if length else '')


def help_link(path, label):
    return ('<a class="w2-help" href="%s%s" target="_blank" rel="noopener">%s<span class="sr-only"> (help centre, opens in a new tab)</span>%s</a>'
            % (HELP, path, escape(label), EXT))


# ---- one page's band: the first video large, the rest as a playlist beside it ------------------------------------

def band(page, up):
    heading, ids, helps = PLACES[page]
    first = BY_ID[ids[0]]
    rows = ''.join(
        '<li><button type="button" class="w2-vlist__item" data-w2-yt-pick="%s" aria-pressed="%s">'
        '<span class="w2-vlist__thumb"><img src="%sassets/images/videos/%s.webp" alt="" loading="lazy" decoding="async" width="640" height="360">'
        '%s</span><span class="w2-vlist__text"><span class="w2-vlist__title">%s</span>%s</span></button></li>' % (
            i, 'true' if k == 0 else 'false', up, i,
            '<span class="w2-yt__len" aria-hidden="true">%s</span>' % BY_ID[i][2] if BY_ID[i][2] else '',
            escape(clean(BY_ID[i][1])),
            '<span class="w2-vlist__meta">%s</span>' % spoken(BY_ID[i][2]) if BY_ID[i][2] else '')
        for k, i in enumerate(ids)) if len(ids) > 1 else ''
    side = ('<div class="w2-vband__side"><p class="w2-vband__label" id="vlist-%s">%d videos</p>'
            '<ol class="w2-vlist" aria-labelledby="vlist-%s">%s</ol></div>' % (_slug(page), len(ids), _slug(page), rows)) if rows else ''
    helps_html = ''.join('<li>%s</li>' % help_link(p, l) for p, l in helps)
    return ('<section class="section pg-band w2-vband" data-w2-tool="video" aria-labelledby="vband-%s">'
            '<div class="container"><div class="w2-vband__head"><p class="w2-vband__eyebrow">Videos</p>'
            '<h2 id="vband-%s" class="hs__title">%s</h2></div>'
            '<div class="w2-vband__grid%s"><div class="w2-vband__main">%s<p class="w2-vband__now" aria-live="polite">%s</p></div>%s</div>'
            '<div class="w2-vband__foot"><a class="w2-vband__all" href="%svideos/index.html">All %d videos</a>'
            '<span class="w2-vband__helps"><span class="w2-vband__helps-label">In the help centre:</span><ul>%s</ul></span></div>'
            '</div></section>') % (
        _slug(page), _slug(page), escape(heading), '' if rows else ' w2-vband__grid--one',
        player(ids[0], up, featured=True), escape(clean(first[1])), side, up, len(VIDEOS), helps_html)


def _slug(page):
    return re.sub(r'[^a-z0-9]+', '-', page.strip('/').lower()) or 'home'


def _depth(rel):
    return '../' * rel.count(os.sep)


def _main_span(html):
    a = html.find('<main')
    b = html.rfind('</main>')
    return a, b


def _insert_band(html, block):
    """Before the page's FAQ, else before its closing call to action, else at the end of <main>."""
    a, b = _main_span(html)
    m = re.search(r'<section class="[^"]*\bpg-faqx\b', html[a:b])
    if m:
        at = a + m.start()
    else:
        cands = [a + x.start() for x in re.finditer(r'<section class="[^"]*\b(?:final-cta|hs-cta|cta-section|pg-cta|cta)\b', html[a:b])]
        at = cands[-1] if cands else b
    return html[:at] + block + html[at:]


def _swap_cards(html, up):
    """The build's 'Watch the video on YouTube' link cards become players."""
    def sub(m):
        vid = m.group(1)
        return player(vid, up) if vid in BY_ID else m.group(0)
    return re.sub(r'<div class="w2-video" data-w2-video="([\w-]{11})">.*?</a></div>', sub, html, flags=re.S)


def _faq_help(html, page):
    """A page's FAQ ends with where to find more answers: the matching part of the help centre."""
    if page not in PLACES or 'w2-faq-help' in html:
        return html
    path, label = PLACES[page][2][0]
    note = ('<p class="w2-faq-help">More answers in the help centre: %s</p>' % help_link(path, label))
    return re.sub(r'(<header class="pg-faqx__head">.*?)(</header>)', lambda m: m.group(1) + note + m.group(2), html, count=1, flags=re.S)


def _script(html, up):
    tag = '<script src="%sassets/js/tools/video.js" defer></script>' % up
    if tag in html:
        return html
    new = re.sub(r'(<script src="(?:\.\./)*assets/js/components\.js" defer></script>)',
                 lambda m: m.group(1) + '\n  ' + tag, html, count=1)
    if tag not in new:
        raise SystemExit('videos.py: components.js is missing')
    return new


def write(web2):
    """After every other module: players in place of link cards, a band on each page in PLACES, FAQ help links."""
    done = []
    for path in glob.glob(os.path.join(web2, '**', 'index.html'), recursive=True):
        rel = os.path.relpath(path, web2)
        if rel.startswith(('assets' + os.sep, 'tools' + os.sep, 'docs' + os.sep)):
            continue
        page = '/' + os.path.dirname(rel).replace(os.sep, '/') if os.sep in rel else '/'
        page = page.rstrip('/') or '/'
        html = open(path, encoding='utf-8').read()
        up = _depth(rel)
        new = _swap_cards(html, up)
        if page in PLACES and 'w2-vband' not in new:
            new = _insert_band(new, band(page, up))
        new = _faq_help(new, page)
        if 'data-w2-yt' in new:  # a player the page builder put in (polish.EMBEDS) needs the script too
            new = _script(new, up)
        if new != html or page == PAGE:
            open(path, 'w', encoding='utf-8').write(new)
            done.append(page)
    return sorted(done)


# ---- /videos -----------------------------------------------------------------------------------------------------

def _card(v, up):
    vid, title, length, group, topic, short = v
    t = clean(title)
    return ('<li class="w2-vcard%s" id="v-%s" data-w2-vcard data-group="%s" data-topic="%s" data-find="%s">'
            '%s<div class="w2-vcard__text"><h3 class="w2-vcard__title">%s</h3>'
            '<p class="w2-vcard__meta">%s</p></div></li>') % (
        ' w2-vcard--short' if short else '', vid, group, topic or '', escape(t.lower()),
        player(vid, up), escape(t),
        ' · '.join(x for x in (TOPICS.get(topic, ''), spoken(length)) if x))


def page_body(up):
    counts = {g: sum(1 for v in VIDEOS if v[3] == g) for g, _, _ in GROUPS}
    shorts = counts['shorts']
    feature = 'uzU7bA9kmE8'  # the hero video: sign-in security (2FA, passkeys, sessions)
    chips = ''.join('<button type="button" class="sl-chip w2-vchip" data-w2-vfilter="%s" aria-pressed="%s">%s<span class="w2-vchip__n">%d</span></button>'
                    % (g, 'false', escape(h), counts[g]) for g, h, _ in GROUPS)
    sections = ''.join(
        '<section class="w2-vgroup w2-vgroup--%s" data-w2-vgroup="%s" aria-labelledby="vg-%s">'
        '<div class="w2-vgroup__head"><h2 id="vg-%s">%s</h2><p class="w2-vgroup__line">%s%s</p></div>'
        '<ul class="w2-vgrid%s">%s</ul></section>' % (
            g, g, g, g, escape(h), escape(line),
            ' <a href="%sabout-us/index.html">How Prodeasy became Shorter Loop</a>' % up if g == 'prodeasy' else '',
            ' w2-vgrid--shorts' if g == 'shorts' else '',
            ''.join(_card(v, up) for v in VIDEOS if v[3] == g))
        for g, h, line in GROUPS)
    fv = BY_ID[feature]
    return (
        '<section class="section pg-hero w2-vhero" data-w2-tool="video"><div class="container w2-vhero__grid">'
        '<div class="w2-vhero__text"><p class="pg-hero__overline">Resources</p>'
        '<h1>Videos</h1>'
        '<p class="w2-vhero__lede">Product tours, how-to guides, customer stories and recorded events from the Shorter Loop channel. Every one plays here.</p>'
        '<dl class="w2-vhero__stats"><div><dt>Videos</dt><dd>%d</dd></div><div><dt>Shorts</dt><dd>%d</dd></div>'
        '<div><dt>How-to guides</dt><dd>%d</dd></div></dl>'
        '<p class="w2-vhero__links"><a class="btn btn--secondary" href="%s" target="_blank" rel="noopener">Subscribe on YouTube<span class="sr-only"> (opens in a new tab)</span></a>'
        '<a class="btn btn--ghost" href="%s" target="_blank" rel="noopener">Help centre<span class="sr-only"> (opens in a new tab)</span></a></p></div>'
        '<figure class="w2-vhero__feature">%s<figcaption><span class="w2-vhero__kicker">Featured</span>%s</figcaption></figure>'
        '</div></section>'
        '<section class="section w2-vlib" data-w2-tool="video" data-w2-vlib aria-label="All videos"><div class="container">'
        '<div class="w2-vbar" role="search"><div class="w2-vbar__chips" role="group" aria-label="Show">'
        '<button type="button" class="sl-chip w2-vchip" data-w2-vfilter="" aria-pressed="true">All<span class="w2-vchip__n">%d</span></button>%s</div>'
        '<div class="w2-vbar__find"><label class="sr-only" for="vfind">Find a video</label>%s'
        '<input id="vfind" type="search" placeholder="Find a video" autocomplete="off" data-w2-vfind></div></div>'
        '<p class="w2-vcount" aria-live="polite" data-w2-vcount>Showing all %d videos</p>'
        '%s'
        '<div class="w2-vnone" data-w2-vnone hidden><p>No video matches that.</p>'
        '<button type="button" class="btn btn--secondary btn--sm" data-w2-vclear>Show all videos</button></div>'
        '</div></section>'
        '<section class="section pg-band w2-vhelp" data-w2-tool="video"><div class="container w2-vhelp__card">'
        '<div><h2>Prefer to read?</h2><p>The help centre has a step-by-step article for every part of the app: getting started, '
        'strategy, discovery, feedback, roadmaps, integrations, and account and security settings.</p></div>'
        '<p class="w2-vhelp__actions"><a class="btn btn--primary" href="%s" target="_blank" rel="noopener">Open the help centre<span class="sr-only"> (opens in a new tab)</span></a></p>'
        '</div></section>'
    ) % (len(VIDEOS), shorts, counts['howto'], CHANNEL, HELP, player(feature, up, featured=True), escape(clean(fv[1])),
         len(VIDEOS), chips, SEARCH, len(VIDEOS), sections, HELP)


def meta(dom):
    tags = ('<meta name="description" content="{d}">'
            '<meta property="og:title" content="{t}"><meta property="og:description" content="{d}">'
            '<meta property="og:url" content="{u}"><meta property="og:site_name" content="Shorter Loop">'
            '<meta property="og:type" content="website"><meta name="twitter:card" content="summary_large_image">'
            '<meta name="twitter:title" content="{t}"><meta name="twitter:description" content="{d}">'
            '<link rel="canonical" href="{u}">').format(t=escape(TITLE), d=escape(DESC), u=URL)
    items = [{'@type': 'VideoObject', 'name': clean(v[1]), 'description': clean(v[1]),
              'thumbnailUrl': 'https://shorterloop.com/assets/images/videos/%s.webp' % v[0],
              'embedUrl': 'https://www.youtube-nocookie.com/embed/%s' % v[0],
              'contentUrl': 'https://www.youtube.com/watch?v=%s' % v[0]} for v in VIDEOS]
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': 'https://shorterloop.com/'},
            {'@type': 'ListItem', 'position': 2, 'name': 'Videos', 'item': URL}]},
        {'@type': 'CollectionPage', '@id': URL, 'name': 'Videos', 'url': URL, 'description': DESC,
         'isPartOf': {'@id': 'https://shorterloop.com/#website'},
         'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(items),
                        'itemListElement': [dict(it, position=k + 1) for k, it in enumerate(items)]}}]}
    return {'title': TITLE, 'tags': [n for n in dom.raw(tags) if not n.is_text], 'ld': [json.dumps(ld)]}


def write_page(render_page, like, web2, dom, polish):
    """/videos, with the stylesheets of a built capability page (`like`), so its sections share their frame."""
    css = like[2]['css'] if like else []
    html = render_page(PAGE, ('pg pg-videos-page', page_body('../')), meta(dom), [], css, [])
    html = polish.nofollow(html)
    html = _script(html, '../')
    dest = os.path.join(web2, 'videos', 'index.html')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'w', encoding='utf-8').write(html)


# ---- before the pages are built: the page path, the footer and the Resources menu ---------------------------------

def prepare(shell, footer):
    shell.PAGE_PATHS.add(PAGE)
    for col in footer.get('columns', []):
        hrefs = [h.rstrip('/') for _, h in col['links']]
        if '/guides' in hrefs and PAGE not in hrefs:
            col['links'].insert(hrefs.index('/guides') + 1, ('Videos', PAGE))
            return


MENU_ICON_PLAY = ('<svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="3.5" y="5.5" width="17" height="13" rx="2"></rect>'
                  '<path d="M10.5 9.5v5l4-2.5z"></path></svg>')
MENU_ICON_HELP = ('<svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="8.5"></circle>'
                  '<path d="M9.8 9.6a2.3 2.3 0 0 1 4.4.9c0 1.6-2.2 2-2.2 3.3"></path><path d="M12 16.6v.1"></path></svg>')


def menu(block, href):
    """Videos and the help centre after 'Guides and templates' in the Resources menu (desktop panel and drawer)."""
    vids = escape(href(PAGE))

    def sub(m):
        li = m.group(0)
        if 'item__tile' in li:
            add = ('<li><a class="item" href="%s"><span class="item__tile">%s</span><span class="item__text"><span class="item__title">Videos</span>'
                   '<span class="item__desc">Tours, how-to guides and customer stories.</span></span></a></li>'
                   '<li><a class="item" href="%s" target="_blank" rel="noopener"><span class="item__tile">%s</span><span class="item__text">'
                   '<span class="item__title">Help centre<span class="sr-only"> (opens in a new tab)</span></span>'
                   '<span class="item__desc">Step-by-step help for every part of the app.</span></span></a></li>') % (
                vids, MENU_ICON_PLAY, HELP, MENU_ICON_HELP)
        else:
            add = ('<li><a class="item" href="%s"><span class="item__text"><span class="item__title">Videos</span></span></a></li>'
                   '<li><a class="item" href="%s" target="_blank" rel="noopener"><span class="item__text"><span class="item__title">Help centre'
                   '<span class="sr-only"> (opens in a new tab)</span></span></span></a></li>') % (vids, HELP)
        return li + add
    return re.sub(r'<li><a class="item" href="[^"]*guides[^"]*">.*?</a></li>', sub, block, flags=re.S)
