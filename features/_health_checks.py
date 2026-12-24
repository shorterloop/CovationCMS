"""Website health: reading pages, finding every public page of the published build, and the deterministic checks.

Everything here is plain Python over the files Publish wrote (published/). Nothing is guessed: a check that cannot run
(no live address, no PageSpeed) is left out and its category says "Not measured".

Scores (documented in the admin too): every check runs on each page it applies to (or once for the whole site) and
passes or fails there. A check's weight comes from its severity (critical 8, high 4, medium 2, low 1). A category's
score is 100 x (sum of the weights of the passes) / (sum of the weights of every run), rounded. The overall score is
the average of the categories that were measured. Security is shown on its own and is not part of the overall score.
AI review findings never change a score.
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import binascii
import colorsys
import hashlib
import json
import posixpath
import re
import struct
import urllib.parse
import urllib.robotparser
from html.parser import HTMLParser

CATEGORIES = [('ux', 'UI/UX'), ('mobile', 'Mobile'), ('seo', 'SEO'), ('performance', 'Performance'), ('content', 'Content'),
              ('technical', 'Technical')]
CAT_LABEL = dict(CATEGORIES + [('security', 'Security')])
SEVERITIES = ['critical', 'high', 'medium', 'low']
SEV_WEIGHT = {'critical': 8, 'high': 4, 'medium': 2, 'low': 1}
NEVER_CRAWL = ('/admin', '/api/', '/preview', '/env/', '/theme-preview/', '/staging')
MAX_ITEMS = 50

# id: (category, severity, title, explanation, why it matters, what to do, how it can be fixed: 'auto' | 'ai' | '')
CHECKS = {
    'seo.title-missing': ('seo', 'critical', 'Page has no title', 'The page has no <title>, so search results show something made up.',
                          'The title is the blue link in Google and the name of the browser tab. Without one, people skip the result.',
                          'Give the page a clear title of 30–60 characters that says what it offers.', ''),
    'seo.title-length': ('seo', 'medium', 'Title is too short or too long', 'The title is outside 30–60 characters.',
                         'Long titles are cut off in results; very short ones waste the most visible words on the page.',
                         'Rewrite the title to 30–60 characters, the most important words first.', 'ai'),
    'seo.title-duplicate': ('seo', 'high', 'Same title as another page', 'More than one page uses this exact title.',
                            'Search engines struggle to tell the pages apart and may show the wrong one.',
                            'Give each page its own title that names what is different about it.', ''),
    'seo.desc-missing': ('seo', 'high', 'Page has no description', 'There is no <meta name="description">.',
                         'Search engines then pick a random sentence for the snippet under your link, which is often unhelpful.',
                         'Add a description of 120–160 characters that sums up the page and invites the click.', 'ai'),
    'seo.desc-length': ('seo', 'low', 'Description is too short or too long', 'The description is outside 70–160 characters.',
                        'Results cut long descriptions off; short ones leave space unused.', 'Rewrite it to 120–160 characters.', ''),
    'seo.desc-duplicate': ('seo', 'medium', 'Same description as another page', 'More than one page uses this description.',
                           'Duplicate snippets make pages look interchangeable in results.', 'Write a description for each page.', ''),
    'seo.h1-missing': ('seo', 'high', 'No main heading (H1)', 'The page has no <h1>.',
                       'The main heading tells visitors and search engines what the page is about.', 'Add one <h1> that names the page\'s topic.', ''),
    'seo.h1-multiple': ('seo', 'medium', 'More than one main heading (H1)', 'The page has several <h1> headings.',
                        'One clear main heading makes the topic unambiguous for readers, screen readers and search engines.',
                        'Keep the first H1 and make the others H2.', 'auto'),
    'seo.canonical-missing': ('seo', 'medium', 'No canonical address', 'The page does not say which address is its real one.',
                              'Without it, search engines may split ranking between /about, /about/ and addresses with tracking parameters.',
                              'Add <link rel="canonical"> pointing at the page\'s own full address.', 'auto'),
    'seo.canonical-duplicate': ('seo', 'high', 'More than one canonical address', 'The page has several canonical tags.',
                                'Search engines ignore conflicting canonicals, so none of them counts.', 'Keep one canonical tag.', 'auto'),
    'seo.canonical-domain': ('seo', 'high', 'Canonical points to another site', 'The canonical address is on another domain.',
                             'This asks search engines to list the other site instead of yours.', 'Point the canonical at this page\'s own address.', 'auto'),
    'seo.canonical-target': ('seo', 'high', 'Canonical points to a missing or moved page', 'The canonical address returns a redirect or "not found".',
                             'Search engines will not use a canonical that does not answer with the page itself.', 'Point the canonical at the page\'s final address.', 'auto'),
    'seo.noindex-conflict': ('seo', 'high', 'Hidden from search but listed in the sitemap', 'The sitemap lists this page, but the page or robots.txt tells search engines to stay away.',
                             'Mixed signals waste crawling and can keep pages you want listed out of results.',
                             'Either let search engines list the page, or keep it out of the sitemap.', ''),
    'seo.noindex': ('seo', 'low', 'Page is hidden from search engines', 'The page carries noindex.',
                    'That is right for thank-you or private pages, wrong for pages that should bring visitors.',
                    'Check that hiding this page is intended. Remove noindex if it should be found.', ''),
    'seo.sitemap-canonical': ('seo', 'medium', 'Sitemap and canonical disagree', 'The sitemap lists an address the page itself does not call canonical.',
                              'Search engines get two different "real" addresses for one page.', 'Make the canonical and the sitemap address the same.', ''),
    'seo.social-tags': ('seo', 'low', 'Missing social sharing tags', 'Open Graph or X (Twitter) card tags are missing.',
                        'Links shared on LinkedIn, X, Slack or WhatsApp look plain without them.',
                        'Add og:title, og:description, og:image and twitter:card.', 'auto'),
    'seo.jsonld-invalid': ('seo', 'high', 'Structured data is broken', 'A JSON-LD block is not valid JSON.',
                           'Search engines ignore broken structured data, so rich results are lost.', 'Fix the JSON so it parses.', ''),
    'seo.jsonld-schema': ('seo', 'medium', 'Structured data is incomplete', 'A structured data item lacks @context, @type or a required property.',
                          'Incomplete items are not eligible for rich results.', 'Add the missing properties.', 'auto'),
    'seo.lang': ('seo', 'medium', 'Page language not set', 'The <html> element has no lang attribute.',
                 'Screen readers and search engines use it to read and list the page in the right language.',
                 'Choose the site language in Settings › Site, then publish.', ''),
    'seo.link-redirect': ('seo', 'low', 'Links that go through a redirect', 'Internal links point at an address that redirects.',
                          'Each redirect adds a delay for visitors and wastes crawling.', 'Link straight to the final address.', 'auto'),
    'seo.orphan': ('seo', 'medium', 'No page links here', 'The page is published (or in the sitemap) but no other page links to it.',
                   'Visitors cannot find it by browsing, and search engines treat it as unimportant.', 'Link to it from a related page or the menu.', ''),
    'seo.url-format': ('seo', 'low', 'Address is hard to read', 'The address is very long or uses capitals, spaces or underscores.',
                       'Short, lower-case, hyphenated addresses are easier to share and to trust.', 'Rename the page to a short address with hyphens.', ''),
    'content.thin': ('content', 'medium', 'Very little text', 'The page\'s own text (outside menus and footer) is short.',
                     'Pages with little substance rarely rank and rarely answer what visitors came for.', 'Add useful detail: what, who for, how, proof, next step.', ''),
    'content.duplicate': ('content', 'high', 'Text nearly the same as another page', 'Most of this page\'s text also appears on another page.',
                          'Search engines pick one of the near-duplicates and drop the others.', 'Make each page\'s text its own, or merge the pages.', ''),
    'content.heading-skip': ('content', 'low', 'Heading levels skip', 'A heading jumps more than one level (H2 to H4).',
                             'Screen reader users navigate by headings; skipped levels make the outline confusing.', 'Use the next level down.', 'auto'),
    'content.heading-empty': ('content', 'low', 'Empty heading', 'A heading has no text.', 'Empty headings are announced by screen readers as blank.', 'Add text or remove the heading.', ''),
    'content.placeholder': ('content', 'high', 'Placeholder text left on the page', 'The page contains placeholder text such as "Lorem ipsum" or "[Customer name]".',
                            'Visitors notice unfinished pages, and it hurts trust.', 'Replace the placeholder with the real words.', ''),
    'content.long-paragraph': ('content', 'low', 'Very long paragraphs', 'Some paragraphs are over 150 words.',
                               'Walls of text are hard to read, especially on phones.', 'Break them into shorter paragraphs or a list.', ''),
    'ux.img-alt': ('ux', 'high', 'Pictures without a description (alt)', 'Images have no alt attribute.',
                   'Screen readers cannot describe them, and search engines cannot understand them.',
                   'Describe each meaningful picture in a short phrase; use alt="" for decorative ones.', 'ai'),
    'ux.link-name': ('ux', 'medium', 'Links without words', 'Links have no text, label or described image.',
                     'Screen readers announce them as "link" with no destination.', 'Give each link visible text or an aria-label.', ''),
    'ux.button-name': ('ux', 'high', 'Buttons without a name', 'Buttons have no text or label.',
                       'People using screen readers or voice control cannot tell what they do.', 'Add text or an aria-label to each button.', ''),
    'ux.form-label': ('ux', 'high', 'Form fields without a label', 'Inputs have no <label>, aria-label or title.',
                      'Placeholders vanish while typing and are not reliable labels; screen readers need a name.', 'Add a visible <label> for each field.', 'auto'),
    'ux.contrast': ('ux', 'medium', 'Low colour contrast', 'Text colour and background colour set together in the stylesheet have a contrast ratio under WCAG AA.',
                    'Low contrast is hard to read for many people, and in sunlight on phones.', 'Darken the text or lighten the background to reach 4.5:1 (3:1 for large text).', ''),
    'ux.iframe-title': ('ux', 'low', 'Embedded frames without a title', 'An <iframe> has no title.', 'Screen readers announce untitled frames without context.', 'Add a title describing the embed.', ''),
    'ux.duplicate-id': ('ux', 'low', 'Repeated element ids', 'The same id is used more than once on the page.', 'Labels, links to sections and scripts may point at the wrong element.', 'Make each id unique.', ''),
    'mobile.viewport': ('mobile', 'critical', 'Not set up for phones (no viewport)', 'The page has no <meta name="viewport">.',
                        'Phones show it as a shrunken desktop page; Google indexes the mobile version.', 'Add <meta name="viewport" content="width=device-width, initial-scale=1">.', 'auto'),
    'mobile.zoom': ('mobile', 'medium', 'Zoom is blocked', 'The viewport stops people from zooming (user-scalable=no or a low maximum-scale).',
                    'People with low vision need to zoom.', 'Allow zooming: width=device-width, initial-scale=1.', 'auto'),
    'mobile.font-size': ('mobile', 'medium', 'Text smaller than 12px', 'The stylesheet sets text below 12 pixels.', 'Small text is hard to read on phones.', 'Use at least 16px for body text and 12px for small print.', ''),
    'mobile.tap-target': ('mobile', 'medium', 'Small tap targets', 'Links or buttons are styled smaller than 24 × 24 pixels.',
                          'Small targets are easy to miss with a finger (WCAG 2.2 asks for 24 px at least; 44 px is comfortable).', 'Give links and buttons at least 44 px height or enough padding.', ''),
    'mobile.overflow': ('mobile', 'medium', 'Fixed widths wider than a phone', 'Elements are given a fixed width over 390 pixels outside a desktop-only media query.',
                        'On a phone the page scrolls sideways, which feels broken.', 'Use max-width: 100% or a media query for wide widths.', ''),
    'performance.page-weight': ('performance', 'medium', 'Heavy page', 'The page and the files it loads add up to a lot of data.',
                                'Heavy pages load slowly on phones and cost visitors data.', 'Compress pictures, remove unused scripts and styles.', ''),
    'performance.html-size': ('performance', 'low', 'Large HTML', 'The page\'s HTML alone is over 150 KB.', 'Big HTML delays the first paint.', 'Move inline data and styles out, trim repeated markup.', ''),
    'performance.render-blocking': ('performance', 'medium', 'Render-blocking scripts or styles', 'Scripts in <head> without async/defer, or many stylesheets, hold up the first paint.',
                                    'Visitors stare at a blank screen while they load.', 'Add defer to scripts, combine stylesheets.', ''),
    'performance.img-heavy': ('performance', 'medium', 'Large pictures', 'Pictures over 300 KB.', 'Large pictures are the most common cause of slow pages.', 'Resize and compress them; WebP or AVIF are much smaller.', ''),
    'performance.img-dimensions': ('performance', 'low', 'Pictures without width and height', 'Images have no width/height attributes.',
                                   'The page jumps while pictures load (layout shift, CLS).', 'Add width and height (the picture\'s real size).', 'auto'),
    'performance.img-lazy': ('performance', 'low', 'Pictures further down load at once', 'Images below the first two are not lazy-loaded.',
                             'The browser downloads pictures nobody has scrolled to yet.', 'Add loading="lazy" to pictures further down the page.', 'auto'),
    'technical.link-broken': ('technical', 'high', 'Broken internal links', 'Links point at addresses on this site that answer "not found".',
                              'Visitors hit dead ends and search engines lose trust in the site.', 'Fix the address or remove the link.', ''),
    'technical.asset-broken': ('technical', 'high', 'Missing images or files', 'Pictures, scripts or stylesheets point at files that do not exist.',
                               'Broken pictures and missing styles make the page look broken.', 'Upload the file or fix the address.', ''),
    'technical.redirect-chain': ('technical', 'medium', 'Redirect chains or loops', 'An address redirects more than once, or in a circle.',
                                 'Each hop slows visitors; loops never load.', 'Redirect straight to the final address.', ''),
    'technical.favicon': ('technical', 'medium', 'No favicon', 'The site has no icon for browser tabs and bookmarks.', 'It looks unfinished in tabs, bookmarks and search results.', 'Add a favicon (link rel="icon").', ''),
    'technical.robots': ('technical', 'high', 'robots.txt problem', 'robots.txt is missing, blocks everything while listing is on, or does not name the sitemap.',
                         'Search engines read it first; a wrong rule can hide the whole site.', 'Check Settings › Search engines and crawlers, then publish.', ''),
    'technical.sitemap': ('technical', 'medium', 'Sitemap problem', 'The sitemap is missing, or lists addresses that redirect or are not found.',
                          'Search engines use it to find pages; wrong entries waste their time.', 'Set the site address in Settings and publish; fix the listed pages.', ''),
    'technical.mixed-content': ('technical', 'high', 'Insecure (http) files on a secure page', 'The page loads files over http:// on an https site.',
                                'Browsers block or warn about them, and pictures or scripts go missing.', 'Use https:// addresses.', ''),
    'technical.charset': ('technical', 'low', 'No character set', 'The page does not declare <meta charset="utf-8">.', 'Accented letters can show as garbage.', 'Add <meta charset="utf-8"> first in <head>.', ''),
    'technical.doctype': ('technical', 'low', 'No doctype', 'The page does not start with <!doctype html>.', 'Browsers fall back to quirks mode and lay the page out differently.', 'Start the page with <!doctype html>.', ''),
    'technical.not-found-page': ('technical', 'low', 'No "not found" page', 'The site has no page for addresses that do not exist (404).', 'Visitors who follow a broken link get a bare error.', 'Add a friendly 404 page with links back.', ''),
    'technical.live-status': ('technical', 'high', 'Live page does not load', 'The live address of this page answers with an error.', 'Visitors and search engines cannot see it.', 'Check the hosting and publish again.', ''),
    'performance.core-web-vitals': ('performance', 'high', 'Core Web Vitals need work', 'PageSpeed Insights (lab data, phone) measured a slow largest paint, layout shift or blocking time.',
                                    'Google uses Core Web Vitals in ranking, and slow pages lose visitors.', 'Follow the PageSpeed opportunities listed with this issue.', ''),
    'mobile.pagespeed': ('mobile', 'medium', 'Slow on phones (PageSpeed)', 'PageSpeed Insights scored the page under 50 for performance on a phone.',
                         'Most visitors arrive on phones; Google indexes the phone version.', 'Follow the PageSpeed opportunities listed with this issue.', ''),
    'security.https': ('security', 'critical', 'Not served securely (HTTPS)', 'The live site is not on https, or http does not redirect to https.',
                       'Browsers mark http sites "Not secure", and search engines prefer https.', 'Serve the site over https and redirect http to it.', ''),
    'security.hsts': ('security', 'medium', 'No HSTS header', 'The live site does not send Strict-Transport-Security.', 'Without it, the first visit can be downgraded to http.', 'Send Strict-Transport-Security: max-age=31536000 from your host or proxy.', ''),
    'security.headers': ('security', 'low', 'Security headers missing', 'Some recommended security headers are missing on the live site.',
                         'They protect visitors from clickjacking, content sniffing and leaking addresses.', 'Add the listed headers in your host or proxy.', ''),
}


# ---------------------------------------------------------------- reading a page

class Doc(HTMLParser):
    """Everything the checks and the fixes need from one HTML page, with the position of each tag in the text."""
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
    SKIP_TEXT = ('script', 'style', 'noscript', 'template', 'svg')
    CHROME = ('nav', 'header', 'footer', 'aside', 'dialog')

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.src = text
        self.starts = [0] + [m.end() for m in re.finditer('\n', text)]
        self.doctype = bool(re.match(r'\s*<!doctype\s+html', text, re.I))
        self.lang = None
        self.head = None              # (start, end) of the <head> start tag
        self.head_close = None        # offset of </head>
        self.title, self.titles = '', []
        self.metas, self.links, self.scripts, self.styles, self.style_attrs = [], [], [], [], []
        self.headings, self.imgs, self.anchors, self.buttons, self.inputs, self.iframes = [], [], [], [], [], []
        self.labels_for, self.ids, self.jsonld = set(), {}, []
        self.words, self.main_words, self.blocks, self.paragraphs = [], [], [], []
        self.charset = False
        self._stack, self._in_title, self._script, self._style = [], False, None, None
        self._skip = self._chrome = self._head = self._picture = 0
        self._named = []              # open <a>/<button>/<label> collecting their accessible text
        self._heading = None
        self._para = None
        try:
            self.feed(text)
            self.close()
        except Exception:             # a badly broken page still gives what was read
            pass

    def at(self):
        line, col = self.getpos()
        return self.starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v if v is not None else '') for k, v in attrs}
        pos = self.at()
        raw = self.get_starttag_text() or ''
        end = pos + len(raw)
        el = {'tag': tag, 'attrs': a, 'pos': pos, 'end': end, 'raw': raw}
        if a.get('id'):
            self.ids[a['id']] = self.ids.get(a['id'], 0) + 1
        if tag == 'html':
            self.lang = a.get('lang', '').strip() or None
        elif tag == 'head':
            self.head = (pos, end)
            self._head += 1
        elif tag == 'body':
            self._head = 0
        elif tag == 'title':
            self._in_title = True
            self.titles.append(el)
        elif tag == 'meta':
            el['in_head'] = bool(self._head)
            self.metas.append(el)
            if 'charset' in a or a.get('http-equiv', '').lower() == 'content-type':
                self.charset = True
        elif tag == 'link':
            el['in_head'] = bool(self._head)
            el['rel'] = a.get('rel', '').lower().split()
            self.links.append(el)
        elif tag == 'script':
            el['in_head'] = bool(self._head)
            el['text'] = ''
            self.scripts.append(el)
            self._script = el
        elif tag == 'style':
            self._style = []
        elif tag == 'img':
            el['index'] = len(self.imgs)
            el['in_picture'] = bool(self._picture)
            el['context'] = self._context()
            self.imgs.append(el)
            for n in self._named:
                n['text'].append(a.get('alt', ''))
        elif tag == 'picture':
            self._picture += 1
        elif tag == 'a' and 'href' in a:
            el['text'] = []
            el['chrome'] = bool(self._chrome)
            self.anchors.append(el)
            self._named.append(el)
        elif tag == 'button':
            el['text'] = []
            self.buttons.append(el)
            self._named.append(el)
        elif tag == 'label':
            if a.get('for'):
                self.labels_for.add(a['for'])
            el['text'] = []
            el['label'] = True
            self._named.append(el)
        elif tag in ('input', 'select', 'textarea'):
            el['wrapped'] = any(n.get('label') for n in self._named)
            self.inputs.append(el)
        elif tag == 'iframe':
            self.iframes.append(el)
        elif tag == 'title' or (tag == 'svg' and self._named):
            pass
        if a.get('style'):
            self.style_attrs.append(el)
        if re.fullmatch(r'h[1-6]', tag):
            self._heading = {'level': int(tag[1]), 'text': [], 'pos': pos, 'end': end, 'raw': raw, 'chrome': bool(self._chrome)}
        if tag == 'p' and not self._skip and self._para is None:
            self._para = {'text': [], 'chrome': bool(self._chrome)}
        if tag in self.SKIP_TEXT:
            self._skip += 1
        if tag in self.CHROME:
            self._chrome += 1
        if tag not in self.VOID:
            self._stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID and self._stack and self._stack[-1] == tag:
            self._stack.pop()
            if tag in self.SKIP_TEXT and self._skip:
                self._skip -= 1
            if tag in self.CHROME and self._chrome:
                self._chrome -= 1

    def handle_endtag(self, tag):
        pos = self.at()
        if tag == 'title':
            self._in_title = False
            if self.titles:
                self.titles[-1]['close'] = pos
        elif tag == 'head':
            self.head_close = pos
            self._head = 0
        elif tag == 'script' and self._script is not None:
            self._script['close'] = pos
            if self._script['attrs'].get('type', '').lower() == 'application/ld+json':
                self.jsonld.append({'raw': self._script['text'], 'pos': self._script['end'], 'close': pos, 'script': self._script})
            self._script = None
        elif tag == 'style' and self._style is not None:
            self.styles.append(''.join(self._style))
            self._style = None
        elif tag == 'picture' and self._picture:
            self._picture -= 1
        elif tag in ('a', 'button', 'label'):
            for n in reversed(self._named):
                if n['tag'] == tag:
                    self._named.remove(n)
                    n['name'] = re.sub(r'\s+', ' ', ' '.join(n['text'])).strip()
                    break
        if self._heading and tag == f'h{self._heading["level"]}':
            hd = self._heading
            hd['text'] = re.sub(r'\s+', ' ', ''.join(hd['text'])).strip()
            hd['close'] = pos
            hd['close_end'] = self.src.find('>', pos) + 1
            self.headings.append(hd)
            if hd['text'] and not hd['chrome']:
                self.blocks.append(('h' + str(hd['level']), hd['text']))
            self._heading = None
        if tag == 'p' and self._para is not None:
            t = re.sub(r'\s+', ' ', ''.join(self._para['text'])).strip()
            if t and not self._para['chrome']:
                self.paragraphs.append(t)
                self.blocks.append(('p', t))
            self._para = None
        if tag in self.SKIP_TEXT and self._skip:
            self._skip -= 1
        if tag in self.CHROME and self._chrome:
            self._chrome -= 1
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self._script is not None:
            self._script['text'] += data
            return
        if self._style is not None:
            self._style.append(data)
            return
        if self._skip:
            return
        if self._heading is not None:
            self._heading['text'].append(data)
        if self._para is not None:
            self._para['text'].append(data)
        for n in self._named:
            n['text'].append(data)
        w = data.split()
        self.words.extend(w)
        if not self._chrome:
            self.main_words.extend(w)

    def _context(self):
        """Words near a picture, for describing it: the last heading and paragraph seen."""
        h = next((b[1] for b in reversed(self.blocks) if b[0].startswith('h')), '')
        p = next((b[1] for b in reversed(self.blocks) if b[0] == 'p'), '')
        return (h + ' — ' + p)[:240] if h or p else ''

    # ---- helpers
    def meta(self, key):
        key = key.lower()
        for m in self.metas:
            a = m['attrs']
            if (a.get('name') or a.get('property') or '').lower() == key:
                return a.get('content', '')
        return None

    def canonicals(self):
        return [l for l in self.links if 'canonical' in l['rel']]

    @property
    def clean_title(self):
        return re.sub(r'\s+', ' ', self.title).strip()

    def robots(self):
        return ((self.meta('robots') or '') + ' ' + (self.meta('googlebot') or '')).lower()

    def refresh(self):
        for m in self.metas:
            if m['attrs'].get('http-equiv', '').lower() == 'refresh':
                c = m['attrs'].get('content', '')
                u = re.search(r'url\s*=\s*([^;]+)', c, re.I)
                return u.group(1).strip().strip('\'"') if u else ''
        return None


def is_stub(doc):
    """A page Publish leaves behind at the old .html address, that sends people on (meta refresh, noindex)."""
    return doc.refresh() is not None and 'noindex' in doc.robots() and len(doc.main_words) < 20


def ok_href(href):
    return bool(href) and not href.startswith(('#', 'mailto:', 'tel:', 'javascript:', 'data:', 'sms:', 'blob:'))


# ---------------------------------------------------------------- addresses and the published build

def url_of(rel):
    """The address of a built file: index.html is /, about/index.html is /about/."""
    if rel == 'index.html' or rel.endswith('/index.html'):
        return '/' + rel[:-len('index.html')]
    return '/' + rel


def never_crawl(path):
    return apppath.is_app(path) or any(path.startswith(x) for x in NEVER_CRAWL[1:])


class Build:
    """The published folder answered the way this server answers it (Handler.public): 200 for a file, 301 for an old
    .html address, 302 to add the slash to a folder, 404 for anything else. A Publish stub page is a redirect too."""

    def __init__(self, folder, live_url=''):
        self.folder = folder
        self.live = urllib.parse.urlsplit(live_url) if live_url else None
        self._text = {}

    def text(self, rel):
        if rel not in self._text:
            try:
                self._text[rel] = (self.folder / rel).read_text(encoding='utf-8', errors='replace')
            except OSError:
                self._text[rel] = None
        return self._text[rel]

    def size(self, rel):
        try:
            return (self.folder / rel).stat().st_size
        except OSError:
            return None

    def url(self, rel):
        """The address a built file is served at: about.html without an about/index.html is /about."""
        u = url_of(rel)
        if u.endswith('.html') and rel != '404.html' and not (self.folder / rel[:-5] / 'index.html').is_file():
            return u[:-5]
        return u

    def serve(self, path):
        """(status, location or file rel). Status 200, 301, 302, 404, or 'stub' for a page that refreshes to another."""
        rel = urllib.parse.unquote(path.split('?')[0].split('#')[0]).lstrip('/')
        if any(x.startswith('.') for x in rel.split('/') if x):
            return 404, None
        if rel.endswith(('.html', '.htm')) and (self.folder / rel.rsplit('.', 1)[0] / 'index.html').is_file():
            return 301, '/' + rel.rsplit('.', 1)[0] + '/'
        base = self.folder.resolve()
        p = (self.folder / rel).resolve()
        if p != base and base not in p.parents:
            return 404, None
        if p.is_dir() and rel and not (p / 'index.html').is_file() and (self.folder / (rel.rstrip('/') + '.html')).is_file():
            p = self.folder / (rel.rstrip('/') + '.html')        # blog.html next to the folder blog/
        elif p.is_dir():
            if rel and not path.split('?')[0].endswith('/'):
                return 302, '/' + rel.rstrip('/') + '/'
            p = p / 'index.html'
        elif not p.exists() and (self.folder / (rel + '.html')).is_file():
            p = self.folder / (rel + '.html')
        elif not p.exists() and rel.endswith('/') and (self.folder / (rel.rstrip('/') + '.html')).is_file():
            p = self.folder / (rel.rstrip('/') + '.html')
        if not p.is_file():
            return 404, None
        frel = p.resolve().relative_to(base).as_posix()
        if frel.endswith(('.html', '.htm')):
            t = self.text(frel) or ''
            if 'http-equiv' in t.lower() and len(t) < 8000:
                d = Doc(t)
                if is_stub(d):
                    return 'stub', urllib.parse.urljoin(path, d.refresh())
        return 200, frel

    def follow(self, path, limit=6):
        """Where a site address ends up: {'status', 'rel', 'final', 'hops': [...], 'loop'}."""
        hops, seen, cur = [], set(), path
        for _ in range(limit):
            if cur in seen:
                return {'status': 'loop', 'rel': None, 'final': cur, 'hops': hops, 'loop': True}
            seen.add(cur)
            st, x = self.serve(cur)
            if st in (301, 302, 'stub'):
                hops.append({'from': cur, 'status': st, 'to': x})
                nxt = self.local_path(x, cur)
                if nxt is None:
                    return {'status': 'external', 'rel': None, 'final': x, 'hops': hops}
                cur = nxt
                continue
            return {'status': st, 'rel': x if st == 200 else None, 'final': cur, 'hops': hops}
        return {'status': 'loop', 'rel': None, 'final': cur, 'hops': hops, 'loop': True}

    def local_path(self, href, base_path='/'):
        """A link (as written on a page at base_path) to a path on this site, or None for other sites and non-links."""
        if not ok_href(href):
            return None
        href = href.strip()
        u = urllib.parse.urlsplit(urllib.parse.urljoin('http://site.invalid' + base_path, href))
        if u.netloc != 'site.invalid':
            if not self.live or u.netloc.lower() not in {self.live.netloc.lower(), 'www.' + self.live.netloc.lower(),
                                                         self.live.netloc.lower()[4:] if self.live.netloc.lower().startswith('www.') else ''}:
                return None
        path = posixpath.normpath(u.path or '/')
        if u.path.endswith('/') and path != '/':
            path += '/'
        if not path.startswith('/'):
            path = '/' + path
        return path


def read_sitemap(build):
    """The paths the published sitemap lists ([] when there is none), and whether it exists."""
    text = build.text('sitemap.xml')
    if text is None:
        return None
    out = []
    for loc in re.findall(r'<loc>\s*(.*?)\s*</loc>', text, re.S):
        loc = loc.replace('&amp;', '&')
        p = build.local_path(loc)
        out.append({'loc': loc, 'path': p})
    return out


# ---------------------------------------------------------------- CSS heuristics (font size, tap targets, overflow, contrast)

def css_rules(css):
    """(media, selector, {prop: value}) for each rule, nested @media kept as its condition. Comments removed."""
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    out = []

    def walk(text, media):
        i, n = 0, len(text)
        while i < n:
            j = text.find('{', i)
            if j < 0:
                return
            head = text[i:j].strip()
            depth, k = 1, j + 1
            while k < n and depth:
                if text[k] == '{':
                    depth += 1
                elif text[k] == '}':
                    depth -= 1
                k += 1
            body = text[j + 1:k - 1]
            if head.startswith('@media'):
                walk(body, (media + ' and ' if media else '') + head[6:].strip())
            elif head.startswith(('@supports', '@layer', '@container')):
                walk(body, media)
            elif head.startswith('@'):
                pass                       # @font-face, @keyframes, @page…
            else:
                decl = {}
                for part in body.split(';'):
                    if ':' in part:
                        k2, v = part.split(':', 1)
                        decl[k2.strip().lower()] = v.strip()
                out.append((media, head.split(';')[-1].strip(), decl))
            i = k
    walk(css, '')
    return out


NAMED = {'black': (0, 0, 0), 'white': (255, 255, 255), 'red': (255, 0, 0), 'green': (0, 128, 0), 'blue': (0, 0, 255), 'gray': (128, 128, 128),
         'grey': (128, 128, 128), 'silver': (192, 192, 192), 'yellow': (255, 255, 0), 'orange': (255, 165, 0), 'navy': (0, 0, 128),
         'purple': (128, 0, 128), 'teal': (0, 128, 128), 'maroon': (128, 0, 0), 'lightgray': (211, 211, 211), 'lightgrey': (211, 211, 211),
         'darkgray': (169, 169, 169), 'whitesmoke': (245, 245, 245)}


def parse_color(v, varmap=None, depth=0):
    """(r, g, b) for a solid colour, or None (gradients, transparency, currentColor, unknown variables)."""
    if not v:
        return None
    v = v.strip().lower().replace('!important', '').strip()
    m = re.fullmatch(r'var\(\s*(--[\w-]+)\s*(?:,\s*(.+))?\)', v)
    if m:
        if depth > 5:
            return None
        if varmap and m.group(1) in varmap:
            return parse_color(varmap[m.group(1)], varmap, depth + 1)
        return parse_color(m.group(2), varmap, depth + 1) if m.group(2) else None
    if v in NAMED:
        return NAMED[v]
    m = re.fullmatch(r'#([0-9a-f]{3,8})', v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            if len(h) == 4 and h[3] != 'f':
                return None
            return tuple(int(c * 2, 16) for c in h[:3])
        if len(h) in (6, 8):
            if len(h) == 8 and h[6:] != 'ff':
                return None
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        return None
    m = re.fullmatch(r'rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)\s*(?:[,/]\s*([\d.]+%?))?\s*\)', v)
    if m:
        if m.group(4) and m.group(4) not in ('1', '100%', '1.0'):
            return None
        return tuple(min(255, int(float(m.group(i)))) for i in (1, 2, 3))
    m = re.fullmatch(r'hsla?\(\s*([\d.]+)(?:deg)?[\s,]+([\d.]+)%[\s,]+([\d.]+)%\s*(?:[,/]\s*([\d.]+%?))?\s*\)', v)
    if m:
        if m.group(4) and m.group(4) not in ('1', '100%'):
            return None
        r, g, b = colorsys.hls_to_rgb(float(m.group(1)) / 360, float(m.group(3)) / 100, float(m.group(2)) / 100)
        return (round(r * 255), round(g * 255), round(b * 255))
    return None


def luminance(c):
    def ch(x):
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def px(v):
    """A CSS length in pixels when it is absolute (px, or rem/em at 16px), else None."""
    m = re.fullmatch(r'\s*(-?[\d.]+)(px|rem|em)?\s*(?:!important)?\s*', v or '')
    if not m:
        return None
    n = float(m.group(1))
    if m.group(2) in ('rem', 'em'):
        return n * 16
    return n if m.group(2) == 'px' or n == 0 else None


def interactive(sel):
    """The rule styles a link or button itself (the last part of a selector), not something inside one."""
    for part in sel.split(','):
        last = re.split(r'[\s>+~]+', part.strip())[-1] if part.strip() else ''
        if re.search(r'::?(before|after|placeholder|marker)', last, re.I):
            continue
        last = re.sub(r'::?[\w-]+(\([^)]*\))?', '', last)
        if re.match(r'^(a|button)\b', last, re.I) or re.search(r'\.btn(?![\w-])|\[role=["\']?button|^input\[type=["\']?(submit|button)', last, re.I):
            return True
    return False


def css_findings(sources):
    """sources: [(label, css text)]. Returns {'mobile.font-size': [items], 'mobile.tap-target': [...], 'mobile.overflow': [...], 'ux.contrast': [...]}."""
    out = {'mobile.font-size': [], 'mobile.tap-target': [], 'mobile.overflow': [], 'ux.contrast': []}
    varmap = {}
    parsed = [(label, css_rules(css)) for label, css in sources]
    for _, rules in parsed:
        for media, sel, decl in rules:
            if not media and re.search(r'(^|,)\s*(:root|html)\s*($|,)', sel):
                varmap.update({k: v for k, v in decl.items() if k.startswith('--')})
    for label, rules in parsed:
        for media, sel, decl in rules:
            short = sel[:90]
            desktop_only = bool(re.search(r'min-width\s*:\s*(\d+)', media or '')) and int(re.search(r'min-width\s*:\s*(\d+)', media).group(1)) > 390
            print_only = 'print' in (media or '') and 'screen' not in (media or '')
            if print_only:
                continue
            fs = px(decl.get('font-size'))
            if fs is not None and 0 < fs < 12 and not desktop_only and not re.search(r'::?(before|after)|sup\b|sub\b|\bsr-only|visually-hidden|screen-reader', sel, re.I):
                out['mobile.font-size'].append({'key': f'{label}|{short}|fs', 'label': f'{label}: {short} — font-size {decl["font-size"]}', 'file': label})
            if interactive(sel) and not desktop_only:
                h, w = px(decl.get('height')), px(decl.get('width'))
                if h is not None and 0 < h < 24 and not decl.get('padding') and not decl.get('min-height') and not re.search(r'sr-only|visually-hidden|skip', sel, re.I):
                    out['mobile.tap-target'].append({'key': f'{label}|{short}|tap', 'label': f'{label}: {short} — height {decl["height"]}', 'file': label})
            if not desktop_only:
                for prop in ('width', 'min-width'):
                    w = px(decl.get(prop))
                    if w is not None and w > 390 and not decl.get('max-width') and not re.search(r'(^|,)\s*(html|body)\s*($|,)|::?(before|after)', sel, re.I):
                        out['mobile.overflow'].append({'key': f'{label}|{short}|{prop}', 'label': f'{label}: {short} — {prop} {decl[prop]}', 'file': label})
                        break
            fg = parse_color(decl.get('color'), varmap)
            bgv = decl.get('background-color') or (decl.get('background') if decl.get('background') and not re.search(r'url\(|gradient', decl.get('background', ''), re.I) else None)
            bg = parse_color(bgv, varmap) if bgv else None
            if fg and bg:
                ratio = contrast(fg, bg)
                fsz = px(decl.get('font-size')) or 16
                bold = str(decl.get('font-weight', '')).strip() in ('bold', '600', '700', '800', '900')
                need = 3.0 if fsz >= 24 or (bold and fsz >= 18.66) else 4.5
                if ratio < need:
                    out['ux.contrast'].append({'key': f'{label}|{short}|contrast', 'label': f'{label}: {short} — {ratio:.2f}:1 (needs {need:g}:1)', 'file': label})
    for k in out:
        seen, uniq = set(), []
        for it in out[k]:
            if it['key'] not in seen:
                seen.add(it['key'])
                uniq.append(it)
        out[k] = uniq
    return out


# ---------------------------------------------------------------- picture sizes (for width/height fixes)

def image_size(data):
    """(width, height) of a PNG, GIF, JPEG or WebP from its bytes, or None."""
    try:
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return struct.unpack('>II', data[16:24])
        if data[:6] in (b'GIF87a', b'GIF89a'):
            return struct.unpack('<HH', data[6:10])
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            kind = data[12:16]
            if kind == b'VP8 ':
                w, h = struct.unpack('<HH', data[26:30])
                return w & 0x3fff, h & 0x3fff
            if kind == b'VP8L':
                b = data[21:25]
                return 1 + (((b[1] & 0x3f) << 8) | b[0]), 1 + (((b[3] & 0xf) << 10) | (b[2] << 2) | ((b[1] & 0xc0) >> 6))
            if kind == b'VP8X':
                return 1 + int.from_bytes(data[24:27], 'little'), 1 + int.from_bytes(data[27:30], 'little')
        if data[:2] == b'\xff\xd8':
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xff:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                    h, w = struct.unpack('>HH', data[i + 5:i + 9])
                    return w, h
                i += 2 + struct.unpack('>H', data[i + 2:i + 4])[0]
    except (struct.error, IndexError):
        return None
    return None


# ---------------------------------------------------------------- content similarity

def shingles(words, k=5):
    w = [re.sub(r'[^\w]', '', x.lower()) for x in words]
    w = [x for x in w if x]
    return {binascii.crc32(' '.join(w[i:i + k]).encode()) for i in range(max(0, len(w) - k + 1))}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


# ---------------------------------------------------------------- recording results

def ikey(*parts):
    return hashlib.sha1('|'.join(str(p) for p in parts).encode()).hexdigest()[:16]


class Results:
    """Checks that ran, with their passes and failures, and the issues found."""

    def __init__(self):
        self.checks = {}      # id -> {'ran', 'failed'}
        self.issues = []

    def record(self, check, subject, items=None, detail='', extra=None):
        """One run of check on subject (a page address, or '' for the whole site). items: what failed ([] = passed)."""
        c = self.checks.setdefault(check, {'ran': 0, 'failed': 0})
        c['ran'] += 1
        if not items:
            return
        c['failed'] += 1
        cat, sev, title, explain, why, fix, how = CHECKS[check]
        items = items[:MAX_ITEMS] if isinstance(items, list) else []
        issue = {'key': ikey(check, subject), 'check': check, 'cat': cat, 'sev': sev, 'title': title, 'page': subject,
                 'detail': detail, 'explain': explain, 'why': why, 'fix': fix, 'autofix': how, 'source': 'check',
                 'items': [i if isinstance(i, dict) else {'label': str(i)} for i in items], 'count': len(items)}
        if extra:
            issue.update(extra)
        self.issues.append(issue)


def scores(checks):
    """Category scores from the checks that ran: weighted pass rate. Categories with no runs are None (not measured)."""
    out = {}
    for cat in [c for c, _ in CATEGORIES] + ['security']:
        total = passed = 0
        ran = 0
        for cid, r in checks.items():
            if CHECKS.get(cid, ('',))[0] != cat or not r['ran']:
                continue
            w = SEV_WEIGHT[CHECKS[cid][1]]
            total += w * r['ran']
            passed += w * (r['ran'] - r['failed'])
            ran += 1
        out[cat] = {'score': round(100 * passed / total) if total else None, 'checks': ran,
                    'runs': sum(r['ran'] for cid, r in checks.items() if CHECKS.get(cid, ('',))[0] == cat),
                    'failed': sum(r['failed'] for cid, r in checks.items() if CHECKS.get(cid, ('',))[0] == cat)}
    measured = [v['score'] for c, v in out.items() if c != 'security' and v['score'] is not None]
    overall = round(sum(measured) / len(measured)) if measured else None
    return out, overall


# ---------------------------------------------------------------- the checks on one page

PLACEHOLDER = re.compile(r'\blorem ipsum\b|\[(?:customer|company|client|your|insert|add)\b[^\]]{0,40}\]|\bTODO\b|\bplaceholder text\b|\bTBD\b', re.I)


def jsonld_problems(raw):
    try:
        data = json.loads(raw)
    except ValueError as e:
        return 'invalid', str(e)[:120]
    probs = []
    top = data if isinstance(data, list) else [data]
    REQUIRED = {'Organization': ['name'], 'LocalBusiness': ['name', 'address'], 'WebSite': ['name', 'url'], 'WebPage': ['name'],
                'Article': ['headline'], 'BlogPosting': ['headline'], 'NewsArticle': ['headline'], 'BreadcrumbList': ['itemListElement'],
                'FAQPage': ['mainEntity'], 'Product': ['name'], 'Event': ['name', 'startDate'], 'Person': ['name']}
    for d in top:
        if not isinstance(d, dict):
            continue
        if '@context' not in d:
            probs.append('no @context')
        items = d.get('@graph') if isinstance(d.get('@graph'), list) else [d]
        for it in items:
            if not isinstance(it, dict):
                continue
            t = it.get('@type')
            if not t:
                probs.append('an item has no @type')
                continue
            for tt in (t if isinstance(t, list) else [t]):
                for prop in REQUIRED.get(tt, []):
                    if prop not in it or it[prop] in ('', [], None):
                        probs.append(f'{tt} has no {prop}')
    return ('incomplete', '; '.join(sorted(set(probs)))) if probs else (None, '')


def page_checks(res, page, site):
    """Every page-level check on one built page. page: {'url', 'rel', 'text', 'doc'}; site: the shared facts (see audit_build)."""
    d, url, build = page['doc'], page['url'], site['build']
    live = site['live_url']
    # ---- SEO
    title = d.clean_title
    res.record('seo.title-missing', url, [] if title else [{'label': 'No <title>'}])
    if title:
        n = len(title)
        res.record('seo.title-length', url, [] if 30 <= n <= 60 else [{'label': f'"{title[:90]}" — {n} characters', 'key': 'title'}],
                   detail=f'{n} characters', extra={'value': title})
    desc = (d.meta('description') or '').strip()
    res.record('seo.desc-missing', url, [] if desc else [{'label': 'No meta description', 'key': 'desc'}])
    if desc:
        n = len(desc)
        res.record('seo.desc-length', url, [] if 70 <= n <= 160 else [{'label': f'{n} characters', 'key': 'desc'}], detail=f'{n} characters', extra={'value': desc})
    h1 = [h for h in d.headings if h['level'] == 1]
    res.record('seo.h1-missing', url, [] if h1 else [{'label': 'No <h1>'}])
    if h1:
        res.record('seo.h1-multiple', url, [{'label': f'H1: "{h["text"][:80]}"', 'key': f'h1:{h["text"][:80]}'} for h in h1[1:]])
    canon = d.canonicals()
    noindex = 'noindex' in d.robots()
    page['noindex'] = noindex
    page['canonical'] = None
    if not canon:
        res.record('seo.canonical-missing', url, [{'label': 'No <link rel="canonical">'}])
    else:
        res.record('seo.canonical-missing', url, [])
        res.record('seo.canonical-duplicate', url, [{'label': c['attrs'].get('href', '')} for c in canon] if len(canon) > 1 else [])
        href = canon[0]['attrs'].get('href', '').strip()
        page['canonical'] = href
        target = urllib.parse.urlsplit(urllib.parse.urljoin((live or 'http://site.invalid') + url, href))
        live_host = urllib.parse.urlsplit(live).netloc.lower() if live else ''
        hosts = {live_host, 'www.' + live_host, live_host[4:] if live_host.startswith('www.') else live_host} if live_host else set()
        other = bool(live_host) and target.netloc.lower() not in hosts and target.netloc != 'site.invalid'
        res.record('seo.canonical-domain', url, [{'label': href, 'key': 'canonical'}] if other else [])
        if not other:
            f = build.follow(target.path or '/')
            bad = f['status'] != 200
            page['canonical_path'] = target.path or '/'
            res.record('seo.canonical-target', url, [{'label': f'{href} — ' + ('not found' if f['status'] == 404 else 'redirects to ' + f['final'] if f['hops'] else str(f['status'])), 'key': 'canonical'}] if bad else [])
    if noindex and site['indexing']:
        res.record('seo.noindex', url, [{'label': 'meta robots: noindex'}])
    if site['indexing'] and site['sitemap'] is not None and url in site['sitemap_paths']:
        why = []
        if noindex:
            why.append({'label': 'The page says noindex'})
        if site['robots'] is not None:
            try:
                if not site['robots'].can_fetch('Googlebot', (live or 'http://site.invalid') + url):
                    why.append({'label': 'robots.txt disallows it'})
            except Exception:
                pass
        res.record('seo.noindex-conflict', url, why)
        cp = page.get('canonical_path')
        if page.get('canonical') and cp:
            res.record('seo.sitemap-canonical', url, [{'label': f'Sitemap: {url} · canonical: {cp}'}] if cp.rstrip('/') != url.rstrip('/') else [])
    social = [k for k in ('og:title', 'og:description', 'og:image', 'twitter:card') if not d.meta(k)]
    res.record('seo.social-tags', url, [{'label': f'No {k}', 'key': k} for k in social])
    bad_json, schema = [], []
    for i, j in enumerate(d.jsonld):
        kind, msg = jsonld_problems(j['raw'])
        if kind == 'invalid':
            bad_json.append({'label': f'Block {i + 1}: {msg}'})
        elif kind == 'incomplete':
            schema.append({'label': f'Block {i + 1}: {msg}', 'key': f'jsonld:{i}', 'cms': 'data-cms-seo' in j['script']['raw']})
    if d.jsonld:
        res.record('seo.jsonld-invalid', url, bad_json)
        res.record('seo.jsonld-schema', url, schema)
    res.record('seo.lang', url, [] if d.lang else [{'label': '<html> has no lang'}])
    path_only = url.split('?')[0]
    res.record('seo.url-format', url, [{'label': path_only}] if len(path_only) > 100 or re.search(r'[A-Z_ ]|%20', path_only) else [])
    # ---- links and assets
    redirects, broken, chains = [], [], []
    seen = set()
    for a in d.anchors:
        href = a['attrs'].get('href', '').strip()
        p = build.local_path(href, url)
        if p is None or never_crawl(p) or p in seen:
            continue
        seen.add(p)
        f = site['follow'](p)
        if f['status'] == 404:
            broken.append({'label': f'{href} — not found', 'key': f'link:{p}', 'href': href})
        elif f['status'] == 'loop':
            chains.append({'label': f'{href} — redirect loop', 'key': f'loop:{p}'})
        elif f['hops']:
            redirects.append({'label': f'{href} → {f["final"]}', 'key': f'link:{p}', 'href': href, 'to': f['final']})
            if len(f['hops']) > 1:
                chains.append({'label': f'{href} — {len(f["hops"])} redirects', 'key': f'chain:{p}'})
        if f['status'] == 200 and f['rel'] and (f['rel'].endswith(('.html', '.htm'))):
            site['inbound'].setdefault(site['build'].url(f['rel']), set()).add(url)
    res.record('technical.link-broken', url, broken)
    res.record('seo.link-redirect', url, redirects)
    res.record('technical.redirect-chain', url, chains)
    assets, missing, mixed = [], [], []
    for img in d.imgs:
        src = img['attrs'].get('src') or img['attrs'].get('data-cms-src') or img['attrs'].get('data-src') or ''
        assets.append(('img', src))
    for s in d.scripts:
        if s['attrs'].get('src'):
            assets.append(('script', s['attrs']['src']))
    for l in d.links:
        if {'stylesheet', 'icon', 'apple-touch-icon', 'manifest'} & set(l['rel']) and l['attrs'].get('href'):
            assets.append(('link', l['attrs']['href']))
    for f_ in d.iframes:
        if f_['attrs'].get('src'):
            assets.append(('iframe', f_['attrs']['src']))
    sizes = {}
    for kind, src in assets:
        if live.startswith('https://') and src.strip().lower().startswith('http://'):
            mixed.append({'label': src[:160]})
        if kind == 'iframe':
            continue
        p = build.local_path(src, url)
        if p is None or never_crawl(p):
            continue
        st, rel = build.serve(p)
        if st == 404:
            missing.append({'label': f'{src[:140]} ({kind})', 'key': f'asset:{p}'})
        elif st == 200:
            sizes[(kind, rel)] = build.size(rel) or 0
    res.record('technical.asset-broken', url, missing)
    if live.startswith('https://'):
        res.record('technical.mixed-content', url, mixed)
    res.record('technical.charset', url, [] if d.charset else [{'label': 'No <meta charset>'}])
    res.record('technical.doctype', url, [] if d.doctype else [{'label': 'No <!doctype html>'}])
    # ---- content
    words = len(d.main_words)
    page['words'] = words
    thin_at = 120 if url == '/' else 250
    res.record('content.thin', url, [{'label': f'{words} words'}] if words < thin_at else [], detail=f'{words} words of the page\'s own text')
    skips, last = [], 0
    for hd in d.headings:
        if hd['chrome']:
            continue
        if last and hd['level'] > last + 1:
            skips.append({'label': f'H{last} → H{hd["level"]}: "{hd["text"][:70]}"', 'key': f'skip:{hd["level"]}:{hd["text"][:60]}'})
        last = hd['level']
    res.record('content.heading-skip', url, skips)
    res.record('content.heading-empty', url, [{'label': f'Empty H{h["level"]}'} for h in d.headings if not h['text'] and '<img' not in d.src[h['end']:h.get('close', h['end'])]])
    words_text = ' '.join(d.words)
    ph = sorted(set(m.group(0) for m in PLACEHOLDER.finditer(words_text)))
    res.record('content.placeholder', url, [{'label': f'"{x}"'} for x in ph[:10]])
    longp = [p for p in d.paragraphs if len(p.split()) > 150]
    res.record('content.long-paragraph', url, [{'label': f'{len(p.split())} words: "{p[:70]}…"'} for p in longp])
    # ---- UI/UX
    no_alt = []
    counts = {}
    for img in d.imgs:
        src = img['attrs'].get('src') or img['attrs'].get('data-cms-src') or ''
        p = build.local_path(src, url) or src
        counts[p] = counts.get(p, 0) + 1
        if 'alt' not in img['attrs'] and img['attrs'].get('role') != 'presentation' and img['attrs'].get('aria-hidden') != 'true':
            no_alt.append({'label': src[-90:] or '(no src)', 'key': f'img:{p}#{counts[p] - 1}', 'src': p})
    res.record('ux.img-alt', url, no_alt)
    unnamed = []
    for a in d.anchors:
        name = (a.get('name') or '').strip() or a['attrs'].get('aria-label', '').strip() or a['attrs'].get('title', '').strip() or a['attrs'].get('aria-labelledby', '')
        inner = d.src[a['end']:a['end'] + 800].split('</a>')[0]
        if not name and not re.search(r'<title>\s*\S|aria-label\s*=\s*["\']\s*\S', inner, re.I):
            unnamed.append({'label': (a['attrs'].get('href', '')[:100] or '(no address)') + (' (icon only)' if '<svg' in inner.lower() or '<img' in inner.lower() else '')})
    res.record('ux.link-name', url, unnamed)
    nob = []
    for b in d.buttons:
        name = (b.get('name') or '').strip() or b['attrs'].get('aria-label', '').strip() or b['attrs'].get('title', '').strip() or b['attrs'].get('aria-labelledby', '')
        if not name and not re.search(r'<title>|aria-label', d.src[b['end']:b['end'] + 600].split('</button>')[0], re.I):
            nob.append({'label': (b['raw'][:90])})
    for i in d.inputs:
        if i['tag'] == 'input' and i['attrs'].get('type', '').lower() in ('submit', 'button', 'reset') and not (i['attrs'].get('value') or i['attrs'].get('aria-label')):
            nob.append({'label': i['raw'][:90]})
    if d.buttons or any(i['attrs'].get('type', '').lower() in ('submit', 'button', 'reset') for i in d.inputs):
        res.record('ux.button-name', url, nob)
    fields = [i for i in d.inputs if i['attrs'].get('type', 'text').lower() not in ('hidden', 'submit', 'button', 'reset', 'image')]
    if fields:
        nolab = []
        for i in fields:
            a = i['attrs']
            if i['wrapped'] or (a.get('id') and a['id'] in d.labels_for) or a.get('aria-label') or a.get('aria-labelledby') or a.get('title'):
                continue
            nolab.append({'label': f'{i["tag"]} {a.get("name") or a.get("id") or a.get("type") or ""}'.strip() + (f' (placeholder "{a["placeholder"][:40]}")' if a.get('placeholder') else ''),
                          'key': f'field:{a.get("name") or a.get("id") or ""}:{a.get("placeholder", "")[:30]}', 'placeholder': a.get('placeholder', '')})
        res.record('ux.form-label', url, nolab)
    if d.iframes:
        res.record('ux.iframe-title', url, [{'label': f['attrs'].get('src', '')[:100]} for f in d.iframes if not f['attrs'].get('title')])
    res.record('ux.duplicate-id', url, [{'label': f'id="{k}" × {n}'} for k, n in d.ids.items() if n > 1])
    # ---- mobile
    vp = d.meta('viewport')
    res.record('mobile.viewport', url, [] if vp else [{'label': 'No <meta name="viewport">', 'key': 'viewport'}])
    if vp:
        low = vp.lower().replace(' ', '')
        ms = re.search(r'maximum-scale=([\d.]+)', low)
        blocked = 'user-scalable=no' in low or 'user-scalable=0' in low or (ms and float(ms.group(1)) < 2)
        res.record('mobile.zoom', url, [{'label': vp, 'key': 'viewport'}] if blocked else [])
    inline = [(f'<{s["tag"]}> style', s['attrs']['style']) for s in d.style_attrs]
    wide = []
    for label, style in inline:
        for prop in ('width', 'min-width'):
            m = re.search(r'(?:^|;)\s*' + prop + r'\s*:\s*([^;]+)', style, re.I)
            v = px(m.group(1)) if m else None
            if v and v > 390 and 'max-width' not in style:
                wide.append({'label': f'{label}: {prop} {m.group(1).strip()}'})
                break
    page['inline_wide'] = wide
    # ---- performance
    html_size = len(page['text'].encode('utf-8'))
    weight = html_size + sum(sizes.values())
    page['bytes'], page['html_bytes'] = weight, html_size
    res.record('performance.page-weight', url, [{'label': f'{weight // 1024} KB before compression'}] if weight > 1536 * 1024 else [],
               detail=f'{weight // 1024} KB', extra={'sev': 'high'} if weight > 3 * 1024 * 1024 else None)
    res.record('performance.html-size', url, [{'label': f'{html_size // 1024} KB'}] if html_size > 150 * 1024 else [])
    block = [s['attrs']['src'] for s in d.scripts if s['in_head'] and s['attrs'].get('src') and 'async' not in s['attrs'] and 'defer' not in s['attrs']
             and s['attrs'].get('type', '').lower() not in ('module', 'text/plain', 'application/ld+json')]
    css_block = [l['attrs'].get('href', '') for l in d.links if 'stylesheet' in l['rel'] and l['in_head'] and l['attrs'].get('media', 'all') in ('', 'all', 'screen')
                 and 'disabled' not in l['attrs']]
    rb = [{'label': f'Script: {s[:100]}'} for s in block] + ([{'label': f'{len(css_block)} stylesheets: ' + ', '.join(c[:40] for c in css_block[:4])}] if len(css_block) > 2 else [])
    res.record('performance.render-blocking', url, rb)
    heavy, nodim, nolazy = [], [], []
    for img in d.imgs:
        a = img['attrs']
        src = a.get('src') or a.get('data-cms-src') or ''
        p = build.local_path(src, url)
        if p:
            st, rel = build.serve(p)
            if st == 200 and rel:
                sz = build.size(rel) or 0
                if sz > 300 * 1024:
                    heavy.append({'label': f'{src[-80:]} — {sz // 1024} KB'})
        if not (a.get('width') and a.get('height')) and not src.lower().endswith('.svg'):
            nodim.append({'label': src[-90:], 'key': f'img:{p or src}', 'src': p or src})
        lazy = a.get('loading', '').lower() == 'lazy' or 'data-cms-src' in a or 'data-src' in a
        if img['index'] >= 2 and not lazy and a.get('loading', '').lower() != 'eager' and a.get('fetchpriority') != 'high':
            nolazy.append({'label': src[-90:], 'key': f'img:{p or src}', 'src': p or src})
    if d.imgs:
        res.record('performance.img-heavy', url, heavy, extra={'sev': 'high'} if any('KB' in h['label'] and int(re.search(r'(\d+) KB', h['label']).group(1)) > 1024 for h in heavy) else None)
        res.record('performance.img-dimensions', url, nodim)
        res.record('performance.img-lazy', url, nolazy)


def site_checks(res, site):
    """Checks that run once for the whole site."""
    build, live, s = site['build'], site['live_url'], site['settings']
    # favicon
    has_icon = any(any('icon' in l['rel'] for l in p['doc'].links) for p in site['pages'].values()) or (build.folder / 'favicon.ico').is_file()
    res.record('technical.favicon', '', [] if has_icon else [{'label': 'No <link rel="icon"> and no /favicon.ico'}])
    res.record('technical.not-found-page', '', [] if (build.folder / '404.html').is_file() else [{'label': 'No "not found" page'}])
    # robots.txt
    robots_txt = build.text('robots.txt')
    probs = []
    if robots_txt is None:
        probs.append({'label': 'No robots.txt'})
    else:
        if site['indexing'] and site['robots'] is not None and not site['robots'].can_fetch('Googlebot', (live or 'http://site.invalid') + '/'):
            probs.append({'label': 'robots.txt blocks search engines from the home page while listing is on'})
        if site['indexing'] and live and 'sitemap:' not in robots_txt.lower():
            probs.append({'label': 'robots.txt does not name the sitemap'})
    res.record('technical.robots', '', probs)
    # sitemap
    sm = site['sitemap']
    if site['indexing'] and live:
        sp = []
        if sm is None:
            sp.append({'label': 'No sitemap.xml'})
        else:
            for e in sm:
                if e['path'] is None:
                    sp.append({'label': f'{e["loc"]} is not on this site'})
                    continue
                f = site['follow'](e['path'])
                if f['status'] != 200:
                    sp.append({'label': f'{e["path"]} — ' + ('not found' if f['status'] == 404 else 'redirects to ' + f['final'])})
        res.record('technical.sitemap', '', sp)
    # stylesheets
    sources = []
    for rel in site['css_files']:
        t = build.text(rel)
        if t:
            sources.append((build.url(rel), t))
    for p in site['pages'].values():
        for i, css in enumerate(p['doc'].styles):
            if css.strip():
                sources.append((f'{p["url"]} <style>', css))
    found = css_findings(sources)
    for k in ('mobile.font-size', 'mobile.tap-target', 'ux.contrast'):
        res.record(k, '', found[k])
    wide = found['mobile.overflow'] + [dict(i, label=f'{p["url"]}: {i["label"]}') for p in site['pages'].values() for i in p.get('inline_wide', [])]
    res.record('mobile.overflow', '', wide)


def cross_page_checks(res, site):
    """Duplicate titles, descriptions and text, and orphan pages: these compare pages with each other."""
    pages = site['pages']
    titles, descs = {}, {}
    for url, p in pages.items():
        if p['doc'].clean_title:
            titles.setdefault(p['doc'].clean_title, []).append(url)
        d = (p['doc'].meta('description') or '').strip()
        if d:
            descs.setdefault(d, []).append(url)
    for url, p in pages.items():
        t = p['doc'].clean_title
        if t:
            others = [u for u in titles[t] if u != url]
            res.record('seo.title-duplicate', url, [{'label': f'Also on {u}'} for u in others])
        d = (p['doc'].meta('description') or '').strip()
        if d:
            others = [u for u in descs[d] if u != url]
            res.record('seo.desc-duplicate', url, [{'label': f'Also on {u}'} for u in others])
    sh = {u: shingles(p['doc'].main_words) for u, p in pages.items() if len(p['doc'].main_words) >= 60}
    urls = sorted(sh)[:400]
    dup = {u: [] for u in urls}
    for i, a in enumerate(urls):
        for b in urls[i + 1:]:
            j = jaccard(sh[a], sh[b])
            if j >= 0.85:
                dup[a].append({'label': f'{round(j * 100)}% the same as {b}'})
                dup[b].append({'label': f'{round(j * 100)}% the same as {a}'})
    for u in urls:
        res.record('content.duplicate', u, dup[u])
    for url, p in pages.items():
        if url == '/' or p.get('noindex'):
            continue
        inbound = site['inbound'].get(url, set()) - {url}
        res.record('seo.orphan', url, [] if inbound else [{'label': 'Found ' + ('in the sitemap' if url in site['sitemap_paths'] else 'among the published files') + ', linked from nowhere'}])


# ---------------------------------------------------------------- the whole published build

def discover(build, live_url='', only=None, cancelled=lambda: False):
    """Every public page of the published build: the files, the sitemap and the links between pages.
    Returns {'pages': {url: page}, 'files', 'sitemap', 'sitemap_paths', 'redirects', 'skipped'}. only: a set of urls to read."""
    folder = build.folder
    files, redirects, css_files = [], [], []
    for p in sorted(folder.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(folder).as_posix()
        if any(x.startswith('.') for x in rel.split('/')):
            continue
        if rel.endswith('.css'):
            css_files.append(rel)
        if not rel.endswith(('.html', '.htm')) or rel == '404.html' or never_crawl('/' + rel) or rel.startswith('_cms/'):
            continue
        files.append(rel)
    sitemap = read_sitemap(build)
    sitemap_paths = {e['path'] for e in sitemap or [] if e['path']}
    pages, queue, seen = {}, [], set()
    for rel in files:
        st, target = build.serve(build.url(rel))
        if st == 'stub' or (st == 301):
            redirects.append({'from': build.url(rel), 'to': target})
            continue
        queue.append(build.url(rel))
    queue = ['/'] + sorted(sitemap_paths) + queue
    while queue:
        if cancelled():
            break
        u = queue.pop(0)
        if u in seen or never_crawl(u):
            continue
        seen.add(u)
        f = build.follow(u)
        if f['status'] != 200 or not f['rel'] or not f['rel'].endswith(('.html', '.htm')):
            continue
        url = build.url(f['rel'])
        if url in pages:
            continue
        if f['rel'] == '404.html':
            continue
        if only is not None and url not in only:
            continue
        text = build.text(f['rel'])
        doc = Doc(text)
        pages[url] = {'url': url, 'rel': f['rel'], 'text': text, 'doc': doc, 'in_sitemap': url in sitemap_paths}
        for a in doc.anchors:
            p = build.local_path(a['attrs'].get('href', ''), url)
            if p and not never_crawl(p) and p not in seen and not re.search(r'\.(png|jpe?g|gif|webp|avif|svg|pdf|zip|mp4|webm|mp3|xml|txt|css|js)$', p, re.I):
                queue.append(p)
    return {'pages': pages, 'files': files, 'sitemap': sitemap, 'sitemap_paths': sitemap_paths, 'redirects': redirects, 'css_files': css_files}


def audit_build(folder, settings, only=None, progress=lambda *a: None, cancelled=lambda: False):
    """Run every deterministic check on the published build. Returns (Results, facts)."""
    live = settings.get('liveUrl', '').rstrip('/')
    build = Build(folder, live)
    progress('Discovering pages', 0, 0)
    found = discover(build, live, None, cancelled)
    robots = None
    rt = build.text('robots.txt')
    if rt is not None:
        robots = urllib.robotparser.RobotFileParser()
        robots.parse(rt.splitlines())
    cache = {}

    def follow(p):
        if p not in cache:
            cache[p] = build.follow(p)
        return cache[p]
    site = {'build': build, 'live_url': live, 'settings': settings, 'indexing': bool(settings.get('liveIndexing', True)),
            'pages': found['pages'], 'sitemap': found['sitemap'], 'sitemap_paths': found['sitemap_paths'], 'robots': robots,
            'inbound': {}, 'follow': follow, 'css_files': found['css_files']}
    res = Results()
    urls = sorted(found['pages'])
    targets = [u for u in urls if only is None or u in only]
    for i, url in enumerate(urls):
        if cancelled():
            break
        page = found['pages'][url]
        if url in targets:
            progress('Checking pages', i + 1, len(urls))
            page_checks(res, page, site)
        else:                                    # a targeted audit still needs every page's links for orphans
            sub = Results()
            page_checks(sub, page, site)
    if only is None and not cancelled():
        progress('Checking the whole site', len(urls), len(urls))
        site_checks(res, site)
        cross_page_checks(res, site)
    elif not cancelled():
        cross = Results()
        cross_page_checks(cross, site)
        for i in cross.issues:
            if i['page'] in targets:
                res.issues.append(i)
    return res, {'site': site, 'found': found, 'urls': urls, 'targets': targets}


# ---------------------------------------------------------------- the live site

def live_checks(res, fetcher, live_url, urls, progress=lambda *a: None, cancelled=lambda: False, limit=60):
    """Fetch the live site's pages (within the fetcher's rules). Security headers and HTTPS are recorded as 'security'."""
    out = {'pages': {}, 'blocked': '', 'home': None}
    home = fetcher.get(live_url + '/')
    out['home'] = {k: home.get(k) for k in ('status', 'error', 'final', 'hops', 'blocked')}
    if home.get('blocked'):
        out['blocked'] = home['error']
        return out
    for i, u in enumerate(urls[:limit]):
        if cancelled():
            break
        progress('Fetching the live site', i + 1, min(len(urls), limit))
        r = home if u == '/' else fetcher.get(live_url + u)
        out['pages'][u] = {'status': r.get('status'), 'error': r.get('error', ''), 'final': r.get('final'), 'hops': len(r.get('hops') or [])}
        if r.get('blocked'):
            res.record('technical.live-status', u, [{'label': f'Not fetched: {r["error"]}'}])
        elif r.get('error') or (r.get('status') or 0) >= 400:
            res.record('technical.live-status', u, [{'label': r.get('error') or f'HTTP {r.get("status")}'}])
        else:
            res.record('technical.live-status', u, [])
            if len(r.get('hops') or []) > 1:
                res.record('technical.redirect-chain', u, [{'label': f'Live: {len(r["hops"])} redirects before {r["final"]}'}])
    if home.get('error') and not home.get('status'):
        return out
    hdr = home.get('headers') or {}
    scheme = urllib.parse.urlsplit(live_url).scheme
    https_items = []
    if scheme != 'https':
        https_items.append({'label': f'The site address is {live_url} (not https)'})
    else:
        plain = fetcher.get('http://' + live_url.split('://', 1)[1] + '/')
        if not plain.get('blocked') and not plain.get('error') and not str(plain.get('final', '')).startswith('https://'):
            https_items.append({'label': 'http:// does not redirect to https://'})
    res.record('security.https', '', https_items)
    if scheme == 'https':
        res.record('security.hsts', '', [] if hdr.get('strict-transport-security') else [{'label': 'No Strict-Transport-Security header'}])
    miss = []
    if hdr.get('x-content-type-options', '').lower() != 'nosniff':
        miss.append({'label': 'X-Content-Type-Options: nosniff'})
    if not hdr.get('x-frame-options') and 'frame-ancestors' not in hdr.get('content-security-policy', ''):
        miss.append({'label': 'X-Frame-Options (or CSP frame-ancestors)'})
    if not hdr.get('referrer-policy'):
        miss.append({'label': 'Referrer-Policy'})
    if not hdr.get('content-security-policy'):
        miss.append({'label': 'Content-Security-Policy'})
    res.record('security.headers', '', miss)
    out['headers'] = {k: hdr.get(k, '') for k in ('strict-transport-security', 'x-content-type-options', 'x-frame-options', 'referrer-policy', 'content-security-policy', 'server')}
    return out
