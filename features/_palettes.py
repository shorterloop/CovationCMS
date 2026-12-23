"""Colour themes: about twenty named colours, each with a light and a dark value, put on the site's own CSS variables.

A site can define hundreds of colour variables; most point at each other. read_site() works out which few hold a real
colour, in light and in dark, and which of our named colours (ROLES) each belongs to. variables() turns a palette into new
values for them: the variable a role is known by takes the palette's colour, its relatives keep their distance from it
(a slightly lighter line stays slightly lighter), and a role the palette leaves out changes nothing.

Not a feature (the loader skips _ files); palettes.py has the routes, design.py writes the stylesheet.
"""
import math
import re

from . import _themekit as tk

# id, group, name, hint
ROLES = [
    ('page', 'Backgrounds', 'Page', 'Behind everything'),
    ('section', 'Backgrounds', 'Section', 'Bands and panels'),
    ('card', 'Backgrounds', 'Card', 'Cards, menus and fields'),
    ('soft', 'Backgrounds', 'Soft fill', 'Quiet boxes and hover'),
    ('heading', 'Text', 'Headings', ''),
    ('body', 'Text', 'Text', ''),
    ('quiet', 'Text', 'Quiet text', 'Captions and labels'),
    ('border', 'Lines', 'Lines and borders', ''),
    ('brandFill', 'Brand', 'Buttons', 'The main button and filled marks'),
    ('onBrand', 'Brand', 'Text on buttons', ''),
    ('link', 'Brand', 'Links', 'Links and highlighted words'),
    ('brandTint', 'Brand', 'Brand tint', 'Light brand backgrounds'),
    ('brandBorder', 'Brand', 'Brand border', ''),
    ('accent', 'Brand', 'Accent', 'Small marks in a second colour'),
    ('good', 'Status', 'Good', ''),
    ('goodBg', 'Status', 'Good, background', ''),
    ('warn', 'Status', 'Warning', ''),
    ('warnBg', 'Status', 'Warning, background', ''),
    ('danger', 'Status', 'Problem', ''),
    ('dangerBg', 'Status', 'Problem, background', ''),
]
ROLE_IDS = [r[0] for r in ROLES]
THEME_ROLES = ROLE_IDS[:14]             # what a ready-made or AI theme sets; the status colours stay the site's own

# The names a role goes by, best first. Order of the dict: who claims a variable first (a lone --text is the body text).
NAMES = {
    'page': 'color-bg-page bg-page page-bg color-background background color-bg bg body-bg bs-body-bg page paper canvas bg-primary',
    'section': 'color-bg-surface color-surface surface bg-surface bg-secondary bg-alt background-alt background-secondary section-bg',
    'card': 'color-bg-raised color-card card card-bg bg-card raised bg-elevated',
    'soft': 'color-bg-subtle color-bg-sunken color-bg-muted sunken bg-muted bg-subtle bg-soft bg-tertiary soft tint',
    'body': 'color-text-secondary text-secondary color-body body-color bs-body-color color-text text foreground fg ink',
    'heading': 'color-text-primary color-heading heading headings text-strong text-primary title ink',
    'quiet': 'color-text-tertiary color-text-muted color-muted text-muted muted-foreground muted ink-soft text-light',
    'border': 'color-border border border-color border-default bs-border-color line lines hairline rule',
    'brandFill': 'color-brand-fill btn-primary-bg color-primary color-brand color-accent primary brand accent bs-primary',
    'onBrand': 'color-on-brand color-on-primary on-brand on-primary on-accent btn-primary-text primary-foreground accent-contrast brand-contrast',
    'link': 'color-brand-text color-link brand-text link link-color primary-text accent-text accent-dark primary-dark brand-dark',
    'brandTint': 'color-brand-subtle color-bg-brand-tint brand-tint brand-soft primary-soft accent-soft primary-light accent-light brand-light',
    'brandBorder': 'color-brand-border brand-border primary-border accent-border',
    'accent': 'color-brand-mark color-secondary mark secondary accent-2 accent2 highlight',
    'good': 'color-success-text success-text color-success success',
    'goodBg': 'color-success-bg success-tint success-bg success-soft',
    'warn': 'color-warning-text warn-text warning-text color-warning warning warn',
    'warnBg': 'color-warning-bg warn-tint warning-bg warn-bg warning-soft',
    'danger': 'color-danger-text danger-text error-text color-danger color-error danger error',
    'dangerBg': 'color-danger-bg danger-tint danger-bg error-bg danger-soft',
}
HEX = re.compile(r'^#[0-9a-f]{6}$')
FIXED = re.compile(r'logo|google|facebook|linkedin|twitter|qr|shadow|scrim|overlay|code|avatar', re.I)
STATUS = re.compile(r'success|warn|danger|error|status|state|band|(^|-)st-|label|cat-|done|blocked|upgrade|badge|kpi|trial', re.I)
BG = re.compile(r'(^|-)(bg|background|surface|page|card|raised|sunken|fill|tint|panel|paper|canvas|th|row|col|input|field|track|header|nav)(-|$)|-bg$', re.I)
TEXT = re.compile(r'(^|-)(text|ink|fg|foreground|muted|faint|heading|title|icon|label|num|sub|link)(-|$)', re.I)
LINE = re.compile(r'(^|-)(border|hairline|line|rule|divider|outline|sep|dot)(-|$)', re.I)
OTHER = re.compile(r'(^|-)(on|btn|button|active|inverse|contrast|selection)(-|$)', re.I)      # made to sit on something else: not a plain text or background
KIND = {'bg': ('page', 'section', 'card', 'soft'), 'text': ('heading', 'body', 'quiet'), 'line': ('border',)}


# ================================================================ colours as numbers

def _lin(x):
    return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4


def _gam(x):
    return 12.92 * x if x <= .0031308 else 1.055 * x ** (1 / 2.4) - .055


def to_lab(rgb):
    """sRGB 0-255 to OKLab, where equal distances look equal."""
    r, g, b = (_lin(c / 255) for c in rgb[:3])
    l, m, s = (math.copysign(abs(v) ** (1 / 3), v) for v in (
        .4122214708 * r + .5363325363 * g + .0514459929 * b, .2119034982 * r + .6806995451 * g + .1073969566 * b,
        .0883024619 * r + .2817188376 * g + .6299787005 * b))
    return (.2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s,
            .0259040371 * l + .7827717662 * m - .808675766 * s)


def _raw(lab):
    L, a, b = lab
    l, m, s = ((L + .3963377774 * a + .2158037573 * b) ** 3, (L - .1055613458 * a - .0638541728 * b) ** 3, (L - .0894841775 * a - 1.291485548 * b) ** 3)
    return (4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
            -.0041960863 * l - .7034186147 * m + 1.707614701 * s)


def to_rgb(lab):
    """Back to sRGB; a colour screens cannot show loses strength, not its hue or lightness."""
    L, a, b = min(1, max(0, lab[0])), lab[1], lab[2]
    lo, hi = 0.0, 1.0
    if all(-1e-4 <= c <= 1.0001 for c in _raw((L, a, b))):
        lo = 1.0
    else:
        for _ in range(18):
            k = (lo + hi) / 2
            if all(-1e-4 <= c <= 1.0001 for c in _raw((L, a * k, b * k))):
                lo = k
            else:
                hi = k
    return tuple(round(255 * _gam(min(1, max(0, c)))) for c in _raw((L, a * lo, b * lo)))


def lch(L, c, h):
    return to_rgb((L, c * math.cos(math.radians(h)), c * math.sin(math.radians(h))))


def hex_of(rgb):
    return '#%02x%02x%02x' % tuple(int(c) for c in rgb[:3])


def chroma(lab):
    return math.hypot(lab[1], lab[2])


def hue(lab):
    return math.degrees(math.atan2(lab[2], lab[1])) % 360


def parse(v):
    """(r, g, b, alpha) of a CSS colour without var(), or None."""
    v = (v or '').strip().lower()
    if v == 'transparent':
        return (0, 0, 0, 0)
    m = re.fullmatch(r'#([0-9a-f]{3,8})', v)
    if m and len(m[1]) in (3, 4, 6, 8):
        h = m[1] if len(m[1]) > 4 else ''.join(c * 2 for c in m[1])
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (int(h[6:8], 16) / 255 if len(h) == 8 else 1,)
    m = re.fullmatch(r'(rgba?|hsla?|oklch)\(([^()]*)\)', v)
    if m:
        p = [x for x in re.split(r'[\s,/]+', m[2].strip()) if x]
        try:
            n = [float(re.sub(r'(%|deg)$', '', x)) for x in p]
        except ValueError:
            return None
        if len(n) not in (3, 4):
            return None
        a = (n[3] / 100 if p[3].endswith('%') else n[3]) if len(n) == 4 else 1
        if m[1].startswith('rgb'):
            return tuple(round(n[i] * 2.55) if p[i].endswith('%') else round(n[i]) for i in range(3)) + (a,)
        if m[1] == 'oklch':
            return lch(n[0] / 100 if p[0].endswith('%') else n[0], n[1] * .004 if p[1].endswith('%') else n[1], n[2]) + (a,)
        import colorsys
        return tuple(round(255 * c) for c in colorsys.hls_to_rgb(n[0] % 360 / 360, n[2] / 100, n[1] / 100)) + (a,)
    m = re.fullmatch(r'color-mix\(\s*in \w+\s*,(.*)\)', v, re.S)
    if m:
        parts = [re.fullmatch(r'\s*(.*?)(?:\s+([\d.]+)%)?\s*', x, re.S) for x in tk.split_top(m[1], ',')]
        if len(parts) == 2 and all(parts):
            a, b = parse(parts[0][1]), parse(parts[1][1])
            if a and b:
                p = float(parts[0][2]) / 100 if parts[0][2] else 1 - float(parts[1][2]) / 100 if parts[1][2] else .5
                al = a[3] * p + b[3] * (1 - p)
                return tuple(round((a[i] * a[3] * p + b[i] * b[3] * (1 - p)) / al) for i in range(3)) + (al,) if al else (0, 0, 0, 0)
    return {'white': (255, 255, 255, 1), 'black': (0, 0, 0, 1)}.get(v)


def over(c, back):
    """A see-through colour as it looks on a background."""
    return tuple(round(c[i] * c[3] + back[i] * (1 - c[3])) for i in range(3))


def contrast(a, b):
    def lum(c):
        r, g, b_ = (_lin(x / 255) for x in c[:3])
        return .2126 * r + .7152 * g + .0722 * b_
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


# ================================================================ the site's own variables

RULE = re.compile(r'([^{}]*)\{([^{}]*)\}')
DECL = re.compile(r'(--[\w-]+)\s*:\s*((?:[^;()]|\((?:[^()]|\([^()]*\))*\))+)')
ROOT = re.compile(r'^(:root|html|:host)$')
LIGHT = re.compile(r'''^(:root|html)?(\[data-(theme|mode|bs-theme|color-scheme)=["']?light["']?\]|\.light(-theme|-mode)?|\.theme-light)$''')
DARK = re.compile(r'''^(:root|html|body)?(\[data-(theme|mode|bs-theme|color-scheme)=["']?dark["']?\]|\.dark(-theme|-mode)?|\.theme-dark)$''')
_cache = {}


def read_vars(css):
    """({name: value} light, {selector: {name: value}} dark, light selectors) of a stylesheet."""
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    media, found = {}, []

    def dark_media(m):
        end = tk._block_end(css, m.end() - 1)
        found.append((m.start(), end, css[m.end():end - 1]))
    for m in re.finditer(r'@media[^{;]*prefers-color-scheme\s*:\s*dark[^{;]*\{', css):
        dark_media(m)
    for start, end, body in reversed(found):
        css = css[:start] + css[end:]
    for _, _, body in found:
        for sel, b in RULE.findall(body):
            if '--' in b and any(ROOT.match(s.strip()) or ':root:not(' in s for s in sel.split(',')):
                media.update((k, v.strip()) for k, v in DECL.findall(b))
    light, dark, sels = {}, {}, []
    for sel, b in RULE.findall(css):
        if '--' not in b:
            continue
        parts = [re.sub(r'\s+', '', s) for s in sel.split(';')[-1].split(',')]
        d = {k: re.sub(r'\s+', ' ', v).strip() for k, v in DECL.findall(b)}
        if any(ROOT.match(p) or LIGHT.match(p) for p in parts):
            light.update(d)
            sels += [p for p in parts if LIGHT.match(p) and p not in sels]
        for p in parts:
            if DARK.match(p):
                dark.setdefault(p, {}).update(d)
    if media:
        dark['@media'] = media
    return light, dark, sels


def resolve(name, vals, seen=()):
    v = vals.get(name)
    if v is None or name in seen or len(seen) > 12:
        return ''
    return re.sub(r'var\(\s*(--[\w-]+)\s*(?:,[^()]*)?\)', lambda m: resolve(m[1], vals, seen + (name,)) or '?', v)


def leaf_of(name, vals):
    """Follow --a: var(--b) down to the variable that holds the colour itself."""
    for _ in range(12):
        m = re.fullmatch(r'var\(\s*(--[\w-]+)\s*(?:,[^()]*)?\)', vals.get(name, ''))
        if not m:
            return name if name in vals else ''
        name = m[1]
    return ''


def _roles_of(vals):
    """{role: (variable, (r, g, b, a))}: the variable each named colour lives in, and its colour today."""
    out, taken = {}, set()
    for role, names in NAMES.items():
        for n in names.split():
            leaf = next((x for x in (leaf_of(pre + n, vals) for pre in ('--', '--c-', '--color-', '--clr-')) if x), '')
            c = parse(resolve(leaf, vals)) if leaf else None
            if c and c[3] > .04 and leaf not in taken:
                out[role] = (leaf, c)
                taken.add(leaf)
                break
    return out


def _side(vals):
    """One look of the site: its named colours, and which other variables hold a colour that belongs to one."""
    roles = _roles_of(vals)
    back = roles['card'][1][:3] if 'card' in roles else roles['page'][1][:3] if 'page' in roles else (255, 255, 255)
    flat = {r: over(c, back) for r, (_, c) in roles.items()}
    main = {leaf: r for r, (leaf, _) in roles.items()}
    brand = to_lab(roles['brandFill'][1]) if 'brandFill' in roles else None
    near = {}
    for name, raw in vals.items():
        if name in main or 'var(' in raw or FIXED.search(name):
            continue
        c = parse(raw)
        if not c or c[3] < .04:
            continue
        lab = to_lab(c)
        words = name[2:]
        status = bool(STATUS.search(words))
        if brand and chroma(brand) > .04 and chroma(lab) > .03 and abs((hue(lab) - hue(brand) + 180) % 360 - 180) < 22:
            near[name] = ('brand', c)                       # a shade of the brand colour
            continue
        if status or OTHER.search(words) or c[3] < .98 or chroma(lab) > .03:
            continue
        kinds = [k for k, rx in (('line', LINE), ('text', TEXT), ('bg', BG)) if rx.search(words)]
        best = min(((math.dist(lab, to_lab(flat[r])), r) for r in (KIND[kinds[0]] if kinds else ()) if r in flat), default=None)
        if best and best[0] < .1:
            near[name] = (best[1], c)
    return {'vals': vals, 'roles': roles, 'flat': flat, 'main': main, 'near': near}


def read_site(ctx):
    """The site's drafts: {'light': side, 'dark': side or None, 'sel': dark selector, 'lightSel': [...]} (cached)."""
    folder = ctx.SITE
    sig = tk.signature(ctx, folder)
    if _cache.get('sig') == (str(folder), sig):
        return _cache['site']
    pages, files = tk.page_files(ctx, folder), tk.css_files(ctx, folder)
    texts, seen = [], set()
    if pages:                                               # the home page's own order first
        for m in re.finditer(r'<link\b[^>]*>|<style\b([^>]*)>(.*?)</style>', ctx.read(pages[0]), re.S | re.I):
            if m[2] is not None:
                if 'cms' not in (m[1] or '') and 'blog-css' not in m[1]:
                    texts.append(m[2])
                continue
            href = re.search(r'href=["\']?([^"\'\s>]+)', m[0])
            p = tk.resolve_href(folder, pages[0], href[1]) if href and 'stylesheet' in m[0].lower() else None
            if p and p.suffix == '.css' and p.is_file() and p.name not in ('cms-design.css', 'cms-library.css') and p not in seen:
                seen.add(p)
                texts.append(ctx.read(p))
    main = len(texts)
    texts += [ctx.read(p) for p in files if p.resolve() not in seen and p not in seen]
    light, darks, sels = {}, {}, []
    for i, t in enumerate(texts):
        lt, dk, sl = read_vars(t)
        light = {**light, **lt} if i < main else {**lt, **light}
        sels += [s for s in sl if s not in sels]
        for s, d in dk.items():
            darks[s] = {**darks.get(s, {}), **d} if i < main else {**d, **darks.get(s, {})}
    sel = max(darks, key=lambda s: len(darks[s]), default='')
    dark = _side({**light, **darks[sel]}) if sel else None
    if dark and ('page' not in dark['roles'] or to_lab(dark['flat']['page'])[0] > .6):
        dark, sel = None, ''                                # a few variables under a dark selector are not a dark look
    site = {'light': _side(light), 'dark': dark, 'sel': sel, 'lightSel': sels}
    _cache.update(sig=(str(folder), sig), site=site)
    return site


def usable(site):
    r = site['light']['roles']
    return 'page' in r and 'body' in r and 'brandFill' in r


def current(site):
    return {t: {r: hex_of(c) for r, c in site[t]['flat'].items()} if site[t] else {} for t in ('light', 'dark')}


def uses(site):
    """{look: {role: [--variable, ...]}}: every variable a named colour moves, so the screen can show where it is used."""
    out = {}
    for t in ('light', 'dark'):
        side = site[t]
        out[t] = {r: [leaf] for r, (leaf, _) in side['roles'].items()} if side else {}
        for name, (r, _) in (side['near'].items() if side else ()):
            out[t].setdefault('brandFill' if r == 'brand' else r, []).append(name)
    return out


# ================================================================ a palette on the site's variables

def _css(rgb, a):
    return hex_of(rgb) if a > .995 else 'rgba(%d, %d, %d, %s)' % (*rgb[:3], round(a, 3))


def _new(side, pal):
    out = {}
    pal = {r: parse(v)[:3] for r, v in pal.items() if r in side['roles'] and hex_of(side['flat'][r]) != v}
    for r, rgb in pal.items():
        out[side['roles'][r][0]] = hex_of(rgb)
    old = to_lab(side['flat']['brandFill']) if 'brandFill' in side['flat'] else None
    new = to_lab(pal['brandFill']) if 'brandFill' in pal else None
    for name, (r, c) in side['near'].items():
        lab = to_lab(c)
        if r == 'brand':
            if new is None:
                continue
            k = chroma(lab) / max(chroma(old), .02)
            h, ch = hue(new), min(chroma(new) * k, .3)
            out[name] = _css(lch(lab[0], ch, h), c[3])
        elif r in pal:
            a, b = to_lab(side['flat'][r]), to_lab(pal[r])
            out[name] = _css(to_rgb(tuple(b[i] + lab[i] - a[i] for i in range(3))), c[3])
    return out


def variables(site, palette):
    """{'light': {--name: value}, 'dark': {...}} for a palette. Dark repeats what light changes, so neither leaks into the other."""
    light = _new(site['light'], palette.get('light') or {})
    if not site['dark']:
        return {'light': light, 'dark': {}}
    return {'light': light, 'dark': {**keep_dark(site, light), **_new(site['dark'], palette.get('dark') or {})}}


def keep_dark(site, names):
    """The dark look's own values of variables that are about to change in light."""
    return {n: site['dark']['vals'][n] for n in names if tk.SAFE.match(site['dark']['vals'].get(n, ''))} if site['dark'] else {}


def stylesheet(site, light, dark):
    def block(sel, d):
        return f'{sel} {{ ' + ' '.join(f'{k}: {v};' for k, v in d.items()) + ' }\n' if d else ''
    out = block(', '.join([':root'] + site['lightSel']), light)
    if site['sel'] == '@media':
        d = block(':root', dark)
        return out + (f'@media (prefers-color-scheme: dark) {{ {d.strip()} }}\n' if d else '')
    return out + block(site['sel'], dark)


# ================================================================ making palettes

def away(rgb, backs, want):
    """The nearest lightness of a colour that reads on all the backgrounds."""
    if min(contrast(rgb, b) for b in backs) >= want:
        return rgb
    lab = to_lab(rgb)
    down = sum(to_lab(b)[0] for b in backs) / len(backs) > .6
    for i in range(1, 101):
        L = lab[0] + (-i if down else i) / 100
        if not 0 <= L <= 1:
            break
        c = to_rgb((L, lab[1], lab[2]))
        if min(contrast(c, b) for b in backs) >= want:
            return c
    return (0, 0, 0) if down else (255, 255, 255)


def readable(side):
    """(the palette side with text that can be read, how many colours moved). Keeps hues; changes lightness only."""
    p = {r: parse(v)[:3] for r, v in side.items()}
    backs = [p[r] for r in ('page', 'section', 'card', 'soft') if r in p]
    for r, want in (('heading', 7), ('body', 5.5), ('quiet', 4.6)):
        if r in p and backs:
            p[r] = away(p[r], backs, want)
    if 'link' in p and backs:
        p['link'] = away(p['link'], backs + ([p['brandTint']] if 'brandTint' in p else []), 4.6)
    if 'onBrand' in p and 'brandFill' in p and contrast(p['onBrand'], p['brandFill']) < 4.6:
        p['onBrand'] = max(((255, 255, 255), (17, 19, 24)), key=lambda c: contrast(c, p['brandFill']))
        if contrast(p['onBrand'], p['brandFill']) < 4.6:
            p['brandFill'] = away(p['brandFill'], [p['onBrand']], 4.6)
    out = {r: hex_of(c) for r, c in p.items()}
    return out, sum(out[r] != side[r] for r in side)


def build(h, c, fill=.5, grey=None, tint=.006, paper=0.0, accent=None):
    """A whole palette from a few numbers: the brand's hue and strength, and how much colour the greys carry."""
    g = h if grey is None else grey
    a = (h + 150) % 360 if accent is None else accent
    light = {'page': lch(.975 - paper / 2, tint + paper / 2, g), 'section': lch(.988, tint * .6 + paper / 3, g), 'card': lch(1 - paper / 8, paper / 8, g),
             'soft': lch(.955 - paper / 2, tint * 1.4 + paper / 2, g), 'heading': lch(.25, tint * 3, g), 'body': lch(.34, tint * 3, g), 'quiet': lch(.48, tint * 3, g),
             'border': lch(.9, tint * 1.6 + paper / 2, g), 'brandFill': lch(fill, c, h), 'onBrand': (255, 255, 255), 'link': lch(min(fill, .47), c, h),
             'brandTint': lch(.955, min(c, .16) * .16, h), 'brandBorder': lch(.86, min(c, .16) * .38, h), 'accent': lch(.57, .16, a)}
    d = tint * 1.3
    dark = {'page': lch(.19, d, g), 'section': lch(.222, d, g), 'card': lch(.248, d, g), 'soft': lch(.268, d, g), 'heading': lch(.93, tint * .7, g),
            'body': lch(.81, tint, g), 'quiet': lch(.68, tint * 1.6, g), 'border': lch(.315, d, g), 'brandFill': lch(fill, c, h), 'onBrand': (255, 255, 255),
            'link': lch(.76, min(c, .13), h), 'brandTint': lch(.29, min(c, .16) * .3, h), 'brandBorder': lch(.43, min(c, .16) * .5, h), 'accent': lch(.68, .15, a)}
    return {t: readable({r: hex_of(v) for r, v in s.items()})[0] for t, s in (('light', light), ('dark', dark))}


READY = [
    ('ocean', 'Ocean', dict(h=240, c=.13, fill=.5, accent=45)),
    ('indigo', 'Indigo', dict(h=275, c=.19, fill=.5, accent=35)),
    ('forest', 'Forest', dict(h=155, c=.1, fill=.45, grey=130, accent=70)),
    ('teal', 'Teal', dict(h=195, c=.085, fill=.48, accent=30)),
    ('plum', 'Plum', dict(h=325, c=.14, fill=.45, accent=80)),
    ('clay', 'Clay', dict(h=42, c=.13, fill=.52, grey=75, paper=.02, accent=230)),
    ('paper', 'Paper and ink', dict(h=262, c=.09, fill=.36, grey=85, paper=.026, accent=35)),
    ('graphite', 'Graphite', dict(h=260, c=.012, fill=.32, tint=.003, accent=35)),
]


def ready_made():
    return [{'id': i, 'name': n, **build(**kw)} for i, n, kw in READY]


def clean(p):
    """A palette from the browser, the store or Claude: known roles and plain hex colours only. {} when there is none."""
    if not isinstance(p, dict):
        return {}
    out = {'id': re.sub(r'[^\w-]', '', str(p.get('id') or ''))[:40], 'name': ' '.join(re.sub(r'[<>{};]', '', str(p.get('name') or '')).split())[:60]}
    for t in ('light', 'dark'):
        side = p.get(t) if isinstance(p.get(t), dict) else {}
        out[t] = {}
        for r in ROLE_IDS:
            v = str(side.get(r) or '').strip().lower()
            if v and not HEX.match(v):
                raise ValueError(f'{r}: "{v[:30]}" is not a colour like #1a2b3c')
            if v:
                out[t][r] = v
    return out if out['light'] or out['dark'] else {}
