"""/careers: live on shorterloop.com, but not in the copy (the sitemap does not list it and no page links to it).

Built after the page loop, like 404.html. Its words are the live page's (fetched 2026-12-13); the team, the
values and the faces come from the built About us page, so they stay the same as there. No role, perk or
fact is added that the live site does not state.
"""
import json
import os
import re
from html import escape

from . import dom
from . import icons as I

PAGE = '/careers'
URL = 'https://shorterloop.com/careers'
EMAIL = 'careers@shorterloop.com'
TITLE = 'Careers | Shorter Loop'
DESC = 'Join our team and help transform product management for teams worldwide.'
OG_IMAGE = 'https://shorterloop.com/og/image-7d561fcbac994f7a6de2eb088955e5a3535777e6-2400x1260-png.jpg'

# "Why Shorter Loop?": the live page's four points word for word, then four more from the company's employment
# terms. Each has an icon from the app's set.
PERKS = (('monitor', 'Remote-first', 'Work from anywhere in the world'),
         ('circle-dollar', 'Competitive pay', 'Salary + equity compensation'),
         ('shield-check', 'Health benefits', 'Comprehensive health coverage'),
         ('calendar', 'Paid time off', '25 days of leave a year, plus 14 days of paid sick leave'),  # was "Unlimited paid time off" on the live page; the employment terms say 25 + 14 (user, 2026-12-13)
         # From the company's own employment terms (2024), general policy only; nothing personal is used.
         ('trending-up', 'Reviews that pay off', 'Targets agreed at the start of each cycle, then reviewed for bonus and raises'),
         ('file-text', 'Work expenses covered', 'Reasonable costs of doing the job are paid back'),
         ('map', 'Help to relocate', 'If we agree you\u2019ll move for the role, we cover reasonable moving costs'),
         ('users', 'Parental leave', 'Maternity, miscarriage and adoption leave, as the law provides'),
         ('compass', 'Family holidays', 'The company offers family holidays'))  # the user, 2026-12-13: "company offer family holidays"

# The team's own photos (the user saved them from Shorter Loop's Glassdoor page, 2026-12-13). Shrunk to
# 720px on the long edge, WebP, with every bit of metadata (GPS included) dropped: assets/images/careers/.
PHOTOS = (('team-01.webp', 720, 458, 'The whole team in Shorter Loop shirts, hands up and cheering'),
          ('team-02.webp', 720, 480, 'Four team members outdoors in Shorter Loop shirts'),
          ('team-03.webp', 720, 480, 'Three team members on a wall with cups of tea'),
          ('team-04.webp', 720, 480, 'Three team members pointing at the logo on their shirts'),
          ('team-05.webp', 540, 720, 'The team out together at a cafe'),
          ('team-06.webp', 720, 480, 'A team member smiling, with the hills behind'),
          ('team-07.webp', 720, 480, 'Three team members side by side'),
          ('team-08.webp', 480, 720, 'Two team members sitting on a wall, one waving'),
          ('team-09.webp', 720, 480, 'A team member with a cup of tea'),
          ('team-10.webp', 720, 478, 'A Shorter Loop talk to a room of students'),
          ('team-11.webp', 720, 480, 'Two team members standing together outdoors'),
          ('team-12.webp', 480, 720, 'A team member sitting with a cup of tea'),
          ('team-13.webp', 720, 480, 'Two team members talking outdoors'),
          ('team-14.webp', 720, 480, 'Team members in Shorter Loop shirts, standing in a row'))


def prepare(shell, footer):
    """Before the pages are built: /careers is a page, and the footer's company column links to it."""
    shell.PAGE_PATHS.add(PAGE)
    for col in footer.get('columns', []):
        hrefs = [h.rstrip('/') for _, h in col['links']]
        if '/about-us' in hrefs and PAGE not in hrefs:
            col['links'].insert(hrefs.index('/about-us') + 1, ('Careers', PAGE))
            return


def _about(web2):
    """Faces, team and values from the built About us page (same depth as /careers, so paths carry over)."""
    path = os.path.join(web2, 'about-us', 'index.html')
    if not os.path.exists(path):
        return '', [], []
    t = open(path, encoding='utf-8').read()
    faces = re.search(r'<div class="pg-faces">.*?</div>', t, re.S)
    team = []
    for m in re.finditer(r'<article class="pg-member">.*?</article>', t, re.S):
        a = m.group(0)
        img = re.search(r'<img [^>]*>', a)
        name = re.search(r'pg-member__name">([^<]+)<', a)
        role = re.search(r'pg-member__role">([^<]+)<', a)
        if img and name:
            team.append((img.group(0), name.group(1), role.group(1) if role else ''))
    values = re.findall(r'<div role="rowheader"><h3>([^<]+)</h3>', t)
    return (faces.group(0) if faces else ''), team, values


OFFSITE = (('team-15.webp', 720, 480, 'The team in white Shorter Loop shirts, posing by a wall'),
           ('team-16.webp', 720, 480, 'Four team members in Shorter Loop shirts, striding along'),
           ('team-17.webp', 720, 480, 'Team members writing on big sheets of paper at an outdoor table'),
           ('team-18.webp', 720, 480, 'Team members working at outdoor tables on a hillside'),
           ('team-19.webp', 720, 480, 'Five team members in saris, smiling at the camera'),
           ('team-20.webp', 720, 480, 'Team members in saris, laughing together'),
           ('team-21.webp', 720, 480, 'A team member in a red T-shirt, mid-story'),
           ('team-22.webp', 720, 480, 'A team member in a red sari, laughing'),
           ('team-23.webp', 720, 480, 'Two team members writing on chart paper'),
           ('team-24.webp', 720, 480, 'Two team members sitting outdoors, one smiling at the camera'),
           ('team-25.webp', 720, 480, 'Two team members smiling by a building, holding chart paper'),
           ('team-26.webp', 480, 720, 'A team member holding a rolled-up sheet, mid-sentence'))


# One day in the hills (29 March 2024, by the camera's clock) in the order it happened, then a cafe and a talk.
# The two whole-team shots are the lead tiles: two tiles wide and two high.
ORDER = ('team-01', 'team-18', 'team-17', 'team-23', 'team-22', 'team-25', 'team-20', 'team-19', 'team-21',
         'team-26', 'team-24', 'team-15', 'team-16', 'team-06', 'team-04', 'team-14', 'team-13', 'team-03',
         'team-09', 'team-12', 'team-07', 'team-08', 'team-02', 'team-11', 'team-05', 'team-10')
LEAD = ('team-01', 'team-15')


def photos_html():
    """Life at Shorter Loop: the photos as small tiles, never shown big (the user's ask)."""
    by = {f[:-5]: (f, w, h, alt) for f, w, h, alt in PHOTOS + OFFSITE}
    assert sorted(ORDER) == sorted(by), 'every photo once'
    tiles = ''.join(
        '<li%s><img src="../assets/images/careers/%s" width="%d" height="%d" alt="%s" loading="lazy" decoding="async"></li>'
        % (' class="pg-careers__lead"' if k in LEAD else '', *by[k][:3], escape(by[k][3])) for k in ORDER)
    return ('<section class="section pg-band" aria-labelledby="careers-life"><div class="container">'
            '<header class="pg-head"><h2 class="display-headline hs__title" id="careers-life">Life at Shorter Loop</h2>'
            '<div class="lead"><p>Team days, talks, and a lot of tea.</p></div></header>'
            '<ul class="pg-careers__photos">%s</ul></div></section>') % tiles


def body(icons, web2):
    e = escape
    faces, team, values = _about(web2)
    mail = 'mailto:' + EMAIL
    perks = ''.join(
        '<li class="pg-careers__perk"><span class="pg-careers__icon">%s</span><h3>%s</h3><p>%s</p></li>'
        % (I.svg(icons, ic), e(h), e(p)) for ic, h, p in PERKS)
    team_html = ''
    if team:
        team_html = (
            '<section class="section pg-band pg-alt" aria-labelledby="careers-team"><div class="container">'
            '<header class="pg-head"><h2 class="display-headline hs__title" id="careers-team">Who you would work with</h2>'
            '<div class="lead"><p>A small team that builds, sells and supports Shorter Loop itself.</p></div></header>'
            '<div class="pg-team pg-team--portraits pg-careers__team"><ul class="pg-team__grid">%s</ul></div>'
            '<p class="pg-careers__more"><a href="../about-us/index.html">Read about the team and how we got here</a></p>'
            '</div></section>') % ''.join(
            '<li class="pg-member"><div class="pg-member__head"><div class="pg-member__photo">%s</div>'
            '<div><h3 class="pg-member__name">%s</h3><p class="pg-member__role">%s</p></div></div></li>'
            % (img, name, role) for img, name, role in team)
    values_html = ''
    if values:
        values_html = (
            '<section class="section pg-band" aria-labelledby="careers-values"><div class="container pg-careers__split">'
            '<header class="pg-head"><h2 class="display-headline hs__title" id="careers-values">What we hold ourselves to</h2>'
            '<div class="lead"><p>Each of these has cost us something. About us says what.</p></div></header>'
            '<ol class="pg-careers__values">%s</ol></div></section>') % ''.join(
            '<li>%s</li>' % v for v in values)
    return (
        '<section class="page-hero pg-careers__hero"><div class="container"><div class="page-hero__content">'
        '<h1 class="display-headline">Help us build the future of product management.</h1>'
        '<div class="page-hero__lead"><p>We’re looking for passionate people who want to make an impact.</p></div>'
        '%s</div></div></section>'
        # The honest state first: no open roles, and what to do instead.
        '<section class="section pg-band" aria-labelledby="careers-open"><div class="container">'
        '<div class="pg-careers__open">'
        '<div class="pg-careers__open-text"><p class="pg-careers__status"><span class="pg-careers__dot" aria-hidden="true"></span>'
        'Open positions</p>'
        '<h2 class="hs__title" id="careers-open">No open roles right now.</h2>'
        '<p>We still read every note. If you think you belong here, tell us why at '
        '<a href="%s">%s</a>.</p></div>'
        '<div class="pg-careers__open-act"><a class="btn btn--primary" href="#apply">%sWrite to us</a></div>'
        '</div></div></section>'
        '<section class="section pg-band pg-alt" aria-labelledby="careers-why"><div class="container">'
        '<header class="pg-head"><h2 class="display-headline hs__title" id="careers-why">Why Shorter Loop?</h2></header>'
        '<ul class="pg-careers__perks">%s</ul></div></section>'
        '%s'
        '%s%s'
        # Don't see your role? A note to careers@: written here, sent from the person's own email app.
        '<section class="section pg-band pg-alt pg-careers__apply" id="apply" aria-labelledby="careers-apply"><div class="container pg-careers__split">'
        '<header class="pg-head"><h2 class="display-headline hs__title" id="careers-apply">Don\u2019t see your role?</h2>'
        '<div class="lead"><p>We\u2019re always looking for talented people. Send us your resume and tell us how you can contribute.</p></div>'
        '<ol class="pg-careers__how"><li>Fill in the form.</li><li>Your email app opens with the message written, '
        'addressed to <a href="%s">%s</a>.</li><li>Attach your resume there, then send.</li></ol></header>'
        '<form class="pg-careers__form" data-w2-tool="careers-form" data-to="%s" action="%s?subject=Careers" '
        'method="post" enctype="text/plain" novalidate>'
        '<div class="pg-careers__row">'
        '<div class="pg-careers__field"><label for="careers-name">Your name</label>'
        '<input id="careers-name" name="name" type="text" autocomplete="name" required></div>'
        '<div class="pg-careers__field"><label for="careers-email">Your email</label>'
        '<input id="careers-email" name="email" type="email" autocomplete="email" required></div></div>'
        '<div class="pg-careers__field"><label for="careers-interest">What would you like to work on? <span class="pg-careers__opt">Optional</span></label>'
        '<input id="careers-interest" name="interest" type="text" autocomplete="organization-title"></div>'
        '<div class="pg-careers__field"><label for="careers-link">A link to your work <span class="pg-careers__opt">Optional</span></label>'
        '<input id="careers-link" name="link" type="text" inputmode="url" autocomplete="url" aria-describedby="careers-link-hint">'
        '<span class="pg-careers__hint" id="careers-link-hint">LinkedIn, GitHub, a portfolio or something you wrote</span></div>'
        '<div class="pg-careers__field"><label for="careers-message">Why Shorter Loop, and how could you contribute?</label>'
        '<textarea id="careers-message" name="message" rows="5" required></textarea></div>'
        '<div class="pg-careers__send"><button type="submit" class="btn btn--primary">%sWrite the email</button>'
        '<p class="pg-careers__note">Nothing is sent from this page. Your email app sends it.</p></div>'
        '<div class="pg-careers__status" data-careers-status role="status" hidden>'
        '<p><strong>Your email app should now show the message.</strong> Attach your resume, then send it to %s.</p>'
        '<p>Nothing opened? <button type="button" class="pg-careers__copy" data-careers-copy>Copy the message</button> '
        'and paste it into an email. <span data-careers-copied hidden>Copied.</span></p></div>'
        '</form></div></section>'
    ) % (faces, mail, EMAIL, I.svg(icons, 'mail'), perks,
         photos_html(), team_html, values_html, mail, EMAIL, EMAIL, mail, I.svg(icons, 'mail'), EMAIL)


def meta():
    tags = ('<meta name="description" content="{d}">'
            '<meta property="og:title" content="{t}"><meta property="og:description" content="{d}">'
            '<meta property="og:url" content="{u}"><meta property="og:site_name" content="Shorter Loop">'
            '<meta property="og:image" content="{i}"><meta property="og:type" content="website">'
            '<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{t}">'
            '<meta name="twitter:description" content="{d}"><meta name="twitter:image" content="{i}">'
            '<link rel="canonical" href="{u}">').format(t=escape(TITLE), d=escape(DESC), u=URL, i=OG_IMAGE)
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': 'https://shorterloop.com/'},
            {'@type': 'ListItem', 'position': 2, 'name': 'Careers', 'item': URL}]},
        {'@type': 'WebPage', '@id': URL, 'name': 'Careers', 'url': URL, 'description': DESC,
         'isPartOf': {'@id': 'https://shorterloop.com/#website'},
         'publisher': {'@id': 'https://shorterloop.com/#organization'}}]}
    return {'title': TITLE, 'tags': [n for n in dom.raw(tags) if not n.is_text], 'ld': [json.dumps(ld)]}


def write(render_page, about, web2, polish):
    """Write careers/index.html with About us's stylesheets (its classes are the ones this page reuses)."""
    icons = I.load(os.path.join(os.path.dirname(web2), 'frontend'))  # the app's icon set, as the build reads it
    css = about[2]['css'] if about else []
    html = render_page(PAGE, ('pg pg-careers-page', body(icons, web2)), meta(), ['careers-form'], css, [])
    html = polish.nofollow(html)
    dest = os.path.join(web2, 'careers', 'index.html')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'w', encoding='utf-8').write(html)
