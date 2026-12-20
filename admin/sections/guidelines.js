// Guidelines (features/guidelines.py): who the site is for, how it sounds and looks, and the check before publishing. /admin/guidelines
import { api, esc, h, toast, fail, modal, ago } from '../common.js';
import { showCheck, audienceBox } from '../guidelines.js';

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

async function view(main, ctx) {
  const d = await api('guidelines').catch(fail);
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
      <div class="field"><span class="label">Words to avoid</span><div data-words></div></div>
      <div class="field"><span class="label">Text a page must have</span><div data-required></div>
        <span class="hint">Leave both conditions empty for every page. Separate several words with commas.</span></div></div></section>
    ${ro ? '' : '<div class="gl-save"><button class="btn btn-primary">Save guidelines</button><span class="hint" data-state></span></div>'}</form>`);
  for (const k of FIELDS) form.elements[k].value = d.site[k] || '';
  const words = lines(d.site.words, [['avoid', 'Word or phrase', 1], ['use', 'Write this instead (optional)', 2]], 'Add a word', ro);
  const required = lines(d.site.required, [['text', 'Exact text', 2], ['when', 'When the page mentions', 1], ['pages', 'On pages under, like /blog', 1]], 'Add a text', ro);
  form.querySelector('[data-words]').append(words);
  form.querySelector('[data-required]').append(required);
  main.append(form);

  let dirty = false;
  form.addEventListener('input', () => { dirty = true; const s = form.querySelector('[data-state]'); if (s) s.textContent = 'Not saved yet'; });
  ctx.leaveGuard(() => !dirty || confirm('Leave without saving the guidelines?'));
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

  const s = d.settings;
  const gate = h(`<form class="card"><div class="card__head"><h2>Check before publishing</h2></div><div class="card__body">
    <div class="gl-modes" role="radiogroup" aria-label="Check before publishing">${MODES.map(([v, label, hint]) => `<label class="gl-mode"><input type="radio" name="mode" value="${v}" ${s.mode === v ? 'checked' : ''} ${dis}><span>${label}<span class="hint">${hint}</span></span></label>`).join('')}</div>
    <div data-more ${s.mode === 'off' ? 'hidden' : ''}>
      ${d.environments > 1 ? `<div class="field"><label for="gl-where">Where</label><select id="gl-where" name="where" ${dis}><option value="production">Only for the live site</option><option value="all" ${s.where === 'all' ? 'selected' : ''}>For test environments too</option></select></div>` : ''}
      <label class="check"><input type="checkbox" name="ai" ${s.ai ? 'checked' : ''} ${dis}> Claude judges the principles, audience and purpose</label>
      <p class="hint gl-under">${d.claude ? 'Every changed page is sent to Claude, on your key. Without this only the exact rules are checked.' : 'Needs a Claude key: <a href="/admin/settings/advanced">add it in Settings</a>. Without this only the exact rules are checked.'}</p>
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
    const card = h('<section class="card"><div class="card__head"><h2>Pages with their own audience or purpose</h2></div><div class="list"></div></section>');
    for (const [key, p] of own) {
      const row = h(`<div class="list-row"><div class="grow"><div>${esc(p.title)}</div><div class="hint">${esc([p.audience, p.purpose].filter(Boolean).join(' · '))}</div></div><button class="btn btn-sm" type="button">Change</button></div>`);
      const [coll, id] = key.split('/');
      row.querySelector('button').onclick = async () => { await audienceBox(p.path ? { path: p.path } : { coll, id }, p.title); if (!dirty) ctx.route(); };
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
