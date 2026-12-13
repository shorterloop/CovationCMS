// "Where do you want to publish?": asked every time someone publishes, from the Overview or the editor.
import { api, esc, h, toast, fail, modal, pageAddress } from './common.js';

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
      <p class="hint pubdlg__count" style="margin-top:10px"></p></form>`);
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
          try {
            result = await api('publish', { method: 'POST', json: { note: body.querySelector('#pub-note').value, env, ...(paths ? { paths } : {}) } });
            toast(live ? 'Published. The live site is up to date.' : `Published to ${envName(env)}.`, 'ok');
          } catch (err) { fail(err); return false; }
        },
      }],
    });
    btn = m.el.querySelector('.modal__foot .btn-primary');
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

function timeAgo(iso) {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} days ago`;
}
