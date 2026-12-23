"""Cookie consent: the banner, Google Consent Mode v2, and a cookie policy page written from the tools in use.

The banner appears when a tool that needs consent is set up in Analytics (or when "always show" is on). Nothing that
needs consent runs before the visitor agrees: analytics.py writes those tags as inert placeholders, and
/_cms/consent.js turns on the ones for the categories the visitor accepts.
"""
import hashlib
import json
import re

from features import _formkit as kit
from features import _themekit as tk
from features._formkit import esc

PERMS = {'consent.manage': 'Change the cookie banner and cookie policy'}
ROLE_PERMS = {'designer': {'consent.manage'}}

DESIGNS = [
    ('bar', 'Bottom bar', 'A full-width bar along the bottom.'),
    ('card', 'Corner card', 'A small card in a bottom corner.'),
    ('modal', 'Centered box', 'A box in the middle that asks before anything else.'),
    ('top', 'Top bar', 'A slim bar across the top.'),
    ('pill', 'Minimal pill', 'One short line with the two buttons.'),
]
DESIGN_IDS = [d[0] for d in DESIGNS]
CATEGORY_TEXT = {
    'necessary': ('Necessary', 'Needed for the site to work, such as remembering this choice. Always on.'),
    'preferences': ('Preferences', 'Remember settings like language or region.'),
    'analytics': ('Analytics', 'Help us understand how the site is used, so we can improve it.'),
    'marketing': ('Marketing', 'Measure ads and show you relevant ones on other sites.'),
}
DEFAULTS = {
    'enabled': True, 'alwaysShow': False, 'design': 'bar', 'corner': 'left', 'hideThemeNotice': True, 'reopenButton': True,
    'expiryDays': 180,
    'colors': {'bg': '', 'text': '', 'accent': '', 'accentText': ''},     # empty: the template's own colours and buttons
    'text': {'title': 'We value your privacy', 'body': 'We use cookies to understand how the site is used and to improve it. You choose which ones we may use.',
             'accept': 'Accept all', 'reject': 'Reject all', 'customise': 'Choose', 'save': 'Save my choices',
             'policy': 'Cookie policy', 'reopen': 'Cookie settings'},
    'categories': {k: {'label': v[0], 'description': v[1]} for k, v in CATEGORY_TEXT.items()},
    'policy': {'auto': True, 'footerLink': True, 'company': '', 'email': '', 'updated': '', 'extra': ''},
}
SETTINGS_DEFAULTS = {'consent': DEFAULTS}
POLICY_PATHS = ('cookie-policy/index.html', 'cookie-policy.html', 'cookies/index.html', 'cookies.html')


def ctx():
    return kit.ctx()


OLD_COLORS = {'bg': '#ffffff', 'text': '#111827', 'accent': '#111827', 'accentText': '#ffffff'}   # the defaults before "From your template"


def conf():
    c = kit.get_settings('consent', DEFAULTS)
    if {k: str(v).lower() for k, v in c['colors'].items()} == OLD_COLORS:      # never picked: follow the template
        c['colors'] = dict(DEFAULTS['colors'])
    return c


def cats_in_use():
    from features import analytics
    return analytics.categories_in_use()


def active():
    """The banner is on when consent is enabled and something needs it."""
    c = conf()
    return bool(c['enabled'] and (cats_in_use() or c['alwaysShow']))


def version(c=None):
    c = c or conf()
    used = cats_in_use()
    return hashlib.sha1(json.dumps([used, c['policy'].get('updated')]).encode()).hexdigest()[:8]


def policy_url():
    c = ctx()
    for rel in POLICY_PATHS:
        if (c.SITE / rel).exists():
            return clean_path(rel)               # clean addresses
    return '/cookie-policy/' if conf()['policy']['auto'] else ''


def config_for_page(env='preview'):
    c = conf()
    k = tk.get(ctx(), env)
    used = cats_in_use() or (['analytics'] if c['alwaysShow'] else [])
    cats = [{'id': 'necessary', 'label': c['categories']['necessary']['label'], 'description': c['categories']['necessary']['description'], 'locked': True}]
    cats += [{'id': k, 'label': c['categories'][k]['label'], 'description': c['categories'][k]['description']} for k in used]
    return {'v': version(c), 'days': int(c['expiryDays']), 'design': c['design'], 'corner': c['corner'], 'reopen': bool(c['reopenButton']),
            'text': c['text'], 'cats': cats, 'policy': policy_url(),
            'btn': {'main': tk.btn(k, 'primary'), 'choose': tk.btn(k, 'secondary')}}


def css():
    return kit.min_css(kit.asset('consent.css'))


def colors_css(c):
    """Only the colours someone picked: the rest stay the template's. A picked button colour paints the buttons even
    over the template's own button look (the person chose it)."""
    col = c['colors']
    names = {'bg': '--cmsc-bg', 'text': '--cmsc-text', 'accent': '--cmsc-accent', 'accentText': '--cmsc-accent-text'}
    own = ';'.join(f'{names[k]}:{v}' for k, v in col.items() if v and k in names)
    css = f'.cmsc,.cmsc-reopen{{{own}}}' if own else ''
    if col.get('accent'):
        css += ('.cmsc .cmsc__btn--main{background:var(--cmsc-accent);border-color:var(--cmsc-accent);color:var(--cmsc-accent-text)}'
                '.cmsc .cmsc__btn--choose{border-color:var(--cmsc-accent)}')
    elif col.get('accentText'):
        css += '.cmsc .cmsc__btn--main{color:var(--cmsc-accent-text)}'
    if col.get('text'):
        css += '.cmsc .cmsc__btn--choose{color:var(--cmsc-text);background:transparent}'
    return css


def default_snippet(v):
    """Google Consent Mode v2: everything denied until the visitor chooses; a saved choice is applied at once."""
    return ("<script data-cms-consent-default>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
            "gtag('consent','default',{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',analytics_storage:'denied',"
            "functionality_storage:'denied',personalization_storage:'denied',security_storage:'granted',wait_for_update:500});"
            "gtag('set','ads_data_redaction',true);gtag('set','url_passthrough',false);"
            "(function(){try{var s=JSON.parse(localStorage.getItem('cms-consent'));if(s&&s.v===" + json.dumps(str(v)) + "&&s.c){var c=s.c,g='granted',d='denied';"
            "gtag('consent','update',{analytics_storage:c.analytics?g:d,ad_storage:c.marketing?g:d,ad_user_data:c.marketing?g:d,"
            "ad_personalization:c.marketing?g:d,functionality_storage:c.preferences?g:d,personalization_storage:c.preferences?g:d});}}catch(e){}})();</script>")


def transform_html(text, rel, env, c):
    if not kit.is_page(rel, text):
        return text
    s = conf()
    if s['policy']['footerLink'] and policy_exists():
        text = footer_link(text, rel)
    if 'data-cms-consent-default' in text or not active():
        return text
    cfg = config_for_page(env)
    k = tk.get(ctx(), env)
    style = css() + colors_css(s)
    if s['hideThemeNotice']:
        style += '[data-part="cookie-notice"]{display:none!important}'
    text = kit.add_to_head(text, default_snippet(cfg['v']), first=True)
    text = tk.add_styles(text, k, f'<style data-cms-consent>{style}</style>')
    text = kit.add_to_head(text, f'<script type="application/json" id="cms-consent-config">{kit.json_script(cfg)}</script>'
                                 f'<script src="/_cms/consent.js" defer></script>')
    return text


# ================================================================ the cookie policy page

def main_open(tag):
    """The home page's own <main ...> tag (skip-link target and all) with our class added."""
    if re.search(r'\sclass=["\']', tag, re.I):
        return re.sub(r'(\sclass=["\'])', r'\1cmsp ', tag, count=1, flags=re.I)
    return tag[:-1] + ' class="cmsp">'


def shell(title, description, main_html):
    """A page in the site's own look: the head and the shared header and footer of the home page."""
    c = ctx()
    home = c.SITE / 'index.html'
    if not home.exists():
        return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<title>{esc(title)}</title><meta name="description" content="{esc(description)}"></head><body>{main_html}</body></html>')
    from features import _theme_posts
    t = _theme_posts.rooted(c.read(home), 'index.html')      # relative links are from the home page, not from ours
    head_m = re.search(r'<head\b[^>]*>(.*?)</head\s*>', t, re.S | re.I)
    head = head_m.group(1) if head_m else ''
    head = re.sub(r'<title>.*?</title>', f'<title>{esc(title)}</title>', head, flags=re.S | re.I)
    head = re.sub(r'<meta[^>]+name=["\']description["\'][^>]*>', f'<meta name="description" content="{esc(description)}">', head, flags=re.I)
    head = re.sub(r'<(?:link[^>]+rel=["\']canonical["\']|meta[^>]+property=["\']og:[^"\']+["\']|meta[^>]+name=["\']twitter:[^"\']+["\'])[^>]*>', '', head, flags=re.I)
    head = re.sub(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>.*?</script>', '', head, flags=re.S | re.I)
    hm, bm = re.search(r'<html\b[^>]*>', t, re.I), re.search(r'<body\b[^>]*>', t, re.I)
    html_open = hm.group(0) if hm else '<html lang="en">'
    body_open = bm.group(0) if bm else '<body>'
    body = t[bm.end():] if bm else t
    ms, me = re.search(r'<main\b[^>]*>', body, re.I), body.lower().rfind('</main')
    if ms and me > ms.end():
        # Keep everything around the home page's <main> (header, drawer, scrim, footer, scripts) and swap only its content.
        around = body[:ms.start()] + '\0' + body[me:]
        around = re.sub(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>.*?</script>', '', around, flags=re.S | re.I)
        b0, b1 = around.split('\0', 1)
        b1 = re.sub(r'^</main\s*>', '', b1, flags=re.I)
        return (f'<!doctype html>\n{html_open}<head>{head}</head>{body_open}{b0}'
                f'{main_open(ms.group(0))}{main_html}</main>{b1}')
    parts = c.find_parts(t)
    before, after = [], []
    for name, (s, e) in sorted(parts.items(), key=lambda x: x[1][0]):
        if 'cookie' in name:
            continue
        chunk = t[s:e]
        (after if re.search(r'foot', name, re.I) else before).append(chunk)
    scripts = ''.join(re.findall(r'<script\b[^>]*\ssrc=[^>]*>\s*</script>', body[body.rfind('</main') if '</main' in body else 0:], re.I))
    return (f'<!doctype html>\n{html_open}<head>{head}</head>{body_open}{"".join(before)}'
            f'<main class="cmsp">{main_html}</main>{"".join(after)}{scripts}</body></html>\n')


MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
BROWSERS = (('Chrome', 'https://support.google.com/chrome/answer/95647'),
            ('Safari', 'https://support.apple.com/guide/safari/manage-cookies-sfri11471/mac'),
            ('Firefox', 'https://support.mozilla.org/en-US/kb/clear-cookies-and-site-data-firefox'),
            ('Edge', 'https://support.microsoft.com/en-us/microsoft-edge/delete-cookies-in-microsoft-edge-63947406-40ac-c3b8-57b9-2a946a29ae09'))
PRIVACY_PATHS = ('privacy-policy/index.html', 'privacy/index.html', 'privacy-policy.html', 'privacy.html', 'legal/privacy/index.html')


def nice_date(v):
    """2026-12-15 as 15 December 2026."""
    m = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', v or '')
    return f'{int(m.group(3))} {MONTHS[int(m.group(2)) - 1]} {m.group(1)}' if m and 1 <= int(m.group(2)) <= 12 else (v or '')


def nice_days(n):
    n = int(n)
    months = round(n / 30.4)
    return f'{n} day{"" if n == 1 else "s"}' + (f' (about {months} months)' if months >= 2 else '')


def clean_path(rel):
    return '/' + rel[:-len('index.html')] if rel.endswith('index.html') else '/' + rel[:-5] + '/'


def policy_tools(s, company):
    """{category: [(name, who provides it, what it does, [(cookie, how long, what for)], privacy link)]}, the site's own
    parts included, so the page names everything the banner asks about."""
    from features import analytics
    out = {'necessary': [('This website', company, 'Remembers the choice you make about cookies, so we do not ask on every page.',
                          [('cms_consent', f'{s["expiryDays"]} days', 'Your choice, as a cookie'),
                           ('cms-consent', 'Until you clear it', 'Your choice and its date, kept in your browser (local storage)')], '')]}
    if ctx().settings().get('colourMode') == 'switch':
        out['necessary'].append(('Light or dark', company, 'Remembers whether you picked the light or the dark look.',
                                 [('cms-colour-mode', 'Until you clear it', 'The look you picked, kept in your browser (local storage)')], ''))
    try:
        from features import stats
        if stats.needs_consent():
            out['analytics'] = [('Visitor statistics', company, 'Counts visits, the pages people read and how fast they load. It starts only after you agree. '
                                 'We run it ourselves, and it does not store your IP address.', [], '')]
    except Exception:
        pass
    for t in analytics.active_tools():
        spec, o = analytics.TOOLS[t['type']], t.get('options') or {}
        if t['type'] == 'custom':
            row = (t['value'], o.get('provider') or '', o.get('purpose') or '', None, '')
        elif t['type'] == 'posthog' and o.get('cookieless'):
            row = (spec['name'], spec['provider'], spec['purpose'], [], spec['privacy'])
        else:
            row = (spec['name'], spec['provider'], spec['purpose'], [tuple(x) for x in spec['cookies']], spec['privacy'])
        out.setdefault(analytics.category(t), []).append(row)
    return out


def tool_html(name, provider, purpose, cookies, link):
    by = f' <span class="cmsp__by">by {esc(provider)}</span>' if provider else ''
    more = f' <a class="cmsp__a" href="{esc(link)}" rel="noopener">{esc(provider or name)} privacy policy</a>' if link else ''
    none = ' It sets no cookies.' if cookies == [] else ''
    text = f'{esc(purpose)}{none}{more}'.strip()
    table = ''
    if cookies:
        rows = ''.join(f'<tr><th scope="row">{esc(n) if " " in n else "<code>" + esc(n) + "</code>"}</th><td data-l="What for">{esc(why)}</td>'
                       f'<td data-l="Kept for">{esc(keep or "Varies")}</td></tr>' for n, keep, why in cookies)
        table = f'<table><thead><tr><th scope="col">Name</th><th scope="col">What for</th><th scope="col">Kept for</th></tr></thead><tbody>{rows}</tbody></table>'
    return f'<div class="cmsp__tool"><div class="cmsp__toolhead"><h4>{esc(name)}{by}</h4>{f"<p>{text}</p>" if text else ""}</div>{table}</div>'


def choice_panel(s, cats, k):
    """The banner's choices, on the page itself: assets/consent.js shows what is chosen now and saves changes."""
    opts = ''.join(
        f'<label class="cmsp__opt"><span><strong>{esc(c["label"])}</strong><small>{esc(c["description"])}</small></span>'
        f'<span class="cms-sw"><input type="checkbox" role="switch" data-cat="{esc(c["id"])}" disabled{" checked data-locked" if c.get("locked") else ""}><i></i></span></label>' for c in cats)
    main, other = tk.btn(k, 'primary'), tk.btn(k, 'secondary')
    tx = s['text']
    return (f'<div class="cmsp__panel" data-cms-consent-panel><p class="cmsp__status" data-status role="status">Turn on JavaScript to change your choice here.</p>'
            f'<div class="cmsp__opts">{opts}</div><div class="cmsp__acts">'
            f'<button type="button" class="cmsp__btn {esc(main)}" data-panel="accept">{esc(tx["accept"])}</button>'
            f'<button type="button" class="cmsp__btn {esc(main)}" data-panel="reject">{esc(tx["reject"])}</button>'
            f'<button type="button" class="cmsp__btn {esc(other)}" data-panel="save">{esc(tx["save"])}</button></div></div>')


def policy_page():
    from features import analytics
    c, s = ctx(), conf()
    k = tk.get(c)
    site = c.settings().get('siteName') or 'this site'
    p = s['policy']
    company = p.get('company') or site
    asks = active()
    cats = config_for_page()['cats'] if asks else []
    tools = policy_tools(s, company)
    if not asks:
        tools['necessary'] = tools['necessary'][1:]              # no banner: there is no choice to remember
    shown = [x for x in analytics.CATEGORIES if tools.get(x) or x in [y['id'] for y in cats]]
    kinds = []
    for cat in shown:
        tag = '<span class="cmsp__tag">Always on</span>' if cat == 'necessary' else \
            '<span class="cmsp__tag">Only if you agree</span>' + f'<span class="cmsp__tag" data-cms-consent-state="{cat}" hidden></span>' if asks else ''
        body = ''.join(tool_html(*x) for x in tools.get(cat, [])) or '<p>We use no tools of this kind at the moment.</p>'
        kinds.append(f'<div class="cmsp__kind"><div class="cmsp__kindhead"><h3 class="cmsp__h3">{esc(s["categories"][cat]["label"])}</h3>{tag}</div>'
                     f'<p>{esc(s["categories"][cat]["description"])}</p>{body}</div>')
    plain = ''
    try:
        from features import stats
        st = stats.conf()
        if st['enabled'] and st['envs'] and not stats.needs_consent():
            plain = '<p class="cmsp__kind">We also count visits to our pages. That works without cookies, and it does not store your IP address.</p>'
    except Exception:
        pass
    secs = []            # (id, heading, html)
    if asks:
        secs.append(('your-choice', 'Your choice', '<p>Choose which kinds of cookies we may use. You can change this at any time, and saying no does not '
                     'stop you from using the site.</p>' + choice_panel(s, cats, k)))
    secs.append(('cookies-we-use', 'Cookies we use', ('<p>These are the tools on this website, what each one is for, and the cookies it stores.</p>' + ''.join(kinds) + plain)
                 if kinds else '<p>This website has no tools set up that store cookies.</p>' + plain))
    secs.append(('what-cookies-are', 'What cookies are', '<p>A cookie is a small text file that a website saves in your browser. It lets the site remember something '
                 'between pages or visits. Some sites also keep information in the browser\u2019s local storage, which works in a similar way. On this page, '
                 '\u201ccookies\u201d means both.</p>'))
    if asks:
        secs.append(('how-long', 'How long we keep your choice', f'<p>We remember your choice for {esc(nice_days(s["expiryDays"]))} in the browser you made it in, then ask again. '
                     'We also ask again when we start using a new kind of cookie. On another browser or device, you choose again.</p>'))
    links = ', '.join(f'<a href="{u}" rel="noopener">{n}</a>' for n, u in BROWSERS[:-1]) + f' or <a href="{BROWSERS[-1][1]}" rel="noopener">{BROWSERS[-1][0]}</a>'
    secs.append(('browser', 'Delete or block cookies in your browser', f'<p>You can delete the cookies already stored, or block new ones, in your browser\u2019s settings. '
                 f'See the steps for {links}.</p>' + ('<p>Deleting cookies also deletes the choice you made here, so we ask you again.</p>' if asks else '')))
    if p.get('extra'):
        secs.append(('more', 'More about cookies on this site', f'<div class="cmsp__extra">{kit.clean_html(p["extra"], 20000)}</div>'))
    priv = next((clean_path(r) for r in PRIVACY_PATHS if (c.SITE / r).exists()), '')
    ask = []
    if p.get('email'):
        ask.append(f'Write to {esc(company)} at <a href="mailto:{esc(p["email"])}">{esc(p["email"])}</a>.')
    if priv:
        ask.append(f'Our <a href="{priv}">privacy policy</a> explains how we handle personal data.')
    if ask:
        secs.append(('questions', 'Questions', f'<p>{" ".join(ask)}</p>'))
    updated = nice_date(p.get('updated'))
    meta = f'<p class="cmsp__meta">Last updated <time datetime="{esc(p["updated"])}">{esc(updated)}</time></p>' if updated else ''
    body = ''.join(f'<section class="cmsp__sec" id="{i}"><h2 class="cmsp__h2">{h}</h2>{x}</section>' for i, h, x in secs)
    toc = ''.join(f'<li><a href="#{i}">{h}</a></li>' for i, h, _ in secs)
    lead = f'The cookies {esc(company)} uses on this website, what each one does, and how to choose which ones we may use.' if asks else \
        f'The cookies {esc(company)} uses on this website and what each one does.'
    main = (f'<div class="cmsp__wrap"><div class="cmsp__head"><h1 class="cmsp__h1">Cookie policy</h1><p class="cmsp__lead">{lead}</p>{meta}</div>'
            f'<div class="cmsp__cols"><div class="cmsp__body">{body}</div>'
            f'<nav class="cmsp__toc" aria-label="On this page"><p>On this page</p><ul>{toc}</ul></nav></div></div>')
    page = shell(f'Cookie policy · {site}', f'The cookies {site} uses, what each one does, and how to choose which ones we may use.' if asks
                 else f'The cookies {site} uses and what each one does.', main)
    return tk.add_styles(page, k, f'<style data-cms-policy>{kit.min_css(kit.asset("cookie-policy.css"))}</style>')


# ================================================================ the link to the policy in the site's footer

def policy_exists():
    """The site's own policy page, or the one written here: the page a link may point to."""
    s = conf()
    return any((ctx().SITE / r).exists() for r in POLICY_PATHS) or bool(s['enabled'] and s['policy']['auto'])


FOOT = re.compile(r'<(footer|div|section)\b(?=[^>]*\bdata-part=["\']?footer\b)[^>]*>|<(footer)\b[^>]*>', re.I)
SEP = r'(?:\s*(?:[|\u00b7\u2022/]|&middot;|&bull;|&#183;|&#8226;)\s*|\s*<span\b[^>]*>\s*(?:[|\u00b7\u2022/]|&middot;|&bull;)\s*</span>\s*)'


def footer_link(text, rel='', url=None, label=None, beside=()):
    """Put a link to the cookie policy in the page's footer, next to the privacy link, made like that link (its class, its
    list item, the mark between links). A footer that links to the policy already is left alone. url, label, beside: another
    page to link to instead, next to the last link whose address matches one of these patterns."""
    from features.sitelogo import _end_of
    url = policy_url() if url is None else url
    found = None
    for m in FOOT.finditer(text):
        end = _end_of(text, m.start(), (m.group(1) or m.group(2)).lower())
        if end > 0:
            found = (m.start(), end)
            if re.search(r'data-part', m.group(0), re.I):
                break
    if not url or not found:
        return text
    fs, fe = found
    foot = text[fs:fe]
    slug = re.escape(url.rstrip('/'))
    if re.search(rf'<a\b[^>]*\shref\s*=\s*["\']?(?:https?://[^/"\'\s>]+)?{slug}(?:/|\.html|/index\.html)?(?=["\'\s>#?])', foot, re.I):
        return text
    label = esc(conf()['text']['policy'] if label is None else label)
    here = ' aria-current="page"' if rel and clean_path(rel) == url else ''
    anchors = [(m.start(), m.end(), m.group(1)) for m in re.finditer(r'<a\b([^>]*)>(?:(?!</a\s*>).)*</a\s*>', foot, re.I | re.S)]
    by = lambda pat: [a for a in anchors if re.search(pat, (re.search(r'\shref\s*=\s*["\']?([^"\'\s>]*)', a[2], re.I) or [0, ''])[1], re.I)]
    near = next((x for x in (by(b) for b in beside) if x), None) or by(r'privacy|datenschutz|confidentialite|privacidad') or by(r'terms|legal|imprint|impressum|security|gdpr')
    if not near:
        box = f'<p class="cms-policy-link" style="margin:0;padding:1rem;text-align:center"><a href="{url}"{here}>{label}</a></p>'
        cut = foot.rfind('</')
        return text[:fs] + foot[:cut] + box + foot[cut:] + text[fe:]
    s, e, attrs = near[-1]
    keep = ''.join(f' {m.group(0).strip()}' for m in re.finditer(r'\s(?:class|style)\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>]+)', attrs, re.I))
    link = f'<a href="{url}"{keep}{here}>{label}</a>'
    li = re.search(r'<li\b[^>]*>\s*$', foot[:s], re.I)
    close = re.match(r'\s*</li\s*>', foot[e:], re.I)
    if li and close:                                             # a list: one more item like this one
        tag = re.sub(r'\s(?:id|aria-current)\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>]+)', '', li.group(0).strip(), flags=re.I)
        e += close.end()
        link = f'{tag}{link}</li>'
    sep = re.match(SEP, foot[e:]) or re.search(SEP + '$', foot[:s])
    gap = sep.group(0) if sep else (re.search(r'\s*$', foot[:s]).group(0) if s else '')
    return text[:fs] + foot[:e] + gap + link + foot[e:] + text[fe:]


def pages(c):
    if not conf()['enabled']:
        return {}
    out = {'_cms/consent.js': kit.min_js(kit.asset('consent.js'))}
    if conf()['policy']['auto'] and not any((c.SITE / r).exists() for r in POLICY_PATHS):
        out['cookie-policy/index.html'] = policy_page()
    return out


# ================================================================ admin API

def color(v, name):
    v = str(v or '').strip()
    if not v:
        return ''                     # the template's colour
    if not re.fullmatch(r'#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?', v):
        raise ValueError(f'{name}: write the colour like #111827')
    return v


def api_get(h, login):
    from features import analytics
    h.json({'settings': conf(), 'designs': [{'id': i, 'name': n, 'description': d} for i, n, d in DESIGNS], 'inUse': cats_in_use(),
            'active': active(), 'policyUrl': policy_url(), 'ownPolicy': any((ctx().SITE / r).exists() for r in POLICY_PATHS),
            'tools': [analytics.TOOLS[t['type']]['name'] if t['type'] != 'custom' else t['value'] for t in analytics.active_tools()],
            'config': config_for_page(), 'css': css() + colors_css(conf()), 'themeNotice': theme_notice(),
            'theme': tk.to_client(tk.get(ctx())), 'ownCss': css(), 'oldColors': OLD_COLORS})


def theme_notice():
    c = ctx()
    return any('data-part="cookie-notice"' in c.read(p) for p in c.walk(c.SITE, c.PAGE_EXT))


def api_save(h, login):
    b = h.body_json()
    s = conf()
    new = kit.deep_merge(s, {})
    new['enabled'] = bool(b.get('enabled', s['enabled']))
    new['alwaysShow'] = bool(b.get('alwaysShow', s['alwaysShow']))
    new['design'] = b.get('design') if b.get('design') in DESIGN_IDS else s['design']
    new['corner'] = 'right' if b.get('corner') == 'right' else 'left'
    new['hideThemeNotice'] = bool(b.get('hideThemeNotice', s['hideThemeNotice']))
    new['reopenButton'] = bool(b.get('reopenButton', s['reopenButton']))
    new['expiryDays'] = max(1, min(int(b.get('expiryDays') or s['expiryDays']), 395))
    cols = b.get('colors') or {}
    new['colors'] = {k: color(cols.get(k, s['colors'][k]), k) for k in DEFAULTS['colors']}
    txt = b.get('text') or {}
    new['text'] = {k: (str(txt.get(k, s['text'][k])).strip()[:400] or DEFAULTS['text'][k]) for k in DEFAULTS['text']}
    cats = b.get('categories') or {}
    new['categories'] = {k: {'label': (str((cats.get(k) or {}).get('label') or s['categories'][k]['label']).strip()[:40]),
                             'description': (str((cats.get(k) or {}).get('description') or s['categories'][k]['description']).strip()[:300])}
                         for k in DEFAULTS['categories']}
    pol = b.get('policy') or {}
    email = str(pol.get('email', s['policy']['email']) or '').strip()
    if email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise ValueError('The contact for questions is an email address')
    updated = str(pol.get('updated', s['policy']['updated']) or '').strip()
    if updated and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', updated):
        raise ValueError('Write the date like 2026-12-11')
    new['policy'] = {'auto': bool(pol.get('auto', s['policy']['auto'])), 'footerLink': bool(pol.get('footerLink', s['policy']['footerLink'])),
                     'company': str(pol.get('company', s['policy']['company']) or '').strip()[:120],
                     'email': email, 'updated': updated, 'extra': kit.clean_html(pol.get('extra', s['policy']['extra']) or '', 20000)}
    kit.save_settings('consent', new)
    h.json(conf())


ROUTES = {
    ('GET', 'consent'): ('consent.manage', api_get),
    ('POST', 'consent'): ('consent.manage', api_save),
}


def on_start(c):
    kit.CTX['ctx'] = c
