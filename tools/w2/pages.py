"""Every page but the home page, arranged with the home page's patterns (web2.css section 12).

The home page (w2/home.py) set the rules: the Angular app's page head (overline, title, one line), its card
and tag, sections that alternate page and surface instead of dark bands, related items in one card split by
hairlines instead of a scatter of boxes, links that are not underlined, sentence-case actions, and one
closing card with the words on the left and the actions on the right. This module applies those rules to
the other 76 pages through the blocks they share, so every word, link, figure and form stays where the copy
put it: nothing is cut, only arranged and classed.

  pg            <main> of a page this module arranged
  pg-band       a full-width section; pg-alt marks every other one, which sits on the surface colour
  pg-head       a section's head (overline, title, lede); its title takes .hs__title
  pg-cells      sibling cards drawn as one card with hairlines between them
  hs-cta        the closing call to action, rebuilt as the home page's closing card

What it does not touch: anything inside a live widget (data-w2-tool, data-w2-part), a state switch
(.w2-states) or a form (data-w2-form). Those belong to w2/tools.py and w2/polish.py; a form is only ever
moved whole.
"""
import re

from . import dom
from .home import _txt

# Section classes the copy uses to darken a band or tint it; the page alternates on its own instead
BAND_CLASSES = ('section--ink', 'section--band', 'cap-section-bg--primary', 'cap-section-bg--secondary',
                'section--divider-bottom', 'section--divider-top', 'lt-section--alt')

# The copy's closing sections: a heading, a line or two, and the actions (or a sign-up form)
CLOSING = ('final-cta-section', 'sol-closing', 'cap-final-cta', 'cmp-close', 'lt-close', 'guides-cta', 'org-cta',
           'compare-cta-section', 'chub-close', 'pricing-close', 'blog-cat-newsletter', 'blog-post-newsletter',
           'blog-author-newsletter', 'blog-newsletter-banner', 'wp-newsletter', 'pm-toolkit-notify')

HEADS = ('section-header', 'lb-header', 'lt-head', 'cap-faq-header', 'blog-cat-posts-header')

# Words that keep their capitals when a Title Case label is put in sentence case
PROPER = {'shorter', 'loop', 'sage', 'claude', 'chatgpt', 'jira', 'aha!', 'aha', 'productboard', 'asana', 'g2',
          'capterra', 'slack', 'linear', 'notion', 'make', 'azure', 'devops', 'monte', 'carlo', 'dave', 'i',
          'english', 'india', 'google', 'microsoft', 'teams', 'zoom', 'hubspot', 'salesforce', 'figma', 'miro'}


def _protected(n):
    """Inside a live widget, a state switch or a form: left exactly as the copy and w2/tools.py made it."""
    while n is not None:
        a = getattr(n, 'attrs', None) or {}
        if 'data-w2-tool' in a or 'data-w2-part' in a or 'data-w2-form' in a or 'w2-states' in a.get('class', '').split():
            return True
        n = n.parent
    return False


def sentence_case(s):
    """'Start Free Trial' -> 'Start free trial'; labels already in sentence case, names and acronyms kept."""
    words = s.split(' ')
    small = {'with', 'from', 'into', 'onto', 'over', 'than', 'that', 'upon', 'about', 'your'}
    long_words = [w for w in words if len(re.sub(r'\W', '', w)) > 3 and re.sub(r'\W', '', w) not in small]
    if len(words) < 2 or not long_words or not all(w[:1].isupper() for w in long_words):
        return s
    out = [words[0]]
    for w in words[1:]:
        bare = re.sub(r'[^\w!]', '', w)
        if bare.lower() in PROPER or (len(bare) > 1 and bare.isupper()) or re.search(r'\d', bare):
            out.append(w)
        else:
            out.append(w[:1].lower() + w[1:])
    return ' '.join(out)


def _sentence_text(el):
    for c in el.children:
        if c.is_text and c.text.strip():
            c.text = sentence_case(c.text)


def _recolour_buttons(root):
    """The copy's buttons for dark bands become the app's primary and secondary buttons."""
    for a in root.find_all(lambda n: n.has_class('btn')):
        cls = a.attrs.get('class', '')
        cls = re.sub(r'\bbtn--white\b', 'btn--primary', cls)
        cls = re.sub(r'\bbtn--outline-white\b', 'btn--secondary', cls)
        a.attrs['class'] = cls


# ---- bands: page and surface take turns, no dark bands ---------------------------------------------------

def bands(main_el):
    # a section the copy left empty only adds a gap
    for s in [c for c in main_el.children if not c.is_text and c.tag == 'section']:
        if not _txt(s) and s.find(lambda n: n.tag in ('img', 'iframe', 'svg', 'video', 'form', 'canvas')) is None \
                and not s.attrs.get('id') and s.find(lambda n: 'data-w2-tool' in n.attrs) is None:
            s.remove()
    secs = [c for c in main_el.children if not c.is_text and c.tag == 'section']
    for s in secs:
        for c in BAND_CLASSES:
            if s.has_class(c):
                s.attrs['class'] = ' '.join(x for x in s.attrs['class'].split() if x != c)
    full = [s for s in secs if not s.has_class('page-hero') and not s.has_class('hs-cta')
            and any((not c.is_text) and 'container' in c.attrs.get('class', '') for c in s.children)]
    for i, s in enumerate(full):
        s.add_class('pg-band')
        if i % 2 == 0:
            s.add_class('pg-alt')


# ---- heads: the app's page head ----------------------------------------------------------------------------

def heads(main_el):
    for h in main_el.find_all(lambda n: any(n.has_class(c) for c in HEADS)):
        if _protected(h):
            continue
        h.add_class('pg-head')
        t = h.find(lambda n: n.tag in ('h2', 'h3'))
        if t is not None and t.tag == 'h2':
            t.add_class('hs__title')


# ---- cells: sibling cards become one card split by hairlines ----------------------------------------------

def _is_card(n):
    return (not n.is_text) and any(re.search(r'(^|-)card$', c) for c in n.attrs.get('class', '').split())


def cells(main_el):
    for box in main_el.find_all(lambda n: len([c for c in n.children if not c.is_text]) >= 2):
        kids = [c for c in box.children if not c.is_text]
        if not (all(_is_card(k) for k in kids) or all(k.tag == 'article' for k in kids)) or _protected(box):
            continue
        if box.has_class('lb-card-trail') or box.closest(lambda n: n.has_class('lb-card-trail')) is not None:
            continue  # a trail of steps keeps its arrows
        if any(k.find(tag='img') is not None or k.find(tag='picture') is not None for k in kids):
            continue  # cards that lead with a picture stay separate
        box.add_class('pg-cells')


# ---- closing: the home page's closing card ----------------------------------------------------------------

def _closing_sections(main_el):
    secs = main_el.find_all(tag='section')
    found = [s for s in secs if any(s.has_class(c) for c in CLOSING) and not _protected(s)]
    if secs:
        last = secs[-1]
        if last not in found and last.find(lambda n: n.has_class('cta-section', 'be-ctas', 'caps-cta-box')) is not None:
            found.append(last)
    return found


def _ancestors(n):
    out = []
    while n is not None:
        out.append(n)
        n = n.parent
    return out


def _act(sec):
    """The first form or button in the section: where the actions start."""
    return sec.find(lambda n: (n.tag == 'form' and 'data-w2-form' in n.attrs)
                    or (n.tag == 'a' and n.has_class('btn')) or (n.tag == 'button' and n.has_class('btn')))


def closing(main_el):
    for sec in _closing_sections(main_el):
        h = sec.find(lambda n: n.tag in ('h2', 'h3'))
        act = _act(sec)
        if h is None or act is None:
            continue
        # the smallest box holding both the heading and the first action
        up = _ancestors(h)
        wrap = next(a for a in _ancestors(act) if a in up)
        kids = [c for c in wrap.children if not (c.is_text and not c.text.strip())]
        split = next(i for i, c in enumerate(kids) if c is act or c in _ancestors(act))
        text, acts = kids[:split], kids[split:]
        hidx = next((i for i, t in enumerate(text) if t is h or t in _ancestors(h)), None)
        if hidx is None:
            continue
        # a lone logo or icon above the heading is decoration, not words
        text = [c for c in text if c.is_text or _txt(c) or c.find(tag='img') is not None]
        # one plain box around all the words: its children are the words
        while len([t for t in text if not t.is_text]) == 1:
            box = next(t for t in text if not t.is_text)
            if box is h or box.tag != 'div' or box.attrs.get('class') or box.attrs.get('id'):
                break
            text = [c for c in box.children if not (c.is_text and not c.text.strip())]
        hidx = next(i for i, t in enumerate(text) if t is h or t in _ancestors(h))
        _recolour_buttons(sec)
        for a in sec.find_all(lambda n: n.has_class('btn')):
            a.attrs['class'] = ' '.join(x for x in a.attrs['class'].split() if x not in ('btn--lg', 'btn--glow'))
            if not _protected(a):
                _sentence_text(a)
        for c in kids:
            c.remove()
        # long fine print after the actions reads with the words, not beside the buttons
        late = []
        for c in list(acts):
            if (not c.is_text) and c.tag == 'p' and len(_txt(c)) > 70 and c.find(lambda n: n.has_class('btn')) is None:
                acts.remove(c)
                late.append(c)
                c.add_class('pg-fine')
        # buttons that stand loose take one row
        grouped, row = [], None
        for c in acts:
            if (not c.is_text) and c.tag == 'a' and c.has_class('btn'):
                if row is None:
                    row = dom.Node('div', {'class': 'hs-cta__btns'})
                    grouped.append(row)
                row.append(c)
            else:
                row = None
                grouped.append(c)
        h.add_class('hs__title')
        if text[hidx] is h:
            lede = next((t for t in text[hidx + 1:] if not t.is_text), None)
        else:  # the heading sits in a box with its line: the element after it
            sibs = [c for c in h.parent.children if not c.is_text]
            lede = sibs[sibs.index(h) + 1] if sibs.index(h) + 1 < len(sibs) else None
        if lede is not None:
            lede.add_class('hs__lede')
        for t in text:
            if not t.is_text and t.has_class('eyebrow'):
                t.add_class('hs__eyebrow')
        new = next(n for n in dom.raw(
            '<section class="hs hs-cta pg-close"><div class="hs__inner"><div class="hs-card hs-cta__card">'
            '<div class="hs-cta__text"></div><div class="hs-cta__act"></div></div></div></section>') if not n.is_text)
        if sec.attrs.get('id'):
            new.attrs['id'] = sec.attrs['id']
        tbox = new.find(cls='hs-cta__text')
        abox = new.find(cls='hs-cta__act')
        for t in text + late:
            tbox.append(t)
        for a in grouped:
            abox.append(a)
        sec.replace_with(new)
        # a footnote the copy set right after the closing reads inside it, as its fine print
        if new.parent is not None:
            sibs = [c for c in new.parent.children if not c.is_text]
            for c in sibs[sibs.index(new) + 1:]:
                if c.tag == 'p' and 'footnote' in c.attrs.get('class', '') and not _protected(c):
                    c.remove()
                    c.attrs['class'] = 'pg-fine'
                    tbox.append(c)
        # the closing card spans the page: out of any narrow box it is the last thing in
        while new.parent is not None and new.parent is not main_el and new.parent.parent is not None:
            sibs = [c for c in new.parent.children if not c.is_text]
            if sibs[-1] is not new:
                break
            box = new.parent
            new.remove()
            gp = box.parent
            gp.children.insert(gp.children.index(box) + 1, new)
            new.parent = gp


# ---- labels: actions in sentence case ---------------------------------------------------------------------

def labels(main_el):
    _recolour_buttons(main_el)
    for a in main_el.find_all(lambda n: n.has_class('btn--glow')):
        if not _protected(a):
            a.remove_class('btn--glow')
    # the blog's section titles, as the app writes titles
    for h in main_el.find_all(lambda n: n.has_class('blog-section-title', 'stat-label', 'lt-card-body')):
        if not _protected(h):
            _sentence_text(h)
    for a in main_el.find_all(lambda n: n.has_class('btn')):
        if not _protected(a):
            _sentence_text(a)


# ---- long reads: an article page laid out like the guides (contents rail, one reading column) -------------

def _slug(t):
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')[:60]


CHEVRON = ('<svg class="pg-acc__chev" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" '
           'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>')


def read_layout(main_el, hero, sections, label='On this page'):
    """`hero` (a header with the h1) and `sections` (each led by an h2) become the guides' layout."""
    main_el.add_class('wpp-main')
    eyebrow = hero.find(cls='eyebrow')
    h1 = hero.find(tag='h1')
    new_hero = dom.Node('section', {'class': 'wpp-hero'})
    if eyebrow is not None:
        eyebrow.attrs['class'] = 'wpp-hero-label'
        new_hero.append(eyebrow)
    h1.add_class('wpp-hero-title')
    new_hero.append(h1)
    for rest in [c for c in hero.children if not c.is_text]:
        new_hero.append(rest)
    toc = []
    for sec in sections:
        h2 = sec.find(tag='h2')
        if h2 is None:
            continue
        if not h2.attrs.get('id'):
            h2.attrs['id'] = _slug(_txt(h2))
        toc.append('<li class="wpp-toc-item wpp-toc-item--h2"><a class="wpp-toc-link" href="#%s">%s</a></li>'
                   % (h2.attrs['id'], _txt(h2)))
        sec.add_class('pg-read-section')
    layout = next(n for n in dom.raw(
        '<div class="wpp-main-layout"><aside class="wpp-toc-sidebar" aria-label="%s"><span class="wpp-toc-label">%s</span>'
        '<ul class="wpp-toc-list">%s</ul></aside><article class="wpp-article"></article></div>'
        % (label, label, ''.join(toc))) if not n.is_text)
    art = layout.find(cls='wpp-article')
    anchor = hero.parent
    hero.replace_with(new_hero, layout)
    for sec in sections:
        art.append(sec)
    # the narrow container the copy wrapped it all in goes: the layout sets its own widths
    if anchor is not main_el and anchor.has_class('container'):
        anchor.unwrap()


# ---- legal pages: the copy's paragraphs and lists were flattened (sentences glued, lists run into one line) ----

LEGAL_PAGES = ('terms-and-conditions', 'privacy-policy')
# a glue point: sentence or list item ends and the next starts with no space between them
_GLUE_RE = re.compile(r'(?<=[)”’;:.,])(?=[A-Z])|‍')
_LOWER_GLUE_RE = re.compile(r'(?<=\s)([a-z/]+)([A-Z][a-z]+)(?=[\s,.:;])')
# a piece that starts one of these words opens a paragraph again after a list
_PARA_START = re.compile(r'^(We |This |The |If |It |Our |You |PLEASE|Some |Under |As |Personal data|In compliance)')
_MAIL_RE = re.compile(r'([\w.+-]+@shorterloop\.com)')


def _legal_pieces(text):
    text = _LOWER_GLUE_RE.sub(lambda m: m.group(1) + '‍' + m.group(2), ' ' + text)[1:]
    out = []
    for p in _GLUE_RE.split(text):
        p = p.strip()
        # "U.S." and "e.g." are not glue points: rejoin a piece cut after a lone capital
        if out and re.search(r'(^|[\s(])[A-Z]\.$', out[-1]):
            out[-1] += p
        elif p:
            out.append(p)
    return out


def _legal_html(text):
    import html as _h
    return _MAIL_RE.sub(r'<a class="pg-mail" href="mailto:\1">\1</a>', _h.escape(text, quote=False))


def legal_page(main_el, page):
    box = main_el.find(lambda n: n.tag == 'h1')
    frame = box.parent
    body = next((c for c in frame.children if not c.is_text and c.tag == 'div'), None)
    if body is None:
        return
    title = _txt(box).replace(' : ', ': ')
    updated, blocks, toc = '', [], []
    seen = set()
    for c in [c for c in body.children if not c.is_text]:
        t = _txt(c)
        if c.tag in ('h3', 'h4'):
            sid = _slug(t)
            while sid in seen:
                sid += '-2'
            seen.add(sid)
            lvl = 'h2' if c.tag == 'h3' else 'h3'
            blocks.append('<%s id="%s">%s</%s>' % (lvl, sid, _legal_html(t), lvl))
            toc.append('<li class="wpp-toc-item wpp-toc-item--%s"><a class="wpp-toc-link" href="#%s"><span>%s</span></a></li>'
                       % (lvl, sid, _legal_html(t)))
            continue
        if t.startswith('Last updated'):
            updated = t
            continue
        if t.lower() == 'terms and conditions':
            continue
        items = None
        for piece in _legal_pieces(t):
            if items is not None and _PARA_START.match(piece):
                blocks.append('<ul>%s</ul>' % ''.join('<li>%s</li>' % _legal_html(i) for i in items))
                items = None
            if items is not None:
                items.append(piece)
            else:
                cls = ' class="pg-legal-caps"' if piece.isupper() else ''
                blocks.append('<p%s>%s</p>' % (cls, _legal_html(piece)))
                if piece.endswith(':'):
                    items = []
        if items:
            blocks.append('<ul>%s</ul>' % ''.join('<li>%s</li>' % _legal_html(i) for i in items))
    cal = ('<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">'
           '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"/></svg>')
    meta = '<div class="wpp-hero-meta"><span class="wpp-meta-item">%s%s</span></div>' % (cal, updated) if updated else ''
    other = ('<a href="../privacy-policy/index.html">Privacy policy</a>' if page == 'terms-and-conditions'
             else '<a href="../terms-and-conditions/index.html">Terms and conditions</a>')
    new = dom.raw(
        '<section class="wpp-hero"><span class="wpp-hero-label">Legal</span><h1 class="wpp-hero-title">%s</h1>%s</section>'
        '<div class="wpp-main-layout"><aside class="wpp-toc-sidebar" aria-label="Contents"><span class="wpp-toc-label">Contents</span>'
        '<ul class="wpp-toc-list">%s</ul><div class="wpp-toc-divider"></div><p class="pg-legal-also">Also read: %s</p></aside>'
        '<article class="wpp-article pg-legal">%s</article></div>'
        % (_legal_html(title), meta, ''.join(toc), other, ''.join(blocks)))
    main_el.remove_class('container')
    main_el.add_class('wpp-main')
    frame.replace_with(*new)


def _accordion_rows(row):
    """'<span label>text<br>more' -> a label and the text in paragraphs."""
    label = row.find(lambda n: n.tag == 'span' and 'label' in n.attrs.get('class', ''))
    lab = _txt(label) if label is not None else ''
    if label is not None:
        label.remove()
    parts, cur = [], []
    for c in list(row.children):
        if (not c.is_text) and c.tag == 'br':
            parts.append(cur)
            cur = []
        else:
            cur.append(c)
    parts.append(cur)
    body = ''.join('<p>%s</p>' % ''.join(n.html() if not n.is_text else n.text for n in p).strip()
                   for p in parts if ''.join(_txt(n) if not n.is_text else n.text for n in p).strip())
    return '<div class="pg-acc__row"><p class="pg-acc__label">%s</p><div class="pg-acc__text">%s</div></div>' % (lab, body)


def product_management(main_el):
    hero = main_el.find(cls='pmp-hero')
    secs = main_el.find_all(cls='pmp-section')
    if hero is None or not secs:
        return
    # the six decisions: one expandable card each (the app's expansion panel); the first starts open
    for i, li in enumerate(main_el.find_all(cls='pmp-decision')):
        num = _txt(li.find(cls='pmp-decision__num'))
        title = li.find(cls='pmp-decision__title')
        summary = li.find(cls='pmp-decision__summary')
        rows = ''.join(_accordion_rows(r) for r in li.find_all(cls='pmp-decision__row'))
        new = next(n for n in dom.raw(
            '<li class="pg-acc"><details class="pg-acc__item"%s><summary class="pg-acc__head">'
            '<span class="pg-acc__num" aria-hidden="true">%s</span><span class="pg-acc__lead"><h3 class="pg-acc__title">%s</h3>'
            '<span class="pg-acc__summary">%s</span></span>%s</summary><div class="pg-acc__body">%s</div></details></li>'
            % (' open' if i == 0 else '', num, title.inner_html(), summary.inner_html() if summary is not None else '',
               CHEVRON, rows)) if not n.is_text)
        li.replace_with(new)
    # the copy's own list styles go with their classes: the lists take the app's cards
    for old_cls, new_cls in (('pmp-artifacts', 'pg-terms'), ('pmp-decisions', 'pg-acc-list'),
                             ('pmp-questions', 'pg-steps'), ('link-list', 'pg-links')):
        for lst in main_el.find_all(cls=old_cls):
            lst.attrs['class'] = new_cls
            for li in lst.children:
                if not li.is_text and li.tag == 'li' and not li.has_class('pg-acc'):
                    li.attrs.pop('class', None)
    read_layout(main_el, hero, secs)



# ---- pricing: the plan beside the promise, then what is included, the questions, the add-ons ---------------

CHECK = ('<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" '
         'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>')
TRIAL_PLANS = {'annual': 'oneplan-USD-Yearly', 'monthly': 'oneplan-USD-Monthly'}


def _inner(n):
    return n.inner_html().strip() if n is not None else ''


def _paras(box):
    """The non-empty paragraphs of a rich-text box, as HTML."""
    return [p.html() for p in box.find_all(tag='p') if _txt(p) or p.find(tag='img') is not None] if box is not None else []


def pricing_page(main_el):
    hero = main_el.find(cls='pricing-hero')
    card = main_el.find(cls='pricing-card')
    if hero is None or card is None:
        return
    eyebrow, h1, lede = hero.find(cls='eyebrow'), hero.find(tag='h1'), hero.find(cls='lead')
    # the two prices, from the copy's switch: each a radio that points the trial at its plan
    plans = []
    for st in card.find_all(lambda n: 'data-w2-state' in n.attrs):
        on = st.find(lambda n: n.tag == 'button' and n.has_class('on'))
        save = st.find(cls='pricing-save')
        saving = _txt(save) if save is not None and 'hidden' not in save.attrs.get('style', '') else ''
        name = _txt(on)
        key = TRIAL_PLANS.get(name.lower(), TRIAL_PLANS['annual'])
        plans.append('<label class="hs-plan"><input class="hs-plan__radio" type="radio" name="pg-plan" value="%s"%s>'
                     '<span class="hs-plan__name"><b>%s</b>%s</span><span class="hs-plan__price"><span class="hs-plan__cur">$</span>%s</span>'
                     '<span class="hs-plan__per">%s</span></label>'
                     % (key, ' checked' if key == TRIAL_PLANS['annual'] else '', name,
                        '<span class="hs-tag hs-tag--ok">%s</span>' % saving if saving else '',
                        _txt(st.find(cls='pricing-figure')), _txt(st.find(cls='pricing-per'))))
    plan_label = _txt(card.find(cls='pricing-plan'))
    cta = card.find(cls='pricing-cta')
    for a in cta.find_all(tag='a'):
        if a.attrs.get('href', '').rstrip('/').endswith('/register'):
            a.attrs['href'] += '?startTrialFor=' + TRIAL_PLANS['annual']
            a.attrs['data-trial'] = None
    note = _txt(card.find(cls='pricing-note'))
    checks = ''.join('<li>%s%s</li>' % (CHECK, x.strip()[:1].upper() + x.strip()[1:]) for x in note.split('·') if x.strip())

    # why per product
    reveal = main_el.find(cls='pricing-reveal')
    why_h = _inner(reveal.find(tag='h2'))
    why_paras = reveal.find(cls='rich-prose')
    key_line = why_paras.find(cls='text-ember')
    key_html = _inner(key_line)
    if key_line is not None:
        key_line.parent.remove()
    why_body = ''.join(_paras(why_paras))

    # what is included
    inc = main_el.find(cls='pricing-included')
    rule = inc.find(cls='pricing-rule-block')
    rule_eye, rule_h = _txt(rule.find(cls='eyebrow')), _inner(rule.find(tag='h2'))
    rule_lede = ''.join(_paras(rule.find(cls='rich-prose')))
    items = []
    for row in inc.find_all(cls='pricing-ti'):
        items.append('<li class="pg-inc__item%s"><span class="pg-inc__check">%s</span><span><b>%s</b><span>%s</span></span></li>'
                     % (' pg-inc__item--key' if row.has_class('climax') else '', CHECK,
                        _txt(row.find(cls='pricing-ti-name')), _inner(row.find(cls='pricing-ti-say'))))
    tail = inc.find(cls='pricing-inc-tail')
    tail_ps = [p for p in tail.find_all(tag='p') if _txt(p)]
    tail_first = tail_ps[0].inner_html() if tail_ps else ''
    switch_q = _txt(tail_ps[1]) if len(tail_ps) > 1 else ''
    switch_a = tail_ps[2].inner_html() if len(tail_ps) > 2 else ''
    compare = tail_ps[3].find(tag='a') if len(tail_ps) > 3 else None

    # the three long answers: a vertical tab row (the app's side tabs) and one answer at a time
    explain = main_el.find(cls='pricing-explain')
    qa = [(_txt(r.find(cls='pricing-ex-q')), ''.join(_paras(r.find(cls='pricing-ex-a'))))
          for r in explain.find_all(cls='pricing-ex-row')]
    tabs = ''.join('<button type="button" role="tab" class="pg-vtabs__tab" id="pg-q-tab-%d" aria-controls="pg-q-panel-%d" '
                   'aria-selected="%s" data-vtab>%s</button>' % (i, i, 'true' if i == 0 else 'false', q) for i, (q, _) in enumerate(qa))
    panels = ''.join('<div class="pg-vtabs__panel" role="tabpanel" id="pg-q-panel-%d" aria-labelledby="pg-q-tab-%d" tabindex="0" data-vpanel>'
                     '<h3>%s</h3><div class="pg-vtabs__body">%s</div></div>' % (i, i, q, a) for i, (q, a) in enumerate(qa))

    # the add-ons
    ent = main_el.find(cls='pricing-ent')
    ent_eye, ent_h = _txt(ent.find(cls='eyebrow')), _inner(ent.find(tag='h2'))
    ent_body = ''.join(_paras(ent.find(cls='pricing-ent__body')))
    def addon_text(a):
        t = _txt(a.find(tag='p')).replace(_txt(a.find(tag='strong')), '', 1).strip().lstrip('-\u2013 ').strip()
        return t[:1].upper() + t[1:]
    addons = ''.join('<li><b>%s</b><span>%s</span></li>' % (_txt(a.find(tag='strong')), addon_text(a))
                     for a in ent.find_all(cls='pricing-ent__addon'))
    rail = ent.find(cls='pricing-ent__rail')
    price_from = _txt(rail.find(cls='pricing-ent__price-label'))
    price_line = _txt(rail.find(cls='pricing-ent-price')).replace('*', '').strip()
    m = re.match(r'(\$[\d,]+)\s*(.*)', price_line)
    ent_fig, ent_per = (m.group(1), m.group(2)) if m else (price_line, '')
    ent_note = _txt(rail.find(cls='pricing-ent__price-note'))
    ent_cta = rail.find(cls='pricing-ent__cta')
    ent_cta.children[:] = dom.raw('Talk to us')
    ent_commit = _txt(rail.find(cls='pricing-ent__commitment'))

    # the straight answers
    fine = main_el.find(cls='pricing-fine')
    fine_eye, fine_h = _txt(fine.find(cls='eyebrow')), _inner(fine.find(tag='h2'))
    faq = ''.join('<div class="pg-faq__item"><h3>%s</h3>%s</div>' % (_txt(f.find(cls='pricing-faq-q')), ''.join(_paras(f.find(cls='pricing-faq-a'))))
                  for f in fine.find_all(cls='pricing-faq-item'))

    def head(eye, title, lede='', aside=''):
        return ('<header class="hs__head"><div class="hs__head-text">%s<h2 class="hs__title">%s</h2>%s</div>%s</header>'
                % ('<p class="hs__eyebrow">%s</p>' % eye if eye else '', title, '<p class="hs__lede">%s</p>' % lede if lede else '',
                   '<div class="hs__head-aside">%s</div>' % aside if aside else ''))

    html = (
        '<section class="pg-pricing-top"><div class="hs__inner pg-pricing-top__grid">'
        '<div class="pg-pricing-top__text"><p class="hs__eyebrow">%(eye)s</p><h1>%(h1)s</h1><p class="pg-pricing-top__lede">%(lede)s</p>'
        '<ul class="pg-checks">%(checks)s</ul></div>'
        '<div class="hs-card pg-plan"><div class="pg-plan__head"><p class="pg-plan__title">One product plan</p>'
        '<p class="pg-plan__sub">%(plan_label)s</p></div>'
        '<div class="hs-plans" role="radiogroup" aria-label="Billing period">%(plans)s</div>'
        '<i data-part="cta"></i>'
        '<p class="pg-plan__note">Every capability, unlimited people and 50,000 AI credits a month in every product.</p></div>'
        '</div></section>'
        '<section class="hs pg-why"><div class="hs__inner pg-why__grid">'
        '<div>%(why_head)s</div><div class="pg-why__body">%(why_body)s</div></div></section>'
        '<section class="hs pg-inc"><div class="hs__inner">%(inc_head)s<ul class="pg-inc__grid">%(items)s</ul>'
        '<p class="pg-inc__tail">%(tail_first)s</p>'
        '<div class="hs-card pg-switch"><div><p class="pg-switch__q">%(switch_q)s</p><p class="pg-switch__a">%(switch_a)s</p></div>'
        '<i data-part="compare"></i></div></div></section>'
        '<section class="hs pg-qa"><div class="hs__inner">%(qa_head)s'
        '<div class="hs-card pg-vtabs" data-vtabs><div class="pg-vtabs__list" role="tablist" aria-orientation="vertical" '
        'aria-label="Questions about products">%(tabs)s</div><div class="pg-vtabs__panels">%(panels)s</div></div></div></section>'
        '<section class="hs pg-addons"><div class="hs__inner"><div class="hs-card pg-addons__card">'
        '<div class="pg-addons__main">%(ent_head)s<div class="pg-addons__body">%(ent_body)s</div><ul class="pg-addons__list">%(addons)s</ul></div>'
        '<aside class="pg-addons__rail" aria-label="Add-on pricing"><p class="hs__eyebrow">%(price_from)s</p>'
        '<p class="pg-addons__price"><b>%(ent_fig)s</b><span>%(ent_per)s</span></p><p class="pg-addons__note">%(ent_note)s</p>'
        '<i data-part="ent_cta"></i><p class="pg-addons__commit">%(ent_commit)s</p></aside></div></div></section>'
        '<section class="hs pg-faq"><div class="hs__inner">%(faq_head)s<div class="pg-faq__grid">%(faq)s</div></div></section>'
    ) % dict(eye=_txt(eyebrow), h1=h1.inner_html(), lede=_txt(lede), checks=checks, plan_label=plan_label,
             plans=''.join(plans), why_head=head('Why per product', why_h, key_html), why_body=why_body,
             inc_head=head(rule_eye[:1] + rule_eye[1:].lower(), rule_h, re.sub(r'</?p[^>]*>', '', rule_lede)),
             items=''.join(items), tail_first=tail_first, switch_q=switch_q, switch_a=switch_a,
             qa_head=head('How it works', 'What a product is, and why we price by it'), tabs=tabs, panels=panels,
             ent_head=head(ent_eye, ent_h), ent_body=ent_body, addons=addons, price_from=price_from,
             ent_fig=ent_fig, ent_per=ent_per, ent_note=ent_note, ent_commit=ent_commit,
             faq_head=head(fine_eye, fine_h), faq=faq)
    new = dom.raw(html)
    first = hero
    nodes = [n for n in new if not n.is_text]
    if compare is not None:
        compare.add_class('btn')
        compare.add_class('btn--secondary')
        compare.attrs['class'] = 'btn btn--secondary'
        compare.children[:] = dom.raw('See how we compare')
    for n in nodes:
        for name, moved in (('cta', cta), ('compare', compare), ('ent_cta', ent_cta)):
            slot = n.find(lambda x, nm=name: x.attrs.get('data-part') == nm)
            if slot is not None:
                if moved is None:
                    slot.remove()
                else:
                    moved.remove()
                    slot.replace_with(moved)
    first.replace_with(*nodes)
    for sec in (card.closest(lambda x: x.tag == 'section'), reveal, inc, explain, ent.closest(lambda x: x.tag == 'section'), fine):
        if sec is not None and sec.parent is not None:
            sec.remove()


# ---- booking confirmation: the note as a letter, the call as three steps, the reviewer as a person card -------

FOUNDER_IMG = 'assets/media/3ed77bf40b96272a78906b130095b70c61d3c30f-200x200-w96-569acd8a.avif'


def booking_confirmation(main_el, page):
    up = '../' * len([x for x in page.strip('/').split('/') if x])
    # the note: one letter card in a reading column
    for rt in main_el.find_all(cls='lb-richtext'):
        if 'See you soon' in rt.text_content():
            for p in rt.find_all(tag='p'):
                if not _txt(p):
                    p.remove()
            rt.add_class('pg-letter')
    # each section: its head on the left, its content on the right (the app's settings-page split)
    for sec in main_el.find_all(tag='section'):
        split_section(sec)
    hero = main_el.find(cls='page-hero')
    if hero is not None and hero.find(cls='page-hero__visual') is not None:
        hero.add_class('pg-hero-split')
    # how it works: '01. Title' subheads become numbered steps; what follows a subhead is its body
    for rt in main_el.find_all(cls='lb-richtext'):
        heads_ = [p for p in rt.children if not p.is_text and p.has_class('rt-subhead')]
        if len(heads_) < 2 or not all(re.match(r'\s*\d+\.', _txt(h)) for h in heads_):
            continue
        items, cur = [], None
        for c in list(rt.children):
            if c.is_text:
                continue
            if c.has_class('rt-subhead'):
                cur = [re.sub(r'^\s*\d+\.\s*', '', _txt(c)), []]
                items.append(cur)
            elif cur is not None:
                cur[1].append(c.html())
        ol = '<ol class="pg-steps pg-steps--titled">%s</ol>' % ''.join(
            '<li><div class="pg-steps__body"><h3 class="pg-steps__title">%s</h3>%s</div></li>' % (t, ''.join(b)) for t, b in items)
        rt.replace_with(*dom.raw(ol))
    # the three promises under the steps: ticked words in a row, not three empty boxes
    for box in main_el.find_all(cls='lb-cards--compact-boxes'):
        names = [_txt(t) for t in box.find_all(cls='lb-card__title')]
        if names and all(len(box_c.find_all(tag='p')) == 0 for box_c in box.find_all(cls='lb-card')):
            box.replace_with(*dom.raw('<ul class="pg-checks pg-checks--card">%s</ul>' % ''.join(
                '<li>%s%s</li>' % (CHECK, n) for n in names)))
    # who reviews: a person card with the photo, the name, the years and the companies as tags
    for sec in main_el.find_all(tag='section'):
        h2 = sec.find(tag='h2')
        if h2 is None or 'reviewing your bets' not in _txt(h2):
            continue
        lead = sec.find(cls='lead')
        ps = [_txt(p) for p in lead.find_all(tag='p')] if lead is not None else []
        ps = [x for x in ps if x]
        if len(ps) < 4:
            continue
        name, role = (ps[0].split(',', 1) + [''])[:2]
        companies = [c.strip() for c in ps[3].split('·') if c.strip()]
        card = ('<div class="hs-card pg-person"><img class="pg-person__photo" src="%s%s" alt="" width="64" height="64" loading="lazy" decoding="async">'
                '<div class="pg-person__text"><p class="pg-person__name">%s</p><p class="pg-person__role">%s · %s</p>'
                '<p class="pg-person__label">%s</p><ul class="pg-person__tags">%s</ul></div></div>') % (
            up, FOUNDER_IMG, name.strip(), role.strip(), ps[1], ps[2], ''.join('<li class="hs-tag">%s</li>' % c for c in companies))
        lead.remove()
        slot = sec.find(cls='lb-slot')
        if slot is not None:
            slot.replace_with(*dom.raw(card))


DEMO_STEPS = (
    ('You bring your bets and pick one source',
     'Walk us through the 5 to 10 bets you’re weighing, then connect one place your customer feedback already lives: '
     'interviews, call notes or support tickets. Access is read-only and you can disconnect anytime.'),
    ('Shorter Loop tests every bet, live',
     'It reads your customer data and checks the reasoning behind each bet: not how often a topic comes up, '
     'but whether your customers back up the reason you think it will work.'),
    ('You see your ranking before the call ends',
     'Your bets ranked by how well your own evidence backs each one, the quotes and tickets behind every verdict, '
     'and the customer problems your roadmap is missing.'),
)


def demo_page(main_el, page):
    """The booking card alone on a wide band: beside it, what the call is and who you meet (words from the
    booking confirmation, so the two pages promise the same call)."""
    up = '../' * len([x for x in page.strip('/').split('/') if x])
    sched = main_el.find(cls='lb-zoom-scheduler')
    if sched is None:
        return
    stacked = sched.closest(lambda n: n.has_class('lb-stacked'))
    steps = ''.join('<li><div class="pg-steps__body"><h3 class="pg-steps__title">%s</h3><p>%s</p></div></li>' % s
                    for s in DEMO_STEPS)
    checks = ''.join('<li>%s%s</li>' % (CHECK, n) for n in
                     ('Completely free', 'Results live on the call', 'Your data stays in your private workspace'))
    new = dom.raw(
        '<div class="pg-demo"><div class="pg-demo__main"><p class="eyebrow">30 minutes, on your own data</p>'
        '<h2>What happens on the call</h2><ol class="pg-steps pg-steps--titled">%s</ol>'
        '<ul class="pg-checks pg-checks--card">%s</ul></div>'
        '<aside class="pg-demo__side" aria-label="Book the call"><div class="pg-demo__book"></div>'
        '<div class="hs-card pg-person pg-person--compact"><img class="pg-person__photo" src="%s%s" alt="" width="48" height="48" '
        'loading="lazy" decoding="async"><div class="pg-person__text"><p class="pg-person__label">You’ll meet</p>'
        '<p class="pg-person__name">Kinshuk Kale</p><p class="pg-person__role">Founder · 26 years helping product teams decide what to build</p>'
        '</div></div><p class="pg-demo__alt">Rather explore on your own? '
        '<a href="https://app.shorterloop.com/register" data-cta="demo-alt">Start a free trial</a></p></aside></div>'
        % (steps, checks, up, FOUNDER_IMG))
    holder = next(n for n in new if not n.is_text)
    sched.attrs.pop('style', None)
    holder.find(cls='pg-demo__book').append(sched)
    (stacked or sched).replace_with(*new)


# ---- capabilities: the six habits as side tabs (one capability at a time), not six long rows --------------

def capabilities_index(main_el):
    lst = main_el.find(cls='caps-story-list')
    if lst is None:
        return
    stories = lst.find_all(cls='caps-story')
    tabs, panels = [], []
    for i, st in enumerate(stories):
        sid = st.attrs.get('id') or 'cap-%d' % i
        kick = st.find(cls='caps-story-kicker')
        num = _txt(kick.find(tag='span')) if kick is not None else '%02d' % (i + 1)
        name = _txt(kick.find(tag='b')) if kick is not None else ''
        if kick is not None:
            kick.remove()
        main = st.find(cls='caps-story-main')
        habit = st.find(cls='caps-habit-card')
        integ = st.find(cls='caps-integrity-card')
        if habit is not None:
            eb = habit.find(cls='eyebrow')
            if eb is not None:
                eb.children = []
                eb.append(dom.Node(None, text='The habit it builds in'))
        if integ is not None:
            b = integ.find(tag='b')
            if b is not None:
                b.children = []
                b.append(dom.Node(None, text='Integrity it protects'))
        tabs.append('<button type="button" role="tab" class="pg-vtabs__tab" id="%s-tab" aria-controls="%s" aria-selected="%s" data-vtab>'
                    '<span class="pg-vtabs__num">%s</span>%s</button>' % (sid, sid, 'true' if i == 0 else 'false', num, name))
        panels.append('<div class="pg-vtabs__panel pg-cap" role="tabpanel" id="%s" aria-labelledby="%s-tab" tabindex="0" data-vpanel>'
                      '<div class="pg-cap__main">%s</div><div class="pg-cap__habit">%s%s</div></div>'
                      % (sid, sid, main.inner_html() if main is not None else '', habit.html() if habit is not None else '',
                         integ.html() if integ is not None else ''))
    lst.replace_with(*dom.raw(
        '<div class="hs-card pg-vtabs pg-vtabs--caps" data-vtabs><div class="pg-vtabs__list" role="tablist" aria-orientation="vertical" '
        'aria-label="Capabilities">%s</div><div class="pg-vtabs__panels">%s</div></div>' % (''.join(tabs), ''.join(panels))))


# ---- walkthroughs: a run of 'STEP 01…' sections becomes one card, the steps on the left, one at a time ------

STEP_RE = re.compile(r'^\s*step\s*(\d+)\s*$', re.I)


def _step_of(sec):
    if sec.is_text or sec.tag != 'section' or _protected(sec):
        return None
    eb = sec.find(cls='eyebrow')
    if eb is None or not STEP_RE.match(_txt(eb)):
        return None
    h = sec.find(tag='h2')
    return (eb, h) if h is not None else None


def _is_cs_step(c):
    return (not c.is_text) and c.tag == 'section' and c.has_class('cs-section') and not _protected(c) \
        and c.find(cls='cs-rail__headline') is not None


def _walk_item(sec, i, total):
    """(eyebrow node, heading node, number, the line above the panel's title)"""
    st = _step_of(sec)
    if st:
        eb, h = st
        return eb, h, STEP_RE.match(_txt(eb)).group(1), 'Step %d of %d' % (i + 1, total)
    eb, h = sec.find(cls='cs-rail__eyebrow'), sec.find(cls='cs-rail__headline')
    return eb, h, '%02d' % (i + 1), (_txt(eb) if eb is not None else 'Step %d of %d' % (i + 1, total))


def walkthroughs(main_el, page):
    n_walk = 0
    for parent in [main_el] + main_el.find_all(cls='capability-story'):
        # a section with no heading right after a step (its screenshot, set apart) belongs to that step
        prev = None
        for c in [c for c in parent.children if not c.is_text]:
            if prev is not None and c.tag == 'section' and not _protected(c) and c.find(tag='h2') is None \
                    and c.find(cls='section-header') is None and c.find(cls='eyebrow') is None:
                for k in [k for k in c.children if not k.is_text]:
                    k.remove()
                    prev.append(k)
                c.remove()
                continue
            prev = c if _step_of(c) else None
        runs = []
        for test in (lambda c: bool(_step_of(c)), _is_cs_step):
            cur = []
            for c in [c for c in parent.children if not c.is_text] + [None]:
                if c is not None and test(c):
                    cur.append(c)
                else:
                    if len(cur) >= 3:
                        runs.append(cur)
                    cur = []
        for run in runs:
            key = 'walk%d' % n_walk
            n_walk += 1
            ids = [sec.attrs.get('id') or '%s-%d' % (key, i + 1) for i, sec in enumerate(run)]
            items = [_walk_item(sec, i, len(run)) for i, sec in enumerate(run)]
            names = [_txt(it[1]) for it in items]
            tabs, panels = [], []
            for i, sec in enumerate(run):
                eb, h, num, line = items[i]
                title = h.inner_html()
                if eb is not None:
                    eb.remove()
                h.remove()
                pid = ids[i]
                body = ''.join(c.html() for c in sec.children if not c.is_text)
                nxt = ''
                if i + 1 < len(run):
                    nxt = ('<div class="pg-walk__foot"><button type="button" class="btn btn--secondary btn--sm" data-vnext '
                           'aria-controls="%s">Next: %s <span aria-hidden="true">→</span></button></div>') % (ids[i + 1], names[i + 1])
                tabs.append('<button type="button" role="tab" class="pg-vtabs__tab pg-walk__tab" id="%s-tab" aria-controls="%s" '
                            'aria-selected="%s" data-vtab><span class="pg-walk__num">%s</span><span class="pg-walk__name">%s</span></button>'
                            % (pid, pid, 'true' if i == 0 else 'false', num, names[i]))
                panels.append('<div class="pg-vtabs__panel pg-walk__panel" role="tabpanel" id="%s" aria-labelledby="%s-tab" tabindex="0" data-vpanel>'
                              '<p class="pg-walk__step">%s</p><h3 class="pg-walk__title">%s</h3>%s%s</div>'
                              % (pid, pid, line, title, body, nxt))
            new = next(n for n in dom.raw(
                '<section class="section pg-walk-section%s"><div class="container"><div class="hs-card pg-vtabs pg-walk" data-vtabs>'
                '<div class="pg-vtabs__list" role="tablist" aria-orientation="vertical" aria-label="Steps">%s</div>'
                '<div class="pg-vtabs__panels">%s</div></div></div></section>'
                % ('' if parent is main_el else ' pg-band', ''.join(tabs), ''.join(panels))) if not n.is_text)
            run[0].replace_with(new)
            for sec in run[1:]:
                sec.remove()


# ---- text-only sections in a row: one card, a cell each, read side by side --------------------------------

def _text_only(sec):
    if sec.is_text or sec.tag != 'section' or _protected(sec):
        return None
    h = sec.find(cls='section-header')
    if h is None or sec.find(tag='img') is not None or sec.find(cls='btn') is not None:
        return None
    return h if len(_txt(sec).strip()) - len(_txt(h).strip()) < 5 else None


def text_runs(main_el):
    kids = [c for c in main_el.children if not c.is_text]
    runs, cur = [], []
    for c in kids + [None]:
        if c is not None and _text_only(c) is not None:
            cur.append(c)
        else:
            if 2 <= len(cur) <= 4:
                runs.append(cur)
            cur = []
    for run in runs:
        cells = []
        for sec in run:
            h = _text_only(sec)
            parts = []
            for c in h.find_all(lambda n: n.tag in ('p', 'h2')):
                if c.tag == 'h2':
                    parts.append('<h3 class="pg-trio__title">%s</h3>' % c.inner_html())
                elif c.has_class('eyebrow'):
                    parts.append('<p class="pg-trio__eyebrow">%s</p>' % c.inner_html())
                elif _txt(c):
                    parts.append('<p>%s</p>' % c.inner_html())
            cells.append('<article class="pg-trio__cell"%s>%s</article>' % (
                ' id="%s"' % sec.attrs['id'] if sec.attrs.get('id') else '', ''.join(parts)))
        new = next(n for n in dom.raw('<section class="section"><div class="container"><div class="pg-trio pg-trio--%d">%s</div></div></section>'
                                      % (len(run), ''.join(cells))) if not n.is_text)
        run[0].replace_with(new)
        for sec in run[1:]:
            sec.remove()


# ---- evidence chips say what the app says (claim-state.ts), never the stored value ------------------------

CLAIM_STATE_LABELS = {'corroborated': 'Backed by evidence', 'contradicted': 'Evidence disagrees', 'claimed': 'Evidence inconclusive',
                      'unsupported': 'No evidence found', 'not checked': 'Not checked yet'}


def chips(main_el):
    for c in main_el.find_all(cls='lb-evidence-chip'):
        word = _txt(c).strip().lower()
        if word in CLAIM_STATE_LABELS and not _protected(c):
            c.children = []
            c.append(dom.Node(None, text=CLAIM_STATE_LABELS[word]))


def split_section(sec):
    """A section's head on the left, its content on the right (the app's settings-page split)."""
    conts = [c for c in sec.children if not c.is_text and c.has_class('container')]
    if len(conts) == 2 and conts[0].find(cls='section-header') is not None:
        src = list(conts[1].children)
        conts[1].remove()
    elif len(conts) == 1:
        kids = [c for c in conts[0].children if not c.is_text]
        if len(kids) < 2 or not kids[0].has_class('section-header'):
            return False
        src = kids[1:]
    else:
        return False
    body = dom.Node('div', {'class': 'pg-split__body'})
    for c in src:
        c.remove()
        body.append(c)
    conts[0].add_class('pg-split')
    conts[0].remove_class('container--narrow')
    conts[0].append(body)
    return True


def form_splits(main_el):
    """A section that asks for a form: the head beside the form, the form on a card."""
    for sec in main_el.find_all(tag='section'):
        form = sec.find(lambda n: n.tag == 'form' and 'data-w2-form' in n.attrs)
        if form is None or sec.find(cls='hs-cta') is not None or sec.has_class('hs-cta') or sec.find(cls='section-header') is None:
            continue
        if split_section(sec):
            sec.add_class('pg-form-split')


# ---- headings in sentence case (the app's rule), names, products and acronyms kept --------------------------

# Product and tool names that are Title Case on purpose
NAMES = ('Shorter Loop', 'Jira Product Discovery', 'Microsoft Teams', 'Forecast Wiz', 'Strategy Prompts', 'Lean Retro',
         'Contradiction Detector', 'Career OS', 'OST App', 'Product Integrity System', 'Google Docs', 'Azure DevOps',
         'Business Model Canvas', 'Discovery Debt', 'Evidence Stack', 'Org Roadmap')
HEADING_SKIP = ('blog', 'about-us', 'security')


def _title_case(text):
    words = [w for w in re.split(r'[\s\-/]+', text) if re.sub(r'\W', '', w)]
    small = {'with', 'from', 'into', 'onto', 'over', 'than', 'that', 'upon', 'about', 'your'}
    long_words = [w for w in words if len(re.sub(r'\W', '', w)) > 3 and re.sub(r'\W', '', w) not in small]
    return len(words) >= 2 and long_words and all(w[:1].isupper() or not w[:1].isalpha() for w in long_words)


def heading_case(el):
    text = ''.join(n.text for n in el.iter() if n.is_text)
    if not _title_case(re.sub('|'.join(re.escape(n) for n in NAMES), 'Name', text)):
        return
    keep = set()
    for n in NAMES:
        for m in re.finditer(re.escape(n), text):
            keep.update(range(m.start(), m.end()))
    pos, start = 0, True  # start: the next word opens a sentence (first word, after . : ? !)
    for node in el.iter():
        if not node.is_text:
            continue
        out = []
        for tok in re.split(r'(\s+)', node.text):
            if not tok or tok.isspace():
                out.append(tok)
                pos += len(tok)
                continue
            bare = re.sub(r'[^\w!]', '', tok)
            parts = tok.split('-')
            new_parts = []
            for k, part in enumerate(parts):
                b = re.sub(r'[^\w]', '', part)
                protect = (pos in keep or b.lower() in PROPER - {'teams', 'make', 'loop', 'shorter', 'linear', 'notion'}
                           or (len(b) > 1 and sum(ch.isupper() for ch in b) > 1) or re.search(r'\d', b))
                lead = re.match(r'^\W*', part).group(0)
                if (start and k == 0) or protect or not part[len(lead):len(lead) + 1].isupper():
                    new_parts.append(part)
                else:
                    new_parts.append(lead + part[len(lead)].lower() + part[len(lead) + 1:])
            out.append('-'.join(new_parts))
            pos += len(tok)
            start = bool(re.search(r'[.:?!]$', tok))
        node.text = ''.join(out)


def headings(main_el, page):
    if page.strip('/').split('/')[0] in HEADING_SKIP:
        return
    for h in main_el.find_all(lambda n: n.tag in ('h1', 'h2', 'h3', 'h4') or n.has_class('wpp-toc-link')):
        if not _protected(h) and h.find(lambda n: n.tag in ('a', 'img')) is None:
            heading_case(h)


# ---- one paragraph per thought: a long paragraph the copy broke with <br> becomes paragraphs -------------

def _br_pieces(p):
    pieces, cur = [], []
    for c in list(p.children):
        if (not c.is_text) and c.tag == 'br':
            pieces.append(cur)
            cur = []
        else:
            cur.append(c)
    pieces.append(cur)
    return pieces


def paragraphs(main_el):
    for p in main_el.find_all(tag='p'):
        if _protected(p) or p.closest(lambda n: n.tag in ('table', 'blockquote', 'figure', 'address')) is not None:
            continue
        if not any((not c.is_text) and c.tag == 'br' for c in p.children) or len(_txt(p)) < 280:
            continue
        pieces = _br_pieces(p)
        texts = [''.join(n.text if n.is_text else n.text_content() for n in pc).strip() for pc in pieces]
        if len(pieces) < 2 or any(len(t) < 40 for t in texts):
            continue
        cls = p.attrs.get('class')
        new = []
        for pc in pieces:
            q = dom.Node('p', {'class': cls} if cls else {})
            for n in pc:
                n.remove()
                q.append(n)
            new.append(q)
        p.replace_with(*new)


def org_chart(main_el):
    """The org-chart essay reads like the guides: contents on the left, the article beside it."""
    hero = main_el.find(cls='org-hero')
    secs = [x for x in main_el.find_all(cls='org-section') if not x.has_class(*CLOSING)]
    if hero is None or not secs:
        return
    further = main_el.find(cls='org-further')
    read_layout(main_el, hero, secs)
    if further is not None:
        lst = further.find(cls='link-list')
        if lst is not None:
            lst.attrs['class'] = 'pg-links'
            for li in lst.children:
                if not li.is_text:
                    li.attrs.pop('class', None)
        further.remove()
        further.insert(0, dom.raw('<h2 class="headline-md">Further reading</h2>')[0])
        main_el.find(cls='wpp-article').append(further)


def resources_page(main_el):
    """The library: the featured row repeated the list below it word for word; the list stays, with its filters."""
    feat = main_el.find(cls='res-featured')
    grid = main_el.find(cls='res-grid-section')
    if feat is not None and grid is not None:
        listed = {a.attrs.get('href') for a in grid.find_all(tag='a')}
        if all(a.attrs.get('href') in listed for a in feat.find_all(cls='res-card')):
            feat.remove()
    badge = main_el.find(cls='res-hero__badge')
    if badge is not None:
        badge.replace_with(*dom.raw('<p class="eyebrow">%s</p>' % sentence_case(_txt(badge))))
    for lab in main_el.find_all(cls='res-hero__stat-label'):
        _sentence_text(lab)
    # counts of two and one say the library is small: the rest of what there is to read and use, linked
    stats = main_el.find(cls='res-hero__stats')
    if stats is not None:
        stats.remove()
    groups = [
        ('From the blog', [
            ('blog/your-roadmap-isn-t-failing-because-of-prioritization-it-s-a-structural-problem/index.html', 'Why product roadmaps fail', 'Three structural disconnects, not prioritization.'),
            ('blog/your-business-model-canvas-is-outdated-here-s-how-to-fix-that/index.html', 'Your business model canvas is outdated', 'Keep the canvas as a discovery tool, not a file.'),
            ('blog/product-strategy-framework-for-teams-who-want-to-build-with-confidence/index.html', 'A product strategy framework', 'Objectives, opportunities, solutions and experiments, connected.')]),
        ('Product integrity', [
            ('product-integrity/index.html', 'What product integrity is', 'Keeping the reasoning behind product work connected.'),
            ('product-integrity-architecture/index.html', 'The architecture behind it', 'How strategy, discovery and delivery connect.'),
            ('product-integrity-high-performing-organizations/index.html', 'In strong product organizations', 'The practices they already have.'),
            ('product-decision-failure-modes/index.html', 'Product decision failure modes', 'Recurring ways decisions go wrong, and how to check.'),
            ('org-chart/index.html', 'How structure shapes decisions', 'Six organizational conditions, with checks.')]),
        ('Free tools', [
            ('labs/strategy-prompts/index.html', 'Strategy prompts', 'Run a better strategy session in real time.'),
            ('labs/forecast-wiz/index.html', 'Forecast simulator', 'Give every input a range and run 10,000 simulations.'),
            ('break-even/index.html', 'Break-even calculator', 'Per seat against one price per product.'),
            ('shorter-loop-return-on-investment/index.html', 'Return on investment', 'What a faster answer to “did it work?” is worth.')]),
        ('Comparisons', [
            ('compare/index.html', 'How tools compare', 'Productboard, Aha!, Jira Product Discovery and more.'),
            ('claude-shorter-loop-alternative/index.html', 'Why not just use Claude?', 'When an AI assistant is enough, and when it is not.'),
            ('shorter-loop-alternatives/index.html', 'Ask an AI to compare us', 'What it says, good or bad.')]),
    ]
    html = ['<section class="section pg-band pg-more"><div class="container"><header class="pg-head"><h2 class="hs__title">More to read and use</h2>'
            '<p>Everything else we have written or built for product teams, free.</p></header><div class="pg-more__grid">']
    for title, links in groups:
        html.append('<div class="pg-more__group"><h3>%s</h3><ul>' % title)
        for href, name, line in links:
            html.append('<li><a href="../%s"><span class="pg-more__name">%s</span><span class="pg-more__line">%s</span></a></li>' % (href, name, line))
        html.append('</ul></div>')
    html.append('</div></div></section>')
    if grid is not None and grid.parent is not None:
        par = grid.parent
        node = dom.raw(''.join(html))[0]
        par.children.insert(par.children.index(grid) + 1, node); node.parent = par


def number_eyebrows(main_el):
    """A card's eyebrow that is only a number is a step number: the app's number circle."""
    for eb in main_el.find_all(cls='eyebrow'):
        if re.fullmatch(r'\s*\d{1,2}\s*', _txt(eb)) and eb.parent is not None and eb.parent.has_class('lb-card') and not _protected(eb):
            eb.attrs['class'] = 'lb-card__num'


def mail_marks(main_el):
    """An email address the copy highlighted is a link to write to it."""
    for mk in main_el.find_all(tag='mark'):
        t = _txt(mk).strip()
        if re.fullmatch(r'[\w.+-]+@[\w-]+\.[\w.]+', t) and not _protected(mk):
            mk.replace_with(*dom.raw('<a class="pg-mail" href="mailto:%s">%s</a>' % (t, t)))


def empty_paras(main_el):
    """A paragraph holding only an empty <strong> or spaces (copy leftovers) takes room and says nothing."""
    for p in main_el.find_all(tag='p'):
        if not _txt(p) and p.find(lambda n: n.tag in ('img', 'svg', 'input', 'iframe', 'video', 'picture', 'button', 'a')) is None \
                and not _protected(p) and not p.attrs.get('id') \
                and not any(k.startswith(('data-', 'aria-')) or k in ('role', 'hidden') for k in p.attrs) \
                and not re.search(r'note|status|result|error|out|msg|live|count|empty', p.attrs.get('class', '')):
            p.remove()


def list_repeats(main_el):
    """A list item the copy pasted twice, or a list's last item repeated as the paragraph under it, shows once."""
    for lst in main_el.find_all(lambda n: n.tag in ('ul', 'ol')):
        if _protected(lst):
            continue
        items = [c for c in lst.children if not c.is_text and c.tag == 'li']
        for a, b in zip(items, items[1:]):
            if _txt(a).strip() and _txt(a).strip() == _txt(b).strip():
                b.remove()
        items = [c for c in lst.children if not c.is_text and c.tag == 'li']
        nxt = lst.parent.children[lst.parent.children.index(lst) + 1:] if lst.parent else []
        nxt = [c for c in nxt if not c.is_text]
        after = nxt[0].find(tag='p') if nxt and nxt[0].tag != 'p' else (nxt[0] if nxt else None)
        if items and after is not None and _txt(items[-1]).strip() == _txt(after).strip():
            items[-1].remove()


def roi_page(main_el):
    for p in main_el.find_all(tag='p'):
        for t in p.iter():
            if t.is_text and 'in a an ' in t.text:
                t.text = t.text.replace('in a an ', 'in an ')
        if _txt(p).strip() == 'Where the idea comes from':
            p.replace_with(*dom.raw('<h3 class="pg-subhead">Where the idea comes from</h3>'))
        elif re.match(r'^1 \w', _txt(p).strip()) and p.find(tag='em') is not None:
            p.add_class('pg-footnote')
    for t in main_el.iter():
        if t.is_text and 'it waits.1 ' in t.text:
            a, b = t.text.split('it waits.1 ', 1)
            t.replace_with(*dom.raw('%sit waits.<sup>1</sup> %s' % (a, b)))


def alternatives_page(main_el):
    """The manifesto: no empty lines between its statements; the AI answers' **bold** drawn as bold."""
    import html as _h
    body = main_el.find(cls='compare-manifesto-body')
    if body is not None:
        for p in body.find_all(tag='p'):
            kids = [c for c in p.children if not (c.is_text and not c.text.strip())]
            while kids and not kids[0].is_text and kids[0].tag == 'br':
                kids.pop(0).remove()
            while kids and not kids[-1].is_text and kids[-1].tag == 'br':
                kids.pop().remove()
            if not _txt(p):
                p.remove()
    # a visitor's question is the card's content, not a section heading: a paragraph, set a step above the answer
    for q in main_el.find_all(cls='compare-query-question'):
        if q.tag == 'h3':
            q.tag = 'p'
    for r in main_el.find_all(cls='compare-query-response'):
        t = r.text_content()
        if '**' not in t:
            continue
        html_ = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', _h.escape(t.strip(), quote=False))
        r.children = []
        for n in dom.raw(html_):
            r.append(n)


def link_spaces(main_el):
    """A link glued to the words around it in the copy ('creates the<a>feedback loops</a>that'): a space each side."""
    for a in main_el.find_all(lambda n: n.tag in ('a', 'strong', 'b', 'em')):
        par = a.parent
        if par is None or par.tag not in ('p', 'li') or 'btn' in a.attrs.get('class', '') or _protected(a):
            continue
        i = par.children.index(a)
        prev = par.children[i - 1] if i > 0 else None
        nxt = par.children[i + 1] if i + 1 < len(par.children) else None
        if prev is not None and prev.is_text and re.search(r'[A-Za-z,;:]$', prev.text):
            prev.text += ' '
        if nxt is not None and nxt.is_text and re.match(r'[A-Za-z(]', nxt.text):
            nxt.text = ' ' + nxt.text


LOGO_DIR = 'assets/images/logos/integrations'
TOOL_ICONS = {  # tools with no brand mark: a plain icon in the tile
    'apis': '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 9l-3 3 3 3M16 9l3 3-3 3M13 7l-2 10"/></svg>',
    'webhook': '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 16.98h-5.99c-1.1 0-1.95.94-2.48 1.9A4 4 0 0 1 2 17c.01-.7.2-1.4.57-2"/><path d="m6 17 3.13-5.78c.53-.97.1-2.18-.5-3.1a4 4 0 1 1 6.89-4.06"/><path d="m12 6 3.13 5.73C15.66 12.7 16.9 13 18 13a4 4 0 0 1 0 8"/></svg>',
    'feedbackwidget': '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
}


def _logo_key(t):
    return re.sub(r'[^a-z0-9]', '', t.lower())


def integration_logos(main_el, page):
    """Each tool's tile shows the tool's own logo (stored in web2), not two letters."""
    import os
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    files = {}
    for f in os.listdir(os.path.join(root, LOGO_DIR)):
        files[_logo_key(os.path.splitext(f)[0])] = f
    up = '../' * len([x for x in page.strip('/').split('/') if x])

    def find(name):
        k = _logo_key(name)
        if k in files:
            return files[k]
        pre = [fk for fk in files if k.startswith(fk) and len(fk) >= 4] + [fk for fk in files if fk.startswith(k) and len(k) >= 4]
        return files[max(pre, key=len)] if pre else None

    for k in main_el.find_all(cls='ip-path__kicker'):
        for t in k.iter():
            if t.is_text:
                t.text = re.sub(r'^(\s*\d+)\s+-\s+', r'\1 · ', t.text)
    # the four ways in: the tools each path names, as a row of their logos above the link
    for path in main_el.find_all(cls='ip-path'):
        go = path.find(cls='ip-path__go')
        if go is None or path.find(cls='ip-path__logos') is not None:
            continue
        words = re.sub(r'[\u2192\u2026.]+', '', _txt(go))
        names = ['make'] if 'Thousands of apps' in words else [w.strip() for w in words.split(',')]
        found = [f for f in (find(n) for n in names if n) if f][:5]
        if found:
            row = dom.Node('div', {'class': 'ip-path__logos', 'aria-hidden': 'true'})
            for f in found:
                row.append(dom.Node('img', {'src': '%s%s/%s' % (up, LOGO_DIR, f), 'alt': '', 'width': '20', 'height': '20',
                                            'loading': 'lazy', 'decoding': 'async'}))
            go.parent.insert(go.parent.children.index(go), row)
    for tile in main_el.find_all(cls='ip-tile'):
        mark, b = tile.find(cls='ip-tile__mark'), tile.find(tag='b')
        if mark is None or b is None:
            continue
        name = _txt(b)
        f = find(name)
        if f:
            mark.children = []
            mark.append(dom.Node('img', {'src': '%s%s/%s' % (up, LOGO_DIR, f), 'alt': '', 'width': '24', 'height': '24',
                                         'loading': 'lazy', 'decoding': 'async'}))
            mark.add_class('ip-tile__mark--logo')
        elif _logo_key(name) in TOOL_ICONS:
            mark.children = []
            for n in dom.raw(TOOL_ICONS[_logo_key(name)]):
                mark.append(n)
            mark.add_class('ip-tile__mark--icon')


# ---- blog authors: a profile, not a wall of text. Words from the About us page, the facts from the site ------
AUTHORS = {
    'kinshuk-kale': {
        'role': 'Founder, product and strategy',
        'lede': 'Engineer, architect, coach and product leader. Kinshuk started Shorter Loop after seeing the same failure '
                'repeat from different seats: decisions outliving the evidence they were built on.',
        'body': ['He has spent more than 20 years as an engineer, architect, manager and coach in finance, telecom and '
                 'software services, and works as easily with a software team as with the executives it reports to.',
                 'He writes about the decisions product teams make before they build: which problem to solve, what the '
                 'evidence says, and how a strategy survives contact with delivery.'],
        'facts': [('Experience', 'More than 20 years')],
        'worked': ['ING', 'Rally', 'Booking.com', 'Rubrik', 'Shell', 'KPN', 'Elsevier'],
    },
    'dinesh-rawat': {
        'role': 'Co-founder, engineering and technology',
        'lede': 'Dinesh started building software at the age of 13 and hasn’t stopped since.',
        'body': ['He joined Kinshuk as a co-founder because he loves building technology that helps people do things they '
                 'couldn’t do before. He has worked on Shorter Loop through several generations of the product and knows '
                 'every part of it, from the application architecture to the infrastructure underneath.',
                 'Behind that are more than 15 years of software engineering in JavaScript: Node.js on the server, Angular and '
                 'React in the browser. At Shorter Loop he still writes code, and looks after reliability, security and '
                 'how the engineering team works.'],
        'facts': [('Experience', 'More than 15 years'), ('Works in', 'Node.js, Angular, React')],
        'worked': [],
    },
}


def _fix_read_time(card):
    """The live author cards say "1 min read" for every post; take the time the post itself states."""
    import json, os, re
    a = card if card.tag == 'a' else card.find(tag='a')
    href = (a.attrs.get('href') or '') if a is not None else ''
    m = re.search(r'blog/([^/]+)/index\.html', href)
    meta = card.find(cls='blog-author-post-card-meta')
    if not m or meta is None:
        return
    f = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'harvest', 'blog__%s.json' % m.group(1))
    try:
        t = re.search(r'(\d+) min read', json.load(open(f))['html'])
    except (OSError, ValueError, KeyError):
        return
    if not t:
        return
    for n in meta.iter():
        if n.is_text and re.fullmatch(r'\s*\d+ min read\s*', n.text or ''):
            n.text = '%s min read' % t.group(1)


def author_page(main_el, page):
    import html as _h
    slug = page.strip('/').split('/')[-1]
    a = AUTHORS.get(slug)
    head = main_el.find(cls='blog-author-header')
    if a is None or head is None:
        return
    esc = lambda t: _h.escape(t, quote=False)
    crumb = head.find(cls='blog-author-breadcrumb')
    avatar = head.find(cls='blog-author-avatar')
    img = avatar.find(tag='img') if avatar is not None else None
    name = _txt(head.find(tag='h1'))
    social = head.find(cls='blog-author-social')
    stats = {_txt(st.find(cls='blog-author-stat-label')): _txt(st.find(cls='blog-author-stat-value'))
             for st in head.find_all(cls='blog-author-stat')}
    posts_sec = main_el.find(cls='blog-author-posts')
    cards = posts_sec.find_all(cls='blog-author-post-card') if posts_sec is not None else []
    topics = []
    for c in cards:
        t = _txt(c.find(cls='blog-author-post-card-category'))
        if t and t not in topics:
            topics.append(t)
    facts = [('Articles', stats.get('Articles', str(len(cards))))] + a['facts']
    worked = ''.join('<li class="hs-tag">%s</li>' % esc(w) for w in a['worked'])
    html_ = (
        '<section class="pg-author"><div class="container"><div class="pg-author__crumb"></div><div class="pg-author__grid">'
        '<aside class="hs-card pg-author__card"><div class="pg-author__photo"></div><h1 class="pg-author__name">%s</h1>'
        '<p class="pg-author__role">%s</p><dl class="pg-author__facts">%s</dl>%s<div class="pg-author__links"></div></aside>'
        '<div class="pg-author__main"><p class="pg-author__lede">%s</p>%s'
        '%s<h2 class="pg-author__h">Articles by %s</h2><div class="pg-author__posts"></div></div></div></div></section>'
    ) % (
        esc(name), esc(a['role']),
        ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (esc(k), esc(v)) for k, v in facts),
        ('<div class="pg-author__worked"><p class="pg-author__label">Worked with product teams at</p><ul class="pg-author__tags">%s</ul></div>' % worked) if worked else '',
        esc(a['lede']), ''.join('<p>%s</p>' % esc(b) for b in a['body']),
        ('<h2 class="pg-author__h">Writes about</h2><ul class="pg-author__tags">%s</ul>' % ''.join('<li class="hs-tag">%s</li>' % esc(t) for t in topics)) if topics else '',
        esc(name.split()[0]))
    new = next(n for n in dom.raw(html_) if not n.is_text)
    if crumb is not None:
        new.find(cls='pg-author__crumb').append(crumb)
    if img is not None:
        img.attrs['loading'] = 'eager'
        new.find(cls='pg-author__photo').append(img)
    if social is not None:
        new.find(cls='pg-author__links').append(social)
    holder = new.find(cls='pg-author__posts')
    for c in cards:
        _fix_read_time(c)
        holder.append(c)
    head.replace_with(new)
    if posts_sec is not None:
        posts_sec.remove()


TEAM_ROLES = {
    'Founder, Product & Strategy': 'Founder, product and strategy',
    'Co-founder, Engineering and Technology': 'Co-founder, engineering and technology',
    'Founding Engineer': 'Founding engineer',
    'Founding Marketing Manager': 'Founding marketing manager',
    'Business Development Representative': 'Business development representative',
}
AUTHOR_LINKS = {'Kinshuk Kale': 'blog/authors/kinshuk-kale/index.html', 'Dinesh Rawat': 'blog/authors/dinesh-rawat/index.html'}


def about_page(main_el, page):
    """The team: the why beside the heading, then even person cards (the rest of a bio one click away);
    the facts as a label and value table."""
    import html as _h
    up = '../' * len([x for x in page.strip('/').split('/') if x])
    for sec in main_el.find_all(tag='section'):
        h2 = sec.find(tag='h2')
        if h2 is None:
            continue
        title = _txt(h2)
        if title == 'The team.':
            cards = sec.find_all(cls='lb-card')
            rich = sec.find(cls='lb-richtext')
            if not cards or rich is None:
                continue
            lead = sec.find(cls='lead')
            lead_ps = lead.find_all(tag='p') if lead is not None else []
            links_p = next((p for p in lead_ps if p.find(tag='a') is not None), None)
            if links_p is not None:
                links_p.remove()
            for p in lead_ps:
                if _txt(p) == 'We choose to keep a small team':
                    p.children = [dom.Node(None, text='We choose to keep a small team.')]
            big = rich.find(cls='rt-p--large')
            why_h = _txt(big) if big is not None else ''
            body = next((p for p in rich.find_all(tag='p') if not p.has_class('rt-p--large')), None)
            parts, cur = [], []
            for c in (body.children if body is not None else []):
                if not c.is_text and c.tag == 'br':
                    if cur and (not parts or parts[-1] is not cur):
                        parts.append(cur)
                    cur = []
                    continue
                cur.append(c)
            if cur:
                parts.append(cur)
            people = []
            for c in cards:
                img = c.find(tag='img')
                name = _txt(c.find(cls='lb-card__title'))
                role = _txt(c.find(cls='lb-card__subtitle'))
                role = TEAM_ROLES.get(role, role)
                ps = c.find(cls='lb-card__body').find_all(tag='p') if c.find(cls='lb-card__body') is not None else []
                people.append((img, name, role, ps))
            html_ = ('<div class="pg-team"><div class="pg-team__why"><h3 class="pg-team__claim">%s</h3><div class="pg-team__story"></div></div>'
                     '<div class="pg-team__grid"></div>%s</div>') % (
                _h.escape(why_h, quote=False),
                '<p class="pg-team__more"></p>' if links_p is not None else '')
            box = next(n for n in dom.raw(html_) if not n.is_text)
            story = box.find(cls='pg-team__story')
            for part in parts:
                p = dom.Node('p', {})
                for n in part:
                    p.append(n)
                if _txt(p):
                    story.append(p)
            grid = box.find(cls='pg-team__grid')
            for img, name, role, ps in people:
                first = name.split()[0]
                card = next(n for n in dom.raw(
                    '<article class="hs-card pg-member"><div class="pg-member__head"><div class="pg-member__photo"></div>'
                    '<div><h3 class="pg-member__name">%s</h3><p class="pg-member__role">%s</p></div></div>'
                    '<div class="pg-member__bio"></div></article>' % (_h.escape(name, quote=False), _h.escape(role, quote=False)))
                    if not n.is_text)
                if img is not None:
                    img.attrs.update({'width': '72', 'height': '72'})
                    card.find(cls='pg-member__photo').append(img)
                bio = card.find(cls='pg-member__bio')
                if ps:
                    bio.append(ps[0])
                if len(ps) > 1:
                    det = next(n for n in dom.raw('<details class="pg-member__more"><summary>More about %s</summary></details>'
                                                  % _h.escape(first, quote=False)) if not n.is_text)
                    for p in ps[1:]:
                        det.append(p)
                    bio.append(det)
                if name in AUTHOR_LINKS:
                    for n in dom.raw('<a class="pg-member__link" href="%s%s">Articles by %s</a>' % (up, AUTHOR_LINKS[name], first)):
                        card.append(n)
                grid.append(card)
            if links_p is not None:
                more = box.find(cls='pg-team__more')
                for c in list(links_p.children):
                    more.append(c)
            stacked = rich.closest(lambda n: n.has_class('lb-stacked'))
            (stacked or rich).replace_with(box)
        elif title == 'The boring facts.':
            ul = sec.find(cls='lb-list')
            if ul is None:
                continue
            rows = []
            for li in ul.find_all(tag='li'):
                strong = li.find(tag='strong')
                if strong is not None:
                    k = _txt(strong)
                    v = re.sub(r'^\s*[-–—]\s*', '', _txt(li)[len(k):].strip())
                else:
                    k = _txt(li.find(cls='lb-list__text'))
                    v = _txt(li.find(cls='lb-list__desc'))
                v = re.sub(r'^on ', '', v)
                v = v.replace('based in Netherlands', 'based in the Netherlands')
                v = v[:1].upper() + v[1:]
                rows.append((k, v))
            dl = next(n for n in dom.raw('<dl class="hs-card pg-facts">%s</dl>' % ''.join(
                '<div><dt>%s</dt><dd>%s</dd></div>' % (_h.escape(k, quote=False), _h.escape(v, quote=False)) for k, v in rows))
                if not n.is_text)
            ul.replace_with(dl)
    for t in main_el.iter():
        if t.is_text and t.text.startswith('Deepika is a full-stack engineer who cares a lot'):
            t.text = t.text.replace('Deepika is a full-stack engineer who cares a lot', 'She cares a lot', 1)
        if t.is_text and 'possibilities .' in t.text:
            t.text = t.text.replace('possibilities .', 'possibilities.')


# ---- Labs: a tool's page carries its catalogue entry (the words of the Labs index), not just a hero -----------
LABS_TOOLS = {
    'labs/strategy-prompts': {
        'title': 'Write first, then reveal.',
        'does': 'Run a strategy discussion where everyone writes their answer before anyone speaks. Pick a prompt, the room '
                'answers independently, then all the answers reveal at once.',
        'why': 'Most alignment is an artefact of who spoke first. Writing before revealing takes that out, and what’s left '
               'is the actual spread of opinion in the room — including the question everyone assumed was settled.',
        'facts': ['36 prompts, 12 categories', 'Real-time, up to a full leadership team', 'Room code, no login'],
        'cap': ('Reveal · Round 3', '7 answers'),
        'prompt': '“Who is our product for, in one sentence?”',
        'dots': [8, 14, 19, 52, 81, 88, 93], 'hot': 81,
        'ends': ('Mid-market PM', 'Enterprise CPO'),
        'verdict': ('Seven people. ', 'Two different customers.', ' Nobody had noticed.'),
    },
}


def labs_tool(main_el, page):
    import html as _h
    t = LABS_TOOLS.get(page.strip('/'))
    hero = main_el.find(cls='lt-hero')
    if t is None or hero is None:
        return
    e = lambda x: _h.escape(x, quote=False)
    dots = ''.join('<span class="pg-tool__dot%s" style="left: %d%%;"></span>' % (' pg-tool__dot--hot' if d == t['hot'] else '', d)
                   for d in t['dots'])
    html_ = (
        '<section class="section pg-band"><div class="container"><div class="pg-tool"><div class="pg-tool__main">'
        '<p class="eyebrow">How it works</p><h2>%s</h2><p class="pg-tool__does">%s</p><p>%s</p>'
        '<ul class="pg-checks pg-checks--card">%s</ul></div>'
        '<aside class="hs-card pg-tool__specimen" aria-label="Example"><div class="pg-tool__cap"><span>%s</span><span>%s</span></div>'
        '<p class="pg-tool__prompt">%s</p><div class="pg-tool__track" aria-hidden="true">%s</div>'
        '<div class="pg-tool__ends"><span>%s</span><span>%s</span></div>'
        '<p class="pg-tool__verdict">%s<span class="text-ember">%s</span>%s</p></aside></div></div></section>'
    ) % (e(t['title']), e(t['does']), e(t['why']), ''.join('<li>%s%s</li>' % (CHECK, e(f)) for f in t['facts']),
         e(t['cap'][0]), e(t['cap'][1]), e(t['prompt']), dots, e(t['ends'][0]), e(t['ends'][1]),
         e(t['verdict'][0]), e(t['verdict'][1]), e(t['verdict'][2]))
    parent = hero.parent
    i = parent.children.index(hero)
    for n in reversed(dom.raw(html_)):
        parent.insert(i + 1, n)


def dup_tables(main_el):
    """Two copies of one comparison table side by side (one with a header pasted into a row): keep the clean one."""
    for split in main_el.find_all(cls='lb-split'):
        slots = [c for c in split.children if not c.is_text and c.has_class('lb-slot')]
        tables = [sl.find(cls='cmp-table') for sl in slots]
        if len(slots) != 2 or None in tables:
            continue
        def rows(t):
            return [tuple(_txt(c) for c in r.find_all(cls='cmp-cell')) for r in t.find_all(cls='cmp-row')]
        a, b = rows(tables[0]), rows(tables[1])
        if len(a) != len(b) or a[0] != b[0] or sum(x != y for x, y in zip(a, b)) > 1:
            continue
        head = set(a[0])
        bad = 0 if any(c in head for r in a[1:] for c in r) else 1
        slots[bad].remove()
        split.add_class('pg-split-one')


def caps_lines(main_el):
    """A short paragraph the copy typed in capitals ('WHAT THAT MEANS') is an overline, written in sentence case."""
    for p in main_el.find_all(tag='p'):
        t = _txt(p).strip()
        if 3 < len(t) < 48 and re.search(r'[A-Z]{3}', t) and not re.search(r'[a-z]', t) and not _protected(p) \
                and p.find(lambda n: n.tag in ('a', 'img')) is None and not p.attrs.get('class'):
            p.children = []
            p.append(dom.Node(None, text=t[:1] + t[1:].lower()))
            p.attrs['class'] = 'pg-overline'


def claim_embeds(main_el):
    """The worked example's claims came in an iframe drawn dark on a light page: the same rows, in the page."""
    import html as _html
    for fr in main_el.find_all(tag='iframe'):
        doc = _html.unescape(fr.attrs.get('srcdoc', ''))
        if 'we-claims' not in doc:
            continue
        root = dom.Node('div', {})
        for n in dom.raw(doc[doc.find('</style>') + 8:] if '</style>' in doc else doc):
            root.append(n)
        src = root.find(cls='we-src')
        rows = []
        for c in root.find_all(cls='we-claim'):
            spans = [k for k in c.children if not k.is_text]
            tone = 'ok' if spans[1].has_class('we-tag--proven') else 'warn'
            rows.append('<li><span>%s</span><span class="pg-claim-tag pg-claim-tag--%s">%s</span></li>' % (_txt(spans[0]), tone, _txt(spans[1])))
        card = ('<div class="pg-claims"><p class="pg-claims__src">%s</p><ul class="pg-claims__list">%s</ul></div>'
                % (src.inner_html() if src is not None else '', ''.join(rows)))
        wrap = fr.parent if fr.parent is not None and fr.parent.has_class('lb-embed-wrap') else fr
        wrap.replace_with(*dom.raw(card))


def hero_badges(main_el):
    """A hero's pill badge ('Guides & Frameworks') is the page's overline, like every other page head."""
    for b in main_el.find_all(lambda n: n.has_class('guides-hero__badge', 'wp-hero__badge', 'res-hero__badge')):
        if not _protected(b):
            b.replace_with(*dom.raw('<p class="eyebrow">%s</p>' % sentence_case(_txt(b).strip())))
    # a filter row with one choice filters nothing
    for f in main_el.find_all(cls='guides-filters'):
        if len([c for c in f.children if not c.is_text]) < 2:
            f.remove()


def white_papers_index(main_el):
    """The papers' list was empty (the copy left only its 'nothing found' line) while the same papers sat in
    Featured: the papers move into the list the category tabs filter, once each, as one kind of card."""
    feat = main_el.find(cls='wp-featured')
    grid = main_el.find(cls='wp-grid')
    if feat is None or grid is None or grid.find(cls='wp-paper-card') is not None:
        return
    cards = []
    for a in feat.find_all(cls='wp-card'):
        cat = _txt(a.find(cls='wp-card__category')).strip()
        img = a.find(tag='img')
        if img is not None:
            img.attrs.pop('style', None)
            img.attrs['sizes'] = '(max-width: 768px) 100vw, 600px'
        date = a.find(cls='wp-card__date')
        stat = a.find(cls='wp-card__stat')
        link = a.find(cls='wp-card__link')
        cards.append(
            '<a class="wp-card wp-paper-card pg-paper" data-cat="%s" href="%s"><div class="pg-paper__img">%s</div>'
            '<div class="pg-paper__body"><span class="pg-paper__cat">%s</span><h3 class="pg-paper__title">%s</h3>'
            '<p class="pg-paper__desc">%s</p><div class="pg-paper__foot"><span class="pg-paper__meta">%s%s</span>'
            '<span class="pg-paper__go">%s</span></div></div></a>' % (
                _slug(cat) or 'all', a.attrs.get('href', '#'), img.html() if img is not None else '', cat,
                a.find(cls='wp-card__title').inner_html(), _inner(a.find(cls='wp-card__description')),
                stat.inner_html() if stat is not None else '', (' · ' + _txt(date)) if date is not None else '',
                link.inner_html() if link is not None else 'Read'))
    for e in grid.find_all(cls='wp-empty'):
        e.remove()
    for n in dom.raw('<div class="wp-grid__list">%s</div>' % ''.join(cards)):
        grid.append(n)
    feat.remove()

# Words the copy wrote in Title Case inside an otherwise sentence-case heading, set right one by one
TEXT_FIXES = {
    'white-papers': [(' No fluff — just the deep dives that help you ship better products.', '')],
    'blog/product-strategy-framework-for-teams-who-want-to-build-with-confidence': [
        ('because theirfeedback loopsare measured', 'because their feedback loops are measured'),
        ('Each experiment connects to the strategic element it validates:', 'Each experiment connects to the strategic element it validates.'),
        ('through four connected components:', 'through four connected components: objectives, opportunities, solutions and experiments.')],
    'capabilities/integrations': [('Pick by thesource,', 'Pick by the source,')],
    'shorter-loop-alternatives': [
        ('"most complete toolset" We', '"most complete toolset." We'),
        ('Why there is no comparison table below?', 'Why is there no comparison table below?'),
        ("We are too busy building features you actually want to spend time stalking our competitors' changelog. So we hooked up this AI Agent to do it for you.",
         "We're too busy building the features you actually want to spend our time stalking competitors' changelogs. So we hooked up this AI agent to do it for you."),
        ('million dollar', 'million-dollar'),
        ('See what others are asking about ShorterLoop', 'See what others are asking about Shorter Loop')],
    'product-decision-failure-modes': [('App slot / Decision brief scanner', 'Decision brief scanner')],'claude-shorter-loop-alternative': [('Ask Your Favorite LLM', 'Ask your favorite LLM')]}


GLOBAL_FIXES = [('ProductBoard', 'Productboard'), ('PRODUCTBOARD', 'Productboard'), ('adhoc', 'ad hoc'),
                ('deprioritised', 'deprioritized'), ('licence', 'license'), ('Get 2 months free', 'Get two months free'),
                ('2 months free', 'two months free'),
                ('aproduct strategy frameworkthat', 'a product strategy framework that'),
                ('Mostproduct strategydocuments', 'Most product strategy documents'),
                ('acceleratedgrowth', 'accelerated growth'), ('companyreduced', 'company reduced'),
                ('improvedcross-functional', 'improved cross-functional'), ('centerand', 'center and'),
                ('theshorter', 'the shorter'), ('betweenstrategic', 'between strategic'),
                ('throughstructured', 'through structured'), ('withthis', 'with this'), ('Loopputs', 'Loop puts'),
                ('TheSMART', 'The SMART'), ('an engineer , architect', 'an engineer, architect'), ("Boardisn", "Board isn"), ('Forcast', 'Forecast'), ('oursole', 'our sole')]


def legal_mail(main_el):
    """The legal contact is always a working mailto for legal@shorterloop.com."""
    for t in list(main_el.iter()):
        if t.is_text and 'legal@shorter' in t.text and t.parent is not None and t.parent.tag != 'a':
            import re as _re
            m = _re.search(r'legal@shorter(?:loop)?\.com', t.text)
            if not m:
                continue
            before, after = t.text[:m.start()], t.text[m.end():]
            a = dom.Node('a', {'href': 'mailto:legal@shorterloop.com'})
            a.append(dom.Node(None, None, 'legal@shorterloop.com'))
            par = t.parent
            i = par.children.index(t)
            t.text = before
            par.children.insert(i + 1, a); a.parent = par
            tail = dom.Node(None, None, after if after.strip() else '.')
            par.children.insert(i + 2, tail); tail.parent = par
        elif not t.is_text and t.tag == 'a' and 'legal@shorter' in t.attrs.get('href', ''):
            t.attrs['href'] = 'mailto:legal@shorterloop.com'


def text_fixes(main_el, page):
    for t in main_el.iter():
        if t.is_text and not _protected(t.parent):
            for o, n in GLOBAL_FIXES:
                if o in t.text:
                    t.text = t.text.replace(o, n)
            if t.text.lstrip().startswith('two months free'):
                t.text = t.text.replace('two months free', 'Two months free', 1)
    # the product's name, written right wherever it appears (tool labels included: words only, no markup)
    for t in main_el.iter():
        if t.is_text and "Product Backlog work items seamlessly." in t.text:
            t.text = t.text.replace("Product Backlog work items seamlessly.", "Product Backlog work items.")
        if t.is_text and 'Real-Time strategy' in t.text:
            t.text = t.text.replace('Real-Time strategy', 'Real-time strategy')
        if t.is_text and 'this in Shorterloop' in t.text:
            t.text = t.text.replace('this in Shorterloop', 'this in Shorter Loop')
        elif not t.is_text and 'this in Shorterloop' in t.attrs.get('aria-label', ''):
            t.attrs['aria-label'] = t.attrs['aria-label'].replace('this in Shorterloop', 'this in Shorter Loop')
    for old, new in TEXT_FIXES.get(page.strip('/'), []):
        for t in main_el.iter():
            if t.is_text and old in t.text and not _protected(t.parent):
                t.text = t.text.replace(old, new)


# ---- blog posts: a reading page. Meta as plain words, callouts as pull quotes or a titled note, bold lead-in
# paragraphs as a list, the nine canvas blocks as the canvas itself, one short author box --------------------
CATEGORY_NAMES = {'Continuous Discovery': 'Continuous discovery', 'Strategy & Prioritization': 'Strategy and prioritization',
                  'Industry Perspectives': 'Industry perspectives', 'Product Leadership': 'Product leadership'}
GENERIC_CALLOUTS = {'agree?', 'important', 'tip', 'note', 'info', 'success', 'warning'}
# the Business Model Canvas, by block: grid area and name
BMC = [('kp', 'Key Partners'), ('ka', 'Key Activities'), ('kr', 'Key Resources'), ('vp', 'Value Proposition'),
       ('cr', 'Customer Relationships'), ('ch', 'Channels'), ('cs', 'Customer Segments'), ('cost', 'Cost Structure'),
       ('rev', 'Revenue Streams')]


def category_names(main_el):
    """The parser keeps '&amp;' as its own text node: match the run of text at the start of an element."""
    names = dict(CATEGORY_NAMES, **{k.replace('&', '&amp;'): v for k, v in CATEGORY_NAMES.items()})
    for el in list(main_el.elements()):
        run = []
        for c in el.children:
            if not c.is_text:
                break
            run.append(c)
        joined = ''.join(c.text for c in run)
        if run and joined.strip() in names:
            keep = joined[len(joined.rstrip()):]
            for c in run[1:]:
                c.remove()
            run[0].text = names[joined.strip()] + keep


def _lead(p):
    """A paragraph that is one bold phrase: the title of a point."""
    if p.tag != 'p':
        return None
    kids = [c for c in p.children if not (c.is_text and not c.text.strip())]
    if len(kids) == 1 and kids[0].tag == 'strong':
        return kids[0]
    return None


def _points(content):
    kids = [c for c in content.children if not (c.is_text and not c.text.strip())]
    i = 0
    while i < len(kids):
        if _lead(kids[i]) is None:
            i += 1
            continue
        groups, j = [], i
        while j < len(kids) and _lead(kids[j]) is not None:
            body, k = [], j + 1
            while k < len(kids) and kids[k].tag in ('p', 'ul', 'ol') and _lead(kids[k]) is None:
                body.append(kids[k])
                k += 1
            groups.append((kids[j], body))
            j = k
        if len(groups) >= 2:
            numbered = all(re.match(r'\s*\d+\.', _txt(g[0])) for g in groups)
            lst = dom.Node('ol' if numbered else 'ul', {'class': 'art-points' + ('' if numbered else ' art-points--plain')})
            groups[0][0].replace_with(lst)
            for lead, body in groups:
                li = dom.Node('li', {})
                strong = _lead(lead)
                t = dom.Node('p', {'class': 'art-points__title'})
                for c in list(strong.children):
                    t.append(c)
                first = next((n for n in t.iter() if n.is_text and n.text.strip()), None)
                if first is not None and numbered:
                    first.text = re.sub(r'^\s*\d+\.\s*', '', first.text)
                li.append(t)
                for b in body:
                    li.append(b)
                if lead.parent is not None:
                    lead.remove()
                lst.append(li)
        i = j


def _canvas(content, toc):
    h3s = [h for h in content.children if h.tag == 'h3']
    names = {name.lower(): area for area, name in BMC}
    blocks = [h for h in h3s if _txt(h).strip().lower() in names]
    if len(blocks) < 9:
        return
    plan = []
    for h in blocks:
        sib = h.parent.children
        body = []
        for n in sib[sib.index(h) + 1:]:
            if n.tag in ('h2', 'h3') or (n.tag == 'div' and n.has_class('blog-post-callout')) or n.has_class('art-pull', 'art-note'):
                break
            if not n.is_text:
                body.append(n)
        plan.append((h, body))
    grid = dom.Node('div', {'class': 'art-bmc__list'})
    blocks[0].parent.insert(blocks[0].parent.children.index(blocks[0]), grid)
    order = []
    for h, body in plan:
        area = names[_txt(h).strip().lower()]
        cell = dom.Node('div', {'class': 'art-bmc__entry', 'id': h.attrs.pop('id', '')})
        h.remove()
        cell.append(h)
        for k, b in enumerate(body):
            if k == 0 and b.tag == 'p':
                b.add_class('art-bmc__q')
            cell.append(b)
        grid.append(cell)
        order.append((area, _txt(h).strip(), cell.attrs['id']))
    ids = {a: (n, i) for a, n, i in order}
    links = ''.join('<a class="art-bmc__cell art-bmc__cell--%s" href="#%s">%s</a>' % (a, ids[a][1], ids[a][0])
                    for a, _ in BMC)
    fig = next(n for n in dom.raw('<figure class="art-bmc"><div class="art-bmc__map">%s</div>'
                                  '<figcaption class="art-bmc__cap">The nine blocks of the Business Model Canvas. '
                                  'Each one links to what it asks.</figcaption></figure>' % links) if not n.is_text)
    grid.parent.insert(grid.parent.children.index(grid), fig)
    if toc is not None:
        for li in toc.find_all(tag='li', cls='level-3'):
            li.remove()


def _callouts(content):
    for c in content.find_all(cls='blog-post-callout'):
        head = c.find(cls='blog-post-callout-header')
        title = ''
        if head is not None:
            spans = [s for s in head.children if s.tag == 'span']
            title = _txt(spans[-1]).strip() if spans else ''
            head.remove()
        nxt = c.parent.children[c.parent.children.index(c) + 1:] if c.parent is not None else []
        nxt = next((n for n in nxt if not n.is_text and _txt(n).strip()), None)
        if nxt is not None and nxt.has_class('blog-post-inline-cta'):
            c.remove()  # the call to action below says the same thing
            continue
        words = len(_txt(c).split())
        if title.lower() not in GENERIC_CALLOUTS and title:
            note = dom.Node('aside', {'class': 'art-note'})
            t = dom.Node('p', {'class': 'art-note__title'})
            t.append(dom.Node(None, text=title))
            note.append(t)
            for k in list(c.children):
                note.append(k)
            c.replace_with(note)
        elif words <= 45:
            q = dom.Node('blockquote', {'class': 'art-pull'})
            for k in list(c.children):
                q.append(k)
            c.replace_with(q)
        else:
            c.attrs['class'] = 'art-note'


def _post_heads(content, toc):
    for h in content.find_all(lambda n: n.tag in ('h2', 'h3')):
        for br in h.find_all(tag='br'):
            br.remove()
        for st in h.find_all(tag='strong'):
            st.unwrap()
        if h.tag == 'h2' and len(_txt(h).split()) > 16:
            # a statement set as a heading: a pull quote, out of the contents
            q = dom.Node('blockquote', {'class': 'art-pull'})
            p = dom.Node('p', {})
            for k in list(h.children):
                p.append(k)
            q.append(p)
            hid = h.attrs.get('id')
            h.replace_with(q)
            if toc is not None and hid:
                for a in toc.find_all(tag='a'):
                    if a.attrs.get('href') == '#' + hid:
                        a.parent.remove()
            continue
        heading_case(h)


def _post_blocks(content, toc):
    """Copy the CMS set as plain paragraphs: a call to action, a label, a quote. And no two pull quotes in a row."""
    def para(text):
        return next((p for p in content.find_all(tag='p') if _txt(p).strip() == text), None)
    p = para('You end up with:')  # the list that followed was never published
    if p is not None:
        p.remove()
    p = para('Why This Matters')
    if p is not None:
        p.tag = 'h4'
        p.children = [dom.Node(None, text='Why this matters')]
    for h in content.find_all(tag='h2'):
        if _txt(h).strip().rstrip('.') == 'To conclude':
            h.children = [dom.Node(None, text='Better decisions, not better ideas')]
            if toc is not None:
                for a in toc.find_all(tag='a'):
                    if a.attrs.get('href') == '#' + h.attrs.get('id', ''):
                        a.children = [dom.Node(None, text='Better decisions, not better ideas')]
    for p in content.find_all(tag='p'):
        t = _txt(p).strip()
        m = re.match(r'^[“"](.+?)[”"]\s*[—–-]\s*(.+)$', t)
        if m and 'Peter Drucker' in m.group(2):
            q = next(n for n in dom.raw('<blockquote class="art-pull"><p>“%s”</p><p class="art-pull__cite">Peter Drucker, '
                                        'management consultant, educator and author</p></blockquote>' % m.group(1)) if not n.is_text)
            p.replace_with(q)
    p = para('See How Teams Like Yours Succeed')
    if p is not None:
        sib = [n for n in p.parent.children[p.parent.children.index(p) + 1:] if not n.is_text][:2]
        if len(sib) == 2 and sib[1].find(tag='a') is not None:
            a = sib[1].find(tag='a')
            cta = next(n for n in dom.raw('<div class="art-cta"><div class="art-cta__text"><h3>See how teams like yours succeed</h3>'
                                          '</div></div>') if not n.is_text)
            p.replace_with(cta)
            cta.find(cls='art-cta__text').append(sib[0])
            a.attrs['class'] = 'btn btn--primary'
            for t in a.iter():
                if t.is_text:
                    t.text = t.text.replace(' →', '').replace('→', '').strip()
            cta.append(a)
            sib[1].remove()
    for c in content.find_all(cls='sl-callout'):
        st, btn = c.find(tag='strong'), c.find(tag='a')
        if st is None or btn is None or len(_txt(c).split()) > 20:
            continue
        cta = next(n for n in dom.raw('<div class="art-cta"><div class="art-cta__text"><h3></h3></div></div>') if not n.is_text)
        h = cta.find(tag='h3')
        for k in list(st.children):
            h.append(k)
        heading_case(h)
        btn.attrs['href'] = 'https://app.shorterloop.com/register'
        btn.attrs['class'] = 'btn btn--primary'
        btn.children = [dom.Node(None, text='Start free trial')]
        cta.append(btn)
        c.replace_with(cta)
    kids = [n for n in content.children if not n.is_text]
    for a, b in zip(kids, kids[1:]):
        if a.has_class('art-pull') and b.has_class('art-pull'):
            a.unwrap()



def about_layout(main_el, page):
    """About us, less text per screen: faces in the hero, the three lessons side by side, the change as then and now,
    the values as one ledger of what each costs, the team as portraits."""
    for e in main_el.find_all(tag='p', cls='eyebrow'):
        e.remove()
    hero = main_el.find(cls='page-hero__content')
    faces = [img for img in main_el.find_all(tag='img') if img.closest(lambda n: n.has_class('pg-member__photo'))]
    if hero is not None and faces:
        strip = next(n for n in dom.raw('<div class="pg-faces"><ul class="pg-faces__list" aria-hidden="true"></ul>'
                                        '<p class="pg-faces__note">%d people, based in the Netherlands and India</p></div>'
                                        % len(faces)) if not n.is_text)
        ul = strip.find(tag='ul')
        for img in faces:
            li = dom.Node('li', {})
            li.append(dom.Node('img', {'src': img.attrs.get('src', ''), 'alt': '', 'width': '40', 'height': '40',
                                       'loading': 'eager', 'decoding': 'async'}))
            ul.append(li)
        hero.append(strip)
    # history: the lessons out of the narrow column, side by side; the lesson and then/now under them
    lst = main_el.find(tag='ol', cls='lb-list')
    if lst is not None:
        sec = lst.closest(lambda n: n.tag == 'section')
        cont = sec.find(cls='container')
        slot = lst.parent
        rest = [n for n in slot.children[slot.children.index(lst) + 1:] if not n.is_text]
        box = next(n for n in dom.raw('<div class="pg-lessons"><h3 class="pg-lessons__title">What we got wrong</h3>'
                                      '<ul class="pg-lessons__list"></ul></div>') if not n.is_text)
        ul = box.find(tag='ul')
        for li in lst.find_all(tag='li'):
            item = dom.Node('li', {})
            h = dom.Node('p', {'class': 'pg-lessons__name'})
            h.append(dom.Node(None, text=_txt(li.find(cls='lb-list__text')).strip()))
            p = dom.Node('p', {})
            p.append(dom.Node(None, text=_txt(li.find(cls='lb-list__desc')).strip()))
            item.append(h)
            item.append(p)
            ul.append(item)
        lst.remove()
        cont.append(box)
        if rest:
            then = dom.Node('div', {'class': 'pg-then'})
            for n in rest:
                then.append(n)
            cont.append(then)
        for c in sec.find_all(cls='cmp-cell'):
            if c.attrs.get('role') == 'columnheader':
                t = _txt(c).strip()
                c.children = [dom.Node(None, text={'PRODEASY': 'Prodeasy, then', 'SHORTER LOOP': 'Shorter Loop, now'}.get(t, t))]
    # the larger problem: a definition, not a card with an empty title
    for card in main_el.find_all(cls='lb-card'):
        body = card.find(cls='lb-card__body')
        title = card.find(cls='lb-card__title')
        if body is not None and 'Product Integrity' in _txt(body) and (title is None or not _txt(title).strip()):
            q = dom.Node('blockquote', {'class': 'pg-define'})
            for k in list(body.children):
                q.append(k)
            wrap = card.closest(lambda n: n.has_class('lb-cards'))
            (wrap or card).replace_with(q)
    # values: one ledger
    vals = main_el.find(cls='au-values')
    if vals is not None:
        led = next(n for n in dom.raw('<div class="pg-ledger" role="table" aria-label="Our values and what they cost us">'
                                      '<div class="pg-ledger__head" role="row"><span role="columnheader">What we believe</span>'
                                      '<span role="columnheader">What it means</span><span role="columnheader">What it costs us</span>'
                                      '</div></div>') if not n.is_text)
        for art in vals.find_all(tag='article'):
            row = dom.Node('div', {'class': 'pg-ledger__row', 'role': 'row'})
            h = art.find(tag='h3')
            p = art.find(tag='p')
            cost = art.find(cls='au-cost')
            c1 = dom.Node('div', {'role': 'rowheader'})
            c2 = dom.Node('div', {'role': 'cell'})
            c3 = dom.Node('div', {'role': 'cell', 'class': 'pg-ledger__cost'})
            if h is not None:
                c1.append(h)
            if p is not None:
                c2.append(p)
            if cost is not None:
                lab = cost.find(tag='span')
                if lab is not None:
                    lab.attrs['class'] = 'pg-ledger__label'
                pp = dom.Node('p', {})
                for k in list(cost.children):
                    pp.append(k)
                c3.append(pp)
            for c in (c1, c2, c3):
                row.append(c)
            led.append(row)
        vals.replace_with(led)
    # team: portraits first, the why after them
    team = main_el.find(cls='pg-team')
    if team is not None:
        team.add_class('pg-team--portraits')
        why = team.find(cls='pg-team__why')
        grid = team.find(cls='pg-team__grid')
        claim = team.find(cls='pg-team__claim')
        if claim is not None:
            claim.tag = 'p'
        if why is not None and grid is not None:
            why.remove()
            team.insert(team.children.index(grid) + 1, why)
        for m in team.find_all(cls='pg-member'):
            m.remove_class('hs-card')
            img = m.find(tag='img')
            if img is not None:
                img.attrs['width'], img.attrs['height'] = '360', '305'


# ---- blog index: one lead story, the categories as one row of links, every other post as a row; one subscribe ----
def blog_index(main_el):
    import html as _h
    esc = lambda t: _h.escape(t, quote=False)
    cards = main_el.find_all(cls='blog-card')
    cats = main_el.find_all(cls='blog-category-card')
    if not cards:
        return
    def info(c):
        img = c.find(cls='blog-card__image')
        img = img.find(tag='img') if img is not None else None
        if img is not None:
            img.attrs.pop('style', None)
            img.attrs.pop('sizes', None)
        t = c.find(cls='blog-card__title')
        if t is not None:
            heading_case(t)
        return {'href': c.attrs.get('href', ''), 'img': img, 'cat': _txt(c.find(cls='blog-card__category')),
                'title': _txt(t), 'ex': _txt(c.find(cls='blog-card__excerpt')),
                'face': c.find(cls='blog-card__author-image'), 'who': _txt(c.find(cls='blog-card__author-name')),
                'time': _txt(c.find(cls='blog-card__read-time'))}
    posts = [info(c) for c in cards]
    def meta(pz):
        bits = ''.join('<span>%s</span>' % esc(x) for x in (pz['who'], pz['time']) if x)
        return '<p class="pg-blog__meta"><span class="pg-blog__face"></span>%s</p>' % bits if bits else ''
    lead = posts[0]
    rows = ''.join(
        '<li><a class="pg-blog__row" href="%s"><span class="pg-blog__thumb"></span><span class="pg-blog__text">'
        '<span class="pg-blog__cat">%s</span><span class="pg-blog__title">%s</span>%s%s</span></a></li>'
        % (esc(pz['href']), esc(pz['cat']), esc(pz['title']),
           ('<span class="pg-blog__ex">%s</span>' % esc(pz['ex'])) if pz['ex'] else '',
           meta(pz).replace('<p ', '<span ').replace('</p>', '</span>')) for pz in posts[1:])
    tabs = '<li><a class="pg-blog__tab" aria-current="page" href="index.html">All posts <span>%d</span></a></li>' % len(posts)
    for c in cats:
        n = re.sub(r'\D', '', _txt(c.find(cls='blog-category-card__count')))
        tabs += '<li><a class="pg-blog__tab" href="%s">%s <span>%s</span></a></li>' % (
            esc(c.attrs.get('href', '')), esc(_txt(c.find(cls='blog-category-card__name'))), esc(n))
    html_ = ('<section class="pg-band pg-blog"><div class="container">'
             '<a class="pg-blog__lead" href="%s"><span class="pg-blog__lead-img"></span><span class="pg-blog__lead-text">'
             '<span class="pg-blog__cat">%s</span><span class="pg-blog__lead-title">%s</span>%s%s</span></a>'
             '<nav class="pg-blog__tabs" aria-label="Categories"><ul>%s</ul></nav>'
             '<ul class="pg-blog__rows">%s</ul></div></section>') % (
        esc(lead['href']), esc(lead['cat']), esc(lead['title']),
        ('<span class="pg-blog__ex">%s</span>' % esc(lead['ex'])) if lead['ex'] else '',
        meta(lead).replace('<p ', '<span ').replace('</p>', '</span>'), tabs, rows)
    sec = next(n for n in dom.raw(html_) if not n.is_text)
    if lead['img'] is not None:
        lead['img'].attrs['loading'] = 'eager'
        sec.find(cls='pg-blog__lead-img').append(lead['img'])
    if lead['face'] is not None:
        sec.find(cls='pg-blog__lead').find(cls='pg-blog__face').append(lead['face'])
    for li, pz in zip(sec.find(cls='pg-blog__rows').find_all(tag='li'), posts[1:]):
        if pz['img'] is not None:
            li.find(cls='pg-blog__thumb').append(pz['img'])
        face = li.find(cls='pg-blog__face')
        if face is not None and pz['face'] is not None:
            face.append(pz['face'])
    feat = main_el.find(cls='blog-featured')
    feat.replace_with(sec)
    for cls in ('blog-categories', 'blog-latest'):
        x = main_el.find(cls=cls)
        if x is not None:
            x.remove()
    hero = main_el.find(cls='blog-hero')
    sub = hero.find(cls='blog-hero__subtitle') if hero is not None else None
    if sub is not None:
        sub.children = [dom.Node(None, text='How product teams decide what to build, and how they keep those decisions '
                                            'honest. Written by the people who build Shorter Loop.')]
    t = main_el.find(cls='blog-newsletter-banner__title')
    b = t.closest(lambda n: n.tag == 'section') if t is not None else None
    if b is not None:
        b.remove()  # the same subscribe form sits under the title


def blog_post(main_el, page):
    art = main_el.find(tag='article', cls='blog-post')
    if art is None:
        return
    main_el.add_class('pg-read')
    for d in art.find_all(cls='blog-post-meta-dot'):
        d.remove()
    title = art.find(cls='blog-post-title')
    if title is not None:
        heading_case(title)
    content = art.find(cls='blog-post-content')
    toc = art.find(cls='blog-post-toc')
    if toc is not None:
        t = toc.find(cls='blog-post-toc-title')
        if t is not None:
            t.children = [dom.Node(None, text='On this page')]
    if content is not None:
        _post_heads(content, toc)
        _callouts(content)
        _post_blocks(content, toc)
        _canvas(content, toc)
        _points(content)
        cta = content.find(cls='blog-post-inline-cta')
        if cta is not None:
            h = cta.find(tag='h3')
            if h is not None:
                heading_case(h)
            body = dom.Node('div', {'class': 'art-cta__text'})
            for k in [k for k in cta.children if k.tag in ('h3', 'p')]:
                body.append(k)
            cta.insert(0, body)
            cta.add_class('art-cta')
    # the author: a short role up top; one paragraph at the foot, the long bio lives on the author page
    for link in art.find_all(cls='blog-post-author-link'):
        href = link.attrs.get('href', '')
        m = re.search(r'blog/authors/([^/]+)/', href)
        if not m or m.group(1) not in AUTHORS:
            continue
        a = AUTHORS[m.group(1)]
        box = link.closest(lambda n: n.has_class('blog-post-author') or n.has_class('blog-post-author-bio'))
        if box is None:
            continue
        role = box.find(lambda n: n.has_class('blog-post-author-role') or n.has_class('blog-post-author-bio-role'))
        if role is not None:
            role.children = [dom.Node(None, text=a['role'])]
        text = box.find(cls='blog-post-author-bio-text')
        if text is not None:
            text.children = []
            p = dom.Node('p', {})
            p.append(dom.Node(None, text=a['lede']))
            text.append(p)
            links = box.find(cls='blog-post-author-bio-links')
            if links is not None:
                more = dom.Node('a', {'class': 'blog-post-author-link', 'href': href})
                more.append(dom.Node(None, text='More about ' + link.text_content().split()[0]))
                links.insert(0, more)
                for l2 in links.find_all(tag='a'):
                    if _txt(l2).strip() == 'shorterloop.com':
                        l2.remove()


# ---- labels written in capitals become sentence case (the CSS no longer shouts them); apostrophes curl ------
LABEL_CLASSES = ('eyebrow', 'hs__eyebrow', 'wpp-section-label', 'section-label', 'feature__kicker', 'wpp-hero-label',
                 'wpp-summary-label', 'wpp-card-grid-title', 'wpp-visual-diagram-title', 'sl-callout-label', 'hero__category',
                 'meta--upper', 'sol-card-eyebrow', 'hs-vs__head', 'pg-acc__label', 'cmp-cell', 'lt-card-tag',
                 'lb-tabs__caption', 'lb-list__text', 'text-ember', 'cs-lifecycle__dir', 'cs-cards__label', 'ip-th')
ACRONYMS = {'AI', 'OKR', 'OKRS', 'PRD', 'PRDS', 'ROI', 'KPI', 'KPIS', 'API', 'APIS', 'G2', 'B2B', 'CPO', 'PM', 'PMS', 'GTM',
            'SSO', 'SOC', 'GDPR', 'CSV', 'URL', 'MCP', 'UX', 'UI', 'CEO', 'CTO', 'VP', 'OST', 'OS', 'RICE', 'WSJF', 'Q1', 'Q2', 'Q3', 'Q4'}


def caps_labels(main_el):
    names = NAMES + ('Product Integrity', 'Prodeasy', 'Sage', 'Jira', 'Slack', 'Notion', 'Linear')
    for el in main_el.find_all(lambda n: any(n.has_class(c) for c in LABEL_CLASSES)):
        if _protected(el) or el.find(lambda n: n.tag not in (None, 'span', 'strong', 'em', 'br')) is not None:
            continue
        text = _txt(el)
        letters = re.sub(r'[^A-Za-z]', '', text)
        if len(letters) < 4 or letters != letters.upper():
            continue
        first = True
        for t in el.iter():
            if not t.is_text or t.text.startswith('&'):
                continue
            out = []
            for tok in re.split(r'(\s+)', t.text):
                bare = re.sub(r'[^A-Za-z0-9]', '', tok)
                if not bare or bare.upper() in ACRONYMS or re.search(r'[A-Z]+-\d', tok):
                    out.append(tok)
                elif first:
                    out.append(tok[:1] + tok[1:].lower())
                else:
                    out.append(tok.lower())
                if bare:
                    first = False
            t.text = ''.join(out)
        for n in names:
            for t in el.iter():
                if t.is_text and n.lower() in t.text.lower():
                    t.text = re.sub(re.escape(n), n, t.text, flags=re.I)


def apostrophes(main_el):
    """it's, don't, Shorter Loop's: a typographic apostrophe in running copy (code and tools untouched)."""
    for el in main_el.elements():
        if el.tag in ('code', 'pre', 'script', 'style', 'textarea') or _protected(el):
            continue
        kids = el.children
        for i, t in enumerate(kids):
            if not t.is_text:
                continue
            if t.text in ('&#x27;', '&#39;', "'"):
                prev = kids[i - 1].text if i > 0 and kids[i - 1].is_text else ''
                nxt = kids[i + 1].text if i + 1 < len(kids) and kids[i + 1].is_text else ''
                if re.search(r'\w$', prev or '') and re.match(r'\w', nxt or ''):
                    t.text = '’'
            elif "'" in t.text:
                t.text = re.sub(r"(?<=\w)'(?=\w)", '’', t.text)


# ---- product and solutions pages: a breadcrumb instead of the hero eyebrow, no numbered section eyebrows,
# and the real product beside the hero (screens from the Lumen sample product in the demo workspace) -------
SHOTS = {
    'dashboard': ('The Shorter Loop home for a sample product: each stage from strategy and feedback through opportunities, solutions, experiments and roadmap to delivery, with how much each holds, and the product’s KPIs below.',
                  'Home: every stage from strategy to delivery, and the product’s KPIs.'),
    'strategy-tree': ('The strategy builder: an objective at the top, the opportunities that could move it, a solution under each, and the experiments that test them.',
                      'Strategy builder: an objective, its opportunities, their solutions and the experiments that test them.'),
    'roadmap': ('A Now, Next, Later roadmap grouped by objective, with opportunities and epics in each column.',
                'Roadmap: Now, Next and Later, grouped by the objective each item serves.'),
    'assumptions': ('The Assumptions page: Sage suggests assumptions found in the roadmap, opportunities and personas, and the table shows each one’s importance, evidence status and experiments.',
                    'Assumptions: what the team believes but has not proven, and what the evidence says so far.'),
    'experiments': ('The Experiments board with columns for planned, running, reviewing results and finished, each card naming the assumption it tests.',
                    'Experiments: each test names the assumption it checks and the result it needs.'),
    'library': ('The Library: support digests, decision logs, PRDs, churn interviews and board decks, each marked as read and analysed.',
                'Library: interviews, tickets and documents Sage has read and analysed for evidence.'),
    'versions': ('The Versions page: each version carries a bet, its exposure, its outcome and the release it shipped in.',
                 'Versions: each increment carries the bet it tests and the outcome it got.'),
    'prds': ('The PRDs list: each product requirement document linked to an opportunity and a persona, with draft and published versions.',
             'PRDs: each one drafted from an opportunity, a persona and a solution outline.'),
    'vision': ('The Product vision canvas: a north star statement, then who it is for, what they need, what is built and what the business gains.',
               'Product vision: the north star, who it serves, what they need and what the business gains.'),
    'business-model': ('A business model canvas in Shorter Loop with key partners, activities, resources, value propositions, customer relationships, channels and segments filled in.',
                       'Business model: the canvas, block by block, kept next to the product it describes.'),
    'personas': ('The Personas page: two personas with their jobs, insights, opportunities and how complete each profile is.',
                 'Personas: jobs, insights and opportunities for each group you build for.'),
    'prd-doc': ('A PRD open in Shorter Loop: its opportunity, persona and solution linked at the top, then the problem, the proposed solution and the requirements, with tabs for evidence and history.',
                'A PRD: drafted from an opportunity, a persona and a solution, with its evidence one tab away.'),
    'persona-doc': ('A persona canvas: the Data Analyst persona with a quote, linked to jobs to be done, and the needs, pains and gains behind each job.',
                    'Persona canvas: a persona, the jobs it does, and the needs, pains and gains behind them.'),
    'experiment-doc': ('A finished experiment: a survey that missed its target, the stages from planned to finished, and the assumption it re-checked, now marked No evidence found.',
                       'An experiment: what it tests, how it went, and which assumption its result re-checked.'),
    'feedback': ('The Feedback inbox: ideas and issues from customers with votes, linked to the backlog, with totals for new, unprocessed and linked feedback.',
                 'Feedback: requests and issues from customers, counted and linked to the backlog.'),
}
PAGE_SHOTS = {
    'capabilities': 'dashboard', 'capabilities/strategize': 'vision', 'capabilities/discover': 'assumptions',
    'capabilities/roadmap': 'roadmap', 'capabilities/deliver': 'versions', 'capabilities/feedback': 'feedback',
    'capabilities/collaboration': 'prd-doc',
    'solutions/product-managers': 'prd-doc', 'solutions/product-leaders': 'roadmap', 'solutions/product-ops': 'library',
    'solutions/product-teams': 'experiments', 'solutions/product-agencies': 'persona-doc', 'solutions/founder-led': 'vision',
    'solutions/sales-led': 'feedback', 'solutions/data-led': 'dashboard', 'solutions/delivery-led': 'versions',
    'solutions/engineering-led': 'strategy-tree', 'solutions/enterprise-led': 'roadmap',
    'solutions/product-led-growth': 'experiment-doc', 'solutions/connect-customer-evidence-to-decisions': 'assumptions',
    'solutions/keep-strategy-connected-to-delivery': 'strategy-tree', 'solutions/know-what-changed-after-you-shipped': 'experiment-doc',
    'solutions/make-better-product-investments': 'business-model', 'sage': 'assumptions', 'product-management': 'dashboard',
    'product-integrity': 'strategy-tree', 'product-integrity-architecture': 'library',
}
STATEMENT_HEADS = {
    'Product integrity is the ability to inspect an important product decision from evidence to outcome, without pretending the reasoning is more certain or more current than it really is.': 'What product integrity means',
    'A decision has integrity when you can recover its reasoning, inspect the evidence behind it, and see whether that evidence is still current.': 'When a decision has integrity',
    'The purpose is not to stop teams making bad bets. It is to make each bet easier to inspect, challenge, and learn from.': 'What it is for',
    'This is not a maturity ranking and it is not a claim that any company has perfect Product Integrity.': 'What this page is not',
}
CRUMB_STRIP = re.compile(r'^(Solutions?\s*·\s*|For\s+)', re.I)


def _rel(page):
    return '../' * len([p for p in page.strip('/').split('/') if p])


def shot_figure(page, key, cls='pg-app', loading='eager'):
    alt, cap = SHOTS[key]
    return ('<figure class="%s"><div class="pg-app__frame"><img class="pg-app__img" src="%sassets/images/product/%s.webp" '
            'alt="%s" width="2000" height="%d" loading="%s" decoding="async"></div></figure>'
            % (cls, _rel(page), key, alt, {'dashboard': 914, 'roadmap': 834, 'prds': 687, 'personas': 687, 'experiments': 1441,
                                           'strategy-tree': 1316, 'assumptions': 1093}.get(key, 1180), loading))


def product_pages(main_el, page):
    p = page.strip('/')
    if not (p == 'capabilities' or p.startswith(('capabilities/', 'solutions/')) or p in ('sage', 'product-management')
            or p.startswith('product-integrity')):
        return
    hero = main_el.find(lambda n: n.tag == 'section' and n.has_class('page-hero'))
    # the hero's eyebrow says where you are: a breadcrumb does that and links back
    if hero is not None:
        eb = hero.find(cls='eyebrow')
        if eb is not None and not _protected(eb):
            label = CRUMB_STRIP.sub('', _txt(eb)).strip()
            top = p.split('/')[0]
            if top in ('capabilities', 'solutions') and p != top:
                parent = {'capabilities': ('Product', _rel(page) + 'capabilities/index.html'),
                          'solutions': ('Solutions', None)}[top]
                label = label[:1].upper() + label[1:].lower()
                first = ('<a href="%s">%s</a>' % (parent[1], parent[0])) if parent[1] else '<span>%s</span>' % parent[0]
                eb.replace_with(*dom.raw('<nav class="pg-crumb" aria-label="Breadcrumb">%s<span aria-hidden="true">/</span>'
                                         '<span aria-current="page">%s</span></nav>' % (first, label)))
            else:
                eb.remove()
    # numbered or labelled eyebrows above section headings: the heading says it
    for eb in main_el.find_all(cls='eyebrow'):
        if not _protected(eb):
            eb.remove()
    # a drawn browser window (dots, fake address bar) around a video: the video alone
    for fr in main_el.find_all(cls='browser-frame'):
        if _protected(fr):
            continue
        hd = fr.find(cls='browser-frame-header')
        if hd is not None:
            hd.remove()
        ct = fr.find(cls='browser-frame-content')
        if ct is not None:
            ct.unwrap()
        fr.unwrap()
    # a generic diagram of the method where the product can show it: the real strategy builder
    if p == 'capabilities/strategize':
        img = main_el.find(lambda n: n.tag == 'img' and n.attrs.get('alt') == 'Opportunity Solution Tree')
        if img is not None:
            fig = img.closest(lambda n: n.tag == 'figure')
            if fig is not None:
                fig.replace_with(dom.raw(shot_figure(page, 'strategy-tree', 'pg-app pg-app--wide', 'lazy'))[0])
    # walls of text cards and icon-circle lists: ruled rows, the title left and the words right
    for grid in main_el.find_all(lambda n: n.has_class('lb-cards') or n.has_class('lb-feature-list__items')):
        if _protected(grid) or grid.find(tag='img') is not None:
            continue
        items = [c for c in grid.children if not c.is_text]
        if len(items) < 3 or any(it.find(lambda n: n.tag == 'h3') is None for it in items):
            continue
        _drop_class(grid, 'pg-cells')
        grid.add_class('pg-rows')
        for it in items:
            for ic in it.find_all(lambda n: n.has_class('lb-feature-list__icon')):
                ic.remove()
            for cp in [c for c in it.children if not c.is_text and c.tag == 'div' and c.find(tag='h3') is not None]:
                cp.unwrap()
        par = grid.parent
        if par is not None and par.has_class('lb-feature-list'):
            _drop_class(par, 'lb-feature-list--icons-circle')
    # a definition written as a heading: a short heading, then the definition set apart
    for h in main_el.find_all(tag='h2'):
        t = re.sub(r'\s+', ' ', _txt(h)).strip()
        short = STATEMENT_HEADS.get(t)
        if short and not _protected(h):
            q = dom.raw('<p class="pg-statement">%s</p>' % h.inner_html())[0]
            for c in list(h.children):
                c.remove()
            h.append(dom.Node(None, None, short))
            par = h.parent
            par.children.insert(par.children.index(h) + 1, q); q.parent = par
    # step kickers repeat their number ('01 01'): one number is the step
    for k in main_el.find_all(cls='lb-card-trail__kicker'):
        spans = [c for c in k.children if not c.is_text]
        if len(spans) == 2 and re.sub(r'\D', '', _txt(spans[0])) == re.sub(r'\D', '', _txt(spans[1])):
            spans[1].remove()
    # the real product beside the hero
    key = PAGE_SHOTS.get(p)
    if hero is not None and key:
        content = hero.find(cls='page-hero__content')
        box = content.parent if content is not None else None
        if box is not None and box.find(cls='pg-app') is None:
            box.add_class('pg-hero-split')
            box.append(dom.raw(shot_figure(page, key))[0])


# ---- council copy edits (product, solutions, Sage, pricing): typos, leaked notes, one set of evidence words,
# jargon spelled out once, US spelling ---------------------------------------------------------------------
STATE_WORDS = [
    ('Every claim is marked claimed, corroborated, unsupported or contradicted, and the label matches the evidence.',
     'Every claim is labeled Backed by evidence, Evidence disagrees, Evidence inconclusive or No evidence found, and the label matches the evidence.'),
    ('Each claim shows its status: claimed, corroborated, unsupported or contradicted.',
     'Each claim shows one of four labels, from Backed by evidence to No evidence found.'),
    ('Claim status is claimed, unsupported, corroborated, and contradicted.',
     'Each claim is labeled Backed by evidence, Evidence disagrees, Evidence inconclusive or No evidence found.'),
    ('are marked corroborated.', 'are marked Backed by evidence.'),
    ('Its canonical status is claimed, unsupported, corroborated, and contradicted.',
     'It carries one of four labels: Backed by evidence, Evidence disagrees, Evidence inconclusive or No evidence found.'),
    ('carries a claim status of claimed, unsupported, corroborated, and contradicted,',
     'carries one of four labels (Backed by evidence, Evidence disagrees, Evidence inconclusive or No evidence found),'),
    ('Each claim is claimed, unsupported, corroborated or contradicted, set strictly from accepted evidence links.',
     'Each claim carries one of four evidence labels, set only from accepted evidence links.'),
]
PAGE_FIXES = {
    'capabilities/roadmap': [('Objectiive', 'Objective'),
        ('Timeline roadmap, cards can span', 'On a Timeline roadmap, cards can span'),
        ('Dispatchers did not appear in the plan in January; by February, the depot experience had a persona and a clearer case for future investment.',
         'The support team lead did not appear in the plan in January; by February, that role had a persona and a clearer case for future investment.'),
        ('Smart backlog & experiment execution', 'Versions, releases and the backlog'),
        ('Planning with Integrity', 'Roadmap'), ('organisation', 'organization'), ('artefacts', 'artifacts'),
        ('Customer feedback & opportunity discovery', 'Research that knows which decisions rest on it')],
    'capabilities/strategize': [('Experimenta', 'Experiments'), ('Solvio', 'Solveo'),
        ('Solving these customer problems potentially lead to the desired result.', 'Solving them can lead to the desired result.'),
        ('Nobody re-typed anything.', 'Nobody retyped anything.'),
        ('CSAT, medium complexity (bar ≥ 3.7)', 'CSAT (customer satisfaction), medium complexity (bar ≥ 3.7)'),
        ('Live visual map connecting user research directly to sprint tickets.', 'One map that links user research to sprint tickets.'),
        ('Smart backlog & experiment execution', 'Versions, releases and the backlog'),
        ('Customer feedback & opportunity discovery', 'Research that knows which decisions rest on it')],
    'capabilities/discover': [('[Month]', 'Later'), ('recognised', 'recognized'),
        ('Larger teams reported auto-sent replies reaching enterprise customers without a', 'Larger teams reported auto-sent replies reaching enterprise customers.')],
    'capabilities/integrations': [('directly from the the product tree.', 'from the product tree.'),
        ('Your AI Agents can add context (or artifacts) directly to the product tree.', 'Your AI agents can add context and items to the product tree.'),
        ('the default corpus at most scale-ups', 'where most scale-ups keep their docs, decks and research'),
        ('The document corpus for Microsoft-stack teams', 'Where Microsoft-stack teams keep their documents'),
        ('prioritisation', 'prioritization'), ('Linear Issues as User Stories', 'Linear issues as user stories'),
        ('Feedback Widget', 'Feedback widget'), ('The Product Admin connects', 'A product admin connects'),
        ('The  Product Admin connects', 'A product admin connects'), ('NATIVE', 'Native'),
        ('Three ways to bring in your data and evidence, wherever it lives.', 'Bring in your data and evidence, wherever it lives.'),
        ('01 · built and maintained by us', 'Built and maintained by us'), ('02 · for AI, in both directions', 'For AI, in both directions'),
        ('03 · for everything else', 'For everything else'), ('04 · for your engineers ', 'For your engineers')],
    'capabilities/collaboration': [('summarise', 'summarize'),
        ('Full access to all product discovery features for 14 days', 'Full access to every capability for 14 days')],
    'capabilities/feedback': [('summarise', 'summarize'), ('comes round', 'comes around'), ('Generate Clusters', 'Generate clusters')],
    'capabilities/deliver': [('Backlog and prioritization', 'Deliver'),
        ('MVP, MVP+1, delightful, or names your team chooses', 'Pilot, Prove, Expand, Mature, or names your team chooses')],
    'capabilities': [('Plan versions like MVP and MVP+1,', 'Plan versions like Pilot and Prove,')],
    'solutions/product-leaders': [
        ('The role page should lead into concrete problems rather than repeat the same leadership message in different words.', 'Go deeper on the decision in front of you.'),
        ('The goal is not more reporting. It is a clearer view of', 'What you get is a clearer view of'),
        ('Product leadership is not just setting strategy. It is deciding', 'Product leaders decide')],
    'solutions/product-ops': [('The role page should lead into concrete problems.', 'Start from the problem you’re solving.'),
        ('The value is not another standardized workflow. It is a common structure', 'Shorter Loop gives teams a common structure')],
    'solutions/product-teams': [('The issue is often not communication volume. It is that', 'Usually the problem is that')],
    'solutions/product-managers': [(' The benefit is not just personal organization.', ''), ('The benefit is not just personal organization. ', '')],
    'solutions/connect-customer-evidence-to-decisions': [('The useful unit is not a pile of feedback. It is the relationship', 'What matters is the relationship')],
    'solutions/make-better-product-investments': [('The investment case is not a separate workflow. It is assembled from', 'The investment case is built from')],
    'solutions/data-led': [('Behaviour', 'Behavior')],
    'solutions/product-led-growth': [('favour', 'favor'), ('NPS comments', 'Net Promoter Score (NPS) comments')],
    'solutions/product-agencies': [('Agree the outcome', 'Agree on the outcome')],
    'solutions/enterprise-led': [('QBR notes', 'quarterly business review (QBR) notes')],
    'solutions/engineering-led': [('your RFCs', 'your RFCs (requests for comments)')],
    'solutions/sales-led': [('sales-led organizations—and how to fix it. A guide for product leaders', 'sales-led organizations, and how to fix it. A guide for product leaders.')],
    'product-management': [('Agree what you expect', 'Agree on what you expect')],
    'labs/forecast-wiz': [('No signup. Nothing to install. Runs in your browser.', 'No account or password: verify your email once. Nothing to install. Runs in your browser.')],
    'labs': [('with no account and no email gate on the result.', 'with no account and no password. You verify your email once, and the result is yours.')],
    'sage': [('Explore a live workspace without signing up, or start a trial with your own documents.', 'Book a demo to see a live workspace, or start a trial with your own documents.'),
             ('Grounded in your evidence · Auditable · ', 'Grounded in your evidence and auditable.'), ('“I don’t know”.', '“I don’t know.”')],
    'pricing': [('and hope you upgrade', 'and hope you upgrade.'), (' Bring Dave.', ''), ('Bring Dave. ', ''),
        ('organisation', 'organization'), ('Start your 14 day trial', 'Start free trial'), ('unlock a feature', 'get a feature')],
}
ROLE_TEMPLATE_LINE = ' Over time, that shows up in the product.'


def page_fixes(main_el, page):
    p = page.strip('/')
    fixes = STATE_WORDS + PAGE_FIXES.get(p, [])
    for t in main_el.iter():
        if not t.is_text or _protected(t.parent):
            continue
        for o, n in fixes:
            if o in t.text:
                t.text = t.text.replace(o, n)
        if ROLE_TEMPLATE_LINE in t.text:
            t.text = t.text.replace(ROLE_TEMPLATE_LINE, '')
        if t.text.strip() == '[Month]':
            t.text = 'Later'
    if p == 'capabilities/integrations':
        h = main_el.find(lambda n: n.tag == 'h3' and _txt(n).strip() == 'MCP' and n.closest(lambda m: m.has_class('ip-path')) is not None)
        if h is not None:
            h.children[0].text = 'MCP (Model Context Protocol)'


# ---- one set of action words: "Start free trial" (sign up) and "Book a demo" (the call), trial first ------------
TRIAL_WORDS = {'start your free trial', 'start free', 'start a trial', 'start the trial', 'start a 14-day trial',
               'start the challenge', 'see sage in action', 'see how it works', 'start your 14 day trial', 'start free trial'}
DEMO_WORDS = {'explore the demo', 'book a walkthrough', 'request a demo', 'try it on our demo data', 'explore the example',
              'explore the strategy demo', 'get started', 'book a demo'}


def _set_label(a, label):
    for c in list(a.children):
        if c.is_text:
            c.remove()
    a.children = [c for c in a.children if not c.is_text and c.tag in ('svg', 'img', 'span') and not _txt(c)]
    t = dom.Node(None, None, label)
    a.children.insert(0, t); t.parent = a


def cta_labels(main_el, page):
    demo = _rel(page) + 'demo/index.html'
    for a in main_el.find_all(tag='a'):
        if _protected(a):
            continue
        href = a.attrs.get('href', '')
        label = re.sub(r'\s+', ' ', _txt(a)).strip()
        low = label.lower().rstrip(' →>-').replace('-&gt;', '').strip()
        if 'register' in href and low in TRIAL_WORDS:
            _set_label(a, 'Start free trial')
        elif ('demo/' in href or 'contact/' in href) and low in DEMO_WORDS:
            a.attrs['href'] = demo
            for k in ('target', 'rel', 'data-w2-ext'):
                a.attrs.pop(k, None)
            _set_label(a, 'Book a demo')
        elif low == 'watch sage answer a revenue question':
            _set_label(a, 'See Sage in action')
        elif re.search(r'(→\s*){2,}$|-&gt;$', label):
            _set_label(a, re.sub(r'(\s*→)+$|\s*-&gt;$', '', label))
    # in a row of buttons: no repeats, the trial first and primary
    for box in {id(a.parent): a.parent for a in main_el.find_all(lambda n: n.tag == 'a' and n.has_class('btn'))}.values():
        if box is None or _protected(box):
            continue
        btns = [c for c in box.children if not c.is_text and c.tag == 'a' and c.has_class('btn')]
        seen = set()
        for b in btns:
            k = (_txt(b).strip(), b.attrs.get('href'))
            if k in seen:
                b.remove()
            seen.add(k)
        btns = [c for c in box.children if not c.is_text and c.tag == 'a' and c.has_class('btn')]
        trial = [b for b in btns if _txt(b).strip() == 'Start free trial']
        other = [b for b in btns if _txt(b).strip() == 'Book a demo']
        if trial and other and box.children.index(other[0]) < box.children.index(trial[0]):
            t, o = trial[0], other[0]
            ti, oi = box.children.index(t), box.children.index(o)
            box.children[ti], box.children[oi] = o, t
            tc, oc = t.attrs.get('class', ''), o.attrs.get('class', '')
            if 'btn--primary' in oc and 'btn--primary' not in tc:
                t.attrs['class'], o.attrs['class'] = oc, tc


# ---- jargon spelled out the first time a page uses it (in running text, never in headings or controls) -----------
JARGON = [('MCP', 'Model Context Protocol'), ('ARR', 'annual recurring revenue'), ('MRR', 'monthly recurring revenue'),
          ('NPS', 'Net Promoter Score'), ('RICE', 'reach, impact, confidence, effort'), ('CSAT', 'customer satisfaction'),
          ('QBR', 'quarterly business review'), ('QBRs', 'quarterly business reviews'), ('OKRs', 'objectives and key results'),
          ('OKR', 'objectives and key results'), ('PLG', 'product-led growth'), ('RFCs', 'requests for comments')]


def jargon(main_el):
    full = _txt(main_el)
    for short, long in JARGON:
        if long.lower() in full.lower():
            continue  # already explained somewhere on the page
        pat = re.compile(r'(?<![\w(])%s(?![\w)-])(?!\s*\()' % re.escape(short))
        for t in main_el.iter():
            if not t.is_text or _protected(t.parent) or t.parent is None:
                continue
            if t.parent.closest(lambda n: n.tag in ('h1', 'h2', 'h3', 'h4', 'a', 'button', 'th', 'code', 'script', 'style', 'figcaption', 'label')) is not None:
                continue
            if t.parent.closest(lambda n: n.tag in ('p', 'li', 'td', 'dd')) is None:
                continue
            m = pat.search(t.text)
            if m:
                after = t.text[m.end():m.end() + 120].lower()
                if all(w in after for w in re.findall(r'[a-z]{3,}', long.lower())):
                    break  # the sentence spells it out already ("RICE scoring (Reach × Impact × …)")
                t.text = t.text[:m.end()] + ' (' + long + ')' + t.text[m.end():]
                full = long  # done for this one
                break


# ---- accessibility council: tables as labelled regions with row headers, no skipped heading levels,
# links that open a new tab say so --------------------------------------------------------------------------
def a11y_markup(main_el):
    for wrap in main_el.find_all(cls='lb-table-wrap'):
        if _protected(wrap):
            continue
        prev = None
        for n in main_el.iter():
            if n is wrap:
                break
            if not n.is_text and n.tag in ('h2', 'h3'):
                prev = n
        wrap.attrs.setdefault('role', 'region')
        wrap.attrs.setdefault('tabindex', '0')
        wrap.attrs.setdefault('aria-label', _txt(prev).strip() if prev is not None else 'Table')
        heads = []
        thead = wrap.find(tag='thead')
        if thead is not None:
            heads = [_txt(c).strip() for c in thead.find_all(lambda n: n.tag in ('th', 'td'))]
        if len(heads) >= 4:
            wrap.add_class('pg-table-stack')
            for tr in wrap.find_all(tag='tr'):
                if tr.closest(lambda n: n.tag == 'thead') is not None:
                    continue
                for i, c in enumerate([c for c in tr.children if not c.is_text]):
                    if i < len(heads) and heads[i]:
                        c.attrs['data-label'] = heads[i]
        for tr in wrap.find_all(tag='tr'):
            cells = [c for c in tr.children if not c.is_text]
            if cells and cells[0].tag == 'td' and tr.closest(lambda n: n.tag == 'thead') is None:
                kids = [c for c in cells[0].children if not (c.is_text and not c.text.strip())]
                if len(kids) == 1 and not kids[0].is_text and kids[0].tag in ('strong', 'b'):
                    cells[0].tag = 'th'
                    cells[0].attrs['scope'] = 'row'
    last = 1
    for h in main_el.find_all(lambda n: n.tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6')):
        if _protected(h):
            continue
        lvl = int(h.tag[1])
        if lvl > last + 1:
            h.attrs['aria-level'] = str(last + 1)
            lvl = last + 1
        last = lvl
    for a in main_el.find_all(lambda n: n.tag == 'a' and n.attrs.get('target') == '_blank'):
        if _protected(a):
            continue
        if 'new tab' in (_txt(a) + a.attrs.get('aria-label', '')).lower():
            continue
        if a.attrs.get('aria-label'):
            a.attrs['aria-label'] += ' (opens in a new tab)'
        else:
            a.append(dom.raw('<span class="sr-only"> (opens in a new tab)</span>')[0])


# ---- solutions pages: card walls become ruled rows and a stepper, the framed limits card becomes plain text,
# and a second real screen sits in the middle of the page ------------------------------------------------------
SECOND_SHOTS = {
    'solutions/product-managers': 'assumptions', 'solutions/product-leaders': 'dashboard', 'solutions/product-ops': 'roadmap',
    'solutions/product-teams': 'strategy-tree', 'solutions/product-agencies': 'assumptions', 'solutions/founder-led': 'experiment-doc',
    'solutions/sales-led': 'library', 'solutions/data-led': 'experiments', 'solutions/delivery-led': 'experiment-doc',
    'solutions/engineering-led': 'prd-doc', 'solutions/enterprise-led': 'feedback', 'solutions/product-led-growth': 'feedback',
    'solutions/connect-customer-evidence-to-decisions': 'library', 'solutions/keep-strategy-connected-to-delivery': 'roadmap',
    'solutions/know-what-changed-after-you-shipped': 'versions', 'solutions/make-better-product-investments': 'assumptions',
}


def _drop_class(n, *names):
    n.attrs['class'] = ' '.join(c for c in n.attrs.get('class', '').split() if c not in names)


def solutions_layout(main_el, page):
    p = page.strip('/')
    if not p.startswith('solutions/'):
        return
    for grid in main_el.find_all(cls='sol-card-grid'):
        if _protected(grid):
            continue
        _drop_class(grid, 'pg-cells')
        grid.add_class('pg-rows')
        for art in [c for c in grid.children if not c.is_text]:
            _drop_class(art, 'card')
            for k in art.find_all(lambda n: n.has_class('meta--upper') or (
                    n.tag in ('p', 'span') and re.match(r'\s*\d{1,2}\s*·', _txt(n)) and len(_txt(n)) < 40)):
                k.remove()
    for stack in main_el.find_all(cls='sol-numbered-stack'):
        _drop_class(stack, 'pg-cells')
        stack.add_class('pg-steps')
        for art in [c for c in stack.children if not c.is_text]:
            _drop_class(art, 'card')
    for card in main_el.find_all(cls='sol-limit-card'):
        _drop_class(card, 'card')
        card.add_class('pg-plain')
    # role pages: the block of links into the job pages repeats the menu; the menu already has them
    for sec in [c for c in main_el.children if not c.is_text and c.tag == 'section']:
        links = sec.find_all(lambda n: n.tag == 'a' and _txt(n).strip() == 'Explore this goal')
        if len(links) >= 2 and not _protected(sec):
            sec.remove()
    key = SECOND_SHOTS.get(p)
    secs = [c for c in main_el.children if not c.is_text and c.tag == 'section' and not c.has_class('page-hero')
            and not c.has_class('hs-cta')]
    if key and len(secs) >= 3:
        sec = secs[2]
        box = sec.find(cls='container') or sec
        head = box.find(lambda n: n.has_class('pg-head') or n.has_class('section-header') or n.has_class('lb-header'))
        fig = dom.raw(shot_figure(page, key, 'pg-app pg-app--wide', 'lazy'))[0]
        if head is not None and head.parent is not None:
            par = head.parent
            i = par.children.index(head)
            par.children.insert(i + 1, fig); fig.parent = par
        else:
            box.append(fig)


# ---- every page ends on one closing band: a heading, one line, "Start free trial" and "Book a demo" ------------
NO_CLOSING = ('design-partner', 'demo', 'contact', 'access', 'booking-confirmation', 'privacy-policy', 'terms-and-conditions')
CLOSINGS = {
    'capabilities/integrations': ('Connect the tools you already use.', 'Start with one source. Sage reads what arrives and checks your claims against it.'),
    'product-integrity': ('See product integrity in your own product.', 'Bring the evidence you already have. Sage shows what it supports, what it contradicts and what it never covered.'),
    'product-integrity-architecture': ('See what stands behind your next decision.', 'Bring the evidence you already have. Sage shows what it supports, what it contradicts and what it never covered.'),
    'product-management': ('Run your next product decision in Shorter Loop.', 'Decide what to build, why it matters, and whether it worked, with the evidence attached.'),
    'security': ('Questions about security or data?', 'Book a demo and we will walk your security team through it, or start a trial with your own data.'),
    'failure-ontology': ('Catch these failures before they ship.', 'Shorter Loop checks the claims behind each decision against your customer evidence.'),
}
DEFAULT_CLOSING = ('Check your next product decision against the evidence.', 'Free 14-day trial. No credit card required.')
REGISTER = 'https://app.shorterloop.com/register'


def _buttons(page, demo_primary=False):
    return ('<a href="%s" class="btn btn--primary" target="_blank" rel="noopener noreferrer" data-w2-ext="">Start free trial'
            '<span class="sr-only"> (opens in a new tab)</span></a><a href="%sdemo/index.html" class="btn btn--secondary">Book a demo</a>'
            % (REGISTER, _rel(page)))



def app_fields(main_el):
    """Every control in <main> takes the Angular app's field look (web2.css "appfields",
    components.js selects); a label stops typing its own asterisk when its control is required,
    because the stylesheet draws it, as the app does. <main> keeps its markup: security.py finds it."""
    # lead-capture forms (guides, white papers) came with placeholders for labels: a visible label,
    # an id, a name and autofill for each; a privacy box you must tick, said as an error under it
    names = {'First Name': ('First name', 'given-name'), 'Last Name': ('Last name', 'family-name'),
             'Work Email': ('Work email', 'email')}
    for k, form in enumerate(main_el.find_all(cls='lead-capture__form')):
        for i, inp in enumerate(form.find_all(tag='input', cls='lead-capture__input')):
            lab, auto = names.get(inp.attrs.get('aria-label', ''), ('', ''))
            if not lab:
                continue
            fid = 'lead%d-%d' % (k, i)
            del inp.attrs['aria-label']
            inp.attrs.update({'id': fid, 'name': auto.replace('-', '_') if auto != 'email' else 'work_email', 'autocomplete': auto})
            if inp.attrs.get('placeholder') in ('Jane', 'Smith'):
                del inp.attrs['placeholder']
            inp.parent.insert(inp.parent.children.index(inp), dom.raw('<label for="%s">%s</label>' % (fid, lab))[0])
        boxes = form.find_all(pred=lambda n: n.tag == 'input' and n.attrs.get('type') == 'checkbox')
        for i, cb in enumerate(boxes[:2]):
            cb.attrs.setdefault('name', ('email_consent', 'privacy_consent')[i])
        if len(boxes) > 1:
            boxes[1].attrs['required'] = ''
            boxes[1].attrs['data-w2-msg'] = 'Agree to the Privacy Policy and Terms to continue.'
        btn = form.find(tag='button')
        if btn is not None:
            btn.attrs.pop('disabled', None)
            for t in btn.iter():
                if t.is_text:
                    t.text = {'Send to My Email': 'Send it to my email', 'Download Free': 'Download free'}.get(t.text.strip(), t.text)
    req = {n.attrs.get('id') for n in main_el.find_all(
        pred=lambda n: n.tag in ('input', 'textarea', 'select') and 'required' in n.attrs and n.attrs.get('id'))}
    for lab in main_el.find_all(tag='label'):
        if lab.attrs.get('for') not in req:
            continue
        for t in reversed(list(lab.iter())):
            if t.is_text and (t.text or '').strip():
                if t.text.rstrip().endswith('*'):
                    t.text = t.text.rstrip()[:-1].rstrip()
                break

def standfirst_paragraphs(main_el):
    """A comparison standfirst written as lines joined by <br> becomes real paragraphs: a short line joins the one
    before it, a line ending in a colon joins the one after it."""
    text = lambda g: ''.join(n.text if n.is_text else _txt(n) for n in g).strip()
    for p in main_el.find_all(lambda n: n.tag == 'p' and n.has_class('cmp-standfirst')):
        if p.find(tag='br') is None:
            continue
        groups, cur = [], []
        for c in list(p.children):
            if c.tag == 'br':
                groups.append(cur)
                cur = []
            else:
                cur.append(c)
        groups.append(cur)
        merged = []
        for g in (g for g in groups if text(g)):
            if merged and (len(text(g)) < 40 or text(merged[-1]).endswith(':')):
                merged[-1] = merged[-1] + [dom.Node(None, None, ' ')] + g
            else:
                merged.append(g)
        if len(merged) < 2:
            continue
        news = []
        for g in merged:
            q = dom.Node('p', {'class': p.attrs.get('class', '')})
            for n in g:
                q.append(n)
            news.append(q)
        p.replace_with(*news)


def blog_empty(main_el, page):
    """An empty blog category points to the posts that exist instead of "Check back soon!"."""
    box = main_el.find(cls='blog-cat-empty')
    if box is None:
        return
    for c in list(box.children):
        c.remove()
    for n in dom.raw('<p>Nothing is filed under this topic yet. <a class="link-ember" href="%s">Read the latest posts</a>.</p>'
                     % (_rel(page) + 'blog/index.html')):
        box.append(n)
    count = main_el.find(cls='blog-cat-posts-count')
    if count is not None:
        count.remove()


def closing_band(main_el, page):
    p = page.strip('/')
    if p.startswith(NO_CLOSING) or p in NO_CLOSING:
        return
    close = main_el.find(lambda n: n.tag == 'section' and n.has_class('hs-cta'))
    if close is None:
        h, lede = CLOSINGS.get(p, DEFAULT_CLOSING)
        main_el.append(dom.raw(
            '<section class="hs hs-cta pg-close"><div class="hs__inner"><div class="hs-card hs-cta__card"><div class="hs-cta__text">'
            '<h2 class="hs__title">%s</h2><p class="lead hs__lede">%s</p></div><div class="hs-cta__act"><div class="cap-final-cta-buttons">%s'
            '</div></div></div></div></section>' % (h, lede, _buttons(page)))[0])
        return
    for eb in close.find_all(cls='eyebrow'):
        eb.remove()
    if close.find(tag='form') is not None:
        return  # a newsletter band: the form is the action
    if close.find(lambda n: n.tag == 'a' and 'register' in n.attrs.get('href', '')) is None:
        act = close.find(cls='hs-cta__act')
        if act is not None:
            box = act.find(lambda n: n.tag == 'div') or act
            for a in box.find_all(lambda n: n.tag == 'a' and n.has_class('btn')):
                a.remove()
            for n in dom.raw(_buttons(page)):
                box.append(n)


# ---- long page titles: ten words or so, the words they lose move to the line under them --------------------------
H1_REWRITES = {
    'about-us': ('Keep what you believe tied to what you can prove.',
                 'We built Shorter Loop because smart teams kept losing the thread between what they believed and what they could still prove.'),
    'product-integrity-high-performing-organizations': ('Strong product organizations already practice parts of Product Integrity.',
                                                        'Most of them do not call it that.'),
    'product-management': ('Product management: what to build, why, and whether it worked.', None),
    'capabilities/collaboration': ('Write with people and agents, then <span class="text-ember">check what it claims.</span>', None),
}


def short_h1(main_el, page):
    p = page.strip('/')
    if p not in H1_REWRITES:
        return
    h1 = main_el.find(tag='h1')
    if h1 is None:
        return
    new, lede = H1_REWRITES[p]
    for c in list(h1.children):
        c.remove()
    for n in dom.raw(new):
        h1.append(n)
    if lede:
        lead = h1.parent.find(cls='page-hero__lead') if h1.parent is not None else None
        para = dom.raw('<p>%s</p>' % lede)[0]
        if lead is not None:
            lead.children.insert(0, para); para.parent = lead
        else:
            par = h1.parent
            par.children.insert(par.children.index(h1) + 1, para); para.parent = par
    # product management: the real product beside its own section on product integrity
    if p == 'product-management':
        h = main_el.find(lambda n: n.tag == 'h2' and _txt(n).startswith('Product integrity connects decisions'))
        if h is not None:
            nxt = h
            sib = [c for c in h.parent.children if not c.is_text]
            i = sib.index(h)
            if i + 1 < len(sib) and sib[i + 1].tag == 'p':
                nxt = sib[i + 1]
            fig = dom.raw(shot_figure(page, 'strategy-tree', 'pg-app pg-app--wide', 'lazy'))[0]
            par = nxt.parent
            par.children.insert(par.children.index(nxt) + 1, fig); fig.parent = par


def apply(page, main_el):
    main_el.add_class('pg')
    if page.strip('/') == 'product-management':
        product_management(main_el)
    if page.strip('/') == 'shorter-loop-alternatives':
        alternatives_page(main_el)
    if page.strip('/') == 'capabilities/integrations':
        integration_logos(main_el, page)
    if page.strip('/').startswith('blog/authors/'):
        author_page(main_el, page)
    if page.strip('/') == 'about-us':
        about_page(main_el, page)
        about_layout(main_el, page)
    if page.strip('/').startswith('blog/'):
        blog_post(main_el, page)
    if page.strip('/') == 'blog':
        blog_index(main_el)
    if page.strip('/').split('/')[0] == 'blog':
        category_names(main_el)
    if page.strip('/') in LABS_TOOLS:
        labs_tool(main_el, page)
    if page.strip('/') == 'demo':
        demo_page(main_el, page)
    if page.strip('/') in LEGAL_PAGES:
        legal_page(main_el, page.strip('/'))
    if page.strip('/') == 'pricing':
        pricing_page(main_el)
    if page.strip('/') == 'shorter-loop-return-on-investment':
        roi_page(main_el)
    if page.strip('/') == 'white-papers':
        white_papers_index(main_el)
    if page.strip('/') == 'resources':
        resources_page(main_el)
    if page.strip('/') == 'org-chart':
        org_chart(main_el)
    if page.strip('/') == 'capabilities':
        capabilities_index(main_el)
    if page.strip('/') == 'booking-confirmation':
        booking_confirmation(main_el, page)
    walkthroughs(main_el, page)
    product_pages(main_el, page)
    solutions_layout(main_el, page)
    text_runs(main_el)
    chips(main_el)
    number_eyebrows(main_el)
    mail_marks(main_el)
    list_repeats(main_el)
    caps_lines(main_el)
    empty_paras(main_el)
    link_spaces(main_el)
    dup_tables(main_el)
    claim_embeds(main_el)
    hero_badges(main_el)
    paragraphs(main_el)
    hero = main_el.find(cls='wpp-hero')
    if hero is not None and hero.find(cls='wpp-hero-label') is None:
        kind = {'guides': 'Guide', 'white-papers': 'White paper'}.get(page.strip('/').split('/')[0])
        if kind:
            hero.insert(0, dom.Node('span', {'class': 'wpp-hero-label'}))
            hero.children[0].append(dom.Node(None, text=kind))
    closing(main_el)
    closing_band(main_el, page)
    form_splits(main_el)
    bands(main_el)
    heads(main_el)
    cells(main_el)
    labels(main_el)
    headings(main_el, page)
    caps_labels(main_el)
    apostrophes(main_el)
    text_fixes(main_el, page)
    page_fixes(main_el, page)
    short_h1(main_el, page)
    cta_labels(main_el, page)
    jargon(main_el)
    a11y_markup(main_el)
    legal_mail(main_el)
    blog_empty(main_el, page)
    standfirst_paragraphs(main_el)
    app_fields(main_el)
    if page.strip('/') == 'design-partner':
        from . import partner
        partner.design_partner(main_el, page)
    if page.strip('/').startswith('white-papers/sales-led-discovery'):
        from . import paper
        paper.sales_led(main_el, page)
    if page.strip('/') == 'capabilities/discover':
        from . import discover
        discover.discover(main_el, page)
    trust_ticks(main_el)
    redesign(page, main_el)


def trust_ticks(main_el):
    """The copy types a tick after the drawn one (<span class="cap-trust-check">✓</span>✓ No credit card…): keep one."""
    for s in main_el.find_all(cls='cap-trust-check'):
        par = s.parent
        if par is None:
            continue
        i = par.children.index(s)
        nxt = par.children[i + 1] if i + 1 < len(par.children) else None
        if nxt is not None and nxt.is_text and nxt.text.lstrip().startswith('✓'):
            nxt.text = nxt.text.lstrip()[1:].lstrip()


# Pages laid out again, one module per family (tools/w2/redesign/<module>.py, each with build(main_el, page)).
# A module's own stylesheet is assets/css/pages/<module>.css, linked from the top of <main>. A module that fails
# leaves the page as it was and says so, so one unfinished redesign never stops the build.
REDESIGN = {
    'capabilities/strategize': 'caps', 'capabilities/roadmap': 'caps', 'capabilities/deliver': 'caps',
    'capabilities/collaboration': 'caps2', 'capabilities/integrations': 'caps2', 'sage': 'caps2',
    'solutions/product-ops': 'roles', 'solutions/product-leaders': 'roles', 'solutions/product-managers': 'roles',
    'solutions/product-teams': 'roles',
    'solutions/make-better-product-investments': 'outcomes', 'solutions/connect-customer-evidence-to-decisions': 'outcomes',
    'solutions/keep-strategy-connected-to-delivery': 'outcomes', 'solutions/know-what-changed-after-you-shipped': 'outcomes',
    'solutions/sales-led': 'gtm', 'solutions/enterprise-led': 'gtm', 'solutions/founder-led': 'gtm',
    'solutions/product-led-growth': 'gtm', 'solutions/engineering-led': 'gtm',
    'product-integrity': 'integrity', 'product-decision-failure-modes': 'integrity',
    'product-integrity-high-performing-organizations': 'integrity', 'failure-ontology': 'integrity', 'org-chart': 'integrity',
    'booking-confirmation': 'booking',
    'demo': 'convert', 'pricing': 'pricing', 'how-you-work': 'convert',
    'product-management': 'calc', 'shorter-loop-return-on-investment': 'calc', 'labs/forecast-wiz': 'calc',
    'about-us': 'company', 'terms-and-conditions': 'company', 'privacy-policy': 'company',
    # round 2 (owner, 2026-12-13): the thin pages
    'compare': 'compare', 'shorter-loop-alternatives': 'compare', 'jira-product-discovery-alternative': 'compare',
    'asana-alternative': 'compare', 'aha-alternative': 'compare', 'productboard-alternative': 'compare',
    'claude-shorter-loop-alternative': 'compare',
    'solutions/data-led': 'gtm', 'solutions/delivery-led': 'gtm', 'solutions/product-agencies': 'gtm',
    'sales-led-teams': 'gtm',
    'capabilities': 'hubs', 'product-integrity-architecture': 'hubs', 'break-even': 'hubs',
    'labs': 'library', 'labs/ost-app': 'library', 'labs/career-os': 'library', 'labs/strategy-prompts': 'library',
    'resources': 'library', 'guides': 'library', 'white-papers': 'library', 'blog': 'library',
    'blog/authors': 'library', 'blog/authors/dinesh-rawat': 'library', 'blog/authors/kinshuk-kale': 'library',
    'blog/categories/continuous-discovery': 'library', 'blog/categories/industry-perspectives': 'library',
    'blog/categories/product-leadership': 'library', 'blog/categories/shorter-loop': 'library',
    'blog/categories/strategy-prioritization': 'library',
}


def redesign(page, main_el):
    import importlib
    import os
    import sys
    import traceback
    name = REDESIGN.get(page.strip('/'))
    if not name or not os.path.exists(os.path.join(os.path.dirname(__file__), 'redesign', name + '.py')):
        return
    try:
        mod = importlib.import_module('w2.redesign.' + name)
        if not hasattr(mod, 'build'):
            return
        done = mod.build(main_el, page)
    except Exception:
        print('redesign %s failed on %s; the page keeps its old layout:' % (name, page), file=sys.stderr)
        traceback.print_exc()
        return
    css = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                       'assets', 'css', 'pages', name + '.css')
    if done is not False and os.path.exists(css):
        rel = '../' * len([p for p in page.strip('/').split('/') if p])
        main_el.insert(0, dom.raw('<link rel="stylesheet" href="%sassets/css/pages/%s.css">' % (rel, name))[0])
