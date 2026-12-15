// Picture editor: crop, rotate, straighten, flip, resize, adjust, filters, focal point, description and name.
// Everything happens on a canvas in the browser. "Replace" puts the result in place of the file (pages follow
// when the format changes); "Save as copy" adds a new file. The first edit keeps the file as it was, on the server.
import { api, upload, esc, h, size, toast, fail, modal } from '../common.js';
import { mediaInfo, decode, sizeOf, canvas, scaleTo, toBlob, canEncodeWebp, encodeWebp, makeVariants } from './convert.js';

const enc = encodeURIComponent;
const ASPECTS = [['Free', 0], ['Original', -1], ['1:1', 1], ['4:3', 4 / 3], ['3:2', 3 / 2], ['16:9', 16 / 9], ['9:16', 9 / 16]];
const ADJUST = [
  ['brightness', 'Brightness', -100, 100], ['contrast', 'Contrast', -100, 100], ['saturation', 'Saturation', -100, 100],
  ['warmth', 'Warmth', -100, 100], ['blur', 'Blur', 0, 20], ['vignette', 'Vignette', 0, 100],
];
const ZERO = { brightness: 0, contrast: 0, saturation: 0, warmth: 0, blur: 0, vignette: 0, grayscale: 0, sepia: 0 };
export const PRESETS = [
  ['Original', {}], ['Vivid', { saturation: 30, contrast: 15 }], ['Warm', { warmth: 35, saturation: 10 }], ['Cool', { warmth: -35 }],
  ['Mono', { grayscale: 100, contrast: 10 }], ['Sepia', { sepia: 80 }], ['Vintage', { sepia: 40, contrast: -10, brightness: 6, saturation: -20, vignette: 45 }],
  ['Fade', { contrast: -25, brightness: 10, saturation: -15 }], ['Dramatic', { contrast: 40, saturation: -10, vignette: 35 }],
];

// ---------------------------------------------------------------- the picture pipeline (no DOM; tested on its own)

// Size of the picture after the quarter turns.
export const frameSize = (w, h, st) => (st.rot90 % 2 ? [h, w] : [w, h]);

// Draw src turned, flipped and straightened into a frame of FW × FH (the straightened picture is zoomed to fill it).
export function drawFrame(src, st, scale = 1) {
  const [w, h] = sizeOf(src);
  const [FW, FH] = frameSize(w, h, st).map(v => Math.max(1, Math.round(v * scale)));
  const c = canvas(FW, FH), x = c.getContext('2d');
  const th = st.angle * Math.PI / 180, co = Math.abs(Math.cos(th)), si = Math.abs(Math.sin(th));
  const zoom = Math.max((FW * co + FH * si) / FW, (FW * si + FH * co) / FH);
  x.imageSmoothingQuality = 'high';
  x.translate(FW / 2, FH / 2);
  x.scale(st.flipH ? -1 : 1, st.flipV ? -1 : 1);          // flips act on what is seen, after the turns
  x.rotate(th + st.rot90 * Math.PI / 2);
  x.scale(zoom, zoom);
  x.drawImage(src, -w * scale / 2, -h * scale / 2, w * scale, h * scale);
  return c;
}

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

// Colour changes on a canvas, in place. Blur uses the canvas filter where the browser has it.
export function adjust(c, a) {
  const x = c.getContext('2d');
  if (a.blur > 0) {
    const t = canvas(c.width, c.height), tx = t.getContext('2d');
    if ('filter' in tx) {
      tx.filter = `blur(${a.blur * Math.max(c.width, c.height) / 1000}px)`;
      tx.drawImage(c, 0, 0);
      x.clearRect(0, 0, c.width, c.height);
      x.drawImage(t, 0, 0);
    }
  }
  const plain = !a.brightness && !a.contrast && !a.saturation && !a.warmth && !a.grayscale && !a.sepia && !a.vignette;
  if (plain) return c;
  const img = x.getImageData(0, 0, c.width, c.height), d = img.data;
  const B = a.brightness * 2.55, C = a.contrast * 2.55, f = (259 * (C + 255)) / (255 * (259 - C));
  const S = 1 + a.saturation / 100, W = a.warmth * 0.3, G = a.grayscale / 100, P = a.sepia / 100, V = a.vignette / 100;
  const cx = c.width / 2, cy = c.height / 2, maxd = Math.hypot(cx, cy);
  for (let i = 0, n = d.length; i < n; i += 4) {
    let r = d[i], g = d[i + 1], b = d[i + 2];
    r += B; g += B; b += B;
    r = f * (r - 128) + 128; g = f * (g - 128) + 128; b = f * (b - 128) + 128;
    let l = 0.299 * r + 0.587 * g + 0.114 * b;
    r = l + (r - l) * S; g = l + (g - l) * S; b = l + (b - l) * S;
    r += W; b -= W;
    if (G) { l = 0.299 * r + 0.587 * g + 0.114 * b; r += (l - r) * G; g += (l - g) * G; b += (l - b) * G; }
    if (P) {
      const sr = 0.393 * r + 0.769 * g + 0.189 * b, sg = 0.349 * r + 0.686 * g + 0.168 * b, sb = 0.272 * r + 0.534 * g + 0.131 * b;
      r += (sr - r) * P; g += (sg - g) * P; b += (sb - b) * P;
    }
    if (V) {
      const p = i / 4, px = p % c.width, py = (p - px) / c.width;
      const k = 1 - V * Math.pow(Math.hypot(px - cx, py - cy) / maxd, 2) * 0.9;
      r *= k; g *= k; b *= k;
    }
    d[i] = clamp(r, 0, 255); d[i + 1] = clamp(g, 0, 255); d[i + 2] = clamp(b, 0, 255);
  }
  x.putImageData(img, 0, 0);
  return c;
}

// The finished picture at full size: frame, crop, resize, colours.
export function render(src, st) {
  const frame = drawFrame(src, st);
  const cr = st.crop;
  const cw = Math.max(1, Math.round(cr.w * frame.width)), ch = Math.max(1, Math.round(cr.h * frame.height));
  let out = canvas(cw, ch);
  out.getContext('2d').drawImage(frame, Math.round(cr.x * frame.width), Math.round(cr.y * frame.height), cw, ch, 0, 0, cw, ch);
  if (st.outW && st.outH && (st.outW !== cw || st.outH !== ch)) out = scaleTo(out, st.outW, st.outH);
  return adjust(out, st.adj);
}

export const freshState = () => ({ rot90: 0, angle: 0, flipH: false, flipV: false, crop: { x: 0, y: 0, w: 1, h: 1 }, aspect: 0, adj: { ...ZERO }, outW: 0, outH: 0, lock: true, focal: null });

// Fit a crop box to an aspect ratio (width / height in pixels of a FW × FH frame), as large as possible, centred on the old box.
export function fitAspect(crop, aspect, FW, FH) {
  if (!aspect) return crop;
  const cx = crop.x + crop.w / 2, cy = crop.y + crop.h / 2;
  let w = 1, h = (FW / aspect) / FH;
  if (h > 1) { h = 1; w = (FH * aspect) / FW; }
  const x = clamp(cx - w / 2, 0, 1 - w), y = clamp(cy - h / 2, 0, 1 - h);
  return { x, y, w, h };
}

// ---------------------------------------------------------------- the dialog

export async function editImage(item, { title } = {}) {
  const { settings: s } = await mediaInfo();
  const res = await fetch('/admin/api/media/original?path=' + enc(item.path), { credentials: 'same-origin' });
  if (!res.ok) throw new Error('The picture could not be opened');
  const fromOriginal = res.headers.get('X-Original') === '1';
  const src = await decode(await res.blob());
  const [IW, IH] = sizeOf(src);
  let st = freshState();
  st.focal = item.focal ? { x: item.focal[0], y: item.focal[1] } : null;
  const history = [];
  let result = null, tab = 'crop', focalMode = false;

  const body = h(`<div class="ie">
    <div class="ie__stage"><div class="ie__wrap"><canvas class="ie__canvas" aria-label="Picture"></canvas>
      <div class="ie__shade"></div>
      <div class="ie__crop" tabindex="0" role="group" aria-label="Crop area. Arrow keys move it, Shift and arrow keys change its size.">
        ${['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'].map(d => `<span class="ie__h ie__h--${d}" data-h="${d}"></span>`).join('')}
        <span class="ie__grid"></span></div>
      <span class="ie__focal" hidden aria-hidden="true"></span></div></div>
    <div class="ie__side">
      <div class="tabs ie__tabs" role="tablist">
        <button class="tab on" data-tab="crop" role="tab">Crop</button><button class="tab" data-tab="adjust" role="tab">Adjust</button>
        <button class="tab" data-tab="filters" role="tab">Filters</button><button class="tab" data-tab="details" role="tab">Details</button></div>
      <div class="ie__panel" data-panel="crop">
        <div class="ie__label">Shape</div><div class="ie__chips ie__aspects">${ASPECTS.map(([l, v], i) => `<button class="btn btn-sm${i === 0 ? ' on' : ''}" data-aspect="${i}">${l}</button>`).join('')}</div>
        <div class="ie__label">Rotate and flip</div>
        <div class="ie__chips">
          <button class="btn btn-sm" data-act="left" title="Turn left" aria-label="Turn left"><svg class="ie__ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 9a9 9 0 1 1 2.6 8.4"/><path d="M3 3v6h6"/></svg> 90°</button>
          <button class="btn btn-sm" data-act="right" title="Turn right" aria-label="Turn right"><svg class="ie__ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M21 9a9 9 0 1 0-2.6 8.4"/><path d="M21 3v6h-6"/></svg> 90°</button>
          <button class="btn btn-sm" data-act="flipH">Flip ↔</button><button class="btn btn-sm" data-act="flipV">Flip ↕</button></div>
        <label class="ie__label" for="ie-angle">Straighten <span class="ie__val" data-val="angle">0°</span></label>
        <input id="ie-angle" type="range" min="-45" max="45" step="0.5" value="0" data-range="angle">
        <div class="ie__label">Size in pixels</div>
        <div class="ie__size"><label>Width <input class="input" type="number" min="1" data-out="w"></label><span aria-hidden="true">×</span>
          <label>Height <input class="input" type="number" min="1" data-out="h"></label>
          <label class="check"><input type="checkbox" data-lock checked> Keep shape</label></div>
      </div>
      <div class="ie__panel" data-panel="adjust" hidden>
        ${ADJUST.map(([k, l, a, b]) => `<label class="ie__label" for="ie-${k}">${l} <span class="ie__val" data-val="${k}">0</span></label><input id="ie-${k}" type="range" min="${a}" max="${b}" value="0" data-range="${k}">`).join('')}
      </div>
      <div class="ie__panel" data-panel="filters" hidden><div class="ie__presets"></div></div>
      <div class="ie__panel" data-panel="details" hidden>
        <div class="field"><label for="ie-alt">Description (alt text)</label><textarea id="ie-alt" class="input" rows="3" placeholder="What the picture shows">${esc(item.alt || '')}</textarea></div>
        <div class="field"><label for="ie-name">Name for a copy</label><input id="ie-name" class="input" value="${esc(item.name.replace(/\.[^.]+$/, ''))}-edited"></div>
        <div class="field"><label>Focal point</label><div class="row"><button class="btn btn-sm" data-act="focal">Set the focal point</button><button class="btn btn-sm btn-ghost" data-act="nofocal">Clear</button></div>
          <span class="hint">The part that must stay in view when a page crops the picture. Click it on the picture.</span></div>
      </div>
      <p class="hint ie__info"></p>
    </div></div>`);
  const m = modal({
    title: title || `Edit ${item.name}`, body, size: 'full',
    actions: [
      { label: 'Undo', onClick: () => { undo(); return false; } },
      { label: 'Reset', onClick: () => { push(); st = { ...freshState(), focal: st.focal }; syncControls(); draw(); return false; } },
      { label: 'Save as copy', onClick: () => save('copy') },
      { label: 'Replace', kind: 'primary', onClick: () => save('replace') },
    ],
  });
  m.el.querySelector('.modal').classList.add('ie-modal');
  const cv = body.querySelector('.ie__canvas'), wrap = body.querySelector('.ie__wrap'), cropEl = body.querySelector('.ie__crop');
  const shade = body.querySelector('.ie__shade'), focalEl = body.querySelector('.ie__focal'), info = body.querySelector('.ie__info');

  // preview: a smaller copy of the source, so sliders stay quick
  const PREVIEW = 1100;
  const pscale = Math.min(1, PREVIEW / Math.max(IW, IH));
  const psrc = pscale < 1 ? scaleTo(src, IW * pscale, IH * pscale) : src;

  const push = () => { history.push(JSON.stringify(st)); if (history.length > 50) history.shift(); };
  const undo = () => { if (history.length) { st = JSON.parse(history.pop()); syncControls(); draw(); } };
  const fullFrame = () => frameSize(IW, IH, st);
  const cropPx = () => { const [FW, FH] = fullFrame(); return [Math.max(1, Math.round(st.crop.w * FW)), Math.max(1, Math.round(st.crop.h * FH))]; };
  const outSize = () => (st.outW && st.outH ? [st.outW, st.outH] : cropPx());

  let raf = 0;
  function draw() {
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(() => {
      const f = adjust(drawFrame(psrc, st), st.adj);
      cv.width = f.width; cv.height = f.height;
      cv.getContext('2d').drawImage(f, 0, 0);
      fitCanvas();
      placeCrop();
      const [ow, oh] = outSize();
      info.textContent = `${ow} × ${oh} px${fromOriginal ? ' · edited from the original upload' : ''}`;
      body.querySelector('[data-out=w]').value = ow;
      body.querySelector('[data-out=h]').value = oh;
    });
  }
  // the canvas is drawn at preview size and shown as large as the stage allows, whatever its shape
  function fitCanvas() {
    const W = wrap.clientWidth - 24, H = wrap.clientHeight - 24;     // room for the crop handles
    if (!W || !H || !cv.width) return;
    const k = Math.min(W / cv.width, H / cv.height);
    cv.style.width = Math.floor(cv.width * k) + 'px';
    cv.style.height = Math.floor(cv.height * k) + 'px';
  }
  function placeCrop() {
    const r = cv.getBoundingClientRect(), wr = wrap.getBoundingClientRect();
    const L = r.left - wr.left, T = r.top - wr.top;
    Object.assign(cropEl.style, { left: L + st.crop.x * r.width + 'px', top: T + st.crop.y * r.height + 'px', width: st.crop.w * r.width + 'px', height: st.crop.h * r.height + 'px' });
    Object.assign(shade.style, { left: L + 'px', top: T + 'px', width: r.width + 'px', height: r.height + 'px' });
    shade.style.clipPath = `polygon(0 0, 100% 0, 100% 100%, 0 100%, 0 0, ${st.crop.x * 100}% ${st.crop.y * 100}%, ${st.crop.x * 100}% ${(st.crop.y + st.crop.h) * 100}%, ${(st.crop.x + st.crop.w) * 100}% ${(st.crop.y + st.crop.h) * 100}%, ${(st.crop.x + st.crop.w) * 100}% ${st.crop.y * 100}%, ${st.crop.x * 100}% ${st.crop.y * 100}%)`;
    focalEl.hidden = !st.focal;
    if (st.focal) Object.assign(focalEl.style, { left: L + (st.crop.x + st.focal.x * st.crop.w) * r.width + 'px', top: T + (st.crop.y + st.focal.y * st.crop.h) * r.height + 'px' });
  }
  const ro = new ResizeObserver(() => { fitCanvas(); placeCrop(); });
  ro.observe(wrap);

  function setAspect(i) {
    push();
    const [, v] = ASPECTS[i];
    const [FW, FH] = fullFrame();
    st.aspect = v === -1 ? IW / IH : v;
    st.crop = st.aspect ? fitAspect(st.crop, st.aspect, FW, FH) : st.crop;
    st.outW = st.outH = 0;
    body.querySelectorAll('[data-aspect]').forEach(b => b.classList.toggle('on', +b.dataset.aspect === i));
    draw();
  }
  function syncControls() {
    for (const [k] of ADJUST) { const r = body.querySelector(`[data-range=${k}]`); r.value = st.adj[k]; body.querySelector(`[data-val=${k}]`).textContent = st.adj[k]; }
    body.querySelector('[data-range=angle]').value = st.angle;
    body.querySelector('[data-val=angle]').textContent = st.angle + '°';
    body.querySelector('[data-lock]').checked = st.lock;
  }

  // tabs
  body.querySelector('.ie__tabs').addEventListener('click', e => {
    const b = e.target.closest('[data-tab]');
    if (!b) return;
    tab = b.dataset.tab;
    body.querySelectorAll('[data-tab]').forEach(x => x.classList.toggle('on', x === b));
    body.querySelectorAll('[data-panel]').forEach(p => { p.hidden = p.dataset.panel !== tab; });
  });
  body.querySelectorAll('[data-aspect]').forEach(b => { b.onclick = () => setAspect(+b.dataset.aspect); });
  body.addEventListener('click', e => {
    const b = e.target.closest('[data-act]');
    if (!b) return;
    const act = b.dataset.act;
    if (act === 'focal') { focalMode = !focalMode; b.classList.toggle('on', focalMode); wrap.classList.toggle('ie__wrap--focal', focalMode); return; }
    if (act === 'nofocal') { push(); st.focal = null; draw(); return; }
    push();
    if (act === 'left' || act === 'right') {
      const turn = (act === 'right' ? 1 : -1) * (st.flipH !== st.flipV ? -1 : 1);   // a mirrored picture turns the other way
      st.rot90 = (st.rot90 + turn + 4) % 4;
      const { x, y, w, h: hh } = st.crop;   // turn the crop box with the picture
      st.crop = act === 'right' ? { x: 1 - y - hh, y: x, w: hh, h: w } : { x: y, y: 1 - x - w, w: hh, h: w };
      if (st.aspect) { st.aspect = 1 / st.aspect; }
      st.outW = st.outH = 0;
    }
    if (act === 'flipH') { st.flipH = !st.flipH; st.crop.x = 1 - st.crop.x - st.crop.w; }
    if (act === 'flipV') { st.flipV = !st.flipV; st.crop.y = 1 - st.crop.y - st.crop.h; }
    draw();
  });
  body.querySelectorAll('[data-range]').forEach(r => {
    r.addEventListener('pointerdown', push);
    r.addEventListener('keydown', e => { if (e.key.startsWith('Arrow')) push(); });
    r.addEventListener('input', () => {
      const k = r.dataset.range, v = +r.value;
      if (k === 'angle') { st.angle = v; body.querySelector('[data-val=angle]').textContent = v + '°'; }
      else { st.adj[k] = v; body.querySelector(`[data-val=${k}]`).textContent = v; }
      draw();
    });
  });
  // presets with live thumbnails
  const presets = body.querySelector('.ie__presets');
  const tiny = scaleTo(psrc, 120, Math.round(120 * sizeOf(psrc)[1] / sizeOf(psrc)[0]));
  for (const [name, vals] of PRESETS) {
    const b = h(`<button class="ie__preset" title="${esc(name)}"><canvas></canvas><span>${esc(name)}</span></button>`);
    const t = adjust(scaleTo(tiny, tiny.width, tiny.height), { ...ZERO, ...vals });
    const pc = b.querySelector('canvas'); pc.width = t.width; pc.height = t.height; pc.getContext('2d').drawImage(t, 0, 0);
    b.onclick = () => { push(); st.adj = { ...ZERO, ...vals }; syncControls(); draw(); presets.querySelectorAll('.on').forEach(x => x.classList.remove('on')); b.classList.add('on'); };
    presets.append(b);
  }
  // size inputs
  body.querySelectorAll('[data-out]').forEach(inp => inp.addEventListener('change', () => {
    push();
    const [cw, ch] = cropPx();
    let w = Math.max(1, Math.round(+body.querySelector('[data-out=w]').value || cw)), hh = Math.max(1, Math.round(+body.querySelector('[data-out=h]').value || ch));
    if (st.lock) { if (inp.dataset.out === 'w') hh = Math.round(w * ch / cw); else w = Math.round(hh * cw / ch); }
    st.outW = Math.min(w, 8000); st.outH = Math.min(hh, 8000);
    draw();
  }));
  body.querySelector('[data-lock]').onchange = e => { st.lock = e.target.checked; };

  // dragging the crop box and its handles
  let drag = null;
  cropEl.addEventListener('pointerdown', e => {
    if (focalMode) return;
    e.preventDefault();
    cropEl.setPointerCapture(e.pointerId);
    push();
    drag = { h: e.target.dataset.h || 'move', x: e.clientX, y: e.clientY, start: { ...st.crop }, r: cv.getBoundingClientRect() };
  });
  cropEl.addEventListener('pointermove', e => {
    if (!drag) return;
    const dx = (e.clientX - drag.x) / drag.r.width, dy = (e.clientY - drag.y) / drag.r.height;
    st.crop = resizeCrop(drag.start, drag.h, dx, dy);
    st.outW = st.outH = 0;
    placeCrop();
    const [ow, oh] = outSize(); info.textContent = `${ow} × ${oh} px`;
  });
  const end = () => { if (drag) { drag = null; draw(); } };
  cropEl.addEventListener('pointerup', end);
  cropEl.addEventListener('pointercancel', end);
  cropEl.addEventListener('keydown', e => {
    if (!e.key.startsWith('Arrow')) return;
    e.preventDefault();
    push();
    const step = e.altKey ? 0.002 : 0.01;
    const dx = e.key === 'ArrowLeft' ? -step : e.key === 'ArrowRight' ? step : 0, dy = e.key === 'ArrowUp' ? -step : e.key === 'ArrowDown' ? step : 0;
    st.crop = resizeCrop(st.crop, e.shiftKey ? 'se' : 'move', dx, dy);
    st.outW = st.outH = 0;
    draw();
  });
  function resizeCrop(c, hnd, dx, dy) {
    const MIN = 0.03;
    let { x, y, w, h: hh } = c;
    if (hnd === 'move') return { x: clamp(x + dx, 0, 1 - w), y: clamp(y + dy, 0, 1 - hh), w, h: hh };
    if (hnd.includes('w')) { const nx = clamp(x + dx, 0, x + w - MIN); w += x - nx; x = nx; }
    if (hnd.includes('e')) w = clamp(w + dx, MIN, 1 - x);
    if (hnd.includes('n')) { const ny = clamp(y + dy, 0, y + hh - MIN); hh += y - ny; y = ny; }
    if (hnd.includes('s')) hh = clamp(hh + dy, MIN, 1 - y);
    if (st.aspect) {
      const [FW, FH] = fullFrame();
      const want = (w * FW) / st.aspect / FH;                       // height the shape asks for
      if (hnd === 'n' || hnd === 's') { const ww = (hh * FH * st.aspect) / FW; w = Math.min(ww, 1 - x); hh = (w * FW) / st.aspect / FH; }
      else {
        hh = want;
        if (hnd.includes('n')) y = c.y + c.h - hh;
        if (y < 0 || y + hh > 1) { hh = hnd.includes('n') ? c.y + c.h : 1 - y; y = hnd.includes('n') ? 0 : y; w = (hh * FH * st.aspect) / FW; if (hnd.includes('w')) x = c.x + c.w - w; }
      }
    }
    return { x, y, w, h: hh };
  }
  // focal point
  wrap.addEventListener('click', e => {
    if (!focalMode) return;
    const r = cv.getBoundingClientRect();
    const fx = (e.clientX - r.left) / r.width, fy = (e.clientY - r.top) / r.height;
    push();
    st.focal = { x: clamp((fx - st.crop.x) / st.crop.w, 0, 1), y: clamp((fy - st.crop.y) / st.crop.h, 0, 1) };
    focalMode = false;
    wrap.classList.remove('ie__wrap--focal');
    body.querySelector('[data-act=focal]').classList.remove('on');
    draw();
  });

  async function save(mode) {
    const btns = m.el.querySelectorAll('.modal__foot .btn');
    btns.forEach(b => { b.disabled = true; });
    info.textContent = 'Saving…';
    try {
      let out = render(src, st);
      const big = Math.max(out.width, out.height);
      if (!st.outW && big > s.maxSize) out = scaleTo(out, Math.round(out.width * s.maxSize / big), Math.round(out.height * s.maxSize / big));
      const webp = await canEncodeWebp();
      const blob = webp ? await encodeWebp(out, s.quality, { tryLossless: /\.png$/i.test(item.name) }) : await toBlob(out, 'image/png');
      const ext = webp ? '.webp' : '.png';
      let r;
      if (mode === 'replace') {
        r = await upload('media/replace?path=' + enc(item.path), blob);
      } else {
        const name = (body.querySelector('#ie-name').value.trim() || item.name.replace(/\.[^.]+$/, '') + '-edited') + ext;
        r = await upload(`media/upload?name=${enc(name)}&folder=${enc(item.folder || 'media')}`, blob);
      }
      if (webp && s.widths && s.widths.length) { info.textContent = 'Making smaller sizes…'; await makeVariants(r.path, out, s); }
      const alt = body.querySelector('#ie-alt').value.trim();
      await api('media/meta', { method: 'POST', json: { path: r.path, alt, focal: st.focal ? [st.focal.x, st.focal.y] : null } });
      result = { mode, path: r.path, url: r.url || '/' + r.path, oldPath: item.path, changed: r.changed || [], width: out.width, height: out.height, size: blob.size, alt,
        focal: st.focal ? [st.focal.x, st.focal.y] : null };
      toast(mode === 'replace'
        ? `Saved: ${out.width} × ${out.height}, ${size(blob.size)}${result.changed.length ? `. ${result.changed.length} file${result.changed.length > 1 ? 's' : ''} now point at ${r.path.split('/').pop()}` : ''}`
        : `Saved a copy: ${r.path.split('/').pop()}, ${size(blob.size)}`, 'ok');
      ro.disconnect();
      return true;
    } catch (err) {
      fail(err);
      info.textContent = '';
      return false;
    } finally {
      btns.forEach(b => { b.disabled = false; });
    }
  }

  syncControls();
  draw();
  return new Promise(resolve => {
    const prev = m.onClose;
    m.onClose = () => { ro.disconnect(); if (src.close) src.close(); prev && prev(); resolve(result); };
  });
}
