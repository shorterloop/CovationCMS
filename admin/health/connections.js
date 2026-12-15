// Website health → Connections (/admin/health/connections): Claude, Google Search Console, PageSpeed Insights, Bing Webmaster
// Tools and IndexNow. Each card: status, configured or not, last success, last submission, Test connection, Connect/Disconnect,
// Update credentials, and what access is asked for, in plain words. Keys are never shown: only their last 4 characters.
import { api, esc, h, toast, fail, ago, confirmBox, formBox, copyText } from '../common.js';
import { busy, loading, ICON } from './google.js';
import { handleReturn } from './submit.js';

const STATUS = {
  connected: ['Connected', 'badge-ok'], ready: ['Ready', 'badge-ok'], on: ['On', 'badge-ok'], optional: ['Works without a key', 'badge-brand'],
  expired: ['Needs reconnecting', 'badge-danger'], invalid_key: ['Key not accepted', 'badge-danger'], off: ['Off', ''], not_connected: ['Not connected', ''],
  no_client: ['Not set up', 'badge-warn'], no_key: ['No key', ''],
};
const badge = s => `<span class="badge ${STATUS[s][1]}">${STATUS[s][0]}</span>`;
const fact = (label, value) => `<dt>${esc(label)}</dt><dd>${value}</dd>`;
const since = t => t ? `<span title="${esc(t)}">${esc(ago(t))}</span>` : '<span class="hint">Never</span>';
const LOGO = {
  claude: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
  google: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.4-4.4"/>',
  psi: '<path d="M4 15a8 8 0 1 1 16 0"/><path d="m12 15 4-5"/>',
  bing: '<path d="M6 3v14l5 3 7-4-6-3-2 1V5z"/>',
  indexnow: '<path d="M5 12h11M12 6l6 6-6 6"/><path d="M4 5v14"/>',
};

export async function view(main) {
  const root = h('<div class="wm"></div>');
  main.append(root);
  handleReturn();
  root.append(h(`<div class="wm-bar"><div><h2 class="wm-title">Connections</h2>
    <p class="hint">The services the health centre reads from and submits to. Keys and tokens are kept encrypted on this server and never shown again; only their last 4 characters appear here.</p></div></div>`));
  const grid = h('<div class="wm-conns"></div>');
  root.append(grid);
  grid.append(loading());
  let s;
  const draw = async () => {
    s = await api('webmaster/status').catch(fail);
    if (!s) return;
    grid.innerHTML = '';
    grid.append(googleCard(), psiCard(), bingCard(), indexNowCard(), claudeCard());
    root.querySelector('.wm-setup')?.remove();
    root.append(setupGuide());
  };

  function card(id, name, statusKey, lede) {
    const c = h(`<section class="card wm-conn" aria-labelledby="wm-c-${id}"><div class="card__head"><span class="wm-conn__logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${LOGO[id]}</svg></span>
      <div class="grow"><h2 id="wm-c-${id}">${esc(name)}</h2><p class="hint">${lede}</p></div>${badge(statusKey)}</div>
      <div class="card__body"></div><div class="card__foot"></div></section>`);
    return [c, c.querySelector('.card__body'), c.querySelector('.card__foot')];
  }

  const testBtn = (provider, foot, enabled = true) => {
    const b = h(`<button class="btn" ${enabled && s.can.manage ? '' : 'disabled'}>Test connection</button>`);
    b.onclick = () => busy(b, 'Testing…', async () => {
      try { const r = await api('webmaster/test', { method: 'POST', json: { provider } }); toast(r.message, r.ok ? 'ok' : 'error'); draw(); }
      catch (err) { fail(err); draw(); }
    });
    foot.append(b);
  };

  // ---------------------------------------------------------------- Google Search Console
  function googleCard() {
    const g = s.google;
    const key = !g.configured ? 'no_client' : g.status === 'expired' ? 'expired' : g.connected ? 'connected' : 'not_connected';
    const [c, body, foot] = card('google', 'Google Search Console', key, 'Clicks, impressions, searches, indexing and sitemaps, from Google.');
    body.innerHTML = `<dl class="wm-facts">
        ${fact('Account', g.account ? esc(g.account) : '<span class="hint">None</span>')}
        ${fact('Property', g.property ? esc(g.property) : '<span class="hint">Not chosen</span>')}
        ${fact('Access', g.connected ? (g.canSubmitSitemaps ? 'Read reports and submit sitemaps' : 'Read-only') : '<span class="hint">None</span>')}
        ${g.connected ? fact('Token', `Saved, ends in ••••${esc(g.tokenLast4)}`) : ''}
        ${fact('Last success', since(g.lastSuccess))}${fact('Last submission', since(g.lastSubmission))}
      </dl>
      ${g.lastError ? `<p class="notice notice-warn">${esc(g.lastError)}</p>` : ''}
      <details class="wm-perm"><summary>What access is asked for</summary><ul>
        <li><strong>See Search Console data</strong> (webmasters.readonly): clicks, impressions, searches, URL inspection. It cannot change anything in Search Console.</li>
        <li><strong>Manage sitemaps</strong> (webmasters, full): asked only when you press “Allow sitemap submission”. Needed by Google to submit a sitemap.</li>
        <li><strong>Your email address</strong>, to show which Google account is connected.</li>
        <li>The token is used for this site’s own Search Console property only, and is never sent to the browser. Disconnect also revokes it at Google.</li></ul></details>`;
    if (!g.configured) {
      body.append(h(`<p class="notice">Google is not set up for this CMS yet. Add the OAuth client ID and secret in ${s.can.settings ? '<a href="/admin/settings/sign-in">Settings › Sign-in</a>' : 'Settings › Sign-in (ask an owner)'}; the same client is used for Google sign-in.</p>`));
    } else if (g.connected) {
      body.append(propertyPicker(g));
    }
    if (!s.can.connect) foot.append(h('<span class="hint">Only owners and admins connect accounts.</span>'));
    else if (!g.connected || g.status === 'expired') foot.append(h(`<a class="btn btn-primary" href="/admin/api/webmaster/google/connect" ${g.configured ? '' : 'aria-disabled="true" tabindex="-1" data-off'}>${g.status === 'expired' ? 'Reconnect' : 'Connect'} Google</a>`));
    else {
      if (!g.canSubmitSitemaps) foot.append(h('<a class="btn" href="/admin/api/webmaster/google/connect?upgrade=1">Allow sitemap submission</a>'));
      const d = h('<button class="btn btn-ghost btn-danger">Disconnect</button>');
      d.onclick = async () => {
        if (!await confirmBox('Disconnect Google Search Console?', 'The saved token is deleted here and revoked at Google. Reports and URL inspection stop until someone connects again. The data in Search Console is not touched.', { ok: 'Disconnect', danger: true })) return;
        try { const r = await api('webmaster/google/disconnect', { method: 'POST', json: {} }); toast(r.revoked === false ? 'Disconnected here. Google could not be told; remove access at myaccount.google.com/permissions.' : 'Disconnected and revoked at Google', r.revoked === false ? 'error' : 'ok'); draw(); }
        catch (err) { fail(err); }
      };
      foot.append(d);
    }
    if (g.connected) testBtn('google', foot);
    c.querySelector('[data-off]')?.addEventListener('click', e => e.preventDefault());
    return c;
  }

  function propertyPicker(g) {
    const box = h('<div class="wm-prop"><p class="label">Search Console property</p><div class="wm-prop__body"></div></div>');
    const body = box.querySelector('.wm-prop__body');
    body.append(loading('Reading your properties…'));
    api('webmaster/google/sites').then(r => {
      body.innerHTML = '';
      const mine = r.sites.filter(x => x.thisSite), other = r.sites.filter(x => !x.thisSite);
      if (!r.hosts.length) { body.append(h('<p class="notice notice-warn">Set the site address in Settings first: only properties for this site’s own domain can be used.</p>')); return; }
      if (!mine.length) {
        body.append(h(`<p class="notice notice-warn">This Google account has no property for ${esc(r.hosts.filter(x => !x.startsWith('www.'))[0] || r.hosts[0])}. Add and verify it in <a href="https://search.google.com/search-console/welcome" target="_blank" rel="noopener">Search Console</a> (a Domain property covers every address), then come back. Google’s verification code can go in Search &amp; AI → Site-wide.</p>`));
      } else {
        const list = h(`<div class="wm-radios" role="radiogroup" aria-label="Search Console property">${mine.map(x => `<label class="wm-radio"><input type="radio" name="wm-prop" value="${esc(x.siteUrl)}" ${x.siteUrl === r.property ? 'checked' : ''} ${s.can.connect ? '' : 'disabled'}>
          <span class="grow"><strong>${esc(x.siteUrl)}</strong><span class="hint">${esc(x.kind)}</span></span>${x.verified ? '<span class="badge badge-ok">Verified</span>' : '<span class="badge badge-warn">Not verified</span>'}</label>`).join('')}</div>`);
        list.onchange = async e => {
          try { await api('webmaster/google/property', { method: 'POST', json: { siteUrl: e.target.value } }); toast('Property chosen', 'ok'); draw(); }
          catch (err) { fail(err); draw(); }
        };
        body.append(list);
        if (mine.some(x => !x.verified)) body.append(h('<p class="hint">An unverified property cannot be read. Verify it in Search Console; Google’s HTML tag code can go in Search &amp; AI → Site-wide and goes live with the next publish.</p>'));
      }
      if (other.length) body.append(h(`<p class="hint">${other.length} other propert${other.length === 1 ? 'y belongs' : 'ies belong'} to other domains and cannot be used here.</p>`));
    }).catch(err => { body.innerHTML = `<p class="notice notice-warn">${esc(err.message)}</p>`; });
    return box;
  }

  // ---------------------------------------------------------------- PageSpeed Insights
  function psiCard() {
    const p = s.psi;
    const [c, body, foot] = card('psi', 'PageSpeed Insights', p.hasKey ? 'ready' : 'optional', 'Lighthouse scores and Core Web Vitals for mobile and desktop.');
    body.innerHTML = `<dl class="wm-facts">${fact('API key', p.hasKey ? `Saved, ends in ••••${esc(p.keyLast4)}` : '<span class="hint">None: the shared quota is small</span>')}
      ${fact('Last success', since(p.lastSuccess))}</dl>${p.lastError ? `<p class="notice notice-warn">${esc(p.lastError)}</p>` : ''}
      <details class="wm-perm"><summary>What access is asked for</summary><ul><li>None to your accounts. PageSpeed tests public pages only. A Google Cloud API key with the PageSpeed Insights API enabled raises the limit to 25,000 tests a day.</li></ul></details>`;
    if (s.can.connect) {
      const u = h(`<button class="btn">${p.hasKey ? 'Update key' : 'Add API key'}</button>`);
      u.onclick = async () => {
        const v = await formBox(p.hasKey ? 'Update the PageSpeed API key' : 'Add a PageSpeed API key', [{ name: 'key', label: 'API key', type: 'password', placeholder: 'AIza…', hint: 'Google Cloud → APIs &amp; Services → Credentials. Restrict it to the PageSpeed Insights API.' }], { ok: 'Save key',
          onSave: async v => { if (!v.key.trim()) throw new Error('Paste the API key first.'); await api('webmaster/pagespeed/key', { method: 'POST', json: { key: v.key.trim() } }); } });
        if (!v) return;
        toast('Key saved. Only its last 4 characters are shown from now on.', 'ok'); draw();
      };
      foot.append(u);
      if (p.hasKey) {
        const r = h('<button class="btn btn-ghost btn-danger">Remove key</button>');
        r.onclick = async () => { if (await confirmBox('Remove the PageSpeed key?', 'PageSpeed keeps working at the small shared quota.', { ok: 'Remove', danger: true })) { try { await api('webmaster/pagespeed/key', { method: 'POST', json: { remove: true } }); toast('Key removed', 'ok'); draw(); } catch (err) { fail(err); } } };
        foot.append(r);
      }
    }
    testBtn('psi', foot, !!s.siteUrl);
    return c;
  }

  // ---------------------------------------------------------------- Bing
  function bingCard() {
    const b = s.bing;
    const [c, body, foot] = card('bing', 'Bing Webmaster Tools', b.status === 'invalid_key' ? 'invalid_key' : b.configured ? 'connected' : 'not_connected', 'Bing verification, URL submission with its daily quota, crawl and index numbers.');
    body.innerHTML = `<dl class="wm-facts">${fact('API key', b.configured ? `Saved, ends in ••••${esc(b.keyLast4)}` : '<span class="hint">None</span>')}
      ${fact('Site', b.siteUrl ? esc(b.siteUrl) + (b.verified === true ? ' <span class="badge badge-ok">Verified</span>' : b.verified === false ? ' <span class="badge badge-warn">Not verified</span>' : '') : '<span class="hint">—</span>')}
      ${fact('Last success', since(b.lastSuccess))}${fact('Last submission', since(b.lastSubmission))}</dl>
      ${b.lastError ? `<p class="notice notice-warn">${esc(b.lastError)}</p>` : ''}
      <details class="wm-perm"><summary>What access is asked for</summary><ul><li>A Bing Webmaster API key gives full API access to every site in that Bing account. This CMS uses it only for this site’s address.</li>
        <li>Make it in Bing Webmaster Tools → Settings → API access. Deleting it there stops it everywhere.</li></ul></details>`;
    if (s.can.connect) {
      const u = h(`<button class="btn ${b.configured ? '' : 'btn-primary'}">${b.configured ? 'Update key' : 'Add API key'}</button>`);
      u.onclick = async () => {
        const v = await formBox(b.configured ? 'Update the Bing API key' : 'Connect Bing Webmaster Tools', [{ name: 'key', label: 'Bing Webmaster API key', type: 'password', hint: 'Bing Webmaster Tools → Settings → API access → API key.' }], { ok: 'Save and test',
          onSave: v => { if (!v.key.trim()) throw new Error('Paste the API key first.'); return api('webmaster/bing/key', { method: 'POST', json: { key: v.key.trim() } }); } });
        if (!v) return;
        toast(v.message, v.ok ? 'ok' : 'error'); draw();
      };
      foot.append(u);
      if (b.configured) {
        const r = h('<button class="btn btn-ghost btn-danger">Disconnect</button>');
        r.onclick = async () => { if (await confirmBox('Disconnect Bing?', 'The saved key is deleted here. To stop it everywhere, delete it in Bing Webmaster Tools too. IndexNow keeps telling Bing about changes.', { ok: 'Disconnect', danger: true })) { try { await api('webmaster/bing/key', { method: 'POST', json: { remove: true } }); toast('Bing disconnected', 'ok'); draw(); } catch (err) { fail(err); } } };
        foot.append(r);
      }
    } else foot.append(h('<span class="hint">Only owners and admins connect accounts.</span>'));
    if (b.configured) testBtn('bing', foot);
    return c;
  }

  // ---------------------------------------------------------------- IndexNow
  function indexNowCard() {
    const n = s.indexnow;
    const [c, body, foot] = card('indexnow', 'IndexNow', n.enabled ? 'on' : 'off', 'Tells Bing, Yandex, Seznam, Naver and Yep when pages change.');
    body.innerHTML = `<dl class="wm-facts">${fact('Key', n.enabled ? `<code>${esc(n.key)}</code> <button class="link" data-copy>Copy</button>` : '<span class="hint">None</span>')}
      ${fact('Key file', n.enabled ? (n.keyFilePublished ? 'Published' : '<span class="badge badge-warn">Publish to put it live</span>') + (n.verified === true ? ' <span class="badge badge-ok">Verified on the live site</span>' : '') : '—')}
      ${fact('Sends to', esc(n.endpointHost))}${fact('Last success', since(n.lastSuccess))}${fact('Last submission', since(n.lastSubmission))}</dl>
      ${n.lastError ? `<p class="notice notice-warn">${esc(n.lastError)}</p>` : ''}
      <details class="wm-perm"><summary>What access is asked for</summary><ul><li>None. The key is public by design: it sits in a text file on the site to prove the pages are yours.</li><li>${esc(n.note)}</li></ul></details>`;
    body.querySelector('[data-copy]')?.addEventListener('click', () => copyText(n.key).then(() => toast('Key copied', 'ok')));
    if (s.can.connect) {
      const t = h(`<button class="btn ${n.enabled ? 'btn-ghost btn-danger' : 'btn-primary'}">${n.enabled ? 'Turn off' : 'Turn on'}</button>`);
      t.onclick = async () => {
        if (n.enabled && !await confirmBox('Turn off IndexNow?', 'Search engines will no longer be told about changes. The key file is removed at the next publish.', { ok: 'Turn off', danger: true })) return;
        try { await api('webmaster/indexnow/settings', { method: 'POST', json: { enabled: !n.enabled } }); toast(n.enabled ? 'IndexNow is off' : 'IndexNow is on. Publish to put the key file live.', 'ok'); draw(); } catch (err) { fail(err); }
      };
      foot.append(t);
    }
    if (n.enabled) testBtn('indexnow', foot);
    const more = h('<a class="btn btn-ghost" href="/admin/health/submit">Submit pages</a>');
    more.onclick = e => { e.preventDefault(); history.pushState(null, '', '/admin/health/submit'); dispatchEvent(new Event('cms:navigate')); };
    foot.append(more);
    return c;
  }

  // ---------------------------------------------------------------- Claude
  function claudeCard() {
    const a = s.ai;
    const [c, body, foot] = card('claude', 'Claude API', a.configured ? 'ready' : 'not_connected', 'Turns the measured findings into plain advice on Google insights.');
    body.innerHTML = `<dl class="wm-facts">${fact('Key', a.configured ? 'Saved in Settings' : '<span class="hint">None</span>')}${a.model ? fact('Model', `<code>${esc(a.model)}</code>`) : ''}</dl>
      <details class="wm-perm"><summary>What is sent</summary><ul><li>Only the findings on Google insights (addresses, numbers, Google’s own wording). Never keys, tokens or visitors’ data. Claude is used only when someone presses “Explain with Claude”.</li></ul></details>`;
    foot.append(h(`<a class="btn" href="/admin/settings">${a.configured ? 'Change the key' : 'Add the key'} in Settings</a>`));
    if (a.configured && s.can.ai) testBtn('ai', foot);
    return c;
  }

  // ---------------------------------------------------------------- what to set up
  function setupGuide() {
    const uri = s.google.redirectUri;
    const box = h(`<section class="card wm-setup"><div class="card__head"><h2>What to set up</h2></div><div class="card__body wm-steps">
      <ol>
        <li><strong>Google Cloud project.</strong> Use the project of the CMS’s Google sign-in client (Settings → Sign-in), or create one at <a href="https://console.cloud.google.com/" target="_blank" rel="noopener">console.cloud.google.com</a>.</li>
        <li><strong>Turn on two APIs</strong> in APIs &amp; Services → Library: <em>Google Search Console API</em> and <em>PageSpeed Insights API</em>.</li>
        <li><strong>OAuth consent screen</strong> (Google Auth Platform → Data access): add the scopes <code>…/auth/webmasters.readonly</code> and <code>…/auth/webmasters</code>. While the app is in testing, add the Google accounts that will connect as test users; for anyone else, publish the app (Google may review the sensitive scopes).</li>
        <li><strong>Authorised redirect URI</strong> on the OAuth client (Web application): <code>${esc(uri)}</code> <button class="link" data-copy-uri>Copy</button>. It is the same one Google sign-in uses.</li>
        <li><strong>Search Console.</strong> The Google account that connects must be an owner or full user of a verified property for this site’s domain.</li>
        <li><strong>PageSpeed key</strong> (optional): APIs &amp; Services → Credentials → Create API key, restricted to the PageSpeed Insights API.</li>
        <li><strong>Bing:</strong> in <a href="https://www.bing.com/webmasters" target="_blank" rel="noopener">Bing Webmaster Tools</a> → Settings → API access, make an API key and add it above.</li>
      </ol></div></section>`);
    box.querySelector('[data-copy-uri]').onclick = () => copyText(uri).then(() => toast('Redirect URI copied', 'ok'));
    return box;
  }
  void ICON;
  await draw();
}

export default { id: 'connections', label: 'Connections', view };
