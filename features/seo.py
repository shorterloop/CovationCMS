"""Search and AI visibility: site checks, structured data, llms.txt, AI crawler access, answerability, IndexNow, PageSpeed.

Settings are the store document 'seo/settings'; IndexNow pings go to the activity log (target 'seo:indexnow'). Structured data is added to every page at build time (and in /preview/),
so the drafts in site/ stay as people wrote them.
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import html as htmllib
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser

from . import _seo_optimize as OPT
from . import _seo_site as SITE
from . import _seo_fix as FIX

CTX = None
_lock = threading.RLock()

PERMS = {'seo.manage': 'Check and improve how search engines and AI assistants read the site'}
ROLE_PERMS = {'editor': {'seo.manage'}, 'designer': {'seo.manage'}}

SKIP = ('nav', 'footer', 'noscript', 'template', 'svg', 'dialog')    # not the page's own words
QUESTION = re.compile(r'^\s*(who|what|when|where|why|how|which|can|could|does|do|did|is|are|should|will|would|was|were)\b.*|.*\?\s*$', re.I)
SEARCH_BOTS = ('Googlebot', 'Bingbot', 'DuckDuckBot', 'Applebot')
ANSWER_BOTS = ('OAI-SearchBot', 'ChatGPT-User', 'PerplexityBot', 'Perplexity-User', 'Claude-SearchBot', 'Claude-User', 'Bingbot')
DEFAULTS = {
    'org': {'type': 'Organization', 'name': '', 'url': '', 'logo': '', 'description': '', 'email': '', 'sameAs': [],
            'telephone': '', 'address': {}},      # address: street, locality, region, postalCode, country (LocalBusiness)
    # Search & AI > Site-wide: defaults for pages that have none of their own, and site-wide additions
    'site': {'description': '', 'image': '', 'robots': '', 'google': '', 'bing': '', 'about': '', 'headCode': '', 'bodyCode': ''},
    'searchUrl': '',                    # e.g. /search?q={search_term_string}
    'structuredData': True, 'breadcrumbs': True,
    'pages': {},                        # rel -> {summary, type, jsonld}
    'llms': {'enabled': True, 'full': True, 'markdown': True, 'intro': '', 'sections': []},   # markdown: /<page>/index.md for agents
    'indexnow': {'enabled': False, 'key': ''},
    'siteAi': {},                       # the last site-wide optimize: time, user, the texts before it
    # features/_seo_site.py: pages hidden from search (rel -> why), pages a person put back in search, one title format,
    # Claude's suggestions with what became of each, and the problems in Checks that are meant to be
    'hidden': {}, 'listed': [], 'titles': {}, 'siteTips': [], 'ignored': [], 'footerLinks': [],
}


# ---------------------------------------------------------------- settings

def conf():
    d = CTX.store.get('seo/settings', {}) or {}
    out = json.loads(json.dumps(DEFAULTS))
    for k, v in d.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


def save_conf(c):
    with _lock:
        CTX.store.put('seo/settings', {k: v for k, v in c.items() if k in DEFAULTS})


def site_url():
    return CTX.settings()['liveUrl'].rstrip('/')


def page_url(rel, absolute=True):
    u = CTX.page_url(rel)
    return (site_url() + u) if absolute and site_url() else u


def md_url(u):
    """The Markdown copy of a page address: /a/ -> /a/index.md, /a.html -> /a.md, /a -> /a.md."""
    base, q = (u.split('#', 1)[0].split('?', 1)[0]), ''
    if base.endswith('/'):
        return base + 'index.md'
    if base.endswith(('.html', '.htm')):
        return base.rsplit('.', 1)[0] + '.md'
    return base + '.md'


def md_rel(rel):
    """The Markdown file for a built page file: about/index.html -> about/index.md."""
    return rel.rsplit('.', 1)[0] + '.md'


# ---------------------------------------------------------------- reading a page

class Page(HTMLParser):
    """What the checks need from one HTML page. Elements carrying data-cms-e (the editor) are remembered by that id."""
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.title = ''
        self.metas = {}            # name/property (lower) -> content
        self.links = []            # (rel, href)
        self.headings = []         # (level, text, cms_id)
        self.imgs = []             # attrs dicts (with 'cms')
        self.anchors = []          # (href, cms)
        self.jsonld = []           # raw text
        self.blocks = []           # (kind, text, cms) in order: heading/p/li/table/...
        self.times = 0
        self.lists = self.tables = 0
        self.words = []
        self.main_words = 0        # of them, how many are in <main>: not the menu, not the footer
        self._stack = []
        self._cap = None           # (kind, cms, parts)
        self._in = {'title': False, 'script': None, 'style': False}
        self._skip = 0
        self._hide = None          # depth of the aria-hidden element we are in: decoration and copies made for animation
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        cms = a.get('data-cms-e')
        if tag == 'html':
            self.lang = a.get('lang', '').strip() or None
        elif tag == 'title':
            self._in['title'] = True
        elif tag == 'meta':
            key = (a.get('name') or a.get('property') or '').lower()
            if key:
                self.metas[key] = a.get('content', '')
        elif tag == 'link':
            self.links.append((a.get('rel', '').lower(), a.get('href', '')))
        elif tag == 'script':
            self._in['script'] = a.get('type', '').lower()
            self._script = []
        elif tag == 'style':
            self._in['style'] = True
        elif tag == 'img':
            self.imgs.append({**a, 'cms': cms})
        elif tag == 'a' and 'href' in a:
            self.anchors.append((a['href'], cms))
        elif tag == 'time':
            self.times += 1
        elif tag in ('ul', 'ol', 'dl') and not self._skip:
            self.lists += 1
        elif tag == 'table' and not self._skip:
            self.tables += 1
        if tag in SKIP:
            self._skip += 1
        if a.get('aria-hidden') == 'true' and self._hide is None and tag not in self.VOID:
            self._hide = len(self._stack)
        if self._hide is not None:
            pass
        elif re.fullmatch(r'h[1-6]', tag):
            self._cap = (tag, cms, [], bool(self._skip))
        elif tag in ('p', 'li', 'dd', 'blockquote') and self._cap is None and not self._skip:
            self._cap = (tag, cms, [], False)
        if tag not in self.VOID:
            self._stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID and self._stack and self._stack[-1] == tag:
            self._stack.pop()

    def handle_endtag(self, tag):
        if tag == 'title':
            self._in['title'] = False
        elif tag == 'script':
            if self._in['script'] == 'application/ld+json':
                self.jsonld.append(''.join(self._script))
            self._in['script'] = None
        elif tag == 'style':
            self._in['style'] = False
        if tag in SKIP and self._skip:
            self._skip -= 1
        if self._cap and self._cap[0] == tag and self._hide is None:
            kind, cms, parts, skipped = self._cap
            text = re.sub(r'\s+', ' ', ''.join(parts)).strip()
            if kind.startswith('h'):
                self.headings.append((int(kind[1]), text, cms))
            if text and not skipped:
                self.blocks.append((kind, text, cms))
            self._cap = None
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass
            if self._hide is not None and len(self._stack) <= self._hide:
                self._hide = None

    def handle_data(self, data):
        if self._in['title']:
            self.title += data
        elif self._in['script'] is not None:
            self._script.append(data)
        elif self._in['style'] or self._hide is not None:
            pass
        else:
            if self._cap:
                self._cap[2].append(data)
            if not self._skip:
                new = data.split()
                self.words.extend(new)
                if 'main' in self._stack:
                    self.main_words += len(new)

    @property
    def text(self):
        return ' '.join(self.words)


def visible_markdown(p):
    """The page's main words, as Markdown-ish text for llms-full.txt. The same heading or sentence again (tabs that repeat their
    heading in every panel) is left out: a visitor sees it once."""
    out, seen = [], set()
    for kind, text, _ in p.blocks:
        if len(text) >= 20:
            if text in seen:
                continue
            seen.add(text)
        if kind.startswith('h'):
            out.append('\n' + '#' * min(int(kind[1]) + 1, 6) + ' ' + text)
        elif kind == 'li':
            out.append('- ' + text)
        else:
            out.append(text)
    return '\n'.join(out).strip()


# ---------------------------------------------------------------- checks

def issue(sev, code, msg, cms=None, fix='', target=''):
    """target: the file or address it is about, for the Fix button (_seo_fix.py)."""
    return {'severity': sev, 'code': code, 'message': msg, 'cms': cms, 'fix': fix, **({'target': target} if target else {})}


def resolve_local(base_rel, href):
    """A link or image address on this site → path relative to the site root, or None for other sites."""
    if not href or href.startswith(('#', 'mailto:', 'tel:', 'javascript:', 'data:', 'sms:')):
        return None
    u = urllib.parse.urlparse(href)
    if u.scheme or u.netloc:
        live = urllib.parse.urlparse(site_url())
        if live.netloc and u.netloc == live.netloc:
            path = u.path
        else:
            return None
    else:
        path = u.path
    if not path:
        return None
    path = urllib.parse.unquote(path)
    for pre in apppath.PREVIEW_PREFIXES:                # a draft link opened in the admin
        if path.startswith(pre):
            path = path[len(pre) - 1:]
            break
    if not path.startswith('/'):
        base = base_rel.rsplit('/', 1)[0] + '/' if '/' in base_rel else ''
        path = '/' + base + path
    parts = []
    for seg in path.split('/'):
        if seg == '..':
            parts and parts.pop()
        elif seg and seg != '.':
            parts.append(seg)
    return '/'.join(parts) + ('/' if path.endswith('/') and parts else '')


def exists(rel, known):
    if rel in ('', '/'):
        return 'index.html' in known
    rel = rel.rstrip('/') if rel.endswith('/') else rel
    return any(c in known for c in (rel, rel + '/index.html', rel + '.html', rel + '/index.htm'))


def answerability(p, rel, c):
    """How easy the page is for an answer engine to quote: 0-100, with what to do next."""
    score, notes = 0, []
    qs = [(i, b) for i, b in enumerate(p.blocks) if b[0].startswith('h') and int(b[0][1]) >= 2 and QUESTION.match(b[1])]
    if qs:
        score += 20
    else:
        notes.append(('Ask the questions people ask', 'Phrase some headings as questions ("How long does setup take?"), the way people ask an assistant.'))
    good = 0
    for i, (kind, text, cms) in qs:
        nxt = next((b for b in p.blocks[i + 1:i + 3] if not b[0].startswith('h')), None)
        n = len(nxt[1].split()) if nxt else 0
        if 8 <= n <= 60:
            good += 1
    if qs and good == len(qs):
        score += 20
    elif qs:
        score += round(20 * good / len(qs))
        notes.append(('Answer right under each question', f'{len(qs) - good} of {len(qs)} questions are not followed by a short answer (8–60 words). Put the answer first, details after.'))
    if p.lists or p.tables:
        score += 10
    else:
        notes.append(('Use a list or a table', 'Steps, comparisons and specs in lists or tables are easy to lift into an answer.'))
    org = (c['org'].get('name') or CTX.settings()['siteName'] or '').strip()
    entity = bool(p.title.strip()) and any(b[0] == 'h1' for b in p.blocks) and bool(p.metas.get('description') or summary_of(rel, c))
    if entity and (not org or org.lower() in p.text.lower() or org.lower() in p.title.lower()):
        score += 15
    else:
        notes.append(('Say clearly who and what', f'Give the page a title, one main heading and a description{f", and name {org}" if org else ""}, so an assistant knows what it is about.'))
    if p.times or 'article:modified_time' in p.metas or re.search(r'dateModified|datePublished', ' '.join(p.jsonld)) \
            or re.search(r'\b(updated|last reviewed|published)\b', p.text, re.I):
        score += 10
    else:
        notes.append(('Show when it was written', 'Add a visible "Updated" date. Assistants prefer fresh, dated answers.'))
    if p.metas.get('author') or re.search(r'"author"', ' '.join(p.jsonld)) or any('author' in r for r, _ in p.links):
        score += 5
    else:
        notes.append(('Name an author', 'Pages with a named author or team read as more trustworthy.'))
    stats = len(re.findall(r'\b\d[\d,.]*\s?(%|percent|x\b|times|hours|days|minutes|users|customers|teams)', p.text, re.I))
    ext = sum(1 for h, _ in p.anchors if urllib.parse.urlparse(h).netloc and urllib.parse.urlparse(h).netloc not in site_url())
    if stats or ext:
        score += 10
    else:
        notes.append(('Back it up', 'Concrete numbers and links to sources make a page worth citing.'))
    if summary_of(rel, c):
        score += 10
    else:
        notes.append(('Write an AI summary', 'Two sentences on what this page answers. It goes into llms.txt and the description.'))
    return {'score': min(score, 100), 'questions': len(qs), 'answered': good, 'suggestions': [{'title': t, 'text': x} for t, x in notes]}


def summary_of(rel, c):
    return ((c.get('pages') or {}).get(rel) or {}).get('summary', '').strip()


def check_page(rel, text, c, known=None, images=None):
    """Issues on one page. known: every path on the site (for broken links); images: path -> bytes size."""
    p = Page(text)
    out = []
    title = re.sub(r'\s+', ' ', p.title).strip()
    desc = (p.metas.get('description') or '').strip()
    if not title:
        out.append(issue('error', 'title-missing', 'The page has no title.', fix='Add a title in SEO.'))
    elif len(title) < 25:
        out.append(issue('warn', 'title-short', f'The title is short ({len(title)} characters). 30–60 reads best in results.'))
    elif len(title) > 65:
        out.append(issue('warn', 'title-long', f'The title is long ({len(title)} characters). Results cut it off after about 60.'))
    if not desc:
        out.append(issue('error' if not summary_of(rel, c) else 'warn', 'desc-missing',
                         'The page has no description.' + (' The AI summary is used instead.' if summary_of(rel, c) else ''), fix='Add a description in SEO.'))
    elif len(desc) < 70:
        out.append(issue('warn', 'desc-short', f'The description is short ({len(desc)} characters). Aim for 120–160.'))
    elif len(desc) > 170:
        out.append(issue('warn', 'desc-long', f'The description is long ({len(desc)} characters). Results cut it off after about 160.'))
    if not p.lang:
        out.append(issue('warn', 'lang', 'The page does not say its language (<html lang="en">).'))
    h1 = [x for x in p.headings if x[0] == 1]
    if not h1:
        out.append(issue('error', 'h1-missing', 'The page has no main heading (H1).'))
    elif len(h1) > 1:
        for _, t, cms in h1[1:]:
            out.append(issue('warn', 'h1-many', f'More than one main heading (H1): "{t[:60]}".', cms, 'Make it an H2.'))
    last = 0
    for lvl, t, cms in p.headings:
        if last and lvl > last + 1:
            out.append(issue('info', 'heading-skip', f'Heading level jumps from H{last} to H{lvl}: "{t[:60]}".', cms))
        last = lvl
    for img in p.imgs:
        src = img.get('src', '')
        if 'alt' not in img:
            out.append(issue('warn', 'img-alt', f'A picture has no description (alt): {src[-60:]}', img['cms'], 'Select it and describe it.'))
        if not (img.get('width') and img.get('height')):
            out.append(issue('info', 'img-size-attrs', f'A picture has no width and height: {src[-60:]}. Publishing adds them.', img['cms']))
        if images is not None:
            local = resolve_local(rel, src)
            size = images.get(local) if local else None
            if size and size > 1024 * 1024:
                out.append(issue('error', 'img-heavy', f'A picture is {size // 1024} KB: {src[-60:]}. Keep pictures under 300 KB.', img['cms'], target=local))
            elif size and size > 300 * 1024:
                out.append(issue('warn', 'img-heavy', f'A picture is {size // 1024} KB: {src[-60:]}. Keep pictures under 300 KB.', img['cms'], target=local))
    canon = next((h for r, h in p.links if 'canonical' in r.split()), None)
    if not canon:
        out.append(issue('info', 'canonical', 'No canonical address in the draft. Publishing adds the page\'s own address on the primary domain.'))
    elif site_url() and canon.startswith('http') and urllib.parse.urlparse(canon).netloc != urllib.parse.urlparse(site_url()).netloc:
        out.append(issue('warn', 'canonical-other', f'The canonical address points to another site: {canon}'))
    if 'noindex' in (p.metas.get('robots') or '').lower():
        out.append(issue('warn', 'noindex', 'Search engines are told not to list this page (noindex).'))
    for key, label in (('og:title', 'sharing title'), ('og:description', 'sharing description'), ('og:image', 'sharing picture')):
        if not p.metas.get(key):
            out.append(issue('info', 'og', f'No {label} ({key}): links shared on social sites look plain.'))
    if not p.metas.get('twitter:card'):
        out.append(issue('info', 'twitter', 'No twitter:card: links shared on X look plain.'))
    for raw in p.jsonld:
        try:
            data = json.loads(raw)
        except ValueError as e:
            out.append({**issue('error', 'jsonld-invalid', f'Structured data is not valid JSON{_where(e)}.'), 'repairable': FIX.lenient(raw) is not None})
            continue
        items = data if isinstance(data, list) else data.get('@graph', [data]) if isinstance(data, dict) else []
        if isinstance(data, dict) and '@context' not in data:
            out.append(issue('warn', 'jsonld-context', 'Structured data has no @context.'))
        for it in items:
            if isinstance(it, dict) and '@type' not in it:
                out.append(issue('warn', 'jsonld-type', 'A structured data item has no @type.'))
    if known is not None:
        seen = set()
        for href, cms in p.anchors:
            local = resolve_local(rel, href)
            if local is None or local in seen:
                continue
            seen.add(local)
            if not exists(local, known):
                out.append(issue('error', 'link-broken', f'Broken link to /{local}', cms, target=local))
    return p, out


def site_pages():
    """Draft pages (site/) and pages features make, with their text."""
    out = {CTX.rel_of(f): CTX.read(f) for f in CTX.walk(CTX.SITE, CTX.PAGE_EXT)}
    for rel, text in CTX.feature_pages().items():
        if rel.endswith(tuple(CTX.PAGE_EXT)):
            out.setdefault(rel, text)
    return out


def known_paths(pages):
    """Every address the published site answers: the drafts, pages features make, and the files Publish writes (llms.txt,
    sitemap.xml, the Markdown copies...)."""
    known = {CTX.rel_of(f) for f in CTX.walk(CTX.SITE)} | set(CTX.feature_pages()) | set(pages)
    try:
        known |= set(CTX.generated_files(CTX.SITE))
    except Exception:
        known |= {'robots.txt', 'sitemap.xml', 'llms.txt', 'llms-full.txt'}
    if site_url():
        known.add('sitemap.xml')
    if conf()['llms'].get('markdown', True):
        known |= {md_rel(r) for r in pages}
    return known


def site_facts(pages, c):
    """What a page's checks need to know about the others: the addresses there are, who has which title, who links where."""
    f = {'known': known_paths(pages), 'made': set(CTX.feature_pages()), 'titles': {}, 'descs': {}, 'linked': {},
         'images': {CTX.rel_of(x): x.stat().st_size for x in CTX.walk(CTX.SITE, {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif'})}}
    for rel, text in pages.items():
        text = SITE.head(text, rel, c)
        p = _parsed(rel, text)
        if not SITE.skipped(rel, text):
            f['titles'].setdefault(re.sub(r'\s+', ' ', p.title).strip(), []).append(rel)
            f['descs'].setdefault((p.metas.get('description') or '').strip(), []).append(rel)
        for href, _ in p.anchors:
            local = resolve_local(rel, href)
            if local is not None:
                for cand in (local, local.rstrip('/') + '/index.html', local + '.html', 'index.html' if local in ('', '/') else None):
                    if cand:
                        f['linked'].setdefault(cand, set()).add(rel)
    for x in c['footerLinks']:                          # links the build adds to every footer
        f['linked'].setdefault(x['path'], set()).add('')
    try:
        from features import consent
        if consent.policy_exists() and consent.conf()['policy']['footerLink']:
            for cand in (consent.policy_url().strip('/') + '/index.html', consent.policy_url().strip('/') + '.html'):
                f['linked'].setdefault(cand, set()).add('')
    except Exception:
        pass
    return f


def page_result(rel, text, c, f, ai_ok):
    p, issues = check_page(rel, SITE.head(text, rel, c), c, f['known'], f['images'])
    t = re.sub(r'\s+', ' ', p.title).strip()
    d = (p.metas.get('description') or '').strip()
    noindex = 'noindex' in (p.metas.get('robots') or '').lower()
    private = noindex or rel.rsplit('/', 1)[-1].startswith('404')
    if private:                                         # search engines do not list it: its title and description are nobody's problem
        on_purpose = rel in c['hidden'] or not noindex or (p.main_words or len(p.words)) <= SITE.UTILITY_WORDS or rel.rsplit('/', 1)[-1].startswith('404')
        issues = [i for i in issues if i['code'] not in FIX.SEO_ONLY and not (i['code'] == 'noindex' and on_purpose)]
    else:
        dup_t, dup_d = [x for x in f['titles'].get(t, []) if x != rel], [x for x in f['descs'].get(d, []) if x != rel]
        if t and dup_t:
            issues.append(issue('warn', 'title-dup', f'Same title as {", ".join(CTX.page_url(x) for x in dup_t[:3])}.'))
        if d and dup_d:
            issues.append(issue('warn', 'desc-dup', f'Same description as {", ".join(CTX.page_url(x) for x in dup_d[:3])}.'))
        if rel != 'index.html' and not f['linked'].get(rel, set()) - {rel}:
            issues.append(issue('warn', 'orphan', 'No other page links here, so visitors and crawlers struggle to find it.'))
    made, seen, out = rel in f['made'], set(), []
    for i in issues:
        i['id'] = FIX.key(rel, i)
        if i['id'] in seen:                             # the same picture or heading twice is one problem
            continue
        seen.add(i['id'])
        i['act'] = FIX.offer(rel, i, made, ai_ok)
        out.append(i)
    order = {'error': 0, 'warn': 1, 'info': 2}
    out.sort(key=lambda i: order[i['severity']])
    return {'path': rel, 'title': t, 'url': CTX.page_url(rel), 'made': made, 'noindex': noindex, 'issues': out, 'answer': answerability(p, rel, c)}


def checked(rel, pages=None):
    """One page's checks, as run_checks() has them."""
    c, pages = conf(), pages or site_pages()
    return page_result(rel, pages[rel], c, site_facts(pages, c), FIX.ai_ready())


def run_checks():
    c, pages = conf(), site_pages()
    f, ai_ok = site_facts(pages, c), FIX.ai_ready()
    results = [page_result(rel, text, c, f, ai_ok) for rel, text in sorted(pages.items())]
    skip, ignored = set(c['ignored']), []
    for r in results:
        ignored += [{'path': r['path'], 'url': r['url'], 'id': i['id'], 'message': i['message']} for i in r['issues'] if i['id'] in skip]
        r['issues'] = [i for i in r['issues'] if i['id'] not in skip]
    return {'pages': results, 'time': CTX.stamp(), 'ignored': ignored, 'auto': len(automatic(results, [r for r in pages if not r.endswith('404.html')])),
            'counts': {k: sum(1 for r in results for i in r['issues'] if i['severity'] == k) for k in ('error', 'warn', 'info')}}


def automatic(results, rels):
    """The problems "Fix all" takes on: those with no question to ask (a broken link only when it is plain where it should go)."""
    out, links = [], set()
    for r in results:
        words = set()
        for i in r['issues']:
            kind = (i.get('act') or {}).get('kind')
            if i['severity'] == 'info' or i['code'] == 'noindex':
                continue
            if kind == 'ai' and i['code'] in FIX.TITLE + FIX.DESC:
                which = 'title' if i['code'] in FIX.TITLE else 'description'
                if which in words:                      # one new title settles every problem with the title
                    continue
                words.add(which)
            elif kind == 'link':
                best = FIX.nearest(i['target'], rels)
                if i['target'] in links or not best or best[0][1] < FIX.AUTO_LINK:
                    continue
                links.add(i['target'])                  # put right on every page at once
            elif kind not in ('auto', 'ai'):
                continue
            out.append((r['path'], i))
    return out


# ---------------------------------------------------------------- structured data, injected into every page

def jsonld_for(rel, text, c):
    if not c.get('structuredData', True):
        return []
    s = CTX.settings()
    base = site_url()
    org = c['org']
    name = org.get('name') or s['siteName']
    p = Page(text)
    have = ' '.join(p.jsonld)
    graph = []
    home = rel in ('index.html', 'index.htm')
    if home and '"Organization"' not in have and name:
        o = {'@type': org.get('type') or 'Organization', 'name': name}
        if org.get('url') or base:
            o['url'] = org.get('url') or base + '/'
        logo = org.get('logo') or site_logo()          # the site logo (Settings > Branding) when none is given here
        if logo:
            o['logo'] = logo if logo.startswith('http') or not base else base + '/' + logo.lstrip('/')
        if org.get('description'):
            o['description'] = org['description']
        if org.get('email'):
            o['email'] = org['email']
        if org.get('telephone'):
            o['telephone'] = org['telephone']
        addr = {k: v for k, v in (org.get('address') or {}).items() if v}
        if addr:
            o['address'] = {'@type': 'PostalAddress', **{ADDRESS_KEYS[k]: v for k, v in addr.items() if k in ADDRESS_KEYS}}
        same = [u for u in org.get('sameAs') or [] if str(u).startswith('http')]
        same += [u for u in (s.get('social') or {}).values() if u.startswith('https://') and u not in same]   # Settings > Social media
        if same:
            o['sameAs'] = same
        graph.append(o)
    if home and '"WebSite"' not in have and base:
        w = {'@type': 'WebSite', 'name': s['siteName'] or name, 'url': base + '/'}
        if c.get('searchUrl'):
            target = c['searchUrl'] if c['searchUrl'].startswith('http') else base + '/' + c['searchUrl'].lstrip('/')
            if '{search_term_string}' in target:
                w['potentialAction'] = {'@type': 'SearchAction', 'target': {'@type': 'EntryPoint', 'urlTemplate': target},
                                        'query-input': 'required name=search_term_string'}
        graph.append(w)
    pc = (c.get('pages') or {}).get(rel) or {}
    typed = re.search(r'"@type"\s*:\s*"(Article|BlogPosting|NewsArticle|FAQPage|AboutPage|ContactPage|CollectionPage)"', have)
    if base and '"WebPage"' not in have and (not typed or pc.get('about') or pc.get('keywords')):   # a post has its Article: topics still go in
        wp = {'@type': pc.get('type') or 'WebPage', 'name': re.sub(r'\s+', ' ', p.title).strip() or name, 'url': page_url(rel)}
        desc = pc.get('description') or pc.get('summary') or p.metas.get('description')
        if desc:
            wp['description'] = desc
        if pc.get('keywords'):
            wp['keywords'] = ', '.join(pc['keywords'])
        if pc.get('about'):
            wp['about'] = [{'@type': 'Thing', 'name': a} for a in pc['about']]
        graph.append(wp)
    if c.get('breadcrumbs', True) and base and not home and '"BreadcrumbList"' not in have:
        parts = [x for x in CTX.page_url(rel).strip('/').split('/') if x]
        items = [{'@type': 'ListItem', 'position': 1, 'name': s['siteName'] or 'Home', 'item': base + '/'}]
        for i, seg in enumerate(parts):
            last = i == len(parts) - 1
            label = re.sub(r'\s+', ' ', p.title).split('|')[0].split(' – ')[0].strip() if last and p.title.strip() else seg.replace('-', ' ').replace('.html', '').title()
            items.append({'@type': 'ListItem', 'position': i + 2, 'name': label, 'item': base + '/' + '/'.join(parts[:i + 1]) + ('' if last and parts[-1].endswith('.html') else '/')})
        graph.append({'@type': 'BreadcrumbList', 'itemListElement': items})
    extra = pc.get('jsonld')
    if extra:
        try:
            e = json.loads(extra) if isinstance(extra, str) else extra
            graph.extend(e if isinstance(e, list) else e.get('@graph', [e]))
        except ValueError:
            pass
    return graph


def transform_html(text, rel, env, ctx):
    if '</head>' not in text:
        return text
    c = conf()
    text = SITE.head(text, rel, c)      # Search & AI's title and description for this page, one title format, hidden from search or not
    text = re.sub(r'\s*<script type="application/ld\+json" data-cms-seo>.*?</script>', '', text, flags=re.S)
    add = []
    graph = jsonld_for(rel, text, c)
    if graph:
        data = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, separators=(',', ':'))
        add.append('<script type="application/ld+json" data-cms-seo>' + data.replace('</', '<\\/') + '</script>')
    summary = summary_of(rel, c)
    site = c['site']
    if not re.search(r'<meta[^>]+name=["\']description["\']', text, re.I):
        desc = summary or site.get('description')        # the page's own AI summary first, then the site-wide default
        if desc:
            add.append(f'<meta name="description" content="{htmllib.escape(desc)}">')
    add += site_head(text, env, site)
    if add:
        text = text.replace('</head>', '\n'.join(add) + '\n</head>', 1)
    text = FIX.footer_links(text, rel, c)
    if env == CTX.PROD and site.get('bodyCode') and 'data-cms-body-code' not in text:
        i = text.lower().rfind('</body')
        snippet = f'<!-- data-cms-body-code -->{site["bodyCode"]}'
        text = text[:i] + snippet + text[i:] if i >= 0 else text + snippet
    return text


ADDRESS_KEYS = {'street': 'streetAddress', 'locality': 'addressLocality', 'region': 'addressRegion', 'postalCode': 'postalCode', 'country': 'addressCountry'}
ROBOTS = {'': '', 'large': 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1',
          'noarchive': 'index, follow, noarchive', 'nosnippet': 'index, follow, nosnippet'}


def site_logo():
    """The address of the site logo uploaded in Settings > Branding, or ''."""
    try:
        from features import sitelogo
        got = sitelogo.logo()
        return '/' + got[0] if got else ''
    except Exception:
        return ''


def _has_meta(text, key):
    return bool(re.search(rf'<meta\b[^>]*\b(?:name|property)\s*=\s*["\']{re.escape(key)}["\']', text, re.I))


def site_head(text, env, site):
    """Site-wide defaults and additions for <head>. A page's own tags always win."""
    out = []
    image = (site.get('image') or '').strip()
    if image:
        url = image if image.startswith('http') else (site_url() + '/' + image.lstrip('/')) if site_url() else ''
        if url and not _has_meta(text, 'og:image'):
            out.append(f'<meta property="og:image" content="{htmllib.escape(url)}">')
        if url and not _has_meta(text, 'twitter:image'):
            out.append(f'<meta name="twitter:image" content="{htmllib.escape(url)}">')
        if url and not _has_meta(text, 'twitter:card'):
            out.append('<meta name="twitter:card" content="summary_large_image">')
    robots = ROBOTS.get(site.get('robots') or '', '')
    if robots and (env == 'preview' or not CTX.noindex(env)):     # test environments already carry noindex
        if not _has_meta(text, 'robots'):
            out.append(f'<meta name="robots" content="{robots}">')
    if env == CTX.PROD:
        for key, name in (('google', 'google-site-verification'), ('bing', 'msvalidate.01')):
            if site.get(key) and not _has_meta(text, name):
                out.append(f'<meta name="{name}" content="{htmllib.escape(site[key])}">')
        if site.get('headCode') and 'data-cms-head-code' not in text:
            out.append(f'<!-- data-cms-head-code -->{site["headCode"]}')
    return out


# ---------------------------------------------------------------- llms.txt, IndexNow key

_PARSED = {}


def _parsed(rel, text):
    """Page(text), parsed once per version of a page: the Publishing screen asks for llms.txt on every look."""
    key = (rel, len(text), hash(text))
    page = _PARSED.get(key)
    if page is None:
        if len(_PARSED) > 20000:
            _PARSED.clear()
        page = _PARSED[key] = Page(text)
    return page


def _llms(src, c):
    s = CTX.settings()
    name = c['org'].get('name') or s['siteName'] or 'Website'
    texts = {CTX.rel_of(f, src): CTX.read(f) for f in CTX.walk(src, CTX.PAGE_EXT)}
    if src == CTX.SITE:                             # the drafts: pages features make are published too
        for rel, text in CTX.feature_pages().items():
            if rel.endswith(tuple(CTX.PAGE_EXT)):
                texts.setdefault(rel, text)
    pages = []
    for rel in sorted(texts, key=lambda r: (r not in ('index.html', 'index.htm'), r.count('/'), r)):
        text = SITE.head(texts[rel], rel, c)
        if rel.rsplit('/', 1)[-1] == '404.html' or re.search(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', text, re.I):
            continue
        pages.append((rel, _parsed(rel, text)))
    by_rel = dict(pages)
    home = by_rel.get('index.html')
    about = c['site'].get('about') or c['org'].get('description') or summary_of('index.html', c) or (home.metas.get('description') if home else '') or ''
    lines = [f'# {name}', '']
    if about:
        lines += [f'> {about}', '']
    if c['llms'].get('intro'):
        lines += [c['llms']['intro'].strip(), '']

    md = c['llms'].get('markdown', True)

    def item(rel, p):
        t = re.sub(r'\s+', ' ', p.title).strip() or rel
        d = summary_of(rel, c) or (p.metas.get('description') or '').strip()
        return f'- [{t}]({md_url(page_url(rel)) if md else page_url(rel)})' + (f': {d}' if d else '')   # llms.txt: links to the .md copies
    used = set()
    for sec in c['llms'].get('sections') or []:
        rels = [r for r in sec.get('pages') or [] if r in by_rel]
        if rels:
            lines += [f'## {sec.get("title") or "Pages"}', ''] + [item(r, by_rel[r]) for r in rels] + ['']
            used.update(rels)
    groups = {}
    for rel, p in pages:
        if rel in used:
            continue
        top = rel.split('/')[0] if '/' in rel else ''
        if top and sum(1 for r, _ in pages if r.startswith(top + '/') and r not in used) < 2:
            top = ''                                # a folder with one page is just a page
        groups.setdefault(top, []).append((rel, p))
    for top in sorted(groups, key=lambda g: (g != '', g)):
        lines += [f'## {top.replace("-", " ").title() if top else "Pages"}', ''] + [item(r, p) for r, p in groups[top]] + ['']
    full = None
    if c['llms'].get('full', True):
        parts = [f'# {name}', '']
        if about:
            parts += [f'> {about}', '']
        for rel, p in pages:
            top, extra = OPT.markdown_extras((c.get('pages') or {}).get(rel))
            parts += ['---', '', f'Source: {page_url(rel)}', ''] + ([top] if top else []) + [visible_markdown(p), ''] + ([extra, ''] if extra else [])
        full = '\n'.join(parts).strip() + '\n'
    return '\n'.join(lines).strip() + '\n', full


MD_MARK = 'data-cms-md'


def finish_build(folder, env, ctx):
    """After every build step: a Markdown copy of each page that search engines may list (about/index.md next to
    about/index.html), and a <link rel="alternate" type="text/markdown"> in the page pointing at it. A .md file the site
    has of its own is kept as it is."""
    c = conf()
    if env == 'preview' or not c['llms'].get('markdown', True):
        return
    from . import _md_export as MDX
    base = site_url() if env == CTX.PROD else ''
    own = {CTX.rel_of(f, folder) for f in CTX.walk(folder, {'.md'})}
    recs = {}                                       # the Search & AI record of each page, by its address
    for r, rec in (c.get('pages') or {}).items():
        try:
            recs[CTX.page_url(r)] = rec
        except Exception:
            pass
    for f in CTX.walk(folder, CTX.PAGE_EXT):
        rel = CTX.rel_of(f, folder)
        if rel.rsplit('/', 1)[-1] in ('404.html', '404.htm') or rel.startswith(('_cms/', 'assets/')):
            continue
        text = CTX.read(f)
        if re.search(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', CTX.unmark(text), re.I) or 'data-cms-redirect' in text \
                or re.search(r'<meta[^>]+http-equiv=["\']refresh', text, re.I):
            continue                                # private pages, and redirect stubs
        mrel = md_rel(rel)
        if mrel in own:
            continue
        u = '/' + rel
        u = u[:-len('index.html')] if u.endswith('/index.html') else u
        try:
            md = MDX.markdown(text, base + u if base else '', time.strftime('%Y-%m-%d', time.gmtime(f.stat().st_mtime)))
        except Exception:
            continue
        top, extra = OPT.markdown_extras(recs.get(u))
        if top:                                     # the summary right under the front matter, facts and questions at the end
            m2 = re.match(r'(---\n.*?\n---\n\n?)', md, re.S)
            md = (md[:m2.end()] + top + '\n' + md[m2.end():]) if m2 else top + '\n' + md
        if extra:
            md = md.rstrip('\n') + '\n\n' + extra + '\n'
        (folder / mrel).write_text(md, encoding='utf-8')
        if MD_MARK not in text:
            tag = f'<link rel="alternate" type="text/markdown" href="/{htmllib.escape(mrel)}" {MD_MARK}>'
            m = re.search(r'</head\s*>', text, re.I)
            if m:
                f.write_text(text[:m.start()] + tag + text[m.start():], encoding='utf-8')


def generated(src, env, ctx):
    c = conf()
    out = {}
    if c['llms'].get('enabled', True):
        short, full = _llms(src, c)
        if c['llms'].get('markdown', True):
            short = short.rstrip('\n') + ('\n\n## Markdown\n\nEvery page above has a Markdown copy at the same address ending in index.md '
                                          '(or .md): the page\'s main content, for agents. Browsers get the HTML page as before.\n')
        out['llms.txt'] = short
        if full:
            out['llms-full.txt'] = full
    k = c['indexnow']
    if env == CTX.PROD and k.get('enabled') and re.fullmatch(r'[a-zA-Z0-9-]{8,128}', k.get('key') or ''):
        out[f'{k["key"]}.txt'] = k['key']
    return out


def _endpoint():
    return CTX.envfile.get('INDEXNOW_ENDPOINT') or 'https://api.indexnow.org/indexnow'


def _url_queue():
    """Take the URL registry's queue: old and new addresses of moved pages, removed pages (they answer 301 or 410 now)."""
    try:
        from features import _urls_core as urls_core
        with urls_core.lock:
            q = urls_core.load(urls_core.QUEUE, {'urls': []})
            if q.get('urls'):
                urls_core.save(urls_core.QUEUE, {'urls': []})
            return q.get('urls') or []
    except Exception:
        return []


def search_result(entry, key, state, note, ctx=None):
    """Write one search engine's result on the publish's log entry: the publish checklist shows it."""
    entry.setdefault('search', {})[key] = {'state': state, 'note': str(note)[:300], 'time': CTX.stamp()}
    try:
        (ctx or CTX).save_entry(entry)
    except Exception:
        pass


def after_live(env, entry, ctx):
    """Once the published version is live on the host: tell IndexNow (Bing, Yandex, Seznam, Naver...) which pages
    changed. Production only. Before, it ran at publish time, so engines could crawl the version the host still had."""
    c = conf()
    k = c['indexnow']
    if env != CTX.PROD:
        return
    why = ('Search engines may not list the live site (Settings)' if not CTX.settings()['liveIndexing'] else
           'Not turned on (Website health › Connections › IndexNow)' if not k.get('enabled') or not k.get('key') else
           'The site address is not set' if not site_url() else '')
    if why:
        return search_result(entry, 'indexnow', 'skipped', why, ctx)  # the registry's queue is kept until IndexNow can be told
    moved = _url_queue()                                # addresses the URL registry saw move or go (features/urls.py)
    own = urllib.parse.urlparse(site_url()).netloc
    urls = sorted({page_url(rel) for rel in entry.get('pages') or []} | {u for u in moved if urllib.parse.urlparse(u).netloc == own})
    if not urls:
        return search_result(entry, 'indexnow', 'skipped', 'No page changed: nothing to tell', ctx)
    host = urllib.parse.urlparse(site_url()).hostname or urllib.parse.urlparse(site_url()).netloc   # the bare host name, as IndexNow expects
    body = {'host': host, 'key': k['key'], 'keyLocation': f'{site_url()}/{k["key"]}.txt', 'urlList': urls[:10000]}
    rec = {'urls': len(urls)}
    try:
        req = urllib.request.Request(_endpoint(), data=json.dumps(body).encode(), method='POST',
                                     headers={'Content-Type': 'application/json; charset=utf-8'})
        with urllib.request.urlopen(req, timeout=15) as r:
            rec['status'] = r.status
    except urllib.error.HTTPError as e:
        rec['status'], rec['error'] = e.code, {400: 'Bad request', 403: 'Key not found at the site yet', 422: 'Addresses do not match the host',
                                               429: 'Too many requests'}.get(e.code, e.reason)
    except Exception as e:
        rec['error'] = str(e)[:200]
    ok = rec.get('status', 0) < 300 and not rec.get('error')
    CTX.store.log('indexnow', 'seo:indexnow', f'IndexNow {"accepted" if ok else "refused"} {len(urls)} changed page{"s" if len(urls) != 1 else ""}'
                  + ('' if ok else f': {rec.get("error") or rec.get("status")}'), urls=len(urls), status=rec.get('status'), error=rec.get('error', ''),
                  **({'urlList': urls[:10000]} if len(urls) <= 1000 else {}))    # the addresses sent (Website health › Submit shows them)
    search_result(entry, 'indexnow', 'done' if ok else 'failed',
                  f'Told about {len(urls)} changed page{"s" if len(urls) != 1 else ""}' if ok else f'IndexNow refused: {rec.get("error") or rec.get("status")}', ctx)


# ---------------------------------------------------------------- crawler access

def crawlers():
    s = CTX.settings()
    robots = CTX.robots_txt(CTX.SITE, CTX.PROD)
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots.splitlines())
    out = []
    groups = [('Search engines', SEARCH_BOTS), ('AI answer engines (cite your pages)', [b for b in ANSWER_BOTS if b != 'Bingbot']),
              ('AI training crawlers', CTX.AI_BOTS)]
    for label, bots in groups:
        for bot in bots:
            allowed = rp.can_fetch(bot, '/')
            server_block = s['blockAiBots'] and bot in CTX.AI_BOTS
            ok = allowed and not server_block and s['liveIndexing']
            why = ('Search listing is switched off' if not s['liveIndexing'] else
                   'Blocked: AI training crawlers are turned away' if server_block else
                   'robots.txt disallows it' if not allowed else 'Can read the site')
            out.append({'group': label, 'bot': bot, 'allowed': ok, 'why': why})
    return {'robots': robots, 'bots': out, 'liveIndexing': s['liveIndexing'], 'blockAiBots': s['blockAiBots']}


def _where(e):
    """' (line 1, column 2)' for a JSON error, in place of the parser's own wording."""
    return f' (line {e.lineno}, column {e.colno})' if getattr(e, 'lineno', None) else ''


# ---------------------------------------------------------------- PageSpeed Insights

def pagespeed(url, strategy):
    endpoint = CTX.envfile.get('PAGESPEED_ENDPOINT') or 'https://www.googleapis.com/pagespeedonline/v5/runPagespeed'
    q = [('url', url), ('strategy', strategy)] + [('category', x) for x in ('performance', 'accessibility', 'best-practices', 'seo')]
    key = CTX.envfile.get('PAGESPEED_API_KEY')
    if key:
        q.append(('key', key))
    try:
        with urllib.request.urlopen(endpoint + '?' + urllib.parse.urlencode(q), timeout=120) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get('error', {}).get('message', '')
        except Exception:
            msg = ''
        raise ValueError(f'PageSpeed Insights answered {e.code}: {msg[:200] or e.reason}')
    except Exception as e:
        raise ValueError(f'PageSpeed Insights could not be reached: {e}')
    lh = data.get('lighthouseResult') or {}
    cats = lh.get('categories') or {}
    audits = lh.get('audits') or {}
    scores = {k: round((cats.get(k) or {}).get('score', 0) * 100) if (cats.get(k) or {}).get('score') is not None else None
              for k in ('performance', 'accessibility', 'best-practices', 'seo')}
    metrics = {k: (audits.get(k) or {}).get('displayValue', '') for k in
               ('largest-contentful-paint', 'cumulative-layout-shift', 'total-blocking-time', 'first-contentful-paint', 'speed-index')}
    opps = []
    for aid, a in audits.items():
        if a.get('score') is not None and a['score'] < 0.9 and a.get('scoreDisplayMode') in ('metricSavings', 'numeric', 'binary'):
            saving = ((a.get('details') or {}).get('overallSavingsMs') or 0)
            if aid in metrics:
                continue
            opps.append({'id': aid, 'title': a.get('title', aid), 'display': a.get('displayValue', ''), 'savingMs': saving, 'score': a['score']})
    opps.sort(key=lambda o: (-o['savingMs'], o['score']))
    return {'url': url, 'strategy': strategy, 'time': CTX.stamp(), 'scores': scores, 'metrics': metrics, 'opportunities': opps[:10]}


# ---------------------------------------------------------------- admin API

def get_seo(h, login):
    c = conf()
    c['indexnowEndpointHost'] = urllib.parse.urlparse(_endpoint()).netloc
    c['siteUrl'] = site_url()
    c['siteName'] = CTX.settings()['siteName']
    c['ai'] = ('POST', 'ai/complete') in CTX.features.ROUTES and bool(CTX.envfile.get('ANTHROPIC_API_KEY'))   # the tester needs the Claude key
    c['pagespeed'] = CTX.store.get('seo/pagespeed', {}) or {}
    c['canCode'] = CTX.can(login, 'settings.manage')
    if not c['canCode']:
        c['site'] = {k: v for k, v in c['site'].items() if k not in ('headCode', 'bodyCode')}
    c['siteLogo'] = site_logo()
    c['social'] = [u for u in (CTX.settings().get('social') or {}).values() if u]
    c['indexnowLog'] = [{'time': CTX.stamp(CTX.datetime.datetime.fromtimestamp(r['time'])), 'urls': r.get('urls', 0),
                         'status': r.get('status'), 'error': r.get('error', '')} for r in CTX.store.activity(30, target='seo:indexnow')]
    h.json(c)


def post_seo_settings(h, login):
    b = h.body_json()
    with _lock:
        c = conf()
        if 'org' in b:
            o = b['org'] or {}
            c['org'] = {'type': o.get('type') if o.get('type') in ('Organization', 'Corporation', 'LocalBusiness', 'NGO', 'EducationalOrganization', 'Person') else 'Organization',
                        'name': str(o.get('name', ''))[:120], 'url': str(o.get('url', ''))[:300], 'logo': str(o.get('logo', ''))[:300],
                        'description': str(o.get('description', ''))[:500], 'email': str(o.get('email', ''))[:200],
                        'sameAs': [str(u).strip() for u in (o.get('sameAs') or []) if str(u).strip().startswith('http')][:20],
                        'telephone': str(o.get('telephone', '')).strip()[:40],
                        'address': {k: str((o.get('address') or {}).get(k, '')).strip()[:120] for k in ADDRESS_KEYS}}
        for k in ('structuredData', 'breadcrumbs'):
            if k in b:
                c[k] = bool(b[k])
        if 'searchUrl' in b:
            c['searchUrl'] = str(b['searchUrl'] or '').strip()[:300]
        if 'llms' in b:
            l = b['llms'] or {}
            c['llms'] = {'enabled': bool(l.get('enabled', True)), 'full': bool(l.get('full', True)), 'markdown': bool(l.get('markdown', True)),
                         'intro': str(l.get('intro', ''))[:2000],
                         'sections': [{'title': str(x.get('title', ''))[:80], 'pages': [str(p) for p in x.get('pages') or []][:200]}
                                      for x in (l.get('sections') or [])][:20]}
        if 'site' in b:
            c['site'] = clean_site(b['site'] or {}, c['site'], CTX.can(login, 'settings.manage'))
        if 'indexnow' in b:
            on = bool((b['indexnow'] or {}).get('enabled'))
            c['indexnow']['enabled'] = on
            if on and not c['indexnow'].get('key'):
                c['indexnow']['key'] = secrets.token_hex(16)
        save_conf(c)
    get_seo(h, login)


VERIFY = re.compile(r'^[A-Za-z0-9_\-=+/.:]{6,200}$')


def _verification(v, label):
    v = str(v or '').strip()
    m = re.search(r'content\s*=\s*["\']([^"\']+)["\']', v)          # the whole <meta> tag pasted
    if m:
        v = m.group(1).strip()
    if v and not VERIFY.match(v):
        raise ValueError(f'The {label} code looks wrong. Paste the code, or the whole <meta> tag {label} gives you.')
    return v


def _code(v, label):
    v = str(v or '').strip()
    if len(v) > 20000:
        raise ValueError(f'The {label} code is too long (20,000 characters at most).')
    if re.search(r'</?(?:head|body|html)\b', v, re.I):
        raise ValueError(f'The {label} code can\'t contain <head>, <body> or <html> tags. Paste only what goes inside.')
    return v


def clean_site(b, old, may_code):
    out = dict(old)
    if 'description' in b:
        out['description'] = re.sub(r'\s+', ' ', str(b['description'] or '')).strip()[:300]
    if 'image' in b:
        img = str(b['image'] or '').strip()
        if img and not re.match(r'^(https://|/)[^\s<>"\']+$', img):
            raise ValueError('The social image address starts with / or https://')
        out['image'] = img[:500]
    if 'robots' in b:
        if b['robots'] not in ROBOTS:
            raise ValueError('Choose a robots setting from the list')
        out['robots'] = b['robots']
    if 'google' in b:
        out['google'] = _verification(b['google'], 'Google')
    if 'bing' in b:
        out['bing'] = _verification(b['bing'], 'Bing')
    if 'about' in b:
        out['about'] = str(b['about'] or '').strip()[:1000]
    for k, label in (('headCode', 'head'), ('bodyCode', 'body')):
        if k in b:
            if not may_code:
                raise ValueError('Only an admin can change the code added to every page')
            out[k] = _code(b[k], label)
    return out


SEARCH_FORM = re.compile(r'<form\b([^>]*)>(.*?)</form>', re.I | re.S)


def find_search(pages):
    """A search form on the site: {'page', 'url'} with {search_term_string} where the words go, or None."""
    for rel, text in pages.items():
        for m in SEARCH_FORM.finditer(text):
            attrs, inner = m.group(1), m.group(2)
            if 'role="search"' not in attrs and not re.search(r'type\s*=\s*["\']?search', inner, re.I):
                continue
            action = re.search(r'\baction\s*=\s*["\']([^"\']*)["\']', attrs)
            name = re.search(r'<input\b[^>]*\bname\s*=\s*["\']([\w-]+)["\']', inner, re.I)
            if action and action.group(1) and name and (re.search(r'\bmethod\s*=\s*["\']?get', attrs, re.I) or 'method' not in attrs.lower()):
                act = action.group(1)
                if act.startswith(('http', '/')) or not act.startswith(('#', 'javascript:')):
                    url = act if act.startswith(('http', '/')) else '/' + act
                    return {'page': rel, 'url': f'{url}{"&" if "?" in url else "?"}{name.group(1)}={{search_term_string}}'}
    return None


def get_seo_sitewide(h, login):
    """What the Site-wide tab shows next to the settings: a search form found, and the pages FAQ data would suit."""
    pages = site_pages()
    faq, questions = [], []
    for rel, text in sorted(pages.items()):
        p = _parsed(rel, text)
        if re.search(r'"@type"\s*:\s*"FAQPage"', ' '.join(p.jsonld)) or 'data-cms-faq' in text:
            faq.append(rel)
        else:
            n = sum(1 for lvl, t, _ in p.headings if lvl >= 2 and QUESTION.match(t))
            if n >= 2:
                questions.append({'path': rel, 'questions': n})
    h.json({'search': find_search(pages), 'faqPages': faq, 'questionPages': questions[:12]})


def _lines(v, limit, n):
    if isinstance(v, str):
        v = v.split('\n')
    return [x for x in (re.sub(r'\s+', ' ', str(i)).strip()[:limit] for i in (v or [])) if x][:n]


def clean_record(b):
    """A page's Search & AI record as people send it (Search & AI › Pages, or the editor)."""
    extra = str(b.get('jsonld') or '').strip()
    if extra:
        try:
            json.loads(extra)
        except ValueError as e:
            raise ValueError(f'The structured data is not valid JSON{_where(e)}. Check the quotes, commas and brackets.')
    t = str(b.get('type') or '')
    faq = []
    for x in (b.get('faq') or [])[:10]:
        if isinstance(x, dict):
            q, a = re.sub(r'\s+', ' ', str(x.get('q') or '')).strip()[:160], re.sub(r'\s+', ' ', str(x.get('a') or '')).strip()[:500]
            if q and a:
                faq.append({'q': q, 'a': a})
    return {'title': re.sub(r'\s+', ' ', str(b.get('title') or '')).strip()[:90],
            'description': re.sub(r'\s+', ' ', str(b.get('description') or '')).strip()[:200],
            'summary': str(b.get('summary', '')).strip()[:600], 'type': t if re.fullmatch(r'[A-Za-z]{2,40}', t) else '', 'jsonld': extra,
            'faq': faq, 'facts': _lines(b.get('facts'), 300, 10), 'about': _lines(b.get('about'), 80, 8),
            'keywords': _lines(b.get('keywords'), 60, 12)}


def record_moved(old, new):
    """A page got another address: its Search & AI record, and its place in the llms.txt sections, go with it."""
    if not CTX or old == new:
        return
    with _lock:
        c = conf()
        rec = c['pages'].pop(old, None)
        if rec and new not in c['pages']:
            c['pages'][new] = rec
        hit = False
        for sec in c['llms'].get('sections') or []:
            if old in (sec.get('pages') or []):
                sec['pages'], hit = [new if x == old else x for x in sec['pages']], True
        for k in ('hidden',):
            if old in c[k]:
                c[k][new], hit = c[k].pop(old), True
        if old in c['listed']:
            c['listed'], hit = [new if x == old else x for x in c['listed']], True
        for x in c['footerLinks']:
            if x['path'] == old:
                x['path'], hit = new, True
        if rec or hit:
            save_conf(c)


REC_FIELDS = ('title', 'description', 'summary', 'type', 'jsonld', 'faq', 'facts', 'about', 'keywords')


def get_seo_page(h, login):
    """One page's Search & AI record, and the title and description its draft has."""
    rel = _page_rel(h.query())
    text = site_pages().get(rel) or ''
    p = Page(text)
    from . import ai
    h.json({'path': rel, 'url': CTX.page_url(rel), 'title': re.sub(r'\s+', ' ', p.title).strip(), 'description': (p.metas.get('description') or '').strip(),
            'record': (conf()['pages'] or {}).get(rel) or {}, 'ai': ai.configured() and CTX.can(login, 'ai.use')})


def _page_rel(b):
    rel = str(b.get('path', '')).lstrip('/')
    if not rel or '..' in rel.split('/'):
        raise ValueError('Choose a page')
    return rel


def post_seo_page(h, login):
    """Per page: search title and description, AI summary, questions answered, key facts, entities, keywords, page type,
    extra JSON-LD. A field that differs from what Claude wrote becomes the person's: optimizing every page keeps it."""
    b = h.body_json()
    rel = _page_rel(b)
    new = {k: v for k, v in clean_record(b).items() if k in b}      # only what was sent: a form with fewer fields keeps the rest
    with _lock:
        c = conf()
        old = c['pages'].get(rel) or {}
        edited = set(old.get('edited') or [])
        for k, v in new.items():
            if v != old.get(k, [] if isinstance(v, list) else ''):
                edited.add(k)
        rec = {k: v for k, v in {**old, **new}.items() if v}
        if any(rec.get(k) for k in REC_FIELDS):
            rec['edited'] = sorted(k for k in edited if k in REC_FIELDS)
            c['pages'][rel] = rec
        else:
            c['pages'].pop(rel, None)
        save_conf(c)
    h.json({'ok': True, 'page': c['pages'].get(rel, {})})


# ---------------------------------------------------------------- optimize with Claude (features/_seo_optimize.py)

def _ai_ready(login):
    from . import ai
    if not ai.configured():
        raise ValueError('Add your Claude API key in Settings › Advanced › Keys and connections first.')
    if not CTX.can(login, 'ai.use'):
        raise ValueError('Your role may not use the AI assistant.')
    return ai


def _optimizable(rel, text):
    """Pages worth a request: not the 404 page, not private (noindex) and not a redirect stub."""
    if rel.rsplit('/', 1)[-1].startswith('404') or rel.startswith(('_cms/', 'assets/')):
        return False
    return not (re.search(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', text, re.I) or re.search(r'<meta[^>]+http-equiv=["\']refresh', text, re.I))


def optimize_page(rel, text, user, overwrite=True):
    ai_mod = _ai_ready(user)
    why = ai_mod.allow(user)
    if why:
        raise ValueError(why)
    meta = {}
    res = OPT.ask_page(sys.modules[__name__], rel, text, meta)
    with _lock:
        c = conf()
        c['pages'][rel] = OPT.merge(c['pages'].get(rel), res['fields'], res['suggestions'], user, meta.get('model') or ai_mod.model(), overwrite)
        save_conf(c)
    return c['pages'][rel], meta


def post_seo_optimize_page(h, login):
    """Optimize one page now: Claude's fields replace the page's, and are saved. html: the page as it is in the editor."""
    b = h.body_json()
    rel = _page_rel(b)
    _ai_ready(login)
    text = str(b.get('html') or '') or site_pages().get(rel)
    if not text:
        raise ValueError('No such page')
    rec, meta = optimize_page(rel, text, login, overwrite=True)
    from . import ai
    h.json({'ok': True, 'page': rec, 'cost': ai.price_of(meta.get('model') or ai.model(), meta.get('usage') or {})})


SITE_KEYS = {'siteDescription': ('site', 'description'), 'orgDescription': ('org', 'description'),
             'about': ('site', 'about'), 'llmsIntro': ('llms', 'intro')}


def post_seo_optimize_site(h, login):
    """Optimize the site-wide texts: Claude writes them from the home page and the list of pages, and they are saved."""
    ai = _ai_ready(login)
    why = ai.allow(login)
    if why:
        raise ValueError(why)
    pages = site_pages()
    with _lock:
        c = conf()
        did = SITE.run(c, pages, login)             # first what needs no advice, so Claude is told it is done
        if did:
            save_conf(c)
    meta = {}
    res = OPT.ask_site(sys.modules[__name__], pages, c, meta)
    with _lock:
        c = conf()
        before = {k: c[g].get(f, '') for k, (g, f) in SITE_KEYS.items()}
        for k, v in res['fields'].items():
            g, f = SITE_KEYS[k]
            c[g][f] = v
        fresh = SITE.take(c, res['suggestions'], pages, login)
        c['siteAi'] = {'time': CTX.stamp(), 'user': login, 'before': before}
        save_conf(c)
    h.json({'ok': True, 'fields': res['fields'], 'did': did, 'suggestions': len(fresh), 'before': before, 'work': SITE.state(c, pages),
            'cost': ai.price_of(meta.get('model') or ai.model(), meta.get('usage') or {})})


def get_seo_site_work(h, login):
    h.json(SITE.state(conf(), site_pages()))


def post_seo_site_tip(h, login):
    """An answer to one of Claude's suggestions: fix, done, dismiss or undo."""
    b = h.body_json()
    if b.get('do') in ('fix', 'undo') and not CTX.can(login, 'pages.edit'):
        raise ValueError('Your role may not change pages.')
    with CTX.lock, _lock:
        c = conf()
        tip, page = SITE.answer(c, str(b.get('id') or ''), str(b.get('do') or ''), login, b.get('replace'))
        if page is not None:
            CTX.write_text(CTX.SITE / 'index.html', page, login, f'Search & AI: {tip["title"]}')
        save_conf(c)
    h.json({'ok': True, 'work': SITE.state(c, site_pages())})


def post_seo_site_hide(h, login):
    """Hide pages from search, or put one back."""
    b = h.body_json()
    rels = [str(r) for r in b.get('paths') or [b.get('path')] if r]
    pages = site_pages()
    with _lock:
        c = conf()
        for rel in rels:
            if b.get('hidden') is False:
                SITE.show(c, rel)
            elif rel in pages:
                SITE.hide(c, {rel: 'Hidden by hand'}, login)
        save_conf(c)
    h.json({'ok': True, 'work': SITE.state(c, pages)})


def post_seo_site_titles(h, login):
    """One title format on, or off (and then the next Optimize leaves it off)."""
    on = h.body_json().get('on') is True
    with _lock:
        c = conf()
        c['titles'] = {'one': True, 'time': CTX.stamp()} if on else {'off': True}
        save_conf(c)
    h.json({'ok': True, 'work': SITE.state(c, site_pages())})


def unlisted(ctx):
    """Pages search engines must not be sent to: left out of sitemap.xml."""
    return set(conf()['hidden'])


def post_seo_optimize_all(h, login):
    """Optimize every page, in the background. mode 'missing': only pages Claude has not done yet; 'all': every page again,
    keeping each field a person changed."""
    ai = _ai_ready(login)
    b = h.body_json()
    mode = 'all' if b.get('mode') == 'all' else 'missing'
    c = conf()
    pages = {r: t for r, t in site_pages().items() if _optimizable(r, t) and r not in c['hidden']}
    done = c['pages']
    todo = sorted(r for r in pages if mode == 'all' or not (done.get(r) or {}).get('ai'))
    if not todo:
        return h.json({'ok': True, 'job': None, 'pages': 0})

    def work(job):
        ok, failed, cost = 0, [], 0.0
        for i, rel in enumerate(todo):
            job.step(f'Optimizing {CTX.page_url(rel)}', i, len(todo))
            for attempt in range(30):                  # the per-minute limit: wait for it instead of failing
                why = ai.allow(login)
                if not why:
                    break
                if 'daily' in why:
                    raise RuntimeError(why + f' {ok} of {len(todo)} pages were done.')
                time.sleep(6)
            try:
                meta = {}
                res = OPT.ask_page(sys.modules[__name__], rel, site_pages().get(rel) or pages[rel], meta)
                with _lock:
                    c = conf()
                    c['pages'][rel] = OPT.merge(c['pages'].get(rel), res['fields'], res['suggestions'], login,
                                                meta.get('model') or ai.model(), overwrite=False)
                    save_conf(c)
                cost += ai.price_of(meta.get('model') or ai.model(), meta.get('usage') or {}) or 0
                ok += 1
            except Exception as e:                     # one page that fails does not stop the others
                failed.append(f'{CTX.page_url(rel)}: {str(e)[:160]}')
        job.step(f'{ok} of {len(todo)} pages optimized' + (f', {len(failed)} failed' if failed else ''), len(todo), len(todo))
        return {'ok': ok, 'failed': failed[:20], 'cost': round(cost, 4)}
    j = CTX.jobs.start('Optimizing pages with Claude', work, login)
    h.json({'ok': True, 'job': j.id, 'pages': len(todo)})


def get_seo_pages(h, login):
    """Every page with its Search & AI record and what it has now: for the Pages list."""
    c = conf()
    out = []
    for rel, text in sorted(site_pages().items(), key=lambda kv: (kv[0] not in ('index.html', 'index.htm'), kv[0])):
        if not _optimizable(rel, text) or rel in c['hidden']:
            continue
        p = _parsed(rel, text)
        rec = (c['pages'] or {}).get(rel) or {}
        out.append({'path': rel, 'url': CTX.page_url(rel), 'title': re.sub(r'\s+', ' ', p.title).strip(),
                    'description': (p.metas.get('description') or '').strip(), 'record': rec})
    from . import ai
    h.json({'pages': out, 'ai': ai.configured() and CTX.can(login, 'ai.use'), 'site': c.get('siteAi') or {}})


def get_seo_checks(h, login):
    h.json(run_checks())


def post_seo_analyze(h, login):
    """One page as it is in the editor (unsaved changes included): issues and answerability."""
    b = h.body_json()
    rel = str(b.get('path', '')).lstrip('/')
    text = str(b.get('html', ''))
    c = conf()
    p, issues = check_page(rel, SITE.head(text, rel, c), c, known_paths(site_pages()), None)
    h.json({'path': rel, 'issues': issues, 'answer': answerability(p, rel, c), 'page': (c['pages'] or {}).get(rel, {}),
            'jsonld': jsonld_for(rel, text, c)})


def post_seo_checks_fix(h, login):
    """Put one problem right, or say it is meant to be. Returns what was done and the page's checks after it."""
    b = h.body_json()
    rel, iid = _page_rel(b), str(b.get('id') or '')
    if b.get('do') in ('ignore', 'unignore'):
        with _lock:
            c = conf()
            c['ignored'] = [x for x in c['ignored'] if x != iid][-2000:] + ([iid] if b['do'] == 'ignore' else [])
            save_conf(c)
        return h.json({'ok': True})
    if not CTX.can(login, 'pages.edit'):
        raise ValueError('Your role may not change pages.')
    meta = {}
    from . import ai
    try:
        said = FIX.fix(rel, iid, login, b, meta)
    except ai.AIError as e:
        raise ValueError(str(e))
    skip = set(conf()['ignored'])
    page = checked(rel) if rel in site_pages() else None
    if page:
        page['issues'] = [i for i in page['issues'] if i['id'] not in skip]
    h.json({'ok': True, 'did': said, 'page': page, 'cost': ai.price_of(meta.get('model') or ai.model(), meta.get('usage') or {}) if meta else 0})


def get_seo_checks_link(h, login):
    """Where a broken link may have meant to go, and how many pages have it."""
    local = str(h.query().get('target') or '')
    best = FIX.nearest(local, [r for r, t in site_pages().items() if not SITE.skipped(r, t)])
    h.json({'best': [{'url': u, 'score': s} for u, s in best], 'pages': len(FIX.pages_linking(local))})


def post_seo_checks_fix_all(h, login):
    """Every problem that needs no question, in the background."""
    if not CTX.can(login, 'pages.edit'):
        raise ValueError('Your role may not change pages.')
    r = run_checks()
    todo = automatic(r['pages'], [p for p in site_pages() if not p.endswith('404.html')])
    if not todo:
        return h.json({'ok': True, 'job': None, 'todo': 0})
    j = CTX.jobs.start('Fixing the problems found', lambda job: FIX.fix_all(todo, login, job, FIX.ai_ready(login)), login)
    h.json({'ok': True, 'job': j.id, 'todo': len(todo)})


def get_seo_crawlers(h, login):
    h.json(crawlers())


def get_seo_preview(h, login):
    """What publishing writes: llms.txt, llms-full.txt and the structured data of one page."""
    rel = h.query().get('path', 'index.html')
    c = conf()
    short, full = _llms(CTX.SITE, c)
    pages = site_pages()
    graph = jsonld_for(rel, pages.get(rel, ''), c) if rel in pages else []
    h.json({'llms': short, 'llmsFull': (full or '')[:200000], 'jsonld': {'@context': 'https://schema.org', '@graph': graph} if graph else None})


def get_seo_text(h, login):
    """The words of one page, for asking an assistant about it."""
    rel = h.query().get('path', 'index.html')
    text = site_pages().get(rel)
    if text is None:
        raise ValueError('No such page')
    p = Page(text)
    h.json({'path': rel, 'title': p.title.strip(), 'text': visible_markdown(p)[:30000]})


def post_seo_pagespeed(h, login):
    b = h.body_json()
    url = str(b.get('url') or site_url() or '').strip()
    if not re.match(r'https?://', url):
        raise ValueError('PageSpeed Insights needs the public address of the live site. Set the site address in Settings.')
    res = {s: pagespeed(url, s) for s in ('mobile', 'desktop')}
    CTX.store.put('seo/pagespeed', res)
    h.json(res)


ROUTES = {
    ('GET', 'seo'): ('seo.manage', get_seo),
    ('POST', 'seo/settings'): ('seo.manage', post_seo_settings),
    ('GET', 'seo/page'): ('seo.manage', get_seo_page),
    ('POST', 'seo/page'): ('seo.manage', post_seo_page),
    ('GET', 'seo/pages'): ('seo.manage', get_seo_pages),
    ('POST', 'seo/optimize/page'): ('seo.manage', post_seo_optimize_page),
    ('POST', 'seo/optimize/site'): ('seo.manage', post_seo_optimize_site),
    ('POST', 'seo/checks/fix'): ('seo.manage', post_seo_checks_fix),
    ('GET', 'seo/checks/link'): ('seo.manage', get_seo_checks_link),
    ('POST', 'seo/checks/fix-all'): ('seo.manage', post_seo_checks_fix_all),
    ('GET', 'seo/site/work'): ('seo.manage', get_seo_site_work),
    ('POST', 'seo/site/tip'): ('seo.manage', post_seo_site_tip),
    ('POST', 'seo/site/hide'): ('seo.manage', post_seo_site_hide),
    ('POST', 'seo/site/titles'): ('seo.manage', post_seo_site_titles),
    ('POST', 'seo/optimize/all'): ('seo.manage', post_seo_optimize_all),
    ('GET', 'seo/checks'): ('seo.manage', get_seo_checks),
    ('POST', 'seo/analyze'): ('seo.manage', post_seo_analyze),
    ('GET', 'seo/crawlers'): ('seo.manage', get_seo_crawlers),
    ('GET', 'seo/preview'): ('seo.manage', get_seo_preview),
    ('GET', 'seo/text'): ('seo.manage', get_seo_text),
    ('GET', 'seo/sitewide'): ('seo.manage', get_seo_sitewide),
    ('POST', 'seo/pagespeed'): ('seo.manage', post_seo_pagespeed),
}


def on_start(ctx):
    global CTX
    CTX = ctx
