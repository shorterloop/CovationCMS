// SEO skills › Keywords (features/_seo_explore.py): a keyword explorer. One seed keyword gives related and similar keywords,
// questions and long-tail ideas with volume, difficulty, cost per click, intent and trend, and the top 10 for the seed.
// Filter, sort and choose ideas, then track them, plan pages for them, or file them as blog drafts Claude writes.
import { api, esc, h, go, where, toast, fail, ago } from '../common.js';
import { spark, num, plural, startSkill, COUNTRIES } from './tracking.js';

const BASE = '/admin/seoskills';
const KINDS = [['all', 'All'], ['question', 'Questions'], ['longtail', 'Long tail'], ['similar', 'Similar'], ['related', 'Related']];
const INTENT = { informational: 'Learn', commercial: 'Compare', transactional: 'Buy', navigational: 'Find a site', local: 'Local' };
const STOP = new Set('a an the and or for of to in on at by with from is are be how what why when where which who best vs your you my i it can do does near'.split(' '));
const cpc = v => v == null ? '–' : '$' + Number(v).toFixed(2);
const COLS = [['keyword', 'Keyword'], ['volume', 'Searches a month'], ['difficulty', 'Difficulty'], ['cpc', 'Cost per click'], ['intent', 'Intent']];

async function search(f) {
  const seed = f.seed.value.trim();
  if (!seed) { f.seed.focus(); return; }
  const r = await api('seoskills/run', { method: 'POST', json: { skill: 'keyword-explorer', inputs: { keywords: seed, country: f.country.value } } });
  go(`${BASE}/keywords?id=${r.id}`);
}

export async function exploreTab(body, ctx, redraw) {
  let d;
  try { d = await api('seoskills/explore'); }
  catch (e) { body.innerHTML = `<div class="card sk-state"><strong>Keywords did not load</strong><p class="hint">${esc(e.message)}</p></div>`; return; }
  body.innerHTML = '';
  if (!d.connections.data) {
    body.append(h(`<div class="card sk-state"><strong>Find keywords worth a page</strong><p class="hint">Type a topic and get hundreds of keyword ideas with search volume, difficulty, cost per click and intent.</p>
      <a class="btn btn-primary" href="${BASE}/connections">Connect SE Ranking or DataForSEO</a></div>`));
    return;
  }
  const id = where().params.get('id') || (d.runs.find(r => r.status === 'done') || d.runs[0] || {}).id || '';
  const form = h(`<section class="card"><form class="card__body sk-explore-form" novalidate>
    <div class="field"><label for="kx-s">Keyword or topic</label><input class="input" id="kx-s" name="seed" placeholder="desk booking" autocomplete="off"></div>
    <div class="field"><label for="kx-c">Market</label><select class="input" id="kx-c" name="country">${COUNTRIES.map(([v, l]) => `<option value="${v}"${(d.country || 'us') === v ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select></div>
    <button class="btn btn-primary" type="submit"${d.can.run ? '' : ' disabled'}>Find keywords</button>
    <p class="hint sk-explore-form__cost">Uses Claude and SEO data credits (SE Ranking or DataForSEO): about 5 data calls, plus one credit for each keyword returned (up to 400).</p></form>
    ${d.runs.length ? `<div class="card__body sk-chips sk-recent" aria-label="Earlier searches"><span class="hint">Earlier:</span>${d.runs.slice(0, 12).map(r =>
      `<a class="btn btn-sm${r.id === id ? ' on' : ''}" href="${BASE}/keywords?id=${esc(r.id)}"${r.id === id ? ' aria-current="true"' : ''}>${esc(r.target || r.title)}${r.status === 'running' ? ' …' : r.status === 'failed' ? ' (failed)' : ''}</a>`).join('')}</div>` : ''}</section>`);
  const f = form.querySelector('form');
  f.onsubmit = e => { e.preventDefault(); const b = f.querySelector('[type=submit]'); b.disabled = true; search(f).catch(fail).finally(() => { b.disabled = false; }); };
  body.append(form);
  if (!id) { body.append(h('<div class="card sk-state"><strong>No searches yet</strong><p class="hint">Start with a topic your customers search for. Each search is kept here.</p></div>')); return; }

  let run;
  try { run = await api(`seoskills/run?id=${encodeURIComponent(id)}`); }
  catch (e) { body.append(h(`<div class="card sk-state"><strong>That search did not load</strong><p class="hint">${esc(e.message)}</p></div>`)); return; }
  if (run.status === 'running') {
    body.append(h(`<div class="card sk-state"><strong><span class="sk-spin" aria-hidden="true"></span> Finding keywords for “${esc(run.target)}”</strong><p class="hint" role="status">${esc((run.progress || {}).message || run.stage || 'Starting')}. This takes a minute or two.</p>
      <a class="btn" href="${BASE}/run?id=${esc(run.id)}">See progress</a></div>`));
    setTimeout(() => { if (body.isConnected) redraw(); }, 5000);
    return;
  }
  if (!run.explore) {
    body.append(h(`<div class="card sk-state"><strong>No keywords for “${esc(run.target)}”</strong><p class="hint">${esc(run.error || 'The search finished without keyword data.')}</p><a class="btn" href="${BASE}/run?id=${esc(run.id)}">Open the run</a></div>`));
    return;
  }
  const X = run.explore, seed = X.seed || {};
  if (run.inputs.country && [...f.country.options].some(o => o.value === run.inputs.country)) f.country.value = run.inputs.country;

  // ---- the seed: numbers and the top 10
  body.append(h(`<section class="card"><div class="card__head"><div><h2>${esc(seed.keyword)} <span class="hint">· ${esc((run.inputs.country || '').toUpperCase())} · searched ${esc(ago(run.finished || run.time))}</span></h2></div>
      <a class="btn btn-ghost row-end" href="${BASE}/run?id=${esc(run.id)}">Open the report</a></div>
    <div class="card__body sk-seed"><div class="sk-tiles sk-tiles--flat">
      <div class="sk-tile"><span class="sk-tile__label">Searches a month</span><strong class="sk-tile__value">${num(seed.volume)}</strong><span class="sk-tile__foot">${spark(seed.trend || [])}</span></div>
      <div class="sk-tile"><span class="sk-tile__label">Difficulty</span><strong class="sk-tile__value">${num(seed.difficulty)}</strong><span class="hint sk-tile__hint">0–100: how hard the top 10 is to enter</span></div>
      <div class="sk-tile"><span class="sk-tile__label">Cost per click</span><strong class="sk-tile__value">${cpc(seed.cpc)}</strong><span class="hint sk-tile__hint">What advertisers pay</span></div>
      <div class="sk-tile"><span class="sk-tile__label">Intent</span><strong class="sk-tile__value sk-tile__value--word">${esc(INTENT[seed.intent] || '–')}</strong><span class="hint sk-tile__hint">${esc(seed.intent || '')}</span></div></div>
      ${(X.serp || []).length ? `<div><h3>Top 10 now</h3><ol class="sk-serp">${X.serp.map(s => { let host = ''; try { host = new URL(s.url).hostname.replace(/^www\./, ''); } catch (e) { host = s.url; }
        return `<li><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer nofollow">${esc(s.title || host)}</a> <span class="hint">${esc(host)}</span></li>`; }).join('')}</ol></div>` : ''}</div></section>`));

  // ---- the ideas
  const all = X.keywords || [];
  const words = {};
  const seedWords = new Set(String(seed.keyword || '').toLowerCase().split(/\s+/));
  for (const k of all) for (const w of new Set(k.keyword.toLowerCase().split(/[^\p{L}\p{N}]+/u))) if (w.length > 2 && !STOP.has(w) && !seedWords.has(w)) words[w] = (words[w] || 0) + 1;
  const groups = Object.entries(words).filter(([, n]) => n >= 3).sort((a, b) => b[1] - a[1]).slice(0, 14);
  const st = { kind: 'all', word: '', min: '', max: '', intent: '', sort: 'volume', dir: -1, chosen: new Set() };
  const card = h(`<section class="card"><div class="card__head"><div><h2>Keyword ideas</h2><p class="hint" data-count></p></div></div>
    <div class="card__body sk-filters">
      <div class="sk-chips" role="group" aria-label="Kind">${KINDS.map(([k, l], i) => `<button class="btn btn-sm${i ? '' : ' on'}" type="button" data-kind="${k}" aria-pressed="${!i}">${l} <span class="hint">${k === 'all' ? all.length : all.filter(x => x.kind === k).length}</span></button>`).join('')}</div>
      <div class="sk-filter-row">
        <div class="field"><label for="kx-min">Searches at least</label><input class="input" id="kx-min" type="number" min="0" inputmode="numeric" placeholder="0"></div>
        <div class="field"><label for="kx-max">Difficulty at most</label><input class="input" id="kx-max" type="number" min="0" max="100" inputmode="numeric" placeholder="100"></div>
        <div class="field"><label for="kx-i">Intent</label><select class="input" id="kx-i"><option value="">Any</option>${Object.entries(INTENT).map(([k, l]) => `<option value="${k}">${l} (${k})</option>`).join('')}</select></div></div>
      ${groups.length ? `<div class="sk-chips" role="group" aria-label="Topics"><span class="hint">Topics:</span>${groups.map(([w, n]) => `<button class="btn btn-sm" type="button" data-word="${esc(w)}" aria-pressed="false">${esc(w)} <span class="hint">${n}</span></button>`).join('')}</div>` : ''}</div>
    <div class="sk-runs"><table class="sk-table sk-table--kw sk-table--kx"><thead><tr><th><span class="sr-only">Choose</span></th>${COLS.map(([k, l]) => `<th><button class="sk-sort" type="button" data-sort="${k}">${l}</button></th>`).join('')}<th>Trend</th></tr></thead><tbody></tbody></table></div>
    <div class="sk-selbar" hidden><strong data-sel></strong>
      ${d.can.manage ? '<button class="btn btn-sm" type="button" data-track>Track them</button>' : ''}
      ${d.can.run ? '<button class="btn btn-sm" type="button" data-brief>Plan a page for them</button><button class="btn btn-sm btn-primary" type="button" data-drafts>Write them as blog drafts</button>' : ''}
      <button class="btn btn-sm btn-ghost" type="button" data-clear>Clear</button></div>
    <div class="card__body"><button class="btn btn-sm" type="button" data-csv>Download (CSV)</button></div></section>`);
  const tb = card.querySelector('tbody'), bar = card.querySelector('.sk-selbar');
  const shown = () => all.filter(k => (st.kind === 'all' || k.kind === st.kind) && (!st.word || k.keyword.toLowerCase().includes(st.word))
    && (st.min === '' || (k.volume ?? 0) >= Number(st.min)) && (st.max === '' || (k.difficulty ?? 0) <= Number(st.max)) && (!st.intent || k.intent === st.intent))
    .sort((a, b) => { const x = a[st.sort], y = b[st.sort]; if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return (x > y ? 1 : x < y ? -1 : 0) * st.dir; });
  const sel = () => {
    bar.hidden = !st.chosen.size;
    card.querySelector('[data-sel]').textContent = `${plural(st.chosen.size, 'keyword')} chosen`;
  };
  const fill = () => {
    const rows = shown();
    card.querySelector('[data-count]').textContent = `${plural(rows.length, 'idea')}${rows.length !== all.length ? ` of ${all.length}` : ''}. Choose ideas to track them, plan a page or write posts.`;
    card.querySelectorAll('[data-sort]').forEach(b => b.closest('th').setAttribute('aria-sort', b.dataset.sort === st.sort ? (st.dir > 0 ? 'ascending' : 'descending') : 'none'));
    tb.innerHTML = '';
    if (!rows.length) tb.append(h('<tr><td colspan="7" class="hint">No ideas match. Loosen the filters.</td></tr>'));
    for (const k of rows.slice(0, 400)) {
      const tr = h(`<tr><td class="sk-pick"><input type="checkbox" aria-label="Choose ${esc(k.keyword)}"${st.chosen.has(k.keyword) ? ' checked' : ''}></td><td>${esc(k.keyword)}${k.kind === 'question' ? ' <span class="badge">Question</span>' : ''}</td>
        <td class="sk-num" data-l="Searches a month">${num(k.volume)}</td><td class="sk-num" data-l="Difficulty">${num(k.difficulty)}</td><td class="sk-num" data-l="Cost per click">${cpc(k.cpc)}</td>
        <td data-l="Intent">${esc(INTENT[k.intent] || '–')}</td><td data-l="Trend">${spark(k.trend || []) || '<span class="hint">–</span>'}</td></tr>`);
      tr.querySelector('input').onchange = e => { e.target.checked ? st.chosen.add(k.keyword) : st.chosen.delete(k.keyword); sel(); };
      tb.append(tr);
    }
  };
  card.querySelectorAll('[data-kind]').forEach(b => b.onclick = () => {
    st.kind = b.dataset.kind;
    card.querySelectorAll('[data-kind]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); });
    fill();
  });
  card.querySelectorAll('[data-word]').forEach(b => b.onclick = () => {
    st.word = st.word === b.dataset.word ? '' : b.dataset.word;
    card.querySelectorAll('[data-word]').forEach(x => { const on = x.dataset.word === st.word; x.classList.toggle('on', on); x.setAttribute('aria-pressed', String(on)); });
    fill();
  });
  card.querySelectorAll('[data-sort]').forEach(b => b.onclick = () => { st.dir = st.sort === b.dataset.sort ? -st.dir : (b.dataset.sort === 'keyword' ? 1 : -1); st.sort = b.dataset.sort; fill(); });
  card.querySelector('#kx-min').oninput = e => { st.min = e.target.value; fill(); };
  card.querySelector('#kx-max').oninput = e => { st.max = e.target.value; fill(); };
  card.querySelector('#kx-i').onchange = e => { st.intent = e.target.value; fill(); };
  card.querySelector('[data-clear]').onclick = () => { st.chosen.clear(); sel(); fill(); };
  const tk = card.querySelector('[data-track]');
  if (tk) tk.onclick = async () => {
    tk.disabled = true;
    try { const r = await api('seoskills/tracking/keywords', { method: 'POST', json: { add: [...st.chosen] } }); toast(`${plural(r.added, 'keyword')} added to tracking${r.skipped ? `, ${r.skipped} already there` : ''}.`, 'ok'); }
    catch (e) { fail(e); } finally { tk.disabled = false; }
  };
  const br = card.querySelector('[data-brief]');
  if (br) br.onclick = () => { br.disabled = true; startSkill('seo-content-brief', { keywords: [...st.chosen].slice(0, 10).join('\n'), country: run.inputs.country }).finally(() => { br.disabled = false; }); };
  const dr = card.querySelector('[data-drafts]');
  if (dr) dr.onclick = async () => {
    dr.disabled = true;
    try { const r = await api('seoskills/explore/drafts', { method: 'POST', json: { run: run.id, keywords: [...st.chosen].slice(0, 20) } }); toast(`${plural(r.drafts.length, 'draft')} ready to write.`, 'ok'); go(`${BASE}/run?id=${run.id}&tab=actions`); }
    catch (e) { fail(e); dr.disabled = false; }
  };
  card.querySelector('[data-csv]').onclick = () => {
    const q = v => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const lines = ['keyword,kind,volume,difficulty,cpc,intent', ...shown().map(k => [k.keyword, k.kind, k.volume ?? '', k.difficulty ?? '', k.cpc ?? '', k.intent].map(q).join(','))];
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' }));
    a.download = `keywords-${String(seed.keyword || 'ideas').replace(/[^a-z0-9]+/gi, '-').toLowerCase()}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  };
  fill();
  body.append(card);
}
