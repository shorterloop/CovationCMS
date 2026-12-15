// Spelling and grammar for every place people write in the admin. Harper (harper.js 3.2.0, Apache-2.0) checks the
// text in a Web Worker, offline: nothing is sent anywhere. English only.
//
//   import { attachGrammar, checkText } from '/admin/grammar/index.js';
//   const g = attachGrammar(rootElement, { doc, lang });   // watches fields inside root, including ones added later
//   g.recheck(); g.detach();
//   const issues = await checkText('Some text');            // [{ rule, kind, category, message, start, end, problem, suggestions }]
//
// Rich text (contenteditable) is underlined with the CSS Custom Highlight API: the page's DOM is never changed, so
// nothing the checker does can end up in saved HTML. Text boxes and fields get a see-through copy laid over them.
// Works on a same-origin iframe's document too: pass { doc: iframe.contentDocument } and an element in it as root.

const VERSION_DIR = new URL('../vendor/harper-3.2.0/', import.meta.url).href;
export const DIALECTS = [['en-US', 'English (US)'], ['en-GB', 'English (UK)'], ['en-CA', 'English (Canada)'], ['en-AU', 'English (Australia)']];
const CATEGORY = kind => (/^(Spelling|Typo)$/.test(kind) ? 'spelling'
  : /^(Style|Readability|Enhancement|Redundancy|Formatting|Punctuation|Capitalization|Regionalism|Repetition)$/.test(kind) ? 'style' : 'grammar');
const CATEGORY_LABEL = { spelling: 'Spelling', grammar: 'Grammar', style: 'Style' };
const HL = { spelling: 'cms-gr-spelling', grammar: 'cms-gr-grammar', style: 'cms-gr-style', active: 'cms-gr-active' };
const BLOCK = /^(ADDRESS|ARTICLE|ASIDE|BLOCKQUOTE|DD|DIV|DL|DT|FIELDSET|FIGCAPTION|FIGURE|FOOTER|FORM|H[1-6]|HEADER|HR|LI|MAIN|NAV|OL|P|PRE|SECTION|TABLE|TD|TH|TR|UL|DETAILS|SUMMARY)$/;
const SKIP_TAGS = /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|SVG|CODE|KBD|SAMP|VAR|PRE|TEXTAREA|SELECT|IFRAME|CANVAS|MATH|OBJECT)$/;
// Fields that hold addresses, codes or names, not sentences.
const NOT_WORDS = /url|href|link|slug|e-?mail|key|token|secret|pass|domain|host|path|class|color|colour|font|css|code|selector|regex|pattern|phone|tel|price|number|amount|date|time|user|login|^name$|sitename|search|query|filter|model|prefix|bucket|json|sameas|target|cname|endpoint|region|webhook|command|^id$|-id$|Id$/i;
const PAUSE = 450;            // ms of no typing before a field is checked again

// ================================================================ settings (per person, saved in the database)

const DEFAULTS = { on: true, lang: 'en-US', words: [], rulesOff: [], ignored: [] };
const clean = s => ({ ...DEFAULTS, ...(s || {}), words: [...((s && s.words) || [])], rulesOff: [...((s && s.rulesOff) || [])], ignored: [...((s && s.ignored) || [])] });
let settings = clean();
let saved = false;                    // the person has saved settings (so a page's language does not override them)
let loading = null;
let mePromise = null;
function me() {                       // who is signed in (and their permissions): asked once
  if (!mePromise) mePromise = fetch('/admin/api/me', { credentials: 'same-origin' }).then(r => (r.ok ? r.json() : null)).catch(() => null)
    .then(m => { if (!m) mePromise = null; return m; });
  return mePromise;
}
const call = (method, body) => fetch('/admin/api/account/grammar', { method, credentials: 'same-origin',
  headers: body ? { 'Content-Type': 'application/json', 'X-CMS': '1' } : {}, body: body ? JSON.stringify({ settings: body }) : undefined })
  .then(r => (r.ok ? r.json() : null)).catch(() => null);

// Load once from the server. Settings an older version kept in this browser are moved up, then removed here.
function load(user) {
  return (loading ||= (async () => {
    if (!user) {
      const m = await me();
      user = m && m.user;
    }
    const r = user ? await call('GET') : null;
    if (!r) { loading = null; return; }              // not signed in yet: try again next time
    let s = r.settings;
    const oldKey = `cms-grammar:${user}`;
    let old = null;
    try { old = JSON.parse(localStorage.getItem(oldKey) || 'null'); } catch (e) { old = null; }
    if (old) {                                       // an older version kept them in this browser: merge them in once
      const o = clean(old);
      s = s ? { ...clean(s), words: [...new Set([...(s.words || []), ...o.words])], rulesOff: [...new Set([...(s.rulesOff || []), ...o.rulesOff])],
        ignored: [...(s.ignored || []), ...o.ignored].slice(-1000) } : o;
      if (await call('POST', s)) localStorage.removeItem(oldKey);
    }
    if (s) { saved = true; await applySettings(clean(s)); }
  })());
}
export function setGrammarUser(user) { load(user); }
function knowUser() { return load(null); }
export function grammarSettings() { return clean(settings); }

let saveTimer = 0;
function saveSoon() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => call('POST', settings), 400);
}

const changeListeners = new Set();
export function onGrammarSettings(fn) { changeListeners.add(fn); return () => changeListeners.delete(fn); }

export async function setGrammarSettings(patch) {
  await knowUser();                                  // never save over settings not loaded yet
  const next = { ...settings, ...patch };
  next.words = [...new Set(next.words)].slice(0, 5000);
  next.rulesOff = [...new Set(next.rulesOff)].slice(0, 500);
  next.ignored = next.ignored.slice(-1000);
  saved = true;
  await applySettings(next);
  saveSoon();
}

async function applySettings(next) {
  const before = settings;
  settings = next;
  if (engineStarted) {
    const w = await engine();
    if (before.lang !== settings.lang) await w.call('dialect', { lang: settings.lang });
    if (before.words.join('\n') !== settings.words.join('\n')) await w.call('words', { words: settings.words });
    if (before.rulesOff.join('\n') !== settings.rulesOff.join('\n')) await w.call('rules', { rulesOff: settings.rulesOff });
  }
  cache.clear();
  for (const fn of changeListeners) try { fn(grammarSettings()); } catch (e) { console.error(e); }
  for (const a of attachments) a.recheck();
}

// ================================================================ the checker (a Web Worker running Harper)

let enginePromise = null, engineStarted = false;
export const grammarStats = { loadMs: 0, firstLintMs: 0, lints: 0 };
function engine() {
  if (enginePromise) return enginePromise;
  engineStarted = true;
  const t0 = performance.now();
  enginePromise = (async () => {
    await knowUser();
    const worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module', name: 'grammar' });
    let next = 1;
    const waiting = new Map();
    const loaded = new Promise((res, rej) => {
      worker.onerror = e => rej(new Error(`The grammar checker did not load: ${e.message || 'worker error'}`));
      worker.onmessage = e => {
        const { id, result, error } = e.data;
        if (id === 0) { res(); return; }
        const w = waiting.get(id);
        if (!w) return;
        waiting.delete(id);
        error ? w.reject(new Error(error)) : w.resolve(result);
      };
    });
    const call = (op, args) => new Promise((resolve, reject) => { const id = next++; waiting.set(id, { resolve, reject }); worker.postMessage({ id, op, args }); });
    await loaded;
    await call('init', { lang: settings.lang, words: settings.words, rulesOff: settings.rulesOff });
    grammarStats.loadMs = Math.round(performance.now() - t0);
    return { call, worker };
  })();
  enginePromise.catch(err => { console.warn(err); enginePromise = null; engineStarted = false; });
  return enginePromise;
}
export const grammarVersion = 'harper.js 3.2.0';
export const grammarFiles = VERSION_DIR;

// Results by exact text, so re-checking unchanged fields costs nothing.
const cache = new Map();
async function lintTexts(texts) {
  const out = new Array(texts.length);
  const todo = [];
  texts.forEach((t, i) => { if (cache.has(t)) out[i] = cache.get(t); else todo.push(i); });
  if (todo.length) {
    const w = await engine();
    const t0 = performance.now();
    const res = await w.call('lint', { texts: todo.map(i => texts[i]) });
    if (!grammarStats.firstLintMs) grammarStats.firstLintMs = Math.round(performance.now() - t0);
    grammarStats.lints++;
    todo.forEach((i, k) => {
      const t = texts[i];
      const issues = res[k].map(x => ({ ...x, category: CATEGORY(x.kind), problem: t.slice(x.start, x.end) }));
      if (cache.size > 800) cache.delete(cache.keys().next().value);
      cache.set(t, issues);
      out[i] = issues;
    });
  }
  return out;
}

const contextOf = (text, x) => text.slice(Math.max(0, x.start - 24), Math.min(text.length, x.end + 24));
const ignoreKey = (text, x) => `${x.rule}|${x.problem}|${contextOf(text, x)}`;
// Product names and codes (G2, SaaS, AWS) are not misspellings.
const codeLike = x => x.category === 'spelling' && (/\d/.test(x.problem) || /^[A-Z][A-Za-z]{0,4}$/.test(x.problem) && /[A-Z].*[A-Z]/.test(x.problem));
const visible = (text, issues) => issues.filter(x => x.end > x.start || x.suggestions.length).filter(x => !codeLike(x))
  .filter(x => !settings.ignored.includes(ignoreKey(text, x)))
  .filter(x => !(x.category === 'spelling' && settings.words.includes(x.problem)));

// Issues in a piece of text, for panels and checks. Starts the checker if needed.
export async function checkText(text) {
  const [issues] = await lintTexts([String(text || '').replace(/\u00a0/g, ' ')]);
  return visible(text, issues);
}

// ================================================================ reading text out of fields

function isRichHost(el) {
  return el.nodeType === 1 && el.isContentEditable && !(el.parentElement && el.parentElement.isContentEditable);
}
function optedOut(el) {
  const o = el.closest('[data-grammar]');
  return o && o.getAttribute('data-grammar') === 'off';
}
function eligiblePlain(el) {
  if (el.disabled || el.readOnly || optedOut(el)) return false;
  if (el.closest('[data-grammar="on"]') || el.getAttribute('data-grammar') === 'on') return true;
  if (el.getAttribute('spellcheck') === 'false') return false;
  if (el.tagName === 'INPUT' && !/^(text|)$/i.test(el.getAttribute('type') || '')) return false;
  if (/^(https?:\/\/|\/|www\.|0x|[{<[])|^\S+@\S+/.test(el.getAttribute('placeholder') || '')) return false;   // an address, a key or code
  if (el.tagName === 'INPUT' && el.list) return false;
  if (NOT_WORDS.test(el.name || '') || NOT_WORDS.test(el.id || '') || /url|email|username|tel/.test(el.getAttribute('autocomplete') || '')) return false;
  return !/\b(code|mono|input-code)\b/.test(el.className || '');
}
function eligibleRich(el) {
  if (optedOut(el)) return false;
  if (el.closest('[data-grammar="on"]')) return true;
  return el.getAttribute('spellcheck') !== 'false';
}

// Text of a contenteditable, with a map from offsets back to text nodes. Blocks and <br> become line breaks
// so sentences in different paragraphs are never joined.
function readRich(host) {
  const segs = [];
  let text = '';
  const nl = () => { if (text && !text.endsWith('\n')) text += '\n'; };
  const walk = node => {
    for (let c = node.firstChild; c; c = c.nextSibling) {
      if (c.nodeType === 3) { segs.push({ node: c, start: text.length }); text += c.data; continue; }
      if (c.nodeType !== 1) continue;
      const tag = c.tagName.toUpperCase();
      if (tag === 'BR') { text += '\n'; continue; }
      if (SKIP_TAGS.test(tag) || c.getAttribute('contenteditable') === 'false' || c.getAttribute('data-grammar') === 'off') { nl(); continue; }
      const block = BLOCK.test(tag);
      if (block) nl();
      walk(c);
      if (block) nl();
    }
  };
  walk(host);
  return { text: text.replace(/\u00a0/g, ' '), segs };
}
function pointAt(segs, offset, end) {
  // The text node and offset for a position in readRich's text. An end point prefers the earlier node.
  let lo = 0, hi = segs.length - 1, best = -1;
  while (lo <= hi) { const mid = (lo + hi) >> 1; if (segs[mid].start <= offset) { best = mid; lo = mid + 1; } else hi = mid - 1; }
  if (best < 0) return segs.length ? { node: segs[0].node, offset: 0 } : null;
  let s = segs[best];
  if (end && offset === s.start && best > 0) s = segs[best - 1];
  const len = s.node.data.length;
  const o = Math.min(Math.max(offset - s.start, 0), len);
  if (!end && o === len && best + 1 < segs.length) return { node: segs[best + 1].node, offset: 0 };
  return { node: s.node, offset: o };
}
function rangeFor(t, start, end) {
  const a = pointAt(t.segs, start, false), b = pointAt(t.segs, end, true);
  if (!a || !b || !a.node.isConnected || !b.node.isConnected) return null;
  const r = t.doc.createRange();
  try { r.setStart(a.node, a.offset); r.setEnd(b.node, b.offset); } catch (e) { return null; }
  return r;
}

// ================================================================ highlights and styles in each document

const docState = new WeakMap();
const UNDERLINE = `
::highlight(cms-gr-spelling) { text-decoration: underline wavy #d93025; text-decoration-thickness: 1.5px; text-decoration-skip-ink: none; text-underline-offset: 3px; }
::highlight(cms-gr-grammar) { text-decoration: underline wavy #2563eb; text-decoration-thickness: 1.5px; text-decoration-skip-ink: none; text-underline-offset: 3px; }
::highlight(cms-gr-style) { text-decoration: underline dotted #8a93a6; text-decoration-thickness: 2px; text-decoration-skip-ink: none; text-underline-offset: 3px; }
::highlight(cms-gr-active) { background-color: rgb(180 89 127 / .18); }`;
function stateOf(doc) {
  let s = docState.get(doc);
  if (s) return s;
  const win = doc.defaultView;
  const hasHL = !!(win && win.CSS && win.CSS.highlights && win.Highlight);
  s = { doc, win, hasHL, highlights: {}, users: 0, sheet: null, styleEl: null };
  if (hasHL) {
    for (const [cat, name] of Object.entries(HL)) {
      let h = win.CSS.highlights.get(name);
      if (!h) { h = new win.Highlight(); h.priority = cat === 'active' ? 2 : 1; win.CSS.highlights.set(name, h); }
      s.highlights[cat] = h;
    }
    // A constructed style sheet is not part of the DOM, so it can never be saved with the page.
    try {
      const sheet = new win.CSSStyleSheet();
      sheet.replaceSync(UNDERLINE);
      doc.adoptedStyleSheets = [...doc.adoptedStyleSheets, sheet];
      s.sheet = sheet;
    } catch (e) {
      s.styleEl = doc.createElement('style');
      s.styleEl.setAttribute('data-cms-grammar', '');
      s.styleEl.textContent = UNDERLINE;
      (doc.head || doc.documentElement).append(s.styleEl);
    }
  }
  docState.set(doc, s);
  return s;
}
function releaseDoc(doc) {
  const s = docState.get(doc);
  if (!s || --s.users > 0) return;
  if (s.sheet) try { doc.adoptedStyleSheets = doc.adoptedStyleSheets.filter(x => x !== s.sheet); } catch (e) { /* gone */ }
  if (s.styleEl) s.styleEl.remove();
  if (s.hasHL) for (const name of Object.values(HL)) try { s.win.CSS.highlights.delete(name); } catch (e) { /* gone */ }
  docState.delete(doc);
}

// Where a rectangle in a (possibly framed) document is on the admin's own screen.
function toTop(doc, rect) {
  let x = rect.left, y = rect.top;
  let win = doc.defaultView;
  while (win && win !== window && win.frameElement) {
    const f = win.frameElement.getBoundingClientRect();
    x += f.left + win.frameElement.clientLeft; y += f.top + win.frameElement.clientTop;
    win = win.parent;
  }
  return { left: x, top: y, right: x + rect.width, bottom: y + rect.height, width: rect.width, height: rect.height };
}

// ================================================================ see-through copies over text boxes and fields

let layer = null;
function layerFor() {
  if (layer && layer.isConnected) return layer;
  layer = document.createElement('div');
  layer.className = 'cms-gr-layer';
  layer.setAttribute('aria-hidden', 'true');
  document.body.append(layer);
  return layer;
}
const MIRROR_PROPS = ['fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'fontStretch', 'fontVariant', 'letterSpacing', 'wordSpacing', 'lineHeight',
  'textTransform', 'textIndent', 'textAlign', 'tabSize', 'direction', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
  'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth', 'boxSizing', 'overflowWrap', 'wordBreak'];
function paintMirror(t) {
  const el = t.el;
  const issues = t.shown;
  if (!issues.length || !el.isConnected || el.ownerDocument !== document) { if (t.mirror) { t.mirror.remove(); t.mirror = null; } return; }
  if (!t.mirror) {
    t.mirror = document.createElement('div');
    t.mirror.className = 'cms-gr-mirror';
    t.mirror.innerHTML = '<div class="cms-gr-mirror__in"></div>';
    layerFor().append(t.mirror);
  }
  const text = t.text;
  let html = '', at = 0;
  const esc = s => s.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  issues.forEach((x, i) => {
    if (x.start < at) return;
    html += esc(text.slice(at, x.start));
    html += `<span class="cms-gr-u cms-gr-u--${x.category}" data-i="${i}">${esc(text.slice(x.start, Math.max(x.end, x.start + 1))) || ' '}</span>`;
    at = Math.max(x.end, x.start + 1);
  });
  html += esc(text.slice(at)) + (el.tagName === 'TEXTAREA' ? '\n ' : '');
  t.mirror.firstChild.innerHTML = html;
  placeMirror(t, true);
}
function placeMirror(t, styles) {
  const m = t.mirror, el = t.el;
  if (!m) return;
  const r = el.getBoundingClientRect();
  const hidden = !r.width || !r.height || !el.offsetParent && getComputedStyle(el).position !== 'fixed' || covered(el, r);
  m.hidden = hidden;
  if (hidden) return;
  const cs = getComputedStyle(el);
  if (styles || !t.mirrorStyled) {
    for (const p of MIRROR_PROPS) m.style[p] = cs[p];
    m.style.whiteSpace = el.tagName === 'TEXTAREA' ? 'pre-wrap' : 'pre';
    m.style.borderStyle = 'solid';
    t.mirrorStyled = true;
  }
  if (el.tagName === 'INPUT') {
    const inner = el.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    m.style.lineHeight = `${Math.max(inner, 0)}px`;
  }
  Object.assign(m.style, { left: `${r.left}px`, top: `${r.top}px`, width: `${r.width}px`, height: `${r.height}px` });
  m.firstChild.style.transform = `translate(${-el.scrollLeft}px, ${-el.scrollTop}px)`;
  if (el.tagName === 'TEXTAREA') m.firstChild.style.width = `${el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)}px`;
}
function covered(el, r) {
  const x = Math.min(Math.max(r.left + 12, 0), innerWidth - 1), y = Math.min(Math.max(r.top + r.height / 2, 0), innerHeight - 1);
  if (r.bottom < 0 || r.top > innerHeight) return true;
  const hit = document.elementFromPoint(x, y);
  return !!hit && hit !== el && !el.contains(hit) && !(layer && layer.contains(hit));
}

// ================================================================ the card: what is wrong, fixes, ignore, AI

let card = null, cardFor = null, hoverTimer = 0;
let aiPromise = null;
function aiAvailable() {
  if (!aiPromise) aiPromise = Promise.all([me(), fetch('/admin/api/ai/status', { credentials: 'same-origin' }).then(r => (r.ok ? r.json() : {})).catch(() => ({}))])
    .then(([m, s]) => !!(s && s.configured) && !!(m && m.perms && m.perms.includes('ai.use')));
  return aiPromise;
}
const escHTML = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
function suggestionLabel(x, s) {
  if (s.kind === 1) return `Remove “${x.problem.trim() || x.problem}”`;
  if (s.kind === 2) return `Add “${s.text}”`;
  return s.text === '' ? 'Remove' : s.text.trim() === '' ? 'Use a space' : s.text;
}

function closeCard() {
  if (!card) return;
  card.hidden = true;
  if (cardFor) setActive(cardFor.t, null);
  cardFor = null;
}
function setActive(t, x) {
  const s = t.doc && docState.get(t.doc);
  if (!s || !s.hasHL) return;
  s.highlights.active.clear();
  if (x && t.kind === 'rich') { const r = rangeFor(t, x.start, x.end); if (r) s.highlights.active.add(r); }
}
function issueRect(t, x) {
  if (t.kind === 'rich') {
    const r = rangeFor(t, x.start, Math.max(x.end, x.start + 1));
    const rect = r && (r.getClientRects()[0] || r.getBoundingClientRect());
    return rect ? toTop(t.doc, rect) : toTop(t.doc, t.el.getBoundingClientRect());
  }
  const span = t.mirror && t.mirror.querySelector(`[data-i="${t.shown.indexOf(x)}"]`);
  return span ? span.getBoundingClientRect() : t.el.getBoundingClientRect();
}

function openCard(t, x, { focus = false, ai = false } = {}) {
  if (!card) {
    card = document.createElement('div');
    card.className = 'cms-gr-card';
    card.setAttribute('role', 'dialog');
    card.setAttribute('aria-label', 'Spelling and grammar');
    card.hidden = true;
    document.body.append(card);
    card.addEventListener('mouseenter', () => clearTimeout(hoverTimer));
    card.addEventListener('mouseleave', () => { if (cardFor && cardFor.hover) hoverTimer = setTimeout(closeCard, 350); });
    card.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); const t0 = cardFor && cardFor.t; closeCard(); t0 && t0.el.focus(); } });
  }
  clearTimeout(hoverTimer);
  cardFor = { t, x, hover: !focus };
  const sugg = x.suggestions.slice(0, 5);
  card.innerHTML = `
    <div class="cms-gr-card__head"><span class="cms-gr-dot cms-gr-dot--${x.category}"></span><span class="cms-gr-card__kind">${escHTML(CATEGORY_LABEL[x.category])}</span>
      <button class="cms-gr-x" data-act="close" aria-label="Close">✕</button></div>
    <p class="cms-gr-card__msg">${escHTML(x.message.replace(/`([^`]*)`/g, '“$1”'))}</p>
    ${sugg.length ? `<div class="cms-gr-card__fixes">${sugg.map((s, i) => `<button class="cms-gr-fix" data-fix="${i}">${escHTML(suggestionLabel(x, s))}</button>`).join('')}</div>` : ''}
    <div class="cms-gr-card__ai" hidden></div>
    <div class="cms-gr-card__foot">
      <button class="cms-gr-link" data-act="ignore">Ignore</button>
      ${x.category === 'spelling' && /^[\p{L}'’-]+$/u.test(x.problem) ? '<button class="cms-gr-link" data-act="word">Add to dictionary</button>' : ''}
      <button class="cms-gr-link" data-act="rule" title="Stop flagging this kind of problem (${escHTML(x.rule)})">Turn off this check</button>
      <button class="cms-gr-link cms-gr-link--ai" data-act="ai" hidden>Improve with AI</button>
    </div>`;
  card.hidden = false;
  card.onclick = e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.fix != null) { applyFix(t, x, sugg[Number(b.dataset.fix)]); closeCard(); return; }
    const act = b.dataset.act;
    if (act === 'close') closeCard();
    if (act === 'ignore') { closeCard(); setGrammarSettings({ ignored: [...settings.ignored, ignoreKey(t.text, x)] }); }
    if (act === 'word') { closeCard(); setGrammarSettings({ words: [...settings.words, x.problem] }); }
    if (act === 'rule') { closeCard(); setGrammarSettings({ rulesOff: [...settings.rulesOff, x.rule] }); }
    if (act === 'ai') improveWithAI(t, x);
  };
  aiAvailable().then(ok => {
    const b = card.querySelector('[data-act="ai"]');
    if (!ok || !b || !cardFor || cardFor.x !== x) return;
    b.hidden = false;
    if (ai) improveWithAI(t, x);
  });
  placeCard(t, x);
  setActive(t, x);
  if (focus) (card.querySelector('.cms-gr-fix') || card.querySelector('button')).focus({ preventScroll: true });
}
function placeCard(t, x) {
  if (!card || card.hidden) return;
  const r = issueRect(t, x);
  const w = card.offsetWidth, h = card.offsetHeight;
  let left = Math.min(Math.max(8, r.left), innerWidth - w - 8);
  let top = r.bottom + 6;
  if (top + h > innerHeight - 8) top = Math.max(8, r.top - h - 6);
  card.style.left = `${left}px`; card.style.top = `${top}px`;
}

// The sentence around an issue (or the whole field when it is short).
function sentenceAround(text, x) {
  if (text.length <= 280) { const s = text.search(/\S/); return { start: Math.max(s, 0), end: text.replace(/\s+$/, '').length }; }
  let start = x.start, end = x.end;
  while (start > 0 && !/[.!?\n]/.test(text[start - 1])) start--;
  while (start < x.start && /\s/.test(text[start])) start++;
  while (end < text.length && !/[.!?\n]/.test(text[end])) end++;
  if (end < text.length && /[.!?]/.test(text[end])) end++;
  return { start, end };
}
async function improveWithAI(t, x) {
  const box = card.querySelector('.cms-gr-card__ai');
  if (!box) return;
  const { start, end } = sentenceAround(t.text, x);
  const original = (t.kind === 'plain' ? t.el.value : t.text).slice(start, end);
  box.hidden = false;
  box.innerHTML = '<p class="cms-gr-muted">Asking Claude…</p>';
  placeCard(t, x);
  try {
    const { askAI } = await import('../ai.js');
    const result = (await askAI({
      instruction: 'Fix the spelling, grammar and punctuation of this text and make it read clearly. Keep its meaning, tone, facts, names and roughly its length. Change as little as you need to. Answer with the corrected text only.',
      text: original, mode: 'text',
    })).trim();
    if (!cardFor || cardFor.x !== x) return;
    if (!result || result === original.trim()) { box.innerHTML = '<p class="cms-gr-muted">Claude would leave this as it is.</p>'; placeCard(t, x); return; }
    box.innerHTML = `<div class="cms-gr-ai"><span class="cms-gr-muted">Suggestion</span><p class="cms-gr-ai__text"></p>
      <div class="cms-gr-card__fixes"><button class="cms-gr-fix" data-ai="use">Use this</button><button class="cms-gr-link" data-ai="no">Cancel</button></div></div>`;
    box.querySelector('.cms-gr-ai__text').textContent = result;
    box.onclick = e => {
      const b = e.target.closest('[data-ai]');
      if (!b) return;
      e.stopPropagation();
      if (b.dataset.ai === 'use') { replaceText(t, start, end, result, original); closeCard(); } else { box.hidden = true; placeCard(t, x); }
    };
    placeCard(t, x);
  } catch (err) {
    if (box.isConnected) { box.innerHTML = `<p class="cms-gr-error"></p>`; box.firstChild.textContent = err.message || 'Claude did not answer.'; placeCard(t, x); }
  }
}

// ================================================================ changing the text (as if typed, so undo and saving work)

function applyFix(t, x, s) {
  if (!s) return;
  if (s.kind === 1) replaceText(t, x.start, x.end, '', x.problem);
  else if (s.kind === 2) replaceText(t, x.end, x.end, s.text, '');
  else replaceText(t, x.start, x.end, s.text, x.problem);
}
function replaceText(t, start, end, text, expected) {
  read(t);
  const cur = t.kind === 'plain' ? t.el.value : t.text;      // a field's own value, tags and all
  if (cur.slice(start, end) !== expected) {
    // The text moved since it was checked: find the same words nearby.
    const near = cur.indexOf(expected, Math.max(0, start - 200));
    if (!expected || near < 0) { t.att.schedule(t, 0); return false; }
    end = near + (end - start); start = near;
  }
  const doc = t.doc;
  if (t.kind === 'plain') {
    const el = t.el;
    el.focus({ preventScroll: true });
    el.setSelectionRange(start, end);
    let ok = false;
    try { ok = doc.execCommand('insertText', false, text); } catch (e) { ok = false; }
    if (!ok || el.value.slice(start, start + text.length) !== text) {
      el.setRangeText(text, start, end, 'end');
      el.dispatchEvent(new Event('input', { bubbles: true }));
    }
  } else {
    const r = rangeFor(t, start, end);
    if (!r) return false;
    t.el.focus({ preventScroll: true });
    const sel = doc.defaultView.getSelection();
    sel.removeAllRanges(); sel.addRange(r);
    let ok = false;
    try { ok = text ? doc.execCommand('insertText', false, text) : doc.execCommand('delete', false); } catch (e) { ok = false; }
    if (!ok) {
      r.deleteContents();
      if (text) r.insertNode(doc.createTextNode(text));
      t.el.dispatchEvent(new (doc.defaultView.InputEvent || InputEvent)('input', { bubbles: true, inputType: 'insertText', data: text }));
    }
  }
  t.att.schedule(t, 0);
  return true;
}

// Tags (<a href="/privacy">) and placeholders ({site}) are blanked out, same length, so offsets still match.
const plainText = v => v.replace(/\u00a0/g, ' ').replace(/<\/?[a-z][^<>\n]{0,300}>|\{[\w.-]{1,40}\}/gi, m => ' '.repeat(m.length));
function read(t) {
  if (t.kind === 'plain') { t.text = plainText(t.el.value); t.segs = null; return; }
  const r = readRich(t.el);
  t.text = r.text; t.segs = r.segs;
}

// ================================================================ attaching to a part of the admin

const attachments = new Set();

export function attachGrammar(root, { doc = root.ownerDocument, lang } = {}) {
  if (lang && !saved && DIALECTS.some(d => d[0] === lang)) settings = { ...settings, lang };
  knowUser();                        // the person's saved settings, from the database
  const st = stateOf(doc);
  st.users++;
  const targets = new Map();         // element -> target
  const timers = new Map();
  const listeners = new Set();
  let alive = true, active = engineStarted;

  const att = {
    root, doc,
    // soft: only make sure a check is coming (DOM changes); typing pushes the check back until a pause.
    schedule(t, ms = PAUSE, soft = false) {
      if (!alive || soft && timers.has(t)) return;
      clearTimeout(timers.get(t));
      timers.set(t, setTimeout(() => { timers.delete(t); check([t]); }, ms));
    },
    recheck() { if (!alive) return Promise.resolve(); active = true; scan(); return check([...targets.values()]); },
    detach,
    // Every issue shown, in page order: { t, issue, el, text }
    issues() {
      const out = [];
      for (const t of targets.values()) for (const x of t.shown) out.push({ t, issue: x, el: t.el, text: t.text });
      return out;
    },
    onUpdate(fn) { listeners.add(fn); return () => listeners.delete(fn); },
    reveal(item, opts = {}) { return reveal(item.t, item.issue, opts); },
    apply(item, s) { applyFix(item.t, item.issue, s); },
    ignore(item) { setGrammarSettings({ ignored: [...settings.ignored, ignoreKey(item.t.text, item.issue)] }); },
    get ready() { return engineStarted; },
    get fields() { return [...targets.values()].map(t => t.el); },
    rescan() { if (alive) scan(); },
  };

  function targetFor(el) {
    let t = targets.get(el);
    if (!t) {
      t = { el, doc, kind: el.isContentEditable ? 'rich' : 'plain', text: '', segs: null, issues: [], shown: [], ranges: [], mirror: null, att, linted: null };
      targets.set(el, t);
      if (t.kind === 'plain') {
        el.addEventListener('input', onPlainInput);
        el.addEventListener('scroll', onPlainScroll);
        el.addEventListener('click', onPlainCaret);
        el.addEventListener('keyup', onPlainKey);
        el.addEventListener('mousemove', onPlainHover);
        el.addEventListener('mouseleave', onLeave);
      }
    }
    return t;
  }
  function eligible(el) {
    if (el.nodeType !== 1 || !root.contains(el)) return false;
    // A field inside a more specific attachment (the blog editor's canvas inside the admin) belongs to that one.
    for (const a of attachments) if (a !== att && a.doc === doc && a.root !== root && root.contains(a.root) && a.root.contains(el)) return false;
    if (el.isContentEditable) return isRichHost(el) && eligibleRich(el);
    if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') return eligiblePlain(el);
    return false;
  }
  function scan() {
    const found = new Set();
    const all = [...(root.matches && root.matches('[contenteditable], textarea, input') ? [root] : []), ...root.querySelectorAll('[contenteditable], textarea, input')];
    for (const el of all) if (eligible(el)) { found.add(el); targetFor(el); }
    for (const [el, t] of targets) if (!found.has(el) || !el.isConnected) drop(t);
  }
  function drop(t) {
    clear(t);
    if (t.mirror) t.mirror.remove();
    t.el.removeEventListener('input', onPlainInput);
    t.el.removeEventListener('scroll', onPlainScroll);
    t.el.removeEventListener('click', onPlainCaret);
    t.el.removeEventListener('keyup', onPlainKey);
    t.el.removeEventListener('mousemove', onPlainHover);
    t.el.removeEventListener('mouseleave', onLeave);
    clearTimeout(timers.get(t));
    targets.delete(t.el);
  }
  function clear(t) {
    if (st.hasHL) for (const r of t.ranges) for (const h of Object.values(st.highlights)) h.delete(r);
    t.ranges = [];
    t.shown = [];
  }
  function worth(t) {
    if (t.kind === 'plain' && t.el.tagName === 'INPUT') return /\S+\s+\S+/.test(t.text);
    return /[a-z]{2}/i.test(t.text);
  }

  let busy = Promise.resolve();
  function check(list) {
    busy = busy.then(() => run(list)).catch(err => console.warn('Grammar check failed', err));
    return busy;
  }
  async function run(list) {
    if (!alive || !settings.on) { for (const t of targets.values()) { clear(t); paint(t); } emit(); return; }
    list = list.filter(t => targets.has(t.el));
    for (const t of list) read(t);
    const todo = list.filter(t => worth(t));
    for (const t of list) if (!worth(t)) { clear(t); paint(t); }
    if (!todo.length) { emit(); return; }
    // One request for many fields: fields are checked on their own, but in one trip to the worker.
    const results = await lintTexts(todo.map(t => t.text));
    todo.forEach((t, i) => {
      if (!alive || !targets.has(t.el)) return;
      const now = t.kind === 'plain' ? plainText(t.el.value) : readRich(t.el).text;
      if (now !== t.text) { att.schedule(t); return; }       // typed again meanwhile
      if (t.kind === 'rich') read(t);
      t.issues = results[i];
      clear(t);
      // In rich text, runs of spaces and line breaks in the HTML source are not what people see.
      t.shown = visible(t.text, t.issues).filter(x => t.kind === 'plain' || x.problem.trim() !== '');
      paint(t);
    });
    emit();
  }
  function paint(t) {
    if (t.kind === 'plain') { paintMirror(t); return; }
    if (!st.hasHL) return;
    t.ranges = [];
    for (const x of t.shown) {
      const r = rangeFor(t, x.start, Math.max(x.end, x.start + 1));
      if (!r) continue;
      st.highlights[x.category].add(r);
      t.ranges.push(r);
      x.range = r;
    }
  }
  function emit() { for (const fn of listeners) try { fn(att); } catch (e) { console.error(e); } if (cardFor && cardFor.t.att === att && !cardFor.t.shown.includes(cardFor.x)) closeCard(); }

  // ---- events
  const start = () => { if (active) return; active = true; knowUser().then(() => { if (alive && settings.on) att.recheck(); else active = false; }); };
  function onFocusIn(e) {
    const el = e.target;
    const host = el.isContentEditable ? hostOf(el) : el;
    if (!host || !eligible(host)) return;
    const t = targetFor(host);
    read(t);
    if (t.kind === 'plain' && t.el.tagName === 'INPUT' && !worth(t)) return;   // a name or an address: no need for the checker yet
    start();
  }
  function hostOf(el) { let h = el; while (h.parentElement && h.parentElement.isContentEditable) h = h.parentElement; return h; }
  function onInput(e) {
    const el = e.target;
    if (!el || el.nodeType !== 1 || !el.isContentEditable) return;
    const host = hostOf(el);
    if (!eligible(host)) return;
    if (!active) { start(); return; }
    att.schedule(targetFor(host));
  }
  function onPlainInput(e) {
    const t = targets.get(e.currentTarget);
    if (!t) return;
    if (!active) { read(t); if (worth(t)) start(); return; }
    if (t.mirror) placeMirror(t);
    att.schedule(t);
  }
  function onPlainScroll(e) { const t = targets.get(e.currentTarget); if (t) placeMirror(t); }
  function plainIssueAt(t, pos) { return t.shown.find(x => pos >= x.start && pos <= Math.max(x.end, x.start + 1)); }
  function onPlainCaret(e) {
    const t = targets.get(e.currentTarget);
    if (!t || !t.shown.length || t.el.selectionStart !== t.el.selectionEnd) return;
    const x = plainIssueAt(t, t.el.selectionStart);
    if (x) openCard(t, x); else if (cardFor && cardFor.t === t) closeCard();
  }
  function onPlainKey(e) { if (/^Arrow|Home|End/.test(e.key)) onPlainCaret(e); }
  function onPlainHover(e) {
    const t = targets.get(e.currentTarget);
    if (!t || !t.mirror || !t.shown.length) return;
    const span = [...t.mirror.querySelectorAll('.cms-gr-u')].find(s => { const r = s.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top - 2 && e.clientY <= r.bottom + 4; });
    hoverTo(t, span ? t.shown[Number(span.dataset.i)] : null);
  }
  function hoverTo(t, x) {
    if (cardFor && cardFor.x === x) { clearTimeout(hoverTimer); return; }
    clearTimeout(hoverTimer);
    if (x) hoverTimer = setTimeout(() => openCard(t, x), 300);
    else if (cardFor && cardFor.hover) hoverTimer = setTimeout(closeCard, 400);
  }
  function onLeave() { if (cardFor && cardFor.hover) { clearTimeout(hoverTimer); hoverTimer = setTimeout(closeCard, 400); } }

  // Rich text: find the issue under the pointer from the highlighted ranges' boxes.
  function richIssueAt(e) {
    const el = e.target && e.target.nodeType === 1 ? e.target : null;
    const hostEl = el && el.isContentEditable ? hostOf(el) : null;
    const t = hostEl && targets.get(hostEl);
    if (!t || !t.shown.length) return null;
    for (const x of t.shown) {
      if (!x.range) continue;
      for (const r of x.range.getClientRects()) if (e.clientX >= r.left - 1 && e.clientX <= r.right + 1 && e.clientY >= r.top - 1 && e.clientY <= r.bottom + 5) return { t, x };
    }
    return { t, x: null };
  }
  let raf = 0, lastMove = null;
  function onMove(e) {
    lastMove = e;
    if (raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      const hit = richIssueAt(lastMove);
      if (hit) hoverTo(hit.t, hit.x);
    });
  }
  function onClick(e) {
    if (e.target && targets.has(e.target) && targets.get(e.target).kind === 'plain') return;   // its own click handler decides
    const hit = richIssueAt(e);
    if (hit && hit.x) openCard(hit.t, hit.x);
    else if (cardFor && cardFor.t.att === att && !(card && card.contains(e.target))) closeCard();
  }
  function onKey(e) {
    if (e.key === 'Escape' && cardFor) { closeCard(); return; }
    // Alt+Enter (Option+Enter) on a marked word opens its card with the keyboard.
    if (e.key === 'Enter' && e.altKey && cardFor == null) {
      const sel = doc.defaultView.getSelection();
      if (!sel || !sel.rangeCount) return;
      const el = sel.anchorNode && (sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement);
      const t = el && el.isContentEditable && targets.get(hostOf(el));
      const x = t && t.shown.find(i => i.range && i.range.isPointInRange(sel.anchorNode, sel.anchorOffset));
      if (x) { e.preventDefault(); e.stopPropagation(); openCard(t, x, { focus: true }); }
    }
  }
  function onScroll() {
    if (cardFor && cardFor.t.att === att) placeCard(cardFor.t, cardFor.x);
    for (const t of targets.values()) if (t.mirror) placeMirror(t);
  }
  const mo = new doc.defaultView.MutationObserver(muts => {
    let rescan = false;
    const touched = new Set();
    for (const m of muts) {
      if (m.type === 'childList' && [...m.addedNodes, ...m.removedNodes].some(n => n.nodeType === 1)) rescan = true;
      if (m.type === 'attributes') rescan = true;
      const n = m.target.nodeType === 1 ? m.target : m.target.parentElement;
      if (n && n.isContentEditable) { const h = hostOf(n); if (targets.has(h)) touched.add(targets.get(h)); }
    }
    if (rescan) {
      const before = new Set(targets.keys());
      scan();
      if (active) { const added = [...targets.values()].filter(t => !before.has(t.el)); if (added.length) check(added); }
    }
    // React and other editors re-render text nodes: check the field again (unchanged text costs nothing).
    // When the underlines lost their text but the words are ones already checked, redraw them now.
    if (active) for (const t of touched) {
      const broken = t.ranges.some(r => r.collapsed || !r.startContainer.isConnected);
      if (broken && cache.has(readRich(t.el).text)) att.schedule(t, 0);
      else att.schedule(t, PAUSE, true);
    }
  });
  mo.observe(root, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['contenteditable', 'readonly', 'disabled', 'data-grammar'] });
  doc.addEventListener('focusin', onFocusIn, true);
  doc.addEventListener('input', onInput, true);
  doc.addEventListener('mousemove', onMove, true);
  doc.addEventListener('click', onClick);
  doc.addEventListener('keydown', onKey, true);
  doc.addEventListener('scroll', onScroll, true);
  doc.defaultView.addEventListener('resize', onScroll);
  // Fields move when dialogs open or the layout changes; keep the copies over them.
  const tick = setInterval(() => { for (const t of targets.values()) if (t.mirror) placeMirror(t); }, 400);

  function reveal(t, x, { card: withCard = true, ai = false } = {}) {
    const r = t.kind === 'rich' ? rangeFor(t, x.start, Math.max(x.end, x.start + 1)) : null;
    (r ? r.startContainer.parentElement : t.el).scrollIntoView({ block: 'center', behavior: 'instant' });
    if (t.kind === 'rich' && r) {
      t.el.focus({ preventScroll: true });
      const sel = doc.defaultView.getSelection(); sel.removeAllRanges();
      const c = r.cloneRange(); c.collapse(false); sel.addRange(c);
    } else if (t.kind === 'plain') { t.el.focus({ preventScroll: true }); t.el.setSelectionRange(x.end, x.end); placeMirror(t); }
    if (withCard) requestAnimationFrame(() => openCard(t, x, { focus: true, ai }));
    else setActive(t, x);
  }

  function detach() {
    if (!alive) return;
    alive = false;
    attachments.delete(att);
    mo.disconnect();
    clearInterval(tick);
    for (const t of [...targets.values()]) drop(t);
    doc.removeEventListener('focusin', onFocusIn, true);
    doc.removeEventListener('input', onInput, true);
    doc.removeEventListener('mousemove', onMove, true);
    doc.removeEventListener('click', onClick);
    doc.removeEventListener('keydown', onKey, true);
    doc.removeEventListener('scroll', onScroll, true);
    try { doc.defaultView.removeEventListener('resize', onScroll); } catch (e) { /* frame gone */ }
    if (cardFor && cardFor.t.att === att) closeCard();
    releaseDoc(doc);
    listeners.clear();
    for (const a of attachments) if (a.doc === doc && a.root.contains(root)) { a.rescan(); a.recheck(); }
  }

  attachments.add(att);
  for (const a of attachments) if (a !== att && a.doc === doc && a.root !== root && a.root.contains(root)) a.rescan();
  scan();
  if (active && settings.on) att.recheck();
  return att;
}

// Start loading the checker now (for a panel that lists issues before anyone types).
export function grammarAttachments() { return [...attachments]; }
export function startGrammar() { return engine().then(() => true); }
export function grammarLabel(category) { return CATEGORY_LABEL[category] || 'Grammar'; }

// Clicks outside the card close it.
document.addEventListener('pointerdown', e => { if (card && !card.hidden && !card.contains(e.target) && !(e.target.closest && e.target.closest('.cms-gr-panel'))) { const c = cardFor; if (c && c.t.doc === document && (c.t.el === e.target)) return; closeCard(); } }, true);
document.addEventListener('keydown', e => { if (e.key === 'Escape' && card && !card.hidden) closeCard(); });
