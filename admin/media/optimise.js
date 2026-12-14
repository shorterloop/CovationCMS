// "Optimise pictures": WebP settings, and turning the site's JPEG and PNG files into WebP with every reference following.
// The changes go into the drafts, so they are published like any other change, and each one can be undone.
import { api, upload, esc, h, size, ago, toast, fail, modal, confirmBox } from '../common.js';
import { mediaInfo, decode, sizeOf, scaleTo, canEncodeWebp, encodeWebp, makeVariants } from './convert.js';
import { previewUrl } from '../media.js';

const enc = encodeURIComponent;

export async function optimiseBox({ onChange, autoStart = false } = {}) {
  const body = h(`<div class="opt">
    <section class="opt__block"><h3>When pictures are uploaded</h3>
      <form class="opt__settings">
        <label class="check"><input type="checkbox" name="webp"> Turn JPEG, PNG, BMP, TIFF and HEIC pictures into WebP</label>
        <p class="hint">SVG, GIF (moving pictures), ICO, video and PDF files are always kept exactly as they are. The original is kept on the server for editing.</p>
        <div class="opt__grid">
          <div class="field"><label for="opt-q">Quality <span class="hint" data-qv></span></label><input id="opt-q" type="range" name="quality" min="40" max="100"></div>
          <div class="field"><label for="opt-max">Largest side (px)</label><input id="opt-max" class="input" type="number" name="maxSize" min="320" max="8000"></div>
          <div class="field"><label for="opt-w">Smaller sizes (px wide)</label><input id="opt-w" class="input" name="widths" placeholder="480, 960, 1600"></div>
        </div>
        <p class="hint">Smaller sizes let phones load a picture of their own width (srcset). 82 quality is hard to tell from the original.</p>
        <button class="btn btn-primary btn-sm">Save</button>
      </form></section>
    <section class="opt__block"><h3>JPEG and PNG pictures on the site</h3>
      <p class="hint opt__lede">Loading…</p>
      <div class="opt__actions row"></div>
      <div class="opt__progress" hidden><div class="bar"><span></span></div><span class="hint opt__msg"></span></div>
      <div class="opt__list"></div></section>
    <section class="opt__block"><h3>Recent conversions</h3><div class="opt__history"><p class="hint">Loading…</p></div></section>
  </div>`);
  const m = modal({ title: 'Optimise pictures', body, size: 'wide' });
  m.el.querySelector('.modal').classList.add('opt-modal');
  const form = body.querySelector('.opt__settings');
  const lede = body.querySelector('.opt__lede'), list = body.querySelector('.opt__list'), actions = body.querySelector('.opt__actions');
  const prog = body.querySelector('.opt__progress'), bar = prog.querySelector('.bar span'), msg = prog.querySelector('.opt__msg');
  let busy = false;

  async function loadSettings() {
    const { settings: s } = await mediaInfo(true);
    form.webp.checked = s.webp; form.quality.value = s.quality; form.maxSize.value = s.maxSize; form.widths.value = s.widths.join(', ');
    body.querySelector('[data-qv]').textContent = s.quality;
  }
  form.quality.oninput = () => { body.querySelector('[data-qv]').textContent = form.quality.value; };
  form.onsubmit = async e => {
    e.preventDefault();
    try {
      await api('media/settings', { method: 'POST', json: { webp: form.webp.checked, quality: +form.quality.value, maxSize: +form.maxSize.value,
        widths: form.widths.value.split(/[\s,]+/).filter(Boolean) } });
      await loadSettings();
      toast('Saved', 'ok');
    } catch (err) { fail(err); }
  };

  let files = [], server = '';
  async function loadList() {
    const data = await api('media/convertible');
    files = data.files; server = data.serverConvert;
    const total = files.reduce((a, f) => a + f.size, 0);
    lede.textContent = files.length
      ? `${files.length} picture${files.length > 1 ? 's' : ''}, ${size(total)}. Converting makes a WebP of each, points every page, stylesheet and script at it, and keeps the original so you can undo it.`
      : 'Every picture on the site is already WebP, SVG or GIF.';
    actions.innerHTML = '';
    if (files.length) {
      const b = h('<button class="btn btn-primary">Convert all in this browser</button>');
      b.onclick = () => convertInBrowser(files);
      actions.append(b);
      if (server) {
        const sb = h(`<button class="btn" title="Uses ${esc(server)} on the server">Convert all on the server</button>`);
        sb.onclick = convertOnServer;
        actions.append(sb);
      }
    }
    list.innerHTML = files.length ? '' : '';
    for (const f of files) {
      const row = h(`<div class="opt__row" data-path="${esc(f.path)}"><img src="${esc(previewUrl(f.url))}" alt="" loading="lazy">
        <span class="opt__file"><code>${esc(f.path)}</code><span class="hint">${size(f.size)}${f.width ? ` · ${f.width} × ${f.height}` : ''} · ${f.usedIn.length ? `used in ${f.usedIn.length} file${f.usedIn.length > 1 ? 's' : ''}` : 'not used'}</span></span>
        <span class="opt__state hint"></span><button class="btn btn-sm">Convert</button></div>`);
      row.querySelector('button').onclick = () => convertInBrowser([f]);
      list.append(row);
    }
  }

  async function loadHistory() {
    const log = await api('media/conversions').catch(() => []);
    const box = body.querySelector('.opt__history');
    box.innerHTML = log.length ? '' : '<p class="hint">Nothing converted yet.</p>';
    const open = log.filter(e => !e.undone);
    if (open.length > 1) {
      const all = h(`<button class="btn btn-sm opt__undo-all">Undo all ${open.length}</button>`);
      all.onclick = () => undo(open.map(e => e.id));
      box.append(all);
    }
    for (const e of log.slice(0, 50)) {
      const row = h(`<div class="opt__hrow"><span class="opt__file"><span><code>${esc(e.from)}</code> → <code>${esc(e.to)}</code></span>
        <span class="hint">${size(e.before)} → ${size(e.after)} · ${e.files.length} file${e.files.length === 1 ? '' : 's'} changed · ${ago(e.time)}</span></span>
        ${e.undone ? '<span class="badge">Undone</span>' : '<button class="btn btn-sm">Undo</button>'}</div>`);
      const b = row.querySelector('button');
      if (b) b.onclick = () => undo([e.id]);
      box.append(row);
    }
  }

  async function undo(ids) {
    if (!await confirmBox('Undo the conversion?', `The ${ids.length > 1 ? ids.length + ' JPEG and PNG files go' : 'JPEG or PNG file goes'} back in the drafts and every reference points at ${ids.length > 1 ? 'them' : 'it'} again. The WebP files go to the trash.`, { ok: 'Undo' })) return;
    try {
      const r = await api('media/convert/undo', { method: 'POST', json: { ids } });
      const bad = r.undone.filter(x => x.error);
      toast(bad.length ? `${bad.length} could not be undone: ${bad[0].error}` : 'Undone', bad.length ? 'error' : 'ok');
      await Promise.all([loadList(), loadHistory()]);
      onChange && onChange();
    } catch (err) { fail(err); }
  }

  const setBusy = on => { busy = on; body.querySelectorAll('.opt__actions .btn, .opt__row .btn').forEach(b => { b.disabled = on; }); prog.hidden = !on && prog.hidden; };

  async function convertInBrowser(todo) {
    if (busy) return;
    if (!await canEncodeWebp()) { fail(new Error('This browser cannot make WebP pictures. Use Chrome, Edge or Firefox, or convert on the server.')); return; }
    const { settings: s } = await mediaInfo();
    setBusy(true); prog.hidden = false;
    let saved = 0, done = 0, kept = 0, changed = new Set();
    for (const [i, f] of todo.entries()) {
      const row = list.querySelector(`[data-path="${CSS.escape(f.path)}"]`);
      const state = row && row.querySelector('.opt__state');
      msg.textContent = `Converting ${f.path} (${i + 1} of ${todo.length})`;
      bar.style.width = Math.round(i / todo.length * 100) + '%';
      try {
        if (state) state.textContent = 'Converting…';
        const blob0 = await (await fetch(previewUrl(f.url), { credentials: 'same-origin', cache: 'no-store' })).blob();
        const src = await decode(blob0);
        let [w, hh] = sizeOf(src);
        const k = Math.min(1, s.maxSize / Math.max(w, hh));
        const c = scaleTo(src, Math.round(w * k), Math.round(hh * k));
        const webp = await encodeWebp(c, s.quality, { tryLossless: /\.png$/i.test(f.path) });
        const heavier = webp.size >= f.size && k === 1;
        if (heavier && !server) {                       // WebP would be heavier: keep the file
          kept++;
          if (state) state.textContent = `Kept: WebP would be ${size(webp.size)}`;
          continue;
        }
        // heavier here: the server's encoder (better lossless) tries; it keeps the file when it cannot do better
        const e = heavier ? await api('media/convert?path=' + enc(f.path), { method: 'POST', body: '' }) : await upload('media/convert?path=' + enc(f.path), webp);
        if (e.kept) {
          kept++;
          if (state) state.textContent = `Kept: WebP would be ${size(e.webp)}`;
          continue;
        }
        if (s.widths && s.widths.length && !heavier) await makeVariants(e.to, c, s).catch(() => {});
        saved += e.before - e.after; done++;
        e.files.forEach(x => changed.add(x));
        if (state) state.innerHTML = `<span class="badge badge-ok">WebP</span> ${size(e.before)} → ${size(e.after)} · ${e.files.length} file${e.files.length === 1 ? '' : 's'} changed`;
        if (row) row.querySelector('.btn').remove();
      } catch (err) {
        if (state) { state.textContent = err.message; state.classList.add('ml__err'); }
      }
    }
    bar.style.width = '100%';
    msg.textContent = `Converted ${done} of ${todo.length}${kept ? `, kept ${kept} that WebP would make heavier` : ''}. Saved ${size(Math.max(0, saved))}. ${changed.size} file${changed.size === 1 ? '' : 's'} now point at the WebP pictures.`;
    setBusy(false);
    await loadHistory();
    onChange && onChange();
    if (done) toast(`Converted ${done} picture${done > 1 ? 's' : ''}, saved ${size(saved)}. Publish to put them live.`, 'ok');
    setTimeout(() => loadList().catch(() => {}), 1500);
  }

  async function convertOnServer() {
    if (busy) return;
    setBusy(true); prog.hidden = false;
    try {
      const { job } = await api('media/convert-all', { method: 'POST', json: {} });
      for (;;) {
        const j = await api('jobs?id=' + job);
        msg.textContent = j.message;
        bar.style.width = (j.total ? Math.round(j.done / j.total * 100) : 0) + '%';
        if (j.state !== 'running') {
          if (j.state === 'failed') fail(new Error(j.error));
          else {
            const r = j.result || {};
            msg.textContent = `Converted ${r.converted} picture${r.converted === 1 ? '' : 's'}, saved ${size(r.saved || 0)}.${r.errors && r.errors.length ? ` ${r.errors.length} failed: ${r.errors[0]}` : ''}${r.kept ? ` Kept ${r.kept} that WebP would make heavier.` : ''}`;
            toast(`Converted ${r.converted} pictures. Publish to put them live.`, 'ok');
          }
          break;
        }
        await new Promise(res => setTimeout(res, 400));
      }
    } catch (err) { fail(err); }
    setBusy(false);
    await Promise.all([loadList(), loadHistory()]);
    onChange && onChange();
  }

  await Promise.all([loadSettings(), loadList(), loadHistory()]).catch(fail);
  if (autoStart && files.length && form.webp.checked) convertInBrowser(files);     // a new theme's pictures: straight to WebP
  return m;
}
