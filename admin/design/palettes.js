// Colour themes in Design > Colours: ready-made ones, the person's own and ones Claude makes, each a light and a dark look.
// Picking one draws it in the preview; nothing is kept until Save. The colours themselves are worked out on the server
// (features/_palettes.py); this file only shows and edits {id, name, light: {role: hex}, dark: {role: hex}}.
import { api, esc, h, toast, fail, confirmBox } from '../common.js';

let made = [], ask = '', busy = false, cost = null;             // Claude's themes stay on the screen until the page is left

// ---- light or dark in the preview, the way the site itself switches (an attribute, a class or the visitor's device)
const DARK_MEDIA = /prefers-color-scheme\s*:\s*dark/;
const mediaWas = new WeakMap();
export function showLook(d, sel, look) {
  const dark = look === 'dark';
  if (sel === '@media') {
    const walk = rules => { for (const r of rules || []) {
      if (r.media && (mediaWas.has(r) || DARK_MEDIA.test(r.media.mediaText))) {
        if (!mediaWas.has(r)) mediaWas.set(r, r.media.mediaText);
        r.media.mediaText = dark ? 'all' : 'not all';
      }
      if (r.cssRules) walk(r.cssRules);
    } };
    for (const s of d.styleSheets) { try { walk(s.cssRules); } catch (e) { /* another site's stylesheet */ } }
    return;
  }
  const el = /^body/.test(sel) ? d.body : d.documentElement;
  const attr = sel.match(/\[(data-[\w-]+)/), cls = sel.match(/\.([\w-]+)$/);
  if (attr) el.setAttribute(attr[1], look);
  else if (cls) { el.classList.toggle(cls[1], dark); el.classList.toggle(cls[1].replace('dark', 'light'), !dark); }
}

// ---- how well text reads (WCAG contrast)
const lum = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4)
  .reduce((t, x, i) => t + x * [.2126, .7152, .0722][i], 0);
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
const READS_ON = { heading: ['page', 'section', 'card', 'soft'], body: ['page', 'section', 'card', 'soft'], quiet: ['page', 'section', 'card', 'soft'],
  link: ['page', 'section', 'card'], onBrand: ['brandFill'], good: ['goodBg'], warn: ['warnBg'], danger: ['dangerBg'] };

export function colourThemes({ pals, look, twoLooks, editable, canAI, card, setLook, get, set, isSaved, wasSaved }) {
  const cur = pals.current, picked = get();
  const full = (p, t) => ({ ...cur[t], ...((p || {})[t] || {}) });
  const same = p => ['light', 'dark'].every(t => JSON.stringify(full(p, t)) === JSON.stringify(full(picked, t)));
  const labels = Object.fromEntries(pals.roles.map(r => [r.id, r.label]));

  // ---- the themes
  const half = c => `<span class="ct__half" style="background:${c.page};color:${c.heading}"><b>Aa</b><i style="background:${c.brandFill}"></i><i style="background:${c.link}"></i><i style="background:${c.accent || c.brandTint || c.soft || c.page}"></i></span>`;
  const tile = (p, { own = false, why = '' } = {}) => {
    const on = same(p);
    const w = h(`<div class="ct${on ? ' on' : ''}"><button type="button" class="ct__pick" aria-pressed="${on}"${why ? ` title="${esc(why)}"` : ''}>
      <span class="ct__look">${half(full(p, 'light'))}${twoLooks ? half(full(p, 'dark')) : ''}</span><span class="ct__name">${esc(p.name)}</span></button>
      ${own && editable ? `<button type="button" class="ct__x" aria-label="Remove ${esc(p.name)}">×</button>` : ''}</div>`);
    const b = w.querySelector('.ct__pick');
    b.disabled = !editable;
    b.onclick = () => set(p.id ? { id: p.id, name: p.name, light: { ...p.light }, dark: { ...p.dark } } : {});
    const x = w.querySelector('.ct__x');
    if (x) x.onclick = async () => {
      if (!await confirmBox('Remove this colour theme?', `“${p.name}” leaves your list. The site keeps its colours.`, { ok: 'Remove', danger: true })) return;
      try { pals.saved = (await api('design/palettes/delete', { method: 'POST', json: { id: p.id } })).saved; set(get()); } catch (err) { fail(err); }
    };
    return w;
  };
  const grid = (...tiles) => { const g = h('<div class="cts"></div>'); g.append(...tiles); return g; };
  const title = t => h(`<h3 class="ct__title">${esc(t)}</h3>`);
  const name = { light: {}, dark: {} };
  const parts = [grid(tile({ ...name, id: '', name: 'Your site’s colours' }), ...pals.ready.map(p => tile(p)))];
  if (pals.saved.length) parts.push(title('Kept by you'), grid(...pals.saved.map(p => tile(p, { own: true }))));

  // ---- Claude
  const box = h(`<form class="ct-ai"><label for="ct-ask">Make a theme with AI</label>
    <textarea id="ct-ask" class="input" rows="2" maxlength="1500" placeholder="For example: calm and confident, deep green with warm paper backgrounds"></textarea>
    <div class="row"><button class="btn btn-primary btn-sm" type="submit">Make 3 themes</button>
      ${picked.id || Object.keys(picked.light || {}).length ? '<label class="ct-ai__base"><input type="checkbox"> Start from the theme on screen</label>' : ''}<span class="hint" role="status"></span></div></form>`);
  const area = box.querySelector('textarea'), go = box.querySelector('[type=submit]'), say = box.querySelector('[role=status]'), base = box.querySelector('input');
  area.value = ask;
  area.oninput = () => { ask = area.value; };
  const waiting = () => { go.disabled = busy; go.textContent = busy ? 'Making themes…' : made.length ? 'Make 3 more' : 'Make 3 themes'; };
  waiting();
  if (cost && !busy) say.textContent = `Cost about $${cost < .01 ? cost.toFixed(3) : cost.toFixed(2)}`;
  box.onsubmit = async e => {
    e.preventDefault();
    if (busy) return;
    if (!ask.trim()) { toast('Describe the theme you want first', 'error'); area.focus(); return; }
    busy = true; waiting(); say.textContent = 'This can take half a minute.';
    try {
      const r = await api('design/palettes/ai', { method: 'POST', json: { ask, ...(base && base.checked ? { base: { ...get(), light: full(get(), 'light'), dark: full(get(), 'dark') } } : {}) } });
      made = [...r.themes, ...made].slice(0, 12); cost = r.cost; busy = false;
      if (box.isConnected) { const p = r.themes[0]; set({ id: p.id, name: p.name, light: p.light, dark: p.dark }); }
    } catch (err) { busy = false; waiting(); say.textContent = ''; fail(err); }
  };
  const fresh = made.filter(p => !pals.saved.some(x => x.name === p.name && JSON.stringify(x.light) === JSON.stringify(p.light)));
  const extra = canAI ? [box] : [];
  if (canAI && fresh.length) extra.push(title('Made by AI'), grid(...fresh.map(p => tile(p, { why: p.why }))));
  const shown = fresh.find(p => p.id === picked.id);
  if (shown) extra.push(h(`<p class="hint">${esc(shown.why)}${shown.adjusted ? ` ${shown.adjusted} colour${shown.adjusted === 1 ? ' was' : 's were'} made lighter or darker so text is easy to read.` : ''}</p>`));

  const before = wasSaved(), dirty = JSON.stringify(before) !== JSON.stringify(picked);
  const strip = dirty && !isSaved() ? h(`<div class="ct-strip"><span>Previewing <b>${esc(picked.name || 'your site’s colours')}</b>. Press Save to use it.</span><button type="button" class="btn btn-sm">Go back</button></div>`) : null;
  if (strip) strip.querySelector('button').onclick = () => set(before);

  // ---- the colours of the theme, for one look at a time
  const now = full(picked, look), changedRoles = (picked[look] || {});
  const rows = h('<div class="ct-rows"></div>');
  const put = (role, v) => {
    const p = get(), side = { ...(p[look] || {}) };
    if (v && v !== cur[look][role]) side[role] = v; else delete side[role];
    const own = /^own-/.test(p.id || '');
    const next = { id: own ? p.id : 'custom', name: p.name && p.name !== 'Custom' ? (own || / \(changed\)$/.test(p.name) ? p.name : `${p.name} (changed)`) : 'Custom', light: { ...(p.light || {}) }, dark: { ...(p.dark || {}) }, [look]: side };
    const empty = !Object.keys(next.light).length && !Object.keys(next.dark).length;
    set(empty ? {} : next, false);
  };
  const warnings = () => {
    const c = full(get(), look);
    for (const row of rows.querySelectorAll('[data-role]')) {
      const role = row.dataset.role, bad = (READS_ON[role] || []).filter(b => c[b] && c[role] && ratio(c[role], c[b]) < 4.5);
      row.querySelector('.ct-row__warn').textContent = bad.length ? `Hard to read on ${labels[bad[0]].toLowerCase()} (${ratio(c[role], c[bad[0]]).toFixed(1)} to 1; 4.5 is the least)` : '';
    }
  };
  let group = '';
  for (const r of pals.roles) {
    if (!cur[look][r.id]) continue;
    if (r.group !== group) { group = r.group; rows.append(title(group)); }
    const row = h(`<div class="ct-row" data-role="${r.id}"><input type="color" aria-label="${esc(r.label)}, ${look}" value="${now[r.id]}"><span class="ct-row__name">${esc(r.label)}${r.hint ? `<small>${esc(r.hint)}</small>` : ''}</span>
      <input class="input" type="text" spellcheck="false" maxlength="7" aria-label="${esc(r.label)}, ${look}, as a code" value="${now[r.id]}"><button type="button" class="ct-row__undo" aria-label="${esc(r.label)}: back to the site’s own" title="Back to the site’s own"${changedRoles[r.id] ? '' : ' hidden'}>↺</button><small class="ct-row__warn" role="status"></small></div>`);
    const [pick, text] = row.querySelectorAll('input'), undo = row.querySelector('.ct-row__undo');
    const use = v => { pick.value = text.value = v; undo.hidden = v === cur[look][r.id]; put(r.id, v); warnings(); };
    pick.oninput = () => use(pick.value);
    text.onchange = () => { let v = text.value.trim().toLowerCase(); if (!v.startsWith('#')) v = '#' + v; if (/^#[0-9a-f]{3}$/.test(v)) v = '#' + [...v.slice(1)].map(c => c + c).join('');
      if (/^#[0-9a-f]{6}$/.test(v)) use(v); else { toast('Write a colour like #1a2b3c', 'error'); text.value = pick.value; } };
    undo.onclick = () => use(cur[look][r.id]);
    if (!editable) row.querySelectorAll('input, button').forEach(x => { x.disabled = true; });
    rows.append(row);
  }
  warnings();
  const looks = twoLooks ? h(`<div class="ct-looks" role="group" aria-label="Which look to change"><button type="button" class="btn btn-sm${look === 'light' ? ' on' : ''}" aria-pressed="${look === 'light'}">Light</button><button type="button" class="btn btn-sm${look === 'dark' ? ' on' : ''}" aria-pressed="${look === 'dark'}">Dark</button></div>`) : null;
  if (looks) looks.querySelectorAll('button').forEach((b, i) => { b.onclick = () => setLook(i ? 'dark' : 'light'); });
  const keep = editable ? h('<form class="ct-keep"><input class="input" aria-label="Name for this theme" placeholder="Name this theme" maxlength="60"><button class="btn btn-sm" type="submit">Keep in my themes</button></form>') : null;
  if (keep) keep.onsubmit = async e => {
    e.preventDefault();
    const n = keep.querySelector('input').value.trim();
    if (!n) { toast('Give the theme a name', 'error'); return; }
    try {
      const r = await api('design/palettes/save', { method: 'POST', json: { ...get(), id: '', name: n, light: full(get(), 'light'), dark: twoLooks ? full(get(), 'dark') : {} } });
      pals.saved = r.saved; set(r.palette); toast(`${n} is in your themes`, 'ok');
    } catch (err) { fail(err); }
  };
  return [
    card('Colour themes', 'Pick one to see it in the preview. Nothing changes on the site until you save and publish.', strip, ...parts, ...extra),
    card('Colours of this theme', twoLooks ? 'Light and dark are set apart: changing one leaves the other as it is.' : 'Change one and everything that uses it follows.', looks, rows, keep),
  ];
}
