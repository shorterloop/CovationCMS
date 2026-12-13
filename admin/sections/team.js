// People: who can sign in, invitations by email, what each role can do, and who changed what.
// Replaces the built-in People screen (same id), and keeps everything it did.
import { api, esc, h, toast, fail, modal, confirmBox, formBox, copyText, ago, when } from '../common.js';

const TABS = [['people', 'People'], ['invites', 'Invitations'], ['roles', 'Roles'], ['activity', 'Activity']];

async function view(main, ctx) {
  const { me, header, route } = ctx;
  header(main, 'People', 'Who can sign in to the admin, and what their role lets them do.',
    '<button class="btn" data-add>Add with a password</button> <button class="btn btn-primary" data-invite>Invite by email</button>');
  const [data, team] = await Promise.all([api('users'), api('team')]).catch(err => { fail(err); return []; });
  if (!data) return;
  const open = team.invites.filter(i => i.status === 'pending').length;
  const tabs = h(`<div class="tabs team-tabs" role="tablist">${TABS.map(([id, label]) =>
    `<button class="tab" role="tab" data-tab="${id}">${label}${id === 'invites' && open ? ` <span class="badge badge-brand">${open}</span>` : ''}</button>`).join('')}</div>`);
  const body = h('<div></div>');
  main.append(tabs, body);
  const roleOptions = data.roles.filter(r => r.id !== 'owner' || me.role === 'owner');

  const show = tab => {
    tabs.querySelectorAll('.tab').forEach(t => t.classList.toggle('on', t.dataset.tab === tab));
    body.innerHTML = '';
    ({ people, invites, roles, activity })[tab]();
    history.replaceState(null, '', '/admin/users' + (tab === 'people' ? '' : '/' + tab));
  };
  tabs.onclick = e => { const t = e.target.closest('[data-tab]'); if (t) show(t.dataset.tab); };

  // The role picker shows each role's name; what the chosen role may do is the line under it.
  const roleText = id => (roleOptions.find(r => r.id === id) || {}).description || '';
  const roleField = () => ({ name: 'role', label: 'Role', type: 'select', value: 'editor', options: roleOptions.map(r => [r.id, r.name]), hint: esc(roleText('editor')) });
  const roleHint = (e, form) => {
    if (e.target.name !== 'role') return;
    const hint = form.elements.role.closest('.field').querySelector('.hint');
    if (hint) hint.textContent = roleText(e.target.value);
  };

  main.querySelector('[data-add]').onclick = async () => {
    const v = await formBox('Add a person', [
      { name: 'login', label: 'Email or user name', placeholder: 'name@company.com' },
      { name: 'name', label: 'Name (optional)' },
      roleField(),
      { name: 'password', label: 'Password (optional)', type: 'password', hint: data.google ? 'Leave empty for people who sign in with Google.' : 'At least 10 characters.' },
    ], { ok: 'Add', onInput: roleHint, onSave: v => api('users', { method: 'POST', json: v }) });
    if (!v) return;
    toast('Added', 'ok'); route();
  };

  main.querySelector('[data-invite]').onclick = () => invite();

  async function invite() {
    const v = await formBox('Invite by email', [
      { name: 'email', label: 'Email address', type: 'email', placeholder: 'name@company.com' },
      roleField(),
      { name: 'message', label: 'Message (optional)', type: 'textarea', placeholder: 'A note that goes with the invitation' },
    ], { ok: team.email.configured ? 'Send invitation' : 'Make invitation link',
      intro: team.email.configured ? `The invitation is emailed from ${esc(team.email.from)}. The link works once, for 7 days.`
        : 'Email is not set up, so you get a link to send yourself. It works once, for 7 days.', onInput: roleHint,
      onSave: v => api('team/invite', { method: 'POST', json: v }) });
    if (!v) return;
    showLink(v, 'Invitation ready');
  }

  function showLink(r, title) {
    const inv = r.invite;
    const note = inv.emailed ? `<p>Emailed to <strong>${esc(inv.email)}</strong>. You can also send this link yourself:</p>`
      : inv.emailError ? `<p class="error">The email did not go out: ${esc(inv.emailError)}</p><p>Send this link to <strong>${esc(inv.email)}</strong> yourself:</p>`
        : `<p>Send this link to <strong>${esc(inv.email)}</strong>, for example in a private message:</p>`;
    const box = h(`<div>${note}<div class="team-link"><input class="input" readonly aria-label="Invitation link"><button class="btn btn-primary" type="button">Copy</button></div>
      <p class="hint" style="margin-top:8px">Anyone with this link can join as ${esc(nameOf(inv.role))} until ${esc(when(inv.expires))}, once. Making a new link stops this one.</p></div>`);
    box.querySelector('input').value = r.link;
    const input = box.querySelector('input');
    box.querySelector('button').onclick = () => copyText(r.link).then(() => toast('Link copied', 'ok'), () => {
      input.focus(); input.select();                 // the browser said no: select it, and try the old way
      try { if (document.execCommand('copy')) return toast('Link copied', 'ok'); } catch (e) { /* not allowed either */ }
      toast('Press ⌘C (Ctrl+C) to copy the selected link');
    });
    const m = modal({ title, body: box, actions: [{ label: 'Done', kind: 'primary' }] });
    m.onClose = () => route();
  }

  const nameOf = id => (team.roles.find(r => r.id === id) || { name: id }).name;

  // ---- people: as the built-in screen
  function people() {
    const card = h(`<section class="card"><table class="table"><thead><tr><th>Person</th><th>Role</th><th>Signs in with</th><th>Last sign-in</th><th></th></tr></thead><tbody></tbody></table></section>`);
    for (const u of data.users) {
      const tr = h(`<tr><td><div class="row"><span class="avatar">${esc((u.name || u.login)[0].toUpperCase())}</span><div><div class="title">${esc(u.name || u.login)}${u.you ? ' <span class="badge">You</span>' : ''}</div>${u.name ? `<div class="hint">${esc(u.login)}</div>` : ''}</div></div></td>
        <td><select class="input" style="width:auto" aria-label="Role of ${esc(u.login)}" ${u.you || (u.role === 'owner' && me.role !== 'owner') ? 'disabled' : ''}>${data.roles.filter(r => r.id !== 'owner' || me.role === 'owner' || u.role === 'owner').map(r => `<option value="${esc(r.id)}">${esc(r.name)}</option>`).join('')}</select></td>
        <td>${[u.login.includes('@') && data.google ? 'Google' : '', u.password ? 'Password' : ''].filter(Boolean).join(', ') || '<span class="hint">Nothing yet</span>'}</td>
        <td class="hint">${u.lastLogin ? ago(u.lastLogin) : 'Never'}</td>
        <td class="actions">${u.you ? '' : '<button class="btn btn-sm" data-pw>Set password</button> <button class="btn btn-sm btn-danger" data-rm>Remove</button>'}</td></tr>`);
      const sel = tr.querySelector('select');
      sel.value = u.role;
      sel.title = (data.roles.find(r => r.id === u.role) || {}).description || '';
      sel.onchange = async () => {
        try { await api('users', { method: 'POST', json: { login: u.login, role: sel.value } }); u.role = sel.value; toast('Role changed', 'ok'); }
        catch (err) { sel.value = u.role; fail(err); }
      };
      const rm = tr.querySelector('[data-rm]');
      if (rm) rm.onclick = async () => {
        if (!await confirmBox('Remove this person?', `${esc(u.login)} is signed out and can no longer sign in${data.google && u.login.includes('@') && data.allowedDomains.some(d => u.login.endsWith('@' + d.replace(/^@/, ''))) ? ', except through the allowed Google domain' : ''}.`, { ok: 'Remove', danger: true })) return;
        try { await api('users/delete', { method: 'POST', json: { login: u.login } }); toast('Removed', 'ok'); route(); } catch (err) { fail(err); }
      };
      const pw = tr.querySelector('[data-pw]');
      if (pw) pw.onclick = async () => {
        const v = await formBox(`Set a password for ${u.login}`, [{ name: 'password', label: 'New password', type: 'password', hint: 'At least 10 characters. Tell them in person or in a private message.' }], { ok: 'Set password', onSave: v => api('users', { method: 'POST', json: { login: u.login, role: u.role, password: v.password } }) });
        if (!v) return;
        toast('Password set', 'ok'); route();
      };
      card.querySelector('tbody').append(tr);
    }
    body.append(card);
    body.append(h(`<section class="card"><div class="card__head"><h2>Google sign-in</h2>${data.google ? '<span class="badge badge-ok row-end">On</span>' : '<span class="badge row-end">Not set up</span>'}</div>
      <div class="card__body">${data.google
        ? `<p>Anyone with a Google account at ${data.allowedDomains.length ? data.allowedDomains.map(d => `<strong>@${esc(d.replace(/^@/, ''))}</strong>`).join(', ') : '<em>no domain</em>'}
            ${data.allowedEmails.length ? ` or one of ${data.allowedEmails.map(esc).join(', ')}` : ''} can sign in. They start as <strong>${esc(data.newUserRole)}s</strong>.
            People listed above, and people who accept an invitation, can sign in with Google too.</p>`
        : '<p>People sign in with a password. To let them use their Google accounts, set up Google in <a href="/admin/settings/sign-in">Settings › Sign-in</a>.</p>'}
        <p class="hint" style="margin-top:8px">Who may sign in with Google (domains and single addresses) is set in <a href="/admin/settings/sign-in">Settings › Sign-in</a>.</p></div></section>`));
  }

  // ---- invitations
  function invites() {
    const list = team.invites;
    const card = h(`<section class="card"><div class="card__head"><h2>Open invitations</h2>
      <span class="hint row-end">${team.email.configured ? `Emailed from ${esc(team.email.from)}` : 'Email is not set up: invitations give you a link to send'}</span></div></section>`);
    if (!list.length) card.append(h('<div class="empty"><strong>No open invitations</strong>Invite someone by email: they choose a password or sign in with Google.</div>'));
    else {
      const table = h('<table class="table"><thead><tr><th>Email</th><th>Role</th><th>Invited</th><th>Status</th><th></th></tr></thead><tbody></tbody></table>');
      for (const inv of list) {
        const tr = h(`<tr><td><div class="title">${esc(inv.email)}</div>${inv.message ? `<div class="hint">${esc(inv.message.slice(0, 80))}</div>` : ''}</td>
          <td>${esc(nameOf(inv.role))}</td><td class="hint">${ago(inv.created)} by ${esc(inv.by)}</td>
          <td>${inv.status === 'expired' ? '<span class="badge badge-warn">Expired</span>' : `<span class="badge badge-brand">Waiting</span> <span class="hint">until ${esc(when(inv.expires))}</span>`}
            ${inv.emailError ? `<div class="hint" title="${esc(inv.emailError)}">Email failed</div>` : ''}</td>
          <td class="actions"><button class="btn btn-sm" data-link>Copy new link</button> <button class="btn btn-sm" data-resend>${team.email.configured ? 'Resend' : 'Renew'}</button> <button class="btn btn-sm btn-danger" data-revoke>Revoke</button></td></tr>`);
        tr.querySelector('[data-link]').onclick = async () => { try { showLink(await api('team/invite/link', { method: 'POST', json: { id: inv.id } }), 'New invitation link'); } catch (err) { fail(err); } };
        tr.querySelector('[data-resend]').onclick = async () => {
          try {
            const r = await api('team/invite/resend', { method: 'POST', json: { id: inv.id } });
            if (r.invite.emailed) { toast(`Sent again to ${inv.email}. It works for 7 more days.`, 'ok'); route(); } else showLink(r, 'Invitation renewed');
          } catch (err) { fail(err); }
        };
        tr.querySelector('[data-revoke]').onclick = async () => {
          if (!await confirmBox('Revoke this invitation?', `The link sent to ${esc(inv.email)} stops working.`, { ok: 'Revoke', danger: true })) return;
          try { await api('team/invite/revoke', { method: 'POST', json: { id: inv.id } }); toast('Revoked', 'ok'); route(); } catch (err) { fail(err); }
        };
        table.querySelector('tbody').append(tr);
      }
      card.append(table);
    }
    body.append(card);
  }

  // ---- roles: who can do what
  function roles() {
    const cards = h(`<section class="card"><div class="card__head"><h2>Roles</h2></div><div class="team-roles">${team.roles.map(r =>
      `<div class="team-role"><strong>${esc(r.name)}</strong><span class="hint">${esc(r.description)}</span></div>`).join('')}</div></section>`);
    const perms = Object.entries(team.perms);
    const matrix = h(`<section class="card team-matrix"><div class="card__head"><h2>What each role can do</h2></div>
      <table class="table"><thead><tr><th>Permission</th>${team.roles.map(r => `<th>${esc(r.name)}</th>`).join('')}</tr></thead><tbody>
      ${perms.map(([id, label]) => `<tr><td>${esc(label)}<div class="hint"><code>${esc(id)}</code></div></td>${team.roles.map(r => r.perms.includes(id)
        ? '<td><span class="team-yes" aria-label="Yes">✓</span></td>' : '<td><span class="team-no" aria-label="No">–</span></td>').join('')}</tr>`).join('')}
      </tbody></table></section>`);
    body.append(cards, matrix, h('<p class="hint" style="margin-top:8px">Only an owner can make another owner. Nobody can change their own role.</p>'));
  }

  // ---- activity
  function activity() {
    const card = h('<section class="card team-log"></section>');
    if (!team.log.length) card.append(h('<div class="empty"><strong>Nothing yet</strong>Invitations, new people and role changes show here.</div>'));
    else card.append(h(`<table class="table"><thead><tr><th>When</th><th>What happened</th></tr></thead><tbody>${team.log.map(e =>
      `<tr><td class="hint" title="${esc(when(e.time))}">${ago(e.time)}</td><td><strong>${esc(e.who)}</strong> ${esc(e.action)} ${e.target ? `<strong>${esc(e.target)}</strong>` : ''}${e.detail ? ` <span class="hint">· ${esc(e.detail)}</span>` : ''}</td></tr>`).join('')}</tbody></table>`));
    body.append(card);
  }

  const want = (location.pathname.split('/')[3] || new URLSearchParams(location.search).get('tab') || 'people');
  show(TABS.some(([id]) => id === want) ? want : 'people');
}

export default [{ id: 'users', label: 'People', group: 'Admin', order: 10, perm: 'users.manage', view }];
