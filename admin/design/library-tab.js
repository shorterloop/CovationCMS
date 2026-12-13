// "Our components" (/admin/blocks/library?cat=heroes&q=…): every ready-made component, by type, drawn live with
// the applied template's colours, fonts, buttons and fields. Each one can be added to a page, saved to the team's
// blocks after changing its words, or (headers and mega menus) opened in the mega menu builder.
import { api, go, where, setParams, esc, h, toast, fail, modal, copyText } from '../common.js';
import { pickMedia } from '../media.js';
import { CATEGORIES, BLOCKS, searchBlocks } from './blocks.js';
import { ICON } from './lib/kit.js';
import { libContext, libDoc, scaledFrame, htmlOutOf, makeEditable, DEVICES, fitFrame } from './preview.js';
import { addToPage, saveToBlocks } from './place.js';

export { megaMenuPage } from './megamenu.js';
export { heroPage } from './herobuilder.js';

const svg = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name] || ''}</svg>`;
const RENDER = { desktop: { section: [1280, 800], nav: [1280, 800], small: [520, 325] }, phone: { section: [390, 720], nav: [390, 720], small: [390, 720] } };
const PER_CAT_IN_ALL = 3;
const catOf = id => CATEGORIES.find(c => c.id === id);
const count = id => BLOCKS.filter(b => b.cat === id).length;

export async function libraryTab(body, { can = () => true } = {}) {
  const params = where().params;
  let cat = catOf(params.get('cat')) ? params.get('cat') : 'all';
  let q = params.get('q') || '';
  let device = localStorage.getItem('cms-lib-device') === 'phone' ? 'phone' : 'desktop';

  // the tab's own address, so a link to it (or a reload) comes back here: /admin/blocks/library?cat=…
  if (where().rest[0] !== 'library') history.replaceState(null, '', '/admin/blocks/library' + location.search);
  body.innerHTML = '';
  const root = h(`<div class="lt">
    <div class="lt-top">
      <label class="lt-search">${svg('search')}<input class="input" type="search" placeholder="Search ${BLOCKS.length} components: hero, pricing, mega menu, dropdown…" aria-label="Search the components" value="${esc(q)}"></label>
      <div class="lt-seg" role="group" aria-label="Show previews as">
        <button type="button" data-dev="desktop">${svg('monitor')}<span>Desktop</span></button><button type="button" data-dev="phone">${svg('phone')}<span>Phone</span></button>
      </div>
      <a class="btn lt-build-hero" href="/admin/blocks/hero">${svg('spark')}<span>Build a hero</span></a>
      <a class="btn btn-primary lt-build" href="/admin/blocks/mega-menu">${svg('grid')}<span>Build a mega menu</span></a>
    </div>
    <div class="lt-body">
      <nav class="lt-rail" aria-label="Kinds of component"></nav>
      <div class="lt-main"></div>
    </div>
  </div>`);
  body.append(root);
  const rail = root.querySelector('.lt-rail'), main = root.querySelector('.lt-main'), search = root.querySelector('input[type=search]');
  root.querySelector('.lt-build').onclick = e => { e.preventDefault(); go('/admin/blocks/mega-menu'); };
  root.querySelector('.lt-build-hero').onclick = e => { e.preventDefault(); go('/admin/blocks/hero'); };

  // the rail: every kind with how many there are
  rail.innerHTML = `<a class="lt-rail__item" href="/admin/blocks/library" data-cat="all">${svg('grid')}<span>All components</span><b>${BLOCKS.length}</b></a>` +
    CATEGORIES.map(c => `<a class="lt-rail__item" href="/admin/blocks/library?cat=${c.id}" data-cat="${c.id}">${svg(c.icon)}<span>${esc(c.label)}</span><b>${count(c.id)}</b></a>`).join('');
  rail.addEventListener('click', e => {
    const a = e.target.closest('[data-cat]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    cat = a.dataset.cat; q = ''; search.value = '';
    setParams({ cat: cat === 'all' ? null : cat, q: null }, { push: true });
    paint(true);
  });
  // arrow keys move along the rail
  rail.addEventListener('keydown', e => {
    const items = [...rail.querySelectorAll('.lt-rail__item')];
    const i = items.indexOf(document.activeElement);
    const d = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
    if (i < 0 || !d) return;
    e.preventDefault();
    items[(i + d + items.length) % items.length].focus();
  });

  let timer = 0;
  search.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(() => { q = search.value.trim(); setParams({ q: q || null }); paint(false); }, 160);
  });
  search.addEventListener('keydown', e => { if (e.key === 'Escape' && search.value) { e.stopPropagation(); search.value = ''; q = ''; setParams({ q: null }); paint(false); } });

  root.querySelector('.lt-seg').addEventListener('click', e => {
    const b = e.target.closest('[data-dev]');
    if (!b || b.dataset.dev === device) return;
    device = b.dataset.dev;
    localStorage.setItem('cms-lib-device', device);
    paint(false);
  });

  main.innerHTML = '<div class="lt-loading" role="status"><span class="lt-spin"></span> Loading your template\'s look…</div>';
  let ctx;
  try { ctx = await libContext(api); } catch (err) { ctx = { kit: null, head: '<link rel="stylesheet" href="/admin/design/library.css">' }; }

  function card(b) {
    const [w, hh] = RENDER[device][b.size || 'section'];
    const el = h(`<article class="lt-card lt-card--${device}">
      <button type="button" class="lt-card__frame" aria-label="Preview ${esc(b.name)}"></button>
      <div class="lt-card__text"><h3>${esc(b.name)}</h3>${b.description ? `<p>${esc(b.description)}</p>` : ''}</div>
      <div class="lt-card__actions"><button type="button" class="btn btn-primary btn-sm" data-add>Add to a page</button><button type="button" class="btn btn-sm" data-open>Preview and change</button></div>
    </article>`);
    el.querySelector('.lt-card__frame').append(scaledFrame(libDoc(b.html, ctx, { block: b, device }), { w, h: hh }));
    el.querySelector('.lt-card__frame').onclick = () => openComponent(b, { ctx, can, device });
    el.querySelector('[data-open]').onclick = () => openComponent(b, { ctx, can, device });
    el.querySelector('[data-add]').onclick = () => addToPage(b, { can }).catch(fail);
    return el;
  }
  function builderCard(kind = 'menu') {
    const hero = kind === 'hero', to = hero ? '/admin/blocks/hero' : '/admin/blocks/mega-menu';
    const el = h(`<article class="lt-card lt-card--build">
      <a class="lt-card__frame lt-build-card" href="${to}">${svg(hero ? 'spark' : 'grid')}<strong>${hero ? 'Build your own hero' : 'Build your own mega menu'}</strong><span>${hero ? 'Pick a layout, type the words, add a picture or a video and an overlay. No code.' : 'Pick links from your pages, add columns, pictures and an offer. No code.'}</span></a>
      <div class="lt-card__actions"><a class="btn btn-primary btn-sm" href="${to}">Start building</a></div></article>`);
    el.querySelectorAll('a').forEach(a => { a.onclick = e => { e.preventDefault(); go(to); }; });
    return el;
  }

  function paint(scrollTop) {
    rail.querySelectorAll('[data-cat]').forEach(a => { if (a.dataset.cat === cat && !q) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    root.querySelectorAll('[data-dev]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.dev === device)));
    main.innerHTML = '';
    if (q) {
      const found = searchBlocks(q);
      main.append(h(`<div class="lt-head"><h2>${found.length ? `${found.length} component${found.length === 1 ? '' : 's'} for "${esc(q)}"` : `Nothing for "${esc(q)}"`}</h2>
        <p>${found.length ? 'Searched every kind. Clear the search to browse by kind.' : 'Try another word, like hero, menu, price, quote, form or footer.'}</p></div>`));
      if (!found.length) {
        const empty = h(`<div class="lt-empty">${svg('search')}<strong>No component matches</strong><div class="lt-empty__tags">${['hero', 'mega menu', 'pricing', 'testimonial', 'newsletter', 'footer'].map(t => `<button type="button" class="lt-tag">${t}</button>`).join('')}</div></div>`);
        empty.addEventListener('click', e => { const t = e.target.closest('.lt-tag'); if (t) { search.value = t.textContent; q = t.textContent; setParams({ q }); paint(false); } });
        main.append(empty);
        return;
      }
      for (const c of CATEGORIES) {
        const items = found.filter(b => b.cat === c.id);
        if (items.length) section(c, items, false);
      }
    } else if (cat === 'all') {
      main.append(h(`<div class="lt-head"><h2>All components</h2><p>${BLOCKS.length} ready-made pieces in ${CATEGORIES.length} kinds. Each one takes your template's colours, fonts, buttons and fields, and works on phones.</p></div>`));
      for (const c of CATEGORIES) section(c, BLOCKS.filter(b => b.cat === c.id).slice(0, PER_CAT_IN_ALL), true);
    } else {
      const c = catOf(cat);
      main.append(h(`<div class="lt-head"><h2>${esc(c.label)} <span class="lt-count">${count(c.id)}</span></h2><p>${esc(c.blurb)}</p></div>`));
      const grid = h(`<div class="lt-grid lt-grid--${device}"></div>`);
      if (c.id === 'mega-menus' || c.id === 'navigation') grid.append(builderCard());
      if (c.id === 'heroes') grid.append(builderCard('hero'));
      for (const b of BLOCKS.filter(x => x.cat === c.id)) grid.append(card(b));
      main.append(grid);
    }
    if (scrollTop) main.scrollIntoView({ block: 'start', behavior: 'instant' in window ? 'instant' : 'auto' });
  }
  function section(c, items, more) {
    const s = h(`<section class="lt-section"><div class="lt-section__head"><h3>${svg(c.icon)} ${esc(c.label)}</h3>${more ? `<a class="lt-more" href="/admin/blocks/library?cat=${c.id}" data-cat="${c.id}">See all ${count(c.id)}</a>` : ''}</div></section>`);
    const grid = h(`<div class="lt-grid lt-grid--${device}"></div>`);
    items.forEach(b => grid.append(card(b)));
    s.append(grid);
    const link = s.querySelector('.lt-more');
    if (link) link.onclick = e => { e.preventDefault(); cat = c.id; setParams({ cat, q: null }, { push: true }); paint(true); };
    main.append(s);
  }
  paint(false);
}

// One component, large and working: switch the screen size, change its words and pictures, then add or save it.
export function openComponent(b, { ctx, can = () => true, device: startDevice = 'desktop' } = {}) {
  let device = startDevice === 'phone' ? 'phone' : 'desktop';
  let html = b.html, editing = false, changed = false;
  const c = catOf(b.cat) || { label: b.category };
  const header = b.cat === 'navigation' || b.cat === 'mega-menus';
  const body = h(`<div class="lt-view">
    <div class="lt-view__bar">
      <div class="lt-seg" role="group" aria-label="Screen size">${Object.keys(DEVICES).map(d => `<button type="button" data-dev="${d}">${svg(d === 'desktop' ? 'monitor' : d === 'tablet' ? 'tablet' : 'phone')}<span>${d[0].toUpperCase() + d.slice(1)}</span></button>`).join('')}</div>
      <button type="button" class="btn btn-sm" data-edit aria-pressed="false">${svg('edit')}<span>Change the words</span></button>
      <button type="button" class="btn btn-sm btn-ghost" data-reset hidden>Start again</button>
      ${header ? `<button type="button" class="btn btn-sm" data-builder>${svg('grid')}<span>Open in the menu builder</span></button>` : ''}
      ${b.cat === 'heroes' ? `<button type="button" class="btn btn-sm" data-hero>${svg('spark')}<span>Open in the hero builder</span></button>` : ''}
      <span class="lt-view__tip" data-tip>${header ? 'Try it: hover, click or use Tab and the arrow keys. On Phone, open the menu button.' : 'This is how it looks with your template.'}</span>
    </div>
    <div class="lt-view__stage"><div class="lt-view__device"><iframe title="${esc(b.name)}, working preview" sandbox="allow-same-origin allow-scripts"></iframe></div></div>
    <p class="lt-view__desc">${esc(c.label)} · ${esc(b.description || '')}</p>
  </div>`);
  const frame = body.querySelector('iframe'), dev = body.querySelector('.lt-view__device');
  const editBtn = body.querySelector('[data-edit]'), reset = body.querySelector('[data-reset]'), tip = body.querySelector('[data-tip]');
  const draw = () => {
    body.querySelectorAll('[data-dev]').forEach(x => x.setAttribute('aria-pressed', String(x.dataset.dev === device)));
    dev.style.width = device === 'desktop' ? '100%' : DEVICES[device] + 'px';
    dev.classList.toggle('is-narrow', device !== 'desktop');
    fitFrame(dev, frame, device === 'desktop' ? Math.max(1280, dev.clientWidth) : null);
    frame.srcdoc = libDoc(html, ctx, { block: b, mode: editing ? 'edit' : 'live', device });
  };
  frame.addEventListener('load', () => {
    const doc = frame.contentDocument;
    if (!doc) return;
    // links in a preview never leave it
    doc.addEventListener('click', e => { const a = e.target.closest('a[href]'); if (a) e.preventDefault(); });
    doc.addEventListener('submit', e => e.preventDefault(), true);
    if (editing) makeEditable(doc, async img => {
      const m = await pickMedia({ kind: 'image', title: 'Choose a picture' });
      if (!m || !m.url) return;
      img.setAttribute('src', '/admin/preview' + m.url);
      img.removeAttribute('srcset');
      changed = true;
    });
    if (editing) doc.addEventListener('input', () => { changed = true; });
  });
  const capture = () => { if (editing && frame.contentDocument) html = htmlOutOf(frame.contentDocument) || html; };
  body.querySelector('.lt-seg').addEventListener('click', e => { const x = e.target.closest('[data-dev]'); if (x) { capture(); device = x.dataset.dev; draw(); } });
  editBtn.onclick = () => {
    capture();
    editing = !editing;
    editBtn.setAttribute('aria-pressed', String(editing));
    editBtn.querySelector('span').textContent = editing ? 'Done changing' : 'Change the words';
    tip.textContent = editing ? 'Click any words to change them. Click a picture to pick another.' : (changed ? 'Your words are kept. Add it to a page or save it to your blocks.' : tip.textContent);
    if (changed || editing) reset.hidden = false;
    draw();
  };
  reset.onclick = () => { html = b.html; changed = false; editing = false; editBtn.setAttribute('aria-pressed', 'false'); editBtn.querySelector('span').textContent = 'Change the words'; reset.hidden = true; draw(); };
  const builder = body.querySelector('[data-builder]');
  if (builder) builder.onclick = () => {
    capture();
    try { sessionStorage.setItem('cms-mega-import', html); } catch (e) { /* storage blocked */ }
    m.close();
    go('/admin/blocks/mega-menu?from=library');
  };
  const heroB = body.querySelector('[data-hero]');
  if (heroB) heroB.onclick = () => {
    capture();
    try { sessionStorage.setItem('cms-hero-import', html); } catch (e) { /* storage blocked */ }
    m.close();
    go('/admin/blocks/hero?from=library');
  };
  const actions = [
    { label: 'Copy HTML', onClick: () => { capture(); copyText(html).then(() => toast('Copied')); return false; } },
  ];
  if (can('blocks.manage')) actions.push({ label: 'Save to my blocks', onClick: async () => { capture(); await saveToBlocks(b.name, c.label, html); return false; } });
  actions.push({ label: 'Add to a page', kind: 'primary', onClick: async () => { capture(); await addToPage(b, { html, can }); } });
  const m = modal({ title: b.name, body, size: 'full', actions });
  m.el.querySelector('.modal').classList.add('lt-modal');
  draw();
  return m;
}
