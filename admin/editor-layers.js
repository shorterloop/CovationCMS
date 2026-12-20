// Layers: the page as a tree people can read, search, rearrange and protect.
// Human names (from headings, labels, alt text and roles, never CSS classes), a real WAI-ARIA tree, drag and drop
// with refusals that say why, multi-select, rename (data-cms-name), lock (data-cms-lock), show or hide per device
// (cms-hide-desktop / -tablet / -phone, styled by a <style data-cms-style="layers"> the page carries),
// quick filters including Problems, and a Headings outline. Every action is one undo step.
// features/layers.py strips data-cms-name and data-cms-lock from what visitors get.
import { esc, h, toast, confirmBox } from './common.js';

const VOID = /^(IMG|INPUT|TEXTAREA|SELECT|VIDEO|AUDIO|IFRAME|BR|HR|SOURCE|TRACK|EMBED|OBJECT|CANVAS|PICTURE|svg|SVG|META|LINK)$/;
const TEXTISH = /^(P|H[1-6]|SPAN|LABEL|A|BUTTON|STRONG|EM|B|I|U|S|SMALL|CODE|MARK|SUB|SUP|SUMMARY|FIGCAPTION|CITE|Q|DT|TD|TH|LEGEND|OPTION)$/;
const PHRASING = /^(A|SPAN|STRONG|EM|B|I|U|S|SMALL|CODE|MARK|SUB|SUP|IMG|BR|ABBR|TIME|CITE|Q|KBD|VAR|PICTURE)$/;
const LANDMARK = { HEADER: 'Header', FOOTER: 'Footer', MAIN: 'Main content', ASIDE: 'Sidebar', ARTICLE: 'Article', FORM: 'Form' };
const PART_NAMES = { header: 'Header', footer: 'Footer', menu: 'Menu', nav: 'Navigation', 'mobile-menu': 'Phone menu', drawer: 'Drawer', 'cookie-notice': 'Cookie notice' };
const DEVICES = [['desktop', 'Desktop'], ['tablet', 'Tablet'], ['phone', 'Phone']];
const HIDE = d => `cms-hide-${d}`;
const LAYERS_CSS = `@media (min-width: 1025px) { .cms-hide-desktop { display: none !important; } }
@media (min-width: 601px) and (max-width: 1024px) { .cms-hide-tablet { display: none !important; } }
@media (max-width: 600px) { .cms-hide-phone { display: none !important; } }
.cms-columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); gap: clamp(16px, 3vw, 32px); align-items: start; }`;

const SVG = {
  section: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/>',
  landmark: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 8h18M3 16h18"/>',
  group: '<path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/>',
  columns: '<rect x="3" y="4" width="7" height="16" rx="1.5"/><rect x="14" y="4" width="7" height="16" rx="1.5"/>',
  text: '<path d="M4 6h16M4 11h16M4 16h10"/>',
  picture: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>',
  button: '<rect x="3" y="8" width="18" height="8" rx="4"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
  list: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r=".8"/><circle cx="4.5" cy="12" r=".8"/><circle cx="4.5" cy="18" r=".8"/>',
  form: '<rect x="3" y="4" width="18" height="5" rx="1.5"/><rect x="3" y="12" width="18" height="5" rx="1.5"/>',
  video: '<rect x="3" y="5" width="14" height="14" rx="2"/><path d="m17 10 4-2v8l-4-2"/>',
  embed: '<path d="m8 8-4 4 4 4M16 8l4 4-4 4"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  quote: '<path d="M7 7h4v4c0 3-2 5-4 6M15 7h4v4c0 3-2 5-4 6"/>',
  shared: '<circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="m8.2 10.8 7.6-3.6M8.2 13.2l7.6 3.6"/>',
  access: '<circle cx="12" cy="4.5" r="1.6"/><path d="M5 8.5 12 10l7-1.5M12 10v5M9 21l3-6 3 6"/>',
  chev: '<path d="m9 6 6 6-6 6"/>',
  eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff: '<path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4M6.6 6.6C3.8 8.3 2 12 2 12s3.5 7 10 7a9.6 9.6 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  unlock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/>',
  more: '<circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/>',
  warn: '<path d="M12 3 2 20h20L12 3Z"/><path d="M12 10v4M12 17h.01"/>',
  desktop: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
  tablet: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M11 18h2"/>',
  phone: '<rect x="7" y="3" width="10" height="18" rx="2"/><path d="M11 18h2"/>',
  expand: '<path d="m7 9 5-5 5 5M7 15l5 5 5-5"/>', collapse: '<path d="m7 4 5 5 5-5M7 20l5-5 5 5"/>',
  check: '<path d="m5 12 5 5L20 7"/>',
};
const svg = (k, cls = '') => `<svg viewBox="0 0 24 24" aria-hidden="true"${cls ? ` class="${cls}"` : ''}>${SVG[k] || SVG.group}</svg>`;
const clip = (s, n) => (s.length > n ? s.slice(0, n - 1).trimEnd() + '…' : s);
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);

// ---------------------------------------------------------------- names people understand
function cssOf(el) { try { return el.ownerDocument.defaultView.getComputedStyle(el); } catch (e) { return null; } }
function shown(el) { const s = cssOf(el); return !s || s.display !== 'none'; }
// The words of an element, with " · " between separate elements ("Privacy · Terms"), never run together.
export function textOf(el, max = 70) {
  const parts = []; let cur = '', len = 0;
  const flush = () => { const t = cur.replace(/\s+/g, ' ').trim(); if (t) { parts.push(t); len += t.length; } cur = ''; };
  const walk = n => {
    for (const c of n.childNodes) {
      if (len > max * 2) return;
      if (c.nodeType === 3) { cur += c.data; continue; }
      if (c.nodeType !== 1 || /^(SCRIPT|STYLE|TEMPLATE|NOSCRIPT|CMS-UI|svg|SVG)$/.test(c.tagName)) continue;
      if (c.tagName === 'BR') { cur += ' '; continue; }
      if (c.tagName === 'IMG') { const a = (c.getAttribute('alt') || '').trim(); if (a) { flush(); cur = a; flush(); } continue; }
      const s = cssOf(c);
      if (s && s.display === 'none') continue;
      if (s && /^(inline|contents)$/.test(s.display)) walk(c); else { flush(); walk(c); flush(); }
    }
  };
  walk(el); flush();
  return clip(parts.join(' · '), max);
}
// What a screen reader would announce for a link or a button.
const accName = el => ((el.textContent || '').replace(/\s+/g, ' ').trim() || el.getAttribute('aria-label') || el.getAttribute('title')
  || [...new Set([...el.querySelectorAll('img[alt], [aria-label]')].map(i => i.getAttribute('alt') || i.getAttribute('aria-label')))].join(' ').trim()
  || [...el.querySelectorAll('svg title')].map(x => x.textContent).join(' ').trim() || '').slice(0, 80);
const headingIn = el => [...el.querySelectorAll('h1, h2, h3, h4')].find(shown);
const classWords = el => (el.getAttribute('class') || '').toLowerCase();
const buttonish = el => el.tagName === 'BUTTON' || (el.tagName === 'A' && /(^|[\s_-])(btn|button|cta)/.test(classWords(el))) || el.getAttribute('role') === 'button';
export const isA11yHelper = el => (el.tagName === 'A' && /^#/.test(el.getAttribute('href') || '') && (/skip/.test(classWords(el)) || /^skip\b/i.test((el.textContent || '').trim())))
  || /(^|\s)(sr-only|visually-hidden|screen-reader-text|screen-reader-only)(\s|$)/.test(classWords(el)) || el.hasAttribute('aria-live');
function sideBySide(el) {
  const s = cssOf(el); if (!s) return false;
  const kids = [...el.children].filter(c => shown(c) && c.getBoundingClientRect().height > 0);
  if (kids.length < 2) return false;
  if (s.display.includes('grid')) return s.gridTemplateColumns.split(' ').length > 1;
  if (s.display.includes('flex')) return !s.flexDirection.startsWith('column') && Math.abs(kids[0].getBoundingClientRect().top - kids[1].getBoundingClientRect().top) < 8;
  return false;
}
// { kind (icon), type ("Heading 2", "Footer columns"), text (what it says), level (headings) }
export function describe(el) {
  const t = el.tagName, cls = classWords(el), part = el.getAttribute('data-part');
  const label = (el.getAttribute('aria-label') || '').trim();
  const inside = el.parentElement && el.parentElement.closest('header, footer, nav, [data-part]');
  const where = inside ? (inside.getAttribute('data-part') ? (PART_NAMES[inside.getAttribute('data-part')] || cap(inside.getAttribute('data-part').replace(/-/g, ' '))) : { HEADER: 'Header', FOOTER: 'Footer', NAV: 'Menu' }[inside.tagName]) : '';
  const within = word => (where ? `${where} ${word.toLowerCase()}` : word);
  const titled = () => { const hd = headingIn(el); return label || (hd ? textOf(hd, 60) : textOf(el, 60)); };
  if (part) return { kind: 'shared', type: PART_NAMES[part] || cap(part.replace(/-/g, ' ')), text: label || '' };
  if (isA11yHelper(el)) return { kind: 'access', type: t === 'A' ? 'Skip link' : 'Screen reader text', text: textOf(el, 50) };
  if (/^H[1-6]$/.test(t)) return { kind: 'heading', type: `Heading ${t[1]}`, text: textOf(el, 70), level: +t[1] };
  if (t === 'P' || t === 'SMALL' || t === 'LABEL' || t === 'SPAN') return { kind: 'text', type: /eyebrow|kicker|overline/.test(cls) ? 'Eyebrow' : /lede|lead|intro/.test(cls) ? 'Intro text' : 'Text', text: textOf(el, 70) };
  if (t === 'A' && /(^|[\s_-])(brand|logo)/.test(cls)) return { kind: 'picture', type: 'Logo', text: accName(el) };
  if (t === 'A') return buttonish(el) ? { kind: 'button', type: 'Button', text: textOf(el, 50) || label } : { kind: 'link', type: 'Link', text: textOf(el, 50) || label || el.getAttribute('href') || '' };
  if (t === 'BUTTON') return { kind: 'button', type: 'Button', text: textOf(el, 50) || label };
  if (t === 'IMG') return { kind: 'picture', type: /logo/.test(cls + ' ' + (el.getAttribute('src') || '')) ? 'Logo' : 'Picture', text: (el.getAttribute('alt') || '').trim() };
  if (t === 'PICTURE' || t === 'FIGURE') { const img = el.querySelector('img'); return { kind: 'picture', type: t === 'FIGURE' ? 'Figure' : 'Picture', text: img ? (img.getAttribute('alt') || '').trim() : textOf(el, 50) }; }
  if (t === 'VIDEO') return { kind: 'video', type: 'Video', text: label || el.getAttribute('title') || '' };
  if (t === 'IFRAME') return { kind: 'embed', type: 'Embed', text: el.getAttribute('title') || '' };
  if (t === 'UL' || t === 'OL') { const n = [...el.children].filter(c => c.tagName === 'LI').length; return { kind: 'list', type: within('List'), text: `${n} item${n === 1 ? '' : 's'}` }; }
  if (t === 'LI') return { kind: 'list', type: 'List item', text: textOf(el, 60) };
  if (inside && /(panel|dropdown|mega|submenu|flyout)/.test(cls) && !/(__|-)(inner|main|wrap)/.test(cls)) return { kind: 'menu', type: 'Dropdown', text: label || (headingIn(el) ? textOf(headingIn(el), 50) : textOf(el, 50)) };
  if (t === 'NAV') return { kind: 'menu', type: 'Navigation', text: label || textOf(el, 60) };
  if (t === 'FORM') return { kind: 'form', type: 'Form', text: label || (headingIn(el) ? textOf(headingIn(el), 50) : '') };
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(t)) return { kind: 'form', type: 'Field', text: el.getAttribute('placeholder') || el.getAttribute('name') || '' };
  if (t === 'BLOCKQUOTE') return { kind: 'quote', type: 'Quote', text: textOf(el, 60) };
  if (t === 'TABLE') return { kind: 'list', type: 'Table', text: label };
  if (t === 'DETAILS') return { kind: 'list', type: 'Question', text: el.querySelector('summary') ? textOf(el.querySelector('summary'), 60) : '' };
  if (LANDMARK[t]) return { kind: 'landmark', type: LANDMARK[t], text: t === 'MAIN' ? '' : label };
  if (/hero/.test(cls) || (t === 'SECTION' && el.parentElement && /^(MAIN|BODY)$/.test(el.parentElement.tagName) && el === [...el.parentElement.children].find(c => c.tagName === 'SECTION') && el.querySelector('h1'))) return { kind: 'section', type: 'Hero', text: titled() };
  if (t === 'SECTION') return { kind: 'section', type: 'Section', text: titled() };
  if (/legal|copyright|colophon/.test(cls)) return { kind: 'text', type: within('Legal line'), text: textOf(el, 60) };
  if (/(^|[\s_-])(cta|call-to-action)/.test(cls)) return { kind: 'section', type: 'Call to action', text: titled() };
  if (/(^|[\s_-])logo/.test(cls)) return { kind: 'picture', type: 'Logo', text: textOf(el, 40) };
  if (/(^|[\s_-])(actions|buttons|btns|ctas)(\s|$|_|-)/.test(cls)) return { kind: 'button', type: 'Buttons', text: textOf(el, 60) };
  if (/(^|[\s_-])card(\s|$|_|-)/.test(cls)) return { kind: 'group', type: 'Card', text: titled() };
  if (sideBySide(el)) return { kind: 'columns', type: within('Columns'), text: `${[...el.children].filter(shown).length} side by side` };
  if (/(^|[\s_-])(section|band|banner|panel|feature)/.test(cls)) return { kind: 'section', type: 'Section', text: titled() };
  const hd = headingIn(el);
  return { kind: 'group', type: within('Group'), text: label || (hd ? textOf(hd, 60) : textOf(el, 60)) };
}
// A short name for the page's own labels (hover tag, breadcrumbs, toolbar): a person's name first, else type and words.
export function nameFor(el, max = 34) {
  const own = (el.getAttribute('data-cms-name') || '').trim();
  if (own) return clip(own, max);
  const d = describe(el);
  if (el.getAttribute('data-part')) return `${d.type} (shared)`;
  return d.text && max > 14 ? `${d.type} “${clip(d.text, Math.max(10, max - d.type.length - 3))}”` : d.type;
}

// ---------------------------------------------------------------- the panel
export function setupLayers(E) {
  const $ = id => document.getElementById(id);
  const panel = $('layersPanel'), tree = $('layerTree'), filter = $('layerFilter');
  const ID = E.ID;
  const isOpen = () => panel.classList.contains('open');
  const KEY = () => `cms-layers:/admin/${E.page}`;
  let view = localStorage.getItem('cms-layers-view') === 'outline' ? 'outline' : 'tree';
  let quick = '';
  let openKeys = null;                                      // expanded rows, by position in the page, remembered per page
  const picked = new Set();                                 // ids of the rows picked with ⇧ or ⌘
  let anchorId = null, focusId = null, renaming = null, timer = 0, problems = new Map(), rows = [];
  const viewOf = id => E.viewOf(id);
  const idOf = el => el.getAttribute(ID);
  const lockedOf = el => el && el.closest('[data-cms-lock]');

  // ---- what the tree shows
  function kidsOf(el) {
    const out = [];
    for (const c of el.children) {
      if (c === (E.ui && E.ui.host) || /^(SCRIPT|STYLE|LINK|META|TEMPLATE|NOSCRIPT|BR|SOURCE|TRACK|svg|SVG)$/.test(c.tagName) || c.localName === 'svg' || c.id === 'cms-reveal') continue;
      const s = cssOf(c), d = s ? s.display : '';
      if (!c.hasAttribute(ID) || ((d === 'inline' || d === 'contents') && !/^(A|IMG|BUTTON|LABEL|INPUT|SELECT|TEXTAREA)$/.test(c.tagName))) { out.push(...kidsOf(c)); continue; }
      out.push(c);
    }
    return out;
  }
  // A plain box holding just one more plain box (theme scaffolding: .panel > .panel__inner > .panel__main) is one row.
  const plain = el => /^(DIV|SPAN)$/.test(el.tagName) && !el.getAttribute('data-part') && !el.hasAttribute('data-cms-name') && !el.hasAttribute('data-cms-lock')
    && ![...el.childNodes].some(n => n.nodeType === 3 && n.data.trim());
  function deepest(el) {
    let x = el;
    for (let i = 0; i < 8 && plain(x); i++) { const k = kidsOf(x); if (k.length !== 1 || !plain(k[0])) break; x = k[0]; }
    return x;
  }
  const rowKids = el => kidsOf(deepest(el));
  const keyOf = el => { const p = []; for (let e = el; e && e.parentElement && e !== e.ownerDocument.body; e = e.parentElement) p.unshift([...e.parentElement.children].indexOf(e)); return p.join('.'); };
  function loadOpen() {
    if (openKeys) return;
    try { openKeys = new Set(JSON.parse(localStorage.getItem(KEY())) || []); } catch (e) { openKeys = new Set(); }
    if (!openKeys.size && E.doc) { const m = E.doc.querySelector('main'); if (m) for (let e = m; e && e !== E.doc.body; e = e.parentElement) openKeys.add(keyOf(e)); }
  }
  const saveOpen = () => { try { localStorage.setItem(KEY(), JSON.stringify([...openKeys].slice(-400))); } catch (e) { /* full */ } };
  const isExpanded = el => openKeys.has(keyOf(el));
  const setExpanded = (el, on) => { on ? openKeys.add(keyOf(el)) : openKeys.delete(keyOf(el)); saveOpen(); };
  const parentLayer = el => { for (let p = el.parentElement; p && p !== E.doc.body; p = p.parentElement) if (p.hasAttribute(ID) && rowKids(p).includes(el)) return p; return null; };

  const hiddenHere = el => !shown(el) || el.closest('[hidden]') && !el.hasAttribute(E.SHOWN);
  const devicesHidden = el => DEVICES.filter(([d]) => el.classList.contains(HIDE(d))).map(([, n]) => n);

  // ---- problems: missing alt text, empty links and buttons, heading levels
  function findProblems() {
    problems = new Map();
    const add = (el, msg) => { const id = idOf(el); if (!id) return; (problems.get(id) || problems.set(id, []).get(id)).push(msg); };
    const body = E.doc.body;
    for (const img of body.querySelectorAll('img')) if (!img.hasAttribute('alt') && img.getAttribute('aria-hidden') !== 'true') add(img, 'No alt text: screen readers can’t describe this picture');
    for (const a of body.querySelectorAll('a[href], button')) {
      if (a.closest('cms-ui')) continue;
      if (!accName(a) && !a.getAttribute('aria-labelledby')) add(a, a.tagName === 'A' ? 'Empty link: it says nothing to screen readers' : 'Empty button: it says nothing to screen readers');
    }
    let last = 0, h1s = 0;
    for (const hd of body.querySelectorAll('h1, h2, h3, h4, h5, h6')) {
      if (!shown(hd) && !hd.closest(`[${E.SHOWN}]`)) continue;
      const n = +hd.tagName[1];
      if (!(hd.textContent || '').trim()) add(hd, 'Empty heading');
      if (n === 1 && ++h1s > 1) add(hd, 'More than one main heading (H1) on the page');
      if (last && n > last + 1) add(hd, `Skips a level: H${last} then H${n}`);
      last = n;
    }
  }

  // ---- drawing
  function schedule() { if (!isOpen()) return; clearTimeout(timer); timer = setTimeout(draw, 250); }
  function matches(el) {
    const d = describe(el), q = filter.value.trim().toLowerCase();
    const t = el.tagName;
    const ok = !quick || {
      headings: /^H[1-6]$/.test(t), pictures: d.kind === 'picture' || t === 'VIDEO', links: t === 'A' && !buttonish(el), buttons: d.kind === 'button' && d.type === 'Button',
      forms: d.kind === 'form', hidden: hiddenHere(el) || devicesHidden(el).length > 0 || el.hasAttribute(E.SHOWN), problems: problems.has(idOf(el)),
    }[quick];
    if (!ok) return false;
    if (!q) return true;
    return `${el.getAttribute('data-cms-name') || ''} ${d.type} ${d.text} ${el.getAttribute('class') || ''}`.toLowerCase().includes(q);
  }
  function draw() {
    if (!E.doc || !E.doc.body || !E.ui) { tree.innerHTML = '<div class="ed-empty"><span class="ed-spinner"></span>Reading the page…</div>'; return; }
    loadOpen();
    findProblems();
    drawChips();
    if (view === 'outline') { drawOutline(); return; }
    const keepScroll = tree.scrollTop, hadFocus = tree.contains(document.activeElement);
    const filtering = !!(quick || filter.value.trim());
    const sel = E.sel;
    if (sel && !filtering) for (let p = parentLayer(sel); p; p = parentLayer(p)) openKeys.add(keyOf(p));
    rows = [];
    const frag = document.createDocumentFragment();
    let count = 0, found = 0;
    const visit = (el, depth, list) => {
      const kids = el === E.doc.body ? kidsOf(el) : rowKids(el);
      for (let i = 0; i < kids.length; i++) {
        if (++count > 3000) return false;
        const c = kids[i];
        if (filtering) {
          const sub = [];
          const hit = matches(c);
          visit(c, depth + 1, sub);
          if (hit) found++;
          if (hit || sub.length) { list.push(row(c, depth, true, hit, i, kids.length, !!sub.length)); list.push(...sub); }
        } else {
          const grand = rowKids(c);
          const open = grand.length && isExpanded(c);
          list.push(row(c, depth, open, false, i, kids.length, grand.length > 0));
          if (open) visit(c, depth + 1, list);
        }
      }
      return true;
    };
    const list = [];
    visit(E.doc.body, 0, list);
    for (const r of list) frag.append(r);
    tree.innerHTML = '';
    tree.setAttribute('aria-multiselectable', 'true');
    if (!list.length) tree.append(h(`<div class="ed-empty">${svg('group')}<strong>${filtering ? 'Nothing matches' : 'This page is empty'}</strong>${filtering ? 'Try other words or another filter.' : 'Add a section from Add.'}</div>`));
    tree.append(frag);
    rows = list;
    $('layerCount').textContent = filtering ? `${found} match${found === 1 ? '' : 'es'}` : '';
    tree.scrollTop = keepScroll;
    const target = tree.querySelector(`[data-id="${focusId}"]`) || tree.querySelector('.is-on') || tree.querySelector('.ed-lyr__row');
    if (target) { target.tabIndex = 0; if (hadFocus) target.focus({ preventScroll: true }); }
    const on = tree.querySelector('.is-on');
    if (on && !hadFocus) on.scrollIntoView({ block: 'nearest' });
    drawFoot();
  }
  function row(el, depth, open, hit, pos, size, hasKids) {
    const id = idOf(el), d = describe(el), own = (el.getAttribute('data-cms-name') || '').trim();
    const sel = E.sel, probs = problems.get(id) || [];
    const devs = devicesHidden(el), locked = el.hasAttribute('data-cms-lock'), inLock = !locked && lockedOf(el);
    const r = h(`<div class="ed-lyr__row" role="treeitem" tabindex="-1" draggable="true" data-id="${id}" aria-level="${depth + 1}" aria-posinset="${pos + 1}" aria-setsize="${size}" style="--d:${depth}">
      <span class="ed-lyr__twist" aria-hidden="true">${hasKids ? svg('chev') : ''}</span>
      <span class="ed-lyr__icon" aria-hidden="true">${d.level ? `<b>H${d.level}</b>` : svg(d.kind)}</span>
      <span class="ed-lyr__label"><span class="ed-lyr__line"><span class="ed-lyr__type"></span><span class="ed-lyr__text"></span></span><span class="ed-lyr__cls"></span></span>
      <span class="ed-lyr__badges"></span>
      <span class="ed-lyr__acts">
        <button type="button" class="ed-lyr__act" data-act="eye" tabindex="-1" title="Show or hide on desktop, tablet and phone" aria-label="Show or hide on devices">${svg(devs.length ? 'eyeOff' : 'eye')}</button>
        <button type="button" class="ed-lyr__act" data-act="lock" tabindex="-1" title="${locked ? 'Unlock: allow edits and moves' : 'Lock: stop accidental edits and moves'}" aria-label="${locked ? 'Unlock' : 'Lock'}">${svg(locked ? 'lock' : 'unlock')}</button>
        <button type="button" class="ed-lyr__act" data-act="more" tabindex="-1" title="More actions (right-click)" aria-label="More actions" aria-haspopup="menu">${svg('more')}</button>
      </span></div>`);
    r._el = el;
    if (hasKids) r.setAttribute('aria-expanded', String(!!open));
    const type = r.querySelector('.ed-lyr__type'), text = r.querySelector('.ed-lyr__text');
    if (own) { type.textContent = own; text.textContent = d.type; text.classList.add('is-kind'); }
    else { type.textContent = d.type; if (d.text) mark(text, `“${d.text}”`); }
    const q = filter.value.trim();
    if (q && hit) for (const n of [type, text]) mark(n, n.textContent, q);
    const cls = (el.getAttribute('class') || '').trim().split(/\s+/).filter(c => !/^cms-/.test(c)).slice(0, 2).join(' ');
    if (cls) { r.querySelector('.ed-lyr__cls').textContent = '.' + cls.replace(/ /g, ' .'); }
    r.title = [own || `${d.type}${d.text ? ` “${d.text}”` : ''}`, cls && `Class: ${cls}`, ...probs].filter(Boolean).join('\n');
    const badges = r.querySelector('.ed-lyr__badges');
    const badge = (cls2, ico, label, tip) => badges.append(h(`<span class="ed-lyr__badge ${cls2}" title="${esc(tip)}">${ico ? svg(ico) : ''}${label ? `<span>${esc(label)}</span>` : ''}</span>`));
    if (el.getAttribute('data-part')) badge('is-shared', 'shared', 'Shared', 'Shared: changes on every page that has it');
    if (d.kind === 'access') badge('is-access', 'access', '', 'Needed for accessibility: keep it');
    if (locked) badge('is-lock', 'lock', '', 'Locked: unlock it to edit or move it');
    else if (inLock) r.classList.add('is-locked-in');
    if (devs.length) badge('is-devices', 'eyeOff', devs.length === 3 ? 'Hidden' : devs.join(', ').replace(/(.*), /, '$1 and '), `Hidden on ${devs.join(', ').toLowerCase()}`);
    else if (hiddenHere(el)) badge('is-hidden', '', 'Hidden', 'Not shown on this screen. Turn on Hidden parts to see it.');
    if (probs.length) badge('is-problem', 'warn', probs.length > 1 ? String(probs.length) : '', probs.join('\n'));
    else if (hasKids && !open && [...el.querySelectorAll(`[${ID}]`)].some(c => problems.has(idOf(c)))) badge('is-problem-in', 'warn', '', 'Something inside needs attention');
    if (hiddenHere(el) || devs.length) r.classList.add('is-dim');
    if (hit) r.classList.add('is-match');
    if (el === sel) { r.classList.add('is-on'); }
    if (el === sel || picked.has(id)) r.setAttribute('aria-selected', 'true'); else r.setAttribute('aria-selected', 'false');
    if (picked.has(id)) r.classList.add('is-picked');
    return r;
  }
  function mark(node, text, q) {
    node.textContent = '';
    if (!q) { node.textContent = text; return; }
    const i = text.toLowerCase().indexOf(q.toLowerCase());
    if (i < 0) { node.textContent = text; return; }
    node.append(text.slice(0, i), Object.assign(document.createElement('mark'), { textContent: text.slice(i, i + q.length) }), text.slice(i + q.length));
  }

  // ---- the Headings outline
  function drawOutline() {
    tree.innerHTML = '';
    tree.removeAttribute('aria-multiselectable');
    const heads = [...E.doc.body.querySelectorAll('h1, h2, h3, h4')].filter(x => x.hasAttribute(ID) && !x.closest('cms-ui'));
    if (!heads.length) { tree.append(h(`<div class="ed-empty">${svg('text')}<strong>No headings yet</strong>Headings give the page its structure for readers, Google and screen readers.</div>`)); return; }
    const q = filter.value.trim().toLowerCase();
    let n = 0;
    for (const hd of heads) {
      const lv = +hd.tagName[1], id = idOf(hd), probs = problems.get(id) || [], words = textOf(hd, 90) || '(empty)';
      if (q && !words.toLowerCase().includes(q)) continue;
      if (quick === 'problems' && !probs.length) continue;
      const r = h(`<div class="ed-lyr__row ed-lyr__row--outline" role="treeitem" tabindex="-1" data-id="${id}" aria-level="${lv}" style="--d:${lv - 1}">
        <span class="ed-lyr__icon" aria-hidden="true"><b>H${lv}</b></span><span class="ed-lyr__label"><span class="ed-lyr__line"><span class="ed-lyr__type"></span></span></span><span class="ed-lyr__badges"></span></div>`);
      r._el = hd;
      mark(r.querySelector('.ed-lyr__type'), words, q);
      if (!shown(hd)) r.classList.add('is-dim');
      if (probs.length) r.querySelector('.ed-lyr__badges').append(h(`<span class="ed-lyr__badge is-problem" title="${esc(probs.join('\n'))}">${svg('warn')}<span>${esc(clip(probs[0], 28))}</span></span>`));
      if (hd === E.sel) { r.classList.add('is-on'); r.setAttribute('aria-selected', 'true'); }
      tree.append(r); n++;
    }
    if (!n) tree.append(h('<div class="ed-empty"><strong>Nothing matches</strong></div>'));
    const first = tree.querySelector('.is-on') || tree.querySelector('.ed-lyr__row');
    if (first) first.tabIndex = 0;
    $('layerCount').textContent = `${heads.length} heading${heads.length === 1 ? '' : 's'}`;
    drawFoot();
  }

  // ---- quick filters and the footer
  const CHIPS = [['headings', 'Headings'], ['pictures', 'Pictures'], ['links', 'Links'], ['buttons', 'Buttons'], ['forms', 'Forms'], ['hidden', 'Hidden'], ['problems', 'Problems']];
  function drawChips() {
    const box = $('layerChips');
    if (!box.childElementCount) for (const [k, label] of CHIPS) {
      const b = h(`<button type="button" class="ed-lyr__chip${k === 'problems' ? ' ed-lyr__chip--warn' : ''}" data-q="${k}" aria-pressed="false">${k === 'problems' ? svg('warn') : ''}<span>${label}</span><b class="ed-lyr__chip-n" hidden></b></button>`);
      b.onclick = () => { quick = quick === k ? '' : k; draw(); };
      box.append(b);
    }
    let total = 0; problems.forEach(v => { total += v.length; });
    for (const b of box.children) {
      b.setAttribute('aria-pressed', String(b.dataset.q === quick));
      if (b.dataset.q === 'problems') { const n = b.querySelector('.ed-lyr__chip-n'); n.hidden = !total; n.textContent = total; b.title = total ? `${total} thing${total === 1 ? '' : 's'} to fix: missing alt text, empty links or buttons, heading levels` : 'No problems found'; }
    }
    document.querySelectorAll('[data-lview]').forEach(b => { b.classList.toggle('on', b.dataset.lview === view); b.setAttribute('aria-pressed', String(b.dataset.lview === view)); });
    $('layerExpand').hidden = $('layerCollapse').hidden = view === 'outline';
    const hb = $('layersBtn');
    if (hb) { let dot = hb.querySelector('.ed-rail__dot'); if (total && !dot) { dot = h('<span class="ed-rail__dot" aria-hidden="true"></span>'); hb.append(dot); } if (!total && dot) dot.remove(); }
  }
  function drawFoot() {
    const foot = $('layerFoot');
    const many = picked.size > 1;
    foot.innerHTML = '';
    if (many) {
      foot.append(h(`<div class="ed-lyr__multi"><strong>${picked.size} picked</strong>
        <button type="button" class="btn btn-sm btn-ghost" data-m="dup">Duplicate</button>
        <button type="button" class="btn btn-sm btn-ghost" data-m="hide">Show or hide…</button>
        <button type="button" class="btn btn-sm btn-ghost" data-m="lock">Lock</button>
        <button type="button" class="btn btn-sm btn-ghost ed-lyr__danger" data-m="del">Delete</button>
        <button type="button" class="ed-icon" data-m="clear" title="Clear the picks (Esc)" aria-label="Clear the picks"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>`));
      foot.querySelectorAll('[data-m]').forEach(b => { b.onclick = () => groupAction(b.dataset.m, b); });
    } else {
      foot.append(h(`<p class="ed-lyr__hint" id="layerHint">${view === 'outline' ? 'Click a heading to go to it.' : 'Drag to move · ⇧ or ⌘-click to pick several · Right-click for more · F2 renames'}</p>`));
    }
  }
  const hint = (text, bad = false) => { const p = $('layerHint'); if (!p) return; p.textContent = text; p.classList.toggle('is-bad', bad); };
  const resetHint = () => { if (picked.size < 2) drawFoot(); };

  // ---- selection, hover, keeping in step with the page
  function mark2() {
    if (!isOpen()) return;
    const sel = E.sel;
    const hit = sel && tree.querySelector(`.ed-lyr__row[data-id="${idOf(sel)}"]`);
    if (sel && !hit && view === 'tree' && !(quick || filter.value.trim())) { draw(); return; }
    tree.querySelectorAll('.is-on').forEach(r => { r.classList.remove('is-on'); if (!picked.has(r.dataset.id)) r.setAttribute('aria-selected', 'false'); });
    if (hit) {
      hit.classList.add('is-on'); hit.setAttribute('aria-selected', 'true');
      if (!tree.contains(document.activeElement)) { roving(hit); hit.scrollIntoView({ block: 'nearest' }); }
    }
  }
  function roving(r) { tree.querySelectorAll('[tabindex="0"]').forEach(x => { x.tabIndex = -1; }); r.tabIndex = 0; focusId = r.dataset.id; }
  function choose(el, { scroll = true } = {}) {
    if (!el || !el.isConnected) { draw(); return; }
    if (hiddenHere(el) || devicesHidden(el).length) {
      if (!$('showHidden').checked) { E.showHidden(true); toast('Hidden parts are shown on the page now, faded, so you can work on them.'); }
    }
    if (scroll) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
    E.select(el);
    setTimeout(E.place, 420);
  }
  const hover = el => { if (E.ui && el && el !== E.sel && shown(el)) { const r = E.boxTo(E.ui.hover, el); E.ui.hoverTag.textContent = nameFor(el); E.ui.hoverTag.classList.toggle('below', !!r && r.top < 22); } };
  const unhover = () => { if (E.ui) E.ui.hover.style.display = 'none'; };

  tree.addEventListener('mouseover', e => { const r = e.target.closest('.ed-lyr__row'); if (r && r._el) hover(r._el); });
  tree.addEventListener('mouseleave', unhover);
  tree.addEventListener('focusin', e => { const r = e.target.closest('.ed-lyr__row'); if (r) { roving(r); hover(r._el); } });
  tree.addEventListener('click', e => {
    const r = e.target.closest('.ed-lyr__row');
    if (!r || !r._el || renaming) return;
    const el = r._el, act = e.target.closest('[data-act]');
    if (act) { e.stopPropagation(); rowAction(act.dataset.act, el, act); return; }
    if (e.target.closest('.ed-lyr__twist') && r.hasAttribute('aria-expanded')) { setExpanded(el, r.getAttribute('aria-expanded') !== 'true'); draw(); return; }
    if (view === 'tree' && (e.metaKey || e.ctrlKey)) { togglePick(el); return; }
    if (view === 'tree' && e.shiftKey) { rangePick(el); return; }
    picked.clear();
    anchorId = idOf(el);
    roving(r);
    choose(el);
    drawFoot();
  });
  tree.addEventListener('dblclick', e => { const r = e.target.closest('.ed-lyr__row'); if (r && r._el && view === 'tree' && !e.target.closest('[data-act], .ed-lyr__twist')) rename(r._el); });
  tree.addEventListener('contextmenu', e => {
    const r = e.target.closest('.ed-lyr__row');
    if (!r || !r._el || view !== 'tree') return;
    e.preventDefault();
    if (picked.size > 1 && picked.has(r.dataset.id)) { groupMenu({ x: e.clientX, y: e.clientY }); return; }
    if (r._el !== E.sel) { picked.clear(); choose(r._el, { scroll: false }); }
    menu(r._el, { x: e.clientX, y: e.clientY });
  });
  function togglePick(el) {
    const id = idOf(el);
    if (!picked.size && E.sel && E.sel !== el) picked.add(idOf(E.sel));
    picked.has(id) ? picked.delete(id) : picked.add(id);
    anchorId = id;
    draw();
  }
  function rangePick(el) {
    const ids = rows.map(r => r.dataset.id), a = ids.indexOf(anchorId || (E.sel && idOf(E.sel))), b = ids.indexOf(idOf(el));
    if (a < 0 || b < 0) { togglePick(el); return; }
    picked.clear();
    for (let i = Math.min(a, b); i <= Math.max(a, b); i++) picked.add(ids[i]);
    draw();
  }
  // The picked elements, outermost only (a picked section and its heading move as one).
  function pickedEls() {
    const els = [...picked].map(viewOf).filter(Boolean);
    return els.filter(el => !els.some(o => o !== el && o.contains(el)));
  }

  // ---- keyboard: the WAI-ARIA tree pattern, plus moves and edits
  tree.addEventListener('keydown', e => {
    const r = e.target.closest('.ed-lyr__row');
    if (!r || renaming || e.target.closest('input')) return;
    const all = [...tree.querySelectorAll('.ed-lyr__row')], i = all.indexOf(r), el = r._el;
    const mod = e.metaKey || e.ctrlKey;
    const go = n => { if (!n) return; roving(n); n.focus(); n.scrollIntoView({ block: 'nearest' }); if (e.shiftKey && view === 'tree') rangePick(n._el); };
    const handled = () => { e.preventDefault(); e.stopPropagation(); };
    if (e.altKey && view === 'tree' && /^Arrow/.test(e.key)) { handled(); keyMove(e.key, picked.size > 1 ? pickedEls() : [el]); return; }
    switch (e.key) {
      case 'ArrowDown': handled(); go(all[i + 1]); return;
      case 'ArrowUp': handled(); go(all[i - 1]); return;
      case 'Home': handled(); go(all[0]); return;
      case 'End': handled(); go(all[all.length - 1]); return;
      case 'ArrowRight':
        handled();
        if (r.getAttribute('aria-expanded') === 'false') { setExpanded(el, true); focusId = r.dataset.id; draw(); }
        else if (r.getAttribute('aria-expanded') === 'true') go(all[i + 1]);
        return;
      case 'ArrowLeft': {
        handled();
        if (r.getAttribute('aria-expanded') === 'true') { setExpanded(el, false); focusId = r.dataset.id; draw(); return; }
        const lv = +r.getAttribute('aria-level');
        for (let j = i - 1; j >= 0; j--) if (+all[j].getAttribute('aria-level') < lv) { go(all[j]); return; }
        return;
      }
      case 'Enter': case ' ': handled(); picked.clear(); choose(el); drawFoot(); return;
      case 'F2': handled(); if (view === 'tree') rename(el); return;
      case 'Escape': if (picked.size) { handled(); picked.clear(); draw(); } return;
      case 'Delete': case 'Backspace': handled(); del(picked.size > 1 ? pickedEls() : [el]); return;
      case 'ContextMenu': handled(); { const b = r.getBoundingClientRect(); menu(el, { x: b.left + 40, y: b.bottom }); } return;
      default:
    }
    if (mod && e.key.toLowerCase() === 'd') { handled(); dup(picked.size > 1 ? pickedEls() : [el]); return; }
    if (mod && e.key.toLowerCase() === 'c') { handled(); E.select(el); E.copyBlock(); return; }
    if (mod && e.key.toLowerCase() === 'v') { handled(); E.select(el); E.pasteBlock(); return; }
    if (mod && e.key.toLowerCase() === 'a' && view === 'tree') { handled(); rows.forEach(x => picked.add(x.dataset.id)); draw(); return; }
    if (!mod && !e.altKey && e.key.length === 1 && /\S/.test(e.key)) {   // type-ahead
      const k = e.key.toLowerCase();
      const n = [...all.slice(i + 1), ...all.slice(0, i)].find(x => (x.querySelector('.ed-lyr__type').textContent || '').toLowerCase().startsWith(k));
      if (n) { handled(); go(n); }
    }
  });

  // ---- what may go where
  // Returns '' (fine), a reason it can't, or { ask } when it can after a confirmation.
  function canDrop(els, parent) {
    if (!parent) return 'There is nowhere to put it there';
    if (VOID.test(parent.tagName)) return `${describe(parent).type === 'Field' ? 'A form field' : 'A picture or a video'} can’t hold anything`;
    for (const el of els) {
      if (el === parent || el.contains(parent)) return 'A part can’t go inside itself';
      if (lockedOf(el)) return `${nameFor(el, 24)} is locked. Unlock it first.`;
      if (el.matches('a[href], button') || el.querySelector('a[href], button')) { const host = parent.closest('a, button'); if (host) return `A link or a button can’t go inside another one (${nameFor(host, 30)})`; }
      if (TEXTISH.test(parent.tagName) && !PHRASING.test(el.tagName)) return `${describe(parent).type} holds words only. Drop it beside it instead.`;
      if (/^(UL|OL)$/.test(parent.tagName) && el.tagName !== 'LI') return 'A list holds list items only. Drop it beside the list.';
      if (el.tagName === 'LI' && !/^(UL|OL|MENU)$/.test(parent.tagName)) return 'A list item belongs in a list';
      if (el.matches('header, footer, main') && parent.closest('p, a, button, li')) return `The ${describe(el).type.toLowerCase()} can’t go there`;
    }
    if (lockedOf(parent)) return `${nameFor(lockedOf(parent), 24)} is locked. Unlock it first.`;
    const from = els.map(el => el.parentElement && el.parentElement.closest('[data-part]')).find(Boolean), to = parent.closest('[data-part]');
    if (from && from !== to) return { ask: `Move it out of the shared ${from.getAttribute('data-part')}? It will leave the ${from.getAttribute('data-part')} on every page that has it.` };
    if (to && !els.every(el => to.contains(el))) return { ask: `Put it in the shared ${to.getAttribute('data-part')}? It will show on every page that has it.` };
    return '';
  }
  async function moveTo(els, parent, ref, verb = 'Moved') {
    const why = canDrop(els, parent);
    if (typeof why === 'string' && why) { toast(why, 'error'); hint(why, true); return false; }
    if (why && why.ask && !await confirmBox('Shared part', esc(why.ask), { ok: 'Move it' })) return false;
    if (ref && els.includes(ref)) ref = ref.nextElementSibling;
    const parentS = parent === E.doc.body ? E.src.body : E.srcOf(parent);
    if (!parentS) { toast('That can’t be moved there', 'error'); return false; }
    E.snapshot();
    for (const el of els) {
      const s = E.srcOf(el);
      parentS.insertBefore(s, ref && ref.hasAttribute(ID) ? E.srcOf(ref) : null);
      parent.insertBefore(el, ref);
    }
    E.markDirty(); E.refreshLinks();
    E.select(els[els.length - 1]);
    els[0].scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    undoToast(`${verb} ${els.length > 1 ? `${els.length} parts` : nameFor(els[0], 30)}`);
    draw();
    return true;
  }
  function keyMove(key, els) {
    if (!els.length) return;
    const first = els[0], last = els[els.length - 1];
    const parent = first.parentElement;
    const sib = (el, dir) => { let s = el[dir]; while (s && (!s.hasAttribute(ID) || s === (E.ui && E.ui.host))) s = s[dir]; return s; };
    if (key === 'ArrowUp') { const p = sib(first, 'previousElementSibling'); if (p) moveTo(els, parent, p); else hint('It is already first here. Alt+← moves it out.'); }
    if (key === 'ArrowDown') { const n = sib(last, 'nextElementSibling'); if (n) moveTo(els, parent, n.nextElementSibling); else hint('It is already last here. Alt+← moves it out.'); }
    if (key === 'ArrowLeft') { const up = parentLayer(first); if (up && up !== E.doc.body) moveTo(els, up.parentElement, up.nextElementSibling, 'Moved out'); else hint('It is already at the top level.'); }
    if (key === 'ArrowRight') { const p = sib(first, 'previousElementSibling'); if (p) { moveTo(els, deepest(p), null, 'Moved into'); setExpanded(p, true); } else hint('Nothing above it to go into.'); }
  }

  // ---- drag and drop
  let drag = null;
  const dropLine = h('<div class="ed-lyr__drop" aria-hidden="true" hidden></div>');
  tree.parentElement.style.position = 'relative';
  tree.parentElement.append(dropLine);
  tree.addEventListener('dragstart', e => {
    const r = e.target.closest && e.target.closest('.ed-lyr__row');
    if (!r || view !== 'tree' || renaming) { e.preventDefault(); return; }
    const els = picked.size > 1 && picked.has(r.dataset.id) ? pickedEls() : [r._el];
    const locked = els.find(lockedOf);
    if (locked) { e.preventDefault(); toast(`${nameFor(locked, 24)} is locked. Unlock it to move it.`, 'error'); return; }
    drag = { els, target: null };
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', els.map(nameFor).join(', '));
    const ghost = h(`<div class="ed-lyr__ghost">${esc(els.length > 1 ? `${els.length} parts` : nameFor(els[0], 40))}</div>`);
    document.body.append(ghost);
    e.dataTransfer.setDragImage(ghost, 12, 14);
    setTimeout(() => ghost.remove(), 0);
    tree.classList.add('is-dragging');
    els.forEach(el => tree.querySelector(`[data-id="${idOf(el)}"]`)?.classList.add('is-dragged'));
  });
  tree.addEventListener('dragover', e => {
    if (!drag) return;
    const r = e.target.closest('.ed-lyr__row');
    tree.querySelectorAll('.is-drop-in, .is-drop-no').forEach(x => x.classList.remove('is-drop-in', 'is-drop-no'));
    if (!r || !r._el) { dropLine.hidden = true; drag.target = null; return; }
    const el = r._el, b = r.getBoundingClientRect(), y = (e.clientY - b.top) / b.height;
    const holds = !VOID.test(el.tagName) && !(TEXTISH.test(el.tagName) && drag.els.some(d => !PHRASING.test(d.tagName)));
    const zone = holds ? (y < .28 ? 'before' : y > .72 ? 'after' : 'inside') : (y < .5 ? 'before' : 'after');
    const parent = zone === 'inside' ? deepest(el) : el.parentElement;
    const ref = zone === 'inside' ? null : zone === 'before' ? el : el.nextElementSibling;
    const why = canDrop(drag.els, parent);
    drag.target = { parent, ref, why, zone, el };
    if (typeof why === 'string' && why) {
      e.dataTransfer.dropEffect = 'none';
      r.classList.add('is-drop-no'); dropLine.hidden = true;
      hint(why, true);
      return;
    }
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    const host = tree.parentElement.getBoundingClientRect(), d = +getComputedStyle(r).getPropertyValue('--d') || 0;
    if (zone === 'inside') { r.classList.add('is-drop-in'); dropLine.hidden = true; hint(`Put inside ${nameFor(el, 30)}${why && why.ask ? ' (shared: asks first)' : ''}`); }
    else {
      dropLine.hidden = false;
      Object.assign(dropLine.style, { top: `${(zone === 'before' ? b.top : b.bottom) - host.top + tree.parentElement.scrollTop - 1}px`, left: `${b.left - host.left + 30 + d * 16}px`, right: '8px' });
      hint(`${zone === 'before' ? 'Before' : 'After'} ${nameFor(el, 30)}`);
    }
    const sb = tree.parentElement, sr = sb.getBoundingClientRect();
    if (e.clientY < sr.top + 30) sb.scrollTop -= 10; else if (e.clientY > sr.bottom - 30) sb.scrollTop += 10;
  });
  tree.addEventListener('dragleave', e => { if (!tree.contains(e.relatedTarget)) { dropLine.hidden = true; } });
  tree.addEventListener('drop', e => {
    if (!drag || !drag.target) return;
    e.preventDefault();
    const { parent, ref, zone, el } = drag.target, els = drag.els;
    endDrag();
    if (zone === 'inside') setExpanded(el, true);
    moveTo(els, parent, ref);
  });
  const endDrag = () => { drag = null; dropLine.hidden = true; tree.classList.remove('is-dragging'); tree.querySelectorAll('.is-drop-in, .is-drop-no, .is-dragged').forEach(x => x.classList.remove('is-drop-in', 'is-drop-no', 'is-dragged')); resetHint(); };
  tree.addEventListener('dragend', endDrag);

  // ---- actions
  function undoToast(message) {
    let box = document.querySelector('.toasts');
    if (!box) { box = h('<div class="toasts" role="status" aria-live="polite"></div>'); document.body.append(box); }
    box.querySelectorAll('.toast--undo').forEach(t => t.remove());
    const t = h(`<div class="toast toast--undo"><span></span><button type="button" class="toast__act">Undo</button></div>`);
    t.firstElementChild.textContent = message;
    t.querySelector('button').onclick = () => { t.remove(); E.undo(); setTimeout(draw, 60); };
    box.append(t);
    setTimeout(() => t.remove(), 6500);
  }
  const big = el => el.matches('section, header, footer, main, article, nav, [data-part]') || E.isSectionLike(el) || el.parentElement === E.doc.body || (el.parentElement && el.parentElement.tagName === 'MAIN');
  async function del(els) {
    els = els.filter(el => el && el.isConnected);
    if (!els.length) return;
    const locked = els.find(lockedOf);
    if (locked) { toast(`${nameFor(locked, 30)} is locked. Unlock it to delete it.`, 'error'); return; }
    const helper = els.find(el => isA11yHelper(el) || el.querySelector('a[href^="#"][class*="skip"]'));
    if (helper && !await confirmBox('Needed for accessibility', `<strong>${esc(nameFor(helper, 50))}</strong> helps people who use a keyboard or a screen reader. Delete it anyway?`, { ok: 'Delete anyway', danger: true })) return;
    const large = els.filter(big);
    if (!helper && large.length && !await confirmBox(`Delete ${els.length > 1 ? `${els.length} parts` : nameFor(els[0], 40)}?`,
      `${els.length > 1 ? `This deletes <strong>${els.map(el => esc(nameFor(el, 30))).join('</strong>, <strong>')}</strong>` : `This deletes the whole <strong>${esc(nameFor(els[0], 50))}</strong>`} and everything in it.${els.some(el => el.closest('[data-part]')) ? ' It is part of a shared part, so it goes from every page that has it.' : ''} You can undo it.`, { ok: 'Delete', danger: true })) return;
    const next = els[els.length - 1].nextElementSibling || els[0].previousElementSibling || els[0].parentElement;
    E.snapshot();
    for (const el of els) { const s = E.srcOf(el); if (s) s.remove(); el.remove(); }
    picked.clear();
    E.markDirty(); E.refreshLinks();
    E.select(E.blockOf(next) || null);
    undoToast(`Deleted ${els.length > 1 ? `${els.length} parts` : nameFor(els[0], 30)}`);
    draw();
  }
  function dup(els) {
    els = els.filter(el => el && el.isConnected && el !== E.doc.body);
    if (!els.length) return;
    E.snapshot();
    let last = null;
    for (const el of els) {
      const copy = E.srcOf(el).cloneNode(true);
      [copy, ...copy.querySelectorAll('*')].forEach(n => n.removeAttribute(ID));
      copy.removeAttribute('data-part'); copy.removeAttribute('data-cms-lock');
      E.uniqueIds(copy); E.tagIds(copy);
      E.srcOf(el).after(copy);
      const v = E.doc.importNode(copy, true);
      E.prepareView(v);
      el.after(v);
      last = v;
    }
    E.revealHidden(E.doc);
    picked.clear();
    E.markDirty(); E.refreshLinks();
    E.select(last);
    undoToast(`Duplicated ${els.length > 1 ? `${els.length} parts` : nameFor(els[0], 30)}`);
    draw();
  }
  function ensureCss() {
    const has = E.src.querySelector('.cms-hide-desktop, .cms-hide-tablet, .cms-hide-phone, .cms-columns');
    const cur = E.headStyle('layers') || '';
    if (has && cur !== LAYERS_CSS) E.headStyle('layers', LAYERS_CSS);
    else if (!has && cur) E.headStyle('layers', '');
    viewCss();
  }
  // In the editor, parts hidden on this device stay reachable: faded and outlined while Hidden parts is on.
  function viewCss() {
    const v = E.doc && E.doc.head.querySelector('style[data-cms-style="layers"]');
    if (!v) return;
    const on = E.doc.documentElement.classList.contains('cms-show-hidden');
    v.textContent = on ? LAYERS_CSS.replace(/display: none !important;/g, 'opacity: .4 !important; outline: 2px dashed #B4597F99 !important; outline-offset: -2px;') : LAYERS_CSS;
  }
  function setHidden(els, device, hide) {
    E.snapshot();
    for (const el of els) for (const target of [el, E.srcOf(el)]) {
      if (!target) continue;
      target.classList.toggle(HIDE(device), hide);
      if (!target.getAttribute('class')) target.removeAttribute('class');
    }
    E.markDirty();
    ensureCss();
    E.place();
    draw();
  }
  function setLock(els, on) {
    E.snapshot();
    for (const el of els) {
      E.setBoth(el, 'data-cms-lock', on ? '' : null);
      if (on) [el, ...el.querySelectorAll('[contenteditable], [data-cms-button]')].forEach(n => { n.removeAttribute('contenteditable'); n.removeAttribute('data-cms-button'); });
      else E.markEditable(el);
    }
    E.markDirty();
    if (E.sel) E.select(E.sel);
    toast(on ? (els.length > 1 ? `${els.length} parts locked` : `${nameFor(els[0], 30)} is locked: no edits or moves until you unlock it`) : 'Unlocked');
    draw();
  }
  function rename(el) {
    const r = tree.querySelector(`.ed-lyr__row[data-id="${idOf(el)}"]`);
    if (!r) return;
    renaming = el;
    r.draggable = false;
    const label = r.querySelector('.ed-lyr__label');
    const input = h(`<input class="ed-lyr__rename" type="text" maxlength="60" aria-label="Name of this layer" placeholder="${esc(describe(el).type)}">`);
    input.value = el.getAttribute('data-cms-name') || '';
    label.replaceWith(input);
    input.focus(); input.select();
    let done = false;
    const finish = save => {
      if (done) return; done = true;
      renaming = null;
      const v = input.value.trim().replace(/\s+/g, ' ');
      if (save && v !== (el.getAttribute('data-cms-name') || '')) { E.setAttr(el, 'data-cms-name', v || null); toast(v ? `Renamed to “${v}”. Only editors see this name.` : 'Name cleared'); }
      focusId = idOf(el);
      draw();
      tree.querySelector(`[data-id="${focusId}"]`)?.focus();
    };
    input.addEventListener('keydown', e => { e.stopPropagation(); if (e.key === 'Enter') { e.preventDefault(); finish(true); } if (e.key === 'Escape') { e.preventDefault(); finish(false); } });
    input.addEventListener('blur', () => finish(true));
  }
  function wrap(el, kind) {
    if (lockedOf(el)) { toast('It is locked. Unlock it first.', 'error'); return; }
    const s = E.srcOf(el);
    const w = E.src.createElement(kind === 'columns' ? 'div' : 'section');
    if (kind === 'columns') w.className = 'cms-columns';
    E.snapshot();
    E.tagIds(w);
    s.before(w); w.append(s);
    const v = E.doc.importNode(w.cloneNode(false), true);
    el.before(v); v.append(el);
    E.markDirty();
    if (kind === 'columns') ensureCss();
    setExpanded(v, true);
    E.select(v);
    undoToast(kind === 'columns' ? 'Wrapped in columns. Add more parts inside it to fill the columns.' : 'Wrapped in a section');
    draw();
  }
  async function unwrap(el) {
    if (lockedOf(el)) { toast('It is locked. Unlock it first.', 'error'); return; }
    if (el.getAttribute('data-part') && !await confirmBox('Unwrap a shared part?', 'Its contents stay on this page but stop being shared.', { ok: 'Unwrap' })) return;
    const s = E.srcOf(el), first = el.firstElementChild;
    E.snapshot();
    s.replaceWith(...s.childNodes);
    el.replaceWith(...el.childNodes);
    E.markDirty();
    E.select(E.blockOf(first) || null);
    undoToast(`Unwrapped ${nameFor(el, 30)}`);
    draw();
  }

  // ---- menus
  function lmenu(at, items, title = '') {
    document.querySelectorAll('.menu, .ed-lmenu').forEach(m => m.remove());
    const m = h(`<div class="ed-lmenu" role="menu"${title ? ` aria-label="${esc(title)}"` : ''}></div>`);
    if (title) m.append(h(`<div class="ed-lmenu__title" aria-hidden="true">${esc(title)}</div>`));
    for (const it of items) {
      if (it === '-') { m.append(h('<hr>')); continue; }
      if (it.head) { m.append(h(`<div class="ed-lmenu__head">${esc(it.head)}</div>`)); continue; }
      const b = h(`<button type="button" role="${it.checked == null ? 'menuitem' : 'menuitemcheckbox'}"${it.checked != null ? ` aria-checked="${it.checked}"` : ''} class="${it.danger ? 'is-danger' : ''}">
        <span class="ed-lmenu__ico">${it.checked != null ? (it.checked ? svg('check') : '') : it.icon ? svg(it.icon) : ''}</span><span class="ed-lmenu__label"></span>${it.kbd ? `<kbd>${esc(it.kbd)}</kbd>` : ''}</button>`);
      b.querySelector('.ed-lmenu__label').textContent = it.label;
      if (it.note) b.title = it.note;
      if (it.disabled) { b.disabled = true; if (it.why) b.title = it.why; }
      b.onclick = () => { if (it.keep) { it.onClick(); return; } close(); it.onClick(); };
      m.append(b);
    }
    document.body.append(m);
    const w = m.offsetWidth, hh = m.offsetHeight;
    const x = at.x != null ? at.x : at.getBoundingClientRect().left, y = at.y != null ? at.y : at.getBoundingClientRect().bottom + 4;
    m.style.left = Math.max(8, Math.min(x, innerWidth - w - 8)) + 'px';
    m.style.top = Math.max(8, y + hh + 8 > innerHeight ? y - hh - (at.y != null ? 0 : 36) : y) + 'px';
    const back = document.activeElement;
    const outside = e => { if (!m.contains(e.target)) close(); };
    function close() { m.remove(); document.removeEventListener('mousedown', outside, true); if (back && back.isConnected && tree.contains(back)) back.focus(); }
    setTimeout(() => document.addEventListener('mousedown', outside, true), 0);
    m.addEventListener('keydown', e => {
      const bs = [...m.querySelectorAll('button:not(:disabled)')], i = bs.indexOf(document.activeElement);
      if (e.key === 'ArrowDown') { e.preventDefault(); bs[(i + 1) % bs.length].focus(); }
      if (e.key === 'ArrowUp') { e.preventDefault(); bs[(i - 1 + bs.length) % bs.length].focus(); }
      if (e.key === 'Escape' || e.key === 'Tab') { e.preventDefault(); e.stopPropagation(); close(); }
    });
    m.querySelector('button:not(:disabled)')?.focus();
    return m;
  }
  function deviceItems(els, keep = true) {
    return [{ head: 'Show on' }, ...DEVICES.map(([d, n]) => {
      const visible = els.every(el => !el.classList.contains(HIDE(d)));
      return { label: n, icon: d, checked: visible, keep, onClick: () => { setHidden(els, d, visible); if (keep) { const m = document.querySelector('.ed-lmenu'); if (m) { m.remove(); } } } };
    })];
  }
  function menu(el, at) {
    const locked = !!el.hasAttribute('data-cms-lock'), inLock = !locked && lockedOf(el), part = el.getAttribute('data-part');
    const parent = parentLayer(el);
    const lockWhy = 'It is locked. Unlock it first.';
    const ai = E.aiAction && E.aiAction();
    lmenu(at, [
      { label: 'Rename…', kbd: 'F2', onClick: () => rename(el) },
      { label: 'Select the part around it', icon: 'collapse', disabled: !parent, onClick: () => parent && choose(parent) },
      '-',
      ...deviceItems([el], false),
      '-',
      locked ? { label: 'Unlock', icon: 'unlock', onClick: () => setLock([el], false) } : { label: 'Lock', icon: 'lock', disabled: !!inLock, why: 'The part around it is locked', onClick: () => setLock([el], true) },
      { label: 'Duplicate', kbd: '⌘D', onClick: () => dup([el]) },
      { label: 'Copy', kbd: '⌘C', onClick: () => { E.select(el); E.copyBlock(); } },
      { label: 'Paste after', kbd: '⌘V', disabled: !E.hasClip(), why: 'Copy something first', onClick: () => { E.select(el); E.pasteBlock(); } },
      '-',
      { label: 'Move up', kbd: '⌥↑', disabled: locked || !!inLock, why: lockWhy, onClick: () => keyMove('ArrowUp', [el]) },
      { label: 'Move down', kbd: '⌥↓', disabled: locked || !!inLock, why: lockWhy, onClick: () => keyMove('ArrowDown', [el]) },
      { label: 'Move out of the part around it', kbd: '⌥←', disabled: locked || !!inLock || !parent, why: lockWhy, onClick: () => keyMove('ArrowLeft', [el]) },
      { label: 'Move into the part above', kbd: '⌥→', disabled: locked || !!inLock, why: lockWhy, onClick: () => keyMove('ArrowRight', [el]) },
      { label: 'Wrap in a section', disabled: locked || !!inLock, why: lockWhy, onClick: () => wrap(el, 'section') },
      { label: 'Wrap in columns', disabled: locked || !!inLock, why: lockWhy, onClick: () => wrap(el, 'columns') },
      { label: 'Unwrap (keep what is inside)', disabled: locked || !!inLock || !el.firstElementChild || VOID.test(el.tagName), why: locked || inLock ? lockWhy : 'Nothing inside to keep', onClick: () => unwrap(el) },
      '-',
      { label: 'Save as block…', onClick: () => { E.select(el); E.saveAsComponent(); } },
      part ? { label: 'Stop sharing (keep a copy here)', icon: 'shared', onClick: () => E.unshare(el) } : { label: 'Share on every page…', icon: 'shared', disabled: !!el.closest('[data-part]'), why: 'It is inside a shared part already', onClick: () => E.share(el) },
      ...(ai ? [{ label: 'Change with Claude…', onClick: () => { E.select(el); ai(el); } }] : []),
      '-',
      { label: 'Delete', kbd: 'Del', danger: true, disabled: locked || !!inLock, why: lockWhy, onClick: () => del([el]) },
    ], nameFor(el, 40));
  }
  function groupMenu(at) {
    const els = pickedEls();
    lmenu(at, [
      { label: 'Duplicate', kbd: '⌘D', onClick: () => dup(els) },
      ...deviceItems(els, false),
      '-',
      { label: 'Lock', icon: 'lock', onClick: () => setLock(els, true) },
      { label: 'Unlock', icon: 'unlock', onClick: () => setLock(els.filter(el => el.hasAttribute('data-cms-lock')), false) },
      { label: 'Move up', kbd: '⌥↑', onClick: () => keyMove('ArrowUp', els) },
      { label: 'Move down', kbd: '⌥↓', onClick: () => keyMove('ArrowDown', els) },
      '-',
      { label: `Delete ${els.length} parts`, kbd: 'Del', danger: true, onClick: () => del(els) },
    ], `${els.length} picked`);
  }
  function groupAction(kind, anchor) {
    const els = pickedEls();
    if (kind === 'clear') { picked.clear(); draw(); return; }
    if (kind === 'dup') dup(els);
    if (kind === 'del') del(els);
    if (kind === 'lock') setLock(els, true);
    if (kind === 'hide') lmenu(anchor, deviceItems(els, false).slice(1), 'Show on');
  }
  function rowAction(kind, el, anchor) {
    if (kind === 'more') { if (el !== E.sel) { picked.clear(); choose(el, { scroll: false }); } menu(el, anchor); return; }
    if (kind === 'lock') { setLock([el], !el.hasAttribute('data-cms-lock')); return; }
    if (kind === 'eye') lmenu(anchor, deviceItems([el], false).slice(1), 'Show on');
  }

  // ---- the panel's own controls
  filter.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(draw, 120); });
  filter.addEventListener('keydown', e => { if (e.key === 'ArrowDown') { e.preventDefault(); const r = tree.querySelector('.ed-lyr__row'); if (r) { roving(r); r.focus(); } } if (e.key === 'Escape' && (filter.value || quick)) { e.preventDefault(); e.stopPropagation(); filter.value = ''; quick = ''; draw(); } });
  document.querySelectorAll('[data-lview]').forEach(b => { b.onclick = () => { view = b.dataset.lview; localStorage.setItem('cms-layers-view', view); picked.clear(); draw(); }; });
  $('layerExpand').onclick = () => { loadOpen(); const all = E.doc.body.querySelectorAll(`[${ID}]`); for (const el of all) if (rowKids(el).length && openKeys.size < 1500) openKeys.add(keyOf(el)); saveOpen(); draw(); };
  $('layerCollapse').onclick = () => { openKeys = new Set(); saveOpen(); draw(); };
  $('showHidden').addEventListener('change', () => setTimeout(viewCss, 0));

  return {
    draw, schedule, mark: mark2, undoToast, viewCss,
    reset() { openKeys = null; picked.clear(); },
  };
}
