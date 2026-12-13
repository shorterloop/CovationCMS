// Spelling and grammar: the settings controls and the list of problems, shared by the editor panel and the
// "Spelling and grammar" screen. Plain DOM; the admin's .btn / .input / .check styles apply.
import { DIALECTS, grammarSettings, setGrammarSettings, onGrammarSettings, grammarLabel } from './index.js';

const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const el = html => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
// "SpellCheck" -> "Spell check"
export const ruleName = r => r.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/([A-Z])([A-Z][a-z])/g, '$1 $2').toLowerCase().replace(/^./, c => c.toUpperCase());

// On/off, English variant, your dictionary, checks turned off, ignored problems.
export function settingsBox({ compact = false } = {}) {
  const box = el('<div class="cms-gr-settings"></div>');
  const draw = () => {
    const s = grammarSettings();
    box.innerHTML = `
      <label class="check"><input type="checkbox" data-on${s.on ? ' checked' : ''}> Check spelling and grammar as I write</label>
      <div class="field cms-gr-settings__lang"><label for="gr-lang">English variant</label>
        <select class="input" id="gr-lang" data-lang>${DIALECTS.map(([v, l]) => `<option value="${v}"${v === s.lang ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select></div>
      <div><strong>Your dictionary</strong>
        <div class="cms-gr-chips">${s.words.length ? s.words.map(w => `<span class="cms-gr-chip">${esc(w)}<button data-word="${esc(w)}" aria-label="Remove ${esc(w)}" title="Remove">✕</button></span>`).join('') : '<span class="hint">No words yet. Use “Add to dictionary” on a word that is spelled right.</span>'}</div></div>
      <div><strong>Checks turned off</strong>
        <div class="cms-gr-chips">${s.rulesOff.length ? s.rulesOff.map(r => `<span class="cms-gr-chip">${esc(ruleName(r))}<button data-rule="${esc(r)}" aria-label="Turn ${esc(ruleName(r))} back on" title="Turn back on">✕</button></span>`).join('') : '<span class="hint">None.</span>'}</div></div>
      ${s.ignored.length ? `<div><button class="btn btn-sm" data-unignore>Show ${s.ignored.length} ignored problem${s.ignored.length === 1 ? '' : 's'} again</button></div>` : ''}
      ${compact ? '' : '<p class="hint">Checked in your browser by Harper, an open-source checker. Your writing is never sent anywhere. English only. These settings are yours and kept in this browser.</p>'}`;
  };
  box.addEventListener('change', e => {
    if (e.target.matches('[data-on]')) setGrammarSettings({ on: e.target.checked });
    if (e.target.matches('[data-lang]')) setGrammarSettings({ lang: e.target.value });
  });
  box.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    const s = grammarSettings();
    if (b.dataset.word != null) setGrammarSettings({ words: s.words.filter(w => w !== b.dataset.word) });
    if (b.dataset.rule != null) setGrammarSettings({ rulesOff: s.rulesOff.filter(r => r !== b.dataset.rule) });
    if (b.hasAttribute('data-unignore')) setGrammarSettings({ ignored: [] });
  });
  draw();
  const off = onGrammarSettings(() => { if (!box.isConnected) { off(); return; } if (!box.contains(document.activeElement)) draw(); });
  return box;
}

// The problems an attachment found, with fixes, jump to, ignore and AI.
export function issueList(att, { ai = false, limit = 200 } = {}) {
  const items = att.issues();
  const list = el('<ul class="cms-gr-list"></ul>');
  items.slice(0, limit).forEach((item, i) => {
    const x = item.issue;
    const a = Math.max(0, x.start - 40), b = Math.min(item.text.length, x.end + 40);
    const ctx = `${a > 0 ? '…' : ''}${esc(item.text.slice(a, x.start))}<mark>${esc(item.text.slice(x.start, x.end) || ' ')}</mark>${esc(item.text.slice(x.end, b))}${b < item.text.length ? '…' : ''}`;
    const fixes = x.suggestions.slice(0, 3);
    list.append(el(`<li class="cms-gr-item cms-gr-item--${x.category}" data-i="${i}">
      <div class="cms-gr-item__head"><span class="cms-gr-dot cms-gr-dot--${x.category}"></span>${esc(grammarLabel(x.category))}</div>
      <p class="cms-gr-item__ctx">${ctx.replace(/\n/g, ' ')}</p>
      <p class="cms-gr-item__msg">${esc(x.message.replace(/`([^`]*)`/g, '“$1”'))}</p>
      <div class="cms-gr-item__acts">
        ${fixes.map((s, k) => `<button class="cms-gr-fix" data-fix="${k}">${esc(s.kind === 1 ? 'Remove' : s.kind === 2 ? `Add “${s.text}”` : s.text || 'Remove')}</button>`).join('')}
        <button class="cms-gr-link" data-go>Go to</button>
        <button class="cms-gr-link" data-ignore>Ignore</button>
        ${ai ? '<button class="cms-gr-link cms-gr-link--ai" data-ai>Improve with AI</button>' : ''}
      </div></li>`));
  });
  list.addEventListener('click', e => {
    const btn = e.target.closest('button');
    const li = e.target.closest('[data-i]');
    if (!btn || !li) return;
    const item = items[Number(li.dataset.i)];
    if (btn.dataset.fix != null) att.apply(item, item.issue.suggestions[Number(btn.dataset.fix)]);
    else if (btn.hasAttribute('data-go')) att.reveal(item);
    else if (btn.hasAttribute('data-ignore')) att.ignore(item);
    else if (btn.hasAttribute('data-ai')) att.reveal(item, { ai: true });
  });
  return { list, count: items.length, shown: Math.min(items.length, limit) };
}
