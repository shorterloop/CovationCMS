// The body of a post, resource or glossary term, as HTML (what is stored and published) and as the writing editor's
// document (Lexical JSON, what admin/blog/koenig.js edits).
//
//   htmlToDoc(html)   any stored body (plain HTML, older block markup, or what docToHtml wrote) as a document
//   docToHtml(doc)    a document as clean HTML: the same markup features/blog.py's cleaner keeps, with neutral
//                     cms-* classes for cards (cms-card, cms-image, cms-gallery, cms-embed, cms-callout …)
//   toPreviewDoc / fromPreviewDoc   the document with drafts' files shown from /admin/preview/…, and back
//   embedFor(url)     the player for an address on the embed hosts (YouTube, Vimeo, Loom, Spotify, X, Maps, CodePen…)
//
// Nothing here runs a script or loads anything: it only reads HTML through DOMParser and writes strings.

// ---------------------------------------------------------------- addresses

const MEDIA_EXT = 'webp|png|jpe?g|gif|svg|avif|ico|bmp|tiff?|mp4|webm|mov|m4v|mp3|wav|ogg|m4a|pdf|zip|docx?|xlsx?|pptx?|csv|txt|epub';
const TO_PREVIEW = new RegExp(`(["'(=]\\s*)/(?!/|preview/|admin/preview/)([^"'()\\s<>]+\\.(?:${MEDIA_EXT}))(?=["')?#\\s])`, 'gi');
export const toPreviewHtml = html => String(html || '').replace(TO_PREVIEW, '$1/admin/preview/$2');
export const fromPreviewHtml = html => String(html || '').replace(/(["'(=]\s*)\/(?:admin\/)?preview\//g, '$1/');
export const previewUrl = u => (typeof u === 'string' && u.startsWith('/') && !u.startsWith('//') && !/^\/(admin\/)?preview\//.test(u) ? '/admin/preview' + u : u);
export const siteUrl = u => (typeof u === 'string' ? u.replace(/^\/(?:admin\/)?preview\//, '/') : u);

// Fields of cards that hold an address of a file, and fields that hold HTML.
const URL_FIELDS = new Set(['src', 'thumbnailSrc', 'customThumbnailSrc', 'backgroundImageSrc', 'thumbnail', 'icon', 'imageSrc']);
const HTML_FIELDS = new Set(['html', 'caption', 'calloutText', 'heading', 'content', 'header', 'subheader', 'markdown', 'fileCaption']);
function mapDoc(v, urlFn, htmlFn, key = '') {
  if (Array.isArray(v)) return v.map(x => mapDoc(x, urlFn, htmlFn, key));
  if (v && typeof v === 'object') {
    const out = {};
    for (const [k, x] of Object.entries(v)) out[k] = mapDoc(x, urlFn, htmlFn, k);
    return out;
  }
  if (typeof v !== 'string') return v;
  if (URL_FIELDS.has(key)) return urlFn(v);
  if (HTML_FIELDS.has(key)) return htmlFn(v);
  return v;
}
export const toPreviewDoc = doc => mapDoc(doc, previewUrl, toPreviewHtml);
export const fromPreviewDoc = doc => mapDoc(doc, siteUrl, fromPreviewHtml);

// ---------------------------------------------------------------- embeds

// Hosts an <iframe> may come from: the same list as EMBED_HOSTS in features/blog.py.
const EMBED_HOSTS = ['youtube.com', 'youtube-nocookie.com', 'player.vimeo.com', 'loom.com', 'figma.com', 'docs.google.com', 'google.com',
  'open.spotify.com', 'codepen.io', 'w.soundcloud.com', 'fast.wistia.net', 'slideshare.net', 'airtable.com', 'miro.com', 'calendly.com',
  'typeform.com', 'app.supademo.com', 'app.arcade.software', 'platform.twitter.com'];
export function embedHostOk(src) {
  try {
    const u = new URL(String(src).trim());
    return u.protocol === 'https:' && EMBED_HOSTS.some(h => u.hostname === h || u.hostname.endsWith('.' + h));
  } catch (err) { return false; }
}

// The player for an address, like embed_iframe() in features/blog.py. null when the address is not on an embed host.
export function embedFor(url) {
  let u;
  try { u = new URL(String(url).trim()); } catch (err) { return null; }
  if (u.protocol !== 'https:') return null;
  const host = u.hostname.replace(/^www\./, '');
  const path = u.pathname;
  let src = '', w = 560, ht = 315, title = host, type = 'rich';
  const tweet = (host === 'twitter.com' || host === 'x.com') && path.match(/\/status(?:es)?\/(\d+)/);
  if (tweet) { src = `https://platform.twitter.com/embed/Tweet.html?id=${tweet[1]}`; w = 550; ht = 600; title = 'Post on X'; }
  else if (host === 'youtu.be' && path.replace(/\//g, '')) { src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(path.split('/')[1])}`; title = 'YouTube video'; type = 'video'; }
  else if (host.endsWith('youtube.com') && u.searchParams.get('v')) { src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(u.searchParams.get('v'))}`; title = 'YouTube video'; type = 'video'; }
  else if ((host.endsWith('youtube.com') || host.endsWith('youtube-nocookie.com')) && /^\/(embed|shorts)\/[\w-]+/.test(path)) { src = `https://www.youtube-nocookie.com/embed/${path.split('/')[2]}`; title = 'YouTube video'; type = 'video'; }
  else if (host === 'vimeo.com' && /^\/\d+/.test(path)) { src = `https://player.vimeo.com/video/${path.split('/')[1]}`; title = 'Vimeo video'; type = 'video'; }
  else if (host === 'player.vimeo.com' && /^\/video\/\d+/.test(path)) { src = u.href; title = 'Vimeo video'; type = 'video'; }
  else if (host === 'loom.com' && /^\/(share|embed)\//.test(path)) { src = `https://www.loom.com/embed/${path.split('/')[2]}`; title = 'Loom video'; type = 'video'; }
  else if (host === 'open.spotify.com') { src = 'https://open.spotify.com' + (path.startsWith('/embed/') ? path : '/embed' + path); w = 600; ht = /\/track\//.test(path) ? 152 : 352; title = 'Spotify'; }
  else if (host === 'codepen.io' && /\/(pen|embed)\//.test(path)) { src = 'https://codepen.io' + path.replace('/pen/', '/embed/') + '?default-tab=result'; w = 600; ht = 400; title = 'CodePen'; }
  else if ((host === 'google.com' && path.startsWith('/maps/embed')) || (host === 'maps.google.com' && /output=embed/.test(u.search))) { src = u.href; w = 600; ht = 450; title = 'Map'; }
  if (!src || !embedHostOk(src)) return null;
  return { type, title, url: u.href, width: w, height: ht, html: iframeHtml({ src, width: w, height: ht, title }) };
}
function iframeHtml({ src, width, height, title }) {
  return `<iframe src="${escAttr(src)}"${width ? ` width="${escAttr(width)}"` : ''}${height ? ` height="${escAttr(height)}"` : ''} title="${escAttr(title || 'Embedded content')}" loading="lazy" allow="fullscreen; picture-in-picture; encrypted-media" allowfullscreen></iframe>`;
}
// An embed's HTML reduced to one safe player (or '' when there is none).
export function safeEmbedHtml(html) {
  const f = parse(html).querySelector('iframe');
  if (!f || !embedHostOk(f.getAttribute('src'))) return '';
  const num = v => (/^\d{1,4}%?$/.test(v || '') ? v : '');
  return iframeHtml({ src: f.getAttribute('src').trim(), width: num(f.getAttribute('width')), height: num(f.getAttribute('height')), title: f.getAttribute('title') || 'Embedded content' });
}

// ---------------------------------------------------------------- small helpers

export const escText = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
export const escAttr = s => escText(s).replace(/"/g, '&quot;').replace(/'/g, '&#x27;');
const parse = html => new DOMParser().parseFromString(`<!DOCTYPE html><body>${html || ''}</body>`, 'text/html').body;
const safeHref = v => {
  const s = String(v || '').trim();
  const low = s.toLowerCase().replace(/[\s\x00-\x1f]/g, '');
  return /^[a-z][a-z0-9+.-]*:/.test(low) && !/^(https?|mailto|tel):/.test(low) ? '' : s;
};
const num = v => { const n = parseInt(v, 10); return Number.isFinite(n) && n > 0 ? n : null; };
const color = v => (/^#[0-9a-f]{3,8}$/i.test(v || '') ? v : v === 'accent' ? 'var(--cms-accent,var(--blg-accent,currentColor))' : v === 'transparent' ? 'transparent' : '');
// Old block markup's wp-… classes under neutral names (wp-block-image → cms-block-image).
export const neutralClass = c => c.replace(/^wp-/, 'cms-');
export function neutralHtml(html) {
  return String(html || '').replace(/<!--[\s\S]*?-->/g, '').replace(/(\sclass=")([^"]*)(")/g, (m, a, v, b) => a + v.split(/\s+/).map(neutralClass).join(' ') + b)
    .replace(/&nbsp;/g, '\u00a0');           // as the server's cleaner writes it
}
const classes = el => [...(el.classList || [])].map(neutralClass);
const hasClass = (el, re) => classes(el).some(c => re.test(c));

// ---------------------------------------------------------------- HTML → document

const INLINE = new Set(['a', 'abbr', 'b', 'bdi', 'bdo', 'br', 'cite', 'code', 'data', 'dfn', 'em', 'i', 'kbd', 'mark', 'q', 's', 'samp', 'small',
  'span', 'strike', 'strong', 'sub', 'sup', 'time', 'tt', 'u', 'var', 'del', 'ins', 'wbr', 'font', 'label', 'big']);
const MEDIA = new Set(['img', 'iframe', 'video', 'audio', 'picture', 'object']);
const SKIP = new Set(['script', 'style', 'noscript', 'template', 'svg', 'math', 'button', 'form', 'input', 'select', 'textarea', 'canvas', 'map', 'head', 'title', 'meta', 'link']);
const FORMAT = { strong: 1, b: 1, em: 2, i: 2, s: 4, del: 4, strike: 4, u: 8, ins: 8, code: 16, kbd: 16, samp: 16, tt: 16, sub: 32, sup: 64, mark: 128 };

const textNode = (text, format = 0) => ({ detail: 0, format, mode: 'normal', style: '', text, type: 'extended-text', version: 1 });
const element = (type, children, extra = {}) => ({ children, direction: children.length ? 'ltr' : null, format: '', indent: 0, type, version: 1, ...extra });
const card = (type, data) => ({ type, version: 1, ...data });

// Inline content as a flat list of pieces: {text, format, link} | {br} | {media: element, link}.
function inlinePieces(node, format = 0, link = null, out = []) {
  if (node.nodeType === 3) { out.push({ text: node.nodeValue, format, link }); return out; }
  if (node.nodeType !== 1) return out;
  const tag = node.tagName.toLowerCase();
  if (SKIP.has(tag)) return out;
  if (tag === 'br') { out.push({ br: true, link }); return out; }
  if (MEDIA.has(tag)) { out.push({ media: node, link }); return out; }
  if (tag === 'a') {
    const href = safeHref(node.getAttribute('href'));
    if (href) link = { url: href, target: node.getAttribute('target') || null, rel: node.getAttribute('rel') || null, title: node.getAttribute('title') || null };
  }
  const f = format | (FORMAT[tag] || 0);
  for (const c of node.childNodes) inlinePieces(c, f, link, out);
  return out;
}

// Pieces → Lexical inline nodes (text, linebreak, link), whitespace collapsed the way a browser shows it.
function inlineNodes(pieces, pre = false) {
  const flat = [];
  for (const p of pieces) {
    if (p.br) { flat.push({ br: true, link: p.link }); continue; }
    let t = pre ? p.text : p.text.replace(/[ \t\n\r\f]+/g, ' ');
    if (!t) continue;
    flat.push({ text: t, format: p.format, link: p.link });
  }
  if (!pre) {
    // collapse spaces across pieces, and trim at the start, the end and around line breaks
    let prevSpace = true;
    for (const p of flat) {
      if (p.br) { prevSpace = true; continue; }
      if (prevSpace && p.text.startsWith(' ')) p.text = p.text.slice(1);
      if (p.text) prevSpace = p.text.endsWith(' ');
    }
    for (let i = flat.length - 1, nextBreak = true; i >= 0; i--) {
      const p = flat[i];
      if (p.br) { nextBreak = true; continue; }
      if (nextBreak && p.text.endsWith(' ')) p.text = p.text.slice(0, -1);
      if (p.text) nextBreak = false;
    }
  }
  const out = [];
  let curLink = null, linkNode = null;
  for (const p of flat) {
    if (!p.br && !p.text) continue;
    const n = p.br ? { type: 'linebreak', version: 1 } : textNode(p.text, p.format);
    if (p.link && !p.br) {
      if (p.link !== curLink) {
        curLink = p.link;
        linkNode = element('link', [], { rel: p.link.rel, target: p.link.target, title: p.link.title, url: p.link.url });
        out.push(linkNode);
      }
      const last = linkNode.children[linkNode.children.length - 1];
      if (last && last.type === 'extended-text' && last.format === n.format) last.text += n.text; else linkNode.children.push(n);
      linkNode.direction = 'ltr';
      continue;
    }
    curLink = null; linkNode = null;
    const last = out[out.length - 1];
    if (n.type === 'extended-text' && last && last.type === 'extended-text' && last.format === n.format) last.text += n.text;
    else out.push(n);
  }
  while (out.length && out[out.length - 1].type === 'linebreak') out.pop();
  return out;
}

const alignOf = el => {
  const st = (el.getAttribute && el.getAttribute('style')) || '';
  const m = st.match(/text-align\s*:\s*(left|center|right|justify)/i);
  if (m) return m[1].toLowerCase();
  const c = classes(el).find(x => /^has-text-align-(left|center|right|justify)$/.test(x));
  return c ? c.replace('has-text-align-', '') : '';
};

// Text and media mixed in one run: paragraphs (or headings…) for the text, cards for the pictures and players.
function textBlock(pieces, out, make) {
  let run = [];
  const flush = () => {
    const kids = inlineNodes(run);
    run = [];
    if (kids.some(k => k.type !== 'linebreak')) out.push(make(kids));
  };
  for (const p of pieces) {
    if (p.media) { flush(); const c = mediaCard(p.media, p.link); if (c) out.push(c); }
    else run.push(p);
  }
  flush();
}

const paragraph = (kids, align = '') => element('paragraph', kids, { format: align, textFormat: 0, textStyle: '' });

function imgData(img, link) {
  const src = img.getAttribute('src') || (img.getAttribute('srcset') || '').split(/\s+/)[0] || '';
  return { src, width: num(img.getAttribute('width')), height: num(img.getAttribute('height')), title: img.getAttribute('title') || '',
    alt: img.getAttribute('alt') || '', href: link ? link.url : '' };
}

function mediaCard(el, link, caption = '', fig = null) {
  const tag = el.tagName.toLowerCase();
  const wide = fig && hasClass(fig, /^(alignwide|cms-card--wide|kg-width-wide)$/) ? 'wide'
    : fig && hasClass(fig, /^(alignfull|cms-card--full|kg-width-full|w-richtext-align-fullwidth)$/) ? 'full' : 'regular';
  if (tag === 'picture') { const img = el.querySelector('img'); return img ? mediaCard(img, link, caption, fig) : null; }
  if (tag === 'img') {
    const d = imgData(el, link);
    if (!d.src) return null;
    return card('image', { ...d, caption, cardWidth: wide });
  }
  if (tag === 'iframe') {
    const src = el.getAttribute('src') || '';
    if (!embedHostOk(src)) return null;
    return card('embed', { url: src, embedType: /youtube|vimeo|loom|wistia/.test(src) ? 'video' : 'rich', html: safeEmbedHtml(el.outerHTML), metadata: {}, caption });
  }
  if (tag === 'video') {
    const src = el.getAttribute('src') || (el.querySelector('source') || { getAttribute: () => '' }).getAttribute('src') || '';
    if (!src) return null;
    return card('video', { src, caption, fileName: src.split('/').pop(), mimeType: '', width: num(el.getAttribute('width')), height: num(el.getAttribute('height')),
      duration: 0, thumbnailSrc: el.getAttribute('poster') || '', customThumbnailSrc: '', thumbnailWidth: null, thumbnailHeight: null, cardWidth: wide, loop: el.hasAttribute('loop') });
  }
  if (tag === 'audio') {
    const src = el.getAttribute('src') || (el.querySelector('source') || { getAttribute: () => '' }).getAttribute('src') || '';
    if (!src) return null;
    const title = caption ? parse(caption).textContent.trim() : src.split('/').pop().replace(/\.[^.]+$/, '').replace(/[-_]+/g, ' ');
    return card('audio', { duration: 0, mimeType: '', src, title, thumbnailSrc: '' });
  }
  if (tag === 'object') {
    const data = el.getAttribute('data') || '';
    return data ? fileCard({ src: data, title: data.split('/').pop() }) : null;
  }
  return null;
}

const fileCard = ({ src, title = '', caption = '', name = '', size = 0 }) => card('file', { src, fileTitle: title, fileCaption: caption,
  fileName: name || decodeURIComponent(String(src).split('/').pop().split('?')[0] || ''), fileSize: size || '' });

function htmlCard(el) {
  const html = neutralHtml(el.outerHTML).trim();
  return html ? card('html', { html }) : null;
}

// HTML of an element's children with their inline formatting kept (for captions and card text).
function innerInline(el) {
  return el ? inlineHtml(inlineNodes(inlinePieces(el))) : '';
}

function listNode(el, depth = 0) {
  const ordered = el.tagName.toLowerCase() === 'ol';
  const items = [];
  let n = 0;
  for (const li of el.children) {
    if (li.tagName.toLowerCase() !== 'li') continue;
    const pieces = [], nested = [];
    for (const c of li.childNodes) {
      const t = c.nodeType === 1 ? c.tagName.toLowerCase() : '';
      if (t === 'ul' || t === 'ol') nested.push(c);
      else if (t === 'p' || t === 'div') { if (pieces.length) pieces.push({ br: true, link: null }); inlinePieces(c, 0, null, pieces); }
      else inlinePieces(c, 0, null, pieces);
    }
    const kids = inlineNodes(pieces);
    if (kids.length || !nested.length) items.push(element('listitem', kids, { value: ++n, indent: depth }));
    for (const sub of nested) items.push(element('listitem', [listNode(sub, depth + 1)], { value: ++n, indent: depth }));
  }
  const start = num(el.getAttribute('start')) || 1;
  return element('list', items, { listType: ordered ? 'number' : 'bullet', start, tag: ordered ? 'ol' : 'ul' });
}
// A list the editor's list cannot hold (pictures, tables, code or quotes in an item, a reversed or lettered list): an HTML card.
const listNeedsHtml = el => !!el.querySelector('li img, li iframe, li video, li audio, li table, li pre, li blockquote, li figure, li h1, li h2, li h3, li h4, li h5, li h6')
  || el.hasAttribute('reversed') || (el.tagName.toLowerCase() === 'ol' && el.hasAttribute('type'));

function quoteNode(el, type) {
  const pieces = [];
  for (const c of el.childNodes) {
    const t = c.nodeType === 1 ? c.tagName.toLowerCase() : '';
    if (['p', 'div', 'cite', 'footer', 'figcaption'].includes(t)) { if (pieces.some(p => p.text && p.text.trim())) pieces.push({ br: true, link: null }, { br: true, link: null }); inlinePieces(c, 0, null, pieces); }
    else inlinePieces(c, 0, null, pieces);
  }
  return element(type, inlineNodes(pieces));
}

function figureCard(fig) {
  const cap = [...fig.children].find(c => c.tagName.toLowerCase() === 'figcaption');
  const caption = innerInline(cap);
  if (fig.querySelector('table')) return htmlCard(fig);
  if (hasClass(fig, /gallery/) || fig.querySelectorAll('img').length > 1) {
    const imgs = [...fig.querySelectorAll('img')].map((img, i) => {
      const a = img.closest('a');
      const d = imgData(img, a && a.getAttribute('href') ? { url: safeHref(a.getAttribute('href')) } : null);
      const inner = img.closest('figure') !== fig ? img.closest('figure').querySelector('figcaption') : null;
      return { ...d, caption: innerInline(inner), row: Math.floor(i / 3), fileName: d.src.split('/').pop() };
    }).filter(x => x.src);
    return imgs.length ? card('gallery', { images: imgs, caption }) : null;
  }
  if (fig.querySelector('blockquote')) {
    const q = quoteNode(fig.querySelector('blockquote'), 'aside');
    return q;
  }
  const pre = fig.querySelector('pre');
  if (pre) return codeCard(pre, caption);
  const media = fig.querySelector('img, iframe, video, audio, picture, object');
  if (media) {
    const a = media.closest('a');
    const link = a && fig.contains(a) && safeHref(a.getAttribute('href')) ? { url: safeHref(a.getAttribute('href')) } : null;
    return mediaCard(media, link, caption, fig);
  }
  // an embed block whose address is its text (older block markup)
  const wrap = fig.querySelector('.wp-block-embed__wrapper, .cms-block-embed__wrapper');
  if (wrap && /^https:\/\/\S+$/.test(wrap.textContent.trim())) {
    const url = wrap.textContent.trim(), em = embedFor(url);
    return em ? card('embed', { url, embedType: em.type, html: em.html, metadata: {}, caption }) : bookmarkFor(url, caption);
  }
  if (!fig.textContent.trim()) return null;
  return htmlCard(fig);
}
const bookmarkFor = (url, caption = '') => card('bookmark', { url, metadata: { icon: '', title: url, description: '', author: '', publisher: '', thumbnail: '' }, caption });

function codeCard(pre, caption = '') {
  const code = pre.querySelector('code') || pre;
  const lang = (classes(code).find(c => /^(language|lang)-/.test(c)) || '').replace(/^(language|lang)-/, '');
  let text = code.textContent.replace(/ /g, ' ');
  text = text.replace(/^\n/, '').replace(/\n$/, '');
  return card('codeblock', { code: text, language: lang, caption });
}

function convertChildren(parent, out) {
  let run = [];
  const flush = () => { if (run.length) textBlock(run, out, kids => paragraph(kids)); run = []; };
  for (const n of parent.childNodes) {
    if (n.nodeType === 3) { run.push({ text: n.nodeValue, format: 0, link: null }); continue; }
    if (n.nodeType !== 1) continue;
    const tag = n.tagName.toLowerCase();
    if (SKIP.has(tag)) continue;
    if (INLINE.has(tag) || MEDIA.has(tag)) {
      // a link around a block (a picture in a div) is still inline here; pictures inside are lifted out as cards
      inlinePieces(n, 0, null, run);
      continue;
    }
    flush();
    convertBlock(n, out);
  }
  flush();
}

function convertBlock(el, out) {
  const tag = el.tagName.toLowerCase();
  const cls = classes(el);
  const has = re => cls.some(c => re.test(c));
  const push = n => { if (n) out.push(n); };
  if (/^h[1-6]$/.test(tag)) {
    const level = tag === 'h1' ? 'h2' : tag;
    return textBlock(inlinePieces(el), out, kids => element('extended-heading', kids, { tag: level, format: alignOf(el) }));
  }
  if (tag === 'p') return textBlock(inlinePieces(el), out, kids => paragraph(kids, alignOf(el)));
  if (tag === 'ul' || tag === 'ol') return push(listNeedsHtml(el) ? htmlCard(el) : listNode(el));
  if (tag === 'blockquote') {
    if (el.querySelector('ul, ol, h1, h2, h3, h4, h5, h6, img, table, pre, iframe')) return push(htmlCard(el));
    return push(quoteNode(el, has(/^(cms-quote-alt|cms-block-pullquote|is-style-large|kg-blockquote-alt)$/) ? 'aside' : 'extended-quote'));
  }
  if (tag === 'pre') return push(has(/^cms-block-verse$/) ? htmlCard(el) : codeCard(el));
  if (tag === 'hr') return push(card('horizontalrule', {}));
  if (tag === 'figure') {
    if (has(/^cms-bookmark$/)) return push(bookmarkFromHtml(el));
    if (has(/^cms-block-pullquote$/) && el.querySelector('blockquote')) return push(quoteNode(el.querySelector('blockquote'), 'aside'));
    return push(figureCard(el));
  }
  if (tag === 'table') return push(htmlCard(el));
  if (tag === 'details') {
    if (el.querySelector('img, iframe, video, audio, table, figure, pre')) return push(htmlCard(el));
    const sum = el.querySelector('summary');
    const body = el.cloneNode(true);
    body.querySelector('summary')?.remove();
    const inner = body.querySelector(':scope > .cms-toggle__content') || body;
    return push(card('toggle', { heading: innerInline(sum), content: docToHtml({ root: { children: htmlToNodes(inner) } }) }));
  }
  // cards written by docToHtml, and the older editor's blocks
  if (has(/^(cms-callout|kg-callout-card)$/) || el.hasAttribute('data-callout') || (tag === 'aside' && has(/^callout$/))) {
    if (el.querySelector('ul, ol, h1, h2, h3, h4, h5, h6, img, table, pre, iframe, blockquote')) return push(htmlCard(el));
    const emoji = el.querySelector('.cms-callout__emoji');
    const text = el.querySelector('.cms-callout__text') || el;
    const bg = (cls.find(c => /^cms-callout--/.test(c)) || '').replace('cms-callout--', '') || 'blue';
    const pieces = [];
    for (const c of text.childNodes) {
      if (c === emoji) continue;
      if (c.nodeType === 1 && ['p', 'div'].includes(c.tagName.toLowerCase()) && pieces.length) pieces.push({ br: true, link: null });
      inlinePieces(c, 0, null, pieces);
    }
    return push(card('callout', { calloutText: inlineHtml(inlineNodes(pieces)), calloutEmoji: emoji ? emoji.textContent.trim() : '', backgroundColor: bg }));
  }
  if (has(/^(cms-file|cms-block-file)$/)) {
    const a = el.querySelector('a[href]');
    if (!a) return push(htmlCard(el));
    const title = el.querySelector('.cms-file__title');
    const caption = el.querySelector('.cms-file__caption');
    const name = el.querySelector('.cms-file__name');
    const size = el.querySelector('.cms-file__size');
    return push(fileCard({ src: safeHref(a.getAttribute('href')), title: (title || a).textContent.trim(), caption: caption ? caption.textContent.trim() : '',
      name: name ? name.textContent.trim() : '', size: size ? parseSize(size.textContent) : 0 }));
  }
  if (has(/^(cms-button|cms-block-buttons|cms-block-button)$/)) {
    const links = [...el.querySelectorAll('a[href]')];
    if (!links.length || el.querySelector('img')) return push(htmlCard(el));
    const align = has(/^(cms-button--center|is-content-justification-center)$/) ? 'center' : 'left';
    for (const a of links) push(card('button', { buttonText: a.textContent.trim(), alignment: align, buttonUrl: safeHref(a.getAttribute('href')) }));
    return;
  }
  if (has(/^cms-html$/)) return push(el.innerHTML.trim() ? card('html', { html: neutralHtml(el.innerHTML).trim() }) : null);
  if (has(/^cms-markdown$/)) return convertChildren(el, out);
  if (has(/^cms-block-spacer$/)) return;
  if (has(/^cms-block-embed$/)) return push(figureCard(el));
  // a container with a look of its own (group, columns, cover, media and text, header…): kept whole as an HTML card
  const styled = cls.some(c => !/^(cms-markdown|w-richtext|w-embed)/.test(c)) || el.hasAttribute('style');
  if (styled && ['div', 'section', 'aside', 'article', 'header', 'footer', 'main', 'nav', 'dl', 'center'].includes(tag)) return push(htmlCard(el));
  if (['dl'].includes(tag)) return push(htmlCard(el));
  // plain wrappers: what is inside them
  return convertChildren(el, out);
}

function parseSize(t) {
  const m = String(t || '').match(/([\d.]+)\s*(B|KB|MB|GB)/i);
  if (!m) return 0;
  return Math.round(parseFloat(m[1]) * { B: 1, KB: 1024, MB: 1024 ** 2, GB: 1024 ** 3 }[m[2].toUpperCase()]);
}

function bookmarkFromHtml(fig) {
  const a = fig.querySelector('a[href]');
  if (!a) return htmlCard(fig);
  const q = s => { const x = fig.querySelector(s); return x ? x.textContent.trim() : ''; };
  const im = s => { const x = fig.querySelector(s); return x ? x.getAttribute('src') || '' : ''; };
  const cap = [...fig.children].find(c => c.tagName.toLowerCase() === 'figcaption');
  return card('bookmark', { url: safeHref(a.getAttribute('href')), metadata: { icon: im('.cms-bookmark__icon'), title: q('.cms-bookmark__title') || a.textContent.trim(),
    description: q('.cms-bookmark__desc'), author: q('.cms-bookmark__author'), publisher: q('.cms-bookmark__publisher'), thumbnail: im('.cms-bookmark__thumb img') }, caption: innerInline(cap) });
}

function htmlToNodes(container) {
  const out = [];
  convertChildren(container, out);
  return out;
}

export function htmlToDoc(html) {
  const children = htmlToNodes(parse(html));
  if (!children.length) children.push(paragraph([]));
  return { root: element('root', children, { direction: 'ltr' }) };
}

// ---------------------------------------------------------------- document → HTML

const WRAP = [[1, 'strong'], [2, 'em'], [8, 'u'], [4, 's'], [32, 'sub'], [64, 'sup'], [128, 'mark'], [16, 'code']];
function wrapFormat(html, format) {
  let out = html;
  for (let i = WRAP.length - 1; i >= 0; i--) {
    const [bit, tag] = WRAP[i];
    if (format & bit) out = `<${tag}>${out}</${tag}>`;
  }
  return out;
}

function inlineHtml(nodes = []) {
  let out = '';
  for (let i = 0; i < nodes.length; i++) {
    const n = nodes[i];
    if (!n) continue;
    if (n.type === 'linebreak') { out += '<br>'; continue; }
    if (n.type === 'tab') { out += '\t'; continue; }
    if (n.type === 'link' || n.type === 'autolink') {
      const href = safeHref(n.url);
      const inner = inlineHtml(n.children);
      if (!href) { out += inner; continue; }
      const blank = n.target === '_blank';
      out += `<a href="${escAttr(href)}"${blank ? ' target="_blank"' : ''}${blank ? ' rel="noopener noreferrer"' : n.rel ? ` rel="${escAttr(n.rel)}"` : ''}${n.title ? ` title="${escAttr(n.title)}"` : ''}>${inner}</a>`;
      continue;
    }
    if (typeof n.text === 'string') {
      // neighbours with the same formatting are one run
      let text = n.text, j = i;
      while (nodes[j + 1] && typeof nodes[j + 1].text === 'string' && !nodes[j + 1].children && (nodes[j + 1].format || 0) === (n.format || 0)) text += nodes[++j].text;
      i = j;
      if (text) out += wrapFormat(escText(text), n.format || 0);
      continue;
    }
    if (n.children) out += inlineHtml(n.children);
  }
  return out;
}

// HTML from a nested editor (caption, callout text, toggle heading): inline only, paragraphs joined by line breaks.
function normInline(html) {
  if (!html) return '';
  const body = parse(html);
  const pieces = [];
  for (const c of body.childNodes) {
    if (c.nodeType === 1 && /^(p|div|h[1-6]|blockquote|li)$/i.test(c.tagName) && pieces.some(p => p.text && p.text.trim() || p.br)) pieces.push({ br: true, link: null });
    inlinePieces(c, 0, null, pieces);
  }
  return inlineHtml(inlineNodes(pieces.filter(p => !p.media)));
}
const styleAttr = parts => { const s = parts.filter(Boolean).join(';'); return s ? ` style="${escAttr(s)}"` : ''; };
const alignStyle = f => (['center', 'right', 'justify'].includes(f) ? `text-align:${f}` : '');
const isEmptyInline = h => /^(\s|<br>)*$/.test(h);

function listHtml(n) {
  const tag = n.tag === 'ol' || n.listType === 'number' ? 'ol' : 'ul';
  const start = tag === 'ol' && n.start && n.start !== 1 ? ` start="${escAttr(n.start)}"` : '';
  const items = [];
  for (const li of n.children || []) {
    const only = li.children && li.children.length === 1 && li.children[0].type === 'list' ? li.children[0] : null;
    if (only && items.length) { items[items.length - 1] = items[items.length - 1].replace(/<\/li>$/, listHtml(only) + '</li>'); continue; }
    const nested = (li.children || []).filter(c => c.type === 'list').map(listHtml).join('');
    items.push(`<li>${inlineHtml((li.children || []).filter(c => c.type !== 'list'))}${nested}</li>`);
  }
  return `<${tag}${start}>${items.join('')}</${tag}>`;
}

const figcap = c => { const h = normInline(c); return h && !isEmptyInline(h) ? `<figcaption>${h}</figcaption>` : ''; };
const widthClass = w => (w === 'wide' ? ' cms-card--wide' : w === 'full' ? ' cms-card--full' : '');
const imgTag = (d, extra = '') => `<img src="${escAttr(d.src)}" alt="${escAttr(d.alt || '')}"${d.title ? ` title="${escAttr(d.title)}"` : ''}${num(d.width) ? ` width="${num(d.width)}"` : ''}${num(d.height) ? ` height="${num(d.height)}"` : ''}${extra} loading="lazy" decoding="async">`;
const fmtSize = b => { b = +b || 0; if (!b) return ''; const u = ['B', 'KB', 'MB', 'GB']; let i = 0; while (b >= 1024 && i < 3) { b /= 1024; i++; } return `${i ? b.toFixed(1).replace(/\.0$/, '') : b} ${u[i]}`; };

function nodeHtml(n) {
  switch (n.type) {
    case 'paragraph': {
      const h = inlineHtml(n.children);
      return isEmptyInline(h) ? '' : `<p${styleAttr([alignStyle(n.format)])}>${h}</p>`;
    }
    case 'heading': case 'extended-heading': {
      const tag = /^h[2-6]$/.test(n.tag) ? n.tag : 'h2';
      const h = inlineHtml(n.children);
      return isEmptyInline(h) ? '' : `<${tag}${styleAttr([alignStyle(n.format)])}>${h}</${tag}>`;
    }
    case 'quote': case 'extended-quote': {
      const h = inlineHtml(n.children);
      return isEmptyInline(h) ? '' : `<blockquote><p>${h}</p></blockquote>`;
    }
    case 'aside': {
      const h = inlineHtml(n.children);
      return isEmptyInline(h) ? '' : `<blockquote class="cms-quote-alt"><p>${h}</p></blockquote>`;
    }
    case 'list': return (n.children || []).length ? listHtml(n) : '';
    case 'horizontalrule': return '<hr>';
    case 'image': {
      if (!n.src) return '';
      const href = safeHref(n.href);
      const img = imgTag(n);
      return `<figure class="cms-card cms-image${widthClass(n.cardWidth)}">${href ? `<a href="${escAttr(href)}">${img}</a>` : img}${figcap(n.caption)}</figure>`;
    }
    case 'gallery': {
      const imgs = (n.images || []).filter(i => i && i.src);
      if (!imgs.length) return '';
      const rows = [];
      imgs.forEach((im, i) => { const r = Number.isInteger(im.row) ? im.row : Math.floor(i / 3); (rows[r] = rows[r] || []).push(im); });
      const rowHtml = rows.filter(Boolean).map(row => `<div class="cms-gallery__row">${row.map(im => {
        const ratio = num(im.width) && num(im.height) ? (num(im.width) / num(im.height)).toFixed(4).replace(/\.?0+$/, '') : '1';
        const href = safeHref(im.href);
        const img = imgTag(im);
        return `<div class="cms-gallery__image" style="flex:${ratio} 1 0%">${href ? `<a href="${escAttr(href)}">${img}</a>` : img}</div>`;
      }).join('')}</div>`).join('');
      return `<figure class="cms-card cms-gallery cms-card--wide"><div class="cms-gallery__rows">${rowHtml}</div>${figcap(n.caption)}</figure>`;
    }
    case 'embed': {
      const frame = safeEmbedHtml(n.html) || (n.url && embedFor(n.url) || {}).html || '';
      if (!frame) return n.url && safeHref(n.url) ? `<p><a href="${escAttr(n.url)}">${escText(n.url)}</a></p>` : '';
      return `<figure class="cms-card cms-embed">${frame}${figcap(n.caption)}</figure>`;
    }
    case 'bookmark': {
      const url = safeHref(n.url);
      if (!url) return '';
      const m = n.metadata || {};
      const title = m.title || n.title || url;
      const meta = [m.icon || n.icon ? `<img class="cms-bookmark__icon" src="${escAttr(m.icon || n.icon)}" alt="">` : '',
        (m.publisher || n.publisher) ? `<span class="cms-bookmark__publisher">${escText(m.publisher || n.publisher)}</span>` : '',
        (m.author || n.author) ? `<span class="cms-bookmark__author">${escText(m.author || n.author)}</span>` : ''].join('');
      const thumb = m.thumbnail || n.thumbnail;
      return `<figure class="cms-card cms-bookmark"><a class="cms-bookmark__link" href="${escAttr(url)}"><span class="cms-bookmark__content">`
        + `<span class="cms-bookmark__title">${escText(title)}</span>${(m.description || n.description) ? `<span class="cms-bookmark__desc">${escText(m.description || n.description)}</span>` : ''}`
        + `${meta ? `<span class="cms-bookmark__meta">${meta}</span>` : ''}</span>${thumb ? `<span class="cms-bookmark__thumb"><img src="${escAttr(thumb)}" alt="" loading="lazy" decoding="async"></span>` : ''}</a>${figcap(n.caption)}</figure>`;
    }
    case 'video': {
      if (!n.src) return '';
      const poster = n.customThumbnailSrc || n.thumbnailSrc;
      return `<figure class="cms-card cms-video${widthClass(n.cardWidth)}"><video src="${escAttr(n.src)}" controls preload="metadata"${poster ? ` poster="${escAttr(poster)}"` : ''}`
        + `${num(n.width) ? ` width="${num(n.width)}"` : ''}${num(n.height) ? ` height="${num(n.height)}"` : ''}${n.loop ? ' loop muted' : ''} playsinline></video>${figcap(n.caption)}</figure>`;
    }
    case 'audio': {
      if (!n.src) return '';
      return `<figure class="cms-card cms-audio"><audio src="${escAttr(n.src)}" controls preload="metadata"></audio>${n.title ? `<figcaption>${escText(n.title)}</figcaption>` : ''}</figure>`;
    }
    case 'file': {
      if (!n.src) return '';
      const name = n.fileName || String(n.src).split('/').pop();
      return `<div class="cms-card cms-file"><a class="cms-file__link" href="${escAttr(n.src)}" download><span class="cms-file__text">`
        + `<span class="cms-file__title">${escText(n.fileTitle || name)}</span>${n.fileCaption ? `<span class="cms-file__caption">${escText(parse(n.fileCaption).textContent)}</span>` : ''}`
        + `<span class="cms-file__meta"><span class="cms-file__name">${escText(name)}</span>${fmtSize(n.fileSize) ? ` <span class="cms-file__size">${escText(fmtSize(n.fileSize))}</span>` : ''}</span></span>`
        + `<span class="cms-file__icon" aria-hidden="true"></span></a></div>`;
    }
    case 'callout': {
      const h = normInline(n.calloutText);
      if (isEmptyInline(h) && !n.calloutEmoji) return '';
      const bg = /^[a-z]+$/.test(n.backgroundColor || '') ? n.backgroundColor : 'blue';
      return `<div class="cms-card cms-callout cms-callout--${bg}">${n.calloutEmoji ? `<div class="cms-callout__emoji">${escText(n.calloutEmoji)}</div>` : ''}<div class="cms-callout__text">${h}</div></div>`;
    }
    case 'toggle': {
      const head = normInline(n.heading);
      const body = n.content ? docToHtml(htmlToDoc(n.content)) : '';
      if (isEmptyInline(head) && !body) return '';
      return `<details class="cms-card cms-toggle"><summary class="cms-toggle__heading">${head}</summary><div class="cms-toggle__content">${body}</div></details>`;
    }
    case 'button': {
      const href = safeHref(n.buttonUrl);
      if (!n.buttonText && !href) return '';
      return `<div class="cms-card cms-button cms-button--${n.alignment === 'center' ? 'center' : 'left'}"><a class="cms-button__link" href="${escAttr(href || '#')}">${escText(n.buttonText || href)}</a></div>`;
    }
    case 'header': return headerHtml(n);
    case 'html': {
      const h = String(n.html || '').trim();
      return h ? `<div class="cms-html">${neutralHtml(h)}</div>` : '';
    }
    case 'markdown': {
      const h = markdownToHtml(n.markdown || '');
      return h ? `<div class="cms-card cms-markdown">${docToHtml(htmlToDoc(h))}</div>` : '';
    }
    case 'codeblock': {
      if (!n.code) return '';
      const lang = String(n.language || '').toLowerCase().replace(/[^a-z0-9+#-]/g, '');
      const pre = `<pre><code${lang ? ` class="language-${lang}"` : ''}>${escText(n.code)}</code></pre>`;
      const cap = figcap(n.caption);
      return cap ? `<figure class="cms-card cms-code">${pre}${cap}</figure>` : pre;
    }
    default:
      // anything else with text in it keeps its text
      if (n.children) { const h = inlineHtml(n.children); return isEmptyInline(h) ? '' : `<p>${h}</p>`; }
      return '';
  }
}

function headerHtml(n) {
  const title = normInline(n.header), sub = normInline(n.subheader);
  if (isEmptyInline(title) && isEmptyInline(sub) && !n.buttonText) return '';
  const split = n.layout === 'split' && n.backgroundImageSrc;
  const bg = color(n.backgroundColor);
  const st = styleAttr([bg ? `background-color:${bg}` : '', color(n.textColor) ? `color:${color(n.textColor)}` : '',
    !split && n.backgroundImageSrc ? `background-image:url(${String(n.backgroundImageSrc).replace(/[()'"\s\\]/g, encodeURIComponent)})` : '']);
  const btn = n.buttonEnabled && n.buttonText && safeHref(n.buttonUrl)
    ? `<a class="cms-header__button" href="${escAttr(safeHref(n.buttonUrl))}"${styleAttr([color(n.buttonColor) ? `background-color:${color(n.buttonColor)}` : '', color(n.buttonTextColor) ? `color:${color(n.buttonTextColor)}` : ''])}>${escText(n.buttonText)}</a>` : '';
  const content = `<div class="cms-header__content">${isEmptyInline(title) ? '' : `<h2 class="cms-header__title">${title}</h2>`}${isEmptyInline(sub) ? '' : `<p class="cms-header__subtitle">${sub}</p>`}${btn}</div>`;
  const img = split ? `<div class="cms-header__image"><img src="${escAttr(n.backgroundImageSrc)}" alt="" loading="lazy" decoding="async"></div>` : '';
  const layout = ['full', 'wide', 'split', 'regular'].includes(n.layout) ? n.layout : 'regular';
  const align = n.alignment === 'left' ? 'left' : 'center';
  return `<div class="cms-card cms-header cms-header--${layout} cms-header--${align}${n.backgroundImageSrc && !split ? ' cms-header--image' : ''}"${st}>${n.swapped ? content + img : img + content}</div>`;
}

export function docToHtml(doc) {
  const kids = (doc && doc.root && doc.root.children) || [];
  return kids.map(nodeHtml).filter(Boolean).join('\n').trim();
}

// ---------------------------------------------------------------- Markdown (the Markdown card)

// A small Markdown reader: headings, paragraphs, lists (nested by indent), quotes, fenced and indented code, rules,
// tables, pictures, links, bold, italic, strike and code. Its HTML goes through docToHtml like any other.
export function markdownToHtml(md) {
  const lines = String(md || '').replace(/\r\n?/g, '\n').split('\n');
  const out = [];
  const inline = s => {
    const codes = [];
    s = s.replace(/`([^`]+)`/g, (m, c) => `\u0000${codes.push(c) - 1}\u0000`);
    s = escText(s)
      .replace(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;([^&]*)&quot;)?\)/g, (m, alt, src) => `<img src="${escAttr(safeHref(src))}" alt="${escAttr(alt)}">`)
      .replace(/\[([^\]]+)\]\(([^)\s]+)(?:\s+&quot;([^&]*)&quot;)?\)/g, (m, t, href) => `<a href="${escAttr(safeHref(href))}">${t}</a>`)
      .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, (m, a, u) => `${a}<a href="${escAttr(u)}">${u}</a>`)
      .replace(/\*\*([^*]+)\*\*|__([^_]+)__/g, (m, a, b) => `<strong>${a || b}</strong>`)
      .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>').replace(/(^|[^\w_])_([^_\s][^_]*)_(?!\w)/g, '$1<em>$2</em>')
      .replace(/~~([^~]+)~~/g, '<s>$1</s>');
    return s.replace(/\u0000(\d+)\u0000/g, (m, i) => `<code>${escText(codes[+i])}</code>`).replace(/ {2,}$/, '<br>');
  };
  let i = 0;
  const isBlockStart = l => /^(#{1,6}\s|>|```|~~~|\s*([-*+]|\d+[.)])\s|\s*([-*_])(\s*\3){2,}\s*$|\|)/.test(l);
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { i++; continue; }
    let m;
    if ((m = l.match(/^(```|~~~)\s*([\w+#-]*)/))) {
      const fence = m[1], lang = m[2], code = [];
      i++;
      while (i < lines.length && !lines[i].startsWith(fence)) code.push(lines[i++]);
      i++;
      out.push(`<pre><code${lang ? ` class="language-${escAttr(lang)}"` : ''}>${escText(code.join('\n'))}</code></pre>`);
      continue;
    }
    if ((m = l.match(/^(#{1,6})\s+(.*?)\s*#*\s*$/))) { const lv = Math.max(2, m[1].length); out.push(`<h${lv}>${inline(m[2])}</h${lv}>`); i++; continue; }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(l)) { out.push('<hr>'); i++; continue; }
    if (/^>/.test(l)) {
      const q = [];
      while (i < lines.length && /^>/.test(lines[i])) q.push(lines[i++].replace(/^>\s?/, ''));
      out.push(`<blockquote>${markdownToHtml(q.join('\n'))}</blockquote>`);
      continue;
    }
    if (/^\|/.test(l) && i + 1 < lines.length && /^\|?\s*:?-+/.test(lines[i + 1])) {
      const cells = s => s.trim().replace(/^\||\|$/g, '').split('|').map(c => inline(c.trim()));
      const head = cells(l);
      i += 2;
      const rows = [];
      while (i < lines.length && /^\|/.test(lines[i])) rows.push(cells(lines[i++]));
      out.push(`<table><thead><tr>${head.map(c => `<th>${c}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`);
      continue;
    }
    if (/^\s*([-*+]|\d+[.)])\s/.test(l)) {
      const block = [];
      while (i < lines.length && (lines[i].trim() === '' ? (lines[i + 1] || '').match(/^\s+\S|^\s*([-*+]|\d+[.)])\s/) : !/^\S/.test(lines[i]) || /^\s*([-*+]|\d+[.)])\s/.test(lines[i]))) block.push(lines[i++]);
      out.push(mdList(block, inline));
      continue;
    }
    if (/^( {4}|\t)/.test(l)) {
      const code = [];
      while (i < lines.length && (/^( {4}|\t)/.test(lines[i]) || !lines[i].trim())) code.push(lines[i++].replace(/^( {4}|\t)/, ''));
      out.push(`<pre><code>${escText(code.join('\n').replace(/\n+$/, ''))}</code></pre>`);
      continue;
    }
    const para = [];
    while (i < lines.length && lines[i].trim() && (!para.length || !isBlockStart(lines[i]))) para.push(lines[i++]);
    out.push(`<p>${para.map(inline).join('\n')}</p>`);
  }
  return out.join('\n');
}
function mdList(lines, inline) {
  const ordered = /^\s*\d+[.)]\s/.test(lines[0]);
  const ind = lines[0].match(/^\s*/)[0].length;
  const items = [];
  for (const l of lines) {
    if (!l.trim()) continue;
    const m = l.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
    if (m && m[1].length <= ind) items.push({ text: m[3], sub: [] });
    else if (items.length) items[items.length - 1].sub.push(l);
  }
  const tag = ordered ? 'ol' : 'ul';
  return `<${tag}>${items.map(it => `<li>${inline(it.text)}${it.sub.length && /^\s*([-*+]|\d+[.)])\s/.test(it.sub[0]) ? mdList(it.sub, inline) : it.sub.length ? ' ' + it.sub.map(s => inline(s.trim())).join(' ') : ''}</li>`).join('')}</${tag}>`;
}
