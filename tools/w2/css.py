"""Turn the copy's stylesheets into web2's block stylesheet.

What a block is laid out as (grids, columns, order, alignment) is kept. What it looks like is
moved onto the Angular app's design system:
  - every font becomes Geist or Geist Mono;
  - font sizes snap to web2's ten-step type scale, weights to 400/500/600, line heights and
    letter spacing to the app's values;
  - radii snap to the app's 6px (controls) and 10px (cards), shadows to --shadow-1..4;
  - spacing in px snaps to the 4px grid;
  - colours that equal an app token become that token, so they follow the dark theme.
Rules for markup that no page of web2 contains (the old header, menus, footer, banner) are left out.
"""
import re

# ---- parsing --------------------------------------------------------------------------------------


class Rule:
    __slots__ = ('selectors', 'decls')

    def __init__(self, selectors, decls):
        self.selectors = selectors  # list of str
        self.decls = decls          # list of [prop, value, important]


class At:
    __slots__ = ('name', 'prelude', 'children', 'body')

    def __init__(self, name, prelude, children=None, body=None):
        self.name = name
        self.prelude = prelude
        self.children = children    # nested items (media, supports, container, layer)
        self.body = body            # raw declarations text (font-face, page) or keyframes items


def _strip_comments(s):
    out = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c in '"\'':
            j = i + 1
            while j < n and s[j] != c:
                j += 2 if s[j] == '\\' else 1
            out.append(s[i:j + 1])
            i = j + 1
        elif s.startswith('/*', i):
            j = s.find('*/', i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def _block_end(s, i):
    """Index of the } that closes the block whose { is at s[i]."""
    depth = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c in '"\'':
            j = i + 1
            while j < n and s[j] != c:
                j += 2 if s[j] == '\\' else 1
            i = j + 1
            continue
        if c == '(':
            # url(...) and other functions may hold braces or semicolons
            d = 1
            j = i + 1
            while j < n and d:
                if s[j] in '"\'':
                    q = s[j]
                    j += 1
                    while j < n and s[j] != q:
                        j += 2 if s[j] == '\\' else 1
                elif s[j] == '(':
                    d += 1
                elif s[j] == ')':
                    d -= 1
                j += 1
            i = j
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


def _split_top(s, sep):
    """Split on sep outside brackets and strings."""
    parts = []
    depth = 0
    cur = []
    q = None
    for c in s:
        if q:
            cur.append(c)
            if c == q:
                q = None
            continue
        if c in '"\'':
            q = c
        elif c in '([':
            depth += 1
        elif c in ')]':
            depth -= 1
        elif c == sep and depth == 0:
            parts.append(''.join(cur))
            cur = []
            continue
        cur.append(c)
    parts.append(''.join(cur))
    return parts


def parse_decls(body):
    out = []
    for d in _split_top(body, ';'):
        if ':' not in d:
            continue
        p, v = d.split(':', 1)
        p = p.strip()
        v = v.strip()
        imp = False
        if v.lower().endswith('!important'):
            imp = True
            v = v[:-10].strip()
        if p:
            out.append([p, v, imp])
    return out


def parse(css):
    css = _strip_comments(css)
    items = []
    i = 0
    n = len(css)
    while i < n:
        while i < n and css[i] in ' \t\r\n;':
            i += 1
        if i >= n:
            break
        j = css.find('{', i)
        k = css.find(';', i)
        if css[i] == '@' and (k >= 0 and (j < 0 or k < j)):
            i = k + 1  # @import, @charset, @layer a,b;
            continue
        if j < 0:
            break
        head = css[i:j].strip()
        end = _block_end(css, j)
        inner = css[j + 1:end]
        i = end + 1
        if head.startswith('@'):
            m = re.match(r'@([\w-]+)\s*(.*)', head, re.S)
            name, prelude = m.group(1).lower(), m.group(2).strip()
            if name in ('media', 'supports', 'container', 'layer', 'document'):
                items.append(At(name, prelude, children=parse(inner)))
            elif name.endswith('keyframes'):
                items.append(At(name, prelude, body=parse(inner)))
            else:
                items.append(At(name, prelude, body=inner))
        else:
            items.append(Rule([s.strip() for s in _split_top(head, ',') if s.strip()], parse_decls(inner)))
    return items


# ---- writing --------------------------------------------------------------------------------------

def write(items, indent=''):
    out = []
    for it in items:
        if isinstance(it, Rule):
            if not it.selectors or not it.decls:
                continue
            body = ';'.join('%s:%s%s' % (p, v, '!important' if imp else '') for p, v, imp in it.decls)
            out.append('%s%s{%s}' % (indent, ','.join(it.selectors), body))
        elif it.children is not None:
            inner = write(it.children, indent + '  ')
            if inner.strip():
                out.append('%s@%s %s{\n%s\n%s}' % (indent, it.name, it.prelude, inner, indent))
        elif isinstance(it.body, list):
            inner = write(it.body, indent + '  ')
            out.append('%s@%s %s{\n%s\n%s}' % (indent, it.name, it.prelude, inner, indent))
        else:
            out.append('%s@%s %s{%s}' % (indent, it.name, it.prelude, it.body))
    return '\n'.join(out)


# ---- the design system ----------------------------------------------------------------------------

def _px(tok):
    """A length token in px, or None."""
    m = re.fullmatch(r'(-?\d*\.?\d+)(px|rem|em)?', tok.strip())
    if not m:
        return None
    v = float(m.group(1))
    unit = m.group(2) or ''
    if unit == 'rem':
        return v * 16
    if unit == 'px' or (unit == '' and v == 0):
        return v
    return None


def font_size_token(px):
    if px < 12.5:
        return 'var(--fs-12)'
    if px < 13.5:
        return 'var(--fs-13)'
    if px < 15:
        return 'var(--fs-14)'
    if px < 17:
        return 'var(--fs-16)'
    if px < 19:
        return 'var(--fs-18)'
    if px < 21.5:
        return 'var(--fs-20)'
    if px < 26:
        return 'var(--fs-h3)'
    if px < 36:
        return 'var(--fs-h2)'
    if px < 52:
        return 'var(--fs-h1)'
    return 'var(--fs-display)'


def _largest_px(v):
    vals = [_px(m.group(0)) for m in re.finditer(r'-?\d*\.?\d+(px|rem)', v)]
    vals = [x for x in vals if x is not None]
    return max(vals) if vals else None


def snap_font_size(v):
    s = v.strip()
    if s.startswith('var(') or s in ('inherit', 'initial', 'unset', 'smaller', 'larger') or s.endswith('%'):
        return v
    if re.fullmatch(r'-?\d*\.?\d+em', s):
        e = float(s[:-2])
        return '%gem' % max(e, 0.75) if e < 0.75 else v
    px = _px(s)
    if px is None and re.match(r'(clamp|min|max|calc)\(', s):
        px = _largest_px(s)
    if px is None:
        return v
    return font_size_token(px)


def snap_weight(v):
    s = v.strip()
    if s.startswith('var('):
        return v
    if s == 'bold' or s == 'bolder':
        return '600'
    if s == 'normal':
        return '400'
    try:
        w = float(s)
    except ValueError:
        return v
    return '400' if w <= 450 else '500' if w <= 550 else '600'


def snap_line_height(v):
    s = v.strip()
    try:
        x = float(s)
    except ValueError:
        return v
    for limit, out in ((1.05, '1'), (1.18, '1.1'), (1.32, '1.25'), (1.45, '1.4'), (1.55, '1.5')):
        if x < limit:
            return out
    return '1.6'


def snap_tracking(v):
    s = v.strip()
    if s in ('normal', '0') or s.startswith('var('):
        return v
    m = re.fullmatch(r'(-?\d*\.?\d+)(em|px|rem)', s)
    if not m:
        return v
    x = float(m.group(1))
    em = x if m.group(2) == 'em' else x / 16
    if em < -0.005:
        return 'var(--tracking-title)'
    if em < 0.03:
        return '0'
    return 'var(--tracking-overline)'


def _radius_one(tok):
    px = _px(tok)
    if px is None:
        return tok
    if px == 0:
        return '0'
    if px >= 999:
        return 'var(--radius-pill)'
    if px >= 100:
        return tok
    if px < 7.5:
        return 'var(--radius-md)'
    return 'var(--radius-lg)'


def snap_radius(v):
    if 'var(' in v or 'calc(' in v:
        return v
    return ' / '.join(' '.join(_radius_one(t) for t in part.split()) for part in v.split('/'))


def snap_shadow(v):
    s = v.strip()
    if s in ('none', 'inherit', 'initial', 'unset') or s.startswith('var('):
        return v
    layers = _split_top(s, ',')
    if any('inset' in l for l in layers):
        return v
    blur = 0.0
    ring = True
    for l in layers:
        nums = [_px(t) for t in re.findall(r'-?\d*\.?\d+(?:px|rem)?', l)]
        nums = [x for x in nums if x is not None]
        if len(nums) >= 3:
            blur = max(blur, nums[2])
            if nums[2] > 0 or abs(nums[1]) > 0:
                ring = False
    if ring:
        return v  # 0 0 0 Npx: an outline drawn as a shadow
    if blur <= 3:
        return 'var(--shadow-1)'
    if blur <= 16:
        return 'var(--shadow-2)'
    if blur <= 30:
        return 'var(--shadow-3)'
    return 'var(--shadow-4)'


def _space_one(tok):
    m = re.fullmatch(r'(-?\d*\.?\d+)px', tok)
    if not m:
        return tok
    x = float(m.group(1))
    a = abs(x)
    if a < 2:
        return tok
    step = 4 if a <= 48 else 8
    r = round(a / step) * step
    return ('-' if x < 0 else '') + '%dpx' % r


def snap_space(v):
    if '(' in v:
        return v
    return ' '.join(_space_one(t) for t in v.split())


def font_family(v):
    s = v.lower()
    if s.strip().startswith('var('):
        return v
    if 'inherit' == s.strip():
        return v
    if any(k in s for k in ('mono', 'consolas', 'menlo', 'courier', 'code')):
        return 'var(--font-mono)'
    return 'var(--font-sans)'


SPACE_PROPS = {'padding', 'padding-top', 'padding-bottom', 'padding-left', 'padding-right', 'padding-inline',
               'padding-block', 'padding-inline-start', 'padding-inline-end', 'padding-block-start',
               'padding-block-end', 'margin', 'margin-top', 'margin-bottom', 'margin-left', 'margin-right',
               'margin-inline', 'margin-block', 'margin-block-start', 'margin-block-end', 'gap', 'row-gap',
               'column-gap', 'grid-gap'}


def transform_value(prop, v, colours):
    p = prop.lower()
    if p.startswith('--'):
        # a custom property that sets a text size goes on the scale like font-size itself
        if re.search(r'(font|text|title|kicker|body|label|eyebrow)[a-z-]*-size$', p):
            return snap_font_size(v)
        return v
    if p == 'font':
        # the size inside the shorthand ("11px var(--font-mono)", "500 10px/1.4 …") goes on the scale too
        return re.sub(r'(?<![\w.-])(\d*\.?\d+(?:px|rem))(?=\s*/|\s)', lambda m: snap_font_size(m.group(1)), v, count=1)
    if p == 'font-family':
        return font_family(v)
    if p == 'font-size':
        return snap_font_size(v)
    if p == 'font-weight':
        return snap_weight(v)
    if p == 'line-height':
        return snap_line_height(v)
    if p == 'letter-spacing':
        return snap_tracking(v)
    if p in ('border-radius', 'border-top-left-radius', 'border-top-right-radius', 'border-bottom-left-radius',
             'border-bottom-right-radius'):
        return snap_radius(v)
    if p == 'box-shadow':
        return snap_shadow(v)
    if p in SPACE_PROPS:
        v = snap_space(v)
    if p == 'text-transform' and v.strip() == 'capitalize':
        return 'none'
    # Colours equal to an app token become the token.
    def col(m):
        return colours.get(m.group(0).lower(), m.group(0))
    return re.sub(r'#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b', col, v)


# ---- selecting the rules web2 needs ---------------------------------------------------------------

STATE = re.compile(r'^(is-|has-|active$|open$|on$|selected$|current$|visible$|show$|hidden$|expanded$|collapsed$)')
_CLASS = re.compile(r'\.(-?[_a-zA-Z][\w-]*)')


def family(c):
    return re.split(r'__|--', c)[0]


def selector_needed(sel, classes, families):
    if re.search(r'(^|[\s>+~,(])(html|body|:root)\b', sel) or sel.startswith(':root') or sel.startswith('[data-theme'):
        return False
    cls = _CLASS.findall(sel)
    if not cls and '[' not in sel and '#' not in sel:
        return False  # bare element rules: web2's base stylesheet owns those
    for c in cls:
        if c in classes or STATE.match(c):
            continue
        if family(c) in families:
            continue
        return False
    return True


def prune(items, classes, families):
    out = []
    for it in items:
        if isinstance(it, Rule):
            sels = [s for s in it.selectors if selector_needed(s, classes, families)]
            if sels:
                out.append(Rule(sels, it.decls))
        elif it.children is not None:
            kids = prune(it.children, classes, families)
            if kids:
                out.append(At(it.name, it.prelude, children=kids))
        elif it.name == 'font-face':
            continue
        else:
            out.append(it)
    return out


def transform(items, colours):
    for it in items:
        if isinstance(it, Rule):
            it.decls = [[p, transform_value(p, v, colours), imp] for p, v, imp in it.decls]
        elif it.children is not None:
            transform(it.children, colours)
        elif isinstance(it.body, list):
            transform(it.body, colours)
    return items


def used_keyframes(items):
    names = set()

    def walk(xs):
        for it in xs:
            if isinstance(it, Rule):
                for p, v, _ in it.decls:
                    if p in ('animation', 'animation-name'):
                        names.update(re.findall(r'[A-Za-z_][\w-]*', v))
            elif it.children is not None:
                walk(it.children)
    walk(items)
    return names


def drop_unused_keyframes(items, used):
    out = []
    for it in items:
        if isinstance(it, At) and it.name.endswith('keyframes') and it.prelude.strip() not in used:
            continue
        if isinstance(it, At) and it.children is not None:
            it.children = drop_unused_keyframes(it.children, used)
        out.append(it)
    return out
