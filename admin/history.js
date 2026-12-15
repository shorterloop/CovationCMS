// Version history of a file: browse earlier versions, preview them and restore one.
import { api, h, esc, size, when, toast, fail, modal, confirmBox, pageAddress } from './common.js';
import { frameDoc, stylesOf } from './blocks.js';

// opts.title: the dialog's title (the editor names a page by its address, never its file).
export async function historyBox(path, onRestore, { title } = {}) {
  const versions = await api('history?path=' + encodeURIComponent(path)).catch(fail);
  if (!versions) return;
  const body = h(`<div class="row" style="align-items:stretch;gap:16px;height:100%">
    <div style="width:280px;overflow:auto" class="vlist"></div>
    <div class="grow" style="display:flex;flex-direction:column;gap:8px"><div class="hint vinfo">Choose a version.</div>
      ${/\.html?$/.test(path) ? '<iframe class="vframe" style="flex:1;border:1px solid var(--border);border-radius:6px;min-height:420px" sandbox="allow-same-origin"></iframe>' : '<textarea class="code-area vtext" readonly></textarea>'}
      <div class="row"><button class="btn btn-primary vrestore" disabled>Restore this version</button></div></div></div>`);
  const list = body.querySelector('.vlist');
  if (!versions.length) list.innerHTML = '<div class="empty">No earlier versions yet.</div>';
  let current = null, text = '';
  for (const v of versions) {
    const b = h(`<button class="code__file" style="font-family:var(--font)"><strong>${when(v.time)}</strong><div class="hint">${esc(v.user)} · ${esc(v.note)}</div></button>`);
    b.onclick = async () => {
      list.querySelectorAll('.code__file').forEach(x => x.classList.toggle('on', x === b));
      current = v;
      text = await api(`history/file?path=${encodeURIComponent(path)}&id=${encodeURIComponent(v.id)}`);
      body.querySelector('.vinfo').textContent = `Saved ${when(v.time)} by ${v.user} (${size(v.size)})`;
      const f = body.querySelector('.vframe');
      if (f) f.srcdoc = frameDoc(text.replace(/^[\s\S]*?<body[^>]*>|<\/body>[\s\S]*$/gi, ''), stylesOf(text)).replace('overflow:hidden;pointer-events:none', '');
      else body.querySelector('.vtext').value = text;
      body.querySelector('.vrestore').disabled = false;
    };
    list.append(b);
  }
  const m = modal({ title: title || 'History of ' + (/\.html?$/i.test(path) ? pageAddress(path) : path), body, size: 'full' });
  body.querySelector('.vrestore').onclick = async () => {
    if (!current) return;
    if (!await confirmBox('Restore this version?', /\.html?$/i.test(path)
      ? 'It replaces the current draft of this page. Shared parts, like the header and footer, stay as they are now on every page. The current draft is kept in the history.'
      : 'It replaces the current draft. The current draft is kept in the history.', { ok: 'Restore' })) return;
    try {
      const page = /\.html?$/.test(path);
      const r = await api((page ? 'page' : 'file') + '?path=' + encodeURIComponent(path) + '&note=restored', { method: 'POST', body: text });
      toast('Restored', 'ok'); m.close(); onRestore && onRestore((r && r.text) || text);   // as saved: with today's shared parts
    } catch (err) { fail(err); }
  };
}

