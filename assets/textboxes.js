// No scrollbar in any box of text on the site. A text field is as tall as what is in it, and grows while someone types. A box of
// text in the page (overflow: auto with a height limit) opens to its full height. A side column that follows the page keeps
// following it, and its end is reached by scrolling the page. Menus, dialogs, code and tables keep their own scrolling.
// data-keep-scroll on an element leaves it, and what is in it, alone.
(function () {
var KEEP = '[data-keep-scroll]', NOT = KEEP + ', dialog, [popover], [role=dialog], [role=listbox], [role=menu], [role=log], header, footer, pre, code, table, select';
var seen = new WeakSet(), due = 0;
var sizes = window.ResizeObserver ? new ResizeObserver(function (list) { list.forEach(function (x) { if (x.target.__w !== x.contentRect.width) { x.target.__w = x.contentRect.width; grow(x.target); } }); }) : null;

function grow(t) {
  if (!t.clientHeight || t.closest(KEEP)) return;                      // not shown yet: measured when it is
  var page = document.scrollingElement, top = page.scrollTop, box = getComputedStyle(t).boxSizing === 'border-box';
  t.style.removeProperty('height');
  if (!t.__p) { t.__p = 1; if (parseFloat(getComputedStyle(t).paddingTop) < 4) t.style.setProperty('padding-block', '8px', 'important'); }    // a theme's one-line field
  for (var n = 0; n < 3 && t.scrollHeight > t.clientHeight; n++) {
    var now = box ? t.offsetHeight : parseFloat(getComputedStyle(t).height);
    t.style.setProperty('height', Math.ceil(now + t.scrollHeight - t.clientHeight) + 'px', 'important');
  }
  if (page.scrollTop !== top) page.scrollTop = top;
}
function fields() {
  due = 0;
  document.querySelectorAll('textarea').forEach(function (t) {
    if (!seen.has(t)) { seen.add(t); if (sizes) sizes.observe(t); }
    grow(t);
  });
}
function soon() { if (!due) due = requestAnimationFrame(fields); }

function open(e) {
  e.style.setProperty('max-height', 'none', 'important');
  if (e.scrollHeight > e.clientHeight + 1) e.style.setProperty('height', 'auto', 'important');
  if (e.scrollHeight > e.clientHeight + 1) e.style.removeProperty('height');         // a frame of fixed height round it (a picture of an app)
}
function follow(e) {                                                   // a side column taller than the screen sticks by its end
  var top = parseFloat(e.__top) || 0, room = innerHeight - e.offsetHeight - 16;
  e.style.setProperty('top', Math.min(top, room) + 'px', 'important');
}
function boxes() {
  var main = document.querySelector('main') || document.body;
  if (!main) return;
  main.querySelectorAll('div, section, aside, nav, article, ul, ol, p, blockquote').forEach(function (e) {
    if (e.__open || !e.clientHeight) return;
    var c = getComputedStyle(e);
    if (!/auto|scroll/.test(c.overflowY) || e.scrollWidth > e.clientWidth + 1 || e.closest(NOT) || e.textContent.trim().length < 80) return;
    for (var p = e; p && p !== main; p = p.parentElement) {
      var pos = getComputedStyle(p).position;
      if (pos === 'fixed') return;
      if (pos === 'sticky') {
        if (p !== e || innerWidth < 900) return;
        e.__open = 1; e.style.setProperty('scrollbar-width', 'none', 'important');
        e.__top = c.top; open(e); follow(e);
        if (sizes) new ResizeObserver(function () { follow(e); }).observe(e);
        addEventListener('resize', function () { follow(e); });
        return;
      }
    }
    e.style.setProperty('scrollbar-width', 'none', 'important');       // what a frame still cuts off scrolls without a bar
    if (e.scrollHeight > e.clientHeight + 1) { e.__open = 1; open(e); }
  });
}

fields(); boxes();
addEventListener('load', function () { fields(); boxes(); });
if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { fields(); boxes(); });
document.addEventListener('input', function (e) { if (e.target.tagName === 'TEXTAREA') grow(e.target); }, true);
['change', 'click', 'reset'].forEach(function (k) { document.addEventListener(k, function () { soon(); setTimeout(function () { soon(); boxes(); }, 350); }, true); });     // text a script puts in
new MutationObserver(function (list) { if (list.some(function (m) { return Array.prototype.some.call(m.addedNodes, function (n) { return n.nodeType === 1 && (n.tagName === 'TEXTAREA' || n.querySelector('textarea')); }); })) soon(); })
  .observe(document.documentElement, { childList: true, subtree: true });
})();
