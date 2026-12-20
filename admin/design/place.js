// Putting a component somewhere: on a page (through the editor), on every page as the site header, or into the
// team's saved blocks. Shared by "Our components" and the mega menu builder.
import { api, esc, h, toast, fail, modal, confirmBox, formBox } from '../common.js';

// A page's address as people see it: 'index.html' is '/', 'about.html' is '/about', 'docs/index.html' is '/docs'.
export const cleanPath = path => '/' + String(path || '').replace(/^\/+/, '').replace(/(^|\/)index\.html?$/i, '').replace(/\.html?$/i, '').replace(/\/$/, '');
// The editor for a page: /admin/edit/ for the home page, /admin/edit/about for about.html (never '.html').
export const editorHref = path => '/admin/edit/' + cleanPath(path).slice(1).split('/').map(encodeURIComponent).join('/');
const HANDOFF = 'cms-lib-add:/admin/';        // /admin: another site at this address has its own

// Small pieces (buttons, fields, menus, text boxes) go on a page inside a plain section.
export const forPage = (block, html) => (block.size === 'small'
  ? `<section class="lib-section lib-section--tight" data-lib="section"><div class="lib-wrap">\n${html}\n</div></section>` : html);

// Hand a component to the editor: it places it when the page opens (editor-plugins/design.js picks it up).
export function handOff(path, payload) {
  const key = Math.random().toString(36).slice(2, 10);
  try {
    for (const k of Object.keys(localStorage)) if (k.startsWith(HANDOFF)) localStorage.removeItem(k);
    localStorage.setItem(HANDOFF + key, JSON.stringify({ ...payload, t: Date.now() }));
  } catch (e) { throw new Error('This browser does not allow saving the component for the editor. Use Copy HTML instead.'); }
  location.href = editorHref(path) + '?lib-add=' + key;
}
export function takeHandOff(key) {
  try {
    const raw = localStorage.getItem(HANDOFF + key);
    localStorage.removeItem(HANDOFF + key);
    const v = raw ? JSON.parse(raw) : null;
    return v && Date.now() - v.t < 10 * 60 * 1000 ? v : null;
  } catch (e) { return null; }
}

const WHERE_HEADER = [
  ['all', 'Every page: make it the site header', 'Replaces the header on every page and stays shared. Change it once and every page follows.'],
  ['replace', 'This page only: replace its header', 'The other pages keep the header they have.'],
  ['first', 'This page only: put it at the very top', 'Above everything else on the page.'],
];
const WHERE_FOOTER = [
  ['all', 'Every page: make it the site footer', 'Replaces the footer on every page and stays shared. Change it once and every page follows.'],
  ['replace-footer', 'This page only: replace its footer', 'The other pages keep the footer they have.'],
  ['end', 'This page only: add it at the end', 'Under everything else on the page.'],
];
const WHERE_SECTION = [
  ['top', 'Near the top, under the header', 'Good for heroes and announcements.'],
  ['end', 'At the end, above the footer', 'Good for calls to action, sign-ups and FAQs.'],
];

// "Add to a page": choose the page and where; opens the editor with the component placed (not saved yet).
export async function addToPage(block, { html = block.html, can = () => true } = {}) {
  const header = block.cat === 'navigation' || block.cat === 'mega-menus' || block.header;
  const footer = !header && (block.cat === 'footers' || block.footer);
  const pages = (await api('pages').catch(() => [])).filter(p => /\.html?$/i.test(p.path));
  if (!pages.length) return toast('There are no pages yet. Make one in Pages first.', 'error');
  const options = header ? WHERE_HEADER.filter(o => o[0] !== 'all' || can('pages.edit')) : footer ? WHERE_FOOTER.filter(o => o[0] !== 'all' || can('pages.edit')) : WHERE_SECTION;
  const body = h(`<div class="lt-place">
    <div class="lt-place__col"><h3 class="lt-place__h"><span>1</span> Which page?</h3>
      <input class="input" type="search" placeholder="Find a page" aria-label="Find a page" data-find>
      <div class="lt-pages" role="radiogroup" aria-label="Page"></div></div>
    <div class="lt-place__col"><h3 class="lt-place__h"><span>2</span> Where on the page?</h3>
      <div class="lt-where" role="radiogroup" aria-label="Where">${options.map(([v, t, d], i) => `<label class="lt-choice"><input type="radio" name="lt-where" value="${v}"${i ? '' : ' checked'}><span><strong>${esc(t)}</strong><small>${esc(d)}</small></span></label>`).join('')}</div>
      <p class="hint lt-place__note">The editor saves it in the page's draft; nothing goes live until you publish. Move it with the ↑ ↓ buttons there, or undo it.</p></div>
  </div>`);
  const list = body.querySelector('.lt-pages');
  const home = pages.find(p => p.path === 'index.html') || pages[0];
  const paint = q => {
    list.innerHTML = '';
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const shown = pages.filter(p => words.every(w => `${p.title} ${cleanPath(p.path)}`.toLowerCase().includes(w)));
    if (!shown.length) list.append(h('<p class="hint">No page matches.</p>'));
    for (const p of shown) {
      const row = h(`<label class="lt-page"><input type="radio" name="lt-page" value="${esc(p.path)}"><span><strong>${esc(p.title || cleanPath(p.path))}</strong><small>${esc(cleanPath(p.path))}</small></span></label>`);
      if (p.path === chosen) row.querySelector('input').checked = true;
      row.querySelector('input').onchange = () => { chosen = p.path; };
      list.append(row);
    }
  };
  let chosen = home.path;
  paint('');
  body.querySelector('[data-find]').oninput = e => paint(e.target.value);
  const where = () => body.querySelector('input[name="lt-where"]:checked').value;
  const sync = () => { const all = where() === 'all'; body.querySelector('.lt-place__col').classList.toggle('is-off', all); primary.textContent = all ? 'Put it on every page' : 'Add and open the page'; };
  body.querySelector('.lt-where').addEventListener('change', sync);
  const m = modal({ title: `Add "${block.name}" to a page`, body, size: 'wide', actions: [
    { label: 'Cancel' },
    { label: 'Add and open the page', kind: 'primary', onClick: async close => {
      const at = where();
      if (at === 'all') { close(); await (footer ? applyFooter(html) : applyHeader(html)); return; }
      handOff(chosen, { html: forPage(block, html), at, name: block.name });
      return false;
    } },
  ] });
  const primary = m.el.querySelector('.modal__foot .btn-primary');
  sync();
}

// Make a footer the shared "footer" part on every page.
export async function applyFooter(html, { part = 'footer' } = {}) {
  try {
    const plan = await api('library/footer', { method: 'POST', json: { html, part, dryRun: true, addMissing: true } });
    const by = k => plan.pages.filter(p => p.how === k);
    const shared = by('part'), own = by('footer'), none = by('added');
    const lines = [
      shared.length && `${shared.length} page${shared.length > 1 ? 's already share' : ' already shares'} a footer: it is replaced.`,
      own.length && `${own.length} page${own.length > 1 ? 's have their' : ' has its'} own footer: it is replaced.`,
      none.length && `${none.length} page${none.length > 1 ? 's have' : ' has'} no footer: it goes at the bottom.`,
    ].filter(Boolean);
    if (!await confirmBox(`Put this footer on ${plan.pages.length} page${plan.pages.length === 1 ? '' : 's'}?`,
      `${lines.join(' ')} Every page keeps an earlier version you can go back to in History.`, { ok: 'Put it on every page' })) return null;
    const r = await api('library/footer', { method: 'POST', json: { html, part, addMissing: true } });
    toast(`The footer is on ${r.changed.length} page${r.changed.length === 1 ? '' : 's'}. Publish to show it on the live site.`, 'ok');
    return r;
  } catch (err) { fail(err); return null; }
}

// Make a header the shared "header" part on every page.
export async function applyHeader(html, { part = 'header' } = {}) {
  try {
    const plan = await api('library/header', { method: 'POST', json: { html, part, dryRun: true, addMissing: true } });
    const by = k => plan.pages.filter(p => p.how === k);
    const shared = by('part'), own = by('header'), none = by('added');
    const lines = [
      shared.length && `${shared.length} page${shared.length > 1 ? 's already share' : ' already shares'} a header: it is replaced.`,
      own.length && `${own.length} page${own.length > 1 ? 's have their' : ' has its'} own header: it is replaced.`,
      none.length && `${none.length} page${none.length > 1 ? 's have' : ' has'} no header: it goes at the top.`,
    ].filter(Boolean);
    if (!await confirmBox(`Put this header on ${plan.pages.length} page${plan.pages.length === 1 ? '' : 's'}?`,
      `${lines.join(' ')} Every page keeps an earlier version you can go back to in History.`, { ok: 'Put it on every page' })) return null;
    const r = await api('library/header', { method: 'POST', json: { html, part, addMissing: true } });
    toast(`The header is on ${r.changed.length} page${r.changed.length === 1 ? '' : 's'}. Publish to show it on the live site.`, 'ok');
    return r;
  } catch (err) { fail(err); return null; }
}

// Save a component as one of the team's saved blocks (POST /api/components).
export async function saveToBlocks(name, group, html) {
  const v = await formBox('Save to my blocks', [
    { name: 'name', label: 'Name', value: name },
    { name: 'category', label: 'Group', value: group, hint: 'Blocks are grouped by this in Saved blocks and in the editor.' },
  ], { ok: 'Save', intro: 'Saved blocks can be added to any page from the editor\'s Add panel, by everyone on the team.' });
  if (!v || !v.name.trim()) return false;
  try {
    const have = await api('components').catch(() => []);
    if (have.some(c => c.name.trim().toLowerCase() === v.name.trim().toLowerCase())
      && !await confirmBox('Replace the saved block?', `There is already a saved block called "${v.name.trim()}". Pages that use it keep their copy.`, { ok: 'Replace' })) return false;
    await api('components', { method: 'POST', json: { name: v.name.trim(), category: v.category.trim() || 'Saved', html } });
    toast('Saved. It is in Saved blocks and in the editor\'s Add panel.', 'ok');
    return true;
  } catch (err) { fail(err); return false; }
}
