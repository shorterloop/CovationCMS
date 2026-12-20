// The Sites screen inside the admin of the CMS that runs the sites, and the card in Settings that turns several sites on.
import { api, confirmBox, esc, fail, formBox, h, where } from '/admin/common.js';
import { eventsCard, factsCard, list, place, run, site } from './screens.js';

const HOME = '/admin/sites';
Object.assign(place, { api: 'sites/', home: HOME, inside: true });
if (!document.querySelector('link[data-sites]')) document.head.append(h('<link rel="stylesheet" href="/admin/ee/sites/sites.css" data-sites>'));

const off = async () => {
  if (!await confirmBox('Switch several sites off?', 'The other sites go offline. Nothing is deleted, and they come back when you switch this on again. This site stays as it is.', { ok: 'Switch off', danger: true })) return;
  place.refresh = async () => {};
  try { if (await run('off', {})) location.href = '/admin/settings/advanced'; } catch (err) { fail(err); }
};
async function settings() {
  const s = await api('sites/settings');
  const el = h(`<div class="sp"><a class="sp-back" href="${HOME}">All sites</a><div class="sp-head"><h1>Settings for all sites</h1></div><div class="sp-gap"></div></div>`);
  const last = h('<section class="card"><div class="card__body" style="display:flex;align-items:center;gap:14px;flex-wrap:wrap"><span style="flex:1;min-width:220px">Switch several sites off. The other sites go offline, and this one stays as it is.</span><button class="btn btn-danger">Switch off</button></div></section>');
  last.querySelector('button').onclick = off;
  el.querySelector('.sp-gap').append(factsCard(s), eventsCard(s), last);
  return el;
}

let known = '';            // the sites the switcher shows
// Redrawn only when something changed, and never under an open dialog or menu, or while someone chooses a role.
async function view(main) {
  const box = h('<div class="sp-in"><div class="empty">Loading…</div></div>');
  main.append(box);
  const [what, id] = where().rest;
  let shown = '';
  const draw = async () => {
    place.state = await api('sites/state');
    if (!box.isConnected) return;
    if (!place.state.on) { location.href = '/admin'; return; }
    shown = JSON.stringify(place.state);
    const names = JSON.stringify(place.state.sites.map(s => [s.id, s.name, s.state]));
    if (known && names !== known) dispatchEvent(new Event('cms:sites'));
    known = names;
    let page;
    if (what === 'site') {
      try { page = await site(id); }
      catch (err) { if (err.status !== 400) throw err; page = h(`<div class="sp"><a class="sp-back" href="${HOME}">All sites</a><div class="card empty">There is no such site.</div></div>`); }
    } else page = what === 'settings' ? await settings() : list();
    if (box.isConnected) box.replaceChildren(page);
  };
  place.refresh = draw;
  await draw();
  const timer = setInterval(async () => {
    if (!box.isConnected) return clearInterval(timer);
    if (document.hidden || document.querySelector('.modal-back, .menu') || box.contains(document.activeElement) && document.activeElement.tagName === 'SELECT') return;
    try { if (JSON.stringify(await api('sites/state')) !== shown) await draw(); } catch { /* the next look tries again */ }
  }, 4000);
}

export default me => me.sites ? [{ id: 'sites', label: 'Sites', group: 'Manage', order: 5, perm: 'sites.manage', view,
  icon: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>' }] : [];

// In Settings > Advanced, while there is one site.
export async function settingsCards(me) {
  if (me.sites) return [];
  const s = await api('sites/state');
  const el = h(`<section class="card"><div class="card__head"><h2>Several sites</h2></div><div class="card__body">
    <p class="hint" style="margin-bottom:12px">Run more websites from this CMS. Each one has its own pages, theme, people and database, and you sign in once for all of them. This site stays exactly as it is.</p>
    ${s.cannot ? `<p>${esc(s.cannot)}</p>` : '<button class="btn">Switch on</button>'}</div></section>`);
  const b = el.querySelector('button');
  if (b) b.onclick = async () => {
    const v = await formBox('Switch several sites on', [{ name: 'base', label: 'Address of this CMS', value: s.base, hint: 'Each new site gets a name in front of it.' }], {
      ok: 'Switch on', intro: `A site called Harbor gets the address <span class="mono">${esc(s.base.replace('://', '://harbor.'))}</span>. ${/\/\/localhost/.test(s.base) ? 'On this computer that works right away.' : `For that, <span class="mono">*.${esc(s.base.replace(/^https?:\/\//, ''))}</span> has to lead to this server, at your DNS provider and at your host.`}`,
      onSave: x => api('sites/on', { method: 'POST', json: x }) });
    if (v) location.href = HOME;
  };
  return [el];
}
