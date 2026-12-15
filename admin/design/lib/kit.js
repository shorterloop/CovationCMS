// Shared pieces for the block library: icons, placeholder pictures, logos and the small builders every
// category uses. Blocks are plain HTML with lib-* classes; their looks are in ../library.css and come from the
// applied template (the --cms-* theme bridge) first. No colours are fixed in the markup.

export const ICON = {
  monitor: '<rect x="2.5" y="4" width="19" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  tablet: '<rect x="5" y="2.5" width="14" height="19" rx="2"/><path d="M11 18h2"/>',
  up: '<path d="m6 15 6-6 6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>',
  drag: '<circle cx="9" cy="6" r="1"/><circle cx="15" cy="6" r="1"/><circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><circle cx="9" cy="18" r="1"/><circle cx="15" cy="18" r="1"/>',
  bolt: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
  shield: '<path d="M12 3 4 6v6c0 5 3.4 8.4 8 9 4.6-.6 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.6-3.6 3.3-6 6.5-6s5.9 2.4 6.5 6M16 4.5a3.5 3.5 0 0 1 0 7M18 14c2 .7 3.3 2.9 3.5 6"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4.3-6.5 8-6.5s7 2.5 8 6.5"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
  spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/>',
  lock: '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
  chat: '<path d="M4 5h16v11H9l-5 4z"/>',
  book: '<path d="M4 4h6a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4zM20 4h-6a3 3 0 0 0-3 3"/><path d="M20 4v14h-7"/>',
  code: '<path d="m8 8-5 4 5 4M16 8l5 4-5 4M14 4l-4 16"/>',
  heart: '<path d="M12 20s-7.5-4.6-9-9.5C2 7 4.5 4 7.6 4c1.9 0 3.4 1 4.4 2.5C13 5 14.5 4 16.4 4 19.5 4 22 7 21 10.5 19.5 15.4 12 20 12 20z"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  back: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
  play: '<path d="M7 4v16l13-8z"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  cart: '<path d="M3 4h2l2.4 11h10.8L21 8H6.2"/><circle cx="9" cy="20" r="1.4"/><circle cx="17" cy="20" r="1.4"/>',
  bag: '<path d="M5 8h14l-1 13H6z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  phone: '<path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A17 17 0 0 1 3 5a2 2 0 0 1 2-2z"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
  pin: '<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  checkCircle: '<circle cx="12" cy="12" r="9"/><path d="m8 12.5 3 3 5-6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.01"/>',
  alert: '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17v.01"/>',
  stop: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.01"/>',
  bulb: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
  star: '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
  download: '<path d="M12 4v11M7 10l5 5 5-5M4 20h16"/>',
  upload: '<path d="M12 20V9M7 14l5-5 5 5M4 4h16"/>',
  share: '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="m8.2 10.8 7.6-4.4M8.2 13.2l7.6 4.4"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>',
  home: '<path d="m3 11 9-7 9 7"/><path d="M5 10v10h14V10"/>',
  folder: '<path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  file: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 13h6M9 17h6"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  chevronRight: '<path d="m9 6 6 6-6 6"/>',
  chevronLeft: '<path d="m15 6-6 6 6 6"/>',
  external: '<path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  rocket: '<path d="M5 15c-1.5 1.5-2 4-2 6 2 0 4.5-.5 6-2M9 15l-3-3c2-6 6-9 12-9 0 6-3 10-9 12z"/><circle cx="14.5" cy="9.5" r="1.8"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
  gift: '<rect x="3" y="8" width="18" height="5" rx="1"/><path d="M5 13v8h14v-8M12 8v13M12 8C10 4 6 4 6.5 6.5S12 8 12 8s4.5-.5 5.5-1.5S14 4 12 8"/>',
  tag: '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.5"/>',
  card: '<rect x="2.5" y="5" width="19" height="14" rx="2"/><path d="M2.5 10h19M6 15h4"/>',
  truck: '<path d="M2 6h12v10H2zM14 10h4l3 3v3h-7"/><circle cx="6" cy="18" r="1.8"/><circle cx="17" cy="18" r="1.8"/>',
  leaf: '<path d="M5 19c0-8 5-13 15-14-1 10-6 15-14 15M5 19l7-7"/>',
  camera: '<path d="M4 7h4l2-3h4l2 3h4v13H4z"/><circle cx="12" cy="13" r="4"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  list: '<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
  bookmark: '<path d="M6 3h12v18l-6-4-6 4z"/>',
  eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  video: '<rect x="2.5" y="6" width="13" height="12" rx="2"/><path d="m15.5 10 6-3v10l-6-3"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  coffee: '<path d="M4 9h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM17 10h1.5a2.5 2.5 0 0 1 0 5H17M8 3v3M12 3v3"/>',
  briefcase: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 13h18"/>',
  building: '<path d="M4 21V5l8-2v18M12 9h8v12M7 8h2M7 12h2M7 16h2M15 13h2M15 17h2M2 21h20"/>',
  cloud: '<path d="M7 18a5 5 0 1 1 1-9.9A6 6 0 0 1 19.5 10 4 4 0 0 1 18 18z"/>',
  database: '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  compass: '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
  flag: '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',
  award: '<circle cx="12" cy="9" r="6"/><path d="m8.5 14-1.5 7 5-3 5 3-1.5-7"/>',
  trend: '<path d="m3 17 6-6 4 4 8-8M15 7h6v6"/>',
  pie: '<path d="M12 3v9h9a9 9 0 1 1-9-9z"/><path d="M15 3.5A9 9 0 0 1 20.5 9H15z"/>',
  money: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 9v.01M18 15v.01"/>',
  refresh: '<path d="M20 11a8 8 0 0 0-14.6-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.6 4.5L20 16M20 20v-4h-4"/>',
  send: '<path d="M21 3 10 14M21 3l-7 18-4-7-7-4z"/>',
  key: '<circle cx="8" cy="15" r="4.5"/><path d="m11.5 11.5 9-9M17 6l3 3M15 8l2 2"/>',
  headset: '<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="14" width="4" height="6" rx="1.5"/><rect x="17" y="14" width="4" height="6" rx="1.5"/><path d="M19 20c0 1-2 2-5 2"/>',
  x: '<path d="M4 4l16 16M20 4 4 20"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  in: '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10v7M8 7v.01M12 17v-4a2.5 2.5 0 0 1 5 0v4M12 10v7"/>',
  yt: '<rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="m10 9.5 5 2.5-5 2.5z"/>',
  fb: '<path d="M14 21v-8h3l.5-3.5H14V7.5c0-1 .4-1.8 1.8-1.8h1.9V2.6A25 25 0 0 0 15 2.5c-2.7 0-4.5 1.6-4.5 4.6v2.4H7.5V13h3v8"/>',
  ig: '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5v.01"/>',
  gh: '<path d="M9 19c-4 1.3-4-2-6-2.5M15 21v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1-.3-3.4 1.3a11.6 11.6 0 0 0-6.2 0C6.6 2.8 5.6 3.1 5.6 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4.2 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>',
  apple: '<path d="M16.5 12.6c0-2.6 2.1-3.8 2.2-3.9a4.8 4.8 0 0 0-3.8-2c-1.6-.2-3.1.9-3.9.9s-2-.9-3.4-.9a5 5 0 0 0-4.2 2.6c-1.8 3.1-.5 7.7 1.3 10.2.8 1.2 1.8 2.6 3.1 2.6s1.7-.8 3.2-.8 1.9.8 3.2.8 2.2-1.3 3-2.5a10 10 0 0 0 1.3-2.8 4.3 4.3 0 0 1-2-4.2zM14 5.1A4.3 4.3 0 0 0 15 2a4.4 4.4 0 0 0-2.9 1.5 4.1 4.1 0 0 0-1 3 3.6 3.6 0 0 0 2.9-1.4z" fill="currentColor" stroke="none"/>',
  gplay: '<path d="M4 3.5v17l9.5-8.5zM4 3.5l12.5 7L13.5 12zM4 20.5l12.5-7-3-1.5zM16.5 10.5 20 12.5l-3.5 2-3-2.5z" fill="currentColor" stroke="none"/>',
  google: '<path d="M20.6 12.2c0-.7-.1-1.3-.2-1.9H12v3.6h4.8a4.1 4.1 0 0 1-1.8 2.7v2.2h2.9c1.7-1.6 2.7-3.9 2.7-6.6z" fill="currentColor" stroke="none"/><path d="M12 21c2.4 0 4.5-.8 5.9-2.2L15 16.6c-.8.5-1.8.9-3 .9-2.3 0-4.3-1.6-5-3.7H4v2.3A9 9 0 0 0 12 21z" fill="currentColor" stroke="none" opacity=".75"/><path d="M7 13.8a5.4 5.4 0 0 1 0-3.6V7.9H4a9 9 0 0 0 0 8.2z" fill="currentColor" stroke="none" opacity=".55"/><path d="M12 6.6c1.3 0 2.5.5 3.4 1.3L18 5.4A9 9 0 0 0 4 7.9l3 2.3c.7-2.1 2.7-3.6 5-3.6z" fill="currentColor" stroke="none" opacity=".9"/>',
  windows: '<path d="M3 5.5 10.5 4.5V11.5H3zM12 4.3 21 3v8.5h-9zM3 12.5h7.5v7L3 18.5zM12 12.5h9V21l-9-1.3z" fill="currentColor" stroke="none"/>',
  whatsapp: '<path d="M4 20l1.3-3.9A8.5 8.5 0 1 1 8.6 19z"/><path d="M9 8.5c0 3.5 3 6.5 6.5 6.5l1-1.6-2-1-1 1c-1-.4-2.5-1.9-2.9-2.9l1-1-1-2z"/>',
};
// The icons a person can pick in the mega menu builder, with words for each.
export const ICON_CHOICES = [
  ['', 'No icon'], ['bolt', 'Lightning'], ['chart', 'Chart'], ['users', 'People'], ['shield', 'Shield'], ['layers', 'Layers'], ['code', 'Code'],
  ['chat', 'Chat'], ['book', 'Book'], ['globe', 'Globe'], ['lock', 'Lock'], ['rocket', 'Rocket'], ['target', 'Target'], ['star', 'Star'],
  ['heart', 'Heart'], ['bulb', 'Idea'], ['calendar', 'Calendar'], ['mail', 'Email'], ['phone', 'Phone'], ['pin', 'Place'], ['cart', 'Cart'],
  ['bag', 'Bag'], ['tag', 'Tag'], ['gift', 'Gift'], ['truck', 'Delivery'], ['card', 'Payment'], ['money', 'Money'], ['briefcase', 'Work'],
  ['building', 'Company'], ['home', 'Home'], ['file', 'Document'], ['folder', 'Folder'], ['video', 'Video'], ['play', 'Play'], ['mic', 'Podcast'],
  ['camera', 'Camera'], ['leaf', 'Leaf'], ['sun', 'Sun'], ['cloud', 'Cloud'], ['database', 'Data'], ['settings', 'Settings'], ['compass', 'Compass'],
  ['award', 'Award'], ['trend', 'Growth'], ['pie', 'Pie chart'], ['headset', 'Support'], ['spark', 'Sparkle'], ['grid', 'Grid'], ['download', 'Download'],
];

export const icon = (name, label = '') => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" ${label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"'}>${ICON[name] || ''}</svg>`;
export const ico = (name, extra = '') => `<div class="lib-icon${extra}">${icon(name)}</div>`;

// Placeholder pictures: no words and no colour of their own. The SVG is transparent apart from a small picture mark
// in the middle (sized to the slot); library.css paints the slot in the theme's colours behind it, so a placeholder
// always matches the site. alt is empty: a placeholder shows nothing a reader needs, and a picture chosen from the
// media library brings its own description (the editor fills alt in only while it is empty).
export const IMG = (w, h, mark = true) => {
  if (mark === false) return 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}"/>`);
  const s = Math.min(w, h) * .2, x = w / 2 - s / 2, y = h / 2 - s / 2, r = s * .62;
  return 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid slice"><circle cx="${w / 2}" cy="${h / 2}" r="${r * 1.28}" fill="#fff" fill-opacity=".38"/><g transform="translate(${x} ${y}) scale(${s / 24})" fill="none" stroke="#000" stroke-opacity=".34" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><circle cx="9" cy="10" r="1.8"/><path d="m21 16-5-5-9 9"/></g></svg>`);
};
export const img = (w, h) => `<img src="${IMG(w, h)}" alt="" width="${w}" height="${h}" loading="lazy" decoding="async">`;
export const AVATAR = n => 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><rect width="96" height="96" fill="hsl(${n * 67 % 360} 45% 82%)"/><circle cx="48" cy="38" r="17" fill="hsl(${n * 67 % 360} 30% 62%)"/><path d="M14 96c4-20 18-30 34-30s30 10 34 30z" fill="hsl(${n * 67 % 360} 30% 62%)"/></svg>`);
export const avatar = (n, alt = '', size = 48) => `<img src="${AVATAR(n)}" alt="${alt}" width="${size}" height="${size}" loading="lazy">`;
export const LOGO = (name, i) => `<svg viewBox="0 0 132 28" role="img" aria-label="${name}" height="28"><circle cx="13" cy="14" r="10" fill="none" stroke="currentColor" stroke-width="${2 + i % 2}"/>${i % 2 ? '<path d="M8 14h10" stroke="currentColor" stroke-width="3"/>' : '<circle cx="13" cy="14" r="3.5" fill="currentColor"/>'}<text x="30" y="20" font-family="system-ui,sans-serif" font-size="17" font-weight="700" fill="currentColor">${name}</text></svg>`;
export const LOGOS = ['Northwind', 'Lumina', 'Kestrel', 'Arcadia', 'Polaris', 'Fathom'];
export const logoRow = (cls = 'lib-logos') => `<div class="${cls}">${LOGOS.map((n, i) => cls === 'lib-logos' ? LOGO(n, i) : `<div>${LOGO(n, i)}</div>`).join('')}</div>`;
export const MARK = '<svg viewBox="0 0 28 28" aria-hidden="true"><rect width="28" height="28" rx="8" fill="currentColor" opacity=".9"/><path d="M8 18 14 8l6 10" style="stroke:var(--lb-on-b,#fff)" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>';
export const brand = (name = 'Brand', href = '/') => `<a class="lib-nav__brand" href="${href}">${MARK}<span>${name}</span></a>`;
export const BRAND = brand();

// ---- small builders
export const section = (inner, { tone = '', bg = '', cls = '', kind = 'section', js = false } = {}) =>
  `<section class="lib-section ${cls}" data-lib="${kind}"${tone ? ` data-lib-tone="${tone}"` : ''}${bg ? ` data-lib-bg="${bg}"` : ''}${js ? ' data-lib-js' : ''}>\n  <div class="lib-wrap">\n${inner}\n  </div>\n</section>`;
export const head = (eyebrow, title, lede, center = true) => `<div class="lib-head${center ? ' lib-center' : ''}">${eyebrow ? `<span class="lib-eyebrow">${eyebrow}</span>` : ''}<h2 class="lib-h2">${title}</h2>${lede ? `<p class="lib-lede">${lede}</p>` : ''}</div>`;
export const btns = (a = 'Get started', b = 'Learn more', extra = '', hrefs = ['/signup', '/about']) => `<div class="lib-actions"><a class="lib-btn lib-btn--primary${extra}" href="${hrefs[0]}">${a}</a>${b ? `<a class="lib-btn lib-btn--outline${extra}" href="${hrefs[1]}">${b}</a>` : ''}</div>`;
export const feature = (ic, title, text) => `<div class="lib-card lib-card--plain">${ico(ic)}<h3 class="lib-h3">${title}</h3><p class="lib-text">${text}</p></div>`;
export const col = (title, text) => `<div class="lib-stack"><h3 class="lib-h3">${title}</h3><p class="lib-text">${text}</p></div>`;
export const LOREM = 'Say what this part is about in a sentence or two. Keep it concrete: what it does and why it matters to the reader.';
export const stars = (n = 5) => `<div class="lib-stars" role="img" aria-label="${n} out of 5">${'★'.repeat(n)}${'☆'.repeat(5 - n)}</div>`;
export const person = (i, name, role) => `<figcaption class="lib-person">${avatar(i)}<div><strong>${name}</strong><span>${role}</span></div></figcaption>`;
export const quoteCard = (i, text, name = '[Customer name]', role = '[Role, Company]') => `<figure class="lib-card">${stars()}<blockquote><p>${text}</p></blockquote>${person(i, name, role)}</figure>`;
export const checks = items => `<ul class="lib-checks">${items.map(i => `<li>${i}</li>`).join('')}</ul>`;
export const social = (nets = ['x', 'in', 'yt']) => `<div class="lib-social">${nets.map(n => `<a href="#" aria-label="${{ x: 'X', in: 'LinkedIn', yt: 'YouTube', fb: 'Facebook', ig: 'Instagram', gh: 'GitHub' }[n]}">${icon(n)}</a>`).join('')}</div>`;
export const footer = (inner, tone = '', cls = '') => `<footer class="lib-footer${cls ? ' ' + cls : ''}" data-lib="footer"${tone ? ` data-lib-tone="${tone}"` : ''}>\n  <div class="lib-wrap">\n${inner}\n  </div>\n</footer>`;
export const divider = path => `<div class="lib-divider" data-lib="divider" aria-hidden="true"><svg viewBox="0 0 1440 90" preserveAspectRatio="none"><path fill="currentColor" d="${path}"/></svg></div>`;
export const field = (id, label, { type = 'text', placeholder = '', auto = '', required = false, hint = '' } = {}) =>
  `<div class="lib-field"><label class="lib-label" for="${id}">${label}</label><input class="lib-input" id="${id}" name="${id.replace(/^lib-/, '')}" type="${type}"${placeholder ? ` placeholder="${placeholder}"` : ''}${auto ? ` autocomplete="${auto}"` : ''}${required ? ' required' : ''}${hint ? ` aria-describedby="${id}-hint"` : ''}>${hint ? `<p class="lib-hint" id="${id}-hint">${hint}</p>` : ''}</div>`;

// A unique-enough id for markup that needs one (labels, tabs, menus). The editor renames clashes when a block
// is added twice to a page.
let n = 0;
export const uid = p => `lib-${p}-${(++n).toString(36)}`;
