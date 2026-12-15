// Social media blocks. Their links come from Settings > General > Social media profiles: a list marked
// data-cms-social is filled with the site's own profiles every time a page is built or previewed
// (features/socialbar.py), so the blocks always show the real accounts, and a network without a profile is left out.
// The links below are only samples for the library and the editor.
//
// NETS is read by features/socialbar.py too, one network per line: keep each entry on one line, in single quotes,
// with no single quote inside. Ids are the ones in social.py. Icons are drawn with lines (24 by 24, currentColor),
// so they take the theme's colour; the brand colour is used only where a block asks for it (data-net sets --net).
import { icon, section, BRAND } from './kit.js';

export const NETS = [
  ['facebook', 'Facebook', '#1877F2', '<path d="M14 21v-8h3l.5-3.5H14V7.5c0-1 .4-1.8 1.8-1.8h1.9V2.6A25 25 0 0 0 15 2.5c-2.7 0-4.5 1.6-4.5 4.6v2.4H7.5V13h3v8"/>'],
  ['x', 'X', '#111111', '<path d="M4 4h4.2L20 20h-4.2z"/><path d="M4 20l6.6-6.6M13.4 10.6 20 4"/>'],
  ['linkedin', 'LinkedIn', '#0A66C2', '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10v7M8 7v.01M12 17v-4a2.5 2.5 0 0 1 5 0v4M12 10v7"/>'],
  ['instagram', 'Instagram', '#E4405F', '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5v.01"/>'],
  ['youtube', 'YouTube', '#FF0000', '<rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="m10 9.5 5 2.5-5 2.5z"/>'],
  ['tiktok', 'TikTok', '#111111', '<path d="M14 3v11.5a3.5 3.5 0 1 1-3.5-3.5"/><path d="M14 3c.4 2.6 2.2 4.4 5 4.6"/>'],
  ['github', 'GitHub', '#181717', '<path d="M9 19c-4 1.3-4-2-6-2.5M15 21v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1-.3-3.4 1.3a11.6 11.6 0 0 0-6.2 0C6.6 2.8 5.6 3.1 5.6 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4.2 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>'],
  ['threads', 'Threads', '#111111', '<circle cx="12" cy="12" r="3.5"/><path d="M15.5 12v1.5a2.5 2.5 0 0 0 5 0V12a8.5 8.5 0 1 0-3.4 6.8"/>'],
  ['bluesky', 'Bluesky', '#1185FE', '<path d="M12 11C10.5 8 6.5 3.5 4 4.2 2 4.8 3 9.5 4 11c1 1.6 3.5 2 5.5 1.8-3.5.8-4.5 2.8-2.5 4.7 2.5 2.3 4.2-.8 5-3.5.8 2.7 2.5 5.8 5 3.5 2-1.9 1-3.9-2.5-4.7 2 .2 4.5-.2 5.5-1.8 1-1.5 2-6.2 0-6.8C17.5 3.5 13.5 8 12 11z"/>'],
  ['mastodon', 'Mastodon', '#6364FF', '<path d="M20.5 8.5c0-4-2.6-5.2-2.6-5.2-1.3-.6-3.5-.8-5.9-.8s-4.6.2-5.9.8c0 0-2.6 1.2-2.6 5.2 0 3.1-.1 7.8 4.4 9 1.7.5 3.4.6 4.6.5 1.6-.1 2.7-.6 2.7-.6l-.1-1.4s-1.2.4-2.5.3c-1.3 0-2.6-.1-2.8-1.7v-.5c2.9.7 5.3.3 6 .2 1.9-.2 3.6-1.4 3.8-2.5.4-1.7.3-4.3.3-4.3z"/><path d="M8.5 12V9a1.8 1.8 0 0 1 3.5-.5 1.8 1.8 0 0 1 3.5.5v3M12 8.5V11"/>'],
  ['pinterest', 'Pinterest', '#BD081C', '<circle cx="12" cy="12" r="9"/><path d="M10.6 8.4c3-1.2 5.6.6 5 3.4-.5 2.4-2.6 3.3-4 2.4M12.2 10.5 9.6 21"/>'],
  ['reddit', 'Reddit', '#FF4500', '<ellipse cx="12" cy="14" rx="8" ry="5.5"/><circle cx="18.5" cy="5" r="1.5"/><path d="M12 8.5 13.3 4l3.7.9"/><path d="M9 16.2c1.8 1.2 4.2 1.2 6 0M9.5 13v.01M14.5 13v.01"/>'],
  ['discord', 'Discord', '#5865F2', '<path d="M8.5 17 7 19c-3.4-.1-4.5-2-4.5-2 0-5 2.2-9 2.2-9 2.2-1.6 4.3-1.6 4.3-1.6l.5 1M15.5 17l1.5 2c3.4-.1 4.5-2 4.5-2 0-5-2.2-9-2.2-9-2.2-1.6-4.3-1.6-4.3-1.6l-.5 1M7 8.4a13 13 0 0 1 10 0M7 15.6a13 13 0 0 0 10 0"/><circle cx="9" cy="12.3" r="1.2"/><circle cx="15" cy="12.3" r="1.2"/>'],
  ['whatsapp', 'WhatsApp', '#25D366', '<path d="M4 20l1.3-3.9A8.5 8.5 0 1 1 8.6 19z"/><path d="M9 8.5c0 3.5 3 6.5 6.5 6.5l1-1.6-2-1-1 1c-1-.4-2.5-1.9-2.9-2.9l1-1-1-2z"/>'],
  ['telegram', 'Telegram', '#26A5E4', '<path d="M21 4 3 11l6 2 2 6 3.5-4 4.5 3.5z"/><path d="m9 13 8-6.5"/>'],
  ['dribbble', 'Dribbble', '#EA4C89', '<circle cx="12" cy="12" r="9"/><path d="M8.5 3.7c3.5 4.5 5.8 9.8 6.8 16.6M3.1 11c4.8.3 10.3-.6 14.5-4.6M5.8 18.4c3-4.4 8-6 14.9-4.6"/>'],
  ['behance', 'Behance', '#1769FF', '<path d="M3 6.5h5a2.6 2.6 0 0 1 0 5.2H3zM3 11.7h5.6a2.9 2.9 0 0 1 0 5.8H3zM3 6.5v11M15 7h5M14 14h7a3.5 3.5 0 1 0-1.2 2.6"/>'],
  ['medium', 'Medium', '#111111', '<circle cx="7" cy="12" r="4.5"/><ellipse cx="16" cy="12" rx="2.2" ry="4.3"/><path d="M21 7.8v8.4"/>'],
];
const BY_ID = Object.fromEntries(NETS.map(n => [n[0], n]));

// The samples the library shows until a page is built with the site's own profiles.
export const SAMPLE = {
  facebook: 'https://www.facebook.com/yourpage', x: 'https://x.com/yourname', linkedin: 'https://www.linkedin.com/company/yourcompany',
  instagram: 'https://www.instagram.com/yourname', youtube: 'https://www.youtube.com/@yourchannel', github: 'https://github.com/yourorg',
  tiktok: 'https://www.tiktok.com/@yourname', dribbble: 'https://dribbble.com/yourname',
};
const DEFAULT = ['linkedin', 'instagram', 'youtube', 'x'];

export const netIcon = id => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${(BY_ID[id] || [])[3] || ''}</svg>`;
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

// "@acme" from https://x.com/acme, "acme" from https://www.linkedin.com/company/acme: the last part of the address.
export function handleOf(url) {
  try {
    const u = new URL(url);
    const parts = u.pathname.split('/').filter(Boolean);
    const last = decodeURIComponent(parts[parts.length - 1] || u.hostname.replace(/^www\./, ''));
    return last.startsWith('@') ? last : (/^(x|twitter|instagram|tiktok|threads|github|dribbble|medium|telegram)\b/.test(u.hostname.replace(/^www\./, '')) ? '@' + last : last);
  } catch { return ''; }
}

// The items of a data-cms-social list. features/socialbar.py writes the same markup with the site's profiles.
export function socialItems(mode = 'icons', profiles = null, site = 'Brand') {
  const list = profiles ? NETS.filter(n => profiles[n[0]]).map(n => [n, profiles[n[0]]]) : DEFAULT.map(id => [BY_ID[id], SAMPLE[id]]);
  return list.map(([[id, label], url]) => {
    const name = `${site} on ${label}`;
    if (mode === 'cards') {
      return `<li><a class="lib-socials__card" href="${esc(url)}" data-net="${id}" aria-label="${esc(name)}" rel="me noopener"><span class="lib-socials__tile">${netIcon(id)}</span><span class="lib-socials__name">${label}</span><span class="lib-socials__handle">${esc(handleOf(url))}</span><span class="lib-socials__go">Follow</span></a></li>`;
    }
    return `<li><a class="lib-socials__a" href="${esc(url)}" data-net="${id}" aria-label="${esc(name)}" rel="me noopener">${netIcon(id)}<span class="lib-socials__label">${label}</span></a></li>`;
  }).join('');
}

// A list of the site's social profiles. style: round, square, outline, filled, brand, tint, plain; labels shows the
// network's name beside its icon; size sm or lg.
export const socialRow = ({ style = 'round', labels = false, size = '', center = false, label = 'Social media' } = {}) =>
  `<ul class="lib-socials lib-socials--${style}${labels ? ' lib-socials--labels' : ''}${size ? ' lib-socials--' + size : ''}${center ? ' lib-socials--center' : ''}" data-cms-social="icons" aria-label="${label}">${socialItems('icons')}</ul>`;
export const socialCards = () => `<ul class="lib-socials lib-socials--cards" data-cms-social="cards" aria-label="Social media">${socialItems('cards')}</ul>`;

// Share buttons for the page they are on. library.js fills in the page's address when it is read; Publish writes it
// in too when the site's address is known, so the links work without scripts.
const SHARE = [
  ['x', 'X', 'https://x.com/intent/post?url='],
  ['linkedin', 'LinkedIn', 'https://www.linkedin.com/sharing/share-offsite/?url='],
  ['facebook', 'Facebook', 'https://www.facebook.com/sharer/sharer.php?u='],
  ['whatsapp', 'WhatsApp', 'https://wa.me/?text='],
];
export const shareBar = ({ style = 'round', labels = false, title = 'Share this page' } = {}) =>
  `<div class="lib-sharebar" data-lib-share data-lib-js><span class="lib-sharebar__title">${title}</span><ul class="lib-socials lib-socials--${style}${labels ? ' lib-socials--labels' : ''}">${SHARE.map(([id, label, href]) =>
    `<li><a class="lib-socials__a" href="${href}" data-share="${id}" data-net="${id}" aria-label="Share on ${label}" target="_blank" rel="noopener">${netIcon(id)}<span class="lib-socials__label">${label}</span></a></li>`).join('')
  }<li><a class="lib-socials__a" href="mailto:?subject=&amp;body=" data-share="email" aria-label="Share by email">${icon('mail')}<span class="lib-socials__label">Email</span></a></li>` +
  `<li><button class="lib-socials__a" type="button" data-share="copy" aria-label="Copy the link to this page">${icon('link')}<span class="lib-socials__label" data-lib-share-said>Copy link</span></button></li>` +
  `<li hidden><button class="lib-socials__a" type="button" data-share="native" aria-label="More ways to share">${icon('share')}<span class="lib-socials__label">More</span></button></li></ul></div>`;

const bit = (inner, cls = '') => `<div class="lib-bit${cls ? ' ' + cls : ''}" data-lib="social">${inner}</div>`;

export const SOCIALS = [
  { name: 'Round icons', description: 'Your social profiles as round outlined icons in the theme\'s colour. Filled in from Settings > General.',
    html: bit(socialRow({ style: 'round' })), size: 'small' },
  { name: 'Square icons', description: 'Square icons with the theme\'s corner rounding.',
    html: bit(socialRow({ style: 'square' })), size: 'small' },
  { name: 'Outline icons', description: 'Icons ringed in the text colour; they fill in when pointed at.',
    html: bit(socialRow({ style: 'outline', size: 'lg' })), size: 'small' },
  { name: 'Filled in the theme colour', description: 'Icons on the theme\'s main colour.',
    html: bit(socialRow({ style: 'filled' })), size: 'small' },
  { name: 'Brand colours', description: 'Each network in its own colour: blue for LinkedIn, red for YouTube.',
    html: bit(socialRow({ style: 'brand' })), size: 'small' },
  { name: 'Plain icons', description: 'Just the icons, no circles. Quiet enough for a header or a byline.',
    html: bit(socialRow({ style: 'plain' })), size: 'small' },
  { name: 'Icons with names', description: 'Each icon with the network\'s name beside it, as pills.',
    html: bit(socialRow({ style: 'round', labels: true })), size: 'small' },
  { name: 'Names in brand colours', description: 'Pills with the network\'s icon in its own colour and its name.',
    html: bit(socialRow({ style: 'tint', labels: true })), size: 'small' },
  { name: 'Share buttons', description: 'Share the page on X, LinkedIn, Facebook, WhatsApp or by email, or copy its link. Phones also get their own share menu.',
    html: bit(shareBar()), size: 'small' },
  { name: 'Share buttons with names', description: 'The same share buttons as labelled pills, for the end of an article.',
    html: bit(shareBar({ labels: true, title: 'Enjoyed this? Share it' })), size: 'small' },
  { name: 'Follow us panel', description: 'A centred panel that asks people to follow you, with your profiles as labelled buttons.',
    html: section(`<div class="lib-follow lib-center"><span class="lib-eyebrow">Follow us</span><h2 class="lib-h2">See what we are working on</h2><p class="lib-lede">Short updates, behind-the-scenes pictures and the odd early look at what is coming next.</p>${socialRow({ style: 'round', labels: true, center: true })}</div>`, { kind: 'social', tone: 'tint', cls: 'lib-section--tight' }) },
  { name: 'Follow us beside text', description: 'Words on the left, your profiles in brand colours on the right.',
    html: section(`<div class="lib-follow lib-follow--split"><div><h2 class="lib-h3">Stay in the loop</h2><p class="lib-text">Follow us for news, tips and the occasional offer.</p></div>${socialRow({ style: 'brand', size: 'lg' })}</div>`, { kind: 'social', cls: 'lib-section--tight' }) },
  { name: 'Social cards', description: 'A strip of cards, one per profile, with the network, your handle and a Follow link.',
    html: section(`<div class="lib-head lib-center"><h2 class="lib-h2">Find us online</h2></div>${socialCards()}`, { kind: 'social' }) },
];
