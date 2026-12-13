// "Change design": swap a header or a hero for another design and keep its words, links and pictures.
// Works on library blocks and on a theme's own header or hero (which become library blocks).
import { IMG } from './lib/kit.js';

const NAV_MODS = ['centered', 'split', 'transparent', 'sticky', 'drawer', 'dark', 'mdrawer', 'brand', 'floating'];
export const VARIANTS = {
  nav: [
    { id: 'simple', label: 'Simple: logo, links, buttons', mods: [] },
    { id: 'cta', label: 'Add a call-to-action button', mods: [], cta: true, add: true },
    { id: 'centered', label: 'Centred logo', mods: ['centered'] },
    { id: 'split', label: 'Split: links in the middle', mods: ['split'], cta: true },
    { id: 'transparent', label: 'See-through over the hero', mods: ['transparent'] },
    { id: 'sticky', label: 'Sticky, slims down on scroll', mods: ['sticky'] },
    { id: 'announce', label: 'Add an announcement bar on top', mods: [], announce: true, add: true },
    { id: 'drawer', label: 'Menu button with side drawer', mods: ['drawer'] },
    { id: 'dark', label: 'Dark header', mods: ['dark'] },
  ],
  hero: [
    { id: 'centred', label: 'Centred text' },
    { id: 'right', label: 'Picture on the right' },
    { id: 'left', label: 'Picture on the left' },
    { id: 'image', label: 'Full picture behind the text' },
    { id: 'split', label: 'Half picture, edge to edge' },
    { id: 'gradient', label: 'Colour mesh backdrop' },
    { id: 'dark', label: 'Dark band' },
    { id: 'card', label: 'Text on a card over a picture' },
    { id: 'minimal', label: 'Large type, nothing else' },
  ],
};

// What can be switched: a library header/hero, a theme's <header>, or a theme's hero (a block whose class says
// hero, banner or masthead, holding the page's h1).
const HERO_CLASS = /(^|\s)(hero|banner|masthead|jumbotron|intro|splash)((--|_)[\w-]+)?(\s|$)/i;
export function designKind(el) {
  if (!el || !el.closest) return null;
  const lib = el.closest('[data-lib="nav"], [data-lib="hero"]');
  if (lib) return { kind: lib.getAttribute('data-lib'), root: lib };
  const header = el.closest('header');
  if (header && !header.closest('article, main section') && header.querySelectorAll('a').length >= 2 && !header.querySelector('h1 ~ p, h1 + p')) return { kind: 'nav', root: header };
  for (let n = el; n && n.tagName !== 'BODY'; n = n.parentElement) {
    if (HERO_CLASS.test(n.getAttribute('class') || '') && n.querySelector('h1') && n.querySelectorAll('h1, h2, h3').length <= 4 && !n.closest('[data-part]')) return { kind: 'hero', root: n };
  }
  return null;
}

const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const parse = html => { const t = document.createElement('template'); t.innerHTML = html; return t.content.firstElementChild; };
const keepAttrs = (from, to, names) => { for (const n of names) if (from.hasAttribute(n)) to.setAttribute(n, from.getAttribute(n)); };
const isButton = a => /\b(btn|button|cta)\b/i.test(a.className || '') || /\bbtn|button\b/.test(a.getAttribute('class') || '');
let uid = 0;
// Elements of a theme's header or hero that have an id (a menu button, a mobile menu): kept, hidden and empty,
// so the theme's own script still finds them instead of stopping with an error.
function keptIds(root, carried) {
  const out = [];
  for (const el of root.querySelectorAll('[id]')) {
    if (carried.some(c => c && (c === el || c.contains(el))) || el.closest('ul ul')) continue;
    if (out.some(x => x.contains(el))) continue;
    out.push(el);
  }
  return out.map(el => { const c = el.cloneNode(false); c.removeAttribute('class'); return c.outerHTML; }).join('');
}
const nid = p => `${p}-${Date.now().toString(36)}${(++uid).toString(36)}`;

// ---------------------------------------------------------------- headers
function readNav(root) {
  if (root.matches('.lib-nav')) {
    const brand = root.querySelector('.lib-nav__brand');
    const items = [...root.querySelectorAll('.lib-nav__menu > li')].map(li => li.outerHTML);
    const end = root.querySelector('.lib-nav__end');
    const announce = root.querySelector('.lib-announce');
    const keep = root.querySelector(':scope > .lib-keep');
    return { brand: brand ? brand.outerHTML : '', items, end: end ? end.innerHTML : '', announce: announce ? announce.innerHTML : '',
      mods: NAV_MODS.filter(m => root.classList.contains('lib-nav--' + m)), keep: keep ? keep.innerHTML : '' };
  }
  // a theme header: first link with a picture or a logo/brand class is the brand; the menu keeps its dropdowns
  const links = [...root.querySelectorAll('a[href]')];
  const brandA = links.find(a => a.querySelector('img, svg') || /logo|brand/i.test(a.className + ' ' + (a.parentElement ? a.parentElement.className : ''))) || links[0];
  let brand = '';
  if (brandA) {
    const b = brandA.cloneNode(true);
    b.setAttribute('class', 'lib-nav__brand');
    brand = b.outerHTML;
  }
  const rest = links.filter(a => a !== brandA && !(brandA && brandA.contains(a)));
  const buttons = rest.filter(a => isButton(a) && !a.closest('li li'));
  // links keep their own attributes (a theme's script may route on data-route and the like), only their look changes
  const as = (a, cls) => { const c = document.createElement('a'); for (const at of a.attributes) if (!/^(class|style|aria-haspopup)$/.test(at.name)) c.setAttribute(at.name, at.value); c.className = cls; c.textContent = a.textContent.trim(); return c.outerHTML; };
  const link = a => as(a, 'lib-nav__link');
  const label = li => { const t = li.querySelector(':scope > a, :scope > button, :scope > span, :scope > div > a'); return t ? t.textContent.trim() : ''; };
  const menu = [...root.querySelectorAll('ul')].find(u => !u.parentElement.closest('ul') && u.querySelectorAll(':scope > li').length >= 2);
  let items = [];
  if (menu) {
    items = [...menu.querySelectorAll(':scope > li')].map(li => {
      const sub = li.querySelector('ul');
      const top = li.querySelector(':scope > a[href], :scope > div > a[href]');
      if (top && isButton(top)) return '';
      if (!sub) return top && top.textContent.trim() ? `<li class="lib-nav__item">${link(top)}</li>` : '';
      const kids = [...sub.querySelectorAll('a[href]')].filter(a => a.textContent.trim());
      if (top && top.getAttribute('href') && top.getAttribute('href') !== '#') kids.unshift(top);
      const id = nid('lib-mega');
      return `<li class="lib-nav__item lib-nav__item--rel"><button class="lib-nav__trigger" type="button" aria-expanded="false" aria-controls="${id}">${esc(label(li) || 'More')}</button>
        <div class="lib-mega lib-mega--small" id="${id}"><ul>${kids.map(a => `<li>${as(a, 'lib-mega__link')}</li>`).join('')}</ul></div></li>`;
    }).filter(Boolean);
  } else {
    const seen = new Set();
    items = rest.filter(a => !isButton(a)).filter(a => { const k = a.getAttribute('href') + '|' + a.textContent.trim(); if (seen.has(k) || !a.textContent.trim()) return false; seen.add(k); return true; })
      .slice(0, 9).map(a => `<li class="lib-nav__item">${link(a)}</li>`);
  }
  const end = buttons.slice(0, 2).map((a, i, all) => as(a, `lib-btn ${i === all.length - 1 ? 'lib-btn--primary' : 'lib-btn--ghost'} lib-btn--sm`)).join('');
  return { brand, items, end, announce: '', mods: [], keep: keptIds(root, [brandA, ...rest]) };
}

function buildNav(data, v, root) {
  const mods = [...new Set(v.add ? data.mods : v.mods)].map(m => ` lib-nav--${m}`).join('');
  if (data.announce && v.id !== 'simple' && !v.announce) v = { ...v, announce: true };
  let end = data.end;
  if (v.cta && !/lib-btn--primary/.test(end)) end += '<a class="lib-btn lib-btn--primary lib-btn--sm" href="/contact">Get in touch</a>';
  const announce = v.announce
    ? `<div class="lib-announce" role="region" aria-label="Announcement">${data.announce && !/lib-announce__close/.test(data.announce) ? data.announce : (data.announce || '<p>Something new: say it in one line. <a href="/blog">Read more</a></p>')}${/lib-announce__close/.test(data.announce) ? '' : '<button class="lib-announce__close" type="button" aria-label="Close the announcement">✕</button>'}</div>\n  `
    : '';
  const html = `<header class="lib-nav${mods}" data-lib="nav" data-lib-nav data-lib-design="${v.id}">
  ${announce}<div class="lib-wrap lib-nav__bar">
    ${data.brand || '<a class="lib-nav__brand" href="/"><span>Brand</span></a>'}
    <button class="lib-nav__burger" type="button" aria-expanded="false" aria-label="Menu"><span></span></button>
    <nav class="lib-nav__nav" aria-label="Main"><ul class="lib-nav__menu">
      ${data.items.join('\n      ')}
    </ul></nav>
    ${end ? `<div class="lib-nav__end">${end}</div>` : ''}
  </div>${data.keep ? `\n  <div class="lib-keep" hidden aria-hidden="true">${data.keep}</div>` : ''}
</header>`;
  const out = parse(html);
  if (root) keepAttrs(root, out, ['id', 'data-cms-style', 'data-part']);
  return out.outerHTML;
}

// ---------------------------------------------------------------- heroes
function readHero(root) {
  const q = s => root.querySelector(s);
  const h1 = q('h1') || q('h2');
  const eyebrow = q('.lib-eyebrow, .lib-tag, [class*="eyebrow"], [class*="kicker"], [class*="overline"]');
  const ledeEl = q('.lib-lede') || [...root.querySelectorAll('p')].find(p => p.textContent.trim().length > 30 && !p.closest('form') && p !== eyebrow);
  let actions = '';
  const libActions = q('.lib-actions');
  if (libActions) actions = libActions.innerHTML;
  else {
    const btns = [...root.querySelectorAll('a[href]')].filter(a => isButton(a) || a.closest('[class*="cta"], [class*="actions"], [class*="buttons"]')).slice(0, 2);
    actions = btns.map((a, i) => { const c = document.createElement('a'); for (const at of a.attributes) if (!/^(class|style)$/.test(at.name)) c.setAttribute(at.name, at.value); c.className = `lib-btn ${i ? 'lib-btn--outline' : 'lib-btn--primary'}`; c.innerHTML = a.innerHTML; return c.outerHTML; }).join('');
  }
  const pic = [...root.querySelectorAll('img')].find(i => !i.closest('.lib-logos, .lib-person, .lib-nav')) || null;
  const extra = [...root.querySelectorAll('.lib-logos, .lib-stats, .lib-form')].map(x => x.outerHTML).join('');
  return {
    eyebrow: eyebrow && eyebrow !== h1 ? eyebrow.innerHTML : '',
    title: h1 ? h1.innerHTML : 'A headline that says what you do',
    lede: ledeEl ? ledeEl.innerHTML : '',
    actions,
    img: pic ? { src: pic.getAttribute('src'), alt: pic.getAttribute('alt') || '', srcset: pic.getAttribute('srcset') || '' } : null,
    extra,
    keep: root.matches('[data-lib]') ? ((root.querySelector(':scope > .lib-keep') || {}).innerHTML || '') : keptIds(root, [h1, eyebrow, ledeEl, ...root.querySelectorAll('a[href], img')]),
  };
}

function placeholder() {
  return IMG(1200, 900);
}

function buildHero(d, v, root) {
  const imgTag = (cls = '') => {
    const i = d.img || { src: placeholder(), alt: '', srcset: '' };
    return `<img${cls ? ` class="${cls}"` : ''} src="${esc(i.src)}"${i.srcset ? ` srcset="${esc(i.srcset)}"` : ''} alt="${esc(i.alt)}" loading="eager" fetchpriority="high" decoding="async">`;
  };
  const text = (center = true) => `<div${center ? ' class="lib-center"' : ''}>${d.eyebrow ? `<span class="lib-eyebrow">${d.eyebrow}</span>` : ''}<h1 class="lib-h1">${d.title}</h1>${d.lede ? `<p class="lib-lede">${d.lede}</p>` : ''}${d.actions ? `<div class="lib-actions">${d.actions}</div>` : ''}${d.extra}</div>`;
  const sec = (cls, inner, attrs = '') => `<section class="lib-section lib-hero${cls}" data-lib="hero" data-lib-design="${v.id}"${attrs}>\n  ${inner}${d.keep ? `\n  <div class="lib-keep" hidden aria-hidden="true">${d.keep}</div>` : ''}\n</section>`;
  const wrap = inner => `<div class="lib-wrap">${inner}</div>`;
  const grid = rev => wrap(`<div class="lib-grid lib-grid--2 lib-grid--center lib-grid--wide-gap${rev ? ' lib-grid--reverse' : ''}">${text(false)}<div class="lib-media">${imgTag()}</div></div>`);
  const html = {
    centred: () => sec('', wrap(text())),
    right: () => sec('', grid(false)),
    left: () => sec('', grid(true)),
    image: () => sec(' lib-hero--image', `<div class="lib-hero__bg">${imgTag()}</div>${wrap(text())}`),
    split: () => sec(' lib-hero--split', wrap(`<div class="lib-grid lib-grid--2">${text(false)}<div class="lib-media">${imgTag()}</div></div>`)),
    gradient: () => sec('', wrap(text()), ' data-lib-bg="mesh"'),
    dark: () => sec('', wrap(text()), ' data-lib-tone="dark"'),
    card: () => sec(' lib-hero--image lib-hero--card', `<div class="lib-hero__bg">${imgTag()}</div>${wrap(text())}`),
    minimal: () => sec(' lib-hero--minimal', wrap(text(false))),
  }[v.id]();
  const out = parse(html);
  if (root) keepAttrs(root, out, ['id', 'data-cms-style']);
  return out.outerHTML;
}

// html: the outer HTML of the block as saved. Returns the new block's HTML.
export function switchDesign(html, kind, id) {
  const root = parse(html);
  if (!root) throw new Error('Nothing to change');
  const v = VARIANTS[kind].find(x => x.id === id);
  if (!v) throw new Error('Unknown design');
  return kind === 'nav' ? buildNav(readNav(root), v, root) : buildHero(readHero(root), v, root);
}

export { NAV_MODS };
