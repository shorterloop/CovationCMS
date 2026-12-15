"""AI search visibility over time for SEO skills: how often ChatGPT, Perplexity, Gemini, Google AI Overviews and AI Mode
mention and cite the site against its competitors, checked every week or month and kept as a trend.

Claude (seo-api skill) reads SE Ranking's AI search tools for the tracked website and its competitors and reports them with
report_ai_visibility: share of voice, mentions and citations per engine, the prompts that cite the site, and the prompts
where a competitor is cited and the site is not. Each check is a snapshot, so the screen shows the trend per engine and
alerts when the share falls. A gap becomes a blog draft (features/_seo_act.py) or a page made easier to cite (seo-geo).

Storage: 'seoskills/ai' (the settings), 'seoskills/ai/history' (one headline row per check, newest first),
'seoskills/ai/snap/<run>' (one check in full).
"""
import datetime
import re
import secrets

from . import _seo_track as T

SKILL = 'ai-visibility'
CONF, HISTORY, SNAP = 'seoskills/ai', 'seoskills/ai/history', 'seoskills/ai/snap/'
EVERY = {'weekly': 7, 'monthly': 30}
KEEP = 104
ENGINES = {'chatgpt': 'ChatGPT', 'openai': 'ChatGPT', 'gpt': 'ChatGPT', 'perplexity': 'Perplexity', 'gemini': 'Gemini', 'bard': 'Gemini',
           'ai overview': 'AI Overviews', 'ai overviews': 'AI Overviews', 'google ai overview': 'AI Overviews', 'google ai overviews': 'AI Overviews', 'sge': 'AI Overviews',
           'ai mode': 'AI Mode', 'google ai mode': 'AI Mode', 'copilot': 'Copilot', 'bing copilot': 'Copilot', 'claude': 'Claude', 'grok': 'Grok', 'deepseek': 'DeepSeek'}


def conf(S):
    return S._get(CONF, {}) or {}


def history(S):
    return S._get(HISTORY, []) or []


def save(S, login, b):
    t = T.track(S)
    if not t.get('domain'):
        raise ValueError('Set up tracking first (SEO skills › Tracking): the website, its market and its competitors.')
    brand = re.sub(r'\s+', ' ', str(b.get('brand') or '')).strip()[:80]
    every = b.get('every') if b.get('every') in ('off', *EVERY) else 'weekly'
    with S._lock:
        old = conf(S)
        c = {'brand': brand, 'every': every, 'by': login, 'error': '', 'last': old.get('last') or '',
             'next': old.get('next') if every != 'off' and old.get('every') == every and old.get('next') else
             (T._iso(T._utc() + datetime.timedelta(days=EVERY[every])) if every != 'off' else '')}
        S._put(CONF, c)
    return c


def inputs(S):
    t, c = T.track(S), conf(S)
    return {'domain': t['domain'], 'country': t.get('country') or 'us', **({'brand': c['brand']} if c.get('brand') else {}),
            **({'competitors': '\n'.join(t['competitors'])} if t.get('competitors') else {})}


def start(S, login):
    if not T.track(S).get('domain'):
        raise ValueError('Set up tracking first (SEO skills › Tracking).')
    with S._lock:
        if any(r.get('skill') == SKILL and r.get('status') == 'running' for r in S._get(S.RUNS, []) or []):
            raise ValueError('An AI search check is running already.')
        run = S.start(login, {'skill': SKILL, 'inputs': inputs(S)})
    with S._lock:
        c = conf(S)
        if c.get('every') in EVERY:
            c['next'] = T._iso(T._utc() + datetime.timedelta(days=EVERY[c['every']]))
        c['error'], c['last'] = '', run['id']
        S._put(CONF, c)
    return run


def tick(S):
    c = conf(S)
    if c.get('every') not in EVERY or (T._parse(c.get('next')) or T._utc()) > T._utc():
        return []
    try:
        if not S.CTX.can(c.get('by') or '', 'seoskills.run'):
            raise ValueError(f'{c.get("by") or "Nobody"} can no longer run SEO skills. Save the AI search settings again as someone who can.')
        return [start(S, c.get('by'))['id']]
    except ValueError as e:
        with S._lock:
            c = conf(S)
            c.update(next=T._iso(T._utc() + datetime.timedelta(minutes=30)), error=str(e)[:240])
            S._put(CONF, c)
        return []


# ---------------------------------------------------------------- the run

_N = {'type': ['number', 'null']}
TOOL = {
    'name': 'report_ai_visibility',
    'description': 'Report this AI search check, once, after reading it from SE Ranking. Numbers exactly as SE Ranking returned them; share of voice in percent (0-100).',
    'input_schema': {'type': 'object', 'properties': {
        'engines': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'engine': {'type': 'string', 'description': 'ChatGPT, Perplexity, Gemini, AI Overviews, AI Mode...'},
            'shareOfVoice': _N, 'mentions': _N, 'citations': _N, 'avgPosition': _N, 'prompts': _N}, 'required': ['engine']}},
        'competitors': {'type': 'array', 'items': {'type': 'object', 'properties': {'domain': {'type': 'string'}, 'shareOfVoice': _N, 'mentions': _N, 'citations': _N}, 'required': ['domain']}},
        'prompts': {'type': 'array', 'description': 'Prompts where the site is mentioned or cited (at most 50)', 'items': {'type': 'object', 'properties': {
            'prompt': {'type': 'string'}, 'engine': {'type': 'string'}, 'mentioned': {'type': 'boolean'}, 'cited': {'type': 'boolean'},
            'position': {'type': ['integer', 'null']}, 'url': {'type': 'string', 'description': 'The page of the site that is cited'}}, 'required': ['prompt']}},
        'gaps': {'type': 'array', 'description': 'Prompts where competitors are cited and the site is not (at most 40)', 'items': {'type': 'object', 'properties': {
            'prompt': {'type': 'string'}, 'engine': {'type': 'string'}, 'competitors': {'type': 'array', 'items': {'type': 'string'}}}, 'required': ['prompt']}}},
        'required': ['engines']}}


def prompt(S, run):
    i = run['inputs']
    comps = (i.get('competitors') or '').replace('\n', ', ') or '(none: find the 3 most visible in the leaderboard)'
    return f"""Check how AI search engines mention and cite {i['domain']}{f' (brand "{i["brand"]}")' if i.get('brand') else ''} in the {i.get('country', 'us').upper()} market, with SE Ranking's AI search tools. This check repeats on a schedule: be quick and cheap.

1. DATA_getSubscription once.
2. DATA_getAiSearchOverview for {i['domain']}: per engine (ChatGPT, Perplexity, Gemini, AI Overviews, AI Mode) the share of voice, mentions, citations and average position.
3. DATA_getAiSearchLeaderboard with the competitors: {comps}.
4. The prompts that cite or mention {i['domain']} (DATA_getAiSearchPromptsByTarget, limit 50{', and DATA_getAiSearchPromptsByBrand for the brand' if i.get('brand') else ''}).
5. Gaps: for each competitor, its prompts (limit 30) where {i['domain']} is not cited.
6. Call report_ai_visibility once with the engines, competitors, prompts and gaps.
7. Pages of {i['domain']} that are cited less than they could be (thin answers, no clear facts, no structured data): call report_findings with the on-page fix.
8. Save REPORT.md: share of voice per engine and against competitors, the prompts won and missed, and 5 things to do so AI engines cite the site more."""


def _num(v):
    return round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _engine(v):
    k = re.sub(r'[_-]+', ' ', str(v or '')).strip().lower()
    return ENGINES.get(k) or next((name for key, name in ENGINES.items() if key in k), '') or (str(v).strip()[:30] if str(v or '').strip() else '')


def _domain(v):
    return re.sub(r'^https?://', '', str(v or '').lower()).split('/')[0].removeprefix('www.')[:120]


def parse(args):
    args = args if isinstance(args, dict) else {}
    engines = {}
    for e in args.get('engines') or []:
        if isinstance(e, dict) and _engine(e.get('engine')):
            n = _engine(e['engine'])
            engines.setdefault(n, {'engine': n, **{k: _num(e.get(k)) for k in ('shareOfVoice', 'mentions', 'citations', 'avgPosition', 'prompts')}})
    comps = [{'domain': _domain(c['domain']), **{k: _num(c.get(k)) for k in ('shareOfVoice', 'mentions', 'citations')}}
             for c in args.get('competitors') or [] if isinstance(c, dict) and _domain(c.get('domain'))][:10]
    prompts = [{'prompt': re.sub(r'\s+', ' ', str(p['prompt'])).strip()[:300], 'engine': _engine(p.get('engine')), 'mentioned': bool(p.get('mentioned')),
                'cited': bool(p.get('cited')), 'position': p.get('position') if isinstance(p.get('position'), int) and not isinstance(p.get('position'), bool) else None,
                'url': str(p.get('url') or '')[:300] if re.match(r'^https?://', str(p.get('url') or '')) else ''}
               for p in args.get('prompts') or [] if isinstance(p, dict) and str(p.get('prompt') or '').strip()][:50]
    gaps = [{'id': 'g' + secrets.token_hex(4), 'prompt': re.sub(r'\s+', ' ', str(g['prompt'])).strip()[:300], 'engine': _engine(g.get('engine')),
             'competitors': [_domain(c) for c in (g.get('competitors') or []) if _domain(c)][:5] if isinstance(g.get('competitors'), list) else []}
            for g in args.get('gaps') or [] if isinstance(g, dict) and str(g.get('prompt') or '').strip()][:40]
    return {'engines': list(engines.values()), 'competitors': comps, 'prompts': prompts, 'gaps': gaps}


def noted(data):
    return f'AI search: {len(data["engines"])} engines, {len(data["gaps"])} gaps'


def total(engines):
    vals = [e['shareOfVoice'] for e in engines if e.get('shareOfVoice') is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def alerts(now, before):
    if not before:
        return []
    out = []
    a, b = total(before['engines']), total(now['engines'])
    if a and b is not None and a - b >= 2 and b <= a * 0.8:
        out.append({'kind': 'sov', 'title': f'AI search share of voice fell from {a:g}% to {b:g}%', 'detail': 'Across the engines checked.'})
    old = {e['engine']: e for e in before['engines']}
    gone = [e['engine'] for e in now['engines'] if (old.get(e['engine']) or {}).get('citations') and not e.get('citations')]
    if gone:
        out.append({'kind': 'engine', 'title': f'{", ".join(gone)} stopped citing you', 'detail': 'It cited the site in the previous check.'})
    oc = {c['domain']: c for c in before.get('competitors') or []}
    for c in now.get('competitors') or []:
        p = oc.get(c['domain']) or {}
        if p.get('shareOfVoice') is not None and c.get('shareOfVoice') is not None and c['shareOfVoice'] - p['shareOfVoice'] >= 5:
            out.append({'kind': 'competitor', 'title': f'{c["domain"]} gained {c["shareOfVoice"] - p["shareOfVoice"]:g} points of share of voice', 'detail': f'{p["shareOfVoice"]:g}% → {c["shareOfVoice"]:g}% across the engines checked.'})
    return out


def done(S, run, data):
    snap = {'time': run.get('finished') or S._now(), 'run': run['id'], 'site': run['inputs'].get('domain'), **data}
    snap['sov'] = total(data['engines'])
    with S._lock:
        rows = history(S)
        prev_row = next((r for r in rows if r.get('site') == snap['site']), None)
        prev = S._get(SNAP + prev_row['run']) if prev_row else None
        snap['alerts'] = alerts(snap, prev)
        S._put(SNAP + run['id'], snap)
        rows.insert(0, {'time': snap['time'], 'run': run['id'], 'site': snap['site'], 'sov': snap['sov'], 'alerts': snap['alerts'],
                        'engines': {e['engine']: {k: e.get(k) for k in ('shareOfVoice', 'mentions', 'citations')} for e in data['engines']}})
        for old in rows[KEEP:]:
            S.store.backend.delete(SNAP + old['run'])
        S._put(HISTORY, rows[:KEEP])
    run['ai'] = {'engines': len(data['engines']), 'gaps': len(data['gaps']), 'alerts': len(snap['alerts'])}
    if snap['alerts']:
        try:
            from . import health
            health.notify('seo_skill_done', snap['alerts'][0]['title'], '; '.join(a['title'] for a in snap['alerts'])[:300], '/admin/seoskills/ai')
        except Exception:
            pass


def view(S):
    rows, t = history(S), T.track(S)
    latest = S._get(SNAP + rows[0]['run']) if rows else None
    prev = None
    if latest:
        pr = next((r for r in rows[1:] if r.get('site') == latest['site']), None)
        prev = S._get(SNAP + pr['run']) if pr else None
    trend = [{'time': r['time'], 'sov': r.get('sov'), 'engines': r.get('engines') or {}} for r in reversed([r for r in rows if latest and r.get('site') == latest['site']][:52])]
    runs = S._get(S.RUNS, []) or []
    running = next((r for r in runs if r.get('skill') == SKILL and r.get('status') == 'running'), None)
    return {'conf': conf(S), 'track': {k: t.get(k) for k in ('domain', 'country', 'competitors')}, 'latest': latest,
            'previous': {'time': prev['time'], 'sov': prev.get('sov'), 'engines': prev['engines'], 'competitors': prev.get('competitors')} if prev else None,
            'trend': trend, 'running': running['id'] if running else '', 'lastRun': next((r for r in runs if r.get('skill') == SKILL), None)}


def add_drafts(S, rid, gap_ids):
    """File chosen gaps as blog drafts on the check's run: a page that answers the prompt, written to be cited."""
    from . import _seo_act as ACT
    with S._lock:
        run = S.load(rid)
        snap = S._get(SNAP + rid) or {}
        gaps = {g['id']: g for g in snap.get('gaps') or []}
        have = {re.sub(r'\W+', ' ', d['title'].lower()).strip() for d in run.get('drafts') or []}
        added = []
        for gid in gap_ids:
            g = gaps.get(gid)
            if not g:
                continue
            title = g['prompt'].rstrip('?.! ')[:150]
            title = title[:1].upper() + title[1:]
            if re.sub(r'\W+', ' ', title.lower()).strip() in have or len(run.get('drafts') or []) + len(added) >= ACT.MAX_DRAFTS * 2:
                continue
            added.append({'id': 'd' + secrets.token_hex(4), 'title': title, 'slug': re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:80], 'keyword': g['prompt'][:120],
                          'intent': 'informational', 'excerpt': '', 'seoTitle': '', 'seoDescription': '', 'outline': [],
                          'why': f'{g["engine"] or "AI search"} cites {", ".join(g["competitors"]) or "competitors"} for this and not you. Answer it directly in the first paragraph, with facts and a clear structure, so it can be cited.',
                          'status': 'proposed'})
            have.add(re.sub(r'\W+', ' ', title.lower()).strip())
        if not added:
            raise ValueError('Those prompts are drafts already, or the run has as many drafts as it can hold.')
        run['drafts'] = (run.get('drafts') or []) + added
        S._put(S.RUN + rid, run)
        S._index(run)
    return [d['id'] for d in added]
