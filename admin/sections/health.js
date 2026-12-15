// Website health: audits of the published site, the fix centre, reports and notifications.
// Screens: /admin/health (Overview), /admin/health/audit, /admin/health/fixes, /admin/health/history, /admin/health/notifications.
//
// Other features add their own tabs here:
//
//   import { registerHealthTab } from './health.js';
//   registerHealthTab({ id: 'google', label: 'Google', order: 60, perm: 'health.view', view: async (body, ctx) => { … } });
//
// id becomes the address (/admin/health/google); label is the tab's name; view(body, ctx) draws into body (ctx is the
// admin's feature context plus { health }: the overview data from GET /admin/api/health, or null when it failed);
// order places it among the built-in tabs (Overview 10, Report 20, Fixes 30, History 40, Notifications 50);
// perm (default health.view) hides the tab from people without it. Register at module load: the list is read on each visit.
import { api, esc, h, where, go } from '../common.js';

const TABS = [
  { id: 'overview', label: 'Overview', order: 10, load: () => import('../health/overview.js').then(m => m.overviewTab) },
  { id: 'audit', label: 'Report', order: 20, load: () => import('../health/audit.js').then(m => m.auditTab) },
  { id: 'fixes', label: 'Fixes', order: 30, load: () => import('../health/fixes.js').then(m => m.fixesTab) },
  { id: 'history', label: 'History', order: 40, load: () => import('../health/history.js').then(m => m.historyTab) },
  { id: 'notifications', label: 'Notifications', order: 50, load: () => import('../health/notifications.js').then(m => m.notificationsTab) },
];
const EXTRA = [];

export function registerHealthTab({ id, label, view, order = 60, perm = 'health.view' }) {
  if (!/^[a-z][a-z0-9-]{1,30}$/.test(id || '') || typeof view !== 'function' || !label) throw new Error('registerHealthTab needs { id, label, view }');
  if (TABS.some(t => t.id === id)) throw new Error(`Website health already has a tab called ${id}`);
  const i = EXTRA.findIndex(t => t.id === id);
  const tab = { id, label: String(label), order, perm, load: async () => view };
  if (i >= 0) EXTRA[i] = tab; else EXTRA.push(tab);
}

async function view(main, ctx) {
  const tabs = [...TABS, ...EXTRA.filter(t => ctx.can(t.perm || 'health.view'))].sort((a, b) => a.order - b.order);
  const want = where().rest[0] || 'overview';
  const tab = tabs.find(t => t.id === want) || tabs[0];
  ctx.header(main, 'Website health', 'Checks the published site for design, mobile, search, content and speed problems, and helps you fix them.');
  const nav = h(`<nav class="tabs hl-tabs" aria-label="Website health">${tabs.map(t =>
    `<a class="tab${t === tab ? ' on' : ''}" href="/admin/health${t.id === 'overview' ? '' : '/' + t.id}"${t === tab ? ' aria-current="page"' : ''}>${esc(t.label)}</a>`).join('')}</nav>`);
  // Phones get a select instead of the tab row (CSS swaps them below 700px); wider screens scroll the row, with fades.
  const pick = h(`<div class="hl-tabselect field"><label for="hl-tab-pick">Section</label><select class="input" id="hl-tab-pick">${tabs.map(t =>
    `<option value="${esc(t.id)}"${t === tab ? ' selected' : ''}>${esc(t.label)}</option>`).join('')}</select></div>`);
  pick.querySelector('select').onchange = e => go('/admin/health' + (e.target.value === 'overview' ? '' : '/' + e.target.value));
  const body = h('<div class="hl" aria-live="off"><div class="hl-loading" role="status"><span class="hl-spin" aria-hidden="true"></span>Loading…</div></div>');
  main.append(nav, pick, body);
  const fades = () => {
    nav.classList.toggle('hl-tabs--start', nav.scrollLeft > 4);
    nav.classList.toggle('hl-tabs--end', nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 4);
  };
  const on = nav.querySelector('.on');
  if (on) nav.scrollLeft = Math.max(0, on.offsetLeft - (nav.clientWidth - on.offsetWidth) / 2);
  nav.addEventListener('scroll', fades, { passive: true });
  addEventListener('resize', fades, { passive: true });
  fades();
  let health = null, error = null;
  try { health = await api('health'); } catch (e) { error = e; }
  const draw = await tab.load();
  body.innerHTML = '';
  if (!health && tab.id !== 'notifications' && !EXTRA.includes(tab)) {
    body.append(h(`<div class="card hl-state hl-state--error" role="alert"><strong>Website health did not load</strong><p class="hint">${esc(error?.message || 'Try again in a moment.')}</p><a class="btn" href="${esc(location.pathname + location.search)}">Try again</a></div>`));
    return;
  }
  await draw(body, { ...ctx, health, rerender: () => { main.innerHTML = ''; view(main, ctx); } });
}

export default [{
  id: 'health', label: 'Website health', group: 'Grow', order: 5, perm: 'health.view', view,
  icon: '<path d="M3 12h4l2.5-6 4 12 2.5-6H21"/>',
}];
