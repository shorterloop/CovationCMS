// Claude in the editor: rewrite or redesign the selected part, write a new section from a description,
// and write the page's search title and description. Every result is shown first: Accept, Try again or Cancel.
import { aiDialog, aiStatus } from '../ai.js';
import { openRedesign } from './ai-redesign.js';

const SPARK = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="vertical-align:-2px;margin-right:4px"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/></svg>';

// What Claude may use to build sections that look right without new CSS: the block library's classes.
export const LIBRARY_GUIDE = `You may use the site's block library classes (already styled, they follow the site's Design settings):
section root: <section class="lib-section" data-lib="section"> (data-lib="hero" for a hero), inner <div class="lib-wrap">.
Tone on the section root: data-lib-tone="tint|dark|brand". Backdrop: data-lib-bg="gradient|mesh|dots|grid|blobs|split".
Text: lib-eyebrow, lib-h1, lib-h2, lib-h3, lib-lede, lib-text, lib-small, lib-center (centres a block), lib-head (title block over a grid).
Buttons: <div class="lib-actions"><a class="lib-btn lib-btn--primary">…</a><a class="lib-btn lib-btn--outline">…</a></div>; also lib-btn--secondary, --ghost, --gradient, --pill, --lg, --sm.
Grids: lib-grid plus one of lib-grid--2, --3, --4, --21 (wide+narrow), --12 (narrow+wide), --sidebar; add lib-grid--center to centre vertically, lib-grid--reverse to swap sides. Bento: lib-bento.
Cards: lib-card (lib-card--plain, lib-card--raised), icon box lib-icon, tick list ul.lib-checks, tag lib-tag, stats lib-stats > lib-stat (strong + span), quote figure lib-quote, person lib-person.
Pictures: <div class="lib-media"><img src="…" alt="…"></div>. Use only pictures already in the page, or leave a short alt text and src="" out.
Links to other pages are site paths without .html: /pricing, /contact, /about.`;

export default function setup(api) {
  const { h, esc, toast } = api.ui;
  const head = () => `${api.stylesHead}<link rel="stylesheet" href="/admin/design/library.css">${(api.doc && api.doc.getElementById('cms-view-design')) ? `<style>${api.doc.getElementById('cms-view-design').textContent}</style>` : ''}`;
  const pageContext = () => {
    const title = (api.src.title || '').trim();
    const lang = api.src.documentElement.lang || '';
    const desc = (api.src.querySelector('meta[name="description"]') || {}).content || '';
    return `Page: ${api.page}${title ? `\nPage title: ${title}` : ''}${desc ? `\nPage description: ${desc}` : ''}${lang ? `\nLanguage: ${lang} (write in this language)` : ''}`;
  };
  const words = el => (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();

  // ---- the selected part: "Change with Claude" (ai-redesign.js), the one place for AI changes to a part
  const improve = (el, scope) => openRedesign(api, el, { guide: LIBRARY_GUIDE, scope }).catch(err => toast(err.message, 'error'));
  api.addToolbarButton({ id: 'ai', label: 'AI', html: SPARK + 'AI', title: 'Change this with Claude: new designs, new angles, better words', when: el => !!el && api.can('ai.use'), onClick: el => improve(el) });
  api.addMoreItem({ label: 'Redesign the whole page with Claude…', when: () => api.can('ai.use'), onClick: el => improve(el || api.contentRoot().firstElementChild, 'page') });

  // ---- a new section from a description (Add panel)
  const IDEAS = ['A hero for a yoga studio with a booking button', 'Three pricing plans with a highlighted middle plan', 'FAQ with five questions about delivery and returns',
    'Team section with four people', 'A testimonial with a big quote', 'Feature grid: six features with icons', 'Contact section: address, hours and a map link', 'A dark call to action band'];
  api.addAddTab({ id: 'ai', label: 'Write with AI', render: body => {
    body.innerHTML = '';
    if (!api.can('ai.use')) { body.append(h('<p class="hint">Your role cannot use AI. Ask an owner to give you the AI permission.</p>')); return; }
    const form = h(`<form class="ai-add"><div class="field"><label for="aiAddText">Describe the section</label>
      <textarea id="aiAddText" class="input" rows="4" placeholder="e.g. A section about our three services for small businesses, each with an icon, a short line and a link"></textarea></div>
      <div class="ai-presets"></div>
      <label class="check"><input type="checkbox" checked data-words> Use the words already on this page where they fit</label>
      <div class="row" style="margin-top:10px"><button class="btn btn-primary">${SPARK}Write it</button><span class="hint ai-add__where"></span></div>
      <p class="hint ai-add__setup" hidden></p></form>`);
    const ideas = form.querySelector('.ai-presets');
    for (const idea of IDEAS) {
      const b = h(`<button type="button" class="btn btn-sm ai-chip">${esc(idea)}</button>`);
      b.onclick = () => { form.querySelector('textarea').value = idea; form.querySelector('textarea').focus(); };
      ideas.append(b);
    }
    form.querySelector('.ai-add__where').textContent = api.selected ? `Goes after: ${api.nameOf(api.blockOf(api.selected) || api.selected)}` : 'Goes at the end of the page';
    aiStatus().then(s => {
      if (s.configured) return;
      const n = form.querySelector('.ai-add__setup');
      n.hidden = false;
      n.innerHTML = `<strong>Claude isn’t set up yet.</strong> Add your Claude API key in Settings → Advanced → Keys and connections. <a class="btn btn-sm" href="/admin/settings/advanced" target="_blank" rel="noopener">Open Settings</a>`;
      form.querySelector('.btn-primary').disabled = true;
    });
    form.onsubmit = e => {
      e.preventDefault();
      const want = form.querySelector('textarea').value.trim();
      if (!want) { toast('Describe the section first', 'error'); return; }
      const pageWords = form.querySelector('[data-words]').checked ? words(api.src.body).slice(0, 6000) : '';
      aiDialog({
        title: 'New section', mode: 'html', task: 'design', html: '', presets: [], instruction: `Write one new section for this page: ${want}`, autorun: true,
        text: pageWords,
        context: `${pageContext()}\nReturn exactly one <section> element.${pageWords ? '\nThe <text> is the words already on the page: take facts, names and tone from it, do not copy whole paragraphs.' : ''}\n\n${LIBRARY_GUIDE}`,
        previewHead: head(), previewBase: api.prefix, accept: 'Add to page',
        onAccept: html => { api.insertHTML(html); toast('Added', 'ok'); },
      });
    };
    body.append(form);
  } });

  // ---- search title and description (SEO panel)
  const seo = document.getElementById('seoFields');
  if (seo && api.can('ai.use')) {
    const field = label => [...seo.querySelectorAll('.field')].find(f => (f.querySelector('label span') || {}).textContent === label);
    const box = h(`<div class="ai-seo"><button type="button" class="btn btn-sm">${SPARK}Write title and description with AI</button><span class="hint">Claude reads the page and suggests both.</span></div>`);
    box.querySelector('button').onclick = () => {
      aiDialog({
        title: 'Search title and description', mode: 'json', task: 'seo', presets: [],
        instruction: 'Write the search result title (50 to 60 characters, the main topic first, then the site or brand name after a separator if it fits) and the meta description (120 to 155 characters, specific, with a reason to click) for this page. Return {"title": "...", "description": "..."}.',
        autorun: true, text: words(api.src.body).slice(0, 12000), context: pageContext(), accept: 'Use both',
        onAccept: json => {
          let v; try { v = JSON.parse(json); } catch (e) { throw new Error('Claude did not return a title and description. Try again.'); }
          for (const [label, value] of [['Title', v.title], ['Description', v.description]]) {
            const f = field(label), input = f && f.querySelector('input, textarea');
            if (input && typeof value === 'string' && value.trim()) { input.value = value.trim(); input.dispatchEvent(new Event('input', { bubbles: true })); }
          }
          toast('Title and description filled in. Save to keep them.', 'ok');
        },
      });
    };
    seo.before(box);
  }
}
