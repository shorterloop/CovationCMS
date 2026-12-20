# Making a template for the CMS

There are two ways to make a template.

1. **Upload a website as-is.** Zip the folder and upload it on **Themes**. That's enough for most sites. Sections 1 to 3 explain how the CMS reads it and how to help it.
2. **Build a full template**, with named blocks and layouts. See section 4.

## 1. Upload a website

Zip the whole site and upload it. These things don't matter:

- How the folders are arranged. A `dist/`, `build/` or `public/` folder inside the zip is found on its own.
- How many pages there are, or how deeply they are nested (`about/index.html`, `blog/2026/post.html`).
- Where the CSS, JavaScript, fonts, pictures and videos are.

These do matter:

- **There is an `index.html`.** The shallowest one is taken as the home page.
- **Links work when the site is opened from a web server.** Relative paths (`../css/site.css`) and root paths (`/css/site.css`) both work. Links to other websites are kept as they are.
- **The HTML is final.** Pages built in the browser by React, Vue and the like have nothing to edit. Export them to static HTML first.
- **The zip is under 800 MB and 5,000 files.**

After the upload, the import report lists the pages found, the shared parts, the blocks and the layouts, and any warnings. **Preview** shows the theme before it's used.

## 2. What the CMS makes from the site

| From | It makes |
|---|---|
| `<header>`, `<footer>`, `<nav>` and other elements that appear on every page the same way | **Shared parts**. A change made on one page shows on every page. |
| Each section in a page's `<main>`, or each top-level element in `<body>` when there is no `<main>` | **Blocks** in **+ Add**, named after their first heading |
| Each page | A **layout** for new pages, plus a "Blank page" with only the shared parts |

Classes such as `active`, `current` or `is-active` on menu links are removed from shared parts, so the menu reads the same on every page.

## 3. Help the CMS read the site

Add these attributes and comments where the automatic guess isn't right. They do nothing in a browser.

### Mark a shared part

```html
<header class="site-header" data-part="header"> … </header>
<div class="promo-bar" data-part="promo"> … </div>
```

Every element with the same `data-part` name is kept the same on every page. On other pages, an empty placeholder like `<header data-part="header"></header>` is filled in.

### Keep page sections as blocks

Put the sections in `<main>`, one element per section:

```html
<main>
  <section class="hero"> … </section>
  <section class="features"> … </section>
  <section class="pricing"> … </section>
</main>
```

### Write editable text and pictures

- Text in headings, paragraphs, list items, buttons and links can be edited by clicking it.
- `<img>` and `<video>` can be swapped from the media library. Background images set in a `style="background-image: url(…)"` attribute can be swapped too.
- Text drawn into a picture, a canvas or an SVG can't be edited. Keep editable words in HTML.

### Things to avoid

- Text inserted by JavaScript after the page loads. It isn't in the HTML, so it can't be edited.
- Absolute links to the site's own domain (`https://example.com/css/site.css`). Use `/css/site.css`.
- Pages that only redirect elsewhere. These are skipped.

## 4. Build a full template

A template is a folder with this structure. Zip the folder to upload it.

```
my-template/
  template.json        name, description, layouts and block styles
  site/                the website itself, as in section 1
    index.html
    styles.css
    …
  layouts/             starting points for new pages
    blank.html
    article.html
  blocks/              pieces people add from + Add
    01-heading.html
    10-hero.html
    20-pricing.html
```

### template.json

```json
{
  "name": "Acme",
  "description": "Acme's site, with blocks and layouts.",
  "version": "1.0",
  "author": "Deepika",
  "blockStyles": ["/blocks.css"],
  "layouts": [
    { "name": "Blank page", "file": "blank.html", "description": "Header and footer only." },
    { "name": "Article", "file": "article.html", "description": "A blog post or guide." }
  ]
}
```

`blockStyles` lists the stylesheets that blocks need. When someone adds a block to a page that lacks one of them, the CMS adds a link to it in the page's `<head>`.

`limits` is optional: how many words the parts of your design have room for. They are the starting values under **Guidelines › Length limits**, where each site can change them or switch them off. Without `limits`, they are off until a site switches them on.

```json
"limits": {
  "headline": { "max": 10 },
  "intro": { "max": 30, "classes": ["hero-text"] },
  "button": { "max": 3, "strict": true },
  "title": false,
  "quote": { "name": "Quote", "classes": ["testimonial"], "min": 10, "max": 40 }
}
```

- The built-in parts are `headline`, `title` (of a post), `heading`, `intro`, `button` and `card`. Those you leave out keep the CMS's own starting values; `false` switches one off.
- `classes` adds class names by which a part is recognised.
- A part of your own needs a `name` and `classes`.
- `strict` lets the limit hold a publish on sites that have the check set to hold.

### Layouts

A layout is a complete HTML page. These placeholders are filled in when someone creates a page from it:

- `{{title}}`: the page title the person typed
- `{{description}}`: the page description
- `<header data-part="header"></header>` and other empty `data-part` elements: the current shared part

```html
<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{title}}</title>
<meta name="description" content="{{description}}">
<link rel="stylesheet" href="/styles.css">
</head>
<body>
<header data-part="header"></header>
<main>
  <section class="intro"><h1>{{title}}</h1><p>Add blocks to build this page.</p></section>
</main>
<footer data-part="footer"></footer>
</body></html>
```

Use root paths (`/styles.css`) in layouts, because the new page can be created in any folder.

### Blocks

One file per block. It starts with a comment that names the block, then holds the block's HTML:

```html
<!--
name: Pricing
category: Pricing
description: Three plans side by side
-->
<section class="b-section b-pricing">
  …
</section>
```

- **name** is shown under the thumbnail.
- **category** groups blocks in **+ Add**. Categories show in the order their first block appears.
- **description** is shown on hover.
- Files are sorted by name, so number them (`01-`, `10-`) to set the order.
- A block's styles go in a stylesheet listed in `blockStyles`, never in the block.
- Use the site's own colour and type variables, so blocks match the rest of the site.

### Checks before you hand it over

- [ ] Every page opens from a local server with no missing files. Run `python3 -m http.server` in `site/` and check the browser console.
- [ ] Header, footer and other repeated parts have `data-part`.
- [ ] Each page's sections sit directly in `<main>`.
- [ ] Every block looks right on its own, at phone width too.
- [ ] Every layout has `{{title}}` in the `<title>`, and `{{description}}`.
- [ ] Uploading the zip gives no warnings in the import report.

The CMS ships with one template, **Starter**, in `cms/templates/starter/`. It is laid out as above and makes a good example to copy: its colours, fonts and spacing are CSS variables in `site/styles.css` that fall back from the `--lib-*` variables Design sets, so **Look → Colours and fonts** restyles the whole site. The name "Your company" in its pages is replaced by the site title at setup.
