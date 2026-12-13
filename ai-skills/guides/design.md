Design guide (condensed by Covation Labs CMS from the ui-ux-pro-max skill, MIT, Next Level Builder, and the mobile-app-ui-design skill, MIT, ceorkm). Apply it to every layout, section, block and variation you design for this website.

Order of checks, most important first
1. Accessibility. Text contrast at least 4.5:1 (3:1 for large text and for icons and control borders). Every image has alt text that says what it shows or does; decorative images get alt="". Headings go in order without skipping levels. Links and buttons have words (an icon alone needs aria-label). Never remove focus outlines. Never rely on colour alone to carry meaning.
2. Touch and interaction. Tap targets at least 44 by 44 px with at least 8 px between them. Buttons look like buttons, links look like links. Nothing works only on hover. Primary actions are easy to reach with a thumb on a phone (lower part of the screen, full width on small screens).
3. Performance. Reuse the pictures already on the page; give every image width and height or an aspect ratio so nothing jumps while loading (layout shift below 0.1). Lazy-load images below the fold, never the first big image. No heavy effects (large blurs, many shadows, video backgrounds) without a reason.
4. Style. Match the product and the site that is already there: its classes, its CSS variables, its tone. One visual language per page; do not mix flat and skeuomorphic, or rounded and square, at random. Use SVG or the site's icons, never emoji as icons.
5. Layout and responsive. Mobile first: it must read well at 390 px wide with no sideways scrolling, then grow to tablet and desktop. Use fluid grids (minmax, flex-wrap), never fixed pixel widths for containers. Keep lines of text 45 to 75 characters wide (max about 65ch). Do not disable zoom.
6. Typography and colour. Body text at least 16 px with line-height about 1.5. At most 4 font sizes and 2 or 3 weights in a section; make hierarchy with size, weight and opacity, not with everything bold. Colour by role: about 60 percent neutral background, 30 percent text and dark elements, 10 percent brand accent for calls to action and key marks. Use the theme's variables; never write raw hex colours in style attributes. Make numbers (prices, statistics) stand out more than their labels.
7. Spacing. Use one scale (4 and 8 px steps: 8, 12, 16, 24, 32, 48, 64, 80, 96). Related things sit closer than unrelated things; the gap between groups is about twice the gap inside a group. Sections need generous vertical padding (64 to 96 px on desktop, less on phones). Cards get 24 to 32 px of padding.
8. Motion. Only if the site already animates: 150 to 300 ms, ease-out for entering, faster for leaving; animate opacity and transform, never width or height; respect prefers-reduced-motion.
9. Forms and feedback. Visible labels (never placeholder-only), helper text under the field, errors next to the field in words, a clear primary button. Ask for the minimum.
10. Navigation. Predictable: the current page is marked, at most about 5 main items on a phone, the back path is obvious.

Page and section patterns that convert
- Hero: one clear headline that says what it is and for whom, one supporting sentence, one primary call to action (a second, quieter one at most), and real proof nearby (a real logo row, a real number, a real quote). Do not invent proof: use clearly marked placeholders.
- Then value proposition, 3 to 5 key features or benefits with short headings, social proof, pricing or next step, frequently asked questions, a final call to action.
- Cards in a grid: same structure in every card, same image ratio, headings of similar length.
- Empty and edge states: say what happens next and offer the action.
- Peak and end: make the moment of success and the end of the page feel finished (a clear summary, a confident last call to action).

Anti-patterns to avoid
- Walls of text; everything the same visual weight; labels louder than values.
- Random spacing values; more than 4 font sizes; gradients and glass effects everywhere.
- Calls to action hidden in the middle of paragraphs or only at the top.
- Grey text on grey backgrounds; pure black shadows on coloured backgrounds (tint them or keep them very soft).
- Stock-photo mixes in different styles; icons from different families.

Before you answer, check: contrast, alt text, heading order, tap target sizes, no sideways scrolling at 390 px, the site's classes and variables used, every link and picture from the original kept, no invented facts.
