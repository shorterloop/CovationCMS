"""Touches that change how a piece looks, never what it says.

- Emoji used as icons become the app's line icons, or colour dots for the AI providers, with the
  emoji's meaning kept for screen readers where it carried one.
- Pieces the copy reveals with a script when they scroll into view show their finished state.
"""
import os
import re

from . import dom
from . import icons as I

EMOJI_ICONS = {'✅': 'check-circle', '💡': 'lightbulb', '📈': 'trending-up', '🎯': 'target', '⚡': 'zap', '⚠': 'alert-triangle'}
PROVIDER_DOTS = {'🟣': 'plum', '🟢': 'green', '🔵': 'blue', '🟠': 'orange'}

# class names the copy's scripts add to show a piece once it has played or come into view
REVEALED = {
    'sage-step': 'is-shown', 'sage-answer': 'is-shown', 'sage-expand': 'is-shown',
}


def _emoji(main, icons):
    for t in list(main.iter()):
        if not t.is_text or not t.text:
            continue
        s = t.text.replace('️', '')
        if not any(e in s for e in list(EMOJI_ICONS) + list(PROVIDER_DOTS)):
            continue
        parts = re.split('(' + '|'.join(map(re.escape, list(EMOJI_ICONS) + list(PROVIDER_DOTS))) + ')', s)
        nodes = []
        for p in parts:
            if p in EMOJI_ICONS:
                nodes.extend(dom.raw(I.svg(icons, EMOJI_ICONS[p], 'i w2-emoji-icon')))
            elif p in PROVIDER_DOTS:
                nodes.extend(dom.raw('<span class="w2-dot w2-dot--%s" aria-hidden="true"></span>' % PROVIDER_DOTS[p]))
            elif p:
                nodes.append(dom.Node(None, text=p))
        t.replace_with(*nodes)


def _revealed(main):
    for n in main.elements():
        for c, add in REVEALED.items():
            if n.has_class(c):
                n.add_class(add)
    for n in main.find_all(cls='sage-live'):
        n.children = []
        n.append(dom.text('answered'))


def _nested_main(main):
    # one <main> per page: the copy's widgets that call their own part <main> become plain blocks
    for n in main.find_all(tag='main'):
        if n is not main:
            n.tag = 'div'


MEDIA = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'assets', 'media')
_SIZES = {}


def _size(src):
    name = os.path.basename(src.split('#')[0].split('?')[0])
    if name in _SIZES:
        return _SIZES[name]
    wh = None
    try:
        from PIL import Image
        with Image.open(os.path.join(MEDIA, name)) as im:
            wh = im.size
    except Exception:
        m = re.search(r'-(\d{2,5})x(\d{2,5})(?:-|\.)', name)
        if m:
            wh = (int(m.group(1)), int(m.group(2)))
    _SIZES[name] = wh
    return wh


# videos the copy streams from Shorter Loop's servers as mp4. The owner put them on YouTube (2026-12-14): each
# <video> becomes the site's YouTube player (videos.py), which starts by itself, muted, while it is in view.
EMBEDS = {
    'https://cdn.shorterloop.com/website-videos/straetegize-overview.mp4': 'NL6EwIf9ZkA',
    'https://collateral.shorterloop.com/website-videos/9ef0cf73-f9b8-43e8-93c2-1aebf3a6212a/'
    'd041c8f8-b161-418b-806a-ebd233c21fd9.mp4': '5OFy25_LIgo',
}


def local_videos(main, rel):
    """rel(path) gives the path from the page to a file in web2. A <video> the copy streams from EMBEDS is swapped
    for the YouTube player; video.js comes with it (videos.write adds the script to any page with a player)."""
    from . import dom, videos
    up = rel('index.html')[:-len('index.html')]
    for n in list(main.elements()):
        if n.tag != 'video':
            continue
        src = n.attrs.get('src') or next((c.attrs.get('src') for c in n.elements() if c.tag == 'source'), None)
        if src not in EMBEDS:
            continue
        label = n.attrs.get('aria-label') or None
        n.replace_with(*dom.raw(videos.player(EMBEDS[src], up, featured=True, auto=True, title=label)))


def img_sizes(main):
    """Run after the media are copied and the sources point at them."""
    # an image with no size is 0px tall until it loads, so a lazy one never comes into view
    # and the layout jumps when it does: give each its own width and height
    for n in main.find_all(tag='img'):
        a = n.attrs
        if a.get('width') and a.get('height'):
            continue
        src = a.get('src') or ''
        if 'assets/media/' not in src or src.endswith('.svg'):
            continue
        wh = _size(src)
        if wh:
            a['width'], a['height'] = str(wh[0]), str(wh[1])


def _controls(state):
    return [n for n in state.elements() if n.tag == 'button']


def _state_zero(main):
    """The harvest reached each state by a click from the first one, so in every other state the
    control that leads back to the first carries no target. It is the one sibling of the other
    controls that has none: give it data-w2-go="0"."""
    for box in main.find_all(cls='w2-states'):
        states = [c for c in box.element_children() if 'data-w2-state' in c.attrs]
        if len(states) < 2:
            continue
        lists = [_controls(st) for st in states]
        if len({len(x) for x in lists}) != 1:
            continue
        for i in range(len(lists[0])):
            if any('data-w2-go' in x[i].attrs for x in lists):
                continue
            ok = True
            for x in lists:
                b = x[i]
                sib = [c for c in b.parent.element_children() if c.tag == 'button']
                if not any('data-w2-go' in c.attrs for c in sib):
                    ok = False
                    break
                if sum(1 for c in sib if 'data-w2-go' not in c.attrs and c is not b) > 1:
                    ok = False
                    break
            if not ok:
                continue
            for x in lists:
                x[i].attrs['data-w2-go'] = '0'


def _copy_link(main):
    # the share menu's "Copy Link" copies the page's address on shorterloop.com
    for b in main.find_all(tag='button', cls='share-popup-option'):
        if b.text_content().strip() == 'Copy Link':
            b.attrs['type'] = 'button'
            b.attrs['data-w2-copy-link'] = ''
            for t in list(b.children):
                if t.is_text and t.text.strip():
                    span = dom.el('span', {'data-w2-copy-label': ''})
                    span.append(dom.Node(None, text=t.text))
                    t.replace_with(span)


# a card that points to a part of its page the copy does not have goes where the site sends developers
DANGLING = {'#api': 'https://help.shorterloop.com'}


def _share(page, main):
    """The blog's share buttons: X and LinkedIn open the share page for the post's address on
    shorterloop.com, as they do there; Copy link copies that address."""
    from urllib.parse import quote
    h1 = main.find(tag='h1')
    title = h1.text_content().strip() if h1 else ''
    url = quote('https://shorterloop.com' + page, safe='')
    for box in main.find_all(cls='blog-share-buttons'):
        for b in box.find_all(tag='button', cls='blog-share-btn'):
            label = b.attrs.get('aria-label', '')
            if 'X (Twitter)' in label or 'LinkedIn' in label:
                b.tag = 'a'
                b.attrs['href'] = ('https://twitter.com/intent/tweet?url=%s&text=%s' % (url, quote(title, safe=''))
                                   if 'Twitter' in label else 'https://www.linkedin.com/sharing/share-offsite/?url=' + url)
                b.attrs['target'] = '_blank'
                b.attrs['rel'] = 'noopener noreferrer'
                b.attrs['aria-label'] = label + ' (opens in a new tab)'
            elif label == 'Copy link':
                b.attrs['type'] = 'button'
                b.attrs['data-w2-copy-link'] = ''
                b.attrs['data-w2-copy-title'] = ''
                b.append(dom.raw('<span class="sr-only" data-w2-copy-label>Copy link</span>')[0])


def _dangling_downloads(page, main):
    """A "Download PDF" link to a part of the page that the copy does not have: it goes to the paper
    on shorterloop.com instead (docs/QA-REPORT.md)."""
    ids = {n.attrs.get('id') for n in main.elements() if n.attrs.get('id')}
    for a in main.find_all(tag='a'):
        h = a.attrs.get('href') or ''
        if h in DANGLING and h[1:] not in ids:
            a.attrs['href'] = DANGLING[h]
            a.attrs['target'] = '_blank'
            a.attrs['rel'] = 'noopener noreferrer'
            continue
        if h.startswith('#') and len(h) > 1 and h[1:] not in ids and 'download' in h.lower():
            a.attrs['href'] = 'https://shorterloop.com' + page
            a.attrs['target'] = '_blank'
            a.attrs['rel'] = 'noopener noreferrer'
            a.append(dom.raw('<span class="sr-only"> (opens shorterloop.com in a new tab)</span>')[0])


def _inline_styles(main):
    """A style sheet inside the content (a CMS embed) goes through the same scale as the copy's own
    stylesheets: sizes, spacing and radii on the app's tokens, no text under 12px."""
    from . import css as C
    for st in main.find_all(tag='style'):
        text = ''.join(c.text or '' for c in st.children if c.is_text)
        text = re.sub(r'^\s*<style[^>]*>', '', text)
        try:
            items = C.parse(text)
            C.transform(items, {})
            out = C.write(items)
        except Exception:
            continue
        st.children = []
        st.append(dom.Node(None, text=out))


def _field_names(main):
    """A field the copy names only by its placeholder (the newsletter boxes) gets an accessible name.

    A placeholder disappears as soon as someone types, and screen readers do not all read it."""
    fors = {l.attrs.get('for') for l in main.find_all(tag='label') if l.attrs.get('for')}
    for f in main.find_all(pred=lambda n: n.tag in ('input', 'select', 'textarea')):
        a = f.attrs
        if a.get('type') in ('hidden', 'submit', 'button', 'reset', 'image'):
            continue
        if a.get('aria-label') or a.get('aria-labelledby') or (a.get('id') and a.get('id') in fors):
            continue
        if f.closest(lambda n: n.tag == 'label'):
            continue
        if a.get('type') == 'email':
            a['aria-label'] = 'Email address'
            a.setdefault('autocomplete', 'email')
        elif a.get('placeholder'):
            a['aria-label'] = a['placeholder']


def apply(page, main, icons):
    _state_zero(main)
    _inline_styles(main)
    _copy_link(main)
    _share(page, main)
    _dangling_downloads(page, main)
    _nested_main(main)
    _emoji(main, icons)
    _revealed(main)
    _field_names(main)


# ---------------------------------------------------------------- nofollow on links that leave the site
_A = re.compile(r'<a\b[^>]*>', re.I)
_HREF = re.compile(r'\shref="(https?://[^"]+)"', re.I)
_REL = re.compile(r'\srel="([^"]*)"', re.I)
_HOST = re.compile(r'^https?://([^/:?#]+)', re.I)


def _external(url):
    h = (_HOST.match(url).group(1) if _HOST.match(url) else '').lower()
    return bool(h) and h != 'shorterloop.com' and not h.endswith('.shorterloop.com')


def nofollow(html):
    """Every link to another site carries rel="nofollow" (and noopener noreferrer when it opens a new
    tab). Links to shorterloop.com and its subdomains are left as they are. Runs on the whole page, so
    the header and footer are covered too."""
    def fix(m):
        tag = m.group(0)
        href = _HREF.search(tag)
        if not href or not _external(href.group(1)):
            return tag
        rel = _REL.search(tag)
        words = rel.group(1).split() if rel else []
        want = ['nofollow'] + (['noopener', 'noreferrer'] if 'target="_blank"' in tag else [])
        for w in want:
            if w not in words:
                words.append(w)
        if rel:
            return tag[:rel.start()] + ' rel="%s"' % ' '.join(words) + tag[rel.end():]
        return tag[:-1].rstrip('/') + ' rel="%s">' % ' '.join(words)
    return _A.sub(fix, html)
