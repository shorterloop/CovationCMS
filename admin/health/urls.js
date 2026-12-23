// Website health > URLs (/admin/health/urls): the URL registry (features/urls.py). Every page's address, canonical,
// status, sitemap entry and history; redirects; the URL checks; the trailing-slash setting; and every address change
// with a rollback. Also the dialogs Pages uses to change an address or delete a page (changeAddress, deletePage).
import { api, esc, h, modal, toast, fail, when, ago, editUrl, confirmBox } from '../common.js';
import { sevPill, drawer, plural } from './ui.js';

const STATUS = {
  published: ['Published', 'badge-ok'], draft: ['Not published yet', 'badge-brand'],
  unpublished: ['Unpublished', 'badge-warn'], deleted: ['Deleted', 'badge-danger'],
};
const KIND = { file: 'Page', posts: 'Blog post', resources: 'Resource', glossary: 'Glossary term', made: 'Made from content' };
const UNDO = new Set(['url', 'slash', 'domain', 'delete', 'unpublish', 'redirect']);
const pill = s => { const [l, c] = STATUS[s] || [s, '']; return `<span class="badge ${c}">${esc(l)}</span>`; };
const yesNo = v => v ? '<span class="ul-yes">Yes</span>' : '<span class="ul-no">No</span>';
const hostOf = u => { try { return new URL(u).host; } catch { return ''; } };

export async function view(body, ctx) {
  body.innerHTML = '<div class="hl-loading" role="status"><span class="hl-spin" aria-hidden="true"></span>Loading addresses…</div>';
  let data;
  try { data = await api('urls'); } catch (e) {
    body.innerHTML = `<div class="card hl-state hl-state--error" role="alert"><strong>The URL registry did not load</strong><p class="hint">${esc(e.message)}</p></div>`;
    return;
  }
  const canPages = ctx.can('pages.manage'), canSettings = ctx.can('settings.manage');
  const reload = () => view(body, ctx);
  body.innerHTML = '';
  const live = data.pages.filter(p => p.status === 'published');
  const wrap = h('<div class="ul"></div>');
  body.append(wrap);

  // ---- summary
  const head = h(`<section class="card ul-sum">
    <div class="ul-sum__main">
      <div class="ul-sum__item"><span class="ul-sum__label">Primary domain</span><strong class="ul-mono">${data.primary ? esc(data.primary) : 'Not set'}</strong>
        <span class="hint">${data.customDomain ? 'The custom domain.' : data.primary ? 'The site address from Settings.' : 'Add a custom domain or the site address in Settings, so canonicals and the sitemap can name full addresses.'}</span></div>
      <div class="ul-sum__item"><span class="ul-sum__label">Page addresses</span><strong class="ul-mono">${data.slash ? '/about/' : '/about'}</strong>
        <span class="hint">${data.slash ? 'With a trailing slash.' : 'Without a trailing slash.'}</span></div>
      <div class="ul-sum__item"><span class="ul-sum__label">Hosting</span><strong>${esc(data.hostName)}</strong>
        <span class="hint">${data.livePublished ? 'Last production publish ' + esc(ago(data.livePublished)) + '.' : 'Not published to production yet.'}</span></div>
    </div>
    <p class="ul-note">${esc(data.hostNote)}</p>
    ${data.liveIndexing ? '' : '<p class="notice notice-warn">Search engines are asked to stay away from the whole site (Settings › General). The sitemap is still written, so you can check it.</p>'}
  </section>`);
  wrap.append(head);
  const stats = h(`<div class="stats ul-stats">
    <div class="card stat"><div class="stat__num">${live.length}</div><div class="stat__label">${live.length === 1 ? 'Page' : 'Pages'} live</div></div>
    <div class="card stat"><div class="stat__num">${data.pages.filter(p => p.inSitemap).length}</div><div class="stat__label">In the sitemap</div></div>
    <div class="card stat"><div class="stat__num">${data.rules.length}</div><div class="stat__label">${data.rules.length === 1 ? 'Redirect' : 'Redirects'}</div></div>
    <div class="card stat"><div class="stat__num" data-issue-count>…</div><div class="stat__label">URL problems</div></div></div>`);
  wrap.append(stats);

  // ---- checks
  const checks = h(`<section class="card ul-block"><div class="card__head"><h2>URL checks</h2><span class="hint row-end">Read from the published site</span></div>
    <div class="ul-checks"><div class="hl-loading" role="status"><span class="hl-spin" aria-hidden="true"></span>Checking…</div></div></section>`);
  wrap.append(checks);
  api('urls/checks').then(d => {
    stats.querySelector('[data-issue-count]').textContent = d.issues.length;
    const box = checks.querySelector('.ul-checks');
    if (!d.issues.length) { box.innerHTML = '<p class="ul-empty">No URL problems on the published site: one canonical per page on the primary domain, the sitemap matches, no redirect chains or loops.</p>'; return; }
    box.innerHTML = '<ul class="ul-issues"></ul>';
    for (const i of d.issues) {
      box.firstChild.append(h(`<li class="ul-issue">${sevPill(i.severity)}<div class="ul-issue__main"><strong>${esc(i.title)}</strong>${i.url ? ` <code>${esc(i.url)}</code>` : ''}
        <p class="hint">${esc(i.explanation)}</p><p class="ul-fix"><span>What to do:</span> ${esc(i.fix)}</p></div></li>`));
    }
  }).catch(e => { checks.querySelector('.ul-checks').innerHTML = `<p class="error-text">${esc(e.message)}</p>`; });

  // ---- pages
  const pages = h(`<section class="card ul-block"><div class="card__head ul-head"><h2>Pages</h2>
      <div class="ul-filters"><input class="input" type="search" placeholder="Find a page" aria-label="Find a page">
      <select class="input" aria-label="Status"><option value="">Every status</option>${Object.entries(STATUS).map(([k, [l]]) => `<option value="${k}">${esc(l)}</option>`).join('')}</select></div></div>
    <div class="ul-scroll"><table class="table ul-table"><thead><tr><th>Page</th><th>Canonical</th><th>Status</th><th>In sitemap</th><th>Last change</th></tr></thead><tbody></tbody></table></div></section>`);
  wrap.append(pages);
  const tbody = pages.querySelector('tbody');
  const [find, status] = pages.querySelectorAll('input, select');
  const drawPages = () => {
    const q = find.value.trim().toLowerCase(), st = status.value;
    const shown = data.pages.filter(p => (!st || p.status === st) && (!q || (p.title + ' ' + p.address).toLowerCase().includes(q)));
    tbody.innerHTML = shown.length ? '' : '<tr><td colspan="5" class="empty">No pages match.</td></tr>';
    for (const p of shown) {
      const tr = h(`<tr class="ul-row" tabindex="0" aria-label="${esc((p.title || p.address) + ': details and URL history')}">
        <td data-label="Page"><span class="title">${esc(p.title || p.address)}</span><div class="ul-mono hint">${esc(p.address)}${p.kind !== 'file' ? ` · ${esc(KIND[p.kind] || p.kind)}` : ''}</div></td>
        <td data-label="Canonical" class="ul-mono ul-canon">${p.canonical ? esc(p.canonical) + (p.override ? ' <span class="badge" title="The page names this address on purpose">Chosen</span>' : '') : `<span class="hint">${p.noindex ? 'None (noindex)' : '—'}</span>`}</td>
        <td data-label="Status">${pill(p.status)}${p.pending ? `<div class="hint ul-pending">${esc(p.pending)}</div>` : ''}</td>
        <td data-label="In sitemap">${yesNo(p.inSitemap)}</td>
        <td data-label="Last change" class="hint">${esc(ago(p.changed))}</td></tr>`);
      const open = () => pageDrawer(p, data, { canPages, reload });
      tr.onclick = open;
      tr.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } };
      tbody.append(tr);
    }
  };
  find.oninput = drawPages; status.onchange = drawPages;
  drawPages();

  // ---- redirects
  const reds = h(`<section class="card ul-block"><div class="card__head ul-head"><h2>Redirects</h2>
      ${canPages ? '<button class="btn btn-sm btn-primary row-end" type="button" data-add>Add redirect</button>' : ''}</div>
    <p class="ul-intro hint">Moves add these by themselves (301, never a chain). Add your own for addresses from an old site. A removed page answers 410 Gone unless it redirects.</p>
    <div class="ul-scroll"><table class="table ul-table"><thead><tr><th>From</th><th>To</th><th>Type</th><th>Made by</th><th>State</th><th></th></tr></thead><tbody></tbody></table></div></section>`);
  wrap.append(reds);
  const rb = reds.querySelector('tbody');
  if (!data.rules.length) rb.innerHTML = '<tr><td colspan="6" class="empty">No redirects yet.</td></tr>';
  for (const x of data.rules) {
    const tr = h(`<tr><td data-label="From" class="ul-mono">${esc(x.from)}</td>
      <td data-label="To" class="ul-mono">${x.code === 410 ? '<span class="hint">Gone</span>' : esc(x.to)}</td>
      <td data-label="Type">${x.code === 410 ? '410 Gone' : '301 Permanent'}</td>
      <td data-label="Made by">${x.kind === 'auto' ? 'Address change' : 'Added by hand'}</td>
      <td data-label="State">${x.loop ? '<span class="badge badge-danger">Loop</span>' : x.live ? '<span class="badge badge-ok">Live</span>' : '<span class="badge badge-brand">At next publish</span>'}</td>
      <td class="actions">${canPages ? `${x.kind === 'manual' ? '<button class="btn btn-xs" data-edit>Edit</button> ' : ''}<button class="btn btn-xs btn-danger" data-del aria-label="Remove the redirect from ${esc(x.from)}">Remove</button>` : ''}</td></tr>`);
    tr.querySelector('[data-edit]')?.addEventListener('click', () => redirectForm(x, reload));
    tr.querySelector('[data-del]')?.addEventListener('click', async () => {
      const auto = x.kind === 'auto';
      if (!await confirmBox('Remove this redirect?', `<code>${esc(x.from)}</code> ${auto ? 'was an address of a page that moved. Without the redirect it answers 410 Gone, and links from other sites stop working.' : 'will answer 404 or 410 once you publish.'}`, { ok: 'Remove', danger: true })) return;
      try { await api('urls/redirects/delete', { method: 'POST', json: { id: x.id } }); toast('Redirect removed', 'ok'); reload(); } catch (e) { fail(e); }
    });
    rb.append(tr);
  }
  reds.querySelector('[data-add]')?.addEventListener('click', () => redirectForm(null, reload));

  // ---- trailing slash
  if (canSettings) wrap.append(slashCard(data, reload));

  // ---- earlier domains
  if (data.oldDomains.length) {
    const od = h(`<section class="card ul-block"><div class="card__head"><h2>Earlier domains</h2></div><div class="ul-pad"></div></section>`);
    for (const d of data.oldDomains) {
      od.querySelector('.ul-pad').append(h(`<div class="ul-domain"><strong class="ul-mono">${esc(hostOf(d.url) || d.url)}</strong> <span class="hint">until ${esc(when(d.until))}</span><p>${esc(d.guide)}</p></div>`));
    }
    wrap.append(od);
  }

  // ---- changes, with rollback
  const mig = h(`<section class="card ul-block"><div class="card__head"><h2>Address changes</h2><span class="hint row-end">Newest first</span></div><ul class="ul-migs"></ul></section>`);
  const ml = mig.querySelector('ul');
  if (!data.migrations.length) ml.append(h('<li class="ul-empty">No address changes yet.</li>'));
  for (const m of data.migrations) {
    const li = h(`<li class="ul-mig${m.undone ? ' ul-mig--undone' : ''}"><div class="grow"><strong>${esc(m.summary)}</strong>
      <div class="hint">${esc(when(m.time))}${m.user ? ' · ' + esc(m.user) : ''}${m.files && m.files.length ? ' · ' + plural(m.files.length, 'page') + ' had links updated' : ''}${m.undone ? ' · Undone ' + esc(ago(m.undone)) : ''}</div></div>
      ${!m.undone && UNDO.has(m.kind) && canPages ? '<button class="btn btn-sm" data-undo>Roll back</button>' : ''}</li>`);
    li.querySelector('[data-undo]')?.addEventListener('click', async () => {
      if (!await confirmBox('Roll back this change?', `${esc(m.summary)}.<br><br>${m.kind === 'url' ? 'The page goes back to its old address, redirects are reversed and links put back.' : 'It is undone; everything follows at the next publish.'}`, { ok: 'Roll back' })) return;
      try { await api('urls/rollback', { method: 'POST', json: { id: m.id } }); toast('Rolled back', 'ok'); reload(); } catch (e) { fail(e); }
    });
    ml.append(li);
  }
  wrap.append(mig);
}

// ---- one page: details, URL history, actions
function pageDrawer(p, data, { canPages, reload }) {
  const hist = p.history.length ? p.history.map(x => `<li><span class="ul-mono">${esc(x.address)}</span>
      <span class="hint">${x.from ? esc(when(x.from)) + ' – ' : 'until '}${esc(when(x.until))}${x.live ? ' · was live, redirects here' : ' · never live'}</span></li>`).join('') : '<li class="hint">It has always had this address.</li>';
  const redirectsIn = data.rules.filter(x => x.to === p.address);
  const body = h(`<div class="ul-drawer">
    <dl class="ul-facts">
      <dt>Address</dt><dd class="ul-mono">${esc(p.address)}${p.pending ? `<div class="hint">${esc(p.pending)}</div>` : ''}</dd>
      <dt>Canonical</dt><dd class="ul-mono">${p.canonical ? esc(p.canonical) : '<span class="hint">None</span>'}${p.override ? '<div class="hint">Chosen on the page itself, kept as it is.</div>' : ''}</dd>
      <dt>Status</dt><dd>${pill(p.status)}</dd>
      <dt>Search engines</dt><dd>${p.noindex ? 'Asked not to list it (noindex)' : p.indexable ? 'May list it' : 'Not listed'}</dd>
      <dt>In the sitemap</dt><dd>${p.inSitemap ? 'Yes' + (p.lastmod ? ', last changed ' + esc(when(p.lastmod)) : '') : 'No'}</dd>
      <dt>Type</dt><dd>${esc(KIND[p.kind] || p.kind)}</dd>
    </dl>
    <h3>Earlier addresses</h3><ul class="ul-hist">${hist}</ul>
    ${redirectsIn.length ? `<h3>Redirects here</h3><ul class="ul-hist">${redirectsIn.map(x => `<li class="ul-mono">${esc(x.from)}</li>`).join('')}</ul>` : ''}
    <div class="ul-actions"></div></div>`);
  const d = drawer({ title: p.title || p.address, body });
  const act = body.querySelector('.ul-actions');
  const btn = (label, fn, cls = '') => { const b = h(`<button class="btn ${cls}" type="button">${esc(label)}</button>`); b.onclick = fn; act.append(b); };
  const done = () => { d.close(); reload(); };
  if (p.kind === 'file' && p.status !== 'deleted') act.append(h(`<a class="btn" href="${editUrl(p.file)}">Edit page</a>`));
  if (!canPages) return;
  if (p.canMove && p.status !== 'deleted') btn('Change address', () => changeAddress({ id: p.id, address: p.address, title: p.title }, done), 'btn-primary');
  if (p.status === 'published' && p.kind !== 'made') btn('Unpublish', () => unpublish(p, done));
  if (p.status === 'unpublished' && p.kind !== 'made') btn('Publish again', async () => {
    try { await api('urls/republish', { method: 'POST', json: { id: p.id } }); toast('Published again', 'ok'); done(); } catch (e) { fail(e); }
  });
  if (p.status === 'deleted' && p.kind !== 'made') btn('Restore', async () => {
    try { const r = await api('urls/restore', { method: 'POST', json: { id: p.id } }); toast(`Restored${r.removedRedirects.length ? ' · ' + plural(r.removedRedirects.length, 'redirect') + ' removed' : ''}. Publish to put it back live.`, 'ok'); done(); } catch (e) { fail(e); }
  });
  if (p.kind === 'file' && p.status !== 'deleted') btn('Delete', () => deletePage({ file: p.file, title: p.title, address: p.address }, done), 'btn-danger');
}

const linkList = links => links.length
  ? `<ul class="ul-list">${links.slice(0, 12).map(l => `<li><strong>${esc(l.title || l.address)}</strong> <span class="ul-mono hint">${esc(l.address)}</span> <span class="hint">· ${plural(l.count, 'link')}${l.made ? ' (blog content: follows at publish)' : ''}</span></li>`).join('')}${links.length > 12 ? `<li class="hint">and ${links.length - 12} more</li>` : ''}</ul>`
  : '<p class="hint">No other page links here.</p>';

// ---- change a page's address, with everything that will be updated. page: { id } or { file } (the Pages screen)
export async function changeAddress(page, done) {
  const form = h(`<form class="ul-change">
    <div class="field"><label for="ul-to">New address</label><div class="row"><span class="ul-mono hint">/</span><input id="ul-to" type="text" class="grow" autocomplete="off" value="${esc(String(page.address || '').replace(/^\//, ''))}"></div>
      <span class="hint">Folders with a slash, like <code>company/team</code>.</span></div>
    <label class="check"><input type="checkbox" name="links" checked> Update links to this page on every other page</label>
    <div class="ul-plan" aria-live="polite"><p class="hint">Type the new address to see what changes.</p></div></form>`);
  const input = form.querySelector('#ul-to'), plan = form.querySelector('.ul-plan');
  let ready = null, timer;
  const ident = page.id ? { id: page.id } : { file: page.file };
  const show = async () => {
    const to = input.value.trim();
    ready = null;
    if (!to || to.replace(/^\/+|\/+$/g, '') === String(page.address || '').replace(/^\/+|\/+$/g, '')) { plan.innerHTML = '<p class="hint">Type the new address to see what changes.</p>'; return; }
    try {
      const d = await api('urls/preview', { method: 'POST', json: { ...ident, to } });
      ready = d;
      plan.innerHTML = `<h3>What happens</h3><ul class="ul-list ul-plan__list">
        <li>Address: <span class="ul-mono">${esc(d.from)}</span> → <span class="ul-mono">${esc(d.to)}</span>. The title stays the same.</li>
        ${d.canonicalAfter ? `<li>Canonical and og:url: <span class="ul-mono">${esc(d.canonicalAfter)}</span></li>` : ''}
        ${d.redirects.map(r => `<li>Redirect ${esc(r.what)}: <span class="ul-mono">${esc(r.from)}</span> → <span class="ul-mono">${esc(r.to || 'Gone')}</span> (${r.code})</li>`).join('')}
        ${d.wasLive ? '' : '<li>No redirect: the old address was never live.</li>'}
        ${d.sitemap ? `<li>Sitemap: <span class="ul-mono">${esc(d.sitemap.remove)}</span> out, <span class="ul-mono">${esc(d.sitemap.add)}</span> in</li>` : ''}
        ${d.also.map(a => `<li>${esc(a)}</li>`).join('')}
        <li>${form.elements.links.checked ? `Links updated on ${plural(d.links.length, 'page')} (${plural(d.linkCount, 'link')}):` : 'Links on other pages are left as they are (publish still points them at the new address).'}</li></ul>
        ${form.elements.links.checked ? linkList(d.links) : ''}
        <p class="hint">Nothing changes on the live site until you publish.</p>`;
    } catch (e) { plan.innerHTML = `<p class="error-text">${esc(e.message)}</p>`; }
  };
  input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(show, 250); });
  form.elements.links.onchange = show;
  form.onsubmit = e => { e.preventDefault(); m.el.querySelector('.btn-primary').click(); };
  const m = modal({ title: `Change the address of ${page.title || page.address || 'this page'}`, body: form, size: 'wide', actions: [{ label: 'Cancel' }, {
    label: 'Change address', kind: 'primary', onClick: async () => {
      if (!ready) { await show(); if (!ready) return false; }
      const r = await api('urls/change', { method: 'POST', json: { ...ident, to: input.value.trim(), updateLinks: form.elements.links.checked } });
      toast(`Moved to ${r.to}${r.linksUpdated.length ? ` · links updated on ${plural(r.linksUpdated.length, 'page')}` : ''}`, 'ok');
      done && done(r);
    },
  }] });
  if (page.address) show();
}

// ---- delete a page: links to it are listed (never removed), an optional replacement gets a 301
export async function deletePage(page, done) {
  let info;
  try { info = await api('urls/delete-preview', { method: 'POST', json: page.id ? { id: page.id } : { path: page.file } }); } catch (e) { return fail(e); }
  const form = h(`<form><p><strong>${esc(info.title || info.address)}</strong> goes to the trash. Once you publish, <span class="ul-mono">${esc(info.address)}</span> leaves the sitemap and answers <strong>410 Gone</strong>, unless you send it to another page.</p>
    <div class="field ul-mt"><label for="ul-rep">Redirect it to (optional)</label><input id="ul-rep" type="text" placeholder="/another-page" autocomplete="off">
      <span class="hint">Only a page that replaces it. Never the home page by default.</span></div>
    <h3>Pages that link to it</h3>${linkList(info.links)}
    ${info.links.length ? '<p class="hint">Their links stay as they are: change them, or they lead to the removed page. They show in URL checks.</p>' : ''}</form>`);
  modal({ title: 'Delete this page?', body: form, size: 'wide', actions: [{ label: 'Cancel' }, {
    label: 'Delete', kind: 'danger', onClick: async () => {
      const replacement = form.querySelector('#ul-rep').value.trim();
      await api('pages/delete', { method: 'POST', json: { path: page.file, replacement } });
      toast('Deleted. It leaves the live site when you publish.', 'ok');
      done && done();
    },
  }] });
}

async function unpublish(p, done) {
  let info;
  try { info = await api('urls/delete-preview', { method: 'POST', json: { id: p.id } }); } catch (e) { return fail(e); }
  const form = h(`<form><p><span class="ul-mono">${esc(p.address)}</span> leaves the live site now (production is published), drops out of the sitemap and answers <strong>410 Gone</strong>. The draft stays.</p>
    <div class="field ul-mt"><label for="ul-rep2">Redirect it to (optional)</label><input id="ul-rep2" type="text" placeholder="/another-page" autocomplete="off"></div>
    <h3>Pages that link to it</h3>${linkList(info.links)}</form>`);
  modal({ title: `Unpublish ${p.title || p.address}?`, body: form, size: 'wide', actions: [{ label: 'Cancel' }, {
    label: 'Unpublish', kind: 'danger', onClick: async () => {
      await api('urls/unpublish', { method: 'POST', json: { id: p.id, replacement: form.querySelector('#ul-rep2').value.trim() } });
      toast('Unpublished', 'ok'); done();
    },
  }] });
}

// ---- add or edit a redirect (loops refused and chains shortened on the server)
function redirectForm(x, reload) {
  const form = h(`<form>
    <div class="field"><label for="ul-from">From</label><input id="ul-from" type="text" placeholder="/old-page" autocomplete="off" value="${esc(x ? x.from : '')}"></div>
    <div class="field"><label for="ul-code">Answer</label><select id="ul-code" class="input"><option value="301">301 Moved permanently</option><option value="410">410 Gone</option></select></div>
    <div class="field" data-to><label for="ul-dest">To</label><input id="ul-dest" type="text" placeholder="/new-page or https://…" autocomplete="off" value="${esc(x ? x.to : '')}">
      <span class="hint">An address on this site, or a full address on another.</span></div>
    <p class="error-text" role="alert" hidden></p></form>`);
  const code = form.querySelector('#ul-code'), err = form.querySelector('.error-text');
  code.value = String(x ? x.code : 301);
  const sync = () => { form.querySelector('[data-to]').hidden = code.value === '410'; };
  code.onchange = sync; sync();
  form.onsubmit = e => { e.preventDefault(); m.el.querySelector('.btn-primary').click(); };
  const m = modal({ title: x ? 'Edit redirect' : 'Add redirect', body: form, actions: [{ label: 'Cancel' }, {
    label: 'Save', kind: 'primary', onClick: async () => {
      err.hidden = true;
      try {
        const r = await api('urls/redirects', { method: 'POST', json: { id: x ? x.id : '', from: form.querySelector('#ul-from').value, to: form.querySelector('#ul-dest').value, code: +code.value } });
        toast(r.notes.length ? r.notes.join(' ') : 'Redirect saved. It goes live when you publish.', 'ok');
        reload();
      } catch (e) { err.textContent = e.message; err.hidden = false; return false; }
    },
  }] });
}

// ---- the trailing slash, with a preview of what changes
function slashCard(data, reload) {
  const card = h(`<section class="card ul-block"><div class="card__head"><h2>Trailing slash</h2></div><div class="ul-pad">
    <fieldset class="ul-seg"><legend class="sr-only">Page addresses</legend>
      <label class="ul-seg__opt"><input type="radio" name="slash" value="1"${data.slash ? ' checked' : ''}><span><strong>With a slash</strong><span class="ul-mono hint">/about/</span></span></label>
      <label class="ul-seg__opt"><input type="radio" name="slash" value="0"${data.slash ? '' : ' checked'}><span><strong>Without</strong><span class="ul-mono hint">/about</span></span></label></fieldset>
    <div class="ul-slash" aria-live="polite"><p class="hint">Every page uses one form; the other form redirects to it with a 301.</p></div></div></section>`);
  const out = card.querySelector('.ul-slash');
  card.querySelectorAll('input[name=slash]').forEach(r => r.onchange = async () => {
    const want = r.value === '1';
    if (want === data.slash) { out.innerHTML = '<p class="hint">Every page uses one form; the other form redirects to it with a 301.</p>'; return; }
    try {
      const d = await api('urls/slash-preview', { method: 'POST', json: { trailingSlash: want } });
      out.innerHTML = `<h3>What changes</h3><ul class="ul-list">${d.updates.map(u => `<li>${esc(u)}</li>`).join('')}</ul>
        ${d.note ? `<p class="notice notice-warn">${esc(d.note)}</p>` : ''}
        ${d.sample.length ? `<div class="ul-scroll"><table class="table ul-table ul-table--compact"><thead><tr><th>Page</th><th>Now</th><th>After</th></tr></thead><tbody>${d.sample.map(s => `<tr><td data-label="Page">${esc(s.title || s.address)}</td><td data-label="Now" class="ul-mono">${esc(s.before)}</td><td data-label="After" class="ul-mono">${esc(s.after)}</td></tr>`).join('')}</tbody></table></div>${d.count > d.sample.length ? `<p class="hint">and ${d.count - d.sample.length} more</p>` : ''}` : ''}
        <div class="row ul-mt"><button class="btn btn-primary" type="button" data-apply>Use ${want ? 'a trailing slash' : 'no trailing slash'}</button><button class="btn" type="button" data-cancel>Keep as it is</button></div>`;
      out.querySelector('[data-cancel]').onclick = () => { card.querySelector(`input[value="${data.slash ? 1 : 0}"]`).checked = true; out.innerHTML = ''; };
      out.querySelector('[data-apply]').onclick = async () => {
        try { await api('urls/slash', { method: 'POST', json: { trailingSlash: want } }); toast('Saved. Publish to bring the live site in step.', 'ok'); reload(); } catch (e) { fail(e); }
      };
    } catch (e) { fail(e); }
  });
  return card;
}

export default { id: 'urls', label: 'URLs', view };
