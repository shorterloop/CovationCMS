// GitHub (features/github_push.py): keep a copy of the published site in a GitHub repository, pushed after every publish
// of an environment (switchable) and on "Push now". /admin/github
import { api, esc, h, toast, fail, confirmBox, ago, when } from '../common.js';

const ICON = '<path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>';
const PERMS = `<ul class="ghp-perms">
  <li><strong>Resource owner</strong>: the user or organisation below.</li>
  <li><strong>Repository access</strong>: only the repository for the site (or all repositories, if the CMS should create it).</li>
  <li><strong>Contents</strong>: Read and write.</li>
  <li><strong>Administration</strong>: Read and write, only if the CMS should create the repository. Otherwise leave it off.</li>
</ul>`;
const short = sha => String(sha || '').slice(0, 7);

async function view(main, ctx) {
  ctx.header(main, 'GitHub', 'Keep a copy of the published site in a GitHub repository: pushed after every publish, or when you choose. Works whatever hosts the site.');
  const root = h('<div class="ghp" aria-live="polite"><section class="card"><p class="hint">Loading…</p></section></div>');
  main.append(root);
  let st;
  const load = async () => { st = await api('githubpush'); draw(); };
  const save = async (path, json, ok) => {
    try { st = await api(path, { method: 'POST', json }); draw(); if (ok) toast(ok, 'ok'); return true; } catch (e) { fail(e); return false; }
  };

  function connectCard() {
    const c = h(`<section class="card ghp-card" aria-labelledby="ghp-conn-h">
      <div class="ghp-card__head"><h2 class="ghp-title" id="ghp-conn-h">Connection</h2>
        ${st.connected ? `<span class="badge badge-ok">Connected</span>` : '<span class="badge">Not connected</span>'}</div>
      ${st.connected ? `<p class="ghp-line">${st.source === 'hosting' ? 'Uses the GitHub Pages connection from Hosting: token' : 'Token'} ending <code>${esc(st.tokenLast4 || '••••')}</code> for <strong>${esc(st.owner)}</strong>.</p>` : ''}
      <form class="ghp-form" novalidate>
        <div class="fields-2">
          <div class="field"><label for="ghp-token">${st.source === 'hosting' ? 'A separate token for pushes (optional)' : st.connected ? 'New access token (to replace it)' : 'Fine-grained personal access token'}</label>
            <input class="input" id="ghp-token" name="token" type="password" autocomplete="off" spellcheck="false" placeholder="github_pat_…" ${st.connected ? '' : 'required'}></div>
          <div class="field"><label for="ghp-owner">User or organisation</label>
            <input class="input" id="ghp-owner" name="owner" autocomplete="off" spellcheck="false" placeholder="your-name" value="${esc(st.owner)}" required></div>
        </div>
        <details class="ghp-help"><summary>How to make the token</summary>
          <p class="hint">On GitHub, open Settings › Developer settings › Personal access tokens › Fine-grained tokens › Generate new token, and give it:</p>${PERMS}
          <p class="hint">It is saved encrypted. Only its last 4 characters are ever shown here.</p></details>
        <div class="ghp-actions"><button class="btn btn-primary" type="submit">${st.connected ? 'Save' : 'Connect'}</button>
          ${st.source === 'own' ? '<button class="btn btn-danger" type="button" data-disconnect>Disconnect</button>' : ''}</div>
      </form></section>`);
    const form = c.querySelector('form');
    form.onsubmit = async e => {
      e.preventDefault();
      const token = form.token.value.trim(), owner = form.owner.value.trim();
      if (!owner) { form.owner.focus(); return toast('Enter the user or organisation.', 'error'); }
      if (!token && !st.connected) { form.token.focus(); return toast('Paste the access token.', 'error'); }
      const btn = form.querySelector('[type=submit]'); btn.disabled = true; btn.textContent = 'Checking…';
      const ok = await save('githubpush/connect', { token, owner }, 'Connected to GitHub.');
      if (!ok) { btn.disabled = false; btn.textContent = st.connected ? 'Save' : 'Connect'; }
    };
    const dis = c.querySelector('[data-disconnect]');
    if (dis) dis.onclick = async () => {
      if (await confirmBox('Disconnect GitHub?', 'The saved token is deleted. Nothing is pushed until you connect again. The repository stays as it is.', { ok: 'Disconnect', danger: true }))
        save('githubpush/disconnect', {}, 'Disconnected.');
    };
    return c;
  }

  function repoCard() {
    const c = h(`<section class="card ghp-card" aria-labelledby="ghp-repo-h">
      <div class="ghp-card__head"><h2 class="ghp-title" id="ghp-repo-h">Repository</h2>
        ${st.repo ? `<span class="badge ${st.private ? '' : 'badge-warn'}">${st.private ? 'Private' : 'Public'}</span>` : ''}</div>
      ${st.repo ? `<p class="ghp-line"><a class="link" href="${esc(st.repoUrl)}" target="_blank" rel="noopener">${esc(st.owner)}/${esc(st.repo)}</a></p>` : '<p class="hint">Choose where the site is pushed.</p>'}
      <div class="ghp-repo">
        <div class="field"><label for="ghp-pick">Use a repository</label>
          <select class="input" id="ghp-pick"><option value="">Loading the list…</option></select></div>
        <div class="ghp-or" aria-hidden="true">or</div>
        <form class="ghp-new field" novalidate><label for="ghp-new">Create a new one</label>
          <div class="ghp-inline"><input class="input" id="ghp-new" name="repo" autocomplete="off" spellcheck="false" placeholder="my-site-backup">
            <button class="btn" type="submit">Create</button></div>
          <label class="check ghp-private"><input type="checkbox" name="private" checked> Private (recommended: only people you add can see it)</label>
        </form>
      </div></section>`);
    const pick = c.querySelector('#ghp-pick');
    api('githubpush/repos').then(r => {
      pick.innerHTML = `<option value="">${r.repos.length ? 'Choose a repository' : 'No repositories found'}</option>` +
        r.repos.map(x => `<option value="${esc(x.name)}"${x.name === st.repo ? ' selected' : ''}>${esc(x.name)}${x.private ? ' (private)' : ''}</option>`).join('');
    }, e => { pick.innerHTML = '<option value="">Could not load the list</option>'; fail(e); });
    pick.onchange = () => { if (pick.value && pick.value !== st.repo) save('githubpush/repo', { repo: pick.value }, `Pushing to ${st.owner}/${pick.value}.`); };
    const form = c.querySelector('.ghp-new');
    form.onsubmit = async e => {
      e.preventDefault();
      const name = form.repo.value.trim();
      if (!/^[A-Za-z0-9._-]{1,100}$/.test(name)) { form.repo.focus(); return toast('Use letters, numbers, dots, dashes and underscores.', 'error'); }
      const btn = form.querySelector('button'); btn.disabled = true;
      await save('githubpush/repo', { repo: name, create: true, private: form.private.checked }, `Created ${st.owner}/${name}.`);
      btn.disabled = false;
    };
    return c;
  }

  function lastLine(r) {
    if (!r) return '<span class="ghp-muted">Not pushed yet</span>';
    if (!r.ok) return `<span class="error-text">Failed ${esc(ago(r.time))}: ${esc(r.error)}</span>`;
    return `Pushed ${esc(ago(r.time))}${r.url ? ` · <a class="link" href="${esc(r.url)}" target="_blank" rel="noopener">${esc(short(r.commit))}</a>` : ''}${r.changed ? '' : ' · nothing had changed'}`;
  }

  function envCard() {
    const c = h(`<section class="card ghp-card" aria-labelledby="ghp-env-h">
      <div class="ghp-card__head"><h2 class="ghp-title" id="ghp-env-h">Environments</h2></div>
      <p class="hint">Each environment is pushed to its own branch of ${st.repo ? `<strong>${esc(st.owner)}/${esc(st.repo)}</strong>` : 'the repository'}.</p>
      <ul class="ghp-envs">${st.envs.map(e => `<li class="ghp-env" data-env="${esc(e.id)}">
        <div class="ghp-env__name"><strong>${esc(e.name)}</strong>${e.auth ? ' <span class="badge">Needs sign-in</span>' : ''}
          <div class="ghp-env__last">${lastLine(e.last)}</div></div>
        <div class="field ghp-env__branch"><label for="ghp-br-${esc(e.id)}">Branch</label>
          <input class="input" id="ghp-br-${esc(e.id)}" value="${esc(e.branch)}" placeholder="${esc(e.defaultBranch)}" spellcheck="false" autocomplete="off"></div>
        <label class="check ghp-env__auto"><input type="checkbox" data-auto${e.auto ? ' checked' : ''}> Push after every publish</label>
        ${e.auth && st.repo && !st.private ? `<label class="check ghp-env__public"><input type="checkbox" data-public${e.allowPublic ? ' checked' : ''}> Allow pushing to this public repository (anyone can then see ${esc(e.name)})</label>` : ''}
        <button class="btn btn-sm ghp-env__push" type="button" data-push${st.repo && e.published ? '' : ' disabled'}>Push now</button>
      </li>`).join('')}</ul></section>`);
    const ready = st.connected && st.repo;
    c.querySelectorAll('.ghp-env').forEach(row => {
      const id = row.dataset.env;
      const set = patch => save('githubpush/settings', { envs: { [id]: patch } }, 'Saved.');
      const br = row.querySelector('input.input');
      br.onchange = () => set({ branch: br.value.trim() });
      row.querySelector('[data-auto]').onchange = e => set({ auto: e.target.checked });
      const pub = row.querySelector('[data-public]');
      if (pub) pub.onchange = e => set({ allowPublic: e.target.checked });
      const push = row.querySelector('[data-push]');
      if (!ready) push.disabled = true;
      push.onclick = async () => {
        push.disabled = true; push.textContent = 'Pushing…';
        try {
          const { job } = await api('githubpush/push', { method: 'POST', json: { env: id } });
          let j;
          for (;;) {
            await new Promise(r => setTimeout(r, 900));
            j = await api('jobs?id=' + encodeURIComponent(job));
            if (j.state !== 'running') break;
            push.textContent = j.message && j.message !== 'Starting…' ? j.message.slice(0, 28) : 'Pushing…';
          }
          if (j.state === 'done') toast(j.result && j.result.changed ? `Pushed: ${short(j.result.commit)}` : 'Up to date: nothing had changed.', 'ok');
          else toast(j.error || 'The push failed.', 'error');
        } catch (e) { fail(e); }
        await load();
      };
    });
    return c;
  }

  function historyCard() {
    const rows = st.history || [];
    return h(`<section class="card ghp-card" aria-labelledby="ghp-hist-h">
      <div class="ghp-card__head"><h2 class="ghp-title" id="ghp-hist-h">Pushes</h2></div>
      ${rows.length ? `<ul class="ghp-hist">${rows.map(r => `<li class="ghp-hist__row${r.ok ? '' : ' ghp-hist__row--bad'}">
        <span class="ghp-hist__dot" aria-hidden="true"></span>
        <div class="ghp-hist__what"><strong>${esc(r.envName)}</strong> → <code>${esc(r.branch)}</code>
          ${r.ok ? (r.url ? ` · <a class="link" href="${esc(r.url)}" target="_blank" rel="noopener">${esc(short(r.commit))}</a>` : '') + (r.changed ? ` · ${r.uploaded} new or changed, ${r.deleted} removed` : ' · nothing had changed')
            : `<div class="error-text">${esc(r.error)}</div>`}</div>
        <div class="ghp-hist__when"><span title="${esc(when(r.time))}">${esc(ago(r.time))}</span><br><span class="ghp-muted">${r.trigger === 'auto' ? 'After publishing' : 'Push now'}${r.by ? ' · ' + esc(r.by) : ''}</span></div>
      </li>`).join('')}</ul>` : '<p class="hint">No pushes yet.</p>'}</section>`);
  }

  function draw() {
    root.innerHTML = '';
    root.append(connectCard());
    if (st.connected) root.append(repoCard());
    if (st.connected) root.append(envCard());
    root.append(historyCard());
  }

  try { await load(); } catch (e) {
    root.innerHTML = '';
    root.append(h(`<section class="card" role="alert"><strong>GitHub did not load</strong><p class="hint">${esc(e.message)}</p></section>`));
  }
}

export default [{ id: 'github', label: 'GitHub', group: 'Manage', order: 25, perm: 'githubpush.manage', icon: ICON, view }];
