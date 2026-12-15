# web2 design system

web2 uses the Shorter Loop app's design system (the Angular app in `../frontend`), stretched to suit a marketing site. Its header, home hero and menus follow web1. This page lists where each value comes from and the rules the pages follow.

## Sources, in order of authority

1. **The Angular app.** Its tokens are compiled straight from `frontend/projects/covation/src/theme/_tokens.scss` into `assets/css/tokens.css` on every build, so web2 cannot drift from the app. Buttons, fields, the segmented theme switch, focus rings and dark mode copy the app's rules (`button.scss`, `theme-toggle`, `_typography.scss`).
2. **web1** for the creative direction: the header, mega menus, drawer, the home hero (a struck "bad bets", the brand-coloured second line, no italics) and the film.
3. **The copy of shorterloop.com** for each page's sections. Their stylesheets are pruned to the classes web2 uses, then every value is moved onto the app's tokens by `tools/w2/css.py` (see "How the copy's CSS is moved onto the tokens").

## Tokens

All values are CSS custom properties. Pages never use a raw colour, font family or radius.

| Group | Tokens | Values (light / dark) |
|---|---|---|
| Brand | `--color-brand`, `--color-brand-fill`, `--color-brand-text`, `--color-brand-subtle`, `--color-brand-border` | brand `#445dad` / `#7d9fea`; fills that carry white text stay `#445dad` in both themes |
| Surfaces | `--color-bg-page`, `-surface`, `-raised`, `-sunken`, `-subtle`, `-hover` | page `#f4f7fb` / `#141619`, surface `#fcfdff` / `#1b1d20` |
| Text | `--color-text-primary`, `-secondary`, `-tertiary`, `-disabled` | primary `#1d2229` / `#e7e8eb` |
| Borders | `--color-border-subtle`, `--color-border`, `--color-border-strong` | |
| Meaning | `--color-success-*`, `--color-warning-*`, `--color-danger-*`, `--color-info-*`, `--status-*` | tint, text, border and solid for each |
| Type | `--font-sans` Geist, `--font-mono` Geist Mono | built into `fonts.css`, so no font loads from the internet |
| Radius | `--radius-md` 6px, `--radius-lg` 10px, `--radius-pill` | buttons and fields use 6px, as in the app |
| Space | `--space-1` … `--space-8` = 4, 8, 12, 16, 20, 24, 32, 40px | |
| Controls | `--control-h-xs/sm/md/lg` = 24, 32, 36, 44px | |
| Elevation | `--shadow-1` … `--shadow-4` | menus and dialogs use `--shadow-4` |

### web2's additions (`WEB2_TOKENS` in `tools/w2/shell.py`)

A marketing page needs bigger headlines than the app, so web2 adds one type scale and the page rhythm:

- **Type scale:** `--fs-12, 13, 14, 16, 18, 20` from the app's sizes, then `--fs-h3`, `--fs-h2`, `--fs-h1` and `--fs-display`, fluid `clamp()` sizes for display text (headings themselves use the app's roles, below). No text is smaller than 12px.
- **Layout:** `--container` 1320px (web1's width) and `--section-y`, the space between sections, which is fluid from 40px to 56px.

### The copy's own colour names in dark mode

The copy's stylesheets use the app's light-only primitives (`--page`, `--sunken`, `--hairline`, `--text`, the status bands). In the app, dark mode changes the `--color-*` role tokens instead. So in dark mode, `web2.css` points each primitive at its role token, and everything built on them follows. The colours that stay fixed in both themes are the same ones the app keeps fixed: the brand fill behind white text, status dots and the white logo tile.

## Type roles

Headings in page content use the Angular app's type scale, one step up for a marketing page (`web2.css` section 10, from `frontend/…/extended/_typography.scss` and `theme/_tokens.scss`). Whatever size the copy's blocks set, the heading takes its role. Only the home hero's headline keeps web1's display size.

| Role | Element | Size / line height | Weight | Tracking |
|---|---|---|---|---|
| Display | home hero headline only | `--fs-display`, fluid 34–60px | 600 | `--tracking-title` |
| Page title | `main h1` | `--w2-text-h1` 32px (26px under 600px) | 600 | `--tracking-title` |
| Section title | `main h2` | `--text-2xl` 24px (`--text-xl` 20px under 600px) | 600 | app tracking |
| Subsection | `main h3` | `--text-lg` 16px | 600 | normal |
| Minor heading | `main h4` | `--text-md` 14px | 600 | normal |
| Body | paragraphs | 16px / 1.5 | 400 | |
| UI | buttons, menus, tabs | 13–14px | 500 | |
| Meta and label | dates, counts, field labels | 12–13px | 400–500 | |
| Overline | eyebrows above headings | 12px Geist Mono, upper case | 500 | `--tracking-overline` |

`--fs-h1`, `--fs-h2`, `--fs-h3` and `--fs-display` (`WEB2_TOKENS`) remain for display text that is not a heading, such as the hero and figures. Nothing is set in italics, because Geist has no italic cut. The accent in a headline is web1's: a phrase in brand colour (`.text-ember`), with an ember strike where web1 has one. On brand-coloured bands, headings take `--color-on-brand`.

## Components

| Component | Class | Rule |
|---|---|---|
| Button | `.btn` + `--primary`, `--secondary`, `--ghost`; sizes `--sm` 32px, default 36px, `--lg` 44px | Radius 6px. One size per row. The primary button is the brand fill. |
| Icon button | `.icon-btn` | 44 × 44px target |
| Field | the app's field: 1px `--color-border-input`, 6px radius, brand focus halo | Each field has a visible label. Errors appear under the field (`.w2-field-error`) and in a summary note. |
| Theme switch | `.theme-switch` | The app's segmented control: System, Light, Dark. The chosen option has the brand tint. Arrow keys move between options. |
| Mega menu | `.panel` | Floating card with `--shadow-4` over a dimmed page. Opens on hover (90ms) or click and closes after 240ms. Arrow keys, Escape and outside click work. |
| Drawer | `.drawer` | Below 1180px. Traps focus, makes the page behind it inert, has accordion groups, and closes on Escape. |
| Dialog | `.w2-dialog` | A native `<dialog>` with `--shadow-4`. Used for cookie settings. |
| Notice in a form | `.w2-form-note` | Says plainly what happened: "nothing was sent", with a link to the live form |
| Video and booking cards | `.w2-video`, `.w2-booking` | Stand in for a YouTube or Zoom frame and open the service in a new tab |
| Icons | `.i` (inline SVG) | Lucide-style line icons at a 1.5–2px stroke. Emoji used as icons in the copy are replaced by these, and AI providers by colour dots. |

## Motion

The motion follows the copy's own timing: the Sage demo types at 30ms a letter and adds a step every 1.1s, and the home Sage session adds a step every 650–950ms. Menus open in 90ms. With "reduce motion" set, every demo shows its finished state at once, the hero strike is drawn without animating, and the film waits for Play.

## Layout and breakpoints

- Mobile first. Layout changes at 390, 480, 600, 768, 1024, 1180 (the full menu bar) and 1280px, plus a short-landscape rule for the hero.
- Pages are checked at 320, 375, 390, 430, 768, 1024, 1280, 1440 and 1920px wide. No page scrolls sideways.
- Targets are at least 24 × 24px. Standalone small links get `min-height: 24px`, and controls in the header are 44px on touch screens.

## How the copy's CSS is moved onto the tokens (`tools/w2/css.py`, `tools/build.py`)

For every rule the pages use:

- `font-size`: each size goes to the nearest step of the type scale, never below 12px. This applies to custom properties that hold a text size, to the size inside the `font:` shorthand, and to style sheets inside page content.
- `font-weight`: snapped to 400, 500 or 600. `line-height` and `letter-spacing` are snapped to the app's leading and tracking.
- Spacing: padding, margin and gap snap to `--space-*`. Before that, `build.py` shrinks large fixed paddings and gaps (64px and more) to 60%, for web1's density.
- `border-radius` snaps to `--radius-*`, `box-shadow` to `--shadow-*`, and colours that equal an app colour become that token.
- `text-transform: capitalize` becomes `none`, because the app writes in sentence case.

## Accessibility

- Each page has one `<main>`, a skip link, labelled landmarks and `aria-current` on the current page's menu link.
- Focus is always visible (the app's `--color-focus-ring`). Every control works with the keyboard: menus, tabs, the drawer, dialogs and every tool.
- Live results (calculators, filters, the Sage thread) are announced through `aria-live` regions.
- Text and controls meet WCAG AA contrast in both themes. Colour is never the only signal: states also carry words or icons.
