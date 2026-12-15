# Docs and CMS on one domain

A Cloudflare Worker that serves documentation hosted by Mintlify at the root of a domain and the CMS admin under
`/cms` (the CMS's `ADMIN_PATH`). Set-up steps: https://covationlabs.com/self-hosting/one-domain
(or `docs/self-hosting/one-domain.mdx` in this repository).

Try it locally against a running CMS and `mint dev`:

    npx wrangler@3 dev --var CMS_ORIGIN:http://127.0.0.1:8765 --var DOCS_ORIGIN:http://localhost:3000 --var CMS_PATH:/cms
