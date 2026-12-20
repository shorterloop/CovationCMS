// The page an invited person opens from their email: set a name and password, or continue with Google.
const card = document.getElementById('card');
const token = new URLSearchParams(location.search).get('token') || '';
history.replaceState(null, '', location.pathname);          // keep the token out of the address bar and history
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

async function call(path, method = 'GET', body) {
  const res = await fetch(path, { method, credentials: 'same-origin', headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || 'Something went wrong. Try again.');
  return data;
}

function problem(message) {
  card.innerHTML = `<h1>Invitation</h1><p class="error invite__error">${esc(message)}</p><p class="hint">Already have access? <a href="/admin">Sign in</a>.</p>`;
}

async function start() {
  if (!token) return problem('This link has no invitation in it. Open the link from your email again.');
  let inv;
  try { inv = await call('/admin/_team/invite?token=' + encodeURIComponent(token)); } catch (err) { return problem(err.message); }
  card.innerHTML = `
    <h1>Join ${esc(inv.siteName || 'the website')}</h1>
    <p class="hint">${esc(inv.by)} invited <strong>${esc(inv.email)}</strong> as <strong>${esc(inv.roleName)}</strong>.</p>
    <p class="invite__role">${esc(inv.roleDescription)}</p>
    ${inv.message ? `<blockquote class="invite__message">${esc(inv.message)}</blockquote>` : ''}
    ${inv.google ? `<button class="btn btn-google invite__google" type="button" data-google>Continue with Google</button>
      <p class="hint invite__google-hint">Use the Google account for ${esc(inv.email)}.</p>` : ''}
    ${inv.google && inv.password ? '<div class="signin__or">or set a password</div>' : ''}
    ${inv.password ? `<form novalidate>
      <div class="field"><label for="i-name">Your name</label><input class="input" id="i-name" name="name" autocomplete="name" required></div>
      <div class="field"><label for="i-pw">Password</label><input class="input" id="i-pw" name="password" type="password" autocomplete="new-password" minlength="10" required>
        <span class="hint">At least 10 characters.</span></div>
      <p class="error" data-err hidden></p>
      <button class="btn btn-primary invite__submit">Accept and sign in</button></form>` : ''}
    <p class="hint invite__foot">This link works once and expires on ${esc(inv.expires.slice(0, 10))}.</p>`;
  const form = card.querySelector('form');
  if (form) form.onsubmit = async e => {
    e.preventDefault();
    const err = card.querySelector('[data-err]');
    err.hidden = true;
    const btn = form.querySelector('button');
    btn.disabled = true;
    try {
      const r = await call('/admin/_team/accept', 'POST', { token, name: form.name.value, password: form.password.value });
      location.href = r.redirect;
    } catch (ex) { err.textContent = ex.message; err.hidden = false; btn.disabled = false; }
  };
  const g = card.querySelector('[data-google]');
  if (g) g.onclick = async () => {
    g.disabled = true;
    try { const r = await call('/admin/_team/google', 'POST', { token, name: form ? form.name.value : '' }); location.href = r.redirect; }
    catch (ex) { problem(ex.message); }
  };
}
start();
