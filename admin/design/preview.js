// Previews of library components drawn with the site's own look: the template bridge (--cms-*), the library
// stylesheet, the template's stylesheets (from the home page's draft) and the site design, in the published order.
// Used by "Our components", the mega menu builder and the editor's Library tab.
import { toPreview, stylesOf } from '../blocks.js';
import { themeKit, themeHtml } from './themekit.js';

export const PREFIX = '/admin/preview/';
export const DEVICES = { desktop: 1280, tablet: 820, phone: 390 };
const previewCss = (css, prefix = PREFIX) => String(css || '').replace(/url\((['"]?)\/(?!\/|admin\/|preview\/)/g, `url($1${prefix}`);

let ctxP = null;
// { kit, head }: what every preview needs. fresh=true after the template or the design changed.
export function libContext(api, { fresh = false, pageHead = null, prefix = PREFIX, designCss = null } = {}) {
  if (ctxP && !fresh && pageHead == null) return ctxP;
  const p = Promise.all([
    themeKit(api, fresh).catch(() => null),
    pageHead != null ? pageHead : api('page?path=index.html').catch(() => api('pages').then(ps => (ps[0] ? api('page?path=' + encodeURIComponent(ps[0].path)) : '')).catch(() => '')).then(raw => stylesOf(String(raw || ''), prefix)),
    designCss != null ? designCss : api('design/settings').then(d => d.css || '').catch(() => ''),
  ]).then(([kit, styles, css]) => ({
    kit,
    head: `${kit && kit.bridge ? `<style data-cms-theme>${kit.bridge}</style>` : ''}<link rel="stylesheet" href="/admin/design/library.css">${styles}<style>${previewCss(css, prefix)}</style>`,
  }));
  if (pageHead == null) ctxP = p;
  return p;
}
export const forgetContext = () => { ctxP = null; };

// What a component looks like as a thumbnail: its first menu open, and on a phone its menu button pressed.
function staged(html, block, device) {
  const t = document.createElement('template');
  t.innerHTML = html;
  const root = t.content.firstElementChild;
  if (!root) return html;
  const nav = root.matches('.lib-nav') ? root : null;
  if (nav) {
    const showMega = block.cat === 'mega-menus' || /lib-mega(?!--small)/.test(html) && block.cat !== 'navigation';
    const item = [...nav.querySelectorAll('.lib-nav__item')].find(li => li.querySelector(showMega ? '.lib-mega:not(.lib-mega--small)' : '.lib-mega')) ||
      (block.cat === 'mega-menus' ? nav.querySelector('.lib-nav__item .lib-mega')?.closest('.lib-nav__item') : null);
    if (device === 'phone') {
      nav.classList.add('is-open');
      const b = nav.querySelector('.lib-nav__burger'); if (b) b.setAttribute('aria-expanded', 'true');
      if (item && block.cat === 'mega-menus') item.querySelector('.lib-nav__trigger')?.setAttribute('aria-expanded', 'true');
    } else if (item && (block.cat === 'mega-menus' || block.cat === 'navigation' && /lib-mega(?!--small)/.test(html))) {
      item.querySelector('.lib-nav__trigger')?.setAttribute('aria-expanded', 'true');
    }
  }
  if (block.cat === 'menus' || block.cat === 'buttons') {
    const dd = root.querySelector('details.lib-dd:not(.lib-dd--sub)');
    if (dd && block.cat === 'menus') dd.setAttribute('open', '');
    const sub = root.querySelector('details.lib-dd--sub');
    if (sub && block.cat === 'menus') sub.setAttribute('open', '');
  }
  return t.innerHTML;
}

const BASE_CSS = `html{scrollbar-width:none}html::-webkit-scrollbar{display:none}body{margin:0;min-height:0!important}`;
const THUMB_CSS = `html,body{overflow:hidden!important}body{pointer-events:none}
  .lib-nav--transparent{position:relative!important;background:linear-gradient(120deg,#1f2a44,#4b5b7c)!important;min-height:220px}
  .lib-nav--transparent + *{padding-top:0}
  .lib-nav__trigger[aria-expanded="true"] + .lib-mega{display:block!important}
  .lib-nav--sidebar{position:absolute!important}
  .lib-cookie{position:absolute!important}`;
const SMALL_CSS = `body{padding:24px;box-sizing:border-box;min-height:100vh!important;display:grid;align-content:center}
  body > .lib-bit{margin:0 auto!important;width:100%;max-width:720px}
  body.lt-dd{align-content:start}body > .lib-bit--narrow{max-width:460px}body > .lib-bit--side{max-width:300px}`;
// A plain page under a header, so menus, sticky and see-through headers show as they would on a site.
const FAUX = `<div class="lt-faux" aria-hidden="true" style="padding:64px 0"><div class="lib-wrap" style="width:min(100% - 48px,1100px);margin:auto;display:grid;gap:14px;opacity:.5">
  <div style="height:44px;width:58%;border-radius:8px;background:color-mix(in srgb,currentColor 12%,transparent)"></div>
  <div style="height:14px;width:72%;border-radius:6px;background:color-mix(in srgb,currentColor 8%,transparent)"></div>
  <div style="height:14px;width:64%;border-radius:6px;background:color-mix(in srgb,currentColor 8%,transparent)"></div>
  <div style="height:220px;margin-top:24px;border-radius:14px;background:color-mix(in srgb,currentColor 6%,transparent)"></div>
  <div style="height:220px;border-radius:14px;background:color-mix(in srgb,currentColor 6%,transparent)"></div></div></div>`;

// The document for a frame. mode: 'thumb' (still, menus staged open), 'live' (scripts, menus work) or 'edit' (still,
// words editable). size comes from the block: 'section', 'nav' or 'small'.
export function libDoc(html, ctx, { block = {}, mode = 'thumb', device = 'desktop', prefix = PREFIX } = {}) {
  const size = block.size || 'section';
  let body = ctx.kit ? themeHtml(html, ctx.kit) : html;
  if (mode === 'thumb') body = staged(body, block, device);
  const navLike = size === 'nav';
  const css = BASE_CSS + (mode === 'thumb' ? THUMB_CSS : '') + (size === 'small' ? SMALL_CSS : '') +
    (mode === 'edit' ? `[contenteditable]:focus{outline:2px dashed color-mix(in srgb,var(--cms-accent,#3b5bdb) 70%,transparent);outline-offset:3px}a,button,summary{cursor:text}` : '');
  return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><base href="${prefix}">${ctx.head}<style>${css}</style></head>
<body class="cms-lib-preview${mode === 'thumb' && /lib-dd/.test(html) ? ' lt-dd' : ''}">${toPreview(body, prefix)}${navLike && block.cat !== 'notices' ? FAUX : ''}${mode === 'live' ? '<script src="/admin/design/library.js"></script>' : ''}</body></html>`;
}

// The component's HTML back out of an edit frame: our marks and states removed.
export function htmlOutOf(doc) {
  const root = doc.body.firstElementChild;
  if (!root) return '';
  const c = root.cloneNode(true);
  for (const el of [c, ...c.querySelectorAll('*')]) {
    el.removeAttribute('contenteditable');
    el.removeAttribute('spellcheck');
    el.removeAttribute('data-js');
    if (el.getAttribute('class') === '') el.removeAttribute('class');
  }
  // addresses go back to the site's own (the preview pointed them at drafts)
  return c.outerHTML.replace(new RegExp(`(\\s(?:src|href|poster|srcset)=["'])${PREFIX.replace(/\//g, '\\/')}`, 'g'), '$1/');
}

// Words in an edit frame become editable; pictures can be swapped with a click (onPicture(img)).
export function makeEditable(doc, onPicture) {
  const root = doc.body.firstElementChild;
  if (!root) return;
  const TEXT = 'h1,h2,h3,h4,h5,h6,p,li > a,a,button,summary,span,strong,small,em,label,dt,dd,blockquote,figcaption,td,th,time,legend,cite';
  for (const el of root.querySelectorAll(TEXT)) {
    if (el.closest('[contenteditable]')) continue;
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    el.setAttribute('contenteditable', 'plaintext-only');
    el.setAttribute('spellcheck', 'true');
  }
  doc.addEventListener('click', e => {
    const img = e.target.closest('img');
    if (img && onPicture) { e.preventDefault(); onPicture(img); return; }
    if (e.target.closest('a, button, summary')) e.preventDefault();
  }, true);
  doc.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.isContentEditable) e.preventDefault(); });
}

// A frame that scales a fixed-width render down to the width of its box.
const io = 'IntersectionObserver' in window ? new IntersectionObserver(entries => {
  for (const e of entries) {
    if (!e.isIntersecting) continue;
    const f = e.target;
    if (f.dataset.doc) { f.srcdoc = f.dataset.doc; delete f.dataset.doc; }
    io.unobserve(f);
  }
}, { rootMargin: '300px' }) : null;
const ro = 'ResizeObserver' in window ? new ResizeObserver(entries => {
  for (const e of entries) {
    const box = e.target, f = box.querySelector('iframe');
    if (f) f.style.transform = `scale(${box.clientWidth / Number(box.dataset.w)})`;
  }
}) : null;

export function scaledFrame(doc, { w, h, lazy = true, title = '' }) {
  const box = document.createElement('div');
  box.className = 'lt-scale';
  box.dataset.w = w;
  box.style.aspectRatio = `${w} / ${h}`;
  const f = document.createElement('iframe');
  f.setAttribute('sandbox', 'allow-same-origin');
  f.setAttribute('tabindex', '-1');
  f.setAttribute('aria-hidden', 'true');
  if (title) f.title = title;
  f.style.width = w + 'px';
  f.style.height = h + 'px';
  box.append(f);
  if (lazy && io) { f.dataset.doc = doc; io.observe(f); } else f.srcdoc = doc;
  if (ro) ro.observe(box); else f.style.transform = 'scale(.25)';
  return box;
}

// A working preview frame drawn at a desktop width and scaled down to its box, so a narrow box still shows the
// desktop layout (menus switch to the phone menu below 901px). w = null draws it at the box's own width.
export function fitFrame(stage, frame, w) {
  const apply = () => {
    if (!w) { Object.assign(frame.style, { width: '', height: '', transform: '', transformOrigin: '' }); return; }
    const width = Math.max(w, 0), s = Math.min(1, stage.clientWidth / width);
    Object.assign(frame.style, { width: width + 'px', height: Math.round(stage.clientHeight / s) + 'px', transform: `scale(${s})`, transformOrigin: '0 0', flex: 'none' });
  };
  if (!stage._fit) {
    stage._fit = { w };
    if ('ResizeObserver' in window) new ResizeObserver(() => stage._fit.apply()).observe(stage);
  }
  stage._fit.w = w;
  stage._fit.apply = apply;
  apply();
}
