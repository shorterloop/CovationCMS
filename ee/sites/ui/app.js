// The Sites screen: every site on this server, and what can be done with it.
import { ago, api, confirmBox, copyText, esc, fail, formBox, go, h, modal, popMenu, size, toast, when } from '/admin/common.js';

const root = document.getElementById('root');
const iso = t => new Date(t * 1000).toISOString();
const past = t => `<span title="${esc(when(iso(t)))}">${esc(ago(iso(t)))}</span>`;
const WHY = { nightly: 'Nightly', update: 'Before an update', manual: 'Made by you', deleted: 'Before it was deleted' };
let state = {}, shown = '';

// ---- signing in
function door(title, text, fields, button, onSave) {
  root.innerHTML = `<div class="setup"><div class="setup__card sp sp-door">
    <div class="setup__brand"><img src="/admin/brand/logo-color.svg" alt="Covation Labs"></div>
    <h1>${title}</h1><p class="sub" style="margin:6px 0 18px">${text}</p>
    <form><div class="msg" role="alert"></div>${fields}<button class="btn btn-primary btn-lg" style="width:100%">${button}</button></form></div></div>`;
  const form = root.querySelector('form'), msg = root.querySelector('.msg'), btn = form.querySelector('button');
  form.onsubmit = async e => {
    e.preventDefault();
    btn.disabled = true;
    try { await onSave(Object.fromEntries(new FormData(form))); shown = ''; await refresh(); }
    catch (err) { msg.innerHTML = `<div class="error">${esc(err.message)}</div>`; btn.disabled = false; }
  };
  form.querySelector('input').focus();
}
const input = (name, label, type, more, hint = '') =>
  `<div class="field"><label for="in-${name}">${label}</label><input id="in-${name}" name="${name}" type="${type}" required ${more}>${hint && `<span class="hint">${hint}</span>`}</div>`;

const signIn = () => door('Sign in to Sites', 'The control panel for the sites on this server.',
  input('email', 'Email', 'email', 'autocomplete="username"') + input('password', 'Password', 'password', 'autocomplete="current-password"'),
  'Sign in', v => api('login', { method: 'POST', json: v }));
const firstTime = code => door('Set up Sites', 'Create the first account. It can create, change and delete every site on this server.',
  (code ? input('code', 'Setup code', 'text', 'autocomplete="off"', 'It is in the terminal or log the control panel runs in.') : '') +
  input('email', 'Email', 'email', 'autocomplete="username"') + input('password', 'Password', 'password', 'autocomplete="new-password" minlength="12"', 'At least 12 characters.'),
  'Create the account', v => api('setup', { method: 'POST', json: v }));

// ---- doing something that takes a while: the dialog follows it, and closing the dialog does not stop it
async function run(path, json, done = '') {
  const { job } = await api(path, { method: 'POST', json });
  const m = modal({ title: 'Working…', body: '<p class="what"></p><div class="sp-bar"><i></i></div><p class="sp-quiet" style="margin-top:12px">You can close this. The work goes on.</p>' });
  for (let misses = 0; ;) {
    let j;
    try { j = await api('job?id=' + job); misses = 0; } catch (err) { if (err.status || ++misses > 10) { m.close(); throw err; } }
    if (j) {
      m.el.querySelector('h2').textContent = j.title;
      m.body.querySelector('.what').textContent = j.message === 'Starting…' ? '' : j.message;
      if (j.state !== 'running') {
        m.close();
        await refresh();
        if (j.state === 'failed') {
          modal({ title: 'That did not work', body: h(`<p>${esc(j.error)}</p>`), actions: [{ label: 'Close', kind: 'primary' }] });
          return null;
        }
        if (done) toast(done);
        return j.result || {};
      }
    }
    await new Promise(r => setTimeout(r, 500));
  }
}
const act = (path, json, done) => run(path, json, done).catch(fail);

// ---- words for a site's state
function badges(s) {
  const out = [];
  if (s.state === 'paused') out.push(['Paused', '']);
  else if (s.running === 'problem') out.push(['Not running', 'danger']);
  else if (s.running !== 'running') out.push(['Starting', '']);
  else if (s.setupNeeded) out.push(['Waiting for its owner', 'warn']);
  else out.push(['Running', 'ok']);
  if (s.copy) out.push(['Copy', 'brand']);
  if (s.problems.length || s.backupProblem || Object.keys(s.taken).length) out.push(['Needs a look', 'warn']);
  return out.map(([t, k]) => `<span class="badge ${k ? 'badge-' + k : ''}">${t}</span>`).join(' ');
}

// ---- the list
function list() {
  const { sites, trash } = state;
  const behind = sites.filter(s => s.outdated).length;
  const el = h(`<main class="sp"><div class="sp-head"><h1>Sites</h1>
    ${sites.length ? '<button class="btn do-bring">Bring in a site</button><button class="btn btn-primary do-new">New site</button>' : ''}</div>
    ${state.needsDatabase ? '<div class="sp-note"><span>Connect the database server first. Each site then gets its own database in it.</span><button class="btn btn-sm do-db">Connect it</button></div>' : ''}
    ${behind ? `<div class="sp-note"><span>${behind === 1 ? 'One site runs' : behind + ' sites run'} another version than ${esc(state.version)}. Each one is backed up first, and goes back by itself if the new version does not start.</span><button class="btn btn-sm do-upd">Update all</button></div>` : ''}
    <div class="sp-gap"><section class="card list"></section></div></main>`);
  const box = el.querySelector('.list');
  if (!sites.length) {
    box.innerHTML = `<div class="empty"><strong style="font-weight:500">No sites yet</strong>Each site has its own pages, themes, people and database.
      <div style="margin-top:16px;display:flex;gap:8px;justify-content:center;flex-wrap:wrap"><button class="btn btn-primary do-new">Create a site</button><button class="btn do-bring">Bring in a site</button></div></div>`;
  } else {
    box.innerHTML = `<table class="table"><thead><tr><th>Site</th><th>State</th><th class="sp-wide">Published</th><th></th></tr></thead><tbody>${sites.map(s => `
      <tr><td><div class="title"><a href="/admin/site/${s.id}">${esc(s.name)}</a></div><div class="sub">${esc(s.live.replace(/^https?:\/\//, ''))}</div></td>
      <td>${badges(s)}</td><td class="sp-wide sub">${s.published ? esc(ago(s.published)) : 'Not yet'}</td>
      <td class="actions">${s.state === 'running' && !s.setupNeeded ? `<a class="btn btn-sm" href="${esc(s.admin)}" target="_blank" rel="noopener">Open admin</a>` : `<a class="btn btn-sm" href="/admin/site/${s.id}">Details</a>`}</td></tr>`).join('')}</tbody></table>`;
  }
  if (trash.length) {
    el.querySelector('.sp-gap').append(h(`<section class="card"><div class="card__head"><h2>Trash</h2></div><table class="table"><tbody>${trash.map(s => `
      <tr><td><div class="title">${esc(s.name)}</div><div class="sub">Deleted ${esc(ago(iso(s.deleted)))}. Removed for good after 30 days.</div></td>
      <td class="actions"><button class="btn btn-sm do-back" data-id="${s.id}">Bring back</button> <button class="btn btn-sm btn-danger do-purge" data-id="${s.id}">Remove now</button></td></tr>`).join('')}</tbody></table></section>`));
  }
  const on = (c, fn) => el.querySelectorAll('.' + c).forEach(b => { b.onclick = fn; });
  on('do-new', create);
  on('do-db', connect);
  on('do-bring', e => popMenu(e.currentTarget, [
    { label: 'From a folder on this server', onClick: bringFolder }, { label: 'From its database', onClick: bringDatabase }]));
  on('do-back', e => act('site/undelete', { id: +e.currentTarget.dataset.id }, 'The site is back'));
  on('do-purge', e => typed(trash.find(s => s.id === +e.currentTarget.dataset.id), 'site/purge', 'Remove for good',
    'Its pages, pictures, database and every backup are deleted. This cannot be undone.', 'The site is removed'));
  on('do-upd', async () => {
    if (await confirmBox('Update all sites?', 'They are updated one after another. Each is offline for a few seconds. The first one that fails stops the rest.', { ok: 'Update all' })) act('sites/update', {}, 'All sites are up to date');
  });
  return el;
}

const nameField = { name: 'name', label: 'Name', placeholder: 'Harbor Coffee' };
async function follow(job) {
  const r = await job;
  if (r && r.id) go('/admin/site/' + r.id);
}
async function create() {
  if (state.needsDatabase && !await connect()) return;
  const fields = [{ ...nameField, hint: 'Its address is made from it. You can change the name later.' }];
  if (state.templates.length > 1) fields.push({ name: 'template', label: 'Start from', type: 'select', options: state.templates.map(t => [t.id, t.name]) });
  const v = await formBox('New site', fields, { ok: 'Create' });
  if (v) follow(act('sites/create', v));
}
const ASIDE = 'Everything is copied. The site you bring in stays as it is, and the copy only publishes on this server until you make it the main site.';
async function bringFolder() {
  const v = await formBox('Bring in a site from a folder', [nameField,
    { name: 'folder', label: 'Folder', placeholder: '/srv/harbor', hint: 'The folder with site/ and cms-data/ in it, on this server.' }], { ok: 'Copy it here', intro: ASIDE });
  if (v) follow(act('sites/bring-in', v));
}
async function bringDatabase() {
  const v = await formBox('Bring in a site from its database', [nameField,
    { name: 'host', label: 'Database server', placeholder: 'db.example.com:3306' }, { name: 'database', label: 'Database name' },
    { name: 'user', label: 'User' }, { name: 'password', label: 'Password', type: 'password', hint: 'Used once, to read it. It is not kept.' },
    { name: 'prefix', label: 'Table prefix', value: 'cms_' }], { ok: 'Copy it here', intro: ASIDE });
  if (v) follow(act('sites/bring-in', v));
}

// The name has to be typed: a click is too easy for this. Resolves true once it is done.
async function typed(s, path, label, text, done) {
  const v = await formBox(`${label}: ${s.name}`, [{ name: 'name', label: `Type “${s.name}” to go on` }], {
    ok: label, intro: esc(text), onSave: x => { if (x.name.trim() !== s.name) throw new Error('That is not the name of the site'); } });
  return !!v && !!await act(path, { id: s.id, name: v.name }, done);
}

// ---- one site
async function site(id) {
  const s = await api('site?id=' + id);
  const note = (text, kind = '', button = '') => `<div class="sp-note ${kind}"><span>${text}</span>${button}</div>`;
  const live = s.state === 'running' && s.running === 'running', gone = s.state === 'trash';
  const el = h(`<main class="sp"><a class="sp-back" href="/admin">All sites</a>
    <div class="sp-head"><div><h1>${esc(s.name)}</h1><div style="margin-top:6px">${gone ? '<span class="badge">In the trash</span>' : badges(s)}</div></div>
      ${live ? `<a class="btn" href="${esc(s.live)}" target="_blank" rel="noopener">View site</a>` : ''}
      ${live && !s.setupNeeded ? `<a class="btn btn-primary" href="${esc(s.admin)}" target="_blank" rel="noopener">Open admin</a>` : ''}
      ${s.state === 'paused' ? '<button class="btn btn-primary do-start">Start</button>' : ''}
      ${gone ? '' : '<button class="btn do-more" aria-haspopup="menu">More</button>'}</div>
    ${s.error && !live ? note(`${esc(s.error)} It is tried again by itself.`, 'is-bad', '<button class="btn btn-sm do-restart">Try now</button>') : ''}
    ${s.setup && live ? note('Send this link to the person who will own the site. It lets them create the first account, and stops working after that.', '', '<button class="btn btn-sm do-owner">Copy the setup link</button>') : ''}
    ${s.copy && !gone ? note('This is a copy. It publishes only on this server, sends no form or report emails, and its domain is not used.', '', live ? '<button class="btn btn-sm do-main">Make it the main site</button>' : '') : ''}
    ${Object.entries(s.taken).map(([d, n]) => note(`${esc(d)} already belongs to ${esc(n)}, so it does not lead here.`, 'is-warn')).join('')}
    ${s.problems.map(p => note('A feature did not load: ' + esc(p), 'is-warn')).join('')}
    ${s.backupProblem ? note(esc(s.backupProblem), 'is-bad') : ''}
    ${s.outdated && !gone ? note(`Version ${esc(state.version)} is ready for this site.`, '', '<button class="btn btn-sm do-update">Update</button>') : ''}
    <div class="sp-gap">
    <section class="card"><div class="card__body"><dl class="sp-facts">
      <dt>Address</dt><dd><a href="${esc(s.address)}" target="_blank" rel="noopener">${esc(s.address)}</a></dd>
      <dt>Domain</dt><dd>${s.domain ? esc(s.domain) : '<span class="sub">None yet. Set it in the site’s own settings, then point its DNS at this server.</span>'}</dd>
      <dt>Published</dt><dd>${s.published ? esc(ago(s.published)) : 'Not yet'}</dd>
      <dt>Version</dt><dd>${esc(s.version)}</dd>
      <dt>Created</dt><dd>${past(s.created)}</dd>
      <dt>Folder</dt><dd class="mono">${esc(s.folder)}</dd></dl></div></section>
    <section class="card"><div class="card__head"><h2 style="flex:1">Backups</h2>${gone ? '' : '<button class="btn btn-sm do-backup">Back up now</button>'}</div>
      ${s.backups.length ? `<table class="table"><tbody>${s.backups.map(b => `<tr><td>${esc(when(iso(b.time)))}<div class="sub">${WHY[b.why] || esc(b.why)}, ${size(b.size)}</div></td>
        <td class="actions"><button class="btn btn-sm do-bk" data-name="${esc(b.name)}" aria-haspopup="menu">Use</button></td></tr>`).join('')}</tbody></table>`
      : '<div class="card__body sub">None yet. One is made every night.</div>'}</section>
    <section class="card"><div class="card__head"><h2>What happened</h2></div><div class="card__body">${log(s.events)}</div></section></div></main>`);
  const on = (c, fn) => el.querySelectorAll('.' + c).forEach(b => { b.onclick = fn; });
  const me = { id: s.id };
  on('do-start', () => act('site/start', me, 'The site is running'));
  on('do-restart', () => act('site/restart', me, 'The site is running'));
  on('do-owner', () => copyText(s.setup).then(() => toast('Copied')));
  on('do-backup', () => act('site/backup', me, 'The backup is made'));
  on('do-update', () => act('site/update', me, 'The site is up to date'));
  on('do-main', async () => {
    if (await confirmBox('Make it the main site?', 'Its domain leads here, and publishing sends pages to the hosts it is connected to. Switch the old one off first.', { ok: 'Make it the main site' })) act('site/main', me, 'This is the main site now');
  });
  on('do-bk', e => {
    const name = e.currentTarget.dataset.name;
    popMenu(e.currentTarget, [
      { label: 'Restore as a new site', onClick: async () => {
        const v = await formBox('Restore as a new site', [{ ...nameField, value: s.name + ' (restored)' }], { ok: 'Restore', intro: 'The site you have now is not touched. Once the restored one looks right, make it the main site.' });
        if (v) follow(act('site/restore', { ...me, backup: name, name: v.name }));
      } },
      { label: 'Download', onClick: async () => {
        if (await confirmBox('Download this backup?', 'The file holds everything on the site, with its saved keys and the fingerprints of its passwords. Keep it somewhere safe.', { ok: 'Download' })) location.href = `/admin/api/backup/download?id=${s.id}&backup=${encodeURIComponent(name)}`;
      } }, '-',
      { label: 'Delete', onClick: async () => {
        if (await confirmBox('Delete this backup?', 'It cannot be brought back.', { ok: 'Delete', danger: true })) api('backup/delete', { method: 'POST', json: { ...me, backup: name } }).then(refresh).catch(fail);
      } }]);
  });
  on('do-more', e => popMenu(e.currentTarget, [
    { label: 'Rename', onClick: () => formBox('Rename', [{ ...nameField, value: s.name, hint: 'Its address stays the same.' }], { onSave: async v => { await api('site/rename', { method: 'POST', json: { ...me, ...v } }); } }).then(v => v && refresh()).catch(fail) },
    ...(s.state === 'running' ? [{ label: 'Restart', onClick: () => act('site/restart', me, 'The site is running') },
      { label: 'Pause', onClick: async () => { if (await confirmBox('Pause this site?', 'Visitors see a short notice, and nobody can sign in to it, until you start it again.', { ok: 'Pause' })) act('site/pause', me, 'The site is paused'); } }] : []),
    ...(s.previous ? [{ label: 'Go back to version ' + s.previous, onClick: () => act('site/update', { ...me, back: true }, 'The site runs the earlier version') }] : []),
    '-', { label: 'Delete', onClick: async () => {
      if (await typed(s, 'site/delete', 'Delete', 'The site goes offline now. You can bring it back for 30 days.', 'The site is in the trash')) go('/admin');
    } }]));
  return el;
}

const log = events => events.length ? `<ul class="sp-log">${events.map(e => `<li><span class="sub">${past(e.time)}</span><span>${e.site ? esc(e.site) + ': ' : ''}${esc(e.what)}${e.who ? ` <span class="sub">${esc(e.who)}</span>` : ''}</span></li>`).join('')}</ul>` : '<span class="sub">Nothing yet.</span>';

// ---- settings
const connect = () => formBox('Connect the database server', [
  { name: 'host', label: 'Server', value: 'localhost', hint: 'With a port when it is not 3306: db.example.com:3307' }, { name: 'user', label: 'User', value: 'root' },
  { name: 'password', label: 'Password', type: 'password' }], {
  ok: 'Connect', intro: 'MySQL or MariaDB. This user must be allowed to create databases and users. Its password is kept encrypted, and no site can read it.',
  onSave: v => api('settings/database', { method: 'POST', json: v }) }).then(async v => { if (v) { toast('Connected'); await refresh(); } return v; }).catch(fail);

async function settings() {
  const s = await api('settings');
  const el = h(`<main class="sp"><div class="sp-head"><h1>Settings</h1></div><div class="sp-gap">
    <section class="card"><div class="card__body"><dl class="sp-facts">
      <dt>Address</dt><dd>${esc(s.base)} <button class="btn-link do-addr">Change</button></dd>
      <dt>Database server</dt><dd>${s.mysql ? `${esc(s.mysql.host)}, as ${esc(s.mysql.user)}` : 'Not connected'} <button class="btn-link do-db">${s.mysql ? 'Change' : 'Connect'}</button></dd>
      <dt>Version</dt><dd>${esc(state.version)}</dd><dt>Folder</dt><dd class="mono">${esc(s.home)}</dd></dl></div></section>
    <section class="card"><div class="card__head"><h2 style="flex:1">People</h2><button class="btn btn-sm do-add">Add a person</button></div>
      <table class="table"><tbody>${s.people.map(p => `<tr><td>${esc(p.email)}${p.email === s.me ? ' <span class="sub">you</span>' : ''}</td><td class="actions">
        ${p.email === s.me ? '<button class="btn btn-sm do-pw">Change password</button>' : `<button class="btn btn-sm do-rm" data-who="${esc(p.email)}">Remove</button>`}</td></tr>`).join('')}</tbody></table>
      <div class="card__foot sub">They can do everything here. People who only work on one site get their account in that site.</div></section>
    <section class="card"><div class="card__head"><h2>What happened</h2></div><div class="card__body">${log(s.events)}</div></section></div></main>`);
  el.querySelector('.do-db').onclick = connect;
  el.querySelector('.do-addr').onclick = async () => {
    const v = await formBox('Address of this control panel', [{ name: 'base', label: 'Address', value: s.base }], {
      ok: 'Change', intro: 'Each site’s admin gets an address in front of it: with https://sites.example.com, Harbor becomes https://harbor.sites.example.com. Point both the address and *.sites.example.com at this server first. Every site restarts.' });
    if (v) act('settings/address', v, 'The address is changed');
  };
  el.querySelector('.do-add').onclick = () => formBox('Add a person', [{ name: 'email', label: 'Email', type: 'email' },
    { name: 'password', label: 'Password', type: 'password', hint: 'At least 12 characters. Give it to them yourself; they can change it here.' }],
  { ok: 'Add', onSave: v => api('people/add', { method: 'POST', json: v }) }).then(v => v && refresh()).catch(fail);
  el.querySelector('.do-pw').onclick = () => formBox('Change your password', [{ name: 'current', label: 'Current password', type: 'password' },
    { name: 'password', label: 'New password', type: 'password', hint: 'At least 12 characters. You are signed out everywhere else.' }],
  { onSave: v => api('password', { method: 'POST', json: v }) }).then(v => v && toast('Your password is changed'));
  el.querySelectorAll('.do-rm').forEach(b => { b.onclick = async () => {
    if (await confirmBox('Remove this person?', `${esc(b.dataset.who)} can no longer sign in here.`, { ok: 'Remove', danger: true })) api('people/remove', { method: 'POST', json: { email: b.dataset.who } }).then(refresh).catch(fail);
  }; });
  return el;
}

// ---- drawing. Redrawn only when something changed, and never under an open dialog or menu.
let drawing = 0;
async function draw() {
  const mine = ++drawing;
  const path = location.pathname.replace(/\/+$/, ''), m = path.match(/^\/admin\/site\/(\d+)$/);
  let page;
  if (m) {
    try { page = await site(m[1]); }
    catch (err) { if (err.status !== 400) throw err; page = h('<main class="sp"><a class="sp-back" href="/admin">All sites</a><div class="card empty">There is no such site.</div></main>'); }
  } else page = path === '/admin/settings' ? await settings() : list();
  if (mine !== drawing) return;                            // another page was opened while this one loaded
  const tab = (href, text, on) => `<a href="${href}" ${on ? 'aria-current="page"' : ''}>${text}</a>`;
  const top = h(`<header class="sp-top"><a href="/admin"><img src="/admin/brand/logo-color.svg" alt="Covation Labs"></a>
    <nav>${tab('/admin', 'Sites', path !== '/admin/settings')}${tab('/admin/settings', 'Settings', path === '/admin/settings')}</nav>
    <button class="btn btn-ghost btn-sm" title="${esc(state.me)}">Sign out</button></header>`);
  top.querySelector('button').onclick = () => api('logout', { method: 'POST', json: {} }).then(() => { shown = ''; return refresh(); }).catch(fail);
  root.replaceChildren(top, page);
  document.title = m ? (page.querySelector('h1')?.textContent || 'Site') + ' · Sites' : 'Sites';
}
async function refresh() {
  state = await api('state');
  const now = JSON.stringify(state);
  if (state.setup || state.signIn) {
    if (shown !== now) { shown = now; if (state.setup) firstTime(state.codeNeeded); else signIn(); }
    return;
  }
  shown = now;
  await draw();
}
async function look() {
  if (document.hidden || document.querySelector('.modal-back, .menu') || !state.me) return;
  try {
    if (JSON.stringify(await api('state')) !== shown) await refresh();
  } catch { /* the next look tries again */ }
}

addEventListener('popstate', () => draw().catch(fail));
addEventListener('cms:navigate', () => { draw().catch(fail); scrollTo(0, 0); });
document.addEventListener('click', e => {
  const a = e.target.closest('a[href^="/admin"]');
  if (!a || a.target || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
  e.preventDefault();
  go(a.getAttribute('href'));
});
setInterval(look, 4000);
refresh().catch(err => { root.innerHTML = `<main class="sp"><div class="error">${esc(err.message)}</div></main>`; });
