// The full-screen editor for a post, resource or glossary term.
import { api, esc, h, toast, fail, modal, confirmBox, formBox, popMenu, copyText, slugify, ago, when, go, editUrl } from '../common.js';
import { pickMedia } from '../media.js';
import { COLL, STATUS, statusBadge, meta, toLocalInput, fromLocalInput, previewSrc, askAI, aiReady } from './shared.js';
import { audienceBox, clearToPublish } from '../guidelines.js';
import { limits, lengthOf } from '../limits.js';
import { richEditor } from './rich.js';
import { writingEditor } from './koenig.js';
import { publishBox } from './manage.js';
import { optimizeBox } from '../seo-optimize.js';

const AUTOSAVE_MS = 3000;

export async function openEditor(coll, id, onClose = () => {}) {
  document.querySelectorAll('.be').forEach(e => e.remove());
  const C = COLL[coll];
  const m = await meta(true).catch(fail);
  if (!m) return;
  const P = m.perms;
  let data = id ? await api(`blog/item?coll=${coll}&id=${encodeURIComponent(id)}`).catch(fail) : null;
  if (id && !data) return;
  let item = data ? data.item : { status: 'draft', title: '', slug: '', excerpt: '', body: '', definition: '', cover: '', coverAlt: '', categories: [], tags: [],
    authors: [], featured: false, publishAt: '', type: 'guide', link: '', cta: '', reviewNote: '', seo: { title: '', description: '', canonical: '', ogImage: '', noindex: false, keywords: '' } };
  if (!id && coll === 'posts') {
    const mine = m.authors.find(a => a.login === m.login);
    if (mine) item.authors = [mine.slug];
  }
  let url = data ? data.url : '';
  const canEdit = !id || (data && data.canEdit);
  // A post that came with the theme as a page keeps that page: its address is changed in Pages, and a page made of many
  // different sections keeps its text in the page editor. Title, summary, picture, date and the rest are changed here.
  const page = item.page || '', onPage = !!page && !item.pageBody;
  const base = page && url ? url.replace(/[^/]*\/?$/, '') : `/${m.settings.bases[coll]}/`;
  const section = C.section;
  // Addresses: /admin/blog/new, /admin/blog/edit/<id> (and the same under resources and glossary); closing goes to the list.
  const listPath = `/admin/${section}`;
  const editPath = i => `${listPath}/${i ? 'edit/' + encodeURIComponent(i) : 'new'}`;
  if (location.pathname !== editPath(id)) history.replaceState(null, '', editPath(id));

  const el = h(`<div class="be" role="dialog" aria-modal="true" aria-label="${esc(C.One)} editor">
    <header class="be__bar">
      <button class="btn btn-ghost btn-sm" data-close>← ${esc(C.label)}</button>
      <span class="be__status"></span><span class="hint be__saved" role="status" aria-live="polite"></span>
      <span class="grow"></span>
      <span class="hint be__words" aria-live="off"></span>
      <button class="btn btn-sm be__ai" data-ai hidden>✦ AI</button>
      <button class="btn btn-sm" data-preview>Preview</button>
      <button class="btn btn-sm" data-secondary hidden></button>
      <button class="btn btn-sm btn-primary" data-primary></button>
      <button class="btn btn-sm btn-ghost be__icon" data-side aria-label="Settings" title="Settings" aria-pressed="false"><svg viewBox="0 0 20 20" aria-hidden="true"><rect x="2.5" y="3.5" width="15" height="13" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M12.5 3.5v13" stroke="currentColor" stroke-width="1.5"/></svg></button>
      <button class="btn btn-sm btn-ghost" data-menu aria-label="More">•••</button>
    </header>
    <div class="be__notice" hidden></div>
    <div class="be__main">
      <div class="be__doc"><div class="be__paper"><div class="be__head">
        ${coll === 'resources' ? '<span class="be__kicker" data-kicker></span>' : ''}
        <textarea class="be__title" rows="1" placeholder="${coll === 'glossary' ? 'Term' : 'Title'}" aria-label="Title"></textarea>
        ${coll === 'glossary' ? '<label class="be__label">Definition <span class="hint">One or two sentences: what search engines and the A to Z list show.</span></label><div class="be__def"></div><label class="be__label">Explanation</label>'
          : `<textarea class="be__excerpt" rows="2" placeholder="A short summary: shown on cards, in feeds and as the intro" aria-label="Summary"></textarea>`}
        </div><div class="be__body"></div>
      </div></div>
      <aside class="be__side">
        <div class="tabs be__tabs" role="tablist"><button class="tab on" data-tab="settings">${canEdit ? 'Details' : C.One}</button><button class="tab" data-tab="seo">SEO</button><button class="tab" data-tab="versions">Versions</button></div>
        <div class="be__pane" data-pane="settings"></div>
        <div class="be__pane" data-pane="seo" hidden></div>
        <div class="be__pane" data-pane="versions" hidden></div>
      </aside>
    </div>
  </div>`);
  document.body.append(el);
  document.body.classList.add('be-open');
  const $ = s => el.querySelector(s);
  const title = $('.be__title'), excerpt = $('.be__excerpt');
  let dirty = false, saving = false, timer = null, closed = false;

  // The body is the writing editor (koenig.js); people who can only read it get the simple editor, read-only.
  const bodyPlaceholder = coll === 'glossary' ? 'Explain the term: what it is, why it matters, an example…' : 'Begin writing…';
  const words = $('.be__words');
  const body = canEdit
    ? writingEditor({ html: item.body, doc: item.bodyDoc, source: data && data.bodyHtml, onChange: () => touch(), placeholder: bodyPlaceholder,
      onWords: n => { words.textContent = n ? `${n.toLocaleString()} word${n === 1 ? '' : 's'}` : ''; } })
    : richEditor({ html: item.body, placeholder: bodyPlaceholder, onChange: () => touch() });
  $('.be__body').append(onPage ? h(`<div class="be__onpage"><strong>The text is edited on the page</strong>
    <p>This ${C.one} is a page of the theme with its own layout, so its text stays in the page editor. The title, summary, picture, date, categories and search texts are changed here, and the page follows.</p>
    <a class="btn btn-primary btn-sm" href="${esc(editUrl(page))}">Edit the text on the page</a></div>`) : body.el);

  // The settings panel opens beside the text on wide screens; Focus hides everything but the writing.
  const sideBtn = $('[data-side]');
  const setSide = on => { el.classList.toggle('be--side', on); sideBtn.setAttribute('aria-pressed', String(on)); };
  setSide(innerWidth >= 1100);
  sideBtn.onclick = () => setSide(!el.classList.contains('be--side'));
  const setFocus = on => { el.classList.toggle('be--focus', on); if (on) setSide(false); };
  let def = null;
  if (coll === 'glossary') {
    // The same writing editor as the body (Koenig), compact; people who can only read it get the simple editor.
    def = canEdit
      ? writingEditor({ html: item.definition, placeholder: 'A short definition', onChange: () => touch(), checkGrammar: false })
      : richEditor({ html: item.definition, placeholder: 'A short definition', onChange: () => touch(), minHeight: 70 });
    def.el.classList.add(canEdit ? 'kg--small' : 'rte--small');
    $('.be__def').append(def.el);
  }
  title.value = item.title || '';
  if (excerpt) excerpt.value = item.excerpt || '';
  const grow = t => { t.style.height = 'auto'; t.style.height = t.scrollHeight + 'px'; };
  [title, excerpt].filter(Boolean).forEach(t => { t.addEventListener('input', () => { grow(t); touch(); }); setTimeout(() => grow(t)); });
  // Words counted against the length limits (Guidelines): the title, and the summary where the CMS shows it as the intro.
  limits().then(parts => {
    for (const [t, id] of [[title, onPage ? 'headline' : 'title'], [onPage ? null : excerpt, 'intro']]) {
      const part = t && parts.find(p => p.id === id);
      if (!part) continue;
      const note = h('<div class="be__len hint" aria-live="off"></div>');
      const show = () => { const l = lengthOf(t.value, part); note.textContent = t.value.trim() ? l.text : ''; note.classList.toggle('off', l.off); };
      t.after(note);
      t.addEventListener('input', show);
      show();
    }
  });
  title.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); (excerpt || body).focus(); } });

  // ---- settings pane
  const S = $('[data-pane=settings]');
  S.innerHTML = `
    <section class="be__group"><h3>Publishing</h3>
      <div class="be__state"></div>
      <div class="field"><label for="be-when">${coll === 'posts' ? 'Publish date' : 'Date'}</label><input id="be-when" type="datetime-local" class="input" data-k="publishAt">
        <span class="hint">Empty: when you publish. A later time schedules it${m.settings.autoPublish ? ', and it goes to the site by itself then' : ''}.</span></div>
      ${!P['blog.publish'] ? `<div class="field"><label for="be-note">Note for the editor</label><textarea id="be-note" class="input" rows="2" data-k="reviewNote" placeholder="Anything the reviewer should know"></textarea></div>` : ''}
    </section>
    <section class="be__group"><h3>Address</h3>
      <div class="field"><div class="be__slug"><span class="hint mono">${esc(base)}</span><input class="input mono" data-k="slug" aria-label="Address" placeholder="made-from-the-title"><span class="hint mono">/</span></div>
        <span class="hint be__url"></span>${page ? `<span class="hint">A page of the theme. Change its address in <a href="/admin/pages">Pages</a>, or <a href="${esc(editUrl(page))}">open it in the page editor</a>.</span>` : ''}</div>
    </section>
    ${coll === 'resources' ? `<section class="be__group"><h3>Resource</h3>
      <div class="field"><label for="be-type">Type</label><select id="be-type" class="input" data-k="type">${Object.entries(m.resourceTypes).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join('')}</select></div>
      <div class="field"><label for="be-link">File or link</label><div class="row"><input id="be-link" class="input grow" data-k="link" placeholder="/media/guide.pdf or https://…"><button class="btn btn-sm" type="button" data-pick-file>Choose file</button></div></div>
      <div class="field"><label for="be-cta">Button text</label><input id="be-cta" class="input" data-k="cta" placeholder="Download the guide"></div>
      <div class="field"><label for="be-gate">Before the download</label>${Object.keys(m.forms || {}).length ? `<select id="be-gate" class="input" data-k="gate"><option value="">Open it straight away</option>${Object.entries(m.forms).map(([k, v]) => `<option value="${esc(k)}">Ask with the form: ${esc(v)}</option>`).join('')}</select>
        <span class="hint">With a form, the file stays off the published site: once the form is sent, the page shows a personal link that works for 24 hours. A link to another site is only kept off the page.</span>
        <div class="notice notice-warn be__gatewarn" role="status" hidden></div>` : '<span class="hint">To ask for details before the download, make a form in Forms first.</span>'}</div>
      <label class="check"><input type="checkbox" data-k="featured"> Featured resource</label><span class="hint">Shown at the top of the resources home page.</span></section>` : ''}
    <section class="be__group"><h3>${coll === 'glossary' ? 'Picture (optional)' : 'Cover picture'}</h3>
      <div class="be__cover"></div>
      <div class="field"><label for="be-alt">What the picture shows</label><input id="be-alt" class="input" data-k="coverAlt" placeholder="Describe it for people who cannot see it"></div>
    </section>
    ${coll === 'posts' || coll === 'resources' ? `<section class="be__group"><h3>Categories</h3>
      <div class="field"><label for="be-maincat">Main category</label><select id="be-maincat" class="input be__maincat"></select><span class="hint">Shown on its card and in its breadcrumbs.</span></div>
      <span class="label be__alsolabel">Also in</span><div class="be__cats"></div>
      <div class="row be__addcat"><input class="input grow" placeholder="New category" aria-label="New category"><button class="btn btn-sm" type="button">Add</button></div>
      <details class="be__why"><summary class="hint">Categories or tags?</summary><p class="hint">A category is a section with its own page, description and feed; an item has one main category and can be in a few more. Tags are loose keywords: many per item, each with a plain list page.</p></details></section>` : ''}
    ${coll === 'posts' ? `<section class="be__group"><h3>Tags</h3><div class="be__tags"><input class="input be__taginput" placeholder="Type a tag and press Enter" list="be-taglist" aria-label="Add a tag"></div>
      <datalist id="be-taglist">${m.tags.map(t => `<option value="${esc(t)}">`).join('')}</datalist></section>
    <section class="be__group"><h3>Authors</h3><div class="be__authors"></div>${P['blog.manage'] ? '<button class="link hint" type="button" data-authors>Edit author profiles</button>' : ''}</section>
    <section class="be__group"><label class="check"><input type="checkbox" data-k="featured"> Featured post</label><span class="hint">Shown first in the magazine layout.</span></section>` : ''}
  `;
  const field = k => S.querySelector(`[data-k="${k}"]`);
  for (const k of ['slug', 'coverAlt', 'type', 'link', 'cta', 'gate', 'reviewNote']) if (field(k)) field(k).value = item[k] || '';
  field('publishAt').value = toLocalInput(item.publishAt);
  if (field('featured')) field('featured').checked = !!item.featured;
  S.addEventListener('input', () => touch());
  S.addEventListener('change', () => touch());
  let slugEdited = !!item.slug;
  if (page) field('slug').readOnly = true;
  field('slug').addEventListener('input', () => { slugEdited = true; });
  title.addEventListener('input', () => { if (!slugEdited && !(item.status === 'published')) field('slug').value = slugify(title.value).slice(0, 120); });

  const cover = S.querySelector('.be__cover');
  const drawCover = () => {
    cover.innerHTML = item.cover ? `<img src="${esc(previewSrc(item.cover))}" alt=""><div class="row"><button class="btn btn-sm" type="button" data-c="pick">Change</button><button class="btn btn-sm btn-ghost" type="button" data-c="none">Remove</button></div>`
      : '<button class="be__drop" type="button" data-c="pick">Choose a picture</button>';
  };
  cover.addEventListener('click', async e => {
    const b = e.target.closest('[data-c]');
    if (!b) return;
    if (b.dataset.c === 'none') { item.cover = ''; drawCover(); touch(); return; }
    const it = await pickMedia({ kind: 'image', title: 'Choose a cover picture' });
    if (it) { item.cover = it.url; drawCover(); touch(); }
  });
  drawCover();
  const pf = S.querySelector('[data-pick-file]');
  if (pf) pf.onclick = async () => { const it = await pickMedia({ title: 'Choose the file' }); if (it) { field('link').value = it.url; touch(); checkGate(); } };
  // a gated file leaves the published site: say which other pages link straight to it, before they break
  const gw = S.querySelector('.be__gatewarn');
  let gwSeq = 0, gwTimer = 0;
  function checkGate() {
    if (!gw) return;
    clearTimeout(gwTimer);
    gwTimer = setTimeout(async () => {
      const seq = ++gwSeq, link = (field('link').value || '').trim(), gated = field('gate') && field('gate').value;
      if (!gated || !link.startsWith('/') || link.startsWith('//')) { gw.hidden = true; return; }
      const r = await api(`blog/gate-links?id=${encodeURIComponent(item.id || '')}&link=${encodeURIComponent(link)}`).catch(() => null);
      if (seq !== gwSeq) return;
      if (!r || !r.total) { gw.hidden = true; gw.textContent = ''; return; }
      const more = r.total - r.places.length;
      gw.innerHTML = `<strong>${r.total === 1 ? 'Another place links' : `${r.total} other places link`} straight to this file.</strong>
        Once it asks for the form, the file is taken off the published site and ${r.total === 1 ? 'that link stops' : 'those links stop'} working:
        <ul class="be__gatelist">${r.places.map(p => `<li>${p.kind === 'page' ? 'Page' : p.kind[0].toUpperCase() + p.kind.slice(1)}: ${esc(p.title)}${p.url ? ` <span class="mono">${esc(p.url)}</span>` : ''}${p.picture ? ' (as its picture)' : ''}${p.status !== 'published' ? ' (not published)' : ''}</li>`).join('')}${more > 0 ? `<li>and ${more} more</li>` : ''}</ul>
        Point those links to this resource's page instead, so people fill in the form first.${r.places.some(p => p.picture) ? ' Give those pictures another file.' : ''}`;
      gw.hidden = false;
    }, 300);
  }
  if (field('link')) field('link').addEventListener('input', checkGate);
  if (field('gate')) field('gate').addEventListener('change', checkGate);
  checkGate();

  if (coll === 'posts' || coll === 'resources') {
    // categories: one main (the first in the list) and any number of extras
    const catList = coll === 'posts' ? m.categories : m.resourceCategories;
    const cats = S.querySelector('.be__cats'), main_ = S.querySelector('.be__maincat');
    if (!id && !item.categories.length && catList.some(c => c.slug === 'uncategorised')) item.categories = ['uncategorised'];
    const drawCats = () => {
      main_.innerHTML = `<option value="">None</option>` + catList.map(c => `<option value="${esc(c.slug)}">${esc(c.name)}</option>`).join('');
      main_.value = item.categories[0] || '';
      const extra = catList.filter(c => c.slug !== item.categories[0]);
      cats.innerHTML = extra.length ? extra.map(c => `<label class="check"><input type="checkbox" value="${esc(c.slug)}" ${item.categories.includes(c.slug) ? 'checked' : ''}> ${esc(c.name)}</label>`).join('')
        : '<span class="hint">No other categories yet.</span>';
    };
    drawCats();
    main_.addEventListener('change', () => { item.categories = [main_.value, ...item.categories.filter(x => x !== main_.value)].filter(Boolean); if (!main_.value) item.categories = []; drawCats(); });
    cats.addEventListener('change', () => { item.categories = [item.categories[0], ...[...cats.querySelectorAll('input:checked')].map(i => i.value)].filter(Boolean); if (!item.categories.length) drawCats(); });
    const addc = S.querySelector('.be__addcat');
    const addCat = async () => {
      const inp = addc.querySelector('input');
      if (!inp.value.trim()) return;
      try {
        const c = await api('blog/category', { method: 'POST', json: { coll, name: inp.value.trim() } });
        if (!catList.some(x => x.slug === c.slug)) catList.push({ ...c, count: 0 });
        if (!item.categories.includes(c.slug)) item.categories.push(c.slug);
        inp.value = ''; drawCats(); touch();
      } catch (err) { fail(err); }
    };
    addc.querySelector('button').onclick = addCat;
    addc.querySelector('input').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); addCat(); } });
  }
  if (coll === 'posts') {
    const tagsBox = S.querySelector('.be__tags'), tagIn = S.querySelector('.be__taginput');
    const drawTags = () => {
      tagsBox.querySelectorAll('.be__tag').forEach(t => t.remove());
      for (const t of item.tags) {
        const chip = h(`<span class="be__tag">#${esc(t)}<button type="button" aria-label="Remove ${esc(t)}">×</button></span>`);
        chip.querySelector('button').onclick = () => { item.tags = item.tags.filter(x => x !== t); drawTags(); touch(); };
        tagsBox.insertBefore(chip, tagIn);
      }
    };
    tagIn.addEventListener('keydown', e => {
      if ((e.key === 'Enter' || e.key === ',') && tagIn.value.trim()) {
        e.preventDefault();
        const t = tagIn.value.trim().replace(/^#/, '');
        if (!item.tags.some(x => x.toLowerCase() === t.toLowerCase())) item.tags.push(t);
        tagIn.value = ''; drawTags(); touch();
      } else if (e.key === 'Backspace' && !tagIn.value && item.tags.length) { item.tags.pop(); drawTags(); touch(); }
    });
    drawTags();
    const au = S.querySelector('.be__authors');
    au.innerHTML = m.authors.length ? m.authors.map(a => `<label class="check"><input type="checkbox" value="${esc(a.slug)}" ${item.authors.includes(a.slug) ? 'checked' : ''}> ${esc(a.name)}</label>`).join('')
      : '<span class="hint">You, when you save.</span>';
    au.addEventListener('change', () => { item.authors = [...au.querySelectorAll('input:checked')].map(i => i.value); });
    const ea = S.querySelector('[data-authors]');
    if (ea) ea.onclick = async () => { const { authorsBox } = await import('./manage.js'); authorsBox(); };
  }

  // ---- SEO pane
  const Q = $('[data-pane=seo]');
  Q.innerHTML = `
    <section class="be__group"><h3>Search result</h3>
      <div class="serp"><div class="serp__url"></div><div class="serp__title"></div><div class="serp__desc"></div></div></section>
    <section class="be__group">
      <div class="field"><label for="be-st">Title for search engines <span class="count" data-n="title"></span></label><input id="be-st" class="input" data-s="title" placeholder="The title, when empty"></div>
      <div class="field"><label for="be-sd">Description <span class="count" data-n="description"></span></label><textarea id="be-sd" class="input" rows="3" data-s="description" placeholder="The summary, when empty"></textarea>
        <span class="hint">About 150 characters: what the reader gets.</span></div>
      <div class="field"><label for="be-sk">Keywords</label><input id="be-sk" class="input" data-s="keywords" placeholder="Optional, comma separated"></div>
      <div class="field"><label>Picture for social sites</label><div class="row"><input class="input grow" data-s="ogImage" placeholder="The cover, when empty"><button class="btn btn-sm" type="button" data-og>Choose</button></div></div>
      <div class="field"><label for="be-sc">Canonical address</label><input id="be-sc" class="input" data-s="canonical" placeholder="Only if the original is elsewhere"></div>
      <div class="field"><label class="check"><input type="checkbox" data-s="noindex"> Hide from search engines</label></div>
    </section>`;
  for (const [k, v] of Object.entries(item.seo || {})) {
    const f = Q.querySelector(`[data-s="${k}"]`);
    if (f) f.type === 'checkbox' ? (f.checked = !!v) : (f.value = v || '');
  }
  let liveHost = '';   // the live site's domain (Settings), else this address
  const serp = () => {
    const st = Q.querySelector('[data-s=title]').value || title.value || 'Untitled';
    const sd = Q.querySelector('[data-s=description]').value || (excerpt ? excerpt.value : '') || '';
    Q.querySelector('.serp__url').textContent = `${liveHost || location.host}${base}${field('slug').value || slugify(title.value) || ''}/`;
    Q.querySelector('.serp__title').textContent = st;
    Q.querySelector('.serp__desc').textContent = sd || 'Search engines pick text from the page when there is no description.';
    const n = (k, max) => { const v = Q.querySelector(`[data-s=${k}]`).value.length; const c = Q.querySelector(`[data-n=${k}]`); c.textContent = `${v} / ${max}`; c.classList.toggle('over', v > max); };
    n('title', 60); n('description', 160);
  };
  Q.addEventListener('input', () => { serp(); touch(); });
  Q.addEventListener('change', () => touch());
  Q.querySelector('[data-og]').onclick = async () => { const it = await pickMedia({ kind: 'image', title: 'Picture for social sites' }); if (it) { Q.querySelector('[data-s=ogImage]').value = it.url; touch(); } };
  title.addEventListener('input', serp);
  if (excerpt) excerpt.addEventListener('input', serp);
  serp();
  api('me').then(me => { const u = me && me.settings && me.settings.liveUrl; if (u) { liveHost = u.replace(/^https?:\/\//, '').replace(/\/+$/, ''); serp(); } }).catch(() => {});

  // one click for search, answers and AI: the post's record, applied over these fields when it is published
  const opt = optimizeBox({
    path: () => { if (page) return page; const s = field('slug').value || slugify(title.value); return s ? `${base}${s}/index.html`.replace(/^\/+/, '') : ''; },
    html: () => onPage ? '' : `<!DOCTYPE html><html><head><title>${esc(title.value)}</title></head><body><main><h1>${esc(title.value)}</h1>${excerpt ? `<p>${esc(excerpt.value)}</p>` : ''}${def ? def.getHTML() : ''}${body.getHTML()}</main></body></html>`,
    own: () => ({ title: Q.querySelector('[data-s=title]').value || title.value, description: Q.querySelector('[data-s=description]').value || (excerpt ? excerpt.value : '') }),
  });
  if (canEdit) { Q.prepend(opt.el); opt.load(); }

  // ---- tabs
  $('.be__tabs').addEventListener('click', e => {
    e.preventDefault();
    const b = e.target.closest('.tab');
    if (!b) return;
    el.querySelectorAll('.be__tabs .tab').forEach(x => x.classList.toggle('on', x === b));
    el.querySelectorAll('.be__pane').forEach(p => { p.hidden = p.dataset.pane !== b.dataset.tab; });
    if (b.dataset.tab === 'versions') drawVersions();
  });

  // ---- collect, save, state
  const collect = () => {
    const out = { ...item, title: title.value.trim(), body: body.getHTML() };
    // the editor's document, kept next to the HTML so the post reopens exactly as it was written
    out.bodyDoc = body.getDoc ? (body.getDoc() || (body.isTouched && body.isTouched() ? null : item.bodyDoc || null)) : null;
    if (excerpt) out.excerpt = excerpt.value.trim();
    if (def) out.definition = def.getHTML();
    for (const k of ['slug', 'coverAlt', 'type', 'link', 'cta', 'gate', 'reviewNote']) if (field(k)) out[k] = field(k).value.trim();
    out.publishAt = fromLocalInput(field('publishAt').value);
    if (field('featured')) out.featured = field('featured').checked;
    out.seo = {};
    Q.querySelectorAll('[data-s]').forEach(f => { out.seo[f.dataset.s] = f.type === 'checkbox' ? f.checked : f.value.trim(); });
    delete out.oldSlugs; delete out.createdAt; delete out.createdBy; delete out.updatedBy;
    return out;
  };
  const setSaved = text => { $('.be__saved').textContent = text; };
  function touch() {
    if (!canEdit) return;
    dirty = true; setSaved('Not saved');
    clearTimeout(timer);
    timer = setTimeout(() => { if (title.value.trim() || body.getHTML()) save({ autosave: true }).catch(() => {}); }, AUTOSAVE_MS);
  }
  async function save({ autosave = false, status, note } = {}) {
    clearTimeout(timer);
    if (saving) { await new Promise(r => setTimeout(r, 300)); return save({ autosave, status, note }); }
    saving = true; setSaved(autosave ? 'Saving…' : 'Saving…');
    const wasDirty = dirty;
    dirty = false;
    try {
      const it = collect();
      if (status) it.status = status;
      else if (autosave) delete it.status;
      const res = await api('blog/item', { method: 'POST', json: { coll, item: it, autosave, base: item.updatedAt } });
      if (res.autosaved) {
        setSaved(`Changes kept ${new Date().toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}. Update to put them on the ${C.one}.`);
      } else {
        const wasNew = !item.id;
        item = { ...item, ...res.item };
        url = res.url;
        if (!slugEdited) { field('slug').value = item.slug; }
        if (document.activeElement !== field('publishAt')) field('publishAt').value = toLocalInput(item.publishAt);
        if (wasNew && !closed) history.replaceState(null, '', editPath(item.id));
        setSaved(`Saved ${new Date().toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}`);
        drawState();
      }
      return res;
    } catch (err) {
      dirty = wasDirty || true;
      setSaved('Not saved');
      if (!autosave || err.status !== 403) fail(err);
      throw err;
    } finally { saving = false; }
  }

  const primary = $('[data-primary]'), secondary = $('[data-secondary]');
  function drawState() {
    $('.be__status').innerHTML = statusBadge(item.status);
    const st = S.querySelector('.be__state');
    const future = () => { const v = fromLocalInput(field('publishAt').value); return v && new Date(v) > new Date(Date.now() + 30000); };
    const words = {
      draft: 'Only people in the admin can see it.',
      review: P['blog.publish'] ? 'Waiting for you to review and publish it.' : 'Waiting for an editor to review and publish it.',
      scheduled: `Goes live ${when(item.publishAt)}.`,
      published: url ? `On the ${C.label.toLowerCase()} from the next publish. <a href="/admin/preview${esc(url)}" target="_blank">See it</a>` : 'Published.',
    };
    st.innerHTML = `<p class="hint">${words[item.status]}</p>${item.reviewNote && P['blog.publish'] && item.status === 'review' ? `<p class="be__review">“${esc(item.reviewNote)}”</p>` : ''}`;
    S.querySelector('.be__url').innerHTML = url ? `<a href="/admin/preview${esc(url)}" target="_blank">${esc(url)}</a>` : '';
    secondary.hidden = true;
    if (!canEdit) {
      primary.hidden = true;
      return;
    }
    if (P['blog.publish']) {
      if (item.status === 'published' || item.status === 'scheduled') {
        primary.textContent = 'Update';
        primary.onclick = () => save({ status: future() ? 'scheduled' : item.status === 'scheduled' ? 'published' : 'published' }).then(() => toast(`${C.One} updated`, 'ok')).catch(() => {});
      } else {
        const sched = future();
        primary.textContent = sched ? 'Schedule' : 'Publish';
        primary.onclick = async () => {
          if (!title.value.trim()) { fail(new Error('Give it a title first')); title.focus(); return; }
          try {
            await save({ status: 'published' });
            afterPublish();
          } catch (e) { /* shown */ }
        };
        secondary.hidden = false;
        secondary.textContent = item.status === 'review' ? 'Save' : 'Save draft';
        secondary.onclick = () => save({}).then(() => toast('Saved', 'ok')).catch(() => {});
      }
    } else if (item.status === 'review') {
      primary.textContent = 'Save';
      primary.onclick = () => save({ status: 'review' }).then(() => toast('Saved', 'ok')).catch(() => {});
    } else {
      primary.textContent = 'Submit for review';
      primary.onclick = async () => {
        if (!title.value.trim()) { fail(new Error('Give it a title first')); title.focus(); return; }
        try { await save({ status: 'review' }); toast('Sent for review. An editor will publish it.', 'ok'); } catch (e) { /* shown */ }
      };
      secondary.hidden = false; secondary.textContent = 'Save draft';
      secondary.onclick = () => save({}).then(() => toast('Saved', 'ok')).catch(() => {});
    }
  }
  field('publishAt').addEventListener('change', drawState);
  function afterPublish() {
    if (item.status === 'scheduled') { toast(`Scheduled for ${when(item.publishAt)}`, 'ok'); return; }
    if (!(P.publish)) { toast('Published. It goes to the site with the next publish.', 'ok'); return; }
    const first = (m.environments || []).find(e => e.id === m.firstEnv) || { name: 'the site' };
    const box = modal({
      title: `${C.One} published`, body: `<p>It is in the ${esc(C.label.toLowerCase())} now and goes to the site with the next publish.</p>
        <p class="hint" style="margin-top:8px">Or send just the ${esc(C.label.toLowerCase())} to <strong>${esc(first.name)}</strong> now. Other unpublished changes stay where they are.</p>`,
      actions: [{ label: 'Later' }, { label: `Publish to ${first.name}`, kind: 'primary', onClick: async () => {
        if (!await clearToPublish({ env: first.id || 'production', coll, id: item.id })) return false;
        const r = await api('blog/publish', { method: 'POST', json: { coll, id: item.id } });
        toast(r.paths ? `On ${first.name}: ${r.paths} page${r.paths === 1 ? '' : 's'} updated` : (r.message || 'Already there'), 'ok');
      } }],
    });
    void box;
  }

  // ---- read-only and pending autosave notices
  const notice = $('.be__notice');
  if (!canEdit) {
    notice.hidden = false;
    notice.innerHTML = item.status === 'published' || item.status === 'scheduled' ? `This ${C.one} is published. An editor can change it.` : `You can read this ${C.one}. Its writer or an editor can change it.`;
    title.readOnly = true; if (excerpt) excerpt.readOnly = true;
    el.querySelectorAll('.rte__area').forEach(a => a.setAttribute('contenteditable', 'false'));
    el.querySelectorAll('.be__side input, .be__side select, .be__side textarea, .be__side button, .rte__bar button, .rte__bar select').forEach(x => { x.disabled = true; });
  } else if (data && data.pendingAutosave) {
    notice.hidden = false;
    notice.innerHTML = `There are changes from ${esc(ago(data.pendingAutosave.time))} that are not on the ${C.one} yet. <button class="btn btn-sm" data-restore>Bring them back</button> <button class="btn btn-sm btn-ghost" data-dismiss>Ignore</button>`;
    notice.querySelector('[data-dismiss]').onclick = () => { notice.hidden = true; };
    notice.querySelector('[data-restore]').onclick = async () => {
      const r = await api(`blog/revision?coll=${coll}&id=${item.id}&rev=${data.pendingAutosave.id}`).catch(fail);
      if (!r) return;
      load(r.item); notice.hidden = true; touch();
      toast('Brought back. Update to put them on the ' + C.one, 'ok');
    };
  }
  function load(src) {
    title.value = src.title || ''; grow(title);
    if (excerpt) { excerpt.value = src.excerpt || ''; grow(excerpt); }
    body.setHTML(src.body || '', src.bodyDoc || null);
    if (def) def.setHTML(src.definition || '');
    for (const k of ['slug', 'coverAlt', 'type', 'link', 'cta', 'gate']) if (field(k) && src[k] != null) field(k).value = src[k];
    if (coll === 'resources') checkGate();
    item.cover = src.cover || ''; drawCover();
    if (src.categories) item.categories = src.categories;
    if (src.tags) item.tags = src.tags;
    for (const [k, v] of Object.entries(src.seo || {})) { const f = Q.querySelector(`[data-s="${k}"]`); if (f) f.type === 'checkbox' ? (f.checked = !!v) : (f.value = v || ''); }
    serp();
  }

  // ---- versions
  async function drawVersions() {
    const V = $('[data-pane=versions]');
    if (!item.id) { V.innerHTML = '<p class="hint">Versions appear once it is saved.</p>'; return; }
    V.innerHTML = '<p class="hint">Loading…</p>';
    const r = await api(`blog/revisions?coll=${coll}&id=${item.id}`).catch(fail);
    if (!r) return;
    V.innerHTML = `<p class="hint be__versions-intro">Every save is kept. Compare any version with what is in the editor, or bring it back.</p>
      <div class="be__versions">${r.revisions.map((v, i) => `<div class="be__version"><div><strong>${esc(when(v.time))}</strong>${i === 0 ? ' <span class="badge">Latest</span>' : ''}
        ${v.autosave ? ' <span class="badge">Autosave</span>' : ''}<div class="hint">${esc(v.user || '')}${v.note ? ' · ' + esc(v.note) : ''}</div></div>
        <div class="row"><button class="btn btn-xs" data-v="${v.id}" data-a="compare">Compare</button>${canEdit ? `<button class="btn btn-xs" data-v="${v.id}" data-a="restore">Restore</button>` : ''}</div></div>`).join('') || '<p class="hint">No versions yet.</p>'}</div>`;
    V.onclick = async e => {
      const b = e.target.closest('[data-v]');
      if (!b) return;
      const rev = await api(`blog/revision?coll=${coll}&id=${item.id}&rev=${b.dataset.v}`).catch(fail);
      if (!rev) return;
      if (b.dataset.a === 'compare') compareBox(rev, collect());
      else if (await confirmBox('Restore this version?', `The ${C.one} goes back to how it was ${esc(when(rev.time))}. What it is now stays in the versions.`, { ok: 'Restore' })) {
        try {
          if (dirty) await save({});
          const res = await api('blog/restore', { method: 'POST', json: { coll, id: item.id, rev: b.dataset.v } });
          item = { ...item, ...res.item };
          load(item); drawState(); drawVersions();
          clearTimeout(timer); dirty = false; setSaved('Restored');   // loading it is not an edit: no autosave
          toast('Restored', 'ok');
        } catch (err) { fail(err); }
      }
    };
  }

  // ---- top bar
  $('[data-preview]').onclick = async () => {
    if (!item.id || dirty) { try { await save({ autosave: !item.id ? false : item.status !== 'published' && item.status !== 'scheduled' }); } catch (e) { return; } }
    if (item.id) open(`/admin/api/blog/preview?coll=${coll}&id=${item.id}`, '_blank');
  };
  $('[data-menu]').onclick = e => popMenu(e.currentTarget, [
    { label: 'Preview', onClick: () => $('[data-preview]').click() },
    { label: el.classList.contains('be--focus') ? 'Leave focus mode' : 'Focus on the writing', kbd: '⇧⌘F', onClick: () => setFocus(!el.classList.contains('be--focus')) },
    { label: 'View on the site', disabled: item.status !== 'published' || !url, onClick: () => open('/admin/preview' + url, '_blank') },
    ...(canEdit ? [{ label: 'Audience and purpose', disabled: !item.id, onClick: () => audienceBox({ coll, id: item.id }, item.title || `this ${C.one}`) }] : []),
    { label: 'Copy the address', disabled: !url, onClick: () => copyText(location.origin + url).then(() => toast('Copied')) },
    ...(P['blog.publish'] && P.publish ? [{ label: 'Publish to the site now…', disabled: !item.id, onClick: () => publishBox(coll, item, m) }] : []),
    '-',
    ...(P['blog.publish'] && ['published', 'scheduled', 'review'].includes(item.status) ? [{ label: 'Move to drafts', onClick: () => save({ status: 'draft' }).then(() => toast('Moved to drafts. It leaves the site with the next publish.')) }] : []),
    ...(!P['blog.publish'] && item.status === 'review' && canEdit ? [{ label: 'Take back to drafts', onClick: () => save({ status: 'draft' }) }] : []),
    { label: 'Delete', disabled: !item.id || !canEdit, onClick: async () => {
      if (!await confirmBox(`Delete this ${C.one}?`, 'You can undo it from the activity log.', { ok: 'Delete', danger: true })) return;
      await api('blog/delete', { method: 'POST', json: { coll, ids: [item.id] } }).catch(fail);
      dirty = false; close();
    } },
  ]);
  const close = async () => {
    if (closed) return;
    if (dirty && canEdit) {
      try { await save({ autosave: true }); } catch (e) {
        if (!await confirmBox('Leave without saving?', 'The last changes could not be saved.', { ok: 'Leave', danger: true })) return;
      }
    }
    closed = true;
    teardown();
    if (location.pathname.startsWith(listPath + '/')) go(listPath);       // the router draws the list again
    else onClose();
  };
  function teardown() {
    removeEventListener('beforeunload', guard);
    removeEventListener('cms:navigate', onNav);
    removeEventListener('popstate', onNav);
    document.removeEventListener('keydown', keys, true);
    if (body.destroy) body.destroy();
    if (def && def.destroy) def.destroy();
    el.remove();
    document.body.classList.remove('be-open');
  }
  $('[data-close]').onclick = close;
  const guard = e => { if (dirty || saving) { e.preventDefault(); e.returnValue = ''; } };
  addEventListener('beforeunload', guard);
  const keys = e => {
    if (!document.body.contains(el) || document.querySelector('.modal-back')) return;
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 's') { e.preventDefault(); if (canEdit) save({}).then(() => toast('Saved', 'ok')).catch(() => {}); }
    if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === 'f') { e.preventDefault(); setFocus(!el.classList.contains('be--focus')); }
  };
  document.addEventListener('keydown', keys, true);
  // Leaving by another link, Back or Forward: what is not saved yet is kept as an autosave, then the editor goes.
  const onNav = () => {
    if (closed) return;
    const p = location.pathname;
    if (p === editPath(item.id) || (!item.id && p === editPath(null))) return;
    if (dirty && canEdit) save({ autosave: true }).catch(() => {});
    closed = true;
    teardown();
  };
  addEventListener('cms:navigate', onNav);
  addEventListener('popstate', onNav);

  // ---- AI
  if (P['ai.use'] && canEdit) {
    const ai = $('[data-ai]');
    aiReady().then(s => { ai.hidden = s !== 'ready'; });     // shown only when the AI feature is there and has a key
    ai.onclick = () => popMenu(ai, aiActions());
  }
  function aiActions() {
    const run = async (label, instruction, opts, apply) => {
      const box = modal({ title: label, body: '<p class="hint">Writing…</p>' });
      try {
        const out = await askAI(instruction, opts);
        box.close();
        const shown = h(`<div><div class="be__ai-out ${opts.mode === 'html' ? 'b-prose' : ''}"></div></div>`);
        if (opts.mode === 'html') shown.firstElementChild.innerHTML = out; else shown.firstElementChild.textContent = out;
        modal({ title: label, body: shown, size: 'wide', actions: [{ label: 'Copy', onClick: () => copyText(out).then(() => toast('Copied')) }, { label: 'Use it', kind: 'primary', onClick: () => { apply(out); touch(); } }] });
      } catch (err) { box.close(); fail(err); }
    };
    const sel = body.selectedText();
    const ctxText = () => `Title: ${title.value}\n\n${excerpt ? 'Summary: ' + excerpt.value + '\n\n' : ''}`;
    return [
      ...(body.askAI ? [{ label: sel ? 'Ask AI about the selected words…' : 'Ask AI about this block…', onClick: () => body.askAI() }, '-'] : []),
      { label: 'Draft from an outline…', onClick: async () => {
        const v = await formBox('Draft from an outline', [{ name: 'o', label: 'Outline or notes', type: 'textarea', placeholder: '- the problem\n- three ideas\n- what to do next' }], { ok: 'Write it' });
        if (v && v.o) run('Draft', `Write a ${C.one} for a product website from this outline. Use h2 and h3 headings, short paragraphs and lists. Return clean HTML only.\n\n${ctxText()}Outline:\n${v.o}`, { mode: 'html' }, out => body.setHTML(out));
      } },
      { label: sel ? 'Improve the selected text' : 'Improve the writing', onClick: () => run('Improved', `Improve the clarity and flow of this text. Keep the meaning, facts and links. Return HTML.`, { html: sel || body.getHTML(), mode: 'html' }, out => (sel ? body.replaceSelection(out) : body.setHTML(out))) },
      { label: sel ? 'Shorten the selected text' : 'Make it shorter', onClick: () => run('Shorter', 'Make this about 30% shorter without losing the key points. Return HTML.', { html: sel || body.getHTML(), mode: 'html' }, out => (sel ? body.replaceSelection(out) : body.setHTML(out))) },
      '-',
      { label: 'Suggest titles', onClick: () => run('Title ideas', 'Suggest 5 clear, specific titles under 65 characters for this article, one per line, no numbering.', { text: ctxText() + body.getHTML().replace(/<[^>]+>/g, ' ').slice(0, 6000) }, out => { title.value = out.split('\n').map(s => s.replace(/^[-*\d.\s"]+|"$/g, '').trim()).filter(Boolean)[0] || title.value; grow(title); serp(); }) },
      ...(excerpt ? [{ label: 'Write the summary', onClick: () => run('Summary', 'Write a one or two sentence summary (under 200 characters) of this article for a card and feed.', { text: ctxText() + body.getHTML().replace(/<[^>]+>/g, ' ').slice(0, 6000) }, out => { excerpt.value = out.trim(); grow(excerpt); serp(); }) }] : []),
      { label: 'Write the meta description', onClick: () => run('Description', 'Write a meta description under 155 characters for search results: specific, active voice, no quotes.', { text: ctxText() + body.getHTML().replace(/<[^>]+>/g, ' ').slice(0, 6000) }, out => { Q.querySelector('[data-s=description]').value = out.trim(); serp(); }) },
      ...(def ? [{ label: 'Write the definition', onClick: () => run('Definition', `Define "${title.value}" in one or two plain sentences for a glossary. Return HTML: one <p>.`, { text: title.value, mode: 'html' }, out => def.setHTML(out)) }] : []),
    ];
  }

  drawState();
  Promise.resolve(body.ready).then(() => {
    [title, excerpt].filter(Boolean).forEach(grow);
    if (!item.title) title.focus(); else body.focus();
  });
  setSaved(item.id ? `Saved ${ago(item.updatedAt)}` : 'New');
}

// ---- comparing two versions, paragraph by paragraph
function blocks(html) {
  return String(html || '').split(/(?=<(?:p|h[2-6]|li|blockquote|pre|figure|table|aside|ul|ol)\b)/i)
    .map(s => s.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()).filter(Boolean);
}
export function diffBlocks(a, b) {
  const n = a.length, m = b.length;
  const dp = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const out = [];
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) { out.push(['same', a[i]]); i++; j++; }
    else if (dp[i + 1][j] >= dp[i][j + 1]) out.push(['del', a[i++]]);
    else out.push(['ins', b[j++]]);
  }
  while (i < n) out.push(['del', a[i++]]);
  while (j < m) out.push(['ins', b[j++]]);
  return out;
}
function compareBox(rev, current) {
  const old = rev.item || {};
  const fields = [['Title', 'title'], ['Summary', 'excerpt'], ['Address', 'slug']].filter(([, k]) => (old[k] || '') !== (current[k] || ''))
    .map(([l, k]) => `<div class="be__diff-field"><strong>${l}</strong><del>${esc(old[k] || '—')}</del><ins>${esc(current[k] || '—')}</ins></div>`).join('');
  const d = diffBlocks(blocks(old.body), blocks(current.body));
  const changed = d.filter(x => x[0] !== 'same').length;
  const rows = d.map(([k, t], idx) => {
    if (k !== 'same') return `<p class="be__diff-${k}">${esc(t)}</p>`;
    const near = d.slice(Math.max(0, idx - 1), idx + 2).some(x => x[0] !== 'same');
    return near ? `<p class="be__diff-same">${esc(t.length > 220 ? t.slice(0, 220) + '…' : t)}</p>` : '';
  }).join('').replace(/(<p class="be__diff-same">[^<]*<\/p>)(?:\s*)/g, '$1');
  modal({ title: `Version of ${when(rev.time)} compared with the editor`, size: 'wide',
    body: `<p class="hint" style="margin-bottom:12px"><span class="be__diff-del be__diff-key">Removed since</span> <span class="be__diff-ins be__diff-key">Added since</span> · ${changed} paragraph${changed === 1 ? '' : 's'} differ</p>${fields}<div class="be__diff">${rows || '<p class="hint">The text is the same.</p>'}</div>` });
}
