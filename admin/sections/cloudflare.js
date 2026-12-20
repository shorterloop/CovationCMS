// Signing in to Cloudflare instead of pasting tokens (features/_cloudflare_auth.py). Used by sections/hosting.js, for hosting and for DNS.
import { api, esc, h, toast, fail, copyText } from '../common.js';

const DOCS = 'https://developers.cloudflare.com/fundamentals/oauth/create-an-oauth-client/';

// The button and, the first time, the app to register. done(status): the app was saved.
export function signIn(cf, done, label = 'Sign in with Cloudflare') {
  const box = h(`<div class="hs-cf"><div class="row"><button type="button" class="btn btn-primary" data-go>${esc(label)}</button>
    ${cf.app ? '<button type="button" class="btn btn-sm btn-ghost" data-edit>Change the app</button>' : ''}</div>
    <div data-app></div>${cf.error ? `<div class="error hs-msg" role="alert">${esc(cf.error)}</div>` : ''}<div data-msg></div></div>`);
  const place = box.querySelector('[data-app]');
  const say = err => { box.querySelector('[data-msg]').innerHTML = `<div class="error hs-msg" role="alert">${esc(err.message)}</div>`; };
  const go = async () => {
    const b = box.querySelector('[data-go]');
    b.disabled = true;
    try { location.href = (await api('deploy/cloudflare/start', { method: 'POST', json: {} })).url; } catch (err) { say(err); b.disabled = false; }
  };
  const edit = () => {
    if (place.firstChild) { place.replaceChildren(); return; }
    place.append(appForm(cf, status => { done(status); toast('Saved. Now sign in.', 'ok'); }));
    place.querySelector('input').focus();
  };
  box.querySelector('[data-go]').onclick = cf.app ? go : edit;
  if (cf.app) box.querySelector('[data-edit]').onclick = edit;
  return box;
}

function appForm(cf, saved) {
  const el = h(`<div class="hs-app"><p>Once only: register this CMS as an app in your Cloudflare account.</p>
    <ol><li>In Cloudflare, open Manage Account, then OAuth clients, and choose Create client. <a href="${DOCS}" target="_blank" rel="noopener">Cloudflare's guide</a></li>
      <li>Response type: Code. Grant types: Authorization Code and Refresh Token. Token authentication method: client_secret_post.</li>
      <li>Redirect URL: <span class="sw-value"><code>${esc(cf.here)}</code><button type="button" class="btn btn-xs" data-copy-url>Copy</button></span></li>
      <li>Scopes: ${cf.permissions.map(esc).join(', ')}.</li>
      <li>Leave it private, and enter its ID and secret here.</li></ol>
    <div class="hs-fields"><div class="field"><label for="hs-cf-id">Client ID</label><input id="hs-cf-id" type="text" autocomplete="off" spellcheck="false" value="${esc(cf.clientId || '')}"></div>
      <div class="field"><label for="hs-cf-secret">Client secret</label><input id="hs-cf-secret" type="password" autocomplete="new-password" spellcheck="false" placeholder="${cf.app ? 'Saved. Leave empty to keep it.' : ''}"></div></div>
    <div class="row"><button type="button" class="btn btn-sm" data-save>Save the app</button></div><div data-said></div></div>`);
  el.querySelector('[data-copy-url]').onclick = () => copyText(cf.here).then(() => toast('Copied', 'ok'));
  const save = async () => {
    const b = el.querySelector('[data-save]');
    b.disabled = true;
    try {
      saved(await api('deploy/cloudflare/app', { method: 'POST', json: { clientId: el.querySelector('#hs-cf-id').value.trim(), secret: el.querySelector('#hs-cf-secret').value.trim() } }));
    } catch (err) { el.querySelector('[data-said]').innerHTML = `<div class="error hs-msg" role="alert">${esc(err.message)}</div>`; b.disabled = false; }
  };
  el.querySelector('[data-save]').onclick = save;
  el.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('input')) { e.preventDefault(); e.stopPropagation(); save(); } });
  return el;
}

// Who is signed in, and the account to use.
export function accountField(cf, chosen) {
  const who = cf.mode === 'shared' ? `Uses the Cloudflare connection of ${esc(cf.from)}.` : 'Signed in to Cloudflare.';
  const one = cf.accounts[0] || { id: '', name: '' };
  if (cf.accounts.length < 2) return h(`<div class="field"><span>${who}</span><span class="hint">Account: ${esc(one.name)}</span><input type="hidden" data-account value="${esc(one.id)}"></div>`);
  return h(`<div class="field"><span>${who}</span><label for="hs-cf-account">Account</label><select id="hs-cf-account" data-account>${cf.accounts.map(a =>
    `<option value="${esc(a.id)}"${a.id === chosen ? ' selected' : ''}>${esc(a.name)}</option>`).join('')}</select></div>`);
}

// May the other sites of this CMS use it too?
export function shareBox(cf, changed) {
  if (!cf.connected || !cf.canShare) return '';
  const el = h(`<div class="hs-share"><label class="check"><input type="checkbox"${cf.shared ? ' checked' : ''}> Other sites in this CMS may use this Cloudflare connection</label>
    <span class="hint">Whoever manages settings in one of them can then add projects and change DNS records in this Cloudflare account.</span></div>`);
  const box = el.querySelector('input');
  box.onchange = async () => {
    try { changed(await api('deploy/cloudflare/share', { method: 'POST', json: { on: box.checked } })); toast('Saved', 'ok'); } catch (err) { box.checked = !box.checked; fail(err); }
  };
  return el;
}
