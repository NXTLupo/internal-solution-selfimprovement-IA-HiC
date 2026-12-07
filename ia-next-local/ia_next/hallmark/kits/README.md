# Theme kits

One stylesheet per Hallmark theme (`<slug>.css`). A theme's tokens (colours, faces, corners) come from
`materials.css(slug, brand)`; its kit carries everything else the theme file describes: how a surface is made, how a
table, a list, a quote, a label, a control, a divider, a timeline and a picture are drawn, and the theme's own objects
(a dimension string, a die-cut edge, a stamp, a perforation, a folio line). `blueprint.css` is the worked example.

## Contract

1. Every rule sits under `.stage[data-theme="<slug>"]`. CSS nesting is fine (the renderer is Chromium).
2. Colour comes only from the theme's own tokens: `var(--color-*)`, `color-mix()` of tokens, `transparent`,
   `currentColor`. No literal hex, rgb or oklch value. The tokens are re-inked per brand (NXT, NU, DECIEM), so a kit
   written on tokens works in all three. `--color-accent` is always the brand's accent, `--color-on-accent` is the
   text colour that reads on it, `--color-accent-text` is the accent made readable on the paper.
3. Faces come only from the theme's font tokens (`--font-display`, `--font-body`, and any other `--font-*` the theme
   defines). Read the theme's Tokens block for the names it defines; theme-specific tokens (`--rule-heavy`, `--tick`,
   `--color-grid`) are all present on the stage.
4. A kit never adds wording. `content:` may hold `""`, a CSS counter, or a glyph the theme names (an arrow, a rule
   character). No invented figure, date, name or label.
5. The copy and markup are fixed. A kit may re-lay a deliverable (grid, flex, position, order, size) inside the
   1280 by 720 stage. Nothing overflows the stage, nothing overlaps, no text under 12.5px, body text stays readable.
6. The base rules in `scripts/materials_gallery.py` (posture bands, default cards) are defaults; a kit overrides them
   whenever the theme says otherwise.
7. Pictures: apply the theme's `photo:` line and its Surfaces notes on photographs to `.pic` and `.pic img` with
   filters, blend modes, frames, tilt or masks. The pictures are line and print illustrations on a light ground.

8. The brand logo is fixed artwork: `.logo` (the brand's own SVG mark; for Northeastern also `.logo .nm`, its name). It
   appears in every deliverable's `.foot` and in some mastheads (`.head`, `nav`, `.left`). A kit may move the foot or
   masthead that holds it and may set `--color-logo` to a theme token, but never resizes, recolours with a literal,
   restyles, rotates, crops, outlines or hides the logo or its SVG, and never puts it on a surface where it does not
   read. Selectors that target `svg` broadly (charts, the mind map) must not reach `.logo svg`.

## Parts a kit styles

Shared: `.d` (display heads; `h2.d` is the title), `.lab` (label), `.mark` (brand name), `.card`, `.pic`, `.pill`
(primary control), `.q` (quotation), `.src` (attribution), `.foot` (two spans), `.dot`, `.at` (accent text), tables.
Three empty hooks, hidden by default and absolutely placed, for the theme's objects: `.orn.a`, `.orn.b`, `.orn.c`.

The stage carries `data-s`, one of: `cover` (deck cover: `.cover`, `.band`, `.sub`), `ins` (insight slide: `.ins`,
`.cols`, `ul li`, `.take`), `jm` (journey map: `.phases .ph`, `.row .c`, `svg` curve), `info` (infographic: `.left`,
`.tiles .tile`), `rep` (report page: `.head`, `.stand`, `.body`, `table`), `per` (persona: `.two .card h4`), `gap`
(gap analysis: `table`, `.lvl`, `.lvl.hi`), `sg` (study guide: `.fc` flashcard, `.opt`, `.opt.on`, `.opt i`), `mm`
(mind map: `svg rect`, `path`, `text`, `.hub`), `proto` (prototype screen: `nav a`, `nav a.on`, `.list .li`,
`.draft`), `chr` (chronology: `.line`, `.ev`, `.ev.key`).

## Check

    python scripts/kit_shot.py <slug> <nxt|nu|deciem> <out.png>

photographs all eleven deliverables in the theme. Read the picture, compare it with the theme's own reference picture,
fix, repeat.
