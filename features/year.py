"""The copyright year a theme leaves empty for its own script to fill (<span id="year"></span>).

Many themes write "© <span id="year"></span> Acme" and fill the year with a script when the page opens. The editor
never runs the page's scripts, so its canvas showed a gap there, and a visitor without scripts saw one too.
When a page is built, an element that is empty and named for the year (id or class: year, current-year,
copyright-year, footer-year, currentYear…) gets the current year. A year the owner typed is never changed, and an
element with anything inside is left alone. The theme's script still runs on the live page and writes the same year.

The editor shows it too (editorview.py), in its view only: the saved page keeps the empty element, so it never
says an old year after the next publish.
"""
import datetime
import re

NAME = re.compile(r'^(?:(?:current|copyright|copy|footer|this)[-_]?year|year(?:[-_]?(?:now|current))?|yr)$', re.I)
TAGS = {'span', 'time', 'b', 'strong', 'em', 'small', 'i', 'abbr', 'data'}


def _named(attrs):
    if NAME.match((attrs.get('id') or '').strip()):
        return True
    return any(NAME.match(c) for c in (attrs.get('class') or '').split())


def fill(text, year=None):
    """The page with every empty, year-named element holding the year."""
    if 'year' not in text.lower() and 'yr' not in text.lower():
        return text
    from features import speed
    year = str(year or datetime.date.today().year)
    out, pos = [], 0
    for start, open_end, end, name, attrs, _parent in speed.elements(text):
        if name not in TAGS or open_end < pos or not _named(attrs):
            continue
        close = text.rfind('</', open_end, end)
        if close < open_end or text[open_end:close].strip():
            continue                                   # not empty: the owner's own words, or a year already there
        out.append(text[pos:open_end])
        out.append(year)
        pos = close
    if not out:
        return text
    out.append(text[pos:])
    return ''.join(out)


def transform_html(text, rel, env, ctx):
    try:
        return fill(text)
    except Exception:
        return text
