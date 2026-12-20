// "Where do you want to publish?": asked every time someone publishes, from the Overview or the editor.
import { api, moment, esc, h, toast, fail, modal, pageAddress } from './common.js';
import { clearToPublish } from './guidelines.js';

const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

// me: /api/me (perms, environments). Resolves with the publish result, or null when cancelled.
// page: the editor's page. When other drafts are waiting too, the dialog lists them and offers to publish this page only.
export async function publishDialog(me, { note = '', paths = null, page = '' } = {}) {
  const s = await api('status');
  const envs = s.environments;
  const first = envs.find(e => e.id === s.first) || envs[0];
  const any = (me.perms || []).includes('publish.any');
  const counts = {};
  await Promise.all(envs.map(async e => {
    counts[e.id] = e.id === s.first ? s.changes.length : null;           // others: worked out when picked
  }));
  return new Promise(resolve => {
    let result = null, picked = first.id;
    const body = h(`<form class="pubdlg">
      <p class="hint" style="margin-bottom:12px">Your drafts go to one environment. From there they move on, one step at a time, to the live site.</p>
      <div class="pubdlg__envs" role="radiogroup" aria-label="Environment"></div>
      <div class="field" style="margin:14px 0 0"><label for="pub-note">What changed? <span class="hint">optional, shown in the history</span></label>
        <input id="pub-note" class="input" maxlength="200" placeholder="New pricing section"></div>
      <div class="pubdlg__what" hidden></div>
      <p class="hint pubdlg__count" style="margin-top:10px"></p>
      <div class="pubdlg__prog" hidden aria-live="polite"></div></form>`);
    // From the editor with other changes waiting: everything (the usual way), or only this page.
    const label = p => /\.html?$/i.test(p) ? pageAddress(p) : '/' + p;
    const others = page ? s.changes.filter(c => c.path !== page) : [];
    const pageChanged = page && s.changes.some(c => c.path === page);
    if (others.length && !paths) {
      const what = body.querySelector('.pubdlg__what');
      what.hidden = false;
      const shown = s.changes.slice(0, 8).map(c => esc(label(c.path))).join(', ') + (s.changes.length > 8 ? ` and ${s.changes.length - 8} more` : '');
      what.innerHTML = `<fieldset class="field" style="margin:14px 0 0;border:0;padding:0"><legend class="label">What to publish</legend>
        <label class="check"><input type="radio" name="what" value="all" checked> Every change (${plural(s.changes.length, 'change')}): ${shown}</label>
        ${pageChanged ? `<label class="check"><input type="radio" name="what" value="page"> Only this page (${esc(label(page))}). The other changes stay drafts, and other pages keep their published header and footer.</label>` : `<span class="hint">This page has no change of its own to publish.</span>`}</fieldset>`;
      what.addEventListener('change', () => { paths = what.querySelector('input[name=what]:checked').value === 'page' ? [page] : null; showCount(); });
    }
    body.querySelector('#pub-note').value = note;
    const list = body.querySelector('.pubdlg__envs');
    envs.forEach((e, i) => {
      const isFirst = e.id === first.id, live = e.id === 'production';
      const allowed = isFirst || any;
      const steps = envs.slice(0, i).map(x => x.name);
      const desc = isFirst ? (live ? 'The live site. Everyone sees it.' : `Recommended. Next step: ${esc(envs[i + 1] ? envs[i + 1].name : '')}.`)
        : !allowed ? `Your role publishes to ${esc(first.name)} only.`
          : `Skips ${esc(steps.join(', '))}.${live ? ' Goes live at once.' : ''}`;
      const row = h(`<label class="pubdlg__env${allowed ? '' : ' pubdlg__env--off'}${live ? ' pubdlg__env--live' : ''}">
        <input type="radio" name="env" value="${esc(e.id)}" ${isFirst ? 'checked' : ''} ${allowed ? '' : 'disabled'}>
        <span class="pubdlg__dot" aria-hidden="true"></span>
        <span class="pubdlg__text"><strong>${esc(e.name)}</strong>${e.domain ? ` <span class="hint">${esc(e.domain)}</span>` : ''}<span class="hint">${desc}</span></span>
        <span class="pubdlg__state">${e.published ? (e.last ? `<span class="hint">updated ${esc(timeAgo(e.last.time))}</span>` : '') : '<span class="badge">Empty</span>'}</span></label>`);
      list.append(row);
    });
    const count = body.querySelector('.pubdlg__count');
    const showCount = async () => {
      picked = body.querySelector('input[name=env]:checked').value;
      const n = counts[picked];
      count.textContent = paths ? `Publishes ${plural(paths.length, 'file')} only.` : n == null ? 'Counting the changes…' : n ? `${plural(n, 'change')} will go to ${envName(picked)}.` : `${envName(picked)} already has every change.`;
      btnLabel();
    };
    const envName = id => (envs.find(e => e.id === id) || {}).name || id;
    let btn;
    const btnLabel = () => { if (btn) btn.textContent = `Publish to ${envName(picked)}`; };
    list.addEventListener('change', showCount);
    const m = modal({
      title: 'Where do you want to publish?', body, size: 'wide',
      actions: [{ label: 'Cancel' }, {
        label: 'Publish', kind: 'primary', onClick: async () => {
          const env = picked, live = env === 'production';
          if (!await clearToPublish({ env, ...(paths ? { paths } : {}) })) return false;
          const prog = progress(body, cancelBtn);
          try {
            result = await api('publish', { method: 'POST', json: { note: body.querySelector('#pub-note').value, env, ...(paths ? { paths } : {}) } });
          } catch (err) { prog.stop(); fail(err); return false; }
          btn.hidden = true;
          const ok = await prog.follow(result);
          if (ok) {
            toast(live ? 'Published. The live site is up to date.' : `Published to ${envName(env)}.`, 'ok');
            await new Promise(r => setTimeout(r, 900));
            return true;
          }
          return false;                          // something after the publish failed: the dialog shows what
        },
      }],
    });
    btn = m.el.querySelector('.modal__foot .btn-primary');
    const cancelBtn = m.el.querySelector('.modal__foot .btn:not(.btn-primary)');
    body.addEventListener('submit', e => { e.preventDefault(); btn.click(); });
    m.onClose = () => resolve(result);
    showCount();
    // changes for the other environments, so the count is right whichever is picked
    api('status?target=all').then(all => {
      if (all && all.changesByEnv) Object.assign(counts, all.changesByEnv);
      showCount();
    }).catch(() => {});
  });
}

// ---------------------------------------------------------------- the publish checklist
// GET publish/progress: every step of a publish (build, upload, deploy, search engines) with its state, and a percentage.
// The dialog shows it while it is open; the widget in the corner shows it everywhere else, until it ends.

const STATE_LABEL = { done: 'Done', running: 'In progress', pending: 'Waiting', skipped: 'Skipped', failed: 'Failed' };

export function checklistHtml(p, { compact = false } = {}) {
  const steps = p.steps || [];
  const counted = steps.filter(x => x.state !== 'skipped');
  const doneN = counted.filter(x => x.state === 'done').length;
  const now = steps.find(x => x.state === 'running');
  const groups = [];
  for (const x of steps) {
    let g = groups.find(y => y.name === x.group);
    if (!g) groups.push(g = { name: x.group, steps: [] });
    g.steps.push(x);
  }
  const line = x => `<li class="pcl__step pcl__step--${esc(x.state)}">
      <span class="pcl__icon" role="img" aria-label="${esc(STATE_LABEL[x.state] || x.state)}"></span>
      <span class="pcl__label">${esc(x.label)}${x.note && !(x.group === 'Build' && x.state === 'done') ? `<span class="hint">${esc(x.note)}</span>` : ''}</span>
      <span class="pcl__count hint">${x.state === 'running' && x.total ? `${x.done} / ${x.total}` : ''}</span></li>`;
  const groupHtml = g => {
    const all = g.steps.filter(x => x.state !== 'skipped');
    const finished = all.every(x => x.state === 'done');       // all skipped counts as finished
    const open = !compact || !finished || g.steps.some(x => x.state === 'failed');
    return `<details class="pcl__group" ${open ? 'open' : ''}><summary><span class="pcl__gname">${esc(g.name)}</span>
      <span class="hint">${all.length ? `${all.filter(x => x.state === 'done').length} of ${all.length} done` : 'Skipped'}</span></summary><ul>${g.steps.map(line).join('')}</ul></details>`;
  };
  return `<div class="pcl${p.failed ? ' pcl--failed' : ''}">
    <div class="pcl__top"><strong>${esc(p.title || 'Publishing')}</strong><span class="pcl__pct">${p.percent ?? 0}%</span></div>
    <div class="pcl__bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${p.percent ?? 0}"><span style="width:${p.percent ?? 0}%"></span></div>
    <p class="hint pcl__now">${!steps.length ? 'Starting the publish…' : now ? esc(now.note || now.label) : p.failed ? 'Something did not work: see the step marked Failed.' : p.running ? 'Waiting for the next step…' : 'Everything is done.'}
      ${steps.length ? `· ${doneN} of ${counted.length} steps done` : ''}${p.seconds >= 1 ? ` · build ${Math.round(p.seconds)} s` : ''}</p>
    ${groups.map(groupHtml).join('')}</div>`;
}

function progress(form, cancelBtn) {
  const box = form.querySelector('.pubdlg__prog');
  form.querySelectorAll('input').forEach(i => { i.disabled = true; });
  form.querySelector('.pubdlg__count').hidden = true;
  if (cancelBtn) { cancelBtn.textContent = 'Close'; cancelBtn.title = 'Publishing goes on in the background: the box in the corner shows how far it is'; }
  box.hidden = false;
  box.innerHTML = checklistHtml({ title: 'Publishing', percent: 0, running: true, steps: [] });
  let stopped = false;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const draw = p => { if (p && p.active) box.innerHTML = checklistHtml(p); };
  (async () => {                                // while the publish request runs
    while (!stopped && box.isConnected) {
      draw(await api('publish/progress').catch(() => null));
      await sleep(600);
    }
  })();
  return {
    stop() { stopped = true; box.hidden = true; form.querySelectorAll('input').forEach(i => { i.disabled = false; }); form.querySelector('.pubdlg__count').hidden = false; if (cancelBtn) cancelBtn.textContent = 'Cancel'; },
    async follow(entry) {                       // until every step ends; true when none failed
      stopped = true;
      for (let i = 0; i < 1800 && box.isConnected; i++) {
        const p = await api('publish/progress?entry=' + encodeURIComponent(entry.id)).catch(() => null);
        draw(p);
        if (p && p.active && !p.running) return !p.failed;
        await sleep(1000);
      }
      return true;
    },
  };
}

// The widget: bottom right on every admin screen while a publish (anyone's, or a scheduled one) is running, and for a
// few minutes after it ends. Closing it hides that publish's checklist.
let widget = null;

export function publishWidget() {
  if (widget) return;
  widget = { el: null, closed: sessionStorage.getItem('cms-pubw-closed') || '', min: sessionStorage.getItem('cms-pubw-min') === '1' };
  let timer = 0, soon = 0;
  const tick = async () => {
    clearTimeout(timer);
    let p = null;
    if (!document.hidden) p = await api('publish/progress').catch(() => null);
    const key = p && String(p.run || p.entry || '');
    const recent = p && p.active && (p.running || p.age < 180);       // age: counted by the server, so clocks and time zones do not matter
    if (recent && key !== widget.closed && !document.querySelector('.pubdlg')) draw(p, key); else hide();
    clearTimeout(timer);
    timer = setTimeout(tick, p && p.running ? 1200 : Date.now() < soon ? 400 : 5000);
  };
  widget.poke = () => { soon = Date.now() + 8000; tick(); };
  document.addEventListener('visibilitychange', () => { if (!document.hidden) tick(); });
  const hide = () => { if (widget.el) { widget.el.remove(); widget.el = null; } };
  const draw = (p, key) => {
    if (!widget.el) {
      widget.el = h('<aside class="pubw" aria-live="polite" aria-label="Publishing progress"><div class="pubw__head"><button class="btn btn-ghost btn-xs pubw__min" type="button"></button><button class="btn btn-ghost btn-xs" type="button" aria-label="Close" data-x>✕</button></div><div class="pubw__body"></div></aside>');
      document.body.append(widget.el);
    }
    const el = widget.el;
    el.classList.toggle('pubw--min', widget.min);
    el.querySelector('.pubw__min').textContent = widget.min ? `${p.title} · ${p.percent}%` : 'Hide steps';
    el.querySelector('.pubw__min').onclick = () => { widget.min = !widget.min; sessionStorage.setItem('cms-pubw-min', widget.min ? '1' : ''); draw(p, key); };
    el.querySelector('[data-x]').onclick = () => { widget.closed = key; sessionStorage.setItem('cms-pubw-closed', key); hide(); };
    const body = el.querySelector('.pubw__body');
    const openNow = [...body.querySelectorAll('details')].map(d => d.open);
    body.innerHTML = widget.min ? '' : checklistHtml(p, { compact: true });
    body.querySelectorAll('details').forEach((d, i) => { if (openNow[i] !== undefined && p.running) d.open = openNow[i] || d.open; });
  };
  tick();
}

// Something that publishes has just started (a move to the next environment, going back): show it at once.
export const watchPublish = () => { if (widget && widget.poke) widget.poke(); };

function timeAgo(iso) {
  const s = (Date.now() - moment(iso).getTime()) / 1000;
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} days ago`;
}
