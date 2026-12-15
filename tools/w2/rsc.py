"""Read the data a page of the copy was built from: its React Server Components payload
(site/<page>/index.rsc), and render the rich text (Sanity Portable Text) found in it as HTML.

Only used for widgets that compute what they show (explorers, quiz, wizard): their data is in the
payload, not in the saved HTML.
"""
import json
import re
from html import escape

_DEC = json.JSONDecoder()


def load(path):
    """The payload's rows: {row id: value}. Text rows (T) become strings."""
    data = open(path, 'rb').read()
    rows = {}
    i = 0
    n = len(data)
    while i < n:
        j = data.index(b':', i)
        rid = data[i:j].decode()
        i = j + 1
        if data[i:i + 1] == b'T':
            k = data.index(b',', i)
            length = int(data[i + 1:k], 16)
            rows[rid] = data[k + 1:k + 1 + length].decode('utf-8')
            i = k + 1 + length
        else:
            k = data.find(b'\n', i)
            if k < 0:
                k = n
            line = data[i:k].decode('utf-8')
            i = k + 1
            if line[:1] in ('I', 'H'):
                continue
            try:
                rows[rid] = json.loads(line)
            except ValueError:
                continue
    return rows


def resolve(rows, value, depth=0):
    """Replace "$<row>" and "$<row>:path" references with what they point at."""
    if depth > 60:
        return value
    if isinstance(value, str) and value.startswith('$$'):
        return value[1:]
    if isinstance(value, str) and value.startswith('$') and len(value) > 1 and value[1] not in '$@L':
        ref = value[1:]
        rid, _, path = ref.partition(':')
        if rid in rows:
            target = rows[rid]
            for part in path.split(':') if path else []:
                if isinstance(target, str) and target.startswith('$'):
                    target = resolve(rows, target, depth + 1)
                if isinstance(target, list) and part == 'props' and len(target) >= 4 and target[0] == '$':
                    target = target[3]
                    continue
                if isinstance(target, list):
                    try:
                        target = target[int(part)]
                    except (ValueError, IndexError):
                        return None
                elif isinstance(target, dict):
                    target = target.get(part)
                else:
                    return None
            return resolve(rows, target, depth + 1)
        return value
    if isinstance(value, list):
        # A React element ["$", type, key, props]: what we want is its props.
        return [resolve(rows, v, depth + 1) for v in value]
    if isinstance(value, dict):
        return {k: resolve(rows, v, depth + 1) for k, v in value.items()}
    return value


def find_props(rows, key):
    """Every props object (anywhere in the payload) that has `key`, references resolved."""
    out = []

    def walk(v):
        if isinstance(v, dict):
            if key in v:
                out.append(v)
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    for v in rows.values():
        walk(v)
    return [resolve(rows, p) for p in out]


# ---- Portable Text -> HTML ----------------------------------------------------------------------

def _span(span, mark_defs):
    t = escape(span.get('text', ''), quote=False).replace('\n', '<br>')
    for m in span.get('marks') or []:
        d = next((x for x in mark_defs if x.get('_key') == m), None)
        if d and d.get('_type') == 'link' and d.get('href'):
            t = '<a href="%s">%s</a>' % (escape(d['href']), t)
        elif m == 'strong':
            t = '<strong>' + t + '</strong>'
        elif m == 'em':
            t = '<em>' + t + '</em>'
        elif m == 'code':
            t = '<code>' + t + '</code>'
        elif m == 'underline':
            t = '<u>' + t + '</u>'
        elif m == 'strike-through':
            t = '<s>' + t + '</s>'
    return t


def portable(blocks, inline=False):
    """HTML for Portable Text blocks. inline=True joins the blocks without <p> (as the site does)."""
    if blocks is None:
        return ''
    if isinstance(blocks, str):
        return escape(blocks, quote=False)
    if isinstance(blocks, dict):
        blocks = [blocks]
    out = []
    list_open = None
    for b in blocks:
        if not isinstance(b, dict):
            continue
        if b.get('_type') != 'block':
            continue
        body = ''.join(_span(s, b.get('markDefs') or []) for s in b.get('children') or [] if isinstance(s, dict))
        if inline:
            out.append(body)
            continue
        lst = b.get('listItem')
        if lst:
            tag = 'ol' if lst == 'number' else 'ul'
            if list_open != tag:
                if list_open:
                    out.append('</%s>' % list_open)
                out.append('<%s>' % tag)
                list_open = tag
            out.append('<li>' + body + '</li>')
            continue
        if list_open:
            out.append('</%s>' % list_open)
            list_open = None
        style = b.get('style') or 'normal'
        tag = {'h1': 'h2', 'h2': 'h2', 'h3': 'h3', 'h4': 'h4', 'blockquote': 'blockquote'}.get(style, 'p')
        out.append('<%s>%s</%s>' % (tag, body, tag))
    if list_open:
        out.append('</%s>' % list_open)
    return (' ' if inline else '').join(out)


def has_text(blocks):
    return bool(re.sub(r'<[^>]+>|\s', '', portable(blocks, inline=True)))
