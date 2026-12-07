# Memory and personalization: what is remembered about the person, where it is used, and how they control it

## In plain words

IA Next Local keeps a small notebook about the person who uses it. The person writes most of it: they say "remember that ...", answer five short questions, or type a note into the Memory panel. The app can also notice things (a choice the person keeps making on a plan card, a preference they stated in chat), but it only suggests those, and nothing it noticed is used until the person says yes. Each remembered item says where it applies: everything, one client, one engagement, or one kind of work such as decks. The person can see every item, change where it applies, edit it, forget it, switch personalization to Light or Off, and export or import the whole notebook. Everything is stored on the person's own computer, in files and a SQLite database, and only local models read it.

## Where this lives

| File | What it does |
|---|---|
| `ia_next/memory.py` | The two readable memory files (`USER.md`, `MEMORY.md`), the archive, notes for one engagement or one conversation, candidate notes and the promotion gate, versions and rollback, retirement of idle entries, forget, export and import, and one line per finished task (episodes). |
| `ia_next/beliefs.py` | One database row per remembered item (a "belief"): its words, scope, status, where it came from. Also the "remember that" route, the profile questions, noticed plan-card choices, the ledger, the Personal/Light/Off setting, preferences on plan cards and in writers, change detection, retention. |
| `ia_next/personal.py` | The person's standing context, built in code from the workspace: name, work running, work finished, approvals waiting, interests. Also the "For you" match for news stories. |
| `ia_next/smalltalk.py` | Recognizes greetings, thanks and goodbyes in code and answers them on a short prompt with no tools. |
| `ia_next/voice.py` | A writing voice per audience, made from passages the person wrote, used only after the person approves it. |
| `ia_next/blindpairs.py` | Opt-in blind comparison: one question answered with and without personal memory, shown as A and B in random order. |
| `ia_next/reviewer.py` | The background memory reviewer: every fourth turn a small local model reads the person's own words and proposes candidate notes. |
| `ia_next/dreaming.py` | The idle review of recent conversations: finds repeated patterns, proposes memory notes, merges and retirements as approval cards. |
| `ia_next/agent.py` | Puts memory into the agent's system prompt, adds scoped beliefs to a turn, answers memory requests in code before any model call, and exposes the `remember`, `forget` and `recall` tools. |
| `ia_next/plan.py`, `ia_next/store.py` | Apply preferences and voice to a plan card and copy them into the task brief. |
| `ia_next/schedule.py` | Runs the idle pass that calls dreaming, drops old conversation notes and expires old suggestions. |
| `ia_next/app.py` | The HTTP routes for all of the above. |
| `web/app.js` | The Memory flyout (tabs Remembered, Notes, Voice, History), the memory cards in chat, the ledger card, the profile card and the "Memory used" receipt. |
| `web/plan.js` | The "From your memory" row of switches on a plan card. |

## Where memory is stored on disk

Memory is stored in two places: plain files under `config.MEMORY_DIR` (which is `DATA_DIR/memory`) and tables in the app's SQLite database (`config.DB_PATH`, `DATA_DIR/ia_next.sqlite3`).

| Store | Holds |
|---|---|
| `memory/USER.md` | "About the person". The person's curated file. Cap `USER_CAP = 4000` characters. |
| `memory/MEMORY.md` | "What the agent has learned". Notes that hold for all work. Cap `MEMORY_CAP = 8000` characters. |
| `memory/MEMORY.archive.md` | Entries that left `MEMORY.md` or `USER.md` because the file passed its cap, or that were retired as idle. Each line carries the reason and the date. |
| `memory/notes.jsonl` | Candidate notes from the background reviewer, waiting at the promotion gate. Never shown to the agent. |
| `memory/forgotten.json` | Phrases the person asked to forget, kept so they are never proposed again. |
| `memory/entry_stats.json` | Per entry: first seen, use count, last used. Read by retirement. |
| `memory/audit.jsonl` | One line per remember, forget, consolidate, retire, rollback and import. |
| `memory/episodes.jsonl` | One line per finished task: what was asked, what was made, its checks, the owner's verdict. Owner folder only. |
| `memory/people/<hash>/` | The same files for a person who reaches the agent through a channel. The folder name is the first 20 hex characters of the SHA-256 of their person key. |
| table `memory_versions` | Every change to `USER.md`, `MEMORY.md`, an engagement's notes or a conversation's notes: who, why, trace id, text before and after. |
| table `memory_notes` | Notes for one engagement or one conversation (tier, scope, person, text, source, time). |
| table `beliefs` | One row per belief. |
| table `belief_flags` | Small key and value flags: the personalization mode, retention days, "offered in this conversation", "migrated", "stale told". |
| table `voice_profiles` | Voices per audience. |
| table `blind_pairs` | Blind comparisons and the person's picks. |
| `DATA_DIR/dreaming.json` | Optional steering for dreaming (overrides `dreaming.DEFAULT_POLICY`). |
| `engagements/<id>/results/tasks/<task>/dream.json` | The full result of one dreaming pass, inside the hidden engagement "IA Next learning". |

## Whose memory is it: the current person

Memory in IA Next Local is kept per person. `memory._PERSON` is a context variable whose default is `memory.OWNER` ("owner"). `agent.turn` looks up the person for a conversation with `channels.person_for(cid)` and wraps the whole turn in `memory.as_person(person)`. Every read and write in `memory.py`, `beliefs.py`, `voice.py` and `blindpairs.py` uses `memory.current_person()`, so one person's notes never steer another person's work. The background reviewer copies the context into its thread (`contextvars.copy_context()`), so its notes land in the right person's memory.

## The two memory files: USER.md and MEMORY.md

`USER.md` and `MEMORY.md` are the readable record of what applies everywhere. Each is a heading followed by entries that start with `- `. An entry ends with its source and date, for example `(source: conversation, 2026-11-29)`.

`memory.remember_now(text, source, kind, belief)` adds an entry. `kind="user"` writes to `USER.md`, anything else to `MEMORY.md`. If an existing entry already contains the text (case-insensitive), nothing is written and the result says `duplicate`. With `belief=True` the same text also becomes a told belief (see below). A system fact, such as "a recording is transcribed", uses `belief=False` and stays a plain note.

`USER.md` is the curated tier. `memory._versioned_write` raises `PermissionError` for any write to `USER.md` whose reason is not in `CURATED_REASONS` (`remember`, `forget`, `rollback`, `import`, `rescope`, `profile`). The promotion gate, retirement and dreaming can only change `MEMORY.md`.

When a file passes its cap, `memory._render` drops the oldest entries until it fits and appends them to `MEMORY.archive.md` with the reason. Nothing is deleted. The archive is still searched (see "The recall tool").

## Versions and rollback of memory files

Every change to a memory file is a version. `memory._versioned_write` inserts a row into `memory_versions` with the person, file name, time, author, reason, the trace id of the turn (`store.TRACE`), and the full text before and after. Authors seen in code are `person`, `the agent, at the person's request` (when a turn is running), `consolidate`, `retire`, `dreaming`.

A writer that drafted against an older text passes `expected_hash`. If the file changed in between, `_versioned_write` raises `memory.Conflict`. Dreaming uses this and retries once against the current text.

`memory.rollback(version_id)` writes the file back to the text it had just after that version. The rollback is itself a new version, so it can be undone too. In the Memory flyout, History tab, "Memory file versions" lists the newest changes (10 per file fetched, 12 shown) with a Restore button that calls `POST /api/memory/rollback`.

## Notes by tier and scope: engagement notes and conversation notes

Besides the two files, memory has two narrower tiers, defined by `memory.TIERS = ("engagement", "conversation")` and stored in the `memory_notes` table.

- An engagement note belongs to one engagement and is shared by everyone working on it. Example use: a client's own terms.
- A conversation note is scratch. It lasts `SCRATCH_DAYS = 7` days unless the person keeps it.

`memory.remember_scoped(tier, scope, text, source, belief)` writes one. Text is cut to `TIER_NOTE_CAP = 400` characters and must be at least three characters. A note whose text is already inside an existing note in the same scope is a duplicate. Each add or removal is also a row in `memory_versions` under the name `engagement:<id>` or `conversation:<id>`.

The system writes engagement notes too: `studio.py` records a research task's findings, and `webfiling.py` records each kept web answer in a hidden "Web answers" engagement. Those use `belief=False`, so they are workspace facts and not beliefs about the person.

`memory.keep_note(note_id)` moves a conversation note into `MEMORY.md` (source "kept from a conversation") and makes it a told belief. `memory.purge_scratch` drops conversation notes older than seven days. It runs in the scheduler's idle pass.

## Beliefs: one row per remembered item

A belief is one row in the `beliefs` table. It replaces the old idea of memory as loose bullet strings. Each belief has:

| Field | Meaning |
|---|---|
| `claim` | The words, cut to 400 characters. For a told belief these are the person's own words. |
| `told` | 1 when the person stated it, 0 when the system inferred it. |
| `source_kind` | `conversation`, `profile`, `choice` (a plan-card choice) or `reviewer` (the background reviewer). |
| `scope_kind`, `scope` | Where it applies. `beliefs.SCOPES = ("always", "client", "engagement", "kind")`. `kind` holds a tool name such as `start_deck`. |
| `status` | One of `beliefs.STATUSES`: `proposed`, `active`, `superseded`, `retracted`, `stale`. |
| `u0`, `confirms`, `corrections` | Inputs to the usefulness score. |
| `not_here` | Places where the person said "Not here". |
| `pref` | An optional structured preference, such as `{"key": "brand", "value": "nu"}`. |
| `topic` | Up to four topic words, kept even after the content is forgotten. |
| `supersedes` | The id of the older belief this one replaced. |

### Told versus noticed

A told belief starts `active` and is used at once. A noticed belief starts `proposed` and is never used until the person accepts it. `beliefs.add` enforces this: `status = "active" if told else "proposed"`.

`beliefs.add` also refuses an inferred claim on a forgotten subject. It raises `ValueError` when the claim contains a phrase from `forgotten.json`, or when every topic word of a retracted belief (two words at least) appears in the claim (`beliefs._tombstoned`).

### The usefulness score

`beliefs.utility` computes `u = (K * u0 + confirms) / (K + confirms + corrections)` with `K = 2.0`. `u0` is 0.8 for a told belief and 0.5 for an inferred one (`beliefs.U0`). A belief whose score is below `SERVE = 0.4` is kept but not used. Example: a told belief starts at 0.8. After three corrections it is 1.6 / 5 = 0.32, so it stops being used.

### How beliefs and the files stay in step

`beliefs._sync_files` keeps the readable files matching the rows. An active belief for everything has an entry in `MEMORY.md`, or in `USER.md` when its `source_kind` is `profile`. An active belief for one engagement has an engagement note. A belief for a client or a kind of work lives only in the `beliefs` table, so it cannot reach turns outside its scope.

At startup `app.py` calls `beliefs.migrate_files()` once per person. It turns the file entries the person said (sources in `beliefs.PERSON_SOURCES`, or starting with `profile:`) into told beliefs for everything. System notes are left as plain notes.

## How the person tells IA Next something

### "Remember that ...": kept by code, no model call

When a message only asks IA Next to remember something, code keeps it. `agent._turn` calls `beliefs.parse_remember(said)` before any model call. The pattern `beliefs._REMEMBER` matches openings such as "remember", "keep in mind", "don't forget", "make a note", "for future reference", "from now on" and "going forward". The message is not treated as a note when it ends with a question mark, is longer than 600 characters, starts like a task ("remember to ..." unless followed by "always" or "never"), or also asks for work (`beliefs._ALSO_WORK`: verbs such as make, write, research, or a hashtag). Those go to the model.

`beliefs.scope_hint` reads the scope from the person's words:

- "this engagement" or "this project" gives the engagement in focus.
- "for decks", "in reports" and similar (`beliefs.KIND_WORDS`) give a kind of work.
- "for <client name>", where the name is a client of one of the person's engagements, gives that client.
- Anything else gives everything.

`beliefs.keep` then writes it. A claim that starts with "I", "I'm", "my" or "me" is treated as profile and goes to `USER.md`; other everything-scoped claims go to `MEMORY.md`. The reply is "I'll remember that, for <where>. Change where it applies below, or forget it." The chat shows a "Kept in memory" card with one button per possible scope (`beliefs.scope_options`) and a Forget button. If personalization is off there, the reply adds that the item is kept but not used.

### The `remember` and `forget` tools

When the model handles the turn, it can call the `remember` tool with `kind` set to `user`, `memory`, `engagement` or `conversation`. `agent.py` routes these to `memory.remember_now` or `memory.remember_scoped`. All but `conversation` also create a told belief. The `forget` tool calls `memory.forget(match)`.

### "Get to know me": the five profile questions

`beliefs.is_profile_request` matches messages such as "get to know me", "set up my profile" or "personalize this". The agent replies in code with a card of five questions from `beliefs.PROFILE_QUESTIONS`:

| Key | Question |
|---|---|
| `role` | What do you do? |
| `clients` | Who do you do it for? |
| `makes` | What do you make most often? |
| `voice` | How do you like things written? |
| `avoid` | Anything I should never do? |

The person answers any of them. `POST /api/profile` calls `beliefs.save_profile`. Each answer becomes a told belief for everything with source `profile:<key>`, written to `USER.md`. A changed answer supersedes the old one, and the old entry leaves the file.

### Typing into the Memory panel

In the Memory flyout, Remembered tab, "Add something" takes a sentence and a scope (Everything, the engagement in focus, Only decks, Only research reports, Only documents) and calls `POST /api/beliefs`, which calls `beliefs.keep`.

## What IA Next notices, and how it asks first

IA Next Local notices things from two sources. Both produce `proposed` beliefs, and both run only when the person's own setting is Personal (`beliefs.mode_for("") == "personal"`).

### Plan-card choices

When the person starts a plan card, `plan.py` calls `beliefs.from_choices`. For each option in `beliefs.STYLE_KEYS` (`brand`, `length`, `density`, `orientation`, `format`, `render_mode`, `depth`, `period`) that the person changed from what the card offered, it adds a proposed belief scoped to that kind of work. The claim reads like "Picks <choice> (<option>) for decks". The evidence records the change. The belief also stores the structured preference in `pref`. Making the same change again raises the belief's `seen` count.

### The background reviewer's strong candidates

When the reviewer proposes a candidate with a score of at least `memory.MIN_SCORE = 0.75` that is not from untrusted content, `memory.propose` calls `beliefs.from_reviewer`, which adds a proposed belief for everything with the person's quoted words as evidence.

### The offer at the end of a reply

`agent._offer_belief` runs after a real turn. If the reply started no work and asked nothing (no plan, task, questions or belief in the trace), it calls `beliefs.offer_for(conversation)`. One proposed belief is offered when all of these hold: the setting is Personal, nothing was offered in this conversation yet, the last offer to this person was at least `OFFER_GAP` (6 hours) ago, the belief was never offered before, and it was seen at least `OFFER_SEEN = 2` times or came from the reviewer. The chat shows a "Noticed" card with the evidence, "Keep it for" plus scope buttons, and No.

- Keep calls `beliefs.accept`: status becomes `active`, `told` becomes 1, one confirm is counted, the files are synced, and conflicts are checked.
- No calls `beliefs.decline`, which retracts it. It is never suggested again.

### How long a suggestion waits

`beliefs.expire_noticed` runs in the idle pass. It deletes proposed beliefs older than the retention period, with no tombstone, so the same thing can be noticed again later. The period is 30 days by default; the person can choose 30, 90 or 0 ("Until I answer") in the Memory flyout (`beliefs.RETENTION`).

## The background memory reviewer and the promotion gate

The background memory reviewer reads only what the person said. `reviewer.after_turn` is called when a model-answered turn ends. It counts turns per conversation and, every `EVERY_N_TURNS = 4`, starts a background thread.

1. `reviewer.person_lines` collects the person's own messages. Tool results and assistant replies are excluded, so text from a web page cannot become memory.
2. `reviewer.review` sends the last eight lines to the model in `config.SEATS["fast"]["secondary"]` (MiniCPM, `hf.co/openbmb/MiniCPM5-2B-GGUF:Q4_K_M`) with a JSON schema. It asks for at most three durable facts, each with a score from 0 to 1 and the person's exact words.
3. Code checks the quote. A note whose quote does not appear in the person's lines is dropped.
4. `memory.propose` appends each survivor to `notes.jsonl`. A note containing a forgotten phrase is dropped.
5. `memory.consolidate` runs one promotion pass.

A candidate is never shown to the agent. `memory.gate` lists why a note may not be promoted. It passes only when all of these hold:

| Check | Value |
|---|---|
| Not derived from untrusted content | `untrusted` is false |
| Score | at least `MIN_SCORE = 0.75` |
| Recalls | at least `MIN_RECALLS = 3` |
| Distinct queries that recalled it | at least `MIN_DISTINCT_QUERIES = 3` |
| Source line | present |

Recalls are counted by `memory.recall`: when a query shares a word with a candidate, the candidate's count rises, but the candidate is not returned. A promoted note is appended to `MEMORY.md` with reason "promotion gate". One pass may not push out more than `MAX_LOSS = 0.25` of the entries already there; if it would, the pass is refused. After a pass, `memory.retire` runs.

## Retirement of idle entries

`memory.retire` moves learned entries that have not been used into the archive. An entry in `MEMORY.md` is retired when no recall has used it for `RETIRE_DAYS = 60` days (counted from the later of first seen and last used). The line goes to `MEMORY.archive.md` with "retired <date>: not recalled in 60 days". Entries the person stated (`(source: conversation,` or `(source: workspace,`) are never retired, and `USER.md` is never touched.

## How memory enters the agent prompt

Memory reaches the agent in four ways. They are listed in the order they are built for a turn.

### 1. The system prompt snapshot

`agent.Conversation.__init__` calls `memory.snapshot()` and formats `agent.SYSTEM` with the text of `USER.md` inside `<user_profile>` and `MEMORY.md` inside `<memory>`. Empty files show "(nothing recorded yet)".

The snapshot is refreshed when memory changes. At the start of each real turn `agent._turn` calls `conv.refresh_memory(mode)`. It compares the hash of both files (plus `:off` when the mode is off) with the hash taken earlier. If they differ, the head of the system prompt is rebuilt from the files as they are now, and an `agent_note` event says the prompt was refreshed. This is why a forgotten fact leaves the prompt on the next turn. When the mode is Off, both blocks are replaced by "(personal memory is off here; do not use or ask about personal details)".

### 2. Notes added to the message

`agent.turn` adds short lines in front of the person's message: "(Notes for this engagement: ...)" from `memory.scoped_notes("engagement", focus)`, "(Notes for this conversation: ...)", and "(Older notes from memory that may apply: ...)" from `memory.relevant_archived`, which returns up to two archived entries that share at least two words (longer than three letters) with the request.

### 3. Scoped beliefs for this turn

`agent._turn` calls `beliefs.relevant(said, {engagement_id, kind})`. It keeps beliefs that are scoped (not "always"), plus any created since the conversation began. Beliefs for everything are already in the system prompt through the files. `beliefs.prompt_block` writes them as a block that says to use them only where they change the answer and not to mention them. The block rides with the turn's message and is not stored in the conversation. `beliefs.used` raises each belief's `uses`, and a `beliefs_used` event records the ids, claims and scopes.

`beliefs.applicable` decides which beliefs fit: active ones for everything, for the engagement in focus, for its client, or for the kind of work, minus any marked "not here" for this place and any whose usefulness is below `SERVE`. `beliefs.relevant` returns all of them when there are at most `SMALL_POOL = 8`. With more, it keeps profile beliefs, beliefs whose anchor is named in the message, and beliefs whose claim is close to the message by meaning (cosine at least `RELEVANT = 0.5`, embedded by `localrank.embed`, model `qwen3-embedding:0.6b`). If the embedder fails, only profile and anchored beliefs are kept.

### 4. The recall tool

The model can call `recall`. `agent._recall` returns `memory.recall(query)` (up to six entries from `USER.md`, `MEMORY.md` and the archive that share words with the query; an archive hit scores 0.5 lower), `memory.recall_episodes` (up to three past tasks that share at least two words with the request, the same engagement first), earlier web answers, evidence and the Library. Each returned entry is counted as used through `memory.touch`.

## Receipts: "Memory used", "Not here" and "Wrong"

Every reply that carried beliefs shows which ones. In "How this answer was made", the `beliefs_used` event is drawn by `memoryReceipt` in `web/app.js` as "Memory used:" with one line per belief and two buttons.

- **Not here** calls `POST /api/beliefs/{id}/not_here` with the engagement in focus, or the kind of work when there is no focus. `beliefs.not_here` adds that place to the belief's `not_here` list and counts one correction. The belief stays and is used elsewhere. The button is shown only when the turn had an engagement or a kind of work.
- **Wrong** calls `POST /api/beliefs/{id}/wrong`. `beliefs.correct` counts a correction and then forgets the belief.

## Forgetting

Forgetting removes the content and keeps a marker so it does not return. `memory.forget(match)` needs at least three characters. It removes every entry of `USER.md` and `MEMORY.md` that contains the phrase, every engagement and conversation note that contains it, and every candidate in `notes.jsonl` that contains it. It adds the phrase to `forgotten.json`, and calls `beliefs.retract_matching`. `beliefs.retract` sets the status to `retracted`, replaces the claim with "(forgotten at your request)", and clears the evidence and source. Only the topic words stay. Entries from the archive that contain a forgotten phrase are filtered out by `memory.archived`.

## "What do you remember about me?": the ledger

`beliefs.is_ledger_request` matches short messages (under 160 characters) such as "what do you remember about me", "what have you noticed" or "show my memory". The agent answers in code. `beliefs.ledger(focus)` returns:

- **You told me**: active beliefs the person told or accepted.
- **Noticed, waiting on your yes**: proposed beliefs, with Keep and No.
- **May be out of date**: stale beliefs, with Still right and Forget.
- **From your workspace**: facts read from the stores by `beliefs.workspace_facts` (engagement titles, the newest finished work, the count of transcripts, the count of kept web answers). No model writes these.
- The personalization setting, the blind-pair tally, the voices and the retention period.

The same ledger is the Remembered tab of the Memory flyout (`GET /api/memory/ledger`). Each row opens to change where it applies, edit its words (`beliefs.supersede`: the old wording stays in history as superseded) or forget it.

## The Personal, Light and Off setting

The personalization setting has three values, `beliefs.MODES = ("personal", "light", "off")`. The default is Personal.

| Mode | What it does (from `beliefs.MODE_WORDS` and the code) |
|---|---|
| Personal | Uses what the person told IA Next and what they said yes to, wherever it applies. Noticing and offers are on. |
| Light | Uses only what the person told it directly. `beliefs.applicable` skips beliefs whose `source_kind` is `choice` or `reviewer`. Nothing is noticed or offered, and news stories get no "For you" label. |
| Off | Uses no personal memory. `beliefs.applicable` returns nothing, the system prompt's memory blocks are blanked, plan cards get no preferences or voice, and small talk drops the name and interests. Work and its status still show. |

The person's setting is stored in `belief_flags` under `mode:<person>`. One engagement can have its own setting in its `settings.personalization` ("Same as you", Light or Off in the ledger card). `beliefs.mode_for(eid)` returns the engagement's setting when it has one, else the person's. `POST /api/personalization` sets either.

## Preferences on plan cards and in writers

Preferences reach the work through the plan card. When a plan card is built, `plan.py` calls `beliefs.apply_to_plan(tool, args, eid, said_keys, props, request)`.

- A belief with a structured `pref` (a kept plan-card choice, or a told brand preference) presets that option on the card. It is skipped when the request itself stated that option, when the value is not one the tool allows, or, for brand, when the request names a brand.
- Every other applicable belief is listed, up to `MAX_PREFS = 6`.
- The approved voice for the card's audience is added (see "Voice per audience").

`web/plan.js` draws these as the row "From your memory": one switch per item, on by default. The person can switch any of them off before starting.

At Start, `beliefs.plan_preferences` removes the switched-off items and puts a switched-off preset back to its earlier value, unless the person picked that option themselves. The remaining claims are saved in the plan's turn as `preferences`, the voice header as `voice`, and `beliefs.used` counts them. `store.py` copies them into the task brief (up to 8 preferences, voice up to 900 characters). For work started without a card, `store.py` fills `preferences` from `beliefs.for_brief` and `voice` from `voice.for_brief` for the kinds in `beliefs.WRITER_KINDS`.

The writers read the brief through `beliefs.writer_line`. It returns up to two lines: "Preferences (the person's own standing instructions for this kind of work; follow them unless this request says otherwise, and never mention them): ..." and "Voice (...style only: never add a fact, date, deadline, number, name or request the material does not give): ...". It is called in `deckstudio.py`, `studio.py`, `journeymap.py` and `localartifact.py`.

## Change detection: when a belief may be out of date

A belief that may no longer hold becomes `stale`. A stale belief is not used. Detection never rewrites a belief; the person decides.

- `beliefs.detect_conflicts` runs when a belief with a structured preference becomes active. An older active preference on the same option and the same scope with a different value is marked stale, with the reason that the person said something different later.
- `beliefs.with_told_pref` gives a told belief that names a brand ("in decks use the Northeastern brand") a structured brand preference, so it presets the card and can be checked against older choices.
- `beliefs.contradicted` runs at plan Start when the person picks something else over a preset. Each time counts one correction. At `STALE_AFTER = 2` the belief is marked stale.

The person is told in two places. The ledger lists it under "May be out of date" with the reason. The next small-talk reply mentions one stale belief once (`beliefs.stale_to_mention`). "Still right" calls `beliefs.keep_anyway`: the belief is active again, one confirm is counted and corrections are reset to zero.

## The standing context: what personal.py composes

The standing context is a short set of facts about the person's workspace, composed in code by `personal.standing()`. No model guesses any of it.

| Fact | Source |
|---|---|
| Name | `personal.person_name` searches the memory files for "my name is", "call me" and similar. Empty when not given; it is never guessed. |
| Running | Up to three tasks with status running or queued. |
| Finished | Up to three tasks done in the last `FINISHED_HOURS = 36`. |
| Waiting | The number of pending approvals and what each is. |
| Interests | The titles of the most recent engagements (`INTERESTS = 12` considered, three listed). |
| Away | When the previous message was at least `AWAY_HOURS = 4` ago, how long, and up to three tasks that finished since. |

Tasks of the kinds in `personal.INTERNAL_KINDS` and tasks in hidden engagements are left out.

## Small talk answered from the standing context

Small talk is recognized in code and answered without the tool list. `smalltalk.is_small_talk` accepts a message of at most seven words that is a greeting, a "how are you", thanks or a goodbye. `smalltalk.reply` builds the standing context, adds scheduled work that finished (`schedule.overnight`) and one stale belief, and sends a short prompt (`max_tokens=200`, low effort, no tools) to `config.SEATS["orchestration"]["primary"]` (Qwen). When a studio task holds the graphics card, it uses `config.SEATS["fast"]["primary"]` (MiniCPM) on the processor, so the reply does not wait for the task. The system prompt asks for one to three short sentences that name the single most useful item and offer the next step, and forbids guessing mood or plans.

If no model answers, `smalltalk._fallback` writes the reply in code from the same facts. `smalltalk.suggestions` returns up to three chips, such as "What is waiting for me?" and "What's going on today?".

## Today's stories and the "For you" label

When the person asks what is going on today, the web answer builds story cards in `webanswer.story_cards`. It calls `personal.for_you` on each story's title and text. `personal.interests()` lists the person's recent engagements (title plus objective) and the subjects of up to `SEARCHES = 8` recent web questions. A story is labelled when its embedding is close to one of them (cosine at least `FOR_YOU = 0.55`). The label is the engagement's title or "your search: <subject>". Labelled stories are sorted first. With personalization not on Personal, or when the embedder does not answer, no story is labelled.

## Voice per audience

A voice is a set of style rules for one audience, made from the person's own writing. In the Memory flyout, Voice tab, the person names an audience and pastes up to `MAX_PASSAGES = 3` passages of at least `MIN_WORDS = 40` words each.

1. `voice.measure` counts in code: average sentence length, how often sentences open with "we", "I" or "you", contractions, questions, list lines.
2. `voice.create` asks `config.SEATS["orchestration"]["primary"]` for four to six rules about form only. Rules that ask for added content (a deadline, a call to action, a next step) are removed by `voice._ADDS_CONTENT`.
3. The voice is saved as `draft`. The person reads the rules and presses "Use this voice" (`voice.approve`), which makes it `active`. Only an active voice is used.

`voice.match(audience)` finds the voice for a piece of work: one whose audience words overlap the work's audience, else a voice named "everyone". Its header (the rules plus a "Measured:" line) goes on the plan card and into the writer's header.

"Try it blind" calls `voice.compare`: the pasted paragraph (at least 15 words) is rewritten twice, with and without the voice. `voice.no_new_facts` drops any sentence that brings a date, number, deadline or request the original did not hold. The pair is stored through `blindpairs.store_pair` with `kind="voice"`.

## Blind pairs: does memory help?

A blind pair answers one question twice so the person can judge. Nothing runs unless the person presses "Compare on my last question" in the ledger. `blindpairs.make` takes the person's newest message in the conversation, collects the beliefs that apply (`beliefs.relevant`), and calls the model twice: once with the memory, once without. If no belief applies, it returns an error, since both answers would be the same. `blindpairs._drop_tells` removes sentences that point at the memory ("you told me", "your preference"), so the pair stays blind. `store_pair` puts the two answers in random order as A and B. Only the server knows which is which.

`blindpairs.pick` saves the person's choice and returns which answer used the memory and the tally. The ledger shows "You preferred the answer that used your memory N of M times." Memory pairs and voice pairs are counted apart.

## Dreaming: the idle review that proposes memory changes

Dreaming is a batch review of recent conversations. It runs as a task with visible stages in the hidden engagement "IA Next learning". It is started by `POST /api/dreaming/run` or by the scheduler.

The scheduler loop ticks every `TICK_SECONDS = 30`. Every 20 ticks (ten minutes), when no task is running or queued, it runs `schedule.idle_pass`, which calls `dreaming.maybe_run`. That starts a pass only when at least `every_hours` (24) have passed since the last one and at least `min_new_turns` (5) new turns exist.

| Stage | Who acts | What happens |
|---|---|---|
| Gathering | code | `dreaming.gather` reads the person's turn records since the last pass (or seven days), open papercuts and failed tasks. At most `max_turns` (120) turns. |
| Reviewing | `SEATS["orchestration"]["primary"]` | Turns are batched one conversation per batch (`batch` = 6). The model returns observations with a kind, a summary, a note and quotes. `dreaming.check_evidence` keeps only quotes that appear in the turn they name. |
| Finding patterns | code | `dreaming.patterns` groups observations by kind and word overlap (at least 0.4). A pattern needs `min_occurrences` (3) pieces of evidence across `min_sources` (2) turns. |
| Organizing | `SEATS["orchestration"]["primary"]` | `dreaming.organize` finds overlapping notes in `MEMORY.md` and asks for one merged note. A merge is rejected when more than `MERGE_NEW_WORDS = 0.2` of its content words are new, or when it loses a name, a source id or the newest note's numbers. |
| Proposals | code | `dreaming.propose` makes one approval card per pattern (tool `apply_dream`). It skips notes memory already holds, forgotten phrases and proposals already waiting. |

Nothing changes until the person accepts a card. Accepting posts `{"approve": true}` to `POST /api/approvals/{aid}` (`decide` in `app.py`), the same route every approval uses. When that click turns the approval from pending to approved and its tool is `apply_dream`, `decide` calls `dreaming.apply` with the stored arguments, in the request itself, with no background thread. `dreaming.apply` then adds a note to `MEMORY.md` (source "dreaming, seen N times"), removes a note that no longer holds, merges notes, or marks a papercut triaged. Each write is a version authored by `dreaming` and uses the hash check with one retry. Dreaming cannot write to `USER.md`.

## Export and import

`GET /api/memory/export` returns `memory.export_memory()`: both files, the candidates, the forgotten phrases, version metadata, active and proposed beliefs, the mode, the retention period and the voices. The flyout saves it as `ia-next-memory-<date>.json`. `POST /api/memory/import` writes the files as new versions (so the earlier text can be restored), adds the beliefs with their status, and adds the voices.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `USER_CAP` | 4000 | `memory.py` | Characters `USER.md` may hold |
| `MEMORY_CAP` | 8000 | `memory.py` | Characters `MEMORY.md` may hold |
| `MIN_SCORE` | 0.75 | `memory.py` | Lowest score a candidate needs for promotion, and to become a proposed belief |
| `MIN_RECALLS` | 3 | `memory.py` | Recalls a candidate needs |
| `MIN_DISTINCT_QUERIES` | 3 | `memory.py` | Different queries that must have recalled it |
| `MAX_LOSS` | 0.25 | `memory.py` | Share of existing entries one promotion pass may push out |
| `SCRATCH_DAYS` | 7 | `memory.py` | Life of a conversation note |
| `TIER_NOTE_CAP` | 400 | `memory.py` | Characters in an engagement or conversation note |
| `RETIRE_DAYS` | 60 | `memory.py` | Idle days before a learned entry is archived |
| `K`, `SERVE` | 2.0, 0.4 | `beliefs.py` | Usefulness formula weight; score below which a belief is not used |
| `U0` | 0.8 told, 0.5 inferred | `beliefs.py` | Starting usefulness |
| `RELEVANT` | 0.5 | `beliefs.py` | Cosine floor for a belief to bear on a message |
| `SMALL_POOL` | 8 | `beliefs.py` | Up to this many applicable beliefs all ride along |
| `OFFER_SEEN` | 2 | `beliefs.py` | Times a choice must be seen before it is offered |
| `OFFER_GAP` | 6 hours | `beliefs.py` | Shortest time between two offers |
| `MAX_PREFS` | 6 | `beliefs.py` | Preferences listed on a card or passed to a writer |
| `STALE_AFTER` | 2 | `beliefs.py` | Contradicting picks before a preset is marked stale |
| `RETENTION` | 30, 90 or 0 days | `beliefs.py` | How long a suggestion waits; default 30 |
| `FOR_YOU` | 0.55 | `personal.py` | Cosine floor for a "For you" story |
| `INTERESTS`, `SEARCHES` | 12, 8 | `personal.py` | Engagements and web questions counted as interests |
| `FINISHED_HOURS`, `AWAY_HOURS` | 36, 4 | `personal.py` | What counts as recently finished; what counts as away |
| `EVERY_N_TURNS` | 4 | `reviewer.py` | Turns between reviewer runs |
| `MAX_PASSAGES`, `MIN_WORDS` | 3, 40 | `voice.py` | Passages per voice; words per passage |
| `DEFAULT_POLICY` | 3 occurrences, 2 sources, batch 6, 120 turns, every 24 hours, 5 new turns | `dreaming.py`, overridden by `data/dreaming.json` | When dreaming runs and what counts as a pattern |
| `MERGE_NEW_WORDS` | 0.2 | `dreaming.py` | New content a merged note may bring |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/api/memory` | Both files, plus the notes for an engagement and a conversation |
| POST | `/api/memory/remember` | Remember text as `user`, `memory`, `engagement` or `conversation` |
| POST | `/api/memory/forget` | Forget everything containing a phrase (three characters at least) |
| POST | `/api/memory/notes/{note_id}/keep` | Move a conversation note into `MEMORY.md` |
| DELETE | `/api/memory/notes/{note_id}` | Drop one note |
| GET | `/api/memory/versions` | Changes to `USER.md` or `MEMORY.md` |
| POST | `/api/memory/rollback` | Restore a version |
| GET | `/api/memory/export` | Export the person's memory |
| POST | `/api/memory/import` | Import an export |
| GET | `/api/memory/ledger` | The ledger |
| POST | `/api/memory/retention` | Set 30, 90 or 0 days |
| GET | `/api/beliefs` | List beliefs by status |
| POST | `/api/beliefs` | Keep something typed in the Memory panel |
| GET | `/api/beliefs/{bid}` | One belief with its earlier versions |
| POST | `/api/beliefs/{bid}/scope` | Change where it applies |
| POST | `/api/beliefs/{bid}/accept` | Yes to a suggestion |
| POST | `/api/beliefs/{bid}/decline` | No to a suggestion |
| POST | `/api/beliefs/{bid}/edit` | New wording |
| POST | `/api/beliefs/{bid}/forget` | Forget it |
| POST | `/api/beliefs/{bid}/not_here` | Stop using it in one place |
| POST | `/api/beliefs/{bid}/wrong` | Count a correction and forget it |
| POST | `/api/beliefs/{bid}/keep` | "Still right" for a stale belief |
| GET | `/api/beliefs-history` | Replaced, forgotten, declined and stale beliefs |
| POST | `/api/personalization` | Set the mode for the person or one engagement |
| POST | `/api/personalization/compare` | Make a blind pair |
| POST | `/api/personalization/pairs/{pid}` | Save a pick |
| POST | `/api/profile` | Save the profile answers |
| GET, POST | `/api/voice` | List voices; draft a voice |
| POST | `/api/voice/{vid}/approve`, `/retire`, `/compare` | Approve, retire, or try a voice blind |
| POST | `/api/dreaming/run` | Start a dreaming pass now |

## Known limits and failure handling

- Matching is by words in several places. `memory.recall`, `relevant_archived` and `recall_episodes` count shared words longer than three letters. They do not use embeddings, so a paraphrase with no shared word is not found.
- `memory.forget` matches by substring. A short phrase can remove more entries than intended. The result lists exactly what was removed, and file versions allow a restore.
- If the version row cannot be written, `_versioned_write` still writes the file; that change has no version to roll back to.
- `memory._render` archives entries it drops before `consolidate` checks `MAX_LOSS`, so a refused pass can still leave lines in the archive.
- If the embedder fails, `beliefs.relevant` keeps only profile and anchored beliefs when the pool is over eight, and `personal.for_you` labels nothing. The turn continues; a `beliefs_skipped` event records an error in the belief step.
- A failure while syncing a belief to the files is logged as `belief_file_sync_failed` and does not stop the change to the belief.
- Small talk falls back to a reply written by code when no model answers.
- The reviewer and consolidation swallow errors into a `reviewer_error` event. The reviewer's turn counter is in process memory, so it restarts after an app restart.
- The reviewer runs only where the model loop ends a turn. Turns that code answers (remember, ledger, profile, small talk) do not call it.
- A blind pair returns an error when no question was asked, when no belief applies, or when the model returns nothing.
- Only one dreaming pass runs at a time (`dreaming._RUN`). A failed batch or merge is logged and skipped. If memory keeps changing while a proposal is applied, the result is "the memory kept changing; try again".
- `beliefs.from_choices` and `beliefs.from_reviewer` read the person's own setting, not the engagement's.
- The cache of claim embeddings (`beliefs._VEC`) lives in process memory and is rebuilt after a restart.

## Questions this chapter answers

**What does IA Next remember about me?** What you told it (beliefs marked told), what it noticed and you accepted, notes for an engagement or a conversation, and learned notes in `MEMORY.md`. Ask "what do you remember about me?" to see the ledger.

**Where is my memory stored?** In files under `DATA_DIR/memory` (`USER.md`, `MEMORY.md`, the archive and others) and in SQLite tables such as `beliefs`, `memory_notes` and `memory_versions`. All of it is on your computer.

**What is the difference between USER.md and MEMORY.md?** `USER.md` is about you and only your own actions can change it. `MEMORY.md` holds notes for all work and can also be changed by the promotion gate, retirement and accepted dreaming proposals.

**What is a belief?** One row in the `beliefs` table: a claim, whether you told it or the system inferred it, where it applies, and its status.

**What happens when I say "remember that ..."?** Code keeps your words with no model call, picks the scope your words name, and shows a card where you can change the scope or forget it.

**Does IA Next use things it only guessed about me?** No. An inferred belief starts as `proposed` and is used only after you press Keep.

**How does IA Next notice a preference?** From a plan-card choice you changed (`beliefs.from_choices`) or from a strong candidate the background reviewer found in your own words (`beliefs.from_reviewer`).

**How often does it ask me to keep something?** At most once per conversation and not within six hours of the last offer, and only at the end of a reply that started no work.

**What are the scopes?** Everything, one client, one engagement, or one kind of work such as decks.

**What do Personal, Light and Off mean?** Personal uses what you told it and what you accepted. Light uses only what you told it directly and notices nothing. Off uses no personal memory at all.

**Can one engagement have its own setting?** Yes. The ledger card offers "Same as you", Light or Off for the engagement in focus.

**What do "Not here" and "Wrong" do on a receipt?** "Not here" stops a memory being used in that engagement or kind of work and keeps it elsewhere. "Wrong" forgets it.

**What happens when I forget something?** The entries, notes and candidates containing the phrase are removed, the phrase is kept in `forgotten.json`, and matching beliefs are retracted so the subject is not proposed again.

**Can I undo a change to memory?** Yes for the two files. Every change is a version, and the History tab has a Restore button for each.

**How does memory get into the agent's prompt?** The two files sit in the system prompt, engagement and conversation notes are added to the message, scoped beliefs ride with the turn, and the model can call `recall`.

**Why did a forgotten fact disappear from the next reply?** `Conversation.refresh_memory` rebuilds the system prompt whenever the files' hash changed since the last turn.

**What is the promotion gate?** The checks a reviewer's candidate must pass to enter `MEMORY.md`: score at least 0.75, at least three recalls by three different queries, a source line, and not from untrusted content.

**Which model runs the background reviewer?** The `fast` seat's secondary model, MiniCPM, every fourth turn, reading only your own words.

**What is "From your memory" on a plan card?** The preferences and voice that apply to that work, each a switch you can turn off before starting. Only the ones left on reach the writer.

**When does a memory become "May be out of date"?** When you later state a different value for the same choice, or when you pick something else over its preset on two plan cards.

**How does a voice work?** You paste up to three passages for one audience, code measures them, the local model writes four to six style rules, and after you approve it the rules go into the writer's header for work for that audience.

**How is small talk answered?** Code recognizes it and sends a short prompt with your standing context and no tools; while the graphics card is busy the small model on the processor answers.

**What is dreaming?** An idle review of recent conversations that proposes memory notes, merges and retirements as approval cards. Nothing changes until you accept one.

**Can I take my memory to another machine?** Yes. "Export my memory" downloads a JSON file and "Import" loads one.

**Does anything about me leave this computer?** Not through this code. Storage is local files and SQLite, and the calls go to the local models named in `config.SEATS` and the local embedding model.
