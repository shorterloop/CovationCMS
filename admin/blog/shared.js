// Shared state and helpers for the blog, resources and glossary screens.
import { aboutHere, api, esc } from '../common.js';

export const COLL = {
  posts: { label: 'Blog', one: 'post', One: 'Post', many: 'posts', section: 'blog' },
  resources: { label: 'Resources', one: 'resource', One: 'Resource', many: 'resources', section: 'resources' },
  glossary: { label: 'Glossary', one: 'term', One: 'Term', many: 'terms', section: 'glossary' },
};

export const STATUS = {
  draft: ['Draft', ''], review: ['In review', 'badge-warn'], scheduled: ['Scheduled', 'badge-brand'], published: ['Published', 'badge-ok'],
};
export const statusBadge = s => `<span class="badge ${STATUS[s]?.[1] || ''}">${STATUS[s]?.[0] || esc(s)}</span>`;

let metaPromise = null;
export function meta(refresh = false) {
  if (refresh || !metaPromise) metaPromise = api('blog/meta').catch(err => { metaPromise = null; throw err; });
  return metaPromise;
}

export const catName = (m, slug) => (m.categories.find(c => c.slug === slug) || {}).name || slug;
export const authorName = (m, slug) => (m.authors.find(a => a.slug === slug) || {}).name || slug;

export function fmtDate(iso) {
  if (!iso) return '';
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
}

// "2026-12-11T10:00:00Z" <-> the local value of <input type="datetime-local">
export function toLocalInput(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  const p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}
export const fromLocalInput = v => (v ? new Date(v).toISOString().replace(/\.\d+Z$/, 'Z') : '');

// Site-root addresses in the editor show the drafts, like the page editor does.
export const toPreview = html => String(html || '').replace(/(\s(?:src|poster)=["'])\/(?!\/|preview\/|admin\/preview\/)/g, '$1/admin/preview/');
export const fromPreview = html => String(html || '').replace(/(\s(?:src|poster)=["'])\/(?:admin\/)?preview\//g, '$1/');
export const previewSrc = url => (url && url.startsWith('/') && !url.startsWith('//') && !/^\/(admin\/)?preview\//.test(url) ? '/admin/preview' + url : url);

// Waits for a background job, calling onStep with its state.
export async function waitJob(id, onStep) {
  for (;;) {
    const j = await api('jobs?id=' + encodeURIComponent(id));
    onStep && onStep(j);
    if (j.state !== 'running') return j;
    await new Promise(r => setTimeout(r, 500));
  }
}

// AI, when the AI feature is there and set up. Resolves with the text, or throws with a readable message.
let aiState = null;
export async function aiReady() {
  if (aiState) return aiState;
  try {
    const ig = await api('integrations');
    aiState = ig && ig.ai && ig.ai.configured ? 'ready' : 'nokey';
  } catch (e) { aiState = 'unknown'; }
  return aiState;
}
export async function askAI(instruction, { text, html, mode = 'text' } = {}) {
  const state = await aiReady();
  if (state === 'nokey') throw new Error('AI is not set up: add ANTHROPIC_API_KEY to the .env file on the server, then restart the CMS.');
  try {
    const r = await api('ai/complete', { method: 'POST', json: { ...aboutHere(), instruction, text, html, mode, task: 'blog' } });
    return r.result ?? r.text ?? '';
  } catch (err) {
    if (err.status === 404) throw new Error('AI is not available in this version of the CMS yet.');
    throw err;
  }
}
