"""FAQ sets: questions and answers written once, shown on any page in one of several designs.

On a page an FAQ is <section data-cms-faq="pricing" data-design="accordion">…</section>; every build draws it again
from the set, and pages with FAQs get FAQPage structured data built from exactly what they show.
"""
import json
import re
import threading

from features import _formkit as kit
from features import _themekit as tk
from features._formkit import esc

PERMS = {'faq.manage': 'Write FAQs'}
ROLE_PERMS = {'editor': {'faq.manage'}, 'designer': {'faq.manage'}, 'author': {'faq.manage'}}

DESIGNS = [
    ('accordion', 'Accordion', 'Questions that open one by one. No script needed.'),
    ('two-column', 'Two columns', 'An accordion in two columns for long lists.'),
    ('cards', 'Cards', 'Every answer visible, on cards in a grid.'),
    ('tabs', 'Tabs by group', 'A tab per group of questions.'),
    ('side', 'Side list', 'Questions on the left, the chosen answer on the right.'),
    ('plain', 'Plain list', 'Question headings with their answers below.'),
]
DESIGN_IDS = [d[0] for d in DESIGNS]
_lock = threading.RLock()


def ctx():
    return kit.ctx()


def all_sets():
    """Every FAQ set, from the store ('faq/<id>')."""
    out = {}
    for k in ctx().store.keys('faq/'):
        fs = ctx().store.get(k)
        if fs:
            out[fs['id']] = fs
    return out


def put_set(fs):
    ctx().store.put(f'faq/{fs["id"]}', fs)


SAMPLE = [
    {'q': 'How long does setup take?', 'a': '<p>Most teams are working in it the same day. Import your data, invite your team, and you are ready.</p>', 'group': 'Getting started'},
    {'q': 'Can I try it before I pay?', 'a': '<p>Yes. Every plan starts with a free 14-day trial, no card needed.</p>', 'group': 'Pricing'},
    {'q': 'Can I cancel at any time?', 'a': '<p>Yes. Cancel from your account settings; you keep access until the end of the period you paid for.</p>', 'group': 'Pricing'},
    {'q': 'Where is my data stored?', 'a': '<p>In the EU, encrypted at rest and in transit. You can export or delete it whenever you like.</p>', 'group': 'Security'},
]


def clean_set(b, sid):
    items, seen = [], set()
    for it in (b.get('items') or [])[:200]:
        q = re.sub(r'\s+', ' ', str(it.get('q') or '')).strip()[:300]
        a = kit.clean_html(it.get('a') or '', 8000)
        if not q:
            continue
        if not kit.text_of(a):
            raise ValueError(f'"{q[:60]}" has no answer')
        iid = kit.new_id(it.get('id') or q, seen)
        seen.add(iid)
        items.append({'id': iid, 'q': q, 'a': a, 'group': str(it.get('group') or '').strip()[:60]})
    return {'id': sid, 'name': str(b.get('name') or 'FAQ').strip()[:80], 'title': str(b.get('title') or '').strip()[:160],
            'intro': str(b.get('intro') or '').strip()[:500], 'design': b.get('design') if b.get('design') in DESIGN_IDS else 'accordion',
            'openFirst': bool(b.get('openFirst')), 'items': items}


# ================================================================ drawing

def render(fs, design=None, n=1, env='preview'):
    k = tk.get(ctx(), env)
    design = design if design in DESIGN_IDS else fs.get('design', 'accordion')
    sid = fs['id']
    p = f'cmsq-{sid}' + (f'-{n}' if n > 1 else '')
    items = fs.get('items') or []
    head = ''
    if fs.get('title') or fs.get('intro'):
        head = '<div class="cmsq__head">' + (f'<h2 class="{tk.join("cmsq__title", tk.heading(k, "h2"))}">{esc(fs["title"])}</h2>' if fs.get('title') else '') + \
               (f'<p class="cmsq__intro">{esc(fs["intro"])}</p>' if fs.get('intro') else '') + '</div>'

    def details(it, i):
        op = ' open' if fs.get('openFirst') and i == 0 else ''
        return (f'<details class="cmsq__item" id="{p}-{it["id"]}"{op}><summary class="cmsq__q">{esc(it["q"])}</summary>'
                f'<div class="cmsq__a">{it["a"]}</div></details>')

    if not items:
        body = '<p class="cmsq__empty">No questions yet.</p>'
    elif design in ('accordion', 'two-column'):
        body = f'<div class="cmsq__list">{"".join(details(it, i) for i, it in enumerate(items))}</div>'
    elif design == 'cards':
        body = '<div class="cmsq__grid">' + ''.join(
            f'<article class="cmsq__card" id="{p}-{it["id"]}"><h3 class="cmsq__q">{esc(it["q"])}</h3><div class="cmsq__a">{it["a"]}</div></article>'
            for it in items) + '</div>'
    elif design == 'plain':
        body = '<div class="cmsq__plain">' + ''.join(
            f'<div class="cmsq__row" id="{p}-{it["id"]}"><h3 class="cmsq__q">{esc(it["q"])}</h3><div class="cmsq__a">{it["a"]}</div></div>'
            for it in items) + '</div>'
    elif design == 'tabs':
        groups = {}
        for it in items:
            groups.setdefault(it.get('group') or 'General', []).append(it)
        off = ' tabindex="-1"'
        tabs = ''.join(f'<button type="button" class="cmsq__tab" role="tab" id="{p}-t{i}" aria-controls="{p}-g{i}" aria-selected="{"true" if i == 0 else "false"}"'
                       f'{"" if i == 0 else off}>{esc(g)}</button>' for i, g in enumerate(groups))
        panels = ''.join(f'<section class="cmsq__panel" id="{p}-g{i}" aria-labelledby="{p}-t{i}"><h3 class="cmsq__group">{esc(g)}</h3>'
                         f'<div class="cmsq__list">{"".join(details(it, j) for j, it in enumerate(its))}</div></section>'
                         for i, (g, its) in enumerate(groups.items()))
        body = f'<div class="cmsq__tabs" role="tablist" aria-label="{esc(fs.get("title") or "Questions")}" hidden>{tabs}</div>{panels}'
    else:   # side
        cur = ' aria-current="true"'
        nav = ''.join(f'<li><a class="cmsq__link" href="#{p}-{it["id"]}"{cur if i == 0 else ""}>{esc(it["q"])}</a></li>'
                      for i, it in enumerate(items))
        answers = ''.join(f'<article class="cmsq__answer" id="{p}-{it["id"]}"><h3 class="cmsq__q">{esc(it["q"])}</h3><div class="cmsq__a">{it["a"]}</div></article>'
                          for it in items)
        body = f'<div class="cmsq__side"><ol class="cmsq__nav">{nav}</ol><div class="cmsq__answers">{answers}</div></div>'
    return (f'<section class="cmsq cmsq--{design}" data-cms-faq="{esc(sid)}" data-design="{design}" id="{p}">'
            f'<div class="cmsq__wrap">{head}{body}</div></section>')


def css():
    return kit.min_css(kit.asset('faq.css'))


def client_css():
    return tk.get(ctx())['bridge'] + css()


def schema(sets_on_page):
    seen, entities = set(), []
    for fs in sets_on_page:
        for it in fs.get('items') or []:
            if it['q'] in seen:
                continue
            seen.add(it['q'])
            entities.append({'@type': 'Question', 'name': it['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': it['a']}})
    if not entities:
        return ''
    return f'<script type="application/ld+json" data-cms-faq-schema>{kit.json_script({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": entities})}</script>'


def transform_html(text, rel, env, c):
    if not kit.is_page(rel, text) or 'data-cms-faq' not in text:
        return text
    sets = all_sets()
    counts, used, designs = {}, [], set()

    def draw(a):
        fs = sets.get(a.get('data-cms-faq', ''))
        if not fs:
            return '<!-- an FAQ that no longer exists was here -->'
        counts[fs['id']] = counts.get(fs['id'], 0) + 1
        if counts[fs['id']] == 1:
            used.append(fs)
        d = a.get('data-design') if a.get('data-design') in DESIGN_IDS else fs.get('design')
        designs.add(d)
        return render(fs, d, counts[fs['id']], env)

    text, _ = kit.replace_blocks(text, 'data-cms-faq', draw)
    if not used:
        return text
    text = tk.add_styles(text, tk.get(ctx(), env), f'<style data-cms-faq>{css()}</style>')
    head = ''
    if designs & {'tabs', 'side'}:
        head += '<script src="/_cms/faq.js" defer></script>'
    if not re.search(r'["\']@type["\']\s*:\s*["\']FAQPage', text):
        head += schema(used)
    return kit.add_to_head(text, head)


def pages(c):
    return {'_cms/faq.js': kit.min_js(kit.asset('faq.js'))}


# ================================================================ admin API

def used_on():
    out, c = {}, ctx()
    for p in c.walk(c.SITE, c.PAGE_EXT):
        for sid in set(re.findall(r'data-cms-faq="([^"]+)"', c.read(p))):
            out.setdefault(sid, []).append(c.rel_of(p))
    return out


def api_list(h, login):
    h.json({'sets': sorted(all_sets().values(), key=lambda s: s['name'].lower()),
            'designs': [{'id': i, 'name': n, 'description': d} for i, n, d in DESIGNS], 'usedOn': used_on(), 'theme': tk.to_client(tk.get(ctx()))})


def api_new(h, login):
    b = h.body_json()
    with _lock:
        sets = all_sets()
        name = str(b.get('name') or 'FAQ').strip()[:80] or 'FAQ'
        sid = kit.new_id(name, set(sets))
        fs = clean_set({'name': name, 'title': 'Frequently asked questions', 'items': SAMPLE if b.get('sample', True) else [],
                        'design': b.get('design') or 'accordion'}, sid)
        put_set(fs)
    h.json(fs)


def api_save(h, login):
    b = h.body_json()
    with _lock:
        sets = all_sets()
        sid = str(b.get('id') or '')
        if sid not in sets:
            raise ValueError('No such FAQ')
        fs = clean_set(b, sid)
        put_set(fs)
    h.json(fs)


def api_delete(h, login):
    sid = str(h.body_json().get('id', ''))
    with _lock:
        sets = all_sets()
        if sid not in sets:
            raise ValueError('No such FAQ')
        used = used_on().get(sid)
        if used:
            shown = ['/' + re.sub(r'(^|/)index[.]html?$|[.]html?$', '', u).strip('/') for u in used[:3]]   # addresses, never file names
            raise ValueError(f'The FAQ is on {", ".join(shown)}. Take it off those pages first.')
        ctx().store.delete(f'faq/{sid}')
    h.json({'ok': True})


def api_render(h, login):
    q = h.query()
    fs = all_sets().get(q.get('id', ''))
    if not fs:
        return h.fail('No such FAQ', 404)
    h.json({'html': render(fs, q.get('design')), 'css': client_css(), 'schema': schema([fs])})


def api_preview(h, login):
    b = h.body_json()
    fs = clean_set(b, str(b.get('id') or 'preview'))
    h.json({'html': render(fs, b.get('design')), 'css': client_css(), 'schema': json.loads(schema([fs]).split('>', 1)[1].rsplit('<', 1)[0]) if fs['items'] else None})


ROUTES = {
    ('GET', 'faq'): ('site.view', api_list),
    ('POST', 'faq/new'): ('faq.manage', api_new),
    ('POST', 'faq/save'): ('faq.manage', api_save),
    ('POST', 'faq/delete'): ('faq.manage', api_delete),
    ('GET', 'faq/render'): ('site.view', api_render),
    ('POST', 'faq/preview'): ('site.view', api_preview),
}


def on_start(c):
    kit.CTX['ctx'] = c
