// The notification bell in the admin frame (sidebar on wide screens, top bar on phones): unread count and a popover.
// Any feature adds a notification on the server with features.health.notify(kind, title, body, link).
import { api, esc, h, fail } from '../common.js';
import { noteRow } from './notifications.js';

const BELL = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg>';

export function mountBell(root) {
  const bells = [...root.querySelectorAll('[data-bell]')];
  if (!bells.length) return;
  for (const b of bells) {
    b.innerHTML = `${BELL}<span class="hl-bell__count" hidden></span>`;
    b.setAttribute('aria-haspopup', 'dialog');
    b.setAttribute('aria-expanded', 'false');
    b.hidden = false;
    b.onclick = e => { e.stopPropagation(); toggle(b); };
  }
  let unread = 0, pop = null, anchor = null, timer = null;
  const show = n => {
    unread = n;
    for (const b of bells) {
      const c = b.querySelector('.hl-bell__count');
      c.hidden = !n;
      c.textContent = n > 99 ? '99+' : String(n);
      b.setAttribute('aria-label', n ? `Notifications, ${n} unread` : 'Notifications');
      b.title = n ? `${n} unread notification${n === 1 ? '' : 's'}` : 'Notifications';
    }
  };
  const refresh = () => api('health/notifications?limit=1').then(r => show(r.unread)).catch(() => {});
  refresh();
  timer = setInterval(() => { if (!document.hidden && document.body.contains(bells[0])) refresh(); else if (!document.body.contains(bells[0])) clearInterval(timer); }, 60000);
  addEventListener('cms:health-unread', e => show(e.detail));
  addEventListener('cms:navigate', () => close());

  function close(focus = false) {
    if (!pop) return;
    pop.remove(); pop = null;
    document.removeEventListener('mousedown', outside, true);
    document.removeEventListener('keydown', onKey, true);
    if (anchor) { anchor.setAttribute('aria-expanded', 'false'); if (focus) anchor.focus(); }
  }
  function outside(e) { if (pop && !pop.contains(e.target) && !bells.some(b => b.contains(e.target))) close(); }
  function onKey(e) { if (e.key === 'Escape') { e.stopPropagation(); close(true); } }

  async function toggle(b) {
    if (pop) { const same = anchor === b; close(); if (same) return; }
    anchor = b;
    b.setAttribute('aria-expanded', 'true');
    pop = h(`<div class="hl-pop" role="dialog" aria-label="Notifications"><div class="hl-pop__head"><h2>Notifications</h2><button class="btn btn-xs btn-ghost" type="button" data-all hidden>Mark all as read</button></div>
      <div class="hl-pop__body"><div class="hl-loading" role="status"><span class="hl-spin" aria-hidden="true"></span>Loading…</div></div>
      <a class="hl-pop__foot" href="/admin/health/notifications">See all notifications</a></div>`);
    document.body.append(pop);
    place();
    document.addEventListener('mousedown', outside, true);
    document.addEventListener('keydown', onKey, true);
    pop.addEventListener('click', e => {
      const a = e.target.closest('a');
      const n = e.target.closest('[data-note]');
      if (n && n.classList.contains('hl-note--unread')) api('health/notifications/read', { method: 'POST', json: { ids: [n.dataset.note] } }).then(r => show(r.unread)).catch(() => {});
      if (a) close();
    });
    pop.querySelector('[data-all]').onclick = async () => {
      try { const r = await api('health/notifications/read', { method: 'POST', json: { all: true } }); show(r.unread); load(); } catch (e) { fail(e); }
    };
    const load = async () => {
      const body = pop && pop.querySelector('.hl-pop__body');
      if (!body) return;
      try {
        const r = await api('health/notifications?limit=8');
        show(r.unread);
        pop.querySelector('[data-all]').hidden = !r.unread;
        body.innerHTML = r.items.length ? `<div class="hl-notes hl-notes--pop">${r.items.map(noteRow).join('')}</div>` : '<div class="empty"><strong>Nothing yet</strong>Audits, fixes and publishing show up here.</div>';
      } catch (e) { body.innerHTML = `<p class="hint hl-pad">${esc(e.message)}</p>`; }
      place();
      (pop.querySelector('.hl-note, [data-all]:not([hidden])') || pop.querySelector('.hl-pop__foot')).focus();
    };
    load();
  }

  function place() {
    if (!pop || !anchor) return;
    const r = anchor.getBoundingClientRect();
    const w = Math.min(380, innerWidth - 16);
    pop.style.width = w + 'px';
    const left = r.left + w > innerWidth - 8 ? Math.max(8, r.right - w) : r.left;
    pop.style.left = left + 'px';
    pop.style.top = Math.min(r.bottom + 6, innerHeight - 120) + 'px';
    pop.style.maxHeight = (innerHeight - r.bottom - 20) + 'px';
  }
  addEventListener('resize', () => place());
}
