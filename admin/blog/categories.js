// Blog and Resources: the Categories tab and the Home page tab (features/_categories.py, features/_collection_pages.py).
//   /admin/blog/categories  /admin/blog/home  /admin/resources/categories  /admin/resources/home
import { api, esc, h, toast, fail, modal, confirmBox, go, slugify, popMenu } from '../common.js';
import { pickMedia } from '../media.js';
import { COLL, meta, previewSrc } from './shared.js';

const TAGS_VS_CATS = 'Categories are the sections of the list: each has its own page with a description, a cover picture and its own feed, and sits in the row of categories at the top. An item has one main category (shown on its card and in its breadcrumbs) and can be in a few more. Tags are loose keywords: an item can have many, each gets a plain list page, and they have no settings of their own.';

// The row of tabs under the header: the list, its categories, its home page.
export function sectionTabs(main, coll, active) {
  const C = COLL[coll], base = `/admin/${C.section}`;
  const nav = h(`<nav class="tabs bc__nav" aria-label="${esc(C.label)} sections">
    ${[['', C.label === 'Blog' ? 'Posts' : 'All resources'], ['categories', 'Categories'], ['home', 'Home page']].map(([k, l]) =>
      `<a class="tab${k === active ? ' on' : ''}" href="${base}${k ? '/' + k : ''}"${k === active ? ' aria-current="page"' : ''}>${l}</a>`).join('')}</nav>`);
  nav.addEventListener('click', e => { const a = e.target.closest('a'); if (a && !e.metaKey && !e.ctrlKey) { e.preventDefault(); go(a.getAttribute('href')); } });
  main.append(nav);
}

const many = (n, coll) => `${n} ${coll === 'posts' ? (n === 1 ? 'post' : 'posts') : (n === 1 ? 'resource' : 'resources')}`;

// ================================================================ categories

export async function categoriesView(main, ctx, coll) {
  const C = COLL[coll];
  let d = await api(`blog/cats?coll=${coll}`).catch(fail);
  if (!d) return;
  const can = d.canManage;
  ctx.header(main, C.label, `The categories of the ${C.label.toLowerCase()}, each with its own page at /${esc(d.base)}/category/…`,
    can ? '<button class="btn btn-primary" data-new>New category</button>' : '');
  sectionTabs(main, coll, 'categories');
  const card = h(`<section class="card bc">
    <details class="bc__explain"><summary>How categories differ from tags</summary><p class="hint">${TAGS_VS_CATS}</p></details>
    <ul class="bc__list" role="list"></ul>
    <div class="bc__moves" hidden><h3 class="bc__h">Old addresses</h3><p class="hint">Addresses of renamed, merged or deleted categories. Each sends readers on to where the ${coll === 'posts' ? 'posts' : 'resources'} went.</p><ul class="bc__movelist" role="list"></ul></div>
  </section>`);
  main.append(card);
  const list = card.querySelector('.bc__list');

  const draw = () => {
    list.innerHTML = '';
    if (!d.categories.length) {
      list.append(h(`<li class="empty"><strong>No categories yet</strong>${can ? 'Add the first one, or add them from a post\'s settings.' : ''}</li>`));
    }
    d.categories.forEach((c, i) => {
      const empty = !c.live;
      const li = h(`<li class="bc__row" data-id="${esc(c.id)}" ${can ? 'draggable="true"' : ''}>
        ${can ? `<button class="bc__grip" type="button" aria-label="Move ${esc(c.name)}: drag, or use the arrow keys" title="Drag to reorder">⋮⋮</button>` : '<span></span>'}
        <div class="bc__main">${c.cover ? `<img class="bc__thumb" src="${esc(previewSrc(c.cover))}" alt="" loading="lazy">` : '<span class="bc__thumb bc__thumb--none" aria-hidden="true"></span>'}
          <div class="bc__text"><button class="link bc__name" type="button" data-edit>${esc(c.name)}</button>
            <div class="hint mono bc__slug">/${esc(d.base)}/category/${esc(c.slug)}/</div>
            ${c.description ? `<div class="hint bc__desc">${esc(c.description)}</div>` : ''}</div></div>
        <div class="bc__count"><strong>${c.count}</strong> <span class="hint">${c.count === 1 ? (coll === 'posts' ? 'post' : 'resource') : (coll === 'posts' ? 'posts' : 'resources')}</span>
          ${c.count !== c.live ? `<div class="hint">${c.live} published</div>` : ''}
          <div class="bc__badges">${empty ? '<span class="badge" title="Search engines are asked not to list it until it holds a published item">Empty: not in search</span>' : ''}${c.noindex ? '<span class="badge badge-warn">Hidden from search</span>' : ''}</div></div>
        <div class="bc__actions"><a class="btn btn-sm" href="/admin/preview${esc(c.url)}" target="_blank" rel="noopener">Preview</a>
          ${can ? `<button class="btn btn-sm" type="button" data-edit>Edit</button><button class="btn btn-sm btn-ghost" type="button" data-menu aria-label="More for ${esc(c.name)}">•••</button>` : ''}</div></li>`);
      li.querySelectorAll('[data-edit]').forEach(b => { b.onclick = () => (can ? edit(c) : open(`/admin/preview${c.url}`, '_blank')); });
      const mb = li.querySelector('[data-menu]');
      if (mb) mb.onclick = () => popMenu(mb, [
        { label: 'Move up', disabled: i === 0, onClick: () => move(c.id, -1) },
        { label: 'Move down', disabled: i === d.categories.length - 1, onClick: () => move(c.id, 1) },
        '-',
        { label: 'Merge into another category…', disabled: d.categories.length < 2, onClick: () => merge(c) },
        { label: 'Delete…', onClick: () => del(c) },
      ]);
      const grip = li.querySelector('.bc__grip');
      if (grip) grip.onkeydown = e => { if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); move(c.id, e.key === 'ArrowUp' ? -1 : 1, true); } };
      list.append(li);
    });
    const moves = Object.entries(d.moves || {});
    card.querySelector('.bc__moves').hidden = !moves.length;
    card.querySelector('.bc__movelist').innerHTML = moves.map(([old, id]) => {
      const t = d.categories.find(c => c.id === id);
      return `<li><span class="mono">/${esc(d.base)}/category/${esc(old)}/</span> <span aria-hidden="true">→</span><span class="bc__sr"> goes to </span> <span class="mono">${t ? `/${esc(d.base)}/category/${esc(t.slug)}/` : `/${esc(d.base)}/`}</span></li>`;
    }).join('');
  };
  const reload = async () => { d = await api(`blog/cats?coll=${coll}`); meta(true); draw(); };
  const saveOrder = async (ids, focusId) => {
    try {
      const r = await api('blog/cats/reorder', { method: 'POST', json: { coll, ids } });
      d.categories = r.categories; draw();
      if (focusId) list.querySelector(`[data-id="${CSS.escape(focusId)}"] .bc__grip`)?.focus();
      toast('Order saved', 'ok');
    } catch (err) { fail(err); }
  };
  const move = (id, by, keepFocus) => {
    const ids = d.categories.map(c => c.id), i = ids.indexOf(id), j = i + by;
    if (j < 0 || j >= ids.length) return;
    [ids[i], ids[j]] = [ids[j], ids[i]];
    saveOrder(ids, keepFocus ? id : '');
  };
  // drag to reorder (the arrow keys on the grip and the row menu do the same)
  let dragId = null;
  list.addEventListener('dragstart', e => { const li = e.target.closest('.bc__row'); if (!li) return; dragId = li.dataset.id; li.classList.add('is-dragging'); e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', dragId); });
  list.addEventListener('dragover', e => {
    if (!dragId) return;
    e.preventDefault();
    const over = e.target.closest('.bc__row'), cur = list.querySelector('.is-dragging');
    if (!over || !cur || over === cur) return;
    const r = over.getBoundingClientRect();
    over.parentNode.insertBefore(cur, e.clientY < r.top + r.height / 2 ? over : over.nextSibling);
  });
  list.addEventListener('dragend', () => {
    const cur = list.querySelector('.is-dragging');
    if (cur) cur.classList.remove('is-dragging');
    if (!dragId) return;
    dragId = null;
    const ids = [...list.querySelectorAll('.bc__row')].map(li => li.dataset.id);
    if (ids.join() !== d.categories.map(c => c.id).join()) saveOrder(ids);
  });

  // the edit drawer
  const edit = (c = null) => {
    const v = c ? { ...c } : { name: '', slug: '', description: '', cover: '', coverAlt: '', seoTitle: '', seoDescription: '', noindex: false };
    const form = h(`<form class="bc__form">
      <div class="field"><label for="bc-name">Name</label><input id="bc-name" class="input" name="name" maxlength="80" required></div>
      <div class="field"><label for="bc-slug">Address</label><div class="be__slug"><span class="hint mono">/${esc(d.base)}/category/</span><input id="bc-slug" class="input mono" name="slug" placeholder="made-from-the-name"><span class="hint mono">/</span></div>
        ${c ? '<span class="hint">Changing it moves the page. The old address sends readers to the new one.</span>' : ''}</div>
      <div class="field"><label for="bc-desc">Description</label><textarea id="bc-desc" class="input" name="description" rows="3" maxlength="600" placeholder="One or two sentences shown under the title"></textarea></div>
      <div class="field"><span class="label">Cover picture <span class="hint">optional</span></span><div class="bc__cover"></div>
        <input class="input" name="coverAlt" aria-label="What the picture shows" placeholder="What the picture shows"></div>
      <fieldset class="bc__seo"><legend>Search engines</legend>
        <div class="field"><label for="bc-st">Title in search results</label><input id="bc-st" class="input" name="seoTitle" maxlength="120" placeholder="Empty: the name"></div>
        <div class="field"><label for="bc-sd">Description in search results</label><textarea id="bc-sd" class="input" name="seoDescription" rows="2" maxlength="300" placeholder="Empty: the description"></textarea></div>
        <label class="check"><input type="checkbox" name="noindex"> Ask search engines not to list this page</label>
        <span class="hint">An empty category is never listed or put in the sitemap until it holds a published item.</span></fieldset>
    </form>`);
    for (const k of ['name', 'slug', 'description', 'coverAlt', 'seoTitle', 'seoDescription']) form.elements[k].value = v[k] || '';
    form.elements.noindex.checked = !!v.noindex;
    let slugTouched = !!c;
    form.elements.slug.addEventListener('input', () => { slugTouched = true; });
    form.elements.name.addEventListener('input', () => { if (!slugTouched) form.elements.slug.value = slugify(form.elements.name.value).slice(0, 80); });
    const cover = form.querySelector('.bc__cover');
    const drawCover = () => {
      cover.innerHTML = v.cover ? `<img src="${esc(previewSrc(v.cover))}" alt=""><div class="row"><button class="btn btn-sm" type="button" data-c="pick">Change</button><button class="btn btn-sm btn-ghost" type="button" data-c="none">Remove</button></div>`
        : '<button class="be__drop" type="button" data-c="pick">Choose a picture</button>';
    };
    cover.addEventListener('click', async e => {
      const b = e.target.closest('[data-c]');
      if (!b) return;
      if (b.dataset.c === 'none') { v.cover = ''; drawCover(); return; }
      const it = await pickMedia({ kind: 'image', title: 'Choose a cover picture' });
      if (it) { v.cover = it.url; drawCover(); }
    });
    drawCover();
    const save = async () => {
      const f = form.elements;
      const body = { ...(c ? { id: c.id } : {}), name: f.name.value.trim(), slug: slugify(f.slug.value), description: f.description.value.trim(), cover: v.cover,
        coverAlt: f.coverAlt.value.trim(), seoTitle: f.seoTitle.value.trim(), seoDescription: f.seoDescription.value.trim(), noindex: f.noindex.checked };
      if (!body.name) { f.name.focus(); throw new Error('Name the category'); }
      if (c && body.slug && body.slug !== c.slug && c.live
        && !await confirmBox('Change the address?', `The page moves to /${esc(d.base)}/category/${esc(body.slug)}/. Readers and search engines at the old address are sent on to the new one.`, { ok: 'Change it' })) return false;
      const r = await api('blog/cats/save', { method: 'POST', json: { coll, category: body } });
      d.categories = r.categories;
      toast(c ? 'Category saved' : `Category ${r.category.name} added`, 'ok');
      await reload();
    };
    form.addEventListener('submit', e => { e.preventDefault(); m.el.querySelector('.modal__foot .btn-primary').click(); });
    const m = modal({ title: c ? `Edit ${c.name}` : 'New category', body: form, size: 'bc-drawer', actions: [{ label: 'Cancel' }, { label: c ? 'Save' : 'Add category', kind: 'primary', onClick: save }] });
    m.el.classList.add('bc-drawer-back');
  };

  const merge = async c => {
    const others = d.categories.filter(x => x.id !== c.id);
    const body = h(`<form><p class="hint" style="margin-bottom:12px">${esc(many(c.count, coll))} move to the category you choose, keeping their place (a main category stays main). ${esc(c.name)} goes, and its address sends readers to the other one.</p>
      <div class="field"><label for="bc-into">Merge ${esc(c.name)} into</label><select id="bc-into" class="input" name="into">${others.map(o => `<option value="${esc(o.id)}">${esc(o.name)} (${o.count})</option>`).join('')}</select></div></form>`);
    modal({ title: `Merge ${c.name}`, body, actions: [{ label: 'Cancel' }, { label: 'Merge', kind: 'primary', onClick: async () => {
      const r = await api('blog/cats/merge', { method: 'POST', json: { coll, from: [c.id], into: body.elements.into.value } });
      toast(`Merged into ${r.into.name}: ${many(r.moved, coll)} moved`, 'ok');
      await reload();
    } }] });
  };

  const del = async c => {
    const others = d.categories.filter(x => x.id !== c.id);
    const body = h(`<form>${c.count ? `<div class="field"><label for="bc-to">Its ${esc(many(c.count, coll))}</label><select id="bc-to" class="input" name="to">
        <option value="">Stay where they are, without this category${c.slug !== 'uncategorised' ? ' (none left: Uncategorised)' : ''}</option>${others.map(o => `<option value="${esc(o.id)}">Move to ${esc(o.name)}</option>`).join('')}</select></div>` : ''}
      <p class="hint">The category's page goes with the next publish, and its address sends readers on to ${c.count ? 'where its items went' : `the ${esc(COLL[coll].label.toLowerCase())} home page`}. You can undo it from the activity log.</p></form>`);
    modal({ title: `Delete ${c.name}?`, body, actions: [{ label: 'Cancel' }, { label: 'Delete', kind: 'danger', onClick: async () => {
      const r = await api('blog/cats/delete', { method: 'POST', json: { coll, id: c.id, moveTo: body.elements.to ? body.elements.to.value : '' } });
      toast(`${c.name} deleted${r.moved ? `: ${many(r.moved, coll)} ${r.to ? 'moved to ' + r.to : 'updated'}` : ''}`, 'ok');
      await reload();
    } }] });
  };

  const nb = main.querySelector('[data-new]');
  if (nb) nb.onclick = () => edit();
  draw();
}

// ================================================================ home page

export async function homeView(main, ctx, coll) {
  const C = COLL[coll];
  const [d, items] = await Promise.all([api(`blog/cats?coll=${coll}`), api(`blog/items?coll=${coll}`)]).catch(fail) || [];
  if (!d || !items) return;
  const can = d.canManage;
  const live = items.items.filter(i => i.status === 'published');
  const s = { ...d.home, title: d.title, intro: d.intro };
  ctx.header(main, C.label, `How the ${C.label.toLowerCase()} home page at /${esc(d.base)}/ looks: its design, what is featured and what sits under the list.`,
    `<a class="btn" href="/admin/preview/${esc(d.base)}/" target="_blank" rel="noopener">Preview the page</a>${can ? '<button class="btn btn-primary" data-save>Save</button>' : ''}`);
  sectionTabs(main, coll, 'home');
  const formsList = Object.entries(d.forms || {});
  const wrap = h(`<form class="card bh"><div class="card__body">
    <h3 class="bc__h">Design</h3>
    <p class="bh__current" aria-live="polite"></p>
    <div class="bh__designs" role="radiogroup" aria-label="Design">${d.designs.map(([k, name, note]) => `
      <button type="button" class="bh__design" role="radio" data-v="${k}" aria-checked="false">
        <span class="bh__thumb"><iframe title="Preview of ${esc(name)}" tabindex="-1" loading="lazy" src="/admin/api/blog/home-preview?coll=${coll}&design=${k}"></iframe></span>
        <strong>${esc(name)}</strong><span class="hint">${esc(note)}</span></button>`).join('')}</div>
    <p class="hint">${live.length ? 'The thumbnails show your published ' + C.many + '.' : 'Nothing is published yet, so the thumbnails show sample ' + C.many + '.'}</p>
    <h3 class="bc__h">Title and introduction</h3>
    <div class="bh__row"><div class="field"><label for="bh-title">Title</label><input id="bh-title" class="input" name="title" maxlength="120"></div>
      <div class="field"><label for="bh-per">${C.label === 'Blog' ? 'Posts' : 'Resources'} per page</label><input id="bh-per" class="input" type="number" min="0" max="60" name="perPage" placeholder="${d.perPage}">
        <span class="hint">Also on category pages. Empty: ${d.perPage}, from Design and settings.</span></div></div>
    <div class="field"><label for="bh-intro">Introduction</label><textarea id="bh-intro" class="input" name="intro" rows="2" maxlength="300"></textarea></div>
    <h3 class="bc__h">Featured</h3>
    <p class="hint">${coll === 'posts' ? 'The first featured post is the large one at the top (Featured post and Magazine designs).' : 'Featured resources fill the row at the top (up to three) or lead the Magazine design.'} Empty: ${C.many} marked Featured, then the newest.</p>
    <ul class="bh__feat" role="list"></ul>
    <div class="row bh__add"><select class="input grow" aria-label="Add a featured ${C.one}"><option value="">Add a ${C.one}…</option>${live.map(i => `<option value="${esc(i.id)}">${esc(i.title)}</option>`).join('')}</select></div>
    <h3 class="bc__h">On the page</h3>
    <label class="check"><input type="checkbox" name="showCategories"> Row of categories at the top</label>
    <div class="field bh__formfield"><label for="bh-form">${coll === 'posts' ? 'Newsletter or sign-up form under the list' : 'Form under the list'}</label>
      ${formsList.length ? `<select id="bh-form" class="input" name="form"><option value="">None</option>${formsList.map(([id, n]) => `<option value="${esc(id)}">${esc(n)}</option>`).join('')}</select>`
        : '<span class="hint">There are no forms yet. Make one in Forms to put a sign-up here.</span>'}</div>
    <p class="hint bh__links">Feed: <a href="/admin/preview/${esc(d.base)}/feed.xml" target="_blank" rel="noopener">/${esc(d.base)}/feed.xml</a>. Changes reach the site with the next publish.</p>
  </div></form>`);
  main.append(wrap);
  // the thumbnails are the real page at 1280 wide, scaled to fit
  const ro = new ResizeObserver(es => es.forEach(e => e.target.style.setProperty('--bh-scale', String(e.contentRect.width / 1280))));
  wrap.querySelectorAll('.bh__thumb').forEach(t => ro.observe(t));
  const f = wrap.elements;
  let dirty = false;
  const nameOf = k => (d.designs.find(x => x[0] === k) || [k, k])[1];
  let saved = { design: s.design, recorded: s.recorded };
  const set = () => {
    wrap.querySelectorAll('.bh__design').forEach(b => b.setAttribute('aria-checked', String(b.dataset.v === s.design)));
    const why = saved.recorded === 'kept' ? ` It is how this page looked before home page designs came in; nothing changes until you pick another one and save.`
      : saved.recorded === 'new' ? ' The starting design for a new site.' : '';
    wrap.querySelector('.bh__current').innerHTML = `<strong>Current design: ${esc(nameOf(saved.design))}.</strong>${why}`
      + (s.design !== saved.design ? ` <span class="bh__pending">Save to switch to ${esc(nameOf(s.design))}.</span>` : '');
    f.title.value = s.title || ''; f.intro.value = s.intro || ''; f.perPage.value = s.perPage || '';
    f.showCategories.checked = !!s.showCategories;
    if (f.form) f.form.value = s.form || '';
    const feat = wrap.querySelector('.bh__feat');
    const chosen = s.featured.map(id => items.items.find(i => i.id === id)).filter(Boolean);
    feat.innerHTML = chosen.length ? '' : `<li class="hint">None chosen.</li>`;
    chosen.forEach((it, i) => {
      const li = h(`<li class="bh__featrow"><span class="bh__num">${i + 1}</span><span class="grow">${esc(it.title)}${it.status !== 'published' ? ' <span class="badge">Not published</span>' : ''}</span>
        <button class="btn btn-sm btn-ghost" type="button" data-up aria-label="Move ${esc(it.title)} up" ${i ? '' : 'disabled'}>↑</button>
        <button class="btn btn-sm btn-ghost" type="button" data-rm aria-label="Remove ${esc(it.title)}">Remove</button></li>`);
      li.querySelector('[data-up]').onclick = () => { const a = s.featured; [a[i - 1], a[i]] = [a[i], a[i - 1]]; dirty = true; set(); };
      li.querySelector('[data-rm]').onclick = () => { s.featured = s.featured.filter(x => x !== it.id); dirty = true; set(); };
      feat.append(li);
    });
  };
  set();
  wrap.querySelector('.bh__designs').addEventListener('click', e => {
    const b = e.target.closest('.bh__design');
    if (!b || !can) return;
    s.design = b.dataset.v; dirty = true; set();
  });
  wrap.querySelector('.bh__designs').addEventListener('keydown', e => {
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key) || !can) return;
    e.preventDefault();
    const ks = d.designs.map(x => x[0]), i = ks.indexOf(s.design), j = (i + (['ArrowLeft', 'ArrowUp'].includes(e.key) ? -1 : 1) + ks.length) % ks.length;
    s.design = ks[j]; dirty = true; set();
    wrap.querySelector(`.bh__design[data-v="${ks[j]}"]`).focus();
  });
  wrap.querySelector('.bh__add select').onchange = e => {
    const id = e.target.value;
    if (id && !s.featured.includes(id)) { s.featured.push(id); dirty = true; set(); }
    e.target.value = '';
  };
  wrap.addEventListener('input', () => { dirty = true; });
  if (!can) wrap.querySelectorAll('input, select, textarea, .bh__feat button').forEach(x => { x.disabled = true; });
  const sb = main.querySelector('[data-save]');
  if (sb) sb.onclick = async () => {
    const body = { coll, design: s.design, featured: s.featured, title: f.title.value.trim(), intro: f.intro.value.trim(),
      perPage: +f.perPage.value || 0, showCategories: f.showCategories.checked, form: f.form ? f.form.value : '' };
    try {
      const r = await api('blog/home', { method: 'POST', json: body });
      Object.assign(s, r.home, { title: r.title, intro: r.intro });
      saved = { design: r.home.design, recorded: r.home.recorded };
      dirty = false; meta(true); set();
      wrap.querySelectorAll('.bh__thumb iframe').forEach(fr => { fr.src = fr.src; });
      toast('Saved. The home page changes on the site with the next publish.', 'ok');
      ctx.refreshChangeCount && ctx.refreshChangeCount();
    } catch (err) { fail(err); }
  };
  addEventListener('beforeunload', e => { if (dirty && document.body.contains(wrap)) { e.preventDefault(); e.returnValue = ''; } });
}
