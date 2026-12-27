// Editor: facts on the page (features/facts.py). They are put in from the text toolbar; a click on one says which it is,
// and can turn it back into ordinary words.
import { FACT, changed, factBox, lockFacts } from '../facts.js';

export default function setup(api) {
  const { popMenu, fail, toast } = api.ui;
  let facts = null;
  const load = async () => (facts = (await api.ui.api('facts')).facts);

  // Undo can bring back a value from before a fact changed: show what the server keeps (it fills facts in on every save).
  const dress = () => {
    if (!api.doc) return;
    lockFacts(api.doc);
    for (const f of facts || []) for (const root of [api.doc, api.src]) root.querySelectorAll(`[data-cms-fact="${CSS.escape(f.id)}"]`).forEach(x => { if (!x.childElementCount && x.textContent !== f.value) x.textContent = f.value; });
  };

  function plain(el) {
    const host = el.parentElement;
    const change = () => el.replaceWith(...el.childNodes);
    try { api.editText(host, change); toast('Now ordinary words: it no longer follows the fact', 'ok'); } catch (err) { fail(err); }
  }

  async function menu(el) {
    const id = el.getAttribute('data-cms-fact');
    const f = (await load()).find(x => x.id === id);
    const fr = api.frame.getBoundingClientRect(), r = el.getBoundingClientRect();
    popMenu({ getBoundingClientRect: () => new DOMRect(fr.left + r.left, fr.top + r.top, r.width, r.height), focus() {} }, [
      ...(f && api.can('facts.manage') ? [{ label: `Change “${f.name}” everywhere…`, onClick: async () => {
        const done = await factBox(f);
        if (!done) return;
        facts = facts.map(x => (x.id === id ? done.fact : x));
        dress();                                             // the draft on the server already has the new value
        toast(changed(done), 'ok');
      } }] : []),
      { label: f ? 'Turn into plain text' : 'This fact was deleted: turn into plain text', onClick: () => plain(el) },
      '-',
      { label: 'Open Facts', onClick: () => window.open('/admin/facts', '_blank', 'noopener') },
    ]);
  }

  api.on('load', doc => {
    dress();
    doc.addEventListener('click', e => {
      const el = e.target.closest && e.target.closest(FACT);
      if (!el || !api.can('pages.edit') || el.closest('[data-cms-lock], [data-cms-button]')) return;
      e.preventDefault();
      menu(el).catch(fail);
    });
  });
  api.on('change', () => setTimeout(dress, 0));
}
