/* The home page's three-step demo: edit the words, pick the colour, publish. A 10 s loop with a pause button;
   under reduced motion it rests on the finished state. */
(() => {
  const root = document.querySelector('[data-demo]');
  if (!root) return;
  const $ = (s) => root.querySelector(s);
  const steps = [...document.querySelectorAll('[data-demo-steps] li')];
  const win = $('.demo__win'), h = $('[data-demo-h]'), pop = $('[data-demo-pop]'), sws = [...root.querySelectorAll('.demo__sw')];
  const pub = $('[data-demo-publish]'), bar = $('[data-demo-bar]'), toast = $('[data-demo-toast]'), state = $('[data-demo-state]');
  const pause = $('[data-demo-pause]');
  const OLD = 'Homes for the north coast', NEW = h.dataset.text, BLUE = '#3346c4', GREEN = '#0f766e';
  const LOOP = 10000, START = [0, 3600, 6600];
  let t = 0, last = 0, playing = true, visible = true;

  function render(t) {
    const step = t < START[1] ? 1 : t < START[2] ? 2 : 3;
    root.dataset.step = step;
    steps.forEach((li, i) => { li.classList.toggle('is-on', i + 1 === step); li.setAttribute('aria-current', i + 1 === step ? 'step' : 'false'); });
    // 1: erase the old headline, then type the new one
    let text = NEW;
    if (t < 400) text = OLD;
    else if (t < 1200) text = OLD.slice(0, Math.round(OLD.length * (1 - (t - 400) / 800)));
    else if (t < 3200) text = NEW.slice(0, Math.round(NEW.length * Math.min(1, (t - 1200) / 1800)));
    if (h.textContent !== text) h.textContent = text;
    h.classList.toggle('is-edit', t >= 300 && t < 3400);
    // 2: the colour popover, the swatch moves, the brand changes
    pop.classList.toggle('is-on', t >= START[1] && t < 6200);
    const green = t >= 4800;
    sws.forEach((s, i) => s.classList.toggle('is-sel', green ? i === 1 : i === 0));
    win.style.setProperty('--brand', green ? GREEN : BLUE);
    // 3: press Publish, fill the bar, show the toast
    pub.classList.toggle('is-press', t >= 6900 && t < 7100);
    bar.style.width = t < 7100 ? '0%' : Math.min(100, (t - 7100) / 13) + '%';
    toast.classList.toggle('is-on', t >= 8500);
    const live = t < 300 || t >= 8400;
    state.textContent = live ? 'Live' : 'Draft';
    state.classList.toggle('is-draft', !live);
  }

  function frame(now) {
    if (playing && visible) { t = (t + Math.min(100, now - last)) % LOOP; render(t); }
    last = now;
    requestAnimationFrame(frame);
  }

  steps.forEach((li, i) => {
    li.tabIndex = 0;
    const go = () => { t = START[i] + (i === 2 ? 0 : 1); render(t); };
    li.addEventListener('click', go);
    li.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
  });

  pause.addEventListener('click', () => {
    playing = !playing;
    pause.setAttribute('aria-label', playing ? 'Pause the demo' : 'Play the demo');
    pause.innerHTML = playing ? '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 3h3v10H4zM9 3h3v10H9z"/></svg>'
                              : '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 2.5v11l9-5.5z"/></svg>';
  });

  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { render(9500); return; }
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; });
  render(0);
  requestAnimationFrame((now) => { last = now; requestAnimationFrame(frame); });
})();

/* The Shorter Loop house ad: one of six, picked at random. The links carry UTM tags so shorterloop.com
   can count the visits this site sends. Without script the first ad stays. */
(() => {
  const slot = document.querySelector('[data-sl-ad]');
  if (!slot) return;
  const ads = [
  {
    "id": "evidence",
    "h": "Stop bad roadmap bets before anyone builds them",
    "p": "Shorter Loop shows the evidence for and against each bet.",
    "cta": "Start a free trial",
    "href": "https://app.shorterloop.com/register?utm_source=covationlabs&utm_medium=house-ad&utm_campaign=covationlabs-site&utm_content=evidence"
  },
  {
    "id": "trial",
    "h": "Try Shorter Loop product management software",
    "p": "The trial is free for 14 days. You don't need a credit card.",
    "cta": "Start a free trial",
    "href": "https://app.shorterloop.com/register?utm_source=covationlabs&utm_medium=house-ad&utm_campaign=covationlabs-site&utm_content=trial"
  },
  {
    "id": "g2",
    "h": "Rated 4.7 out of 5 from 26 reviews on G2",
    "p": "Product teams use Shorter Loop to decide what to build next.",
    "cta": "Visit shorterloop.com",
    "href": "https://shorterloop.com?utm_source=covationlabs&utm_medium=house-ad&utm_campaign=covationlabs-site&utm_content=g2"
  },
  {
    "id": "integrity",
    "h": "Product management built on Product Integrity",
    "p": "Every roadmap bet tied to what customers really said.",
    "cta": "Visit shorterloop.com",
    "href": "https://shorterloop.com?utm_source=covationlabs&utm_medium=house-ad&utm_campaign=covationlabs-site&utm_content=integrity"
  },
  {
    "id": "demo",
    "h": "See Shorter Loop with your own roadmap",
    "p": "A walkthrough with the team that builds it.",
    "cta": "Book a demo",
    "href": "https://shorterloop.com/demo?utm_source=covationlabs&utm_medium=house-ad&utm_campaign=covationlabs-site&utm_content=demo"
  },
  {
    "id": "cms-team",
    "h": "From the team behind Covation Labs CMS",
    "p": "Shorter Loop is the product management software we build every day.",
    "cta": "Visit shorterloop.com",
    "href": "https://shorterloop.com?utm_source=covationlabs&utm_medium=house-ad&utm_campaign=covationlabs-site&utm_content=cms-team"
  }
];
  const ad = ads[Math.floor(Math.random() * ads.length)];
  slot.querySelector('[data-sl-ad-h]').textContent = ad.h;
  slot.querySelector('[data-sl-ad-p]').textContent = ad.p;
  const a = slot.querySelector('[data-sl-ad-a]');
  a.textContent = ad.cta;
  a.href = ad.href;
  slot.dataset.slAd = ad.id;
})();
