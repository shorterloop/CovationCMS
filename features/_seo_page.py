"""Pages for the SEO skills: fetch any public address safely, and read a page's SEO facts from its HTML.

This is what the skills call WebFetch or Firecrawl elsewhere. It returns more than WebFetch's markdown: every <meta> and
<link> in <head>, each JSON-LD block, headings, pictures with all their loading attributes, links and the visible text,
so the image, schema, hreflang and technical skills have the raw facts they need.

Pages of this site are read from the published files (what visitors get), then from the live site when the address is not
there. Any other address is fetched through features/_health_net.Fetcher, with its rules: public addresses only (no
private, loopback or cloud metadata address, re-checked on every redirect), timeouts and a size cap.
"""
import html as htmllib
import json
import re
import urllib.parse
from html.parser import HTMLParser

from . import _health_net as N

TEXT_CHARS = 5000
RAW_CHARS = 40000
MAX_IMGS = 60
MAX_LINKS = 60
IMG_ATTRS = ('src', 'alt', 'width', 'height', 'loading', 'decoding', 'fetchpriority', 'srcset', 'sizes', 'title',
             'data-src', 'data-srcset', 'data-lazy-src', 'class')


class Facts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.metas, self.links, self.jsonld, self.heads = '', [], [], [], []
        self.imgs, self.anchors, self.text = [], [], []
        self.lang, self.pictures, self.scripts = '', 0, 0
        self._in, self._buf, self._skip = None, [], 0
        self._a = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or '') for k, v in attrs}
        t = tag.lower()
        if t == 'html':
            self.lang = a.get('lang', '')
        elif t == 'meta':
            self.metas.append({k: a[k] for k in ('name', 'property', 'http-equiv', 'charset', 'content', 'itemprop') if k in a})
        elif t == 'link':
            self.links.append({k: a[k] for k in ('rel', 'href', 'hreflang', 'type', 'as', 'media', 'sizes') if k in a})
        elif t == 'script':
            if 'ld+json' in a.get('type', '').lower():
                self._in, self._buf = 'jsonld', []
            else:
                self.scripts += 1
                self._skip += 1
        elif t in ('style', 'noscript', 'template', 'svg'):
            self._skip += 1
        elif t == 'title':
            self._in, self._buf = 'title', []
        elif t in ('h1', 'h2', 'h3', 'h4'):
            self._in, self._buf = t, []
        elif t == 'img':
            if len(self.imgs) < MAX_IMGS:
                self.imgs.append({k: a[k][:300] for k in IMG_ATTRS if k in a})
        elif t == 'picture':
            self.pictures += 1
        elif t == 'a':
            self._a = {'href': a.get('href', ''), 'rel': a.get('rel', ''), 'text': ''}

    def handle_endtag(self, tag):
        t = tag.lower()
        if t == 'script' and self._in == 'jsonld':
            self.jsonld.append(''.join(self._buf).strip())
            self._in = None
        elif t == 'script' or t in ('style', 'noscript', 'template', 'svg'):
            self._skip = max(0, self._skip - 1)
        elif t == 'title' and self._in == 'title':
            self.title = ' '.join(''.join(self._buf).split())
            self._in = None
        elif t in ('h1', 'h2', 'h3', 'h4') and self._in == t:
            self.heads.append((t, ' '.join(''.join(self._buf).split())[:200]))
            self._in = None
        elif t == 'a' and self._a is not None:
            self._a['text'] = ' '.join(self._a['text'].split())[:120]
            self.anchors.append(self._a)
            self._a = None

    def handle_data(self, data):
        if self._in in ('jsonld', 'title', 'h1', 'h2', 'h3', 'h4'):
            self._buf.append(data)
        if self._skip or self._in == 'jsonld':
            return
        if self._a is not None:
            self._a['text'] += data
        if self._in != 'title' and data.strip():
            self.text.append(data.strip())


def facts(html_text, url=''):
    """The SEO facts of one page, as a dict (compact: empty parts left out)."""
    p = Facts()
    try:
        p.feed(html_text)
        p.close()
    except Exception:
        pass
    host = (urllib.parse.urlsplit(url).hostname or '').lower()
    internal, external = [], []
    for a in p.anchors:
        href = a['href']
        if not href or href.startswith(('#', 'mailto:', 'tel:', 'javascript:')):
            continue
        h = (urllib.parse.urlsplit(urllib.parse.urljoin(url or 'http://x/', href)).hostname or '').lower()
        (internal if not h or h == host or h == 'x' else external).append({k: v for k, v in a.items() if v})
    jsonld = []
    for raw in p.jsonld[:10]:
        try:
            jsonld.append(json.loads(raw))
        except ValueError:
            jsonld.append({'_invalid_json': raw[:1500]})
    text = ' '.join(p.text)
    words = len(re.findall(r'\w+', text))
    out = {'title': p.title, 'titleLength': len(p.title), 'lang': p.lang,
           'meta': [m for m in p.metas if m], 'links': [l for l in p.links if l], 'jsonld': jsonld,
           'headings': [f'{t}: {s}' for t, s in p.heads[:60]], 'images': p.imgs, 'pictureElements': p.pictures,
           'scripts': p.scripts, 'words': words,
           'internalLinks': {'count': len(internal), 'first': internal[:MAX_LINKS]},
           'externalLinks': {'count': len(external), 'first': external[:20]},
           'text': text[:TEXT_CHARS] + (f'… [rtk: {len(text) - TEXT_CHARS} more characters of text]' if len(text) > TEXT_CHARS else '')}
    return {k: v for k, v in out.items() if v not in ('', [], {}, None)}


def decode(body, headers):
    ctype = (headers or {}).get('content-type', '')
    m = re.search(r'charset=([\w-]+)', ctype, re.I)
    enc = m.group(1) if m else 'utf-8'
    if not m:
        sniff = re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', body[:4000], re.I)
        if sniff:
            enc = sniff.group(1).decode('ascii', 'ignore')
    try:
        return body.decode(enc, 'replace')
    except LookupError:
        return body.decode('utf-8', 'replace')


def fetch(url):
    """{'url', 'final', 'status', 'headers', 'text', 'redirects', 'error'} for any public http(s) address (never raises).
    A redirect to another host gets a fetcher for that host, under the same rules."""
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ('http', 'https') or not u.hostname:
        return {'url': url, 'error': 'only http and https addresses can be fetched'}
    hops, cur = [], url
    for _ in range(4):
        cu = urllib.parse.urlsplit(cur)
        host = (cu.hostname or '').lower()
        f = N.Fetcher({host}, {80, 443} | ({cu.port} if cu.port else set()))
        r = f.get(cur)
        hops += [{'from': x.get('url'), 'status': x.get('status'), 'to': x.get('to')} for x in r.get('hops') or []]
        final = r.get('final') or cur
        if r.get('blocked') and final != cur and (urllib.parse.urlsplit(final).hostname or '').lower() != host:
            cur = final
            continue
        if r.get('error') and not r.get('status'):
            return {'url': url, 'error': str(r.get('error'))[:200], 'redirects': hops}
        h = r.get('headers') or {}
        keep = {k: v for k, v in h.items() if k in ('content-type', 'x-robots-tag', 'cache-control', 'link', 'last-modified',
                                                  'content-language', 'strict-transport-security', 'server', 'vary')}
        return {'url': url, 'final': final, 'status': r.get('status') or 0, 'redirects': hops, 'headers': keep,
                'text': decode(r.get('body') or b'', h), 'truncated': bool(r.get('truncated'))}
    return {'url': url, 'error': 'too many redirects between hosts', 'redirects': hops}


def esc(s):
    return htmllib.escape(str(s or ''))
