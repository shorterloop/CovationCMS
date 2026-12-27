"""Facts: named values such as a price, kept once and shown in the words of any page.

A page of the drafts holds the value itself, marked with the fact it comes from:

    <p>From <span data-cms-fact="plan-price">$500</span> a month</p>

Changing a fact writes the new value into every page of the drafts that shows it, as changing a shared part does. So those
pages count as changed, they go out with the next publish, and an environment keeps the value it was published with until
then. Every save of a page (draft_page) puts the current values in, so an old version or an editor left open never brings an
old one back. The marks are taken out of what visitors get.

A fact can follow a source (features/_fact_sources.py): a price in Stripe or a cell of a spreadsheet, looked at every quarter
of an hour. publish_values() puts only the value on an environment, in the pages it already has, and leaves the rest of the
drafts where it is. A fact with 'auto' does that by itself when its source changes, unless the change looks like a mistake.
"""
import re
import sys
import threading
import time
import traceback

from features import _fact_sources as sources
from features import _formkit as kit
from features._formkit import esc

ATTR = 'data-cms-fact'
PREFIX = 'facts/'
PERMS = {'facts.manage': 'Add, change and delete facts, which changes the pages that show them'}
ROLE_PERMS = {'editor': {'facts.manage'}, 'designer': {'facts.manage'}}
MAX_NAME, MAX_VALUE, MAX_NOTE, MAX_FACTS, MAX_WAS = 80, 200, 300, 500, 5
INLINE = {'span', 'strong', 'b', 'em', 'i', 'u', 's', 'small', 'mark', 'sup', 'sub', 'a', 'br', 'wbr'}
_lock = threading.RLock()
CHECKS = 'fact-checks'                  # {id: {'time', 'error', 'fails', 'held'}}: how reading its source went. Not in Activity.
EVERY = 15 * 60


def ctx():
    return kit.ctx()


def everything():
    """{id: fact}, from the store ('facts/<id>')."""
    out = {}
    for k in ctx().store.keys(PREFIX):
        f = ctx().store.get(k)
        if f:
            out[f['id']] = f
    return out


def line(v, n):
    return re.sub(r'\s+', ' ', str(v if v is not None else '')).strip()[:n]


# ================================================================ in a page

def places(text):
    """[(start, end, id, attributes, end of the opening tag, start of the closing tag)] of every mark that can be written
    to. One with more in it than a few words is left alone: a tag never closed would reach far into the page."""
    out = []
    if ATTR not in text:
        return out
    for start, end, a in kit.find_blocks(text, ATTR):
        opening = re.match(r'<[a-zA-Z][\w-]*(?:[^>"\']|"[^"]*"|\'[^\']*\')*>', text[start:end])
        closing = re.search(r'</[a-zA-Z][\w-]*\s*>$', text[start:end])
        if not opening or not closing or closing.start() < opening.end():
            continue
        inner = text[start + opening.end():start + closing.start()]
        if any(t.lower() not in INLINE for t in re.findall(r'</?([a-zA-Z][\w-]*)', inner)) or '<!--' in inner:
            continue
        out.append((start, end, a.get(ATTR, ''), a, start + opening.end(), start + closing.start()))
    return out


def with_value(inner, value):
    """The words between the tags, saying value. Bold or a colour around all of them stays."""
    if kit.text_of(inner) == value:
        return inner
    words = [m for m in re.finditer(r'[^<>]+(?=<|$)', re.sub(r'<[^>]*>', lambda m: '<' + '>' * (len(m[0]) - 1), inner)) if m[0].strip()]
    if len(words) == 1:
        return inner[:words[0].start()] + esc(value) + inner[words[0].end():]
    return esc(value)


def fill(text, facts=None):
    """The page with the current value in every mark. One of a fact that is gone keeps its words."""
    found = places(text)
    if not found:
        return text
    facts = everything() if facts is None else facts
    for _, _, fid, _, a, b in reversed(found):
        if fid in facts:
            text = text[:a] + with_value(text[a:b], facts[fid]['value']) + text[b:]
    return text


def unmark(text, only=None):
    """The words without the marks: what visitors get, and what is left of a deleted fact (only: its id)."""
    for start, end, fid, attrs, a, b in reversed(places(text)):
        if only is not None and fid != only:
            continue
        if len(attrs) == 1 and text[start:start + 5].lower() == '<span':
            text = text[:start] + text[a:b] + text[end:]
        else:
            tag = re.sub(r'\s+' + ATTR + r'\s*=\s*("[^"]*"|\'[^\']*\')', '', text[start:a], count=1)
            text = text[:start] + tag + text[a:]
    return text


def draft_page(text, c):
    return fill(text)


def transform_html(text, rel, env, c):
    # the value stays as it is in this copy of the page: an environment shows what was published to it
    return unmark(text) if ATTR in text and kit.is_page(rel, text) else text


def rewrite(change, user, note):
    """change(text) for every page of the drafts. Returns the pages it changed."""
    c, out = ctx(), []
    with c.lock:
        for p in c.pages():
            old = c.read(p)
            if ATTR not in old:
                continue
            new = change(old)
            if new != old:
                c.write_text(p, new, user, note)
                out.append(c.rel_of(p))
    return out


def on_undo(entry, user, c):
    """A change to a fact was undone in Activity: the pages follow."""
    target = str(entry.get('target') or '')
    if target.startswith('doc:' + PREFIX):
        fid = target[len('doc:' + PREFIX):]
        gone = fid not in everything()                 # what was undone is that it was added
        rewrite((lambda text: unmark(text, fid)) if gone else fill, user, 'fact changed back')


# ================================================================ where they are

def address(rel):
    return '/' + re.sub(r'(^|/)index[.]html?$|[.]html?$', '', rel).strip('/')


def typed(value):
    """Finds value where it is typed as words of its own: $500, but not in $500,000 or $5000."""
    if len(value) < 3:                                 # "5" is everywhere and says nothing
        return None
    return re.compile(r'(?<![\w$€£.,])' + r'\s+'.join(re.escape(w) for w in value.split()) + r'(?![\w%]|[.,]\d)')


def where(facts):
    """{id: {'on': pages that show it, 'typed': pages whose words say the same value by hand,
    'hidden': pages that say it where a fact can't be put: the title, search and share texts, structured data, scripts,
    'old': pages that still say, in either way, a value it had before}}"""
    c = ctx()
    out = {i: {'on': [], 'typed': [], 'hidden': [], 'old': []} for i in facts}
    look = {i: typed(f['value']) for i, f in facts.items()}
    before = {i: [p for p in map(typed, f.get('was') or []) if p] for i, f in facts.items()}
    for p in c.pages():
        text, rel = c.read(p), c.rel_of(p)
        page = {'path': rel, 'address': address(rel)}
        here = places(text)
        for i in {x[2] for x in here} & set(out):
            out[i]['on'].append(page)
        for start, end, *_ in reversed(here):
            text = text[:start] + ' ' + text[end:]
        text = re.sub(r'<!--.*?-->', ' ', text, flags=re.S)
        body = re.sub(r'<head\b.*?</head\b[^>]*>|<(script|style|template)\b.*?</\1\b[^>]*>', ' ', text, flags=re.S | re.I)
        rest = ' '.join(m[0] for m in re.finditer(r'<title\b.*?</title\b[^>]*>|<meta\b[^>]*>|<script\b.*?</script\b[^>]*>', text, re.S | re.I))
        said, unseen = kit.text_of(body), kit.htmllib.unescape(rest)
        for i, pat in look.items():
            if pat and pat.search(said):
                out[i]['typed'].append(page)
            if pat and pat.search(unseen):
                out[i]['hidden'].append(page)
            if any(p.search(said) or p.search(unseen) for p in before[i]):
                out[i]['old'].append(page)
    return out


# ================================================================ changing them

def clean(b, old=None):
    name, value = line(b.get('name', (old or {}).get('name')), MAX_NAME), line(b.get('value', (old or {}).get('value')), MAX_VALUE)
    if not name:
        raise ValueError('Give the fact a name, such as Plan price')
    if not value:
        raise ValueError('Give the fact a value, such as $500')
    out = {'name': name, 'value': value, 'note': line(b.get('note', (old or {}).get('note')), MAX_NOTE)}
    if (old or {}).get('source'):
        out['source'] = old['source']
    return out


def save(b, user, source=None):
    """A new fact, or with an id a change to one. Returns (fact, the pages that changed). source: the one b['value'] was
    just read from; False to stop following one."""
    with ctx().lock, _lock:
        have = everything()
        fid = str(b.get('id') or '')
        old = have.get(fid)
        if fid and not old:
            raise ValueError('No such fact')
        new = clean(b, old)
        if source is False:
            new.pop('source', None)
        elif source:
            new['source'] = source
        elif new.get('source') and new['value'] != old['value']:
            raise ValueError(f'{old["name"]} follows {source_name(new["source"])}. Change it there, or stop following it first.')
        same = next((f for f in have.values() if f['name'].lower() == new['name'].lower() and f['id'] != fid), None)
        if same:
            raise ValueError(f'There is already a fact called {same["name"]}')
        if not old and len(have) >= MAX_FACTS:
            raise ValueError(f'A site can have up to {MAX_FACTS} facts')
        fact = {'id': fid or kit.new_id(new['name'], set(have)), **new}
        was = (old or {}).get('was') or []
        if old and old['value'] != fact['value']:
            was = [old['value'], *was]
        was = [v for v in dict.fromkeys(was) if v != fact['value']][:MAX_WAS]
        if was:
            fact['was'] = was                          # to find the pages where one of them was typed by hand
        if fact == old:
            return fact, []
        ctx().store.put(PREFIX + fact['id'], fact)
        facts = {**have, fact['id']: fact}
        return fact, rewrite(lambda t: fill(t, facts), user, f'fact {fact["name"]}') if old and old['value'] != fact['value'] else []


# ================================================================ sources

def source_name(s):
    return 'Stripe' if s['kind'] == 'stripe' else 'a spreadsheet'


def key():
    return ctx().store.secret(sources.SECRET) or ''


def checks():
    return ctx().store.get(CHECKS, {}) or {}


def note_check(fid, **kw):
    with _lock:
        d = checks()
        d[fid] = {**(d.get(fid) or {}), **kw}
        ctx().store.put(CHECKS, d)
        return d[fid]


def number(v):
    m = re.search(r'\d[\d,]*(?:\.\d+)?', v)
    return float(m[0].replace(',', '')) if m else None


def odd(old, new):
    """Why a change waits for a person even though its fact publishes by itself, or ''."""
    a, b = number(old), number(new)
    if (a is None) != (b is None):
        return f'“{new}” is not the same kind of value as “{old}”'
    if a is not None and (not b or not a or not 0.5 <= b / a <= 2):
        return f'{old} to {new} is a big change'
    return ''


def tell(title, body):
    try:
        from features import health
        health.notify('fact_changed', title, body, link='/admin/facts')
    except Exception:
        sys.stderr.write(f'facts notice:\n{traceback.format_exc()}\n')


def check(ids=None, user='scheduler', fresh=True):
    """Read the sources, and change the facts that no longer say the same. Returns [{'id', 'name', 'value', 'was', 'pages', 'error', 'published'}]"""
    out = []
    for fid, f in everything().items():
        s = f.get('source')
        if not s or ids is not None and fid not in ids:
            continue
        r = {'id': fid, 'name': f['name'], 'value': f['value']}
        out.append(r)
        try:
            value = line(sources.read(s, key(), fresh), MAX_VALUE)
            fresh = fresh and s['kind'] != 'stripe'            # one look at Stripe is enough for all of them
            if not value:
                raise sources.SourceError('The source is empty')
        except Exception as e:
            if not isinstance(e, sources.SourceError):
                sys.stderr.write(f'fact source:\n{traceback.format_exc()}\n')
            r['error'] = str(e) if isinstance(e, sources.SourceError) else f'{source_name(s).capitalize()} could not be read'
            n = note_check(fid, time=time.time(), error=r['error'][:500], fails=(checks().get(fid) or {}).get('fails', 0) + 1)
            if n['fails'] == 4:                                # an hour: not a hiccup any more
                tell(f'{f["name"]} can no longer be read', f'It stays {f["value"]}. {r["error"]}')
            continue
        note_check(fid, time=time.time(), error='', fails=0)
        if value == f['value']:
            continue
        with ctx().lock, _lock:
            now = everything().get(fid)
            if not now or now.get('source') != s or now['value'] != f['value']:
                continue                                       # someone changed it while the source was being read
            _, pages = save({'id': fid, 'value': value}, user, source=s)
        r.update(value=value, was=f['value'], pages=pages)
        held = odd(f['value'], value) if s.get('auto') else ''
        if s.get('auto') and not held:
            try:
                r['published'] = [e['env'] for e in publish_values([fid], user)]
            except Exception as e:
                held = str(e)[:400] or 'It could not be published'
        note_check(fid, held=held)
        r['held'] = held
        tell(f'{f["name"]} is now {value}', f'It was {f["value"]}. ' + (f'Published to {", ".join(env_name(e) for e in r["published"])}.' if r.get('published') else
             f'It did not publish by itself: {held}.' if held else 'Publish it from Facts when you are ready.' if pages else 'No page shows it.'))
    return out


def watch():
    while True:
        try:
            if ctx().READY.is_set() and any(f.get('source') for f in everything().values()):
                check()
        except Exception:
            sys.stderr.write(f'facts:\n{traceback.format_exc()}\n')
        time.sleep(EVERY)


# ================================================================ publishing only the value

def env_name(env):
    return next((e.get('name') or e['id'] for e in ctx().envs() if e['id'] == env), env)


def may_publish(login, env):
    return ctx().can(login, 'publish') and (env == ctx().first_env() or ctx().can(login, 'publish.any'))


def publish_values(ids, user, envs=None):
    """Put the values of these facts on the environments (all of them), in the pages there that show them. Returns the log entries."""
    facts = {i: f for i, f in everything().items() if i in ids}
    names = ', '.join(f'{f["name"]} {f["value"]}' for f in facts.values())
    out = []
    for env in envs or ctx().env_ids():
        e = ctx().publish_edits(user, f'Only the value: {names}'[:200], env, lambda t: fill(t, facts))
        if e:
            out.append(e)
    for i in facts:
        if (checks().get(i) or {}).get('held'):
            note_check(i, held='')
    return out


def on_envs(facts):
    """{id: [{'env', 'name', 'behind': pages there that show another value, 'missing': pages that show the fact in the drafts only}]}"""
    c, out = ctx(), {i: [] for i in facts}
    drafts = {}
    for p in c.pages():
        for x in places(c.read(p)):
            drafts.setdefault(x[2], set()).add(c.rel_of(p))
    for env in c.env_ids():
        root, behind, there = c.env_src(env), {i: set() for i in facts}, {i: set() for i in facts}
        if not root.exists():
            continue
        for p in c.walk(root, c.PAGE_EXT):
            text = c.read(p)
            for _, _, fid, _, a, b in places(text):
                if fid in facts:
                    there[fid].add(c.rel_of(p, root))
                    if with_value(text[a:b], facts[fid]['value']) != text[a:b]:
                        behind[fid].add(c.rel_of(p, root))
        for i in facts:
            row = {k: [{'path': r, 'address': address(r)} for r in sorted(v)] for k, v in (('behind', behind[i]), ('missing', drafts.get(i, set()) - there[i]))}
            out[i].append({'env': env, 'name': env_name(env), **row})
    return out


# ================================================================ the admin

def api_list(h, login):
    facts = everything()
    full = bool(h.query().get('where'))
    on, envs, seen = where(facts) if full else {}, on_envs(facts) if full else {}, checks()
    rows = [{**f, **on.get(f['id'], {}), **({'envs': envs[f['id']]} if full else {}), **({'check': seen.get(f['id']) or {}} if f.get('source') else {})}
            for f in sorted(facts.values(), key=lambda f: f['name'].lower())]
    k = key() if full else ''
    h.json({'facts': rows, **({'stripe': {'connected': bool(k), 'test': k.startswith('rk_test_')}, 'mayConnect': ctx().can(login, 'settings.manage'),
                               'mayPublish': [e for e in ctx().env_ids() if may_publish(login, e)]} if full else {})})


def api_sources(h, login):
    """What the box for a fact can offer."""
    out = {'stripe': bool(key()), 'prices': [], 'error': '', 'mayAuto': all(may_publish(login, e) for e in ctx().env_ids())}
    if key():
        try:
            groups = {}
            for p in sources.stripe_prices(key(), fresh=True):
                groups.setdefault(tuple(p[k] for k in sources.FOLLOWS), []).append(p)
            out['prices'] = sorted(({**{k: g[0][k] for k in sources.FOLLOWS}, 'price': g[0]['id'], 'now': ' or '.join(sorted({sources.words(p, p) for p in g})),
                                     'label': f'{g[0]["productName"]}, {sources.often(g[0])}'} for g in groups.values()), key=lambda p: p['label'].lower())
        except sources.SourceError as e:
            out['error'] = str(e)
    h.json(out)


def api_save(h, login):
    b, source = h.body_json(), None
    if 'source' in b:
        old = (everything().get(str(b.get('id') or '')) or {}).get('source')
        source = sources.clean(b['source'], key()) if b['source'] else False
        if (source or {}).get('auto') or (old or {}).get('auto'):
            if source != old and not all(may_publish(login, e) for e in ctx().env_ids()):
                raise ValueError('Only someone who may publish to every environment can change a fact that publishes by itself')
        if source:
            b['value'] = sources.read(source, key())
    fact, pages = save(b, login, source)
    if source:
        note_check(fact['id'], time=time.time(), error='', fails=0, held='')
    h.json({'fact': fact, 'pages': pages, 'old': where({fact['id']: fact})[fact['id']]['old'] if pages else []})


def api_stripe(h, login):
    """Connect Stripe with a key that can only read, or take the key away. Its facts then keep the value they have."""
    b = h.body_json()
    k = '' if b.get('remove') else str(b.get('key') or '').strip()
    if not b.get('remove'):
        problem = sources.key_problem(k)
        if problem:
            raise ValueError(problem)
        sources.stripe_prices(k, fresh=True)
    ctx().store.set_secret(sources.SECRET, k)
    h.json({'connected': bool(k)})


def api_check(h, login):
    i = h.body_json().get('id')
    h.json({'checked': check([str(i)] if i else None, login)})


def api_publish(h, login):
    b = h.body_json()
    ids = [str(i) for i in b.get('ids') or []]
    if not ids or any(i not in everything() for i in ids):
        raise ValueError('Choose the facts to publish')
    envs = [str(e) for e in b.get('envs') or []] or ctx().env_ids()
    for e in envs:
        if e not in ctx().env_ids():
            raise ValueError(f'There is no environment called {e}')
        if not may_publish(login, e):
            raise ValueError(f'Your role does not publish to {env_name(e)}')
    done = publish_values(ids, login, [e for e in ctx().env_ids() if e in envs])
    h.json({'published': [{'env': e['env'], 'name': env_name(e['env']), 'pages': e['pages']} for e in done]})


def api_delete(h, login):
    fid = str(h.body_json().get('id', ''))
    with ctx().lock, _lock:
        fact = everything().get(fid)
        if not fact:
            raise ValueError('No such fact')
        pages = rewrite(lambda t: unmark(t, fid), login, f'fact {fact["name"]} deleted')
        ctx().store.delete(PREFIX + fid)
        d = checks()
        if d.pop(fid, None):
            ctx().store.put(CHECKS, d)
    h.json({'ok': True, 'pages': pages})


ROUTES = {
    ('GET', 'facts'): ('site.view', api_list),
    ('POST', 'facts/save'): ('facts.manage', api_save),
    ('POST', 'facts/delete'): ('facts.manage', api_delete),
    ('GET', 'facts/sources'): ('facts.manage', api_sources),
    ('POST', 'facts/check'): ('facts.manage', api_check),
    ('POST', 'facts/publish'): ('publish', api_publish),
    ('POST', 'facts/stripe'): ('settings.manage', api_stripe),
}


def on_start(c):
    kit.CTX['ctx'] = c
    threading.Thread(target=watch, daemon=True, name='fact-sources').start()
