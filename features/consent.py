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
    'policy': {'auto': True, 'company': '', 'email': '', 'updated': '', 'extra': ''},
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
            return '/' + rel[:-len('index.html')] if rel.endswith('index.html') else '/' + rel[:-5] + '/'   # clean addresses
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
        css += '.cmsc .cmsc__btn--choose{color:var(--cmsc-text)}'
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
    if not kit.is_page(rel, text) or 'data-cms-consent-default' in text or not active():
        return text
    s = conf()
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
    t = c.read(home)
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


def policy_page():
    from features import analytics
    c, s = ctx(), conf()
    site = c.settings().get('siteName') or 'this site'
    p = s['policy']
    company = p.get('company') or site
    tools_by_cat = {}
    for t in analytics.active_tools():
        tools_by_cat.setdefault(analytics.category(t), []).append(t)
    rows = []
    for cat in analytics.CATEGORIES:
        label, desc = s['categories'][cat]['label'], s['categories'][cat]['description']
        tools = tools_by_cat.get(cat, [])
        items = []
        if cat == 'necessary':
            items.append(('This website', company, 'Remembers your cookie choice.', [('cms-consent (local storage), cms_consent', f'{s["expiryDays"]} days', 'Your choice')], ''))
        for t in tools:
            spec = analytics.TOOLS[t['type']]
            o = t.get('options') or {}
            if t['type'] == 'custom':
                items.append((t['value'], o.get('provider') or '', o.get('purpose') or '', [], ''))
            else:
                items.append((spec['name'], spec['provider'], spec['purpose'], [tuple(x) for x in spec['cookies']], spec['privacy']))
        if not items:
            continue
        trs = ''.join(
            f'<tr><td><strong>{esc(n)}</strong>{f"<br><small>{esc(pr)}</small>" if pr else ""}</td><td>{esc(purpose)}</td>'
            f'<td>{"<br>".join(f"<code>{esc(ck[0])}</code>" + (f" ({esc(ck[1])})" if ck[1] else "") for ck in cookies) or "None"}</td>'
            f'<td>{f"<a href={chr(34)}{esc(link)}{chr(34)} rel={chr(34)}noopener{chr(34)}>Privacy policy</a>" if link else ""}</td></tr>'
            for n, pr, purpose, cookies, link in items)
        rows.append(f'<h2>{esc(label)}</h2><p>{esc(desc)}</p><div class="cmsp__table"><table><thead><tr><th>Tool</th><th>What it does</th>'
                    f'<th>Cookies (how long)</th><th></th></tr></thead><tbody>{trs}</tbody></table></div>')
    updated = p.get('updated') or ''
    contact = f'<h2>Questions</h2><p>Write to <a href="mailto:{esc(p["email"])}">{esc(p["email"])}</a>.</p>' if p.get('email') else ''
    extra = f'<div class="cmsp__extra">{kit.clean_html(p.get("extra") or "", 20000)}</div>' if p.get('extra') else ''
    main = (f'<div class="cmsp__wrap"><h1>Cookie policy</h1>'
            f'{f"<p class={chr(34)}cmsp__meta{chr(34)}>Last updated {esc(updated)}</p>" if updated else ""}'
            f'<p>This page explains the cookies and similar technologies {esc(company)} uses on this website, what they do, and how you choose which ones we may use.</p>'
            f'<h2>What cookies are</h2><p>Cookies are small files a website stores in your browser. Some are needed for the site to work. '
            f'Others are only set if you agree.</p>'
            f'<h2>Your choice</h2><p>When you first visit, we ask which kinds of cookies we may use. Nothing other than necessary cookies is set before you choose. '
            f'You can change your mind at any time.</p><p><button type="button" class="cmsp__button {tk.btn(tk.get(c), "secondary")}" data-cms-consent-open>Change my cookie settings</button></p>'
            f'{"".join(rows)}{extra}{contact}</div>')
    style = ('<style data-cms-policy>.cmsp{display:block}.cmsp__wrap{max-width:820px;margin:3rem auto;padding:0 1.25rem}'
             ':where(.cmsp__wrap){line-height:1.6}:where(.cmsp__wrap h1){font-size:2.2em;line-height:1.15;margin:0 0 .4em;font-family:var(--cms-heading-font,inherit)}'
             ':where(.cmsp__wrap h2){font-size:1.3em;margin:2em 0 .4em;font-family:var(--cms-heading-font,inherit)}'
             ':where(.cmsp__meta){opacity:.7}.cmsp__table{overflow-x:auto}.cmsp table{width:100%;border-collapse:collapse}:where(.cmsp table){font-size:.95em}'
             '.cmsp th,.cmsp td{text-align:left;vertical-align:top}:where(.cmsp th,.cmsp td){padding:.6em .75em .6em 0;border-bottom:1px solid var(--cms-border,color-mix(in srgb,currentColor 15%,transparent))}'
             ':where(.cmsp a){color:var(--cms-link,inherit)}</style>')
    page = shell(f'Cookie policy · {site}', f'The cookies {site} uses and how to choose which ones we may use.', main)
    return tk.add_styles(page, tk.get(c), style)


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
    new['policy'] = {'auto': bool(pol.get('auto', s['policy']['auto'])), 'company': str(pol.get('company', s['policy']['company']) or '').strip()[:120],
                     'email': email, 'updated': updated, 'extra': kit.clean_html(pol.get('extra', s['policy']['extra']) or '', 20000)}
    kit.save_settings('consent', new)
    h.json(conf())


ROUTES = {
    ('GET', 'consent'): ('consent.manage', api_get),
    ('POST', 'consent'): ('consent.manage', api_save),
}


def on_start(c):
    kit.CTX['ctx'] = c
