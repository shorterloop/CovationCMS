// The site guidelines outside their own screen (admin/sections/guidelines.js): the check before something goes out, what it
// found, and who a page is for. The server (features/guidelines.py) holds a publish by itself; this shows why, beforehand.
import { api, esc, h, toast, fail, modal, formBox, editUrl } from './common.js';

const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
const ROOM = { posts: 'blog', resources: 'resources', glossary: 'glossary' };

// Where to change what was found: the post, the page, or the first page with that header, menu or footer.
function fixUrl(f) {
  const [coll, id] = String(f.key || '').split('/');
  if (ROOM[coll] && id) return `/admin/${ROOM[coll]}/edit/${id}`;
  const p = (f.pages || [])[0] || '';
  return /\.html?$/i.test(p) ? editUrl(p) : '';
}

// Starts a check and waits for it. body: { env, paths, from, coll, id }, { path } or { all: true }.
// Resolves with the result, or null when there is nothing to check.
export async function runCheck(body, onStep, onStart) {
  const r = await api('guidelines/check', { method: 'POST', json: body });
  if (!r.job) return null;
  if (onStart) onStart();
  for (;;) {
    const j = await api('jobs?id=' + encodeURIComponent(r.job));
    if (j.state === 'running') {
      if (onStep) onStep(j.total ? `Checked ${j.done} of ${j.total}` : 'Reading what changed…');
      await new Promise(ok => setTimeout(ok, 400));
      continue;
    }
    if (j.state !== 'done') throw new Error(j.error || 'The check did not finish. Try again.');
    return j.result;
  }
}

// The voice scores: one row for each page, the lowest first. A click shows every dimension.
function scoreList(r) {
  const el = h(`<section class="gl-page"><div class="gl-page__head"><span class="gl-page__name">Voice score</span><span class="hint row-end">1 to 5, the lowest first</span></div></section>`);
  for (const s of r.scores) {
    el.append(h(`<details class="gl-score" ${r.scores.length === 1 ? 'open' : ''}><summary><span class="gl-score__n">${s.mean.toFixed(1)}</span><span class="grow">${esc(s.where)}<span class="hint">${esc(s.typeName)}${s.lowest ? ` · lowest: ${esc(s.lowest)}` : ''}</span></span>
      ${s.scores.some(x => x.low) ? '<span class="badge badge-danger">Too low</span>' : ''}</summary>
      <div class="gl-score__all">${s.scores.map(x => `<span class="gl-score__n ${x.low ? 'gl-score__n--low' : ''}">${x.score}</span><span>${esc(x.name)}<span class="hint">${esc(x.why)}</span></span>`).join('')}</div></details>`));
  }
  return el;
}

// What a check found. onChange runs after somebody accepted a finding.
export function findings(r, onChange) {
  const el = h('<div class="gl-found"></div>');
  if (r.unchecked.length) el.append(h(`<div class="notice notice-warn">${plural(r.unchecked.length, 'page')} could not be checked: ${esc(r.why)}</div>`));
  if ((r.scores || []).length) el.append(scoreList(r));
  const groups = new Map();
  for (const f of r.findings.filter(x => !x.accepted)) groups.set(f.where, [...(groups.get(f.where) || []), f]);
  for (const [where, list] of groups) {
    const url = fixUrl(list[0]);
    const g = h(`<section class="gl-page"><div class="gl-page__head"><span class="gl-page__name">${esc(where)}</span>
      ${url ? `<a class="btn btn-sm row-end" href="${esc(url)}" target="_blank" rel="noopener">Open it</a>` : ''}</div></section>`);
    for (const f of list) {
      const row = h(`<div class="gl-item"><div class="gl-item__top"><span class="badge ${f.must ? 'badge-danger' : ''}">${f.must ? 'Has to change' : 'Suggestion'}</span><span class="hint">${esc(f.title)}${f.rule ? `: ${esc(f.rule)}` : ''}</span></div>
        ${f.quote && !['words', 'pattern'].includes(f.topic) ? `<p class="gl-item__quote">“${esc(f.quote)}”</p>` : ''}<p>${esc(f.problem)} ${esc(f.fix)}</p></div>`);
      if (f.must && r.canAccept) {
        const b = h('<button type="button" class="btn btn-sm btn-ghost">Accept as it is…</button>');
        b.onclick = async () => {
          const v = await formBox('Accept as it is', [{ name: 'reason', label: 'Why is it fine?', type: 'textarea', hint: 'Kept in the activity log. It stays accepted on this page for as long as these words are there.' }],
            { ok: 'Accept', onSave: async x => { await api('guidelines/accept', { method: 'POST', json: { ...f, reason: x.reason } }); } });
          if (!v) return;
          f.accepted = { reason: v.reason };
          if (onChange) onChange(); else row.remove();
        };
        row.append(b);
      }
      g.append(row);
    }
    el.append(g);
  }
  if (!groups.size && !r.unchecked.length) el.append(h(`<p>${r.read ? 'Everything follows the guidelines.' : 'There was nothing to check.'}</p>`));
  return el;
}

const holds = r => r.findings.filter(f => f.must && !f.accepted).length;
const open = r => r.findings.filter(f => !f.accepted).length + r.unchecked.length;

// Before a publish: resolves true when it may go on. Says nothing when the check is off or finds nothing.
export function clearToPublish(body) {
  return new Promise((resolve, reject) => {
    let box = null, answer = false, stopped = false;
    const leave = () => { box.onClose = null; box.close(); };
    const start = () => {
      box = modal({ title: 'Checking the guidelines', body: '<p class="hint" data-step aria-live="polite">Reading what changed…</p>', actions: [{ label: 'Stop' }] });
      box.onClose = () => { stopped = true; resolve(false); };
    };
    const step = t => { const s = box && box.el.querySelector('[data-step]'); if (s) s.textContent = t; };
    const show = r => {
      if (!open(r)) return resolve(true);
      const blocked = r.mode === 'block' && (holds(r) || r.unchecked.length);
      answer = false;
      box = modal({ title: blocked ? 'This can\'t be published yet' : 'Before you publish', size: 'wide',
        body: h(`<p style="margin-bottom:14px">${blocked ? 'It does not follow the site guidelines. Change what is marked, then publish again.' : 'It can go out. This is what does not quite follow the site guidelines.'}</p>`),
        actions: blocked ? [{ label: 'Close', kind: 'primary' }] : [{ label: 'Back' }, { label: 'Publish', kind: 'primary', onClick: () => { answer = true; } }] });
      box.body.append(findings(r, () => { leave(); show(r); }));
      box.onClose = () => resolve(answer);
    };
    runCheck(body, step, start).then(r => {
      if (stopped) return;
      if (box) leave();
      if (r) show(r); else resolve(true);
    }).catch(err => { if (stopped) return; if (box) leave(); reject(err); });
  });
}

// One page, from its menu: check it now.
export async function checkPage(path) {
  const box = modal({ title: 'Check against the guidelines', size: 'wide', body: '<p class="hint" data-step aria-live="polite">Reading the page…</p>', actions: [{ label: 'Close', kind: 'primary' }] });
  await showCheck(box, { path });
}

// Runs a check inside a dialog that is already open.
export async function showCheck(box, body) {
  try {
    const r = await runCheck(body, t => { const s = box.el.querySelector('[data-step]'); if (s) s.textContent = t; });
    const draw = () => box.body.replaceChildren(findings(r, draw));
    draw();
  } catch (err) { box.close(); fail(err); }
}

// Who one page or post is for. where: { path } or { coll, id }.
export async function audienceBox(where, name) {
  const d = await api('guidelines/page?' + new URLSearchParams(where)).catch(fail);
  if (!d) return;
  const v = await formBox(d.types.length ? 'Audience, purpose and type' : 'Audience and purpose', [
    { name: 'audience', label: 'Who it is for', type: 'textarea', value: d.audience, placeholder: d.site.audience },
    { name: 'purpose', label: 'What it should do', type: 'textarea', value: d.purpose, placeholder: d.site.purpose },
    ...(d.types.length ? [{ name: 'type', label: 'Type of page', type: 'select', value: d.type, options: [['', `From its address: ${d.guess}`], ...d.types], hint: 'Its voice is scored as this type.' }] : []),
  ], { intro: `For ${esc(name)} only. Leave a field empty to use the site's.`, onSave: x => api('guidelines/page', { method: 'POST', json: { ...where, ...x } }) });
  if (v) toast('Saved', 'ok');
}
