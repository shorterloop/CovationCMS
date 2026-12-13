// The block library ("Our components" on /admin/blocks/library and the editor's Library tab).
// Each block: { id, name, category, cat (category id), description, size, html }.
// Blocks are plain HTML with lib-* classes (styles in library.css, behaviour in library.js); data-lib marks the root
// so a published page links /cms-library.css only where it is used. Their colours, fonts, buttons and fields come
// from the applied template first (the theme kit's --cms-* bridge and classes), then from Design.
import { HEROES } from './lib/heroes.js';
import { NAVS, MEGAS, MENUS } from './lib/navigation.js';
import { BUTTONS, TEXTBOXES, FIELDS } from './lib/controls.js';
import { SECTIONS } from './lib/sections.js';
import { VIDEOS, COLUMNS } from './lib/media.js';
import { SOCIALS } from './lib/social.js';
import { FOOTERS_MORE } from './lib/footers.js';

// The order the categories show in, with words that help people find them.
export const CATEGORIES = [
  { id: 'heroes', label: 'Heroes', icon: 'spark', blurb: 'The first section of a page: a headline, a line of text and a button.', words: 'hero banner intro top jumbotron landing masthead splash header image video' },
  { id: 'video', label: 'Video', icon: 'play', blurb: 'Background video with an overlay, a play button that opens the video, video beside text, and YouTube or Vimeo that loads only on click.', words: 'video film movie background youtube vimeo embed play overlay reel' },
  { id: 'navigation', label: 'Navigation bars', icon: 'menu', blurb: 'The bar at the top of every page with your logo and links. All of them work on phones and by keyboard.', words: 'nav navbar header menu top bar logo hamburger drawer sticky' },
  { id: 'mega-menus', label: 'Mega menus', icon: 'grid', blurb: 'Big menus that open panels of links, pictures and offers. Or build your own.', words: 'mega menu dropdown panel navigation header big menu' },
  { id: 'footers', label: 'Footers', icon: 'layers', blurb: 'The bottom of every page: link columns, sign-up, contact details, app badges and your social links. Every page: make one the site footer.', words: 'footer bottom links copyright social newsletter contact legal small print site footer mega dark app' },
  { id: 'social', label: 'Social', icon: 'share', blurb: 'Your social profiles as icons, named pills, a Follow us panel or cards, and share buttons for a page. The links come from Settings, General, Social media profiles.', words: 'social media icons follow us share facebook instagram linkedin youtube x twitter tiktok github profiles' },
  { id: 'menus', label: 'Menus', icon: 'list', blurb: 'Dropdowns, flyouts, tabs, breadcrumbs, page numbers and side menus.', words: 'dropdown flyout tabs breadcrumb pagination side menu sidebar toc steps' },
  { id: 'buttons', label: 'Buttons', icon: 'bolt', blurb: 'Buttons in every shape and size. They take your theme\'s own button style first.', words: 'button cta link pill icon store badge social sign in share loading' },
  { id: 'text-boxes', label: 'Text boxes', icon: 'file', blurb: 'Boxes that make words stand out: notes, warnings, quotes and summaries.', words: 'callout alert note quote pull quote highlight tip summary info warning box' },
  { id: 'form-fields', label: 'Form fields', icon: 'edit', blurb: 'Fields, search boxes, checkboxes and switches. They take your theme\'s field style first.', words: 'input field form text search checkbox radio select switch toggle textarea newsletter sign in' },
  { id: 'features', label: 'Features', icon: 'layers', blurb: 'Show what you offer: icons, pictures, tabs and lists.', words: 'features benefits services icons grid' },
  { id: 'social-proof', label: 'Social proof', icon: 'star', blurb: 'Numbers, logos, reviews and quotes that build trust.', words: 'testimonial review quote logos stats numbers rating press' },
  { id: 'pricing', label: 'Pricing', icon: 'tag', blurb: 'Plans, prices and price lists.', words: 'pricing plans price table monthly yearly cost' },
  { id: 'faq', label: 'FAQ', icon: 'info', blurb: 'Questions and answers that fold open.', words: 'faq questions answers accordion help' },
  { id: 'calls-to-action', label: 'Calls to action', icon: 'target', blurb: 'Bands and cards that ask the reader to do one thing.', words: 'cta call to action signup newsletter banner app download' },
  { id: 'contact', label: 'Contact', icon: 'mail', blurb: 'Forms, addresses, opening hours and ways to get in touch.', words: 'contact form address map phone email hours booking' },
  { id: 'team', label: 'Team and process', icon: 'users', blurb: 'The people, the steps and the story.', words: 'team people staff about steps process timeline history careers jobs' },
  { id: 'blog', label: 'Blog and articles', icon: 'book', blurb: 'Article cards, lists and topics.', words: 'blog posts articles news cards changelog' },
  { id: 'tables', label: 'Tables', icon: 'grid', blurb: 'Compare plans or list specifications.', words: 'table comparison compare spec specifications versus' },
  { id: 'notices', label: 'Banners and notices', icon: 'bell', blurb: 'Announcement bars, offers, cookie notices and alerts.', words: 'announcement bar notice cookie banner promo alert maintenance' },
  { id: 'pages', label: 'Pages and states', icon: 'file', blurb: 'Not found, coming soon, thank you and empty pages.', words: '404 not found coming soon thank you empty maintenance error' },
  { id: 'columns', label: 'Columns', icon: 'grid', blurb: 'One, two, three or four columns, each a drop area for text, pictures and buttons. Two columns can be equal, 60/40, 40/60 or 70/30.', words: 'columns column one two three four split 50 60 40 70 30 layout grid side by side' },
  { id: 'layouts', label: 'Layouts', icon: 'layers', blurb: 'Sidebars, bento grids and alternating picture rows. For plain columns, see Columns.', words: 'layout grid sidebar bento alternating rows columns' },
  { id: 'dividers', label: 'Dividers and backdrops', icon: 'minus', blurb: 'Waves, lines, space and patterned backgrounds.', words: 'divider wave line space separator backdrop background pattern' },
];
const BY_LABEL = {
  Heroes: 'heroes', 'Navigation bars': 'navigation', 'Mega menus': 'mega-menus', Menus: 'menus', Buttons: 'buttons', 'Text boxes': 'text-boxes',
  'Form fields': 'form-fields', Features: 'features', 'Social proof': 'social-proof', Pricing: 'pricing', FAQ: 'faq', 'Calls to action': 'calls-to-action',
  Contact: 'contact', 'Team and process': 'team', 'Blog and articles': 'blog', Tables: 'tables', 'Banners and notices': 'notices', Footers: 'footers',
  'Pages and states': 'pages', Layouts: 'layouts', 'Dividers and backdrops': 'dividers', Video: 'video', Columns: 'columns', Social: 'social',
};
const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const ORDER = CATEGORIES.map(c => c.id);

export const BLOCKS = [...HEROES, ...NAVS, ...MEGAS, ...MENUS, ...BUTTONS, ...TEXTBOXES, ...FIELDS, ...SECTIONS, ...VIDEOS, ...COLUMNS, ...FOOTERS_MORE, ...SOCIALS.map(b => ({ ...b, category: 'Social' }))]
  .map(b => { const cat = BY_LABEL[b.category] || 'layouts'; return { size: 'section', ...b, cat, id: `${cat}/${slug(b.name)}` }; })
  .sort((a, b) => ORDER.indexOf(a.cat) - ORDER.indexOf(b.cat));

export const blockById = id => BLOCKS.find(b => b.id === id) || null;

// Search: every word must appear in the name, description, category or its keywords.
export function searchBlocks(q, list = BLOCKS) {
  const words = String(q || '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return list;
  const cats = Object.fromEntries(CATEGORIES.map(c => [c.id, `${c.label} ${c.words}`.toLowerCase()]));
  return list.filter(b => { const hay = `${b.name} ${b.description} ${cats[b.cat] || ''}`.toLowerCase(); return words.every(w => hay.includes(w)); });
}

// "Change layout" on a library block: the grid classes it can switch between.
export const LAYOUTS = [
  { id: '1', label: 'One column', cls: 'lib-grid--1' },
  { id: '2', label: 'Two columns', cls: 'lib-grid--2' },
  { id: '3', label: 'Three columns', cls: 'lib-grid--3' },
  { id: '4', label: 'Four columns', cls: 'lib-grid--4' },
  { id: '21', label: 'Wide and narrow', cls: 'lib-grid--21' },
  { id: '12', label: 'Narrow and wide', cls: 'lib-grid--12' },
];
