// Media storage: where uploaded pictures, videos and documents go. Asked once, before the first upload (a file or a
// theme); changed later in Settings → Advanced or from the media library. The server does the work
// (features/media_storage.py): files are uploaded to the bucket and published pages point at its CDN address.
import { api, esc, h, toast, fail, modal } from '../common.js';

let known = null;
export async function storageInfo(fresh = false) {
  if (!known || fresh) known = await api('media-storage');
  return known;
}

const HELP = {
  r2: {
    endpoint: ['S3 API endpoint', 'https://<account id>.r2.cloudflarestorage.com', 'Cloudflare › R2 › your bucket › Settings › S3 API'],
    bucket: ['Bucket name', 'my-site-media', ''],
    accessKeyId: ['Access key ID', '', 'Cloudflare › R2 › Manage API tokens › Create token, with Object Read & Write on this bucket'],
    secret: ['Secret access key', '', ''],
    publicUrl: ['Public address (CNAME)', 'https://media.example.com', 'Cloudflare › R2 › your bucket › Settings › Custom Domains. Add media.example.com there, then type it here.'],
  },
  s3: {
    region: ['Region', 'us-east-1', 'Where the bucket is, as in the S3 console'],
    bucket: ['Bucket name', 'my-site-media', ''],
    accessKeyId: ['Access key ID', '', 'An IAM user with s3:PutObject and s3:DeleteObject on this bucket'],
    secret: ['Secret access key', '', ''],
    publicUrl: ['Public address (CNAME)', 'https://cdn.example.com', 'A CloudFront distribution in front of the bucket, with your domain. https://<bucket>.s3.<region>.amazonaws.com works too, if the bucket is public.'],
  },
  s3compat: {
    endpoint: ['S3 API endpoint', 'https://nyc3.digitaloceanspaces.com', 'DigitalOcean Spaces, Backblaze B2 (https://s3.<region>.backblazeb2.com), Wasabi (https://s3.<region>.wasabisys.com), MinIO, Google Cloud Storage (https://storage.googleapis.com, with HMAC keys)'],
    region: ['Region', 'us-east-1', 'Leave us-east-1 when the service does not use regions'],
    bucket: ['Bucket name', 'my-site-media', ''],
    accessKeyId: ['Access key ID', '', ''],
    secret: ['Secret access key', '', ''],
    publicUrl: ['Public address (CNAME)', 'https://media.example.com', 'The CDN or custom domain that serves this bucket'],
  },
  bunny: {
    bucket: ['Storage zone name', 'my-site-media', 'Bunny › Storage › your zone'],
    endpoint: ['Storage zone region', '', 'The main region of the storage zone'],
    secret: ['Storage zone password', '', 'Bunny › Storage › your zone › FTP & API Access › Password'],
    publicUrl: ['Public address (CNAME)', 'https://cdn.example.com', 'The pull zone connected to this storage zone: its hostname, or your own domain on it'],
  },
};

// Before an upload. Resolves true to go on with it, false to stop it. Several files at once share one question.
let asking = null;
export async function ensureStorageChoice() {
  let s;
  try { s = await storageInfo(); } catch { return true; }
  if (s.mode || !s.canManage) return true;          // chosen already; or only an owner or admin may choose: files stay here
  if (!asking) asking = new Promise(resolve => chooseBox(resolve)).finally(() => { setTimeout(() => { asking = null; }, 0); });
  return asking;
}

// Before a theme upload: a theme brings many pictures, so where they go is said every time they would not reach a
// bucket (the storage is unset, set to this server, or chosen but missing its keys). Resolves true to go on, false to stop.
export async function themeStorageCheck(file) {
  let s;
  try { s = await storageInfo(true); } catch { return true; }
  if (s.mode === 'bucket' && s.configured) return true;
  const mb = file && file.size ? ` (${(file.size / 1048576).toFixed(file.size < 10485760 ? 1 : 0)} MB)` : '';
  return new Promise(resolve => {
    let answered = false;
    const done = v => { if (!answered) { answered = true; resolve(v); } };
    const why = s.mode === 'bucket' ? 'The storage bucket is chosen, but its keys are missing.' : 'No storage bucket is set up.';
    const body = h(`<div class="stg-choose">
      <p>${esc(why)} The pictures, videos and documents in ${esc(file ? file.name : 'this theme')}${esc(mb)} would stay on this server and be published with the site.</p>
      <p class="hint">For a live site, put them in Cloudflare R2, Amazon S3, Bunny or any S3-compatible storage. Pictures become WebP and load from your CDN address.</p>
      ${s.canManage ? `<button type="button" class="stg-option" data-choice="bucket"><strong>Set up storage first <span class="badge badge-ok">For a live site</span></strong>
        <span>Connect a bucket, then the theme uploads and its pictures go to the bucket.</span></button>` : ''}
      <button type="button" class="stg-option" data-choice="local"><strong>Keep the files on this server</strong>
        <span>${s.canManage ? 'Upload the theme now. You can move the files to a bucket later in Settings → Advanced.' : 'Upload the theme now. An owner or admin can set up storage later; the files move then.'}</span></button>
    </div>`);
    const m = modal({ title: 'Where will this theme’s pictures go?', body });
    m.onClose = () => done(false);
    body.querySelector('[data-choice="local"]').onclick = async () => {
      try {
        if (s.canManage && !s.mode) { await api('media-storage/mode', { method: 'POST', json: { mode: 'local' } }); known = { ...(known || {}), mode: 'local' }; }
        done(true); m.close();
      } catch (err) { fail(err); }
    };
    const b = body.querySelector('[data-choice="bucket"]');
    if (b) b.onclick = () => { m.onClose = null; m.close(); storageBox({ onSaved: () => done(true), onCancel: () => done(false) }); };
  });
}

// After a theme is put in use: its pictures go to the bucket now, with progress, instead of at the next background look.
export async function uploadMediaNow() {
  let s;
  try { s = await storageInfo(true); } catch { return; }
  if (s.mode !== 'bucket' || !s.configured || !s.canManage) return;
  try {
    const r = await api('media-storage/sync', { method: 'POST', json: {} });
    toast(`Uploading the theme’s pictures to ${(s.status && s.status.providerName) || 'the storage'}…`);
    followUpload(r.job);
  } catch (err) { fail(err); }
}

function chooseBox(resolve) {
  let answered = false;
  const done = v => { if (!answered) { answered = true; resolve(v); } };
  const body = h(`<div class="stg-choose">
    <p class="hint">Choose this once. You can change it any time in Settings → Advanced.</p>
    <button type="button" class="stg-option" data-choice="bucket">
      <strong>A storage bucket <span class="badge badge-ok">For a live site</span></strong>
      <span>Cloudflare R2, Amazon S3, Bunny or any S3-compatible storage. Pictures become WebP, and the published site loads every picture, video and document from your CDN address, such as media.example.com.</span>
    </button>
    <button type="button" class="stg-option" data-choice="local">
      <strong>This server</strong>
      <span>Files stay with the site and are published with it. Good for trying the CMS out.</span>
    </button>
  </div>`);
  const m = modal({ title: 'Where should uploaded files go?', body });
  m.onClose = () => done(false);
  body.querySelector('[data-choice="local"]').onclick = async () => {
    try {
      await api('media-storage/mode', { method: 'POST', json: { mode: 'local' } });
      known = { ...(known || {}), mode: 'local' };
      done(true); m.close();
    } catch (err) { fail(err); }
  };
  body.querySelector('[data-choice="bucket"]').onclick = () => {
    m.onClose = null;
    m.close();
    storageBox({ onSaved: () => done(true), onCancel: () => done(false) });
  };
}

// The storage settings: provider, keys and the public address; test, save, upload what is there.
export async function storageBox({ onSaved, onCancel } = {}) {
  const info = await storageInfo(true);
  const st = info.status || {};
  let provider = st.provider || 'r2';
  let saved = false;
  const body = h(`<form class="stg" autocomplete="off">
    <div class="stg-providers" role="radiogroup" aria-label="Storage">${Object.entries(info.providers).map(([id, name]) =>
      `<label class="stg-provider"><input type="radio" name="provider" value="${id}"> ${esc(name)}</label>`).join('')}</div>
    <div class="fields-2 stg-fields"></div>
    <div class="field"><label for="stg-folder">Folder in the bucket <span class="hint">optional</span></label>
      <input id="stg-folder" class="input" name="folder" spellcheck="false" placeholder="site-media"></div>
    <p class="hint">Pictures, videos, sound and PDF files go to the bucket; stylesheets, scripts and fonts stay with the site.
      Published pages load media from the public address; the editor keeps using this server's copy.</p>
    <div class="stg-result" aria-live="polite" hidden></div>
    ${info.fromEnvironment && info.fromEnvironment.length ? `<p class="hint">Set in the server's environment: ${info.fromEnvironment.map(esc).join(', ')}. Saving here takes over.</p>` : ''}
  </form>`);
  const form = body;
  const fields = body.querySelector('.stg-fields');
  const result = body.querySelector('.stg-result');
  const values = { endpoint: st.endpoint || '', region: st.region && st.region !== 'auto' ? st.region : '', bucket: st.bucket || '',
                   publicUrl: st.publicUrl || '', accessKeyId: '', secret: '' };
  form.folder.value = st.folder || '';

  const keep = () => fields.querySelectorAll('[name]').forEach(i => { values[i.name] = i.value; });
  function draw() {
    const help = HELP[provider];
    fields.innerHTML = '';
    for (const [name, [label, placeholder, hint]] of Object.entries(help)) {
      const secret = name === 'secret' || name === 'accessKeyId';
      const has = secret && info.secrets && info.secrets[name === 'secret' ? 'MEDIA_SECRET' : 'MEDIA_ACCESS_KEY_ID'] && st.provider === provider;
      let control;
      if (provider === 'bunny' && name === 'endpoint') {
        control = `<select class="input" name="endpoint" id="stg-${name}">${info.bunnyRegions.map(r => `<option value="${esc(r)}">${esc(r)}</option>`).join('')}</select>`;
      } else {
        control = `<input class="input${secret ? ' mono' : ''}" id="stg-${name}" name="${name}" type="${secret ? 'password' : 'text'}" spellcheck="false"
          placeholder="${esc(has ? 'Saved. Type to replace.' : placeholder)}" ${secret ? 'autocomplete="new-password"' : ''}>`;
      }
      const f = h(`<div class="field${name === 'publicUrl' || name === 'endpoint' && provider !== 'bunny' ? ' stg-wide' : ''}">
        <label for="stg-${name}">${esc(label)}</label>${control}${hint ? `<span class="hint">${esc(hint)}</span>` : ''}</div>`);
      const input = f.querySelector('[name]');
      if (input.tagName === 'SELECT') input.value = [...input.options].some(o => o.value === values[name]) ? values[name] : input.options[0].value;
      else input.value = values[name] || '';
      fields.append(f);
    }
  }
  form.querySelectorAll('[name=provider]').forEach(r => {
    r.checked = r.value === provider;
    r.onchange = () => { keep(); provider = r.value; draw(); result.hidden = true; };
  });
  draw();

  const payload = extra => { keep(); return { provider, ...values, folder: form.folder.value, ...extra }; };
  const show = (r, ok) => {
    result.hidden = false;
    result.className = 'stg-result notice ' + (ok ? 'notice-ok' : 'notice-warn');
    result.textContent = r.message;
  };

  const actions = [
    { label: 'Test', onClick: async () => { const r = await api('media-storage/test', { method: 'POST', json: payload() }); show(r, r.ok); return false; } },
    { label: 'Save and use', kind: 'primary', onClick: async close => {
      let r = await api('media-storage/save', { method: 'POST', json: payload() });
      if (!r.saved && r.public === false) {
        show(r, false);
        const again = h('<button type="button" class="btn btn-sm" style="margin-left:8px">Save anyway</button>');
        again.title = 'The files were written; the public address may need a few minutes (DNS, a new custom domain).';
        result.append(again);
        again.onclick = async () => {
          try {
            r = await api('media-storage/save', { method: 'POST', json: payload({ saveAnyway: true }) });
            if (r.saved) { finish(r); close(); }
          } catch (err) { fail(err); }
        };
        return false;
      }
      if (!r.saved) { show(r, false); return false; }
      finish(r);
    } },
  ];
  const m = modal({ title: 'Media storage', body, actions, size: 'wide' });
  m.onClose = () => { if (!saved && onCancel) onCancel(); };

  function finish(r) {
    saved = true;
    known = null;
    toast('Media storage saved. The site\'s files are uploading in the background.', 'ok');
    if (r.job) followUpload(r.job);
    onSaved && onSaved();
  }
  return m;
}

// Shows the background upload's progress in a toast as it goes.
async function followUpload(id) {
  for (let i = 0; i < 3000; i++) {
    const j = await api('jobs?id=' + encodeURIComponent(id)).catch(() => null);
    if (!j || j.state === 'gone') return;
    if (j.state === 'failed') { toast(j.error || 'Some files did not upload', 'error'); return; }
    if (j.state === 'done') { const r = j.result || {}; toast(`Media storage: ${r.held ?? 0} files in the bucket${r.uploaded ? `, ${r.uploaded} uploaded now` : ''}.`, 'ok'); return; }
    await new Promise(res => setTimeout(res, 1000));
  }
}

// The card in Settings → Advanced.
export async function storageCard() {
  const info = await storageInfo(true);
  if (!info.canManage) return h('<div hidden></div>');
  const st = info.status || {};
  const inUse = info.mode === 'bucket' && st.configured;
  const card = h(`<section class="card"><div class="card__head"><h2>Media storage</h2><span class="row-end">${inUse
      ? `<span class="badge badge-ok">${esc(st.providerName)}</span>` : info.mode === 'local' ? '<span class="badge">This server</span>' : '<span class="badge">Not chosen</span>'}</span></div>
    <div class="card__body">
      <p class="hint" style="margin-bottom:12px">Where uploaded pictures, videos, sound and documents go. With a bucket, published pages load them from its CDN address.</p>
      ${inUse ? `<p><strong>${esc(st.bucket)}${st.folder ? '/' + esc(st.folder) : ''}</strong>, served from <code>${esc(st.publicUrl)}</code>. ${info.held} file${info.held === 1 ? '' : 's'} uploaded.</p>`
        : st.configured ? `<p>A bucket is set up (${esc(st.providerName)}: ${esc(st.bucket)}) but not in use: files stay on this server.</p>`
        : '<p>Files stay on this server.</p>'}
      ${info.sync && info.sync.errors && info.sync.errors.length ? `<p class="hint" style="color:var(--warn)">Last upload: ${info.sync.errors.length} problem${info.sync.errors.length > 1 ? 's' : ''}, such as ${esc(info.sync.errors[0])}</p>` : ''}
      <div class="row" style="margin-top:12px">
        <button class="btn btn-primary" data-setup>${st.configured ? 'Change storage' : 'Set up a bucket'}</button>
        ${inUse ? '<button class="btn" data-sync title="Checks that every file answers at the public address, and uploads again any that does not">Check and upload now</button><button class="btn" data-local>Keep files on this server</button>' : ''}
        ${!inUse && st.configured ? '<button class="btn" data-bucket>Use the bucket</button>' : ''}
      </div></div></section>`);
  const redraw = async () => card.replaceWith(await storageCard());
  card.querySelector('[data-setup]').onclick = () => storageBox({ onSaved: redraw });
  const on = (sel, fn) => { const b = card.querySelector(sel); if (b) b.onclick = async () => { b.disabled = true; try { await fn(); } catch (err) { fail(err); } b.disabled = false; }; };
  on('[data-sync]', async () => { const r = await api('media-storage/sync', { method: 'POST', json: {} }); toast('Uploading…'); followUpload(r.job); });
  on('[data-local]', async () => { await api('media-storage/mode', { method: 'POST', json: { mode: 'local' } }); known = null; toast('Files stay on this server. Publish to point the pages back at it.', 'ok'); redraw(); });
  on('[data-bucket]', async () => { const r = await api('media-storage/mode', { method: 'POST', json: { mode: 'bucket' } }); known = null; if (r.job) followUpload(r.job); toast('Using the bucket again. Publish to point the pages at it.', 'ok'); redraw(); });
  return card;
}
