// Video and columns. Videos never play on their own for people who ask for less motion, and an embedded player
// (YouTube, Vimeo) loads nothing from that site until the reader presses play. Columns are drop areas: select one
// in the editor and add text, pictures or buttons into it; the Columns button changes the count or the split.
import { img, IMG, btns, head, checks, ico } from './kit.js';

const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z" fill="currentColor"/></svg>';
const PAUSE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5h3v14H8zM13 5h3v14h-3z" fill="currentColor"/></svg>';

// Where a video comes from, for the words under a click-to-load player.
export function videoSource(url) {
  const u = String(url || '');
  if (/youtu\.?be/i.test(u)) return 'YouTube';
  if (/vimeo\.com/i.test(u)) return 'Vimeo';
  return '';
}

// A poster with a play button. Pressing it swaps in the player (library.js); without scripts the link opens the video.
export function vplayer({ url = '', title = 'Watch the video', ratio = '16/9', poster = '', note = true } = {}) {
  const from = videoSource(url);
  const pic = poster ? `<img src="${esc(poster)}" alt="" loading="lazy" decoding="async">` : img(1280, 720);
  const words = note && from ? `<p class="lib-vplayer__note">Plays from ${from}. Nothing loads from ${from} until you press play.</p>` : '';
  return `<div class="lib-vplayer lib-ratio" style="--ratio:${esc(ratio)}" data-lib-video="${esc(url)}" data-lib-js>${pic}<a class="lib-vplayer__play" href="${esc(url || '#')}" aria-label="Play the video: ${esc(title)}"><span class="lib-vplayer__btn">${PLAY}</span></a>${words}</div>`;
}

// A section with a video filling the back and an overlay that keeps the words readable.
// overlay: dark | gradient | brand | solid; strength: 0-90 (each overlay has a floor that keeps the contrast).
export function videoBackground(inner, { overlay = 'dark', strength = 55, src = '', poster = '', height = '', align = 'center', kind = 'video', cls = '' } = {}) {
  const style = [`--lib-ov:${Math.max(0, Math.min(90, Number(strength) || 0))}%`, height ? `--lib-vh:${esc(height)}` : ''].filter(Boolean).join(';');
  return `<section class="lib-section lib-vbg lib-vbg--${align === 'left' ? 'left' : 'center'}${cls ? ' ' + cls : ''}" data-lib="${kind}" data-lib-overlay="${esc(overlay)}" style="${style}" data-lib-js>
  <div class="lib-vbg__media"><video muted loop playsinline preload="none" poster="${esc(poster || IMG(1600, 900, false))}" data-lib-autoplay${src ? ` src="${esc(src)}"` : ''}></video></div>
  <div class="lib-wrap lib-vbg__body">
${inner}
  </div>
  <button class="lib-vbg__toggle" type="button" data-lib-vtoggle aria-label="Pause the background video" hidden>${PAUSE}</button>
</section>`;
}

const words = (title, lede, actions = btns('Get started', 'Watch the film'), eyebrow = '') =>
  `<div class="lib-vbg__text">${eyebrow ? `<span class="lib-eyebrow">${eyebrow}</span>` : ''}<h2 class="lib-h2">${title}</h2>${lede ? `<p class="lib-lede">${lede}</p>` : ''}${actions}</div>`;
const sec = (inner, kind = 'video', tone = '') => `<section class="lib-section" data-lib="${kind}"${tone ? ` data-lib-tone="${tone}"` : ''}>\n  <div class="lib-wrap">\n${inner}\n  </div>\n</section>`;

export const VIDEOS = [
  { category: 'Video', name: 'Background video, dark overlay', description: 'A looping video behind the words, darkened so white text stays readable. Change it with Change video.',
    html: videoBackground(words('Made slowly, by hand', 'A short, quiet loop behind your headline. It never plays for people who ask their device for less motion.', undefined, 'Our workshop'), { overlay: 'dark', strength: 55 }) },
  { category: 'Video', name: 'Background video, gradient overlay', description: 'Your brand colour fading into dark over the video, words on the left.',
    html: videoBackground(words('See the season in motion', 'New arrivals every Friday. Film, photos and the story behind each piece.', btns('Shop the edit', 'Our story')), { overlay: 'gradient', strength: 60, align: 'left' }) },
  { category: 'Video', name: 'Background video, brand tint', description: 'The video washed in your brand colour, for a bold band.',
    html: videoBackground(words('Join 4,000 people on the next run', 'Every Sunday at nine. All paces welcome.', btns('Save my place', '')), { overlay: 'brand', strength: 72 }) },
  { category: 'Video', name: 'Background video, light wash', description: 'A soft wash of the page colour over the video, with dark text.',
    html: videoBackground(words('Calm software for busy teams', 'Everything your team needs in one quiet place.', btns('Start free', 'Book a demo')), { overlay: 'solid', strength: 78 }) },
  { category: 'Video', name: 'Video with a play button', description: 'A poster with a large play button. The video plays in place when pressed.',
    html: sec(`${head('Tour', 'See how it works in two minutes', 'A short tour of the three things our customers use every day.')}<div class="lib-narrow-video">${vplayer({ title: 'A two-minute tour' })}</div>`) },
  { category: 'Video', name: 'Video beside text', description: 'Words and a button on one side, a video on the other. Stacks on phones.',
    html: sec(`<div class="lib-grid lib-grid--2 lib-grid--center lib-grid--wide-gap"><div><span class="lib-eyebrow">Customer story</span><h2 class="lib-h2">How Fernhill cut planning time in half</h2><p class="lib-lede">Their team of twelve moved off spreadsheets in a week. Hear it from them.</p>${checks(['Set up in an afternoon', 'Everyone sees the same plan', 'Weekly reports write themselves'])}<div class="lib-actions lib-mt">${'<a class="lib-btn lib-btn--primary" href="/customers">Read the story</a>'}</div></div>${vplayer({ title: 'Fernhill customer story' })}</div>`) },
  { category: 'Video', name: 'YouTube video, loads on click', description: 'A YouTube video behind a poster. Nothing loads from YouTube until the reader presses play.',
    html: sec(`${head('Watch', 'Our launch keynote', '')}<div class="lib-narrow-video">${vplayer({ url: 'https://www.youtube.com/watch?v=aqz-KE-bpKQ', title: 'Our launch keynote' })}</div>`) },
  { category: 'Video', name: 'Vimeo video, loads on click', description: 'A Vimeo video behind a poster, loaded only when the reader presses play.',
    html: sec(`<div class="lib-narrow-video">${vplayer({ url: 'https://vimeo.com/1084537', title: 'Studio film' })}</div>`) },
  { category: 'Video', name: 'Three short videos', description: 'Three click-to-play videos with a title each.',
    html: sec(`${head('Guides', 'Learn the basics', 'Three short videos, two minutes each.')}<div class="lib-grid lib-grid--3">${['Set up your first project', 'Invite your team', 'Share a plan'].map(t => `<div class="lib-stack">${vplayer({ title: t })}<h3 class="lib-h3">${t}</h3></div>`).join('')}</div>`) },
];

// ---- columns
const START = [
  ['Start here', 'Write what this column is about. Select it to add a picture, a button or more text.'],
  ['Then this', 'Each column is its own drop area. Use Columns in the editor to change how many there are.'],
  ['And this', 'Columns sit side by side on wide screens and stack one under another on phones.'],
  ['One more', 'Keep the columns about the same length so the row looks even.'],
];
const colHtml = ([t, d], extra = '') => `<div class="lib-col" data-lib-drop>${extra}<h3 class="lib-h3">${t}</h3><p class="lib-text">${d}</p></div>`;
export const SPLITS = { 1: [''], 2: ['50-50', '60-40', '40-60', '70-30', '30-70'], 3: ['equal'], 4: ['equal'] };
export const SPLIT_LABELS = { '': 'One column', '50-50': 'Two columns, equal', '60-40': 'Two columns, 60 and 40', '40-60': 'Two columns, 40 and 60', '70-30': 'Two columns, 70 and 30', '30-70': 'Two columns, 30 and 70', equal: 'Equal' };
export function columnsHtml(n, split = '', inner = null) {
  const cols = inner || START.slice(0, n).map((c, i) => colHtml(c, n <= 2 && i === 0 && split ? '' : ''));
  const sp = n === 2 ? (split || '50-50') : '';
  return `<div class="lib-cols" data-lib-cols="${n}"${sp ? ` data-lib-split="${sp}"` : ''}>${cols.join('')}</div>`;
}
const colsSection = (n, split, cols, headHtml = '') => sec(`${headHtml}${columnsHtml(n, split, cols)}`, 'columns');

export const COLUMNS = [
  { category: 'Columns', name: 'One column', description: 'A single readable column of text, centred.',
    html: colsSection(1, '', [`<div class="lib-col lib-col--read" data-lib-drop><h2 class="lib-h2">A heading for this part</h2><p class="lib-lede">An opening line that sets up what follows.</p><p class="lib-text">Write as much as you need here. Lines stay at a comfortable length for reading on every screen, and the column grows with your words.</p></div>`]) },
  { category: 'Columns', name: 'Two columns, equal', description: 'Two columns of the same width.',
    html: colsSection(2, '50-50', START.slice(0, 2).map(c => colHtml(c))) },
  { category: 'Columns', name: 'Two columns, 60 and 40', description: 'A wider main column and a narrower one beside it.',
    html: colsSection(2, '60-40', [colHtml(['The main story', 'The wider column holds the main words. Select it to add a picture or a button.'], ''), `<div class="lib-col" data-lib-drop><div class="lib-card"><h3 class="lib-h3">At a glance</h3>${checks(['Opens 9 to 5', 'Free parking', 'Step-free entrance'])}</div></div>`]) },
  { category: 'Columns', name: 'Two columns, 40 and 60', description: 'A narrow column first, then a wider one.',
    html: colsSection(2, '40-60', [`<div class="lib-col" data-lib-drop><span class="lib-eyebrow">About us</span><h2 class="lib-h2">Small team, long view</h2></div>`, colHtml(['', 'We have been building this since 2014. The wider column holds the detail: what you do, for whom and why it matters to them.']).replace('<h3 class="lib-h3"></h3>', '')]) },
  { category: 'Columns', name: 'Two columns, 70 and 30', description: 'Content and a narrow side column for notes or links.',
    html: colsSection(2, '70-30', [colHtml(['Main content', 'The wide column takes most of the row: an article, a description or a form.']), `<div class="lib-col" data-lib-drop><h3 class="lib-h3">Related</h3><ul class="lib-links"><li><a href="/guides">Guides</a></li><li><a href="/pricing">Pricing</a></li><li><a href="/contact">Contact</a></li></ul></div>`]) },
  { category: 'Columns', name: 'Picture and text, 50 and 50', description: 'A picture in one column, words in the other.',
    html: colsSection(2, '50-50', [`<div class="lib-col" data-lib-drop><div class="lib-media lib-ratio" style="--ratio:4/3">${img(800, 600)}</div></div>`, `<div class="lib-col lib-col--center" data-lib-drop><h2 class="lib-h2">Words beside a picture</h2><p class="lib-text">Say what the picture shows and why it matters. Then one clear next step.</p>${btns('Find out more', '')}</div>`]) },
  { category: 'Columns', name: 'Three columns', description: 'Three equal columns with a heading and text each.',
    html: colsSection(3, '', START.slice(0, 3).map(c => colHtml(c))) },
  { category: 'Columns', name: 'Three columns with icons', description: 'Three equal columns, each with an icon.',
    html: colsSection(3, '', [['bolt', 'Fast'], ['shield', 'Safe'], ['heart', 'Friendly']].map(([i, t], k) => colHtml([t, START[k][1]], ico(i)))) },
  { category: 'Columns', name: 'Four columns', description: 'Four equal columns; two by two on tablets, one under another on phones.',
    html: colsSection(4, '', START.map(c => colHtml(c))) },
];
