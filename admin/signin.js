// The sign-in screen, "Forgot your password?", and the page an emailed reset link opens (/admin/reset?token=…).
import { api, esc, h, toast, copyText } from './common.js';
import { passwordStrength } from './core-screens.js';
import { suggestPassword } from './account.js';

const I = {
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/>',
  lock: '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
  eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff: '<path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4M6.3 6.3C3.6 8.1 2 12 2 12s3.6 7 10 7a9.6 9.6 0 0 0 5.7-1.8M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  shield: '<path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.6 7.5 9.5 4.3-.9 7.5-4.9 7.5-9.5V6z"/><path d="m8.8 12.2 2.2 2.2 4.4-4.6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 6.5 8.5 7 8.5-7"/>',
  db: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>',
  term: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3M12.5 15H17"/>',
  back: '<path d="M15 6l-6 6 6 6"/>',
  warn: '<path d="M12 4 2.5 20h19z"/><path d="M12 10v4M12 17v.01"/>',
  spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8"/>',
};
const ic = (n, cls = '') => `<svg class="auth-ic ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[n]}</svg>`;
const GOOGLE = '<svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.6 5.4 2.6 13.3l7.9 6.1C12.4 13.7 17.7 9.5 24 9.5z"/><path fill="#4285F4" d="M46.1 24.6c0-1.6-.1-3.1-.4-4.6H24v9h12.4c-.5 2.9-2.2 5.4-4.6 7l7.4 5.8c4.3-4 6.9-9.9 6.9-17.2z"/><path fill="#FBBC05" d="M10.5 28.6c-.5-1.4-.8-3-.8-4.6s.3-3.2.8-4.6l-7.9-6.1C1 16.6 0 20.2 0 24s1 7.4 2.6 10.7l7.9-6.1z"/><path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.4-5.8c-2.1 1.4-4.8 2.3-8.5 2.3-6.3 0-11.6-4.2-13.5-10l-7.9 6.1C6.6 42.6 14.6 48 24 48z"/></svg>';

function logo() {
  return '<img class="auth__logo" src="/admin/brand/logo-color.svg" alt="Covation Labs" width="150" height="48">';
}

// How private the connection is, said plainly under the form.
function connection() {
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
  if (location.protocol === 'https:') return `<div class="auth__secure is-ok">${ic('lock')}<span>Encrypted connection to <strong>${esc(location.host)}</strong></span></div>`;
  if (local) return `<div class="auth__secure">${ic('lock')}<span>Private connection on this computer</span></div>`;
  return `<div class="auth__secure is-warn">${ic('warn')}<span>This connection is not encrypted. Use <strong>https://</strong> before signing in on a live server.</span></div>`;
}

function frame(root, opts, cardHtml) {
  root.innerHTML = `<div class="auth">
    <aside class="auth__brand" aria-hidden="false">
      <div class="auth__brand-top">${logo(opts)}</div>
      <div class="auth__pitch">
        <span class="auth__eyebrow">Content studio</span>
        <h2>Your website, calm and in control.</h2>
        <p>Write, design and publish in one place. Every change is kept, and any of them can be undone.</p>
        <ul class="auth__trust">
          <li>${ic('shield')}<span><strong>Protected sign-in</strong>Wrong passwords pause sign-in; passwords are stored only as salted hashes.</span></li>
          <li>${ic('clock')}<span><strong>Short sessions</strong>You are signed out after 12 hours, and can sign out other browsers any time.</span></li>
          <li>${ic('undo')}<span><strong>Nothing is lost</strong>Every change is in the activity log, ready to put back.</span></li>
        </ul>
      </div>
      <div class="auth__art" aria-hidden="true">
        <div class="auth__win"><div class="auth__win-bar"><i></i><i></i><i></i><span></span></div>
          <div class="auth__win-body"><b class="w60"></b><b class="w90"></b><b class="w75"></b><div class="auth__win-cards"><em></em><em></em><em></em></div></div></div>
        <div class="auth__chip auth__chip--a">${ic('shield')} Published</div>
        <div class="auth__chip auth__chip--b">${ic('undo')} Saved · 2 min ago</div>
      </div>
      <div class="auth__credit">Covation Labs · a Shorter Loop company</div>
    </aside>
    <main class="auth__panel">
      <div class="auth__mobile-logo">${logo(opts)}</div>
      <div class="auth__card">${cardHtml}</div>
      <p class="auth__foot">${ic('lock')} Private area. Not shown to search engines.</p>
    </main></div>`;
  return root.querySelector('.auth__card');
}

function wireReveal(scope) {
  scope.querySelectorAll('[data-reveal]').forEach(b => {
    const input = b.parentElement.querySelector('input');
    b.onclick = () => {
      const show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      b.innerHTML = ic(show ? 'eyeOff' : 'eye');
      b.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
      b.setAttribute('aria-pressed', String(show));
      input.focus();
    };
  });
}

const field = (id, label, name, type, icon, auto, extra = '') => `<div class="auth-field">
  <div class="auth-field__label"><label for="${id}">${label}</label>${extra}</div>
  <div class="auth-input">${ic(icon, 'auth-input__icon')}<input id="${id}" name="${name}" type="${type}" autocomplete="${auto}" spellcheck="false" autocapitalize="off" required>
  ${type === 'password' ? `<button type="button" class="auth-input__reveal" data-reveal aria-label="Show password" aria-pressed="false">${ic('eye')}</button>` : ''}</div></div>`;

function shake(card) {
  card.classList.remove('is-shaking'); void card.offsetWidth; card.classList.add('is-shaking');
}

export async function signInScreen(root, { error = '', onSignedIn }) {
  const opts = await api('auth/options').catch(() => ({ google: false, password: true, siteName: 'Website' }));
  const site = opts.siteName || 'your website';
  const card = frame(root, opts, `
    <div class="auth__site"><span class="auth__site-mark">${esc(site[0].toUpperCase())}</span><span>Signing in to <strong>${esc(site)}</strong></span></div>
    <h1>Welcome back</h1>
    <p class="auth__lede">Sign in to edit and publish your site.</p>
    <div class="auth__msg" role="alert">${error ? `<div class="auth__error">${ic('warn')}<span>${esc(error)}</span></div>` : ''}</div>
    ${opts.panel ? `<a class="btn btn-google auth__google" href="${esc(opts.panel.url)}">Continue with your account at ${esc(opts.panel.host)}</a>
      ${opts.google || opts.password ? '<div class="auth__or"><span>or with an account of this site</span></div>' : ''}` : ''}
    ${opts.google ? `<a class="btn btn-google auth__google" href="/admin/api/auth/google">${GOOGLE} Continue with Google</a>` : ''}
    ${opts.google && opts.password ? '<div class="auth__or"><span>or with your password</span></div>' : ''}
    ${opts.password ? `<form novalidate>
      ${field('u', 'Email or username', 'username', 'text', 'user', 'username')}
      ${field('p', 'Password', 'password', 'password', 'lock', 'current-password', '<button type="button" class="auth__link" data-forgot>Forgot password?</button>')}
      <div class="auth__caps" hidden>${ic('warn')} Caps Lock is on</div>
      <button class="btn btn-primary auth__submit">${ic('lock')}<span>Sign in</span></button>
    </form>` : '<p class="auth__lede">Password sign-in is switched off. Ask an owner to turn it on in Settings → Sign-in.</p>'}
    ${connection()}`);
  const form = card.querySelector('form');
  if (!form) return;
  wireReveal(card);
  const msg = card.querySelector('.auth__msg'), caps = card.querySelector('.auth__caps'), btn = form.querySelector('.auth__submit');
  form.password.addEventListener('keyup', e => { caps.hidden = !(e.getModifierState && e.getModifierState('CapsLock')); });
  form.password.addEventListener('blur', () => { caps.hidden = true; });
  card.querySelector('[data-forgot]').onclick = () => forgotScreen(root, opts, form.username.value.trim(), () => signInScreen(root, { onSignedIn }));
  setTimeout(() => (form.username.value ? form.password : form.username).focus(), 30);
  form.onsubmit = async e => {
    e.preventDefault();
    if (!form.username.value.trim() || !form.password.value) {
      msg.innerHTML = `<div class="auth__error">${ic('warn')}<span>Enter your email or username, and your password.</span></div>`;
      shake(card); return;
    }
    btn.disabled = true; btn.classList.add('is-busy'); btn.querySelector('span').textContent = 'Signing in…';
    try {
      await api('login', { method: 'POST', json: { username: form.username.value, password: form.password.value } });
      btn.querySelector('span').textContent = 'Signed in';
      // came from a preview link (/preview, /admin/preview/…): go back there. Only a path on this site.
      const next = new URLSearchParams(location.search).get('next') || '';
      if (/^\/(?!\/)[^\\]*\/preview(\/|$|\?)/.test(next) || /^\/preview(\/|$)/.test(next)) { location.replace(next); return; }
      onSignedIn();
    } catch (err) {
      msg.innerHTML = `<div class="auth__error">${ic('warn')}<span>${esc(err.message)}</span></div>`;
      btn.disabled = false; btn.classList.remove('is-busy'); btn.querySelector('span').textContent = 'Sign in';
      form.password.value = ''; form.password.focus();
      shake(card);
    }
  };
}

async function forgotScreen(root, opts, typed, back) {
  const help = await api('auth/reset-help').catch(() => ({ email: false, command: 'python3 cms/server.py adduser you@example.com' }));
  const site = esc(opts.siteName || 'this site');
  const card = frame(root, opts, `
    <button type="button" class="auth__back" data-back>${ic('back')} Back to sign in</button>
    <h1>Forgot your password?</h1>
    <p class="auth__lede">No problem. ${help.email ? 'We can email you a link to choose a new one.' : 'Here is how to get back in.'}</p>
    ${help.email ? `<section class="auth-way">
      <div class="auth-way__head">${ic('mail', 'auth-way__icon')}<div><h2>Email me a reset link</h2><p>The link works once, for 30 minutes.</p></div></div>
      <form class="auth-way__form" novalidate>${field('fu', 'Email or username', 'username', 'text', 'user', 'username')}
        <button class="btn btn-primary auth__submit"><span>Send the link</span></button></form>
      <div class="auth__msg" role="status"></div></section>` : ''}
    <section class="auth-way">
      <div class="auth-way__head">${ic('user', 'auth-way__icon')}<div><h2>Ask an owner or admin</h2><p>Anyone who looks after ${site} can set a new password for you under <strong>People</strong>, then tell you it in person or in a private message.</p></div></div></section>
    <details class="auth-way auth-way--more">
      <summary>${ic('term', 'auth-way__icon')}<span>I run the server myself</span></summary>
      <p>In the folder the CMS runs from, this sets a new password:</p>
      <div class="auth-code"><pre>${esc(help.command)}</pre><button type="button" class="btn btn-sm" data-copy-cmd>Copy</button></div></details>`);
  card.classList.add('auth__card--wide');
  wireReveal(card);
  card.querySelector('[data-back]').onclick = back;
  card.querySelector('[data-copy-cmd]').onclick = () => copyText(help.command).then(() => toast('Copied', 'ok'));
  const f = card.querySelector('.auth-way__form');
  if (f) {
    f.username.value = typed || '';
    f.onsubmit = async e => {
      e.preventDefault();
      const out = f.parentElement.querySelector('.auth__msg'), b = f.querySelector('button');
      if (!f.username.value.trim()) { out.innerHTML = `<div class="auth__error">${ic('warn')}<span>Enter your email or username.</span></div>`; return; }
      b.disabled = true;
      try {
        await api('password/forgot', { method: 'POST', json: { username: f.username.value.trim() } });
        out.innerHTML = `<div class="auth__ok">${ic('mail')}<span>If an account matches, a link is on its way. Check your inbox (and the spam folder).</span></div>`;
      } catch (err) { out.innerHTML = `<div class="auth__error">${ic('warn')}<span>${esc(err.message)}</span></div>`; }
      finally { b.disabled = false; }
    };
  }
}

// /admin/reset?token=…: choose a new password from an emailed link.
export async function resetScreen(root, token, onDone) {
  const opts = await api('auth/options').catch(() => ({ siteName: 'Website' }));
  const card = frame(root, opts, `
    <h1>Choose a new password</h1>
    <p class="auth__lede">Use one you don't use anywhere else.</p>
    <form novalidate>
      ${field('np', 'New password', 'password', 'password', 'lock', 'new-password')}
      <div class="auth-meter" data-score="0"><span></span><span></span><span></span><span></span></div>
      <div class="auth-meter__row"><strong data-label>At least 10 characters</strong><button type="button" class="auth__link" data-suggest>${ic('spark')} Suggest one</button></div>
      ${field('np2', 'Type it again', 'again', 'password', 'lock', 'new-password')}
      <div class="auth__msg" role="alert"></div>
      <button class="btn btn-primary auth__submit" disabled>${ic('lock')}<span>Save and sign in</span></button>
    </form>`);
  wireReveal(card);
  const f = card.querySelector('form'), meter = card.querySelector('.auth-meter'), label = card.querySelector('[data-label]'), btn = f.querySelector('.auth__submit');
  const rate = () => {
    const s = passwordStrength(f.password.value, [opts.siteName]);
    meter.dataset.score = f.password.value ? s.score : 0;
    label.textContent = f.password.value ? s.label : 'At least 10 characters';
    btn.disabled = f.password.value.length < 10 || f.password.value !== f.again.value;
  };
  f.addEventListener('input', rate);
  card.querySelector('[data-suggest]').onclick = () => {
    const pw = suggestPassword(); f.password.value = pw; f.again.value = pw;
    f.password.type = 'text'; rate();
    copyText(pw).then(() => toast('Suggested and copied. Keep it in your password manager.', 'ok'));
  };
  f.onsubmit = async e => {
    e.preventDefault();
    if (btn.disabled) return;
    btn.disabled = true;
    try {
      await api('password/reset', { method: 'POST', json: { token, password: f.password.value } });
      history.replaceState(null, '', '/admin');
      toast('Password saved. You are signed in.', 'ok');
      onDone();
    } catch (err) {
      card.querySelector('.auth__msg').innerHTML = `<div class="auth__error">${ic('warn')}<span>${esc(err.message)}</span></div>`;
      btn.disabled = false; shake(card);
    }
  };
}
