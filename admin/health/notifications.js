// Website health › Notifications: what happened (audits, critical issues, fixes, publishing, submissions), and
// for people who manage the site, the audit schedule, the AI review and the email reports.
import { api, esc, h, toast, fail, ago, when } from '../common.js';

export const KIND = {
  audit_completed: ['Audit', 'M4 12l5 5L20 6'], critical_issue: ['Critical', 'M12 8v5M12 16.5v.5M10.3 3.9 2.6 17a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z'],
  fix_failed: ['Fix', 'M6 6l12 12M18 6 6 18'], page_published: ['Published', 'M12 19V5M5 12l7-7 7 7'], url_changed: ['Address', 'M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1'],
  canonical_updated: ['Addresses', 'M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1'],
  deploy_failed: ['Hosting', 'M6 6l12 12M18 6 6 18'], github_push_failed: ['GitHub', 'M6 6l12 12M18 6 6 18'],
  sitemap_regenerated: ['Sitemap', 'M4 6h16M4 12h16M4 18h10'], submission_completed: ['Submitted', 'M22 2 11 13M22 2l-7 20-4-9-9-4z'], integration_expired: ['Connection', 'M12 8v4l3 2M12 22a10 10 0 1 1 0-20 10 10 0 0 1 0 20z'],
};
const tone = k => k === 'critical_issue' || k === 'fix_failed' || k === 'integration_expired' || k === 'deploy_failed' || k === 'github_push_failed' ? 'bad' : k === 'audit_completed' || k === 'submission_completed' ? 'ok' : '';

export function noteRow(n) {
  const [label, path] = KIND[n.kind] || ['Note', 'M12 11v5M12 8h.01M12 22a10 10 0 1 1 0-20 10 10 0 0 1 0 20z'];
  const inner = `<span class="hl-note__icon hl-note__icon--${tone(n.kind)}" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg></span>
    <span class="hl-note__main"><span class="hl-note__title">${esc(n.title)}</span>${n.body ? `<span class="hl-note__body">${esc(n.body)}</span>` : ''}
    <span class="hl-note__meta">${esc(label)} · <time datetime="${esc(n.time)}" title="${esc(when(n.time))}">${esc(ago(n.time))}</time></span></span>${n.read ? '' : '<span class="hl-note__unread"><span class="sr-only">Unread</span></span>'}`;
  return n.link && n.link.startsWith('/admin') ? `<a class="hl-note${n.read ? '' : ' hl-note--unread'}" href="${esc(n.link)}" data-note="${esc(n.id)}">${inner}</a>`
    : `<div class="hl-note${n.read ? '' : ' hl-note--unread'}" data-note="${esc(n.id)}">${inner}</div>`;
}

export async function notificationsTab(body, ctx) {
  const list = h('<section class="card"><div class="card__head"><h2>Notifications</h2><button class="btn btn-sm row-end" type="button" data-all hidden>Mark all as read</button></div><div data-list><div class="hl-loading" role="status"><span class="hl-spin" aria-hidden="true"></span>Loading…</div></div></section>');
  body.append(list);
  const box = list.querySelector('[data-list]');
  const all = list.querySelector('[data-all]');
  const load = async () => {
    let r;
    try { r = await api('health/notifications?limit=100'); } catch (e) { box.innerHTML = `<div class="hl-state hl-state--error" role="alert"><strong>Notifications did not load</strong><p class="hint">${esc(e.message)}</p></div>`; return; }
    all.hidden = !r.unread;
    box.innerHTML = r.items.length ? `<div class="hl-notes">${r.items.map(noteRow).join('')}</div>`
      : '<div class="empty"><strong>Nothing yet</strong>Audits, critical issues, fixes, publishing and search engine submissions show up here.</div>';
  };
  all.onclick = async () => { try { const r = await api('health/notifications/read', { method: 'POST', json: { all: true } }); dispatchEvent(new CustomEvent('cms:health-unread', { detail: r.unread })); toast('All marked as read.', 'ok'); load(); } catch (e) { fail(e); } };
  box.addEventListener('click', e => {
    const n = e.target.closest('[data-note]');
    if (n && n.classList.contains('hl-note--unread')) api('health/notifications/read', { method: 'POST', json: { ids: [n.dataset.note] } }).then(r => dispatchEvent(new CustomEvent('cms:health-unread', { detail: r.unread }))).catch(() => {});
  });
  load();

  const d = ctx.health;
  if (!d || !d.can['health.manage']) return;
  const s = d.settings;
  const e = s.email || {};
  const form = h(`<section class="card"><div class="card__head"><div><h2>Audits and email reports</h2><p class="hint">Who gets told, and when the site is checked without anyone asking.</p></div></div>
    <form class="card__body hl-settings">
      <fieldset class="hl-fieldset"><legend>Scheduled audits</legend>
        <div class="hl-radios">${[['off', 'Off'], ['weekly', 'Every week'], ['monthly', 'Every month']].map(([v, l]) => `<label class="check"><input type="radio" name="schedule" value="${v}"${s.schedule === v ? ' checked' : ''}> ${l}</label>`).join('')}</div>
        <span class="hint">Published pages are always checked right after they go live.</span></fieldset>
      <fieldset class="hl-fieldset"><legend>Claude review</legend>
        <span class="hint">Every audit is Claude reviewing the evidence the crawler collects, with every skill that judges a website: seo, ui-ux-pro-max and mobile-app-ui-design, plus Impeccable, Taste, Unslop, GEO optimizer and the E-E-A-T content audit when they are installed (up to 8 at a time); only its findings are reported. Scheduled and after-publish audits run only while a Claude key is saved and the skills are installed. ${d.claude && !d.claude.ok ? esc(d.claude.reason) : 'Each audit uses AI credits and code-execution time.'}</span></fieldset>
      <fieldset class="hl-fieldset"><legend>SE Ranking data</legend>
        <label class="check"><input type="checkbox" name="seRanking"${s.seRanking ? ' checked' : ''}> Also run the SE Ranking technical audit after each full audit</label>
        <span class="hint">${d.seRanking ? 'It runs as an SEO skill with live SE Ranking data, linked from the audit report, and uses SE Ranking credits each time.' : 'SE Ranking is not connected. <a href="/admin/seoskills/connections">Connect it in SEO skills</a> first.'}</span></fieldset>
      <fieldset class="hl-fieldset"><legend>Email reports</legend>
        ${d.mail ? '' : '<p class="notice notice-warn">Email is not set up. Add an email provider in Settings › Advanced › Keys and connections.</p>'}
        <div class="field"><label for="hs-to">Send to</label><input class="input" id="hs-to" name="recipients" type="text" autocomplete="off" placeholder="you@example.com, team@example.com"><span class="hint">Separate addresses with commas. Up to 20.</span></div>
        <div class="field"><label for="hs-mode">Audit reports</label><select class="input" id="hs-mode" name="mode"><option value="off">Don't email audit reports</option><option value="every">After every full audit</option><option value="critical">Only when an audit finds a critical issue</option></select></div>
        <div class="field"><label for="hs-sum">Summary</label><select class="input" id="hs-sum" name="summary"><option value="off">No summary</option><option value="weekly">Weekly summary</option><option value="monthly">Monthly summary</option></select></div>
        <label class="check"><input type="checkbox" name="fixAlerts"${e.fixAlerts ? ' checked' : ''}> Email me when a fix did not work</label>
        <label class="check"><input type="checkbox" name="submissionAlerts"${e.submissionAlerts ? ' checked' : ''}> Email me about search engine submissions and expired connections</label>
      </fieldset>
      <div class="hl-actions"><button class="btn btn-primary" type="submit">Save</button><button class="btn" type="button" data-test${d.mail ? '' : ' disabled'}>Send a test email</button></div>
    </form></section>`);
  const f = form.querySelector('form');
  f.recipients.value = (e.recipients || []).join(', ');
  f.mode.value = e.mode || 'off';
  f.summary.value = e.summary || 'off';
  f.onsubmit = async ev => {
    ev.preventDefault();
    const btn = f.querySelector('[type=submit]');
    btn.disabled = true;
    try {
      const out = await api('health/settings', { method: 'POST', json: {
        schedule: f.schedule.value, seRanking: f.seRanking.checked,
        email: { recipients: f.recipients.value, mode: f.mode.value, summary: f.summary.value, fixAlerts: f.fixAlerts.checked, submissionAlerts: f.submissionAlerts.checked },
      } });
      d.settings = out;
      f.recipients.value = (out.email.recipients || []).join(', ');
      toast('Saved.', 'ok');
    } catch (err) { fail(err); } finally { btn.disabled = false; }
  };
  const test = form.querySelector('[data-test]');
  test.onclick = async () => {
    test.disabled = true;
    try { const r = await api('health/email/test', { method: 'POST', json: {} }); toast(`Test email sent to ${r.to.join(', ')}.`, 'ok'); }
    catch (err) { fail(err); } finally { test.disabled = false; }
  };
  body.append(form);
}
