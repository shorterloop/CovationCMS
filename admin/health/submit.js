// Website health → Submit to search engines (/admin/health/submit): Google (property, sitemaps, URL inspection), IndexNow
// (Bing, Yandex, Seznam, Naver, Yep), Bing Webmaster Tools, other engines, and the history of every submission with the real
// response codes. Submitting asks an engine to crawl; it never means indexed.
import { api, esc, h, toast, fail, ago, when, confirmBox, go } from '../common.js';
import { busy, loading, notConnected, inspectBox, sitePages, num, ICON, lineChart } from './google.js';

const ENGINE = { google: 'Google', bing: 'Bing', indexnow: 'IndexNow' };
const RESULT = e => e.retrying ? ['Retrying', 'badge-warn'] : e.ok ? (e.status === 202 ? ['Accepted, key being checked', 'badge-brand'] : ['Submitted', 'badge-ok']) : ['Refused', 'badge-danger'];

export async function view(main) {
  const root = h('<div class="wm"></div>');
  main.append(root);
  root.append(loading());
  const [status, pagesRes] = await Promise.all([api('webmaster/status').catch(fail), sitePages(true).catch(() => ({ pages: [] }))]);
  root.innerHTML = '';
  if (!status) return;
  const pages = pagesRes.pages;
  const can = status.can;
  handleReturn();

  root.append(h(`<div class="wm-bar"><div><h2 class="wm-title">Submit to search engines</h2>
    <p class="hint">Submitting asks a search engine to crawl pages. It does not guarantee they are indexed, and “Submitted” never means “Indexed”.</p></div></div>`));

  // ---- page picker shared by IndexNow and Bing
  const picked = new Set();
  const picker = h(`<section class="card wm-picker" aria-labelledby="wm-pick-h"><div class="card__head"><div><h2 id="wm-pick-h">Pages to submit</h2>
      <p class="hint">Pages are listed by their address on the live site${status.siteUrl ? ` (${esc(status.siteUrl)})` : ''}.</p></div>
      <span class="badge badge-brand row-end" data-count aria-live="polite">0 chosen</span></div>
    <div class="card__body"><div class="row wm-picker__tools"><label class="wm-sr" for="wm-pick-q">Filter pages</label><input class="input grow" id="wm-pick-q" type="search" placeholder="Filter">
      <button type="button" class="btn btn-sm" data-all>Choose all shown</button><button type="button" class="btn btn-sm btn-ghost" data-none>Clear</button></div>
      <ul class="wm-picklist" role="group" aria-label="Pages"></ul></div></section>`);
  const list = picker.querySelector('.wm-picklist');
  const countEl = picker.querySelector('[data-count]');
  const drawList = () => {
    const f = picker.querySelector('#wm-pick-q').value.trim().toLowerCase();
    list.innerHTML = pages.filter(p => !f || p.address.toLowerCase().includes(f)).map((p, i) =>
      `<li><label class="check"><input type="checkbox" value="${esc(p.address)}" ${picked.has(p.address) ? 'checked' : ''}> <span class="grow">${esc(p.address)}</span>
        ${p.inspection ? `<span class="badge ${p.inspection.indexed ? 'badge-ok' : 'badge-warn'}">${p.inspection.indexed ? 'Indexed' : 'Not indexed'}</span>` : ''}</label></li>`).join('')
      || '<li class="hint">No pages match.</li>';
    countEl.textContent = `${picked.size} chosen`;
  };
  list.addEventListener('change', e => { if (e.target.type === 'checkbox') { e.target.checked ? picked.add(e.target.value) : picked.delete(e.target.value); countEl.textContent = `${picked.size} chosen`; } });
  picker.querySelector('#wm-pick-q').oninput = drawList;
  picker.querySelector('[data-all]').onclick = () => { list.querySelectorAll('input').forEach(i => picked.add(i.value)); drawList(); };
  picker.querySelector('[data-none]').onclick = () => { picked.clear(); drawList(); };
  drawList();

  const grid = h('<div class="wm-submit"></div>');
  const left = h('<div class="wm-submit__main"></div>'), right = h('<div class="wm-submit__side"></div>');
  grid.append(left, right);
  root.append(grid);
  left.append(indexNowCard(), bingCard(), googleCard());
  right.append(picker, othersCard(status.providers));
  const histCard = historyCard();
  root.append(histCard);
  if (status.google.connected && status.google.property) root.append(inspectBox(pages, { canInspect: can.manage, google: status.google }));

  const chosenOrAsk = () => {
    if (!picked.size) { toast('Choose pages in “Pages to submit” first', 'error'); picker.querySelector('#wm-pick-q').focus(); return null; }
    return [...picked];
  };

  // ---------------------------------------------------------------- IndexNow
  function indexNowCard() {
    const card = h('<section class="card wm-engine" aria-labelledby="wm-in-h"></section>');
    const draw = async () => {
      const s = await api('webmaster/indexnow').catch(fail);
      if (!s) return;
      card.innerHTML = `<div class="card__head"><div><h2 id="wm-in-h">IndexNow</h2><p class="hint">One request tells ${esc(s.covers.join(', '))}. ${esc(s.note)}</p></div>
          <span class="badge ${s.enabled ? 'badge-ok' : ''} row-end">${s.enabled ? 'On' : 'Off'}</span></div>
        <div class="card__body">
          ${!s.siteUrl ? '<p class="notice notice-warn">Set the site address in Settings first: IndexNow needs the live address.</p>' : ''}
          ${!s.liveIndexing ? '<p class="notice notice-warn">Search engines are asked to stay away from this site (Settings › General), so nothing is sent.</p>' : ''}
          ${s.enabled ? `<dl class="wm-facts">
            <dt>Key file</dt><dd>${s.keyLocation ? `<a href="${esc(s.keyLocation)}" target="_blank" rel="noopener">/${esc(s.key)}.txt</a>` : '—'} ${s.keyFilePublished ? '<span class="badge badge-ok">Published</span>' : '<span class="badge badge-warn">Publish to put it live</span>'}
              ${s.verified === true ? '<span class="badge badge-ok">Verified</span>' : s.verified === false ? '<span class="badge badge-danger">Not found on the live site</span>' : ''}</dd>
            <dt>After each publish</dt><dd>New and changed pages, moved addresses (old and new) and removed pages are sent while IndexNow is on</dd>
            <dt>Last submission</dt><dd>${s.lastSubmission ? esc(ago(s.lastSubmission)) : 'None yet'}</dd>
          </dl>
          <div class="row wm-actions">
            <button class="btn btn-primary" data-send ${can.manage ? '' : 'disabled'}>Submit chosen pages</button>
            <button class="btn" data-sendall ${can.manage ? '' : 'disabled'}>Submit all ${pages.length} pages</button>
            <button class="btn btn-ghost" data-verify ${can.manage ? '' : 'disabled'}>Verify key file</button>
            ${can.connect ? '<button class="btn btn-ghost" data-rotate>Rotate key</button><button class="btn btn-ghost btn-danger" data-off>Turn off</button>' : ''}
          </div>
          <p class="hint">Up to 10,000 addresses a request. Busy answers (429) and server errors are sent again after 1, 4 and 16 minutes.</p>`
          : `<p>IndexNow tells participating search engines the moment a page is added, changed or removed. It needs a key, published as a small text file on the site.</p>
             ${can.connect ? '<button class="btn btn-primary" data-on>Turn on IndexNow</button>' : '<p class="hint">Ask an owner or admin to turn it on.</p>'}`}
          <div class="wm-out" aria-live="polite"></div></div>`;
      const out = card.querySelector('.wm-out');
      const on = card.querySelector('[data-on]');
      if (on) on.onclick = () => busy(on, 'Making a key…', async () => { try { await api('webmaster/indexnow/settings', { method: 'POST', json: { enabled: true } }); toast('IndexNow is on. Publish the site to put the key file live.', 'ok'); draw(); } catch (err) { fail(err); } });
      const send = async (body, btn, what) => busy(btn, 'Sending…', async () => {
        try {
          const r = await api('webmaster/indexnow/submit', { method: 'POST', json: body });
          const e = r.entries[0];
          toast(r.ok ? `IndexNow: ${e.message} (${e.status}) for ${num(r.entries.reduce((a, x) => a + x.count, 0))} address(es). Submitted, not yet indexed.` : `IndexNow answered ${e.status || 'nothing'}: ${e.message}`, r.ok ? 'ok' : 'error');
          refreshHistory();
        } catch (err) { fail(err); }
      });
      const sb = card.querySelector('[data-send]');
      if (sb) sb.onclick = async () => { const p = chosenOrAsk(); if (p && await confirmBox('Submit to IndexNow?', `Send ${p.length} page${p.length === 1 ? '' : 's'} to IndexNow (Bing, Yandex, Seznam, Naver, Yep)? This asks them to crawl; it does not guarantee indexing.`, { ok: 'Submit' })) send({ pages: p }, sb); };
      const sa = card.querySelector('[data-sendall]');
      if (sa) sa.onclick = async () => { if (await confirmBox('Submit every page?', `Send all ${pages.length} live pages to IndexNow? Use this after a big change; ordinary publishing sends changed pages on its own.`, { ok: 'Submit all' })) send({ all: true }, sa); };
      const vb = card.querySelector('[data-verify]');
      if (vb) vb.onclick = () => busy(vb, 'Fetching the live key file…', async () => {
        try { const r = await api('webmaster/indexnow/verify', { method: 'POST', json: {} }); out.innerHTML = `<p class="notice ${r.ok ? '' : 'notice-warn'}">${esc(r.message)}${r.status ? ` (HTTP ${r.status})` : ''}</p>`; toast(r.message, r.ok ? 'ok' : 'error'); }
        catch (err) { fail(err); }
      });
      const rb = card.querySelector('[data-rotate]');
      if (rb) rb.onclick = async () => { if (await confirmBox('Make a new IndexNow key?', 'The old key stops working. The new key file goes live with the next publish; until then submissions are refused.', { ok: 'Rotate key', danger: true })) { try { await api('webmaster/indexnow/key', { method: 'POST', json: { action: 'rotate' } }); toast('New key made. Publish to put it live.', 'ok'); draw(); } catch (err) { fail(err); } } };
      const ob = card.querySelector('[data-off]');
      if (ob) ob.onclick = async () => { if (await confirmBox('Turn off IndexNow?', 'Search engines will no longer be told about changes. The key file is removed at the next publish.', { ok: 'Turn off', danger: true })) { try { await api('webmaster/indexnow/settings', { method: 'POST', json: { enabled: false } }); toast('IndexNow is off', 'ok'); draw(); } catch (err) { fail(err); } } };
    };
    draw();
    return card;
  }

  // ---------------------------------------------------------------- Bing
  function bingCard() {
    const card = h('<section class="card wm-engine" aria-labelledby="wm-bing-h"><div class="card__head"><h2 id="wm-bing-h">Bing Webmaster Tools</h2></div></section>');
    const body = h('<div class="card__body"></div>');
    card.append(body);
    if (!status.bing.configured) {
      body.innerHTML = `<p>Connect Bing with an API key to see whether the site is verified, submit pages within Bing’s daily quota and read its crawl numbers. IndexNow above already reaches Bing without a key.</p>
        <a class="btn" href="/admin/health/connections" data-go>Add a Bing API key</a>`;
      body.querySelector('[data-go]').onclick = e => { e.preventDefault(); go('/admin/health/connections'); };
      return card;
    }
    body.append(loading('Asking Bing…'));
    api('webmaster/bing').then(({ overview: o }) => {
      body.innerHTML = '';
      if (!o.added || !o.verified) {
        body.append(h(`<p>${o.added ? 'The site is in Bing Webmaster Tools but not verified yet.' : 'This site is not in this Bing account yet.'}</p>
          ${o.added && o.metaPlaced ? '<p class="hint">Bing’s verification tag is in the site’s head (Search &amp; AI → Site-wide). Publish the site, then press Verify.</p>' : ''}
          <div class="row wm-actions">${!o.added ? `<button class="btn btn-primary" data-add ${can.connect ? '' : 'disabled'}>Add this site to Bing</button>` : `<button class="btn btn-primary" data-verify ${can.connect ? '' : 'disabled'}>Verify</button>`}</div>`));
        const add = body.querySelector('[data-add]'), ver = body.querySelector('[data-verify]');
        if (add) add.onclick = () => busy(add, 'Adding…', async () => { try { const r = await api('webmaster/bing/site', { method: 'POST', json: {} }); toast(r.message, 'ok'); card.replaceWith(bingCard()); } catch (err) { fail(err); } });
        if (ver) ver.onclick = () => busy(ver, 'Asking Bing…', async () => { try { const r = await api('webmaster/bing/verify', { method: 'POST', json: {} }); toast(r.message, r.ok ? 'ok' : 'error'); if (r.ok) card.replaceWith(bingCard()); } catch (err) { fail(err); } });
        return;
      }
      const last = o.crawl[o.crawl.length - 1] || {};
      body.append(h(`<dl class="wm-facts"><dt>Site</dt><dd>${esc(o.siteUrl)} <span class="badge badge-ok">Verified</span></dd>
          <dt>URL quota left</dt><dd>${num(o.quota && o.quota.daily)} today · ${num(o.quota && o.quota.monthly)} this month</dd>
          ${o.crawl.length ? `<dt>In Bing’s index</dt><dd>${num(last.inIndex)} pages (${esc(last.date)})</dd><dt>Crawled, last day</dt><dd>${num(last.crawled)} pages, ${num(last.errors)} crawl errors</dd>` : ''}
        </dl>
        <div class="row wm-actions"><button class="btn btn-primary" data-urls ${can.manage ? '' : 'disabled'}>Submit chosen pages</button>
          <button class="btn" data-feed ${can.manage ? '' : 'disabled'}>Submit sitemap</button>
          <a class="btn btn-ghost wm-ext" href="https://www.bing.com/webmasters/home?siteUrl=${encodeURIComponent(o.siteUrl)}" target="_blank" rel="noopener">Open Bing reports ${ICON.ext}</a></div>`));
      if (o.feeds.length) body.append(h(`<div class="wm-table-wrap"><table class="table wm-table"><caption class="wm-sr">Sitemaps in Bing</caption><thead><tr><th>Sitemap</th><th>Status</th><th class="n">URLs</th><th>Submitted</th><th>Last read</th></tr></thead>
        <tbody>${o.feeds.map(f => `<tr><td data-l="Sitemap">${esc(new URL(f.url).pathname)}</td><td data-l="Status">${esc(f.status)}</td><td class="n" data-l="URLs">${num(f.urlCount)}</td><td data-l="Submitted">${esc(f.submitted)}</td><td data-l="Last read">${esc(f.lastCrawled)}</td></tr>`).join('')}</tbody></table></div>`));
      if (o.traffic.length > 1) {
        const t = h('<div class="wm-mini"><p class="wm-trend__label">Bing clicks per day</p></div>');
        t.append(lineChart(o.traffic.map(x => ({ label: x.date, y: x.clicks })), { label: 'Bing clicks per day', height: 110, color: 'var(--info)' }));
        body.append(t);
      }
      body.append(h('<p class="hint">Bing’s other reports (keywords, backlinks, SEO reports) are in Bing Webmaster Tools; this CMS does not copy them.</p>'));
      const ub = body.querySelector('[data-urls]'), fb = body.querySelector('[data-feed]');
      ub.onclick = async () => {
        const p = chosenOrAsk();
        if (!p || !await confirmBox('Submit to Bing?', `Send ${p.length} page${p.length === 1 ? '' : 's'} to Bing? ${num(o.quota && o.quota.daily)} submissions are left today. Bing decides whether to index them.`, { ok: 'Submit' })) return;
        busy(ub, 'Sending to Bing…', async () => { try { const r = await api('webmaster/bing/submit', { method: 'POST', json: { pages: p } }); toast(r.message, 'ok'); refreshHistory(); card.replaceWith(bingCard()); } catch (err) { fail(err); } });
      };
      fb.onclick = async () => {
        if (!await confirmBox('Submit the sitemap to Bing?', `Bing will read ${esc(status.siteUrl)}/sitemap.xml on its own schedule. This does not guarantee indexing.`, { ok: 'Submit' })) return;
        busy(fb, 'Sending…', async () => { try { await api('webmaster/bing/sitemap', { method: 'POST', json: {} }); toast('Sitemap submitted to Bing', 'ok'); refreshHistory(); } catch (err) { fail(err); } });
      };
    }).catch(err => { body.innerHTML = `<p class="notice notice-warn">${esc(err.message)}</p>`; });
    return card;
  }

  // ---------------------------------------------------------------- Google
  function googleCard() {
    const g = status.google;
    const card = h('<section class="card wm-engine" aria-labelledby="wm-g-h"><div class="card__head"><h2 id="wm-g-h">Google</h2></div></section>');
    const body = h('<div class="card__body"></div>');
    card.append(body);
    const note = '<p class="hint">Google finds pages through the sitemap and links. It has no API for asking it to crawl ordinary pages: its Indexing API is only for job postings and livestreams, so it is not used. A sitemap submission does not guarantee indexing.</p>';
    if (!g.connected || !g.property) {
      body.innerHTML = `${note}<a class="btn" href="/admin/health/connections" data-go>${g.connected ? 'Choose the property' : 'Connect Search Console'}</a>`;
      body.querySelector('[data-go]').onclick = e => { e.preventDefault(); go('/admin/health/connections'); };
      return card;
    }
    body.append(loading('Reading sitemaps…'));
    api('webmaster/google/sitemaps').then(s => {
      body.innerHTML = '';
      body.append(h(`<dl class="wm-facts"><dt>Property</dt><dd>${esc(s.property)}</dd></dl>`));
      body.append(h(s.sitemaps.length ? `<div class="wm-table-wrap"><table class="table wm-table"><caption class="wm-sr">Sitemaps in Search Console</caption><thead><tr><th>Sitemap</th><th>Status</th><th class="n">URLs</th><th>Submitted</th><th>Last read</th></tr></thead>
        <tbody>${s.sitemaps.map(m => `<tr><td data-l="Sitemap">${esc(new URL(m.path).pathname)}</td><td data-l="Status">${m.isPending ? '<span class="badge badge-warn">Waiting for Google</span>' : m.errors ? `<span class="badge badge-danger">${m.errors} errors</span>` : m.warnings ? `<span class="badge badge-warn">${m.warnings} warnings</span>` : '<span class="badge badge-ok">Read</span>'}</td>
          <td class="n" data-l="URLs">${num(m.submitted)}</td><td data-l="Submitted">${m.lastSubmitted ? esc(when(m.lastSubmitted)) : '—'}</td><td data-l="Last read">${m.lastDownloaded ? esc(when(m.lastDownloaded)) : 'Not yet'}</td></tr>`).join('')}</tbody></table></div>`
        : '<p>No sitemap is listed in Search Console for this property yet.</p>'));
      const acts = h('<div class="row wm-actions"></div>');
      if (s.canSubmit) {
        const b = h(`<button class="btn btn-primary" ${can.manage ? '' : 'disabled'}>Submit sitemap</button>`);
        b.onclick = async () => {
          if (!await confirmBox('Submit the sitemap to Google?', `Google will read ${esc(s.default)} on its own schedule. This does not guarantee that pages are indexed.`, { ok: 'Submit' })) return;
          busy(b, 'Sending…', async () => { try { await api('webmaster/google/sitemaps/submit', { method: 'POST', json: { path: s.default } }); toast('Sitemap submitted to Google. It shows as waiting until Google reads it.', 'ok'); refreshHistory(); card.replaceWith(googleCard()); } catch (err) { fail(err); } });
        };
        acts.append(b);
      } else if (can.connect) {
        acts.append(h(`<a class="btn btn-primary" href="/admin/api/webmaster/google/connect?upgrade=1&next=${encodeURIComponent('/admin/health/submit')}">Allow sitemap submission</a>`),
          h('<span class="hint">Asks Google for one more permission: managing sitemaps (full Search Console access).</span>'));
      } else acts.append(h('<span class="hint">An owner or admin must allow sitemap submission first.</span>'));
      body.append(acts, h(note));
    }).catch(err => { body.innerHTML = `<p class="notice notice-warn">${esc(err.message)}</p>${note}`; });
    return card;
  }

  // ---------------------------------------------------------------- other engines and history
  function othersCard(providers) {
    const card = h(`<section class="card" aria-labelledby="wm-oth-h"><div class="card__head"><h2 id="wm-oth-h">Other search engines</h2></div>
      <ul class="wm-providers">${providers.filter(p => !['google', 'bing', 'indexnow'].includes(p.id)).map(p => `<li><div class="grow"><strong>${esc(p.name)}</strong>
        ${p.manualOnly ? '<span class="badge">Link only</span>' : ''}<p class="hint">${esc(p.note)}</p></div>
        ${p.manualUrl ? `<a class="btn btn-sm btn-ghost wm-ext" href="${esc(p.manualUrl)}" target="_blank" rel="noopener">Open ${ICON.ext}</a>` : ''}</li>`).join('')}</ul></section>`);
    return card;
  }

  // Every address the request carried (old and new addresses of moved pages, removed pages too); older entries keep a sample.
  function sent(e) {
    const all = e.addresses || e.sample || [];
    if (all.length <= 3) return `<div class="hint">${esc(all.join(', '))}${e.count > all.length ? ' …' : ''}</div>`;
    return `<details class="wm-sent"><summary class="hint">${esc(all.slice(0, 2).join(', '))} and ${num(e.count - 2)} more</summary>
      <ul class="wm-sent__list">${all.map(a => `<li><code>${esc(a)}</code></li>`).join('')}</ul>${e.count > all.length ? `<p class="hint">Only the first ${num(all.length)} are kept for older requests.</p>` : ''}</details>`;
  }

  function historyCard() {
    const card = h(`<section class="card wm-history" aria-labelledby="wm-hist-h"><div class="card__head"><div><h2 id="wm-hist-h">Submission history</h2>
      <p class="hint">Every request with the engine’s real answer. Submitted means the engine took the request, not that the pages are indexed.</p></div>
      <label class="row-end wm-field"><span class="wm-sr">Engine</span><select class="input" data-filter><option value="">All engines</option><option value="indexnow">IndexNow</option><option value="bing">Bing</option><option value="google">Google</option></select></label></div>
      <div class="wm-hist-body"></div></section>`);
    card.querySelector('[data-filter]').onchange = refreshHistory;
    return card;
  }

  async function refreshHistory() {
    const body = histCard.querySelector('.wm-hist-body');
    const f = histCard.querySelector('[data-filter]').value;
    const r = await api('webmaster/history' + (f ? '?provider=' + f : '')).catch(fail);
    if (!r) return;
    body.innerHTML = r.history.length ? `<div class="wm-table-wrap"><table class="table wm-table"><caption class="wm-sr">Submission history</caption>
      <thead><tr><th>When</th><th>Engine</th><th>What</th><th>Result</th><th class="n">Code</th><th>Answer</th></tr></thead><tbody>${r.history.map(e => {
        const [w, cls] = RESULT(e);
        return `<tr><td data-l="When"><span title="${esc(when(e.time))}">${esc(ago(e.time))}</span><div class="hint">${e.trigger === 'publish' ? 'After publish' : esc(e.by || '')}${e.attempt > 1 ? ` · try ${e.attempt}` : ''}</div></td>
          <td data-l="Engine">${esc(ENGINE[e.provider] || e.provider)}</td>
          <td data-l="What">${e.kind === 'sitemap' ? 'Sitemap' : `${num(e.count)} address${e.count === 1 ? '' : 'es'}`}${e.fromRegistry ? `<div class="hint">${num(e.fromRegistry)} from address changes (new, moved or removed)</div>` : ''}${sent(e)}</td>
          <td data-l="Result"><span class="badge ${cls}">${w}</span></td><td class="n" data-l="Code">${e.status || '—'}</td><td data-l="Answer" class="wm-msg">${esc(e.message)}</td></tr>`;
      }).join('')}</tbody></table></div>` : '<p class="empty">Nothing submitted yet.</p>';
  }
  refreshHistory();
  root.querySelectorAll('[data-go]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); go(a.getAttribute('href')); }));
}

// Back from Google's consent screen (?google=upgraded / ?google_error=…): say how it went, then tidy the address.
export function handleReturn() {
  const q = new URLSearchParams(location.search);
  const ok = q.get('google'), err = q.get('google_error');
  if (!ok && !err) return;
  if (ok) toast(ok === 'upgraded' ? 'Google allowed sitemap submission' : 'Google Search Console is connected', 'ok');
  if (err) toast(err, 'error');
  q.delete('google'); q.delete('google_error');
  history.replaceState(null, '', location.pathname + (q.toString() ? '?' + q : ''));
}

export default { id: 'submit', label: 'Submit to search engines', view };
