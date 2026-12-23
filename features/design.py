"""Site-wide design (colours, fonts, buttons, links, spacing) and the block library.

Design settings live in the store under 'design/settings'. Saving them writes site/cms-design.css, a draft file like any
other: it shows as a change and moves through the environments with the pages. Every page gets its contents
inlined as <style id="cms-design"> (no extra request), in /preview/ from the drafts and in each build from the
environment's own copy. Pages that use library blocks (data-lib) also get /cms-library.css, and
/cms-library.js when they hold a menu, tabs, a dropdown or another block that needs it (data-lib-js); both are published only while some page uses them.
"""
import json
import pathlib
import re
import urllib.error
import urllib.parse
import urllib.request

from . import _palettes as pal

HERE = pathlib.Path(__file__).resolve().parent
LIBRARY = HERE.parent / 'admin' / 'design'
CSS_FILE = 'cms-design.css'
HEADER = '/* Written by Design in the CMS admin. Change it there: edits here are replaced on the next save. */\n'

COLOR = re.compile(r'^(#[0-9a-fA-F]{3,8}|(rgb|rgba|hsl|hsla|oklch|oklab|lab|lch|color-mix)\([^;{}<>]{1,120}\)|var\(--[\w-]{1,60}\)|[a-zA-Z]{3,24})$')
SAFE = re.compile(r'^[^;{}<>\\@]{0,200}$')
FONT = re.compile(r'^[\w\s,\'"-]{1,200}$')
VAR = re.compile(r'^--[\w-]{1,60}$')
SELECTOR = re.compile(r'^[^{}<>;@\\]{1,400}$')

NAV_SELECTOR = 'nav a, header nav a, .lib-nav__link, .lib-nav__trigger, .lib-mega'
BUTTON_SELECTOR = '.btn, .button, a[class*="btn-"], button[class*="btn"], input[type="submit"]'
SCALES = {  # h1, h2, h3, h4
    'compact': ('clamp(2rem, 4vw, 2.75rem)', 'clamp(1.5rem, 2.8vw, 2rem)', '1.375rem', '1.125rem'),
    'normal': ('clamp(2.25rem, 5vw, 3.5rem)', 'clamp(1.75rem, 3.4vw, 2.5rem)', '1.5rem', '1.25rem'),
    'large': ('clamp(2.75rem, 6.5vw, 4.5rem)', 'clamp(2rem, 4vw, 3rem)', '1.75rem', '1.375rem'),
    'huge': ('clamp(3.25rem, 8vw, 6rem)', 'clamp(2.25rem, 5vw, 3.75rem)', '2rem', '1.5rem'),
}
SPACING = {'compact': 'clamp(40px, 6vw, 72px)', 'comfortable': 'clamp(56px, 8vw, 112px)', 'airy': 'clamp(80px, 11vw, 152px)'}
SIZES = {'sm': ('8px 16px', '.875rem'), 'md': ('12px 22px', '1rem'), 'lg': ('16px 30px', '1.0625rem')}
SHAPES = {'square': '0', 'rounded': '10px', 'pill': '999px'}

DEFAULTS = {
    'vars': {},                       # the theme's own CSS variables, changed: {'--accent': '#c00'}, in light and dark alike
    'varsLight': {}, 'varsDark': {},  # the same, for one look of a site that has both
    'palette': {},                    # the colour theme (features/_palettes.py): {id, name, light: {role: hex}, dark: {...}}
    'brand': '', 'brand2': '', 'onBrand': '', 'ink': '', 'muted': '', 'dark': '', 'onDark': '',
    'fontBody': '', 'fontHeading': '', 'fontButtons': '', 'fontNav': '', 'headingWeight': '', 'headingScale': '', 'headingTracking': '',
    'fontFaces': [],                  # [{family, url}] for .woff2 files in the site
    'buttons': {'shape': '', 'style': '', 'size': '', 'hover': '', 'applyTheme': False, 'selector': BUTTON_SELECTOR},
    'links': {'underline': '', 'color': ''},
    'spacing': '', 'container': 0, 'radius': '',
}


def load(ctx):
    data = ctx.store.get('design/settings', {}) or {}
    out = json.loads(json.dumps(DEFAULTS))
    for k, v in data.items():
        if k == 'palette':
            out[k] = v if isinstance(v, dict) else {}
        elif isinstance(out.get(k), dict) and isinstance(v, dict):
            out[k].update(v)
        elif k in out:
            out[k] = v
    return out


def clean(b):
    """Only values that are safe to write into a stylesheet. Bad values raise ValueError naming the field."""
    s = json.loads(json.dumps(DEFAULTS))

    def color(name, v):
        v = str(v or '').strip()
        if v and not COLOR.match(v):
            raise ValueError(f'{name}: "{v}" is not a colour')
        return v

    for group in ('vars', 'varsLight', 'varsDark'):
        out_vars = {}
        for k, v in (b.get(group) or {}).items():
            v = str(v or '').strip()
            if not VAR.match(str(k)):
                raise ValueError(f'{k} is not a CSS variable name')
            if v and not SAFE.match(v):
                raise ValueError(f'{k}: that value cannot be used')
            if v:
                out_vars[k] = v
        s[group] = out_vars
    s['palette'] = pal.clean(b.get('palette'))
    for k in ('brand', 'brand2', 'onBrand', 'ink', 'muted', 'dark', 'onDark'):
        s[k] = color(k, b.get(k))
    for k in ('fontBody', 'fontHeading', 'fontButtons', 'fontNav'):
        v = str(b.get(k) or '').strip()
        if v and not FONT.match(v):
            raise ValueError(f'{k}: only font names, commas and quotes')
        s[k] = v
    s['headingWeight'] = str(b.get('headingWeight') or '') if str(b.get('headingWeight') or '') in ('', '400', '500', '600', '700', '800', '900') else ''
    s['headingScale'] = b.get('headingScale') if b.get('headingScale') in SCALES else ''
    s['headingTracking'] = b.get('headingTracking') if b.get('headingTracking') in ('', 'tight', 'normal', 'wide') else ''
    faces = []
    for f in (b.get('fontFaces') or [])[:12]:
        fam, url = str(f.get('family') or '').strip(), str(f.get('url') or '').strip()
        if FONT.match(fam) and re.match(r'^/[\w./-]+\.(woff2?|ttf|otf)$', url) and '..' not in url:
            faces.append({'family': fam, 'url': url, 'weight': str(f.get('weight') or '100 900') if re.match(r'^\d{3}( \d{3})?$', str(f.get('weight') or '100 900')) else '100 900'})
    s['fontFaces'] = faces
    bt = b.get('buttons') or {}
    sel = str(bt.get('selector') or BUTTON_SELECTOR).strip()
    if not SELECTOR.match(sel):
        raise ValueError('Button selector: letters, dots, commas and brackets only')
    s['buttons'] = {'shape': bt.get('shape') if bt.get('shape') in SHAPES else '',
                    'style': bt.get('style') if bt.get('style') in ('filled', 'outline', 'ghost', 'gradient', 'soft') else '',
                    'size': bt.get('size') if bt.get('size') in SIZES else '',
                    'hover': bt.get('hover') if bt.get('hover') in ('lift', 'glow', 'darken', 'underline', 'none') else '',
                    'applyTheme': bool(bt.get('applyTheme')), 'selector': sel}
    ln = b.get('links') or {}
    s['links'] = {'underline': ln.get('underline') if ln.get('underline') in ('always', 'hover', 'never') else '', 'color': color('Link colour', ln.get('color'))}
    s['spacing'] = b.get('spacing') if b.get('spacing') in SPACING else ''
    try:
        c = int(b.get('container') or 0)
    except (TypeError, ValueError):
        c = 0
    s['container'] = c if 600 <= c <= 2400 else 0
    s['radius'] = str(b.get('radius')) if str(b.get('radius') or '') in ('0', '4', '8', '12', '16', '24') else ''
    return s


def colours_of(s, site):
    """The colour theme and the variables changed for one look. A variable changed by hand wins over the theme."""
    if not site or not (s['palette'] or s['varsLight'] or s['varsDark']):
        return ''
    v = pal.variables(site, s['palette'] if pal.usable(site) else {})
    light, dark = {**v['light'], **s['varsLight']}, {**pal.keep_dark(site, s['varsLight']), **v['dark'], **s['varsDark']}
    return pal.stylesheet(site, light, dark if site['dark'] else {})


def css_of(s, fonts=(), site=None):
    """The stylesheet for the settings and the site's fonts: CSS variables first, then the few rules that need them.
    site: the site's own variables (_palettes.read_site), for its colour theme."""
    root, rules = [], []
    colours = colours_of(s, site)
    for k, v in s['vars'].items():
        root.append(f'{k}: {v};')
    lib = {'--lib-brand': s['brand'], '--lib-brand-2': s['brand2'], '--lib-on-brand': s['onBrand'], '--lib-ink': s['ink'],
           '--lib-muted': s['muted'], '--lib-dark': s['dark'], '--lib-on-dark': s['onDark'],
           '--lib-font': s['fontBody'], '--lib-heading-font': s['fontHeading'],
           '--lib-space': SPACING.get(s['spacing'], ''), '--lib-container': f'{s["container"]}px' if s['container'] else '',
           '--lib-radius': f'{s["radius"]}px' if s['radius'] else '',
           '--lib-btn-radius': SHAPES.get(s['buttons']['shape'], '')}
    root += [f'{k}: {v};' for k, v in lib.items() if v]
    rules += font_faces(s, fonts)
    if s['fontBody']:
        rules.append(f'body {{ font-family: {s["fontBody"]} !important; }}')
    if s['fontNav']:
        rules.append(f'{NAV_SELECTOR} {{ font-family: {s["fontNav"]} !important; }}')
    if s['fontButtons']:
        rules.append(f'.lib-btn, {s["buttons"]["selector"]} {{ font-family: {s["fontButtons"]} !important; }}')
    h = []
    if s['fontHeading']:
        h.append(f'font-family: {s["fontHeading"]} !important;')
    if s['headingWeight']:
        h.append(f'font-weight: {s["headingWeight"]} !important;')
    if s['headingTracking']:
        h.append('letter-spacing: ' + {'tight': '-0.03em', 'normal': '0', 'wide': '0.02em'}[s['headingTracking']] + ' !important;')
    if h:
        rules.append('h1, h2, h3, h4, h5, h6 { ' + ' '.join(h) + ' }')
    if s['headingScale']:
        for i, size in enumerate(SCALES[s['headingScale']]):
            rules.append(f'h{i + 1} {{ font-size: {size} !important; }}')
    ln = s['links']
    if ln['color']:
        rules.append(f'a:not([class]) {{ color: {ln["color"]}; }}')
    if ln['underline'] == 'always':
        rules.append('a:not([class]) { text-decoration: underline; text-underline-offset: 3px; }')
    elif ln['underline'] == 'never':
        rules.append('a:not([class]) { text-decoration: none; }')
    elif ln['underline'] == 'hover':
        rules.append('a:not([class]) { text-decoration: none; } a:not([class]):hover { text-decoration: underline; text-underline-offset: 3px; }')
    bt = s['buttons']
    sels = ['.lib-btn--primary']
    if bt['applyTheme']:
        sels.append(bt['selector'])
    target = ', '.join(sels)
    hover_target = ', '.join(f'{x.strip()}:hover' for part in sels for x in part.split(','))
    b = []
    if bt['shape']:
        b.append(f'border-radius: {SHAPES[bt["shape"]]} !important;')
    if bt['size']:
        pad, fs = SIZES[bt['size']]
        b.append(f'padding: {pad} !important; font-size: {fs} !important;')
    style = {
        'filled': 'background: var(--lib-brand, #3b5bdb) !important; color: var(--lib-on-brand, #fff) !important; border-color: transparent !important;',
        'outline': 'background: transparent !important; color: var(--lib-brand, #3b5bdb) !important; border: 2px solid currentColor !important;',
        'ghost': 'background: transparent !important; color: var(--lib-brand, #3b5bdb) !important; border-color: transparent !important; box-shadow: none !important;',
        'gradient': 'background: linear-gradient(120deg, var(--lib-brand, #3b5bdb), var(--lib-brand-2, #8b5cf6)) !important; color: #fff !important; border-color: transparent !important;',
        'soft': 'background: color-mix(in srgb, var(--lib-brand, #3b5bdb) 14%, transparent) !important; color: var(--lib-brand, #3b5bdb) !important; border-color: transparent !important;',
    }.get(bt['style'])
    if style:
        b.append(style)
    if b:
        rules.append(f'{target} {{ {" ".join(b)} }}')
    hover = {'lift': 'transform: translateY(-2px); box-shadow: 0 10px 24px -10px rgb(0 0 0 / .35);',
             'glow': 'box-shadow: 0 0 0 4px color-mix(in srgb, var(--lib-brand, #3b5bdb) 28%, transparent);',
             'darken': 'filter: brightness(.9);', 'underline': 'text-decoration: underline; text-underline-offset: 3px;',
             'none': 'transform: none; box-shadow: none; filter: none;'}.get(bt['hover'])
    if hover:
        rules.append(f'{target} {{ transition: transform .18s ease, box-shadow .18s ease, filter .18s ease; }}')
        rules.append(f'{hover_target} {{ {hover} }}')
    if not root and not rules and not colours:
        return ''
    return HEADER + colours + (':root { ' + ' '.join(root) + ' }\n' if root else '') + '\n'.join(rules) + ('\n' if rules else '')


# ---- the library files, published while some page uses them

_scan = {'key': None, 'used': False}


def library_used(ctx):
    pages = ctx.walk(ctx.SITE, ctx.PAGE_EXT)
    key = tuple((str(p), p.stat().st_mtime_ns) for p in pages)
    if key != _scan['key']:
        _scan['key'], _scan['used'] = key, any('data-lib=' in ctx.read(p) for p in pages)
    return _scan['used']


def pages(ctx):
    if not library_used(ctx):
        return {}
    return {'cms-library.css': (LIBRARY / 'library.css').read_text(encoding='utf-8'),
            'cms-library.js': (LIBRARY / 'library.js').read_text(encoding='utf-8')}


_css_cache = {}


def design_css(folder):
    f = folder / CSS_FILE
    try:
        st = f.stat()
    except OSError:
        return ''
    key = (str(f), st.st_mtime_ns, st.st_size)
    if key not in _css_cache:
        text = f.read_text(encoding='utf-8', errors='replace')
        _css_cache.clear()
        _css_cache[key] = text.replace('</style', '<\\/style')
    return _css_cache[key]


PREVIEW_URL = re.compile(r'url\((["\']?)/(?!/|preview/)')
DESIGN_STYLE = re.compile(r'(<style[^>]*data-cms-style="design"[^>]*>)(.*?)(</style>)', re.S)


def critical_font(css):
    """The one woff2 file of the body text's font (or the headings' when the body keeps the theme's): preloaded."""
    m = re.search(r'(?:^|\n)body \{ font-family: ["\']?([^,;"\']+)', css) or re.search(r'h1, h2, h3, h4, h5, h6 \{ font-family: ["\']?([^,;"\']+)', css)
    if not m:
        return ''
    fam = m.group(1).strip().lower()
    best = ''
    for face in re.finditer(r'@font-face \{([^}]*)\}', css):
        body = face.group(1)
        f = re.search(r"font-family: '([^']+)'", body)
        u = re.search(r"url\('([^']+\.woff2)'\)", body)
        if not (f and u and f.group(1).lower() == fam) or 'italic' in body or 'latin-ext' in u.group(1) or '-ext-' in u.group(1):
            continue
        w = re.search(r'font-weight: ([\d ]+);', body)
        ws = w.group(1).split() if w else ['400']
        if int(ws[0]) <= 400 <= int(ws[-1]):
            return u.group(1)
        best = best or u.group(1)
    return best


def transform_html(text, rel, env, ctx):
    if '</head>' not in text and '</HEAD>' not in text:
        return text
    folder = ctx.SITE if env == 'preview' else ctx.env_src(env)
    add = []
    css = design_css(folder)
    if css and 'id="cms-design"' not in text:
        font = critical_font(css)
        if font and font not in text:
            add.append(f'<link rel="preload" href="{font}" as="font" type="font/woff2" crossorigin>')
    if 'data-lib=' in text and '/cms-library.css' not in text:
        # The library's stylesheet goes before the template's own (after the theme bridge), so the template wins every
        # tie; the library's looks are in :where() anyway. The site design below still comes last.
        from features import _themekit as tk
        text = tk.add_styles(text, tk.get(ctx, env), '<link rel="stylesheet" href="/cms-library.css">')
        if any(k in text for k in ('data-lib-nav', 'data-lib-tabs', 'data-lib-js', 'data-lib-dd', 'data-lib-dismiss', 'data-lib-step')) and '/cms-library.js' not in text:
            add.append('<script src="/cms-library.js" defer></script>')
    if css and 'id="cms-design"' not in text:
        add.append(f'<style id="cms-design">\n{css}</style>')
    if add:
        i = text.rfind('</head>')
        if i < 0:
            i = text.rfind('</HEAD>')
        # the library goes before the theme's own stylesheets would be ideal, but the page's design styles must win:
        # the site design and per-page styles use !important where they change the theme.
        text = text[:i] + '\n'.join(add) + '\n' + text[i:]
    if env == 'preview':                    # site-root pictures and fonts inside styles point at the drafts
        text = DESIGN_STYLE.sub(lambda m: m.group(1) + PREVIEW_URL.sub(lambda u: f'url({u.group(1)}/preview/', m.group(2)) + m.group(3), text)
        text = re.sub(r'(<style id="cms-design">)(.*?)(</style>)', lambda m: m.group(1) + PREVIEW_URL.sub(lambda u: f'url({u.group(1)}/preview/', m.group(2)) + m.group(3), text, flags=re.S)
    return text


# ---- fonts: uploaded files and Google Fonts copied into site/fonts/, so pages never call Google

FONTS_KEY = 'design/fonts'
FONT_DIR = 'fonts'
FONT_EXT = {'.woff2': 'woff2', '.woff': 'woff', '.ttf': 'truetype', '.otf': 'opentype'}
MAGIC = {'.woff2': (b'wOF2',), '.woff': (b'wOFF',), '.ttf': (b'\x00\x01\x00\x00', b'true'), '.otf': (b'OTTO',)}
MAX_FONT = 6 * 1024 * 1024
WEIGHT = re.compile(r'^\d{3}( \d{3})?$')
RANGE = re.compile(r'^U\+[0-9A-Fa-f?]{1,6}(-[0-9A-Fa-f]{1,6})?(, ?U\+[0-9A-Fa-f?]{1,6}(-[0-9A-Fa-f]{1,6})?)*$')
FALLBACK = {'sans-serif': 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif', 'serif': 'Georgia, "Times New Roman", serif',
            'display': 'system-ui, sans-serif', 'monospace': 'ui-monospace, Menlo, Consolas, monospace', 'handwriting': 'cursive'}
# A short list of well-made families: (name, kind, weights it has)
V = (100, 200, 300, 400, 500, 600, 700, 800, 900)
GOOGLE = [
    ('Inter', 'sans-serif', V), ('Roboto', 'sans-serif', V), ('Open Sans', 'sans-serif', V[2:8]), ('Lato', 'sans-serif', (100, 300, 400, 700, 900)),
    ('Montserrat', 'sans-serif', V), ('Poppins', 'sans-serif', V), ('Source Sans 3', 'sans-serif', V[1:]), ('Nunito', 'sans-serif', V[1:]),
    ('Work Sans', 'sans-serif', V), ('DM Sans', 'sans-serif', V), ('Manrope', 'sans-serif', V[1:8]), ('Plus Jakarta Sans', 'sans-serif', V[1:8]),
    ('Outfit', 'sans-serif', V), ('Space Grotesk', 'sans-serif', V[2:7]), ('IBM Plex Sans', 'sans-serif', V[:7]), ('Raleway', 'sans-serif', V),
    ('Rubik', 'sans-serif', V[2:]), ('Figtree', 'sans-serif', V[2:]), ('Sora', 'sans-serif', V[:8]), ('Urbanist', 'sans-serif', V),
    ('Playfair Display', 'serif', V[3:]), ('Merriweather', 'serif', (300, 400, 700, 900)), ('Lora', 'serif', V[3:7]),
    ('EB Garamond', 'serif', V[3:8]), ('Libre Baskerville', 'serif', (400, 700)), ('Cormorant Garamond', 'serif', V[2:7]),
    ('Fraunces', 'serif', V), ('DM Serif Display', 'serif', (400,)), ('Crimson Pro', 'serif', V[1:]), ('Source Serif 4', 'serif', V[1:]),
    ('Bebas Neue', 'display', (400,)), ('Oswald', 'display', V[1:7]), ('Archivo', 'sans-serif', V), ('Syne', 'display', V[3:8]),
    ('Abril Fatface', 'display', (400,)), ('JetBrains Mono', 'monospace', V[:8]), ('IBM Plex Mono', 'monospace', V[:7]),
    ('Fira Code', 'monospace', V[2:7]), ('Caveat', 'handwriting', V[3:7]),
]
GOOGLE_BY_NAME = {g[0]: g for g in GOOGLE}
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'


def fonts_of(ctx):
    out = []
    for f in ctx.store.get(FONTS_KEY, []) or []:
        if isinstance(f, dict) and f.get('family') and f.get('files'):
            out.append(f)
    return out


def stack_of(f):
    fam = f['family'].replace('"', '')
    return f'"{fam}", {FALLBACK.get(f.get("kind"), FALLBACK["sans-serif"])}'


def font_faces(s, fonts):
    rules = []
    for f in s.get('fontFaces') or []:          # from before the fonts manager
        fmt = FONT_EXT.get('.' + f['url'].rsplit('.', 1)[1])
        rules.append(f"@font-face {{ font-family: '{f['family'].strip(chr(39) + chr(34))}'; src: url('{f['url']}') format('{fmt}'); "
                     f"font-weight: {f['weight']}; font-display: swap; }}")
    for f in fonts:
        fam = f['family'].replace("'", '').replace('"', '')
        for x in f['files']:
            url = x.get('url', '')
            if not re.match(r'^/[\w./-]+$', url) or '..' in url:
                continue
            fmt = FONT_EXT.get('.' + url.rsplit('.', 1)[-1].lower())
            if not fmt:
                continue
            w = x.get('weight') if WEIGHT.match(str(x.get('weight') or '')) else '400'
            style = 'italic' if x.get('style') == 'italic' else 'normal'
            rng = f' unicode-range: {x["range"]};' if x.get('range') and RANGE.match(x['range']) else ''
            rules.append(f"@font-face {{ font-family: '{fam}'; src: url('{url}') format('{fmt}'); font-weight: {w}; "
                         f"font-style: {style}; font-display: swap;{rng} }}")
    return rules


def font_slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:40] or 'font'


def save_font_file(ctx, name, data, login):
    """Write a font file into site/fonts/ (a site file: it shows as a change and publishes like any other)."""
    p = ctx.site_path(f'{FONT_DIR}/{name}', set(FONT_EXT))
    if not p:
        raise ValueError('That file name cannot be used')
    with ctx.lock:
        existed = p.exists()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    ctx.store.log('edited' if existed else 'created', 'file:' + ctx.rel_of(p), f'{"Replaced" if existed else "Added"} font file {ctx.rel_of(p)}')
    return '/' + ctx.rel_of(p)


def put_font(ctx, font, note):
    fonts = [f for f in fonts_of(ctx) if f['id'] != font['id']]
    fonts.append(font)
    fonts.sort(key=lambda f: f['family'].lower())
    ctx.store.put(FONTS_KEY, fonts, note=note)
    return fonts


def write_css(ctx, login, s=None):
    s = s or load(ctx)
    css = css_of(s, fonts_of(ctx), pal.read_site(ctx))
    f = ctx.SITE / CSS_FILE
    with ctx.lock:
        if css:
            if not f.exists() or ctx.read(f) != css:
                ctx.write_text(f, css, login, 'design')
        elif f.exists():
            ctx.to_trash(f, 'design')
    return css


def fonts_payload(ctx):
    fonts = fonts_of(ctx)
    have = {f['family'] for f in fonts}
    return {'fonts': [{**f, 'stack': stack_of(f)} for f in fonts],
            'google': [{'family': g[0], 'kind': g[1], 'weights': list(g[2]), 'added': g[0] in have} for g in GOOGLE]}


def get_fonts(handler, login):
    handler.json(fonts_payload(CTX['m']))


def post_font_upload(handler, login):
    """Body: the font file. Query: family, weight (400 or '100 900'), style (normal|italic), name (the file's name)."""
    ctx = CTX['m']
    q = handler.query()
    family = (q.get('family') or '').strip()
    if not family or not FONT.match(family) or len(family) > 60:
        raise ValueError('Give the font a name: letters, numbers and spaces')
    ext = pathlib.PurePosixPath(q.get('name') or '').suffix.lower()
    if ext not in FONT_EXT:
        raise ValueError('Use a .woff2, .woff, .ttf or .otf file')
    weight = (q.get('weight') or '400').strip()
    if not WEIGHT.match(weight):
        raise ValueError('Weight: a number like 400, or a range like "100 900" for a variable font')
    style = 'italic' if q.get('style') == 'italic' else 'normal'
    data = handler.body_bytes(MAX_FONT)
    if not data or not data.startswith(MAGIC[ext]):
        raise ValueError(f'That is not a {ext[1:]} font file')
    fid = font_slug(family)
    name = f'{fid}-{weight.replace(" ", "-")}{"-italic" if style == "italic" else ""}{ext}'
    url = save_font_file(ctx, name, data, login)
    old = next((f for f in fonts_of(ctx) if f['id'] == fid), None)
    font = old or {'id': fid, 'family': family, 'kind': q.get('kind') if q.get('kind') in FALLBACK else 'sans-serif', 'source': 'upload', 'files': []}
    font['files'] = [x for x in font['files'] if not (x.get('weight') == weight and x.get('style', 'normal') == style and x['url'].rsplit('.', 1)[-1] == ext[1:])]
    font['files'].append({'url': url, 'weight': weight, 'style': style})
    font['files'].sort(key=lambda x: (x.get('style', ''), x.get('weight', '')))
    put_font(ctx, font, f'Font {family}: added {weight} {style}')
    write_css(ctx, login)
    handler.json(fonts_payload(ctx))


def fetch(url, limit):
    host = urllib.parse.urlparse(url).hostname or ''
    if urllib.parse.urlparse(url).scheme != 'https' or host not in ('fonts.googleapis.com', 'fonts.gstatic.com'):
        raise ValueError('Fonts come only from Google Fonts')
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/css,*/*;q=0.1'})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError('That font file is too large')
    return data


def google_css_faces(css):
    """[(subset, style, weight, url, unicode-range)] from a Google Fonts stylesheet, latin and latin-ext only."""
    out = []
    for m in re.finditer(r'/\*\s*([\w-]+)\s*\*/\s*@font-face\s*{([^}]*)}', css):
        subset, body = m.group(1), m.group(2)
        if subset not in ('latin', 'latin-ext'):
            continue
        get = lambda k: (re.search(k + r'\s*:\s*([^;]+);', body) or [None, ''])[1].strip()
        url = re.search(r'url\((https://fonts\.gstatic\.com/[^)\s]+\.woff2)\)', body)
        if url:
            out.append((subset, get('font-style') or 'normal', get('font-weight') or '400', url.group(1), get('unicode-range')))
    return out


def post_font_google(handler, login):
    """{family, weights: [400, 700], italic: bool}: copy the woff2 files into site/fonts/."""
    ctx = CTX['m']
    b = handler.body_json()
    g = GOOGLE_BY_NAME.get(b.get('family'))
    if not g:
        raise ValueError('Pick a font from the list')
    weights = sorted({int(w) for w in (b.get('weights') or [400, 700]) if str(w).isdigit() and int(w) in g[2]}) or [g[2][len(g[2]) // 2]]
    axes = ('ital,wght@' + ';'.join([f'0,{w}' for w in weights] + [f'1,{w}' for w in weights])) if b.get('italic') and g[1] not in ('display',) else 'wght@' + ';'.join(map(str, weights))
    url = 'https://fonts.googleapis.com/css2?family=' + urllib.parse.quote(g[0]).replace('%20', '+') + ':' + axes + '&display=swap'
    try:
        css = fetch(url, 400_000).decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        if e.code == 400 and b.get('italic'):
            raise ValueError(f'{g[0]} has no italic in those weights. Untick italic and try again.')
        return handler.fail(f'Google Fonts answered {e.code}. Try again later, or upload the font files instead.', 502)
    except (urllib.error.URLError, TimeoutError, OSError):
        return handler.fail('The server could not reach Google Fonts (no internet connection?). Upload the font files instead, '
                            'or try again when the server is online.', 502)
    faces = google_css_faces(css)
    if not faces:
        return handler.fail('Google Fonts sent no files for that font. Try other weights.', 502)
    fid = font_slug(g[0])
    files, by_url = [], {}
    try:
        for subset, style, weight, furl, rng in faces:
            if furl in by_url:                          # a variable font: one file for many weights
                rec = by_url[furl]
                lo, hi = rec['weight'].split(' ')[0], weight.split(' ')[-1]
                rec['weight'] = f'{min(lo, hi)} {max(lo, hi)}' if lo != hi else lo
                continue
            data = fetch(furl, MAX_FONT)
            if not data.startswith(b'wOF2'):
                raise ValueError('Google Fonts sent something that is not a font')
            name = f'{fid}-{weight.replace(" ", "-")}{"-italic" if style == "italic" else ""}{"-ext" if subset == "latin-ext" else ""}-{len(by_url)}.woff2'
            rec = {'url': save_font_file(ctx, name, data, login), 'weight': weight, 'style': style, 'range': rng, 'subset': subset}
            by_url[furl] = rec
            files.append(rec)
    except (urllib.error.URLError, TimeoutError, OSError):
        return handler.fail('The download stopped half way (connection lost). Try again.', 502)
    font = {'id': fid, 'family': g[0], 'kind': g[1], 'source': 'google', 'files': files, 'weights': weights}
    old = next((f for f in fonts_of(ctx) if f['id'] == fid), None)
    if old:                                             # files of the earlier download that are no longer used
        keep = {x['url'] for x in files}
        for x in old['files']:
            p = ctx.site_path(x['url'], set(FONT_EXT))
            if x['url'] not in keep and p and p.exists():
                ctx.to_trash(p, 'design')
    put_font(ctx, font, f'Font {g[0]} from Google Fonts')
    write_css(ctx, login)
    handler.json(fonts_payload(ctx))


def post_font_delete(handler, login):
    ctx = CTX['m']
    fid = str(handler.body_json().get('id') or '')
    font = next((f for f in fonts_of(ctx) if f['id'] == fid), None)
    if not font:
        raise ValueError('No such font')
    for x in font['files']:
        p = ctx.site_path(x['url'], set(FONT_EXT))
        if p and p.exists():
            with ctx.lock:
                ctx.to_trash(p, 'design')
            ctx.store.log('deleted', 'file:' + x['url'].lstrip('/'), f'Removed font file {x["url"].lstrip("/")}')
    ctx.store.put(FONTS_KEY, [f for f in fonts_of(ctx) if f['id'] != fid], note=f'Removed font {font["family"]}')
    s = load(ctx)
    fam = font['family'].replace('"', '')
    for k in ('fontBody', 'fontHeading', 'fontButtons', 'fontNav'):   # roles that used it go back to the theme's font
        if s.get(k, '').startswith(f'"{fam}"'):
            s[k] = ''
    ctx.store.put('design/settings', s)
    write_css(ctx, login, s)
    handler.json(fonts_payload(ctx))


# ---- admin API

def site_fonts(ctx):
    return [{'url': '/' + ctx.rel_of(p), 'name': p.stem} for p in ctx.walk(ctx.SITE, set(FONT_EXT))][:60]


def get_settings(handler, login):
    ctx = CTX['m']
    handler.json({'settings': load(ctx), 'css': design_css(ctx.SITE), 'fonts': fonts_payload(ctx)['fonts'],
                  'files': site_fonts(ctx), 'buttonSelector': BUTTON_SELECTOR, 'navSelector': NAV_SELECTOR})


def post_css(handler, login):
    handler.json({'css': css_of(clean(handler.body_json().get('settings') or {}), fonts_of(CTX['m']), pal.read_site(CTX['m']))})


def post_settings(handler, login):
    ctx = CTX['m']
    s = clean(handler.body_json().get('settings') or {})
    with ctx.lock:
        ctx.store.put('design/settings', s)
        css = write_css(ctx, login, s)
    handler.json({'settings': s, 'css': css})


CTX = {}


def on_start(ctx):
    CTX['m'] = ctx                      # the server module, for the routes (never import server)


ROUTES = {
    ('GET', 'design/settings'): ('site.view', get_settings),
    ('POST', 'design/settings'): ('design.edit', post_settings),
    ('POST', 'design/css'): ('design.edit', post_css),
    ('GET', 'design/fonts'): ('site.view', get_fonts),
    ('POST', 'design/fonts/upload'): ('design.edit', post_font_upload),
    ('POST', 'design/fonts/google'): ('design.edit', post_font_google),
    ('POST', 'design/fonts/delete'): ('design.edit', post_font_delete),
}
