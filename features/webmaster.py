"""Search engines for the Website Health & Growth centre: Google Search Console, PageSpeed Insights, Bing Webmaster Tools,
IndexNow and a registry for other engines. Real data only: nothing here invents a number, and "submitted" never means "indexed".

Screens (admin/health/google.js, submit.js, connections.js) at /admin/health/google, /admin/health/submit, /admin/health/connections.
Parts: _webmaster_google.py (OAuth + Search Console), _webmaster_psi.py (PageSpeed), _webmaster_engines.py (Bing, IndexNow,
provider registry), _webmaster_net.py (SSRF-safe fetching, JSON calls), _webmaster_state.py (what is stored).

For the health core (and any other feature):

    from features.webmaster import run_pagespeed
    res = run_pagespeed('https://www.example.com/about/', 'mobile')     # or 'desktop'; raises WMError on failure

    res = {
      'url', 'finalUrl', 'strategy', 'time', 'seconds', 'lighthouseVersion', 'withKey',
      'categories': {'performance'|'accessibility'|'best-practices'|'seo': {'name', 'score': 0-100|None,
                     'rating': 'good'|'needs-improvement'|'poor'|''}},          # Lighthouse lab scores (90+ good, 50-89, <50)
      'field': {'source': 'page'|'origin'|None,                                 # CrUX: this page, else the whole origin
                'page'|'origin': None | {'overall', 'metrics': {'lcp'|'inp'|'cls'|'fcp'|'ttfb': {'p75', 'rating', 'distributions'}}}},
                                                                                 # None = not enough field data. Lab never fills in.
      'lab': {'lcp'|'cls'|'tbt'|'fcp'|'si': {'value', 'display', 'rating'}},    # Lighthouse lab values (ms; CLS unitless)
      'metrics': {'lcp'|'inp'|'cls'|'fcp'|'ttfb'|'tbt': {'name', 'short', 'target', 'means', 'field', 'fieldSource', 'lab',
                  'improve': [{'id', 'title', 'display'}], 'core'}},              # what it means and how to improve, from failing audits
      'audits': [{'id', 'title', 'description', 'score', 'display', 'group', 'savingsMs', 'items'}],   # failing Lighthouse audits
      'mobile': [{'id': 'viewport'|'tap-targets'|'font-size', 'present', 'passed', 'title', ...}],     # present False: not in this Lighthouse version
      'runWarnings': [...],
    }
    save_pagespeed(res)            keeps it as a snapshot for trends (webmaster/psi)

Permissions: webmaster.view (see), webmaster.manage (submit pages and sitemaps, inspect URLs, run PageSpeed),
webmaster.connect (connect and disconnect Google, Bing, PageSpeed and IndexNow keys). Owners and admins have all three.
"""
import json
import re
import threading

from features import _webmaster_engines as eng
from features import _webmaster_google as g
from features import _webmaster_psi as psi
from features import _webmaster_state as st
from features._webmaster_state import WMError

PERMS = {
    'webmaster.view': 'See search performance, indexing and speed from Google, Bing and PageSpeed',
    'webmaster.manage': 'Submit pages and sitemaps to search engines, check URLs in Google and run PageSpeed',
    'webmaster.connect': 'Connect and disconnect Google Search Console, Bing, PageSpeed and IndexNow',
}
ROLE_PERMS = {'editor': {'webmaster.view', 'webmaster.manage'}, 'designer': {'webmaster.view'}, 'reviewer': {'webmaster.view'}}

run_pagespeed = psi.run_pagespeed
save_pagespeed = psi.save
register_provider = eng.register
WMError = WMError

_HEALTH_LAB = {'lcp': 'largest-contentful-paint', 'cls': 'cumulative-layout-shift', 'tbt': 'total-blocking-time',
               'fcp': 'first-contentful-paint', 'si': 'speed-index'}


def pagespeed_connected():
    """For features/health.py: audits run PageSpeed only once a PageSpeed API key is saved (Connections), because
    Google's shared keyless quota runs out quickly when an audit tests several pages."""
    return bool(st.secret('PAGESPEED_API_KEY'))


def health_pagespeed(url, strategy):
    """For features/health.py: run_pagespeed() in the shape seo.pagespeed() returns
    ({url, strategy, time, scores, metrics: display strings by Lighthouse audit id, opportunities}). The result is also
    kept as a snapshot, so audits add to the speed trend on Google insights. Raises ValueError when PageSpeed fails."""
    try:
        r = psi.run_pagespeed(url, strategy)
    except WMError as e:
        raise ValueError(str(e))
    try:
        psi.save(r)
    except Exception:
        pass
    return {'url': url, 'strategy': r['strategy'], 'time': r['time'],
            'scores': {c: r['categories'][c]['score'] for c in psi.CATEGORIES},
            'metrics': {aid: (r['lab'].get(k) or {}).get('display', '') for k, aid in _HEALTH_LAB.items()},
            'opportunities': [{'id': a['id'], 'title': a['title'], 'display': a.get('display', ''), 'savingMs': a.get('savingsMs') or 0,
                               'score': a.get('score')} for a in r['audits'] if a.get('group') == 'performance'][:10],
            'field': r['field']['source']}


def _route(fn):
    def wrapped(h, login):
        try:
            return fn(h, login)
        except WMError as e:
            return h.json({'error': str(e), 'code': e.code}, e.status)
    wrapped.__name__ = fn.__name__
    return wrapped


# ---------------------------------------------------------------- connections

def _psi_status():
    s = st.state()['psi']
    key = bool(st.secret('PAGESPEED_API_KEY'))
    return {'configured': True, 'hasKey': key, 'keyLast4': st.last4('PAGESPEED_API_KEY') if key else '',
            'lastSuccess': s.get('lastSuccess', ''), 'lastError': s.get('lastError', ''),
            'note': 'Works without a key at a low shared quota. A key (Google Cloud, PageSpeed Insights API) gives 25,000 checks a day.'}


def _ai_status():
    from features import ai
    return {'configured': ai.configured(), 'model': ai.model() if ai.configured() else '', 'settings': '/admin/settings'}


def get_status(h, login):
    gs = g.status()
    gs['redirectUri'] = g.redirect_uri(h)
    h.json({'google': gs, 'psi': _psi_status(), 'bing': eng.bing_status(), 'indexnow': eng.indexnow_status(), 'ai': _ai_status(),
            'providers': eng.providers_public(), 'siteUrl': st.live_url(), 'hosts': sorted(st.site_hosts()),
            'can': {'manage': h_can(login, 'webmaster.manage'), 'connect': h_can(login, 'webmaster.connect'),
                    'settings': h_can(login, 'settings.manage'), 'ai': h_can(login, 'ai.use')}})


def h_can(login, perm):
    return st.CTX.can(login, perm)


def get_google_connect(h, login):
    q = h.query()
    try:
        g.start(h, login, upgrade=q.get('upgrade') == '1', nxt=q.get('next', ''))
    except WMError as e:
        import urllib.parse
        h.redirect('/admin/health/connections?' + urllib.parse.urlencode({'google_error': str(e)}))


def google_oauth_callback(h):
    """server.py hands /api/auth/google/callback here when the state starts with "wm." (Search Console, not sign-in)."""
    return g.callback(h)


@_route
def post_google_disconnect(h, login):
    h.json(g.disconnect(login))


@_route
def get_google_sites(h, login):
    h.json({'sites': g.list_sites(), 'property': st.settings()['google'].get('property', ''), 'hosts': sorted(st.site_hosts())})


@_route
def post_google_property(h, login):
    b = h.body_json()
    h.json({'ok': True, 'property': g.set_property(str(b.get('siteUrl') or ''))})


def _range_args(h):
    q = h.query()
    rng = q.get('range', '28d')
    if rng not in g.RANGES and rng != 'custom':
        rng = '28d'
    kind = q.get('type', 'web') if q.get('type') in ('web', 'image', 'video', 'news') else 'web'
    return rng, q.get('start', ''), q.get('end', ''), kind


@_route
def get_google_performance(h, login):
    rng, a, b, kind = _range_args(h)
    h.json(g.performance(rng, a, b, kind))


@_route
def get_google_table(h, login):
    rng, a, b, kind = _range_args(h)
    h.json(g.table(h.query().get('dimension', 'page'), rng, a, b, kind))


@_route
def get_google_sitemaps(h, login):
    h.json(g.sitemaps())


@_route
def post_google_sitemaps_submit(h, login):
    res = g.submit_sitemap(h.body_json().get('path', ''), login)
    st.notify('submission_completed', 'Sitemap submitted to Google', res['path'], '/admin/health/submit')
    h.json(res)


@_route
def post_google_inspect(h, login):
    h.json(g.inspect(h.body_json().get('page', ''), login))


@_route
def get_google_inspections(h, login):
    h.json(st.get('webmaster/inspections', {}) or {})


# ---------------------------------------------------------------- PageSpeed

@_route
def post_pagespeed(h, login):
    b = h.body_json()
    url = st.url_for(b.get('page') or '/')
    if not st.belongs_to_site(url):
        raise WMError('PageSpeed checks only this site’s own pages')
    strategies = [s for s in (b.get('strategies') or ['mobile', 'desktop']) if s in ('mobile', 'desktop')] or ['mobile']
    results, errors = {}, {}

    def one(s):
        try:
            results[s] = psi.run_pagespeed(url, s)
        except WMError as e:
            errors[s] = {'error': str(e), 'code': e.code, 'status': e.status}
    threads = [threading.Thread(target=one, args=(s,)) for s in strategies]
    [t.start() for t in threads]
    [t.join() for t in threads]
    for r in results.values():
        psi.save(r)
    if not results:
        first = next(iter(errors.values()))
        return h.json({'error': first['error'], 'code': first['code']}, first['status'])
    h.json({'url': url, 'address': st.address_of(url), 'results': results, 'errors': errors})


@_route
def get_pagespeed(h, login):
    addr = h.query().get('page')
    if addr:
        h.json({'address': addr, **psi.latest(addr if addr.startswith('/') else '/' + addr)})
    else:
        allp = psi.latest()
        h.json({k: {'history': v.get('history', [])[:1]} for k, v in allp.items()})


@_route
def post_psi_key(h, login):
    b = h.body_json()
    if b.get('remove'):
        if 'PAGESPEED_API_KEY' in st.CTX.store.secret_status():
            st.CTX.store.set_secret('PAGESPEED_API_KEY', None)
        return h.json({'ok': True, **_psi_status()})
    v = str(b.get('key') or '').strip()
    if not re.fullmatch(r'[A-Za-z0-9_\-]{20,80}', v):
        raise WMError('That does not look like a Google API key (it usually starts with AIza).')
    st.CTX.store.set_secret('PAGESPEED_API_KEY', v)
    h.json({'ok': True, **_psi_status()})


# ---------------------------------------------------------------- Bing

@_route
def get_bing(h, login):
    h.json({'status': eng.bing_status(), 'overview': eng.bing_overview() if eng.bing_key() else None})


@_route
def post_bing_key(h, login):
    b = h.body_json()
    if b.get('remove'):
        return h.json(eng.bing_remove(login))
    h.json(eng.bing_set_key(b.get('key'), login))


@_route
def post_bing_site(h, login):
    h.json(eng.bing_add_site(login))


@_route
def post_bing_verify(h, login):
    h.json(eng.bing_verify())


@_route
def post_bing_sitemap(h, login):
    res = eng.bing_submit_sitemap(login, str(h.body_json().get('feed') or ''))
    st.notify('submission_completed', 'Sitemap submitted to Bing', res['feed'], '/admin/health/submit')
    h.json(res)


@_route
def post_bing_submit(h, login):
    urls = _urls_from(h.body_json())
    res = eng.bing_submit_urls(urls, login)
    st.notify('submission_completed', 'Pages submitted to Bing', res['message'], '/admin/health/submit')
    h.json(res)


# ---------------------------------------------------------------- IndexNow

@_route
def get_indexnow(h, login):
    h.json({**eng.indexnow_status(), 'history': st.history('indexnow', 50)})


@_route
def post_indexnow_key(h, login):
    action = h.body_json().get('action')
    if action not in ('generate', 'rotate'):
        raise WMError('Choose generate or rotate')
    h.json(eng.indexnow_key(action))


@_route
def post_indexnow_settings(h, login):
    b = h.body_json()
    if 'enabled' in b:
        eng.indexnow_enable(bool(b['enabled']))
    h.json(eng.indexnow_status())


@_route
def post_indexnow_verify(h, login):
    h.json(eng.verify_key_file())


def _urls_from(b):
    """{urls: [...]} full URLs of this site, {pages: ['/about', ...]} addresses, or {all: true} every live page."""
    if b.get('all'):
        rows = st.page_rows()
        if not st.live_url():
            raise WMError('Set the site address in Settings first.', code='no_site_url')
        return [r['url'] for r in rows]
    out = []
    pages = (b.get('pages') or [])[:eng.INDEXNOW_BATCH]
    known = {r['address'] for r in st.page_rows()} if pages else set()
    unknown = [str(p) for p in pages if '/' + str(p).strip().strip('/') not in known and str(p).strip() not in known]
    if unknown:
        raise WMError(f'Not a page of this site: {", ".join(unknown[:5])}', code='unknown_page')
    for p in pages:
        out.append(st.url_for(p))
    for u in (b.get('urls') or [])[:eng.INDEXNOW_BATCH]:
        u = str(u).strip()
        if u:
            out.append(st.url_for(u))
    if not out:
        raise WMError('Choose at least one page')
    return out


@_route
def post_indexnow_submit(h, login):
    urls = _urls_from(h.body_json())
    entries = eng.indexnow_submit(urls, by=login)
    oks = [e for e in entries if e['ok']]
    if oks:
        st.notify('submission_completed', 'Pages submitted to IndexNow', f'{eng._addresses(sum(e["count"] for e in oks))}. Submitted is not the same as indexed.', '/admin/health/submit')
    h.json({'entries': entries, 'ok': bool(oks) and len(oks) == len(entries)})


# ---------------------------------------------------------------- history, pages, test, providers

@_route
def get_history(h, login):
    h.json({'history': st.history(h.query().get('provider') or None, 200)})


@_route
def get_pages(h, login):
    rows = st.page_rows()
    ins = st.get('webmaster/inspections', {}) or {}
    speed = psi.latest()
    for r in rows:
        i = ins.get(r['address'])
        r['inspection'] = {k: i.get(k) for k in ('verdict', 'coverageState', 'time', 'indexed')} if i else None
        sp = (speed.get(r['address']) or {}).get('history') or []
        r['pagespeed'] = sp[0] if sp else None
        r.pop('rel', None)                      # pages are named by their address, never by file
    h.json({'pages': rows, 'siteUrl': st.live_url()})


@_route
def post_test(h, login):
    what = h.body_json().get('provider')
    if what == 'google':
        return h.json(g.test())
    if what == 'bing':
        return h.json(eng.bing_test())
    if what == 'indexnow':
        r = eng.verify_key_file()
        return h.json({'ok': r['ok'], 'message': r.get('message', ''), 'detail': r})
    if what == 'psi':
        url = st.url_for('/')
        r = psi.run_pagespeed(url, 'mobile')
        psi.save(r)
        p = r['categories']['performance']['score']
        return h.json({'ok': True, 'message': f'PageSpeed answered in {r["seconds"]} s: Performance {p if p is not None else "not scored"} on mobile for /.'
                       + ('' if r['withKey'] else ' No API key: the shared quota is small.')})
    if what == 'ai':
        from features import ai
        if not ai.configured():
            raise WMError('Claude is not set up. Add the key in Settings → Keys and connections.', code='not_connected')
        limited = ai.allow(login)
        if limited:
            raise WMError(limited, 429, 'quota')
        try:
            text = ai.call('Reply with the single word: ready', effort='low', max_tokens=20, task='ping')
        except ai.AIError as e:
            raise WMError(str(e), e.status)
        st.ok('ai')
        from features import _ai_skills
        if _ai_skills.needs_sync():                 # a verified key: make sure the Claude skills are installed for it
            _ai_skills.sync_async(reason='verified')
        return h.json({'ok': True, 'message': f'Claude answered “{text.strip()[:30]}”.'})
    provider = eng.PROVIDERS.get(what)
    if provider and callable(provider.get('test')):
        return h.json(provider['test']())
    raise WMError('There is nothing to test for this one: it is a link only.')


# ---------------------------------------------------------------- Google insights: one overview and recommendations

def _fix_links(address):
    from urllib.parse import quote
    edit = '/admin/edit/' + '/'.join(quote(p) for p in address.strip('/').split('/') if p)
    return {'fix': '/admin/health/fixes?page=' + quote(address, safe='/'), 'edit': edit if address != '/' else '/admin/edit/'}


def recommendations(perf, speed, inspections):
    """Rule-based advice from the real numbers. Never promises rankings."""
    recs = []

    def add(kind, sev, address, title, detail, source, evidence=None):
        recs.append({'kind': kind, 'severity': sev, 'address': address, 'title': title, 'detail': detail, 'source': source,
                     'evidence': evidence or {}, **_fix_links(address)})
    if perf:
        qp = perf.get('queryPages') or {}
        for r in perf.get('lowCtrQueries', [])[:5]:
            addr = qp.get(r['key'], '/')
            add('ctr', 'warn', addr, f'“{r["key"]}” is seen often but rarely clicked',
                f'{r["impressions"]:,} impressions, {r["ctr"] * 100:.1f}% click-through at average position {r["position"]}. '
                'A clearer page title and meta description that answer this search may earn more clicks.', 'Search Console', r)
        for r in perf.get('zeroClickPages', [])[:3]:
            if r['impressions'] >= 50:
                add('ctr', 'info', r['address'], f'{r["address"]} is shown in results but got no clicks',
                    f'{r["impressions"]:,} impressions and 0 clicks. Review its title and description so they match what people search for.',
                    'Search Console', r)
        for r in perf.get('strikingQueries', [])[:5]:
            addr = qp.get(r['key'], '/')
            add('content', 'info', addr, f'“{r["key"]}” sits at position {r["position"]}',
                f'{r["impressions"]:,} impressions. Positions 5–20 often move with a fuller answer on the page and links to it from related pages on the site.',
                'Search Console', r)
    for addr, page in (speed or {}).items():
        for strategy, res in (page.get('latest') or {}).items():
            for k in ('lcp', 'inp', 'cls'):
                m = res['metrics'].get(k) or {}
                f = m.get('field')
                if f and f.get('rating') == 'poor':
                    fixes = ', '.join(x['title'] for x in m.get('improve', [])[:3]) or 'see the PageSpeed details'
                    add('cwv', 'danger', addr, f'{m["short"]} is poor for real {strategy} visitors on {addr}',
                        f'75th percentile {_fmt(k, f["p75"])} (target {m["target"]}, {"this page" if m.get("fieldSource") == "page" else "whole-site"} field data). '
                        f'Lighthouse points to: {fixes}.', 'PageSpeed field data (CrUX)', {'p75': f['p75'], 'strategy': strategy})
                elif not f and m.get('lab') and m['lab'].get('rating') == 'poor' and k != 'inp':
                    fixes = ', '.join(x['title'] for x in m.get('improve', [])[:3]) or 'see the PageSpeed details'
                    add('cwv', 'warn', addr, f'{m["short"]} is slow in the {strategy} lab test on {addr}',
                        f'Lab value {m["lab"].get("display") or m["lab"]["value"]}. There is not enough field data, so this is the lab test only. '
                        f'Lighthouse points to: {fixes}.', 'PageSpeed lab data (Lighthouse)', {'strategy': strategy})
            for c in ('accessibility', 'best-practices', 'seo'):
                cat = res['categories'].get(c) or {}
                if cat.get('score') is not None and cat['score'] < 90:
                    top = [a['title'].rstrip('.') for a in res.get('audits', []) if a.get('group') == c][:3]
                    detail = ('Lighthouse found: ' + '; '.join(top) + '.') if top else 'Open the PageSpeed details to see what Lighthouse found.'
                    same = next((r for r in recs if r['kind'] == 'lighthouse' and r['address'] == addr and r['detail'] == detail
                                 and r['evidence'].get('category') == c and r['evidence'].get('score') == cat['score']), None)
                    if same:                      # the same finding on phone and desktop: one recommendation
                        same['title'] = f'{cat["name"]} {cat["score"]} on mobile and desktop for {addr}'
                        continue
                    add('lighthouse', 'warn' if cat['score'] >= 50 else 'danger', addr, f'{cat["name"]} {cat["score"]} on {strategy} for {addr}',
                        detail, 'PageSpeed lab data (Lighthouse)', {'score': cat['score'], 'strategy': strategy, 'category': c})
    for addr, i in (inspections or {}).items():
        if i.get('verdict') and i['verdict'] != 'PASS':
            reason = i.get('coverageState') or 'Google did not say why'
            extra = []
            if i.get('robotsTxtState') == 'DISALLOWED':
                extra.append('robots.txt blocks it')
            if i.get('indexingState') in ('BLOCKED_BY_META_TAG', 'BLOCKED_BY_HTTP_HEADER'):
                extra.append('a noindex tag or header blocks it')
            if i.get('userCanonical') and i.get('googleCanonical') and i['userCanonical'] != i['googleCanonical']:
                extra.append('Google chose a different canonical than the page declares')
            add('index', 'danger' if i['verdict'] == 'FAIL' else 'warn', addr, f'{addr} is not indexed by Google',
                f'Google’s reason: {reason}.' + (' Also: ' + '; '.join(extra) + '.' if extra else ''), 'URL Inspection', {'checked': i.get('time')})
    order = {'danger': 0, 'warn': 1, 'info': 2}
    recs.sort(key=lambda r: order.get(r['severity'], 3))
    return recs[:40]


def _fmt(k, v):
    if v is None:
        return '—'
    if k == 'cls':
        return f'{v:.2f}'
    return f'{v / 1000:.1f} s' if v >= 1000 else f'{int(v)} ms'


@_route
def get_insights(h, login):
    rng, a, b, kind = _range_args(h)
    out = {'google': g.status(), 'siteUrl': st.live_url(), 'performance': None, 'performanceError': None}
    if out['google']['connected'] and out['google']['property']:
        try:
            perf = g.performance(rng, a, b, kind)
            try:
                pairs = g.query(perf['property'], *g.date_range(rng, a, b)[:2], ['query', 'page'], g.ROW_LIMIT, kind)
                best = {}
                for r in pairs:
                    q, p = (r['keys'] + ['', ''])[:2]
                    if q and (q not in best or r['impressions'] > best[q][1]):
                        best[q] = (st.address_of(p), r['impressions'])
                perf['queryPages'] = {q: v[0] for q, v in best.items()}
            except WMError:
                perf['queryPages'] = {}
            out['performance'] = perf
        except WMError as e:
            out['performanceError'] = {'error': str(e), 'code': e.code}
    speed = psi.latest()
    out['pagespeed'] = {addr: {'latest': v.get('latest', {}), 'history': v.get('history', [])[:60]} for addr, v in speed.items()}
    out['inspections'] = st.get('webmaster/inspections', {}) or {}
    out['recommendations'] = recommendations(out['performance'], speed, out['inspections'])
    out['ai'] = _ai_status()
    out['bing'] = eng.bing_status()
    out['indexnow'] = {k: v for k, v in eng.indexnow_status().items() if k in ('enabled', 'lastSubmission', 'verified')}
    h.json(out)


@_route
def post_recommendations_ai(h, login):
    """Claude turns the real numbers into plain advice. Only when Claude is set up; no numbers are invented."""
    from features import ai
    if not ai.configured():
        raise WMError('Claude is not set up. Add the key in Settings → Keys and connections.', 400, 'not_connected')
    limited = ai.allow(login)
    if limited:
        raise WMError(limited, 429, 'quota')
    b = h.body_json()
    recs = (b.get('recommendations') or [])[:25]
    facts = {'site': st.live_url(), 'searchTotals': b.get('totals'), 'findings': [
        {k: r.get(k) for k in ('kind', 'severity', 'address', 'title', 'detail', 'source')} for r in recs if isinstance(r, dict)]}
    if not facts['findings']:
        raise WMError('There is nothing to explain yet: connect Search Console or run PageSpeed first.')
    prompt = ('You advise the owner of a small website. Below are findings measured from Google Search Console, PageSpeed Insights and '
              'URL Inspection. Write at most 8 recommendations, most useful first. Use only these facts and numbers; never invent data. '
              'Never promise rankings, traffic or indexing: say what may help. Plain words, no jargon, each under 60 words.\n'
              'Answer with JSON only: [{"address": "/page or /", "title": "short action", "advice": "what to do and why"}].\n\n'
              + json.dumps(facts, ensure_ascii=False)[:20000])
    try:
        text = ai.unfence(ai.call(prompt, effort='low', max_tokens=3000, task='seo'), 'json')
        items = json.loads(text)
    except ai.AIError as e:
        raise WMError(str(e), e.status)
    except ValueError:
        raise WMError('Claude did not return a list. Try again.', 502)
    known = {r.get('address') for r in recs if isinstance(r, dict)}
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        addr = str(it.get('address') or '')
        addr = addr if addr in known else ''
        out.append({'address': addr, 'title': str(it.get('title') or '')[:120], 'advice': str(it.get('advice') or '')[:600],
                    **(_fix_links(addr) if addr else {})})
    st.ok('ai')
    h.json({'items': out[:8], 'model': ai.model()})


@_route
def get_providers(h, login):
    h.json({'providers': eng.providers_public()})


ROUTES = {
    ('GET', 'webmaster/status'): ('webmaster.view', get_status),
    ('GET', 'webmaster/insights'): ('webmaster.view', get_insights),
    ('GET', 'webmaster/providers'): ('webmaster.view', get_providers),
    ('GET', 'webmaster/history'): ('webmaster.view', get_history),
    ('GET', 'webmaster/pages'): ('webmaster.view', get_pages),
    ('POST', 'webmaster/test'): ('webmaster.manage', post_test),
    ('POST', 'webmaster/recommendations/ai'): ('webmaster.view', post_recommendations_ai),
    # Google Search Console
    ('GET', 'webmaster/google/connect'): ('webmaster.connect', get_google_connect),
    ('POST', 'webmaster/google/disconnect'): ('webmaster.connect', post_google_disconnect),
    ('GET', 'webmaster/google/sites'): ('webmaster.view', get_google_sites),
    ('POST', 'webmaster/google/property'): ('webmaster.connect', post_google_property),
    ('GET', 'webmaster/google/performance'): ('webmaster.view', get_google_performance),
    ('GET', 'webmaster/google/table'): ('webmaster.view', get_google_table),
    ('GET', 'webmaster/google/sitemaps'): ('webmaster.view', get_google_sitemaps),
    ('POST', 'webmaster/google/sitemaps/submit'): ('webmaster.manage', post_google_sitemaps_submit),
    ('POST', 'webmaster/google/inspect'): ('webmaster.manage', post_google_inspect),
    ('GET', 'webmaster/google/inspections'): ('webmaster.view', get_google_inspections),
    # PageSpeed
    ('POST', 'webmaster/pagespeed'): ('webmaster.manage', post_pagespeed),
    ('GET', 'webmaster/pagespeed'): ('webmaster.view', get_pagespeed),
    ('POST', 'webmaster/pagespeed/key'): ('webmaster.connect', post_psi_key),
    # Bing
    ('GET', 'webmaster/bing'): ('webmaster.view', get_bing),
    ('POST', 'webmaster/bing/key'): ('webmaster.connect', post_bing_key),
    ('POST', 'webmaster/bing/site'): ('webmaster.connect', post_bing_site),
    ('POST', 'webmaster/bing/verify'): ('webmaster.connect', post_bing_verify),
    ('POST', 'webmaster/bing/sitemap'): ('webmaster.manage', post_bing_sitemap),
    ('POST', 'webmaster/bing/submit'): ('webmaster.manage', post_bing_submit),
    # IndexNow
    ('GET', 'webmaster/indexnow'): ('webmaster.view', get_indexnow),
    ('POST', 'webmaster/indexnow/key'): ('webmaster.connect', post_indexnow_key),
    ('POST', 'webmaster/indexnow/settings'): ('webmaster.connect', post_indexnow_settings),
    ('POST', 'webmaster/indexnow/verify'): ('webmaster.manage', post_indexnow_verify),
    ('POST', 'webmaster/indexnow/submit'): ('webmaster.manage', post_indexnow_submit),
}


def after_live(env, entry, ctx):
    """The published version is live on the host (features/deploy.py, or at once when the CMS or R2 serves it):
    IndexNow's result recorded and retried on 429/5xx (features/seo.py sent it just before), then the sitemap to Bing
    and to Google Search Console. Each result goes on the publish's checklist. Production only.

    Bing: the sitemap always; changed addresses through its URL API only when IndexNow is off (IndexNow already tells
    Bing, and the URL API has a small daily quota). Google: the sitemap; Google's Indexing API is only for job postings
    and live videos, so pages are never sent to it one by one."""
    if env != ctx.PROD:
        return
    from . import seo
    eng.after_publish(env, entry)
    live = ctx.settings()['liveIndexing']
    rels = [r for r in entry.get('pages') or [] if not ctx.shadowed_by_app(r)]
    # Bing
    b = eng.bing_status()
    if not live:
        seo.search_result(entry, 'bing', 'skipped', 'Search engines may not list the live site (Settings)', ctx)
    elif not b.get('connected'):
        seo.search_result(entry, 'bing', 'skipped', 'Not connected (Website health › Connections › Bing)', ctx)
    else:
        try:
            eng.bing_submit_sitemap(entry.get('user', ''))
            note = 'Sitemap submitted'
            if rels and not eng.indexnow_conf().get('enabled'):
                r = eng.bing_submit_urls([seo.page_url(x) for x in rels], entry.get('user', ''))
                note += f'; {r["sent"]} changed page{"s" if r["sent"] != 1 else ""} sent'
            seo.search_result(entry, 'bing', 'done', note, ctx)
        except Exception as e:
            seo.search_result(entry, 'bing', 'failed', str(e)[:200], ctx)
    # Google
    try:
        connected = bool(g.connected())
    except Exception:
        connected = False
    if not live:
        seo.search_result(entry, 'google', 'skipped', 'Search engines may not list the live site (Settings)', ctx)
    elif not connected:
        seo.search_result(entry, 'google', 'skipped', 'Search Console is not connected (Website health › Connections)', ctx)
    elif not g.can_submit_sitemaps():
        seo.search_result(entry, 'google', 'skipped', 'Search Console needs the “Allow sitemap submission” permission (Website health › Connections)', ctx)
    else:
        try:
            r = g.submit_sitemap('', entry.get('user', ''))
            seo.search_result(entry, 'google', 'done', f'Sitemap submitted to Search Console ({r["path"]})', ctx)
        except Exception as e:
            seo.search_result(entry, 'google', 'failed', str(e)[:200], ctx)


def on_start(ctx):
    st.CTX = ctx
    eng.watch_url_queue()            # so publish-time IndexNow history lists the moved and removed addresses seo.py sent
    q = tuple(ctx.store.QUIET)
    if not all(k in q for k in st.QUIET_KEYS):
        ctx.store.QUIET = q + tuple(k for k in st.QUIET_KEYS if k not in q)     # status and history change often: not Activity entries
