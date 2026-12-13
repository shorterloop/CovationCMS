// URLs (features/urls.py): one tab inside Website health. Adds no section of its own.
//   /admin/health/urls  Addresses, canonicals, the sitemap, redirects, URL checks, the trailing slash, rollbacks
import { registerHealthTab } from './health.js';

registerHealthTab({ id: 'urls', label: 'URLs', order: 65, perm: 'site.view', view: (body, ctx) => import('../health/urls.js').then(m => m.view(body, ctx)) });

export default [];
