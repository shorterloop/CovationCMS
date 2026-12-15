// Website health › History: every audit with its score and PDF, and a comparison of any two.
import { api, esc, h, fail, when, setParams, where } from '../common.js';
import { SEV, sevPill, addr, scoreTone, pdfUrl, plural } from './ui.js';

const STATE = { done: ['Complete', 'badge-ok'], running: ['Running', 'badge-brand'], cancelled: ['Cancelled', 'badge-warn'], partial: ['Partial', 'badge-warn'], failed: ['Failed', 'badge-danger'] };

export async function historyTab(body, ctx) {
  let r, fixes = [];
  try { [r, fixes] = await Promise.all([api('health/audits'), api('health/fixes').then(x => x.fixes).catch(() => [])]); }
  catch (e) { body.append(h(`<div class="card hl-state hl-state--error" role="alert"><strong>The audit history did not load</strong><p class="hint">${esc(e.message)}</p></div>`)); return; }
  const audits = r.audits || [];
  if (!audits.length) {
    body.append(h('<div class="card hl-state"><strong>No audits yet</strong><p class="hint">Each audit is kept here with its score, its issues and a PDF report.</p><a class="btn btn-primary" href="/admin/health">Audit my website</a></div>'));
    return;
  }
  const fixedBy = {};
  for (const f of fixes) if (f.status === 'verified') fixedBy[f.auditId] = (fixedBy[f.auditId] || 0) + 1;
  const full = audits.filter(a => a.status !== 'failed' && a.status !== 'running');

  // compare
  const cmp = h(`<section class="card"><div class="card__head"><div><h2>Compare two audits</h2><p class="hint">What got better, what got worse, what was resolved, what is new and what came back.</p></div></div>
    <form class="card__body hl-compare-form"><div class="field"><label for="hc-a">Before</label><select class="input" id="hc-a" name="a"></select></div>
      <div class="field"><label for="hc-b">After</label><select class="input" id="hc-b" name="b"></select></div><button class="btn btn-primary" type="submit">Compare</button></form><div data-out></div></section>`);
  const opt = a => `<option value="${esc(a.id)}">${esc(when(a.finished || a.time))}${a.scope === 'pages' ? ' (pages)' : ''}${a.overall != null ? ` · ${a.overall}` : ''}</option>`;
  const fa = cmp.querySelector('form');
  fa.a.innerHTML = fa.b.innerHTML = full.map(opt).join('');
  const q = where().params;
  const fulls = full.filter(a => a.scope === 'full');
  fa.b.value = q.get('b') || (fulls[0] || full[0] || {}).id || '';
  fa.a.value = q.get('a') || (fulls[1] || full[1] || full[0] || {}).id || '';
  const out = cmp.querySelector('[data-out]');
  const run = async () => {
    if (fa.a.value === fa.b.value) { out.innerHTML = '<p class="hint hl-pad">Choose two different audits.</p>'; return; }
    setParams({ a: fa.a.value, b: fa.b.value });
    out.innerHTML = '<div class="hl-loading" role="status"><span class="hl-spin" aria-hidden="true"></span>Comparing…</div>';
    try { out.innerHTML = ''; out.append(comparison(await api(`health/compare?a=${encodeURIComponent(fa.a.value)}&b=${encodeURIComponent(fa.b.value)}`))); }
    catch (e) { out.innerHTML = ''; fail(e); }
  };
  fa.onsubmit = e => { e.preventDefault(); run(); };
  if (full.length >= 2) run(); else out.innerHTML = '<p class="hint hl-pad">The comparison needs a second audit.</p>';

  // list
  const list = h(`<section class="card"><div class="card__head"><h2>Audits</h2><span class="hint row-end">${audits.length}</span></div>
    <div class="hl-table-wrap"><table class="table hl-table"><thead><tr><th scope="col">Date</th><th scope="col">Score</th><th scope="col">Pages</th><th scope="col">Issues</th><th scope="col">Fixed</th><th scope="col">Status</th><th scope="col"><span class="sr-only">Actions</span></th></tr></thead>
    <tbody>${audits.map(a => {
      const [l, c] = STATE[a.status] || [a.status, ''];
      const viewable = a.status !== 'running' && a.status !== 'failed';
      return `<tr><td data-label="Date"><strong>${esc(when(a.finished || a.time))}</strong><span class="hint hl-block">${a.scope === 'pages' ? `Published pages${a.only && a.only.length ? ': ' + a.only.slice(0, 3).map(addr).join(', ') + (a.only.length > 3 ? '…' : '') : ''}` : 'Full audit'}${a.trigger && a.trigger !== 'manual' ? ` · ${esc(a.trigger === 'schedule' ? 'scheduled' : a.trigger === 'publish' ? 'after publishing' : a.trigger)}` : ''}</span></td>
        <td data-label="Score">${a.overall != null ? `<span class="hl-score-chip hl-score-chip--${scoreTone(a.overall)}">${a.overall}</span>` : '<span class="hint">—</span>'}</td>
        <td data-label="Pages">${a.pages ?? 0}</td><td data-label="Issues">${a.issues ?? 0}${a.counts && a.counts.critical ? ` <span class="hint">(${a.counts.critical} critical)</span>` : ''}</td>
        <td data-label="Fixed">${fixedBy[a.id] || 0}</td>
        <td data-label="Status"><span class="badge ${c}">${esc(l)}</span>${a.error ? `<span class="hint hl-block">${esc(a.error)}</span>` : ''}</td>
        <td class="actions">${viewable ? `<a class="btn btn-sm" href="/admin/health/audit?id=${encodeURIComponent(a.id)}">View</a> <a class="btn btn-sm btn-ghost" href="${pdfUrl(a.id)}" download aria-label="Download the PDF of the audit of ${esc(when(a.finished || a.time))}">PDF</a>` : ''}</td></tr>`;
    }).join('')}</tbody></table></div></section>`);
  body.append(list, cmp);
}

function comparison(c) {
  const ch = v => v == null ? '<span class="hint">—</span>' : v > 0 ? `<span class="hl-up">+${v}</span>` : v < 0 ? `<span class="hl-down">${v}</span>` : '<span class="hint">0</span>';
  const ov = c.overall.before != null && c.overall.after != null ? c.overall.after - c.overall.before : null;
  const issueList = (title, items, tone, empty) => `<div class="hl-cmp__col"><h3>${title} <span class="hl-count hl-count--${tone}">${items.length}</span></h3>
    ${items.length ? `<ul class="hl-list">${items.slice(0, 40).map(i => `<li>${sevPill(i.sev)} <span>${esc(i.title)}</span> <span class="hint">${addr(i.page)}</span></li>`).join('')}${items.length > 40 ? `<li class="hint">and ${items.length - 40} more</li>` : ''}</ul>` : `<p class="hint">${empty}</p>`}</div>`;
  return h(`<div class="hl-cmp">
    <div class="hl-cmp__score"><div><span class="hint">Before</span><span class="hl-big">${c.overall.before ?? '—'}</span></div><span aria-hidden="true" class="hl-cmp__arrow">→</span>
      <div><span class="hint">After</span><span class="hl-big">${c.overall.after ?? '—'}</span></div><div><span class="hint">Change</span><span class="hl-big">${ch(ov)}</span></div></div>
    <div class="hl-table-wrap"><table class="table hl-table hl-table--tight"><thead><tr><th scope="col">Category</th><th scope="col">Before</th><th scope="col">After</th><th scope="col">Change</th></tr></thead>
      <tbody>${c.categories.map(x => `<tr><td data-label="Category">${esc(x.label)}</td><td data-label="Before">${x.before ?? '<span class="hint">Not measured</span>'}</td><td data-label="After">${x.after ?? '<span class="hint">Not measured</span>'}</td><td data-label="Change">${ch(x.change)}</td></tr>`).join('')}</tbody></table></div>
    <p class="hint hl-pad">${c.improved.length ? `Better: ${c.improved.map(x => esc(x.label)).join(', ')}. ` : ''}${c.worse.length ? `Worse: ${c.worse.map(x => esc(x.label)).join(', ')}.` : ''}${!c.improved.length && !c.worse.length ? 'No category score changed.' : ''}</p>
    <div class="hl-cmp__cols">${issueList('Resolved', c.resolved, 'ok', 'Nothing was resolved.')}${issueList('New', c.new, 'high', 'No new issues.')}${issueList('Came back', c.returned, 'medium', 'Nothing came back.')}</div>
  </div>`);
}
