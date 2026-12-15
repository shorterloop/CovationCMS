// Settings > General: "Show social links in the footer" (features/socialbar.py), beside the social media profiles.
// The preview follows the profile fields above as they are typed, before they are saved, on a light and a dark
// footer, so the row can be judged against both.
import { api, esc, h, toast, fail } from '../common.js';

const STYLES = [['round', 'Round outlines'], ['plain', 'Plain icons'], ['filled', 'Filled in your theme colour'], ['brand', 'Each network\'s own colour']];
const ALIGNS = [['center', 'Centred'], ['start', 'Left']];

export function socialFooterCard(socialBox) {
  const card = h(`<section class="card sb-card"><div class="card__head"><h2>Social links in the footer</h2></div><form class="card__body">
    <p class="hint sb-intro">When a page's footer has no social links of its own, a row of your profiles is added at its end. Footers that already link to your profiles, like your theme's icons or a footer from the library, are left as they are.</p>
    <label class="check sb-on"><input type="checkbox" name="on"> Show social links in the footer</label>
    <div class="fields-2 sb-fields"><div class="field"><label for="sb-style">Look</label><select class="input" id="sb-style" name="style">${STYLES.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join('')}</select></div>
      <div class="field"><label for="sb-align">Place</label><select class="input" id="sb-align" name="align">${ALIGNS.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join('')}</select></div></div>
    <div class="sb-preview" aria-label="Preview"><div class="sb-foot sb-foot--light"><span class="sb-foot__line"></span></div><div class="sb-foot sb-foot--dark"><span class="sb-foot__line"></span></div></div>
    <p class="hint sb-note" aria-live="polite"></p>
    <button class="btn btn-primary">Save</button></form>
    <style>
      .sb-card .sb-intro { margin-bottom: 14px; }
      .sb-card .sb-fields { margin-top: 14px; }
      .sb-card .sb-preview { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin-top: 6px; }
      .sb-card .sb-foot { border-radius: var(--radius); border: 1px solid var(--border); padding: 14px 0 0; display: grid; gap: 4px; min-height: 96px; align-content: start; }
      .sb-card .sb-foot--light { background: var(--sunken); color: var(--text); }
      .sb-card .sb-foot--dark { background: var(--text); color: var(--surface); border-color: var(--text); }
      .sb-card .sb-foot__line { display: block; height: 8px; width: 46%; margin: 0 18px; border-radius: var(--radius-sm); background: currentColor; opacity: .18; }
      .sb-card .sb-foot .cms-socialbar { padding: 12px 18px 16px; }
      .sb-card .sb-preview.is-off { opacity: .45; }
      .sb-card .sb-note { margin-top: 10px; }
      .sb-card form > .btn { margin-top: 16px; }
      .sb-card .sb-note:empty { display: none; }
    </style></section>`);
  const f = card.querySelector('form');
  const preview = card.querySelector('.sb-preview');
  const note = card.querySelector('.sb-note');
  const styleEl = document.createElement('style');
  card.append(styleEl);
  let info = null;

  // the profiles as they are in the fields above, saved or not
  const typed = () => {
    if (!info) return [];
    const form = socialBox && socialBox.querySelector('form');
    return Object.keys(info.labels).map(id => [id, form && form.elements[id] ? form.elements[id].value.trim() : ''])
      .filter(([, url]) => /^https:\/\/[^\s"<>]+$/.test(url));
  };
  const draw = () => {
    if (!info) return;
    const links = typed();
    const sample = !links.length;
    const list = sample ? ['linkedin', 'instagram', 'youtube'].map(id => [id, '#']) : links;
    const row = `<div class="cms-socialbar cms-socialbar--${esc(f.style.value)}${f.align.value === 'start' ? ' cms-socialbar--start' : ''}"><ul class="cms-socialbar__list" aria-label="${esc(info.site)} on social media">${
      list.map(([id, url]) => `<li><a class="cms-socialbar__a" href="${esc(url)}" data-net="${esc(id)}" aria-label="${esc(info.site)} on ${esc(info.labels[id])}" target="_blank" rel="noopener">${info.icons[id] || ''}</a></li>`).join('')}</ul></div>`;
    preview.querySelectorAll('.sb-foot').forEach(foot => {
      foot.querySelector('.cms-socialbar')?.remove();
      foot.insertAdjacentHTML('beforeend', row);
    });
    preview.classList.toggle('is-off', !f.on.checked);
    preview.querySelectorAll('a').forEach(a => a.addEventListener('click', e => { if (a.getAttribute('href') === '#') e.preventDefault(); }));
    note.textContent = sample ? 'No profiles yet: the preview shows three examples. Add your profiles above and save them, and the row appears on your footers.'
      : !f.on.checked ? 'Off: footers keep only the social links they have of their own.' : '';
  };
  api('socialbar/settings').then(s => {
    info = s;
    styleEl.textContent = s.css;
    f.on.checked = !!s.on;
    f.style.value = s.style;
    f.align.value = s.align;
    draw();
  }).catch(fail);
  f.addEventListener('change', draw);
  if (socialBox) socialBox.addEventListener('input', draw);
  f.onsubmit = async e => {
    e.preventDefault();
    try {
      info = { ...info, ...await api('socialbar/settings', { method: 'POST', json: { on: f.on.checked, style: f.style.value, align: f.align.value } }) };
      draw();
      toast('Saved. Publish to update the live site.', 'ok');
    } catch (err) { fail(err); }
  };
  return card;
}
