// Turning pictures into WebP in the browser, before they are uploaded, and making their smaller sizes.
// SVG, GIF, ICO, WebP, AVIF, video, sound and PDF files are never changed.
import { api, upload } from '../common.js';

export const RASTER_IN = /\.(jpe?g|png|bmp|tiff?|heic|heif)$/i;
export const EDITABLE = /\.(jpe?g|png|webp|avif)$/i;
const DEFAULTS = { webp: true, quality: 82, maxSize: 2560, widths: [480, 960, 1600] };
const enc = encodeURIComponent;

let infoP = null;
export function mediaInfo(fresh = false) {
  if (!infoP || fresh) infoP = api('media/info').catch(() => ({ settings: DEFAULTS, serverConvert: '' }));
  return infoP;
}

// A decoded picture (ImageBitmap or <img>), the right way up.
export async function decode(blob) {
  if ('createImageBitmap' in window) {
    try { return await createImageBitmap(blob, { imageOrientation: 'from-image' }); } catch (e) { /* try an <img> */ }
  }
  const url = URL.createObjectURL(blob);
  const img = new Image();
  img.src = url;
  try { await img.decode(); } catch (e) {
    URL.revokeObjectURL(url);
    throw new Error('This browser cannot read this picture. Save it as JPEG or PNG and upload it again.');
  }
  setTimeout(() => URL.revokeObjectURL(url), 120000);
  return img;
}
export const sizeOf = src => [src.naturalWidth || src.width, src.naturalHeight || src.height];

export function canvas(w, h) {
  const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h));
  return c;
}

// Draw src at w × h, halving in steps so big pictures shrink without jagged edges.
export function scaleTo(src, w, h) {
  let [cw, ch] = sizeOf(src), cur = src;
  while (cw / 2 >= w && ch / 2 >= h) {
    const half = canvas(cw / 2, ch / 2);
    const x = half.getContext('2d');
    x.imageSmoothingQuality = 'high';
    x.drawImage(cur, 0, 0, half.width, half.height);
    cur = half; cw = half.width; ch = half.height;
  }
  const out = canvas(w, h);
  const x = out.getContext('2d');
  x.imageSmoothingQuality = 'high';
  x.drawImage(cur, 0, 0, out.width, out.height);
  return out;
}

export const toBlob = (c, type, q) => new Promise((resolve, reject) => c.toBlob(b => (b ? resolve(b) : reject(new Error('The picture could not be saved'))), type, q));

let webpOK;
export async function canEncodeWebp() {
  if (webpOK === undefined) {
    try { webpOK = (await toBlob(canvas(2, 2), 'image/webp', 0.8)).type === 'image/webp'; } catch (e) { webpOK = false; }
  }
  return webpOK;
}

const hasAlpha = c => {
  const x = c.getContext('2d'), step = Math.max(1, Math.floor(Math.sqrt(c.width * c.height / 40000)));
  const d = x.getImageData(0, 0, c.width, c.height).data;
  for (let y = 0; y < c.height; y += step) for (let i = (y * c.width) * 4 + 3, e = i + c.width * 4; i < e; i += 4 * step) if (d[i] < 255) return true;
  return false;
};

// WebP of a canvas. Drawings and screenshots (PNG) also try lossless and keep it when it is not much bigger.
export async function encodeWebp(c, quality, { tryLossless = false } = {}) {
  const lossy = await toBlob(c, 'image/webp', quality / 100);
  if (!tryLossless || c.width * c.height > 4e6) return lossy;
  const lossless = await toBlob(c, 'image/webp', 1);
  return lossless.size <= lossy.size * 1.15 ? lossless : lossy;
}

// What to upload for a file: a WebP when it is a JPEG/PNG/BMP/TIFF/HEIC picture, else the file as it is.
export async function prepare(file, s = DEFAULTS, server = '') {
  if (!s.webp || !RASTER_IN.test(file.name) || !(await canEncodeWebp())) return { blob: file, name: file.name };
  const src = await decode(file);
  let [w, h] = sizeOf(src);
  const k = Math.min(1, s.maxSize / Math.max(w, h));
  w = Math.round(w * k); h = Math.round(h * k);
  const c = scaleTo(src, w, h);
  if (src.close) src.close();
  const png = /\.png$/i.test(file.name) && hasAlpha(c);
  const blob = await encodeWebp(c, s.quality, { tryLossless: /\.png$/i.test(file.name) || png });
  // heavier than the file itself (small drawings): the server's encoder usually does better lossless
  if (blob.size >= file.size && k === 1 && server && /\.(jpe?g|png)$/i.test(file.name)) return { blob: file, name: file.name };
  return { blob, name: file.name.replace(/\.[^.]+$/, '') + '.webp', converted: { from: file.name, before: file.size }, canvas: c, width: w, height: h };
}

// The smaller sizes: one per width in the settings that is clearly smaller than the picture.
export async function makeVariants(path, c, s = DEFAULTS, onStep) {
  const widths = (s.widths || []).filter(w => w < c.width * 0.9);
  const out = [];
  for (const [i, w] of widths.entries()) {
    onStep && onStep(i, widths.length);
    const v = scaleTo(c, w, Math.round(c.height * w / c.width));
    const blob = await encodeWebp(v, s.quality);
    await upload(`media/variant?path=${enc(path)}&w=${w}`, blob);
    out.push(w);
  }
  return out;
}

// Upload one file to the library: convert, upload, keep the original, make the sizes.
// onStage(text, fraction) tells what is happening. Resolves with the library item and before/after sizes.
export async function uploadFile(file, { folder = 'media', onStage } = {}) {
  const { ensureStorageChoice } = await import('./storage.js');
  if (!(await ensureStorageChoice())) throw new Error('Not uploaded: choose where uploaded files go first.');
  const { settings: s, serverConvert } = await mediaInfo();
  const raster = s.webp && RASTER_IN.test(file.name);
  if (raster) onStage && onStage('Converting to WebP…', 0.05);
  const p = await prepare(file, s, serverConvert);
  const qs = new URLSearchParams({ name: p.name, folder });
  if (p.converted) { qs.set('from', p.converted.from); qs.set('before', p.converted.before); }
  const res = await upload('media/upload?' + qs, p.blob, f => onStage && onStage('Uploading…', 0.1 + f * 0.7));
  if (p.converted) {
    onStage && onStage('Keeping the original…', 0.82);
    await upload(`media/original?path=${enc(res.path)}&name=${enc(file.name)}`, file).catch(() => {});
  }
  if (p.canvas && s.widths && s.widths.length) {
    await makeVariants(res.path, p.canvas, s, (i, n) => onStage && onStage(`Making smaller sizes (${i + 1} of ${n})…`, 0.85 + 0.15 * i / n));
  }
  return { item: res, before: file.size, after: (res.converted && res.converted.after) || p.blob.size, converted: p.converted || res.converted, kept: res.kept };
}

// A picture of the site made lighter than limit bytes, in the same place: pages that use it keep working (a new format is
// followed in every page), and the file as it was stays in its history. path: from the site's root. Quality goes down first,
// then the size in pixels; a picture that cannot get light enough is an error and is left alone.
export async function lighten(path, limit = 300 * 1024) {
  const res = await fetch('/admin/preview/' + path.split('/').map(encodeURIComponent).join('/'), { cache: 'no-store' });
  if (!res.ok) throw new Error('The picture could not be read');
  const file = await res.blob(), src = await decode(file);
  const [w, h] = sizeOf(src);
  const webp = await canEncodeWebp();
  let best = null;
  for (const max of [2000, 1600, 1280, 1000, 800]) {
    const k = Math.min(1, max / Math.max(w, h));
    if (k === 1 && best) continue;                       // smaller than this already: tried at full size
    const c = scaleTo(src, w * k, h * k);
    const type = webp ? 'image/webp' : hasAlpha(c) ? 'image/png' : 'image/jpeg';
    for (const q of type === 'image/png' ? [1] : [0.82, 0.74, 0.66]) {
      const blob = await toBlob(c, type, q);
      if (!best || blob.size < best.size) best = blob;
      if (blob.size <= limit * 0.97) { best = blob; break; }
    }
    if (best.size <= limit) break;
  }
  if (src.close) src.close();
  if (!best || best.size > limit || best.size >= file.size) throw new Error('This picture cannot get under 300 KB and still look right. Replace it in Media.');
  const r = await upload(`media/replace?path=${enc(path)}`, best);
  return { before: file.size, after: best.size, path: r.path };
}
