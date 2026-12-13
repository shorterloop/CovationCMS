// Cookie consent for sites made with the CMS. Tags that need consent sit in the page as
// <script type="text/plain" data-cms-consent="analytics">; this turns on the ones the visitor accepts.
(function () {
var cfgEl = document.getElementById('cms-consent-config');
if (!cfgEl) return;
var C = JSON.parse(cfgEl.textContent), KEY = 'cms-consent', box = null, reopen = null, lastFocus = null;
// The template's own button classes (from the theme kit), so the banner's buttons look like the site's.
var B = C.btn || { main: 'cms-btn cms-btn--primary', choose: 'cms-btn cms-btn--secondary' };
var IDS = C.cats.map(function (c) { return c.id; });
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
function saved() {
  try {
    var s = JSON.parse(localStorage.getItem(KEY));
    if (s && s.v === C.v && s.c && Date.now() - s.t < C.days * 864e5) return s.c;
  } catch (e) {}
  return null;
}
function store(c) {
  try { localStorage.setItem(KEY, JSON.stringify({ v: C.v, t: Date.now(), c: c })); } catch (e) {}
  var on = IDS.filter(function (k) { return c[k]; }).join('.');
  document.cookie = 'cms_consent=' + encodeURIComponent(on || 'necessary') + ';path=/;max-age=' + (C.days * 86400) + ';samesite=lax' + (location.protocol === 'https:' ? ';secure' : '');
}
function gtagUpdate(c) {
  if (typeof window.gtag !== 'function') return;
  var g = 'granted', d = 'denied';
  window.gtag('consent', 'update', { analytics_storage: c.analytics ? g : d, ad_storage: c.marketing ? g : d, ad_user_data: c.marketing ? g : d,
    ad_personalization: c.marketing ? g : d, functionality_storage: c.preferences ? g : d, personalization_storage: c.preferences ? g : d });
}
function activate(c) {
  document.querySelectorAll('script[type="text/plain"][data-cms-consent]').forEach(function (old) {
    if (!c[old.getAttribute('data-cms-consent')]) return;
    var s = document.createElement('script');
    for (var i = 0; i < old.attributes.length; i++) {
      var a = old.attributes[i];
      if (a.name === 'type' || a.name === 'data-cms-consent') continue;
      if (a.name === 'data-src') s.src = a.value; else s.setAttribute(a.name, a.value);
    }
    if (!old.hasAttribute('data-src')) s.text = old.text;
    old.parentNode.replaceChild(s, old);
  });
  if (window.clarity) window.clarity('consentv2', { ad_Storage: c.marketing ? 'granted' : 'denied', analytics_Storage: c.analytics ? 'granted' : 'denied' });
}
function apply(c, fresh) {
  var before = saved();
  store(c);
  gtagUpdate(c);
  var withdrawn = before && IDS.some(function (k) { return before[k] && !c[k]; });
  if (fresh && withdrawn) { location.reload(); return; }
  activate(c);
  document.dispatchEvent(new CustomEvent('cms:consent', { detail: c }));
}
function all(v) { var c = {}; IDS.forEach(function (k) { c[k] = k === 'necessary' ? true : v; }); return c; }
function close() {
  if (!box) return;
  box.remove(); box = null;
  document.removeEventListener('keydown', onKey, true);
  showReopen();
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
function choose(c) { apply(c, true); close(); }
function onKey(e) {
  if (!box) return;
  if (e.key === 'Escape' && C.design !== 'modal' && saved()) { close(); return; }
  if (e.key === 'Tab' && C.design === 'modal') {
    var f = box.querySelectorAll('button, input, a[href]'), first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
}
function show(detail) {
  if (box) { if (detail) drawDetail(); return; }
  lastFocus = document.activeElement;
  var T = C.text, modal = C.design === 'modal';
  box = document.createElement('div');
  box.className = 'cmsc cmsc--' + C.design + ' cmsc--' + (C.corner || 'left');
  box.setAttribute('role', modal ? 'dialog' : 'region');
  if (modal) box.setAttribute('aria-modal', 'true');
  box.setAttribute('aria-labelledby', 'cmsc-title');
  var policy = C.policy ? ' <a class="cmsc__link" href="' + esc(C.policy) + '">' + esc(T.policy) + '</a>' : '';
  box.innerHTML = (modal ? '<div class="cmsc__backdrop"></div>' : '') +
    '<div class="cmsc__box"><div class="cmsc__main"><p class="cmsc__title" id="cmsc-title">' + esc(T.title) + '</p>' +
    '<p class="cmsc__body">' + esc(T.body) + policy + '</p></div><div class="cmsc__detail" hidden></div>' +
    '<div class="cmsc__actions"><button type="button" class="cmsc__btn cmsc__btn--choose ' + esc(B.choose) + '" data-act="choose">' + esc(T.customise) + '</button>' +
    '<button type="button" class="cmsc__btn cmsc__btn--main ' + esc(B.main) + '" data-act="reject">' + esc(T.reject) + '</button>' +
    '<button type="button" class="cmsc__btn cmsc__btn--main ' + esc(B.main) + '" data-act="accept">' + esc(T.accept) + '</button></div></div>';
  box.addEventListener('click', function (e) {
    var b = e.target.closest('[data-act]');
    if (!b) return;
    var act = b.getAttribute('data-act');
    if (act === 'accept') choose(all(true));
    else if (act === 'reject') choose(all(false));
    else if (act === 'choose') drawDetail();
    else if (act === 'save') {
      var c = all(false);
      box.querySelectorAll('input[data-cat]').forEach(function (i) { c[i.getAttribute('data-cat')] = i.checked || i.disabled; });
      choose(c);
    }
  });
  document.body.insertBefore(box, document.body.firstChild);
  document.addEventListener('keydown', onKey, true);
  if (reopen) reopen.hidden = true;
  if (detail) drawDetail();
  if (modal || detail) { var f = box.querySelector('.cmsc__btn--main, input'); if (f) f.focus(); }
}
function drawDetail() {
  var cur = saved() || all(false), T = C.text, d = box.querySelector('.cmsc__detail');
  d.innerHTML = C.cats.map(function (c) {
    return '<label class="cmsc__cat"><input type="checkbox" data-cat="' + esc(c.id) + '"' + (c.locked || cur[c.id] ? ' checked' : '') + (c.locked ? ' disabled' : '') + '>' +
      '<span><strong>' + esc(c.label) + '</strong><small>' + esc(c.description) + '</small></span></label>';
  }).join('');
  d.hidden = false;
  box.classList.add('cmsc--open');
  var ch = box.querySelector('[data-act=choose]');
  ch.setAttribute('data-act', 'save'); ch.textContent = T.save;
  var first = d.querySelector('input:not([disabled])');
  if (first) first.focus();
}
function showReopen() {
  if (!C.reopen || reopen) { if (reopen) reopen.hidden = false; return; }
  reopen = document.createElement('button');
  reopen.type = 'button';
  reopen.className = 'cmsc-reopen cmsc-reopen--' + (C.corner || 'left');
  reopen.setAttribute('aria-label', C.text.reopen);
  reopen.title = C.text.reopen;
  reopen.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 1 0 10 10 3.5 3.5 0 0 1-3.5-3.5A3.5 3.5 0 0 1 15 5a3 3 0 0 1-3-3Zm-3.5 7a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3Zm6 6a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3Zm-7 2a1 1 0 1 1 0 2 1 1 0 0 1 0-2Z"/></svg>';
  reopen.addEventListener('click', function () { show(true); });
  document.body.appendChild(reopen);
}
window.cmsConsent = { open: function () { show(true); }, get: saved, acceptAll: function () { choose(all(true)); }, rejectAll: function () { choose(all(false)); } };
document.addEventListener('click', function (e) {
  var t = e.target.closest('[data-cms-consent-open], a[href$="#cookie-settings"]');
  if (t) { e.preventDefault(); show(true); }
});
function start() {
  var c = saved();
  if (c) { activate(c); document.dispatchEvent(new CustomEvent('cms:consent', { detail: c })); showReopen(); }
  else show(false);
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
