// FAQ tabs and side list. Without this script every question and answer is still on the page.
(function () {
function tabs(box) {
  var list = box.querySelector('.cmsq__tabs');
  if (!list) return;
  var btns = [].slice.call(list.querySelectorAll('[role=tab]'));
  var panels = btns.map(function (b) { return document.getElementById(b.getAttribute('aria-controls')); });
  function pick(i, focus) {
    btns.forEach(function (b, j) { b.setAttribute('aria-selected', String(i === j)); b.tabIndex = i === j ? 0 : -1; panels[j].hidden = i !== j; });
    if (focus) btns[i].focus();
  }
  panels.forEach(function (p) { p.setAttribute('role', 'tabpanel'); p.tabIndex = 0; });
  list.hidden = false;
  box.classList.add('cmsq--js');
  btns.forEach(function (b, i) { b.addEventListener('click', function () { pick(i); }); });
  list.addEventListener('keydown', function (e) {
    var i = btns.indexOf(document.activeElement);
    if (i < 0) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); pick((i + 1) % btns.length, true); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); pick((i - 1 + btns.length) % btns.length, true); }
    if (e.key === 'Home') { e.preventDefault(); pick(0, true); }
    if (e.key === 'End') { e.preventDefault(); pick(btns.length - 1, true); }
  });
  pick(0);
}
function side(box) {
  var links = [].slice.call(box.querySelectorAll('.cmsq__link'));
  if (!links.length) return;
  box.classList.add('cmsq--js');
  function pick(a, focus) {
    links.forEach(function (l) { if (l === a) l.setAttribute('aria-current', 'true'); else l.removeAttribute('aria-current'); });
    box.querySelectorAll('.cmsq__answer').forEach(function (s) { s.classList.toggle('is-on', '#' + s.id === a.getAttribute('href')); });
    if (focus) { var t = box.querySelector(a.getAttribute('href')); if (t) { t.tabIndex = -1; t.focus({ preventScroll: innerWidth >= 860 }); } }
  }
  links.forEach(function (a) { a.addEventListener('click', function (e) { e.preventDefault(); pick(a, true); history.replaceState(null, '', a.getAttribute('href')); }); });
  var start = location.hash && box.querySelector('.cmsq__link[href="' + location.hash + '"]');
  pick(start || links[0]);
}
function all() {
  document.querySelectorAll('.cmsq--tabs').forEach(tabs);
  document.querySelectorAll('.cmsq--side').forEach(side);
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', all); else all();
})();
