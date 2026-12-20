// Blog design and settings (with a live preview), categories, authors, import and publishing just the blog.
import { api, esc, h, toast, fail, modal, confirmBox, slugify, pageAddress } from '../common.js';
import { pickMedia } from '../media.js';
import { COLL, meta, waitJob, previewSrc } from './shared.js';
import { clearToPublish } from '../guidelines.js';
import { themeKit, colourChoice } from '../design/themekit.js';

const LIST = {
  grid3: ['Three columns', '<rect x="2" y="3" width="6" height="5" rx="1"/><rect x="9" y="3" width="6" height="5" rx="1"/><rect x="16" y="3" width="6" height="5" rx="1"/><path d="M2 11h6M9 11h6M16 11h6M2 14h4M9 14h4M16 14h4"/>'],
  grid2: ['Two columns', '<rect x="2" y="3" width="9.5" height="7" rx="1"/><rect x="12.5" y="3" width="9.5" height="7" rx="1"/><path d="M2 13h9M12.5 13h9M2 16h6M12.5 16h6"/>'],
  magazine: ['Magazine', '<rect x="2" y="2" width="20" height="8" rx="1"/><rect x="2" y="12" width="6" height="4" rx="1"/><rect x="9" y="12" width="6" height="4" rx="1"/><rect x="16" y="12" width="6" height="4" rx="1"/><path d="M2 19h5M9 19h5M16 19h5"/>'],
  list: ['List with pictures', '<rect x="2" y="3" width="7" height="5" rx="1"/><path d="M11 4h11M11 7h7"/><rect x="2" y="11" width="7" height="5" rx="1"/><path d="M11 12h11M11 15h7"/>'],
  minimal: ['Text list', '<path d="M2 4h4M9 4h13M9 7h9M2 11h4M9 11h13M9 14h9M2 18h4M9 18h13"/>'],
  overlay: ['Picture cards', '<rect x="2" y="3" width="9.5" height="14" rx="1"/><rect x="12.5" y="3" width="9.5" height="14" rx="1"/><path d="M4 13h5M4 15h3M14.5 13h5M14.5 15h3"/>'],
};
const POST = {
  classic: ['Classic', '<path d="M7 3h10M7 6h7"/><rect x="5" y="8" width="14" height="5" rx="1"/><path d="M7 15h10M7 17h10M7 19h7"/>'],
  sidebar: ['With contents', '<path d="M2 4h5M2 7h4M2 10h5"/><path d="M10 3h12M10 6h8"/><rect x="10" y="8" width="12" height="5" rx="1"/><path d="M10 15h12M10 17h12M10 19h8"/>'],
  hero: ['Big picture', '<rect x="1" y="2" width="22" height="9" rx="1"/><path d="M4 8h9M7 14h10M7 16h10M7 18h10M7 20h6"/>'],
  minimal: ['Minimal', '<path d="M7 4h10M7 7h6M7 11h10M7 13h10M7 15h10M7 17h10M7 19h6"/>'],
};
const icon = p => `<svg viewBox="0 0 24 22" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true">${p}</svg>`;

export async function designView(main, ctx) {
  const m = await meta(true).catch(fail);
  if (!m) return;
  const s = JSON.parse(JSON.stringify(m.settings));
  const can = m.perms['blog.manage'];
  ctx.header(main, 'Blog design and settings', 'How the blog, resources and glossary look and where they live. The preview shows your changes before you save.',
    `<a class="btn" href="/admin/blog">← Back to the blog</a>${can ? '<button class="btn btn-primary" data-save>Save</button>' : ''}`);
  const wrap = h(`<div class="bd">
    <form class="bd__form card"><div class="card__body">
      <h3 class="bd__h">Blog list</h3>
      <div class="bd__choices" data-choice="listLayout">${Object.entries(LIST).map(([k, [n, i]]) => `<button type="button" class="bd__choice" data-v="${k}" aria-pressed="false">${icon(i)}<span>${n}</span></button>`).join('')}</div>
      <div class="bd__row">
        <div class="field"><label for="bd-card">Cards</label><select id="bd-card" class="input" name="cardStyle"><option value="bordered">With a border</option><option value="shadow">With a shadow</option><option value="flat">Flat, no box</option></select></div>
        <div class="field"><label for="bd-ratio">Picture shape</label><select id="bd-ratio" class="input" name="imageRatio"><option value="16/9">Wide 16:9</option><option value="3/2">Photo 3:2</option><option value="4/3">Classic 4:3</option><option value="1/1">Square</option></select></div>
        <div class="field"><label for="bd-per">Per page</label><input id="bd-per" class="input" type="number" min="1" max="60" name="perPage"></div>
      </div>
      <h3 class="bd__h">Article page</h3>
      <div class="bd__choices" data-choice="postLayout">${Object.entries(POST).map(([k, [n, i]]) => `<button type="button" class="bd__choice" data-v="${k}" aria-pressed="false">${icon(i)}<span>${n}</span></button>`).join('')}</div>
      <h3 class="bd__h">Show</h3>
      <div class="bd__checks">${[['author', 'Author'], ['date', 'Date'], ['readingTime', 'Reading time'], ['excerpt', 'Summary on cards'], ['category', 'Category'], ['tags', 'Tags'],
        ['toc', 'Contents list'], ['share', 'Share links'], ['related', 'Related posts'], ['prevNext', 'Previous and next'], ['search', 'Search']]
        .map(([k, l]) => `<label class="check"><input type="checkbox" data-show="${k}"> ${l}</label>`).join('')}</div>
      <h3 class="bd__h">Colour</h3>
      <div data-accent></div>
      <h3 class="bd__h">Titles and addresses</h3>
      ${Object.entries(COLL).map(([c, C]) => `<div class="bd__coll"><strong>${C.label}</strong>
        <div class="bd__row"><div class="field"><label>Title</label><input class="input" data-title="${c}"></div>
        <div class="field"><label>Address</label><div class="be__slug"><span class="hint mono">/</span><input class="input mono" data-base="${c}"><span class="hint mono">/</span></div></div></div>
        <div class="field"><label>Introduction</label><input class="input" data-intro="${c}"></div></div>`).join('')}
      <h3 class="bd__h">Frame</h3>
      <div class="field"><label for="bd-shell">Page whose header and footer frame the blog</label><select id="bd-shell" class="input" name="shellPage">${m.pages.map(p => `<option value="${esc(p)}">${esc(pageAddress(p))}</option>`).join('')}</select>
        <span class="hint">The blog uses its stylesheets, header, menu and footer, so it matches the site.</span></div>
      <h3 class="bd__h">Scheduled posts</h3>
      <label class="check"><input type="checkbox" name="autoPublish"> When a scheduled post's time comes, publish just the blog to</label>
      <select class="input bd__env" name="autoPublishEnv">${m.environments.map(e => `<option value="${esc(e.id)}">${esc(e.name)}</option>`).join('')}</select>
      <p class="hint">Off: scheduled posts go out with the next publish. ${m.schedule.length ? `Last: ${esc(m.schedule[0].items.join(', '))} ${m.schedule[0].error ? '(failed: ' + esc(m.schedule[0].error) + ')' : ''}` : ''}</p>
      <h3 class="bd__h">More</h3>
      <label class="check"><input type="checkbox" name="legacyRedirects"> Send readers from imported posts' old addresses to the new ones</label>
      <label class="check"><input type="checkbox" name="notifyReview"> Email editors when a post is submitted for review</label>
    </div></form>
    <div class="bd__preview card">
      <div class="card__head"><div class="tabs bd__views" style="margin:0;border:0"><button class="tab on" data-view="list">Blog</button><button class="tab" data-view="post">Article</button>
        <button class="tab" data-view="resources">Resources</button><button class="tab" data-view="glossary">Glossary</button></div>
        <span class="row-end"></span><button class="btn btn-sm on" data-w="1280" title="Desktop">Desktop</button><button class="btn btn-sm" data-w="390" title="Phone">Phone</button></div>
      <div class="bd__stage"><iframe title="Preview of the blog design" loading="lazy"></iframe></div>
    </div></div>`);
  main.append(wrap);
  const f = wrap.querySelector('form');
  const set = () => {
    wrap.querySelectorAll('[data-choice]').forEach(g => g.querySelectorAll('.bd__choice').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === s[g.dataset.choice]))));
    f.cardStyle.value = s.cardStyle; f.imageRatio.value = s.imageRatio; f.perPage.value = s.perPage;
    wrap.querySelectorAll('[data-show]').forEach(c => { c.checked = !!s.show[c.dataset.show]; });
    for (const c of Object.keys(COLL)) {
      wrap.querySelector(`[data-title=${c}]`).value = s.titles[c]; wrap.querySelector(`[data-base=${c}]`).value = s.bases[c]; wrap.querySelector(`[data-intro=${c}]`).value = s.intros[c];
    }
    f.shellPage.value = s.shellPage; f.autoPublish.checked = s.autoPublish; f.autoPublishEnv.value = s.autoPublishEnv;
    f.legacyRedirects.checked = s.legacyRedirects; f.notifyReview.checked = s.notifyReview;
  };
  const read = () => {
    s.cardStyle = f.cardStyle.value; s.imageRatio = f.imageRatio.value; s.perPage = +f.perPage.value || 12;
    wrap.querySelectorAll('[data-show]').forEach(c => { s.show[c.dataset.show] = c.checked; });
    for (const c of Object.keys(COLL)) {
      s.titles[c] = wrap.querySelector(`[data-title=${c}]`).value; s.bases[c] = slugify(wrap.querySelector(`[data-base=${c}]`).value);
      s.intros[c] = wrap.querySelector(`[data-intro=${c}]`).value;
    }
    s.shellPage = f.shellPage.value; s.autoPublish = f.autoPublish.checked; s.autoPublishEnv = f.autoPublishEnv.value;
    s.legacyRedirects = f.legacyRedirects.checked; s.notifyReview = f.notifyReview.checked;
  };
  set();
  // The accent starts from the template's own colour ('' = the template's); your own colour is still possible.
  themeKit(api).then(kit => wrap.querySelector('[data-accent]').append(colourChoice({ h, label: 'Links, buttons and accents', value: s.accent || '', kit, role: 'accent', fallback: '#445dad',
    disabled: !can, onChange: v => { s.accent = v; f.dispatchEvent(new Event('input', { bubbles: true })); } })));
  let view = 'list', timer = null, dirty = false;
  const frame = wrap.querySelector('iframe'), stage = wrap.querySelector('.bd__stage');
  let width = 1280;
  const fit = () => {
    const w = stage.clientWidth, scale = Math.min(1, w / width);
    frame.style.width = width + 'px'; frame.style.height = Math.round(stage.clientHeight / scale) + 'px';
    frame.style.transform = `scale(${scale})`;
    stage.classList.toggle('bd__stage--phone', width < 600);
  };
  const refresh = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const keep = ['listLayout', 'postLayout', 'cardStyle', 'imageRatio', 'perPage', 'show', 'accent', 'titles', 'intros'];
      const over = Object.fromEntries(keep.map(k => [k, s[k]]));
      frame.src = `/admin/api/blog/design-preview?view=${view}&s=${encodeURIComponent(JSON.stringify(over))}`;
    }, 250);
  };
  new ResizeObserver(fit).observe(stage);
  wrap.querySelectorAll('[data-choice]').forEach(g => g.addEventListener('click', e => {
    const b = e.target.closest('.bd__choice');
    if (!b || !can) return;
    s[g.dataset.choice] = b.dataset.v; dirty = true; set();
    if (g.dataset.choice === 'postLayout' && view !== 'post') wrap.querySelector('[data-view=post]').click(); else refresh();
    if (g.dataset.choice === 'listLayout' && view !== 'list') wrap.querySelector('[data-view=list]').click();
  }));
  f.addEventListener('input', () => { read(); dirty = true; refresh(); });
  f.addEventListener('change', () => { read(); dirty = true; refresh(); });
  wrap.querySelector('.bd__views').addEventListener('click', e => {
    const b = e.target.closest('.tab');
    if (!b) return;
    view = b.dataset.view;
    wrap.querySelectorAll('.bd__views .tab').forEach(x => x.classList.toggle('on', x === b));
    refresh();
  });
  wrap.querySelectorAll('[data-w]').forEach(b => b.onclick = () => {
    width = +b.dataset.w; wrap.querySelectorAll('[data-w]').forEach(x => x.classList.toggle('on', x === b)); fit();
  });
  if (!can) f.querySelectorAll('input, select').forEach(x => { x.disabled = true; });
  const save = main.querySelector('[data-save]');
  if (save) save.onclick = async () => {
    read();
    try {
      await api('blog/settings', { method: 'POST', json: s });
      dirty = false; meta(true);
      toast('Saved. The blog changes on the site with the next publish.', 'ok');
      ctx.refreshChangeCount && ctx.refreshChangeCount();
    } catch (err) { fail(err); }
  };
  addEventListener('beforeunload', e => { if (dirty && document.body.contains(wrap)) { e.preventDefault(); e.returnValue = ''; } });
  fit(); refresh();
}

export async function categoriesBox(onDone = () => {}) {
  const m = await meta(true).catch(fail);
  if (!m) return;
  const rows = m.categories.map(c => ({ ...c, was: c.slug }));
  const body = h(`<div><p class="hint" style="margin-bottom:12px">Each category has its own page on the blog. Renaming the address moves its posts along.</p>
    <table class="table bm__table"><thead><tr><th>Name</th><th>Address</th><th>Description</th><th>Posts</th><th></th></tr></thead><tbody></tbody></table>
    <button class="btn btn-sm" style="margin-top:12px" data-add>+ Add a category</button></div>`);
  const tb = body.querySelector('tbody');
  const draw = () => {
    tb.innerHTML = '';
    rows.forEach((c, i) => {
      const tr = h(`<tr><td><input class="input" data-k="name" aria-label="Name"></td><td><input class="input mono" data-k="slug" aria-label="Address"></td>
        <td><input class="input" data-k="description" aria-label="Description" placeholder="Shown on its page"></td><td class="hint">${c.count || 0}</td>
        <td><button class="btn btn-sm btn-ghost btn-danger" aria-label="Remove ${esc(c.name)}">Remove</button></td></tr>`);
      for (const k of ['name', 'slug', 'description']) { const x = tr.querySelector(`[data-k=${k}]`); x.value = c[k] || ''; x.oninput = () => { c[k] = x.value; if (k === 'name' && !c.was) { c.slug = slugify(x.value); tr.querySelector('[data-k=slug]').value = c.slug; } }; }
      tr.querySelector('button').onclick = async () => {
        if (c.count && !await confirmBox('Remove this category?', `${c.count} posts keep the address but lose the name. Move them to another category first if you want.`, { ok: 'Remove', danger: true })) return;
        rows.splice(i, 1); draw();
      };
      tb.append(tr);
    });
  };
  body.querySelector('[data-add]').onclick = () => { rows.push({ name: '', slug: '', description: '', count: 0 }); draw(); tb.lastElementChild.querySelector('input').focus(); };
  draw();
  modal({ title: 'Categories', body, size: 'wide', actions: [{ label: 'Cancel' }, { label: 'Save', kind: 'primary', onClick: async () => {
    await api('blog/categories', { method: 'POST', json: { categories: rows.filter(r => r.name || r.slug) } });
    meta(true); toast('Categories saved', 'ok'); onDone();
  } }] });
}

export async function authorsBox(onDone = () => {}) {
  const m = await meta(true).catch(fail);
  if (!m) return;
  const list = m.authors.map(a => ({ ...a, links: { ...(a.links || {}) } }));
  const body = h(`<div class="bm__authors"><div class="bm__alist"></div><div class="bm__aform"></div></div>`);
  let cur = 0;
  const drawList = () => {
    const l = body.querySelector('.bm__alist');
    l.innerHTML = list.map((a, i) => `<button class="bm__aitem ${i === cur ? 'on' : ''}" data-i="${i}">${a.avatar ? `<img src="${esc(previewSrc(a.avatar))}" alt="">` : `<span class="avatar">${esc((a.name || '?')[0])}</span>`}<span>${esc(a.name || 'New author')}</span></button>`).join('')
      + '<button class="btn btn-sm" data-new style="margin-top:8px">+ Add an author</button>';
    l.querySelectorAll('[data-i]').forEach(b => b.onclick = () => { cur = +b.dataset.i; drawList(); drawForm(); });
    l.querySelector('[data-new]').onclick = () => { list.push({ slug: '', name: '', title: '', bio: '', avatar: '', login: '', links: {} }); cur = list.length - 1; drawList(); drawForm(); };
  };
  const drawForm = () => {
    const f = body.querySelector('.bm__aform');
    const a = list[cur];
    if (!a) { f.innerHTML = '<p class="hint">No authors yet. Authors are added when someone saves their first post.</p>'; return; }
    f.innerHTML = `<div class="row" style="margin-bottom:12px"><div class="bm__avatar">${a.avatar ? `<img src="${esc(previewSrc(a.avatar))}" alt="">` : ''}</div>
        <button class="btn btn-sm" data-pick>Choose a photo</button>${a.avatar ? '<button class="btn btn-sm btn-ghost" data-nopic>Remove</button>' : ''}</div>
      <div class="bd__row"><div class="field"><label>Name</label><input class="input" data-k="name"></div><div class="field"><label>Job title</label><input class="input" data-k="title" placeholder="Head of product"></div></div>
      <div class="field"><label>About</label><textarea class="input" rows="4" data-k="bio" placeholder="Shown under their posts and on their page"></textarea></div>
      <div class="bd__row"><div class="field"><label>Address</label><input class="input mono" data-k="slug"></div>
        <div class="field"><label>Person in the admin</label><select class="input" data-k="login"><option value="">Nobody</option>${m.users.map(u => `<option value="${esc(u.login)}">${esc(u.name || u.login)}</option>`).join('')}</select></div></div>
      <div class="bd__row"><div class="field"><label>Website</label><input class="input" data-l="website"></div><div class="field"><label>LinkedIn</label><input class="input" data-l="linkedin"></div><div class="field"><label>X</label><input class="input" data-l="x"></div></div>
      <button class="btn btn-sm btn-danger" data-del>Remove this author</button>`;
    f.querySelectorAll('[data-k]').forEach(x => { x.value = a[x.dataset.k] || ''; x.oninput = () => { a[x.dataset.k] = x.value; if (x.dataset.k === 'name') { if (!a.slugTouched && !m.authors.some(o => o.slug === a.slug)) { a.slug = slugify(x.value); f.querySelector('[data-k=slug]').value = a.slug; } drawList(); } if (x.dataset.k === 'slug') a.slugTouched = true; }; x.onchange = x.oninput; });
    f.querySelectorAll('[data-l]').forEach(x => { x.value = a.links[x.dataset.l] || ''; x.oninput = () => { a.links[x.dataset.l] = x.value; }; });
    f.querySelector('[data-pick]').onclick = async () => { const it = await pickMedia({ kind: 'image', title: 'Author photo' }); if (it) { a.avatar = it.url; drawForm(); drawList(); } };
    const np = f.querySelector('[data-nopic]'); if (np) np.onclick = () => { a.avatar = ''; drawForm(); drawList(); };
    f.querySelector('[data-del]').onclick = () => { list.splice(cur, 1); cur = Math.max(0, cur - 1); drawList(); drawForm(); };
  };
  drawList(); drawForm();
  modal({ title: 'Authors', body, size: 'wide', actions: [{ label: 'Cancel' }, { label: 'Save', kind: 'primary', onClick: async () => {
    await api('blog/authors', { method: 'POST', json: { authors: list.filter(a => a.name).map(({ slugTouched, ...a }) => a) } });
    meta(true); toast('Authors saved', 'ok'); onDone();
  } }] });
}

export function importBox(m, onDone = () => {}) {
  const body = h(`<div>
    <p class="hint" style="margin-bottom:12px">Imports posts and glossary terms from JSON exports (blogs.json and glossary.json, or the new-… versions with meta descriptions). Items are matched by address, so importing again does not make copies.</p>
    <div class="field"><label for="im-path">Folder on the server</label><div class="row"><input id="im-path" class="input grow mono" value="${esc(m.importDefault)}" placeholder="/path/to/blog-meta"><button class="btn" data-scan>Look inside</button></div></div>
    <div class="bm__scan"></div></div>`);
  let scanned = null;
  const box = modal({ title: 'Import posts and glossary terms', body, size: 'wide', actions: [{ label: 'Close' }, { label: 'Import', kind: 'primary', onClick: run }] });
  const go = box.el.querySelector('.modal__foot .btn-primary');
  go.disabled = true;
  const scan = async () => {
    const out = body.querySelector('.bm__scan');
    out.innerHTML = '<p class="hint">Reading…</p>';
    try {
      scanned = await api('blog/import/scan?path=' + encodeURIComponent(body.querySelector('#im-path').value));
      out.innerHTML = `<div class="stats bm__stats">
        <div class="card stat"><div class="stat__num">${scanned.posts}</div><div class="stat__label">Posts in ${esc(scanned.postsFile || '—')}<br>${scanned.postsNew} new, ${scanned.postsExisting} already here</div></div>
        <div class="card stat"><div class="stat__num">${scanned.glossary}</div><div class="stat__label">Glossary terms in ${esc(scanned.glossaryFile || '—')}<br>${scanned.glossaryNew} new, ${scanned.glossaryExisting} already here</div></div>
        <div class="card stat"><div class="stat__num">${scanned.categories.length}</div><div class="stat__label">Categories</div></div>
        <div class="card stat"><div class="stat__num">${scanned.authors.length}</div><div class="stat__label">Authors</div></div></div>
        <div class="bm__opts"><label class="check"><input type="checkbox" name="posts" ${scanned.posts ? 'checked' : 'disabled'}> Posts</label>
        <label class="check"><input type="checkbox" name="glossary" ${scanned.glossary ? 'checked' : 'disabled'}> Glossary terms</label>
        <label class="check"><input type="checkbox" name="overwrite"> Replace items that are already here</label>
        <label class="check"><input type="checkbox" name="draft"> Import as drafts (not published)</label></div>
        <div class="bm__progress" hidden><div class="bar"><span></span></div><p class="hint"></p></div>`;
      go.disabled = false;
    } catch (err) { out.innerHTML = `<p class="error">${esc(err.message)}</p>`; go.disabled = true; }
  };
  body.querySelector('[data-scan]').onclick = scan;
  if (m.importDefault) scan();
  async function run() {
    if (!scanned) return false;
    const o = n => body.querySelector(`[name=${n}]`).checked;
    const r = await api('blog/import', { method: 'POST', json: { path: body.querySelector('#im-path').value, posts: o('posts'), glossary: o('glossary'), overwrite: o('overwrite'), status: o('draft') ? 'draft' : 'published' } });
    const p = body.querySelector('.bm__progress');
    p.hidden = false; go.disabled = true;
    const j = await waitJob(r.job, j => {
      p.querySelector('span').style.width = (j.total ? Math.round(100 * j.done / j.total) : 5) + '%';
      p.querySelector('p').textContent = j.message;
    });
    if (j.state === 'failed') throw new Error(j.error);
    const res = j.result;
    p.querySelector('p').textContent = `Done: ${res.posts[0]} posts added, ${res.posts[1]} replaced, ${res.posts[2]} skipped; ${res.glossary[0]} terms added, ${res.glossary[1]} replaced, ${res.glossary[2]} skipped.`;
    toast('Imported', 'ok');
    meta(true); onDone();
    return false;
  }
}

// Publish just the blog (or resources, glossary) to an environment: a post that cannot wait for the next full publish.
export async function publishBox(coll, item, m, onDone = () => {}) {
  m = m || await meta(true);
  const C = COLL[coll];
  const envs = m.environments.filter(e => e.id === m.firstEnv || m.perms['publish.any']);
  const body = h(`<form>
    <p style="margin-bottom:12px">${item ? `Publishes <strong>${esc(item.title)}</strong> and sends` : 'Sends'} just the ${esc(C.label.toLowerCase())} pages (lists, archives, feeds, search) to the environment. Other unpublished changes to the site stay where they are.</p>
    <div class="field"><label for="pb-env">Publish to</label><select id="pb-env" class="input">${envs.map(e => `<option value="${esc(e.id)}">${esc(e.name)}${e.id === 'production' ? ' (the live site)' : ''}</option>`).join('')}</select></div></form>`);
  modal({ title: `Publish ${item ? 'this ' + C.one : 'the ' + C.label.toLowerCase()}`, body, actions: [{ label: 'Cancel' }, { label: 'Publish', kind: 'primary', onClick: async () => {
    const env = body.querySelector('select').value;
    if (!await clearToPublish({ env, coll, id: item ? item.id : '' })) return false;
    const r = await api('blog/publish', { method: 'POST', json: { coll, id: item ? item.id : '', env } });
    const name = (envs.find(e => e.id === env) || {}).name;
    toast(r.paths ? `${name}: ${r.paths} page${r.paths === 1 ? '' : 's'} updated` : r.message || 'Nothing to send', 'ok');
    onDone();
  } }] });
}
