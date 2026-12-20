// Claude for any part of the admin. Other features import this:
//   import { askAI, aiStatus, aiDialog } from '/admin/ai.js';
//   const text = await askAI({ instruction: 'Shorten this', text: '…', mode: 'text' });
//   aiDialog({ title, mode: 'text'|'html'|'json', text, html, presets: [{label, instruction}], previewHead, onAccept(result) })
import { aboutHere, api, esc, h, modal, toast } from './common.js';

let statusPromise = null;
export function aiStatus(refresh = false) {
  if (!statusPromise || refresh) statusPromise = api('ai/status').catch(() => ({ configured: false, model: '', hint: 'AI is not available.' }));
  return statusPromise;
}

// task picks the Claude skills the server adds: 'design', 'seo', 'schema', 'blog', 'write' (rewrites: the seo skill), 'ping' (no skills).
export async function askAI({ instruction, text = '', html = '', mode = 'text', context = '', effort, task } = {}) {
  const res = await api('ai/complete', { method: 'POST', json: { ...aboutHere(), instruction, text, html, mode, context, effort, task } });
  return res.result;
}

export const TEXT_PRESETS = [
  { label: 'Rewrite', instruction: 'Rewrite this so it reads better. Keep the meaning and roughly the same length.' },
  { label: 'Shorten', instruction: 'Make this about half as long, keeping what matters most.' },
  { label: 'Expand', instruction: 'Make this fuller and more specific, about twice as long, without inventing facts.' },
  { label: 'Friendlier', instruction: 'Rewrite this in a warmer, friendlier tone.' },
  { label: 'More formal', instruction: 'Rewrite this in a more formal, professional tone.' },
  { label: 'Punchier', instruction: 'Rewrite this to be bolder and more direct, like a strong headline.' },
  { label: 'Fix grammar', instruction: 'Fix spelling, grammar and punctuation only. Change nothing else.' },
  { label: 'Simpler words', instruction: 'Rewrite this in plain, simple words a 12-year-old would understand.' },
  { label: 'Translate…', instruction: 'Translate this into ', ask: true },
];

// A dialog: say what to do (or pick a preset), see the result, then Accept, Try again or Cancel.
export function aiDialog({ title = 'Ask Claude', mode = 'text', text = '', html = '', context = '', presets = TEXT_PRESETS,
  placeholder = 'Say what to change, e.g. "make it shorter and more confident"', previewHead = '', previewBase = '/admin/preview/', onAccept, accept = 'Accept',
  instruction = '', autorun = false, effort, task }) {
  return new Promise(resolve => {
    const body = h(`<div class="ai-box">
      <div class="ai-setup notice notice-warn" hidden></div>
      <div class="ai-presets"></div>
      <div class="field" style="margin-top:10px"><label for="ai-ask">What should Claude do?</label>
        <textarea id="ai-ask" class="input ai-ask" rows="3" placeholder="${esc(placeholder)}"></textarea></div>
      <div class="ai-result" hidden><div class="ai-result__head"><strong>Suggestion</strong><span class="hint ai-model"></span></div><div class="ai-result__body"></div></div>
      <div class="ai-busy hint" hidden><span class="ai-spinner" aria-hidden="true"></span> Claude is writing…</div>
    </div>`);
    const ask = body.querySelector('.ai-ask'), resultBox = body.querySelector('.ai-result'), resultBody = body.querySelector('.ai-result__body');
    const busy = body.querySelector('.ai-busy');
    let result = null, accepted = false, lastInstruction = '';
    for (const p of presets) {
      const b = h(`<button type="button" class="btn btn-sm ai-chip">${esc(p.label)}</button>`);
      b.onclick = () => { ask.value = p.instruction; ask.focus(); if (!p.ask) run(); else ask.setSelectionRange(ask.value.length, ask.value.length); };
      body.querySelector('.ai-presets').append(b);
    }
    const m = modal({ title, body, size: mode === 'html' ? 'wide' : '', actions: [
      { label: 'Cancel' },
      { label: 'Try again', onClick: () => run(true).then(() => false) },
      { label: 'Generate', kind: '', onClick: () => run().then(() => false) },
      { label: accept, kind: 'primary', onClick: async () => {
        if (result == null) { toast('Generate a suggestion first', 'error'); return false; }
        const final = mode === 'text' ? resultBody.querySelector('textarea').value : result;
        if (onAccept) await onAccept(final);
        accepted = true; result = final;
      } },
    ] });
    const btns = [...m.el.querySelectorAll('.modal__foot .btn')];
    const [, againBtn, genBtn, okBtn] = btns;
    againBtn.hidden = true; okBtn.disabled = true;
    m.onClose = () => resolve(accepted ? result : null);
    ask.addEventListener('keydown', e => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); run(); } });
    ask.value = instruction;

    aiStatus().then(s => {
      if (s.configured) return;
      const n = body.querySelector('.ai-setup');
      n.hidden = false;
      n.innerHTML = `<strong>Claude isn’t set up yet.</strong> Add your Claude API key in Settings → Advanced → Keys and connections. <a class="btn btn-sm" href="/admin/settings/advanced" target="_blank" rel="noopener">Open Settings</a>`;
      genBtn.disabled = true;
    }).then(() => { if (autorun && !genBtn.disabled && ask.value.trim()) run(); });

    async function run(again = false) {
      if (!busy.hidden) return;
      const instruction = (again ? lastInstruction : ask.value).trim();
      if (!instruction) { ask.focus(); toast('Say what Claude should do', 'error'); return; }
      lastInstruction = instruction;
      busy.hidden = false; genBtn.disabled = againBtn.disabled = okBtn.disabled = true;
      try {
        const res = await api('ai/complete', { method: 'POST', json: { ...aboutHere(),
          instruction: again ? instruction + '\n\n(Give a different version from before.)' : instruction, text, html, mode, context, effort, task } });
        result = res.result;
        body.querySelector('.ai-model').textContent = res.model || '';
        resultBox.hidden = false;
        resultBody.innerHTML = '';
        if (mode === 'html') {
          const f = h('<iframe class="ai-preview" title="Suggestion preview" sandbox="allow-same-origin"></iframe>');
          f.srcdoc = `<!doctype html><html><head><meta charset="utf-8"><base href="${esc(previewBase)}">${previewHead}<style>body{margin:0}</style></head><body>${result}</body></html>`;
          f.addEventListener('load', () => { try { f.style.height = Math.min(Math.max(f.contentDocument.documentElement.scrollHeight, 160), 560) + 'px'; } catch (e) { /* ignore */ } });
          resultBody.append(f);
        } else if (mode === 'json') {
          resultBody.append(h(`<pre class="ai-json">${esc(result)}</pre>`));
        } else {
          const t = h('<textarea class="input ai-text" rows="6" aria-label="Suggestion (you can edit it)"></textarea>');
          t.value = result;
          resultBody.append(t);
        }
        againBtn.hidden = false; okBtn.disabled = false;
      } catch (err) {
        toast(err.message, 'error');
      } finally {
        busy.hidden = true; genBtn.disabled = false; againBtn.disabled = false;
      }
    }
  });
}
