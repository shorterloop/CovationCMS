"""/booking-confirmation, laid out again (2026-12-14). The owner: "Its so big make small and more useful!"

Three bands instead of four, about half the height:
- hero: "You're booked." beside Kinshuk's video, and under the words what to do before the call, as a checklist the
  visitor ticks (the note's two requests, kept in this browser only).
- the call: the three steps across, then what you leave with (four, two by two), then the three promises.
- the note: Kinshuk's letter cut to its argument, signed with his photo; beside it who reviews the bets
  (the old fourth section) and the companies he worked with.

Every fact on the old page is kept; cut words are logged in parity-exempt. Tokens and Geist only.
"""
from .. import dom
from .. import icons as I
from .convert import _t, _e, _rel, _frontend

BEFORE = [
    ('Write down the 5 to 10 bets you’re weighing for 2027.', ''),
    ('Pick one source of customer feedback to connect.', 'Interviews, call notes or support tickets. Access is read-only, '
     'and you can disconnect anytime. Nothing to export or clean.'),
    ('Bring whoever else has a say in your 2027 roadmap.', 'Decisions get a lot easier when everyone sees the same evidence.'),
]
STEPS = [
    ('You bring your bets and pick one source', 'Walk Kinshuk through your bets, then connect the one place your customer '
     'feedback already lives.'),
    ('Shorter Loop tests every bet, live', 'It checks whether your customers back the reason you think each bet will work, '
     'not just how often a topic comes up. Meanwhile Kinshuk shows you how it works on your own data.'),
    ('You see your ranking before the call ends', 'Kinshuk walks you through it personally.'),
]
LEAVE = [
    ('trophy', 'Your top 10 bets, ranked', 'By how well your own customer evidence backs each one.'),
    ('message-square', 'The evidence behind every verdict', 'The actual customer quotes and tickets that support or contradict each bet.'),
    ('alert-triangle', 'Where each bet’s reasoning breaks down', 'Which bets rest on assumptions, and what to validate before engineering commits.'),
    ('search', 'What your roadmap is missing', 'Customer problems that keep showing up but aren’t on your list.'),
]
PROMISES = ['Completely free', 'Results live on the call', 'Your data stays in your private workspace']
LETTER = [
    'Right now you’re probably deep in 2027 planning. Sales wants one thing, leadership another, your biggest customer a '
    'third, and engineering can only build a fraction of it.',
    'Most product teams pick what comes up most often in feedback. But a topic showing up 40 times doesn’t mean building it '
    'will move adoption. Sometimes it means a few loud customers keep asking for the same thing.',
    'That’s how good teams lose a whole year. The roadmap gets locked, engineering commits, and six months later the big bet '
    'ships to a shrug.',
    'I’ve watched this happen for 26 years, at ING, Booking.com, Rubrik and others. The teams that get it right don’t guess '
    'better. They check whether their evidence actually supports each bet before they commit to it.',
    'You’ll walk into your planning meetings with a ranking you can defend. Not opinions. Evidence.',
]


def build(main_el, page):
    if main_el.find(cls='bk-hero') is not None:
        return False
    ic = I.load(_frontend())
    s = lambda n: I.svg(ic, n)
    rel = _rel(page)
    h1 = main_el.find(tag='h1')
    visual = main_el.find(cls='page-hero__visual')
    video = visual.find(tag='video') if visual is not None else None
    photo = main_el.find(cls='pg-person__photo')
    tags = [_t(t) for t in main_el.find_all(cls='hs-tag')] if main_el.find(cls='pg-person__tags') is not None else []
    tags = [t for t in tags if t] or ['ING', 'Rally', 'Booking.com', 'Rubrik', 'Shell', 'KPN', 'Elsevier']
    if h1 is None or video is None:
        return False
    full = _t(h1)
    first, rest = (full.split('.', 1)[0] + '.', full.split('.', 1)[1].strip()) if '.' in full else (full, '')
    photo_src = photo.attrs.get('src', '') if photo is not None else ''
    for k in ('style',):
        video.attrs.pop(k, None)
    video.attrs['class'] = 'bk-video__el'

    html = (
        '<section class="bk-hero" aria-labelledby="bk-title"><div class="bk-wrap bk-hero__grid">'
        '<div class="bk-hero__text"><h1 id="bk-title" class="bk-title">%(first)s <span class="bk-title__2">%(rest)s</span></h1>'
        '<p class="bk-lede">30 minutes with Kinshuk. You see which bets your customers back before the call ends.</p>'
        '<div class="bk-prep" data-bk-prep><div class="bk-prep__head"><h2 class="bk-prep__title">Before the call</h2>'
        '<p class="bk-prep__count" data-bk-count aria-live="polite">0 of %(nb)d ready</p></div><ul class="bk-prep__list">%(before)s</ul></div>'
        '</div>'
        '<div class="bk-video"><i data-bk-slot="video"></i></div>'
        '</div></section>'

        '<section class="bk-band bk-band--alt bk-call" aria-labelledby="bk-call-h"><div class="bk-wrap">'
        '<div class="bk-head"><h2 id="bk-call-h">How your 2027 bet ranking works</h2>'
        '<p class="bk-intro">30 minutes. You see the results before the call ends.</p></div>'
        '<ol class="bk-steps">%(steps)s</ol>'
        '<h3 class="bk-leave__title">What you leave with</h3><ul class="bk-leave">%(leave)s</ul>'
        '<ul class="bk-promises">%(promises)s</ul>'
        '</div></section>'

        # the note (2026-12-14, owner: "redesign this section"): the letter on a sheet, opening on its first line and
        # closing on "Not opinions. Evidence." set large; beside it the reviewer's portrait (owner's pick, 2026-12-14)
        '<section class="bk-band bk-note" aria-labelledby="bk-note-h"><div class="bk-wrap bk-note__grid">'
        '<article class="bk-letter"><h2 id="bk-note-h">A quick note before you lock in 2027</h2>'
        '<p class="bk-letter__open">%(open)s</p>%(letter)s'
        '<p class="bk-letter__close">%(close1)s <span class="bk-letter__last">%(close2)s</span></p>'
        '<footer class="bk-letter__sign"><span>See you soon,</span><b>Kinshuk Kale</b><span>Founder, Shorter Loop</span></footer>'
        '</article>'
        '<aside class="bk-who" aria-labelledby="bk-who-h">'
        '<figure class="bk-who__pic"><img src="%(still)s" alt="Kinshuk Kale" width="240" height="240" loading="lazy" decoding="async">'
        '<figcaption class="bk-who__plate"><b>Kinshuk Kale</b><span>Founder</span></figcaption></figure>'
        '<div class="bk-who__text"><h3 id="bk-who-h">Who’s reviewing your bets</h3>'
        '<p>Kinshuk Kale, founder. 26 years helping product teams decide what to build.</p>'
        '<p class="bk-who__label">Worked with product teams at</p><ul class="bk-who__tags">%(tags)s</ul></div></aside>'
        '</div></section>'
    ) % dict(
        first=_e(first), rest=_e(rest), nb=len(BEFORE),
        before=''.join('<li><label class="bk-prep__item"><input type="checkbox" class="bk-prep__box" data-bk-item="%d">'
                       '<span class="bk-prep__tick" aria-hidden="true">%s</span><span class="bk-prep__words"><span class="bk-prep__do">%s</span>%s</span></label></li>'
                       % (i, s('check'), _e(a), '<span class="bk-prep__why">%s</span>' % _e(b) if b else '')
                       for i, (a, b) in enumerate(BEFORE)),
        steps=''.join('<li class="bk-step"><span class="bk-step__n" aria-hidden="true">%d</span><h3>%s</h3><p>%s</p></li>'
                      % (i + 1, _e(a), _e(b)) for i, (a, b) in enumerate(STEPS)),
        leave=''.join('<li><span class="bk-leave__icon" aria-hidden="true">%s</span><div><h4>%s</h4><p>%s</p></div></li>'
                      % (s(i), _e(a), _e(b)) for i, a, b in LEAVE),
        promises=''.join('<li>%s%s</li>' % (s('check'), _e(p)) for p in PROMISES),
        open=_e(LETTER[0]), letter=''.join('<p>%s</p>' % _e(p) for p in LETTER[1:-1]),
        close1=_e(LETTER[-1].split('. ', 1)[0] + '.'), close2=_e(LETTER[-1].split('. ', 1)[1]),
        still=rel + 'assets/images/library/author-kinshuk.webp',
        img=('<img class="bk-letter__photo" src="%s" alt="Kinshuk Kale" width="48" height="48" loading="lazy" decoding="async">'
             % _e(photo_src)) if photo_src else '',
        tags=''.join('<li>%s</li>' % _e(t) for t in tags),
    )
    for n in main_el.children:
        n.parent = None
    main_el.children = []
    for n in dom.raw(html):
        main_el.append(n)
    slot = main_el.find(lambda x: x.attrs.get('data-bk-slot') == 'video')
    if video.parent is not None:
        video.remove()
    slot.replace_with(video)
    for n in dom.raw('<script src="%sassets/js/pages/booking.js" defer></script>' % rel):
        main_el.append(n)
    main_el.add_class('bk')
    return True
