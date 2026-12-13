// Editor: Add › Forms and Add › FAQ, and a "Form" / "FAQ" button on the toolbar of a form or FAQ on the page.
// Forms and FAQs are drawn from their saved versions at every publish, so their insides are not typed into here:
// they are changed in Forms and FAQs in the admin.
import { beforeTheme } from '../design/themekit.js';

export default function setup(api) {
  const { esc, h, fail, toast, popMenu } = api.ui;
  let assets = null, formsData = null, faqData = null;
  const loadAssets = async () => (assets ||= await api.ui.api('forms/assets'));
  const loadForms = async (fresh) => (formsData = (!fresh && formsData) || await api.ui.api('forms'));
  const loadFaq = async (fresh) => (faqData = (!fresh && faqData) || await api.ui.api('faq'));
  const can = p => api.can(p);

  // The page in the editor gets the CSS of forms and FAQs (the view only: it is added at publish, not saved in the page).
  async function dressView() {
    const doc = api.doc;
    if (!doc) return;
    if (doc.querySelector('[data-cms-form], [data-cms-faq]') && !doc.getElementById('cms-fx-view')) {
      try {
        const a = await loadAssets();
        if (!doc.getElementById('cms-fx-view')) beforeTheme(doc, Object.assign(doc.createElement('style'), { id: 'cms-fx-view', textContent: a.forms + (a.faq || '') }));
      } catch (e) { /* the page still works without it */ }
    }
    await drawBlocks(doc);
    lockBlocks();
  }
  // The saved page may hold an older drawing of a form or FAQ: show the current one (view only; publish redraws the saved copy anyway).
  const drawn = new WeakSet();
  async function drawBlocks(doc) {
    const blocks = [...doc.querySelectorAll('[data-cms-form], [data-cms-faq]')].filter(el => !drawn.has(el));
    await Promise.all(blocks.map(async el => {
      drawn.add(el);
      const kind = el.hasAttribute('data-cms-form') ? 'forms' : 'faq';
      const id = el.getAttribute(kind === 'forms' ? 'data-cms-form' : 'data-cms-faq');
      try {
        const r = await api.ui.api(`${kind}/render?id=${encodeURIComponent(id)}&design=${encodeURIComponent(el.getAttribute('data-design') || '')}`);
        const t = doc.createElement('template');
        t.innerHTML = r.html;
        const fresh = t.content.firstElementChild;
        if (!fresh || !el.isConnected) return;
        for (const a of fresh.attributes) if (!a.name.startsWith('data-cms-')) el.setAttribute(a.name, a.value);
        el.innerHTML = fresh.innerHTML;
      } catch (e) { /* a deleted form keeps what the page holds */ }
    }));
  }
  function lockBlocks() {
    const doc = api.doc;
    if (!doc) return;
    doc.querySelectorAll('[data-cms-form] [contenteditable], [data-cms-faq] [contenteditable]').forEach(el => el.removeAttribute('contenteditable'));
    doc.querySelectorAll('[data-cms-form] [data-cms-button], [data-cms-faq] [data-cms-button]').forEach(el => el.removeAttribute('data-cms-button'));
  }
  api.on('load', dressView);
  api.on('change', () => setTimeout(dressView, 0));

  function thumbFor(html, css, name, onPick) {
    const b = h(`<button type="button" class="fx-ed-thumb"><span class="fx-ed-thumb__frame"><iframe tabindex="-1" aria-hidden="true" loading="lazy"></iframe></span>
      <span class="fx-ed-thumb__name">${esc(name)}</span></button>`);
    b.querySelector('iframe').srcdoc = `<!doctype html><html><head><meta charset="utf-8"><base href="${api.prefix}"><style>${css}</style>${api.stylesHead}
      <style>body{margin:0;padding:10px 0;background:#fff;overflow:hidden}</style></head><body>${html}</body></html>`;
    b.onclick = onPick;
    return b;
  }

  async function insertBlock(kind, id, design) {
    try {
      const r = await api.ui.api(`${kind}/render?id=${encodeURIComponent(id)}&design=${encodeURIComponent(design)}`);
      api.insertHTML(r.html);
      setTimeout(dressView, 0);
      toast(kind === 'forms' ? 'Form added. Change its fields in Forms.' : 'FAQ added. Change its questions in FAQs.', 'ok');
    } catch (err) { fail(err); }
  }

  async function pickerTab(body, kind) {
    body.innerHTML = '<p class="hint">Loading…</p>';
    try {
      const [data, a] = await Promise.all([kind === 'forms' ? loadForms(true) : loadFaq(true), loadAssets()]);
      const list = kind === 'forms' ? data.forms : data.sets;
      const css = kind === 'forms' ? a.forms : a.faq;
      body.innerHTML = '';
      const manage = kind === 'forms' ? can('forms.manage') : can('faq.manage');
      const where = kind === 'forms' ? 'forms' : 'faqs';
      if (!list.length) {
        body.append(h(`<div class="empty"><strong>No ${kind === 'forms' ? 'forms' : 'FAQs'} yet</strong>
          ${manage ? `<a href="/admin/${where}" target="_blank" rel="noopener">Make one in ${kind === 'forms' ? 'Forms' : 'FAQs'}</a>, then come back.` : 'Ask someone who can make them.'}</div>`));
        return;
      }
      const sel = h(`<div class="field"><label for="fx-pick">${kind === 'forms' ? 'Form' : 'FAQ'}</label><select id="fx-pick" class="input">
        ${list.map(x => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join('')}</select></div>`);
      const grid = h('<div class="fx-ed-pick"></div>');
      const draw = async () => {
        const id = sel.querySelector('select').value;
        grid.innerHTML = '<p class="hint">Pick a design to add it below the selected block.</p>';
        const item = list.find(x => x.id === id);
        const order = [item.design, ...data.designs.map(d => d.id).filter(d => d !== item.design)];
        for (const did of order) {
          const d = data.designs.find(x => x.id === did);
          const r = await api.ui.api(`${kind}/render?id=${encodeURIComponent(id)}&design=${did}`).catch(() => null);
          if (!r || sel.querySelector('select').value !== id) return;
          grid.append(thumbFor(r.html, css, d.name + (did === item.design ? ' (its usual design)' : ''), () => insertBlock(kind, id, did)));
        }
      };
      sel.querySelector('select').onchange = draw;
      body.append(sel, grid, h(`<p class="hint fx-gap"><a href="/admin/${where}" target="_blank" rel="noopener">Open ${kind === 'forms' ? 'Forms' : 'FAQs'}</a> to change ${kind === 'forms' ? 'fields and emails' : 'questions'}.</p>`));
      draw();
    } catch (err) { body.innerHTML = `<p class="error">${esc(err.message)}</p>`; }
  }

  api.addAddTab({ id: 'cms-forms', label: 'Forms', render: body => pickerTab(body, 'forms') });
  api.addAddTab({ id: 'cms-faq', label: 'FAQ', render: body => pickerTab(body, 'faq') });

  const blockOf = (sel, attr) => sel && sel.closest(`[${attr}]`);
  async function blockMenu(sel, kind) {
    const attr = kind === 'forms' ? 'data-cms-form' : 'data-cms-faq';
    const block = blockOf(sel, attr);
    if (!block) return;
    const id = block.getAttribute(attr);
    const data = kind === 'forms' ? await loadForms() : await loadFaq();
    const bar = api.doc.querySelector('cms-ui')?.shadowRoot?.querySelector(`[data-act="cms-${kind}-menu"]`);
    const fr = document.getElementById('frame').getBoundingClientRect(), r = bar ? bar.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
    const anchor = { getBoundingClientRect: () => new DOMRect(fr.left + r.left, fr.top + r.top, r.width, r.height), focus() {} };
    const cur = block.getAttribute('data-design');
    popMenu(anchor, [
      ...data.designs.map(d => ({ label: (d.id === cur ? '✓ ' : '') + d.name, onClick: async () => {
        try {
          const res = await api.ui.api(`${kind}/render?id=${encodeURIComponent(id)}&design=${d.id}`);
          api.replaceBlock(block, res.html);
          setTimeout(dressView, 0);
        } catch (err) { fail(err); }
      } })),
      '-',
      { label: kind === 'forms' ? 'Edit the form…' : 'Edit the questions…', onClick: () => window.open(`/admin/${kind === 'forms' ? 'forms' : 'faqs'}?id=${encodeURIComponent(id)}`, '_blank', 'noopener') },
    ]);
  }
  api.addToolbarButton({ id: 'cms-forms-menu', label: 'Form ▾', title: 'Design of this form, or edit it', when: s => !!blockOf(s, 'data-cms-form'), onClick: s => blockMenu(s, 'forms') });
  api.addToolbarButton({ id: 'cms-faq-menu', label: 'FAQ ▾', title: 'Design of this FAQ, or edit it', when: s => !!blockOf(s, 'data-cms-faq'), onClick: s => blockMenu(s, 'faq') });
}
