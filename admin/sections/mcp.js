// AI apps (features/mcp.py): let Claude, ChatGPT, Cursor and others work on the site's drafts. /admin/mcp
// With ?connect=1 an app asks to be allowed: the person decides here what it may do.
import { api, esc, h, toast, fail, confirmBox, ago, when, copyText, where, go, slugify, formBox, modal } from '../common.js';

const ICON = '<path d="M9 3v5M15 3v5"/><path d="M6 8h12v3a6 6 0 0 1-12 0z"/><path d="M12 17v4"/>';
const iso = t => new Date(t * 1000).toISOString();

const copyButton = text => {
  const b = h('<button class="btn btn-sm" type="button">Copy</button>');
  b.onclick = () => copyText(text).then(() => toast('Copied', 'ok'));
  return b;
};

// The scopes as checkboxes. Reading is always part of it.
function scopeList(scopes, chosen, name) {
  const el = h(`<div class="mcp-scopes">${scopes.map(s => `<label class="mcp-scope"><input type="checkbox" name="${name}" value="${s.id}"
    ${chosen.includes(s.id) ? 'checked' : ''} ${s.id === 'read' ? 'disabled checked' : ''}><span>${esc(s.label)}<span class="hint">${esc(s.hint)}</span></span></label>`).join('')}</div>`);
  el.value = () => [...el.querySelectorAll('input:checked')].map(i => i.value);
  return el;
}

// ---------------------------------------------------------------- an app asks to connect

async function askView(main, ctx) {
  ctx.header(main, 'Connect an app', '');
  const box = h('<section class="card mcp-ask" aria-live="polite"><div class="card__body"><p class="hint">Loading…</p></div></section>');
  main.append(box);
  const body = box.firstElementChild;
  const request = Object.fromEntries(where().params);
  let st, r;
  try {
    [st, r] = await Promise.all([api('mcp'), api('mcp/request?' + new URLSearchParams(request))]);
  } catch (e) {
    body.replaceChildren(h(`<div><h2 class="mcp-ask__h">This app could not be connected</h2><p>${esc(e.message)}</p>
      <a class="btn" href="/admin/mcp">Open AI apps</a></div>`));
    return;
  }
  const me = ctx.me.name || ctx.me.user;
  const el = h(`<div><h2 class="mcp-ask__h">${esc(r.name)} wants to work on ${esc(st.siteName)}</h2>
    <p>It will act as you, ${esc(me)}, and can never do more than your role allows. Everything it does is in Activity under your name.</p>
    <p class="mcp-ask__to">${r.site ? `The app identifies itself as <code>${esc(r.site)}</code>. ` : 'The app chose its own name, so check that you started this yourself. '}${r.local
    ? 'Access goes to a program on this computer.' : `Access goes to <code>${esc(r.goesTo)}</code>.`}</p>
    <h3 class="mcp-h">What it may do</h3><div data-scopes></div>
    <div class="mcp-actions"><button class="btn btn-primary" type="button" data-allow>Allow</button><button class="btn" type="button" data-deny>Don't allow</button></div></div>`);
  const scopes = scopeList(st.scopes, ['read', 'write'], 'scope');
  el.querySelector('[data-scopes]').replaceWith(scopes);
  const answer = async allow => {
    const buttons = el.querySelectorAll('button');
    buttons.forEach(b => { b.disabled = true; });
    try {
      const { redirect } = await api('mcp/answer', { method: 'POST', json: { request, allow, scopes: scopes.value() } });
      body.replaceChildren(h(`<div><h2 class="mcp-ask__h">${allow ? `${esc(r.name)} is allowed` : 'Not allowed'}</h2>
        <p>${allow ? 'You can go back to the app. If it does not continue by itself, close this tab and look there.' : 'Nothing was shared. You can close this tab.'}</p>
        <a class="btn" href="/admin/mcp">Open AI apps</a></div>`));
      location.href = redirect;
    } catch (e) { fail(e); buttons.forEach(b => { b.disabled = false; }); }
  };
  el.querySelector('[data-allow]').onclick = () => answer(true);
  el.querySelector('[data-deny]').onclick = () => answer(false);
  body.replaceChildren(el);
}

// ---------------------------------------------------------------- the screen

async function view(main, ctx) {
  if (where().params.get('connect')) return askView(main, ctx);
  ctx.header(main, 'AI apps', 'Let Claude, ChatGPT, Cursor and other AI apps read the site and work on its drafts for you.');
  const root = h('<div class="mcp" aria-live="polite"><section class="card"><div class="card__body"><p class="hint">Loading…</p></div></section></div>');
  main.append(root);
  let st;
  const load = async () => { st = await api('mcp'); draw(); };

  function switchCard() {
    const c = h(`<section class="card"><div class="card__body mcp-switch"><div><h2 class="mcp-h">${st.on ? 'AI apps can connect' : 'AI apps are switched off'}</h2>
      <p class="hint">${st.on ? 'Each person connects their own apps and chooses what each one may do. An app never gets more than that person\'s role allows.'
    : 'Nothing can connect until this is switched on. Apps then sign in as a person, who chooses what each one may do.'}</p></div>
      ${st.canSwitch ? `<button class="btn ${st.on ? '' : 'btn-primary'}" type="button">${st.on ? 'Switch off' : 'Switch on'}</button>` : ''}</div></section>`);
    const b = c.querySelector('button');
    if (b) b.onclick = async () => {
      if (st.on && !await confirmBox('Switch AI apps off?', 'Connected apps stop working at once. They work again when you switch this on.', { ok: 'Switch off' })) return;
      try { st = await api('mcp/switch', { method: 'POST', json: { on: !st.on } }); draw(); toast(st.on ? 'AI apps can connect' : 'Switched off', 'ok'); } catch (e) { fail(e); }
    };
    if (!st.on && !st.canSwitch) c.querySelector('.hint').append(' Someone who manages settings can do that.');
    return c;
  }

  function addressCard() {
    const url = new URL(st.address), local = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname), name = slugify(st.siteName) || 'my-site';
    const command = `claude mcp add --transport http ${name} ${st.address}`;
    const cursor = JSON.stringify({ mcpServers: { [name]: { url: st.address } } }, null, 2);
    const c = h(`<section class="card"><div class="card__head"><h2 class="mcp-h">Connect an app</h2></div><div class="card__body mcp-how">
      <p>Give the app this address. It opens this admin, where you sign in and choose what it may do.</p>
      <div class="mcp-copy" data-address><code>${esc(st.address)}</code></div>
      ${local ? '<p class="hint">This address works for programs on this computer. Claude and ChatGPT on the web need the CMS on a public https address.</p>'
    : url.protocol !== 'https:' ? '<p class="mcp-warn">This address is not encrypted, and most apps refuse it. Put the CMS on https first.</p>' : ''}
      <details><summary>Claude, on the web, desktop or phone</summary><p>In Claude's settings, open Connectors, choose to add a custom connector and paste the address.</p></details>
      <details><summary>Claude Code</summary><p>Run this in a terminal, then type /mcp in Claude Code to sign in.</p><div class="mcp-copy" data-command><code>${esc(command)}</code></div></details>
      <details><summary>ChatGPT</summary><p>Where your plan allows custom connectors, add one with the address and choose OAuth as the sign-in.</p></details>
      <details><summary>Cursor</summary><p>Add this to the file .cursor/mcp.json in your project.</p><div class="mcp-copy" data-cursor><pre>${esc(cursor)}</pre></div></details>
      <details><summary>A program that cannot open a browser</summary><p>Make an access token and send it with each request as <code>Authorization: Bearer …</code></p><button class="btn btn-sm" type="button" data-token>Make an access token</button></details>
    </div></section>`);
    c.querySelector('[data-address]').append(copyButton(st.address));
    c.querySelector('[data-command]').append(copyButton(command));
    c.querySelector('[data-cursor]').append(copyButton(cursor));
    c.querySelector('[data-token]').onclick = makeToken;
    return c;
  }

  async function makeToken() {
    const got = await formBox('Make an access token', [
      { name: 'name', label: 'Name', placeholder: 'What will use it' },
      { name: 'days', label: 'Works for', type: 'select', value: '90', options: [['30', '30 days'], ['90', '90 days'], ['365', 'A year']] },
      ...st.scopes.filter(s => s.id !== 'read').map(s => ({ name: s.id, label: s.label, type: 'checkbox', hint: s.hint })),
    ], { ok: 'Make the token', intro: 'It can always read the site. Choose what else it may do.', onSave: v => api('mcp/token', { method: 'POST',
      json: { name: v.name, days: Number(v.days), scopes: ['read', ...st.scopes.map(s => s.id).filter(id => v[id])] } }) });
    if (!got || !got.token) return;
    const body = h(`<div><p>Copy it now. It is not shown again.</p><div class="mcp-copy"><code>${esc(got.token)}</code></div><p class="hint">Whoever has it can do what you chose, as you. Keep it like a password.</p></div>`);
    body.querySelector('.mcp-copy').append(copyButton(got.token));
    modal({ title: 'Your access token', body, actions: [{ label: 'Done', kind: 'primary' }] });
    load().catch(fail);
  }

  function row(c) {
    const labels = st.scopes.filter(s => c.scopes.includes(s.id)).map(s => s.label);
    const facts = [c.mine ? '' : `Connected by ${esc(c.user)}`, c.used ? `<span title="${esc(when(iso(c.used)))}">Last used ${esc(ago(iso(c.used)))}</span>` : 'Not used yet',
      c.kind === 'token' ? `Access token, works until ${esc(new Date(c.expires * 1000).toLocaleDateString())}` : ''].filter(Boolean).join(' · ');
    const el = h(`<li class="mcp-row"><div class="mcp-row__main"><div class="mcp-row__name">${esc(c.name)}</div><div class="hint">${facts}</div>
      ${c.mine ? `<div class="mcp-row__may">${esc(labels.join(', '))}</div>` : ''}</div>
      <div class="mcp-row__do">${c.mine && st.scopes.length > 1 ? '<button class="btn btn-sm" type="button" data-access>Change access</button>' : ''}<button class="btn btn-sm" type="button" data-end>Disconnect</button></div></li>`);
    const access = el.querySelector('[data-access]');
    if (access) access.onclick = () => {
      const list = scopeList(st.scopes, c.scopes, 'access');
      modal({ title: `What ${c.name} may do`, body: list, actions: [{ label: 'Cancel' }, { label: 'Save', kind: 'primary', onClick: async () => {
        await api('mcp/access', { method: 'POST', json: { id: c.id, scopes: list.value() } });
        toast('Saved', 'ok');
        load().catch(fail);
      } }] });
    };
    el.querySelector('[data-end]').onclick = async () => {
      if (!await confirmBox(`Disconnect ${esc(c.name)}?`, 'It stops working at once. What it already changed stays.', { ok: 'Disconnect', danger: true })) return;
      try { await api('mcp/disconnect', { method: 'POST', json: { id: c.id } }); toast('Disconnected', 'ok'); await load(); } catch (e) { fail(e); }
    };
    return el;
  }

  function connectionsCard() {
    const c = h(`<section class="card"><div class="card__head"><h2 class="mcp-h">Connected apps</h2></div><div class="card__body">
      ${st.connections.length ? '<ul class="mcp-list"></ul>' : '<p class="hint">No app is connected yet.</p>'}</div></section>`);
    const list = c.querySelector('ul');
    if (list) st.connections.forEach(x => list.append(row(x)));
    return c;
  }

  function draw() {
    root.replaceChildren(switchCard(), ...(st.on ? [addressCard()] : []), ...(st.on || st.connections.length ? [connectionsCard()] : []));
  }
  try { await load(); } catch (e) { root.replaceChildren(h(`<section class="card"><div class="card__body"><p>${esc(e.message)}</p></div></section>`)); }
}

export default [{ id: 'mcp', label: 'AI apps', icon: ICON, group: 'Manage', order: 45, perm: 'site.view', view }];
