# Deliverable pipelines, part B: study pages, prototypes, diagrams and infographics, audio and video, pictures, and downloads

## In plain words

IA Next Local can turn the material in an engagement into things other than reports and decks. It can write a quiz or flashcards, build a clickable prototype of a product, draw a mind map or an infographic, write a two-voice audio overview and speak it, turn that audio into a video over your slides, transcribe a video, and make a picture or a five-second clip. In every case a local model writes the words, and then code checks them: a quote has to be found in its source, a figure has to sit inside a checked quote, and a page has to open in a real browser without errors. What fails the check is cut or repaired before you see anything. Every finished piece of work can be downloaded as a picture, a PDF or PowerPoint slides, and a small separate container with a browser in it makes those files.

## Where this lives

| File | What it does |
|---|---|
| `ia_next/localstudy.py` | The five study pages: study guide, FAQ, chronology (timeline), flashcards, quiz. Schema, prompts, the item check, the page layout. |
| `ia_next/artifacts.py` | The `start_artifact` tool and `run_artifact_task`, which the study pages share with documents. Saves the page, runs the reviewer. |
| `ia_next/localartifact.py` | `generate()` hands the five study kinds to `localstudy.generate`. |
| `ia_next/localhic.py` | Answers HiC's paid route names on this machine (documents, speech) or refuses them. |
| `ia_next/builder.py` | The one step engine (`Spec`, `Step`, `run`) the study pages use for their first pass and their top-up passes. |
| `ia_next/prototype.py` | The `start_prototype` tool, the Creative Director, the HTML validator, the browser check, the repair functions, the sandbox headers. |
| `ia_next/protokit.py` | The prototype kit: a JSON specification written by the model, `normalize()` that makes it safe, and a fixed, tested runtime that draws it. |
| `ia_next/diagram.py` | The `start_diagram` tool: the Information Designer, the evidence check on every label, the poster layout, the task. |
| `ia_next/mindmap.py` | The mind map's own 1920 by 1080 page and its fit script. |
| `ia_next/illustrated.py` | The illustrated infographic: picks ideas, asks for a scene per idea, has the picture engine draw each one, lays out the canvas. |
| `ia_next/studiokit.py` | Shared checks: `load_material`, `check_quote`, `check_evidence`, `numbers_supported`, `scrub`. |
| `ia_next/audio.py` | The `start_audio_overview` and `render_audio_overview` tools: script, script check, added reactions, voices. |
| `ia_next/localspeech.py` | Speech on this machine: Kokoro or Piper voices, MP3 encoding. |
| `ia_next/narrated.py` | The video overview: the audio overview's voices over the newest deck's slides, as one MP4. |
| `ia_next/videotranscript.py` | The `transcribe_video` tool: yt-dlp, Whisper large-v3, transcript files, storage as a source. |
| `ia_next/media.py` | The `generate_image` and `generate_video` tools, the video approval and its recovery after a restart. |
| `ia_next/localmedia.py` | The ComfyUI graphs for pictures and clips, graphics memory handling, the decode check on a clip. |
| `workflows/image.api.json`, `workflows/video.api.json` | Pinned copies of the picture and video graphs. The code in `localmedia.py` is the source of truth. |
| `ia_next/exporter.py` | Every finished task as PNG, PDF or PowerPoint: the source page per kind, the cache, `relayout`, `steady`. |
| `render/app.py` | The render service (container `ia-next-local-render`, port 9500): `/shots`, `/pages`, `/fit`, and the routes of `render/diagrams.py`. |
| `render/diagrams.py`, `render/engine/`, `render/design-system/` | The diagram engine and editable PowerPoint exporters (`/diagram`, `/diagram-pptx`, `/stages-pptx`), with their fonts, Mermaid and brand tokens. They began as copies of HiC's proxy modules on 3 Dec 2026 and are IA Next Local's own since 5 Dec: nothing refreshes them from HiC, and they read the design system beside them (`render/design-system/`), never a HiC path. Installed natively in WSL by `scripts/setup_native_render.sh` and in the Docker way by `render/Dockerfile`. |
| `render/theme_fonts.py` | Builds each Hallmark theme web font (`ia_next/fonts/themes`) into TrueType at install time, a variable font pinned to its weight, a Regular and a Bold member per family; `families(used, have)` gives `gold_pptx_export._embed_gold_fonts` the faces a deck's text uses, added for that export only. |
| `ia_next/plan.py` | The plan card shown before a task starts: its steps and its choices. |
| `ia_next/router.py` | The hashtag tables that send a request to a tool. |

## What every pipeline in this chapter shares

This section describes the steps that are the same for study pages, prototypes, diagrams and audio overviews in IA Next Local, so the later sections can be short.

**Hashtags route in code.** `router.HASHTAG_TOOLS` maps a hashtag to a tool before any model reads the message: `#quiz`, `#faq`, `#flashcards`, `#studyguide`, `#chronology` and `#timeline` go to `start_artifact`; `#proto` and `#prototype` go to `start_prototype`; `#mindmap`, `#diagram` and `#infographic` go to `start_diagram`; `#audio` and `#podcast` go to `start_audio_overview`; `#transcribe`, `#transcript` and `#transcription` go to `transcribe_video`. `plan.gate` refuses a plan made with a different tool than the hashtag names.

**A plan card comes first.** `plan.gate` runs for every tool listed in `plan.KINDS`. Nothing starts. A row is written to the `plans` table and the person sees a card with each step, which steps are required, and the expected time. They start the work on the card. Tools not in `plan.KINDS` (`generate_image`, `generate_video`, `render_audio_overview`) run without a plan card.

**Evidence steps on the card.** `start_artifact`, `start_diagram` and `start_audio_overview` are in `plan.NEEDS_EVIDENCE`. Their cards open with a required step "Check what the engagement holds", then an optional step "Research the topic" (switched on when the engagement does not cover the request), and a required step "Collect the Reddit posts" when the request names a subreddit the engagement has no posts from. `start_prototype` and `transcribe_video` are not in that list, so their cards show only their own specialist steps.

**Choices on the card.** `plan.options_for` reads the tool's own argument list. Any argument in `plan.OPTION_LABELS` with two or more allowed values becomes a choice: Kind (`mode`), Shape (`orientation`), Detail (`density`), Format, Length, Layout (`render_mode`), Brand. Words in the request ("portrait", "detailed") preset the choice.

**Attached files are read first.** Each task runner calls `transcripts.run_uploads_first` before its own work. If that fails, the task fails with a sentence that says the attached files could not be analysed.

**One task folder.** Every task writes to `/data/engagements/<engagement id>/results/tasks/<task id>/`. Files there are served by `GET /api/engagements/{eid}/files/{rel}`.

**Local cost is zero.** `config.LOCAL` is `True`. Budgets such as `diagram.BUDGET_USD = 0.80` still exist so the ledger code works, but a local call adds 0.00. Some tool descriptions still say "About 0.30 USD"; that text is kept from IA Next and no money is spent.

**Model seats.** A seat is a named job in `config.SEATS` with a chain of models; the first installed model in the chain answers. In this chapter: the `artifact` seat and the `analysis` seat are both `qwen3.8:27b-q4_K_M` (Qwen); the `search` seat is also Qwen; the `verifier` seat is Nemotron 3.5 (`NEMOTRON`), a different publisher; the `prototype` seat is Ornith 1.5; the `image` seat is `comfyui:moss-image-sft` with `comfyui:sd3.5-large` second; the `video` seat is `comfyui:kandinsky-6.0-lite-distill`.

## Study pages: study guide, FAQ, timeline, flashcards and quiz

This section explains how IA Next Local makes the five study pages, which are written by `ia_next/localstudy.py`.

### What starts a study page

The tool is `start_artifact` with `kind` set to `studyguide`, `faq`, `chronology`, `flashcards` or `quiz`. The hashtags are `#studyguide`, `#faq`, `#chronology` or `#timeline`, `#flashcards` and `#quiz`. The plain words "study guide", "flash cards", "quiz", "faq", "chronology" and "timeline of events" also map to these kinds (`router.KIND_WORDS`).

### Plan card steps

"Check what the engagement holds" (required), "Research the topic" (optional), then "Artifact Studio (local author): Writes the document from the evidence" and "Verifier: A second model checks it against the sources". The choices are Layout and Brand.

### Generation, step by step

1. `artifacts.run_artifact_task` builds the corpus with `corpus_for`: the engagement's findings (each with its checked quote) and the sources' text as chunks.
2. It calls `artifacts.generate`, which posts a job to the `/api/jobs` route name. `localhic.intercept` answers that call and runs `localartifact.generate` on this machine in a background job. Nothing goes to HiC's paid artifact engine.
3. `localartifact.generate` sees the kind is in `localstudy.LABELS` and calls `localstudy.generate(kind, brand, goal, corpus, titles)`.
4. `localstudy.generate` runs two steps on the shared step engine (`builder.run`), both on the **artifact seat** at medium effort:
   - "Writer: the study guide" (or FAQ, chronology, flashcards, quiz). One call, `max_tokens=12000`, with the JSON schema `localstudy.SCHEMAS[kind]`. This step is required.
   - "Writer: more questions" (or cards, items, entries). It runs only while the kept count is below the floor and at least one item was kept, up to two times (`times=2`), with `max_tokens=9000`. The message lists the items already written and asks for the missing number plus three.

The prompt (`PROMPTS[kind]` plus `COMMON`) tells the model that every item names a `source_id` such as S3 and a `quote`: one complete sentence copied character for character from that source. The model may not write a figure in its own words.

### Checks in code

`localstudy.check(kind, doc, source_ids)` runs after every pass. An item is kept only when:

- its `source_id` is one of the ids found in the corpus;
- its quote is at least 20 characters;
- every required text field is filled;
- its own words state no figure the quote does not carry (`studiokit.numbers_supported`, which also catches figures spelled in words);
- its own words do not point at "the source", "the text", "the passage" or similar (`_META`).

Extra rules by kind:

| Kind | Extra rule |
|---|---|
| Study guide | Essay prompts with a figure are dropped. Glossary terms are unique, need a known source, and are sorted A to Z. |
| Chronology | `sort_key` must look like `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. Entries are sorted by it. |
| Flashcards | No two cards with the same front. |
| Quiz | Exactly four distinct options, an answer from 0 to 3, three `why_wrong` lines, a stem ending in a question mark. |

A final pass removes any item whose main text repeats an earlier one. A standfirst that begins "This guide", "This quiz" or similar is emptied.

### Floors and repairs

`localstudy.FLOORS` sets the target counts: a study guide needs 10 questions, 5 essays and 18 glossary terms; an FAQ 10 items; a chronology 6 entries; flashcards 50 cards; a quiz 10 questions. Below the floor, the top-up step asks for more and merges the new items with the old before checking again. What is still short after two top-ups is reported in the summary as "below the bar". If nothing at all is kept, the task fails with: "the local author returned no usable items".

### Review

Back in `run_artifact_task`, `unverified_quotes` and `repair_quotes` look for quoted passages that are not in the sources. Then the node "Verifier" runs `verify.judge` with `localstudy.CHECKLIST` (five lines, for example "Questions test how or why something works ... and never ask the reader to recall a number"). The judge model is `verify.judge_model_for(artifact primary)`: the verifier seat's primary, Nemotron, since its publisher differs from Qwen's. If the review fails to run, the page is kept and the card says the review did not run.

### Files written

In `results/tasks/<task id>/`: `artifact.html` (the page), `data.json` (the checked items), `verification.json` (score and findings), `artifact.json` (kind, brand, evidence, quote repairs, review), `sources.json`.

### What the person sees

A page in the brand's tokens. Questions and cards open with the browser's own disclosure control, so the page works without scripts. With scripts, flashcards have "Got it" and "Missed it" buttons and a running tally with "Start again"; a quiz marks each answer, shows why each option is right or wrong, and counts the score. Every item shows its quote and source. "Ask about this" sends the item's text to the page above the sandbox, which only places it in the message box for the person to send. The page is served inside a sandboxed frame with `artifacts.ARTIFACT_CSP` (`connect-src 'none'`).

### How it downloads

Image, PDF and PowerPoint through `GET /api/tasks/{tid}/export/{fmt}`. Before export, `docpage.for_export` opens every `<details>` and hides the tally bar. The page is cut into 16:9 pages in `flow` mode. `GET /api/tasks/{tid}/artifact/download` gives the HTML file itself.

## Prototypes: one clickable page built from a kit and opened in a browser

This section explains how IA Next Local builds a prototype with `ia_next/prototype.py` and `ia_next/protokit.py`.

### What starts a prototype

The tool is `start_prototype` (hashtags `#proto`, `#prototype`). Required arguments: `engagement_id` (empty creates a new engagement titled "Prototype: ..."), `experience`, `audience`, `must_include` (up to 12 screens or features, 300 characters each), `brand`. A product with several screens is one prototype.

### Plan card steps

One step: "Prototyper: Writes the design brief, builds the screens, reviews screenshots". The only choice is Brand. Because `start_prototype` is not in `plan.NEEDS_EVIDENCE`, there is no research step. The prototype uses up to `MAX_FINDINGS = 20` findings from `results/findings.json` when the engagement has them.

### Step 1: creative direction

`prototype.build` opens the stage "Creative Director: the product, its screens and its data" on the **artifact seat** (Qwen). `direct()` sends the brief, the brand, the findings, the pattern catalog (`ia_next/design_patterns.json`, a read-only copy of HiC's AI Experience Patterns) and the studio standard (`craft.STANDARD`). The reply must match `DIRECTION_SCHEMA`: product name, concept, hero moment, shell (`sidebar` or `topbar`), screens (name, job, focal view, key interactions, pattern ids), a sample dataset, visual choices and things to avoid. `max_tokens=8000`, medium effort. Pattern ids not in the catalog are removed, six at most per screen. If the call fails, `direct()` returns `None` and the build works from the brief alone.

### Step 2: the kit build

Because `config.LOCAL` is true and the brief has no `freeform` flag, `build` calls `_build_from_kit`. The stage is "Product Designer: what is on each screen", again on the **artifact seat**.

- `protokit.compose` asks for a JSON specification (`SPEC_SCHEMA`, `max_tokens=9000`, medium effort): the product name, an entity with 15 to 20 record names, four to seven fields (category, number, date or text), and for each screen two to four blocks. The seven block types are `kpis`, `chart`, `table`, `cards`, `assistant`, `form` and `steps`.
- `protokit.normalize` makes the specification safe to draw. It slugs field keys, drops empty fields, adds a default "Status" field when no category field exists, keeps the direction's screen names in order, and gives a screen with no usable block a working default (tiles and a chart on the first screen, a table on the second, cards after that). It makes sure at least one screen has a table. Record count is held between 60 and 400. A chart's title and note are written by code from what the chart computes ("Average X by Y" or "Records by Y"), so a label cannot promise a figure the bars do not show. If the model returned nothing, `normalize` still yields a page from the direction.
- `_cited_sources` keeps a card's source id only when the engagement holds that source and a finding really comes from it. The page then shows the source's title, date and site name under the card. A web address is never printed, since the validator refuses one.
- `protokit.render` writes one HTML file: the brand block, the kit's CSS, the specification as JSON, and `protokit.RUNTIME`, a fixed script. The runtime generates the records with a seeded random generator, draws the shell with a "Sample data" badge, and makes filters, bars that filter every screen, a sortable searchable table with a detail drawer, an assistant whose drafts a person accepts, edits or rejects, forms and toasts with undo. In detail, the script in `protokit.RUNTIME` draws these block types: `kpis`, `chart`, `table` (10 rows a page, with Previous page and Next page), `cards` (a card can open another screen), `assistant` (accepted drafts are kept in a "Your notes" list), `form` (an empty field is marked and the form is not sent) and `steps` (Back a step, Next step, Finish). The drawer lists a record's fields and offers up to four "Mark as" buttons that change its status, each with an Undo toast; Escape closes it and returns focus to the row. A toast leaves after five seconds. All state is held in memory in the page: the script makes no network call and uses no browser storage, so a reload starts again from the same seeded records.

Why a kit: the module notes that on 20 Nov nine hand-written builds were requested and one shipped working. With the kit, the page's script is the same tested script every time.

### Step 3: the validator

`prototype.validate_html` returns a list of problems. An empty list passes. It checks that the file starts with `<!doctype html>`, ends with `</html>`, has a `<body>`, is under `MAX_HTML_BYTES = 1,500,000`, and parses. It refuses `iframe`, `object`, `embed`, `base` and similar tags, `<script src>`, `<link href>`, forms with an action, any `http://` or `https://` text (namespace identifiers excepted), `fetch(`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `sendBeacon`, workers, `import()`, `eval`, `new Function`, `localStorage`, `sessionStorage`, `indexedDB`, cookies and `window.open`. `_no_em_dash` replaces every em-dash, in any written form, with a comma. In the kit build a validation failure writes `prototype.rejected.txt` and fails the task.

`design_problems` then lists softer faults: brand block missing, brand mark missing, implementation words on screen (SQL, "this prototype", "sandbox"), the sample-data notice more than twice, a screen name missing. In the kit build these are saved as `open_design_checks`; they do not fail the task.

### Step 4: the browser check

The stage "Browser check: every screen opened and clicked" uses no model. `prototype.screenshots` posts the page and the screen names to the render service's `/shots` route (timeout 120 seconds). The service opens the page in Chromium with the network off, takes a picture of the first view, then clicks the control named after each screen (up to `MAX_SCREENS = 8`) and takes a picture of each. It returns script errors with line numbers, screens it could not reach, screens that show fewer than `MIN_SHOWN = 20` characters outside the navigation, navigation controls that change nothing, and main buttons that change no text when clicked.

If the browser reports any error, the kit build writes `prototype.rejected.txt` and fails with "the prototype fails in the browser ... so it was not shipped". If the render service is down, the page is kept and the summary says it was not opened in a browser.

### Repairs: the hand-written path in code

`prototype.build` also holds a second path that runs only when the brief carries `freeform`; no code in `ia_next` sets that flag, so it does not run in normal use. In that path the **prototype seat** (Ornith) writes the whole file (`MAX_TOKENS = 100000`, low effort), gets one corrected attempt on validation problems, and one revision after a review by a model from a publisher that wrote neither the direction nor the build (`critique`, pass mark `CRITIQUE_PASS = 4` on seven scores). A revision is refused when it is under 60 percent of the old size or adds script errors. Then up to four line repairs run: `repair_script_lines` rewrites only lines that end inside a quoted string, and `repair_runtime_lines` rewrites the lines the browser's error points at (`unbalanced_functions` finds a function whose brackets do not pair). The builder tries first, then the artifact seat. A page whose script still fails is deleted and never served.

### Files written

`prototype.html`, `prototype.json` (engine `kit`, the specification, the direction, screenshots list, unreachable screens, `browser_checked`, open design checks, the CSP), `screens/00.png`, `screens/01.png` and so on. The task's `result_path` is `prototype.json`, never the HTML, so the general view route cannot serve the page without its policy.

### What the person sees

The prototype sits in the task card inside a frame. `GET /api/tasks/{tid}/view` returns a wrapper page with `<iframe sandbox="allow-scripts">`, and `GET /api/tasks/{tid}/prototype` serves the file with `PROTOTYPE_HEADERS`. The policy `PROTOTYPE_CSP` allows inline script and style and `data:` images and nothing else: `connect-src 'none'`, no frames, no forms. The brand's fonts are added at serve time. "Open the prototype full size" opens it in a new tab.

### How it downloads

The exporter uses `mode: "screens"`: one page for the first view and one per screen. Image gives a ZIP of PNGs, PDF gives those pictures as pages, PowerPoint gives one editable slide per screen.

## Diagrams, mind maps and infographics

This section explains how IA Next Local draws pictures from an engagement's material with `ia_next/diagram.py`, `mindmap.py` and `illustrated.py`.

### What starts a picture

The tool is `start_diagram` (hashtags `#diagram`, `#mindmap`, `#infographic`, and since 3 Dec `#arch`, `#architecture`, `#org`, `#orgchart`, `#blueprint`, `#audit`, `#systems-map`). Arguments: `goal`, `mode` (`diagram` or `infographic`), optional `family`, `orientation` (`landscape`, `portrait`, `square`), `density` (`concise`, `standard`, `detailed`), `brand`. A diagram defaults to landscape, an infographic to portrait. The agent's instructions say never to write Mermaid, SVG or HTML into a reply.

### Architecture maps, org charts, service blueprints and technology audits

Until 3 Dec these four were documents (`start_artifact` kinds `arch`, `org`, `blueprint`, `tech-audit`) and the Make panel did not offer them as pictures (owner: "I thought the architecture map was a diagram NOT A DECK!"). They are now diagrams. `router.diagram_family` reads the hashtag first (`router.DIAGRAM_KINDS`), then the words (`DIAGRAM_WORDS`: "architecture map", "org chart", "service blueprint", "technology audit", "systems map"), and `router.fill` sets `family` and `mode: diagram` in code, so the model never chooses the form; a request naming two of them ("an architecture map and an org chart") gets a card each through `router.split` and `fill_many`. `artifacts.DIAGRAM_KINDS` lists the four old document kinds, which the Looks list (`materials.deliverables`) and the capability catalog skip. In the Make panel (`web/catalog.js`) one item, "Architecture map, org chart or blueprint", offers the four as a Kind choice.

The Information Designer's families gain `org-chart`, `blueprint` and `systems-map` (`diagram.FAMILIES`; all four are `WHOLE_PAGE`, never cells of a poster, `POSTER_FAMILIES`). `family_spec` shapes them in code: `_layered` turns the checked items into the renderer's connector diagram (`{"kind": "architecture", "layers", "connections"}`, a layer per group in the order written, each node typed from `SYSTEM_TYPES` or as a team for an org chart, data stores drawn as cylinders), keeps only connections between two surviving boxes, and returns `None` under two layers or with no connection; an architecture section whose groups are `source` and `view` keeps the older tier view. `_blueprint` places each frontstage, backstage and support item under the step its `value` names (`BLUEPRINT_LANES`), puts pains on their step and quotes each step's own checked evidence, at most five steps and three lanes. The diagram is drawn in the theme in force: `hic.theme_palette` turns `deck.themed` roles into the renderer's palette keys and `hic._render` adds them to every `/diagram` request, and adds nothing on the brand's own pages. `plan._look_kind` opens the Looks picker on `diagram:<family>`, and `materials._default_for` falls back from a named diagram's default to the diagrams' default.

`tests/test_diagram_kinds.py` checks the four shapes, the routing by hashtag and by words, two named diagrams in one request, the look fallback, the theme palette sent to the renderer, and the report deck's slide counts.

### Plan card steps

"Check what the engagement holds", "Research the topic" (optional), then "Information Designer: Chooses the form, writes every label from the evidence, draws it", with a default estimate of 95 seconds. Choices: Kind, Shape, Detail, Brand.

### Step 1: the Information Designer writes a spec

`diagram.build` loads passages with `studiokit.load_material`. It needs at least two. One call goes to the **analysis seat** (Qwen), `max_tokens=12000`, medium effort, schema `SPEC_SCHEMA`, with the governed skill text `information_designer` (default `DESIGNER_SYSTEM`). The model returns a title, a standfirst and sections. Each section has a `family` from fourteen: mindmap, process-flow, comparison, stat-row, concept-cluster, funnel, pyramid, nested, flowchart, architecture, ranked-bars, org-chart, blueprint, systems-map. Every item carries `evidence`: a passage pointer and a span copied from that passage.

- A diagram asks for exactly one section. If the request or goal says "mind map" (`MIND_RE`), the only family offered is `mindmap`, and the ask is for four levels: the subject, three or four areas, eight or nine branches, and each branch's sentences.
- An infographic asks for the number of sections its density allows: `DENSITY = {"concise": (2, 3), "standard": (4, 4), "detailed": (5, 6)}`.

### Step 2: checks in code

`check_section` keeps an item only when `studiokit.check_evidence` finds at least one of its quoted spans inside the passage at its pointer (six characters minimum, compared after `studiokit.norm`). Then:

- a label whose numbers are not in its passages is dropped;
- a detail with an unsupported number is emptied, and details are clipped to 160 characters between words;
- a `stat-row` value must appear inside the item's checked quote;
- in a mind map, each sentence is checked alone, and any sentence that carries a figure is left out (a year may stay), since a mind map states patterns and not statistics;
- a heading or takeaway with an unsupported number is emptied;
- flowchart edges are kept only between labels that survived.

`family_spec` then shapes the section for the renderer and returns `None` when too little survived (for example a mind map with fewer than three branches, a comparison without two sides, a flowchart with fewer than three nodes or two edges). For `ranked-bars`, the bar length is the count of distinct passages behind the item; the model never writes a score. If no section survives, the task fails: "no section of the diagram survived the check against the material".

### Step 3: the mind map top-up

A mind map below the bar gets one more model call. The bar: at least `MIND_BRANCHES = 5` branches, each with `MIND_CHILDREN = 3` sentences (`mind_thin`), and at least `MIND_NODES = 50` nodes counting hub, areas, branches and sentences (`mind_small`). The second call keeps the checked branches and asks for more sentences and more branches, up to `MIND_MAX_BRANCHES = 11`. `merge_branches` joins branches whose labels share 60 percent of their content words. If the map is still thin, the summary says the material supports no more.

### Step 4: drawing

| What is drawn | Who draws it | Size |
|---|---|---|
| A mind map | `mindmap.draw`: IA Next's own 1920 by 1080 page, sent to the render service's `/pages` | PNG 2560 by 1440 |
| Any other single landscape diagram | HiC's native renderer in the render service, `POST /api/ai/diagram` (sent to `/diagram`) with the spec, title and takeaway | A 16:9 exhibit |
| A poster of drawn exhibits | The renderer draws each section with `chrome: "none"` at the frame `frame_for` asks; `compose_poster` pastes them with Pillow | Layout from `ORIENTATION` (2133 by 1200, 1080 by 1620, 1200 by 1200) at `SCALE = 2` |
| An illustrated infographic | `illustrated.draw`: one page, sent to `/pages` | From `illustrated.SIZES`; a portrait canvas grows taller with more ideas |

The renderer is HiC's, copied: HTML and CSS drawn by headless Chromium inside the render service. It uses no image model and no paid model. Brand colours come from HiC's palette, or, for a brand added in IA Next Local (`brands.py`), from the `palette` `hic.diagram` sends. If the renderer cannot draw, the task fails; it never falls back to an image model.

The mind map page (`mindmap.page`) has a hub in the centre, up to eight cards split left and right, a takeaway band and a source line. Its script `_FIT` shrinks the title, hub and card type in small steps, and only if a card still overflows does it drop that card's last sentence. A sentence is never cut. Then it draws a curve from the hub's edge to each card's edge. The number of dropped sentences comes back as `fit_dropped`; they stay in the text version on the diagram page.

### The illustrated infographic

In infographic mode, `diagram.build` first asks `localmedia.available(wait=90)` whether the picture engine answers. If it does, the ask changes: one to two sections (three when detailed) holding `illustrated.NODES` ideas (4, 6 or 8), each with a label of at most five words and one sentence, and no figures. Then:

1. `illustrated.pick` chooses the ideas: at most `PER_SOURCE = 2` from one source unless the canvas would be left short, ideas with a figure removed, a caption of at least six words. Each idea keeps a `proof`: a checked quote of at most `PROOF_CHARS = 170` characters with its publication name.
2. If fewer than three ideas remain, the build falls back to the drawn poster and the summary says why.
3. `illustrated.subjects` makes one call on the **analysis seat** (`max_tokens=2000`) for a physical scene per idea: who, doing, where. A scene that only repeats the idea is asked for once more; after that a plain default scene is used.
4. `illustrated.illustrate` calls `localmedia.image` once per idea at 768 by 768, with one style line (`STYLE`) and the brand's own palette named in plain colour words. If any idea has no picture, the task fails: "an idea of the infographic has no illustration".
5. `illustrated.page` lays out real text in the brand's fonts. Its fit script removes a card's quotation box first, then shrinks the picture, then the type.

If the engine was not running, the summary says the infographic was made with drawn diagrams and names `scripts/start_image_engine.ps1`.

### Files written

`diagram.png` or `infographic.png`, `section-1.png` and so on for a poster's exhibits, `slide.html` (the mind map or illustrated canvas as drawn, scripts removed), `diagram.json` (mode, sections with items, evidence and spec, sources, `drawn_by`, dropped counts), `diagram.html` (the picture, a text version of every section with the quote each label rests on, and the sources).

### What the person sees

The picture itself in the conversation card, with a link to open it full size. For a mind map, the card also holds a tree the person can explore, built from `GET /api/tasks/{tid}/mindmap`: the hub, areas, branches, sentences and the passages behind each branch.

### How it downloads, and why the PowerPoint is editable

Image is the saved PNG. PDF is that picture on one page (`_pdf_from_pictures`). PowerPoint goes to `POST /api/ai/diagram-pptx` (the render service's `/diagram-pptx`) with one item per slide: `{"html": slide page}` for a mind map or an illustrated canvas, `{"spec": ...}` for every other family, which is drawn again and exported as native shapes and editable text. An infographic gives one slide per exhibit. A mind map made before `slide.html` existed is drawn again from its saved spec with no model call. A diagram is never placed on a slide as a picture.

An architecture map, org chart, systems map or blueprint downloads as a report deck (owner's choice, 3 Dec): `exporter._report_deck` builds it with `slidepage.diagram_report` when the diagram has a single section of one of `slidepage.REPORT_FAMILIES` with layers or lanes. The PowerPoint is the diagram as native shapes, then one slide per layer (a table of each box, what it does and the source's own words) or, for a blueprint, one slide per step with its four lanes and a quote, all exported through `/stages-pptx` as editable text. The PDF is the same report in print form with the picture first (`exporter.slidepage_report`). `exporter.make` sets the task on the export thread (`store._WORK.task`) so the theme the task was made in colours the export. Checking these decks in PowerPoint on 3 Dec found four faults in the render service's exporter (`render/engine/gold_pptx_export.py`), fixed there: every DECIEM export was refused as corrupt, because a layout added to the DECIEM template took the slide master's id (masters and layouts share one id space; `_clone_blank_layout` now counts the master ids); every box of a connector diagram exported empty, because its name is HTML inside an SVG `foreignObject`, which PowerPoint's SVG renderer drops (the text walk now reads `foreignObject` HTML as native text and the SVG picture leaves it out); an SVG picture was framed by its element's box rather than the area its viewBox fills, so PowerPoint stretched it off its labels; and a run between two blocks took its parent's face and size instead of the one inline element that carries it. A serialized SVG also keeps each label's computed colour and font, so arrow labels read on a dark theme. `slidepage` draws its stage on `var(--paper)`, so a dark theme's slides keep their ground in the PDF and PowerPoint (until 3 Dec they exported light type on white). Since 5 Dec the theme faces a deck uses travel inside it (`render/theme_fonts.py`): a Carnival deck embeds Big Shoulders Display and Golos Text, so its titles keep their width in PowerPoint on a machine without those faces (until then PowerPoint drew a wider substitute that wrapped titles into the table below).

## Audio overview: a checked two-voice script, then voices

This section explains how IA Next Local writes and speaks an audio overview with `ia_next/audio.py` and `ia_next/localspeech.py`.

### What starts it

The tool is `start_audio_overview` (hashtags `#audio`, `#podcast`). Arguments: `goal`, `format` (`deep-dive`, `brief`, `critique`, `debate`), `length` (`short`, `default`, `long`; a brief is always short), optional `focus`, `brand`. The speakers are Host and Analyst, Skeptical Partner and Curious Strategist, or Advocate and Skeptic.

### Plan card steps

"Check what the engagement holds", "Research the topic" (optional), "Audio Producer: Writes the two-voice script from the evidence". Choices: Format, Length, Brand.

### Step 1: the script

`audio.build` needs at least two passages. One call goes to the **artifact seat**, `max_tokens=16000`, medium effort, schema `SCRIPT_SCHEMA`, skill `audio_producer`. Target length comes from `LOCAL_LENGTH`: 500 to 650 spoken words for short, 1,500 to 1,900 for default, 2,600 to 3,200 for long. `LOCAL_RULE` is added to the message: the model never puts a quotation or a figure in a turn's own words. When a turn should carry a quotation, it copies one sentence from the passage into `quote`.

### Step 2: the check

`check_script_local` cuts a turn when its speaker is not `a` or `b`, when its text is empty, when its own words contain a figure (years excepted), or when it has no pointer and runs past 40 words. A quote found in the passage at the turn's pointer (`studiokit.check_quote`) is spoken after the turn, with a lead such as "{name} reports:" and the source's spoken name from `spoken_source`. A quote that is not found is left out and the turn keeps its own words.

### Step 3: repairs

- **Second attempt.** If fewer than 60 percent of the turns (and at least four) survive, the script is written again with the cutting rules restated. The better of the two is kept.
- **Reactions.** With `config.AUDIO_EXCHANGES` on, `liven` finds turns of `LONG_TURN_WORDS = 34` words or more that state evidence, splits each at the sentence end nearest its middle, and makes one small call on the **search seat** (`max_tokens=1500`, low effort) for a reaction of three to twelve words from the other speaker. A reaction with a number, or one that starts with a word already used, is dropped. The livened script is kept only if the check loses nothing.
- **Settle.** `settle` drops a question left without its answer and joins two statements in a row by one speaker.

If fewer than half the turns survive (minimum four), the task fails and no script is saved.

### Step 4: the voices and the approval

The script task ends with "Script ready". The card shows the transcript and a button "Make the audio". Pressing it calls `POST /api/tasks/{tid}/audio`, which runs `audio.request_voices(tid, by_person=True)`. On this machine the press is the approval: the render starts at once in a background thread, and the card shows "Making the voices (a few minutes)". When the agent asks instead (`render_audio_overview`), an approval card is raised first: "Read the script, then make the two voices ... on this machine (no cost)".

`_render_voices` splits long turns at sentence ends under `TTS_MAX_TURN_CHARS = 1400`, batches them `TTS_MAX_TURNS = 40` at a time, and posts each batch to `/api/tts/dialogue`. `localhic` answers that call with `localspeech.dialogue`:

- **Kokoro** speaks when `kokoro-v1.0.onnx` and `voices-v1.0.bin` are in the `kokoro` folder under `config.SPEECH_DIR`. Voices are assigned in order from `KOKORO_VOICES = ("af_heart", "am_michael", "af_bella", "am_fenrir")`.
- **Piper** is the fallback. `voice_files` prefers `en_US-lessac-medium` and `en_US-ryan-medium`.
- Both run on the processor. Each turn is encoded to MP3 at 96 kbit/s with `lameenc`, followed by a pause of 0.2 seconds after a short line and 0.38 after a full turn.
- With only one voice installed, the result is marked degraded: "one voice speaks for every speaker".

Only one render per task runs at a time (`_RENDERING`); a second press is told the voices are being made.

### Files written

`script.json` (turns, cut count, exchanges, words, minutes, sources), `audio.html` (the transcript page, rewritten with a player after the render), `audio.mp3`, `audio.json` (parts, voices, provider, characters). The raw parts sit in `/data/speech/`.

### What the person sees and downloads

A transcript with each turn's speaker and source, then an audio player on the card, "Download the audio" (the MP3), and the Image, PDF and PowerPoint downloads of the transcript page.

## Video overview: the voices over your slides

This section explains the video overview made by `ia_next/narrated.py`. No model is called. Once an audio overview's voices exist, the card shows a "Video overview" button, which requests `GET /api/tasks/{tid}/video`.

`narrated.build` requires a finished audio overview with an `audio.mp3` of at least 2,000 bytes. `stills` takes the newest finished deck in the engagement and exports its slides as PNGs through the exporter; with no deck it takes the newest picture. With neither, it answers 409: "make a deck or a picture in this engagement first". `encode` writes one MP4 with PyAV: 1280 by 720, `FPS = 8`, H.264 video and AAC sound. Each slide is shown for an equal share of the narration, grows by `PUSH = 0.05` while on screen, and fades in over half a second. `faststart` moves the file's index to the front so a browser can start playing before the whole file arrives.

The file is `overview-<key>.mp4` in the task folder, where the key hashes the MP3 and the slides. One video is kept per audio overview. The page plays it in the card and offers "Download the MP4". The first build takes about two minutes, as the page says.

## Video transcripts

This section explains how IA Next Local transcribes a video or recording with `ia_next/videotranscript.py`.

### What starts it

The tool `transcribe_video` takes a link (YouTube or any page or file yt-dlp reads). Hashtags: `#transcribe`, `#transcript`, `#transcription`. An uploaded video, or an audio file over 25 MB, starts the same task from the upload route, which streams the file to `uploads/videos/` and refuses files over `MAX_BYTES` (4 GB) or with a broken container (`container_problem`).

### Plan card steps, which are also the run-time steps

1. **Fetcher** (yt-dlp, no model). Refuses a live stream and anything longer than `MAX_SECONDS` (four hours). If a YouTube video's sound cannot be fetched, it reads the video's published captions (`captions`) and the summary says so.
2. **Transcriber**. Whisper large-v3 through faster-whisper, int8 on the processor, `cpu_threads` between 4 and 16. Speech segments are decoded `BATCH = 16` at a time with word timings. `cues` cuts words into subtitle lines of at most 7 seconds or 84 characters. One transcription runs at a time (`_RUN`); others wait in line and say so. The expected time starts at length divided by `SPEED = 3.0` and follows the real pace.
3. **Writer** (code, no model). `paragraphs` groups segments into blocks of about `PARAGRAPH_SECONDS = 75`. `files` writes `transcript.txt`, `transcript.srt`, `transcript.vtt`, `transcript.md` and `segments.json`.
4. **Archivist** (no model). The transcript becomes the engagement's next source (S number) through `transcripts.add_text_source`, and its chunks are read back from the second brain. `chunk_times` gives each chunk its time range and, for YouTube, a link to that moment. This is saved as `chunks.json`.

### Files and what the person sees

`transcript.html` (facts, download links, timestamped paragraphs, the chunk table) and `slides.html` (a title slide, then about 900 characters of transcript per slide, up to 58 slides). The fetched sound and the uploaded file are deleted when the task ends. The card has "Use in my next message", which attaches the transcript as a source, and direct links for TXT, Markdown, SRT and VTT, plus the Image, PDF and PowerPoint downloads. The tool refuses to start when the Whisper weights are not in `/models/whisper/faster-whisper-large-v3`.

## Pictures and short video clips

This section explains the `generate_image` and `generate_video` tools in `ia_next/media.py` and the engine code in `ia_next/localmedia.py`. Neither has a plan card.

### The engine

Both use a dedicated ComfyUI on the host at `config.COMFY_URL` (port 8189, loopback only), started with `scripts/start_image_engine.ps1`. It loads core nodes plus one reviewed extension, the Kandinsky 6 nodes. `localmedia._run` queues one fixed graph at `/prompt`, polls `/history/<id>` every three seconds, reads the saved file from `/view`, then asks the engine to free its memory. Before queuing, `_free_language_models` asks Ollama to unload models, largest first, until the picture fits on the card. Only the prompt, size and seed change per request; the graph is fixed in code. `workflows/image.api.json` and `workflows/video.api.json` are pinned copies of the Stable Diffusion and Kandinsky graphs. No application code loads them: `localmedia.py` builds its graphs in Python, and the `Dockerfile` does not copy the `workflows/` folder into the image. Only `tests/test_local_build.py` opens `workflows/video.api.json`, to compare it with the code.

### Pictures

`generate_image` takes an engagement id and a prompt (at most 4,000 characters). `media.image_prompt` adds `IMAGE_STYLE`: documentary photography with natural light, or a flat illustration for an abstract subject, and no text in the image. `providers.openai_image` holds the graphics card lane (`lanes.card("image")`) and calls `localmedia.image`. The size is scaled so the long side is at most 1,344 pixels and both sides are multiples of 16. If `moss_ready()` finds the three MOSS-Image files, the MOSS graph runs (`MOSS_STEPS = 14`, cfg 2.5). If it fails, the event `local_model_substituted` is recorded and the Stable Diffusion 3.5 Large graph runs (28 steps, cfg 4.5). The file is saved as `results/images/<id>.png` and the tool returns its view address. If no engine answers within 90 seconds, the tool says pictures are not set up and that nothing was sent to a paid service.

### Clips

`generate_video` makes one five-second 16:9 clip with sound. Five seconds is the only length (`VIDEO_MIN_SECONDS = VIDEO_MAX_SECONDS = 5`). It always needs approval: the first call returns a pending approval, and a denied call is final. When the person approves, `app.py` starts `media.run_approved` in a thread, which records `video_started`, then `video_ready` or `video_failed`.

`localmedia.video` runs the Kandinsky 6.0 Lite Distill graph: 864 by 480, 121 frames at 24 frames a second, 10 steps, up to 40 minutes. `inspect_video` decodes the result. A clip with no audio stream, a peak below 0.003, or a length more than 0.25 seconds off five is refused and not saved. The file name comes from the call's hash (`results/videos/vid_<12 characters>.mp4`), so repeating an approved call returns the saved clip.

The approval card polls `GET /api/approvals/{aid}/video` every five seconds and shows working, ready, failed or interrupted. On start-up, `media.recover` makes again any clip approved in the last `RECOVER_HOURS = 24` that never finished. `GET /api/engagements/{eid}/media` lists saved images and videos, newest first.

## Exports and downloads for every kind of work

This section explains how IA Next Local turns any finished task into a PNG, a PDF or a PowerPoint file with `ia_next/exporter.py`.

### The route and the kinds

`GET /api/tasks/{tid}/export/{fmt}` with `fmt` of `png`, `pdf` or `pptx` calls `exporter.make`. The page shows three buttons (Image, PDF, PowerPoint) on a finished task whose kind is in `EXPORT_KINDS` in `web/app.js`: research_report, journey_map, deck, social, transcript, prototype, artifact, themes, diagram, datatable, audio_overview, video_transcript, career_doc. The button says "Preparing" until the file arrives.

### What each kind is exported from

| Kind (this chapter) | Source | Mode |
|---|---|---|
| Study page (`artifact`) | `artifact.html` with fonts embedded and folds opened | `flow` |
| Prototype | `prototype.html` with fonts, screens from `prototype.json` | `screens` |
| Diagram, mind map, infographic | the saved PNG, `slide.html`, the sections' specs | its own path |
| Audio overview | `audio.html`, the transcript page | `flow` |
| Video transcript | `transcript.html`; `slides.html` for PDF and PowerPoint | `flow`, then slides |

### How each format is made

- **PNG.** The render service returns one picture per page at 1,920 pixels wide. One page is a PNG; several are a ZIP named `<title>-01.png` and so on. A diagram's PNG is the saved picture.
- **PDF.** A page with `slides.html` prints its slides, one whole slide per page (`print` mode, 1920 by 1080). Any other page is cut into 16:9 pages and printed by Chromium, so text stays text. A prototype's PDF is its screen pictures.
- **PowerPoint.** The render service returns "stages": each page as a 1920 by 1080 document with a picture of the page with its text hidden, and every line of text laid over it at its measured position. `POST /api/gold/export-pptx-multi` (the render service's `/stages-pptx`, HiC's exporter copied) turns the stages into slides whose text is editable. Then `steady` edits every text box: a box that held one line is set to never wrap, and a box that held several lines stores a fit of 90 percent (`FIT = 90000`), so a substituted font cannot push lines onto the next block.

The exporters run python-pptx inside the render service and use no paid model. When the render service cannot be reached, the export raises `ExportError` with a sentence for the person and makes no file. It never falls back to pictures on slides.

### Cache and relayout

Each export is kept in `results/tasks/<task id>/exports/<key>.<ext>`, where the key is the first 20 characters of `sha256(VERSION|format|signature)`. `VERSION = "9"`; raising it remakes every kept export. The signature is a hash of what the export is made from. One file is kept per format. `relayout` rebuilds the slides of a finished journey map, persona set, competitive analysis or architecture from saved data with today's template; for the kinds in this chapter it returns nothing and the saved page is used.

### The render service: /shots, /pages and /fit

The render service (`render/app.py`) is the container `ia-next-local-render`. It sits on an internal Docker network with no published port, no data volume and a read-only file system. Inside a page, every request other than `data:`, `blob:` and `about:` is refused.

| Route | Input | What it returns |
|---|---|---|
| `GET /health` | none | `{"status": "healthy"}` |
| `POST /shots` | `html` (under 2 MB), `screens`, `width` (default 1440), `height` (900) | A PNG of the first view and of each named screen, `unreachable` names, up to 8 `errors` |
| `POST /pages` | `html` (under 40 MB), `mode` (`flow`, `slides`, `screens`, `print`), `selector`, `screens`, `width` (1280), `out_width` (1920), `css`, `want` (`png`, `pdf`, `stages`, `dom`), `max_pages` | `pages`, `pdf`, `stages`, `dom`, `truncated`, `unreachable` |
| `POST /fit` | `html`, `selector` (default `section.stage`) | Per slide: overflow in pixels, leaves running into the footer, texts wider than their box, smallest text size, title |
| `POST /diagram` | `spec`, `brand`, `canvas`, `palette` | `{"dataUri": PNG}`, or an empty one when the spec cannot be drawn |
| `POST /diagram-pptx` | `items` (`{spec}` or `{html}` each), `brand`, `palette` | An editable .pptx: native shapes and text |
| `POST /stages-pptx` | `slides` (1920 by 1080 stage pages) | An editable .pptx |

In `flow` mode the service never cuts through a line of text, a picture or a box shorter than 85 percent of a page; a heading stays with what follows it. A page wider than the layout is laid out again at the width that shows all of it, up to 2,560 pixels. At most `MAX_PAGES = 80` pages are made. `/fit` is used by the scorecard to measure slide decks.

## Settings and constants

| Name | Value | Where | What it decides |
|---|---|---|---|
| `FLOORS` | 10/5/18, 10, 6, 50, 10 | `localstudy.py` | Target counts for the five study pages |
| top-up `times` | 2 | `localstudy.generate` | How many top-up passes a study page may get |
| `MAX_HTML_BYTES` | 1,500,000 | `prototype.py` | Largest prototype file |
| `MAX_FINDINGS` | 20 | `prototype.py` | Findings given to a prototype |
| `MAX_TOKENS` | 100,000 | `prototype.py` | Reply limit in the hand-written build |
| `CRITIQUE_PASS` | 4 | `prototype.py` | Pass mark per score in the hand-written build's review |
| `BLOCKS` | 7 types | `protokit.py` | What a prototype screen can hold |
| `MAX_SCREENS` | 8 | `render/app.py` | Screens clicked per prototype |
| `MIN_SHOWN` | 20 characters | `render/app.py` | Below this a screen counts as empty |
| `DENSITY` | (2,3), (4,4), (5,6) | `diagram.py` | Sections per infographic |
| `ORIENTATION` | 2133x1200, 1080x1620, 1200x1200 | `diagram.py` | Poster layout sizes |
| `MIND_BRANCHES`, `MIND_CHILDREN`, `MIND_MAX_BRANCHES`, `MIND_NODES` | 5, 3, 11, 50 | `diagram.py` | The bar for a mind map |
| `NODES` | 4, 6, 8 | `illustrated.py` | Ideas on an illustrated infographic |
| `PER_SOURCE` | 2 | `illustrated.py` | Ideas from one source |
| `ENGINE_WAIT` | 90 seconds | `localmedia.py` | Wait for a restarting picture engine |
| `ROOM_GB` | 2.0 | `localmedia.py` | Memory the engine may hold before a language model answers |
| `MOSS_STEPS` | 14 (`IA_NEXT_MOSS_STEPS`) | `localmedia.py` | Sampler steps for MOSS-Image |
| `IA_NEXT_IMAGE_MODEL` | `moss`; `sd35` forces the older model | environment | Which picture graph runs |
| `VIDEO_SECONDS`, `VIDEO_FPS`, `VIDEO_FRAMES`, `VIDEO_SIZE` | 5, 24, 121, 864x480 | `localmedia.py` | The clip |
| `RECOVER_HOURS` | 24 | `media.py` | How far back an unfinished clip is made again |
| `LOCAL_LENGTH` | 500-650, 1500-1900, 2600-3200 words | `audio.py` | Script length |
| `LONG_TURN_WORDS` | 34 | `audio.py` | A turn this long may be split by a reaction |
| `TTS_MAX_TURNS`, `TTS_MAX_TURN_CHARS` | 40, 1400 | `audio.py` | Speech batch limits |
| `AUDIO_EXCHANGES` | on (`IA_NEXT_AUDIO_EXCHANGES`) | `config.py` | Whether reactions are added |
| `SPEECH_DIR` | `/models/speech` | `config.py` | Where Kokoro and Piper voices are mounted |
| `W, H, FPS`, `PUSH` | 1280, 720, 8, 0.05 | `narrated.py` | The video overview |
| `WHISPER_MODEL`, `WHISPER_DIR` | `large-v3`, `/models/whisper` | `videotranscript.py` | The transcription model |
| `MAX_BYTES`, `MAX_SECONDS`, `BATCH` | 4 GB, 4 hours, 16 | `videotranscript.py` | Transcription limits |
| `VERSION`, `LAYOUT_W`, `OUT_W`, `FIT` | "9", 1280, 1920, 90000 | `exporter.py` | Export cache version, sizes, text fit |
| `RENDER_URL` | `http://ia-next-local-render:9500` | `config.py` | The render service |
| `COMFY_URL` | `http://host.docker.internal:8189` | `config.py` | The picture and video engine |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/api/tasks/{tid}/view` | The finished page; a sandboxed wrapper for study pages and prototypes |
| GET | `/api/tasks/{tid}/artifact` | A study page or document inside the sandbox, fonts embedded |
| GET | `/api/tasks/{tid}/artifact/download` | The page as an HTML file |
| GET | `/api/tasks/{tid}/prototype` | The prototype file with its security headers |
| GET | `/api/tasks/{tid}/mindmap` | A mind map as data for the tree in the card |
| GET | `/api/tasks/{tid}/verification` | The reviewer's score and findings |
| POST | `/api/tasks/{tid}/audio` | Start the voices of a finished script |
| GET, HEAD | `/api/tasks/{tid}/video` | The video overview, built when missing; 409 when something is not ready |
| GET | `/api/tasks/{tid}/export/{fmt}` | PNG (or ZIP), PDF or PowerPoint of any finished task |
| GET | `/api/approvals/{aid}/video` | Where an approved clip stands |
| GET | `/api/engagements/{eid}/media` | Saved images and videos |
| GET | `/api/engagements/{eid}/files/{rel}` | Any file in the engagement folder; HTML gets the prototype policy |
| POST | `/api/engagements/{eid}/uploads` | Upload; a video starts a transcript task |

## Known limits and failure handling

- **Study pages** can ship below their floor after two top-ups; the summary says how many items were kept. They carry no figure outside a quote.
- **Prototypes** fail when the page does not validate or errors in the browser; the rejected file is kept as `prototype.rejected.txt`. The kit build has no independent design review (`review` is saved as `null`). When the render service is down the page ships unopened and the summary says so.
- **Diagrams** need the render service for every family. A poster section the renderer cannot draw is removed and the poster is laid out again.
- **Illustrated infographics** need the picture engine. Without it the poster uses drawn exhibits.
- **Audio** fails when fewer than half the turns pass the check. A failed voice render writes "The voices could not be rendered" on the card. Voices of different sample rates are skipped.
- **Video overview** needs a deck or a picture in the same engagement.
- **Transcripts** run one at a time and stop at four hours or 4 GB. When YouTube blocks this machine, `CAPTIONS_ERROR` records the reason.
- **Clips** are five seconds only and hold the graphics card for several minutes. A clip with no sound is refused.
- **Exports** need the render service for every format, PowerPoint included. A page past 60 pages is truncated (`max_pages: 60`).
- **The picture engine** runs on the host, outside Docker, and is started with `scripts/start_image_engine.ps1`. It keeps graphics memory after a video, so that script restarts it when it sits idle holding more than 2 GB for 20 seconds.
- **Mind map pictures** draw at most eight branches (`mindmap.page` and `family_spec` take the first eight), even though a map may hold up to eleven; all branches stay in `diagram.json` and the tree in the card.

## Questions this chapter answers

**Which model writes a quiz or flashcards?** The artifact seat, Qwen (`qwen3.8:27b-q4_K_M`), in `localstudy.generate`. Code then checks every item.

**Why does my flashcard set have fewer than 50 cards?** Cards without a known source, a copied sentence, or with a figure in their own words are dropped. After two top-up passes the summary reports the shortfall.

**Can a quiz question ask me to recall a number?** No. The prompt forbids it and `check` drops any item whose own words carry a figure its quote does not.

**Who checks a study page?** Code checks each item; then Nemotron, a model from another publisher, scores the page against `localstudy.CHECKLIST`.

**Which model builds a prototype?** In the kit build, Qwen writes both the creative direction and the screen specification. A fixed runtime in `protokit.py` draws the page. Ornith is used only in the hand-written path, which normal requests do not reach.

**How do I know a prototype works?** The render service opens it in Chromium, clicks every screen, and reports script errors, empty screens and dead buttons. A page with errors is not shipped.

**Can a prototype reach the internet or my data?** No. The validator refuses network code, and the page is served in a sandboxed frame with `connect-src 'none'`.

**What draws a diagram?** HiC's native renderer, copied into IA Next Local's render service, from a spec the analysis seat wrote. A mind map is drawn on IA Next's own page by the same service.

**Why is a branch missing from my mind map?** Its quoted words were not found in the passage it pointed at, so `check_section` dropped it.

**Why does my mind map show no percentages?** A mind map sentence that carries a figure is left out by design; only years stay.

**Is the PowerPoint of a mind map a picture?** No. The render service's `/diagram-pptx` reads the saved page or spec into native shapes and editable text.

**Why did my infographic come without illustrations?** The picture engine was not running, or fewer than three ideas survived. The summary names the reason.

**Do I have to approve the voices?** Pressing "Make the audio" on the script's card is the approval. If the agent asks for the voices, an approval card appears first. There is no cost.

**Which voices speak the overview?** Kokoro when its files are installed (`af_heart` and `am_michael` first), otherwise Piper (`en_US-lessac-medium` and `en_US-ryan-medium`).

**How are quotes handled in the audio?** The model names a sentence to quote; code checks it against the passage and speaks it after the turn with the source's name.

**What is a video overview?** The audio overview's MP3 played over the newest deck's slides, as a 1280 by 720 MP4. No model is called.

**Which model transcribes video?** Whisper large-v3 through faster-whisper, on the processor.

**What do I get from a transcript?** TXT, Markdown, SRT, VTT and JSON files, a page, slides, and a new source in the engagement with time ranges per chunk.

**Which model makes pictures?** MOSS-Image-SFT in ComfyUI, with Stable Diffusion 3.5 Large as the recorded fallback.

**Why only five-second clips?** Five seconds is the one tested length of Kandinsky 6.0 Lite Distill; other lengths are refused.

**Why did the PowerPoint download fail?** Editable slides are made by the render service. When it is not running the export says so ("start it with docker compose -f ia-next-local.compose.yml up -d ia-next-local-render") and makes no file.

**Why was a download instant the second time?** The export is kept in the task's `exports` folder under a hash of its source and reused until the source or `exporter.VERSION` changes.

## Journey map downloads and their pictures (2 Dec 2026)

A journey map downloads three ways. The image is the whole map in one picture (the renderer's `whole` mode, `exporter.whole_width`). The PDF and the PowerPoint are the journey's presentation, laid out by `slidepage.journey`: a cover, the finding and contents, an evidence chapter from the engagement's checked findings and themes (`exporter.journey_context`), the persona, the journey at a glance with the experience curve, the map itself cut by lane group, a chapter slide and four detail slides for each phase, the pains that persist, the opportunities with owners, next steps and the publications quoted. `ia_next/journeyart.py` supplies the pictures: line illustrations from the deck's illustration pipeline (`deckstudio.picture_request`, `draw_picture`) for the evidence chapter, each theme, each phase and the close, and the map's lane groups as pictures (`map_pages`, `SLICES`). The phase illustrations also appear on the map itself as a Scene row (`journeymap.page(art=...)`, `journeyart.refresh_page`). A new journey map draws its illustrations as a step of its own task; a map made earlier draws them in the background on its first PowerPoint or PDF download when nothing else is running.

## Picture styles (2 Dec 2026)

Beside the picture style sits the page theme, called a material in the code. `ia_next/hallmark/` holds the fifty Hallmark themes (github.com/Nutlope/hallmark, MIT) unchanged, and `ia_next/materials.py` reads them: `fit` re-inks a theme's tokens for a brand (the theme keeps its own paper and stock colours, the inks and the accent become the brand's, and text is held to its contrast floor), `css` returns the declarations that put a page in a theme and brand, `kit` returns the theme's own stylesheet from `ia_next/hallmark/kits/` (its surfaces, rules, tables, controls, marks and picture treatment; the contract is the README in that folder), `brief` is the theme written out as a reference for a composer, and `deal` picks themes from a request's words. `scripts/materials_gallery.py` builds the gallery that shows every deliverable in every theme and brand, `scripts/kit_shot.py` photographs one theme's kit, and `tests/test_materials.py` holds the contrast and contract checks.

A look is a page theme and a picture style chosen independently, plus the person's own adjustments. One picker, `web/looks.js`, serves two places. From the rail, Looks opens it as a gallery: a list of every deliverable (`materials.deliverables`, thirty entries: decks, diagrams, journey maps, prototypes, reports, tables and each kind of document as `artifact:<kind>`), each showing the look it starts with, and for the one selected any of the fifty themes or Brand standard, any picture style (worlds.HALLMARK, "The theme's own", draws the picture the theme directs, `materials.picture`), and the theme's or the brand's faces. The brand row only changes the preview: a default carries no brand, and each run applies it in the brand chosen for that run. Changes are made by role: a click in the preview (edit mode, `edit=1`) finds the role of what was clicked (the page, panels, body text, headings, the accent or pictures; `roleOf` in the preview page), outlines every element in that role and tells the picker by `postMessage`, which shows that role's controls: colour from the brand's swatches (`materials.ink_swatches` for type and accents) or any colour typed in, heading size and weight steps and a body size step. The picker sends a changed look back to the open preview, which refits in place. "Set as the default" keeps it for that deliverable, "Set for every deliverable" for all of them (kind `*`), Clear removes it. On a deck, diagram or journey map plan card the Look row (`web/plan.js`) opens the same picker on that deliverable; "Use this look" applies it to the card, with a switch that also keeps it as the default. Each deliverable is previewed as itself: the deck and every deliverable whose own form is a page (the journey map, the infographic, the research report, the data table and every kind of document) is drawn at `GET /design/real` by `ia_next/lookpreview.py`, which runs the renderer the deliverable's run uses (`journeymap.page`, docpage's document, persona, competitive and architecture pages, `localstudy.render`, `illustrated.page`, the report page in `exporter`, `datatable.render_html`, and for the deck `deckstudio.render_html`, the deck.html every deck run writes, under `deck.use_brand`) on one sample engagement kept in `ia_next/look_samples.json` (a transit agency's first-time riders; every quote in it is copied from its sample source), inside `materials.use` and `worlds.use` for the look being previewed, with the drawn example pictures for that subject (`lookpreview.picture`); `lookpreview.dress` adds the click-to-change script, scales a stage page to the frame and keeps the scroll position across a redraw (`y`). `GET /api/design/looks` marks these deliverables `real` with their picture slots. The prototype keeps its specimen (a model writes each prototype's screen): `ia_next/themepreview.py` served at `/design/` with `bare=1`; "Draw sample pictures" calls `POST /api/design/sample`, which draws each picture slot on the local engine in that look and keeps the result. `materials.clean_look` cleans the adjustments, `recolour` puts a theme on the chosen backgrounds and moves every text colour (hue kept) until it reads, moving a panel that cannot carry the text and saying so through `GET /api/design/css` (a chosen text colour is moved only until it reads at 4.5:1; a chosen accent gets black or white type on it, whichever reads), `materials.look_rules` turns the type steps into CSS for every page and the preview (heading colour by relative colour on the inherited colour, so a heading on a dark band keeps its light type; sizes by `zoom`), `materials.deck_roles` keeps the deck's pale tone `LIGHT` readable at 4.5:1 on both dark panels (type on the cover and closing, hairlines elsewhere), `deck._font` applies the same steps to slides (titles held to 1.15, the heading colour only on titles in the page's ink), and `brand_faces` replaces every face token a kit reads, not only display and body. The choice reaches the work as the tool arguments `theme` and `look` (brief fields of the same names; an explicit Brand standard is kept as `brand`); `materials.use`, `current` and `current_look` carry them to `deck.use_brand`, which applies `materials.deck_roles` through `deck.themed`, so the deck, its pictures and every page built from `deck.brand_kit` take them. Defaults live in the `look_defaults` row of `prefs` (`materials.defaults`, `set_default`, `PUT /api/design/defaults` with `kind`) and apply when a task renders: a brief field the task carries wins, otherwise `_task_choice` reads the default for `materials.kind_of(task)` (the adjustments through `materials.default_look`: colours belong to the theme they were saved with, so a run, a plan card or the gallery that picks another theme keeps only the type adjustments; until 3 Dec a deck default's white paper and teal ink were laid over every theme a run picked), and `worlds.of` does the same for pictures after the engagement's kept style. A plan card for that kind starts from it, and nothing is set until a person sets it. The theme also reaches the writing: `materials.reference` gives the composer the theme's material, its voice, the forms its pages use and its do-nots in Hallmark's own words (tokens, type and surfaces are code), the picture style in force, the three slide and picture pairs every gallery example was drawn from (`themepreview.SUBJECTS`) as worked examples of matching a picture to its slide, and a line that the evidence rules still decide every claim and number; `builder.run` adds it to the system prompt of every staged composer (deck, journey map, documents, study pages) after the craft floor (the journey map's ask passes it on whenever it differs from its own system prompt; until 3 Dec it dropped it), and adds nothing on the brand's own pages, so a run without a theme asks exactly as before. Every specimen picture shows what its slide is about (`themepreview.SUBJECTS`), so the examples can serve as references without teaching that a picture may ignore its slide. `scripts/themes_proof.py` draws each theme's own pictures through the same request path the product uses, and `tests/test_looks.py` checks the routes, the readable backgrounds, the brand faces, the per-deliverable defaults, the render-time fallback, the role adjustments on pages and slides, and the match between each picture and its slide; `tests/test_lookpreview.py` checks that each deliverable is drawn by its own renderer (the journey map as the map, not slides), that the theme and look reach it, the preview route and that every sample quote is copied from its source.

Until 3 Dec a theme reached a deliverable as colours and two faces, and the faces were never loaded, so most themes fell back to a system face and looked alike; in the dark themes the deck drew titles and cover type in the page's own dark paper (owner: "selecting a theme doesn't at all dramatically change the deck appearance or any of the deliverables appearances ... Some themes just change font colors to something barely legible!"). Three changes carry the whole theme. First, the faces: `scripts/make_theme_fonts.py` fetched the Latin subset of every face the fifty themes use (75 families, open licences) into `ia_next/fonts/themes/`, listed in `ia_next/fonts/themes.json`, and `deck.font_faces_css` embeds them beside the brand faces, so a themed page shows its type offline, in the prototype sandbox and in the render container. Second, the skin: the full Hallmark repo (each theme's site `style.css`, `index.html`, `tokens.css` and theme note) was read into one breakdown per theme, how it draws each composition role (page, title, head, subhead, kicker, label, lead, body, panel, strong band, accent field, rule, quote, cite, table, chip, num, picture frame, marker, chart, foot, control; the logo is never touched), its signature devices and its deck numbers. `scripts/build_hallmark_skins.py` keeps only values that pass `ia_next/skins.py`'s grammar (theme tokens, mixes of them, token gradients and grain textures, never a literal colour) into `ia_next/hallmark/skins/<slug>.json`, and writes `ia_next/hallmark/composition.json`, every element of every deliverable with the role it plays and the surface it sits on. `deck.brand_kit(brand, form)` adds `skins.rules` for the page's renderer (journey, document, personas, competitive, architecture, study:<kind>, infographic, report, datatable; `deckstudio.render_html` adds the deck's), which resolves the tokens for the brand in force and gives each element its role's treatment, moving any text colour that would read under 4.5:1 on its surface until it reads; a picture keeps the theme's frame, corners, shadow and tilt but not its photo filter, since the pictures are drawn in the theme's colours already. Third, the deck: `materials.deck_roles` keeps RAIL and TEAL readable against PAPER both ways (on a dark page the strong surfaces are drawn in the ink family with the paper's dark type on them), and `deck.themed` carries the skin's deck numbers (panel edge, hard or soft shadow, corner radius, title capitals, picture frame and tilt) into the native PowerPoint shapes (`deckstudio._shape`, `_theme_shadow`, `_photo`). A fourth brand, `theme` ("Theme's own"), draws the theme unbranded in its own colours and type with no brand mark (`materials.PURE`, `fit` returns the theme's tokens as written; owner: "there needs to be a pure theme selection option for the branding too!"); it is offered in the Looks brand row, on plan cards, in an engagement's settings and on the deck form, and `router.brand_asked` keeps the model from choosing it unless the person asks for no brand. The composition map comes from an inventory of every renderer's real markup (selectors counted against each sample page), keyed by form through `lookpreview.form`. The build corrects it in three ways: `REMAP` turns containers the inventory called controls into what they are (a PRD section is a rule, a study card a panel; as a control, Broadside filled the PRD section in ink under dark prose), `SUPPLEMENT` adds the elements a layout moves onto another surface (the deck footer on the cover and the closing, the persona quote's cite), and `_surface_from_ancestors` puts any element inside an inventory surface (a quote, a card, a strong band) on that surface, whatever the hand-entered value said; footnote links sit in text on every surface and take their colour from it (`on: inherit`). The renderers' own surfaces are drawn in `var(--paper)` rather than literal white (journey map, documents, infographic, data table, the shared page style; the study pages' quiz colours are tokens), which is white in every brand and the theme's own ground when one is chosen, and `docpage._shell` and `localstudy.render` now embed the kit's faces. In the deck, the brand mark, footers and frame ticks follow the luminance of the ground they are drawn on (`deckstudio._dark_ground`; on the HTML page the cover and closing take the skin's strong surface). A browser audit of the live `/design/real` pages (every theme in all four brands across the fourteen forms, every fold opened, text under 4.5:1, or 3:1 when large, measured against its first opaque ground) found no failing text on a themed page on 3 Dec; the only failures left are on the plain brand pages, where the brand's own colours are used: the NXT and DECIEM deck kickers and NU's grey source lines. `tests/test_skins.py` checks that every skin is written on its own tokens, that every surface and every kind of text on it reads in every theme and all four brands, the resolved stylesheet, the kit and the embedded faces, the composition's surfaces, the themed ground and faces on each page, and that the deck's mark follows its ground.

Brands are data (3 Dec, owner: "add the NXT, Northeastern, and Deciem branded themes as LOOKS to add to the selectable gallery and to have a loader for new branding to load into the system later"). `ia_next/brands.py` is the one registry every list of brands reads: the shipped three come from `brand_tokens.json` with their inks (the order their colours ink a Hallmark theme, formerly a table in `materials`), and a brand added in the Looks gallery is a pack in the data volume, `DATA_DIR/brands/<id>/brand.json`, in the same token shape, with its faces beside it (Latin WOFF2 subsets fetched from Google Fonts at save, embedded by `deck.font_faces_css` like the shipped faces), so it survives a rebuild. `brands.ENUM` (the live brands, then `theme`) is the list object every tool schema's brand enum points at (`agent`, `artifacts`, `audio`, `datatable`, `diagram`, `prototype`, `social`, `themes`, `videotranscript`), changed in place by `brands.reload()`, which also refills `materials._TOKENS`/`BRAND_INKS` and `deck.BRANDS`/`BRAND_NAMES` and clears the themed and font caches (`_refresh_brands` in each), so a new brand needs no restart. A brand starts as a draft, offered only in the gallery's "Preview in" row and brand tiles so every deliverable can be checked in it; "Make live" puts it in the enum, plan cards, engagement settings (`web/engagements.js` `setBrandChoices`, `web/plain.js` `setBrands`, fed by `GET /api/brands` and the `ia:brands` event) and the person's words: `router.brand_of` and `beliefs` read `brands.named` (`#<id>`, or the name, short name or an alias as whole words), and `router.brand_asked` drops an added brand the model chose unless the person named it. The loader reads a file with no model (`brands.extract`, `POST /api/brands/extract`): a PowerPoint template's colours weighted by where they occur (colours set on slides, layouts and masters count more than the colour scheme; a shape's default-style and a master's default-text references are not counted, nor a stock Office scheme colour, so a template's real accent, second colour and navy cover win over Office blue and default black) and its theme fonts or most-used run faces, a PDF's fills by area and its faces by size (headings) and by character count (body), a picture's dominant colours, an SVG's fills and paths. The person confirms every field in the gallery's brand form (name, short name, accent, second, dark, page and text colours, more colours, heading and body faces with the faces found offered as buttons, titles in capitals, an SVG logo or typeset wordmark lines), and `brands.complete` derives the full colour block from those few, each derived colour moved until it reads where it is used (text 7:1, kickers 4.5:1), swaps proprietary faces for their open matches (`FACE_SWAP`, Calibri to Carlito) and keeps an SVG mark as validated paths only (`_safe_svg`); without one, the name is typeset in the brand's heading face, centred in a thin box (`deck.lockup_svg`, DECIEM's two-line lockup unchanged). `POST /api/brands` saves (a shipped brand is refused), `PUT /api/brands/{id}` makes it live or a draft, `DELETE` removes it. In the gallery each brand is also a look, a tile beside the fifty themes drawn from its own rail, accent, page and display face: it sets Brand standard and previews in that brand; on a plan card it also sets the run's brand when the card offers it. A default saved from a brand tile stores Brand standard without a brand, like every default. `tests/test_brands.py` checks the derived colours read, the face swap, the SVG cleaning, extraction from a generated PowerPoint, a picture and an SVG, the draft, live and removed states reaching the enum, the tool schemas, the router, the deck and the materials tables, an edit keeping its logo and status, and that the shipped brands cannot be changed.

Every generated picture is drawn in a picture style, called a world in the code. `ia_next/worlds.json` is the catalog: sixteen drawing and print traditions (architect's line, editorial poster, patent drawing, linocut, blueprint, cartographic and others), each written as two to four sentences of visual law with the brand's colours as token names. `ia_next/worlds.py` reads it. A world reaches the plan card only when its record says `approved`, which the owner sets after seeing it drawn by the local picture engine; `scripts/worlds_proof.py` draws that proof sheet. The architect's line, the editorial poster and "No picture" are approved today.

The deck, journey map and diagram tools take a `pictures` argument, shown on the plan card as "Pictures". The choice is kept in the task's brief. `deckstudio.picture_request` asks `worlds.current()` for the world in force (the working task's, or the one set by `worlds.use` around a call made outside a task), so decks, journey maps and infographics all follow it; the default world returns the line illustration request unchanged. "Change a picture" can draw one picture again in another style (`POST /api/tasks/{tid}/pictures/{n}` with `world`; `GET /api/pictures/styles` lists them). `craft.FLOOR` and `craft.IMAGERY` carry the craft floor and the picture rules into every composer prompt. The method follows Impeccable (github.com/pbakaus/impeccable, Apache 2.0); the plan is `plans/impeccable-visual-worlds-plan-2026-12-02.md`.

