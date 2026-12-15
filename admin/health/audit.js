// Website health › Report: every issue of an audit, filtered by category, severity, page and status, by issue or by page.
// An issue opens in a drawer: what it is, why it matters, how to fix it, and the fix itself (automatic, AI or by hand).
import { api, esc, h, toast, fail, formBox, setParams, where, when, copyText, pageAddress } from '../common.js';
import { SEV, SEVS, sevPill, statusPill, addr, previewHref, aiTag, drawer, scoreTone, scoreLabel, pdfUrl, plural } from './ui.js';
import { preparePlan, planReview } from './fixes.js';
import { runAudit, CTA, claudeGate, claudeOk, wireGate, skillList } from './overview.js';

// The skill that raised a Claude finding, as a tag.
const skillTag = i => i.skill ? `<span class="badge badge-brand" title="Found by Claude using the ${esc(i.skill)} skill">Claude · ${esc(i.skill)}</span>` : '';

const STATUS_FILTER = [['active', 'Open and in progress'], ['open', 'Open'], ['fixing', 'Being fixed'], ['manual', 'Marked fixed by hand'], ['failed', 'Fix did not work'], ['ignored', 'Ignored'], ['all', 'Every status']];
const FIX_TAG = { auto: 'Auto-fix', ai: 'AI fix' };

export async function auditTab(body, ctx) {
  const d = ctx.health;
  const q = where().params;
  let a;
  try { a = (await api('health/audit' + (q.get('id') ? '?id=' + encodeURIComponent(q.get('id')) : ''))).audit; }
  catch (e) { body.append(h(`<div class="card hl-state hl-state--error" role="alert"><strong>This report did not load</strong><p class="hint">${esc(e.message)}</p><a class="btn" href="/admin/health/audit">Open the latest report</a></div>`)); return; }
  if (!a) {
    const box = h(`<div class="card hl-state"><strong>No audit yet</strong><p class="hint">${esc(CTA)}</p>${d.can['health.audit'] && d.published ? `<button class="btn btn-primary" type="button" data-audit${claudeOk(d) ? '' : ' disabled'}>Audit my website</button>${claudeGate(d)}` : ''}</div>`);
    body.append(box);
    wireGate(box, ctx);
    const b = box.querySelector('[data-audit]');
    if (b) b.onclick = () => runAudit(box, () => ctx.rerender());
    return;
  }
  if (a.status === 'failed') {
    body.append(h(`<div class="card hl-state hl-state--error" role="alert"><strong>This audit failed</strong><p class="hint">${esc(a.error || 'Something went wrong while checking the site.')}</p><a class="btn" href="/admin/health">Back to the overview</a></div>`));
    return;
  }
  const latestId = d.latest && d.latest.id;
  const meta = h(`<section class="card hl-meta"><div class="card__body hl-meta__row">
    ${a.overall != null ? `<div class="hl-meta__score hl-tone--${scoreTone(a.overall)}"><span class="hl-big">${a.overall}</span><span class="hint">/ 100 · ${scoreLabel(a.overall)}</span></div>` : '<div class="hl-meta__score"><span class="hint">Pages only: no overall score</span></div>'}
    <div class="grow"><div class="hl-meta__site"><strong>${esc(a.site.name)}</strong>${a.site.url ? ` <a href="${esc(a.site.url)}" target="_blank" rel="noopener">${esc(a.site.url)}</a>` : ' <span class="hint">No site address is set</span>'}</div>
      <strong>${a.scope === 'pages' ? 'Audit of published pages' : 'Full audit'}</strong> <span class="hint">${esc(when(a.finished || a.time))} · ${plural((a.pages || []).length, 'page')} · ${plural((a.issues || []).length, 'issue')}${a.id !== latestId ? ' · not the latest' : ''}</span>
      ${a.ai && a.ai.skills ? `<p class="hint">Found by Claude (${esc(a.ai.model || '')}) with the skills ${skillList(a.ai.skills)}: ${plural(a.ai.findings || 0, 'finding')} from ${plural(a.ai.evidence || 0, 'measured fact')} on ${plural(a.ai.pages || 0, 'page')}${a.ai.dropped ? `; ${plural(a.ai.dropped, 'finding')} without real evidence dropped` : ''}.</p>` : ''}
      ${a.seRanking ? (a.seRanking.run ? `<p class="hint">SE Ranking ran its technical audit with this one. <a href="/admin/seoskills/run?id=${encodeURIComponent(a.seRanking.run)}">Open its report</a></p>` : `<p class="hint">SE Ranking technical audit did not start: ${esc(a.seRanking.error || '')}</p>`) : ''}
      ${a.note ? `<p class="hint">${esc(a.note)}</p>` : ''}${(a.errors || []).length ? `<p class="hint">${a.errors.map(esc).join(' ')}</p>` : ''}</div>
    <div class="hl-actions">${a.id === latestId && d.can['health.fix'] && d.latest && d.latest.autofixable ? `<a class="btn btn-sm btn-primary" href="/admin/health/fixes?start=1">Fix ${plural(d.latest.autofixable, 'issue')}</a>` : ''}${a.id !== latestId && latestId ? '<a class="btn btn-sm" href="/admin/health/audit">Latest report</a>' : ''}${a.seRanking && a.seRanking.run && d.can['health.fix'] ? `<a class="btn btn-sm" href="/admin/seoskills/run?id=${encodeURIComponent(a.seRanking.run)}&tab=findings&fix=all">Fix SE Ranking findings</a>` : ''}<a class="btn btn-sm" href="/admin/health/history">Compare</a><a class="btn btn-sm" href="${pdfUrl(a.id)}" download>Download PDF</a></div></div></section>`);
  body.append(meta);

  const issues = a.issues || [];
  const pages = (a.pages || []).map(p => p.url);
  const cats = [...d.categories, { id: 'security', label: 'Security' }];
  const f = { cat: q.get('cat') || '', sev: q.get('sev') || '', page: q.get('page') ?? '', status: q.get('status') || 'active', q: q.get('q') || '', view: q.get('view') || 'issues' };
  const bar = h(`<form class="hl-filters" role="search" aria-label="Filter issues">
    <div class="field"><label for="hf-q">Search</label><input class="input" id="hf-q" name="q" type="search" placeholder="Issue or page" autocomplete="off"></div>
    <div class="field"><label for="hf-cat">Category</label><select class="input" id="hf-cat" name="cat"><option value="">All categories</option>${cats.map(c => `<option value="${c.id}">${esc(c.label)}</option>`).join('')}</select></div>
    <div class="field"><label for="hf-sev">Severity</label><select class="input" id="hf-sev" name="sev"><option value="">All severities</option>${SEVS.map(s => `<option value="${s}">${SEV[s]}</option>`).join('')}</select></div>
    <div class="field"><label for="hf-page">Page</label><select class="input" id="hf-page" name="page"><option value="">All pages</option><option value="-">Whole site</option>${pages.map(u => `<option value="${esc(u)}">${addr(u)}</option>`).join('')}</select></div>
    <div class="field"><label for="hf-status">Status</label><select class="input" id="hf-status" name="status">${STATUS_FILTER.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select></div>
    <div class="field hl-filters__view"><span class="label" id="hf-view">Show</span><div class="hl-seg" role="group" aria-labelledby="hf-view"><button class="btn btn-sm" type="button" data-view="issues">By issue</button><button class="btn btn-sm" type="button" data-view="pages">By page</button></div></div>
  </form>`);
  for (const k of ['q', 'cat', 'sev', 'page', 'status']) bar.elements[k].value = f[k];
  body.append(bar);
  const out = h('<div class="hl-results" aria-live="polite"></div>');
  body.append(out);

  const match = i => (!f.cat || i.cat === f.cat)
    && (!f.sev || i.sev === f.sev)
    && (f.page === '' || (f.page === '-' ? !i.page : i.page === f.page))
    && (f.status === 'all' || (f.status === 'active' ? i.status !== 'ignored' : i.status === f.status))
    && (!f.q || `${i.title} ${pageAddress(i.page || '')} ${i.catLabel}`.toLowerCase().includes(f.q.toLowerCase()));
  const order = (x, y) => SEVS.indexOf(x.sev) - SEVS.indexOf(y.sev) || (y.count || 1) - (x.count || 1);

  const row = i => `<li><button class="hl-issue" type="button" data-key="${esc(i.key)}">
    <span class="hl-issue__sev">${sevPill(i.sev)}</span>
    <span class="hl-issue__main"><span class="hl-issue__title">${esc(i.title)}${i.source === 'ai' ? ' ' + aiTag : ''}</span>
      <span class="hl-issue__meta">${esc(i.catLabel)} · ${addr(i.page)}${(i.count || 1) > 1 ? ` · ${i.count} found` : ''}</span></span>
    <span class="hl-issue__side">${i.status !== 'open' ? statusPill(i.status) : ''}${i.autofix && ['open', 'failed'].includes(i.status) ? `<span class="hl-fixtag">${FIX_TAG[i.autofix]}</span>` : ''}</span></button></li>`;

  const draw = () => {
    bar.querySelectorAll('[data-view]').forEach(b => { b.classList.toggle('on', b.dataset.view === f.view); b.setAttribute('aria-pressed', String(b.dataset.view === f.view)); });
    const list = issues.filter(match).sort(order);
    out.innerHTML = '';
    const auto = list.filter(i => i.autofix && ['open', 'failed'].includes(i.status));
    out.append(h(`<div class="hl-results__head"><span><strong>${list.length}</strong> of ${plural(issues.length, 'issue')}</span>
      ${auto.length && d.can['health.fix'] && a.id === latestId ? `<button class="btn btn-sm" type="button" data-fixshown>Fix the ${plural(auto.length, 'auto-fixable issue')} shown</button>` : ''}</div>`));
    const fs = out.querySelector('[data-fixshown]');
    if (fs) fs.onclick = () => fixMany(auto.map(i => i.key));
    if (!list.length) {
      out.append(h(`<div class="card hl-state"><strong>${issues.length ? 'No issue matches these filters' : 'No issues found'}</strong><p class="hint">${issues.length ? 'Change or clear the filters to see more.' : 'Every check that ran passed.'}</p>${issues.length ? '<button class="btn btn-sm" type="button" data-clear>Clear filters</button>' : ''}</div>`));
      const c = out.querySelector('[data-clear]');
      if (c) c.onclick = () => { Object.assign(f, { cat: '', sev: '', page: '', status: 'active', q: '' }); for (const k of ['q', 'cat', 'sev', 'page', 'status']) bar.elements[k].value = f[k]; sync(); };
      return;
    }
    if (f.view === 'pages') {
      const groups = new Map();
      for (const i of list) { if (!groups.has(i.page)) groups.set(i.page, []); groups.get(i.page).push(i); }
      const info = new Map((a.pages || []).map(p => [p.url, p]));
      const sorted = [...groups.entries()].sort((x, y) => worst(x[1]) - worst(y[1]) || y[1].length - x[1].length);
      for (const [page, its] of sorted) {
        const p = info.get(page);
        const card = h(`<details class="card hl-pagegroup"${sorted.length <= 4 ? ' open' : ''}><summary class="hl-pagegroup__head">
          <span class="hl-pagegroup__addr">${addr(page)}</span>${p && p.new ? '<span class="badge badge-brand">New</span>' : ''}
          <span class="hint hl-pagegroup__title">${p ? esc(p.title) : page ? '' : 'Site-wide checks'}</span>
          <span class="hl-pagegroup__counts">${SEVS.filter(s => its.some(i => i.sev === s)).map(s => `<span class="hl-count hl-count--${s}" title="${SEV[s]}">${its.filter(i => i.sev === s).length}<span class="sr-only"> ${SEV[s]}</span></span>`).join('')}</span></summary>
          <ul class="hl-issues">${its.map(row).join('')}</ul>
          ${page ? `<div class="card__foot"><a class="btn btn-sm btn-ghost" href="${previewHref(page)}" target="_blank" rel="noopener">Open the page</a>${ctx.editorUrl && p ? `<a class="btn btn-sm btn-ghost" href="${esc(ctx.editorUrl(p.rel))}">Edit</a>` : ''}</div>` : ''}</details>`);
        out.append(card);
      }
    } else {
      out.append(h(`<ul class="card hl-issues">${list.map(row).join('')}</ul>`));
    }
  };
  const worst = its => Math.min(...its.map(i => SEVS.indexOf(i.sev)));
  const sync = () => { setParams({ cat: f.cat, sev: f.sev, page: f.page, status: f.status === 'active' ? '' : f.status, q: f.q, view: f.view === 'issues' ? '' : f.view }); draw(); };
  bar.addEventListener('input', e => { if (e.target.name) { f[e.target.name] = e.target.value; sync(); } });
  bar.addEventListener('change', e => { if (e.target.name) { f[e.target.name] = e.target.value; sync(); } });
  bar.addEventListener('submit', e => e.preventDefault());
  bar.querySelectorAll('[data-view]').forEach(b => b.onclick = () => { f.view = b.dataset.view; sync(); });
  out.addEventListener('click', e => {
    const b = e.target.closest('[data-key]');
    if (!b) return;
    const i = issues.find(x => x.key === b.dataset.key);
    if (i) openIssue(i, a, ctx, () => draw(), latestId);
  });
  draw();
  if (q.get('issue')) { const i = issues.find(x => x.key === q.get('issue')); if (i) openIssue(i, a, ctx, () => draw(), latestId); }

  async function fixMany(keys) {
    const dr = drawer({ title: `Fix ${plural(keys.length, 'issue')}`, wide: true });
    const plan = await preparePlan(dr.body, a.id, keys);
    if (plan) planReview(dr.body, plan, ctx, { onApplied: () => markFixing(keys) });
  }
  function markFixing(keys) {
    for (const k of keys) { const i = issues.find(x => x.key === k); if (i && i.autofix) i.status = 'fixing'; }
    draw();
  }
}

// One issue in a drawer.
function openIssue(i, a, ctx, redraw, latestId) {
  const d = ctx.health;
  const canFix = d.can['health.fix'] && a.id === latestId;
  setParams({ issue: i.key });
  const items = (i.items || []).slice(0, 50);
  const body = h(`<div class="hl-issue-detail">
    <div class="hl-tags">${sevPill(i.sev)}<span class="badge">${esc(i.catLabel)}</span>${statusPill(i.status)}${i.source === 'ai' ? aiTag : ''}${skillTag(i)}${i.autofix ? `<span class="hl-fixtag">${FIX_TAG[i.autofix]}</span>` : '<span class="badge">Fix by hand</span>'}${i.risk === 'high' ? '<span class="badge badge-warn">High-risk change</span>' : ''}</div>
    <p class="hl-where"><span class="hint">Where</span> ${i.page ? `<a href="${previewHref(i.page)}" target="_blank" rel="noopener">${addr(i.page)}</a>` : 'Whole site'}</p>
    ${i.source === 'ai' ? '<p class="notice">This was found by the AI review. It is a suggestion to check, not a measured fact, and it does not count in the score.</p>' : ''}
    ${i.source === 'claude' ? `<p class="notice">Found by Claude using the ${esc(i.skill || '')} skill${(i.pages || []).length > 1 ? `, on ${(i.pages || []).length} pages` : ''}. Its evidence is listed below: measured facts from the crawl and quotes that are on the page.</p>` : ''}
    ${i.reason ? `<p class="notice">Ignored: ${esc(i.reason)}</p>` : ''}${i.recheck ? `<p class="notice notice-warn">${esc(i.recheck)}</p>` : ''}
    <h3>What is wrong</h3><p>${esc(i.explain)}</p>${i.detail ? `<p class="hint">${esc(i.detail)}</p>` : ''}
    ${i.why ? `<h3>Why it matters</h3><p>${esc(i.why)}</p>` : ''}
    <h3>How to fix it</h3><p>${esc(i.fix)}</p>
    ${items.length ? `<h3>Found ${(i.count || items.length) > items.length ? `(${items.length} of ${i.count})` : `(${items.length})`}</h3><ul class="hl-found">${items.map(x => `<li><code></code></li>`).join('')}</ul>` : ''}
    <div class="hl-fixarea" data-fixarea></div>
  </div>`);
  body.querySelectorAll('.hl-found code').forEach((c, n) => c.textContent = items[n].label || '');
  const foot = h('<div class="hl-drawer__foot"></div>');
  body.append(foot);
  const dr = drawer({ title: i.title, body, wide: true });
  const area = body.querySelector('[data-fixarea]');
  const observer = new MutationObserver(() => { if (!dr.el.isConnected) { observer.disconnect(); if (!document.querySelector('.hl-drawer')) setParams({ issue: null }); } });
  observer.observe(document.body, { childList: true });

  const setStatus = async (status, reason = '') => {
    try {
      await api('health/issue/state', { method: 'POST', json: { key: i.key, status, reason, page: i.page, title: i.title } });
      i.status = status === 'manual' ? 'manual' : status; i.reason = status === 'ignored' ? reason : '';
      toast(status === 'ignored' ? 'Ignored. It stays out of the open issues.' : status === 'manual' ? 'Marked as fixed. The next audit checks it.' : 'Reopened.', 'ok');
      redraw(); dr.close(); openIssue(i, a, ctx, redraw, latestId);
    } catch (e) { fail(e); }
  };

  const buttons = [];
  if (canFix && i.autofix && ['open', 'failed'].includes(i.status)) buttons.push(['primary', i.autofix === 'ai' ? 'Write the fix with AI' : 'Preview the fix', async () => {
    foot.hidden = true;
    const plan = await preparePlan(area, a.id, [i.key]);
    if (!plan) { foot.hidden = false; return; }
    planReview(area, plan, ctx, { onApplied: what => { if (what === 'applied' || what === 'published') { i.status = 'fixing'; redraw(); } } });
    area.scrollIntoView({ block: 'start' });
  }]);
  if (canFix && !i.autofix && ['check', 'claude'].includes(i.source) && i.status !== 'ignored' && claudeOk(d)) buttons.push(['', 'Get an AI suggestion', () => suggestion(area, a, i)]);
  if (canFix && ['open', 'failed'].includes(i.status)) buttons.push(['', 'Mark as fixed manually', () => setStatus('manual')]);
  if (canFix && i.status !== 'ignored') buttons.push(['ghost', 'Ignore…', async () => {
    const v = await formBox('Ignore this issue', [{ name: 'reason', label: 'Why', type: 'textarea', placeholder: 'For example: this page is meant to be hidden from search' }], { ok: 'Ignore', intro: 'It stays visible under the Ignored filter, with your reason.' });
    if (v && v.reason.trim()) setStatus('ignored', v.reason.trim());
    else if (v) toast('Say why it is ignored.', 'error');
  }]);
  if (canFix && ['ignored', 'manual'].includes(i.status)) buttons.push(['ghost', 'Reopen', () => setStatus('open')]);
  if (i.page && ctx.editorUrl) {
    const p = (a.pages || []).find(x => x.url === i.page);
    if (p) buttons.push(['link', 'Edit the page', ctx.editorUrl(p.rel)]);
  }
  if (!d.can['health.fix']) foot.append(h('<p class="hint">Your role can read the report. Ask an editor or admin to fix issues.</p>'));
  else if (a.id !== latestId) foot.append(h('<p class="hint">This is an older audit. Open the latest report to fix issues.</p>'));
  for (const [kind, label, fn] of buttons) {
    const el = kind === 'link' ? h(`<a class="btn btn-ghost" href="${esc(fn)}"></a>`) : h(`<button class="btn ${kind === 'primary' ? 'btn-primary' : kind === 'ghost' ? 'btn-ghost' : ''}" type="button"></button>`);
    el.textContent = label;
    if (kind !== 'link') el.onclick = fn;
    foot.append(el);
  }
  // The recommended solution as code people can copy, when the check comes with one.
  const code = codeFor(i);
  if (code) {
    const c = h(`<div class="hl-code"><div class="hl-code__head"><span class="hint">Code to use</span><button class="btn btn-xs" type="button">Copy</button></div><pre></pre></div>`);
    c.querySelector('pre').textContent = code;
    c.querySelector('button').onclick = () => copyText(code).then(() => toast('Copied.', 'ok'));
    area.before(c);
  }
}

async function suggestion(area, a, i) {
  area.innerHTML = '<div class="hl-loading" role="status"><span class="hl-spin" aria-hidden="true"></span>Asking the AI…</div>';
  try {
    const s = await api('health/suggest', { method: 'POST', json: { auditId: a.id, key: i.key } });
    area.innerHTML = '';
    const box = h(`<section class="hl-suggest"><div class="hl-suggest__head"><h3>AI suggested fix</h3>${aiTag}</div><p></p>${s.steps.length ? '<ol></ol>' : ''}
      ${s.code ? '<div class="hl-code"><div class="hl-code__head"><span class="hint">Suggested code: check it before you use it</span><button class="btn btn-xs" type="button">Copy</button></div><pre></pre></div>' : ''}
      <p class="hint">Written by AI from this page. Words in [brackets] are for you to fill in.</p></section>`);
    box.querySelector('p').textContent = s.summary;
    const ol = box.querySelector('ol');
    if (ol) s.steps.forEach(t => { const li = document.createElement('li'); li.textContent = t; ol.append(li); });
    if (s.code) { box.querySelector('pre').textContent = s.code; box.querySelector('.hl-code button').onclick = () => copyText(s.code).then(() => toast('Copied.', 'ok')); }
    area.append(box);
  } catch (e) { area.innerHTML = ''; fail(e); }
}

// Ready-made snippets for checks fixed by hand.
function codeFor(i) {
  return ({
    'mobile.viewport': '<meta name="viewport" content="width=device-width, initial-scale=1">',
    'technical.charset': '<meta charset="utf-8">',
    'technical.doctype': '<!doctype html>',
    'seo.lang': '<html lang="en">',
    'technical.favicon': '<link rel="icon" href="/favicon.ico">',
    'security.hsts': 'Strict-Transport-Security: max-age=31536000; includeSubDomains',
    'security.headers': 'X-Content-Type-Options: nosniff\nReferrer-Policy: strict-origin-when-cross-origin\nX-Frame-Options: SAMEORIGIN\nPermissions-Policy: camera=(), microphone=(), geolocation=()',
    'ux.iframe-title': '<iframe title="[What the frame shows]" …></iframe>',
    'ux.img-alt': '<img src="…" alt="[What the picture shows]">',
    'mobile.font-size': 'font-size: max(16px, 1rem);',
    'mobile.tap-target': 'min-height: 44px; min-width: 44px;',
    'performance.img-lazy': '<img src="…" alt="…" loading="lazy" decoding="async">',
  })[i.check] || '';
}
