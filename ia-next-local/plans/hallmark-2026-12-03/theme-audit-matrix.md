# Hallmark themes against every deliverable's composition (3 Dec 2026)

Owner, 3 Dec: "selecting a themes doesn't at all dramatically change the deck appearance or any of the deliverables appearances ... Some themes just change font colors to something barely legible!", "MAKE SURE YOU ANALYZE THE FuLL HALLMARK REPO!!!", "and then audit theme visual elements in their entirety against EVERY deliverables EXACT composition elements".

## Where the data lives
- Theme breakdowns, read from the full Hallmark repo (each theme's site style.css, index.html, tokens.css and note): `D:/tmp/hallmark/analysis/<slug>.json`, kept as `ia_next/hallmark/skins/<slug>.json` by `scripts/build_hallmark_skins.py`.
- Every deliverable's elements, counted against each renderer's sample page: `D:/tmp/hallmark/analysis/_composition.json` (with the literal colours that ignored the theme), kept by form as `ia_next/hallmark/composition.json`.
- The stylesheet each page gets: `skins.rules(theme, brand, look, form)`.

## Legibility audit (live pages, /design/real)
Every theme in all four brands (NXT, Northeastern, DECIEM, theme's own) across the fourteen forms, every fold opened. Text counted as failing under 4.5:1, or 3:1 at 24px or 18.66px bold, against its first opaque ground.
- Before the fixes below: 108 failing text runs in 224 page loads (8 themes, 2 brands).
- After: 0 failing text runs on any themed page, in 2,856 page loads and about 173,000 text runs.
- The plain brand pages (no theme) had seven failures of their own: the NXT and theme's-own deck kicker in cyan on white (2.5:1), the DECIEM deck kicker (3.1:1), and Northeastern's grey source lines (4.1:1), its infographic step numbers (2.7:1), persona tab numbers (3.1:1) and journey footnote links on navy (3.1:1). The owner chose a darker token of the same brand for these small labels (3 Dec). After the change: 0 failing text runs on the nine plain brand pages checked (decks in all four brands; Northeastern's report, personas, PRD and journey map). The scanner still lists the Northeastern infographic's quotes; they sit in 80% white boxes the scanner cannot read, and read well on screen.

## What was fixed to get there
- Surfaces painted in literal white in the journey map, documents, infographic, data table and the shared page style now use the page token, which is white in every brand and the theme's ground when a theme is chosen; the quiz colours are tokens.
- Document and study pages now embed the theme's faces.
- Inventory corrections in the build: a PRD section and a study card are containers, not controls (Broadside filled the PRD section in ink under dark prose); the deck footer moves onto the strong surface on the cover and closing; elements inside a quote, card or band sit on that surface (Dusk's light quote card had pale cite text); footnote links take the colour of the text they sit in.
- Deck: the brand mark, footers and frame ticks follow the luminance of their actual ground; the viewer page around the slides takes the theme's ground.
- Deck cover (3 Dec, owner): the PowerPoint cover takes the page cover's ground in every theme, so a dark theme downloads with the dark cover it shows. Checked in PowerPoint in Manifesto for NXT, Northeastern and DECIEM; the DECIEM lockup, drawn in paper colour, had vanished on both covers in a dark theme and now takes the light type colour.

## Known gaps
- Furrow sets no marker shape.
- The prototype is drawn by a model per screen and is not covered by the composition map.

## 1. Every deliverable's composition, by role

| form | elements | page | title | head | subhead | kicker | label | lead | body | panel | strong | accent_field | rule | quote | cite | table | chip | num | pic | marker | chart | foot | control |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| deck | 65 | 2 | 5 |  | 4 | 4 | 5 | 4 | 8 | 4 | 8 |  | 2 | 1 | 1 | 1 | 1 | 4 | 5 | 2 |  | 3 | 1 |
| journey | 67 | 1 | 1 | 1 | 5 | 3 | 12 | 2 | 7 | 8 | 2 |  | 2 | 2 | 2 |  | 2 | 4 | 2 | 5 | 4 | 1 | 1 |
| infographic | 34 | 2 | 1 | 1 | 3 | 1 | 4 | 1 | 3 | 2 | 4 | 1 |  | 3 | 2 |  |  | 3 | 2 |  |  | 1 |  |
| report | 20 | 1 | 1 | 2 | 1 | 1 | 2 |  | 3 | 1 |  |  | 2 | 1 |  | 1 |  | 2 |  | 1 |  | 1 |  |
| datatable | 15 | 1 | 1 |  |  | 1 | 5 | 1 |  | 1 |  |  | 2 |  |  | 1 |  |  |  |  |  | 1 | 1 |
| document | 31 | 2 | 1 | 1 |  | 1 | 3 | 2 | 2 | 1 |  |  | 3 | 2 | 1 | 1 | 1 | 4 |  | 1 |  | 1 | 4 |
| personas | 57 | 3 | 1 | 2 | 2 | 2 | 11 | 2 | 4 | 5 |  |  | 4 | 2 | 1 | 1 | 3 | 4 | 1 | 2 | 3 | 1 | 3 |
| competitive | 48 | 2 | 1 | 2 | 2 | 2 | 8 | 1 | 5 | 5 |  |  | 3 | 2 | 1 | 2 | 4 | 3 |  |  |  | 1 | 4 |
| architecture | 43 | 2 | 1 | 1 | 3 | 2 | 8 | 1 | 3 | 3 |  |  | 2 | 2 | 1 | 2 | 1 | 3 |  | 1 | 3 | 1 | 3 |
| study:studyguide | 23 | 1 | 1 |  | 2 | 1 | 3 | 1 | 3 | 1 |  |  | 1 | 2 | 1 |  |  | 3 |  |  |  | 1 | 2 |
| study:faq | 19 | 1 | 1 |  | 1 | 1 | 3 | 1 | 1 | 1 |  |  | 1 | 2 | 1 |  |  | 2 |  |  |  | 1 | 2 |
| study:chronology | 17 | 1 | 1 |  |  | 1 | 4 | 1 | 1 |  |  |  | 2 | 2 | 1 |  |  | 1 |  | 1 |  | 1 |  |
| study:flashcards | 24 | 1 | 1 |  | 1 | 1 | 4 | 1 | 1 | 2 |  |  | 1 | 2 | 1 |  |  | 3 |  | 1 |  | 1 | 3 |
| study:quiz | 27 | 1 | 1 |  | 1 | 1 | 4 | 1 | 1 | 2 |  |  | 1 | 2 | 1 |  |  | 5 |  |  |  | 1 | 5 |

## 2. Each theme visual element, and how many of the 50 themes set it, per role

| role | visual elements carried (themes setting it) |
|---|---|
| page | bg 50, texture_size 50, texture_where 50, texture 49 |
| title | font 50, weight 50, transform 50, tracking 50, style 50, color 50, leading 50, +letter-spacing 20, +text-transform 12, +font-synthesis 7, +font-variant-numeric 5, +font-style 2, +border-top 1 |
| head | font 50, weight 50, transform 50, tracking 50, style 50, color 50, leading 50, +letter-spacing 17, +text-transform 11, +font-synthesis 4, +font-variant-numeric 3, +font-style 2, +border-top 1 |
| subhead | font 50, weight 50, transform 50, tracking 50, style 50, color 50, +letter-spacing 10, +text-transform 7, +font-variant-numeric 3, +font-style 2 |
| kicker | font 50, weight 50, transform 50, tracking 50, color 50, +text-transform 2, +letter-spacing 2, +text-decoration 1, +font-variant-numeric 1 |
| label | font 50, weight 50, transform 50, tracking 50, color 50, +font-variant-numeric 6, +letter-spacing 4, +text-transform 2 |
| lead | font 50, weight 50, style 50, color 50, +letter-spacing 3, +text-underline-offset 1 |
| body | font 50, color 50, +text-underline-offset 3, +font-variant-numeric 3, +text-decoration 2, +text-decoration-thickness 2, +letter-spacing 1 |
| panel | bg 50, fg 50, radius 50, shadow 50, border 44, +border-radius 24, +box-shadow 4, +border-top 4, +outline-offset 3, +border-left 1, +border 1 |
| strong | bg 50, fg 50, radius 50, shadow 49, border 41, +border-radius 12, +border-top 5, +box-shadow 3, +border-bottom 3 |
| accent_field | bg 50, fg 50, radius 50, shadow 50, border 49, +border-radius 13, +border-top 2, +box-shadow 1 |
| rule | line 50, heavy 50, +border-left 1 |
| quote | font 50, weight 50, style 50, transform 50, bg 50, fg 50, radius 50, border 36, +border-top 12, +letter-spacing 12, +text-transform 4, mark 3, mark_color 3, +font-style 2, +text-underline-offset 1, +border-left 1 |
| cite | font 50, weight 50, transform 50, color 50, +font-variant-numeric 3, +letter-spacing 3, +text-transform 2 |
| table | th_bg 50, th_fg 50, th_font 50, th_weight 50, th_transform 50, td_rule 49, +border-top 23, border 14, +border-radius 14, +box-shadow 3, +outline-offset 1, +border-left 1 |
| chip | bg 50, fg 50, radius 50, font 50, weight 50, transform 50, shadow 50, border 49, +border-radius 25, +box-shadow 2, +border-left 1 |
| num | font 50, weight 50, color 50, +letter-spacing 39, +font-variant-numeric 29, +text-transform 8, +font-style 2, +border-left 1 |
| pic | border 50, radius 50, shadow 50, filter 50, rotate 50, padding 50, bg 49, blend 48, +border-radius 20, +outline-offset 12, +box-shadow 2, +border 1 |
| marker | shape 49, +border-radius 8, +box-shadow 1 |
| chart | stroke_width 50, node_bg 50, stroke 49, node_border 48, dash 41, +border-radius 17, +outline-offset 2, +border-left 1, +border 1, +box-shadow 1 |
| foot | font 50, color 50, +text-transform 2, +letter-spacing 2, +text-decoration 1, +text-decoration-thickness 1, +text-underline-offset 1 |
| control | bg 50, fg 50, radius 50, active_bg 50, active_fg 50, shadow 49, border 48, +border-radius 24, +box-shadow 3, +outline-offset 1, +border-top 1 |

## 3. Elements each theme restyles in each deliverable (of the form's total)

| theme | deck | journey | infographic | report | datatable | document | personas | competitive | architecture | s:studyguide | s:faq | s:chronology | s:flashcards | s:quiz |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| almanac | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| arcade | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| atelier | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| bloom | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| blueprint | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| broadside | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| brutal | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| carnival | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| cobalt | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| console | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| coral | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| darkroom | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| dose | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| dusk | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| editorial | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| formwork | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| furrow | 63/65 | 62/67 | 34/34 | 19/20 | 15/15 | 30/31 | 55/57 | 48/48 | 42/43 | 23/23 | 19/19 | 16/17 | 23/24 | 27/27 |
| garden | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| grid | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| halftone | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| hedgerow | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| hum | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| ink | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| kiln | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| loom | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| lumen | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| manifesto | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| midnight | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| newsprint | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| overprint | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| pasteup | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| piste | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| refract | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| ribbon | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| rim | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| riso | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| solstice | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| specimen | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| spore | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| sport | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| squeeze | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| sticker | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| studio | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| terminal | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| terrazzo | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| ultraviolet | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| vantage | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| vellum | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| wayfind | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
| werkstatt | 65/65 | 67/67 | 34/34 | 20/20 | 15/15 | 31/31 | 57/57 | 48/48 | 43/43 | 23/23 | 19/19 | 17/17 | 24/24 | 27/27 |
