"""Makes blocks-front.css, the published pages' styles for the older block markup, from @wordpress/block-library 9.24.0.

    python3 make-front-css.py <block-library>/build-style > blocks-front.css

Each block's build-style/<block>/style.css and theme.css (plus common.css) is rewritten so it can only touch a post's
content, never the template around it:
  - every selector is scoped to .cms-blocks (the post body's wrapper) inside :where(), so the scope adds no specificity;
  - the "skin" rules (buttons, colours) are wrapped whole in :where(), so they have no specificity at all and the
    template's own rules win; their colours read the template's --cms-* variables;
  - rules for the editor only, and for blocks we do not offer, are left out.
features/blog.py inlines only the sections of the blocks a page uses (marked /*@block name*/). Class names are written
under neutral names (.wp-block-image becomes .cms-block-image): features/blog.py renames the classes in stored bodies the
same way when it makes a page (render_body).
"""
import re
import sys
import pathlib

BLOCKS = ['paragraph', 'heading', 'list', 'quote', 'pullquote', 'image', 'gallery', 'cover', 'media-text', 'video', 'audio',
          'file', 'embed', 'code', 'preformatted', 'verse', 'table', 'buttons', 'button', 'columns', 'group', 'separator',
          'spacer', 'details']
SKIN = re.compile(r'button|has-[a-z0-9-]*(?:color|background)|has-background|has-text-color|has-link-color|wp-element-button|is-style-outline')
EDITOR_ONLY = re.compile(r'block-editor|editor-styles-wrapper|components-|\[data-type|is-selected|wp-block-freeform|\.is-dark-theme|rich-text|#end-resizable')
PSEUDO = re.compile(r'((?:::?(?:before|after|marker|placeholder|first-letter|first-line|-webkit-details-marker|-moz-placeholder|-webkit-input-placeholder))+)$')
ACCENT = 'var(--cms-accent,var(--blg-accent,#32373c))'


def strip_comments(s):
    return re.sub(r'/\*.*?\*/', '', s, flags=re.S)


def parse(s):
    """[(prelude, body_or_children)] for a flat or nested stylesheet."""
    out, i, n = [], 0, len(s)
    while i < n:
        j = s.find('{', i)
        if j < 0:
            break
        prelude = s[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if s[k] == '{':
                depth += 1
            elif s[k] == '}':
                depth -= 1
            k += 1
        inner = s[j + 1:k - 1]
        if prelude.startswith('@media') or prelude.startswith('@supports'):
            out.append((prelude, parse(inner)))
        elif prelude.startswith('@'):
            out.append((prelude, inner.strip()))     # @keyframes and the like, kept as they are
        else:
            out.append((prelude, inner.strip()))
        i = k
    return out


def scope(sel):
    sel = sel.strip()
    sel = re.sub(r'^(?::root|html|body:not\(\.editor-styles-wrapper\)|body)\s*', '', sel)
    if not sel:
        return None
    m = PSEUDO.search(sel)
    pseudo = m.group(1) if m else ''
    base = sel[:m.start()] if m else sel
    if not base:
        return None
    if SKIN.search(base):
        return f':where(.cms-blocks {base}){pseudo}'
    return f':where(.cms-blocks) {base}{pseudo}'


def skin(body, selectors):
    if 'button' in selectors:
        body = re.sub(r'border-radius:\s*9999px', 'border-radius:var(--cms-radius,9999px)', body)
    return body


def emit(nodes, indent=''):
    out = []
    for prelude, body in nodes:
        if isinstance(body, list):
            inner = emit(body)
            if inner.strip():
                out.append(f'{prelude}{{{inner}}}')
            continue
        if prelude.startswith('@'):
            out.append(f'{prelude}{{{body}}}')
            continue
        if prelude.startswith(':root') and '{' not in body and body.lstrip().startswith('--'):
            continue                       # editor colour variables
        sels = [x for x in (s.strip() for s in split_selectors(prelude)) if x and not EDITOR_ONLY.search(x)]
        sels = [y for y in (scope(x) for x in sels) if y]
        if not sels or not body.strip():
            continue
        body = re.sub(r'\s*\n\s*', '', skin(body, prelude))
        out.append(','.join(sels) + '{' + body + '}')
    return '\n'.join(out)


def split_selectors(prelude):
    parts, depth, cur = [], 0, ''
    for ch in prelude:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(cur)
            cur = ''
        else:
            cur += ch
    parts.append(cur)
    return parts


def minify(css):
    css = re.sub(r'\s+', ' ', css)
    css = re.sub(r'\s*([{};,])\s*', r'\1', css)
    css = re.sub(r':\s+', ':', css)               # "color: red" -> "color:red"; a space before ":" is a descendant combinator and stays
    return css.replace(';}', '}')


def main(root):
    root = pathlib.Path(root)
    out = ['/* Styles for the older block markup (layouts, galleries, columns, buttons…) on published pages. Made by make-front-css.py',
           '   from @wordpress/block-library 9.24.0 (GPL-2.0-or-later, LICENSE-block-library.md). Scoped to .cms-blocks; colours and buttons defer to the template. */']
    common = strip_comments((root / 'common.css').read_text())
    common = re.sub(r'(?::root\s+)?\.has-[a-z0-9-]+-(?:color|background-color|border-color|gradient-background|font-size)\s*\{[^}]*\}', '', common)
    out.append('/*@block common*/')
    out.append(minify(emit(parse(common))))
    out.append(minify(LAYOUT))
    for b in BLOCKS:
        css = ''
        for f in ('style.css', 'theme.css'):
            p = root / b / f
            if p.is_file():
                css += strip_comments(p.read_text()) + '\n'
        body = emit(parse(css))
        if body.strip():
            out.append(f'/*@block {b}*/')
            out.append(minify(body))
    text = '\n'.join(out) + '\n'
    text = text.replace('.wp-', '.cms-').replace('class*=wp-', 'class*=cms-')      # neutral class names
    sys.stdout.write(text)


# What the block system adds on the server for block layouts (is-layout-*), and the default button look, at zero specificity
# (except the button text colour, at .cms-blocks level, so a template's link colour can't make a button unreadable).
LAYOUT = f'''
:where(.cms-blocks .is-layout-flex){{display:flex;flex-wrap:wrap;align-items:center;gap:.5em}}
:where(.cms-blocks .is-layout-flex.is-vertical){{flex-direction:column;align-items:flex-start}}
:where(.cms-blocks .is-layout-flex.is-nowrap){{flex-wrap:nowrap}}
:where(.cms-blocks .is-layout-flex > *){{margin:0}}
:where(.cms-blocks .is-content-justification-left){{justify-content:flex-start}}
:where(.cms-blocks .is-content-justification-center){{justify-content:center}}
:where(.cms-blocks .is-content-justification-right){{justify-content:flex-end}}
:where(.cms-blocks .is-content-justification-space-between){{justify-content:space-between}}
:where(.cms-blocks .is-layout-flex.is-vertical.is-content-justification-center){{align-items:center}}
:where(.cms-blocks .is-layout-flex.is-vertical.is-content-justification-right){{align-items:flex-end}}
:where(.cms-blocks .is-layout-flex.is-vertical.is-content-justification-stretch){{align-items:stretch}}
:where(.cms-blocks .wp-block-columns.is-layout-flex){{gap:2em}}
:where(.cms-blocks .wp-block-gallery.is-layout-flex){{gap:16px}}
:where(.cms-blocks .is-layout-constrained > *),:where(.cms-blocks .is-layout-flow > *){{margin-block-start:0;margin-block-end:0}}
:where(.cms-blocks .is-layout-constrained > * + *),:where(.cms-blocks .is-layout-flow > * + *){{margin-block-start:1em}}
:where(.cms-blocks .alignwide){{max-width:none}}
:where(.cms-blocks .wp-block-group.has-background){{padding:1.25em 2.375em}}
:where(.cms-blocks .wp-element-button,.cms-blocks .wp-block-button__link){{background-color:{ACCENT};color:var(--cms-on-accent,#fff);border-radius:var(--cms-radius,9999px);font-family:inherit;font-size:1em;line-height:1.3;padding:calc(.667em + 2px) calc(1.333em + 2px);text-decoration:none;border:0}}
:where(.cms-blocks .wp-block-button.is-style-outline > .wp-block-button__link){{background:transparent;border:2px solid currentColor}}
.cms-blocks .wp-block-button__link{{color:var(--cms-on-accent,#fff);text-decoration:none}}
.cms-blocks .is-style-outline>.wp-block-button__link{{color:{ACCENT}}}
:where(.cms-blocks .wp-block-file__button){{display:inline-block}}
:where(.cms-blocks) ul.wp-block-list{{list-style:disc}}:where(.cms-blocks) ol.wp-block-list{{list-style:decimal}}:where(.cms-blocks) .wp-block-list .wp-block-list{{list-style-type:circle}}
:where(.cms-blocks .wp-block-quote){{border-left:3px solid {ACCENT};padding-left:1em}}
:where(.cms-blocks .wp-block-pullquote){{border-top:3px solid {ACCENT};border-bottom:3px solid {ACCENT}}}
:where(.cms-blocks .wp-block-separator){{border:0;border-top:1px solid var(--cms-border,currentColor);opacity:.6}}
:where(.cms-blocks .wp-block-code),:where(.cms-blocks .wp-block-preformatted){{background:var(--cms-surface,rgba(127,127,127,.08));border:1px solid var(--cms-border,rgba(127,127,127,.25));border-radius:var(--cms-radius,8px);padding:.9em 1.1em;overflow:auto}}
:where(.cms-blocks .wp-block-details){{border:1px solid var(--cms-border,rgba(127,127,127,.25));border-radius:var(--cms-radius,8px);padding:.6em 1em}}
:where(.cms-blocks .wp-block-details summary){{cursor:pointer;font-weight:600}}
:where(.cms-blocks .wp-block-embed__wrapper iframe){{border:0}}
'''

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
