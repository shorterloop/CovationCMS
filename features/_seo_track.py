"""Tracking for SEO skills: what Semrush and Ahrefs are paid for, on the owner's own SE Ranking key.

  Schedules  any run repeats every week or month (the skill and its inputs), started by a background loop. A run that
             fails to start (two running, the rate limit) is tried again in 30 minutes.
  Compare    every finished run is compared with the previous finished run of the same skill and target: problems that
             are new, problems that are gone.
  Tracking   the 'seo-monitor' run: the domain's organic traffic, keywords and positions (top 3, top 10), authority,
             backlinks and referring domains, the positions of tracked keywords, and the same headline numbers for up to
             three competitors. Claude fetches them with SE Ranking's Data API and reports them with report_metrics; each
             check is kept as a snapshot ('seoskills/track/history'), so the screen shows trends and movers. Pages of
             this site that lost rankings come back as findings, fixed like any other.

Storage: 'seoskills/schedules', 'seoskills/track' (what is tracked), 'seoskills/track/history' (the headline numbers of each
check, newest first: the trend), 'seoskills/track/snap/<run>' (one check in full: keywords and links).
"""
import datetime
import delivery
import hashlib
import json
import re
import secrets
import threading
import time

SCHEDULES, TRACK, HISTORY, SNAP = 'seoskills/schedules', 'seoskills/track', 'seoskills/track/history', 'seoskills/track/snap/'
LIGHT = ('time', 'run', 'site', 'country', 'domain', 'gsc', 'competitors', 'alerts')
EVERY = {'weekly': 7, 'monthly': 30}
KEEP_SNAPSHOTS = 104
MAX_KEYWORDS, MAX_COMPETITORS = 100, 3
MONITOR = 'seo-monitor'
EXTRA_TICKS = []              # the rank tracker, AI search checks and monthly reports (set by features/seoskills.py)
_loop_started = False


def _parse(s):
    try:
        return datetime.datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None


def _utc():
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(t):
    return t.isoformat(timespec='seconds')


def _key(skill, inputs):
    return hashlib.sha1(json.dumps([skill, {k: v for k, v in sorted(inputs.items()) if k != 'notes'}], ensure_ascii=False).encode()).hexdigest()[:12]


# ---------------------------------------------------------------- schedules

def schedules(S):
    return S._get(SCHEDULES, []) or []


def schedule_for(S, skill, inputs):
    k = _key(skill, inputs)
    return next((s for s in schedules(S) if s['key'] == k), None)


def set_schedule(S, login, skill, inputs, every):
    """Repeat a skill with these inputs every week or month; every='off' stops it."""
    if every not in ('off', *EVERY):
        raise ValueError('Choose off, weekly or monthly')
    if skill == MONITOR:
        raise ValueError('Tracking checks repeat from SEO skills › Tracking › Edit tracking.')
    k = _key(skill, inputs)
    with S._lock:
        rows = [s for s in schedules(S) if s['key'] != k]
        row = None
        if every != 'off':
            old = next((s for s in schedules(S) if s['key'] == k), None) or {}
            row = {'id': old.get('id') or secrets.token_hex(6), 'key': k, 'skill': skill, 'inputs': inputs, 'every': every, 'by': login,
                   'title': S.CAT.SKILLS[skill]['title'], 'target': inputs.get('url') or inputs.get('domain') or '',
                   'next': _iso(_utc() + datetime.timedelta(days=EVERY[every])), 'last': old.get('last') or '', 'error': ''}
            rows.insert(0, row)
        S._put(SCHEDULES, rows[:100])
    return row


def stop_schedule(S, sid):
    with S._lock:
        rows = schedules(S)
        if not any(r['id'] == sid for r in rows):
            raise ValueError('No such schedule')
        S._put(SCHEDULES, [r for r in rows if r['id'] != sid])


def due(S):
    now = _utc()
    return [s for s in schedules(S) if (_parse(s.get('next')) or now) <= now]


def tick(S):
    """Start the schedules that are due. Called by the loop; safe to call any time."""
    started = []
    if delivery.off():                              # a copy of a site: the original does these, and they cost money
        return started
    for s in due(S):
        try:
            if not S.CTX.can(s['by'], 'seoskills.run'):       # the person who set it up no longer may run skills: paused, said on the schedule
                raise ValueError(f'{s["by"]} can no longer run SEO skills. Turn this schedule off, or repeat the run again as someone who can.')
            run = S.start(s['by'], {'skill': s['skill'], 'inputs': s['inputs'], 'schedule': s['id']})
            nxt, err, last = _utc() + datetime.timedelta(days=EVERY[s['every']]), '', run['id']
            started.append(run['id'])
        except ValueError as e:                     # two running, the rate limit, a key removed: try again soon
            nxt, err, last = _utc() + datetime.timedelta(minutes=30), str(e)[:240], s.get('last') or ''
        with S._lock:
            rows = schedules(S)
            for r in rows:
                if r['id'] == s['id']:
                    r.update(next=_iso(nxt), error=err, last=last)
            S._put(SCHEDULES, rows)
    t = track(S)
    if t.get('every') in EVERY and (_parse(t.get('next')) or _utc()) <= _utc():
        try:
            if not S.CTX.can(t.get('by') or '', 'seoskills.run'):
                raise ValueError(f'{t.get("by") or "Nobody"} can no longer run SEO skills. Save the tracking settings again as someone who can.')
            run = start_monitor(S, t.get('by') or 'schedule')
            started.append(run['id'])
            if google_connected():
                try:
                    started.append(S.start(t.get('by') or 'schedule', {'skill': OPPS})['id'])
                except ValueError:
                    pass
        except ValueError as e:
            with S._lock:
                t = track(S)
                t.update(next=_iso(_utc() + datetime.timedelta(minutes=30)), error=str(e)[:240])
                S._put(TRACK, t)
    for f in EXTRA_TICKS:
        try:
            started += f(S) or []
        except Exception:
            import traceback
            traceback.print_exc()
    return started


def start_loop(S):
    global _loop_started
    if _loop_started:
        return
    _loop_started = True

    def loop():
        time.sleep(60)
        while True:
            try:
                tick(S)
            except Exception:
                import traceback
                traceback.print_exc()
            time.sleep(300)
    threading.Thread(target=loop, name='seoskills-schedules', daemon=True).start()


# ---------------------------------------------------------------- compare with the previous run

def previous(S, run):
    """The previous finished run of the same skill and target: the runs list is newest first, so it is after this one."""
    rows = S._get(S.RUNS, []) or []
    at = next((i for i, r in enumerate(rows) if r['id'] == run['id']), -1)
    for r in rows[at + 1:]:
        if r.get('skill') == run['skill'] and (r.get('target') or '') == (run.get('target') or '') and r.get('status') == 'done':
            return S._get(S.RUN + r['id'])
    return None


def compare(S, run):
    prev = previous(S, run)
    if not prev:
        return None
    key = lambda f: (re.sub(r'\W+', ' ', f['title'].lower()).strip(), f.get('page') or '')
    now_k = {key(f): f for f in run.get('findings') or []}
    old_k = {key(f): f for f in prev.get('findings') or []}
    return {'run': prev['id'], 'time': prev.get('finished') or prev.get('time'),
            'new': [{'title': f['title'], 'page': f.get('page') or '', 'severity': f['severity']} for k, f in now_k.items() if k not in old_k][:40],
            'gone': [{'title': f['title'], 'page': f.get('page') or '', 'severity': f['severity']} for k, f in old_k.items() if k not in now_k][:40],
            'same': sum(1 for k in now_k if k in old_k), 'cost': prev.get('cost'), 'units': prev.get('units')}


# ---------------------------------------------------------------- tracking (the seo-monitor run)

def track(S):
    return S._get(TRACK, {}) or {}


def history(S):
    """The headline numbers of every check, newest first."""
    return S._get(HISTORY, []) or []


def full(S, row):
    """One check in full (keywords, links), from its headline row."""
    return (S._get(SNAP + row['run']) or row) if row else None


def previous_check(rows, site, country, skip=None):
    """The newest check of the same site and market (another site's check is never compared)."""
    return next((r for r in rows if r.get('site') == site and r.get('country') == country and r.get('run') != skip), None)


def _lines(v, n, rx=None):
    rows = v if isinstance(v, list) else str(v or '').replace(',', '\n').split('\n')
    out = []
    for x in rows:
        x = re.sub(r'\s+', ' ', str(x)).strip()[:120]
        if rx:
            x = re.sub(r'^https?://', '', x.lower()).split('/')[0].removeprefix('www.')
            if not re.fullmatch(rx, x):
                continue
        if x and x.lower() not in {o.lower() for o in out}:
            out.append(x)
    return out[:n]


def save_track(S, login, b):
    domain = _lines([b.get('domain') or S.site_domain()], 1, r'[a-z0-9.-]+\.[a-z]{2,}')
    if not domain:
        raise ValueError('Give the website to track, such as example.com.')
    every = b.get('every') if b.get('every') in ('off', *EVERY) else 'weekly'
    country = (str(b.get('country') or S.conf()['country']).lower()[:2]) or 'us'
    if not re.fullmatch(r'[a-z]{2}', country):
        raise ValueError('The country is two letters, such as us, gb or in.')
    with S._lock:
        old = track(S)
        t = {'domain': domain[0], 'country': country, 'keywords': _lines(b.get('keywords'), MAX_KEYWORDS),
             'competitors': [c for c in _lines(b.get('competitors'), MAX_COMPETITORS + 1, r'[a-z0-9.-]+\.[a-z]{2,}') if c != domain[0]][:MAX_COMPETITORS],
             'every': every, 'by': login, 'next': old.get('next') if every != 'off' and old.get('every') == every and old.get('next') else
             (_iso(_utc() + datetime.timedelta(days=EVERY[every])) if every != 'off' else ''), 'error': ''}
        S._put(TRACK, t)
    return t


def monitor_inputs(t):
    return {'domain': t['domain'], 'country': t['country'], 'keywords': '\n'.join(t.get('keywords') or []),
            'competitors': '\n'.join(t.get('competitors') or [])}


def start_monitor(S, login):
    t = track(S)
    if not t.get('domain'):
        raise ValueError('Set up tracking first: the website, its market and the keywords.')
    with S._lock:
        if any(r.get('skill') == MONITOR and r.get('status') == 'running' for r in S._get(S.RUNS, []) or []):
            raise ValueError('A tracking check is running already.')
        run = S.start(login, {'skill': MONITOR, 'inputs': monitor_inputs(t)})
    with S._lock:
        t = track(S)
        if t.get('every') in EVERY:
            t['next'] = _iso(_utc() + datetime.timedelta(days=EVERY[t['every']]))
        t['error'], t['last'] = '', run['id']
        S._put(TRACK, t)
    return run


METRICS_TOOL = {
    'name': 'report_metrics',
    'description': 'Report the tracked numbers of this check, once, after fetching them. Numbers exactly as SE Ranking returned them; null when not fetched.',
    'input_schema': {'type': 'object', 'properties': {
        'domain': {'type': 'object', 'properties': {k: {'type': ['number', 'null']} for k in ('traffic', 'keywords', 'top3', 'top10', 'authority', 'backlinks', 'refDomains', 'trafficCost')}},
        'keywords': {'type': 'array', 'description': 'The tracked keywords (position null when the site does not rank in the top 100), then the domain\'s top keywords by traffic.', 'items': {'type': 'object', 'properties': {
            'keyword': {'type': 'string'}, 'position': {'type': ['integer', 'null']}, 'url': {'type': 'string'}, 'volume': {'type': ['integer', 'null']},
            'difficulty': {'type': ['integer', 'null']}, 'traffic': {'type': ['number', 'null']}, 'tracked': {'type': 'boolean'}}, 'required': ['keyword']}},
        'competitors': {'type': 'array', 'items': {'type': 'object', 'properties': {'domain': {'type': 'string'}, **{k: {'type': ['number', 'null']} for k in ('traffic', 'keywords', 'top10', 'authority', 'backlinks', 'refDomains')}}, 'required': ['domain']}},
        'search_console': {'type': 'object', 'description': 'Last 28 days from Search Console, when it is connected', 'properties': {k: {'type': ['number', 'null']} for k in ('clicks', 'impressions', 'ctr', 'position')}},
        'links': {'type': 'object', 'description': 'Referring domains gained and lost recently (newest first, at most 20 each)', 'properties': {
            k: {'type': 'array', 'items': {'type': 'object', 'properties': {'domain': {'type': 'string'}, 'authority': {'type': ['number', 'null']}, 'date': {'type': 'string'}}, 'required': ['domain']}}
            for k in ('newDomains', 'lostDomains')}}},
        'required': ['domain', 'keywords']}}


def monitor_prompt(S, run):
    i = run['inputs']
    prev = full(S, previous_check(history(S), i.get('domain'), i.get('country')))
    old = ''
    if prev:
        rows = [f'{k}: {v.get("position") if v.get("position") is not None else "not in top 100"} ({v.get("url") or "-"})' for k, v in list((prev.get('keywords') or {}).items())[:60]]
        old = f'\nThe previous check ({prev["time"][:10]}) had these positions:\n' + '\n'.join(rows) + '\n'
    t = track(S)
    tracked = t.get('keywords') if t.get('domain') == i.get('domain') else [x for x in i.get('keywords', '').split('\n') if x.strip()]
    kws = '; '.join(tracked or []) or '(none: report the top keywords only)'
    comps = i.get('competitors', '').replace('\n', '; ') or '(none)'
    return f"""Check the search performance of {i['domain']} in the {i.get('country', 'us').upper()} market. This is a tracking check, repeated on a schedule: be quick and cheap.

1. DATA_getSubscription once, to know the credits.
2. The domain's headline numbers: organic traffic, ranking keywords, how many in the top 3 and top 10, authority, backlinks and referring domains (the domain overview and backlinks summary tools).
3. The domain's top 100 keywords by traffic with position, URL, volume and difficulty (the domain keywords tool, filtered to this market, limit 100). Tracked keywords: {kws}. A tracked keyword that is not among them has position null; do not spend a separate call per keyword unless there are fewer than 10 of them.
4. Competitors: {comps}. For each: the same headline numbers (overview and backlinks summary only).
5. Links: referring domains gained and lost recently (the new and lost referring domains list, limit 20 each, newest first), with their authority.
6. If google_search_console is available: totals for the last 28 days (by date, then sum).
7. Call report_metrics once with everything.
8. Pages of {i['domain']} that lost positions since the previous check, or tracked keywords ranking on a weak page: call report_findings with the on-page fix for each (title, headings, content gaps, internal links), with the keyword and the change as evidence.
9. Save REPORT.md: the headline numbers and their change, the biggest winners and losers, links gained and lost, what competitors gained, and the 5 things to do next.
{old}"""


def metrics_from(args):
    def num(v):
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    d = args.get('domain') if isinstance(args.get('domain'), dict) else {}
    kws = {}
    for k in args.get('keywords') or []:
        if not isinstance(k, dict) or not str(k.get('keyword') or '').strip():
            continue
        name = re.sub(r'\s+', ' ', str(k['keyword'])).strip()[:120]
        pos = k.get('position')
        pos = int(pos) if isinstance(pos, (int, float)) and not isinstance(pos, bool) and float(pos).is_integer() else None
        kws.setdefault(name.lower(), {'keyword': name, 'position': pos if pos is not None and 0 < pos <= 200 else None,
                                      'url': str(k.get('url') or '')[:200], 'volume': num(k.get('volume')), 'difficulty': num(k.get('difficulty')),
                                      'traffic': num(k.get('traffic')), 'tracked': bool(k.get('tracked'))})
        if len(kws) >= 300:
            break
    comps = [{'domain': str(c.get('domain'))[:120], **{x: num(c.get(x)) for x in ('traffic', 'keywords', 'top10', 'authority', 'backlinks', 'refDomains')}}
             for c in args.get('competitors') or [] if isinstance(c, dict) and c.get('domain')][:MAX_COMPETITORS]
    gsc = args.get('search_console') if isinstance(args.get('search_console'), dict) else {}
    lk = args.get('links') if isinstance(args.get('links'), dict) else {}
    links = {k: [{'domain': re.sub(r'^https?://', '', str(x.get('domain')))[:120], 'authority': num(x.get('authority')), 'date': str(x.get('date') or '')[:10]}
                 for x in (lk.get(k) or []) if isinstance(x, dict) and x.get('domain')][:20] for k in ('newDomains', 'lostDomains')}
    return {'domain': {x: num(d.get(x)) for x in ('traffic', 'keywords', 'top3', 'top10', 'authority', 'backlinks', 'refDomains', 'trafficCost')},
            'keywords': kws, 'competitors': comps, 'gsc': {x: num(gsc.get(x)) for x in ('clicks', 'impressions', 'ctr', 'position')}, 'links': links}


def snapshot(S, run, metrics):
    """Keep a finished check, and say what moved."""
    t = track(S)
    tracked = {k.lower() for k in t.get('keywords') or []}
    for k, v in metrics['keywords'].items():
        v['tracked'] = v['tracked'] or k in tracked
    snap = {'time': run.get('finished') or S._now(), 'run': run['id'], 'site': run['inputs'].get('domain'), 'country': run['inputs'].get('country'), **metrics}
    with S._lock:
        rows = history(S)
        prev = full(S, previous_check(rows, snap['site'], snap['country']))
        moves = movers(snap, prev)
        snap['alerts'] = alerts(snap, prev, moves)
        S._put(SNAP + snap['run'], snap)
        rows.insert(0, {k: snap.get(k) for k in LIGHT})
        for old in rows[KEEP_SNAPSHOTS:]:
            S.store.backend.delete(SNAP + old['run'])
        S._put(HISTORY, rows[:KEEP_SNAPSHOTS])
    run['tracking'] = {'moves': {k: len(v) for k, v in moves.items()}, 'alerts': len(snap['alerts'])}
    lost = [x for x in (metrics.get('links') or {}).get('lostDomains', []) if (x.get('authority') or 0) >= 10][:10]
    if lost:                                    # each lost link is a task: ask for it back
        have = {t['title'] for t in run.get('tasks') or []}
        run['tasks'] = (run.get('tasks') or []) + [
            {'id': 't' + secrets.token_hex(4), 'title': f'Ask {x["domain"]} to link to you again', 'status': 'open',
             'detail': f'It linked to you{" until " + x["date"] if x.get("date") else ""} (authority {x["authority"]:.0f}). Find the page that linked, check whether your page moved, and ask its owner to restore the link.',
             'link': 'https://' + x['domain'] + '/' if re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,}', x['domain'].lower()) else ''}
            for x in lost if f'Ask {x["domain"]} to link to you again' not in have]
    if snap['alerts']:
        try:
            from . import health
            health.notify('seo_skill_done', snap['alerts'][0]['title'] if len(snap['alerts']) == 1 else f'{len(snap["alerts"])} search changes need a look',
                          '; '.join(a['title'] for a in snap['alerts'][:5])[:300], '/admin/seoskills/tracking')
        except Exception:
            pass
    return snap


def alerts(now, before, moves):
    """What changed enough to tell the owner: each with the button that answers it."""
    if not before:
        return []
    out = []
    d, o = now.get('domain') or {}, before.get('domain') or {}

    def fell(k, pct, least):
        a, b = o.get(k), d.get(k)
        return a is not None and b is not None and a - b >= least and (a - b) >= a * pct

    lost10 = [m for m in moves['down'] if (m['before'] or 999) <= 10 < (m['now'] or 999)] + [m for m in moves['lost'] if (m['before'] or 999) <= 10]
    if lost10:
        out.append({'kind': 'keywords', 'title': f'{len(lost10)} keyword{"s" if len(lost10) != 1 else ""} left page one',
                    'detail': '; '.join(f'{m["keyword"]}: {m["before"]} → {m["now"] or "out"}' for m in lost10[:5]), 'action': 'fix'})
    if fell('traffic', 0.2, 50):
        out.append({'kind': 'traffic', 'title': f'Visits from search fell {round((o["traffic"] - d["traffic"]) / o["traffic"] * 100)}%',
                    'detail': f'{round(o["traffic"]):,} → {round(d["traffic"]):,} a month', 'action': 'fix'})
    if fell('refDomains', 0.03, 5):
        out.append({'kind': 'links', 'title': f'{round(o["refDomains"] - d["refDomains"])} sites stopped linking to you',
                    'detail': ', '.join(x['domain'] for x in (now.get('links') or {}).get('lostDomains', [])[:5]) or 'See the links card', 'action': 'links'})
    if fell('authority', 0, 2):
        out.append({'kind': 'authority', 'title': f'Site authority fell from {round(o["authority"])} to {round(d["authority"])}', 'detail': 'Usually follows lost links.', 'action': 'links'})
    g, go_ = now.get('gsc') or {}, before.get('gsc') or {}
    if go_.get('clicks') and g.get('clicks') is not None and go_['clicks'] - g['clicks'] >= 20 and g['clicks'] <= go_['clicks'] * 0.8:
        out.append({'kind': 'gsc', 'title': f'Search Console clicks fell {round((go_["clicks"] - g["clicks"]) / go_["clicks"] * 100)}%',
                    'detail': f'{round(go_["clicks"]):,} → {round(g["clicks"]):,} in 28 days', 'action': 'opps'})
    prev_c = {c['domain']: c for c in before.get('competitors') or []}
    for c in now.get('competitors') or []:
        p = prev_c.get(c['domain']) or {}
        if p.get('traffic') and c.get('traffic') and c['traffic'] >= p['traffic'] * 1.2 and c['traffic'] - p['traffic'] >= 100:
            out.append({'kind': 'competitor', 'title': f'{c["domain"]} grew its search visits {round((c["traffic"] - p["traffic"]) / p["traffic"] * 100)}%',
                        'detail': f'{round(p["traffic"]):,} → {round(c["traffic"]):,} visits a month', 'action': 'gap', 'domain': c['domain']})
    return out


def movers(now, before):
    out = {'up': [], 'down': [], 'new': [], 'lost': []}
    if not before:
        return out
    old = before.get('keywords') or {}
    for k, v in (now.get('keywords') or {}).items():
        o = old.get(k)
        a, b = (o or {}).get('position'), v.get('position')
        row = {'keyword': v['keyword'], 'before': a, 'now': b, 'url': v.get('url') or '', 'volume': v.get('volume')}
        if b is not None and a is None and (o is not None or old):
            out['new'].append(row)              # entered the top 100, or a keyword the last check did not have
        elif a is not None and b is None:
            out['lost'].append(row)             # reported with no position: out of the top 100
        elif a is not None and b is not None and a != b:
            out['up' if b < a else 'down'].append(row)
    for k, o in old.items():                    # missing from this check: lost only when tracked (always reported); else it just left the top-100-by-traffic list
        if k not in (now.get('keywords') or {}) and o.get('position') is not None and o.get('tracked'):
            out['lost'].append({'keyword': o['keyword'], 'before': o['position'], 'now': None, 'url': o.get('url') or '', 'volume': o.get('volume')})
    out['up'].sort(key=lambda m: m['now'] - m['before'])
    out['down'].sort(key=lambda m: m['before'] - m['now'])
    return out


def tracking_view(S):
    t, rows = track(S), history(S)
    latest = full(S, rows[0]) if rows else None
    prev = full(S, previous_check(rows[1:], latest.get('site'), latest.get('country'))) if latest else None
    same = [r for r in rows if latest and r.get('site') == latest.get('site') and r.get('country') == latest.get('country')]
    running = next((r for r in S._get(S.RUNS, []) or [] if r.get('skill') == MONITOR and r.get('status') == 'running'), None)
    last_run = next((r for r in S._get(S.RUNS, []) or [] if r.get('skill') == MONITOR), None)
    trend = [{'time': r['time'], **{k: (r.get('domain') or {}).get(k) for k in ('traffic', 'keywords', 'top3', 'top10', 'authority', 'refDomains', 'backlinks')}}
             for r in reversed(same[:52])]
    return {'track': t, 'latest': latest, 'previous': {'time': prev['time'], 'domain': prev.get('domain'), 'competitors': prev.get('competitors')} if prev else None,
            'movers': movers(latest, prev) if latest else None, 'trend': trend,
            'running': running['id'] if running else '', 'lastRun': last_run, 'checks': len(rows),
            'opps': next((r for r in S._get(S.RUNS, []) or [] if r.get('skill') == OPPS), None), 'google': google_connected()}


# ---------------------------------------------------------------- Search Console opportunities (no Claude, no SE Ranking credits)

OPPS = 'gsc-opportunities'
CTR_AT = {1: 0.28, 2: 0.15, 3: 0.10, 4: 0.07, 5: 0.05}       # a usual click rate at each position: below half of it is low


def _opps_findings(S, G):
    """Pages with keywords just off page one, pages searchers see but skip, two pages fighting for one search, pages losing
    clicks. Each is a finding on the page, so Fix writes the edit."""
    prop = G.chosen_property()
    a, b, _ = G.date_range('28d')
    pa, pb = a - datetime.timedelta(days=28), a - datetime.timedelta(days=1)
    pq = G.query(prop, a, b, ['page', 'query'], 5000)
    now_pages = {r['keys'][0]: r for r in G.query(prop, a, b, ['page'], 1000)}
    old_pages = {r['keys'][0]: r for r in G.query(prop, pa, pb, ['page'], 1000)}
    by_page, by_query = {}, {}
    for r in pq:
        if len(r['keys']) < 2:
            continue
        page, q = r['keys']
        path = S.own_path(page)
        if path is None:
            continue
        row = {'q': q, 'path': path, 'clicks': int(r['clicks']), 'impr': int(r['impressions']), 'ctr': r['ctr'], 'pos': round(r['position'], 1)}
        by_page.setdefault(path, []).append(row)
        by_query.setdefault(q, []).append(row)
    out, sections = [], {'striking': [], 'ctr': [], 'cannibal': [], 'decay': []}

    def add(kind, title, path, sev, problem, fix, evidence, rows):
        out.append({'title': title[:160], 'severity': sev, 'category': 'seo', 'page': path, 'problem': problem, 'fix': fix, 'evidence': evidence[:800], 'autofix': True})
        sections[kind].append((path, rows))

    for path, rows in by_page.items():
        near = sorted([r for r in rows if 4 <= r['pos'] <= 20 and r['impr'] >= 30], key=lambda r: -r['impr'])[:6]
        if near:
            tot = sum(r['impr'] for r in near)
            add('striking', f'{len(near)} search{"es are" if len(near) != 1 else " is"} close to page one', path, 'high' if tot >= 1000 else 'medium',
                f'This page shows up at positions 4 to 20 for searches with {tot:,} impressions in 28 days. A small lift moves them onto page one or into the top 3.',
                'Work these searches into the title, the main heading, a subheading and the text where they fit naturally, and answer each one clearly: '
                + '; '.join(f'"{r["q"]}"' for r in near) + '.',
                '\n'.join(f'{r["q"]}: position {r["pos"]}, {r["impr"]} impressions, {r["clicks"]} clicks' for r in near), near)
        low = sorted([r for r in rows if r['pos'] <= 5 and r['impr'] >= 100 and r['ctr'] < CTR_AT.get(max(1, round(r['pos'])), 0.05) / 2], key=lambda r: -r['impr'])[:4]
        if low:
            add('ctr', 'Searchers see this page but rarely click', path, 'high',
                f'It ranks in the top 5 but gets well under the usual share of clicks for {len(low)} search{"es" if len(low) > 1 else ""}. The title and description in results do not match what people look for.',
                'Rewrite the page title (under 60 characters) and the meta description (under 155 characters) to answer: ' + '; '.join(f'"{r["q"]}"' for r in low) + '.',
                '\n'.join(f'{r["q"]}: position {r["pos"]}, {r["impr"]} impressions, click rate {r["ctr"] * 100:.1f}%' for r in low), low)
    for q, rows in by_query.items():
        tot = sum(r['impr'] for r in rows)
        rivals = sorted([r for r in rows if r['impr'] >= max(30, tot * 0.15)], key=lambda r: (r['pos'], -r['impr']))
        if len(rivals) >= 2 and tot >= 80:
            main, weak = rivals[0], rivals[1]
            add('cannibal', f'Two pages compete for "{q}"', weak['path'], 'medium',
                f'Search engines switch between {main["path"]} (position {main["pos"]}) and this page (position {weak["pos"]}) for "{q}", so neither ranks as well as one would.',
                f'Make {main["path"]} the page for "{q}": on this page, add a link to {main["path"]} with "{q}" as the link text, and take "{q}" out of this page\'s title and main heading.',
                '\n'.join(f'{r["path"]}: position {r["pos"]}, {r["impr"]} impressions' for r in rivals[:4]), rivals[:4])
    for page, r in now_pages.items():
        o = old_pages.get(page)
        path = S.own_path(page)
        if not o or path is None or o['clicks'] < 20 or r['clicks'] > o['clicks'] * 0.7:
            continue
        top = sorted(by_page.get(path, []), key=lambda x: -x['impr'])[:5]
        add('decay', f'Clicks fell from {int(o["clicks"])} to {int(r["clicks"])}', path, 'high' if o['clicks'] >= 100 else 'medium',
            'This page lost a third or more of its search clicks against the 28 days before. Pages often fade when their facts age or competitors answer better.',
            'Refresh the page: update dates, numbers and examples, add what people search for now and answer it near the top'
            + (': ' + '; '.join(f'"{x["q"]}"' for x in top) if top else '') + '.',
            f'Clicks {int(o["clicks"])} -> {int(r["clicks"])}; impressions {int(o["impressions"])} -> {int(r["impressions"])}', top)
    out.sort(key=lambda f: ('critical', 'high', 'medium', 'low').index(f['severity']))
    return out[:S.MAX_FINDINGS], sections, (a, b)


def _opps_report(sections, a, b, n):
    names = {'striking': 'Close to page one', 'ctr': 'Seen but not clicked', 'cannibal': 'Two pages, one search', 'decay': 'Losing clicks'}
    lines = [f'# Search Console opportunities', '', f'{a.isoformat()} to {b.isoformat()} (28 days). {n} pages to improve.', '']
    for k, rows in sections.items():
        lines += [f'## {names[k]} ({len(rows)})', '']
        if not rows:
            lines += ['Nothing found.', '']
            continue
        lines += ['| Page | Searches |', '|---|---|']
        for path, qs in rows[:30]:
            lines.append(f'| {path} | ' + '; '.join(f'{q["q"]} ({q["pos"]})' if 'pos' in q else q.get('q', '') for q in qs[:5]).replace('|', '/') + ' |')
        lines.append('')
    return '\n'.join(lines)


def opportunities_job(S, rid, job):
    from . import _webmaster_google as G
    run = S._get(S.RUN + rid)
    try:
        job.step('Reading Search Console', 1, 2)
        findings, sections, (a, b) = _opps_findings(S, G)
        from . import _seo_act as ACT
        run['findings'] = ACT.normalize_findings(S, findings)
        report = _opps_report(sections, a, b, len({f['page'] for f in findings}))
        S._put(S.FILE + rid + '/0', report)
        run['files'] = [{'n': 0, 'path': 'REPORT.md', 'bytes': len(report.encode('utf-8'))}]
        run['main'] = 'REPORT.md'
        run['summary'] = (f'Found {len(run["findings"])} things to improve on {len({f["page"] for f in run["findings"]})} pages from 28 days of Search Console data: '
                          f'{len(sections["striking"])} pages close to page one, {len(sections["ctr"])} seen but not clicked, '
                          f'{len(sections["cannibal"])} searches where two pages compete and {len(sections["decay"])} pages losing clicks.')
        run['status'], run['cost'], run['units'] = 'done', 0, 0
    except Exception as e:
        run['status'], run['error'] = 'failed', str(e)[:300] or e.__class__.__name__
    run['finished'] = S._now()
    run['stage'] = 'Done'
    if run['status'] == 'done':
        run['compare'] = compare(S, run)
    S._put(S.RUN + rid, run)
    S._index(run)
    return {'run': rid, 'status': run['status'], 'findings': len(run.get('findings') or [])}


def google_connected():
    try:
        from . import _webmaster_google as G
        return bool(G.connected())
    except Exception:
        return False
