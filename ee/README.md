# Paid features (`ee/`)

Code in this folder is under the Covation CMS Commercial License (`LICENSE` in
this folder), not the Functional Source License that covers the rest of the
repository. Running it for a live site needs a Covation CMS subscription.

Here now:

* The Sites control panel (`ee/sites/`): several separate sites on one server,
  from one screen. `python3 ee/sites/panel.py`, and see
  `docs/self-hosting/several-sites.mdx`.

Planned here:

* A/B testing
* Multivariate testing

Rules for this folder:

* Community features (everything outside `ee/`) never import from `ee/`, so
  the CMS works without it.
* `ee/` code may import community code.
