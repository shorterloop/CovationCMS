// The "Audit my website" card on the admin Overview.
import { api, esc, h, go, toast, fail, ago } from '../common.js';
import { scoreRing, scoreLabel, plural } from './ui.js';
import { CTA, claudeGate, claudeOk, wireGate } from './overview.js';

export async function overviewCard(container, ctx) {
  if (!ctx.can('health.view')) return;
  let d;
  try { d = await api('health'); } catch { return; }
  const L = d.latest;
  const canAudit = d.can['health.audit'];
  const open = L ? Object.values(L.counts || {}).reduce((a, b) => a + b, 0) : 0;
  const card = h(`<section class="card hl-ovcard"><div class="card__head"><h2>Website health</h2><a class="btn btn-ghost btn-sm row-end" href="/admin/health">Open</a></div>
    <div class="card__body hl-ovcard__body">${L ? `<div class="hl-ovcard__score">${scoreRing(L.overall, { size: 88 })}</div>` : ''}
      <div class="hl-ovcard__text"><h3>Audit my website</h3><p class="hint">${esc(CTA)}</p>
        ${L ? `<p>${scoreLabel(L.overall)} · ${plural(open, 'open issue')}${L.counts.critical ? `, <strong class="hl-tone--poor">${L.counts.critical} critical</strong>` : ''} · last audit ${esc(ago(L.finished || L.time))}</p>` : ''}
        <div class="hl-actions">${d.running ? '<a class="btn" href="/admin/health">Audit running… see progress</a>'
          : canAudit && d.published ? `<button class="btn btn-primary" type="button" data-audit${claudeOk(d) ? '' : ' disabled'}>Audit my website</button>` : ''}${L ? '<a class="btn btn-ghost" href="/admin/health/audit">View the report</a>' : ''}</div>
        ${canAudit && !d.running ? claudeGate(d) : ''}</div></div></section>`);
  container.append(card);
  wireGate(card, null);
  const b = card.querySelector('[data-audit]');
  if (b) b.onclick = async () => {
    b.disabled = true;
    try { await api('health/audit/start', { method: 'POST', json: {} }); toast('Audit started.', 'ok'); go('/admin/health'); }
    catch (e) { if (e.status === 409) go('/admin/health'); else { fail(e); b.disabled = false; } }
  };
}
