"""Website health with Claude: every issue an audit reports comes from Claude using the Agent Skills
(seo, ui-ux-pro-max and mobile-app-ui-design). The crawler and the built-in checks only collect evidence:
page text, measured facts (each failed check with what it measured), live status and headers, redirects, the sitemap
and PageSpeed when it is connected. Claude reads that evidence in batches of pages and answers with findings; a finding
is kept only when each piece of evidence it cites is real (a measured fact of this audit, or a quote that is on the page).
Without a Claude key, or without the skills installed, there is no audit: no fallback to the built-in checks."""
import json
import re

from . import _health_checks as C
from . import _health_fix as F

TASK = 'health'
BATCH = 5                 # pages per Claude request
MAX_PAGES = 60            # pages Claude reads in one audit
MAX_FACTS = 40            # measured facts shown per page
MAX_FINDINGS = 40         # findings read per request of up to 5 pages; the prompt asks for at most 30
CATS = [c for c, _ in C.CATEGORIES] + ['security']


def gate():
    """(ok, reason, kind): may an audit or an AI fix run now? kind is 'nokey' or 'skills' when it may not."""
    from . import ai, _ai_skills as S
    if not ai.configured():
        return False, 'Add your Claude key in Settings › Advanced to audit the site.', 'nokey'
    ok, why = S.ready(TASK)
    return ok, why, '' if ok else 'skills'


def public():
    from . import _ai_skills as S
    ok, why, kind = gate()
    return {'ok': ok, 'reason': why, 'kind': kind, 'skills': S.installed_versions(S.TASKS[TASK][0]), 'settings': '/admin/settings/advanced'}


def _norm(s):
    return re.sub(r'\s+', ' ', str(s or '')).strip().lower()


def page_text(d):
    """Everything on the page a quote may come from: title, description, headings, paragraphs, picture alt text and button words."""
    bits = [d.clean_title, d.meta('description') or '']
    bits += [b[1] for b in d.blocks]
    bits += [str(i.get('attrs', {}).get('alt') or '') for i in d.imgs]
    bits += [str(x.get('text') or '') if isinstance(x, dict) else str(x) for x in getattr(d, 'buttons', [])]
    bits += [str(x.get('text') or '') if isinstance(x, dict) else str(x) for x in getattr(d, 'anchors', [])]
    return _norm(' \n '.join(b for b in bits if b))


def _fact_text(i):
    title = (C.CHECKS.get(i['check']) or (None, None, i.get('title') or i['check']))[2]
    items = '; '.join(str(x.get('label') if isinstance(x, dict) else x)[:140] for x in (i.get('items') or [])[:6])
    more = f' (+{i["count"] - 6} more)' if (i.get('count') or 0) > 6 else ''
    detail = f' {i["detail"]}' if i.get('detail') else ''
    return f'[{i.get("cat")}] {title}.{detail}{" Measured: " + items + more if items else ""}'[:600]


def evidence(res, facts, pages, targets, live_info, psi, settings):
    """The facts Claude may cite, by id, and the text per page."""
    fact = {}
    by_page = {}
    for n, i in enumerate(res.issues, 1):
        fid = f'F{n}'
        fact[fid] = i
        by_page.setdefault(i.get('page') or '', []).append(fid)
    site = [f'Site: {settings.get("siteName", "")}', f'Pages found: {len(pages)}', f'Sitemap: {"yes" if facts["found"].get("sitemap") is not None else "none"}']
    if facts['found'].get('redirects'):
        site.append('Redirects: ' + '; '.join(f'{r.get("from")} -> {r.get("to")}' if isinstance(r, dict) else str(r) for r in facts['found']['redirects'][:20]))
    if live_info:
        site.append(f'Live site: {"fetched" if not live_info.get("blocked") else "not fetched: " + str(live_info.get("blocked"))}')
        if live_info.get('headers'):
            site.append('Live response headers: ' + json.dumps(live_info['headers'], ensure_ascii=False)[:1500])
    site.append('PageSpeed: ' + (psi.get('summary') or 'measured') if psi.get('ran') else 'PageSpeed: ' + str(psi.get('reason') or 'not run'))
    ran = sorted({C.CHECKS[c][0] for c, r in res.checks.items() if r.get('ran') and c in C.CHECKS})
    site.append('Evidence collected for: ' + ', '.join(C.CAT_LABEL.get(c, c) for c in ran))
    return fact, by_page, '\n'.join(site)


def _prompt(batch, pages, fact, by_page, site_text, first, names):
    rows = []
    if first:
        rows.append('<site_facts>\n' + site_text.replace('page_data>', 'page-data>') + '\nMeasured facts for the whole site:\n'
                    + '\n'.join(f'{fid}: {_fact_text(fact[fid])}' for fid in by_page.get('', [])[:MAX_FACTS]) + '\n</site_facts>')
    for u in batch:
        p = pages[u]
        live = ''
        data = F.page_data(p['doc'], u, '')
        fids = by_page.get(u, [])[:MAX_FACTS]
        rows.append(f'<page address="{u}">\n<page_data>\n{data}\n</page_data>\nWords: {p.get("words", 0)}; bytes: {p.get("bytes", 0)}; in sitemap: '
                    f'{"yes" if p.get("in_sitemap") else "no"}; noindex: {"yes" if p.get("noindex") else "no"}{live}\n'
                    'Measured facts on this page:\n' + ('\n'.join(f'{fid}: {_fact_text(fact[fid])}' for fid in fids) or 'none') + '\n</page>')
    cats = ' | '.join(CATS)
    return (f'{F.DATA_RULES}\n\nYou audit a website for its owner, who is not technical. Judge it with the attached skills: {", ".join(names)} '
            '(seo, with its sub-skills in sub/, for search, content, structured data, images, sitemaps and answer engines; ui-ux-pro-max for UI/UX; '
            'mobile-app-ui-design for how it works on a phone). The evidence below was collected by a crawler: page text and measured facts. '
            'Report the problems that matter most, ranked by how much they hurt visitors and search. Merge facts that are one problem into one finding.\n\n'
            + '\n\n'.join(rows) +
            '\n\nAnswer with one JSON object and nothing else: {"findings": [...]}, at most 30 findings, each '
            f'{{"category": {cats}, "severity": "critical" | "high" | "medium" | "low", "skill": the name of the skill whose guidance raised it (one of {", ".join(names)}), '
            '"title": at most 90 characters, "explanation": at most 300 characters, "fix": what to do, at most 300 characters, '
            '"pages": the page addresses above it covers ([] when it is about the whole site), '
            '"evidence": a list of {"fact": an id such as F3 from the measured facts} or {"page": an address above, "quote": an exact quote of at most 120 characters copied from that page\'s data}}. '
            'Every finding needs evidence from this request; never invent numbers or facts. If nothing is worth reporting, answer {"findings": []}.')


def _check_finding(f, batch, fact, texts, names, first):
    """A clean finding, or None when it is malformed or cites nothing real."""
    if not isinstance(f, dict):
        return None
    cat, sev, skill = str(f.get('category') or '').lower(), str(f.get('severity') or '').lower(), str(f.get('skill') or '').strip()
    title, expl, fix = (F.plain(f.get(k) if isinstance(f.get(k), str) else '', n) for k, n in (('title', 90), ('explanation', 300), ('fix', 300)))
    if cat not in CATS or sev not in C.SEVERITIES or not title or not fix:
        return None
    if skill not in names:
        return None
    ev = []
    for e in (f.get('evidence') or [])[:12] if isinstance(f.get('evidence'), list) else []:
        if not isinstance(e, dict):
            continue
        fid = str(e.get('fact') or '').strip().upper()
        if fid:
            i = fact.get(fid)
            if i and ((i.get('page') or '') in batch or (not i.get('page') and first)):
                ev.append({'kind': 'fact', 'id': fid, 'page': i.get('page') or '', 'check': i['check'], 'text': _fact_text(i)})
            continue
        page, quote = str(e.get('page') or ''), F.plain(e.get('quote') if isinstance(e.get('quote'), str) else '', 120)
        if page in batch and quote and _norm(quote) in texts[page]:
            ev.append({'kind': 'quote', 'page': page, 'text': quote})
    if not ev:
        return None                                 # nothing real behind it: dropped, never shown
    pages = [u for u in (f.get('pages') or []) if isinstance(u, str) and u in batch] if isinstance(f.get('pages'), list) else []
    for e in ev:
        if e['page'] and e['page'] not in pages:
            pages.append(e['page'])
    return {'cat': cat, 'sev': sev, 'skill': skill, 'title': title, 'explain': expl, 'fix': fix, 'pages': pages, 'evidence': ev}


def _issues(fd, fact):
    """One issue per page the finding covers (one site-wide issue when it covers none), so fixes and states work per page."""
    out = []
    for page in fd['pages'] or ['']:
        mine = [e for e in fd['evidence'] if e['page'] == page or not e['page']]
        checks = {e['check'] for e in mine if e['kind'] == 'fact'}
        check = checks.pop() if len(checks) == 1 else 'claude.review'
        items = [{'label': f'"{e["text"]}"' if e['kind'] == 'quote' else 'Measured: ' + e['text']} for e in mine]
        if check != 'claude.review':           # the measured items of that check on this page, for the fix and the report
            for e in mine:
                if e['kind'] == 'fact':
                    items += [x for x in (fact[e['id']].get('items') or [])[:20] if isinstance(x, dict)]
        items = items[:C.MAX_ITEMS]
        out.append({'key': C.ikey('claude', check, page, fd['title'].lower()), 'check': check, 'cat': fd['cat'], 'sev': fd['sev'],
                    'title': fd['title'], 'page': page, 'pages': fd['pages'], 'detail': '', 'explain': fd['explain'], 'why': '',
                    'fix': fd['fix'], 'autofix': '', 'source': 'claude', 'skill': fd['skill'],
                    'evidence': [{k: e[k] for k in ('kind', 'text', 'page')} | ({'fact': e['id']} if e['kind'] == 'fact' else {}) for e in fd['evidence']],
                    'items': items, 'count': max(1, len(items))})
    return out


def review(res, facts, pages, targets, live_info, psi, settings, progress, cancelled, user):
    """Claude's findings for the audited pages. Returns (issues, info). Raises when Claude could not review anything."""
    from . import ai, _ai_skills as S
    ok, why, _ = gate()
    if not ok:
        raise ValueError(why)
    names = S.TASKS[TASK][0]
    fact, by_page, site_text = evidence(res, facts, pages, targets, live_info, psi, settings)
    order = (['/'] if '/' in targets else []) + [u for u in targets if u != '/' and u in pages]
    order = [u for u in order if u in pages]
    picked = order[:MAX_PAGES]
    batches = [picked[i:i + BATCH] for i in range(0, len(picked), BATCH)] or [[]]
    info = {'ran': True, 'skills': S.installed_versions(names), 'pages': 0, 'batches': len(batches), 'findings': 0, 'dropped': 0,
            'errors': [], 'facts': len(fact), 'skipped': max(0, len(order) - len(picked)), 'model': ai.model(), 'cost': 0.0, 'codeExec': 0}
    out = []
    for n, batch in enumerate(batches):
        if cancelled():
            break
        progress('Claude is reviewing the evidence with the skills', n + 1, len(batches))
        limited = ai.allow(f'health:{user or "system"}')
        if limited:
            info['errors'].append(limited)
            break
        texts = {u: page_text(pages[u]['doc']) for u in batch}
        meta = {}
        try:
            raw = ai.unfence(ai.call(_prompt(batch, pages, fact, by_page, site_text, n == 0, names), effort='medium', max_tokens=8000,
                                     meta=meta, task=TASK), 'json')
            obj = json.loads(raw)
            found = obj.get('findings') if isinstance(obj, dict) else None
            if not isinstance(found, list):
                raise ValueError('Claude\'s answer did not follow the format')
        except (ai.AIError, ValueError) as e:
            info['errors'].append(f'{", ".join(batch) or "site"}: {str(e)[:200]}')
            if isinstance(e, ai.AIError) and e.status in (400, 409, 429) or 'credit' in str(e).lower() or 'key' in str(e).lower():
                break                                # no key, skills gone, limits or credit: the rest would fail the same way
            continue
        finally:
            info['cost'] = round(info['cost'] + (ai.price_of(meta.get('model') or ai.model(), meta.get('usage')) or 0), 4)
            info['codeExec'] += (meta.get('usage') or {}).get('code_execution_requests') or 0
        info['pages'] += len(batch)
        for f in found[:MAX_FINDINGS]:
            fd = _check_finding(f, batch, fact, texts, names, n == 0)
            if not fd:
                info['dropped'] += 1
                continue
            info['findings'] += 1
            out.extend(_issues(fd, fact))
    if not info['pages'] and info['errors']:
        raise RuntimeError('Claude could not review the site: ' + info['errors'][0])
    info['skillsUsed'] = sorted({i['skill'] for i in out})
    return out, info


def scores(checks, issues):
    """Category scores from Claude's findings, with the old weights: each category's weight is what the crawler could measure
    there (severity weight times runs); each finding takes its severity weight off. Nothing measured: None ("Not measured")."""
    out = {}
    for cat in CATS:
        rows = [(cid, r) for cid, r in checks.items() if C.CHECKS.get(cid, ('',))[0] == cat and r.get('ran')]
        total = sum(C.SEV_WEIGHT[C.CHECKS[cid][1]] * r['ran'] for cid, r in rows)
        found = [i for i in issues if i.get('cat') == cat]
        lost = sum(C.SEV_WEIGHT.get(i['sev'], 1) for i in found)
        out[cat] = {'score': round(100 * max(0, total - lost) / total) if total else None, 'checks': len(rows),
                    'runs': sum(r['ran'] for _, r in rows), 'failed': len(found), 'findings': len(found)}
    measured = [v['score'] for c, v in out.items() if c != 'security' and v['score'] is not None]
    return out, (round(sum(measured) / len(measured)) if measured else None)
