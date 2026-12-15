// Leads: everyone who sent a form on the site, in one inbox, with where each one stands.
import { api, esc, h, toast, fail, confirmBox, popMenu, modal, ago, when, where, setParams } from '../common.js';

const ICON = '<path d="M4 4h16v12H5.5L4 17.5z"/><path d="M8 9h8M8 12h5"/>';
const STATUS_HINT = {
  new: 'Not answered yet',
  contacted: 'You have replied or called',
  qualified: 'A good fit, worth following up',
  won: 'Became a customer',
  lost: 'Not going ahead',
};

const initials = x => ((x.name || x.email || '?').replace(/@.*/, '').split(/[\s._-]+/).filter(Boolean).slice(0, 2).map(w => w[0]).join('') || '?').toUpperCase();
const who = x => x.name || x.email || x.phone || 'Someone';
// Where the form was sent from: the page's address on the site, never a file name
const fromPage = url => { try { const u = new URL(url, location.origin); return u.pathname.replace(/\/index\.html?$/i, '/').replace(/\.html?$/i, '') || '/'; } catch { return url; } };
const statusPill = (x, labels) => `<span class="lead-st lead-st--${esc(x.status)}">${esc(labels[x.status] || x.status)}</span>`;

async function view(main, ctx) {
  const params = where().params;
  let status = params.get('status') || '', form = params.get('form') || '', q = params.get('q') || '', type = params.get('type') || '', source = params.get('source') || '';
  ctx.header(main, 'Leads', 'Everyone who sent a form on your site, newest first. Keep track of who you have answered.',
    '<a class="btn" href="/admin/api/leads/export" download>Download CSV</a>');
  const bar = h(`<div class="leads__bar">
    <div class="leads__status" role="tablist" aria-label="Status"></div>
    <div class="leads__filters"><input class="input leads__search" type="search" placeholder="Search name, email, message" aria-label="Search leads">
      <select class="input leads__form" data-f="type" aria-label="Type"></select>
      <select class="input leads__form" data-f="source" aria-label="Source"></select>
      <select class="input leads__form" data-f="form" aria-label="Form"></select></div></div>`);
  const card = h('<section class="card leads__card"><div class="empty">Loading…</div></section>');
  const report = h('<section class="card leads-rep" hidden></section>');
  main.append(report, bar, card);
  const search = bar.querySelector('.leads__search'), picks = Object.fromEntries([...bar.querySelectorAll('[data-f]')].map(s => [s.dataset.f, s]));
  search.value = q;
  let data = null, labels = {}, types = {}, days = 30, picked = new Set(), first = true;
  const key = x => x.form + ':' + x.id;

  const load = async () => {
    const r = await api(`leads?status=${encodeURIComponent(status)}&form=${encodeURIComponent(form)}&q=${encodeURIComponent(q)}&type=${encodeURIComponent(type)}&source=${encodeURIComponent(source)}`).catch(fail);
    if (!r) return;
    data = r;
    if (!status && !form && !q && !type && !source) dispatchEvent(new CustomEvent('cms:leads', { detail: r.unread }));
    labels = Object.fromEntries(r.statuses.map(s => [s.id, s.label]));
    types = Object.fromEntries(r.types.map(s => [s.id, s.label]));
    picked = new Set([...picked].filter(k => r.leads.some(x => key(x) === k)));
    drawBar();
    drawList();
    const open = first && where().params.get('open');   // a link to one lead opens it once, on arrival
    first = false;
    if (open) { const x = r.leads.find(l => key(l) === open); if (x) openLead(x); else setParams({ open: null }); }
  };

  const drawBar = () => {
    const tabs = [{ id: '', label: 'All', n: data.all }, ...data.statuses.map(s => ({ id: s.id, label: s.label, n: data.counts[s.id] }))];
    bar.querySelector('.leads__status').innerHTML = tabs.map(t => `<button class="leads__chip${t.id === status ? ' on' : ''}" role="tab" aria-selected="${t.id === status}" data-status="${t.id}"${t.id ? ` title="${esc(STATUS_HINT[t.id] || '')}"` : ''}>${esc(t.label)}<span class="leads__n">${t.n}</span></button>`).join('');
    const fill = (key, all, options, value) => {
      picks[key].innerHTML = `<option value="">${all}</option>` + options.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join('');
      picks[key].value = value;
      picks[key].hidden = options.length < 2 && !value;
    };
    fill('type', 'All types', data.types.filter(x => x.n || x.id === type).map(x => [x.id, `${x.label} (${x.n})`]), type);
    fill('source', 'All sources', data.sources.map(x => [x.id, `${x.id} (${x.n})`]), source);
    fill('form', 'All forms', data.forms.map(f => [f.id, f.name]), form);
  };

  // The report over the list: how many came in, what they want and where they came from. A type or a source filters the list.
  const loadReport = async () => {
    const r = await api('leads/summary?days=' + days).catch(() => null);
    if (!r) return;
    report.hidden = !r.all;
    if (!r.all) return;
    const diff = r.total - r.before, top = Math.max(1, ...r.perDay.map(d => d.n));
    const nice = d => new Date(d + 'T00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
    const list = (title, rows, key, hint) => `<div class="leads-rep__col"><h3>${title}</h3>${rows.length ? `<ul>${rows.slice(0, 6).map(x => {
      const inner = `<span class="leads-rep__name">${esc(x.label)}</span><span class="leads-rep__num">${x.n}</span><span class="leads-rep__track"><i style="width:${Math.round(100 * x.n / r.total)}%"></i></span>`;
      return `<li>${key ? `<button type="button" data-k="${key}" data-v="${esc(x.id)}" title="Show these leads${x.channel && x.channel !== x.label ? ` (${esc(x.channel)})` : ''}">${inner}</button>` : `<div>${inner}</div>`}</li>`;
    }).join('')}</ul>` : `<p class="hint">${hint}</p>`}</div>`;
    report.innerHTML = `<div class="card__head"><h2>Leads report</h2><div class="leads-rep__days" role="group" aria-label="Period">${[[7, '7 days'], [30, '30 days'], [90, '90 days']]
      .map(([n, l]) => `<button type="button" class="btn btn-xs${n === days ? ' on' : ''}" aria-pressed="${n === days}" data-days="${n}">${l}</button>`).join('')}</div></div>
      <div class="leads-rep__top"><div><div class="leads-rep__total">${r.total}</div><div class="hint">lead${r.total === 1 ? '' : 's'} in the last ${r.days} days</div>
        <div class="leads-rep__diff">${diff ? `${Math.abs(diff)} ${diff > 0 ? 'more' : 'fewer'} than the ${r.days} days before` : `Same as the ${r.days} days before`}</div>
        <div class="hint">${r.open} not answered yet, ${r.won} won</div></div>
        <div class="leads-rep__chart"><div class="leads-rep__bars" role="img" aria-label="Leads a day: ${r.total} in ${r.days} days, at most ${top} in one day">${r.perDay.map(d => `<span title="${esc(nice(d.d))}: ${d.n} lead${d.n === 1 ? '' : 's'}"><i style="height:${d.n ? Math.max(6, Math.round(100 * d.n / top)) : 0}%"></i></span>`).join('')}</div>
        <div class="leads-rep__axis"><span>${esc(nice(r.perDay[0].d))}</span><span>${esc(nice(r.perDay.at(-1).d))}</span></div></div></div>
      <div class="leads-rep__cols">${list('Type', r.types, 'type', 'No leads in this period.')}${list('Source', r.sources, 'source', 'No leads in this period.')}${list('Page', r.pages, '', 'No leads in this period.')}</div>`;
  };
  report.onclick = e => {
    const d = e.target.closest('[data-days]'), b = e.target.closest('[data-k]');
    if (d) { days = +d.dataset.days; loadReport(); }
    if (b) { b.dataset.k === 'type' ? type = b.dataset.v : source = b.dataset.v; setParams({ type, source }); load(); bar.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
  };

  const drawList = () => {
    card.innerHTML = '';
    if (!data.leads.length) {
      card.append(h(data.all
        ? `<div class="empty"><strong>No leads match</strong>Try another status, type, source, form or search.</div>`
        : `<div class="empty leads__empty"><strong>No leads yet</strong>When someone sends a form on your site, they show here: their name, how to reach them and what they wrote.
            <a class="btn btn-primary" href="/admin/forms">Go to forms</a></div>`));
      return;
    }
    const list = h('<div class="leads__list" role="list"></div>');
    for (const x of data.leads) {
      const sub = [x.email, x.phone, x.company].filter(Boolean).filter(v => v !== who(x));
      const row = h(`<div class="lead${x.read ? '' : ' lead--unread'}" role="listitem">
        <input type="checkbox" class="lead__pick" aria-label="Select ${esc(who(x))}"${picked.has(key(x)) ? ' checked' : ''}>
        <button class="lead__open" type="button" aria-label="Open ${esc(who(x))}">
          <span class="avatar lead__avatar" aria-hidden="true">${esc(initials(x))}</span>
          <span class="lead__who"><span class="lead__name">${esc(who(x))}</span><span class="lead__sub">${esc(sub.join(' · ') || x.formName)}</span></span>
          <span class="lead__msg">${esc(x.message || x.fields.filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`).slice(0, 2).join(' · '))}</span>
          <span class="lead__form"><span class="lead__type">${esc(types[x.type] || x.type)}</span><span class="lead__src">${esc(x.source.label)}</span></span>
          <span class="lead__time" title="${esc(when(x.time))}">${esc(ago(x.time))}</span>
        </button>
        <button class="lead__status" type="button" aria-haspopup="menu" title="Change status">${statusPill(x, labels)}</button></div>`);
      row.querySelector('.lead__pick').onchange = e => { e.target.checked ? picked.add(key(x)) : picked.delete(key(x)); drawFoot(); };
      row.querySelector('.lead__open').onclick = () => openLead(x);
      row.querySelector('.lead__status').onclick = e => statusMenu(e.currentTarget, [x]);
      list.append(row);
    }
    const head = h(`<div class="leads__head"><label class="check"><input type="checkbox" data-all> <span>${data.total} lead${data.total === 1 ? '' : 's'}${data.unread ? ` · ${data.unread} unread` : ''}</span></label></div>`);
    head.querySelector('[data-all]').onchange = e => {
      for (const x of data.leads) e.target.checked ? picked.add(key(x)) : picked.delete(key(x));
      list.querySelectorAll('.lead__pick').forEach(i => { i.checked = e.target.checked; });
      drawFoot();
    };
    card.append(head, list, h('<div class="card__foot leads__foot" hidden></div>'));
    drawFoot();
  };

  const drawFoot = () => {
    const foot = card.querySelector('.leads__foot');
    if (!foot) return;
    foot.hidden = !picked.size;
    const items = data.leads.filter(x => picked.has(key(x)));
    foot.innerHTML = `<span class="hint">${picked.size} selected</span>
      <button class="btn btn-sm" data-status-many>Set status</button>
      <button class="btn btn-sm" data-act="read">Mark as read</button>
      <button class="btn btn-sm" data-act="spam">It's spam</button>
      ${data.canDelete ? '<button class="btn btn-sm btn-danger" data-act="delete">Delete</button>' : ''}`;
    foot.querySelector('[data-status-many]').onclick = e => statusMenu(e.currentTarget, items);
    foot.querySelectorAll('[data-act]').forEach(b => b.onclick = () => act(items, b.dataset.act));
  };

  const act = async (items, action, extra = {}) => {
    if (action === 'delete' && !await confirmBox('Delete these leads?', `${items.length} lead${items.length === 1 ? ' is' : 's are'} deleted for good, with their notes.`, { ok: 'Delete', danger: true })) return false;
    try {
      await api('leads', { method: 'POST', json: { items: items.map(x => ({ form: x.form, id: x.id })), action, ...extra } });
      if (action === 'spam') toast('Moved to spam. Find it in the form\'s messages.', 'ok');
      else if (action === 'delete') toast('Deleted');
      picked.clear();
      loadReport();
      await load();
      return true;
    } catch (err) { fail(err); return false; }
  };

  const statusMenu = (anchor, items) => popMenu(anchor, data.statuses.map(s => ({
    label: s.label + (items.length === 1 && items[0].status === s.id ? '  ✓' : ''),
    onClick: () => act(items, 'status', { status: s.id }).then(ok => ok && toast(`${items.length === 1 ? who(items[0]) : items.length + ' leads'}: ${s.label}`, 'ok')),
  })));

  const openLead = x => {
    setParams({ open: key(x) });
    if (!x.read) api('leads', { method: 'POST', json: { items: [{ form: x.form, id: x.id }], action: 'read' } }).then(() => { x.read = true; load(); }).catch(() => {});
    const body = h(`<div class="lead-card">
      <div class="lead-card__top"><span class="avatar lead__avatar lead-card__avatar" aria-hidden="true">${esc(initials(x))}</span>
        <div class="grow"><div class="lead-card__name">${esc(who(x))}</div><div class="hint">${esc(x.formName)} · ${esc(when(x.time))}${x.page ? ` · from <a href="${esc(x.page)}" target="_blank" rel="noopener">${esc(fromPage(x.page))}</a>` : ''}</div></div></div>
      <div class="lead-card__reach">
        ${x.email ? `<a class="btn btn-sm" href="mailto:${esc(x.email)}">Email ${esc(x.email)}</a>` : ''}
        ${x.phone ? `<a class="btn btn-sm" href="tel:${esc(x.phone.replace(/[^\d+]/g, ''))}">Call ${esc(x.phone)}</a>` : ''}
      </div>
      <div class="field"><span class="label">Status</span><div class="lead-card__statuses" role="radiogroup" aria-label="Status">
        ${data.statuses.map(s => `<button type="button" role="radio" aria-checked="${s.id === x.status}" class="lead-card__st lead-st lead-st--${s.id}${s.id === x.status ? ' on' : ''}" data-st="${s.id}" title="${esc(STATUS_HINT[s.id] || '')}">${esc(s.label)}</button>`).join('')}
      </div></div>
      <div class="field"><label class="label" for="lead-type">Type</label><select class="input lead-card__type" id="lead-type">${data.types.map(s => `<option value="${s.id}"${s.id === x.type ? ' selected' : ''}>${esc(s.label)}</option>`).join('')}</select></div>
      <h3 class="lead-card__h">What they sent</h3>
      <dl class="lead-card__dl">${x.fields.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v ? esc(v) : '<span class="hint">empty</span>'}</dd>`).join('')}</dl>
      <h3 class="lead-card__h">Where they came from</h3>
      ${(x.from || []).length ? `<dl class="lead-card__dl">${x.from.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>` : '<p class="hint">Not known. Analytics did not count this visit: counting was off, the visitor did not accept analytics or asked not to be followed, or the visit began before counting.</p>'}
      ${(x.downloads || []).length ? `<h3 class="lead-card__h">Downloads</h3><dl class="lead-card__dl">${x.downloads.map(d => `<dt>${esc(d.title)}</dt><dd>${esc(when(d.time))}</dd>`).join('')}</dl>` : ''}
      <h3 class="lead-card__h">Notes</h3>
      <div class="lead-card__notes">${x.notes.length ? x.notes.map(n => `<div class="lead-note"><div class="lead-note__text">${esc(n.text)}</div><div class="hint">${esc(n.by)} · ${esc(ago(n.time))}</div></div>`).join('') : '<p class="hint">Only your team sees notes. Write down calls, replies and next steps.</p>'}</div>
      <form class="lead-card__add"><textarea class="input" rows="2" placeholder="Add a note" aria-label="Add a note"></textarea><button class="btn btn-sm">Add note</button></form>
    </div>`);
    const m = modal({ title: 'Lead', body, size: 'lead-modal', actions: [
      { label: "It's spam", onClick: () => act([x], 'spam') },
      ...(data.canDelete ? [{ label: 'Delete', kind: 'danger', onClick: () => act([x], 'delete') }] : []),
      { label: 'Close', kind: 'primary' },
    ] });
    // open at the top (who and how to reach them), not scrolled down to the note box
    setTimeout(() => { m.el.querySelector('.modal__close').focus(); m.body.scrollTop = 0; }, 0);
    body.querySelector('.lead-card__statuses').onclick = async e => {
      const b = e.target.closest('[data-st]');
      if (!b || b.dataset.st === x.status) return;
      try {
        await api('leads', { method: 'POST', json: { items: [{ form: x.form, id: x.id }], action: 'status', status: b.dataset.st } });
        x.status = b.dataset.st;
        body.querySelectorAll('[data-st]').forEach(s => { const on = s === b; s.classList.toggle('on', on); s.setAttribute('aria-checked', String(on)); });
        toast(`${who(x)}: ${labels[x.status]}`, 'ok');
        load();
      } catch (err) { fail(err); }
    };
    body.querySelector('#lead-type').onchange = async e => {
      const to = e.target.value;
      try {
        await api('leads', { method: 'POST', json: { items: [{ form: x.form, id: x.id }], action: 'type', type: to } });
        x.type = to;
        toast(`${who(x)}: ${types[to]}`, 'ok');
        load();
        loadReport();
      } catch (err) { fail(err); e.target.value = x.type; }
    };
    body.querySelector('.lead-card__add').onsubmit = async e => {
      e.preventDefault();
      const ta = body.querySelector('.lead-card__add textarea'), text = ta.value.trim();
      if (!text) { ta.focus(); return; }
      try {
        await api('leads', { method: 'POST', json: { items: [{ form: x.form, id: x.id }], action: 'note', note: text } });
        x.notes = [...x.notes, { by: ctx.me.user, time: new Date().toISOString(), text }];
        ta.value = '';
        const notes = body.querySelector('.lead-card__notes');
        if (!notes.querySelector('.lead-note')) notes.innerHTML = '';
        notes.append(h(`<div class="lead-note"><div class="lead-note__text">${esc(text)}</div><div class="hint">${esc(ctx.me.user)} · just now</div></div>`));
        load();
      } catch (err) { fail(err); }
    };
    m.onClose = () => setParams({ open: null });
  };

  bar.querySelector('.leads__status').onclick = e => {
    const b = e.target.closest('[data-status]');
    if (!b) return;
    status = b.dataset.status;
    setParams({ status });
    load();
  };
  bar.onchange = e => {
    if (!e.target.dataset.f) return;
    ({ type, source, form } = Object.fromEntries(Object.entries(picks).map(([k, s]) => [k, s.value])));
    setParams({ type, source, form });
    load();
  };
  let t = null;
  search.oninput = () => { clearTimeout(t); t = setTimeout(() => { q = search.value.trim(); setParams({ q }); load(); }, 250); };
  load();
  loadReport();
}

export default [{ id: 'leads', label: 'Leads', icon: ICON, group: 'Grow', order: 10, perm: 'forms.view', view }];
