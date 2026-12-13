// Design in the editor: the Style panel (colours, backgrounds, backdrops, spacing, borders, text, size, layout,
// visibility, per device), the Library tab of ready-made blocks, and "Change design" / "Change layout".
//
// Styles live in one <style data-cms-style="design"> in the page head: a JSON comment holding the settings,
// then the CSS made from them. Each styled element carries data-cms-style="<id>". Undo covers every change.
import { BLOCKS, LAYOUTS, CATEGORIES, searchBlocks } from '../design/blocks.js';
import { builderDialog, menuFromHtml } from '../design/megamenu.js';
import { heroDialog, heroFromHtml, OVERLAYS, FLOOR, HEIGHTS } from '../design/herobuilder.js';
import { columnsHtml, SPLITS, SPLIT_LABELS, videoSource } from '../design/lib/media.js';
import { takeHandOff } from '../design/place.js';
import { VARIANTS, switchDesign, designKind } from '../design/variants.js';
import { themeKit, themeClasses, addBridge, themeHtml } from '../design/themekit.js';

const STYLE = 'design';
const ATTR = 'data-cms-style';
const STATE_RE = /\/\*cms-design-state:([\s\S]*?)\*\//;
const DEVICES = [['base', 'Desktop', ''], ['tablet', 'Tablet', '(max-width: 1024px)'], ['mobile', 'Phone', '(max-width: 640px)']];
const BRAND = 'var(--lib-brand, #3b5bdb)';
const mix = (c, p) => `color-mix(in srgb, ${c} ${p}%, transparent)`;
const SPACE = ['', '0', '4', '8', '12', '16', '24', '32', '48', '64', '80', '96', '128', '160'];
const TEXT_KIDS = 'h1,h2,h3,h4,h5,h6,p,li,dt,dd,blockquote,cite,q,figcaption,small,strong,em,b,i,span,label,td,th,time,a:not([class*="btn"]):not([class*="button"])';
export const SYSTEM_FONTS = [
  ['system-ui, -apple-system, "Segoe UI", Roboto, sans-serif', 'System sans'],
  ['"Avenir Next", Avenir, Montserrat, Corbel, "URW Gothic", source-sans-pro, sans-serif', 'Geometric sans'],
  ['Seravek, "Gill Sans Nova", Ubuntu, Calibri, "DejaVu Sans", source-sans-pro, sans-serif', 'Humanist sans'],
  ['Charter, "Bitstream Charter", "Sitka Text", Cambria, serif', 'Transitional serif'],
  ['"Iowan Old Style", "Palatino Linotype", "URW Palladio L", P052, serif', 'Old-style serif'],
  ['Didot, "Bodoni MT", "Noto Serif Display", "URW Palladio L", P052, Sylfaen, serif', 'Didone serif'],
  ['ui-rounded, "Hiragino Maru Gothic ProN", Quicksand, Comfortaa, Manjari, "Arial Rounded MT", Calibri, sans-serif', 'Rounded sans'],
  ['ui-monospace, "Cascadia Code", "Source Code Pro", Menlo, Consolas, monospace', 'Monospace'],
];

const BACKDROPS = {
  none: { label: 'None' },
  soft: { label: 'Soft gradient', img: c => [`linear-gradient(135deg, ${mix(c, 18)}, ${mix(c, 4)})`] },
  mesh: { label: 'Mesh', img: c => [`radial-gradient(at 15% 20%, ${mix(c, 30)} 0, transparent 50%)`, `radial-gradient(at 85% 10%, ${mix('#8b5cf6', 22)} 0, transparent 45%)`, `radial-gradient(at 70% 90%, ${mix(c, 20)} 0, transparent 50%)`] },
  dots: { label: 'Dots', img: () => [`radial-gradient(${mix('currentColor', 20)} 1.2px, transparent 1.6px)`], size: '20px 20px' },
  grid: { label: 'Grid', img: () => [`linear-gradient(${mix('currentColor', 8)} 1px, transparent 1px)`, `linear-gradient(90deg, ${mix('currentColor', 8)} 1px, transparent 1px)`], size: '36px 36px' },
  noise: { label: 'Grain', img: c => [`url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 .08 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")`, `linear-gradient(160deg, ${mix(c, 12)}, transparent)`], size: '160px 160px, auto' },
  blobs: { label: 'Blurred blobs', img: c => [`radial-gradient(circle at 12% 18%, ${mix(c, 34)}, transparent 38%)`, `radial-gradient(circle at 88% 82%, ${mix('#8b5cf6', 30)}, transparent 40%)`] },
  glass: { label: 'Glass', decl: () => ['background-color: rgb(255 255 255 / .14)', 'backdrop-filter: blur(16px) saturate(140%)', '-webkit-backdrop-filter: blur(16px) saturate(140%)', 'border: 1px solid rgb(255 255 255 / .3)'] },
  split: { label: 'Diagonal split', img: c => [`linear-gradient(172deg, ${mix(c, 14)} 0 58%, transparent 58.2%)`] },
  'wave-top': { label: 'Wave on top', img: () => [`url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 90' preserveAspectRatio='none'%3E%3Cpath fill='%23888' fill-opacity='.18' d='M0 0h1440v38c-180 40-360 52-540 34S540 20 360 28 120 70 0 60z'/%3E%3C/svg%3E")`], size: '100% 80px', pos: 'top', repeat: 'no-repeat' },
  'wave-bottom': { label: 'Wave below', img: () => [`url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 90' preserveAspectRatio='none'%3E%3Cpath fill='%23888' fill-opacity='.18' d='M0 90h1440V52c-180-40-360-52-540-34S540 70 360 62 120 20 0 30z'/%3E%3C/svg%3E")`], size: '100% 80px', pos: 'bottom', repeat: 'no-repeat' },
  dark: { label: 'Dark band', bg: '#0d1424', fg: '#f3f5fa' },
  light: { label: 'Light band', bg: '#f6f7fb', fg: '#111827' },
  tint: { label: 'Tinted band', bg: c => `color-mix(in srgb, ${c} 9%, #fff)` },
  brand: { label: 'Brand band', bg: c => c, fg: '#ffffff' },
};
const SHADOWS = { '': 'Theme', none: 'None', sm: 'Small', md: 'Medium', lg: 'Large', glow: 'Glow' };
const SHADOW_CSS = { none: 'none', sm: '0 1px 3px rgb(0 0 0 / .12)', md: '0 10px 28px -10px rgb(0 0 0 / .25)', lg: '0 28px 56px -20px rgb(0 0 0 / .35)', glow: `0 0 0 4px ${mix(BRAND, 28)}` };

// ---------------------------------------------------------------- state <-> CSS

function readState(api) {
  const css = api.headStyle(STYLE) || '';
  const m = css.match(STATE_RE);
  try { return m ? JSON.parse(m[1]) : {}; } catch (e) { return {}; }
}

function declsOf(p, S) {
  const d = [], extra = [];
  const imp = v => `${v} !important`;
  const bd = BACKDROPS[p.backdrop] || null, c = p.backdropColor || BRAND;
  let fg = p.color || (bd && bd.fg) || '';
  const bgColor = p.bg || (bd && bd.bg ? (typeof bd.bg === 'function' ? bd.bg(c) : bd.bg) : '');
  if (bgColor) d.push(`background-color: ${bgColor}`);
  if (fg) {
    d.push(`color: ${fg}`);
    extra.push(`:where(${S}) :where(${TEXT_KIDS}) { color: ${fg} !important; }`);
  }
  // background layers, top first: overlay, backdrop, gradient, picture
  const layers = [];
  if (p.bgImage && +p.overlay > 0) layers.push({ img: `linear-gradient(rgb(0 0 0 / ${+p.overlay}%), rgb(0 0 0 / ${+p.overlay}%))` });
  if (bd && bd.img) bd.img(c).forEach(img => layers.push({ img, size: bd.size, pos: bd.pos, repeat: bd.repeat }));
  if (p.grad1 && p.grad2) layers.push({ img: `linear-gradient(${+p.gradAngle || 135}deg, ${p.grad1}, ${p.grad2})` });
  if (p.bgImage) layers.push({ img: `url("${p.bgImage.replace(/["\\]/g, '')}")`, size: p.bgSize || 'cover', pos: p.bgPos || 'center', repeat: 'no-repeat' });
  if (layers.length) {
    d.push(`background-image: ${layers.map(l => l.img).join(', ')}`);
    const sizes = layers.map(l => l.size || 'auto');
    if (sizes.some(s => s !== 'auto')) d.push(`background-size: ${sizes.join(', ')}`);
    const pos = layers.map(l => l.pos || '0 0');
    if (pos.some(x => x !== '0 0')) d.push(`background-position: ${pos.join(', ')}`);
    const rep = layers.map(l => l.repeat || 'repeat');
    if (rep.some(x => x !== 'repeat')) d.push(`background-repeat: ${rep.join(', ')}`);
    if (p.bgFixed) d.push('background-attachment: fixed');
  }
  if (bd && bd.decl) bd.decl(c).forEach(x => d.push(x));
  if (p.deco) extra.push(`${S}::before { background: ${p.deco} !important; }`);
  if (p.decoAfter) extra.push(`${S}::after { background: ${p.decoAfter} !important; }`);
  for (const [k, prop] of [['padT', 'padding-top'], ['padB', 'padding-bottom'], ['padL', 'padding-left'], ['padR', 'padding-right'], ['marT', 'margin-top'], ['marB', 'margin-bottom']]) {
    if (p[k] !== undefined && p[k] !== '') d.push(`${prop}: ${+p[k]}px`);
  }
  if (p.bw !== undefined && p.bw !== '') d.push(`border: ${+p.bw}px ${p.bs || 'solid'} ${p.bc || 'currentColor'}`);
  if (p.radius !== undefined && p.radius !== '') d.push(`border-radius: ${p.radius === 'pill' ? '999px' : +p.radius + 'px'}`, 'overflow: hidden');
  if (p.shadow) d.push(`box-shadow: ${SHADOW_CSS[p.shadow]}`);
  if (p.align) { d.push(`text-align: ${p.align}`); extra.push(`:where(${S}) :where(${TEXT_KIDS}) { text-align: ${p.align} !important; }`); }
  if (p.font) { d.push(`font-family: ${p.font}`); extra.push(`:where(${S}) :where(h1,h2,h3,h4,h5,h6,p,li,a,span,blockquote,button) { font-family: ${p.font} !important; }`); }
  if (p.size) d.push(`font-size: ${+p.size}px`);
  if (p.weight) d.push(`font-weight: ${+p.weight}`);
  if (p.lh) d.push(`line-height: ${+p.lh}`);
  if (p.ls !== undefined && p.ls !== '') d.push(`letter-spacing: ${+p.ls}em`);
  if (p.transform) d.push(`text-transform: ${p.transform}`);
  if (p.maxW) d.push(`max-width: ${p.maxW === 'full' ? '100%' : +p.maxW + 'px'}`);
  if (p.center) d.push('margin-left: auto', 'margin-right: auto');
  if (p.minH) d.push(`min-height: ${p.minH}`);
  if (p.opacity !== undefined && p.opacity !== '') d.push(`opacity: ${+p.opacity / 100}`);
  if (p.cols) {
    d.push('display: grid', `grid-template-columns: repeat(${+p.cols}, minmax(0, 1fr))`);
    if (p.gap) d.push(`gap: ${+p.gap}px`);
  } else if (p.gap) d.push(`gap: ${+p.gap}px`);
  if (p.reverse === true) extra.push(`${S} > :first-child { order: 2 !important; }`);
  if (p.reverse === false) extra.push(`${S} > :first-child { order: 0 !important; }`);
  if (p.hide) d.push('display: none');
  return { body: d.map(imp), extra };
}

function cssOf(state) {
  const out = [];
  for (const [, , media] of DEVICES) out.push({ media, rules: [] });
  for (const [id, devs] of Object.entries(state)) {
    const S = `[${ATTR}="${id}"]`;
    DEVICES.forEach(([key], i) => {
      const p = devs[key];
      if (!p || !Object.keys(p).length) return;
      const { body, extra } = declsOf(p, S);
      if (body.length) out[i].rules.push(`${S} { ${body.join('; ')}; }`);
      out[i].rules.push(...extra);
    });
    // columns set for desktop only: one column on phones unless the phone has its own
    if (devs.base && +devs.base.cols > 1 && !(devs.mobile && devs.mobile.cols)) {
      out[2].rules.push(`${S} { grid-template-columns: minmax(0, 1fr) !important; }`, `${S} > :first-child { order: 0 !important; }`);
    }
  }
  const json = JSON.stringify(state).replace(/\*\//g, '*\\/');
  let css = `/*cms-design-state:${json}*/\n`;
  for (const { media, rules } of out) {
    if (!rules.length) continue;
    css += media ? `@media ${media} {\n  ${rules.join('\n  ')}\n}\n` : rules.join('\n') + '\n';
  }
  return Object.keys(state).length ? css : '';
}

// Site-root addresses in CSS point at the drafts inside the editor.
const previewCss = css => css.replace(/url\((['"]?)\/(?!\/|preview\/)/g, 'url($1/preview/');

export default function setup(api) {
  const { h, esc, toast, fail, popMenu, thumb, pickMedia } = api.ui;
  let device = 'base', siteCss = '', siteSettings = null, fontsList = [];
  let editing = null;            // element being styled (view)

  const loadSite = () => api.ui.api('design/settings').then(d => {
    siteCss = d.css || ''; siteSettings = d.settings; fontsList = d.fonts || [];
    paintSiteCss();
    return d;
  }).catch(() => null);
  loadSite();
  // The template's own look (theme kit): its classes on library blocks in the view, as the build adds them.
  let kitNow = null;
  const kitP = themeKit(api.ui.api).then(k => (kitNow = k));
  const dressLib = async () => { const k = await kitP; const d = api.doc; if (k && d && d.body) { addBridge(d, k); themeClasses(d.body, k); } };
  api.on('change', dressLib);

  // ---------------------------------------------------------------- the view: library styles, site design, editor helpers
  function paintSiteCss() {
    const doc = api.doc;
    if (!doc) return;
    let s = doc.getElementById('cms-view-design');
    if (!s) { s = doc.createElement('style'); s.id = 'cms-view-design'; doc.head.append(s); }
    s.textContent = previewCss(siteCss);
  }
  api.on('load', doc => {
    if (!doc.getElementById('cms-view-lib')) {
      const l = doc.createElement('link'); l.rel = 'stylesheet'; l.href = '/admin/design/library.css'; l.id = 'cms-view-lib';
      doc.head.prepend(l);              // before the page's own styles, as in the published page's order
      const st = doc.createElement('style'); st.id = 'cms-view-helpers';
      st.textContent = `html.cms-show-hidden .lib-mega, [data-cms-mega-open] > .lib-mega { display: block !important; }
        html.cms-show-hidden .lib-mega { position: static !important; }
        html.cms-show-hidden .lib-mega__panel[hidden] { display: block !important; }`;
      doc.head.append(st);
    }
    paintSiteCss();
    previewDesignStyle();
    dressLib();
    if (panel && panel.isOpen()) panel.redraw();
  });
  // background pictures in the page's own design style point at drafts in the view
  function previewDesignStyle() {
    const v = api.doc && api.doc.head.querySelector(`style[${ATTR}="${STYLE}"]`);
    if (v && /url\((['"]?)\/(?!\/|preview\/)/.test(v.textContent)) v.textContent = previewCss(v.textContent);
  }

  // ---------------------------------------------------------------- writing styles
  const viewStyle = () => {
    const doc = api.doc;
    let v = doc.head.querySelector(`style[${ATTR}="${STYLE}"]`);
    if (!v) { v = doc.createElement('style'); v.setAttribute(ATTR, STYLE); doc.head.append(v); }
    return v;
  };
  function idOf(el, create) {
    let id = el.getAttribute(ATTR);
    if (!id && create) {
      id = 's' + Math.random().toString(36).slice(2, 8);
      el.setAttribute(ATTR, id);          // the view at once; the saved copy on commit
    }
    return id;
  }
  // Show a change at once in the view only (while dragging a slider or picking a colour).
  function live(state) { viewStyle().textContent = previewCss(cssOf(state)); }
  // Keep a change: one undo step for the style and the element's id.
  function commit(state, el) {
    const css = cssOf(state);
    api.headStyle(STYLE, css);
    if (el) {
      const id = el.getAttribute(ATTR);
      const s = api.srcOf(el);
      if (s && id && s.getAttribute(ATTR) !== id) api.setBoth(el, ATTR, id);
    }
    previewDesignStyle();
    api.markDirty();
  }
  function change(el, key, value, { keep = true, dev = device } = {}) {
    const state = readState(api);
    const id = idOf(el, true);
    const devs = state[id] || (state[id] = {});
    const p = devs[dev] || (devs[dev] = {});
    if (value === '' || value === null || value === undefined) delete p[key]; else p[key] = value;
    if (!Object.keys(p).length) delete devs[dev];
    if (!Object.keys(devs).length) delete state[id];
    keep ? commit(state, el) : live(state);
    return state;
  }
  function changeMany(el, values) {
    const state = readState(api);
    const id = idOf(el, true);
    const p = ((state[id] || (state[id] = {}))[device] || (state[id][device] = {}));
    for (const [k, v] of Object.entries(values)) { if (v === '' || v == null) delete p[k]; else p[k] = v; }
    commit(state, el);
  }
  function clearStyle(el) {
    const state = readState(api), id = el.getAttribute(ATTR);
    if (!id || !state[id]) return;
    delete state[id];
    commit(state, null);
  }
  const propsOf = (el, dev = device) => {
    const id = el && el.getAttribute(ATTR);
    return (id && (readState(api)[id] || {})[dev]) || {};
  };

  // ---------------------------------------------------------------- reading the page: colours and fonts it uses
  function toHex(color) {
    const doc = api.doc;
    const t = doc.createElement('span');
    t.style.color = color;
    doc.body.append(t);
    const c = doc.defaultView.getComputedStyle(t).color;
    t.remove();
    const m = c.match(/rgba?\(([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)(?:[ ,/]+([\d.]+))?/);
    if (!m || (m[4] !== undefined && +m[4] === 0)) return '';
    return '#' + [m[1], m[2], m[3]].map(x => (+x | 0).toString(16).padStart(2, '0')).join('');
  }
  function palette() {
    const doc = api.doc, out = new Map();
    const root = doc.defaultView.getComputedStyle(doc.documentElement);
    const add = (css, label) => { const hex = toHex(css); if (hex && !out.has(hex)) out.set(hex, { css, label, hex }); };
    for (const sheet of doc.styleSheets) {
      let rules;
      try { rules = sheet.cssRules; } catch (e) { continue; }
      for (const r of rules || []) {
        if (!r.style || !/(^|,)\s*(:root|html|body)\s*(,|$)/.test(r.selectorText || '')) continue;
        for (const prop of r.style) {
          if (!prop.startsWith('--')) continue;
          const val = root.getPropertyValue(prop).trim();
          if (val && !/^\d|px|em|rem|%|ms|cubic|,\s*\d|url/.test(val) && CSS.supports('color', val)) add(`var(${prop})`, prop);
        }
      }
    }
    const count = new Map();
    for (const el of [...doc.body.querySelectorAll('*')].slice(0, 1500)) {
      const cs = doc.defaultView.getComputedStyle(el);
      for (const c of [cs.color, cs.backgroundColor]) { const hex = toHex(c); if (hex) count.set(hex, (count.get(hex) || 0) + 1); }
    }
    [...count.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10).forEach(([hex]) => { if (!out.has(hex)) out.set(hex, { css: hex, label: 'Used on this page', hex }); });
    for (const [css, label] of [['#ffffff', 'White'], ['#000000', 'Black']]) if (!out.has(css)) out.set(css, { css, label, hex: css });
    return [...out.values()].slice(0, 24);
  }
  function pageFonts() {
    const doc = api.doc, out = new Map();
    try { doc.fonts.forEach(f => { const fam = f.family.replace(/^["']|["']$/g, ''); if (!out.has(fam)) out.set(fam, [`"${fam}", sans-serif`, fam]); }); } catch (e) { /* ignore */ }
    for (const el of [doc.body, ...doc.body.querySelectorAll('h1, h2, p')].slice(0, 30)) {
      const fam = doc.defaultView.getComputedStyle(el).fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, '');
      if (fam && !out.has(fam)) out.set(fam, [doc.defaultView.getComputedStyle(el).fontFamily, fam]);
    }
    const mine = fontsList.map(f => [f.stack, f.family + (f.source === 'google' ? ' (added from Google Fonts)' : ' (uploaded)')]);
    for (const f of fontsList) out.delete(f.family);
    return [...mine, ...[...out.values()].map(([v, l]) => [v, l + ' (on this site)'])];
  }
  function decorations(el) {
    const win = api.doc.defaultView, out = [];
    for (const pseudo of ['::before', '::after']) {
      const cs = win.getComputedStyle(el, pseudo);
      if (cs.content === 'none' || cs.content === 'normal') continue;
      const has = toHex(cs.backgroundColor) || cs.backgroundImage !== 'none';
      if (has) out.push({ pseudo, color: cs.backgroundColor, big: el.getBoundingClientRect().height > 40 });
    }
    return out;
  }

  // ---------------------------------------------------------------- the panel
  const panel = api.addPanel({ id: 'design', label: 'Style', title: 'Style', render: draw, width: 360 });
  api.addToolbarButton({ id: 'style', label: 'Style', title: 'Colours, background, spacing and text of this part', onClick: () => panel.open() });
  api.on('select', () => { if (panel.isOpen()) panel.redraw(); markMegaOpen(); });
  document.querySelectorAll('[data-device]').forEach(b => b.addEventListener('click', () => {
    device = b.dataset.device === 'tablet' ? 'tablet' : b.dataset.device === 'mobile' ? 'mobile' : 'base';
    if (panel.isOpen()) panel.redraw();
  }));

  function draw(body) {
    const el = api.selected;
    editing = el;
    body.innerHTML = '';
    if (!el) {
      body.append(h(`<div class="dz-empty"><strong>Select something on the page</strong><p class="hint">Click a section, a heading, a picture or a button, then change its colours, background, spacing and text here.</p></div>`));
      return;
    }
    const p = propsOf(el);
    const parent = api.blockOf(el.parentElement);
    const inPart = el.closest('[data-part]');
    body.append(h(`<div class="dz-target"><div class="dz-target__name">${esc(api.nameOf(el))}</div>
      <div class="row">${parent ? '<button type="button" class="btn btn-xs" data-up title="Style the part it sits in">Select outer part</button>' : ''}
      ${el.getAttribute(ATTR) ? '<button type="button" class="btn btn-xs btn-ghost" data-clear>Clear all styles</button>' : ''}</div></div>`));
    if (inPart) body.append(h(`<p class="notice notice-warn dz-note">This is in the shared ${esc(inPart.getAttribute('data-part'))}. Its style applies on this page; set colours for every page in Design.</p>`));
    const up = body.querySelector('[data-up]'); if (up) up.onclick = () => api.select(parent);
    const clr = body.querySelector('[data-clear]'); if (clr) clr.onclick = () => { clearStyle(el); panel.redraw(); };

    const tabs = h(`<div class="dz-devices" role="tablist">${DEVICES.map(([k, l]) => `<button type="button" role="tab" class="dz-device${k === device ? ' on' : ''}" data-dev="${k}" aria-selected="${k === device}">${l}</button>`).join('')}</div>`);
    tabs.onclick = e => {
      const b = e.target.closest('[data-dev]');
      if (!b) return;
      device = b.dataset.dev;
      const btn = document.querySelector(`[data-device="${device === 'base' ? '' : device}"]`);
      if (btn) btn.click(); else panel.redraw();
    };
    body.append(tabs);
    if (device !== 'base') body.append(h(`<p class="hint dz-note">Changes here apply on ${device === 'tablet' ? 'tablets and phones' : 'phones'} only.</p>`));

    const pal = palette();
    const set = (key, keep = true) => v => change(el, key, v, { keep });
    const group = (title, open, ...rows) => {
      const g = h(`<details class="dz-group"${open ? ' open' : ''}><summary>${esc(title)}</summary><div class="dz-rows"></div></details>`);
      g.querySelector('.dz-rows').append(...rows.filter(Boolean));
      return g;
    };

    // colours
    const deco = decorations(el);
    body.append(group('Colours', true,
      colorRow('Text', p.color, set('color'), set('color', false), pal),
      colorRow('Background', p.bg, set('bg'), set('bg', false), pal),
      ...deco.map(d => colorRow(d.pseudo === '::before' ? 'Shape behind it' : 'Shape in front of it', p[d.pseudo === '::before' ? 'deco' : 'decoAfter'],
        set(d.pseudo === '::before' ? 'deco' : 'decoAfter'), set(d.pseudo === '::before' ? 'deco' : 'decoAfter', false), pal,
        'The theme draws a shape here (a band, a stripe, an overlay). This changes its colour.')),
    ));

    // background: gradient and picture
    const bgRows = [
      h('<div class="dz-sub">Gradient</div>'),
      h(`<div class="dz-inline"></div>`),
    ];
    bgRows[1].append(colorChip(p.grad1, v => changeMany(el, { grad1: v, grad2: p.grad2 || v }), pal, 'From'),
      colorChip(p.grad2, v => change(el, 'grad2', v), pal, 'To'),
      rangeInline('Angle', p.gradAngle || 135, 0, 360, 5, '°', v => change(el, 'gradAngle', v, { keep: false }), v => change(el, 'gradAngle', v)));
    if (p.grad1 || p.grad2) {
      const rm = h('<button type="button" class="btn btn-xs btn-ghost">Remove gradient</button>');
      rm.onclick = () => { changeMany(el, { grad1: '', grad2: '', gradAngle: '' }); panel.redraw(); };
      bgRows.push(rm);
    }
    const pic = h(`<div class="dz-pic">${p.bgImage ? `<span class="dz-pic__thumb" style="background-image:url('${esc('/admin/preview' + p.bgImage)}')"></span>` : ''}
      <button type="button" class="btn btn-sm" data-pick>${p.bgImage ? 'Change picture' : 'Background picture…'}</button>${p.bgImage ? '<button type="button" class="btn btn-sm btn-ghost" data-rm>Remove</button>' : ''}</div>`);
    pic.querySelector('[data-pick]').onclick = async () => {
      const m = await pickMedia({ kind: 'image', title: 'Background picture' });
      if (m) { changeMany(el, { bgImage: m.url }); panel.redraw(); }
    };
    const rmPic = pic.querySelector('[data-rm]');
    if (rmPic) rmPic.onclick = () => { changeMany(el, { bgImage: '', overlay: '', bgSize: '', bgPos: '', bgFixed: '' }); panel.redraw(); };
    bgRows.push(h('<div class="dz-sub">Picture</div>'), pic);
    if (p.bgImage) {
      bgRows.push(selectRow('Fit', p.bgSize || 'cover', [['cover', 'Fill the area'], ['contain', 'Show all of it'], ['auto', 'Actual size']], set('bgSize')),
        selectRow('Position', p.bgPos || 'center', [['center', 'Centre'], ['top', 'Top'], ['bottom', 'Bottom'], ['left', 'Left'], ['right', 'Right']], set('bgPos')),
        rangeRow('Darken for legible text', p.overlay || 0, 0, 85, 5, '%', set('overlay', false), set('overlay')),
        checkRow('Stays still while scrolling', p.bgFixed, set('bgFixed')));
    }
    body.append(group('Background', !!(p.grad1 || p.bgImage), ...bgRows));

    // backdrops
    const bdGrid = h('<div class="dz-backdrops"></div>');
    for (const [k, b] of Object.entries(BACKDROPS)) {
      const t = h(`<button type="button" class="dz-bd${(p.backdrop || 'none') === k ? ' on' : ''}" data-bd="${k}" title="${esc(b.label)}"><span class="dz-bd__sw"></span><span>${esc(b.label)}</span></button>`);
      const sw = t.querySelector('.dz-bd__sw');
      const sample = declsOf({ backdrop: k }, '').body.join(';').replace(/ !important/g, '');
      sw.setAttribute('style', sample.replace(/var\(--lib-brand, #3b5bdb\)/g, 'var(--brand, #445dad)'));
      t.onclick = () => { change(el, 'backdrop', k === 'none' ? '' : k); panel.redraw(); };
      bdGrid.append(t);
    }
    body.append(group('Backdrop', !!p.backdrop, bdGrid,
      p.backdrop && !['dots', 'grid', 'glass', 'dark', 'light', 'wave-top', 'wave-bottom'].includes(p.backdrop)
        ? colorRow('Backdrop colour', p.backdropColor, set('backdropColor'), set('backdropColor', false), pal) : null));

    // spacing
    const sp = (label, key) => selectRow(label, p[key] ?? '', SPACE.map(v => [v, v === '' ? 'Theme' : v + ' px']), set(key));
    body.append(group('Spacing', false,
      h('<div class="dz-sub">Inside (padding)</div>'), h('<div class="dz-grid2"></div>'),
      h('<div class="dz-sub">Outside (margin)</div>'), h('<div class="dz-grid2"></div>')));
    const spg = body.lastElementChild.querySelectorAll('.dz-grid2');
    spg[0].append(sp('Top', 'padT'), sp('Bottom', 'padB'), sp('Left', 'padL'), sp('Right', 'padR'));
    spg[1].append(sp('Top', 'marT'), sp('Bottom', 'marB'));

    // border and shadow
    body.append(group('Border and shadow', false,
      selectRow('Border', p.bw ?? '', [['', 'Theme'], ['0', 'None'], ['1', 'Thin'], ['2', 'Medium'], ['4', 'Thick'], ['8', 'Heavy']], set('bw')),
      p.bw && p.bw !== '0' ? colorRow('Border colour', p.bc, set('bc'), set('bc', false), pal) : null,
      p.bw && p.bw !== '0' ? selectRow('Border style', p.bs || 'solid', [['solid', 'Solid'], ['dashed', 'Dashed'], ['dotted', 'Dotted']], set('bs')) : null,
      selectRow('Corners', p.radius ?? '', [['', 'Theme'], ['0', 'Square'], ['4', 'Slightly round'], ['8', 'Round'], ['16', 'Rounder'], ['24', 'Very round'], ['pill', 'Pill']], set('radius')),
      selectRow('Shadow', p.shadow || '', Object.entries(SHADOWS), set('shadow'))));

    // text
    const fonts = [['', 'Theme font'], ...pageFonts(), ...SYSTEM_FONTS];
    body.append(group('Text', false,
      selectRow('Font', p.font || '', fonts, set('font')),
      rangeRow('Size', p.size || '', 10, 120, 1, 'px', set('size', false), set('size'), true),
      selectRow('Weight', p.weight || '', [['', 'Theme'], ['300', 'Light'], ['400', 'Regular'], ['500', 'Medium'], ['600', 'Semibold'], ['700', 'Bold'], ['800', 'Extra bold']], set('weight')),
      rangeRow('Line height', p.lh || '', 0.9, 2.4, 0.05, '', set('lh', false), set('lh'), true),
      rangeRow('Letter spacing', p.ls ?? '', -0.08, 0.3, 0.01, 'em', set('ls', false), set('ls'), true),
      segRow('Align', p.align || '', [['', 'Theme'], ['left', 'Left'], ['center', 'Centre'], ['right', 'Right']], set('align')),
      selectRow('Capitals', p.transform || '', [['', 'As written'], ['uppercase', 'ALL CAPITALS'], ['none', 'Normal']], set('transform'))));

    // size
    body.append(group('Size', false,
      selectRow('Widest', p.maxW || '', [['', 'Theme'], ['480', '480 px'], ['640', '640 px'], ['760', '760 px'], ['960', '960 px'], ['1160', '1160 px'], ['1400', '1400 px'], ['full', 'Full width']], set('maxW')),
      checkRow('Centre it', p.center, set('center')),
      selectRow('Least height', p.minH || '', [['', 'Theme'], ['240px', '240 px'], ['400px', '400 px'], ['50vh', 'Half the screen'], ['75vh', 'Most of the screen'], ['100vh', 'Full screen']], set('minH')),
      rangeRow('Opacity', p.opacity ?? '', 0, 100, 5, '%', set('opacity', false), set('opacity'), true)));

    // layout of its children
    const kids = [...el.children].filter(c => !/^(SCRIPT|STYLE|TEMPLATE)$/.test(c.tagName));
    if (kids.length >= 2) {
      body.append(group('Layout', false,
        segRow('Columns', p.cols || '', [['', 'Theme'], ['1', '1'], ['2', '2'], ['3', '3'], ['4', '4']], set('cols')),
        kids.length >= 2 ? segRow('First item', p.reverse === true ? 'swap' : p.reverse === false ? 'keep' : '', [['', 'Theme'], ['keep', 'First'], ['swap', 'Last']], v => change(el, 'reverse', v === 'swap' ? true : v === 'keep' ? false : '')) : null,
        selectRow('Gap', p.gap || '', SPACE.map(v => [v, v === '' ? 'Theme' : v + ' px']), set('gap')),
        h(`<p class="hint">Sets how the ${kids.length} parts inside it sit. Columns become one on phones unless you set Phone.</p>`)));
    }

    // visibility
    body.append(group('Show and hide', !!p.hide,
      checkRow(`Hide on ${device === 'base' ? 'every screen (desktop and smaller unless they are set)' : device === 'tablet' ? 'tablets and phones' : 'phones'}`, p.hide, set('hide'))));
  }

  // ---------------------------------------------------------------- controls
  function colorChip(value, onPick, pal, title) {
    const b = h(`<button type="button" class="dz-chip" title="${esc(title)}" aria-label="${esc(title)}"><span class="dz-chip__sw"></span><span class="dz-chip__label">${esc(title)}</span></button>`);
    b.querySelector('.dz-chip__sw').style.background = value ? (toHex(value) || value) : '';
    if (!value) b.classList.add('dz-chip--empty');
    b.onclick = () => colorPop(b, value, v => { onPick(v); panel.redraw(); }, () => {}, pal);
    return b;
  }
  function colorRow(label, value, onPick, onLive, pal, hint) {
    const row = h(`<div class="dz-row"><span class="dz-label">${esc(label)}</span><div class="dz-color"></div></div>`);
    const box = row.querySelector('.dz-color');
    const sw = h(`<button type="button" class="dz-sw" aria-label="${esc(label)} colour"></button>`);
    const hex = value ? toHex(value) : '';
    sw.style.background = hex || '';
    if (!value) sw.classList.add('dz-sw--empty');
    const name = h(`<span class="dz-color__name">${esc(value ? (value.startsWith('var(') ? value.slice(4, -1) : value) : 'Theme')}</span>`);
    sw.onclick = () => colorPop(sw, value, v => { onPick(v); panel.redraw(); }, onLive, pal);
    box.append(sw, name);
    if (value) {
      const x = h('<button type="button" class="dz-x" title="Back to the theme colour" aria-label="Reset">✕</button>');
      x.onclick = () => { onPick(''); panel.redraw(); };
      box.append(x);
    }
    if (hint) row.append(h(`<span class="hint dz-hint">${esc(hint)}</span>`));
    return row;
  }
  function colorPop(anchor, value, onPick, onLive, pal) {
    document.querySelectorAll('.dz-pop').forEach(x => x.remove());
    const pop = h(`<div class="dz-pop" role="dialog" aria-label="Choose a colour"><div class="dz-pop__head">Theme and page colours</div><div class="dz-pop__pal"></div>
      <div class="dz-pop__custom"><input type="color" aria-label="Any colour"><input class="input" type="text" placeholder="#1f2937 or rgb(…)" aria-label="Colour value"><button type="button" class="btn btn-sm btn-primary">Use</button></div></div>`);
    const palBox = pop.querySelector('.dz-pop__pal');
    for (const c of pal) {
      const s = h(`<button type="button" class="dz-pop__sw" title="${esc(c.label)}${c.css.startsWith('var(') ? ' (follows the theme)' : ''}" aria-label="${esc(c.label)}"></button>`);
      s.style.background = c.hex;
      if (value && (value === c.css || toHex(value) === c.hex)) s.classList.add('on');
      s.onclick = () => { close(); onPick(c.css); };
      palBox.append(s);
    }
    const color = pop.querySelector('input[type=color]'), text = pop.querySelector('input[type=text]');
    color.value = (value && toHex(value)) || '#3b5bdb';
    text.value = value || '';
    color.oninput = () => { text.value = color.value; onLive(color.value); };
    color.onchange = () => { close(); onPick(color.value); };
    const use = () => { const v = text.value.trim(); if (v && !CSS.supports('color', v)) { toast('That is not a colour', 'error'); return; } close(); onPick(v); };
    pop.querySelector('.btn').onclick = use;
    text.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); use(); } if (e.key === 'Escape') close(); };
    document.body.append(pop);
    const r = anchor.getBoundingClientRect();
    pop.style.top = Math.min(r.bottom + 6, innerHeight - pop.offsetHeight - 8) + 'px';
    pop.style.left = Math.max(8, Math.min(r.left - pop.offsetWidth + r.width, innerWidth - pop.offsetWidth - 8)) + 'px';
    const off = e => { if (!pop.contains(e.target) && e.target !== anchor) close(); };
    function close() { pop.remove(); document.removeEventListener('mousedown', off, true); }
    setTimeout(() => document.addEventListener('mousedown', off, true), 0);
    (pop.querySelector('.dz-pop__sw') || text).focus();
  }
  function selectRow(label, value, options, onChange) {
    const row = h(`<label class="dz-row"><span class="dz-label">${esc(label)}</span><select class="input dz-select"></select></label>`);
    const sel = row.querySelector('select');
    for (const [v, l] of options) sel.add(new Option(l, v));
    sel.value = value ?? '';
    if (sel.value !== String(value ?? '')) { sel.add(new Option(String(value), String(value))); sel.value = value; }
    sel.onchange = () => onChange(sel.value);
    return row;
  }
  function segRow(label, value, options, onChange) {
    const row = h(`<div class="dz-row"><span class="dz-label">${esc(label)}</span><div class="dz-seg" role="group" aria-label="${esc(label)}"></div></div>`);
    for (const [v, l] of options) {
      const b = h(`<button type="button" class="${String(value) === v ? 'on' : ''}" aria-pressed="${String(value) === v}">${esc(l)}</button>`);
      b.onclick = () => { onChange(v); panel.redraw(); };
      row.querySelector('.dz-seg').append(b);
    }
    return row;
  }
  function rangeRow(label, value, min, max, step, unit, onLive, onChange, clearable) {
    const row = h(`<div class="dz-row dz-row--range"><span class="dz-label">${esc(label)}</span><input type="range" min="${min}" max="${max}" step="${step}" aria-label="${esc(label)}"><span class="dz-val"></span></div>`);
    const r = row.querySelector('input'), out = row.querySelector('.dz-val');
    const show = () => { out.textContent = value === '' || value === undefined ? 'Theme' : `${r.value}${unit}`; };
    r.value = value === '' || value === undefined ? (min + max) / 2 : value;
    show();
    r.oninput = () => { value = r.value; show(); onLive(r.value); };
    r.onchange = () => onChange(r.value);
    if (clearable && value !== '' && value !== undefined) {
      const x = h('<button type="button" class="dz-x" title="Back to the theme" aria-label="Reset">✕</button>');
      x.onclick = () => { onChange(''); panel.redraw(); };
      row.append(x);
    }
    return row;
  }
  function rangeInline(label, value, min, max, step, unit, onLive, onChange) {
    const w = h(`<label class="dz-mini"><span>${esc(label)} <b>${value}${unit}</b></span><input type="range" min="${min}" max="${max}" step="${step}" value="${value}"></label>`);
    const r = w.querySelector('input');
    r.oninput = () => { w.querySelector('b').textContent = r.value + unit; onLive(r.value); };
    r.onchange = () => onChange(r.value);
    return w;
  }
  function checkRow(label, value, onChange) {
    const row = h(`<label class="check dz-check"><input type="checkbox"> ${esc(label)}</label>`);
    row.querySelector('input').checked = !!value;
    row.querySelector('input').onchange = e => { onChange(e.target.checked ? true : ''); panel.redraw(); };
    return row;
  }

  // ---------------------------------------------------------------- library tab
  // Thumbnails show a header with its first menu open, and a see-through header over a dark picture.
  const THUMB_CSS = `.lib-nav__menu > .lib-nav__item:first-child > .lib-mega { display: block; }
    .lib-nav--transparent { position: relative; background: linear-gradient(120deg, #1f2a44, #4b5b7c); min-height: 260px; }
    .lib-nav--transparent + * { padding-top: 0; }`;
  // Our styles first (template bridge, library), then the template's: the same order as the published page.
  const libHead = () => `${kitNow && kitNow.bridge ? `<style data-cms-theme>${kitNow.bridge}</style>` : ''}<link rel="stylesheet" href="/admin/design/library.css">${api.stylesHead}<style>${previewCss(siteCss)}${THUMB_CSS}</style>`;
  api.addAddTab({ id: 'library', label: 'Library', first: true, render: drawLibrary });
  let libCat = 'heroes';
  function drawLibrary(body) {
    body.innerHTML = '';
    const search = h('<input class="input lib-search" type="search" placeholder="Search: hero, pricing, mega menu, dropdown…" aria-label="Search the library">');
    const cats = h(`<select class="input lt-edcat" aria-label="Kind of component">${CATEGORIES.map(c => `<option value="${c.id}">${esc(c.label)} (${BLOCKS.filter(b => b.cat === c.id).length})</option>`).join('')}</select>`);
    cats.value = libCat;
    const build = h('<button type="button" class="btn btn-sm btn-primary lt-edbuild">Build a mega menu</button>');
    build.onclick = () => openBuilder(null);
    const buildHero = h('<button type="button" class="btn btn-sm lt-edbuild">Build a hero</button>');
    buildHero.onclick = () => openHeroBuilder(null);
    const list = h('<div></div>');
    body.append(h(`<p class="hint" style="margin-bottom:8px">${BLOCKS.length} ready-made components that take your template's colours, fonts, buttons and fields. <a href="/admin/blocks/library" target="_blank" rel="noopener">Browse them large</a></p>`),
      search, h('<div class="row lt-edrow"></div>'), list);
    body.querySelector('.lt-edrow').append(cats, build, buildHero);
    const paint = () => {
      const q = search.value.trim();
      list.innerHTML = '';
      const items = q ? searchBlocks(q) : BLOCKS.filter(b => b.cat === libCat);
      cats.disabled = !!q;
      if (!items.length) list.append(h('<div class="empty">Nothing matches. Try hero, menu, price, quote or footer.</div>'));
      const groups = new Map();
      for (const b of items) { if (!groups.has(b.category)) groups.set(b.category, []); groups.get(b.category).push(b); }
      for (const [cat, its] of groups) {
        const g = h('<div class="thumbs"></div>');
        for (const it of its) {
          const t = thumb(kitNow ? { ...it, html: themeHtml(it.html, kitNow) } : it, libHead(), api.prefix + (api.page.includes('/') ? api.page.slice(0, api.page.lastIndexOf('/') + 1) : ''));
          t.onclick = () => (it.size === 'small' && addIntoColumn(it.html)) || addBlock(it.size === 'small' ? `<section class="lib-section lib-section--tight" data-lib="section"><div class="lib-wrap">\n${it.html}\n</div></section>` : it.html);
          g.append(t);
        }
        list.append(h(`<div class="cat">${esc(cat)}</div>`), g);
      }
    };
    search.oninput = paint;
    cats.onchange = () => { libCat = cats.value; paint(); };
    paint();
    if (!kitNow) kitP.then(k => { if (k && body.isConnected) paint(); });
  }
  // Blocks take the template's colours through the bridge (--cms-*), so nothing is pinned in Design any more.
  async function addBlock(html) {
    api.insertHTML(html);
    dressLib();
  }

  // ---------------------------------------------------------------- headers: where they are, placing, the menu builder
  // The page's own top header in the view: a shared header part, a <header> or a library header, outside the content.
  function topHeader() {
    const doc = api.doc;
    if (!doc || !doc.body) return null;
    const el = [...doc.body.querySelectorAll('header, [data-lib="nav"], [data-part="header"], [data-part="nav"]')]
      .find(x => !x.closest('main, article, footer, aside, cms-ui') && !x.querySelector('main'));
    if (!el) return null;
    const part = el.closest('[data-part]');
    return part && !part.querySelector('main') ? part : el;
  }
  // A replaced header's ids stay as hidden stand-ins, so the template's own script still finds them.
  function keepIds(html, old) {
    const src = api.srcOf(old) || old;
    const ids = [...src.querySelectorAll('[id]')].filter(e => !/^(SCRIPT|STYLE|TEMPLATE)$/.test(e.tagName) && !html.includes(`id="${e.id}"`));
    if (!ids.length) return html;
    const keep = ids.map(e => { const c = document.createElement(e.tagName.toLowerCase()); c.id = e.id; return c.outerHTML; }).join('');
    const i = html.lastIndexOf('</');
    return html.slice(0, i) + `<div class="lib-keep" hidden aria-hidden="true">${keep}</div>` + html.slice(i);
  }
  // Move a view element (and its saved copy) before another one.
  function moveTo(node, ref) {
    const s = api.srcOf(node), rs = api.srcOf(ref);
    if (!s || !rs) return;
    rs.parentElement.insertBefore(s, rs);
    ref.parentElement.insertBefore(node, ref);
    api.markDirty();
    api.select(node);
  }
  const outermost = n => { while (n && n.parentElement && !n.parentElement.matches('main, body')) n = n.parentElement; return n; };
  // at: 'top' (under the header), 'first' (very top), 'end' (above the footer) or 'replace' (the page's header)
  // The page's own bottom footer in the view: the shared footer part, or the last <footer> outside the content.
  function bottomFooter() {
    const doc = api.doc;
    if (!doc) return null;
    const part = doc.querySelector('[data-part="footer"]');
    if (part) return part;
    const all = [...doc.querySelectorAll('footer, [data-lib="footer"]')].filter(f => !f.closest('main, article, aside, section') && !f.parentElement.closest('footer'));
    return all[all.length - 1] || null;
  }
  function placeAt(html, at) {
    const foot = at === 'replace-footer' ? bottomFooter() : null;
    if (at === 'replace-footer') {
      if (foot) {
        const part = foot.getAttribute('data-part');
        const out = part ? html.replace(/^(\s*<[a-zA-Z][\w-]*)/, `$1 data-part="${part}"`) : html;
        api.replaceBlock(foot, keepIds(out, foot)); dressLib(); return;
      }
      at = 'end';
    }
    const head = topHeader();
    if (at === 'replace' && head) { api.replaceBlock(head, keepIds(html, head)); dressLib(); return; }
    if (at === 'end') { api.insertHTML(html, null); dressLib(); return; }
    if (at === 'top' && head) { api.insertHTML(html, head); dressLib(); return; }
    api.insertHTML(html, null);
    const node = outermost(api.selected);
    if (node) {
      const parent = at === 'first' ? api.doc.body : node.parentElement;
      const ref = [...parent.children].find(c => !/^(SCRIPT|STYLE|LINK|TEMPLATE|CMS-UI)$/.test(c.tagName) && c !== node && !c.contains(node));
      if (ref) moveTo(node, ref);
    }
    dressLib();
  }
  // Something chosen in "Our components" (Add to a page) waits for this page to open.
  let handled = false;
  api.on('load', () => {
    if (handled) return;
    handled = true;
    const q = new URLSearchParams(location.search);
    const key = q.get('lib-add');
    if (!key) return;
    q.delete('lib-add');
    history.replaceState(null, '', location.pathname + (q.toString() ? '?' + q : ''));
    const job = takeHandOff(key);
    if (!job || !job.html) return toast('The component to add was not found. Add it again from Blocks and parts.', 'error');
    setTimeout(() => {
      try { placeAt(job.html, job.at); toast(`Added ${job.name || 'the component'}. Press Save to keep it.`, 'ok'); }
      catch (err) { fail(err); }
    }, 60);
  });

  // The mega menu builder: from the Library tab (a new menu) or on a selected header (Edit menu).
  async function openBuilder(root) {
    let menu = null, html = '';
    if (root) {
      html = api.cleanOuter(root);
      const id = root.getAttribute('data-lib-menu');
      if (id) {
        const saved = await api.ui.api('library/menu?id=' + encodeURIComponent(id)).catch(() => null);
        const norm = x => String(x || '').replace(/\s+/g, ' ').replace(/\s(data-part|data-cms-style|data-lib-design)="[^"]*"/g, '').trim();
        if (saved && norm(saved.html) === norm(html)) menu = saved.menu;
        else if (saved) { menu = { ...menuFromHtml(html), id: saved.id, name: saved.name }; }
      }
    }
    const head = root || topHeader();
    const part = head && head.getAttribute('data-part');
    builderDialog({
      menu, html, can: api.can,
      title: root ? 'Edit the menu' : 'Build a mega menu',
      useLabel: head ? (part ? 'Use it as the shared header' : 'Use it as this page\'s header') : 'Put it at the top of this page',
      onUse: async out => {
        const keep = part ? out.replace(/^(\s*<header\b)/, `$1 data-part="${part}"`) : out;
        if (head) api.replaceBlock(head, keepIds(keep, head)); else placeAt(out, 'first');
        dressLib();
        toast(part ? 'Menu placed. Saving this page updates every page that shares the header.' : 'Menu placed. Press Save to keep it.', 'ok');
      },
    });
  }
  api.addToolbarButton({ id: 'mega-edit', label: 'Edit menu', title: 'Change this menu in the mega menu builder: items, panels, links, logo and look',
    when: el => !!(el && el.closest && el.closest('[data-lib="nav"]')), onClick: el => openBuilder(el.closest('[data-lib="nav"]')).catch(fail) });

  // ---------------------------------------------------------------- change design and layout of a selected block
  const libRoot = el => el && el.closest('[data-lib]');
  api.addToolbarButton({ id: 'design-switch', label: 'Change design', title: 'Swap this header or hero for another design, keeping its words and links',
    when: el => !!designKind(el), onClick: el => designMenu(el) });
  api.addMoreItem({ label: 'Change layout…', when: el => !!el, onClick: el => layoutMenu(el) });

  function anchorFor(el) {
    const ui = api.doc.querySelector('cms-ui');
    const btn = ui && ui.shadowRoot.querySelector('[data-act="design-switch"]');
    const fr = document.getElementById('frame').getBoundingClientRect(), r = (btn || el).getBoundingClientRect();
    return { getBoundingClientRect: () => new DOMRect(fr.left + r.left, fr.top + r.top, r.width, r.height), focus() {} };
  }
  function designMenu(el) {
    const kind = designKind(el);
    const root = kind.root;
    popMenu(anchorFor(el), VARIANTS[kind.kind].map(v => ({ label: v.label, onClick: () => {
      try {
        const html = switchDesign(api.cleanOuter(root), kind.kind, v.id);
        api.replaceBlock(root, html);
        toast(`Changed to ${v.label}. Undo with ⌘Z.`, 'ok');
      } catch (err) { fail(err); }
    } })));
  }
  function layoutMenu(el) {
    const lib = libRoot(el);
    const grid = lib && (el.closest('.lib-grid') || lib.querySelector('.lib-grid'));
    if (!grid) {             // a theme section: the Style panel's Layout group sets its columns
      panel.open();
      setTimeout(() => { const g = [...document.querySelectorAll('#designPanel .dz-group')].find(x => x.querySelector('summary').textContent === 'Layout'); if (g) { g.open = true; g.scrollIntoView({ block: 'start' }); } else toast('Select the part that holds the columns (Select outer part), then use Layout.', ''); }, 50);
      return;
    }
    const set = cls => {
      const s = api.srcOf(grid);
      const next = (s.getAttribute('class') || '').split(/\s+/).filter(c => !/^lib-grid--(1|2|3|4|21|12|sidebar)$/.test(c)).concat(cls ? [cls] : []).join(' ');
      api.setAttr(grid, 'class', next);
    };
    const toggle = cls => { const s = api.srcOf(grid); const has = s.classList.contains(cls); api.setAttr(grid, 'class', (s.getAttribute('class') + (has ? '' : ' ' + cls)).replace(has ? new RegExp(`\\s*${cls}\\b`) : /$^/, '').trim()); };
    const tone = t => api.setAttr(lib, 'data-lib-tone', t || null);
    const bg = b => api.setAttr(lib, 'data-lib-bg', b || null);
    const fr = document.getElementById('frame').getBoundingClientRect(), r = el.getBoundingClientRect();
    popMenu({ getBoundingClientRect: () => new DOMRect(fr.left + r.left + 20, fr.top + Math.max(r.top, 0) + 20, 10, 10), focus() {} }, [
      ...LAYOUTS.map(l => ({ label: l.label, onClick: () => set(l.cls) })),
      { label: 'Swap sides', onClick: () => toggle('lib-grid--reverse') },
      '-',
      { label: 'Plain background', onClick: () => tone('') },
      { label: 'Tinted background', onClick: () => tone('tint') },
      { label: 'Dark background', onClick: () => tone('dark') },
      { label: 'Brand colour background', onClick: () => tone('brand') },
      '-',
      ...[['', 'No backdrop'], ['gradient', 'Soft gradient'], ['mesh', 'Mesh'], ['dots', 'Dots'], ['grid', 'Grid'], ['blobs', 'Blobs'], ['split', 'Diagonal split']]
        .map(([k, l]) => ({ label: l, onClick: () => bg(k) })),
    ]);
  }

  // ---------------------------------------------------------------- heroes: the hero builder in a dialog
  function openHeroBuilder(root) {
    const html = root ? api.cleanOuter(root) : '';
    const load = root && root.getAttribute('data-lib-hero') && root.getAttribute('data-lib-hero') !== 'new'
      ? api.ui.api('library/hero?id=' + encodeURIComponent(root.getAttribute('data-lib-hero'))).then(r => r.hero).catch(() => null) : Promise.resolve(null);
    load.then(saved => {
      const hero = saved || (html ? heroFromHtml(html) : null);
      if (hero && html && !saved) hero.id = '';
      heroDialog({
        hero, title: root ? 'Edit hero' : 'Build a hero', useLabel: root ? 'Put it in place of this hero' : 'Add it to this page', can: api.can,
        onUse: out => {
          if (root && root.isConnected) api.replaceBlock(root, out);
          else { const top = topHeader(); top ? api.insertHTML(out, top) : api.insertHTML(out, null); }
          dressLib();
          toast(root ? 'Hero changed. Press Save to keep it.' : 'Hero added. Press Save to keep it.', 'ok');
        },
      });
    }).catch(fail);
  }
  api.addToolbarButton({ id: 'hero-edit', label: 'Edit hero', title: 'Change this hero in the hero builder: layout, words, buttons, picture or video, overlay, height',
    when: el => !!(el && el.closest && el.closest('[data-lib="hero"]')), onClick: el => openHeroBuilder(el.closest('[data-lib="hero"]')) });

  // ---------------------------------------------------------------- columns: count and split, nothing lost
  const START_COL = '<div class="lib-col" data-lib-drop><h3 class="lib-h3">New column</h3><p class="lib-text">Write here, or select this column and add text, a picture or a button from the Library.</p></div>';
  const rowOf = el => el && el.closest && el.closest('.lib-cols, [data-lib] .lib-grid');
  function columnsTarget(el) {
    const row = rowOf(el);
    if (row) return { row };
    const sec = el.closest('[data-lib]') || api.sectionOf(el);
    return sec && sec !== api.doc.body ? { sec } : null;
  }
  function countOf(row) {
    if (row.matches('.lib-cols')) return Number(row.getAttribute('data-lib-cols')) || row.children.length;
    const m = (row.className.match(/lib-grid--(1|2|3|4)\b/) || [])[1];
    return m ? Number(m) : (/lib-grid--(21|12|sidebar)/.test(row.className) ? 2 : row.children.length);
  }
  // Rebuild a row with n columns: extra columns get starter words; the words of columns that go move into the last
  // one that stays, so nothing written is lost.
  function setColumns(target, n, split) {
    const doc = api.doc;
    let viewEl, html;
    if (target.row) {
      viewEl = target.row;
      html = api.cleanOuter(viewEl);
    } else {
      // a section without columns: its content becomes the first column
      viewEl = target.sec;
      const t = document.createElement('template');
      t.innerHTML = api.cleanOuter(viewEl);
      const root = t.content.firstElementChild;
      let box = root.querySelector(':scope > .lib-wrap') || root;
      while (box.children.length === 1 && /^(DIV|ARTICLE)$/.test(box.firstElementChild.tagName) && !box.firstElementChild.matches('.lib-grid, .lib-cols, .lib-card, form')) box = box.firstElementChild;
      const inLib = !!viewEl.closest('[data-lib]');
      const cols = t.content.ownerDocument.createElement('div');
      cols.className = 'lib-cols';
      if (!inLib) cols.setAttribute('data-lib', 'columns');
      cols.setAttribute('data-lib-cols', '1');
      const col = t.content.ownerDocument.createElement('div');
      col.className = 'lib-col'; col.setAttribute('data-lib-drop', '');
      while (box.firstChild) col.append(box.firstChild);
      cols.append(col); box.append(cols);
      return finish(viewEl, root, cols, n, split);
    }
    const t = document.createElement('template');
    t.innerHTML = html;
    const row = t.content.firstElementChild;
    return finish(viewEl, row, row, n, split);
  }
  function finish(viewEl, root, row, n, split) {
    const isCols = row.matches('.lib-cols');
    const kids = [...row.children].filter(c => !c.matches('.lib-keep'));
    const make = () => { const t = document.createElement('template'); t.innerHTML = isCols ? START_COL : START_COL.replace('class="lib-col" data-lib-drop', 'class="lib-stack"'); return t.content.firstElementChild; };
    for (let i = kids.length; i < n; i++) { const c = make(); row.append(c); kids.push(c); }
    if (kids.length > n) {
      const keep = kids[n - 1];
      for (const extra of kids.slice(n)) {
        if (isCols || extra.matches('.lib-col')) while (extra.firstChild) keep.append(extra.firstChild);
        else keep.append(extra);
        extra.remove();
      }
    }
    if (isCols) {
      row.setAttribute('data-lib-cols', String(n));
      if (n === 2) row.setAttribute('data-lib-split', split || '50-50'); else row.removeAttribute('data-lib-split');
    } else {
      row.className = row.className.split(/\s+/).filter(c => !/^lib-grid--(1|2|3|4|21|12|sidebar)$/.test(c)).concat(`lib-grid--${n}`).join(' ');
      if (n === 2 && split && split !== '50-50') row.setAttribute('data-lib-split', split); else row.removeAttribute('data-lib-split');
    }
    api.replaceBlock(viewEl, root.outerHTML);
    dressLib();
    toast(`${n === 1 ? 'One column' : n + ' columns'}${n === 2 && split && split !== '50-50' ? ', ' + split.replace('-', ' and ') : ''}. Undo with ⌘Z.`, 'ok');
  }
  function columnsMenu(el) {
    const target = columnsTarget(el);
    if (!target) return toast('Select a section first.', '');
    const now = target.row ? countOf(target.row) : 0;
    const nowSplit = target.row ? (target.row.getAttribute('data-lib-split') || (now === 2 ? '50-50' : '')) : '';
    const mark = (n, sp) => (n === now && (n !== 2 || sp === nowSplit) ? ' (now)' : '');
    const ui = api.doc.querySelector('cms-ui');
    const btn = ui && ui.shadowRoot.querySelector('[data-act="columns"]');
    const fr = document.getElementById('frame').getBoundingClientRect(), r = (btn || el).getBoundingClientRect();
    popMenu({ getBoundingClientRect: () => new DOMRect(fr.left + r.left, fr.top + r.top, r.width, r.height), focus() {} }, [
      { label: 'One column' + mark(1, ''), onClick: () => setColumns(target, 1, '') },
      ...SPLITS[2].map(sp => ({ label: SPLIT_LABELS[sp] + mark(2, sp), onClick: () => setColumns(target, 2, sp) })),
      { label: 'Three columns' + mark(3, ''), onClick: () => setColumns(target, 3, '') },
      { label: 'Four columns' + mark(4, ''), onClick: () => setColumns(target, 4, '') },
    ]);
  }
  api.addToolbarButton({ id: 'columns', label: 'Columns', title: 'One, two, three or four columns, or how two columns share the row. Nothing you wrote is lost.',
    when: el => !!(el && el.closest && (rowOf(el) || el.matches('section, [data-lib]:not([data-lib="nav"]):not([data-lib="footer"])'))), onClick: el => columnsMenu(el) });
  // A small piece from the Library goes into the selected column, under what is selected there.
  function addIntoColumn(html) {
    const sel = api.selected;
    const col = sel && sel.closest && sel.closest('.lib-col, [data-lib-drop]');
    if (!col) return false;
    let after = sel === col ? col.lastElementChild : sel;
    while (after && after.parentElement !== col) after = after.parentElement;
    // rebuilt as a whole so the piece lands inside the column (the editor would put a block with parts after the section)
    const at = after ? [...col.children].indexOf(after) : -1;
    const t = document.createElement('template');
    t.innerHTML = api.cleanOuter(col);
    const copy = t.content.firstElementChild;
    const ref = at >= 0 ? copy.children[at] : null;
    if (ref) ref.insertAdjacentHTML('afterend', html); else copy.insertAdjacentHTML('beforeend', html);
    api.replaceBlock(col, copy.outerHTML);
    dressLib();
    return true;
  }

  // ---------------------------------------------------------------- video settings
  const playerOf = el => el && el.closest && el.closest('[data-lib-video]');
  const vbgOf = el => el && el.closest && el.closest('.lib-vbg');
  api.addToolbarButton({ id: 'video-set', label: 'Video', title: 'The video: its address (a file, YouTube or Vimeo), the overlay and the height',
    when: el => !!(playerOf(el) || vbgOf(el)), onClick: el => videoSettings(el) });
  function videoSettings(el) {
    const player = playerOf(el), vbg = !player && vbgOf(el);
    if (player) {
      const link = player.querySelector('.lib-vplayer__play');
      const body = h(`<form class="vs-form"><div class="field"><label for="vs-url">Video</label><div class="row"><input class="input grow mono" id="vs-url" name="url" placeholder="https://www.youtube.com/watch?v=… or a video file"><button type="button" class="btn btn-sm" data-pick>Choose</button></div><p class="hint">A YouTube or Vimeo link plays only when the reader presses play: nothing loads from those sites before that. Change the poster with Change picture.</p></div>
        <div class="field"><label for="vs-title">What the video is (read out to people who cannot see it)</label><input class="input" id="vs-title" name="title" maxlength="140"></div></form>`);
      body.elements.url.value = player.getAttribute('data-lib-video') || '';
      body.elements.title.value = ((link && link.getAttribute('aria-label')) || '').replace(/^Play the video: /, '');
      body.querySelector('[data-pick]').onclick = async () => { const m = await pickMedia({ kind: 'video', title: 'Video' }); if (m) body.elements.url.value = m.url; };
      api.ui.modal({ title: 'Video', body, actions: [{ label: 'Cancel' }, { label: 'Save', kind: 'primary', onClick: () => {
        const url = body.elements.url.value.trim();
        if (url && !/^(https?:\/\/|\/(?!\/))[^\s"'<>]+$/i.test(url)) { toast('Use a full web address (https://…) or a file from Media.', 'error'); return false; }
        const t = document.createElement('template');
        t.innerHTML = api.cleanOuter(player);
        const root = t.content.firstElementChild;
        root.setAttribute('data-lib-video', url);
        const a = root.querySelector('.lib-vplayer__play');
        if (a) { a.setAttribute('href', url || '#'); a.setAttribute('aria-label', 'Play the video: ' + (body.elements.title.value.trim() || 'the video')); }
        root.querySelectorAll('.lib-vplayer__note').forEach(n => n.remove());
        const from = videoSource(url);
        if (from) root.insertAdjacentHTML('beforeend', `<p class="lib-vplayer__note">Plays from ${from}. Nothing loads from ${from} until you press play.</p>`);
        api.replaceBlock(player, root.outerHTML);
      } }] });
      return;
    }
    const st = vbg.getAttribute('style') || '';
    const cur = { overlay: vbg.getAttribute('data-lib-overlay') || 'dark', strength: Number((st.match(/--lib-ov:\s*(\d+)%/) || [])[1] || 55), height: ((st.match(/--lib-vh:\s*([^;]+)/) || [])[1] || '').trim() };
    const body = h(`<form class="vs-form">
      <div class="field"><label for="vs-ov">Overlay colour</label><select class="input" id="vs-ov" name="overlay">${OVERLAYS.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join('')}</select></div>
      <div class="field"><label for="vs-st">Overlay strength <output></output></label><input id="vs-st" name="strength" type="range" min="0" max="90" step="1"><p class="hint" data-floor></p></div>
      <div class="field"><label for="vs-h">Height</label><select class="input" id="vs-h" name="height">${HEIGHTS.filter(x => x[2]).map(([v, l, css]) => `<option value="${esc(css)}">${esc(l)}</option>`).join('')}</select></div>
      <p class="hint">Change the video itself with Change video on the video. It never plays for people who ask their device for less motion.</p></form>`);
    const f = body.elements;
    f.overlay.value = cur.overlay; f.strength.value = cur.strength; f.height.value = cur.height || HEIGHTS[2][2];
    const sync = () => { const floor = FLOOR[f.overlay.value] || 0; body.querySelector('output').textContent = Math.max(Number(f.strength.value), floor) + '%';
      body.querySelector('[data-floor]').textContent = floor ? `Never lighter than ${floor}%, so the words stay readable.` : 'No overlay: make sure the video is dark or plain where the words are.'; };
    f.overlay.onchange = sync; f.strength.oninput = sync; sync();
    api.ui.modal({ title: 'Background video', body, actions: [{ label: 'Cancel' }, { label: 'Save', kind: 'primary', onClick: () => {
      api.snapshot();
      api.setBoth(vbg, 'data-lib-overlay', f.overlay.value);
      const next = st.replace(/--lib-ov:[^;]*;?/g, '').replace(/--lib-vh:[^;]*;?/g, '').replace(/;\s*$/, '');
      api.setBoth(vbg, 'style', [next, `--lib-ov:${Number(f.strength.value)}%`, `--lib-vh:${f.height.value}`].filter(Boolean).join(';'));
      api.markDirty(); api.place();
    } }] });
  }

  // Keep a mega menu open in the editor while something inside it is selected, so it can be edited.
  function markMegaOpen() {
    const doc = api.doc;
    if (!doc) return;
    doc.querySelectorAll('[data-cms-mega-open]').forEach(x => x.removeAttribute('data-cms-mega-open'));
    const item = api.selected && api.selected.closest('.lib-nav__item');
    if (item && item.querySelector('.lib-mega')) item.setAttribute('data-cms-mega-open', '');
  }
}
