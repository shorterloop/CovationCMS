/* Block library behaviour: headers and mega menus, the phone menu and drawer, dropdowns, tabs, notices and number
   steppers. Loaded only on pages that have them. Without it menus still open on hover and focus, dropdowns still
   open (they are <details>), and the first tab panel shows. */
(() => {
  const wide = () => matchMedia('(min-width: 901px)').matches;
  const triggers = nav => [...nav.querySelectorAll('.lib-nav__trigger')];
  const close = (nav, except) => triggers(nav).forEach(t => { if (t !== except) t.setAttribute('aria-expanded', 'false'); });
  const focusables = root => [...root.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select, textarea, summary, [tabindex]:not([tabindex="-1"])')]
    .filter(el => el.offsetParent !== null || el === document.activeElement);

  document.querySelectorAll('[data-lib-nav]').forEach(nav => {
    nav.setAttribute('data-js', '');
    const burger = nav.querySelector('.lib-nav__burger');
    const menu = nav.querySelector('.lib-nav__menu');
    const drawer = nav.classList.contains('lib-nav--drawer');
    const mdrawer = nav.classList.contains('lib-nav--mdrawer');
    const tops = () => menu ? [...menu.children].map(li => li.querySelector(':scope > .lib-nav__link, :scope > .lib-nav__trigger, :scope > details > summary')).filter(Boolean) : [];
    const panelLinks = t => { const p = t.nextElementSibling; return p ? [...p.querySelectorAll('a[href], button')].filter(el => el.offsetParent !== null) : []; };

    triggers(nav).forEach(t => {
      t.setAttribute('aria-expanded', 'false');
      t.addEventListener('click', () => {
        const open = t.getAttribute('aria-expanded') !== 'true';
        close(nav, t);
        t.setAttribute('aria-expanded', String(open));
      });
      t.addEventListener('keydown', e => {
        if (e.key === 'ArrowDown' && (wide() && !drawer)) {
          e.preventDefault();
          t.setAttribute('aria-expanded', 'true');
          close(nav, t);
          const first = panelLinks(t)[0];
          if (first) first.focus();
        }
      });
      const item = t.parentElement;
      let timer = 0;
      item.addEventListener('mouseenter', () => { if (wide() && !drawer) { clearTimeout(timer); close(nav, t); } });
      item.addEventListener('mouseleave', () => { if (wide() && !drawer) timer = setTimeout(() => t.setAttribute('aria-expanded', 'false'), 120); });
    });

    nav.addEventListener('keydown', e => {
      if (e.defaultPrevented) return;
      if (e.key === 'Escape') {
        const open = triggers(nav).find(t => t.getAttribute('aria-expanded') === 'true');
        if (open) { open.setAttribute('aria-expanded', 'false'); open.focus(); }
        else if (burger && burger.getAttribute('aria-expanded') === 'true') { setMenu(false); burger.focus(); }
        return;
      }
      if (!wide() || drawer) {
        // keep focus inside an open drawer
        if (e.key === 'Tab' && nav.classList.contains('is-open') && (drawer || mdrawer)) {
          const list = focusables(nav);
          const first = list[0], last = list[list.length - 1];
          if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
          else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
        }
        return;
      }
      // Left and right move along the top items; up and down move inside an open panel.
      const items = tops();
      const at = items.indexOf(document.activeElement);
      if (at > -1 && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) {
        e.preventDefault();
        const next = items[(at + (e.key === 'ArrowRight' ? 1 : -1) + items.length) % items.length];
        close(nav);
        next.focus();
        return;
      }
      const open = triggers(nav).find(t => t.getAttribute('aria-expanded') === 'true');
      if (open && (e.key === 'ArrowDown' || e.key === 'ArrowUp') && open.nextElementSibling && open.nextElementSibling.contains(document.activeElement)) {
        e.preventDefault();
        const links = panelLinks(open);
        const i = links.indexOf(document.activeElement);
        const n = i + (e.key === 'ArrowDown' ? 1 : -1);
        if (n < 0) open.focus(); else if (links[n]) links[n].focus();
      }
    });
    nav.addEventListener('focusout', e => { if (!nav.contains(e.relatedTarget) && wide() && !drawer) close(nav); });
    document.addEventListener('click', e => { if (!nav.contains(e.target)) close(nav); });

    function setMenu(open) {
      if (!burger) return;
      nav.classList.toggle('is-open', open);
      burger.setAttribute('aria-expanded', String(open));
      burger.setAttribute('aria-label', open ? 'Close the menu' : 'Open the menu');
      document.documentElement.style.overflow = open && (drawer || !wide()) ? 'hidden' : '';
      if (!open) close(nav);
      if (open && (drawer || mdrawer)) { const first = tops()[0]; if (first) setTimeout(() => first.focus(), 30); }
    }
    // clicking the dimmed page behind a drawer closes it
    nav.addEventListener('click', e => { if (e.target === nav && nav.classList.contains('is-open')) setMenu(false); });
    // following an in-page link from the phone menu closes it
    if (menu) menu.addEventListener('click', e => { const a = e.target.closest('a[href]'); if (a && nav.classList.contains('is-open') && a.getAttribute('href').startsWith('#')) setMenu(false); });
    if (burger) {
      burger.setAttribute('aria-expanded', 'false');
      burger.addEventListener('click', () => setMenu(!nav.classList.contains('is-open')));
      matchMedia('(min-width: 901px)').addEventListener('change', e => { if (e.matches && !drawer) setMenu(false); });
    }
  });

  // Dropdowns and flyouts are <details data-lib-dd>: Esc and clicks elsewhere close them, one open at a time.
  const dds = [...document.querySelectorAll('details[data-lib-dd]')];
  const shut = (d, focus) => { if (!d.open) return; d.open = false; if (focus) { const s = d.querySelector(':scope > summary'); if (s) s.focus(); } };
  dds.forEach(d => {
    const summary = d.querySelector(':scope > summary');
    if (summary) summary.setAttribute('aria-haspopup', 'true');
    const sync = () => { if (summary) summary.setAttribute('aria-expanded', String(d.open)); };
    sync();
    d.addEventListener('toggle', () => {
      sync();
      if (d.open) dds.forEach(o => { if (o !== d && !o.contains(d) && !d.contains(o)) o.open = false; });
      else d.querySelectorAll('details[data-lib-dd][open]').forEach(o => { o.open = false; });
    });
    d.addEventListener('keydown', e => {
      if (e.key === 'Escape' && d.open) { e.stopPropagation(); shut(d, true); return; }
      if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && d.open) {
        const items = [...d.querySelectorAll(':scope > .lib-dd__menu > a, :scope > .lib-dd__menu > button, :scope > .lib-dd__menu > details > summary')];
        if (!items.length) return;
        e.preventDefault(); e.stopPropagation();
        const i = items.indexOf(document.activeElement);
        const n = e.key === 'ArrowDown' ? (i + 1) % items.length : (i <= 0 ? items.length - 1 : i - 1);
        items[n].focus();
      }
    });
    d.addEventListener('focusout', e => { if (e.relatedTarget && !d.contains(e.relatedTarget)) d.open = false; });
  });
  if (dds.length) document.addEventListener('click', e => dds.forEach(d => { if (d.open && !d.contains(e.target)) d.open = false; }));

  // Sticky and see-through headers change once the page scrolls.
  const watched = [...document.querySelectorAll('.lib-nav--sticky, .lib-nav--transparent')];
  if (watched.length) {
    const on = () => watched.forEach(n => n.classList.toggle('is-scrolled', scrollY > 8));
    addEventListener('scroll', on, { passive: true });
    on();
  }
  // An announcement bar closed once stays closed for the visit.
  document.querySelectorAll('.lib-announce').forEach(bar => {
    const key = 'lib-announce:' + bar.textContent.trim().slice(0, 60);
    try { if (sessionStorage.getItem(key)) { bar.hidden = true; return; } } catch (e) { /* storage blocked */ }
    const x = bar.querySelector('.lib-announce__close');
    if (x) x.addEventListener('click', () => { bar.hidden = true; try { sessionStorage.setItem(key, '1'); } catch (e) { /* ignore */ } });
  });
  // A notice with a data-lib-dismiss button (cookie bars) stays away once dismissed.
  document.querySelectorAll('[data-lib-dismiss]').forEach(btn => {
    const box = btn.closest('[data-lib]');
    if (!box) return;
    const key = 'lib-dismiss:' + btn.getAttribute('data-lib-dismiss');
    try { if (localStorage.getItem(key)) { box.hidden = true; return; } } catch (e) { /* storage blocked */ }
    btn.addEventListener('click', () => { box.hidden = true; try { localStorage.setItem(key, '1'); } catch (e) { /* ignore */ } });
  });
  // Number steppers: buttons with data-lib-step next to a number field.
  document.querySelectorAll('[data-lib-step]').forEach(btn => btn.addEventListener('click', () => {
    const input = btn.parentElement && btn.parentElement.querySelector('input[type="number"]');
    if (!input) return;
    const step = Number(btn.getAttribute('data-lib-step')) || 1;
    const min = input.min === '' ? -Infinity : Number(input.min), max = input.max === '' ? Infinity : Number(input.max);
    input.value = String(Math.min(max, Math.max(min, (Number(input.value) || 0) + step)));
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }));

  // Tabs: role=tablist with role=tab buttons pointing at panels (aria-controls). Hover also switches in mega menus.
  document.querySelectorAll('[data-lib-tabs]').forEach(box => {
    const tabs = [...box.querySelectorAll('[role="tab"]')];
    if (!tabs.length) return;
    const show = tab => tabs.forEach(t => {
      const on = t === tab, panel = document.getElementById(t.getAttribute('aria-controls'));
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      if (panel) panel.hidden = !on;
    });
    tabs.forEach((t, i) => {
      t.addEventListener('click', () => show(t));
      if (box.hasAttribute('data-lib-hover')) t.addEventListener('mouseenter', () => show(t));
      t.addEventListener('keydown', e => {
        const d = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
        if (!d) return;
        e.preventDefault();
        e.stopPropagation();
        const n = tabs[(i + d + tabs.length) % tabs.length];
        show(n); n.focus();
      });
    });
    show(tabs.find(t => t.getAttribute('aria-selected') === 'true') || tabs[0]);
  });

  // File pickers: show the chosen file's name in the drop area.
  document.querySelectorAll('.lib-file input[type="file"]').forEach(input => input.addEventListener('change', () => {
    const name = input.closest('.lib-file').querySelector('[data-lib-file-name]');
    if (name) name.textContent = input.files && input.files.length ? [...input.files].map(f => f.name).join(', ') : 'Drop a file here';
  }));

  // Videos. Nothing moves for people who ask for less motion, and an embedded player loads nothing from its site
  // until the reader presses play.
  const still = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  document.querySelectorAll('video[data-lib-autoplay]').forEach(video => {
    const box = video.closest('.lib-vbg');
    const toggle = box && box.querySelector('[data-lib-vtoggle]');
    const src = video.currentSrc || video.getAttribute('src') || (video.querySelector('source') || {}).src;
    if (!src) return;
    const label = on => { if (!toggle) return; toggle.setAttribute('aria-label', on ? 'Pause the background video' : 'Play the background video');
      toggle.innerHTML = on ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5h3v14H8zM13 5h3v14h-3z" fill="currentColor"/></svg>' : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z" fill="currentColor"/></svg>'; };
    const play = () => { video.muted = true; const p = video.play(); if (p && p.catch) p.catch(() => {}); label(true); };
    const stop = () => { video.pause(); label(false); };
    const fit = () => { if (still.matches) { stop(); if (toggle) toggle.hidden = true; } else { if (toggle) toggle.hidden = false; play(); } };
    if (toggle) toggle.addEventListener('click', () => { if (video.paused) play(); else stop(); });
    if (still.addEventListener) still.addEventListener('change', fit);
    fit();
  });
  const ytId = u => (String(u).match(/(?:youtube(?:-nocookie)?\.com\/(?:watch\?(?:[^#]*&)?v=|embed\/|shorts\/|live\/)|youtu\.be\/)([\w-]{11})/) || [])[1];
  const vimeoId = u => (String(u).match(/vimeo\.com\/(?:video\/|channels\/[\w-]+\/)?(\d{5,12})/) || [])[1];
  document.querySelectorAll('[data-lib-video]').forEach(box => {
    const link = box.querySelector('.lib-vplayer__play');
    if (!link) return;
    link.addEventListener('click', e => {
      const url = (box.getAttribute('data-lib-video') || '').trim();
      e.preventDefault();
      if (!url || url === '#') return;
      const title = (link.getAttribute('aria-label') || 'Video').replace(/^Play the video: /, '');
      let el;
      const yt = ytId(url), vm = !yt && vimeoId(url);
      if (yt || vm) {
        el = document.createElement('iframe');
        el.src = yt ? 'https://www.youtube-nocookie.com/embed/' + yt + '?autoplay=1&rel=0' : 'https://player.vimeo.com/video/' + vm + '?autoplay=1&dnt=1';
        el.title = title;
        el.allow = 'autoplay; fullscreen; picture-in-picture; encrypted-media';
        el.allowFullscreen = true;
        el.referrerPolicy = 'strict-origin-when-cross-origin';
      } else if (/^(https?:\/\/|\/(?!\/))[^\s"'<>]+$/i.test(url)) {
        el = document.createElement('video');
        el.src = url; el.controls = true; el.playsInline = true; el.autoplay = true;
        el.setAttribute('aria-label', title);
      } else return;
      box.classList.add('is-playing');
      box.append(el);
      el.focus && el.focus();
    });
  });

  // Share buttons: each link shares the page it is on (its canonical address when it has one). Copy link copies it;
  // phones that have their own share menu get a More button for it.
  document.querySelectorAll('[data-lib-share]').forEach(bar => {
    const canon = document.querySelector('link[rel="canonical"]');
    const url = (canon && /^https?:\/\//.test(canon.href) ? canon.href : location.href.split('#')[0]);
    const title = document.title || '';
    const u = encodeURIComponent(url), t = encodeURIComponent(title);
    const make = {
      x: 'https://x.com/intent/post?url=' + u + '&text=' + t,
      linkedin: 'https://www.linkedin.com/sharing/share-offsite/?url=' + u,
      facebook: 'https://www.facebook.com/sharer/sharer.php?u=' + u,
      whatsapp: 'https://wa.me/?text=' + encodeURIComponent((title ? title + ' ' : '') + url),
      email: 'mailto:?subject=' + t + '&body=' + u,
    };
    bar.querySelectorAll('a[data-share]').forEach(a => { const h = make[a.getAttribute('data-share')]; if (h) a.href = h; });
    const copy = bar.querySelector('[data-share="copy"]');
    if (copy) copy.addEventListener('click', () => {
      const said = copy.querySelector('[data-lib-share-said]');
      const done = ok => {
        copy.setAttribute('aria-label', ok ? 'Link copied' : 'Copy the link to this page');
        if (said) { said.textContent = ok ? 'Copied' : 'Copy link'; said.classList.toggle('is-done', ok); }
        if (ok) setTimeout(() => done(false), 2200);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(() => done(true), () => done(false));
    });
    const native = bar.querySelector('[data-share="native"]');
    if (native && navigator.share) {
      native.closest('li').hidden = false;
      native.addEventListener('click', () => { navigator.share({ title, url }).catch(() => {}); });
    }
  });

  // A picture that fails to load never shows its description or file name: it becomes a quiet placeholder.
  const blank = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 3"/>');
  const broken = img => { if (img.dataset.libBroken) return; img.dataset.libBroken = '1'; img.removeAttribute('srcset'); img.src = blank; };
  document.querySelectorAll('[data-lib] img').forEach(img => { const src = img.getAttribute('src') || ''; if (src && !src.startsWith('data:') && img.complete && img.naturalWidth === 0) broken(img); });
  document.addEventListener('error', e => { const t = e.target; if (t && t.tagName === 'IMG' && t.closest('[data-lib]')) broken(t); }, true);
})();
