"""Static audit of the built pages: every link resolves, every button does something.
python3 tools/audit.py  ->  prints problems, exits 1 if any"""
import os
import re
import sys
from collections import Counter, defaultdict
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from w2 import dom  # noqa: E402

WEB2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = ('data-cat', 'data-ig-org', 'data-oc-src', 'data-oc-pick', 'data-oc-choice', 'data-cv-part', 'data-cv-whole-btn',
         'data-rl-seat', 'data-rl-view', 'data-rl-front', 'data-lg-print', 'data-pr-step', 'data-c2-replay',
         'data-oc-q', 'data-rl-press', 'data-lib-sort', 'data-lib-deck-next', 'data-lib-win-add', 'data-lib-ost-go', 'data-lib-reveal-btn',
         'data-hb-copy',   # the redesigns' handlers, assets/js/pages/*.js
         'data-w2-go', 'data-w2-disclosure', 'data-menu', 'data-drawer-open', 'data-drawer-close', 'data-cookie-open',
         'data-theme-value', 'data-accordion', 'data-film-start', 'data-film-toggle', 'data-start', 'data-w2-copy-link', 'data-w2-copy', 'data-scrim', 'data-w2-replay')  # replay: components.js
problems = defaultdict(list)
buttons = Counter()


def pages():
    for d, _, fs in os.walk(WEB2):
        if '/tools' in d or '/assets' in d or '/docs' in d or '/.git' in d:
            continue
        for f in fs:
            if f.endswith('.html'):
                yield os.path.join(d, f)


for f in pages():
    rel = os.path.relpath(f, WEB2)
    root = dom.parse(open(f, encoding='utf-8').read())
    ids = {n.attrs.get('id') for n in root.elements() if n.attrs.get('id')}
    for n in root.elements():
        if n.tag == 'a':
            h = n.attrs.get('href')
            if h is None:
                problems[rel].append('link without href: ' + n.text_content().strip()[:40])
                continue
            if re.match(r'^(https?:|mailto:|tel:)', h):
                continue
            if h.startswith('#'):
                if h[1:] and h[1:] not in ids:
                    problems[rel].append('anchor to a missing id: ' + h)
                continue
            path = unquote(h.split('#')[0].split('?')[0])
            target = os.path.normpath(os.path.join(os.path.dirname(f), path))
            if not os.path.exists(target):
                problems[rel].append('link to a missing file: ' + h)
            elif os.path.isdir(target):
                problems[rel].append('link to a folder (needs index.html): ' + h)
        elif n.tag in ('img', 'script', 'iframe', 'source', 'video', 'audio') and n.attrs.get('src'):
            s = n.attrs['src']
            if not re.match(r'^(https?:|data:)', s):
                t = os.path.normpath(os.path.join(os.path.dirname(f), unquote(s.split('#')[0].split('?')[0])))
                if not os.path.exists(t):
                    problems[rel].append('missing %s: %s' % (n.tag, s))
        elif n.tag == 'link' and n.attrs.get('href') and not re.match(r'^https?:', n.attrs['href']):
            t = os.path.normpath(os.path.join(os.path.dirname(f), n.attrs['href'].split('#')[0]))
            if not os.path.exists(t):
                problems[rel].append('missing stylesheet or icon: ' + n.attrs['href'])
        elif n.tag == 'button':
            a = n.attrs
            tool = n.closest(lambda x: 'data-w2-tool' in x.attrs or 'data-w2-part' in x.attrs)
            form = n.closest(lambda x: x.tag == 'form')
            theme = n.closest(lambda x: x.has_class('theme-switch'))
            hooked = any(k in a for k in HOOKS) or a.get('value') == 'close'
            if hooked:
                buttons['hooked'] += 1
            elif tool is not None:
                buttons['tool:' + (tool.attrs.get('data-w2-tool') or tool.attrs.get('data-w2-part'))] += 1
            elif form is not None:
                buttons['form'] += 1
            elif theme is not None:
                buttons['theme'] += 1
            elif a.get('aria-controls') and all(i in ids for i in a['aria-controls'].split()):
                # a tab or disclosure wired by site.js: it names the part of the page it controls
                buttons['controls'] += 1
            else:
                buttons['UNHANDLED'] += 1
                problems[rel].append('button with no behaviour: %s «%s»' % (a.get('class', ''), n.text_content().strip()[:50]))

n = sum(len(v) for v in problems.values())
for k, v in sorted(problems.items()):
    for p in Counter(v).most_common():
        print('%s: %s%s' % (k, p[0], ' (x%d)' % p[1] if p[1] > 1 else ''))
print('buttons:', dict(buttons))
print('problems:', n)
sys.exit(1 if n else 0)
