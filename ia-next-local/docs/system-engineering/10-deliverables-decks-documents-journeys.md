# Deliverable pipelines, part A: slide decks, documents, journey maps, data tables and career documents

## In plain words

IA Next Local can turn the evidence in an engagement into finished work: a slide deck, a written document, a journey map, a data table, or a resume and cover letter. Each one is made the same way. A local model writes the content as structured data in small steps. Code then checks that data (every quote must be in its source, no made-up numbers, titles must be real sentences) and repairs or removes what fails. Code, not the model, draws the page and the PowerPoint from the checked data, using the brand's colors and fonts. The person sees each step on the task's card while it runs, opens the result as a page, and downloads it as PowerPoint, PDF, pictures or other files.

Research reports, themes, study pages (study guide, FAQ, quiz, flashcards, chronology), prototypes, diagrams, audio and video are covered in other chapters.

## Where this lives

| File | What it does |
|---|---|
| `ia_next/deck.py` | Brand tokens and the three brands (`nxt`, `nu`, `deciem`), title rules, the `start_deck`, `revise_slide` and `rebrand_deck` tools, the deck task runner `run_deck_task`, shared PowerPoint helpers. |
| `ia_next/deckstudio.py` | The Deck Studio: the storyline plan, slides written three at a time, every deck check and repair, pictures, the native PowerPoint writer, the HTML preview, re-render and one-slide revision. |
| `ia_next/slidepage.py` | Lays a finished journey map, persona set, competitive analysis, architecture or plain document out again as 16:9 slides (`slides.html`) for the editable PowerPoint and the PDF. |
| `ia_next/narrated.py` | The video overview. It only reuses the newest deck's slides as pictures under the audio overview; it is described in the audio and video chapter. |
| `ia_next/artifacts.py` | The `start_artifact` tool, the list of document kinds (`KINDS`), the document task runner `run_artifact_task`, the quote check and quote repair, the sandbox headers. |
| `ia_next/localhic.py` | Catches the call that would go to HiC's paid artifact engine (`/api/jobs` with op `/api/artifact/generate`) and runs `localartifact.generate` on this machine instead. |
| `ia_next/localartifact.py` | The local author: outlines per document kind, the stepped plan-then-sections writer, the three shaped kinds (personas, competitive or gap, architecture), the no-figures editor, lifestyle photographs. |
| `ia_next/builder.py` | The one builder engine: a `Spec` of `Step`s run in order with one `ask` function. Used by personas, architecture, competitive analysis, journey maps and the deck's rewrite pass. |
| `ia_next/docpage.py` | Draws the on-screen document page: folding sections, persona tabs, the capability matrix, the architecture drawing, footnote-style citations. |
| `ia_next/pagestyle.py` | The shared page CSS (`pagestyle.CSS`): mono kicker, statement heading, standfirst, hairline panels. Light mode only. |
| `ia_next/journey.py` | The Journey Cartographer entry point. In this build `journey.build` hands straight to `journeymap.build`. |
| `ia_next/journeymap.py` | The local journey map: frame, one step per phase, synthesis, quote check, the page with the experience curve. |
| `ia_next/datatable.py` | The Table Analyst: one call, then a cell-by-cell check, a page, a CSV and JSON. |
| `ia_next/career.py` | Resumes, cover letters and portfolios (`start_career_doc`), copy editing in chat (`edit_copy`), the truth and voice audits, the form editor and the change approval. |
| `ia_next/jobsearch.py` | The job finder: search words from the resume, posting filter, reader, fit score 1 to 5. |
| `ia_next/depthlevel.py` | The detail level (concise, standard, detailed) that sets slide, section, phase and quote counts. |
| `ia_next/exporter.py` | Every download: PNG, PDF and PowerPoint for any finished task. |
| `ia_next/plan.py` | The plan card shown before any of this work starts. |

## How a deliverable starts: hashtag, tool and plan card

Every deliverable in this chapter starts from a tool call the conversation model makes. The router (`ia_next/router.py`, `HASHTAG_TOOLS`) maps hashtags to tools:

| Hashtag | Tool | Deliverable |
|---|---|---|
| `#slides`, `#deck` | `start_deck` | Slide deck |
| `#journey` | `start_journey_map` | Journey map |
| `#datatable`, `#table` | `start_datatable` | Data table |
| `#resume`, `#cv`, `#coverletter`, `#cover-letter`, `#portfolio` | `start_career_doc` | Career document |
| `#brief`, `#prd`, `#roadmap`, `#strategy`, `#personas`, `#persona`, `#blueprint`, `#competitive`, `#gap`, `#architecture`, `#arch`, `#org`, `#audit`, `#whitepaper`, `#explainer`, `#recs`, `#recommendations`, `#case-study` (and the study hashtags) | `start_artifact` | Document of that kind |

`router.HASHTAG_KINDS` turns the document hashtag into the `kind` argument (`#audit` becomes `tech-audit`, `#recs` becomes `recommendations`, `#architecture` becomes `arch`). `router.KIND_WORDS` does the same for plain words such as "gap analysis", "executive brief" or "white paper". In the router table `#report` and `#research` go to the research report tool, not to `start_artifact`.

When the tool is called inside a conversation, `agent.py` first calls `plan.gate`. Nothing starts. A plan card is written instead (`plan.py`, table `plans`). The card lists the steps from `plan.KINDS`, an expected time per step (the median of that specialist's finished runs on this machine, else the figure in `KINDS`), choices read from the tool's own argument enums (`options_for`: Brand, Layout, Kind and so on), and what the request was understood to mean. For tools in `plan.NEEDS_EVIDENCE` (`start_deck`, `start_journey_map`, `start_artifact`, `start_datatable` among them) the card can add a research step or a Reddit collection step first. When the person presses Start, `plan.start` runs the steps in order outside the chat turn.

`plan._files_option(tool, args, request)` adds the choice "Files" (key `files_set`). It appears only for a tool in `NEEDS_EVIDENCE`, in an engagement, when the work rests on the person's files (the arguments carry `source_ids` or `files_set`, or `router.files_basis` reads the request that way) and the engagement holds at least two sets. `_files_choices` builds the sets from `transcripts.sittings`: up to four sittings of uploads, newest first (`sit0`, `sit1` and so on, each labelled with its file count, time and first two titles), plus `all` for every file. The card starts on the set that matches the given `source_ids`, else the newest.

`plan._evidence_options(tool, args, request)` adds two choices for a tool in `NEEDS_EVIDENCE` and for `start_research_report`, after the "Data packs" choice from `_pack_option` when there is one. "Evidence from" (key `period`) offers Today, Last 7 days, Last 30 days, Last 90 days, Last 12 months and Any date, plus "30 days, more if thin" (`FILL_CHOICE = "30+"`) when the request names no period and `studio.FILL_DAYS` is on. Its starting value is the argument's own period, else the engagement's saved period, else the period of the engagement's earlier research, else "30+" or the choice nearest `currency.window` of the request. "Depth" (key `depth`) offers Fast and Deep and starts on the argument's value, else the engagement's saved depth, else `studio.depth_of` of the request.

| Tool | Plan card label | Specialist steps on the card |
|---|---|---|
| `start_deck` | Deck | Deck Composer: "Writes the slides, draws the pictures, builds the PowerPoint" (default 840 seconds; when the request states a slide count, time is seconds per slide from the last three decks times that count) |
| `start_artifact` | Document | Artifact Studio (local author); Verifier |
| `start_journey_map` | Journey map | Journey Cartographer |
| `start_datatable` | Data table | Table Analyst |
| `start_career_doc` | Career document | Career Parser; Job Analyst; Career Writer; Recruiter Reviewer; Auditor; Renderer |
| `start_career_doc` with mode `find_jobs` | Job search | Career Parser; Job Finder; Posting Reader; Fit Scorer (`plan.JOB_STEPS`) |

Three rules apply to every one of these tools before a task is created. `deck.clean_source_ids` checks every named source id against the engagement and returns an error that lists the real ids when one is unknown. `attachments.unnamed_fresh` refuses a request that came with fresh attachments but did not name them (unless `whole_engagement` is true). The task is created with an idempotency key (a SHA-256 of the arguments), so the same request twice reports the first task.

Each task runner then calls `transcripts.run_uploads_first`, which analyses any attached files that have not been read yet. If that fails, the task fails with a message saying the files could not be analysed.

## The model seats these pipelines use

The seats are in `config.SEATS`. `config.LOCAL` is `True` in this build.

| Work | Seat | Model |
|---|---|---|
| Deck storyline, slides, title and figure repairs, slide revision | `artifact` primary | `qwen3.8:27b-q4_K_M` |
| Documents of every kind, the no-figures rewrite | `artifact` primary | `qwen3.8:27b-q4_K_M` |
| Journey map steps | `artifact` primary (the node is labelled with the `analysis` primary, which is the same model) | `qwen3.8:27b-q4_K_M` |
| Data table | `analysis` primary | `qwen3.8:27b-q4_K_M` |
| Career parser, job analyst, writer, reviewer, copy editor, job fit scorer | `artifact` primary (`career._ask`) | `qwen3.8:27b-q4_K_M` |
| Document review | `verifier` seat, chosen by `verify.judge_model_for`: the verifier primary when its publisher differs from the author's, else the secondary | Nemotron 3.5 Lightning 30B primary, Qwen secondary. `config.vendor_of` reads the publisher from the model name: "nemotron" is nvidia, "qwen" is alibaba, "ornith" is ornith, "minicpm" is openbmb. The authors here are Qwen (alibaba), so the reviewer is Nemotron (nvidia). Qwen would review only work whose author is a Nemotron model. |
| Deck pictures, persona and journey photographs | `image` primary, through the local picture engine (`localmedia.image`) | `comfyui:moss-image-sft` |
| Deck quote placement by meaning, resume-to-posting match score | the local embedding model (`localrank.scores`, `librarysearch.embed`) | set in those modules |

`providers.claude` is only a name kept from the cloud build. In this build it calls `providers.chat`, one local chat call to Ollama. `providers.openai_image` calls the local picture engine. No call leaves the machine.

## Brand tokens and the three brands: nxt, nu and deciem

Every deliverable in this chapter takes its colors and fonts from brand tokens, never from the model. `deck.load_brands` reads `ia_next/brand_tokens.json`, a read-only copy of HiC's design system, and builds one palette per brand: `nxt` (NXT Humans), `nu` (Northeastern University) and `deciem` (DECIEM). If the file cannot be read, hand-copied fallback palettes in `deck._FALLBACK` are used for `nxt` and `nu`; DECIEM exists only in the token file.

`deck.brand_id` turns a request value into a brand id. Names a local model may write ("northeastern", "neu", "huskies", "nxt humans", "the abnormal beauty company") are mapped to the id. Anything unknown is `nxt`.

`deck._complete` derives the roles the tokens do not state. The kicker on the dark cover keeps the brand's kicker color only when its contrast against the cover is at least 4.5 to 1, else the hairline tone. Three roles keep small brand-coloured text readable on the plain brand pages (3 December 2026, owner's choice: a darker token of the same brand, never a new colour): `KICKER_ON_LIGHT` is the first of the brand's cyan and teal that reads at 4.5 to 1 on white, else the ink (NXT and theme's own take teal, DECIEM black, Northeastern keeps its red); `ACCENT_ON_DARK` keeps the accent on the dark rail only at 4.5 to 1, else white (Northeastern's red numbers on navy turn white); `ACCENT_ON_DEEP` does the same at 3 to 1 for the large numbers on the dark panel. `load_brands` replaces a muted tone that falls under 4.5 to 1 on the paper or the panel with the ink (Northeastern's grey source lines). `brand_kit` sends the two accent roles to pages as `--accent-on-dark` and `--accent-on-deep`. The title width estimate follows the display face (`_FACE_WIDTH`: Saira Condensed 0.0052, Lato 0.0068, Poppins 0.0098 inches per character per point). A brand whose mark is a typeset lockup (DECIEM) gets `TITLE_CAPS` from the token `title-transform: uppercase` and `CHROME_RAIL = False`, so its slides have no dark rail and no dot mark.

Two functions hand the brand to the renderers. `deck.use_brand(brand)` is a context manager that swaps the module's color and font constants while one deck is drawn, under a lock (`_BRAND_LOCK`), so two decks drawn at once cannot mix palettes. `deck.brand_kit(brand)` returns CSS custom properties (`--rail`, `--accent`, `--deep`, `--ink`, `--font-display`, `--font-body`, `--title-transform`, `--radius: 3px`), the brand mark as inline SVG, the brand name and embedded font faces (`font_faces_css`, WOFF2 subsets under `ia_next/fonts/`). Every HTML page in this chapter starts from that kit plus `pagestyle.CSS`.

## Slide decks: tool, hashtag and what the task does

A slide deck starts with the `start_deck` tool (`#slides` or `#deck`). Its arguments are `engagement_id`, `audience` (required, else the error "name the audience for the deck"), `outline` (the person's own slide list, or empty), `brand`, `source_ids` and `whole_engagement`. `deck.start_deck_task` creates a task of kind `deck` with budget `DECK_BUDGET_USD = 2.50` and starts the thread `run_deck_task`.

`run_deck_task` reads uploads first, opens one node named "Deck Composer" on the `artifact` seat, and calls `deckstudio.build(eid, brief, tid, ledger)`. The older `deck.build` (6 to 10 slides, `results/deck.pptx`) is still in the file but the task runner does not call it.

### Step 1: the material and the fixed head of every message

`deckstudio.build` loads findings and sources with `material.load` (research findings, analysed uploads and Reddit listening). When the person named sources, `deck.scope_material` keeps only those. `secondbrain.material` returns each source as chunks, and `secondbrain.as_prompt` formats them.

The outline is kept only if it is the person's own. `own_outline` counts an outline item as theirs when at least 60 percent of its words of four letters or more appear in the request, and keeps the outline when at least half the items pass. An outline the conversation model invented is dropped and the deck is planned from the material.

The head of every message holds the audience, the engagement title, the goal, a line of the person's preferences (`beliefs.writer_line`), any required-source instruction, the outline (or "none given" plus `ROLES`, nine named slide roles), and the findings with their checked quotes. `skills.active_text("deck_composer", SYSTEM)` supplies the system prompt, so a promoted version of the Deck Composer skill takes effect.

### Step 2: the story plan (the storyline)

With `config.DECK_STEPS` on (the default), `compose_in_steps` plans the whole deck in one short call before any slide is written. The storyline is a list of slides, each with a layout, a kicker, an action title, a one-sentence purpose and the one to three source ids it rests on (`STORY_SLIDE`, `STORY_TASK`).

There are three ways the storyline is made:

1. **The person gave an outline.** The storyline is a cover plus one slide per outline item, with no model call.
2. **The request says "themes" and the engagement has finished themes.** `_themes_story` lays it out in code: cover, one statement slide, one cards slide per group of themes (two when a group has more than four), a quote slide for the best-evidenced theme, then a closing slide.
3. **Otherwise the model plans it.** The slide count comes from `depthlevel.DECK_SLIDES`: concise 6 to 8, standard 10 to 13, detailed 16 to 20, cover included. A count the person states ("a 50 slide deck") replaces the range, bounded to 3 to `MAX_STATED_SLIDES = 80`, and an event `deck_count_stated` is recorded. The reply is asked for with 3,000 tokens (5,000 above 13 slides).

The plan is then checked in code by `story_problems`:

- CASE slides (a slide about one named organization) are capped by `depthlevel.DECK_CASES`: 0 for concise, 1 for standard, 3 for detailed.
- The same layout may appear at most `MAX_RUN = 2` times in a row.
- No layout may be on more than `MAX_SHARE = 0.4` of the slides after the cover (checked when there are six or more).
- There must be a closing slide.
- Two slides whose title and purpose share half their word stems are flagged as the same point.

If there are problems, the plan goes back to the model once with the problems named (event `deck_story_revised`). If the second plan still fails, `repair_story` fixes it in code: extra CASE slides get the kicker FINDING, a third slide in a run rotates to the next layout in `ROTATION`, and the last slide becomes the closing slide.

`fix_story` then looks at the deck title, the answer, and every slide title and purpose with `plan_line_problems`. A line fails when it states a figure outside quotation marks or when it is an instruction to the writer (`WRITER_NOTE`: "open by", "the deck should", "frame the story"). Failing lines are rewritten in one call. A line that still fails loses the failing sentence; a title that still fails is left empty so the slide writer titles it.

When most sources are the person's own files (no URL), the plan task asks for one quote slide in every four and hands the model up to 14 clean, quotable sentences from the recordings (`evidencequality.quotable`).

### Step 3: slides written three at a time, each batch saved

The slides are written in batches of `BATCH = 3`. Each call gets the head, the whole storyline, up to `BATCH_CHARS = 36,000` characters of source passages (the cited sources first), the themes and quotable sentences for those slides, the titles of the last six slides written, and `BATCH_RULES`. The reply schema requires exactly that number of slides, with 4,500 tokens at medium effort. A failed batch is asked once more; a second failure fails the deck.

After the storyline and after every batch, the state is saved to `results/decks/_partial/<key>.json`. A retry within 24 hours with the same inputs resumes from the last saved batch. The file is deleted when the deck is complete. The card shows lines such as "planning the storyline (standard: 10 to 13 slides)" and "writing slides 4 to 6 of 12".

A stepped deck never plans a plain `bullets` slide (`STEP_LAYOUTS`). The layouts are `cover`, `statement`, `cards`, `layers`, `table`, `flow`, `architecture`, `quote`, `bullets` and `closing`.

### Step 4: the checks and repairs in code

The checks run in this order in `deckstudio.build`:

1. **`normalize`.** Unknown layouts become `bullets`. Every field is cleaned and capped (title, subtitle 260 characters, takeaway 200, at most 4 points, 4 cards, 5 layers, 5 steps, 4 columns by 6 rows). A layout without its content falls back to `bullets` (fewer than 2 cards, 2 table rows, 3 steps, 3 layers, or an architecture with fewer than 2 sources or no views). A slide whose title repeats an earlier title, or shares 75 percent of its word stems with one, is dropped and counted. Speaker notes pass through `spoken`, which removes stage directions ("Highlight...", "this slide").
2. **Requested sources.** If the person asked for a kind of source (for example a subreddit) and fewer than half the slides after the cover cite it, or a shared theme is missing, the builder engine runs one rewrite step ("Deck Composer: rewrite for the asked-for sources") and keeps the better draft. If no slide cites those sources even after the rewrite, the deck fails and is not shipped.
3. **Closing slide.** Only the last closing slide stays a closing slide and it is moved to the end.
4. **`check_quotes`.** A quote stays only if its normalized text is inside its cited source's text. Spoken quotes with filler are replaced by a clean sentence from the same recording, or by the best clean sentence any recording holds for that slide. A slide that loses its quote becomes `bullets`, and the kicker "IN THEIR WORDS" becomes "THE EVIDENCE".
5. **`fit_quotes`.** For recordings, each quote is placed by meaning with the embedding model: `localrank.scores`, which uses `qwen3-embedding:0.6b` (`localrank.MODEL`) on Ollama. When the embedder does not answer, shared words decide. A replacement must score at least `QUOTE_FIT = 0.62` and beat the writer's own choice by 0.05; the writer's own clean choice is kept from `QUOTE_KEEP = 0.5`. No sentence is shown twice.
6. **`strip_source_ids`.** Source ids such as "S59" are removed from every text a reader sees.
7. **`fix_titles`.** `deck.title_problems` rejects a title with a digit, a figure in words, more than `TITLE_MAX_WORDS = 12` words, more than 90 characters, fewer than 4 words, an em-dash, a banned phrase, or a figure of speech (`_FIGURATIVE`). Failing titles get one rewrite call at low effort. A title that still fails is kept and recorded as an open check.
8. **Sentence case** for titles, with names keeping their capitals.
9. **`fix_figures`.** Every line of the deck's own words that states a figure, in digits or in words, is rewritten once without it. A line that still has one loses that sentence; if nothing else remains, it is recorded as a `naked-number` check.
10. **`figures_slide`** (`config.DECK_FIGURES_SLIDE`). One cards slide, "Sources report these figures in their own words", is built in code from two or three verified finding quotes that carry a figure, one per source, and placed before the closing slide.
11. **Pictures.** `make_images` makes one picture for each slide that has an `image_prompt`, up to `LOCAL_MAX_IMAGES = 80`. Every picture is a line illustration in one style, the cover and the statement slides too; no photograph is made (`DECK_PHOTOS = False`, since 1 December 2026). `picture_request` takes any photograph wording out of the slide's request and adds `illustration_style()`: line work only in the brand's own colors, with two or three small touches of the accent, people small in a whole scene and never close up so their anatomy holds, and no text. Cover and statement pictures are drawn tall (1024 by 1280) to fit their tall panels whole, the others 1024 by 1024 (`picture_size`). A picture that fails leaves its slide without one. Any picture of a finished deck can be made again from its panel (Change a picture). Each picture is drawn by `draw_picture`: the engine is told what to avoid in its own field (`PICTURE_AVOID`: extra or fused fingers, extra or merged limbs, letters, logos), then the local vision model looks at the result (`check_picture`) and lists clear defects in how people are drawn. A flagged picture is drawn again from another seed, up to `PICTURE_TRIES = 3`, and the try with the fewest defects is kept. Defects that remain are saved on the slide and shown beside it under Change a picture. A check that cannot be made reports none, so no picture is lost to it. Measured on 1 December 2026 on eight scenes of people holding things: three passed on the first try, five after redraws, and a clean picture took about a minute against three to four for one drawn three times. The vision model is a general one, so it can flag a sound picture or miss a subtle fault. The check is off by default since later on 1 December 2026: on a real deck of fourteen pictures it added about half an hour, because the graphics card cannot hold the picture model and the vision model together. Pictures are drawn once unless `IA_NEXT_PICTURE_CHECK=1` is set.
12. **`verify.deterministic`** runs over the visible text and its findings are stored as open checks.
13. **`sources_slides`** (`config.DECK_SOURCES_SLIDE`). Table slides titled "Sources" and "Sources, continued" list publication, article and date for every cited source, four rows a slide, at most five slides.

### Step 5: the native PowerPoint, re-opened and checked

`deckstudio.write_pptx` writes a 13.333 by 7.5 inch deck with python-pptx inside `deck.use_brand(brand)`. The PowerPoint cover takes the same ground as the page cover (`_cover_ground`, 3 December 2026, owner's choice): in a theme it is the theme's strong surface and its type colour, otherwise the brand's rail and paper. Cover type that would read under 4.5 to 1 on that ground takes the ground's own type colour, and DECIEM's lockup takes it too. Every word is real text in a title placeholder, a text box, a shape or a table. Drawn diagrams are real shapes. Sources go in each slide's speaker notes (`deck.notes_for`; the cover's notes list all sources) and in a footer line. No reading text is set under `MIN_PT = 10` points; text that would need a smaller size is trimmed to whole sentences.

`verify_pptx` re-opens the file. It fails the deck (`DeckCheckError`) when the slide count differs, a title is missing or differs from the composed title, the title is not the first shape, a shape type is not allowed, a picture is not named "Photo", the notes have no "Sources:", visible text shows a source pointer or a broken character, or a full-slide shape covers the title.

### Files a deck writes

All under `/data/engagements/<id>/results/decks/<task id>/`:

| File | Content |
|---|---|
| `deck.pptx` | The native, editable PowerPoint. |
| `deck.html` | The HTML preview, one 16:9 card per slide, with speaker notes and sources. This is the task's result page. |
| `deck.json` | Title, answer, outline, model, brand, every slide, dropped quotes, rewritten titles, picture count, open checks, `slides_written`, evidence pointers. |
| `sources.json` | The id, title and URL of the sources the deck was built from. |
| `image_<n>.png` | One picture per slide that has one. |
| `deck.v<N>.json` | The previous version, written before each slide revision. |

The summary on the card reads like "12 slides (cover, statement, cards, ...), 6 images, 3 verified quotes (1 dropped), 2 open checks", and adds how many repeated slides were left out.

### Changing a finished deck

`revise_slide` (tool, one model call, budget `REVISE_BUDGET_USD = 0.75`) rewrites one slide. `deckstudio.revise_slide` sends the slide, the deck's titles, the findings and the sources, normalizes the reply, checks its quote and title, keeps the slide's picture, saves `deck.v<N>.json` and re-renders. `rebrand_deck` (tool, and `POST /api/tasks/{tid}/rebrand`) calls `deckstudio.rerender`: the same slides, pictures and sources drawn again in another brand with no model call.

### How a deck downloads

`GET /api/tasks/{tid}/download` returns `deck.pptx`, named from the deck title. `GET /api/tasks/{tid}/export/pptx` returns the same native file. `export/pdf` prints the preview one slide to a page (1280 by 720). `export/png` returns a ZIP of slide pictures.

## Documents: tool, hashtag, kinds and the task

A document starts with the `start_artifact` tool. Its arguments are `engagement_id`, `kind`, `goal`, `brand` (required), plus `audience`, `source_ids`, `whole_engagement` and `render_mode` (`document` or `slides`). In this build no spend approval is asked, because `config.LOCAL` is true.

### Every document kind

`artifacts.KINDS` lists the kinds. `localartifact.OUTLINES` says what each must cover.

| Kind | Label | What the outline asks for |
|---|---|---|
| `prd` | product requirements document | Problem and evidence; users and jobs; goals and non-goals; a requirements table; risks; what ships first. |
| `roadmap` | roadmap | Where things stand; a table of phases; why that order; risks to the sequence. |
| `recommendations` | recommendations | The central problem; five to seven recommendations, each with evidence, an owner and the condition under which the alternative wins. |
| `strategy` | strategy | Diagnosis, guiding policy, coherent actions, what is not done. |
| `brief` | executive brief | The answer first; three supporting facts; the decision asked. |
| `blueprint` | service blueprint | A table of stages (customer action, front-stage, back-stage, systems, touchpoints); failures; fixes. |
| `personas` | personas | Shaped kind: a persona set (see below). |
| `competitive` | competitive analysis | Shaped kind: competitive gap analysis. |
| `gap` | competitive gap analysis | Shaped kind: the same schema as `competitive`. |
| `arch` | architecture map | Shaped kind: zones, components, flows, failures, target. |
| `org` | org chart | A table of roles; where hand-offs fail; changes the evidence supports. |
| `tech-audit` | technology audit | A table of systems (purpose, condition, evidence); risks and debts; keep, fix or replace. |
| `mindmap` | mind map (written) | The subject; five to seven themes as plain claims. A drawn mind map uses the diagram tool. |
| `case-study` | case study | Situation; what was done; what changed; what transfers. |
| `report` | report | The answer first; findings with evidence; what remains open; what to do. |
| `whitepaper` | white paper | The question; what the evidence establishes; the argument; what follows. |
| `explainer` | explainer | The question; definitions; the mechanism step by step; examples; practice. |
| `heuristic-ux` | heuristic UX review | What was reviewed; a table of findings by heuristic; fixes in order. |
| `research-plan` | research plan | The decision; the questions; a table of methods and sources; what would change the plan. |
| `studyguide`, `faq`, `chronology`, `flashcards`, `quiz` | study formats | Written by `localstudy.py` (another chapter). |

A kind with no outline gets the `report` outline.

### The task, step by step

`run_artifact_task` does this:

1. Reads uploads first, then opens the node "Artifact Studio (local author)".
2. `corpus_for` builds the corpus: the checked findings as lines (`- [S3] claim | quote: "..."`), then each source's text as chunks. It raises "the named sources have not been read into this engagement yet" when the scoped sources are empty.
3. `artifacts.generate` posts a job to HiC's job route. `localhic.intercept` catches it and runs `localartifact.generate` locally. The task polls every `POLL_SECONDS = 5` and gives up after `MAX_WAIT_SECONDS = 40 minutes`.
4. Em-dashes in the returned page are replaced with commas, and `inline_brand_assets` swaps any logo reference for the brand's own vector mark.
5. `unverified_quotes` finds quotes that are in no source, `repair_quotes` repairs them, and the check runs again (see below).
6. The page, data and slides are written to the task folder.
7. A second node, "Verifier", runs `verify.judge` with the reviewer model. If the review fails to run, the document is kept and the node says so.
8. `verification.json`, `artifact.json` and `sources.json` are written and the task is marked done.

### The stepped writer for plain documents: plan, then one call per section

For every kind that is not shaped, `localartifact.generate` uses `generate_in_steps` (with `config.DOC_STEPS` on). The system prompt is `SYSTEM`, filled with the kind's label, its outline and `craft.EDITORIAL`.

The plan call (high effort, 2,500 tokens, 4,000 when more than seven sections) returns the title, the standfirst, three or four takeaways and the sections. Each planned section has a heading, a key point and a `covers` line naming the source ids it rests on. The number of sections comes from `depthlevel.DOC_SECTIONS`: concise 3 to 4, standard 4 to 7, detailed 7 to 10.

Each section is then its own call (medium effort, `STEP_TOKENS = 4500`). With `config.DOC_SECTION_SOURCES` on, `only_sources` cuts the material down to the source blocks the plan line named, when that is under 85 percent of the full material. The section returns its heading, key point, paragraphs (`depthlevel.DOC_PARAGRAPHS`: one or two, two to four, or three to five), one or two verbatim quotes and an optional table. A section with no paragraphs is asked once more and then left out. If the plan has no sections the build fails.

Three repairs follow in code:

- `tidy`: a paragraph given twice is kept once, announcing openers ("Put simply:") are cut, a standfirst that repeats a paragraph is emptied, and a title that is only the document type takes the first heading.
- `no_figures`: `figure_in` finds any figure the writer states in their own voice, in digits or words (a year, a citation and a number inside a source's name are not figures). One call rewrites those passages. A rewrite is kept only if it has no figure, keeps every citation, is at least half as long and has no quotation marks. Otherwise the sentences that state the figure are removed.
- Source titles are collected from the corpus for the citations.

`docpage.document` draws the page and `slidepage.document` draws the slides.

### The shaped kinds: personas, competitive gap analysis and architecture

`localartifact.SHAPED` gives four kinds (`personas`, `gap`, `competitive`, `arch`) their own schema, system prompt and page, unless `render_mode` is `slides`. They are written on the builder engine by `_generate_shaped`. Every step is one call at medium effort with `STEP_TOKENS = 4500`, and each schema passes through `bounded` (strings capped at 700 characters, lists at 8 items) so a local model cannot fill one field forever.

| Kind | Steps (each is a line on the card) | Shape check (`shaped_ok`) |
|---|---|---|
| Persona set | "UX Researcher: behavioural dimensions and clusters" (required); then "UX Researcher: persona N of M" once per persona | At least two personas with a name, two goals and behaviours or frustrations; at most five kept |
| Architecture | "Solutions Architect: zones and components" (required); "what moves between them"; "weak points and the target" | At least two zones and four components placed in a zone |
| Competitive or gap analysis | "Strategist: who is compared" (required); "capability matrix"; "case studies and gaps" | At least two named competitors and three matrix rows |

A failed shape check fails the task with the reason. After the steps, a stage named "Editor: no figure in the writer's own voice" runs `no_figures` and reports how many passages were rewritten. `calm` then settles runs of repeated citations and replaces em-dashes with commas.

For a persona set, `lifestyle_images` makes one photograph per persona from that persona's own portrait brief (1152 by 768, stored as JPEG at quality 84). If the picture engine is not running, each persona keeps its numbered mark and the set still ships. The saved data keeps the brief, never the picture bytes.

The reviewer of a shaped kind reads a plain-text version (`plain`) in which each claim keeps its `[S1]` mark, against a checklist for that kind (`CHECKLISTS`).

### The one builder engine

`builder.run(spec, head, ask, model, tid)` is the loop all the stepped builders share. A `Spec` lists `Step`s. Each step has a card line (`stage`), an instruction (`task`), a schema, and options: `each` (one ask per item, such as one per persona), `fresh` (the reply starts the document), `required` (a failure fails the build), `defaults` (keys set to empty lists when an optional step fails), `after`, `say` (the line shown on the card), `then` (a check that may raise), `when` and `times` (a repair pass that runs only while needed), and `merge`. Every message starts with the same material (`prompts.head`), so the model server reuses its reading of it. Each step is wrapped in `store.stage`, which is what makes it a visible line on the task card. A failed step raises `ValueError` or `providers.ProviderError`.

### The quote check and the quote repair

`artifacts.quoted_passages` collects what the page presents as quotations: text inside `<blockquote>` or `<q>`, and text inside quotation marks of 24 to 400 characters within one run of text. Attributions in `<cite>` are ignored.

`unverified_quotes` compares words only (`_words` strips punctuation and typography). A quote of 40 or more letters also passes when its letters run unbroken in a source, which covers PDF text with split words.

`repair_quotes` is free and only narrows. A quote whose closest source sentence matches at a ratio of 0.85 or more takes that sentence's exact words. Any other quote loses its quotation marks, so it no longer stands as a quotation. The card says how many were restored and how many are no longer shown as quotes.

### Files a document writes

All under `results/tasks/<task id>/`:

| File | Content |
|---|---|
| `artifact.html` | The document page (the task's result). |
| `slides.html` | The same data as 16:9 slides, for the editable PowerPoint and PDF. |
| `data.json` | The structured data of a shaped kind, so page and slides can be drawn again. |
| `verification.json` | The reviewer's score and items, plus `quote-not-in-source` findings. |
| `artifact.json` | Kind, label, brand, goal, evidence, quote counts, the review. |
| `sources.json` | Id, title and URL of the sources. |

### What the person sees and how a document downloads

The page is served by `GET /api/tasks/{tid}/view` inside a sandboxed iframe (`sandbox="allow-scripts"`) with the strict policy `artifacts.ARTIFACT_CSP`. A plain document shows the takeaways first, a section bar, and sections that fold to their one-sentence key point. Citations are small footnote numbers that name the source on hover. A persona set has a tab per persona and a comparison tab. A competitive analysis has a matrix whose cells open the reason behind each rating and a gap table that filters by priority. An architecture shows zones with components and flows drawn only in the gutters, plus a table of every flow. The page is complete without scripts.

Downloads: `GET /api/tasks/{tid}/artifact/download` (the HTML), and `export/png`, `export/pdf`, `export/pptx`. The PDF prints the slides, one whole slide to a page. `exporter.relayout` redraws the slides from `data.json` with the current template first.

## Journey maps: tool, hashtag and steps

A journey map starts with the `start_journey_map` tool (`#journey`, "journey map", "map the journey"). Arguments: `engagement_id`, `persona`, `scope`, `brand`, optional `source_ids`. `studio.start_journey_task` creates a task of kind `journey_map` with a budget of 1.0 and runs `studio.run_journey_task`, which opens the node "Journey Cartographer" and calls `journey.build`. Because `config.LOCAL` is true, `journey.build` returns `journeymap.build` at once. The single-call path further down `journey.py` is the cloud build's.

### The three builder steps

`journeymap.build` assembles the corpus (findings, then chunks filtered by `evidencequality.prose_like`) and calls `compose`, which runs `journeymap.spec` on the builder engine. Each call is 4,500 tokens at medium effort with strings bounded to 520 characters.

1. **"Journey researcher: the persona and the phases"** (required). Returns the phases (name, time window, level from "very low" to "very high", one emotion word, a first-person mindset line, a reason), then the title, the standfirst and the persona (name, who, three goals, one verbatim quote, a portrait brief). Fewer than three phases fails the build.
2. **"Journey researcher: phase N of M"**, once per phase. Returns actions, pains (each with severity, frequency in words and a verbatim quote), more quotes, touchpoints, highs, opportunities and an optional moment of truth. A phase with no actions is dropped.
3. **"Journey researcher: what cuts across the journey"** (optional). Returns journey-level pains, opportunities with owners, and a takeaway.

The detail level sets the size: `JOURNEY_PHASES` is three to four (concise), four to six (standard) or six to eight (detailed); `JOURNEY_QUOTES` allows 1, 2 or 3 extra quotes per phase. `skills.active_text("local_journey", SYSTEM)` lets a promoted skill version replace the prompt.

### Checks in code

- **`composite`.** If the persona's name appears in a source, it is a real person. The name is replaced by the persona that was asked for, everywhere except inside quotes.
- **`check`**, shown as the stage "Evidence check: every quote against its source" with model "code (no model)". Each quote must have at least four words and be found by words in a source. A quote found in a different source takes that source's id. A quote found nowhere is removed; the pain keeps its words. Citation marks are stripped from short lanes, the emotion is cut to two words, the reason to one sentence of at most 170 characters, and at most two moments of truth are kept (the phases with the most high-severity pains).
- **"Editor: no figure in the writer's own voice"** runs `localartifact.no_figures`.
- One lifestyle photograph of the persona is made when the picture engine is running.

### The page, the files and the downloads

`journeymap.page` draws a CSS grid with one column per phase and one row per lane: Mindset, What they do, Touchpoints, What goes well, the Experience curve, Emotional read, Pain points, In their words, Opportunities. The curve is one line drawn by code through one point per phase. Each point is marked as a moment of truth, a friction point (a high-severity pain) or an activity. Buttons switch lanes on and off.

Files under `results/tasks/<task id>/`: `journey.json` (the data, with `quotes_kept` and `dropped_pains_quote_not_in_source`), `journey.html` (the page) and `slides.html`. `journey.json` and `journey.html` are also copied to `results/` as the latest successful map. The page is served by `/api/tasks/{tid}/view` with the same strict headers as a document.

`slidepage.journey` lays the map out as an overview slide, two slides per phase (what happens and how it feels; pain points and where to act) for up to six phases, then the persistent pains and the cross-journey opportunities. `export/pptx` and `export/pdf` are made from those slides; `export/png` from the page.

## Data tables: tool, hashtag and the cell check

A data table starts with the `start_datatable` tool (`#datatable`, `#table`, "a table of", "compare X across"). Arguments: `engagement_id`, `goal`, `brand`, optional `columns` (at most `MAX_COLUMNS = 7`), `source_ids`, `whole_engagement`. The task kind is `datatable` and the budget is `BUDGET_USD = 0.60`.

`datatable.build` makes one call:

1. `studiokit.load_material` returns the goal, the sources and the chunks with their pointers. Fewer than two passages fails with "a data table needs at least two passages of material".
2. The Table Analyst (`analysis` seat, 16,000 tokens, medium effort, prompt from `skills.active_text("table_analyst", TABLE_SYSTEM)`) returns a title, a standfirst, columns and rows. Each cell has a value, a quote copied from one passage and that passage's pointer. Columns the person named replace the model's.
3. `check_rows` keeps only supported content. A row's entity must be named in the passages, else the row is dropped. A cell is kept only when `studiokit.check_quote` finds its quote in its passage and `studiokit.numbers_supported` confirms the value carries no number the quote lacks. A row with no surviving cell is dropped. At most `MAX_ROWS = 30` rows are kept.
4. A title or standfirst that states an unsupported number is replaced or emptied.
5. If no row survives, the task fails and nothing is saved.

Files under `results/tasks/<task id>/`: `datatable.json`, `datatable.csv` (with a byte-order mark so Excel reads UTF-8, and a Sources column per row) and `datatable.html`. The page shows the table with an Entity column, the attribute columns and a Sources column. Hovering a cell shows the checked quote and its source. Empty cells had no supporting passage. A link on the page downloads the CSV from `/api/engagements/{eid}/files/results/tasks/{tid}/datatable.csv`. The export route also gives PNG, PDF and PowerPoint.

## Career documents: tool, hashtags, kinds and modes

A career document starts with the `start_career_doc` tool (`#resume`, `#cv`, `#coverletter`, `#portfolio`). `kind` is `resume`, `cover_letter` or `portfolio`. `mode` is `improve`, `tailor`, `write`, `reformat`, `humanize`, `review` or `find_jobs`. Other arguments: `source_ids`, `job_source_ids`, `job` (a pasted posting), `job_url`, `notes`, `audience`, `tone`, `github`, `length` (`one_page` or `two_pages`). The task kind is `career_doc`.

Before the plan card stores the arguments, `career.prepare` adds the files attached with the message, a GitHub user name found in the message, and any long pasted text (a pasted job posting becomes `job`; other pasted material becomes `text`). The plan card says "Stays on this machine" for every mode except `find_jobs`.

### The steps of `career.build`

Each step is a node on the task card and saves its output under `results/tasks/<task id>/career/`.

1. **Gather.** `gather` collects the person's material (named files, pasted text, public GitHub profile and repositories through GitHub's public API, or the newest upload that reads as a resume) and the job posting (a file, pasted text or a fetched URL). Material is capped at `MAX_MATERIAL = 40,000` characters, the posting at `MAX_JOB = 12,000`. With no material the task fails.
2. **Career Parser** (`parsed.json`). Copies the person's facts into a JSON Resume shaped record (`RESUME_SCHEMA`) and up to five voice sample sentences. `check_record` then keeps only what the material holds: a name or email must be in it, a bullet must be mostly in its words (70 percent), and each role gets a ref such as `W1` or `P1`.
3. **Job Analyst** (`job.json`), only when there is a posting. Lists 12 to 30 keywords, must-haves, nice-to-haves and responsibilities. `check_job` keeps only keywords the posting really uses, at most 30. With a posting, mode `improve` becomes `tailor`.
4. **Career Writer** (`draft-1.json`). Writes the summary, competencies, bullets by role ref, projects and skills (or a letter's paragraphs, or a portfolio's cases). It never writes titles, employers, dates or schools. Mode `reformat` skips the writer and uses the record as it stands.
5. **Truth repair** (`_repair`, code). The `Truth` class knows the figures, names and supported job keywords in the material. A resume bullet that adds one goes back to the person's closest own bullet or is dropped. A letter sentence that adds one is removed. `restore_dropped` puts back skills and bullets the rewrite lost.
6. **Recruiter Reviewer** (`review.json`). The same model under a second brief returns up to eight edits. `checked_edits` sets aside any edit that calls words "unsupported" when the material uses them.
7. **Career Writer again** (`draft-2.json`), applying the edits and the audit notes. Then one more polish pass (`draft-3.json`) if the checks still find problems; the version with fewer problems ships.
8. **Auditor** (`audit.json`, code). `audit` counts four things: keyword coverage (covered, missing but supported, gaps), truth, voice (stock phrases from `CLICHES`, repeated or adjacent openers, flat cadence, repeated facts, reading grade) and format (word caps of 700 for one page and 1,100 for two, bullets over 220 characters, missing dates, missing contact details). With a posting, `match_score` gives a 0 to 100 similarity before and after from the local embedding model.
9. **Renderer** (`files.json`). `_write_files` writes the downloads.

Mode `review` stops after the parser and analyst: it audits the person's own resume, runs the reviewer, and writes a review page with no rewrite.

### Files a career document writes

Under `results/tasks/<task id>/`: `career.html` (the result page: the document with the checks beside it), `career.json` (record, job, draft, audit, review, files), `document.html`, `document.txt`, `document.md`, `document.docx` (python-docx, US Letter, Arial 10.5 point), `document.pdf` (printed by the render service at 816 by 1056 pixels), and for a resume `resume.json` (JSON Resume), `resume.tex` and `resume_cv.yaml`. If the Word or PDF step fails, the other files still ship and the reason is stored as `docx_error` or `pdf_error`.

The page links these files on the finished task card (`web/app.js`). For a `career_doc` task that is done and whose mode is not `review` or `find_jobs`, it adds download buttons "Word", "PDF", "Markdown" and "Text", and for a resume also "JSON Resume", "LaTeX" and "rendercv". Each button points at `taskFile(t, file)`, which is `/api/engagements/<engagement id>/files/results/tasks/<task id>/<file>`, served by `engagement_file` in `app.py`. The downloaded name is the document's label in lower case with hyphens, plus the extension. The page does not check that a file exists, so a button for a file whose step failed returns an error.

### Editing and approving after it is done

The form editor reads `GET /api/tasks/{tid}/career-fields` and saves with `PUT`. `save_fields` puts the edited fields back, and `_rebuild` runs the audit again and remakes every file. The person's own words are the material here, so nothing is stripped. The previous version is kept as `career.before-edit.json`.

For a resume, `GET /api/tasks/{tid}/career-changes` returns advice on the person's own resume (`advise`) and a change list (`change_list`): each place the writer's version differs, with before and after lines. `POST` with the accepted ids runs `apply_changes`, which builds the person's own resume plus only the accepted changes and renders it again.

### Copy editing in chat

`edit_copy` is an inline tool with no task and no plan card. The Copy Editor rewrites pasted text (80 to 12,000 characters). Code then reverts any sentence that adds a figure or a name (`_revert_sentences`), drops any sentence that states an effect the original never states (`drop_new_effects`), and reports word counts and reading grade before and after. The reply is given to the person as written.

## The job finder

The job finder is `start_career_doc` with mode `find_jobs` ("find jobs that fit my resume"). After the parser step, `career._find_jobs` runs three nodes:

1. **Job Finder.** `jobsearch.queries` writes up to `QUERIES = 4` searches from the resume's recent job titles (internships skipped), its top four skills and a place: "remote" or a city from the notes, else the resume's location. Only those words leave the machine. `jobsearch.search` asks Brave when a key is set, else the self-hosted search service, else Wiby, and keeps only results that read as one posting (`looks_like_posting`: applicant tracking hosts, career pages, single postings; list, salary and login pages are refused).
2. **Posting Reader.** `jobsearch.read` reads up to `READ = 8` postings, 7,000 characters each. A page counts as read when it returns more than 400 characters; otherwise the search snippet is used.
3. **Fit Scorer.** `jobsearch.score` asks the local model for a fit from 1 to 5, up to three reasons from the resume's own facts and up to three gaps. `rank` drops pages the model says are not a single posting and sorts best fit first.

The result page `career.html` ("Jobs that fit ...") shows each posting with a five-square fit meter, reasons, gaps and its link. `GET /api/tasks/{tid}/career-jobs` returns the queries and the scored postings. Nothing is applied for.

## How every deliverable downloads: the exporter

`GET /api/tasks/{tid}/export/{fmt}` calls `exporter.make` for `png`, `pdf` or `pptx`. Exports are kept in `results/tasks/<task id>/exports/` under a hash of `exporter.VERSION` (currently "9"), the format and the source content, so a changed page is exported again.

| Deliverable | PNG | PDF | PowerPoint |
|---|---|---|---|
| Deck | Slide pictures (ZIP) | The preview, one slide a page | The native `deck.pptx` |
| Document, journey map | The page cut into 16:9 pages | `slides.html`, one slide a page | `slides.html` rendered to stages, then made editable by HiC's exporter |
| Data table | The page | The page | The page as editable slides through HiC's exporter |
| Career document | The document page | The task's own `document.pdf` | The page as editable slides through HiC's exporter |

For pages, the render service (`config.RENDER_URL`, `/pages`) lays the page out, and editable slides come from HiC's `/api/gold/export-pptx-multi`. `exporter.steady` then checks every text box against re-wrapping.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `DECK_STEPS` | on (`IA_NEXT_DECK_STEPS`) | `config.py` | Deck is planned, then written three slides at a time. |
| `DOC_STEPS` | on (`IA_NEXT_DOC_STEPS`) | `config.py` | Documents are planned, then written a section at a time. |
| `DOC_SECTION_SOURCES` | on | `config.py` | A section reads only the sources its plan line named. |
| `DECK_FIGURES_SLIDE` | on | `config.py` | Adds the quoted-figures slide. |
| `DECK_SOURCES_SLIDE` | on | `config.py` | Adds the Sources slides. |
| `DECK_SLIDES` | 6-8, 10-13, 16-20 | `depthlevel.py` | Slides per detail level. |
| `DECK_CASES` | 0, 1, 3 | `depthlevel.py` | CASE slides allowed. |
| `MAX_STATED_SLIDES` | 80 | `depthlevel.py` | Ceiling on a stated slide count. |
| `BATCH`, `BATCH_CHARS` | 3, 36,000 | `deckstudio.py` | Slides per call and source characters per call. |
| `MAX_RUN`, `MAX_SHARE` | 2, 0.4 | `deckstudio.py` | Layout variety rules. |
| `QUOTE_FIT`, `QUOTE_KEEP` | 0.62, 0.5 | `deckstudio.py` | Meaning scores for placing spoken quotes. |
| `LOCAL_MAX_IMAGES` | 80 | `deckstudio.py` | Pictures a deck may make. |
| `MIN_PT` | 10 | `deckstudio.py` | Smallest text size on a slide. |
| `TITLE_MAX_WORDS`, `TITLE_MIN_WORDS`, `TITLE_MAX_CHARS` | 12, 4, 90 | `deck.py` | Title checks. |
| `DECK_BUDGET_USD`, `REVISE_BUDGET_USD` | 2.50, 0.75 | `deck.py` | Ledger bounds (local calls cost 0). |
| `DOC_SECTIONS` | 3-4, 4-7, 7-10 | `depthlevel.py` | Sections per detail level. |
| `STEP_TOKENS` | 4500 | `localartifact.py` | Reply room for each document step. |
| `POLL_SECONDS`, `MAX_WAIT_SECONDS` | 5, 2400 | `artifacts.py` | Polling and time limit for a document. |
| `BUDGET_USD` (documents) | 4.00 | `artifacts.py` | Ledger bound. |
| `JOURNEY_PHASES`, `JOURNEY_QUOTES` | up to 4, 6, 8 phases; 1, 2, 3 quotes | `depthlevel.py` | Journey size per level. |
| `MAX_ROWS`, `MAX_COLUMNS`, `BUDGET_USD` | 30, 7, 0.60 | `datatable.py` | Table limits. |
| `MAX_MATERIAL`, `MAX_JOB`, `BUDGET_USD` | 40,000, 12,000, 0.5 | `career.py` | Career input limits. |
| `READ`, `QUERIES` | 8, 4 | `jobsearch.py` | Postings read and searches run. |
| `BAR` | per tool and level | `depthlevel.py` | Least sources and findings an output should rest on (deck and document: 4/6, 10/14, 30/40). |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/api/tasks/{tid}/view` | The finished page. Documents are framed in a sandbox; journey maps get the strict headers. |
| GET | `/api/tasks/{tid}/artifact` | The document itself, loaded only by the sandboxed frame, with brand fonts embedded. |
| GET | `/api/tasks/{tid}/artifact/download` | The document as an HTML file. |
| GET | `/api/tasks/{tid}/download` | A deck's editable PowerPoint. |
| GET | `/api/tasks/{tid}/export/{fmt}` | PNG (or ZIP), PDF or PowerPoint of any finished task. |
| POST | `/api/tasks/{tid}/rebrand` | Re-render a finished deck in another brand. |
| GET | `/api/tasks/{tid}/verification` | The checks behind the card. |
| GET, PUT | `/api/tasks/{tid}/career-fields` | Read and save the career form editor's fields. |
| GET, POST | `/api/tasks/{tid}/career-changes` | Advice and proposed changes; apply the accepted ones. |
| GET | `/api/tasks/{tid}/career-jobs` | The job finder's queries and scored postings. |
| GET | `/api/engagements/{eid}/files/{rel:path}` | A file in the engagement folder, such as `datatable.csv`. |
| GET, POST | `/api/plans/{pid}`, `/api/plans/{pid}/start`, `/api/plans/{pid}/dismiss` | Read, start or dismiss a plan card. |

## Known limits and failure handling

- **No evidence.** A deck or journey map on an engagement with no findings fails with `material.NO_EVIDENCE` ("this engagement has no evidence yet..."). A document or table says to run research or attach files first.
- **Too few slides or sections.** A deck batch that fails twice fails the deck; the saved partial lets a retry within 24 hours resume. A document with no planned sections fails. A journey with fewer than three phases fails.
- **Optional steps.** In the builder engine a failed optional step leaves empty lists and the rest stands. A failed required step fails the build.
- **Requested sources.** A deck that cites none of the sources the person asked for, even after one rewrite, is not shipped.
- **Title checks do not drop slides.** In the Deck Studio a title that still fails after one rewrite is kept and listed as an open check.
- **Pictures are never required.** A failed deck picture or persona photograph leaves the slide or card without one.
- **The review is not a gate.** If the Verifier does not run, the document is kept and the node records the error.
- **Editable PowerPoint for pages needs the render service.** Documents, journey maps, tables and career pages become editable slides through HiC's exporter, copied into IA Next Local's render service (`/stages-pptx`). When it cannot be reached, `exporter` raises `ExportError` and makes no file; it never falls back to pictures. Decks do not depend on this: their PowerPoint is written locally.
- **PDF and PNG need the render service.** If it is unreachable the export says "start ia-next-render".
- **Rebrand limits.** `rerender` refuses a deck whose saved slides are missing, or an old deck whose sources changed since it was made.
- **Job search.** If no posting is found the task fails and points to `/api/search-health`. A posting that refuses the reader is scored from its search snippet and marked so.
- **Brand lock.** PowerPoint rendering is serialized by `_BRAND_LOCK`; model calls happen outside the lock.

## Questions this chapter answers

**Which model writes decks?** The `artifact` seat, `qwen3.8:27b-q4_K_M`, writes the storyline, the slides and the repairs. Pictures come from the `image` seat on the local picture engine.

**How do I start a deck?** Use `#slides` or `#deck`, or ask for a deck. The `start_deck` tool is called, a plan card appears, and the deck starts when you press Start.

**How many slides does a deck have?** Concise 6 to 8, standard 10 to 13, detailed 16 to 20, cover included. A number you state ("a 30 slide deck") is used instead, up to 80.

**What is the story plan?** One short call that decides every slide's layout, kicker, title, purpose and sources before any slide is written. Code checks it for too many CASE slides, repeated layouts, a missing closing slide, figures and writer's notes.

**What is a CASE slide?** A slide about one named organization from the sources. A standard deck may have one, a detailed deck up to three, a concise deck none.

**Why did a quote disappear from my slide?** `check_quotes` keeps a quote only when its words are in the cited source. A dropped quote turns a quote slide into a bullets slide.

**Why are there no numbers in slide text?** `fix_figures` rewrites any line where the deck states a figure itself. Figures appear only inside verified quotes, including the code-built slide "Sources report these figures in their own words".

**Is the PowerPoint editable?** Yes. A deck's `deck.pptx` is written with real text boxes, shapes and tables, then re-opened and checked by `verify_pptx`.

**Can I change one slide or the brand without rebuilding?** Yes. `revise_slide` rewrites one slide with one model call and keeps the old version as `deck.v<N>.json`. `rebrand_deck` redraws the deck in another brand with no model call.

**Which brands are there?** `nxt` (NXT Humans), `nu` (Northeastern University) and `deciem` (DECIEM), loaded from `brand_tokens.json` by `deck.load_brands`.

**Which document kinds can it write?** PRD, roadmap, recommendations, strategy, executive brief, service blueprint, personas, competitive analysis, competitive gap analysis, architecture map, org chart, technology audit, written mind map, case study, report, white paper, explainer, heuristic UX review and research plan, plus the study formats.

**How is a document written?** A plan call sets the title, standfirst, takeaways and sections. Each section is then its own call that reads only the sources its plan line named.

**How are personas different from other documents?** They have their own schema and steps: first the behavioural dimensions and the list of personas, then one call per persona, then a lifestyle photograph each.

**What is the builder engine?** `builder.run`: one loop that runs a list of steps with the same material first in every message, shows each step on the card, and keeps going when an optional step fails.

**What happens to a quote that is not in the sources of a document?** `repair_quotes` swaps it for the source's exact sentence when the match is 0.85 or better. Otherwise the quotation marks are removed.

**Who reviews a document?** The verifier seat, a model from a different publisher than the author (Nemotron by default), scores it against a checklist. The score is on the card and in `verification.json`.

**How is a journey map made?** Three builder steps: the persona and phases, one call per phase, then the synthesis. Code checks every quote, replaces a real person's name with the persona asked for, and draws the experience curve.

**How does the data table avoid invented cells?** Every cell needs a quote that is found in its passage, and its value may not carry a number the quote lacks. Unsupported cells stay empty and unnamed entities are dropped.

**How does the resume writer avoid adding things I never did?** The `Truth` check compares every figure, name and job keyword with your own material. A bullet that adds one goes back to your wording.

**What files does a resume task give me?** PDF, Word, Markdown, plain text, JSON Resume, LaTeX and a rendercv YAML file, plus the result page.

**Does the job finder send my resume anywhere?** No. Only search words (job titles, top skills and a city) leave the machine. Postings are read and scored locally, and nothing is applied for.

**Where are the files stored?** Decks under `results/decks/<task id>/`. Documents, journey maps, tables and career work under `results/tasks/<task id>/`. Exports under that task's `exports/` folder.
