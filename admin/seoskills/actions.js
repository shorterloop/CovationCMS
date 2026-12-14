// SEO skills › one run › Drafts and tasks (features/_seo_act.py): what a run's report says to do beyond fixing pages.
//   actOn(run)            Turn into fixes and drafts: Claude files the report's recommendations as findings, drafts and tasks
//   actionsPane(...)      the drafts (written as blog drafts by Claude, never published) and the tasks outside the site
import { api, esc, h, toast, fail, confirmBox } from '../common.js';

const plural = (n, w) => `${n} ${n === 1 ? w : w + 's'}`;
const DSTATUS = { writing: ['Being written', 'badge-brand'], proposed: ['To write', 'badge-warn'], written: ['Draft written', 'badge-ok'], failed: ['Not written', 'badge-danger'], skipped: ['Set aside', ''] };

async function follow(job, onStep) {
  const { followJob } = await import('../health/ui.js');
  return followJob(job, onStep);
}

export async function actOn(run) {
  let r;
  try { r = await api('seoskills/act', { method: 'POST', json: { run: run.id } }); } catch (e) { fail(e); return null; }
  const j = await follow(r.job);
  if (!j || j.state !== 'done') { toast((j && j.error) || 'Reading the report failed. Try again.', 'error'); return null; }
  return j.result || { findings: 0, drafts: 0, tasks: 0 };
}

export function actionsPane(pane, run, ctx, reload) {
  const drafts = run.drafts || [], tasks = run.tasks || [];
  const canWrite = ctx.can('blog.write');
  if (drafts.length) {
    const todo = drafts.filter(d => ['proposed', 'failed'].includes(d.status));
    const sec = h(`<section class="card"><div class="card__head"><div><h2>Pages worth writing</h2>
      <p class="hint">Claude writes each one as a blog draft with the research behind it. Nothing is published: you edit and publish it in the blog.</p></div>
      ${todo.length && canWrite ? `<button class="btn btn-primary row-end" type="button" data-write>Write ${plural(Math.min(todo.length, 6), 'draft')}</button>` : ''}</div>
      <div class="card__body sk-drafts"></div><div class="sk-plan" data-progress></div></section>`);
    const list = sec.querySelector('.sk-drafts');
    const picked = new Set(todo.slice(0, 6).map(d => d.id));
    const btn = sec.querySelector('[data-write]');
    const sync = () => { if (btn) { btn.disabled = !picked.size; btn.textContent = picked.size ? `Write ${plural(picked.size, 'draft')}` : 'Choose drafts'; } };
    for (const d of drafts) {
      const st = DSTATUS[d.status] || [d.status, ''];
      const open = ['proposed', 'failed'].includes(d.status);
      const row = h(`<article class="sk-draft"><div class="sk-finding__head">${open && canWrite ? `<label class="check"><input type="checkbox"${picked.has(d.id) ? ' checked' : ''} aria-label="Write ${esc(d.title)}"></label>` : ''}
        <div class="sk-finding__title"><h3>${esc(d.title)}</h3><p class="hint">${d.keyword ? `Keyword: <strong>${esc(d.keyword)}</strong>` : ''}${d.intent ? ` · ${esc(d.intent)}` : ''}</p></div>
        <div class="sk-tags"><span class="badge ${st[1]}">${esc(st[0])}</span></div></div>
        ${d.why ? `<p>${esc(d.why)}</p>` : ''}${d.error ? `<p class="notice notice-warn">${esc(d.error)}</p>` : ''}
        ${(d.outline || []).length ? `<details><summary>Outline</summary><ol>${d.outline.map(x => `<li>${esc(x)}</li>`).join('')}</ol></details>` : ''}
        <div class="sk-actions">${d.editor ? `<a class="btn btn-sm btn-primary" href="${esc(d.editor)}">Open the draft</a>` : ''}
          ${d.status === 'failed' && canWrite ? '<button class="btn btn-primary btn-sm" type="button" data-retry>Write it again</button>' : ''}${open ? '<button class="btn btn-ghost btn-sm" type="button" data-skip>Set aside</button>' : ''}${d.status === 'skipped' ? '<button class="btn btn-ghost btn-sm" type="button" data-back>Bring back</button>' : ''}</div></article>`);
      const tick = row.querySelector('input[type=checkbox]');
      if (tick) tick.onchange = () => { tick.checked ? picked.add(d.id) : picked.delete(d.id); sync(); };
      const set = status => api('seoskills/item', { method: 'POST', json: { run: run.id, kind: 'draft', id: d.id, status } }).then(reload, fail);
      const skip = row.querySelector('[data-skip]'), back = row.querySelector('[data-back]');
      if (skip) skip.onclick = () => set('skipped');
      if (back) back.onclick = () => set('proposed');
      const retry = row.querySelector('[data-retry]');
      if (retry) retry.onclick = () => write([d.id], retry);
      list.append(row);
    }
    if (!canWrite) list.prepend(h('<p class="hint">Writing drafts needs the blog writing permission.</p>'));
    const write = async (ids, el) => {
      if (ids.length > 6) { toast('Choose up to 6 drafts at a time.', 'error'); return; }
      if (!await confirmBox(`Write ${plural(ids.length, 'draft')}?`, 'Claude writes each one with the seo skill and Unslop. It uses AI credits. The drafts stay unpublished.', { ok: 'Write them' })) return;
      el.disabled = true;
      const box = sec.querySelector('[data-progress]');
      box.innerHTML = '<div class="sk-progress" role="status" aria-live="polite"><span class="sk-spin" aria-hidden="true"></span><span data-msg>Writing…</span></div>';
      let r;
      try { r = await api('seoskills/write', { method: 'POST', json: { run: run.id, drafts: ids } }); } catch (e) { box.innerHTML = ''; fail(e); el.disabled = false; sync(); return; }
      const j = await follow(r.job, j => { const m = box.querySelector('[data-msg]'); if (m && j.message) m.textContent = j.message; });
      const res = (j && j.result) || {};
      toast(j && j.state === 'done' ? `${plural(res.written || 0, 'draft')} written${res.failed ? `, ${res.failed} not` : ''}. They are in the blog as drafts.` : ((j && j.error) || 'Writing failed.'), j && j.state === 'done' && !res.failed ? 'ok' : 'error');
      reload();
    };
    if (btn) btn.onclick = () => write([...picked], btn);
    sync();
    pane.append(sec);
  }
  if (tasks.length) {
    const left = tasks.filter(t => t.status === 'open').length;
    const sec = h(`<section class="card"><div class="card__head"><div><h2>Outside the site</h2><p class="hint">${left ? `${plural(left, 'task')} to do` : 'All done'}: work no page change can do, such as outreach, listings and profiles.</p></div></div>
      <ul class="card__body sk-tasks"></ul></section>`);
    for (const t of tasks) {
      const li = h(`<li class="sk-task${t.status !== 'open' ? ' sk-task--done' : ''}"><label class="check"><input type="checkbox"${t.status === 'done' ? ' checked' : ''}${t.status === 'skipped' ? ' disabled' : ''}>
        <span><strong>${esc(t.title)}</strong>${t.detail ? `<span class="hint">${esc(t.detail)}</span>` : ''}</span></label>
        <span class="sk-task__end">${t.link ? `<a class="btn btn-ghost btn-sm" href="${esc(t.link)}" target="_blank" rel="noopener noreferrer">Open</a>` : ''}
        ${t.status === 'open' ? '<button class="btn btn-ghost btn-sm" type="button" data-skip>Skip</button>' : t.status === 'skipped' ? '<button class="btn btn-ghost btn-sm" type="button" data-open>Reopen</button>' : ''}</span></li>`);
      const set = status => api('seoskills/item', { method: 'POST', json: { run: run.id, kind: 'task', id: t.id, status } }).then(reload, fail);
      li.querySelector('input').onchange = e => set(e.target.checked ? 'done' : 'open');
      const skip = li.querySelector('[data-skip]'), reo = li.querySelector('[data-open]');
      if (skip) skip.onclick = () => set('skipped');
      if (reo) reo.onclick = () => set('open');
      sec.querySelector('ul').append(li);
    }
    pane.append(sec);
  }
  if (!drafts.length && !tasks.length) pane.append(h('<div class="card sk-state"><strong>No drafts or tasks</strong><p class="hint">Turn into fixes and drafts (above) files them from the report.</p></div>'));
}
