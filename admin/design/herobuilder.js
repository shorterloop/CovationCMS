// The hero builder (/admin/blocks/hero?id=…, and a dialog in the page editor). People make the first section of a
// page without code: a layout (centred, split with the picture on the left or right, a picture or video behind the
// words, with a sign-up form, with customer logos), the eyebrow, title, line of text, up to two buttons, a picture
// or a video, the overlay's colour and strength, the height and the alignment, with a live preview on a desktop and
// on a phone. Heroes are kept as plans (library/heroes) so they can be edited again later.
import { api, where, setParams, esc, h, toast, fail, modal, confirmBox, copyText } from '../common.js';
import { pickMedia } from '../media.js';
import { img, IMG, logoRow } from './lib/kit.js';
import { vplayer, videoSource } from './lib/media.js';
import { libContext, libDoc, DEVICES, fitFrame } from './preview.js';
import { addToPage, saveToBlocks } from './place.js';
import { linkTargets } from './megamenu.js';

const svg = d => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const MON = svg('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>');
const PHONE = svg('<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>');
const BACK = svg('<path d="m15 18-6-6 6-6"/>');
const safeHref = v => { const s = String(v || '').trim(); return !s ? '#' : /^(javascript|data|vbscript):/i.test(s.replace(/\s+/g, '')) ? '#' : s; };
const safeSrc = v => { const s = String(v || '').trim(); return /^(https?:\/\/|\/(?!\/))[^\s"'<>]+$/i.test(s) ? s : ''; };

export const LAYOUTS = [
  ['centred', 'Centred', 'Words in the middle, nothing else'],
  ['split-right', 'Picture on the right', 'Words left, picture or video right'],
  ['split-left', 'Picture on the left', 'Picture or video left, words right'],
  ['background', 'Behind the words', 'A picture or video fills the hero, with an overlay'],
  ['form', 'With a sign-up form', 'An email field and a button under the words'],
  ['logos', 'With customer logos', 'A row of logos under the words'],
];
export const OVERLAYS = [['dark', 'Dark'], ['gradient', 'Brand to dark'], ['brand', 'Brand tint'], ['solid', 'Light wash'], ['none', 'None']];
// the least strength each overlay needs to keep its words readable (library.css holds the same floors)
export const FLOOR = { dark: 40, gradient: 62, brand: 68, solid: 72, none: 0 };
export const HEIGHTS = [['auto', 'Fits the words', ''], ['medium', 'Medium', 'min(60vh, 560px)'], ['tall', 'Tall', 'min(84vh, 760px)'], ['full', 'Full screen', '100svh']];

export function blankHero() {
  return {
    id: '', name: 'My hero', layout: 'split-right', media: 'picture',
    eyebrow: 'New for 2026', title: 'Say what you do, plainly', lede: 'One or two sentences on who it is for and the result they get.',
    buttons: [{ label: 'Get started', href: '/signup' }, { label: 'Learn more', href: '/about' }],
    picture: '', pictureAlt: '', video: '', poster: '',
    overlay: 'dark', strength: 55, height: 'auto', align: 'left', tone: '',
    form: { placeholder: 'you@company.com', button: 'Get early access', note: 'No spam. Unsubscribe in one click.' },
  };
}
const fill = p => {
  const b = blankHero();
  const out = { ...b, ...p, form: { ...b.form, ...(p.form || {}) } };
  out.buttons = (Array.isArray(p.buttons) ? p.buttons : b.buttons).slice(0, 2).map(x => ({ label: String(x.label || ''), href: String(x.href || '') }));
  if (!LAYOUTS.some(l => l[0] === out.layout)) out.layout = 'centred';
  if (!OVERLAYS.some(o => o[0] === out.overlay)) out.overlay = 'dark';
  out.strength = Math.max(0, Math.min(90, Number(out.strength) || 0));
  return out;
};

// ---------------------------------------------------------------- the HTML a plan makes
const heightOf = p => (HEIGHTS.find(x => x[0] === p.height) || HEIGHTS[0])[2];
export function heroHtml(plan) {
  const p = fill(plan);
  const center = p.align === 'center';
  const actions = p.buttons.filter(b => b.label.trim()).map((b, i) => `<a class="lib-btn lib-btn--${i ? 'outline' : 'primary'} lib-btn--lg" href="${esc(safeHref(b.href))}">${esc(b.label)}</a>`).join('');
  const formHtml = p.layout === 'form' ? `<form class="lib-form" method="post" data-form="newsletter"><label class="lib-sr" for="lib-hb-email">Email address</label><input class="lib-input" id="lib-hb-email" type="email" name="email" placeholder="${esc(p.form.placeholder)}" autocomplete="email" required><button class="lib-btn lib-btn--primary" type="submit">${esc(p.form.button || 'Subscribe')}</button></form>${p.form.note ? `<p class="lib-small lib-note">${esc(p.form.note)}</p>` : ''}` : '';
  const text = (H = 'h1') => `<div class="lib-hb__text${center ? ' lib-center' : ''}">${p.eyebrow ? `<span class="lib-eyebrow">${esc(p.eyebrow)}</span>` : ''}<${H} class="lib-h1">${esc(p.title)}</${H}>${p.lede ? `<p class="lib-lede">${esc(p.lede)}</p>` : ''}${formHtml}${actions && p.layout !== 'form' ? `<div class="lib-actions">${actions}</div>` : ''}${p.layout === 'logos' ? `<p class="lib-small lib-note--wide">Used every day at</p>${logoRow()}` : ''}</div>`;
  const pic = () => {
    const src = safeSrc(p.picture);
    return src ? `<img src="${esc(src)}" alt="${esc(p.pictureAlt)}" loading="eager" decoding="async">` : img(1200, 900);
  };
  const height = heightOf(p);
  const attrs = `data-lib="hero" data-lib-hero="${esc(p.id || 'new')}"`;
  if (p.layout === 'background') {
    const media = p.media === 'video'
      ? `<video muted loop playsinline preload="none" poster="${esc(safeSrc(p.poster) || IMG(1600, 900, false))}" data-lib-autoplay${safeSrc(p.video) ? ` src="${esc(safeSrc(p.video))}"` : ''}></video>`
      : (safeSrc(p.picture) ? pic() : `<img src="${IMG(1600, 1000, false)}" alt="" loading="eager" decoding="async">`);
    const style = [`--lib-ov:${p.strength}%`, height ? `--lib-vh:${height}` : '--lib-vh:min(78vh, 680px)'].join(';');
    return `<section class="lib-section lib-hero lib-hero--built lib-vbg lib-vbg--${center ? 'center' : 'left'}" ${attrs} data-lib-overlay="${esc(p.overlay)}" style="${style}"${p.media === 'video' ? ' data-lib-js' : ''}>
  <div class="lib-vbg__media">${media}</div>
  <div class="lib-wrap lib-vbg__body">
${text().replace('lib-hb__text', 'lib-hb__text lib-vbg__text')}
  </div>${p.media === 'video' ? `
  <button class="lib-vbg__toggle" type="button" data-lib-vtoggle aria-label="Pause the background video" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5h3v14H8zM13 5h3v14h-3z" fill="currentColor"/></svg></button>` : ''}
</section>`;
  }
  const split = p.layout === 'split-right' || p.layout === 'split-left';
  const mediaBox = split ? (p.media === 'video'
    ? vplayer({ url: safeSrc(p.video), title: p.title || 'the video', poster: safeSrc(p.poster) })
    : `<div class="lib-media lib-ratio" style="--ratio:4/3">${pic()}</div>`) : '';
  const inner = split
    ? `<div class="lib-grid lib-grid--2 lib-grid--center lib-grid--wide-gap${p.layout === 'split-left' ? ' lib-grid--reverse' : ''}">${text()}${mediaBox}</div>`
    : text();
  const cls = `lib-section lib-hero lib-hero--built${height ? ' lib-hero--h' : ''}`;
  return `<section class="${cls}" ${attrs}${p.tone ? ` data-lib-tone="${esc(p.tone)}"` : ''}${height ? ` style="--lib-vh:${height}"` : ''}${p.media === 'video' && split ? ' data-lib-js' : ''}>
  <div class="lib-wrap">
${inner}
  </div>
</section>`;
}

// A plan read back from a hero on a page, so "Edit hero" works on any library hero, built here or not.
export function heroFromHtml(html) {
  const d = new DOMParser().parseFromString(`<body>${html}</body>`, 'text/html');
  const root = d.querySelector('[data-lib="hero"]') || d.body.firstElementChild;
  const p = blankHero();
  if (!root) return p;
  const q = s => root.querySelector(s);
  const txt = el => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  p.id = root.getAttribute('data-lib-hero') && root.getAttribute('data-lib-hero') !== 'new' ? root.getAttribute('data-lib-hero') : '';
  p.eyebrow = txt(q('.lib-eyebrow'));
  p.title = txt(q('h1, .lib-h1, h2')) || p.title;
  p.lede = txt(q('.lib-lede'));
  const btns = [...root.querySelectorAll('.lib-actions a, .lib-actions .lib-btn')].slice(0, 2);
  p.buttons = btns.map(a => ({ label: txt(a), href: a.getAttribute('href') || '' }));
  const vbg = root.matches('.lib-vbg') || !!q('.lib-vbg__media, .lib-hero__bg');
  const video = q('video');
  const picEl = q('.lib-vbg__media img, .lib-hero__bg img, .lib-media img, .lib-vplayer > img, img');
  const srcOf = el => { const s = el && el.getAttribute('src') || ''; return s.startsWith('data:') ? '' : s; };
  p.picture = srcOf(picEl);
  p.pictureAlt = picEl ? picEl.getAttribute('alt') || '' : '';
  const player = q('[data-lib-video]');
  if (video) { p.media = 'video'; p.video = video.getAttribute('src') || (video.querySelector('source') || { getAttribute: () => '' }).getAttribute('src') || ''; p.poster = srcOf({ getAttribute: () => video.getAttribute('poster') }); }
  else if (player) { p.media = 'video'; p.video = player.getAttribute('data-lib-video') || ''; p.poster = srcOf(player.querySelector('img')); p.picture = ''; }
  else p.media = 'picture';
  if (vbg) p.layout = 'background';
  else if (q('form')) p.layout = 'form';
  else if (q('.lib-logos')) p.layout = 'logos';
  else if (q('.lib-grid--2, .lib-grid')) p.layout = q('.lib-grid--reverse') ? 'split-left' : 'split-right';
  else p.layout = 'centred';
  if (p.layout === 'form') {
    const inp = q('form input[type="email"], form input');
    const sb = q('form button');
    p.form = { placeholder: inp ? inp.getAttribute('placeholder') || '' : '', button: txt(sb), note: txt(q('form + .lib-note, .lib-note')) };
  }
  p.overlay = root.getAttribute('data-lib-overlay') || 'dark';
  const st = root.getAttribute('style') || '';
  const ov = st.match(/--lib-ov:\s*(\d+)%/); if (ov) p.strength = Number(ov[1]);
  const vh = st.match(/--lib-vh:\s*([^;]+)/);
  p.height = vh ? ((HEIGHTS.find(x => x[2] && x[2] === vh[1].trim()) || [vbg ? 'tall' : 'auto'])[0]) : 'auto';
  p.align = q('.lib-center') || root.matches('.lib-vbg--center') ? 'center' : 'left';
  p.tone = root.getAttribute('data-lib-tone') || '';
  return p;
}

// ---------------------------------------------------------------- the builder
export function mountHeroBuilder(box, { hero = blankHero(), onChange = () => {} } = {}) {
  let p = fill(JSON.parse(JSON.stringify(hero)));
  let device = 'desktop';
  box.innerHTML = '';
  const listId = 'hb-links-' + Math.random().toString(36).slice(2, 7);
  const root = h(`<div class="mm hb">
    <div class="mm-form" aria-label="Hero settings"></div>
    <div class="mm-preview">
      <div class="mm-preview__bar"><strong>Preview</strong>
        <div class="lt-seg" role="group" aria-label="Preview on">
          <button type="button" data-dev="desktop">${MON}<span>Desktop</span></button><button type="button" data-dev="phone">${PHONE}<span>Phone</span></button>
        </div>
      </div>
      <div class="mm-preview__stage"><div class="mm-preview__device"><iframe title="Hero preview" sandbox="allow-same-origin allow-scripts"></iframe></div></div>
    </div>
    <datalist id="${listId}"></datalist>
  </div>`);
  box.append(root);
  const form = root.querySelector('.mm-form'), frame = root.querySelector('iframe'), devBox = root.querySelector('.mm-preview__device');
  let ctx = null;
  libContext(api).then(c => { ctx = c; preview(); }).catch(() => { ctx = { kit: null, head: '<link rel="stylesheet" href="/admin/design/library.css">' }; preview(); });
  linkTargets().then(t => { root.querySelector('datalist').innerHTML = t.map(x => `<option value="${esc(x.url)}">${esc(x.kind)}: ${esc(x.title)}</option>`).join(''); }).catch(() => {});

  let timer = 0;
  const preview = () => {
    if (!ctx) return;
    devBox.style.width = device === 'phone' ? DEVICES.phone + 'px' : '100%';
    devBox.classList.toggle('is-narrow', device === 'phone');
    const w = device === 'phone' ? null : Math.max(1200, devBox.clientWidth);
    fitFrame(devBox, frame, w);
    root.querySelectorAll('[data-dev]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.dev === device)));
    frame.srcdoc = libDoc(heroHtml(p), ctx, { block: { size: 'section', cat: 'heroes' }, mode: 'live', device });
  };
  frame.addEventListener('load', () => {
    const doc = frame.contentDocument;
    if (!doc) return;
    doc.addEventListener('click', e => { if (e.target.closest('a[href]') && !e.target.closest('.lib-vplayer')) e.preventDefault(); });
    doc.addEventListener('submit', e => e.preventDefault(), true);
  });
  root.querySelector('.lt-seg').addEventListener('click', e => { const b = e.target.closest('[data-dev]'); if (b) { device = b.dataset.dev; preview(); } });
  const changed = (redraw = false) => { onChange(p); clearTimeout(timer); timer = setTimeout(preview, 200); if (redraw) draw(); };

  // ---- form pieces
  const group = (title, hint = '') => { const g = h(`<section class="mm-group"><h3>${esc(title)}</h3>${hint ? `<p class="hint">${esc(hint)}</p>` : ''}</section>`); form.append(g); return g; };
  const field = (label, value, onInput, { type = 'text', placeholder = '', list = false, area = false, max = 200 } = {}) => {
    const id = 'hb-' + Math.random().toString(36).slice(2, 8);
    const f = h(`<div class="mm-field"><label class="mm-label" for="${id}">${esc(label)}</label>${area ? `<textarea class="input" id="${id}" rows="2" maxlength="${max}"></textarea>` : `<input class="input" id="${id}" type="${type}" maxlength="${max}"${list ? ` list="${listId}"` : ''}>`}</div>`);
    const i = f.querySelector('input, textarea');
    i.value = value || ''; i.placeholder = placeholder;
    i.oninput = () => onInput(i.value);
    return f;
  };
  const choice = (label, value, options, onPick) => {
    const id = 'hb-' + Math.random().toString(36).slice(2, 8);
    const f = h(`<div class="mm-field"><label class="mm-label" for="${id}">${esc(label)}</label><select class="input" id="${id}">${options.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join('')}</select></div>`);
    const s = f.querySelector('select'); s.value = value; s.onchange = () => onPick(s.value);
    return f;
  };
  const seg = (label, value, options, onPick) => {
    const f = h(`<div class="mm-field"><span class="mm-label">${esc(label)}</span><div class="lt-seg hb-seg" role="group" aria-label="${esc(label)}">${options.map(([v, l]) => `<button type="button" data-v="${esc(v)}" aria-pressed="${v === value}">${esc(l)}</button>`).join('')}</div></div>`);
    f.querySelector('.lt-seg').onclick = e => { const b = e.target.closest('[data-v]'); if (b) onPick(b.dataset.v); };
    return f;
  };
  const mediaField = (label, value, kind, onPick) => {
    const f = h(`<div class="mm-field"><span class="mm-label">${esc(label)}</span><div class="mm-pic"><input class="input grow" type="url" placeholder="${kind === 'video' ? 'A video file, or a YouTube or Vimeo link' : 'Leave empty for a placeholder in your colours'}"><button type="button" class="btn btn-sm">Choose</button>${value ? '<button type="button" class="btn btn-sm btn-ghost" data-clear>Remove</button>' : ''}</div></div>`);
    const i = f.querySelector('input'); i.value = value || '';
    i.onchange = () => onPick(i.value.trim());
    f.querySelector('.btn').onclick = async () => { const m = await pickMedia({ kind, title: label }); if (m) onPick(m.url); };
    const c = f.querySelector('[data-clear]'); if (c) c.onclick = () => onPick('');
    return f;
  };

  function draw() {
    form.innerHTML = '';
    const lay = group('Layout');
    const grid = h(`<div class="hb-layouts" role="radiogroup" aria-label="Layout">${LAYOUTS.map(([v, l, d]) => `<button type="button" role="radio" class="hb-layout hb-layout--${v}" data-v="${v}" aria-checked="${p.layout === v}"><span class="hb-layout__pic" aria-hidden="true"><i></i><b></b></span><strong>${esc(l)}</strong><small>${esc(d)}</small></button>`).join('')}</div>`);
    grid.onclick = e => { const b = e.target.closest('[data-v]'); if (!b) return; p.layout = b.dataset.v; p.align = ['centred', 'logos', 'background'].includes(p.layout) ? 'center' : 'left'; changed(true); };
    grid.onkeydown = e => {
      const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (!d) return;
      e.preventDefault(); const i = LAYOUTS.findIndex(l => l[0] === p.layout); p.layout = LAYOUTS[(i + d + LAYOUTS.length) % LAYOUTS.length][0]; p.align = ['centred', 'logos', 'background'].includes(p.layout) ? 'center' : 'left'; changed(true);
      setTimeout(() => form.querySelector('.hb-layout[aria-checked="true"]').focus(), 0);
    };
    grid.querySelectorAll('.hb-layout').forEach(b => { b.tabIndex = b.getAttribute('aria-checked') === 'true' ? 0 : -1; });
    lay.append(grid);

    const words = group('Words');
    words.append(field('Eyebrow (small line above the title)', p.eyebrow, v => { p.eyebrow = v; changed(); }, { placeholder: 'New for 2026', max: 80 }),
      field('Title', p.title, v => { p.title = v; changed(); }, { max: 160 }),
      field('Line of text under the title', p.lede, v => { p.lede = v; changed(); }, { area: true, max: 400 }));

    if (p.layout === 'form') {
      const fg = group('Sign-up form', 'Connect it to a form in Forms to receive the emails.');
      fg.append(h('<div class="mm-pair"></div>'));
      fg.lastChild.append(field('Field hint', p.form.placeholder, v => { p.form.placeholder = v; changed(); }, { max: 80 }), field('Button words', p.form.button, v => { p.form.button = v; changed(); }, { max: 40 }));
      fg.append(field('Line under the form', p.form.note, v => { p.form.note = v; changed(); }, { max: 160 }));
    } else {
      const bg = group('Buttons', 'Up to two. The first is the main one. Leave the words empty to hide a button.');
      for (let i = 0; i < 2; i++) {
        const b = p.buttons[i] || (p.buttons[i] = { label: '', href: '' });
        const row = h('<div class="mm-pair"></div>');
        row.append(field(i ? 'Second button' : 'Main button', b.label, v => { b.label = v; changed(); }, { max: 40 }), field('Goes to', b.href, v => { b.href = v; changed(); }, { list: true, placeholder: '/contact' }));
        bg.append(row);
      }
    }

    if (['split-right', 'split-left', 'background'].includes(p.layout)) {
      const mg = group(p.layout === 'background' ? 'Behind the words' : 'Picture or video');
      mg.append(seg('Show', p.media, [['picture', 'A picture'], ['video', 'A video']], v => { p.media = v; changed(true); }));
      if (p.media === 'picture') {
        mg.append(mediaField('Picture', p.picture, 'image', v => { p.picture = v; changed(true); }));
        if (p.picture) mg.append(field('What the picture shows (for people who cannot see it)', p.pictureAlt, v => { p.pictureAlt = v; changed(); }, { max: 200 }));
      } else {
        mg.append(mediaField(p.layout === 'background' ? 'Video file (mp4 or webm, short and light)' : 'Video', p.video, 'video', v => { p.video = v; changed(true); }));
        if (p.layout === 'background' && p.video && videoSource(p.video)) mg.append(h('<p class="hint hb-warn">YouTube and Vimeo cannot play behind words. Use a video file here, or choose Picture on the right for a YouTube video.</p>'));
        if (p.layout !== 'background' && videoSource(p.video)) mg.append(h(`<p class="hint">Plays from ${esc(videoSource(p.video))} only when the reader presses play; nothing loads from ${esc(videoSource(p.video))} before that.</p>`));
        mg.append(mediaField('Picture shown before it plays', p.poster, 'image', v => { p.poster = v; changed(true); }));
        if (p.layout === 'background') mg.append(h('<p class="hint">It plays muted and on a loop, with a pause button. People who ask their device for less motion see the picture instead.</p>'));
      }
    }

    const look = group('Look');
    if (p.layout === 'background') {
      look.append(choice('Overlay colour', p.overlay, OVERLAYS, v => { p.overlay = v; if (p.strength < FLOOR[v]) p.strength = FLOOR[v]; changed(true); }));
      const floor = FLOOR[p.overlay] || 0;
      const r = h(`<div class="mm-field"><label class="mm-label" for="hb-strength">Overlay strength <output>${p.strength}%</output></label><input id="hb-strength" type="range" min="0" max="90" step="1"><p class="hint">${p.overlay === 'none' ? 'No overlay: make sure the picture is dark or plain where the words are.' : `Below ${floor}% the words would get hard to read, so the overlay never goes lighter than that.`}</p></div>`);
      const ri = r.querySelector('input'); ri.value = p.strength;
      ri.oninput = () => { p.strength = Number(ri.value); r.querySelector('output').textContent = `${Math.max(p.strength, floor)}%`; changed(); };
      look.append(r);
    } else {
      look.append(choice('Background', p.tone, [['', 'Page colour'], ['tint', 'Soft tint of your brand colour'], ['dark', 'Dark'], ['brand', 'Brand colour']], v => { p.tone = v; changed(); }));
    }
    look.append(choice('Height', p.height, HEIGHTS.map(x => [x[0], x[1]]), v => { p.height = v; changed(); }));
    look.append(seg('Words', p.align, [['left', 'Left'], ['center', 'Centred']], v => { p.align = v; changed(true); }));
  }
  draw();
  preview();
  return { get: () => p, html: () => heroHtml(p), set: next => { p = fill(next); draw(); preview(); } };
}

// ---------------------------------------------------------------- /admin/blocks/hero
export async function heroPage(body, { can = () => true } = {}) {
  const params = where().params;
  body.innerHTML = '<div class="lt-loading" role="status"><span class="lt-spin"></span> Loading…</div>';
  let saved = (await api('library/heroes').catch(() => ({ heroes: [] }))).heroes || [];
  let hero = null;
  const id = params.get('id');
  if (id) hero = saved.find(x => x.id === id)?.hero || null;
  if (!hero && params.get('from') === 'library') {
    try { const raw = sessionStorage.getItem('cms-hero-import'); if (raw) hero = heroFromHtml(raw); } catch (e) { /* storage blocked */ }
    if (hero) { hero.id = ''; hero.name = 'My hero'; }
  }
  if (!hero) hero = blankHero();
  let dirty = false;
  body.innerHTML = '';
  const page = h(`<div class="mm-page">
    <div class="mm-page__head">
      <a class="mm-back" href="/admin/blocks/library?cat=heroes">${BACK} All components</a>
      <div class="mm-page__title">
        <div><h2>Hero builder</h2><p class="hint">Make the first section of a page: pick a layout, type the words, add a picture or a video and see it on a desktop and a phone.</p></div>
        <div class="mm-page__menus"><label class="mm-label" for="hb-which">Your heroes</label><select class="input" id="hb-which"></select></div>
      </div>
      <div class="mm-name"><label class="mm-label" for="hb-name">Name of this hero</label><input class="input" id="hb-name" maxlength="80"><span class="mm-state" aria-live="polite"></span></div>
    </div>
    <div class="mm-page__builder"></div>
    <div class="mm-page__foot">
      <button type="button" class="btn" data-copy>Copy HTML</button>
      ${can('blocks.manage') ? '<button type="button" class="btn" data-block>Save to my blocks</button>' : ''}
      <span class="row-end"></span>
      ${can('blocks.manage') ? '<button type="button" class="btn" data-save>Save hero</button>' : ''}
      ${can('pages.edit') ? '<button type="button" class="btn btn-primary" data-one>Add to a page</button>' : ''}
    </div>
  </div>`);
  body.append(page);
  const state = page.querySelector('.mm-state'), name = page.querySelector('#hb-name'), which = page.querySelector('#hb-which');
  const fillWhich = () => {
    which.innerHTML = `<option value="">New hero</option>${saved.map(s => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('')}`;
    which.value = hero.id && saved.some(s => s.id === hero.id) ? hero.id : '';
  };
  fillWhich();
  name.value = hero.name || 'My hero';
  let b = null;
  const mark = d => { dirty = d; state.textContent = d ? 'Not saved' : (b && b.get().id) ? 'Saved' : ''; state.classList.toggle('is-dirty', d); };
  b = mountHeroBuilder(page.querySelector('.mm-page__builder'), { hero, onChange: () => mark(true) });
  name.oninput = () => { b.get().name = name.value; mark(true); };
  mark(params.get('from') === 'library');
  addEventListener('beforeunload', e => { if (dirty && page.isConnected) { e.preventDefault(); e.returnValue = ''; } });
  which.onchange = async () => {
    if (dirty && !await confirmBox('Leave this hero?', 'Your changes to it are not saved.', { ok: 'Leave it' })) { which.value = b.get().id || ''; return; }
    const pick = saved.find(s => s.id === which.value);
    hero = pick ? pick.hero : blankHero();
    name.value = hero.name;
    b.set(hero);
    setParams({ id: pick ? pick.id : null, from: null });
    mark(false);
  };
  const save = async () => {
    const cur = b.get();
    cur.name = name.value.trim() || 'My hero';
    const r = await api('library/heroes', { method: 'POST', json: { hero: cur, html: heroHtml(cur) } });
    cur.id = r.id;
    saved = [r, ...saved.filter(s => s.id !== r.id)];
    hero = cur;
    fillWhich();
    setParams({ id: r.id, from: null });
    mark(false);
    return r;
  };
  const sv = page.querySelector('[data-save]');
  if (sv) sv.onclick = () => save().then(() => toast('Hero saved. Open it again here any time.', 'ok')).catch(fail);
  page.querySelector('[data-copy]').onclick = () => copyText(b.html()).then(() => toast('Copied'));
  const blk = page.querySelector('[data-block]');
  if (blk) blk.onclick = () => saveToBlocks(name.value.trim() || 'My hero', 'Heroes', b.html());
  const one = page.querySelector('[data-one]');
  if (one) one.onclick = async () => {
    try { if (can('blocks.manage')) await save(); } catch (err) { return fail(err); }
    addToPage({ name: name.value || 'Hero', cat: 'heroes', size: 'section' }, { html: b.html(), can });
  };
}

// ---------------------------------------------------------------- in a dialog (page editor)
export function heroDialog({ hero = null, html = '', title = 'Hero builder', useLabel = 'Use it on this page', onUse, can = () => true }) {
  const p = hero || (html ? heroFromHtml(html) : blankHero());
  const box = h('<div class="mm-dialog"></div>');
  const nameRow = h('<div class="mm-name"><label class="mm-label" for="hb-dname">Name of this hero</label><input class="input" id="hb-dname" maxlength="80"></div>');
  nameRow.querySelector('input').value = p.name || 'My hero';
  const holder = h('<div></div>');
  box.append(nameRow, holder);
  const b = mountHeroBuilder(holder, { hero: p });
  const save = async () => {
    const cur = b.get();
    cur.name = nameRow.querySelector('input').value.trim() || 'My hero';
    if (!can('blocks.manage')) return cur;
    const r = await api('library/heroes', { method: 'POST', json: { hero: cur, html: heroHtml(cur) } });
    cur.id = r.id;
    return cur;
  };
  const d = modal({ title, body: box, size: 'full', actions: [
    { label: 'Cancel' },
    { label: useLabel, kind: 'primary', onClick: async () => { const cur = await save(); await onUse(heroHtml(cur), cur); } },
  ] });
  d.el.querySelector('.modal').classList.add('mm-modal');
  return d;
}
