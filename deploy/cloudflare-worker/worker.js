// One domain for the docs and the CMS: a Cloudflare Worker in front of it.
//
//   https://example.com/cms…   the CMS admin (ADMIN_PATH = '/cms' in cms-config.py)
//   https://example.com/…      everything else: the documentation, hosted by Mintlify
//
// The CMS also answers a few addresses at the root of the domain: Google sign-in (registered with Google),
// form submissions, the analytics endpoint and invitations. They go to the CMS too.
//
// Settings (wrangler.toml [vars], or the Worker's Settings → Variables in the Cloudflare dashboard):
//   CMS_ORIGIN    where the CMS answers, e.g. https://cms-origin.example.com (a Cloudflare Tunnel to 127.0.0.1:8765)
//   CMS_PATH      the CMS's ADMIN_PATH, default /cms
//   DOCS_ORIGIN   the Mintlify site, e.g. https://your-project.mintlify.site
//   ORIGIN_SECRET optional (npx wrangler secret put ORIGIN_SECRET): sent to the CMS as X-Origin-Secret, so a firewall
//                 rule on CMS_ORIGIN can refuse every request that did not come through this Worker

const CMS_ROOT_PATHS = ['/api/auth/google', '/api/auth/google/callback'];   // exact paths
const CMS_ROOT_PREFIXES = ['/_forms/', '/_cms/', '/_team/'];                // forms, analytics and site files, invitations

function under(path, prefix) {
  return path === prefix || path.startsWith(prefix + '/');
}

function goesToCms(path, cmsPath) {
  return under(path, cmsPath) || under(path, '/admin')        // /admin: older links, which the CMS sends on to CMS_PATH
    || CMS_ROOT_PATHS.includes(path) || CMS_ROOT_PREFIXES.some(p => path.startsWith(p));
}

function forward(request, origin, extraHeaders) {
  const url = new URL(request.url);
  const target = new URL(url.pathname + url.search, origin);
  const headers = new Headers(request.headers);
  headers.set('X-Forwarded-Host', url.host);
  headers.set('X-Forwarded-Proto', 'https');
  const ip = request.headers.get('CF-Connecting-IP');
  if (ip) headers.set('X-Forwarded-For', ip);
  for (const [k, v] of Object.entries(extraHeaders || {})) headers.set(k, v);
  const hasBody = !['GET', 'HEAD'].includes(request.method);
  // redirect: 'manual' hands the origin's own redirects (/admin -> /cms, sign-in) to the browser unchanged
  return fetch(target, { method: request.method, headers, body: hasBody ? request.body : null, redirect: 'manual' });
}

export default {
  async fetch(request, env) {
    const cmsPath = '/' + String(env.CMS_PATH || '/cms').replace(/^\/+|\/+$/g, '');
    const path = new URL(request.url).pathname;
    if (goesToCms(path, cmsPath)) {
      return forward(request, env.CMS_ORIGIN, env.ORIGIN_SECRET ? { 'X-Origin-Secret': env.ORIGIN_SECRET } : {});
    }
    const docsHost = new URL(env.DOCS_ORIGIN).host;
    return forward(request, env.DOCS_ORIGIN, { Host: docsHost });
  },
};
