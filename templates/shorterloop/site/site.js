(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const finePointer = matchMedia('(hover: hover) and (pointer: fine)');
  const desktop = matchMedia('(min-width: 1180px)');
  const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])';

  // Each element remembers whether it should be open, so a late hide timer never hides a reopened element.
  const reveal = (el) => {
    el._open = true;
    clearTimeout(el._hide);
    el.hidden = false;
    if (reduce.matches) { el.classList.add('is-open'); return; }
    requestAnimationFrame(() => requestAnimationFrame(() => { if (el._open) el.classList.add('is-open'); }));
  };
  const conceal = (el, instant) => {
    el._open = false;
    clearTimeout(el._hide);
    el.classList.remove('is-open');
    if (instant || reduce.matches) { el.hidden = true; return; }
    el._hide = setTimeout(() => { if (!el._open) el.hidden = true; }, 220);
  };

  // Mega menus: WAI-ARIA disclosure navigation. Each panel follows its button in the DOM.
  const scrim = document.querySelector('[data-scrim]');
  const triggers = [...document.querySelectorAll('[data-menu]')];
  const panelOf = (btn) => document.getElementById(btn.getAttribute('aria-controls'));
  let current = null;
  let pinned = false;
  let openTimer;
  let closeTimer;

  const closeMenu = ({ focusTrigger = false, instant = false, keepScrim = false } = {}) => {
    clearTimeout(openTimer);
    clearTimeout(closeTimer);
    if (!keepScrim) conceal(scrim, instant);
    if (!current) return;
    const btn = current;
    current = null;
    btn.setAttribute('aria-expanded', 'false');
    conceal(panelOf(btn), instant);
    if (focusTrigger) btn.focus();
  };

  const openMenu = (btn, byHover) => {
    clearTimeout(closeTimer);
    if (current === btn) { if (!byHover) pinned = true; return; }
    const switching = Boolean(current);
    if (switching) closeMenu({ instant: true, keepScrim: true });
    current = btn;
    pinned = !byHover;
    btn.setAttribute('aria-expanded', 'true');
    const panel = panelOf(btn);
    if (switching) { panel._open = true; panel.hidden = false; panel.classList.add('is-open'); } else reveal(panel);
    if (!scrim._open) reveal(scrim);
  };

  triggers.forEach((btn) => {
    const item = btn.parentElement;
    btn.addEventListener('click', () => {
      if (current === btn && pinned) closeMenu();
      else openMenu(btn, false);
    });
    btn.addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowDown') return;
      e.preventDefault();
      openMenu(btn, false);
      panelOf(btn).querySelector(FOCUSABLE)?.focus();
    });
    item.addEventListener('focusout', () => {
      setTimeout(() => {
        const a = document.activeElement;
        const stillHere = item.contains(a) || (a === document.body && item.matches(':hover'));
        if (current === btn && !stillHere) closeMenu();
      });
    });
    item.addEventListener('mouseenter', () => {
      if (!finePointer.matches) return;
      clearTimeout(closeTimer);
      if (current && current !== btn) openMenu(btn, true);
      else openTimer = setTimeout(() => openMenu(btn, true), 90);
    });
    item.addEventListener('mouseleave', () => {
      if (!finePointer.matches) return;
      clearTimeout(openTimer);
      if (current === btn && !pinned) closeTimer = setTimeout(() => closeMenu(), 240);
    });
  });

  scrim.addEventListener('click', () => closeMenu());
  document.addEventListener('pointerdown', (e) => {
    if (current && !current.parentElement.contains(e.target)) closeMenu();
  });

  // Drawer
  const drawer = document.getElementById('drawer');
  const openBtn = document.querySelector('[data-drawer-open]');
  const backdrop = [document.querySelector('[data-header]'), document.getElementById('main'), document.querySelector('.skip'), document.querySelector('[data-consent]')];

  const openDrawer = () => {
    reveal(drawer);
    openBtn.setAttribute('aria-expanded', 'true');
    backdrop.forEach((el) => el && (el.inert = true));
    document.body.style.overflow = 'hidden';
    drawer.querySelector('[data-drawer-close]').focus();
  };
  const closeDrawer = (returnFocus = true) => {
    if (!drawer._open) return;
    conceal(drawer);
    openBtn.setAttribute('aria-expanded', 'false');
    backdrop.forEach((el) => el && (el.inert = false));
    document.body.style.overflow = '';
    if (returnFocus) openBtn.focus();
  };
  openBtn.addEventListener('click', openDrawer);
  drawer.querySelector('[data-drawer-close]').addEventListener('click', () => closeDrawer());
  drawer.addEventListener('keydown', (e) => {
    if (e.key !== 'Tab') return;
    const list = [...drawer.querySelectorAll(FOCUSABLE)].filter((el) => el.offsetParent !== null);
    const first = list[0];
    const last = list[list.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });
  drawer.querySelectorAll('[data-accordion]').forEach((btn) => btn.addEventListener('click', () => {
    const open = btn.getAttribute('aria-expanded') !== 'true';
    btn.setAttribute('aria-expanded', String(open));
    document.getElementById(btn.getAttribute('aria-controls')).hidden = !open;
  }));

  desktop.addEventListener('change', (e) => {
    closeMenu({ instant: true });
    if (e.matches && drawer._open) {
      closeDrawer(false);
      document.querySelector('.nav__link').focus();
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (drawer._open) closeDrawer();
    else if (current) closeMenu({ focusTrigger: current.parentElement.contains(document.activeElement) });
  });

  // Film. It plays the product scenes only: the title and end cards repeat the headline in other words.
  // Only on pages that have the film.
  if (document.getElementById('film')) {
    const LOOP_START = 5.2;
    const LOOP_END = 43.6;
    const FIRST_FRAME = 12;
    const film = document.getElementById('film');
    const video = film.querySelector('video');
    const toggle = film.querySelector('[data-film-toggle]');
    const startBtn = film.querySelector('[data-film-start]');
    const headline = document.querySelector('[data-headline]');
    const chapters = [...film.querySelectorAll('.chapter')];
    const sprites = [...document.querySelectorAll('.sprite')].map((el) => [el, el.dataset.for.split(' ').map(Number)]);
    const starts = chapters.map((c) => Number(c.dataset.start));
    let userPaused = reduce.matches;
    let inView = false;
    let lastIdx = -1;
    let loaded = document.readyState === 'complete';
    let frame;

    video.removeAttribute('controls');
    video.currentTime = FIRST_FRAME;
    if (!reduce.matches) headline.classList.add('is-synced');

    const render = () => {
      let t = video.currentTime;
      if (t >= LOOP_END && !video.paused) { video.currentTime = LOOP_START; t = LOOP_START; }
      let idx = 0;
      starts.forEach((s, i) => { if (t >= s) idx = i; });
      chapters.forEach((c, i) => {
        const end = starts[i + 1] ?? LOOP_END;
        c.classList.toggle('is-done', i < idx);
        c.parentElement.classList.toggle('is-active', i === idx);
        const p = i === idx ? Math.max(0, Math.min(1, (t - starts[i]) / (end - starts[i]))) : i < idx ? 1 : 0;
        c.querySelector('.chapter__fill').style.setProperty('--p', p.toFixed(4));
      });
      if (idx !== lastIdx) chapters.forEach((c, i) => { if (i === idx) c.setAttribute('aria-current', 'step'); else c.removeAttribute('aria-current'); });
      if (idx === 3 && lastIdx !== 3 && lastIdx !== -1) {
        headline.classList.remove('is-restriking');
        void headline.offsetWidth;
        headline.classList.add('is-restriking');
      }
      if (idx !== lastIdx) sprites.forEach(([el, on]) => el.classList.toggle('is-live', on.includes(idx)));
      lastIdx = idx;
      headline.toggleAttribute('data-shipped', idx >= 5);
    };
    const tick = () => { render(); frame = requestAnimationFrame(tick); };

    const setPausedUi = (paused) => {
      toggle.classList.toggle('is-paused', paused);
      toggle.setAttribute('aria-label', paused ? 'Play the film' : 'Pause the film');
    };
    const play = () => video.play().catch(() => { startBtn.hidden = false; setPausedUi(true); });

    video.addEventListener('play', () => { setPausedUi(false); startBtn.hidden = true; cancelAnimationFrame(frame); tick(); });
    video.addEventListener('pause', () => { setPausedUi(true); cancelAnimationFrame(frame); render(); });
    video.addEventListener('ended', () => { video.currentTime = LOOP_START; play(); });
    video.addEventListener('seeked', render);
    video.addEventListener('loadedmetadata', () => { if (video.currentTime < 1) video.currentTime = FIRST_FRAME; render(); });

    toggle.addEventListener('click', () => {
      if (video.paused) { userPaused = false; play(); } else { userPaused = true; video.pause(); }
    });
    startBtn.addEventListener('click', () => { toggle.focus(); userPaused = false; play(); });
    chapters.forEach((c, i) => c.addEventListener('click', () => {
      video.currentTime = starts[i];
      render();
      userPaused = false;
      play();
    }));

    // The observer is the only autoplay path, so an off-screen film never downloads.
    new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      if (!inView && !video.paused) video.pause();
      else if (inView && video.paused && !userPaused && loaded) play();
    }, { threshold: 0.25 }).observe(film);

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) video.pause();
      else if (inView && !userPaused) play();
    });

    // Wait for the page to finish loading, so the film never competes with the fonts.
    addEventListener('load', () => { loaded = true; if (inView && video.paused && !userPaused) play(); });

    if (reduce.matches) startBtn.hidden = false;
    setPausedUi(true);
    render();
  }

  // Trial and demo clicks, by placement, for whichever analytics the site loads.
  document.addEventListener('click', (e) => {
    const cta = e.target.closest('[data-cta]');
    if (!cta) return;
    const placement = cta.dataset.cta;
    const event = placement.endsWith('demo') ? 'demo_click' : 'trial_click';
    window.posthog?.capture?.(event, { placement });
    (window.dataLayer = window.dataLayer || []).push({ event, placement });
  });

  // Consent
  // Accepting removes the question for good. After a decline the cookie stays in the corner,
  // so people can open the question again and change their answer.
  const consent = document.querySelector('[data-consent]');
  if (consent) {
    const bubble = consent.querySelector('#consent-bubble');
    const cookieBtn = consent.querySelector('[data-consent-toggle]');
    let choice = null;
    try { choice = localStorage.getItem('sl-consent'); } catch (e) {}
    const setOpen = (open) => {
      bubble.hidden = !open;
      cookieBtn.setAttribute('aria-expanded', String(open));
    };
    if (choice !== 'accepted') {
      setOpen(!choice);
      consent.hidden = false;
    }
    cookieBtn.addEventListener('click', () => {
      consent.style.setProperty('--consent-delay', '0ms');
      setOpen(bubble.hidden);
    });
    consent.querySelectorAll('[data-consent-choice]').forEach((b) => b.addEventListener('click', () => {
      const answer = b.dataset.consentChoice;
      try { localStorage.setItem('sl-consent', answer); } catch (e) {}
      if (answer === 'accepted') {
        consent.hidden = true;
        document.getElementById('main').focus({ preventScroll: true });
      } else {
        setOpen(false);
        cookieBtn.focus();
      }
    }));
    consent.addEventListener('keydown', (e) => {
      let answered = false;
      try { answered = !!localStorage.getItem('sl-consent'); } catch (err) {}
      if (e.key === 'Escape' && answered && !bubble.hidden) { setOpen(false); cookieBtn.focus(); }
    });
  }
})();
