"""From your template: what the template's own buttons, fields, headings, colours and fonts are (worked out by
_themekit.py), shown and changed in Design, and put on library blocks when pages are built.

Library blocks (data-lib) keep their lib-* classes in the drafts; every build and /preview/ adds the template's
classes to their buttons, fields and headings (marked cms-tk, so library.css steps aside), so a block added before a
theme change follows the new theme. Overrides live in the store at 'design/themekit'.
"""
import re

from features import _themekit as tk

PRIMARY = ('lib-btn--primary', 'lib-btn--gradient', 'lib-btn--light')
SECONDARY = ('lib-btn--outline', 'lib-btn--secondary')
CLASS_ATTR = re.compile(r'(<(a|button|input|select|textarea|form|h1|h2|h3)\b[^>]*?\sclass=)(["\'])([^"\']*)\3', re.I)
CTX = {}


def ctx():
    return CTX['m']


def kit(env='preview'):
    return tk.get(ctx(), env)


def theme_classes(text, k):
    """Add the template's classes to library buttons, fields, forms and headings."""
    def fix(m):
        tag, cls = m.group(2).lower(), m.group(4).split()
        if 'cms-tk' in cls or not any(c.startswith('lib-') for c in cls):
            return m.group(0)
        add = []
        if 'lib-btn' in cls:
            kind = 'primary' if any(c in cls for c in PRIMARY) else 'secondary' if any(c in cls for c in SECONDARY) else ''
            if kind and tk.themed(k, kind):
                size = 'sm' if 'lib-btn--sm' in cls else 'lg' if 'lib-btn--lg' in cls else ''
                add = tk.btn(k, kind, size).split()
        elif 'lib-input' in cls:
            c = tk.field_input(k, tag)
            if c != 'cms-input':
                add = c.split()
        elif tag == 'form' and ('lib-form' in cls or 'lib-form-card' in cls):
            add = (tk.form_wrap(k) or tk.field_wrap(k)).split()
        elif tag in ('h1', 'h2') and f'lib-{tag}' in cls:
            add = tk.heading(k, tag).split()
        if not add and not ('lib-input' in cls and tk.field_input(k, tag) != 'cms-input'):
            return m.group(0)
        new = cls + [c for c in add if c not in cls] + ['cms-tk']
        return f'{m.group(1)}{m.group(3)}{" ".join(new)}{m.group(3)}'
    return CLASS_ATTR.sub(fix, text)


def transform_html(text, rel, env, c):
    if 'data-lib=' not in text or '</head>' not in text.lower():
        return text
    k = kit(env)
    head_end = text.lower().find('</head')
    body = theme_classes(text[head_end:], k)
    return tk.add_bridge(text[:head_end] + body, k)


# ---------------------------------------------------------------- admin API

def get_kit(handler, login):
    k = kit()
    handler.json({**tk.to_client(k), 'library': '/admin/design/library.css'})


def post_kit(handler, login):
    b = handler.body_json()
    over = {}
    for group, keys in (('buttons', ('primary', 'secondary', 'small', 'large')), ('input', ('class', 'select', 'textarea', 'field', 'form')),
                        ('heading', ('h1', 'h2', 'h3'))):
        g = {}
        for key in keys:
            v = (b.get(group) or {}).get(key)
            if v is None or v == '':
                continue
            v = tk.clean_classes(v)
            if v:
                g[key] = v
        if g:
            over[group] = g
    cols = {}
    for key, v in (b.get('colors') or {}).items():
        if key in ('accent', 'onAccent', 'text', 'bg', 'muted', 'border', 'link') and v:
            v = tk.safe(str(v))
            if not v or not (v.startswith('var(--') or tk.is_color(v)):
                raise ValueError(f'{key}: "{str(b["colors"][key])[:40]}" is not a colour')
            cols[key] = v
    if cols:
        over['colors'] = cols
    fonts = {}
    for key, v in (b.get('fonts') or {}).items():
        if key in ('body', 'heading') and v:
            if not re.fullmatch(r'[\w\s,\'"().-]{1,200}', str(v)):
                raise ValueError('Fonts: only font names, commas and quotes')
            fonts[key] = str(v)
    if fonts:
        over['fonts'] = fonts
    ctx().store.put(tk.STORE_KEY, over, note='Template look: ' + ('own picks' if over else 'back to what was found'))
    tk.forget()
    get_kit(handler, login)


ROUTES = {
    ('GET', 'design/themekit'): ('site.view', get_kit),
    ('POST', 'design/themekit'): ('design.edit', post_kit),
}


def on_start(c):
    CTX['m'] = c
