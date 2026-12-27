// Facts: values such as a price, kept once and shown on any page (features/facts.py).
import { ago, api, esc, h, toast, fail, confirmBox, editUrl, formBox, popMenu } from '../common.js';
import { changed, factBox, stripeBox } from '../facts.js';

const ICON = '<path d="M9 4H8a3 3 0 0 0-3 3v2a3 3 0 0 1-2 3 3 3 0 0 1 2 3v2a3 3 0 0 0 3 3h1M15 4h1a3 3 0 0 1 3 3v2a3 3 0 0 0 2 3 3 3 0 0 0-2 3v2a3 3 0 0 1-3 3h-1"/>';
const pages = n => `${n} page${n === 1 ? '' : 's'}`;
const links = list => list.map(p => `<a href="${esc(editUrl(p.path))}">${esc(p.address)}</a>`).join(', ');

const said = list => list.join(' and ');

// Where the value comes from, and how reading it went.
function sourceLine(f) {
  const s = f.source, c = f.check || {};
  if (!s) return '';
  const what = s.kind === 'stripe' ? `Follows Stripe: ${esc(s.productName)}, ${s.interval ? `billed every ${s.count > 1 ? `${s.count} ${s.interval}s` : s.interval}` : 'paid once'}${s.show !== 'billed' ? `, shown per ${s.show}` : ''}`
    : `Follows cell ${esc(s.cell)} of <a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">a spreadsheet</a>`;
  return `<p class="hint">${what}. ${c.time && !c.error ? `Checked ${esc(ago(new Date(c.time * 1000).toISOString()))}.` : ''} ${s.auto ? 'Publishes by itself.' : ''}</p>
    ${c.error ? `<p class="error">${esc(c.error)}. The value stays as it is.</p>` : ''}${c.held ? `<p class="error">Not published by itself: ${esc(c.held)}. Check it, then publish the value.</p>` : ''}`;
}

// Put only the value on the environments, in the pages they already have.
async function publishValue(f, behind) {
  let r;
  const ok = await formBox(`Publish “${f.value}”`, behind.map(e => ({ name: e.env, label: `${e.name}: ${pages(e.behind.length)}`, type: 'checkbox', value: true, hint: e.behind.map(p => p.address).join(', ') })), {
    ok: 'Publish', intro: 'Only this value changes on these pages. Everything else that waits in their drafts stays there.',
    onSave: async v => {
      const envs = Object.keys(v).filter(k => v[k]);
      if (!envs.length) throw new Error('Choose where to publish it');
      r = await api('facts/publish', { method: 'POST', json: { ids: [f.id], envs } });
    },
  });
  if (ok) toast(r.published.length ? `Published to ${said(r.published.map(e => e.name))}` : 'It was already there', 'ok');
  return ok;
}

async function view(main, ctx) {
  const d = await api('facts?where=1').catch(fail);
  if (!d) return;
  ctx.header(main, 'Facts', 'Values such as a price, kept in one place. Put one on a page from the text toolbar; when it changes, every page that shows it follows.',
    `${d.facts.some(f => f.source) ? '<button class="btn" data-check>Check sources</button>' : ''}${d.mayConnect ? `<button class="btn" data-stripe>${d.stripe.connected ? 'Stripe' : 'Connect Stripe'}</button>` : ''}<button class="btn btn-primary" data-new>New fact</button>`);
  main.querySelector('[data-check]')?.addEventListener('click', async e => {
    e.target.disabled = true;
    try {
      const { checked } = await api('facts/check', { method: 'POST', json: {} });
      const news = checked.filter(c => c.was), bad = checked.filter(c => c.error);
      toast(bad.length ? `${said(bad.map(c => c.name))} could not be read` : news.length ? news.map(c => `${c.name} is now ${c.value}`).join('. ') : 'Everything is up to date', bad.length ? 'error' : 'ok');
    } catch (err) { fail(err); }
    ctx.route();
  });
  main.querySelector('[data-stripe]')?.addEventListener('click', async e => {
    const connect = async () => { if (await stripeBox(d.stripe.connected)) { toast('Stripe is connected', 'ok'); ctx.route(); } };
    if (!d.stripe.connected) return connect();
    popMenu(e.target, [{ label: 'Change the key…', onClick: connect }, { label: 'Disconnect…', onClick: async () => {
      if (!await confirmBox('Disconnect Stripe?', 'The key is deleted here. Facts that follow Stripe keep the value they have.', { ok: 'Disconnect', danger: true })) return;
      try { await api('facts/stripe', { method: 'POST', json: { remove: true } }); toast('Disconnected', 'ok'); ctx.route(); } catch (err) { fail(err); }
    } }]);
  });
  main.querySelector('[data-new]').onclick = async () => { if (await factBox()) ctx.route(); };
  if (!d.facts.length) {
    main.append(h('<div class="card"><div class="empty"><strong>No facts yet</strong>Start with something that is on several pages, such as your price.</div></div>'));
    return;
  }
  const grid = h('<div class="grid"></div>');
  for (const f of d.facts) {
    const late = f.envs.filter(e => e.behind.length), mine = late.filter(e => d.mayPublish.includes(e.env)), absent = f.envs.filter(e => e.missing.length);
    const card = h(`<section class="card"><div class="card__head"><h2>${esc(f.name)}</h2></div><div class="card__body">
      <p class="fact__value">${esc(f.value)}</p>${f.note ? `<p>${esc(f.note)}</p>` : ''}${sourceLine(f)}
      ${late.map(e => `<p>${esc(e.name)} still shows another value on ${pages(e.behind.length)}.</p>`).join('')}
      <p class="hint">${f.on.length ? `On ${links(f.on)}` : 'Not on any page yet'}</p>
      ${absent.length ? `<details class="fact__more"><summary>Not published with the fact yet: ${pages(new Set(absent.flatMap(e => e.missing.map(p => p.path))).size)}</summary><p class="hint">These pages follow the fact in the drafts only. Publish each page once, and from then on its value can go out by itself. ${absent.map(e => `${esc(e.name)}: ${links(e.missing)}`).join('. ')}</p></details>` : ''}
      ${f.old.length ? `<details class="fact__more"><summary>An old value is still on ${pages(f.old.length)}</summary><p class="hint">These pages still say ${f.was.map(v => `“${esc(v)}”`).join(' or ')}, in their words, search details or code. It may mean something else there: ${links(f.old)}</p></details>` : ''}
      ${f.typed.length ? `<details class="fact__more"><summary>Typed by hand on ${pages(f.typed.length)}</summary><p class="hint">These pages say “${esc(f.value)}” without using the fact, so they do not follow it. It may mean something else there: ${links(f.typed)}</p></details>` : ''}
      ${f.hidden.length ? `<details class="fact__more"><summary>In the search details or code of ${pages(f.hidden.length)}</summary><p class="hint">Titles, descriptions, structured data and scripts can't show a fact. Change these yourself when the value changes: ${links(f.hidden)}</p></details>` : ''}
      </div><div class="card__foot"><button class="btn btn-sm" data-edit>Change</button>${mine.length ? '<button class="btn btn-sm" data-publish>Publish the value…</button>' : ''}<button class="btn btn-sm btn-ghost btn-danger row-end" data-del>Delete</button></div></section>`);
    card.querySelector('[data-edit]').onclick = async () => {
      const r = await factBox(f);
      if (!r) return;
      toast(changed(r), 'ok');
      ctx.route();
    };
    card.querySelector('[data-publish]')?.addEventListener('click', async () => { if (await publishValue(f, mine)) ctx.route(); });
    card.querySelector('[data-del]').onclick = async () => {
      if (!await confirmBox('Delete this fact?', f.on.length ? `The ${pages(f.on.length)} that show it keep “${esc(f.value)}” as ordinary words.` : `${esc(f.name)} is on no page.`, { ok: 'Delete', danger: true })) return;
      try { await api('facts/delete', { method: 'POST', json: { id: f.id } }); toast('Deleted', 'ok'); ctx.route(); } catch (err) { fail(err); }
    };
    grid.append(card);
  }
  main.append(grid);
}

export default [{ id: 'facts', label: 'Facts', icon: ICON, group: 'Content', order: 67, perm: 'facts.manage', view }];
