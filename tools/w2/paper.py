"""The sales-led discovery white paper, laid out for reading (2026-12-13).

Words stay the paper's own. What changes:
- the hero lists the chapters, so the first screen says what is inside; the cover picture (a copy of figure 1 with
  both ends of the seesaw labelled "This quarter's revenue") is dropped;
- every chapter gets its own id (all twelve shared one, so every contents link opened chapter 1) and a hanging
  number; the two toolkit sections lose the broken "05 — " and "06 — " labels;
- the four figures are drawn again in the site's tokens (they were pictures of small text in large empty frames,
  figure 1 had the same wrong label as the cover, and figure 4 was a table drawn as a picture, with "SORUCE");
- "what they tell sales / what this actually means" pairs sit side by side;
- the download form gets visible labels and a working button.
"""
import re
from html import escape

from . import dom

PAGE = 'white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning'


def _t(n):
    return re.sub(r'\s+', ' ', n.text_content() if n is not None else '').strip()


def _e(s):
    return escape(s, quote=False)


def _slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:60]


def _curly(s):
    s = re.sub(r'(^|[\s(\[])"', '\\1\u201c', s)
    return s.replace('"', '\u201d')


def _set_text(n, text):
    n.children = [dom.text(text)]


# ---- the four figures ------------------------------------------------------------------------------------------

def _fig_tradeoff():
    return ('<svg class="pp-diagram" viewBox="0 0 640 230" role="img" aria-label="A seesaw on the sales-led incentive structure: '
            'this quarter\u2019s revenue sits low and heavy, future learning rides high and light.">'
            '<line class="pp-d-beam" x1="112" y1="150" x2="528" y2="88"/>'
            '<polygon class="pp-d-pivot" points="320,121 294,170 346,170"/>'
            '<text class="pp-d-note" x="320" y="194" text-anchor="middle">The sales-led</text>'
            '<text class="pp-d-note" x="320" y="212" text-anchor="middle">incentive structure</text>'
            '<rect class="pp-d-heavy" x="30" y="118" width="176" height="60" rx="10"/>'
            '<text class="pp-d-on" x="118" y="143" text-anchor="middle">This quarter\u2019s</text>'
            '<text class="pp-d-on" x="118" y="162" text-anchor="middle">revenue</text>'
            '<rect class="pp-d-light" x="434" y="50" width="176" height="60" rx="10"/>'
            '<text class="pp-d-ink" x="522" y="85" text-anchor="middle">Future learning</text>'
            '</svg>')


def _fig_collapse():
    voices = (('pp-d-v1', 'Economic buyer', 24), ('pp-d-v2', 'Champion / user', 82), ('pp-d-v3', 'Sales narrative', 140))
    out = ['<svg class="pp-diagram" viewBox="0 0 680 210" role="img" aria-label="Three voices, the economic buyer, the champion '
           'and the sales narrative, pass through CRM and pipeline review and come out as one line of customer feedback with '
           'the context lost."><defs><marker id="pp-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
           'orient="auto-start-reverse"><path class="pp-d-head" d="M0 0L10 5L0 10z"/></marker></defs>']
    for cls, label, y in voices:
        out.append('<rect class="%s" x="16" y="%d" width="168" height="44" rx="8"/>' % (cls, y))
        out.append('<text class="pp-d-ink" x="100" y="%d" text-anchor="middle">%s</text>' % (y + 27, label))
        out.append('<path class="pp-d-flow" d="M184 %d C 240 %d, 250 104, 296 104"/>' % (y + 22, y + 22))
    out.append('<path class="pp-d-funnel" d="M300 64 H388 L356 112 V150 H332 V112 Z"/>'
               '<text class="pp-d-note" x="344" y="176" text-anchor="middle">CRM / pipeline</text>'
               '<text class="pp-d-note" x="344" y="194" text-anchor="middle">review</text>'
               '<line class="pp-d-flow" x1="392" y1="104" x2="452" y2="104" marker-end="url(#pp-arrow)"/>'
               '<rect class="pp-d-out" x="458" y="72" width="206" height="64" rx="8"/>'
               '<text class="pp-d-inv" x="561" y="100" text-anchor="middle">\u201cCustomer feedback\u201d</text>'
               '<text class="pp-d-inv pp-d-small" x="561" y="120" text-anchor="middle">Context lost</text></svg>')
    return ''.join(out)


def _fig_divergence():
    import math
    x0, x1, top, bottom = 56, 616, 24, 196

    def pts(f):
        p = []
        for i in range(0, 57):
            t = i / 56
            p.append((x0 + t * (x1 - x0), bottom - f(t) * (bottom - top)))
        return p
    rev = pts(lambda t: 0.04 + 0.92 / (1 + math.exp(-9 * (t - 0.5))))
    coh = pts(lambda t: 0.96 - 0.92 / (1 + math.exp(-9 * (t - 0.42))))
    cross = next(i for i in range(len(rev)) if rev[i][1] <= coh[i][1])
    path = lambda p: 'M' + ' L'.join('%.1f %.1f' % xy for xy in p)
    gap = rev[cross:] + list(reversed(coh[cross:]))
    return ('<svg class="pp-diagram" viewBox="0 0 640 236" role="img" aria-label="From seed to series B, revenue rises while '
            'strategic coherence falls; after they cross, the widening gap between them is debt that compounds.">'
            '<path class="pp-d-gap" d="%s Z"/>'
            '<line class="pp-d-axis" x1="%d" y1="%d" x2="%d" y2="%d"/><line class="pp-d-axis" x1="%d" y1="%d" x2="%d" y2="%d"/>'
            '<path class="pp-d-coh" d="%s"/><path class="pp-d-rev" d="%s"/>'
            '<text class="pp-d-note" x="%d" y="222">Seed</text>'
            '<text class="pp-d-note" x="%d" y="222" text-anchor="middle">Series A</text>'
            '<text class="pp-d-note" x="%d" y="222" text-anchor="end">Series B</text>'
            '<text class="pp-d-tag" x="%d" y="%d" text-anchor="end">Debt</text>'
            '</svg>'
            '<ul class="pp-legend"><li><span class="pp-legend__rev" aria-hidden="true"></span>Revenue</li>'
            '<li><span class="pp-legend__coh" aria-hidden="true"></span>Strategic coherence</li>'
            '<li><span class="pp-legend__gap" aria-hidden="true"></span>Debt that compounds</li></ul>'
            % (path(gap), x0, top - 8, x0, bottom, x0, bottom, x1, bottom, path(coh), path(rev), x0, (x0 + x1) // 2, x1,
               x1 - 8, int((rev[-1][1] + coh[-1][1]) / 2) + 5))


def _fig_tagging():
    rows = (('Economic buyer', 'Risk mitigation, compliance', 'pp-tag--info', 'Table stakes', 'do it to sell'),
            ('Champion / user', 'Workflow efficiency, pain', 'pp-tag--ok', 'Value driver', 'do it to retain'),
            ('Sales narrative', 'Deal momentum, fear of missing out', 'pp-tag--warn', 'Validate or ignore', 'likely noise'))
    body = ''.join('<tr><th scope="row">%s</th><td>%s</td><td><span class="pp-tag %s">%s</span> %s</td></tr>' % r for r in rows)
    return ('<div class="pp-table-wrap"><table class="pp-table"><thead><tr><th scope="col">Source</th><th scope="col">Motivation</th>'
            '<th scope="col">Product action</th></tr></thead><tbody>%s</tbody></table></div>' % body)


FIGURES = {1: ('The invisible trade-off', _fig_tradeoff), 2: ('The signal collapse', _fig_collapse),
           3: ('Growth against fit', _fig_divergence), 4: ('Voice tagging', _fig_tagging)}


def _figures(main_el):
    for i, fig in enumerate(main_el.find_all(tag='figure', cls='wpp-svg-diagram')):
        n = i + 1
        if n not in FIGURES:
            continue
        title, draw = FIGURES[n]
        cap = _t(fig.find(tag='figcaption'))
        html = ('<figure class="pp-fig" aria-labelledby="pp-fig-%d"><figcaption class="pp-fig__head" id="pp-fig-%d">'
                '<span class="pp-fig__n">Figure %d</span><strong class="pp-fig__title">%s</strong><span class="pp-fig__text">%s</span>'
                '</figcaption><div class="pp-fig__body">%s</div></figure>' % (n, n, n, title, _e(cap), draw()))
        fig.replace_with(*dom.raw(html))


# ---- the rest --------------------------------------------------------------------------------------------------

def _chapters(main_el):
    article = main_el.find(tag='article')
    secs = article.find_all(tag='section', cls='wpp-section')
    chapters, used, num = [], set(), 0
    for sec in secs:
        h2 = sec.find(tag='h2')
        title = _t(h2)
        label = sec.find(cls='wpp-section-label')
        kicker = re.sub(r'^\d+\s*\u2014\s*', '', _t(label)).strip() if label is not None else ''
        slug = _slug(title.split(':')[0])
        while slug in used:
            slug += '-2'
        used.add(slug)
        sec.attrs['id'] = slug
        if label is not None:
            label.remove()
        if kicker:                      # a numbered chapter
            num += 1
            sec.insert(0, dom.raw('<span class="pp-num" aria-hidden="true">%02d</span>' % num)[0])
            sec.add_class('pp-chapter')
        chapters.append((slug, title, bool(kicker)))
    # the contents list: its first entries are these sections in order
    links = [li.find(tag='a') for li in main_el.find_all(cls='wpp-toc-item--h2')]
    for a, (slug, _, _) in zip(links, chapters):
        a.attrs['href'] = '#' + slug
    for a in main_el.find_all(cls='wpp-toc-link'):
        a.remove_class('active')
    return chapters, links


def _pairs(main_el):
    """'What they tell sales:' and 'What this actually means:' side by side."""
    article = main_el.find(tag='article')
    kids = article.children
    i = 0
    while i < len(kids) - 1:
        a, b = kids[i], kids[i + 1]
        if (not a.is_text and not b.is_text and a.tag == 'p' and b.tag == 'p'
                and _t(a.find(tag='strong')).startswith('What') and _t(b.find(tag='strong')).startswith('What')):
            box = dom.Node('div', {'class': 'pp-pair'})
            article.insert(i, box)
            for p in (a, b):
                p.remove()
                strong = p.find(tag='strong')
                head = _t(strong).rstrip(':')
                strong.remove()
                cell = dom.raw('<div class="pp-pair__cell"><p class="pp-pair__head">%s</p><p class="pp-pair__said">%s</p></div>'
                               % (_e(head), _e(_curly(_t(p)))))[0]
                box.append(cell)
        i += 1


def _hero(main_el, chapters, links):
    hero = main_el.find(cls='wpp-hero')
    img = hero.find(cls='wpp-hero-image')
    if img is not None:
        img.remove()
    short = {a.attrs.get('href', '')[1:]: _t(a) for a in links}
    items = ''.join('<li><a href="#%s">%s</a></li>' % (slug, _e(short.get(slug) or title.split(':')[0]))
                    for slug, title, numbered in chapters if numbered)
    extra = ', '.join('<a href="#%s">%s</a>' % (slug, _e(title)) for slug, title, numbered in chapters if not numbered)
    text = dom.Node('div', {'class': 'pp-hero__text'})
    for n in [c for c in hero.children]:
        n.remove()
        text.append(n)
    hero.append(text)
    hero.append(dom.raw('<nav class="pp-contents" aria-labelledby="pp-contents-title"><p class="pp-contents__title" '
                        'id="pp-contents-title">In this paper</p><ol class="pp-contents__list">%s</ol>'
                        '<p class="pp-contents__more">Then the toolkit: %s.</p></nav>' % (items, extra))[0])
    hero.add_class('pp-hero')


def _words(main_el, first):
    for n in main_el.iter():
        if n.is_text:
            continue
        t = _t(n)
        if n.has_class('wpp-meta-item'):
            for c in n.children:
                if c.is_text and c.text.strip():
                    c.text = c.text[0] + c.text[1:].lower() if c.text.strip() not in ('20 min read',) else c.text
        elif n.has_class('wpp-summary-label') and t == 'Executive Summary':
            _set_text(n, 'Executive summary')
            n.tag = 'h2'                # heads the three findings below it (h3)
        elif n.attrs.get('data-w2-copy-label') is not None and t == 'Copy Link':
            _set_text(n, 'Copy link')
        elif n.has_class('wpp-toc-cta-title'):
            _set_text(n, 'Get the PDF and templates')
        elif n.tag == 'a' and n.has_class('btn') and t == 'Email me \u2192':
            _set_text(n, 'Email me the PDF')
        elif n.tag == 'a' and n.has_class('btn') and t == 'Read full analysis \u2192':
            _set_text(n, 'Read the full analysis')
            n.attrs['href'] = '#' + first
    for h in main_el.find_all(tag='h3'):
        h.attrs.pop('aria-level', None)
    for q in main_el.find_all(cls='wpp-pull-quote'):
        for p in q.find_all(tag='p'):
            if len(p.children) == 1 and p.children[0].is_text:
                p.children[0].text = _curly(p.children[0].text)


def _form(main_el):
    form = main_el.find(cls='lead-capture__form')
    if form is None:
        return
    labels = {'First Name': 'First name', 'Last Name': 'Last name', 'Work Email': 'Work email'}
    for i, inp in enumerate(form.find_all(tag='input', cls='lead-capture__input')):
        name = labels.get(inp.attrs.pop('aria-label', ''), '')
        if not name:
            continue
        fid = 'pp-lead-%d' % i
        inp.attrs['id'] = fid
        inp.attrs['name'] = _slug(name).replace('-', '_')
        inp.attrs['autocomplete'] = {'First name': 'given-name', 'Last name': 'family-name', 'Work email': 'email'}[name]
        if inp.attrs.get('placeholder') in ('Jane', 'Smith'):
            del inp.attrs['placeholder']
        lab = dom.raw('<label class="pp-label" for="%s">%s</label>' % (fid, name))[0]
        inp.parent.insert(inp.parent.children.index(inp), lab)
    form.add_class('w2-fields')
    boxes = form.find_all(pred=lambda n: n.tag == 'input' and n.attrs.get('type') == 'checkbox')
    for i, cb in enumerate(boxes):
        cb.attrs['name'] = ('email_consent', 'privacy_consent')[i] if i < 2 else 'consent_%d' % i
    if len(boxes) > 1:
        boxes[1].attrs['required'] = ''
        boxes[1].attrs['data-w2-msg'] = 'Agree to the Privacy Policy and Terms to get the paper.'
    btn = form.find(tag='button')
    if btn is not None:
        btn.attrs.pop('disabled', None)
        if _t(btn) == 'Send to My Email':
            _set_text(btn, 'Send it to my email')


def _quotes(main_el):
    """Straight double quotes in the paper's own text become curly ones."""
    for box in main_el.find_all(pred=lambda n: n.has_class('wpp-summary-container', 'wpp-article', 'pp-hero__text')):
        for n in box.iter():
            if n.is_text and '"' in (n.text or '') and not n.parent.closest(lambda a: a.tag in ('script', 'style', 'code', 'svg')):
                n.text = _curly(n.text)


def sales_led(main_el, page):
    if page.strip('/') != PAGE or main_el.has_class('pg-paper'):
        return
    main_el.add_class('pg-paper')
    chapters, links = _chapters(main_el)
    _figures(main_el)
    _pairs(main_el)
    _hero(main_el, chapters, links)
    _words(main_el, chapters[0][0] if chapters else '')
    _form(main_el)
    _quotes(main_el)
