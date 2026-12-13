// Website health › Fixes: Fix all (prepare, review with diffs and previews, approve, apply to drafts, publish, verify)
// and the change history with undo per fix and per batch.
import { api, esc, h, toast, fail, modal, confirmBox, setParams, where, when, ago } from '../common.js';
import { addr, statusPill, followJob, plural, aiTag } from './ui.js';

const KIND = { auto: 'Automatic', ai: 'Written by AI', rule: 'Redirect' };

// Prepares fixes for the given issue keys (all auto-fixable ones when keys is null). Resolves with the plan, or null.
export async function preparePlan(box, auditId, keys) {
  box.innerHTML = `<div class="hl-progress" role="status" aria-live="polite"><div class="hl-progress__row"><span class="hl-progress__stage" data-msg>Preparing fixes…</span></div><div class="hl-progress__bar hl-progress__bar--busy"><span style="width:30%"></span></div></div>`;
  let r;
  try { r = await api('health/fixes/plan', { method: 'POST', json: { auditId, keys } }); }
  catch (e) { box.innerHTML = ''; fail(e); return null; }
  const j = await followJob(r.job, j => { const m = box.querySelector('[data-msg]'); if (m) m.textContent = j.message || 'Preparing fixes…'; });
  if (!j || j.state !== 'done') { box.innerHTML = ''; toast((j && j.error) || 'Preparing the fixes failed.', 'error'); return null; }
  try { return await api('health/fixes/plan?id=' + r.plan); } catch (e) { box.innerHTML = ''; fail(e); return null; }
}

function diffBlock(p) {
  return `<div class="hl-diff"><div class="hl-diff__side hl-diff__side--before"><span class="hl-diff__label">Before</span><pre>${esc(p.before)}</pre></div>
    <div class="hl-diff__side hl-diff__side--after"><span class="hl-diff__label">After</span><pre>${esc(p.after)}</pre></div></div>`;
}

export function previewModal(plan, change) {
  const src = side => `/admin/api/health/fixes/preview?plan=${encodeURIComponent(plan)}&change=${encodeURIComponent(change.id)}&side=${side}`;
  const body = h(`<div class="hl-preview"><div class="hl-seg" role="group" aria-label="Show"><button class="btn btn-sm" type="button" data-side="before">Before</button><button class="btn btn-sm on" type="button" data-side="after" aria-pressed="true">After</button></div>
    <p class="hint">${addr(change.url)} as it would look. Scripts do not run in this preview.</p><iframe class="hl-preview__frame" sandbox="allow-same-origin" title="Preview of ${esc(change.label)}" src="${src('after')}"></iframe></div>`);
  body.querySelectorAll('[data-side]').forEach(b => b.onclick = () => {
    body.querySelectorAll('[data-side]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); });
    body.querySelector('iframe').src = src(b.dataset.side);
  });
  modal({ title: change.label, body, size: 'full' });
}

// The review of a plan: every proposed change with its diff, preview, risk and a tick; then approve and apply.
export function planReview(box, plan, ctx, { onApplied } = {}) {
  const canFix = ctx.health.can['health.fix'];
  const open = plan.changes.filter(c => !c.applied);
  box.innerHTML = '';
  if (!plan.changes.length) {
    box.append(h(`<div class="card hl-state"><strong>Nothing to change automatically</strong><p class="hint">${plan.skipped.length ? 'The issues below need a decision from you. Open them in the report for an explanation, code to copy and an AI suggestion.' : 'Every auto-fixable issue is fixed or being checked.'}</p></div>`));
    if (plan.skipped.length) box.append(skippedCard(plan.skipped));
    return;
  }
  const pages = [...new Set(plan.changes.map(c => c.url))];
  const high = plan.changes.filter(c => c.risk === 'high');
  const head = h(`<section class="card"><div class="card__body hl-plan-sum">
    <div><span class="hl-big">${plan.changes.length}</span><span class="hint">${plan.changes.length === 1 ? 'change' : 'changes'} proposed</span></div>
    <div><span class="hl-big">${pages.length}</span><span class="hint">${pages.length === 1 ? 'page' : 'pages'}</span></div>
    <div><span class="hl-big${high.length ? ' hl-tone--mid' : ''}">${high.length}</span><span class="hint">need a second confirmation</span></div>
    <div><span class="hl-big">${plan.skipped.length}</span><span class="hint">left for you</span></div>
    <p class="hint hl-plan-sum__note">Prepared ${esc(ago(plan.time))}. Changes go to the draft pages first, with a saved version of each page; nothing reaches the live site until you publish.</p></div></section>`);
  box.append(head);
  const list = h('<div class="hl-plan"></div>');
  for (const url of pages) {
    const cs = plan.changes.filter(c => c.url === url);
    const g = h(`<section class="card hl-plan__page"><div class="card__head"><h2>${addr(url)}</h2><span class="hint row-end">${plural(cs.length, 'change')}</span></div></section>`);
    for (const c of cs) {
      const row = h(`<div class="hl-change${c.risk === 'high' ? ' hl-change--high' : ''}">
        <div class="hl-change__head"><label class="check hl-change__tick"><input type="checkbox" data-id="${esc(c.id)}" ${c.applied ? 'disabled' : 'checked'}${canFix ? '' : ' disabled'}><span class="hl-change__label"></span></label>
          <span class="badge ${c.kind === 'ai' ? 'badge-brand' : ''}">${KIND[c.kind] || 'Automatic'}</span>${c.kind === 'ai' ? aiTag : ''}
          ${c.risk === 'high' ? '<span class="badge badge-warn">High risk</span>' : ''}${c.applied ? '<span class="badge badge-ok">Applied</span>' : ''}</div>
        <p class="hint">Fixes: ${esc(c.title)}${c.note ? ` · ${esc(c.note)}` : ''}</p>
        ${c.risk === 'high' ? `<p class="hl-risk">${c.riskReasons.map(esc).join(' ')}</p>` : ''}
        <details class="hl-change__diff"${cs.length <= 3 ? ' open' : ''}><summary>Show the change</summary>${(c.previews || []).map(diffBlock).join('')}</details>
        ${c.kind === 'rule' ? '<p class="hint">Changes the redirect in the URL registry (also listed in the URLs tab). It goes live with the next publish.</p>' : '<div class="hl-actions"><button class="btn btn-sm" type="button" data-preview>Preview the page</button></div>'}</div>`);
      row.querySelector('.hl-change__label').textContent = c.label;
      const pv = row.querySelector('[data-preview]');
      if (pv) pv.onclick = () => previewModal(plan.id, c);
      g.append(row);
    }
    list.append(g);
  }
  box.append(list);
  if (plan.skipped.length) box.append(skippedCard(plan.skipped));
  const bar = h(`<div class="hl-applybar" role="region" aria-label="Approve the changes"><span class="grow" data-count></span>
    <button class="btn btn-sm btn-ghost" type="button" data-all>Select all</button><button class="btn btn-sm btn-ghost" type="button" data-none>Select none</button>
    <button class="btn btn-primary" type="button" data-apply>Apply to drafts</button></div>`);
  if (canFix && open.length) box.append(bar);
  const boxes = () => [...list.querySelectorAll('input[data-id]:not(:disabled)')];
  const chosen = () => boxes().filter(b => b.checked).map(b => b.dataset.id);
  const count = () => {
    const n = chosen().length;
    bar.querySelector('[data-count]').textContent = `${plural(n, 'change')} selected`;
    bar.querySelector('[data-apply]').disabled = !n;
    bar.querySelector('[data-apply]').textContent = n ? `Apply ${plural(n, 'change')} to drafts` : 'Apply to drafts';
  };
  list.addEventListener('change', count);
  bar.querySelector('[data-all]').onclick = () => { boxes().forEach(b => b.checked = true); count(); };
  bar.querySelector('[data-none]').onclick = () => { boxes().forEach(b => b.checked = false); count(); };
  count();
  bar.querySelector('[data-apply]').onclick = async () => {
    const ids = chosen();
    const sel = plan.changes.filter(c => ids.includes(c.id));
    const pg = new Set(sel.map(c => c.url)).size;
    if (!await confirmBox('Apply these changes?', `${plural(sel.length, 'change')} will be made to ${plural(pg, 'draft page')}. A version of each page is saved first, and you can undo any change later. Nothing reaches the live site until you publish.`, { ok: 'Apply to drafts' })) return;
    const risky = sel.filter(c => c.risk === 'high');
    if (risky.length && !await confirmHigh(risky)) return;
    const btn = bar.querySelector('[data-apply]');
    btn.disabled = true;
    try {
      const r = await api('health/fixes/apply', { method: 'POST', json: { plan: plan.id, changes: ids, confirmHighRisk: risky.length ? true : undefined } });
      ctx.refreshChangeCount && ctx.refreshChangeCount();
      toast(r.applied.length ? `Applied ${plural(r.applied.length, 'change')} to the drafts.` : 'No change was applied.', r.applied.length ? 'ok' : 'error');
      applied(box, r, ctx, onApplied);
    } catch (e) { fail(e); btn.disabled = false; }
  };
}

function skippedCard(skipped) {
  return h(`<details class="card hl-skipped"><summary class="card__head"><h2>Left for you (${skipped.length})</h2></summary><ul class="hl-list">
    ${skipped.map(s => `<li><strong>${esc(s.title)}</strong> <span class="hint">${addr(s.url)}</span><br><span class="hint">${esc(s.reason)}</span></li>`).join('')}</ul></details>`);
}

// The second confirmation for changes that touch addresses, indexing, important words or shared parts.
function confirmHigh(risky) {
  return new Promise(resolve => {
    let ok = false;
    const body = h(`<div><p>These changes can affect how search engines list the site or what visitors read. Check each one.</p>
      <ul class="hl-list hl-list--risk">${risky.map(c => `<li><strong>${esc(c.label)}</strong> <span class="hint">${addr(c.url)}</span><br><span class="hint">${c.riskReasons.map(esc).join(' ')}</span></li>`).join('')}</ul>
      <label class="check hl-mt"><input type="checkbox" data-sure> I have checked these high-risk changes</label></div>`);
    const m = modal({ title: `Confirm ${plural(risky.length, 'high-risk change')}`, body, actions: [{ label: 'Cancel' }, {
      label: 'Apply, including these', kind: 'danger', onClick: () => {
        if (!body.querySelector('[data-sure]').checked) { toast('Tick the box to confirm you checked them.', 'error'); return false; }
        ok = true;
      },
    }] });
    m.onClose = () => resolve(ok);
  });
}

function applied(box, r, ctx, onApplied) {
  const canPublish = ctx.health.can.publish && ctx.health.can['health.fix'];
  box.innerHTML = '';
  const card = h(`<section class="card hl-done"><div class="card__body">
    <div class="hl-done__head"><span class="hl-done__icon" aria-hidden="true">✓</span><div><h2>${r.applied.length ? `${plural(r.applied.length, 'change')} applied to the drafts` : 'Nothing was applied'}</h2>
    <p class="hint">${r.pages.length ? `On ${r.pages.map(addr).join(', ')}.` : ''}${r.shared.length ? ` Shared parts were updated on ${plural(r.shared.length, 'more page')} as well.` : ''}</p></div></div>
    ${r.skipped.length ? `<p class="notice notice-warn">${plural(r.skipped.length, 'change')} not applied: ${r.skipped.map(s => esc(`${s.label}: ${s.reason}`)).join('; ')}</p>` : ''}
    ${r.batch ? `<p>Next, publish the fixed pages. The next audit of those pages checks that each fix worked.</p>
    <div class="hl-actions">${canPublish ? '<button class="btn btn-primary" type="button" data-publish>Publish the fixed pages</button>' : '<span class="hint">Ask an editor or admin to publish the fixed pages.</span>'}
      <a class="btn" href="/admin/preview/" target="_blank" rel="noopener">Preview the drafts</a><button class="btn btn-ghost" type="button" data-undo>Undo these changes</button></div>` : ''}</div></section>`);
  box.append(card);
  const pub = card.querySelector('[data-publish]');
  if (pub) pub.onclick = async () => {
    if (!await confirmBox('Publish the fixed pages?', r.pages.length + r.shared.length ? `${plural(r.pages.length + r.shared.length, 'page')} will be published. Only these pages go out; other unpublished changes stay as drafts.` : 'The changed redirects go live. Pages with unpublished changes stay as drafts.', { ok: 'Publish' })) return;
    pub.disabled = true;
    try {
      const p = await api('health/fixes/publish', { method: 'POST', json: { batch: r.batch } });
      ctx.refreshChangeCount && ctx.refreshChangeCount();
      toast(p.production ? 'Published. The fixed pages are being re-checked now.' : `Published to ${p.env}. Each fix is checked once it reaches the live site.`, 'ok');
      pub.replaceWith(h(`<span class="badge badge-ok">Published${p.production ? '' : ' to ' + esc(p.env)}</span>`));
      onApplied && onApplied('published');
    } catch (e) { fail(e); pub.disabled = false; }
  };
  const undo = card.querySelector('[data-undo]');
  if (undo) undo.onclick = async () => {
    if (!await confirmBox('Undo these changes?', 'The draft pages go back to how they were before these fixes.', { ok: 'Undo', danger: true })) return;
    try { await api('health/fixes/rollback', { method: 'POST', json: { batch: r.batch } }); toast('Undone. The drafts are back as they were.', 'ok'); ctx.refreshChangeCount && ctx.refreshChangeCount(); onApplied && onApplied('undone'); box.innerHTML = ''; }
    catch (e) { fail(e); }
  };
  onApplied && onApplied('applied');
}

export async function fixesTab(body, ctx) {
  const d = ctx.health;
  const q = where().params;
  const L = d.latest;
  const canFix = d.can['health.fix'];
  const work = h('<div class="hl-work"></div>');
  const intro = h(`<section class="card hl-fixall"><div class="card__body"><div class="hl-fixall__text"><h2>Fix all</h2>
    <p>${L ? (L.autofixable ? `${plural(L.autofixable, 'issue')} from the latest audit can be fixed for you. You see every change before anything happens, then approve it, publish it, and the next audit checks it worked.` : 'No open issue in the latest audit can be fixed automatically. Open the report for explanations, code to copy and AI suggestions.') : 'Run an audit first.'}</p></div>
    ${canFix && L && L.autofixable ? '<button class="btn btn-primary" type="button" data-prepare>Prepare fixes</button>' : ''}</div></section>`);
  body.append(intro, work);
  const start = async () => {
    const plan = await preparePlan(work, L.id, null);
    if (!plan) return;
    setParams({ plan: plan.id, start: null });
    planReview(work, plan, ctx, { onApplied: () => loadHistory() });
    work.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  };
  const prep = intro.querySelector('[data-prepare]');
  if (prep) prep.onclick = start;

  const hist = h('<div class="hl-fixhist"></div>');
  body.append(hist);
  async function loadHistory() {
    let r;
    try { r = await api('health/fixes'); } catch (e) { hist.innerHTML = ''; hist.append(h(`<div class="card hl-state hl-state--error" role="alert"><strong>The change history did not load</strong><p class="hint">${esc(e.message)}</p></div>`)); return; }
    hist.innerHTML = '';
    const ready = (r.plans || []).filter(p => p.status === 'ready' && p.changes && p.id !== where().params.get('plan')).slice(0, 5);
    if (ready.length) hist.append(h(`<section class="card"><div class="card__head"><h2>Prepared, not applied yet</h2></div><ul class="hl-list">
      ${ready.map(p => `<li class="hl-list__row"><span class="grow">${plural(p.changes, 'change')} <span class="hint">prepared ${esc(ago(p.time))} by ${esc(p.by)}</span></span><a class="btn btn-sm" href="/admin/health/fixes?plan=${esc(p.id)}">Review</a></li>`).join('')}</ul></section>`));
    hist.append(historyCard(r.fixes, ctx, loadHistory));
  }
  if (q.get('plan')) {
    try { planReview(work, await api('health/fixes/plan?id=' + encodeURIComponent(q.get('plan'))), ctx, { onApplied: () => loadHistory() }); }
    catch (e) { fail(e); setParams({ plan: null }); }
  } else if (q.get('start') && prep) start();
  loadHistory();
}

function historyCard(fixes, ctx, reload) {
  const canFix = ctx.health.can['health.fix'];
  const card = h(`<section class="card"><div class="card__head"><div><h2>Change history</h2><p class="hint">Every fix, who approved it, what changed and whether the audit confirmed it worked.</p></div></div></section>`);
  if (!fixes.length) { card.append(h('<div class="empty"><strong>No fixes yet</strong>Fixes you approve appear here, with a way to undo each one.</div>')); return card; }
  const batches = [];
  for (const f of fixes) {
    let b = batches.find(x => x.id === f.batch);
    if (!b) batches.push(b = { id: f.batch, fixes: [], time: f.approvedAt, by: f.approvedBy });
    b.fixes.push(f);
  }
  for (const b of batches.slice(0, 40)) {
    const live = b.fixes.filter(f => f.status !== 'rolled_back');
    const unpublished = b.fixes.filter(f => f.status === 'applied');          // in the drafts, not on the site yet
    const canPublish = canFix && ctx.health.can.publish && unpublished.length;
    const sec = h(`<div class="hl-batch"><div class="hl-batch__head"><div class="grow"><strong>${esc(when(b.time))}</strong> <span class="hint">approved by ${esc(b.by)} · ${plural(b.fixes.length, 'fix', 'fixes')}</span></div>
      ${canPublish ? '<button class="btn btn-sm btn-primary" type="button" data-publish-batch>Publish these fixes</button>' : ''}
      ${canFix && live.length > 1 ? '<button class="btn btn-sm btn-ghost" type="button" data-undo-batch>Undo all</button>' : ''}</div>
      <ul class="hl-fixlist">${b.fixes.map(f => `<li class="hl-fixrow">
        <div class="hl-fixrow__main"><strong></strong><span class="hint">${addr(f.url)}${f.confirmedHighRisk ? ' · high risk, confirmed twice' : ''}${f.sharedPages && f.sharedPages.length ? ` · shared part on ${plural(f.sharedPages.length, 'more page')}` : ''}</span>
          <span class="hint">${f.verify ? esc('Audit: ' + f.verify.result) : f.status === 'rolled_back' ? esc(`Undone by ${f.rolledBackBy} ${ago(f.rolledBackAt)}`) : f.draftCheck ? esc('Draft check: ' + f.draftCheck.result) : ''}</span></div>
        ${statusPill(f.status)}${canFix && f.status !== 'rolled_back' ? `<button class="btn btn-sm btn-ghost" type="button" data-undo="${esc(f.id)}">Undo</button>` : ''}</li>`).join('')}</ul></div>`);
    sec.querySelectorAll('.hl-fixrow__main strong').forEach((s, i) => s.textContent = b.fixes[i].label);
    sec.querySelectorAll('[data-undo]').forEach(btn => btn.onclick = async () => {
      const f = b.fixes.find(x => x.id === btn.dataset.undo);
      if (!await confirmBox('Undo this fix?', `${esc(f.label)} on ${addr(f.url)} is taken out of the draft page.${['published', 'verified', 'failed'].includes(f.status) ? ' The live site changes when you next publish.' : ''}`, { ok: 'Undo', danger: true })) return;
      try { await api('health/fixes/rollback', { method: 'POST', json: { fix: f.id } }); toast('Fix undone on the draft.', 'ok'); ctx.refreshChangeCount && ctx.refreshChangeCount(); reload(); } catch (e) { fail(e); }
    });
    const pb = sec.querySelector('[data-publish-batch]');
    if (pb) pb.onclick = async () => {
      if (!await confirmBox('Publish these fixes?', `The pages with ${plural(unpublished.length, 'fix', 'fixes')} from this batch are published. Other unpublished changes stay drafts.`, { ok: 'Publish' })) return;
      pb.disabled = true;
      try {
        const p = await api('health/fixes/publish', { method: 'POST', json: { batch: b.id } });
        ctx.refreshChangeCount && ctx.refreshChangeCount();
        toast(p.production ? 'Published. The fixed pages are being re-checked now.' : `Published to ${p.env}. Each fix is checked once it reaches the live site.`, 'ok');
        reload();
      } catch (e) { fail(e); pb.disabled = false; }
    };
    const ub = sec.querySelector('[data-undo-batch]');
    if (ub) ub.onclick = async () => {
      if (!await confirmBox('Undo every fix in this batch?', `${plural(live.length, 'fix', 'fixes')} are taken out of the draft pages.`, { ok: 'Undo all', danger: true })) return;
      try { const r = await api('health/fixes/rollback', { method: 'POST', json: { batch: b.id } }); toast(`Undid ${plural(r.undone, 'fix', 'fixes')}.`, 'ok'); ctx.refreshChangeCount && ctx.refreshChangeCount(); reload(); } catch (e) { fail(e); }
    };
    card.append(sec);
  }
  return card;
}
