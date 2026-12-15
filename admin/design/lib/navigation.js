// Navigation bars, mega menus and menus. Every header shares one structure (brand, menu button, menu, end), so
// "Change design" in the editor and /cms-library.js work on all of them: hover, click and keyboard on wide
// screens, a menu button and a panel or drawer on phones. Without JavaScript, menus still open on hover and focus.
import { icon, ico, img, brand, BRAND, uid } from './kit.js';

// ---------------------------------------------------------------- the header builder
// items: [label, panel?, { small, href, current }]. end: 'default' | 'cta' | 'none' | html.
export function nav({ items, end = 'default', mods = [], design = '', announce = '', top = '', after = '', icons = '', brandHtml = BRAND, label = 'Main' }) {
  const n = uid('nav');
  const li = items.map(([text, panel, o = {}], i) => panel
    ? `<li class="lib-nav__item${o.small ? ' lib-nav__item--rel' : ''}"><button class="lib-nav__trigger" type="button" aria-expanded="false" aria-controls="${n}-${i}">${text}</button>
        <div class="lib-mega${o.small ? ' lib-mega--small' : ''}${o.cls ? ' ' + o.cls : ''}" id="${n}-${i}">${panel}</div></li>`
    : `<li class="lib-nav__item"><a class="lib-nav__link" href="${o.href || (text === 'Home' ? '/' : '/' + text.toLowerCase().replace(/[^a-z0-9]+/g, '-'))}"${o.current ? ' aria-current="page"' : ''}>${o.icon ? icon(o.icon) : ''}${text}</a></li>`).join('\n      ');
  const ends = {
    default: '<a class="lib-btn lib-btn--ghost lib-btn--sm" href="/login">Sign in</a><a class="lib-btn lib-btn--primary lib-btn--sm" href="/signup">Get started</a>',
    cta: '<a class="lib-btn lib-btn--primary lib-btn--sm" href="/contact">Book a call</a>',
    none: '',
  };
  const endHtml = end in ends ? ends[end] : end;
  return `<header class="lib-nav${mods.map(m => ' lib-nav--' + m).join('')}" data-lib="nav" data-lib-nav${design ? ` data-lib-design="${design}"` : ''}>
  ${top ? `<div class="lib-nav__top"><div class="lib-wrap">${top}</div></div>\n  ` : ''}${announce ? `<div class="lib-announce" role="region" aria-label="Announcement"><p>${announce}</p><button class="lib-announce__close" type="button" aria-label="Close the announcement">✕</button></div>\n  ` : ''}<div class="lib-wrap lib-nav__bar">
    ${brandHtml}
    ${icons ? `<div class="lib-nav__icons">${icons}</div>` : ''}
    <button class="lib-nav__burger" type="button" aria-expanded="false" aria-label="Menu"><span></span></button>
    <nav class="lib-nav__nav" aria-label="${label}"><ul class="lib-nav__menu">
      ${li}
    </ul></nav>
    ${endHtml ? `<div class="lib-nav__end">${endHtml}</div>` : ''}
  </div>${after}
</header>`;
}

// ---------------------------------------------------------------- mega panel contents
const linkCol = (title, links) => `<div><h4>${title}</h4><ul>${links.map(l => `<li><a class="lib-mega__link" href="#">${l}</a></li>`).join('')}</ul></div>`;
export const megaItem = (ic, title, text, href = '#') => `<a class="lib-mega__item" href="${href}">${ico(ic)}<div><strong>${title}</strong><span>${text}</span></div></a>`;
const foot = (text, link, href = '#') => `<div class="lib-mega__foot"><span class="lib-small">${text}</span><a class="lib-link" href="${href}">${link} ${icon('arrow')}</a></div>`;

export const MEGA_COLUMNS = `<div class="lib-wrap"><div class="lib-grid lib-grid--4">
  ${linkCol('Platform', ['Overview', 'Integrations', 'Security', 'Pricing'])}
  ${linkCol('Solutions', ['For startups', 'For agencies', 'For enterprise', 'For education'])}
  ${linkCol('Resources', ['Blog', 'Guides', 'Webinars', 'Help center'])}
  ${linkCol('Company', ['About us', 'Careers', 'Press', 'Contact'])}
</div></div>`;
export const MEGA_FEATURED = `<div class="lib-wrap"><div class="lib-grid lib-grid--4">
  ${linkCol('Explore', ['What is new', 'Customer stories', 'Templates', 'Community'])}
  ${linkCol('Learn', ['Getting started', 'Academy', 'Documentation', 'API reference'])}
  ${linkCol('Support', ['Help center', 'Status', 'Contact support', 'Partners'])}
  <a class="lib-mega__feature" href="#">${img(640, 360, 'Featured story', 'Featured')}<div><span class="lib-tag">New</span><h3 class="lib-h3">The 2026 report is out</h3><p class="lib-small">What 1,200 teams learned this year.</p></div></a>
</div></div>`;
export const MEGA_ICONS = `<div class="lib-wrap"><div class="lib-grid lib-grid--3">
  ${megaItem('bolt', 'Automation', 'Turn repeat work into one-click flows.')}
  ${megaItem('chart', 'Analytics', 'See what works with live dashboards.')}
  ${megaItem('users', 'Collaboration', 'Plan and decide together, in one place.')}
  ${megaItem('shield', 'Security', 'Single sign-on, audit logs and roles.')}
  ${megaItem('layers', 'Integrations', 'Connect the tools your team already uses.')}
  ${megaItem('code', 'Developers', 'APIs, webhooks and SDKs.')}
</div>${foot('New here? Take the two-minute tour.', 'See all features')}</div>`;
export function megaTabs(tabs = [['Product teams', ['Roadmaps', 'Discovery', 'Feedback', 'Launches']], ['Marketing', ['Campaigns', 'Content calendar', 'Brand kit', 'Reports']],
  ['Engineering', ['Sprints', 'Releases', 'Incidents', 'Docs']], ['Leadership', ['Goals', 'Portfolio', 'Forecasts', 'Board packs']]]) {
  const n = uid('tabs');
  return `<div class="lib-wrap"><div class="lib-mega__tabs" data-lib-tabs data-lib-hover>
  <div class="lib-mega__tablist" role="tablist" aria-label="Teams">${tabs.map(([t], i) => `<button class="lib-mega__tab" type="button" role="tab" id="${n}-t${i}" aria-controls="${n}-p${i}" aria-selected="${i ? 'false' : 'true'}">${t}</button>`).join('')}</div>
  <div>${tabs.map(([t, links], i) => `<div class="lib-mega__panel" role="tabpanel" id="${n}-p${i}" aria-labelledby="${n}-t${i}"${i ? ' hidden' : ''}><h4>${t}</h4><div class="lib-grid lib-grid--2">${links.map((l, j) => megaItem(['bolt', 'chart', 'chat', 'book'][j], l, `How ${t.toLowerCase()} use ${l.toLowerCase()}.`)).join('')}</div></div>`).join('')}</div>
</div></div>`;
}
export const DROPDOWN = (links = ['Overview', 'Pricing', 'Changelog', 'Roadmap']) => `<ul>${links.map(l => `<li><a class="lib-mega__link" href="#">${l}</a></li>`).join('')}</ul>`;
const DROP_ICONS = `<div class="lib-mega__list">${megaItem('rocket', 'Get started', 'Set up your first project in ten minutes.')}${megaItem('book', 'Guides', 'Step-by-step help for every feature.')}${megaItem('chat', 'Community', 'Ask questions, share what you built.')}${megaItem('headset', 'Support', 'Real people, every weekday.')}</div>`;
const MEGA_PRODUCTS = `<div class="lib-wrap"><div class="lib-grid lib-grid--4">${[['Sofas', 220], ['Lighting', 40], ['Tables', 12], ['Storage', 160]].map(([t, hue]) => `<a class="lib-mega__card" href="#"><div class="lib-mega__thumb">${img(480, 320, t, t, hue)}</div><strong>${t}</strong><span>Shop ${t.toLowerCase()}</span></a>`).join('')}</div>${foot('Free delivery on orders over $150.', 'Shop everything')}</div>`;
const MEGA_PROMO = `<div class="lib-wrap"><div class="lib-mega__split"><div class="lib-grid lib-grid--2">
  ${megaItem('target', 'Product discovery', 'Find out what customers need before you build.')}${megaItem('flag', 'Roadmaps', 'Share plans everyone can follow.')}
  ${megaItem('chart', 'Insights', 'Turn feedback into clear priorities.')}${megaItem('users', 'Customer portal', 'Let customers vote and comment.')}
  ${megaItem('refresh', 'Releases', 'Plan, ship and announce in one flow.')}${megaItem('layers', 'Integrations', 'Jira, Slack, Linear and 40 more.')}
</div><aside class="lib-mega__promo"><span class="lib-eyebrow">Free for 14 days</span><h3 class="lib-h3">Try every feature with your team</h3><p class="lib-small">No credit card. Cancel any time.</p><a class="lib-btn lib-btn--primary lib-btn--sm" href="/signup">Start free trial</a></aside></div></div>`;
const MEGA_RESOURCES = `<div class="lib-wrap"><div class="lib-mega__split lib-mega__split--wide"><div class="lib-mega__list lib-mega__list--2">
  ${megaItem('book', 'Blog', 'Ideas and stories from our team.')}${megaItem('file', 'Guides', 'In-depth how-tos and playbooks.')}
  ${megaItem('video', 'Webinars', 'Live sessions and recordings.')}${megaItem('mic', 'Podcast', 'Conversations with product leaders.')}
  ${megaItem('award', 'Customer stories', 'How teams like yours succeed.')}${megaItem('calendar', 'Events', 'Meet us in a city near you.')}
</div><div class="lib-mega__posts"><h4>Latest articles</h4>${[['How we cut onboarding time in half', 'Guide · 6 min read', 200], ['Five signs your roadmap is too full', 'Opinion · 4 min read', 30]].map(([t, m, hue]) => `<a class="lib-mega__post" href="#">${img(160, 110, t, ' ', hue)}<div><strong>${t}</strong><span>${m}</span></div></a>`).join('')}</div></div></div>`;
const MEGA_SHOP = `<div class="lib-wrap"><div class="lib-mega__split lib-mega__split--wide"><div class="lib-grid lib-grid--3">
  ${linkCol('Clothing', ['New in', 'Jackets and coats', 'Knitwear', 'Shirts', 'Trousers', 'Shoes'])}
  ${linkCol('Accessories', ['Bags', 'Hats and scarves', 'Belts', 'Jewellery', 'Sunglasses'])}
  ${linkCol('Collections', ['Autumn edit', 'Workwear', 'Weekend', 'Gift guide', 'Sale'])}
</div><div class="lib-mega__tiles">${[['Autumn edit', 28], ['Up to 40% off', 350]].map(([t, hue]) => `<a class="lib-mega__tile" href="#">${img(400, 500, t, ' ', hue)}<span>${t}</span></a>`).join('')}</div></div></div>`;
const MEGA_INDUSTRY = `<div class="lib-wrap"><div class="lib-grid lib-grid--2 lib-mega__groups"><div><h4>By industry</h4><div class="lib-mega__list lib-mega__list--2">
  ${megaItem('building', 'Financial services', 'Compliant by design.')}${megaItem('heart', 'Healthcare', 'Private and secure.')}
  ${megaItem('bag', 'Retail', 'From store to screen.')}${megaItem('cloud', 'Software', 'Built for fast teams.')}
</div></div><div><h4>By role</h4><div class="lib-mega__list lib-mega__list--2">
  ${megaItem('target', 'Product managers', 'Decide with evidence.')}${megaItem('code', 'Engineers', 'Fewer surprises in sprints.')}
  ${megaItem('trend', 'Founders', 'See the whole picture.')}${megaItem('chat', 'Customer success', 'Close the feedback loop.')}
</div></div></div>${foot('Not sure where to start?', 'Talk to an expert', '/contact')}</div>`;
const MEGA_CONTACT = `<div class="lib-wrap"><div class="lib-grid lib-grid--4">
  ${linkCol('Services', ['Brand strategy', 'Web design', 'Product design', 'Content'])}
  ${linkCol('Work', ['Case studies', 'Clients', 'Awards', 'Process'])}
  ${linkCol('Studio', ['About', 'Team', 'Careers', 'Journal'])}
  <div class="lib-mega__contact"><h4>Start a project</h4><p class="lib-small">Tell us what you are planning. We answer within one working day.</p><a class="lib-link" href="mailto:hello@example.com">${icon('mail')} hello@example.com</a><a class="lib-link" href="tel:+442071234567">${icon('phone')} +44 20 7123 4567</a></div>
</div></div>`;

// ---------------------------------------------------------------- navigation bars (20+)
const SIMPLE = [['Features'], ['Pricing'], ['Customers'], ['Blog'], ['Contact']];
const searchForm = (ph = 'Search…') => { const id = uid('q'); return `<form class="lib-search" role="search" action="/search"><label class="lib-sr" for="${id}">Search</label>${icon('search')}<input class="lib-input lib-input--search" id="${id}" type="search" name="q" placeholder="${ph}"></form>`; };
const iconBtn = (ic, label, badge = '') => `<a class="lib-iconbtn" href="/${label.toLowerCase().replace(/\s+/g, '-')}" aria-label="${label}${badge ? `, ${badge} items` : ''}">${icon(ic)}${badge ? `<span class="lib-badge" aria-hidden="true">${badge}</span>` : ''}</a>`;
const lang = () => `<details class="lib-dd lib-dd--end" data-lib-dd><summary class="lib-nav__link">${icon('globe')} English</summary><div class="lib-dd__menu"><a class="lib-dd__item" href="/" aria-current="true">English</a><a class="lib-dd__item" href="/de/">Deutsch</a><a class="lib-dd__item" href="/fr/">Français</a><a class="lib-dd__item" href="/es/">Español</a></div></details>`;
const tabbar = `<nav class="lib-tabbar" aria-label="Quick links">${[['home', 'Home', '/'], ['search', 'Search', '/search'], ['bag', 'Shop', '/shop'], ['user', 'Account', '/account']].map(([ic, t, h], i) => `<a href="${h}"${i ? '' : ' aria-current="page"'}>${icon(ic)}<span>${t}</span></a>`).join('')}</nav>`;

export const NAVS = [
  { name: 'Simple: logo, links, buttons', description: 'The classic: logo left, links, sign-in and a main button.',
    html: nav({ items: SIMPLE }) },
  { name: 'Centred logo', description: 'Logo in the middle on its own row, links centred under it. Good for shops and studios.',
    html: nav({ items: [['Shop', MEGA_COLUMNS.replace('Platform', 'Collections')], ['Journal'], ['About'], ['Stores']], mods: ['centered'], design: 'centered' }) },
  { name: 'Split: links in the middle', description: 'Logo left, links centred, buttons right.',
    html: nav({ items: [['Product', MEGA_ICONS], ['Pricing'], ['Customers'], ['Docs']], mods: ['split'], design: 'split' }) },
  { name: 'With search', description: 'A search field beside the links. On phones it moves into the menu.',
    html: nav({ items: [['Docs'], ['Guides'], ['API'], ['Community']], end: searchForm('Search the docs') + '<a class="lib-btn lib-btn--primary lib-btn--sm" href="/signup">Sign up</a>', mods: ['search'] }) },
  { name: 'With one call-to-action', description: 'Links and one strong button. Best when there is a single next step.',
    html: nav({ items: [['Services'], ['Work'], ['About'], ['Journal']], end: 'cta', design: 'cta' }) },
  { name: 'See-through over the hero', description: 'Sits on the hero picture and turns solid when the page scrolls. Put a hero with a picture right under it.',
    html: nav({ items: [['Work'], ['Services'], ['Studio'], ['Contact']], mods: ['transparent'], design: 'transparent', end: 'cta' }) },
  { name: 'Sticky, slims on scroll', description: 'Stays at the top and gets slimmer while people read.',
    html: nav({ items: [['Product', MEGA_COLUMNS], ['Pricing'], ['Blog'], ['Contact']], mods: ['sticky'], design: 'sticky' }) },
  { name: 'Two rows: announcement on top', description: 'A one-line message above the header. Visitors can close it.',
    html: nav({ items: [['Product', MEGA_FEATURED], ['Pricing'], ['Blog'], ['Contact']], announce: 'Our spring release is here. <a href="/blog">See what is new</a>', design: 'announce' }) },
  { name: 'Two rows: contact details on top', description: 'Phone, email and opening hours in a slim bar above the menu. For local businesses.',
    html: nav({ items: [['Treatments'], ['Our team'], ['Prices'], ['Locations'], ['Contact']], end: '<a class="lib-btn lib-btn--primary lib-btn--sm" href="/book">Book an appointment</a>', mods: ['utility'],
      top: `<div class="lib-nav__topline"><a href="tel:+15551234567">${icon('phone')} (555) 123-4567</a><a href="mailto:hello@example.com">${icon('mail')} hello@example.com</a><span>${icon('clock')} Mon to Sat, 8am to 6pm</span></div><div class="lib-nav__topline">${['fb', 'ig'].map(s => `<a href="#" aria-label="${s === 'fb' ? 'Facebook' : 'Instagram'}">${icon(s)}</a>`).join('')}</div>` }) },
  { name: 'Menu button with side drawer', description: 'A menu button on every screen size opens the links in a drawer from the side.',
    html: nav({ items: [['Home'], ['Work'], ['Services'], ['About'], ['Contact']], mods: ['drawer'], design: 'drawer' }) },
  { name: 'Dark bar', description: 'A dark header with a mega menu. The text turns light by itself.',
    html: nav({ items: [['Platform', MEGA_ICONS], ['Solutions', megaTabs()], ['Pricing'], ['Docs']], mods: ['dark'], design: 'dark' }) },
  { name: 'Brand colour bar', description: 'The whole bar in your main colour, white text and an outlined button.',
    html: nav({ items: [['Programs'], ['Admissions'], ['Campus life'], ['Research'], ['News']], end: '<a class="lib-btn lib-btn--light lib-btn--sm" href="/apply">Apply now</a>', mods: ['brand'] }) },
  { name: 'Floating pill', description: 'A rounded bar that floats with space around it, on a soft glass background.',
    html: nav({ items: [['Features'], ['Pricing'], ['Changelog'], ['Docs']], end: '<a class="lib-btn lib-btn--primary lib-btn--sm lib-btn--pill" href="/signup">Try it free</a>', mods: ['floating', 'mdrawer'] }) },
  { name: 'Logo in the middle, links each side', description: 'Links on the left, logo centred, more links and a button on the right. Elegant for restaurants and hotels.',
    html: nav({ items: [['Menu'], ['Wine'], ['Private dining']], end: '<a class="lib-nav__link" href="/visit">Visit</a><a class="lib-btn lib-btn--outline lib-btn--sm" href="/book">Reserve a table</a>', mods: ['middle'], brandHtml: brand('Maison') }) },
  { name: 'Minimal: menu button and one action', description: 'Just the logo, one button and a menu button. Calm portfolio and agency sites.',
    html: nav({ items: [['Work'], ['Approach'], ['Studio'], ['Journal'], ['Contact']], end: '<a class="lib-btn lib-btn--primary lib-btn--sm" href="/contact">Start a project</a>', mods: ['drawer', 'minimal'] }) },
  { name: 'Shop: search, account and cart', description: 'Logo and search on top, categories below, with account and cart icons that stay on phones.',
    html: nav({ items: [['New in'], ['Women', MEGA_SHOP], ['Men', MEGA_SHOP.replace('Clothing', 'Menswear')], ['Home'], ['Sale', '', { href: '/sale' }]].map(x => x[1] === '' ? [x[0], undefined, x[2]] : x), end: searchForm('Search products'), mods: ['shop', 'mdrawer'],
      icons: iconBtn('user', 'Account') + iconBtn('heart', 'Saved') + iconBtn('bag', 'Basket', '2') }) },
  { name: 'With language picker', description: 'A small language menu beside the button. Each language links to its own pages.',
    html: nav({ items: [['Solutions'], ['Industries'], ['Insights'], ['About us']], end: lang() + '<a class="lib-btn lib-btn--primary lib-btn--sm" href="/contact">Contact us</a>', mods: ['mdrawer'] }) },
  { name: 'Underlined current page', description: 'Quiet links with a line under the page you are on.',
    html: nav({ items: [['Overview', null, { current: true, href: '/' }], ['Features'], ['Integrations'], ['Pricing'], ['Support']], mods: ['underline'] }) },
  { name: 'Sidebar navigation', description: 'A fixed column on the left on wide screens (the page moves over), a top bar with a menu button on phones. For apps and docs.',
    html: nav({ items: [['Dashboard', null, { icon: 'home', current: true, href: '/' }], ['Projects', null, { icon: 'folder' }], ['Reports', null, { icon: 'chart' }], ['Team', null, { icon: 'users' }], ['Calendar', null, { icon: 'calendar' }], ['Settings', null, { icon: 'settings' }]],
      end: '<a class="lib-btn lib-btn--primary lib-btn--sm" href="/new">New project</a>', mods: ['sidebar'] }) },
  { name: 'App style: tab bar on phones', description: 'A normal header on wide screens; on phones, the main links sit in a bar at the bottom, in thumb reach.',
    html: nav({ items: [['Home', null, { current: true, href: '/' }], ['Search'], ['Shop'], ['Account']], end: 'cta', mods: ['tabbar'], after: '\n  ' + tabbar }) },
  { name: 'Docs: search, version and code link', description: 'For documentation: wide search, a version menu and a link to the code.',
    html: nav({ items: [['Guides'], ['Reference'], ['Examples'], ['Changelog']], end: searchForm('Search docs  /') + `<details class="lib-dd lib-dd--end" data-lib-dd><summary class="lib-nav__link">v4.2</summary><div class="lib-dd__menu"><a class="lib-dd__item" href="/docs/" aria-current="true">v4.2 (latest)</a><a class="lib-dd__item" href="/docs/v3/">v3.9</a><a class="lib-dd__item" href="/docs/v2/">v2.x</a></div></details><a class="lib-iconbtn" href="#" aria-label="Source code">${icon('gh')}</a>`, mods: ['search', 'mdrawer'] }) },
  { name: 'Small dropdowns', description: 'Compact dropdown lists under the menu items, for sites with a few pages under each.',
    html: nav({ items: [['Product', DROPDOWN(), { small: true }], ['Company', DROPDOWN(['About', 'Careers', 'Press', 'Contact']), { small: true }], ['Pricing'], ['Blog']] }) },
  { name: 'Bordered bar with icons', description: 'Each link has a small icon, the bar a line top and bottom.',
    html: nav({ items: [['Home', null, { icon: 'home', href: '/' }], ['Menu', null, { icon: 'coffee' }], ['Find us', null, { icon: 'pin' }], ['Order', null, { icon: 'bag' }]], end: '<a class="lib-btn lib-btn--primary lib-btn--sm" href="/order">Order ahead</a>', mods: ['bordered'], brandHtml: brand('Corner Café') }) },
].map(b => ({ ...b, category: 'Navigation bars', size: 'nav' }));

// ---------------------------------------------------------------- mega menus (ready-made)
export const MEGAS = [
  { name: 'Link columns', description: 'Four columns of links under one menu item.',
    html: nav({ items: [['Product', MEGA_COLUMNS], ['Solutions', MEGA_COLUMNS.replace('Platform', 'By team')], ['Pricing'], ['Blog']] }) },
  { name: 'Columns with a featured story', description: 'Link columns plus a featured card with a picture.',
    html: nav({ items: [['Resources', MEGA_FEATURED], ['Product', MEGA_COLUMNS], ['Pricing'], ['Contact']] }) },
  { name: 'Icons and descriptions', description: 'Each item has an icon, a title and one line about it, with a footer link.',
    html: nav({ items: [['Features', MEGA_ICONS], ['Customers'], ['Pricing'], ['Docs']] }) },
  { name: 'Tabbed categories', description: 'Categories on the left; hover or use the arrow keys to switch what shows on the right.',
    html: nav({ items: [['Solutions', megaTabs()], ['Product', MEGA_ICONS], ['Pricing'], ['About']] }) },
  { name: 'Product pictures', description: 'A card with a picture for each category. Made for shops.',
    html: nav({ items: [['Furniture', MEGA_PRODUCTS], ['Rooms'], ['Inspiration'], ['Stores']], end: 'none', icons: iconBtn('search', 'Search') + iconBtn('bag', 'Basket', '1'), mods: ['mdrawer'] }) },
  { name: 'Features with a trial offer', description: 'Six features beside a promotion with a button.',
    html: nav({ items: [['Product', MEGA_PROMO], ['Solutions'], ['Pricing'], ['Resources']] }) },
  { name: 'Resources with latest articles', description: 'Resource types on the left, the newest articles with pictures on the right.',
    html: nav({ items: [['Product'], ['Resources', MEGA_RESOURCES], ['Pricing'], ['Company']] }) },
  { name: 'Shop departments with tiles', description: 'Three columns of categories and two picture tiles for offers.',
    html: nav({ items: [['Women', MEGA_SHOP], ['Men', MEGA_SHOP.replace('Clothing', 'Menswear')], ['Kids'], ['Sale']], icons: iconBtn('user', 'Account') + iconBtn('bag', 'Basket', '3'), end: 'none', mods: ['mdrawer'] }) },
  { name: 'Compact list with icons', description: 'A narrow panel under the item instead of the full width.',
    html: nav({ items: [['Learn', DROP_ICONS, { small: true, cls: 'lib-mega--list' }], ['Product'], ['Pricing'], ['Contact']] }) },
  { name: 'By industry and by role', description: 'Two groups side by side, each with icons, and a footer link.',
    html: nav({ items: [['Solutions', MEGA_INDUSTRY], ['Platform', MEGA_ICONS], ['Customers'], ['Pricing']] }) },
  { name: 'Agency: columns and contact', description: 'Service, work and studio links, with email and phone in the last column.',
    html: nav({ items: [['Studio', MEGA_CONTACT], ['Work'], ['Journal']], end: 'cta' }) },
  { name: 'Dark mega panel', description: 'A dark header whose panel stays dark too.',
    html: nav({ items: [['Platform', MEGA_PROMO], ['Developers', MEGA_ICONS], ['Pricing'], ['Docs']], mods: ['dark'], design: 'dark' }) },
].map(b => ({ ...b, category: 'Mega menus', size: 'nav' }));

// ---------------------------------------------------------------- menus: dropdowns, flyouts, tabs, crumbs, pages, side menus
const wrapBit = (kind, inner, cls = '') => `<div class="lib-bit${cls ? ' ' + cls : ''}" data-lib="${kind}"${/data-lib-dd|data-lib-tabs/.test(inner) ? ' data-lib-js' : ''}>${inner}</div>`;
const ddItems = items => items.map(([ic, t]) => t === '-' ? '<hr class="lib-dd__sep">' : `<a class="lib-dd__item" href="#">${ic ? icon(ic) : ''}${t}</a>`).join('');
const tabsBox = (labels, panels, cls = '') => {
  const n = uid('tab');
  return `<div class="lib-tabs${cls}" data-lib-tabs><div class="lib-tabs__list" role="tablist" aria-label="Sections">${labels.map((t, i) => `<button class="lib-tabs__tab" type="button" role="tab" id="${n}-t${i}" aria-controls="${n}-p${i}" aria-selected="${i ? 'false' : 'true'}">${t}</button>`).join('')}</div>
  ${panels.map((p, i) => `<div class="lib-tabs__panel" role="tabpanel" id="${n}-p${i}" aria-labelledby="${n}-t${i}" tabindex="0"${i ? ' hidden' : ''}>${p}</div>`).join('')}</div>`;
};
const PANELS = [
  '<h3 class="lib-h3">Plan the work</h3><p class="lib-text">Turn ideas into a plan the whole team can see: goals, owners and dates in one place.</p>',
  '<h3 class="lib-h3">Track progress</h3><p class="lib-text">Every task shows where it stands. Blockers surface on their own, before they become late.</p>',
  '<h3 class="lib-h3">Share results</h3><p class="lib-text">Send a clear update in one click: what shipped, what moved and what is next.</p>',
];

export const MENUS = [
  { name: 'Dropdown button', description: 'A button that opens a short list of actions. Works without JavaScript.',
    html: wrapBit('menu', `<details class="lib-dd" data-lib-dd><summary class="lib-btn lib-btn--outline">Options ${icon('chevron')}</summary><div class="lib-dd__menu">${ddItems([['edit', 'Rename'], ['copy', 'Duplicate'], ['share', 'Share'], ['download', 'Export as PDF'], [0, '-'], ['trash', 'Delete']])}</div></details>`) },
  { name: 'Dropdown with descriptions', description: 'Each choice has an icon and a line about it.',
    html: wrapBit('menu', `<details class="lib-dd" data-lib-dd><summary class="lib-btn lib-btn--primary">Create new ${icon('chevron')}</summary><div class="lib-dd__menu lib-dd__menu--wide">${[['file', 'Document', 'Write and format text together.'], ['grid', 'Board', 'Move cards across columns.'], ['calendar', 'Timeline', 'Plan work across weeks.']].map(([ic, t, d]) => `<a class="lib-dd__item lib-dd__item--rich" href="#">${ico(ic, ' lib-icon--sm')}<span><strong>${t}</strong><small>${d}</small></span></a>`).join('')}</div></details>`) },
  { name: 'Flyout submenu', description: 'A menu whose items open a second menu to the side.',
    html: wrapBit('menu', `<details class="lib-dd" data-lib-dd><summary class="lib-btn lib-btn--outline">Browse ${icon('chevron')}</summary><div class="lib-dd__menu">
  <details class="lib-dd lib-dd--sub" data-lib-dd><summary class="lib-dd__item">${icon('folder')}Collections</summary><div class="lib-dd__menu">${ddItems([[0, 'Spring 2026'], [0, 'Best sellers'], [0, 'Gift ideas']])}</div></details>
  <details class="lib-dd lib-dd--sub" data-lib-dd><summary class="lib-dd__item">${icon('tag')}Categories</summary><div class="lib-dd__menu">${ddItems([[0, 'Chairs'], [0, 'Lamps'], [0, 'Rugs'], [0, 'Tableware']])}</div></details>
  ${ddItems([['star', 'Top rated'], ['gift', 'Gift cards']])}</div></details>`) },
  { name: 'Tabs: underline', description: 'Switch between panels of content. Arrow keys move between tabs.',
    html: wrapBit('menu', tabsBox(['Plan', 'Track', 'Share'], PANELS)) },
  { name: 'Tabs: pills', description: 'Rounded tabs on a soft background, like a segmented switch.',
    html: wrapBit('menu', tabsBox(['Monthly', 'Quarterly', 'Yearly'], ['<p class="lib-text">Reports land in your inbox on the first Monday of every month.</p>', '<p class="lib-text">A deeper review each quarter, with trends and a short summary for the board.</p>', '<p class="lib-text">One year in one page: what grew, what changed and where to focus next.</p>'], ' lib-tabs--pills')) },
  { name: 'Tabs: vertical', description: 'Tabs in a column on the left, the panel on the right. Stacks on phones.',
    html: wrapBit('menu', tabsBox(['Account', 'Notifications', 'Billing', 'Security'], ['<h3 class="lib-h3">Account</h3><p class="lib-text">Your name, email and the address on your invoices.</p>', '<h3 class="lib-h3">Notifications</h3><p class="lib-text">Choose which emails you get and how often.</p>', '<h3 class="lib-h3">Billing</h3><p class="lib-text">Your plan, payment method and past invoices.</p>', '<h3 class="lib-h3">Security</h3><p class="lib-text">Password, two-step sign-in and active sessions.</p>'], ' lib-tabs--vertical')) },
  { name: 'Breadcrumbs', description: 'Where this page sits in the site, with arrows between the steps.',
    html: wrapBit('menu', `<nav class="lib-crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Home</a></li><li><a href="/guides">Guides</a></li><li><a href="/guides/getting-started">Getting started</a></li><li><span aria-current="page">Invite your team</span></li></ol></nav>`) },
  { name: 'Breadcrumbs with home icon', description: 'A home icon first and slashes between the steps.',
    html: wrapBit('menu', `<nav class="lib-crumbs lib-crumbs--slash" aria-label="Breadcrumb"><ol><li><a href="/" aria-label="Home">${icon('home')}</a></li><li><a href="/shop">Shop</a></li><li><a href="/shop/lighting">Lighting</a></li><li><span aria-current="page">Arc floor lamp</span></li></ol></nav>`) },
  { name: 'Pagination: numbers', description: 'Page numbers with previous and next. The current page is marked for screen readers.',
    html: wrapBit('menu', `<nav class="lib-pages" aria-label="Pages"><a class="lib-pages__step" href="?page=2" rel="prev">${icon('chevronLeft')}<span>Previous</span></a><ul>${['1', '2', '3', '4', '…', '12'].map(p => p === '…' ? '<li><span class="lib-pages__gap">…</span></li>' : `<li><a href="?page=${p}"${p === '3' ? ' aria-current="page"' : ''}>${p}</a></li>`).join('')}</ul><a class="lib-pages__step" href="?page=4" rel="next"><span>Next</span>${icon('chevronRight')}</a></nav>`) },
  { name: 'Pagination: previous and next', description: 'Two big links with the titles of the pages before and after. For articles and docs.',
    html: wrapBit('menu', `<nav class="lib-pager" aria-label="More articles"><a href="#" rel="prev"><small>${icon('back')} Previous</small><strong>Setting up your workspace</strong></a><a href="#" rel="next"><small>Next ${icon('arrow')}</small><strong>Inviting your team</strong></a></nav>`) },
  { name: 'Side menu: documentation', description: 'Groups of links with the current page marked; groups fold open and shut.',
    html: wrapBit('menu', `<nav class="lib-side" aria-label="Documentation">${[['Getting started', ['Introduction', 'Installation', 'Your first project'], 1], ['Guides', ['Pages and blocks', 'Publishing', 'Shared parts', 'Forms'], 0], ['Reference', ['Settings', 'Keyboard shortcuts', 'Glossary'], 0]].map(([g, links, open]) => `<details class="lib-side__group"${open ? ' open' : ''}><summary>${g}</summary><ul>${links.map((l, i) => `<li><a href="#"${open && i === 1 ? ' aria-current="page"' : ''}>${l}</a></li>`).join('')}</ul></details>`).join('')}</nav>`, ' lib-bit--side') },
  { name: 'Side menu: account with counts', description: 'Icons, labels and small counts, for account and dashboard pages.',
    html: wrapBit('menu', `<nav class="lib-side lib-side--icons" aria-label="Account"><ul>${[['user', 'Profile', ''], ['bag', 'Orders', '3'], ['heart', 'Saved', '12'], ['pin', 'Addresses', ''], ['card', 'Payment', ''], ['bell', 'Notifications', '2'], ['settings', 'Settings', '']].map(([ic, t, c], i) => `<li><a href="#"${i === 1 ? ' aria-current="page"' : ''}>${icon(ic)}<span>${t}</span>${c ? `<span class="lib-count">${c}</span>` : ''}</a></li>`).join('')}</ul></nav>`, ' lib-bit--side') },
  { name: 'On this page', description: 'A table of contents for long pages. Links jump to the headings.',
    html: wrapBit('menu', `<nav class="lib-toc" aria-label="On this page"><p class="lib-toc__title">On this page</p><ul>${['Overview', 'Before you start', 'Step 1: Connect your account', 'Step 2: Import your data', 'Troubleshooting'].map((t, i) => `<li><a href="#section-${i + 1}"${i === 2 ? ' aria-current="true"' : ''}>${t}</a></li>`).join('')}</ul></nav>`, ' lib-bit--side') },
  { name: 'Steps of a process', description: 'Shows which steps are done, the current one and what is left. For checkouts and sign-ups.',
    html: wrapBit('menu', `<nav aria-label="Checkout steps"><ol class="lib-progress">${['Basket', 'Delivery', 'Payment', 'Confirm'].map((t, i) => `<li class="${i < 2 ? 'is-done' : i === 2 ? 'is-current' : ''}"${i === 2 ? ' aria-current="step"' : ''}><span>${i < 2 ? icon('check') : i + 1}</span>${t}${i < 2 ? '<span class="lib-sr"> (done)</span>' : ''}</li>`).join('')}</ol></nav>`) },
  { name: 'Footer link menu', description: 'Four short columns of links, for the bottom of a page or a site map.',
    html: wrapBit('menu', `<nav class="lib-linkcols" aria-label="Site map">${[['Product', ['Features', 'Pricing', 'Integrations', 'Changelog']], ['Company', ['About', 'Careers', 'Press', 'Contact']], ['Resources', ['Blog', 'Guides', 'Help center', 'Status']], ['Legal', ['Privacy', 'Terms', 'Cookies', 'Accessibility']]].map(([t, l]) => `<div><h4>${t}</h4><ul>${l.map(x => `<li><a href="#">${x}</a></li>`).join('')}</ul></div>`).join('')}</nav>`) },
].map(b => ({ ...b, category: 'Menus', size: 'small' }));
