// SEO skills › Reports (features/_seo_client.py): branded search reports for a client, made from tracking, rankings, AI
// search and the work done, with no Claude and no credits. Open, print or download as PDF, email them, share a private link,
// or have one made and emailed every month.
import { api, esc, h, toast, fail, ago, when, modal, confirmBox, copyText } from '../common.js';
import { plural } from './tracking.js';

const NAMES = { tracking: 'Search performance', rankings: 'Google rankings', ai: 'AI search', links: 'Links', work: 'Work done', next: 'What is next' };
const view = (id, fmt) => `/admin/api/seoskills/reports/view?id=${encodeURIComponent(id)}${fmt ? `&format=${fmt}` : ''}`;

function settingsForm(d, onSaved) {
  const c = d.conf || {};
  const f = h(`<form class="sk-form" novalidate>
    <div class="fields-2"><div class="field"><label for="cr-t">Prepared by</label><input class="input" id="cr-t" name="title" value="${esc(c.title || '')}" placeholder="Your agency or name"></div>
      <div class="field"><label for="cr-c">Client</label><input class="input" id="cr-c" name="client" value="${esc(c.client || '')}" placeholder="${esc(d.site || 'Client name')}"></div></div>
    <div class="fields-2"><div class="field"><label for="cr-l">Logo <span class="hint">(optional)</span></label><input class="input" id="cr-l" name="logo" value="${esc(c.logo || '')}" placeholder="https://… or /media/logo.png">
        <p class="hint">An image address, such as one copied from Media.</p></div>
      <div class="field"><label for="cr-k">Colour</label><div class="sk-colour"><input type="color" id="cr-kp" value="${esc(c.colour || '#2b4c7e')}" aria-label="Pick a colour"><input class="input" id="cr-k" name="colour" value="${esc(c.colour || '#2b4c7e')}" maxlength="7"></div></div></div>
    <div class="field"><label for="cr-i">Opening note <span class="hint">(optional)</span></label><textarea class="input" id="cr-i" name="intro" rows="3" placeholder="A line or two for the client about this period">${esc(c.intro || '')}</textarea></div>
    <div class="field"><label for="cr-o">Contact line <span class="hint">(optional)</span></label><input class="input" id="cr-o" name="contact" value="${esc(c.contact || '')}" placeholder="hello@agency.example"></div>
    <div class="fields-2"><div class="field"><label for="cr-d">Period</label><select class="input" id="cr-d" name="days"><option value="30"${c.days !== 7 ? ' selected' : ''}>The last 30 days</option><option value="7"${c.days === 7 ? ' selected' : ''}>The last 7 days</option></select></div>
      <div class="field"><label for="cr-e">Make and email it</label><select class="input" id="cr-e" name="every"><option value="off">Only when I make one</option><option value="monthly"${c.every === 'monthly' ? ' selected' : ''}>Every month</option></select></div></div>
    <fieldset class="field"><legend>Sections</legend><div class="sk-checks">${d.sections.map(s => `<label class="check"><input type="checkbox" name="sections" value="${s}"${(c.sections || d.sections).includes(s) ? ' checked' : ''}> <span>${NAMES[s]}</span></label>`).join('')}</div></fieldset>
    <div class="field"><label for="cr-m">Email it to <span class="hint">(up to 10)</span></label><textarea class="input" id="cr-m" name="emails" rows="2" placeholder="One address per line">${esc((c.emails || []).join('\n'))}</textarea>
      ${d.email ? '' : '<p class="hint">Email is not set up yet: add a sending service in Settings › Keys and connections.</p>'}</div>
    <label class="check"><input type="checkbox" name="share"${c.share ? ' checked' : ''}> <span>Make a private link for each new report, so the client can open it without an account</span></label></form>`);
  const pick = f.querySelector('#cr-kp');
  pick.oninput = () => { f.colour.value = pick.value; };
  f.colour.oninput = () => { if (/^#[0-9a-f]{6}$/i.test(f.colour.value)) pick.value = f.colour.value; };
  const send = async () => {
    const b = Object.fromEntries(new FormData(f));
    b.sections = [...f.querySelectorAll('[name=sections]:checked')].map(x => x.value);
    b.share = f.share.checked;
    const r = await api('seoskills/reports/settings', { method: 'POST', json: b });
    toast('Saved.', 'ok');
    onSaved(r);
  };
  f.onsubmit = e => { e.preventDefault(); send().then(() => m.close(), fail); };
  const m = modal({ title: 'Report branding and schedule', body: f, size: 'wide', actions: [{ label: 'Cancel' }, { label: 'Save', kind: 'primary', onClick: send }] });
}

export async function reportsTab(body, ctx, redraw) {
  let d;
  try { d = await api('seoskills/reports'); }
  catch (e) { body.innerHTML = `<div class="card sk-state"><strong>Reports did not load</strong><p class="hint">${esc(e.message)}</p></div>`; return; }
  body.innerHTML = '';
  const c = d.conf || {};
  const link = r => `${location.origin}${d.path}?t=${r.token}`;
  const head = h(`<section class="card sk-head"><div class="card__head"><div><h2>Client reports</h2>
    <p class="hint">A branded report of the period: search performance, rankings, AI search, links, the work done and what is next. Made from the data you already have: no AI or SE Ranking credits.</p>
    <p class="hint">${c.title || c.client ? `${esc(c.title || 'Your name')} for ${esc(c.client || d.site || 'your client')}` : 'Not branded yet'} · the last ${c.days === 7 ? '7' : '30'} days${c.every === 'monthly' ? ` · emailed every month${c.next ? `, next ${esc(when(c.next))}` : ''}` : ''}${c.share ? ' · private links on' : ''}</p>
    ${c.error ? `<p class="notice notice-warn">The last monthly report did not go out: ${esc(c.error)}</p>` : ''}</div></div>
    <div class="card__body"><div class="sk-actions">
      ${d.can.run ? '<button class="btn btn-primary" type="button" data-make>Make a report now</button>' : ''}
      ${d.can.manage && (c.emails || []).length && d.email ? '<button class="btn" type="button" data-makesend>Make and email it</button>' : ''}
      ${d.can.manage ? '<button class="btn" type="button" data-edit>Branding and schedule</button>' : ''}</div></div></section>`);
  const mk = async send => {
    const b = head.querySelector(send ? '[data-makesend]' : '[data-make]');
    b.disabled = true;
    try { await api('seoskills/reports/make', { method: 'POST', json: { send } }); toast(send ? 'Made and emailed.' : 'Report made.', 'ok'); redraw(); }
    catch (e) { fail(e); b.disabled = false; }
  };
  const bm = head.querySelector('[data-make]'), bs = head.querySelector('[data-makesend]'), be = head.querySelector('[data-edit]');
  if (bm) bm.onclick = () => mk(false);
  if (bs) bs.onclick = () => mk(true);
  if (be) be.onclick = () => settingsForm(d, redraw);
  body.append(head);
  if (!d.reports.length) { body.append(h('<div class="card sk-state"><strong>No reports yet</strong><p class="hint">Set the branding, then make the first report. Each one is kept here.</p></div>')); return; }

  const list = h(`<section class="card"><div class="card__head"><div><h2>Reports</h2><p class="hint">${plural(d.reports.length, 'report')}. The newest is shown below.</p></div></div>
    <div class="sk-runs"><table class="sk-table"><thead><tr><th>Report</th><th>Made</th><th>Private link</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody></tbody></table></div></section>`);
  const tb = list.querySelector('tbody');
  for (const r of d.reports) {
    const tr = h(`<tr><td><a href="${view(r.id)}" target="_blank" rel="noopener">${esc(r.title)}</a>${r.emailed ? `<span class="hint"> · emailed ${esc(ago(r.emailed))}</span>` : ''}${r.emailError ? `<p class="notice notice-warn">Not emailed: ${esc(r.emailError)}</p>` : ''}</td>
      <td class="sk-num" data-l="Made">${esc(ago(r.time))}</td>
      <td data-l="Private link">${r.token ? '<button class="btn btn-sm" type="button" data-copy>Copy the link</button>' : '<span class="hint">Off</span>'}</td>
      <td class="sk-row-actions"><a class="btn btn-sm" href="${view(r.id)}" target="_blank" rel="noopener">Open</a><a class="btn btn-sm" href="${view(r.id, 'pdf')}">PDF</a>
        ${d.can.manage ? `<button class="btn btn-sm" type="button" data-share>${r.token ? 'Turn the link off' : 'Make a link'}</button>` : ''}
        ${d.can.manage && d.email && (c.emails || []).length ? '<button class="btn btn-sm" type="button" data-send>Email it</button>' : ''}
        ${d.can.manage ? '<button class="btn btn-sm btn-ghost" type="button" data-del>Delete</button>' : ''}</td></tr>`);
    const on = (sel, fn) => { const b = tr.querySelector(sel); if (b) b.onclick = () => { b.disabled = true; Promise.resolve(fn(b)).catch(fail).finally(() => { if (b.isConnected) b.disabled = false; }); }; };
    on('[data-copy]', () => { copyText(link(r)); toast('Link copied. Anyone with it can open this report.', 'ok'); });
    on('[data-share]', async () => {
      if (!r.token && !await confirmBox('Make a private link?', 'Anyone with the link can open this report, without an account. Search engines never list it, and you can turn it off at any time.', { ok: 'Make the link' })) return;
      await api('seoskills/reports/share', { method: 'POST', json: { id: r.id, on: !r.token } }); toast(r.token ? 'The link is off.' : 'Link made.', 'ok'); redraw();
    });
    on('[data-send]', async () => { await api('seoskills/reports/send', { method: 'POST', json: { id: r.id } }); toast(`Emailed to ${(c.emails || []).join(', ')}.`, 'ok'); redraw(); });
    on('[data-del]', async () => { if (!await confirmBox('Delete this report?', 'Its private link stops working.', { ok: 'Delete', danger: true })) return; await api('seoskills/reports/delete', { method: 'POST', json: { id: r.id } }); redraw(); });
    tb.append(tr);
  }
  body.append(list);
  body.append(h(`<section class="card"><div class="card__head"><div><h2>${esc(d.reports[0].title)}</h2><p class="hint">How the client sees it. Print it from the browser for a branded PDF.</p></div>
    <a class="btn btn-sm row-end" href="${view(d.reports[0].id)}" target="_blank" rel="noopener">Open it full size</a></div>
    <iframe class="sk-report-frame" src="${view(d.reports[0].id)}" sandbox="" title="${esc(d.reports[0].title)}" loading="lazy"></iframe></section>`));
}
