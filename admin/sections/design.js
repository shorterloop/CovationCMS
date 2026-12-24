// Design: the whole site's colours, fonts, buttons, links, headings and spacing, with a live preview.
// Saved as site/cms-design.css (a draft like any page change) and added to every page when it is built.
import { api, upload, esc, h, toast, fail, confirmBox, pageAddress } from '../common.js';
import { btnClasses, inputClasses, colourChoice, forgetKit, siteHead } from '../design/themekit.js';
import { colourThemes, showLook } from '../design/palettes.js';

const ICON = '<path d="M12 3a9 9 0 1 0 0 18c1.4 0 2-1 2-2 0-.6-.3-1-.6-1.4-.3-.4-.5-.8-.5-1.3 0-1 .8-1.8 1.8-1.8H17a4 4 0 0 0 4-4C21 6.4 17 3 12 3z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10" cy="7" r="1"/><circle cx="15" cy="7" r="1"/>';
const TABS = [['template', 'From your template'], ['colours', 'Colours'], ['fonts', 'Fonts'], ['buttons', 'Buttons and links'], ['type', 'Headings and spacing']];
const PRESETS = [
  ['Ocean', { brand: '#2563eb', brand2: '#06b6d4' }], ['Forest', { brand: '#15803d', brand2: '#84cc16' }], ['Sunset', { brand: '#ea580c', brand2: '#db2777' }],
  ['Grape', { brand: '#7c3aed', brand2: '#ec4899' }], ['Crimson', { brand: '#be123c', brand2: '#f97316' }], ['Ink', { brand: '#111827', brand2: '#4b5563' }],
  ['Teal', { brand: '#0f766e', brand2: '#14b8a6' }], ['Gold', { brand: '#a16207', brand2: '#eab308' }],
];
const SYSTEM = [
  ['system-ui, -apple-system, "Segoe UI", Roboto, sans-serif', 'System sans'],
  ['Charter, "Bitstream Charter", "Sitka Text", Cambria, serif', 'Transitional serif'],
  ['"Iowan Old Style", "Palatino Linotype", "URW Palladio L", P052, serif', 'Old-style serif'],
  ['"Avenir Next", Avenir, Montserrat, Corbel, source-sans-pro, sans-serif', 'Geometric sans'],
  ['ui-monospace, "Cascadia Code", Menlo, Consolas, monospace', 'Monospace'],
];
const WEIGHTS = { 100: 'Thin', 200: 'Extra light', 300: 'Light', 400: 'Regular', 500: 'Medium', 600: 'Semibold', 700: 'Bold', 800: 'Extra bold', 900: 'Black' };
const previewCss = css => css.replace(/url\((['"]?)\/(?!\/|preview\/)/g, 'url($1/preview/');

async function view(main, ctx) {
  const { header, can } = ctx;
  const editable = can('design.edit');
  header(main, 'Design', 'Colours, fonts, buttons and spacing for the whole site. Changes show in the preview at once and reach the site when you publish.',
    editable ? '<button class="btn" data-reset>Back to the theme</button> <button class="btn btn-primary" data-save disabled>Save</button>' : '');
  let data, fonts, kit, pals;
  try { [data, fonts, kit, pals] = await Promise.all([api('design/settings'), api('design/fonts'), api('design/themekit').catch(() => null), api('design/palettes').catch(() => null)]); } catch (err) { fail(err); return; }
  const tpl = role => ((kit && kit.resolved) || {})[role] || '';
  let s = data.settings, themeVars = [], look = 'light';
  const twoLooks = !!(pals && pals.dark);
  if (twoLooks && Object.keys(s.vars || {}).length) {        // changed before light and dark were apart: the same in both
    s.varsLight = { ...s.vars, ...s.varsLight }; s.varsDark = { ...s.vars, ...s.varsDark }; s.vars = {};
  }
  let saved = JSON.stringify(s);

  const tabs = h(`<div class="tabs" role="tablist">${TABS.map(([id, l]) => `<button class="tab" role="tab" data-tab="${id}">${l}</button>`).join('')}</div>`);
  const layout = h(`<div class="ds"><div class="ds__controls"></div><div class="ds__preview">
    <div class="ds__preview-bar"><select class="input grow" data-page aria-label="Page shown in the preview"></select>
      ${twoLooks ? '<div class="row" role="group" aria-label="Preview in light or dark"><button class="btn btn-sm on" data-look="light" aria-pressed="true">Light</button><button class="btn btn-sm" data-look="dark" aria-pressed="false">Dark</button></div>' : ''}
      <div class="row" role="group" aria-label="Preview width"><button class="btn btn-sm on" data-w="1280">Desktop</button><button class="btn btn-sm" data-w="820">Tablet</button><button class="btn btn-sm" data-w="390">Phone</button></div></div>
    <div class="ds__stage"><iframe class="ds__frame" title="Preview of the site with these settings"></iframe></div></div></div>`);
  main.append(tabs, layout);
  const controls = layout.querySelector('.ds__controls'), frame = layout.querySelector('iframe'), pageSel = layout.querySelector('[data-page]');
  const saveBtn = main.querySelector('[data-save]');

  // ---- preview: the drafts, with the design stylesheet swapped live
  const pages = await api('pages').catch(() => null);
  const list = (pages && (pages.pages || pages)) || [];
  // shown by address (/, /about), never by file name
  for (const p of (Array.isArray(list) ? list : []).filter(p => /\.html?$/.test(p.path || p)).slice(0, 200)) {
    const path = p.path || p, title = typeof p === 'object' && p.title;
    pageSel.add(new Option(title && pageAddress(path) !== '/' ? `${pageAddress(path)} · ${title}` : pageAddress(path) === '/' ? '/ (home page)' : pageAddress(path), path));
  }
  if (!pageSel.options.length) pageSel.add(new Option('/ (home page)', 'index.html'));
  pageSel.value = [...pageSel.options].some(o => o.value === 'index.html') ? 'index.html' : pageSel.options[0].value;
  const load = () => { frame.src = '/admin/preview/' + pageSel.value; };
  pageSel.onchange = load;
  // The page is drawn at the device's width and scaled down to fit, so Desktop shows the desktop layout.
  const stage = layout.querySelector('.ds__stage');
  let width = 1280;
  const fit = () => {
    const room = stage.clientWidth, scale = Math.min(1, room / width), tall = stage.clientHeight;
    Object.assign(frame.style, { width: width + 'px', height: Math.round(tall / scale) + 'px', transform: `scale(${scale})`,
      left: Math.max(0, (room - width * scale) / 2) + 'px' });
  };
  new ResizeObserver(fit).observe(stage);
  layout.querySelectorAll('[data-w]').forEach(b => b.onclick = () => {
    layout.querySelectorAll('[data-w]').forEach(x => x.classList.toggle('on', x === b));
    width = +b.dataset.w; fit();
  });
  let liveCss = data.css || '';
  const paint = () => {
    const d = frame.contentDocument;
    if (!d || !d.head) return;
    let st = d.getElementById('cms-design');
    if (!st) { st = d.createElement('style'); st.id = 'cms-design'; d.head.append(st); }
    st.textContent = previewCss(liveCss);
    if (twoLooks) showLook(d, pals.dark, look);
  };
  const setLook = v => {
    look = v;
    layout.querySelectorAll('[data-look]').forEach(b => { b.classList.toggle('on', b.dataset.look === v); b.setAttribute('aria-pressed', b.dataset.look === v); });
    paint();
    if (current === 'colours') show('colours');
  };
  layout.querySelectorAll('[data-look]').forEach(b => b.onclick = () => setLook(b.dataset.look));
  frame.addEventListener('load', () => { readThemeVars(); paint(); if (current === 'colours') show('colours'); });
  load();

  let timer = 0, seq = 0;
  const changed = () => {
    saveBtn && (saveBtn.disabled = JSON.stringify(s) === saved);
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const n = ++seq;
      try { const r = await api('design/css', { method: 'POST', json: { settings: s } }); if (n === seq) { liveCss = r.css; paint(); } }
      catch (err) { if (n === seq) fail(err); }
    }, 180);
  };
  const unsaved = () => !!saveBtn && saveBtn.isConnected && !saveBtn.disabled;
  addEventListener('beforeunload', e => { if (unsaved()) e.preventDefault(); });
  if (ctx.leaveGuard) ctx.leaveGuard(() => !unsaved() || confirm('You have unsaved changes to the design. Leave without saving?'));
  if (saveBtn) saveBtn.onclick = async () => {
    try {
      if (/^ai-/.test((s.palette || {}).id || '')) {          // a theme Claude made and the person uses is kept in their list
        const r = await api('design/palettes/save', { method: 'POST', json: s.palette });
        s.palette = r.palette; pals.saved = r.saved;
      }
      const r = await api('design/settings', { method: 'POST', json: { settings: s } });
      s = r.settings; saved = JSON.stringify(s); liveCss = r.css; paint(); saveBtn.disabled = true; if (current === 'colours') show('colours');
      toast('Saved. It is in the drafts now; publish to put it on the site.', 'ok');
      ctx.refreshChangeCount && ctx.refreshChangeCount();
    } catch (err) { fail(err); }
  };
  const reset = main.querySelector('[data-reset]');
  if (reset) reset.onclick = async () => {
    if (!await confirmBox('Back to the theme?', 'Every colour, font and button setting here goes back to what the theme has. Uploaded fonts stay in the list. You can still undo it in Activity.', { ok: 'Use the theme as it is', danger: true })) return;
    s = { buttons: {}, links: {}, vars: {}, palette: {} };
    try { const r = await api('design/settings', { method: 'POST', json: { settings: s } }); s = r.settings; saved = JSON.stringify(s); liveCss = r.css; paint(); show(current); toast('Back to the theme', 'ok'); }
    catch (err) { fail(err); }
  };

  // The theme's own CSS variables (colours and fonts) from the preview, so they can be changed without code.
  function readThemeVars() {
    const d = frame.contentDocument;
    if (!d) return;
    const seen = new Map(), cs = d.defaultView.getComputedStyle(d.documentElement);
    for (const sheet of d.styleSheets) {
      if (sheet.ownerNode && sheet.ownerNode.id === 'cms-design') continue;
      let rules; try { rules = sheet.cssRules; } catch (e) { continue; }
      for (const r of rules || []) {
        if (!r.style || !/(^|,)\s*(:root|html)\s*(,|$)/.test(r.selectorText || '')) continue;
        for (const prop of r.style) {
          if (!prop.startsWith('--') || prop.startsWith('--lib-') || seen.has(prop)) continue;
          const val = r.style.getPropertyValue(prop).trim();
          const kind = CSS.supports('color', val) ? 'color' : /font/i.test(prop) && /[a-z]/i.test(val) && !/\d(px|rem|em)/.test(val) ? 'font' : '';
          if (kind) seen.set(prop, { name: prop, value: val, now: cs.getPropertyValue(prop).trim(), kind });
        }
      }
    }
    themeVars = [...seen.values()];
  }

  // ---- controls
  let current = 'colours', moreOpen = false;
  const set = (path, v) => { const k = path.split('.'); let o = s; for (const x of k.slice(0, -1)) o = o[x] ||= {}; o[k.at(-1)] = v; changed(); };
  const get = path => path.split('.').reduce((o, k) => (o || {})[k], s) ?? '';
  const card = (title, intro, ...kids) => { const c = h(`<section class="card"><div class="card__head"><h2>${esc(title)}</h2></div><div class="card__body ds-fields">${intro ? `<p class="hint">${intro}</p>` : ''}</div></section>`); c.querySelector('.card__body').append(...kids.filter(Boolean)); return c; };
  const color = (label, path, hint = '', role = '') => {
    const from = role && /^#[0-9a-f]{6}$/i.test(tpl(role)) ? tpl(role) : '';
    const w = h(`<div class="ds-color"><input type="color" aria-label="${esc(label)}"><label><span>${esc(label)}</span><input class="input" type="text" placeholder="${from ? `From your template (${esc(from)})` : 'Theme'}" spellcheck="false"></label>${hint ? `<span class="hint">${esc(hint)}</span>` : ''}</div>`);
    const [pick, text] = w.querySelectorAll('input');
    const sync = () => { const v = get(path); text.value = v; pick.value = /^#[0-9a-f]{6}$/i.test(v) ? v : from || '#888888'; };
    sync();
    pick.oninput = () => { text.value = pick.value; set(path, pick.value); };
    text.onchange = () => { const v = text.value.trim(); if (v && !CSS.supports('color', v)) { toast('That is not a colour', 'error'); sync(); return; } set(path, v); sync(); };
    if (!editable) w.querySelectorAll('input').forEach(i => i.disabled = true);
    return w;
  };
  const select = (label, path, options, hint = '') => {
    const f = h(`<div class="field"><label>${esc(label)}</label><select class="input"></select>${hint ? `<span class="hint">${hint}</span>` : ''}</div>`);
    const sel = f.querySelector('select');
    for (const [v, l] of options) sel.add(new Option(l, v));
    const val = String(get(path));
    if (val && ![...sel.options].some(o => o.value === val)) sel.add(new Option(val, val));
    sel.value = val;
    sel.onchange = () => set(path, sel.value);
    sel.disabled = !editable;
    return f;
  };
  const fontOptions = () => [['', "The theme's font"], ...fonts.fonts.map(f => [f.stack, `${f.family} (${f.source === 'google' ? 'from Google Fonts' : 'uploaded'})`]), ...SYSTEM];

  function show(tab) {
    current = tab;
    tabs.querySelectorAll('.tab').forEach(t => t.classList.toggle('on', t.dataset.tab === tab));
    controls.innerHTML = '';
    history.replaceState(null, '', '/admin/design' + (tab === 'template' ? '' : '/' + tab));
    ({ template, colours, fonts: fontsTab, buttons, type })[tab]();
  }
  tabs.onclick = e => { const t = e.target.closest('[data-tab]'); if (t) show(t.dataset.tab); };

  function colours() {
    let more = controls;
    if (pals && pals.usable) {
      const themes = colourThemes({
        pals, look, twoLooks, editable, canAI: can('ai.use') && editable, card, setLook,
        get: () => s.palette || {}, isSaved: () => JSON.stringify(s) === saved, wasSaved: () => JSON.parse(saved).palette || {},
        page: () => frame.contentDocument,
        set: (p, redraw = true) => { s.palette = p; changed(); if (redraw) show('colours'); },
      });
      const d = h('<details class="ds-more"><summary>More: library blocks and single variables</summary><div class="ds__controls"></div></details>');
      d.open = moreOpen; d.ontoggle = () => { moreOpen = d.open; };
      controls.append(...themes, d);
      more = d.querySelector('.ds__controls');
    }
    const presets = h('<div class="ds-presets"></div>');
    if (kit) {
      const on = !s.brand && !s.brand2, a = tpl('accent') || '#888', a2 = tpl('link') || a;
      const b = h(`<button type="button" class="ds-preset${on ? ' on' : ''}" aria-pressed="${on}"><i style="background:linear-gradient(135deg, ${esc(a)}, ${esc(a2)})"></i>From your template</button>`);
      b.onclick = () => { s.brand = ''; s.brand2 = ''; s.onBrand = ''; changed(); show('colours'); };
      b.disabled = !editable;
      presets.append(b);
    }
    for (const [name, p] of PRESETS) {
      const b = h(`<button type="button" class="ds-preset"><i style="background:linear-gradient(135deg, ${p.brand}, ${p.brand2})"></i>${esc(name)}</button>`);
      b.onclick = () => { Object.assign(s, p); changed(); show('colours'); };
      b.disabled = !editable;
      presets.append(b);
    }
    const sw = h('<div class="ds-swatches"></div>');
    sw.append(color('Brand', 'brand', '', 'accent'), color('Second brand colour', 'brand2'), color('Text on brand', 'onBrand', '', 'onAccent'), color('Text', 'ink', '', 'text'), color('Quiet text', 'muted', '', 'muted'), color('Dark sections', 'dark'), color('Text on dark', 'onDark'));
    more.append(card('Brand colours', 'Library blocks, forms, the cookie banner and the blog use your template\'s colours. Pick a set or your own colours only to change them; empty means the template\'s.', presets, sw));

    const vars = h('<div class="ds-vars"></div>');
    const colourVars = themeVars.filter(v => v.kind === 'color');
    if (!colourVars.length) vars.append(h('<p class="hint">This theme has no colour variables to change here. Use the Style panel in the editor to change colours of one part, or Code for the theme\'s CSS.</p>'));
    const group = twoLooks ? (look === 'dark' ? 'varsDark' : 'varsLight') : 'vars';
    for (const v of colourVars) {
      const cur = (s[group] || {})[v.name] || '';
      const row = h(`<div class="ds-var${cur ? ' changed' : ''}"><span class="ds-var__sw"></span><span class="ds-var__name" title="${esc(v.name)}">${esc(v.name)}</span><input class="input" type="text" spellcheck="false" placeholder="${esc(v.value)}" aria-label="${esc(v.name)}"><input type="color" aria-label="Pick ${esc(v.name)}"></div>`);
      const [text, pick] = row.querySelectorAll('input');
      const swatch = row.querySelector('.ds-var__sw');
      const paintRow = () => { swatch.style.background = text.value || v.value; row.classList.toggle('changed', !!text.value); };
      text.value = cur; paintRow();
      try { const c = document.createElement('canvas').getContext('2d'); c.fillStyle = cur || v.now || v.value; pick.value = /^#[0-9a-f]{6}$/i.test(c.fillStyle) ? c.fillStyle : '#888888'; } catch (e) { /* keep default */ }
      const put = val => { s[group] = { ...(s[group] || {}) }; if (val) s[group][v.name] = val; else delete s[group][v.name]; changed(); paintRow(); };
      pick.oninput = () => { text.value = pick.value; put(pick.value); };
      text.onchange = () => { const val = text.value.trim(); if (val && !CSS.supports('color', val)) { toast('That is not a colour', 'error'); text.value = (s[group] || {})[v.name] || ''; return; } put(val); };
      if (!editable) [text, pick].forEach(i => i.disabled = true);
      vars.append(row);
    }
    more.append(card("The theme's colours", `${colourVars.length ? `${colourVars.length} colours the theme defines. Change one and every place that uses it follows${twoLooks ? `, in the ${look} look only` : ', dark sections included'}. Empty means the theme's value.` : ''}`, vars));
  }

  // ---- From your template: what the theme kit found, shown with the template's own CSS, and changed by picking
  function template() {
    if (!kit) { controls.append(card('From your template', 'The template could not be read. Forms, the cookie banner and the blog use the CMS look.')); return; }
    const det = kit.detected || {}, over = JSON.parse(JSON.stringify(kit.overrides || {}));
    const frame2 = h('<iframe class="ds-tk__frame" title="Your template\'s buttons, fields, headings and colours"></iframe>');
    const live = h('<div class="ds-tk__live hint"></div>');
    controls.append(card('What your template uses', 'Forms, the cookie banner, the blog, FAQs and library blocks wear these, so they look like the rest of the site. Found in the template\'s pages and CSS; the sample below uses the template\'s own stylesheets.', frame2, live));
    const sampleHtml = k => {
      const b = btnClasses(k, 'primary'), b2 = btnClasses(k, 'secondary'), field = (k.input || {}).field || '', form = (k.input || {}).form || '';
      const h2 = (k.heading || {}).h2 || '';
      const c = (cls, extra = '') => (cls || extra) ? ` class="${esc([cls, extra].filter(Boolean).join(' '))}"` : '';
      return `<div class="tk-sample"><div class="tk-row"><a href="#"${c(b)}>Main button</a><a href="#"${c(b2)}>Second button</a>
        <a href="#"${c(btnClasses(k, 'primary', 'sm'))}>Small</a><a href="#"${c(btnClasses(k, 'primary', 'lg'))}>Large</a></div>
        <form${c(form)} onsubmit="return false"><div${c(field)}><label for="tk-e">Your email</label><input id="tk-e"${c(inputClasses(k, 'input'))} type="email" placeholder="name@example.com"></div>
        <div${c(field)}><label for="tk-s">Topic</label><select id="tk-s"${c(inputClasses(k, 'select'))}><option>A question</option></select></div>
        <div${c(field)}><label for="tk-m">Message</label><textarea id="tk-m"${c(inputClasses(k, 'textarea'))} rows="2">Hello</textarea></div>
        <div class="tk-row"><button type="submit"${c(b)}>Send</button></div></form>
        <h2${c(h2)}>A heading in your template's style</h2><p>Body text in the template's font, with <a href="#">a link</a>.</p></div>`;
    };
    const drawSample = async () => {
      const siteCssHead = await siteHead(api);
      frame2.onload = () => {
        const d = frame2.contentDocument, cs = d && d.defaultView.getComputedStyle(d.body);
        if (!cs) return;
        const v = n => cs.getPropertyValue(n).trim();
        live.textContent = `Text font: ${v('--cms-font') || 'the page font'} · Headings: ${v('--cms-heading-font') || 'the page font'} · Button corners: ${v('--cms-radius') || 'square'}`;
      };
      frame2.srcdoc = `<!doctype html><html><head><meta charset="utf-8"><base href="/admin/preview/"><style data-cms-theme>${kit.bridge || ''}</style>${siteCssHead}
        <style>html,body{min-height:0!important;height:auto!important}body{margin:0!important;padding:20px!important}.tk-row{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:0 0 18px}.tk-sample form{display:grid;gap:12px;max-width:420px;margin:0 0 18px}.tk-sample form>div{display:grid;gap:4px}</style></head><body>${sampleHtml(kit)}</body></html>`;
    };
    drawSample();

    // colours: the template's, or your own
    const cols = h('<div class="fx-tcs"></div>');
    for (const [role, label] of [['accent', 'Buttons and accents'], ['onAccent', 'Text on buttons'], ['text', 'Text'], ['bg', 'Background'], ['muted', 'Quiet text'], ['border', 'Lines and borders'], ['link', 'Links']]) {
      const cur = (over.colors || {})[role] || '';
      cols.append(colourChoice({ h, label, value: /^#[0-9a-f]{6}$/i.test(cur) ? cur : '', kit: { colors: det.colors || {}, resolved: kit.resolved }, role, fallback: '#445dad', disabled: !editable,
        onChange: v => { over.colors = { ...(over.colors || {}) }; if (v) over.colors[role] = v; else delete over.colors[role]; } }));
    }
    // classes
    const pick = (label, group, key, options, hint = '') => {
      const f = h(`<div class="field"><label>${esc(label)}</label><select class="input"></select>${hint ? `<span class="hint">${hint}</span>` : ''}</div>`);
      const sel = f.querySelector('select');
      const found = (det[group] || {})[key];
      sel.add(new Option(found ? `Found: ${found}` : found === null || found === '' || found === undefined ? 'Found: nothing, the CMS look' : 'Found', ''));
      for (const [v, l] of options) if (v && v !== found) sel.add(new Option(l, v));
      sel.add(new Option('The CMS look (no template class)', 'none'));
      const cur = (over[group] || {})[key] || '';
      if (cur && ![...sel.options].some(o => o.value === cur)) sel.add(new Option(cur, cur));
      sel.value = cur;
      sel.disabled = !editable;
      sel.onchange = () => { over[group] = { ...(over[group] || {}) }; if (sel.value) over[group][key] = sel.value; else delete over[group][key]; };
      return f;
    };
    const text = (label, group, key, hint = '') => {
      const f = h(`<div class="field"><label>${esc(label)}</label><input class="input mono" spellcheck="false">${hint ? `<span class="hint">${hint}</span>` : ''}</div>`);
      const i = f.querySelector('input');
      i.placeholder = (det[group] || {})[key] ? `Found: ${(det[group] || {})[key]}` : 'None found';
      i.value = (over[group] || {})[key] || '';
      i.disabled = !editable;
      i.onchange = () => { over[group] = { ...(over[group] || {}) }; const v = i.value.trim(); if (v) over[group][key] = v; else delete over[group][key]; };
      return f;
    };
    const btnOpts = ((kit.buttons || {}).found || []).map(b => [b.classes, `${b.classes}${b.sample ? ` (“${b.sample}”)` : ''}`]);
    const fieldOpts = ((kit.input || {}).found || []).map(c => [c, c]);
    const headOpts = (kit.headingFound || []).map(c => [c, c]);
    const fontOpts = [...fonts.fonts.map(f => [f.stack, `${f.family}`]), ...SYSTEM];
    const fontPick = (label, key) => {
      const f = h(`<div class="field"><label>${esc(label)}</label><select class="input"></select></div>`);
      const sel = f.querySelector('select');
      sel.add(new Option(`Found: ${(det.fonts || {})[key] || 'the page font'}`, ''));
      for (const [v, l] of fontOpts) sel.add(new Option(l, v));
      const cur = (over.fonts || {})[key] || '';
      if (cur && ![...sel.options].some(o => o.value === cur)) sel.add(new Option(cur, cur));
      sel.value = cur; sel.disabled = !editable;
      sel.onchange = () => { over.fonts = { ...(over.fonts || {}) }; if (sel.value) over.fonts[key] = sel.value; else delete over.fonts[key]; };
      return f;
    };
    const grid = h('<div class="ds-tk__grid"></div>');
    grid.append(pick('Main button', 'buttons', 'primary', btnOpts), pick('Second button', 'buttons', 'secondary', btnOpts),
      text('Extra class for small buttons', 'buttons', 'small'), text('Extra class for large buttons', 'buttons', 'large'),
      pick('Text fields', 'input', 'class', fieldOpts), text('Box around a label and its field', 'input', 'field'),
      pick('Big headings', 'heading', 'h1', headOpts), pick('Section headings', 'heading', 'h2', headOpts),
      fontPick('Text font', 'body'), fontPick('Heading font', 'heading'));
    const foot = h(`<div class="row">${editable ? '<button class="btn btn-primary" data-tk-save>Save</button> <button class="btn" data-tk-reset>Back to what was found</button>' : ''}</div>`);
    const after = async r => {
      kit = r; forgetKit(); toast('Saved. Publish to put it on the site.', 'ok');
      load(); show('template');
    };
    if (editable) {
      foot.querySelector('[data-tk-save]').onclick = async () => { try { after(await api('design/themekit', { method: 'POST', json: over })); } catch (err) { fail(err); } };
      foot.querySelector('[data-tk-reset]').onclick = async () => { try { after(await api('design/themekit', { method: 'POST', json: {} })); } catch (err) { fail(err); } };
    }
    controls.append(card('Colours', 'Your template\'s colours, read from its CSS. Pick your own only to change them for our parts (forms, banner, blog, library blocks).', cols));
    controls.append(card('Change what is used', 'Pick another of the template\'s own classes when the one found is not right, or the CMS look to use none.', grid, foot));
  }

  function fontsTab() {
    // roles
    const roles = h('<div class="ds-roles"></div>');
    for (const [path, label] of [['fontBody', 'Body text'], ['fontHeading', 'Headings'], ['fontButtons', 'Buttons'], ['fontNav', 'Menu']]) {
      const f = select(label, path, fontOptions());
      const lab = h(`<span class="dz-label">${esc(label)}</span>`);
      f.querySelector('label').remove();
      roles.append(lab, f);
    }
    const sample = h('<div class="ds-sample">The quick brown fox jumps over the lazy dog</div>');
    sample.style.fontFamily = s.fontHeading || s.fontBody || '';
    controls.append(card('Where fonts are used', 'Each font is a file in the site (in <code>fonts/</code>), so pages never ask Google or anyone else for it. Only the body text font is preloaded.', roles, sample));
    controls.querySelectorAll('.ds-roles select').forEach(sel => sel.addEventListener('change', () => { sample.style.fontFamily = s.fontHeading || s.fontBody || ''; }));

    // the site's fonts
    const listBox = h('<div class="ds-fonts"></div>');
    const faces = document.getElementById('ds-faces') || document.head.appendChild(Object.assign(document.createElement('style'), { id: 'ds-faces' }));
    faces.textContent = fonts.fonts.flatMap(f => f.files.map(x => `@font-face{font-family:"ds ${f.family.replace(/"/g, '')}";src:url("/admin/preview${x.url}");font-weight:${x.weight};font-style:${x.style || 'normal'};font-display:swap}`)).join('\n');
    if (!fonts.fonts.length) listBox.append(h('<p class="hint">No fonts added yet. The site uses the theme\'s fonts.</p>'));
    for (const f of fonts.fonts) {
      const weights = [...new Set(f.files.map(x => x.weight))].join(', ');
      const row = h(`<div class="ds-font"><div class="ds-font__name" style="font-family:'ds ${esc(f.family)}', ${esc(f.stack)}">${esc(f.family)}</div>
        <div class="ds-font__meta">${f.source === 'google' ? 'From Google Fonts, copied into the site' : 'Uploaded'} · weights ${esc(weights)}${f.files.some(x => x.style === 'italic') ? ' · italic' : ''} · ${f.files.length} file${f.files.length === 1 ? '' : 's'}</div>
        <div class="row">${editable ? '<button class="btn btn-sm btn-danger" data-del>Remove</button>' : ''}</div></div>`);
      const del = row.querySelector('[data-del]');
      if (del) del.onclick = async () => {
        if (!await confirmBox(`Remove ${f.family}?`, 'Its files move to the trash. Text that used it goes back to the theme\'s font.', { ok: 'Remove', danger: true })) return;
        try { fonts = await api('design/fonts/delete', { method: 'POST', json: { id: f.id } }); await refresh(); toast('Removed', 'ok'); } catch (err) { fail(err); }
      };
      listBox.append(row);
    }
    controls.append(card("The site's fonts", '', listBox));
    if (!editable) return;

    // from Google Fonts
    const g = h(`<div class="ds-fields"><div class="ds-google"><div class="field"><label for="ds-g">Font</label><select class="input" id="ds-g"></select></div>
      <button class="btn btn-primary" data-get>Add to the site</button></div>
      <fieldset class="field"><legend class="dz-label">Weights</legend><div class="ds-weights"></div></fieldset>
      <label class="check"><input type="checkbox" data-italic> Italic too</label>
      <p class="hint" data-gnote>The files are downloaded once to this server and published with the site.</p></div>`);
    const sel = g.querySelector('select'), wbox = g.querySelector('.ds-weights');
    const kinds = { 'sans-serif': 'Sans serif', serif: 'Serif', display: 'Display', monospace: 'Monospace', handwriting: 'Handwriting' };
    for (const [k, l] of Object.entries(kinds)) {
      const og = document.createElement('optgroup'); og.label = l;
      for (const f of fonts.google.filter(x => x.kind === k)) og.append(new Option(f.family + (f.added ? ' (added)' : ''), f.family));
      sel.append(og);
    }
    const drawWeights = () => {
      const f = fonts.google.find(x => x.family === sel.value);
      wbox.innerHTML = f.weights.map(w => `<label class="check"><input type="checkbox" value="${w}"${[400, 700].includes(w) || f.weights.length === 1 ? ' checked' : ''}> ${w} ${WEIGHTS[w] || ''}</label>`).join('');
    };
    sel.onchange = drawWeights; drawWeights();
    g.querySelector('[data-get]').onclick = async e => {
      const btn = e.currentTarget, note = g.querySelector('[data-gnote]');
      const weights = [...wbox.querySelectorAll('input:checked')].map(i => +i.value);
      if (!weights.length) { toast('Tick at least one weight', 'error'); return; }
      btn.disabled = true; note.textContent = `Downloading ${sel.value}…`;
      try {
        fonts = await api('design/fonts/google', { method: 'POST', json: { family: sel.value, weights, italic: g.querySelector('[data-italic]').checked } });
        toast(`${sel.value} is in the site now. Choose where it is used above.`, 'ok');
        await refresh();
      } catch (err) { note.textContent = err.message; note.classList.add('error'); btn.disabled = false; }
    };
    controls.append(card('Add from Google Fonts', '', g));

    // upload
    const u = h(`<form class="ds-fields"><div class="field"><label for="ds-uf">Font file</label><input id="ds-uf" type="file" accept=".woff2,.woff,.ttf,.otf" required><span class="hint">.woff2 is smallest and best. .woff, .ttf and .otf work too.</span></div>
      <div class="field"><label for="ds-un">Font name</label><input class="input" id="ds-un" name="family" required placeholder="Brand Sans" maxlength="60"></div>
      <div class="row"><div class="field grow"><label for="ds-uw">Weight</label><select class="input" id="ds-uw" name="weight">${Object.entries(WEIGHTS).map(([w, l]) => `<option value="${w}"${w === '400' ? ' selected' : ''}>${w} ${l}</option>`).join('')}<option value="100 900">Variable (100 to 900)</option></select></div>
      <div class="field grow"><label for="ds-us">Style</label><select class="input" id="ds-us" name="style"><option value="normal">Upright</option><option value="italic">Italic</option></select></div>
      <div class="field grow"><label for="ds-uk">Kind</label><select class="input" id="ds-uk" name="kind">${Object.entries(kinds).map(([k, l]) => `<option value="${k}">${l}</option>`).join('')}</select></div></div>
      <div><button class="btn btn-primary">Upload</button></div><p class="hint">Upload each weight as its own file under the same font name. Only upload fonts you have a licence to use on the web.</p></form>`);
    u.querySelector('#ds-uf').onchange = e => { const f = e.target.files[0]; if (f && !u.family.value) u.family.value = f.name.replace(/\.[^.]+$/, '').replace(/[-_](regular|bold|italic|light|medium|semibold|black|thin|\d{3}|variable|vf).*$/i, '').replace(/[-_]+/g, ' ').trim(); };
    u.onsubmit = async e => {
      e.preventDefault();
      const file = u.querySelector('#ds-uf').files[0];
      if (!file) return;
      const q = new URLSearchParams({ family: u.family.value.trim(), weight: u.weight.value, style: u.style.value, kind: u.kind.value, name: file.name });
      try { fonts = await upload('design/fonts/upload?' + q, file); toast('Uploaded', 'ok'); await refresh(); } catch (err) { fail(err); }
    };
    controls.append(card('Upload a font', '', u));
  }
  // After a font is added or removed: keep unsaved changes, drop font choices whose font is gone.
  async function refresh() {
    const d = await api('design/settings');
    const ok = new Set(['', ...fonts.fonts.map(f => f.stack), ...SYSTEM.map(x => x[0])]);
    for (const k of ['fontBody', 'fontHeading', 'fontButtons', 'fontNav']) if (!ok.has(s[k] || '')) s[k] = '';
    saved = JSON.stringify(d.settings);
    changed(); show('fonts');
  }

  function buttons() {
    const styles = [['', 'From your template', kit ? `background:${tpl('accent')};color:${tpl('onAccent')};border-color:${tpl('accent')}` : ''], ['filled', 'Filled', 'background:var(--brand);color:#fff'], ['outline', 'Outline', 'border-color:var(--brand);color:var(--brand-text)'],
      ['ghost', 'Text only', 'color:var(--brand-text)'], ['gradient', 'Gradient', 'background:linear-gradient(120deg,var(--brand),#8b5cf6);color:#fff'], ['soft', 'Soft', 'background:var(--brand-tint);color:var(--brand-text)']];
    const grid = h('<div class="ds-buttons" role="radiogroup" aria-label="Button style"></div>');
    const radius = { square: '0', rounded: '8px', pill: '999px' }[s.buttons.shape] || '6px';
    for (const [v, l, css] of styles) {
      const b = h(`<button type="button" class="ds-btnopt${(s.buttons.style || '') === v ? ' on' : ''}" role="radio" aria-checked="${(s.buttons.style || '') === v}"><b style="${css};border-radius:${!v && !s.buttons.shape && kit ? esc(tpl('radius') || '6px') : radius}">Button</b>${esc(l)}</button>`);
      b.onclick = () => { set('buttons.style', v); show('buttons'); };
      b.disabled = !editable;
      grid.append(b);
    }
    controls.append(card('Buttons', 'How buttons look. Library blocks always follow this; tick the box below to apply it to the theme\'s own buttons too.', grid,
      select('Shape', 'buttons.shape', [['', 'Theme'], ['square', 'Square corners'], ['rounded', 'Rounded'], ['pill', 'Pill']]),
      select('Size', 'buttons.size', [['', 'Theme'], ['sm', 'Small'], ['md', 'Medium'], ['lg', 'Large']]),
      select('On hover', 'buttons.hover', [['', 'Theme'], ['lift', 'Lift up'], ['glow', 'Glow'], ['darken', 'Darken'], ['underline', 'Underline'], ['none', 'Nothing']])));
    const apply = h(`<div class="ds-fields"><label class="check"><input type="checkbox"${s.buttons.applyTheme ? ' checked' : ''}${editable ? '' : ' disabled'}> Apply to the theme's buttons too</label>
      <div class="field"><label for="ds-bsel">Which elements are buttons</label><input class="input mono" id="ds-bsel" spellcheck="false"${editable ? '' : ' disabled'}><span class="hint">CSS selectors, separated by commas. The default finds most themes' buttons.</span></div></div>`);
    apply.querySelector('input[type=checkbox]').onchange = e => { set('buttons.applyTheme', e.target.checked); };
    const selIn = apply.querySelector('#ds-bsel');
    selIn.value = s.buttons.selector || data.buttonSelector;
    selIn.onchange = () => set('buttons.selector', selIn.value.trim() || data.buttonSelector);
    controls.lastElementChild.querySelector('.card__body').append(apply);
    controls.append(card('Links in text', 'Links inside paragraphs (not menus or buttons).',
      color('Link colour', 'links.color'),
      select('Underline', 'links.underline', [['', 'Theme'], ['always', 'Always'], ['hover', 'On hover'], ['never', 'Never']])));
  }

  function type() {
    controls.append(card('Headings', '',
      select('Size', 'headingScale', [['', 'Theme'], ['compact', 'Compact'], ['normal', 'Normal'], ['large', 'Large'], ['huge', 'Huge']]),
      select('Weight', 'headingWeight', [['', 'Theme'], ...[400, 500, 600, 700, 800, 900].map(w => [String(w), `${w} ${WEIGHTS[w]}`])]),
      select('Letter spacing', 'headingTracking', [['', 'Theme'], ['tight', 'Tight'], ['normal', 'Normal'], ['wide', 'Wide']])));
    controls.append(card('Spacing and shape', 'For library blocks: the space between sections, how wide the content gets, and how round cards are.',
      select('Space between sections', 'spacing', [['', 'Theme'], ['compact', 'Compact'], ['comfortable', 'Comfortable'], ['airy', 'Airy']]),
      select('Content width', 'container', [['0', 'Theme'], ['960', '960 px'], ['1080', '1080 px'], ['1160', '1160 px'], ['1280', '1280 px'], ['1440', '1440 px']]),
      select('Corners', 'radius', [['', 'Theme'], ['0', 'Square'], ['4', 'Slight'], ['8', 'Round'], ['12', 'Rounder'], ['16', 'Very round'], ['24', 'Soft']])));
    const dark = card('Dark sections', 'Library sections set to dark use these colours.', color('Background', 'dark'), color('Text', 'onDark'));
    controls.append(dark);
  }

  const q = new URLSearchParams(location.search);
  const want = location.pathname.split('/')[3] || q.get('tab');
  show(TABS.some(t => t[0] === want) ? want : 'template');
}

export default [{ id: 'design', label: 'Design', icon: ICON, group: 'Site', order: 15, perm: 'design.view', view }];
