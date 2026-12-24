"""Colour themes for the site (Design > Colours): ready-made ones, the person's own, and ones Claude makes from a description.

A theme is a palette (features/_palettes.py): named colours in light and dark. Picking one only fills in the design settings;
the preview draws it, Save puts it in the drafts (features/design.py) and publishing takes it to the site, like any change.
"""
import json
import secrets

from . import _palettes as pal
from . import ai

STORE_KEY = 'design/palettes'
MOST = 40
CTX = {}

SIDE = {'type': 'object', 'additionalProperties': False, 'required': pal.THEME_ROLES, 'properties': {r: {'type': 'string'} for r in pal.THEME_ROLES}}
SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['themes'], 'properties': {'themes': {'type': 'array', 'items': {
    'type': 'object', 'additionalProperties': False, 'required': ['name', 'why', 'light', 'dark'],
    'properties': {'name': {'type': 'string'}, 'why': {'type': 'string'}, 'light': SIDE, 'dark': SIDE}}}}}
ASK = """Make 3 colour themes for this website from the request below. Each has a light and a dark look that clearly belong together.

What each colour is for:
{roles}

Rules:
- Every value is a six-digit hex colour such as #1a2b3c.
- Follow the request first: a colour it names is the buttons' colour (brandFill), as close as reading allows.
- light: page, section, card and soft are light and close to each other; dark: they are dark and close to each other, never pure black. Greys may lean slightly towards the brand or a warm tone.
- heading, body and quiet read easily on page, section, card and soft (at least 7, 5.5 and 4.6 to 1). link reads on them and on brandTint (4.6 to 1). onBrand reads on brandFill (4.6 to 1).
- brandTint is a faint background of the brand colour, brandBorder a soft line of it. accent is a second colour for small marks only.
- The three themes are different answers to the request, not small edits of one.
- name: two or three plain words. why: one short plain sentence on how it fits the request.
{base}
The site's colours today:
{today}

The request:
<request>
{ask}
</request>

Answer with JSON: {{"themes": [{{"name", "why", "light": {{...}}, "dark": {{...}}}}]}}"""


def saved(ctx):
    out = []
    for p in ctx.store.get(STORE_KEY, []) or []:
        try:
            c = pal.clean(p)
        except ValueError:
            continue
        if c:
            out.append(c)
    return out


def get_palettes(handler, login):
    ctx = CTX['m']
    site = pal.read_site(ctx)
    handler.json({'usable': pal.usable(site), 'roles': [dict(zip(('id', 'group', 'label', 'hint'), r)) for r in pal.ROLES], 'current': pal.current(site), 'uses': pal.uses(site),
                  'dark': site['sel'], 'ready': pal.ready_made(), 'saved': saved(ctx)})


def post_save(handler, login):
    ctx = CTX['m']
    p = pal.clean(handler.body_json())
    if not p:
        raise ValueError('There are no colours to keep yet')
    if not p['name']:
        raise ValueError('Give the theme a name')
    with ctx.lock:
        mine = saved(ctx)
        if not any(x['id'] == p['id'] for x in mine) or not p['id'].startswith('own-'):
            p['id'] = 'own-' + secrets.token_hex(4)
        mine = [p if x['id'] == p['id'] else x for x in mine] if any(x['id'] == p['id'] for x in mine) else mine + [p]
        if len(mine) > MOST:
            raise ValueError(f'You can keep up to {MOST} colour themes. Remove one first.')
        ctx.store.put(STORE_KEY, mine, note=f'Colour theme {p["name"]}')
    handler.json({'palette': p, 'saved': mine})


def post_delete(handler, login):
    ctx = CTX['m']
    pid = str(handler.body_json().get('id') or '')
    with ctx.lock:
        mine = saved(ctx)
        left = [x for x in mine if x['id'] != pid]
        if len(left) == len(mine):
            raise ValueError('No such colour theme')
        ctx.store.put(STORE_KEY, left, note='Removed a colour theme')
    handler.json({'saved': left})


def _sides(p):
    return '\n'.join(f'{t}: ' + json.dumps({r: p[t][r] for r in pal.THEME_ROLES if r in p[t]}) for t in ('light', 'dark') if p.get(t))


def post_ai(handler, login):
    """{ask, base?}: three themes from a description. base is the theme on screen, for "the same but warmer"."""
    ctx = CTX['m']
    b = handler.body_json()
    try:
        ask = str(b.get('ask') or '').strip()[:1500]
        if not ask:
            raise ai.AIError('Describe the theme you want first.', 400)
        if not ai.configured():
            raise ai.AIError('AI is not set up. Add an Anthropic API key in Settings → Advanced → Keys and connections.', 400)
        site = pal.read_site(ctx)
        if not pal.usable(site):
            raise ai.AIError('This template has no colour variables a theme could change.', 400)
        limited = ai.allow(login)
        if limited:
            raise ai.AIError(limited, 429)
        base = pal.clean(b.get('base'))
        prompt = ASK.format(roles='\n'.join(f'- {i}: {label}' + (f' ({hint})' if hint else '') for i, _, label, hint in pal.ROLES if i in pal.THEME_ROLES),
                            base=f'\nStart from this theme, which is on the screen now, and change what the request says:\n{_sides(base)}\n' if base else '',
                            today=_sides(pal.current(site)), ask=ask.replace('</request>', ''))
        meta = {}
        text = ai.unfence(ai.call(prompt, effort='low', max_tokens=12000, meta=meta, task='palette', schema=SCHEMA), 'json')
        try:
            found = json.loads(text).get('themes') or []
        except (ValueError, AttributeError):
            found = []
        out = []
        for t in found[:3]:
            try:
                p = pal.clean({**t, 'id': 'ai-' + secrets.token_hex(4)})
            except (ValueError, TypeError):
                continue
            if any(r not in p.get(side, {}) for side in ('light', 'dark') for r in pal.THEME_ROLES):
                continue
            moved = 0
            for side in ('light', 'dark'):
                p[side], n = pal.readable({r: p[side][r] for r in pal.THEME_ROLES})
                moved += n
            out.append({**p, 'name': p['name'] or f'Theme {len(out) + 1}', 'why': str(t.get('why') or '').strip()[:240], 'adjusted': moved})
        if not out:
            raise ai.AIError('Claude did not return a usable colour theme. Try again or reword the request.', 502)
        used = meta.get('model') or ai.model()
        handler.json({'themes': out, 'model': used, 'cost': ai.price_of(used, meta.get('usage'))})
    except ai.AIError as e:
        handler.json({'error': str(e), 'setup': not ai.configured()}, e.status)


def on_start(ctx):
    CTX['m'] = ctx


ROUTES = {
    ('GET', 'design/palettes'): ('site.view', get_palettes),
    ('POST', 'design/palettes/save'): ('design.edit', post_save),
    ('POST', 'design/palettes/delete'): ('design.edit', post_delete),
    ('POST', 'design/palettes/ai'): ('ai.use', post_ai),
}
