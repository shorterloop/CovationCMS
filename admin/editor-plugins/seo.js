// "Checks" in the page editor: what search engines and AI assistants will find wrong with this page, as it is now
// (unsaved changes included), how quotable it is, and its AI summary. Click an issue to select the element.
export default function setup(api) {
  const { esc, h, toast, fail } = api.ui;
  let timer = null, last = null;

  const panel = api.addPanel({
    id: 'checks', label: 'Checks', title: 'Search and AI checks', width: 380,
    render: body => { if (!body.dataset.ready) draw(body); run(body); },
  });
  // Plugins are set up before the editor knows who is signed in: show the button once it does.
  const btn = document.getElementById('checksBtn');
  btn.hidden = true;
  api.on('load', () => { btn.hidden = !api.can('seo.manage'); });
  api.on('change', () => { clearTimeout(timer); if (panel.isOpen()) timer = setTimeout(() => run(document.querySelector('#checksPanel .ed__panel-body')), 1500); });

  function draw(body) {
    body.dataset.ready = '1';
    body.innerHTML = `<div class="seo-ed__score" data-score></div>
      <div data-issues></div>
      <h3>How AI assistants read it</h3><div data-answer></div>
      <h3>AI summary</h3>
      <p class="hint">Two sentences on what this page answers. Goes into llms.txt, and is the description when there is none.</p>
      <textarea class="input seo-ed__summary" rows="4" maxlength="600" data-summary></textarea>
      <div class="row seo-ed__save"><button class="btn btn-sm btn-primary" data-save>Save summary</button><span class="hint" data-count></span></div>`;
    const ta = body.querySelector('[data-summary]');
    ta.oninput = () => { body.querySelector('[data-count]').textContent = `${ta.value.length} characters`; };
    body.querySelector('[data-save]').onclick = async () => {
      try {
        await api.ui.api('seo/page', { method: 'POST', json: { path: api.page, summary: ta.value, type: (last && last.page.type) || '', jsonld: (last && last.page.jsonld) || '' } });
        toast('Summary saved. It is used from the next publish.', 'ok');
        run(body);
      } catch (err) { fail(err); }
    };
  }

  async function run(body) {
    if (!body || !api.src) return;
    let res;
    try { res = await api.ui.api('seo/analyze', { method: 'POST', json: { path: api.page, html: api.src.documentElement.outerHTML } }); }
    catch (err) { body.querySelector('[data-issues]').innerHTML = `<p class="error">${esc(err.message)}</p>`; return; }
    last = res;
    const ta = body.querySelector('[data-summary]');
    if (document.activeElement !== ta) { ta.value = res.page.summary || ''; ta.oninput(); }
    const errors = res.issues.filter(i => i.severity === 'error').length, warns = res.issues.filter(i => i.severity === 'warn').length;
    body.querySelector('[data-score]').innerHTML = `
      <div class="seo-ed__num seo-score--${res.answer.score >= 70 ? 'ok' : res.answer.score >= 40 ? 'warn' : 'bad'}">${res.answer.score}</div>
      <div><strong>Answer readiness</strong><div class="hint">${errors} problem${errors === 1 ? '' : 's'}, ${warns} warning${warns === 1 ? '' : 's'}</div></div>`;
    const list = body.querySelector('[data-issues]');
    list.innerHTML = res.issues.length ? '' : '<p class="hint">Nothing to fix on this page.</p>';
    for (const i of res.issues) {
      const row = h(`<button type="button" class="seo-issue seo-issue--${i.severity}" ${i.cms == null ? 'disabled' : ''}>
        <span class="seo-issue__dot" aria-hidden="true"></span><span>${esc(i.message)}${i.fix ? `<span class="hint"> ${esc(i.fix)}</span>` : ''}</span></button>`);
      if (i.cms != null) {
        row.title = 'Select it on the page';
        row.onclick = () => {
          const el = api.viewOf(i.cms);
          if (!el) return toast('It is no longer on the page');
          el.scrollIntoView({ block: 'center', behavior: 'smooth' });
          api.select(api.blockOf(el) || el);
        };
      }
      list.append(row);
    }
    const a = res.answer;
    body.querySelector('[data-answer]').innerHTML = `<p class="hint">${a.questions ? `${a.answered} of ${a.questions} question headings have a short answer right under them.` : 'No question headings yet.'}</p>
      ${a.suggestions.map(s => `<div class="seo-tip"><strong>${esc(s.title)}</strong><span class="hint">${esc(s.text)}</span></div>`).join('') || '<p class="hint">Well set up for answers.</p>'}`;
  }
}
