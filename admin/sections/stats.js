// Analytics: the published site's own visitor statistics (features/stats.py), counted without cookies.
// Screens: /admin/analytics (the figures), /admin/analytics/tools (Google Analytics, Clarity… drawn by sections/forms.js),
// /admin/analytics/settings. The address keeps the view: ?range=30d&env=production&cmp=0&page=/about&country=DE
// The chart is drawn here as SVG (no library): one tab stop, arrow keys move between points, a table shows the same numbers.
import { api, esc, h, toast, fail, confirmBox, where, go } from '../common.js';

const RANGES = [['today', 'Today'], ['yesterday', 'Yesterday'], ['7d', 'Last 7 days'], ['30d', 'Last 30 days'], ['90d', 'Last 90 days'], ['12m', 'Last 12 months'], ['custom', 'Custom dates']];
const FILTERS = ['page', 'channel', 'source', 'ref', 'utm_source', 'utm_medium', 'utm_campaign', 'country', 'device', 'browser', 'os', 'screen', 'lang', 'event', 'outbound', 'download', 'form'];
const FILTER_NAME = { page: 'Page', channel: 'Channel', source: 'Source', ref: 'Referrer', utm_source: 'Campaign source', utm_medium: 'Campaign medium', utm_campaign: 'Campaign', country: 'Country', device: 'Device', browser: 'Browser', os: 'System', screen: 'Screen size', lang: 'Language', event: 'Did event', outbound: 'Clicked link', download: 'Downloaded', form: 'Sent form' };
const AS_FILTER = { entry: 'page', exit: 'page', notfound: 'page' };
const CARDS = [
  { title: 'Pages', tabs: [['page', 'Top pages'], ['entry', 'Entry pages'], ['exit', 'Exit pages']] },
  { title: 'Sources', tabs: [['channel', 'Channels'], ['source', 'Sources'], ['ref', 'Referrers']] },
  { title: 'Campaigns', tabs: [['utm_campaign', 'Campaigns'], ['utm_source', 'Sources'], ['utm_medium', 'Mediums']], hint: 'From utm_campaign, utm_source and utm_medium in the links people followed.' },
  { title: 'Locations', tabs: [['country', 'Countries'], ['lang', 'Languages']] },
  { title: 'Devices', tabs: [['device', 'Devices'], ['browser', 'Browsers'], ['os', 'Systems'], ['screen', 'Screen sizes']] },
  { title: 'Events', tabs: [['event', 'Custom events'], ['outbound', 'Outbound links'], ['download', 'Downloads'], ['form', 'Forms sent']], hint: 'Custom events are clicks on anything with data-cms-event="name".' },
  { title: 'Pages not found', tabs: [['notfound', 'Addresses']], foot: '<a class="btn btn-sm" href="/admin/health/urls">Add a redirect</a>' },
];
// What each table shows besides the name: [heading, value(row, total)]
const share = (r, t) => t ? Math.round(r.visitors / t * 100) + '%' : '';
const COLS = {
  page: [['Visitors', r => num(r.visitors)], ['Views', r => num(r.n)]],
  entry: [['Visits', r => num(r.visits)], ['Bounce', r => pct(r.bounceRate)]],
  exit: [['Exits', r => num(r.n)]],
  notfound: [['Views', r => num(r.n)], ['Visitors', r => num(r.visitors)]],
  event: [['Visitors', r => num(r.visitors)], ['Count', r => num(r.n)]],
};
['outbound', 'download', 'form'].forEach(k => { COLS[k] = COLS.event; });
const VISIT_COLS = [['Visitors', r => num(r.visitors)], ['Share', share]];
const VITALS = ['lcp', 'inp', 'cls', 'fcp', 'ttfb'];
const RATING = { good: ['Good', 'badge-ok'], 'needs-improvement': ['Needs improvement', 'badge-warn'], poor: ['Poor', 'badge-danger'] };

const nf = new Intl.NumberFormat('en');
const num = n => n === null || n === undefined ? '–' : nf.format(n);
const pct = x => x === null || x === undefined ? '–' : `${Math.round(x * 1000) / 10}%`;
const secs = s => { if (s === null || s === undefined) return '–'; s = Math.round(s); return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`; };
const ms = (m, v) => v === null || v === undefined ? '–' : m === 'cls' ? String(v) : v >= 1000 ? `${(v / 1000).toFixed(2)} s` : `${v} ms`;
let langNames, regionNames;
try { langNames = new Intl.DisplayNames(['en'], { type: 'language' }); regionNames = new Intl.DisplayNames(['en'], { type: 'region' }); } catch { langNames = regionNames = null; }
const rowLabel = (dim, r) => {
  if (dim === 'lang' && r.v && langNames) { try { return langNames.of(r.v); } catch { /* keep the code */ } }
  if (dim === 'country' && r.v && regionNames) { try { return regionNames.of(r.v); } catch { /* keep the server's name */ } }
  return r.label;
};

// ---- the view in the address
function state() {
  const p = where().params;
  const s = { range: RANGES.some(r => r[0] === p.get('range')) ? p.get('range') : '30d', from: p.get('from') || '', to: p.get('to') || '', env: p.get('env') || '', cmp: p.get('cmp') !== '0', filters: {} };
  if (s.from && s.to && !p.get('range')) s.range = 'custom';
  for (const k of FILTERS) if (p.get(k)) s.filters[k] = p.get(k);
  return s;
}
function query(s, extra = {}) {
  const q = new URLSearchParams();
  if (s.range === 'custom') { q.set('from', s.from); q.set('to', s.to); } else q.set('range', s.range);
  if (s.env) q.set('env', s.env);
  for (const [k, v] of Object.entries(s.filters)) q.set(k, v);
  for (const [k, v] of Object.entries(extra)) q.set(k, v);
  return q.toString();
}
function address(s) {
  const q = new URLSearchParams();
  if (s.range === 'custom') { q.set('from', s.from); q.set('to', s.to); q.set('range', 'custom'); } else if (s.range !== '30d') q.set('range', s.range);
  if (s.env) q.set('env', s.env);
  if (!s.cmp) q.set('cmp', '0');
  for (const [k, v] of Object.entries(s.filters)) q.set(k, v);
  const t = q.toString();
  return '/admin/analytics' + (t ? '?' + t : '');
}

// ================================================================ the screen

async function view(main, ctx) {
  const sub = where().rest[0] || '';
  const tabs = [['', 'Overview'], ...(ctx.can('analytics.manage') ? [['tools', 'Tracking tools']] : []), ...(ctx.can('settings.manage') ? [['settings', 'Settings']] : [])];
  const on = tabs.find(t => t[0] === sub) || tabs[0];
  ctx.header(main, 'Analytics', 'Visitors to your published site, counted without cookies.');
  main.append(h(`<nav class="tabs st-tabs" aria-label="Analytics">${tabs.map(([id, label]) =>
    `<a class="tab${id === on[0] ? ' on' : ''}" href="/admin/analytics${id ? '/' + id : ''}"${id === on[0] ? ' aria-current="page"' : ''}>${esc(label)}</a>`).join('')}</nav>`));
  const body = h('<div class="st"></div>');
  main.append(body);
  if (on[0] === 'tools') return toolsTab(body, ctx);
  if (on[0] === 'settings') return settingsTab(body, ctx);
  return dashboard(body, ctx);
}

// The outside tools (Google Analytics, Clarity…) as they were, under this screen.
async function toolsTab(body, ctx) {
  const tools = await import('./forms.js').then(m => (m.default || []).find(x => x.id === 'analytics'), () => null);
  if (!tools) { body.append(h('<div class="card empty">Tracking tools did not load.</div>')); return; }
  const header = (el, title, lede, actions = '') => el.append(h(`<div class="st-subhead"><p class="hint">${lede}</p><div class="head__actions">${actions}</div></div>`));
  await tools.view(body, { ...ctx, header });
}

async function dashboard(body, ctx) {
  const s = state();
  const bar = h(`<div class="st-bar" role="group" aria-label="What to show">
    <label class="st-field"><span class="st-sr">Period</span><select class="input" data-range>${RANGES.map(([k, l]) => `<option value="${k}"${k === s.range ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select></label>
    <span class="st-dates"${s.range === 'custom' ? '' : ' hidden'}><label class="st-field"><span class="st-sr">From</span><input class="input" type="date" data-from value="${esc(s.from)}"></label>
      <span aria-hidden="true">–</span><label class="st-field"><span class="st-sr">To</span><input class="input" type="date" data-to value="${esc(s.to)}"></label>
      <button class="btn btn-sm" type="button" data-apply>Show</button></span>
    <label class="st-field" data-envwrap hidden><span class="st-sr">Environment</span><select class="input" data-env></select></label>
    <label class="check st-cmp"><input type="checkbox" data-cmp${s.cmp ? ' checked' : ''}> Compare with the period before</label>
    <button class="btn btn-sm btn-ghost row-end" type="button" data-refresh>Refresh</button>
  </div>`);
  const chips = h('<div class="st-chips" aria-label="Filters"></div>');
  const out = h('<div class="st-out" aria-busy="true"><div class="empty">Loading…</div></div>');
  body.append(bar, chips, out);
  const redraw = next => { go(address(next)); };
  bar.querySelector('[data-range]').onchange = e => {
    const r = e.target.value;
    if (r === 'custom') { bar.querySelector('.st-dates').hidden = false; bar.querySelector('[data-from]').focus(); return; }
    redraw({ ...s, range: r, from: '', to: '' });
  };
  bar.querySelector('[data-apply]').onclick = () => {
    const a = bar.querySelector('[data-from]').value, b = bar.querySelector('[data-to]').value;
    if (!a || !b) return toast('Choose both dates.', 'error');
    redraw({ ...s, range: 'custom', from: a < b ? a : b, to: a < b ? b : a });
  };
  bar.querySelector('[data-cmp]').onchange = e => redraw({ ...s, cmp: e.target.checked });
  bar.querySelector('[data-refresh]').onclick = () => { body.innerHTML = ''; dashboard(body, ctx); };
  for (const [k, v] of Object.entries(s.filters)) {
    const c = h(`<span class="st-chip"><span>${esc(FILTER_NAME[k])}: <strong>${esc(v)}</strong></span><button type="button" class="st-chip__x" aria-label="Remove the filter ${esc(FILTER_NAME[k])}">×</button></span>`);
    c.querySelector('button').onclick = () => { const f = { ...s.filters }; delete f[k]; redraw({ ...s, filters: f }); };
    chips.append(c);
  }
  if (Object.keys(s.filters).length > 1) {
    const all = h('<button type="button" class="btn btn-xs btn-ghost">Clear filters</button>');
    all.onclick = () => redraw({ ...s, filters: {} });
    chips.append(all);
  }
  let d;
  try { d = await api('stats/summary?' + query(s)); } catch (e) { out.innerHTML = ''; out.append(h(`<div class="card empty" role="alert"><strong>Analytics did not load</strong>${esc(e.message)}</div>`)); return; }
  // environments
  const envSel = bar.querySelector('[data-env]');
  if (d.environments.length > 1) {
    envSel.innerHTML = `<option value="">All environments</option>${d.environments.map(e => `<option value="${esc(e.id)}"${e.id === s.env ? ' selected' : ''}>${esc(e.name)}</option>`).join('')}`;
    bar.querySelector('[data-envwrap]').hidden = false;
    envSel.onchange = () => redraw({ ...s, env: envSel.value });
  }
  if (s.range === 'custom' && !s.from) { bar.querySelector('[data-from]').value = d.range.from; bar.querySelector('[data-to]').value = d.range.to; }
  out.innerHTML = '';
  out.removeAttribute('aria-busy');
  if (d.setup.address && d.setup.address.missing) out.append(addressNotice(d.setup.address, ctx, () => { body.innerHTML = ''; dashboard(body, ctx); }));
  if (!d.setup.hasData) { out.append(emptyState(d, ctx)); liveWait(out, s); return; }
  const filtered = Object.keys(s.filters).length > 0;
  const addFilter = (dim, v) => { const k = AS_FILTER[dim] || dim; redraw({ ...s, filters: { ...s.filters, [k]: v } }); };
  for (const n of d.notes) out.append(h(`<p class="notice st-note">${esc(n)}</p>`));
  out.append(realtimeCard(d.realtime, s, addFilter));
  out.append(tiles(d, s, filtered));
  out.append(chartCard(d, s));
  const grid = h('<div class="st-grid"></div>');
  out.append(grid);
  grid.append(goalsCard(d, s, filtered, ctx, addFilter));
  if (!filtered && d.leads.count) grid.append(conversionsCard(s, addFilter));
  for (const c of CARDS) grid.append(tableCard(c, s, addFilter));
  out.append(vitalsCard(s, addFilter));
  if (ctx.can('webmaster.view')) out.append(searchCard(s));
  out.append(h(`<p class="hint st-foot">Counted without cookies or stored identifiers. A visitor is one person on one day (a daily changing code made from the address and browser, never stored). Kept: the page, where the visit came from, country, device type, browser, system, screen size class, language, time on page, scroll depth, Web Vitals, clicks on outbound links and downloads, forms sent and custom events. Period ${esc(d.range.from)} to ${esc(d.range.to)}${s.cmp ? `, compared with ${esc(d.range.prevFrom)} to ${esc(d.range.prevTo)}` : ''}.</p>`));
}

function emptyState(d, ctx) {
  const st = d.setup;
  const envs = st.installed.map(e => e.name).join(', ') || 'no environment';
  const card = h(`<section class="card st-empty"><div class="card__body">
    <h2>No visits counted yet</h2>
    ${!st.enabled || !st.envs.length ? `<p class="notice notice-warn">Counting is off. ${ctx.can('settings.manage') ? 'Turn it on in <a href="/admin/analytics/settings">Settings</a>.' : 'Ask an admin to turn it on.'}</p>` : ''}
    <ol class="st-steps">
      <li><strong>Publish once.</strong> Publishing puts the visit counter in every page of ${esc(envs)}. ${ctx.can('publish') ? '<a class="btn btn-sm btn-primary" href="/admin/publish">Publish</a>' : ''}</li>
      ${st.address && st.address.missing ? '<li><strong>Fill in the address that receives visits</strong> (above), then publish.</li>'
        : st.hostedElsewhere ? `<li><strong>Your site is hosted somewhere else: nothing else to do.</strong> The counter is inside the pages you upload, and sends visits to <code>${esc(st.endpoint)}</code>.</li>`
        : '<li><strong>Nothing else to set up.</strong> This server shows the site and counts its visits.</li>'}
      <li><strong>Open your site</strong> in a private window: the visit shows here within a minute. While you are signed in to the admin, your own visits on this address are not counted.</li>
    </ol>
    <div class="st-status">${st.installed.map(e => `<div class="list-row"><span class="badge ${e.live ? 'badge-ok' : 'badge-warn'}">${e.live ? 'Counting' : 'Not yet'}</span><span class="grow">${esc(e.name)}: ${e.live ? 'the counter is in the published pages.' : 'the published pages do not have the counter yet. Publish to add it.'}</span></div>`).join('')}</div>
    ${st.mode === 'consent' ? '<p class="hint">Visitors are counted only after they accept analytics in the cookie banner.</p>' : ''}
    <p class="st-wait hint" role="status">Waiting for the first visit…</p>
  </div></section>`);
  return card;
}

// While the empty state shows, look for the first visit every 10 seconds.
function liveWait(out, s) {
  const tick = async () => {
    if (!out.isConnected) return;
    try { const r = await api('stats/realtime' + (s.env ? '?env=' + encodeURIComponent(s.env) : '')); if (r.visitors) { location.reload(); return; } } catch { /* try again */ }
    setTimeout(tick, 10000);
  };
  setTimeout(tick, 10000);
}

function realtimeCard(rt, s, addFilter) {
  const card = h('<section class="card st-live" aria-live="polite"></section>');
  const draw = r => {
    card.innerHTML = `<div class="st-live__now"><span class="st-dot${r.visitors ? ' st-dot--on' : ''}" aria-hidden="true"></span><strong>${num(r.visitors)}</strong> ${r.visitors === 1 ? 'visitor' : 'visitors'} in the last 5 minutes</div>
      <div class="st-live__pages">${r.pages.slice(0, 5).map(p => `<button type="button" class="st-pill" data-v="${esc(p.v)}">${esc(p.v)} <span>${num(p.visitors)}</span></button>`).join('')}</div>`;
    card.querySelectorAll('[data-v]').forEach(b => { b.onclick = () => addFilter('page', b.dataset.v); });
  };
  draw(rt);
  const tick = async () => {
    if (!card.isConnected) return;
    try { draw(await api('stats/realtime' + (s.env ? '?env=' + encodeURIComponent(s.env) : ''))); } catch { /* keep the last */ }
    setTimeout(tick, 15000);
  };
  setTimeout(tick, 15000);
  return card;
}

function change(cur, prev, lowerIsBetter = false) {
  if (cur === null || cur === undefined || prev === null || prev === undefined) return '';
  if (!prev) return cur ? '<span class="st-ch">New</span>' : '';
  const c = (cur - prev) / prev;
  if (Math.abs(c) < 0.005) return '<span class="st-ch">No change</span>';
  const good = lowerIsBetter ? c < 0 : c > 0;
  return `<span class="st-ch ${good ? 'st-ch--good' : 'st-ch--bad'}"><span aria-hidden="true">${c > 0 ? '▲' : '▼'}</span><span class="st-sr">${c > 0 ? 'up' : 'down'}</span> ${Math.abs(Math.round(c * 100))}%</span>`;
}

function tiles(d, s, filtered) {
  const t = d.totals, p = d.previous;
  const items = [
    ['Visitors', num(t.visitors), t.visitors, p.visitors],
    ['Page views', num(t.pageviews), t.pageviews, p.pageviews],
    ['Visits', num(t.visits), t.visits, p.visits],
    ['Views per visit', t.viewsPerVisit ?? '–', t.viewsPerVisit, p.viewsPerVisit],
    ['Average visit', secs(t.avgDuration), t.avgDuration, p.avgDuration],
    ['Bounce rate', pct(t.bounceRate), t.bounceRate, p.bounceRate, true],
  ];
  if (!filtered) items.push(['Leads', num(d.leads.count), d.leads.count, d.leads.prev, false, '/admin/leads']);
  if (d.goals.length) {
    const c = d.goals.reduce((a, g) => a + g.conversions, 0), pc = d.goals.reduce((a, g) => a + (g.prev || 0), 0);
    items.push(['Goal conversions', num(c), c, pc]);
  }
  return h(`<div class="st-tiles">${items.map(([label, shown, cur, prev, lower, link]) => `<${link ? `a href="${link}"` : 'div'} class="card st-tile">
    <div class="st-tile__label">${esc(label)}</div><div class="st-tile__num">${esc(String(shown))}</div>${s.cmp ? `<div class="st-tile__ch">${change(cur, prev, lower)}</div>` : ''}</${link ? 'a' : 'div'}>`).join('')}</div>`);
}

// ---- the chart
function chartCard(d, s) {
  const card = h(`<section class="card st-chartcard"><div class="card__head"><h2>Over time</h2>
    <div class="st-seg row-end" role="group" aria-label="Measure">${[['visitors', 'Visitors'], ['pageviews', 'Page views'], ['visits', 'Visits']].map(([k, l], i) =>
      `<button type="button" class="btn btn-xs${i ? '' : ' on'}" data-m="${k}" aria-pressed="${i ? 'false' : 'true'}">${l}</button>`).join('')}</div>
    <a class="btn btn-xs btn-ghost" href="/admin/api/stats/export?${esc(query(s, { dim: 'series' }))}" download>CSV</a></div>
    <div class="card__body"><div class="st-chart" tabindex="0" role="group"></div><div class="st-tip" role="status" aria-live="polite"></div>
    <details class="st-table"><summary>Show as a table</summary><div class="st-tablewrap"></div></details></div></section>`);
  let metric = 'visitors';
  const box = card.querySelector('.st-chart'), tip = card.querySelector('.st-tip'), wrap = card.querySelector('.st-tablewrap');
  const ser = d.series, prev = s.cmp ? d.prevSeries : [];
  const name = { visitors: 'visitors', pageviews: 'page views', visits: 'visits' };
  const fmtKey = (k, b) => b === 'hour' ? k.slice(11) + ':00' : b === 'week' ? 'Week of ' + k : k;
  let focus = -1;
  const draw = () => {
    const W = Math.max(280, box.clientWidth || 600), H = W < 500 ? 180 : 230, L = 44, R = 10, T = 12, B = 26;
    const vals = ser.map(x => x[metric]), pv = prev.map(x => x[metric]);
    let max = Math.max(1, ...vals, ...pv);
    const mag = Math.pow(10, Math.floor(Math.log10(max))), steps = [1, 2, 2.5, 5, 10];
    max = steps.map(x => x * mag).find(x => x >= max) || max;
    const n = ser.length, X = i => L + (n > 1 ? i * (W - L - R) / (n - 1) : (W - L - R) / 2), Y = v => T + (H - T - B) * (1 - v / max);
    const line = arr => arr.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join('');
    const grid = (max < 4 ? Array.from({ length: max + 1 }, (_, i) => i / max) : [0, 0.25, 0.5, 0.75, 1]).map(f => `<line x1="${L}" x2="${W - R}" y1="${Y(max * f)}" y2="${Y(max * f)}" class="st-grid-line"/><text x="${L - 6}" y="${Y(max * f) + 4}" text-anchor="end" class="st-axis">${num(Math.round(max * f))}</text>`).join('');
    const every = Math.max(1, Math.ceil(n / (W < 500 ? 4 : 7)));
    const xl = ser.map((x, i) => i % every === 0 ? `<text x="${X(i)}" y="${H - 6}" text-anchor="middle" class="st-axis">${esc(d.range.bucket === 'hour' ? x.label : x.key.slice(5))}</text>` : '').join('');
    const area = n ? `${line(vals)}L${X(n - 1)},${Y(0)}L${X(0)},${Y(0)}Z` : '';
    box.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">${grid}${xl}
      ${pv.length ? `<path d="${line(pv.slice(0, n))}" class="st-prev"/>` : ''}<path d="${area}" class="st-area"/><path d="${line(vals)}" class="st-line"/>
      ${focus >= 0 && focus < n ? `<line x1="${X(focus)}" x2="${X(focus)}" y1="${T}" y2="${H - B}" class="st-cursor"/><circle cx="${X(focus)}" cy="${Y(vals[focus])}" r="4.5" class="st-point"/>` : ''}</svg>`;
    box.setAttribute('aria-label', `${name[metric]} over time, ${n} points. Use the left and right arrow keys to read each one.`);
    box._x = X;
    box._n = n;
  };
  const say = i => {
    focus = i;
    draw();
    if (i < 0) { tip.textContent = ''; return; }
    const x = ser[i], p = prev[i];
    tip.textContent = `${fmtKey(x.key, d.range.bucket)}: ${num(x[metric])} ${name[metric]}${p ? ` (period before: ${num(p[metric])})` : ''}`;
  };
  box.onkeydown = e => {
    const n = ser.length;
    if (!n) return;
    const map = { ArrowRight: 1, ArrowLeft: -1, Home: -1e9, End: 1e9 };
    if (!(e.key in map)) return;
    e.preventDefault();
    say(Math.max(0, Math.min(n - 1, (focus < 0 ? (map[e.key] > 0 ? -1 : n) : focus) + Math.sign(map[e.key]) * (Math.abs(map[e.key]) > 1 ? n : 1))));
  };
  box.onblur = () => say(-1);
  box.onmousemove = e => {
    const r = box.getBoundingClientRect(), x = e.clientX - r.left, n = box._n;
    if (!n) return;
    let best = 0;
    for (let i = 1; i < n; i++) if (Math.abs(box._x(i) - x) < Math.abs(box._x(best) - x)) best = i;
    if (best !== focus) say(best);
  };
  box.onmouseleave = () => { if (document.activeElement !== box) say(-1); };
  const table = () => {
    wrap.innerHTML = `<table class="table"><thead><tr><th scope="col">${d.range.bucket === 'hour' ? 'Hour' : d.range.bucket === 'week' ? 'Week of' : 'Date'}</th><th scope="col">Visitors</th><th scope="col">Page views</th><th scope="col">Visits</th>${prev.length ? '<th scope="col">Visitors, period before</th>' : ''}</tr></thead>
      <tbody>${ser.map((x, i) => `<tr><td>${esc(d.range.bucket === 'hour' ? x.label : x.key)}</td><td>${num(x.visitors)}</td><td>${num(x.pageviews)}</td><td>${num(x.visits)}</td>${prev.length ? `<td>${num(prev[i]?.visitors)}</td>` : ''}</tr>`).join('')}</tbody></table>`;
  };
  card.querySelectorAll('[data-m]').forEach(b => {
    b.onclick = () => {
      metric = b.dataset.m;
      card.querySelectorAll('[data-m]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); });
      say(-1);
    };
  });
  requestAnimationFrame(() => { draw(); table(); });
  let rt;
  const onResize = () => { if (!card.isConnected) { removeEventListener('resize', onResize); return; } clearTimeout(rt); rt = setTimeout(draw, 120); };
  addEventListener('resize', onResize, { passive: true });
  return card;
}

// ---- tables
function tableCard(c, s, addFilter) {
  const card = h(`<section class="card st-card"><div class="card__head"><h2>${esc(c.title)}</h2>
    ${c.tabs.length > 1 ? `<div class="st-seg" role="tablist" aria-label="${esc(c.title)}">${c.tabs.map(([k, l], i) => `<button type="button" role="tab" class="btn btn-xs${i ? '' : ' on'}" aria-selected="${i ? 'false' : 'true'}" data-dim="${k}">${esc(l)}</button>`).join('')}</div>` : ''}
    <a class="btn btn-xs btn-ghost row-end" data-csv download>CSV</a></div>
    <div class="st-rows" role="tabpanel"><div class="empty">Loading…</div></div>
    ${c.hint || c.foot ? `<div class="card__foot">${c.hint ? `<span class="hint grow">${esc(c.hint)}</span>` : ''}${c.foot || ''}</div>` : ''}</section>`);
  const rows = card.querySelector('.st-rows'), csv = card.querySelector('[data-csv]');
  let dim = c.tabs[0][0], limit = 10;
  const load = async () => {
    csv.href = '/admin/api/stats/export?' + query(s, { dim });
    csv.setAttribute('aria-label', `Download ${c.tabs.find(t => t[0] === dim)[1].toLowerCase()} as CSV`);
    let r;
    try { r = await api('stats/breakdown?' + query(s, { dim, limit })); } catch (e) { rows.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
    const cols = COLS[dim] || VISIT_COLS, total = r.rows.reduce((a, x) => a + x.visitors, 0);
    const top = Math.max(1, ...r.rows.map(x => dim === 'exit' || dim === 'notfound' ? x.n : dim === 'entry' ? x.visits : x.visitors));
    if (!r.rows.length) { rows.innerHTML = `<div class="empty st-none">Nothing in this period.</div>`; return; }
    const canFilter = dim !== 'hour';
    rows.innerHTML = `<table class="table st-t"><thead><tr><th scope="col">${esc(c.tabs.find(t => t[0] === dim)[1].replace(/^Top /, '').replace(/^\w/, x => x.toUpperCase()))}</th>${cols.map(([hd]) => `<th scope="col" class="st-num">${hd}</th>`).join('')}</tr></thead><tbody>
      ${r.rows.map((x, i) => { const w = Math.round((dim === 'exit' || dim === 'notfound' ? x.n : dim === 'entry' ? x.visits : x.visitors) / top * 100);
        return `<tr><td class="st-name" style="--w:${w}%">${canFilter ? `<button type="button" class="st-link" data-i="${i}" title="Show only this">${esc(rowLabel(dim, x))}</button>` : esc(rowLabel(dim, x))}</td>${cols.map(([, f]) => `<td class="st-num">${f(x, total)}</td>`).join('')}</tr>`; }).join('')}
      </tbody></table>${r.more || limit > 10 ? `<div class="st-more"><button type="button" class="btn btn-xs btn-ghost" data-more>${limit > 10 ? 'Show fewer' : 'Show more'}</button></div>` : ''}`;
    rows.querySelectorAll('[data-i]').forEach(b => { b.onclick = () => addFilter(dim, r.rows[+b.dataset.i].v); });
    const more = rows.querySelector('[data-more]');
    if (more) more.onclick = () => { limit = limit > 10 ? 10 : 50; load(); };
  };
  card.querySelectorAll('[data-dim]').forEach(b => {
    b.onclick = () => {
      dim = b.dataset.dim; limit = 10;
      card.querySelectorAll('[data-dim]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-selected', String(x === b)); });
      load();
    };
  });
  load();
  return card;
}

function goalsCard(d, s, filtered, ctx, addFilter) {
  const g = d.goals;
  const card = h(`<section class="card st-card"><div class="card__head"><h2>Goals and leads</h2>${ctx.can('settings.manage') ? '<a class="btn btn-xs btn-ghost row-end" href="/admin/analytics/settings#goals">Set goals</a>' : ''}</div>
    <table class="table st-t"><thead><tr><th scope="col">Goal</th><th scope="col" class="st-num">Visitors</th><th scope="col" class="st-num">Rate</th></tr></thead><tbody>
    ${filtered ? '' : `<tr><td class="st-name"><a href="/admin/leads">Leads</a> <span class="hint">form messages saved in Leads</span></td><td class="st-num">${num(d.leads.count)}</td><td class="st-num">${d.totals.visitors ? pct(d.leads.count / d.totals.visitors) : '–'}</td></tr>`}
    ${g.map((x, i) => `<tr><td class="st-name"><button type="button" class="st-link" data-g="${i}">${esc(x.name)}</button> <span class="hint">${x.type === 'page' ? 'visited' : 'event'} ${esc(x.value)}</span></td><td class="st-num">${num(x.conversions)}</td><td class="st-num">${pct(x.rate)}</td></tr>`).join('')}
    </tbody></table>
    ${!g.length ? `<p class="hint st-pad">No goals yet. A goal is a page someone reaches (such as /thank-you) or a custom event; its visitors and rate show here.</p>` : ''}
    ${!filtered && d.leads.byPage.length ? `<div class="st-pad"><p class="hint">Leads by the page the form was sent from</p><ul class="st-plain">${d.leads.byPage.slice(0, 5).map(x => `<li><span>${esc(x.v)}</span><span>${num(x.n)}</span></li>`).join('')}</ul></div>` : ''}</section>`);
  card.querySelectorAll('[data-g]').forEach(b => { const x = g[+b.dataset.g]; b.onclick = () => addFilter(x.type === 'page' ? 'page' : 'event', x.value); });
  return card;
}

function vitalsCard(s, addFilter) {
  const card = h(`<section class="card st-vitals"><div class="card__head"><h2>Web Vitals from real visitors</h2><a class="btn btn-xs btn-ghost row-end" href="/admin/api/stats/export?${esc(query(s, { dim: 'vitals' }))}" download>CSV</a></div>
    <div class="card__body"><div class="empty">Loading…</div></div></section>`);
  const body = card.querySelector('.card__body');
  api('stats/vitals?' + query(s)).then(v => {
    const metrics = VITALS.filter(m => v.overall[m]);
    if (!metrics.length) { body.innerHTML = '<p class="hint">No measurements in this period yet. Browsers send them when a visitor leaves a page; Safari and Firefox measure fewer of them than Chrome and Edge.</p>'; return; }
    body.innerHTML = `<p class="hint st-gap">The 75th percentile of what visitors' browsers measured from ${esc(v.from)} to ${esc(v.to)} (at most the last 28 days, as Google judges a page). Good, needs improvement and poor use Google's limits; INP is each visit's slowest interaction.</p>
      <div class="st-vtiles">${metrics.map(m => { const x = v.overall[m], [word, cls] = RATING[x.rating], tot = x.dist.good + x.dist['needs-improvement'] + x.dist.poor || 1;
        return `<div class="st-vtile"><div class="st-tile__label"><abbr title="${esc(v.names[m])}">${m.toUpperCase()}</abbr></div><div class="st-tile__num">${esc(ms(m, x.p75))}</div>
          <span class="badge ${cls}">${word}</span><div class="st-dist" role="img" aria-label="${Math.round(x.dist.good / tot * 100)}% good, ${Math.round(x.dist['needs-improvement'] / tot * 100)}% needs improvement, ${Math.round(x.dist.poor / tot * 100)}% poor">
          <span class="st-dist--good" style="width:${x.dist.good / tot * 100}%"></span><span class="st-dist--ni" style="width:${x.dist['needs-improvement'] / tot * 100}%"></span><span class="st-dist--poor" style="width:${x.dist.poor / tot * 100}%"></span></div>
          <div class="hint">${num(x.n)} measurements</div></div>`; }).join('')}</div>
      ${v.pages.length ? `<h3 class="st-h3">Pages, slowest first</h3><div class="st-scroll"><table class="table st-t st-vt"><thead><tr><th scope="col">Page</th>${['lcp', 'inp', 'cls'].map(m => `<th scope="col" class="st-num"><abbr title="${esc(v.names[m])}">${m.toUpperCase()}</abbr></th>`).join('')}<th scope="col" class="st-num">Visits</th></tr></thead><tbody>
        ${v.pages.slice(0, 15).map((p, i) => `<tr><td class="st-name"><button type="button" class="st-link" data-p="${i}">${esc(p.v)}</button></td>${['lcp', 'inp', 'cls'].map(m => { const x = p.metrics[m];
          return `<td class="st-num">${x ? `<span class="st-r st-r--${x.rating}">${esc(ms(m, x.p75))}<span class="st-sr"> ${RATING[x.rating][0]}</span></span>` : '–'}</td>`; }).join('')}<td class="st-num">${num(p.n)}</td></tr>`).join('')}
        </tbody></table></div>` : ''}`;
    body.querySelectorAll('[data-p]').forEach(b => { b.onclick = () => addFilter('page', v.pages[+b.dataset.p].v); });
  }).catch(e => { body.innerHTML = `<p class="hint">${esc(e.message)}</p>`; });
  return card;
}

function searchCard(s) {
  const card = h('<section class="card st-search"><div class="card__head"><h2>Google Search</h2><a class="btn btn-xs btn-ghost row-end" href="/admin/health/google">Open</a></div><div class="card__body"><div class="empty">Loading…</div></div></section>');
  const body = card.querySelector('.card__body');
  (async () => {
    let st;
    try { st = await api('webmaster/status'); } catch { card.remove(); return; }
    if (!st.google?.connected || !st.google?.property) {
      body.innerHTML = '<p class="hint">Connect Google Search Console in <a href="/admin/health/google">Website health › Google</a> to see clicks, impressions and the searches people found you with, here.</p>';
      return;
    }
    const map = { today: '7d', yesterday: '7d', '7d': '7d', '30d': '28d', '90d': '3m', '12m': '12m' };
    const q = s.range === 'custom' ? `range=custom&start=${encodeURIComponent(s.from)}&end=${encodeURIComponent(s.to)}` : `range=${map[s.range] || '28d'}`;
    let p;
    try { p = await api('webmaster/google/performance?' + q); } catch (e) { body.innerHTML = `<p class="hint">${esc(e.message)}</p>`; return; }
    const t = p.totals;
    body.innerHTML = `<p class="hint st-gap">${esc(p.start)} to ${esc(p.end)}, from Search Console (its newest days arrive 2–3 days late).</p>
      <div class="st-tiles st-tiles--sm">${[['Clicks', num(t.clicks)], ['Impressions', num(t.impressions)], ['Click rate', pct(t.ctr)], ['Average position', t.position ?? '–']].map(([l, v]) => `<div class="st-tile st-tile--flat"><div class="st-tile__label">${l}</div><div class="st-tile__num">${esc(String(v))}</div></div>`).join('')}</div>
      ${p.topQueries.length ? `<table class="table st-t"><thead><tr><th scope="col">Search</th><th scope="col" class="st-num">Clicks</th><th scope="col" class="st-num">Impressions</th></tr></thead><tbody>${p.topQueries.slice(0, 8).map(r => `<tr><td class="st-name">${esc(r.key)}</td><td class="st-num">${num(r.clicks)}</td><td class="st-num">${num(r.impressions)}</td></tr>`).join('')}</tbody></table>` : ''}`;
  })();
  return card;
}

// ================================================================ settings

// Leads by where their visit came from: features/stats.py conversions() over the leads' own records.
const CONV_TABS = [['channel', 'Channels'], ['source', 'Sources'], ['utm_campaign', 'Campaigns'], ['entry', 'Landing pages']];
function conversionsCard(s, addFilter) {
  const card = h(`<section class="card st-card"><div class="card__head"><h2>Leads by source</h2>
    <div class="st-seg" role="tablist" aria-label="Leads by source">${CONV_TABS.map(([k, l], i) => `<button type="button" role="tab" class="btn btn-xs${i ? '' : ' on'}" aria-selected="${i ? 'false' : 'true'}" data-dim="${k}">${esc(l)}</button>`).join('')}</div>
    <a class="btn btn-xs btn-ghost row-end" data-csv download>CSV</a></div>
    <div class="st-rows" role="tabpanel"><div class="empty">Loading…</div></div>
    <div class="card__foot"><span class="hint grow" data-note>Each lead counts once, for the visit it was sent from.</span></div></section>`);
  const rows = card.querySelector('.st-rows'), csv = card.querySelector('[data-csv]'), note = card.querySelector('[data-note]');
  let dim = 'channel', limit = 10;
  const load = async () => {
    const name = CONV_TABS.find(t => t[0] === dim)[1];
    csv.href = '/admin/api/stats/export?' + query(s, { dim, conv: 1 });
    csv.setAttribute('aria-label', `Download leads by ${name.toLowerCase()} as CSV`);
    let r;
    try { r = await api('stats/conversions?' + query(s, { dim, limit })); } catch (e) { rows.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
    const per = r.per === 'visits' ? 'Visits' : 'Visitors';
    note.textContent = r.unknown ? `${num(r.unknown)} of ${num(r.total)} leads came with no counted visit (no analytics consent, a privacy signal, or sent before counting).` : 'Each lead counts once, for the visit it was sent from.';
    if (!r.rows.length) { rows.innerHTML = '<div class="empty st-none">No lead in this period came from a counted visit.</div>'; return; }
    const top = Math.max(1, ...r.rows.map(x => x.leads));
    rows.innerHTML = `<table class="table st-t"><thead><tr><th scope="col">${esc(dim === 'entry' ? 'Landing page' : name.replace(/s$/, ''))}</th><th scope="col" class="st-num">Leads</th><th scope="col" class="st-num">${per}</th><th scope="col" class="st-num"><abbr title="Leads per ${per.toLowerCase().slice(0, -1)}">Per ${per.toLowerCase().slice(0, -1)}</abbr></th></tr></thead><tbody>
      ${r.rows.map((x, i) => `<tr><td class="st-name" style="--w:${Math.round(x.leads / top * 100)}%"><button type="button" class="st-link" data-i="${i}" title="Show only this">${esc(rowLabel(dim, x))}</button></td><td class="st-num">${num(x.leads)}</td><td class="st-num">${num(x[r.per])}</td><td class="st-num">${pct(x.rate)}</td></tr>`).join('')}
      </tbody></table>${r.more || limit > 10 ? `<div class="st-more"><button type="button" class="btn btn-xs btn-ghost" data-more>${limit > 10 ? 'Show fewer' : 'Show more'}</button></div>` : ''}`;
    rows.querySelectorAll('[data-i]').forEach(b => { b.onclick = () => addFilter(dim, r.rows[+b.dataset.i].v); });
    const more = rows.querySelector('[data-more]');
    if (more) more.onclick = () => { limit = limit > 10 ? 10 : 50; load(); };
  };
  card.querySelectorAll('[data-dim]').forEach(b => {
    b.onclick = () => {
      dim = b.dataset.dim; limit = 10;
      card.querySelectorAll('[data-dim]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-selected', String(x === b)); });
      load();
    };
  });
  load();
  return card;
}

// The site is on another host and nothing says where its visits go: one sentence, the field, and the CMS's own address
// as a one-click choice when visitors can reach it (stats.py address_state). Nothing is guessed: the person saves it.
function addressNotice(a, ctx, saved, inSettings = false) {
  const box = h(`<div class="notice notice-warn st-address" role="alert"><p>${esc(a.sentence)}</p>
    ${ctx.can('settings.manage') ? `${a.offer ? `<p><button type="button" class="btn btn-sm btn-primary" data-offer>Use ${esc(a.offer)}</button> <span class="hint">the address this admin is open at</span></p>` : (a.why ? `<p class="hint">${esc(a.why)}</p>` : '')}
      ${inSettings ? '' : `<form class="st-address__form" novalidate><label class="label" for="st-addr">Address that receives visits</label><span class="st-address__row"><input class="input" id="st-addr" name="endpoint" placeholder="https://cms.example.com" autocomplete="off"><button class="btn btn-sm">Save</button></span></form>`}`
      : '<p class="hint">Someone who manages settings can fill it in.</p>'}</div>`);
  const save = async url => {
    try { await api('stats/settings', { method: 'POST', json: { endpoint: url } }); toast('Saved. Publish so the pages start counting visits.', 'ok'); saved(url); } catch (err) { fail(err); }
  };
  const offer = box.querySelector('[data-offer]');
  if (offer) offer.onclick = () => save(a.offer);
  const f = box.querySelector('form');
  if (f) f.onsubmit = e => { e.preventDefault(); const v = f.endpoint.value.trim(); if (!v) { toast('Write the address first.', 'error'); f.endpoint.focus(); return; } save(v); };
  return box;
}

async function settingsTab(body, ctx) {
  let d;
  try { d = await api('stats/settings'); } catch (e) { body.append(h(`<div class="card empty">${esc(e.message)}</div>`)); return; }
  const s = JSON.parse(JSON.stringify(d.settings));
  let zones = [];
  try { zones = Intl.supportedValuesOf('timeZone'); } catch { /* the field still takes any name */ }
  const here = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const not = Object.entries(d.notCounted || {});
  const form = h(`<form class="st-settings" novalidate>
    <section class="card"><div class="card__head"><h2>Counting</h2></div><div class="card__body st-form">
      <label class="check"><input type="checkbox" name="enabled"${s.enabled ? ' checked' : ''}> Count visits to the published site</label>
      <fieldset class="st-fs"><legend class="label">On these environments</legend>${d.environments.map(e => `<label class="check"><input type="checkbox" name="env" value="${esc(e.id)}"${s.envs.includes(e.id) ? ' checked' : ''}> ${esc(e.name)}</label>`).join('')}</fieldset>
      <fieldset class="st-fs"><legend class="label">Consent</legend>
        <label class="check"><input type="radio" name="mode" value="cookieless"${s.mode !== 'consent' ? ' checked' : ''}> Count every visitor, without cookies (no consent needed in most countries)</label>
        <label class="check"><input type="radio" name="mode" value="consent"${s.mode === 'consent' ? ' checked' : ''}> Count only visitors who accept analytics in the cookie banner</label>
        ${s.mode === 'consent' && !d.banner ? '<p class="notice notice-warn">The cookie banner is turned off, so nobody can accept and nothing is counted. Turn it on in Cookies.</p>' : ''}</fieldset>
      <label class="check"><input type="checkbox" name="respectGpc"${s.respectGpc ? ' checked' : ''}> Do not count browsers that send Global Privacy Control or Do Not Track</label>
      <label class="check"><input type="checkbox" name="ignoreAdmins"${s.ignoreAdmins ? ' checked' : ''}> Do not count people signed in to this admin (works when this server shows the site)</label>
      <div class="field"><label for="st-tz">Time zone for days and hours</label><input class="input" id="st-tz" name="timezone" list="st-zones" value="${esc(s.timezone)}" autocomplete="off"><datalist id="st-zones">${zones.map(z => `<option value="${esc(z)}">`).join('')}</datalist>
        <span class="hint">Yours is ${esc(here)}. A change applies to visits from now on.</span></div>
    </div></section>
    <section class="card"><div class="card__head"><h2>Where visits are sent</h2></div><div class="card__body st-form">
      <div data-address></div>
      <p class="hint">The counter sends to <code data-endpoint>${esc(d.endpoint)}</code>. When the site is hosted elsewhere, that is this CMS's address.</p>
      <div class="field"><label for="st-ep">Address that receives visits (optional)</label><input class="input" id="st-ep" name="endpoint" placeholder="https://cms.example.com" value="${esc(s.endpoint)}"><span class="hint">Empty: the forms' address, else this CMS's public address when the site is hosted elsewhere, else the site itself.</span></div>
      <div class="field"><label for="st-or">Other sites allowed to send visits (one per line)</label><textarea class="input" id="st-or" name="allowedOrigins" rows="2" placeholder="https://www.example.com">${esc(s.allowedOrigins.join('\n'))}</textarea><span class="hint">The CMS's address, the live address, the custom domain and environment domains are always allowed.</span></div>
    </div></section>
    <section class="card" id="goals"><div class="card__head"><h2>Goals</h2></div><div class="card__body st-form"><div data-goals></div>
      <button type="button" class="btn btn-sm" data-addgoal>Add a goal</button></div></section>
    <section class="card"><div class="card__head"><h2>Email summary</h2></div><div class="card__body st-form">
      ${d.email ? '' : '<p class="notice notice-warn">Email is not set up yet, so no summary can be sent.</p>'}
      <div class="fields-2"><div class="field"><label for="st-fq">How often</label><select class="input" id="st-fq" name="frequency">${[['off', 'Never'], ['weekly', 'Every Monday, for the week before'], ['monthly', 'On the 1st, for the month before']].map(([k, l]) => `<option value="${k}"${s.email.frequency === k ? ' selected' : ''}>${l}</option>`).join('')}</select></div>
      <div class="field"><label for="st-to">Send to</label><input class="input" id="st-to" name="to" placeholder="you@example.com, team@example.com" value="${esc(s.email.to.join(', '))}"></div></div>
      <div><button type="button" class="btn btn-sm" data-sendnow${d.email ? '' : ' disabled'}>Send one now</button></div>
    </div></section>
    <section class="card"><div class="card__head"><h2>Keeping data</h2></div><div class="card__body st-form">
      <div class="fields-2"><div class="field"><label for="st-raw">Keep details for (days)</label><input class="input" id="st-raw" name="rawDays" type="number" min="7" max="730" value="${s.rawDays}"><span class="hint">Each page view and event. Filtering by a page, source or country uses these.</span></div>
      <div class="field"><label for="st-keep">Keep daily totals for (months)</label><input class="input" id="st-keep" name="keepMonths" type="number" min="1" max="120" value="${s.keepMonths}"><span class="hint">The figures and tables for longer periods.</span></div></div>
      <p class="hint">Details from ${esc(d.detailFrom)}${d.rolledThrough ? `; days up to ${esc(d.rolledThrough)} are added up` : ''}.${not.length ? ` Not counted since ${esc(d.since.replace('T', ' '))}: ${not.map(([k, n]) => `${esc(k)} ${num(n)}`).join(', ')}.` : ''}</p>
    </div></section>
    <section class="card"><div class="card__head"><h2>What is collected</h2></div><div class="card__body"><p>No cookies, nothing stored in the visitor's browser. A visitor is a code made from the day's secret, the visitor's address and browser; the secret changes every day and the old one is deleted, so nobody can be followed from one day to the next. The address and the browser's full description are never stored. Kept: the page, where the visit came from, campaign tags, country, device type, browser, system, screen size class, language, time on page, scroll depth, Web Vitals, outbound links and downloads clicked, forms sent and custom events.</p></div></section>
    <div class="st-save"><button class="btn btn-primary" type="submit">Save</button></div>
    <section class="card card--danger"><div class="card__head"><h2>Delete all analytics data</h2></div><div class="card__body"><p class="hint">Every visit, total and measurement is deleted for good. Counting goes on.</p><button type="button" class="btn btn-danger" data-wipe>Delete all analytics data</button></div></section>
  </form>`);
  body.append(form);
  const addr = form.querySelector('[data-address]');
  const drawAddress = a => {
    addr.innerHTML = '';
    if (a && a.missing) addr.append(addressNotice(a, ctx, url => { form.elements.endpoint.value = url; s.endpoint = url; form.querySelector('[data-endpoint]').textContent = url + '/_cms/e'; addr.innerHTML = ''; }, true));
  };
  drawAddress(d.address);
  const goalsBox = form.querySelector('[data-goals]');
  const drawGoals = () => {
    goalsBox.innerHTML = s.goals.length ? '' : '<p class="hint">No goals. Add a page people should reach, such as /thank-you, or a custom event name.</p>';
    s.goals.forEach((g, i) => {
      const row = h(`<div class="st-goal"><div class="field"><label for="st-gn${i}">Name</label><input class="input" id="st-gn${i}" value="${esc(g.name)}" data-k="name"></div>
        <div class="field"><label for="st-gt${i}">When someone</label><select class="input" id="st-gt${i}" data-k="type"><option value="page"${g.type === 'page' ? ' selected' : ''}>visits the page</option><option value="event"${g.type === 'event' ? ' selected' : ''}>does the event</option></select></div>
        <div class="field"><label for="st-gv${i}">${g.type === 'page' ? 'Page' : 'Event name'}</label><input class="input" id="st-gv${i}" value="${esc(g.value)}" data-k="value" placeholder="${g.type === 'page' ? '/thank-you' : 'signup'}"></div>
        <button type="button" class="btn btn-sm btn-ghost btn-danger" aria-label="Remove the goal ${esc(g.name || g.value)}">Remove</button></div>`);
      row.querySelectorAll('[data-k]').forEach(el => { el.onchange = () => { g[el.dataset.k] = el.value; if (el.dataset.k === 'type') drawGoals(); }; });
      row.querySelector('button').onclick = () => { s.goals.splice(i, 1); drawGoals(); };
      goalsBox.append(row);
    });
  };
  drawGoals();
  form.querySelector('[data-addgoal]').onclick = () => { s.goals.push({ name: '', type: 'page', value: '' }); drawGoals(); goalsBox.querySelector('.st-goal:last-child input').focus(); };
  const collectForm = () => {
    const f = form.elements;
    return {
      enabled: f.enabled.checked, envs: [...form.querySelectorAll('[name=env]:checked')].map(x => x.value), mode: form.querySelector('[name=mode]:checked').value,
      respectGpc: f.respectGpc.checked, ignoreAdmins: f.ignoreAdmins.checked, timezone: f.timezone.value.trim() || 'UTC',
      endpoint: f.endpoint.value.trim(), allowedOrigins: f.allowedOrigins.value.split(/\s+/).filter(Boolean),
      rawDays: +f.rawDays.value, keepMonths: +f.keepMonths.value,
      goals: s.goals.filter(g => g.value.trim()),
      email: { frequency: f.frequency.value, to: f.to.value.split(/[\s,;]+/).filter(Boolean) },
    };
  };
  form.onsubmit = async e => {
    e.preventDefault();
    try {
      const r = await api('stats/settings', { method: 'POST', json: collectForm() });
      Object.assign(s, r.settings);
      drawGoals();
      form.querySelector('[data-endpoint]').textContent = r.endpoint;
      drawAddress(r.address);
      toast('Saved. Publish to put changes to counting in the pages.', 'ok');
    } catch (err) { fail(err); }
  };
  form.querySelector('[data-sendnow]').onclick = async () => {
    try { await api('stats/settings', { method: 'POST', json: collectForm() }); const r = await api('stats/email', { method: 'POST', json: {} }); toast(`Sent to ${r.to.join(', ')}.`, 'ok'); } catch (err) { fail(err); }
  };
  form.querySelector('[data-wipe]').onclick = async () => {
    if (!await confirmBox('Delete all analytics data?', 'Every visit, total and Web Vitals measurement is deleted for good. This cannot be undone.', { ok: 'Delete everything', danger: true })) return;
    try { await api('stats/delete', { method: 'POST', json: { confirm: 'delete' } }); toast('All analytics data was deleted.', 'ok'); } catch (err) { fail(err); }
  };
  if (location.hash === '#goals') form.querySelector('#goals').scrollIntoView();
}

// ================================================================ the card on the Overview

export async function overviewCard(container, ctx) {
  if (!ctx.can('analytics.view')) return;
  let d;
  try { d = await api('stats/summary?range=7d'); } catch { return; }
  const t = d.totals, p = d.previous;
  const card = h(`<section class="card st-ov"><div class="card__head"><h2>Analytics</h2><a class="btn btn-ghost btn-sm row-end" href="/admin/analytics">Open</a></div><div class="card__body">
    ${d.setup.hasData ? `<div class="st-ov__row"><div><div class="st-tile__label">Visitors, last 7 days</div><div class="st-tile__num">${num(t.visitors)}</div>${change(t.visitors, p.visitors)}</div>
      <div><div class="st-tile__label">Page views</div><div class="st-tile__num">${num(t.pageviews)}</div>${change(t.pageviews, p.pageviews)}</div>
      <div><div class="st-tile__label">Right now</div><div class="st-tile__num">${num(d.realtime.visitors)}</div></div>
      <svg class="st-spark" viewBox="0 0 120 32" aria-hidden="true"><path d="${spark(d.series.map(x => x.visitors))}"/></svg></div>`
      : `<p><strong>No visits counted yet.</strong> <span class="hint">Publish once: the counter goes into every page, wherever the site is hosted.</span></p>`}
  </div></section>`);
  container.append(card);
}

function spark(vals) {
  const max = Math.max(1, ...vals), n = vals.length;
  return vals.map((v, i) => `${i ? 'L' : 'M'}${(n > 1 ? i * 118 / (n - 1) + 1 : 60).toFixed(1)},${(30 - v / max * 28).toFixed(1)}`).join('');
}

export default [{
  id: 'analytics', label: 'Analytics', group: 'Grow', order: 40, perm: 'analytics.view', view,
  icon: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
}];
