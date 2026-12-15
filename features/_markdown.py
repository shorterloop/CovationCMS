"""Markdown for the SEO skills' reports: to safe HTML (the admin's report view and the HTML export) and to a PDF.

Only what the skills write: headings, paragraphs, lists (nested by indent), tables, fenced code, quotes, rules, links,
bold, italic and inline code. Everything is escaped first; links keep only http, https, mailto, # and relative addresses.
No raw HTML passes through.
"""
import html as htmllib
import re

SAFE_URL = re.compile(r'^(https?:|mailto:|#|/|\./|\.\./|[\w.-]+(/|$))', re.I)


def esc(s):
    return htmllib.escape(str(s or ''), quote=True)


def inline(text):
    """One line of Markdown to HTML (escaped)."""
    codes = []

    def keep_code(m):
        codes.append(m.group(1))
        return f'\x00{len(codes) - 1}\x00'
    t = re.sub(r'`([^`]+)`', keep_code, str(text))
    t = esc(t)

    def link(m):
        label, url = m.group(1), htmllib.unescape(m.group(2)).strip()
        if not SAFE_URL.match(url) or url.lower().startswith('javascript'):
            return label
        ext = url.lower().startswith(('http:', 'https:'))
        extra = ' target="_blank" rel="noopener noreferrer"' if ext else ''
        return f'<a href="{esc(url)}"{extra}>{label}</a>'
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)(?:\s+&quot;[^&]*&quot;)?\)', link, t)
    t = re.sub(r'(?<![\w"=/])(https?://[^\s<]+[^\s<.,;:)\]])', lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener noreferrer">{m.group(1)}</a>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'__(.+?)__', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', t)
    t = re.sub(r'(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])', r'<em>\1</em>', t)
    t = re.sub(r'~~(.+?)~~', r'<del>\1</del>', t)
    return re.sub(r'\x00(\d+)\x00', lambda m: f'<code>{esc(codes[int(m.group(1))])}</code>', t)


def _table(rows):
    cells = [[c.strip() for c in re.split(r'(?<!\\)\|', r.strip().strip('|'))] for r in rows]
    head, body = cells[0], [r for r in cells[2:]]
    align = []
    for c in cells[1]:
        align.append('right' if c.endswith(':') and not c.startswith(':') else 'center' if c.startswith(':') and c.endswith(':') else '')
    def td(tag, c, i):
        a = align[i] if i < len(align) and align[i] else ''
        style = ' style="text-align:%s"' % a if a else ''
        return f'<{tag}{style}>{inline(c)}</{tag}>'
    out = ['<div class="md-table"><table><thead><tr>' + ''.join(td('th', c, i) for i, c in enumerate(head)) + '</tr></thead><tbody>']
    for r in body:
        out.append('<tr>' + ''.join(td('td', c, i) for i, c in enumerate(r)) + '</tr>')
    out.append('</tbody></table></div>')
    return ''.join(out)


def to_html(md):
    """Markdown text to an HTML fragment."""
    lines = str(md or '').replace('\r\n', '\n').split('\n')
    out, i, para = [], 0, []

    def flush():
        if para:
            out.append('<p>' + '<br>'.join(inline(x) for x in para) + '</p>')
            para.clear()
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith('```') or s.startswith('~~~'):
            flush()
            fence, lang = s[:3], s[3:].strip()
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence):
                buf.append(lines[i])
                i += 1
            dl = ' data-lang="%s"' % esc(lang) if lang else ''
            out.append(f'<pre class="md-code"{dl}><code>{esc(chr(10).join(buf))}</code></pre>')
            i += 1
            continue
        if not s:
            flush()
            i += 1
            continue
        if s.startswith('<!--'):
            while i < len(lines) and '-->' not in lines[i]:
                i += 1
            i += 1
            continue
        m = re.match(r'^(#{1,6})\s+(.*?)\s*#*$', s)
        if m:
            flush()
            n = len(m.group(1))
            out.append(f'<h{n}>{inline(m.group(2))}</h{n}>')
            i += 1
            continue
        if re.match(r'^(-{3,}|\*{3,}|_{3,})$', s):
            flush()
            out.append('<hr>')
            i += 1
            continue
        if s.startswith('|') and i + 1 < len(lines) and re.match(r'^\|?\s*:?-{2,}', lines[i + 1].strip()):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(lines[i])
                i += 1
            out.append(_table(rows))
            continue
        if s.startswith('>'):
            flush()
            buf = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                buf.append(lines[i].strip()[1:].lstrip())
                i += 1
            out.append('<blockquote>' + to_html('\n'.join(buf)) + '</blockquote>')
            continue
        if re.match(r'^\s*([-*+]|\d+[.)])\s+', line):
            flush()
            block = []
            while i < len(lines) and (re.match(r'^\s*([-*+]|\d+[.)])\s+', lines[i]) or (lines[i].startswith(('  ', '\t')) and lines[i].strip())):
                block.append(lines[i])
                i += 1
            out.append(_list(block))
            continue
        para.append(s)
        i += 1
    flush()
    return '\n'.join(out)


def _list(block):
    """Nested lists from indented items."""
    def indent(l):
        return len(l) - len(l.lstrip(' \t').replace('\t', '    '))
    base = indent(block[0])
    ordered = bool(re.match(r'^\s*\d+[.)]', block[0]))
    tag = 'ol' if ordered else 'ul'
    items, cur = [], None
    for l in block:
        m = re.match(r'^(\s*)([-*+]|\d+[.)])\s+(.*)$', l)
        if m and indent(l) <= base:
            cur = [m.group(3), []]
            items.append(cur)
        elif cur is not None:
            cur[1].append(l)
    out = [f'<{tag}>']
    for text, sub in items:
        chk = re.match(r'^\[( |x|X)\]\s+(.*)$', text)
        lead = (f'<input type="checkbox" disabled{" checked" if chk.group(1).lower() == "x" else ""}> ' + inline(chk.group(2))) if chk else inline(text)
        subs = [x for x in sub if x.strip()]
        inner = _list(subs) if subs and re.match(r'^\s*([-*+]|\d+[.)])\s+', subs[0]) else ('<br>' + '<br>'.join(inline(x.strip()) for x in subs) if subs else '')
        out.append(f'<li>{lead}{inner}</li>')
    out.append(f'</{tag}>')
    return ''.join(out)


DOC_CSS = """body{font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:#1d2433;max-width:56rem;margin:2.5rem auto;padding:0 1.25rem}
h1{font-size:1.75rem;line-height:1.25;margin:0 0 1rem;color:#242e63}h2{font-size:1.3rem;margin:2rem 0 .6rem;color:#242e63;border-bottom:1px solid #e6e8ef;padding-bottom:.3rem}
h3{font-size:1.08rem;margin:1.5rem 0 .4rem}h4,h5,h6{font-size:1rem;margin:1.2rem 0 .3rem}p,ul,ol,blockquote,pre,.md-table{margin:0 0 1rem}
a{color:#b4597f}code{font:13px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;background:#f3f4f8;padding:.1em .3em;border-radius:4px}
pre{background:#f6f7fb;border:1px solid #e6e8ef;border-radius:8px;padding:.8rem 1rem;overflow:auto}pre code{background:none;padding:0}
blockquote{border-left:3px solid #e58ab4;margin-left:0;padding:.2rem 1rem;color:#4a5168;background:#fbf6f9}
.md-table{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid #e1e4ec;padding:.45rem .6rem;text-align:left;vertical-align:top}
th{background:#f4f5f9}hr{border:0;border-top:1px solid #e6e8ef;margin:2rem 0}.meta{color:#5b6278;font-size:13px;margin-bottom:2rem}
@media print{body{margin:0;max-width:none}a{color:inherit}h2{break-after:avoid}pre,table{break-inside:avoid}}"""


def document(title, sections, meta=''):
    """A standalone HTML document: [(heading or '', markdown)] rendered one after another."""
    body = ''.join((f'<hr><h2 class="file">{esc(h)}</h2>' if h else '') + to_html(md) for h, md in sections)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="robots" content="noindex"><title>{esc(title)}</title><style>{DOC_CSS}</style></head><body>'
            + ('<p class="meta">%s</p>' % esc(meta) if meta else '') + f'{body}</body></html>')


def plain(md):
    """Markdown as plain text blocks for the PDF: [(kind, text)] with kind h1..h3, p, li, code, row."""
    out = []
    lines = str(md or '').replace('\r\n', '\n').split('\n')
    i = 0
    while i < len(lines):
        s = lines[i].rstrip()
        if s.strip().startswith('```'):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith('```'):
                buf.append(lines[i])
                i += 1
            out.append(('code', '\n'.join(buf)))
            i += 1
            continue
        t = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1 (\2)', s)
        t = re.sub(r'\*\*(.+?)\*\*|__(.+?)__', lambda m: m.group(1) or m.group(2), t)
        t = re.sub(r'`([^`]+)`', r'\1', t)
        m = re.match(r'^\s*(#{1,6})\s+(.*)$', t)
        if m:
            out.append(('h' + str(min(3, len(m.group(1)))), m.group(2).strip('# ')))
        elif re.match(r'^\s*\|?\s*:?-{2,}', t):
            pass
        elif t.strip().startswith('|'):
            out.append(('row', '  ·  '.join(c.strip() for c in t.strip().strip('|').split('|'))))
        elif re.match(r'^\s*([-*+]|\d+[.)])\s+', t):
            out.append(('li', re.sub(r'^\s*([-*+]|\d+[.)])\s+', '', t)))
        elif t.strip() and not t.strip().startswith('<!--'):
            if out and out[-1][0] == 'p' and lines[i - 1].strip():
                out[-1] = ('p', out[-1][1] + ' ' + t.strip())
            else:
                out.append(('p', t.strip()))
        i += 1
    return out


def pdf(title, sections, meta=''):
    """The report as PDF bytes (the CMS's own PDF writer: built-in fonts, Latin text)."""
    from ._health_pdf import PDF
    doc = PDF(footer=title[:80])
    x, w = doc.margin, doc.w - 2 * doc.margin
    y = doc.margin
    y = doc.para(x, y, title, width_=w, size=18, bold=True, color=(0.14, 0.18, 0.39)) + 4
    if meta:
        y = doc.para(x, y, meta, width_=w, size=9, color=(0.4, 0.42, 0.5)) + 10
    for head, md in sections:
        if head:
            y = doc.ensure(y + 10, 40)
            y = doc.para(x, y, head, width_=w, size=13, bold=True, color=(0.14, 0.18, 0.39)) + 4
        for kind, text in plain(md):
            if kind in ('h1', 'h2', 'h3'):
                size = {'h1': 15, 'h2': 13, 'h3': 11.5}[kind]
                y = doc.ensure(y + 8, 30)
                y = doc.para(x, y, text, width_=w, size=size, bold=True, color=(0.14, 0.18, 0.39)) + 3
            elif kind == 'li':
                y = doc.para(x + 12, y, '•  ' + text, width_=w - 12, size=10) + 2
            elif kind == 'row':
                y = doc.para(x, y, text, width_=w, size=9, color=(0.25, 0.27, 0.35)) + 1
            elif kind == 'code':
                for ln in text.split('\n')[:80]:
                    y = doc.para(x + 8, y, ln or ' ', width_=w - 8, size=8.5, color=(0.3, 0.3, 0.38))
                y += 4
            else:
                y = doc.para(x, y, text, width_=w, size=10) + 5
    return doc.output()
