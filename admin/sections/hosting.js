// Hosting (features/deploy.py): connect a static host once, then every publish deploys by itself. Drawn inside step 4 of
// Settings › Hosting and domain (sections/sitewide.js), under "Put the site on <host>". Today's manual way (download the zip,
// run the host's tool) stays below, folded, as "Do it by hand".
import { api, esc, h, toast, fail, confirmBox, ago, when } from '../common.js';
import { signIn, accountField, shareBox } from './cloudflare.js';

const COPY = '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>';
const copyBtn = v => `<button type="button" class="btn btn-xs sw-copy" data-copy="${esc(v)}" aria-label="Copy ${esc(v)}">${COPY}<span>Copy</span></button>`;
const TRIGGER = { publish: 'Published', promote: 'Moved on', rollback: 'Went back', manual: 'Deploy now', retry: 'Retry', connect: 'After connecting', project: 'New project name', public: 'Made public', restart: 'Restarted after the server restarted' };
const DOMAIN = { active: ['badge-ok', 'Active'], pending: ['badge-warn', 'Waiting for DNS'], error: ['badge-danger', 'Problem'] };
const host = u => { try { return new URL(u).host; } catch (e) { return u || ''; } };

// dep: the step's element, holding today's instructions. p: the picker's host. Returns quietly when no provider serves it.
export async function mountHosting(dep, p) {
  const token = dep.dataset.host;
  let s;
  try { s = await api('deploy/status?pick=' + encodeURIComponent(p.id)); } catch (e) { return; }
  if (dep.dataset.host !== token || !s.providers.length) return;
  const manual = [...dep.childNodes];
  manual.filter(n => n.nodeType === 1 && /publish\.command/.test(n.textContent)).forEach(n => n.remove());
  const root = h('<div class="hs" aria-live="polite"></div>');
  const byHand = h(`<details class="sw-more hs-hand"><summary>Do it by hand</summary></details>`);
  byHand.append(...manual.filter(n => n.parentNode));
  dep.replaceChildren(root, byHand);
  const ui = { s, pickId: p.id, root, open: new Set(), timer: 0, chosen: '' };
  const card = dep.closest('.card');
  if (card) {
    // step 3 of the Domain screen: once the host is connected, only the records it asks for
    card.hostingRecords = (pk, domain) => {
      ui.step3 = { card, pk, domain };
      return pk.id === ui.pickId && step3(ui);
    };
    const typed = card.querySelector('[name=customDomain]');
    card.hostingRecords(p, typed ? typed.value.trim().toLowerCase().replace(/^https?:\/\//, '').split('/')[0].replace(/\.$/, '') : '');
  }
  // back from signing in to Cloudflare: go on where the person left
  const back = new URLSearchParams(location.search).has('cloudflare');
  if (back) {
    history.replaceState(history.state, '', location.pathname);
    const c = s.active === 'cloudflare' && s.connections.cloudflare;
    if (c && !c.signIn) ui.replacing = true;
  }
  draw(ui);
  if (back) {
    const e = s.cloudflare.error;
    toast(e || 'Signed in to Cloudflare', e ? 'error' : 'ok');
    root.scrollIntoView({ block: 'center' });
  }
  return ui;
}

function step3(ui) {
  const { s } = ui;
  const conn = s.active && s.connections[s.active] && s.active;
  if (!conn || !ui.step3) return false;
  const out = ui.step3.card.querySelector('[data-records]');
  if (!out) return false;
  const prov = s.providers.find(x => x.id === s.active);
  const prod = s.envs.find(e => e.production) || {};
  const d = prod.domainState;
  const typed = ui.step3.domain;
  const others = s.envs.some(e => !e.production && e.eligible && e.domain) ? '<p class="hint">Records for the other environments\' domains are in step 4, under each environment.</p>' : '';
  let html;
  if (!typed) html = '<p class="hint">Enter your domain above and save. Then the records ' + esc(prov.name) + ' asks for show here.</p>';
  else if (typed !== prod.domain) html = `<p class="hint">Save the domain. ${esc(prov.name)} is then given ${esc(typed)} and tells which records it needs.</p>`;
  else if (!d || d.name !== typed) html = `<p class="hint">Adding ${esc(typed)} on ${esc(prov.name)}…</p>`;
  else if (d.status === 'active') html = `<div class="notice sw-ok"><strong>Done.</strong> ${esc(prov.name)} serves ${esc(typed)}, with HTTPS.</div>`;
  else html = `${d.status === 'error' ? `<p class="error-text">${esc(d.error || 'The host could not add the domain.')}</p>` : `<p>${esc(prov.name)} asks for ${d.records && d.records.length === 1 ? 'this record' : 'these records'}:</p>`}
    ${recordList(d)}
    <p class="hint">${d.dns && (d.dns.done || []).length ? 'Cloudflare DNS has them; ' : ''}${esc(prov.name)} is checked every minute until it says the domain is active. New records can take up to an hour to work.</p>`;
  out.innerHTML = html + others;
  return true;
}

function recordList(d) {
  const dns = d.dns || {};
  return `<div class="hs-rec-list">${(d.records || []).map(r => {
    const done = (dns.done || []).find(x => x.type === r.type && x.name === r.name);
    return `<div class="hs-rec"><span class="hs-rec__type">${esc(r.type)}</span>
      <span class="hs-rec__cell"><span class="sw-label">Name</span><span class="sw-value"><code>${esc(r.name)}</code>${copyBtn(r.name)}</span></span>
      <span class="hs-rec__cell"><span class="sw-label">Value</span><span class="sw-value"><code>${esc(r.value)}</code>${copyBtn(r.value)}</span></span>
      ${done ? '<span class="badge badge-ok">In Cloudflare DNS</span>' : ''}
      ${r.note ? `<span class="hint hs-rec__note">${esc(r.note)}</span>` : ''}</div>`;
  }).join('')}</div>`;
}

function draw(ui) {
  const { s, root } = ui;
  if (!root.isConnected && ui.drawn) return;
  ui.drawn = true;
  const conn = s.active && s.connections[s.active];
  root.replaceChildren(...(conn && !ui.replacing ? connected(ui) : [connectForm(ui), ...(ui.replacing && conn ? [cancelReplace(ui)] : [])]));
  redrawStep3(ui);
  schedule(ui);
}

// step 3 follows the connection: the host's records once connected, the usual guide again once removed
function redrawStep3(ui) {
  if (!ui.step3 || !ui.step3.card.isConnected || ui.step3.pk.id !== ui.pickId) return;
  if (!step3(ui)) ui.step3.card.querySelector('form').dispatchEvent(new Event('input'));
}

// a token half typed, or the steps to register with Cloudflare open
const filling = el => !!el.querySelector('.hs-app') || [...el.querySelectorAll('input')].some(i => i.value || i === document.activeElement);

async function refresh(ui) {
  try { ui.s = await api('deploy/status?pick=' + encodeURIComponent(ui.pickId)); } catch (e) { return; }
  const conn = ui.s.active && ui.s.connections[ui.s.active];
  if (conn && ui.root.querySelector('[data-envs]')) {
    ui.root.querySelector('[data-envs]').replaceWith(envTable(ui));
    const dns = ui.root.querySelector('[data-dns]');
    if (dns && !filling(dns)) dns.replaceWith(dnsBlock(ui));
    redrawStep3(ui);
    schedule(ui);
  } else if (ui.replacing && conn) {                 // someone is filling in the connection: leave the form alone
    redrawStep3(ui);
    schedule(ui);
  } else draw(ui);
}

// polls while a deploy runs (every 1.5 s) or a domain waits for DNS (every 15 s)
function schedule(ui) {
  clearTimeout(ui.timer);
  const envs = ui.s.envs || [];
  const busy = ui.s.setup || envs.some(e => e.job && e.job.state === 'running');
  const waiting = envs.some(e => e.domainState && e.domainState.status === 'pending');
  const recent = envs.some(e => e.job && e.job.state !== 'running');
  if (!busy && !waiting && !recent) return;
  ui.timer = setTimeout(() => { if (ui.root.isConnected) refresh(ui); }, busy || recent ? 1500 : 15000);
}

// ---------------------------------------------------------------- connect

function connectForm(ui) {
  const { s } = ui;
  const list = ui.replacing && s.active ? s.providers.filter(x => x.id === s.active) : s.providers;
  const pid = ui.chosen && list.some(x => x.id === ui.chosen) ? ui.chosen : list[0].id;
  const prov = s.providers.find(x => x.id === pid);
  const saved = s.connections[pid];
  const hasProject = prov.fields.some(f => f.key === 'project');
  const box = h(`<div class="hs-connect">
      <p class="hs-lede">Connect ${esc(prov.name)} once. After that, every publish goes up by itself, and each environment gets its own ${prov.address ? 'project' : 'place'} there.</p>
      ${list.length > 1 ? `<div class="sw-hosts hs-pick" role="radiogroup" aria-label="How to connect">${list.map(x => `<label class="sw-host"><input type="radio" name="hs-provider" value="${esc(x.id)}"${x.id === pid ? ' checked' : ''}><span><strong>${esc(x.name)}</strong><span class="hint">${esc(x.short)}</span></span></label>`).join('')}</div>` : ''}
      <div class="hs-fields" data-fields></div>
      ${hasProject ? '' : `<div class="field"><label for="hs-project">Project name</label>
        <input id="hs-project" type="text" data-project autocomplete="off" spellcheck="false" value="${esc(s.project)}">
        <span class="hint" data-project-hint></span></div>`}
      <div class="row"><button type="button" class="btn btn-primary" data-connect>Connect and deploy</button>
        ${prov.docs ? `<a class="hint" href="${esc(prov.docs)}" target="_blank" rel="noopener">${esc(prov.name)}: how to make the ${prov.fields.some(f => f.key === 'token') ? 'token' : 'key'}</a>` : ''}</div>
      <div data-msg></div>
    </div>`);
  const fields = box.querySelector('[data-fields]');
  const cf = pid === 'cloudflare' && s.cloudflare, use = x => { ui.s = x; draw(ui); };
  const connectText = cf && cf.connected && saved && !saved.signIn ? 'Use the sign-in' : 'Connect and deploy';
  for (const f of cf && cf.connected ? [] : prov.fields) {
    const id = `hs-f-${f.key}`;
    const sec = saved && saved.secrets[f.key];
    const val = f.secret ? '' : ((saved && saved.fields[f.key]) || (f.key === 'project' ? s.project : ''));
    const input = f.multiline
      ? `<textarea id="${id}" data-field="${esc(f.key)}" rows="4" spellcheck="false" placeholder="${esc(sec && sec.set ? 'Saved. Leave empty to keep it.' : f.placeholder || '')}"></textarea>`
      : `<input id="${id}" data-field="${esc(f.key)}" type="${f.secret ? 'password' : 'text'}" autocomplete="${f.secret ? 'new-password' : 'off'}" spellcheck="false" value="${esc(val)}" placeholder="${esc(sec && sec.unreadable ? 'Saved with an old encryption key: paste it again' : sec && sec.set ? `Saved (ends ${sec.last4 || '••••'}). Leave empty to keep it.` : f.placeholder || '')}">`;
    fields.append(h(`<div class="field${f.multiline ? ' hs-wide' : ''}"><label for="${id}">${esc(f.label)}${f.required ? '' : ' <span class="hint">optional</span>'}</label>${input}<span class="hint">${esc(f.help || '')}</span></div>`));
  }
  box.querySelector('[data-connect]').textContent = connectText;
  if (cf && cf.connected) {
    fields.replaceWith(accountField(cf, saved && saved.fields.account));
    box.querySelector('[data-connect] + a')?.remove();         // how to make a token
    if (saved && !saved.signIn) box.querySelector('.hs-lede').textContent = 'The pasted Cloudflare tokens are removed here once the sign-in works for the same domains. They stay valid in Cloudflare until you delete them there.';
    if (cf.mode === 'own') box.append(signInAgain(cf, use));
  } else if (cf) {
    const rest = pasteInstead([...box.children].slice(1).filter(n => !n.matches('.hs-pick')));
    rest.open = !!saved;
    box.append(cf.mode === 'own' ? signIn(cf, use)
      : h(`<p class="hint">To use a sign-in, ask the owner of <a href="${esc(cf.main)}/admin/settings/domain">the main site</a> to share its Cloudflare connection.</p>`), rest);
  }
  const projectHint = () => {
    const el = box.querySelector('[data-project-hint]');
    if (!el) return;
    const base = (box.querySelector('[data-project]').value || '').toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '') || 'your-site';
    const addr = n => prov.address ? prov.address.replace('<project>', n) : n;
    const other = (s.envs.find(e => !e.production) || { id: 'qa' }).id;
    el.textContent = `Production becomes ${addr(base)}, ${other} becomes ${addr(base + '-' + other)}. Made for you; nothing to set up on ${prov.name}.`;
  };
  projectHint();
  box.addEventListener('input', e => { if (e.target.matches('[data-project]')) projectHint(); });
  box.addEventListener('change', e => { if (e.target.name === 'hs-provider') { ui.chosen = e.target.value; draw(ui); } });
  box.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('input')) { e.preventDefault(); box.querySelector('[data-connect]').click(); } });
  box.querySelector('[data-connect]').onclick = async ev => {
    const btn = ev.currentTarget, msg = box.querySelector('[data-msg]');
    const values = {};
    box.querySelectorAll('[data-field]').forEach(i => { values[i.dataset.field] = i.value.trim(); });
    const body = { provider: pid, pick: ui.pickId, fields: values };
    if (cf && cf.connected) { body.signIn = true; body.fields = { account: box.querySelector('[data-account]').value }; }
    const pr = box.querySelector('[data-project]');
    if (pr) body.project = pr.value.trim();
    btn.disabled = true; btn.textContent = 'Checking the connection…'; msg.innerHTML = '';
    try {
      ui.s = await api('deploy/connect', { method: 'POST', json: body });
      ui.replacing = false;
      toast(`Connected to ${prov.name}`, 'ok');
      draw(ui);
    } catch (err) {
      msg.innerHTML = `<div class="error hs-msg" role="alert">${esc(err.message)}</div>`;
      btn.disabled = false; btn.textContent = connectText;
    }
  };
  return box;
}

// ---------------------------------------------------------------- connected

function connected(ui) {
  const { s } = ui;
  const prov = s.providers.find(x => x.id === s.active);
  const c = s.connections[s.active];
  const cf = s.cloudflare;
  const keys = Object.entries(c.secrets).filter(([, v]) => v.set).map(([k, v]) => {
    const f = prov.fields.find(x => x.key === k);
    return `<span class="hs-key">${esc(f ? f.label : k)} <code>••••${esc(v.last4 || '')}</code>${v.unreadable ? ' <span class="badge badge-warn" title="It was saved with an encryption key this server no longer has. Edit the connection and paste it again.">Enter again</span>' : ''}</span>`;
  }).join('');
  const head = h(`<div class="hs-conn">
      <div class="hs-conn__main">
        <span class="badge ${c.ok ? 'badge-ok' : 'badge-danger'}">${c.ok ? 'Connected' : 'Connection problem'}</span>
        <strong>${esc(prov.name)}</strong>${c.account ? `<span class="hint">as ${esc(c.account)}</span>` : ''}
      </div>
      <div class="hs-conn__meta hint">${c.signIn ? `<span>${cf.mode === 'shared' ? `Connection of ${esc(cf.from || 'the main site')}` : 'Signed in with Cloudflare'}</span>` : keys}<span>Project name <code>${esc(s.project)}</code></span>${c.checked ? `<span>Checked ${esc(ago(c.checked))}</span>` : ''}</div>
      ${c.ok ? '' : `<div class="error hs-msg" role="alert">${esc(c.error || 'The host refused the connection.')}${c.signIn ? '' : ' Replace the token, then check again.'}</div>`}
      ${c.ok && c.signIn && cf.error ? `<div class="error hs-msg" role="alert">${esc(cf.error)}</div>` : ''}
      ${s.canManage ? `<div class="row hs-conn__actions">
        <button type="button" class="btn btn-sm" data-check>Check connection</button>
        ${c.signIn && cf.mode === 'shared' ? '' : `<button type="button" class="btn btn-sm" data-replace>${c.signIn ? 'Sign in again' : s.active === 'cloudflare' ? 'Sign in or replace token' : 'Replace token'}</button>`}
        <button type="button" class="btn btn-sm" data-rename>Change project name</button>
        <button type="button" class="btn btn-sm btn-danger" data-remove>Remove</button></div>` : ''}
      <label class="check hs-auto"><input type="checkbox" data-auto${s.auto ? ' checked' : ''}${s.canManage ? '' : ' disabled'}> Deploy after every publish</label>
    </div>`);
  const out = [head, envTable(ui), dnsBlock(ui)];
  if (!s.canManage) return out;
  head.querySelector('[data-check]').onclick = async ev => {
    const b = ev.currentTarget; b.disabled = true; b.textContent = 'Checking…';
    try {
      ui.s = await api('deploy/check', { method: 'POST', json: { provider: s.active } });
      toast(ui.s.check.ok ? 'The connection works' : 'The host refused the connection', ui.s.check.ok ? 'ok' : 'error');
    } catch (err) { fail(err); }
    draw(ui);
  };
  const use = x => { ui.s = x; draw(ui); };
  if (c.signIn) head.append(shareBox(cf, use));
  const replace = head.querySelector('[data-replace]');
  if (replace) replace.onclick = () => {
    if (!c.signIn) { ui.replacing = true; draw(ui); } else if (!head.querySelector('.hs-cf')) head.append(signIn({ ...cf, error: '' }, use, 'Go to Cloudflare'));
  };
  head.querySelector('[data-rename]').onclick = async () => {
    const box = h(`<div class="field"><label for="hs-rename">Project name</label><input id="hs-rename" type="text" value="${esc(s.project)}" spellcheck="false">
      <span class="hint">New projects are made on ${esc(prov.name)} with this name, and every environment is deployed to them. The old projects stay there, untouched; delete them on ${esc(prov.name)} if you no longer want them.</span></div>`);
    const row = h('<div class="row"><button type="button" class="btn btn-primary btn-sm">Save and deploy</button><button type="button" class="btn btn-sm btn-ghost">Cancel</button></div>');
    const wrap = h('<div class="hs-rename"></div>'); wrap.append(box, row);
    head.after(wrap);
    box.querySelector('input').focus();
    row.lastElementChild.onclick = () => wrap.remove();
    box.querySelector('input').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); row.firstElementChild.click(); } };
    row.firstElementChild.onclick = async () => {
      try { ui.s = await api('deploy/settings', { method: 'POST', json: { project: box.querySelector('input').value } }); toast('Saved', 'ok'); draw(ui); } catch (err) { fail(err); }
    };
  };
  head.querySelector('[data-remove]').onclick = async () => {
    if (!await confirmBox(`Remove the connection to ${prov.name}?`, `Publishing stops going up to ${esc(prov.name)}. Nothing is deleted there: the site that is live stays live, and its projects stay in your ${esc(prov.name)} account. ${!c.signIn ? 'The saved token is deleted here.' : cf.mode === 'shared' ? '' : `You are signed out of Cloudflare here${cf.shared ? ', also for the other sites that use this connection' : ''}. DNS records are then no longer added for you.`}`, { ok: 'Remove', danger: true })) return;
    try { ui.s = await api('deploy/disconnect', { method: 'POST', json: { provider: s.active } }); toast('Removed', 'ok'); draw(ui); } catch (err) { fail(err); }
  };
  head.querySelector('[data-auto]').onchange = async e => {
    try { ui.s = await api('deploy/settings', { method: 'POST', json: { auto: e.target.checked } }); toast(e.target.checked ? 'Every publish deploys by itself' : 'Publishing no longer deploys by itself', 'ok'); } catch (err) { fail(err); e.target.checked = !e.target.checked; }
  };
  return out;
}

function pasteInstead(nodes) {
  const el = h('<details class="sw-more hs-paste"><summary>Paste a token instead</summary></details>');
  el.append(...nodes);
  return el;
}

function signInAgain(cf, use) {
  const row = h('<div class="row"><span class="hint">Another account?</span><button type="button" class="btn btn-xs">Sign in again</button></div>');
  row.querySelector('button').onclick = () => row.replaceWith(signIn(cf, use, 'Go to Cloudflare'));
  return row;
}

function cancelReplace(ui) {
  const b = h('<button type="button" class="btn btn-sm btn-ghost hs-cancel">Cancel</button>');
  b.onclick = () => { ui.replacing = false; draw(ui); };
  return b;
}

// ---------------------------------------------------------------- environments

function envTable(ui) {
  const { s } = ui;
  const prov = s.providers.find(x => x.id === s.active);
  const wrap = h(`<div class="hs-envs" data-envs><table class="table hs-table"><thead><tr><th>Environment</th><th>On ${esc(prov.name)}</th><th>Domain</th><th>Last deploy</th><th><span class="sw-sr">Actions</span></th></tr></thead><tbody></tbody></table></div>`);
  const body = wrap.querySelector('tbody');
  for (const e of s.envs) {
    body.append(envRow(ui, e, prov));
    const more = envMore(ui, e, prov);
    if (more) body.append(more);
  }
  wrap.addEventListener('toggle', ev => {
    const d = ev.target;
    if (d.dataset && d.dataset.key) d.open ? ui.open.add(d.dataset.key) : ui.open.delete(d.dataset.key);
  }, true);
  return wrap;
}

function envRow(ui, e, prov) {
  const { s } = ui;
  const name = `<strong>${esc(e.name)}</strong>${e.production ? ' <span class="badge badge-brand">Live site</span>' : ''}`;
  if (!e.eligible) {
    const tr = h(`<tr class="hs-row hs-row--here"><td data-label="Environment">${name}</td>
      <td colspan="4" data-label="On ${esc(prov.name)}"><div class="hs-here"><span>Needs sign-in, so it stays on this server, private. ${esc(prov.name)} would make it public.</span>
        ${s.canManage ? `<label class="check"><input type="checkbox" data-public="${esc(e.id)}"> Make it public on ${esc(prov.name)}</label>` : ''}</div></td></tr>`);
    const cb = tr.querySelector('[data-public]');
    if (cb) cb.onchange = async () => {
      if (!await confirmBox(`Make ${e.name} public on ${prov.name}?`, `Anyone with its address on ${esc(prov.name)} can open ${esc(e.name)} without signing in. Search engines are still asked to stay away. On this server it stays behind sign-in.`, { ok: 'Make it public' })) { cb.checked = false; return; }
      try { ui.s = await api('deploy/settings', { method: 'POST', json: { public: { [e.id]: true } } }); toast(`${e.name} goes up to ${prov.name}`, 'ok'); refresh(ui); } catch (err) { cb.checked = false; fail(err); }
    };
    return tr;
  }
  const t = e.target;
  const where = t && t.url ? `<a href="${esc(t.url)}" target="_blank" rel="noopener" class="hs-addr">${esc(host(t.url))}</a>`
    : e.setupError ? `<span class="error-text">${esc(e.setupError)}</span>` : '<span class="hint">Made at the first deploy</span>';
  const d = e.domainState;
  let dom = '<span class="hint">None</span>';
  if (e.domain) {
    const [cls, label] = d && d.name === e.domain ? (DOMAIN[d.status] || DOMAIN.pending) : ['badge-warn', 'Adding…'];
    dom = `<span class="hs-dom"><code>${esc(e.domain)}</code> <span class="badge ${cls}">${label}</span></span>`;
  }
  const last = (e.history || [])[0];
  let lastHtml = '<span class="hint">Not yet</span>';
  if (e.job && e.job.state === 'running') {
    const pct = e.job.total ? Math.round(100 * e.job.done / e.job.total) : 0;
    lastHtml = `<div class="hs-job"><span class="hs-stage">${esc(e.job.stage)}${e.job.total ? ` <span class="hint">${e.job.done} of ${e.job.total}</span>` : ''}</span>
      <div class="bar" role="progressbar" aria-label="${esc(e.job.stage)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><span style="width:${e.job.total ? pct : 15}%"></span></div>
      ${e.job.queued ? '<span class="hint">Another deploy is queued after this one.</span>' : ''}</div>`;
  } else if (last) {
    lastHtml = `<div class="hs-last"><span><span class="badge ${last.state === 'done' ? 'badge-ok' : 'badge-danger'}">${last.state === 'done' ? 'Live' : 'Failed'}</span> <span title="${esc(when(last.time))}">${esc(ago(last.time))}</span></span>
      <span class="hint">${esc(TRIGGER[last.trigger] || last.trigger)}${last.by ? ` by ${esc(last.by)}` : ''}${last.state === 'done' ? ` · ${last.uploaded} uploaded, ${last.skipped} unchanged` : ''}</span>
      ${last.state === 'failed' ? `<span class="error-text">${esc(last.error)}${/live/i.test(last.error || '') ? '' : ' The version before stays live.'}</span>` : ''}</div>`;
  }
  const busy = e.job && e.job.state === 'running';
  const failed = last && last.state === 'failed' && !busy;
  const action = !s.canDeploy ? '' : !e.published ? '<span class="hint">Publish first</span>'
    : `<button type="button" class="btn btn-sm${failed ? ' btn-primary' : ''}" data-run="${esc(e.id)}"${busy ? ' disabled' : ''}>${busy ? 'Deploying…' : failed ? 'Retry' : 'Deploy now'}</button>`;
  const tr = h(`<tr class="hs-row"><td data-label="Environment">${name}</td><td data-label="On ${esc(prov.name)}">${where}</td>
    <td data-label="Domain">${dom}</td><td data-label="Last deploy">${lastHtml}</td><td class="actions">${action}</td></tr>`);
  const run = tr.querySelector('[data-run]');
  if (run) run.onclick = async () => {
    run.disabled = true; run.textContent = 'Starting…';
    try { await api('deploy/run', { method: 'POST', json: { env: e.id, retry: !!failed } }); refresh(ui); } catch (err) { fail(err); run.disabled = false; run.textContent = failed ? 'Retry' : 'Deploy now'; }
  };
  return tr;
}

// the DNS records the host asks for, what Cloudflare DNS did, and the history: one folded row under the environment
function envMore(ui, e, prov) {
  if (!e.eligible) return null;
  const d = e.domainState;
  const hist = e.history || [];
  const showDns = d && d.name === e.domain && d.status !== 'active' && (d.records || []).length;
  if (!showDns && !hist.length && !(d && d.error)) return null;
  const tr = h('<tr class="hs-more"><td colspan="5"></td></tr>');
  const td = tr.firstElementChild;
  if (d && d.name === e.domain && d.status !== 'active') {
    const dns = d.dns || {};
    const madeAll = (d.records || []).length && (d.records || []).every(r => (dns.done || []).some(x => x.type === r.type && x.name === r.name));
    td.append(h(`<div class="hs-records">
      <p><strong>${esc(e.domain)}</strong>: ${d.status === 'error' ? `<span class="error-text">${esc(d.error || 'The host could not add the domain.')}</span>` :
        madeAll ? 'The records are in Cloudflare DNS. Waiting for the host to see them (usually a few minutes; sometimes up to an hour).' :
        `${esc(prov.name)} waits for these records at your DNS provider.`}</p>
      ${(d.records || []).length ? recordList(d) : ''}
      ${dns.error ? `<p class="error-text">${esc(dns.error)}</p>` : ''}
      <div data-conflicts></div>
      ${ui.s.canManage ? `<div class="row"><button type="button" class="btn btn-sm" data-recheck>Check again</button><span class="hint">Checked by itself every minute until the host says it is active.</span></div>` : ''}
    </div>`));
    const cf = td.querySelector('[data-conflicts]');
    for (const c of dns.conflicts || []) {
      const row = h(`<div class="notice notice-warn hs-conflict"><p>Cloudflare DNS already has <strong>${esc(c.type)} ${esc(c.name)} → ${esc(c.content)}</strong>, which this CMS did not make. It would clash with the ${esc(c.for)} record ${esc(prov.name)} needs.</p>
        ${ui.s.canManage ? `<button type="button" class="btn btn-sm btn-danger">Replace ${esc(c.type)} ${esc(c.name)}</button>` : ''}</div>`);
      const b = row.querySelector('button');
      if (b) b.onclick = async () => {
        if (!await confirmBox(`Replace ${c.type} ${c.name}?`, `The record <strong>${esc(c.type)} ${esc(c.name)} → ${esc(c.content)}</strong> is deleted from Cloudflare DNS and the record ${esc(prov.name)} needs is added. Visitors to ${esc(c.name)} then go to ${esc(prov.name)}.`, { ok: 'Replace it', danger: true })) return;
        try { ui.s = await api('deploy/dns/apply', { method: 'POST', json: { env: e.id, replace: [c.id] } }); toast('Replaced', 'ok'); refresh(ui); } catch (err) { fail(err); }
      };
      cf.append(row);
    }
    const rc = td.querySelector('[data-recheck]');
    if (rc) rc.onclick = async () => {
      rc.disabled = true; rc.textContent = 'Checking…';
      try { ui.s = await api('deploy/domain', { method: 'POST', json: { env: e.id } }); refresh(ui); } catch (err) { fail(err); rc.disabled = false; rc.textContent = 'Check again'; }
    };
  }
  if (hist.length) {
    const key = 'h-' + e.id;
    const det = h(`<details class="hs-history" data-key="${esc(key)}"${ui.open.has(key) ? ' open' : ''}><summary>Deploy history (${hist.length})</summary>
      <ol class="hs-hist">${hist.map(x => `<li><span class="badge ${x.state === 'done' ? 'badge-ok' : 'badge-danger'}">${x.state === 'done' ? 'Live' : 'Failed'}</span>
        <span>${esc(when(x.time))}</span><span class="hint">${esc(TRIGGER[x.trigger] || x.trigger)}${x.by ? ` by ${esc(x.by)}` : ''}${x.seconds != null ? ` · ${x.seconds} s` : ''}</span>
        ${x.state === 'done' ? `<span class="hint">${x.uploaded} uploaded, ${x.skipped} unchanged${x.url ? ` · <a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(host(x.url))}</a>` : ''}</span>` : `<span class="error-text">${esc(x.error || '')}</span>`}</li>`).join('')}</ol></details>`);
    td.append(det);
  }
  return tr;
}

// ---------------------------------------------------------------- Cloudflare DNS

function dnsBlock(ui) {
  const { s } = ui;
  const anyDomain = s.envs.some(e => e.eligible && e.domain);
  const box = h('<div class="hs-dns" data-dns></div>');
  if (!anyDomain || !s.canManage) return box;
  if (s.dns.connected) {
    box.append(h(`<div class="hs-dns__on"><span class="badge badge-ok">Cloudflare DNS connected</span><span class="hint">${s.dns.signIn ? 'Through the Cloudflare sign-in.' : `Token <code>••••${esc(s.dns.last4 || '')}</code>.`} The records each host asks for are added for you; records this CMS did not make are never changed without asking.</span>
      <button type="button" class="btn btn-sm btn-ghost row-end" data-dns-off>Remove</button></div>`));
    box.querySelector('[data-dns-off]').onclick = async () => {
      if (!await confirmBox('Remove the Cloudflare DNS connection?', 'No DNS record is deleted. New records will have to be added by hand.' + (s.dns.signIn && s.cloudflare.mode === 'own' && !(s.connections.cloudflare || {}).signIn ? ' You are signed out of Cloudflare here.' : ''), { ok: 'Remove', danger: true })) return;
      try { ui.s = await api('deploy/dns/disconnect', { method: 'POST', json: {} }); draw(ui); } catch (err) { fail(err); }
    };
    return box;
  }
  const lead = s.dns.onCloudflare ? 'Your domain\'s DNS is on Cloudflare. Connect it, and the CNAME and verification records are added for you.'
    : 'If your domain\'s DNS is on Cloudflare, connect it and the records are added for you. Otherwise, add the records shown above at your DNS provider.';
  const inner = h(`<div><p class="hint">${esc(lead)}</p>
    <div class="field"><label for="hs-dns-token">Cloudflare DNS token</label><input id="hs-dns-token" type="password" autocomplete="new-password" spellcheck="false">
      <span class="hint">${esc(s.dns.help)}</span></div>
    <div class="row"><button type="button" class="btn btn-sm" data-dns-on>Connect Cloudflare DNS</button></div><div data-msg></div></div>`);
  if (s.dns.onCloudflare) box.append(inner);
  else { const det = h('<details class="sw-more"><summary>My DNS is on Cloudflare</summary></details>'); det.append(inner); box.append(det); }
  const cf = s.cloudflare, use = x => { ui.s = x; draw(ui); };
  if (cf.connected || cf.mode === 'own') {
    const rest = pasteInstead([...inner.children].slice(1));
    let first;
    if (cf.connected) {
      first = h('<div class="row"><button type="button" class="btn btn-sm">Use the Cloudflare sign-in</button></div>');
      first.firstElementChild.onclick = async () => {
        try { use(await api('deploy/dns/connect', { method: 'POST', json: { signIn: true } })); toast('Cloudflare DNS connected', 'ok'); } catch (err) { fail(err); }
      };
    } else first = signIn(cf, use);
    inner.append(first, rest);
  }
  const input = inner.querySelector('#hs-dns-token');
  input.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); inner.querySelector('[data-dns-on]').click(); } };
  inner.querySelector('[data-dns-on]').onclick = async ev => {
    const b = ev.currentTarget; b.disabled = true;
    try { ui.s = await api('deploy/dns/connect', { method: 'POST', json: { token: input.value } }); toast('Cloudflare DNS connected', 'ok'); draw(ui); }
    catch (err) { inner.querySelector('[data-msg]').innerHTML = `<div class="error hs-msg" role="alert">${esc(err.message)}</div>`; b.disabled = false; }
  };
  return box;
}

// ---------------------------------------------------------------- the Overview and Publish pages

// Under each environment of the Environments card: where it is on the host, the last deploy, Deploy now or Retry.
// For people who publish; nothing shows until a host is connected.
export async function deployStrip(card) {
  let s;
  try { s = await api('deploy/status'); } catch (e) { return; }
  if (!s.active || !card.isConnected) return;
  const prov = s.providers.find(x => x.id === s.active) || { name: s.active };
  const head = card.querySelector('.card__head');
  if (head && !head.querySelector('.hs-strip-note')) {
    head.querySelector('h2').insertAdjacentHTML('afterend', `<span class="hint hs-strip-note">${s.auto ? `Each publish goes up to ${esc(prov.name)} by itself` : `On ${esc(prov.name)}: deploys only when asked`}</span>`);
  }
  let timer = 0;
  const paint = () => {
    for (const e of s.envs) {
      const pipe = card.querySelector(`.pipe[data-env="${CSS.escape(e.id)}"]`);
      if (!pipe) continue;
      let box = pipe.querySelector('.hs-pipe');
      if (!box) { box = h('<div class="hs-pipe"></div>'); pipe.querySelector('.pipe__actions').before(box); }
      box.replaceChildren(...stripRow(s, e, prov, () => refreshStrip()));
    }
    clearTimeout(timer);
    const busy = s.setup || s.envs.some(e => e.job && e.job.state === 'running');
    const recent = s.envs.some(e => e.job && e.job.state !== 'running');
    if (busy || recent) timer = setTimeout(() => { if (card.isConnected) refreshStrip(); }, 1500);
  };
  const refreshStrip = async () => {
    try { s = await api('deploy/status'); } catch (e) { return; }
    if (card.isConnected) paint();
  };
  paint();
}

function stripRow(s, e, prov, again) {
  const host_ = `<span class="hs-pipe__host">${esc(prov.name)}</span>`;
  if (!e.eligible) return [h(`<div class="hs-pipe__line">${host_}<span class="hint">Kept here: needs sign-in</span></div>`)];
  const last = (e.history || [])[0];
  const busy = e.job && e.job.state === 'running';
  let state;
  if (busy) state = `<span class="badge badge-brand">Deploying</span><span class="hint">${esc(e.job.stage)}${e.job.total ? ` ${e.job.done}/${e.job.total}` : ''}</span>`;
  else if (last) state = `<span class="badge ${last.state === 'done' ? 'badge-ok' : 'badge-danger'}">${last.state === 'done' ? 'Live' : 'Failed'}</span><span class="hint" title="${esc(when(last.time))}">${esc(ago(last.time))}</span>`;
  else state = '<span class="hint">Not deployed yet</span>';
  const failed = last && last.state === 'failed' && !busy;
  const line = h(`<div class="hs-pipe__line">${host_}${state}</div>`);
  const out = [line];
  if (failed) out.push(h(`<div class="error-text hs-pipe__err">${esc(last.error || '')}</div>`));
  const acts = h('<div class="hs-pipe__acts"></div>');
  if (e.target && e.target.url) acts.append(h(`<a class="hs-pipe__addr" href="${esc(e.target.url)}" target="_blank" rel="noopener">${esc(host(e.target.url))}</a>`));
  if (s.canDeploy && e.published) {
    const b = h(`<button type="button" class="btn btn-xs${failed ? ' btn-primary' : ''}"${busy ? ' disabled' : ''}>${busy ? 'Deploying…' : failed ? 'Retry' : 'Deploy now'}</button>`);
    b.onclick = async () => {
      b.disabled = true; b.textContent = 'Starting…';
      try { await api('deploy/run', { method: 'POST', json: { env: e.id, retry: !!failed } }); again(); } catch (err) { fail(err); b.disabled = false; b.textContent = failed ? 'Retry' : 'Deploy now'; }
    };
    acts.append(b);
  }
  out.push(acts);
  return out;
}
