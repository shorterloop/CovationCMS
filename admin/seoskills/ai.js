// SEO skills › AI search (features/_seo_aivis.py): how often ChatGPT, Perplexity, Gemini, Google AI Overviews and AI Mode
// mention and cite the site against its competitors, checked every week or month, with the trend per engine. Prompts where a
// competitor is cited and the site is not become blog drafts; a cited page can be made easier to cite (seo-geo).
import { api, esc, h, go, toast, fail, ago, when, modal, confirmBox } from '../common.js';
import { spark, num, plural, startSkill } from './tracking.js';

const BASE = '/admin/seoskills';
const EVERY = [['weekly', 'Every week'], ['monthly', 'Every month'], ['off', 'Only when I check']];
const money = c => (c || c === 0) ? '$' + Number(c).toFixed(c < 1 ? 3 : 2) : '';
const pct = v => v == null ? '–' : `${num(v)}%`;

function settingsForm(d, onSaved, first) {
  const c = d.conf || {};
  const f = h(`<form class="sk-form" novalidate>
    <div class="field"><label for="ai-b">Brand <span class="hint">(optional)</span></label><input class="input" id="ai-b" name="brand" value="${esc(c.brand || '')}" placeholder="As people write it">
      <p class="hint">Also counts answers that name the brand without a link.</p></div>
    <div class="field"><label for="ai-e">Check</label><select class="input" id="ai-e" name="every">${EVERY.map(([v, l]) => `<option value="${v}"${(c.every || 'weekly') === v ? ' selected' : ''}>${l}</option>`).join('')}</select>
      <p class="hint">Competitors come from Tracking${(d.track.competitors || []).length ? `: ${d.track.competitors.map(esc).join(', ')}` : ''}. Each check uses Claude and SEO data credits (SE Ranking or DataForSEO)${d.lastRun && d.lastRun.cost != null ? `: the last one cost ${money(d.lastRun.cost)} and ${num(d.lastRun.units)} credits` : ''}.</p></div></form>`);
  const send = async check => {
    const r = await api('seoskills/ai', { method: 'POST', json: { brand: f.brand.value, every: f.every.value, check } });
    toast(check ? 'Saved. The first check is running.' : 'Saved.', 'ok');
    onSaved(r);
  };
  f.onsubmit = e => { e.preventDefault(); send(first).then(() => m.close(), fail); };
  const m = modal({ title: first ? 'Track AI search' : 'AI search settings', body: f, actions: [{ label: 'Cancel' },
    ...(first ? [] : [{ label: 'Save', onClick: () => send(false) }]), { label: 'Save and check now', kind: 'primary', onClick: () => send(true) }] });
}

export async function aiTab(body, ctx, redraw) {
  let d;
  try { d = await api('seoskills/ai'); }
  catch (e) { body.innerHTML = `<div class="card sk-state"><strong>AI search did not load</strong><p class="hint">${esc(e.message)}</p></div>`; return; }
  body.innerHTML = '';
  const c = d.conf || {}, t = d.track || {}, L = d.latest, P = d.previous;
  const intro = 'How often ChatGPT, Perplexity, Gemini, Google AI Overviews and AI Mode mention and cite your site, against your competitors, week by week. Prompts where they cite a competitor and not you become pages to write.';
  if (!d.connections.data) {
    body.append(h(`<div class="card sk-state"><strong>See how AI answers cite you</strong><p class="hint">${intro}</p><a class="btn btn-primary" href="${BASE}/connections">Connect SE Ranking or DataForSEO</a></div>`));
    return;
  }
  if (!t.domain) {
    body.append(h(`<div class="card sk-state"><strong>Set up tracking first</strong><p class="hint">AI search follows the website and competitors of Tracking.</p><a class="btn btn-primary" href="${BASE}/tracking">Open Tracking</a></div>`));
    return;
  }
  if (!L && !c.every && !d.running) {
    const st = h(`<div class="card sk-state"><strong>See how AI answers cite you</strong><p class="hint">${intro}</p>
      ${d.can.manage ? '<button class="btn btn-primary" type="button">Track AI search</button>' : '<p class="hint">An owner or admin sets it up.</p>'}</div>`);
    const b = st.querySelector('button');
    if (b) b.onclick = () => settingsForm(d, r => r.run ? go(`${BASE}/run?id=${r.run}`) : redraw(), true);
    body.append(st);
    return;
  }

  const head = h(`<section class="card sk-head"><div class="card__head"><div><h2>${esc(t.domain)}${c.brand ? ` <span class="hint">· ${esc(c.brand)}</span>` : ''}</h2>
    <p class="hint">${L ? `Checked ${esc(ago(L.time))}` : 'Not checked yet'}${c.every && c.every !== 'off' ? ` · ${c.every === 'weekly' ? 'every week' : 'every month'}${c.next ? `, next ${esc(when(c.next))}` : ''}` : ' · checked when you ask'}
    ${(t.competitors || []).length ? ` · against ${t.competitors.map(esc).join(', ')}` : ''}</p>
    ${c.error ? `<p class="notice notice-warn">The last scheduled check did not start: ${esc(c.error)}</p>` : ''}</div></div>
    <div class="card__body"><div class="sk-actions">
      ${d.running ? `<a class="btn" href="${BASE}/run?id=${esc(d.running)}"><span class="sk-spin" aria-hidden="true"></span> Checking… see progress</a>` : d.can.run ? `<button class="btn${L ? '' : ' btn-primary'}" type="button" data-check>Check now</button>` : ''}
      ${d.can.manage ? '<button class="btn" type="button" data-edit>Settings</button>' : ''}
      ${L ? `<a class="btn btn-ghost" href="${BASE}/run?id=${esc(L.run)}">Open the full report</a>` : ''}</div></div></section>`);
  const chk = head.querySelector('[data-check]');
  if (chk) chk.onclick = async () => {
    if (!await confirmBox('Check AI search now?', `It uses Claude and SEO data credits (SE Ranking or DataForSEO)${d.lastRun && d.lastRun.cost != null ? `: about ${money(d.lastRun.cost)}, like the last check` : ''}.`, { ok: 'Check now' })) return;
    chk.disabled = true; try { const r = await api('seoskills/ai/check', { method: 'POST' }); toast('Checking. You can leave this page.', 'ok'); go(`${BASE}/run?id=${r.run}`); } catch (e) { fail(e); chk.disabled = false; } };
  const ed = head.querySelector('[data-edit]');
  if (ed) ed.onclick = () => settingsForm(d, r => r.run ? go(`${BASE}/run?id=${r.run}`) : redraw(), false);
  body.append(head);
  if (d.running) setTimeout(() => { if (body.isConnected) redraw(); }, 15000);
  if (!L) { body.append(h('<div class="card sk-state"><strong>No check yet</strong><p class="hint">The first check shows your share of voice in each AI engine. Later checks show the trend.</p></div>')); return; }

  if ((L.alerts || []).length) {
    body.append(h(`<section class="card sk-alerts" aria-labelledby="ai-al-h"><div class="card__head"><h2 id="ai-al-h">Needs a look</h2></div><ul class="card__body sk-tasks">
      ${L.alerts.map(a => `<li class="sk-task"><span><strong>${esc(a.title)}</strong><span class="hint">${esc(a.detail || '')}</span></span><span class="sk-task__end">${(L.gaps || []).length ? '<a class="btn btn-sm" href="#ai-gaps">See the gaps</a>' : ''}</span></li>`).join('')}</ul></section>`));
  }

  // ---- share of voice per engine
  const pe = Object.fromEntries(((P && P.engines) || []).map(e => [e.engine, e]));
  const dd = (a, b) => a == null || b == null || Number(a) === Number(b) ? '' : `<span class="sk-delta ${a > b ? 'sk-delta--up' : 'sk-delta--down'}">${a > b ? '+' : '−'}${num(Math.abs(a - b))}</span>`;
  body.append(h(`<section class="sk-tiles" aria-label="Share of voice">
    <div class="card sk-tile"><div class="card__body"><span class="sk-tile__label">All engines</span><strong class="sk-tile__value">${pct(L.sov)}</strong><span class="hint sk-tile__hint">Share of voice: how often you appear, against competitors</span>
      <span class="sk-tile__foot">${dd(L.sov, P && P.sov)}${spark(d.trend.map(x => x.sov))}</span></div></div>
    ${(L.engines || []).map(e => `<div class="card sk-tile"><div class="card__body"><span class="sk-tile__label">${esc(e.engine)}</span><strong class="sk-tile__value">${pct(e.shareOfVoice)}</strong>
      <span class="hint sk-tile__hint">${num(e.mentions)} mentions · ${num(e.citations)} citations</span>
      <span class="sk-tile__foot">${dd(e.shareOfVoice, (pe[e.engine] || {}).shareOfVoice)}${spark(d.trend.map(x => (x.engines[e.engine] || {}).shareOfVoice))}</span></div></div>`).join('')}</section>`));

  // ---- against competitors
  const board = [{ domain: t.domain, shareOfVoice: L.sov, you: true }, ...(L.competitors || []).filter(x => x.domain !== t.domain)];
  const top = Math.max(1, ...board.map(x => Number(x.shareOfVoice) || 0));
  if (board.length > 1) {
    body.append(h(`<section class="card"><div class="card__head"><div><h2>Against competitors</h2><p class="hint">Share of voice across the engines checked.</p></div></div>
      <ul class="card__body sk-bars">${board.sort((a, b) => (b.shareOfVoice || 0) - (a.shareOfVoice || 0)).map(x => `<li${x.you ? ' class="sk-bars__you"' : ''}><span>${esc(x.domain)}${x.you ? ' <span class="hint">you</span>' : ''}</span>
        <span class="sk-bars__bar"><span style="width:${Math.max(1, (Number(x.shareOfVoice) || 0) / top * 100).toFixed(1)}%"></span></span><span class="sk-num">${pct(x.shareOfVoice)}</span></li>`).join('')}</ul></section>`));
  }

  // ---- gaps: competitors cited, you not
  const gaps = L.gaps || [];
  if (gaps.length) {
    const g = h(`<section class="card" id="ai-gaps"><div class="card__head"><div><h2>Where competitors are cited and you are not</h2><p class="hint">${plural(gaps.length, 'prompt')}. Write a page that answers one plainly, with facts, and AI engines have something of yours to cite.</p></div></div>
      <div class="sk-runs"><table class="sk-table sk-table--kw"><thead><tr><th><span class="sr-only">Choose</span></th><th>Prompt</th><th>Engine</th><th>Cited instead</th></tr></thead><tbody>
      ${gaps.map(x => `<tr><td class="sk-pick"><input type="checkbox" value="${esc(x.id)}" aria-label="Choose ${esc(x.prompt)}"></td><td>${esc(x.prompt)}</td><td data-l="Engine">${esc(x.engine || '–')}</td><td data-l="Cited instead">${esc((x.competitors || []).join(', ') || '–')}</td></tr>`).join('')}</tbody></table></div>
      ${d.can.run ? '<div class="card__body"><button class="btn btn-primary" type="button" data-drafts disabled>Write pages for the chosen prompts</button></div>' : ''}</section>`);
    const btn = g.querySelector('[data-drafts]');
    const picked = () => [...g.querySelectorAll('input:checked')].map(x => x.value);
    g.querySelectorAll('input').forEach(x => x.onchange = () => { if (btn) { const n = picked().length; btn.disabled = !n; btn.textContent = n ? `Write ${plural(n, 'page')} as blog drafts` : 'Write pages for the chosen prompts'; } });
    if (btn) btn.onclick = async () => {
      btn.disabled = true;
      try { const r = await api('seoskills/ai/drafts', { method: 'POST', json: { run: L.run, gaps: picked() } }); toast(`${plural(r.drafts.length, 'draft')} ready to write.`, 'ok'); go(`${BASE}/run?id=${L.run}&tab=actions`); }
      catch (e) { fail(e); btn.disabled = false; }
    };
    body.append(g);
  }

  // ---- prompts that cite you
  const pr = (L.prompts || []).slice(0, 50);
  if (pr.length) {
    const own = u => { try { return new URL(u).pathname; } catch (e) { return ''; } };
    const card = h(`<section class="card"><div class="card__head"><div><h2>Prompts that mention you</h2><p class="hint">Keep these pages clear and current so they stay cited.</p></div></div>
      <div class="sk-runs"><table class="sk-table sk-table--kw"><thead><tr><th>Prompt</th><th>Engine</th><th>How</th><th>Your page</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody>
      ${pr.map((x, i) => `<tr><td>${esc(x.prompt)}</td><td data-l="Engine">${esc(x.engine || '–')}</td><td data-l="How">${x.cited ? '<span class="badge badge-ok">Cited</span>' : x.mentioned ? '<span class="badge">Mentioned</span>' : '–'}</td>
        <td class="sk-target" data-l="Your page">${x.url ? esc(own(x.url) || x.url) : '<span class="hint">–</span>'}</td>
        <td class="sk-row-actions">${x.url && d.can.run ? `<button class="btn btn-sm" type="button" data-geo="${i}">Make it easier to cite</button>` : ''}</td></tr>`).join('')}</tbody></table></div></section>`);
    card.querySelectorAll('[data-geo]').forEach(b => b.onclick = () => { b.disabled = true; startSkill('seo-geo', { url: pr[Number(b.dataset.geo)].url }).finally(() => { b.disabled = false; }); });
    body.append(card);
  }
}
