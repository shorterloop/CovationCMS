"""/security, redesigned: an open ledger of what is protected, how, and what isn't done yet.

pages.py renders the page from the mirror like any other; this module then swaps everything in <main>
above the closing call to action ("Questions about security or data?", which stays pages.py's) for the
new design. Every line of the mirror's copy is kept; the only wording change is the full stop the
mirror left off "...and what they send".

The page:
  hero        the title, and a live diagram of where your data goes (pulses run along the wires)
  track       the audits and hosting as stations on one line: in place, in progress, scheduled
  on-page nav a sticky row of links; the one for the section in view is marked (sec-page.js)
  residency   "Frankfurt" set large beside the three facts
  access      a giant 1: one person has production access
  protection  four controls as instrument tiles with a status light
  signin      how people sign in: 2FA, passkeys, SSO and the logs, each linked to its help article
  ai          three facts, and the MCP token drawn as a key card with its scopes
  others      who else touches your data: a table, stacked rows on phones
  yours       export, deletion, DPA
  gaps        what we don't have yet: an unticked checklist in dashed outline
  report      a form that writes the report as an email (mailto:): the address with a Copy button, the three things to include
"""
import os
import re
from html import escape as e

from w2 import icons as I

PAGE = '/security'
OUT = os.path.join('security', 'index.html')
MAIL = 'security@shorterloop.com'

# status words -> tone of the pill (and of the light on a tile)
TONES = {'In place': 'ok', 'Every plan': 'ok', 'Available': 'ok', 'Policy': 'ok',
         'In progress': 'wip', 'Scheduled': 'plan', 'Planned': 'plan', 'With the audit': 'plan',
         'SOC 2 Type II': 'info', 'Enterprise add-on': 'info', 'Disclosed': 'info',
         'Expected Q1 2027': 'wip', 'Not planned yet': 'none'}

TRACK = (  # in the order of the line: done, under way, next
    ('done', 'Hosting', 'Railway, Frankfurt', 'Railway holds SOC 2 Type II. Shorter Loop is not currently SOC 2 certified.', 'In place'),
    ('wip', 'SOC 2 Type I', 'Audit started November 2026', 'Expected in 8 to 12 weeks. Type II follows.', 'In progress'),
    ('wip', 'ISO 27001', 'Running alongside SOC 2', 'Running alongside SOC 2. We will publish the target date when it is confirmed.', 'In progress'),
    ('plan', 'Penetration test', 'Third-party, gray-box', 'Part of the audit work.', 'Scheduled'))

RESIDENCY = (
    ('Frankfurt, Germany', 'Every plan', 'Your data is stored in Railway’s Frankfurt region. EU data residency is included in the base price.'),
    ('Railway Inc. infrastructure', 'SOC 2 Type II', 'Railway runs the servers, databases and storage volumes. Their SOC 2 Type II report covers the infrastructure layer. It doesn’t cover our application, which is why we’re getting our own.'),
    ('Isolated region', 'Enterprise add-on', 'If you need your own isolated infrastructure or a different region, it’s available as an add-on because it costs us to run.'))

ACCESS = (
    ('One person has production access', 'In place', 'Production access is currently restricted to our CTO. Other team members use non-production environments and support tooling that does not require production-data access.'),
    ('Every code change is reviewed', 'In place', 'No change reaches our QA or production branches without an approved review.'),
    ('Roles inside Shorter Loop', 'Every plan', 'Products are access boundaries. People see the products they’ve been given access to.'))

PROTECTION = (
    ('lock', 'Encryption in transit and at rest', 'In place', 'Traffic to Shorter Loop uses TLS. Stored data is encrypted at rest.'),
    ('history', 'Daily backups', 'In place', 'Every database and storage volume is backed up every 24 hours.'),
    ('search', 'Vulnerability scanning', 'In place', 'We run automated vulnerability scans against the application ourselves. A third-party test is scheduled as part of the audit.'),
    ('git-branch', 'Code and secret scanning', 'In place', 'GitHub code scanning and secret protection run on our repositories, so known vulnerable patterns and leaked credentials are caught before release.'))

AI = (
    ('eye-off', 'Your data isn’t used to train models', 'Policy', 'Not ours, and not our AI provider’s.'),
    ('sparkles', 'Your data does reach an AI provider', 'Disclosed', 'When Sage reads a document or answers a question, the relevant text is sent to the model provider for processing. Every call goes through one gateway we run, so we know exactly which services make calls and what they send.'),
    ('settings', 'Sage only reads what you allow', 'In place', 'When you connect a tool over MCP (Model Context Protocol), you choose which of its functions Sage may call. Until you choose, the connection sits unused. Sage reads through these connections and never writes to your tools.'))
AGENTS = ('Agents write, and see little', 'In place', 'Tokens for our MCP server are write-only by default. Read access is granted per token. No token can read your evidence or Sage’s reasoning, and agents can’t change anything a person created.')
# the token card's scopes: each is a restatement of the sentence above, nothing more
SCOPES = (('Write', 'yes', 'On by default'), ('Read', 'ask', 'Granted per token'),
          ('Your evidence', 'no', 'Never'), ('Sage’s reasoning', 'no', 'Never'),
          ('Change what a person created', 'no', 'Never'))

OTHERS = (
    ('Railway Inc.', 'Hosting, databases, storage', 'All customer data, encrypted', 'Frankfurt, DE'),
    ('Anthropic', 'Runs the language models Sage uses', 'Text Sage sends for processing', 'US'),
    ('OpenAI', 'Runs the language models Sage uses', 'Text Sage sends for processing', 'US'),
    ('ZeptoMail (Zoho)', 'Sends notification and account email', 'Recipient address and message content', 'India'),
    ('Google Workspace', 'Our own company email', 'Only what you email us', 'US'))

YOURS = (
    ('download', 'Export any time', 'Every plan', 'Everything you put in, and everything Shorter Loop produced from it, can be exported whenever you want.'),
    ('trash-2', 'Deletion on request', 'Every plan', 'Ask and we delete your data, including backups once they expire.'),
    ('file-text', 'Data processing agreement', 'Available', 'We sign a DPA with any customer who asks, countersigned by our founder. We also answer reasonable procurement security questionnaires.'))

GAPS = (
    # was "Expected Q4 2026"; the audit began in November 2026 and takes 8 to 12 weeks (decided 2026-12-13)
    ('Expected Q1 2027', 'A SOC 2 or ISO 27001 report you can read', 'Both audits are under way. Until they finish, we can walk you through the controls on this page and answer a security questionnaire.'),
    ('With the audit', 'A third-party penetration test', 'Today we test ourselves. The external gray-box test is scheduled as part of the audit.'),
    ('Not planned yet', 'A bug bounty program', 'We don’t pay bounties. We do read every report sent to the address below and credit you if you’d like.'),
    ('Not planned yet', '24/7 security operations', 'We do not currently operate a 24/7 staffed security operations function.'),
    ('Planned', 'A trust center', 'One place to request policies, audit reports and the pen-test summary.'))

HELP = 'https://help.shorterloop.com/'
# How people sign in: from the Security section of the help centre (2FA and SSO, read 2026-12-13). Our words, their facts;
# each links to its article. No plan is named because the help centre names none.
SIGNIN = (
    ('Signing in', (
        ('Two-factor authentication', 'A second step at sign-in, so a stolen password alone gets nobody in.', 'two-factor-authentication-in-shorter-loop-2514602m0'),
        ('Authenticator apps', 'Codes from an app on your phone, new every 30 seconds.', 'set-up-an-authenticator-app-2514603m0'),
        ('Passkeys and security keys', 'Sign in without typing a password or a code.', 'sign-in-with-a-passkey-2514607m0'),
        ('Recovery codes', 'A way back in if you lose your phone, key or passkey device.', 'recovery-codes-2514605m0'))),
    ('For your company', (
        ('Single sign-on with SAML', 'Sign in with your work account through Okta, Microsoft Entra ID, OneLogin, Google Workspace or any SAML 2.0 provider. No Shorter Loop password; your IT team controls access.', 'single-sign-on-with-saml-2514738m0'),
        ('Two-factor for everyone', 'Admins can make two-factor required across the company.', 'require-two-factor-authentication-for-your-company-2514617m0'),
        ('A check on new browsers', 'Admins can ask for an email check when someone signs in from a new browser.', 'when-your-company-requires-two-factor-authentication-2514614m0'),
        ('Resetting a member\u2019s two-factor', 'Company owners, and our support team, can reset it for a member.', 'reset-a-members-two-factor-authentication-2514618m0'))),
    ('Keeping watch', (
        ('Your sessions', 'See where you\u2019re signed in, under My profile.', 'your-sessions-2514611m0'),
        ('Your security log', 'The last 90 days of sign-ins and security changes.', 'your-security-log-2514612m0'),
        ('Confirm it\u2019s you', 'Important changes ask you to prove it\u2019s you first.', 'confirm-its-you-2514609m0'),
        ('Security emails', 'Emails about your account\u2019s security. They can\u2019t be turned off.', 'security-emails-2514613m0'))))

NAV = (('residency', 'Data residency'), ('access', 'Access'), ('signin', 'Sign-in'), ('protection', 'Protection'), ('ai', 'AI'),
       ('others', 'Subprocessors'), ('yours', 'Your data'), ('gaps', 'Not yet'), ('report', 'Report'))


def pill(word):
    return '<span class="pg-sec-pill pg-sec-pill--%s">%s</span>' % (TONES.get(word, 'info'), e(word))


def head(sid, title, lede, eyebrow=None):
    return ('<header class="pg-head">%s<h2 class="display-headline hs__title" id="sec-%s-h">%s</h2>'
            '<div class="lead"><p>%s</p></div></header>') % (
        '<p class="eyebrow">%s</p>' % e(eyebrow) if eyebrow else '', sid, e(title), e(lede))


def section(sid, inner, alt=False, extra=''):
    return ('<section class="section pg-band%s pg-sec-sec%s" id="%s" aria-labelledby="sec-%s-h">'
            '<div class="container">%s</div></section>') % (' pg-alt' if alt else '', extra, sid, sid, inner)


def items(rows):
    return '<ul class="pg-sec-items">%s</ul>' % ''.join(
        '<li class="pg-sec-item"><div class="pg-sec-item__top"><h3>%s</h3>%s</div><p>%s</p></li>' % (e(t), pill(s), e(p))
        for t, s, p in rows)


def hero(ic):
    s = lambda n: I.svg(ic, n)
    node = lambda icon, name, meta, cls='': (
        '<div class="pg-sec-node%s"><span class="pg-sec-node__icon">%s</span>'
        '<span class="pg-sec-node__text"><span class="pg-sec-node__name">%s</span><span class="pg-sec-node__meta">%s</span></span></div>'
        % (cls, s(icon), e(name), e(meta)))
    flow = (
        '<div class="pg-sec-flow" role="group" aria-labelledby="sec-flow-title" data-sec-flow data-w2-tool="sec-page">'
        '<div class="pg-sec-flow__bar"><p class="pg-sec-flow__title" id="sec-flow-title"><span class="pg-sec-live" aria-hidden="true"></span>Where your data goes</p>'
        '<button type="button" class="pg-sec-flow__pause" data-sec-pause aria-pressed="false">'
        '<span class="pg-sec-flow__icon-pause">%s</span><span class="pg-sec-flow__icon-play">%s</span>'
        '<span class="sr-only" data-sec-pause-label>Pause the moving dots</span></button></div>'
        '<div class="pg-sec-flow__path">'
        '%s'
        '<div class="pg-sec-wire"><span class="pg-sec-wire__tag">%s TLS</span></div>'
        '<div class="pg-sec-node pg-sec-node--core"><div class="pg-sec-node__row"><span class="pg-sec-node__icon">%s</span>'
        '<span class="pg-sec-node__text"><span class="pg-sec-node__name">Shorter Loop</span><span class="pg-sec-node__meta">Railway · Frankfurt, DE</span></span>'
        '<span class="pg-sec-eu">EU</span></div>'
        '<ul class="pg-sec-node__facts"><li>%sEncrypted at rest</li><li>%sBacked up every 24 hours</li><li>%sOne person has production access</li></ul></div>'
        '<div class="pg-sec-fork" aria-hidden="true"><span></span><span></span></div>'
        '<div class="pg-sec-branches">'
        '<div class="pg-sec-branch"><p class="pg-sec-branch__head">%sOne gateway we run</p>'
        '<div class="pg-sec-branch__nodes">%s%s</div>'
        '<p class="pg-sec-branch__note">%sNot used to train models</p></div>'
        '<div class="pg-sec-branch"><p class="pg-sec-branch__head">%sAccount email</p>'
        '<div class="pg-sec-branch__nodes">%s</div></div>'
        '</div></div></div>') % (
        s('pause'), s('play'),
        node('users', 'Your team', 'In the browser'),
        s('lock'), s('database'), s('lock'), s('history'), s('key'),
        s('sparkles'), node('bot', 'Anthropic', 'US'), node('bot', 'OpenAI', 'US'), s('eye-off'),
        s('mail'), node('mail', 'ZeptoMail (Zoho)', 'India'))
    return (
        '<section class="page-hero pg-sec-hero" data-sec-enter><div class="container pg-sec-hero__grid">'
        '<div class="pg-sec-hero__copy"><p class="eyebrow">Trust &amp; Security</p>'
        '<h1 class="display-headline">What we protect, how we protect it, and <span class="text-ember">what we haven’t done yet.</span></h1>'
        '<p class="pg-sec-hero__lede">You’re trusting us with your strategy, your customers\' words and your numbers. Here are the controls we run, who else touches your data, and the gaps still open.</p>'
        '<p class="pg-sec-stamp">%sLast updated 8 December 2026 · next review when SOC 2 Type I completes</p>'
        '</div>%s</div></section>') % (s('clock'), flow)


def track():
    stops = ''.join(
        '<li class="pg-sec-stop pg-sec-stop--%s"><span class="pg-sec-stop__dot" aria-hidden="true"></span>'
        '<p class="pg-sec-stop__kicker">%s</p><h3>%s</h3><p>%s</p>%s</li>' % (st, e(k), e(t), e(p), pill(w))
        for st, k, t, p, w in TRACK)
    return ('<section class="section pg-band pg-alt pg-sec-trackband" aria-labelledby="sec-status-h"><div class="container">'
            '<h2 class="sr-only" id="sec-status-h">Audits and hosting</h2><ol class="pg-sec-track">%s</ol></div></section>') % stops


def nav():
    return ('<nav class="pg-sec-nav" aria-label="On this page" data-sec-nav><div class="container"><ul>%s</ul></div></nav>'
            % ''.join('<li><a href="#%s">%s</a></li>' % (i, e(t)) for i, t in NAV))


def body(ic):
    s = lambda n: I.svg(ic, n)
    residency = section('residency', (
        '<div class="pg-sec-split"><div class="pg-sec-split__lead">%s'
        '<div class="pg-sec-place" aria-hidden="true"><span class="pg-sec-place__pin"></span>'
        '<span class="pg-sec-place__city">Frankfurt</span><span class="pg-sec-place__meta">Germany · EU · every plan</span></div>'
        '</div>%s</div>') % (head('residency', 'Where your data lives', 'Customer application data is stored in the EU on every plan. AI processing is disclosed separately below.', 'Data Residency'), items(RESIDENCY)))
    access = section('access', (
        '<div class="pg-sec-split"><div class="pg-sec-split__lead">%s'
        '<div class="pg-sec-one" aria-hidden="true"><span class="pg-sec-one__n">1</span>'
        '<span class="pg-sec-one__label">%sperson with production access</span></div>'
        '</div>%s</div>') % (head('access', 'Who can see it', 'On our side, one person. On yours, whoever you decide.', 'Access'), s('key'), items(ACCESS)), alt=True)
    groups = ''.join(
        '<div class="pg-sec-group"><h3 class="pg-sec-group__title">%s</h3><ul class="pg-sec-links">%s</ul></div>' % (e(g), ''.join(
            '<li><a class="pg-sec-link" href="%s%s"><span class="pg-sec-link__text"><span class="pg-sec-link__name">%s</span>'
            '<span class="pg-sec-link__desc">%s</span></span><span class="pg-sec-link__go">%s</span></a></li>'
            % (HELP, slug, e(t), e(d), s('arrow-up-right')) for t, d, slug in rows)) for g, rows in SIGNIN)
    card = (
        '<div class="pg-sec-login" aria-hidden="true"><div class="pg-sec-login__head"><span class="pg-sec-login__mark">%s</span>Sign in to Shorter Loop</div>'
        '<ol class="pg-sec-login__steps"><li class="is-done"><span class="pg-sec-login__n">%s</span>Password or passkey</li>'
        '<li class="is-now"><span class="pg-sec-login__n">2</span>Code from your authenticator app</li></ol>'
        '<div class="pg-sec-login__code"><span>4</span><span>8</span><span>1</span><span class="is-caret"></span><span></span><span></span>'
        '<span class="pg-sec-login__timer"><span class="pg-sec-login__ring"></span>30s</span></div>'
        '<div class="pg-sec-login__alt"><span>%sUse a passkey</span><span>%sSingle sign-on</span></div></div>') % (
        s('shield-check'), s('check'), s('key-round'), s('users'))
    signin = section('signin', (
        '<div class="pg-sec-split pg-sec-split--signin"><div class="pg-sec-split__lead">%s%s</div>'
        '<div class="pg-sec-groups">%s</div></div>') % (
        head('signin', 'How people sign in', 'Two-factor, passkeys and single sign-on, and a log of recent sign-ins. Each links to its help article.', 'Account security'),
        card, groups))
    tiles = ''.join(
        '<li class="pg-sec-tile"><div class="pg-sec-tile__top"><span class="pg-sec-tile__icon">%s</span>'
        '<span class="pg-sec-light pg-sec-light--%s">%s</span></div><h3>%s</h3><p>%s</p></li>'
        % (s(icn), TONES[st], e(st), e(t), e(p)) for icn, t, st, p in PROTECTION)
    protection = section('protection', head('protection', 'How it’s protected', 'The controls we run today.', 'Data Protection')
                         + '<ul class="pg-sec-tiles">%s</ul>' % tiles, alt=True)
    ai_rows = ''.join(
        '<li class="pg-sec-item pg-sec-item--icon"><span class="pg-sec-item__icon">%s</span><div><div class="pg-sec-item__top"><h3>%s</h3>%s</div><p>%s</p></div></li>'
        % (s(icn), e(t), pill(st), e(p)) for icn, t, st, p in AI)
    scopes = ''.join(
        '<li class="pg-sec-scope pg-sec-scope--%s"><span class="pg-sec-scope__name">%s</span><span class="pg-sec-scope__val">%s</span></li>'
        % (k, e(n), e(v)) for n, k, v in SCOPES)
    token = (
        '<div class="pg-sec-token"><div class="pg-sec-token__bar"><span class="pg-sec-token__icon">%s</span>'
        '<span class="pg-sec-token__label">MCP server token</span><span class="pg-sec-token__mask" aria-hidden="true">sl_••••••••</span></div>'
        '<div class="pg-sec-item__top"><h3>%s</h3>%s</div><p>%s</p>'
        '<ul class="pg-sec-scopes" aria-label="What a token can do">%s</ul></div>') % (s('key-round'), e(AGENTS[0]), pill(AGENTS[1]), e(AGENTS[2]), scopes)
    ai = section('ai', head('ai', 'AI and your data', 'What Sage sends, where it goes, and what it can reach.', 'AI data implications')
                 + '<div class="pg-sec-ai"><ul class="pg-sec-items">%s</ul>%s</div>' % (ai_rows, token))
    rows = ''.join(
        '<tr><th scope="row">%s</th><td data-label="What they do for us">%s</td><td data-label="What they see">%s</td>'
        '<td data-label="Location"><span class="pg-sec-where">%s</span></td></tr>' % (e(a), e(b), e(c), e(d)) for a, b, c, d in OTHERS)
    others = section('others', head('others', 'Who else touches your data', 'The full list. It’s short on purpose.')
                     + '<div class="pg-sec-table"><table><thead><tr><th scope="col">Entity</th><th scope="col">What they do for us</th>'
                       '<th scope="col">What they see</th><th scope="col">Location</th></tr></thead><tbody>%s</tbody></table></div>' % rows, alt=True)
    cards = ''.join(
        '<li class="pg-sec-card"><span class="pg-sec-card__icon">%s</span><div class="pg-sec-item__top"><h3>%s</h3>%s</div><p>%s</p></li>'
        % (s(icn), e(t), pill(st), e(p)) for icn, t, st, p in YOURS)
    yours = section('yours', head('yours', 'Your data stays yours', 'Take it out or have it deleted whenever you want.')
                    + '<ul class="pg-sec-cards">%s</ul>' % cards)
    gaps = ''.join(
        '<li class="pg-sec-gap"><span class="pg-sec-gap__box" aria-hidden="true"></span><div class="pg-sec-gap__text"><h3>%s</h3><p>%s</p></div>%s</li>'
        % (e(t), e(p), pill(w)) for w, t, p in GAPS)
    gaps = section('gaps', head('gaps', 'What we don’t have yet', 'So you don’t have to find out in a procurement call.')
                   + '<ul class="pg-sec-gaps" aria-label="Not done yet">%s</ul>' % gaps, alt=True)
    report = section('report', (
        '<div class="pg-sec-split pg-sec-split--report"><div class="pg-sec-split__lead">%s</div>'
        '<form class="pg-sec-mail" data-w2-tool="sec-page" data-sec-report data-to="%s" action="mailto:%s?subject=Security%%20report" method="post" enctype="text/plain" novalidate>'
        '<div class="pg-sec-mail__row"><span class="pg-sec-mail__k">To</span><a class="pg-sec-mail__to" href="mailto:%s">%s</a>'
        '<button type="button" class="pg-sec-copy" data-sec-copy="%s">%s<span>Copy address</span></button></div>'
        '<p class="pg-sec-mail__copied" role="status" data-sec-copied></p>'
        '<div class="pg-sec-mail__body">'
        '<div class="pg-sec-row"><div class="pg-sec-field"><label for="sec-name">Your name <span class="pg-sec-opt">Optional</span></label>'
        '<input id="sec-name" name="name" type="text" autocomplete="name"></div>'
        '<div class="pg-sec-field"><label for="sec-email">Your email</label><input id="sec-email" name="email" type="email" autocomplete="email" required aria-describedby="sec-email-hint">'
        '<span class="pg-sec-hint" id="sec-email-hint">So we can reply and tell you when it\u2019s fixed</span></div></div>'
        '<div class="pg-sec-field"><label for="sec-where"><span class="pg-sec-num">1</span>What you found and where</label>'
        '<textarea id="sec-where" name="where" rows="3" required aria-describedby="sec-where-hint"></textarea>'
        '<span class="pg-sec-hint" id="sec-where-hint">The page, address or feature, and what goes wrong</span></div>'
        '<div class="pg-sec-field"><label for="sec-steps"><span class="pg-sec-num">2</span>Steps to reproduce it</label>'
        '<textarea id="sec-steps" name="steps" rows="4" required></textarea></div>'
        '<div class="pg-sec-field"><label for="sec-impact"><span class="pg-sec-num">3</span>What an attacker could do with it <span class="pg-sec-opt">Optional</span></label>'
        '<textarea id="sec-impact" name="impact" rows="3"></textarea></div>'
        '<label class="pg-sec-check" for="sec-credit"><input id="sec-credit" type="checkbox" name="credit" value="yes"><span>Credit me by name once it\u2019s fixed</span></label>'
        '<div class="pg-sec-send"><button type="submit" class="btn btn--primary">%sWrite the email</button>'
        '<p class="pg-sec-note">Nothing is sent from this page. Your email app sends it.</p></div>'
        '<div class="pg-sec-status" data-sec-status role="status" hidden><p><strong>Your email app should now show your report.</strong> Check it, then send it to %s.</p>'
        '<p>Nothing opened? <button type="button" class="pg-sec-copymsg" data-sec-copymsg>Copy the report</button> and paste it into an email. <span data-sec-copymsg-done hidden>Copied.</span></p></div>'
        '</div>'
        '<p class="pg-sec-mail__foot">%sWe reply within two working days. Please give us a chance to fix it before you publish.</p>'
        '</form></div>') % (head('report', 'Report a vulnerability', 'Or ask anything this page doesn\u2019t answer.'), MAIL, MAIL, MAIL, MAIL, MAIL, s('copy'), s('mail'), MAIL, s('clock')),
        alt=False)
    return hero(ic) + track() + nav() + residency + access + signin + protection + ai + others + yours + gaps + report


def write(web2):
    """Swap the mirror's body of security/index.html (written by the build a moment ago) for the new one."""
    path = os.path.join(web2, OUT)
    html = open(path, encoding='utf-8').read()
    # match <main ...> whatever classes it carries, and the closing call to action by its class
    m = re.search(r'<main\b[^>]*>', html)
    c = re.search(r'<section class="[^"]*\bpg-close\b[^"]*">', html)
    if not m or not c:
        raise SystemExit('security.py: <main> or the closing call to action is missing from ' + OUT)
    a, b = m.end(), c.start()
    ic = I.load(os.path.join(os.path.dirname(web2), 'frontend'))
    html = html[:a] + body(ic) + html[b:]
    tag = '<script src="../assets/js/tools/sec-page.js" defer></script>'
    if tag not in html:
        html = re.sub(r'(<script src="\.\./assets/js/components\.js" defer></script>)', r'\1\n  ' + tag, html, count=1)
    open(path, 'w', encoding='utf-8').write(html)
