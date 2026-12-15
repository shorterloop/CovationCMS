// Website health › Overview: the score, what is wrong by category and severity, fixes, the trend, and the audit button.
import { api, esc, h, toast, fail, ago, when, pageAddress } from '../common.js';
import { SEVS, SEV, scoreRing, scoreLabel, scoreTone, lineChart, followAudit, progressBlock, pdfUrl, plural } from './ui.js';

export const CTA = 'Claude audits your website with its SEO, UI/UX and mobile design skills: design, mobile, SEO, content and performance issues, each with its evidence, and fixes them with AI.';

// The audit is Claude with the skills: without a key or the skills, no audit. One clear line, a link, and Reinstall when the skills are the problem.
export const claudeOk = d => !d.claude || d.claude.ok;
// "seo (version of 12 Dec 2026)": the version the API gave (its id in the tooltip).
export const skillList = skills => skills.map(s => `<span title="${esc(s.version || '')}">${esc(s.name)}${s.versionAt ? ` (version of ${esc(new Date(s.versionAt).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }))})` : ''}</span>`).join(', ');
export function claudeGate(d) {
  const c = d.claude;
  if (!c || c.ok) return '';
  return `<p class="notice notice-warn hl-gate">${esc(c.reason)} <a href="${esc(c.settings || '/admin/settings/advanced')}">Open Settings › Advanced</a>${c.kind === 'skills' ? ' <button type="button" class="btn btn-sm" data-reinstall>Reinstall the skills</button>' : ''}</p>`;
}
export function wireGate(box, ctx) {
  box.querySelectorAll('[data-reinstall]').forEach(b => b.onclick = async () => {
    b.disabled = true;
    try { await api('ai/skills/install', { method: 'POST', json: { force: true } }); toast('Installing the Claude skills. Try the audit again in a minute.', 'ok'); setTimeout(() => ctx && ctx.rerender && ctx.rerender(), 8000); }
    catch (e) { b.disabled = false; fail(e); }
  });
}

// Starts an audit and follows it inside box. onDone() runs when it ends (any state).
export async function runAudit(box, onDone, pages) {
  let r;
  try { r = await api('health/audit/start', { method: 'POST', json: pages ? { pages } : {} }); }
  catch (e) {
    if (e.status === 409) { toast('An audit is already running. Showing it.', ''); return followInto(box, null, onDone); }
    return fail(e);
  }
  toast('Audit started. You can leave this screen: it keeps running.', 'ok');
  return followInto(box, r.id, onDone);
}

export async function followInto(box, id, onDone, canCancel = true) {
  box.innerHTML = '';
  const card = h(`<section class="card hl-run" aria-label="Audit in progress"><div class="card__body"><div class="hl-run__head"><span class="hl-spin" aria-hidden="true"></span><h2>Auditing your website</h2>
    ${canCancel ? '<button class="btn btn-sm hl-run__cancel" type="button">Cancel</button>' : ''}</div><div data-p></div>
    <p class="hint">Reading the published pages, then the live site. Results so far are kept if you cancel.</p></div></section>`);
  box.append(card);
  const p = card.querySelector('[data-p]');
  p.innerHTML = progressBlock({ stage: 'Starting' });
  const cancel = card.querySelector('.hl-run__cancel');
  let runId = id;
  if (cancel) cancel.onclick = async () => {
    cancel.disabled = true;
    try { await api('health/audit/cancel', { method: 'POST', json: { id: runId || '' } }); toast('Stopping the audit. What was checked is kept.', ''); }
    catch (e) { fail(e); cancel.disabled = false; }
  };
  const end = await followAudit(id || '', s => { if (s.id) runId = s.id; if (s.state === 'running' && card.isConnected) p.innerHTML = progressBlock(s); });
  if (!card.isConnected) return;
  const st = end && end.state;
  if (st === 'done') toast(`Audit finished${end.audit && end.audit.overall != null ? `: ${end.audit.overall}/100` : ''}.`, 'ok');
  else if (st === 'cancelled') toast('Audit cancelled. The report shows what was checked.', '');
  else if (st === 'partial') toast('The audit hit its time limit. The report shows what was checked.', '');
  else if (st === 'failed') toast('The audit failed. ' + ((end.audit && end.audit.error) || ''), 'error');
  onDone && onDone(end);
}

export async function overviewTab(body, ctx) {
  const d = ctx.health;
  const canAudit = d.can['health.audit'], canFix = d.can['health.fix'];
  const top = h('<div></div>');
  body.append(top);

  if (d.running) {
    followInto(top, d.running.id, () => ctx.rerender(), canAudit);
  } else if (!d.latest) {
    top.append(h(`<section class="card hl-hero hl-hero--first"><div class="hl-hero__art" aria-hidden="true">${heroArt()}</div><div class="hl-hero__text">
      <h2>Audit my website</h2><p>${esc(CTA)}</p>
      ${!d.published ? '<p class="notice notice-warn">Publish the site first: the audit checks the published site, the pages your visitors see.</p>' : ''}
      <div class="hl-actions">${canAudit ? `<button class="btn btn-primary hl-btn-lg" type="button" data-audit${d.published && claudeOk(d) ? '' : ' disabled'}>Audit my website</button>` : '<p class="hint">Ask an editor or admin to run the first audit.</p>'}</div>
      ${claudeGate(d)}
      <ul class="hl-checks">${['Design and usability', 'Mobile', 'Search (SEO)', 'Content', 'Speed', 'Technical and security'].map(x => `<li>${x}</li>`).join('')}</ul>
      <p class="hint">${d.live ? `Reads the published pages and ${esc(d.live)}.` : 'Reads the published pages. Set the site address in Settings to check the live site too.'} Takes a minute or two. Nothing on the site changes.</p>
    </div></section>`));
  }
  const btn = top.querySelector('[data-audit]');
  if (btn) btn.onclick = () => runAudit(top, () => ctx.rerender());
  wireGate(top, ctx);
  if (!d.latest) return;

  const L = d.latest;
  const measured = d.categories.filter(c => L.scores[c.id] && L.scores[c.id].score != null);
  const missing = d.categories.filter(c => !(L.scores[c.id] && L.scores[c.id].score != null));
  const sec = L.scores.security || {};
  const hero = h(`<section class="card hl-hero">
    <div class="hl-hero__score">${scoreRing(L.overall)}<div><div class="hl-hero__label hl-tone--${scoreTone(L.overall)}">${scoreLabel(L.overall)}</div>
      <p class="hint">Last audit ${esc(ago(L.finished || L.time))}${L.status !== 'done' ? ` (${esc(L.status)})` : ''}<br>${plural(L.pages, 'page')} checked</p></div></div>
    <div class="hl-hero__text"><h2>Audit my website</h2><p>${esc(CTA)}</p>
      <div class="hl-actions">${canAudit && !d.running ? `<button class="btn btn-primary" type="button" data-audit${claudeOk(d) ? '' : ' disabled'}>Audit my website</button>` : ''}
        <a class="btn" href="/admin/health/audit">View the report</a><a class="btn btn-ghost" href="${pdfUrl(L.id)}" download>Download PDF</a></div>
      ${claudeGate(d)}
      ${missing.length ? `<p class="hint">Not measured: ${missing.map(c => esc(c.label)).join(', ')}. The score is the average of the ${measured.length} measured categor${measured.length === 1 ? 'y' : 'ies'}.</p>` : ''}
    </div></section>`);
  if (!d.running) top.append(hero);
  const b2 = hero.querySelector('[data-audit]');
  if (b2) b2.onclick = () => { hero.remove(); runAudit(top, () => ctx.rerender()); };
  wireGate(hero, ctx);

  const grid = h('<div class="hl-grid"></div>');
  body.append(grid);

  // categories
  const cats = h(`<section class="card hl-cats"><div class="card__head"><h2>By category</h2><a class="btn btn-ghost btn-sm row-end" href="/admin/health/audit">All issues</a></div>
    <ul class="hl-bars">${d.categories.map(c => catRow(c.id, c.label, L.scores[c.id])).join('')}</ul>
    <div class="hl-sec"><h3>Security <span class="hint">(reported apart, not in the score)</span></h3><ul class="hl-bars">${catRow('security', 'HTTPS and headers', sec)}</ul>
    ${!L.live.measured ? `<p class="hint">${esc(L.live.blocked || L.liveNote || 'The live site was not checked')}</p>` : ''}</div></section>`);
  grid.append(cats);

  // severity + fixes
  const total = SEVS.reduce((n, s) => n + (L.counts[s] || 0), 0);
  const side = h(`<div class="hl-stack">
    <section class="card"><div class="card__head"><h2>Open issues</h2><span class="hint row-end">${total}</span></div><div class="hl-sevs">
      ${SEVS.map(s => `<a class="hl-sevtile hl-sevtile--${s}" href="/admin/health/audit?sev=${s}"><span class="hl-sevtile__num">${L.counts[s] || 0}</span><span class="hl-sevtile__label"><span class="hl-sev__dot" aria-hidden="true"></span>${SEV[s]}</span></a>`).join('')}
    </div></section>
    <section class="card"><div class="card__head"><h2>Fixes</h2><a class="btn btn-ghost btn-sm row-end" href="/admin/health/fixes">Fix centre</a></div><div class="hl-fixstats">
      <div><span class="hl-big hl-tone--good">${d.fixes.fixed}</span><span class="hint">Fixed and verified</span></div>
      <div><span class="hl-big">${d.fixes.waiting + d.fixes.plans}</span><span class="hint">Awaiting review or check</span></div>
      <div><span class="hl-big${d.fixes.failed ? ' hl-tone--poor' : ''}">${d.fixes.failed}</span><span class="hint">Failed</span></div></div>
      ${L.autofixable ? `<div class="card__foot"><span class="grow">${plural(L.autofixable, 'issue')} can be fixed for you.</span>${canFix ? '<a class="btn btn-primary btn-sm" href="/admin/health/fixes?start=1">Fix all</a>' : ''}</div>` : ''}
    </section></div>`);
  grid.append(side);

  // trend
  const trend = h(`<section class="card hl-trend"><div class="card__head"><h2>Score over time</h2><span class="hint row-end">${plural(d.trend.length, 'full audit')}</span></div>
    <div class="card__body">${lineChart(d.trend.map(t => ({ time: t.time, value: t.overall })))}</div></section>`);
  body.append(trend);

  // what ran and what did not
  const ps = L.pagespeed || {};
  const ai = L.ai || {};
  const notes = h(`<section class="card"><div class="card__head"><h2>What this audit covered</h2></div><ul class="hl-covered">
    <li><span class="hl-dot hl-dot--${L.live.measured ? 'ok' : 'off'}" aria-hidden="true"></span><div><strong>Live site</strong><span class="hint">${L.live.measured ? 'Fetched and checked: status codes, HTTPS and security headers.' : esc(L.live.blocked || L.liveNote || 'Not checked')}</span></div></li>
    <li><span class="hl-dot hl-dot--${ps.ran ? 'ok' : 'off'}" aria-hidden="true"></span><div><strong>PageSpeed</strong><span class="hint">${ps.ran ? esc(ps.summary || 'Measured with PageSpeed Insights.') : esc(ps.reason || 'Not run: connect PageSpeed')}</span></div></li>
    <li><span class="hl-dot hl-dot--${ai.ran && ai.skills ? 'ok' : 'off'}" aria-hidden="true"></span><div><strong>Claude with the skills</strong><span class="hint">${ai.ran && ai.skills
      ? `Claude read ${plural(ai.pages || 0, 'page')} and ${plural(ai.evidence || 0, 'measured fact')} and reported ${plural(ai.findings || 0, 'finding')}${ai.dropped ? ` (${plural(ai.dropped, 'finding')} without real evidence dropped)` : ''}. Skills: ${skillList(ai.skills)}.`
      : esc(ai.reason || 'This audit ran before audits were done by Claude with the skills.')}</span></div></li>
    ${L.newPageList.length ? `<li><span class="hl-dot hl-dot--ok" aria-hidden="true"></span><div><strong>New since the last audit</strong><span class="hint">${L.newPageList.map(u => `<a href="/admin/health/audit?page=${encodeURIComponent(u)}">${esc(pageAddress(u))}</a>`).join(', ')}</span></div></li>` : ''}
  </ul><details class="hl-how"><summary>How the score works</summary><p class="hint">The crawler collects evidence (page text, measured facts, the live site, PageSpeed when connected); Claude, using the SEO, UI/UX and mobile design skills, decides what is wrong, and only its findings are reported, each with its evidence. Each category's weight is what could be measured there, page by page, weighted by severity (critical 8, high 4, medium 2, low 1); each finding takes its severity's weight off. A category where nothing could be measured is "Not measured" and is left out of the overall score, which is the average of the measured categories. Security is shown apart.</p></details></section>`);
  body.append(notes);
}

function catRow(id, label, s) {
  const v = s && s.score != null ? s.score : null;
  const failed = s ? s.failed || 0 : 0;
  return `<li class="hl-bar"><a href="/admin/health/audit?cat=${id}" class="hl-bar__link"><span class="hl-bar__label">${esc(label)}</span>
    <span class="hl-bar__track" aria-hidden="true"><span class="hl-bar__fill hl-fill--${scoreTone(v)}" style="width:${v == null ? 0 : Math.max(2, v)}%"></span></span>
    <span class="hl-bar__value">${v == null ? '<span class="hint">Not measured</span>' : `<strong>${v}</strong>`}</span>
    <span class="sr-only">${v == null ? 'not measured' : `${v} out of 100, ${scoreLabel(v)}`}${failed ? `, ${failed} failing check${failed === 1 ? '' : 's'}` : ''}</span></a></li>`;
}

function heroArt() {
  return `<svg viewBox="0 0 160 120" fill="none"><rect x="10" y="14" width="140" height="92" rx="10" class="hl-art__frame"/><path d="M10 32h140" class="hl-art__line"/>
    <circle cx="22" cy="23" r="3" class="hl-art__dot"/><circle cx="32" cy="23" r="3" class="hl-art__dot"/><circle cx="42" cy="23" r="3" class="hl-art__dot"/>
    <circle cx="56" cy="68" r="22" class="hl-art__ring"/><path d="M56 46a22 22 0 0 1 21 28" class="hl-art__arc"/>
    <path d="M92 52h42M92 64h34M92 76h38" class="hl-art__line"/></svg>`;
}
