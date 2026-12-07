# Maintenance scripts, the test suite and build records: how the system is built, measured and kept honest

## In plain words

Besides the app itself, the repository holds helper scripts, a large set of tests and the records of how the system was built and measured. The scripts start the system, measure models and keep data files fresh. The tests run without any model and check that each rule of the system still holds. This chapter lists every script and every test file by name, in the words each file uses to describe itself. It is written by a script from the files, so it follows the repository.

## Where this lives

| Folder | What it holds |
|---|---|
| `scripts/` | Helper scripts run on the host or in the container |
| `tests/` | The offline test suite |
| `plans/` | Dated plans, build logs and the test rig |
| `bakeoffs/`, `regression/` | Records of model comparisons and regression cases |
| `workflows/` | Pinned copies of the picture and video graphs |
| `LOCAL.md`, `PLAN-COMPLETION-2026-11-19.md`, `INFORMATION_ARCHITECTURE.md`, `README.md` | The build log, the audit and completion plan, the page design rules, and the technical guide |

## Every script in `scripts/` and what it is for

Each script in the `scripts/` folder is listed here with its own description. Scripts ending in `.ps1` run in Windows PowerShell on the host. Scripts ending in `.sh` run in a POSIX shell. Scripts ending in `.py` run with Python, most of them inside the app container.

- `bakeoff_analysis.py`: Bake-off for the `analysis` seat (plan 6.10 step 4), run inside the ia-next container. Same input for every model: the eight sources a finished research task collected. Same task: the Analyst's findings extraction. Measured: findings returned, how many survive the verbatim-quote check (the rule that makes a finding usable at all), seconds, and metered cost. One run per model is a first reading, not a verdict; the ...
- `bakeoff_analyst.py`: Analyst seat comparison (measurement only; the seat is the owner's decision). Run inside the app container when idle: docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python - < scripts/bakeoff_analyst.py
- `bakeoff_analyst_blind.py`: Analyst seat comparison, full and blind (measurement only; the seat is the owner's decision). Run inside the app container when idle, with the idle re-checks paused (POST /api/skills/recheck/pause?minutes=90): docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python -u - < scripts/bakeoff_analyst_blind.py
- `bakeoff_orchestration.py`: Which model should hold the orchestration seat (uplift plan 2026-11-23, WS-2 step 4)? Option A keeps Nemotron for the conversation and Qwen for the studio: two large models on one 24 GB card, so every hand-off from the agent to a studio task reloads a model and drops its prompt cache. Option B uses Qwen for both: one resident model. Since WS-4 the rules route most requests before any model sees them, so the seat's ...
- `bakeoff_routing.py`: Routing before and after the owner's rules and the 100 few-shot examples (27 Nov 2026). Run inside the app container when the app is idle: docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python scripts/bakeoff_routing.py [sets]
- `bakeoff_scope.py`: Bake-off for the audience check ("checking who each finding is about", evidencequality.scope), 28 Nov 2026. The owner chose to move it to a small model that fits on the card beside Qwen, only if it labels the groups as well as Qwen and the owner approves. Run inside the app container when the app is idle: docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python /tmp/rscripts/bakeoff_scope.py task_a task_b ...
- `bakeoff_seats.py`: Seat bake-offs for the held seats (plan 6.10 step 4), run inside the ia-next container. docker exec -e PYTHONPATH=/app ia-next python /tmp/bakeoff_seats.py <research_task_id>
- `bakeoff_tools.py`: Routing comparison for deferred tool loading (harness WS-H6). Run inside the app container when the app is idle: docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python scripts/bakeoff_tools.py
- `benchmark_prototypes.py`: Benchmark an IA Next prototype against reference prototypes (plan Part 8, P5; the standing REA rule). Every candidate, IA Next's and each reference, is screenshotted by the isolated renderer (ia-next-render) and scored by the same reviewer from another vendor with the same rubric (prototype.critique: concept, hierarchy, brand, data_story, interaction, content, accessibility, 1 to 5). The brief's screens are the ...
- `build_hallmark_skins.py`: Write ia_next/hallmark/skins/<slug>.json (each Hallmark theme's treatment of every composition role) and ia_next/hallmark/composition.json (every element of every deliverable, with its role and the surface it sits on) from the 3 Dec analysis of the full Hallmark repo (default D:/tmp/hallmark/analysis: one <slug>.json per theme, written to its SCHEMA.md from site/themes/<slug>/style.css, index.html, tokens.css and ...
- `build_messaging_chapter.py`: Writes docs/system-engineering/14-brand-messaging-and-the-walkthrough-deck.md from docs/system/screens/story.json: the brand idea, the six values, the approved headline and copy for every feature, and how the walkthrough deck is laid out. Run from the ia-next-local folder: python scripts/build_messaging_chapter.py . Run it again after editing story.json, so the guide and the deck say the same thing.
- `build_pack_subreddits.py`: Step 3 of the pack subreddit lists: ia_next/pack_subreddits.json (read by packsocial.py on every deep run) and the markdown record plans/qa-2026-11-25/PACK-SUBREDDITS.md, from HiC's suggestions, the pack's own Reddit feeds and Reddit's checks. python scripts/build_pack_subreddits.py SUGGESTIONS.json CURATED.json VERIFIED.json
- `build_scripts_chapter.py`: Writes docs/system-engineering/13-scripts-tests-and-build-records.md from the files themselves: every script with its own header, every test file with what it says it guards and the names of its tests, and the build records. Run from the ia-next-local folder: python scripts/build_scripts_chapter.py . The post-commit hook runs it too, so the chapter follows the repository.
- `builder_golden.py`: Record exactly what the stepped builders send to the model (uplift plan 2026-11-23, WS-6). Before the builders moved onto builder.py, this ran against the old code and wrote tests/fixtures/builder_golden.json: for each stepped kind (personas, architecture, competitive, journey map) the visible steps in order, every message, system prompt and schema the model received, and the finished document, with a deterministic ...
- `calibrate_tokens.py`: Characters per token for each model that builds or answers (uplift plan 2026-11-23, WS-5 step 1). Ollama 0.40.16 has no tokenizer endpoint (/api/tokenize answers 404, checked 23 Nov), so evidence budgets use a measured characters-per-token figure. Each model reads three real kinds of text (source prose from the engagements, a builder's JSON schema, and a page of quoted markdown) with a one-token reply; the ...
- `css_collisions.py`: Find class names a generated page defines twice (uplift plan 2026-11-23, WS-6; memory note 22 Nov). Each artifact page carries one stylesheet built from several modules. Four times a generic class name (.truth, .dim, .bar, .lead) was given two meanings in one sheet and silently restyled the other part of the page. This renders every page type from a stand-in document, reads its <style>, and reports each class that ...
- `gpu_probe.ps1`: IA Next Local: the host GPU probe (29 Nov 2026, plans/schedule-2026-11-29/SCHEDULE-PLAN.md). The IA Next container cannot see the GPU (no nvidia-smi, and Windows programs sit outside the Docker VM), so this script reads it on the host and writes one small JSON file that the container reads (mounted read-only at host-probe). Scheduled heavy work waits while the GPU is busy, too hot, or the laptop is on battery. What ...
- `grade.py`: Grade a finished IA Next Local artifact against the Gemini Notebook bar in PLAN-COMPLETION-2026-11-19.md section 2. python -I scripts/grade.py <task id> [<task id> ...] (the app must be running on 127.0.0.1:9460)
- `install_guide_hook.sh`: Installs the post-commit hook that keeps the system guide's "Recent changes" chapter current. Run once from the repository: sh ia-next-local/scripts/install_guide_hook.sh . Leaves an existing post-commit hook in place and adds one line.
- `judge_fault_injection.py`: Does the judge catch bad work? (harness WS-H15, 27 Nov.) The judge agreed with the code on 88.5% of 26 drafts, but the code found a problem in only one of them, so that number mostly shows the judge passing clean work. This script plants known defects in real finished reports and asks the judge again: support one quoted sentence replaced by a sentence no source contains (the code flags quote-not-in-source) language ...
- `keep_awake_for_schedules.ps1`: IA Next Local: keep the computer awake only while scheduled work needs it (29 Nov 2026). A laptop that sleeps at night runs nothing at night. Every minute this script asks IA Next whether a scheduled run is running or due within twenty minutes (GET /api/schedules/awake). While it is, the script holds the computer awake (SetThreadExecutionState with ES_SYSTEM_REQUIRED, the same request a media player makes; the ...
- `kit_shot.py`: Screenshot one Hallmark theme's kit on all eleven sample deliverables (2 Dec 2026). python scripts/kit_shot.py blueprint [nxt|nu|deciem] [out.png]
- `make_brand_fonts.py`: Make IA Next's embedded brand typefaces: small Latin WOFF2 subsets of each brand's faces. Prototypes run in a sandbox that blocks web fonts, and most machines do not have Lato, Saira Condensed, Archivo, Poppins or Josefin Sans installed, so a page asked to use them falls back to a system font. The server embeds these subsets as data URIs when it serves a prototype or writes a preview, so the brand faces show ...
- `make_theme_fonts.py`: Fetch the Latin WOFF2 subset of every typeface the 50 Hallmark themes set type in (materials.faces), at the weights and styles each theme's own site loads (site/themes/<slug>/index.html in the Hallmark repo), into ia_next/fonts/themes/ and list them in ia_next/fonts/themes.json. deck.font_faces_css embeds them like the brand faces, so a themed page shows its theme's type on any machine, in the prototype sandbox and ...
- `materials_gallery.py`: Build the gallery of page materials: every deliverable in every Hallmark theme, in every brand (2 Dec 2026). python scripts/materials_gallery.py plans/hallmark-gallery-2026-12-02 [folder of proof pictures]
- `pack_market_queries.py`: The market-research questions each HiC data pack is most likely to be asked about AI (owner, 26 Nov 2026). Written as a market researcher would scope a standing research program for each industry: who is adopting AI, for what jobs, with what results, what blocks them, what their customers and staff feel, which vendors win, and what regulators require. Each pack's questions are the research goal given to HiC's ...
- `picture_engine_on_demand.ps1`: IA Next Local: start the picture engine when a deliverable needs pictures (2 Dec 2026). Owner: "make sure this always runs, if not running, when a user requests a deliverable that requires images. This should be automated --> scripts/start_image_engine.ps1". IA Next Local runs in Docker and cannot start a program on this computer. It says when pictures are wanted (a plan card for a deck, journey map, personas, an ...
- `pull_models.ps1`: IA Next Local: the open-weight models each seat uses, pulled into Ollama's store (OLLAMA_MODELS, on D:). Safe to run again: a model already present is verified, not downloaded twice. Seat Model Size Publisher Licence orchestration, verifier Nemotron 3.5 Lightning 30B-A3B Q4_0 18.9 GB NVIDIA OpenMDW 1.1 artifact, analysis, vision Qwen3.8-27B Q4_K_M (and UD-IQ4_XS) 17 GB Alibaba Apache 2.0 prototype Ornith 1.5 35B-A3B ...
- `register_schedule_helpers.ps1`: IA Next Local: start the GPU probe, the keep-awake helper and the picture engine starter at logon (29 Nov 2026; the picture engine starter added 2 Dec: it starts scripts\start_image_engine.ps1 when a deliverable needs pictures). scripts\register_schedule_helpers.ps1 register all three for the current user, at logon, hidden scripts\register_schedule_helpers.ps1 -WakeAt 00:55 also wake the computer from sleep at 00:55 ...
- `setup_native_render.sh`: Install IA Next Local's Docker-free render and reader services in the Ubuntu WSL distribution, as root: wsl -d Ubuntu -u root -- bash /mnt/d/<this checkout>/scripts/setup_native_render.sh Safe to run again: it replaces the installed code with this checkout's and restarts both services. render 127.0.0.1:9501 model-written pages, prototype screenshots, the diagram engine and the editable PowerPoint exporter ...
- `setup_native_search.sh`: Run from Windows with wsl -d Ubuntu -u root -- bash <absolute Linux path to this script>.
- `skill_trials.py`: Agent-facing skill trials (harness WS-H9): each skill's tests.json prompts, run through the orchestration model with the skill catalog in its instructions (use_skill available) and without it, so a skill is kept only when it helps. Run inside the app container when the app is idle: docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python -u - < scripts/skill_trials.py
- `start_all.ps1`: Start everything IA Next Local needs, in order, and say what is up. Safe to run again: each part is started only when it is not already answering. Nothing here touches a key, another project's files, or IA Next on port 9400. 1. Ollama (the language models). After a reboot it does not start by itself. 2. The picture and video engine on port 8189, in its own window, under its memory watchdog ...
- `start_image_engine.ps1`: IA Next Local's own image and video engine: a dedicated ComfyUI on D:, separate from every other project. Folder D:\IA-Next-Runtimes\ComfyUI_windows_portable (official portable build v0.46.0, sha256 6a5255c7...5fac6) Python its own python_embeded; PyTorch pinned to 2.11.0+cu128 (torch, torchvision 0.26.0, torchaudio 2.11.0), because NVIDIA driver 576.57 (replaced by 621.24 on 2026-11-19) did not support the CUDA ...
- `start_native.ps1`: Run IA Next Local without Docker: the app on Windows, its render, reader and search services in the Ubuntu WSL distribution (scripts/setup_native_render.sh and scripts/setup_native_search.sh, run once as root). This is the main way to run IA Next Local (owner, 5 Dec 2026); its own Docker stack (ia-next-local.compose.yml) is the second way and uses the same port, so only one of the two runs at a time. Nothing here ...
- `suggest_pack_subreddits.py`: HiC's "Suggest from goal", run once per data pack, to name the subreddits every deep research run with that pack crawls. Owner, 26 Nov 2026: "use HiC's 'SUGGEST FROM GOAL' feature to identify the top 25-50 sub reddits for each data pack ... draft a markdown file that hypothesizes 25-50 of the most likely market research queries related to AI and that specific industry, and identify the 25-50 sub-reddits that will be ...
- `themes_proof.py`: Draw each Hallmark theme's own pictures for the theme gallery (materials.picture, 2 Dec 2026). Owner, 2 Dec: "why do the AI generated illustrations stay the same when selecting each theme instead of being generated in the style that hallmark dictates for illustrations for each theme". Hallmark directs a photograph for every theme (subject, light, framing, print treatment); materials.picture carries that direction ...
- `update_recent_changes.sh`: (30 Nov 2026) Writes the system guide's "Recent changes" chapter from the commit log, so the running app learns what changed with every commit. (2 Dec) The Intelligence Augmentation documentation set replaced the engineering chapters as the system guide; this changelog now belongs to the engineering record in docs/system-engineering. Installed as a git post-commit hook by scripts/install_guide_hook.sh. Never fails a ...
- `verify_pack_subreddits.py`: Step 2 of the pack subreddit lists: every name HiC's recommender suggested, and every subreddit the pack already curates as a feed, is checked with Reddit's own API before IA Next crawls it (owner, 26 Nov 2026). Runs inside the ia-next-local container (Reddit's app-only access, no model, no cost): docker exec -i ia-next-local python - < scripts/verify_pack_subreddits.py with IN/OUT paths in the environment, or with ...
- `worlds_proof.py`: Draw the proof sheet for the picture styles (worlds.py, plan of 2 Dec 2026). Every world in ia_next/worlds.json is drawn on the specimen pictures (themepreview.SUBJECTS, each matching its slide) by the local picture engine, in each brand asked for, and the pictures are laid on one page for the owner to read. A world is switched on (its "approved" set true) only after the owner has seen it here. Nothing in the ...

## How the tests are run

The tests run offline, with no model call and no network. The rig is `plans/field-test-2026-11-23/rig/test.ps1`. Native first (6 Dec): it runs `pytest` on the paths given with the native app's own venv (`D:/IA-Next-Runtimes/ia-next-native/venv`, or the folder in `IA_NEXT_NATIVE_RUNTIME`), from the `ia-next-local` folder, and exits with pytest's code. With `-Docker` as its first argument it starts a throwaway container from the image `ia-next-local:0.1` instead, mounting `tests/`, `ia_next/`, `web/`, `docs/`, `scripts/`, `regression/`, `render/`, `workflows/` and the compose file read-only. Each test gets its own temporary data folder, so a test that writes data cleans up after itself.

## Every test file in `tests/` and what it guards

Each test file is listed with what it says it guards and the names of its tests.

### Test file `test_agent_skills.py`

The test file `test_agent_skills.py` holds 10 tests. Agent-facing skills as packages (harness WS-H9, 26 Nov): the linter, the converted deep-research skill, progressive disclosure through use_skill, trajectory checks from tests.json, and the metrics endpoint.

Its tests check: a complete package passes the linter; the linter names each missing part; the deep research skill is converted and passes; the agent lists skills and use skill loads the body; trajectory checks follow the cases; specialist skills are marked chosen by code and metrics report both; references load on demand and must exist; a tier is named and core is earned by a trial; stricter case forms exact forbidden and counts; the research skill has cases for its hard steps.

### Test file `test_analyst_points.py`

The test file `test_analyst_points.py` holds 7 tests. Speed (owner's choice 27 Nov 2026, "overlap and cut typing"): the Analyst names where a quote starts (its first words) and how many whole sentences it runs, and code copies the quote from the passage. On this card the model writes about 22 tokens a second and the quotes were about half of what it ...

Its tests check: the quote runs from its first words for the sentences named; words from inside a sentence give the whole sentence; a start no passage holds gives nothing; the schema asks for a start not a quote; the analyst copies each quote from the passage; new sources are filed in the library with passage pointers; reddit posts read in a run are filed in the library not sent to hic.

### Test file `test_attention.py`

The test file `test_attention.py` holds 5 tests. Plan Part 9 C4 to C6 and B4: hidden test engagements, files rehomed to a new engagement, "that deck" resolved from the conversation's own work, and one conversation's spend limit.

Its tests check: engagements made by checks are hidden never deleted; files dropped in the wrong engagement get their own; that deck means the work this conversation started; one conversation waits for approval past its limit; research budget defaults to the standard amount.

### Test file `test_autonomy_modes.py`

The test file `test_autonomy_modes.py` holds 2 tests. Autonomy modes (harness WS-H17; Harness Engineering R9): ask waits on the card, auto-research starts research and listening at once, auto starts every artifact at once. The approval floor (send, delete, spend, learn) is untouched.

Its tests check: each mode gates as it says; the mode is read and set through the api.

### Test file `test_beliefs.py`

The test file `test_beliefs.py` holds 20 tests. Beliefs with scope and status, and memory that grows from what the person says and chooses (owner, 29 Nov: "is your plan implementing more personalization AS I INSTRUCTED AND GAVE YOU RESEARCH TO DO?"; plans/memory-2026-11-29/ MEMORY-PLAN.md, approaches 2, 4 and 5). Each test runs as its own ...

Its tests check: a note to remember is recognized and everything else goes to the model; a note for everything is a told belief and a line in the memory file; a note for one engagement stays out of the files every conversation reads; moving a belief keeps its history and the files follow; forgetting removes the words everywhere and nothing proposes them again; forget by phrase retracts the beliefs that hold it; a changed plan card choice is noticed but not used until the person says yes; one noticed thing is offered once per conversation; a strong reviewer candidate becomes a proposed belief and a weak one does not; not here and low usefulness keep a belief out of a turn; a long list is ranked by meaning and the profile always comes; profile answers are kept in the persons words and a change supersedes; the files entries the person said become beliefs once and system notes do not; remember that is kept by code with no model call; scoped beliefs ride with this turn only and the conversation keeps the message as written; the prompts memory follows a change made during the conversation; coming back after a gap names what finished while away; the page draws memory cards and the profile; a real turn offers one noticed thing at its end; the scope choice stays short.

### Test file `test_brands.py`

The test file `test_brands.py` holds 12 tests. Brands as data (3 Dec, owner: "add the NXT, Northeastern, and Deciem branded themes as LOOKS ... and to have a loader for new branding to load into the system later"). A brand is read from a file with no model, completed from the few fields a person confirms, kept as a draft, made live, and then ...

Its tests check: the shipped brands are unchanged; complete derives a full brand that reads; complete refuses without a name or an accent; a dark page colour becomes the dark surfaces; an svg logo keeps only its paths; a powerpoint template gives the colours its slides use; a picture gives its dominant colour; an unknown file is refused plainly; a saved brand is a draft until made live then offered everywhere; an edit keeps the logo and the status; the shipped brands cannot be changed here; a reserved or taken name gets its own id.

### Test file `test_builder.py`

The test file `test_builder.py` holds 2 tests. The one builder engine (uplift plan 2026-11-23, WS-6): each stepped kind, moved onto builder.py, must send the model exactly what its own loop sent before the move (tests/fixtures/builder_golden.json, recorded from the old loops by scripts/builder_golden.py) and leave exactly the same document, for ...

Its tests check: the engine sends what the old loop sent; a required step that fails fails the build and an optional one leaves empty lists.

### Test file `test_builder_single_call.py`

The test file `test_builder_single_call.py` holds 1 tests. The single-call builders on the one engine (uplift plan 2026-11-23, WS-6): the deck (one long compose, one rewrite when the asked-for sources are missing) and the study pages (one write, up to two top-ups below the floor) must send the model exactly what they sent before the move ...

Its tests check: the single call builders send what they sent before.

### Test file `test_capability_catalog.py`

The test file `test_capability_catalog.py` holds 5 tests. The page's capability catalog stays true to what the agent can do (2026-11-19 information architecture pass). web/catalog.js is the one list the home page, the composer's Make menu and the composer coaching read. These checks fail when the agent gains an artifact kind the page does not offer, or ...

Its tests check: every artifact kind the agent makes is offered on the page; the catalog covers each kind of work the agent starts; every slot in a request template is bracketed and short; the page wires the make menu coaching and slots; every choice the old studio tiles offered lives in a capability panel.

### Test file `test_career.py`

The test file `test_career.py` holds 35 tests. Career documents and copy editing (owner, 28 Nov 2026, goal part 1). Every model call is replaced by canned JSON: the checks under test are the code's (parse check, truthfulness, keyword coverage, voice, format, files), never the model's own claims. Nothing reaches a model server or the render ...

Its tests check: a posting and a resume are told apart; the parse check keeps only what the material holds; a claim beyond the material is found; a skill at the end of a sentence is still caught; a letter whose close was a claim still asks for the talk; a possessive is the name it belongs to; a fact said twice is flagged; the target role may be named in a resume; repair puts back the persons own bullet and drops invented ones; skills and bullets the rewrite dropped come back; the audit counts coverage gaps voice and format; a reviewer claim that the material disproves is set aside; skills without keywords become one list and are not repeated; printed pages keep their margins; the word after an abbreviation keeps its case; the match with the posting is a cosine out of 100; a github profile becomes portfolio material; a portfolio keeps repository names and shows no empty sections; a resume also comes as latex and as rendercv input; dates become json resume dates; a whole resume is built checked and saved; the word file is a real docx; a review writes no document; two engagements with the same file ids get their own tasks; no material is a plain refusal; copy edit keeps facts and says what it checked; an effect the text never states is left out; a letter loses an effect the resume never states; a portfolio case shows only the rows the material states; a letter loses commentary announcements and a doubled close; which messages are copy edits; pasted material and postings land in the right fields; the router places career requests and leaves market research alone; a polite career ask is work not a question; the card offers document work and length.

### Test file `test_career_approval_and_fields.py`

The test file `test_career_approval_and_fields.py` holds 4 tests. A resume's advice, proposed changes the person approves one by one, and the form editor (owner, 28 Nov 2026: "upload a resume, get advice on its writing and layout, have the system make recommended changes for me, have me able to approve them, and then output a word doc and pdf version of the ...

Its tests check: the advice and each proposed change are shown against the persons own words; only approved changes reach the word and pdf files; the form editor edits fields and remakes the files; the page routes.

### Test file `test_collection_second_brain.py`

The test file `test_collection_second_brain.py` holds 7 tests. Collection through the second brain and the source registry (enhancement plan Part 3 data packs and second brain; Unified Vision phase 2). Pages the Library already holds are reused with their own attribution, named publications are looked up and their outcome reported, search redirects never ...

Its tests check: reuse reads the library and never hic; reuse never breaks collection; research names publications drops redirects and files new pages locally; one publisher cannot fill the pack share; analyst reads chunks and ties each finding to its passage; the research tool passes named publications into the brief; web sources keep the pages own title.

### Test file `test_core.py`

The test file `test_core.py` holds 34 tests. Offline tests for IA Next: no network, no model calls, no shared state with the existing suite.

Its tests check: claude body never carries rejected fields; only the agent loop caches its messages; agent turns ask for message caching; meter prices cache reads and writes; spend rows carry cache writes and who spent; spend view shows cache share; gemini cached tokens are metered once; openai body has no temperature; ledger stops spend over budget; parse json tolerates fences; node without result is failed never available; task is idempotent by key; specialists cannot write outside the workspace; evidence search finds passages; approval covers only the exact call; an approval changes once so work launches once; denied email is never sent; over budget research waits for spend approval; incomplete brief is refused; promotion gate requires score recalls queries source and trust; untrusted notes are never promoted; forget removes and reports; clean text passes; fabricated quote em dash slop and naked number are caught; urls and the sources list are not naked numbers; judge sees the passage around each quote even deep in the page; judge is always a different vendor; agent reports status from the store not from the model; journey drops pains whose quote is not in the source; journey html escapes source text; journey html escapes pain text too; journey task without research fails clearly; research outputs stay with their task and publish only on success; a cited sources title is a reference not a naked number.

### Test file `test_creator_skills.py`

The test file `test_creator_skills.py` holds 4 tests. Plan Part 8, P7: one governed expert skill per creator: seeded from code, read by the builder, edited only as a candidate that passes a held-out evaluation (replays of recorded messages), and promoted by the person.

Its tests check: every creator has a governed skill; a candidate must keep the rules and fit; a creator candidate is evaluated on replayed messages then promoted; a failing candidate cannot be promoted.

### Test file `test_css_collisions.py`

The test file `test_css_collisions.py` holds 3 tests. No generated page gives one class two meanings (uplift plan 2026-11-23, WS-6; memory note of 22 Nov). Four times a generic class name (.truth, .dim, .bar, .lead) was defined twice in one page's stylesheet and restyled the other part of the page; each was renamed with a prefix (k-truth, mbar, ...

Its tests check: every page type renders; no page defines a class twice with different values; no module reuses a name the shared sheets style.

### Test file `test_currency.py`

The test file `test_currency.py` holds 24 tests. Field test 2026-11-23, workstream 0 and issues E1, E2, E3, E5, E8: data currency decided in code, and a web question answered in chat with dated links.

Its tests check: today means the calendar date and research means thirty days; the date line names the day; dates are read from every form a source uses; a pages published date comes from its own metadata; sources are sorted against the window; a lookup or news question is a web question and studio work is not; the topic is the subject without the search words; only items dated today answer a today question and code writes the links; the model reads the opened pages and writes fuller points; a thin day says so and labels late yesterday; nothing found returns none so the agent can say so; pack searches get keywords not a sentence; the search planner is told the date and the engines the period; the scorecard fails work built on stale sources; a slow writer moves to its smaller file and comes back; one resident model plans the searches; banned words are repaired not reported; one empty pack among two is named and the run goes on; depth is fast unless the request or the brief asks for deep; outcome checks catch internal text and unused packs; a byline date in the page text counts when metadata has none; the plan card shows the period and the depth and takes a change; the cards own button starts the voices at once on this machine; a dated run draws findings only from sources inside its period.

### Test file `test_data_packs.py`

The test file `test_data_packs.py` holds 7 tests. Every HiC data pack, and every external HiC source, reachable from IA Next research (2026-11-19). Before: only the first 120 sources of the chosen packs were searched (379 of the retail pack's 499 never were), one slow batch threw away a whole pack's results (the healthcare pack's 72 items were ...

Its tests check: every source of the chosen packs is searched and one failed batch is skipped; the pack search fails only when every batch fails; general sources are the registry minus every pack; the fast model picks packs from the live registry; the persons packs win then the agents then the fast models; packs chosen in the composer reach the agent and every brief; the workspace lists hics packs.

### Test file `test_deck_media.py`

The test file `test_deck_media.py` holds 39 tests. Offline tests for the Deck Composer and the Media Producer: no network, no model calls.

Its tests check: deck quote check drops a fabricated quote; title rule rejects digits length labels and slop; failing titles are rewritten once and still failing slides are dropped; written pptx reopens with right count and only text and shapes; pptx check catches a picture and a wrong count; deck html escapes text; deck task end to end with a fake model; deck label and layers fallback; deck task without research fails clearly; start deck tool validates and is idempotent; video without approval is pending and never calls the network; denied video returns a refusal; video seconds out of range asks nothing; approved video runs once and mirrors the interactions request; video reply without inline data fails; image runs directly asks for no text and saves a png; media tools are strict and validate the engagement; deck renders in the nu brand and restores nxt; brands come from the hic token copy; missing token file falls back to the hand palettes; svg path flattening handles absolute relative and curves; every slide carries the brand mark as an editable vector; a stray freeform still fails the file check; rebrand rerenders a finished deck with no model call; rebrand refuses what it cannot reproduce; brand requests reach the brand field; card and step text is fitted to its box by the brand face; closing kicker reads on its panel in every brand; revise changes only the named slide keeps its picture and the previous version; revise refuses what it cannot do; deck renders in the deciem brand; a deck reads new uploads before it is written; source ids are checked against the engagement; work cannot ignore files attached with the message; the agent sees the attached files and the guard holds in a turn; journey and prototype use only the named sources; a deck line that states a figure is rewritten once and a stubborn sentence is dropped; a source name in a footer is never cut inside a word; a deck counts its pictures and says how much longer they take.

### Test file `test_deck_stated_count.py`

The test file `test_deck_stated_count.py` holds 3 tests. A slide count the person states is the count (26 Nov: "I asked for a 50 slide deck, but the system says it is only making a 20 slide deck"). The level's range is only the default; the number is not part of the subject.

Its tests check: the stated count is read; the count is not the subject; a local deck makes a picture for every slide that takes one.

### Test file `test_deck_story_check.py`

The test file `test_deck_story_check.py` holds 6 tests. Papercut 10 (owner's choice 27 Nov 2026: code check plus targeted repair). A deck's storyline is checked in code before any slide is written: figures outside quotation marks (digits or words; years are not figures) and instructions to the writer are found, only those lines go back to the model, and ...

Its tests check: figures outside quotes and writer notes are flagged; clean claims quotes and years pass; only flagged lines are rewritten and failures are cut; a title that still fails is left empty for the slide writer; a clean storyline makes no model call; titles with figures in words fail the title check.

### Test file `test_deck_story_shape.py`

The test file `test_deck_story_shape.py` holds 5 tests. The storyline's shape is checked before any slide is written (26 Nov: 14 of 20 storyline slides became CASE slides, 13 of them as three-column cards, and the decisions dropped out; the six decks before carried no CASE slide).

Its tests check: the bad storyline is caught; a storyline that still fails is repaired in code; a sound storyline passes; repeated slides in the plan are named; repeats left out are counted.

### Test file `test_deferred_tools.py`

The test file `test_deferred_tools.py` holds 2 tests. Deferred tool loading (harness WS-H6; Harness Engineering R4: above about 15 tools, defer). With the switch on, the tools that make things are not sent until find_tools loads the ones a request needs; a hashtag's tool is loaded at once. Off by default until the live routing comparison shows no loss.

Its tests check: off by default every tool is sent; find tools loads what the request needs.

### Test file `test_depth_reaches_outputs.py`

The test file `test_depth_reaches_outputs.py` holds 7 tests. The detail asked for reaches every builder, and thin evidence is said before the work is made (QA 25 Nov, E3, E7).

Its tests check: the level comes from the card or the requests words; thin evidence is named for any kind of output; a detailed journey map has more phases and quotes; a deck lists what it cites with publication and date; a page says what it is built on; a document section reads only the sources its plan names; work made on thin evidence says so on the page.

### Test file `test_diagram_kinds.py`

The test file `test_diagram_kinds.py` holds 12 tests. An architecture map, org chart, service blueprint and technology audit are diagrams (3 Dec 2026, owner: "I thought the architecture map was a diagram NOT A DECK!" and "its not even an option in the Make panel!"). Pure functions: the checked section becomes the renderer's connector diagram or ...

Its tests check: an org chart is drawn as levels with reporting lines; a systems map types each system and keeps the integrations; an architecture map uses the connector form and a data architecture keeps its tiers; a service blueprint places each lane under its step and quotes each step; the four are whole page diagrams never poster cells or documents; two named diagrams in one request get a card each; a named diagram has its own look and falls back to the diagrams; a theme in force colours the renderer and the brands own pages do not; the report deck has a slide for each part with its words quoted; the page names the kind of diagram above its title; a layout added to the deciem template never takes the masters id; a themed deck embeds the theme faces it uses and no others.

### Test file `test_docpage.py`

The test file `test_docpage.py` holds 14 tests. The pages locally written documents are shown on: a persona set, a competitive gap analysis, any other document.

Its tests check: a persona set is drawn as research persona cards; a competitive gap analysis is tables cases and gaps; any document folds to its points and filters its tables; structured documents are checked for shape and cleared of figures; an export shows every section open with no controls; a persona set is written in steps and survives a failed step; a competitive analysis is written in three steps; a persona with a lifestyle photograph leads with it; each step of long work is a node the live view can show; an architecture is zones components and flows that name real things; a schema is bounded so no field can run on; a citation closes and sits after the full stop; a quote split by pdf spacing is not flagged and a long flagged quote is kept whole; an organization with no summary is described by its own evidence.

### Test file `test_dreaming.py`

The test file `test_dreaming.py` holds 14 tests. Dreaming (harness WS-H12, 26 Nov): recent turns reviewed out of band; observations keep only evidence quoted exactly from the turn they name; a pattern needs enough occurrences across enough turns; each pattern becomes an approval card; an accepted note is written as a version by "dreaming", even ...

Its tests check: a repeated correction becomes one proposal and an invented quote is dropped; two occurrences are not enough; an accepted note is a dreaming version even after memory changed; forgotten and already known notes are not proposed; a recurring papercut is offered for triage; a note recent turns contradict is retired as a version; a stale note memory does not hold is dropped; dreaming reads only the turns of the person whose memory it changes; one reviewer per conversation; overlapping notes are merged into one as a version; a merge that invents content is dropped; template notes about different things are not merged; a merge must keep the names and the newest numbers; a waiting proposal is not made again.

### Test file `test_early_reader.py`

The test file `test_early_reader.py` holds 3 tests. The overlap (owner's choice 27 Nov 2026): EarlyReader pulls findings from sources while the Research Lead is still fetching; the Analyst step keeps the findings of the sources that stayed through collection's filters, drops the rest, and reads only what was not read yet. Nothing reaches a model ...

Its tests check: full windows are read in the background and handed over; the analyst keeps early findings of kept sources and reads only the rest; a failed run stops its reader.

### Test file `test_engagement_digest.py`

The test file `test_engagement_digest.py` holds 2 tests. Script at load time (harness WS-H5, Uber): a turn with no engagement in focus starts with the recent engagements and their ids, so the model does not spend a step listing them (21 of 146 measured turns opened with list_engagements).

Its tests check: the turn starts with the engagements and their ids; a focused turn does not get the list.

### Test file `test_engagement_projects.py`

The test file `test_engagement_projects.py` holds 10 tests. Engagements managed as projects (field test 23 Nov, Gap 3; owner, 24 Nov: "managing engagements like projects, naming them, editing their settings"): name, client, description, tags, pin, archive, per-engagement defaults, bulk changes and a merge that can be undone.

Its tests check: an engagement is edited like a project; new work starts from the engagements defaults unless the request says otherwise; archive pin and tags apply to several at once and pinned come first; merging shows the others work under one engagement and can be undone; merging into a new named engagement; failed slow and soft failing work reaches the improvement loop; a plan estimate grows when the card is measured slow; packs are picked from the requests words and offered as a choice on the plan card; stopped or failed work can be asked for again and finished work is returned; the packs shown on the card are searched when the choice is left alone.

### Test file `test_evidencequality.py`

The test file `test_evidencequality.py` holds 30 tests. Evidence quality (24 Nov 2026 read of the Case 3 report): source tiers, who a finding is about, quote length.

Its tests check: a personal page and a press release site are the lowest tier; government university and journal addresses are primary and publishers second; mix counts strong and weak sources; a long quote is cut to whole sentences that carry the claim and stays verbatim; a short quote is untouched and a cut off last sentence is dropped; findings about another population leave and neighbours are named; the scope check never empties a run and survives a failed call; neighbouring evidence never outweighs the population asked about; page furniture form lists and scrambled text are not prose; a page that is mostly furniture is not readable; passages off the goal leave but the best share always stays; speaker notes keep what is said and drop stage directions; a persona named after a real person in a source becomes the persona asked for; a step card names the model that answered; subjects shared by the sources read so far are listed in code; ecosystem is repaired in the writers own words; a process reference is stripped and the claim kept; the same label in two sources is judged once per source with what the source says; the least relevant unranked sites leave until publishers are the majority; the other speaker comes in during a long turn and facts stay where they were; no speaker is left talking to themselves after a cut; a short report is asked for in the persons words; a quote is introduced by who reported it and when; an ellipsis inside a quote is not a cut sentence; a plain request for a report is routed to the report writer; a deck gets one slide of figures in the sources own words; a report opens with the figures its sources report; a year is not a figure and a share in words is; a document is planned once and written a section at a time; a figure is set large inside its quote and a year is not.

### Test file `test_exports.py`

The test file `test_exports.py` holds 15 tests. Owner 2026-11-19: (1) a mind map states each theme in full, never as clipped bullets; (2) every artifact downloads as pictures, a PDF and 16:9 PowerPoint slides, and a mind map or simple diagram is EDITABLE in PowerPoint, never a picture on a slide. No network: the renderer is replaced (conftest ...

Its tests check: words are cut between words never inside one; a branch keeps whole sentences and drops restated labels; a mind map detail is never truncated and numbers are checked per sentence; the designer skill asks for plain claims and full sentences for mind maps; the mind map page carries every theme and sentence in the brand; a diagram downloads as its own picture and a pdf; a mind map powerpoint is its drawn page through hic never a picture; a simple diagram powerpoint is hic exhibit spec with its title and takeaway; no picture fallback when hic is down; exports are kept and reused; an unfinished task or unknown format is refused; a long page goes to the renderer as 16 9 pages; markdown is escaped before it is rendered; every finished artifact card offers the three downloads; the renderer stage keeps text editable and carries no script.

### Test file `test_field_test_routing.py`

The test file `test_field_test_routing.py` holds 9 tests. Field test 2026-11-23, A1, A2 and S3: several outputs in one request, the subject as the goal, shared evidence.

Its tests check: a request that names several outputs is split in order; the goal is the subject never the whole sentence; each named output gets its own arguments; a reply cannot claim cards that do not exist; the deck is planned then written three slides at a time and resumes; themes as a subject is not a second output; an engagement can be renamed and counts come from the table; the report is outlined then written a section at a time; the subject is the clause that names no output and an order to research is never reuse.

### Test file `test_figure_repair.py`

The test file `test_figure_repair.py` holds 11 tests. Figures stated in the writer's own words are moved into the source's own words by code, on its own, and the writer learns from each repair while the measured flags keep falling (owner, 29 Nov: "the idea is that the system gets smarter over time, not so that YOU re-run and repair the report").

Its tests check: labels dates and timepoints are not figures and spelled hundreds read right; code moves each figure into its sources own words and nothing else; a lone unsupported figure stays open and a worse result is never kept; the idle pass repairs finished reports on its own keeps the version before and undo puts it back; a lesson is kept only when the writers own drafts get better; the run repairs in code before any model rewrite and records what the writer produced; the card names who flagged and offers the repair; the routes exist; quotes are clean stay with their study and a group count keeps its sentence; a quote that shares only the number never carries the claim; a quote drops page furniture and stray marks.

### Test file `test_files_only_work.py`

The test file `test_files_only_work.py` holds 17 tests. Work made from the person's own files alone (owner, 25 Nov, E16: a deck "based on the uploaded files" was filed in a new, empty engagement and failed for lack of evidence while the files sat in another engagement).

Its tests check: a request that names the persons files is read as files only; fresh uploads are used within the engagement they were uploaded to; attached files file the work in their own engagement; files and research together keep research on; an engagement with nothing to build from says so in plain words; any uploaded file can be used in any engagement by name; an engagement keeps its files in context; a plan with nothing to build from keeps its research on; which set of files is a choice on the plan card; a file can be removed from the library and put back; a deck from the persons own files has no empty line on its sources slides; a question about the persons files is answered from where they are; the conversation model stays in memory and others keep their time; a digest of the persons data is a chat question; a data question finds the material when nothing or an empty engagement is focused; a question that names the files reads only the files; a chat answer shows speech as a clean sentence or no quote.

### Test file `test_frontend_api.py`

The test file `test_frontend_api.py` holds 25 tests. Offline tests for the workspace page's API additions: static assets, engagement focus on a message, and the media listing. No network and no model calls: agent.turn is replaced by a recorder.

Its tests check: message passes its attachments to the agent; page sends the conversations files with every message; index is served without caching; static serves web files and revalidates; static never serves outside the web folder; message without focus is passed unchanged; message with focus names the engagement first; message with unknown or empty focus is unchanged; empty message is still refused; media lists images and videos with view urls that serve; media for an engagement without media is empty; media for an unknown engagement is 404; web files have no em dash and never allow same origin frames; web files load scripts only from pinned allowed hosts; prototype wrapper embed drops the top line and keeps the sandbox; the imported library is not listed as an engagement; rebrand route validates the brand and the task; workspace notes ride with the next message; notes come before the focus line is added; conversations are saved listed and reopened; a saved conversation keeps its newest items within the size cap; the agent picks up a reopened conversation after a restart; the file picker filter lists extensions only; brand faces are embedded as data uris in pages and prototypes; the sources panel selection travels with the message.

### Test file `test_harness_report.py`

The test file `test_harness_report.py` holds 2 tests. The harness report (harness WS-H18): one read of how turns ended, what the loop stepped in for, model loads, the learning loops and where task time went.

Its tests check: the report counts what the loop recorded; cost per skill joins its tasks model calls.

### Test file `test_hic_link.py`

The test file `test_hic_link.py` holds 9 tests. Offline tests for what was IA Next's link to HiC. Since 3 Dec 2026 (owner: "Why do we have to be coupled to HiC's containers?") every route is answered on this machine and nothing is ever sent to HiC. No network: httpx is replaced.

Its tests check: no route is ever sent to hic; office files are read on this machine; documents and images upload and become sources; a document that cannot be read says why and text still works; pack items are ranked by relevance and keep only secure links; research collects from the chosen packs before the web; research without hic skips the packs and still searches the web; the research tool passes known packs into the brief; a pack whose items are all on the subject still returns them.

### Test file `test_hic_studio.py`

The test file `test_hic_studio.py` holds 12 tests. Plan Part 2: HiC's artifact studio, themes from HiC's topic model, and recall from the second brain. No network: hic._call is replaced (and hic._forward refuses anything not answered here).

Its tests check: an artifact is made in hic checked here and served in a sandbox; hics real cost is metered from its telemetry by run id; quotes are checked per text run and close ones restored; a document from hic needs spend approval; hic logo files become the brand mark inside the sandbox; artifact tool checks kind goal and attached files; themes come from hics topic model and quotes are checked; recall reads the second brain with pointers; recall still works when the library is empty; a quote across a table row keeps its longest cell; approving a document on its card returns the task to follow; css and scripts are not counted as quotes.

### Test file `test_hooks.py`

The test file `test_hooks.py` holds 5 tests. Turn middleware and hooks (harness WS-H2, 26 Nov; Harness Engineering R1, R11): every tool call passes the floor, then the owner's deny rules from data/hooks.json, then each handler in order. A deny is an event and a live step, and the call is not run; no data rule can lift the floor. A fake model ...

Its tests check: an owner rule in data blocks a call; the floor cannot be lifted by data; handlers rewrite and add notes in order; the rules in force are listed; a known workaround reaches the tool result.

### Test file `test_idem_window.py`

The test file `test_idem_window.py` holds 1 tests. Asking again for finished work makes new work after a short window (26 Nov: the owner asked again for a deck after a fix and was handed the finished deck from an hour before). A double click inside the window still gets the same task.

Its tests check: finished work blocks the same request only briefly.

### Test file `test_image_seat.py`

The test file `test_image_seat.py` holds 2 tests. The image seat is MOSS-Image-SFT, with Stable Diffusion 3.5 Large as its fallback (owner's decision, 25 Nov).

Its tests check: pictures are made by moss image when the engine holds it; the earlier model makes the picture when moss is absent or fails.

### Test file `test_instruction_changes.py`

The test file `test_instruction_changes.py` holds 14 tests. Instructions change on their own when they need to, behind the held-out test and the canary, visible under Scheduled work (owner, 29 Nov: "sometimes skills and expert instructions would need to get updated, RIGHT"; on promotion: "yes, and will those be visible in the Scheduled tab?").

Its tests check: only untested candidates the system drafted wait for a test; a test starts only when the computer is free; a passing version is tried on one report in three and a failing one is retired; a kept canary records what it replaced so roll back puts it back and stop retires one; a canary whose first drafts have more problems is retired; an evaluation skips the approval card when auto and pauses when the person returns; the governor counts a running test as heavy background work; a lesson that did not help drafts new instructions; improve proposes without an approval card in the local build; the panel shows instruction changes and the route is reachable; between cases a test waits for a hot graphics card and stops when the person returns; a background call gives the card back when the person writes; tests start only while the person sleeps or after a long absence; a live result question is a web question.

### Test file `test_jobsearch.py`

The test file `test_jobsearch.py` holds 7 tests. The job finder (owner, 28 Nov 2026: "Build a job finder"): searches from the resume's titles, skills and place, keeps single postings, reads them, scores fit 1 to 5 with reasons and gaps; nothing is applied for. No network, no model.

Its tests check: searches come from the resume and the persons own place; only single postings are kept; postings are read scored and ranked best fit first; the career task runs the search and saves the page; the request routes to the job finder; the plan card shows the job finders steps and what leaves the machine; tailor to this one carries the postings link.

### Test file `test_journeymap.py`

The test file `test_journeymap.py` holds 11 tests. The local journey map: the standalone Journey Mapper's method in steps, quotes checked by code, a drawn curve.

Its tests check: the journey is written in steps checked and drawn; a repeated citation is settled and moments of truth are two at most; the editable powerpoint is whole slides and the page is unchanged; a powerpoint text box cannot rewrap in another face; an outline the agent invented does not shorten the deck; slides are set in type a room can read; a video index moves in front of its media with offsets moved; a journey map image is the whole map and its pdf is the slide deck; the journey deck reads as a report on the engagements research themes and personas; illustrations reach the map and its presentation; every generated picture of a journey and an infographic can be made again.

### Test file `test_judge_calibration.py`

The test file `test_judge_calibration.py` holds 8 tests. The judge checked against the owner's verdicts (harness WS-H15, Uber item 44: a model judge anchored to human grades): agreement over tasks with both a judge score and an owner verdict, the disagreements listed, a plain note when nothing is graded yet, and a papercut once enough work is graded and ...

Its tests check: nothing graded says so; agreement counts matches and lists disagreements; low agreement on enough work files a papercut; high agreement files nothing; the judge is measured against the code checks; the planted defect run is reported; code checkable criteria take the codes verdict; a recheck never compares scores made two ways.

### Test file `test_labels_reviewer.py`

The test file `test_labels_reviewer.py` holds 5 tests. Offline tests: labels and judge calibration, the background memory reviewer, spend recording.

Its tests check: only finished tasks take labels; calibration counts agreement and keeps the judge advisory below the bar; kappa is one for perfect agreement and zero for chance; reviewer reads only the persons words and requires their exact quote; every metered call is recorded as spend.

### Test file `test_lanes.py`

The test file `test_lanes.py` holds 6 tests. The three lanes (lanes.py): two pieces of work made side by side on one model, one call on the card at a time, a different model waits for an empty studio, and waiting is counted.

Its tests check: two writer jobs share the studio and a third waits; one generating call on the card at a time in arrival order and an embedding fits beside it; a picture waits when the budget has no room; the shortest waiting work enters the studio first; one piece of work at a time shortest first; the card stays with the piece that is writing and moves when it pauses.

### Test file `test_ledger_and_setting.py`

The test file `test_ledger_and_setting.py` holds 12 tests. The memory ledger, receipts, the personalization setting and blind pairs (29 Nov, memory plan step 3: approaches 8 and 9). Each test runs as its own person, so settings, memory files and beliefs never mix.

Its tests check: memory questions are recognized; the ledger groups what was told noticed and held; what do you remember is answered by code; not here and wrong from a receipt; light uses only what was told and off uses nothing; an engagement can turn personalization off for itself; off takes the memory out of the prompt and personal puts it back; off small talk never uses the name and stories are not matched; a blind pair answers with and without memory and keeps the pick; a blind pair needs a question and some memory; the page draws the ledger and receipts; a personal answer never points at the memory.

### Test file `test_library.py`

The test file `test_library.py` holds 9 tests. Offline tests for the one-time library import and research seeding.

Its tests check: import keeps provenance skips stubs and is idempotent; import never writes to the source tree; research seeding returns relevant library pages with provenance; no library means no seeds; seeding never offers model written pages; hyphenated terms stay whole; the relevance screen decides and may return nothing; model pick keeps only valid page numbers; duplicate uploads are offered once.

### Test file `test_library_download_and_attachments.py`

The test file `test_library_download_and_attachments.py` holds 14 tests. Owner, 28 Nov: "Where did the files I selected go? They aren't appearing in my chat message as attached" and "I want the ability to download articles, transcripts of videos, etc., directly from the library".

Its tests check: a repeated file is kept once and marked fresh if any copy is; the cap keeps fresh files first then the latest of the rest; verified keeps a newly attached file in a long conversation; text and markdown open with the origin and keep the words and time marks; the whole text is downloaded not the reading panes first 60000 characters; word reopens with the title and paragraphs; pdf prints the page through the renderer; an unknown format or source is refused; picked sources download as a zip of markdown files with an index; the endpoints serve files with their names; select all matching returns every match not just the rows shown; adding more than forty keeps every pick in one call; the library page has a select all toggle and adds in turns; the page draws waiting files in the message box and downloads from the library.

### Test file `test_library_migration.py`

The test file `test_library_migration.py` holds 13 tests. The HiC second brain migrated into the Library (26 Nov): pages labelled, cleaned, de-duplicated, stored whole, cut into passages, searched by words and meaning, restored from their addresses by the deep reader, browsable with their kind and provenance, added to an engagement with their passages, ...

Its tests check: the chunker keeps sections and sentences whole; a date written as midnight utc keeps its day; the import labels cleans and collapses duplicates; pages are stored whole cut into passages and searched; restoring replaces cut text only with the same document; refused and redirected articles are tried again once; home pages are never replaced and engagement ids read as titles; a reddit post saved as an article is a reddit post and never read as a page; a video hic kept as a description is transcribed and its passages open the video; the library shows kind and provenance and adds with passages; the chat recalls from the library first; captions come first and whisper upgrades them one at a time; a refusal from youtube stops the video pass and keeps the videos queued.

### Test file `test_library_unfile.py`

The test file `test_library_unfile.py` holds 2 tests. Pages a research run filed early and then dropped as off its subject leave the engagement's Library (29 Nov: a scheduled a test subject run left 14 off-topic pages, prostate screening and GLP-1 warnings among them, where later chat could quote them; the 14 pages it kept were the ones sent to HiC's ...

Its tests check: only this runs dropped pages leave the library; the research run unfiles what the relevance check dropped.

### Test file `test_libraryview.py`

The test file `test_libraryview.py` holds 2 tests. Field test 2026-11-23, Gap 1: the Library answers from the local index, with filters, and adds picked sources.

Its tests check: the library searches everything collected and filters it; picked sources join an engagement with their origin.

### Test file `test_lifecycle.py`

The test file `test_lifecycle.py` holds 17 tests. Offline tests for enhancement plan B4: a Stop the server confirms, Try again with the same budget, and asking before paid research when an engagement already has findings. No network and no model calls.

Its tests check: stop moves a running task to stopping and a runner cannot undo it; work that finishes after a stop is still done; stop is refused for work that already ended; the ledger raises a stop that ordinary error handlers cannot swallow; a stopped runner ends stopped with its spend and open step closed; stop pressed during a real deck run stops it after the call in flight; a restart finishes a stopping task as stopped; try again starts the same task with the same budget; try again works for stopped work and refuses finished work; try again above the threshold waits for a fresh approval then launches once; stop and retry routes; agent tools stop and retry; research with existing findings asks first and runs only when confirmed; research tool requires the confirmation field; the strict tool grammar stays within what the api accepted; finished analysis is used instead of analysing the same files again; an analysis whose question the files do not answer reports what they do contain.

### Test file `test_live_themes.py`

The test file `test_live_themes.py` holds 6 tests. Themes as they are uncovered (owner, restated 28 Nov 2026: long research runs are acceptable only if themes are shown as soon as they are uncovered and the evidence is stored for immediate chat). Findings pulled so far are grouped by meaning (words when the embedder is away), each theme titled by ...

Its tests check: findings group into themes titled by a finding; grouping is incremental and works by words without the embedder; the live card gets the themes and chat gets them at once; the run leaves its themes in engagement memory; theme titles are whole words and never a bare figure; the busy reply carries the themes so far.

### Test file `test_local_build.py`

The test file `test_local_build.py` holds 31 tests. IA Next Local (owner goal 2026-11-19): the same system with every model call answered on this machine and no call to a paid API. These tests hold the contract of the local layer: no key, a guard on metered hosts, the Messages shape the agent loop reads, the seat chains, publisher-based judge ...

Its tests check: the build reads no provider key and prices nothing; any request to a metered model host is refused before it leaves; messages become local chat messages and back; a local reply reads like the messages reply the agent loop expects; a seat falls through its chain and says when nothing fits; a prompt too long for the local limit is refused never cut; the judge comes from a different publisher than the author; hics paid routes are answered here or refused and nothing goes to hic; a picture or scanned page never goes to hic; themes are clustered here with a fixed seed; grounded search returns pages where the research lead reads them; a brand name from a local model is honoured and media says what is missing; the video graph is the publishers lite distill recipe and only the captions vary; a clip is decoded and a silent soundless or wrong length clip is refused; an approved local video is made once saved and costs nothing; real quotes no longer fail on typography; the rewritten report passes every deterministic check; the writer names evidence and code inserts the exact quotes; a prototype review is independent of both the brief and the build; json cut off mid object keeps what was complete; structured output that runs out of room is asked again with more; spelled out figures are found and lone number words are not; the writer and the checker refuse a figure in words; a busy studio is answered at once from the task list with no model; a question about the focused engagement is answered from its passages in one call; study items need a source a copied sentence and no figure of their own; a quiz marks answers and explains every option and a chronology is in date order; a quote keeps the sources own wording without being marked down; headings become sentences and a quote is shown once; collected sources are kept by meaning not by shared words; the name under a quotation is not part of the quotation.

### Test file `test_localpacks.py`

The test file `test_localpacks.py` holds 12 tests. IA Next Local's own data packs (owner, 28 Nov 2026, goal parts 2 and 3: Men's Health "in exactly the same manner as the other industry and AI data packs", and FinTech). The packs answer at the HiC call layer, so every part of IA Next that reads packs sees them. Nothing here reaches the network: the ...

Its tests check: both packs are declared with sources and subreddits; the packs join hic packs words rules and reddit; every pack can be picked from a request and searched on youtube; every pack route answers on this machine and nothing goes to hic; hics connector kinds are read here; a feed is read and ranked by the question; trigger terms flag and lift an item and duplicates go; a story two independent outlets carry is marked and comes first; a pack whose sources give nothing reads its subreddits into the index; research apis are parsed; blocked publishers come back through google news with their own names; gdelt is paced cached and paused after a 429.

### Test file `test_lookpreview.py`

The test file `test_lookpreview.py` holds 6 tests. The Looks gallery shows each deliverable as itself (3 Dec, owner: "this is not a journey map it is a deck format of a journey map! Editing the style of a journeymap should be done on the deliverable not the pptx form of that deliverable!").

Its tests check: every deliverable but the prototype is drawn by its own renderer; type on the decks dark panels reads in every theme and brand; the theme and the look reach the deliverable as a run draws it; the preview route serves the real page with click to change; every sample quote is copied from its source; the theme can be drawn unbranded in its own colours.

### Test file `test_looks.py`

The test file `test_looks.py` holds 15 tests. The Look picker (2 Dec): any page theme with any picture style, chosen on the plan card and previewed first.

Its tests check: the preview page and its parts are served; every theme and every picture style can be combined; no picture draws no sample; the plan card offers theme and pictures for every picture maker; a theme sets the render roles and the pictures follow; every example picture shows what its slide is about; own backgrounds keep every text readable; the brand faces replace every theme face; each kind of work keeps its own starting look; a task with no look of its own draws in its kinds default; saved colours stay with the theme they were saved with; the theme in force is the composers reference; a click changes one role everywhere and text still reads; the document and prototype writers carry the theme reference; a theme picture takes its subject from the slide.

### Test file `test_loop_caps.py`

The test file `test_loop_caps.py` holds 4 tests. Loop reliability (harness WS-H1, 26 Nov; Harness Engineering pp. 13-16, 27): a repeated identical tool call is not run again and a third ends the turn; the step limit ends with a plain-words grace reply instead of a fixed sentence; tool arguments that drift from the schema are repaired; every reply ...

Its tests check: schema drift from open models is repaired; a repeated identical call is not run again and a third ends the turn; the step limit ends with a grace reply; an answer records why the turn ended.

### Test file `test_manage_outputs.py`

The test file `test_manage_outputs.py` holds 2 tests. Managing outputs (owner, 28 Nov 2026: "I need a way to manage outputs, like renaming, deleting, etc."): rename, delete with restore, delete for good from Recently deleted; deleted work leaves every list and does not block asking again.

Its tests check: rename delete restore and delete for good; running work cannot be deleted and a deleted request can be made again.

### Test file `test_materials.py`

The test file `test_materials.py` holds 5 tests. Page themes (ia_next/materials.py): every Hallmark theme fitted to every brand stays readable, keeps the brand's accent, and every theme kit keeps the kit contract (ia_next/hallmark/kits/README.md).

Its tests check: fifty themes and the brand choice; every theme reads in every brand; stretched keeps the themes paper and strict moves it; css and brief; kits keep the contract.

### Test file `test_media_and_video_picks.py`

The test file `test_media_and_video_picks.py` holds 19 tests. Pictures, thumbnails and media with web answers and Reddit posts, and YouTube videos chosen on the plan card before anything is transcribed (owner, 28 Nov 2026). Nothing reaches the network: every fetch is a canned answer.

Its tests check: a reddit post keeps its gallery video image and link thumbnail; web answers bring images and videos without ads; icon pictures and unrelated results are left out; shop listing pictures are left out; a lookup question searches its subject and falls back to the news feeds; a bing news item keeps its picture; ten videos are recommended with headline run time and thumbnail; a recent period searches the periods uploads with the subjects words; the card offers videos and only ticked ones go to the run; videos follow the research period; the run reads only the picked videos; a picked video outside the period is kept; no other route reads a video once the card has asked; sources show their media and a youtube thumbnail; the start button accepts lists of ticked items; the upload filter covers the period; a research runs youtube search reads the periods uploads first; pictures from icon stock and museum engines and one word matches are left out; a reply never says what its items do not contain.

### Test file `test_media_finishes_or_says_why.py`

The test file `test_media_finishes_or_says_why.py` holds 3 tests. An approved video is followed to its end and survives a restart; an incomplete recording is refused with the reason (owner, 25 Nov: "the video pipeline never runs", "the transcriber hasn't run either").

Its tests check: an approved clip records how it ended and its card can ask; a clip cut off by a restart is made again; a recording that did not arrive whole is refused with the reason.

### Test file `test_memory_archive.py`

The test file `test_memory_archive.py` holds 2 tests. Memory grows past its files' caps (harness WS-H11, from the Anthropic talk: "allow the memories to grow large, but give agents tools to quickly index and search"). A note pushed out of MEMORY.md by its size goes to the archive instead of being lost; recall searches the archive; a turn gets the ...

Its tests check: a note pushed out by the cap is archived and still found; a forgotten note does not come back from the archive.

### Test file `test_memory_guard.py`

The test file `test_memory_guard.py` holds 2 tests. Memory notes come from the person, never from page text (harness WS-H2, from the Anthropic talk on memory: notes can be "maliciously injected by someone trying to prompt inject your agents"). A remember call that repeats a long passage of this turn's tool results, which the person did not say, is ...

Its tests check: a note copied from a page is refused; the same note in the persons own words is kept.

### Test file `test_memory_scope.py`

The test file `test_memory_scope.py` holds 5 tests. Offline tests for enhancement plan B5: each person's memory is their own, candidate notes never reach the agent, and a forgotten fact stays forgotten. No network and no model calls.

Its tests check: recall counts candidates toward the gate but never returns them; forget removes entries and candidates and the reviewer cannot bring it back; each person has their own memory; a channel conversation turns with that persons memory; the background reviewer writes into the turns person.

### Test file `test_memory_step4.py`

The test file `test_memory_step4.py` holds 16 tests. Memory plan step 4 (29 Nov): preferences applied where work is made (approach 6), the person's voice per audience (approach 7), the memory studio and change detection (approach 10). Each test runs as its own person.

Its tests check: a kept choice presets the card unless the request names it; switching a preference off on the card keeps it out of the work; a task carries the cards preferences or its own; the writers read the preferences line; a journey maps fixed head carries the preferences; a newer told brand makes the older choice stale; picking something else over a preset twice asks whether it still holds; history shows changes and never the words of a forgotten memory; noticed suggestions expire after the retention period; memory travels in an export and comes back; a voice is read from passages and used only once approved; a task for that audience carries the voice; the voice compare is blind and counted apart; the page has the studio and the cards memory row; a voice rewrite never adds a deadline or a request; a rule that asks for content is dropped.

### Test file `test_memory_tiers.py`

The test file `test_memory_tiers.py` holds 4 tests. Memory tiers (harness WS-H11, 26 Nov): notes for one engagement and notes for one conversation, beside the person's curated USER.md and MEMORY.md. A conversation note is dropped after a week unless the person keeps it, which moves it into MEMORY.md; forgetting reaches every tier; each change is a ...

Its tests check: engagement notes stay with their engagement; a conversation note expires unless kept; forget reaches every tier and each change is a version; the remember tool writes the tier and the turn reads it back.

### Test file `test_memory_versions.py`

The test file `test_memory_versions.py` holds 4 tests. Memory guardrails (harness WS-H11, 26 Nov; the Anthropic Applied AI talk): every change is a version with who made it, why and the turn it came from; any version can be restored; the person's own memory (USER.md) only changes on their instruction; a writer that drafted against older text is ...

Its tests check: every change is a version and any version can be restored; the persons own memory changes only on their instruction; a writer that read older text is refused; memory exports and imports as versions.

### Test file `test_migration_yields.py`

The test file `test_migration_yields.py` holds 4 tests. Background migration work waits while the person's work runs (26 Nov: the restore phase shared the page reader and the embedder with a deep research run for 21 of its 24 collecting minutes). The pause is visible: a progress line, a paused event, a resumed event with the seconds waited.

Its tests check: the migration waits for the persons work and says so; nothing waits when the person is idle; a running task counts as the persons work but dreaming does not; the systems own checks are not the persons work.

### Test file `test_model_room.py`

The test file `test_model_room.py` holds 3 tests. The 26 Nov stall, by its root cause: a model that is not loaded waited forever because the model server thought it would not fit beside the pinned conversation model and the busy embedding model, and released neither. Now idle models other than the pinned one are released first, and the Library's ...

Its tests check: idle models make way but the conversation model stays; background embedding waits while a model call holds the card; a question is embedded at once even while a model call runs.

### Test file `test_model_server_check.py`

The test file `test_model_server_check.py` holds 4 tests. The model server's contract after it changes (harness WS-H19, 27 Nov): a new Ollama version is checked with the model already loaded, at its own window; a version that cuts long prompts instead of refusing them, or reloads the model at another size, is reported on the health bar and filed as a ...

Its tests check: a new version that refuses long prompts passes and is not probed again; a version that cuts long prompts is reported; a reload to another window is reported; no probe when no chat model is loaded or the machine is busy.

### Test file `test_naked_number_publishers.py`

The test file `test_naked_number_publishers.py` holds 2 tests. A publisher's name is a reference, not the writer's figure (26 Nov): "> Digital Commerce 360, November 2026: [S8]" was flagged as a naked number, set off a full rewrite of a deep report, and stayed open after it. A figure the writer states in its own prose is still flagged.

Its tests check: a publisher name with digits is not a naked number; the writers own figure is still flagged.

### Test file `test_new_research_flag.py`

The test file `test_new_research_flag.py` holds 3 tests. The model's new_research_confirmed is checked against the person's words (27 Nov, from the skill trials: the model set it on a plain request for a report, with the research skill and without it).

Its tests check: a plain report request does not count the flag; the persons words or their answer count; plans scripts and a false flag.

### Test file `test_pack_reddit.py`

The test file `test_pack_reddit.py` holds 4 tests. Reddit as part of every data pack (26 Nov): each selected pack's subreddits (named once by HiC's Suggest from goal and checked with Reddit) are searched on a research run, twenty-five to a request, inside the period, ranked against the goal, read with their top comments, and kept as pack sources. ...

Its tests check: a packs subreddits are searched together inside the period; posts are ranked against the goal; the shipped lists hold twenty five to fifty checked subreddits per pack; a research run with a pack reads its subreddits.

### Test file `test_pack_sources.py`

The test file `test_pack_sources.py` holds 7 tests. Every kind of pack source reached by the path that works for it (26 Nov): RSS, APIs and data portals through HiC's multi-search; site searches through IA Next's own engine; landing pages crawled for their feed or article links; Reddit feeds through Reddit's API; dead connectors not asked. Nothing ...

Its tests check: each kind of source has its path; a landing page feed is read inside the period and on the subject; a landing page without a feed gives its article links; a site search source is searched with our engine; what is found joins the local pack index; a packs youtube channels give their videos on the subject; the shipped registry names every kind of pack source.

### Test file `test_packindex_library.py`

The test file `test_packindex_library.py` holds 8 tests. The local pack index (S7) and the Library's dates and search by meaning (Gap 1).

Its tests check: remembered pack items are searched by the questions words within the packs and the period; the idle pass reads more of each feed for the packs work uses; the idle pass also rotates through packs nobody has used; sources silent for the pack name are asked again with its topic words; a silent source is read straight from its own feed; a pack search adds local hits and answers when hic is down; library rows get dates and are found by meaning; a feed that hangs alone is set aside and the good feeds of its batch are cleared.

### Test file `test_pagetext.py`

The test file `test_pagetext.py` holds 14 tests. Deep reading (26 Nov): a page's main text keeps its paragraphs; a landing page is followed to the PDF or the article behind it; a bot wall is never kept as text; nothing here reaches the web (each test stands in pagetext._get).

Its tests check: the main text keeps its paragraphs and drops menus and footers; a landing page is followed to its pdf; a teaser is followed to the full article; a full article is not followed anywhere; a bot wall is never kept as text; doorway links rank the declared pdf first and skip share links; home pages section indexes and listings are not doorways; a page the site refuses is read in a browser; a bot check in the browser is reported not got past; missing pages slow down requests and pdfs never go to the browser; a read more that lands on another story is not kept; a doorway behind a doorway is followed to the pdf; site notices are dropped but an article about cookies is kept; the research reader uses the deep reader.

### Test file `test_papercuts.py`

The test file `test_papercuts.py` holds 3 tests. Papercuts (harness WS-H13, 26 Nov; Uber's log-papercut): friction is reported where it happens, by the agent's tool or by IA Next's specialists, grouped by where plus the reason with its particulars removed, counted, and moved through a lifecycle; a fixed papercut that recurs reopens.

Its tests check: the same friction is counted on one papercut; a fixed papercut that recurs reopens; the agent has the tool and filing tells it to carry on.

### Test file `test_period_fill.py`

The test file `test_period_fill.py` holds 6 tests. The period when none is named (owner's choice 27 Nov 2026, "widen only to fill"): research reads up to 90 days back, keeps the last 30 days first and reaches back only as far as the detail level's evidence floor needs, each older page marked with its age. A period the person names or picks is used ...

Its tests check: current pages stay and older ones fill only to the floor; enough current pages means no older page is kept; named requested ticked and social sources always stay; the floor follows the detail level; the plan card offers the fill period only when none is named; picking last 30 days keeps the strict window.

### Test file `test_period_is_honoured.py`

The test file `test_period_is_honoured.py` holds 4 tests. The period a person chooses for the evidence is the period the run uses (owner, 25 Nov: "if I want to collect data for a research run 90 days out and select it, it should be honored"). The choice can come from the request's own words, from the plan card, or from the engagement's settings; none of ...

Its tests check: a period said in any common way is read; the engagements own period is used by its work unless the request names one; a period chosen on the plan card reaches the research brief and the findings; a longer period reads further back into each feed.

### Test file `test_plan.py`

The test file `test_plan.py` holds 29 tests. The plan before the work (ia_next/plan.py): an artifact asked for in a conversation is planned, not started. The plan states what the engagement holds, offers research when the material does not cover the request, marks the making steps as required, and gives each step a time measured on this ...

Its tests check: request words drop filler hashtags and artifact names; coverage is a word check stated as fact; an artifact asked for in a conversation is planned not started; research is off by default when the material covers the request; work started outside a conversation is not planned; expected time is the median of finished runs on this machine; start runs research first then the artifact and only once; a switched off research step is skipped and a required step cannot be; failed research stops the plan and says why; dismiss and recover; a topic the engagement does not hold is researched in a new engagement; material on the topic keeps the work in its engagement; the card offers only the choices the tool takes and applies them; a made up or missing engagement id becomes the focused engagement; the card shows what was asked for so it can be read before starting; a question is answered and never turned into work; a reply cannot claim a plan or started work that no tool returned; a hashtag whose tool was never called is pointed out once; the pages context note is never read as what the person asked for; a request that names a prototype is never planned as a research report; a making request that names its output in plain words points at its tool; a brand the person did not name falls back to the house brand; the local author document is tidied by code; a quote that differs only in typography is found in its source; a figure in the writers own voice is rewritten or its sentence removed; an infographic idea shows a checked quote that carries the figure; a competitive gap analysis always searches the web; a page is read as its words never its picture data; a document hashtag fixes the kind not only the tool.

### Test file `test_plan_card_honesty.py`

The test file `test_plan_card_honesty.py` holds 4 tests. The plan card says what the work is about and how long it takes (26 Nov). "Use the Retail data pack, YouTube and Reddit" is which sources to read, never the subject; "How teams use Reddit" is a subject and stays whole. A deep run's card estimated "about 15 min" from fast runs' timings when the deep ...

Its tests check: a sources clause is not the subject; sources named as content stay in the subject; a deep runs estimate comes from deep runs; a step that reused earlier work is not a timing.

### Test file `test_plan_reddit_and_audience.py`

The test file `test_plan_reddit_and_audience.py` holds 9 tests. Plan card fixes found on 26 Nov: a subreddit the work needs is collected as the card's first step (the WS-H9 skill trials: one card per turn left the report unplanned); the audience the person names is the audience, never the subject (the owner's 50-slide deck card said "Subject understood as: ...

Its tests check: a named subreddit the engagement lacks is the first step; no reddit step when the engagement holds the posts; the reddit step runs before the work; reddit query takes the subject words; the named audience is the audience not the subject; the period offered is the engagements own when the request names none; a stated slide count sets the deck estimate; a for clause after a comma is the audience; new deep research is fresh and its label is not the subject.

### Test file `test_poster_spread_fit.py`

The test file `test_poster_spread_fit.py` holds 5 tests. Two defects read on a detailed landscape poster (28 Nov 2026): one blog carried five of nine ideas, and a quotation box grew over its card's caption without making the card taller, so the fit step never ran. The picker now takes at most two ideas per source when others are on offer, and the fit ...

Its tests check: one source gives at most two ideas when others are on offer; a thin offer still fills the canvas; a named part keeps its first idea; the fit step is on every poster and checks overlap; every section reaches the canvas when splitting would crowd it.

### Test file `test_process_account.py`

The test file `test_process_account.py` holds 4 tests. How a piece of work was made, shown in the page (owner, 28 Nov 2026: "full transparency with each deep research stage and model handling each tool call and skill ... in the ui"). The account reads only the run's own records.

Its tests check: the account names every stage model call source route skill and choice; the page reads it and an unknown task is 404; the page has both disclosures; progress lines of one step show as one line.

### Test file `test_prototype_screens.py`

The test file `test_prototype_screens.py` holds 14 tests. Plan Part 8, P5: each prototype screen is screenshotted by the isolated renderer and looked at by the reviewer from another vendor; a screen the navigation cannot reach is a design check. No network: httpx.post is replaced.

Its tests check: screens are shot by the renderer and missing ones are named; renderer down means a source only review; the reviewer sees the screenshots; gemini request carries images; a script error is shown to the builder with the lines it points at; a line that ends inside a string is found without the browser; only the broken script lines are rewritten and put back in place; a run time error is repaired on the lines its message names; a quote mark inside a regular expression opens no string; an empty screen is sent to repair with the whole script when no line is named; a function whose brackets do not pair is named for the repair; an em dash written as a script escape is removed too; the kit makes any specification drawable; the kit page passes the prototype validator and design checks.

### Test file `test_reader_slots.py`

The test file `test_reader_slots.py` holds 2 tests. The browser reader's four slots are held by the client (26 Nov): eight callers queued inside the reader and the 60-second timeout ran out while they waited ("the browser reader did not answer", 29 papercuts). A paywall (402) is not sent to the browser.

Its tests check: no more than four renderings are in flight; a paywall is not sent to the browser.

### Test file `test_reading_while_running.py`

The test file `test_reading_while_running.py` holds 6 tests. Reading and asking while work runs (QA 25 Nov, E1 and E5).

Its tests check: page furniture is never a subject; a question goes ahead of the work in line; what a running task has read can be read and searched; the running step names the model answering now; the conversation model comes back when the studio goes quiet; a picture frees only the memory it needs.

### Test file `test_recordings_in_conversation.py`

The test file `test_recordings_in_conversation.py` holds 4 tests. An attached recording is a request of its conversation (owner, 25 Nov, E14 and E15): its transcript is tied to the conversation it was attached in, and a question about it is answered from the records in plain words, for any number of recordings. The transcript is never described as other work ...

Its tests check: an upload ties its transcript to the conversation it was attached in; a question about attached recordings is answered from their records; a failed transcript is explained in words a person can act on; the busy line names a running transcript by its recording.

### Test file `test_regression.py`

The test file `test_regression.py` holds 4 tests. The regression cases must fail on bad outputs, not only pass on good ones.

Its tests check: journey case fails on a fabricated quote and few stages; research case fails when the judge shares the authors vendor; media case rejects a file that is not media; an app with no outputs is not absorbed.

### Test file `test_regression_vendor.py`

The test file `test_regression_vendor.py` holds 1 tests. The regression check fails a report judged by the author's own publisher (harness WS-H19): it compared the judge with "anthropic", which never matches on this machine, so it could not fail.

Its tests check: a judge from the writers publisher fails.

### Test file `test_relevance_gate.py`

The test file `test_relevance_gate.py` holds 7 tests. One relevance test for everything research keeps (owner, 28 Nov: "even if the industry data pack is selected, the videos need to be relevant to the prompt request"; "analyze the relevance logic of HiC's research objectives"). The scores below were measured that day on this machine's embedding model ...

Its tests check: clear fits stay clear misses go and the band is judged; what the person picked is never judged or dropped; it fails open and says so; a verdict is asked once per subject and item; the run compares against the subject without its labels; the card offer judges titles in the band and leaves out what the judge does not pass; web results leave by meaning before the cap.

### Test file `test_request_governs.py`

The test file `test_request_governs.py` holds 8 tests. The request governs (QA 25 Nov, E9): the subject is never the brand, the audience or a setting word, for any brand, audience and subject; and what a request states in words sets the plan card's choices.

Its tests check: the subject is the same whatever the brand and the audience; the owners request keeps its subject and names its audience; a brand word that is the subject stays; setting words leave the subject and set the cards choices; with no engagement chosen work is filed in a new empty one; the subject picks the data packs not the audience; the goal of a routed output is its subject; a period and an audience named after an output are not the subject.

### Test file `test_requested_sources.py`

The test file `test_requested_sources.py` holds 11 tests. The sources the person asks for are the evidence (18 Nov owner failure). Asked three times for a deck on "the latest themes in social discourse on r/neu (reddit) about AI", the person got a deck of campus news: the finished Reddit listening was invisible to the deck, the deck's error sent the agent ...

Its tests check: requested reads the persons words and the agents declaration; a finished reddit listening is material for every builder; colliding ids from an older run are read apart; asking for reddit the engagement lacks names the tool and forbids a substitute; research numbers after every id in the engagement and reads the asked for posts; research asked for reddit without a listening reads the named subreddit itself; the deck is rewritten when it leaves out the asked for posts; a deck that still cites none of them is not shipped; a deck asked for reddit the engagement lacks fails with the tool to run; a deck from social listening alone no longer needs a research report; every evidence tool takes required sources and the brief keeps them.

### Test file `test_research_library_seed.py`

The test file `test_research_library_seed.py` holds 4 tests. Library pages in a research run (owner's rule, 27 Nov 2026): earlier Library data enters a run only when the person ticked it on the plan card. Nothing from the firm's imported library or the second brain joins on its own; the fresh web collection runs in full either way; a ticked page joins with ...

Its tests check: no library page joins a run unless the person ticked it; a ticked library page and the web results both join; only offered pages can be ticked and ticks reach the research brief; an empty library offers nothing without searching.

### Test file `test_research_reflection.py`

The test file `test_research_reflection.py` holds 2 tests. Research reflection (harness WS-H8): on a deep run, a success criterion no finding speaks to gets one more search at fast depth with its words, and the Analyst reads only the new sources; the new findings join the old.

Its tests check: uncovered criteria are found in code; one more round runs for the uncovered criterion.

### Test file `test_resident_window.py`

The test file `test_resident_window.py` holds 8 tests. The resident window (harness WS-H5, 26 Nov). A chat turn of 20,372 prompt tokens asked for a 64K window because the whole 16,000-token reply allowance was reserved on top; Ollama reloaded the pinned Qwen at 65,536 (18 s, part of it in system memory) and lost the prompt cache. Now a call stays in ...

Its tests check: a long conversation prompt stays in the resident window; only a reply that runs out of room is asked again at the larger window; a long report is read in parts with its outline; report parts lose nothing; a big tool result is cut to the room left and says so; an exact title names its engagement; a big result is trimmed by its structure and stays valid json; every chat asks ollama not to truncate.

### Test file `test_resumable_tasks.py`

The test file `test_resumable_tasks.py` holds 1 tests. Resumable tasks (harness WS-H16, 26 Nov): a research task interrupted after its Research step resumes at the Analyst with the collected sources read back, instead of failing with "interrupted by a restart". Other work is still marked failed. Fakes stand in for the specialists.

Its tests check: a research task resumes at the analyst.

### Test file `test_review_after_delivery.py`

The test file `test_review_after_delivery.py` holds 3 tests. The independent review after delivery (owner's choice 28 Nov 2026): a deep report reaches the person as soon as it is written and checked in code; the second model's review runs straight after, repairs once when it fails something, keeps the better version (the delivered one stays as report.v1.md) ...

Its tests check: a failed review is repaired and the delivered version kept aside; a passing review keeps the delivered report; a running review keeps the app busy.

### Test file `test_rework.py`

The test file `test_rework.py` holds 8 tests. One rework pass on finished work (harness WS-H7, 26 Nov): a seeded failure the rework fixes is repaired and the mark goes; one it cannot fix stays labelled with the earlier files restored; never a second rework; no deck text under 10 pt; stale verdicts scored again by the idle pass.

Its tests check: repeated slides are left out and the better version kept; a failure the rework cannot fix stays labelled and the files come back; never a second rework; other kinds and unfixable checks are not reworked; the scorecard runs the rework and the card says so; deck text never goes under 10 pt; stale verdicts are scored again once; the needs review list follows todays checks.

### Test file `test_router.py`

The test file `test_router.py` holds 3 tests. Routing in code (uplift plan WS-4): the misroutes of 19 to 23 Nov and the requests sent through the chat that week. Pure functions: no model is called.

Its tests check: requests route in code; a request whose arguments need judgement is left to the model; the agent still offers the hashtag readers.

### Test file `test_router_named_outputs.py`

The test file `test_router_named_outputs.py` holds 2 tests. Named outputs the 26 Nov routing comparison found the model misrouting are caught in code: a data table, a document (brief, memo, PRD, case study, gap analysis, roadmap, personas) and Reddit listening. A subject that only mentions those words is not an order.

Its tests check: named outputs are caught; questions and subjects are not orders.

### Test file `test_routing_examples.py`

The test file `test_routing_examples.py` holds 11 tests. Routing rules and the 250 few-shot examples (owner, 27 Nov 2026): every example names a real tool with arguments its schema accepts, none repeats a held-out evaluation case, the closest examples ride in the person's message for one turn without growing the stored conversation, and a web ask has a ...

Its tests check: two hundred seventy examples with unique ids and requests; every example calls a real tool with arguments its schema accepts; every pack named is a pack the research tool lists; no example repeats a held out case; rules and examples have no em dash; selection by words caps each tool and honours exclusions; the block names its origin and lists one line per example; with block copies the message and leaves the stored one alone; the system prompt carries the rules once; web search tool returns codes answer or says nothing was found; examples ride in the turn message but not in the stored conversation.

### Test file `test_schedparse.py`

The test file `test_schedparse.py` holds 6 tests. When schedules run, in the person's own time zone, and reading a schedule request in plain words (29 Nov 2026).

Its tests check: times are read in plain words; next runs follow the rule in local time; the sleep window wraps past midnight; requests in plain words; rules are described in plain words; every day of a list leaves the subject and reminders drop their lead word.

### Test file `test_schedule_channels_skills.py`

The test file `test_schedule_channels_skills.py` holds 8 tests. Offline tests: scheduled work, the channel webhook's signature and identity links, the skill gate.

Its tests check: schedule needs approval then fires once and advances first; schedule backs off then pauses itself; webhook signature; one person one conversation across channels; skill candidate never takes effect on write; skill lint rejects dropping required rules; promotion requires a passing held out evaluation; skill evaluation waits for spend approval.

### Test file `test_scheduled_work.py`

The test file `test_scheduled_work.py` holds 23 tests. Scheduled deep research that runs while you sleep (29 Nov 2026, plans/schedule-2026-11-29/SCHEDULE-PLAN.md): calendar rules in the person's time zone, runs as records with exit reasons, the resource governor, the sleep window, delta research, headless approvals, notices and the morning digest, the ...

Its tests check: a topic watch runs when due with its packs headless and only since the last good run; heavy work waits while the computer is busy and says why then gives up; a while i sleep run never starts outside the sleep window; one heavy scheduled run at a time; missed runs follow the catch up setting; an unattended run never waits on an approval; reminders and the morning digest; too little new evidence is nothing new not a failure; a run over its time is stopped; the idle pass runs every step even when one fails; the calibration check reads whole judge items; the governor names what is using the computer; the host probe is used only while fresh; the panel api; a schedule asked for in plain words is made by code; the model proposed schedule still needs approval and the legacy form still fires; the page has the panel the card and notices; a scheduled run is the full research pipeline that files everywhere; the runs themes reach the run record and the notice; the helper command carries the scripts full host path; the keep awake helpers report is read while fresh; theme titles treat names as names and never end mid phrase; a scheduled runs verdict names the checks that failed.

### Test file `test_second_brain.py`

The test file `test_second_brain.py` holds 4 tests. The second brain (plan Part 2): sources filed in IA Next Local's Library and read back as passage pointers, whole when they fit. (3 Dec) Nothing is sent to HiC: hic._call is replaced with one that fails the test if asked.

Its tests check: a long source is read whole; sources are filed once and read as library passages; over budget keeps the chunks that speak to the objective; new uploads count as unanalysed until the analysis has read them.

### Test file `test_self_improvement_wiring.py`

The test file `test_self_improvement_wiring.py` holds 4 tests. Self-improvement repaired (harness WS-H10, 26 Nov): in the local build a promoted skill version reaches the work it was written for (the local writer and the local journey map read their governed skills), report and journey failures improve those skills, and a candidate is never scored on the tasks ...

Its tests check: the local writer reads its promoted skill; the local journey map reads its promoted skill; local failures improve the skills the local build reads; a candidate is never scored on the tasks it was drafted from.

### Test file `test_session_persistence.py`

The test file `test_session_persistence.py` holds 3 tests. Sessions survive a restart (harness WS-H4, 26 Nov): after every turn the conversation's working state (messages with tool calls and result pointers, the compaction notes) is saved, and a restart restores it in full instead of the last 8,000 characters of what the person saw. A fake model stands in.

Its tests check: the working state comes back after a restart; the notes are merged in fixed sections; an overflow inside a turn is recovered once.

### Test file `test_skill_quality.py`

The test file `test_skill_quality.py` holds 5 tests. A skill's quality and the model it was judged on (harness WS-H9, from the Uber article: a skill quality score from evaluations and usage; skills compiled per model and checked again when the model changes).

Its tests check: quality counts use verdicts and flags a model change; a seed version has no score yet; a canary serves one call in three and is kept when no worse; a canary with more rejections is retired; a candidate must beat the noise band.

### Test file `test_skill_recheck.py`

The test file `test_skill_recheck.py` holds 10 tests. Skills re-checked on today's model (harness WS-H9, Uber: compile per model, re-check when the model changes): the active version is scored twice on the model its work runs on now and compared with the score it earned when judged; a drop beyond the noise band files a papercut and changes nothing; a ...

Its tests check: a drop on the new model files a papercut and keeps the version; a hold clears the recheck flag; a version never judged gets a baseline; the check pauses for the persons work; the recheck runs as a visible task; background checks are not the persons work and can be paused; the repeat run uses another seed; a table is scored by its own check alone; other prompt skills keep the prose rules; an evaluation from an older scorer becomes a new baseline.

### Test file `test_skins.py`

The test file `test_skins.py` holds 12 tests. Hallmark theme skins (3 Dec, owner: "selecting a theme doesn't at all dramatically change the deck appearance or any of the deliverables appearances ... Some themes just change font colors to something barely legible!").

Its tests check: every theme has a skin written only on its own tokens; every surface and every kind of text on it reads in every theme and brand; the stylesheet gives every role its treatment in resolved colours; a theme reaches the page through the kit and the brand page is untouched; a themed page embeds its theme faces; the composition names every form and puts each element on the surface it sits on; a themed page is drawn on the themes own ground with its faces; the decks mark follows the ground it is drawn on; a surface drops the page texture so its own fill shows; small text on a plain brand page reads from a darker token of the same brand; the powerpoint cover takes the page covers ground and its type reads; the deciem lockup reads on a dark theme cover.

### Test file `test_smalltalk_and_stories.py`

The test file `test_smalltalk_and_stories.py` holds 13 tests. Owner, 29 Nov: "how are you?" was shown twice with a literal </think>, took 18 s and 13,640 tokens; "today's top stories" took three model calls and showed text; "make the experience of those stories more engaging, visual, and with the media accompanying them"; personalization first ...

Its tests check: a leaked think tag and the draft before it are removed; a web only turn ends with the code answer without a rewrite call; a turn that asks for work after the search still takes its next step; small talk is recognized and requests are not; small talk answers from the standing context on a short prompt; small talk falls back to a code reply and never guesses a name; the person name comes only from what they said; describing running work is not an unbacked claim but claiming to start is; story cards carry their own pictures and put the persons stories first; a google news story gets its picture and publisher link from the same article; a storys picture is the one its page names; earlier web questions count as interests; the page draws story cards and small talk suggestions.

### Test file `test_social_parity.py`

The test file `test_social_parity.py` holds 4 tests. Social Analytics parity with the Social Research tool (enhancement plan Part 4 step 4): the person chooses the time window and order, the analysis keeps a topic map from HiC's topic model, every post is listed by sentiment and exported as CSV, and each run keeps its own files. No network: Reddit, ...

Its tests check: time window and sort reach reddit; analysis keeps a topic map a post browser and a csv; topic map is skipped without hic; posts csv route rebuilds for older runs.

### Test file `test_social_transcripts_prototype.py`

The test file `test_social_transcripts_prototype.py` holds 27 tests. Offline tests for the Social Analyst, transcript analysis and the Prototyper: no network, no model calls.

Its tests check: social quote check drops fabricated quotes; social analyze counts sentiment and escapes injected html; missing reddit credentials give a clear error and start nothing; reddit refusing the token is a clear error; collect numbers posts after existing sources and keeps top comments; over budget social analysis waits for spend approval; transcription model chooser picks the newest gpt transcribe; transcribe audio uses the chosen model and stores the text; uploads are capped numbered and deduplicated; analyze transcripts writes findings in the analyst shape; transcript task without uploads fails clearly; analyze uploads tool needs uploads and new uploads make a new task; prototype validator accepts a clean file; prototype validator rejects network reaches; prototype validator rejects a cut off file; prototype gets one correction then saves a clean file; prototype that fails twice fails the node and saves no page; prototype csp blocks the network and sandboxes the page; a failed prototype task can be retried with the same call; tool specs are strict and unknown tools are refused; brand kit carries the northeastern tokens and mark; design checks catch missing brand implementation text and repeated notices; a design review from another vendor drives one revision; prototype tool takes a brand and builds one product for many screens; journey maps and social analyses render in the requested brand; a build reply that crosses the budget is kept and nothing more is called; a broken build that spends the budget fails with a clear reason.

### Test file `test_sources_panel.py`

The test file `test_sources_panel.py` holds 8 tests. The Sources panel (enhancement plan Part 6 N1, C1, C2): every source is listed with its origin and its guide, which is made on add; a citation opens the exact passage; the checked sources scope answers and work. No network: hic._call is replaced.

Its tests check: overview lists every source with origin and guide state; guide is made from the sources own text and kept; a failed guide says so; passage by pointer comes from the chunks kept here; passage refuses a pointer from another engagement; passage by source lists its verified quotes; selection scopes work and names what is switched off; recall reads only the engagement in view.

### Test file `test_sources_panel_review.py`

The test file `test_sources_panel_review.py` holds 4 tests. The Sources panel shows what an engagement really reads (2026-11-19 review): Reddit listening appears as one grouped row instead of "No sources yet", a page stored under its bare domain gets a readable title from its address, a page collected twice says which source it repeats, and older work ...

Its tests check: reddit listening is one grouped row with its window and page; a domain only title reads from the address and a repeated page names its twin; each chat names the engagements it worked in; older work without a check record answers without an error.

### Test file `test_spoken_quotes_are_clean.py`

The test file `test_spoken_quotes_are_clean.py` holds 17 tests. A quote from a recording is a clean, complete sentence the person said, word for word, or it is not shown.

Its tests check: speech is recognised and a clean sentence is chosen from it; a deck shows a clean sentence from a transcript or no quote; a written source keeps its quote as it is; the rule as read on real interviews; a transcript is recognised as the builders hold it; a deck from recordings is handed the sentences it may quote; a slide that says the same thing in other words is dropped; a quote sits on the slide whose point it makes and recordings take turns; titles are sentence case through their hyphens; a quote slide takes the best clean sentence before its quote is given up; a figure of speech in a title is a title problem; a spoken quote is placed by meaning and never says who the speaker is; the writers own clean quote is kept unless another is clearly on the point; titles lose mid sentence capitals and names keep theirs; summarize as a verb is not meta narration; a source id never appears in the words a reader sees; a posters quote from a recording is a clean sentence or absent.

### Test file `test_step_timeline.py`

The test file `test_step_timeline.py` holds 1 tests. Where a task's time went (harness WS-H18, 26 Nov): each line a step says closes the one before with its seconds, the step's last line closes when it finishes, lines under a second are not recorded, and the totals per step come back from /api/tasks/{id}/timeline. A deep research run took 58 minutes ...

Its tests check: a steps lines are timed in order.

### Test file `test_streaming_chat.py`

The test file `test_streaming_chat.py` holds 4 tests. Streaming chat answers (26 Nov): the reply so far is kept per conversation and served at /live; a file question streams only its opening summary, never the quoted points before they are checked; the finished reply clears it.

Its tests check: a plain reply streams as written and structured output does not; a file question streams only its summary; the stream reaches the callback while the model writes; the live endpoint serves the text so far.

### Test file `test_studio_outputs.py`

The test file `test_studio_outputs.py` holds 14 tests. Plan Part 6 studio outputs: diagrams and infographics (S8, S4), data tables (S7) and audio overviews (S1), each built from the engagement's manifest chunks with every label, cell and spoken line checked against its passage. No network: the second brain, the model and the renderer are replaced (HiC ...

Its tests check: a mind map is drawn in ia next frame from checked labels only; an infographic poster is composed here with counted bars; a stat tile keeps only a figure inside its checked quote; numbers in labels must come from the passage; diagram tool is non strict and checks its fields; a data table keeps named entities and checked cells; an audio script is checked and the voices wait for approval; speech turns respect hics limits; studio tools are registered and non strict; typographic quotes still match their passage; a mind map below the bar says why and merging fills it; an illustrated canvas groups ideas gives each a picture and keeps text as text; a local audio turn speaks its checked quote after its own words and names the source; a video overview is the voices over the slides and says what is missing.

### Test file `test_subagents.py`

The test file `test_subagents.py` holds 3 tests. Sub-agents and the turn's own plan (harness WS-H14): a worker gets the parent's tools minus every outward or lasting action and minus delegation, returns a bounded summary, and cannot run a tool it was not given; update_plan's plan is shown back before each step. A fake model stands in.

Its tests check: a worker gets only read only tools; the summary is bounded and a tool it was not given is refused; the turns plan is shown back before each step.

### Test file `test_subject_criteria.py`

The test file `test_subject_criteria.py` holds 4 tests. Success criteria about form never drive the reflection round or the judge (timed run 28 Nov 2026: "Every finding is quoted verbatim and cited to a source" and "Shopper quotes are real, verbatim and attributed" sent the reflection round searching the web for 5.8 minutes and failed a draft into a ...

Its tests check: form criteria are dropped and subject criteria kept; the judge checklist keeps only subject criteria; the reflection round never searches for a form rule; report as a verb does not split a request into two plans.

### Test file `test_system_guide.py`

The test file `test_system_guide.py` holds 40 tests. The system guide: IA Next Local's own documentation, filed in its Library, answered from in chat, and usable by every native output (owner's goal, 30 Nov 2026).

Its tests check: chapters are filed once as sources and library references and only changes are replaced; research never reuses the guide; only questions about the system itself take the route; sections are found by words and the answer drops a number no section states; the agent answers from the guide points work at its engagement and respects the switch; the guide is kept fresh shown and downloadable; reference chapters are generated from the running code; the written chapters follow the house rules; the ia documentation set replaced the system guide; a beginner gets the plain words summary and a broad question gets the opening chapter; many long files are read in windows the local model can hold objective first; each new output reads the guide again for its own subject; what a broad output covers comes from the chapters that exist; a broad request reads the opening of every file in any engagement; a coverage list is not a request for a kind of source; the guide is a default in every engagement and session; every part of the code is named in a written chapter; any deck request can name its tone and voice; a slide gets a screenshot of its own topic or none; a product name keeps its capitals in slide titles; a product walkthrough reads as a product page with no so what band; a plain words question about the system is answered from the guide in plain words; a library pages guide is written from its own text and nothing goes to hic; the walkthrough is laid out from the approved story in any brand; the default walkthrough voice is not read as a voice the person asked for; any deck can be laid out in the abstract style when it is picked; abstract decks have no rail and no two illustrations ask for the same object; one picture of a finished deck can be made again from an edited request; every picture of an ordinary deck is a line illustration with people drawn small; a deck picture is looked at and drawn again when a person is drawn wrong; a deck picture shows a place with nobody in it unless its subject names a person; a question that crosses parts finds its answer and is answered warmly; a question that names the system is answered from the guide and no answer is never a cited point; the system is recognised by every name a person gives it; a request to make something about the system by name works from the guide; a sound quote with a miscopied passage id is bound to the passage that holds it; brand audience and this engagement are never the subject the card checks; the owners deck request keeps its audience default style and files; a long request keeps its end where files only is said; a deliverable with pictures asks the host to start the picture engine.

### Test file `test_targeted_repair.py`

The test file `test_targeted_repair.py` holds 2 tests. A repair rewrites only the sections a reviewer's point names (harness WS-H7, 26 Nov). A deep run rewrote all seven sections, with two model reloads, to fix two or three sentences: 5.5 minutes. A point that names no section (about the whole report) still writes the whole report again, as before. A ...

Its tests check: only the named section is written again; a point about the whole report writes it all again.

### Test file `test_teams.py`

The test file `test_teams.py` holds 8 tests. Offline tests for the Teams channel: token verification with a local key pair, one conversation per Teams user, replies routed back to the right conversation, and the bridge off without credentials.

Its tests check: valid token passes and wrong audience or issuer fails; bridge is off without credentials; one teams user one conversation and reply goes back to them; non message activities never reach the agent; service url allowlist protects the bot token; reply refuses an untrusted service url; token must carry the activitys service url and a teams endorsed key; errors never echo internal detail into the chat.

### Test file `test_trace_spine.py`

The test file `test_trace_spine.py` holds 2 tests. The trace spine (harness WS-H3, 26 Nov): one id per conversation turn ties the turn's events, model calls, the tasks it starts and its transcript together, so a turn can be read end to end. A fake model stands in.

Its tests check: a turn leaves a transcript and its events carry the trace; a task started in a turn carries its trace into its stages.

### Test file `test_trajectory.py`

The test file `test_trajectory.py` holds 1 tests. Trajectory grading (harness WS-H15, Uber): recorded turns graded in code on the right tools in the right order.

Its tests check: each rule is graded.

### Test file `test_unified_reddit.py`

The test file `test_unified_reddit.py` holds 11 tests. The unified Reddit approach (2026-11-18): Social Research runs the one canonical analysis, and IA Next's Social Analyst, the agent's answers and every deck read that run, so all three show the same themes, counts and sentiment. Before: the same question gave a year of posts in IA Next, four ...

Its tests check: the period is exact when given and counted back otherwise; a matching finished run is reused and a new one is polled to the end; a failed or themeless run is reported so the local analyst takes over; the social task adopts the shared run with no model call; a deck from the shared run carries the same themes in order; without social research the local collector keeps the exact period; the agent reads what a listening actually covers; the tool takes the period and says it reads the shared run; posts collected across subreddits get social researchs method; an old listening page says it is not the shared method; deck words follow the weighted verdict and mark contested themes.

### Test file `test_uplift.py`

The test file `test_uplift.py` holds 24 tests. The uplift plan of 23 Nov 2026 (plans/modernization-uplift-plan-2026-11-23.md), workstream by workstream.

Its tests check: each call records prompt reuse and model loads; deep health names what is down and what it disables; the scorecard catches the defects the owner found; a clean task passes and an unreachable renderer is not a failure; a deck under ten points or with repeated slides needs review; a failed hard check marks the task needs review; each model keeps one context so it is not reloaded; every step of a task shares one byte identical head; a call inside a step streams and reports its progress; repeated failures become a gated proposal or an attention item; recall answers from the engagement when the library has nothing; recall expands a broad question and reranks; coverage counts filed pages still waiting for a vector; an audio transcript is kept as timestamped paragraphs; a full builder call stays on the model floor; a prompt the server finds too long is sent again at the step that holds it; a long conversation is compacted and keeps its last six turns; a turns tool results become one line and a file; finished work is remembered with its checks and verdict; learned entries no recall used for sixty days move to the archive; a step opened with start node shows the tokens written; a slide standfirst is whole or left out never cut; a task scored clean after a fix loses its needs review mark; each step of a shaped document is counted against its task.

### Test file `test_video_offer_relevance.py`

The test file `test_video_offer_relevance.py` holds 8 tests. Owner, 28 Nov: a deck "from this engagement" with "No data pack" chosen offered five pack-channel videos (a rocket club, a donor gala) for "trends in incoming student usage of AI", and "even if the industry data pack is selected, the videos need to be relevant to the prompt request".

Its tests check: only videos that fit the subject are kept best first; without the embedding model a title needs two of the subjects words; a packs own channel is held to the same test as a search; the offer searches the subject not the words that ordered the deck; the card keeps its data pack choice at start; the offer follows the research switch and the cards choices; a card without a research step never searches youtube; the page asks for a new offer when the card changes.

### Test file `test_videotranscript.py`

The test file `test_videotranscript.py` holds 10 tests. Video transcription (owner 22 Nov: YouTube links and uploaded videos, the local equivalent of the standalone tool's Whisper, chunked into the second brain with manifest pointers, transcripts to download).

Its tests check: youtube links of every shape are recognised; times are written for people and for subtitles; segments become minute paragraphs broken at sentences; each manifest chunk gets the times it covers and a link to that moment; the transcript files and the page with its download links; the chat tool needs a link and the weights; the agent offers the tool and a hashtag names it; a source keeps its address and attribution; a link with a question mark does not make a request a question; word timings become subtitle lines cut at sentences.

### Test file `test_web_answers_kept.py`

The test file `test_web_answers_kept.py` holds 6 tests. Web answers kept (owner, 28 Nov 2026): the pages behind a web answer are read, stored, cut into Library passages, listed with the engagement's sources, noted in its memory, and found again when chat recalls the subject.

Its tests check: a web answers pages are filed indexed listed and noted; with no engagement in focus the pages go to web answers; chat recall finds a kept web answer; a reply that corrects itself shows only the correction; this weeks leaves no stray letter in the topic; recall returns the note of an earlier web answer.

### Test file `test_web_then_deep.py`

The test file `test_web_then_deep.py` holds 5 tests. A data pack and Web search selected together (owner, 29 Nov: "what happens when both a data pack and web search are selected with a user query? It seems the web tool was prioritized. Maybe the web results should show first, then the deep research should begin? Everything should get ...

Its tests check: research words start deep research and lookups do not; with a pack the web answer is followed by deep research built on its pages; a card already started is left as it is; a lookup with a pack gets a one tap offer and no pack changes nothing; the turn shows the web answer then the research card.

### Test file `test_web_toggle.py`

The test file `test_web_toggle.py` holds 5 tests. The composer's Web search toggle (owner, 27 Nov 2026): when it is on, a question or lookup is answered from live web results even when its wording names no web search; a request to make something still goes to its own tool. The wording route ("search the web", "latest news") works with the toggle ...

Its tests check: allowed is any question that asks for no deliverable; with the toggle on a plain question is answered from the web; with the toggle on a request to make something still goes to the model; the endpoint passes the toggle to the agent; the page has the toggle and sends it.

### Test file `test_websources.py`

The test file `test_websources.py` holds 8 tests. Web search that stays up (owner, 28 Nov 2026): provider health with cooldowns, engines skipped while they cool down, a cache, the keyless sources (Wiby, Hacker News, Internet Archive, DuckDuckGo Instant Answer, Reddit site-wide), the key slots, and web answers the model cannot rewrite. Nothing ...

Its tests check: a refusal cools a provider down and it comes back; the search service asks only engines that are not cooling down; keyless sources parse into one shape and are cached; reddit is searched site wide through the apps own access; a reddit thread in a web answer is read with its top comments; key slots are off until a key exists and read their api when it does; a web answer is the one code built not the models rewrite; brave calls are spaced to its one a second plan.

### Test file `test_whole_pack_and_citations.py`

The test file `test_whole_pack_and_citations.py` holds 4 tests. Deep research reads the whole pack; every finished page names publication, date and address (QA 25 Nov, E2).

Its tests check: every source of the pack is asked for ten items per question; the index is searched with every question; a sources row gains publication date and address once; an undated source says so.

### Test file `test_wikipedia.py`

The test file `test_wikipedia.py` holds 2 tests. Wikipedia through the MediaWiki API (owner, 28 Nov 2026: "include the wikipedia api free"): free, keyless, cached and paced; a lookup in chat reads it beside the open web. No network: the API's answer is canned.

Its tests check: search returns articles best first with their opening paragraphs; a lookup reads wikipedia beside the web.

### Test file `test_work_status_in_plain_words.py`

The test file `test_work_status_in_plain_words.py` holds 6 tests. E14 for every kind of work (owner's goal, 26 Nov): a question about running, finished or failed work is answered about that work, in plain words, from its records; a failure never shows a parser's, a server's or a setting's own words.

Its tests check: status questions are told apart from orders and from questions about the world; a failure is said in words a person can act on; a question about the engagements work is answered from its records; finished work of one kind is one sentence with its subjects; running work is described where it stands and a repeat request is not called in the way; a status question never calls a model.

### Test file `test_worlds.py`

The test file `test_worlds.py` holds 6 tests. The picture styles a deliverable can be drawn in (worlds.py, 2 Dec 2026).

Its tests check: the default world is the line illustration word for word; another world changes the request and keeps the guards; every world can be hand picked and approval only orders them; the deal is the same every time; the plan card offers the picture style and no picture draws none; a picked style holds for the engagement.

### Test file `test_youtube.py`

The test file `test_youtube.py` holds 11 tests. YouTube in deep research (26 Nov): a video is read as its transcript (published captions, else Whisper on this machine when there is time), found by search inside the run's period, kept by research runs, and stored in the Library as a Video whose passages open the video at the minute they cover. ...

Its tests check: a video is read from its published captions; a short video without captions is transcribed on this machine; a long video without captions is not transcribed inside a run; the page reader reads a youtube address as its transcript; search keeps videos inside the period that have a transcript; youtube in the request is a requested source; web search keeps youtube videos but not the rest of youtube; a research run keeps youtube videos as transcripts; every selected pack searches youtube in its industry; youtube page reads pause when youtube asks to sign in; a refusal from youtube pauses every youtube read.

## Plans and build records in `plans/`

The `plans/` folder holds one folder or file per piece of dated work. Each records the research read, the plan chosen and a build log with what was measured.

- `plans/decisions-2026-11-27/`: holds `DECISIONS.md`, `INSTRUCTIONS-CHECK.md`, `LOCAL-PACKS-AUDIT.json`, `NOTEBOOK-STAGING.md`, `PACK-AUDIT.md`, `our-poster.png`.
- `plans/field-test-2026-11-23/`: holds `PROGRESS.md`, `ia-next-local-field-test.html`.
- `plans/hallmark-2026-12-03/`: holds `composer-check.md`, `theme-audit-matrix.md`.
- `plans/hallmark-gallery-2026-12-02/`: holds `index.html`.
- `plans/harness-2026-11-26/`: holds `HARNESS-MODERNIZATION.md`.
- `plans/hic-embedder-on-ollama-plan-2026-11-23.md`
- `plans/impeccable-visual-worlds-plan-2026-12-02.md`
- `plans/memory-2026-11-29/`: holds `MEMORY-PLAN.md`, `live_check_step2.py`, `live_check_step3.py`, `live_check_step4.py`.
- `plans/modernization-uplift-plan-2026-11-23.md`
- `plans/qa-2026-11-25/`: holds `ENHANCEMENTS-NEEDED.md`, `ENHANCEMENTS-PLAN.md`, `LIBRARY-MIGRATION.md`, `PACK-SOURCES.md`, `PACK-SUBREDDITS.md`.
- `plans/relevance-2026-11-28/`: holds `RELEVANCE.md`.
- `plans/schedule-2026-11-29/`: holds `SCHEDULE-PLAN.md`, `fix_live_run.py`.

## Records in `bakeoffs/`

The `bakeoffs/` folder holds: `analysis-2026-11-11.json`, `runs`, `seats-2026-11-11.json`, `summary-3runs-2026-11-11.json`.

## Records in `regression/`

The `regression/` folder holds: `report-2026-11-11-run2.json`, `report-2026-11-11.json`.

## Records in `workflows/`

The `workflows/` folder holds: `image.api.json`, `video.api.json`.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| Native test venv | `D:/IA-Next-Runtimes/ia-next-native/venv` | `plans/field-test-2026-11-23/rig/test.ps1` | The Python the tests run in by default |
| Test image | `ia-next-local:0.1` | `plans/field-test-2026-11-23/rig/test.ps1` | The image the tests run in with `-Docker` |
| Tests in the suite | 1238 test functions in the files above | `tests/` | What is checked before a change ships |

## Known limits and failure handling

- The native rig exits with pytest's code; read the output for FAILED either way.
- `test_lanes.py::test_two_writer_jobs_share_the_studio_and_a_third_waits` times threads and can fail under a full native run on a busy machine; it passes run alone.
- This chapter repeats what each file says about itself. A file with no description is listed by name only.
- Tests marked for the paid build are skipped in this build.

## Questions this chapter answers

- How do I run the tests? With `powershell -NoProfile -File plans/field-test-2026-11-23/rig/test.ps1 tests`, from the `ia-next-local` folder.
- Do the tests call a model? No. They run offline, with model calls replaced by stand-ins.
- How many tests are there? 1238 test functions across the files listed above.
- Which script starts everything? `start_all.ps1` starts Ollama, the picture engine and the containers.
- Which script pulls the models? `pull_models.ps1`.
- Which scripts let scheduled runs see the graphics card? `gpu_probe.ps1`, `keep_awake_for_schedules.ps1` and `register_schedule_helpers.ps1`.
- Which script keeps the guide's Recent changes chapter current? `update_recent_changes.sh`, installed as git hooks by `install_guide_hook.sh`.
- Where are the build logs? In `LOCAL.md` and in the dated folders under `plans/`.
- What is a bake-off? A recorded comparison of models for one job, kept in `bakeoffs/` and made by the `bakeoff_*.py` scripts.
