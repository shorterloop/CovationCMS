// AI: whether Claude is set up, where to add the key, and a quick test. Keys are never shown here.
import { api, esc, h, fail } from '../common.js';
import { aiStatus, askAI } from '../ai.js';

const ICON = '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>';

async function view(main, ctx) {
  const { header, can } = ctx;
  header(main, 'AI', 'Claude helps write and redesign pages: select a part in the editor and press AI, or use Write with AI in Add.');
  const s = await aiStatus(true);
  const card = h(`<section class="card"><div class="card__head"><h2>Claude</h2>
      <span class="badge ${s.configured ? 'badge-ok' : 'badge-warn'} row-end">${s.configured ? 'Ready' : 'Not set up'}</span></div>
    <div class="card__body ai-status"></div></section>`);
  const body = card.querySelector('.ai-status');
  if (s.configured) {
    body.append(h(`<dl class="ai-facts"><dt>Model</dt><dd><code>${esc(s.model)}</code></dd><dt>Key</dt><dd>Saved. It is never shown in the admin.</dd></dl>`));
  } else {
    body.append(h(`<p>${esc(s.hint || 'Add an Anthropic API key to use AI.')}</p>`));
  }
  body.append(h(`<p class="hint">${s.configured ? 'Change the key or the model' : 'Add the key'} in ${can('settings.manage') ? '<a href="/admin/settings/advanced">Settings → Advanced → Keys and connections</a>' : 'Settings › Advanced (ask an owner)'}.
    Each person can make up to 12 requests a minute and 400 a day.</p>`));
  if (s.configured && can('ai.use')) {
    const test = h('<div class="row ai-test"><button class="btn">Test the connection</button><span class="hint" aria-live="polite"></span></div>');
    const btn = test.querySelector('button');
    btn.onclick = async () => {
      const out = test.querySelector('.hint');
      btn.disabled = true; out.textContent = 'Asking Claude…'; out.classList.remove('error');
      try {
        const t0 = performance.now();
        const r = await askAI({ instruction: 'Reply with the single word: ready', mode: 'text', task: 'ping' });
        out.textContent = `Claude answered "${r.trim().slice(0, 40)}" in ${((performance.now() - t0) / 1000).toFixed(1)} s.`;
      } catch (err) { out.textContent = err.message; out.classList.add('error'); }
      finally { btn.disabled = false; }
    };
    body.append(test);
  }
  main.append(card);
  main.append(h(`<section class="card"><div class="card__head"><h2>Where AI is in the admin</h2></div><div class="card__body"><ul class="ai-where">
    <li><strong>Editor, AI on a selected part:</strong> rewrite, shorten, expand, change the tone, fix grammar, translate, or redesign the layout (two columns, cards, centred, dark band).</li>
    <li><strong>Editor, Add → Write with AI:</strong> describe a section and Claude writes it with the block library's styles.</li>
    <li><strong>Editor, SEO:</strong> a search title and description written from the page.</li>
    </ul><p class="hint">You always see the suggestion first and choose Use this, Try again or Cancel. Undo works as usual.</p></div></section>`));
  void api; void fail;
}

export default [{ id: 'ai', label: 'AI', icon: ICON, group: 'Site', order: 16, perm: 'site.view', view }];
