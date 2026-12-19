"""Website health: audit the published site, score it, fix what can be fixed on the drafts, and tell people about it.

Admin screen: /admin/health (Overview, Audit, Fixes, History, Notifications). Other features add tabs with
registerHealthTab() in admin/sections/health.js.

What an audit reads
- The published build (published/), answered the way this server answers it: every page file, the sitemap, the links
  between pages (orphans, broken links, redirects, canonicals), stylesheets (font sizes, tap targets, fixed widths,
  contrast), pictures and scripts (weight, render-blocking). Never /admin, previews or environments.
- The live site, when the site has an address (Settings: site address or custom domain): each page's status, redirects,
  HTTPS and security headers, through the SSRF-safe fetcher in _health_net.py (CMS_CRAWL_ALLOW_PRIVATE=1 is for tests only).
- PageSpeed Insights, only through features/webmaster.py when it is there and connected (see _pagespeed); otherwise
  "Not run: connect PageSpeed", never an invented score.
- An AI review (when a Claude key is saved and it is switched on): a few findings per page, labelled "AI review",
  never part of a score. The page is sent as data the model is told it cannot take instructions from.

Other features call:
    from features import health
    health.notify('submission_completed', 'Sitemap submitted to Google', 'Google accepted 12 pages.', '/admin/health/submit')
kinds: audit_completed, critical_issue, fix_failed, page_published, url_changed, sitemap_regenerated, submission_completed,
integration_expired (any other short kind works too). email=True also emails the alert when the email settings allow it
(fix alerts for fix_failed, submission alerts for submission_completed and integration_expired).

Store documents (written straight to the store's backend, so large reports do not flood the activity log;
the settings are saved with store.put and so appear in Activity):
    health/settings            schedule, AI review, email preferences
    health/audits              list of audit summaries, newest first (200 kept)
    health/audit/<id>          one audit: pages, issues with their items, checks that ran, scores, live and PageSpeed data
    health/keys/<id>           the issue keys of one audit (for comparing audits)
    health/plans/<id>          proposed fixes awaiting approval
    health/fixes               the fix history (who approved, what, status, verification)
    health/batch/<id>          each approved batch: every page's text before and after
    health/states              issues marked fixed by hand or ignored (with the reason)
    health/notifications       the notification centre (300 kept, read state per person)
    health/mail                one entry per email sent (audit id or summary period): never sent twice
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import datetime
import delivery
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.parse

from . import _health_checks as C
from . import _health_fix as F
from . import _health_net as N
from . import _health_report as R

CTX = None
_lock = threading.RLock()
_mail_lock = threading.Lock()
_run = {}                  # the audit running now: id, cancel (Event), job, stage, done, total, started
_queued = set()            # page addresses published while an audit ran: audited when it ends

PERMS = {'health.view': 'See website health reports and notifications', 'health.audit': 'Run website audits',
         'health.fix': 'Approve and apply website health fixes to the drafts', 'health.manage': 'Change website health schedules and email reports'}
ROLE_PERMS = {'editor': {'health.view', 'health.audit', 'health.fix'}, 'designer': {'health.view', 'health.audit', 'health.fix'},
              'author': {'health.view'}, 'reviewer': {'health.view'}}
KINDS = {'audit_completed': 'Audit completed', 'critical_issue': 'Critical issue', 'fix_failed': 'Fix failed', 'page_published': 'Page published',
         'url_changed': 'URL changed', 'sitemap_regenerated': 'Sitemap regenerated', 'submission_completed': 'Submission completed',
         'integration_expired': 'Integration expired'}
DEFAULTS = {'schedule': 'off', 'livePages': 60, 'seRanking': False,
            'email': {'recipients': [], 'mode': 'off', 'summary': 'off', 'fixAlerts': True, 'submissionAlerts': True},
            'lastSummary': ''}
TIMEOUT = int(os.environ.get('CMS_HEALTH_TIMEOUT') or 900)      # seconds an audit may run before it stops with what it has
TICK = int(os.environ.get('CMS_HEALTH_TICK') or 600)             # how often the scheduler looks


class Busy(Exception):
    pass


# ---------------------------------------------------------------- storage

def _get(key, default=None):
    return CTX.store.get(key, default)


def _put(key, value):
    """Reports and history: stored without an activity entry each (they are not settings anyone edits)."""
    CTX.store.backend.put(key, value)


def conf():
    c = json.loads(json.dumps(DEFAULTS))
    saved = _get('health/settings', {}) or {}
    for k, v in saved.items():
        if isinstance(v, dict) and isinstance(c.get(k), dict):
            c[k].update(v)
        else:
            c[k] = v
    return c


def now():
    return CTX.stamp()


def parse_time(iso):
    try:
        return datetime.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None


def admin_link(path):
    base = (CTX.config().get('publicUrl') or '').rstrip('/')
    return f'{base}{apppath.url(path)}' if base else ''


# ---------------------------------------------------------------- notifications

def notify(kind, title, body='', link='', email=False):
    """Add a notification for everyone who can see Website health. Other features call this."""
    link = str(link or '')
    if link and not link.startswith('/admin'):
        link = ''
    item = {'id': secrets.token_hex(6), 'time': now(), 'kind': str(kind)[:40], 'label': KINDS.get(kind, str(kind).replace('_', ' ').capitalize()),
            'title': str(title)[:200], 'body': str(body)[:800], 'link': link, 'readBy': []}
    with _lock:
        items = _get('health/notifications', []) or []
        items.insert(0, item)
        _put('health/notifications', items[:300])
    if email:
        prefs = conf()['email']
        wants = prefs.get('fixAlerts') if kind == 'fix_failed' else prefs.get('submissionAlerts') if kind in ('submission_completed', 'integration_expired') else False
        if wants:
            threading.Thread(target=_send_alert, args=(item,), daemon=True).start()
    return item


def _send_alert(item):
    prefs = conf()['email']
    to = [r for r in prefs.get('recipients') or [] if r]
    if not to or not CTX.mailer.status()['configured'] or delivery.off():
        return
    key = 'alert:' + item['id']
    if not _claim_mail(key):
        return
    try:
        subject, html_, text = R.email_alert(CTX.settings()['siteName'], item['title'], item['body'], admin_link(item['link']) if item['link'] else '', site_of())
        CTX.mailer.send(to, subject, html_, text)
        _mail_done(key, 'sent', to)
    except Exception as e:
        _mail_done(key, 'failed', to, str(e)[:300])


def _claim_mail(key):
    """True once per key: the caller may send. A second caller (a retry, another thread) gets False."""
    with _mail_lock:
        log = _get('health/mail', {}) or {}
        if key in log and log[key].get('status') in ('sending', 'sent'):
            return False
        log[key] = {'status': 'sending', 'time': now()}
        _put('health/mail', dict(list(log.items())[-500:]))
        return True


def _mail_done(key, status, to, error=''):
    with _mail_lock:
        log = _get('health/mail', {}) or {}
        log[key] = {'status': status, 'time': now(), 'to': to, 'error': error}
        _put('health/mail', dict(list(log.items())[-500:]))


# ---------------------------------------------------------------- PageSpeed (through features/webmaster.py)

def _pagespeed_fn():
    """features/webmaster.py may offer health_pagespeed(url, strategy) -> the dict seo.pagespeed() returns, and
    pagespeed_connected() -> bool. Until it does, PageSpeed is not run."""
    try:
        from . import webmaster
    except Exception:
        return None, 'Not run: connect PageSpeed'
    fn = getattr(webmaster, 'health_pagespeed', None)
    if not callable(fn):
        return None, 'Not run: connect PageSpeed'
    ok = getattr(webmaster, 'pagespeed_connected', None)
    try:
        if callable(ok) and not ok():
            return None, 'Not run: connect PageSpeed'
    except Exception:
        return None, 'Not run: connect PageSpeed'
    return fn, ''


def _seconds(v):
    m = re.search(r'([\d.,]+)\s*(ms|s)?', str(v or ''))
    if not m:
        return None
    n = float(m.group(1).replace(',', ''))
    return n / 1000 if m.group(2) == 'ms' else n


def _pagespeed(res, live, urls, cancelled):
    fn, reason = _pagespeed_fn()
    if not fn:
        return {'ran': False, 'reason': reason}
    if not live:
        return {'ran': False, 'reason': 'Not run: PageSpeed needs the site address (Settings)'}
    out = {'ran': True, 'pages': {}, 'errors': []}
    for u in urls[:3]:
        if cancelled():
            break
        for strategy in ('mobile', 'desktop'):
            try:
                r = fn(live + u, strategy)
            except Exception as e:
                out['errors'].append(f'{u} ({strategy}): {str(e)[:160]}')
                continue
            if not isinstance(r, dict) or not isinstance(r.get('scores'), dict):
                continue
            out['pages'].setdefault(u, {})[strategy] = {'scores': r.get('scores'), 'metrics': r.get('metrics') or {},
                                                        'opportunities': (r.get('opportunities') or [])[:5], 'time': r.get('time')}
        m = (out['pages'].get(u) or {}).get('mobile')
        if m:
            perf = (m['scores'] or {}).get('performance')
            if perf is not None:
                res.record('mobile.pagespeed', u, [{'label': f'Performance {perf}/100 on a phone'}] if perf < 50 else [])
            met = m['metrics']
            lcp, cls_, tbt = _seconds(met.get('largest-contentful-paint')), met.get('cumulative-layout-shift'), _seconds(met.get('total-blocking-time'))
            bad = []
            if lcp is not None and lcp > 2.5:
                bad.append({'label': f'Largest paint {met.get("largest-contentful-paint")} (aim under 2.5 s)'})
            try:
                if cls_ not in (None, '') and float(str(cls_).split()[0]) > 0.1:
                    bad.append({'label': f'Layout shift {cls_} (aim under 0.1)'})
            except ValueError:
                pass
            if tbt is not None and tbt > 0.2:
                bad.append({'label': f'Blocking time {met.get("total-blocking-time")} (aim under 200 ms)'})
            if lcp is not None or tbt is not None:
                res.record('performance.core-web-vitals', u, bad + [{'label': f'Fix: {o.get("title")}'} for o in m['opportunities'][:3]] if bad else [])
    if out['pages']:
        home = out['pages'].get(urls[0] if urls else '/', {}).get('mobile') or next(iter(out['pages'].values())).get('mobile') or {}
        met = home.get('metrics') or {}
        out['summary'] = ', '.join(f'{k} {met.get(v)}' for k, v in (('LCP', 'largest-contentful-paint'), ('CLS', 'cumulative-layout-shift'), ('TBT', 'total-blocking-time')) if met.get(v)) \
            + (f' (phone, PageSpeed Insights)' if met else '')
    elif out['errors']:
        out['reason'] = 'PageSpeed failed: ' + out['errors'][0]
    return out


# ---------------------------------------------------------------- running an audit

# The URL registry (features/urls.py) checks canonicals, the sitemap, redirects and internal links from what Publish
# wrote. Its checks join the audit under their own ids (urls.*), in the SEO category. Where both report the same thing,
# the registry's check wins and the audit's own one is left out, so nothing counts twice.
URL_OVERLAP = {'seo.canonical-missing': 'urls.canonical-missing', 'seo.canonical-duplicate': 'urls.canonical-duplicate',
               'seo.canonical-domain': 'urls.canonical-domain', 'seo.canonical-target': 'urls.canonical-redirect',
               'seo.link-redirect': 'urls.link-old', 'seo.sitemap-canonical': 'urls.sitemap-mismatch', 'technical.redirect-chain': 'urls.redirect-chain'}


def _url_checks_words():
    """The registry's check words, in the SEO category (so reports read the same after a restart)."""
    try:
        from . import _urls_check as U
    except Exception:
        return False
    for cid, row in U.CHECKS.items():
        C.CHECKS[cid] = ('seo',) + tuple(row[1:])
    return True


def _url_checks(res, targets, only):
    """Run the registry's checks into res. Page audits keep only issues on their pages. Returns an error or ''."""
    try:
        from . import urls
        if not _url_checks_words():
            return ''
        tmp = C.Results()
        urls.record_into(tmp)
    except Exception as e:
        return f'URL checks did not run: {str(e)[:160]}'
    by_key = {(u.rstrip('/') or '/'): u for u in targets}
    for i in tmp.issues:
        i['cat'] = 'seo'
        subject = i['page'] or ''
        page = by_key.get(subject.rstrip('/') or '/', subject) if subject else ''
        if page != subject:
            i['address'] = subject
        i['page'] = page
        i['key'] = C.ikey(i['check'], page)
        i['items'] = [x if isinstance(x, dict) else {'label': str(x)} for x in i.get('items') or []]
        if only and page not in only:
            continue
        res.issues.append(i)
    for cid, c in tmp.checks.items():
        mine = res.checks.setdefault(cid, {'ran': 0, 'failed': 0})
        mine['ran'] += c['ran']
        mine['failed'] += c['failed']
    for own, theirs in URL_OVERLAP.items():
        if tmp.checks.get(theirs, {}).get('ran'):
            res.checks.pop(own, None)
            res.issues[:] = [i for i in res.issues if i['check'] != own]
    return ''


def running():
    r = _run
    if not r:
        return None
    return {'id': r['id'], 'stage': r.get('stage', ''), 'done': r.get('done', 0), 'total': r.get('total', 0), 'started': r.get('started'),
            'trigger': r.get('trigger'), 'by': r.get('by'), 'cancelling': r['cancel'].is_set()}


def start_audit(user, trigger='manual', only=None):
    """Start an audit in the background. Raises Busy when one is running (one audit at a time per site)."""
    if not CTX.PUBLISHED.exists():
        raise ValueError('Publish the site first: the audit checks the published site.')
    from . import _health_claude as HC
    ok, why, _ = HC.gate()                  # the audit is Claude with the skills: no key or no skills, no audit
    if not ok:
        raise ValueError(why)
    with _lock:
        if _run:
            raise Busy(_run['id'])
        aid = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(3)
        cancel = threading.Event()
        _run.clear()
        _run.update({'id': aid, 'cancel': cancel, 'stage': 'Starting', 'done': 0, 'total': 0, 'started': now(), 'trigger': trigger, 'by': user})
        summary = {'id': aid, 'time': now(), 'status': 'running', 'trigger': trigger, 'by': user, 'scope': 'pages' if only else 'full',
                   'only': sorted(only)[:50] if only else None}
        idx = _get('health/audits', []) or []
        idx.insert(0, summary)
        _put('health/audits', idx[:200])

    def work(job):
        try:
            return _audit(aid, user, trigger, only, cancel, job)
        finally:
            with _lock:
                _run.clear()
            _after_run()
    job = CTX.jobs.start('Website audit', work, user)
    with _lock:
        if _run.get('id') == aid:
            _run['job'] = job.id
    return aid


def _after_run():
    """Pages published while an audit ran get their own audit once it ends."""
    with _lock:
        pending = set(_queued)
        _queued.clear()
    if pending:
        try:
            start_audit('system', 'publish', pending)
        except (Busy, ValueError):
            pass


def _audit(aid, user, trigger, only, cancel, job):
    started = time.time()
    deadline = started + TIMEOUT
    timed_out = []

    def cancelled():
        if time.time() > deadline:
            timed_out.append(1)
            return True
        return cancel.is_set()

    def progress(stage, done=0, total=0):
        _run.update({'stage': stage, 'done': done, 'total': total})
        job.step(f'{stage} ({done}/{total})' if total else stage, done, total)
    s = CTX.settings()
    hc = conf()
    live = s.get('liveUrl', '').rstrip('/')
    audit = {'id': aid, 'time': _run.get('started') or now(), 'trigger': trigger, 'by': user, 'scope': 'pages' if only else 'full', 'status': 'running'}
    errors = []
    try:
        res, facts = C.audit_build(CTX.PUBLISHED, s, only=set(only) if only else None, progress=progress, cancelled=cancelled)
        pages = facts['found']['pages']
        targets = facts['targets']
        uerr = _url_checks(res, targets, set(targets) if only else None)
        if uerr:
            errors.append(uerr)
        live_info = None
        if live and not cancelled():
            u = urllib.parse.urlsplit(live)
            host = (u.hostname or '').lower()
            hosts = {host, 'www.' + host, host[4:] if host.startswith('www.') else host}
            if s.get('customDomain'):
                d = s['customDomain'].lower()
                hosts |= {d, 'www.' + d, d[4:] if d.startswith('www.') else d}
            ports = {80, 443} | ({u.port} if u.port else set())
            fetcher = N.Fetcher(hosts - {''}, ports, cancelled)
            progress('Fetching the live site', 0, min(len(targets), hc['livePages']))
            live_info = C.live_checks(res, fetcher, live, targets, progress, cancelled, limit=int(hc['livePages']))
            live_info['requests'] = fetcher.requests
            if live_info.get('blocked'):
                errors.append(f'The live site was not fetched: {live_info["blocked"]}')
        psi = {'ran': False, 'reason': 'Not run: connect PageSpeed'}
        if not cancelled():
            fn, reason = _pagespeed_fn()
            if fn:
                progress('PageSpeed Insights')
            psi = _pagespeed(res, live, targets, cancelled)
        # The checks above only collected evidence. Claude, with the skills, decides what is wrong; only its findings are
        # reported, each backed by a measured fact or a quote that is on the page (features/_health_claude.py).
        from . import _health_claude as HC
        evidence_count = len(res.issues)
        evidence_rows = [{'check': i['check'], 'page': i['page'], 'count': i.get('count', 1)} for i in res.issues]   # what was measured: fixes are verified on it
        found, ai_info = HC.review(res, facts, pages, targets, live_info, psi, s, progress, cancelled, user)
        ai_info['evidence'] = evidence_count
        res.issues = found
        progress('Scoring and saving')
        scores, overall = HC.scores(res.checks, res.issues)
        status = 'done'
        note = ''
        if cancel.is_set():
            status, note = 'cancelled', 'Cancelled before every check ran. The results show what was checked.'
        elif timed_out:
            status, note = 'partial', f'Stopped after {TIMEOUT // 60} minutes with what was checked by then.'
        elif ai_info.get('errors'):
            status, note = 'partial', f'Claude could not review every page ({len(ai_info["errors"])} part{"s" if len(ai_info["errors"]) != 1 else ""} failed): the report shows what it reviewed.'
        elif ai_info.get('skipped'):
            note = f'Claude read the first {ai_info["pages"]} pages; {ai_info["skipped"]} more were not reviewed in this audit.'
        prev = _latest(full=True, exclude=aid)
        prev_urls = set((prev or {}).get('urls') or [])
        page_rows = []
        for u in targets:
            p = pages.get(u)
            if not p:
                continue
            mine = [i for i in res.issues if i['page'] == u]
            page_rows.append({'url': u, 'rel': p['rel'], 'title': p['doc'].clean_title[:160], 'words': p.get('words', 0), 'bytes': p.get('bytes', 0),
                              'inSitemap': p['in_sitemap'], 'noindex': p.get('noindex', False), 'new': bool(prev) and u not in prev_urls,
                              'live': ((live_info or {}).get('pages') or {}).get(u), 'issues': {sv: sum(1 for i in mine if i['sev'] == sv) for sv in C.SEVERITIES}})
        issues = _dedupe(res.issues)
        for i in issues:
            for k in ('title', 'explain', 'why', 'fix'):
                if i['source'] == 'check':
                    i.pop(k, None)              # the words come from CHECKS when the audit is read
        counts = {sv: sum(1 for i in issues if i['sev'] == sv) for sv in C.SEVERITIES}
        audit.update({'status': status, 'note': note, 'finished': now(), 'seconds': round(time.time() - started, 1),
                      'pages': page_rows, 'urls': sorted(pages), 'targets': targets, 'issues': issues, 'checks': res.checks,
                      'scores': scores, 'overall': None if only else overall, 'counts': counts,
                      'newPages': [r['url'] for r in page_rows if r['new']] if prev else [],
                      'redirects': facts['found']['redirects'][:200], 'sitemap': facts['found']['sitemap'] is not None,
                      'live': live_info, 'liveNote': '' if live else 'set the site address in Settings to check the live site',
                      'pagespeed': psi, 'ai': ai_info, 'evidence': evidence_rows, 'errors': errors, 'settings': {'liveUrl': live, 'indexing': s.get('liveIndexing', True)}})
    except Exception as e:
        import traceback
        traceback.print_exc()
        audit.update({'status': 'failed', 'finished': now(), 'error': str(e)[:300] or e.__class__.__name__, 'issues': [], 'pages': [], 'counts': {}, 'scores': {}, 'overall': None})
    _put(f'health/audit/{aid}', audit)
    _put(f'health/keys/{aid}', [i['key'] for i in audit.get('issues') or []])
    _index_update(aid, _summary(audit))
    if audit['status'] != 'failed':
        try:
            _after_audit(audit)
        except Exception:
            import traceback
            traceback.print_exc()
    else:
        notify('audit_completed', 'The website audit failed', audit.get('error', ''), '/admin/health/history')
    return {'id': aid, 'status': audit['status'], 'overall': audit.get('overall')}


def _dedupe(issues):
    seen, out = {}, []
    for i in issues:
        if i['key'] in seen:
            o = seen[i['key']]
            o['items'] = (o.get('items') or []) + (i.get('items') or [])
            o['count'] = len(o['items'])
            continue
        seen[i['key']] = i
        out.append(i)
    return out


def _summary(a):
    return {'id': a['id'], 'time': a.get('time'), 'finished': a.get('finished'), 'status': a.get('status'), 'trigger': a.get('trigger'), 'by': a.get('by'),
            'scope': a.get('scope'), 'overall': a.get('overall'), 'scores': {k: (v or {}).get('score') for k, v in (a.get('scores') or {}).items()},
            'counts': a.get('counts') or {}, 'pages': len(a.get('pages') or []), 'issues': len(a.get('issues') or []),
            'newPages': len(a.get('newPages') or []), 'error': a.get('error', ''), 'note': a.get('note', ''), 'only': (a.get('targets') or [])[:20] if a.get('scope') == 'pages' else None}


def _index_update(aid, row):
    with _lock:
        idx = _get('health/audits', []) or []
        for n, r in enumerate(idx):
            if r['id'] == aid:
                idx[n] = row
                break
        else:
            idx.insert(0, row)
        _put('health/audits', idx[:200])
    old = [r['id'] for r in (_get('health/audits', []) or [])[200:]]
    for o in old:
        CTX.store.backend.delete(f'health/audit/{o}')


def _latest(full=True, exclude=None):
    for r in _get('health/audits', []) or []:
        if r['id'] == exclude or r.get('status') not in ('done', 'partial', 'cancelled'):
            continue
        if full and r.get('scope') != 'full':
            continue
        a = _get(f'health/audit/{r["id"]}')
        if a:
            return a
    return None


def _after_audit(audit):
    """Verify fixes and hand-marked issues against what the audit found, then notify and email."""
    present = {}
    for i in (audit['evidence'] if 'evidence' in audit else audit.get('issues')) or []:     # a fix is verified when what was measured is gone
        present[(i['check'], i['page'])] = present.get((i['check'], i['page']), 0) + i.get('count', 1)
    audited = set(audit.get('targets') or [])
    site_wide = audit.get('scope') == 'full'
    keys = {i['key'] for i in audit.get('issues') or []}
    failed = []
    with _lock:
        fixes = _get('health/fixes', []) or []
        groups = {}
        for f in fixes:
            if str(f.get('check', '')).startswith('skill.'):
                continue                    # an SEO skill's finding: the audit does not measure it, so it cannot verify it
            if f.get('status') == 'published' and (f.get('url') in audited or ((not f.get('url') or f.get('rule')) and site_wide)) \
                    and (parse_time(f.get('publishedAt')) or datetime.datetime.min) <= (parse_time(audit.get('time')) or datetime.datetime.max):
                groups.setdefault((f.get('batch'), f['check'], f.get('url')), []).append(f)
        for (batch, check, url), fs in groups.items():
            before = max(f.get('countBefore') or 0 for f in fs)
            expected = sum(f.get('items') or 1 for f in fs)
            left = present.get((check, url), 0)
            ok = left == 0 or left <= before - expected
            for f in fs:
                f['status'] = 'verified' if ok else 'failed'
                f['verify'] = {'time': now(), 'auditId': audit['id'], 'left': left, 'before': before,
                               'result': 'Not found any more' if left == 0 else f'{left} left of {before}' if ok else f'Still found ({left} left, {before} before)'}
            if not ok:
                failed.append((check, url, left))
        _put('health/fixes', fixes)
        states = _get('health/states', {}) or {}
        changed = False
        for key, st in states.items():
            if st.get('status') != 'manual' or (st.get('page') not in audited and not (site_wide and not st.get('page'))):
                continue
            if (parse_time(st.get('time')) or datetime.datetime.min) > (parse_time(audit.get('time')) or datetime.datetime.max):
                continue
            if key in keys:
                st.update({'status': 'open', 'recheck': f'Still found by the audit of {audit["id"][:8]}', 'checkedAt': now()})
            else:
                st.update({'status': 'fixed', 'verifiedAt': now(), 'auditId': audit['id']})
            changed = True
        if changed:
            _put('health/states', states)
    if failed:                          # one notification (and one email) per audit, however many fixes failed
        title = C.CHECKS.get(failed[0][0], ('', '', failed[0][0]))[2]
        notify('fix_failed', f'A fix did not work: {title}' if len(failed) == 1 else f'{len(failed)} fixes did not work',
               '; '.join(f'{C.CHECKS.get(c, ("", "", c))[2]} on {R.where(url) if url else "the whole site"}: still found ({left})' for c, url, left in failed[:8])[:700],
               '/admin/health/fixes', email=True)
    if audit.get('scope') == 'full' and audit.get('status') in ('done', 'partial'):
        _se_ranking_audit(audit)
    counts = audit.get('counts') or {}
    if audit.get('scope') == 'full':
        notify('audit_completed', (f'Website audit completed: {audit["overall"]}/100' if audit.get('overall') is not None else 'Website audit completed: score not measured')
               if audit['status'] == 'done' else f'Website audit {audit["status"]}: partial results',
               f'{len(audit.get("pages") or [])} pages checked, {len(audit.get("issues") or [])} issues.', f'/admin/health/audit?id={audit["id"]}')
        if counts.get('critical'):
            notify('critical_issue', f'{counts["critical"]} critical issue{"s" if counts["critical"] != 1 else ""} on the site',
                   '; '.join(sorted({C.CHECKS.get(i['check'], ('', '', i.get('title', '')))[2] for i in audit['issues'] if i['sev'] == 'critical'}))[:300],
                   f'/admin/health/audit?id={audit["id"]}&sev=critical')
        threading.Thread(target=email_audit, args=(audit['id'],), daemon=True).start()
    elif failed or audit.get('trigger') == 'publish':
        notify('audit_completed', f'Checked {len(audit.get("targets") or [])} published page{"s" if len(audit.get("targets") or []) != 1 else ""}',
               f'{len(audit.get("issues") or [])} issues on them.', f'/admin/health/audit?id={audit["id"]}')


def _se_ranking_connected():
    try:
        from . import _seranking as SR
        return SR.connected()
    except Exception:
        return False


def _se_ranking_audit(audit):
    """With the switch on and SE Ranking connected, a full audit also starts the SE Ranking technical audit (an SEO skill
    run, features/seoskills.py): live data, its own report and fixes. It uses SE Ranking credits, so it is off by default."""
    if not conf().get('seRanking'):
        return
    try:
        from . import seoskills, _seranking as SR
        if not SR.connected():
            audit['seRanking'] = {'error': 'SE Ranking is not connected. Connect it in Grow › SEO skills › Connections.'}
        elif not seoskills.site_domain():
            audit['seRanking'] = {'error': 'Set the site address in Settings so SE Ranking knows which domain to audit.'}
        else:
            run = seoskills.start(audit.get('by') or 'Website health', {'skill': 'seo-technical-audit', 'inputs': {'domain': seoskills.site_domain()}})
            audit['seRanking'] = {'run': run['id'], 'skill': 'seo-technical-audit'}
    except Exception as e:                  # a run already going, a limit, the skills not installed: said in the report
        audit['seRanking'] = {'error': str(e)[:300]}
    _put(f'health/audit/{audit["id"]}', audit)


def email_audit(aid):
    """Email one audit's report to the recipients. Once per audit, whatever retries happen."""
    prefs = conf()['email']
    a = _get(f'health/audit/{aid}')
    to = [r for r in prefs.get('recipients') or [] if r]
    if not a or not to or prefs.get('mode') == 'off' or not CTX.mailer.status()['configured'] or a.get('status') not in ('done', 'partial') or delivery.off():
        return 'skipped'                # a cancelled audit is not reported by email
    if prefs.get('mode') == 'critical' and not (a.get('counts') or {}).get('critical'):
        return 'skipped'
    key = 'audit:' + aid
    if not _claim_mail(key):
        return 'already sent'
    try:
        subject, html_, text = R.email_audit(hydrate(a), CTX.settings()['siteName'], admin_link(f'/admin/health/audit?id={aid}'), site_url=site_of(a))
        CTX.mailer.send(to, subject, html_, text)
        _mail_done(key, 'sent', to)
        return 'sent'
    except Exception as e:
        _mail_done(key, 'failed', to, str(e)[:300])
        return 'failed'


def _summary_period(kind, t):
    return f'{kind}:{t.strftime("%G-W%V") if kind == "weekly" else t.strftime("%Y-%m")}'


def email_summary(kind):
    prefs = conf()['email']
    to = [r for r in prefs.get('recipients') or [] if r]
    a = _latest(full=True)
    if not a or not to or not CTX.mailer.status()['configured'] or delivery.off():
        return 'skipped'
    key = _summary_period(kind, datetime.datetime.now())
    if not _claim_mail(key):
        return 'already sent'
    try:
        subject, html_, text = R.email_audit(hydrate(a), CTX.settings()['siteName'], admin_link('/admin/health'), site_url=site_of(a),
                                             heading=f'{"Weekly" if kind == "weekly" else "Monthly"} website health summary for {R.named(CTX.settings()["siteName"], site_of(a))}: '
                                                     + (f'{a["overall"]}/100' if a.get('overall') is not None else 'not measured'))
        CTX.mailer.send(to, subject, html_, text)
        _mail_done(key, 'sent', to)
        return 'sent'
    except Exception as e:
        _mail_done(key, 'failed', to, str(e)[:300])
        return 'failed'


# ---------------------------------------------------------------- reading audits

def _fix_status():
    """(check, url) -> the latest fix status for issues being fixed, and counts for the overview."""
    out = {}
    for f in reversed(_get('health/fixes', []) or []):
        out[(f['check'], f.get('url'))] = f.get('status')
    return out


def site_of(a=None):
    """The address of the site an audit checked, as it was then; without an audit, the live site's address now."""
    return str(((a or {}).get('settings') or {}).get('liveUrl') or CTX.settings().get('liveUrl') or '').rstrip('/')


def hydrate(a):
    """An audit as the admin shows it: words for each check, and each issue's status (open, ignored, fixing…)."""
    a = json.loads(json.dumps(a))
    a['site'] = {'name': CTX.settings()['siteName'], 'url': site_of(a)}
    states = _get('health/states', {}) or {}
    fixes = _fix_status()
    for i in a.get('issues') or []:
        if i.get('source') == 'check' and i['check'] in C.CHECKS:
            cat, sev, title, explain, why, fix, how = C.CHECKS[i['check']]
            i.update({'title': title, 'explain': explain, 'why': why, 'fix': fix})
        i['autofix'] = F.FIXABLE.get(i['check'], '')
        i['risk'] = 'high' if i['check'] in F.HIGH_RISK else 'normal'
        st = states.get(i['key']) or {}
        fx = fixes.get((i['check'], i['page']))
        if st.get('status') == 'ignored':
            i['status'], i['reason'] = 'ignored', st.get('reason', '')
        elif st.get('status') == 'manual':
            i['status'] = 'manual'
        elif fx in ('applied', 'published'):
            i['status'] = 'fixing'
        elif fx == 'failed':
            i['status'] = 'failed'
        else:
            i['status'] = 'open'
        if st.get('recheck'):
            i['recheck'] = st['recheck']
        i['catLabel'] = C.CAT_LABEL.get(i['cat'], i['cat'])
    return a


def overview_data(login):
    from . import ai, _health_claude as HC
    latest = _latest(full=True)
    idx = _get('health/audits', []) or []
    trend = [{'id': r['id'], 'time': r.get('finished') or r['time'], 'overall': r.get('overall'), 'scores': r.get('scores') or {}}
             for r in idx if r.get('scope') == 'full' and r.get('status') == 'done' and r.get('overall') is not None][:30][::-1]
    fixes = _get('health/fixes', []) or []
    states = _get('health/states', {}) or {}
    fixed = sum(1 for f in fixes if f.get('status') == 'verified') + sum(1 for s in states.values() if s.get('status') == 'fixed')
    waiting = sum(1 for f in fixes if f.get('status') in ('applied', 'published')) + sum(1 for s in states.values() if s.get('status') == 'manual')
    failed = sum(1 for f in fixes if f.get('status') == 'failed')
    plans = sum(1 for r in _get('health/plan-index', []) or [] if r.get('status') == 'ready')
    lat = None
    if latest:
        h = hydrate(latest)
        open_ = [i for i in h['issues'] if i['status'] not in ('ignored',)]
        lat = {**_summary(latest), 'scores': latest.get('scores'), 'counts': {sv: sum(1 for i in open_ if i['sev'] == sv) for sv in C.SEVERITIES},
               'pagespeed': {k: latest.get('pagespeed', {}).get(k) for k in ('ran', 'reason', 'summary')},
               'live': {'measured': bool(latest.get('live')), 'blocked': (latest.get('live') or {}).get('blocked', ''), 'headers': (latest.get('live') or {}).get('headers')},
               'liveNote': latest.get('liveNote', ''), 'ai': latest.get('ai'), 'newPageList': latest.get('newPages', [])[:20],
               'autofixable': sum(1 for i in open_ if i['autofix'] and i['status'] in ('open', 'failed'))}
    fn, reason = _pagespeed_fn()
    return {'latest': lat, 'running': running(), 'trend': trend, 'fixes': {'fixed': fixed, 'waiting': waiting, 'failed': failed, 'plans': plans},
            'ai': ai.configured(), 'claude': HC.public(), 'pagespeed': {'available': bool(fn), 'reason': reason}, 'live': CTX.settings().get('liveUrl', ''),
            'published': CTX.PUBLISHED.exists(), 'settings': conf() if CTX.can(login, 'health.manage') else {k: v for k, v in conf().items() if k != 'email'},
            'can': {p: CTX.can(login, p) for p in ('health.audit', 'health.fix', 'health.manage', 'publish')},
            'categories': [{'id': c, 'label': l} for c, l in C.CATEGORIES], 'mail': CTX.mailer.status()['configured'],
            'seRanking': _se_ranking_connected()}


def compare(a_id, b_id):
    idx = _get('health/audits', []) or []
    a, b = _get(f'health/audit/{a_id}'), _get(f'health/audit/{b_id}')
    if not a or not b:
        raise ValueError('Choose two audits')
    if (a.get('time') or '') > (b.get('time') or ''):
        a, b = b, a
    ka = {i['key']: i for i in hydrate(a)['issues']}
    kb = {i['key']: i for i in hydrate(b)['issues']}
    older = set()
    for r in idx:
        if (r.get('time') or '') < (a.get('time') or '') and r.get('scope') == 'full':
            older |= set(_get(f'health/keys/{r["id"]}', []) or [])
    cats = []
    for cid, lab in C.CATEGORIES + [('security', 'Security')]:
        x, y = ((a.get('scores') or {}).get(cid) or {}).get('score'), ((b.get('scores') or {}).get(cid) or {}).get('score')
        cats.append({'id': cid, 'label': lab, 'before': x, 'after': y, 'change': None if x is None or y is None else y - x})
    slim = lambda i: {k: i.get(k) for k in ('key', 'title', 'sev', 'cat', 'catLabel', 'page', 'count', 'source')}
    new = [slim(kb[k]) for k in kb if k not in ka and k not in older]
    returned = [slim(kb[k]) for k in kb if k not in ka and k in older]
    return {'a': _summary(a), 'b': _summary(b), 'overall': {'before': a.get('overall'), 'after': b.get('overall')}, 'categories': cats,
            'improved': [c for c in cats if (c['change'] or 0) > 0], 'worse': [c for c in cats if (c['change'] or 0) < 0],
            'resolved': [slim(ka[k]) for k in ka if k not in kb], 'new': new, 'returned': returned}


# ---------------------------------------------------------------- fixes

def _plan_job(user, audit_id, keys, plan_id, job):
    from . import ai
    a = _get(f'health/audit/{audit_id}')
    if not a:
        raise ValueError('That audit is gone')
    h = hydrate(a)
    s = CTX.settings()
    site_url = s.get('liveUrl', '').rstrip('/')
    issues = [i for i in h['issues'] if i['autofix'] and i['status'] in ('open', 'failed') and (keys is None or i['key'] in keys)]
    by_page = {}
    skipped, rule_changes = [], []
    for i in issues:
        if i['check'] == 'urls.redirect-chain':
            ch = F.rule_change(i)
            if ch:
                ch['countBefore'] = i.get('count', 1)
                rule_changes.append(ch)
            else:
                skipped.append({'issueKey': i['key'], 'title': i['title'], 'url': i['page'], 'reason': 'The redirect is already straight, or changed since the audit'})
            continue
        if not i['page']:
            skipped.append({'issueKey': i['key'], 'title': i['title'], 'url': '', 'reason': 'Site-wide: fix it in the theme or settings'})
            continue
        rel = F.draft_rel(CTX, i['page'])
        if not rel:
            skipped.append({'issueKey': i['key'], 'title': i['title'], 'url': i['page'], 'reason': 'This page is made by the CMS (blog, forms, cookie policy…): change it where it is made'})
            continue
        by_page.setdefault(rel, []).append(i)
    changes, pages = list(rule_changes), {}
    from . import _health_claude as HC
    ai_ok, ai_why, _ = HC.gate()            # AI fixes are written by Claude with the skills, never without them
    for n, (rel, its) in enumerate(sorted(by_page.items())):
        job.step(f'Preparing fixes ({n + 1}/{len(by_page)} pages)', n + 1, len(by_page))
        p = CTX.site_path(rel, CTX.PAGE_EXT)
        text = CTX.read(p)
        pages[rel] = F.digest(text)
        d = C.Doc(text)
        need = {}
        for i in its:
            if i['autofix'] == 'ai':
                need.update(F.ai_needs(d, i, text))
        answer, ai_err = None, ''
        if need and ai_ok:
            limited = ai.allow(f'health:{user}')
            if limited:
                ai_err = limited
            else:
                try:
                    answer = F.ask_ai(d, its[0]['page'], s['siteName'], need)
                except Exception as e:
                    ai_err = str(e)[:200]
        for i in its:
            if i['autofix'] == 'ai' and (not ai_ok or ai_err):
                skipped.append({'issueKey': i['key'], 'title': i['title'], 'url': i['page'],
                                'reason': ai_err or ai_why or 'AI is not set up (Settings › Keys and connections): this needs words from you'})
                continue
            got, note = F.propose(CTX, i, rel, text, site_url, s['siteName'], ai_ok, answer)
            if not got:
                skipped.append({'issueKey': i['key'], 'title': i['title'], 'url': i['page'], 'reason': note or 'Not found on the draft page (it may come from the theme, a feature or a build step)'})
                continue
            for ch in got:
                ch['countBefore'] = i.get('count', 1)
                ch['previews'] = F.previews(text, ch['edits'])
            changes.extend(got)
    plan = {'id': plan_id, 'auditId': audit_id, 'time': now(), 'by': user, 'pages': pages, 'changes': changes, 'skipped': skipped, 'status': 'ready'}
    _put(f'health/plans/{plan_id}', plan)
    with _lock:
        idx = _get('health/plan-index', []) or []
        idx.insert(0, {'id': plan_id, 'time': plan['time'], 'by': user, 'auditId': audit_id, 'changes': len(changes), 'status': 'ready'})
        _put('health/plan-index', idx[:50])
    return {'plan': plan_id, 'changes': len(changes), 'skipped': len(skipped)}


def apply_plan(user, plan_id, change_ids, confirm_high):
    plan = _get(f'health/plans/{plan_id}')
    if not plan:
        raise ValueError('That plan is gone. Make a new one.')
    chosen = [c for c in plan['changes'] if c['id'] in change_ids and not c.get('applied')]
    if not chosen:
        raise ValueError('Choose at least one change')
    high = [c for c in chosen if c['risk'] == 'high']
    if high and confirm_high is not True:
        return {'needsConfirm': [{'id': c['id'], 'label': c['label'], 'url': c['url'], 'reasons': c['riskReasons']} for c in high]}
    batch = datetime.datetime.now().strftime('%Y%m%d%H%M%S-') + secrets.token_hex(3)
    applied, skipped, page_texts, fixes = [], [], {}, []
    rules_done = []
    for c in [c for c in chosen if c.get('kind') == 'rule']:
        try:
            before, after = _apply_rule(user, c['rule'])
        except ValueError as e:
            skipped.append({'id': c['id'], 'label': c['label'], 'reason': str(e)})
            continue
        f = {'id': secrets.token_hex(6), 'batch': batch, 'plan': plan_id, 'auditId': plan['auditId'], 'issueKey': c['issueKey'], 'check': c['check'],
             'title': c['title'], 'label': c['label'], 'url': c['url'], 'rel': '', 'kind': 'rule', 'risk': c['risk'], 'riskReasons': c['riskReasons'],
             'confirmedHighRisk': True, 'approvedBy': user, 'approvedAt': now(), 'status': 'applied', 'items': c.get('items', 1),
             'countBefore': c.get('countBefore', 1), 'edits': [], 'previews': c.get('previews', []), 'rule': {**c['rule'], 'saved': after},
             'draftCheck': {'left': 0, 'result': 'The redirect now goes straight to the final address'}, 'sharedPages': []}
        fixes.append(f)
        rules_done.append(f['rule'])
        applied.append({'id': c['id'], 'fix': f['id'], 'label': c['label']})
        c['applied'] = f['id']
    by_rel = {}
    for c in [c for c in chosen if c.get('kind') != 'rule']:
        by_rel.setdefault(c['rel'], []).append(c)
    for rel, cs in by_rel.items():
        p = CTX.site_path(rel, CTX.PAGE_EXT)
        if not p or not p.is_file():
            skipped += [{'id': c['id'], 'label': c['label'], 'reason': 'The page is gone'} for c in cs]
            continue
        if not all(c['rel'] == rel for c in cs) or rel not in plan['pages']:
            skipped += [{'id': c['id'], 'label': c['label'], 'reason': 'Refused: a change outside its issue\'s page'} for c in cs]
            continue
        with CTX.lock:
            text = CTX.read(p)
            if F.digest(text) != plan['pages'][rel]:
                skipped += [{'id': c['id'], 'label': c['label'], 'reason': 'The page changed after the plan was made. Make a new plan.'} for c in cs]
                continue
            try:
                new = F.apply_edits(text, [e for c in cs for e in c['edits']])
            except ValueError as e:
                skipped += [{'id': c['id'], 'label': c['label'], 'reason': str(e)} for c in cs]
                continue
            if '<html' not in new.lower():
                skipped += [{'id': c['id'], 'label': c['label'], 'reason': 'Refused: the result was not a page'} for c in cs]
                continue
            CTX.write_text(p, new, user, 'website health fix')
        shared = CTX.sync_parts(rel, new, user)
        page_texts[rel] = {'before': text, 'after': new, 'shared': shared}
        for c in cs:
            # a finding of an SEO skill run (features/seoskills.py) has no built-in check to run again on the draft
            left = None if str(c.get('check', '')).startswith('skill.') else F.still_there(CTX, c['check'], rel, new, CTX.settings())
            f = {'id': secrets.token_hex(6), 'batch': batch, 'plan': plan_id, 'auditId': plan['auditId'], 'issueKey': c['issueKey'], 'check': c['check'],
                 'title': c['title'], 'label': c['label'], 'url': c['url'], 'rel': rel, 'kind': c['kind'], 'risk': c['risk'], 'riskReasons': c['riskReasons'],
                 'confirmedHighRisk': c['risk'] == 'high', 'approvedBy': user, 'approvedAt': now(), 'status': 'applied', 'items': c.get('items', 1),
                 'countBefore': c.get('countBefore', 1), 'edits': F.with_context(text, c['edits']), 'previews': c.get('previews', []),
                 'draftCheck': None if left is None else {'left': left, 'result': 'the problem is gone from the draft' if left == 0 else f'the problem is still on the draft ({left})'},
                 'sharedPages': shared, **({'source': c['source']} if c.get('source') else {})}
            fixes.append(f)
            applied.append({'id': c['id'], 'fix': f['id'], 'label': c['label']})
            c['applied'] = f['id']
    if fixes:
        _put(f'health/batch/{batch}', {'id': batch, 'time': now(), 'by': user, 'plan': plan_id, 'pages': page_texts, 'rules': rules_done,
                                       'fixes': [f['id'] for f in fixes]})
        with _lock:
            allf = _get('health/fixes', []) or []
            _put('health/fixes', (fixes + allf)[:1000])
        CTX.store.log('health fixes', 'health:fixes', f'Applied {len(fixes)} website health fix{"es" if len(fixes) != 1 else ""} to {len(page_texts)} draft page{"s" if len(page_texts) != 1 else ""}',
                      batch=batch)
    plan['status'] = 'applied' if all(c.get('applied') for c in plan['changes']) else 'partial'
    _put(f'health/plans/{plan_id}', plan)
    with _lock:
        idx = _get('health/plan-index', []) or []
        for r in idx:
            if r['id'] == plan_id:
                r['status'] = plan['status']
        _put('health/plan-index', idx)
    return {'batch': batch if fixes else None, 'applied': applied, 'skipped': skipped, 'pages': sorted(page_texts),
            'shared': sorted({x for t in page_texts.values() for x in t['shared']})}


def _apply_rule(user, rule):
    """Point one redirect straight at its final address, through the URL registry (logged there as a migration)."""
    from . import _urls_core as UC
    from . import urls as UF
    with UC.lock:
        r0 = next((x for x in UC.rules_doc()['rules'] if x.get('id') == rule['id']), None)
        if not r0 or r0.get('to') != rule['before'] or r0.get('from') != rule['from']:
            raise ValueError('The redirect changed after the plan was made. Make a new plan.')
        before = dict(r0)
        reg, rd = UC.sync(user=user)            # the registry straightens chains when it syncs; then the rule may be done already
        r = next((x for x in rd['rules'] if x.get('id') == rule['id']), None)
        if not r:
            raise ValueError('The redirect is gone')
        if r.get('to') != rule['after']:
            UF.add_rule(rd, reg, {'from': r['from'], 'to': rule['after'], 'code': 301, 'note': r.get('note', '')}, user, rid=r['id']).pop('notes', None)
            UC.save(UC.RULES, rd)
            UC.sync(user=user)
        after = dict(next(x for x in rd['rules'] if x.get('id') == rule['id']))
        UC.add_migration({'kind': 'redirect', 'user': user, 'before': before, 'after': after, 'summary': f'Website health fix: {r["from"]} goes straight to {after["to"]}'})
    return before, after


def _undo_rule(user, rule):
    """Put a redirect back where it pointed before the fix (the registry may straighten it again when it next syncs)."""
    from . import _urls_core as UC
    with UC.lock:
        rd = UC.rules_doc()
        r = next((x for x in rd['rules'] if x.get('id') == rule['id']), None)
        if not r:
            raise ValueError(f'The redirect from {rule["from"]} is gone')
        if r.get('to') != rule['after']:
            raise ValueError(f'The redirect from {rule["from"]} changed after the fix. Change it in the URLs tab.')
        before = dict(r)
        r['to'] = rule['before']
        r['changed'] = UC.now()
        UC.save(UC.RULES, rd)
        UC.add_migration({'kind': 'redirect', 'user': user, 'before': before, 'after': dict(r), 'summary': f'Undid a website health fix: {r["from"]} → {r["to"]} again'})


def publish_batch(user, batch):
    b = _get(f'health/batch/{batch}')
    if not b:
        raise ValueError('No such batch')
    paths = sorted(set(b['pages']) | {x for t in b['pages'].values() for x in t.get('shared') or []})
    if not paths and b.get('rules'):
        paths = ['index.html']          # redirects go out with any publish: send the home page, which this batch did not change
    target = CTX.first_env()
    entry = CTX.publish(user, f'Website health fixes ({len(b["fixes"])})', target, only=paths)
    return {'env': target, 'production': target == CTX.PROD, 'paths': paths, 'entry': entry.get('id')}


def rollback(user, fix_id=None, batch=None):
    with _lock:
        fixes = _get('health/fixes', []) or []
    if batch:
        b = _get(f'health/batch/{batch}')
        if not b:
            raise ValueError('No such batch')
        mine = [f for f in fixes if f.get('batch') == batch and f.get('status') != 'rolled_back']
        done = []
        for rel, t in b['pages'].items():
            p = CTX.site_path(rel, CTX.PAGE_EXT)
            if not p or not p.is_file():
                raise ValueError(f'{R.where(CTX.page_url(rel))} is gone')
            with CTX.lock:
                cur = CTX.read(p)
                if cur == t['after']:
                    new = t['before']
                else:
                    new = cur
                    for f in [f for f in mine if f['rel'] == rel]:
                        new = F.undo_edits(new, f['edits'])
                CTX.write_text(p, new, user, 'undo website health fixes')
            CTX.sync_parts(rel, new, user)
            done.append(rel)
        for f in mine:
            if f.get('rule'):
                _undo_rule(user, f['rule'])
                done.append(f['rule']['from'])
        ids = {f['id'] for f in mine}
    else:
        f = next((x for x in fixes if x['id'] == fix_id), None)
        if not f:
            raise ValueError('No such fix')
        if f.get('status') == 'rolled_back':
            raise ValueError('That fix was undone already')
        if f.get('rule'):
            _undo_rule(user, f['rule'])
            ids, done = {fix_id}, [f['rule']['from']]
            return _mark_undone(user, ids, done)
        p = CTX.site_path(f['rel'], CTX.PAGE_EXT)
        if not p or not p.is_file():
            raise ValueError('The page is gone')
        with CTX.lock:
            new = F.undo_edits(CTX.read(p), f['edits'])
            CTX.write_text(p, new, user, 'undo website health fix')
        CTX.sync_parts(f['rel'], new, user)
        ids, done = {fix_id}, [f['rel']]
    return _mark_undone(user, ids, done)


def _mark_undone(user, ids, done):
    with _lock:
        fixes = _get('health/fixes', []) or []
        for f in fixes:
            if f['id'] in ids:
                was = f.get('status')
                f.update({'status': 'rolled_back', 'rolledBackBy': user, 'rolledBackAt': now(), 'wasLive': was in ('published', 'verified', 'failed')})
        _put('health/fixes', fixes)
    CTX.store.log('health undo', 'health:fixes', f'Undid {len(ids)} website health fix{"es" if len(ids) != 1 else ""} on {", ".join(R.where(CTX.page_url(r)) if r.endswith((".html", ".htm")) else r for r in done)}')
    return {'undone': len(ids), 'pages': done}


def suggest(user, audit_id, key):
    """An AI suggestion for one issue that has no automatic fix: what to do on this page, labelled AI."""
    from . import ai
    a = _get(f'health/audit/{audit_id}')
    i = next((x for x in hydrate(a)['issues'] if x['key'] == key), None) if a else None
    if not i:
        raise ValueError('No such issue')
    from . import _health_claude as HC
    ok, why, _ = HC.gate()
    if not ok:
        raise ValueError(why)
    limited = ai.allow(f'health:{user}')
    if limited:
        raise ValueError(limited)
    data = ''
    if i['page']:
        f = C.Build(CTX.PUBLISHED).follow(i['page'])
        if f.get('rel'):
            data = F.page_data(C.Doc(CTX.read(CTX.PUBLISHED / f['rel'])), i['page'], CTX.settings()['siteName'])
    items = '\n'.join('- ' + str(x.get('label', ''))[:200] for x in (i.get('items') or [])[:15])
    prompt = (f'{F.DATA_RULES}\n\nA website audit found this issue. Suggest how the site owner can fix it on this page.\n'
              f'Issue: {i["title"]}. {i["explain"]}\nWhere: {i["page"] or "the whole site"}\n\n<page_data>\nFound:\n{items.replace("page_data>", "page-data>")}\n\n{data[:7000]}\n</page_data>\n\n'
              'Answer with one JSON object: {"summary": what to change, at most 300 characters, "steps": up to 5 short steps, '
              '"code": a short HTML or CSS snippet they could paste, or null}. Plain words, no Markdown. Use [placeholders] for anything the page data does not state.')
    try:
        raw = ai.unfence(ai.call(prompt, effort='low', max_tokens=2000, task='fix'), 'json')
    except ai.AIError as e:
        raise ValueError(str(e))
    try:
        obj = json.loads(raw)
    except ValueError:
        raise ValueError('The AI answer was not valid JSON. Try again.')
    if not isinstance(obj, dict):
        raise ValueError('The AI answer did not follow the format. Try again.')
    steps = [F.plain(s, 240) for s in (obj.get('steps') or []) if isinstance(s, str)][:5] if isinstance(obj.get('steps'), list) else []
    code = obj.get('code') if isinstance(obj.get('code'), str) else ''
    code = ai.sanitise(code)[:3000] if code and '<' in code else code[:3000]
    return {'summary': F.plain(obj.get('summary') if isinstance(obj.get('summary'), str) else '', 300), 'steps': steps, 'code': code, 'label': 'Claude with the SEO skill'}


# ---------------------------------------------------------------- admin API

def _audit_or_latest(q):
    aid = q.get('id') or ''
    if aid:
        if not re.fullmatch(r'[\w-]{6,40}', aid):
            raise ValueError('No such audit')
        a = _get(f'health/audit/{aid}')
    else:
        a = _latest(full=True) or _latest(full=False)
    return a


def get_health(h, login):
    h.json(overview_data(login))


def post_audit_start(h, login):
    b = h.body_json()
    pages = [str(x) for x in (b.get('pages') or [])][:200] or None
    try:
        aid = start_audit(login, 'manual', set(pages) if pages else None)
    except Busy as e:
        return h.json({'error': 'An audit is already running for this site.', 'running': str(e)}, 409)
    h.json({'id': aid, 'running': running()})


def get_audit_progress(h, login):
    r = running()
    aid = h.query().get('id', '')
    if r and (not aid or r['id'] == aid):
        return h.json({'state': 'running', **r})
    row = next((x for x in _get('health/audits', []) or [] if x['id'] == aid), None) if aid else None
    h.json({'state': (row or {}).get('status', 'gone'), 'audit': row})


def post_audit_cancel(h, login):
    aid = str(h.body_json().get('id') or '')
    with _lock:
        if not _run or (aid and _run['id'] != aid):
            raise ValueError('No audit is running')
        _run['cancel'].set()
    h.json({'ok': True})


def get_audits(h, login):
    h.json({'audits': _get('health/audits', []) or [], 'running': running()})


def get_audit(h, login):
    a = _audit_or_latest(h.query())
    if not a:
        return h.json({'audit': None})
    h.json({'audit': hydrate(a)})


def get_compare(h, login):
    q = h.query()
    h.json(compare(q.get('a', ''), q.get('b', '')))


def get_report_pdf(h, login):
    a = _audit_or_latest(h.query())
    if not a:
        return h.fail('No audit yet', 404)
    data = R.pdf(hydrate(a), CTX.settings()['siteName'], site_of(a))
    at = re.sub(r'[^a-z0-9]+', '-', R.host(site_of(a)).lower()).strip('-')[:60]
    name = f'website-health-{at + "-" if at else ""}{a["id"][:15]}.pdf'
    h.send(data, 'application/pdf', headers=[('Content-Disposition', f'{"inline" if h.query().get("inline") else "attachment"}; filename="{name}"')])


def post_issue_state(h, login):
    b = h.body_json()
    key, status = str(b.get('key') or ''), str(b.get('status') or '')
    if not re.fullmatch(r'[0-9a-f]{16}', key) or status not in ('ignored', 'manual', 'open'):
        raise ValueError('Choose an issue and what to do with it')
    reason = str(b.get('reason') or '').strip()[:300]
    if status == 'ignored' and not reason:
        raise ValueError('Say why this issue is ignored')
    page = str(b.get('page') or '')[:300]
    with _lock:
        states = _get('health/states', {}) or {}
        if status == 'open':
            states.pop(key, None)
        else:
            states[key] = {'status': status, 'reason': reason, 'by': login, 'time': now(), 'page': page, 'title': str(b.get('title') or '')[:200]}
        CTX.store.put('health/states', states, note=f'{"Ignored" if status == "ignored" else "Marked fixed by hand" if status == "manual" else "Reopened"} a website health issue')
    h.json({'ok': True, 'status': status})


def post_fixes_plan(h, login):
    b = h.body_json()
    aid = str(b.get('auditId') or '')
    if not _get(f'health/audit/{aid}'):
        raise ValueError('No such audit')
    keys = [str(k) for k in b.get('keys') or []][:500] or None
    plan_id = secrets.token_hex(6)
    job = CTX.jobs.start('Preparing website health fixes', lambda j: _plan_job(login, aid, set(keys) if keys else None, plan_id, j), login)
    h.json({'job': job.id, 'plan': plan_id})


def get_fixes_plan(h, login):
    pid = h.query().get('id', '')
    plan = _get(f'health/plans/{pid}') if re.fullmatch(r'[0-9a-f]{12}', pid or '') else None
    if not plan:
        return h.fail('No such plan', 404)
    h.json(plan)


def get_fixes_preview(h, login):
    """A proposed change shown as the page would look (sandboxed: no scripts run)."""
    q = h.query()
    plan = _get(f'health/plans/{q.get("plan", "")}') if re.fullmatch(r'[0-9a-f]{12}', q.get('plan', '')) else None
    c = next((x for x in (plan or {}).get('changes', []) if x['id'] == q.get('change')), None)
    if not c:
        return h.send('Not found', 'text/plain; charset=utf-8', 404)
    p = CTX.site_path(c['rel'], CTX.PAGE_EXT)
    text = CTX.read(p)
    if q.get('side') != 'before':
        try:
            text = F.apply_edits(text, c['edits'])
        except ValueError as e:
            return h.send(str(e), 'text/plain; charset=utf-8', 409)
    text = CTX.transform_page(text, c['rel'], 'preview')
    base = '/admin/preview/' + (c['rel'].rsplit('/', 1)[0] + '/' if '/' in c['rel'] else '')
    text = re.sub(r'<head([^>]*)>', lambda m: f'<head{m.group(1)}><base href="{base}">', CTX.preview_html(text), count=1, flags=re.I)
    # no scripts, forms or popups; the admin's own origin kept, so the page's styles, pictures and fonts load with the
    # sign-in cookie (a sandbox with no origin sends none, and every file came back as the sign-in page)
    h.send(text, 'text/html; charset=utf-8', headers=[('Content-Security-Policy', "sandbox allow-same-origin; script-src 'none'; object-src 'none'"),
                                                     ('X-Frame-Options', 'SAMEORIGIN')])


def post_fixes_apply(h, login):
    b = h.body_json()
    out = apply_plan(login, str(b.get('plan') or ''), {str(x) for x in b.get('changes') or []}, b.get('confirmHighRisk'))
    if out.get('needsConfirm'):
        return h.json({**out, 'error': 'These changes need a second confirmation.'}, 409)
    h.json(out)


def post_fixes_publish(h, login):
    if not CTX.can(login, 'publish'):
        return h.fail('Your role does not allow publishing. Ask an editor or admin to publish the fixed pages.', 403)
    h.json(publish_batch(login, str(h.body_json().get('batch') or '')))


def post_fixes_rollback(h, login):
    b = h.body_json()
    h.json(rollback(login, fix_id=str(b.get('fix') or '') or None, batch=str(b.get('batch') or '') or None))


def get_fixes(h, login):
    fixes = _get('health/fixes', []) or []
    h.json({'fixes': [{k: v for k, v in f.items() if k != 'edits'} for f in fixes[:300]], 'plans': _get('health/plan-index', []) or []})


def post_suggest(h, login):
    b = h.body_json()
    h.json(suggest(login, str(b.get('auditId') or ''), str(b.get('key') or '')))


def get_notifications(h, login):
    items = _get('health/notifications', []) or []
    out = [{**{k: v for k, v in i.items() if k != 'readBy'}, 'read': login in (i.get('readBy') or [])} for i in items[:int(h.query().get('limit') or 50)]]
    h.json({'items': out, 'unread': sum(1 for i in items if login not in (i.get('readBy') or []))})


def post_notifications_read(h, login):
    b = h.body_json()
    ids = set(str(x) for x in b.get('ids') or [])
    with _lock:
        items = _get('health/notifications', []) or []
        for i in items:
            if (b.get('all') or i['id'] in ids) and login not in i.setdefault('readBy', []):
                i['readBy'].append(login)
        _put('health/notifications', items)
    h.json({'ok': True, 'unread': sum(1 for i in items if login not in (i.get('readBy') or []))})


EMAIL = re.compile(r'^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$')


def post_settings(h, login):
    b = h.body_json()
    with _lock:
        c = conf()
        if 'schedule' in b:
            if b['schedule'] not in ('off', 'weekly', 'monthly'):
                raise ValueError('Choose off, weekly or monthly')
            c['schedule'] = b['schedule']
        if 'seRanking' in b:
            c['seRanking'] = bool(b['seRanking'])
        if 'email' in b:
            e = b['email'] or {}
            rec = e.get('recipients', c['email']['recipients'])
            if isinstance(rec, str):
                rec = re.split(r'[\s,;]+', rec)
            rec = [r.strip().lower() for r in rec if r and r.strip()]
            bad = [r for r in rec if not EMAIL.match(r)]
            if bad:
                raise ValueError(f'{bad[0]} is not an email address')
            if e.get('mode', c['email']['mode']) not in ('off', 'every', 'critical'):
                raise ValueError('Choose when to email audit reports')
            if e.get('summary', c['email']['summary']) not in ('off', 'weekly', 'monthly'):
                raise ValueError('Choose how often to email a summary')
            c['email'] = {'recipients': rec[:20], 'mode': e.get('mode', c['email']['mode']), 'summary': e.get('summary', c['email']['summary']),
                          'fixAlerts': bool(e.get('fixAlerts', c['email']['fixAlerts'])), 'submissionAlerts': bool(e.get('submissionAlerts', c['email']['submissionAlerts']))}
        CTX.store.put('health/settings', {k: c[k] for k in DEFAULTS if k in c}, note='Changed Website health settings')
    h.json(conf())


def post_email_test(h, login):
    prefs = conf()['email']
    to = [r for r in prefs.get('recipients') or [] if r]
    if not to:
        raise ValueError('Add a recipient first')
    if not CTX.mailer.status()['configured']:
        raise ValueError('Email is not set up. Add a provider in Settings › Keys and connections.')
    a = _latest(full=True)
    if not a:
        raise ValueError('Run an audit first: the test sends the latest report')
    subject, html_, text = R.email_audit(hydrate(a), CTX.settings()['siteName'], admin_link(f'/admin/health/audit?id={a["id"]}'), site_url=site_of(a))
    CTX.mailer.send(to, '[Test] ' + subject, html_, text)
    h.json({'ok': True, 'to': to})


ROUTES = {
    ('GET', 'health'): ('health.view', get_health),
    ('POST', 'health/audit/start'): ('health.audit', post_audit_start),
    ('GET', 'health/audit/progress'): ('health.view', get_audit_progress),
    ('POST', 'health/audit/cancel'): ('health.audit', post_audit_cancel),
    ('GET', 'health/audits'): ('health.view', get_audits),
    ('GET', 'health/audit'): ('health.view', get_audit),
    ('GET', 'health/compare'): ('health.view', get_compare),
    ('GET', 'health/report.pdf'): ('health.view', get_report_pdf),
    ('POST', 'health/issue/state'): ('health.fix', post_issue_state),
    ('POST', 'health/fixes/plan'): ('health.fix', post_fixes_plan),
    ('GET', 'health/fixes/plan'): ('health.view', get_fixes_plan),
    ('GET', 'health/fixes/preview'): ('health.view', get_fixes_preview),
    ('POST', 'health/fixes/apply'): ('health.fix', post_fixes_apply),
    ('POST', 'health/fixes/publish'): ('health.fix', post_fixes_publish),
    ('POST', 'health/fixes/rollback'): ('health.fix', post_fixes_rollback),
    ('GET', 'health/fixes'): ('health.view', get_fixes),
    ('POST', 'health/suggest'): ('health.fix', post_suggest),
    ('GET', 'health/notifications'): ('site.view', get_notifications),
    ('POST', 'health/notifications/read'): ('site.view', post_notifications_read),
    ('POST', 'health/settings'): ('health.manage', post_settings),
    ('POST', 'health/email/test'): ('health.manage', post_email_test),
}


# ---------------------------------------------------------------- hooks

def after_publish(env, entry, ctx):
    """A production publish: notify, note a new sitemap, mark fixes as live and check the published pages."""
    if env != ctx.PROD:
        return
    rels = [r for r in entry.get('pages') or [] if not ctx.shadowed_by_app(r)]
    if entry.get('rollback'):
        notify('page_published', 'The live site went back to the version before', f'By {entry.get("user")}.', '/admin/publish')
    elif rels:
        notify('page_published', f'Published {len(rels)} page{"s" if len(rels) != 1 else ""} to the live site',
               ', '.join(R.where(ctx.page_url(r)) for r in rels[:6]) + (' and more' if len(rels) > 6 else '') + f' — by {entry.get("user")}.', '/admin/publish')
    sm = ctx.PUBLISHED / 'sitemap.xml'
    try:
        hsh = hashlib.sha1(re.sub(rb'<lastmod>.*?</lastmod>', b'', sm.read_bytes())).hexdigest() if sm.is_file() else ''
    except OSError:
        hsh = ''
    with _lock:
        marks = _get('health/marks', {}) or {}
        old = marks.get('sitemap')
        marks['sitemap'] = hsh
        _put('health/marks', marks)
    if hsh and old is not None and old != hsh:
        notify('sitemap_regenerated', 'The sitemap changed', 'Publishing wrote a new sitemap.xml with a different list of pages.', '/admin/health/audit')
    urls = set()
    with _lock:
        fixes = _get('health/fixes', []) or []
        changed = False
        for f in fixes:
            if f.get('status') == 'applied' and (f['rel'] in rels or f.get('rule')):
                f['status'], f['publishedAt'], f['publishedBy'] = 'published', now(), entry.get('user')
                changed = True
        if changed:
            _put('health/fixes', fixes)
    for r in rels:
        urls.add(ctx.page_url(r))
    if not urls or not ctx.PUBLISHED.exists():
        return
    try:
        start_audit(entry.get('user') or 'system', 'publish', urls)
    except Busy:
        with _lock:
            _queued.update(urls)
    except ValueError:
        pass


def _scheduler():
    while True:
        time.sleep(TICK)
        if delivery.off():                  # a copy of a site: the original does these
            continue
        try:
            c = conf()
            from . import _health_claude as HC
            if c['schedule'] in ('weekly', 'monthly') and CTX.PUBLISHED.exists() and not _run and HC.gate()[0]:
                last = _latest(full=True)
                last_t = parse_time((last or {}).get('time')) if last else None
                every = datetime.timedelta(days=7 if c['schedule'] == 'weekly' else 30)
                if not last_t or datetime.datetime.now() - last_t >= every:
                    start_audit('system', 'schedule')
            s = c['email'].get('summary')
            if s in ('weekly', 'monthly'):
                key = _summary_period(s, datetime.datetime.now())
                if key not in (_get('health/mail', {}) or {}):
                    email_summary(s)
        except Busy:
            pass
        except Exception:
            import traceback
            traceback.print_exc()


def on_start(ctx):
    global CTX
    CTX = ctx
    _url_checks_words()
    with _lock:                         # an audit left "running" by a stopped server did not finish
        idx = _get('health/audits', []) or []
        stale = False
        for r in idx:
            if r.get('status') == 'running':
                r.update({'status': 'failed', 'error': 'The server stopped while the audit ran'})
                stale = True
        if stale:
            _put('health/audits', idx)
    threading.Thread(target=_scheduler, daemon=True, name='health-schedule').start()
