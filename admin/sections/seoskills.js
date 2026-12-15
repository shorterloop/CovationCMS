// Grow › SEO skills (features/seoskills.py): the 32 SE Ranking SEO skills (MIT, github.com/seranking/seo-skills), run with Claude.
//   /admin/seoskills               Skills: the catalogue by group, with a search; Run opens the form
//   /admin/seoskills/tracking      Tracking: traffic, keywords and positions, backlinks and competitors over time (admin/seoskills/tracking.js)
//   /admin/seoskills/rankings      Rankings: daily positions on desktop and mobile, by country or city, with SERP features (rankings.js)
//   /admin/seoskills/keywords      Keywords: a keyword explorer; ?id= opens one search (explore.js)
//   /admin/seoskills/ai            AI search: share of voice in AI engines over time, and the prompts to win (ai.js)
//   /admin/seoskills/reports       Reports: branded client reports, emailed monthly or shared by a private link (reports.js)
//   /admin/seoskills/runs          Runs: every run with its status, findings and cost, and a Fix button
//   /admin/seoskills/run?id=<id>   One run: live progress; then the report, findings (fix automatically or by hand), drafts and tasks
//                                  (admin/seoskills/actions.js), files, exports, repeat weekly or monthly, what changed since the last run
//                                  ?fix=all starts the automatic fix of every open problem; ?act=1 turns the report into fixes
//   /admin/seoskills/connections   SE Ranking key or DataForSEO login, Claude, Google, Bing, Planable, and the limits of a run
import { api, esc, h, go, where, toast, fail, ago, when, modal, confirmBox, copyText, size } from '../common.js';

const BASE = '/admin/seoskills';
const TABS = [['', 'Skills'], ['tracking', 'Tracking'], ['rankings', 'Rankings'], ['keywords', 'Keywords'], ['ai', 'AI search'], ['reports', 'Reports'], ['runs', 'Runs'], ['connections', 'Connections']];
const REPEAT = [['off', 'Does not repeat'], ['weekly', 'Every week'], ['monthly', 'Every month']];
const NEED = { seranking: 'SEO data', google: 'Google', planable: 'Drafts posts' };
const SEV = { critical: 'badge-danger', high: 'badge-danger', medium: 'badge-warn', low: '' };
const STATUS = { running: ['Running', 'badge-brand'], done: ['Done', 'badge-ok'], failed: ['Failed', 'badge-danger'], cancelled: ['Stopped', ''] };
const FSTATUS = { open: ['Open', 'badge-warn'], planned: ['Fix ready', 'badge-brand'], fixed: ['Fixed', 'badge-ok'], ignored: ['Ignored', ''] };
const plural = (n, w) => `${n} ${n === 1 ? w : w + 's'}`;
const badge = ([label, cls]) => `<span class="badge ${cls}">${esc(label)}</span>`;
const money = c => (c || c === 0) ? '$' + Number(c).toFixed(c < 1 ? 3 : 2) : '';
const exportUrl = (id, fmt, view) => `/admin/api/seoskills/export?run=${encodeURIComponent(id)}&format=${fmt}${view ? '&view=1' : ''}`;
const fileUrl = (id, n) => `/admin/api/seoskills/file?run=${encodeURIComponent(id)}&n=${n}`;

async function view(main, ctx) {
  const w = where();
  const sub = w.rest[0] || '';
  ctx.header(main, 'SEO skills', '32 SEO skills from SE Ranking, run by Claude on your site: audits, keyword research, content briefs, backlinks, AI search visibility and plans. Problems found on your pages can be fixed here.');
  if (sub === 'run') return runView(main, ctx, w.params.get('id') || '');
  const nav = h(`<nav class="tabs sk-tabs" aria-label="SEO skills">${TABS.map(([id, label]) =>
    `<a class="tab${id === sub ? ' on' : ''}" href="${BASE}${id ? '/' + id : ''}"${id === sub ? ' aria-current="page"' : ''}>${esc(label)}</a>`).join('')}</nav>`);
  const body = h('<div class="sk"><p class="hint" role="status">Loading…</p></div>');
  main.append(nav, body);
  const again = () => { main.innerHTML = ''; view(main, ctx); };
  if (sub === 'tracking') return (await import('../seoskills/tracking.js')).trackingTab(body, ctx, again);
  if (sub === 'rankings') return (await import('../seoskills/rankings.js')).rankingsTab(body, ctx, again);
  if (sub === 'keywords') return (await import('../seoskills/explore.js')).exploreTab(body, ctx, again);
  if (sub === 'ai') return (await import('../seoskills/ai.js')).aiTab(body, ctx, again);
  if (sub === 'reports') return (await import('../seoskills/reports.js')).reportsTab(body, ctx, again);
  let data;
  try { data = await api('seoskills'); }
  catch (e) { body.innerHTML = `<div class="card sk-state"><strong>SEO skills did not load</strong><p class="hint">${esc(e.message)}</p></div>`; return; }
  body.innerHTML = '';
  const redraw = () => { main.innerHTML = ''; view(main, ctx); };
  if (sub === 'runs') return runsTab(body, data, redraw);
  if (sub === 'connections') return connectionsTab(body, data, redraw);
  return skillsTab(body, data);
}

// ---------------------------------------------------------------- Skills

function readiness(data) {
  const c = data.connections, out = [];
  if (!c.claude) out.push(`<div class="notice notice-warn">Add your Claude API key in <a href="/admin/settings/advanced">Settings › Advanced</a>. The skills install in your Claude workspace as soon as the key is saved.</div>`);
  else if (data.skillsState.running) out.push('<div class="notice">Installing the skills in your Claude workspace…</div>');
  else if (data.skillsState.error) out.push(`<div class="notice notice-warn">Some skills did not install: ${esc(data.skillsState.error)} <a href="/admin/settings/advanced">Open Claude skills</a></div>`);
  if (!c.data) out.push(`<div class="notice">Most skills use SEO data (keywords, backlinks, competitors, AI search). <a href="${BASE}/connections">Connect SE Ranking or DataForSEO</a>. Skills marked “Works now” run without either.</div>`);
  return out.join('');
}

function skillsTab(body, data) {
  body.append(h(`<div>${readiness(data)}</div>`));
  const bar = h(`<div class="sk-bar"><input class="input sk-search" type="search" placeholder="Search skills" aria-label="Search skills">
    <div class="sk-chips" role="group" aria-label="Show"><button class="btn btn-sm on" type="button" data-g="" aria-pressed="true">All</button>${data.groups.map(g =>
    `<button class="btn btn-sm" type="button" data-g="${esc(g.id)}" aria-pressed="false">${esc(g.title)}</button>`).join('')}</div></div>`);
  const list = h('<div class="sk-groups"></div>');
  body.append(bar, list);
  let group = '', q = '';
  const draw = () => {
    list.innerHTML = '';
    for (const g of data.groups) {
      if (group && g.id !== group) continue;
      const skills = data.skills.filter(s => s.group === g.id && (!q || (s.title + ' ' + s.summary + ' ' + s.id).toLowerCase().includes(q)));
      if (!skills.length) continue;
      const sec = h(`<section class="sk-group"><div class="sk-group__head"><h2>${esc(g.title)}</h2><p class="hint">${esc(g.summary)}</p></div><div class="sk-grid"></div></section>`);
      for (const s of skills) sec.querySelector('.sk-grid').append(skillCard(s, data));
      list.append(sec);
    }
    if (!list.children.length) list.append(h('<div class="card sk-state"><strong>No skill matches</strong><p class="hint">Try another word.</p></div>'));
  };
  bar.querySelector('input').oninput = e => { q = e.target.value.trim().toLowerCase(); draw(); };
  bar.querySelectorAll('[data-g]').forEach(b => b.onclick = () => {
    group = b.dataset.g;
    bar.querySelectorAll('[data-g]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); });
    draw();
  });
  draw();
}

function skillCard(s, data) {
  const c = data.connections;
  const blocked = (s.needs || []).includes('seranking') && !c.data;
  const tags = [];
  if (!(s.needs || []).includes('seranking')) tags.push('<span class="badge badge-ok">Works now</span>');
  for (const n of s.needs || []) tags.push(`<span class="badge">${esc(NEED[n] || n)}</span>`);
  if (s.fixes) tags.push('<span class="badge badge-brand">Fixes pages</span>');
  if (s.status === 'error') tags.push('<span class="badge badge-danger">Not installed</span>');
  const card = h(`<article class="card sk-card"><div class="card__body"><h3>${esc(s.title)}</h3><p class="sk-card__sum">${esc(s.summary)}</p>
    <div class="sk-tags">${tags.join('')}</div></div><div class="card__foot sk-card__foot"><code class="sk-id">${esc(s.id)}</code>
    <button class="btn btn-sm${blocked ? '' : ' btn-primary'}" type="button"${data.can.run ? '' : ' disabled'}>${blocked ? 'Connect SEO data' : 'Run'}</button></div></article>`);
  card.querySelector('button').onclick = () => blocked ? go(BASE + '/connections') : runForm(s, data);
  return card;
}

function fieldHtml(name, s, data, prev) {
  const label = data.fields.labels[name] || name, hint = data.fields.hints[name] || '';
  const req = s.fields[name];
  const id = 'sk-f-' + name;
  let val = prev[name] ?? '';
  if (!val && name === 'domain') val = data.site.domain || '';
  if (!val && name === 'country') val = data.settings.country || 'us';
  let input;
  if (name === 'mode' && (s.modes || []).length) input = `<select class="input" id="${id}" name="mode">${s.modes.map(m => `<option${m === val ? ' selected' : ''}>${esc(m)}</option>`).join('')}</select>`;
  else if (['keywords', 'competitors', 'notes'].includes(name)) input = `<textarea class="input" id="${id}" name="${name}" rows="${name === 'notes' ? 3 : 4}">${esc(val)}</textarea>`;
  else input = `<input class="input" id="${id}" name="${name}" value="${esc(val)}"${name === 'country' ? ' maxlength="2" autocomplete="off"' : ''}>`;
  return `<div class="field"><label for="${id}">${esc(label)}${req ? '' : ' <span class="hint">(optional)</span>'}</label>${input}${hint ? `<p class="hint">${esc(hint)}</p>` : ''}</div>`;
}

export function runForm(s, data, prev = {}) {
  const c = data.connections;
  const warn = [];
  if (!c.claude) warn.push('Add your Claude API key in Settings › Advanced first.');
  if ((s.needs || []).includes('google') && !c.google.searchConsole && !c.google.pagespeed) warn.push('Google is not connected: the steps that need Search Console or PageSpeed are skipped. Connect it in Website health › Connections.');
  if ((s.needs || []).includes('planable')) warn.push('Posts are written as drafts in posts.csv for you to copy. Nothing is scheduled or posted.');
  const body = h(`<form class="sk-form" novalidate><p class="hint">${esc(s.summary)}</p>
    ${warn.map(x => `<div class="notice">${esc(x)}</div>`).join('')}
    ${Object.keys(s.fields).map(n => fieldHtml(n, s, data, prev)).join('')}
    ${s.writes && c.seranking ? `<label class="check"><input type="checkbox" name="allowWrites"> <span>Let it create projects, audits or tracked keywords in SE Ranking when the skill needs them</span></label>` : ''}
    <p class="hint">Runs in the background for up to ${esc(data.settings.maxMinutes)} minutes and uses Claude${(s.needs || []).includes('seranking') ? ` and ${c.seranking ? 'SE Ranking credits' : 'DataForSEO balance'} (at most ${esc(data.settings.maxCalls)} data calls)` : ''}. You can leave this page.</p></form>`);
  const send = async () => {
    const fd = new FormData(body);
    const inputs = {};
    for (const n of Object.keys(s.fields)) inputs[n] = String(fd.get(n) || '').trim();
    const r = await api('seoskills/run', { method: 'POST', json: { skill: s.id, inputs, allowWrites: fd.get('allowWrites') === 'on' } });
    toast('Started. You can leave this page.', 'ok');
    go(`${BASE}/run?id=${r.id}`);
  };
  body.onsubmit = e => { e.preventDefault(); send().then(() => m.close(), fail); };
  const m = modal({ title: s.title, body, actions: [{ label: 'Cancel' }, { label: 'Run the skill', kind: 'primary', onClick: send }] });
}

// ---------------------------------------------------------------- Runs

function runsTab(body, data, redraw) {
  if (!data.runs.length) {
    body.append(h(`<div class="card sk-state"><strong>No runs yet</strong><p class="hint">Run a skill from the catalogue. Every run keeps its report, files and findings here.</p><a class="btn btn-primary" href="${BASE}">Choose a skill</a></div>`));
    return;
  }
  const table = h(`<div class="card sk-runs"><table class="sk-table"><thead><tr><th>Skill</th><th>For</th><th>Status</th><th>Findings</th><th>Cost</th><th>When</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody></tbody></table></div>`);
  const tb = table.querySelector('tbody');
  for (const r of data.runs) {
    const tr = h(`<tr><td><a href="${BASE}/run?id=${esc(r.id)}">${esc(r.title)}</a></td><td class="sk-target">${esc(r.target || '')}</td>
      <td>${badge(STATUS[r.status] || [r.status, ''])}${repeats(r, data) ? ` <span class="badge" title="Repeats ${esc(repeats(r, data))}">${esc(repeats(r, data))}</span>` : ''}</td><td>${r.findings ? `${plural(r.open, 'open problem')}${r.fixable ? `<span class="hint"> · ${r.fixable} Claude can fix</span>` : ''}` : '<span class="hint">None</span>'}</td>
      <td class="sk-num">${esc(money(r.cost))}${r.units ? `<span class="hint"> · ${esc(r.units)} credits</span>` : ''}${r.dfsCost ? `<span class="hint"> · DataForSEO ${esc(money(r.dfsCost))}</span>` : ''}</td><td title="${esc(when(r.time))}">${esc(ago(r.time))}</td>
      <td class="sk-row-actions">${rowActions(r, data)}${r.status === 'running' ? '' : '<button class="btn btn-ghost btn-sm" type="button" data-del>Delete</button>'}</td></tr>`);
    const del = tr.querySelector('[data-del]');
    if (del) del.onclick = async () => {
      if (!await confirmBox('Delete this run?', `The report, files and findings of ${esc(r.title)} are deleted. Fixes already applied stay.`, { ok: 'Delete', danger: true })) return;
      try { await api('seoskills/delete', { method: 'POST', json: { id: r.id } }); toast('Deleted.', 'ok'); redraw(); } catch (e) { fail(e); }
    };
    tb.append(tr);
  }
  body.append(table);
  const sch = data.schedules || [];
  if (sch.length) {
    const card = h(`<section class="card"><div class="card__head"><div><h2>Repeating runs</h2><p class="hint">Each repeat uses Claude and SE Ranking credits.</p></div></div><ul class="card__body sk-tasks">
      ${sch.map(x => `<li class="sk-task"><span><strong>${esc(x.title)}</strong><span class="hint">${esc(x.target || '')} · ${x.every === 'weekly' ? 'every week' : 'every month'} · next ${esc(when(x.next))} · set by ${esc(x.by)}${x.error ? ` · <span class="sk-delta--down">${esc(x.error)}</span>` : ''}</span></span>
        <span class="sk-task__end">${data.can.run ? `<button class="btn btn-sm" type="button" data-stop="${esc(x.id)}">Stop repeating</button>` : ''}</span></li>`).join('')}</ul></section>`);
    card.querySelectorAll('[data-stop]').forEach(b => b.onclick = async () => {
      try { await api('seoskills/schedule', { method: 'POST', json: { stop: b.dataset.stop } }); toast('It will not repeat.', 'ok'); redraw(); } catch (e) { fail(e); }
    });
    body.append(card);
  }
}

function repeats(r, data) {
  const s = (data.schedules || []).find(x => x.skill === r.skill && (x.target || '') === (r.target || ''));
  return s ? (s.every === 'weekly' ? 'Weekly' : 'Monthly') : '';
}

function rowActions(r, data) {
  if (r.status !== 'done') return '';
  const link = (q, label, primary) => `<a class="btn btn-sm${primary ? ' btn-primary' : ''}" href="${BASE}/run?id=${esc(r.id)}&${q}">${esc(label)}</a>`;
  if (r.fixable && data.can.fix) return link('tab=findings&fix=all', `Fix ${plural(r.fixable, 'problem')}`, true);
  if (r.drafts) return link('tab=actions', `Write ${plural(r.drafts, 'draft')}`, true);
  if (!r.acted && data.can.run) return link('act=1', 'Turn into fixes', false);
  if (r.tasks) return link('tab=actions', plural(r.tasks, 'task') + ' to do', false);
  return '';
}

// ---------------------------------------------------------------- one run

async function runView(main, ctx, id) {
  const back = h(`<p class="sk-back"><a href="${BASE}/runs">← All runs</a></p>`);
  const box = h('<div class="sk"><p class="hint" role="status">Loading…</p></div>');
  main.append(back, box);
  let data;
  try { data = await api('seoskills'); } catch (e) { data = null; }
  const load = async () => {
    let run;
    try { run = await api('seoskills/run?id=' + encodeURIComponent(id)); }
    catch (e) { box.innerHTML = `<div class="card sk-state"><strong>This run was not found</strong><p class="hint">${esc(e.message)}</p><a class="btn" href="${BASE}/runs">All runs</a></div>`; return; }
    if (!box.isConnected) return;
    if (run.status === 'running') { progress(box, run); setTimeout(load, 2500); return; }
    finished(box, run, data, ctx, load);
  };
  load();
}

function progress(box, run) {
  const log = (run.log || []).slice(-14);
  box.innerHTML = '';
  const card = h(`<section class="card"><div class="card__head"><div><h2>${esc(run.title)}</h2><p class="hint">${esc(run.target || '')}</p></div>${badge(STATUS.running)}</div>
    <div class="card__body"><div class="sk-progress" role="status" aria-live="polite"><span class="sk-spin" aria-hidden="true"></span><span>${esc(run.stage || 'Working')}</span>
    ${run.progress ? `<span class="hint">${Math.floor(run.progress.seconds / 60)} min ${run.progress.seconds % 60} s</span>` : ''}</div>
    <p class="hint">${plural(run.seCalls || 0, 'SE Ranking call')} · ${plural(run.fetches || 0, 'page')} fetched. You can leave this page: you get a notification when it is ready.</p>
    ${log.length ? `<pre class="sk-log">${esc(log.join('\n'))}</pre>` : ''}</div>
    <div class="card__foot"><button class="btn btn-danger btn-sm" type="button" data-stop>Stop</button></div></section>`);
  card.querySelector('[data-stop]').onclick = async e => {
    e.target.disabled = true;
    try { await api('seoskills/cancel', { method: 'POST', json: { id: run.id } }); toast('Stopping…'); } catch (err) { fail(err); e.target.disabled = false; }
  };
  box.append(card);
}

function compareHtml(run) {
  const c = run.compare;
  if (!c) return '';
  const list = (rows, cls) => rows.length ? `<ul class="sk-diff ${cls}">${rows.slice(0, 8).map(f => `<li>${esc(f.title)}${f.page ? ` <span class="hint">${esc(f.page)}</span>` : ''}</li>`).join('')}${rows.length > 8 ? `<li class="hint">and ${rows.length - 8} more</li>` : ''}</ul>` : '';
  return `<details class="sk-compare"${c.new.length || c.gone.length ? ' open' : ''}><summary>Since the previous run (${esc(when(c.time))}): <strong>${plural(c.new.length, 'new problem')}</strong>, <strong>${c.gone.length} gone</strong>, ${c.same} still there</summary>
    <div class="sk-compare__cols">${c.new.length ? `<div><h3>New</h3>${list(c.new, 'sk-diff--new')}</div>` : ''}${c.gone.length ? `<div><h3>Gone</h3>${list(c.gone, 'sk-diff--gone')}</div>` : ''}</div>
    <a class="btn btn-ghost btn-sm" href="${BASE}/run?id=${esc(c.run)}">Open the previous run</a></details>`;
}

function finished(box, run, data, ctx, reload) {
  box.innerHTML = '';
  const can = data ? data.can : { run: true, fix: false }, site = (data && data.site) || {};
  const fixable = run.findings.filter(f => f.page && f.status === 'open');
  const facts = [run.finished ? `Finished ${esc(ago(run.finished))}` : '', run.cost != null ? `Claude ${esc(money(run.cost))}` : '',
    run.units ? `${esc(run.units)} SE Ranking credits` : '', run.dfsCost ? `DataForSEO ${esc(money(run.dfsCost))}` : '', run.seCalls ? plural(run.seCalls, 'data call') : '', run.by ? `by ${esc(run.by)}` : ''].filter(Boolean);
  const head = h(`<section class="card sk-head"><div class="card__head"><div><h2>${esc(run.title)}</h2>
    <p class="sk-site">${site.name ? `<strong>${esc(site.name)}</strong> ` : ''}${site.domain ? `<a href="https://${esc(site.domain)}" target="_blank" rel="noopener">https://${esc(site.domain)}</a>` : ''}</p>
    <p class="hint">${run.target && run.target !== site.domain ? `About ${esc(run.target)}${facts.length ? ' · ' : ''}` : ''}${facts.join(' · ')}</p></div>${badge(STATUS[run.status] || [run.status, ''])}</div>
    <div class="card__body">${run.error ? `<div class="notice notice-warn">${esc(run.error)}</div>` : ''}${run.summary ? `<p class="sk-summary">${esc(run.summary)}</p>` : ''}
    ${run.status === 'done' ? `<div class="sk-next"><div class="sk-next__go">${fixable.length && can.fix ? `<button class="btn btn-primary" type="button" data-fixall>Fix ${plural(fixable.length, 'problem')}</button>` : ''}
      ${can.run ? `<button class="btn${fixable.length && can.fix ? '' : ' btn-primary'}" type="button" data-act>${run.acted ? 'Look for more fixes' : 'Turn into fixes and drafts'}</button>` : ''}
      ${(run.drafts || []).some(d => ['proposed', 'failed'].includes(d.status)) ? `<a class="btn" href="?id=${esc(run.id)}&tab=actions">Write ${plural(run.drafts.filter(d => ['proposed', 'failed'].includes(d.status)).length, 'draft')}</a>` : ''}</div>
      <p class="hint">${fixable.length ? 'Fix writes exact edits to the draft pages for you to review, apply and publish.' : 'Turn into fixes reads the report and files every change to your pages, every new page worth writing and every task outside the site.'}</p>
      <div class="field sk-repeat"><label for="sk-repeat">Repeat this run</label><select class="input" id="sk-repeat" data-repeat${can.run ? '' : ' disabled'}>${REPEAT.map(([v, l]) => `<option value="${v}"${(run.repeat || {}).every === v ? ' selected' : ''}>${l}</option>`).join('')}</select>
      ${run.repeat && run.repeat.next ? `<span class="hint">Next ${esc(when(run.repeat.next))}${run.repeat.error ? ` · last try did not start: ${esc(run.repeat.error)}` : ''}</span>` : ''}</div></div>` : ''}
    <div class="sk-actions">${run.files.length ? `<a class="btn btn-sm" href="${exportUrl(run.id, 'zip')}" download>Download everything (ZIP)</a>
      <a class="btn btn-sm" href="${exportUrl(run.id, 'pdf', 1)}" target="_blank" rel="noopener">PDF</a><a class="btn btn-sm" href="${exportUrl(run.id, 'html')}" download>HTML</a>
      <a class="btn btn-sm" href="${exportUrl(run.id, 'md')}" download>Markdown</a>` : ''}${run.findings.length ? `<a class="btn btn-sm" href="${exportUrl(run.id, 'csv')}" download>Findings (CSV)</a>` : ''}
      <button class="btn btn-sm" type="button" data-again>Run again</button><button class="btn btn-ghost btn-sm" type="button" data-del>Delete</button></div>
    ${compareHtml(run)}</div></section>`);
  head.querySelector('[data-again]').onclick = () => {
    const s = data && data.skills.find(x => x.id === run.skill);
    if (s) runForm(s, data, run.inputs || {}); else go(BASE);
  };
  head.querySelector('[data-del]').onclick = async () => {
    if (!await confirmBox('Delete this run?', 'The report, files and findings are deleted. Fixes already applied stay.', { ok: 'Delete', danger: true })) return;
    try { await api('seoskills/delete', { method: 'POST', json: { id: run.id } }); go(BASE + '/runs'); } catch (e) { fail(e); }
  };
  const actBtn = head.querySelector('[data-act]');
  if (actBtn) actBtn.onclick = async () => {
    actBtn.disabled = true; actBtn.textContent = 'Claude is reading the report…';
    const r = await (await import('../seoskills/actions.js')).actOn(run);
    if (r) { toast(`Found ${plural(r.findings, 'fix')}, ${plural(r.drafts, 'draft')} and ${plural(r.tasks, 'task')}.`, 'ok'); go(`${BASE}/run?id=${run.id}&tab=${r.findings ? 'findings' : 'actions'}`); }
    else { actBtn.disabled = false; actBtn.textContent = 'Turn into fixes and drafts'; }
  };
  const rep = head.querySelector('[data-repeat]');
  if (rep) rep.onchange = async () => {
    try { const r = await api('seoskills/schedule', { method: 'POST', json: { run: run.id, every: rep.value } }); run.repeat = r.repeat; toast(rep.value === 'off' ? 'It will not repeat.' : `It repeats ${rep.value === 'weekly' ? 'every week' : 'every month'}, with the same inputs. Each run uses credits.`, 'ok'); }
    catch (e) { fail(e); }
  };
  box.append(head);

  const open = run.findings.filter(f => f.status === 'open').length;
  const acts = (run.drafts || []).length + (run.tasks || []).length;
  const tabs = [['report', 'Report'], ['findings', `Findings${run.findings.length ? ` (${open} open)` : ''}`], ...(acts ? [['actions', `Drafts and tasks (${acts})`]] : []), ['files', `Files (${run.files.length})`], ['log', 'Log']];
  const params = new URLSearchParams(location.search);
  const want = params.get('fix') === 'all' ? 'findings' : params.get('tab') || (run.findings.length && !run.mainHtml ? 'findings' : 'report');
  const nav = h(`<div class="tabs sk-tabs" role="tablist">${tabs.map(([k, l]) => `<button class="tab" type="button" role="tab" data-t="${k}">${esc(l)}</button>`).join('')}</div>`);
  const pane = h('<div class="sk-pane"></div>');
  box.append(nav, pane);
  const show = k => {
    nav.querySelectorAll('[data-t]').forEach(b => { b.classList.toggle('on', b.dataset.t === k); b.setAttribute('aria-selected', String(b.dataset.t === k)); });
    const q = new URLSearchParams(location.search); q.set('tab', k); history.replaceState(null, '', location.pathname + '?' + q);
    pane.innerHTML = '';
    if (k === 'report') pane.append(run.mainHtml ? h(`<article class="card"><div class="card__body sk-doc">${run.mainHtml}</div></article>`)
      : h('<div class="card sk-state"><strong>No report</strong><p class="hint">This run saved no report.</p></div>'));
    if (k === 'findings') findingsPane(pane, run, data, ctx, reload);
    if (k === 'actions') import('../seoskills/actions.js').then(m => m.actionsPane(pane, run, ctx, reload));
    if (k === 'files') filesPane(pane, run);
    if (k === 'log') pane.append(h(`<div class="card"><div class="card__body"><pre class="sk-log">${esc((run.log || []).join('\n') || 'Nothing logged.')}</pre></div></div>`));
  };
  nav.querySelectorAll('[data-t]').forEach(b => b.onclick = () => show(b.dataset.t));
  show(tabs.some(t => t[0] === want) ? want : 'report');
  const fixAll = () => { show('findings'); const box = pane.querySelector('[data-plan]'); if (box) autoFix(box, run, fixable.map(f => f.id), ctx, data, reload); };
  const fa = head.querySelector('[data-fixall]');
  if (fa) fa.onclick = fixAll;
  const wantFix = params.get('fix') === 'all' && fixable.length && can.fix, wantAct = params.get('act') === '1' && actBtn;
  if (params.has('fix') || params.has('act')) {                 // from the runs list: once, then the address forgets it
    const q = new URLSearchParams(location.search); q.delete('fix'); q.delete('act'); history.replaceState(null, '', location.pathname + '?' + q);
  }
  if (wantFix) fixAll(); else if (wantAct) actBtn.click();
}

// The run's own HTML is made on the server from Markdown with every tag escaped (features/_markdown.py), so it is safe to insert.

function filesPane(pane, run) {
  if (!run.files.length) { pane.append(h('<div class="card sk-state"><strong>No files</strong></div>')); return; }
  const list = h('<div class="card"><ul class="sk-files"></ul></div>');
  for (const f of run.files) {
    const li = h(`<li><span class="sk-files__name">${esc(f.path)}</span><span class="hint">${esc(size(f.bytes))}</span>
      <button class="btn btn-ghost btn-sm" type="button">View</button><a class="btn btn-ghost btn-sm" href="${fileUrl(run.id, f.n)}" download>Download</a></li>`);
    li.querySelector('button').onclick = async () => {
      try {
        const r = await api(`seoskills/file?run=${encodeURIComponent(run.id)}&n=${f.n}&as=html`);
        modal({ title: f.path, size: 'full', body: r.html ? `<div class="sk-doc">${r.html}</div>` : `<pre class="sk-log sk-log--file">${esc(r.text)}</pre>` });
      } catch (e) { fail(e); }
    };
    list.querySelector('ul').append(li);
  }
  pane.append(list);
}

function findingsPane(pane, run, data, ctx, reload) {
  const can = data ? data.can : { run: true, fix: false };
  if (!run.findings.length) {
    pane.append(h(`<div class="card sk-state"><strong>No findings on your pages yet</strong><p class="hint">This skill reports on data and other sites. Turn into fixes and drafts (above) reads the report and files every change to your pages, every page worth writing and every task outside the site.</p></div>`));
    return;
  }
  const fixable = run.findings.filter(f => f.page && ['open', 'planned'].includes(f.status));
  const top = h(`<section class="card"><div class="card__body sk-fixbar">
    <div><strong>Fix automatically</strong><p class="hint">Claude writes exact edits to the draft pages. You review every change with a before and after, then apply it with a saved version of each page and publish when you are ready. Anything can be undone.</p></div>
    <div class="sk-fixbar__go"><button class="btn btn-sm" type="button" data-all>Select all</button><button class="btn btn-primary" type="button" data-fix disabled>Fix selected</button></div></div>
    <div class="sk-plan" data-plan></div></section>`);
  if (!can.fix) top.querySelector('.sk-fixbar__go').innerHTML = '<p class="hint">You can fix by hand. Automatic fixes need the Fix website issues permission.</p>';
  const filters = h(`<div class="sk-chips" role="group" aria-label="Show">${['open', 'planned', 'fixed', 'ignored', 'all'].map((k, i) =>
    `<button class="btn btn-sm${i === 0 ? ' on' : ''}" type="button" data-f="${k}" aria-pressed="${i === 0}">${k === 'all' ? 'All' : FSTATUS[k][0]} (${k === 'all' ? run.findings.length : run.findings.filter(f => f.status === k).length})</button>`).join('')}</div>`);
  const list = h('<div class="sk-findings"></div>');
  pane.append(top, filters, list);
  const picked = new Set();
  const fixBtn = top.querySelector('[data-fix]');
  const sync = () => { if (fixBtn) { fixBtn.disabled = !picked.size; fixBtn.textContent = picked.size ? `Fix ${plural(picked.size, 'problem')}` : 'Fix selected'; } };
  let filter = 'open';
  const draw = () => {
    list.innerHTML = '';
    const rows = run.findings.filter(f => filter === 'all' || f.status === filter);
    if (!rows.length) list.append(h('<p class="hint sk-empty">Nothing here.</p>'));
    for (const f of rows) list.append(findingRow(f, run, can, picked, sync, top, ctx, reload));
  };
  filters.querySelectorAll('[data-f]').forEach(b => b.onclick = () => {
    filter = b.dataset.f;
    filters.querySelectorAll('[data-f]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); });
    draw();
  });
  const all = top.querySelector('[data-all]');
  if (all) all.onclick = () => { fixable.forEach(f => picked.add(f.id)); draw(); sync(); };
  if (fixBtn) fixBtn.onclick = () => autoFix(top.querySelector('[data-plan]'), run, [...picked], ctx, data, reload);
  draw();
  sync();
  if (run.plans && run.plans.length && run.findings.some(f => f.status === 'planned')) openPlan(top.querySelector('[data-plan]'), run.plans[0], ctx, data, reload);
}

function findingRow(f, run, can, picked, sync, top, ctx, reload) {
  const auto = f.page && ['open', 'planned'].includes(f.status) && can.fix;
  const row = h(`<article class="card sk-finding sk-finding--${esc(f.severity)}"><div class="card__body">
    <div class="sk-finding__head">${auto ? `<label class="check"><input type="checkbox"${picked.has(f.id) ? ' checked' : ''} aria-label="Select ${esc(f.title)}"></label>` : ''}
      <div class="sk-finding__title"><h3>${esc(f.title)}</h3><p class="hint">${f.page ? `<a href="${esc(f.page)}" target="_blank" rel="noopener">${esc(f.page)}</a>` : 'Whole site'} · ${esc(f.category)}</p></div>
      <div class="sk-tags"><span class="badge ${SEV[f.severity] || ''}">${esc(f.severity)}</span>${badge(FSTATUS[f.status] || [f.status, ''])}${f.autofix ? '<span class="badge badge-brand">Auto-fix</span>' : ''}</div></div>
    ${f.problem ? `<p>${esc(f.problem)}</p>` : ''}${f.fix ? `<p><strong>Fix:</strong> ${esc(f.fix)}</p>` : ''}
    ${f.evidence ? `<details><summary>Evidence</summary><pre class="sk-log">${esc(f.evidence)}</pre></details>` : ''}
    <div class="sk-manual" data-manual></div>
    <div class="sk-actions">${auto && f.status === 'open' ? '<button class="btn btn-primary btn-sm" type="button" data-fixone>Fix this</button>' : ''}${can.run ? `<button class="btn btn-sm${!(auto && f.status === 'open') && f.status === 'open' && !f.manual ? ' btn-primary' : ''}" type="button" data-how>${f.page ? 'How to fix by hand' : 'Show me the fix'}</button>` : ''}
      ${f.editor ? `<a class="btn btn-sm" href="${esc(f.editor)}">Open in the editor</a>` : ''}
      ${f.status === 'planned' && f.plan ? '<button class="btn btn-sm" type="button" data-plan>Review the fix</button>' : ''}
      ${f.status === 'open' || f.status === 'planned' ? '<button class="btn btn-ghost btn-sm" type="button" data-s="fixed">Mark fixed</button><button class="btn btn-ghost btn-sm" type="button" data-s="ignored">Ignore</button>'
      : '<button class="btn btn-ghost btn-sm" type="button" data-s="open">Reopen</button>'}</div></div></article>`);
  const tick = row.querySelector('input[type=checkbox]');
  if (tick) tick.onchange = () => { tick.checked ? picked.add(f.id) : picked.delete(f.id); sync(); };
  if (f.manual) manual(row.querySelector('[data-manual]'), f.manual);
  const how = row.querySelector('[data-how]');
  if (how) how.onclick = async () => {
    how.disabled = true; how.textContent = 'Asking Claude…';
    try { manual(row.querySelector('[data-manual]'), await api('seoskills/suggest', { method: 'POST', json: { run: run.id, finding: f.id } })); how.remove(); }
    catch (e) { fail(e); how.disabled = false; how.textContent = f.page ? 'How to fix by hand' : 'Show me the fix'; }
  };
  const one = row.querySelector('[data-fixone]');
  if (one) one.onclick = () => { one.disabled = true; autoFix(top.querySelector('[data-plan]'), run, [f.id], ctx, null, reload); top.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
  const plan = row.querySelector('[data-plan]');
  if (plan) plan.onclick = () => { openPlan(top.querySelector('[data-plan]'), f.plan, ctx, null, reload); top.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
  row.querySelectorAll('[data-s]').forEach(b => b.onclick = async () => {
    try { await api('seoskills/finding', { method: 'POST', json: { run: run.id, finding: f.id, status: b.dataset.s } }); reload(); } catch (e) { fail(e); }
  });
  return row;
}

function manual(box, m) {
  box.innerHTML = '';
  const el = h(`<div class="sk-howto"><p><strong>${esc(m.summary || 'How to fix it')}</strong></p>${(m.steps || []).length ? `<ol>${m.steps.map(s => `<li>${esc(s)}</li>`).join('')}</ol>` : ''}
    ${m.code ? `<div class="sk-code"><pre>${esc(m.code)}</pre><button class="btn btn-sm" type="button">Copy</button></div>` : ''}</div>`);
  const b = el.querySelector('.sk-code button');
  if (b) b.onclick = () => copyText(m.code).then(() => toast('Copied.', 'ok'));
  box.append(el);
}

function healthCtx(ctx, data) {
  return { ...ctx, health: { can: { 'health.fix': data ? data.can.fix : ctx.can('health.fix'), publish: ctx.can('publish') } } };
}

async function autoFix(box, run, ids, ctx, data, reload) {
  const { followJob } = await import('../health/ui.js');
  box.innerHTML = '<div class="sk-progress" role="status" aria-live="polite"><span class="sk-spin" aria-hidden="true"></span><span data-msg>Claude is writing the fixes…</span></div>';
  let r;
  try { r = await api('seoskills/fix', { method: 'POST', json: { run: run.id, findings: ids } }); }
  catch (e) { box.innerHTML = ''; fail(e); return; }
  const j = await followJob(r.job, j => { const m = box.querySelector('[data-msg]'); if (m && j.message) m.textContent = j.message; });
  if (!j || j.state !== 'done') { box.innerHTML = ''; toast((j && j.error) || 'Writing the fixes failed.', 'error'); return; }
  reload();                    // the findings now say "Fix ready", and the plan opens for review
}

async function openPlan(box, planId, ctx, data, reload) {
  try {
    const [{ planReview }, plan] = await Promise.all([import('../health/fixes.js'), api('health/fixes/plan?id=' + encodeURIComponent(planId))]);
    planReview(box, plan, healthCtx(ctx, data), { onApplied: state => { if (state !== 'applied') reload(); else setTimeout(reload, 400); } });
  } catch (e) { box.innerHTML = ''; fail(e); }
}

// ---------------------------------------------------------------- Connections

function connectionsTab(body, data, redraw) {
  const c = data.connections, manage = data.can.manage;
  const row = (name, ok, text, extra = '') => `<div class="sk-conn"><div><strong>${esc(name)}</strong><p class="hint">${text}</p></div><div class="sk-conn__end">${ok ? '<span class="badge badge-ok">Connected</span>' : '<span class="badge">Not connected</span>'}${extra}</div></div>`;
  const se = h(`<section class="card"><div class="card__head"><div><h2>SE Ranking</h2><p class="hint">Keyword, backlink, competitor and AI search data for the skills. Your API key is kept encrypted on the server; it is never shown again or sent to Claude.</p></div>
    ${c.seranking ? '<span class="badge badge-ok">Connected</span>' : '<span class="badge">Not connected</span>'}</div><div class="card__body" data-se></div></section>`);
  const seBody = se.querySelector('[data-se]');
  if (c.seranking) {
    seBody.append(h(`<div><p>Key ending in <code>${esc(c.last4 || '····')}</code>${c.units != null ? ` · <strong>${esc(c.units)}</strong> API credits left` : ''}${c.unitsAt ? ` <span class="hint">(checked ${esc(ago(c.unitsAt))})</span>` : ''}</p>
      ${manage ? '<div class="sk-actions"><button class="btn btn-sm" type="button" data-test>Check the key</button><button class="btn btn-ghost btn-sm" type="button" data-off>Disconnect</button></div>' : ''}</div>`));
    const t = seBody.querySelector('[data-test]');
    if (t) t.onclick = async () => { t.disabled = true; try { const r = await api('seoskills/test', { method: 'POST' }); toast(`Working. ${r.units ?? '?'} credits left.`, 'ok'); redraw(); } catch (e) { fail(e); t.disabled = false; } };
    const off = seBody.querySelector('[data-off]');
    if (off) off.onclick = async () => {
      if (!await confirmBox('Disconnect SE Ranking?', 'Skills that need SE Ranking data stop working until you connect again. Past runs stay.', { ok: 'Disconnect', danger: true })) return;
      try { await api('seoskills/disconnect', { method: 'POST' }); redraw(); } catch (e) { fail(e); }
    };
  } else if (manage) {
    const f = h(`<form class="sk-connect"><div class="field"><label for="sk-key">API key</label><input class="input" id="sk-key" name="key" type="password" autocomplete="off" spellcheck="false" placeholder="Paste the key">
      <p class="hint">In SE Ranking, open API › API keys and copy a Data API key. <a href="https://seranking.com/api.html" target="_blank" rel="noopener">About the SE Ranking API</a></p></div>
      <button class="btn btn-primary" type="submit">Connect</button></form>`);
    f.onsubmit = async e => {
      e.preventDefault();
      const b = f.querySelector('button'); b.disabled = true; b.textContent = 'Checking…';
      try { const r = await api('seoskills/connect', { method: 'POST', json: { key: f.key.value.trim() } }); toast(`Connected. ${r.units ?? '?'} credits.`, 'ok'); redraw(); }
      catch (err) { fail(err); b.disabled = false; b.textContent = 'Connect'; }
    };
    seBody.append(f);
  } else seBody.append(h('<p class="hint">An owner or admin can connect SE Ranking.</p>'));

  const dfs = h(`<section class="card"><div class="card__head"><div><h2>DataForSEO</h2><p class="hint">Pay-as-you-go alternative to SE Ranking: the same keyword, ranking, competitor, backlink, SERP and AI search data, billed per call from a balance you top up (no monthly plan; backlinks need DataForSEO's backlinks subscription). The skills use it when SE Ranking is not connected. Kept encrypted on the server; never shown again or sent to Claude.</p></div>
    ${c.dfsUnreadable ? '<span class="badge badge-warn">Enter again</span>' : c.dataforseo ? '<span class="badge badge-ok">Connected</span>' : '<span class="badge">Not connected</span>'}</div><div class="card__body" data-dfs></div></section>`);
  const dfsBody = dfs.querySelector('[data-dfs]');
  if (c.dataforseo && !c.dfsUnreadable) {
    dfsBody.append(h(`<div><p>API password ending in <code>${esc(c.dfsLast4 || '····')}</code>${c.dfsBalance != null ? ` · <strong>${esc(money(c.dfsBalance))}</strong> balance` : ''}${c.dfsBalanceAt ? ` <span class="hint">(checked ${esc(ago(c.dfsBalanceAt))})</span>` : ''}</p>
      ${manage ? '<div class="sk-actions"><button class="btn btn-sm" type="button" data-test>Check the login</button><button class="btn btn-ghost btn-sm" type="button" data-off>Disconnect</button></div>' : ''}</div>`));
    const t = dfsBody.querySelector('[data-test]');
    if (t) t.onclick = async () => { t.disabled = true; try { const r = await api('seoskills/dataforseo/test', { method: 'POST' }); toast(`Working. ${r.balance != null ? money(r.balance) : '?'} balance.`, 'ok'); redraw(); } catch (e) { fail(e); t.disabled = false; } };
    const off = dfsBody.querySelector('[data-off]');
    if (off) off.onclick = async () => {
      if (!await confirmBox('Disconnect DataForSEO?', c.seranking ? 'The skills keep using SE Ranking. Past runs stay.' : 'Skills that need SEO data stop working until you connect SE Ranking or DataForSEO again. Past runs stay.', { ok: 'Disconnect', danger: true })) return;
      try { await api('seoskills/dataforseo/disconnect', { method: 'POST' }); redraw(); } catch (e) { fail(e); }
    };
  } else if (manage) {
    const f = h(`<form class="sk-connect">${c.dfsUnreadable ? '<div class="notice notice-warn">The saved login was encrypted with an old key and cannot be opened. Paste it again.</div>' : ''}<div class="fields-2"><div class="field"><label for="sk-dfs-login">API login</label><input class="input" id="sk-dfs-login" name="login" autocomplete="off" spellcheck="false" placeholder="you@example.com"></div>
      <div class="field"><label for="sk-dfs-pw">API password</label><input class="input" id="sk-dfs-pw" name="password" type="password" autocomplete="off" spellcheck="false" placeholder="${c.dfsUnreadable ? 'Saved with an old encryption key: paste it again' : 'Paste the API password'}"></div></div>
      <p class="hint">In DataForSEO, open API access (app.dataforseo.com › API access) and copy the API login and API password. The API password is not your account password. <a href="https://dataforseo.com/pricing" target="_blank" rel="noopener">DataForSEO prices</a></p>
      <button class="btn btn-primary" type="submit">Connect</button></form>`);
    f.onsubmit = async e => {
      e.preventDefault();
      const b = f.querySelector('button'); b.disabled = true; b.textContent = 'Checking…';
      try { const r = await api('seoskills/dataforseo/connect', { method: 'POST', json: { login: f.login.value.trim(), password: f.password.value.trim() } }); toast(`Connected. ${r.balance != null ? money(r.balance) : '?'} balance.`, 'ok'); redraw(); }
      catch (err) { fail(err); b.disabled = false; b.textContent = 'Connect'; }
    };
    dfsBody.append(f);
  } else dfsBody.append(h('<p class="hint">An owner or admin can connect DataForSEO.</p>'));

  const others = h(`<section class="card"><div class="card__head"><h2>Other connections</h2></div><div class="card__body">
    ${row('Claude', c.claude, `Runs every skill. The skills install in your Claude workspace when the key is saved. <a href="/admin/settings/advanced">Settings › Advanced</a>`)}
    ${row('Google Search Console', c.google.searchConsole, 'Clicks, impressions and positions for the audits. <a href="/admin/health/connections">Connect in Website health</a>')}
    ${row('PageSpeed', c.google.pagespeed, 'Core Web Vitals for the technical audits. <a href="/admin/health/connections">Connect in Website health</a>')}
    ${row('Bing Webmaster Tools', c.bing, 'Bing queries, pages, crawl and inbound links for the skills, from the same Bing key that submits your pages. <a href="/admin/health/connections">Connect in Website health</a>')}
    ${row('Planable', false, 'Social skills write every post as a draft in posts.csv for you to copy into your scheduler. Nothing is posted.')}</div></section>`);

  const s = data.settings;
  const limits = h(`<section class="card"><div class="card__head"><div><h2>Limits of one run</h2><p class="hint">Keeps a run from spending more than you expect.</p></div></div>
    <form class="card__body sk-limits"><div class="fields-2">
    <div class="field"><label for="sk-calls">Data calls (SE Ranking, DataForSEO)</label><input class="input" id="sk-calls" name="maxCalls" type="number" min="5" max="300" value="${esc(s.maxCalls)}"></div>
    <div class="field"><label for="sk-fetch">Pages fetched</label><input class="input" id="sk-fetch" name="maxFetches" type="number" min="0" max="200" value="${esc(s.maxFetches)}"></div>
    <div class="field"><label for="sk-min">Minutes</label><input class="input" id="sk-min" name="maxMinutes" type="number" min="5" max="60" value="${esc(s.maxMinutes)}"></div>
    <div class="field"><label for="sk-country">Default market</label><input class="input" id="sk-country" name="country" maxlength="2" value="${esc(s.country)}"><p class="hint">Two letters, such as us, gb or in.</p></div></div>
    ${manage ? '<button class="btn btn-primary" type="submit">Save</button>' : ''}</form></section>`);
  const lf = limits.querySelector('form');
  if (!manage) lf.querySelectorAll('input').forEach(i => { i.disabled = true; });
  lf.onsubmit = async e => {
    e.preventDefault();
    const fd = Object.fromEntries(new FormData(lf));
    try { await api('seoskills/settings', { method: 'POST', json: fd }); toast('Saved.', 'ok'); } catch (err) { fail(err); }
  };
  body.append(h(`<div>${readiness({ ...data, connections: { ...c, data: true } })}</div>`), se, dfs, others, limits);
}

export default [{
  id: 'seoskills', label: 'SEO skills', group: 'Grow', order: 6, perm: 'seoskills.run', view,
  icon: '<path d="M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z"/><path d="m21 21-4.3-4.3"/><path d="M8 11.5l2 2 4-4"/>',
}];
