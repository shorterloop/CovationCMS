"""Long paragraphs made easier to read, on every page, after the page is built.

Not all text has the same weight. A long paragraph gets:
  - its first sentence set as a lead (bold, primary colour) so a reader skimming the page gets the point;
  - a colon followed by a run of three to six parts ("…cross their boundaries: which evidence…, whether…, and whether…")
    laid out as a short list under its sentence;
  - a split in two at the sentence nearest its middle when it is still very long;
  - short phrases in quotation marks set in italics, so a voice or a quoted belief reads as one.

Words are never added or removed, except the commas and the joining "and"/"or" a list no longer needs; those paragraphs
are logged in tools/parity-exempt.json (group "readable") as approved rewording.

Left alone: legal pages, the hero, tool widgets and demos, lists, tables, figures, quotes, forms, notes and captions,
and any paragraph that already sets its own emphasis.
"""
import glob
import json
import os
import re
from html import unescape

from w2 import dom

LEGAL = re.compile(r'(privacy|terms|cookie|policy|legal|dpa|subprocessor|gdpr|acceptable-use)')
ARTICLE = ('blog/', 'guides/', 'white-papers/')
SKIP_TAGS = {'li', 'figure', 'figcaption', 'table', 'blockquote', 'form', 'dialog', 'aside', 'button', 'a', 'label',
             'nav', 'header', 'footer', 'template', 'summary', 'dl', 'ul', 'ol'}
SKIP_CLS = re.compile(r'(hero|sage|chat|demo|quiz|calc|ledger|glance|c2-stats|w2-yt|w2-v|widget|card|modal|toast|'
                      r'cmp-mark|cx-mark|marks|faq__q|crumb|pg-close)', re.I)
SKIP_P_CLS = re.compile(r'(meta|note|caption|eyebrow|overline|crumb|kicker|label|quote|stat|small|fine|disclaimer|hint|'
                        r'tag|legend|stamp|verified|byline|author|date|time|price|cite|sub\b|count)', re.I)
ABBR = {'e.g.', 'i.e.', 'inc.', 'vs.', 'etc.', 'dr.', 'mr.', 'ms.', 'no.', 'u.s.', 'approx.', 'ltd.', 'co.'}
BOUND = re.compile(r'([.!?…]["”’)]?)(\s+)(?=[A-Z“"‘(\d])')
QUOTE = re.compile(r'(“[^“”<>]{12,90}”|"[^"<>]{12,90}")')
VOID = {'br', 'img', 'input', 'hr', 'wbr', 'meta', 'link', 'source'}


def _text(html):
    return unescape(re.sub(r'<[^>]+>', '', html))


def _norm(s):
    s = re.sub(r'[\s ]+', ' ', s).replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'")
    return s.strip().lower()


def _balanced(prefix):
    opens = [t.lower() for t in re.findall(r'<([a-zA-Z][\w-]*)', prefix) if t.lower() not in VOID]
    closes = re.findall(r'</([a-zA-Z][\w-]*)', prefix)
    return len(opens) == len(closes)


def _sentences(inner):
    """Split inner HTML into sentences at boundaries that sit outside any tag."""
    out, last = [], 0
    for m in BOUND.finditer(inner):
        cut = m.end(1)
        prefix = inner[:cut]
        if prefix.count('<') != prefix.count('>') or not _balanced(prefix):
            continue
        word = _text(inner[last:cut]).split()[-1:] or ['']
        if word[0].lower() in ABBR or re.fullmatch(r'[A-Z]\.', word[0]):
            continue
        out.append(inner[last:cut])
        last = m.end()
    out.append(inner[last:])
    return [s for s in out if s.strip()]


def _listify(sent):
    """'Intro words: a, b, and c.' as (intro, [a, b, c]) when the tail is a plain run of 3 to 6 parts."""
    m = re.match(r'^(.*?\S):\s+([^<>:]+?)([.!?])$', sent, re.S)
    if not m or len(_text(m.group(1)).split()) < 3 or '<' in m.group(2):
        return None
    if not _balanced(m.group(1)):
        return None
    parts = [x.strip() for x in re.split(r',\s+|;\s+', m.group(2))]
    if not 3 <= len(parts) <= 6:
        return None
    if not re.match(r'(and|or)\s', parts[-1]):
        return None
    parts[-1] = re.sub(r'^(and|or)\s+', '', parts[-1])
    if any(len(p.split()) < 2 or len(p) > 140 for p in parts):
        return None
    return m.group(1) + ':', [p[0].upper() + p[1:] for p in parts]


def _quotes(html):
    def one(m):
        pre = html[:m.start()]
        if pre.count('<') != pre.count('>') or not _balanced(pre) or ' ' not in m.group(1):
            return m.group(1)
        return '<em class="w2-q">%s</em>' % m.group(1)
    return QUOTE.sub(one, html)


def _skip(p, article):
    cls = p.attrs.get('class', '')
    if SKIP_P_CLS.search(cls) or 'w2-read' in cls.split():
        return True
    for a in p.ancestors():
        if a.is_text:
            continue
        if a.tag in SKIP_TAGS or 'data-w2-tool' in a.attrs or SKIP_CLS.search(a.attrs.get('class', '')):
            return True
    inner = p.inner_html()
    if re.search(r'<(br|code|input|svg|img|button|select|textarea|ul|ol)\b', inner):
        return True
    t = _text(inner).strip()
    if len(t) < 230:
        return True
    lead = inner.lstrip()[:12].lower()
    if lead.startswith(('<strong', '<b>', '<b ', '<em')) or inner.count('<strong') + inner.count('<b>') > 1:
        return True
    return False


def _open(p, extra, keep_id=True):
    attrs = dict(p.attrs)
    if not keep_id:
        attrs.pop('id', None)
    cls = (attrs.get('class', '') + ' ' + extra).strip()
    attrs['class'] = cls
    return '<p%s>' % ''.join(' %s="%s"' % (k, v.replace('"', '&quot;')) if v is not None else ' %s' % k for k, v in attrs.items())


def _rework(p, article):
    """The new HTML for one paragraph, and whether a list replaced words."""
    sents = _sentences(p.inner_html().strip())
    if len(sents) < 2:
        return None, False
    listed = False
    blocks = []          # ('p', [sentences]) or ('ul', intro_sentence_html, [parts])
    cur = []
    for s in sents:
        lst = _listify(s) if not listed else None
        if lst:
            cur.append(lst[0])
            blocks.append(('p', cur))
            blocks.append(('ul', lst[1]))
            cur = []
            listed = True
        else:
            cur.append(s)
    if cur:
        blocks.append(('p', cur))
    # the lead: the first sentence, when it is a sentence a reader can take in at a glance
    first = blocks[0][1]
    long_enough = not article or listed or len(_text(p.inner_html())) >= 380
    if listed:
        # the weight goes on the sentence that turns into the list: it says what the list is
        intro = next(b for k, b in enumerate(blocks) if b[0] == 'p' and k + 1 < len(blocks) and blocks[k + 1][0] == 'ul')[1]
        if len(_text(intro[-1])) <= 190:
            intro[-1] = '<strong class="w2-lead">%s</strong>' % intro[-1]
    elif long_enough and first and 25 <= len(_text(first[0])) <= 190 and (len(first) > 1 or len(blocks) > 1):
        first[0] = '<strong class="w2-lead">%s</strong>' % first[0]
    # a still-long run of sentences splits at the boundary nearest its middle
    limit = 600 if article else 500
    out_blocks = []
    for b in blocks:
        if b[0] == 'p' and len(b[1]) >= 4 and len(_text(' '.join(b[1]))) > limit:
            sizes = [len(_text(x)) for x in b[1]]
            total, run, cut = sum(sizes), 0, 1
            best = None
            for k in range(1, len(sizes)):
                run += sizes[k - 1]
                d = abs(total / 2 - run)
                if best is None or d < best:
                    best, cut = d, k
            out_blocks.append(('p', b[1][:cut]))
            out_blocks.append(('p', b[1][cut:]))
        else:
            out_blocks.append(b)
    if len(out_blocks) == 1 and '<strong class="w2-lead">' not in ' '.join(out_blocks[0][1]):
        return None, False
    html, n = [], 0
    for b in out_blocks:
        if b[0] == 'p':
            html.append(_open(p, 'w2-read', keep_id=(n == 0)) + _quotes(' '.join(b[1])) + '</p>')
            n += 1
        else:
            cls = ' '.join(c for c in p.attrs.get('class', '').split() if c) + ' w2-read-list'
            html.append('<ul class="%s">%s</ul>' % (cls.strip(), ''.join('<li>%s</li>' % x for x in b[1])))
    return ''.join(html), listed


def write(web2):
    """Rework long paragraphs on every built page. Returns (paragraphs, pages, lists)."""
    exempt_path = os.path.join(web2, 'tools', 'parity-exempt.json')
    exempt = json.load(open(exempt_path, encoding='utf-8'))
    n_p = n_pages = n_lists = 0
    for f in sorted(glob.glob(os.path.join(web2, '**', 'index.html'), recursive=True)):
        rel = os.path.relpath(f, web2)
        top = rel.split(os.sep)[0]
        if top in ('assets', 'tools', 'docs'):
            continue
        key = os.path.dirname(rel).replace(os.sep, '/')
        if LEGAL.search(key):
            continue
        article = key.startswith(ARTICLE)
        page = open(f, encoding='utf-8').read()
        mm = re.search(r'<main\b.*?</main>', page, re.S)
        if not mm:
            continue
        main = page[mm.start():mm.end()]
        nodes = dom.raw(main)
        root = next((x for x in nodes if not x.is_text and x.tag == 'main'), None)
        if root is None:
            continue
        new_main, changed, logged = main, 0, []
        for p in root.find_all(tag='p'):
            # an essay set in a prose column reads like an article: only its longest paragraphs are reworked
            art = article or any(not a.is_text and re.search(r'(^|[\s_-])prose\b', a.attrs.get('class', '')) for a in p.ancestors())
            if _skip(p, art):
                continue
            old = p.html()
            if new_main.count(old) != 1:
                continue
            new, listed = _rework(p, art)
            if not new:
                continue
            new_main = new_main.replace(old, new, 1)
            changed += 1
            if listed:
                n_lists += 1
                logged.append(_norm(_text(p.inner_html())))
        if not changed:
            continue
        open(f, 'w', encoding='utf-8').write(page[:mm.start()] + new_main + page[mm.end():])
        n_p += changed
        n_pages += 1
        if logged:
            pk = '/' + key if key not in ('', '.') else '/'
            grp = exempt.setdefault(pk, {}).setdefault('readable', {
                'reason': 'Readability pass (tools/w2/readable.py), approved by the user: a colon followed by a run of parts is '
                          'laid out as a list, without the commas and the joining "and"/"or".', 'lines': []})
            for line in logged:
                if line not in grp['lines']:
                    grp['lines'].append(line)
    json.dump(exempt, open(exempt_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    return n_p, n_pages, n_lists
