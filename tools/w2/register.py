"""On this page: the home page's register (tools/w2/home.py register()) on every inner page, after the page is built.

A page with three or more sections that have an h2 (not counting its hero, its closing band, the demo dialog's groups or
a section nested inside another labelled one) gets `<nav class="pg-reg" aria-label="On this page">` before its first
such section: one short label per section, from tools/w2/register_labels.json (page -> h2 text -> label). A section
without an id gets one from its label; an id a page already has is kept (compare.js and anchors depend on them).

With assets/js/tools/register.js the register rides under the header from the first section to the footer and marks
where the reader is; without it, it sits in the flow as a list of links. Styles: assets/css/tools/register.css.

Skipped: the home page (it has its own), pages that already have their own on-page navigation
(nav[aria-label="On this page"], the compare pages' .cx-toc, security's sticky section bar), contents-rail pages
(legal, white papers, handbook), blog posts and the booking confirmation.
"""
import glob
import json
import os
import re
from html import escape, unescape

HERE = os.path.dirname(__file__)
LABELS = os.path.join(HERE, 'register_labels.json')
SKIP_PAGES = {'', 'booking-confirmation'}
OWN_NAV = re.compile(r'aria-label="On this page"|class="[^"]*\b(?:cx-toc|pg-sec-nav|wpp-toc|lg-rail)\b|class="[^"]*\bpg-rea')
SECTION = re.compile(r'<section\b([^>]*)>')
H2 = re.compile(r'<h2\b[^>]*>(.*?)</h2>', re.S)
SKIP_SECTION = re.compile(r'(hero|pg-close|w2-demo)')


def _text(html):
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', '', html))).strip()


def _slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:40] or 'section'


def sections(main):
    """(start of the opening tag, end of it, attributes, h2 text) for each labelled section of a <main>'s html."""
    out = []
    for m in SECTION.finditer(main):
        attrs = m.group(1)
        cls = (re.search(r'class="([^"]*)"', attrs) or [None, ''])[1]
        if SKIP_SECTION.search(cls):
            continue
        h2 = H2.search(main, m.end())
        if not h2:
            continue
        nested = main.find('<section', m.end())
        if nested != -1 and nested < h2.start():
            continue                      # the h2 belongs to a section inside this one
        if any(o[0] < m.start() < o[4] for o in out):
            continue                      # inside a section already counted
        close = h2.end()
        out.append((m.start(), m.end(), attrs, _text(h2.group(1)), close))
    return out


def write(root):
    labels = json.load(open(LABELS, encoding='utf-8')) if os.path.exists(LABELS) else {}
    done, misses = [], []
    for f in sorted(glob.glob(os.path.join(root, '**', 'index.html'), recursive=True)):
        rel = os.path.relpath(os.path.dirname(f), root).replace(os.sep, '/')
        rel = '' if rel == '.' else rel
        if rel in SKIP_PAGES or rel.startswith(('tools', 'assets', '.')):
            continue
        html = open(f, encoding='utf-8').read()
        mm = re.search(r'(<main\b[^>]*>)(.*)(</main>)', html, re.S)
        if not mm or 'data-pg-reg' in html or 'home-main' in mm.group(1):
            continue
        main = mm.group(2)
        if OWN_NAV.search(main) or OWN_NAV.search(mm.group(1)):
            continue
        secs = sections(main)
        if len(secs) < 3:
            continue
        page_labels = labels.get(rel + '/index.html', {})
        ids = set(re.findall(r'\bid="([^"]+)"', html))
        items, edits = [], []
        for start, end, attrs, h2, _ in secs:
            label = page_labels.get(h2)
            if not label:
                label = ' '.join(re.sub(r'[.?!:]$', '', h2).split()[:3])
                misses.append('%s: %s' % (rel, h2))
            idm = re.search(r'\bid="([^"]+)"', attrs)
            if idm:
                sid = idm.group(1)
            else:
                base = sid = 'sec-' + _slug(label)
                n = 2
                while sid in ids:
                    sid = '%s-%d' % (base, n)
                    n += 1
                ids.add(sid)
                edits.append((end - 1, ' id="%s"' % sid))    # before the opening tag's ">"
            items.append('<li><a class="pg-reg__link" href="#%s"><span class="pg-reg__dot" aria-hidden="true"></span>%s</a></li>'
                         % (sid, escape(label)))
        nav = ('<script>document.documentElement.classList.add("rg-js")</script>'
               '<nav class="pg-reg" aria-label="On this page" data-pg-reg><div class="pg-reg__inner">'
               '<span class="pg-reg__label" aria-hidden="true">On this page</span><ol class="pg-reg__list">%s</ol></div></nav>'
               % ''.join(items))
        edits.append((secs[0][0], nav))
        for at, text in sorted(edits, reverse=True):
            main = main[:at] + text + main[at:]
        up = '../' * (rel.count('/') + 1)
        html = html[:mm.start(2)] + main + html[mm.end(2):]
        html = html.replace('</head>', '<link rel="stylesheet" href="%sassets/css/tools/register.css">\n</head>' % up, 1)
        html = html.replace('</body>', '<script src="%sassets/js/tools/register.js" defer></script>\n</body>' % up, 1)
        open(f, 'w', encoding='utf-8').write(html)
        done.append(rel)
    return done, misses
