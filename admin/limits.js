// Length limits in the editors: how many words a headline, a button, a card and so on may have, counted while somebody types.
// The server (features/_guidelines_limits.py) has the values and checks them; partOf() here and kind() there are the same.
import { api } from './common.js';

const BUTTON = /(?:^|[-_])(?:btn|button|cta)(?:$|[-_])/i;
const CARD = /(?:^|[-_])card(?:$|[-_])/i;
const LEAD = /(?:^|[-_])(?:lead|lede|intro|subtitle|subhead|subheading|standfirst|tagline)(?:$|[-_])/i;

let known = null;
// The parts that have a limit now; none when limits are off. Asked for once, and again after they were changed.
export function limits() {
  known = known || api('guidelines/limits').then(d => (d.on ? d.parts.filter(p => p.on && (p.max || p.min)) : [])).catch(() => { known = null; return []; });
  return known;
}
export const forgetLimits = () => { known = null; };

export const countWords = text => String(text || '').split(/\s+/).filter(w => /[\p{L}\p{N}]/u.test(w)).length;

function kindOf(el, parts) {
  const tag = el.tagName.toLowerCase(), cls = [...el.classList];
  const named = [...parts].sort((a, b) => !!b.own - !!a.own).find(p => p.classes.some(c => cls.includes(c)));
  if (named) return named;
  const by = id => parts.find(p => p.id === id) || null;
  if (tag === 'h1') return by('headline');
  if (tag === 'h2' || tag === 'h3') return by('heading');
  if (tag === 'a' || tag === 'button') return !el.hasAttribute('aria-expanded') && (cls.some(c => BUTTON.test(c)) || (tag === 'button' && !cls.length)) ? by('button') : null;
  if (tag === 'p') {
    for (let a = el.parentElement; a; a = a.parentElement) if ([...a.classList].some(c => CARD.test(c))) return by('card');
    const before = el.previousElementSibling;
    if (cls.some(c => LEAD.test(c)) || (before && before.tagName === 'H1' && !el.parentElement.closest('article'))) return by('intro');
  }
  return null;
}

// The part el is or sits in: { el, part }, or null.
export function partOf(el, parts) {
  for (let a = el; a && a.tagName !== 'BODY'; a = a.parentElement) {
    const part = kindOf(a, parts);
    if (part) return { el: a, part };
  }
  return null;
}

// What a counter says: { text: '14 of 12 words', off: whether it is outside the limit }
export function lengthOf(text, part) {
  const n = countWords(text), off = !!((part.max && n > part.max) || (part.min && n && n < part.min));
  if (part.max) return { text: `${n} of ${part.max} words${part.min && n && n < part.min ? `, at least ${part.min}` : ''}`, off };
  return { text: `${n} word${n === 1 ? '' : 's'}, at least ${part.min}`, off };
}
