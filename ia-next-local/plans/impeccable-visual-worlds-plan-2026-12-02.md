# Visual worlds for every deliverable: Impeccable's method, rebuilt on local models

Date: 2 December 2026. Status: Phase 1 and part of Phases 2 and 3 are built and running, uncommitted. The proof round (Phase 0) waits for the owner to be away.

Built on 2 December: the catalog of sixteen styles (`ia_next/worlds.json`) and its module (`ia_next/worlds.py`); the "Pictures" choice on the plan card for decks, journey maps and infographics; one picture drawn again in another style from "Change a picture"; the craft floor and picture rules in every composer prompt (`craft.FLOOR`, `craft.IMAGERY`); the picture cliche ban in the deck composer; the proof-sheet script (`scripts/worlds_proof.py`). Three styles are switched on (Architect's line, Editorial poster, No picture). The other thirteen are written and held back until the owner approves them on the proof sheet.

Not built yet: choosing by subject as the default (the code is there, switched off), one style kept per engagement, thumbnails in the picker, pictures for reports, study guides, personas, gap analysis, mind maps and prototypes, the design check in the renderer, the design review action, the agent skill package, and picture metadata.

## 1. The finding

IA Next Local draws every picture in one of two fixed styles, each written as one Python string. `deckstudio.illustration_style()` is the architect's line drawing used by decks, journey maps and infographics. `showcase.art_style()` is the two-colour editorial poster behind the "Abstract" choice on the plan card. Every subject, audience and brand gets the same picture voice. That is why the phase and theme pictures in one journey deck look alike, and why the owner sees too few options.

Impeccable (github.com/pbakaus/impeccable, Apache 2.0, version 4.13.0, read at commit 4832897) solves the same problem for web pages. Four of its parts transfer to IA Next Local. Three do not.

## 2. What is installed today

| Item | Where | State |
|---|---|---|
| Source clone | `D:\tmp\impeccable\repo` | Read: the skill, 45 playbooks, the detector, the catalog schema, ten documentation pages. A digest of every playbook and detector rule, marked for what applies to static deliverables, is at `D:\tmp\impeccable\digest.md`. |
| The skill, for Claude Code sessions that build IA Next Local | `.claude/skills/impeccable/` in the worktree | Copied by hand, so no hook is installed. Untracked, not committed. |
| Telemetry | `.impeccable/config.json` in the worktree | Off. With it off the skill fetches nothing from Impeccable's catalog service and skips its update check. |
| The detector | `npx impeccable detect`, run from `D:\tmp\impeccable\cli` with `DO_NOT_TRACK=1` | Runs on this machine with no account |

The detector was run against a real IA Next Local journey map page (task_9d4b382b724d). It returned 102 findings:

| Rule | Count | What it means on that page |
|---|---|---|
| side-tab | 40 | A coloured bar down one side of a rounded box, on cards across the map |
| tiny-text | 24 | Body text below a readable size |
| border-accent-on-rounded | 14 | A thick accent border on a rounded card |
| undersized-ui-text | 13 | Labels too small |
| kicker-above-heading | 4 | A small tracked label sitting above a heading |
| line-length, straggler | 2 each | A standfirst running about 92 characters a line; orphaned last words |
| low-contrast, overused-font, nested-cards | 1 each | |

Some of these are judgment calls on a dense map (a side bar is how the map marks severity). The count is the baseline Phase 4 works from, with the owner deciding which rules bind.

One caution on the skill: its picture fallback reads `OPENAI_API_KEY`. That key exists in the root `.env` for the suite. The skill is installed for Claude Code development sessions only, and nothing in IA Next Local's product calls it, so the local-only rule for the product holds. A development session must not use its `generate-image` command.

## 3. What Impeccable is

| Part | What it does | Source |
|---|---|---|
| Visual worlds | Before any design, the agent derives candidate directions from the subject's own materials and publishing traditions, deals one by a seeded roll with two challengers, and lets the person re-roll plainer, safer or bolder. A world is a working system: palette and material, type and composition, one signature move. | `new-work-world.md`, `concept-seed` |
| Four modes | Persuade, Operate, Read, Experience. The mode decides how far the world may reach into the page. On a Read surface the world owns the frame (masthead, rail, openers, the way tables and figures are set) and the reading column stays calm. On a Persuade surface the world may carry the page through one dominant move. | `mode-read.md`, `mode-persuade.md`, `mode-operate.md` |
| Picture discipline | A picture prompt is 150 to 300 words and carries only what the image model cannot know. The look is two to four sentences of concrete visual law. The subject must be in the render. Commitment is one dominant move with the rest holding still. Three options go to one approval point. Every raster carries its prompt inside the file. | `visualize.md` |
| Craft floor | Numbers to verify (text contrast 4.5:1, large text 3:1, a 65 to 75 character measure, capped display type, a tracking floor) and forms to refuse (identical card grids, the hero number, a label above every heading, gradient text, glass panels, side-stripe borders, hard offset shadows, monospace as costume, glyph icons, stripe and grid backgrounds). | `craft-floor.md` |
| Slop catalog and detector | 68 named patterns in nine groups (design system, visual details, typography, colour, layout, motion, copy, imagery, general quality), most of them checked by code against source files or a rendered page. | `crates/detect`, `detect --list-rules` |
| Records | PRODUCT.md holds audience, job and constraints. DESIGN.md holds the chosen world so later work stays consistent. | `init.md`, `document.md` |

Three parts stay out of the product:

1. The ready-made world catalog. Impeccable's own service delivers it behind sign-in, with some worlds on a paid plan. Only its schema and test fixtures are in the open repository. IA Next Local gets its own catalog, written here, in the same open shape.
2. The picture fallback. It calls a paid OpenAI image model. IA Next Local draws on its own picture engine (ComfyUI on this machine) and nothing else.
3. Live Mode, the browser extension and the coding-tool hooks. They serve a developer editing a web page in a coding tool, which IA Next Local is not.

On method: REA's page-capture tools were not needed, because the full source is open and reading it is stronger evidence than observing the site. The gallery screenshots are captured at the benchmark step in Phase 0.

## 4. Creative direction

One sentence: every deliverable gets a picture voice that comes from its subject's own world, chosen from a set of proven drawing and print traditions, in the brand's colours, with no photograph and no stock scene.

Rules that hold for every world:

- Illustration only. No photograph, no photorealism, no 3D render, no glow. The owner's rule of 2 December stands.
- A world is a real tradition a person can name: a patent drawing, a linocut, a transit map. "Modern flat illustration" is the cliche this plan removes.
- Colour comes from brand tokens (`deck.use_brand`), never a literal value in a prompt string.
- No lettering inside a picture. Screens, pages and signs are blank.
- People are small, whole and few, or absent. The hand and anatomy guards written on 1 December carry into every world.
- One dominant move per picture. The rest of the frame holds still.

## 5. The catalog: candidate worlds

Sixteen candidates in five families. A candidate enters the product only after the proof round in Phase 0, where the owner sees it drawn by the local engine and approves it. The two styles in the product today are in the list and keep their exact output.

| Family | World | The tradition | Best for |
|---|---|---|---|
| Line | Architect's line (today's default) | Even-weight technical line, plain ground, two or three accent touches | Any deliverable; the safe register |
| Line | Patent drawing | Fine black hatching, exploded parts, a single object shown whole | Product, mechanism, process |
| Line | Single continuous line | One unbroken stroke that draws the whole scene | Covers, persona pages, quiet chapters |
| Line | Field notebook | Ink line with one flat wash, an observed object or place | Research findings, ethnography, journeys |
| Print | Two-colour editorial poster (today's "Abstract") | Risograph grain, cut shapes, surreal scale | Argument slides, opinion, strategy |
| Print | Linocut | Bold carved shapes, one brand colour and black | Chapter openers, statements |
| Print | Screenprint poster | Flat mid-century shapes, strong silhouette, three inks | Covers, infographic title panels |
| Print | Cut paper | Layered paper shapes with a soft edge shadow | Themes, personas, learning material |
| Technical | Isometric cutaway | Axonometric line and flat fill, a building or system opened up | Architecture, operations, service flows |
| Technical | Blueprint | Pale line on the brand's dark ground | Dark title and chapter slides, technical decks |
| Technical | Pictogram set | Isotype-style repeated flat figures and objects | Infographics, comparisons, gap analysis |
| Technical | Cartographic | Plan view, contour and route lines, landmarks as symbols | Journey maps, roadmaps, chronologies |
| Editorial | Ink wash | Brush and diluted ink, one accent | Personas, reflective or human subjects |
| Editorial | Gouache plate | Flat opaque paint in the manner of a mid-century textbook | Study guides, explainers |
| Editorial | Engraved plate | Stipple and hatching, an encyclopedia figure | Reports, evidence chapters, case studies |
| None | Typographic | No generated picture: the brand's type, rules and a token pattern carry the frame | Fast runs, the picture engine off, career documents |

Each world is one record in a new `ia_next/worlds.json`, in the shape of Impeccable's open catalog schema:

- `id`, `family`, `label`, `lineage` (the tradition, in one line)
- `law`: two to four sentences of visual law, with brand colours as token names (`{TEAL}`, `{ACCENT}`, `{RAIL}`, `{MIST}`)
- `avoid`: the engine's negative list for this world
- `people`: `none`, `small` or `figure`, which selects the anatomy guard
- `registers`: the wording changes for plainer and bolder
- `modes` and `deliverables` it suits, and `tags` for matching to a subject
- `ground`: light or dark, so a dark world lands only on dark slides and text contrast holds
- `engine`: sampler settings where a world needs them
- `sample`: the proof plates per brand, used as thumbnails in the picker

## 6. How a world is chosen

Three routes, in this order of authority:

1. The person picks one on the plan card. That choice is final for the task.
2. The engagement already has a world. Every later deliverable in that engagement uses it, so a deck, its journey map and its infographic share one picture voice. This is Impeccable's DESIGN.md idea, kept as `design.json` in the engagement folder: world, register, who chose it, seed.
3. Neither: IA Next deals one. A single call to the local writing model lists the subject's own materials, instruments and documents from the goal, audience and data pack. Those tags are matched to the approved worlds that suit the deliverable's mode. A seed made from the task id picks one and names two challengers. The plan card shows the dealt world by name with "Change" beside it.

The deal is code after the one model call, so the same task always gets the same world and a re-run does not drift.

Modes, mapped to IA Next Local's deliverables:

| Mode | Deliverables | How far the world reaches |
|---|---|---|
| Persuade | Decks, walkthrough decks, infographics, portfolio | Cover, chapter and statement slides carry the world. One dominant picture per slide. |
| Read | Reports, documents, study guides, FAQs, chronologies, personas, gap and competitive analysis, journey map page, social listening reports | The world owns the cover, section openers, the rail and the figure style. Body text stays in the brand's reading face at a real measure. |
| Operate | Prototypes | The world lends palette and one signature move only. Controls and navigation stay standard. Empty states may carry a plate. |
| Experience | Narrated video, audio overview covers, standalone illustrations | The picture leads from the first frame. |

## 7. Coverage: every deliverable

| Deliverable | Today | With this plan |
|---|---|---|
| Deck (`deckstudio`) | Architect's line, or Abstract poster | Any approved world; dark worlds on dark slides only |
| Walkthrough deck | Product screens | Unchanged for screen slides; the world applies to cover and chapter slides |
| Journey map page and deck (`journeyart`) | Architect's line for persona, evidence, phases, themes, close | Any approved world; Cartographic offered first |
| Infographic and diagram (`illustrated`, `diagram`) | Architect's line cover and tiles | Any approved world; Pictogram set and Screenprint offered first |
| Mind map | No picture | Optional hub plate beside the map. The map stays editable shapes in PowerPoint; the plate is a separate picture, never a flattened map. |
| Personas | Line portrait | Worlds with `people: figure` only, anatomy guard on |
| Gap and competitive analysis | No picture | Cover plate and one plate per section opener |
| Reports and documents (`docpage`) | No picture | Cover plate and section openers under the Read rules |
| Study guide, flashcards, quiz, FAQ, chronology | No picture | Cover plate; chronology markers from the world |
| Prototype | Kit styling | Palette and signature move from the world; the design check runs on the output |
| Narrated video and audio overview | Title card | Title card and scene plates from the world |
| Resume and cover letter | None | Typographic world only; the design check still runs |
| Standalone illustration | One style | Direct world picker |

Mechanism figures on overview pages keep their own grammar (`mechanism-figure-grammar.md`). They are diagrams, not pictures.

## 8. What the person sees

The plan card gains one choice, "Pictures", beside Brand and Style. Its value reads "Chosen for this subject: Cartographic" by default. Opening it shows the approved worlds as thumbnails in the current brand, drawn from the proof plates, with the two challengers first. Two more controls sit behind "More": Plainer or Bolder, and None.

"Style" on the deck card keeps its meaning (Classic or Abstract layout). Abstract stops forcing the poster picture and takes whichever world is chosen.

"Change a picture" (decks, journey maps, infographics) gains a world choice per picture and "Redraw all in another style". The undo that exists today covers both.

"How this was made" names the world, the register, the seed and the picture model for each picture.

All of it follows the existing flyout system and brand tokens, with a screenshot pass before handoff.

## 9. Picture prompt discipline

Adopted from `visualize.md`, applied in one place (`worlds.request(subject, world, brand, register)`), which every drawing module calls in place of its own style string:

- The request opens with the subject in plain words, then the world's law, then the guards. Target 150 to 300 words in all.
- The composer that writes `image_prompt` is told to name a concrete scene from the slide's own evidence (a named place, tool or document), never a generic office, handshake, lightbulb, puzzle piece, rocket or brain. That list is the picture cliche ban.
- Sibling pictures in one deliverable must differ in subject and vantage. Code compares the prompts of a set and sends near-duplicates back for a second wording. This fixes the look-alike phase and theme pictures reported on 2 December.
- Provenance: each picture file carries its prompt, world, register, seed, model and date in its metadata, and in `prompts.json` beside it. A picture replaced later is produced the same way.
- The vision check stays off by default, as decided on 1 December. It runs only when the person asks for a design review.

## 10. Craft floor and the design check

**In prompts.** `craft.py` gains the floor as two additions: the numbers to verify and the forms to refuse go into `GRAPHIC_DESIGN`, and a new `IMAGERY` block carries section 4's rules. Every seat that already receives `STANDARD` or `EDITORIAL` gets them with no new wiring.

**In code.** Impeccable's own detector does the checking. It already runs on this machine against IA Next Local pages (section 2), so its rules are not rewritten. A thin `ia_next/designcheck.py` calls it and sorts the findings:

- The detector's engine is added to the renderer container at image build, with `DO_NOT_TRACK=1`. The renderer has no outbound network, which Phase 4 confirms by test.
- IA Next Local keeps its own rule list (`designcheck.json`): which detector rules bind, which are advisory, and which are waived for a given deliverable. A journey map may keep its severity bars; a report may not.
- Impeccable's five copy rules (repeated text, dash overuse, generic marketing claims, forced contrast, calling things "theater") are added to `prose.py`, which already owns wording.
- Motion rules apply to prototypes only.

Rollout in two steps. First the check only reports, run once across the artifacts already stored, so false alarms are found before anything is enforced. Then the page builders are corrected at the source (`journeymap`, `slidepage`, `docpage`, `illustrated`, `pagestyle`): text sizes, measure, contrast, accent borders. Findings on a single output that code cannot fix are listed under "How this was made".

**Design review on request.** A "Design review" action on any artifact runs the design check and one look by the local vision model at a screenshot, against Impeccable's critique rubric, and returns the findings in order of harm. It uses the graphics card, so it runs only when asked.

## 11. Skills and instructions

- New agent skill `ia_next/agent_skills/visual-direction/`: the method in sections 4, 6 and 9, loaded by every deliverable that draws.
- `deckstudio`, `journeyart`, `illustrated`, `diagram`, `showcase`, `docpage`, `localstudy`, `prototype` and `narrated` take the world from the task and call `worlds.request`.
- `plan.py` reads the "Pictures" choice from each tool's own argument list, as it does for every other choice, so the card cannot offer what a tool would ignore.
- The IA documentation set gains a section on picture styles, and engineering chapter 11 gains the module description. `selfdocs` picks both up.
- A NOTICE file credits Impeccable under Apache 2.0.

## 12. Phases

| Phase | Work | Check | Done when |
|---|---|---|---|
| 0. Proof round | No product code. Draw each candidate world on three fixed subjects in the three brands on the local engine, while the owner is away. Capture Impeccable's gallery pairs as the benchmark. Build one contact sheet. | The owner reads the sheet | The owner names the worlds that enter the catalog |
| 1. Catalog and plumbing | `worlds.json`, `worlds.py`, every drawing module routed through it. Today's two styles become two worlds. | Golden tests: both existing styles produce the same request text as before | Full test run passes; a deck and a journey map redraw unchanged |
| 2. Choice in the UI | "Pictures" on the plan card, thumbnails, per-picture world and "Redraw all" in "Change a picture", `design.json` per engagement | Page tests with `/messages` and `/items` intercepted; screenshot pass | A deck, a journey map and an infographic each made in three worlds, read end to end |
| 3. Dealing and discipline | The subject deal, mode rules, the picture cliche ban, the sibling-difference check, the craft blocks, the skill | Tests on the deal's determinism and on duplicate prompts | The same request twice gives the same world; one journey deck shows visibly different phase pictures |
| 4. Design check | The detector in the renderer, `designcheck.py`, the report-only run over stored artifacts, then source corrections | The finding counts per deliverable kind, reviewed with the owner before any rule binds | Every HTML deliverable passes its bound rules or lists its findings |
| 5. Review, provenance, documents | Design review action, picture metadata, documentation, NOTICE | Tests; the guide answers "what picture styles are there" | Owner sign-off |

Phase 0 is roughly an hour of picture-engine time, estimated from the 1 December deck run, and uses no paid service. Each later phase ends with the test rig, a rebuild only when `/api/busy` is clear and the picture queue is empty, and the owner's approval before any commit.

## 13. Decisions for the owner

Decided by the owner on 2 December 2026:

- Default: the architect's line stays the default until the proof sheet is approved, then IA Next chooses by subject.
- Proof round: all sixteen candidates, run the next time the owner is away, stopping when the owner sends a message.
- Design check: text size, line length, contrast and broken images bind for every deliverable; the other rules are decided per deliverable after the report-only run.
- The Claude Code skill stays installed with its hook off.

Still open: which of the sixteen candidates enter (decided on the contact sheet) and the phase order.

The options as they were put:

1. **Default.** Keep Architect's line as the default for every deliverable, or let IA Next choose by subject from the approved set. Recommendation: keep the line default until the proof round is approved, then switch to chosen-by-subject. Architect's line wins as the permanent default if the owner wants every client's work to look alike.
2. **The set.** Which of the sixteen candidates enter, decided on the Phase 0 contact sheet.
3. **Which detector rules bind.** Recommendation: text size, measure, contrast and broken images bind everywhere; side bars and accent borders are decided per deliverable after the report-only run.
4. **Order.** Recommendation: Phases 0 to 2 first, since they deliver the wider range asked for. Phases 3 to 5 follow.
5. **The Claude Code skill.** It is installed without its hook. Installing the hook would scan every UI file a development session edits, and it runs outside model approval. Recommendation: leave the hook off.

## 14. Risks

- The local picture model may not hold some traditions (engraving and linocut are the likeliest to fail). The proof round removes those before any product code depends on them.
- More worlds means more ways for a picture to carry lettering or a wrong hand. Every world inherits the existing guards, and "Change a picture" remains the repair.
- A dark world on a light slide would break text contrast. The `ground` field and the detector's contrast rule both guard it.
- The detector was written for web pages. Slide stages and the journey map are dense by design, so some findings there are false alarms. The report-only step measures that before any rule binds.
- The detector's engine is a downloaded binary. Its checksum file ships with the skill (`engine-checksums.txt`) and is verified at image build.
