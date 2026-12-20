// Search & AI: site checks, structured data, how AI assistants read the site (llms.txt, crawlers, answers),
// IndexNow, and speed (build optimisations and PageSpeed Insights).
import { api, esc, h, toast, fail, modal, confirmBox, copyText, ago, when, pageAddress } from '../common.js';
import { pickMedia } from '../media.js';
import { pagesTab, siteCard, openPageForm } from '../seo-optimize.js';

const TABS = [['sitewide', 'Site-wide'], ['pages', 'Pages'], ['checks', 'Checks'], ['ai', 'AI answers'], ['speed', 'Speed'], ['indexnow', 'IndexNow']];
const SEV = { error: 'Problem', warn: 'Warning', info: 'Tip' };

async function view(main, ctx) {
  const { header, editorUrl, can } = ctx;
  header(main, 'Search & AI', 'How Google, Bing and AI assistants like ChatGPT, Perplexity and Claude find, read and quote the site.');
  let seo = await api('seo').catch(fail);
  if (!seo) return;
  const tabs = h(`<div class="tabs" role="tablist">${TABS.map(([id, l]) => `<button class="tab" role="tab" data-tab="${id}">${l}</button>`).join('')}</div>`);
  const body = h('<div></div>');
  main.append(tabs, body);
  const show = tab => {
    tabs.querySelectorAll('.tab').forEach(t => t.classList.toggle('on', t.dataset.tab === tab));
    body.innerHTML = '';
    history.replaceState(null, '', '/admin/seo' + (tab === 'sitewide' ? '' : '/' + tab));
    Promise.resolve(({ sitewide, pages, checks, ai, speed, indexnow })[tab]()).catch(fail);
  };
  tabs.onclick = e => { const t = e.target.closest('[data-tab]'); if (t) show(t.dataset.tab); };
  const save = async patch => { seo = await api('seo/settings', { method: 'POST', json: patch }); toast('Saved. It reaches the site when you next publish.', 'ok'); return seo; };
  const edit = path => (editorUrl ? editorUrl(path) : `/admin/edit/${path.split('/').map(encodeURIComponent).join('/')}`);

  // ---- site-wide: defaults for pages without their own, who runs the site, search, verification, AI, code
  async function sitewide() {
    const site = seo.site || {};
    const hints = await api('seo/sitewide').catch(() => ({ search: null, faqPages: [], questionPages: [] }));
    const saveSite = async (patch, done) => { try { await save({ site: patch }); if (done) done(); } catch (err) { fail(err); } };

    // one click for the site-wide texts
    const opt = siteCard(seo, async () => { seo = await api('seo').catch(() => seo); show('sitewide'); });
    opt.querySelector('[data-pages]').onclick = e => { e.preventDefault(); show('pages'); };
    body.append(opt);

    // defaults
    const ROBOTS = [['', 'Nothing extra (search engines list and follow every page)'], ['large', 'Allow large previews: big pictures and full snippets'],
      ['noarchive', 'No cached copies'], ['nosnippet', 'No text snippets in results']];
    const defs = h(`<section class="card"><div class="card__head"><div><h2>Defaults for every page</h2><p class="hint">Used only where a page has none of its own. A page's own description, picture and robots tag always win.</p></div></div><form class="card__body">
      <div class="field"><label for="w-desc">Description <span class="count" data-count></span></label><textarea class="input" id="w-desc" name="description" rows="2" maxlength="300" placeholder="What the site offers, in one or two sentences."></textarea>
        <span class="hint">Shown under the title in search results. 120–160 characters reads best. A page's own fields (Pages) come before this.</span></div>
      <div class="field"><label for="w-img">Picture for shared links</label>
        <div class="row"><input class="input grow" id="w-img" name="image" placeholder="/images/share.png or https://…"><button type="button" class="btn" data-pick>Choose from Media</button></div>
        <span class="hint">Shown when a page is shared on LinkedIn, X, WhatsApp, Slack… 1200 × 630 pixels works everywhere.</span>
        <img class="seo-share-thumb" data-thumb alt="" hidden></div>
      ${seo.siteUrl ? '' : '<p class="notice notice-warn">Set the site address in Settings: shared links need the picture\'s full address.</p>'}
      <div class="field"><label for="w-robots">Robots tag</label><select class="input" id="w-robots" name="robots">${ROBOTS.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join('')}</select>
        <span class="hint">Test environments always carry noindex. To keep the whole site out of search results, use Settings › General.</span></div>
      <button class="btn btn-primary">Save</button></form></section>`);
    const df = defs.querySelector('form');
    df.description.value = site.description || ''; df.image.value = site.image || ''; df.robots.value = site.robots || '';
    const count = () => { const n = df.description.value.length; const c = defs.querySelector('[data-count]'); c.textContent = n ? `${n} characters` : ''; c.classList.toggle('over', n > 160); };
    const thumb = () => { const i = defs.querySelector('[data-thumb]'); const v = df.image.value.trim(); i.hidden = !v; if (v) i.src = v.startsWith('/') ? '/admin/preview' + v : v; };
    df.description.oninput = count; df.image.oninput = thumb; count(); thumb();
    defs.querySelector('[data-pick]').onclick = async () => { const m = await pickMedia({ kind: 'image', title: 'Picture for shared links' }); if (m && m.url) { df.image.value = m.url; thumb(); } };
    df.onsubmit = e => { e.preventDefault(); saveSite({ description: df.description.value, image: df.image.value, robots: df.robots.value }); };
    body.append(defs);

    // who runs the site
    const o = seo.org, addr = o.address || {};
    const org = h(`<section class="card"><div class="card__head"><div><h2>Who runs the site</h2><p class="hint">Tells search engines and assistants who is behind the site: schema.org Organization (or LocalBusiness) data on the home page.</p></div></div><form class="card__body">
      <div class="seo-fields">
        <div class="field"><label for="o-name">Name</label><input class="input" id="o-name" name="name" placeholder="${esc(seo.siteName)}"></div>
        <div class="field"><label for="o-type">Kind</label><select class="input" id="o-type" name="type">${[['Organization', 'Organisation'], ['LocalBusiness', 'Local business (a shop, studio, practice…)'], ['Corporation', 'Company'], ['NGO', 'Non-profit'], ['EducationalOrganization', 'School or college'], ['Person', 'A person']].map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select></div>
        <div class="field"><label for="o-url">Website</label><input class="input" id="o-url" name="url" placeholder="${esc(seo.siteUrl || 'https://www.example.com')}"></div>
        <div class="field"><label for="o-logo">Logo address</label><input class="input" id="o-logo" name="logo" placeholder="${esc(seo.siteLogo || '/logo.svg')}">
          <span class="hint">${seo.siteLogo ? 'Empty: your site logo (Settings › Branding) is used.' : 'Or upload a site logo in Settings › Branding, and leave this empty.'}</span></div>
        <div class="field"><label for="o-email">Contact email</label><input class="input" id="o-email" name="email" type="email"></div>
        <div class="field"><label for="o-tel">Phone</label><input class="input" id="o-tel" name="telephone" type="tel" placeholder="+44 20 7946 0000"></div>
        <div class="field seo-fields__wide"><label for="o-desc">What it does, in one or two sentences</label><textarea class="input" id="o-desc" name="description" rows="2" maxlength="500"></textarea></div>
      </div>
      <fieldset class="seo-address" data-address><legend>Address <span class="hint">(a local business needs it for Google)</span></legend><div class="seo-fields">
        <div class="field seo-fields__wide"><label for="a-street">Street</label><input class="input" id="a-street" name="street"></div>
        <div class="field"><label for="a-loc">Town or city</label><input class="input" id="a-loc" name="locality"></div>
        <div class="field"><label for="a-reg">Region or state</label><input class="input" id="a-reg" name="region"></div>
        <div class="field"><label for="a-pc">Postcode</label><input class="input" id="a-pc" name="postalCode"></div>
        <div class="field"><label for="a-c">Country</label><input class="input" id="a-c" name="country" placeholder="GB"></div></div></fieldset>
      <div class="field"><label for="o-same">More profiles, one per line</label><textarea class="input" id="o-same" name="sameAs" rows="2" placeholder="https://www.crunchbase.com/organization/…"></textarea>
        <span class="hint">${seo.social.length ? `Your ${seo.social.length} social media profile${seo.social.length === 1 ? '' : 's'} from <a href="/admin/settings">Settings › Social media</a> are added already. ` : 'Your profiles in <a href="/admin/settings">Settings › Social media</a> are added too. '}Add others here: Crunchbase, Wikipedia, a directory listing.</span></div>
      <div class="field"><label class="check"><input type="checkbox" name="structuredData"> Add structured data to every page</label>
        <span class="hint">Organization and WebSite on the home page, WebPage and BreadcrumbList on the others. Skipped where the page already has its own.</span></div>
      <div class="field"><label class="check"><input type="checkbox" name="breadcrumbs"> Breadcrumbs</label></div>
      ${seo.siteUrl ? '' : '<p class="notice notice-warn">Set the site address in Settings: structured data needs full addresses.</p>'}
      <button class="btn btn-primary">Save</button></form></section>`);
    const of = org.querySelector('form');
    for (const k of ['name', 'type', 'url', 'logo', 'email', 'telephone', 'description']) of[k].value = o[k] || (k === 'type' ? 'Organization' : '');
    for (const k of ['street', 'locality', 'region', 'postalCode', 'country']) of[k].value = addr[k] || '';
    of.sameAs.value = (o.sameAs || []).join('\n');
    of.structuredData.checked = seo.structuredData; of.breadcrumbs.checked = seo.breadcrumbs;
    const showAddr = () => { org.querySelector('[data-address]').hidden = of.type.value !== 'LocalBusiness' && !Object.values(addr).some(Boolean); };
    of.type.onchange = showAddr; showAddr();
    of.onsubmit = async e => {
      e.preventDefault();
      try {
        await save({ org: { name: of.name.value, type: of.type.value, url: of.url.value, logo: of.logo.value, email: of.email.value, telephone: of.telephone.value, description: of.description.value,
          address: Object.fromEntries(['street', 'locality', 'region', 'postalCode', 'country'].map(k => [k, of[k].value])),
          sameAs: of.sameAs.value.split('\n').map(s => s.trim()).filter(Boolean) }, structuredData: of.structuredData.checked, breadcrumbs: of.breadcrumbs.checked });
      } catch (err) { fail(err); }
    };
    body.append(org);

    // site search
    const found = hints.search;
    const search = h(`<section class="card"><div class="card__head"><div><h2>Site search</h2><p class="hint">When the site has a search page, the home page's WebSite data says how to search it. Assistants and search engines can then send people straight to your results.</p></div></div><form class="card__body">
      ${found ? `<p class="notice">A search form is on <strong>${esc(pageAddress(found.page))}</strong>. Its address is <code>${esc(found.url)}</code>. <button type="button" class="btn btn-xs" data-use>Use it</button></p>` : '<p class="hint">No search form was found on the site. Leave this empty unless the site has a search page.</p>'}
      <div class="field"><label for="o-search">Search address</label><input class="input" id="o-search" name="searchUrl" placeholder="/search?q={search_term_string}">
        <span class="hint"><code>{search_term_string}</code> marks where the words go.</span></div>
      <button class="btn btn-primary">Save</button></form></section>`);
    const sf = search.querySelector('form');
    sf.searchUrl.value = seo.searchUrl || '';
    const use = search.querySelector('[data-use]');
    if (use) use.onclick = () => { sf.searchUrl.value = found.url; };
    sf.onsubmit = async e => { e.preventDefault(); try { await save({ searchUrl: sf.searchUrl.value }); } catch (err) { fail(err); } };
    body.append(search);

    // verification
    const ver = h(`<section class="card"><div class="card__head"><div><h2>Prove the site is yours</h2><p class="hint">Search Console and Bing Webmaster Tools show how the site does in search once they know it is yours.</p></div></div><form class="card__body">
      <div class="seo-fields">
        <div class="field"><label for="v-g">Google Search Console code</label><input class="input mono" id="v-g" name="google" spellcheck="false" placeholder="Paste the code or the whole meta tag">
          <span class="hint">In <a href="https://search.google.com/search-console" target="_blank" rel="noopener">Search Console</a>, add a URL-prefix property and choose the HTML tag method.</span></div>
        <div class="field"><label for="v-b">Bing Webmaster Tools code</label><input class="input mono" id="v-b" name="bing" spellcheck="false" placeholder="Paste the code or the whole meta tag">
          <span class="hint">In <a href="https://www.bing.com/webmasters" target="_blank" rel="noopener">Bing Webmaster Tools</a>, add the site and choose HTML Meta Tag. Bing also feeds ChatGPT search and Copilot.</span></div>
      </div>
      <p class="hint">Added to every page of the live site when you publish. Then press Verify in the tool.</p>
      <button class="btn btn-primary">Save</button></form></section>`);
    const vf = ver.querySelector('form');
    vf.google.value = site.google || ''; vf.bing.value = site.bing || '';
    vf.onsubmit = e => { e.preventDefault(); saveSite({ google: vf.google.value, bing: vf.bing.value }, () => { vf.google.value = seo.site.google; vf.bing.value = seo.site.bing; }); };
    body.append(ver);

    // AI assistants
    const faq = hints.faqPages || [], qs = hints.questionPages || [];
    const aeo = h(`<section class="card"><div class="card__head"><div><h2>For AI assistants</h2><p class="hint">How ChatGPT, Perplexity, Claude and Google's AI answers describe the site.</p></div></div><form class="card__body">
      <div class="field"><label for="w-about">About this site</label><textarea class="input" id="w-about" name="about" rows="3" maxlength="1000" placeholder="Who you are, what you offer, who it is for, and where you work."></textarea>
        <span class="hint">The first thing in <code>llms.txt</code>, the map of the site assistants read. Plain facts, three or four sentences.</span></div>
      <button class="btn btn-primary">Save</button>
      <h3 class="seo-h3">Questions and answers</h3>
      <p class="hint">Assistants quote pages that ask a question in a heading and answer it right under it.</p>
      <ul class="seo-guide">
        <li><strong>FAQ data.</strong> ${faq.length ? `${faq.length} page${faq.length === 1 ? ' has' : 's have'} FAQ data already (${faq.slice(0, 4).map(p => esc(pageAddress(p))).join(', ')}).` : 'No page has FAQ data yet.'} An FAQ block from <strong>+ Add</strong> in the editor adds it on its own, built from exactly what the page shows.</li>
        ${qs.length ? `<li><strong>Pages that could use an FAQ block:</strong> ${qs.map(p => `${esc(pageAddress(p.path))} (${p.questions} questions in headings)`).join(', ')}.</li>` : ''}
        <li><strong>How-to steps.</strong> Write steps as a numbered list under a heading like "How to…". Google no longer shows HowTo results, so no HowTo data is added, but assistants read the list as it is.</li>
        <li>Google shows FAQ results only for some well-known health and government sites. FAQ data still helps assistants find the answers.</li>
      </ul></form></section>`);
    const af = aeo.querySelector('form');
    af.about.value = site.about || '';
    af.onsubmit = e => { e.preventDefault(); saveSite({ about: af.about.value }); };
    body.append(aeo);

    // code on every page: admins only
    if (seo.canCode) {
      const code = h(`<section class="card card--danger"><div class="card__head"><div><h2>Code on every page</h2><p class="hint">Only admins see and change this.</p></div></div><form class="card__body">
        <p class="notice notice-warn">Added exactly as written to every page of the live site, for every visitor. Code here can break pages or collect visitors' data: add only code you trust. For analytics that should wait for cookie consent, use Analytics instead.</p>
        <div class="field"><label for="c-head">At the end of &lt;head&gt;</label><textarea class="input mono" id="c-head" name="headCode" rows="5" spellcheck="false" placeholder="<meta …>, <link …> or <script …>"></textarea></div>
        <div class="field"><label for="c-body">At the end of &lt;body&gt;</label><textarea class="input mono" id="c-body" name="bodyCode" rows="5" spellcheck="false" placeholder="<script …></script>"></textarea></div>
        <p class="hint">Live site only: not in the draft preview or test environments. It reaches the live site when you next publish.</p>
        <button class="btn btn-primary">Save code</button></form></section>`);
      const cf = code.querySelector('form');
      cf.headCode.value = site.headCode || ''; cf.bodyCode.value = site.bodyCode || '';
      cf.onsubmit = e => { e.preventDefault(); saveSite({ headCode: cf.headCode.value, bodyCode: cf.bodyCode.value }); };
      body.append(code);
    }
  }

  // ---- checks across the site: every problem has a button that puts it right, or says who can
  async function checks() {
    body.append(h('<p class="hint seo-loading">Reading every page…</p>'));
    const r = await api('seo/checks');
    body.innerHTML = '';
    const kb = n => `${Math.round(n / 1024)} KB`;
    const stats = h('<div class="stats"></div>');
    const drawStats = () => {
      const n = s => r.pages.reduce((t, p) => t + p.issues.filter(i => i.severity === s).length, 0);
      const avg = r.pages.length ? Math.round(r.pages.reduce((s, p) => s + p.answer.score, 0) / r.pages.length) : 0;
      stats.innerHTML = `<div class="card stat"><div class="stat__num">${r.pages.length}</div><div class="stat__label">Pages checked</div></div>
      <div class="card stat"><div class="stat__num seo-num--bad">${n('error')}</div><div class="stat__label">Problems</div></div>
      <div class="card stat"><div class="stat__num seo-num--warn">${n('warn')}</div><div class="stat__label">Warnings</div></div>
      <div class="card stat"><div class="stat__num">${avg}</div><div class="stat__label">Average answer readiness</div></div>`;
    };
    drawStats();
    body.append(stats);
    const pictures = () => [...new Map(r.pages.flatMap(p => p.issues.filter(i => (i.act || {}).kind === 'picture' && i.severity !== 'info').map(i => [i.target, i]))).keys()];
    const words = () => r.pages.some(p => p.issues.some(i => (i.act || {}).kind === 'ai'));
    const total = r.auto + pictures().length;
    const filter = h(`<div class="row seo-filter">${total ? `<button class="btn btn-primary" data-all>Fix ${total} automatically</button>` : ''}<label class="check"><input type="checkbox" data-tips> Show tips</label>
      <input class="input grow" type="search" placeholder="Filter pages" aria-label="Filter pages"><button class="btn btn-sm" data-again>Check again</button></div>`);
    body.append(filter);
    const jobBox = h('<div class="opt-job" hidden></div>');
    body.append(jobBox);
    const list = h('<div></div>');
    body.append(list);

    const progress = (title, pct, text) => { jobBox.hidden = false; jobBox.innerHTML = `<div class="pcl"><div class="pcl__top"><strong>${esc(title)}</strong><span class="pcl__pct">${pct}%</span></div><div class="pcl__bar"><span style="width:${pct}%"></span></div><p class="hint pcl__now">${esc(text)}</p></div>`; };
    const put = page => { const at = r.pages.findIndex(p => p.path === page.path); if (at >= 0) { r.pages[at] = page; draw(); drawStats(); } };
    const post = async (p, i, extra) => {
      const res = await api('seo/checks/fix', { method: 'POST', json: { path: p.path, id: i.id, ...extra } });
      return res;
    };
    const done = (p, i, res) => {
      toast(`Fixed. ${res.did}${res.cost ? ` · about $${res.cost.toFixed(4)}` : ''}. Publish to put it on the site.`, 'ok');
      if (res.page) put(res.page); else { p.issues = p.issues.filter(x => x !== i); draw(); drawStats(); }
    };
    const lighter = async target => {
      const { lighten } = await import('../media/convert.js');
      const x = await lighten(target);
      r.pages.forEach(p => { p.issues = p.issues.filter(i => i.target !== target || i.code !== 'img-heavy'); });
      return x;
    };

    // a broken link: where should it go?
    const askLink = async (p, i) => {
      const d = await api('seo/checks/link?target=' + encodeURIComponent(i.target)).catch(fail);
      if (!d) return;
      const guess = d.best[0] && d.best[0].score >= 0.6 ? d.best[0].url : '';
      const f = h(`<div><p>The link goes to <span class="mono">/${esc(i.target)}</span>, which is not on the site.</p>
        <div class="field"><label for="lk-to">Send it to</label><input class="input mono" id="lk-to" list="lk-pages" value="${esc(guess)}" placeholder="/pricing/ or https://…"><datalist id="lk-pages">${d.best.map(b => `<option value="${esc(b.url)}">`).join('')}</datalist>
          ${guess ? '<span class="hint">The page with the closest address.</span>' : ''}</div>
        ${d.pages > 1 ? `<label class="check"><input type="checkbox" data-every checked> On all ${d.pages} pages that have this link</label>` : ''}</div>`);
      const go = to => async () => { done(p, i, await post(p, i, { to, everywhere: !!(f.querySelector('[data-every]') || {}).checked })); if (d.pages > 1) show('checks'); };
      modal({ title: 'Fix a broken link', body: f, actions: [{ label: 'Take the link out', onClick: go('') },
        { label: 'Change the link', kind: 'primary', onClick: () => { const to = f.querySelector('#lk-to').value.trim(); if (!to) throw new Error('Choose where the link goes.'); return go(to)(); } }] });
    };
    // nothing links to the page: give it a link, or keep it out of search
    const askOrphan = (p, i) => {
      const f = h(`<div><p>Nothing on the site leads to <span class="mono">${esc(p.url)}</span>. If people should find it, add a link. If it is only for people who get its address, hide it from search.</p>
        <div class="field"><label for="or-l">Words of the link in the footer</label><input class="input" id="or-l" maxlength="60" value="${esc((p.title || '').split(' | ')[0])}"></div></div>`);
      modal({ title: 'No page links here', body: f, actions: [{ label: 'Hide it from search', onClick: async () => done(p, i, await post(p, i, { how: 'hide' })) },
        { label: 'Link to it in the footer', kind: 'primary', onClick: async () => done(p, i, await post(p, i, { how: 'footer', label: f.querySelector('input').value })) }] });
    };

    const fixOne = async (p, i, b) => {
      const kind = i.act.kind;
      if (kind === 'link') return askLink(p, i);
      if (kind === 'orphan') return askOrphan(p, i);
      if (kind === 'fields') return openPageForm({ path: p.path, title: p.title, description: '', record: (await api('seo/page?path=' + encodeURIComponent(p.path))).record }, seo.ai, () => show('checks'));
      const label = b.textContent;
      b.disabled = true; b.textContent = kind === 'ai' ? 'Claude is writing…' : 'Working…';
      try {
        if (kind === 'picture') {
          const x = await lighter(i.target);
          toast(`Made lighter: ${kb(x.before)} to ${kb(x.after)}. Publish to put it on the site.`, 'ok'); draw(); drawStats();
        } else done(p, i, await post(p, i, {}));
      } catch (err) {
        fail(err); b.disabled = false; b.textContent = label;
        if (kind === 'ai' && /^(title|desc)-/.test(i.code)) { i.act = { kind: 'fields', label: 'Write it' }; draw(); }
      }
    };

    const draw = () => {
      const q = filter.querySelector('[type=search]').value.toLowerCase(), tips = filter.querySelector('[data-tips]').checked;
      list.innerHTML = '';
      const order = p => p.issues.some(i => i.severity === 'error') ? 0 : p.issues.some(i => i.severity === 'warn') ? 1 : 2;
      for (const p of r.pages.filter(p => !q || `${p.path} ${p.title}`.toLowerCase().includes(q)).map((p, n) => [p, n]).sort((a, b) => order(a[0]) - order(b[0]) || a[1] - b[1]).map(x => x[0])) {
        const issues = p.issues.filter(i => tips || i.severity !== 'info');
        const card = h(`<section class="card seo-page"><div class="card__head"><div class="seo-page__head"><h2>${esc(p.title || pageAddress(p.path))}</h2><span class="hint">${esc(p.url)}${p.made ? ' · made from content' : ''}${p.noindex ? ' · not in search' : ''}</span></div>
          <span class="seo-pill seo-score--${p.answer.score >= 70 ? 'ok' : p.answer.score >= 40 ? 'warn' : 'bad'} row-end" title="Answer readiness">${p.answer.score}</span>
          ${p.made ? '' : `<a class="btn btn-sm" href="${esc(edit(p.path))}">Open in editor</a>`}</div>
          <div class="card__body">${issues.length ? `<ul class="seo-issues">${issues.map(i => `<li class="seo-issue seo-issue--${i.severity}"><span class="seo-issue__dot" aria-hidden="true"></span><span class="grow"><span class="seo-issue__sev">${SEV[i.severity]}</span> ${esc(i.message)}${i.fix && !i.act ? ` <span class="hint">${esc(i.fix)}</span>` : ''}</span>
            <span class="seo-issue__do">${i.act ? `<button class="btn btn-sm" data-fix="${i.id}">${esc(i.act.label)}</button>` : p.made ? '' : `<a class="btn btn-sm" href="${esc(edit(p.path))}">Fix in the editor</a>`}${i.severity === 'info' ? '' : `<button class="btn btn-sm btn-ghost" data-keep="${i.id}" title="Do not show this again">Ignore</button>`}</span></li>`).join('')}</ul>` : '<p class="hint">Nothing to fix.</p>'}
          ${p.answer.suggestions.length ? `<details class="seo-more"><summary>${p.answer.suggestions.length} way${p.answer.suggestions.length === 1 ? '' : 's'} to be quoted more by AI assistants</summary>${p.answer.suggestions.map(s => `<div class="seo-tip"><strong>${esc(s.title)}</strong><span class="hint">${esc(s.text)}</span></div>`).join('')}</details>` : ''}</div></section>`);
        card.onclick = async e => {
          const f = e.target.closest('[data-fix]'), k = e.target.closest('[data-keep]');
          const i = p.issues.find(x => x.id === ((f || k || {}).dataset || {})[f ? 'fix' : 'keep']);
          if (!i) return;
          if (f) return fixOne(p, i, f).catch(fail);
          try { await api('seo/checks/fix', { method: 'POST', json: { path: p.path, id: i.id, do: 'ignore' } }); } catch (err) { return fail(err); }
          r.ignored.push({ path: p.path, url: p.url, id: i.id, message: i.message });
          p.issues = p.issues.filter(x => x !== i); draw(); drawStats();
        };
        list.append(card);
      }
      if (r.ignored.length) {
        const d = h(`<details class="opt-past"><summary>${r.ignored.length} ignored</summary>${r.ignored.map(x => `<div class="opt-past__row"><span class="grow"><span class="mono">${esc(x.url)}</span> ${esc(x.message)}</span><button class="btn btn-xs" data-un="${x.id}" data-path="${esc(x.path)}">Show again</button></div>`).join('')}</details>`);
        d.onclick = async e => { const b = e.target.closest('[data-un]'); if (!b) return; try { await api('seo/checks/fix', { method: 'POST', json: { path: b.dataset.path, id: b.dataset.un, do: 'unignore' } }); show('checks'); } catch (err) { fail(err); } };
        list.append(d);
      }
    };
    filter.oninput = draw;
    filter.querySelector('[data-again]').onclick = () => show('checks');
    const all = filter.querySelector('[data-all]');
    if (all) all.onclick = async () => {
      if (!await confirmBox(`Fix ${total} problem${total === 1 ? '' : 's'}?`, `${words() ? 'Claude writes the missing titles and descriptions, one small request for each page, billed to your Claude API key. ' : ''}${pictures().length ? `${pictures().length} heavy picture${pictures().length === 1 ? ' is' : 's are'} made lighter. ` : ''}Every page keeps its version from before. Nothing goes live until you publish. Problems with a question to answer stay in the list.`, { ok: 'Fix them' })) return;
      all.disabled = true;
      const failed = [];
      let fixed = 0;
      const pics = pictures();
      for (const [n, t] of pics.entries()) {
        progress('Making pictures lighter', Math.round(100 * n / pics.length), t.split('/').pop());
        try { await lighter(t); fixed++; } catch (err) { failed.push(`/${t}: ${err.message}`); }
      }
      try {
        const s = r.auto ? await api('seo/checks/fix-all', { method: 'POST', json: {} }) : { job: null };
        while (s.job) {
          const j = await api('jobs?id=' + encodeURIComponent(s.job)).catch(() => null);
          if (!j || j.state === 'gone') break;
          progress('Fixing the problems', j.total ? Math.round(100 * j.done / j.total) : 0, j.message || '');
          if (j.state !== 'running') {
            if (j.state === 'failed') failed.push(j.error);
            const x = j.result || {};
            fixed += x.fixed || 0; failed.push(...(x.failed || []));
            break;
          }
          await new Promise(x => setTimeout(x, 1000));
        }
      } catch (err) { failed.push(err.message); }
      toast(`${fixed} fixed${failed.length ? `, ${failed.length} not` : ''}. Publish to put it on the site.`, failed.length ? '' : 'ok');
      if (failed.length) modal({ title: 'Not fixed', body: `<ul>${failed.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` });
      show('checks');
    };
    draw();
  }

  // ---- every page: search, answers and AI, written by Claude or by hand
  async function pages() {
    await pagesTab(body);
  }

  // ---- how AI assistants read the site
  async function ai() {
    const [cr, pv] = await Promise.all([api('seo/crawlers'), api('seo/preview')]);
    const groups = [...new Set(cr.bots.map(b => b.group))];
    body.append(h(`<section class="card"><div class="card__head"><h2>Who can read the live site</h2><a class="btn btn-sm row-end" href="/admin/settings">Change in Settings</a></div>
      <div class="card__body seo-bots">${groups.map(g => `<div class="seo-bots__group"><h3>${esc(g)}</h3>${cr.bots.filter(b => b.group === g).map(b =>
        `<div class="seo-bot"><span class="badge ${b.allowed ? 'badge-ok' : 'badge-danger'}">${b.allowed ? 'Allowed' : 'Blocked'}</span><code>${esc(b.bot)}</code><span class="hint">${esc(b.why)}</span></div>`).join('')}</div>`).join('')}
      <p class="hint">Answer engines fetch a page when someone asks, and link to it. Training crawlers copy pages to train models; blocking them does not take the site out of AI answers.</p></div></section>`));
    const l = seo.llms;
    const card = h(`<section class="card"><div class="card__head"><h2>llms.txt</h2><span class="hint row-end">A plain map of the site for AI assistants, at /llms.txt</span></div><form class="card__body">
      <div class="field"><label class="check"><input type="checkbox" name="enabled"> Write llms.txt when publishing</label></div>
      <div class="field"><label class="check"><input type="checkbox" name="full"> Also write llms-full.txt (every page's words in one file)</label></div>
      <div class="field"><label class="check"><input type="checkbox" name="markdown"> Write a Markdown copy of every page for AI agents</label>
        <span class="hint">/pricing/index.md next to /pricing/: the page's main content as Markdown, linked from the page and from llms.txt. Browsers still get the page. Search engines are asked not to list the copies.</span></div>
      <div class="field"><label for="l-intro">Introduction (optional)</label><textarea class="input" id="l-intro" name="intro" rows="3" placeholder="What the site is for, who it is for, what to read first."></textarea></div>
      <div class="row"><button class="btn btn-primary">Save</button><button type="button" class="btn" data-full>See llms-full.txt</button></div>
      <h3 class="seo-h3">What it says now</h3><pre class="pre seo-pre" data-llms></pre></form></section>`);
    const f = card.querySelector('form');
    f.enabled.checked = l.enabled; f.full.checked = l.full; f.markdown.checked = l.markdown !== false; f.intro.value = l.intro || '';
    card.querySelector('[data-llms]').textContent = pv.llms;
    f.onsubmit = async e => { e.preventDefault(); try { await save({ llms: { ...l, enabled: f.enabled.checked, full: f.full.checked, markdown: f.markdown.checked, intro: f.intro.value } }); show('ai'); } catch (err) { fail(err); } };
    card.querySelector('[data-full]').onclick = () => modal({ title: 'llms-full.txt', size: 'wide', body: `<pre class="pre seo-pre">${esc(pv.llmsFull || 'Turned off.')}</pre>` });
    body.append(card);
    // answer tester: only when the AI assistant is set up
    const pages = await api('pages');
    const tester = h(`<section class="card"><div class="card__head"><h2>Ask like a customer would</h2></div><form class="card__body">
      <p class="hint">See how an AI assistant answers a question from one page's words alone: is the answer on the page, and would it quote you?</p>
      <div class="row"><select class="input" name="page" aria-label="Page">${pages.map(p => `<option value="${esc(p.path)}">${esc(pageAddress(p.path))}${p.title ? ' · ' + esc(p.title) : ''}</option>`).join('')}</select>
        <input class="input grow" name="q" placeholder="How long does it take to set up?" aria-label="Question"><button class="btn btn-primary">Ask</button></div>
      <div class="seo-answer" data-out></div></form></section>`);
    if (!seo.ai) tester.querySelector('.card__body').innerHTML = '<p class="hint">Needs Claude: add the Claude API key in <a href="/admin/settings/advanced">Settings › Advanced › Keys and connections</a>.</p>';
    else tester.querySelector('form').onsubmit = async e => {
      e.preventDefault();
      const tf = e.target, out = tester.querySelector('[data-out]');
      if (!tf.q.value.trim()) return;
      out.innerHTML = '<p class="hint">Asking…</p>';
      try {
        const page = await api('seo/text?path=' + encodeURIComponent(tf.page.value));
        const r = await api('ai/complete', { method: 'POST', json: { mode: 'text', task: 'seo', page: tf.page.value, text: page.text,
          instruction: `You are an AI answer engine. Answer the user's question using only the page below. Then, on a new line starting with "Quoted:", give the exact sentence from the page you relied on most, or "Quoted: nothing" if the page does not answer it. Then one line starting with "Missing:" naming what the page should add to answer it fully.\n\nQuestion: ${tf.q.value}\n\nPage: ${page.title}` } });
        const text = r.result || r.text || r.output || '';
        out.innerHTML = `<div class="seo-tip">${esc(text).replace(/\n/g, '<br>')}</div>`;
      } catch (err) { out.innerHTML = `<p class="error">${esc(err.status === 404 ? 'The AI assistant is not available.' : err.message)}</p>`; }
    };
    body.append(tester);
  }

  // ---- speed
  async function speed() {
    const p = await api('perf');
    const s = p.settings;
    const ok = can('settings.manage');
    const OPTS = [['minifyHtml', 'Minify HTML', 'Collapses spaces and drops comments. Text, <pre> and form fields are left as they are.'],
      ['minifyCss', 'Minify CSS', 'Each file is checked after minifying and left alone if anything looks different.'],
      ['minifyJs', 'Minify JavaScript', 'Comments, spaces and line breaks out. Every file is checked after; one that could run differently is left as it was.'],
      ['fontDisplay', 'Show text while fonts load', 'Adds font-display: swap where a font has none.'],
      ['images', 'Size and lazy-load pictures', 'Adds width and height from the files (no layout shift), loads pictures below the fold later, and fetches the main picture first.'],
      ['preload', 'Preload the main picture and fonts', 'The first large picture (or the video poster) and the fonts the text uses start downloading at once.'],
      ['deferScripts', 'Defer blocking scripts', 'Scripts in the head wait for the page, unless an inline script after them needs them.'],
      ['criticalCss', 'Draw the first screen at once (critical CSS)', 'Each page carries the styles its first screen needs, and the full stylesheets load without holding the page back. A page where that would not help keeps its stylesheets as they are.'],
      ['selfHostFonts', 'Host Google Fonts with the site', 'The font files are copied into the site when you publish, so pages wait for no other server and visitors are not sent to Google.'],
      ['lazyEmbeds', 'Load videos and maps when they come into view', 'Embedded videos, maps and background videos below the first section load as the visitor scrolls to them.'],
      ['skeletons', 'Show a placeholder while they load', 'A soft placeholder of the exact size (still for people who reduce motion), so nothing moves when the content arrives.'],
      ['delayThirdParty', 'Start chat widgets and trackers on the first interaction', 'Scripts from known chat and tracking services wait until the visitor scrolls, taps or types (or a few seconds after the page has loaded). Scripts that wait for cookie consent still wait for it.'],
      ['pageSizeBadge', 'Show the page size badge on the live site', 'A small badge in a corner with the bytes the page transferred, counted live. Add ?pagesize to an address to see it for one visit.'],
      ['cacheAssets', 'Let browsers keep files between visits', 'Pages link stylesheets, scripts, fonts and pictures with a version (?v=…) that changes when the file does, and Cloudflare Pages is told to keep them. Repeat visits load only the page itself, and a publish still reaches everyone at once.'],
      ['gzip', 'Precompressed files (.gz)', 'For hosts that serve .gz files as they are (nginx gzip_static, some CDNs). Cloudflare and R2 compress on their own.']];
    const card = h(`<section class="card"><div class="card__head"><h2>Every publish makes the site fast</h2></div><form class="card__body">
      <p class="hint seo-lede">Applied to the copy that is published to each environment. Your drafts stay as they are.</p>
      ${OPTS.map(([k, label, hint]) => `<div class="field"><label class="check"><input type="checkbox" name="${k}" ${ok ? '' : 'disabled'}> ${esc(label)}</label><span class="hint">${esc(hint)}</span></div>`).join('')}
      ${ok ? '<button class="btn btn-primary">Save</button>' : '<p class="hint">Only an admin changes these.</p>'}</form></section>`);
    const f = card.querySelector('form');
    for (const [k] of OPTS) f[k].checked = !!s[k];
    f.onsubmit = async e => { e.preventDefault(); try { await api('perf', { method: 'POST', json: Object.fromEntries(OPTS.map(([k]) => [k, f[k].checked])) }); toast('Saved. Publish to apply.', 'ok'); } catch (err) { fail(err); } };
    body.append(card);
    const reps = Object.values(p.reports);
    const kb = n => `${(n / 1024).toFixed(n < 10240 ? 1 : 0)} KB`;
    const pct = ([a, b]) => a ? `${kb(a)} → ${kb(b)} (${b > a ? '+' : '−'}${Math.abs(Math.round(100 - b / a * 100))}%)` : '—';
    body.append(h(`<section class="card"><div class="card__head"><h2>What the last publish did</h2></div>${reps.length ? `<table class="table"><thead><tr><th>Environment</th><th>HTML</th><th>CSS</th><th>JavaScript</th><th>Pictures</th><th>Preloads</th></tr></thead><tbody>
      ${reps.map(r => `<tr><td><strong>${esc(r.env)}</strong><div class="hint">${ago(r.time)}</div></td><td>${pct(r.html)}</td><td>${pct(r.css)}</td><td>${pct(r.js)}</td>
        <td>${r.dims} sized, ${r.lazy} lazy${r.lcp ? ', main first' : ''}</td><td>${r.preloads}${r.deferred ? `, ${r.deferred} deferred` : ''}${r.gz ? `<div class="hint">${r.gz} .gz files</div>` : ''}</td></tr>
        ${r.critical != null ? `<tr><td colspan="6" class="hint">First screen drawn at once on ${r.critical} of ${r.pages} pages${r.critical ? ` (${kb(r.criticalBytes / r.critical)} of styles each, carried in the page, which is why HTML grows)` : ''}${r.criticalKept ? `, ${r.criticalKept} kept their stylesheets (small enough already)` : ''}${r.fonts ? `. Google Fonts hosted with the site: ${r.fontFiles} files` : ''}${r.embeds || r.videos ? `. ${r.embeds + r.videos} videos and maps load in view` : ''}${r.skeletons ? `. ${r.skeletons} pictures show a placeholder while they load` : ''}${r.later ? `. ${r.later} chat or tracking scripts wait for the visitor` : ''}.${(r.criticalFallback || []).length ? ` Not done: ${r.criticalFallback.slice(0, 3).map(esc).join('; ')}` : ''}</td></tr>` : ''}
        ${r.skipped.length ? `<tr><td colspan="6" class="hint">Left as they were (could not be minified safely): ${r.skipped.slice(0, 5).map(esc).join('; ')}</td></tr>` : ''}`).join('')}</tbody></table>` : '<div class="empty">Publish to see what changed.</div>'}</section>`));
    const ps = seo.pagespeed || {};
    const psCard = h(`<section class="card"><div class="card__head"><h2>PageSpeed Insights</h2><span class="hint row-end">Google's own test of the live site</span></div><div class="card__body">
      <div class="row"><input class="input grow" name="url" aria-label="Address to test" placeholder="https://www.example.com/"><button class="btn btn-primary" data-run>Test mobile and desktop</button></div>
      <p class="hint">Takes up to a minute. Uses the public API; add a PageSpeed API key in Settings › Advanced › Keys and connections if Google asks for one.</p><div data-ps></div></div></section>`);
    psCard.querySelector('[name=url]').value = seo.siteUrl ? seo.siteUrl + '/' : '';
    const drawPs = res => {
      const out = psCard.querySelector('[data-ps]');
      if (!res || !res.mobile) { out.innerHTML = ''; return; }
      out.innerHTML = `<p class="hint">${esc(res.mobile.url)} · tested ${ago(res.mobile.time)}</p><div class="seo-ps">${['mobile', 'desktop'].map(st => `<div class="seo-ps__col"><h3>${st === 'mobile' ? 'Mobile' : 'Desktop'}</h3>
        <div class="seo-ps__scores">${Object.entries(res[st].scores).map(([k, v]) => `<div class="seo-ps__score"><span class="seo-pill seo-score--${v >= 90 ? 'ok' : v >= 50 ? 'warn' : 'bad'}">${v ?? '–'}</span><span class="hint">${esc({ performance: 'Performance', accessibility: 'Accessibility', 'best-practices': 'Best practices', seo: 'SEO' }[k])}</span></div>`).join('')}</div>
        <p class="hint">LCP ${esc(res[st].metrics['largest-contentful-paint'])} · CLS ${esc(res[st].metrics['cumulative-layout-shift'])} · TBT ${esc(res[st].metrics['total-blocking-time'])}</p>
        ${res[st].opportunities.length ? `<ul class="seo-issues">${res[st].opportunities.map(o => `<li class="seo-issue seo-issue--warn"><span class="seo-issue__dot"></span><span>${esc(o.title)}${o.display ? ` <span class="hint">${esc(o.display)}</span>` : ''}</span></li>`).join('')}</ul>` : '<p class="hint">Nothing left to improve.</p>'}</div>`).join('')}</div>`;
    };
    drawPs(ps);
    psCard.querySelector('[data-run]').onclick = async e => {
      const b = e.target; b.disabled = true; b.textContent = 'Testing…';
      try { const res = await api('seo/pagespeed', { method: 'POST', json: { url: psCard.querySelector('[name=url]').value } }); seo.pagespeed = res; drawPs(res); }
      catch (err) { fail(err); }
      b.disabled = false; b.textContent = 'Test mobile and desktop';
    };
    body.append(psCard);
  }

  // ---- IndexNow
  function indexnow() {
    const k = seo.indexnow;
    const card = h(`<section class="card"><div class="card__head"><h2>IndexNow</h2>${k.enabled ? '<span class="badge badge-ok row-end">On</span>' : '<span class="badge row-end">Off</span>'}</div><form class="card__body">
      <p>When changes go live, tell Bing, Yandex, Seznam and Naver which pages changed, so they are read again within minutes. Bing's index also feeds ChatGPT search and Copilot.</p>
      <div class="field"><label class="check"><input type="checkbox" name="enabled"> Send changed pages to IndexNow after each publish to Production</label>
        <span class="hint">Publishing writes the key file (${k.key ? `<code>${esc(k.key)}.txt</code>` : 'made when you turn this on'}) at the site root, which proves the site is yours. Test environments never send anything.</span></div>
      ${seo.siteUrl ? '' : '<p class="notice notice-warn">Set the site address in Settings first.</p>'}
      <button class="btn btn-primary">Save</button>
      <p class="hint seo-h3">Google does not use IndexNow, and the old "sitemap ping" addresses of Google and Bing have been switched off. Google finds changes through the sitemap (written on every publish) and Search Console.</p>
      <h3 class="seo-h3">Recent pings</h3>${(seo.indexnowLog || []).length ? `<table class="table"><tbody>${seo.indexnowLog.map(x => `<tr><td class="hint">${esc(when(x.time))}</td><td>${x.urls} page${x.urls === 1 ? '' : 's'}</td><td>${x.status && x.status < 300 ? `<span class="badge badge-ok">Accepted (${x.status})</span>` : `<span class="badge badge-danger">${esc(x.error || x.status || 'Failed')}</span>`}</td></tr>`).join('')}</tbody></table>` : '<p class="hint">None yet.</p>'}
      </form></section>`);
    const f = card.querySelector('form');
    f.enabled.checked = k.enabled;
    f.onsubmit = async e => { e.preventDefault(); try { await save({ indexnow: { enabled: f.enabled.checked } }); show('indexnow'); } catch (err) { fail(err); } };
    body.append(card);
  }

  let want = (location.pathname.split('/')[3] || new URLSearchParams(location.search).get('tab') || 'sitewide');
  if (want === 'data') want = 'pages';          // the Structured data tab moved into Pages
  show(TABS.some(([id]) => id === want) ? want : 'sitewide');
}

export default [{ id: 'seo', label: 'Search & AI', group: 'Site', order: 30, perm: 'seo.manage', view,
  icon: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/><path d="M11 8v6M8 11h6"/>' }];
