# Customer logos

Each company's own logo, kept as the company draws it. Downloaded on 2026-12-12; served from here so
web2 works from file://. Files ending in `-dark` are for the dark theme: the dark ink turns white,
the brand colours stay.

| Company | Source | Changes |
|---|---|---|
| Untappd | business.untappd.com, `images/utfb-logo.svg` (Untappd for Business) | The "for Business" line is cropped off, leaving the UNTAPPD™ wordmark |
| Sprinklr | sprinklr.com header, inline SVG burst and wordmark | Joined into one file, spaced as on sprinklr.com |
| miHoYo | mihoyo.com, `_nuxt/img/m-logo.3fdead4.png` | Trimmed to the ink; no dark copy needed (its blue reads on dark) |
| Lithic | lithic.com header, inline SVG | `currentColor` set to black (white for dark) |
| R1 RCM | careers.r1rcm.com header, `R1-Logo-Black` PNG | Trimmed to the ink |
| QNu Labs | qnulabs.com header, inline SVG | Fixed 68×25 box removed so it keeps its own proportions |
| Cimpress | cimpress.com, `ss-logo-cimpress-1.svg` | Dark copy: grey lettering white |
| Hexagon | Wikimedia Commons `Hexagon_AB_Logo_Color.svg`, drawn from Hexagon's brand portal (bynder.hexagon.com); hexagon.com refuses automated requests | viewBox added so it scales |
| Ascendion | ascendion.com header, `ascendion-logo-white.svg` (the only version it publishes) | Light-theme copy is the same mark in black |

# Integration logos (`integrations/`)

The tools' logos as shorterloop.com serves them on its integrations page (`/integrations/*.svg|png`), copied from the
site mirror on 2026-12-12 without changes. Checked: no scripts, event handlers or external references in the SVGs.
