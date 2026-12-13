"""The page editor's canvas shows what publishing will add to the page, without saving any of it.

The editor keeps two copies of a page: the saved one, and the view in its canvas. Its view is the saved page with
scripts taken out; the theme kit and the library's styles are put on it in the browser (editor-plugins/design.js).
What other features add when a page is built was missing there, so the canvas and the live page differed: the
uploaded site logo (sitelogo.py), the site's social profiles in library lists and the social row in the footer
(socialbar.py, social.py), the copyright year a theme leaves to its script (year.py), and the colours of the
site's colour mode (sitewide.py).

POST /api/editor/view?path=<page> with the editor's copy of the page (every element carries data-cms-e="<id>")
runs those same functions on it and answers with what changed, element by element, so the editor can change the
view only (editor-plugins/buildview.js):

    {"ops": [{"op": "attrs", "id": "12", "attrs": {"src": "/_cms/logo.svg?v=1", "alt": "Acme"}},
             {"op": "replace", "id": "40", "html": "<svg ...>...</svg>"},
             {"op": "insert", "id": "7", "before": "9" | null, "html": "<div ...>...</div>"},
             {"op": "hide", "id": "51"}],
     "scheme": {"mode": "switch", "hook": {...}} | null}

Everything else a build does (minifying, critical CSS, lazy loading, analytics, the cookie banner, forms) either
changes nothing people see or needs the page's scripts, which never run in the editor.
"""
import re

ID = 'data-cms-e'
CTX = None
KEEP = ('html', 'head', 'body')              # never replaced in the view: their changes come as inserts


def on_start(ctx):
    global CTX
    CTX = ctx


def view_text(text, rel):
    """The page with the view-safe build changes, as publishing would make them."""
    from features import sitelogo, socialbar, year
    import social
    ctx = CTX
    for fn in (sitelogo.transform_html, socialbar.transform_html, year.transform_html):
        try:
            text = fn(text, rel, 'preview', ctx)
        except Exception:
            pass
    s = ctx.settings()
    try:
        text = social.apply(text, s.get('social') or {}, bool(s.get('socialHideMissing')))
    except Exception:
        pass
    return text


def scheme():
    """The site's colour mode, for the view: the mode, the theme's own dark hook and the colours we add."""
    try:
        from features import sitewide
        c = sitewide.conf()
        mode = c.get('colourMode') or 'theme'
        if mode == 'theme':
            return None
        pal = sitewide.theme_palette()
        return {'mode': mode, 'hook': (pal.get('hook') or {}) if mode != 'light' else {}, 'css': sitewide.colour_css(mode, pal) or ''}
    except Exception:
        return None


# ---------------------------------------------------------------- the page as a tree of elements with ids

def _tree(text):
    from features import speed
    els = speed.elements(text)
    kids = {}
    for i, e in enumerate(els):
        kids.setdefault(e[5], []).append(i)
    by_id = {}
    for i, e in enumerate(els):
        v = e[4].get(ID)
        if v:
            by_id[v] = i
    return els, kids, by_id


def _own(text, els, kids, i):
    """An element as (open tag, ids of its element children, the content between them): children stand in by id."""
    e = els[i]
    start, inner_end = e[1], e[2]
    close = text.rfind('</', e[1], e[2]) if e[2] > e[1] else -1
    if close >= e[1] and text[close + 2:close + 2 + len(e[3])].lower() == e[3]:
        inner_end = close
    ids, gaps, pos = [], [], start
    for k in kids.get(i, []):
        c = els[k]
        cid = c[4].get(ID)
        if not cid:
            continue                          # a new element: part of the gap around it
        gaps.append(text[pos:c[0]])
        ids.append(cid)
        pos = c[2]
    gaps.append(text[pos:inner_end] if inner_end >= pos else '')
    return text[e[0]:e[1]], ids, gaps


def _attrs(tag):
    from features import perf
    m = re.match(r'<[a-zA-Z][\w-]*', tag)
    return perf.attrs_of(tag[m.end():-1] if m else '')


def _mark(fragment, attr):
    """Put attr on the outermost elements of a piece of HTML (what the view adds, so the editor never saves it)."""
    out, depth, pos = [], 0, 0
    from features import perf
    for s, e, name, closing, at in perf.tags(fragment):
        void = name in ('img', 'br', 'hr', 'input', 'meta', 'link', 'source', 'wbr', 'area', 'col', 'embed', 'track', 'param', 'base') or at.rstrip().endswith('/')
        if closing:
            depth -= 1
            continue
        if depth == 0:
            out.append(fragment[pos:s])
            tag = fragment[s:e]
            out.append(re.sub(r'^(<[a-zA-Z][\w-]*)', rf'\1 {attr}', tag))
            pos = e
        if not void:
            depth += 1
    out.append(fragment[pos:])
    return ''.join(out)


def diff(before, after):
    """What changed from before to after, as view operations keyed by element id (see the module's docstring)."""
    if before == after:
        return []
    b_els, b_kids, b_ids = _tree(before)
    a_els, a_kids, a_ids = _tree(after)
    ops, done = [], set()

    def visit(i):
        e = a_els[i]
        eid = e[4].get(ID)
        if eid in b_ids:
            j = b_ids[eid]
            if before[b_els[j][0]:b_els[j][2]] != after[e[0]:e[2]]:
                if not one(eid, j, i):
                    return
        for k in a_kids.get(i, []):
            visit(k)

    def one(eid, j, i):
        """Ops for one element whose markup changed. False when the element was replaced whole (don't look inside)."""
        b_open, b_ids_, b_gaps = _own(before, b_els, b_kids, j)
        a_open, a_ids_, a_gaps = _own(after, a_els, a_kids, i)
        name = a_els[i][3]
        removed = [x for x in b_ids_ if x not in a_ids_]
        kept = [x for x in b_ids_ if x in a_ids_]
        simple = kept == a_ids_ and b_els[j][3] == name
        if simple and removed:                # elements the build left out: hidden in the view
            for x in removed:
                ops.append({'op': 'hide', 'id': x})
            # the gaps around a removed element merge: compare what is left
            b_gaps = _merge_gaps(b_ids_, b_gaps, removed)
        if simple and len(b_gaps) == len(a_gaps):
            if b_open != a_open:
                ba, aa = _attrs(b_open), _attrs(a_open)
                ch = {k: aa.get(k) for k in set(ba) | set(aa) if ba.get(k) != aa.get(k)}
                if ch:
                    ops.append({'op': 'attrs', 'id': eid, 'attrs': ch})
            inserts = []
            for n, (bg, ag) in enumerate(zip(b_gaps, a_gaps)):
                if bg == ag:
                    continue
                if ag.startswith(bg) and '<' in ag[len(bg):]:
                    add = ag[len(bg):]
                elif ag.endswith(bg) and '<' in ag[:len(ag) - len(bg)]:
                    add = ag[:len(ag) - len(bg)]
                elif not bg.strip() and '<' in ag:
                    add = ag
                elif bg.strip() == ag.strip():
                    continue
                else:
                    inserts = None
                    break
                inserts.append({'op': 'insert', 'id': eid, 'before': a_ids_[n] if n < len(a_ids_) else None,
                                'html': _mark(add.strip(), 'data-cms-view-only')})
            if inserts is not None:
                ops.extend(inserts)
                return True
        if name in KEEP:
            return True
        ops.append({'op': 'replace', 'id': eid, 'html': after[a_els[i][0]:a_els[i][2]]})
        return False

    for i, e in enumerate(a_els):
        if e[5] is None:
            visit(i)
    return ops


def _merge_gaps(ids, gaps, removed):
    out, cur = [], gaps[0]
    for n, x in enumerate(ids):
        if x in removed:
            cur += gaps[n + 1]
        else:
            out.append(cur)
            cur = gaps[n + 1]
    out.append(cur)
    return out


def post_view(handler, login):
    ctx = CTX
    q = handler.query()
    p = ctx.site_path(q.get('path'), ctx.PAGE_EXT)
    if not p:
        return handler.fail('No such page', 404)
    text = handler.body_bytes().decode('utf-8', 'replace')
    rel = ctx.rel_of(p)
    handler.json({'ops': diff(text, view_text(text, rel)), 'scheme': scheme()})


ROUTES = {('POST', 'editor/view'): ('site.view', post_view)}   # works out, never writes
