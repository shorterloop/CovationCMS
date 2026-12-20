// What there is to see and do with sites: the list, one site, and the settings. Two places show these screens: the control
// panel (app.js), and the admin of the CMS that runs the sites (section.js). place says which, and how to ask and redraw there.
import { ago, api, confirmBox, copyText, esc, fail, formBox, go, h, modal, popMenu, size, toast, when } from '/admin/common.js';

export const place = { api: '', home: '/admin', inside: false, state: {}, refresh: async () => {} };
const ask = (route, opts) => api(place.api + route, opts);
const iso = t => new Date(t * 1000).toISOString();
const past = t => `<span title="${esc(when(iso(t)))}">${esc(ago(iso(t)))}</span>`;
const WHY = { nightly: 'Nightly', update: 'Before an update', manual: 'Made by you', deleted: 'Before it was deleted' };

// ---- doing something that takes a while: the dialog follows it, and closing the dialog does not stop it
export async function run(path, json, done = '') {
  const { job } = await ask(path, { method: 'POST', json });
  const m = modal({ title: 'Working…', body: '<p class="what"></p><div class="sp-bar"><i></i></div><p class="sp-quiet" style="margin-top:12px">You can close this. The work goes on.</p>' });
  for (let misses = 0; ;) {
    let j;
    try { j = await ask('job?id=' + job); misses = 0; } catch (err) { if (err.status || ++misses > 10) { m.close(); throw err; } }
    if (j) {
      m.el.querySelector('h2').textContent = j.title;
      m.body.querySelector('.what').textContent = j.message === 'Starting…' ? '' : j.message;
      if (j.state !== 'running') {
        m.close();
        await place.refresh();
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
export const act = (path, json, done) => run(path, json, done).catch(fail);

// ---- words for a site's state
function badges(s) {
  const out = [];
  if (s.state === 'paused') out.push(['Paused', '']);
  else if (s.running === 'problem') out.push(['Not running', 'danger']);
  else if (s.running !== 'running') out.push(['Starting', '']);
  else if (s.setupNeeded && !place.inside) out.push(['Waiting for its owner', 'warn']);
  else out.push(['Running', 'ok']);
  if (s.copy) out.push(['Copy', 'brand']);
  if (s.problems.length || s.backupProblem || Object.keys(s.taken).length) out.push(['Needs a look', 'warn']);
  return out.map(([t, k]) => `<span class="badge ${k ? 'badge-' + k : ''}">${t}</span>`).join(' ');
}

// ---- the list
export function list() {
  const { sites, trash } = place.state;
  const behind = sites.filter(s => s.outdated).length;
  const own = place.inside && place.state.main, some = sites.length || own;
  const el = h(`<div class="sp"><div class="sp-head"><h1>Sites</h1>
    ${own ? `<a class="btn" href="${place.home}/settings">Settings</a>` : ''}
    ${some ? '<button class="btn do-bring">Bring in a site</button><button class="btn btn-primary do-new">New site</button>' : ''}</div>
    ${place.state.needsDatabase ? '<div class="sp-note"><span>Connect the database server first. Each site then gets its own database in it.</span><button class="btn btn-sm do-db">Connect it</button></div>' : ''}
    ${behind ? `<div class="sp-note"><span>${behind === 1 ? 'One site runs' : behind + ' sites run'} another version than ${esc(place.state.version)}. Each one is backed up first, and goes back by itself if the new version does not start.</span><button class="btn btn-sm do-upd">Update all</button></div>` : ''}
    <div class="sp-gap"><section class="card list"></section></div></div>`);
  const box = el.querySelector('.list');
  if (!some) {
    box.innerHTML = `<div class="empty"><strong style="font-weight:500">No sites yet</strong>Each site has its own pages, themes, people and database.
      <div style="margin-top:16px;display:flex;gap:8px;justify-content:center;flex-wrap:wrap"><button class="btn btn-primary do-new">Create a site</button><button class="btn do-bring">Bring in a site</button></div></div>`;
  } else {
    box.innerHTML = `<table class="table"><thead><tr><th>Site</th><th>State</th><th class="sp-wide">Published</th><th></th></tr></thead><tbody>${own ? `
      <tr><td><div class="title">${esc(own.name)}</div><div class="sub">${esc(own.live.replace(/^https?:\/\//, ''))}</div></td>
      <td><span class="badge badge-ok">Running</span> <span class="badge">This site</span></td><td class="sp-wide sub">${own.published ? esc(ago(own.published)) : 'Not yet'}</td>
      <td class="actions"></td></tr>` : ''}${sites.map(s => `
      <tr><td><div class="title"><a href="${place.home}/site/${s.id}">${esc(s.name)}</a></div><div class="sub">${s.live ? esc(s.live.replace(/^https?:\/\//, '')) : 'No domain yet'}</div></td>
      <td>${badges(s)}</td><td class="sp-wide sub">${s.published ? esc(ago(s.published)) : 'Not yet'}</td>
      <td class="actions">${s.state === 'running' && canOpen(s) ? `<a class="btn btn-sm" ${way(s)}>Open admin</a>` : `<a class="btn btn-sm" href="${place.home}/site/${s.id}">Details</a>`}</td></tr>`).join('')}</tbody></table>`;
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
  if (r && r.id) go(place.home + '/site/' + r.id);
}
async function create() {
  if (place.state.needsDatabase && !await connect()) return;
  const fields = [{ ...nameField, hint: 'Its address is made from it. You can change the name later.' }];
  if (place.state.templates.length > 1) fields.push({ name: 'template', label: 'Start from', type: 'select', options: place.state.templates.map(t => [t.id, t.name]) });
  // From inside the CMS there is no setup screen to ask who the site is for, so it is asked here.
  if (place.inside) fields.push({ name: 'audience', label: 'Who it is for', type: 'textarea', placeholder: 'Owners of small cafés who roast their own beans' },
    { name: 'purpose', label: 'What it is for', type: 'textarea', placeholder: 'To get them to order a tasting box', hint: 'Claude writes with this in mind. You can change it in Guidelines.' });
  const v = await formBox('New site', fields, { ok: 'Create', onSave: x => {
    const missing = !x.name.trim() ? 'Give the site a name' : place.inside && !x.audience.trim() ? 'Say who the site is for' : place.inside && !x.purpose.trim() ? 'Say what the site is for' : '';
    if (missing) throw new Error(missing);
  } });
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

// ---- who may open a site, when the CMS that runs it signs them in
const canOpen = s => place.inside || !s.setupNeeded;
const way = s => place.inside ? `href="/_sites/go?id=${s.id}"` : `href="${esc(s.admin)}" target="_blank" rel="noopener"`;
function whoCard(s) {
  const el = h(`<section class="card"><div class="card__head"><h2>Who can open it</h2></div><table class="table"><tbody>${s.access.map(p => `
    <tr><td><div class="title">${esc(p.name || p.login)}</div>${p.name ? `<div class="sub">${esc(p.login)}</div>` : ''}</td>
    <td class="actions">${p.all ? '<span class="sub">Every site</span>' : `<select aria-label="Role of ${esc(p.login)} on this site" data-who="${esc(p.login)}">
      <option value="">No access</option>${s.roles.map(([id, name]) => `<option value="${esc(id)}"${id === p.role ? ' selected' : ''}>${esc(name)}</option>`).join('')}</select>`}</td></tr>`).join('')}</tbody></table>
    <div class="card__foot sub">These are the people of this CMS. They sign in once and switch between sites. Someone who should only work on this site can get an account in the site itself.</div></section>`);
  el.querySelectorAll('select').forEach(x => {
    let was = x.value;
    x.onchange = async () => {
      x.disabled = true;
      try {
        await ask('site/access', { method: 'POST', json: { id: s.id, login: x.dataset.who, role: x.value } });
        was = x.value;
        toast(was ? 'They can open it now' : 'They can no longer open it', 'ok');
      } catch (err) { x.value = was; fail(err); }
      x.disabled = false;
    };
  });
  return el;
}

// ---- one site
export async function site(id) {
  const s = await ask('site?id=' + id);
  const note = (text, kind = '', button = '') => `<div class="sp-note ${kind}"><span>${text}</span>${button}</div>`;
  const live = s.state === 'running' && s.running === 'running', gone = s.state === 'trash';
  const el = h(`<div class="sp"><a class="sp-back" href="${place.home}">All sites</a>
    <div class="sp-head"><div><h1>${esc(s.name)}</h1><div style="margin-top:6px">${gone ? '<span class="badge">In the trash</span>' : badges(s)}</div></div>
      ${live && s.live ? `<a class="btn" href="${esc(s.live)}" target="_blank" rel="noopener">View site</a>` : ''}
      ${live && canOpen(s) ? `<a class="btn btn-primary" ${way(s)}>Open admin</a>` : ''}
      ${s.state === 'paused' ? '<button class="btn btn-primary do-start">Start</button>' : ''}
      ${gone ? '' : '<button class="btn do-more" aria-haspopup="menu">More</button>'}</div>
    ${s.error && !live ? note(`${esc(s.error)} It is tried again by itself.`, 'is-bad', '<button class="btn btn-sm do-restart">Try now</button>') : ''}
    ${s.setup && live && !place.inside ? note('Send this link to the person who will own the site. It lets them create the first account, and stops working after that.', '', '<button class="btn btn-sm do-owner">Copy the setup link</button>') : ''}
    ${s.copy && !gone ? note('This is a copy. It publishes only on this server, sends no form or report emails, and its domain is not used.', '', live ? '<button class="btn btn-sm do-main">Make it the main site</button>' : '') : ''}
    ${Object.entries(s.taken).map(([d, n]) => note(`${esc(d)} already belongs to ${esc(n)}, so it does not lead here.`, 'is-warn')).join('')}
    ${s.problems.map(p => note('A feature did not load: ' + esc(p), 'is-warn')).join('')}
    ${s.backupProblem ? note(esc(s.backupProblem), 'is-bad') : ''}
    ${s.outdated && !gone ? note(`Version ${esc(place.state.version)} is ready for this site.`, '', '<button class="btn btn-sm do-update">Update</button>') : ''}
    <div class="sp-gap">
    <section class="card"><div class="card__body"><dl class="sp-facts">
      <dt>${place.inside ? 'Managed at' : 'Address'}</dt><dd><a ${place.inside && canOpen(s) && live ? way(s) : `href="${esc(s.address)}" target="_blank" rel="noopener"`}>${esc(place.inside ? s.admin : s.address)}</a></dd>
      <dt>Domain</dt><dd>${s.domain ? esc(s.domain) : '<span class="sub">None yet. Set it in the site’s own settings, under Domain.</span>'}</dd>
      <dt>Published</dt><dd>${s.published ? esc(ago(s.published)) : 'Not yet'}</dd>
      <dt>Version</dt><dd>${esc(s.version)}</dd>
      <dt>Created</dt><dd>${past(s.created)}</dd>
      <dt>Folder</dt><dd class="mono">${esc(s.folder)}</dd></dl></div></section>
    <section class="card"><div class="card__head"><h2 style="flex:1">Backups</h2>${gone ? '' : '<button class="btn btn-sm do-backup">Back up now</button>'}</div>
      ${s.backups.length ? `<table class="table"><tbody>${s.backups.map(b => `<tr><td>${esc(when(iso(b.time)))}<div class="sub">${WHY[b.why] || esc(b.why)}, ${size(b.size)}</div></td>
        <td class="actions"><button class="btn btn-sm do-bk" data-name="${esc(b.name)}" aria-haspopup="menu">Use</button></td></tr>`).join('')}</tbody></table>`
      : '<div class="card__body sub">None yet. One is made every night.</div>'}</section>
    <section class="card"><div class="card__head"><h2>What happened</h2></div><div class="card__body">${log(s.events)}</div></section></div></div>`);
  if (s.access && !gone) el.querySelector('.sp-gap').children[0].after(whoCard(s));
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
        if (await confirmBox('Download this backup?', 'The file holds everything on the site, with its saved keys and the fingerprints of its passwords. Keep it somewhere safe.', { ok: 'Download' })) location.href = `/admin/api/${place.api}backup/download?id=${s.id}&backup=${encodeURIComponent(name)}`;
      } }, '-',
      { label: 'Delete', onClick: async () => {
        if (await confirmBox('Delete this backup?', 'It cannot be brought back.', { ok: 'Delete', danger: true })) ask('backup/delete', { method: 'POST', json: { ...me, backup: name } }).then(() => place.refresh()).catch(fail);
      } }]);
  });
  on('do-more', e => popMenu(e.currentTarget, [
    { label: 'Rename', onClick: () => formBox('Rename', [{ ...nameField, value: s.name, hint: 'Its address stays the same.' }], { onSave: async v => { await ask('site/rename', { method: 'POST', json: { ...me, ...v } }); } }).then(v => v && place.refresh()).catch(fail) },
    ...(s.state === 'running' ? [{ label: 'Restart', onClick: () => act('site/restart', me, 'The site is running') },
      { label: 'Pause', onClick: async () => { if (await confirmBox('Pause this site?', 'Visitors see a short notice, and nobody can sign in to it, until you start it again.', { ok: 'Pause' })) act('site/pause', me, 'The site is paused'); } }] : []),
    ...(s.previous ? [{ label: 'Go back to version ' + s.previous, onClick: () => act('site/update', { ...me, back: true }, 'The site runs the earlier version') }] : []),
    '-', { label: 'Delete', onClick: async () => {
      if (await typed(s, 'site/delete', 'Delete', 'The site goes offline now. You can bring it back for 30 days.', 'The site is in the trash')) go(place.home);
    } }]));
  return el;
}

export const log = events => events.length ? `<ul class="sp-log">${events.map(e => `<li><span class="sub">${past(e.time)}</span><span>${e.site ? esc(e.site) + ': ' : ''}${esc(e.what)}${e.who ? ` <span class="sub">${esc(e.who)}</span>` : ''}</span></li>`).join('')}</ul>` : '<span class="sub">Nothing yet.</span>';

// ---- settings
export const connect = () => formBox('Connect the database server', [
  { name: 'host', label: 'Server', value: 'localhost', hint: 'With a port when it is not 3306: db.example.com:3307' }, { name: 'user', label: 'User', value: 'root' },
  { name: 'password', label: 'Password', type: 'password' }], {
  ok: 'Connect', intro: 'MySQL or MariaDB. This user must be allowed to create databases and users. Its password is kept encrypted, and no site can read it.',
  onSave: v => ask('settings/database', { method: 'POST', json: v }) }).then(async v => { if (v) { toast('Connected'); await place.refresh(); } return v; }).catch(fail);

// The card every settings screen starts with: where the sites are. Returns it with its buttons working.
export function factsCard(s) {
  const el = h(`<section class="card"><div class="card__body"><dl class="sp-facts">
      <dt>Address</dt><dd>${esc(s.base)} <button class="btn-link do-addr">Change</button></dd>
      ${place.inside ? `<dt>Each site</dt><dd>${s.apart ? 'At an address of its own' : `At this address, such as ${esc(s.base)}/harbor`} <button class="btn-link do-apart">Change</button></dd>` : ''}
      <dt>Database server</dt><dd>${!s.mysql ? 'Not connected' : s.mysql.own ? 'The one this CMS uses' : `${esc(s.mysql.host)}, as ${esc(s.mysql.user)}`} <button class="btn-link do-db">${s.mysql ? 'Change' : 'Connect'}</button></dd>
      <dt>Version</dt><dd>${esc(place.state.version)}</dd><dt>Folder</dt><dd class="mono">${esc(s.home)}</dd></dl></div></section>`);
  el.querySelector('.do-db').onclick = connect;
  el.querySelector('.do-addr').onclick = async () => {
    const v = await formBox(place.inside ? 'Address of the sites' : 'Address of this control panel', [{ name: 'base', label: 'Address', value: s.base }], {
      ok: 'Change', intro: place.inside && !s.apart ? 'The address people open this CMS at. It has to lead to this server already. Every other site restarts.' : 'Each site’s admin gets an address in front of it: with https://sites.example.com, Harbor becomes https://harbor.sites.example.com. Point both the address and *.sites.example.com at this server first. Every site restarts.' });
    if (v) act('settings/address', v, 'The address is changed');
  };
  const apart = el.querySelector('.do-apart');
  if (apart) apart.onclick = async () => {
    const v = await formBox('Where each site is managed', [{ name: 'apart', label: 'Address', type: 'select', value: s.apart ? '1' : '', options: [
      ['', `At this address: ${s.base}/harbor`], ['1', `At an address of its own: ${s.base.replace('://', '://harbor.')}`]] }], {
      ok: 'Change', intro: `At this address nothing needs to be set up for a new site. An address of its own keeps the sites further apart, which is better when people you do not fully trust work on one. For that, <span class="mono">*.${esc(s.base.replace(/^https?:\/\//, ''))}</span> has to lead to this server first, at your DNS provider and at your host. Every other site restarts.` });
    if (v) act('settings/apart', { apart: v.apart === '1' }, 'The addresses are changed');
  };
  return el;
}
export const eventsCard = s => h(`<section class="card"><div class="card__head"><h2>What happened</h2></div><div class="card__body">${log(s.events)}</div></section>`);
