// Select boxes for the whole admin: every <select> becomes a button that opens a clean list, with search for long
// lists, groups, a tick on the chosen option, a second line from an option's data-hint, and full keyboard use
// (arrows, Home/End, Enter, Escape, type to jump). The real <select> stays underneath, so forms, labels, .value and
// change events work as before. Leave one alone with data-native. Pages inside the editor's frame are not touched.

const SEARCH_FROM = 9;
let open = null;                                   // { sel, pop, close }

export function enhance(sel) {
  if (sel._cmsSelect || sel.multiple || sel.size > 1 || sel.hasAttribute('data-native') || sel.closest('[data-native]')) return;
  const wrap = document.createElement('span');
  wrap.className = 'sel';
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = ['input', 'sel__btn', ...[...sel.classList].filter(c => c !== 'input')].join(' ');
  btn.setAttribute('aria-haspopup', 'listbox');
  btn.setAttribute('aria-expanded', 'false');
  btn.innerHTML = '<span class="sel__text"></span><svg class="sel__chev" viewBox="0 0 20 20" aria-hidden="true"><path d="M5.5 7.5 10 12l4.5-4.5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  if (sel.getAttribute('style')) wrap.setAttribute('style', sel.getAttribute('style'));
  if (sel.title) btn.title = sel.title;
  sel.parentNode.insertBefore(wrap, sel);
  wrap.append(sel, btn);
  sel.classList.add('sel__native');
  sel.tabIndex = -1;
  sel.setAttribute('aria-hidden', 'true');
  sel._cmsSelect = { btn, refresh };

  function label() {
    const l = sel.id && document.querySelector(`label[for="${CSS.escape(sel.id)}"]`);
    return sel.getAttribute('aria-label') || (l && l.textContent.trim()) || '';
  }
  function refresh() {
    const o = sel.options[sel.selectedIndex];
    btn.querySelector('.sel__text').textContent = o ? o.textContent : (sel.getAttribute('placeholder') || 'Choose…');
    btn.classList.toggle('sel__btn--empty', !o || o.value === '');
    btn.disabled = sel.disabled;
    const name = label();
    btn.setAttribute('aria-label', name ? `${name}: ${o ? o.textContent : ''}` : (o ? o.textContent : 'Choose'));
  }

  // keep the button in step when code changes the select
  const proto = HTMLSelectElement.prototype;
  for (const prop of ['value', 'selectedIndex']) {
    const d = Object.getOwnPropertyDescriptor(proto, prop);
    Object.defineProperty(sel, prop, { configurable: true, get() { return d.get.call(this); }, set(v) { d.set.call(this, v); refresh(); } });
  }
  new MutationObserver(refresh).observe(sel, { childList: true, subtree: true, attributes: true, attributeFilter: ['disabled', 'selected', 'label'] });
  sel.addEventListener('change', refresh);
  sel.addEventListener('focus', () => btn.focus());
  if (sel.id) document.querySelectorAll(`label[for="${CSS.escape(sel.id)}"]`).forEach(l => l.addEventListener('click', e => { e.preventDefault(); btn.focus(); }));
  refresh();

  let typed = '', typedAt = 0;
  const jump = ch => {
    const now = Date.now();
    typed = now - typedAt > 700 ? ch : typed + ch;
    typedAt = now;
    const opts = [...sel.options].filter(o => !o.disabled);
    const hit = opts.find(o => o.textContent.trim().toLowerCase().startsWith(typed.toLowerCase()));
    if (hit) return hit;
    return null;
  };
  btn.addEventListener('click', () => (open && open.sel === sel ? close() : show()));
  btn.addEventListener('keydown', e => {
    if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) { e.preventDefault(); show(); return; }
    if (e.key.length === 1 && !e.metaKey && !e.ctrlKey && !e.altKey) {
      const o = jump(e.key);
      if (o && o.index !== sel.selectedIndex) choose(o.index, false);
    }
  });

  function choose(index, focus = true) {
    if (index !== sel.selectedIndex) {
      sel.selectedIndex = index;
      sel.dispatchEvent(new Event('input', { bubbles: true }));
      sel.dispatchEvent(new Event('change', { bubbles: true }));
    }
    refresh();
    if (focus) btn.focus();
  }

  function show() {
    if (sel.disabled) return;
    close();
    const pop = document.createElement('div');
    pop.className = 'sel__pop';
    pop.setAttribute('role', 'listbox');
    const listId = 'sel-' + Math.random().toString(36).slice(2, 9);
    pop.id = listId;
    btn.setAttribute('aria-controls', listId);
    const many = sel.options.length >= SEARCH_FROM;
    pop.innerHTML = `${many ? '<div class="sel__search"><input type="search" placeholder="Search" aria-label="Search options" autocomplete="off"></div>' : ''}<div class="sel__list"></div>`;
    const list = pop.querySelector('.sel__list'), search = pop.querySelector('input');
    let items = [], active = -1;

    const draw = () => {
      const q = search ? search.value.trim().toLowerCase() : '';
      list.innerHTML = '';
      items = [];
      let lastGroup = null;
      for (const o of sel.options) {
        const hint = o.dataset.hint || '';
        if (q && !`${o.textContent} ${hint}`.toLowerCase().includes(q)) continue;
        const g = o.parentElement.tagName === 'OPTGROUP' ? o.parentElement.label : null;
        if (g && g !== lastGroup) { const head = document.createElement('div'); head.className = 'sel__group'; head.textContent = g; list.append(head); }
        lastGroup = g;
        const row = document.createElement('div');
        row.className = 'sel__opt';
        row.setAttribute('role', 'option');
        row.id = `${listId}-${o.index}`;
        row.setAttribute('aria-selected', o.index === sel.selectedIndex ? 'true' : 'false');
        if (o.disabled) row.setAttribute('aria-disabled', 'true');
        row.innerHTML = `<svg class="sel__tick" viewBox="0 0 20 20" aria-hidden="true"><path d="m5 10.5 3.2 3.2L15 7" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg><span class="sel__label"></span>`;
        row.querySelector('.sel__label').textContent = o.textContent;
        if (hint) { const s = document.createElement('small'); s.textContent = hint; row.querySelector('.sel__label').append(s); }
        row.addEventListener('mousedown', e => e.preventDefault());
        row.addEventListener('click', () => { if (!o.disabled) { choose(o.index); close(); } });
        row.addEventListener('mousemove', () => setActive(items.indexOf(row)));
        row._index = o.index;
        list.append(row);
        items.push(row);
      }
      if (!items.length) list.innerHTML = '<div class="sel__none">Nothing matches</div>';
      setActive(Math.max(0, items.findIndex(r => r._index === sel.selectedIndex)), true);
    };
    const setActive = (i, scroll) => {
      items.forEach(r => r.classList.remove('sel__opt--active'));
      active = i;
      const r = items[i];
      if (!r) return;
      r.classList.add('sel__opt--active');
      (search || btn).setAttribute('aria-activedescendant', r.id);
      if (scroll) r.scrollIntoView({ block: 'nearest' });
    };
    const move = d => {
      let i = active;
      for (let n = 0; n < items.length; n++) {
        i = (i + d + items.length) % items.length;
        if (items[i].getAttribute('aria-disabled') !== 'true') break;
      }
      setActive(i, true);
    };
    const key = e => {
      if (e.key === 'ArrowDown') { e.preventDefault(); move(1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1); }
      else if (e.key === 'Home') { e.preventDefault(); setActive(0, true); }
      else if (e.key === 'End') { e.preventDefault(); setActive(items.length - 1, true); }
      else if (e.key === 'Enter') { e.preventDefault(); const r = items[active]; if (r && r.getAttribute('aria-disabled') !== 'true') { choose(r._index); close(); } }
      else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); btn.focus(); }
      else if (e.key === 'Tab') close();
      else if (!search && e.key.length === 1 && !e.metaKey && !e.ctrlKey) {
        const o = jump(e.key);
        const i = o ? items.findIndex(r => r._index === o.index) : -1;
        if (i >= 0) setActive(i, true);
      }
    };
    document.body.append(pop);
    draw();
    place(btn, pop);
    btn.setAttribute('aria-expanded', 'true');
    btn.classList.add('sel__btn--open');
    if (search) { search.addEventListener('input', draw); search.addEventListener('keydown', key); search.focus(); }
    else btn.addEventListener('keydown', key);
    const outside = e => { if (!pop.contains(e.target) && e.target !== btn && !btn.contains(e.target)) close(); };
    const reposition = e => { if (!pop.contains(e.target)) place(btn, pop); };
    setTimeout(() => document.addEventListener('mousedown', outside, true));
    window.addEventListener('resize', reposition);
    document.addEventListener('scroll', reposition, true);
    open = {
      sel, pop,
      close() {
        pop.remove();
        btn.setAttribute('aria-expanded', 'false');
        btn.classList.remove('sel__btn--open');
        btn.removeAttribute('aria-activedescendant');
        btn.removeEventListener('keydown', key);
        document.removeEventListener('mousedown', outside, true);
        window.removeEventListener('resize', reposition);
        document.removeEventListener('scroll', reposition, true);
      },
    };
  }
}

function close() { if (open) { const o = open; open = null; o.close(); } }

// A list never outlives its box: leaving the page, redrawing the screen or Escape anywhere closes it.
addEventListener('hashchange', close);
addEventListener('popstate', close);
document.addEventListener('keydown', e => { if (e.key === 'Escape' && open) close(); });
new MutationObserver(() => { if (open && !open.sel.isConnected) close(); }).observe(document.documentElement, { childList: true, subtree: true });

function place(btn, pop) {
  const r = btn.getBoundingClientRect(), vh = innerHeight, vw = innerWidth;
  pop.style.minWidth = r.width + 'px';
  pop.style.maxWidth = Math.max(r.width, Math.min(420, vw - 16)) + 'px';
  const h = Math.min(pop.scrollHeight, 340);
  const below = vh - r.bottom - 8, above = r.top - 8;
  const up = below < Math.min(h, 220) && above > below;
  pop.style.maxHeight = Math.max(140, Math.min(340, up ? above : below)) + 'px';
  pop.style.top = (up ? Math.max(8, r.top - Math.min(h, above) - 4) : r.bottom + 4) + 'px';
  pop.style.left = Math.min(Math.max(8, r.left), vw - pop.offsetWidth - 8) + 'px';
}

export function enhanceAll(root = document) {
  if (root.tagName === 'SELECT') return enhance(root);
  root.querySelectorAll && root.querySelectorAll('select').forEach(enhance);
}

if (typeof document !== 'undefined') {
  const start = () => {
    enhanceAll(document);
    new MutationObserver(list => {
      for (const m of list) for (const n of m.addedNodes) if (n.nodeType === 1) enhanceAll(n);
    }).observe(document.body, { childList: true, subtree: true });
  };
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', start) : start();
}
