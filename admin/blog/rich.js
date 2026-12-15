// A writing editor: headings, lists, quotes, code, links, pictures, embeds, tables, callouts, and the HTML when needed.
import { esc, h, formBox, fail } from '../common.js';
import { pickMedia } from '../media.js';
import { toPreview, fromPreview } from './shared.js';

const I = {
  bold: '<path d="M7 5h6a3.5 3.5 0 0 1 0 7H7zM7 12h7a3.5 3.5 0 0 1 0 7H7z"/>',
  italic: '<path d="M14 5h-4M14 19h-4M14 5l-4 14"/>',
  strike: '<path d="M5 12h14M16 7a4 3 0 0 0-8 0c0 4 8 3 8 7a4 3 0 0 1-8 0"/>',
  code: '<path d="m9 8-4 4 4 4M15 8l4 4-4 4"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  unlink: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1M3 3l18 18"/>',
  ul: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
  ol: '<path d="M10 6h10M10 12h10M10 18h10M4 5l1-1v4M4 14h2l-2 3h2"/>',
  quote: '<path d="M7 7h4v5c0 3-2 5-4 5M14 7h4v5c0 3-2 5-4 5"/>',
  callout: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M8 10h8M8 14h5"/>',
  image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>',
  embed: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m10 9 5 3-5 3z"/>',
  table: '<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M3 10h18M3 15h18M9 4v16M15 4v16"/>',
  hr: '<path d="M4 12h16"/>',
  clear: '<path d="M6 5h12M12 5l-4 14M4 19l16-14"/>',
  undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
  redo: '<path d="m15 14 5-5-5-5"/><path d="M20 9H10a6 6 0 0 0 0 12h3"/>',
  html: '<path d="m8 8-5 4 5 4M16 8l5 4-5 4M14 5l-4 14"/>',
};
const svg = n => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[n]}</svg>`;

const KEEP = new Set(['P', 'BR', 'H2', 'H3', 'H4', 'STRONG', 'B', 'EM', 'I', 'S', 'DEL', 'CODE', 'PRE', 'A', 'UL', 'OL', 'LI', 'BLOCKQUOTE',
  'TABLE', 'THEAD', 'TBODY', 'TR', 'TH', 'TD', 'IMG', 'FIGURE', 'FIGCAPTION', 'HR', 'SUB', 'SUP', 'MARK']);
const ATTRS = { A: ['href'], IMG: ['src', 'alt'], TD: ['colspan', 'rowspan'], TH: ['colspan', 'rowspan'] };

// Pasted HTML from Word, Google Docs or a web page, without its styles and scripts.
export function cleanPaste(html) {
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const out = document.createElement('div');
  const walk = (from, to) => {
    for (const n of from.childNodes) {
      if (n.nodeType === 3) { to.append(n.textContent); continue; }
      if (n.nodeType !== 1 || /^(SCRIPT|STYLE|META|LINK|TITLE|SVG|NOSCRIPT)$/.test(n.tagName)) continue;
      let tag = n.tagName === 'H1' ? 'H2' : /^H[5-6]$/.test(n.tagName) ? 'H4' : n.tagName;
      if (tag === 'DIV' && !n.closest('li, td, th')) tag = 'P';
      if (!KEEP.has(tag)) { walk(n, to); continue; }
      const el = document.createElement(tag);
      for (const a of ATTRS[tag] || []) {
        const v = n.getAttribute(a);
        if (v && !/^\s*(javascript|data|vbscript):/i.test(v)) el.setAttribute(a, v);
      }
      walk(n, el);
      to.append(el);
    }
  };
  walk(doc.body, out);
  out.querySelectorAll('p:empty').forEach(p => p.remove());
  return out.innerHTML;
}

export function toEmbed(url) {
  try {
    const u = new URL(url.trim());
    const host = u.hostname.replace(/^www\./, '');
    let src = '';
    if (host === 'youtu.be') src = `https://www.youtube-nocookie.com/embed/${u.pathname.slice(1)}`;
    else if (host.endsWith('youtube.com') && u.searchParams.get('v')) src = `https://www.youtube-nocookie.com/embed/${u.searchParams.get('v')}`;
    else if (host.endsWith('youtube.com') && u.pathname.startsWith('/embed/')) src = url;
    else if (host === 'vimeo.com') src = `https://player.vimeo.com/video/${u.pathname.split('/').filter(Boolean)[0]}`;
    else if (host === 'loom.com' && u.pathname.startsWith('/share/')) src = `https://www.loom.com/embed/${u.pathname.split('/')[2]}`;
    else if (host === 'figma.com') src = `https://www.figma.com/embed?embed_host=share&url=${encodeURIComponent(url)}`;
    else if (u.protocol === 'https:') src = url;
    return src;
  } catch (e) { return ''; }
}

export function richEditor({ html = '', placeholder = 'Start writing…', onChange = () => {}, minHeight = 420 } = {}) {
  const el = h(`<div class="rte">
    <div class="rte__bar" role="toolbar" aria-label="Formatting">
      <select class="input rte__block" aria-label="Text style">
        <option value="p">Paragraph</option><option value="h2">Heading</option><option value="h3">Subheading</option><option value="h4">Small heading</option>
        <option value="blockquote">Quote</option><option value="pre">Code block</option></select>
      <span class="rte__sep"></span>
      <button type="button" data-cmd="bold" title="Bold (⌘B)" aria-label="Bold">${svg('bold')}</button>
      <button type="button" data-cmd="italic" title="Italic (⌘I)" aria-label="Italic">${svg('italic')}</button>
      <button type="button" data-cmd="strikeThrough" title="Strikethrough" aria-label="Strikethrough">${svg('strike')}</button>
      <button type="button" data-cmd="code" title="Code" aria-label="Inline code">${svg('code')}</button>
      <span class="rte__sep"></span>
      <button type="button" data-cmd="link" title="Link (⌘K)" aria-label="Link">${svg('link')}</button>
      <button type="button" data-cmd="unlink" title="Remove link" aria-label="Remove link">${svg('unlink')}</button>
      <span class="rte__sep"></span>
      <button type="button" data-cmd="insertUnorderedList" title="Bulleted list" aria-label="Bulleted list">${svg('ul')}</button>
      <button type="button" data-cmd="insertOrderedList" title="Numbered list" aria-label="Numbered list">${svg('ol')}</button>
      <button type="button" data-cmd="quote" title="Quote" aria-label="Quote">${svg('quote')}</button>
      <button type="button" data-cmd="callout" title="Callout box" aria-label="Callout">${svg('callout')}</button>
      <span class="rte__sep"></span>
      <button type="button" data-cmd="image" title="Picture" aria-label="Picture">${svg('image')}</button>
      <button type="button" data-cmd="embed" title="Video or embed (YouTube, Vimeo, Loom, Figma…)" aria-label="Embed">${svg('embed')}</button>
      <button type="button" data-cmd="table" title="Table" aria-label="Table">${svg('table')}</button>
      <button type="button" data-cmd="insertHorizontalRule" title="Divider" aria-label="Divider">${svg('hr')}</button>
      <span class="rte__sep"></span>
      <button type="button" data-cmd="removeFormat" title="Plain text" aria-label="Plain text">${svg('clear')}</button>
      <button type="button" data-cmd="undo" title="Undo (⌘Z)" aria-label="Undo">${svg('undo')}</button>
      <button type="button" data-cmd="redo" title="Redo (⇧⌘Z)" aria-label="Redo">${svg('redo')}</button>
      <span class="grow"></span>
      <span class="hint rte__words"></span>
      <button type="button" data-cmd="source" title="Edit the HTML" aria-label="HTML" class="rte__src-btn">${svg('html')}</button>
    </div>
    <div class="rte__area b-prose" contenteditable="true" role="textbox" aria-multiline="true" aria-label="Body" data-placeholder="${esc(placeholder)}"></div>
    <textarea class="rte__source code-area" hidden spellcheck="false" aria-label="HTML"></textarea>
  </div>`);
  const area = el.querySelector('.rte__area'), source = el.querySelector('.rte__source'), block = el.querySelector('.rte__block');
  area.style.minHeight = minHeight + 'px';
  let range = null;
  const setHTML = v => { area.innerHTML = toPreview(v || '') || '<p><br></p>'; count(); };
  const getHTML = () => (source.hidden ? fromPreview(area.innerHTML) : source.value)
    .replace(/\sstyle="[^"]*"/g, '').replace(/<p><br><\/p>$/, '').replace(/&nbsp;/g, ' ').trim();
  const count = () => { const n = (area.innerText || '').trim().split(/\s+/).filter(Boolean).length; el.querySelector('.rte__words').textContent = `${n} words · ${Math.max(1, Math.ceil(n / 225))} min`; };
  const changed = () => { count(); onChange(); };
  setHTML(html);

  const save = () => { const s = getSelection(); if (s.rangeCount && area.contains(s.anchorNode)) range = s.getRangeAt(0).cloneRange(); };
  const restore = () => { area.focus(); if (range) { const s = getSelection(); s.removeAllRanges(); s.addRange(range); } };
  document.addEventListener('selectionchange', () => {
    if (!area.contains(getSelection().anchorNode)) return;
    save();
    let n = getSelection().anchorNode; n = n && (n.nodeType === 1 ? n : n.parentElement);
    const b = n && n.closest('h2, h3, h4, blockquote, pre, p, li');
    block.value = b && ['H2', 'H3', 'H4', 'BLOCKQUOTE', 'PRE'].includes(b.tagName) ? b.tagName.toLowerCase() : 'p';
    el.querySelectorAll('[data-cmd=bold],[data-cmd=italic],[data-cmd=insertUnorderedList],[data-cmd=insertOrderedList]').forEach(btn => {
      try { btn.classList.toggle('on', document.queryCommandState(btn.dataset.cmd)); } catch (e) { /* ignore */ }
    });
  });
  try { document.execCommand('defaultParagraphSeparator', false, 'p'); } catch (e) { /* older browsers */ }
  const insert = html_ => { restore(); document.execCommand('insertHTML', false, html_); changed(); };

  const commands = {
    async link() {
      const s = getSelection();
      const a = s.anchorNode && (s.anchorNode.nodeType === 1 ? s.anchorNode : s.anchorNode.parentElement).closest('a');
      const v = await formBox(a ? 'Change link' : 'Add a link', [
        { name: 'url', label: 'Link goes to', value: a ? a.getAttribute('href') : '', placeholder: '/pricing or https://…' },
        { name: 'blank', label: 'Open in a new tab', type: 'checkbox', value: a ? a.target === '_blank' : false }], { ok: 'Save link' });
      if (!v) return;
      restore();
      if (a) { a.setAttribute('href', v.url); if (v.blank) a.target = '_blank'; else a.removeAttribute('target'); }
      else if (getSelection().isCollapsed) document.execCommand('insertHTML', false, `<a href="${esc(v.url)}"${v.blank ? ' target="_blank"' : ''}>${esc(v.url)}</a>`);
      else {
        document.execCommand('createLink', false, v.url);
        const made = getSelection().anchorNode && getSelection().anchorNode.parentElement && getSelection().anchorNode.parentElement.closest('a');
        if (made && v.blank) made.target = '_blank';
      }
      changed();
    },
    code() {
      restore();
      const s = getSelection();
      const inCode = s.anchorNode && (s.anchorNode.nodeType === 1 ? s.anchorNode : s.anchorNode.parentElement).closest('code');
      if (inCode && !inCode.closest('pre')) { inCode.replaceWith(document.createTextNode(inCode.textContent)); changed(); return; }
      const t = s.toString();
      if (t) document.execCommand('insertHTML', false, `<code>${esc(t)}</code>`);
      changed();
    },
    quote() { restore(); document.execCommand('formatBlock', false, 'blockquote'); changed(); },
    callout() { const t = getSelection().toString(); insert(`<aside class="callout"><p>${esc(t) || 'Note: '}</p></aside><p><br></p>`); },
    async image() {
      const item = await pickMedia({ kind: 'image', title: 'Choose a picture' });
      if (!item) return;
      const v = await formBox('Describe the picture', [
        { name: 'alt', label: 'What the picture shows', hint: 'Read aloud by screen readers and used by search engines.' },
        { name: 'caption', label: 'Caption (optional)' }], { ok: 'Add picture' });
      if (!v) return;
      insert(`<figure><img src="${esc('/admin/preview' + item.url)}" alt="${esc(v.alt)}">${v.caption ? `<figcaption>${esc(v.caption)}</figcaption>` : ''}</figure><p><br></p>`);
    },
    async embed() {
      const v = await formBox('Embed a video or page', [{ name: 'url', label: 'Address', placeholder: 'https://www.youtube.com/watch?v=…',
        hint: 'YouTube, Vimeo, Loom, Figma, Google Docs and Maps, Spotify, CodePen and similar.' }, { name: 'title', label: 'What it is (for screen readers)' }], { ok: 'Embed' });
      if (!v || !v.url) return;
      const src = toEmbed(v.url);
      if (!src) { fail(new Error('That address cannot be embedded')); return; }
      insert(`<figure class="embed"><iframe src="${esc(src)}" title="${esc(v.title || 'Embedded content')}" allow="fullscreen; picture-in-picture" allowfullscreen loading="lazy"></iframe></figure><p><br></p>`);
    },
    async table() {
      const v = await formBox('Add a table', [{ name: 'rows', label: 'Rows', value: '3' }, { name: 'cols', label: 'Columns', value: '3' },
        { name: 'head', label: 'First row is a header', type: 'checkbox', value: true }], { ok: 'Add table' });
      if (!v) return;
      const r = Math.min(30, Math.max(1, +v.rows || 3)), c = Math.min(8, Math.max(1, +v.cols || 3));
      const row = tag => `<tr>${Array.from({ length: c }, () => `<${tag}><br></${tag}>`).join('')}</tr>`;
      insert(`<table>${v.head ? `<thead>${row('th')}</thead>` : ''}<tbody>${Array.from({ length: v.head ? r - 1 || 1 : r }, () => row('td')).join('')}</tbody></table><p><br></p>`);
    },
    source() {
      const toSource = source.hidden;
      if (toSource) { source.value = getHTML(); source.style.minHeight = Math.max(minHeight, area.offsetHeight) + 'px'; }
      else setHTML(source.value);
      source.hidden = !toSource; area.hidden = toSource;
      el.querySelectorAll('.rte__bar button:not(.rte__src-btn), .rte__block').forEach(b => { b.disabled = toSource; });
      el.querySelector('.rte__src-btn').classList.toggle('on', toSource);
      changed();
    },
  };
  el.querySelector('.rte__bar').addEventListener('mousedown', e => { if (e.target.closest('button')) e.preventDefault(); });
  el.querySelector('.rte__bar').addEventListener('click', e => {
    const b = e.target.closest('[data-cmd]');
    if (!b) return;
    const c = b.dataset.cmd;
    if (commands[c]) { Promise.resolve(commands[c]()).catch(fail); return; }
    restore(); document.execCommand(c, false, null); changed();
  });
  block.addEventListener('change', () => { restore(); document.execCommand('formatBlock', false, block.value); changed(); });
  area.addEventListener('input', changed);
  source.addEventListener('input', onChange);
  area.addEventListener('paste', e => {
    const html_ = e.clipboardData.getData('text/html'), text = e.clipboardData.getData('text/plain');
    e.preventDefault();
    if (html_) document.execCommand('insertHTML', false, cleanPaste(html_));
    else document.execCommand('insertText', false, text);
    changed();
  });
  area.addEventListener('keydown', e => {
    const mod = e.metaKey || e.ctrlKey;
    if (mod && e.key.toLowerCase() === 'k') { e.preventDefault(); save(); commands.link().catch(fail); }
  });
  area.addEventListener('click', e => { if (e.target.closest('a')) e.preventDefault(); });
  return {
    el, getHTML, setHTML, focus: () => area.focus(),
    insertHTML: v => { restore(); document.execCommand('insertHTML', false, toPreview(v)); changed(); },
    selectedText: () => (area.contains(getSelection().anchorNode) ? getSelection().toString() : ''),
    replaceSelection: v => { restore(); document.execCommand('insertHTML', false, toPreview(v)); changed(); },
  };
}
