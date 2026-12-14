// Media library: one view for the admin page and for picking a file in the editor.
// Pictures become WebP in the browser before they are uploaded (media/convert.js); SVG and GIF stay as they are.
import { api, esc, h, size, ago, toast, fail, confirmBox, copyText, pageAddress, upload } from './common.js';
const shownFile = f => /\.html?$/i.test(f) ? pageAddress(f) : f;   // a page by its address
import { modal } from './common.js';
import { uploadFile, EDITABLE } from './media/convert.js';

const KINDS = [['', 'All'], ['image', 'Pictures'], ['video', 'Videos'], ['audio', 'Sound'], ['file', 'Documents']];
const ACCEPT = '.png,.jpg,.jpeg,.bmp,.tif,.tiff,.heic,.heif,.gif,.webp,.avif,.svg,.ico,.mp4,.webm,.mov,.mp3,.wav,.pdf';
const VIEW_KEY = 'cms-media-view';

// Draft files are served under /preview/ until they are published.
export const previewUrl = url => (url && url.startsWith('/') && !url.startsWith('//') ? '/admin/preview' + url : url);

// The last file chosen with pickMedia, so the editor can give the picture its sizes and dimensions.
export const picks = { last: null, at: 0 };

export const canEdit = m => m && m.kind === 'image' && EDITABLE.test(m.name);
export const openEditor = (item, opts) => import('./media/editor.js').then(m => m.editImage(item, opts));

const pct = (a, b) => (b ? Math.round((1 - a / b) * 100) : 0);
export function savedText(r) {
  if (!r.converted || !r.before) return '';
  const p = pct(r.after, r.before);
  return `${size(r.before)} → ${size(r.after)}${p > 0 ? ` (${p}% smaller)` : ''}`;
}

export function mediaView(container, { pick = false, kind = '', onPick } = {}) {
  let items = [], selected = null, filter = kind, query = '', folder = '', view = localStorage.getItem(VIEW_KEY) || 'grid';
  container.classList.add('ml');
  container.innerHTML = `
    <div class="ml__bar">
      <div class="ml__kinds" role="group" aria-label="Type"></div>
      <select class="input ml__folder" aria-label="Folder"><option value="">All folders</option></select>
      <input class="input ml__search" type="search" placeholder="Search by name" aria-label="Search by name">
      <div class="ml__views" role="group" aria-label="Show as">
        <button class="btn btn-sm icon-btn" data-view="grid" title="Grid" aria-label="Grid"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/></svg></button>
        <button class="btn btn-sm icon-btn" data-view="list" title="List" aria-label="List"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/></svg></button>
      </div>
      <span class="ml__end"></span>
      ${pick ? '' : '<button class="btn ml__storage" title="Where uploaded files go: this server or a storage bucket">Storage</button>'}
      ${pick ? '' : '<button class="btn ml__optimise" title="WebP settings and converting the site\'s JPEG and PNG pictures">Optimise pictures</button>'}
      <label class="btn btn-primary ml__upload"><input type="file" multiple accept="${ACCEPT}" hidden> Upload files</label>
    </div>
    <div class="uploads ml__uploads" aria-live="polite"></div>
    <div class="media">
      <div class="ml__main"><div class="media__grid"></div><p class="hint ml__drop-hint">Drag files anywhere here to upload them. Pictures are turned into WebP; SVG and GIF files stay as they are.</p></div>
      <aside class="media__detail" aria-label="File details"><p class="hint">Choose a file to see its details.</p></aside>
    </div>`;
  const grid = container.querySelector('.media__grid');
  const detail = container.querySelector('.media__detail');
  const kinds = container.querySelector('.ml__kinds');
  const uploads = container.querySelector('.uploads');
  const folderSel = container.querySelector('.ml__folder');

  for (const [k, label] of KINDS) {
    if (kind && k && k !== kind) continue;
    const b = h(`<button class="btn btn-sm ${k === filter ? 'on' : ''}" aria-pressed="${k === filter}">${label}</button>`);
    b.onclick = () => { filter = k; kinds.querySelectorAll('.btn').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b); }); draw(); };
    kinds.append(b);
  }
  const setView = v => {
    view = v; localStorage.setItem(VIEW_KEY, v);
    container.querySelectorAll('[data-view]').forEach(b => { b.classList.toggle('on', b.dataset.view === v); b.setAttribute('aria-pressed', b.dataset.view === v); });
    draw();
  };
  container.querySelectorAll('[data-view]').forEach(b => { b.onclick = () => setView(b.dataset.view); });
  container.querySelector('.ml__search').addEventListener('input', e => { query = e.target.value.toLowerCase(); draw(); });
  folderSel.onchange = () => { folder = folderSel.value; draw(); };
  container.querySelector('input[type=file]').addEventListener('change', e => { sendFiles([...e.target.files]); e.target.value = ''; });
  const opt = container.querySelector('.ml__optimise');
  if (opt) opt.onclick = () => import('./media/optimise.js').then(m => m.optimiseBox({ onChange: load })).catch(fail);
  const stg = container.querySelector('.ml__storage');
  if (stg) stg.onclick = () => import('./media/storage.js').then(async m => {
    const info = await m.storageInfo(true);
    if (info.canManage) return m.storageBox();
    toast(info.mode === 'bucket' ? `Published pages load media from ${info.status.providerName}. An owner or admin can change this in Settings.`
      : 'Files stay on this server. An owner or admin can move them to a storage bucket in Settings.');
  }).catch(fail);

  let depth = 0;
  container.addEventListener('dragenter', e => { if (e.dataTransfer.types.includes('Files')) { depth++; container.classList.add('is-dropping'); } });
  container.addEventListener('dragleave', () => { if (--depth <= 0) { depth = 0; container.classList.remove('is-dropping'); } });
  container.addEventListener('dragover', e => e.preventDefault());
  container.addEventListener('drop', e => {
    e.preventDefault(); depth = 0; container.classList.remove('is-dropping');
    if (e.dataTransfer.files.length) sendFiles([...e.dataTransfer.files]);
  });

  async function load(selectPath) {
    try {
      items = await api('media');
      const folders = [...new Set(items.map(m => m.folder))].sort();
      folderSel.innerHTML = `<option value="">All folders</option>${folders.map(f => `<option value="${esc(f)}">${f ? esc(f) + '/' : 'Top level'}</option>`).join('')}`;
      folderSel.value = folders.includes(folder) ? folder : '';
      if (typeof selectPath === 'string') selected = items.find(m => m.path === selectPath) || null;
      else if (selected) selected = items.find(m => m.path === selected.path) || null;
      draw();
      if (selected) showDetail(selected); else detail.innerHTML = '<p class="hint">Choose a file to see its details.</p>';
    } catch (err) { fail(err); }
  }

  function thumb(m) {
    const src = esc(previewUrl((m.variants && m.variants[0] && m.variants[0].url) || m.url));
    if (m.kind === 'image') return `<img src="${src}" alt="" loading="lazy" decoding="async">`;
    if (m.kind === 'video') return `<video src="${esc(previewUrl(m.url))}#t=1" preload="metadata" muted></video>`;
    return `<span class="ext">${esc(m.name.split('.').pop().toUpperCase())}</span>`;
  }
  const dims = m => (m.width ? `${m.width} × ${m.height}` : '');
  const used = m => (m.usedIn ? (m.usedIn.length ? `Used ${m.usedIn.length}×` : 'Not used') : '');

  function draw() {
    const shown = items.filter(m => (!filter || m.kind === filter) && (!folder || m.folder === folder) && (!query || m.path.toLowerCase().includes(query)));
    grid.className = 'media__grid' + (view === 'list' ? ' media__grid--list' : '');
    container.querySelectorAll('[data-view]').forEach(b => b.classList.toggle('on', b.dataset.view === view));
    grid.innerHTML = shown.length ? '' : `<div class="empty" style="grid-column:1/-1"><strong>No files${query || filter || folder ? ' match' : ' yet'}</strong>Upload pictures, videos or documents.</div>`;
    for (const m of shown) {
      const on = selected && selected.path === m.path;
      const card = view === 'list'
        ? h(`<button class="ml__row ${on ? 'on' : ''}" title="${esc(m.path)}" aria-pressed="${on}"><span class="ml__row-thumb">${thumb(m)}</span>
            <span class="ml__row-name">${esc(m.name)}<span class="hint">${esc(m.folder ? m.folder + '/' : '')}</span></span>
            <span class="hint">${esc(m.format.toUpperCase())}</span><span class="hint">${dims(m)}</span><span class="hint">${size(m.size)}</span>
            <span class="badge ${m.usedIn && !m.usedIn.length ? '' : 'badge-ok'}">${used(m)}</span></button>`)
        : h(`<button class="media__item ${on ? 'on' : ''}" title="${esc(m.path)}" aria-pressed="${on}">
            <div class="media__thumb">${thumb(m)}</div><div class="media__name">${esc(m.name)}</div>
            <div class="ml__meta">${size(m.size)}${m.width ? ' · ' + dims(m) : ''}${m.usedIn && !m.usedIn.length ? ' · <span class="ml__unused">not used</span>' : ''}</div></button>`);
      card.onclick = () => { selected = m; grid.querySelectorAll('.on').forEach(x => { x.classList.remove('on'); x.setAttribute('aria-pressed', 'false'); }); card.classList.add('on'); card.setAttribute('aria-pressed', 'true'); showDetail(m); };
      if (pick) card.ondblclick = () => choose(m);
      grid.append(card);
    }
  }

  function choose(m) {
    if (!onPick) return;
    picks.last = m; picks.at = Date.now();
    onPick(m);
  }

  function showDetail(m) {
    const src = esc(previewUrl(m.url));
    const isImg = m.kind === 'image';
    const conv = m.converted && m.converted.before ? `Converted from ${esc(m.converted.from || 'the original')}: ${savedText({ converted: 1, before: m.converted.before, after: m.converted.after })}` : '';
    detail.innerHTML = `
      <div class="media__preview">${isImg ? `<img src="${src}" alt="">` : m.kind === 'video' ? `<video src="${src}" controls preload="metadata"></video>`
        : m.kind === 'audio' ? `<audio src="${src}" controls style="width:100%"></audio>` : `<div class="empty">${esc(m.name)}</div>`}</div>
      <div><strong class="ml__name">${esc(m.name)}</strong>
        <div class="hint">${esc(m.format.toUpperCase())} · ${size(m.size)}${m.width ? ' · ' + dims(m) + ' px' : ''} · ${ago(m.modified)}</div>
        ${conv ? `<div class="hint">${conv}</div>` : ''}
        ${m.variants && m.variants.length ? `<div class="hint">Smaller sizes: ${m.variants.map(v => v.width).join(', ')} px wide</div>` : ''}</div>
      ${isImg ? `<div class="field ml__field"><label for="ml-alt">Description (alt text)</label>
        <textarea id="ml-alt" class="input" rows="2" placeholder="What the picture shows">${esc(m.alt || '')}</textarea>
        <span class="hint">Used when the picture is put on a page without one. Screen readers and Google read it.</span></div>` : ''}
      <div class="field ml__field"><label for="ml-name">Name</label><div class="row"><input id="ml-name" class="input grow" value="${esc(m.name.replace(/\.[^.]+$/, ''))}"><span class="hint">.${esc(m.name.split('.').pop())}</span><button class="btn btn-sm ml__rename">Rename</button></div></div>
      <div class="field ml__field"><label for="ml-url">Address</label><div class="row"><input id="ml-url" class="input grow mono" readonly value="${esc(m.url)}"><button class="btn btn-sm copy">Copy</button></div></div>
      <div class="used hint">${m.usedIn ? (m.usedIn.length ? `Used in: ${m.usedIn.map(u => `<code>${esc(shownFile(u))}</code>`).join(', ')}` : 'Not used on any page.') : ''}</div>
      ${m.size > 25 * 1024 * 1024 ? `<div class="notice notice-warn">Larger than 25 MB: Cloudflare Pages will not publish it.${isImg ? '' : ' Make the file smaller and press <strong>Replace file</strong>, or host it elsewhere.'}</div>` : ''}
      <div class="row">${pick ? '<button class="btn btn-primary use">Use this file</button>' : ''}
        ${canEdit(m) ? '<button class="btn btn-sm ml__edit">Edit picture</button>' : ''}
        ${!pick && !isImg ? `<label class="btn btn-sm ml__replace" title="Upload a new ${esc(m.format.toUpperCase())} file at the same address: pages that use it keep working"><input type="file" accept=".${esc(m.name.split('.').pop())}" hidden> Replace file</label>` : ''}
        <a class="btn btn-sm" href="${src}" target="_blank" rel="noopener">Open</a><button class="btn btn-sm btn-danger del row-end">Delete</button></div>`;
    detail.querySelector('.copy').onclick = () => copyText(m.url).then(() => toast('Address copied'));
    if (pick) detail.querySelector('.use').onclick = () => choose(m);
    const alt = detail.querySelector('#ml-alt');
    if (alt) alt.onchange = async () => {
      try { await api('media/meta', { method: 'POST', json: { path: m.path, alt: alt.value } }); m.alt = alt.value; toast('Description saved', 'ok'); } catch (err) { fail(err); }
    };
    detail.querySelector('.ml__rename').onclick = async () => {
      const name = detail.querySelector('#ml-name').value.trim();
      if (!name) return;
      try {
        const r = await api('media/rename', { method: 'POST', json: { path: m.path, name } });
        const got = r.path.split('/').pop();   // a name that is taken gets a number: say which it became
        toast(`Renamed to ${got}.${r.changed.length ? ` ${r.changed.length} place${r.changed.length > 1 ? 's' : ''} now point at the new name.` : ''}`, 'ok');
        load(r.path);
      } catch (err) { fail(err); }
    };
    const rep = detail.querySelector('.ml__replace input');
    if (rep) rep.onchange = async () => {
      const file = rep.files[0]; rep.value = '';
      if (!file) return;
      const label = rep.parentElement;
      try {
        await upload(`media/upload?name=${encodeURIComponent(file.name)}&replace=${encodeURIComponent(m.path)}`, file,
          p => { label.lastChild.textContent = ` Uploading ${Math.round(p * 100)}%`; });
        toast(`Replaced ${m.name}: ${size(m.size)} → ${size(file.size)}`, 'ok');
        load(m.path);
      } catch (err) { label.lastChild.textContent = ' Replace file'; fail(err); }
    };
    const ed = detail.querySelector('.ml__edit');
    if (ed) ed.onclick = async () => {
      const r = await openEditor(m).catch(err => { fail(err); return null; });
      if (r) load(r.path);
    };
    detail.querySelector('.del').onclick = async () => {
      const usedIn = m.usedIn || await api('media/usage?path=' + encodeURIComponent(m.path)).catch(() => []);
      const ok = await confirmBox('Delete this file?', usedIn.length
        ? `<strong>${esc(m.name)}</strong> is used in ${usedIn.length} place${usedIn.length > 1 ? 's' : ''}: ${usedIn.slice(0, 6).map(u => `<code>${esc(shownFile(u))}</code>`).join(', ')}${usedIn.length > 6 ? '…' : ''}. They will show a broken picture or link. The file and its sizes are moved to the trash.`
        : `<strong>${esc(m.name)}</strong> and its sizes are moved to the trash.`, { ok: 'Delete', danger: true });
      if (!ok) return;
      try { await api('media/delete', { method: 'POST', json: { path: m.path } }); selected = null; toast('Deleted'); load(); }
      catch (err) { fail(err); }
    };
  }

  async function sendFiles(files) {
    const target = folder || 'media';
    const rows = files.map(file => {
      const row = h(`<div class="upload-row"><span class="ml__up-name">${esc(file.name)}</span><div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-label="${esc(file.name)}"><span></span></div><span class="hint ml__up-stage">Waiting…</span></div>`);
      uploads.append(row);
      return row;
    });
    let last = null;
    for (const [i, file] of files.entries()) {
      const row = rows[i];
      const stage = (text, f) => {
        row.querySelector('.ml__up-stage').textContent = text;
        row.querySelector('.bar span').style.width = Math.round(f * 100) + '%';
        row.querySelector('.bar').setAttribute('aria-valuenow', Math.round(f * 100));
      };
      try {
        const r = await uploadFile(file, { folder: target, onStage: stage });
        row.remove();
        last = r.item.path;
        const saved = savedText(r);
        toast(saved ? `${file.name} → ${r.item.name}: ${saved}` : r.kept ? `${r.item.name} uploaded as it is: this server cannot make WebP` : `${r.item.name} uploaded`, 'ok');
      } catch (err) {
        row.querySelector('.ml__up-stage').textContent = err.message;
        row.querySelector('.ml__up-stage').classList.add('ml__err');
        setTimeout(() => row.remove(), 10000);
      }
    }
    if (last) load(last);
  }

  setView(view);
  load();
  return { reload: load };
}

// Opens the library as a dialog and resolves with the chosen file, or null.
export function pickMedia({ kind = '', title = 'Choose a file' } = {}) {
  return new Promise(resolve => {
    let chosen = null;
    const box = h('<div></div>');
    const m = modal({ title, body: box, size: 'full' });
    mediaView(box, { pick: true, kind, onPick: item => { chosen = item; m.close(); } });
    m.onClose = () => resolve(chosen);
  });
}
