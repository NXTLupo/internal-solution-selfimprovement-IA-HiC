# The research report pipeline: findings extraction, writing, quote and figure checks, repair

## In plain words

When you ask IA Next Local for a research report, five workers take turns. The first checks that the request is complete. The second collects sources. The third reads the sources and pulls out findings, each with a sentence copied word for word from a source. The fourth writes the report from those findings, and the fifth checks it. Code, not the model, copies every quote and every citation into the report, and code checks that each quote really is in its source and that no number appears outside a quote. When code finds a number the writer typed itself, code swaps it for the source's own sentence. Every finished report then gets a scorecard, and the card says "Needs review" when a hard check fails.

## Where this lives

All paths are under `ia_next/` in the `ia-next-local` folder.

| Module | What it does |
|---|---|
| `studio.py` | The task runner for a research report (`start_research_task`, `run_research_task`), the Brief Lead rule, the Research Lead, the Analyst, the reflection round, the Writer and Verifier step, the review after delivery, the live view and the note written to engagement memory. |
| `localwriter.py` | The local Writer. The model writes claims and names evidence ids; code inserts the verified quotes and the `[S#]` citations and renders Markdown. |
| `studiokit.py` | Shared evidence handling: text normalising, quote checks against a passage, finding numbers in text (typed or spelled out), and telling a name or date apart from a figure. |
| `verify.py` | The checks in code (`deterministic`), the reviewing model (`judge`), the score, and the measurements of how well the judge agrees with code and with the owner. |
| `figurefix.py` | The figure repair: code moves a number the writer stated into a quote of the source sentence that carries it. No model call. |
| `citations.py` | Completes each row of a Sources list on a finished HTML page with publication, date and link, and adds a "Built on" line. |
| `prose.py` | The house word list applied in code: `scrub` repairs banned words, `found` lists what cannot be repaired safely. |
| `craft.py` | Text blocks that describe the studio standard for artifact authors. Used by document and prototype prompts, not by the research report. |
| `scorecard.py` | Scores every finished task with named checks, writes `scorecard.json`, and marks the task "Needs review" when a hard check fails. |
| `config.py` | The model seats (`SEATS`), depth default, and switches read by the pipeline. |
| `store.py` | Task and step (node) records, events, and the hook that runs `citations.on_done` and `scorecard.run` when a task becomes done. |
| `lifecycle.py` | Resumes a research task after a restart. |

## Which model does each step: the seats

A "seat" is a named job in `config.SEATS`. Each seat lists a primary model, a secondary and a fallback chain. All models are open-weight files served by Ollama on the host. The research report uses these seats:

| Step | Seat | Primary model in `config.py` |
|---|---|---|
| Brief Lead | none ("rules") | Code only |
| Research Lead (search planning) | `search` | `QWEN` = `qwen3.8:27b-q4_K_M` |
| Analyst (finding extraction) | `analysis` | `QWEN` |
| Scope check ("who each finding is about") | `search` | `QWEN` |
| Writer | `artifact` | `QWEN` |
| Reviewer (the judge) | `verifier` | `NEMOTRON` = `hf.co/ggml-org/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-GGUF:Q4_0` |

`providers.claude` and `providers.gemini_generate` keep their old names but both call the local server (`providers.chat`). No metered host is called.

## How a research report starts: start_research_task and run_research_task

A research report starts when the agent's tool handler in `agent.py` builds a brief and calls `studio.start_research_task(engagement_id, brief, budget_usd, idem_key)`. The idempotency key is a SHA-256 hash of the engagement id, the brief and any `retry_of` value, so an identical request reports the task that already exists instead of starting a second one.

`start_research_task` calls `store.create_task(engagement_id, "research_report", brief, budget_usd, idem_key)`. When the task is new, it starts a daemon thread named `task-<tid>` that runs `studio.run_research_task(tid)`.

`run_research_task` does this:

1. Reads the task and creates a `providers.Ledger` (the meter for tokens and seconds). Local calls cost 0.00, so the budget never stops a run.
2. Sets the task to `running` and records a `task_running` event.
3. Runs each step through an inner function, `node(specialist, model, fn)`. `node` checks whether the person pressed Stop (`store.check_stop`), starts a node record (`store.start_node`), runs the step, and finishes the node with a result path and a one-line summary. When a step raises, `node` records a `stage_failed` event with the error and the last four code frames inside `ia_next`, then re-raises.
4. Ends the task as `done` or `failed`. Any exception becomes a `task_failed` event with the last 800 characters of the traceback.

The steps, in order, are Brief Lead, Research Lead, Analyst, an optional reflection round, then Writer and Verifier.

### Brief flags that shorten the run

The brief can carry flags that end the run early. All are set by the agent's tool handler from the plan card.

| Flag | What the run does |
|---|---|
| `collect_only` | Stops after the Research Lead. Used by a themes plan, which reads passages and needs no findings. Publishes `sources.json` and `brief.json`. |
| `analyse_only` | Skips collection. The Analyst reads the sources the engagement already holds (`material.load`) and the run stops after `findings.json`. |
| `evidence_only` | Runs Research Lead and Analyst, then stops. Used when research is a step of another artifact. No report is written. |
| `from_evidence` | Skips search and extraction when the engagement already holds sources and findings (`_held_evidence`). The two steps still appear on the card, marked "rules", and the Writer works from the held evidence. |

### Resuming after a restart

A research task interrupted by a restart resumes instead of failing. `lifecycle.py` marks the running node as failed with the note "interrupted by a restart; the task resumed from its last finished step" and starts `run_research_task(tid, resume=True)`. With `resume`, `_checkpoints` reads back the steps named in `CHECKPOINTS = {"Research Lead": "sources", "Analyst": "findings"}` from their result files, and `node` returns the stored payload with a `node_resumed` event. An unreadable checkpoint file makes the step run again.

## Brief Lead: the five-field rule

The Brief Lead is a rule in code, not a model. `validate_brief` checks that the brief has all of `BRIEF_FIELDS = ("audience", "goal", "scope", "structure", "constraints")`, each non-empty. The step writes `brief.json` into the task folder. When a field is missing the run raises `brief is missing ...` and the task fails.

## Research Lead: collection in brief

The Research Lead (`studio.research_lead`) collects the sources. Collection has its own chapter, so only its output matters here. It writes `sources.json` in the task folder with the list of sources (each with an id such as `S3`, title, url, date, publisher and full text), the search queries, the data packs used, the period (`window`), a currency record and a quality mix. Each source is also added to the live view as it is read.

While the Research Lead is still fetching pages, a background reader can already pull findings. `EarlyReader` (on when `EARLY_READER` and `LIBRARY_FILING` are on and the brief is not `collect_only`) takes each source the Research Lead adds, groups sources into windows of at most `LOCAL_WINDOW_CHARS` (42,000 characters), and asks the Analyst model for findings using the same instructions as the Analyst step. It skips social sources and any single source longer than one window. When collection ends, the Analyst step keeps the early findings only for sources that survived collection's filters, and reads only what was not read yet.

## Analyst: how findings are pulled from the sources

The Analyst (`studio.analyst`) turns sources into findings. A finding is a claim in plain language, a verbatim quote, the id of the source, a claim type and a label for who the quote is about.

### Which sources the Analyst may read

`in_period(brief, sources)` first narrows the sources to the period of the request. It keeps sources dated inside the period, up to `MAX_UNDATED = 2` undated ones, and anything the person supplied or asked for by name (files, social listening, requested, filled or reused sources). When fewer than `MIN_CURRENT_SOURCES = 4` kept sources are dated inside the period, the whole set is returned unchanged.

The period comes from the brief. When the brief holds a `window` with a `since` date, that window is used as given. `agent.launch_research` puts it there in two cases: the period chosen on the plan card (`currency.for_choice`), or the window a scheduled run passes in its arguments (`schedule._call_for`, the days since the schedule's last good run). Otherwise `currency.window` reads the period from the words of the request. The Research Lead uses the same rule, so a scheduled run searches, filters and reads over one and the same period, and the 90 day reach-back for requests with no named period does not apply to it.

### How passages are read in windows

The Analyst reads passages (called chunks) from the second brain with `secondbrain.material`, inside a character budget `ANALYST_BUDGET_CHARS` (built for 44,000 evidence tokens at `config.MAX_CTX`). With the defaults that is 161,964 characters: `secondbrain.budget_chars` takes the smaller of 44,000 tokens and the context less the reply room, the head and a margin (65,536 less 12,000, 4,000 and 512), and multiplies it by the `analysis` model's measured 4.09 characters per token with a tenth spare. On a deep run with more than 30 sources the budget is multiplied by 1.75. Passages that do not read as prose (page furniture) are dropped by `evidencequality.prose_like`.

Passages are then packed into windows of at most 42,000 characters, about 14,000 tokens, sized to fit a 32K context on a 24 GB card. A source's passages stay together. A source longer than one window is split into parts in order. Every window is one model call (`ask_window`) at `max_tokens=5000`, effort "medium", with a JSON schema.

How many findings are asked for:

| Case | Target |
|---|---|
| The request asks for a short report (`wants_short`: "short", "brief", "quick", "concise", "one-page", "two-page" before "report", "summary" and similar) | 14 in all |
| Fast depth | 26 in all |
| Deep depth with `DEEP_WHOLE_PACK` on | 1.5 per source, at least 26, at most 90 |
| One window and nothing read early | The prompt says "Return 10 to 20 findings" (8 to 12 when short) |
| Several windows | Per window: the remaining target divided by the windows, plus one, kept between 3 and 14 |

Every prompt also says to take at most three findings from one source while another relevant source has none. On a deep run the prompt adds: where a source reports what a named organization did and what came of it, take that as a finding and name the organization.

### How the quote is copied: pointing, not typing

With `ANALYST_POINTS` on (the default), the model does not type the quote. The schema `ANALYST_POINT_SCHEMA` asks for `quote_start` (the first eight to twelve words, copied exactly) and `sentences` (1, 2 or 3). Code then copies the quote from the passage with `expand_quote`: it finds the opening words in a passage of the named source, backs up to the start of that sentence, and takes that many whole sentences, at most 700 characters. When no passage holds the opening words, the quote is empty and the finding is dropped at the next check.

### The verbatim quote check

Every finding must pass one test in code before it is kept: its quote, normalised by `verify._norm`, must be found inside the normalised full text of its source. `_norm` lowers case, collapses spaces, and folds typography (curly and straight quote marks, dashes, non-breaking spaces), so the words must match exactly but the shape of a quote mark need not. Findings that fail go to `dropped_quote_not_in_source` in `findings.json`. When no finding survives, the step raises "no finding survived the verbatim-quote check" and the task fails.

Each kept finding also gets a `pointer`: `pointer_for` finds the chunk that holds the quote and stores that chunk's manifest pointer, so a citation can open the exact passage. Long quotes are then shortened by `evidencequality.trim_quote` to whole sentences that share words with the claim (limit `QUOTE_CHARS = 340`), and the shorter quote is kept only when it is still found in the source.

### Claim types

Each finding carries a `claim_type` from a fixed list in `FINDINGS_SCHEMA`: `SUPPORTED_FACT`, `DEFENSIBLE_INFERENCE` or `HYPOTHESIS`. The Writer sees the type beside each ledger entry and is told to label an inference as one.

### Who each finding is about: the scope check

After the quote check, one short model call checks who each finding is about. It runs when `config.SCOPE_CHECK` is on. Each finding has an `about` field, two to six words naming the people or organizations the quote covers, as the source identifies them. `evidencequality.scope` lists each distinct group per source and asks the `search` seat model to place each group as inside, beside or outside the population the request names. The reply room grows with the number of groups: `max(1200, 16 * groups + 400)` tokens.

- Findings about a group outside the population are left out and recorded in `left_out_of_scope`.
- Findings beside the population are kept with a `scope_note`, capped by `MAX_BESIDE_SHARE = 0.34` so they never outweigh the main group.
- When fewer than four findings would remain, or the call fails, every finding is kept.

### The subject check and the weak-source cap

Two more filters follow. First, `relevance.gate` scores each finding's claim and quote against the subject of the request, and drops findings about something else. Findings from sources the person attached, named or ticked are protected. When fewer than three unprotected findings would stay, the nearest dropped ones are put back to reach three. This filter runs only when `config.LOCAL` is on. Inside `relevance.gate`, each finding's text is its claim followed by its quote in quotation marks, and the subject is `studio.research_subject(brief)`. `localrank.scores` gives each text a meaning score against the subject with the embedding model. For the kind "finding", a score of at least `KEEP["finding"] = 0.45` is kept and a score under `DROP["finding"] = 0.30` is dropped. The scores between the two lines form a band. Unless `config.RELEVANCE_JUDGE` is set to false (`config.py` does not define it, so the judge is on), `relevance.judge` sends the band to the `analysis` seat in batches of `JUDGE_BATCH = 20` (`max_tokens=1600`, effort "low", a JSON schema, the first 760 characters of each text) and gets a score from 0 to 100 per item. An item under `JUDGE_FLOOR = 40` is dropped. An item the judge did not answer for is kept, and scores are cached per subject and text. When the embedder does not answer, nothing is dropped. The gate's report is logged as a `relevance_gate` event with stage "findings", and dropped findings go to `left_out_of_scope` with the note "not about the subject of the request". Second, a self-published page or a press release (`evidencequality.weak`) carries at most two findings; a third is left out.

### What the Analyst writes

The Analyst writes `findings.json` with `findings`, `dropped_quote_not_in_source`, `left_out_of_scope`, `population` and an `evidence` report (passages used, windows). Its one-line summary names how many findings were kept, how many were dropped, and how many are tied to a manifest passage. Each finding is also shown on the live card as soon as its quote is found in its source.

## The live view: live.json and themes while the run is working

While a research task runs, `studio.live` writes `live.json` in the task folder. It holds the sources read so far, the findings found so far, a note, and recurring two-word subjects (`recurring`: subjects named by two or more sources). The page reads this file and shows it on the task card. It asks for `taskFile(t, 'live.json')` (`web/app.js`), which is `/api/engagements/<engagement id>/files/results/tasks/<task id>/live.json`. The route is `GET /api/engagements/{eid}/files/{rel:path}` (`engagement_file` in `app.py`), the general route for files in an engagement's folder. There is no route of its own for the live view.

After each reading window, `themes_soon` groups the findings into themes in a background thread. `group_findings` embeds each claim with the Library's embedder and joins a finding to a theme when its cosine similarity to the theme's centre is at least `THEME_JOIN = 0.74`. When the embedder is not available, findings are grouped by shared words. A theme's title is the most central claim that states no figure (`theme_name`, at most 16 words). Up to `THEMES_SHOWN = 8` themes are shown. No extra model call is made.

## Reflection: the extra search on a deep run

On a deep run, `studio.reflect` checks whether the findings cover what the brief asked for. It runs when `REFLECTION` is True, depth is deep and the brief is not `evidence_only`.

1. It takes the brief's success criteria and drops the ones about form (`verify.subject_criteria`: criteria that mention verbatim, cited, attribution, word count and similar, or that start "every finding").
2. `uncovered` finds criteria no finding speaks to. A finding speaks to a criterion when it shares at least two, and at least a third, of the criterion's content words.
3. For at most two uncovered criteria, it runs the Research Lead again at fast depth with the criteria added to the goal ("Research Lead (again)"), then the Analyst on the new sources only ("Analyst (again)").
4. It merges the new findings and records a `reflection` block in `findings.json`.

There is one round only. When nothing is uncovered, or the second search finds no new source, nothing changes.

## Remembering the run

After extraction, `remember_run` writes one short note to the engagement's memory: the date, the goal, the count of findings and sources, and up to five theme names. Later chat in that engagement starts from it. It never raises.

## Depth: fast versus deep

Depth decides how much is read and whether a second model reviews the report. `studio.depth_of(brief)` returns "fast" or "deep":

1. The brief's `depth` field when it is "fast" or "deep" (set from the plan card).
2. Else "deep" when the request, goal or constraints match `_DEEP`: deep, detailed, in-depth, thorough, exhaustive, comprehensive, rigorous, peer-review, second opinion.
3. Else `config.DEFAULT_DEPTH` (environment `IA_NEXT_DEPTH`, default "fast").

| | Fast | Deep |
|---|---|---|
| Findings target | 26 (14 when short) | 1.5 per source, 26 to 90 |
| Analyst budget | Normal | 1.75 times, when more than 30 sources |
| Named-organization findings asked for | No | Yes |
| Reflection round | No | Yes, one round, two criteria at most |
| Checks in code | Yes | Yes |
| Review by a second model | No | Yes |

## The cross-vendor reviewer

The reviewer is a model from a different publisher than the model that wrote the report. `verify.judge_model_for(author_model)` compares `config.vendor_of` of the verifier seat's primary with the author's. `vendor_of` maps a model name to its publisher: "nemotron" to nvidia, "qwen" to alibaba, "ornith" to ornith, "minicpm" to openbmb. The Writer is Qwen (alibaba), so the judge is Nemotron (nvidia). When the primary shares the author's publisher, the secondary is used.

The cost is real: the judge is a second 18 GB model, so each review means loading it and then loading the writer again. That is why fast depth skips it.

## Writer: the evidence ledger and blocks

The local Writer (`localwriter.write`, called from `studio.writer` because `config.LOCAL` is True) never copies a quote. The reason is recorded in the module: the first local report retyped its quotes and changed their punctuation, and stated two figures outside any quote.

### The evidence ledger E1..En

`ledger_of(findings)` numbers the verified findings `E1`, `E2`, and so on. Each line the model sees holds the entry id, the source id and title, the claim type, the claim and the quote. In stepped writing a line also carries marks: "same publisher as [S#]: one source, not independent support", "about: <group> (not the population the goal names)", and "self-published source" or "press release source".

### Blocks

The model returns JSON, not prose. A report is a title, a summary and sections. Each section has a heading, an implication and blocks. Each block has `text` (the model's own paragraph), `evidence_ids` (at least one ledger id) and `quote_ids` (which quotes to show under it). The JSON schema lists the valid ids as an enum, so the model cannot cite evidence that does not exist.

The Writer's instructions (`localwriter.SYSTEM`, or a promoted version from `skills.active_text("local_writer", ...)`) tell it to lead with the answer, write three to five sentences per block, never type a figure or a quotation mark, name the group an entry is about, treat entries from one publisher as one source, never turn two things reported together into cause and effect, and write headings as short conclusions in sentence case.

### Stepped writing

When `config.REPORT_STEPS` is on and the ledger has at least six entries, the report is written in steps (`write_in_steps`):

1. One planning call (`_plan_report`, `max_tokens=2500`, effort "medium") returns the title, the summary and five to eight sections (three or four for a short report), each with the ledger entries it will be written from.
2. `assign` puts every ledger entry in exactly one section. An entry named twice stays in its first section. An entry left out joins the section that already holds its source, else the section with the fewest entries, never the last (the recommendation).
3. One call per section (`_write_section`, `max_tokens=3000`, effort "medium", two attempts) writes that section from its own entries. The number of blocks asked for is half the entries, between 2 and 5.
4. `_own` cleans each piece of model text: it runs `prose.scrub`, replaces "the audience" with "decision makers", and removes working words such as "the ledger shows".

With fewer than six entries, or with `REPORT_STEPS` off, the report is one call of up to `WRITE_TOKENS = 12000` tokens at effort "high". If that single-call report uses fewer than two thirds of the entries, it is written once more with the missing ids named, and the version that uses more entries is kept.

### Lessons in the head of the prompt

Before writing, `_lessons` asks `lessons.writer_lines("research_report")` for lessons learned from earlier repairs. A lesson is a rule text plus up to two real "written before" sentences that the figure repair had to fix. The text is added to the head of every writing prompt. The rules used are stored (`last_lessons`) and written to `verification.json` under `lessons`, so each lesson can be judged on the reports written with it.

### check_prose: the test on each block's own words

`check_prose(text, source_titles)` returns the reason a block cannot ship, or an empty string. It fails a block that:

- is empty;
- contains a quotation mark;
- contains an em-dash;
- contains a phrase from `verify.SLOP` or `verify.META`;
- states a number in digits that is not a year (source titles are blanked first);
- states a spelled-out figure (`studiokit.spelled_figures`);
- states a ratio such as "four to one".

Failing blocks are rewritten in one extra call, each with its failure named. A rewritten block that passes replaces the old one. A block that still fails is emptied when other passing blocks carry all its evidence; otherwise it stays and the reason is listed under `open` in the `local_writer` event.

### render: code builds the Markdown

`render(doc, ledger, sources)` produces the report. Code writes:

- the title and the summary (the summary is left out if it fails `check_prose`);
- "The figures at a glance": up to six quotes that carry a figure and are at most 260 characters, one per source first, shown only when there are at least three;
- each section heading in sentence case (`_sentence_case`);
- each block's text followed by its `[S#]` citations, computed from its evidence ids;
- each quote, once, as a `>` line: who reported it and when (`_reported_by`, for example "Publisher, November 2026: "), the quote in straight double quotes with inner quote marks turned into single marks, and its `[S#]`;
- "What to do: " plus the section's implication, when it passes `check_prose`;
- "The evidence at a glance": a table with one row per section (conclusion, what to do, whose evidence, sources), when there are at least three sections;
- "Sources": each cited source with its title, date or "undated", a weak-source label when it applies, and its URL.

## Writer and Verifier: write_and_verify step by step

The last step of a research task, "Writer and Verifier", is the inner function `write_and_verify`. It writes, checks, repairs once and keeps the better version.

1. The Writer produces a draft. It is saved as `report.draft.md` so the work survives a failed check.
2. `verify.deterministic(draft, sources)` runs on the writer's own draft. This result, `f0`, is what lessons are judged on.
3. `fix_figures` runs `figurefix.in_run` on the draft. The card says "moved N figures into their sources' own words" when anything changed.
4. `verify.deterministic` runs again on the repaired draft: `f1`.

What happens next depends on depth.

### Fast depth

`review` returns an empty verdict with score 1.0 and no judge model. When `f1` is not empty, the Writer is called once more with the findings as feedback ("- rule: detail" per line) and the previous draft. The rewrite gets the figure repair and the code checks again. It is kept only when its score is higher and `figurefix._better` holds: fewer problems in total and no kind of problem more often than before.

In stepped mode a repair does not rewrite the whole report. `localwriter.locate` matches each feedback line to the sections of the last report by looking for runs of six words (or quoted fragments of 20 characters or more). Only the named sections are written again. When any feedback line matches no section, the whole report is written again.

### Deep depth with the review after delivery (the default)

When depth is deep, `REVIEW_AFTER` is on and `IA_NEXT_KEEP_READY` is not "0", the report reaches the person before the second model reads it:

1. Points found by code are repaired now, on the model already loaded (one rewrite, kept only when `_better`).
2. `verification.json` is written with `"review": "running"` and a pending judge.
3. `report.md` is written and the task becomes done. The summary says an independent review from another vendor is running.
4. `review_later` starts in a thread named `review-<tid>`.

`review_later` records a `review_started` event, runs `verify.judge` on the delivered text, and, when the judge fails an item or code findings remain, asks the Writer for one repair, runs the figure repair, the code checks and the judge again, and keeps the repaired version only when its score is higher. When the report is replaced, the delivered version is kept as `report.v1.md`. It rewrites `verification.json` with `"review": "done"` and `"kept"`, updates the card's summary ("reviewed by <model>", "repaired after the review", "N open findings"), publishes the files, records `review_done` and runs the scorecard again. If the review fails, a `review_failed` event is recorded and the summary says the independent review could not run. `GET /api/busy` lists running reviews so a rebuild waits for them.

### Deep depth with the review inside the run

When `REVIEW_AFTER` is off, the judge reads the draft inside the step. The first draft's score is compared with one repair's score, and the repair is kept only when it scores higher and brings no new kind of problem.

### What is published

When the step ends, `_publish` copies `sources.json`, `findings.json`, `brief.json`, `verification.json` and `report.md` from the task folder to the engagement's `results/` folder. Those engagement-level copies are the latest successful ones, which decks and other outputs read. A failed run never replaces them.

## The checks in code: verify.deterministic rule by rule

`verify.deterministic(text, sources)` is the first rung of verification. It uses no model and returns a list of findings, each `{"rule", "detail"}`. An empty list means the report passed.

| Rule | What it checks | What is exempt |
|---|---|---|
| `em-dash` | No em-dash character in the writer's own words. | Text inside quotes, the Sources list, and a source's own title. |
| `slop` | None of the phrases in `SLOP` appears in the writer's own words. | Text inside quotes. |
| `meta-narration` | None of the phrases in `META` appears. | "to summarize" used as an ordinary verb; only a sentence opener followed by a comma or colon counts. |
| `unknown-citation` | Every `[S#]` in the text is a collected source. | |
| `no-citations` | There is at least one `[S#]` when sources exist. | |
| `quote-not-in-source` | Every quoted span of 12 to 600 characters is found in the source cited within 40 characters after it, or in any cited source when no citation follows. | The quote's own closing punctuation. Typography is folded by `_norm`. |
| `naked-number` | No figure stands outside a quote, in digits or spelled out. | Headings, URLs, the Sources list, years, single digits, source titles and publisher names (`strip_references`), and codes, labels, timepoints and dates (`studiokit.without_labels`). |

A `naked-number` finding names the sentence that holds the figure and the figure itself.

### The SLOP and META lists

`verify.SLOP` holds 34 banned phrases of three kinds: corporate cliches (for example "paradigm shift", "best-in-class", "low-hanging fruit"), stock filler openers (for example "it's worth noting", "at the end of the day"), and inflated words (for example "unprecedented", "tapestry", "multifaceted"). `verify.META` holds 12 phrases that refer to the document or the research process, for example "this report", "in conclusion", "research shows" and "more research is needed". The same two lists are used by `localwriter.check_prose`.

## The reviewing model: verify.judge

`verify.judge(text, brief, sources, author_model, ledger)` is the second rung. The judge scores a checklist, one pass or fail per item with a reason.

- The checklist (`checklist_for`) has five fixed items: answers the goal in the opening paragraph; every factual claim is supported by a cited passage and does not go beyond it; names who acts; states uncertainty by narrowing claims, never with QA notes; plain, literal language. Up to five of the brief's subject criteria are added. A brief with its own `checklist` uses that instead.
- The judge reads the first 20 sources in full when their joined text is at most 30,000 characters. Otherwise it reads `cited_excerpts`: the first 600 characters of each source plus about 700 characters around each quote the report attributes to it.
- The document is cut at 30,000 characters. The reply must follow `JUDGE_SCHEMA`, with room for 4,000 tokens. A reply that is not JSON is retried once. Two failures raise a `ProviderError`.
- The score is the share of items passed.

### Code overrides the judge where code knows the answer

`anchor_to_code` replaces the judge's verdict on two items with the result of the code checks. The item containing "supported by a cited source" fails when code found `quote-not-in-source` or `unknown-citation`. The item containing "Plain, literal business language" fails when code found `slop`, `meta-narration` or `em-dash`. The judge's own answer is kept as `judge_said`. The module records why: in a planted-defect test the judge passed an invented quote on three reports of three while code caught all of them.

### The score

`verify.score(findings, verdict)` is the judge's score minus 0.05 for every code finding, rounded to three places. It is used only to compare a draft with its repair.

### Measuring the judge: judge_vs_code and calibration

`verify.judge_calibration` reports how far the judge can be trusted. It has three parts:

- Agreement with the owner. It reads `scorecard` events for judge scores and `task_feedback` events for accept or reject. The judge "passes" a task at `JUDGE_PASS = 0.6`. Agreement is the share of graded tasks where the two match.
- `judge_vs_code`. For every judged report it reads `verification.json` and compares the judge's own verdict (`judge_said`) with the code checks on the same draft, for the first draft and the final draft, on the two anchored criteria. It counts agreements, cases where the judge passed what code found wrong, and cases where the judge failed what code found clean.
- `planted_defects`. The summary of the last run of `scripts/judge_fault_injection.py`, read from `judge_faults.json` in the data folder.

`check_calibration` runs in the idle pass (`schedule.py`). Once at least `CALIBRATION_MIN = 5` cases exist and agreement is under `CALIBRATION_FLOOR = 0.7`, it files a papercut that names the gap.

## Shared evidence checks: studiokit

`studiokit.py` holds the evidence checks other studio outputs share (audio overview, mind map, data table, infographic), and two rules the report pipeline uses.

- `norm` lowers case, folds typographic quotes and dashes, and drops outer punctuation.
- `load_material` returns the goal, sources and passages for a request, and gives each passage a pointer (a local one, `<source>#local<i>`, when the manifest has none).
- `passages_xml` formats passages for a prompt, each tagged with pointer, source id and title, cut at 2,500 characters.
- `check_quote(quote, pointer, by_ptr)` returns verified evidence only when the quote (at least 6 characters after normalising) is inside the passage at that pointer. A quote copied across a table row narrows to its longest cell (`verify.narrow_table_quote`).
- `check_evidence` keeps one verified entry per pointer.
- `numbers(text)` returns every figure: typed in digits, or spelled out, as digits.
- `spelled_figures(text)` finds figures written in words: a number word with a measure ("seven percent", "one hundred million dollars"), a ratio ("four-to-one"), or a compound number of 21 or more ("twenty five"). A lone small number word ("two voices") is not a figure.
- `numbers_supported(text, haystacks)` is true when every number in the text also appears in a verified quote or cited passage.
- `without_labels(text)` blanks out things that hold digits but are names, not statistics: codes ("PP405", "GLP-1"), labels ("Phase 2a", "Norwood IV-V"), timepoints ("at week 24"), dates and quarters ("22 September 2026", "Q3", a year). `has_figure` is true when a number is left after that. The naked-number rule, the figure repair and the theme titles all use this one rule.

## The figure repair: figurefix

The figure repair moves a number the writer stated in its own words into the source's own words. It is code only, with no model call. `FIX_VERSION = 2` and it handles `KINDS = ("research_report",)`.

### What the repair does to one sentence

`repair_markdown(md, sources)` walks the report line by line. It skips headings, quote lines, table rows, the Sources list and lines with no figure. For each sentence that states a figure (`_figures`, the same reading as the naked-number rule):

1. If the figure only counts a group already described ("the entire cohort of 78 participants", "all 78 adults"), `_group_count_free` removes the count and keeps the sentence.
2. Else `_carriers` looks for one or two source sentences that hold every figure. Sources the paragraph cites are searched first, then every other source the run read. The source sentence is trimmed to between `QUOTE_MIN = 40` and `QUOTE_MAX = 320` characters, cleaned of page furniture such as a byline, and must have at least six words, no URL and no table bar. When found, the writer's sentence is removed and the source sentences are added under the paragraph as quote lines with who reported them and the `[S#]`.
3. Else, when no source holds the figure and the paragraph has another sentence, the sentence is removed.
4. Else the sentence is left as written and listed as open, for review. A figure that a source does hold is never deleted to clear the rule.

A source the paragraph did not cite, used as a carrier, is added to the Sources list.

### The same-subject rule

A carrier must be about the same thing as the claim, not only hold the same number. `_same_subject` requires at least `MIN_SHARED = 2` shared content words between the sentence and the quote, and a share of the sentence's words of at least `CITED_OVERLAP = 0.2` for a cited source or `UNCITED_OVERLAP = 0.35` for an uncited one. When the sentence names an entity (a capitalised name that is not its first word or a generic word), that name must appear in the quote or in the source's title, publisher, URL or text. The rule was added after a live repair placed a quote about one subject under a sentence about another because only the number matched.

### When a repair is kept

The whole repaired report is kept only when `_better(after, before)` holds on the code checks: fewer problems in total, and no kind of problem more often than before. Otherwise the report comes back unchanged with a `rejected` note.

### Where the repair runs

| Place | Function | Trigger |
|---|---|---|
| Inside the run | `in_run` | Right after every writer call in `write_and_verify` and `review_later`. An error inside it never breaks the report. |
| While the computer is idle | `idle_repair` | A step of the idle pass in `schedule.py` ("report repairs"). It looks at up to `IDLE_PER_PASS = 4` finished reports, newest first, whose `figure_fix_version` is below `FIX_VERSION` and that were not undone. |
| On request | `repair_task(tid, by="person")` | The "Fix these points" button, `POST /api/tasks/{tid}/repair`. |

`repair_task` works on a finished report in place. Before the first change it saves `report.before-repair.md` and `verification.before-repair.json`. It rewrites `report.md`, updates `verification.json` (the code findings, `figure_fix_version`, a `repairs` list, and the score when a judge verdict exists), corrects the open count in the task summary without changing when the work was made, publishes the files, records a `report_repaired` event and runs the scorecard again. An idle repair that changed something also posts a notice that says what was fixed and that Undo puts the earlier version back.

### Undo

`undo(tid)` (`POST /api/tasks/{tid}/repair/undo`) puts back the version saved before the first repair, deletes the two "before-repair" files, marks `verification.json` with `undone` so the idle pass leaves the report alone, marks the lessons from that task as undone (`lessons.mark_undone`), and records `report_repair_undone`.

### Repairs become lessons

Each fixed sentence is recorded with `lessons.record("naked-number", kind, before, after, quote, tid)`. The Writer is shown those examples on later reports, as described under "Lessons in the head of the prompt".

## Citation lines on finished pages: citations.py

`citations.py` completes the Sources list of a finished HTML page. `store.update_task` calls `citations.on_done(tid)` whenever a task becomes done. It runs when `config.CITE_PAGES` is on, the result is an `.html` file, the kind is not in `SKIP_KINDS = ("prototype",)` and the page has `id="src-..."` rows.

- `publication(source)` is the publisher field, or the part of the title before its colon when the publisher is a bare web address.
- `published(source)` is the date as "12 November 2026".
- `enrich` adds to each Sources row a small line with the publication, the date or "undated", and a link to the original.
- `built_on` adds one line above the list: "Built on N of the M sources this engagement holds", the checked findings, the number of publications and the span of dates, plus a note when the evidence is thin for the depth level.

It never changes a claim, a quote or a number, and never raises. A research report's result is `report.md`, so this step applies to the HTML outputs built from the same evidence, not to the Markdown report itself, whose Sources list `localwriter.render` writes.

## The house word list in code: prose.py

`prose.scrub(text)` repairs model-written text before anything is scored or shown. It replaces em-dashes with a comma, removes mathematical bold and italic letters, and applies a list of swaps: for example "utilize" to "use", "leveraging" to "using", "robust" to "strong", "serves as" to "is", "paradigm shift" to "change". It removes words such as "unprecedented" and openers such as "it is worth noting that". It strips process references ("the research shows that") and keeps the claim. Sentence starts are capitalised again, except after an abbreviation.

`prose.found(text)` lists banned words still present, including ones that cannot be swapped safely (for example "tapestry", "testament", "in conclusion"). Quotes are never passed through `scrub`. In the report pipeline, `localwriter._own` calls `scrub` on every title, summary, heading, implication and block.

## The studio standard: craft.py

`craft.py` holds five text blocks that describe the decisions an expert makes: `CREATIVE_DIRECTION`, `UX`, `UI`, `GRAPHIC_DESIGN` and `AI_EXPERIENCE`. `STANDARD` joins all five. `EDITORIAL` joins creative direction, graphic design and a "Reader's task" line for written documents. They are added to the prompts in `localartifact.py`, `protokit.py` and `prototype.py`. The research report's Writer does not read them.

## The scorecard: every check on a finished task

`scorecard.py` scores every finished task in code. `store.update_task` starts `scorecard.run(tid)` in a background thread when a task becomes done and `SCORE_ON_DONE` is on. The result is a list of named checks. The judge's score is one more value on the scorecard, never the verdict.

### Hard and soft checks

A check is hard when its name is in `HARD`. A failed hard check marks the task "Needs review". A failed soft check is reported only.

| Check | Hard | Applies to | Passes when |
|---|---|---|---|
| `page_well_formed` | Yes | HTML pages | No control characters. |
| `footnotes_close` | Yes | HTML pages with footnotes | Opened and closed `<sup>` counts match. |
| `no_empty_blocks` | No | HTML pages | No empty paragraph or table cell. |
| `no_cut_sentences` | Yes | Slides | No text ends on an ellipsis. |
| `slides_fit` | Yes | Slides | No slide overflows, runs into the footer or is wider than its box (measured by the renderer's `/fit`). Soft and passed when the renderer cannot be reached. |
| `slide_text_size` | Yes | Slides | No text under `SLIDE_MIN_PX = 20` (10 pt). |
| `repeated_titles` | No | Slides | Every title appears once. |
| `no_repeated_slides` | Yes | Decks | No repeated slide title in `deck.json` (Sources slides excepted). |
| `pptx_text_size` | Yes | Decks with `deck.pptx` | No text run under `PPTX_MIN_PT = 10.0` (the brand lockup excepted). |
| `quotes_in_sources` | Yes | Tasks with `verification.json` or `journey.json` | No `quote-not-in-source` finding. |
| `figures_in_quotes` | No | Tasks with `verification.json` | No `naked-number` finding. |
| `sources_current` | Yes | All but video transcripts | The share of sources inside the request's period meets the bar (`currency.RESEARCH_BAR = 0.8`, or all of them when the period is strict). |
| `no_internal_text` | Yes | Pages and Markdown reports | No file pointer, raw JSON, internal task or engagement id, or model file name is visible. |
| `source_quality` | No | Research, themes, decks and similar | At least 60 percent of graded sources are strong and at most two are weak. |
| `packs_used` | No | Same | Every data pack the person chose has a source in the evidence. |
| `population_scope` | No | Same | Findings about neighbouring groups are at most a third (or two). |
| `source_spread` | No | Same, with 8 or more findings | No source carries more than 40 percent of findings and at least four sources are used. |
| `transcript_files` | Yes | Video transcripts | TXT, Markdown, SRT, VTT and JSON files are present. |
| `subtitle_lines` | No | Video transcripts | No subtitle line is longer than `CUE_MAX_SECONDS = 8.0`. |

For a research report the checks that apply are `quotes_in_sources`, `figures_in_quotes`, `sources_current`, `no_internal_text`, `source_quality`, `packs_used`, `population_scope` and `source_spread`.

### What run does

`scorecard.run(tid)`:

1. Scores the task (`score`).
2. When a hard check failed, calls `rework.run` once, which repairs what code can repair (deck failures) and scores again.
3. Writes `scorecard.json` beside the result.
4. Records a `scorecard` event with the hard and soft failures, the pass count and the judge score.
5. Updates the summary: adds "Repaired after the checks: ..." when a rework fixed something; puts "Needs review (check names)." at the front when a hard check failed; removes or corrects that mark when a later scoring passes.
6. Writes the task's line in episodic memory (`memory.episode`) and calls `improve.maybe_run`.

It never raises.

### VERSION and rescore

`scorecard.VERSION = 3` is raised whenever a check changes. `rescore_stale` runs in the idle pass ("scorecard rescore"). It scores again up to `RESCORE_PER_PASS = 6` finished tasks, newest first, whose saved scorecard failed a hard check under an older version, and records a `scorecards_refreshed` event. The person can also score a task again with `POST /api/tasks/{tid}/score`.

## Files written per research task

Each task writes into its own folder, `/data/engagements/<engagement id>/results/tasks/<task id>/`. On success, selected files are copied to `/data/engagements/<engagement id>/results/`.

| File | Written by | Holds |
|---|---|---|
| `brief.json` | Brief Lead | The brief as the run received it. |
| `sources.json` | Research Lead | Sources with full text, queries, data packs, period, currency and quality. |
| `live.json` | `studio.live`, `update_live_themes` | Sources and findings so far, recurring subjects, live themes, a note. |
| `findings.json` | Analyst (and `reflect`) | Kept findings, findings dropped for a quote not in its source, findings left out of scope, the population, the evidence report, a reflection record. |
| `report.draft.md` | `write_and_verify` | The Writer's first draft, before the figure repair. |
| `report.md` | `write_and_verify`, `review_later`, `figurefix` | The report the person reads. |
| `report.v1.md` | `review_later` | The delivered version, kept when the review replaced it. |
| `verification.json` | `write_and_verify`, `review_later`, `figurefix` | Score, code findings, judge verdict, repair rounds, which version was kept, the first draft's findings, figure repairs, lessons used, `figure_fix_version`, review state. |
| `report.before-repair.md`, `verification.before-repair.json` | `figurefix.repair_task` | The version before the first idle or requested repair, for Undo. |
| `scorecard.json` | `scorecard.run` | The checks, the judge score, the failed hard checks, the version. |

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `BRIEF_FIELDS` | audience, goal, scope, structure, constraints | `studio.py` | The fields a brief must have. |
| `LOCAL_WINDOW_CHARS` | 42,000 | `studio.py` | Characters of passages per Analyst call. |
| `ANALYST_BUDGET_CHARS` | From `secondbrain.budget_chars("analysis", evidence_tokens=44000, ctx=config.MAX_CTX)` | `studio.py` | Total characters of passages the Analyst reads. |
| `ANALYST_POINTS` | On (`IA_NEXT_ANALYST_POINTS`) | `studio.py` | The Analyst points to a quote's start; code copies it. |
| `EARLY_READER` | On (`IA_NEXT_EARLY_READER`) | `studio.py` | Findings are pulled while sources are still being fetched. |
| `MAX_UNDATED` | 2 | `studio.py` | Undated sources a dated run may keep. |
| `MIN_CURRENT_SOURCES` | 4 | `studio.py` | Sources needed inside the period before older ones are set aside. |
| `THEME_JOIN` | 0.74 (`IA_NEXT_THEME_JOIN`) | `studio.py` | Similarity needed for a finding to join a live theme. |
| `THEMES_SHOWN` | 8 | `studio.py` | Live themes shown. |
| `REFLECTION` | True | `studio.py` | Deep runs search once more for uncovered criteria. |
| `REVIEW_AFTER` | On (`IA_NEXT_REVIEW_AFTER`) | `studio.py` | A deep report is delivered before the second model reviews it. |
| `CHECKPOINTS` | Research Lead: sources, Analyst: findings | `studio.py` | Steps read back after a restart. |
| `DEFAULT_DEPTH` | "fast" (`IA_NEXT_DEPTH`) | `config.py` | Depth when the request names none. |
| `SCOPE_CHECK` | On (`IA_NEXT_SCOPE_CHECK`) | `config.py` | The "who each finding is about" call. |
| `DEEP_WHOLE_PACK` | On (`IA_NEXT_DEEP_WHOLE_PACK`) | `config.py` | Deep runs scale findings with sources read. |
| `REPORT_STEPS` | On (`IA_NEXT_REPORT_STEPS`) | `config.py` | The report is planned, then written a section per call. |
| `CITE_PAGES` | On (`IA_NEXT_CITE_PAGES`) | `config.py` | Sources rows on HTML pages are completed. |
| `WRITE_TOKENS` | 12,000 | `localwriter.py` | Reply room for a single-call report. |
| `MAX_BESIDE_SHARE` | 0.34 | `evidencequality.py` | Cap on findings about neighbouring groups. |
| `QUOTE_CHARS` | 340 | `evidencequality.py` | Length a shown quote is trimmed to. |
| `JUDGE_PASS` | 0.6 | `verify.py` | Judge score counted as a pass in calibration. |
| `CALIBRATION_MIN` | 5 | `verify.py` | Cases needed before agreement is judged. |
| `CALIBRATION_FLOOR` | 0.7 | `verify.py` | Agreement below this files a papercut. |
| `FIX_VERSION` | 2 | `figurefix.py` | Marks which reports the repair has looked at. |
| `QUOTE_MIN`, `QUOTE_MAX` | 40, 320 | `figurefix.py` | Length of a carrier quote. |
| `CITED_OVERLAP`, `UNCITED_OVERLAP`, `MIN_SHARED` | 0.2, 0.35, 2 | `figurefix.py` | The same-subject rule. |
| `IDLE_PER_PASS` | 4 | `figurefix.py` | Reports the idle repair looks at per pass. |
| `VERSION` | 3 | `scorecard.py` | Scorecard version; a change triggers rescoring. |
| `RESCORE_PER_PASS` | 6 | `scorecard.py` | Tasks rescored per idle pass. |
| `SCORE_ON_DONE` | On (`IA_NEXT_SCORE_ON_DONE`) | `store.py` | Every finished task is scored. |
| `MIN_REPORTS`, `EXAMPLES_SHOWN` | 3, 2 | `lessons.py` | Reports before a lesson is judged; examples shown to the Writer. |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/api/tasks/{tid}` | The task record: status, summary, steps, result path. |
| GET | `/api/tasks/{tid}/report` | The finished report as plain text. |
| GET | `/api/tasks/{tid}/verification` | The task's `verification.json`, or `{"verified": false}` for older work. |
| POST | `/api/tasks/{tid}/repair` | "Fix these points": runs `figurefix.repair_task` now. |
| POST | `/api/tasks/{tid}/repair/undo` | Puts back the version before the first repair. |
| POST | `/api/tasks/{tid}/feedback` | Records the owner's accept or reject, used by judge calibration. |
| POST | `/api/tasks/{tid}/score` | Scores a finished task again with today's checks. |
| GET | `/api/tasks/{tid}/process` | How the work was made: stages, models, calls, queries. |
| GET | `/api/tasks/{tid}/timeline` | Seconds spent per step. |
| POST | `/api/tasks/{tid}/stop` | Stops a running task. |
| POST | `/api/tasks/{tid}/retry` | Runs a failed or stopped task again with the same brief. |
| GET | `/api/judge/calibration` | Judge agreement with the owner and with code, and planted-defect results. |
| GET | `/api/lessons` | Lessons the Writer is shown and their measured effect. |
| POST | `/api/lessons/{rule}/{kind}/{action}` | Turns a lesson on or off. |
| GET | `/api/busy` | Everything a restart would end, including reviews still running. |

## Known limits and failure handling

- A brief with a missing field fails the task at the Brief Lead.
- When no finding passes the verbatim quote check, the Analyst raises and the task fails. Nothing is written from unverified quotes.
- A window whose reply is not valid JSON yields no findings and the run goes on to the next window.
- An `EarlyReader` window that fails is logged (`early_reader_window_failed`) and its sources are read by the Analyst step instead.
- The scope check keeps every finding when its call fails or when fewer than four would remain. The subject check never leaves fewer than three unprotected findings.
- There is one repair round per report inside the run. A repair is never kept when it scores lower or adds a new kind of problem.
- A block that fails `check_prose` twice stays in the report when it is the only carrier of its evidence. The failure is recorded, not hidden.
- The figure repair cannot fix a figure when no clean source sentence about the same subject holds it. That sentence stays and is listed as open.
- The judge reads at most 20 sources and 30,000 characters of the document. Past 30,000 characters of source text it reads excerpts.
- When the judge returns no JSON twice inside the run, the step fails. In the review after delivery the same failure is caught: the report stays as delivered and the summary says the review could not run.
- A restart ends a review thread. `GET /api/busy` lists running reviews so a rebuild can wait.
- The live view, the memory note, the citation lines and the scorecard never raise. A failure there leaves the report untouched.
- `figures_in_quotes` is a soft check, so a report with a figure outside a quote is flagged on its card but not marked "Needs review" by that check alone.
- Reflection runs one round for at most two criteria.

## Questions this chapter answers

1. What are the steps of a research report? Brief Lead, Research Lead, Analyst, an optional reflection round on deep runs, then Writer and Verifier, all run by `studio.run_research_task`.
2. Which model writes the report? The `artifact` seat, whose primary is `qwen3.8:27b-q4_K_M`. The same model plans searches and extracts findings.
3. Which model reviews the report? The `verifier` seat's primary, the Nemotron model from NVIDIA, because its publisher differs from the writer's. It runs only on deep requests.
4. How do I know a quote in a report is real? Code checks every Analyst quote against the full text of its source before it is kept, code inserts the quote into the report, and `verify.deterministic` checks every quoted span again in the finished text.
5. Does the model type the quotes? No. The Analyst names the first words and a sentence count and `expand_quote` copies the text. The Writer names evidence ids and `render` inserts the quotes.
6. What is the evidence ledger? The verified findings numbered `E1` to `En`. The Writer may only cite those ids, because the JSON schema lists them.
7. Why can the writer not state a number? A number may reach the reader only inside a verbatim quote with its source. `check_prose` rejects a block with a figure, and the naked-number rule flags any that slip through.
8. What happens when the writer states a number anyway? `figurefix` replaces the sentence with the source sentence that carries the figure, shown as a quote, when that sentence is about the same subject. A figure no source holds is removed.
9. Can a wrong quote be attached during a figure repair? The same-subject rule guards against it: the quote must share at least two content words and a set share of the sentence's words, and must mention the entity the sentence names.
10. What is the difference between fast and deep? Fast runs the checks in code only. Deep reads more, asks for more findings, searches once more for uncovered criteria, and adds a review by a second model.
11. How do I get a deep run? Choose deep on the plan card, or use a word such as deep, detailed, thorough or rigorous in the request. `IA_NEXT_DEPTH=deep` makes it the default.
12. Why does the card say a review is still running after the report is ready? On a deep run the report is delivered after the code checks, and the second model reviews it in the background. The card updates when `review_later` finishes.
13. What does "Needs review" mean on a card? A hard check on the scorecard failed. The check names are listed in brackets at the start of the summary.
14. Which scorecard checks are hard? `page_well_formed`, `footnotes_close`, `slides_fit`, `slide_text_size`, `no_cut_sentences`, `no_repeated_slides`, `quotes_in_sources`, `pptx_text_size`, `transcript_files`, `sources_current` and `no_internal_text`.
15. What does "Fix these points" do? It runs the figure repair on the finished report at once, with no model call, and keeps the earlier version for Undo.
16. Can I undo a repair? Yes. Undo puts back `report.before-repair.md`, and the idle pass then leaves that report alone.
17. What are claim types? Each finding is marked `SUPPORTED_FACT`, `DEFENSIBLE_INFERENCE` or `HYPOTHESIS`, and the Writer sees the mark beside the entry.
18. How does the system stop a report about the wrong group of people? The Analyst records who each quote is about, and one model call places each group inside, beside or outside the population the request names. Outside findings are left out.
19. Where are the files of a research task? In `/data/engagements/<engagement id>/results/tasks/<task id>/`. The latest successful copies are also in `/data/engagements/<engagement id>/results/`.
20. What happens to a research task when the app restarts? It resumes. Finished Research Lead and Analyst steps are read back from `sources.json` and `findings.json`.
21. Does the judge decide whether a quote is real? No. On quote support and on banned wording, the code's result replaces the judge's verdict (`anchor_to_code`).
22. How is the judge itself checked? `judge_calibration` compares its scores with the owner's accept and reject, compares its verdicts with the code checks on the same drafts, and reports the last planted-defect test.
23. Does the writer learn from repairs? Yes. Each repaired sentence is stored as a lesson example, and the next reports show the Writer up to two of them at the head of the prompt.
24. Why are dates and "Phase 2a" not flagged as figures? `studiokit.without_labels` blanks out codes, labels, timepoints and dates before numbers are looked for.
25. When are old scorecards recalculated? When `scorecard.VERSION` changes, the idle pass rescores up to six finished tasks per pass that failed a hard check under an older version.
