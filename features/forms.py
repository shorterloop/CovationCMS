"""Forms: build them in the admin, put them on pages, take submissions on this server, email them.

A form on a page is <div data-cms-form="contact" data-design="stacked">…</div>. Every build draws it again from
the form as saved in Forms, so a change to a form reaches every page that has it at the next publish.
Submissions go to POST /_forms/submit (works without JavaScript: 303 back to the page). Everything is kept in the
store (ctx.store): forms at 'forms/defs/<id>', submissions at 'forms/submissions/<form>/<id>' (left out of the activity log).
The forms a theme brings with it are sent here too (features/_siteforms.py): they have a record with 'site': True.
"""
import apppath  # the admin's address, and whether other sites share it
import clientip  # the visitor's address behind proxies: TRUST_PROXY
import collections
import csv
import datetime
import delivery
import hashlib
import io
import json
import re
import secrets
import threading
import time
import urllib.parse
import urllib.request

from features import _formkit as kit
from features import _siteforms as sf
from features import _themekit as tk
from features._formkit import esc

PERMS = {'forms.view': 'See form submissions', 'forms.manage': 'Create and change forms, delete submissions'}
ROLE_PERMS = {'editor': {'forms.view', 'forms.manage'}, 'designer': {'forms.view', 'forms.manage'}}
DEFAULTS = {'endpoint': '', 'allowedOrigins': [], 'retentionDays': 180, 'rateLimit': 5, 'minSeconds': 3,
            'turnstileSiteKey': '', 'storeSpam': True, 'accent': ''}   # accent empty: the template's own button
SETTINGS_DEFAULTS = {'forms': DEFAULTS}

DESIGNS = [
    ('stacked', 'Stacked', 'One field under another. Works everywhere.'),
    ('two-column', 'Two columns', 'Short fields side by side, long ones full width.'),
    ('inline', 'Inline newsletter', 'Fields and button on one line: sign-ups.'),
    ('card', 'Card with image', 'A picture beside the form, on a card.'),
    ('underline', 'Minimal underline', 'Quiet fields with only a bottom line.'),
    ('dark', 'Dark band', 'A full-width dark band that stands out.'),
]
DESIGN_IDS = [d[0] for d in DESIGNS]
TYPES = ['text', 'email', 'tel', 'url', 'number', 'date', 'textarea', 'select', 'radio', 'checkbox', 'consent', 'hidden']
AUTOCOMPLETE = {'name': 'name', 'full-name': 'name', 'first-name': 'given-name', 'last-name': 'family-name', 'email': 'email',
                'phone': 'tel', 'tel': 'tel', 'company': 'organization', 'organisation': 'organization', 'organization': 'organization',
                'website': 'url', 'job-title': 'organization-title', 'country': 'country-name'}
SUBMIT_PATH = '/_forms/submit'
MAX_BODY = 64 * 1024
EMAIL = re.compile(r'^[^\s@<>"]{1,64}@[^\s@<>"]{1,190}\.[^\s@<>"]{2,24}$')

_lock = threading.RLock()
_hits = {}                    # ip -> [timestamps]


def ctx():
    return kit.ctx()


def conf():
    c = kit.get_settings('forms', DEFAULTS)
    if str(c.get('accent') or '').lower() == '#1f2937':      # the old default, never picked: follow the template
        c['accent'] = ''
    return c


def db():
    return ctx().store


def all_forms():
    out = {}
    for k in db().keys('forms/defs/'):
        f = db().get(k)
        if f:
            out[f['id']] = f
    return out


def put_form(f):
    db().put(f'forms/defs/{f["id"]}', f)


# ================================================================ templates for new forms

def _f(id_, type_, label, **k):
    return {'id': id_, 'type': type_, 'label': label, 'required': k.pop('required', False), **k}


TEMPLATES = {
    'contact': {'name': 'Contact', 'design': 'stacked', 'title': 'Get in touch', 'intro': 'We answer within one working day.',
                'fields': [_f('name', 'text', 'Name', required=True, width='half'), _f('email', 'email', 'Email', required=True, width='half'),
                           _f('company', 'text', 'Company', width='half'), _f('phone', 'tel', 'Phone', width='half'),
                           _f('message', 'textarea', 'Message', required=True, maxlength=5000),
                           _f('consent', 'consent', 'I agree that you store my details to answer me.', required=True)],
                'submitLabel': 'Send message'},
    'newsletter': {'name': 'Newsletter', 'design': 'inline', 'title': 'Get the newsletter', 'intro': 'One email a month. Unsubscribe any time.',
                   'fields': [_f('email', 'email', 'Email', required=True, placeholder='you@company.com')], 'submitLabel': 'Subscribe'},
    'demo': {'name': 'Book a demo', 'design': 'card', 'title': 'Book a demo', 'intro': 'See it working with your own data in 30 minutes.',
             'fields': [_f('name', 'text', 'Name', required=True, width='half'), _f('email', 'email', 'Work email', required=True, width='half'),
                        _f('company', 'text', 'Company', required=True, width='half'),
                        _f('team-size', 'select', 'Team size', options=['1-10', '11-50', '51-200', '201-1000', '1000+'], width='half'),
                        _f('message', 'textarea', 'What would you like to see?')],
             'submitLabel': 'Request a demo'},
    'feedback': {'name': 'Feedback', 'design': 'two-column', 'title': 'Tell us what you think', 'intro': '',
                 'fields': [_f('rating', 'radio', 'How likely are you to recommend us?', required=True, options=['Not likely', 'Maybe', 'Very likely']),
                            _f('topics', 'checkbox', 'What is it about?', options=['Product', 'Pricing', 'Support', 'Something else']),
                            _f('message', 'textarea', 'Your feedback', required=True), _f('email', 'email', 'Email (if you want an answer)')],
                 'submitLabel': 'Send feedback'},
    'blank': {'name': 'New form', 'design': 'stacked', 'title': '', 'intro': '',
              'fields': [_f('email', 'email', 'Email', required=True)], 'submitLabel': 'Send'},
}
FORM_DEFAULTS = {'design': 'stacked', 'title': '', 'intro': '', 'note': '', 'image': '', 'imageAlt': '', 'submitLabel': 'Send',
                 'success': {'mode': 'message', 'message': 'Thank you. We got your message.', 'url': ''},
                 'notify': {'to': [], 'subject': ''}, 'autoresponder': {'enabled': False, 'subject': '', 'body': ''}, 'accent': '',
                 'leadType': ''}        # leadType '': worked out from the form's name (_siteforms.lead_type)


def complete(form):
    return kit.deep_merge(FORM_DEFAULTS, form)


# ================================================================ cleaning what the admin sends

def clean_form(b, fid, check_page=False):
    name = str(b.get('name') or 'Form').strip()[:80]
    fields, seen = [], set()
    for f in (b.get('fields') or [])[:50]:
        t = f.get('type') if f.get('type') in TYPES else 'text'
        label = str(f.get('label') or '').strip()[:300] or t.title()
        key = kit.new_id(f.get('id') or label, seen)
        if key.startswith('_'):
            key = 'f' + key
        seen.add(key)
        out = {'id': key, 'type': t, 'label': label if t != 'consent' else kit.clean_html(label, 600),
               'required': bool(f.get('required')), 'placeholder': str(f.get('placeholder') or '')[:120],
               'help': str(f.get('help') or '')[:300], 'width': 'half' if f.get('width') == 'half' else 'full'}
        if t in ('select', 'radio', 'checkbox'):
            out['options'] = [str(o).strip()[:120] for o in (f.get('options') or []) if str(o).strip()][:50]
            if t in ('select', 'radio') and not out['options']:
                raise ValueError(f'"{label}" needs at least one choice')
        if t in ('text', 'textarea', 'email', 'tel', 'url'):
            ml = int(f.get('maxlength') or (5000 if t == 'textarea' else 300))
            out['maxlength'] = max(1, min(ml, 10000))
        if t == 'number':
            for k in ('min', 'max'):
                if str(f.get(k, '')).strip() != '':
                    out[k] = float(f[k])
        if t == 'hidden':
            out['value'] = str(f.get('value') or '')[:300]
            out['required'] = False
        fields.append(out)
    if not fields:
        raise ValueError('A form needs at least one field')
    success = b.get('success') or {}
    mode = 'redirect' if success.get('mode') == 'redirect' else 'message'
    url = str(success.get('url') or '').strip()
    if mode == 'redirect' and not re.match(r'^(https?://|/)', url):
        raise ValueError('The page to go to after sending starts with / or https://')
    if check_page and mode == 'redirect' and url.startswith('/') and not url.startswith('//') and not _page_exists(url):
        shown = urllib.parse.urlsplit(url).path
        raise ValueError(f'There is no page at {shown} yet, so visitors would land on "page not found". Make the page in Pages first, or choose another one.')
    notify = b.get('notify') or {}
    to = [a.strip() for a in re.split(r'[,\s;]+', ' '.join(notify.get('to') or []) if isinstance(notify.get('to'), list) else str(notify.get('to') or '')) if a.strip()]
    bad = [a for a in to if not EMAIL.match(a)]
    if bad:
        raise ValueError(f'{bad[0]} is not an email address')
    ar = b.get('autoresponder') or {}
    image = str(b.get('image') or '').strip()
    if image and not re.match(r'^(https?://|/)', image):
        raise ValueError('The picture address starts with / or https://')
    accent = str(b.get('accent') or '').strip()
    if accent and not re.fullmatch(r'#[0-9a-fA-F]{3,8}', accent):
        raise ValueError('Write the colour like #1f2937')
    return {'id': fid, 'name': name, 'leadType': b.get('leadType') if b.get('leadType') in sf.TYPE_IDS else '', 'design': b.get('design') if b.get('design') in DESIGN_IDS else 'stacked',
            'title': str(b.get('title') or '').strip()[:160], 'intro': str(b.get('intro') or '').strip()[:500],
            'note': kit.clean_html(b.get('note') or '', 800), 'image': image, 'imageAlt': str(b.get('imageAlt') or '')[:200],
            'submitLabel': str(b.get('submitLabel') or 'Send').strip()[:60], 'accent': accent, 'fields': fields,
            'success': {'mode': mode, 'message': str(success.get('message') or FORM_DEFAULTS['success']['message']).strip()[:500], 'url': url},
            'notify': {'to': to[:10], 'subject': str(notify.get('subject') or '').strip()[:160]},
            'autoresponder': {'enabled': bool(ar.get('enabled')), 'subject': str(ar.get('subject') or '').strip()[:160],
                              'body': str(ar.get('body') or '').strip()[:4000]}}


# ================================================================ drawing a form

def endpoint():
    base = conf()['endpoint'].strip().rstrip('/')
    if not base:
        try:                                         # a site on another host sends to this CMS's public address
            from features import stats
            base = stats.configured_address() if stats.hosting()['elsewhere'] else ''
        except Exception:
            base = ''
    return (apppath.below(base, ctx().config().get('publicUrl')) + SUBMIT_PATH) if base else SUBMIT_PATH


def no_address(env=None):
    """True when the pages of env go to another host and the CMS has no public address for them to send forms to."""
    try:
        from features import stats
        ho = stats.hosting()
        return ho['elsewhere'] and endpoint() == SUBMIT_PATH and (env is None or env in ho['envs'])
    except Exception:
        return False


def render(form, design=None, n=1, env='preview', hidden=None):
    """The form block's HTML. n numbers a second copy of the same form on one page, so ids stay unique.
    hidden: extra hidden fields the page adds ({'_resource': id} on a gated download, features/_gate.py).
    Its button, fields and heading carry the template's own classes (the theme kit), so the template styles them."""
    form = complete(form)
    design = design if design in DESIGN_IDS else form['design']
    fid = form['id']
    p = f'cmsf-{fid}' + (f'-{n}' if n > 1 else '')
    k = tk.get(ctx(), env)
    accent = form.get('accent') or conf()['accent']
    if accent and not re.fullmatch(r'#[0-9a-fA-F]{3,8}', accent):
        accent = ''
    head = ''
    if form['title'] or form['intro']:
        head = '<div class="cmsf__head">' + (f'<h2 class="{tk.join("cmsf__title", tk.heading(k, "h2"))}">{esc(form["title"])}</h2>' if form['title'] else '') + \
               (f'<p class="cmsf__intro">{esc(form["intro"])}</p>' if form['intro'] else '') + '</div>'
    rows = [render_field(f, p, design, k) for f in form['fields']]
    site_key = conf()['turnstileSiteKey'].strip()
    captcha = f'<div class="cf-turnstile cmsf__captcha" data-sitekey="{esc(site_key)}"></div>' if site_key else ''
    note = f'<p class="cmsf__note">{form["note"]}</p>' if form.get('note') else ''
    # In the admin's previews and the editor a form is a test: it goes to this CMS, never the live endpoint, and
    # _submit checks it like a real one but keeps nothing and emails no one.
    url = apppath.MOUNT + SUBMIT_PATH if env == 'preview' else endpoint()
    test = '<input type="hidden" name="_preview" value="1">' if env == 'preview' else ''
    body = (f'<form class="{tk.join("cmsf__form", tk.form_wrap(k))}" method="post" action="{esc(url)}" data-endpoint="{esc(url)}" accept-charset="utf-8">'
            f'<input type="hidden" name="_form" value="{esc(fid)}"><input type="hidden" name="_t" value="">{test}'
            + ''.join(f'<input type="hidden" name="{esc(k)}" value="{esc(v)}">' for k, v in (hidden or {}).items()) +
            f'<div class="cmsf__hp" aria-hidden="true"><label>Leave this empty <input type="text" name="_website" tabindex="-1" autocomplete="off"></label></div>'
            f'<div class="cmsf__fields">{"".join(rows)}</div>{captcha}{note}'
            f'<div class="cmsf__actions"><button type="submit" class="{tk.join("cmsf__submit", tk.btn(k, "primary"))}">{esc(form["submitLabel"])}</button></div>'
            f'<p class="cmsf__status" role="status" aria-live="polite"></p></form>'
            f'<div class="cmsf__done" id="{p}-sent" tabindex="-1" role="status"><p>{esc(form["success"]["message"])}</p></div>'
            f'<div class="cmsf__fail" id="{p}-error" tabindex="-1" role="alert"><p>The form could not be sent. Check the fields and try again.</p></div>')
    if design == 'card':
        media = (f'<div class="cmsf__media"><img src="{esc(form["image"])}" alt="{esc(form["imageAlt"])}" loading="lazy" decoding="async"></div>'
                 if form['image'] else '<div class="cmsf__media cmsf__media--empty" aria-hidden="true"></div>')
        inner = f'{media}<div class="cmsf__main">{head}{body}</div>'
    else:
        inner = f'<div class="cmsf__main">{head}{body}</div>'
    own = ''
    if accent:          # a colour picked for this form (or for all forms) paints the button over the template's look
        own = (f'<style>#{p} .cmsf__submit{{background:{accent};border-color:{accent};color:#fff}}'
               f'#{p} .cmsf__submit:hover{{filter:brightness(1.1)}}</style>')
    return (f'<div class="cmsf cmsf--{design}" data-cms-form="{esc(fid)}" data-design="{design}" id="{p}"'
            + (f' style="--cmsf-accent:{esc(accent)}"' if accent else '') + f'>{own}<div class="cmsf__wrap">{inner}</div></div>')


def render_field(f, p, design, k=None):
    t, key = f['type'], f['id']
    fid = f'{p}-{key}'
    req = ' required' if f.get('required') else ''
    star = '<span class="cmsf__req" aria-hidden="true">*</span>' if f.get('required') else ''
    helpid = f'{fid}-help'
    help_ = f'<p class="cmsf__help" id="{helpid}">{esc(f["help"])}</p>' if f.get('help') else ''
    desc = f' aria-describedby="{helpid if f.get("help") else ""} {fid}-err"'.replace('" ', '"').replace(' "', '"')
    err = f'<p class="cmsf__err" id="{fid}-err"></p>'
    width = ' cmsf__field--half' if f.get('width') == 'half' and design not in ('inline',) else ''
    k = k or tk.get(ctx())
    wrap = f' {tk.field_wrap(k)}' if tk.field_wrap(k) else ''
    label_cls = 'cmsf__label cmsf__sr' if design == 'inline' else 'cmsf__label'
    if t == 'hidden':
        return f'<input type="hidden" name="{esc(key)}" value="{esc(f.get("value", ""))}">'
    if t in ('radio', 'checkbox') and f.get('options'):
        kind = 'radio' if t == 'radio' else 'checkbox'
        opts = ''.join(f'<label class="cmsf__choice"><input type="{kind}" name="{esc(key)}" value="{esc(o)}"'
                       f'{req if kind == "radio" else ""}> <span>{esc(o)}</span></label>' for o in f['options'])
        return (f'<fieldset class="cmsf__field cmsf__group{width}" data-field="{esc(key)}"{" data-required" if f.get("required") else ""}{desc}>'
                f'<legend class="cmsf__label">{esc(f["label"])}{star}</legend><div class="cmsf__choices">{opts}</div>{help_}{err}</fieldset>')
    if t in ('checkbox', 'consent'):
        label = f['label'] if t == 'consent' else esc(f['label'])
        return (f'<div class="cmsf__field cmsf__field--check{width}" data-field="{esc(key)}"><label class="cmsf__choice" for="{fid}">'
                f'<input type="checkbox" id="{fid}" name="{esc(key)}" value="yes"{req}{desc}> <span>{label}{star}</span></label>{help_}{err}</div>')
    ph = f' placeholder="{esc(f["placeholder"])}"' if f.get('placeholder') else ''
    ml = f' maxlength="{int(f["maxlength"])}"' if f.get('maxlength') else ''
    ac = AUTOCOMPLETE.get(key) or {'email': 'email', 'tel': 'tel', 'url': 'url'}.get(t)
    ac = f' autocomplete="{ac}"' if ac else ''
    cls = lambda tag: f' class="{tk.field_input(k, tag)}"' if tk.field_input(k, tag) else ''
    if t == 'textarea':
        control = f'<textarea id="{fid}"{cls("textarea")} name="{esc(key)}" rows="5"{ph}{ml}{req}{desc}></textarea>'
    elif t == 'select':
        opts = '<option value="">Choose…</option>' + ''.join(f'<option>{esc(o)}</option>' for o in f.get('options', []))
        control = f'<select id="{fid}"{cls("select")} name="{esc(key)}"{req}{desc}>{opts}</select>'
    else:
        extra = ''
        if t == 'number':
            extra = ''.join(f' {k}="{f[k]:g}"' for k in ('min', 'max') if k in f) + ' step="any" inputmode="decimal"'
        if t == 'tel':
            extra = ' inputmode="tel"'
        control = f'<input id="{fid}"{cls("input")} name="{esc(key)}" type="{t}"{ph}{ml}{ac}{extra}{req}{desc}>'
    return (f'<div class="cmsf__field{width}{wrap}" data-field="{esc(key)}"><label class="{label_cls}" for="{fid}">{esc(f["label"])}{star}</label>'
            f'{control}{help_}{err}</div>')


def css():
    return kit.min_css(kit.asset('forms.css'))


def client_css():
    """For previews in the admin and the editor: the template bridge, then ours."""
    return tk.get(ctx())['bridge'] + css()


# ================================================================ pages: draw forms again on every build

def transform_html(text, rel, env, c):
    if not kit.is_page(rel, text):
        return text
    text = send_site_forms(text, rel, env)
    if 'data-cms-form' not in text:
        return text
    forms_ = all_forms()
    counts = {}

    def draw(a):
        f = forms_.get(a.get('data-cms-form', ''))
        if not f:
            return '<!-- a form that no longer exists was here -->'
        counts[f['id']] = counts.get(f['id'], 0) + 1
        res = a.get('data-cms-resource')
        return render(f, a.get('data-design'), counts[f['id']], env, {'_resource': res} if res else None)

    text, found = kit.replace_blocks(text, 'data-cms-form', draw)
    if not counts:
        return text
    text = tk.add_styles(text, tk.get(ctx(), env), f'<style data-cms-forms>{css()}</style>')
    head = ''
    if conf()['turnstileSiteKey'].strip():
        head += '<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>'
    head += '<script src="/_cms/forms.js" defer></script>'
    return kit.add_to_head(text, head)


def pages(c):
    return {'_cms/forms.js': kit.min_js(kit.asset('forms.js')), '_cms/siteforms.js': kit.min_js(kit.asset('siteforms.js'))}


# ================================================================ the theme's own forms

KEPT = ('name', 'leadType', 'mode', 'submitLabel', 'success', 'notify', 'created', 'updated', 'pages')     # what people set; the rest follows the theme


def remember(found, rel, keep=True):
    """The records of the theme's forms found on a page: made the first time, then kept up with the theme."""
    out, page = {}, sf.address(rel)
    with _lock:
        saved = {f['id']: db().get(f'forms/defs/{f["id"]}') for f in found}
        for f in found:
            new, old = sf.record(f, rel), saved[f['id']]
            if old:
                new.update({k: old[k] for k in KEPT if k in old})
            else:
                new['created'] = ctx().stamp()
            if page not in new.get('pages', []) and not page.startswith('/404'):
                new['pages'] = (new.get('pages') or [])[:49] + [page]
            if keep and new != old:
                put_form(new)
                saved[f['id']] = new
            out[f['id']] = new
    return out


def send_site_forms(text, rel, env):
    """Marks the theme's forms on a page so they reach Leads. Left as they are when there is nowhere to send them to."""
    found = sf.read(text)
    if not found or (env != 'preview' and no_address(env)):
        return text
    test = env == 'preview'
    url = apppath.MOUNT + SUBMIT_PATH if test else endpoint()
    text, n = sf.mark(text, found, remember(found, rel, keep=not test), url, test, rel)
    if not n:
        return text
    return kit.add_to_head(text, f'<script src="/_cms/siteforms.js" defer data-url="{esc(url)}"{" data-test" if test else ""}></script>')


def find_site_forms():
    """{form id: [addresses]} of the theme's forms in the drafts; the records of new ones are made on the way."""
    c, out = ctx(), {}
    for p in c.walk(c.SITE, c.PAGE_EXT):
        rel = c.rel_of(p)
        try:
            found = sf.read(c.read(p))
        except Exception:
            continue
        if found:
            for fid in remember(found, rel):
                out.setdefault(fid, []).append(sf.address(rel))
    return out


# ================================================================ taking a submission

def client_ip(handler):
    return clientip.visitor(handler)               # behind proxies, as TRUST_PROXY says


def ip_hash(ip):
    with _lock:
        salt = db().get('forms/submissions/_salt')
        if not salt:
            salt = {'v': secrets.token_hex(16)}
            db().put('forms/submissions/_salt', salt)
    return hashlib.sha256((salt['v'] + ip).encode()).hexdigest()[:16]


def rate_ok(ip, limit, window=600):
    now = time.time()
    with _lock:
        hits = [t for t in _hits.get(ip, []) if now - t < window]
        if len(_hits) > 5000:
            _hits.clear()
        if len(hits) >= limit:
            _hits[ip] = hits
            return False
        hits.append(now)
        _hits[ip] = hits
        return True


def origin_of(url):
    u = urllib.parse.urlparse(url or '')
    return f'{u.scheme}://{u.netloc}'.lower() if u.scheme in ('http', 'https') and u.netloc else ''


def allowed_origins(handler):
    c, s = ctx(), ctx().settings()
    out = {origin_of(f'http://{handler.headers.get("Host", "")}'), origin_of(f'https://{handler.headers.get("Host", "")}')}
    if s.get('liveUrl'):
        out.add(origin_of(s['liveUrl']))
    for d in [s.get('customDomain')] + [e.get('domain') for e in c.envs()]:
        if d:
            out |= {f'https://{d}', f'http://{d}', f'https://www.{d}'}
    out |= {origin_of(o) for o in conf().get('allowedOrigins') or []}
    if conf()['endpoint']:
        out.add(origin_of(conf()['endpoint']))
    try:
        from features import stats
        out |= stats.deployed_origins()              # my-site.pages.dev and the like
    except Exception:
        pass
    out.discard('')
    return out


def validate(form, values):
    errors, clean = {}, {}
    for f in form['fields']:
        k, t = f['id'], f['type']
        vals = [v.strip() for v in values.get(k, [])]
        v = vals[0] if vals else ''
        if t == 'hidden':
            clean[k] = v[:300]
            continue
        if t == 'checkbox' and f.get('options'):
            picked = [x for x in vals if x in f['options']]
            if f.get('required') and not picked:
                errors[k] = 'Choose at least one.'
            clean[k] = ', '.join(picked)
            continue
        if t in ('checkbox', 'consent'):
            if f.get('required') and v != 'yes':
                errors[k] = 'Please tick this box to go on.'
            clean[k] = 'yes' if v == 'yes' else ''
            continue
        if f.get('required') and not v:
            errors[k] = 'Please fill this in.' if t not in ('select', 'radio') else 'Please choose one.'
            continue
        if not v:
            clean[k] = ''
            continue
        if len(v) > int(f.get('maxlength') or (5000 if t == 'textarea' else 300)):
            errors[k] = 'This is too long.'
        elif t == 'email' and not EMAIL.match(v):
            errors[k] = 'Write an email address like name@example.com.'
        elif t == 'tel' and not re.fullmatch(r'[0-9 +().\-/]{5,30}', v):
            errors[k] = 'Write a phone number with digits, spaces and + only.'
        elif t == 'url' and not re.match(r'^https?://\S+\.\S+', v):
            errors[k] = 'Write the address with https:// in front.'
        elif t == 'number':
            try:
                n = float(v)
                if ('min' in f and n < f['min']) or ('max' in f and n > f['max']):
                    errors[k] = 'This number is out of range.'
            except ValueError:
                errors[k] = 'Write a number.'
        elif t == 'date' and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', v):
            errors[k] = 'Write a date like 2026-03-31.'
        elif t in ('select', 'radio') and v not in f.get('options', []):
            errors[k] = 'Choose one of the options.'
        clean[k] = v
    return clean, errors


def spam_reason(values, clean, kind=''):
    """kind: the type of lead. A security report has code and links in it, an application several links."""
    if any(v.strip() for v in values.get('_website', [])):
        return 'filled the hidden field'
    raw = (values.get('_t') or [''])[0]
    if raw:
        try:
            age = time.time() - int(raw) / 1000
        except ValueError:
            return 'bad timer'
        if age < conf()['minSeconds']:
            return 'sent too fast'
        if age > 86400 * 7 or age < -60:
            return 'stale page'
    text = ' '.join(clean.values())
    if len(re.findall(r'https?://|www\.', text, re.I)) > (12 if kind in ('security', 'careers') else 3):
        return 'too many links'
    if kind != 'security' and re.search(r'\[url=|<a\s+href', text, re.I):
        return 'link markup'
    return ''


def verify_turnstile(token, ip):
    secret = ctx().envfile.get('TURNSTILE_SECRET')
    if not secret:
        return True                                  # no secret: the site key alone is decoration, say so in the admin
    if not token:
        return False
    try:
        data = urllib.parse.urlencode({'secret': secret, 'response': token, 'remoteip': ip}).encode()
        with urllib.request.urlopen('https://challenges.cloudflare.com/turnstile/v0/siteverify', data, timeout=10) as r:
            return bool(json.loads(r.read()).get('success'))
    except Exception:
        return False


def came_from(handler, values, page):
    """Where the person came from. First the visit Analytics is following; without one, what their browser sent with the
    form: the campaign in the page's address, or the site that linked to it ('partial': only this page is known).
    None when neither says, or they asked not to be followed. Nothing is kept on their device."""
    from features import stats
    from features import _stats_parse as P
    came = stats.lead_source(handler, page)
    if came or '_r' not in values:
        return came
    if stats.conf()['respectGpc'] and (handler.headers.get('Sec-GPC') == '1' or handler.headers.get('DNT') == '1'):
        return None
    ref = values['_r'][0][:500]
    q = urllib.parse.parse_qs(values.get('_q', [''])[0].lstrip('?')[:1000])
    utm = {k: q[k][0][:64] for k in ('utm_source', 'utm_medium', 'utm_campaign', 'ref') if q.get(k)}
    own = {P.host_of(o) for o in allowed_origins(handler)}
    if not utm.get('utm_source') and not utm.get('ref') and ref and P.host_of(ref) in own:
        return None                                  # they came from another page of the site: the first one is not known
    got = P.source(ref, utm, own)
    return {**got, 'utm_source': utm.get('utm_source', ''), 'utm_medium': utm.get('utm_medium', ''), 'utm_campaign': utm.get('utm_campaign', ''),
            'landing': '', 'page': page if page.startswith('/') else '', 'pages': 0, 'env': '', 'partial': True}


def submit(handler):
    """POST /_forms/submit. Faces the internet: strict sizes, no echo of input, short answers."""
    try:
        return _submit(handler)
    except Exception as e:                              # never a stack trace to a visitor
        import sys
        import traceback
        sys.stderr.write(f'form submit failed: {traceback.format_exc()}\n')
        return _answer(handler, False, 'The form could not be sent. Please try again later.', status=500)


def _answer(handler, ok, message, status=200, errors=None, redirect=None, origin=None, js=True, extra=None):
    """extra: what features add to a sent form (a gated download's link). The page shows it; a form set to go to
    a thank-you page then offers that page as the next step ('next') instead of leaving before the link is seen."""
    headers = [('Vary', 'Origin')]
    if origin:
        headers.append(('Access-Control-Allow-Origin', origin))
    extra = extra or {}
    if js:
        body = {'ok': ok, 'message': message, **extra}
        if errors:
            body['errors'] = errors
        if redirect and extra.get('download'):
            body['next'] = redirect
        elif redirect:
            body['redirect'] = redirect
        return handler.json(body, status, headers=headers)
    if getattr(handler, 'plain_answer', ''):          # the page has no place to show an answer: a short page of its own, with the way back
        return handler.send(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                            f'<meta name="robots" content="noindex"><title>{"Sent" if ok else "Not sent"}</title>'
                            f'<body style="font:17px/1.6 system-ui,sans-serif;max-width:36em;margin:15vh auto;padding:0 24px"><p>{esc(message)}</p>'
                            f'<p><a href="{esc(handler.plain_answer)}">Back to the page</a></p>', 'text/html; charset=utf-8', status=status)
    handler.send_response(303)
    handler.send_header('Location', extra.get('download') or redirect or '/')
    handler.send_header('Content-Length', '0')
    handler.send_header('Cache-Control', 'no-store')
    for k, v in headers:
        handler.send_header(k, v)
    handler.end_headers()


def _submit(handler):
    origin = handler.headers.get('Origin') or ''
    allowed = allowed_origins(handler)
    ok_origin = origin if origin and origin_of(origin) in allowed else None
    ctype = (handler.headers.get('Content-Type') or '').split(';')[0].strip().lower()
    n = int(handler.headers.get('Content-Length') or 0)
    js = 'application/json' in (handler.headers.get('Accept') or '')
    if n > MAX_BODY:
        return _answer(handler, False, 'That is too much text for this form.', 413, origin=ok_origin, js=js)
    raw = handler.rfile.read(n) if n else b''
    if origin and not ok_origin:
        return _answer(handler, False, 'This form cannot be sent from that site.', 403, js=js)
    if ctype != 'application/x-www-form-urlencoded':
        return _answer(handler, False, 'Send the form as a web form.', 415, origin=ok_origin, js=js)
    values = urllib.parse.parse_qs(raw.decode('utf-8', 'replace'), keep_blank_values=True, max_num_fields=120)
    js = js or values.get('_js', [''])[0] == '1'
    fid = values.get('_form', [''])[0]
    form = all_forms().get(fid)
    referer = handler.headers.get('Referer') or ''
    back = referer if origin_of(referer) in allowed else (ok_origin or ctx().settings().get('liveUrl') or '/')
    back = back.split('#')[0]
    at = values.get('_p', [''])[0][:300]
    if at.startswith('/') and not at.startswith(('//', '/\\')) and origin_of(back):      # from another host the Referer has no page in it
        back = origin_of(back) + at
    if not form:
        return _answer(handler, False, 'This form no longer exists.', 404, origin=ok_origin, js=js, redirect=back)
    form = complete(form)
    p = f'cmsf-{fid}'
    site = bool(form.get('site'))
    handler.plain_answer = back if site and not js else ''     # a theme's form without JavaScript: see _answer
    ip = client_ip(handler)
    limit = int(conf()['rateLimit'] or 5)
    if not rate_ok(ip, limit if values.get('_t', [''])[0] else max(1, limit // 2)):
        return _answer(handler, False, 'Too many messages from here. Please wait a few minutes and try again.', 429,
                       origin=ok_origin, js=js, redirect=f'{back}#{p}-error')
    clean, errors = sf.clean(form, values) if site else validate(form, values)
    if errors:
        return _answer(handler, False, errors.get('_') or 'Please check the highlighted fields.', 400, errors=errors, origin=ok_origin, js=js,
                       redirect=f'{back}#{p}-error')
    if values.get('_preview', [''])[0] == '1':      # sent from a preview in the admin: checked, then nothing is kept
        return _answer(handler, True, 'Preview: the form works. Nothing was saved and no email was sent; '
                       'forms on the published site create leads.', 200, origin=ok_origin, js=js,
                       redirect=None if js else f'{back}#{p}-sent')
    kind = sf.lead_type(form, clean)
    reason = spam_reason(values, clean, kind)
    if not reason and not site and conf()['turnstileSiteKey'].strip():      # a theme's form has no Turnstile box to complete
        if not verify_turnstile(values.get('cf-turnstile-response', [''])[0], ip):
            return _answer(handler, False, 'Please complete the check that you are a person.', 400, origin=ok_origin, js=js,
                           redirect=f'{back}#{p}-error')
    entry = {'id': secrets.token_hex(6), 'time': ctx().stamp(), 'data': clean, 'page': back[:300], 'ip': ip_hash(ip),
             'ua': (handler.headers.get('User-Agent') or '')[:160], 'js': bool(values.get('_t', [''])[0]), 'read': False,
             'spam': bool(reason)}
    if reason:
        entry['reason'] = reason
    if site and sent_before(fid, entry):             # pressed twice, or the theme's script sent it again: one lead
        return _answer(handler, True, form['success']['message'], 200, origin=ok_origin, js=js)
    try:
        came = came_from(handler, values, at or referer)
    except Exception:
        came = None
    if came:
        entry['from'] = came
    if not reason or conf()['storeSpam']:
        store(fid, entry)
    extra = {}
    if not reason:
        threading.Thread(target=notify, args=(form, entry), daemon=True).start()
        for fn in ctx().features._each('form_sent'):     # e.g. a gated download's signed link (features/_gate.py)
            try:
                extra.update(fn(ctx(), form, entry, values, handler) or {})
            except Exception:
                import sys
                import traceback
                sys.stderr.write(f'form_sent failed: {traceback.format_exc()}\n')
    succ = form['success']
    go = succ['url'] if succ['mode'] == 'redirect' and succ['url'] else None
    return _answer(handler, True, succ['message'], 200, origin=ok_origin, js=js, redirect=go or (None if js else f'{back}#{p}-sent'),
                   extra=extra)


PUBLIC = {('POST', SUBMIT_PATH): submit}


# ================================================================ storing

def sub_key(fid, sid=''):
    return f'forms/submissions/{fid}/{sid}'


def store(fid, entry):
    db().put(sub_key(fid, entry['id']), entry)


def load_subs(fid):
    out = [db().get(k) for k in db().keys(sub_key(fid))]
    return sorted((s for s in out if s), key=lambda s: s.get('time', ''))


def sent_before(fid, entry):
    cut = (datetime.datetime.fromisoformat(entry['time']) - datetime.timedelta(minutes=10)).isoformat(timespec='seconds')
    return any(s.get('ip') == entry['ip'] and s.get('data') == entry['data'] and s.get('time', '') >= cut and bool(s.get('spam')) == entry['spam'] for s in load_subs(fid))


def update_subs(fid, ids, change):
    """change(entry) -> entry, or None to delete it."""
    with _lock:
        for sid in ids:
            s = db().get(sub_key(fid, sid))
            if not s:
                continue
            new = change(s)
            if new is None:
                db().delete(sub_key(fid, sid))
            else:
                db().put(sub_key(fid, sid), new)


def prune():
    days = int(conf()['retentionDays'] or 0)
    if days <= 0:
        return
    cut = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat(timespec='seconds')
    for fid in all_forms():
        old = [s['id'] for s in load_subs(fid) if s.get('time', '') < cut]
        update_subs(fid, old, lambda s: None)


def notify(form, entry):
    c = ctx()
    result = {}
    if delivery.off():
        result['notified'] = 'This site is a copy, so nobody was emailed'
    elif not c.mailer.status()['configured']:
        result['notified'] = 'Email is not set up, so nobody was emailed'
    elif not form['notify']['to'] and not form['autoresponder']['enabled']:
        result['notified'] = 'Nobody is set to get an email for this form'
    else:
        site = c.settings().get('siteName') or 'Website'
        labels = {f['id']: kit.text_of(f['label']) for f in form['fields']}
        rows = ''.join(f'<tr><th align="left" style="padding:6px 12px 6px 0;vertical-align:top">{esc(labels.get(k, k))}</th>'
                       f'<td style="padding:6px 0;white-space:pre-wrap">{esc(v)}</td></tr>' for k, v in entry['data'].items() if v)
        text = '\n'.join(f'{labels.get(k, k)}: {v}' for k, v in entry['data'].items() if v)
        reply = next((v for f in form['fields'] if f['type'] == 'email' for k, v in entry['data'].items() if k == f['id'] and EMAIL.match(v or '')), None)
        if form['notify']['to']:
            kind = sf.lead_type(form, entry['data'])
            who = re.sub(r'\s+', ' ', who_is(form, entry)['name'] or reply or '')[:80]
            subject = form['notify']['subject'] or (f'{dict(sf.TYPES)[kind]}' + (f' from {who}' if who else '') if form.get('site') else f'New message from the {form["name"]} form')
            src = source_of(entry)
            facts = [('Type', dict(sf.TYPES)[kind]), ('Source', src['label'] if src['label'] == src['channelName'] else f'{src["label"]} ({src["channelName"]})')]
            fact_html = ''.join(f'<br>{k}: {esc(v)}' for k, v in facts)
            fact_text = ''.join(f'\n{k}: {v}' for k, v in facts)
            try:
                c.mailer.send(form['notify']['to'], f'{subject}', f'<p>{esc(site)}: {esc(form["name"])}</p><table>{rows}</table>'
                              f'<p style="color:#666">Sent from {esc(entry["page"])}{fact_html}</p>', f'{text}\n\nSent from {entry["page"]}{fact_text}', reply_to=reply)
                result['notified'] = 'Emailed ' + ', '.join(form['notify']['to'])
            except Exception as e:
                result['notified'] = f'Email failed: {e}'[:300]
        ar = form['autoresponder']
        if ar['enabled'] and reply:
            body = ar['body'] or f'Thank you for your message. We will get back to you soon.\n\n{site}'
            body = body.replace('{site}', site).replace('{form}', form['name'])
            try:
                c.mailer.send(reply, (ar['subject'] or f'Thank you for contacting {site}').replace('{site}', site),
                              '<p>' + '</p><p>'.join(esc(x) for x in body.split('\n\n')) + '</p>', body)
                result['autoresponder'] = 'sent'
            except Exception as e:
                result['autoresponder'] = f'failed: {e}'[:300]
    update_subs(form['id'], [entry['id']], lambda s: {**s, **result})


# ================================================================ admin API

def api_list(h, login):
    used, places = used_on(), find_site_forms()
    out = []
    for f in all_forms().values():
        subs = load_subs(f['id'])
        out.append({**complete(f), 'type': sf.lead_type(f, {}), 'count': sum(1 for s in subs if not s.get('spam')), 'unread': sum(1 for s in subs if not s.get('spam') and not s.get('read')),
                    'spam': sum(1 for s in subs if s.get('spam')), 'last': max((s['time'] for s in subs if not s.get('spam')), default=None)})
    c = ctx()
    out.sort(key=lambda f: f['name'].lower())
    for f in out:
        if f.get('site'):                            # in the drafts, else (pages made from content) where a publish last found it
            f['on'] = places.get(f['id']) or f.get('pages') or []
    h.json({'forms': [f for f in out if not f.get('site')], 'siteForms': [f for f in out if f.get('site')], 'noAddress': no_address(),
            'leadTypes': [{'id': k, 'label': v} for k, v in sf.TYPES], 'designs': [{'id': i, 'name': n, 'description': d} for i, n, d in DESIGNS],
            'types': TYPES, 'templates': {k: v['name'] for k, v in TEMPLATES.items()}, 'settings': conf(), 'endpoint': endpoint(),
            'email': c.mailer.status(), 'turnstileSecret': bool(c.envfile.get('TURNSTILE_SECRET')),
            'usedOn': used, 'theme': tk.to_client(tk.get(c))})


def used_on():
    out = {}
    c = ctx()
    for p in c.walk(c.SITE, c.PAGE_EXT):
        t = c.read(p)
        for fid in set(re.findall(r'data-cms-form="([^"]+)"', t)):
            out.setdefault(fid, []).append(c.rel_of(p))
    return out


def _page_exists(url):
    """Whether an address on this site (/thanks, /thanks/, /media/guide.pdf) is a draft page, a file or a page a feature makes."""
    c = ctx()
    rel = urllib.parse.unquote(urllib.parse.urlsplit(url).path).lstrip('/')
    if '..' in rel.split('/'):
        return False
    stem = rel.rstrip('/')
    cands = [rel] if rel and not rel.endswith('/') else []
    cands += [f'{stem}/index.html' if stem else 'index.html', f'{stem}.html', f'{stem}.htm']
    if any((c.SITE / x).is_file() for x in cands if x):
        return True
    try:
        made = c.feature_pages()
    except Exception:
        return True                          # cannot tell: never block a save on it
    return any(x in made for x in cands)


def api_save(h, login):
    b = h.body_json()
    with _lock:
        forms_ = all_forms()
        fid = str(b.get('id') or '')
        if fid and (fid not in forms_ or forms_[fid].get('site')):
            raise ValueError('No such form')
        if not fid:
            fid = kit.new_id(b.get('name') or 'form', set(forms_))
        f = clean_form(b, fid, check_page=True)
        f['created'] = forms_.get(fid, {}).get('created') or ctx().stamp()
        f['updated'] = ctx().stamp()
        put_form(f)
    h.json(f)


def api_site(h, login):
    """What people choose for a form of the theme: its name and type, how it is sent, who is emailed, the thank-you."""
    b = h.body_json()
    with _lock:
        f = all_forms().get(str(b.get('id') or ''))
        if not f or not f.get('site'):
            raise ValueError('No such form')
        if b.get('mode', f['mode']) not in sf.MODES:
            raise ValueError('Choose how the form is sent')
        got = clean_form({**f, **{k: b[k] for k in ('name', 'leadType', 'submitLabel', 'success', 'notify') if k in b}, 'fields': [{'type': 'email', 'label': 'Email'}]}, f['id'], check_page=True)
        f = {**f, **{k: got[k] for k in ('name', 'submitLabel', 'success', 'notify')}, 'mode': b.get('mode', f['mode']),
             'leadType': got['leadType'] or f['leadType'], 'updated': ctx().stamp()}
        put_form(f)
    h.json(f)


def api_new(h, login):
    b = h.body_json()
    t = TEMPLATES.get(b.get('template')) or TEMPLATES['blank']
    with _lock:
        forms_ = all_forms()
        name = str(b.get('name') or t['name']).strip()[:80] or t['name']
        fid = kit.new_id(name, set(forms_))
        f = clean_form({**FORM_DEFAULTS, **t, 'name': name}, fid)
        f['created'] = f['updated'] = ctx().stamp()
        put_form(f)
    h.json(f)


def api_delete(h, login):
    fid = str(h.body_json().get('id', ''))
    with _lock:
        forms_ = all_forms()
        if fid not in forms_:
            raise ValueError('No such form')
        if forms_[fid].get('site') and fid in find_site_forms():
            raise ValueError('This form is part of your theme, so it comes back by itself. To keep it out of Leads, choose "Theme only".')
        used = used_on().get(fid)
        if used:
            shown = ['/' + re.sub(r'(^|/)index[.]html?$|[.]html?$', '', u).strip('/') for u in used[:3]]   # addresses, never file names
            raise ValueError(f'The form is on {", ".join(shown)}. Take it off those pages first.')
        db().delete(f'forms/defs/{fid}')
        update_subs(fid, [s['id'] for s in load_subs(fid)], lambda s: None)
    h.json({'ok': True})


def api_render(h, login):
    q = h.query()
    f = all_forms().get(q.get('id', ''))
    if not f and q.get('template') in TEMPLATES:
        f = complete({**TEMPLATES[q['template']], 'id': q['template']})
    if not f:
        return h.fail('No such form', 404)
    h.json({'html': render(f, q.get('design')), 'css': client_css()})


def api_preview(h, login):
    """Draw a form that is not saved yet, for the builder's preview."""
    b = h.body_json()
    f = clean_form(b, str(b.get('id') or 'preview'))
    h.json({'html': render(f, b.get('design')), 'css': client_css()})


def api_subs(h, login):
    q = h.query()
    fid = q.get('id', '')
    if fid not in all_forms():
        return h.fail('No such form', 404)
    subs = load_subs(fid)
    spam = q.get('spam') == '1'
    subs = [s for s in subs if bool(s.get('spam')) == spam]
    words = q.get('q', '').strip().lower()
    if words:
        subs = [s for s in subs if words in json.dumps(s['data'], ensure_ascii=False).lower()]
    h.json({'submissions': list(reversed(subs))[:1000], 'total': len(subs)})


def api_subs_change(h, login):
    b = h.body_json()
    fid = str(b.get('id', ''))
    ids = set(b.get('ids') or [])
    action = b.get('action')
    if fid not in all_forms():
        raise ValueError('No such form')
    if action == 'delete':
        if not ctx().can(login, 'forms.manage'):
            return h.fail('Your role does not allow this', 403)
        update_subs(fid, ids, lambda s: None)
    elif action in ('spam', 'notspam', 'read', 'unread'):
        key, val = ('spam', action == 'spam') if action in ('spam', 'notspam') else ('read', action == 'read')
        update_subs(fid, ids, lambda s: {**s, key: val})
    else:
        raise ValueError('Unknown action')
    h.json({'ok': True})


def safe_cell(v):
    v = str(v if v is not None else '')
    return "'" + v if v[:1] in ('=', '+', '-', '@', '\t', '\r') else v


def api_export(h, login):
    q = h.query()
    form = all_forms().get(q.get('id', ''))
    if not form:
        return h.fail('No such form', 404)
    subs = [s for s in load_subs(form['id']) if not s.get('spam')]
    keys = [f['id'] for f in form['fields'] if f['type'] != 'hidden'] + [f['id'] for f in form['fields'] if f['type'] == 'hidden']
    for s in subs:
        for k in s['data']:
            if k not in keys:
                keys.append(k)
    labels = {f['id']: kit.text_of(f['label']) for f in form['fields']}
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(['Received', 'Page'] + [labels.get(k, k) for k in keys])
    for s in subs:
        w.writerow([safe_cell(s['time']), safe_cell(s.get('page', ''))] + [safe_cell(s['data'].get(k, '')) for k in keys])
    name = f'{form["id"]}-submissions-{datetime.date.today().isoformat()}.csv'
    h.send('﻿' + buf.getvalue(), 'text/csv; charset=utf-8', headers=[('Content-Disposition', f'attachment; filename="{name}"')])


def api_settings(h, login):
    b = h.body_json()
    s = conf()
    ep = str(b.get('endpoint', s['endpoint']) or '').strip().rstrip('/')
    if ep and not re.match(r'^https?://[^/\s]+$', ep):
        raise ValueError('The form server is an address like https://cms.example.com, with nothing after the name')
    origins = [origin_of(o.strip()) for o in (b.get('allowedOrigins') if isinstance(b.get('allowedOrigins'), list)
                                              else re.split(r'[\s,]+', str(b.get('allowedOrigins') or ''))) if o.strip()]
    if any(not o for o in origins):
        raise ValueError('Write each site like https://www.example.com')
    key = str(b.get('turnstileSiteKey', s['turnstileSiteKey']) or '').strip()
    if key and not re.fullmatch(r'[0-9A-Za-z_-]{10,80}', key):
        raise ValueError('That does not look like a Turnstile site key')
    accent = str(b.get('accent', s['accent']) or '').strip()
    if accent and not re.fullmatch(r'#[0-9a-fA-F]{3,8}', accent):
        raise ValueError('Write the colour like #1f2937')
    new = {'endpoint': ep, 'allowedOrigins': origins, 'turnstileSiteKey': key, 'accent': accent,
           'retentionDays': max(0, min(int(b.get('retentionDays', s['retentionDays']) or 0), 3650)),
           'rateLimit': max(1, min(int(b.get('rateLimit', s['rateLimit']) or 5), 100)),
           'minSeconds': max(0, min(int(b.get('minSeconds', s['minSeconds']) or 0), 60)),
           'storeSpam': bool(b.get('storeSpam', s['storeSpam']))}
    kit.save_settings('forms', new)
    prune()
    h.json(conf())


def api_assets(h, login):
    """The runtime CSS and JS of forms, FAQs and the cookie banner, for previews in the admin and the editor."""
    out = {'forms': client_css(), 'theme': tk.to_client(tk.get(ctx()))}
    try:
        from features import faq, consent
        out['faq'] = faq.css()
        out['consent'] = consent.css()
    except Exception:
        pass
    h.json(out)


# ================================================================ leads: every person who sent a form, in one inbox

LEAD_STATUSES = [('new', 'New'), ('contacted', 'Contacted'), ('qualified', 'Qualified'), ('won', 'Won'), ('lost', 'Lost')]
LEAD_STATUS_IDS = {k for k, _ in LEAD_STATUSES}


def _field_value(form, s, test):
    for f in form.get('fields', []):
        v = s['data'].get(f['id'])
        if v and test(f, (f['id'] + ' ' + kit.text_of(f.get('label', ''))).lower()):
            return str(v)
    return ''


def source_of(s):
    """{'channel', 'channelName', 'label'}: the one source a lead is counted under, 'Not known' when nothing told it."""
    from features import _stats_parse as P
    f = s.get('from') if isinstance(s.get('from'), dict) else None
    if not f or not f.get('channel'):
        return {'channel': 'unknown', 'channelName': 'Not known', 'label': 'Not known'}
    name = P.CHANNELS.get(f['channel'], f['channel'])
    return {'channel': f['channel'], 'channelName': name, 'label': str(f.get('source') or f.get('ref') or name)[:60]}


def _came_from(s):
    """[[label, value]] for where the lead's visit came from (Analytics), [] when it was not counted."""
    try:
        from features import stats
        return stats.source_words(s.get('from') if isinstance(s.get('from'), dict) else None)
    except Exception:
        return []


def type_of(form, s):
    if s.get('type') in sf.TYPE_IDS:                 # set by hand
        return s['type']
    return 'download' if s.get('downloads') else sf.lead_type(form, s.get('data') or {})


def who_is(form, s):
    email = _field_value(form, s, lambda f, w: f['type'] == 'email' or 'email' in w)
    name = _field_value(form, s, lambda f, w: f['type'] == 'text' and 'name' in w and 'company' not in w and 'last' not in w)
    last = _field_value(form, s, lambda f, w: f['type'] == 'text' and ('last name' in w or 'surname' in w or 'lastname' in w))
    if last and last not in name:
        name = (name + ' ' + last).strip()
    return {'name': name, 'email': email}


def lead_of(form, s):
    """A submission as a lead: who it is (name, email, phone, company), what they wrote, its type and source, and where it stands."""
    name, email = who_is(form, s).values()
    message = _field_value(form, s, lambda f, w: f['type'] == 'textarea')
    return {'type': type_of(form, s), 'source': source_of(s), 'id': s['id'], 'form': form['id'], 'formName': form.get('name', form['id']), 'time': s.get('time', ''),
            'name': name[:200], 'email': email[:200],
            'phone': _field_value(form, s, lambda f, w: f['type'] == 'tel' or 'phone' in w)[:60],
            'company': _field_value(form, s, lambda f, w: f['type'] == 'text' and any(x in w for x in ('company', 'organisation', 'organization', 'business')))[:200],
            'message': message[:400], 'page': s.get('page', ''), 'read': bool(s.get('read')), 'from': _came_from(s),
            'status': s.get('status') if s.get('status') in LEAD_STATUS_IDS else 'new', 'notes': s.get('notes') or [],
            'downloads': [{'title': str(d.get('title') or ''), 'time': d.get('time') or ''} for d in (s.get('downloads') or []) if isinstance(d, dict)][-10:],
            'fields': [[kit.text_of(f.get('label', '')) or f['id'], s['data'].get(f['id'], '')] for f in form.get('fields', [])
                       if f['type'] not in ('hidden', 'consent') or s['data'].get(f['id'])]
                      + [[k, v] for k, v in s['data'].items() if not any(f['id'] == k for f in form.get('fields', []))]}


def all_leads():
    out = []
    for form in all_forms().values():
        out += [lead_of(form, s) for s in load_subs(form['id']) if not s.get('spam')]
    return sorted(out, key=lambda x: x['time'], reverse=True)


def _lead_match(x, words):
    return all(w in ' '.join(str(v) for v in (x['name'], x['email'], x['phone'], x['company'], x['message'], x['formName'],
                                                  x['source']['label'], ' '.join(str(b) for _, b in x['fields']))).lower() for w in words.split())


def api_leads(h, login):
    q = h.query()
    leads = all_leads()
    counts = {k: 0 for k, _ in LEAD_STATUSES}
    for x in leads:
        counts[x['status']] += 1
    forms = sorted({(x['form'], x['formName']) for x in leads}, key=lambda f: f[1].lower())
    types, sources = collections.Counter(x['type'] for x in leads), collections.Counter(x['source']['label'] for x in leads)
    if q.get('form'):
        leads = [x for x in leads if x['form'] == q['form']]
    if q.get('type'):
        leads = [x for x in leads if x['type'] == q['type']]
    if q.get('source'):
        leads = [x for x in leads if x['source']['label'] == q['source']]
    if q.get('status') in LEAD_STATUS_IDS:
        leads = [x for x in leads if x['status'] == q['status']]
    if q.get('q', '').strip():
        leads = [x for x in leads if _lead_match(x, q['q'].strip().lower())]
    h.json({'leads': leads[:2000], 'total': len(leads), 'counts': counts, 'all': sum(counts.values()),
            'unread': sum(1 for x in leads if not x['read']),
            'statuses': [{'id': k, 'label': v} for k, v in LEAD_STATUSES], 'forms': [{'id': i, 'name': n} for i, n in forms],
            'types': [{'id': k, 'label': v, 'n': types[k]} for k, v in sf.TYPES], 'sources': [{'id': k, 'n': n} for k, n in sources.most_common(60)],
            'canDelete': ctx().can(login, 'forms.manage')})


def api_leads_summary(h, login):
    """The report over the list: leads of the last ?days= against the days before, by type, source, page and day."""
    try:
        days = int(h.query().get('days') or 30)
    except ValueError:
        days = 30
    days = max(1, min(days, 365))
    today = datetime.date.fromisoformat(ctx().stamp()[:10])
    day = lambda back: (today - datetime.timedelta(days=back)).isoformat()
    first, before = day(days - 1), day(2 * days - 1)
    leads = all_leads()
    now = [x for x in leads if x['time'][:10] >= first]
    page = lambda x: sf.address(urllib.parse.urlsplit(x['page']).path.lstrip('/'))
    per = collections.Counter(x['time'][:10] for x in now)
    names, src = dict(sf.TYPES), {}
    for x in now:
        s = src.setdefault(x['source']['label'], {'id': x['source']['label'], 'label': x['source']['label'], 'channel': x['source']['channelName'], 'n': 0})
        s['n'] += 1
    count = lambda c, label=lambda k: k: [{'id': k, 'label': label(k), 'n': n} for k, n in c.most_common(8)]
    h.json({'days': days, 'total': len(now), 'before': sum(1 for x in leads if before <= x['time'][:10] < first), 'all': len(leads),
            'won': sum(1 for x in now if x['status'] == 'won'), 'open': sum(1 for x in now if x['status'] == 'new'),
            'types': count(collections.Counter(x['type'] for x in now), lambda k: names.get(k, k)),
            'sources': sorted(src.values(), key=lambda s: -s['n'])[:8], 'pages': count(collections.Counter(page(x) for x in now)),
            'perDay': [{'d': day(i), 'n': per.get(day(i), 0)} for i in range(days - 1, -1, -1)]})


def api_leads_change(h, login):
    """{items: [{form, id}], action: status|type|note|read|unread|spam|delete, status, type, note}"""
    b = h.body_json()
    items = [(str(i.get('form', '')), str(i.get('id', ''))) for i in (b.get('items') or []) if isinstance(i, dict)][:500]
    action = b.get('action')
    forms = all_forms()
    if not items or any(f not in forms for f, _ in items):
        raise ValueError('Choose leads first')
    if action == 'status':
        if b.get('status') not in LEAD_STATUS_IDS:
            raise ValueError('Unknown status')
        change = lambda s: {**s, 'status': b['status'], 'read': True}
    elif action == 'type':
        if b.get('type') not in sf.TYPE_IDS:
            raise ValueError('Unknown type')
        change = lambda s: {**s, 'type': b['type'], 'read': True}
    elif action == 'note':
        note = str(b.get('note') or '').strip()[:4000]
        if not note:
            raise ValueError('Write the note first')
        stamp = {'by': login, 'time': ctx().stamp(), 'text': note}
        change = lambda s: {**s, 'notes': (s.get('notes') or [])[-99:] + [stamp], 'read': True}
    elif action in ('read', 'unread'):
        change = lambda s: {**s, 'read': action == 'read'}
    elif action == 'spam':
        change = lambda s: {**s, 'spam': True, 'reason': 'marked by hand'}
    elif action == 'delete':
        if not ctx().can(login, 'forms.manage'):
            return h.fail('Your role does not allow this', 403)
        change = lambda s: None
    else:
        raise ValueError('Unknown action')
    by_form = {}
    for f, i in items:
        by_form.setdefault(f, set()).add(i)
    for f, ids in by_form.items():
        update_subs(f, ids, change)
    h.json({'ok': True})


def api_leads_export(h, login):
    leads = all_leads()
    buf = io.StringIO()
    w = csv.writer(buf)
    came = ['Channel', 'Source', 'Campaign', 'Landing page', 'Form page', 'Pages viewed before sending']
    w.writerow(['Received', 'Type', 'Status', 'Name', 'Email', 'Phone', 'Company', 'Form', 'Page', 'Message', 'Notes'] + came)
    labels, types = dict(LEAD_STATUSES), dict(sf.TYPES)
    for x in leads:
        f = {'Channel': x['source']['channelName'], 'Source': x['source']['label'], **dict(x.get('from') or [])}
        w.writerow([safe_cell(v) for v in (x['time'], types[x['type']], labels[x['status']], x['name'], x['email'], x['phone'], x['company'], x['formName'],
                                           x['page'], x['message'], ' | '.join(n['text'] for n in x['notes']))] + [safe_cell(f.get(k, '')) for k in came])
    name = f'leads-{datetime.date.today().isoformat()}.csv'
    h.send('﻿' + buf.getvalue(), 'text/csv; charset=utf-8', headers=[('Content-Disposition', f'attachment; filename="{name}"')])


ROUTES = {
    ('GET', 'forms'): ('site.view', api_list),
    ('POST', 'forms/save'): ('forms.manage', api_save),
    ('POST', 'forms/new'): ('forms.manage', api_new),
    ('POST', 'forms/site'): ('forms.manage', api_site),
    ('POST', 'forms/delete'): ('forms.manage', api_delete),
    ('GET', 'forms/render'): ('site.view', api_render),
    ('POST', 'forms/preview'): ('site.view', api_preview),
    ('GET', 'forms/submissions'): ('forms.view', api_subs),
    ('POST', 'forms/submissions'): ('forms.view', api_subs_change),
    ('GET', 'forms/export'): ('forms.view', api_export),
    ('POST', 'forms/settings'): ('forms.manage', api_settings),
    ('GET', 'forms/assets'): ('site.view', api_assets),
    ('GET', 'leads'): ('forms.view', api_leads),
    ('POST', 'leads'): ('forms.view', api_leads_change),
    ('GET', 'leads/summary'): ('forms.view', api_leads_summary),
    ('GET', 'leads/export'): ('forms.view', api_leads_export),
}


def on_start(c):
    kit.CTX['ctx'] = c

    def loop():
        while True:
            try:
                prune()
            except Exception:
                pass
            time.sleep(6 * 3600)
    threading.Thread(target=loop, daemon=True, name='forms-retention').start()
