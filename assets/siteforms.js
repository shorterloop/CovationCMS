// The theme's own forms, sent to Leads in the CMS. The build marks each <form data-cms-lead="id" data-cms-lead-mode="send|copy">
// and its fields (data-cms-field="name"). "send": this script sends the form and answers the visitor. "copy": the theme
// goes on as before and Leads gets a copy, only of a form that is filled in properly.
// A page can listen for the event "cms:lead" on a form, to do more with what was sent.
(function () {
var me = document.currentScript, URL_ = me.getAttribute('data-url'), TEST = me.hasAttribute('data-test'), T0 = Date.now(), last = '';
function values(form) {
  var d = new URLSearchParams();
  form.querySelectorAll('[data-cms-field]').forEach(function (i) {
    if (i.disabled) return;
    var k = i.getAttribute('data-cms-field');
    if (i.type === 'checkbox' || i.type === 'radio') {
      if (!i.checked) return;
      var label = i.closest('label'), v = i.getAttribute('value');
      d.append(k, v || (form.querySelectorAll('[data-cms-field="' + k + '"]').length > 1 && label ? label.textContent.trim() : 'yes'));
    } else if (i.multiple && i.selectedOptions) Array.prototype.forEach.call(i.selectedOptions, function (o) { d.append(k, o.value); });
    else d.append(k, i.value || '');
  });
  return d;
}
function send(form, d) {
  d.set('_form', form.getAttribute('data-cms-lead'));
  d.set('_js', '1');
  d.set('_t', String(T0));
  d.set('_p', location.pathname);
  d.set('_q', location.search.slice(0, 500));
  d.set('_r', document.referrer.slice(0, 500));
  if (TEST) d.set('_preview', '1');
  return fetch(URL_, { method: 'POST', body: d, headers: { Accept: 'application/json' }, credentials: 'omit', keepalive: String(d).length < 60000 })
    .then(function (r) { return r.json().catch(function () { return { ok: false }; }); });
}
function tell(form, text, bad) {
  var n = form.querySelector('[data-cms-lead-status]');
  if (!n) {
    n = document.createElement('p');
    n.setAttribute('data-cms-lead-status', '');
    n.setAttribute('role', 'status');
    n.tabIndex = -1;
    n.style.cssText = 'display:block;width:100%;flex-basis:100%;box-sizing:border-box;margin:16px 0 0;padding:12px 16px;border:1px solid;border-radius:8px;line-height:1.5;text-align:left;outline:0';
    form.appendChild(n);
  }
  n.style.borderColor = bad ? '#c0392b' : '#2e8b57';
  n.style.background = bad ? 'rgba(192,57,43,.08)' : 'rgba(46,139,87,.1)';
  n.hidden = !text;
  n.textContent = text;
  return n;
}
function onSubmit(e) {
  var form = e.currentTarget, d = values(form);
  if (form.getAttribute('data-cms-lead-mode') !== 'send') {
    if (TEST || !form.checkValidity()) return;
    var key = String(d);
    if (key === last) return;
    last = key;
    send(form, d).then(function (r) { if (!r.ok) last = ''; }, function () { last = ''; });
    return;
  }
  e.preventDefault();
  e.stopImmediatePropagation();
  if (form.getAttribute('data-busy') || !form.reportValidity()) return;
  var b = e.submitter || form.querySelector('[type="submit"], button:not([type])');
  form.setAttribute('data-busy', '1');
  if (b) b.disabled = true;
  tell(form, 'Sending…');
  send(form, d).then(function (r) {
    if (!r.ok) {
      var k = Object.keys(r.errors || {})[0], f = k && form.querySelector('[data-cms-field="' + k + '"]');
      tell(form, (k && r.errors[k]) || r.message || 'The form could not be sent. Please try again.', true);
      if (f) f.focus();
      return;
    }
    form.dispatchEvent(new CustomEvent('cms:lead', { detail: r, bubbles: true }));
    if (r.redirect) { location.href = r.redirect; return; }
    form.reset();
    tell(form, r.message || 'Thank you. We got your message.').focus();
  }, function () { tell(form, 'You seem to be offline, so nothing was sent. Please try again.', true); })
    .then(function () { form.removeAttribute('data-busy'); if (b) b.disabled = false; });
}
// On the form itself and before its other listeners, so "send" replaces what the theme would do; visitor counting, which
// listens on the document, still sees the form being sent.
window.addEventListener('submit', function (e) {
  var f = e.target;
  if (!f || !f.getAttribute || !f.getAttribute('data-cms-lead') || f._cmsLead) return;
  f._cmsLead = 1;
  f.addEventListener('submit', onSubmit, true);
}, true);
})();
