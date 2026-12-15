// Media in the page editor:
//  - "Edit image" on the toolbar of a selected picture (crop, rotate, filters, alt...), and in its ••• menu
//  - a picture chosen from the library gets its smaller sizes (srcset, sizes), width and height (no layout shift),
//    lazy loading below the first screen, and the library's description when it has none
//  - "Picture loading and sizes" in the ••• menu does the same for a picture already on the page
import { picks, previewUrl, openEditor } from '../media.js';
import { EDITABLE } from '../media/convert.js';

export default function setup(api) {
  const { toast, fail, confirmBox } = api.ui;
  const imgOf = el => el && (el.tagName === 'IMG' ? el : (el.querySelectorAll('img').length === 1 ? el.querySelector('img') : null));
  const savedSrc = img => { const s = api.srcOf(img); return (s && s.getAttribute('src')) || ''; };
  const pageDir = api.page.includes('/') ? api.page.slice(0, api.page.lastIndexOf('/') + 1) : '';
  // the site path an <img src> points at ('' when it is elsewhere)
  const pathOf = src => {
    if (!src || /^(data|blob):/.test(src)) return '';
    try {
      const u = new URL(src, location.origin + '/' + pageDir);
      if (u.origin !== location.origin) return '';
      return decodeURIComponent(u.pathname.replace(/^\/(?:admin\/)?preview\//, '/').replace(/^\//, ''));
    } catch (e) { return ''; }
  };
  const editable = img => !!img && EDITABLE.test(pathOf(savedSrc(img)));

  let library = null;
  const findItem = async path => {
    library = await api.ui.api('media');
    return library.find(m => m.path === path);
  };

  // srcset, sizes, width, height, loading and decoding for a picture in the view, from its library item
  function responsive(img, item) {
    const s = api.srcOf(img);
    if (!s || !item) return false;
    const set = (a, v) => { if ((s.getAttribute(a) || null) !== (v == null ? null : String(v))) api.setBoth(img, a, v); };
    const W = item.width, H = item.height;
    const win = img.ownerDocument.defaultView;
    const rect = img.getBoundingClientRect();
    const loaded = img.complete && img.naturalWidth;
    const themeBox = loaded && rect.width && Math.abs(rect.height - rect.width * img.naturalHeight / img.naturalWidth) > 2;
    if (item.variants && item.variants.length && W) {
      set('srcset', [...item.variants.map(v => `${v.url} ${v.width}w`), `${item.url} ${W}w`].join(', '));
      const vw = win.innerWidth || 1;
      set('sizes', !rect.width || rect.width / vw > 0.9 ? '100vw' : `(max-width: 768px) 100vw, ${Math.round(rect.width)}px`);
    } else {
      set('srcset', null); set('sizes', null);
    }
    if (W && H && !/\.svg$/i.test(item.path)) {
      set('width', W); set('height', H);
      const after = img.getBoundingClientRect();
      const objFit = win.getComputedStyle(img).objectFit;
      if (!themeBox && objFit === 'fill' && after.width && Math.abs(after.height - after.width * H / W) > 2) {
        const st = s.getAttribute('style') || '';
        if (!/(^|;)\s*height\s*:/.test(st)) set('style', (st.trim() ? st.trim().replace(/;?$/, '; ') : '') + 'height: auto');
      }
    }
    const top = rect.top + (win.scrollY || 0);
    const first = top < (win.innerHeight || 800);
    set('loading', first ? null : 'lazy');
    set('fetchpriority', first ? 'high' : null);
    set('decoding', 'async');
    if (!s.getAttribute('alt') && item.alt) set('alt', item.alt);
    if (item.focal && fit(img) !== 'fill') {
      const st = s.getAttribute('style') || '';
      const pos = `object-position: ${Math.round(item.focal[0] * 100)}% ${Math.round(item.focal[1] * 100)}%`;
      set('style', /object-position\s*:[^;]*/.test(st) ? st.replace(/object-position\s*:[^;]*/, pos) : (st.trim() ? st.trim().replace(/;?$/, '; ') : '') + pos);
    }
    return true;
  }
  const fit = img => img.ownerDocument.defaultView.getComputedStyle(img).objectFit;

  // A picture just chosen from the library: Change picture sets src, then the editor marks the page changed.
  api.on('change', () => {
    const p = picks.last;
    if (!p || Date.now() - picks.at > 15000 || p.kind !== 'image' || !api.doc) return;
    picks.last = null;
    // Only the picture just placed: the same file elsewhere on the page (a hidden menu, a shared header) keeps its own
    // loading settings, and a picture with no box on screen can't be judged above or below the fold.
    const fresh = img => { const s = api.srcOf(img); return s && s.getAttribute('src') === p.url && !s.getAttribute('srcset'); };
    const sel = api.selected;
    const mine = sel ? [...(sel.tagName === 'IMG' ? [sel] : sel.querySelectorAll('img'))].filter(fresh) : [];
    const list = mine.length ? mine : [...api.doc.querySelectorAll('img')].filter(img => fresh(img) && !img.closest('[data-part]') && img.getClientRects().length);
    for (const img of list) responsive(img, p);
  });

  // Point pictures in this page from one file to another (after Replace changed its format), in both copies.
  function follow(oldPath, newPath) {
    const oldName = oldPath.split('/').pop(), newName = newPath.split('/').pop();
    for (const el of api.doc.querySelectorAll('img, source, [style*="url("]')) {
      const s = api.srcOf(el);
      if (!s) continue;
      for (const a of ['src', 'srcset', 'style', 'poster']) {
        const v = s.getAttribute(a);
        if (!v || !v.includes(oldName)) continue;
        const next = v.replace(/[^\s"'(),]+/g, tok => (pathOf(tok) === oldPath ? tok.slice(0, tok.lastIndexOf(oldName)) + newName + tok.slice(tok.lastIndexOf(oldName) + oldName.length) : tok));
        if (next !== v) api.setBoth(el, a, next);
      }
    }
  }

  async function edit(img) {
    const path = pathOf(savedSrc(img));
    const item = await findItem(path).catch(() => null);
    if (!item) { toast('This picture is not in the media library, so it cannot be edited here', 'error'); return; }
    if (api.save) await api.save();
    const r = await openEditor(item).catch(err => { fail(err); return null; });
    if (!r) return;
    const fresh = await findItem(r.path).catch(() => null);
    api.snapshot();
    if (r.mode === 'replace') {
      if (r.path !== r.oldPath) follow(r.oldPath, r.path);
      for (const v of api.doc.querySelectorAll('img')) if (pathOf(savedSrc(v)) === r.path) responsive(v, fresh);
      // the view shows the new pixels at once (the saved copy keeps the plain address)
      for (const v of api.doc.querySelectorAll('img')) {
        if (pathOf(savedSrc(v)) !== r.path) continue;
        v.removeAttribute('srcset');
        v.src = previewUrl('/' + r.path) + '?v=' + Date.now();
      }
      if (r.alt && !api.srcOf(img).getAttribute('alt')) api.setBoth(img, 'alt', r.alt);
    } else if (await confirmBox('Use the copy here?', `Show <strong>${api.ui.esc(r.path.split('/').pop())}</strong> in this place on the page instead of the picture you edited.`, { ok: 'Use the copy' })) {
      api.setBoth(img, 'src', r.url);
      api.setBoth(img, 'srcset', null);
      responsive(img, fresh);
      if (r.alt) api.setBoth(img, 'alt', r.alt);
    }
    api.markDirty();
    api.place();
  }

  async function tidy(img) {
    const item = await findItem(pathOf(savedSrc(img))).catch(() => null);
    if (!item) { toast('This picture is not in the media library', 'error'); return; }
    api.snapshot();
    responsive(img, item);
    api.markDirty();
    toast(item.variants && item.variants.length ? `Sizes ${item.variants.map(v => v.width).join(', ')} px, width and height set` : 'Width and height set. This picture has no smaller sizes.', 'ok');
  }

  api.addToolbarButton({ id: 'media-edit', label: 'Edit image', title: 'Crop, rotate, filters and description', when: sel => editable(imgOf(sel)), onClick: sel => edit(imgOf(sel)) });
  api.addMoreItem({ label: 'Edit image…', when: sel => editable(imgOf(sel)), onClick: sel => edit(imgOf(sel)) });
  api.addMoreItem({ label: 'Picture loading and sizes', when: sel => !!imgOf(sel) && !!pathOf(savedSrc(imgOf(sel))), onClick: sel => tidy(imgOf(sel)) });
}
