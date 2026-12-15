# web2 overnight redesign plan (from 2026-12-12)

Mandate: redesign every page with the installed skills (frontend-design, design-taste-frontend,
impeccable, hallmark, web-design-guidelines). Content, layout and design may change. Product and
solutions pages come first. Thin pages get richer, using real product screenshots from the demo
workspace (read-only). Fix every audit typo. Legal contact is mailto:legal@shorterloop.com.

Constraints: existing tokens and Geist only; file:// works; no hotlinked logos; no invented facts,
metrics, logos or testimonials; home/header/footer stay; never publish or touch the live CMS.

## Order
1. Audit text fixes (typos, {{braces}}, spliced sentences, counters, brand names, legal mailto).
2. One error colour for form errors (tell the other session: forms are theirs).
3. Responsive: security table, labs 320-390, header 821-1180, long H1s, 44px targets, 16px inputs.
4. Product screenshots -> assets/images/product/ (checked for personal data).
5. Council briefs per template (messaging, visual anti-slop, a11y, copy).
6. Redesign: capabilities x8, solutions x15, product-integrity x3, product-management, sage,
   pricing; then compare/alternatives, security, labs, resources/guides/white papers, contact/
   demo/design-partner, org-chart, failure pages, roi/break-even, how-you-work, access,
   booking-confirmation, authors/categories, legal.
7. Closing CTA on every page that lacks one.

## Checks after each batch
build.py; screenshots 1440/390/dark; contrast.js, heads.js, over.js (absolute root); sloplint;
words.py.

## Status
- Done: audit typos; legal mailto; council briefs (messaging, visual, a11y, copy) applied: copy edits, one CTA set,
  jargon on first use, product labels for evidence states; real screenshots (Lumen sample product) in every capability,
  solutions, Sage and product-management hero, a second one mid-page on solutions; solutions card walls -> ruled rows,
  stepper; capability arrow rows -> stepper; walkthroughs restored; closing band on every page; a11y CSS + markup;
  theme-color; no mono/caps labels on inner pages; H3 16px.
- Done (batch 2): Resources library links; author read times from each post; 404.html (noindex); sales-led-teams
  canonical -> solutions/sales-led; booking-confirmation hero grid; spaced-hyphen dashes; em dashes on marketing
  pages (tools/w2/dashes.json); contrast light+dark, headings and overflow checked on all 77 pages.
- Left as is, on purpose: long product pages (every section carries its own content); essays keep their em dashes;
  Labs "Live" status for Career OS / OST App (no proof either way).
- Needs the owner: GDPR facts for security, EUR vs USD on make-better-product-investments, Solveo as a real customer,
  framework post lists missing on the live CMS, 404 served at deep URLs needs absolute links on the host.
