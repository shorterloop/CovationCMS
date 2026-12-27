// Facts (features/facts.py): what the Facts screen, the text toolbar and the editor plugin share.
import { api, esc, fail, h, formBox } from './common.js';

export const FACT = '[data-cms-fact]';

const FROM = [['', 'I type it here'], ['stripe', 'A price in Stripe'], ['sheet', 'A cell of a spreadsheet']];
const SHOW = [['billed', 'The amount as it is billed'], ['month', 'What it comes to per month'], ['year', 'What it comes to per year']];
const follows = (p, s) => ['product', 'currency', 'interval', 'count'].every(k => p[k] === s[k]);

// A new fact ({}) or a change to one, in a box. Resolves with { fact, pages } or null.
export async function factBox(f = {}) {
  let r = null, d;
  try { d = await api('facts/sources'); } catch (err) { fail(err); return null; }
  const s = f.source || {};
  const now = s.kind === 'stripe' ? d.prices.find(p => follows(p, s)) : null;
  const prices = d.prices.map(p => [p.price, `${p.label}: ${p.now}`]);
  // the price it follows is gone from Stripe, or Stripe can't be reached: leave the choice open
  if (s.kind === 'stripe' && !now) prices.unshift(['', `${s.productName} (not found in Stripe now)`]);
  else if (!prices.length) prices.push(['', 'No prices found']);
  const stripeHint = d.error || (d.stripe ? 'When you replace this price in Stripe, the fact follows the new one.' : 'Stripe is not connected yet. Someone who manages the settings can connect it on the Facts screen.');
  const wait = formBox(f.id ? 'Change this fact' : 'New fact', [
    { name: 'name', label: 'Name', value: f.name || '', placeholder: 'Plan price, yearly', hint: 'Only people who work on the site see it.' },
    { name: 'from', label: 'Where the value comes from', type: 'select', options: FROM, value: s.kind || '' },
    { name: 'value', label: 'Value', value: f.value || '', placeholder: '$500', hint: 'The words the pages show.' },
    { name: 'price', label: 'Price', type: 'select', options: prices, value: now ? now.price : prices[0][0], hint: esc(stripeHint) },
    { name: 'show', label: 'Show', type: 'select', options: SHOW, value: s.show || 'billed' },
    { name: 'whole', label: 'Round to a whole number', type: 'checkbox', value: s.whole },
    { name: 'url', label: 'Link to the spreadsheet', value: s.url || '', placeholder: 'https://docs.google.com/spreadsheets/…', hint: 'Anyone with the link must be able to view it. A link to a CSV file works too.' },
    { name: 'cell', label: 'Cell', value: s.cell || '', placeholder: 'B2' },
    { name: 'auto', label: 'Publish by itself when the source changes', type: 'checkbox', value: s.auto, hint: 'Only the value goes out, never other changes waiting on those pages. A big jump always waits for you.' },
    { name: 'note', label: 'Note', value: f.note || '', placeholder: 'Where it comes from, or when to check it', hint: 'Optional.' },
  ], {
    ok: f.id ? 'Save' : 'Create',
    onInput: (e, form, v) => arrange(form, v.from),
    onSave: async v => {
      const json = { name: v.name, note: v.note, ...(f.id ? { id: f.id } : {}) };
      const same = !!f.source && v.from === s.kind && v.auto === !!s.auto && (s.kind === 'stripe' ? (!v.price || !!now && v.price === now.price) && v.show === s.show && v.whole === !!s.whole : v.url === s.url && v.cell === s.cell);
      if (same) { /* only the name or the note: works when the source can't be read */ }
      else if (v.from === 'stripe') json.source = { kind: 'stripe', ...(v.price ? { price: v.price } : s), show: v.show, whole: v.whole, auto: v.auto };
      else if (v.from === 'sheet') json.source = { kind: 'sheet', url: v.url, cell: v.cell, auto: v.auto };
      else { json.value = v.value; if (f.source) json.source = null; }
      r = await api('facts/save', { method: 'POST', json });
    },
  });
  const form = document.getElementById('f-from').form;
  const arrange = (form, from) => {
    const on = { value: !from, price: from === 'stripe', show: from === 'stripe', whole: from === 'stripe', url: from === 'sheet', cell: from === 'sheet', auto: !!from && (d.mayAuto || s.auto) };
    for (const [k, yes] of Object.entries(on)) form.elements[k].closest('.field').hidden = !yes;
  };
  arrange(form, s.kind || '');
  return await wait ? r : null;
}

// Connect Stripe with a key that can only read. Resolves with true when something changed.
export async function stripeBox(connected) {
  return !!await formBox(connected ? 'Change the Stripe key' : 'Connect Stripe', [
    { name: 'key', label: 'Restricted key', type: 'password', placeholder: 'rk_live_…', hint: 'It is kept encrypted, and only used to read prices.' },
  ], {
    ok: connected ? 'Save' : 'Connect',
    intro: 'In Stripe, open <a href="https://dashboard.stripe.com/apikeys" target="_blank" rel="noopener">Developers, API keys</a> and create a restricted key. Give it Read for Products and for Prices, and nothing else.',
    onSave: v => api('facts/stripe', { method: 'POST', json: { key: v.key } }),
  });
}

// What to say after a change to a fact.
const count = n => `${n} page${n === 1 ? '' : 's'}`;
export const changed = r => !r.pages.length ? 'Saved'
  : `Changed on ${count(r.pages.length)}. Publish it to update your site.${r.old.length ? ` An old value is still typed by hand on ${count(r.old.length)}: see Facts.` : ''}`;

// Facts on the page being edited are one piece: clicked, moved around and deleted whole, never typed into.
export const lockFacts = doc => doc.querySelectorAll(FACT).forEach(el => el.setAttribute('contenteditable', 'false'));

// The list to choose from, in the toolbar's popover. Facts that say the selected words come first.
export async function pickFact(ed, box, words, onNew, onPick) {
  box.innerHTML = '<p class="hint">Loading…</p>';
  let facts;
  try { facts = (await api('facts')).facts; } catch (err) { box.innerHTML = `<p class="error">${esc(err.message)}</p>`; return; }
  box.innerHTML = `<div class="ed-pop__title">${words ? 'Show a fact in place of these words' : 'Show a fact here'}</div>`;
  const same = f => !!words && f.value === words;
  facts.sort((a, b) => same(b) - same(a));
  for (const f of facts) {
    const b = h('<button type="button" class="ed-opt"><span class="ed-opt__label"></span><span class="ed-opt__hint"></span></button>');
    b.querySelector('.ed-opt__label').textContent = f.value;
    b.querySelector('.ed-opt__hint').textContent = f.name;
    b.onclick = () => onPick(f);
    box.append(b);
  }
  if (!facts.length) box.append(h('<p class="hint">No facts yet. A fact is a value such as a price, kept in one place and shown on any page.</p>'));
  if (ed.can('facts.manage')) {
    const add = h('<div class="ed-pop__foot"><button type="button" class="btn btn-sm">New fact…</button></div>');
    add.querySelector('button').onclick = async () => { onNew(); const r = await factBox({ value: words }); if (r) onPick(r.fact); };
    box.append(add);
  }
}
