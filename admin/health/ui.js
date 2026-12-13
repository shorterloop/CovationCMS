// Website health: small pieces the health screens share (score ring, pills, charts, drawer, progress).
import { api, esc, h, when, pageAddress, pageSlug } from '../common.js';

export const SEV = { critical: 'Critical', high: 'High', medium: 'Medium', low: 'Low' };
export const SEVS = ['critical', 'high', 'medium', 'low'];
export const STATUS = {
  open: ['Open', ''], ignored: ['Ignored', 'hl-st--muted'], manual: ['Marked fixed, checking', 'hl-st--wait'], fixing: ['Fix applied, checking', 'hl-st--wait'],
  failed: ['Fix did not work', 'hl-st--bad'], applied: ['On the draft', 'hl-st--wait'], published: ['Live, checking', 'hl-st--wait'],
  verified: ['Verified', 'hl-st--ok'], rolled_back: ['Undone', 'hl-st--muted'], fixed: ['Fixed', 'hl-st--ok'],
};
export const scoreLabel = s => s == null ? 'Not measured' : s >= 90 ? 'Good' : s >= 50 ? 'Needs work' : 'Poor';
export const scoreTone = s => s == null ? 'none' : s >= 90 ? 'good' : s >= 50 ? 'mid' : 'poor';
export const sevPill = s => `<span class="hl-sev hl-sev--${esc(s)}"><span class="hl-sev__dot" aria-hidden="true"></span>${esc(SEV[s] || s)}</span>`;
export const statusPill = s => { const [l, c] = STATUS[s] || [s, '']; return `<span class="hl-st ${c}">${esc(l)}</span>`; };
// A page as people know it: "/about", never a file name. '' is the whole site. Returns escaped HTML.
export const addr = page => page ? esc(pageAddress(page)) : 'Whole site';
export const previewHref = page => '/admin/preview/' + pageSlug(page).split('/').filter(Boolean).map(encodeURIComponent).join('/');
export const aiTag = '<span class="hl-ai" title="Suggested by AI. Check it before relying on it.">AI review</span>';

// The score as a ring. Text carries the meaning; the colour only repeats it.
export function scoreRing(score, { size = 132, label = 'Health score' } = {}) {
  const r = 52, c = 2 * Math.PI * r, v = score == null ? 0 : Math.max(0, Math.min(100, score));
  return `<div class="hl-ring hl-ring--${scoreTone(score)}" style="width:${size}px;height:${size}px" role="img" aria-label="${esc(label)}: ${score == null ? 'not measured' : score + ' out of 100, ' + scoreLabel(score)}">
    <svg viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="${r}" class="hl-ring__track"/><circle cx="60" cy="60" r="${r}" class="hl-ring__bar" stroke-dasharray="${(c * v / 100).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 60 60)"/></svg>
    <div class="hl-ring__in"><span class="hl-ring__num">${score == null ? '—' : score}</span><span class="hl-ring__of">${score == null ? 'not measured' : '/ 100'}</span></div></div>`;
}

// A line chart of stored audits only. points: [{time, value}]; values 0-100. A table follows for screen readers.
export function lineChart(points, { title = 'Health score over time', height = 180 } = {}) {
  if (points.length < 2) return `<div class="hl-chart-empty"><strong>${points.length ? 'One audit so far' : 'No audits yet'}</strong><span class="hint">The trend appears after your second audit. Nothing is drawn from estimates.</span></div>`;
  const W = 640, H = height, L = 34, R = 12, T = 12, B = 28;
  const x = i => L + (W - L - R) * (points.length === 1 ? 0.5 : i / (points.length - 1));
  const y = v => T + (H - T - B) * (1 - v / 100);
  const path = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(' ');
  const area = `${path} L${x(points.length - 1).toFixed(1)},${y(0)} L${x(0).toFixed(1)},${y(0)} Z`;
  const fmt = t => new Date(t).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
  const step = Math.max(1, Math.ceil(points.length / 6));
  return `<figure class="hl-chart"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${esc(title)}">
      ${[0, 50, 90, 100].map(v => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" class="hl-chart__grid${v === 90 ? ' hl-chart__grid--good' : ''}"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end" class="hl-chart__ax">${v}</text>`).join('')}
      <path d="${area}" class="hl-chart__area"/><path d="${path}" class="hl-chart__line" vector-effect="non-scaling-stroke"/>
      ${points.map((p, i) => `<circle cx="${x(i)}" cy="${y(p.value)}" r="3.5" class="hl-chart__dot"><title>${esc(when(p.time))}: ${p.value}</title></circle>`).join('')}
      ${points.map((p, i) => i % step === 0 || i === points.length - 1 ? `<text x="${x(i)}" y="${H - 8}" text-anchor="middle" class="hl-chart__ax">${esc(fmt(p.time))}</text>` : '').join('')}
    </svg><figcaption class="sr-only">${esc(title)}</figcaption>
    <table class="sr-only"><caption>${esc(title)}</caption><tr><th>Audit</th><th>Score</th></tr>${points.map(p => `<tr><td>${esc(when(p.time))}</td><td>${p.value}</td></tr>`).join('')}</table></figure>`;
}

// A right-hand drawer for details. Esc, the backdrop and Close shut it; focus stays inside and returns after.
export function drawer({ title, body, wide = false }) {
  const prev = document.activeElement;
  const back = h(`<div class="hl-drawer-back"><aside class="hl-drawer${wide ? ' hl-drawer--wide' : ''}" role="dialog" aria-modal="true" aria-labelledby="hl-drawer-title" tabindex="-1">
    <div class="hl-drawer__head"><h2 id="hl-drawer-title"></h2><button class="btn btn-ghost btn-sm hl-drawer__close" type="button" aria-label="Close">✕</button></div>
    <div class="hl-drawer__body"></div></aside></div>`);
  back.querySelector('h2').textContent = title;
  const bodyEl = back.querySelector('.hl-drawer__body');
  if (typeof body === 'string') bodyEl.innerHTML = body; else if (body) bodyEl.append(body);
  const panel = back.querySelector('.hl-drawer');
  const close = () => { back.remove(); document.removeEventListener('keydown', onKey, true); document.body.classList.remove('hl-locked'); if (prev && prev.focus) prev.focus(); };
  const onKey = e => {
    if (e.key === 'Escape' && !document.querySelector('.modal-back')) { e.stopPropagation(); close(); }
    if (e.key === 'Tab') {
      const f = [...panel.querySelectorAll('a[href], button:not(:disabled), input, select, textarea, iframe, [tabindex]:not([tabindex="-1"])')].filter(x => x.offsetParent !== null);
      if (!f.length) return;
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
  };
  document.addEventListener('keydown', onKey, true);
  back.addEventListener('mousedown', e => { if (e.target === back) close(); });
  back.querySelector('.hl-drawer__close').onclick = close;
  document.body.append(back);
  document.body.classList.add('hl-locked');
  setTimeout(() => panel.focus(), 0);
  return { close, el: panel, body: bodyEl };
}

// Follows a background job until it ends. onStep(job) on each poll. Resolves with the finished job.
export async function followJob(id, onStep) {
  for (let i = 0; i < 1200; i++) {
    const j = await api('jobs?id=' + encodeURIComponent(id)).catch(() => null);
    if (j && onStep) onStep(j);
    if (!j || j.state !== 'running') return j;
    await new Promise(r => setTimeout(r, 700));
  }
  return null;
}

// Follows the running audit; onStep(progress) each poll; resolves with the final state.
export async function followAudit(id, onStep) {
  for (let i = 0; i < 2400; i++) {
    const p = await api('health/audit/progress?id=' + encodeURIComponent(id)).catch(() => null);
    if (p && onStep) onStep(p);
    if (!p || p.state !== 'running') return p;
    await new Promise(r => setTimeout(r, 800));
  }
  return null;
}

export function progressBlock(p) {
  const pct = p.total ? Math.round(100 * p.done / p.total) : null;
  return `<div class="hl-progress" role="status" aria-live="polite">
    <div class="hl-progress__row"><span class="hl-progress__stage">${esc(p.stage || 'Starting')}${p.total ? ` <span class="hl-num">${p.done}/${p.total}</span>` : ''}</span>
    ${p.cancelling ? '<span class="hint">Stopping…</span>' : ''}</div>
    <div class="hl-progress__bar${pct == null ? ' hl-progress__bar--busy' : ''}"><span style="width:${pct == null ? 30 : Math.max(4, pct)}%"></span></div></div>`;
}

export const pdfUrl = id => '/admin/api/health/report.pdf' + (id ? '?id=' + encodeURIComponent(id) : '');
export const plural = (n, w, many) => `${n} ${n === 1 ? w : (many || w + 's')}`;
