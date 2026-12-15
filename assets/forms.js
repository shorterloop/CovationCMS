// Forms made in the CMS: check fields as people type, send without leaving the page.
// Without this script the form still works: the browser checks required fields and the server sends people back.
(function () {
var MSG = { valueMissing: 'Please fill this in.', typeMismatch: 'Please check the format.', tooLong: 'This is too long.',
  rangeUnderflow: 'This number is too small.', rangeOverflow: 'This number is too large.', badInput: 'Please check this.' };
function errorFor(el) {
  var v = el.validity;
  if (el.type === 'checkbox' && v.valueMissing) return 'Please tick this box to go on.';
  if (el.type === 'radio' && v.valueMissing) return 'Please choose one.';
  if (el.tagName === 'SELECT' && v.valueMissing) return 'Please choose one.';
  if (el.type === 'email' && v.typeMismatch) return 'Write an email address like name@example.com.';
  if (el.type === 'url' && v.typeMismatch) return 'Write the address with https:// in front.';
  for (var k in MSG) if (v[k]) return MSG[k];
  return '';
}
function fieldOf(el) { return el.closest('.cmsf__field'); }
function show(field, text) {
  if (!field) return;
  var err = field.querySelector('.cmsf__err');
  if (err) err.textContent = text || '';
  field.querySelectorAll('input, select, textarea').forEach(function (i) { if (text) i.setAttribute('aria-invalid', 'true'); else i.removeAttribute('aria-invalid'); });
}
function checkGroup(field) {
  if (!field.hasAttribute('data-required') || !field.querySelector('input[type=checkbox]')) return '';
  return field.querySelector('input:checked') ? '' : 'Choose at least one.';
}
function check(form, focus) {
  var first = null;
  form.querySelectorAll('.cmsf__field').forEach(function (field) {
    var text = checkGroup(field);
    if (!text) field.querySelectorAll('input, select, textarea').forEach(function (i) { if (!text) text = errorFor(i); });
    show(field, text);
    if (text && !first) first = field.querySelector('input, select, textarea');
  });
  if (first && focus) first.focus();
  return !first;
}
function init(box) {
  var form = box.querySelector('form.cmsf__form');
  if (!form || form.dataset.ready) return;
  form.dataset.ready = '1';
  form.setAttribute('novalidate', '');
  var t = form.querySelector('[name=_t]');
  if (t) t.value = String(Date.now());
  form.addEventListener('blur', function (e) {
    var f = fieldOf(e.target);
    if (f && e.target.matches('input, select, textarea')) show(f, checkGroup(f) || errorFor(e.target));
  }, true);
  form.addEventListener('change', function (e) { var f = fieldOf(e.target); if (f && f.querySelector('[aria-invalid]')) show(f, checkGroup(f) || errorFor(e.target)); });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var status = form.querySelector('.cmsf__status');
    if (!check(form, true)) { status.textContent = 'Please check the highlighted fields.'; return; }
    var btn = form.querySelector('.cmsf__submit'), label = btn.textContent;
    btn.disabled = true; btn.textContent = 'Sending…'; status.textContent = '';
    var data = new URLSearchParams(new FormData(form));
    data.set('_js', '1');
    data.set('_p', location.pathname);
    data.set('_q', location.search.slice(0, 500));
    data.set('_r', document.referrer.slice(0, 500));
    fetch(form.dataset.endpoint || form.action, { method: 'POST', body: data, headers: { Accept: 'application/json' }, credentials: 'omit' })
      .then(function (r) { return r.json().catch(function () { return { ok: false, message: 'The form could not be sent. Please try again.' }; }); })
      .then(function (res) {
        if (res.ok) {
          box.dispatchEvent(new CustomEvent('cms:form-sent', { detail: res, bubbles: true }));
          if (res.redirect && !res.download) { location.href = res.redirect; return; }
          var done = box.querySelector('.cmsf__done');
          if (res.message) done.querySelector('p').textContent = res.message;
          var safe = function (u) { return typeof u === 'string' && /^(https?:\/\/|\/(?!\/))/i.test(u); };
          if (safe(res.download)) {   /* a gated download: the signed link the form's answer carries, never on the page before */
            var row = document.createElement('p'); row.className = 'cmsf__download';
            var a = document.createElement('a'); a.href = res.download; a.className = (form.querySelector('.cmsf__submit') || {}).className || '';
            a.classList.remove('cmsf__submit'); a.classList.add('cmsf__download-link'); a.textContent = res.downloadLabel || 'Download';
            row.appendChild(a);
            if (safe(res.next)) { var n = document.createElement('a'); n.href = res.next; n.className = 'cmsf__next'; n.textContent = 'Continue'; row.appendChild(n); }
            var note = document.createElement('small'); note.className = 'cmsf__download-note'; note.textContent = 'This link works for 24 hours.';
            row.appendChild(note);
            done.appendChild(row);
          }
          box.classList.add('cmsf--sent');
          done.focus();
          return;
        }
        if (res.errors) for (var k in res.errors) { var f = form.querySelector('[data-field="' + k + '"]'); show(f, res.errors[k]); }
        status.textContent = res.message || 'The form could not be sent.';
        var bad = form.querySelector('[aria-invalid=true]');
        if (bad) bad.focus();
      })
      .catch(function () { status.textContent = 'You seem to be offline. Please try again.'; })
      .then(function () { btn.disabled = false; btn.textContent = label; });
  });
}
function all() { document.querySelectorAll('.cmsf').forEach(init); }
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', all); else all();
})();
