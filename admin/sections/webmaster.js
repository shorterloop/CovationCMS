// Search engines (features/webmaster.py): three tabs inside Website health. Adds no section of its own.
//   /admin/health/google       Google insights: Search Console, PageSpeed, URL inspection, recommendations
//   /admin/health/submit       Submit to search engines: IndexNow, Bing Webmaster Tools, Google sitemaps, history
//   /admin/health/connections  Connections: Claude, Search Console, PageSpeed, Bing, IndexNow
import { registerHealthTab } from './health.js';

registerHealthTab({ id: 'google', label: 'Google insights', order: 60, perm: 'webmaster.view', view: (body, ctx) => import('../health/google.js').then(m => m.view(body, ctx)) });
registerHealthTab({ id: 'submit', label: 'Submit to search engines', order: 70, perm: 'webmaster.view', view: (body, ctx) => import('../health/submit.js').then(m => m.view(body, ctx)) });
registerHealthTab({ id: 'connections', label: 'Connections', order: 80, perm: 'webmaster.view', view: (body, ctx) => import('../health/connections.js').then(m => m.view(body, ctx)) });

export default [];
