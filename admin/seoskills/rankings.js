// SEO skills › Rankings (features/_seo_ranks.py): daily Google positions of the tracked keywords on desktop and mobile, in a
// country or city, from SE Ranking's own rank tracker, with SERP features, visibility over time and a 30-day line per keyword.
// Every row has its next step: improve the page for the keyword, or plan a page for one that does not rank.
import { api, esc, h, go, toast, fail, ago, when, modal, confirmBox } from '../common.js';
import { spark, num, plural, startSkill } from './tracking.js';

const BASE = '/admin/seoskills';
const EVERY = [['daily', 'Every day'], ['weekly', 'Every week'], ['off', 'Only when I check']];
const DEV = { desktop: 'Desktop', mobile: 'Mobile' };
const money = c => (c || c === 0) ? '$' + Number(c).toFixed(c < 1 ? 3 : 2) : '';
const own = u => { try { const p = new URL(u, location.origin).pathname; return p === '/' ? 'Home page' : p; } catch (e) { return u; } };

function setupForm(d, onSaved, first) {
  const c = d.conf || {}, t = d.track || {};
  const devs = c.devices || ['desktop', 'mobile'];
  const f = h(`<form class="sk-form" novalidate>
    <fieldset class="field"><legend>Devices</legend><div class="sk-checks">${Object.entries(DEV).map(([k, l]) =>
      `<label class="check"><input type="checkbox" name="devices" value="${k}"${devs.includes(k) ? ' checked' : ''}> <span>${l}</span></label>`).join('')}</div></fieldset>
    <div class="field"><label for="rk-r">City or region <span class="hint">(optional)</span></label><input class="input" id="rk-r" name="region" value="${esc(c.region || '')}" placeholder="Austin, Texas">
      <p class="hint">For local results. Leave it empty to track the whole of ${esc((t.country || 'us').toUpperCase())}.</p></div>
    <div class="field"><label for="rk-k">Keywords</label><textarea class="input" id="rk-k" name="keywords" rows="7" placeholder="One per line">${esc((t.keywords || []).join('\n'))}</textarea>
      <p class="hint">Up to 100. The same list as Tracking.</p></div>
    <div class="field"><label for="rk-e">Check</label><select class="input" id="rk-e" name="every">${EVERY.map(([v, l]) => `<option value="${v}"${(c.every || 'daily') === v ? ' selected' : ''}>${l}</option>`).join('')}</select>
      <p class="hint">Position checks in SE Ranking use no API credits. Claude reads them each time${d.lastRun && d.lastRun.cost != null ? `: the last check cost ${money(d.lastRun.cost)}` : ''}.</p></div>
    <label class="check"><input type="checkbox" name="agree"${c.agree ? ' checked' : ''}> <span>Create the rank tracking project in my SE Ranking account and add these keywords. They count against my plan's sites and keywords.</span></label>
  </form>`);
  const send = async check => {
    const b = { devices: [...f.querySelectorAll('[name=devices]:checked')].map(x => x.value), region: f.region.value, keywords: f.keywords.value, every: f.every.value, agree: f.agree.checked, check };
    const r = await api('seoskills/rankings', { method: 'POST', json: b });
    toast(check ? 'Saved. The first check is running.' : 'Saved.', 'ok');
    onSaved(r);
  };
  f.onsubmit = e => { e.preventDefault(); send(first).then(() => m.close(), fail); };
  const m = modal({ title: first ? 'Set up rank tracking' : 'Rank tracking settings', body: f, actions: [{ label: 'Cancel' },
    ...(first ? [] : [{ label: 'Save', onClick: () => send(false) }]), { label: 'Save and check now', kind: 'primary', onClick: () => send(true) }] });
}

function features(r) {
  const all = r.features || [], mine = new Set(r.own || []);
  if (!all.length && !(r.lostFeatures || []).length) return '<span class="hint">–</span>';
  const chips = [...all].sort((a, b) => mine.has(b) - mine.has(a));
  return `<span class="sk-feats">${chips.slice(0, 4).map(x => `<span class="badge${mine.has(x) ? ' badge-ok' : ''}" title="${mine.has(x) ? 'You show in it' : 'On the page, not you'}">${mine.has(x) ? '✓ ' : ''}${esc(x)}</span>`).join('')}${chips.length > 4 ? `<span class="hint">+${chips.length - 4}</span>` : ''}${(r.lostFeatures || []).map(x => `<span class="badge badge-danger" title="You showed in it last time">Lost ${esc(x)}</span>`).join('')}</span>`;
}

export async function rankingsTab(body, ctx, redraw) {
  let d;
  try { d = await api('seoskills/rankings'); }
  catch (e) { body.innerHTML = `<div class="card sk-state"><strong>Rankings did not load</strong><p class="hint">${esc(e.message)}</p></div>`; return; }
  body.innerHTML = '';
  const c = d.conf || {}, t = d.track || {}, L = d.latest;
  const intro = 'Google positions of your keywords every day, on desktop and mobile, in your country or a city, with the features on each results page: featured snippets, local pack, AI overviews and more.';
  if (!d.connections.seranking) {
    body.append(h(`<div class="card sk-state"><strong>Track your Google positions every day</strong><p class="hint">${intro}</p><a class="btn btn-primary" href="${BASE}/connections">Connect SE Ranking</a></div>`));
    return;
  }
  if (!t.domain) {
    body.append(h(`<div class="card sk-state"><strong>Set up tracking first</strong><p class="hint">Rankings follow the website, market and keywords of Tracking.</p><a class="btn btn-primary" href="${BASE}/tracking">Open Tracking</a></div>`));
    return;
  }
  if (!c.agree) {
    const st = h(`<div class="card sk-state"><strong>Track your Google positions every day</strong><p class="hint">${intro} Rankings use SE Ranking's own rank tracker on your account.</p>
      ${d.can.manage ? '<button class="btn btn-primary" type="button">Set up rank tracking</button>' : '<p class="hint">An owner or admin sets it up.</p>'}</div>`);
    const b = st.querySelector('button');
    if (b) b.onclick = () => setupForm(d, r => r.run ? go(`${BASE}/run?id=${r.run}`) : redraw(), true);
    body.append(st);
    return;
  }

  const place = `${(c.country || '').toUpperCase()}${c.region ? ', ' + c.region : ''}`;
  const head = h(`<section class="card sk-head"><div class="card__head"><div><h2>${esc(c.site)} <span class="hint">· ${esc(place)} · ${(c.devices || []).map(x => DEV[x]).join(' and ')}</span></h2>
    <p class="hint">${L ? `Checked ${esc(ago(L.time))}` : 'Not checked yet'}${c.every && c.every !== 'off' ? ` · ${c.every === 'daily' ? 'every day' : 'every week'}${c.next ? `, next ${esc(when(c.next))}` : ''}` : ' · checked when you ask'}
    · ${plural((t.keywords || []).length, 'keyword')}${c.project ? ` · SE Ranking project ${esc(c.project)}` : ''}</p>
    ${c.error ? `<p class="notice notice-warn">The last scheduled check did not start: ${esc(c.error)}</p>` : ''}</div></div>
    <div class="card__body"><div class="sk-actions">
      ${d.running ? `<a class="btn" href="${BASE}/run?id=${esc(d.running)}"><span class="sk-spin" aria-hidden="true"></span> Checking… see progress</a>` : d.can.run ? `<button class="btn${L ? '' : ' btn-primary'}" type="button" data-check>Check now</button>` : ''}
      ${d.can.manage ? '<button class="btn" type="button" data-edit>Settings</button>' : ''}
      ${L ? '<button class="btn" type="button" data-csv>Download positions (CSV)</button>' : ''}
      ${L ? `<a class="btn btn-ghost" href="${BASE}/run?id=${esc(L.run)}">Open the full report</a>` : ''}</div></div></section>`);
  const chk = head.querySelector('[data-check]');
  if (chk) chk.onclick = async () => {
    if (!await confirmBox('Check positions now?', `SE Ranking position checks use no API credits. Claude reads the result${d.lastRun && d.lastRun.cost != null ? `: about ${money(d.lastRun.cost)}, like the last check` : ''}.`, { ok: 'Check now' })) return;
    chk.disabled = true; try { const r = await api('seoskills/rankings/check', { method: 'POST' }); toast('Checking. You can leave this page.', 'ok'); go(`${BASE}/run?id=${r.run}`); } catch (e) { fail(e); chk.disabled = false; } };
  const ed = head.querySelector('[data-edit]');
  if (ed) ed.onclick = () => setupForm(d, r => r.run ? go(`${BASE}/run?id=${r.run}`) : redraw(), false);
  body.append(head);
  if (d.running) setTimeout(() => { if (body.isConnected) redraw(); }, 15000);
  if (!L) { body.append(h('<div class="card sk-state"><strong>No check yet</strong><p class="hint">The first check sets up the project in SE Ranking and reads today\'s positions. Later checks show what moved.</p></div>')); return; }

  const run = d.lastRun && d.lastRun.id === L.run ? d.lastRun : null;
  const bad = (L.alerts || []).filter(a => !a.good), good = (L.alerts || []).filter(a => a.good);
  if (bad.length || good.length) {
    const al = h(`<section class="card sk-alerts" aria-labelledby="rk-al-h"><div class="card__head"><h2 id="rk-al-h">${bad.length ? 'Needs a look' : 'Good news'}</h2></div><ul class="card__body sk-tasks">
      ${[...bad, ...good].map(a => `<li class="sk-task"><span><strong>${esc(a.title)}</strong><span class="hint">${esc(a.detail || '')}</span></span>
        <span class="sk-task__end">${!a.good && run && run.fixable && d.can.fix ? `<a class="btn btn-sm btn-primary" href="${BASE}/run?id=${esc(run.id)}&tab=findings&fix=all">Fix ${plural(run.fixable, 'page')}</a>` : ''}</span></li>`).join('')}</ul></section>`);
    body.append(al);
  }

  // ---- device switch, tiles, keywords
  const devices = L.devices || ['desktop'];
  let dev = devices[0];
  const wrap = h('<div class="sk-stack"></div>');
  body.append(wrap);
  const draw = () => {
    wrap.innerHTML = '';
    const S = (L.summary || {})[dev] || {}, P = d.trend.length > 1 ? d.trend[d.trend.length - 2][dev] || {} : {};
    const vis = d.trend.map(x => (x[dev] || {}).visibility);
    if (devices.length > 1) {
      const sw = h(`<div class="sk-chips" role="group" aria-label="Device">${devices.map(x => `<button class="btn btn-sm${x === dev ? ' on' : ''}" type="button" aria-pressed="${x === dev}" data-dev="${x}">${DEV[x]}</button>`).join('')}</div>`);
      sw.querySelectorAll('[data-dev]').forEach(b => b.onclick = () => { dev = b.dataset.dev; draw(); });
      wrap.append(sw);
    }
    const tile = (label, value, hint, now, before, lower, extra = '') => {
      const dd = now == null || before == null || Number(now) === Number(before) ? '' : (() => { const x = Number(now) - Number(before), good = lower ? x < 0 : x > 0;
        return `<span class="sk-delta ${good ? 'sk-delta--up' : 'sk-delta--down'}">${x > 0 ? '+' : '−'}${num(Math.abs(x))}</span>`; })();
      return `<div class="card sk-tile"><div class="card__body"><span class="sk-tile__label">${esc(label)}</span><strong class="sk-tile__value">${value}</strong><span class="hint sk-tile__hint">${esc(hint)}</span><span class="sk-tile__foot">${dd}${extra}</span></div></div>`;
    };
    wrap.append(h(`<section class="sk-tiles" aria-label="${DEV[dev]} headline numbers">
      ${tile('Visibility', `${num(S.visibility)}%`, 'Share of the clicks your keywords could get', S.visibility, P.visibility, false, spark(vis))}
      ${tile('Average position', num(S.avg), `Of ${S.ranked || 0} ranking keywords`, S.avg, P.avg, true)}
      ${tile('Top 3', num(S.top3), 'Keywords in positions 1–3', S.top3, P.top3)}
      ${tile('Page one', num(S.top10), 'Keywords in the top 10', S.top10, P.top10)}
      ${tile('SERP features', num(S.features), 'Snippets, packs and boxes you show in', S.features, P.features)}</section>`));
    const rows = Object.values(L.rows || {}).filter(r => r.device === dev).sort((a, b) => (a.position ?? 999) - (b.position ?? 999));
    const card = h(`<section class="card"><div class="card__head"><div><h2>Keywords</h2><p class="hint">${plural(rows.length, 'keyword')} on ${DEV[dev].toLowerCase()}${d.previous ? `, change since ${esc(when(d.previous.time))}` : ''}. The line shows the last 30 days.</p></div></div>
      <div class="card__body"><div class="sk-chips" role="group" aria-label="Show">${[['all', 'All'], ['top10', 'Page one'], ['up', 'Up'], ['down', 'Down'], ['out', 'Not ranking'], ['feat', 'Features to win']].map(([k, l], i) =>
        `<button class="btn btn-sm${i ? '' : ' on'}" type="button" data-k="${k}" aria-pressed="${!i}">${l}</button>`).join('')}</div></div>
      <div class="sk-runs"><table class="sk-table sk-table--kw sk-table--rk"><thead><tr><th>Keyword</th><th>Position</th><th>Change</th><th>30 days</th><th>Your page</th><th>On the results page</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody></tbody></table></div></section>`);
    const tb = card.querySelector('tbody');
    let filter = 'all';
    const fill = () => {
      tb.innerHTML = '';
      const shown = rows.filter(r => filter === 'all' || (filter === 'top10' && r.position && r.position <= 10) || (filter === 'up' && r.change > 0) || (filter === 'down' && r.change < 0)
        || (filter === 'out' && !r.position) || (filter === 'feat' && (r.features || []).some(x => !(r.own || []).includes(x))));
      if (!shown.length) tb.append(h('<tr><td colspan="7" class="hint">Nothing here.</td></tr>'));
      for (const r of shown) {
        const tr = h(`<tr><td>${esc(r.keyword)}</td><td class="sk-num" data-l="Position">${r.position ?? '<span class="hint">not in top 100</span>'}</td>
          <td class="sk-num" data-l="Change">${r.change ? `<span class="sk-delta ${r.change > 0 ? 'sk-delta--up' : 'sk-delta--down'}">${r.change > 0 ? '▲' : '▼'} ${Math.abs(r.change)}</span>` : r.before == null && r.position && d.previous ? '<span class="hint">new</span>' : r.before && !r.position ? '<span class="sk-delta sk-delta--down">out</span>' : r.change === 0 ? '<span class="hint">same</span>' : ''}</td>
          <td data-l="30 days">${spark((r.history || []).map(x => x.position == null ? null : -x.position)) || '<span class="hint">–</span>'}</td>
          <td class="sk-target" data-l="Your page">${r.url ? esc(own(r.url)) : '<span class="hint">No page yet</span>'}</td>
          <td data-l="On the results page">${features(r)}</td>
          <td class="sk-row-actions">${d.can.run ? (r.url ? '<button class="btn btn-sm" type="button" data-imp>Improve the page</button>' : '<button class="btn btn-sm" type="button" data-brief>Plan a new page</button>') : ''}</td></tr>`);
        const imp = tr.querySelector('[data-imp]'), br = tr.querySelector('[data-brief]');
        if (imp) imp.onclick = () => { imp.disabled = true; startSkill('seo-page', { url: r.url, keywords: r.keyword, country: c.country }).finally(() => { imp.disabled = false; }); };
        if (br) br.onclick = () => { br.disabled = true; startSkill('seo-content-brief', { keywords: r.keyword, domain: c.site, country: c.country }).finally(() => { br.disabled = false; }); };
        tb.append(tr);
      }
    };
    card.querySelectorAll('[data-k]').forEach(b => b.onclick = () => {
      filter = b.dataset.k;
      card.querySelectorAll('[data-k]').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); });
      fill();
    });
    fill();
    wrap.append(card);
  };
  draw();
  const dl = head.querySelector('[data-csv]');
  if (dl) dl.onclick = () => {
    const q = v => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const lines = ['keyword,device,position,change,url,serp features,yours', ...Object.values(L.rows || {}).map(r => [r.keyword, r.device, r.position ?? '', r.change ?? '', r.url, (r.features || []).join('; '), (r.own || []).join('; ')].map(q).join(','))];
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' }));
    a.download = `positions-${c.site}-${(L.time || '').slice(0, 10)}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  };
}
