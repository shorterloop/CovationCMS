// Website health → Google insights (/admin/health/google): Search Console performance, indexing, PageSpeed for mobile and
// desktop (Lighthouse lab scores, Core Web Vitals from real visitors), trends from stored snapshots only, URL inspection,
// and recommendations from the real numbers. Also exports the small UI pieces submit.js and connections.js share.
import { api, esc, h, toast, fail, ago, when, pageAddress, go } from '../common.js';

// ================================================================ shared pieces

export const num = n => (n == null || Number.isNaN(n)) ? '—' : Number(n).toLocaleString();
export const pct = n => (n == null) ? '—' : (n * 100).toFixed(n < 0.1 ? 2 : 1) + '%';
export const pos = n => (n == null) ? '—' : Number(n).toFixed(1);
const RATING = { good: ['Good', 'badge-ok'], 'needs-improvement': ['Needs improvement', 'badge-warn'], poor: ['Poor', 'badge-danger'] };
export const rating = r => RATING[r] ? `<span class="badge ${RATING[r][1]}">${RATING[r][0]}</span>` : '<span class="badge">Not rated</span>';
export const msFmt = v => v == null ? '—' : v >= 1000 ? (v / 1000).toFixed(1) + ' s' : Math.round(v) + ' ms';
export const metricFmt = (k, v) => v == null ? '—' : k === 'cls' ? Number(v).toFixed(2) : msFmt(v);
export const addr = a => pageAddress(a || '/');
const md = t => esc(t).replace(/`([^`]+)`/g, '<code>$1</code>');     // Lighthouse titles mark code with backticks
export const loading = (text = 'Loading…') => h(`<div class="wm-loading" role="status"><span class="wm-spinner" aria-hidden="true"></span>${esc(text)}</div>`);

// A button that shows it is working and cannot be pressed twice.
export async function busy(btn, label, fn) {
  const was = btn.innerHTML;
  btn.disabled = true; btn.setAttribute('aria-busy', 'true');
  btn.innerHTML = `<span class="wm-spinner" aria-hidden="true"></span>${esc(label)}`;
  try { return await fn(); } finally { btn.disabled = false; btn.removeAttribute('aria-busy'); btn.innerHTML = was; }
}

// The site's pages for pickers: [{address, url, inspection, pagespeed}], fetched once per screen.
let pagesCache = null;
export async function sitePages(force = false) {
  if (!pagesCache || force) pagesCache = api('webmaster/pages').catch(err => { pagesCache = null; throw err; });
  return pagesCache;
}
export function pageSelect(pages, { id, value = '/', label = 'Page' } = {}) {
  return `<label class="wm-field"><span class="label">${esc(label)}</span><select class="input" id="${id}">${
    pages.map(p => `<option value="${esc(p.address)}"${p.address === value ? ' selected' : ''}>${esc(p.address)}</option>`).join('')}</select></label>`;
}

// An SVG line chart: x = dates, one series. Keyboard: focus the chart, then ← → move along the points.
export function lineChart(points, { label, format = num, invert = false, height = 180, color = 'var(--brand)', max = null } = {}) {
  const wrap = h(`<div class="wm-chart" tabindex="0" role="img"></div>`);
  if (!points.length) { wrap.removeAttribute('tabindex'); wrap.innerHTML = '<p class="hint wm-chart__empty">No data for this period.</p>'; return wrap; }
  const W = 720, H = height, L = 44, R = 12, T = 12, B = 26;
  const ys = points.map(p => p.y).filter(v => v != null);
  let lo = Math.min(...ys), hi = Math.max(...ys);
  if (lo === hi) {                       // a flat line: a round top a little above it, so the scale reads cleanly
    const top = Math.abs(hi) * 1.2 || 1, step = 10 ** (Math.floor(Math.log10(top)) - 1);
    hi = Math.ceil(top / step) * step; lo = invert ? 0 : Math.min(lo, 0);
  }
  if (!invert) lo = Math.min(lo, 0);
  if (max != null) hi = max;                // scores: always 0 to 100
  const x = i => L + (points.length === 1 ? (W - L - R) / 2 : i * (W - L - R) / (points.length - 1));
  const y = v => invert ? T + (v - lo) / (hi - lo) * (H - T - B) : H - B - (v - lo) / (hi - lo) * (H - T - B);
  const ticks = [0, 0.5, 1].map(t => lo + t * (hi - lo));
  const line = points.map((p, i) => p.y == null ? null : `${x(i).toFixed(1)},${y(p.y).toFixed(1)}`).filter(Boolean);
  const area = invert ? '' : `<path class="wm-chart__area" d="M${x(0)},${H - B} L${line.join(' L')} L${x(points.length - 1)},${H - B} Z" fill="${color}"/>`;
  const xl = [0, Math.floor((points.length - 1) / 2), points.length - 1].filter((v, i, a) => a.indexOf(v) === i);
  wrap.innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true" focusable="false">
      ${ticks.map(t => `<line class="wm-chart__grid" x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}"/>`).join('')}
      ${area}<polyline class="wm-chart__line" points="${line.join(' ')}" stroke="${color}"/>
      <line class="wm-chart__cursor" x1="0" x2="0" y1="${T}" y2="${H - B}" hidden/><circle class="wm-chart__dot" r="4" fill="${color}" hidden/>
    </svg>
    <div class="wm-chart__y" aria-hidden="true">${ticks.map(t => `<span style="top:${(y(t) / H * 100).toFixed(2)}%">${esc(format(t))}</span>`).join('')}</div>
    <div class="wm-chart__x" aria-hidden="true">${xl.map(i => `<span style="left:${(x(i) / W * 100).toFixed(2)}%">${esc(points[i].label)}</span>`).join('')}</div>
    <div class="wm-chart__tip" hidden></div>`;
  const first = points.find(p => p.y != null), last = [...points].reverse().find(p => p.y != null);
  wrap.setAttribute('aria-label', `${label}: ${points.length} points from ${points[0].label} to ${points[points.length - 1].label}. `
    + `First ${format(first.y)}, last ${format(last.y)}, lowest ${format(Math.min(...ys))}, highest ${format(Math.max(...ys))}. Use the left and right arrow keys to read each point.`);
  const svg = wrap.querySelector('svg'), cur = wrap.querySelector('.wm-chart__cursor'), dot = wrap.querySelector('.wm-chart__dot'), tip = wrap.querySelector('.wm-chart__tip');
  let at = -1;
  const show = i => {
    at = Math.max(0, Math.min(points.length - 1, i));
    const p = points[at];
    cur.hidden = false; cur.setAttribute('x1', x(at)); cur.setAttribute('x2', x(at));
    dot.hidden = p.y == null; if (p.y != null) { dot.setAttribute('cx', x(at)); dot.setAttribute('cy', y(p.y)); }
    tip.hidden = false; tip.textContent = `${p.label}: ${format(p.y)}`;
    tip.style.left = Math.min(Math.max(x(at) / W * 100, 8), 92) + '%';
    wrap.setAttribute('aria-valuetext', tip.textContent);
    if (document.activeElement === wrap) { let live = wrap.querySelector('.sr-live'); if (!live) { live = h('<span class="wm-sr sr-live" aria-live="polite"></span>'); wrap.append(live); } live.textContent = tip.textContent; }
  };
  const hide = () => { cur.hidden = true; dot.hidden = true; tip.hidden = true; };
  svg.addEventListener('pointermove', e => { const r = svg.getBoundingClientRect(); const fx = (e.clientX - r.left) / r.width * W; show(Math.round((fx - L) / ((W - L - R) / Math.max(1, points.length - 1)))); });
  wrap.addEventListener('pointerleave', () => { if (document.activeElement !== wrap) hide(); });
  wrap.addEventListener('keydown', e => {
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); show(at < 0 ? points.length - 1 : at + (e.key === 'ArrowRight' ? 1 : -1)); }
    if (e.key === 'Home') { e.preventDefault(); show(0); }
    if (e.key === 'End') { e.preventDefault(); show(points.length - 1); }
  });
  wrap.addEventListener('blur', hide);
  return wrap;
}

export function sparkline(values, { invert = false } = {}) {
  const vs = values.filter(v => v != null);
  if (vs.length < 2) return '';
  const W = 120, H = 28, lo = Math.min(...vs), hi = Math.max(...vs) || 1, span = (hi - lo) || 1;
  const pts = values.map((v, i) => v == null ? null : `${(i / (values.length - 1) * W).toFixed(1)},${(invert ? 2 + (v - lo) / span * (H - 4) : H - 2 - (v - lo) / span * (H - 4)).toFixed(1)}`).filter(Boolean);
  return `<svg class="wm-spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true" focusable="false"><polyline points="${pts.join(' ')}"/></svg>`;
}

// A segmented control: [[value, label]]; arrow keys move between options.
export function segmented(options, value, onChange, label) {
  const el = h(`<div class="wm-seg" role="radiogroup" aria-label="${esc(label)}">${options.map(([v, l]) =>
    `<button type="button" role="radio" class="wm-seg__btn" data-v="${esc(v)}" aria-checked="${v === value}" tabindex="${v === value ? 0 : -1}">${esc(l)}</button>`).join('')}</div>`);
  const pick = (b, focus) => {
    el.querySelectorAll('.wm-seg__btn').forEach(x => { const on = x === b; x.setAttribute('aria-checked', on); x.tabIndex = on ? 0 : -1; });
    if (focus) b.focus();
    onChange(b.dataset.v);
  };
  el.addEventListener('click', e => { const b = e.target.closest('.wm-seg__btn'); if (b) pick(b); });
  el.addEventListener('keydown', e => {
    if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
    const bs = [...el.querySelectorAll('.wm-seg__btn')], i = bs.indexOf(document.activeElement);
    e.preventDefault(); pick(bs[(i + (e.key === 'ArrowRight' ? 1 : bs.length - 1)) % bs.length], true);
  });
  return el;
}

export function notConnected(title, text, actionHtml) {
  return h(`<section class="card wm-callout"><div class="card__body"><div class="wm-callout__icon" aria-hidden="true">${ICON.link}</div>
    <div class="grow"><h2>${esc(title)}</h2><p class="hint">${text}</p></div><div class="wm-callout__act">${actionHtml}</div></div></section>`);
}

export const ICON = {
  link: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>',
  ext: '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
};

// URL inspection: "Check URL in Google". Used here and on the Submit screen.
export function inspectBox(pages, { canInspect, google }) {
  const card = h(`<section class="card wm-inspect"><div class="card__head"><div><h2>Check URL in Google</h2>
      <p class="hint">What Google knows about one page: whether it is indexed, when it was last crawled and which address it treats as the original. Up to 2,000 checks a day for this property.</p></div></div>
    <div class="card__body"><form class="wm-inspect__form">${pageSelect(pages, { id: 'wm-inspect-page' })}
      <button class="btn btn-primary" ${canInspect && google.connected && google.property ? '' : 'disabled'}>Check in Google</button></form>
      ${!google.connected ? '<p class="hint">Connect Google Search Console first (Connections).</p>' : !google.property ? '<p class="hint">Choose the Search Console property first (Connections).</p>' : ''}
      <div class="wm-inspect__out" aria-live="polite"></div></div></section>`);
  const out = card.querySelector('.wm-inspect__out');
  card.querySelector('form').onsubmit = async e => {
    e.preventDefault();
    const btn = card.querySelector('form .btn');
    await busy(btn, 'Asking Google…', async () => {
      try { out.innerHTML = ''; out.append(inspectionView(await api('webmaster/google/inspect', { method: 'POST', json: { page: card.querySelector('select').value } }))); }
      catch (err) { out.innerHTML = `<p class="notice notice-warn">${esc(err.message)}</p>`; }
    });
  };
  return card;
}

const STATE_WORDS = {
  INDEXING_ALLOWED: 'Allowed', BLOCKED_BY_META_TAG: 'Blocked by a noindex tag', BLOCKED_BY_HTTP_HEADER: 'Blocked by an X-Robots-Tag header', BLOCKED_BY_ROBOTS_TXT: 'Blocked by robots.txt',
  ALLOWED: 'Allowed', DISALLOWED: 'Blocked by robots.txt', SUCCESSFUL: 'Fetched', SOFT_404: 'Looks like a missing page (soft 404)', NOT_FOUND: 'Not found (404)',
  SERVER_ERROR: 'Server error', REDIRECT_ERROR: 'Redirect error', ACCESS_DENIED: 'Access denied (401)', ACCESS_FORBIDDEN: 'Forbidden (403)', BLOCKED_4XX: 'Blocked (4xx)',
  INTERNAL_CRAWL_ERROR: 'Google crawl error', INVALID_URL: 'Invalid address', PAGE_FETCH_STATE_UNSPECIFIED: 'Not fetched yet', MOBILE: 'Smartphone', DESKTOP: 'Desktop',
};
const words = v => v ? (STATE_WORDS[v] || v) : '—';
export function inspectionView(r) {
  const verdict = r.verdict === 'PASS' ? ['Indexed', 'badge-ok'] : r.verdict === 'FAIL' ? ['Not indexed: problem', 'badge-danger'] : ['Not indexed', 'badge-warn'];
  const mismatch = r.userCanonical && r.googleCanonical && r.userCanonical !== r.googleCanonical;
  const shortUrl = u => u ? esc(addr(new URL(u, location.origin).pathname)) + (new URL(u, location.origin).host !== new URL(r.url).host ? ` <span class="hint">(${esc(new URL(u, location.origin).host)})</span>` : '') : '—';
  return h(`<div class="wm-result"><div class="wm-result__head"><strong>${esc(r.address)}</strong><span class="badge ${verdict[1]}">${verdict[0]}</span>
      ${r.link ? `<a class="row-end wm-ext" href="${esc(r.link)}" target="_blank" rel="noopener">Open in Search Console ${ICON.ext}</a>` : ''}</div>
    <dl class="wm-facts">
      <dt>Coverage</dt><dd>${esc(r.coverageState || '—')}</dd>
      <dt>Last crawl</dt><dd>${r.lastCrawlTime ? esc(when(r.lastCrawlTime)) + (r.crawledAs ? ` · ${esc(words(r.crawledAs))}` : '') : 'Not crawled yet'}</dd>
      <dt>Declared canonical</dt><dd>${shortUrl(r.userCanonical)}</dd>
      <dt>Google-selected canonical</dt><dd>${shortUrl(r.googleCanonical)}${mismatch ? ' <span class="badge badge-warn">Different</span>' : ''}</dd>
      <dt>Indexing allowed</dt><dd>${esc(words(r.indexingState))}</dd>
      <dt>robots.txt</dt><dd>${esc(words(r.robotsTxtState))}</dd>
      <dt>Page fetch</dt><dd>${esc(words(r.pageFetchState))}</dd>
    </dl>
    ${mismatch ? '<p class="hint">Google treats another address as the original of this page. Check the page’s canonical tag and internal links.</p>' : ''}
    <p class="hint">Checked ${esc(ago(r.time))}. To ask Google to crawl this page again, use “Request indexing” in Search Console; there is no API for it.</p></div>`);
}

// ================================================================ the Google insights screen

const RANGES = [['7d', '7 days'], ['28d', '28 days'], ['3m', '3 months'], ['6m', '6 months'], ['12m', '12 months'], ['custom', 'Custom']];
const METRICS = [['clicks', 'Clicks', num], ['impressions', 'Impressions', num], ['ctr', 'CTR', pct], ['position', 'Average position', pos]];
const TABLES = [['topPages', 'Top pages', 'page'], ['zeroClickPages', 'Pages without clicks', 'page'], ['topQueries', 'Top queries', 'query'],
  ['lowCtrQueries', 'Seen, rarely clicked', 'query'], ['strikingQueries', 'Positions 5–20', 'query'], ['countries', 'Countries', 'country'], ['devices', 'Devices', 'device']];
const TABLE_NOTE = {
  zeroClickPages: 'Pages that appeared in results but got no clicks, most impressions first.',
  lowCtrQueries: 'Searches with at least 100 impressions and a click-through rate below half the site’s average.',
  strikingQueries: 'Searches where the site’s average position is between 5 and 20: close to the first page’s top results.',
};
const REGION = typeof Intl !== 'undefined' && Intl.DisplayNames ? new Intl.DisplayNames(undefined, { type: 'region' }) : null;
const ISO3 = { usa: 'US', gbr: 'GB', ind: 'IN', can: 'CA', aus: 'AU', deu: 'DE', fra: 'FR', esp: 'ES', ita: 'IT', nld: 'NL', bra: 'BR', mex: 'MX', jpn: 'JP', sgp: 'SG', are: 'AE', zaf: 'ZA', irl: 'IE', nzl: 'NZ', swe: 'SE', che: 'CH', pol: 'PL', bel: 'BE', aut: 'AT', dnk: 'DK', nor: 'NO', fin: 'FI', prt: 'PT', phl: 'PH', idn: 'ID', mys: 'MY', pak: 'PK', bgd: 'BD', nga: 'NG', kor: 'KR', chn: 'CN', hkg: 'HK', twn: 'TW', tur: 'TR', sau: 'SA', isr: 'IL', egy: 'EG', arg: 'AR', col: 'CO', chl: 'CL' };
const country = c => { const a2 = ISO3[String(c).toLowerCase()]; try { return a2 && REGION ? REGION.of(a2) : String(c).toUpperCase(); } catch { return String(c).toUpperCase(); } };
const device = d => ({ MOBILE: 'Mobile', DESKTOP: 'Desktop', TABLET: 'Tablet' }[d] || d);

export async function view(main) {
  const q = new URLSearchParams(location.search);
  let range = q.get('range') || '28d';
  let custom = { start: q.get('start') || '', end: q.get('end') || '' };
  const root = h('<div class="wm"></div>');
  main.append(root);
  const status = await api('webmaster/status').catch(fail);
  if (!status) return;
  const pages = (await sitePages().catch(() => ({ pages: [] }))).pages;
  const g = status.google;

  // ---- toolbar
  const bar = h(`<div class="wm-bar"><div><h2 class="wm-title">Google insights</h2>
      <p class="hint">${g.property ? `Search Console property <strong>${esc(g.property)}</strong>` : 'Search performance, indexing and speed, from Google’s own data.'}</p></div>
    <div class="wm-bar__tools"></div></div>`);
  const tools = bar.querySelector('.wm-bar__tools');
  const customBox = h(`<form class="wm-custom" ${range === 'custom' ? '' : 'hidden'}><label class="wm-sr" for="wm-start">Start date</label><input class="input" type="date" id="wm-start" value="${esc(custom.start)}">
    <span aria-hidden="true">–</span><label class="wm-sr" for="wm-end">End date</label><input class="input" type="date" id="wm-end" value="${esc(custom.end)}"><button class="btn btn-sm">Show</button></form>`);
  tools.append(segmented(RANGES, range, v => { range = v; customBox.hidden = v !== 'custom'; if (v !== 'custom') load(); }, 'Date range'), customBox);
  customBox.onsubmit = e => { e.preventDefault(); custom = { start: customBox.querySelector('#wm-start').value, end: customBox.querySelector('#wm-end').value }; if (custom.start && custom.end) load(); };
  root.append(bar);
  const body = h('<div class="wm-body"></div>');
  root.append(body);

  async function load() {
    const params = new URLSearchParams({ range, ...(range === 'custom' ? custom : {}) });
    const p = new URLSearchParams(location.search); p.set('range', range);
    if (range === 'custom') { p.set('start', custom.start); p.set('end', custom.end); } else { p.delete('start'); p.delete('end'); }
    history.replaceState(null, '', location.pathname + '?' + p);
    body.innerHTML = ''; body.append(loading('Reading Search Console and PageSpeed…'));
    const d = await api('webmaster/insights?' + params).catch(err => { body.innerHTML = ''; fail(err); return null; });
    if (!d) return;
    body.innerHTML = '';
    render(d);
  }

  function render(d) {
    const perf = d.performance;
    // ---- search performance
    if (!g.configured || !g.connected) {
      body.append(notConnected(g.status === 'expired' ? 'Google Search Console needs reconnecting' : 'Connect Google Search Console',
        g.status === 'expired' ? 'Google no longer accepts the saved access (it was revoked or expired). Connect again to see clicks, impressions and indexing.'
          : 'See how people find the site in Google: clicks, impressions, the searches that show it, and whether each page is indexed. Read-only access is asked first.',
        `<a class="btn btn-primary" href="/admin/health/connections" data-go>Go to Connections</a>`));
    } else if (!g.property) {
      body.append(notConnected('Choose the Search Console property', 'Pick the property for this site’s domain in Connections.', '<a class="btn btn-primary" href="/admin/health/connections" data-go>Choose property</a>'));
    } else if (d.performanceError) {
      body.append(h(`<p class="notice notice-warn wm-gap">${esc(d.performanceError.error)}</p>`));
    } else if (perf) {
      body.append(performanceSection(perf));
    }
    // ---- recommendations
    body.append(recommendationsSection(d));
    // ---- speed
    body.append(speedSection(d));
    // ---- inspection + reports the API does not cover
    const two = h('<div class="wm-two"></div>');
    two.append(inspectBox(pages, { canInspect: status.can.manage, google: g }), apiGapsCard(g.property));
    body.append(two);
    body.querySelectorAll('[data-go]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); go(a.getAttribute('href')); }));
  }

  function performanceSection(perf) {
    const sec = h(`<section class="wm-section" aria-labelledby="wm-perf-h"><h3 class="wm-h" id="wm-perf-h">Search performance</h3>
      <p class="hint wm-sub">${esc(when(perf.start + 'T12:00').split(',')[0])} – ${esc(when(perf.end + 'T12:00').split(',')[0])} · Google web search${perf.clipped ? ' · <strong>Dates older than 16 months were left out: Google keeps no more.</strong>' : ''}</p></section>`);
    const tiles = h('<div class="wm-kpis"></div>');
    let chosen = 'clicks';
    const chartBox = h('<div class="wm-chartbox"></div>');
    const drawChart = () => {
      const [k, label, f] = METRICS.find(m => m[0] === chosen);
      chartBox.innerHTML = '';
      chartBox.append(lineChart(perf.series.map(r => ({ label: new Date(r.key + 'T12:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short' }), y: r[k] })),
        { label: `${label} per day`, format: f, invert: k === 'position' }));
    };
    for (const [k, label, f] of METRICS) {
      const t = h(`<button type="button" class="wm-kpi${k === chosen ? ' on' : ''}" aria-pressed="${k === chosen}" data-k="${k}">
        <span class="wm-kpi__label">${esc(label)}</span><span class="wm-kpi__num">${esc(f(perf.totals[k]))}</span>${sparkline(perf.series.map(r => r[k]), { invert: k === 'position' })}</button>`);
      t.onclick = () => { chosen = k; tiles.querySelectorAll('.wm-kpi').forEach(x => { x.classList.toggle('on', x === t); x.setAttribute('aria-pressed', x === t); }); drawChart(); };
      tiles.append(t);
    }
    const chartCard = h(`<div class="card"><div class="card__body"></div></div>`);
    chartCard.firstElementChild.append(chartBox);
    drawChart();
    sec.append(tiles, chartCard);
    if (!perf.series.length) sec.append(h('<p class="notice wm-gap">Google has no search data for this property in these dates yet. New sites usually need a few weeks before impressions show.</p>'));

    // tables
    const tabs = h(`<div class="card wm-tables"><div class="tabs wm-tabs" role="tablist" aria-label="Search tables">${TABLES.map(([id, label], i) =>
      `<button class="tab${i ? '' : ' on'}" role="tab" id="wm-tab-${id}" aria-selected="${!i}" aria-controls="wm-panel" tabindex="${i ? -1 : 0}" data-t="${id}">${esc(label)} <span class="count">${(perf[id] || []).length}</span></button>`).join('')}</div>
      <div class="wm-panel" id="wm-panel" role="tabpanel" tabindex="0"></div></div>`);
    const panel = tabs.querySelector('.wm-panel');
    const show = id => {
      const [, label, dim] = TABLES.find(t => t[0] === id);
      tabs.querySelectorAll('.tab').forEach(b => { const on = b.dataset.t === id; b.classList.toggle('on', on); b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; });
      panel.setAttribute('aria-labelledby', 'wm-tab-' + id);
      const rows = perf[id] || [];
      const name = r => dim === 'page' ? `<a href="${esc(r.key)}" target="_blank" rel="noopener">${esc(r.address)}</a>` : dim === 'country' ? esc(country(r.key)) : dim === 'device' ? esc(device(r.key)) : esc(r.key);
      panel.innerHTML = (TABLE_NOTE[id] ? `<p class="hint wm-panel__note">${esc(TABLE_NOTE[id])}</p>` : '') + (rows.length ? `<div class="wm-table-wrap"><table class="table wm-table"><caption class="wm-sr">${esc(label)}</caption>
        <thead><tr><th scope="col">${{ page: 'Page', query: 'Search', country: 'Country', device: 'Device' }[dim]}</th><th scope="col" class="n">Clicks</th><th scope="col" class="n">Impressions</th><th scope="col" class="n">CTR</th><th scope="col" class="n">Position</th></tr></thead>
        <tbody>${rows.map(r => `<tr><td class="wm-name" data-l="${{ page: 'Page', query: 'Search', country: 'Country', device: 'Device' }[dim]}">${name(r)}</td><td class="n" data-l="Clicks">${num(r.clicks)}</td><td class="n" data-l="Impressions">${num(r.impressions)}</td><td class="n" data-l="CTR">${pct(r.ctr)}</td><td class="n" data-l="Position">${pos(r.position)}</td></tr>`).join('')}</tbody></table></div>`
        : '<p class="empty">Nothing here for these dates.</p>');
    };
    tabs.querySelector('.tabs').addEventListener('click', e => { const b = e.target.closest('[data-t]'); if (b) show(b.dataset.t); });
    tabs.querySelector('.tabs').addEventListener('keydown', e => {
      if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
      const bs = [...tabs.querySelectorAll('.tab')], i = bs.indexOf(document.activeElement);
      const b = bs[(i + (e.key === 'ArrowRight' ? 1 : bs.length - 1)) % bs.length]; e.preventDefault(); b.focus(); show(b.dataset.t);
    });
    show('topPages');
    sec.append(tabs);
    sec.append(h(`<details class="wm-limits"><summary>About this data</summary><ul>${perf.limits.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul></details>`));
    return sec;
  }

  function recommendationsSection(d) {
    const sec = h(`<section class="wm-section" aria-labelledby="wm-rec-h"><div class="wm-section__head"><h3 class="wm-h" id="wm-rec-h">What to do next</h3>
      <span class="hint">From the numbers on this page. Nothing here can promise rankings.</span></div></section>`);
    const recs = d.recommendations || [];
    const card = h('<div class="card"></div>');
    if (!recs.length) {
      card.append(h(`<div class="empty"><strong>No recommendations yet</strong>${d.performance || Object.keys(d.pagespeed || {}).length ? 'Nothing in the measured data needs attention.' : 'Connect Search Console or run a PageSpeed check below to get advice from real data.'}</div>`));
    } else {
      const list = h('<ul class="wm-recs"></ul>');
      for (const r of recs) {
        list.append(h(`<li class="wm-rec wm-rec--${esc(r.severity)}"><span class="wm-rec__dot" aria-hidden="true"></span>
          <div class="grow"><p class="wm-rec__title">${esc(r.title)}</p><p class="wm-rec__detail">${esc(r.detail)}</p>
            <p class="hint">${esc(r.source)} · <span class="wm-sev">${{ danger: 'Important', warn: 'Worth doing', info: 'Opportunity' }[r.severity] || ''}</span></p></div>
          <div class="wm-rec__acts"><a class="btn btn-sm" href="${esc(r.fix)}" data-go>Fix centre</a><a class="btn btn-sm btn-ghost" href="${esc(r.edit)}">Edit ${esc(r.address)}</a></div></li>`));
      }
      card.append(list);
    }
    const ai = h(`<div class="card__foot wm-ai"></div>`);
    if (d.ai.configured && status.can.ai && recs.length) {
      const b = h('<button class="btn">Explain with Claude</button>');
      const out = h('<div class="wm-ai__out" aria-live="polite"></div>');
      b.onclick = () => busy(b, 'Claude is reading the numbers…', async () => {
        try {
          const r = await api('webmaster/recommendations/ai', { method: 'POST', json: { recommendations: recs, totals: d.performance && d.performance.totals } });
          out.innerHTML = `<p class="hint">Written by Claude (${esc(r.model)}) from the findings above only. Check before you act.</p><ol class="wm-ai__list">${r.items.map(it =>
            `<li><strong>${esc(it.title)}</strong> ${it.address ? `<span class="badge">${esc(it.address)}</span>` : ''}<p>${esc(it.advice)}</p>${it.fix ? `<a href="${esc(it.fix)}" data-go>Fix centre</a>` : ''}</li>`).join('')}</ol>`;
          out.querySelectorAll('[data-go]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); go(a.getAttribute('href')); }));
        } catch (err) { out.innerHTML = `<p class="notice notice-warn">${esc(err.message)}</p>`; }
      });
      ai.append(b, h('<span class="hint">Plain-language advice written from these findings. Uses AI credits.</span>'), out);
    } else if (!d.ai.configured) {
      ai.append(h(`<span class="hint">Claude can explain these in plain words once its key is added in <a href="/admin/settings/advanced">Settings › Advanced › Keys and connections</a>.</span>`));
    }
    if (ai.childNodes.length) card.append(ai);
    sec.append(card);
    return sec;
  }

  function speedSection(d) {
    const sec = h(`<section class="wm-section" aria-labelledby="wm-speed-h"><div class="wm-section__head"><h3 class="wm-h" id="wm-speed-h">Speed and Core Web Vitals</h3>
      <span class="hint">PageSpeed Insights: Lighthouse lab test, and Chrome’s real-visitor data where Google has enough of it.</span></div></section>`);
    const stored = d.pagespeed || {};
    let chosen = stored['/'] ? '/' : Object.keys(stored)[0] || '/';
    const ctl = h(`<form class="wm-speed__ctl">${pageSelect(pages, { id: 'wm-psi-page', value: chosen, label: 'Page' })}
      <button class="btn btn-primary" ${status.can.manage && d.siteUrl ? '' : 'disabled'}>Run PageSpeed</button>
      <span class="hint">${d.siteUrl ? 'Mobile and desktop together; it takes up to a minute.' : 'Set the site address in Settings first.'}</span></form>`);
    const out = h('<div class="wm-speed"></div>');
    const draw = () => {
      out.innerHTML = '';
      const page = stored[chosen];
      if (!page || !Object.keys(page.latest || {}).length) {
        out.append(h(`<div class="card"><div class="empty"><strong>No PageSpeed results for ${esc(chosen)} yet</strong>Run PageSpeed to measure it. Results are kept, so trends build up over time.</div></div>`));
        return;
      }
      const cols = h('<div class="wm-strategies"></div>');
      for (const s of ['mobile', 'desktop']) cols.append(strategyCard(page.latest[s], s));
      out.append(cols, trendCard(page.history || []));
    };
    ctl.querySelector('select').onchange = e => { chosen = e.target.value; draw(); };
    ctl.onsubmit = async e => {
      e.preventDefault();
      const btn = ctl.querySelector('.btn');
      await busy(btn, 'Testing mobile and desktop…', async () => {
        try {
          const r = await api('webmaster/pagespeed', { method: 'POST', json: { page: chosen } });
          const fresh = await api('webmaster/pagespeed?page=' + encodeURIComponent(r.address));
          stored[r.address] = { latest: fresh.latest, history: fresh.history };
          chosen = r.address; draw();
          const errs = Object.entries(r.errors || {});
          errs.length ? toast(`${errs.map(([s, e]) => `${s}: ${e.error}`).join(' · ')}`, 'error') : toast('PageSpeed finished for mobile and desktop', 'ok');
        } catch (err) { fail(err); }
      });
    };
    sec.append(ctl, out);
    draw();
    return sec;
  }

  await load();
}

function strategyCard(r, s) {
  const label = s === 'mobile' ? 'Mobile' : 'Desktop';
  if (!r) return h(`<div class="card wm-strat"><div class="card__head"><h4>${label}</h4></div><div class="empty">Not measured yet.</div></div>`);
  const cats = ['performance', 'accessibility', 'best-practices', 'seo'];
  const ring = c => {
    const x = r.categories[c]; const sc = x.score;
    const deg = sc == null ? 0 : sc * 3.6;
    return `<div class="wm-score wm-score--${esc(x.rating || 'none')}"><div class="wm-score__ring" style="--deg:${deg}deg" role="img" aria-label="${esc(x.name)} ${sc == null ? 'not scored' : sc + ' out of 100'}"><span>${sc == null ? '—' : sc}</span></div><span class="wm-score__name">${esc(x.name)}</span></div>`;
  };
  const field = r.field.source;
  const core = ['lcp', 'inp', 'cls'];
  const metricRow = (k, which) => {
    const m = r.metrics[k]; const v = which === 'field' ? m.field : m.lab;
    const val = v ? (which === 'field' ? metricFmt(k, v.p75) : (k === 'cls' ? Number(v.value).toFixed(2) : msFmt(v.value))) : '—';
    return `<details class="wm-metric"><summary><span class="wm-metric__name"><abbr title="${esc(m.name)}">${esc(m.short)}</abbr> <span class="hint">${esc(m.name)}</span></span>
        <span class="wm-metric__val">${esc(val)}</span>${v ? rating(v.rating) : '<span class="badge">No value</span>'}</summary>
      <div class="wm-metric__more"><p><strong>Target:</strong> ${esc(m.target)}${which === 'field' ? ' at the 75th percentile of visits' : ''}.</p><p>${esc(m.means)}</p>
        ${m.improve.length ? `<p><strong>How to improve</strong> (from this Lighthouse run):</p><ul>${m.improve.map(a => `<li>${md(a.title)}${a.display ? ` <span class="hint">${esc(a.display)}</span>` : ''}</li>`).join('')}</ul>`
          : '<p class="hint">Lighthouse found nothing to fix for this metric in this run.</p>'}</div></details>`;
  };
  const card = h(`<div class="card wm-strat"><div class="card__head"><h4>${label}</h4><span class="hint row-end">${esc(ago(r.time))}${r.lighthouseVersion ? ` · Lighthouse ${esc(r.lighthouseVersion)}` : ''}</span></div>
    <div class="card__body">
      <div class="wm-scores">${cats.map(ring).join('')}</div>
      <p class="hint wm-scale">Lighthouse scores: 90–100 good, 50–89 needs improvement, 0–49 poor. Lab test from one run; it changes a little each time.</p>
      <h5 class="wm-h5">Core Web Vitals · real visitors <span class="badge ${field ? 'badge-brand' : ''}">${field === 'page' ? 'This page' : field === 'origin' ? 'Whole site (not enough data for this page)' : 'No field data'}</span></h5>
      ${field ? core.map(k => metricRow(k, 'field')).join('') : '<p class="notice">Not enough field data: Chrome has too few real visits to this page and site to report Core Web Vitals. The lab test below is not a substitute.</p>'}
      <h5 class="wm-h5">Lab test · Lighthouse</h5>
      ${['lcp', 'cls', 'tbt', 'fcp'].map(k => metricRow(k, 'lab')).join('')}
      <p class="hint">INP has no lab value; Total Blocking Time is its nearest lab hint.</p>
      <h5 class="wm-h5">Mobile friendliness</h5>
      <ul class="wm-checks">${r.mobile.map(m => `<li>${m.present ? (m.passed ? '<span class="badge badge-ok">Passed</span>' : '<span class="badge badge-warn">Fix</span>') : '<span class="badge">Not tested</span>'} ${md(m.title)}${m.present ? '' : ' <span class="hint">(not in this Lighthouse version)</span>'}</li>`).join('')}</ul>
      ${r.audits.length ? `<details class="wm-audits"><summary>${r.audits.length} Lighthouse finding${r.audits.length === 1 ? '' : 's'}</summary><ul>${r.audits.slice(0, 25).map(a =>
        `<li><span class="badge">${esc({ performance: 'Performance', accessibility: 'Accessibility', 'best-practices': 'Best Practices', seo: 'SEO' }[a.group] || a.group)}</span> ${md(a.title)}${a.display ? ` <span class="hint">${esc(a.display)}</span>` : ''}${a.items.length ? `<div class="wm-items">${a.items.map(i => `<code>${esc(i)}</code>`).join('')}</div>` : ''}</li>`).join('')}</ul></details>` : ''}
      ${r.runWarnings.length ? `<p class="notice notice-warn">${r.runWarnings.map(esc).join('<br>')}</p>` : ''}
    </div></div>`);
  return card;
}

function trendCard(history) {
  const card = h(`<div class="card wm-trend"><div class="card__head"><div><h4>Trends</h4><p class="hint">From the checks stored here only, newest last.</p></div></div><div class="card__body"></div></div>`);
  const body = card.querySelector('.card__body');
  const pick = (s, f) => history.filter(x => x.strategy === s).slice().reverse().map(x => ({ label: new Date(x.time).toLocaleDateString(undefined, { day: 'numeric', month: 'short' }), y: f(x) }));
  const mob = pick('mobile', x => x.scores.performance), desk = pick('desktop', x => x.scores.performance);
  if (mob.length < 2 && desk.length < 2) { body.append(h('<p class="hint">Trends appear after two or more checks of this page.</p>')); return card; }
  const grid = h('<div class="wm-trend__grid"></div>');
  for (const [label, pts, color] of [['Performance score, mobile', mob, 'var(--brand)'], ['Performance score, desktop', desk, 'var(--accent)']]) {
    if (pts.length < 2) continue;
    const box = h(`<div><p class="wm-trend__label">${esc(label)}</p></div>`);
    box.append(lineChart(pts, { label, format: v => v == null ? '—' : String(Math.round(v)), height: 130, color, max: 100 }));
    grid.append(box);
  }
  const lcp = pick('mobile', x => x.field.lcp);
  if (lcp.filter(p => p.y != null).length >= 2) {
    const box = h('<div><p class="wm-trend__label">LCP, real mobile visitors (75th percentile)</p></div>');
    box.append(lineChart(lcp, { label: 'LCP field p75 mobile', format: v => msFmt(v), height: 130, color: 'var(--info)' }));
    grid.append(box);
  }
  body.append(grid);
  return card;
}

function apiGapsCard(property) {
  const base = 'https://search.google.com/search-console';
  const rid = property ? '?resource_id=' + encodeURIComponent(property) : '';
  const links = [['Page indexing', '/index'], ['Core Web Vitals report', '/core-web-vitals'], ['Links', '/links'], ['Manual actions', '/manual-actions'],
    ['Security issues', '/security-issues'], ['Removals', '/removals'], ['Rich results and enhancements', '/'], ['HTTPS', '/https']];
  return h(`<section class="card wm-gaps"><div class="card__head"><div><h2>In Search Console only</h2>
      <p class="hint">Google’s API does not offer these reports, so they are not shown here. Open them in Search Console.</p></div></div>
    <ul class="wm-linklist">${links.map(([l, p]) => `<li><a href="${base}${p}${rid}" target="_blank" rel="noopener">${esc(l)} ${ICON.ext}</a></li>`).join('')}</ul></section>`);
}

export default { id: 'google', label: 'Google insights', view };
