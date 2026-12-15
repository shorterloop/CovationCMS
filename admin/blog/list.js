// The list of posts, resources or glossary terms: filters, search, bulk actions.
import { api, esc, h, toast, fail, popMenu, confirmBox, ago, go, where, editUrl } from '../common.js';
import { COLL, STATUS, statusBadge, meta, catName, authorName, fmtDate, previewSrc } from './shared.js';
import { openEditor } from './editor.js';
import { designView, authorsBox, importBox, publishBox } from './manage.js';
import { categoriesView, homeView, sectionTabs } from './categories.js';

const PAGE = 50;

export async function listView(main, ctx, coll) {
  document.querySelectorAll('.be-back').forEach(e => e.remove());
  const C = COLL[coll];
  // /admin/blog/design, /admin/<section>/new and /admin/<section>/edit/<id>; older ?edit=<id> and ?view=design addresses still work
  const { rest, params } = where();
  const base = `/admin/${C.section}`;
  if (params.get('view') === 'design' && coll === 'posts') return go('/admin/blog/design', { replace: true });
  if (params.get('edit')) return go(`${base}/edit/${encodeURIComponent(params.get('edit'))}`, { replace: true });
  if (rest[0] === 'design' && coll === 'posts') return designView(main, ctx);
  const hasCats = coll === 'posts' || coll === 'resources';
  if (hasCats && rest[0] === 'categories') return categoriesView(main, ctx, coll);
  if (hasCats && rest[0] === 'home') return homeView(main, ctx, coll);
  let m = await meta(true).catch(fail);
  if (!m) return;
  const P = m.perms;
  const actions = [];
  if (P['blog.write']) actions.push(`<button class="btn btn-primary" data-new>New ${C.one}</button>`);
  if (P['blog.publish'] && P.publish) actions.push(`<button class="btn" data-publish title="Publish only the ${C.label.toLowerCase()} pages">Publish ${C.label.toLowerCase()}…</button>`);
  if (P['blog.manage']) actions.push('<button class="btn" data-more aria-label="More">•••</button>');
  const ledes = {
    posts: 'Write, review, schedule and publish articles. Published posts go out with the next publish, or publish just the blog.',
    resources: 'Guides, e-books, templates and webinars people can open or download.',
    glossary: 'Terms and their definitions, listed A to Z with a page each.',
  };
  ctx.header(main, C.label, ledes[coll], actions.join(''));
  if (hasCats) sectionTabs(main, coll, '');
  const catList = coll === 'posts' ? m.categories : coll === 'resources' ? m.resourceCategories : [];
  const catOf = slug => (catList.find(c => c.slug === slug) || {}).name || slug;
  const nb = main.querySelector('[data-new]');
  if (nb) nb.onclick = () => go(`${base}/new`);
  const pb = main.querySelector('[data-publish]');
  if (pb) pb.onclick = () => publishBox(coll, null, m, () => reload());
  const mb = main.querySelector('[data-more]');
  if (mb) mb.onclick = () => popMenu(mb, [
    ...(coll === 'posts' ? [{ label: 'Design and settings', onClick: () => go('/admin/blog/design') },
      { label: 'Categories', onClick: () => go('/admin/blog/categories') },
      { label: 'Authors', onClick: () => authorsBox(() => reload()) }] : [{ label: 'Design and settings', onClick: () => go('/admin/blog/design') }]),
    '-',
    { label: 'Import from JSON files…', onClick: () => importBox(m, () => reload()) },
  ]);

  const counts = m.counts[coll];
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  if (m.schedule && m.schedule.length && coll === 'posts') {
    const s = m.schedule[0];
    if (s.error) main.append(h(`<div class="notice notice-warn bl__alert">A scheduled post was published, but sending it to the site failed: ${esc(s.error)}</div>`));
  }
  const card = h(`<section class="card bl">
    <div class="tabs bl__tabs" role="tablist">
      <button class="tab on" data-st="">All <span class="count">${total}</span></button>
      ${Object.keys(STATUS).map(s => `<button class="tab" data-st="${s}">${STATUS[s][0]} <span class="count">${counts[s]}</span></button>`).join('')}
    </div>
    <div class="bl__filters">
      <input class="input" type="search" placeholder="Search ${C.many}" aria-label="Search">
      ${hasCats ? `<select class="input" data-f="cat" aria-label="Category"><option value="">All categories</option>${catList.map(c => `<option value="${esc(c.slug)}">${esc(c.name)} (${c.count})</option>`).join('')}</select>` : ''}
      ${coll === 'posts' ? `<select class="input" data-f="author" aria-label="Author"><option value="">All authors</option>${m.authors.map(a => `<option value="${esc(a.slug)}">${esc(a.name)}</option>`).join('')}</select>` : ''}
      ${coll === 'resources' ? `<select class="input" data-f="type" aria-label="Type"><option value="">All types</option>${Object.entries(m.resourceTypes).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join('')}</select>` : ''}
      ${coll === 'glossary' ? `<select class="input" data-f="letter" aria-label="Letter"><option value="">A to Z</option>${'ABCDEFGHIJKLMNOPQRSTUVWXYZ#'.split('').map(l => `<option>${l}</option>`).join('')}</select>` : ''}
      <span class="hint row-end bl__count"></span>
    </div>
    <div class="bl__bulk" hidden><strong class="bl__sel"></strong>
      ${P['blog.publish'] ? `<button class="btn btn-sm" data-bulk="publish">Publish</button><button class="btn btn-sm" data-bulk="draft">Move to drafts</button>
      ${hasCats ? '<button class="btn btn-sm" data-bulk="primary">Set main category…</button><button class="btn btn-sm" data-bulk="category">Add to category…</button><button class="btn btn-sm" data-bulk="uncategory">Remove from category…</button><button class="btn btn-sm" data-bulk="feature">Feature</button>' : ''}` : ''}
      <button class="btn btn-sm btn-danger" data-bulk="delete">Delete</button><button class="btn btn-sm btn-ghost row-end" data-bulk="clear">Clear selection</button></div>
    <table class="table bl__table"><thead><tr><th class="bl__check"><input type="checkbox" aria-label="Select all shown"></th>
      <th>${C.One}</th><th>Status</th>${coll === 'posts' ? '<th>Author</th><th>Category</th>' : coll === 'resources' ? '<th>Type</th><th>Category</th>' : ''}<th>Date</th><th></th></tr></thead>
      <tbody></tbody></table>
    <div class="bl__more" hidden><button class="btn">Show more</button></div>
  </section>`);
  main.append(card);
  const tbody = card.querySelector('tbody'), search = card.querySelector('input[type=search]');
  let all = [], status = '', shown = PAGE, selected = new Set();

  const filtered = () => {
    const q = search.value.trim().toLowerCase();
    const f = k => (card.querySelector(`[data-f=${k}]`) || {}).value || '';
    return all.filter(it => (!status || it.status === status)
      && (!q || `${it.title} ${it.slug} ${it.excerpt} ${(it.tags || []).join(' ')}`.toLowerCase().includes(q))
      && (!f('cat') || it.categories.includes(f('cat')))
      && (!f('author') || it.authors.includes(f('author')))
      && (!f('type') || it.type === f('type'))
      && (!f('letter') || (f('letter') === '#' ? !/^[a-z]/i.test(it.title) : it.title.toUpperCase().startsWith(f('letter')))));
  };
  const dateOf = it => it.status === 'scheduled' ? `<span title="Goes live then">${fmtDate(it.publishAt)}, ${new Date(it.publishAt).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}</span>`
    : it.status === 'published' ? fmtDate(it.publishAt) : `<span class="hint">Edited ${ago(it.updatedAt)}</span>`;
  const mayEdit = it => P['blog.publish'] || (it.createdBy === m.login && ['draft', 'review'].includes(it.status));
  const draw = () => {
    const list = filtered();
    card.querySelector('.bl__count').textContent = `${list.length} of ${all.length}`;
    tbody.innerHTML = '';
    if (!list.length) {
      tbody.append(h(`<tr><td colspan="8"><div class="empty">${all.length ? `<strong>Nothing matches</strong>Change the filters or the search.` :
        `<strong>No ${C.many} yet</strong>${P['blog.write'] ? `Write the first one, or import ${C.many} from JSON files.` : ''}`}</div></td></tr>`));
    }
    for (const it of list.slice(0, shown)) {
      const tr = h(`<tr class="${selected.has(it.id) ? 'on' : ''}">
        <td class="bl__check"><input type="checkbox" aria-label="Select ${esc(it.title)}" ${selected.has(it.id) ? 'checked' : ''}></td>
        <td class="bl__cell"><div class="bl__main">${it.cover ? `<img class="bl__thumb" src="${esc(previewSrc(it.cover))}" alt="" loading="lazy">` : `<span class="bl__thumb bl__thumb--none" aria-hidden="true"></span>`}
          <div class="bl__text"><button class="link bl__title" data-open>${esc(it.title || 'Untitled')}</button>${it.featured ? ' <span class="badge badge-brand" title="Featured">★ Featured</span>' : ''}${it.page ? ` <span class="badge" title="It came with the theme as a page (${esc(it.page)}) and keeps the theme's design. Changes here go to the page.">Theme page</span>` : ''}
          <div class="hint bl__ex">${esc(it.excerpt || '')}</div></div></div></td>
        <td>${statusBadge(it.status)}${it.status === 'review' && it.reviewNote ? `<div class="hint">${esc(it.reviewNote)}</div>` : ''}</td>
        ${coll === 'posts' ? `<td class="hint">${esc(it.authors.map(a => authorName(m, a)).join(', '))}</td><td class="hint">${it.categories.map((c, i) => i ? esc(catOf(c)) : `<strong>${esc(catOf(c))}</strong>`).join(', ')}</td>` : ''}
        ${coll === 'resources' ? `<td class="hint">${esc(m.resourceTypes[it.type] || '')}</td><td class="hint">${it.categories.map((c, i) => i ? esc(catOf(c)) : `<strong>${esc(catOf(c))}</strong>`).join(', ')}</td>` : ''}
        <td class="hint bl__date">${dateOf(it)}</td>
        <td class="actions"><button class="btn btn-sm" data-open>${mayEdit(it) ? 'Edit' : 'Open'}</button> <button class="btn btn-sm btn-ghost" data-menu aria-label="More for ${esc(it.title)}">•••</button></td></tr>`);
      tr.querySelectorAll('[data-open]').forEach(b => { b.onclick = () => go(`${base}/edit/${encodeURIComponent(it.id)}`); });
      tr.querySelector('input').onchange = e => { e.target.checked ? selected.add(it.id) : selected.delete(it.id); tr.classList.toggle('on', e.target.checked); bulk(); };
      tr.querySelector('[data-menu]').onclick = e => popMenu(e.currentTarget, [
        { label: 'Preview', onClick: () => open(`/admin/api/blog/preview?coll=${coll}&id=${it.id}`, '_blank') },
        ...(it.page && it.status === 'published' ? [{ label: 'Open in the page editor', onClick: () => { location.href = editUrl(it.page); } }] : []),
        { label: 'View on the site', disabled: it.status !== 'published', onClick: () => open('/admin/preview' + it.url, '_blank') },
        ...(P['blog.publish'] && P.publish ? [{ label: it.status === 'published' ? 'Publish to the site now…' : 'Publish now…', onClick: () => publishBox(coll, it, m, () => reload()) }] : []),
        '-',
        { label: 'Duplicate', disabled: !P['blog.write'], onClick: () => duplicate(it) },
        { label: 'Delete', disabled: !mayEdit(it), onClick: () => del([it.id]) },
      ]);
      tbody.append(tr);
    }
    card.querySelector('.bl__more').hidden = list.length <= shown;
    const all_ = card.querySelector('thead input');
    all_.checked = list.length > 0 && list.slice(0, shown).every(it => selected.has(it.id));
    bulk();
  };
  const bulk = () => {
    const b = card.querySelector('.bl__bulk');
    b.hidden = !selected.size;
    b.querySelector('.bl__sel').textContent = `${selected.size} selected`;
  };
  const duplicate = it => duplicate_(it).catch(fail);
  const duplicate_ = async it => {
    const full = (await api(`blog/item?coll=${coll}&id=${it.id}`)).item;
    const copy = { ...full, id: '', slug: '', title: `${full.title} (copy)`, status: 'draft', publishAt: '', featured: false };
    delete copy.id;
    const res = await api('blog/item', { method: 'POST', json: { coll, item: copy } });
    toast(`Copied as a draft: ${res.item.title}`, 'ok');
    reload();
  };
  const del = async ids => {
    const names = all.filter(i => ids.includes(i.id)).map(i => i.title || 'Untitled');
    if (!await confirmBox(`Delete ${ids.length === 1 ? 'this ' + C.one : ids.length + ' ' + C.many}?`,
      `${names.slice(0, 6).map(esc).join(', ')}${names.length > 6 ? ` and ${names.length - 6} more` : ''}. You can undo it from the activity log. Published pages go away with the next publish.`, { ok: 'Delete', danger: true })) return;
    try { await api('blog/delete', { method: 'POST', json: { coll, ids } }); } catch (err) { fail(err); return; }
    ids.forEach(i => selected.delete(i));
    toast('Deleted', 'ok');
    reload();
  };
  card.querySelector('.bl__bulk').addEventListener('click', async e => {
    const b = e.target.closest('[data-bulk]');
    if (!b) return;
    const ids = [...selected], a = b.dataset.bulk;
    if (a === 'clear') { selected.clear(); draw(); return; }
    if (a === 'delete') return del(ids);
    let value = '';
    if (['category', 'uncategory', 'primary'].includes(a)) {
      const { formBox } = await import('../common.js');
      const t = { category: ['Add to a category', 'Add', 'They keep their main category; this one is added as an extra.'], uncategory: ['Remove from a category', 'Remove', ''],
        primary: ['Set the main category', 'Set', 'The main category shows on cards and in breadcrumbs. Their other categories stay as extras.'] }[a];
      if (!catList.length) { toast('There are no categories yet. Add them in the Categories tab.'); return; }
      const v = await formBox(t[0], [{ name: 'cat', label: 'Category', type: 'select', options: catList.map(c => [c.slug, c.name]) }], { ok: t[1], intro: t[2] });
      if (!v) return;
      value = v.cat;
    }
    try {
      const r = await api('blog/bulk', { method: 'POST', json: { coll, ids, action: a, value } });
      toast(`${r.done} ${r.done === 1 ? C.one : C.many} updated`, 'ok');
      selected.clear();
      reload();
    } catch (err) { fail(err); }
  });
  card.querySelector('thead input').onchange = e => {
    for (const it of filtered().slice(0, shown)) e.target.checked ? selected.add(it.id) : selected.delete(it.id);
    draw();
  };
  card.querySelector('.bl__tabs').addEventListener('click', e => {
    const b = e.target.closest('.tab');
    if (!b) return;
    status = b.dataset.st;
    card.querySelectorAll('.bl__tabs .tab').forEach(x => x.classList.toggle('on', x === b));
    shown = PAGE; draw();
  });
  card.querySelector('.bl__more button').onclick = () => { shown += PAGE; draw(); };
  search.addEventListener('input', () => { shown = PAGE; draw(); });
  card.querySelectorAll('[data-f]').forEach(s => s.addEventListener('change', () => { shown = PAGE; draw(); }));
  const reload = async () => {
    const [r, m2] = await Promise.all([api(`blog/items?coll=${coll}`), meta(true)]).catch(fail) || [];
    if (!r) return;
    all = r.items; m = m2;
    const c = m.counts[coll];
    card.querySelector('[data-st=""] .count').textContent = Object.values(c).reduce((a, b) => a + b, 0);
    for (const s of Object.keys(STATUS)) card.querySelector(`[data-st="${s}"] .count`).textContent = c[s];
    draw();
    ctx.refreshChangeCount && ctx.refreshChangeCount();
  };
  await reload();
  if (rest[0] === 'new' && P['blog.write']) openEditor(coll, null, () => reload());
  else if (rest[0] === 'edit' && rest[1]) {
    if (all.some(i => i.id === rest[1])) openEditor(coll, rest[1], () => reload());
    else { toast(`That ${C.one} is not there any more`); go(base, { replace: true }); }
  }
}
