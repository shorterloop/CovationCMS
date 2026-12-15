"""The site-wide work of "Optimize the site": what the CMS puts right by itself, and what is left for people.

Claude used to return advice, and the same advice came back on every run, because nothing was done about it and Claude was
never told. Now:

  fixed here     pages that should not be in search (a search page, a booking confirmation, "Uncategorised", a test post) are
                 hidden from search: noindex, and out of sitemap.xml and llms.txt. Every title gets one format,
                 "Page | Brand". Both are applied when the site is built, so no page in site/ changes, and both can be undone.
  one click      a change to words on the home page comes with the exact words before and after, shown first, then written to
                 the page's draft. Hiding a page that is not plainly a utility page is also left to a click.
  remembered     what was done and what was turned down is kept (seo/settings 'siteTips'). It goes into the next request, and an
                 answer that repeats it is dropped. What is in place already is listed in the request too.
"""
import hashlib
import html
import re
import time

from ._theme_tree import Tree, same

UTILITY = re.compile(r'^(?:search|search-results|thank-?you.*|thanks|(?:.*-)?confirmation|confirmed|login|log-in|sign-?in|log-?out|reset-password|'
                     r'forgot-password|unsubscribed?|hello-world|sample-page|untitled.*)$', re.I)
MAYBE = re.compile(r'^(?:success|access|test|testing|test-(?:page|post)|embed|preview)$', re.I)      # only when there is little on it
LIST_DIRS = ('category', 'categories', 'tag', 'tags', 'type', 'author', 'authors')
UTILITY_WORDS = 350                  # a page with more words than this is a real page, whatever MAYBE says of its address
BRAND_SEP = r'\s*(?:\||·|•|—|–|-|:|»|/)\s*'
TITLE_MAX = 65
KEEP_TIPS = 80


def S():
    from . import seo
    return seo


def norm(t):
    return re.sub(r'\s+', ' ', html.unescape(t or '')).strip()


def words_of(t):
    return {w for w in re.findall(r'[a-z0-9]{3,}', norm(t).lower()) if w not in STOP}


STOP = {'the', 'and', 'for', 'with', 'that', 'this', 'from', 'your', 'are', 'its', 'one', 'page', 'pages', 'site', 'add', 'use', 'make', 'into', 'near', 'top',
        'each', 'all', 'more', 'text', 'home'}


# ================================================================ pages hidden from search

def hidden(c):
    return c.get('hidden') or {}


NOINDEX = re.compile(r'<meta\b(?=[^>]*\bname\s*=\s*["\']robots["\'])[^>]*noindex[^>]*>', re.I)
ROBOTS = re.compile(r'<meta\b(?=[^>]*\bname\s*=\s*["\']robots["\'])[^>]*>', re.I)


def skipped(rel, text):
    return rel.rsplit('/', 1)[-1].startswith('404') or rel.startswith('_cms/') or bool(NOINDEX.search(text)) \
        or bool(re.search(r'<meta[^>]+http-equiv=["\']refresh', text, re.I))


def thin(pages, c):
    """{rel: why} of the pages that plainly do not belong in search results. Pages a person put back are left alone."""
    out, back = {}, set(c.get('listed') or [])
    for rel, text in pages.items():
        if rel in ('index.html', 'index.htm') or rel in back or rel in hidden(c) or skipped(rel, text):
            continue
        parts = re.sub(r'(?:^|/)index\.html?$|\.html?$', '', rel).split('/')
        last = parts[-1]
        if parts[0] == 'assets':
            out[rel] = 'A piece of another page, not a page of its own'
        elif len(parts) > 1 and parts[-2] in LIST_DIRS and last in ('uncategorised', 'uncategorized'):
            out[rel] = 'The list of posts without a category'
        elif len(parts) > 1 and parts[-2] in ('tag', 'tags') and listed_posts(rel, text) < 2:
            out[rel] = 'A list with a single post'
        elif UTILITY.match(last) or MAYBE.match(last) and words_in(rel, text) <= UTILITY_WORDS:
            out[rel] = 'A utility page: nothing a person would search for'
    return out


def words_in(rel, text):
    p = S()._parsed(rel, text)
    return p.main_words or len(p.words)


def listed_posts(rel, text):
    top = rel.split('/')[0]
    return len({h for h, _c in S()._parsed(rel, text).anchors if re.match(rf'/{re.escape(top)}/[^/]+/?$', h)})


def hide(c, rels, user, auto=False):
    h = dict(hidden(c))
    for rel, why in rels.items():
        h[rel] = {'why': why, 'user': user, 'time': S().CTX.stamp(), 'auto': auto}
    c['hidden'] = h
    c['listed'] = [r for r in c.get('listed') or [] if r not in rels]


def show(c, rel):
    """Back in search, for good: optimizing again does not hide it."""
    c['hidden'] = {k: v for k, v in hidden(c).items() if k != rel}
    c['listed'] = sorted(set(c.get('listed') or []) | {rel})


def apply_hidden(text, rel, c):
    if rel not in hidden(c) or NOINDEX.search(text):
        return text
    tag = '<meta name="robots" content="noindex, follow" data-cms-hidden>'
    if ROBOTS.search(text):
        return ROBOTS.sub(tag, text, count=1)
    return text.replace('</head>', tag + '\n</head>', 1)


# ================================================================ one title format

def brand_of(c):
    s = S().CTX.settings()
    return (s.get('titleSuffix') or '').strip() or (c['org'].get('name') or s.get('siteName') or '').strip()


def one_title(title, brand, sep, home=False):
    """The title as "Page | Brand": the brand once, at the end. Only the home page may lead with it. A title that speaks of the
    brand itself ("Security at Shorter Loop") or would get too long stays without the ending."""
    t = norm(title)
    if not t or not brand:
        return t
    b = re.escape(brand)
    if home:
        return re.sub(rf'^({b}){BRAND_SEP}(?=\S)', rf'\1 {sep} ', re.sub(rf'(?<=\S)\s*(?:\||·|•|—|–|:|»|\s-)\s*({b})$', rf' {sep} \1', t, flags=re.I), flags=re.I)
    core = re.sub(rf'{BRAND_SEP}{b}(?:\s+(?:blog|news|journal))?$', '', t, flags=re.I)
    core = re.sub(rf'^{b}{BRAND_SEP}(?=\S)', '', core, flags=re.I).strip() or t
    if core.lower() == brand.lower() or re.search(rf'(?<!\w){b}(?!\w)', core, re.I):
        return core
    full = f'{core} {sep} {brand}'
    return full if len(full) <= TITLE_MAX or len(core) < 20 else core


def apply_titles(text, rel, c):
    """<title> in the one format, and share titles that say the same."""
    if not (c.get('titles') or {}).get('one'):
        return text
    m = re.search(r'(<title\b[^>]*>)(.*?)(</title\s*>)', text, re.I | re.S)
    if not m:
        return text
    old = norm(m.group(2))
    new = one_title(old, brand_of(c), S().CTX.settings().get('titleSeparator') or '|', rel in ('index.html', 'index.htm'))
    if not new or new == old:
        return text
    text = text[:m.start(2)] + html.escape(new, quote=False) + text[m.end(2):]
    for attr, key in (('property', 'og:title'), ('name', 'twitter:title')):
        cur = re.search(r'<meta\b[^>]*\b' + attr + r'\s*=\s*["\']' + re.escape(key) + r'["\'][^>]*\bcontent\s*=\s*"([^"]*)"', text, re.I)
        if cur and norm(cur.group(1)) == old:
            text = S().OPT._set_meta(text, attr, key, new)
    return text


def mixed_titles(pages, c):
    """The titles that do not follow the one format: [(rel, now, then)]."""
    brand, sep = brand_of(c), S().CTX.settings().get('titleSeparator') or '|'
    out = []
    for rel, text in pages.items():
        if skipped(rel, text) or rel in hidden(c):
            continue
        m = re.search(r'<title\b[^>]*>(.*?)</title\s*>', text, re.I | re.S)
        old = norm(m.group(1)) if m else ''
        new = one_title(old, brand, sep, rel in ('index.html', 'index.htm'))
        if old and new != old:
            out.append((rel, old, new))
    return out


# ================================================================ what a built page has

def head(text, rel, c):
    """The page's <head> as the site will have it: Search & AI's own title and description, the one title format, hidden or not."""
    text = S().OPT.apply_head(text, (c.get('pages') or {}).get(rel))
    return apply_hidden(apply_titles(text, rel, c), rel, c)


def in_place(pages, c):
    """What the site has already, in words for Claude: it must not be suggested again."""
    seo = S()
    have = ['Structured data on every page, added when the site is built: Organization and WebSite on the home page, WebPage and BreadcrumbList on every page.',
            'Blog posts have BlogPosting data with each author as a Person, with their profile page and links.',
            'A canonical address on every page, sitemap.xml, robots.txt, llms.txt, llms-full.txt and a Markdown copy of every page.'] if c.get('structuredData', True) else []
    types = sorted(set(re.findall(r'"@type"\s*:\s*"(\w+)"', pages.get('index.html', ''))))
    if types:
        have.append('The home page itself also carries structured data of these types: ' + ', '.join(types) + '.')
    if (c.get('titles') or {}).get('one'):
        have.append(f'One title format on every page: "Page {seo.CTX.settings().get("titleSeparator") or "|"} {brand_of(c)}", with the brand once.')
    if hidden(c):
        have.append('Hidden from search (noindex, not in the sitemap): ' + ', '.join(seo.CTX.page_url(r) for r in sorted(hidden(c))[:40]) + '.')
    return have


def past(c):
    return [t for t in c.get('siteTips') or [] if t.get('state') in ('done', 'dismissed')]


def repeats(tip, old):
    """tip says again what old said."""
    if tip.get('kind') == old.get('kind') == 'hide' and set(tip.get('pages') or []) & set(old.get('pages') or []):
        return True
    if tip.get('find') and tip.get('find') in (old.get('find'), old.get('replace')):
        return True
    a, b = words_of(tip.get('title')), words_of(old.get('title'))
    if a and b and len(a & b) / min(len(a), len(b)) >= .6:
        return True
    a, b = a | words_of(tip.get('text')), b | words_of(old.get('text'))
    return bool(a and b) and len(a & b) / len(a | b) >= .45


ABOUT_DATA = re.compile(r'structured data|schema\.org|json-?ld|\bschema\b|organization (?:and|data|markup)|breadcrumb', re.I)
ABOUT_TITLES = re.compile(r'title (?:format|pattern|separator|tags?)|separators?\b|(?:one|consistent|same|single) title|brand (?:position|name) in', re.I)
ABOUT_FILES = re.compile(r'\b(?:sitemap|robots\.txt|llms(?:-full)?\.txt|canonical)\b', re.I)


def settled(tip, c):
    """The suggestion is about something the CMS does on every build, so it is done whatever the page's draft says."""
    said = f'{tip.get("title")} {tip.get("text")}'
    if tip.get('kind') == 'hide':
        return False
    if c.get('structuredData', True) and ABOUT_DATA.search(tip.get('title') or ''):
        return True
    if (c.get('titles') or {}).get('one') and ABOUT_TITLES.search(said):
        return True
    return bool(ABOUT_FILES.search(tip.get('title') or ''))


# ================================================================ words on a page

def spots(text, find):
    """Where the words find stand in the page's source, however they are spaced or escaped: [(start, end)]."""
    parts = []
    for w in norm(find).split(' '):
        one = ''
        for ch in w:
            alt = {"'": r"(?:'|’|&#x27;|&#39;|&rsquo;|&apos;)", '’': r"(?:'|’|&#x27;|&#39;|&rsquo;|&apos;)", '"': r'(?:"|“|”|&quot;|&ldquo;|&rdquo;)',
                   '“': r'(?:"|“|&quot;|&ldquo;)', '”': r'(?:"|”|&quot;|&rdquo;)', '&': r'(?:&amp;|&)', '–': r'(?:–|-|&ndash;)', '—': r'(?:—|&mdash;)',
                   '<': '&lt;', '>': '&gt;'}.get(ch)
            one += alt or re.escape(ch)
        parts.append(one)
    if not parts or len(norm(find)) < 12:
        return []
    body = text.lower().find('<body')
    quiet = [(m.start(), m.end()) for m in re.finditer(r'<(script|style|template|noscript)\b.*?</\1\s*>|<[^>]+>|<!--.*?-->', text, re.S | re.I)]
    out = []
    for m in re.finditer(r'(?:\s|&nbsp;)+'.join(parts), text[max(body, 0):]):
        s, e = m.start() + max(body, 0), m.end() + max(body, 0)
        if not any(a < e and s < b for a, b in quiet):
            out.append((s, e))
    return out if len(out) <= 6 else []


def places(text, find):
    """spots(), or the inside of the one heading or paragraph that says just this with some of its words marked up."""
    got = spots(text, find)
    if got or len(norm(find)) < 12:
        return got
    t, want = Tree(text), same(find)
    out = [n for n in t.all('h1', 'h2', 'h3', 'h4', 'p', 'li', 'div', 'span') if same(t.text(n)) == want]
    out = [n for n in out if not any(m is not n and m.inside(n) for m in out)]               # the innermost one
    return [(n.o, n.c) for n in out if not any(k.tag not in ('span', 'strong', 'b', 'em', 'i', 'br', 'mark', 'small') for k in n.walk())][:4]


def put_words(text, find, replace):
    """(text with find replaced, the source it had there)."""
    was = ''
    for s, e in reversed(places(text, find)):
        was = text[s:e]
        text = text[:s] + html.escape(norm(replace), quote=False) + text[e:]
    return text, was


def put_back(text, words, was):
    for s, e in reversed(places(text, words)):
        text = text[:s] + was + text[e:]
    return text


# ================================================================ Claude's suggestions, kept

def tip_id(t):
    return hashlib.sha1('|'.join([t.get('kind') or '', t.get('title') or '', ','.join(t.get('pages') or []), t.get('find') or '']).encode()).hexdigest()[:10]


def take(c, tips, pages, user):
    """Keep Claude's new suggestions: typed, checked against the site, without what was answered before."""
    seo, old = S(), past(c)
    by_url = {seo.CTX.page_url(r).strip('/'): r for r in pages}
    fresh = []
    for t in tips:
        t = dict(t)
        t['pages'] = list(dict.fromkeys(by_url[u] for u in (re.sub(r'^https?://[^/]+', '', p).strip('/') for p in t.get('pages') or []) if u in by_url))
        home = pages.get('index.html', '')
        if t['kind'] == 'hide':
            t['pages'] = [r for r in t['pages'] if r not in hidden(c) and r not in ('index.html', 'index.htm') and not skipped(r, pages[r])
                          and r not in (c.get('listed') or [])]
            if not t['pages']:
                continue                                    # hidden already, or a person said they belong in search
        if t['kind'] == 'text' and (not t.get('replace') or norm(t['find']) == norm(t['replace']) or not places(home, t['find'])):
            t['kind'] = 'other'
        if t['kind'] != 'text':
            t.pop('find', None)
            t.pop('replace', None)
        if settled(t, c) or any(repeats(t, o) for o in old) or any(repeats(t, o) for o in fresh):
            continue
        fresh.append({**t, 'id': tip_id(t), 'state': 'open', 'time': seo.CTX.stamp()})
    c['siteTips'] = (old + fresh)[-KEEP_TIPS:]
    return fresh


def answer(c, tid, do, user, replace=None):
    """A person's answer to one suggestion. Returns (tip, the new home page or None)."""
    seo = S()
    tip = next((t for t in c.get('siteTips') or [] if t.get('id') == tid), None)
    if not tip:
        raise ValueError('That suggestion is not there any more. Reload the page.')
    page = None
    home = seo.CTX.SITE / 'index.html'
    if do == 'fix':
        if tip['kind'] == 'hide':
            hide(c, {r: tip.get('title') or 'Hidden on Claude\'s suggestion' for r in tip['pages']}, user)
        elif tip['kind'] == 'text':
            text = seo.CTX.read(home)
            new = norm(replace if replace is not None else tip['replace'])
            if not new:
                raise ValueError('Write the new words first.')
            if not places(text, tip['find']):
                raise ValueError('Those words are not on the home page any more. It was changed since.')
            page, tip['was'] = put_words(text, tip['find'], new)
            tip['replace'] = new
        else:
            raise ValueError('This one is done by hand.')
        tip.update(state='done', by='cms')
    elif do == 'done':
        tip.update(state='done', by='person')
    elif do == 'dismiss':
        tip.update(state='dismissed', by='person')
    elif do == 'undo':
        if tip.get('by') == 'cms' and tip['kind'] == 'text':
            text = seo.CTX.read(home)
            if not places(text, tip['replace']):
                raise ValueError('The home page was changed since. Bring an earlier version back in the page editor.')
            page = put_back(text, tip['replace'], tip.get('was') or html.escape(tip['find'], quote=False))
        elif tip.get('by') == 'cms' and tip['kind'] == 'hide':
            c['hidden'] = {k: v for k, v in hidden(c).items() if k not in tip['pages']}
        tip.update(state='open', by='')
    else:
        raise ValueError('Unknown action')
    tip.update(user=user, answered=seo.CTX.stamp())
    return tip, page


def run(c, pages, user):
    """What "Optimize the site" puts right without asking. Returns what it did, in words."""
    did = []
    new = thin(pages, c)
    if new:
        hide(c, new, user, auto=True)
        did.append(f'{len(new)} page{"s" if len(new) != 1 else ""} hidden from search')
    if not (c.get('titles') or {}).get('one') and not (c.get('titles') or {}).get('off'):
        n = len(mixed_titles(pages, c))
        if n and brand_of(c):
            c['titles'] = {'one': True, 'time': S().CTX.stamp(), 'changed': n}
            did.append(f'one format for every title ({n} title{"s" if n != 1 else ""} changed)')
    return did


def state(c, pages):
    """For the screen: what is done, with a way back, and what is open."""
    seo = S()
    sep, brand = seo.CTX.settings().get('titleSeparator') or '|', brand_of(c)
    tips = []
    home = pages.get('index.html', '')
    for t in c.get('siteTips') or []:
        if t.get('state') == 'open':
            if t['kind'] == 'hide' and all(r in hidden(c) or r not in pages for r in t.get('pages') or []):
                continue                                    # done another way
            if t['kind'] == 'text' and not places(home, t['find']):
                continue
        tips.append({**t, 'urls': [seo.CTX.page_url(r) for r in t.get('pages') or []]})
    changed = mixed_titles(pages, c)
    return {'hidden': [{'path': r, 'url': seo.CTX.page_url(r), 'why': v.get('why') or '', 'there': r in pages} for r, v in sorted(hidden(c).items())],
            'titles': {'one': bool((c.get('titles') or {}).get('one')), 'format': f'Page {sep} {brand}', 'changed': len(changed),
                       'examples': [{'url': seo.CTX.page_url(r), 'from': a, 'to': b} for r, a, b in changed[:60]]},
            'data': bool(c.get('structuredData', True)), 'tips': sorted(tips, key=lambda t: t.get('answered') or t.get('time') or '', reverse=True),
            'time': time.strftime('%Y-%m-%dT%H:%M:%S')}
