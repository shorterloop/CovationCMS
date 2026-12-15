"""The home page's reviews, as a wall of evidence.

The copy of shorterloop.com shows its reviews as a ticker (each card twice, one card twice more). Here every
review appears once, as a card on a masonry wall beside a summary of the rating:

  - the summary: the G2 rating (the figure the hero quotes) and a link to every review on G2;
  - each card: the reviewer's photo (assets/images/reviewers, saved by the team from G2) or their initials
    on a tinted monogram, name, source, stars and score, the review's own title as the quote, then its full text. With JavaScript the text is clamped to a
    few lines and "Read full review" opens it; without, every word shows;
  - on phones the wall shows three reviews and "Show all reviews" opens the rest.

All words are the copy's own. Called from home.apply() in place of home.reviews(); styles are web2.css
section 13, behaviour components.js ("Reviews wall").
"""

import glob
import os
import re
from html import escape

PHOTOS = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'images', 'reviewers')

G2_URL = 'https://www.g2.com/products/shorter-loop/reviews'
TONES = ('brand', 'teal', 'plum', 'blue')   # monogram tints, from the app's categorical tokens


def _txt(n):
    return re.sub(r'\s+', ' ', n.text_content()).strip() if n is not None else ''


def _initials(name):
    parts = [p for p in re.split(r'[\s.]+', name) if p]
    return ''.join(p[0] for p in parts[:2]).upper() or '?'


def _photo(name):
    """The reviewer's photo (assets/images/reviewers/<first>-<initial>.jpg, or <first>-*.jpg), else None."""
    parts = [p.lower() for p in re.split(r'[\s.]+', name) if p]
    if not parts:
        return None
    exact = os.path.join(PHOTOS, '-'.join(parts[:2]) + '.jpg')
    if os.path.exists(exact):
        return os.path.basename(exact)
    found = sorted(glob.glob(os.path.join(PHOTOS, parts[0] + '-*.jpg')) + glob.glob(os.path.join(PHOTOS, parts[0] + '.jpg')))
    return os.path.basename(found[0]) if len(found) == 1 else None


def _stars(rating):
    try:
        v = float(rating)
    except (TypeError, ValueError):
        return ''
    return ('<span class="hs-stars hs-stars--%s" role="img" aria-label="Rated %g out of 5">★★★★★</span>'
            % ('45' if v < 5 else '5', v))


def _read(sec):
    items, seen = [], set()
    for card in sec.find_all(cls='testimonial-card'):
        title = _txt(card.find(cls='testimonial-card__title'))
        who = _txt(card.find(cls='author-name'))
        if (title, who) in seen:
            continue
        seen.add((title, who))
        src = card.find(cls='testimonial-card__source')
        source = _txt(src.find(tag='span')) if src is not None else ''
        stars = card.find(cls='testimonial-card__stars')
        rating = (stars.attrs.get('aria-label') or '').split('/')[0].strip() if stars is not None else ''
        text = card.find(cls='testimonial-text')
        paras = [p for p in text.find_all(tag='p') if not p.has_class('testimonial-card__title')] if text else []
        body = ''.join('<p>%s</p>' % p.inner_html().strip() for p in paras)
        items.append({'who': who, 'source': source, 'rating': rating, 'title': title, 'body': body})
    return items


def _face(who, i):
    photo = _photo(who)
    if photo:
        return ('<img class="rv-mono rv-mono--photo" src="assets/images/reviewers/%s" alt="" width="40" height="40" '
                'loading="lazy" decoding="async">' % escape(photo))
    return '<span class="rv-mono rv-mono--%s" aria-hidden="true">%s</span>' % (TONES[i % len(TONES)], escape(_initials(who)))


def _score(rating):
    try:
        return '<span class="rv-card__score">%g/5</span>' % float(rating)
    except (TypeError, ValueError):
        return ''


def apply(main_el, head, build):
    sec = main_el.find(cls='social-proof-section')
    if sec is None:
        return
    items = _read(sec)
    if not items:
        return
    sources = sorted({it['source'] for it in items if it['source']},
                     key=lambda s: -sum(it['source'] == s for it in items))
    summary = (
        '<aside class="rv-sum" aria-label="Rating summary">'
        '<p class="rv-sum__label">Rated on G2</p>'
        '<p class="rv-sum__figure"><span class="rv-sum__value">4.7</span><span class="rv-sum__of">out of 5</span></p>'
        '<span class="hs-stars rv-sum__stars" role="img" aria-label="Rated 4.7 out of 5">\u2605\u2605\u2605\u2605\u2605</span>'
        '<p class="rv-sum__note">From 26 reviews on G2</p>'
        '<a class="btn btn--secondary btn--sm rv-sum__link" href="%s" target="_blank">Read every review on G2'
        '<span class="sr-only"> (opens in a new tab)</span></a>'
        '</aside>' % G2_URL)

    cards = []
    for i, it in enumerate(items):
        body_id = 'rv-body-%d' % i
        cards.append(
            '<li class="rv-card">'
            '<article class="rv-card__inner" aria-labelledby="rv-title-%d">'
            '<header class="rv-card__head">'
            '%s'
            '<span class="rv-card__who"><b>%s</b><span class="rv-card__src">%s%s</span></span>'
            '</header>'
            '<h3 class="rv-card__title" id="rv-title-%d">“%s”</h3>'
            '<div class="rv-card__body" id="%s">%s</div>'
            '<button type="button" class="rv-card__more" aria-expanded="false" aria-controls="%s" hidden>'
            'Read full review</button>'
            '</article></li>'
            % (i, _face(it['who'], i), escape(it['who']),
               ('<span class="hs-tag">%s</span>' % escape(it['source'])) if it['source'] else '',
               _stars(it['rating']) + _score(it['rating']), i, escape(it['title']), body_id, it['body'], body_id))
    wall = ('<div class="rv-wall-wrap"><ol class="rv-wall" id="rv-wall" aria-label="Reviews">%s</ol>'
            '<button type="button" class="btn btn--secondary rv-wall__all" aria-expanded="false" aria-controls="rv-wall" hidden>'
            'Show all %d reviews</button></div>' % (''.join(cards), len(items)))

    new = build(
        '<section class="hs hs-reviews rv" data-rv><div class="hs__inner">%s'
        '<div class="rv__grid">%s%s</div></div></section>'
        % (head('Reviews', 'What product teams say about Shorter Loop.',
                'Reviews from %s, in the reviewers’ own words.' % ' and '.join(sources)),
           summary, wall))
    sec.replace_with(new)
