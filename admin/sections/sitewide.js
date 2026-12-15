// Site-wide settings (features/sitewide.py): the favicon, the colour mode, the title's prefix and suffix (Settings › Branding),
// and where the static site is hosted with its custom domain (Settings › Domain). Card builders only: Settings places them.
import { api, esc, h, toast, fail, copyText, pageAddress } from '../common.js';

const CHECK = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>';

// The page title as published: the same rule as features/sitewide.py format_title()
export function formatTitle(title, c, home) {
  const t = String(title || '').replace(/\s+/g, ' ').trim();
  if (!t || (home && c.titleSkipHome)) return t;
  const pre = (c.titlePrefix || '').trim(), suf = (c.titleSuffix || '').trim(), sep = c.titleSeparator || '|';
  const low = t.toLowerCase();
  let out = t;
  if (suf && !low.includes(suf.toLowerCase())) out = `${out} ${sep} ${suf}`;
  if (pre && !low.includes(pre.toLowerCase())) out = `${pre} ${sep} ${out}`;
  return out;
}

const isHome = p => /^index\.html?$/i.test(p || '');
const copyBtn = (text, label = 'Copy') => `<button type="button" class="btn btn-xs sw-copy" data-copy="${esc(text)}" aria-label="${esc(label)}: ${esc(text)}">${CHECK}<span>Copy</span></button>`;
function wireCopy(root) {
  root.addEventListener('click', e => {
    const b = e.target.closest('[data-copy]');
    if (!b) return;
    copyText(b.dataset.copy);
    const span = b.querySelector('span');
    if (span) { span.textContent = 'Copied'; setTimeout(() => { span.textContent = 'Copy'; }, 1400); }
  });
}

// ================================================================ Branding: favicon, colour mode, title

export async function brandingCards({ refresh = () => {} } = {}) {
  const st = await api('sitewide');
  const ctx = { st, refresh, redraw: [] };
  const save = async patch => {
    const r = await api('sitewide/settings', { method: 'POST', json: patch });
    Object.assign(st, r);
    ctx.redraw.forEach(f => f());
    refresh();
    return r;
  };
  ctx.save = save;
  return [faviconCard(ctx), titleCard(ctx), colourCard(ctx)];
}

function faviconCard(ctx) {
  const { st } = ctx;
  const card = h(`<section class="card sw-card"><div class="card__head"><div><h2>Favicon</h2><p class="hint">The small picture in the browser tab, in bookmarks and on phones' home screens.</p></div></div>
    <div class="card__body sw-split">
      <div class="sw-preview" aria-live="polite">
        <span class="sw-label">Browser tab</span>
        <div class="sw-browser" aria-hidden="true">
          <div class="sw-browser__tabs"><div class="sw-browser__tab"><span class="sw-browser__icon" data-fav></span><span class="sw-browser__title" data-tab-title></span><span class="sw-browser__x">×</span></div></div>
          <div class="sw-browser__bar"><span class="sw-browser__url" data-url></span></div>
        </div>
        <span class="sw-label">Phone home screen</span>
        <div class="sw-phone" aria-hidden="true"><span class="sw-phone__icon" data-touch></span><span class="sw-phone__name" data-name></span></div>
      </div>
      <div class="sw-actions">
        <label class="btn btn-primary sw-upload"><input type="file" accept="image/png,image/x-icon,image/vnd.microsoft.icon,.ico,image/svg+xml" hidden> <span>Upload a favicon</span></label>
        <button type="button" class="btn" data-remove hidden>Remove: use the theme's icon</button>
        <p class="hint">A square PNG (512 × 512 is best), an ICO or an SVG, up to 512 KB. Publishing makes every size browsers and phones ask for, and a web manifest. It takes the place of the theme's own icon.</p>
        <div data-notes></div>
        <p class="hint" data-next hidden>Shown in the preview now. <a href="/admin/publish">Publish</a> to put it on the live site.</p>
      </div></div></section>`);
  const draw = () => {
    const f = st.favicon;
    const home = (st.pages || []).find(p => isHome(p.path)) || (st.pages || [])[0] || { title: st.siteName, path: 'index.html' };
    card.querySelector('[data-tab-title]').textContent = formatTitle(home.title || st.siteName, st, isHome(home.path)) || st.siteName;
    card.querySelector('[data-url]').textContent = st.customDomain || 'www.example.com';
    card.querySelector('[data-name]').textContent = st.siteName || 'Website';
    card.querySelector('[data-fav]').innerHTML = f ? `<img src="${esc(f.tab)}" alt="" width="16" height="16">` : '<span class="sw-browser__none"></span>';
    card.querySelector('[data-touch]').innerHTML = f && f.touch ? `<img src="${esc(f.touch)}" alt="">` : f ? `<img src="${esc(f.tab)}" alt="" class="sw-phone__small">` : '<span class="sw-phone__none">No icon</span>';
    card.querySelector('[data-remove]').hidden = !f;
    card.querySelector('.sw-upload span').textContent = f ? 'Upload another' : 'Upload a favicon';
    card.querySelector('[data-notes]').innerHTML = f && f.notes.length ? f.notes.map(n => `<p class="notice notice-warn sw-note">${esc(n)}</p>`).join('') : '';
  };
  ctx.redraw.push(draw);
  draw();
  const changed = () => { card.querySelector('[data-next]').hidden = false; ctx.refresh(); };
  card.querySelector('input[type=file]').onchange = async e => {
    const file = e.target.files[0]; e.target.value = '';
    if (!file) return;
    if (file.size > 512 * 1024) return toast('That picture is larger than 512 KB. Export it at 512 × 512 pixels.', 'error');
    const type = file.type || (/\.ico$/i.test(file.name) ? 'image/x-icon' : /\.svg$/i.test(file.name) ? 'image/svg+xml' : 'image/png');
    const label = card.querySelector('.sw-upload span');
    label.textContent = 'Making every size…';
    try {
      const r = await api('sitewide/favicon', { method: 'POST', body: file, headers: { 'Content-Type': type } });
      Object.assign(st, r); ctx.redraw.forEach(f => f()); changed(); dispatchEvent(new Event('cms:branding')); toast('Favicon saved', 'ok');
    } catch (err) { draw(); fail(err); }
  };
  card.querySelector('[data-remove]').onclick = async () => {
    try { Object.assign(st, await api('sitewide/favicon/delete', { method: 'POST' })); ctx.redraw.forEach(f => f()); changed(); dispatchEvent(new Event('cms:branding')); toast("Removed. The theme's icon comes back once you publish.", 'ok'); }
    catch (err) { fail(err); }
  };
  return card;
}

function titleCard(ctx) {
  const { st } = ctx;
  const card = h(`<section class="card sw-card"><div class="card__head"><div><h2>Page titles</h2><p class="hint">Words added to every page's title, as in "About | Acme Studio". They show in the browser tab, in search results and when a link is shared.</p></div></div>
    <form class="card__body">
      <div class="sw-fields">
        <div class="field"><label for="t-pre">Before the title</label><input id="t-pre" type="text" name="titlePrefix" maxlength="80" placeholder="Nothing"></div>
        <div class="field"><label for="t-sep">Between</label><select id="t-sep" name="titleSeparator" class="input">${st.separators.map(x => `<option value="${esc(x)}">${esc(x)}</option>`).join('')}</select></div>
        <div class="field"><label for="t-suf">After the title</label><input id="t-suf" type="text" name="titleSuffix" maxlength="80" placeholder="${esc(st.siteName || 'Acme Studio')}"></div>
      </div>
      <div class="field"><label class="check"><input type="checkbox" name="titleSkipHome"> Leave the home page's title as it is</label>
        <span class="hint">Home pages often carry the name already. A title that already holds these words never gets them twice.</span></div>
      <div class="field"><label for="t-page">Preview a page</label><select id="t-page" class="input" name="page">${(st.pages || []).map(p => `<option value="${esc(p.path)}">${esc(pageAddress(p.path))}${p.title ? ' · ' + esc(p.title) : ''}</option>`).join('')}</select></div>
      <div class="sw-serp" aria-live="polite"><span class="sw-label">In Google</span>
        <div class="sw-serp__site"><span class="sw-serp__fav" data-fav></span><span><span class="sw-serp__name" data-site></span><span class="sw-serp__url" data-url></span></span></div>
        <div class="sw-serp__title" data-title></div><div class="sw-serp__desc" data-desc></div></div>
      <div class="row sw-row"><button class="btn btn-primary">Save</button><span class="hint">Applied when you publish. The draft preview shows it now.</span></div>
    </form></section>`);
  const f = card.querySelector('form');
  f.titlePrefix.value = st.titlePrefix || ''; f.titleSuffix.value = st.titleSuffix || ''; f.titleSeparator.value = st.titleSeparator || '|'; f.titleSkipHome.checked = !!st.titleSkipHome;
  const firstOther = (st.pages || []).find(p => !isHome(p.path));
  if (firstOther) f.page.value = firstOther.path;
  const draw = () => {
    const c = { titlePrefix: f.titlePrefix.value, titleSuffix: f.titleSuffix.value, titleSeparator: f.titleSeparator.value, titleSkipHome: f.titleSkipHome.checked };
    const p = (st.pages || []).find(x => x.path === f.page.value) || { path: 'index.html', title: st.siteName, description: '' };
    const title = formatTitle(p.title || st.siteName, c, isHome(p.path));
    const host = st.customDomain || 'www.example.com';
    card.querySelector('[data-site]').textContent = st.siteName || host;
    card.querySelector('[data-url]').textContent = `https://${host}${pageAddress(p.path) === '/' ? '' : ' › ' + pageAddress(p.path).slice(1).split('/').join(' › ')}`;
    card.querySelector('[data-title]').textContent = title.length > 60 ? title.slice(0, 58).trimEnd() + ' …' : title;
    card.querySelector('[data-title]').title = title;
    const d = p.description || 'This page has no description yet. Search engines then pick words from the page.';
    card.querySelector('[data-desc]').textContent = d.length > 158 ? d.slice(0, 155).trimEnd() + ' …' : d;
    card.querySelector('[data-desc]').classList.toggle('sw-serp__desc--none', !p.description);
    card.querySelector('[data-fav]').innerHTML = st.favicon ? `<img src="${esc(st.favicon.tab)}" alt="" width="18" height="18">` : '';
  };
  ctx.redraw.push(draw);
  f.addEventListener('input', draw); f.addEventListener('change', draw);
  draw();
  f.onsubmit = async e => {
    e.preventDefault();
    try {
      await ctx.save({ titlePrefix: f.titlePrefix.value, titleSuffix: f.titleSuffix.value, titleSeparator: f.titleSeparator.value, titleSkipHome: f.titleSkipHome.checked });
      f.titlePrefix.value = st.titlePrefix; f.titleSuffix.value = st.titleSuffix; draw();
      toast('Saved. Publish to put it on the live site.', 'ok');
    } catch (err) { fail(err); }
  };
  return card;
}

const MODES = [
  ['theme', 'As the theme has it', 'No change: the site looks exactly as the theme makes it.'],
  ['light', 'Light only', 'Always light, even on devices set to dark.'],
  ['dark', 'Dark only', 'Always dark.'],
  ['auto', "Follow the visitor's device", 'Dark when the visitor\'s phone or computer is set to dark, light otherwise.'],
  ['switch', 'Let visitors switch', 'Follows the device at first. A button in the bottom corner switches between light and dark, and each visitor\'s choice is remembered.'],
];

function colourCard(ctx) {
  const { st } = ctx;
  const pal = st.palette || {};
  const source = pal.themeDark ? 'Your theme has its own dark colours. They are used.'
    : pal.vars ? `Your theme has no dark colours, so a dark palette is made from its ${pal.vars} colour settings. Check it in the preview.`
      : 'Your theme sets its colours without variables, so only the page background and text change. Check it in the preview.';
  const card = h(`<section class="card sw-card"><div class="card__head"><div><h2>Light and dark</h2><p class="hint">How the published site looks on light and dark devices.</p></div></div>
    <form class="card__body">
      <fieldset class="sw-modes"><legend class="sw-sr">Colour mode</legend>
        ${MODES.map(([v, l, d]) => `<label class="sw-mode"><input type="radio" name="colourMode" value="${v}"><span><strong>${esc(l)}</strong><span class="hint">${esc(d)}</span></span></label>`).join('')}
      </fieldset>
      <p class="hint sw-source">${esc(source)}</p>
      <div class="sw-frames"><figure class="sw-frame"><figcaption class="sw-label">Light</figcaption><div class="sw-frame__box" data-box="light"></div></figure>
        <figure class="sw-frame"><figcaption class="sw-label">Dark</figcaption><div class="sw-frame__box" data-box="dark"></div></figure></div>
      <p class="hint">The home page as drafted. The site changes when you publish; the page loads without a flash of the other colours.</p>
      <div class="row sw-row"><button class="btn btn-primary">Save</button></div>
    </form></section>`);
  const f = card.querySelector('form');
  f.colourMode.value = st.colourMode || 'theme';
  f.onsubmit = async e => {
    e.preventDefault();
    try { await ctx.save({ colourMode: f.colourMode.value }); toast('Saved. Publish to put it on the live site.', 'ok'); } catch (err) { fail(err); }
  };
  // previews: the draft home page, scripts off, with the light or dark styles put in
  let css = null;
  const frames = {};
  const fit = () => Object.values(frames).forEach(fr => { const w = fr.parentNode.clientWidth; if (w) fr.style.transform = `scale(${w / 1280})`; });
  const paint = (fr, scheme) => {
    const d = fr.contentDocument;
    if (!d || !d.documentElement || !css) return;
    d.documentElement.setAttribute('data-cms-scheme', scheme);
    const hook = css.hook;
    if (hook && scheme === 'dark') {
      const el = hook.el === 'body' ? d.body : d.documentElement;
      if (el && hook.class) el.classList.add(hook.class);
      if (el && hook.attr) el.setAttribute(hook.attr, 'dark');
    }
    if (!d.querySelector('style[data-sw-preview]')) {
      const s = d.createElement('style'); s.setAttribute('data-sw-preview', ''); s.textContent = css.css; (d.head || d.documentElement).append(s);
    }
  };
  const load = async () => {
    try { css = await api('sitewide/colour-css'); } catch (err) { css = { css: '', hook: null }; }
    for (const scheme of ['light', 'dark']) {
      const box = card.querySelector(`[data-box=${scheme}]`);
      const fr = document.createElement('iframe');
      fr.className = 'sw-frame__page';
      fr.setAttribute('sandbox', 'allow-same-origin');
      fr.setAttribute('tabindex', '-1');
      fr.setAttribute('aria-hidden', 'true');
      fr.title = `Home page, ${scheme}`;
      fr.loading = 'lazy';
      fr.src = '/admin/preview/';
      fr.onload = () => paint(fr, scheme);
      box.append(fr);
      frames[scheme] = fr;
    }
    fit();
  };
  load();
  addEventListener('resize', fit);
  new ResizeObserver(fit).observe(card);
  return card;
}

// ================================================================ Domain: where the static site lives

const DEFAULT_FOLDER = './site';

export async function domainCard({ refresh = () => {} } = {}) {
  const st = await api('sitewide');
  const admin = (st.cmsAddress || location.origin).replace(/\/$/, '') + '/admin';
  const card = h(`<section class="card sw-card sw-domain"><div class="card__head"><div><h2>Custom domain</h2>
      <p class="hint">This domain is for your live website. Your admin stays at <a href="${esc(admin)}">${esc(admin)}</a>.</p></div>
      ${st.customDomain ? `<span class="badge badge-brand row-end">${esc(st.customDomain)}</span>` : ''}</div>
    <form class="card__body">
      <ol class="sw-steps">
        <li class="sw-step"><h3>Where will your live site be hosted?</h3>
          <div class="sw-hosts" role="radiogroup" aria-label="Where will your live site be hosted?">${st.providers.map(p => `<label class="sw-host"><input type="radio" name="hostingProvider" value="${p.id}"><span><strong>${esc(p.name)}</strong><span class="hint">${esc(p.short)}</span></span></label>`).join('')}</div>
          <p class="hint">The live site is plain files, so any of these can serve it. The admin always stays here.</p></li>
        <li class="sw-step"><h3>Your domain</h3>
          <div class="sw-fields sw-fields--2">
            <div class="field"><label for="d-domain">Domain</label><input id="d-domain" type="text" name="customDomain" placeholder="www.example.com" autocomplete="off" spellcheck="false">
              <span class="hint">As visitors type it: with www (www.example.com) or without (example.com).</span></div>
            <div class="field" data-target-field><label for="d-target" data-target-label></label><input id="d-target" type="text" name="cnameTarget" autocomplete="off" spellcheck="false"><span class="hint" data-target-hint></span></div>
          </div>
          <div class="row sw-row"><button class="btn btn-primary">Save</button><span class="hint" data-saved></span></div></li>
        <li class="sw-step"><h3>Add these records at your DNS provider</h3><div data-records></div></li>
        <li class="sw-step"><h3 data-deploy-title>Put the site on your host</h3><div data-deploy></div></li>
        <li class="sw-step"><h3>Check it works</h3>
          <div class="row"><button type="button" class="btn" data-dns>Check DNS</button><span class="hint">Looks up the domain and opens it, as a visitor would.</span></div>
          <div class="sw-dns" data-out aria-live="polite"></div></li>
      </ol>
    </form></section>`);
  wireCopy(card);
  const f = card.querySelector('form');
  f.hostingProvider.value = st.hostingProvider || 'cms';
  f.customDomain.value = st.customDomain || '';
  f.cnameTarget.value = st.cnameTarget || '';
  const prov = () => st.providers.find(p => p.id === f.hostingProvider.value) || st.providers[0];
  const serverHost = (st.cmsAddress ? new URL(st.cmsAddress).hostname : location.hostname);
  // an address only this computer or network can reach: a domain can never point at it
  const privateHost = hst => /^(localhost|127\.|0\.0\.0\.0|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[?::1\]?$)|\.(local|localhost|internal)$/i.test(hst || '');

  const draw = () => {
    const p = prov();
    const domain = (f.customDomain.value || '').trim().toLowerCase().replace(/^https?:\/\//, '').split('/')[0].replace(/\.$/, '');
    const tf = card.querySelector('[data-target-field]');
    tf.hidden = !p.target;
    if (p.target) {
      card.querySelector('[data-target-label]').textContent = p.target.label;
      f.cnameTarget.placeholder = p.id === 'cms' && !privateHost(serverHost) ? serverHost : p.target.placeholder;
      card.querySelector('[data-target-hint]').textContent = p.target.hint;
    }
    const unreachable = p.id === 'cms' && !(f.cnameTarget.value || '').trim() && privateHost(serverHost);
    const target = (f.cnameTarget.value || '').trim() || (p.id === 'cms' && !unreachable ? serverHost : '');
    const fill = v => String(v || '').replace('{target}', target || (p.target ? p.target.placeholder : ''));
    const shown = domain || 'www.example.com';
    const apex = apexOf(shown);
    const isApex = shown === apex;
    const name = isApex ? '@' : shown.slice(0, -apex.length - 1);
    const row = (rec, nm) => {
      if (rec.type === 'shown' || rec.type === 'auto') return `<tr><td colspan="3"><span class="badge badge-warn">${rec.type === 'auto' ? 'Added for you' : `Shown in your ${esc(p.name)} dashboard`}</span> ${esc(rec.note || '')}</td></tr>`;
      const val = unreachable && /\{target\}/.test(rec.value || '') ? '' : fill(rec.value);
      return `<tr><td><strong>${esc(rec.type)}</strong>${rec.optional ? ' <span class="hint">optional</span>' : ''}</td>
        <td><code>${esc(nm)}</code></td>
        <td><div class="sw-value">${val ? `<code>${esc(val)}</code>${copyBtn(val, 'Copy value')}` : unreachable ? '<span class="hint">Your server\'s public address</span>' : '<span class="hint">From your host\'s dashboard</span>'}</div>
          ${rec.check ? `<span class="badge badge-warn sw-check">Check in your ${esc(p.id === 'cms' || p.id === 'other' ? 'host\'s' : p.name)} dashboard</span>` : ''}${rec.note ? `<div class="hint">${esc(rec.note)}</div>` : ''}</td></tr>`;
    };
    const main = isApex ? p.apex : [p.sub];
    const other = isApex ? [p.sub] : p.apex;
    const otherName = isApex ? 'www' : '@';
    const table = (recs, nm) => `<div class="sw-table"><table class="table"><thead><tr><th>Type</th><th>Name</th><th>Value</th></tr></thead><tbody>${recs.map(r => row(r, nm)).join('')}</tbody></table></div>`;
    // a connected host shows only the records it asks for (sections/hosting.js); otherwise the usual guide
    if (!(card.hostingRecords && card.hostingRecords(p, domain))) card.querySelector('[data-records]').innerHTML = `
      ${domain ? '' : '<p class="notice notice-warn">Enter your domain above to see your exact records. These are for www.example.com.</p>'}
      ${unreachable ? `<p class="notice notice-warn">This CMS runs at <code>${esc(serverHost)}</code>, which only this computer or network can reach, so a domain cannot point at it. Run the CMS on a server and enter that server's address under <strong>This server's address</strong>, or choose one of the hosts above: they serve the site for you.</p>` : ''}
      ${table(main, name)}
      <p class="hint sw-sub">Some DNS providers want the full name (<code>${esc(isApex ? apex : shown)}</code>) instead of <code>${esc(name)}</code>. Remove any older A, AAAA or CNAME record for the same name first.</p>
      <details class="sw-more"><summary>So ${esc(isApex ? 'www.' + apex : apex)} works too (recommended)</summary>
        ${table(other, otherName)}<p class="hint">Add the domain both ways at ${esc(p.name === 'This CMS server' ? 'your host' : p.name)}; it sends visitors from one to the other.</p></details>
      <h4 class="sw-h4">At ${esc(p.id === 'cms' ? 'your host' : p.name)}</h4>
      <ol class="sw-list">${p.steps.map(s => `<li>${esc(s)}</li>`).join('')}</ol>
      ${p.docs ? `<p class="hint"><a href="${esc(p.docs)}" target="_blank" rel="noopener">${esc(p.name)} guide to custom domains</a></p>` : ''}
      <p class="hint">New records can take up to an hour to work (sometimes a day).</p>`;
    // step 4: drawn again only when the host changes; sections/hosting.js puts the automatic deploys on top
    const dep = card.querySelector('[data-deploy]');
    if (dep.dataset.host === p.id) return;
    dep.dataset.host = p.id;
    card.querySelector('[data-deploy-title]').textContent = p.id === 'cms' ? 'Publish' : `Put the site on ${p.name}`;
    if (!p.deploy) {
      dep.innerHTML = `<p>Nothing to upload. Publish, and this server shows the site at the domain.</p>
        <p class="hint">Publish writes a <code>CNAME</code> file with the domain into the site. Only GitHub Pages reads it; everywhere else it does nothing.</p>`;
    } else {
      const project = (target.split('.')[0] || 'your-project');
      const cmd = c => c.replace('{project}', project).replace('{bucket}', 'your-bucket').replace('{distribution}', 'YOUR_DISTRIBUTION_ID');
      const cmds = p.deploy.commands.map(c => cmd(c).replace('{folder}', DEFAULT_FOLDER));
      dep.innerHTML = `<p>Publish here first, then copy the published site to ${esc(p.name)}:</p>
        <div class="sw-way"><strong>By hand</strong><p class="hint">Download the published site, unzip it into a folder called <code>site</code>, and upload that folder${cmds.length ? ' with this command, run next to it' : ' with your host\'s own tool'}.</p>
          <a class="btn btn-sm" href="/admin/api/export?what=published" download>Download the published site (.zip)</a>
          ${cmds.map(c => `<div class="sw-cmd"><code>${esc(c)}</code>${copyBtn(c, 'Copy command')}</div>`).join('')}
          <p class="hint">${esc(p.deploy.note)}</p></div>
        <p class="hint">Publish writes a <code>CNAME</code> file with the domain into the site. ${p.id === 'github' ? 'GitHub Pages reads it to know your domain.' : 'Only GitHub Pages reads it; here it does nothing.'}</p>`;
      import('./hosting.js').then(m => m.mountHosting(dep, p)).catch(() => {});
    }
  };
  f.addEventListener('input', draw);
  f.addEventListener('change', e => {
    // the host's address belongs to one host: another host starts empty (the saved one comes back with its host)
    if (e.target.name === 'hostingProvider') f.cnameTarget.value = f.hostingProvider.value === st.hostingProvider ? (st.cnameTarget || '') : '';
    draw();
  });
  draw();
  f.onsubmit = async e => {
    e.preventDefault();
    try {
      const r = await api('sitewide/settings', { method: 'POST', json: { hostingProvider: f.hostingProvider.value, customDomain: f.customDomain.value, cnameTarget: prov().target ? f.cnameTarget.value : '' } });
      Object.assign(st, r);
      f.customDomain.value = r.customDomain; f.cnameTarget.value = r.cnameTarget;
      const badge = card.querySelector('.card__head .badge');
      if (badge) badge.textContent = r.customDomain; else if (r.customDomain) card.querySelector('.card__head').append(h(`<span class="badge badge-brand row-end">${esc(r.customDomain)}</span>`));
      draw();
      card.querySelector('[data-saved]').textContent = 'Saved.';
      toast('Saved', 'ok'); refresh();
    } catch (err) { fail(err); }
  };
  card.querySelector('[data-dns]').onclick = async () => {
    const out = card.querySelector('[data-out]');
    out.innerHTML = '<p class="hint">Checking…</p>';
    try {
      const r = await api('sitewide/dns');
      out.innerHTML = `<div class="notice ${r.ok ? 'sw-ok' : 'notice-warn'}"><strong>${r.ok ? 'It works.' : 'Not yet.'}</strong> ${esc(r.message)}</div>`;
    } catch (err) { out.innerHTML = `<div class="error">${esc(err.message)}</div>`; }
  };
  return card;
}

const TWO_PART = new Set(['co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'me.uk', 'com.au', 'net.au', 'org.au', 'co.nz', 'co.in', 'net.in', 'org.in', 'co.jp', 'com.br', 'com.mx', 'co.za', 'com.sg', 'com.tr', 'co.kr', 'com.cn', 'com.hk', 'co.il', 'com.ar']);
function apexOf(d) {
  const parts = d.split('.');
  const n = TWO_PART.has(parts.slice(-2).join('.')) ? 3 : 2;
  return parts.slice(-n).join('.');
}
