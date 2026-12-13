// The mega menu builder (/admin/blocks/mega-menu?id=…, and a dialog in the page editor). People build a site menu
// without code: menu items that are plain links, dropdown lists or mega panels (columns of links with an icon and a
// line each, a featured card, a footer line), a logo, a look and buttons, with a live preview on a desktop and on a
// phone. The menu is library markup (data-lib="nav") that /cms-library.js makes work on hover, click and keyboard,
// with a drawer on phones. Menus are kept as plans (library/menus) so they can be edited again later.
import { api, go, where, setParams, esc, h, toast, fail, modal, confirmBox, copyText } from '../common.js';
import { pickMedia } from '../media.js';
import { ICON, ICON_CHOICES, MARK, icon as libIcon } from './lib/kit.js';
import { libContext, libDoc, DEVICES, fitFrame } from './preview.js';
import { addToPage, applyHeader, saveToBlocks, cleanPath } from './place.js';

const svg = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name] || ''}</svg>`;
const uid = () => Math.random().toString(36).slice(2, 7);
const safeHref = v => { const s = String(v || '').trim(); return !s ? '#' : /^(javascript|data|vbscript):/i.test(s.replace(/\s+/g, '')) ? '#' : s; };
const link = (label = '', href = '', desc = '', icon = '') => ({ label, href, desc, icon });

// ---------------------------------------------------------------- the plan
export function blankMenu() {
  return {
    id: '', name: 'Main menu',
    brand: { text: 'Your company', logo: '', href: '/' },
    look: 'light', layout: 'left', sticky: true, search: false, announce: '',
    cta: { label: 'Get started', href: '/contact' }, cta2: { label: '', href: '' },
    items: [
      { label: 'Home', type: 'link', href: '/' },
      { label: 'Products', type: 'mega', columns: [
        { title: 'Products', links: [link('Planner', '/planner', 'Plan the week in minutes.', 'calendar'), link('Insights', '/insights', 'See what works and what does not.', 'chart'), link('Teams', '/teams', 'Share work and decide together.', 'users')] },
        { title: 'Use it for', links: [link('Small business', '/small-business'), link('Agencies', '/agencies'), link('Schools', '/schools'), link('Non-profits', '/non-profits')] },
      ], featured: { on: true, img: '', title: 'What is new this spring', text: 'Five changes our customers asked for.', label: 'Read more', href: '/blog' },
        footer: { on: true, text: 'New here? Take the two-minute tour.', label: 'Start the tour', href: '/tour' } },
      { label: 'Resources', type: 'dropdown', links: [link('Blog', '/blog'), link('Guides', '/guides'), link('Help center', '/help')] },
      { label: 'Pricing', type: 'link', href: '/pricing' },
      { label: 'About', type: 'link', href: '/about' },
    ],
  };
}
const blankItem = type => type === 'link' ? { label: 'New link', type, href: '' }
  : type === 'dropdown' ? { label: 'New list', type, links: [link('First link', ''), link('Second link', '')] }
  : { label: 'New panel', type: 'mega', columns: [{ title: '', links: [link('First link', ''), link('Second link', '')] }], featured: { on: false }, footer: { on: false } };
const fill = m => {
  const b = blankMenu();
  m = { ...b, ...m, brand: { ...b.brand, ...(m.brand || {}) }, cta: { ...b.cta, ...(m.cta || {}) }, cta2: { label: '', href: '', ...(m.cta2 || {}) } };
  m.items = (m.items || []).map(it => ({ links: [], columns: [], featured: { on: false }, footer: { on: false }, ...it }));
  return m;
};

// ---------------------------------------------------------------- the plan as HTML
const linkHtml = (l, cls = 'lib-mega__link') => (l.desc || l.icon)
  ? `<a class="lib-mega__item" href="${esc(safeHref(l.href))}">${l.icon ? `<div class="lib-icon lib-icon--sm">${libIcon(l.icon)}</div>` : ''}<div><strong>${esc(l.label)}</strong>${l.desc ? `<span>${esc(l.desc)}</span>` : ''}</div></a>`
  : `<a class="${cls}" href="${esc(safeHref(l.href))}">${esc(l.label)}</a>`;

export function menuHtml(m) {
  m = fill(m);
  const n = 'mm-' + (m.id || 'menu').replace(/[^a-z0-9-]/gi, '').slice(0, 24);
  const mods = ['mdrawer'];
  if (m.look === 'dark') mods.push('dark');
  if (m.look === 'brand') mods.push('brand');
  if (m.look === 'floating') mods.push('floating');
  if (m.layout === 'split') mods.push('split');
  if (m.layout === 'centered') mods.push('centered');
  if (m.sticky && m.look !== 'floating') mods.push('sticky');
  if (m.search) mods.push('search');
  const items = m.items.filter(it => String(it.label || '').trim()).map((it, i) => {
    const id = `${n}-${i}`;
    if (it.type === 'dropdown') {
      const links = (it.links || []).filter(l => l.label);
      const rich = links.some(l => l.desc || l.icon);
      return `<li class="lib-nav__item lib-nav__item--rel"><button class="lib-nav__trigger" type="button" aria-expanded="false" aria-controls="${id}">${esc(it.label)}</button>
        <div class="lib-mega lib-mega--small${rich ? ' lib-mega--list' : ''}" id="${id}"><ul>${links.map(l => `<li>${linkHtml(l)}</li>`).join('')}</ul></div></li>`;
    }
    if (it.type === 'mega') {
      const cols = (it.columns || []).slice(0, 4).map(c => `<div>${c.title ? `<h4>${esc(c.title)}</h4>` : ''}<ul>${(c.links || []).filter(l => l.label).map(l => `<li>${linkHtml(l)}</li>`).join('')}</ul></div>`);
      const f = it.featured || {};
      const feature = f.on ? `<a class="lib-mega__feature" href="${esc(safeHref(f.href))}">${f.img ? `<img src="${esc(f.img)}" alt="" loading="lazy">` : ''}<div>${f.title ? `<h3 class="lib-h3">${esc(f.title)}</h3>` : ''}${f.text ? `<p class="lib-small">${esc(f.text)}</p>` : ''}${f.label ? `<span class="lib-link">${esc(f.label)} ${libIcon('arrow')}</span>` : ''}</div></a>` : '';
      const grid = `<div class="lib-grid lib-grid--${Math.max(1, cols.length)}">${cols.join('')}</div>`;
      const ft = it.footer || {};
      const foot = ft.on && (ft.text || ft.label) ? `<div class="lib-mega__foot">${ft.text ? `<span class="lib-small">${esc(ft.text)}</span>` : '<span></span>'}${ft.label ? `<a class="lib-link" href="${esc(safeHref(ft.href))}">${esc(ft.label)} ${libIcon('arrow')}</a>` : ''}</div>` : '';
      return `<li class="lib-nav__item"><button class="lib-nav__trigger" type="button" aria-expanded="false" aria-controls="${id}">${esc(it.label)}</button>
        <div class="lib-mega" id="${id}"><div class="lib-wrap">${feature ? `<div class="lib-mega__split${cols.length > 2 ? ' lib-mega__split--wide' : ''}">${grid}${feature}</div>` : grid}${foot}</div></div></li>`;
    }
    return `<li class="lib-nav__item"><a class="lib-nav__link" href="${esc(safeHref(it.href))}">${esc(it.label)}</a></li>`;
  });
  const end = [
    m.search ? `<form class="lib-search" role="search" action="/search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">${ICON.search}</svg><input class="lib-input" type="search" name="q" placeholder="Search" aria-label="Search the site"></form>` : '',
    m.cta2.label ? `<a class="lib-btn lib-btn--ghost lib-btn--sm" href="${esc(safeHref(m.cta2.href))}">${esc(m.cta2.label)}</a>` : '',
    m.cta.label ? `<a class="lib-btn lib-btn--primary lib-btn--sm" href="${esc(safeHref(m.cta.href))}">${esc(m.cta.label)}</a>` : '',
  ].join('');
  const logo = m.brand.logo ? `<img src="${esc(m.brand.logo)}" alt="${m.brand.text ? '' : 'Home'}">` : MARK;
  return `<header class="lib-nav${mods.map(x => ' lib-nav--' + x).join('')}" data-lib="nav" data-lib-nav data-lib-menu="${esc(m.id || '')}">
  ${m.announce ? `<div class="lib-announce" role="region" aria-label="Announcement"><p>${esc(m.announce)}</p><button class="lib-announce__close" type="button" aria-label="Close the announcement">✕</button></div>\n  ` : ''}<div class="lib-wrap lib-nav__bar">
    <a class="lib-nav__brand" href="${esc(safeHref(m.brand.href || '/'))}">${logo}${m.brand.text ? `<span>${esc(m.brand.text)}</span>` : ''}</a>
    <button class="lib-nav__burger" type="button" aria-expanded="false" aria-controls="${n}-menu" aria-label="Open the menu"><span></span></button>
    <nav class="lib-nav__nav" id="${n}-menu" aria-label="Main"><ul class="lib-nav__menu">
      ${items.join('\n      ')}
    </ul></nav>
    ${end ? `<div class="lib-nav__end">${end}</div>` : ''}
  </div>
</header>`;
}

// ---------------------------------------------------------------- any library header back into a plan
export function menuFromHtml(html) {
  const t = document.createElement('template');
  t.innerHTML = String(html || '');
  const root = t.content.querySelector('.lib-nav, header, nav');
  const m = blankMenu();
  m.items = [];
  if (!root) return m;
  const text = el => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');
  const cls = c => root.classList.contains('lib-nav--' + c);
  m.look = cls('dark') ? 'dark' : cls('brand') ? 'brand' : cls('floating') ? 'floating' : 'light';
  m.layout = cls('split') ? 'split' : cls('centered') || cls('middle') ? 'centered' : 'left';
  m.sticky = cls('sticky');
  m.id = root.getAttribute('data-lib-menu') || '';
  const b = root.querySelector('.lib-nav__brand') || root.querySelector('a[href]');
  if (b) {
    const img = b.querySelector('img');
    m.brand = { text: text(b.querySelector('span')) || text(b), logo: img && !/^data:/.test(img.getAttribute('src') || '') ? img.getAttribute('src') : '', href: b.getAttribute('href') || '/' };
  }
  const ann = root.querySelector('.lib-announce p');
  m.announce = ann ? text(ann) : '';
  m.search = !!root.querySelector('.lib-nav__end .lib-search, .lib-nav__end input[type=search]');
  const btns = [...root.querySelectorAll('.lib-nav__end a.lib-btn, .lib-nav__end a[class*="btn"]')];
  const prim = btns.find(a => /primary|gradient/.test(a.className)) || btns[btns.length - 1];
  const sec = btns.find(a => a !== prim);
  m.cta = prim ? { label: text(prim), href: prim.getAttribute('href') || '' } : { label: '', href: '' };
  m.cta2 = sec ? { label: text(sec), href: sec.getAttribute('href') || '' } : { label: '', href: '' };
  const asLink = a => {
    const strong = a.querySelector('strong');
    const desc = a.querySelector('.lib-mega__item span, strong + span, small') || (a.classList.contains('lib-mega__item') ? a.querySelector('span') : null);
    return link(strong ? text(strong) : text(a), a.getAttribute('href') || '', desc ? text(desc) : '', '');
  };
  const items = root.querySelectorAll('.lib-nav__menu > li');
  for (const li of items) {
    const a = li.querySelector(':scope > a');
    const trig = li.querySelector(':scope > .lib-nav__trigger, :scope > button, :scope > details > summary');
    const panel = li.querySelector('.lib-mega, ul ul, .lib-dd__menu, ul');
    if (a && !trig) { m.items.push({ label: text(a), type: 'link', href: a.getAttribute('href') || '' }); continue; }
    if (!trig) continue;
    const label = text(trig);
    if (!panel || panel.matches('.lib-mega--small') || !panel.matches('.lib-mega')) {
      m.items.push({ label, type: 'dropdown', links: [...(panel || li).querySelectorAll('a[href]')].slice(0, 12).map(asLink) });
      continue;
    }
    const columns = [];
    const used = new Set();
    // titled groups: an <h4> or the label of a tab, with the links under it
    const tabs = [...panel.querySelectorAll('[role="tab"]')];
    if (tabs.length) {
      for (const tb of tabs) {
        const p = panel.querySelector('#' + CSS.escape(tb.getAttribute('aria-controls') || ''));
        if (!p) continue;
        const ls = [...p.querySelectorAll('a[href]')].filter(x => !used.has(x));
        ls.forEach(x => used.add(x));
        columns.push({ title: text(tb), links: ls.slice(0, 8).map(asLink) });
      }
    } else {
      for (const h4 of panel.querySelectorAll('h4')) {
        const box = h4.parentElement;
        const ls = [...box.querySelectorAll('a[href]')].filter(x => !used.has(x) && !x.closest('.lib-mega__feature, .lib-mega__promo, .lib-mega__foot'));
        ls.forEach(x => used.add(x));
        if (ls.length) columns.push({ title: text(h4), links: ls.slice(0, 8).map(asLink) });
      }
    }
    const rest = [...panel.querySelectorAll('a[href]')].filter(x => !used.has(x) && !x.closest('.lib-mega__feature, .lib-mega__promo, .lib-mega__foot, .lib-mega__tile, .lib-mega__card .lib-mega__thumb'));
    if (rest.length) columns.push({ title: columns.length ? 'More' : '', links: rest.slice(0, 8).map(asLink) });
    const f = panel.querySelector('.lib-mega__feature, .lib-mega__promo');
    let featured = { on: false };
    if (f) {
      const img = f.querySelector('img');
      const fa = f.matches('a') ? f : f.querySelector('a[href]');
      featured = { on: true, img: img && !/^data:/.test(img.getAttribute('src') || '') ? img.getAttribute('src') : '', title: text(f.querySelector('h3, strong')), text: text(f.querySelector('p')),
        label: text(f.querySelector('.lib-btn, .lib-link')) || 'Read more', href: fa ? fa.getAttribute('href') || '' : '' };
    }
    const ft = panel.querySelector('.lib-mega__foot');
    const fa = ft && ft.querySelector('a');
    const footer = ft ? { on: true, text: text(ft.querySelector('span, p')), label: fa ? text(fa) : '', href: fa ? fa.getAttribute('href') || '' : '' } : { on: false };
    m.items.push({ label, type: 'mega', columns: columns.slice(0, 4), featured, footer });
  }
  return m;
}

// ---------------------------------------------------------------- where links can go: pages and posts
let targetsP = null;
export function linkTargets() {
  return targetsP ||= Promise.all([
    api('pages').catch(() => []),
    api('blog/items?coll=posts').then(r => (r.items || [])).catch(() => []),
  ]).then(([pages, posts]) => [
    ...pages.filter(p => /\.html?$/i.test(p.path)).map(p => ({ url: p.url || cleanPath(p.path), title: (p.title || cleanPath(p.path)).split(/\s[|–—-]\s/)[0], kind: 'Page' })),
    ...posts.filter(p => p.url).slice(0, 200).map(p => ({ url: p.url, title: p.title || p.url, kind: 'Post' })),
  ]);
}

// ---------------------------------------------------------------- the builder itself
// mountBuilder(box, { menu, onChange }) draws the form and the live preview into box. Returns { get, html, redraw }.
export function mountBuilder(box, { menu = blankMenu(), onChange = () => {} } = {}) {
  let m = fill(JSON.parse(JSON.stringify(menu)));
  let device = 'desktop', openItem = m.items.findIndex(it => it.type === 'mega');
  const listId = 'mm-links-' + uid();
  box.innerHTML = '';
  const root = h(`<div class="mm">
    <div class="mm-form" aria-label="Menu settings"></div>
    <div class="mm-preview">
      <div class="mm-preview__bar"><strong>Preview</strong>
        <div class="lt-seg" role="group" aria-label="Preview on">
          <button type="button" data-dev="desktop">${svg('monitor')}<span>Desktop</span></button><button type="button" data-dev="phone">${svg('phone')}<span>Phone</span></button>
        </div>
        <span class="hint mm-preview__tip">Hover, click or Tab through it.</span>
      </div>
      <div class="mm-preview__stage"><div class="mm-preview__device"><iframe title="Menu preview" sandbox="allow-same-origin allow-scripts"></iframe></div></div>
    </div>
    <datalist id="${listId}"></datalist>
  </div>`);
  box.append(root);
  const form = root.querySelector('.mm-form'), frame = root.querySelector('iframe'), devBox = root.querySelector('.mm-preview__device');
  let ctx = null;
  libContext(api).then(c => { ctx = c; preview(); }).catch(() => { ctx = { kit: null, head: '<link rel="stylesheet" href="/admin/design/library.css">' }; preview(); });
  let targets = [];
  linkTargets().then(t => {
    targets = t;
    root.querySelector('datalist').innerHTML = t.map(x => `<option value="${esc(x.url)}">${esc(x.kind)}: ${esc(x.title)}</option>`).join('');
  });

  // ---- preview
  let pTimer = 0;
  const preview = () => {
    if (!ctx) return;
    devBox.style.width = device === 'phone' ? DEVICES.phone + 'px' : '100%';
    devBox.classList.toggle('is-narrow', device === 'phone');
    fitFrame(devBox, frame, device === 'phone' ? null : Math.max(1100, devBox.clientWidth));
    root.querySelectorAll('[data-dev]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.dev === device)));
    frame.srcdoc = libDoc(menuHtml(m), ctx, { block: { size: 'nav', cat: 'mega-menus' }, mode: 'live', device });
  };
  const changed = (redraw = false) => {
    onChange(m);
    clearTimeout(pTimer);
    pTimer = setTimeout(preview, 220);
    if (redraw) drawForm();
  };
  // keep the panel being edited open in the preview
  frame.addEventListener('load', () => {
    const doc = frame.contentDocument;
    if (!doc) return;
    doc.addEventListener('click', e => { if (e.target.closest('a[href]')) e.preventDefault(); });
    doc.addEventListener('submit', e => e.preventDefault(), true);
    const it = m.items[openItem];
    const show = it && it.type !== 'link' && String(it.label || '').trim();
    setTimeout(() => {
      if (device === 'phone') { const b = doc.querySelector('.lib-nav__burger'); if (b) b.click(); }
      const li = show ? doc.querySelectorAll('.lib-nav__menu > li')[visibleIndex(openItem)] : null;
      const tr = li && li.querySelector('.lib-nav__trigger');
      if (tr) tr.setAttribute('aria-expanded', 'true');
    }, 60);
  });
  const visibleIndex = i => m.items.slice(0, i).filter(x => String(x.label || '').trim()).length;
  root.querySelector('.mm-preview .lt-seg').addEventListener('click', e => { const b = e.target.closest('[data-dev]'); if (b) { device = b.dataset.dev; preview(); } });

  // ---- small form pieces
  const field = (label, value, onInput, { type = 'text', list = false, placeholder = '', cls = '' } = {}) => {
    const id = 'mm-' + uid();
    const w = h(`<div class="mm-field ${cls}"><label for="${id}">${esc(label)}</label><input class="input" id="${id}" type="${type}" placeholder="${esc(placeholder)}"${list ? ` list="${listId}"` : ''} autocomplete="off"></div>`);
    const input = w.querySelector('input');
    input.value = value || '';
    input.addEventListener('input', () => onInput(input.value, input));
    return w;
  };
  const linkField = (label, value, onInput, onPicked) => field(label, value, (v, input) => {
    onInput(v);
    const t = targets.find(x => x.url === v);
    if (t && onPicked) onPicked(t, input);
  }, { list: true, placeholder: 'Pick a page or type an address', cls: 'mm-field--link' });
  const check = (label, value, onChange) => {
    const w = h(`<label class="check mm-check"><input type="checkbox"> <span>${esc(label)}</span></label>`);
    const c = w.querySelector('input');
    c.checked = !!value;
    c.onchange = () => onChange(c.checked);
    return w;
  };
  const choice = (label, options, value, onPick) => {
    const w = h(`<div class="mm-field"><span class="mm-label">${esc(label)}</span><div class="lt-seg lt-seg--wrap" role="group" aria-label="${esc(label)}">${options.map(([v, l]) => `<button type="button" data-v="${v}" aria-pressed="${v === value}">${esc(l)}</button>`).join('')}</div></div>`);
    w.querySelector('.lt-seg').addEventListener('click', e => {
      const b = e.target.closest('[data-v]');
      if (!b) return;
      w.querySelectorAll('[data-v]').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      onPick(b.dataset.v);
    });
    return w;
  };
  const iconBtn = (name, label, onClick, disabled = false) => {
    const b = h(`<button type="button" class="btn btn-ghost btn-xs mm-ib" aria-label="${esc(label)}" title="${esc(label)}">${svg(name)}</button>`);
    b.disabled = disabled;
    b.onclick = onClick;
    return b;
  };
  const move = (arr, i, d) => { const j = i + d; if (j < 0 || j >= arr.length) return false; [arr[i], arr[j]] = [arr[j], arr[i]]; return true; };
  // drag rows of a list to reorder them (arrows do the same by keyboard)
  const sortable = (listEl, arr, after) => {
    let from = -1;
    listEl.addEventListener('dragstart', e => {
      const row = e.target.closest('[data-i]');
      if (!row || row.parentElement !== listEl) return;
      from = Number(row.dataset.i);
      e.dataTransfer.effectAllowed = 'move';
      try { e.dataTransfer.setData('text/plain', String(from)); } catch (err) { /* old browsers */ }
      row.classList.add('is-dragging');
    });
    listEl.addEventListener('dragend', e => { const row = e.target.closest('[data-i]'); if (row) row.classList.remove('is-dragging'); from = -1; });
    listEl.addEventListener('dragover', e => { if (from > -1) { e.preventDefault(); e.stopPropagation(); } });
    listEl.addEventListener('drop', e => {
      const row = e.target.closest('[data-i]');
      if (from < 0 || !row || row.parentElement !== listEl) return;
      e.preventDefault(); e.stopPropagation();
      const to = Number(row.dataset.i);
      if (to !== from) { const [x] = arr.splice(from, 1); arr.splice(to, 0, x); after(to); }
      from = -1;
    });
  };
  const pictureField = (label, value, onPick) => {
    const w = h(`<div class="mm-field"><span class="mm-label">${esc(label)}</span><div class="mm-pic">${value ? `<img src="${esc(value.startsWith('/') && !value.startsWith('//') ? '/admin/preview' + value : value)}" alt="">` : `<span class="mm-pic__none">${svg('image')}</span>`}
      <button type="button" class="btn btn-sm" data-pick>${value ? 'Change' : 'Choose a picture'}</button>${value ? '<button type="button" class="btn btn-sm btn-ghost" data-clear>Remove</button>' : ''}</div></div>`);
    w.querySelector('[data-pick]').onclick = async () => { const it = await pickMedia({ kind: 'image', title: 'Choose a picture' }); if (it && it.url) onPick(it.url); };
    const c = w.querySelector('[data-clear]');
    if (c) c.onclick = () => onPick('');
    return w;
  };
  // a list of links (label, address, line, icon), sortable
  const linksEditor = (links, { icons = false, max = 12 } = {}) => {
    const w = h('<div class="mm-links"><ol class="mm-links__list"></ol></div>');
    const ol = w.querySelector('ol');
    const draw = focusAt => {
      ol.innerHTML = '';
      links.forEach((l, i) => {
        const row = h(`<li class="mm-link" data-i="${i}" draggable="true"><span class="mm-grip" title="Drag to move">${svg('drag')}</span><div class="mm-link__fields"></div><div class="mm-link__tools"></div></li>`);
        const f = row.querySelector('.mm-link__fields');
        f.append(field('Words', l.label, v => { l.label = v; changed(); }, { placeholder: 'What people click' }));
        f.append(linkField('Goes to', l.href, v => { l.href = v; changed(); }, t => { if (!l.label || /^(first|second|new) link$/i.test(l.label)) { l.label = t.title; f.querySelector('input').value = t.title; changed(); } }));
        f.append(field('One line under it (optional)', l.desc, v => { l.desc = v; changed(); }, { placeholder: 'What they will find there', cls: 'mm-field--wide' }));
        if (icons) {
          const id = 'mm-' + uid();
          const s = h(`<div class="mm-field"><label for="${id}">Icon</label><select class="input" id="${id}">${ICON_CHOICES.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join('')}</select></div>`);
          s.querySelector('select').value = l.icon || '';
          s.querySelector('select').onchange = e => { l.icon = e.target.value; changed(); };
          f.append(s);
        }
        const tools = row.querySelector('.mm-link__tools');
        tools.append(iconBtn('up', 'Move up', () => { if (move(links, i, -1)) { changed(); draw(i - 1); } }, i === 0),
          iconBtn('down', 'Move down', () => { if (move(links, i, 1)) { changed(); draw(i + 1); } }, i === links.length - 1),
          iconBtn('trash', 'Remove this link', () => { links.splice(i, 1); changed(); draw(Math.min(i, links.length - 1)); }));
        ol.append(row);
      });
      if (focusAt != null && ol.children[focusAt]) ol.children[focusAt].querySelector('input').focus();
    };
    sortable(ol, links, to => { changed(); draw(to); });
    const add = h(`<button type="button" class="btn btn-sm mm-add">${svg('plus')} Add a link</button>`);
    add.onclick = () => { if (links.length >= max) return toast(`A list holds up to ${max} links.`); links.push(link('', '')); changed(); draw(links.length - 1); };
    w.append(add);
    draw();
    return w;
  };

  // ---- the form
  function drawForm() {
    const keepOpen = new Set([...form.querySelectorAll('details[open]')].map(d => d.dataset.k));
    const first = !form.children.length;
    form.innerHTML = '';
    const group = (k, title, lede, open) => {
      const d = h(`<details class="mm-group" data-k="${k}"><summary><span>${esc(title)}</span>${lede ? `<small>${esc(lede)}</small>` : ''}</summary><div class="mm-group__body"></div></details>`);
      d.open = first ? open : keepOpen.has(k);
      form.append(d);
      return d.querySelector('.mm-group__body');
    };
    // 1. menu items
    const g1 = group('items', 'Menu items', 'Links, dropdown lists and mega panels. Drag or use the arrows to reorder.', true);
    const list = h('<ol class="mm-items"></ol>');
    g1.append(list);
    m.items.forEach((it, i) => list.append(itemCard(it, i)));
    sortable(list, m.items, to => { openItem = to; changed(true); });
    const adds = h(`<div class="mm-adds"><span class="mm-label">Add a menu item</span><div class="row">
      <button type="button" class="btn btn-sm" data-t="link">${svg('link')} Link</button><button type="button" class="btn btn-sm" data-t="dropdown">${svg('list')} Dropdown list</button><button type="button" class="btn btn-sm" data-t="mega">${svg('grid')} Mega panel</button></div></div>`);
    adds.addEventListener('click', e => {
      const b = e.target.closest('[data-t]');
      if (!b) return;
      if (m.items.length >= 9) return toast('A menu holds up to 9 items. Put more in a dropdown or a mega panel.');
      m.items.push(blankItem(b.dataset.t));
      openItem = m.items.length - 1;
      changed(true);
      const card = form.querySelectorAll('.mm-item')[openItem];
      if (card) { card.querySelector('input').focus(); card.querySelector('input').select(); }
    });
    g1.append(adds);
    // 2. logo and look
    const g2 = group('look', 'Logo and look', 'Your name or logo, the colours and how it behaves.', false);
    g2.append(field('Name next to the logo', m.brand.text, v => { m.brand.text = v; changed(); }, { placeholder: 'Leave empty to show the logo alone' }));
    g2.append(pictureField('Logo', m.brand.logo, url => { m.brand.logo = url; changed(true); }));
    g2.append(linkField('The logo goes to', m.brand.href, v => { m.brand.href = v; changed(); }));
    g2.append(choice('Look', [['light', 'Light'], ['dark', 'Dark'], ['brand', 'Brand colour'], ['floating', 'Floating pill']], m.look, v => { m.look = v; changed(); }));
    g2.append(choice('Layout', [['left', 'Links after the logo'], ['split', 'Links in the middle'], ['centered', 'Logo centred above']], m.layout, v => { m.layout = v; changed(); }));
    g2.append(check('Stays at the top while scrolling', m.sticky, v => { m.sticky = v; changed(); }));
    g2.append(check('Search box', m.search, v => { m.search = v; changed(); }));
    g2.append(field('Announcement line above it (optional)', m.announce, v => { m.announce = v; changed(); }, { placeholder: 'Spring sale: 20% off until Sunday' }));
    // 3. buttons
    const g3 = group('buttons', 'Buttons on the right', 'Leave the words empty to leave a button out.', false);
    g3.append(h('<span class="mm-label">Main button</span>'));
    g3.append(h('<div class="mm-pair"></div>'));
    g3.lastChild.append(field('Words', m.cta.label, v => { m.cta.label = v; changed(); }), linkField('Goes to', m.cta.href, v => { m.cta.href = v; changed(); }));
    g3.append(h('<span class="mm-label">Second button</span>'));
    g3.append(h('<div class="mm-pair"></div>'));
    g3.lastChild.append(field('Words', m.cta2.label, v => { m.cta2.label = v; changed(); }, { placeholder: 'Sign in' }), linkField('Goes to', m.cta2.href, v => { m.cta2.href = v; changed(); }));
  }

  function itemCard(it, i) {
    const open = openItem === i;
    const card = h(`<li class="mm-item${open ? ' is-open' : ''}" data-i="${i}" draggable="true">
      <div class="mm-item__head">
        <span class="mm-grip" title="Drag to move">${svg('drag')}</span>
        <input class="input mm-item__label" aria-label="Menu item words" placeholder="Words in the menu">
        <select class="input mm-item__type" aria-label="Kind of menu item"><option value="link">Link</option><option value="dropdown">Dropdown list</option><option value="mega">Mega panel</option></select>
        <span class="mm-item__tools"></span>
        <button type="button" class="btn btn-ghost btn-xs mm-ib mm-item__toggle" aria-expanded="${open}" aria-label="${open ? 'Fold' : 'Open'} ${esc(it.label || 'this item')}">${svg('chevron')}</button>
      </div>
      <div class="mm-item__body"${open ? '' : ' hidden'}></div>
    </li>`);
    const label = card.querySelector('.mm-item__label'), type = card.querySelector('.mm-item__type');
    label.value = it.label || '';
    type.value = it.type;
    label.oninput = () => { it.label = label.value; changed(); };
    label.onfocus = () => { if (openItem !== i) { openItem = i; preview(); } };
    type.onchange = () => {
      const t = type.value;
      if (t === 'dropdown' && !(it.links || []).length) it.links = (it.columns || []).flatMap(c => c.links || []).slice(0, 8).concat(it.href ? [link(it.label, it.href)] : []);
      if (t === 'dropdown' && !it.links.length) it.links = blankItem('dropdown').links;
      if (t === 'mega' && !(it.columns || []).length) it.columns = [{ title: it.label, links: (it.links || []).length ? it.links : blankItem('mega').columns[0].links }];
      it.type = t;
      openItem = i;
      changed(true);
    };
    const tools = card.querySelector('.mm-item__tools');
    tools.append(iconBtn('up', 'Move up', () => { if (move(m.items, i, -1)) { openItem = i - 1; changed(true); } }, i === 0),
      iconBtn('down', 'Move down', () => { if (move(m.items, i, 1)) { openItem = i + 1; changed(true); } }, i === m.items.length - 1),
      iconBtn('trash', 'Remove this menu item', async () => {
        if (it.type !== 'link' && !await confirmBox('Remove this menu item?', `"${it.label}" and everything in it goes.`, { ok: 'Remove', danger: true })) return;
        m.items.splice(i, 1); openItem = -1; changed(true);
      }));
    card.querySelector('.mm-item__toggle').onclick = () => { openItem = openItem === i ? -1 : i; drawForm(); preview(); };
    const body = card.querySelector('.mm-item__body');
    if (!open) return card;
    if (it.type === 'link') {
      body.append(linkField('Goes to', it.href, v => { it.href = v; changed(); }, t => { if (!it.label || it.label === 'New link') { it.label = t.title; label.value = t.title; changed(); } }));
    } else if (it.type === 'dropdown') {
      body.append(h('<p class="hint">A short list that opens under the item. A line under a link is optional.</p>'), linksEditor(it.links));
    } else {
      // columns
      const cols = h('<div class="mm-cols"></div>');
      const drawCols = () => {
        cols.innerHTML = '';
        it.columns.forEach((c, ci) => {
          const col = h(`<fieldset class="mm-col" data-i="${ci}"><legend>Column ${ci + 1}</legend><div class="mm-col__tools"></div></fieldset>`);
          col.querySelector('.mm-col__tools').append(
            iconBtn('chevronLeft', 'Move the column left', () => { if (move(it.columns, ci, -1)) { changed(); drawCols(); } }, ci === 0),
            iconBtn('chevronRight', 'Move the column right', () => { if (move(it.columns, ci, 1)) { changed(); drawCols(); } }, ci === it.columns.length - 1),
            iconBtn('trash', 'Remove this column', () => { it.columns.splice(ci, 1); changed(); drawCols(); }, it.columns.length === 1));
          col.append(field('Column title', c.title, v => { c.title = v; changed(); }, { placeholder: 'Products' }));
          col.append(linksEditor(c.links, { icons: true, max: 8 }));
          cols.append(col);
        });
        const add = h(`<button type="button" class="btn btn-sm mm-add">${svg('plus')} Add a column</button>`);
        add.disabled = it.columns.length >= 4;
        add.title = add.disabled ? 'A panel holds up to 4 columns' : '';
        add.onclick = () => { it.columns.push({ title: '', links: [link('', '')] }); changed(); drawCols(); };
        cols.append(add);
      };
      drawCols();
      body.append(h('<span class="mm-label">Columns of links</span>'), cols);
      // featured card
      it.featured ||= { on: false };
      const f = it.featured;
      const fBox = h('<div class="mm-sub"></div>');
      const drawF = () => {
        fBox.innerHTML = '';
        fBox.append(check('A featured card on the right (picture, title, line and link)', f.on, v => { f.on = v; if (v && !f.title) { f.title = 'What is new'; f.label = 'Read more'; } changed(); drawF(); }));
        if (!f.on) return;
        fBox.append(pictureField('Picture', f.img, url => { f.img = url; changed(); drawF(); }),
          field('Title', f.title, v => { f.title = v; changed(); }), field('One line', f.text, v => { f.text = v; changed(); }),
          h('<div class="mm-pair"></div>'));
        fBox.lastChild.append(field('Link words', f.label, v => { f.label = v; changed(); }), linkField('Goes to', f.href, v => { f.href = v; changed(); }));
      };
      drawF();
      // footer line
      it.footer ||= { on: false };
      const ft = it.footer;
      const ftBox = h('<div class="mm-sub"></div>');
      const drawFt = () => {
        ftBox.innerHTML = '';
        ftBox.append(check('A line along the bottom of the panel', ft.on, v => { ft.on = v; if (v && !ft.label) { ft.text = 'Not sure where to start?'; ft.label = 'Talk to us'; ft.href = '/contact'; } changed(); drawFt(); }));
        if (!ft.on) return;
        ftBox.append(field('Words', ft.text, v => { ft.text = v; changed(); }), h('<div class="mm-pair"></div>'));
        ftBox.lastChild.append(field('Link words', ft.label, v => { ft.label = v; changed(); }), linkField('Goes to', ft.href, v => { ft.href = v; changed(); }));
      };
      drawFt();
      body.append(fBox, ftBox);
    }
    return card;
  }

  drawForm();
  return { get: () => m, html: () => menuHtml(m), set: next => { m = fill(next); drawForm(); preview(); } };
}

// ---------------------------------------------------------------- /admin/blocks/mega-menu
export async function megaMenuPage(body, { can = () => true } = {}) {
  const params = where().params;
  body.innerHTML = '<div class="lt-loading" role="status"><span class="lt-spin"></span> Loading…</div>';
  let saved = (await api('library/menus').catch(() => ({ menus: [] }))).menus || [];
  let menu = null;
  const id = params.get('id');
  if (id) menu = saved.find(x => x.id === id)?.menu || null;
  if (!menu && params.get('from') === 'library') {
    try { const raw = sessionStorage.getItem('cms-mega-import'); if (raw) menu = menuFromHtml(raw); } catch (e) { /* storage blocked */ }
    if (menu) { menu.id = ''; menu.name = 'My menu'; }
  }
  if (!menu) menu = blankMenu();
  let dirty = false;
  body.innerHTML = '';
  const page = h(`<div class="mm-page">
    <div class="mm-page__head">
      <a class="mm-back" href="/admin/blocks/library">${svg('chevronLeft')} All components</a>
      <div class="mm-page__title">
        <div><h2>Mega menu builder</h2><p class="hint">Build the menu at the top of your site. No code: type the words, pick the pages, see it work.</p></div>
        <div class="mm-page__menus"><label class="mm-label" for="mm-which">Your menus</label><select class="input" id="mm-which"></select></div>
      </div>
      <div class="mm-name"><label class="mm-label" for="mm-name">Name of this menu</label><input class="input" id="mm-name" maxlength="80"><span class="mm-state" aria-live="polite"></span></div>
    </div>
    <div class="mm-page__builder"></div>
    <div class="mm-page__foot">
      <button type="button" class="btn" data-copy>Copy HTML</button>
      ${can('blocks.manage') ? '<button type="button" class="btn" data-block>Save to my blocks</button>' : ''}
      <span class="row-end"></span>
      ${can('blocks.manage') ? '<button type="button" class="btn" data-save>Save menu</button>' : ''}
      <button type="button" class="btn" data-one>Add to one page</button>
      ${can('pages.edit') ? '<button type="button" class="btn btn-primary" data-all>Use as the site header</button>' : ''}
    </div>
  </div>`);
  body.append(page);
  const state = page.querySelector('.mm-state'), name = page.querySelector('#mm-name'), which = page.querySelector('#mm-which');
  const fillWhich = () => {
    which.innerHTML = `<option value="">New menu</option>${saved.map(s => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('')}`;
    which.value = menu.id && saved.some(s => s.id === menu.id) ? menu.id : '';
  };
  fillWhich();
  name.value = menu.name || 'Main menu';
  const mark = d => { dirty = d; state.textContent = d ? 'Not saved' : (b && b.get().id) ? 'Saved' : ''; state.classList.toggle('is-dirty', d); };
  let b = null;
  b = mountBuilder(page.querySelector('.mm-page__builder'), { menu, onChange: () => mark(true) });
  name.oninput = () => { b.get().name = name.value; mark(true); };
  mark(params.get('from') === 'library');
  addEventListener('beforeunload', e => { if (dirty && page.isConnected) { e.preventDefault(); e.returnValue = ''; } });

  which.onchange = async () => {
    if (dirty && !await confirmBox('Leave this menu?', 'Your changes to it are not saved.', { ok: 'Leave it' })) { which.value = b.get().id || ''; return; }
    const pick = saved.find(s => s.id === which.value);
    menu = pick ? pick.menu : blankMenu();
    name.value = menu.name;
    b.set(menu);
    setParams({ id: pick ? pick.id : null, from: null });
    mark(false);
  };
  const save = async () => {
    const m = b.get();
    m.name = name.value.trim() || 'Main menu';
    const r = await api('library/menus', { method: 'POST', json: { menu: m, html: menuHtml(m) } });
    m.id = r.id;
    saved = [r, ...saved.filter(s => s.id !== r.id)];
    fillWhich();
    setParams({ id: r.id, from: null });
    mark(false);
    return r;
  };
  const sv = page.querySelector('[data-save]');
  if (sv) sv.onclick = () => save().then(() => toast('Menu saved. Open it again here any time.', 'ok')).catch(fail);
  page.querySelector('[data-copy]').onclick = () => copyText(b.html()).then(() => toast('Copied'));
  const blk = page.querySelector('[data-block]');
  if (blk) blk.onclick = () => saveToBlocks(name.value.trim() || 'Main menu', 'Menus', b.html());
  page.querySelector('[data-one]').onclick = async () => {
    try { if (can('blocks.manage')) await save(); } catch (err) { return fail(err); }
    addToPage({ name: name.value || 'Menu', cat: 'mega-menus', size: 'nav', header: true }, { html: b.html(), can: p => p !== 'pages.edit' && can(p) });
  };
  const all = page.querySelector('[data-all]');
  if (all) all.onclick = async () => {
    try { if (can('blocks.manage')) await save(); } catch (err) { return fail(err); }
    await applyHeader(b.html());
  };
}

// ---------------------------------------------------------------- the builder in a dialog (page editor)
// onUse(html, menu) puts it on the page. Resolves when the dialog closes.
export function builderDialog({ menu = null, html = '', title = 'Mega menu builder', useLabel = 'Use it on this page', onUse, can = () => true }) {
  let m = menu || (html ? menuFromHtml(html) : blankMenu());
  const box = h('<div class="mm-dialog"></div>');
  const nameRow = h(`<div class="mm-name"><label class="mm-label" for="mm-dname">Name of this menu</label><input class="input" id="mm-dname" maxlength="80"></div>`);
  nameRow.querySelector('input').value = m.name || 'Main menu';
  box.append(nameRow);
  const holder = h('<div></div>');
  box.append(holder);
  const b = mountBuilder(holder, { menu: m });
  const save = async () => {
    const cur = b.get();
    cur.name = nameRow.querySelector('input').value.trim() || 'Main menu';
    if (!can('blocks.manage')) return cur;
    const r = await api('library/menus', { method: 'POST', json: { menu: cur, html: menuHtml(cur) } });
    cur.id = r.id;
    return cur;
  };
  const d = modal({ title, body: box, size: 'full', actions: [
    { label: 'Cancel' },
    { label: useLabel, kind: 'primary', onClick: async () => { const cur = await save(); await onUse(menuHtml(cur), cur); } },
  ] });
  d.el.querySelector('.modal').classList.add('mm-modal');
  return d;
}
