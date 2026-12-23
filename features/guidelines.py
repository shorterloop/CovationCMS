"""Site guidelines: who the site is for, what it is for, and how it sounds and looks. Three things use them:

- every AI feature writes and designs by them (for_ai, added to each request in features/_ai_skills.py and given to AI apps);
- a page or post may have an audience and purpose of its own, which then counts instead of the site's;
- the check before publishing, when it is switched on: what is about to go out is read, whoever wrote it, and a publish waits
  until it passes (before_publish, called by server.py for a publish and for moving an environment on).

The check has three parts. Exact rules (words to avoid, texts a page has to carry, and length limits: features/_guidelines_limits.py)
need no AI. The principles are judged by Claude
(features/_guidelines_check.py), and with a voice guide Claude also scores each page (features/_guidelines_voice.py). An answer is kept by the content, the guidelines and the audience it was given for, so a
page that did not change is not read again, and one that did can never go out on an old answer.

When the check cannot be done (no key, Claude out of reach), the publish waits too: it never counts as passed.

Kept in the store: guidelines/site, guidelines/settings, guidelines/pages (own audiences), guidelines/accepted, guidelines/results,
guidelines/limits, guidelines/voice.
"""
import contextlib
import threading
from concurrent.futures import ThreadPoolExecutor

from . import _guidelines_check as check
from . import _guidelines_limits as limits
from . import _guidelines_voice as voice

PERMS = {'guidelines.manage': 'Change the site guidelines and the check before publishing, and accept what it finds'}

TEXTS = {'audience': 1500, 'purpose': 1500, 'voice': 8000, 'content': 8000, 'design': 8000, 'layout': 8000, 'disclosures': 8000}
TITLES = {'audience': 'Audience', 'purpose': 'Purpose', 'voice': 'Voice', 'content': 'Content', 'design': 'Design', 'layout': 'Layout',
          'disclosures': 'Disclosures', 'words': 'Words to avoid', 'required': 'Required text', 'length': 'Length',
          'score': 'Voice score', 'pattern': 'Repeated pattern', 'facts': 'Facts'}
VOICE = ('score', 'pattern', 'facts')
SETTINGS = {'mode': 'off',            # off; warn: shown before publishing; block: a publish waits until the check passes
            'where': 'production',    # production, or all: test environments too
            'ai': True,               # Claude judges the written guidelines; without it only the exact rules count
            'accept': True}           # owners and admins may accept a finding as it is
KEEP = 3000                           # answers kept
AT_ONCE = 4                           # requests to Claude side by side

CTX = None
_lock = threading.RLock()
_tls = threading.local()


class Held(ValueError):
    """The check did not let a publish through. findings: what to change; unchecked: what could not be checked."""

    def __init__(self, findings, unchecked=(), why=''):
        self.findings, self.unchecked = findings, list(unchecked)
        self.pages = sorted({p for f in findings for p in f['pages']} | set(self.unchecked))
        lines = [f'{f["where"]}: {f["rule"] + ": " if f.get("topic") in VOICE and f.get("rule") else ""}{f["problem"]} {f["fix"]}'.strip() for f in findings[:6]]
        if len(findings) > 6:
            lines.append(f'And {len(findings) - 6} more.')
        if self.unchecked:
            lines.append(f'{len(self.unchecked)} could not be checked: {why or "try again"}')
        super().__init__('Nothing was published, because of the site guidelines. ' + ' '.join(lines))


@contextlib.contextmanager
def taking_down():
    """A publish that takes a page off the site does not wait for the check; what may not go out was left out of it (without_held)."""
    _tls.down = True
    try:
        yield
    finally:
        _tls.down = False


def on_start(ctx):
    global CTX
    CTX = limits.CTX = ctx


# ---------------------------------------------------------------- the guidelines

def site():
    g = CTX.store.get('guidelines/site', {}) or {}
    return {**{k: '' for k in TEXTS}, 'words': [], 'required': [], **g}


def settings():
    s = {**SETTINGS, **(CTX.store.get('guidelines/settings', {}) or {})}
    return s


def own():
    return CTX.store.get('guidelines/pages', {}) or {}


def ready(g=None):
    g = g or site()
    return bool(g['audience'] and g['purpose'])


def page_of(coll, it, bases=None):
    """The file a post, resource or term is published as."""
    from . import blog
    return it.get('page') or f'{(bases or blog.settings()["bases"])[coll]}/{it.get("slug")}/index.html'


def item_of(rel):
    """(collection, item) of the post, resource or term whose page this is."""
    try:
        from . import blog
        bases = blog.settings()['bases']
        for coll in blog.COLLS:
            for it in blog.items(coll):
                if rel == page_of(coll, it, bases):
                    return coll, it
    except Exception:
        pass
    return None, None


def key_of(rel):
    """What a page's own audience is kept under: a post keeps it when its address changes."""
    coll, it = item_of(rel)
    return f'{coll}/{it["id"]}' if it else rel


def rel_of(path):
    """A page's file from its file name or address (about, /about/, about.html)."""
    p = str(path or '').split('?')[0].strip().lstrip('/')
    made = None
    for cand in (p, p.rstrip('/') + '/index.html' if p.strip('/') else 'index.html', p.rstrip('/') + '.html'):
        f = CTX.site_path(cand, CTX.PAGE_EXT)
        if f and f.is_file():
            return CTX.rel_of(f)
        made = CTX.feature_pages() if made is None else made
        if cand in made:
            return cand
    return ''


def for_whom(key, g=None, mine=None):
    g, o = g or site(), (mine if mine is not None else own()).get(key) or {}
    return {'audience': o.get('audience') or g['audience'], 'purpose': o.get('purpose') or g['purpose']}


def type_of(key, url='', mine=None):
    """The type of a page, for its voice score: the one somebody chose, or a guess from its address."""
    coll, _, iid = key.partition('/')
    chosen = ((mine if mine is not None else own()).get(key) or {}).get('type')
    return chosen if chosen in voice.NAMES else voice.guess(url or (CTX.page_url(key) if key else '/'), coll if coll in ('posts', 'resources', 'glossary') and '.' not in iid else '')


def as_text(g, whom, exact_rules=True):
    rows = [('audience', whom['audience']), ('purpose', whom['purpose'])] + [(k, g[k]) for k in ('voice', 'content', 'design', 'layout', 'disclosures')]
    if exact_rules:
        rows.append(('words', '\n'.join(f'- "{w["avoid"]}"' + (f': write "{w["use"]}"' if w.get('use') else '') + (f' (at most {w["times"]} times on a page)' if w.get('times') else '') for w in g['words'])))
        rows.append(('required', '\n'.join(f'- "{r["text"]}"' + (f', on pages under {r["pages"]}' if r.get('pages') else '')
                                           + (f', on pages that mention: {r["when"]}' if r.get('when') else '') for r in g['required'])))
        rows.append(('length', limits.as_text()))
    body = '\n\n'.join(f'{TITLES[k]}:\n{v}' for k, v in rows if v)
    return f'<site_guidelines>\n{body}\n</site_guidelines>' if body else ''


@contextlib.contextmanager
def writing_for(rel='', key=''):
    """Requests to Claude made inside are for this page: its own audience and purpose count."""
    before = getattr(_tls, 'key', '')
    try:
        _tls.key = key or (key_of(rel) if rel else '')
    except Exception:
        _tls.key = ''
    try:
        yield
    finally:
        _tls.key = before


def for_ai(key=None):
    """What every request that writes or designs gets on top of its own instructions; empty without guidelines."""
    if CTX is None:
        return ''
    g, key = site(), key if key is not None else getattr(_tls, 'key', '')
    text = '\n\n'.join(x for x in (as_text(g, for_whom(key, g)), voice.for_writing(voice.get(CTX.store), type_of(key) if key else '')) if x)
    return ('The site\'s guidelines. Everything you write or design for this site follows them, also where the request or a skill says otherwise. '
            'They never allow inventing facts. The audience and purpose are background: do not repeat them on the page.\n\n' + text) if text else ''


# ---------------------------------------------------------------- what goes out, as things to check

def things(files, g, s):
    """files: {path: {'text', 'made', 'old'}}. Returns the exact findings and what Claude has to read, each thing once."""
    from . import ai
    mine, exact, ask, parts, v = own(), [], {}, limits.active(), voice.get(CTX.store)
    judged = s['ai'] and any(g[k] for k in TEXTS)

    def add(kind, text, whom, key, rel):
        if not judged or not check.squash(text):
            return
        rules = as_text(g, whom, exact_rules=False)
        ident = check.digest(kind, text, rules)
        t = ask.setdefault(ident, {'id': ident, 'kind': kind, 'text': text, 'rules': rules, 'key': key, 'pages': [], 'where': ''})
        t['pages'].append(rel)
    for rel, f in sorted(files.items()):
        if rel.lower().endswith('.css'):
            if g['design'] or g['layout']:
                add('css', check.new_css(f['text'], f.get('old') or ''), {'audience': '', 'purpose': ''}, rel, rel)
            continue
        url, (coll, it) = CTX.page_url(rel), item_of(rel)
        key = f'{coll}/{it["id"]}' if it else rel
        page = check.read(headed(rel, f['text']), post=bool(it and f.get('made')))
        for x in check.exact(g, rel, url, page['words']):
            exact.append({**x, 'key': key, 'pages': [rel], 'where': url})
        if f.get('made') and not it:
            continue                                   # a list of posts: its words are the posts', which are checked themselves
        for shared, x in limits.findings(f['text'], parts, post=bool(it and f.get('made'))):
            exact.append({**x, 'key': 'shared' if shared else key, 'pages': [rel], 'where': 'Header, menu or footer' if shared else url})
        add('page', page['main'] + (f'\nStyles in the page:\n{page["style"]}' if page['style'] and (g['design'] or g['layout']) else ''),
            for_whom(key, g, mine), key, rel)
        kind, said = type_of(key, url, mine), voice.outline(page['main'])
        if s['ai'] and v['on'] and voice.counts(v, kind) and voice.enough(said):
            rules = voice.rules(v, kind, for_whom(key, g, mine))
            ident = check.digest('voice', voice.VERSION, said, rules, v['guide'], v['facts'])
            t = ask.setdefault(ident, {'id': ident, 'kind': 'voice', 'text': said, 'rules': rules, 'key': key, 'pages': [], 'where': '', 'type': kind})
            t['pages'].append(rel)
        add('shared', page['shared'], {'audience': g['audience'], 'purpose': g['purpose']}, 'shared', rel)
    for t in ask.values():
        t['where'] = {**dict.fromkeys(('page', 'voice'), ', '.join(CTX.page_url(r) for r in t['pages'][:3])), 'shared': 'Header, menu or footer',
                      'css': t['pages'][0]}[t['kind']]
    return exact, list(ask.values()), ai.configured()


def headed(rel, text):
    """The page with the title and description Search & AI gives it, as visitors and search engines get it."""
    try:
        from . import seo
        return seo.SITE.head(text, rel, seo.conf())
    except ImportError:
        return text


def with_titles(env, files):
    """files, without pages that are taken off the site, and with those whose search title or description changed: they go out
    with every publish, also when the page itself did not change."""
    from . import seo, _urls_core
    off = {r['file'] for r in _urls_core.registry()['pages'].values() if r.get('unpublished') and r.get('kind') == 'file'} if env == CTX.PROD else set()
    out = {rel: f for rel, f in files.items() if rel not in off or f.get('back')}
    heads = lambda t: (lambda p: (check.squash(p.title), check.squash(p.metas.get('description'))))(seo.Page(t))
    for rel in (seo.conf().get('pages') or {}):
        if rel in out or rel in off:
            continue
        stem = rel.rsplit('.', 1)[0]
        live = next((f for f in (CTX.env_dir(env) / c for c in (stem + '/index.html', rel, stem + '.html')) if f.is_file()), None)
        there = CTX.env_src(env) / rel
        if live and there.is_file():
            text = CTX.read(there)
            if heads(headed(rel, text)) != heads(CTX.read(live)):
                out[rel] = {'text': text, 'made': not (CTX.SITE / rel).is_file()}
    return out


def results():
    return CTX.store.get('guidelines/results', {}) or {}


def _keep(ident, answer):
    with _lock:
        r = results()
        r.pop(ident, None)
        r[ident] = {'time': CTX.stamp(), **answer}
        CTX.store.backend.put('guidelines/results', dict(list(r.items())[-KEEP:]))      # not an edit: stays out of the activity log


def review(files, ask=True, progress=None):
    """{'findings', 'unchecked': [paths], 'why', 'read'}: findings with must hold a publish unless they were accepted.
    ask False: only answers there are already count, and nothing is sent to Claude."""
    g, s, v = site(), settings(), voice.get(CTX.store)
    exact, todo, has_key = things(files, g, s)
    ok = CTX.store.get('guidelines/accepted', {}) or {}
    done, why = results(), ''

    def read(t):
        a = done.get(t['id'])
        return bool(a) and not (t['kind'] == 'voice' and voice.unsure(a['voice'], v))
    unread = [t for t in todo if not read(t)]
    if unread and ask and has_key:
        n, stop = [0], threading.Event()

        def one(t):
            if stop.is_set():
                return ''
            try:
                if t['kind'] == 'voice':
                    _keep(t['id'], {'voice': voice.ask(t['text'], t['rules'], v, t['type'], _claude, (done.get(t['id']) or {}).get('voice'))})
                    return ''
                found = check.ask(t['kind'], t['text'], t['rules'], [a['quote'] or a['problem'] for a in ok.values() if a.get('key') == t['key'] and a.get('topic') not in VOICE], _claude)
                _keep(t['id'], {'findings': found})
                return ''
            except Exception as e:
                if getattr(e, 'status', 0) in (400, 502, 503):
                    stop.set()                          # the key, the credit or the service: the rest would fail the same way
                return str(e) or e.__class__.__name__
            finally:
                with _lock:
                    n[0] += 1
                    if progress:
                        progress(n[0], len(unread))
        with ThreadPoolExecutor(AT_ONCE) as pool:
            why = next((w for w in pool.map(one, unread) if w), '')
        done = results()
    elif unread:
        why = 'Claude is not set up. Add a key in Settings › Advanced, or check the exact rules only.' if not has_key else 'it changed after it was checked. Check it again.'
    found, scores = [dict(x) for x in exact], []
    for t in todo:
        r = (done.get(t['id']) or {}).get('voice')
        if r:
            for x in voice.findings(r, v, t['key'], t['text'], ok):
                found.append({**x, 'key': t['key'], 'pages': t['pages'], 'where': t['where']})
            scores.append({**voice.summary(r, v, t['type']), 'where': t['where'], 'key': t['key'], 'page': t['pages'][0], 'time': done[t['id']]['time']})
        for x in (done.get(t['id']) or {}).get('findings') or []:
            found.append({**x, 'key': t['key'], 'pages': t['pages'], 'where': t['where']})
    out = {}
    for x in found:
        x['id'] = x.get('id') or check.finding_id(x['key'], x['topic'], x['quote'], x['problem'])
        x['title'] = TITLES[x['topic']]
        if x['id'] in ok:
            x['accepted'] = {k: ok[x['id']].get(k, '') for k in ('by', 'reason', 'time')}
        if x['id'] in out:                              # the same on several pages of one post, or the same footer twice
            out[x['id']]['pages'] = sorted(set(out[x['id']]['pages']) | set(x['pages']))
        else:
            out[x['id']] = x
    rows = sorted(out.values(), key=lambda x: (bool(x.get('accepted')), not x['must'], x['where']))
    return {'findings': rows, 'unchecked': sorted({p for t in todo if not read(t) for p in t['pages']}), 'why': why,
            'scores': sorted(scores, key=lambda x: (x['mean'], x['where'])), 'read': len(files)}


def _claude(prompt, schema, system=None):
    from . import ai, _ai_skills
    return ai.unfence(_ai_skills.run(prompt, task='guidelines', effort='medium', max_tokens=8000, schema=schema, system_text=system or check.SYSTEM), 'json')


def holding(r):
    return [f for f in r['findings'] if f['must'] and not f.get('accepted')]


def applies(env, s=None):
    s = s or settings()
    return s['mode'] != 'off' and (s['where'] == 'all' or env == CTX.PROD)


# ---------------------------------------------------------------- the gate

def before_publish(env, files, ctx, final):
    """Called twice for each publish: before it starts (final False: there is time to ask Claude), and once nothing can change
    any more (final True: only answers about exactly this content count)."""
    s = settings()
    if s['mode'] != 'block' or not applies(env, s) or getattr(_tls, 'down', False):
        return
    r = review(with_titles(env, files()), ask=not final)
    bad = holding(r)
    if bad or r['unchecked']:
        raise Held(bad, r['unchecked'], r['why'])


def without_held(env, files):
    """The paths that may go out as they are now, without asking Claude: for taking a page down, which must never wait."""
    s = settings()
    if s['mode'] != 'block' or not applies(env, s):
        return set(files)
    r = review(files, ask=False)
    return set(files) - {p for f in holding(r) for p in f['pages']} - set(r['unchecked'])


# ---------------------------------------------------------------- pages that move or go

def on_rename_page(old, new, ctx):
    with _lock:
        o = own()
        gone = o.pop(new, None)                        # of a page that was at this address before
        if old in o:
            o[new] = o.pop(old)
        if gone or new in o:
            CTX.store.put('guidelines/pages', o, note=f'Audience of {CTX.page_url(new)} followed its address')


# ---------------------------------------------------------------- routes

def _text(v, limit):
    return '\n'.join(line.rstrip() for line in str(v or '').replace('\r', '').split('\n')).strip()[:limit]


def save_site(b, login):
    g = {k: _text(b.get(k), n) for k, n in TEXTS.items()}
    if not g['audience'] or not g['purpose']:
        raise ValueError('Say who the site is for and what it is for')
    g['words'] = [{'avoid': _text(w.get('avoid'), 100), 'use': _text(w.get('use'), 200), 'times': limits.number(w.get('times'))} for w in b.get('words') or [] if isinstance(w, dict) and _text(w.get('avoid'), 100)][:300]
    g['required'] = [{'text': check.squash(r.get('text'))[:1000], 'when': _text(r.get('when'), 300), 'pages': _text(r.get('pages'), 200)}
                     for r in b.get('required') or [] if isinstance(r, dict) and check.squash(r.get('text'))][:100]
    CTX.store.put('guidelines/site', {**g, 'by': login, 'updatedAt': CTX.stamp()}, note='Site guidelines')


def get_all(h, login):
    from . import ai
    names = {}
    for k, v in own().items():
        coll, _, iid = k.partition('/')
        try:
            from . import blog
            names[k] = {**v, 'title': blog.get_item(coll, iid)['title'] if coll in blog.COLLS else CTX.page_url(k), 'path': '' if coll in blog.COLLS else k}
        except ValueError:
            continue                                   # the post is gone
    h.json({'site': site(), 'settings': settings(), 'ready': ready(), 'pages': names, 'claude': ai.configured(), 'production': CTX.PROD,
            'environments': len(CTX.env_ids()), 'accepted': [{'id': k, **v} for k, v in (CTX.store.get('guidelines/accepted', {}) or {}).items()][::-1],
            'canManage': CTX.can(login, 'guidelines.manage')})


def post_all(h, login):
    save_site(h.body_json(), login)
    h.json({'ok': True, 'site': site()})


def post_settings(h, login):
    b, s = h.body_json(), settings()
    if b.get('mode') in ('off', 'warn', 'block'):
        s['mode'] = b['mode']
    if b.get('where') in ('production', 'all'):
        s['where'] = b['where']
    for k in ('ai', 'accept'):
        if k in b:
            s[k] = bool(b[k])
    if s['mode'] != 'off' and not ready():
        raise ValueError('Say who the site is for and what it is for first, and save')
    if s['mode'] == 'block' and s['ai']:
        from . import ai
        if not ai.configured():
            raise ValueError('Claude reads the pages for this check. Add a Claude key in Settings › Advanced first, or check the exact rules only.')
    CTX.store.put('guidelines/settings', s, note={'off': 'Check before publishing switched off', 'warn': 'Check before publishing: show what it finds',
                                                  'block': 'Check before publishing: hold until it passes'}[s['mode']])
    h.json({'ok': True, 'settings': s})


def get_limits(h, login):
    h.json({**limits.get(), 'canManage': CTX.can(login, 'guidelines.manage')})


def post_limits(h, login):
    limits.save(h.body_json())
    h.json({'ok': True, **limits.get()})


def get_voice(h, login):
    h.json({**voice.get(CTX.store), 'start': voice.start(), 'for': voice.FOR, 'types': [[t, n] for t, n, _ in voice.TYPES], 'canManage': CTX.can(login, 'guidelines.manage')})


def post_voice(h, login):
    voice.save(CTX.store, h.body_json(), login, CTX.stamp())
    h.json({'ok': True, **voice.get(CTX.store)})


def _page_key(b, login, change=False):
    from . import blog
    coll, iid = str(b.get('coll') or ''), str(b.get('id') or '')
    if coll in blog.COLLS and iid:
        it = blog.get_item(coll, iid)
        if change and not (CTX.can(login, 'blog.publish') or CTX.can(login, 'blog.write') and it.get('createdBy') == login):
            raise ValueError('You can change your own drafts only. Ask an editor.')
        return f'{coll}/{iid}'
    rel = rel_of(b.get('path'))
    if not rel:
        raise ValueError('No such page')
    key = key_of(rel)
    if change and not CTX.can(login, 'blog.publish' if key != rel else 'pages.edit'):
        raise ValueError('Your role does not allow changing this page')
    return key


def get_page(h, login):
    g, key = site(), _page_key(h.query(), login)
    o = own().get(key) or {}
    v = voice.get(CTX.store)
    h.json({'audience': o.get('audience', ''), 'purpose': o.get('purpose', ''), 'site': {'audience': g['audience'], 'purpose': g['purpose']},
            'type': o.get('type', ''), 'guess': voice.NAMES[type_of(key, mine={})], 'types': [[t, n] for t, n, _ in voice.TYPES] if v['on'] else []})


def post_page(h, login):
    b = h.body_json()
    key = _page_key(b, login, change=True)
    v = {k: _text(b.get(k), 1500) for k in ('audience', 'purpose')}
    with _lock:
        o = own()
        kind = b['type'] if 'type' in b else (o.pop(key, None) or {}).get('type')       # who only sets the audience keeps the type
        if kind and kind not in voice.NAMES:
            raise ValueError('There is no such type of page')
        o.pop(key, None)
        if kind:
            v['type'] = kind
        if any(v.values()):
            o[key] = v
        CTX.store.put('guidelines/pages', o, note=f'Audience and purpose of {key if "/" in key and key.split("/")[0] in ("posts", "resources", "glossary") else CTX.page_url(key)}')
    h.json({'ok': True, **v})


def post_check(h, login):
    """Checks what a publish would send (env, with paths or from for moving on), one page (path) or every page (all). Answers with a job."""
    b, s = h.body_json(), settings()
    if not b.get('env') and not CTX.can(login, 'ai.use'):
        raise ValueError('Your role cannot run this check')
    if b.get('env') and s['mode'] == 'off':
        return h.json({'skip': True})
    if not ready():
        raise ValueError('Say who the site is for and what it is for first, under Guidelines')
    env = str(b.get('env') or '')
    if env:
        if env not in CTX.env_ids():
            raise ValueError('Unknown environment')
        if not applies(env, s):
            return h.json({'skip': True})
        if not (CTX.can(login, 'publish') or CTX.can(login, 'promote')):
            raise ValueError('Your role cannot publish the site')
        paths = [str(x) for x in b.get('paths') or []][:500]
        if b.get('coll'):
            from . import blog
            paths = blog.paths_for([b['coll']], env) or ['-']          # nothing of it changed: not everything instead
        files = with_titles(env, CTX.going_out(env, only=paths or None, source=b['from'] if b.get('from') in CTX.env_ids() else None))
        if b.get('coll') and b.get('id'):
            it = blog.get_item(b['coll'], b['id'])
            if it['status'] != 'published':                             # it is published on the way out
                files[page_of(b['coll'], it)] = {'text': blog.page_text(b['coll'], it), 'made': True}
        if not files:
            return h.json({'skip': True})
    elif b.get('path'):
        rel = rel_of(b['path'])
        if not rel:
            raise ValueError('No such page')
        files = {rel: CTX.draft_text(rel)}
    elif b.get('all'):
        files = {CTX.rel_of(p): {'text': CTX.read(p)} for p in CTX.pages()}
        files.update({rel: {'text': t, 'made': True} for rel, t in CTX.feature_pages().items() if rel.endswith(('.html', '.htm')) and isinstance(t, str)})
    else:
        raise ValueError('Say what to check')

    def work(job):
        job.step('Reading what is there', 0, 0)
        r = review(files, progress=lambda n, total: job.step('Checking', n, total))
        return {**r, 'holds': len(holding(r)), 'mode': s['mode'], 'canAccept': s['accept'] and CTX.can(login, 'guidelines.manage')}
    h.json({'job': CTX.jobs.start('Checking the guidelines', work, login).id})


def post_accept(h, login):
    b = h.body_json()
    if not settings()['accept']:
        raise ValueError('Accepting findings is switched off in the guidelines')
    fid = str(b.get('id') or '')
    with _lock:
        ok = CTX.store.get('guidelines/accepted', {}) or {}
        if b.get('remove'):
            gone = ok.pop(fid, None)
            if gone:
                CTX.store.put('guidelines/accepted', ok, note=f'No longer accepted: {gone.get("problem", "")}'[:200])
            return h.json({'ok': True})
        reason = _text(b.get('reason'), 500)
        if not reason:
            raise ValueError('Say why it is fine')
        if not (len(fid) == 20 and fid.isalnum()):
            raise ValueError('No such finding')
        ok[fid] = {**{k: check.squash(b.get(k))[:400] for k in ('key', 'where', 'topic', 'quote', 'problem')}, 'reason': reason, 'by': login, 'time': CTX.stamp()}
        CTX.store.put('guidelines/accepted', ok, note=f'Accepted on {ok[fid]["where"]}: {ok[fid]["problem"]} Reason: {reason}'[:300])
    h.json({'ok': True})


DRAFT = """Write draft guidelines for this website from what is on it now, for its owner to correct. Describe what the site does, not what would be ideal. Short, concrete rules a writer can follow and a checker can test, one per line starting with "- ". Audience and purpose are one or two plain sentences each.
Leave a field empty when the pages do not show it. Never invent legal text: under disclosures list only statements the pages already make (affiliate notes, AI use, risk notes, copyright) and where they stand.
- voice: how it addresses people, tone, sentence length, words it uses for itself and its customers.
- content: what pages cover and leave out, how claims and numbers are backed, headings, calls to action.
- design: colours, fonts, pictures and buttons, by the names of the classes and CSS variables in use.
- layout: how pages are built up, in order, and what each page has."""


def post_draft(h, login):
    from . import ai, _ai_skills
    if not ai.configured():
        raise ValueError('Add a Claude key in Settings › Advanced first')
    limited = ai.allow(login)
    if limited:
        raise ValueError(limited)
    pages = sorted(CTX.pages(), key=lambda p: (CTX.rel_of(p) != 'index.html', len(CTX.rel_of(p))))[:8]
    if not pages:
        raise ValueError('There are no pages to read yet')
    body = '\n\n'.join(f'<page address="{CTX.page_url(CTX.rel_of(p))}">\n{check.read(CTX.read(p))["main"][:9000]}\n</page>' for p in pages)
    css = next((CTX.read(f)[:8000] for f in CTX.walk(CTX.SITE, {'.css'})), '')
    keys = list(TEXTS)
    schema = {'type': 'object', 'additionalProperties': False, 'required': keys, 'properties': {k: {'type': 'string'} for k in keys}}

    def work(job):
        import json
        job.step('Claude is reading your pages')
        raw = _ai_skills.run(f'{body}\n\n<stylesheet>\n{css}\n</stylesheet>\n\n<task>\n{DRAFT}\n</task>\n\nAnswer with one JSON object with the keys {", ".join(keys)}.',
                             task='guidelines', effort='medium', max_tokens=8000, schema=schema)
        d = json.loads(ai.unfence(raw, 'json'))
        return {k: _text(d.get(k), n) for k, n in TEXTS.items()}
    h.json({'job': CTX.jobs.start('Drafting guidelines', work, login).id})


ROUTES = {
    ('GET', 'guidelines'): ('site.view', get_all),
    ('POST', 'guidelines'): ('guidelines.manage', post_all),
    ('POST', 'guidelines/settings'): ('guidelines.manage', post_settings),
    ('GET', 'guidelines/limits'): ('site.view', get_limits),
    ('POST', 'guidelines/limits'): ('guidelines.manage', post_limits),
    ('GET', 'guidelines/voice'): ('site.view', get_voice),
    ('POST', 'guidelines/voice'): ('guidelines.manage', post_voice),
    ('GET', 'guidelines/page'): ('site.view', get_page),
    ('POST', 'guidelines/page'): ('site.view', post_page),
    ('POST', 'guidelines/check'): ('site.view', post_check),
    ('POST', 'guidelines/accept'): ('guidelines.manage', post_accept),
    ('POST', 'guidelines/draft'): ('guidelines.manage', post_draft),
}
