# Paid features (`ee/`)

Code in this folder is under the Covation CMS Commercial License (`LICENSE` in
this folder), not the Functional Source License that covers the rest of the
repository. Running it for a live site needs a Covation CMS subscription.

Here now:

* Several sites (`ee/sites/`): the CMS runs more sites next to its own, with one
  sign-in. Switched on in Settings → Advanced, off until then. Or a control
  panel on its own: `python3 ee/sites/panel.py`. See
  `docs/self-hosting/several-sites.mdx`.

Planned here:

* A/B testing
* Multivariate testing

Rules for this folder:

* Community features (everything outside `ee/`) never import from `ee/`, so
  the CMS works without it. A paid feature plugs in as `ee/<name>/feature.py`,
  which the CMS loads like the modules in `features/` when the file is there.
* `ee/` code may import community code.
