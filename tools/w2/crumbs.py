"""Breadcrumbs on every inner page (owner, 2026-12-13: "on inner most pages we should put breadcrumbs too").

Runs on the built HTML after every writer. A page that already has a breadcrumb (aria-label="Breadcrumb",
written by its redesign) is left alone; any other inner page gets the shared one (web2.css .pg-crumb)
right before its h1: the parent, a slash, then the page's own short name.
"""
import os
import re
from html import escape

SKIP = ('tools/', 'assets/', 'docs/', 'node_modules/')

# (path prefix, parent label, parent page or None for a plain label), most specific first.
PARENTS = [
    ('blog/categories/', 'Blog', 'blog'),
    ('blog/authors/', 'Authors', 'blog/authors'),
    ('blog/authors', 'Blog', 'blog'),
    ('blog/', 'Blog', 'blog'),
    ('capabilities/', 'Product', 'capabilities'),
    ('solutions/', 'Solutions', None),
    ('labs/', 'Labs', 'labs'),
    ('guides/', 'Guides', 'guides'),
    ('white-papers/', 'White papers', 'white-papers'),
]
# Top-level pages that belong under a parent.
TOP = {
    'sage': ('Product', 'capabilities'),
    'failure-ontology': ('Product integrity', 'product-integrity'),
    'product-decision-failure-modes': ('Product integrity', 'product-integrity'),
    'product-integrity-high-performing-organizations': ('Product integrity', 'product-integrity'),
    'product-integrity-architecture': ('Product integrity', 'product-integrity'),
    'org-chart': ('Product integrity', 'product-integrity'),
    'shorter-loop-alternatives': ('Compare', 'compare'),
    'jira-product-discovery-alternative': ('Compare', 'compare'),
    'asana-alternative': ('Compare', 'compare'),
    'aha-alternative': ('Compare', 'compare'),
    'productboard-alternative': ('Compare', 'compare'),
    'claude-shorter-loop-alternative': ('Compare', 'compare'),
    'sales-led-teams': ('Solutions', None),
    'break-even': ('Labs', 'labs'),
}
NAMES = {
    'capabilities/integrations': 'Integrations',
    'guides/product-leaders-handbook': "The product leader’s handbook",
    'white-papers/hidden-factory-internal-tools-failing': 'The hidden factory',
    'white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning': 'Sales-led discovery',
    'labs/career-os': 'Career OS', 'labs/ost-app': 'Opportunity Tree Generator', 'labs/strategy-prompts': 'Strategy Prompts',
    'labs/forecast-wiz': 'Forecast Simulator', 'blog/authors': 'Authors', 'sage': 'Sage',
}


def _name(page, html):
    if page in NAMES:
        return NAMES[page]
    m = re.search(r'<title>([^<]*)</title>', html)
    t = (m.group(1) if m else page.rsplit('/', 1)[-1]).replace('&#x27;', '’').replace('&amp;', '&')
    t = re.split(r'\s+[|—–]\s+|\s+-\s+|:\s', t)[0].strip()
    return t if len(t) <= 52 else t[:50].rsplit(' ', 1)[0] + '…'


def _parent(page):
    if page in TOP:
        return TOP[page]
    for pre, label, target in PARENTS:
        if page.startswith(pre) and page != pre.rstrip('/'):
            return label, target
    return None


def write(root, only=None):
    """Add the shared breadcrumb where an inner page has none (only: these pages). Returns the pages changed."""
    changed = []
    for d, _, fs in os.walk(root):
        page = os.path.relpath(d, root).replace(os.sep, '/')
        if page == '.' or (page + '/').startswith(SKIP) or 'index.html' not in fs:
            continue
        if only is not None and page not in only:
            continue
        par = _parent(page)
        if not par:
            continue
        path = os.path.join(d, 'index.html')
        html = open(path, encoding='utf-8').read()
        if 'aria-label="Breadcrumb"' in html:
            continue
        main = html.find('<main')
        h1 = html.find('<h1', main)
        if main < 0 or h1 < 0:
            continue
        label, target = par
        rel = '../' * len(page.split('/'))
        first = ('<a href="%s%s/index.html">%s</a>' % (rel, target, escape(label)) if target
                 else '<span>%s</span>' % escape(label))
        nav = ('<nav class="pg-crumb w2-crumb" aria-label="Breadcrumb">%s<span aria-hidden="true">/</span>'
               '<span aria-current="page">%s</span></nav>' % (first, escape(_name(page, html))))
        open(path, 'w', encoding='utf-8').write(html[:h1] + nav + html[h1:])
        changed.append(page)
    return changed
