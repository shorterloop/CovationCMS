// The page size badge: the bytes this page really transferred (the page and every file it loaded), counted live as
// lazy pictures and embeds arrive. Loaded only when the site setting is on or the address has ?pagesize.
// Written for min_js: no comment after code on a line.
(function () {
var d = document, w = window, P = w.performance;
if (!P || !P.getEntriesByType || d.getElementById('cms-pagesize')) return;
var idle = w.requestIdleCallback || function (f) { return setTimeout(f, 200); };
var seen = {}, bytes = 0, files = 0, cached = 0, blind = 0, queued = 0, box = null, label = null;
var here = location.protocol + '//' + location.host;
function take(list) {
  for (var i = 0; i < list.length; i++) {
    var e = list[i], key = e.entryType + ' ' + e.name + ' ' + e.startTime;
    if (seen[key]) continue;
    seen[key] = 1;
    if (e.entryType === 'resource') files++;
    if (e.transferSize > 0) bytes += e.transferSize;
    else if (e.encodedBodySize > 0 || e.name.indexOf(here) === 0) cached++;
    else blind++;
  }
}
function size(n) {
  if (n >= 1048576) return (n / 1048576).toFixed(n >= 10485760 ? 1 : 2) + ' MB';
  return (n / 1024).toFixed(n < 10240 ? 1 : 0) + ' KB';
}
function pinnedAt(x, y) {
  var el = d.elementFromPoint(x, y);
  while (el && el !== d.body && el !== d.documentElement) {
    var pos = getComputedStyle(el).position;
    if (pos === 'fixed' || pos === 'sticky') return el;
    el = el.parentElement;
  }
  return null;
}
function place() {
  box.style.visibility = 'hidden';
  var h = w.innerHeight, low = 12, c = pinnedAt(24, h - 24);
  if (c) {
    var r = c.getBoundingClientRect();
    if (r.top > h / 3) low = Math.round(h - r.top + 8);
  }
  box.style.bottom = 'calc(' + low + 'px + env(safe-area-inset-bottom, 0px))';
  box.style.visibility = '';
}
function draw() {
  queued = 0;
  if (!box) build();
  label.textContent = size(bytes) + ' · ' + (files + 1) + (files ? ' files' : ' file') + (blind ? ' · +' + blind + ' not measured' : '');
  var tip = 'Transferred over the network so far: this page and ' + files + (files === 1 ? ' file' : ' files') + ', counted live as more of the page loads.';
  if (cached) tip += ' ' + cached + (cached === 1 ? ' file came' : ' files came') + ' from the browser cache (0 bytes).';
  if (blind) tip += ' ' + blind + (blind === 1 ? ' file' : ' files') + ' from other sites not measured: they do not send Timing-Allow-Origin, so the browser reports 0 bytes for them.';
  box.title = tip;
  label.setAttribute('aria-label', 'Page size: ' + label.textContent + '. ' + tip);
  place();
}
function later() { if (!queued) { queued = 1; idle(draw); } }
function build() {
  var st = d.createElement('style');
  st.textContent = '#cms-pagesize{position:fixed;left:12px;bottom:12px;z-index:2147483000;display:flex;align-items:center;gap:4px;' +
    'max-width:calc(100vw - 24px);padding:4px 4px 4px 12px;border-radius:999px;font:500 12px/1.3 system-ui,-apple-system,"Segoe UI",sans-serif;' +
    'letter-spacing:0;color:#fff;background:rgba(17,17,17,.88);box-shadow:0 2px 10px rgba(0,0,0,.18);contain:layout paint;' +
    '-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);font-variant-numeric:tabular-nums}' +
    '#cms-pagesize span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
    '#cms-pagesize button{all:unset;cursor:pointer;width:24px;height:24px;border-radius:50%;text-align:center;line-height:24px;font-size:16px;color:inherit;opacity:.75}' +
    '#cms-pagesize button:hover{opacity:1;background:rgba(127,127,127,.25)}#cms-pagesize button:focus-visible{outline:2px solid currentColor;outline-offset:1px}' +
    '@media (prefers-color-scheme:dark){#cms-pagesize{color:#111;background:rgba(250,250,250,.92)}}' +
    '@media print{#cms-pagesize{display:none}}';
  box = d.createElement('div');
  box.id = 'cms-pagesize';
  box.setAttribute('role', 'status');
  box.setAttribute('aria-live', 'off');
  label = d.createElement('span');
  var x = d.createElement('button');
  x.type = 'button';
  x.setAttribute('aria-label', 'Hide the page size');
  x.textContent = '×';
  x.onclick = function () {
    try { sessionStorage.setItem('cms-pagesize', 'off'); } catch (e) {}
    if (obs) obs.disconnect();
    box.remove();
  };
  box.appendChild(label);
  box.appendChild(x);
  d.head.appendChild(st);
  d.body.appendChild(box);
}
take(P.getEntriesByType('navigation'));
take(P.getEntriesByType('resource'));
var obs = null;
if (w.PerformanceObserver) {
  try {
    obs = new PerformanceObserver(function (l) { take(l.getEntries()); later(); });
    obs.observe({ type: 'resource', buffered: true });
  } catch (e) { obs = null; }
}
d.addEventListener('cms:consent', later);
d.addEventListener('click', later, true);
later();
})();
