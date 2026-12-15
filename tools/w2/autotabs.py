"""Tab sets play themselves: links assets/js/tools/autotabs.js into every page that has a tab set.

The script does the work (web2.css §19 draws it); this only adds its <script> tag after components.js on each
page with a [data-w2-tabs] or [data-vtabs] set. The home page's own tours ([data-xp]) are site.js's and are
not touched. A set opts out with data-w2-noauto.
"""
import glob
import os
import re

MARK = re.compile(r'\sdata-(?:w2-tabs|vtabs)[\s>=]')
COMPONENTS = re.compile(r'(<script src="(?:\.\./)*assets/js/components\.js" defer></script>)')


def write(web2):
    done = []
    for path in glob.glob(os.path.join(web2, '**', 'index.html'), recursive=True):
        rel = os.path.relpath(path, web2)
        if rel.startswith(('assets' + os.sep, 'tools' + os.sep)):
            continue
        html = open(path, encoding='utf-8').read()
        if not MARK.search(html):
            continue
        tag = '<script src="%sassets/js/tools/autotabs.js" defer></script>' % ('../' * rel.count(os.sep))
        if tag in html:
            done.append(rel)
            continue
        new = COMPONENTS.sub(lambda m: m.group(1) + '\n  ' + tag, html, count=1)
        if tag not in new:
            raise SystemExit('autotabs.py: components.js is missing from ' + path)
        open(path, 'w', encoding='utf-8').write(new)
        done.append(rel)
    return sorted(done)


# ---- split heroes: words level with the picture (assets/js/tools/herofit.js) ------------------------------------------
HERO = re.compile(r'<h1\b')


def write_herofit(web2):
    """Links herofit.js into every inner page with an h1; the script leaves a page alone unless its first section
    is a hero with words beside a picture (home's hero is its own and has no use for it)."""
    done = []
    for path in glob.glob(os.path.join(web2, '**', 'index.html'), recursive=True):
        rel = os.path.relpath(path, web2)
        if rel == 'index.html' or rel.startswith(('assets' + os.sep, 'tools' + os.sep, 'docs' + os.sep)):
            continue
        html = open(path, encoding='utf-8').read()
        if not HERO.search(html):
            continue
        tag = '<script src="%sassets/js/tools/herofit.js" defer></script>' % ('../' * rel.count(os.sep))
        if tag not in html:
            new = COMPONENTS.sub(lambda m: m.group(1) + '\n  ' + tag, html, count=1)
            if tag not in new:
                continue
            open(path, 'w', encoding='utf-8').write(new)
        done.append(rel)
    return len(done)
