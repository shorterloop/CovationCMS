"""Analytics and tracking tools: chosen in the admin, put into every page of the environments you pick.

A tool that sets cookies is written as <script type="text/plain" data-cms-consent="analytics" ...>: it does nothing
until the visitor agrees to that kind of cookie (see consent.py). Tools that run without cookies load at once.
"""
import re

from features import _formkit as kit
from features._formkit import esc

PERMS = {'analytics.manage': 'Add analytics and tracking tools'}
ROLE_PERMS = {}
DEFAULTS = {'tools': [], 'envs': ['production']}
SETTINGS_DEFAULTS = {'analytics': DEFAULTS}
CATEGORIES = ('necessary', 'preferences', 'analytics', 'marketing')

POSTHOG = ('!function(t,e){var o,n,p,r;e.__SV||(window.posthog=e,e._i=[],e.init=function(i,s,a){function g(t,e){var o=e.split(".");'
           '2==o.length&&(t=t[o[0]],e=o[1]),t[e]=function(){t.push([e].concat(Array.prototype.slice.call(arguments,0)))}}'
           '(p=t.createElement("script")).type="text/javascript",p.crossOrigin="anonymous",p.async=!0,'
           'p.src=s.api_host.replace(".i.posthog.com","-assets.i.posthog.com")+"/static/array.js",'
           '(r=t.getElementsByTagName("script")[0]).parentNode.insertBefore(p,r);var u=e;for(void 0!==a?u=e[a]=[]:a="posthog",'
           'u.people=u.people||[],u.toString=function(t){var e="posthog";return"posthog"!==a&&(e+="."+a),t||(e+=" (stub)"),e},'
           'u.people.toString=function(){return u.toString(1)+".people (stub)"},o="init capture register register_once '
           'register_for_session unregister unregister_for_session getFeatureFlag getFeatureFlagPayload isFeatureEnabled '
           'reloadFeatureFlags on onFeatureFlags onSessionId identify setPersonProperties group resetGroups reset '
           'get_distinct_id getGroups get_session_id alias set_config startSessionRecording stopSessionRecording '
           'opt_in_capturing opt_out_capturing has_opted_in_capturing has_opted_out_capturing debug".split(" "),'
           'n=0;n<o.length;n++)g(u,o[n]);e._i.push([i,s,a])},e.__SV=1)}(document,window.posthog||[]);')

# Each tool: what to ask for, how to check it, the cookies it sets (for the cookie policy), and its scripts.
TOOLS = {
    'ga4': {'name': 'Google Analytics 4', 'category': 'analytics', 'provider': 'Google', 'label': 'Measurement ID', 'placeholder': 'G-XXXXXXXXXX',
            'pattern': r'G-[A-Z0-9]{4,12}', 'help': 'In Google Analytics: Admin › Data streams › your site › Measurement ID.',
            'privacy': 'https://policies.google.com/privacy', 'purpose': 'Counts visits and shows how people use the site.',
            'cookies': [('_ga', '2 years', 'Tells visitors apart'), ('_ga_*', '2 years', 'Keeps track of a visit')]},
    'gtm': {'name': 'Google Tag Manager', 'category': 'analytics', 'provider': 'Google', 'label': 'Container ID', 'placeholder': 'GTM-XXXXXXX',
            'pattern': r'GTM-[A-Z0-9]{4,10}', 'help': 'In Tag Manager, at the top of your workspace.', 'privacy': 'https://policies.google.com/privacy',
            'purpose': 'Loads the tags set up in Google Tag Manager.', 'cookies': [('Depends on the tags in use', '', 'Set by the tools loaded through Tag Manager')],
            'options': [{'id': 'beforeConsent', 'type': 'checkbox', 'label': 'Load before consent and let Consent Mode hold tags back',
                         'hint': 'Only if every tag in the container respects Google Consent Mode.'}]},
    'clarity': {'name': 'Microsoft Clarity', 'category': 'analytics', 'provider': 'Microsoft', 'label': 'Project ID', 'placeholder': 'abcd1234ef',
                'pattern': r'[a-z0-9]{8,12}', 'help': 'In Clarity: Settings › Overview › Project ID.', 'privacy': 'https://privacy.microsoft.com/privacystatement',
                'purpose': 'Heatmaps and recordings of how people use pages.',
                'cookies': [('_clck', '1 year', 'Tells visitors apart'), ('_clsk', '1 day', 'Joins page views into one visit'), ('CLID', '1 year', 'Recognises returning visitors')]},
    'meta': {'name': 'Meta Pixel', 'category': 'marketing', 'provider': 'Meta', 'label': 'Pixel ID', 'placeholder': '123456789012345',
             'pattern': r'\d{10,20}', 'help': 'In Meta Events Manager › Data sources.', 'privacy': 'https://www.facebook.com/privacy/policy/',
             'purpose': 'Measures ads on Facebook and Instagram and builds audiences.', 'cookies': [('_fbp', '3 months', 'Tells visitors apart for ads')]},
    'linkedin': {'name': 'LinkedIn Insight Tag', 'category': 'marketing', 'provider': 'LinkedIn', 'label': 'Partner ID', 'placeholder': '1234567',
                 'pattern': r'\d{4,12}', 'help': 'In Campaign Manager › Analyze › Insight Tag.', 'privacy': 'https://www.linkedin.com/legal/privacy-policy',
                 'purpose': 'Measures LinkedIn ads and builds audiences.',
                 'cookies': [('li_sugr', '3 months', 'Tells visitors apart'), ('bcookie', '1 year', 'Recognises the browser'), ('UserMatchHistory', '1 month', 'Ad matching')]},
    'plausible': {'name': 'Plausible', 'category': 'necessary', 'provider': 'Plausible Analytics', 'label': 'Site domain', 'placeholder': 'example.com',
                  'pattern': r'(?=.{3,253}$)[a-z0-9-]+(\.[a-z0-9-]+)+', 'help': 'The domain as added in Plausible. Plausible sets no cookies, so it runs without asking.',
                  'privacy': 'https://plausible.io/privacy', 'purpose': 'Counts visits without cookies or personal data.', 'cookies': [],
                  'options': [{'id': 'src', 'type': 'text', 'label': 'Script address', 'placeholder': 'https://plausible.io/js/script.js',
                               'hint': 'Change it only for a self-hosted Plausible.'}]},
    'hotjar': {'name': 'Hotjar', 'category': 'analytics', 'provider': 'Hotjar (Contentsquare)', 'label': 'Site ID', 'placeholder': '1234567',
               'pattern': r'\d{5,10}', 'help': 'In Hotjar: Sites & organizations › Site ID.', 'privacy': 'https://www.hotjar.com/legal/policies/privacy/',
               'purpose': 'Heatmaps, recordings and feedback widgets.',
               'cookies': [('_hjSessionUser_*', '1 year', 'Tells visitors apart'), ('_hjSession_*', '30 minutes', 'Keeps track of a visit')]},
    'posthog': {'name': 'PostHog', 'category': 'analytics', 'provider': 'PostHog', 'label': 'Project API key', 'placeholder': 'phc_…',
                'pattern': r'phc_[A-Za-z0-9]{20,80}', 'help': 'In PostHog: Project settings › Project API key. It is public by design.',
                'privacy': 'https://posthog.com/privacy', 'purpose': 'Product analytics: events, funnels, recordings.',
                'cookies': [('ph_*_posthog', '1 year', 'Tells visitors apart')],
                'options': [{'id': 'host', 'type': 'select', 'label': 'Region', 'choices': [['https://us.i.posthog.com', 'United States'], ['https://eu.i.posthog.com', 'European Union']]},
                            {'id': 'cookieless', 'type': 'checkbox', 'label': 'Run without cookies (memory only), so it needs no consent',
                             'hint': 'Visitors are counted per page view, not across visits.'}]},
    'custom': {'name': 'Custom code', 'category': 'analytics', 'provider': '', 'label': 'Name', 'placeholder': 'Chat widget',
               'pattern': r'.{1,60}', 'help': 'Any snippet a tool gives you. Needs the permission to edit code.', 'privacy': '', 'purpose': '', 'cookies': [],
               'options': [{'id': 'code', 'type': 'code', 'label': 'Code', 'placeholder': '<script>…</script>'},
                           {'id': 'where', 'type': 'select', 'label': 'Where', 'choices': [['head', 'In <head>'], ['body', 'At the end of <body>']]},
                           {'id': 'provider', 'type': 'text', 'label': 'Company behind it (for the cookie policy)'},
                           {'id': 'purpose', 'type': 'text', 'label': 'What it does (for the cookie policy)'}]},
}


def ctx():
    return kit.ctx()


def conf():
    return kit.get_settings('analytics', DEFAULTS)


def category(t):
    o = t.get('options') or {}
    if t['type'] == 'gtm' and o.get('beforeConsent'):
        return 'necessary'
    if t['type'] == 'posthog' and o.get('cookieless'):
        return 'necessary'
    if t['type'] == 'custom':
        return t.get('category') if t.get('category') in CATEGORIES else 'analytics'
    return TOOLS[t['type']]['category']


def active_tools():
    return [t for t in conf()['tools'] if t.get('enabled', True) and t.get('type') in TOOLS]


def categories_in_use():
    used = {category(t) for t in active_tools()} - {'necessary'}
    try:
        from features import stats          # the site's own analytics, when set to wait for consent
        if stats.needs_consent():
            used.add('analytics')
    except Exception:
        pass
    return sorted(used, key=CATEGORIES.index)


# ================================================================ the scripts of each tool

def scripts(t):
    """[(kind, value, attrs)] kind 'src' or 'inline', plus a preconnect host or None."""
    v, o = t['value'], t.get('options') or {}
    k = t['type']
    if k == 'ga4':
        return [('src', f'https://www.googletagmanager.com/gtag/js?id={v}', {'async': ''}),
                ('inline', f"window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{v}');", {})]
    if k == 'gtm':
        return [('inline', "(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});"
                           "var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
                           f"j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);}})(window,document,'script','dataLayer','{v}');", {})]
    if k == 'clarity':
        return [('inline', '(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};t=l.createElement(r);t.async=1;'
                           f't.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);}})(window,document,"clarity","script","{v}");', {})]
    if k == 'meta':
        return [('inline', "!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};"
                           "if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;"
                           "s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');"
                           f"fbq('init','{v}');fbq('track','PageView');", {})]
    if k == 'linkedin':
        return [('inline', f'window._linkedin_partner_id="{v}";window._linkedin_data_partner_ids=window._linkedin_data_partner_ids||[];'
                           'window._linkedin_data_partner_ids.push(window._linkedin_partner_id);(function(l){if(!l){window.lintrk=function(a,b){window.lintrk.q.push([a,b])};'
                           'window.lintrk.q=[]}var s=document.getElementsByTagName("script")[0];var b=document.createElement("script");b.type="text/javascript";b.async=true;'
                           'b.src="https://snap.licdn.com/li.lms-analytics/insight.min.js";s.parentNode.insertBefore(b,s);})(window.lintrk);', {})]
    if k == 'plausible':
        return [('src', o.get('src') or 'https://plausible.io/js/script.js', {'defer': '', 'data-domain': v})]
    if k == 'hotjar':
        return [('inline', f'(function(h,o,t,j,a,r){{h.hj=h.hj||function(){{(h.hj.q=h.hj.q||[]).push(arguments)}};h._hjSettings={{hjid:{int(v)},hjsv:6}};'
                           "a=o.getElementsByTagName('head')[0];r=o.createElement('script');r.async=1;r.src=t+h._hjSettings.hjid+j+h._hjSettings.hjsv;"
                           "a.appendChild(r);})(window,document,'https://static.hotjar.com/c/hotjar-','.js?sv=');", {})]
    if k == 'posthog':
        host = o.get('host') if o.get('host') in ('https://us.i.posthog.com', 'https://eu.i.posthog.com') else 'https://us.i.posthog.com'
        persist = "'memory'" if o.get('cookieless') else "'localStorage+cookie'"
        return [('inline', POSTHOG + f"posthog.init('{v}',{{api_host:'{host}',person_profiles:'identified_only',persistence:{persist}}});", {})]
    if k == 'custom':
        out = []
        for m in re.finditer(r'<script\b([^>]*)>(.*?)</script\s*>', o.get('code') or '', re.S | re.I):
            attrs = dict((a.group(1).lower(), a.group(3) if a.group(3) is not None else (a.group(4) or ''))
                         for a in re.finditer(r'([\w:-]+)(\s*=\s*(?:"([^"]*)"|\'([^\']*)\'))?', m.group(1)))
            src = attrs.pop('src', '')
            attrs.pop('type', None)
            out.append(('src', src, attrs) if src else ('inline', m.group(2), attrs))
        return out
    return []


def tag(kind, value, attrs, gated_by=None):
    """A script tag, or with gated_by an inert placeholder that consent.js turns into one."""
    a = ''.join(f' {esc(k)}' + (f'="{esc(v)}"' if v != '' else '') for k, v in attrs.items() if re.fullmatch(r'[\w:-]+', k))
    if gated_by:
        if kind == 'src':
            return f'<script type="text/plain" data-cms-consent="{gated_by}" data-src="{esc(value)}"{a}></script>'
        return f'<script type="text/plain" data-cms-consent="{gated_by}"{a}>{value}</script>'
    if kind == 'src':
        return f'<script src="{esc(value)}"{a}></script>'
    return f'<script{a}>{value}</script>'


def custom_markup(t):
    """Markup in a custom snippet besides scripts (a noscript pixel, a div): kept only for tools that need no consent."""
    rest = re.sub(r'<script\b.*?</script\s*>', '', (t.get('options') or {}).get('code') or '', flags=re.S | re.I).strip()
    return rest


def snippets(env, gated):
    """(head, body, names) for env. gated: whether consent.py is asking visitors."""
    s = conf()
    if env not in s['envs']:
        return '', '', []
    head, body, names, hosts = [], [], [], set()
    for t in active_tools():
        cat = category(t)
        gate = cat if gated and cat != 'necessary' else None
        tags = ''.join(tag(k, v, a, gate) for k, v, a in scripts(t))
        if t['type'] == 'custom':
            extra = custom_markup(t)
            if extra and not gate:
                tags += extra
            (body if (t.get('options') or {}).get('where') == 'body' else head).append(tags)
        else:
            head.append(tags)
        if not gate and t['type'] == 'plausible':
            src = (t.get('options') or {}).get('src') or 'https://plausible.io/js/script.js'
            m = re.match(r'(https://[^/]+)', src)
            if m:
                hosts.add(m.group(1))
        names.append(TOOLS[t['type']]['name'] if t['type'] != 'custom' else t['value'])
    pre = ''.join(f'<link rel="preconnect" href="{esc(h)}" crossorigin>' for h in sorted(hosts))
    return pre + ''.join(head), ''.join(body), names


def gated():
    try:
        from features import consent
        return consent.active()
    except Exception:
        return False


def transform_html(text, rel, env, c):
    if not kit.is_page(rel, text) or 'data-cms-analytics' in text:
        return text
    head, body, names = snippets(env, gated())
    if not names:
        return text
    if head:
        text = kit.add_to_head(text, f'<!-- data-cms-analytics -->{head}')
    if body:
        text = kit.add_to_body_end(text, f'<!-- cms-custom-body -->{body}')   # the site's own code stays last; others go before this mark
    return text


# ================================================================ admin API

def clean_tools(raw, login, old):
    out, seen = [], set()
    old_by = {t.get('uid'): t for t in old}
    for t in raw[:40]:
        k = t.get('type')
        if k not in TOOLS:
            raise ValueError('Unknown tool')
        spec = TOOLS[k]
        v = str(t.get('value') or '').strip()
        if k != 'custom':
            v = v.lower() if k in ('clarity', 'plausible') else (v.upper() if k in ('ga4', 'gtm') else v)
        if not re.fullmatch(spec['pattern'], v):
            raise ValueError(f'{spec["name"]}: "{v or "(empty)"}" is not a {spec["label"]} ({spec["placeholder"]})')
        opts = {}
        for o in spec.get('options') or []:
            val = (t.get('options') or {}).get(o['id'])
            if o['type'] == 'checkbox':
                opts[o['id']] = bool(val)
            elif o['type'] == 'select':
                choices = [c[0] for c in o['choices']]
                opts[o['id']] = val if val in choices else choices[0]
            else:
                opts[o['id']] = str(val or '').strip()[:20000 if o['type'] == 'code' else 300]
        if k == 'plausible' and opts.get('src') and not re.match(r'^https://[^\s"<>]+$', opts['src']):
            raise ValueError('Plausible: the script address starts with https://')
        uid = str(t.get('uid') or '') or kit.new_id(f'{k}-{v}', seen)
        if uid in seen:
            uid = kit.new_id(uid, seen)
        seen.add(uid)
        item = {'uid': uid, 'type': k, 'value': v, 'enabled': bool(t.get('enabled', True)), 'options': opts}
        if k == 'custom':
            item['category'] = t.get('category') if t.get('category') in CATEGORIES else 'analytics'
            before = old_by.get(uid)
            changed = not before or (before.get('options') or {}).get('code') != opts.get('code') or before.get('category') != item['category']
            if changed and not ctx().can(login, 'code.edit'):
                raise ValueError('Custom code needs the permission to edit code. Ask an admin.')
            if not opts.get('code'):
                raise ValueError(f'{v}: paste the code the tool gave you')
        out.append(item)
    return out


def api_get(h, login):
    s = conf()
    h.json({'settings': s, 'tools': TOOLS,
            'environments': ctx().envs(), 'categories': CATEGORIES, 'canCode': ctx().can(login, 'code.edit'), 'gated': gated()})


def api_save(h, login):
    b = h.body_json()
    s = conf()
    tools = clean_tools(b.get('tools', s['tools']) or [], login, s['tools'])
    ids = {e['id'] for e in ctx().envs()}
    envs = [e for e in (b.get('envs', s['envs']) or []) if e in ids]
    kit.save_settings('analytics', {'tools': tools, 'envs': envs})
    h.json(conf())


def api_test(h, login):
    """Exactly what goes into a page of env: the analytics tags and, when it is on, the cookie banner."""
    env = h.query().get('env') or 'production'
    sample = '<!doctype html><html><head><meta charset="utf-8"><title>Sample</title></head><body><p>Page</p></body></html>'
    c = ctx()
    out = sample
    try:
        from features import consent
        out = consent.transform_html(out, 'index.html', env, c)
    except Exception:
        pass
    out = transform_html(out, 'index.html', env, c)
    head = out.split('<title>Sample</title>')[0].split('<meta charset="utf-8">', 1)[1] + '\n' + out.split('<title>Sample</title>')[1].split('</head>')[0]
    body = out.split('<p>Page</p>')[1].split('</body>')[0]
    _, _, names = snippets(env, gated())
    h.json({'env': env, 'tools': names, 'head': head.strip(), 'body': body.strip(), 'gated': gated(), 'on': env in conf()['envs']})


ROUTES = {
    ('GET', 'analytics'): ('analytics.manage', api_get),
    ('POST', 'analytics'): ('analytics.manage', api_save),
    ('GET', 'analytics/test'): ('analytics.manage', api_test),
}


def on_start(c):
    kit.CTX['ctx'] = c
