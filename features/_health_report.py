"""Website health: the PDF report and the email reports, both built from a stored audit only."""
import datetime
import re
import html as htmllib

from . import _health_checks as C
from ._health_pdf import PDF, wrap

NAVY = (0.29, 0.32, 0.47)
ROSE = (0.71, 0.35, 0.50)
MUTED = (0.37, 0.38, 0.45)
SEV_RGB = {'critical': (0.65, 0.23, 0.19), 'high': (0.75, 0.40, 0.10), 'medium': (0.54, 0.36, 0.08), 'low': (0.27, 0.38, 0.62)}
SEV_HEX = {'critical': '#A63A30', 'high': '#B4591A', 'medium': '#8A5B14', 'low': '#44609F'}
SEV_LABEL = {'critical': 'Critical', 'high': 'High', 'medium': 'Medium', 'low': 'Low'}


def label_of(score):
    if score is None:
        return 'Not measured'
    return 'Good' if score >= 90 else 'Needs work' if score >= 50 else 'Poor'


def nice_time(iso):
    try:
        d = datetime.datetime.fromisoformat(iso)
        return f'{d.day} {d.strftime("%b %Y, %H:%M")}'
    except (ValueError, TypeError):
        return iso or ''


def where(page):
    """A page as people know it: /about, never a file name or a trailing slash. '' is the whole site."""
    if not page:
        return 'Whole site'
    p = re.sub(r'(^|/)index\.html?$', r'\1', page)
    p = re.sub(r'\.html?$', '', p)
    return '/' + p.strip('/') if p.strip('/') else '/'


def host(url):
    """https://www.example.com/ as people say it: www.example.com"""
    return re.sub(r'^https?://', '', url or '').rstrip('/')


def pdf(audit, site_name, site_url=''):
    """The audit as a PDF report (bytes). site_url: the address of the site that was checked."""
    at = host(site_url)
    doc = PDF(title=f'Website health report: {site_name}' + (f' ({at})' if at else ''),
              footer=f'{site_name}{" · " + at if at else ""} · Website health report · {nice_time(audit.get("finished") or audit.get("time"))}')
    m = doc.margin
    W = doc.w - 2 * m
    y = m
    doc.rect(0, 0, doc.w, 6, fill=ROSE)
    doc.text(m, y + 14, 'WEBSITE HEALTH REPORT', 9, True, ROSE)
    y = doc.para(m, y + 22, site_name, W, 22, True, NAVY)
    y = doc.para(m, y + 2, site_url or 'No site address is set', W, 12, bool(site_url), ROSE if site_url else MUTED)
    y = doc.para(m, y + 2, f'Audit of the published site, {nice_time(audit.get("finished") or audit.get("time"))}. '
                           f'{len(audit.get("pages") or [])} pages checked. Started by {audit.get("by") or "the schedule"} ({audit.get("trigger", "manual")}).', W, 10, False, MUTED)
    if audit.get('status') != 'done':
        y = doc.para(m, y + 4, f'This audit is {audit.get("status")}: ' + (audit.get('note') or 'some checks did not finish.'), W, 10, True, SEV_RGB['high'])
    y += 14
    # score box
    overall = audit.get('overall')
    doc.rect(m, y, 150, 92, fill=(0.93, 0.94, 0.96))
    doc.text(m + 16, y + 26, 'Health score', 10, False, MUTED)
    doc.text(m + 16, y + 66, '—' if overall is None else str(overall), 38, True, NAVY)
    if overall is not None:
        doc.text(m + 16 + C_width(str(overall), 38) + 4, y + 66, '/ 100', 11, False, MUTED)
    doc.text(m + 16, y + 84, label_of(overall), 10, True, NAVY)
    cats = audit.get('scores') or {}
    rows = [(lab, (cats.get(cid) or {}).get('score')) for cid, lab in C.CATEGORIES]
    doc.bars(m + 170, y + 4, W - 170, rows, label_w=90, bar_h=10, gap=4.5, color=NAVY)
    y += 104
    sev = audit.get('counts') or {}
    y = doc.para(m, y, 'Issues by severity: ' + ', '.join(f'{SEV_LABEL[s]} {sev.get(s, 0)}' for s in C.SEVERITIES) + '.', W, 10)
    sec = (cats.get('security') or {}).get('score')
    y = doc.para(m, y + 2, 'Security (live site, not part of the score): ' + (f'{sec} / 100' if sec is not None else 'not measured (' + (audit.get('liveNote') or 'no live address') + ')') + '.', W, 10)
    nm = [lab for cid, lab in C.CATEGORIES if (cats.get(cid) or {}).get('score') is None]
    if nm:
        y = doc.para(m, y + 2, 'Not measured, and left out of the score: ' + ', '.join(nm) + '.', W, 10, False, MUTED)
    psi = audit.get('pagespeed') or {}
    y = doc.para(m, y + 2, 'Core Web Vitals: ' + (psi.get('summary') or psi.get('reason') or 'Not run: connect PageSpeed') + '.', W, 10, False, MUTED)
    y += 10
    doc.line(m, y, m + W, y)
    y += 16
    y = doc.para(m, y, 'How the score is worked out', W, 12, True, NAVY)
    y = doc.para(m, y + 2, 'Each check runs on every page it applies to (or once for the whole site) and passes or fails there. Severity sets its weight '
                           '(critical 8, high 4, medium 2, low 1). A category\'s score is the weighted share of passes. The health score is the average of the '
                           'measured categories. AI review findings are suggestions and never change a score.', W, 9.5, False, MUTED)
    y += 12
    # issues by page
    issues = [i for i in audit.get('issues') or [] if i.get('status') != 'ignored']
    order = {s: n for n, s in enumerate(C.SEVERITIES)}
    issues.sort(key=lambda i: (where(i.get('page')) != 'Whole site', i.get('page') or '', order.get(i['sev'], 9)))
    y = doc.ensure(y, 40)
    y = doc.para(m, y, f'Issues ({len(issues)})', W, 14, True, NAVY)
    y += 4
    current = None
    for i in issues:
        page = where(i.get('page'))
        if page != current:
            y = doc.ensure(y, 50)
            y += 6
            doc.rect(m, y, W, 18, fill=(0.95, 0.95, 0.97))
            doc.text(m + 8, y + 12.5, page, 10, True, NAVY)
            y += 24
            current = page
        need = 14 + 12 * max(1, len(wrap(i.get('explain', ''), 9, W - 90)))
        y = doc.ensure(y, need)
        doc.rect(m, y + 2, 56, 12, fill=SEV_RGB.get(i['sev'], MUTED))
        doc.text(m + 4, y + 11, SEV_LABEL.get(i['sev'], i['sev']), 7.5, True, (1, 1, 1))
        title = i['title'] + (f' ({i["count"]})' if i.get('count', 1) > 1 else '') + ('  · AI review' if i.get('source') == 'ai' else '')
        y = doc.para(m + 64, y, title, W - 64, 10, True)
        y = doc.para(m + 64, y, C.CAT_LABEL.get(i['cat'], i['cat']) + ' · ' + (i.get('explain') or ''), W - 64, 9, False, MUTED)
        y = doc.para(m + 64, y, 'What to do: ' + (i.get('fix') or ''), W - 64, 9)
        for it in (i.get('items') or [])[:3]:
            y = doc.para(m + 72, y, '· ' + str(it.get('label', ''))[:200], W - 72, 8.5, False, MUTED)
        y += 6
    if not issues:
        y = doc.para(m, y, 'No open issues were found by the checks that ran.', W, 10)
    return doc.output()


def C_width(s, size):
    from ._health_pdf import width
    return width(s, size, True)


# ---------------------------------------------------------------- email

def _bar(score):
    if score is None:
        return '<span style="color:#8B8E9C">Not measured</span>'
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" width="100%"><tr>'
            f'<td style="background:#4A5279;height:8px;width:{max(1, score)}%;border-radius:4px 0 0 4px;font-size:0;line-height:0">&nbsp;</td>'
            f'<td style="background:#EEEFF6;height:8px;font-size:0;line-height:0">&nbsp;</td></tr></table>')


def email_audit(audit, site_name, link, heading=None, site_url=''):
    """(subject, html, text) for one audit."""
    e = htmllib.escape
    overall = audit.get('overall')
    counts = audit.get('counts') or {}
    cats = audit.get('scores') or {}
    subject = heading or f'Website health for {named(site_name, site_url)}: {overall if overall is not None else "—"}/100' + (f', {counts.get("critical")} critical' if counts.get('critical') else '')
    top = sorted([i for i in audit.get('issues') or [] if i.get('status') not in ('ignored',) and i.get('source') != 'ai'],
                 key=lambda i: C.SEVERITIES.index(i['sev']) if i['sev'] in C.SEVERITIES else 9)[:5]
    rows = ''.join(f'<tr><td style="padding:6px 0;color:#2A2D3A;font-size:14px;width:130px">{e(lab)}</td><td style="padding:6px 12px">{_bar((cats.get(cid) or {}).get("score"))}</td>'
                   f'<td style="padding:6px 0;text-align:right;font-weight:700;color:#2A2D3A;font-size:14px;width:40px">{"" if (cats.get(cid) or {}).get("score") is None else (cats.get(cid) or {}).get("score")}</td></tr>'
                   for cid, lab in C.CATEGORIES)
    sev = ''.join(f'<td style="padding:10px;text-align:center;background:#F6F6F8;border-radius:8px"><div style="font-size:20px;font-weight:700;color:{SEV_HEX[s]}">{counts.get(s, 0)}</div>'
                  f'<div style="font-size:12px;color:#5E6272">{SEV_LABEL[s]}</div></td><td style="width:8px"></td>' for s in C.SEVERITIES)
    items = ''.join(f'<tr><td style="padding:10px 0;border-top:1px solid #E5E5EC"><span style="display:inline-block;padding:2px 8px;border-radius:99px;background:#F6F6F8;color:{SEV_HEX.get(i["sev"], "#5E6272")};font-size:12px;font-weight:700">{SEV_LABEL.get(i["sev"], "")}</span> '
                    f'<strong style="color:#2A2D3A;font-size:14px">{e(i["title"])}</strong><div style="color:#5E6272;font-size:13px;margin-top:3px">{e(where(i.get("page")))} · {e(i.get("fix", ""))}</div></td></tr>' for i in top)
    cta = (f'<a href="{e(link)}" style="display:inline-block;background:#4A5279;color:#ffffff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:6px;font-size:14px">Open the full report</a>'
           if link else '<span style="color:#5E6272;font-size:14px">Open Website health in your admin for the full report.</span>')
    note = '' if audit.get('status') == 'done' else f'<p style="color:#8A5B14;font-size:13px;margin:0 0 12px">This audit is {e(audit.get("status", ""))}: {e(audit.get("note") or "some checks did not finish")}.</p>'
    html_ = f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(subject)}</title></head>
<body style="margin:0;padding:0;background:#F6F6F8;font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F6F6F8"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border:1px solid #E5E5EC;border-radius:12px">
<tr><td style="height:5px;background:#B4597F;border-radius:12px 12px 0 0;font-size:0;line-height:0">&nbsp;</td></tr>
<tr><td style="padding:28px 28px 8px"><div style="font-size:12px;letter-spacing:.08em;color:#8C4265;font-weight:700">WEBSITE HEALTH</div>
<h1 style="margin:6px 0 4px;font-size:22px;color:#3B4268">{e(site_name)}</h1>
{_site_line(site_url)}
<p style="margin:0;color:#5E6272;font-size:14px">Audit of the published site, {e(nice_time(audit.get('finished') or audit.get('time')))} · {len(audit.get('pages') or [])} pages</p></td></tr>
<tr><td style="padding:16px 28px">{note}<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td style="width:150px;vertical-align:top"><div style="font-size:44px;font-weight:800;color:#3B4268;line-height:1">{'—' if overall is None else overall}<span style="font-size:16px;color:#8B8E9C;font-weight:500"> / 100</span></div>
<div style="font-size:14px;font-weight:600;color:#2A2D3A;margin-top:6px">{label_of(overall)}</div></td>
<td style="vertical-align:top"><table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table></td></tr></table></td></tr>
<tr><td style="padding:8px 28px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{sev}</tr></table></td></tr>
{f'<tr><td style="padding:16px 28px 0"><h2 style="font-size:16px;color:#3B4268;margin:0 0 4px">What to look at first</h2><table role="presentation" width="100%" cellpadding="0" cellspacing="0">{items}</table></td></tr>' if items else ''}
<tr><td style="padding:24px 28px">{cta}</td></tr>
<tr><td style="padding:0 28px 24px;color:#8B8E9C;font-size:12px">The score is the average of the measured categories (not measured ones are left out). You get this email because of the Website health email settings.</td></tr>
</table></td></tr></table></body></html>"""
    text = [f'Website health: {site_name}', *([site_url] if site_url else []), f'Audit of {nice_time(audit.get("finished") or audit.get("time"))}, {len(audit.get("pages") or [])} pages', '',
            f'Health score: {"not measured" if overall is None else f"{overall}/100"} ({label_of(overall)})']
    text += [f'  {lab}: ' + ('not measured' if (cats.get(cid) or {}).get('score') is None else str((cats.get(cid) or {}).get('score'))) for cid, lab in C.CATEGORIES]
    text += ['', 'Issues: ' + ', '.join(f'{SEV_LABEL[s]} {counts.get(s, 0)}' for s in C.SEVERITIES)]
    if top:
        text += ['', 'What to look at first:'] + [f'- [{SEV_LABEL.get(i["sev"], "")}] {i["title"]} ({where(i.get("page"))}): {i.get("fix", "")}' for i in top]
    text += ['', f'Full report: {link}' if link else 'Open Website health in your admin for the full report.']
    return subject, html_, '\n'.join(text)


def named(site_name, site_url):
    return f'{site_name} ({host(site_url)})' if site_url else site_name


def _site_line(site_url):
    e = htmllib.escape
    return f'<p style="margin:0 0 6px;font-size:14px"><a href="{e(site_url)}" style="color:#8C4265">{e(host(site_url))}</a></p>' if site_url else ''


def email_alert(site_name, title, body, link, site_url=''):
    e = htmllib.escape
    html_ = f"""<!doctype html><html><head><meta charset="utf-8"><title>{e(title)}</title></head><body style="margin:0;padding:24px 12px;background:#F6F6F8;font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;background:#fff;border:1px solid #E5E5EC;border-radius:12px"><tr><td style="padding:24px">
<div style="font-size:12px;letter-spacing:.08em;color:#8C4265;font-weight:700">{e(site_name.upper())}</div>{_site_line(site_url)}<h1 style="font-size:18px;color:#3B4268;margin:6px 0 8px">{e(title)}</h1>
<p style="color:#2A2D3A;font-size:14px;line-height:1.5;margin:0 0 16px">{e(body)}</p>{f'<a href="{e(link)}" style="display:inline-block;background:#4A5279;color:#fff;text-decoration:none;font-weight:600;padding:10px 16px;border-radius:6px;font-size:14px">Open in the admin</a>' if link else ''}
</td></tr></table></body></html>"""
    return title, html_, f'{title}\n{named(site_name, site_url)}\n\n{body}\n' + (f'\n{link}\n' if link else '')
