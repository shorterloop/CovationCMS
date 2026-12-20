"""Claude in the editor: rewrite text, redesign a section, write SEO text, generate blocks.

The key is saved, encrypted, in the database as ANTHROPIC_API_KEY (Settings → Keys and connections) (never sent to the browser, never logged). ANTHROPIC_MODEL picks
the model (default claude-opus-5-5); ANTHROPIC_BASE_URL points somewhere else (a test stub, a proxy).
Only the standard library: the Messages API over urllib.
"""
import html as htmllib
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

import envfile

from . import guidelines

API_VERSION = '2026-10-21'
DEFAULT_MODEL = 'claude-opus-5-5'
# Models that take the server-side refusal fallback; others are sent without it.
FALLBACK_MODELS = ('claude-opus-5-5', 'claude-opus-5', 'claude-sonnet-5-5', 'claude-fable-5-2', 'claude-fable-5-1')
EFFORT_MODELS = re.compile(r'^claude-(opus-5|sonnet-5|fable|mythos|haiku-5|opus-4-[5-8])')
MAX_INPUT = 150_000                  # characters of html/text sent in one request
PER_MINUTE = 12                      # requests per person per minute
PER_DAY = 400

SYSTEM = """You are the writing and design assistant inside a website editor. People select part of their web page and ask you to change it.

Rules for every answer:
- Answer with the result only: no preamble, no explanation, no Markdown code fences, no quotes around it.
- Write for real visitors of the site. Keep facts, names, prices, numbers, dates and links exactly as given unless asked to change them. Never invent testimonials, statistics, awards or customer names; when content is needed and none is given, write clearly marked placeholders such as [Customer name].
- Match the language of the content you are given unless asked to translate.

When asked for HTML:
- Return one HTML fragment that can replace the selected element: no <html>, <head> or <body>, no <script>, no <style> elements, no inline event handlers (onclick and the like), no javascript: links.
- Reuse the class names, structure and image addresses of the HTML you were given so the site's own stylesheet keeps styling it. When you need a new layout, prefer the editor's library classes described in the request.
- Keep it accessible: real headings in order, alt text on images, labels on form fields, buttons as <a> or <button> with text.
- Keep every link (href) and image (src) that was in the original unless asked to remove it.

When asked for JSON: return one JSON value and nothing else."""

MODES = {
    'text': 'Answer with the new text only, as plain text. Keep line breaks only where the original had them.',
    'html': 'Answer with the HTML fragment only.',
    'json': 'Answer with JSON only.',
}

_hits, _hits_lock = {}, threading.Lock()


def model():
    return envfile.get('ANTHROPIC_MODEL') or DEFAULT_MODEL


def configured():
    return bool(envfile.get('ANTHROPIC_API_KEY'))


def status():
    return {'configured': configured(), 'model': model(), 'prices': PRICES,
            'hint': '' if configured() else 'Add your Claude API key to use it.', 'settings': '/admin/settings/advanced'}


def allow(user):
    """Per-person limits, so a stuck button or a shared login cannot run up the bill."""
    now = time.time()
    with _hits_lock:
        hits = [t for t in _hits.get(user, []) if now - t < 86400]
        if sum(1 for t in hits if now - t < 60) >= PER_MINUTE:
            return 'Too many AI requests in a minute. Wait a moment and try again.'
        if len(hits) >= PER_DAY:
            return 'The daily AI limit for your account is used up. It resets within 24 hours.'
        hits.append(now)
        _hits[user] = hits
    return ''


class AIError(Exception):
    def __init__(self, message, status=502, code=0, detail=''):
        super().__init__(message)
        self.status = status
        self.code = code          # the API's HTTP status, when the API answered with an error
        self.detail = detail      # the API's own error message (never the key)


# Which Agent Skills each kind of request uses (features/_ai_skills.py): design, health, fix, seo, schema, blog, write, ping.
TASKS = ('design', 'health', 'fix', 'seo', 'schema', 'blog', 'write', 'ping', 'optimize')


def call(prompt, effort='low', max_tokens=16000, meta=None, task=None, schema=None):
    """Every Claude request goes through here. Returns the answer's text. meta (a dict) gets usage, model, mode and skills.
    task picks the Agent Skills (or, without them, the distilled guide); schema (JSON Schema) asks for structured output
    on requests that run without skills. Thinking is left adaptive; no temperature, no prefill, no budget_tokens."""
    key = envfile.get('ANTHROPIC_API_KEY')
    if not key:
        raise AIError('AI is not set up. Add an Anthropic API key in Settings → Advanced → Keys and connections.', 400)
    from . import _ai_skills
    return _ai_skills.run(prompt, task=task, effort=effort, max_tokens=max_tokens, meta=meta, schema=schema)


def _post(body, beta='', timeout=180):
    """One POST /v1/messages with retries on 429/5xx. Returns the response JSON or raises AIError (never with the key)."""
    key = envfile.get('ANTHROPIC_API_KEY')
    m = body.get('model') or model()
    headers = {'content-type': 'application/json', 'x-api-key': key, 'anthropic-version': API_VERSION}
    if beta:                                  # e.g. the server-side refusal fallback
        headers['anthropic-beta'] = beta
    base = (envfile.get('ANTHROPIC_BASE_URL') or 'https://api.anthropic.com').rstrip('/')
    data = json.dumps(body).encode()
    for attempt in range(3):
        req = urllib.request.Request(base + '/v1/messages', data=data, method='POST', headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                res = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            try:
                err = json.loads(e.read() or b'{}').get('error', {})
            except ValueError:
                err = {}
            kind, msg = err.get('type', ''), str(err.get('message', ''))[:300]
            retry = e.code in (429, 500, 502, 503, 504, 529) and attempt < 2
            if retry:
                wait = e.headers.get('retry-after')
                time.sleep(min(float(wait) if wait and wait.replace('.', '', 1).isdigit() else 2 * (attempt + 1), 10))
                continue
            if e.code == 401 or kind == 'authentication_error':
                raise AIError('The Anthropic API key was not accepted. Check it in Settings → Advanced → Keys and connections.', 502)
            if e.code == 402 or kind == 'billing_error':
                raise AIError('The Anthropic account behind the key has no credit left.', 502)
            if (e.code in (403, 404) or kind in ('permission_error', 'not_found_error')) and re.search(r'skill|container|code[_ ]execution', msg, re.I):
                raise AIError(f'Claude could not use the skills ({e.code}): {msg}', 502, code=e.code, detail=msg)
            if e.code == 403 or kind == 'permission_error':
                raise AIError('The API key may not use this model. Set ANTHROPIC_MODEL to one it can use.', 502)
            if e.code == 404 or kind == 'not_found_error':
                raise AIError(f'The model {m} was not found. Check ANTHROPIC_MODEL.', 502)
            if e.code == 429:
                raise AIError('Claude is getting too many requests from this key. Try again in a minute.', 503)
            if e.code in (529,) or kind == 'overloaded_error':
                raise AIError('Claude is overloaded right now. Try again in a minute.', 503)
            raise AIError(f'Claude could not answer ({e.code}): {msg or kind or "unknown error"}', 502, code=e.code, detail=msg or kind)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt < 2:
                time.sleep(2)
                continue
            raise AIError(f'Could not reach Claude: {getattr(e, "reason", e)}', 503)
    return res


FENCE = re.compile(r'^\s*```[a-zA-Z0-9_-]*\s*\n(.*?)\n?```\s*$', re.S)


def unfence(text, mode='text'):
    """The answer without a ``` fence, and for HTML and JSON without words around it ("Here you go:")."""
    m = FENCE.match(text)
    if m:
        return m.group(1).strip()
    if mode in ('html', 'json'):
        inner = re.search(r'```[\w-]*[ \t]*\n(.*?)\n?```', text, re.S)
        if inner:
            return inner.group(1).strip()
        if mode == 'html':
            a, b = text.find('<'), text.rfind('>')
            if 0 < a < b:                       # words before or after the markup
                return text[a:b + 1].strip()
        else:
            a = min([i for i in (text.find('{'), text.find('[')) if i >= 0] or [-1])
            b = max(text.rfind('}'), text.rfind(']'))
            if 0 < a < b:
                return text[a:b + 1].strip()
    return text.strip()


# ---- making model HTML safe to put in a page

DROP_WITH_CONTENT = {'script', 'style', 'noscript', 'template', 'object', 'embed', 'applet', 'frame', 'frameset', 'foreignobject'}
DROP_TAG = {'html', 'head', 'body', 'meta', 'link', 'base', 'title'}
VOID = {'area', 'br', 'col', 'hr', 'img', 'input', 'source', 'track', 'wbr'}
URL_ATTRS = {'href', 'src', 'action', 'formaction', 'poster', 'xlink:href', 'data', 'background', 'cite', 'srcset'}
IFRAME_HOSTS = ('www.youtube.com', 'www.youtube-nocookie.com', 'player.vimeo.com', 'www.google.com', 'maps.google.com',
                'open.spotify.com', 'www.loom.com', 'calendly.com')


def safe_url(v):
    s = re.sub(r'[\x00-\x20]+', '', htmllib.unescape(v)).lower()
    return not (s.startswith(('javascript:', 'vbscript:')) or (s.startswith('data:') and not s.startswith('data:image/')))


class Sanitiser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out, self.skip = [], 0

    def tag(self, tag, attrs, close=''):
        t = tag.lower()
        if t == 'iframe':
            src = dict(attrs).get('src') or ''
            if urllib.parse.urlparse(src).hostname not in IFRAME_HOSTS:
                return False
        keep = []
        for k, v in attrs:
            k = k.lower()
            if k.startswith('on') or k in ('srcdoc', 'formaction') or k.startswith('data-cms'):
                continue
            if v is not None and k in URL_ATTRS and not safe_url(v):
                continue
            if v is not None and k == 'style' and re.search(r'expression\s*\(|javascript:|behavior\s*:|-moz-binding', v, re.I):
                continue
            keep.append(f' {k}' if v is None else f' {k}="{htmllib.escape(v, quote=True)}"')
        self.out.append(f'<{t}{"".join(keep)}{close}>')
        return True

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if self.skip or t in DROP_WITH_CONTENT:
            if t in DROP_WITH_CONTENT and t not in VOID:
                self.skip += 1
            return
        if t in DROP_TAG:
            return
        if not self.tag(t, attrs) and t not in VOID:
            self.skip += 1               # a disallowed iframe: drop it and what is inside

    def handle_startendtag(self, tag, attrs):
        t = tag.lower()
        if self.skip or t in DROP_WITH_CONTENT or t in DROP_TAG:
            return
        self.tag(t, attrs, '' if t in VOID else ' /')     # svg shapes keep their self-closing slash

    def handle_endtag(self, tag):
        t = tag.lower()
        if self.skip:
            if t in DROP_WITH_CONTENT or t == 'iframe':
                self.skip -= 1
            return
        if t in DROP_TAG or t in VOID:
            return
        self.out.append(f'</{t}>')

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data.replace('<', '&lt;').replace('>', '&gt;'))

    def handle_entityref(self, name):
        if not self.skip:
            self.out.append(f'&{name};')

    def handle_charref(self, name):
        if not self.skip:
            self.out.append(f'&#{name};')

    def handle_comment(self, data):
        pass

    def handle_decl(self, decl):
        pass


def sanitise(fragment):
    p = Sanitiser()
    p.feed(fragment)
    p.close()
    return ''.join(p.out).strip()


# ---- routes

def prompt_of(b):
    mode = b.get('mode') if b.get('mode') in MODES else 'text'
    instruction = str(b.get('instruction') or '').strip()[:4000]
    if not instruction:
        raise AIError('Say what Claude should do.', 400)
    parts = []
    ctx = str(b.get('context') or '').strip()[:12000]
    if ctx:
        parts.append(f'<context>\n{ctx}\n</context>')
    for k in ('html', 'text'):
        v = str(b.get(k) or '')
        if len(v) > MAX_INPUT:
            raise AIError('That is too much to send at once. Select a smaller part of the page.', 400)
        if v.strip():
            parts.append(f'<{k}>\n{v}\n</{k}>')
    parts.append(f'<task>\n{instruction}\n</task>')
    parts.append(MODES[mode])
    return mode, '\n\n'.join(parts)


def writing_for(b):
    """The page or post a request from the browser is about: its own audience and purpose count (features/guidelines.py)."""
    page, item = str(b.get('page') or ''), str(b.get('item') or '')
    return guidelines.writing_for(guidelines.rel_of(page) if page else '', item)


def complete(handler, login):
    b = handler.body_json()
    try:
        mode, prompt = prompt_of(b)
        if not configured():
            raise AIError('AI is not set up. Add an Anthropic API key in Settings → Advanced → Keys and connections.', 400)
        limited = allow(login)
        if limited:
            raise AIError(limited, 429)
        effort = 'medium' if mode == 'html' or b.get('effort') == 'medium' else 'low'
        # the browser names the kind of request; without it: HTML is a design, JSON is search text, plain text a rewrite
        task = b.get('task') if b.get('task') in TASKS else 'design' if mode == 'html' else 'seo' if mode == 'json' else 'write'
        meta = {}
        with writing_for(b):
            text = unfence(call(prompt, effort=effort, meta=meta, task=task), mode)
        if mode == 'html':
            text = sanitise(text)
            if not re.search(r'<[a-z]', text):
                raise AIError('Claude did not return HTML. Try again or reword the request.', 502)
        elif mode == 'json':
            try:
                json.loads(text)
            except ValueError:
                raise AIError('Claude did not return valid JSON. Try again.', 502)
        handler.json({'result': text, 'model': meta.get('model') or model(), 'aiMode': meta.get('mode', ''), 'skills': meta.get('skills', [])})
    except AIError as e:
        handler.json({'error': str(e), 'setup': not configured()}, e.status)


def get_status(handler, login):
    handler.json(status())


# ---- Redesign with AI: 2 or 3 variations of a part of the page, in the page's own theme

# US dollars per million input and output tokens, for the cost shown in the editor (an estimate, not a bill).
PRICES = {'claude-opus-5-5': (4, 20), 'claude-opus-5': (5, 25), 'claude-sonnet-5-5': (2, 10), 'claude-sonnet-5': (2, 10),
          'claude-haiku-5-5': (0.1, 0.5), 'claude-fable-5-2': (8, 40), 'claude-fable-5-1': (10, 50), 'claude-fable-5': (10, 50),
          'claude-opus-4-8': (5, 25), 'claude-sonnet-4-6': (3, 15), 'claude-haiku-4-5': (1, 5)}
VARIATION_MARK = re.compile(r'<!--\s*variation\s*:?\s*(.*?)-->', re.I | re.S)
VARIATIONS_TASK = """Make {count} different variations of the <html> (the part of the page that was selected). Each variation replaces it on the page.

Before each variation write one line: <!-- variation: A short name | one sentence on what is different -->
then the HTML of that variation. Nothing else: no notes, no fences.

Rules for every variation:
- It must look at home on this site: use the class names and CSS variables listed in <theme> and the classes already in the <html>. Never write colours, fonts or sizes in style attributes; when you need a colour, use one of the theme's CSS variables in a class the theme already has, or the library tone attributes.
- Keep the real words, links (href), pictures (src, alt) and numbers from the <html> unless the task asks for new copy. Everything listed in <keep> must appear word for word.
- Never invent testimonials, quotes, customer names, logos, statistics, prices, awards or other business facts. Where the design needs one and the <html> has none, put a clearly marked placeholder such as [Customer quote: add a real one] or [Number: add a real figure].
- Use only pictures and videos already in the <html> or the page; no new external images, fonts, scripts or iframes.
- Each variation is one complete fragment that can replace the selected HTML (for a whole page: the sections in order).
- Make the variations really different from each other, not small edits of one design."""


def price_of(model_id, usage):
    p = PRICES.get(model_id) or next((v for k, v in PRICES.items() if model_id.startswith(k)), None)
    if not p or not usage:
        return None
    i = (usage.get('input_tokens') or 0) + (usage.get('cache_creation_input_tokens') or 0) * 1.25 + (usage.get('cache_read_input_tokens') or 0) * 0.1
    return round((i * p[0] + (usage.get('output_tokens') or 0) * p[1]) / 1_000_000, 4)


URL_IN_STYLE = re.compile(r'url\(\s*([\'"]?)(.*?)\1\s*\)', re.I)
COLOUR_PROPS = re.compile(r'^\s*(color|background(-color|-image)?|border(-\w+)?-color|fill|stroke|font(-family|-size)?|box-shadow|text-shadow|outline-color)\s*$', re.I)
ATTR_URL = re.compile(r'\s(src|href|poster|srcset)="([^"]*)"', re.I)


def tidy_variation(html, original):
    """No external assets the page did not have, and no inline colours or fonts other than the theme's variables."""
    known = set(re.findall(r'(?:src|href|poster|srcset)="([^"]*)"', original)) | set(m[1] for m in URL_IN_STYLE.findall(original))

    def foreign(u):
        u = htmllib.unescape(u).strip()
        return bool(re.match(r'^(https?:)?//', u, re.I)) and u not in known

    def fix_style(m):
        decls = []
        for d in htmllib.unescape(m.group(1)).split(';'):
            if ':' not in d:
                continue
            k, v = d.split(':', 1)
            if COLOUR_PROPS.match(k) and not re.fullmatch(r'\s*(var\(--[\w-]+(,[^;]*)?\)|inherit|currentcolor|transparent|none|initial|unset)\s*(!important)?\s*', v, re.I):
                continue
            if any(foreign(u[1]) for u in URL_IN_STYLE.findall(v)):
                continue
            decls.append(f'{k.strip()}: {v.strip()}')
        return f' style="{htmllib.escape("; ".join(decls), quote=True)}"' if decls else ''

    html = re.sub(r'\sstyle="([^"]*)"', fix_style, html)

    def fix_url(m):
        attr, val = m.group(1).lower(), m.group(2)
        if attr == 'href':
            return m.group(0)                      # links to other sites are fine; javascript: is already gone
        if attr == 'srcset':
            parts = [p for p in val.split(',') if p.strip() and not foreign(p.strip().split()[0])]
            return f' srcset="{",".join(parts)}"' if parts else ''
        return '' if foreign(val) else m.group(0)
    html = ATTR_URL.sub(fix_url, html)
    html = re.sub(r'<iframe\b[^>]*>.*?</iframe>', lambda m: m.group(0) if m.group(0) in original else '', html, flags=re.I | re.S)
    return re.sub(r'<img\b(?![^>]*\ssrc=")[^>]*>', '', html, flags=re.I)


def variations(handler, login):
    b = handler.body_json()
    try:
        if not configured():
            raise AIError('Claude is not set up yet.', 400)
        original = str(b.get('html') or '')
        if not original.strip():
            raise AIError('Select a part of the page first.', 400)
        count = max(1, min(3, int(b.get('count') or 3)))
        keep = [str(k)[:300] for k in (b.get('keep') or [])][:40]
        theme = str(b.get('theme') or '')[:14000]
        b2 = {'mode': 'html', 'html': original, 'context': b.get('context'),
              'instruction': (str(b.get('instruction') or '').strip() or 'A fresh design of the same content.')[:4000]}
        mode, prompt = prompt_of(b2)
        extra = [f'<theme>\n{theme}\n</theme>'] if theme.strip() else []
        if keep:
            extra.append('<keep>\n' + '\n'.join(f'- {k}' for k in keep) + '\n</keep>')
        prompt = '\n\n'.join(extra + [prompt.replace(MODES['html'], VARIATIONS_TASK.format(count=count))])
        limited = allow(login)
        if limited:
            raise AIError(limited, 429)
        meta = {}
        with writing_for(b):
            text = call(prompt, effort='medium', max_tokens=32000, meta=meta, task='design')
        text = re.sub(r'^\s*```[\w-]*\s*\n|\n?```\s*$', '', text.strip())
        marks = list(VARIATION_MARK.finditer(text))
        chunks = []
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            title, _, summary = m.group(1).strip().partition('|')
            chunks.append((title.strip()[:80] or f'Variation {i + 1}', summary.strip()[:240], text[m.end():end]))
        if not chunks:
            chunks = [('Variation 1', '', unfence(text, 'html'))]
        out = []
        for title, summary, html in chunks[:count]:
            html = tidy_variation(sanitise(html), original)
            if re.search(r'<[a-z]', html):
                out.append({'title': title, 'summary': summary, 'html': html})
        if not out:
            raise AIError('Claude did not return a design. Try again or reword the request.', 502)
        used = meta.get('model') or model()
        handler.json({'variations': out, 'model': used, 'usage': meta.get('usage') or {}, 'cost': price_of(used, meta.get('usage')),
                      'aiMode': meta.get('mode', ''), 'skills': meta.get('skills', [])})
    except AIError as e:
        handler.json({'error': str(e), 'setup': not configured()}, e.status)
    except (TypeError, ValueError):
        handler.json({'error': 'That request was not understood.'}, 400)


ROUTES = {
    ('POST', 'ai/complete'): ('ai.use', complete),
    ('GET', 'ai/status'): ('site.view', get_status),
    ('POST', 'ai/variations'): ('ai.use', variations),
}
