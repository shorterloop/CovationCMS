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
function record() {
  try {
    var s = JSON.parse(localStorage.getItem(KEY));
    if (s && s.v === C.v && s.c && Date.now() - s.t < C.days * 864e5) return s;
  } catch (e) {}
  return null;
}
function saved() { var s = record(); return s ? s.c : null; }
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
    return '<label class="cmsc__cat"><span><strong>' + esc(c.label) + '</strong><small>' + esc(c.description) + '</small></span>' +
      '<span class="cms-sw"><input type="checkbox" role="switch" data-cat="' + esc(c.id) + '"' + (c.locked || cur[c.id] ? ' checked' : '') + (c.locked ? ' disabled' : '') + '><i></i></span></label>';
  }).join('');
  d.hidden = false;
  box.classList.add('cmsc--open');
  var ch = box.querySelector('[data-act=choose]');
  if (ch) { ch.setAttribute('data-act', 'save'); ch.textContent = T.save; }
  var first = d.querySelector('input:not([disabled])');
  if (first) first.focus();
}
function showReopen() {
  if (!C.reopen || reopen || document.querySelector('[data-cms-consent-panel]')) { if (reopen) reopen.hidden = false; return; }
  reopen = document.createElement('button');
  reopen.type = 'button';
  reopen.className = 'cmsc-reopen cmsc-reopen--' + (C.corner || 'left');
  reopen.setAttribute('aria-label', C.text.reopen);
  reopen.title = C.text.reopen;
  reopen.innerHTML = '<svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true" focusable="false"><path d="M16 3A13 13 0 1 0 29 16a4.5 4.5 0 0 1-4.5-4.5 4 4 0 0 1-4-4A4.5 4.5 0 0 1 16 3z" fill="#e3ae68" stroke="#b5763a" stroke-width="1.5" stroke-linejoin="round"/><circle cx="10.5" cy="13" r="1.8" fill="#6b3e1f"/><circle cx="15.5" cy="20.5" r="1.8" fill="#6b3e1f"/><circle cx="21.5" cy="19" r="1.5" fill="#6b3e1f"/><circle cx="9.5" cy="20" r="1.3" fill="#6b3e1f"/><circle cx="15" cy="11.5" r="1.2" fill="#6b3e1f"/></svg>';
  reopen.addEventListener('click', function () { show(true); });
  document.body.appendChild(reopen);
  stepAside();
}
// The round button would sit on the footer's words. When the footer has its own "Cookie settings", the button is not
// needed there: it fades out while the footer is on screen.
var OPENERS = '[data-cms-consent-open], [data-cookie-open], a[href$="#cookie-settings"]';
function stepAside() {
  var foots = document.querySelectorAll('footer, [data-part="footer"]'), foot = foots[foots.length - 1];
  if (!foot || !window.IntersectionObserver || !foot.querySelector(OPENERS)) return;
  new IntersectionObserver(function (seen) {
    reopen.classList.toggle('cmsc-reopen--away', seen[seen.length - 1].isIntersecting);
  }).observe(foot.querySelector(OPENERS));
}
// The choices on the cookie policy page: the same switches as the banner, showing what is chosen now.
function panel() {
  var el = document.querySelector('[data-cms-consent-panel]');
  if (!el) return;
  var inputs = el.querySelectorAll('input[data-cat]'), status = el.querySelector('[data-status]');
  function draw(note) {
    var s = record(), c = s ? s.c : all(false), on = [];
    inputs.forEach(function (i) { i.checked = i.hasAttribute('data-locked') || !!c[i.getAttribute('data-cat')]; i.disabled = i.hasAttribute('data-locked'); });
    C.cats.forEach(function (k) { if (!k.locked && c[k.id]) on.push(k.label); });
    document.querySelectorAll('[data-cms-consent-state]').forEach(function (b) {
      var yes = !!c[b.getAttribute('data-cms-consent-state')];
      b.textContent = yes ? 'On for you' : 'Off for you';
      b.setAttribute('data-on', yes ? '1' : '0');
      b.hidden = false;
    });
    var day = '';
    if (s) { try { day = new Date(s.t).toLocaleDateString(/^en/i.test(document.documentElement.lang) ? 'en-GB' : document.documentElement.lang || undefined, { day: 'numeric', month: 'long', year: 'numeric' }); } catch (e) {} }
    status.textContent = (note ? note + ' ' : '') + (s ? (on.length ? 'You allow: ' + on.join(', ') + '.' : 'You allow necessary cookies only.') + (day ? ' Chosen on ' + day + '.' : '')
      : 'You have not chosen yet, so only necessary cookies are used.');
  }
  el.addEventListener('click', function (e) {
    var b = e.target.closest('[data-panel]');
    if (!b) return;
    var act = b.getAttribute('data-panel'), c = all(act === 'accept');
    if (act === 'save') inputs.forEach(function (i) { c[i.getAttribute('data-cat')] = i.checked || i.disabled; });
    lastFocus = null;
    choose(c);
    draw('Saved.');
  });
  document.addEventListener('cms:consent', function () { draw(''); });
  el.setAttribute('data-ready', '');
  draw('');
}
window.cmsConsent = { open: function () { show(true); }, get: saved, acceptAll: function () { choose(all(true)); }, rejectAll: function () { choose(all(false)); } };
// Before the page's own scripts: a template's "Cookie settings" button (data-cookie-open) opens this banner, not its own.
document.addEventListener('click', function (e) {
  var t = e.target.closest && e.target.closest(OPENERS);
  if (t) { e.preventDefault(); e.stopPropagation(); show(true); }
}, true);
function start() {
  var c = saved();
  panel();
  if (c) { activate(c); document.dispatchEvent(new CustomEvent('cms:consent', { detail: c })); showReopen(); }
  else show(false);
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
