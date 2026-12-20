// "Change with Claude": the one place for AI changes to a part of the page.
// Left: what to do (ideas in groups, combined; free text; scope; Keep; the site's voice). Right: the part as it is now,
// then 2 or 3 variations as live previews in the page's own theme (desktop or phone), each with Replace, Insert above,
// Insert below, Refine (a short thread) and Compare with the original. Runs of this session stay in a history.
// The server (features/ai.py, POST ai/variations) sanitises every variation and drops outside pictures and inline colours.
import { aboutHere } from '../common.js';
import { aiStatus } from '../ai.js';

const SVG = {
  layout: '<rect x="3" y="4" width="7" height="16" rx="1.5"/><rect x="14" y="4" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="6" rx="1.5"/>',
  style: '<circle cx="12" cy="12" r="9"/><circle cx="8" cy="10" r="1"/><circle cx="12" cy="7.5" r="1"/><circle cx="16" cy="10" r="1"/><path d="M12 21a2 2 0 0 1 0-4h2a3 3 0 0 0 3-3"/>',
  content: '<path d="M4 6h16M4 11h16M4 16h10"/>',
  conversion: '<path d="M4 17l6-6 4 4 6-6"/><path d="M14 9h6v6"/>',
  perspective: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>', desktop: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
  phone: '<rect x="7" y="3" width="10" height="18" rx="2"/><path d="M11 18h2"/>', check: '<path d="m5 12 5 5L20 7"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>', warn: '<path d="M12 3 2 20h20L12 3Z"/><path d="M12 10v4M12 17h.01"/>',
};
const svg = k => `<svg viewBox="0 0 24 24" aria-hidden="true">${SVG[k]}</svg>`;

// [id, label, what Claude is asked, ask: a word the person adds]
export const IDEAS = [
  { id: 'layout', label: 'Layout', icon: 'layout', items: [
    ['fresh', 'Fresh layout', 'Give the same content a fresh, modern layout.'],
    ['two-col', 'Two columns', 'Lay it out in two columns: the words on one side, the picture or the list on the other.'],
    ['pic-left', 'Picture left', 'Put the picture on the left and the words on the right.'],
    ['pic-right', 'Picture right', 'Put the words on the left and the picture on the right.'],
    ['cards', 'Three cards', 'Turn the points into a row of three cards, each with a title and a line.'],
    ['grid', 'Grid', 'Arrange the items in an even grid.'],
    ['centred', 'Centred', 'One centred column: centred heading and text, buttons under the text.'],
    ['split-hero', 'Split hero', 'Make it a split hero: a big headline, a line and the main button on one side, the picture on the other.'],
    ['timeline', 'Timeline', 'Show the points or steps as a timeline, in order.'],
    ['tabs', 'Tabs', 'Group the content under tab-like labels, each group shown below its label. No scripts.'],
    ['accordion', 'Accordion', 'Make it an accordion: one <details> with a <summary> per point.'],
  ] },
  { id: 'style', label: 'Style', icon: 'style', items: [
    ['dark', 'Dark band', 'Make it a dark band with strong contrast (data-lib-tone="dark" or the theme’s own dark section class).'],
    ['brand', 'Brand band', 'Make it a band in the brand colour (data-lib-tone="brand" or the theme’s own brand section class).'],
    ['space', 'More space', 'Give it more breathing room and a clearer reading order.'],
    ['tight', 'Tighter', 'Make it more compact: less empty space, the same content.'],
    ['big-head', 'Bigger headline', 'Make the headline the clear focus: bigger and bolder, with a short line under it.'],
    ['bg-pic', 'Background picture', 'Use a picture already in this part or the page as a background behind the words, with enough contrast. If there is none, leave a marked placeholder.'],
    ['bg-video', 'Background video', 'Use a video already on the page as a muted looping background. If there is none, leave a clearly marked placeholder for one.'],
    ['variant', 'Theme variant', 'Use one of the theme’s other section styles or a library backdrop (data-lib-bg) so it stands apart from its neighbours.'],
  ] },
  { id: 'content', label: 'Content', icon: 'content', items: [
    ['rewrite', 'Rewrite', 'Rewrite the words so they read better. Keep the meaning.', 'copy'],
    ['shorten', 'Shorten', 'Make the words about half as long, keeping what matters most.', 'copy'],
    ['expand', 'Expand', 'Make the words fuller and more specific, without inventing facts.', 'copy'],
    ['friendly', 'Friendlier', 'Rewrite the words in a warmer, friendlier tone.', 'copy'],
    ['formal', 'More formal', 'Rewrite the words in a more formal, professional tone.', 'copy'],
    ['clear', 'Clearer', 'Make the words plainer and easier to scan.', 'copy'],
    ['audience', 'For an audience…', 'Rewrite the words for this audience: ', 'copy', 'Who is it for? e.g. small shop owners'],
    ['translate', 'Translate…', 'Translate all the words into ', 'copy', 'Which language? e.g. German'],
  ] },
  { id: 'conversion', label: 'Conversion', icon: 'conversion', items: [
    ['cta', 'Add a call to action', 'Add a short call to action with one clear primary button at the end. Use a link already on the page for it.'],
    ['proof', 'Add proof', 'Add a place for proof (a customer quote, a result, logos) as clearly marked placeholders only. Never invent any.'],
    ['faq', 'Add an FAQ', 'Add three to five questions and answers people would ask here, answered only from what the page says; mark any answer you cannot give from it as a placeholder.'],
    ['form', 'Add a form', 'Add a short sign-up or contact form (name, email, one button) with labels on every field.'],
    ['urgency', 'Urgency without hype', 'Give people a calm, honest reason to act now. No fake deadlines, no invented numbers.'],
  ] },
  { id: 'perspective', label: 'Perspective', icon: 'perspective', note: 'A different angle on the same goal', items: [
    ['story', 'Story-led', 'Tell it as a short story: the situation, the turn, the result.'],
    ['problem', 'Problem and solution', 'Lead with the problem people have, then show how this solves it.'],
    ['proof-led', 'Proof-led', 'Lead with evidence (the facts already given; placeholders where proof is needed).'],
    ['compare', 'Comparison', 'Show it as a comparison: before and after, or this way and the usual way.'],
    ['minimal', 'Minimal', 'Strip it to the essentials: one message, one action, lots of space.'],
    ['bold', 'Bold', 'Make it bold and confident: big type, strong contrast, few words.'],
  ] },
];
const ALL = new Map(IDEAS.flatMap(g => g.items.map(([id, label, say, kind, ask]) => [id, { id, label, say, kind, ask, group: g.id }])));
const runs = [];                                          // this session's runs, newest first
let pricesCache = null;

export async function openRedesign(api, el, { scope: firstScope = 'part', guide = '' } = {}) {
  const { h, esc, toast, api: call } = api.ui;
  if (document.querySelector('.ai-x')) return;
  const back = document.activeElement;
  const status = await aiStatus();
  pricesCache = status.prices || pricesCache;
  const doc = api.doc, src = api.src;
  let scope = firstScope, picked = new Set(), asks = {}, device = 'desktop', busy = null, run = null, focusCard = null;

  // ---------------------------------------------------------------- what is changed
  const isPart = x => x && x.nodeType === 1 && x.hasAttribute('data-cms-e') && x !== doc.body;
  const sib = (x, dir) => { let s = x && x[dir]; while (s && (!isPart(s) || s.tagName === 'CMS-UI' || /^(SCRIPT|STYLE|TEMPLATE)$/.test(s.tagName))) s = s[dir]; return s; };
  const section = api.sectionOf ? api.sectionOf(el) : el;
  function targets(kind = scope) {
    if (kind === 'page') {
      const root = api.contentRoot ? api.contentRoot() : doc.querySelector('main') || doc.body;
      return [...root.children].filter(c => isPart(c) && c.tagName !== 'CMS-UI' && !c.closest('[data-part]') && !/^(SCRIPT|STYLE|TEMPLATE|HEADER|FOOTER|NAV)$/.test(c.tagName));
    }
    if (kind === 'near') return [sib(section, 'previousElementSibling'), section, sib(section, 'nextElementSibling')].filter(Boolean);
    return [el];
  }
  const htmlOf = els => els.map(x => api.cleanOuter(x)).join('\n');
  const scopeName = () => scope === 'page' ? 'The whole page' : scope === 'near' ? `${api.layerName(section)} and its neighbours` : api.layerName(el);

  // Things a person can lock: headings, buttons and links, pictures.
  function keepables() {
    const out = [], seen = new Set();
    for (const x of targets()) for (const n of [x, ...x.querySelectorAll('h1, h2, h3, h4, a[href], button, img')]) {
      let label = '', value = '';
      if (/^H[1-4]$/.test(n.tagName)) { value = n.textContent.replace(/\s+/g, ' ').trim(); label = `Heading “${value}”`; }
      else if (n.matches('a[href], button')) { const t = n.textContent.replace(/\s+/g, ' ').trim(); if (!t) continue; const href = n.getAttribute('href') || ''; value = href ? `${t} → ${api.unpreview(href)}` : t; label = `${n.tagName === 'A' ? 'Link' : 'Button'} “${t}”`; }
      else if (n.tagName === 'IMG') { const s2 = api.srcOf(n); const s = s2 ? s2.getAttribute('src') : ''; if (!s) continue; value = `picture ${s}${n.alt ? ` (alt: ${n.alt})` : ''}`; label = `Picture ${n.alt ? `“${n.alt}”` : s.split('/').pop()}`; }
      if (!value || seen.has(value)) continue;
      seen.add(value); out.push({ label, value });
      if (out.length >= 14) return out;
    }
    return out;
  }

  // ---------------------------------------------------------------- the theme, for Claude
  async function themeInfo() {
    const vars = new Map(), classes = new Map();
    for (const sheet of doc.styleSheets) {
      let rules; try { rules = sheet.cssRules; } catch (e) { continue; }
      for (const r of rules || []) {
        if (!r.selectorText || !/(^|,)\s*(:root|html|body)\s*(,|$)/.test(r.selectorText)) continue;
        for (const p of r.style) if (p.startsWith('--') && !/^--(cms|lb)-/.test(p) && vars.size < 90) vars.set(p, r.style.getPropertyValue(p).trim().slice(0, 60));
      }
    }
    for (const n of doc.body.querySelectorAll('[class]')) {
      if (n.closest('cms-ui')) continue;
      for (const c of n.classList) if (!/^cms-/.test(c)) { const v = classes.get(c) || { n: 0, tag: n.tagName.toLowerCase() }; v.n++; classes.set(c, v); }
    }
    const topClasses = [...classes].sort((a, b) => b[1].n - a[1].n).slice(0, 90).map(([c, v]) => `${v.tag}.${c}`).join(' ');
    let kit = null; try { kit = await call('design/themekit'); } catch (e) { /* the library guide is enough */ }
    const lines = [`CSS variables of the theme (use them through classes, never as inline colours): ${[...vars].map(([k, v]) => `${k}: ${v}`).join('; ')}`,
      `Classes used on this page (tag.class, most used first): ${topClasses}`];
    if (kit && kit.buttons) lines.push(`The theme's button classes: primary "${kit.buttons.primary || ''}", secondary "${kit.buttons.secondary || ''}".`);
    if (kit && kit.input) lines.push(`The theme's form field classes: ${JSON.stringify(kit.input).slice(0, 300)}`);
    if (guide) lines.push(guide);
    return lines.join('\n');
  }
  function voice() {
    const title = (src.title || '').trim();
    const site = (src.querySelector('meta[property="og:site_name"]') || {}).content || (title.split(/\s[|·–—-]\s/).pop() || '');
    const own = new Set(targets());
    const words = [...doc.body.querySelectorAll('main p, main h2, main li')].filter(n => ![...own].some(o => o.contains(n))).map(n => n.textContent.replace(/\s+/g, ' ').trim()).filter(t => t.length > 30).join(' ').slice(0, 1200);
    return `Site: ${site}\nPage title: ${title}\nA sample of the site's own words, for its voice (do not copy them in): ${words}`;
  }
  const pageContext = () => {
    const desc = (src.querySelector('meta[name="description"]') || {}).content || '';
    const lang = src.documentElement.lang || '';
    return `Page: ${api.pageAddress(api.page)}${desc ? `\nPage description: ${desc}` : ''}${lang ? `\nLanguage: ${lang} (write in it)` : ''}\nWhat is selected: ${scopeName()}`;
  };

  // ---------------------------------------------------------------- the dialog
  const box = h(`<div class="ai-x" role="dialog" aria-modal="true" aria-labelledby="aiXTitle">
    <div class="ai-x__panel">
      <header class="ai-x__head">
        <span class="ai-x__mark" aria-hidden="true">${svg('spark')}</span>
        <div class="ai-x__titles"><h2 id="aiXTitle">Change with Claude</h2><span class="ai-x__target"></span></div>
        <button type="button" class="ai-x__icon" data-x="close" aria-label="Close (Esc)" title="Close (Esc)">${svg('close')}</button>
      </header>
      <div class="ai-x__cols">
        <section class="ai-x__left" aria-label="What to do">
          <div class="ai-x__setup" hidden></div>
          <div class="ai-x__block"><div class="ai-x__label" id="aiXScopeL">Change</div>
            <div class="ai-x__seg" role="radiogroup" aria-labelledby="aiXScopeL">
              <button type="button" role="radio" data-scope="part">This part</button>
              <button type="button" role="radio" data-scope="near" title="This part with the parts above and below it">+ Neighbours</button>
              <button type="button" role="radio" data-scope="page">Whole page</button></div></div>
          <div class="ai-x__ideas"></div>
          <div class="ai-x__block"><label class="ai-x__label" for="aiXAsk">Describe what you want</label>
            <textarea id="aiXAsk" class="input ai-x__ask" rows="3" placeholder="e.g. “make it feel calmer and put the button first”"></textarea></div>
          <details class="ai-x__keep"><summary><span class="ai-x__label">${svg('lock')}Keep word for word</span><span class="ai-x__keep-n"></span></summary><div class="ai-x__keep-list"></div></details>
          <label class="ai-x__check"><input type="checkbox" checked data-voice> Use the site’s voice <span class="ai-x__hint">(page title, site name, a sample of its words)</span></label>
          <div class="ai-x__block ai-x__count"><span class="ai-x__label">Variations</span>
            <span class="ai-x__seg ai-x__seg--sm" role="radiogroup" aria-label="How many variations"><button type="button" role="radio" data-count="2">2</button><button type="button" role="radio" data-count="3" aria-checked="true">3</button></span></div>
          <div class="ai-x__plan" aria-live="polite"></div>
        </section>
        <section class="ai-x__right" aria-label="Previews">
          <div class="ai-x__bar">
            <strong class="ai-x__bar-title">Now</strong>
            <select class="input ai-x__runs" aria-label="Earlier runs" hidden></select>
            <span class="ai-x__grow"></span>
            <span class="ai-x__seg ai-x__seg--sm" role="radiogroup" aria-label="Preview width">
              <button type="button" role="radio" data-dev="desktop" title="Desktop">${svg('desktop')}<span>Desktop</span></button>
              <button type="button" role="radio" data-dev="phone" title="Phone">${svg('phone')}<span>Phone</span></button></span>
          </div>
          <div class="ai-x__progress" hidden><div class="ai-x__progress-bar"><i></i></div><span class="ai-x__progress-text"></span><button type="button" class="btn btn-sm" data-x="cancel">Cancel</button></div>
          <div class="ai-x__cards"></div>
        </section>
      </div>
      <footer class="ai-x__foot">
        <span class="ai-x__cost"></span>
        <span class="ai-x__grow"></span>
        <button type="button" class="btn" data-x="close">Cancel</button>
        <button type="button" class="btn btn-primary" data-x="go">${svg('spark')}<span>Generate</span> <kbd>⌘↵</kbd></button>
      </footer>
    </div></div>`);
  const $ = s => box.querySelector(s);
  const ask = $('#aiXAsk'), goBtn = $('[data-x="go"]');
  document.body.append(box);
  document.documentElement.classList.add('ai-x-open');

  // ideas
  const ideasBox = $('.ai-x__ideas');
  for (const g of IDEAS) {
    const grp = h(`<div class="ai-x__group" role="group" aria-labelledby="aiXg-${g.id}"><div class="ai-x__gtitle" id="aiXg-${g.id}">${svg(g.icon)}<span>${esc(g.label)}</span>${g.note ? `<small>${esc(g.note)}</small>` : ''}</div><div class="ai-x__chips"></div><div class="ai-x__asks"></div></div>`);
    for (const [id, label] of g.items) {
      const b = h(`<button type="button" class="ai-x__chip" aria-pressed="false" data-idea="${id}">${esc(label)}</button>`);
      b.onclick = () => toggle(id);
      grp.querySelector('.ai-x__chips').append(b);
    }
    ideasBox.append(grp);
  }
  function toggle(id) {
    const it = ALL.get(id);
    if (picked.has(id)) { picked.delete(id); delete asks[id]; }
    else { picked.add(id); if (it.ask) asks[id] = ''; }
    drawIdeas(); drawPlan();
    if (picked.has(id) && it.ask) box.querySelector(`[data-ask="${id}"]`)?.focus();
  }
  function drawIdeas() {
    box.querySelectorAll('[data-idea]').forEach(b => {
      const on = picked.has(b.dataset.idea), it = ALL.get(b.dataset.idea);
      b.setAttribute('aria-pressed', String(on));
      b.textContent = it.label;
    });
    for (const g of box.querySelectorAll('.ai-x__group')) {             // the word an idea needs, asked in place
      const holder = g.querySelector('.ai-x__asks');
      const want = [...g.querySelectorAll('[data-idea]')].map(b => ALL.get(b.dataset.idea)).filter(it => it.ask && picked.has(it.id));
      [...holder.children].forEach(r => { if (!want.some(it => it.id === r.dataset.for)) r.remove(); });
      for (const it of want) {
        if (holder.querySelector(`[data-for="${it.id}"]`)) continue;
        const row = h(`<label class="ai-x__askrow" data-for="${it.id}"><span>${esc(it.label.replace('…', ''))}</span><input class="input" type="text" data-ask="${it.id}" placeholder="${esc(it.ask)}"></label>`);
        row.querySelector('input').oninput = e => { asks[it.id] = e.target.value.trim(); drawPlan(); };
        holder.append(row);
      }
    }
  }
  const instruction = () => {
    const parts = [...picked].filter(id => !ALL.get(id).ask || asks[id]).map(id => { const it = ALL.get(id); return it.say + (asks[id] ? `${asks[id]}.` : ''); });
    const free = ask.value.trim();
    if (free) parts.push(free);
    if (!parts.length) parts.push('Give the same content a fresh, modern layout.');
    const copy = [...picked].some(id => ALL.get(id).kind === 'copy') || /\b(rewrite|copy|words?|translate|tone)\b/i.test(free);
    if (!copy) parts.push('Keep the words as they are; change the design.');
    return parts.join('\n');
  };
  function drawPlan() {
    const bits = [...picked].map(id => { const it = ALL.get(id); return it.label.replace('…', '') + (asks[id] ? `: ${asks[id]}` : ''); });
    if (ask.value.trim()) bits.push(`“${ask.value.trim().slice(0, 80)}${ask.value.trim().length > 80 ? '…' : ''}”`);
    const n = keepList().length;
    $('.ai-x__plan').innerHTML = `<span class="ai-x__label">Claude will</span><p>${bits.length ? bits.map(esc).join(' · ') : 'Give it a fresh layout, same words'}${n ? ` · keep ${n} item${n > 1 ? 's' : ''} word for word` : ''} · ${count()} variations of ${esc(scopeName().toLowerCase().startsWith('the whole') ? 'the whole page' : scopeName())}.</p>`;
    drawCost();
  }
  ask.addEventListener('input', drawPlan);

  // scope, count, keep, device
  const count = () => +($('[data-count][aria-checked="true"]') || { dataset: { count: 3 } }).dataset.count;
  box.querySelectorAll('[data-count]').forEach(b => { b.onclick = () => { box.querySelectorAll('[data-count]').forEach(x => x.setAttribute('aria-checked', String(x === b))); drawPlan(); }; });
  function setScope(s) {
    scope = s;
    box.querySelectorAll('[data-scope]').forEach(b => b.setAttribute('aria-checked', String(b.dataset.scope === s)));
    const near = targets('near').length > 1;
    $('[data-scope="near"]').disabled = !near;
    $('.ai-x__target').textContent = scopeName();
    drawKeep(); drawPlan();
    if (!run) drawOriginal();
  }
  box.querySelectorAll('[data-scope]').forEach(b => { b.onclick = () => setScope(b.dataset.scope); });
  let keeps = [];
  function drawKeep() {
    keeps = keepables();
    const list = $('.ai-x__keep-list');
    list.innerHTML = keeps.length ? '' : '<p class="ai-x__hint">Nothing to lock in this part.</p>';
    keeps.forEach((k, i) => {
      const row = h(`<label class="ai-x__check"><input type="checkbox" data-keep="${i}"> <span></span></label>`);
      row.querySelector('span').textContent = k.label;
      row.querySelector('input').onchange = drawPlan;
      list.append(row);
    });
  }
  const keepList = () => [...box.querySelectorAll('[data-keep]:checked')].map(i => keeps[+i.dataset.keep].value);
  box.querySelector('.ai-x__keep').addEventListener('toggle', drawPlan);
  box.querySelectorAll('[data-dev]').forEach(b => { b.onclick = () => { device = b.dataset.dev; box.querySelectorAll('[data-dev]').forEach(x => x.setAttribute('aria-checked', String(x === b))); box.classList.toggle('is-phone', device === 'phone'); box.querySelectorAll('.ai-x__frame').forEach(fitFrame); }; });
  $('[data-dev="desktop"]').setAttribute('aria-checked', 'true');

  // ---------------------------------------------------------------- live previews in the page's own theme
  const dir = api.page.includes('/') ? api.page.slice(0, api.page.lastIndexOf('/') + 1) : '';
  const headHtml = () => [...doc.head.querySelectorAll('link[rel~="stylesheet"], style')].filter(n => n.id !== 'cms-reveal').map(n => n.outerHTML).join('\n');
  function previewDoc(html) {
    return `<!doctype html><html lang="${esc(src.documentElement.lang || 'en')}" class="${esc(doc.documentElement.className.replace(/cms-[\w-]+/g, ''))}"><head><meta charset="utf-8"><base href="${esc(api.prefix + dir)}">
      ${headHtml()}<link rel="stylesheet" href="/admin/design/library.css"><style>html,body{margin:0!important}body{overflow:hidden}[contenteditable]{outline:none}</style></head>
      <body class="${esc(doc.body.className)}"><main>${html}</main></body></html>`;
  }
  function frameFor(html, label) {
    const wrap = h(`<div class="ai-x__frame"><iframe title="${esc(label)}" sandbox="allow-same-origin" loading="lazy" tabindex="-1"></iframe></div>`);
    const f = wrap.firstElementChild;
    f.srcdoc = previewDoc(api.unpreview ? html : html);
    f.addEventListener('load', () => { setTimeout(() => fitFrame(wrap), 60); try { f.contentDocument.fonts.ready.then(() => fitFrame(wrap)); } catch (e) { /* fine */ } });
    wrap._set = h2 => { f.srcdoc = previewDoc(h2); };
    return wrap;
  }
  function fitFrame(wrap) {
    const f = wrap.querySelector('iframe');
    const W = device === 'phone' ? 390 : 1280;
    f.style.width = W + 'px';
    let H = 300;
    try { H = Math.max(f.contentDocument.documentElement.scrollHeight, f.contentDocument.body.scrollHeight, 120); } catch (e) { /* fine */ }
    f.style.height = H + 'px';
    const avail = wrap.clientWidth || 300;
    const scale = Math.min(1, avail / W);
    f.style.transform = `scale(${scale})`;
    wrap.style.height = Math.round(H * scale) + 'px';
  }
  const ro = new ResizeObserver(() => box.querySelectorAll('.ai-x__frame').forEach(fitFrame));
  ro.observe($('.ai-x__cards'));

  const cards = $('.ai-x__cards');
  function drawOriginal() {
    cards.innerHTML = '';
    cards.classList.remove('is-results');
    $('.ai-x__bar-title').textContent = 'Now';
    const c = h(`<article class="ai-x__card ai-x__card--now"><div class="ai-x__card-head"><strong>${esc(scopeName())}</strong><span class="ai-x__hint">as it is on the page</span></div></article>`);
    c.append(frameFor(htmlOf(targets()), 'The part as it is now'));
    cards.append(c);
    if (!status.configured) return;
    cards.append(h(`<p class="ai-x__empty">${svg('spark')}<span>Pick one or more ideas, or describe what you want, then <strong>Generate</strong>. Claude makes ${count()} variations in your theme; nothing changes on the page until you choose one.</span></p>`));
  }
  function drawRun(r) {
    run = r;
    cards.innerHTML = '';
    cards.classList.add('is-results');
    $('.ai-x__bar-title').textContent = `${r.variations.length} variation${r.variations.length > 1 ? 's' : ''}`;
    r.variations.forEach((v, i) => cards.append(card(r, v, i)));
    drawRuns();
  }
  function card(r, v, i) {
    v.versions = v.versions || [{ html: v.html, note: 'First version' }];
    v.at = v.at ?? 0;
    const c = h(`<article class="ai-x__card" tabindex="-1" aria-label="Variation ${i + 1}">
      <div class="ai-x__card-head"><span class="ai-x__num">${i + 1}</span><div class="ai-x__card-titles"><strong></strong><span class="ai-x__hint"></span></div>
        <span class="ai-x__card-tools"><button type="button" class="ai-x__ghost" data-c="compare" aria-pressed="false" title="Show the original in this frame">Compare</button>
        <button type="button" class="ai-x__ghost" data-c="refine" aria-expanded="false" title="Ask for changes to this one">Refine</button>
        <button type="button" class="ai-x__ghost" data-c="again" title="Try again: another take on this variation" aria-label="Try again">↻</button></span></div>
      <div class="ai-x__warn" hidden></div>
      <div class="ai-x__card-frame"></div>
      <div class="ai-x__thread" hidden><ol class="ai-x__versions"></ol>
        <form class="ai-x__refine"><input class="input" type="text" placeholder="Refine this one, e.g. “make the heading shorter”" aria-label="Refine this variation"><button class="btn btn-sm">Refine</button></form></div>
      <div class="ai-x__card-actions">
        <button type="button" class="btn btn-primary btn-sm" data-c="replace">Replace</button>
        <button type="button" class="btn btn-sm" data-c="above">Insert above</button>
        <button type="button" class="btn btn-sm" data-c="below">Insert below</button>
      </div></article>`);
    c.querySelector('strong').textContent = v.title;
    c.querySelector('.ai-x__hint').textContent = v.summary || '';
    const frame = frameFor(v.versions[v.at].html, `Variation ${i + 1}: ${v.title}`);
    c.querySelector('.ai-x__card-frame').append(frame);
    frame.title = 'Click to see it larger';
    frame.onclick = () => { c.classList.toggle('is-wide'); setTimeout(() => fitFrame(frame), 30); };
    const current = () => v.versions[v.at].html;
    const missing = () => r.keep.filter(k => !current().replace(/\s+/g, ' ').includes(k.split(' → ')[0].replace(/^picture /, '').replace(/ \(alt:.*$/, '')));
    const warn = () => { const m = missing(); const w = c.querySelector('.ai-x__warn'); w.hidden = !m.length; w.innerHTML = m.length ? `${svg('warn')}<span>Changed ${m.length} item${m.length > 1 ? 's' : ''} you asked to keep: ${esc(m.slice(0, 2).join('; '))}</span>` : ''; };
    warn();
    const versions = () => {
      const ol = c.querySelector('.ai-x__versions');
      ol.innerHTML = '';
      v.versions.forEach((ver, k) => {
        const li = h(`<li><button type="button" class="ai-x__ver${k === v.at ? ' is-on' : ''}"><b>v${k + 1}</b><span></span></button></li>`);
        li.querySelector('span').textContent = ver.note;
        li.querySelector('button').onclick = () => { v.at = k; frame._set(current()); versions(); warn(); };
        ol.append(li);
      });
    };
    versions();
    c.querySelector('[data-c="compare"]').onclick = e => {
      const on = e.currentTarget.getAttribute('aria-pressed') !== 'true';
      e.currentTarget.setAttribute('aria-pressed', String(on));
      e.currentTarget.textContent = on ? 'Showing the original' : 'Compare';
      frame._set(on ? r.original : current());
    };
    c.querySelector('[data-c="refine"]').onclick = e => {
      const t = c.querySelector('.ai-x__thread'), open = t.hidden;
      t.hidden = !open; e.currentTarget.setAttribute('aria-expanded', String(open));
      if (open) t.querySelector('input').focus();
    };
    const more = async (instr, note) => {
      const res = await generate({ instruction: instr, html: current(), count: 1, refine: true });
      if (!res) return;
      v.versions.push({ html: res.variations[0].html, note });
      v.at = v.versions.length - 1;
      frame._set(current()); versions(); warn();
      c.querySelector('.ai-x__thread').hidden = false;
      c.querySelector('[data-c="refine"]').setAttribute('aria-expanded', 'true');
    };
    c.querySelector('.ai-x__refine').onsubmit = e => {
      e.preventDefault();
      const inp = e.currentTarget.querySelector('input'), say = inp.value.trim();
      if (!say) { inp.focus(); return; }
      inp.value = '';
      more(`${say}\nChange only what this asks for; keep the rest of this design and its words.`, say);
    };
    c.querySelector('[data-c="again"]').onclick = () => more(`${r.instruction}\nGive a clearly different take from this one.`, 'Another take');
    const apply = where => {
      try {
        const els = r.ids.map(id => api.viewOf(id)).filter(Boolean);
        if (!els.length) throw new Error('That part is no longer on the page. Close this and select it again.');
        let html = current();
        if (where === 'replace' && els.length === 1) {
          const keepStyle = els[0].getAttribute('data-cms-style');
          if (keepStyle) { const t = document.createElement('template'); t.innerHTML = html; const root = t.content.firstElementChild; if (root && t.content.children.length === 1 && !root.hasAttribute('data-cms-style')) { root.setAttribute('data-cms-style', keepStyle); html = root.outerHTML; } }
          api.replaceBlock(els[0], html);
        } else if (where === 'replace') api.replaceParts(els, html);
        else api.insertNear(where === 'above' ? els[0] : els[els.length - 1], html, where === 'above' ? 'before' : 'after');
        close();
        toast(where === 'replace' ? 'Replaced. Undo with ⌘Z.' : `Added ${where} it. Undo with ⌘Z.`, 'ok');
      } catch (err) { toast(err.message, 'error'); }
    };
    c.querySelector('[data-c="replace"]').onclick = () => apply('replace');
    c.querySelector('[data-c="above"]').onclick = () => apply('above');
    c.querySelector('[data-c="below"]').onclick = () => apply('below');
    return c;
  }
  function drawRuns() {
    const sel = $('.ai-x__runs');
    sel.innerHTML = runs.map((r, i) => `<option value="${i}"${r === run ? ' selected' : ''}>Run ${runs.length - i} · ${esc(r.time)} · ${esc(r.label.slice(0, 32))} · ${esc(r.scopeName.slice(0, 30))}</option>`).join('');
    sel.hidden = !runs.length || (runs.length < 2 && run === runs[0]);
    if (!run) sel.insertAdjacentHTML('afterbegin', '<option value="" selected>Earlier runs…</option>');
    sel.onchange = () => { if (sel.value !== '') drawRun(runs[+sel.value]); };
  }

  // ---------------------------------------------------------------- cost and progress
  const price = () => { const m = status.model || ''; const p = pricesCache && (pricesCache[m] || Object.entries(pricesCache).find(([k]) => m.startsWith(k))?.[1]); return p || null; };
  function estimate(n = count()) {
    const inChars = htmlOf(targets()).length + 9000;               // the theme and the rules
    const tin = Math.round(inChars / 3.6), tout = Math.round(htmlOf(targets()).length / 3.2 * n * 1.15 + 300);
    const p = price();
    return { tin, tout, usd: p ? (tin * p[0] + tout * p[1]) / 1e6 : null };
  }
  const money = n => (n < 0.01 ? 'under $0.01' : `about $${n.toFixed(n < 1 ? 2 : 2)}`);
  function drawCost(used) {
    const el2 = $('.ai-x__cost');
    if (!status.configured) { el2.textContent = ''; return; }
    if (used) { el2.textContent = `Last run: ${(used.usage.input_tokens || 0).toLocaleString()} tokens in, ${(used.usage.output_tokens || 0).toLocaleString()} out${used.cost != null ? ` · ${money(used.cost)}` : ''} · ${used.model}`; return; }
    const e = estimate();
    el2.textContent = `One request to ${status.model || 'Claude'} · roughly ${(e.tin + e.tout).toLocaleString()} tokens${e.usd != null ? ` · ${money(e.usd)}` : ''}`;
  }
  async function generate({ instruction: instr, html, count: n, refine = false }) {
    if (busy) return null;
    if (!status.configured) { toast('Claude isn’t set up yet', 'error'); return null; }
    const ctrl = new AbortController();
    busy = ctrl;
    box.classList.add('is-busy');
    goBtn.disabled = true;
    const prog = $('.ai-x__progress'), text = $('.ai-x__progress-text');
    prog.hidden = false;
    const t0 = Date.now(), e = estimate(n);
    const tick = () => { const s = Math.round((Date.now() - t0) / 1000); text.textContent = `${s < 3 ? 'Reading your theme and the part…' : refine ? 'Claude is refining it…' : `Claude is designing ${n} variation${n > 1 ? 's' : ''}…`} ${s}s · usually 20 to 60 seconds${e.usd != null ? ` · ${money(e.usd)}` : ''}`; prog.style.setProperty('--p', Math.min(92, 8 + s * 1.6) + '%'); };
    tick();
    const timer = setInterval(tick, 1000);
    try {
      const theme = await themeInfo();
      const context = `${pageContext()}${$('[data-voice]').checked ? '\n\n' + voice() : ''}`;
      const res = await fetch('/admin/api/ai/variations', { method: 'POST', signal: ctrl.signal, credentials: 'same-origin',
        headers: { 'content-type': 'application/json', 'X-CMS': '1' }, body: JSON.stringify({ ...aboutHere(), instruction: instr, html, count: n, keep: keepList(), theme, context }) });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) { if (data.setup) showSetup(); throw new Error(data.error || `Claude could not answer (${res.status})`); }
      drawCost(data);
      return data;
    } catch (err) {
      if (err.name === 'AbortError') toast('Stopped. Nothing was changed.');
      else toast(err.message, 'error');
      return null;
    } finally {
      clearInterval(timer);
      busy = null;
      box.classList.remove('is-busy');
      goBtn.disabled = !status.configured;
      prog.hidden = true;
    }
  }
  async function go() {
    const instr = instruction();
    const els = targets();
    const original = htmlOf(els);
    const data = await generate({ instruction: instr, html: original, count: count() });
    if (!data) return;
    const label = [...picked].map(id => ALL.get(id).label.replace('…', '')).concat(ask.value.trim() ? [ask.value.trim()] : []).join(' + ') || 'Fresh layout';
    const r = { label, time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }), instruction: instr, ids: els.map(x => x.getAttribute('data-cms-e')), scopeName: scopeName(), original, keep: keepList(), variations: data.variations };
    runs.unshift(r);
    if (runs.length > 8) runs.pop();
    drawRun(r);
    cards.querySelector('.ai-x__card')?.focus({ preventScroll: true });
  }
  goBtn.onclick = go;

  // ---------------------------------------------------------------- not set up
  function showSetup() {
    const n = $('.ai-x__setup');
    n.hidden = false;
    n.innerHTML = `<p><strong>Claude isn’t set up yet.</strong> Add your Claude API key in Settings → Advanced → Keys and connections.</p><a class="btn btn-sm" href="/admin/settings/advanced" target="_blank" rel="noopener">Open Settings</a>`;
    box.classList.add('is-off');
    box.querySelectorAll('.ai-x__chip, .ai-x__ask, [data-x="go"]').forEach(b => { b.disabled = true; b.title = 'Set up Claude in Settings to use this'; });
    goBtn.disabled = true;
  }
  if (!status.configured) showSetup();

  // ---------------------------------------------------------------- keyboard, closing
  function close() {
    if (busy) busy.abort();
    ro.disconnect();
    box.remove();
    document.documentElement.classList.remove('ai-x-open');
    document.removeEventListener('keydown', onKey, true);
    if (back && back.isConnected) back.focus({ preventScroll: true });
  }
  function onKey(e) {
    if (!box.isConnected) return;
    if (e.key === 'Escape') {
      if (document.querySelector('.modal-back')) return;
      e.preventDefault(); e.stopPropagation();
      if (busy) { busy.abort(); return; }
      close(); return;
    }
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); e.stopPropagation(); if (!busy && status.configured) go(); return; }
    if (e.key === 'Tab') {                                   // focus stays in the dialog
      const f = [...box.querySelectorAll('button:not(:disabled), input:not(:disabled), textarea:not(:disabled), select:not([hidden]), summary, a[href], [tabindex="0"]')].filter(x => x.offsetParent !== null);
      if (!f.length) return;
      const i = f.indexOf(document.activeElement);
      if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
    }
  }
  document.addEventListener('keydown', onKey, true);
  box.querySelectorAll('[data-x="close"]').forEach(b => { b.onclick = close; });
  $('[data-x="cancel"]').onclick = () => busy && busy.abort();
  box.addEventListener('mousedown', e => { if (e.target === box && !busy) close(); });

  setScope(scope);
  const here = targets().map(x => x.getAttribute('data-cms-e'));
  const last = runs.find(r => r.ids.some(id => here.includes(id)));
  if (last) drawRun(last); else drawRuns();
  (status.configured ? (box.querySelector('.ai-x__chip') || ask) : box.querySelector('.ai-x__setup a')).focus();
  return { close };
}
