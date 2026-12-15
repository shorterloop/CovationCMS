# web2: shorterloop.com, redesigned, static

web2 is a full copy of shorterloop.com (78 pages: the copy's 77, plus Careers, which the copy missed) rebuilt on the Shorter Loop app's design system. It needs no server. To open it, double-click `index.html`. Every page, style, font, image, video and script is in this folder, and every link between pages is a relative path to a file. You can move or zip the folder and it still works.

| | |
|---|---|
| Content | Taken from the copy of the site in `../shorterloop.com-mirror`, page by page. Every line of text the original shows is on the matching web2 page, except on the home page, where the user reworded 7 lines and removed the original hero's lede and app preview (listed in `docs/CONTENT-INVENTORY.md` and `tools/parity-exempt.json`). See `docs/QA-REPORT.md`. |
| Look | Taken from the Angular app (`../frontend`): its colour, type, radius, spacing and shadow tokens; its buttons, fields and segmented control; its System / Light / Dark theme. Geist and Geist Mono are built in. |
| Header, hero, menus | Taken from web1 (`../web1`): the header, mega menus, mobile drawer, home hero and film, word for word. Links point at web2's own pages. |

## Opening it

- Open `index.html` in any current browser. Nothing has to be installed and nothing runs in the background.
- The theme switch is in the footer (System, Light, Dark). Your choice is saved in this browser.
- Links that leave the site (sign up, log in, Zoom booking, YouTube, LinkedIn, X, help.shorterloop.com) open in a new tab and need the internet. Everything else works offline.

## What works here, and what hands off to shorterloop.com

Everything that can run in a browser runs here:

- The calculators: break-even, the per-seat comparisons, and the 5-step ROI wizard with its CFO summary. They give exactly the same numbers as the live site for the same inputs.
- The Sage demo on `/sage`. You can pick each of its three questions and answer its gates (allow or refuse each data source; answer from general knowledge or find evidence first). You then see the answer the live site gives for that choice. The captured Sage session on the home page plays and replays.
- The failure-mode catalogue (filters, open a mode), the annotated brief, the document scan in its example mode, and the org-chart diagnostic.
- The resource and white-paper filters, the prompt builder on the Claude comparison, tabs, accordions, menus, and the copy-link and share buttons.

Some things need shorterloop.com's servers. web2 never pretends to do them:

- **Forms** (contact, downloads, newsletter, design partner, early access, labs waitlist, careers, security reports, the AI comparison). Every form is sent by `assets/js/leads.js` to the Shorter Loop API (`POST https://api.shorterloop.com/api/public/leads`), which stores it as a lead and works out its kind (contact, download, newsletter, …) from the page, the form and its fields. The Ops app lists the leads (`/api/v2/ops/leads`). No form needs setting up: a form added to a new page is sent too, unless it has `data-lead="off"`. A page can name the kind with `data-lead-kind="demo"`. The API takes forms only from shorterloop.com (`PUBLIC_LEADS_ALLOWED_ORIGINS` adds others). When the site is opened from a file, or the API can't be reached, the form says nothing was sent and links to the same form on shorterloop.com.
- **Booking**. The Zoom calendar opens on Zoom's site.
- **Asking an AI, or scanning your own document**. These need shorterloop.com's servers, so web2 says so and links there.

## Rebuilding

You only need this to change web2 or to pull in changes from the source copy. The build reads the three source projects and writes this folder. It never writes to the source projects.

```
python3 tools/build.py            # writes every page, the CSS, fonts and media  (Python 3, standard library; Pillow optional)
node tools/harvest.js             # re-reads every page of the copy, with every tab and state   (needs Chrome and playwright-core)
node tools/harvest-sage.js        # re-records the Sage demo's threads for every choice
node tools/harvest-fo-bodies.js   # re-records the failure-mode catalogue as the copy shows it
```

The harvest scripts open the copy of the site in Chrome, with every request answered from the files on disk. They run no server and use no network.

### Checks

```
python3 tools/audit.py            # every link and file resolves, every button has a behaviour
node tools/parity.js              # every line of the copy's text is on the web2 page
node tools/shoot.js <out> 1440x900 [dark] [full] <pages…>   # screenshots from file://, with console errors and overflow
```

## Folder

```
index.html, <page>/index.html   the 78 pages (careers/ is built by tools/w2/careers.py)
assets/css/   tokens.css (the app's tokens), fonts.css (Geist, built in), base.css, web2.css, blocks/ (page sections)
assets/js/    site.js (theme, menus, drawer, film), components.js (states, forms, copy), tools/ (one file per interactive tool)
assets/media/ images and videos;  assets/vis/  the animated diagrams
docs/         DESIGN-SYSTEM.md, CONTENT-INVENTORY.md, QA-REPORT.md, screens/ (QA screenshots)
tools/        the build, the harvest and the checks (not needed to view the site)
```
