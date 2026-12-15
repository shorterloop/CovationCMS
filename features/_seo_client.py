"""Client reports for SEO skills: a branded search report for a period (the last 7 or 30 days), made from what the CMS
already keeps, so it uses no Claude and no SE Ranking credits:

  tracking    visits from search, keywords, page one, authority, links and Search Console clicks, then against now
  rankings    visibility and average position from the rank tracker, the keywords that moved most
  AI search   share of voice per engine
  links       sites that started and stopped linking
  work done   fixes approved and published on the site, blog drafts written, tasks done, skill runs
  next        what needs a look, open problems Claude can fix, open tasks

Branding: the report's name (an agency or the site), the client's name, a logo, a colour, an opening note and a contact line;
no Covation Labs branding. Each report is kept as self-contained HTML (no scripts; prints to PDF from the browser) and can be
downloaded as PDF, emailed (mailer.py) and shared by a private link (an unguessable token, served at /_seo/report?t=...
without sign-in, never indexed, turned off at any time). A monthly schedule makes and emails it.

Storage: 'seoskills/client' (the settings), 'seoskills/reports' (the list, newest first), 'seoskills/report/<id>' (one report:
its HTML and Markdown).
"""
import datetime
import hmac
import re
import secrets

from . import _markdown as MD
from . import _seo_track as T
from . import _seo_ranks as RK
from . import _seo_aivis as AV

CONF, INDEX, ONE = 'seoskills/client', 'seoskills/reports', 'seoskills/report/'
PATH = '/_seo/report'
KEEP = 24
SECTIONS = ('tracking', 'rankings', 'ai', 'links', 'work', 'next')
DEFAULT_COLOUR = '#2b4c7e'
_S = None                        # features.seoskills, for the public route


def conf(S):
    c = S._get(CONF, {}) or {}
    return {'title': '', 'client': '', 'logo': '', 'colour': DEFAULT_COLOUR, 'intro': '', 'contact': '', 'sections': list(SECTIONS), 'days': 30,
            'emails': [], 'every': 'off', 'next': '', 'by': '', 'share': False, 'error': '', **c}


def save(S, login, b):
    c = conf(S)
    text = lambda k, n: re.sub(r'[ \t]+', ' ', str(b.get(k) or '')).strip()[:n]
    logo = text('logo', 500)
    if logo and not re.fullmatch(r'(https://|/)[^\s"\'<>()]+', logo):
        raise ValueError('The logo is an image address starting with https:// or /, such as one copied from Media.')
    colour = text('colour', 7) or DEFAULT_COLOUR
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', colour):
        raise ValueError('The colour is a hex code such as #2b4c7e.')
    emails = [e.strip().lower() for e in re.split(r'[\s,;]+', str(b.get('emails') or '')) if e.strip()][:10]
    bad = [e for e in emails if not re.fullmatch(r'[^@\s<>"]+@[^@\s<>"]+\.[a-z]{2,}', e)]
    if bad:
        raise ValueError(f'Not an email address: {bad[0][:60]}')
    every = b.get('every') if b.get('every') in ('off', 'monthly') else 'off'
    if every == 'monthly' and not emails:
        raise ValueError('Add who gets the monthly report by email.')
    sections = [s for s in SECTIONS if s in (b.get('sections') or [])] or list(SECTIONS)
    with S._lock:
        c.update(title=text('title', 80), client=text('client', 80), logo=logo, colour=colour.lower(), intro=str(b.get('intro') or '').strip()[:1500],
                 contact=text('contact', 200), sections=sections, days=7 if str(b.get('days')) == '7' else 30, emails=emails, every=every, by=login,
                 share=bool(b.get('share')), error='',
                 next=c['next'] if every == 'monthly' and c.get('every') == 'monthly' and c.get('next') else
                 (T._iso(T._utc() + datetime.timedelta(days=30)) if every == 'monthly' else ''))
        S._put(CONF, {k: v for k, v in c.items()})
    return c


# ---------------------------------------------------------------- the numbers for a period

def _then(rows, start):
    """The check closest to the start of the period: the newest one at or before it, else the oldest in it."""
    older = [r for r in rows if (T._parse(r.get('time')) or T._utc()) <= start]
    return older[0] if older else (rows[-1] if rows else None)


def gather(S, days):
    end = T._utc()
    start = end - datetime.timedelta(days=days)
    out = {'from': start, 'to': end, 'days': days}
    rows = T.history(S)
    t = T.track(S)
    same = [r for r in rows if rows and r.get('site') == rows[0].get('site') and r.get('country') == rows[0].get('country')]
    if same:
        now, then = same[0], _then(same[1:], start)
        full = T.full(S, now)
        out['tracking'] = {'site': now.get('site'), 'country': now.get('country'), 'time': now['time'], 'now': now.get('domain') or {}, 'gsc': now.get('gsc') or {},
                           'then': (then or {}).get('domain') or {}, 'thenGsc': (then or {}).get('gsc') or {}, 'thenTime': (then or {}).get('time'),
                           'trend': [r['domain'].get('traffic') for r in reversed(same[:26]) if r.get('domain')], 'alerts': now.get('alerts') or [],
                           'links': (full or {}).get('links') or {}, 'competitors': now.get('competitors') or []}
    rk = RK.history(S)
    if rk:
        sm = [r for r in rk if RK._same(r, rk[0]['site'], rk[0]['country'], rk[0].get('region'))]
        now, then = sm[0], _then(sm[1:], start)
        dev = 'mobile' if 'mobile' in now.get('devices', []) and 'desktop' not in now.get('devices', []) else 'desktop'
        a, b = RK._snap(S, now) or {}, RK._snap(S, then) or {}
        moves = []
        for k, r in (a.get('rows') or {}).items():
            o = (b.get('rows') or {}).get(k)
            if r['device'] == dev:
                moves.append({'keyword': r['keyword'], 'now': r['position'], 'then': (o or {}).get('position'), 'url': r.get('url') or '', 'own': r.get('own') or []})
        moves.sort(key=lambda m: (m['now'] or 999))
        out['rankings'] = {'device': dev, 'region': now.get('region') or '', 'now': (now.get('summary') or {}).get(dev) or {},
                           'then': ((then or {}).get('summary') or {}).get(dev) or {}, 'keywords': moves[:25], 'alerts': now.get('alerts') or []}
    av = AV.history(S)
    if av:
        sm = [r for r in av if r.get('site') == av[0].get('site')]
        now, then = sm[0], _then(sm[1:], start)
        out['ai'] = {'sov': now.get('sov'), 'thenSov': (then or {}).get('sov'), 'engines': now.get('engines') or {}, 'thenEngines': (then or {}).get('engines') or {},
                     'alerts': now.get('alerts') or []}
    # work done in the period
    fixes = []
    try:
        from . import health
        for f in health._get('health/fixes', []) or []:
            at = T._parse(f.get('approvedAt'))
            if at and at >= start and f.get('status') != 'rolled_back':
                fixes.append({'label': f.get('label') or f.get('title') or '', 'url': f.get('url') or '', 'published': f.get('status') in ('published', 'verified')})
    except Exception:
        pass
    runs, drafts, tasks = [], [], []
    for r in S._get(S.RUNS, []) or []:
        at = T._parse(r.get('time'))
        if not at:
            continue
        if at >= start and r.get('status') == 'done':
            runs.append(r['title'])
        full = S._get(S.RUN + r['id']) or {}
        for d in full.get('drafts') or []:
            if d.get('status') == 'written' and (T._parse(d.get('writtenAt')) or at) >= start:
                drafts.append(d['title'])
        for x in full.get('tasks') or []:
            if x.get('status') == 'done' and (T._parse(x.get('doneAt')) or at) >= start:
                tasks.append(x['title'])
    out['work'] = {'fixes': fixes, 'drafts': drafts, 'tasks': tasks, 'runs': runs}
    # what is next: the newest run per skill and target
    seen, open_fix, open_tasks = set(), 0, 0
    for r in S._get(S.RUNS, []) or []:
        k = (r.get('skill'), r.get('target'))
        if k in seen or r.get('status') != 'done':
            continue
        seen.add(k)
        open_fix += r.get('fixable') or 0
        open_tasks += r.get('tasks') or 0
    out['next'] = {'alerts': [a for a in (out.get('tracking') or {}).get('alerts', []) + (out.get('rankings') or {}).get('alerts', []) + (out.get('ai') or {}).get('alerts', [])
                              if not a.get('good')], 'fixable': open_fix, 'tasks': open_tasks}
    out['site'] = t.get('domain') or S.site_domain()
    return out


# ---------------------------------------------------------------- the report as HTML and Markdown

def _e(s):
    return MD.esc(str(s if s is not None else ''))


def _n(v):
    if v is None:
        return '–'
    v = float(v)
    return f'{v:,.0f}' if abs(v) >= 100 or v.is_integer() else f'{v:,.1f}'


def _change(now, then, lower_better=False, pct=True):
    if now is None or then is None:
        return '', ''
    d = float(now) - float(then)
    if d == 0:
        return 'no change', 'flat'
    good = (d < 0) if lower_better else (d > 0)
    p = f' ({d / float(then) * 100:+.0f}%)' if pct and then else ''
    return f'{"+" if d > 0 else "−"}{_n(abs(d))}{p}', 'up' if good else 'down'


def _spark(values, colour):
    v = [float(x) for x in values if x is not None]
    if len(v) < 2:
        return ''
    lo, hi, w, h = min(v), max(v), 160, 36
    step = w / (len(v) - 1)
    pts = ' '.join(f'{i * step:.1f},{h - 3 - ((x - lo) / ((hi - lo) or 1)) * (h - 6):.1f}' for i, x in enumerate(v))
    return f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" aria-hidden="true"><polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="2"/></svg>'


def _period(g):
    f, t = g['from'], g['to']
    return f'{f.day} {f:%b %Y} – {t.day} {t:%b %Y}' if f.year != t.year else f'{f.day} {f:%b} – {t.day} {t:%b %Y}'


def _sentences(g):
    out = []
    tr = g.get('tracking')
    if tr:
        a, b = tr['now'].get('traffic'), tr['then'].get('traffic')
        if a is not None and b:
            pct = (a - b) / b * 100
            out.append(f'Visits from search {"rose" if pct > 0 else "fell" if pct < 0 else "held"} {abs(pct):.0f}% to {_n(a)} a month.' if round(pct) else f'Visits from search held at {_n(a)} a month.')
        a, b = tr['now'].get('top10'), tr['then'].get('top10')
        if a is not None and b is not None and a != b:
            out.append(f'{_n(a)} keywords are on page one, {"up" if a > b else "down"} from {_n(b)}.')
    rk = g.get('rankings')
    if rk and rk['now'].get('visibility') is not None and rk['then'].get('visibility') is not None:
        out.append(f'Visibility in Google is {rk["now"]["visibility"]:g}%, against {rk["then"]["visibility"]:g}% at the start of the period.')
    ai = g.get('ai')
    if ai and ai.get('sov') is not None:
        out.append(f'AI search engines give the site {ai["sov"]:g}% share of voice' + (f', against {ai["thenSov"]:g}% before.' if ai.get('thenSov') is not None else '.'))
    w = g['work']
    done = [x for x in (f'{len(w["fixes"])} fix{"es" if len(w["fixes"]) != 1 else ""} to pages' if w['fixes'] else '',
                        f'{len(w["drafts"])} new post{"s" if len(w["drafts"]) != 1 else ""} drafted' if w['drafts'] else '',
                        f'{len(w["tasks"])} task{"s" if len(w["tasks"]) != 1 else ""} done' if w['tasks'] else '') if x]
    if done:
        out.append('Work done: ' + ', '.join(done) + '.')
    return out


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f4f5f7;color:#1d2330;font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.page{max-width:880px;margin:0 auto;padding:40px 32px 48px;background:#fff}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:24px;padding-bottom:24px;border-bottom:4px solid var(--b)}
header img{max-height:56px;max-width:220px}
h1{font-size:28px;line-height:1.2;margin:0 0 4px;color:var(--b)}h2{font-size:19px;margin:36px 0 12px;color:var(--b)}h3{font-size:15px;margin:16px 0 8px}
.muted{color:#5d6576}.small{font-size:13px}
.lead{font-size:16px;margin:20px 0 0;white-space:pre-line}
.highlights{margin:20px 0 0;padding:16px 20px;background:color-mix(in srgb,var(--b) 7%,#fff);border-radius:10px}
.highlights li{margin:4px 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px}
.tile{border:1px solid #e3e6ec;border-radius:10px;padding:14px 16px}
.tile b{display:block;font-size:26px;line-height:1.2;margin:4px 0;font-variant-numeric:tabular-nums}
.ch{font-size:13px;font-weight:600}.ch.up{color:#17804a}.ch.down{color:#b3261e}.ch.flat{color:#5d6576}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #e3e6ec;vertical-align:top}
th{font-size:12px;color:#5d6576;font-weight:600}td.n{font-variant-numeric:tabular-nums;white-space:nowrap}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:24px}
ul.plain{margin:0;padding-left:18px}
footer{margin-top:40px;padding-top:16px;border-top:1px solid #e3e6ec;font-size:13px;color:#5d6576}
.spark{display:block;margin-top:6px}
@media (max-width:640px){.page{padding:24px 16px}.cols{grid-template-columns:1fr}header{flex-direction:column-reverse}}
@media print{body{background:#fff}.page{padding:0;max-width:none}h2{break-after:avoid}.tile,tr{break-inside:avoid}}
"""


def render(S, c, g):
    b = c['colour'] or DEFAULT_COLOUR
    name = c['title'] or g['site'] or 'Search report'
    client = c['client'] or S.CTX.settings().get('siteName') or g['site'] or ''
    on = set(c['sections'])
    link = f'<a href="https://{_e(g["site"])}">https://{_e(g["site"])}</a>' if g['site'] else ''
    parts = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
             f'<meta name="robots" content="noindex,nofollow"><title>{_e(client)} search report, {_e(_period(g))}</title>'
             f'<style>:root{{--b:{b}}}{STYLE}</style></head><body><main class="page">',
             f'<header><div><p class="muted small" style="margin:0 0 6px">{_e(name)}</p><h1>Search report{": " + _e(client) if client else ""}</h1>'
             f'<p class="muted" style="margin:0">{_e(_period(g))}{" · " + link if g["site"] else ""}</p></div>'
             + (f'<img src="{_e(c["logo"])}" alt="{_e(name)}">' if c.get('logo') else '') + '</header>']
    if c.get('intro'):
        parts.append(f'<p class="lead">{_e(c["intro"])}</p>')
    hl = _sentences(g)
    if hl:
        parts.append('<div class="highlights"><strong>This period</strong><ul class="plain">' + ''.join(f'<li>{_e(s)}</li>' for s in hl) + '</ul></div>')
    tr = g.get('tracking')
    if 'tracking' in on and tr:
        tiles = [('traffic', 'Visits from search', 'a month, estimated'), ('keywords', 'Keywords', 'in the top 100'), ('top10', 'Page one', 'keywords in the top 10'),
                 ('authority', 'Site authority', '0–100'), ('refDomains', 'Sites linking to you', 'referring domains'), ('backlinks', 'Links to you', 'backlinks')]
        cells = []
        for k, label, hint in tiles:
            if tr['now'].get(k) is None:
                continue
            ch, cls = _change(tr['now'].get(k), tr['then'].get(k))
            cells.append(f'<div class="tile"><span class="muted small">{_e(label)}</span><b>{_n(tr["now"].get(k))}</b><span class="ch {cls}">{_e(ch)}</span>'
                         f' <span class="muted small">{_e(hint)}</span>{_spark(tr["trend"], b) if k == "traffic" else ""}</div>')
        if tr['gsc'].get('clicks') is not None:
            ch, cls = _change(tr['gsc'].get('clicks'), tr['thenGsc'].get('clicks'))
            cells.append(f'<div class="tile"><span class="muted small">Clicks from Google</span><b>{_n(tr["gsc"]["clicks"])}</b><span class="ch {cls}">{_e(ch)}</span> <span class="muted small">last 28 days</span></div>')
        parts.append('<h2>Search performance</h2><div class="tiles">' + ''.join(cells) + '</div>')
        if tr.get('competitors'):
            rows = ''.join(f'<tr><td>{_e(x["domain"])}</td><td class="n">{_n(x.get("traffic"))}</td><td class="n">{_n(x.get("top10"))}</td><td class="n">{_n(x.get("authority"))}</td></tr>' for x in tr['competitors'])
            parts.append(f'<h3>Against competitors</h3><table><thead><tr><th>Website</th><th>Visits from search</th><th>Page one</th><th>Authority</th></tr></thead><tbody>'
                         f'<tr><td><strong>{_e(tr["site"])}</strong></td><td class="n">{_n(tr["now"].get("traffic"))}</td><td class="n">{_n(tr["now"].get("top10"))}</td><td class="n">{_n(tr["now"].get("authority"))}</td></tr>{rows}</tbody></table>')
    rk = g.get('rankings')
    if 'rankings' in on and rk:
        cells = []
        for k, label, lower in (('visibility', 'Visibility', False), ('avg', 'Average position', True), ('top3', 'Top 3', False), ('top10', 'Page one', False), ('features', 'SERP features won', False)):
            if rk['now'].get(k) is None:
                continue
            ch, cls = _change(rk['now'].get(k), rk['then'].get(k), lower_better=lower, pct=False)
            cells.append(f'<div class="tile"><span class="muted small">{_e(label)}</span><b>{_n(rk["now"][k])}{"%" if k == "visibility" else ""}</b><span class="ch {cls}">{_e(ch)}</span></div>')
        rows = ''
        for m in rk['keywords']:
            if m['now'] and m['then'] and m['now'] != m['then']:
                ch, cls = (f'▲ {m["then"] - m["now"]}', 'up') if m['now'] < m['then'] else (f'▼ {m["now"] - m["then"]}', 'down')
            else:
                ch, cls = ('new', 'up') if m['now'] and not m['then'] else ('', '')
            rows += (f'<tr><td>{_e(m["keyword"])}</td><td class="n">{m["now"] or "–"}</td><td class="n"><span class="ch {cls}">{_e(ch)}</span></td>'
                     f'<td class="small muted">{_e(", ".join(m["own"]))}</td></tr>')
        parts.append(f'<h2>Google rankings <span class="muted small">({_e(rk["device"])}{", " + _e(rk["region"]) if rk["region"] else ""})</span></h2><div class="tiles">' + ''.join(cells) + '</div>'
                     + (f'<h3>Tracked keywords</h3><table><thead><tr><th>Keyword</th><th>Position</th><th>Change</th><th>Features you show in</th></tr></thead><tbody>{rows}</tbody></table>' if rows else ''))
    ai = g.get('ai')
    if 'ai' in on and ai and ai.get('engines'):
        rows = ''
        for e, v in ai['engines'].items():
            o = (ai.get('thenEngines') or {}).get(e) or {}
            ch, cls = _change(v.get('shareOfVoice'), o.get('shareOfVoice'), pct=False)
            rows += f'<tr><td>{_e(e)}</td><td class="n">{_n(v.get("shareOfVoice"))}%</td><td class="n"><span class="ch {cls}">{_e(ch)}</span></td><td class="n">{_n(v.get("mentions"))}</td><td class="n">{_n(v.get("citations"))}</td></tr>'
        parts.append(f'<h2>AI search</h2><p class="muted">How often AI answers mention and cite the site.</p><table><thead><tr><th>Engine</th><th>Share of voice</th><th>Change</th><th>Mentions</th><th>Citations</th></tr></thead><tbody>{rows}</tbody></table>')
    lk = (tr or {}).get('links') or {}
    if 'links' in on and (lk.get('newDomains') or lk.get('lostDomains')):
        li = lambda rows: '<ul class="plain">' + ''.join(f'<li>{_e(x["domain"])}{" <span class=muted>(authority " + _n(x["authority"]) + ")</span>" if x.get("authority") is not None else ""}</li>' for x in rows[:10]) + '</ul>' if rows else '<p class="muted">None.</p>'
        parts.append(f'<h2>Links</h2><div class="cols"><div><h3>New sites linking ({len(lk.get("newDomains") or [])})</h3>{li(lk.get("newDomains") or [])}</div>'
                     f'<div><h3>Sites that stopped ({len(lk.get("lostDomains") or [])})</h3>{li(lk.get("lostDomains") or [])}</div></div>')
    w = g['work']
    if 'work' in on and (w['fixes'] or w['drafts'] or w['tasks'] or w['runs']):
        block = []
        if w['fixes']:
            block.append(f'<h3>Fixes to pages ({len(w["fixes"])})</h3><ul class="plain">' + ''.join(f'<li>{_e(f["label"])}{" <span class=muted>· " + _e(f["url"]) + "</span>" if f["url"] else ""}</li>' for f in w['fixes'][:15]) + '</ul>')
        if w['drafts']:
            block.append(f'<h3>New posts drafted ({len(w["drafts"])})</h3><ul class="plain">' + ''.join(f'<li>{_e(x)}</li>' for x in w['drafts'][:12]) + '</ul>')
        if w['tasks']:
            block.append(f'<h3>Tasks done ({len(w["tasks"])})</h3><ul class="plain">' + ''.join(f'<li>{_e(x)}</li>' for x in w['tasks'][:12]) + '</ul>')
        if w['runs']:
            counts = {}
            for x in w['runs']:
                counts[x] = counts.get(x, 0) + 1
            block.append('<h3>Reviews and checks</h3><p>' + _e(', '.join(f'{k}{" ×" + str(v) if v > 1 else ""}' for k, v in counts.items())) + '</p>')
        parts.append('<h2>Work done</h2>' + ''.join(block))
    nx = g['next']
    if 'next' in on and (nx['alerts'] or nx['fixable'] or nx['tasks']):
        items = [f'{_e(a["title"])}{" <span class=muted>· " + _e(a.get("detail")) + "</span>" if a.get("detail") else ""}' for a in nx['alerts'][:6]]
        if nx['fixable']:
            items.append(f'{nx["fixable"]} problem{"s" if nx["fixable"] != 1 else ""} on pages, ready to fix')
        if nx['tasks']:
            items.append(f'{nx["tasks"]} open task{"s" if nx["tasks"] != 1 else ""} outside the site, such as winning back links')
        parts.append('<h2>Next</h2><ul class="plain">' + ''.join(f'<li>{x}</li>' for x in items) + '</ul>')
    parts.append(f'<footer>Prepared by {_e(name)}{" · " + _e(c["contact"]) if c.get("contact") else ""} · {g["to"]:%d %b %Y}. Search data from SE Ranking{" and Google Search Console" if (g.get("tracking") or {}).get("gsc", {}).get("clicks") is not None else ""}.</footer></main></body></html>')
    return ''.join(parts)


def markdown(c, g):
    """The report as Markdown sections for the PDF."""
    secs = []
    hl = _sentences(g)
    head = (c.get('intro') + '\n\n' if c.get('intro') else '') + '\n'.join(f'- {s}' for s in hl)
    if head.strip():
        secs.append(('', head))
    tr = g.get('tracking')
    if tr:
        rows = ['| Measure | Now | Change |', '|---|---|---|']
        for k, label in (('traffic', 'Visits from search'), ('keywords', 'Keywords'), ('top10', 'Page one'), ('authority', 'Site authority'), ('refDomains', 'Sites linking to you')):
            if tr['now'].get(k) is not None:
                rows.append(f'| {label} | {_n(tr["now"][k])} | {_change(tr["now"][k], tr["then"].get(k))[0] or "–"} |')
        if tr['gsc'].get('clicks') is not None:
            rows.append(f'| Clicks from Google (28 days) | {_n(tr["gsc"]["clicks"])} | {_change(tr["gsc"]["clicks"], tr["thenGsc"].get("clicks"))[0] or "–"} |')
        secs.append(('Search performance', '\n'.join(rows)))
    rk = g.get('rankings')
    if rk and rk['keywords']:
        mv = lambda m: (f'up {m["then"] - m["now"]}' if m['now'] < m['then'] else f'down {m["now"] - m["then"]}' if m['now'] > m['then'] else 'no change') if m['now'] and m['then'] else '–'
        rows = ['| Keyword | Position | Change |', '|---|---|---|'] + [f'| {m["keyword"].replace("|", "/")} | {m["now"] or "–"} | {mv(m)} |' for m in rk['keywords']]
        secs.append((f'Google rankings ({rk["device"]})', (f'Visibility {rk["now"].get("visibility", "–")}%.\n\n' if rk['now'] else '') + '\n'.join(rows)))
    ai = g.get('ai')
    if ai and ai.get('engines'):
        rows = ['| Engine | Share of voice | Mentions | Citations |', '|---|---|---|---|'] + [f'| {e} | {_n(v.get("shareOfVoice"))}% | {_n(v.get("mentions"))} | {_n(v.get("citations"))} |' for e, v in ai['engines'].items()]
        secs.append(('AI search', '\n'.join(rows)))
    w = g['work']
    if w['fixes'] or w['drafts'] or w['tasks']:
        secs.append(('Work done', '\n'.join([f'- {f["label"]}' for f in w['fixes'][:15]] + [f'- New post drafted: {x}' for x in w['drafts'][:12]] + [f'- Done: {x}' for x in w['tasks'][:12]])))
    nx = g['next']
    items = [f'- {a["title"]}' for a in nx['alerts'][:6]] + ([f'- {nx["fixable"]} problems on pages, ready to fix'] if nx['fixable'] else []) + ([f'- {nx["tasks"]} open tasks'] if nx['tasks'] else [])
    if items:
        secs.append(('Next', '\n'.join(items)))
    return secs


# ---------------------------------------------------------------- made, kept, shared, emailed

def reports(S):
    return S._get(INDEX, []) or []


def make(S, login, send=False):
    c = conf(S)
    g = gather(S, c['days'])
    if not any(g.get(k) for k in ('tracking', 'rankings', 'ai')) and not any(g['work'].values()):
        raise ValueError('There is nothing to report yet. Set up tracking and run a first check.')
    rid = secrets.token_hex(6)
    html = render(S, c, g)
    title = f'{c["client"] or S.CTX.settings().get("siteName") or g["site"] or "Search"} report, {_period(g)}'
    row = {'id': rid, 'time': S._now(), 'by': login, 'title': title, 'from': T._iso(g['from']), 'to': T._iso(g['to']), 'days': c['days'],
           'token': secrets.token_urlsafe(24) if c['share'] else '', 'emailed': '', 'emailError': ''}
    S._put(ONE + rid, {'html': html, 'md': markdown(c, g), 'title': title, 'brand': c['title'] or g['site'] or '', 'site': g['site'] or ''})
    with S._lock:
        rows = reports(S)
        rows.insert(0, row)
        for old in rows[KEEP:]:
            S.store.backend.delete(ONE + old['id'])
        S._put(INDEX, rows[:KEEP])
    if send and c['emails']:
        row = email(S, rid)
    return row


def get(S, rid):
    if not re.fullmatch(r'[0-9a-f]{12}', rid or ''):
        raise ValueError('No such report')
    row = next((r for r in reports(S) if r['id'] == rid), None)
    body = S._get(ONE + rid) if row else None
    if not row or not body:
        raise ValueError('No such report')
    return row, body


def _update(S, rid, **kw):
    with S._lock:
        rows = reports(S)
        for r in rows:
            if r['id'] == rid:
                r.update(kw)
                row = r
        S._put(INDEX, rows)
    return row


def share(S, rid, on):
    get(S, rid)
    return _update(S, rid, token=secrets.token_urlsafe(24) if on else '')


def remove(S, rid):
    get(S, rid)
    with S._lock:
        S._put(INDEX, [r for r in reports(S) if r['id'] != rid])
    S.store.backend.delete(ONE + rid)


def email(S, rid):
    import mailer
    c = conf(S)
    row, body = get(S, rid)
    if not c['emails']:
        raise ValueError('Add who gets the report by email in the report settings.')
    html = body['html']
    link = ''
    base = (S.CTX.settings().get('liveUrl') or '').rstrip('/')
    base = base if base.startswith('https://') else ''
    if row.get('token') and base:
        link = f'{base}{PATH}?t={row["token"]}'
    if c.get('logo', '').startswith('/') and base:          # an email has no site to resolve /media/... against
        html = html.replace(f'src="{_e(c["logo"])}"', f'src="{_e(base + c["logo"])}"', 1)
    if link:
        html = html.replace('<main class="page">', f'<main class="page"><p class="small muted">Open it in a browser: <a href="{_e(link)}">{_e(link)}</a></p>', 1)
    try:
        mailer.send(c['emails'], body['title'], html, text=MD.plain('\n\n'.join(f'## {h}\n\n{t}' if h else t for h, t in body.get('md') or [])))
        return _update(S, rid, emailed=S._now(), emailError='')
    except Exception as e:
        _update(S, rid, emailError=str(e)[:240])
        raise ValueError(f'The email was not sent: {str(e)[:200]}')


def tick(S):
    c = conf(S)
    if c.get('every') != 'monthly' or (T._parse(c.get('next')) or T._utc()) > T._utc():
        return []
    with S._lock:
        c2 = S._get(CONF, {}) or {}
        c2['next'] = T._iso(T._utc() + datetime.timedelta(days=30))
        S._put(CONF, c2)
    try:
        if not S.CTX.can(c.get('by') or '', 'seoskills.manage'):
            raise ValueError(f'{c.get("by") or "Nobody"} can no longer change the SEO skills settings. Save the report settings again as someone who can.')
        make(S, c.get('by') or 'schedule', send=True)
        err = ''
    except ValueError as e:
        err = str(e)[:240]
    with S._lock:
        c2 = S._get(CONF, {}) or {}
        c2['error'] = err
        S._put(CONF, c2)
    return []


def public(handler):
    """GET /_seo/report?t=<token>: a shared report, without sign-in. Nothing else is reachable from here."""
    S = _S
    tok = str(handler.query().get('t') or '')
    hdrs = [('Cache-Control', 'private, no-store'), ('X-Robots-Tag', 'noindex, nofollow'), ('Referrer-Policy', 'no-referrer'), ('X-Content-Type-Options', 'nosniff'),
            ('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; img-src https: data: 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")]
    row = None
    if S and re.fullmatch(r'[A-Za-z0-9_-]{24,64}', tok):
        row = next((r for r in reports(S) if r.get('token') and hmac.compare_digest(r['token'], tok)), None)
    body = S._get(ONE + row['id']) if row else None
    if not body:
        return handler.send('<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex"><title>Report not found</title>'
                            '<p style="font:16px system-ui;margin:40px">This report link is not valid, or it was turned off.</p>', 'text/html; charset=utf-8', 404, headers=hdrs)
    return handler.send(body['html'].encode('utf-8'), 'text/html; charset=utf-8', 200, headers=hdrs)


def pdf(S, rid):
    row, body = get(S, rid)
    return MD.pdf(body['title'], [tuple(x) for x in body.get('md') or []], ' · '.join(x for x in (f'https://{body["site"]}' if body.get('site') else '', f'Prepared by {body.get("brand") or ""}') if x))
