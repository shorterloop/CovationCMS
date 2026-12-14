// Settings › Advanced › Claude skills: the Agent Skills the AI features use (every bundled group, the SE Ranking SEO skills too),
// whether they are installed in the Claude workspace of the saved key, Reinstall, the "use skills" switch and recent AI requests.
// The key is never shown here; the server never sends it.
import { api, esc, h, toast, fail, ago } from './common.js';

const MODE = { skills: 'With skills', guide: 'Without skills (switched off)', plain: 'No skills needed', refused: 'Refused: skills not ready' };

function partBadge(p, d) {
  if (!d.hasKey) return '<span class="badge">Waiting for a key</span>';
  if (p.status === 'installing' || (d.running && p.status !== 'installed' && p.status !== 'external')) return '<span class="badge badge-brand">Installing…</span>';
  if (p.status === 'failed') return '<span class="badge badge-danger">Failed</span>';
  if (p.status === 'external') return '<span class="badge badge-ok" title="A skill with this name was already in the workspace. The CMS uses it as it is and never changes it.">In the workspace</span>';
  if (p.status === 'installed') return `<span class="badge badge-ok" title="${esc(p.version ? 'Version ' + p.version : '')}">Installed${p.versionAt ? ', version of ' + esc(day(p.versionAt)) : ''}</span>${p.changed ? ' <span class="badge badge-warn">Update waiting</span>' : ''}`;
  return '<span class="badge">Not installed</span>';
}

// The date of the skill version the API holds, e.g. "12 Dec 2026"; the version id is in the badge's tooltip.
const day = iso => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });

function usageRow(u) {
  const tokens = (u.input || 0) + (u.cacheRead || 0) + (u.cacheWrite || 0);
  return `<li class="list-row" style="flex-wrap:wrap;padding:8px 0;gap:4px 12px">
    <span class="grow" style="min-width:12em"><strong>${esc(u.task || '')}</strong> · ${esc(MODE[u.mode] || u.mode || '')}${u.skills && u.skills.length ? ` <span class="hint">(${esc(u.skills.join(', '))})</span>` : ''}</span>
    <span class="hint">${esc(ago(u.time))} · ${tokens.toLocaleString()} in, ${(u.output || 0).toLocaleString()} out${u.codeExec ? ` · ${u.codeExec} code run${u.codeExec > 1 ? 's' : ''}` : ''}${u.containerSeconds ? ` · ${u.containerSeconds}s in the container` : ''}${u.cost != null ? ` · $${Number(u.cost).toFixed(4)}` : ''}</span>
    ${u.ok ? '' : `<span class="error-text" style="flex-basis:100%">${esc(u.error || 'Failed')}</span>`}</li>`;
}

export async function skillsCard() {
  const card = h('<section class="card" id="ai-skills"><div class="card__head"><h2>Claude skills</h2><span class="row-end" data-badge></span></div><div class="card__body" data-body><p class="hint">Loading…</p></div></section>');
  let timer = null;
  const draw = d => {
    clearTimeout(timer);
    const body = card.querySelector('[data-body]');
    const all = d.groups.flatMap(g => g.parts);
    const ready = d.hasKey && all.every(p => p.status === 'installed' || p.status === 'external');
    card.querySelector('[data-badge]').innerHTML = !d.hasKey ? '<span class="badge">Add a key first</span>' : d.running ? '<span class="badge badge-brand">Installing…</span>'
      : ready ? '<span class="badge badge-ok">Ready</span>' : all.some(p => p.status === 'failed') ? '<span class="badge badge-danger">Needs attention</span>' : '<span class="badge badge-warn">Not installed</span>';
    body.innerHTML = `<p class="hint" style="margin-bottom:12px">When a Claude key is saved, the CMS installs these skills in that key's Claude workspace and uses them:
        website audits and AI fixes always run with them; designs, search text and blog writing use them unless you switch that off below. Nothing falls back silently: if a skill is missing, the request says so.</p>
      <ul style="list-style:none;margin:0;padding:0">${d.groups.map(g => `<li style="padding:10px 0;border-bottom:1px solid var(--border)">
        <div class="row" style="flex-wrap:wrap;gap:6px 10px"><strong class="grow" style="min-width:10em">${esc(g.title)}</strong>${partBadge(g.parts[0], d)}</div>
        <div class="hint">${esc(g.use)}. ${esc(g.licence)} licence, ${esc(g.source)}.</div>
        ${g.parts[0].error ? `<div class="error-text">${esc(g.parts[0].error)}</div>` : ''}</li>`).join('')}</ul>
      ${d.error ? `<p class="error-text" style="margin-top:10px">${esc(d.error)}</p>` : ''}
      ${d.lastRejection ? `<p class="notice notice-warn" style="margin-top:10px">Last time Claude refused the skills (${esc(ago(d.lastRejection.time))}): ${esc(d.lastRejection.reason)}</p>` : ''}
      <div class="field" style="margin-top:14px"><label class="check" style="font-weight:600"><input type="checkbox" data-enabled${d.enabled ? ' checked' : ''}> Use the skills in the editor, search and blog features</label>
        <span class="hint">Off: those features run without the skills, with a short written guide instead. Website audits and AI fixes always need the skills.</span></div>
      <p class="hint">Skills run in a code-execution container. Anthropic bills its time on top of tokens: at least 5 minutes each time a container starts, with 1,550 free hours a month per organisation, then $0.05 an hour. Within one audit or one request the CMS reuses one container.</p>
      <div class="row" style="flex-wrap:wrap;margin-top:8px"><button type="button" class="btn" data-reinstall${d.hasKey && !d.running ? '' : ' disabled'}>Reinstall</button>
        <span class="hint grow">${d.lastSync ? `Last checked ${esc(ago(d.lastSync))}.` : 'Not checked yet.'}</span></div>
      <details style="margin-top:12px"><summary>Recent AI requests</summary>${d.usage && d.usage.length ? `<ul style="list-style:none;margin:6px 0 0;padding:0">${d.usage.map(usageRow).join('')}</ul>` : '<p class="hint">None yet.</p>'}</details>`;
    const sw = body.querySelector('[data-enabled]');
    sw.onchange = async () => {
      sw.disabled = true;
      try { draw({ ...(await api('ai/skills/settings', { method: 'POST', json: { enabled: sw.checked } })), usage: d.usage }); toast(sw.checked ? 'Skills on' : 'Skills off for the editor and writing features', 'ok'); }
      catch (err) { sw.checked = !sw.checked; sw.disabled = false; fail(err); }
    };
    const rb = body.querySelector('[data-reinstall]');
    rb.onclick = async () => {
      rb.disabled = true;
      try { draw({ ...(await api('ai/skills/install', { method: 'POST', json: { force: true } })), usage: d.usage }); toast('Installing the skills…', 'ok'); }
      catch (err) { rb.disabled = false; fail(err); }
    };
    if (d.running) timer = setTimeout(load, 2500);
  };
  const load = async () => {
    if (!card.isConnected && timer) return;
    try { draw(await api('ai/skills')); } catch (err) { card.querySelector('[data-body]').innerHTML = `<p class="error-text">${esc(err.message)}</p>`; }
  };
  document.addEventListener('cms:ai-key-saved', () => setTimeout(load, 600));
  load();
  return card;
}
