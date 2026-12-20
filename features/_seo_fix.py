"""Search & AI, Checks: the Fix button of each problem.

offer()    what the button does for one problem: 'auto' (done at once), 'ai' (Claude writes the words), 'link' and 'orphan' (a
           question first), 'picture' (made lighter in the browser), or nothing when only a person can do it
fix()      does it, then looks at the page again: a problem that is still there is an error, never "done"
fix_all()  every problem that needs no question, page by page, in the background

Words for search (title, description) go to the page's Search & AI record, so the page itself does not change. Everything else is
an edit of the page's draft, with the version before it kept.
"""
import difflib
import hashlib
import html
import json
import re
import time

from . import _health_fix as F
from . import guidelines

TITLE = ('title-missing', 'title-short', 'title-long', 'title-dup')
DESC = ('desc-missing', 'desc-short', 'desc-long', 'desc-dup')
SEO_ONLY = TITLE + DESC + ('og', 'twitter', 'canonical', 'orphan')      # of no use on a page that search engines do not list
EDITS = ('h1-missing', 'h1-many', 'heading-skip', 'lang', 'jsonld-context', 'jsonld-invalid', 'og', 'twitter', 'canonical-other', 'noindex', 'img-size-attrs')
AUTO_LINK = .86                      # a broken link this close to a page that exists is put right by "Fix all" too


def S():
    from . import seo
    return seo


def key(rel, i):
    return hashlib.sha1(f'{rel}|{i["code"]}|{i["message"]}'.encode()).hexdigest()[:12]


def ai_ready(login=None):
    from . import ai
    return ai.configured() and (login is None or S().CTX.can(login, 'ai.use'))


class Limit(ValueError):
    """The account's AI limit is used up."""


def allow(login, wait=False):
    """Count one request to Claude against the account's limits. wait: in the background, wait for the next minute."""
    from . import ai
    for _try in range(30 if wait else 1):
        why = ai.allow(login)
        if not why:
            return
        if 'daily' in why or not wait:
            break
        time.sleep(6)
    raise Limit(why)


def offer(rel, i, made, ai_ok):
    """The button of one problem: {'kind', 'label'} or None."""
    code = i['code']
    if code in TITLE + DESC:
        return {'kind': 'ai', 'label': 'Fix with Claude'} if ai_ok else {'kind': 'fields', 'label': 'Write it'}
    if code == 'img-heavy' and i.get('target', '').lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.avif')):
        return {'kind': 'picture', 'label': 'Make it lighter'}
    if code == 'orphan':
        return {'kind': 'orphan', 'label': 'Fix'}
    if made:
        return None
    if code == 'link-broken':
        return {'kind': 'link', 'label': 'Fix'}
    if code == 'img-alt':
        return {'kind': 'ai', 'label': 'Describe it with Claude'} if ai_ok else None
    if code == 'noindex':
        return {'kind': 'auto', 'label': 'List it in search'}
    if code == 'jsonld-invalid' and not i.get('repairable'):
        return None
    return {'kind': 'auto', 'label': 'Fix'} if code in EDITS else None


# ================================================================ edits of the page

def lenient(raw):
    """Structured data with the usual slips put right (trailing commas, curly quotes round names, comments), or None."""
    t = re.sub(r'/\*.*?\*/', '', raw.strip().strip(';'), flags=re.S)
    for t in (re.sub(r',(\s*[}\]])', r'\1', t), re.sub(r',(\s*[}\]])', r'\1', re.sub('[\u201c\u201d]', '"', t))):
        try:
            return json.loads(t)
        except ValueError:
            continue
    return None


def edit_page(rel, text, i):
    """The page's source with one problem put right."""
    seo = S()
    code = i['code']
    d = F.C.Doc(text)
    name = {'h1-many': 'seo.h1-multiple', 'heading-skip': 'content.heading-skip', 'jsonld-context': 'seo.jsonld-schema', 'og': 'seo.social-tags',
            'twitter': 'seo.social-tags', 'canonical-other': 'seo.canonical-domain', 'img-size-attrs': 'performance.img-dimensions'}.get(code)
    if name:
        issue = {'key': code, 'check': name, 'page': seo.CTX.page_url(rel), 'title': i['message']}
        changes, note = F.propose(seo.CTX, issue, rel, text, seo.site_url(), seo.CTX.settings().get('siteName') or '', False)
        if not changes:
            raise ValueError(note or 'There is nothing here the CMS can change by itself. Open the page in the editor.')
        return F.apply_edits(text, [e for ch in changes for e in ch['edits']])
    if code == 'lang':
        lang = (seo.CTX.settings().get('language') or 'en').strip() or 'en'
        return re.sub(r'<html\b(?![^>]*\slang=)', f'<html lang="{html.escape(lang)}"', text, count=1, flags=re.I)
    if code == 'noindex':
        return re.sub(r'\s*<meta\b(?=[^>]*\bname\s*=\s*["\']robots["\'])[^>]*noindex[^>]*>', '', text, flags=re.I)
    if code == 'h1-missing':
        m = re.search(r'<main\b', text, re.I)            # a heading in a <header> of the page's own content counts
        h = next((h for h in d.headings if 'close' in h and (h['pos'] > m.start() if m else not h['chrome'])), None)
        if not h:
            raise ValueError('The page has no heading at all. Add one in the editor.')
        n = h['level']
        return F.apply_edits(text, [F.edit(text, h['pos'], h['pos'] + 3, '<h1'), F.edit(text, h['close'], h['close'] + 4, '</h1')]) if n else text
    if code == 'jsonld-invalid':
        for m in re.finditer(r'(<script\b[^>]*ld\+json[^>]*>)(.*?)(</script\s*>)', text, re.S | re.I):
            try:
                json.loads(m.group(2))
            except ValueError:
                data = lenient(m.group(2))
                if data is not None:
                    return text[:m.start(2)] + json.dumps(data, ensure_ascii=False).replace('</', '<\\/') + text[m.end(2):]
        raise ValueError('The structured data is too broken to put right by itself. Open the page in the editor.')
    raise ValueError('This one is done by hand.')


def describe_pictures(rel, text, login, wait=False):
    seo = S()
    d = F.C.Doc(text)
    issue = {'key': 'img-alt', 'check': 'ux.img-alt', 'page': seo.CTX.page_url(rel), 'title': ''}
    need = F.ai_needs(d, issue, text)
    if not need.get('alts'):
        return text
    name = seo.CTX.settings().get('siteName') or ''
    allow(login, wait)
    answer = F.ask_ai(d, issue['page'], name, need, 'optimize')
    changes, note = F.propose(seo.CTX, issue, rel, text, seo.site_url(), name, True, answer)
    if not changes:
        raise ValueError(note or 'Claude could not describe the picture. Open the page in the editor.')
    return F.apply_edits(text, [e for ch in changes for e in ch['edits']])


# ================================================================ words for search

def ask_words(rel, text, need, avoid, taken, login, meta, wait=False):
    """A title and/or description from Claude that passes the checks, or an error. Asked again once, told what was wrong.
    avoid: words another page has too, told to Claude; taken: all the other pages' titles and descriptions."""
    seo = S()
    from . import ai, _seo_optimize as OPT
    c = seo.conf()
    p = seo.Page(text)
    md = seo.visible_markdown(p)
    site = seo.CTX.settings().get('siteName') or ''
    brand, one = seo.SITE.brand_of(c), bool((c.get('titles') or {}).get('one'))
    want = []
    if 'title' in need:
        room = max(30, 60 - len(brand) - 3) if one else 60
        want.append(f'- title: the search result title, 25 to {room} characters, in the words people search for. '
                    + (f'Leave out the name "{brand}": it is added after it.' if one else f'End with " | {site}" when it fits in 60 characters.')
                    + (' Another page has the title "' + avoid['title'] + '": say what sets this page apart.' if avoid.get('title') else ''))
    if 'description' in need:
        want.append('- description: 115 to 155 characters: what the page offers and for whom, with one concrete detail from it.'
                    + (' Another page has the description "' + avoid['description'] + '": say what sets this page apart.' if avoid.get('description') else ''))
    schema = OPT._schema({k: OPT._S for k in need})
    wrong = ''
    for _try in range(2):
        allow(login, wait)
        prompt = (f'{OPT.RULES}\n\n<page_data>\n{OPT.page_data(p, md, seo.page_url(rel), site)[:7000]}\n</page_data>\n\n'
                  'Write for this one page, as one JSON object with exactly these keys:\n' + '\n'.join(want) + wrong)
        with guidelines.writing_for(rel):
            raw = ai.unfence(ai.call(prompt, effort='low', max_tokens=1200, meta=meta, task='optimize', schema=schema), 'json')
        try:
            data = json.loads(raw)
        except ValueError:
            data = {}
        out, bad = {}, []
        nums = OPT._numbers(md + ' ' + p.title + ' ' + (p.metas.get('description') or ''))
        for k in need:
            v = OPT._plain((data or {}).get(k), 200)
            full = seo.SITE.one_title(v, brand, '|', rel == 'index.html') if k == 'title' and one else v
            lo, hi = (25, 60) if k == 'title' else (70, 160)
            if not lo <= len(full) <= hi:
                bad.append(f'the {k} was {len(full)} characters long')
            elif full in taken[k] or v in taken[k]:
                bad.append(f'another page has that {k}')
            elif not OPT._grounded(v, nums) or 'http' in v.lower():
                bad.append(f'the {k} had a figure or link the page does not have')
            else:
                out[k] = v
        if not bad:
            return out
        wrong = '\n\nYour last answer was not usable: ' + ', '.join(bad) + '. Write it again.'
    raise ValueError('Claude\'s answer did not pass the checks (' + ', '.join(bad) + '). Try again, or write it yourself.')


def taken_words(rel):
    """The titles and descriptions of the other pages."""
    seo = S()
    c, out = seo.conf(), {'title': set(), 'description': set()}
    for r, text in seo.site_pages().items():
        if r == rel or seo.SITE.skipped(r, text):
            continue
        p = seo._parsed(r, seo.SITE.head(text, r, c))
        out['title'].add(re.sub(r'\s+', ' ', p.title).strip())
        out['description'].add((p.metas.get('description') or '').strip())
    return out


def write_words(rel, text, codes, login, meta, wait=False):
    seo = S()
    need = (['title'] if any(x in TITLE for x in codes) else []) + (['description'] if any(x in DESC for x in codes) else [])
    p = seo._parsed(rel, seo.SITE.head(text, rel, seo.conf()))
    avoid = {'title': re.sub(r'\s+', ' ', p.title).strip() if 'title-dup' in codes else '',
             'description': (p.metas.get('description') or '').strip() if 'desc-dup' in codes else ''}
    words = ask_words(rel, text, need, avoid, taken_words(rel), login, meta, wait)
    with seo._lock:
        c = seo.conf()
        rec = dict(c['pages'].get(rel) or {})
        rec.update(words)
        rec['edited'] = sorted(set(rec.get('edited') or []) - set(words))
        c['pages'][rel] = rec
        seo.save_conf(c)
    return words


# ================================================================ broken links, pages nothing links to

def nearest(local, pages):
    """The pages a broken address most likely meant, best first: [(url, score)]."""
    want = re.sub(r'/index\.html?$|\.html?$|/$', '', local.strip('/')).lower()
    last = want.rsplit('/', 1)[-1]
    out = []
    for rel in pages:
        u = S().CTX.page_url(rel).strip('/').lower()
        u = re.sub(r'\.html?$', '', u)
        s = difflib.SequenceMatcher(None, want, u).ratio()
        if last and u.rsplit('/', 1)[-1] == last:
            s = max(s, .9)
        out.append((S().CTX.page_url(rel), round(s, 3)))
    return sorted(out, key=lambda x: -x[1])[:60]


def relink(rel, text, local, to):
    """Every link of the page to the broken address goes to `to`, or becomes plain text when `to` is empty."""
    seo = S()
    n = 0

    def one(m):
        nonlocal n
        href = re.search(r'\shref\s*=\s*(["\'])(.*?)\1', m.group(1), re.S)
        if not href or seo.resolve_local(rel, html.unescape(href.group(2))) != local:
            return m.group(0)
        n += 1
        if to:
            tail = re.search(r'#[^"\']*$', href.group(2)) if '#' not in to else None
            attrs = m.group(1)[:href.start(2)] + html.escape(to + (tail.group(0) if tail else '')) + m.group(1)[href.end(2):]
            return f'<a{attrs}>{m.group(2)}</a>'
        return m.group(2)
    new = re.sub(r'<a\b((?:[^>"\']|"[^"]*"|\'[^\']*\')*)>(.*?)</a\s*>', one, text, flags=re.S | re.I)
    return new, n


def pages_linking(local):
    seo = S()
    return [r for r, t in ((seo.CTX.rel_of(f), seo.CTX.read(f)) for f in seo.CTX.walk(seo.CTX.SITE, seo.CTX.PAGE_EXT))
            if any(seo.resolve_local(r, h) == local for h, _c in seo._parsed(r, t).anchors)]


def footer_links(text, rel, c):
    """The pages people chose to link to in the footer, added when the site is built."""
    if not c.get('footerLinks'):
        return text
    from features import consent
    for x in c['footerLinks']:
        url = S().CTX.page_url(x['path'])
        top = x['path'].split('/')[0]
        text = consent.footer_link(text, rel, url, x.get('label') or url, (rf'(?:^|/){re.escape(top)}/', rf'(?:^|/){re.escape(top.split("-")[0])}', r'^/?[a-z]'))
    return text


# ================================================================ doing it

def fix(rel, iid, login, b, meta, wait=False):
    """Put one problem right. b: the answer to its question, when it has one. Returns what was done, in words."""
    seo = S()
    pages = seo.site_pages()
    if rel not in pages:
        raise ValueError('No such page')
    res = seo.checked(rel, pages)
    i = next((x for x in res['issues'] if x['id'] == iid), None)
    if not i:
        return 'It is fixed already.'
    act = i.get('act')
    if not act:
        raise ValueError('This one is done by hand. Open the page in the editor.')
    code, text = i['code'], pages[rel]
    url = seo.CTX.page_url(rel)
    if code in TITLE + DESC:
        same = [x['code'] for x in res['issues'] if x['code'] in (TITLE if code in TITLE else DESC)]
        words = write_words(rel, text, same, login, meta, wait)
        said = '; '.join(f'{k}: "{v}"' for k, v in words.items())
    elif code == 'orphan':
        if b.get('how') == 'hide':
            with seo._lock:
                c = seo.conf()
                seo.SITE.hide(c, {rel: 'Nothing links to it'}, login)
                seo.save_conf(c)
            return f'{url} is hidden from search.'
        label = re.sub(r'\s+', ' ', str(b.get('label') or '')).strip()[:60]
        if b.get('how') != 'footer' or not label:
            raise ValueError('Say what the link should read.')
        with seo._lock:
            c = seo.conf()
            c['footerLinks'] = [x for x in c['footerLinks'] if x['path'] != rel] + [{'path': rel, 'label': label}]
            seo.save_conf(c)
        return f'The footer of every page links to {url}.'
    elif code == 'link-broken':
        to = str(b.get('to') or '').strip()
        if to and not re.match(r'(?:/(?!/)|https?://|mailto:|tel:|#)', to):
            raise ValueError('Write an address that starts with / or https://')
        if to.startswith('/') and not seo.exists(re.split(r'[?#]', to)[0].strip('/') or '/', seo.known_paths(pages)):
            raise ValueError(f'{to} is not on the site either.')
        rels = pages_linking(i['target']) if b.get('everywhere') else [rel]
        n = 0
        with seo.CTX.lock:
            for r in rels:
                p = seo.CTX.SITE / r
                new, k = relink(r, seo.CTX.read(p), i['target'], to)
                if k:
                    seo.CTX.write_text(p, new, login, f'Link to /{i["target"]} ' + (f'now goes to {to}' if to else 'taken out'))
                    n += 1
        said = f'{n} page{"s" if n != 1 else ""} changed'
    else:
        p = seo.CTX.SITE / rel
        new = describe_pictures(rel, text, login, wait) if code == 'img-alt' else edit_page(rel, text, i)
        with seo.CTX.lock:
            if seo.CTX.read(p) != text:
                raise ValueError('The page was changed meanwhile. Try again.')
            if new != text:
                seo.CTX.write_text(p, new, login, 'Search & AI: ' + i['message'][:80])
        said = 'done'
    left = seo.checked(rel)['issues']
    if any(x['id'] == iid or code in TITLE + DESC and x['code'] == code for x in left):
        raise ValueError('It was changed, but the check still finds the problem. Open the page in the editor.')
    return f'{url}: {said}'


def fix_all(todo, login, job, ai_ok):
    """todo: [(rel, issue)]. Everything that needs no question. Returns {'fixed', 'left', 'failed', 'cost'}."""
    seo = S()
    from . import ai
    fixed, failed, cost, stop, down = 0, [], 0.0, '', 0         # stop: why Claude is not asked any more; the other fixes go on
    skipped = 0
    for n, (rel, i) in enumerate(todo):
        job.step(f'{seo.CTX.page_url(rel)}: {i["message"][:80]}', n, len(todo))
        meta = {}
        try:
            b = {}
            if i['act']['kind'] == 'link':
                b = {'to': nearest(i['target'], [r for r in seo.site_pages() if not r.endswith('404.html')])[0][0], 'everywhere': True}
            if stop and i['act']['kind'] == 'ai':
                skipped += 1
                continue
            fix(rel, i['id'], login, b, meta, True)
            fixed += 1
            down = 0 if i['act']['kind'] == 'ai' else down
        except Limit as e:
            stop, skipped = str(e), skipped + 1
        except ai.AIError as e:
            down += 1
            if down == 3:                                 # the key, the credit or the service: the next page would fail the same way
                stop = str(e)
            failed.append(f'{seo.CTX.page_url(rel)}: {str(e)[:160]}')
        except Exception as e:
            failed.append(f'{seo.CTX.page_url(rel)}: {str(e)[:160]}')
        if meta:
            cost += ai.price_of(meta.get('model') or ai.model(), meta.get('usage') or {}) or 0
    if skipped:
        failed.append(f'{skipped} more not tried: {stop}')
    job.step(f'{fixed} of {len(todo)} fixed' + (f', {len(failed)} not' if failed else ''), len(todo), len(todo))
    return {'fixed': fixed, 'failed': failed[:30], 'cost': round(cost, 4)}
