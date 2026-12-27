// Text formatting in the page editor, like a site builder's text toolbar. While text on the page is being edited a
// toolbar floats over it: paragraph or heading, font, size, bold, italic, underline, strikethrough, text colour,
// highlight, link, alignment, lists and clear formatting. It shows what the selected words look like now (their
// colour, font and size) and offers the theme's own colours, fonts and sizes first.
//
// The HTML stays clean: <strong>, <em>, <u>, <s>, <a>, and one <span style="…"> per run of words that share a look,
// with a theme colour written as its CSS variable (style="color:var(--brand)"). Spans are merged and never nested.
// Every change goes through api.editText, so undo, redo and saving work as for typing.
import { esc, pageAddress } from '../common.js';
import { FACT, lockFacts, pickFact } from '../facts.js';

const ID = 'data-cms-e';
const BLOCK_SEL = 'address, article, aside, blockquote, dd, details, div, dl, dt, fieldset, figcaption, figure, footer, form, h1, h2, h3, h4, h5, h6, header, hr, li, main, nav, ol, p, pre, section, summary, table, tbody, td, tfoot, th, thead, tr, ul';
const BLOCK_TAGS = new Set(BLOCK_SEL.toUpperCase().split(/,\s*/));
const ATOM_TAGS = /^(BR|IMG|INPUT|WBR|VIDEO|AUDIO|IFRAME|PICTURE|CANVAS|OBJECT|SELECT|TEXTAREA|BUTTON|MATH|SVG)$/i;
const SEMANTIC = { STRONG: 'strong', B: 'strong', EM: 'em', I: 'em', U: 'u', S: 's', STRIKE: 's', DEL: 's' };
const SEM_ORDER = { strong: 1, em: 2, u: 3, s: 4 };
const TYPES = [['p', 'Paragraph'], ['h1', 'Heading 1'], ['h2', 'Heading 2'], ['h3', 'Heading 3'], ['h4', 'Heading 4'], ['h5', 'Heading 5'], ['h6', 'Heading 6']];
const SAFE_FONTS = [
  ['system-ui, sans-serif', 'System'], ['Arial, Helvetica, sans-serif', 'Arial'], ['Verdana, Geneva, sans-serif', 'Verdana'],
  ['"Trebuchet MS", sans-serif', 'Trebuchet MS'], ['Georgia, serif', 'Georgia'], ['"Times New Roman", Times, serif', 'Times New Roman'],
  ['"Courier New", Courier, monospace', 'Courier New'],
];
const RECENT_KEY = 'cms-recent-colours:/admin';

const svg = path => `<svg viewBox="0 0 24 24" aria-hidden="true">${path}</svg>`;
const I = {
  chev: svg('<path d="m6 9 6 6 6-6"/>'), minus: svg('<path d="M6 12h12"/>'), plus: svg('<path d="M12 6v12M6 12h12"/>'),
  colour: svg('<path d="m6 17 6-13 6 13M8.5 12h7"/>'), marker: svg('<path d="m9 11-5 5v3h3l5-5"/><path d="m14 6 4 4-6 6-4-4 6-6Z"/>'),
  link: svg('<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>'),
  fact: svg('<path d="M9 4H8a3 3 0 0 0-3 3v2a3 3 0 0 1-2 3 3 3 0 0 1 2 3v2a3 3 0 0 0 3 3h1M15 4h1a3 3 0 0 1 3 3v2a3 3 0 0 0 2 3 3 3 0 0 0-2 3v2a3 3 0 0 1-3 3h-1"/>'),
  left: svg('<path d="M4 6h16M4 10h10M4 14h16M4 18h10"/>'), center: svg('<path d="M4 6h16M7 10h10M4 14h16M7 18h10"/>'),
  right: svg('<path d="M4 6h16M10 10h10M4 14h16M10 18h10"/>'), justify: svg('<path d="M4 6h16M4 10h16M4 14h16M4 18h16"/>'),
  ul: svg('<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>'),
  ol: svg('<path d="M10 6h10M10 12h10M10 18h10M4 4h1.5v4M3.5 8h3M3.5 13.5a1.5 1.5 0 1 1 2.5 1L3.5 17h3"/>'),
  clear: svg('<path d="M4 7V5h12v2M10 5l-3 14M5 19h6M15 13l6 6M21 13l-6 6"/>'), check: svg('<path d="m5 12 5 5L20 7"/>'),
};

export default function setup(api) {
  const { h, toast, fail } = api.ui;
  let doc = null, host = null, range = null, pop = null, popKind = '', theme = null, pinned = false;

  // ---------------------------------------------------------------- reading the page: theme colours, fonts, sizes
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = 1;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  function rgba(c) {
    if (!c) return null;
    ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = '#000'; ctx.fillStyle = c; ctx.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
    return { r, g, b, a: a / 255 };
  }
  const hexOf = c => { const x = rgba(c); return x && x.a > 0.02 ? '#' + [x.r, x.g, x.b].map(n => n.toString(16).padStart(2, '0')).join('') : ''; };
  const pretty = name => { const s = name.replace(/^--/, '').replace(/[-_]+/g, ' ').trim(); return s.charAt(0).toUpperCase() + s.slice(1); };
  const firstFamily = v => String(v || '').split(',')[0].trim().replace(/^["']|["']$/g, '');
  const PRIORITY = /brand|primary|accent|mark|secondary|ink|heading|link|text|fg|foreground/i;

  function readTheme() {
    if (theme && theme.doc === doc) return theme;
    const win = doc.defaultView, rootCs = win.getComputedStyle(doc.documentElement);
    const names = [], seen = new Set();
    const visit = rules => {
      for (const r of rules) {
        if (r.selectorText != null) {
          if (!/(^|,)\s*(:root|html|body)\s*(,|$)/.test(r.selectorText)) continue;
          for (let i = 0; i < r.style.length; i++) { const p = r.style[i]; if (p.startsWith('--') && !seen.has(p)) { seen.add(p); names.push(p); } }
        } else if (r.cssRules) { try { visit(r.cssRules); } catch (e) { /* not readable */ } }
      }
    };
    for (const s of doc.styleSheets) {
      const own = s.ownerNode;
      if (own && /^cms-/.test(own.id || '') && own.id !== 'cms-view-design') continue;   // the editor's own helpers
      try { visit(s.cssRules); } catch (e) { /* another site's stylesheet */ }
    }
    const probe = doc.createElement('span');
    probe.setAttribute('style', 'position:absolute;left:-9999px;top:0;visibility:hidden;pointer-events:none');
    doc.body.append(probe);
    const colours = [], fonts = [], sizes = [], hexes = new Set(), families = new Set(), pxs = new Set();
    const ours = n => /^--(cms|lib|lb)-/.test(n);                   // the CMS's own variables come after the theme's
    for (const n of [...names.filter(x => !ours(x)), ...names.filter(ours)]) {
      const v = rootCs.getPropertyValue(n).trim();
      if (!v || /gradient|url\(/i.test(v)) continue;
      probe.style.color = ''; probe.style.color = v;
      if (probe.style.color) {
        probe.style.color = `var(${n})`;
        const c = win.getComputedStyle(probe).color, x = rgba(c), hex = hexOf(c);
        if (hex && x.a > 0.5 && !hexes.has(hex)) { hexes.add(hex); colours.push({ value: `var(${n})`, hex, label: pretty(n), name: n }); }
        continue;
      }
      if (/font|family|serif|sans|mono|display|heading/i.test(n) && /[a-z]/i.test(v) && !/^[\d.]/.test(v) && !/^(normal|bold|italic|[1-9]00)$/i.test(v)) {
        probe.style.fontFamily = ''; probe.style.fontFamily = v;
        const fam = firstFamily(v);
        if (probe.style.fontFamily && fam && !families.has(fam.toLowerCase())) { families.add(fam.toLowerCase()); fonts.push({ value: `var(${n})`, family: fam, stack: v, label: fam, hint: pretty(n) }); }
        continue;
      }
      if (/size|text|fs|^--h[1-6]$|lead|lede|step|scale|title|body|display/i.test(n)) {
        probe.style.fontSize = ''; probe.style.fontSize = v;
        if (!probe.style.fontSize) continue;
        probe.style.fontSize = `var(${n})`;
        const px = Math.round(parseFloat(win.getComputedStyle(probe).fontSize));
        if (px >= 9 && px <= 160 && !pxs.has(px)) { pxs.add(px); sizes.push({ value: `var(${n})`, px, label: pretty(n) }); }
      }
    }
    probe.remove();
    // What the theme uses for text, headings and small print, when it has no variable for it
    const tagProbe = tag => { const el = doc.createElement(tag); el.textContent = 'x'; el.setAttribute('style', 'position:absolute;left:-9999px;visibility:hidden'); doc.body.append(el); const cs = win.getComputedStyle(el); const out = { px: Math.round(parseFloat(cs.fontSize)), family: cs.fontFamily }; el.remove(); return out; };
    const tagNames = { h1: 'Heading 1', h2: 'Heading 2', h3: 'Heading 3', h4: 'Heading 4', p: 'Body text', small: 'Small print' };
    for (const [tag, label] of Object.entries(tagNames)) {
      const t = tagProbe(tag);
      if (t.px >= 9 && !pxs.has(t.px)) { pxs.add(t.px); sizes.push({ value: `${t.px}px`, px: t.px, label }); }
      const fam = firstFamily(t.family);
      if (fam && !families.has(fam.toLowerCase()) && (tag === 'h1' || tag === 'p')) { families.add(fam.toLowerCase()); fonts.push({ value: t.family, family: fam, stack: t.family, label: fam, hint: tag === 'p' ? 'Body text' : 'Headings' }); }
    }
    try { for (const f of doc.fonts) { const fam = firstFamily(f.family); if (fam && !families.has(fam.toLowerCase()) && !/fallback/i.test(fam)) { families.add(fam.toLowerCase()); fonts.push({ value: `"${fam}"`, family: fam, stack: `"${fam}"`, label: fam, hint: 'On this site' }); } } } catch (e) { /* no font list */ }
    const rank = c => (/^--(cms|lib|lb)-/.test(c.name) ? 2 : 0) + (PRIORITY.test(c.name) ? 0 : 1);
    colours.sort((a, b) => rank(a) - rank(b));
    sizes.sort((a, b) => b.px - a.px);
    theme = { doc, colours: colours.slice(0, 24), fonts, sizes: sizes.slice(0, 14) };
    return theme;
  }
  const recent = () => { try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; } catch (e) { return []; } };
  const remember = (value, hex) => localStorage.setItem(RECENT_KEY, JSON.stringify([{ value, hex }, ...recent().filter(c => c.value !== value)].slice(0, 8)));

  // ---------------------------------------------------------------- the clean HTML model
  // An editable element's words become runs: text with its marks (links, theme elements, strong, em, u, s) and one
  // style map. Changing a run and writing the runs back gives clean, merged HTML.
  let uid = 0;
  const uids = new WeakMap();
  const idOf = el => { if (!uids.has(el)) uids.set(el, ++uid); return uids.get(el); };
  function parseStyle(str) {
    const m = new Map();
    let depth = 0, cur = '';
    const push = () => { const i = cur.indexOf(':'); if (i > 0) { const k = cur.slice(0, i).trim().toLowerCase(), v = cur.slice(i + 1).trim(); if (k && v) m.set(k, v); } cur = ''; };
    for (const ch of String(str || '')) { if (ch === '(') depth++; if (ch === ')') depth--; if (ch === ';' && depth <= 0) push(); else cur += ch; }
    push();
    return m;
  }
  const styleText = m => [...m].map(([k, v]) => `${k}:${v}`).join(';');
  const attrsOf = el => [...el.attributes].filter(a => a.name !== ID).map(a => [a.name, a.value]);
  function classify(el) {
    const attrs = attrsOf(el), tag = el.tagName.toUpperCase();
    if (SEMANTIC[tag] && !attrs.length) return { kind: SEMANTIC[tag], key: SEMANTIC[tag], tag: SEMANTIC[tag], attrs: [] };
    if (tag === 'SPAN' && !attrs.length) return { style: new Map() };
    if (tag === 'SPAN' && attrs.length === 1 && attrs[0][0] === 'style') return { style: parseStyle(attrs[0][1]) };
    if (tag === 'FONT') {
      const s = parseStyle(el.getAttribute('style'));
      if (el.getAttribute('color')) s.set('color', el.getAttribute('color'));
      if (el.getAttribute('face')) s.set('font-family', el.getAttribute('face'));
      return { style: s };
    }
    return { kind: 'el', key: 'e' + idOf(el), tag: el.localName, attrs };      // links and theme elements keep who they are
  }
  function collect(container, rng) {
    const runs = [];
    const walk = (node, marks, style) => {
      for (const n of [...node.childNodes]) {
        if (n.nodeType === 3) {
          if (!n.data) continue;
          let s = 0, e = 0;
          if (rng && rng.intersectsNode(n)) { s = rng.startContainer === n ? rng.startOffset : 0; e = rng.endContainer === n ? rng.endOffset : n.length; }
          const add = (a, b, on) => { if (b > a) runs.push({ t: 'text', text: n.data.slice(a, b), marks, style, on }); };
          if (e > s) { add(0, s, false); add(s, e, true); add(e, n.length, false); } else add(0, n.length, false);
          continue;
        }
        if (n.nodeType !== 1) continue;
        if (BLOCK_TAGS.has(n.tagName)) { runs.push({ t: 'block', node: n }); continue; }
        if (ATOM_TAGS.test(n.tagName) || n.localName === 'svg' || !n.textContent || n.querySelector(BLOCK_SEL)) {
          runs.push({ t: 'atom', node: n, marks, style, on: !!rng && !rng.collapsed && rng.intersectsNode(n) });
          continue;
        }
        const c = classify(n);
        if (c.style) walk(n, marks, c.style.size ? new Map([...style, ...c.style]) : style);
        else walk(n, [...marks, c], style);
      }
    };
    walk(container, [], new Map());
    return runs;
  }
  function write(container, runs) {
    const d = container.ownerDocument, frag = d.createDocumentFragment();
    let stack = [];
    for (const r of runs) {
      if (r.t === 'block') { stack = []; frag.append(r.node); continue; }
      const own = r.marks.filter(m => m.kind === 'el'), sem = r.marks.filter(m => m.kind !== 'el');
      const seenSem = new Set();
      const marks = [...own, ...sem.filter(m => !seenSem.has(m.kind) && seenSem.add(m.kind)).sort((a, b) => SEM_ORDER[a.kind] - SEM_ORDER[b.kind])];
      if (r.style.size) { const st = styleText(r.style); marks.push({ kind: 'style', key: 'style|' + st, tag: 'span', attrs: [['style', st]] }); }
      let i = 0;
      while (i < stack.length && i < marks.length && stack[i].m.key === marks[i].key) i++;
      stack.length = i;
      let parent = i ? stack[i - 1].el : frag;
      for (let j = i; j < marks.length; j++) {
        const el = d.createElement(marks[j].tag);
        for (const [k, v] of marks[j].attrs) el.setAttribute(k, v);
        parent.append(el); stack.push({ m: marks[j], el }); parent = el;
      }
      parent.append(r.t === 'text' ? d.createTextNode(r.text) : r.node);
    }
    container.replaceChildren(frag);
    container.normalize();
  }
  // Apply change(run) to the runs inside rng (every run when rng is null and change is null: just tidy).
  function reshape(el, rng, change) {
    const containers = [el, ...el.querySelectorAll(BLOCK_SEL)].filter(c => !rng || rng.intersectsNode(c));
    const all = containers.map(c => [c, collect(c, rng)]);         // read everything before writing anything
    for (const [c, runs] of all) {
      if (change) for (const r of runs) if (r.on && r.t !== 'block') { r.marks = [...r.marks]; r.style = new Map(r.style); change(r); }
      write(c, runs);
    }
  }

  // ---------------------------------------------------------------- selection: find it, keep it, put it back
  const editableOf = node => { const el = node && (node.nodeType === 1 ? node : node.parentElement); const e = el && el.closest('[contenteditable]'); return e && e.isContentEditable ? e : null; };
  function liveRange() {
    const s = doc && doc.getSelection();
    if (!s || !s.rangeCount) return null;
    const r = s.getRangeAt(0);
    return editableOf(r.commonAncestorContainer) ? r : null;
  }
  const offsetIn = (el, node, off) => { const r = doc.createRange(); r.setStart(el, 0); r.setEnd(node, off); return r.toString().length; };
  const offsetsOf = (el, r) => [offsetIn(el, r.startContainer, r.startOffset), offsetIn(el, r.endContainer, r.endOffset)];
  function pointAt(el, n, preferNext) {
    const w = doc.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let acc = 0, last = null;
    for (let t = w.nextNode(); t; t = w.nextNode()) {
      const len = t.length;
      if (n < acc + len || (n === acc + len && !preferNext)) return [t, n - acc];
      acc += len; last = t;
    }
    return last ? [last, last.length] : [el, 0];
  }
  function selectOffsets(el, [a, b]) {
    const r = doc.createRange();
    const [sn, so] = pointAt(el, a, true), [en, eo] = pointAt(el, b, false);
    r.setStart(sn, so); r.setEnd(en, eo);
    const s = doc.getSelection();
    s.removeAllRanges(); s.addRange(r);
    range = r.cloneRange();
  }
  // The range to change: the saved selection, or every word of the element when nothing is selected.
  function targetRange(whole) {
    if (!host || !host.isConnected) return null;
    let r = range && host.contains(range.commonAncestorContainer) ? range.cloneRange() : null;
    if (!r || r.collapsed || whole) { r = doc.createRange(); r.selectNodeContents(host); }
    return r;
  }
  function refocus() {
    if (!host || !host.isConnected) return;
    try { frame().contentWindow.focus(); host.focus({ preventScroll: true }); } catch (e) { /* gone */ }
    if (range && host.contains(range.commonAncestorContainer)) { const s = doc.getSelection(); s.removeAllRanges(); s.addRange(range.cloneRange()); }
  }
  const frame = () => api.frame;

  // ---------------------------------------------------------------- changes
  function styleRun(prop, value, whole = false) {
    const r = targetRange(whole);
    if (!r) return;
    const el = host, offs = offsetsOf(el, r);
    try {
      api.editText(el, () => {
        reshape(el, r, run => { if (value == null) run.style.delete(prop); else run.style.set(prop, value); });
        if (value == null && offs[0] === 0 && offs[1] >= el.textContent.length) {       // the whole text: its own style goes too
          const own = parseStyle(el.getAttribute('style'));
          if (own.has(prop)) { own.delete(prop); const t = styleText(own); t ? el.setAttribute('style', t) : el.removeAttribute('style'); const s = api.srcOf(el); if (s) t ? s.setAttribute('style', t) : s.removeAttribute('style'); }
        }
      });
    } catch (err) { fail(err); return; }
    refocus(); selectOffsets(el, offs); refresh();
  }
  function command(cmd, value) {
    const el = host;
    if (!el) return;
    refocus();
    const live = doc.getSelection();
    if (!live.rangeCount || live.getRangeAt(0).collapsed) { const r = doc.createRange(); r.selectNodeContents(el); live.removeAllRanges(); live.addRange(r); }
    const offs = offsetsOf(el, live.getRangeAt(0));
    try {
      api.editText(el, () => {
        doc.execCommand('styleWithCSS', false, false);
        doc.execCommand(cmd, false, value);
        reshape(el, null, null);
      });
    } catch (err) { fail(err); return; }
    selectOffsets(el, offs); refresh();
  }
  function clearFormatting() {
    const r = targetRange();
    if (!r) return;
    const el = host, offs = offsetsOf(el, r);
    api.editText(el, () => reshape(el, r, run => { run.marks = run.marks.filter(m => m.kind === 'el'); run.style = new Map(); }));
    refocus(); selectOffsets(el, offs); refresh();
  }
  const typeBlock = () => host && host.closest('h1, h2, h3, h4, h5, h6, p');
  function afterReplace(added, offs) {
    const el = added && added[0];
    if (!el) return;
    const ed = el.matches('[contenteditable]') ? el : el.querySelector('[contenteditable]');
    if (!ed) return;
    host = ed;
    refocus();
    try { selectOffsets(ed, offs.map(n => Math.min(n, ed.textContent.length))); } catch (e) { /* fine */ }
    refresh();
  }
  function setType(tag) {
    const b = typeBlock();
    if (!b || b.localName === tag) return;
    const offs = range && host ? offsetsOf(host, range) : [0, 0];
    const t = document.createElement('template');
    t.innerHTML = api.cleanOuter(b);
    const old = t.content.firstElementChild, neu = document.createElement(tag);
    for (const a of old.attributes) neu.setAttribute(a.name, a.value);
    neu.innerHTML = old.innerHTML;
    try { afterReplace(api.replaceBlock(b, neu.outerHTML), offs); } catch (err) { fail(err); }
  }
  function setAlign(v) {
    const b = typeBlock() || (host && host.closest('li')) || host;
    if (!b || !api.srcOf(b)) return;
    const st = parseStyle(api.srcOf(b).getAttribute('style'));
    if (v) st.set('text-align', v); else st.delete('text-align');
    api.setAttr(b, 'style', styleText(st) || null);
    refocus(); refresh();
  }
  function toggleList(kind) {
    const li = host && host.closest('li');
    const offs = range && host ? offsetsOf(host, range) : [0, 0];
    const t = document.createElement('template');
    try {
      if (li && li.parentElement && /^(UL|OL)$/.test(li.parentElement.tagName)) {
        const list = li.parentElement;
        t.innerHTML = api.cleanOuter(list);
        const old = t.content.firstElementChild;
        if (old.localName === kind) {                       // the same list again: back to paragraphs
          const html = [...old.children].map(x => `<p>${x.innerHTML.trim()}</p>`).join('\n');
          afterReplace(api.replaceBlock(list, html), [0, 0]);
        } else {
          const neu = document.createElement(kind);
          for (const a of old.attributes) neu.setAttribute(a.name, a.value);
          neu.innerHTML = old.innerHTML;
          afterReplace(api.replaceBlock(list, neu.outerHTML), offs);
        }
        return;
      }
      const b = typeBlock();
      if (!b || b.localName !== 'p') { toast('Lists are made from paragraphs. Click into a paragraph first.'); return; }
      t.innerHTML = api.cleanOuter(b);
      const items = t.content.firstElementChild.innerHTML.split(/<br\s*\/?>/i).map(x => x.trim()).filter(Boolean);
      afterReplace(api.replaceBlock(b, `<${kind}>${items.map(x => `<li>${x}</li>`).join('')}</${kind}>`), [0, 0]);
    } catch (err) { fail(err); }
  }
  const linkOf = () => { if (!host) return null; if (host.closest('a[href]')) return host.closest('a[href]'); const r = range; const n = r && (r.startContainer.nodeType === 1 ? r.startContainer : r.startContainer.parentElement); return n && host.contains(n) ? n.closest('a') : null; };
  function applyLink(url, newTab) {
    const a = linkOf();
    if (a && api.srcOf(a)) {
      api.snapshot();
      api.setBoth(a, 'href', url);
      if (newTab) { api.setBoth(a, 'target', '_blank'); api.setBoth(a, 'rel', 'noopener'); } else { api.setBoth(a, 'target', null); if (/^\s*noopener\s*(noreferrer)?\s*$/.test(a.getAttribute('rel') || '')) api.setBoth(a, 'rel', null); }
      api.markDirty(); refocus(); refresh();
      return;
    }
    if (!range || range.collapsed) { toast('Select the words to link first'); return; }
    const el = host;
    refocus();
    const offs = offsetsOf(el, doc.getSelection().getRangeAt(0));
    api.editText(el, () => {
      doc.execCommand('createLink', false, url);
      const made = [...el.querySelectorAll('a')].filter(x => x.getAttribute('href') === url);
      for (const x of made) if (newTab) { x.setAttribute('target', '_blank'); x.setAttribute('rel', 'noopener'); }
      reshape(el, null, null);
    });
    selectOffsets(el, offs); refresh();
  }
  function removeLink() {
    const a = linkOf();
    if (!a) return;
    if (a === host || a.contains(host)) { toast('This whole text is a link. Change where it goes, or delete it from the page.'); return; }
    const el = host;
    const offs = range ? offsetsOf(el, range) : [0, 0];
    api.editText(el, () => {
      const s = doc.getSelection(), r = doc.createRange();
      r.selectNodeContents(a); s.removeAllRanges(); s.addRange(r);
      doc.execCommand('unlink');
      reshape(el, null, null);
    });
    refocus(); selectOffsets(el, offs); refresh();
  }

  // A fact goes in place of the selected words, or where the cursor is.
  function putFact(fact) {
    if (!host || !range || !host.contains(range.commonAncestorContainer)) { toast('Click into the text where the fact goes first'); return; }
    const el = host, r = range.cloneRange();
    const inFact = n => (n.nodeType === 1 ? n : n.parentElement).closest(FACT);
    const [first, last] = [inFact(r.startContainer), inFact(r.endContainer)];
    if (first) r.setStartBefore(first);                          // never a fact inside a fact
    if (last) r.setEndAfter(last);
    let mark;
    try {
      api.editText(el, () => {
        r.deleteContents();
        mark = doc.createElement('span');
        mark.setAttribute('data-cms-fact', fact.id);
        mark.textContent = fact.value;
        r.insertNode(mark);
        lockFacts(doc);
      });
    } catch (err) { fail(err); return; }
    const after = doc.createRange();
    after.setStartAfter(mark); after.collapse(true);
    range = after;
    refocus(); show(true);
  }

  // ---------------------------------------------------------------- what the selection looks like now
  // The page in the frame changes after undo and redraws: always work on the one that is there now.
  function sync() { if (doc !== api.doc) { doc = api.doc; theme = null; host = null; range = null; } return !!(doc && doc.defaultView); }
  function current() {
    const r = range && host && host.contains(range.commonAncestorContainer) ? range : null;
    let n = r ? r.startContainer : host;
    if (r && n.nodeType === 3 && r.startOffset >= n.length && !r.collapsed) { const w = doc.createTreeWalker(host, NodeFilter.SHOW_TEXT); w.currentNode = n; n = w.nextNode() || n; }
    const el = n && (n.nodeType === 1 ? n : n.parentElement) || host;
    const win = doc.defaultView, cs = win.getComputedStyle(el);
    let hl = '';
    for (let x = el; x && host.contains(x); x = x.parentElement) { const bg = win.getComputedStyle(x).backgroundColor; const v = rgba(bg); if (v && v.a > 0.05) { hl = bg; break; } if (x === host) break; }
    const tb = typeBlock(), li = host.closest('li');
    const alignEl = tb || li || host;
    let align = win.getComputedStyle(alignEl).textAlign;
    if (align === 'start' || align === '-webkit-left') align = 'left';
    if (align === 'end' || align === '-webkit-right') align = 'right';
    if (align === '-webkit-center') align = 'center';
    const q = c => { try { return doc.queryCommandState(c); } catch (e) { return false; } };
    return {
      colour: cs.color, hex: hexOf(cs.color), highlight: hl, hlHex: hexOf(hl),
      family: firstFamily(cs.fontFamily), stack: cs.fontFamily, px: Math.round(parseFloat(cs.fontSize)),
      type: tb ? tb.localName : '', align, list: li && li.parentElement ? li.parentElement.localName : '',
      bold: parseInt(cs.fontWeight, 10) >= 600 || q('bold'), italic: cs.fontStyle === 'italic' || q('italic'),
      underline: q('underline'), strike: q('strikeThrough'), link: linkOf(),
    };
  }
  const colourName = hex => { const t = readTheme(); const c = t.colours.find(x => x.hex === hex); return c ? c.label : ''; };

  // ---------------------------------------------------------------- the toolbar
  const tb = h(`<div class="ed-tt" role="toolbar" aria-label="Text formatting">
    <button type="button" class="ed-tt__menu ed-tt__type" data-pop="type" aria-haspopup="true" aria-expanded="false" title="Paragraph or heading"><span data-v="type">Paragraph</span>${I.chev.replace('<svg', '<svg class="ed-tt__chev"')}</button>
    <span class="ed-tt__sep"></span>
    <button type="button" class="ed-tt__menu ed-tt__font" data-pop="font" aria-haspopup="true" aria-expanded="false" title="Font"><span data-v="font">Font</span>${I.chev.replace('<svg', '<svg class="ed-tt__chev"')}</button>
    <span class="ed-tt__size" title="Text size in pixels"><button type="button" data-act="smaller" aria-label="Smaller text" title="Smaller">${I.minus}</button><input type="text" inputmode="numeric" maxlength="3" aria-label="Text size in pixels" data-v="size"><button type="button" data-act="bigger" aria-label="Bigger text" title="Bigger">${I.plus}</button><button type="button" data-pop="size" aria-label="Theme text sizes" aria-haspopup="true" aria-expanded="false" title="Theme sizes">${I.chev}</button></span>
    <span class="ed-tt__sep"></span>
    <button type="button" data-act="bold" aria-pressed="false" title="Bold (⌘B)" aria-label="Bold"><b>B</b></button>
    <button type="button" data-act="italic" aria-pressed="false" title="Italic (⌘I)" aria-label="Italic"><i>I</i></button>
    <button type="button" data-act="underline" aria-pressed="false" title="Underline (⌘U)" aria-label="Underline"><u>U</u></button>
    <button type="button" data-act="strike" aria-pressed="false" title="Strikethrough" aria-label="Strikethrough"><s>S</s></button>
    <span class="ed-tt__sep"></span>
    <button type="button" class="ed-tt__colour" data-pop="colour" aria-haspopup="true" aria-expanded="false" title="Text colour" aria-label="Text colour">${I.colour}<span class="ed-tt__bar" data-v="colour"></span></button>
    <button type="button" class="ed-tt__colour" data-pop="highlight" aria-haspopup="true" aria-expanded="false" title="Highlight" aria-label="Highlight colour">${I.marker}<span class="ed-tt__bar" data-v="highlight"></span></button>
    <span class="ed-tt__sep"></span>
    <button type="button" data-pop="link" aria-haspopup="true" aria-expanded="false" title="Link (⌘K)" aria-label="Link">${I.link}</button>
    <button type="button" data-pop="fact" aria-haspopup="true" aria-expanded="false" title="Fact: a value kept in one place, such as a price" aria-label="Fact">${I.fact}</button>
    <button type="button" data-pop="align" aria-haspopup="true" aria-expanded="false" title="Alignment" aria-label="Alignment"><span data-v="align">${I.left}</span></button>
    <button type="button" data-act="ul" aria-pressed="false" title="Bulleted list" aria-label="Bulleted list">${I.ul}</button>
    <button type="button" data-act="ol" aria-pressed="false" title="Numbered list" aria-label="Numbered list">${I.ol}</button>
    <span class="ed-tt__sep"></span>
    <button type="button" data-act="clear" title="Clear formatting" aria-label="Clear formatting">${I.clear}</button>
  </div>`);
  document.body.append(tb);
  const sizeIn = tb.querySelector('[data-v="size"]');
  tb.addEventListener('mousedown', e => { if (e.target !== sizeIn) e.preventDefault(); });     // keep the words selected
  tb.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b || b.disabled) return;
    if (b.dataset.pop) { popKind === b.dataset.pop ? closePop(true) : openPop(b.dataset.pop, b); return; }
    closePop();
    const act = b.dataset.act;
    if (act === 'bold') command('bold');
    else if (act === 'italic') command('italic');
    else if (act === 'underline') command('underline');
    else if (act === 'strike') command('strikeThrough');
    else if (act === 'ul' || act === 'ol') toggleList(act);
    else if (act === 'clear') clearFormatting();
    else if (act === 'smaller' || act === 'bigger') { const now = parseInt(sizeIn.value, 10) || current().px; styleRun('font-size', `${Math.max(8, now + (act === 'bigger' ? 2 : -2))}px`); }
  });
  sizeIn.addEventListener('focus', () => { pinned = true; sizeIn.select(); });
  sizeIn.addEventListener('blur', () => { pinned = false; setTimeout(update, 0); });
  sizeIn.addEventListener('keydown', e => {
    if (e.key === 'Enter') { e.preventDefault(); const n = parseInt(sizeIn.value, 10); if (n >= 6 && n <= 400) styleRun('font-size', `${n}px`); else toast('A size from 6 to 400 pixels'); }
    if (e.key === 'Escape') { e.preventDefault(); refocus(); }
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); const n = (parseInt(sizeIn.value, 10) || 16) + (e.key === 'ArrowUp' ? 1 : -1); sizeIn.value = n; styleRun('font-size', `${n}px`); sizeIn.focus(); }
  });

  function refresh() {
    if (!host || !host.isConnected) return;
    const c = current();
    const set = (k, v) => { const b = tb.querySelector(`[data-act="${k}"]`); if (b) b.setAttribute('aria-pressed', String(!!v)); };
    set('bold', c.bold); set('italic', c.italic); set('underline', c.underline); set('strike', c.strike);
    set('ul', c.list === 'ul'); set('ol', c.list === 'ol');
    const typeBtn = tb.querySelector('[data-pop="type"]');
    typeBtn.disabled = !c.type;
    typeBtn.title = c.type ? 'Paragraph or heading' : 'This text keeps its kind (it is not a paragraph or heading)';
    tb.querySelector('[data-v="type"]').textContent = c.type ? (TYPES.find(t => t[0] === c.type) || ['', 'Text'])[1] : 'Text';
    tb.querySelector('[data-v="font"]').textContent = c.family || 'Font';
    tb.querySelector('[data-pop="font"]').title = `Font: ${c.family}`;
    if (document.activeElement !== sizeIn) sizeIn.value = c.px || '';
    const bar = tb.querySelector('[data-v="colour"]');
    bar.style.background = c.hex || 'transparent';
    tb.querySelector('[data-pop="colour"]').title = `Text colour: ${colourName(c.hex) ? colourName(c.hex) + ' ' : ''}${c.hex}`;
    tb.querySelector('[data-v="highlight"]').style.background = c.hlHex || 'transparent';
    tb.querySelector('[data-pop="highlight"]').title = c.hlHex ? `Highlight: ${c.hlHex}` : 'Highlight: none';
    tb.querySelector('[data-pop="link"]').setAttribute('aria-pressed', String(!!c.link));
    tb.querySelector('[data-v="align"]').innerHTML = I[c.align] || I.left;
    if (pop) drawPop();
  }

  // Above the selected words (or the element), never off screen; below them when there is no room above.
  function placeBar() {
    if (!tb.classList.contains('open') || !host) return;
    const fr = frame().getBoundingClientRect();
    const r0 = range && !range.collapsed && host.contains(range.commonAncestorContainer) ? range.getBoundingClientRect() : host.getBoundingClientRect();
    const r = (r0.width || r0.height) ? r0 : host.getBoundingClientRect();
    const w = tb.offsetWidth, hh = tb.offsetHeight;
    const top0 = fr.top + r.top, bottom0 = fr.top + r.bottom;
    if (bottom0 < fr.top || top0 > fr.bottom) { tb.style.visibility = 'hidden'; return; }
    tb.style.visibility = '';
    if (matchMedia('(max-width: 900px)').matches) { tb.style.top = Math.max(fr.top + 6, Math.min(top0 - hh - 10, fr.bottom - hh - 6)) + 'px'; if (top0 - hh - 10 < fr.top + 6) tb.style.top = Math.min(bottom0 + 10, fr.bottom - hh - 6) + 'px'; return; }
    let top = top0 - hh - 10;
    if (top < Math.max(fr.top, 56) + 4) top = Math.min(bottom0 + 10, innerHeight - hh - 8);
    const minLeft = w + 16 < fr.width ? fr.left + 6 : 8, maxLeft = w + 16 < fr.width ? fr.right - w - 6 : innerWidth - w - 8;
    const left = Math.min(Math.max(fr.left + r.left + Math.min(r.width, 600) / 2 - w / 2, minLeft), maxLeft);
    Object.assign(tb.style, { top: top + 'px', left: left + 'px' });
    if (pop) placePop();
  }

  function show(on) {
    const was = tb.classList.contains('open');
    tb.classList.toggle('open', on);
    api.quietBlockToolbar(on);
    if (!on) closePop();
    if (on) { refresh(); placeBar(); }
    else if (was) host = null;
  }
  function update() {
    if (!sync()) return;
    const r = liveRange();
    const focused = doc.hasFocus() && r && doc.activeElement && doc.activeElement.isContentEditable;
    if (focused) {
      const e = editableOf(r.commonAncestorContainer);
      if (e !== host) closePop();
      host = e; range = r.cloneRange();
      show(true);
      return;
    }
    if (pop || pinned || tb.contains(document.activeElement)) return;       // working in the toolbar or a popover
    show(false);
  }

  // ---------------------------------------------------------------- popovers
  function closePop(back = false) {
    if (!pop) return;
    pop.remove(); pop = null;
    const b = tb.querySelector(`[data-pop="${popKind}"]`);
    if (b) b.setAttribute('aria-expanded', 'false');
    popKind = '';
    document.removeEventListener('mousedown', outside, true);
    if (back) refocus();
  }
  const outside = e => { if (pop && !pop.contains(e.target) && !tb.contains(e.target) && !(popAnchor && popAnchor.contains(e.target))) { closePop(); setTimeout(update, 0); } };
  let popAnchor = null;
  function openPop(kind, anchor) {
    closePop();
    if (!host) return;
    popKind = kind; popAnchor = anchor;
    pop = h(`<div class="ed-pop" role="dialog" aria-label="${esc({ type: 'Paragraph or heading', font: 'Font', size: 'Text size', colour: 'Text colour', highlight: 'Highlight', link: 'Link', fact: 'Fact', align: 'Alignment' }[kind])}"></div>`);
    pop.addEventListener('mousedown', e => { if (!e.target.closest('input, textarea, select, label')) e.preventDefault(); });
    pop.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closePop(true); } });
    document.body.append(pop);
    if (tb.contains(anchor)) anchor.setAttribute('aria-expanded', 'true');
    drawPop(true);
    placePop();
    setTimeout(() => document.addEventListener('mousedown', outside, true), 0);
  }
  function placePop() {
    if (!pop || !popAnchor) return;
    if (matchMedia('(max-width: 900px)').matches) return;               // a sheet at the bottom (editor.css)
    const r = popAnchor.getBoundingClientRect(), w = pop.offsetWidth, hh = pop.offsetHeight;
    let top = r.bottom + 6;
    if (top + hh > innerHeight - 8) top = Math.max(8, r.top - hh - 6);
    Object.assign(pop.style, { top: top + 'px', left: Math.min(Math.max(8, r.left), innerWidth - w - 8) + 'px' });
  }
  const option = (label, { checked = false, hint = '', cls = '', style = '' } = {}) => {
    const b = h(`<button type="button" class="ed-opt ${cls}" role="menuitemradio" aria-checked="${checked}">${I.check.replace('<svg', '<svg class="ed-opt__check"')}<span class="ed-opt__label"></span>${hint ? '<span class="ed-opt__hint"></span>' : ''}</button>`);
    b.querySelector('.ed-opt__label').textContent = label;
    if (style) b.querySelector('.ed-opt__label').setAttribute('style', style);
    if (hint) b.querySelector('.ed-opt__hint').textContent = hint;
    return b;
  };
  function drawPop(first = false) {
    if (!pop || !host) return;
    const c = current(), t = readTheme();
    const focusIn = pop.contains(document.activeElement) ? document.activeElement : null;
    if (!first && focusIn && focusIn.matches('input')) return;          // typing in the popover: leave it
    pop.innerHTML = '';
    const title = text => pop.append(h(`<div class="ed-pop__title">${esc(text)}</div>`));
    if (popKind === 'type') {
      for (const [tag, label] of TYPES) { const b = option(label, { checked: c.type === tag, cls: `ed-opt--${tag}` }); b.onclick = () => { closePop(); setType(tag); }; pop.append(b); }
    } else if (popKind === 'font') {
      const fam = (c.family || '').toLowerCase();
      const def = option('Theme default', { checked: false, hint: 'Remove' });
      def.onclick = () => styleRun('font-family', null);
      if (t.fonts.length) { title('Theme fonts'); for (const f of t.fonts) { const b = option(f.label, { checked: f.family.toLowerCase() === fam, hint: f.hint, style: `font-family:${f.stack.replace(/"/g, "'")}` }); b.onclick = () => styleRun('font-family', f.value); pop.append(b); } }
      title('Other fonts');
      for (const [stack, label] of SAFE_FONTS) { const b = option(label, { checked: firstFamily(stack).toLowerCase() === fam, style: `font-family:${stack.replace(/"/g, "'")}` }); b.onclick = () => styleRun('font-family', stack); pop.append(b); }
      pop.append(h('<hr style="border:0;border-top:1px solid var(--border);margin:6px 0">'), def);
    } else if (popKind === 'size') {
      title('Theme sizes');
      for (const s of t.sizes) { const b = option(s.label, { checked: s.px === c.px, hint: `${s.px} px` }); b.onclick = () => styleRun('font-size', s.value); pop.append(b); }
      const def = option('Theme default', { hint: 'Remove' });
      def.onclick = () => styleRun('font-size', null);
      pop.append(h('<hr style="border:0;border-top:1px solid var(--border);margin:6px 0">'), def);
    } else if (popKind === 'colour' || popKind === 'highlight') {
      const prop = popKind === 'colour' ? 'color' : 'background-color';
      const now = popKind === 'colour' ? c.hex : c.hlHex;
      const name = now && colourName(now);
      const cur = h(`<div class="ed-pop__cur"><span class="ed-sw"></span><span><strong></strong><small></small></span></div>`);
      cur.querySelector('.ed-sw').style.background = now || 'transparent';
      if (!now) cur.querySelector('.ed-sw').classList.add('ed-swb--none');
      cur.querySelector('strong').textContent = popKind === 'colour' ? `This text is ${name || 'this colour'}` : (now ? `Highlighted ${name ? `in ${name}` : ''}` : 'No highlight');
      cur.querySelector('small').textContent = now || '';
      pop.append(cur);
      const swatches = (list, label) => {
        if (!list.length) return;
        title(label);
        const g = h('<div class="ed-sws" role="group"></div>');
        g.setAttribute('aria-label', label);
        for (const s of list) {
          const b = h('<button type="button" class="ed-swb"></button>');
          b.style.background = s.hex;
          const tip = `${s.label ? s.label + ' ' : ''}${s.hex}`;
          b.title = tip; b.setAttribute('aria-label', tip);
          b.setAttribute('aria-pressed', String(s.hex === now));
          b.onclick = () => { remember(s.value, s.hex); styleRun(prop, s.value); };
          g.append(b);
        }
        pop.append(g);
      };
      swatches(t.colours, 'Theme colours');
      if (!t.colours.length) pop.append(h('<p class="hint">This theme has no named colours. Pick one below.</p>'));
      swatches(recent().map(r => ({ ...r, label: t.colours.find(x => x.value === r.value)?.label || '' })), 'Recent');
      title('Custom');
      const custom = h(`<div class="ed-pop__custom"><input type="color" aria-label="Pick a colour"><input class="input" type="text" maxlength="9" placeholder="#3366ff" aria-label="Colour as hex"><button type="button" class="btn btn-sm btn-primary">Apply</button></div>`);
      const [picker, hexIn, apply] = custom.querySelectorAll('input, button');
      picker.value = now || '#000000'; hexIn.value = now || '';
      picker.addEventListener('input', () => { hexIn.value = picker.value; });
      hexIn.addEventListener('input', () => { if (/^#?[0-9a-f]{6}$/i.test(hexIn.value.trim())) picker.value = '#' + hexIn.value.trim().replace('#', ''); });
      const go = () => {
        let v = hexIn.value.trim();
        if (!/^#/.test(v)) v = '#' + v;
        if (!/^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(v)) { toast('Write the colour as #RRGGBB, like #3366ff', 'error'); hexIn.focus(); return; }
        v = v.toLowerCase();
        remember(v, hexOf(v));
        styleRun(prop, v);
      };
      apply.onclick = go;
      picker.addEventListener('change', () => { hexIn.value = picker.value; go(); });
      hexIn.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); go(); } });
      pop.append(custom);
      const foot = h(`<div class="ed-pop__foot"><button type="button" class="btn btn-sm btn-ghost">${popKind === 'colour' ? 'Theme default colour' : 'Remove highlight'}</button></div>`);
      foot.querySelector('button').onclick = () => styleRun(prop, null);
      pop.append(foot);
    } else if (popKind === 'align') {
      const row = h('<div class="ed-pop__row" role="group" aria-label="Alignment"></div>');
      for (const [v, label] of [['left', 'Left'], ['center', 'Centre'], ['right', 'Right'], ['justify', 'Justify']]) {
        const b = h(`<button type="button" class="ed-opt" aria-checked="${c.align === v}" title="${label}" aria-label="${label}">${I[v]}</button>`);
        b.onclick = () => setAlign(v);
        row.append(b);
      }
      pop.append(row);
      const def = option('Theme default', { hint: 'Remove' });
      def.onclick = () => setAlign(null);
      pop.append(def);
    } else if (popKind === 'fact') {
      const box = h('<div></div>'), words = range && !range.collapsed ? range.toString().trim() : '';
      pop.append(box);
      const at = [host, range && range.cloneRange()];                 // the box for a new fact takes the focus away from the page
      pickFact(api, box, words, () => { closePop(); show(false); }, fact => { closePop(); if (at[0].isConnected) [host, range] = at; putFact(fact); }).then(placePop);
    } else if (popKind === 'link') {
      const a = c.link;
      const box = h(`<form><div class="field"><label for="tt-url">Link goes to</label><input id="tt-url" class="input" type="text" placeholder="/pricing or https://…" autocomplete="off"></div>
        <div class="ed-pop__title">Pages of this site</div><div class="ed-pop__pages" role="listbox" aria-label="Pages"></div>
        <label class="check hint"><input type="checkbox" id="tt-nt"> Open in a new tab</label>
        <div class="ed-pop__foot">${a ? '<button type="button" class="btn btn-sm btn-ghost" data-unlink>Remove link</button>' : ''}<button type="submit" class="btn btn-sm btn-primary">${a ? 'Save' : 'Add link'}</button></div></form>`);
      const url = box.querySelector('#tt-url'), nt = box.querySelector('#tt-nt'), list = box.querySelector('.ed-pop__pages');
      url.value = a ? (api.srcOf(a) || a).getAttribute('href') || '' : '';
      nt.checked = !!a && a.getAttribute('target') === '_blank';
      const drawPages = () => {
        const q = url.value.trim().toLowerCase();
        list.innerHTML = '';
        const shown = (api.pages || []).filter(p => !q || /^(https?:|mailto:|tel:)/.test(q) || `${p.title} ${pageAddress(p.path)}`.toLowerCase().includes(q.replace(/^\//, ''))).slice(0, 30);
        if (/^(https?:|mailto:|tel:)/.test(q)) { list.previousElementSibling.hidden = true; list.hidden = true; return; }
        list.previousElementSibling.hidden = list.hidden = !shown.length;
        for (const p of shown) {
          const b = h('<button type="button" class="ed-opt" role="option"><span class="ed-opt__label"></span><small></small></button>');
          b.querySelector('.ed-opt__label').textContent = p.title || pageAddress(p.path);
          b.querySelector('small').textContent = pageAddress(p.path);
          b.onclick = () => { url.value = pageAddress(p.path); drawPages(); url.focus(); };
          list.append(b);
        }
      };
      url.addEventListener('input', drawPages);
      drawPages();
      box.onsubmit = e => { e.preventDefault(); const v = url.value.trim(); if (!v) { toast('Write where the link goes', 'error'); return; } closePop(); applyLink(v, nt.checked); };
      const un = box.querySelector('[data-unlink]');
      if (un) un.onclick = () => { closePop(); removeLink(); };
      pop.append(box);
      if (first) setTimeout(() => url.focus(), 0);
    }
    placePop();
  }

  // ---------------------------------------------------------------- the settings panel: what this text looks like
  const editableIn = el => {
    if (!el) return null;
    if (el.isContentEditable) return el.closest('[contenteditable]');
    const list = el.querySelectorAll('[contenteditable]');
    return list.length && list.length <= 3 && !el.querySelector('section, article, header, footer, nav, ul, ol, table, form') ? list[0] : null;
  };
  api.addInspectorSection({
    id: 'text', title: 'Text',
    when: el => !!editableIn(el),
    render(body, el) {
      if (!sync()) return;
      const ed = editableIn(el);
      if (!ed) return;
      const keep = [host, range];
      host = ed; range = null;
      const c = current();
      [host, range] = keep;
      const name = colourName(c.hex);
      const box = h(`<div style="display:grid;gap:8px">
        <div class="ed-swatchrow"><span class="ed-sw" data-sw></span><span>Colour <strong data-c></strong></span></div>
        <div class="ed-swatchrow"><span>Font <strong data-f></strong>, <strong data-s></strong></span></div>
        <div class="row"><button type="button" class="btn btn-sm" data-edit>Change colour, font or size…</button></div>
        <p class="hint">Select words on the page to change only them.</p></div>`);
      box.querySelector('[data-sw]').style.background = c.hex;
      box.querySelector('[data-c]').textContent = `${name ? name + ' ' : ''}${c.hex}`;
      box.querySelector('[data-f]').textContent = c.family;
      box.querySelector('[data-s]').textContent = `${c.px} px`;
      box.querySelector('[data-edit]').onclick = () => {
        host = ed; range = doc.createRange(); range.selectNodeContents(ed);
        refocus(); show(true);
      };
      body.append(box);
    },
  });

  // ---------------------------------------------------------------- wiring
  api.takeTextToolbar(kind => { if (kind === 'link') { update(); if (host) openPop('link', tb.querySelector('[data-pop="link"]')); } });
  api.on('load', d => {
    doc = d; theme = null; host = null; range = null;
    show(false);
    d.addEventListener('selectionchange', () => { if (!pop && !pinned) update(); else { const r = liveRange(); if (r && editableOf(r.commonAncestorContainer) === host) { range = r.cloneRange(); refresh(); } } });
    d.addEventListener('focusin', () => setTimeout(update, 0));
    d.addEventListener('focusout', () => setTimeout(update, 0));
    d.addEventListener('mousedown', () => { if (pop) closePop(); });
    d.addEventListener('scroll', () => placeBar(), true);
    d.addEventListener('input', () => { if (host) { setTimeout(() => { refresh(); placeBar(); }, 0); } });
    d.addEventListener('keydown', e => {
      const mod = e.metaKey || e.ctrlKey, k = e.key.toLowerCase();
      if (!mod || e.altKey || !e.target.isContentEditable) return;
      const s = d.getSelection();
      if (!s.rangeCount || s.isCollapsed) return;                       // a caret: the browser's own typing style
      const cmd = { b: 'bold', i: 'italic', u: 'underline' }[k];
      if (!cmd) return;
      e.preventDefault();
      update();
      command(cmd);
    });
    d.defaultView.addEventListener('resize', () => placeBar());
  });
  api.on('select', () => { if (!host) return; setTimeout(update, 0); });
  api.on('change', () => { theme = theme && theme.doc === doc ? theme : null; });
  addEventListener('resize', () => { placeBar(); placePop(); });
  window.addEventListener('keydown', e => { if (e.key === 'Escape' && pop) { e.preventDefault(); e.stopPropagation(); closePop(true); } }, true);
}
