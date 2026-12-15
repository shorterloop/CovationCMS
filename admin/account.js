// Your account: name, username, email and password, where you are signed in, and how the account is protected.
// Changing how you sign in (username, email, password) asks for your current password; the server checks it again.
import { api, esc, h, ago, when, toast, fail, copyText } from './common.js';
import { passwordStrength } from './core-screens.js';

const I = {
  shield: '<path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.6 7.5 9.5 4.3-.9 7.5-4.9 7.5-9.5V6z"/><path d="m8.8 12.2 2.2 2.2 4.4-4.6"/>',
  lock: '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/><circle cx="12" cy="15.5" r="1.3"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="m10.8 12.2 8.7-8.7M16.5 6.5l2.5 2.5M14 9l2 2"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/>',
  at: '<circle cx="12" cy="12" r="4"/><path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-4 8"/>',
  tag: '<path d="M3 12V4.5A1.5 1.5 0 0 1 4.5 3H12l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1.3"/>',
  laptop: '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>',
  phone: '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18.5h2"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  dot: '<circle cx="12" cy="12" r="3.5"/>',
  eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff: '<path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4M6.3 6.3C3.6 8.1 2 12 2 12s3.6 7 10 7a9.6 9.6 0 0 0 5.7-1.8M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5.5A1.5 1.5 0 0 0 14.5 4h-9A1.5 1.5 0 0 0 4 5.5v9A1.5 1.5 0 0 0 5.5 16H8"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 6.5 8.5 7 8.5-7"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  out: '<path d="M15 4h3.5A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5H15M10 16l4-4-4-4M14 12H4"/>',
};
const ic = (n, cls = '') => `<svg class="acct-ic ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[n]}</svg>`;

// A random password with every kind of character, from the browser's secure generator.
export function suggestPassword(length = 20) {
  const sets = ['ABCDEFGHJKLMNPQRSTUVWXYZ', 'abcdefghijkmnopqrstuvwxyz', '23456789', '!@#$%^&*-_=+?'];
  const all = sets.join('');
  const pick = (s) => { const a = new Uint32Array(1); let x; do { crypto.getRandomValues(a); x = a[0]; } while (x >= 2 ** 32 - (2 ** 32 % s.length)); return s[x % s.length]; };
  const chars = sets.map(pick);
  while (chars.length < length) chars.push(pick(all));
  for (let i = chars.length - 1; i > 0; i--) {             // shuffle, so the guaranteed kinds are not always first
    const a = new Uint32Array(1); crypto.getRandomValues(a);
    const j = a[0] % (i + 1); [chars[i], chars[j]] = [chars[j], chars[i]];
  }
  return chars.join('');
}

function device(agent = '') {
  const browser = /Edg\//.test(agent) ? 'Edge' : /OPR\//.test(agent) ? 'Opera' : /Firefox\//.test(agent) ? 'Firefox' : /Chrome\//.test(agent) ? 'Chrome' : /Safari\//.test(agent) ? 'Safari' : 'A browser';
  const os = /iPhone|iPad/.test(agent) ? 'iOS' : /Android/.test(agent) ? 'Android' : /Mac OS X|Macintosh/.test(agent) ? 'macOS' : /Windows/.test(agent) ? 'Windows' : /Linux/.test(agent) ? 'Linux' : '';
  return { label: os ? `${browser} on ${os}` : browser, mobile: /Mobi|iPhone|Android/.test(agent) };
}

const RULES = [
  ['len', 'At least 10 characters', true],
  ['long', '14 or more characters', false],
  ['case', 'Upper and lower case letters', false],
  ['num', 'A number', false],
  ['sym', 'A symbol, such as ! # or %', false],
  ['own', 'Not your name, username, email or site name', true],
];

function ruleState(pw, words) {
  const low = pw.toLowerCase();
  return {
    len: pw.length >= 10, long: pw.length >= 14, case: /[a-z]/.test(pw) && /[A-Z]/.test(pw), num: /\d/.test(pw), sym: /[^A-Za-z0-9]/.test(pw),
    own: !!pw && !words.some(w => w && w.length >= 3 && low.includes(w.toLowerCase())),
  };
}

export async function accountPage(main, me) {
  main.classList.add('acct-main');
  const wrap = h('<div class="acct"><div class="empty">Loading your account…</div></div>');
  main.append(wrap);
  let a;
  try { a = await api('account'); } catch (err) { wrap.innerHTML = `<div class="empty"><strong>Your account could not be loaded</strong>${esc(err.message)}</div>`; return; }
  render(wrap, a, me);
}

function words(a) {
  return [a.email.split('@')[0], a.email.split('@')[1]?.split('.')[0], a.username, ...String(a.name || '').split(/\s+/), a.siteName];
}

function checks(a) {
  const year = 365 * 864e5;
  const others = a.sessions.filter(s => !s.current).length;
  return [
    { ok: a.hasPassword, label: a.hasPassword ? 'Password set' : 'No password yet', hint: a.hasPassword ? 'Stored only as a salted hash' : 'You sign in with Google only' },
    { ok: a.hasPassword && !!a.passwordChanged && Date.now() - Date.parse(a.passwordChanged) < year, label: 'Password changed this year',
      hint: a.passwordChanged ? `Changed ${ago(a.passwordChanged)}` : 'Not changed since the account was made' },
    { ok: !!a.username, label: 'Username set', hint: a.username ? `Sign in as ${a.username}` : 'Add one to sign in without your email' },
    { ok: others === 0, label: others ? `${others} other sign-in${others > 1 ? 's' : ''}` : 'Only this browser', hint: others ? 'Check them below' : 'No other browser is signed in' },
    { ok: a.notices, label: a.notices ? 'Security emails on' : 'Security emails off', hint: a.notices ? 'You hear about every change' : 'Set up email in Settings › Advanced' },
  ];
}

function render(wrap, a, me) {
  const list = checks(a);
  const score = list.filter(c => c.ok).length;
  const initials = (a.name || a.username || a.email).trim().split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase();
  const pct = Math.round(score / list.length * 100);
  wrap.innerHTML = `
    <section class="acct-hero">
      <div class="acct-hero__who">
        <span class="acct-avatar" aria-hidden="true">${esc(initials)}</span>
        <div class="acct-hero__text">
          <span class="acct-eyebrow">${ic('shield')} Sign-in &amp; security</span>
          <h1>${esc(a.name || a.username || 'Your account')}</h1>
          <p>${esc(a.email)} <span class="acct-role">${esc(a.roleName || a.role)}</span></p>
        </div>
      </div>
      <div class="acct-score" role="img" aria-label="Account protection: ${score} of ${list.length} checks pass">
        <svg viewBox="0 0 120 120" class="acct-ring" aria-hidden="true"><circle cx="60" cy="60" r="50" class="acct-ring__track"/>
          <circle cx="60" cy="60" r="50" class="acct-ring__fill" pathLength="100" stroke-dasharray="${pct} 100"/></svg>
        <div class="acct-score__num"><strong>${score}/${list.length}</strong><span>${score === list.length ? 'Well protected' : score >= 3 ? 'Good, can be better' : 'Needs attention'}</span></div>
      </div>
      <ul class="acct-checks">${list.map(c => `<li class="${c.ok ? 'is-ok' : 'is-todo'}">${ic(c.ok ? 'check' : 'dot')}<span><strong>${esc(c.label)}</strong><small>${esc(c.hint)}</small></span></li>`).join('')}</ul>
    </section>
    <div class="acct-grid">
      <div class="acct-col">
        <section class="card acct-card" data-profile>
          <div class="card__head">${ic('user', 'acct-ic--tile')}<div><h2>Profile and sign-in names</h2><p class="hint">You sign in with your username or your email.</p></div></div>
          <div class="acct-rows"></div>
        </section>
        <section class="card acct-card" data-password></section>
      </div>
      <aside class="acct-col">
        <section class="card acct-card" data-sessions></section>
        <section class="card acct-card">
          <div class="card__head">${ic('clock', 'acct-ic--tile')}<div><h2>Account history</h2></div></div>
          <dl class="acct-facts">
            <div><dt>Account created</dt><dd>${a.created ? esc(when(a.created)) : '—'}</dd></div>
            <div><dt>Sign-in before this one</dt><dd>${a.previousLogin ? esc(when(a.previousLogin)) : 'This is the first'}</dd></div>
            <div><dt>Password last changed</dt><dd>${a.passwordChanged ? esc(when(a.passwordChanged)) : a.hasPassword ? 'Not since it was set' : 'No password'}</dd></div>
            ${a.emailChanged ? `<div><dt>Email last changed</dt><dd>${esc(when(a.emailChanged))}</dd></div>` : ''}
          </dl>
        </section>
        <section class="card acct-card acct-vault">
          <div class="acct-vault__head">${ic('lock')}<h2>How your password is kept</h2></div>
          <p>Your password is never stored or shown. The server keeps only a salted hash (${esc(a.hashing)}), so nobody can read it, owners included.</p>
          <p>Five wrong passwords in a row pause sign-in for a minute. A changed password signs out your other browsers.</p>
        </section>
        <section class="card acct-card">
          <div class="card__head">${ic('key', 'acct-ic--tile')}<div><h2>What makes a strong password</h2></div></div>
          <ul class="acct-tips">
            <li><strong>Long beats clever.</strong> 14 characters or more, or four random words: <em>maple-orbit-violin-tundra</em>.</li>
            <li><strong>One password, one place.</strong> Never reuse a password from another site: leaks elsewhere are tried here first.</li>
            <li><strong>Let a password manager remember it.</strong> 1Password, Bitwarden, or your browser's own keep it safe and fill it in.</li>
            <li><strong>Leave out what people know.</strong> No names, birthdays, the site's name, or patterns like <em>1234</em> and <em>qwerty</em>.</li>
          </ul>
        </section>
      </aside>
    </div>`;
  profileRows(wrap.querySelector('[data-profile] .acct-rows'), a, me, () => reload(wrap, me));
  passwordCard(wrap.querySelector('[data-password]'), a, () => reload(wrap, me));
  sessionsCard(wrap.querySelector('[data-sessions]'), a, () => reload(wrap, me));
}

async function reload(wrap, me) {
  try { render(wrap, await api('account'), me); } catch (err) { fail(err); }
}

function updateSidebar(a) {
  const side = document.querySelector('.side__user');
  if (!side) return;
  const shown = a.name || a.email || '';
  const avatar = side.querySelector('.avatar');
  if (avatar && shown) avatar.textContent = shown[0].toUpperCase();
  const who = side.querySelector('.side__who > span:first-child');   // the sidebar's name line
  if (who) { who.textContent = shown; who.title = a.email || ''; }
}

function revealButton(input) {
  const b = h(`<button type="button" class="acct-reveal" aria-label="Show password" aria-pressed="false">${ic('eye')}</button>`);
  b.onclick = () => {
    const show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    b.innerHTML = ic(show ? 'eyeOff' : 'eye');
    b.setAttribute('aria-pressed', String(show));
    b.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    input.focus();
  };
  return b;
}

function secretField(id, label, name, autocomplete, extra = '') {
  const f = h(`<div class="field acct-field"><label for="${id}">${label}</label>
    <div class="acct-secret">${ic('lock', 'acct-secret__lock')}<input id="${id}" class="input" type="password" name="${name}" autocomplete="${autocomplete}" spellcheck="false" autocapitalize="off"></div>${extra}</div>`);
  const input = f.querySelector('input');
  f.querySelector('.acct-secret').append(revealButton(input));
  return f;
}

// ---- name, username and email: one row each, opened in place
function profileRows(box, a, me, done) {
  const rows = [
    { key: 'name', icon: 'tag', label: 'Name', value: a.name, empty: 'Not set', hint: 'Shown in the admin and as the author of your posts.', type: 'text', auto: 'name', needs: false },
    { key: 'username', icon: 'user', label: 'Username', value: a.username, empty: 'Not set', hint: '3 to 60 letters, numbers, dots, dashes or underscores.', type: 'text', auto: 'username', needs: true },
    { key: 'email', icon: 'at', label: 'Email', value: a.email, empty: '', hint: 'You sign in with it, and security emails go to it. Google sign-in must use this address too.', type: 'email', auto: 'email', needs: true },
  ];
  box.innerHTML = '';
  for (const r of rows) {
    const row = h(`<div class="acct-row">
      <span class="acct-row__icon">${ic(r.icon)}</span>
      <div class="acct-row__main"><span class="acct-row__label">${r.label}</span><span class="acct-row__value ${r.value ? '' : 'is-empty'}">${esc(r.value || r.empty)}</span></div>
      <button type="button" class="btn btn-sm acct-row__edit">Change</button>
      <form class="acct-edit" hidden novalidate></form></div>`);
    const form = row.querySelector('form');
    const open = () => {
      box.querySelectorAll('.acct-row.is-open').forEach(o => o !== row && o.querySelector('[data-cancel]')?.click());
      row.classList.add('is-open');
      form.hidden = false;
      row.querySelector('.acct-row__edit').hidden = true;
      const askPassword = r.needs && a.hasPassword;
      form.innerHTML = `<div class="field acct-field"><label for="acct-${r.key}">New ${r.label.toLowerCase()}</label>
          <input id="acct-${r.key}" class="input" name="value" type="${r.type}" autocomplete="${r.auto}" spellcheck="false" autocapitalize="off" value="${esc(r.value || '')}">
          <span class="hint">${esc(r.hint)}</span></div>
        ${r.key === 'email' && !a.hasPassword ? '<div class="acct-note acct-note--warn">Set a password below first. It confirms the change is yours.</div>' : ''}
        <div data-confirm></div>
        <div class="acct-msg" role="alert"></div>
        <div class="acct-edit__foot"><button type="button" class="btn" data-cancel>Cancel</button><button class="btn btn-primary">Save ${r.label.toLowerCase()}</button></div>`;
      if (askPassword) {
        const c = secretField(`acct-cur-${r.key}`, 'Confirm with your current password', 'current', 'current-password',
          '<span class="hint">Changes to how you sign in need your password.</span>');
        form.querySelector('[data-confirm]').append(c);
      }
      form.querySelector('[data-cancel]').onclick = () => { row.classList.remove('is-open'); form.hidden = true; form.innerHTML = ''; row.querySelector('.acct-row__edit').hidden = false; };
      const input = form.querySelector('[name=value]');
      input.focus(); input.select();
      form.onsubmit = async e => {
        e.preventDefault();
        const msg = form.querySelector('.acct-msg');
        const v = input.value.trim();
        const problem = r.key === 'username' && v && !/^[a-z0-9._-]{3,60}$/i.test(v) ? r.hint
          : r.key === 'email' && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v) ? 'Enter a valid email address.'
          : r.key === 'name' && v.length > 80 ? 'Use a name of at most 80 characters.'
          : askPassword && !form.current.value ? 'Enter your current password.' : '';
        if (problem) { msg.textContent = problem; return; }
        if (v === (r.value || '')) { form.querySelector('[data-cancel]').click(); return; }
        const btn = form.querySelector('.btn-primary');
        btn.disabled = true; btn.textContent = 'Saving…'; msg.textContent = '';
        try {
          const out = await api('account/profile', { method: 'POST', json: { [r.key]: v, current: askPassword ? form.current.value : '' } });
          if (me) { me.user = out.email; me.name = out.name; me.username = out.username; }
          try { updateSidebar({ name: out.name, email: out.email }); } catch (e) { /* saved already: the sidebar catches up on reload */ }
          toast(r.key === 'email' ? `You now sign in with ${out.email}` : `${r.label} saved`, 'ok');
          done();
        } catch (err) {
          msg.textContent = err.message;
          btn.disabled = false; btn.textContent = `Save ${r.label.toLowerCase()}`;
          if (form.current) { form.current.value = ''; form.current.focus(); }
        }
      };
    };
    row.querySelector('.acct-row__edit').onclick = open;
    box.append(row);
  }
}

// ---- password
function passwordCard(card, a, done) {
  const has = a.hasPassword;
  card.innerHTML = `<div class="card__head">${ic('key', 'acct-ic--tile')}<div><h2>${has ? 'Change password' : 'Set a password'}</h2>
      <p class="hint">${has ? 'Pick one you use nowhere else.' : `You sign in with Google. A password lets you sign in without it${a.passwordLogin ? '' : ' once password sign-in is switched on'}.`}</p></div></div>
    <form class="card__body acct-pw" novalidate>
      <div data-current></div>
      <div data-new></div>
      <div class="acct-suggest">
        <button type="button" class="btn btn-sm" data-suggest>${ic('spark')} Suggest a strong password</button>
        <div class="acct-suggest__out" hidden><code></code><button type="button" class="btn btn-sm btn-ghost" data-copy>${ic('copy')} Copy</button></div>
      </div>
      <div class="acct-meter" aria-hidden="true"><span></span><span></span><span></span><span></span></div>
      <div class="acct-meter__label" aria-live="polite"><strong data-label>Start typing</strong><span data-why></span></div>
      <ul class="acct-rules">${RULES.map(([k, label, must]) => `<li data-rule="${k}">${ic('check')}<span>${label}${must ? '' : ' <em>recommended</em>'}</span></li>`).join('')}</ul>
      <div data-confirm></div>
      <label class="check acct-weak" hidden><input type="checkbox" name="weak"> Use this weak password anyway</label>
      <label class="check acct-others"><input type="checkbox" name="others" checked> Sign out of every other browser${a.sessions.filter(s => !s.current).length ? ` (${a.sessions.filter(s => !s.current).length} now)` : ''}</label>
      <div class="acct-msg" role="alert"></div>
      <div class="acct-pw__foot"><span class="hint">${ic('lock')} Sent over the connection only once, then hashed.</span><button class="btn btn-primary" disabled>${has ? 'Change password' : 'Set password'}</button></div>
    </form>`;
  const form = card.querySelector('form');
  if (has) form.querySelector('[data-current]').append(secretField('acct-pw-cur', 'Current password', 'current', 'current-password'));
  form.querySelector('[data-new]').append(secretField('acct-pw-new', 'New password', 'password', 'new-password'));
  form.querySelector('[data-confirm]').append(secretField('acct-pw-again', 'Type the new password again', 'again', 'new-password', '<span class="hint acct-match" aria-live="polite"></span>'));
  const meter = form.querySelector('.acct-meter'), label = form.querySelector('[data-label]'), why = form.querySelector('[data-why]');
  const weak = form.querySelector('.acct-weak'), submit = form.querySelector('.acct-pw__foot .btn-primary'), match = form.querySelector('.acct-match');
  const out = form.querySelector('.acct-suggest__out');

  const rate = () => {
    const pw = form.password.value;
    const ws = words(a);
    const s = passwordStrength(pw, ws);
    const rules = ruleState(pw, ws);
    meter.dataset.score = pw ? s.score : 0;
    label.textContent = pw ? s.label : 'Start typing';
    const missing = RULES.filter(([k]) => !rules[k]).map(([, l]) => l.toLowerCase());
    why.textContent = !pw ? '' : s.score >= 4 ? 'Hard to guess. Nice.' : missing.length ? `Add: ${missing.slice(0, 2).join(', ')}` : 'Make it longer to make it stronger.';
    form.querySelectorAll('[data-rule]').forEach(li => li.classList.toggle('is-met', !!pw && rules[li.dataset.rule]));
    weak.hidden = !pw || s.score >= 3 || !rules.len || !rules.own;
    if (weak.hidden) form.weak.checked = false;
    const again = form.again.value;
    match.textContent = !again ? '' : again === pw ? '✓ The passwords match' : 'The passwords do not match yet';
    match.classList.toggle('is-ok', !!again && again === pw);
    const ready = rules.len && rules.own && again === pw && (s.score >= 3 || form.weak.checked) && (!has || form.current.value);
    submit.disabled = !ready;
  };
  form.addEventListener('input', rate);
  form.addEventListener('change', rate);

  form.querySelector('[data-suggest]').onclick = () => {
    const pw = suggestPassword();
    form.password.value = pw; form.again.value = pw;
    out.hidden = false; out.querySelector('code').textContent = pw;
    rate();
  };
  form.querySelector('[data-copy]').onclick = () => copyText(out.querySelector('code').textContent).then(() => toast('Copied. Save it in your password manager.', 'ok'), fail);

  form.onsubmit = async e => {
    e.preventDefault();
    if (submit.disabled) return;
    const msg = form.querySelector('.acct-msg');
    submit.disabled = true; submit.textContent = 'Saving…'; msg.textContent = '';
    try {
      const res = await api('password', { method: 'POST', json: { current: has ? form.current.value : '', password: form.password.value, signOutOthers: form.others.checked } });
      toast(res.signedOut ? `Password saved. ${res.signedOut} other sign-in${res.signedOut > 1 ? 's were' : ' was'} signed out.` : 'Password saved', 'ok');
      done();
    } catch (err) {
      msg.textContent = err.message;
      submit.textContent = has ? 'Change password' : 'Set password';
      rate();
    }
  };
  rate();
}

// ---- where you are signed in
function sessionsCard(card, a, done) {
  const others = a.sessions.filter(s => !s.current);
  const sorted = [...a.sessions].sort((x, y) => (y.current - x.current) || String(y.started).localeCompare(String(x.started)));
  card.innerHTML = `<div class="card__head">${ic('laptop', 'acct-ic--tile')}<div><h2>Where you're signed in</h2><p class="hint">${a.sessions.length} browser${a.sessions.length === 1 ? '' : 's'}. A sign-in lasts 12 hours.</p></div></div>
    <ul class="acct-sessions">${sorted.map(s => {
      const d = device(s.agent);
      return `<li class="${s.current ? 'is-current' : ''}"><span class="acct-sessions__icon">${ic(d.mobile ? 'phone' : 'laptop')}</span>
        <span class="acct-sessions__text"><strong>${esc(d.label)}${s.current ? ' <span class="acct-this">This browser</span>' : ''}</strong>
        <small>${esc(s.ip || 'Unknown address')}${s.started ? ' · signed in ' + esc(ago(s.started)) : ''}</small></span>
        ${s.current ? '' : `<button type="button" class="btn btn-sm btn-ghost" data-end="${esc(s.id)}" aria-label="Sign out ${esc(d.label)}">${ic('out')} Sign out</button>`}</li>`;
    }).join('')}</ul>
    ${others.length ? `<div class="card__foot"><button type="button" class="btn btn-danger btn-sm" data-all>${ic('out')} Sign out everywhere else</button></div>` : ''}`;
  card.querySelectorAll('[data-end]').forEach(b => b.onclick = async () => {
    b.disabled = true;
    try { await api('account/sessions/end', { method: 'POST', json: { id: b.dataset.end } }); toast('Signed out', 'ok'); done(); } catch (err) { fail(err); b.disabled = false; }
  });
  const all = card.querySelector('[data-all]');
  if (all) all.onclick = async () => {
    all.disabled = true;
    try { const r = await api('account/sessions/end', { method: 'POST', json: { others: true } }); toast(`${r.ended} other sign-in${r.ended === 1 ? '' : 's'} signed out`, 'ok'); done(); }
    catch (err) { fail(err); all.disabled = false; }
  };
}
