// Many themes hide content until their own script shows it: sections that fade in on scroll, the pages of a
// one-page site, slides. Theme scripts never run in the admin (they would act as the signed-in person), so this
// shows that content in the editor and in thumbnails. It only marks the admin's copy of the page: the attribute
// is removed before anything is saved, and the live site keeps its own behaviour.
export const SHOWN = 'data-cms-shown';

const CSS = `
[${SHOWN}] { opacity: 1 !important; visibility: visible !important; transform: none !important;
  transition: none !important; animation: none !important; filter: none !important; clip-path: none !important; }
[${SHOWN}="block"] { display: block !important; }`;

const IGNORE = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'NOSCRIPT', 'LINK', 'META', 'HEAD', 'TITLE', 'CMS-UI', 'svg', 'SVG', 'DIALOG']);
const FLOATING = new Set(['absolute', 'fixed']);        // menus, dropdowns, pop-ups and drawers: the theme opens them on demand
const CONTENT_TAGS = /^(SECTION|ARTICLE|MAIN)$/;

// A hidden element that is real page content, not a menu or a pop-up: a section of the page with words or pictures.
function isContent(el) {
  const parent = el.parentElement;
  const atTop = parent && (parent.tagName === 'MAIN' || parent.tagName === 'BODY');
  if (!atTop && !CONTENT_TAGS.test(el.tagName)) return false;
  if (el.closest('header, footer, nav, [role=dialog], [aria-modal], [data-part]')) return false;
  return (el.textContent || '').trim().length > 40 || !!el.querySelector('h1, h2, h3, img, video, picture');
}

// Marks what the theme hides. Returns how many elements it showed. Safe to call again after the page changes.
export function revealHidden(doc) {
  if (!doc || !doc.body || !doc.defaultView) return 0;
  if (!doc.getElementById('cms-reveal')) {
    const style = doc.createElement('style');
    style.id = 'cms-reveal';
    style.textContent = CSS;
    (doc.head || doc.documentElement).append(style);
  }
  const win = doc.defaultView;
  let shown = 0;
  const visit = parent => {
    for (const el of parent.children) {
      if (IGNORE.has(el.tagName) || el.hasAttribute('hidden')) continue;
      const cs = win.getComputedStyle(el);
      const floating = FLOATING.has(cs.position);
      if (cs.display === 'none') {
        if (!el.hasAttribute(SHOWN) && !floating && isContent(el)) { el.setAttribute(SHOWN, 'block'); shown++; visit(el); }
        continue;
      }
      const invisible = parseFloat(cs.opacity) < 0.05 || cs.visibility === 'hidden';
      if (invisible && floating) continue;                // leave the theme's menus and pop-ups closed
      if (invisible && !el.hasAttribute(SHOWN)) { el.setAttribute(SHOWN, ''); shown++; }
      visit(el);
    }
  };
  visit(doc.body);
  return shown;
}

// Remove the marks from HTML taken out of the editor's view.
export const unmark = root => {
  for (const el of [root, ...root.querySelectorAll(`[${SHOWN}]`)]) if (el.nodeType === 1) el.removeAttribute(SHOWN);
  return root;
};
