"""One FAQ design for every page (the user, 2026-12-13: "faqs ui is really bad every where … take inspiration
from angular app and redesign these").

Runs on the written pages, after every other module. It finds the copy's three FAQ markups, plus the accordions
inside Sage's and Product Integrity's sections, and writes each as one component:

  * a split, like the app's .sl-split: the heading on the left with the number of questions as a figure (the app's
    .sl-big), a "Find a question" field when there are six or more, and Open all; the questions on the right;
  * the questions as one card list (the app's .sl-list.sl-card): a number, the question, a chevron; an open
    question is the app's picked row (.sl-pick--on: brand border, brand glow), its answer set under the question;
  * each question has an id, so a link to #faq-… opens it.

Every question and answer keeps its words. web2.css §17 styles it; assets/js/tools/faq.js runs it.
"""
import glob
import os
import re
from html import escape as e

from w2 import dom
from w2 import icons as I

SECTION = re.compile(r'<section class="([^"]*\b(?:cap-faq|faq-section|pg-faq)\b[^"]*)"[^>]*>')
SEARCH_FROM = 6  # a list this long gets the "Find a question" field


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content()).strip() if n is not None else ''


def _slug(s, used):
    base = 'faq-' + (re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:48].rstrip('-') or 'q')
    k, n = base, 2
    while k in used:
        k, n = '%s-%d' % (base, n), n + 1
    used.add(k)
    return k


def _items(sec):
    """(question, answer html) pairs of one copy FAQ, whatever its markup."""
    out = []
    for d in sec.find_all(tag='details'):
        s = d.find(tag='summary')
        q = s.find(lambda n: n.tag in ('h3', 'h4', 'h5')) or s
        for ic in s.find_all(cls='cap-faq-icon'):
            ic.remove()
        a = d.find(lambda n: n.has_class('cap-faq-answer', 'lb-accordion__a'))
        if a is not None and len(a.element_children()) == 1 and a.element_children()[0].tag == 'div':
            a = a.element_children()[0]  # the copy's empty wrapper
        out.append((_t(q), a.inner_html() if a is not None else ''))
    for it in sec.find_all(cls='pg-faq__item'):
        h = it.find(tag='h3')
        out.append((_t(h), ''.join(c.html() for c in it.element_children() if c is not h)))
    return out


def _list(items, used, ic, open_first=False):
    chev = I.svg(ic, 'chevron-down')
    rows = []
    for i, (q, a) in enumerate(items, 1):
        rows.append(
            '<details class="pg-faqx__item" id="%s"%s><summary class="pg-faqx__q">'
            '<span class="pg-faqx__n" aria-hidden="true">%02d</span><span class="pg-faqx__qt">%s</span>'
            '<span class="pg-faqx__icon" aria-hidden="true">%s</span></summary>'
            '<div class="pg-faqx__a">%s</div></details>'
            % (_slug(q, used), ' open' if open_first and i == 1 else '', i, e(q, quote=False), chev, a))
    return '<div class="pg-faqx__list" data-faq-list>%s</div>' % ''.join(rows)


def _section(html_sec, used, ic, page_n):
    root = dom.parse(html_sec)
    sec = root.find(tag='section')
    head = sec.find(lambda n: n.tag == 'header' or n.has_class('cap-faq-header', 'hs__head'))
    h2 = sec.find(tag='h2')
    eyebrow = head.find(lambda n: n.tag == 'p' and n.has_class('eyebrow', 'hs__eyebrow')) if head is not None else None
    items = _items(sec)
    if not items or h2 is None:
        return None
    n = len(items)
    fid = 'faq-find-%d' % page_n
    find = ''
    if n >= SEARCH_FROM:
        find = ('<div class="pg-faqx__find"><label for="%s">Find a question</label>'
                '<span class="pg-faqx__field">%s<input id="%s" type="search" autocomplete="off" data-faq-find '
                'aria-controls="%s-list"></span></div>' % (fid, I.svg(ic, 'search'), fid, fid))
    status = ('<p class="pg-faqx__none" data-faq-none hidden role="status">No question matches that. '
              '<button type="button" class="pg-faqx__clear" data-faq-clear>Show all questions</button></p>') if find else ''
    keep = [c for c in sec.classes() if c not in ('cap-faq', 'faq-section', 'faq-section--stacked', 'pg-faq', 'section', 'hs')]
    cls = ' '.join(['pg-band' if 'pg-band' not in keep else ''] + keep + ['pg-faqx']).strip()
    lst = _list(items, used, ic, open_first=True).replace('data-faq-list>', 'data-faq-list id="%s-list">' % fid, 1)
    return (
        '<section class="%s" data-w2-tool="faq"><div class="container pg-faqx__wrap">'
        '<header class="pg-faqx__head">%s<h2 class="hs__title">%s</h2>'
        '<p class="pg-faqx__count"><span class="pg-faqx__big">%d</span> questions</p>%s'
        '<button type="button" class="btn btn--secondary btn--sm pg-faqx__all" data-faq-all aria-expanded="false">'
        '<span data-faq-all-label>Open all</span></button></header>'
        '<div class="pg-faqx__body">%s%s</div></div></section>'
        % (cls, ('<p class="pg-faqx__eyebrow">%s</p>' % e(_t(eyebrow), quote=False)) if eyebrow is not None else '',
           h2.inner_html(), n, find, lst, status))


def _match_div(html, start):
    """End index of the <div> that opens at start."""
    depth, i = 0, start
    for m in re.finditer(r'<(/?)div\b[^>]*>', html[start:]):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return start + m.end()
    raise SystemExit('faq.py: an accordion never closes')


def rewrite(html, ic):
    used = set(re.findall(r'\bid="(faq-[^"]+)"', html))
    count = 0
    page_n = 0
    pos = 0
    while True:
        m = SECTION.search(html, pos)
        if not m:
            break
        end = html.index('</section>', m.end()) + len('</section>')
        if '<section' in html[m.end():end]:
            raise SystemExit('faq.py: a section inside a FAQ section')
        page_n += 1
        new = _section(html[m.start():end], used, ic, page_n)
        if new is None:
            pos = end
            continue
        html = html[:m.start()] + new + html[end:]
        pos = m.start() + len(new)
        count += 1
    # accordions inside other sections (Sage, Product Integrity): the same list, without the head
    while True:
        a = html.find('<div class="lb-accordion">')
        if a < 0:
            break
        b = _match_div(html, a)
        root = dom.parse(html[a:b])
        items = _items(root)
        html = html[:a] + _list(items, used, ic).replace('class="pg-faqx__list"', 'class="pg-faqx__list pg-faqx__list--inline" data-w2-tool="faq"', 1) + html[b:]
        count += 1
    return html, count


def write(web2):
    ic = I.load(os.path.join(os.path.dirname(web2), 'frontend'))
    done = {}
    for path in glob.glob(os.path.join(web2, '**', 'index.html'), recursive=True):
        if os.sep + 'assets' + os.sep in path or os.sep + 'tools' + os.sep in path:
            continue
        html = open(path, encoding='utf-8').read()
        if 'cap-faq' not in html and 'faq-section' not in html and 'pg-faq' not in html and 'lb-accordion' not in html:
            continue
        new, n = rewrite(html, ic)
        if not n:
            continue
        depth = os.path.relpath(path, web2).count(os.sep)
        tag = '<script src="%sassets/js/tools/faq.js" defer></script>' % ('../' * depth)
        if tag not in new:
            new = re.sub(r'(<script src="(?:\.\./)*assets/js/components\.js" defer></script>)', r'\1\n  ' + tag.replace('\\', '\\\\'), new, count=1)
            if tag not in new:
                raise SystemExit('faq.py: components.js is missing from ' + path)
        open(path, 'w', encoding='utf-8').write(new)
        done[os.path.relpath(path, web2)] = n
    return done
