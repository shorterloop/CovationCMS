// SEO skills › Tracking (features/_seo_track.py): organic traffic, keywords and positions, authority, backlinks and referring
// domains of the site and up to three competitors, checked weekly or monthly with SE Ranking data, with trends and movers.
// Every row has its next step: improve a page for a keyword, find a competitor's keywords or links, fix what dropped.
import { api, esc, h, go, toast, fail, ago, when, modal, confirmBox } from '../common.js';

const BASE = '/admin/seoskills';
export const plural = (n, w) => `${n} ${n === 1 ? w : w + 's'}`;
export const num = v => v == null ? '–' : Number(v) >= 10000 ? Math.round(Number(v)).toLocaleString() : Number(v).toLocaleString(undefined, { maximumFractionDigits: 1 });
const TILES = [['traffic', 'Visits from search', 'Estimated, a month'], ['keywords', 'Keywords', 'You rank in the top 100'], ['top3', 'Top 3', 'Keywords in positions 1–3'],
  ['top10', 'Page one', 'Keywords in the top 10'], ['authority', 'Site authority', 'Domain trust or rank, 0–100'], ['refDomains', 'Sites linking to you', 'Referring domains'], ['backlinks', 'Links to you', 'Backlinks']];
export const COUNTRIES = [['us', 'United States'], ['gb', 'United Kingdom'], ['ca', 'Canada'], ['au', 'Australia'], ['in', 'India'], ['ie', 'Ireland'], ['nz', 'New Zealand'], ['de', 'Germany'],
  ['fr', 'France'], ['es', 'Spain'], ['it', 'Italy'], ['nl', 'Netherlands'], ['se', 'Sweden'], ['br', 'Brazil'], ['mx', 'Mexico'], ['ae', 'United Arab Emirates'], ['sg', 'Singapore'], ['za', 'South Africa']];
const cost = t => 3 + 2 * ((t.competitors || []).length) + ' data calls, plus one credit for each keyword returned (up to ' + (100 + (t.keywords || []).length) + ')';
const EVERY = [['weekly', 'Every week'], ['monthly', 'Every month'], ['off', 'Only when I check']];

export function spark(values) {
  const v = values.map(x => (x == null ? null : Number(x)));
  const ok = v.filter(x => x != null);
  if (ok.length < 2) return '';
  const lo = Math.min(...ok), hi = Math.max(...ok), w = 120, ht = 28, step = w / (v.length - 1);   // higher is drawn higher: pass -position for ranks
  const pts = v.map((x, i) => x == null ? null : `${(i * step).toFixed(1)},${(ht - 2 - ((x - lo) / ((hi - lo) || 1)) * (ht - 4)).toFixed(1)}`).filter(Boolean);
  return `<svg class="sk-spark" viewBox="0 0 ${w} ${ht}" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts.join(' ')}" fill="none" stroke="currentColor" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>`;
}

export function delta(now, before, quiet) {
  if (now == null || before == null || Number(now) === Number(before)) return before == null || quiet ? '' : '<span class="sk-delta">no change</span>';
  const d = Number(now) - Number(before), good = d > 0;
  return `<span class="sk-delta ${good ? 'sk-delta--up' : 'sk-delta--down'}">${d > 0 ? '+' : '−'}${num(Math.abs(d))}</span>`;
}

function csv(rows) {
  const q = v => `"${String(v ?? '').replace(/"/g, '""')}"`;
  return ['keyword,position,change,url,volume,difficulty,tracked', ...rows.map(r => [r.keyword, r.position ?? '', r.change ?? '', r.url, r.volume ?? '', r.difficulty ?? '', r.tracked ? 'yes' : ''].map(q).join(','))].join('\n');
}

export async function startSkill(skill, inputs) {
  try { const r = await api('seoskills/run', { method: 'POST', json: { skill, inputs } }); toast('Started. You can leave this page.', 'ok'); go(`${BASE}/run?id=${r.id}`); }
  catch (e) { fail(e); }
}

function setupForm(t, site, onSaved, firstTime) {
  const f = h(`<form class="sk-form" novalidate>
    <div class="fields-2"><div class="field"><label for="tr-d">Website</label><input class="input" id="tr-d" name="domain" value="${esc(t.domain || site || '')}" placeholder="example.com"></div>
    <div class="field"><label for="tr-c">Market</label><select class="input" id="tr-c" name="country">${(COUNTRIES.some(c => c[0] === (t.country || 'us')) ? COUNTRIES : [...COUNTRIES, [t.country, t.country.toUpperCase()]]).map(([v, l]) => `<option value="${esc(v)}"${(t.country || 'us') === v ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select><p class="hint">Where your customers search.</p></div></div>
    <div class="field"><label for="tr-k">Keywords to track <span class="hint">(optional, up to 100)</span></label><textarea class="input" id="tr-k" name="keywords" rows="6" placeholder="One per line">${esc((t.keywords || []).join('\n'))}</textarea>
      <p class="hint">Your top 100 keywords by traffic are tracked anyway. Add the ones you want to see even when you do not rank yet.</p></div>
    <div class="field"><label for="tr-x">Competitors <span class="hint">(optional, up to 3)</span></label><textarea class="input" id="tr-x" name="competitors" rows="3" placeholder="One domain per line">${esc((t.competitors || []).join('\n'))}</textarea></div>
    <div class="field"><label for="tr-e">Check</label><select class="input" id="tr-e" name="every">${EVERY.map(([v, l]) => `<option value="${v}"${(t.every || 'weekly') === v ? ' selected' : ''}>${l}</option>`).join('')}</select>
      <p class="hint" data-cost>Each check uses Claude and SEO data credits (SE Ranking or DataForSEO): about ${cost(t)}.</p></div></form>`);
  const upd = () => { f.querySelector('[data-cost]').textContent = `Each check uses Claude and SEO data credits (SE Ranking or DataForSEO): about ${cost({ competitors: f.competitors.value.split('\n').filter(x => x.trim()).slice(0, 3), keywords: f.keywords.value.split('\n').filter(x => x.trim()).slice(0, 100) })}.`; };
  f.competitors.oninput = upd; f.keywords.oninput = upd;
  const send = async check => {
    const fd = Object.fromEntries(new FormData(f));
    const r = await api('seoskills/tracking', { method: 'POST', json: { ...fd, check } });
    toast(check ? 'Saved. The first check is running.' : 'Saved.', 'ok');
    onSaved(r);
  };
  f.onsubmit = e => { e.preventDefault(); send(firstTime).then(() => m.close(), fail); };
  const m = modal({ title: firstTime ? 'Set up tracking' : 'Edit tracking', body: f, actions: [{ label: 'Cancel' },
    ...(firstTime ? [] : [{ label: 'Save', onClick: () => send(false) }]), { label: 'Save and check now', kind: 'primary', onClick: () => send(true) }] });
}

export async function trackingTab(body, ctx, redraw) {
  let d;
  try { d = await api('seoskills/tracking'); }
  catch (e) { body.innerHTML = `<div class="card sk-state"><strong>Tracking did not load</strong><p class="hint">${esc(e.message)}</p></div>`; return; }
  body.innerHTML = '';
  const t = d.track || {}, L = d.latest, P = d.previous, M = d.movers;
  if (!d.connections.data) {
    body.append(h(`<div class="card sk-state"><strong>Track rankings, traffic and backlinks</strong><p class="hint">Positions for your keywords, organic traffic, authority, backlinks and referring domains, for your site and up to three competitors, checked every week with your own SE Ranking key.</p>
      <a class="btn btn-primary" href="${BASE}/connections">Connect SE Ranking or DataForSEO</a></div>`));
    return;
  }
  if (!t.domain) {
    const st = h(`<div class="card sk-state"><strong>Track rankings, traffic and backlinks</strong><p class="hint">Positions for your keywords, organic traffic, authority, backlinks and referring domains, for your site and up to three competitors. What dropped comes back as fixes for your pages.</p>
      ${d.can.manage ? '<button class="btn btn-primary" type="button">Set up tracking</button>' : '<p class="hint">An owner or admin sets up tracking.</p>'}</div>`);
    const b = st.querySelector('button');
    if (b) b.onclick = () => setupForm(t, d.site, r => r.run ? go(`${BASE}/run?id=${r.run}`) : redraw(), true);
    body.append(st);
    return;
  }

  // ---- head: what is tracked, when, and the buttons
  const head = h(`<section class="card sk-head"><div class="card__head"><div><h2>${esc(t.domain)} <span class="hint">· ${esc((t.country || '').toUpperCase())} market</span></h2>
    <p class="hint">${L ? `Checked ${esc(ago(L.time))}` : 'Not checked yet'}${t.every && t.every !== 'off' ? ` · ${t.every === 'weekly' ? 'every week' : 'every month'}${t.next ? `, next ${esc(when(t.next))}` : ''}` : ' · checked when you ask'}
    ${(t.keywords || []).length ? ` · ${plural(t.keywords.length, 'tracked keyword')}` : ''}${(t.competitors || []).length ? ` · against ${t.competitors.map(esc).join(', ')}` : ''}</p>
    ${t.error ? `<p class="notice notice-warn">The last scheduled check did not start: ${esc(t.error)}</p>` : ''}</div></div>
    <div class="card__body"><div class="sk-actions">
      ${d.running ? `<a class="btn" href="${BASE}/run?id=${esc(d.running)}"><span class="sk-spin" aria-hidden="true"></span> Checking… see progress</a>` : d.can.run ? `<button class="btn${L ? '' : ' btn-primary'}" type="button" data-check>Check now</button>` : ''}
      ${d.can.manage ? '<button class="btn" type="button" data-edit>Edit tracking</button>' : ''}
      ${L ? '<button class="btn" type="button" data-csv>Download keywords (CSV)</button>' : ''}
      ${L ? `<a class="btn btn-ghost" href="${BASE}/run?id=${esc(L.run)}">Open the full report</a>` : ''}</div></div></section>`);
  const chk = head.querySelector('[data-check]');
  if (chk) chk.onclick = async () => {
    if (!await confirmBox('Check now?', `It uses Claude and SEO data credits (SE Ranking or DataForSEO): about ${esc(cost(t))}.`, { ok: 'Check now' })) return;
    chk.disabled = true; try { const r = await api('seoskills/tracking/check', { method: 'POST' }); toast('Checking. You can leave this page.', 'ok'); go(`${BASE}/run?id=${r.run}`); } catch (e) { fail(e); chk.disabled = false; } };
  const ed = head.querySelector('[data-edit]');
  if (ed) ed.onclick = () => setupForm(t, d.site, r => r.run ? go(`${BASE}/run?id=${r.run}`) : redraw(), false);
  body.append(head);
  if (d.running) setTimeout(() => { if (body.isConnected) redraw(); }, 15000);
  if (!L) { body.append(h('<div class="card sk-state"><strong>No check yet</strong><p class="hint">The first check shows your traffic, keywords, positions and links. Later checks show what moved.</p></div>')); return; }

  // ---- headline numbers with trend and change
  const tiles = h(`<section class="sk-tiles" aria-label="Headline numbers">${TILES.map(([k, label, hint]) => `<div class="card sk-tile"><div class="card__body">
    <span class="sk-tile__label">${esc(label)}</span><strong class="sk-tile__value">${num((L.domain || {})[k])}</strong><span class="hint sk-tile__hint">${esc(hint)}</span>
    <span class="sk-tile__foot">${delta((L.domain || {})[k], P && (P.domain || {})[k])}${spark(d.trend.map(x => x[k]))}</span></div></div>`).join('')}
    ${L.gsc && L.gsc.clicks != null ? `<div class="card sk-tile"><div class="card__body"><span class="sk-tile__label">Search Console clicks</span><strong class="sk-tile__value">${num(L.gsc.clicks)}</strong><span class="sk-tile__foot hint">28 days · position ${num(L.gsc.position)}</span></div></div>` : ''}</section>`);

  const run = d.lastRun && d.lastRun.id === L.run ? d.lastRun : null;

  // ---- what needs a look: each alert with its answer
  if ((L.alerts || []).length) {
    const act = a => a.action === 'fix' && run && run.fixable && d.can.fix ? `<a class="btn btn-sm btn-primary" href="${BASE}/run?id=${esc(run.id)}&tab=findings&fix=all">Fix ${plural(run.fixable, 'page')}</a>`
      : a.action === 'opps' && d.opps && d.opps.status === 'done' && d.opps.fixable && d.can.fix ? `<a class="btn btn-sm btn-primary" href="${BASE}/run?id=${esc(d.opps.id)}&tab=findings&fix=all">Fix ${plural(d.opps.fixable, 'problem')}</a>`
      : a.action === 'opps' && d.google && d.can.run ? '<button class="btn btn-sm btn-primary" type="button" data-opps>Find what to fix</button>'
      : a.action === 'links' ? '<a class="btn btn-sm" href="#sk-links">See the links</a>'
      : a.action === 'gap' && d.can.run ? `<button class="btn btn-sm" type="button" data-gapd="${esc(a.domain || '')}">See keywords they won</button>` : '';
    const al = h(`<section class="card sk-alerts" aria-labelledby="sk-al-h"><div class="card__head"><h2 id="sk-al-h">Needs a look</h2></div><ul class="card__body sk-tasks">
      ${L.alerts.map(a => `<li class="sk-task"><span><strong>${esc(a.title)}</strong><span class="hint">${esc(a.detail || '')}</span></span><span class="sk-task__end">${act(a)}</span></li>`).join('')}</ul></section>`);
    al.querySelectorAll('[data-gapd]').forEach(b => b.onclick = () => startSkill('seo-competitor-gap-analysis', { domain: t.domain, competitors: b.dataset.gapd, country: t.country }));
    body.append(al);
  }

  // ---- Search Console opportunities: free, no Claude
  const o = d.opps;
  const opp = h(`<section class="card"><div class="card__body sk-fixbar"><div><strong>Search Console opportunities</strong>
    <p class="hint">${!d.google ? 'Connect Search Console to find searches close to page one, pages seen but not clicked, two pages competing for one search and pages losing clicks. It is free: no AI or SE Ranking credits.'
      : o && o.status === 'done' ? `${plural(o.findings || 0, 'thing')} to improve, found ${esc(ago(o.finished || o.time))}. Free: no AI or SE Ranking credits to find them.`
      : o && o.status === 'running' ? 'Reading Search Console…' : 'Searches close to page one, pages seen but not clicked, two pages competing for one search and pages losing clicks. Free to find.'}</p></div>
    <div class="sk-fixbar__go">${!d.google ? '<a class="btn" href="/admin/health/connections">Connect Search Console</a>'
      : `${o && o.fixable && d.can.fix ? `<a class="btn btn-primary" href="${BASE}/run?id=${esc(o.id)}&tab=findings&fix=all">Fix ${plural(o.fixable, 'problem')}</a>` : ''}${o && o.status === 'done' ? `<a class="btn" href="${BASE}/run?id=${esc(o.id)}">See them</a>` : ''}
         ${d.can.run ? `<button class="btn${o ? '' : ' btn-primary'}" type="button" data-opps>${o ? 'Look again' : 'Find opportunities'}</button>` : ''}`}</div></div></section>`);
  body.append(opp);
  body.querySelectorAll('[data-opps]').forEach(b => b.onclick = () => { b.disabled = true; startSkill('gsc-opportunities', {}).finally(() => { b.disabled = false; }); });

  // ---- what moved, and the fix for what dropped
  if (M && (M.up.length || M.down.length || M.new.length || M.lost.length)) {
    const col = (rows, title, cls) => rows.length ? `<div><h3>${esc(title)} <span class="hint">(${rows.length})</span></h3><ul class="sk-diff ${cls}">${rows.slice(0, 8).map(m =>
      `<li>${esc(m.keyword)} <span class="hint">${m.before ?? 'out'} → ${m.now ?? 'out'}</span></li>`).join('')}</ul></div>` : '';
    const mv = h(`<section class="card sk-moved"><div class="card__head"><div><h2>What moved since ${esc(when(P.time))}</h2>
      <p class="hint">${plural(M.up.length, 'keyword')} up, ${M.down.length} down, ${M.new.length} new, ${M.lost.length} lost.</p></div>
      ${run && run.fixable && d.can.fix ? `<a class="btn btn-primary row-end" href="${BASE}/run?id=${esc(run.id)}&tab=findings&fix=all">Fix ${plural(run.fixable, 'page')} that dropped</a>`
        : run && run.findings ? `<a class="btn row-end" href="${BASE}/run?id=${esc(run.id)}&tab=findings">See the fixes</a>` : ''}</div>
      <div class="card__body sk-compare__cols">${col(M.up, 'Up', 'sk-diff--gone')}${col(M.down, 'Down', 'sk-diff--new')}${col(M.new, 'New', 'sk-diff--gone')}${col(M.lost, 'Lost', 'sk-diff--new')}</div></section>`);
    body.append(mv);
  } else if (run && run.fixable && d.can.fix) {
    body.append(h(`<section class="card"><div class="card__body sk-fixbar"><div><strong>${plural(run.fixable, 'page')} can rank better</strong><p class="hint">The check found on-page fixes for pages that rank weakly for your keywords.</p></div>
      <a class="btn btn-primary" href="${BASE}/run?id=${esc(run.id)}&tab=findings&fix=all">Fix ${plural(run.fixable, 'page')}</a></div></section>`));
  }

  body.append(tiles);

  // ---- keywords
  const before = {};
  const pm = M ? [...M.up, ...M.down, ...M.new, ...M.lost] : [];
  for (const m of pm) before[m.keyword.toLowerCase()] = m.before;
  const rows = Object.values(L.keywords || {}).map(k => ({ ...k, change: k.keyword.toLowerCase() in before && before[k.keyword.toLowerCase()] != null && k.position != null ? before[k.keyword.toLowerCase()] - k.position : null }))
    .sort((a, b) => (b.tracked - a.tracked) || ((a.position ?? 999) - (b.position ?? 999)));
  const own = u => { try { const x = new URL(u, location.origin); return x.pathname; } catch (e) { return u; } };
  const kw = h(`<section class="card"><div class="card__head"><div><h2>Keywords</h2><p class="hint">${plural(rows.length, 'keyword')}. Improve a page for its keyword: Claude reviews the page against what ranks and writes the fixes.</p></div></div>
    <div class="card__body"><div class="sk-chips" role="group" aria-label="Show">${[['all', 'All'], ['tracked', 'Tracked'], ['top10', 'Top 10'], ['up', 'Up'], ['down', 'Down'], ['out', 'Not ranking']].map(([k, l], i) =>
      `<button class="btn btn-sm${i ? '' : ' on'}" type="button" data-k="${k}" aria-pressed="${!i}">${l}</button>`).join('')}</div></div>
    <div class="sk-runs"><table class="sk-table sk-table--kw"><thead><tr><th>Keyword</th><th>Position</th><th>Change</th><th>Your page</th><th>Searches a month</th><th>Difficulty (0–100)</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody></tbody></table></div></section>`);
  const tb = kw.querySelector('tbody');
  let filter = 'all';
  const draw = () => {
    tb.innerHTML = '';
    const shown = rows.filter(r => filter === 'all' || (filter === 'tracked' && r.tracked) || (filter === 'top10' && r.position != null && r.position <= 10)
      || (filter === 'up' && r.change > 0) || (filter === 'down' && r.change < 0) || (filter === 'out' && r.position == null)).slice(0, 300);
    if (!shown.length) tb.append(h('<tr><td colspan="7" class="hint">Nothing here.</td></tr>'));
    for (const r of shown) {
      const tr = h(`<tr><td>${esc(r.keyword)}${r.tracked ? ' <span class="badge">Tracked</span>' : ''}</td><td class="sk-num" data-l="Position">${r.position ?? '<span class="hint">not in top 100</span>'}</td>
        <td class="sk-num" data-l="Change">${r.change ? `<span class="sk-delta ${r.change > 0 ? 'sk-delta--up' : 'sk-delta--down'}">${r.change > 0 ? '▲' : '▼'} ${Math.abs(r.change)}</span>` : ''}</td>
        <td class="sk-target" data-l="Your page">${r.url ? (own(r.url) === '/' ? 'Home page' : esc(own(r.url))) : '<span class="hint">No page yet</span>'}</td><td class="sk-num" data-l="Searches a month">${num(r.volume)}</td><td class="sk-num" data-l="Difficulty">${num(r.difficulty)}</td>
        <td class="sk-row-actions">${d.can.run ? (r.url ? '<button class="btn btn-sm" type="button" data-imp>Improve the page</button>' : '<button class="btn btn-sm" type="button" data-brief>Plan a new page</button>') : ''}</td></tr>`);
      const imp = tr.querySelector('[data-imp]'), br = tr.querySelector('[data-brief]');
      if (imp) imp.onclick = () => { imp.disabled = true; startSkill('seo-page', { url: r.url, keywords: r.keyword, country: t.country }).finally(() => { imp.disabled = false; }); };
      if (br) br.onclick = () => { br.disabled = true; startSkill('seo-content-brief', { keywords: r.keyword, domain: t.domain, country: t.country }).finally(() => { br.disabled = false; }); };
      tb.append(tr);
    }
  };
  kw.querySelectorAll('[data-k]').forEach(b => b.onclick = () => {
    filter = b.dataset.k;
    kw.querySelectorAll('[data-k]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); });
    draw();
  });
  draw();
  body.append(kw);
  const dl = head.querySelector('[data-csv]');
  if (dl) dl.onclick = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv(rows)], { type: 'text/csv' }));
    a.download = `keywords-${t.domain}-${(L.time || '').slice(0, 10)}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  };

  // ---- links gained and lost
  const lk = L.links || {};
  if ((lk.newDomains || []).length || (lk.lostDomains || []).length) {
    const li = rows => rows.length ? `<ul class="sk-diff">${rows.slice(0, 10).map(x => `<li>${esc(x.domain)}${x.authority != null ? ` <span class="hint">authority ${num(x.authority)}</span>` : ''}</li>`).join('')}</ul>` : '<p class="hint">None.</p>';
    body.append(h(`<section class="card" id="sk-links"><div class="card__head"><div><h2>Sites linking to you</h2><p class="hint">Recent changes. Each lost link with some authority is a task in the check's report: ask for it back.</p></div>
      ${run && run.tasks ? `<a class="btn btn-sm row-end" href="${BASE}/run?id=${esc(run.id)}&tab=actions">${plural(run.tasks, 'link')} to win back</a>` : ''}</div>
      <div class="card__body sk-compare__cols"><div><h3>New (${(lk.newDomains || []).length})</h3>${li(lk.newDomains || [])}</div><div><h3>Lost (${(lk.lostDomains || []).length})</h3>${li(lk.lostDomains || [])}</div></div></section>`));
  }

  // ---- competitors
  if ((L.competitors || []).length) {
    const cols = [['traffic', 'Visits from search'], ['keywords', 'Keywords'], ['top10', 'Page one'], ['authority', 'Site authority'], ['refDomains', 'Sites linking']];
    const pc = Object.fromEntries(((P && P.competitors) || []).map(c => [c.domain, c]));
    const cp = h(`<section class="card"><div class="card__head"><div><h2>Competitors</h2><p class="hint">Where they win: find the keywords and links they have and you do not.</p></div></div>
      <div class="sk-runs"><table class="sk-table sk-table--kw"><thead><tr><th>Website</th>${cols.map(([, l]) => `<th>${l}</th>`).join('')}<th><span class="sr-only">Actions</span></th></tr></thead><tbody>
      <tr class="sk-you"><td><strong>${esc(t.domain)}</strong> <span class="hint">you</span></td>${cols.map(([k, l]) => `<td class="sk-num" data-l="${l}">${num((L.domain || {})[k])}</td>`).join('')}<td></td></tr></tbody></table></div></section>`);
    for (const c of L.competitors) {
      const tr = h(`<tr><td>${esc(c.domain)}</td>${cols.map(([k, l]) => `<td class="sk-num" data-l="${l}">${num(c[k])} ${delta(c[k], (pc[c.domain] || {})[k], true)}</td>`).join('')}
        <td class="sk-row-actions">${d.can.run ? '<button class="btn btn-sm" type="button" data-gap>See keywords they win</button><button class="btn btn-sm" type="button" data-links>See links they have</button>' : ''}</td></tr>`);
      const g = tr.querySelector('[data-gap]'), l = tr.querySelector('[data-links]');
      if (g) g.onclick = () => startSkill('seo-competitor-gap-analysis', { domain: t.domain, competitors: c.domain, country: t.country });
      if (l) l.onclick = () => startSkill('seo-backlink-gap', { domain: t.domain, competitors: c.domain });
      cp.querySelector('tbody').append(tr);
    }
    body.append(cp);
  }
}
