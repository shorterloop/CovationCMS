"""Rank tracker for SEO skills: daily Google positions of the tracked keywords, on desktop and mobile, in a country and
optionally a city or region, with the SERP features on each results page and which of them show this site.

It runs SE Ranking's own rank tracker (the Project API) on the owner's account: the first check finds or creates a project
for the site, adds a Google search engine per device and the keywords, and runs a position check; later checks read the
positions. Project API reads use no API credits, but the project and its keywords count against the SE Ranking plan, so it
only starts after the owner agrees to that in the settings. Claude does the calls (seo-api skill) and reports the result
with report_ranks; each check is kept as a snapshot, so the screen shows changes, a 30-day line per keyword, visibility over
time, and alerts when a keyword leaves page one or the site loses a SERP feature.

Storage: 'seoskills/ranks' (the settings and the SE Ranking project), 'seoskills/ranks/history' (one headline row per check,
newest first), 'seoskills/ranks/snap/<run>' (one check in full).
"""
import datetime
import re

from . import _seo_track as T

SKILL = 'seo-rank-tracker'
CONF, HISTORY, SNAP = 'seoskills/ranks', 'seoskills/ranks/history', 'seoskills/ranks/snap/'
EVERY = {'daily': 1, 'weekly': 7}
DEVICES = ('desktop', 'mobile')
MODES = {'desktop': ['desktop'], 'mobile': ['mobile'], 'desktop and mobile': ['desktop', 'mobile']}
KEEP_HISTORY, KEEP_SNAPS = 400, 60
CTR = {1: 0.28, 2: 0.15, 3: 0.10, 4: 0.07, 5: 0.05, 6: 0.04, 7: 0.03, 8: 0.025, 9: 0.02, 10: 0.018}
FEATURES = {    # what SE Ranking or Claude may call a SERP feature -> the name the screen shows
    'featured snippet': 'Featured snippet', 'answer box': 'Featured snippet', 'snippet': 'Featured snippet',
    'local pack': 'Local pack', 'map pack': 'Local pack', 'maps': 'Local pack', 'local': 'Local pack',
    'people also ask': 'People also ask', 'paa': 'People also ask', 'related questions': 'People also ask',
    'images': 'Images', 'image pack': 'Images', 'videos': 'Videos', 'video': 'Videos', 'video carousel': 'Videos',
    'top stories': 'Top stories', 'news': 'Top stories', 'ai overview': 'AI overview', 'ai overviews': 'AI overview', 'sge': 'AI overview',
    'shopping': 'Shopping', 'shopping results': 'Shopping', 'sitelinks': 'Sitelinks', 'reviews': 'Reviews', 'review stars': 'Reviews',
    'knowledge panel': 'Knowledge panel', 'knowledge graph': 'Knowledge panel', 'faq': 'FAQ', 'twitter': 'X posts', 'x posts': 'X posts',
    'discussions and forums': 'Discussions', 'discussions': 'Discussions', 'related searches': 'Related searches', 'ads': 'Ads', 'paid': 'Ads',
}


def conf(S):
    return S._get(CONF, {}) or {}


def history(S):
    return S._get(HISTORY, []) or []


def _snap(S, row):
    return (S._get(SNAP + row['run']) or None) if row else None


def _same(row, site, country, region):
    return row.get('site') == site and row.get('country') == country and (row.get('region') or '') == (region or '')


def save(S, login, b):
    """The rank tracker's settings. Keywords are the tracking keywords (one list for both screens)."""
    t = T.track(S)
    if not t.get('domain'):
        raise ValueError('Set up tracking first (SEO skills › Tracking): the website, its market and the keywords.')
    devices = [d for d in DEVICES if d in (b.get('devices') or [])] or ['desktop', 'mobile']
    region = re.sub(r'\s+', ' ', str(b.get('region') or '')).strip()[:80]
    if region and not re.fullmatch(r"[\w .,'()-]+", region):
        raise ValueError('Write the city or region as plain words, such as Austin, Texas.')
    every = b.get('every') if b.get('every') in ('off', *EVERY) else 'daily'
    if not b.get('agree'):
        raise ValueError('Tick the box to let the CMS create the rank tracking project in your SE Ranking account.')
    if 'keywords' in b:
        kws = T._lines(b.get('keywords'), T.MAX_KEYWORDS)
        if not kws:
            raise ValueError('Add at least one keyword to track.')
        with S._lock:
            t = T.track(S)
            t['keywords'] = kws
            S._put(T.TRACK, t)
    if not t.get('keywords') and 'keywords' not in b:
        raise ValueError('Add at least one keyword to track.')
    with S._lock:
        old = conf(S)
        same_place = old.get('region', '') == region and old.get('country') == t['country'] and old.get('site') == t['domain']
        c = {'site': t['domain'], 'country': t['country'], 'region': region, 'devices': devices, 'every': every, 'agree': True, 'by': login,
             'project': old.get('project') if old.get('site') == t['domain'] else None,
             'engines': old.get('engines') if same_place else [],
             'next': old.get('next') if every != 'off' and old.get('every') == every and old.get('next') else
             (T._iso(T._utc() + datetime.timedelta(days=EVERY[every])) if every != 'off' else ''), 'error': '', 'last': old.get('last') or ''}
        S._put(CONF, c)
    return c


def inputs(S):
    c, t = conf(S), T.track(S)
    return {'domain': c['site'], 'country': c['country'], **({'city': c['region']} if c.get('region') else {}),
            'mode': 'desktop and mobile' if len(c['devices']) == 2 else c['devices'][0], 'keywords': '\n'.join(t.get('keywords') or [])}


def start(S, login):
    c = conf(S)
    if not c.get('agree') or not c.get('site'):
        raise ValueError('Set up the rank tracker first.')
    if c['site'] != T.track(S).get('domain'):
        raise ValueError('Tracking now follows another website. Save the rank tracker settings again.')
    with S._lock:
        if any(r.get('skill') == SKILL and r.get('status') == 'running' for r in S._get(S.RUNS, []) or []):
            raise ValueError('A rank check is running already.')
        run = S.start(login, {'skill': SKILL, 'inputs': inputs(S), 'allowWrites': True})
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
            raise ValueError(f'{c.get("by") or "Nobody"} can no longer run SEO skills. Save the rank tracker settings again as someone who can.')
        return [start(S, c.get('by'))['id']]
    except ValueError as e:
        with S._lock:
            c = conf(S)
            c.update(next=T._iso(T._utc() + datetime.timedelta(minutes=30)), error=str(e)[:240])
            S._put(CONF, c)
        return []


# ---------------------------------------------------------------- the run

TOOL = {
    'name': 'report_ranks',
    'description': 'Report the positions of this rank check, once, after reading them from SE Ranking. Positions exactly as SE Ranking returned them.',
    'input_schema': {'type': 'object', 'properties': {
        'project': {'type': 'object', 'properties': {'id': {'type': ['string', 'integer']}, 'engines': {'type': 'array', 'items': {'type': 'object', 'properties': {
            'id': {'type': ['string', 'integer']}, 'device': {'type': 'string', 'enum': list(DEVICES)}, 'region': {'type': 'string'}}}}}},
        'rows': {'type': 'array', 'description': 'One row per keyword and device.', 'items': {'type': 'object', 'properties': {
            'keyword': {'type': 'string'}, 'device': {'type': 'string', 'enum': list(DEVICES)},
            'position': {'type': ['integer', 'null'], 'description': 'Today\'s position; null when not in the top 100'},
            'url': {'type': 'string', 'description': 'The page of this site that ranks'},
            'history': {'type': 'array', 'description': 'Positions over the last 30 days, oldest first', 'items': {'type': 'object', 'properties': {
                'date': {'type': 'string', 'description': 'YYYY-MM-DD'}, 'position': {'type': ['integer', 'null']}}}},
            'features': {'type': 'array', 'items': {'type': 'string'}, 'description': 'SERP features on the results page: featured snippet, local pack, people also ask, images, videos, top stories, AI overview, shopping, sitelinks, reviews...'},
            'own': {'type': 'array', 'items': {'type': 'string'}, 'description': 'The SERP features that show this site'}},
            'required': ['keyword', 'device']}}},
        'required': ['rows']}}


def prompt(S, run):
    i, c = run['inputs'], conf(S)
    devices = MODES.get(i.get('mode') or 'desktop and mobile', list(DEVICES))
    place = i.get('country', 'us').upper() + (f', {i["city"]}' if i.get('city') else '')
    kws = [x for x in (i.get('keywords') or '').split('\n') if x.strip()]
    project = f'Use the SE Ranking project {c["project"]}' + (f' and its search engines {c["engines"]}' if c.get('engines') else '') + '.' if c.get('project') else \
        f'There is no project yet. PROJECT_listProjects first: use the project for {i["domain"]} if there is one, otherwise PROJECT_createProject for {i["domain"]}.'
    return f"""Track Google positions for {i['domain']} in {place}, on {' and '.join(devices)}, with SE Ranking's rank tracker (the Project API). This check repeats on a schedule: be quick. Project API reads use no API credits.

1. {project}
2. The project needs a Google search engine for each device ({', '.join(devices)}) in {i.get('country', 'us').upper()}{f', for the region "{i["city"]}" (PROJECT_getAvailableRegions gives the exact name to use)' if i.get('city') else ''}. Check with the project's search engines; add the missing ones with PROJECT_addSearchEngine.
3. The project must track these keywords: {'; '.join(kws) or '(none)'}. Add the missing ones with PROJECT_addKeywords. Never delete anything.
4. If the project has no positions from today: PROJECT_runPositionCheck (no credits). Then PROJECT_getPositionHistory for the last 30 days. If the new check is not ready after a few tries, use the newest positions there are.
5. For each keyword and device: the SERP features on the results page and which of them show {i['domain']}, from the position history or the keyword's results page.
6. Call report_ranks once: the project id, its search engines (id, device, region) and one row per keyword and device with today's position, the ranking page, the last 30 days and the SERP features.
7. Pages of {i['domain']} whose keyword fell 3 places or more, or off page one: call report_findings with the on-page fix (title, headings, content, internal links), with the keyword and the change as evidence.
8. Save REPORT.md: the keywords that moved most, page one gained and lost, the SERP features won and lost, and 3 things to do next."""


def _pos(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer() and 0 < v <= 200 else None


def _feature(v):
    k = re.sub(r'[_-]+', ' ', str(v or '')).strip().lower()
    return FEATURES.get(k) or FEATURES.get(k.rstrip('s')) or ''


def parse(args):
    args = args if isinstance(args, dict) else {}
    p = args.get('project') if isinstance(args.get('project'), dict) else {}
    pid = str(p.get('id') or '')
    engines = [{'id': str(e.get('id') or '')[:40], 'device': e.get('device') if e.get('device') in DEVICES else 'desktop', 'region': str(e.get('region') or '')[:80]}
               for e in (p.get('engines') or []) if isinstance(e, dict) and e.get('id') is not None][:6]
    rows = {}
    for r in args.get('rows') or []:
        if not isinstance(r, dict) or not str(r.get('keyword') or '').strip():
            continue
        dev = r.get('device') if r.get('device') in DEVICES else 'desktop'
        name = re.sub(r'\s+', ' ', str(r['keyword'])).strip()[:120]
        hist = []
        for x in (r.get('history') or [])[-31:]:
            if isinstance(x, dict) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(x.get('date') or '')[:10]):
                hist.append({'date': str(x['date'])[:10], 'position': _pos(x.get('position'))})
        feats = sorted({_feature(f) for f in (r.get('features') or []) if _feature(f)})
        own = sorted({_feature(f) for f in (r.get('own') or []) if _feature(f)})
        rows.setdefault(f'{dev}|{name.lower()}', {'keyword': name, 'device': dev, 'position': _pos(r.get('position')), 'url': str(r.get('url') or '')[:200],
                                                  'history': hist, 'features': feats, 'own': [f for f in own if f in feats] or own})
        if len(rows) >= 2 * T.MAX_KEYWORDS:
            break
    return {'project': pid if re.fullmatch(r'[\w-]{1,40}', pid) else '', 'engines': engines, 'rows': rows}


def noted(data):
    return f'{len(data["rows"])} positions read'


def summary(rows, devices):
    out = {}
    for dev in devices:
        rs = [r for r in rows.values() if r['device'] == dev]
        ranked = [r['position'] for r in rs if r['position']]
        out[dev] = {'keywords': len(rs), 'ranked': len(ranked), 'top3': sum(1 for p in ranked if p <= 3), 'top10': sum(1 for p in ranked if p <= 10),
                    'avg': round(sum(ranked) / len(ranked), 1) if ranked else None,
                    'visibility': round(sum(CTR.get(p, 0.01 if p <= 20 else 0) for p in ranked) / (len(rs) * CTR[1]) * 100, 1) if rs else 0,
                    'features': sum(len(r['own']) for r in rs)}
    return out


def alerts(now, before):
    if not before:
        return []
    out, old = [], before.get('rows') or {}
    fell = [(r, old[k]) for k, r in now['rows'].items() if k in old and (old[k]['position'] or 999) <= 10 < (r['position'] or 999)]
    if fell:
        out.append({'kind': 'pageone', 'title': f'{len(fell)} keyword{"s" if len(fell) != 1 else ""} left page one',
                    'detail': '; '.join(f'{r["keyword"]} ({r["device"]}): {o["position"]} → {r["position"] or "out"}' for r, o in fell[:5]), 'action': 'fix'})
    lost = [(r, f) for k, r in now['rows'].items() if k in old for f in old[k].get('own') or [] if f not in r['own']]
    if lost:
        out.append({'kind': 'features', 'title': f'Lost {len(lost)} SERP feature{"s" if len(lost) != 1 else ""}',
                    'detail': '; '.join(f'{f} for {r["keyword"]} ({r["device"]})' for r, f in lost[:5]), 'action': 'fix'})
    won = [(r, f) for k, r in now['rows'].items() if k in old for f in r['own'] if f not in (old[k].get('own') or [])]
    if won:
        out.append({'kind': 'won', 'title': f'Won {len(won)} SERP feature{"s" if len(won) != 1 else ""}', 'good': True,
                    'detail': '; '.join(f'{f} for {r["keyword"]} ({r["device"]})' for r, f in won[:5])})
    return out


def done(S, run, data):
    i = run['inputs']
    devices = MODES.get(i.get('mode') or 'desktop and mobile', list(DEVICES))
    snap = {'time': run.get('finished') or S._now(), 'run': run['id'], 'site': i.get('domain'), 'country': i.get('country'), 'region': i.get('city') or '',
            'devices': devices, 'rows': data['rows']}
    snap['summary'] = summary(data['rows'], devices)
    with S._lock:
        rows = history(S)
        prev = _snap(S, next((r for r in rows if _same(r, snap['site'], snap['country'], snap['region'])), None))
        snap['alerts'] = alerts(snap, prev)
        S._put(SNAP + run['id'], snap)
        rows.insert(0, {k: snap[k] for k in ('time', 'run', 'site', 'country', 'region', 'devices', 'summary', 'alerts')})
        keep = {r['run'] for r in rows[:KEEP_SNAPS]}
        for old in rows[KEEP_SNAPS:]:
            if old['run'] not in keep:
                S.store.backend.delete(SNAP + old['run'])
        S._put(HISTORY, rows[:KEEP_HISTORY])
        c = conf(S)
        if data['project']:
            c['project'] = data['project']
        if data['engines']:
            c['engines'] = data['engines']
        S._put(CONF, c)
    run['ranks'] = {'positions': len(data['rows']), 'alerts': len(snap['alerts'])}
    bad = [a for a in snap['alerts'] if not a.get('good')]
    if bad:
        try:
            from . import health
            health.notify('seo_skill_done', bad[0]['title'] if len(bad) == 1 else f'{len(bad)} ranking changes need a look',
                          '; '.join(a['title'] for a in bad)[:300], '/admin/seoskills/rankings')
        except Exception:
            pass


def view(S):
    c, t, rows = conf(S), T.track(S), history(S)
    latest = _snap(S, rows[0]) if rows else None
    prev = None
    if latest:
        prev = _snap(S, next((r for r in rows[1:] if _same(r, latest['site'], latest['country'], latest['region'])), None))
        old = (prev or {}).get('rows') or {}
        for k, r in latest['rows'].items():
            o = old.get(k)
            r['before'] = o['position'] if o else None
            r['change'] = (o['position'] - r['position']) if o and o['position'] and r['position'] else None
            r['lostFeatures'] = [f for f in (o or {}).get('own') or [] if f not in r['own']]
    trend = [{'time': r['time'], **{d: (r.get('summary') or {}).get(d) for d in DEVICES}}
             for r in reversed([r for r in rows if latest and _same(r, latest['site'], latest['country'], latest['region'])][:90])]
    runs = S._get(S.RUNS, []) or []
    running = next((r for r in runs if r.get('skill') == SKILL and r.get('status') == 'running'), None)
    last = next((r for r in runs if r.get('skill') == SKILL), None)
    return {'conf': c, 'track': {k: t.get(k) for k in ('domain', 'country', 'keywords')}, 'latest': latest, 'previous': {'time': prev['time']} if prev else None,
            'trend': trend, 'running': running['id'] if running else '', 'lastRun': last}
