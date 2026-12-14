"""Keyword explorer for SEO skills: one seed keyword in, hundreds of keyword ideas out, with search volume, difficulty,
cost per click, intent, a 12-month trend and the SERP features, plus the top 10 results for the seed.

Claude (seo-api skill) reads SE Ranking's keyword tools (related, similar, questions, long tail, and the results page of the
seed) and reports them with report_keywords. The ideas are kept on the run ('seoskills/run/<id>', key 'explore'), so every
search stays in the list. From the screen: filter and sort, track the chosen keywords, plan pages for them, or file them as
blog drafts Claude writes (the run's drafts, as in features/_seo_act.py).
"""
import re
import secrets

SKILL = 'keyword-explorer'
KINDS = ('related', 'similar', 'question', 'longtail', 'seed')
INTENTS = {'i': 'informational', 'c': 'commercial', 't': 'transactional', 'n': 'navigational', 'l': 'local'}
MAX_IDEAS = 800

TOOL = {
    'name': 'report_keywords',
    'description': 'Report the keyword ideas of this search, once, after reading them from SE Ranking. Numbers exactly as SE Ranking returned them; null when missing.',
    'input_schema': {'type': 'object', 'properties': {
        'seed': {'type': 'object', 'properties': {'keyword': {'type': 'string'}, 'volume': {'type': ['number', 'null']}, 'difficulty': {'type': ['number', 'null']},
                                                  'cpc': {'type': ['number', 'null']}, 'competition': {'type': ['number', 'null']}, 'intent': {'type': 'string'},
                                                  'trend': {'type': 'array', 'items': {'type': ['number', 'null']}, 'description': 'Monthly volumes, oldest first, up to 12'}}},
        'keywords': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'keyword': {'type': 'string'}, 'kind': {'type': 'string', 'enum': list(KINDS[:-1])},
            'volume': {'type': ['number', 'null']}, 'difficulty': {'type': ['number', 'null']}, 'cpc': {'type': ['number', 'null']},
            'competition': {'type': ['number', 'null']}, 'intent': {'type': 'string'}, 'trend': {'type': 'array', 'items': {'type': ['number', 'null']}},
            'features': {'type': 'array', 'items': {'type': 'string'}}}, 'required': ['keyword']}},
        'serp': {'type': 'array', 'description': 'The top 10 results for the seed', 'items': {'type': 'object', 'properties': {
            'position': {'type': 'integer'}, 'url': {'type': 'string'}, 'title': {'type': 'string'}}}}},
        'required': ['keywords']}}


def prompt(S, run):
    i = run['inputs']
    seed = (i.get('keywords') or '').split('\n')[0].strip()
    site = S.site_domain()
    return f"""Explore keyword ideas for "{seed}" in the {i.get('country', 'us').upper()} market with SE Ranking's keyword tools, for a keyword explorer screen. Be quick: one call per tool, no repeats.

1. DATA_getSubscription once.
2. The seed's own numbers (volume, difficulty, cost per click, competition, intent, monthly trend): from the related or similar keywords answer, or its keyword overview.
3. Ideas, each tool once with a limit of 100 and this market: DATA_getRelatedKeywords (kind related), DATA_getSimilarKeywords (similar), DATA_getKeywordQuestions (question), DATA_getLongTailKeywords (longtail). Use rtk_more only when a list was cut and the rest matters.
4. DATA_getSerpResults for the seed once: the top 10 results, and the SERP features.
5. Call report_keywords once with the seed, every idea (keyword, kind, volume, difficulty, cost per click, competition, intent, trend, SERP features) and the top 10.
6. Save REPORT.md: the 15 best ideas for {site or 'this site'} (volume against difficulty), grouped by topic, and which deserve their own page."""


def _num(v):
    return round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _intent(v):
    s = str(v or '').strip().lower()
    if not s:
        return ''
    if s in INTENTS.values():
        return s
    return INTENTS.get(s[:1], '') if len(s) <= 2 or s[:1] in INTENTS else ''


def _trend(v):
    return [_num(x) for x in v][-12:] if isinstance(v, list) else []


def _row(k, kind):
    name = re.sub(r'\s+', ' ', str(k.get('keyword') or '')).strip()[:140]
    return {'keyword': name, 'kind': kind, 'volume': _num(k.get('volume')), 'difficulty': _num(k.get('difficulty')), 'cpc': _num(k.get('cpc')),
            'competition': _num(k.get('competition')), 'intent': _intent(k.get('intent')), 'trend': _trend(k.get('trend')),
            'features': [re.sub(r'\s+', ' ', str(f)).strip()[:40] for f in (k.get('features') or []) if str(f).strip()][:10] if isinstance(k.get('features'), list) else []}


def parse(args):
    args = args if isinstance(args, dict) else {}
    seed = _row(args['seed'], 'seed') if isinstance(args.get('seed'), dict) and str(args['seed'].get('keyword') or '').strip() else None
    out, seen = [], {seed['keyword'].lower()} if seed else set()
    for k in args.get('keywords') or []:
        if not isinstance(k, dict) or not str(k.get('keyword') or '').strip():
            continue
        r = _row(k, k.get('kind') if k.get('kind') in KINDS[:-1] else 'related')
        if r['keyword'].lower() in seen:
            continue
        seen.add(r['keyword'].lower())
        out.append(r)
        if len(out) >= MAX_IDEAS:
            break
    serp = []
    for s in (args.get('serp') or [])[:20]:
        if isinstance(s, dict) and re.match(r'^https?://', str(s.get('url') or '')):
            serp.append({'position': s.get('position') if isinstance(s.get('position'), int) else len(serp) + 1, 'url': str(s['url'])[:300], 'title': str(s.get('title') or '')[:200]})
    return {'seed': seed, 'keywords': out, 'serp': serp[:10]}


def noted(data):
    return f'{len(data["keywords"])} keyword ideas'


def done(S, run, data):
    if not data['seed']:
        data['seed'] = {'keyword': run.get('target') or '', 'kind': 'seed', 'volume': None, 'difficulty': None, 'cpc': None, 'competition': None,
                        'intent': '', 'trend': [], 'features': []}
    run['explore'] = data


def add_drafts(S, rid, keywords):
    """File chosen keywords as blog drafts on the explorer run: Write N drafts then writes them (features/_seo_act.py)."""
    from . import _seo_act as ACT
    with S._lock:
        run = S.load(rid)
        ideas = {k['keyword'].lower(): k for k in ((run.get('explore') or {}).get('keywords') or []) + ([run['explore']['seed']] if (run.get('explore') or {}).get('seed') else [])}
        have = {re.sub(r'\W+', ' ', (d.get('keyword') or d['title']).lower()).strip() for d in run.get('drafts') or []}
        added = []
        for kw in keywords:
            k = ideas.get(str(kw).lower())
            if not k or re.sub(r'\W+', ' ', k['keyword'].lower()).strip() in have:
                continue
            if len(run.get('drafts') or []) + len(added) >= ACT.MAX_DRAFTS * 2:
                break
            title = k['keyword'][:1].upper() + k['keyword'][1:]
            added.append({'id': 'd' + secrets.token_hex(4), 'title': title, 'slug': re.sub(r'[^a-z0-9]+', '-', k['keyword'].lower()).strip('-')[:80],
                          'keyword': k['keyword'], 'intent': k.get('intent') or 'informational', 'excerpt': '', 'seoTitle': '', 'seoDescription': '', 'outline': [],
                          'why': ', '.join(x for x in (f'{int(k["volume"]):,} searches a month' if k.get('volume') is not None else '',
                                                        f'difficulty {int(k["difficulty"])}' if k.get('difficulty') is not None else '') if x) or 'Chosen in the keyword explorer',
                          'status': 'proposed'})
            have.add(re.sub(r'\W+', ' ', k['keyword'].lower()).strip())
        if not added:
            raise ValueError('Those keywords are drafts already, or the run has as many drafts as it can hold.')
        run['drafts'] = (run.get('drafts') or []) + added
        S._put(S.RUN + rid, run)
        S._index(run)
    return [d['id'] for d in added]
