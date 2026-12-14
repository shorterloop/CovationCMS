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
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser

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
    'llms': {'enabled': True, 'full': True, 'intro': '', 'sections': []},
    'indexnow': {'enabled': False, 'key': ''},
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
        self._stack = []
        self._cap = None           # (kind, cms, parts)
        self._in = {'title': False, 'script': None, 'style': False}
        self._skip = 0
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
        if re.fullmatch(r'h[1-6]', tag):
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
        if self._cap and self._cap[0] == tag:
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

    def handle_data(self, data):
        if self._in['title']:
            self.title += data
        elif self._in['script'] is not None:
            self._script.append(data)
        elif self._in['style']:
            pass
        else:
            if self._cap:
                self._cap[2].append(data)
            if not self._skip:
                self.words.extend(data.split())

    @property
    def text(self):
        return ' '.join(self.words)


def visible_markdown(p):
    """The page's main words, as Markdown-ish text for llms-full.txt."""
    out = []
    for kind, text, _ in p.blocks:
        if kind.startswith('h'):
            out.append('\n' + '#' * min(int(kind[1]) + 1, 6) + ' ' + text)
        elif kind == 'li':
            out.append('- ' + text)
        else:
            out.append(text)
    return '\n'.join(out).strip()


# ---------------------------------------------------------------- checks

def issue(sev, code, msg, cms=None, fix=''):
    return {'severity': sev, 'code': code, 'message': msg, 'cms': cms, 'fix': fix}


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
                out.append(issue('error', 'img-heavy', f'A picture is {size // 1024} KB: {src[-60:]}. Keep pictures under 300 KB.', img['cms']))
            elif size and size > 300 * 1024:
                out.append(issue('warn', 'img-heavy', f'A picture is {size // 1024} KB: {src[-60:]}. Keep pictures under 300 KB.', img['cms']))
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
            out.append(issue('error', 'jsonld-invalid', f'Structured data is not valid JSON{_where(e)}.'))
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
                out.append(issue('error', 'link-broken', f'Broken link to /{local}', cms, 'Fix the address in Links.'))
    return p, out


def site_pages():
    """Draft pages (site/) and pages features make, with their text."""
    out = {CTX.rel_of(f): CTX.read(f) for f in CTX.walk(CTX.SITE, CTX.PAGE_EXT)}
    for rel, text in CTX.feature_pages().items():
        if rel.endswith(tuple(CTX.PAGE_EXT)):
            out.setdefault(rel, text)
    return out


def run_checks():
    c = conf()
    pages = site_pages()
    known = {CTX.rel_of(f) for f in CTX.walk(CTX.SITE)} | set(CTX.feature_pages())
    images = {CTX.rel_of(f): f.stat().st_size for f in CTX.walk(CTX.SITE, {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif'})}
    made = set(CTX.feature_pages())
    results, titles, descs, linked = [], {}, {}, set()
    for rel, text in sorted(pages.items()):
        p, issues = check_page(rel, text, c, known, images)
        t = re.sub(r'\s+', ' ', p.title).strip()
        d = (p.metas.get('description') or '').strip()
        if t:
            titles.setdefault(t, []).append(rel)
        if d:
            descs.setdefault(d, []).append(rel)
        for href, _ in p.anchors:
            local = resolve_local(rel, href)
            if local is not None:
                for cand in (local, local.rstrip('/') + '/index.html', local + '.html', 'index.html' if local in ('', '/') else None):
                    if cand:
                        linked.add((cand, rel))
        results.append({'path': rel, 'title': t, 'url': CTX.page_url(rel), 'made': rel in made, 'noindex': 'noindex' in (p.metas.get('robots') or ''),
                        'issues': issues, 'answer': answerability(p, rel, c)})
    for r in results:
        dup_t = [x for x in titles.get(r['title'], []) if x != r['path']]
        if r['title'] and dup_t:
            r['issues'].append(issue('warn', 'title-dup', f'Same title as {", ".join(dup_t[:3])}.'))
        p_desc = next((d for d, rels in descs.items() if r['path'] in rels and len(rels) > 1), None)
        if p_desc:
            r['issues'].append(issue('warn', 'desc-dup', f'Same description as {", ".join(x for x in descs[p_desc] if x != r["path"])[:120]}.'))
        if r['path'] not in ('index.html', '404.html') and not r['noindex'] and not any(t == r['path'] and src != r['path'] for t, src in linked):
            r['issues'].append(issue('warn', 'orphan', 'No other page links here, so visitors and crawlers struggle to find it.'))
    order = {'error': 0, 'warn': 1, 'info': 2}
    for r in results:
        r['issues'].sort(key=lambda i: order[i['severity']])
    return {'pages': results, 'time': CTX.stamp(),
            'counts': {k: sum(1 for r in results for i in r['issues'] if i['severity'] == k) for k in order}}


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
    if base and '"WebPage"' not in have and not re.search(r'"@type"\s*:\s*"(Article|BlogPosting|NewsArticle|FAQPage|AboutPage|ContactPage|CollectionPage)"', have):
        wp = {'@type': pc.get('type') or 'WebPage', 'name': re.sub(r'\s+', ' ', p.title).strip() or name, 'url': page_url(rel)}
        desc = pc.get('summary') or p.metas.get('description')
        if desc:
            wp['description'] = desc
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
        text = texts[rel]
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

    def item(rel, p):
        t = re.sub(r'\s+', ' ', p.title).strip() or rel
        d = summary_of(rel, c) or (p.metas.get('description') or '').strip()
        return f'- [{t}]({page_url(rel)})' + (f': {d}' if d else '')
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
            parts += ['---', '', f'Source: {page_url(rel)}', '', visible_markdown(p), '']
        full = '\n'.join(parts).strip() + '\n'
    return '\n'.join(lines).strip() + '\n', full


def generated(src, env, ctx):
    c = conf()
    out = {}
    if c['llms'].get('enabled', True):
        short, full = _llms(src, c)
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


def after_publish(env, entry, ctx):
    """Tell IndexNow (Bing, Yandex, Seznam, Naver...) which live pages changed. Production only."""
    c = conf()
    k = c['indexnow']
    if env != CTX.PROD or not k.get('enabled') or not k.get('key') or not site_url() or not CTX.settings()['liveIndexing']:
        return                                          # the registry's queue is kept until IndexNow can be told
    moved = _url_queue()                                # addresses the URL registry saw move or go (features/urls.py)
    own = urllib.parse.urlparse(site_url()).netloc
    urls = sorted({page_url(rel) for rel in entry.get('pages') or []} | {u for u in moved if urllib.parse.urlparse(u).netloc == own})
    if not urls:
        return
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
            c['llms'] = {'enabled': bool(l.get('enabled', True)), 'full': bool(l.get('full', True)), 'intro': str(l.get('intro', ''))[:2000],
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


def post_seo_page(h, login):
    """Per-page: AI summary, page type, extra JSON-LD."""
    b = h.body_json()
    rel = str(b.get('path', '')).lstrip('/')
    if not rel or '..' in rel.split('/'):
        raise ValueError('Choose a page')
    extra = str(b.get('jsonld') or '').strip()
    if extra:
        try:
            json.loads(extra)
        except ValueError as e:
            raise ValueError(f'The structured data is not valid JSON{_where(e)}. Check the quotes, commas and brackets.')
    t = str(b.get('type') or '')
    with _lock:
        c = conf()
        entry = {'summary': str(b.get('summary', '')).strip()[:600], 'type': t if re.fullmatch(r'[A-Za-z]{2,40}', t) else '', 'jsonld': extra}
        if any(entry.values()):
            c['pages'][rel] = entry
        else:
            c['pages'].pop(rel, None)
        save_conf(c)
    h.json({'ok': True, 'page': c['pages'].get(rel, {})})


def get_seo_checks(h, login):
    h.json(run_checks())


def post_seo_analyze(h, login):
    """One page as it is in the editor (unsaved changes included): issues and answerability."""
    b = h.body_json()
    rel = str(b.get('path', '')).lstrip('/')
    text = str(b.get('html', ''))
    c = conf()
    known = {CTX.rel_of(f) for f in CTX.walk(CTX.SITE)} | set(CTX.feature_pages())
    p, issues = check_page(rel, text, c, known, None)
    h.json({'path': rel, 'issues': issues, 'answer': answerability(p, rel, c), 'page': (c['pages'] or {}).get(rel, {}),
            'jsonld': jsonld_for(rel, text, c)})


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
    ('POST', 'seo/page'): ('seo.manage', post_seo_page),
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
