// Optimize with Claude: search (SEO), answer engines (AEO) and generative AI (GEO), for each page and for the whole site.
// Search & AI › Pages lists every page with its record; the editor's SEO panel opens the same form for the page being edited.
// Claude's fields are saved at once and applied when the site is published; people change any of them at any time.
import { api, esc, h, toast, fail, modal, confirmBox, pageAddress } from './common.js';

const TYPES = ['', 'WebPage', 'AboutPage', 'ContactPage', 'CollectionPage', 'ItemPage', 'ProfilePage', 'FAQPage', 'QAPage', 'Article', 'BlogPosting', 'NewsArticle', 'TechArticle', 'SearchResultsPage'];
const KIND_HINT = { SEO: 'Search engines', AEO: 'Answer engines', GEO: 'Generative AI' };
const money = n => (n ? ` · about $${n < 0.01 ? n.toFixed(4) : n.toFixed(2)}` : '');
const ago = iso => { if (!iso) return ''; const s = (Date.now() - new Date(iso).getTime()) / 1000; return s < 90 ? 'just now' : s < 5400 ? `${Math.round(s / 60)} min ago` : s < 129600 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} days ago`; };

export function statusOf(rec) {
  if (!rec || !Object.keys(rec).some(k => !['edited', 'ai', 'suggestions'].includes(k) && (Array.isArray(rec[k]) ? rec[k].length : rec[k]))) return { label: 'Not yet', cls: '' };
  const edited = (rec.edited || []).length;
  if (rec.ai) return { label: edited ? `Claude, ${edited} field${edited === 1 ? '' : 's'} changed by you` : 'Optimized by Claude', cls: 'badge-ok', when: rec.ai.time };
  return { label: 'Written by you', cls: 'badge-ok' };
}

// The form for one page's record. opts: { path, title, description (the page's own), ai (Claude can be used),
// html: () => the page as it is now in the editor (optional), onSaved(rec) }
export function pageForm(rec, opts) {
  rec = rec || {};
  const lines = a => (a || []).join('\n');
  const el = h(`<form class="opt-form">
    <div class="opt-bar">${opts.ai ? `<button type="button" class="btn btn-primary" data-opt>Optimize with Claude</button>` : '<p class="notice">Add your Claude API key in Settings › Advanced › Keys and connections to fill these in one click.</p>'}
      <span class="hint" data-state></span></div>
    <fieldset class="opt-group"><legend>SEO <span class="hint">what search results show</span></legend>
      <div class="field"><label for="o-title">Search title <span class="count" data-c="title"></span></label><input class="input" id="o-title" name="title" maxlength="90" placeholder="${esc(opts.title || '')}">
        <span class="hint">Replaces the page's title for search engines and shared links when set. 30–60 characters.</span></div>
      <div class="field"><label for="o-desc">Search description <span class="count" data-c="description"></span></label><textarea class="input" id="o-desc" name="description" rows="2" maxlength="200" placeholder="${esc(opts.description || '')}"></textarea>
        <span class="hint">Replaces the page's description when set. 110–160 characters.</span></div>
      <div class="field"><label for="o-kw">Keywords <span class="hint">one per line</span></label><textarea class="input" id="o-kw" name="keywords" rows="3"></textarea>
        <span class="hint">What people search for to find this page. Goes into the page's structured data.</span></div></fieldset>
    <fieldset class="opt-group"><legend>AEO <span class="hint">answers in Google's AI answers, ChatGPT, Perplexity</span></legend>
      <div class="field"><label for="o-sum">Direct answer (AI summary)</label><textarea class="input" id="o-sum" name="summary" rows="3" maxlength="600"></textarea>
        <span class="hint">40–80 words that answer what the page is about, quotable on their own. Used in llms.txt, the Markdown copy and the structured data.</span></div>
      <div class="field"><label>Questions this page answers</label><div class="opt-faq" data-faq></div><button type="button" class="btn btn-sm" data-addq>Add a question</button>
        <span class="hint">Go into the page's Markdown copy and llms-full.txt for AI agents. Not shown on the page and not marked up as FAQ data, because Google allows that only for questions visible on the page: add an FAQ block in the editor for that.</span></div>
      <div class="field"><label for="o-type">Page type</label><select class="input" id="o-type" name="type">${TYPES.map(t => `<option value="${t}">${t || 'Automatic (WebPage)'}</option>`).join('')}</select></div></fieldset>
    <fieldset class="opt-group"><legend>GEO <span class="hint">being quoted and cited by generative AI</span></legend>
      <div class="field"><label for="o-facts">Key facts <span class="hint">one per line</span></label><textarea class="input" id="o-facts" name="facts" rows="4"></textarea>
        <span class="hint">Short sentences that are true on their own, with the page's own figures. Lead the page's Markdown copy for agents.</span></div>
      <div class="field"><label for="o-about">Topics <span class="hint">one per line</span></label><textarea class="input" id="o-about" name="about" rows="2"></textarea>
        <span class="hint">The things the page is about: products, ideas, organizations. Added to its structured data.</span></div></fieldset>
    <details class="opt-group"><summary>Extra structured data (JSON-LD)</summary>
      <div class="field"><textarea class="input mono" name="jsonld" rows="6" placeholder='{"@type": "Product", "name": "…"}' aria-label="Extra structured data"></textarea></div></details>
    <div data-tips></div>
    <div class="row"><button class="btn btn-primary" data-save>Save</button><button type="button" class="btn" data-show>Show the structured data</button></div></form>`);
  const f = el;
  const faqBox = el.querySelector('[data-faq]');
  const addQ = (q = '', a = '') => {
    const row = h(`<div class="opt-q"><input class="input" placeholder="Question" aria-label="Question"><textarea class="input" rows="2" placeholder="Answer, from the page" aria-label="Answer"></textarea><button type="button" class="btn btn-ghost btn-sm" aria-label="Remove the question">✕</button></div>`);
    row.querySelector('input').value = q; row.querySelector('textarea').value = a;
    row.querySelector('button').onclick = () => row.remove();
    faqBox.append(row);
  };
  const counts = () => {
    for (const [name, lo, hi] of [['title', 30, 60], ['description', 110, 160]]) {
      const v = f[name].value || f[name].placeholder; const c = el.querySelector(`[data-c="${name}"]`);
      c.textContent = v ? `${v.length}` : ''; c.classList.toggle('over', !!v && (v.length > hi || v.length < lo));
    }
  };
  const tips = r => {
    const t = r.suggestions || [];
    el.querySelector('[data-tips]').innerHTML = t.length ? `<div class="opt-tips"><h3>What to change on the page</h3><p class="hint">Claude's suggestions for the page's own text. They are not applied: change the page in the editor.</p>
      ${t.map(x => `<div class="seo-tip"><strong><span class="badge" title="${esc(KIND_HINT[x.kind] || '')}">${esc(x.kind || 'SEO')}</span> ${esc(x.title)}</strong><span class="hint">${esc(x.text)}</span></div>`).join('')}</div>` : '';
  };
  const fill = r => {
    f.title.value = r.title || ''; f.description.value = r.description || ''; f.summary.value = r.summary || ''; f.type.value = r.type || '';
    f.keywords.value = lines(r.keywords); f.facts.value = lines(r.facts); f.about.value = lines(r.about); f.jsonld.value = r.jsonld || '';
    faqBox.innerHTML = ''; (r.faq || []).forEach(x => addQ(x.q, x.a));
    const st = statusOf(r);
    el.querySelector('[data-state]').textContent = st.label + (st.when ? ` · ${ago(st.when)}` : '');
    tips(r); counts();
  };
  const read = () => ({ path: opts.path, title: f.title.value, description: f.description.value, summary: f.summary.value, type: f.type.value, jsonld: f.jsonld.value,
    keywords: f.keywords.value, facts: f.facts.value, about: f.about.value,
    faq: [...faqBox.querySelectorAll('.opt-q')].map(r => ({ q: r.querySelector('input').value, a: r.querySelector('textarea').value })).filter(x => x.q.trim() && x.a.trim()) });
  fill(rec);
  f.title.oninput = f.description.oninput = counts;
  el.querySelector('[data-addq]').onclick = () => addQ();
  f.onsubmit = async e => {
    e.preventDefault();
    try { const r = await api('seo/page', { method: 'POST', json: read() }); rec = r.page; fill(rec); toast('Saved. It reaches the site when you next publish.', 'ok'); opts.onSaved && opts.onSaved(rec); }
    catch (err) { fail(err); }
  };
  const opt = el.querySelector('[data-opt]');
  if (opt) opt.onclick = async () => {
    const changed = (rec.edited || []).length;
    if (changed && !await confirmBox('Optimize this page again?', `Claude rewrites every field, including the ${changed} you changed (${rec.edited.join(', ')}).`, { ok: 'Optimize' })) return;
    opt.disabled = true; const label = opt.textContent; opt.textContent = 'Claude is reading the page…';
    try {
      const r = await api('seo/optimize/page', { method: 'POST', json: { path: opts.path, ...(opts.html ? { html: opts.html() } : {}) } });
      rec = r.page; fill(rec); toast('Optimized and saved' + money(r.cost) + '. Change anything you like.', 'ok'); opts.onSaved && opts.onSaved(rec);
    } catch (err) { fail(err); }
    finally { opt.disabled = false; opt.textContent = label; }
  };
  el.querySelector('[data-show]').onclick = async () => {
    const r = await api('seo/preview?path=' + encodeURIComponent(opts.path)).catch(fail);
    if (!r) return;
    modal({ title: 'Structured data added to this page', size: 'wide', body: r.jsonld ? `<pre class="pre seo-pre">${esc(JSON.stringify(r.jsonld, null, 2))}</pre>
      <p class="hint">Saved changes only. Check it with <a href="https://search.google.com/test/rich-results" target="_blank" rel="noopener">Google's Rich Results Test</a> once it is live.</p>` : '<p>Nothing is added: set the site address in Settings, or the page has its own.</p>' });
  };
  return el;
}

export function openPageForm(page, ai, onSaved, { html, run = false } = {}) {
  const form = pageForm(page.record, { path: page.path, title: page.title, description: page.description, ai, html, onSaved });
  const m = modal({ title: `Search & AI · ${pageAddress(page.path)}`, size: 'wide', body: form });
  const b = form.querySelector('[data-opt]');
  if (run && b) b.click();                       // one click: Claude writes and saves the fields, shown here to change
  return m;
}

// Search & AI › Pages: every page, one click for all of them, one click for each.
export async function pagesTab(body) {
  const d = await api('seo/pages');
  const notDone = () => d.pages.filter(p => !(p.record || {}).ai).length;
  const card = h(`<section class="card"><div class="card__head"><div><h2>Pages</h2>
      <p class="hint">For each page, Claude writes the search title and description (SEO), the direct answer and the questions it answers (AEO), and its key facts, topics and keywords (GEO), from the page's own words. They are applied when you publish; the page itself is not changed. Change any field at any time: optimizing every page again never overwrites what you changed.</p></div></div>
    <div class="card__body">
      ${d.ai ? `<div class="row opt-all"><button class="btn btn-primary" data-all="missing"></button><button class="btn" data-all="all">Optimize every page again</button><span class="hint">One Claude request per page.</span></div>` : '<p class="notice">Add your Claude API key in Settings › Advanced › Keys and connections to optimize pages in one click. You can still fill the fields in by hand.</p>'}
      <div class="opt-job" data-job hidden></div>
      <input class="input opt-filter" placeholder="Find a page" aria-label="Find a page" data-q></div>
    <table class="table"><thead><tr><th>Page</th><th>Search & AI</th><th></th></tr></thead><tbody data-rows></tbody></table></section>`);
  body.append(card);
  const rows = card.querySelector('[data-rows]'), q = card.querySelector('[data-q]');
  const label = () => { const b = card.querySelector('[data-all="missing"]'); if (b) { const n = notDone(); b.textContent = n ? `Optimize ${n} page${n === 1 ? '' : 's'} not done yet` : 'Every page is optimized'; b.disabled = !n; } };
  const draw = () => {
    const term = q.value.trim().toLowerCase();
    rows.innerHTML = '';
    for (const p of d.pages) {
      if (term && !(p.url + ' ' + p.title).toLowerCase().includes(term)) continue;
      const st = statusOf(p.record);
      const r = p.record || {};
      const tr = h(`<tr><td><div class="title">${esc(r.title || p.title || pageAddress(p.path))}</div><div class="hint mono">${esc(p.url)}</div></td>
        <td><span class="badge ${st.cls}">${esc(st.label)}</span>${st.when ? `<div class="hint">${esc(ago(st.when))}</div>` : ''}</td>
        <td class="actions">${d.ai ? '<button class="btn btn-sm" data-one>Optimize</button> ' : ''}<button class="btn btn-sm" data-edit>Edit</button></td></tr>`);
      tr.querySelector('[data-edit]').onclick = () => openPageForm(p, d.ai, rec => { p.record = rec; draw(); label(); });
      const one = tr.querySelector('[data-one]');
      if (one) one.onclick = async () => {
        if ((r.edited || []).length && !await confirmBox('Optimize this page again?', `Claude rewrites every field, including the ones you changed (${r.edited.join(', ')}).`, { ok: 'Optimize' })) return;
        one.disabled = true; one.textContent = 'Working…';
        try { const res = await api('seo/optimize/page', { method: 'POST', json: { path: p.path } }); p.record = res.page; toast(`Optimized ${p.url}${money(res.cost)}`, 'ok'); }
        catch (err) { fail(err); }
        draw(); label();
      };
      rows.append(tr);
    }
    if (!rows.children.length) rows.innerHTML = '<tr><td colspan="3" class="hint">No page matches.</td></tr>';
  };
  q.oninput = draw;
  draw(); label();
  const jobBox = card.querySelector('[data-job]');
  const follow = async id => {
    jobBox.hidden = false;
    card.querySelectorAll('[data-all]').forEach(b => { b.disabled = true; });
    for (;;) {
      const j = await api('jobs?id=' + encodeURIComponent(id)).catch(() => null);
      if (!j || j.state === 'gone') break;
      const pct = j.total ? Math.round(100 * j.done / j.total) : 0;
      jobBox.innerHTML = `<div class="pcl"><div class="pcl__top"><strong>${esc(j.state === 'running' ? 'Optimizing pages with Claude' : j.state === 'failed' ? 'Stopped' : 'Done')}</strong><span class="pcl__pct">${j.state === 'done' ? 100 : pct}%</span></div>
        <div class="pcl__bar"><span style="width:${j.state === 'done' ? 100 : pct}%"></span></div><p class="hint pcl__now">${esc(j.state === 'failed' ? j.error : j.message || '')}</p></div>`;
      if (j.state !== 'running') {
        const res = j.result || {};
        if (res.failed && res.failed.length) jobBox.insertAdjacentHTML('beforeend', `<details class="opt-failed"><summary>${res.failed.length} page${res.failed.length === 1 ? '' : 's'} could not be optimized</summary><ul>${res.failed.map(x => `<li class="hint">${esc(x)}</li>`).join('')}</ul></details>`);
        if (j.state === 'done') toast(`${res.ok || 0} page${res.ok === 1 ? '' : 's'} optimized${money(res.cost)}.`, 'ok');
        break;
      }
      await new Promise(r => setTimeout(r, 1500));
    }
    const fresh = await api('seo/pages').catch(() => null);
    if (fresh) { d.pages = fresh.pages; draw(); }
    card.querySelectorAll('[data-all]').forEach(b => { b.disabled = false; }); label();
  };
  card.querySelectorAll('[data-all]').forEach(b => {
    b.onclick = async () => {
      const all = b.dataset.all === 'all';
      const n = all ? d.pages.length : notDone();
      if (!await confirmBox(all ? 'Optimize every page again?' : `Optimize ${n} page${n === 1 ? '' : 's'}?`,
        `Claude reads each page and writes its fields: one request per page (${n}), billed to your Claude API key. ${all ? 'Fields you changed stay as they are.' : ''} It runs in the background: you can leave this screen.`, { ok: 'Optimize' })) return;
      try { const r = await api('seo/optimize/all', { method: 'POST', json: { mode: all ? 'all' : 'missing' } }); if (r.job) follow(r.job); else toast('Nothing to do.', 'ok'); }
      catch (err) { fail(err); }
    };
  });
}

// Search & AI › Site-wide: Claude writes the site's description, the organization's description, what the site is about and
// the llms.txt introduction, and saves them. onDone(result) redraws the tab with the new texts.
export function siteCard(seo, onDone) {
  const last = seo.siteAi || {};
  const card = h(`<section class="card opt-site"><div class="card__head"><div><h2>Optimize the site with Claude</h2>
      <p class="hint">Writes the site-wide texts search engines and AI assistants use: the default description, who runs the site, what the site is about, and the introduction of llms.txt. Saved at once; change any of them below.</p></div></div>
    <div class="card__body">${seo.ai ? '<div class="row"><button class="btn btn-primary" data-go>Optimize the site</button><button class="btn" data-undo hidden>Put back the texts from before</button><span class="hint" data-when></span></div>' : '<p class="notice">Add your Claude API key in Settings › Advanced › Keys and connections first.</p>'}
      <div data-tips></div><p class="hint">Each page has its own fields under <a href="/admin/seo/pages" data-pages>Pages</a>.</p></div></section>`);
  const tips = t => { card.querySelector('[data-tips]').innerHTML = (t || []).length ? `<div class="opt-tips"><h3>Site-wide suggestions</h3>${t.map(x => `<div class="seo-tip"><strong>${esc(x.title)}</strong><span class="hint">${esc(x.text)}</span></div>`).join('')}</div>` : ''; };
  tips(last.suggestions);
  const go = card.querySelector('[data-go]'), undo = card.querySelector('[data-undo]');
  if (card.querySelector('[data-when]') && last.time) card.querySelector('[data-when]').textContent = `Last done ${ago(last.time)}`;
  if (undo && last.before) undo.hidden = false;
  if (go) go.onclick = async () => {
    go.disabled = true; go.textContent = 'Claude is reading the site…';
    try { const r = await api('seo/optimize/site', { method: 'POST', json: {} }); toast('Site-wide texts written and saved' + money(r.cost) + '.', 'ok'); onDone && onDone(r); }
    catch (err) { fail(err); go.disabled = false; go.textContent = 'Optimize the site'; }
  };
  if (undo) undo.onclick = async () => {
    const b = last.before || {};
    try {
      await api('seo/settings', { method: 'POST', json: { site: { description: b.siteDescription || '', about: b.about || '' }, org: { ...seo.org, description: b.orgDescription || '' }, llms: { ...seo.llms, intro: b.llmsIntro || '' } } });
      toast('The texts from before are back.', 'ok'); onDone && onDone(null);
    } catch (err) { fail(err); }
  };
  return card;
}

// The one-click box of an editor (a page, a post, a glossary term). opts: { path: () => the page's file path, html: () => the
// page as it is in the editor, own: () => ({ title, description }) as written there }. load() reads the record again.
export function optimizeBox(opts) {
  let rec = null;
  const box = h(`<div class="opt-ed" hidden><div class="row"><button type="button" class="btn btn-sm btn-primary" data-run>Optimize with Claude</button><button type="button" class="btn btn-sm" data-edit>Edit fields</button></div>
    <span class="hint" data-st></span><p class="hint opt-ed__over" data-over hidden></p></div>`);
  const open = run => {
    const path = opts.path();
    if (!path || !rec) return toast('Give it a title and save it first.');
    openPageForm({ ...rec, path, ...opts.own() }, rec.ai, r => { rec.record = r; show(); }, { html: opts.html, run });
  };
  box.querySelector('[data-run]').onclick = () => open(true);
  box.querySelector('[data-edit]').onclick = () => open(false);
  function show() {
    box.hidden = !rec;
    if (!rec) return;
    const r = rec.record || {};
    box.querySelector('[data-run]').hidden = !rec.ai;
    box.querySelector('[data-st]').textContent = `Search, answers and AI (SEO, AEO, GEO): ${statusOf(r).label.replace(/^[A-Z](?!laude)/, x => x.toLowerCase())}.`;
    if (opts.onChange) opts.onChange(r);
    const over = box.querySelector('[data-over]');
    const parts = [r.title && `title "${r.title}"`, r.description && `description "${r.description}"`].filter(Boolean);
    over.hidden = !parts.length;
    over.textContent = parts.length ? `When published, search engines get the ${parts.join(' and the ')} instead of the fields below. Clear them in Edit fields to use the ones below.` : '';
  }
  const load = async () => {
    const path = opts.path();
    rec = path ? await api('seo/page?path=' + encodeURIComponent(path)).catch(() => null) : null;
    show();
  };
  return { el: box, load, open };
}
