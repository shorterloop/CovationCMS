# Content inventory

web2 holds every page of the copy of shorterloop.com (`../shorterloop.com-mirror`): 77 pages. The text of each page is checked against the copy by `node tools/parity.js`. That script opens both versions through `file://`, reads each line of visible text, including text that is only shown after a click (tabs, accordions, tool states), and lists any line web2 lacks.

**Result: 7,287 lines of text across 77 pages. 76 pages carry every line word for word. On the home page, the user reworded 7 lines (web1's hero, the brand-wall heading) and removed 46 (the copy's hero lede and app preview), and the sections below the logo wall were rewritten shorter (35 lines cut, every link kept); all three lists are in `tools/parity-exempt.json`. No other line is missing.** The per-page reports are `tools/parity-report.json` and, for the home page after the hero work, `tools/parity-report.partial.json`.

## Pages

"Lines" counts the text lines found in the copy of shorterloop.com. Each one is present in web2. "Works here" lists what runs inside web2 itself, with no server.

### Home and product

| Page | Lines | Works here |
|---|---:|---|
| `/` | 286 | web1's hero with its compact floating cards and autoplaying film, the brand wall, the Sage session (plays and replays), feature tours |
| `/capabilities` | 145 | Capability tabs |
| `/capabilities/strategize` | 121 | Feature tour |
| `/capabilities/discover` | 172 | Feature tour |
| `/capabilities/roadmap` | 152 | Feature tour |
| `/capabilities/deliver` | 144 | Feature tour |
| `/capabilities/feedback` | 117 | Feature tour (body above the walkthrough redesigned by `tools/w2/feedback.py`; the Solveo case facts kept as a table) |
| `/capabilities/collaboration` | 114 | Feature tour |
| `/capabilities/integrations` | 131 | Integration lists |
| `/sage` | 231 | Interactive Sage demo: typing, trace steps, permission gate, all 12 recorded outcomes, Stop and Escape |
| `/pricing` | 91 | Monthly and yearly toggle, plan details |
| `/security` | 104 | |
| `/how-you-work` | 32 | |
| `/demo` | 2 | Booking card that opens Zoom |
| `/booking-confirmation` | 37 | Local video |

### Solutions

| Page | Lines |
|---|---:|
| `/solutions/product-leaders` | 120 |
| `/solutions/product-managers` | 119 |
| `/solutions/product-ops` | 115 |
| `/solutions/product-teams` | 124 |
| `/solutions/product-agencies` | 54 |
| `/solutions/make-better-product-investments` | 111 |
| `/solutions/connect-customer-evidence-to-decisions` | 106 |
| `/solutions/keep-strategy-connected-to-delivery` | 108 |
| `/solutions/know-what-changed-after-you-shipped` | 107 |
| `/solutions/sales-led` | 58 |
| `/solutions/enterprise-led` | 54 |
| `/solutions/founder-led` | 54 |
| `/solutions/product-led-growth` | 54 |
| `/solutions/engineering-led` | 54 |
| `/solutions/data-led` | 54 |
| `/solutions/delivery-led` | 54 |
| `/sales-led-teams` | 54 |

### Product Integrity

| Page | Lines | Works here |
|---|---:|---|
| `/product-integrity` | 192 | Tabs |
| `/product-integrity-architecture` | 52 | Diagram (local visualisation) |
| `/product-integrity-high-performing-organizations` | 58 | |
| `/product-management` | 88 | |
| `/product-decision-failure-modes` | 354 | Failure-mode filters and bodies, the scan sheet, the sample scan, the org diagram |
| `/failure-ontology` | 240 | Same tools as above |
| `/org-chart` | 96 | Org diagram |

### Compare and calculators

| Page | Lines | Works here |
|---|---:|---|
| `/compare` | 61 | |
| `/shorter-loop-alternatives` | 49 | "Ask an AI" form: builds the question to copy (see substitutions) |
| `/aha-alternative` | 76 | Cost calculator |
| `/asana-alternative` | 69 | Cost calculator |
| `/productboard-alternative` | 104 | Cost calculator |
| `/jira-product-discovery-alternative` | 56 | |
| `/claude-shorter-loop-alternative` | 153 | Fit quiz |
| `/break-even` | 47 | Break-even calculator and chart |
| `/shorter-loop-return-on-investment` | 62 | ROI wizard: every stage and tab, including the summary |

### Resources, guides and papers

| Page | Lines | Works here |
|---|---:|---|
| `/resources` | 22 | Filters |
| `/guides` | 10 | |
| `/guides/product-leaders-handbook` | 180 | Download form (sent from the live page) |
| `/white-papers` | 27 | Tab filter |
| `/white-papers/hidden-factory-internal-tools-failing` | 226 | |
| `/white-papers/sales-led-discovery-solving-the-economic-conflict-between-closing-and-learning` | 309 | Download form (sent from the live page) |
| `/design-partner` | 113 | Application form (sent from the live page) |

### Labs

| Page | Lines |
|---|---:|
| `/labs` | 73 |
| `/labs/forecast-wiz` | 131 |
| `/labs/career-os` | 12 |
| `/labs/ost-app` | 12 |
| `/labs/strategy-prompts` | 12 |

### Blog

| Page | Lines |
|---|---:|
| `/blog` | 22 |
| `/blog/authors` | 54 |
| `/blog/authors/dinesh-rawat` | 59 |
| `/blog/authors/kinshuk-kale` | 62 |
| `/blog/categories/continuous-discovery` | 60 |
| `/blog/categories/industry-perspectives` | 56 |
| `/blog/categories/product-leadership` | 56 |
| `/blog/categories/shorter-loop` | 56 |
| `/blog/categories/strategy-prioritization` | 64 |
| `/blog/product-strategy-framework-for-teams-who-want-to-build-with-confidence` | 193 |
| `/blog/your-business-model-canvas-is-outdated-here-s-how-to-fix-that` | 137 |
| `/blog/your-roadmap-isn-t-failing-because-of-prioritization-it-s-a-structural-problem` | 108 |

Each post has share links (X and LinkedIn open with the live URL; "Copy link" copies the live URL) and the newsletter form.

### Company and legal

| Page | Lines |
|---|---:|
| `/about-us` | 100 |
| `/contact` | 15 |
| `/access` | 7 |
| `/privacy-policy` | 37 |
| `/terms-and-conditions` | 38 |

## Interactive tools

Each tool reads its data from a `<script type="application/json">` block in its own page, so it runs from `file://`. Each was checked against the copy of shorterloop.com by entering the same inputs or making the same clicks in both and comparing the results.

| Tool | Script | Pages | Checked |
|---|---|---|---|
| Sage session | `sage-widget.js` | `/` | Plays when scrolled into view, Replay, expand |
| Sage demo | `dw-sage.js` | `/sage` | Every recorded answer, gate choices, Stop and Escape |
| Cost calculator | `cmp-calc.js` | aha, asana, productboard alternatives | 5 and 2 input sets, the same figures |
| Break-even | `break-even.js`, `be-chart.js` | `/break-even` | 6 input sets, the same figures |
| ROI wizard | `dw-roi.js` | `/shorter-loop-return-on-investment` | 4 scenarios, every stage and tab, the same figures |
| Fit quiz | `cmp-quiz.js` | `/claude-shorter-loop-alternative` | Same result for the same answers |
| Failure modes | `fo-modes.js` | failure-ontology, decision-failure-modes | Every filter, every body |
| Scan sheet | `fo-sheet.js` | same | Same clicks, same states |
| Sample scan | `fo-scan.js` | same | Same clicks, same states |
| Org diagram | `org-diag.js` | org-chart, decision-failure-modes | Same clicks, same states |
| Resource filters | `res-filters.js` | `/resources` | Same results |
| White-paper filter | `wp-filter.js` | `/white-papers` | Same results |
| Ask an AI | `compare-form.js` | `/shorter-loop-alternatives` | Builds the same question |

## Substitutions

Where web2 differs from the copy of shorterloop.com on purpose, and why. No text was removed by any of these.

| What | In the copy of shorterloop.com | In web2 | Why |
|---|---|---|---|
| Header, menus, drawer, home hero, film | shorterloop.com's Next.js header and hero | web1's header, mega menus, drawer, hero and film, with the same links. The hero's words are web1's (see "Home page rewordings") | The brief takes its creative direction from web1, and the user chose web1's hero |
| Logo strip under the hero | "Built for teams who refuse to do theater." and nine logos | A brand wall of the nine companies' own logos (sources in `assets/images/logos/SOURCES.md`), under the copy's own heading "Built for teams who refuse to do theater." | The user asked for the wall; the heading was briefly changed and then restored at the user's request |
| Product menu hint | "Hover over a capability to learn more" | Not shown | web1's menu prints each capability's description in place, so there is nothing left to hover for |
| Cookie banner | A banner asking to accept PostHog and Clarity | The footer's "Cookie settings" dialog says this copy sets no cookies, then quotes the live banner word for word, with its privacy link | No analytics run here, so asking to accept them would be false |
| Forms: contact, design partner, newsletter, guide and paper downloads, access | Sent to shorterloop.com's servers | Same fields, checked here, styled like the app's fields. A valid submit says "This copy of the site cannot send forms, so nothing was sent" and links to the same form on shorterloop.com | No server; the brief rules out pretending a form was sent |
| Consent boxes on lead forms | Submit enabled only once every consent box is ticked | The same | Kept |
| "Ask an AI" compare form | Sends the question to an AI through shorterloop.com | Builds the same question for the chosen assistant, offers it to copy, links to the live page | Never pretends to answer |
| Upload in the sample scan | Scans an uploaded file on shorterloop.com | The upload tab says the file is scanned on shorterloop.com and links there | No server to read a file |
| YouTube frames | Embedded player | A card that opens the video on youtube.com | A YouTube frame does not play from `file://` |
| Zoom booking frame (`/demo`) | Embedded scheduler | A card with "Open the booking calendar" | Same reason |
| Two hosted videos (Strategize overview, booking confirmation) | Streamed from a CDN | Copies in `assets/media/video/` | Works offline |
| Emoji used as icons | Emoji | Line icons, and colour dots for AI providers | The app's icon style; emoji render differently on each system |
| Share buttons on posts | X and LinkedIn buttons, "Copy link" | Real links to X and LinkedIn with the live URL; "Copy link" copies the live URL and says "Copied!" | They now do what they say |
| Two links that went nowhere | `#download` on the hidden-factory paper, `#api` on Integrations | The paper's download opens the same page on shorterloop.com; "API" opens help.shorterloop.com | The targets do not exist in the copy |
| "No white papers found" | Shown in every tab of `/white-papers` | Shown the same way | Faithful to the copy |
| Reviews (home) | A ticker: each review twice, one review twice more | A wall of evidence (`tools/w2/reviews.py`, `web2.css` section 13): the G2 rating (4.7 out of 5, 26 reviews) beside every review once, each with the reviewer's photo where the team saved one from G2 (Arindam, Gaurav S., Sourav B.; `assets/images/reviewers/`) or their initials, source, stars and score; long reviews open on "Read full review", phones show three and "Show all reviews". No per-source counts | The user's request |
| Footer social links | LinkedIn, GitHub, YouTube | LinkedIn, X, YouTube, Instagram, Facebook, Product Hunt (`shell.SOCIAL`, taken from the company's own sites), each opening in a new tab; the pages' structured data (`sameAs`) lists the same six. GitHub removed | The user's request |
| Links to other sites | Plain links | Every link to another site carries `rel="nofollow"`, plus `noopener noreferrer` when it opens a new tab; links to shorterloop.com and its subdomains are unchanged (`polish.nofollow`, run on every finished page) | The user's request |
| Font | Inter and others | Geist and Geist Mono | The app's fonts, as decided |
| Text under 12px | Present in places | Raised to 12px | Readability floor |

## Home page rewordings

The user chose web1's hero and asked for a new heading on the logo wall. These lines from the copy of shorterloop.com now read as web1 words them; the meaning, links and figures are unchanged.

| In the copy of shorterloop.com | In web2 |
|---|---|
| Kill bad product bets early. | Kill ~~bad bets~~ early. (web1's struck accent) |
| Deliver good ones faster. | Ship good ones faster. |
| See the demo | Book a demo |
| 14-day trial · no credit card required | The trial is free for 14 days. You don't need a credit card. |
| ★★★★★ 4.7/5 · 26 reviews | Rated 4.7 out of 5 from 26 reviews on G2 |
| Reviews from product teams on G2. | The same words as the G2 link's tooltip |

## Removed at the user's request

The copy's home lede ("Shorter Loop connects customer evidence, strategy, planning, delivery, and learning in one product system…") and its app preview (the Solveo onboarding workspace, Strategy builder and Sage decision review: 46 lines) are not in web2. The user removed them for good on 12 December 2026. `tools/build.py` drops the copy's hero, and `tools/parity-exempt.json` lists the lines, so the parity check does not report them as missing. Do not restore them.

## Home sections rewritten shorter

The other session rebuilt the home sections below the logo wall with shorter copy, at the user's request (`tools/w2/home.py`, `web2.css` section 11). 35 lines of the copy of shorterloop.com's home page are cut: long section intros and card bodies in Product theater, Explore, Sage, Integrity, Pricing, "Opinionated", Reviews, Integrations and the closing call to action. Every link they carried is still on the page (Integrations, Return on investment, Design partner), and every tool still works (tours, the Sage session, the pricing toggle, the reviews marquee). The cut lines are listed in `tools/parity-exempt.json` under "shortened".

## Pages the copy missed

On 2026-12-13 web2 was checked against the live site: every address in https://shorterloop.com/sitemap.xml (68), a crawl of every page those link to (79), and about 70 common addresses (jobs, team, press, changelog, faq, docs, templates, case studies and others). One live page was missing: **/careers**. The sitemap does not list it and no page links to it, so the copy never fetched it. The probes found only redirects: /case-studies to /compare, /templates to /resources, /login, /signup and /trial to the app.

| Page | Source | What web2 shows |
|---|---|---|
| `/careers` | Live page, fetched 2026-12-13 (`tools/w2/careers.py`) | Every line of the live page: the headline and lede, "Why Shorter Loop?" (remote-first, competitive pay, health benefits, unlimited paid time off, now shown as "Paid time off: 25 days of leave a year, plus 14 days of paid sick leave", because the employment terms give a set number of days), "No open roles right now" with careers@shorterloop.com, "Don't see your role?". Added from About us, so they stay the same as there: the team's faces and "6 people, based in the Netherlands and India", the six people with their roles, and the six values by name. Four more benefits from the company's 2024 employment terms (general policy only, nothing personal): reviews that decide bonus and raises, work expenses paid back, help to relocate, parental leave as the law provides. "Life at Shorter Loop": 26 team photos the user saved from Shorter Loop's Glassdoor page and the same team day (`assets/images/careers/`, small WebP, metadata removed). A form under "Don't see your role?" writes the note and opens the person's email app addressed to careers@shorterloop.com. The footer's Company column now links to it. |

## Not in web2

- Anything that needs shorterloop.com's servers: sending forms, the AI compare answer, scanning an uploaded file, sign-in and sign-up. Each of these links to the live page.
- Analytics and cookies.
