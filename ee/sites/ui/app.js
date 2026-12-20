// The control panel: its door, its people, and the Sites screens (screens.js) in a frame of their own.
import { api, confirmBox, esc, fail, formBox, go, h, toast } from '/admin/common.js';
import { eventsCard, factsCard, list, place, site } from './screens.js';

const root = document.getElementById('root');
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

// ---- settings
async function settings() {
  const s = await api('settings');
  const el = h(`<div class="sp"><div class="sp-head"><h1>Settings</h1></div><div class="sp-gap">
    <section class="card"><div class="card__head"><h2 style="flex:1">People</h2><button class="btn btn-sm do-add">Add a person</button></div>
      <table class="table"><tbody>${s.people.map(p => `<tr><td>${esc(p.email)}${p.email === s.me ? ' <span class="sub">you</span>' : ''}</td><td class="actions">
        ${p.email === s.me ? '<button class="btn btn-sm do-pw">Change password</button>' : `<button class="btn btn-sm do-rm" data-who="${esc(p.email)}">Remove</button>`}</td></tr>`).join('')}</tbody></table>
      <div class="card__foot sub">They can do everything here. People who only work on one site get their account in that site.</div></section></div></div>`);
  const cards = el.querySelector('.sp-gap');
  cards.prepend(factsCard(s));
  cards.append(eventsCard(s));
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
    catch (err) { if (err.status !== 400) throw err; page = h('<div class="sp"><a class="sp-back" href="/admin">All sites</a><div class="card empty">There is no such site.</div></div>'); }
  } else page = path === '/admin/settings' ? await settings() : list();
  if (mine !== drawing) return;                            // another page was opened while this one loaded
  const tab = (href, text, on) => `<a href="${href}" ${on ? 'aria-current="page"' : ''}>${text}</a>`;
  const top = h(`<header class="sp-top"><a href="/admin"><img src="/admin/brand/logo-color.svg" alt="Covation Labs"></a>
    <nav>${tab('/admin', 'Sites', path !== '/admin/settings')}${tab('/admin/settings', 'Settings', path === '/admin/settings')}</nav>
    <button class="btn btn-ghost btn-sm" title="${esc(state.me)}">Sign out</button></header>`);
  top.querySelector('button').onclick = () => api('logout', { method: 'POST', json: {} }).then(() => { shown = ''; return refresh(); }).catch(fail);
  const main = document.createElement('main');
  main.append(page);
  root.replaceChildren(top, main);
  document.title = m ? (page.querySelector('h1')?.textContent || 'Site') + ' · Sites' : 'Sites';
}
async function refresh() {
  state = place.state = await api('state');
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

place.refresh = refresh;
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
