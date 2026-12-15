"""Social cards: point every page's og:image and twitter:image at its own card (owner, 2026-12-13).

The cards are each page's first screen, drawn by tools/og/shoot.js into assets/images/og/<slug>.jpg
(home: home.jpg; a/b: a__b.jpg), 2400×1260. They are durable files: the build does not wipe them.
This pass runs after every writer, on the built HTML, so pages written outside render_page (careers,
security, feedback, the 404) get their tags too. A page without a card keeps the tags it had.
"""
import os
import re
from html import escape

SITE = 'https://shorterloop.com/'
W, H = 2400, 1260
SKIP = ('tools/', 'assets/', 'docs/', 'node_modules/')

_OG = re.compile(r'\s*<meta (?:property|name)="(?:og:image(?::[a-z]+)?|twitter:image(?::alt)?|twitter:card)"[^>]*>')


def slug(page):
    page = page.strip('/')
    return page.replace('/', '__') if page else 'home'


def _pages(root):
    for d, _, fs in os.walk(root):
        rel = os.path.relpath(d, root).replace(os.sep, '/')
        rel = '' if rel == '.' else rel
        if (rel + '/').startswith(SKIP) or '/.' in '/' + rel:
            continue
        for f in fs:
            if f.endswith('.html'):
                page = rel if f == 'index.html' else (rel + '/' + f[:-5]).strip('/')
                yield page, os.path.join(d, f)


def stamp(root, only=None):
    """Write the card's tags into every built page that has a card (only: these pages). Returns (stamped, without a card)."""
    done, missing = 0, []
    for page, path in _pages(root):
        if only is not None and page not in only:
            continue
        card = os.path.join(root, 'assets', 'images', 'og', slug(page) + '.jpg')
        if not os.path.exists(card):
            missing.append(page or '/')
            continue
        html = open(path, encoding='utf-8').read()
        m = re.search(r'<title>([^<]*)</title>', html)
        alt = (m.group(1).strip() if m else 'Shorter Loop') + ': the first screen of the page'
        url = SITE + 'assets/images/og/' + slug(page) + '.jpg'
        tags = ('<meta property="og:image" content="%s">\n'
                '  <meta property="og:image:width" content="%d">\n'
                '  <meta property="og:image:height" content="%d">\n'
                '  <meta property="og:image:alt" content="%s">\n'
                '  <meta name="twitter:card" content="summary_large_image">\n'
                '  <meta name="twitter:image" content="%s">\n'
                '  <meta name="twitter:image:alt" content="%s">' % (url, W, H, escape(alt), url, escape(alt)))
        html = _OG.sub('', html)
        html = html.replace('</title>', '</title>\n  ' + tags, 1)
        open(path, 'w', encoding='utf-8').write(html)
        done += 1
    return done, missing
