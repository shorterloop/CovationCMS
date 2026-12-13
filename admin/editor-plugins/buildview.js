// What publishing adds to the page, shown in the canvas only (features/editorview.py): the uploaded site logo in
// place of the theme's, the site's social profiles in library lists and the social row in the footer, and the
// site's colour mode. None of it is saved: every change here is marked (data-cms-view-*) and the editor's
// cleanInner() takes it off again before words typed in the canvas are copied to the saved page.
const SVG = 'http://www.w3.org/2000/svg';
const HIDE_CSS = '[data-cms-view-hidden]{display:none!important}';

export default function setup(api) {
  let seq = 0, timer = null, lastSent = '', applied = [];
  const ID = 'data-cms-e';

  // Take the previous round off the view: added elements out, hidden ones back, attributes as the saved copy has them.
  function undo(doc) {
    doc.querySelectorAll('[data-cms-view-only]').forEach(n => n.remove());
    doc.querySelectorAll('[data-cms-view-hidden]').forEach(n => n.removeAttribute('data-cms-view-hidden'));
    for (const { id, attrs } of applied) {
      const v = api.viewOf(id), s = api.src.querySelector(`[${ID}="${id}"]`);
      if (!v || !s) continue;
      for (const a of attrs) { const val = s.getAttribute(a); if (val == null) v.removeAttribute(a); else v.setAttribute(a, val); }
      v.removeAttribute('data-cms-view-attrs');
    }
    applied = [];
  }

  function scheme(doc, sc) {
    const root = doc.documentElement, win = doc.defaultView;
    if (!sc) { root.removeAttribute('data-cms-scheme'); return; }
    const q = win.matchMedia ? win.matchMedia('(prefers-color-scheme: dark)') : null;
    const hook = sc.hook || {};
    const paint = () => {
      const t = sc.mode === 'dark' ? 'dark' : sc.mode === 'light' ? 'light' : (q && q.matches ? 'dark' : 'light');
      root.setAttribute('data-cms-scheme', t);
      const el = hook.el === 'body' ? doc.body : root;
      if (!el) return;
      if (hook.class) el.classList.toggle(hook.class, t === 'dark');
      else if (hook.attr) { if (t === 'dark') el.setAttribute(hook.attr, 'dark'); else if (el.getAttribute(hook.attr) === 'dark') el.removeAttribute(hook.attr); }
    };
    paint();
    if (q && !win.__cmsSchemeWatch) { win.__cmsSchemeWatch = true; q.addEventListener('change', paint); }
    if (sc.css) {
      const st = doc.createElement('style');
      st.setAttribute('data-cms-view-only', ''); st.setAttribute('data-cms-colour', '');
      st.textContent = sc.css;
      doc.head.append(st);
    }
  }

  async function refresh() {
    const doc = api.doc;
    if (!doc || !api.src || !doc.head) return;
    const html = api.src.documentElement.outerHTML;
    if (html === lastSent && doc.querySelector('style[data-cms-view-css]')) return;
    const my = ++seq;
    let r;
    try { r = await api.ui.api('editor/view?path=' + encodeURIComponent(api.page), { method: 'POST', body: html, headers: { 'Content-Type': 'text/html' } }); }
    catch (e) { return; }                     // an older server: the canvas shows the saved page as before
    if (my !== seq || doc !== api.doc) return;
    lastSent = html;
    const selId = api.selected && api.selected.getAttribute(ID);
    undo(doc);
    if (!doc.querySelector('style[data-cms-view-css]')) {
      const st = doc.createElement('style'); st.setAttribute('data-cms-view-css', ''); st.textContent = HIDE_CSS; doc.head.append(st);
    }
    for (const op of r.ops || []) {
      const v = api.viewOf(op.id);
      if (!v) continue;
      if (op.op === 'hide') v.setAttribute('data-cms-view-hidden', '');
      else if (op.op === 'attrs') {
        const names = Object.keys(op.attrs);
        for (const [k, val] of Object.entries(op.attrs)) { if (val == null) v.removeAttribute(k); else v.setAttribute(k, val); }
        if (api.prepareView) api.prepareView(v);
        v.setAttribute('data-cms-view-attrs', names.join(' '));
        applied.push({ id: op.id, attrs: names });
      } else if (op.op === 'insert') {
        const ref = op.before ? api.viewOf(op.before) : null;
        for (const n of parse(doc, v, op.html)) v.insertBefore(n, ref && ref.parentNode === v ? ref : null);
      } else if (op.op === 'replace') {
        const n = parse(doc, v.parentNode || v, op.html).find(x => x.nodeType === 1);
        if (!n) continue;
        n.setAttribute('data-cms-view-orig', '');
        v.replaceWith(n);
        if (api.prepareView) api.prepareView(n);
      }
    }
    for (const n of doc.querySelectorAll('[data-cms-view-only]')) if (api.prepareView) api.prepareView(n);
    scheme(doc, r.scheme);
    if (selId && api.selected && !api.selected.isConnected) api.select(api.viewOf(selId));
  }
  // Nodes from HTML, parsed where they go: inside an <svg> they are made as SVG (the logo's <image>).
  function parse(doc, parent, html) {
    if (parent.namespaceURI === SVG) { const g = doc.createElementNS(SVG, 'g'); g.innerHTML = html; return [...g.childNodes]; }
    const t = doc.createElement('template'); t.innerHTML = html; return [...doc.importNode(t.content, true).childNodes];
  }

  api.on('load', () => { lastSent = ''; applied = []; refresh(); });
  api.on('change', () => { clearTimeout(timer); timer = setTimeout(refresh, 700); });
}
