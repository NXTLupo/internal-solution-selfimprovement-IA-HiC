# Recursive self-improvement: scorecards, repairs, lessons, governed skills, tests and canaries

## In plain words

IA Next Local checks every piece of work it finishes with a list of tests written in code, and it saves the result as a scorecard. When the report writer puts a number in its own sentence, code moves that number into the source's own words, and the system keeps the before and after as a worked example. The writer is shown those examples on later reports, and the system counts whether the mistake happens less often. If the examples do not help, the system drafts new instructions for the writer, tests them on past reports while the person is asleep or away, and then tries them on one report in three. A new version is kept only when its reports are no worse than the old version's. The person can undo a repair, switch a lesson off, stop a trial and roll back a version.

## Where this lives

| File | What it does |
|---|---|
| `ia_next/scorecard.py` | Scores every finished task with named checks in code, writes `scorecard.json`, marks a task "Needs review", and scores old work again when the checks change (`rescore_stale`). |
| `ia_next/rework.py` | One repair pass in code for a deck that failed a hard check (repeated slide titles, small PowerPoint text). |
| `ia_next/improve.py` | Groups failures from scorecards, rejections, failed tasks and slow tasks. Drafts new instructions for a governed skill, or records an attention item when only a code change can fix the failure. |
| `ia_next/skills.py` | The governed skills: `REGISTRY`, versions in the `skill_versions` table, lint, `propose`, the held-out test (`evaluate`, `_evaluate_replay`), canaries, `review_canaries`, `auto_step`, `rollback`, `stop`, `changes`, quality and re-checks. |
| `ia_next/lessons.py` | Worked examples from repairs, shown to the writer, measured against a baseline, kept or retired, and escalated to a new instruction draft. |
| `ia_next/figurefix.py` | The repair in code that moves a figure into its source's own words. Runs after the writer, on the idle pass (`idle_repair`) and on request. |
| `ia_next/verify.py` | The checks in code on a text (`deterministic`), the judge model, and the judge's calibration (`judge_calibration`, `judge_vs_code`, `planted_defects`, `check_calibration`). |
| `ia_next/schedule.py` | The background loop, `idle_pass` and `_idle_steps` (the 14 steps of idle work), notices. |
| `ia_next/governor.py` | Decides whether the computer is free for heavy background work (`check`, `person_active`, `host_probe`). |
| `ia_next/providers.py` | `YIELD_IF` and `Yielded`: how a background model call stops when the person writes. `seed_as` for the noise band. |
| `ia_next/dreaming.py` | A background review of recent conversations that proposes memory notes, each on an approval card. |
| `ia_next/papercuts.py` | A table of friction reports, grouped and counted. The loop files one when a skill's score drops or the judge disagrees with the code. |
| `ia_next/regression.py` | Checks in code on every finished output, per kind of work. No model call. |
| `ia_next/harnessreport.py` | One report over a period: how turns ended, model loads, learning events, skill quality, judge calibration. |
| `ia_next/agentskills.py` | The agent-facing skill packages (lint, trials, graduation, usage metrics). It holds no re-check code; re-checks live in `skills.py`. |
| `ia_next/app.py` | The routes: feedback, repair, undo, lessons, skill changes, rollback, stop, re-check, calibration, harness report. |
| `web/app.js` | The verdict buttons on a task card, the repair row (`repairEl`), and the "Learning on its own" panel (`learningEl`, `instructionRows`). |
| `scripts/judge_fault_injection.py` | Plants known defects in finished reports and asks the judge again. Writes `data/judge_faults.json`. |

## The whole path of one flagged defect, in order

This section follows one defect from the moment it is flagged to the moment new instructions are kept or retired. The example is the one the code handles end to end today: a figure the report writer states in its own words (the rule named `naked-number` in `verify.deterministic`).

1. **Flagged.** The writer finishes a draft. `verify.deterministic(draft, sources)` runs in code and returns a finding for each line that holds a figure outside a quoted source passage. This first list is saved as `first_draft.deterministic_findings` in `verification.json`. It is the writer's own draft, before any repair.
2. **Repaired.** `figurefix.in_run` replaces each such sentence with the source's own sentence, shown as a quote under the paragraph. No model is called. The repair is kept only when the checks then find fewer problems and no new kind of problem.
3. **Lesson.** Each repaired sentence is saved by `lessons.record` as a worked example in the `lesson_examples` table. The first example for a rule starts a lesson and sets its baseline: the mean number of flags in the first drafts of the last 5 reports.
4. **Scored.** When the task is marked done, `scorecard.run` scores it. The check `figures_in_quotes` fails if any `naked-number` finding is still open. The scorecard event records it.
5. **Grouped.** After every 10 scored tasks, `improve.run` groups failures. `figures_in_quotes` is in `improve.LEARNED_FROM_REPAIRS`, so the improvement loop does not draft instructions for it directly. It leaves it to the lesson.
6. **Measured.** The writer is shown the lesson on every later report (`lessons.writer_lines`). After 3 reports written with the lesson (`lessons.MIN_REPORTS`), the idle pass runs `lessons.evaluate`. If the mean number of flags per first draft fell below the baseline, the lesson is kept. If not, it is retired.
7. **Instructions drafted.** A retired lesson calls `lessons.escalate`. The artifact model drafts a revised version of the writer's instructions (`improve.draft`). `skills.propose` lints it and stores it as a candidate. Nothing changes yet.
8. **Tested.** The idle pass runs `skills.auto_step`. When the computer is free, and the person is inside the sleep window or has been away 45 minutes, it tests the candidate on 3 past reports. The current version writes each report twice and the candidate once. The candidate passes only if it is never worse on a case and better on average by more than the difference between the two runs of the current version.
9. **Canary.** A candidate that passes becomes a canary: a version on trial. It writes one report in three. After 3 finished tasks, `skills.review_canaries` compares its work with the work of the version in use over the same period.
10. **Kept or retired.** If the canary's work is no worse, it becomes the active version and the old one is retired. Otherwise the canary is retired. The person gets a notice either way.

The person can step in at several points. See "What the person can undo" below.

## How every finished task is scored: the scorecard

The scorecard is a list of named checks that code runs on every finished task. `scorecard.score(task)` returns `{checks, judge, hard_failed, checked_at, version}`. Each check is `{name, passed, hard, detail}`. The judge model's score is one more row on the card. It never decides the verdict.

### What triggers a scorecard

- `store.update_task` starts `scorecard.run` in a background thread when a task's status becomes `done`. The switch is `store.SCORE_ON_DONE` (environment variable `IA_NEXT_SCORE_ON_DONE`, on by default).
- `studio.review_later` runs it again after a report's second-model review.
- `figurefix.repair_task` runs it again after a repair changes a report.
- `POST /api/tasks/{tid}/score` runs it on request.
- `scorecard.rescore_stale` runs it on the idle pass for old cards (see below).

### The checks

A hard check is one in `scorecard.HARD`. A failed hard check marks the task "Needs review". Every other check is soft: it is reported and it feeds the improvement loop, but it does not mark the task.

| Check | Hard | Applies to | What code looks at |
|---|---|---|---|
| `page_well_formed` | yes | any HTML result | No control characters in the page. |
| `footnotes_close` | yes | any HTML result with footnotes | The count of `<sup` equals the count of `</sup>`. |
| `no_empty_blocks` | no | any HTML result | No empty `<p>` or `<td>`. |
| `no_cut_sentences` | yes | work with `slides.html` | No text that ends on an ellipsis. An ellipsis followed by more words is the source's own and is allowed. |
| `slides_fit` | yes | work with `slides.html` | The renderer's `/fit` measurements: no overflow, no text in the footer, nothing wider than its box. If the renderer cannot be reached, the row is recorded as soft and passed with the detail "not measured". |
| `slide_text_size` | yes | work with `slides.html` | No text under `SLIDE_MIN_PX = 20` pixels on the 1920 stage, which is 10 points in PowerPoint. |
| `repeated_titles` | no | work with `slides.html` | Titles used on more than one slide. A table that continues across slides repeats its title on purpose. |
| `no_repeated_slides` | yes | decks | No repeated slide title in `deck.json`. Titles that start with "sources" are excluded. |
| `pptx_text_size` | yes | decks with `deck.pptx` | No text run under `PPTX_MIN_PT = 10.0`. A shape named "Brand lockup" is skipped. |
| `quotes_in_sources` | yes | work with `verification.json` or `journey.json` | No finding with the rule `quote-not-in-source`. For a journey map the row passes and reports how many quotes were verified and how many were removed before writing. |
| `figures_in_quotes` | no | work with `verification.json` | No finding with the rule `naked-number`. Added 29 Nov, which raised `VERSION` to 3. |
| `sources_current` | yes | all kinds except `video_transcript` | The share of collected sources inside the period the request implied, against `currency.RESEARCH_BAR`, or 100 percent when the period is strict. |
| `no_internal_text` | yes | all kinds except `video_transcript` | Nothing the reader sees is a file pointer, a raw data structure, an internal id or a model file name. |
| `source_quality` | no | reports, themes, decks, artifacts, journey maps, audio | At least 60 percent of graded sources are good and at most 2 are weak. Needs 4 graded sources. |
| `packs_used` | no | same kinds | Every data pack the person selected has at least one source kept. |
| `population_scope` | no | same kinds | Findings about neighbouring groups are at most a third of all findings (and at least 2 are allowed). |
| `source_spread` | no | same kinds, 8 or more findings | The most used source carries at most 40 percent of findings, and at least 4 sources are used. |
| `transcript_files` | yes | `video_transcript` | TXT, Markdown, SRT, VTT and JSON files are all present. |
| `subtitle_lines` | no | `video_transcript` | No subtitle line longer than `CUE_MAX_SECONDS = 8.0`. |

For slides, the scorecard does not score the copy saved at generation. It lays the slides out again from the saved data with today's template (`exporter.relayout`) and scores that, so a template fix reaches finished work.

### What `scorecard.run` does after scoring

1. If a hard check failed, it calls `rework.run` once (see the next section).
2. It writes `scorecard.json` beside the task's result file.
3. It records a `scorecard` event with `hard_failed`, `soft_failed`, `passed`, `checks` and `judge`.
4. It edits the task summary. A failed hard check puts "Needs review (check names)." at the front. If a later scoring passes every hard check, the mark is removed. If the list of failing checks changed, the mark is rewritten to match.
5. If a rework fixed something, it adds "Repaired after the checks: ..." to the summary.
6. It writes the task's one line in episodic memory (`memory.episode`).
7. It calls `improve.maybe_run()`.

`scorecard.run` never raises. Any error returns `None`.

### What the person sees on the task card

`web/app.js` reads the scorecard and shows a "Needs review" pill when a hard check failed. A details block lists every check as Passed, Failed (hard) or Check (soft), with its detail. The judge's score appears as "Reviewer model: 0.80 (one opinion; the checks above decide)".

### How old cards are scored again: `rescore_stale`

`scorecard.VERSION` is raised whenever a check changes. It is 3 today. On the idle pass, `rescore_stale` looks at the newest 400 finished tasks. It scores again any task whose saved scorecard has a failed hard check and an older version, at most `RESCORE_PER_PASS = 6` per pass, newest first. It records a `scorecards_refreshed` event with the task ids. A card that passed under an older version is not scored again by this step.

## How a deck is repaired once after its scorecard: rework

`rework.py` is the one repair pass that follows a failed hard check. It makes no model call. It applies only to a task of kind `deck` that has a `deck.json`, and only to the failures in `DECK_FIXABLE = {"no_repeated_slides", "pptx_text_size"}`.

1. It copies `deck.json`, `deck.pptx` and `deck.html` to a `.rework-backup` folder.
2. For `no_repeated_slides`, `unrepeat` leaves out any slide whose title repeats an earlier one (source tables excepted). The previous slides are kept as `deck.v<N>.json`.
3. `deckstudio.rerender` writes the PowerPoint and preview again from the saved slides with today's template.
4. The task is scored again. The repaired version is kept only if it has fewer failed hard checks. Otherwise the backup is copied back.
5. The record goes into `scorecard.json` under `rework` and into a `rework_done` event.

A task is reworked at most once. A failure the rework does not fix stays labelled "Needs review".

## How a figure in the writer's own words is repaired: figurefix

`figurefix.py` enforces one rule: a number reaches the reader only inside a verbatim quote with its source. It works sentence by sentence, in code, with no model call. It applies to tasks of kind `research_report` (`figurefix.KINDS`).

### What the repair does to one paragraph

`repair_markdown(md, sources)` walks the report line by line. It skips headings, quotes, tables, source list lines and everything after the "Sources" heading. For each sentence that states a figure (`_figures`, the same reading as the `naked-number` rule, including figures spelled out in words):

- **A count that only names a group.** "The entire cohort of 78 participants" becomes "the entire cohort of participants" (`_group_count_free`). No quote is needed.
- **A figure a source sentence carries.** `_carriers` looks for one or two source sentences that hold every figure in the sentence. It tries the sources the paragraph cites first, then any source the run read. The source sentence must be about the same subject (`_same_subject`): it must share at least `MIN_SHARED = 2` content words, cover at least 20 percent of the sentence's words for a cited source (`CITED_OVERLAP`) or 35 percent for an uncited one (`UNCITED_OVERLAP`), and name an entity the sentence names. The quote must be 40 to 320 characters (`QUOTE_MIN`, `QUOTE_MAX`) and at least 6 words. The writer's sentence is removed and the quote is placed under the paragraph with who reported it and its `[S#]`.
- **A figure no source holds.** The sentence is removed when its paragraph keeps another sentence.
- **Everything else.** The sentence stays and is counted as open for review.

A source the paragraph did not cite joins the Sources list. The whole result is kept only when `_better(after, before)` is true: fewer findings in total and no rule found more often than before. Otherwise the report comes back unchanged and the report record says `rejected`.

### The three places the repair runs

| Where | Function | When |
|---|---|---|
| Right after the writer | `figurefix.in_run` | Inside the research run in `studio.py`, on the first draft and on any rewritten draft. |
| On the idle pass | `figurefix.idle_repair` | The idle step named "report repairs". It looks at up to `IDLE_PER_PASS = 4` finished reports per pass, newest first of the last 200. |
| On request | `figurefix.repair_task(tid, by="person")` | The "Fix these points" button, through `POST /api/tasks/{tid}/repair`. |

### How the idle repair knows what it already looked at: `FIX_VERSION`

`figurefix.FIX_VERSION` is 2. Every report the repair has looked at gets `figure_fix_version` in its `verification.json`. `idle_repair` skips a report whose saved version is 2 or higher, and it skips a report the person undid (`undone`). Raising `FIX_VERSION` makes the idle pass look at every finished report again.

### What `repair_task` stores and shows

When the repair changes a finished report:

- The version before the first repair is saved as `report.before-repair.md` and `verification.before-repair.json` in the task folder. These are written only once.
- `report.md` is replaced. `verification.json` gets the new findings, a `repairs` entry (`at`, `by`, `fixed`, `removed`, `open`, `cleared_by_rule`, `version`) and a new score when a judge verdict exists.
- The open count in the task summary is updated without changing the task's finished time.
- A `report_repaired` event is recorded and the scorecard runs again.
- When the idle pass made the repair, a notice is posted: "Fixed N points in (report title)", with what was done and "The version before is kept; Undo on the report puts it back."
- Each repaired sentence is passed to `lessons.record`.

`repairEl` in `web/app.js` shows a line on the card such as "Repaired 29 Nov, 2:10 AM, while the computer was idle: 3 figures moved into the source's own words." It offers an **Undo** button when something was fixed or removed, and a **Fix these points** button when figures are still open on a research report.

## How the writer learns from its own repairs: lessons

A lesson is a short text plus worked examples that the writer is shown at the top of every section it writes. `lessons.py` holds one rule today, `naked-number`, named "Figures written into the writer's own sentences" (`lessons.RULES`). A lesson is data shown to the writer. It does not change the writer's governed instructions.

### Worked examples

`lessons.record(rule, kind, before, after, quote, task_id)` stores one example per repaired sentence in the `lesson_examples` table: the sentence the writer wrote (`before`, up to 600 characters), what it was kept as, and the source quote that now carries the figure. The first example for a rule and kind starts the lesson with status `trying`.

### The baseline

When a lesson starts, `record` takes the last `BASELINE_N = 5` finished reports made before it. For each one it counts how often the writer broke the rule in its first draft (`first_draft_count`, read from `first_draft.deterministic_findings` in `verification.json`). The mean is the baseline. The state is saved in the `prefs` table under the key `lesson:<rule>:<kind>`.

### How the writer is shown a lesson

`localwriter._lessons` calls `lessons.writer_lines(kind)`. For each active rule it returns the lesson text and the newest `EXAMPLES_SHOWN = 2` examples, one per report, as lines that begin "Written before:". Examples the person undid are left out. The rules used are remembered for the run and saved in `verification.json` under `lessons`. That list is how the system later knows which reports were written with the lesson.

### How a lesson is judged after `MIN_REPORTS`

`lessons.evaluate` is the idle step named "lessons". For each lesson with status `trying` or `kept`:

1. It collects the reports made since the lesson started whose `verification.json` lists the rule under `lessons`. For a kept lesson it looks only at the newest 6 (twice `MIN_REPORTS`).
2. With fewer than `MIN_REPORTS = 3` such reports, it saves the count and waits.
3. It computes the mean first-draft count with the lesson.
4. With no baseline, the measured mean becomes the baseline and the lesson stays `trying`.
5. If the mean is below the baseline, the status becomes `kept`.
6. If the mean is not below the baseline, the status becomes `retired`, the writer is no longer shown it, and `escalate` runs.

A change of status records a `lesson_judged` event. A kept lesson keeps being watched. If its recent reports stop beating the baseline, it is retired on a later pass.

### How a failed lesson becomes a draft of new instructions: `escalate`

`lessons.escalate(rule, kind, base, mean, tids)` finds the governed skill for the kind through `improve.SKILL_FOR_KIND` (`local_writer` for `research_report` in this build). It builds a failure list: the rule's name with the before and after means, plus up to 6 worked examples. `improve.draft` asks the artifact model for revised instructions. `skills.propose` lints and stores the draft with a reason that starts with "lesson:" and ends with the task ids. The lesson's state records the candidate id and "new instructions drafted (version N) and waiting to be tested". A `lesson_escalated` event is recorded.

### What the person can do with a lesson

`lessons.set_on(rule, kind, on)` is the person's switch. Off sets the status to `off` at once. On sets it to `trying`, resets the count, and takes a fresh baseline from the last 5 reports.

## How failures become proposals: the improvement loop in improve.py

`improve.py` connects failures to the governed skills. It runs in a background thread after every `EVERY_TASKS = 10` new `scorecard` events (`improve.maybe_run`, called at the end of `scorecard.run`). `POST /api/improve/run` runs one pass on request.

### Grouping failures

`improve.groups()` reads the last `WINDOW_DAYS = 21` days and builds groups keyed by (kind of work, check name):

- every hard and soft check that failed, from `scorecard` events;
- `owner_rejected`, from `task_feedback` events with the verdict `reject`, with the person's words as the detail;
- `task_failed`, from tasks whose status is `failed`, with the error text;
- `took_too_long`, from finished tasks that ran past their bar. `TOO_LONG_SECONDS` sets 900 seconds for reports, decks, prototypes and artifacts, and 600 for themes, journey maps, audio and diagrams. Every other kind uses `TOO_LONG_DEFAULT = 1200`.

A group needs at least `MIN_GROUP = 2` tasks. A failure seen once is ignored.

### What happens to each group

`improve.run()` handles each group once per task count. It stores a key `improve:<kind>:<check>:<count>` in `prefs`, so the same group is handled again only when its count changes.

| Case | What the loop does |
|---|---|
| The check is in `LEARNED_FROM_REPAIRS` (`figures_in_quotes`) | Skipped with the reason "learned from repairs (lessons.py)". |
| The check is in `PROMPT_FIXABLE` (`quotes_in_sources`, `no_repeated_slides`, `owner_rejected`) and `SKILL_FOR_KIND` names a skill for the kind | `improve.draft` writes revised instructions and `skills.propose` stores them as a candidate. The reason reads "from N kind tasks failing check; tasks: ...". |
| Any other check, or a kind with no governed skill | An `attention_item` event is recorded with the kind, the check, up to 8 task ids, up to 3 examples and the reason ("a code change is needed" or "no governed skill writes this kind"). `GET /api/digest` returns the last 10 as `needs_attention`. |

In this build `skills.AUTO` is true (it follows `config.LOCAL`), so an accepted candidate waits for `skills.auto_step` and no approval card is made. When `AUTO` is false, the loop requests a spend approval named `evaluate_skill` instead.

### How instructions are drafted

`improve.draft(skill, failures)` sends the skill's current active text and up to 8 failure lines to the artifact seat, `config.SEATS["artifact"]["primary"]`, which is `qwen3.8:27b-q4_K_M`. The system prompt (`DRAFT_SYSTEM`) tells the model to keep every existing rule and its wording, and to add at most three short sentences, each preventing one listed failure. The call allows 6,000 output tokens at medium effort.

### Which skill writes which kind

`improve.SKILL_FOR_KIND` in this build: `deck` to `deck_composer`, `journey_map` to `local_journey`, `diagram` to `information_designer`, `datatable` to `table_analyst`, `audio_overview` to `audio_producer`, `social` to `social_analyst`, `themes` to `theme_namer`, `research_report` to `local_writer`, `transcript` to `transcript_analyst`.

## What a governed skill is: REGISTRY and versions

A governed skill is the instruction text of one specialist, kept as numbered versions. `skills.REGISTRY` lists 13 of them. Each entry names where the default text lives in code (the seed), the reply schema its builder asks for, and the words every version must keep.

| Skill | Seed (module, constant) | Words every version must keep |
|---|---|---|
| `writer` | `studio.WRITER_SYSTEM` | cite, quote, em-dash |
| `local_writer` | `localwriter.SYSTEM` | evidence, quote, em-dash |
| `local_journey` | `journeymap.SYSTEM` | verbatim, quote, evidence |
| `deck_composer` | `deckstudio.SYSTEM` | quote, em-dash |
| `prototyper` | `prototype.PROTOTYPER_SYSTEM` | brand, screen, em-dash |
| `creative_director` | `prototype.DIRECTOR_SYSTEM` | brand, screen |
| `journey_cartographer` | `journey.JOURNEY_SYSTEM` | verbatim, quote |
| `social_analyst` | `social.ANALYST_SYSTEM` | quote |
| `transcript_analyst` | `transcripts.ANALYST_SYSTEM` | quote, verbatim |
| `theme_namer` | `themes.NAMER_SYSTEM` | quote |
| `information_designer` | `diagram.DESIGNER_SYSTEM` | quote, pointer |
| `table_analyst` | `datatable.TABLE_SYSTEM` | quote, pointer |
| `audio_producer` | `audio.SCRIPT_SYSTEM` | quote, pointer |

### The `skill_versions` table

Every version is a row: `id`, `skill`, `version`, `text`, `status`, `reason`, `created`, `eval_json`. The status is one of four values.

| Status | Meaning |
|---|---|
| `candidate` | Written but not in use. An edit never takes effect on write. |
| `canary` | On trial. It serves one call in three. |
| `active` | In use. |
| `retired` | Out of use. The row is kept. |

`skills.seed` inserts version 1 with status `active` and reason "seed" the first time a skill is read.

### How a builder reads its instructions: `active_text`

A specialist calls `skills.active_text(skill, default_text)`. It returns the newest active version's text. If a canary exists, it counts the `skill_used` events for that skill since the canary began. When that count divided by `CANARY_EVERY = 3` leaves no remainder, the canary's text is returned instead. So the first call after a canary starts is the canary's, and then every third call. When a task is running, the function records a `skill_used` event with the skill, the version and whether it was the canary. Those events are how the system later knows which version shaped which task.

A builder also calls `skills.record_prompt`, which saves the exact message it sent to the model at `results/tasks/<tid>/prompts/<skill>.json` in the engagement folder. These saved messages are the test cases for skills other than the writers.

### Lint

`skills.lint(skill, text)` returns reasons to refuse a text:

- the skill is not in `REGISTRY`;
- the text contains an em-dash character;
- the length is under 200 characters or over the larger of 6,000 and 1.5 times the default text's length;
- a required word from the skill's `keep` list is missing (checked in lower case).

### Propose

`skills.propose(skill, text, reason)` runs the lint. A failing text returns `{"accepted": False, "why": [...]}` and nothing is stored. A passing text is stored as the next version number with status `candidate`, and a `skill_candidate` event is recorded. A person can propose through `POST /api/skills/proposals`.

`skills.system_drafted` tells a system draft from a person's by its reason: one that starts with "from ", "lesson:" or "re-check". Only system drafts are tested automatically and shown in the panel. Two callers write such a reason today: `improve.run` ("from N kind tasks failing check ...") and `lessons.py` ("lesson: ..."). No code calls `skills.propose` with a reason that starts with "re-check". A re-check files a papercut and never drafts a candidate, so that prefix is recognized but not produced.

## How new instructions are tested on past work: the held-out test

The held-out test scores the version in use and the candidate on the same past work. "Held-out" means the test work is not the work the candidate was drafted from. `skills.evaluate(candidate_id, writer_fn, cases, ledger, auto, keep_going)` runs it.

### The test for the two report writers

For `writer` and `local_writer`, `evaluate` writes real reports again.

1. **Cases.** On the automatic path, `_auto_cases` takes the newest finished research reports (it looks at up to 60) that still have their findings and sources on disk, skips the tasks named in the candidate's reason (`drafted_from`), and stops at `AUTO_CASES = 3`. On the approved path, `held_out_cases` takes the 2 oldest finished reports, also skipping the drafted-from tasks.
2. **Evidence.** `_case_evidence` loads the findings and sources the report was written from: the task's own files first, else the engagement's latest.
3. **Three runs per case.** The writer runs with the version in use (`incumbent`), with the candidate, and with the version in use a second time (`incumbent_again`). The first two runs sample with seed 7. The repeat run uses seed 8 (`providers.seed_as`).
4. **Scoring.** Each draft goes through `verify.deterministic` (checks in code) and `verify.judge` (the judge model). `verify.score` is the judge's score minus 0.05 per finding in code.

The writer runs on the artifact seat (`qwen3.8:27b-q4_K_M`, publisher Alibaba). The judge is chosen by `verify.judge_model_for`: the verifier seat's primary, the Nemotron model (publisher NVIDIA), because it comes from a different publisher than the author.

### The test for every other skill: `_evaluate_replay`

For the other 11 skills, `_evaluate_replay` sends each recorded message again. `prompt_cases(skill)` returns up to 5 recorded messages of finished tasks, oldest first. Each is sent to the same model with the same token limit, effort and schema, under the version in use, the candidate, and the version in use again (seeds 7, 7 and 8). `score_reply` scores each reply:

- `table_analyst` is scored only by its own check in code (`_table_score`): the share of cells whose quote is in its passage, times the share of rows about an entity the passages name.
- every other skill is scored by `verify.deterministic` and `verify.judge` on the words of the reply.

With no recorded message, the result has no cases and carries the note "no finished work of this kind has a recorded message yet".

### The pass rule and the noise band

`skills._verdict(results)` decides.

- **Noise band:** the mean absolute difference between the two scores of the version in use on each case. Two identical runs differ, and this measures by how much.
- **Mean gain:** the mean of candidate score minus incumbent score.
- **Passed:** the candidate is at least as good as the incumbent on every case, and the mean gain is greater than the noise band.

The result is saved in the candidate's `eval_json`: `cases`, `passed`, `noise_band`, `mean_gain`, `at`, `scorer` (`SCORER_VERSION = 2`), `auto`, and `model` (the model the version was judged on). A `skill_evaluated` event is recorded.

### When the test runs on its own: `auto_step`

`skills.auto_step` is the idle step named "instruction tests". It starts at most one test at a time. In order, it checks:

1. `AUTO` is true.
2. No test is running (`eval_running`).
3. A system-drafted candidate with no `eval_json` is waiting (`auto_pending`, oldest first).
4. `governor.check(settings)` says the computer is clear. If not, the step returns the first two reasons.
5. The local time is inside the sleep window (`sleep_start` 23:00 to `sleep_end` 07:00 by default), or the person has sent no message for `AUTO_AWAY_MINUTES = 45`.

Then it starts `_run_auto` in a thread named `skill-test-<id>` and records `skill_auto_started`.

### What `_run_auto` does with the result

- **Passed with cases:** `promote(candidate, canary=True)`. A notice says "New (specialist) instructions are being tried", with the gain, the noise band and "It now writes one report in three; it is kept only if those reports are no worse."
- **Did not pass:** the candidate is retired with the reason "did not score better than the version in use on past reports".
- **No cases:** the candidate is retired with the reason "no past work of this kind to test it on".
- **Paused or stopped for the person:** nothing is recorded in `eval_json`, so the candidate is still waiting and is tested again later.

### How a test pauses between cases: `_keep_testing`

`evaluate` asks `keep_going()` before each case. On the automatic path this is `skills._keep_testing`:

- If the person sent a message in the last 5 minutes (`governor.person_active(5)`), it returns False. The test stops, a `skill_evaluation_paused` event is recorded, and nothing is saved.
- If the host probe reports a graphics card temperature above the person's limit minus 3 degrees (`gpu_temp_c`, 85 by default), it records `skill_test_cooling`, waits 30 seconds and looks again, for up to `COOL_WAIT_SECONDS = 900`.
- Otherwise the test continues.

## How a new version is tried on real work: canaries

A canary is a version that has passed its test and now serves a share of real work before it replaces the version in use. `skills.promote(version_id, canary=True)` retires any earlier canary of the skill, sets the status to `canary`, and resets `created` to now so the count of calls starts from zero.

### `CANARY_EVERY` and `CANARY_MIN_TASKS`

- `CANARY_EVERY = 3`: the canary serves one call in three (see `active_text` above).
- `CANARY_MIN_TASKS = 3`: the canary is judged only after it has shaped 3 finished tasks.

### `review_canaries`

`skills.review_canaries` is the idle step named "skill canaries". For each canary:

1. `_served_tasks` lists the tasks the canary version shaped since it began, and the tasks the active version shaped over the same period, both from `skill_used` events.
2. `_outcome_full` computes, for each list: the mean number of failed hard checks per finished task (from saved scorecards), the count of rejections by the person (`task_feedback` events with `reject`), the number of finished tasks, and the mean number of problems in the writer's first drafts (from `verification.json`).
3. With fewer than 3 finished canary tasks, the canary keeps waiting.
4. The canary is **kept** when the active version shaped no finished task in the period, or when all three hold: its mean hard failures are no higher, its rejections per task are no higher, and its first-draft problems are no higher (when both are known).
5. Kept: the active version is retired, the canary becomes active, and `eval_json` records `replaced` (the old version's id) and `kept_at`. The notice reads "New (specialist) instructions are in use ... Roll back under Scheduled work, Learning on its own."
6. Not kept: the canary is retired with the reason "its reports had more problems than the version in use". The notice reads "New (specialist) instructions were retired".

Each decision records a `skill_canary_reviewed` event with the numbers on both sides.

## What the person can undo

Every automatic change in this loop has a control the person can use.

| What changed | Control | Where | What code runs |
|---|---|---|---|
| A report was repaired | **Undo** on the report card | `repairEl` | `figurefix.undo`: puts back `report.before-repair.md` and its verification record, marks the report `undone` so the idle pass leaves it alone, marks its lesson examples undone, and records `report_repair_undone`. |
| A report has open figures | **Fix these points** | `repairEl` | `figurefix.repair_task(tid, by="person")`. |
| A lesson is shown to the writer | **Turn off** / **Turn on** | "Learning on its own" | `lessons.set_on`. |
| A version is on trial, or waits to be tested | **Stop** | "Learning on its own", Instructions | `skills.stop`: retires it with the reason "stopped by you". It refuses while that version is being tested. |
| A new version went into use | **Roll back** | "Learning on its own", Instructions | `skills.rollback`: promotes the version it replaced, records "rolled back by you", and posts a notice. Offered only on an active version whose record names the version it replaced. |
| Idle re-checks of skills | Pause for a number of minutes | `POST /api/skills/recheck/pause` | `skills.pause_rechecks`. |
| Any finished work | **Good** / **Needs work** | The task card | `POST /api/tasks/{tid}/feedback`. |

Every version row is kept, so any earlier version can be promoted again through `POST /api/skills/versions/{vid}/promote`.

## How the person's verdict is recorded: Good and Needs work

The task card shows "Your verdict:" with two buttons. **Good** posts `{"verdict": "accept"}`. **Needs work** opens a prompt, "What is wrong with it? (Your words teach the studio.)", and posts `{"verdict": "reject", "text": ...}`. The route `POST /api/tasks/{tid}/feedback` accepts only `accept` or `reject`, records a `task_feedback` event (text up to 2,000 characters) and adds the verdict to the task's line in episodic memory.

Four parts of the loop read these events:

- `improve.groups` turns two or more rejections of one kind into an `owner_rejected` group, which is in `PROMPT_FIXABLE`. The person's words become the failure lines for the draft.
- `skills.review_canaries` counts rejections per task for the canary and for the active version.
- `skills.quality` reports accepted and rejected counts for the work a skill shaped.
- `verify.judge_calibration` compares the judge's scores with the person's verdicts.

## The "Learning on its own" panel

The panel is a collapsed section at the bottom of the Scheduled work panel, built by `learningEl` in `web/app.js`. It loads three routes: `GET /api/lessons`, `GET /api/schedules/idle` and `GET /api/skills/changes`.

- **First line:** "Last idle pass (date and time): N of M steps ran", and when the report repair step returned counts, "looked at N reports, fixed N points".
- **Lessons:** one row per lesson with its name, a status pill (`Measuring`, `Kept: it helps`, `Retired: it did not help`, `Off`), its numbers ("X per report before, Y with it", or "N of 3 reports written with it so far"), the reason text, the newest worked example on demand, and a Turn off or Turn on button.
- **Instructions:** built by `instructionRows` from `skills.changes()`, which lists every system-drafted version of the last 60 days. Each row shows the specialist's name and version, a state in words, the reason it was drafted, the test result ("Tested on N pieces of past work: better by G, above noise of B"), a "What changes" list of sentences added and dropped (`skills._diff`), and Roll back or Stop where allowed.

The states `skills.changes` writes are: "Testing on past work now", "Waiting for a free computer to be tested", "Tested; did not pass", "Passed its test", "Writing one report in three: N of 3 so far", "In use", and "Retired: (reason)".

## The idle pass: every step and what it does

The idle pass is the set of background jobs the app runs when no task is running. `schedule.start_background` runs a loop that sleeps `TICK_SECONDS = 30` between ticks. On every twentieth tick (`EMBED_RETRY_TICKS = 20`, so every ten minutes) it counts tasks with status `running` or `queued`. If there are none, it calls `schedule.idle_pass()`.

`idle_pass` runs every step from `_idle_steps()` in order. Each step has its own guard: a step that raises is logged by name in a `scheduler_error` event and the rest still run. The result is saved in `prefs` under `idle_pass_last` as `{ts, steps, results}` and returned by `GET /api/schedules/idle`.

| # | Step name | Function | What it does |
|---|---|---|---|
| 1 | library dates | `libraryview.backfill(limit=96)` | Fills in dates and vectors for stored sources that lack them. |
| 2 | pack feed probe | `packindex.probe` | When feeds of failed batches are suspect, asks them one at a time. |
| 3 | pack index | `packindex.maybe_ingest` | Updates the local index of data pack sources while no task is running. |
| 4 | dreaming | `dreaming.maybe_run` | Starts a review of recent conversations when one is due. |
| 5 | skill canaries | `skills.review_canaries` | Keeps or retires each canary that has shaped 3 finished tasks. |
| 6 | scorecard rescore | `scorecard.rescore_stale` | Scores again up to 6 cards that failed a hard check under an older `VERSION`. |
| 7 | judge calibration | `verify.check_calibration` | Compares the judge with the code and with the person's verdicts; files a papercut below the floor. |
| 8 | conversation notes | `memory.purge_scratch` | Drops conversation notes older than the retention period. |
| 9 | noticed suggestions | `beliefs.expire_noticed` | Drops noticed suggestions left unanswered past the retention period. |
| 10 | report repairs | `figurefix.idle_repair` | Repairs figures in up to 4 finished reports not yet looked at by this `FIX_VERSION`. |
| 11 | lessons | `lessons.evaluate` | Judges each lesson on the reports written with it; escalates a retired one. |
| 12 | instruction tests | `skills.auto_step` | Starts the held-out test of one waiting candidate when the computer is free. |
| 13 | skill re-check | `skills.recheck_pass` | Scores one active skill version on today's model when its model changed. |
| 14 | model server check | `modelserver.check` | Checks the model server's contract when its version changed. |

Steps 13 and 14 receive an `idle` callable, `not hicmigrate.foreground_busy()`, which is false while a person's task, a running plan or a chat model call is in flight.

## How background work yields to the person

Background work in this loop uses the same graphics card as the person's chat. Four mechanisms keep it out of the way.

### The idle pass runs only with an empty task list

`start_background` calls `idle_pass` only when no task is `running` or `queued`.

### The governor decides whether heavy work may start

`governor.check(settings)` returns `{clear, reasons, readings, sources, missing}`. It is not clear when any of these holds:

- IA Next has a task queued or running, a plan card running, an approved picture or video in flight, a held-out test running, or a model call holding the card;
- the picture engine has jobs queued;
- the host graphics card is at or above `gpu_busy_pct` (60) or `gpu_temp_c` (85), or the computer is on battery and `run_on_battery` is off. These come from the host probe file `gpu.json`, which is used only while it is under `PROBE_FRESH = 180` seconds old;
- the container's CPU is at or above `cpu_pct` (85);
- `idle_only` is on and the person sent a message in the last `active_minutes` (10).

A reading the container cannot make is listed under `missing` and is not guessed.

### A test starts only in the sleep window or after `AUTO_AWAY_MINUTES`

`skills.auto_step` adds its own rule on top of the governor: the local time is inside the sleep window, or `governor.person_active(45)` is false. A test can hold the card for an hour or more, so 10 quiet minutes are not enough.

### `providers.YIELD_IF` stops a model call the moment the person writes

`providers.YIELD_IF` is a context variable that holds a callable. `skills._run_auto` sets it to `_person_since(started)`, which returns True once a `user_message` event is newer than the test's start. `providers.chat` checks it three times:

1. before it does anything;
2. just before it sends the request;
3. while the reply streams, about once a second (`YIELD_CHECK_SECONDS = 1.0`). A call made under `YIELD_IF` always streams so this check can run.

When the callable says yes, `chat` raises `providers.Yielded`. Leaving the stream closes it, and the model server stops generating. `_run_auto` catches `Yielded`, records `skill_evaluation_paused` with the reason "the person sent a message; the test gave the graphics card back and starts again later", and resets the variable. The candidate has no `eval_json`, so a later idle pass tests it again from the start.

A running test also appears in `GET /api/busy` as `instruction_tests`, and in `governor.ia_work` as "testing new instructions on past work", so a second heavy job does not start beside it.

## How an active skill is checked again when the model changes: quality and re-checks

A version is judged on one model. `skills.quality(skill)` reports, for the active version: its held-out score (the mean candidate score from its test), the model it was judged on, the model its work runs on now, how often it was used, and the person's accepted and rejected counts. `recheck` is true when the two models differ.

`skills.recheck_due` lists skills that need a check: the model changed, or a non-writer skill was never judged and has a recorded message to replay. `skills.recheck_pass` (idle step 13) starts one re-check at a time in a background thread, unless re-checks are paused.

`skills.recheck` scores the active version on today's model on `RECHECK_CASES = 2` cases, twice each (seeds 7 and 8). The mean of the first runs is the score now. The mean difference between the two runs is the noise band. The version **holds** when the score now is at least its judged score minus the noise band. With no earlier score under the current `SCORER_VERSION`, the result is recorded as a baseline.

A re-check measures. It never promotes or retires a version. When the score drops, it files a papercut in the area "skill (name)" with the fix "evaluate a candidate written for this model, or move the seat back". When it holds, the version's `model` is updated so the flag clears. The record is appended to `model_checks` in `eval_json`, and a `skill_model_checked` event is recorded.

`run_recheck` runs the re-check as a visible task of kind `skill_check` in the hidden engagement "IA Next learning", with one stage and a summary such as "Holds: 0.80 on (model) against 0.85 when judged (noise band 0.05)". If the person's work starts between cases, the task ends with "Paused for your work; it runs again when the machine is idle".

## How the judge model is checked: calibration, code anchors and planted defects

The judge is the second model that scores a text against a checklist. The system checks the judge in three ways, all returned by `verify.judge_calibration()`.

### Against the person's verdicts

For every task that has both a judge score (from its `scorecard` event) and a Good or Needs work verdict, the judge agrees when it passed what the person accepted or failed what the person rejected. The judge passes a task at `JUDGE_PASS = 0.6`. The result lists `graded`, `agreement` and up to 20 disagreements.

### Against the code: `judge_vs_code` and `anchor_to_code`

Code is the ground truth on two questions the judge also answers (`verify.CODE_ANCHORS`):

- "supported by a cited source" against the rules `quote-not-in-source` and `unknown-citation`;
- "Plain, literal business language" against the rules `slop`, `meta-narration` and `em-dash`.

`anchor_to_code` runs inside `verify.judge`. On those two criteria the item's verdict becomes the code's, and the judge's own answer is kept as `judge_said`. `judge_vs_code` then reads every judged report's `verification.json` and compares, for the first draft and the final draft, what the judge said with what the code found. It reports per criterion: drafts compared, agreements, cases where the judge passed what the code found wrong, cases where the judge failed what the code found clean, and how many drafts the code found wrong at all.

### Planted defects

`scripts/judge_fault_injection.py` is run by hand inside the container. It takes finished reports (4 by default), replaces one quoted sentence with a sentence no source contains, adds two sentences of banned wording, and keeps an unchanged copy as a control. It asks the judge about each and writes `data/judge_faults.json`. `verify.planted_defects()` returns that file's summary, or `None` until the script has run.

### The idle check: `check_calibration`

`verify.check_calibration` (idle step 7) files a papercut in the area "judge" when at least `CALIBRATION_MIN = 5` items were compared and agreement is under `CALIBRATION_FLOOR = 0.7`. It checks agreement with the code and agreement with the person separately. The papercut's suggested fix is to rewrite the judge's checklist and compare again. Code does not change the checklist on its own.

## Dreaming: a background review of recent conversations

Dreaming is a batch review of the person's recent conversation turns that proposes standing memory notes. It changes memory, not specialist instructions, and every proposal waits on an approval card.

`dreaming.maybe_run` (idle step 4) starts a run at most every 24 hours (`every_hours`) and only when at least 5 new turns exist (`min_new_turns`). `POST /api/dreaming/run` starts one on request. A run is a task of kind `dreaming` in the hidden engagement "IA Next learning", with five visible stages:

1. **Gathering** (code): the person's transcripts since the last run (at most 120 turns), open papercuts and failed tasks.
2. **Reviewing** (the orchestration seat, `qwen3.8:27b-q4_K_M`): turns are batched one conversation per batch, 6 turns at most per batch. The model returns observations with quotes as evidence. `check_evidence` keeps only a quote that appears in the turn it names.
3. **Finding patterns** (code): observations are grouped by kind and word overlap. A pattern needs at least 3 pieces of evidence (`min_occurrences`) across at least 2 turns (`min_sources`). A papercut counted 3 or more times in state `new` is a pattern too.
4. **Organizing** (the orchestration seat): overlapping memory notes are merged into one. A merged note is dropped if more than 20 percent of its content words are new (`MERGE_NEW_WORDS`) or if it loses a name or source id.
5. **Proposals** (code): each pattern becomes an approval card of class `learn` for the tool `apply_dream`. A note memory already holds, or one the person asked to forget, is not proposed.

When the person approves, `dreaming.apply` adds, retires or merges the note as a new memory version authored by "dreaming", or marks a papercut triaged. The run's record is saved as `results/tasks/<tid>/dream.json`. The policy can be changed in `data/dreaming.json`.

## Papercuts: friction reports the loop reads and writes

A papercut is a short report of friction: what was tried, what was expected, what happened and what would fix it. `papercuts.file` stores it in the `papercuts` table. Reports with the same group key (the area plus the reason with numbers, addresses and ids removed) are counted on one row. A papercut in state `fixed` or `verified` that happens again goes back to `new`. The states are `new`, `triaged`, `fixed`, `verified` and `wont_fix`.

The agent has a `log_papercut` tool. Inside this loop, a skill re-check that drops and a judge calibration below the floor each file one. Dreaming reads them as patterns. `papercuts.workaround` returns the recorded fix for a tool so the agent is told about a known problem before it calls that tool.

## Regression checks and the harness report

`regression.run()` checks every finished task with rules in code and no model call, per kind: reports (citations resolve, quotes are in sources, the judge came from another publisher than the author), journey maps (at least 4 stages, pain quotes in sources), decks (3 to 13 slides, editable titles, sources in notes, no picture outside a photo panel), social analyses, transcripts, prototypes, and image and video files. It returns, per application, how many outputs exist and how many pass. `GET /api/regression` returns it.

`harnessreport.report(days)` builds one report from recorded data: how conversation turns ended, how often the loop stepped in, model calls and loads, learning events (`dreaming_applied`, `skill_evaluated`, `skill_promoted`, `skill_canary`, `skill_canary_reviewed`, `skill_model_checked` and others), open papercuts, `skills.quality` for every governed skill, judge calibration, recent tasks with seconds per step, and model seconds per skill. `GET /api/harness?days=7` returns it. The page links to it as "Harness report".

## Agent-facing skill packages

`agentskills.py` covers a different kind of skill: folders under `ia_next/agent_skills/<name>/` that the conversation agent loads on demand with its `use_skill` tool. It holds a linter for those packages, trial results (`data/skill_trials.json`), a graduation rule (a `core` or `always-on` skill must pass at least as many trial cases with the skill as without, and at least 70 percent), and `metrics`, which reports usage for both agent-facing and governed skills. It contains no re-check logic. Re-checks of governed skills are in `skills.py`.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `scorecard.VERSION` | 3 | `scorecard.py` | Raised when a check changes; older failed cards are scored again. |
| `scorecard.RESCORE_PER_PASS` | 6 | `scorecard.py` | Cards scored again per idle pass. |
| `scorecard.SLIDE_MIN_PX` | 20 | `scorecard.py` | Smallest slide text (10 pt). |
| `scorecard.PPTX_MIN_PT` | 10.0 | `scorecard.py` | Smallest PowerPoint text run. |
| `scorecard.CUE_MAX_SECONDS` | 8.0 | `scorecard.py` | Longest subtitle line. |
| `scorecard.HARD` | 11 check names | `scorecard.py` | Which failed checks mark a task "Needs review". |
| `store.SCORE_ON_DONE` | on (`IA_NEXT_SCORE_ON_DONE=1`) | `store.py` | Whether a finished task is scored. |
| `improve.EVERY_TASKS` | 10 | `improve.py` | Scored tasks between passes of the improvement loop. |
| `improve.MIN_GROUP` | 2 | `improve.py` | Tasks needed before a failure is a pattern. |
| `improve.WINDOW_DAYS` | 21 | `improve.py` | How far back failures are grouped. |
| `improve.PROMPT_FIXABLE` | `quotes_in_sources`, `no_repeated_slides`, `owner_rejected` | `improve.py` | Failures that a change of instructions can fix. |
| `improve.LEARNED_FROM_REPAIRS` | `figures_in_quotes` | `improve.py` | Failures left to lessons. |
| `improve.TOO_LONG_DEFAULT` | 1200 s | `improve.py` | The bar for "took too long" when a kind has no own bar. |
| `figurefix.FIX_VERSION` | 2 | `figurefix.py` | Which reports the idle repair has already looked at. |
| `figurefix.IDLE_PER_PASS` | 4 | `figurefix.py` | Reports looked at per idle pass. |
| `figurefix.QUOTE_MIN`, `QUOTE_MAX` | 40, 320 | `figurefix.py` | Length of a usable source quote. |
| `figurefix.CITED_OVERLAP`, `UNCITED_OVERLAP`, `MIN_SHARED` | 0.2, 0.35, 2 | `figurefix.py` | How closely a source sentence must match the claim's subject. |
| `lessons.MIN_REPORTS` | 3 | `lessons.py` | Reports written with a lesson before it is judged. |
| `lessons.BASELINE_N` | 5 | `lessons.py` | Reports before a lesson that set its baseline. |
| `lessons.EXAMPLES_SHOWN` | 2 | `lessons.py` | Worked examples shown to the writer per rule. |
| `skills.AUTO` | true in this build | `skills.py` (from `config.LOCAL`) | System drafts are tested and tried without an approval card. |
| `skills.AUTO_CASES` | 3 | `skills.py` | Past reports in an automatic writer test. |
| `skills.AUTO_AWAY_MINUTES` | 45 | `skills.py` | Minutes away before a test may start outside the sleep window. |
| `skills.COOL_WAIT_SECONDS` | 900 | `skills.py` | Longest wait for the graphics card to cool between cases. |
| `skills.CANARY_EVERY` | 3 | `skills.py` | A canary serves one call in this many. |
| `skills.CANARY_MIN_TASKS` | 3 | `skills.py` | Finished tasks before a canary is judged. |
| `skills.NOISE_RUNS` | True | `skills.py` | The version in use is run a second time per case. |
| `skills.SCORER_VERSION` | 2 | `skills.py` | Raised when scoring changes; older scores are not compared. |
| `skills.RECHECK_CASES` | 2 | `skills.py` | Cases in a re-check. |
| `providers.SEED` | 7 (8 for the repeat run) | `providers.py` | The sampling seed of local calls. |
| `providers.YIELD_CHECK_SECONDS` | 1.0 | `providers.py` | How often a streaming background call asks whether to stop. |
| `verify.JUDGE_PASS` | 0.6 | `verify.py` | The judge score that counts as a pass. |
| `verify.CALIBRATION_MIN` | 5 | `verify.py` | Items compared before agreement is acted on. |
| `verify.CALIBRATION_FLOOR` | 0.7 | `verify.py` | Agreement below this files a papercut. |
| `schedule.TICK_SECONDS` | 30 | `schedule.py` | Seconds between scheduler ticks. |
| `schedule.EMBED_RETRY_TICKS` | 20 | `schedule.py` | Ticks between idle passes (ten minutes). |
| `sleep_start`, `sleep_end` | 23:00, 07:00 | `schedule.SETTINGS_DEFAULT`, changed in Settings | The sleep window. |
| `active_minutes` | 10 | same | A message this recent means the person is working. |
| `gpu_busy_pct`, `gpu_temp_c`, `cpu_pct` | 60, 85, 85 | same | The governor's limits. |
| `governor.PROBE_FRESH` | 180 s | `governor.py` | How long a host reading stays usable. |
| `dreaming.DEFAULT_POLICY` | 3 occurrences, 2 turns, batch 6, 120 turns, every 24 h, 5 new turns | `dreaming.py`, `data/dreaming.json` | When dreaming runs and what counts as a pattern. |
| `SEATS["artifact"]["primary"]` | `qwen3.8:27b-q4_K_M` | `config.py` | The model that drafts instructions and writes test reports. |
| `SEATS["verifier"]["primary"]` | the Nemotron model | `config.py` | The judge, from another publisher than the author. |
| `SEATS["orchestration"]["primary"]` | `qwen3.8:27b-q4_K_M` | `config.py` | The model that reviews and merges in dreaming. |

## API routes

| Method | Path | What it does |
|---|---|---|
| POST | `/api/tasks/{tid}/feedback` | Records the person's verdict, `accept` or `reject`, with optional text. |
| POST | `/api/tasks/{tid}/score` | Scores a finished task again with today's checks. |
| POST | `/api/tasks/{tid}/repair` | Runs the figure repair on a finished report now. |
| POST | `/api/tasks/{tid}/repair/undo` | Puts back the version before the first repair. |
| GET | `/api/lessons` | Every lesson with its status, numbers and newest examples. |
| POST | `/api/lessons/{rule}/{kind}/{action}` | Turns a lesson `on` or `off`. |
| POST | `/api/improve/run` | Runs one pass of the improvement loop now. |
| GET | `/api/skills` | Every governed skill: active version, candidates, held-out cases, quality. |
| GET | `/api/skills/{skill}` | Every version of one skill. |
| GET | `/api/skills/changes` | System-drafted versions for the panel, the test running now, `canary_every`, `canary_min`. |
| POST | `/api/skills/proposals` | Proposes a candidate (skill, text, reason). |
| POST | `/api/skills/versions/{vid}/evaluate` | Runs the held-out test; asks for approval first when not automatic. |
| POST | `/api/skills/versions/{vid}/promote` | Promotes a version; `?canary=1` starts it as a canary. |
| POST | `/api/skills/versions/{vid}/rollback` | Puts back the version this one replaced. |
| POST | `/api/skills/versions/{vid}/stop` | Retires a canary or a waiting candidate. |
| POST | `/api/skills/{skill}/recheck` | Re-checks the active version on today's model in the background. |
| POST | `/api/skills/recheck/pause` | Holds idle re-checks for `minutes` (0 resumes). |
| GET | `/api/skills/metrics` | Usage, versions, failures and model time per skill. |
| GET | `/api/skills/agent` | The agent-facing skill packages with lint and graduation. |
| GET | `/api/schedules/idle` | The last idle pass, step by step. |
| GET | `/api/schedules/resources` | The governor's reading and whether heavy work would start. |
| GET, POST | `/api/schedules/settings` | Reads or changes the sleep window and the governor's limits. |
| GET | `/api/schedules/notices` | Notices, including repairs and instruction changes. |
| GET | `/api/busy` | Everything in flight, including `instruction_tests`. |
| GET | `/api/judge/calibration` | The judge against the person, against the code, and on planted defects. |
| GET | `/api/harness` | The harness report over `days`. |
| GET | `/api/regression` | The regression checks per kind of work. |
| GET | `/api/papercuts` | Open papercuts, most frequent first. |
| POST | `/api/papercuts/{pid}` | Sets a papercut's state. |
| POST | `/api/dreaming/run` | Starts a dreaming run now. |
| GET | `/api/digest` | Includes `needs_attention` (attention items) and `skill_proposals`. |

## Known limits and failure handling

- **Attention items are not shown in the page.** `GET /api/digest` returns them as `needs_attention`, and `web/app.js` reads the digest but draws no row for that field or for `skill_proposals` (`digestRows` covers finished work, failed work, approvals, paused schedules and memory notes). A person sees attention items only by opening `/api/digest` or the events themselves.
- **The scheduled run's verdict comes from the scorecard event.** `schedule._verdict` reads a task's last `scorecard` event. `passed` is true when the event's `hard_failed` list is empty, and `failing` names up to three failed checks, hard ones first, then `soft_failed`. Before 30 Nov 2026 it read keys the event never wrote, so a run's verdict never named a failing check.
- **Only one rule has lessons.** `lessons.RULES` holds `naked-number` only, and `figurefix.KINDS` holds `research_report` only. Other defects reach the governed skills through `improve.py` or become attention items.
- **Only three failures lead to an automatic draft from `improve.py`:** `quotes_in_sources`, `no_repeated_slides` and `owner_rejected`. Every other repeated failure is an attention item that needs a code change.
- **Replay tests do not exclude the drafting tasks.** `_evaluate_replay` uses `prompt_cases(skill)`, which has no exclusion list. The writer path does exclude them (`drafted_from`).
- **A candidate with no past work is retired.** If no finished report has its evidence on disk, or no message was recorded for the skill, the automatic test ends with "no past work of this kind to test it on".
- **A yielded test starts over.** Nothing is saved when a test pauses or yields, so cases already scored are scored again later.
- **The cooling wait has an end.** After 900 seconds `_keep_testing` continues even if the card is still warm. With no host probe reading, temperature is not checked at all.
- **A canary with no comparison is kept.** If the active version shaped no finished task during the canary's period, `review_canaries` keeps the canary.
- **Roll back needs a record.** The panel offers Roll back only on a version that went into use through a canary review, because that is where `replaced` is written.
- **`slides_fit` needs the renderer.** If the render service cannot be reached, the row is passed as "not measured" and `slide_text_size` is not checked.
- **Rescoring covers failed cards only.** `rescore_stale` does not score again a card that passed under an older version.
- **The idle pass waits for an empty task list.** A long task postpones every idle step.
- **Errors do not stop the work being watched.** `scorecard.run`, `figurefix.in_run`, `improve.run`, `improve.maybe_run`, `papercuts.file` and `skills.record_prompt` catch their own errors. An idle step that fails is named in a `scheduler_error` event and the other steps still run.
- **The judge can fail to answer.** `verify.judge` retries once when the reply is not JSON, then raises a provider error. In `_run_auto` that is recorded as `skill_auto_error`.
- **Re-checks and calibration only measure.** A dropped skill score or a miscalibrated judge files a papercut. No version or checklist is changed by those steps.
- **Planted defects are run by hand.** `planted_defects()` is empty until `scripts/judge_fault_injection.py` has been run.

## Questions this chapter answers

**How does IA Next Local get better over time?**
Code scores every finished task, repairs what it can, turns each repair into a worked example for the writer, and measures whether the mistake becomes rarer. When examples do not help, it drafts new instructions, tests them on past work, tries them on one report in three and keeps them only if the work is no worse.

**What is a scorecard?**
It is the list of named checks `scorecard.score` runs in code on a finished task, saved as `scorecard.json` beside the result. A failed hard check marks the task "Needs review".

**Which checks are hard?**
The 11 in `scorecard.HARD`: `page_well_formed`, `footnotes_close`, `slides_fit`, `slide_text_size`, `no_cut_sentences`, `no_repeated_slides`, `quotes_in_sources`, `pptx_text_size`, `transcript_files`, `sources_current` and `no_internal_text`.

**Does the reviewer model decide whether work passes?**
No. The judge's score is one row on the card. The checks in code decide, and on two criteria the code's verdict replaces the judge's (`verify.anchor_to_code`).

**Why did a "Needs review" mark disappear from an old card?**
`scorecard.rescore_stale` scored it again on the idle pass after `scorecard.VERSION` was raised, and every hard check passed, so `scorecard.run` removed the mark.

**What does "Fix these points" do?**
It runs `figurefix.repair_task` on the report: each figure in the writer's own words is replaced by the source's own sentence as a quote, with no model call. The version before is kept.

**Can I undo an automatic repair?**
Yes. Undo on the report card calls `figurefix.undo`, which puts back the version before the first repair and stops the idle pass from repairing that report again.

**What is a lesson?**
It is a short instruction plus up to 2 worked examples from the person's own repaired reports, shown to the writer at the top of each section. It is judged after 3 reports written with it.

**How does the system know a lesson helps?**
It compares the mean number of flags in the writer's first drafts with the lesson against the mean over the 5 reports before it. Lower means kept. Not lower means retired.

**What happens when a lesson does not help?**
`lessons.escalate` asks the artifact model to draft revised instructions for the writer and proposes them as a candidate version.

**What is a governed skill?**
It is the instruction text of one specialist, stored as numbered versions in the `skill_versions` table. `skills.REGISTRY` lists 13 of them.

**Can new instructions take effect without a test?**
No. A candidate needs a passing held-out test before `promote` accepts it, and on the automatic path it then serves as a canary before it becomes active.

**What is the noise band?**
It is the mean difference between two runs of the version in use on the same case with different seeds. A candidate must beat the version in use by more than that.

**What is a canary?**
It is a tested version on trial. It serves one call in three (`CANARY_EVERY = 3`) and is judged after it has shaped 3 finished tasks (`CANARY_MIN_TASKS = 3`).

**When is a canary kept?**
When its tasks have no more failed hard checks, no more rejections per task and no more first-draft problems than the active version's tasks over the same period.

**How do I roll back new instructions?**
Open Scheduled work, then "Learning on its own". The Instructions row for the version in use has a Roll back button, which calls `skills.rollback`.

**When do instruction tests run?**
Only when the governor says the computer is clear, and the time is inside the sleep window (23:00 to 07:00 by default) or the person has sent no message for 45 minutes.

**What happens if I send a message while a test is running?**
`providers.YIELD_IF` makes the running model call stop within about a second and raise `Yielded`. The test gives the graphics card back and starts again on a later idle pass.

**What do the Good and Needs work buttons do?**
They record a `task_feedback` event. Two or more rejections of one kind become a failure group for new instructions, rejections count against a canary, and the verdicts are used to check the judge.

**What does the idle pass do, and how often?**
Every ten minutes, when no task is running or queued, it runs 14 steps: library dates, pack feed probe, pack index, dreaming, skill canaries, scorecard rescore, judge calibration, conversation notes, noticed suggestions, report repairs, lessons, instruction tests, skill re-check and model server check.

**What is an attention item?**
It is an event `improve.py` records when a failure repeats and only a code change can fix it. `GET /api/digest` lists the latest under `needs_attention`.

**How is the judge model itself checked?**
`verify.judge_calibration` compares it with the person's verdicts, with the code's findings on the same drafts, and with planted defects. Agreement under 70 percent on 5 or more items files a papercut.

**What is dreaming?**
It is a background review of recent conversations that proposes memory notes, merges and retirements. Each proposal is an approval card and nothing changes until the person accepts.

**What happens when the model behind a seat changes?**
`skills.recheck_pass` scores each affected active version on the new model, twice on 2 cases. If the score drops by more than the noise band it files a papercut. It does not change the version.

**Where can I see what the system learned on its own?**
In the "Learning on its own" section at the bottom of the Scheduled work panel: the last idle pass, each lesson with its numbers, and each drafted instruction version with its state.
