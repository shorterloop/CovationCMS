"""PageSpeed Insights API v5 for features/webmaster.py (and the health core).

    run_pagespeed(url, strategy)  ->  dict, see features/webmaster.py's docstring for the shape.

GET https://www.googleapis.com/pagespeedonline/v5/runPagespeed?url=…&strategy=mobile|desktop&category=… [&key=PAGESPEED_API_KEY]
    https://developers.google.com/speed/docs/insights/rest/v5/pagespeedapi/runpagespeed
Field data is the Chrome UX Report (CrUX) that the response carries: loadingExperience (this page), then
originLoadingExperience (the whole site). Lab data is Lighthouse. They are kept apart and lab never stands in for field.
PSI_BASE (tests only; PAGESPEED_ENDPOINT also works) points at a stub.
"""
import os
import time
import urllib.parse

from features import _webmaster_net as net
from features import _webmaster_state as st
from features._webmaster_state import WMError

CATEGORIES = ('performance', 'accessibility', 'best-practices', 'seo')
CATEGORY_NAMES = {'performance': 'Performance', 'accessibility': 'Accessibility', 'best-practices': 'Best Practices', 'seo': 'SEO'}
FIELD_KEYS = {'lcp': 'LARGEST_CONTENTFUL_PAINT_MS', 'inp': 'INTERACTION_TO_NEXT_PAINT', 'cls': 'CUMULATIVE_LAYOUT_SHIFT_SCORE',
              'fcp': 'FIRST_CONTENTFUL_PAINT_MS', 'ttfb': 'EXPERIMENTAL_TIME_TO_FIRST_BYTE'}
FIELD_RATING = {'FAST': 'good', 'AVERAGE': 'needs-improvement', 'SLOW': 'poor'}
# Core Web Vitals and the lab metrics, with Google's thresholds (good at or below the first, poor above the second).
METRICS = {
    'lcp': {'name': 'Largest Contentful Paint', 'short': 'LCP', 'unit': 'ms', 'good': 2500, 'poor': 4000, 'target': '2.5 s or less',
            'means': 'How long until the biggest text block or picture on screen has appeared. It is when the page looks loaded.',
            'lab': 'largest-contentful-paint',
            'audits': ['largest-contentful-paint-element', 'lcp-lazy-loaded', 'prioritize-lcp-image', 'render-blocking-resources',
                       'render-blocking-insight', 'lcp-discovery-insight', 'lcp-phases-insight', 'server-response-time',
                       'document-latency-insight', 'uses-optimized-images', 'modern-image-formats', 'uses-responsive-images',
                       'image-delivery-insight', 'unused-css-rules', 'unused-javascript', 'font-display', 'font-display-insight',
                       'uses-text-compression', 'redirects']},
    'inp': {'name': 'Interaction to Next Paint', 'short': 'INP', 'unit': 'ms', 'good': 200, 'poor': 500, 'target': '200 ms or less',
            'means': 'How quickly the page answers taps, clicks and key presses, over a whole visit. Only real visitors can measure it; '
                     'Lighthouse has no INP, and Total Blocking Time is its nearest lab hint.',
            'lab': None,
            'audits': ['total-blocking-time', 'mainthread-work-breakdown', 'bootup-time', 'long-tasks', 'third-party-summary',
                       'third-parties-insight', 'dom-size', 'dom-size-insight', 'unused-javascript', 'legacy-javascript',
                       'legacy-javascript-insight', 'duplicated-javascript', 'duplicated-javascript-insight']},
    'cls': {'name': 'Cumulative Layout Shift', 'short': 'CLS', 'unit': '', 'good': 0.1, 'poor': 0.25, 'target': '0.1 or less',
            'means': 'How much the page jumps around while it loads, for example text moving when a picture or banner appears late.',
            'lab': 'cumulative-layout-shift',
            'audits': ['layout-shifts', 'layout-shift-elements', 'cls-culprits-insight', 'unsized-images', 'non-composited-animations',
                       'font-display', 'font-display-insight']},
    'fcp': {'name': 'First Contentful Paint', 'short': 'FCP', 'unit': 'ms', 'good': 1800, 'poor': 3000, 'target': '1.8 s or less',
            'means': 'How long until the first text or picture appears.', 'lab': 'first-contentful-paint',
            'audits': ['render-blocking-resources', 'render-blocking-insight', 'server-response-time', 'uses-text-compression', 'font-display']},
    'ttfb': {'name': 'Time to First Byte', 'short': 'TTFB', 'unit': 'ms', 'good': 800, 'poor': 1800, 'target': '0.8 s or less',
             'means': 'How long the server and network take before the page starts arriving.', 'lab': None,
             'audits': ['server-response-time', 'document-latency-insight', 'redirects']},
    'tbt': {'name': 'Total Blocking Time', 'short': 'TBT', 'unit': 'ms', 'good': 200, 'poor': 600, 'target': '200 ms or less (lab)',
            'means': 'Lab only: how long scripts kept the page from answering input while it loaded. A hint for INP, not INP itself.',
            'lab': 'total-blocking-time', 'audits': ['mainthread-work-breakdown', 'bootup-time', 'third-party-summary', 'unused-javascript']},
    'si': {'name': 'Speed Index', 'short': 'SI', 'unit': 'ms', 'good': 3400, 'poor': 5800, 'target': '3.4 s or less (lab, mobile)',
           'means': 'Lab only: how quickly the visible part of the page fills in.', 'lab': 'speed-index', 'audits': []},
}
CORE = ('lcp', 'inp', 'cls')
LAB = ('lcp', 'cls', 'tbt', 'fcp', 'si')
MOBILE_AUDITS = ('viewport', 'tap-targets', 'font-size')


def _endpoint():
    base = (os.environ.get('PSI_BASE') or '').rstrip('/')
    if base:
        return base + '/pagespeedonline/v5/runPagespeed'
    return st.CTX.envfile.get('PAGESPEED_ENDPOINT') or 'https://www.googleapis.com/pagespeedonline/v5/runPagespeed'


def rate_score(score):
    if score is None:
        return ''
    return 'good' if score >= 90 else 'needs-improvement' if score >= 50 else 'poor'


def rate_value(metric, v):
    m = METRICS[metric]
    if v is None:
        return ''
    return 'good' if v <= m['good'] else 'needs-improvement' if v <= m['poor'] else 'poor'


def _field(block):
    """CrUX numbers in a loadingExperience block, or None when Google has too little data for it."""
    if not block or not block.get('metrics'):
        return None
    out = {}
    for k, key in FIELD_KEYS.items():
        m = (block.get('metrics') or {}).get(key)
        if not m or m.get('percentile') is None:
            continue
        p75 = m['percentile']
        if k == 'cls':
            p75 = p75 / 100.0           # PSI sends CLS × 100 as an integer
        out[k] = {'p75': p75, 'rating': FIELD_RATING.get(m.get('category'), rate_value(k, p75)),
                  'distributions': [round(d.get('proportion', 0), 4) for d in m.get('distributions') or []]}
    if not out:
        return None
    return {'id': block.get('id', ''), 'overall': FIELD_RATING.get(block.get('overall_category'), ''), 'metrics': out}


def _audit(aid, a, group):
    details = a.get('details') or {}
    items = []
    for it in (details.get('items') or [])[:5]:
        if isinstance(it, dict):
            node = it.get('node') if isinstance(it.get('node'), dict) else {}
            label = it.get('url') or node.get('snippet') or node.get('nodeLabel') or it.get('label') or it.get('source') or ''
            if isinstance(label, dict):
                label = label.get('url') or label.get('value') or ''
            if label:
                items.append(str(label)[:200])
    return {'id': aid, 'title': a.get('title', aid), 'description': (a.get('description') or '')[:600], 'score': a.get('score'),
            'display': a.get('displayValue', ''), 'mode': a.get('scoreDisplayMode', ''), 'group': group,
            'savingsMs': (details.get('overallSavingsMs') or (a.get('metricSavings') or {}).get('LCP') or 0), 'items': items}


def run_pagespeed(url, strategy='mobile'):
    """Run PageSpeed Insights for url. Raises WMError when it fails; never returns made-up numbers."""
    strategy = 'desktop' if str(strategy).lower() == 'desktop' else 'mobile'
    if not str(url).startswith(('http://', 'https://')):
        raise WMError('PageSpeed needs the full public address of a page (https://…).')
    q = [('url', url), ('strategy', strategy)] + [('category', c.upper().replace('-', '_')) for c in CATEGORIES]
    key = st.CTX.envfile.get('PAGESPEED_API_KEY')
    if key:
        q.append(('key', key))
    t0 = time.time()
    last = None
    for attempt in range(3):
        try:
            _, data, _ = net.call_json('GET', _endpoint() + '?' + urllib.parse.urlencode(q), timeout=150)
            break
        except net.ApiError as e:
            last = e
            if e.status in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(net.retry_after(e.headers, float(os.environ.get('CMS_WEBMASTER_BACKOFF') or 3) * (attempt + 1)))
                continue
            st.bad('psi', f'{e.status}: {e}')
            if e.status == 429:
                raise WMError('PageSpeed Insights’ quota was used up. Add a PageSpeed API key (Connections) for a higher daily limit, or try later.', 429, 'quota')
            if e.status in (400, 403) and 'key' in str(e).lower():
                raise WMError(f'PageSpeed Insights did not accept the API key: {e}', 403, 'bad_key')
            if e.status == 0:
                raise WMError('PageSpeed Insights could not be reached. Check the server’s internet connection.', 502, 'unreachable')
            raise WMError(f'PageSpeed Insights could not test {url}: {e}', 502, 'psi_error')
    else:
        raise WMError(f'PageSpeed Insights did not answer: {last}', 502)
    data = data or {}
    lh = data.get('lighthouseResult') or {}
    cats = lh.get('categories') or {}
    audits = lh.get('audits') or {}
    groups = {}
    for c in CATEGORIES:
        for ref in (cats.get(c) or {}).get('auditRefs') or []:
            groups.setdefault(ref.get('id'), c)
    categories = {}
    for c in CATEGORIES:
        s = (cats.get(c) or {}).get('score')
        score = round(s * 100) if isinstance(s, (int, float)) else None
        categories[c] = {'name': CATEGORY_NAMES[c], 'score': score, 'rating': rate_score(score)}
    lab = {}
    for k in LAB:
        a = audits.get(METRICS[k]['lab']) or {}
        v = a.get('numericValue')
        if v is None:
            continue
        lab[k] = {'value': v, 'display': a.get('displayValue', ''), 'rating': rate_value(k, v)}
    page_field, origin_field = _field(data.get('loadingExperience')), _field(data.get('originLoadingExperience'))
    if (data.get('loadingExperience') or {}).get('origin_fallback'):
        page_field = None                       # Google filled the page block with the origin's numbers: not this page's own
    field = {'source': 'page' if page_field else 'origin' if origin_field else None, 'page': page_field, 'origin': origin_field}
    chosen = page_field or origin_field
    failing = []
    for aid, a in audits.items():
        if a.get('score') is None or a.get('scoreDisplayMode') in ('notApplicable', 'manual', 'informative', 'error'):
            continue
        if a['score'] < 0.9 and aid not in [METRICS[k]['lab'] for k in LAB]:
            failing.append(_audit(aid, a, groups.get(aid, 'performance')))
    failing.sort(key=lambda x: (-(x['savingsMs'] or 0), x['score']))
    metrics = {}
    for k in ('lcp', 'inp', 'cls', 'fcp', 'ttfb', 'tbt'):
        m = METRICS[k]
        f = (chosen or {}).get('metrics', {}).get(k) if k in FIELD_KEYS else None
        fixes = [x for x in failing if x['id'] in m['audits']]
        metrics[k] = {'key': k, 'name': m['name'], 'short': m['short'], 'target': m['target'], 'means': m['means'],
                      'field': f, 'fieldSource': field['source'] if f else None, 'lab': lab.get(k),
                      'improve': [{'id': x['id'], 'title': x['title'], 'display': x['display']} for x in fixes[:6]],
                      'core': k in CORE}
    mobile = []
    for aid in MOBILE_AUDITS:
        a = audits.get(aid)
        if a is None:
            mobile.append({'id': aid, 'present': False, 'title': {'viewport': 'Viewport meta tag', 'tap-targets': 'Tap targets are sized appropriately',
                                                                  'font-size': 'Document uses legible font sizes'}[aid]})
        else:
            mobile.append({**_audit(aid, a, 'seo'), 'present': True, 'passed': a.get('score') == 1})
    res = {'url': url, 'finalUrl': lh.get('finalDisplayedUrl') or lh.get('finalUrl') or url, 'strategy': strategy, 'time': st.CTX.stamp(),
           'seconds': round(time.time() - t0, 1), 'lighthouseVersion': lh.get('lighthouseVersion', ''), 'fetchTime': lh.get('fetchTime', ''),
           'categories': categories, 'lab': lab, 'field': field, 'metrics': metrics, 'audits': failing[:60], 'mobile': mobile,
           'runWarnings': [str(w)[:300] for w in (lh.get('runWarnings') or [])][:5],
           'withKey': bool(key)}
    st.ok('psi')
    return res


def snapshot(res):
    """The few numbers kept for trends."""
    f = ((res['field'].get('page') or res['field'].get('origin')) or {}).get('metrics', {})
    return {'time': res['time'], 'strategy': res['strategy'], 'source': res['field']['source'],
            'scores': {c: res['categories'][c]['score'] for c in CATEGORIES},
            'field': {k: (f.get(k) or {}).get('p75') for k in CORE},
            'lab': {k: (res['lab'].get(k) or {}).get('value') for k in ('lcp', 'cls', 'tbt')}}


def save(res):
    addr = st.address_of(res['url'])
    with st.lock:
        allp = st.get('webmaster/psi', {}) or {}
        page = allp.setdefault(addr, {'latest': {}, 'history': []})
        page['latest'][res['strategy']] = res
        page['history'].insert(0, snapshot(res))
        del page['history'][120:]
        if len(allp) > 200:
            oldest = sorted(allp, key=lambda k: (allp[k]['history'] or [{}])[0].get('time', ''))[:len(allp) - 200]
            for k in oldest:
                allp.pop(k, None)
        st.CTX.store.put('webmaster/psi', allp)


def latest(addr=None):
    allp = st.get('webmaster/psi', {}) or {}
    if addr:
        return allp.get(addr) or {'latest': {}, 'history': []}
    return allp
