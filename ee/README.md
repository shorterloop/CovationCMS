# Paid features (`ee/`)

Code in this folder is under the Covation CMS Commercial License (`LICENSE` in
this folder), not the Functional Source License that covers the rest of the
repository. Running it for a live site needs a Covation CMS subscription.

Planned here:

* A/B testing
* Multivariate testing

Rules for this folder:

* Community features (everything outside `ee/`) never import from `ee/`, so
  the CMS works without it.
* `ee/` code may import community code.
