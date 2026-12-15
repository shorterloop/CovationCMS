"""Widgets that compute what they show. Their logic is rebuilt in plain JavaScript
(assets/js/tools/*.js); their data comes from the page's payload in the copy and is written into
the page as a JSON script element (read with JSON.parse, so it works from file://).

apply() finds each widget on a page, adds its data, and says which scripts the page needs.
"""
import json
import re
from html import escape, unescape

import os

from . import dom
from . import rsc

HARVEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'harvest')

# Classes the scripts add that no saved page contains: their styles must be kept.
EXTRA_CLASSES = {'is-open', 'is-on', 'is-picked', 'is-clean', 'is-example', 'is-error', 'has-unit', 'is-text',
                 'warn', 'res-filters__tab--active', 'wp-filter__tab--active', 'active',
                 'fo-claim-modes', 'fo-scan__banner', 'fo-scan__finding', 'fo-scan__findings', 'fo-scan__quote',
                 'fo-scan__rule', 'fo-scan__rule-label', 'fo-scan__rule-text', 'fo-scan__finding-head',
                 'fo-scan__finding-num', 'fo-scan__finding-name', 'fo-scan__src', 'fo-scan__oos-body',
                 'fo-scan__oos-list', 'fo-scan__oos-row', 'fo-scan__oos-num', 'fo-scan__oos-name',
                 'fo-scan__oos-reason', 'fo-scan__oos-foot', 'fo-scan__upload', 'fo-scan__drop', 'fo-scan__privacy',
                 'fo-scan__privacy-hd', 'fo-scan__privacy-body', 'fo-scan__drop-title', 'fo-scan__drop-hint',
                 'fo-mode__body', 'fo-mode__desc', 'fo-sig-hd', 'fo-sig-list', 'fo-distinguish',
                 'fo-distinguish__note', 'fo-withheld', 'org-readout__group', 'org-readout__grouplabel',
                 'org-readout__list', 'org-readout__item', 'org-readout__item--live', 'org-readout__itemtitle',
                 'org-acc__modes', 'org-mode', 'org-mode__num', 'org-mode__name', 'cmp-quiz__out',
                 'cmp-quiz__copy-row', 'cmp-quiz__copy-row--top', 'cmp-quiz__copy-row--bottom', 'cmp-quiz__textarea',
                 'cmp-quiz__note', 'dw-roi__panel--summary', 'dw-roi__summary', 'dw-roi__copy', 'dw-roi__ok',
                 'dw-roi__formula', 'dw-roi__result-tag', 'res-empty', 'wp-empty', 'be-excl'}


try:
    BODIES = json.load(open(os.path.join(HARVEST, '_props', 'fo-bodies.json')))
except FileNotFoundError:
    BODIES = {}


def _sentence_case(node):
    """Sentence case for a label's own words ('Industry Guides' -> 'Industry guides'); acronyms keep capitals."""
    first = next((c for c in node.children if c.is_text and c.text.strip()), None)
    if not first:
        return
    words = first.text.split(' ')
    seen = False
    for i, w in enumerate(words):
        if not w:
            continue
        if seen and not (len(w) > 1 and w.isupper()):
            words[i] = w.lower()
        seen = True
    first.text = ' '.join(words)


def data_script(id_, obj):
    s = json.dumps(obj, ensure_ascii=False).replace('</', '<\\/')
    return '<script type="application/json" id="%s">%s</script>' % (id_, s)


def plain(blocks):
    """Portable Text as plain text (blocks joined by a blank line)."""
    if not blocks:
        return ''
    if isinstance(blocks, str):
        return blocks
    out = []
    for b in blocks:
        if isinstance(b, dict) and b.get('_type') == 'block':
            out.append(''.join(s.get('text', '') for s in b.get('children') or [] if isinstance(s, dict)))
    return '\n\n'.join(out)


def price_table(rows):
    for p in rsc.find_props(rows, 'table'):
        t = p.get('table')
        if isinstance(t, dict) and t.get('plans'):
            return t
    return {'currency': 'USD', 'currencySymbol': '$', 'defaultPlanKey': 'product',
            'plans': [{'key': 'product', 'annualPerMonth': 400, 'monthly': 480}]}


_LABELS = None


def mode_labels():
    """Failure-mode names to their catalogue numbers (1.1, 4.9), as the failure ontology lists them."""
    global _LABELS
    if _LABELS is None:
        _LABELS = {}
        f = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'harvest', 'failure-ontology.json')
        if os.path.exists(f):
            t = dom.parse(json.load(open(f))['html'])
            for m in t.find_all(cls='fo-mode'):
                num, name = m.find(cls='fo-mode__num'), m.find(cls='fo-mode__name')
                if num and name:
                    _LABELS[unescape(name.text_content().strip())] = unescape(num.text_content().strip())
    return _LABELS


def apply(page, main, rsc_path, icons):
    tools = []
    scripts = []
    try:
        rows = rsc.load(rsc_path)
    except FileNotFoundError:
        rows = {}

    def need(*names):
        for n in names:
            if n not in tools:
                tools.append(n)

    # ---- failure-mode list with group filters ------------------------------------------------------
    lists = main.find_all(cls='fo-modes')
    if lists:
        props = [x for x in (rsc.find_props(rows, 'signatureHeading') or rsc.find_props(rows, 'withheldNote')) if x.get('modes')]
        if not props:
            # the page shows the same catalogue as /failure-ontology without carrying its data
            fo = rsc.load(os.path.join(os.path.dirname(os.path.dirname(rsc_path)), 'failure-ontology', 'index.rsc'))
            props = [x for x in rsc.find_props(fo, 'signatureHeading') if x.get('modes')]
        for k, box in enumerate(lists):
            p = props[min(k, len(props) - 1)] if props else {}
            modes = p.get('modes') or []
            groups = {g.get('key'): g.get('label') for g in p.get('groups') or []}
            label_to_key = {v: kk for kk, v in groups.items()}
            by_num = {str(m.get('num')): m for m in modes}
            names = {str(m.get('num')): m.get('name') for m in modes}
            cur = None
            for n in box.element_children():
                if n.has_class('fo-cluster-hd'):
                    cur = label_to_key.get(n.text_content().strip())
                    n.attrs['data-group'] = cur or ''
                    continue
                if not n.has_class('fo-mode'):
                    continue
                btn = n.find(cls='fo-mode__btn')
                num = (btn.attrs.get('aria-controls') or '').replace('fo-mode-', '')
                m = by_num.get(num, {})
                n.attrs['data-group'] = m.get('group') or cur or ''
                btn.attrs['data-w2-disclosure'] = ''
                shown = BODIES.get(page, {}).get(num)
                if shown:
                    # what the copy shows when the mode is opened, as it shows it
                    for b in dom.raw('<div class="fo-mode__body" id="fo-mode-%s" hidden>%s</div>' % (escape(num), shown)):
                        n.append(b)
                    continue
                body = ['<div class="fo-mode__body" id="fo-mode-%s" hidden>' % escape(num)]
                if rsc.has_text(m.get('description')):
                    body.append('<p class="fo-mode__desc">%s</p>' % rsc.portable(m.get('description'), inline=True))
                sigs = m.get('signatures') or []
                if sigs:
                    if p.get('signatureHeading'):
                        body.append('<p class="fo-sig-hd meta meta--upper">%s</p>' % escape(p['signatureHeading']))
                    body.append('<ul class="fo-sig-list">%s</ul>' % ''.join(
                        '<li>%s</li>' % rsc.portable(s, inline=True) for s in sigs))
                dist = m.get('distinguishFrom') or {}
                if dist and rsc.has_text(dist.get('explanation')):
                    others = [names.get(str(x)) or '#%s' % x for x in dist.get('modeNums') or [] if str(x) != num]
                    hd = 'Distinguish from: ' + ', '.join(others) if others else 'Distinguish from'
                    body.append('<div class="fo-distinguish"><p class="fo-sig-hd meta meta--upper">%s</p>'
                                '<p class="fo-distinguish__note">%s</p></div>' % (escape(hd), rsc.portable(dist['explanation'], inline=True)))
                if p.get('withheldNote'):
                    body.append('<p class="fo-withheld meta">%s</p>' % escape(p['withheldNote']))
                body.append('</div>')
                for b in dom.raw(''.join(body)):
                    n.append(b)
            box.attrs['data-w2-tool'] = 'fo-modes'
            bar = box.parent.find(cls='fo-filters') if box.parent else None
            if bar is not None:
                bar.attrs['data-w2-part'] = 'fo-modes'
        need('fo-modes')

    # ---- annotated brief (claims and their failure modes) ----------------------------------------
    sheets = main.find_all(cls='fo-sheet')
    if sheets:
        props = rsc.find_props(rows, 'docTitle')
        for k, box in enumerate(sheets):
            title_el = box.find(cls='fo-doc__title')
            title = title_el.text_content().strip() if title_el else ''
            p = next((x for x in props if (x.get('docTitle') or '').strip() == title), props[min(k, len(props) - 1)] if props else {})
            modes = p.get('modes') or []
            if not modes:
                lists_props = rsc.find_props(rows, 'signatureHeading')
                modes = lists_props[0].get('modes', []) if lists_props else []
            data = {
                'readout': rsc.portable(p.get('readout'), inline=True),
                'claims': [{'id': c.get('id'), 'label': c.get('label'), 'modes': [str(x) for x in c.get('modes') or []],
                            'note': rsc.portable(c.get('note'), inline=True)} for c in p.get('claims') or []],
                'modes': {str(m.get('num')): {'name': m.get('name'), 'label': m.get('label') or str(m.get('num'))} for m in modes},
            }
            run_ids = [r.get('claimId') for para in p.get('doc') or [] for r in para.get('runs') or [] if r.get('claimId')]
            for b, cid in zip(box.find_all(cls='fo-sig'), run_ids):
                b.attrs['data-claim'] = cid
            for b, c in zip(box.find_all(cls='fo-flag'), p.get('claims') or []):
                b.attrs['data-claim'] = c.get('id')
            sid = 'w2-fo-sheet-%d' % k
            box.attrs['data-w2-tool'] = 'fo-sheet'
            box.attrs['data-w2-data'] = sid
            scripts.append(data_script(sid, data))
        need('fo-sheet')

    # ---- document scanner (sample documents) ------------------------------------------------------
    scans = main.find_all(cls='fo-scan')
    if scans:
        found = rsc.find_props(rows, 'corpus')
        if found:
            p = found[0]
        else:
            slug = page.strip('/').replace('/', '__') or 'index'
            p = json.load(open(os.path.join(HARVEST, '_props', slug + '__fo-scan.json')))
        corpus = p.get('corpus') or {}
        data = {'documents': corpus.get('documents') or [], 'copy': p.get('copy') or {}}
        for k, box in enumerate(scans):
            sid = 'w2-fo-scan-%d' % k
            box.attrs['data-w2-tool'] = 'fo-scan'
            box.attrs['data-w2-data'] = sid
            box.attrs['data-w2-live'] = 'https://shorterloop.com' + page
            scripts.append(data_script(sid, data))
        need('fo-scan')

    # ---- org diagnostic -------------------------------------------------------------------------------
    diags = main.find_all(cls='org-diag')
    if diags:
        arrs = [a.get('arrangements') for a in rsc.find_props(rows, 'arrangements') if isinstance(a.get('arrangements'), list)]
        # the list the quiz is drawn from is the one whose questions have options
        arrs.sort(key=lambda L: -sum(len(a.get('options') or []) for a in L))
        arr = arrs[0] if arrs else []
        labels = mode_labels()
        data = [{'n': a.get('n'), 'title': a.get('title'),
                 'options': [{'label': o.get('label'), 'live': bool(o.get('indicatesLive'))} for o in a.get('options') or []],
                 'modes': [{'num': labels.get(m.get('name')) or str(m.get('num') or '').zfill(2), 'name': m.get('name')}
                           for m in a.get('modes') or []]} for a in arr]
        for k, box in enumerate(diags):
            sid = 'w2-org-diag-%d' % k
            box.attrs['data-w2-tool'] = 'org-diag'
            box.attrs['data-w2-data'] = sid
            scripts.append(data_script(sid, data))
        need('org-diag')

    # ---- ROI wizard -------------------------------------------------------------------------------------
    rois = main.find_all(cls='dw-roi')
    if rois:
        cap = rois[0].find(cls='dw-roi__caption')
        for k, box in enumerate(rois):
            sid = 'w2-dw-roi-%d' % k
            box.attrs['data-w2-tool'] = 'dw-roi'
            box.attrs['data-w2-data'] = sid
            scripts.append(data_script(sid, {'price': price_table(rows),
                                              'caption': cap.text_content() if cap else ''}))
        need('format', 'dw-roi')

    # ---- prompt-builder quiz -------------------------------------------------------------------------
    quizzes = main.find_all(cls='cmp-quiz')
    if quizzes:
        props = [p for p in rsc.find_props(rows, 'data') if isinstance(p.get('data'), dict) and p['data'].get('questions')]
        for k, box in enumerate(quizzes):
            d = props[min(k, len(props) - 1)]['data'] if props else {}
            qs = [q for q in d.get('questions') or [] if q.get('label') or q.get('options')]
            data = {
                'mode': 'scored' if d.get('mode') == 'scored' else 'promptBuilder',
                'cta': (d.get('ctaLabel') or '').strip(),
                'questions': [{'label': q.get('label') or '', 'promptText': q.get('promptText') or '',
                               'options': [{'label': o.get('label') or '', 'value': o.get('value') or '',
                                            'score': o.get('score')} for o in q.get('options') or []]} for q in qs],
                'preamble': plain(d.get('promptPreamble')).strip(),
                'instructions': plain(d.get('promptInstructions')).strip(),
                'resultNote': rsc.portable(d.get('resultNote')),
                'bands': [{'min': b.get('min'), 'max': b.get('max'), 'verdict': rsc.portable(b.get('verdict'))}
                          for b in d.get('resultBands') or []],
            }
            sid = 'w2-cmp-quiz-%d' % k
            box.attrs['data-w2-tool'] = 'cmp-quiz'
            box.attrs['data-w2-data'] = sid
            scripts.append(data_script(sid, data))
        need('format', 'cmp-quiz')

    # ---- cost calculators -------------------------------------------------------------------------------
    calcs = main.find_all(cls='cmp-calc')
    if calcs:
        props = [p for p in rsc.find_props(rows, 'competitorName')]
        for k, box in enumerate(calcs):
            p = props[min(k, len(props) - 1)] if props else {}
            sid = 'w2-cmp-calc-%d' % k
            box.attrs['data-w2-tool'] = 'cmp-calc'
            box.attrs['data-w2-data'] = sid
            link = p.get('fullLinkUrl')
            scripts.append(data_script(sid, {
                'price': price_table(rows), 'competitor': p.get('competitorName') or '', 'unit': p.get('unit') or 'maker',
                'defaultRate': p.get('defaultRate'), 'title': p.get('title') or 'Break-even',
                'subtitle': p.get('subtitle') or 'Nothing is sent anywhere. If it says stay put, stay put.',
                'linkText': p.get('fullLinkText'), 'linkUrl': link}))
        need('format', 'be-chart', 'cmp-calc')

    tools_be = main.find_all(cls='be-tool')
    if tools_be:
        for k, box in enumerate(tools_be):
            sid = 'w2-break-even-%d' % k
            box.attrs['data-w2-tool'] = 'break-even'
            box.attrs['data-w2-data'] = sid
            scripts.append(data_script(sid, {'price': price_table(rows)}))
        need('format', 'be-chart', 'break-even')

    # ---- library filters ---------------------------------------------------------------------------------
    if main.find(cls='res-filters'):
        props = [p['data'] for p in rsc.find_props(rows, 'data') if isinstance(p.get('data'), dict) and 'whitePapers' in p['data']]
        info = {}
        if props:
            d = props[0]
            for kind, key in (('whitePaper', 'whitePapers'), ('guide', 'guides'), ('template', 'templates')):
                for it in d.get(key) or []:
                    info[it.get('title', '').strip()] = (kind, ' '.join(filter(None, [it.get('title'), it.get('description'), it.get('category')])).lower())
        types = {'all resources': 'all', 'white papers': 'whitePaper', 'guides': 'guide', 'templates': 'template'}
        for tab in main.find_all(cls='res-filters__tab'):
            first = next((c for c in tab.children if c.is_text and c.text.strip()), None)
            tab.attrs['data-type'] = types.get(first.text_content().strip().lower(), 'all') if first else 'all'
            _sentence_case(tab)
        grid = main.find(cls='res-grid')
        for card in (grid.find_all(cls='res-card') if grid else []):
            t = card.find(cls='res-card__title')
            title = t.text_content().strip() if t else ''
            kind, search = info.get(title, ('', title.lower()))
            card.attrs['data-type'] = kind
            card.attrs['data-search'] = search
        main.find(cls='res-filters').attrs['data-w2-tool'] = 'res-filters'
        need('res-filters')

    if main.find(cls='wp-filter'):
        cats = {}
        for p in rsc.find_props(rows, 'papers'):
            for pp in p.get('papers') or []:
                cats['/white-papers/' + (pp.get('slug') or '')] = ((pp.get('category') or {}).get('slug') or '')
            tabs_src = p.get('categories') or []
        wf = main.find(cls='wp-filter')
        tabs = wf.find_all(cls='wp-filter__tab')
        slugs = ['all'] + [c.get('slug') for c in tabs_src] if rsc.find_props(rows, 'papers') else []
        for t, sl in zip(tabs, slugs):
            t.attrs['data-cat'] = sl or ''
            t.attrs['type'] = 'button'
        cards = main.find_all(cls='wp-paper-card')
        for card in cards:
            if not card.attrs.get('data-cat'):
                card.attrs['data-cat'] = cats.get(card.attrs.get('href', ''), '')
        # labels in sentence case; a category with no papers is not offered (its tab stays in the page, hidden)
        title = wf.find(cls='wp-filter__title')
        if title:
            _sentence_case(title)
        for t in tabs:
            _sentence_case(t)
            cat = t.attrs.get('data-cat') or 'all'
            n = t.find(cls='wp-filter__tab-count')
            if cat != 'all' and n and n.text_content().strip() == '0':
                t.attrs['hidden'] = None
        wf.attrs['data-w2-tool'] = 'wp-filter'
        need('wp-filter')

    # ---- "Ask an AI" form: the provider buttons are a choice ----------------------------------------
    if main.find(cls='compare-provider-grid'):
        need('compare-form')

    # ---- the Sage demo: three questions, each replayed, two of them waiting for a choice -------------
    sage = main.find(cls='dw-sage')
    if sage:
        demo = json.load(open(os.path.join(HARVEST, 'sage-demo.json')))
        box = sage.closest(lambda n: n.has_class('w2-states'))
        if box is not None:
            # the harvest saved one copy per picked question; keep the first, the script plays the rest
            box.replace_with(sage)
        for n in sage.elements():
            n.attrs.pop('data-w2-go', None)
        for n in sage.find_all(cls='dw-sage__sessions'):
            for b in n.find_all(cls='dw-sage__session'):
                if b.tag == 'button':
                    b.attrs['type'] = 'button'
        sid = 'w2-dw-sage-0'
        sage.attrs['data-w2-tool'] = 'dw-sage'
        sage.attrs['data-w2-data'] = sid
        # what the input bar and the progress marks say while Sage works (the copy's own words)
        demo['working'] = {'stop': 'Stop', 'hint': 'Sage is working. Press <span class="dw-sage__kbd">Esc</span> or Stop to cancel',
                           'dots': ['•', '••', '•••'], 'stopped': 'Stopped'}
        demo.pop('workingBar', None)
        demo.pop('idleBar', None)
        scripts.append(data_script(sid, demo))
        for q in demo['questions']:
            for h in [q.get('gate') or '', q.get('ready') or ''] + list(q['outcomes'].values()):
                for c in re.findall(r'class="([^"]*)"', h):
                    EXTRA_CLASSES.update(c.split())
        EXTRA_CLASSES.update({'is-current', 'is-stopped', 'is-next', 'is-waiting', 'is-open', 'is-idle', 'is-active',
                              'is-working', 'dw-sage__stop', 'dw-sage__hint', 'dw-sage__kbd', 'dw-sage__placeholder'})
        need('format', 'dw-sage')

    # ---- the captured Sage session: plays when it comes into view, and on Replay --------------------
    for k, w in enumerate(main.find_all(cls='sage-widget')):
        sid = 'w2-sage-widget-%d' % k
        w.attrs['data-w2-tool'] = 'sage-widget'
        w.attrs['data-w2-data'] = sid
        # the header's two words: the copy says "thinking…" while Sage works, "answered" after
        scripts.append(data_script(sid, {'busy': 'thinking…', 'done': 'answered'}))
        EXTRA_CLASSES.update({'is-doing', 'is-shown'})
        need('format', 'sage-widget')

    return tools, scripts
