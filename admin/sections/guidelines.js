// Guidelines (features/guidelines.py): who the site is for, how it sounds and looks, and the check before publishing. /admin/guidelines
import { api, esc, h, toast, fail, modal, ago } from '../common.js';
import { showCheck, audienceBox } from '../guidelines.js';
import { forgetLimits } from '../limits.js';

const ICON = '<path d="M5 4h11l3 3v13H5z"/><path d="M9 10h6M9 14h3"/><path d="M13.5 16.5l1.5 1.5 3-3"/>';
const TEXTS = [
  ['voice', 'Voice', 'How the site speaks', '- We say "you" and "we"\n- Short sentences, no exclamation marks'],
  ['content', 'Content', 'What pages say and leave out', '- Every claim has a number or a source\n- One call to action on each page'],
  ['design', 'Design', 'Colours, fonts, pictures and buttons', '- Only the brand colours\n- One filled button on a screen, the rest outlined'],
  ['layout', 'Layout', 'How pages are built up', '- The answer first, details below\n- A page ends with what to do next'],
  ['disclosures', 'Disclosures', 'What readers have to be told', '- Say it when a link earns us money\n- Say it when a text was written with AI'],
];
const FIELDS = ['audience', 'purpose', ...TEXTS.map(t => t[0])];
const MODES = [['off', 'Off', 'Nothing is checked before publishing.'],
  ['warn', 'Show what it finds', 'People see it before they publish, and decide themselves.'],
  ['block', 'Hold until it passes', 'Nothing goes out until every changed page follows the guidelines, whoever wrote it.']];

// Lines somebody can add and remove. fields: [[name, label, width]]
function lines(list, fields, add, ro) {
  const el = h('<div class="gl-rows"></div>');
  const line = v => {
    const r = h(`<div class="gl-row">${fields.map(([k, label, grow]) => `<input type="text" class="input" data-k="${k}" style="flex:${grow}" placeholder="${esc(label)}" aria-label="${esc(label)}" value="${esc(v[k] || '')}" ${ro ? 'disabled' : ''}>`).join('')}
      ${ro ? '' : '<button type="button" class="btn btn-sm btn-ghost">Remove</button>'}</div>`);
    if (!ro) r.querySelector('button').onclick = () => { r.remove(); el.dispatchEvent(new Event('input', { bubbles: true })); };
    return r;
  };
  el.append(...list.map(line));
  if (!ro) {
    const b = h(`<button type="button" class="btn btn-sm">${esc(add)}</button>`);
    b.onclick = () => { const r = line({}); b.before(r); r.querySelector('input').focus(); };
    el.append(b);
  }
  el.value = () => [...el.querySelectorAll('.gl-row')].map(r => Object.fromEntries([...r.querySelectorAll('input')].map(i => [i.dataset.k, i.value.trim()])));
  return el;
}

// Length limits: the theme's starting values, what the site changed, and limits of its own.
function limitsCard(d, onEdit) {
  const ro = !d.canManage, dis = ro ? 'disabled' : '', num = v => (v ? String(v) : '');
  const card = h(`<form class="card"><div class="card__head"><h2>Length limits</h2></div><div class="card__body">
    <label class="check"><input type="checkbox" name="on" ${dis}> Use length limits</label>
    <p class="hint gl-under">Claude writes within them, and the editors count along. ${d.theme ? `The starting values come from the theme, ${esc(d.theme)}.` : 'Your theme gives none, so these start from common values.'}</p>
    <div data-limits>
      <div class="gl-limit gl-limit--head" aria-hidden="true"><span>Part</span><span>At least</span><span>At most</span><span>Strict</span></div>
      <div data-parts></div>
      <p class="hint" style="margin-top:12px">In words; leave a field empty for no limit. Outside a limit is a suggestion before publishing. <strong style="font-weight:500">Strict</strong> holds the publish, when the check below is set to hold.</p>
    </div></div>
    ${ro ? '' : '<div class="card__foot"><button class="btn btn-primary">Save limits</button><button type="button" class="btn" data-add>Add a limit</button><button type="button" class="btn btn-ghost" data-reset>Back to the starting values</button></div>'}</form>`);
  const list = card.querySelector('[data-parts]');
  const nums = (p, n) => `<input type="number" class="input" min="0" max="500" data-k="min" aria-label="${esc(n)}: at least, in words" value="${num(p.min)}" ${dis}>
    <input type="number" class="input" min="0" max="500" data-k="max" aria-label="${esc(n)}: at most, in words" value="${num(p.max)}" ${dis}>
    <input type="checkbox" data-k="strict" aria-label="${esc(n)}: strict" ${p.strict ? 'checked' : ''} ${dis}>`;
  const row = p => {
    const r = p.own
      ? h(`<div class="gl-limit" data-own><span class="gl-limit__own"><input type="text" class="input" data-k="name" placeholder="Name, like Quote" aria-label="Name" value="${esc(p.name || '')}" ${dis}>
          <input type="text" class="input" data-k="classes" placeholder="Class, like .quote" aria-label="Class on the page" value="${esc((p.classes || []).map(c => '.' + c).join(', '))}" ${dis}>
          ${ro ? '' : '<button type="button" class="btn btn-sm btn-ghost">Remove</button>'}</span>${nums(p, p.name || 'New limit')}</div>`)
      : h(`<div class="gl-limit" data-id="${esc(p.id)}"><label class="check"><input type="checkbox" data-k="on" ${p.on ? 'checked' : ''} ${dis}> <span>${esc(p.name)}<span class="hint">${esc(p.hint || '')}</span></span></label>${nums(p, p.name)}</div>`);
    const b = r.querySelector('button');
    if (b) b.onclick = () => { r.remove(); onEdit(true); };
    return r;
  };
  const fill = parts => list.replaceChildren(...parts.map(row));
  const see = () => { card.querySelector('[data-limits]').hidden = !card.elements.on.checked; };
  card.elements.on.checked = d.on;
  fill(d.parts);
  see();
  if (ro) return card;
  card.addEventListener('input', () => { onEdit(true); see(); });
  card.querySelector('[data-add]').onclick = () => { card.elements.on.checked = true; see(); const r = row({ own: true }); list.append(r); r.querySelector('input').focus(); onEdit(true); };
  card.querySelector('[data-reset]').onclick = () => {              // limits somebody added themselves stay
    for (const p of d.parts.filter(x => !x.own)) list.querySelector(`[data-id="${CSS.escape(p.id)}"]`).replaceWith(row({ ...p, ...p.start }));
    onEdit(true);
  };
  card.onsubmit = async e => {
    e.preventDefault();
    const read = r => Object.fromEntries([...r.querySelectorAll('[data-k]')].map(i => [i.dataset.k, i.type === 'checkbox' ? i.checked : i.value.trim()]));
    try {
      await api('guidelines/limits', { method: 'POST', json: { on: card.elements.on.checked, parts: [...list.querySelectorAll('[data-id]')].map(r => ({ id: r.dataset.id, ...read(r) })), own: [...list.querySelectorAll('[data-own]')].map(read) } });
      forgetLimits(); onEdit(false); toast('Saved', 'ok');
    } catch (err) { fail(err); }
  };
  return card;
}

// The voice score: the guide, the facts, and what holds a publish. features/_guidelines_voice.py
function voiceCard(d, claude, onEdit) {
  const ro = !d.canManage, dis = ro ? 'disabled' : '';
  const pick = (name, now, list) => `<select id="gl-v-${name}" name="${name}" ${dis}>${list.map(([v, l]) => `<option value="${v}" ${Number(now) === v ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
  const card = h(`<form class="card"><div class="card__head"><h2>Voice score</h2></div><div class="card__body">
    <label class="check"><input type="checkbox" name="on" ${d.on ? 'checked' : ''} ${dis}> Score pages against a voice guide</label>
    <p class="hint gl-under">Claude reads each changed page against the whole guide and scores it from 1 to 5. It also follows the guide when it writes. ${claude ? '' : 'Needs a Claude key: <a href="/admin/settings/advanced">add it in Settings</a>.'}</p>
    <div data-voice>
      <div class="field"><label for="gl-v-guide">Voice guide</label><textarea id="gl-v-guide" name="guide" rows="10" placeholder="Paste the guide, or choose a text or Markdown file" ${dis}></textarea>
        ${ro ? '' : '<div><button type="button" class="btn btn-sm" data-file>Choose a file</button><input type="file" accept=".md,.txt,text/plain,text/markdown" hidden></div>'}</div>
      <div class="field"><label for="gl-v-facts">Facts <span class="hint">Prices, counts, statuses and terms, one on each line</span></label><textarea id="gl-v-facts" name="facts" rows="5" placeholder="${esc('- Free trial: 14 days, no free plan\n- SOC 2: Type II')}" ${dis}></textarea>
        <span class="hint">A page that contradicts one of these is held. A number about you that is not here is a suggestion.</span></div>
      <div class="gl-holds">
        <div class="field"><label for="gl-v-floor">Hold when a core dimension scores</label>${pick('floor', d.floor, [[0, 'Never'], [1, '1'], [2, '2 or lower'], [3, '3 or lower']])}</div>
        <div class="field"><label for="gl-v-repeats">Hold when a pattern comes back</label>${pick('repeats', d.repeats, [[0, 'Never'], ...[2, 3, 4, 5, 6, 8, 10].map(n => [n, `${n} times`])])}</div>
        <div class="field"><label for="gl-v-least">Hold when the average is under</label>${pick('least', d.least, [[0, 'Never'], [3, '3.0'], [3.2, '3.2'], [3.5, '3.5'], [4, '4.0'], [4.2, '4.2']])}</div>
      </div>
      <p class="hint">This holds a publish only when the check below is set to hold. A page that would be held for a score or a pattern is read twice: the better score counts, and only the examples both readings point at.</p>
      <details class="gl-dims"><summary>Dimensions</summary>
        <div class="gl-dim gl-dim--head" aria-hidden="true"><span>Dimension</span><span>What 1 looks like</span><span>What 5 looks like</span><span>Core</span></div>
        <div data-dims></div>
        ${ro ? '' : '<div class="gl-dims__foot"><button type="button" class="btn btn-sm" data-add>Add a dimension</button><button type="button" class="btn btn-sm btn-ghost" data-reset>Back to the starting list</button></div>'}</details>
    </div></div>
    ${ro ? '' : '<div class="card__foot"><button class="btn btn-primary">Save voice score</button></div>'}</form>`);
  const f = card.elements, see = () => { card.querySelector('[data-voice]').hidden = !f.on.checked; };
  f.guide.value = d.guide; f.facts.value = d.facts;
  const dims = card.querySelector('[data-dims]');
  const dim = x => {
    const n = esc(x.name || 'New dimension');
    const r = h(`<div class="gl-dim" data-id="${esc(x.id || '')}"><div class="gl-dim__name"><label class="check"><input type="checkbox" data-k="on" ${x.on === false ? '' : 'checked'} ${dis}> Use it</label>
        <input type="text" class="input" data-k="name" maxlength="60" placeholder="Name" aria-label="Name" value="${esc(x.name || '')}" ${dis}>
        <select class="input" data-k="for" aria-label="${n}: which pages" ${dis}>${d.for.map(([v, l]) => `<option value="${v}" ${x.for === v ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></div>
      <textarea class="input" rows="4" maxlength="400" data-k="low" placeholder="What 1 looks like" aria-label="${n}: what 1 looks like" ${dis}>${esc(x.low || '')}</textarea>
      <textarea class="input" rows="4" maxlength="400" data-k="high" placeholder="What 5 looks like" aria-label="${n}: what 5 looks like" ${dis}>${esc(x.high || '')}</textarea>
      <div class="gl-dim__end"><input type="checkbox" data-k="core" aria-label="${n}: core" ${x.core ? 'checked' : ''} ${dis}>${ro ? '' : '<button type="button" class="btn btn-sm btn-ghost">Remove</button>'}</div></div>`);
    if (!ro) r.querySelector('button').onclick = () => { r.remove(); onEdit(true); };
    return r;
  };
  dims.append(...d.dimensions.map(dim));
  see();
  if (ro) return card;
  card.addEventListener('input', () => { onEdit(true); see(); });
  card.querySelector('[data-add]').onclick = () => { const r = dim({}); dims.append(r); r.querySelector('[data-k=name]').focus(); onEdit(true); };
  card.querySelector('[data-reset]').onclick = () => {
    if (!confirm('Replace your dimensions with the starting list? Nothing is saved until you save.')) return;
    dims.replaceChildren(...d.start.map(dim)); onEdit(true);
  };
  const file = card.querySelector('input[type=file]');
  card.querySelector('[data-file]').onclick = () => file.click();
  file.onchange = async () => {
    const it = file.files[0];
    file.value = '';
    if (!it) return;
    if (it.size > 400000) return fail(new Error('That file is too big for a voice guide.'));
    f.guide.value = await it.text(); onEdit(true);
  };
  card.onsubmit = async e => {
    e.preventDefault();
    try {
      const now = await api('guidelines/voice', { method: 'POST', json: { on: f.on.checked, guide: f.guide.value, facts: f.facts.value, floor: f.floor.value, repeats: f.repeats.value, least: f.least.value,
        dimensions: [...dims.children].map(r => ({ id: r.dataset.id, ...Object.fromEntries([...r.querySelectorAll('[data-k]')].map(i => [i.dataset.k, i.type === 'checkbox' ? i.checked : i.value.trim()])) })) } });
      dims.replaceChildren(...now.dimensions.map(dim));                    // new ones have an id now
      onEdit(false); toast('Saved', 'ok');
    } catch (err) { fail(err); }
  };
  return card;
}

async function view(main, ctx) {
  const [d, lim, vo] = await Promise.all([api('guidelines'), api('guidelines/limits'), api('guidelines/voice')]).catch(err => { fail(err); return []; });
  if (!d) return;
  const ro = !d.canManage, dis = ro ? 'disabled' : '';
  ctx.header(main, 'Guidelines', 'Who the site is for, and how it sounds and looks. Claude follows this in everything it writes and designs here.',
    (ctx.can('ai.use') ? '<button class="btn" data-all>Check every page</button>' : '') + (!ro && d.claude ? '<button class="btn" data-draft>Draft from my pages</button>' : ''));

  const form = h(`<form class="gl">
    <section class="card"><div class="card__head"><h2>Audience and purpose</h2></div><div class="card__body">
      <div class="field"><label for="gl-audience">Who the site is for</label><textarea id="gl-audience" name="audience" rows="3" ${dis}></textarea></div>
      <div class="field"><label for="gl-purpose">What the site is for</label><textarea id="gl-purpose" name="purpose" rows="3" ${dis}></textarea>
        <span class="hint">A page or post can have its own: choose Audience and purpose in its menu.</span></div></div></section>
    <section class="card"><div class="card__head"><h2>Principles</h2></div><div class="card__body">
      ${TEXTS.map(([k, label, hint, ph]) => `<div class="field"><label for="gl-${k}">${label} <span class="hint">${hint}</span></label><textarea id="gl-${k}" name="${k}" rows="4" placeholder="${esc(ph)}" ${dis}></textarea></div>`).join('')}</div></section>
    <section class="card"><div class="card__head"><h2>Exact rules</h2></div><div class="card__body">
      <div class="field"><span class="label">Words to avoid</span><div data-words></div><span class="hint">Leave the number empty when a word may not be used at all.</span></div>
      <div class="field"><span class="label">Text a page must have</span><div data-required></div>
        <span class="hint">Leave both conditions empty for every page. Separate several words with commas.</span></div></div></section>
    ${ro ? '' : '<div class="gl-save"><button class="btn btn-primary">Save guidelines</button><span class="hint" data-state></span></div>'}</form>`);
  for (const k of FIELDS) form.elements[k].value = d.site[k] || '';
  const words = lines(d.site.words, [['avoid', 'Word or phrase', 1], ['use', 'Write this instead (optional)', 2], ['times', 'Most times on a page (0)', 1]], 'Add a word', ro);
  const required = lines(d.site.required, [['text', 'Exact text', 2], ['when', 'When the page mentions', 1], ['pages', 'On pages under, like /blog', 1]], 'Add a text', ro);
  form.querySelector('[data-words]').append(words);
  form.querySelector('[data-required]').append(required);
  main.append(form);

  let dirty = false, limitsDirty = false, voiceDirty = false;
  form.addEventListener('input', () => { dirty = true; const s = form.querySelector('[data-state]'); if (s) s.textContent = 'Not saved yet'; });
  ctx.leaveGuard(() => !(dirty || limitsDirty || voiceDirty) || confirm('Leave without saving the guidelines?'));
  form.onsubmit = async e => {
    e.preventDefault();
    const b = form.querySelector('.gl-save .btn');
    b.disabled = true;
    try {
      await api('guidelines', { method: 'POST', json: { ...Object.fromEntries(FIELDS.map(k => [k, form.elements[k].value])), words: words.value(), required: required.value() } });
      dirty = false; form.querySelector('[data-state]').textContent = ''; toast('Saved', 'ok');
    } catch (err) { fail(err); }
    b.disabled = false;
  };

  main.append(voiceCard(vo, d.claude, v => { voiceDirty = v; }));
  main.append(limitsCard(lim, v => { limitsDirty = v; }));

  const s = d.settings;
  const gate = h(`<form class="card"><div class="card__head"><h2>Check before publishing</h2></div><div class="card__body">
    <div class="gl-modes" role="radiogroup" aria-label="Check before publishing">${MODES.map(([v, label, hint]) => `<label class="gl-mode"><input type="radio" name="mode" value="${v}" ${s.mode === v ? 'checked' : ''} ${dis}><span>${label}<span class="hint">${hint}</span></span></label>`).join('')}</div>
    <div data-more ${s.mode === 'off' ? 'hidden' : ''}>
      ${d.environments > 1 ? `<div class="field"><label for="gl-where">Where</label><select id="gl-where" name="where" ${dis}><option value="production">Only for the live site</option><option value="all" ${s.where === 'all' ? 'selected' : ''}>For test environments too</option></select></div>` : ''}
      <label class="check"><input type="checkbox" name="ai" ${s.ai ? 'checked' : ''} ${dis}> Claude judges the principles, audience and purpose</label>
      <p class="hint gl-under">${d.claude ? 'Every changed page is sent to Claude, on your key. Without this only the exact rules and length limits are checked.' : 'Needs a Claude key: <a href="/admin/settings/advanced">add it in Settings</a>. Without this only the exact rules and length limits are checked.'}</p>
      <label class="check"><input type="checkbox" name="accept" ${s.accept ? 'checked' : ''} ${dis}> Owners and admins may accept a finding, with a reason</label>
      <p class="hint gl-under">It is kept in the activity log.</p></div>
    <p class="hint">It reads words, layout and styles. It does not look at pictures.</p></div>
    ${ro ? '' : '<div class="card__foot"><button class="btn btn-primary">Save</button></div>'}</form>`);
  gate.addEventListener('change', () => { gate.querySelector('[data-more]').hidden = gate.elements.mode.value === 'off'; });
  gate.onsubmit = async e => {
    e.preventDefault();
    const f = gate.elements;
    try {
      await api('guidelines/settings', { method: 'POST', json: { mode: f.mode.value, ...(f.where ? { where: f.where.value } : {}), ai: f.ai.checked, accept: f.accept.checked } });
      toast('Saved', 'ok');
    } catch (err) { fail(err); }
  };
  main.append(gate);

  const own = Object.entries(d.pages);
  if (own.length) {
    const card = h('<section class="card"><div class="card__head"><h2>Pages with their own audience, purpose or type</h2></div><div class="list"></div></section>');
    for (const [key, p] of own) {
      const row = h(`<div class="list-row"><div class="grow"><div>${esc(p.title)}</div><div class="hint">${esc([p.audience, p.purpose, p.type && `Type: ${(vo.types.find(t => t[0] === p.type) || [])[1] || p.type}`].filter(Boolean).join(' · '))}</div></div><button class="btn btn-sm" type="button">Change</button></div>`);
      const [coll, id] = key.split('/');
      row.querySelector('button').onclick = async () => { await audienceBox(p.path ? { path: p.path } : { coll, id }, p.title); if (!dirty && !limitsDirty && !voiceDirty) ctx.route(); };
      card.querySelector('.list').append(row);
    }
    main.append(card);
  }
  if (d.accepted.length) {
    const card = h('<section class="card"><div class="card__head"><h2>Accepted as it is</h2></div><div class="list"></div></section>');
    for (const a of d.accepted) {
      const row = h(`<div class="list-row"><div class="grow"><div>${esc(a.where)}: ${esc(a.problem)}${a.quote ? ` “${esc(a.quote)}”` : ''}</div><div class="hint">${esc(a.reason)} · ${esc(a.by)}, ${ago(a.time)}</div></div>${ro ? '' : '<button class="btn btn-sm" type="button">No longer accept</button>'}</div>`);
      if (!ro) row.querySelector('button').onclick = async () => {
        try { await api('guidelines/accept', { method: 'POST', json: { id: a.id, remove: true } }); row.remove(); toast('Removed', 'ok'); } catch (err) { fail(err); }
      };
      card.querySelector('.list').append(row);
    }
    main.append(card);
  }

  const all = main.querySelector('[data-all]');
  if (all) all.onclick = () => showCheck(modal({ title: 'Check every page', size: 'wide', body: '<p class="hint" data-step aria-live="polite">Reading the drafts…</p>', actions: [{ label: 'Close', kind: 'primary' }] }), { all: true });

  const draft = main.querySelector('[data-draft]');
  if (draft) draft.onclick = async () => {
    draft.disabled = true; draft.textContent = 'Reading your pages…';
    try {
      const { job } = await api('guidelines/draft', { method: 'POST', json: {} });
      let j;
      do { await new Promise(ok => setTimeout(ok, 600)); j = await api('jobs?id=' + encodeURIComponent(job)); } while (j.state === 'running');
      if (j.state !== 'done') throw new Error(j.error || 'Claude did not finish. Try again.');
      let n = 0;
      for (const [k, v] of Object.entries(j.result)) if (v && !form.elements[k].value.trim()) { form.elements[k].value = v; n++; }       // what somebody wrote stays
      if (n) form.dispatchEvent(new Event('input'));
      toast(n ? 'The empty fields are filled in. Read them, correct them, then save.' : 'Every field already has text. Empty one to have it drafted.', 'ok');
    } catch (err) { fail(err); }
    draft.disabled = false; draft.textContent = 'Draft from my pages';
  };
}

export default [{ id: 'guidelines', label: 'Guidelines', icon: ICON, group: 'Look', order: 15, perm: 'site.view', view }];
