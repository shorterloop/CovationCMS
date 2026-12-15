// Editor: spelling and grammar while editing the page in place, and a "Spelling and grammar" panel that lists
// every problem on the page with fixes and Go to. Underlines use the CSS Custom Highlight API, so the page's DOM
// (and so the saved HTML) is never touched.
import { attachGrammar, startGrammar, onGrammarSettings, grammarSettings, setGrammarUser } from '../grammar/index.js';
import { settingsBox, issueList } from '../grammar/ui.js';

export default function setup(api) {
  const { h, esc } = api.ui;
  let att = null, aiOk = false;
  setGrammarUser(api.me && api.me.user);
  attachGrammar(document.body);                     // the editor's own fields: SEO title and description, alt text, …
  api.ui.api('ai/status').then(s => { aiOk = !!s.configured && api.can('ai.use'); }).catch(() => {});

  const panel = api.addPanel({
    id: 'grammar', label: 'Spelling', title: 'Spelling and grammar', width: 360,
    html: 'Spelling<span class="cms-gr-count" hidden></span>',
    render: draw,
  });
  const btn = document.getElementById('grammarBtn');
  btn.title = 'Spelling and grammar on this page';

  let body = null, loading = false;
  async function draw(b) {
    body = b;
    const s = grammarSettings();
    if (s.on && att && !att.ready && !loading) {
      loading = true;
      b.innerHTML = '<p class="hint">Loading the checker…</p>';
      try { await startGrammar(); await att.recheck(); } catch (err) { b.innerHTML = `<p class="error">${esc(err.message)}</p>`; loading = false; return; }
      loading = false;
    }
    paint();
  }
  function paint() {
    if (!body || !panel.isOpen()) return;
    const keepOpen = body.querySelector('details') && body.querySelector('details').open;
    const scroll = body.scrollTop;
    const s = grammarSettings();
    body.innerHTML = '';
    const wrap = h('<div class="cms-gr-panel"></div>');
    if (!s.on) {
      wrap.append(h('<p class="cms-gr-panel__sum">Checking is off.</p>'));
    } else if (att) {
      const { list, count, shown } = issueList(att, { ai: aiOk });
      wrap.append(h(`<div class="cms-gr-panel__bar"><p class="cms-gr-panel__sum">${count ? `${count} problem${count === 1 ? '' : 's'} on this page${shown < count ? `, the first ${shown} shown` : ''}` : 'No problems found on this page.'}</p>
        <button class="btn btn-sm btn-ghost row-end" data-recheck>Check again</button></div>`));
      wrap.querySelector('[data-recheck]').onclick = () => att.recheck();
      if (count) wrap.append(list);
    }
    const more = h(`<details${keepOpen || !s.on ? ' open' : ''}><summary>Settings</summary></details>`);
    more.append(settingsBox({ compact: true }));
    wrap.append(more);
    wrap.append(h('<p class="hint">Checked in your browser by Harper; your writing is never sent anywhere. English only.</p>'));
    body.append(wrap);
    body.scrollTop = scroll;
  }
  function update() {
    const n = att && grammarSettings().on ? att.issues().length : 0;
    const c = btn.querySelector('.cms-gr-count');
    c.hidden = !n;
    c.textContent = n > 99 ? '99+' : String(n);
    btn.title = n ? `${n} spelling and grammar problem${n === 1 ? '' : 's'} on this page` : 'Spelling and grammar on this page';
    if (panel.isOpen() && !(body && body.contains(document.activeElement) && document.activeElement.tagName === 'SELECT')) paint();
  }
  onGrammarSettings(() => { update(); });

  api.on('load', doc => {
    if (att) att.detach();
    att = attachGrammar(doc.body, { doc });
    att.onUpdate(update);
    update();
    if (panel.isOpen()) draw(body);
  });
}
