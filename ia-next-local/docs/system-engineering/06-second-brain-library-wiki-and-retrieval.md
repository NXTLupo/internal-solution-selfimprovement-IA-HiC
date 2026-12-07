# The second brain: the Library, its pointer maps, and how passages are retrieved (anti-RAG and RAG patterns)

## In plain words

IA Next Local keeps every page, post, transcript and file it has ever read in one place on this computer, called the Library. Each page is cut into short passages, and each passage gets a pointer, which is an address that opens that exact passage again. When the person asks for a deck or a report, the system does not go fishing in the whole Library. It reads the sources the person chose for that engagement, whole when they fit. Search by words and by meaning is used in three places only: the Library panel, the chat's `recall` tool, and the short list of Library pages a plan card suggests with unticked boxes. An older system called HiC has its own store (a wiki of pages and a manifest that lists each page's passages). Its pages were copied into the Library on 26 Nov 2026, and since 3 Dec 2026 IA Next Local never calls HiC: nothing is sent to its wiki and nothing is read from it (owner: "Why do we have to be coupled to HiC's containers?").

## Where this lives

| Module or file | What it does |
|---|---|
| `ia_next/secondbrain.py` | Files sources in the Library with `lib/` pointers, keeps the per-engagement pointer map, builds the evidence for one builder call (`material`), recalls passages (`recall`), removes pages a run dropped (`unfile`), makes source guides, and opens the passage behind a citation. |
| `ia_next/librarysearch.py` | The Library's passage index: tables, embedding, `index_page`, `search` (words plus meaning), `recall`, `reuse_pages`, `pages_by_evidence`. |
| `ia_next/libraryview.py` | The Library panel's data: `search` with filters and facet counts, `item`, `matching_ids`, `add` (copy picked sources into an engagement), `backfill` (dates, passages, vectors). |
| `ia_next/library.py` | The first, one-time import of HiC's wiki (`import_tree`), the hidden Library engagement, key-term helpers, and the rule for which old pages count as primary material. |
| `ia_next/librarydownload.py` | One source as text, Markdown, Word or PDF; several sources as one zip. |
| `ia_next/hicmigrate.py` | The full migration of HiC's second brain into the Library (import, embed, restore, retry, videos, tidy), and `foreground_busy`, the check that makes background work wait for the person's work. |
| `ia_next/answers.py` | A question answered from an engagement's passages, with one checked sentence under each point. |
| `ia_next/localrank.py` | The local embedding call and cosine scoring shared by relevance checks and the Library. |
| `ia_next/chunking.py` | Cuts a page into passages at paragraph and sentence ends. |
| `ia_next/store.py` | The `evidence` table, its full-text index `evidence_fts`, `add_evidence`, `search_evidence`, `evidence_for`. |
| `ia_next/studio.py`, `ia_next/plan.py`, `ia_next/agent.py`, `ia_next/webfiling.py`, `ia_next/studiokit.py`, `ia_next/schedule.py` | The callers: research runs, the plan card, the chat's `recall` tool and question path, web answers, the studio's material loader, and the scheduler. |
| `web/app.js` (`openLibrary` and the `lib*` helpers) | The Library flyout in the page. |

## What "second brain" means here: the Library and one pointer map per engagement

The second brain is the name for everything the system has already read and can use again. In IA Next Local it has two parts, plus a copy of HiC's old store.

1. The Library on this machine. It lives in the app's SQLite database: the `evidence` table (one row per stored source), `library_chunks` (the passages), `library_meta` (details of migrated pages) and `evidence_extra` (dates and page vectors).
2. HiC's wiki, as copied. HiC is the older research system on the host. Its wiki holds one Markdown page per source, with each page's chunks listed in its frontmatter. `hicmigrate.py` copied those pages into the Library on 26 Nov (a migrated page keeps its wiki path in `library_meta.wiki_path`). Until 3 Dec IA Next Local also wrote to and read from the live wiki through `hic._call`; now `hic._forward` refuses every such route.
3. The per-engagement pointer map. It is the file `results/second_brain.json` in the engagement's folder (`secondbrain.MAP_REL`). For each source id it records `wiki_path`, the `sha256` of the text, the title and the cached `chunks` (pointer and text). Entries written before 3 Dec may also carry `embedded`, `hic_path` and `hic_tries` from the HiC uploads; nothing reads them now.

A pointer has two shapes. `lib/<page path>#c<n>` is a passage in the Library: a migrated page keeps its old wiki path, and a page collected here uses its evidence id. `<wikiPath>#cN` without the `lib/` prefix is an old pointer into HiC's wiki, kept in older findings; `secondbrain.passage` opens it from the Library's copy of that page (`librarysearch.passage("lib/" + pointer)`).

## The evidence tables in store.py

The `evidence` table is the base of the Library. `store.py` creates it with seven columns: `id`, `engagement_id`, `source_id`, `url`, `title`, `text`, `added`. Beside it sits `evidence_fts`, an FTS5 virtual table over `text` and `title`. FTS5 is SQLite's full-text search. A trigger named `evidence_ai` adds each new row to the index. `librarysearch.ensure_schema` adds two more triggers, `evidence_au` and `evidence_ad`, so an update or a delete also reaches the index.

Three functions use the table directly:

- `store.add_evidence(engagement_id, source_id, url, title, text)` inserts a row with a new id that starts with `ev` and returns that id.
- `store.search_evidence(query, engagement_id=None, limit=8)` joins the query's words longer than two characters with `OR`, matches them in `evidence_fts`, orders by FTS rank, and can limit the search to one engagement.
- `store.evidence_for(engagement_id)` returns every row of one engagement in the order added.

## How a page is cut into passages: chunking.py

`chunking.chunk(text)` turns a page into a list of `{"text", "section"}` passages in document order. No model is involved.

The rules, with their constants:

- A passage is built from whole paragraphs up to `TARGET = 1400` characters.
- A heading starts a new passage and stays with the text under it. `is_heading` accepts a Markdown heading, or a single line of at most 120 characters and 12 words that starts with a capital and has no closing punctuation.
- A paragraph longer than `MAX_CHARS = 1800` is split at sentence ends only. Each later piece repeats the last sentence of the piece before it when that sentence is shorter than a third of the target.
- A sentence longer than `MAX_CHARS` is split at the last space, never inside a word (`_hard_split`).
- A short last passage (under `MIN_CHARS = 250`) joins the passage before it, only when both belong to the same section and the joined text stays within `MAX_CHARS`.
- When a section is split over several passages, the next passage starts with the section's heading again.

The module's docstring says why: the old chunker cut fixed 512-token windows that ended mid-sentence and kept no heading with its text.

`secondbrain._local_chunks` is a second, simpler cutter with `LOCAL_CHUNK_CHARS = 1500`. It is used only as a fallback inside `material` and `local_recall`, when a source has neither Library passages nor HiC chunks. Its chunks carry an empty pointer.

## How the Library's passage index is built: librarysearch.py

### The tables

`librarysearch.ensure_schema` creates these tables once per database connection.

| Table | Columns that matter | Purpose |
|---|---|---|
| `library_chunks` | `id`, `evidence_id`, `n`, `section`, `title`, `text`, `vec` | One row per passage. `n` is the passage number in its page. `vec` is the vector, empty until embedded. |
| `library_chunks_fts` | `text`, `title` | FTS5 index over the passages, kept in step by insert and delete triggers. |
| `library_meta` | `evidence_id`, `wiki_path`, `kind`, `collection`, `title`, `url`, `document_url`, `publisher`, `date`, `retrieved`, `projects`, `copies`, `tags`, `subreddit`, `words`, `sha`, `flags`, `restored`, `sensitive`, `is_evidence`, `updated` | One row per migrated page. |
| `library_restore` | `url`, `status`, `via`, `document_url`, `chars`, `reason`, `at` | One row per address the migration read again. |
| `evidence_extra` | `id`, `date`, `vec`, `checked` | A date and one page vector for every stored source. |

### Indexing one page

`librarysearch.index_page(evidence_id, title, text, embed_now=False)` deletes the page's old passages, cuts the text with `chunking.chunk`, and inserts one `library_chunks` row per passage with `vec` set to NULL, inside one transaction. It returns the passage count. The vectors come later, on the next embedding pass, unless `embed_now` is true.

`librarysearch.index_missing(limit=200)` finds stored sources of at least 200 characters that have no passages yet, newest first, and indexes them.

### Embedding

An embedding is a list of numbers that stands for the meaning of a text, so two texts about the same thing get similar lists. The model is `qwen3-embedding:0.6b` (`librarysearch.EMBED_MODEL`, the same as `localrank.MODEL`), run by Ollama on the host. It is not one of the `config.SEATS`; it is a fixed embedding model.

`librarysearch.embed_pending(limit=640)` picks up to `limit` passages with no vector. For each it builds the text to embed: a header from `passage_header(title, publisher, date)` (the three joined with ` | `), then the section heading when the passage does not already start with it, then the first `EMBED_CHARS = 2000` characters of the passage. So each vector knows which page, publisher and date it belongs to. Vectors are stored as 16-bit floats (`_f16`).

`librarysearch.embed(texts, query=False, background=None)` sends 128 texts per request to Ollama's `/api/embed` with `keep_alive` of `localrank.EMBED_KEEP = "10m"` and `localrank.EMBED_OPTIONS = {"num_ctx": 2048}`. A query gets the prefix `localrank.INSTRUCT` ("Instruct: Given a research goal, retrieve passages that help answer it" then "Query: "). When the call is background indexing (`_BACKGROUND` is set by `embed_pending`), it waits before each batch while `lanes.model_call_active()` is true, for up to 3,600 seconds, so a language-model call of the person's goes first.

`localrank.py` explains the fixed context size: Ollama reloads a model whenever a request asks for a different `num_ctx`, so every caller of the embedding model sends 2048.

## How a research run files its sources: file_locally, adopt, unfile

### Filing in the Library first

A research run in `studio.py` files each new source in the Library on this machine. The switch is `studio.LIBRARY_FILING`, read from `IA_NEXT_LIBRARY_FILING` and on by default.

`secondbrain.file_locally(eid, sources)` does this for each source:

1. Skips a source with fewer than 40 characters of text.
2. Looks up the source's newest `evidence` row for this engagement. If there is none, it calls `store.add_evidence` first.
3. Calls `librarysearch.index_page` to cut the passages.
4. Reads them back with `librarysearch.page_chunks`, which returns `(pointer, text)` pairs with `lib/` pointers.
5. Calls `secondbrain.adopt(eid, src, path, chunks)`, which writes the source's entry in `results/second_brain.json`: the `lib/...` path as `wiki_path`, the text's `sha256`, the title, and the chunks.

It returns `{source_id: "lib/<evidence id>" or ""}`. A failure for one source is logged as the event `library_file_skipped` and that source falls back to plain local chunks when it is read.

During collection, `studio.py`'s `add` function also calls `file_locally` for each arriving source that is not a social post, when the early reader is on, so the Analyst can read passages while other pages are still being fetched. At the end of collection the run files the rest, Reddit posts included, and says "filing N new sources in the Library".

### No copy to HiC any more

Until 3 Dec 2026 `secondbrain.archive_hic_later` sent each run's new pages to HiC's `/api/wiki/write-article` in a background thread, and `archive_pending` retried failed uploads from the scheduler. Both were removed when the owner asked for IA Next Local to stand on its own. When `LIBRARY_FILING` is off, the run calls `secondbrain.archive_all(eid, fresh)`, which files each source in the Library through `secondbrain.archive` with three workers.

### archive: filing one source

`secondbrain.archive(eid, src)` files one source and returns its `lib/...` path. It returns the known path without filing again when the map already holds the same `sha256` and a `lib/` path. A source an older run had archived in HiC's wiki (a map entry without `lib/`) is filed in the Library the first time it is used again. A source under 40 characters returns "".

`secondbrain.archive_upload_later(eid, sid)` runs `archive` and then `guide` for a new upload in a background thread. `app.py` calls it after each upload. Under test (`IA_NEXT_KEEP_READY` is "0") it starts no thread: a late thread on a database being reset crashed the test run on 3 Dec.

### Taking dropped pages out again

`secondbrain.unfile(eid, source_ids, since)` removes pages that a run filed early and then dropped as off its subject. `studio.py` calls it after the relevance and balance checks with the ids of the dropped sources and the task's creation time. Only `evidence` rows added at or after `since` are removed. For each one it deletes the rows in `library_chunks`, `library_meta` and `evidence_extra`, then the `evidence` row. It then removes the source's map entry, only when its `wiki_path` starts with `lib/` and it has no `hic_path`. The event is `library_unfiled`. Without this step, later chat could quote a page the run had rejected.

### Web answers are filed the same way

`webfiling.py` files the pages behind a web answer through the same call, `secondbrain.file_locally`. The pages go into the engagement in focus, or a hidden engagement titled "Web answers".

## How a builder gets its evidence: secondbrain.material (manifest-first, no similarity search)

`secondbrain.material(eid, sources, objective, budget, prefer)` builds the evidence for one builder call. A builder is a step that writes a deck, a report, a journey map, themes or an answer. Callers include `artifacts.py`, `deckstudio.py`, `journey.py`, `journeymap.py`, `themes.py`, `studio.py` and `studiokit.load_material`.

The `sources` argument is already the list the person pointed at. `studiokit.load_material` gets it from `material.load` and then `deck.scope_material`, which keeps only the named or attached sources when the person named any. `material` never adds a source of its own.

The steps:

1. For each source, `_manifest_chunks` returns its chunks. If the map holds chunks for the same `sha256` and path, those are used with no network call. This is the normal case for a source filed with `lib/` pointers. Otherwise it reads the whole page once from HiC (`/api/wiki/read-article/<path>`, 30 seconds), cuts it by the manifest's character spans with `slice_chunks`, and saves the chunks in the map.
2. If the Library cannot take the source, `_local_chunks` cuts the text here. The report's `via` field says "manifest" or "local" for each source.
3. If all chunks fit the budget, all are used, and the report says `full_coverage: True`.
4. If they do not fit, `_rank` orders the chunks by term overlap with the objective. Each objective word found in a chunk adds a weight of `log(1 + n / (1 + chunks containing the word))`, so a rare word counts more. Chunks from the sources in `prefer` (the ones the person asked for) go first. Chunks are added while they fit, and the kept chunks are returned in document order.

The budget is `secondbrain.BUDGET_CHARS = budget_chars("artifact")`.

### How the budget is worked out: budget_chars

`secondbrain.budget_chars(seat, evidence_tokens, max_out, reserve_tokens, ctx)` works out how many characters of evidence one call can carry and still fit the model's context. It takes the seat's primary model from `config.SEATS`, that model's context from `config.CTX_FLOOR` (32,768 for the main model), subtracts the reply's room (capped at 12,000 tokens), 512 tokens of margin and `reserve_tokens` (4,000 by default) for instructions, and multiplies by the model's measured characters per token from `config.CHARS_PER_TOKEN` times 0.9. The floor is 12,000 characters.

For the `artifact` seat (`qwen3.8:27b-q4_K_M`, 4.09 characters per token) that gives 16,256 tokens and about 59,800 characters. `answers.BUDGET_CHARS` asks for 16,000 evidence tokens, about 58,900 characters. `answers.CHAT_BUDGET_CHARS` asks for 8,000 tokens, about 29,400 characters.

## Which retrieval is manifest-first (anti-RAG) and which is classic RAG

RAG means retrieval-augmented generation: a question is turned into a vector, the nearest passages in a big store are fetched, and the model writes from them. "Anti-RAG" or "manifest-first" here means the opposite order: the person's objective and the engagement's own selected sources decide what is read, each source is read whole through its list of passages when it fits, and similarity search does not choose the evidence for a deliverable.

### Manifest-first paths, with the code that shows it

| Path | Evidence in the code |
|---|---|
| Evidence for decks, reports, maps, themes | `secondbrain.material` reads only the sources passed in, includes every chunk when they fit, and uses no embedding. Its only ranking is word overlap with the objective, used when the budget is exceeded. |
| Scope to named sources | `deck.scope_material` keeps only the findings and sources whose ids the person pointed at. `material` puts `prefer` sources first. |
| Library pages in a research run | `studio.py` states that no Library page joins a run on its own. Only `brief["library_picks"]` are read, through `librarysearch.pages_by_evidence`, which looks pages up by id, not by similarity. |
| Only offered pages can be ticked | `plan.apply_options` keeps a pick only when its id is in the card's `_library_offer` list, and at most 12. |
| Chat evidence stays in the engagement | `agent._recall` calls `store.search_evidence` with the engagement in view. When the person switched some sources off, hits are filtered to the selected source ids, and the `second_brain` field is an empty list. |
| A question about an engagement | `answers.answer` loads the engagement's passages through `studiokit.load_material`, limited to `source_ids` when the question names files. |
| Dropped pages leave | `secondbrain.unfile` removes pages the run rejected, so they cannot be quoted later. |
| Model-written pages are not evidence | `librarysearch.search` defaults to `EVIDENCE_KINDS`, which leaves out the kinds "analysis" and "reference". `library_meta.is_evidence` is 0 for them. |

### Classic RAG patterns, where they are used and why

| Place | Pattern | Why it is used there |
|---|---|---|
| `librarysearch.search` | FTS5 word search plus cosine similarity over every passage vector, fused by reciprocal rank | The Library holds many thousands of pages from all engagements. A person or the chat needs to find something in it without knowing which engagement holds it. |
| `librarysearch.recall`, used by the chat's `recall` tool | The search above, then a rerank by the fast model | The `recall` tool answers "what do we already know about X" across the whole Library. |
| `libraryview.search` and `by_meaning` | FTS5 on whole sources, plus pages close by meaning (`MEANING_FLOOR = 0.45`) | The Library panel's search box. |
| `plan.library_offer` through `librarysearch.reuse_pages` | Search limited to articles in the run's period, cosine at least 0.5 | It only suggests up to five pages on the plan card, unticked. The person decides. |
| `secondbrain.local_recall` | Word overlap over the engagement's own sources | Used only when the Library returns nothing. |
| `localrank.scores` | Cosine between the goal and each collected source | A relevance check on fresh sources, covered in the relevance chapter. |

So similarity search finds and suggests. It does not pick the evidence a deliverable is written from. That choice belongs to the person's selection and the engagement's own source list.

## How the Library is searched by words and meaning: librarysearch.search

`librarysearch.search(q, k=10, kinds=EVIDENCE_KINDS, since=None, until=None, per_page=2, vec_fn=None, candidates=120)` returns passages for a question, best first.

1. Words. `_fts_query` keeps up to 12 words longer than two characters that are not in the stop list, each as a prefix match (a hyphenated word as an exact phrase), joined with `OR`. The top 120 passages by FTS rank each get a score of `1 / (RRF_K + position)` with `RRF_K = 60`.
2. Meaning. `_matrix` loads every passage vector into one normalized matrix, cached until the count of vectors changes. The question is embedded with the retrieval instruction, and one matrix product gives the cosine against every passage. The top 120 each add `1 / (60 + position)` to their score.
3. Fusion. A passage found by both lists has both scores added. This is reciprocal rank fusion. Up to 240 passages are kept in score order.
4. Filters, before the cut. A passage is skipped when its kind is not in `kinds`, when a period is given and its date is missing or outside it, or when its page already has `per_page` passages in the results.
5. The result rows carry `pointer`, `evidence_id`, `title`, `publisher`, `date`, `url`, `document_url`, `kind`, a 900-character `excerpt`, `moment` (for a YouTube passage, a link that opens the video at the passage's first time mark), `score` and `cosine`.

If the word search fails, or the embedder is away, the other half still answers. If both return nothing, the result is an empty list.

`librarysearch.page_scores(q, limit=40)` uses the same matrix to return the best cosine per page. `librarysearch.passage(pointer)` returns the text and details for one `lib/...#cN` pointer. `librarysearch.meta_for` keeps all `library_meta` rows in memory and re-reads them only when a row changes.

## How the chat recalls passages: the recall tool, recall and rerank

The chat model has a tool named `recall`. Its handler, `agent._recall`, returns five things: memory notes, earlier web answers, past work, `evidence` (FTS hits from the engagement in view, 5 of them, or up to 20 filtered to the selected sources), and `second_brain`.

`second_brain` comes from `secondbrain.recall(query, engagement, k=5)`:

1. It asks the Library first: `librarysearch.recall(q, k)`. That runs `search` for `max(k * 3, 12)` passages, labels each "via the Library", and reranks them. If anything comes back, this is the answer.
2. If the Library has nothing, `local_recall` answers from the engagement's own sources ranked by word overlap, and each passage says "this engagement's sources (nothing in the Library matched)". Until 3 Dec this step asked HiC's `chunks-by-goal` and read each pointer from HiC's wiki.

`secondbrain.rerank(query, items)` is one call to the `fast` seat (`config.SEATS["fast"]["primary"]`, the MiniCPM5 2B model). It shows each passage's first 500 characters and asks for a score from 0 to 3 for each: 3 answers the question, 2 is about it, 1 mentions it, 0 is unrelated. The JSON schema fixes the number of scores to the number of passages. The passages are sorted by score, keeping the earlier order within a score. With fewer than three passages, a wrong count of scores, or a failed call, the input order is kept.

`secondbrain.expand(query)` (no caller in the recall path since 3 Dec; kept for a broad question's rephrasings) returns no variants for a question of more than eight words or one that contains a quotation mark. It drops a variant that shares 70% or more of its words with the question or contains the word "phrasing".

## How earlier pages can join a run: reuse_pages, pages_by_evidence and the plan card

`librarysearch.reuse_pages(goal, known_urls, max_pages=6, min_cosine=0.5, window)` finds pages the Library already holds for a research goal. It searches 60 passages with kinds limited to "article" and "collected", inside the run's period, one passage per page. It keeps a page when its cosine is at least `min_cosine`, it has an address not already known, and its stored text is at least 400 characters. Each result carries the whole text, its passages and a `why` line.

`plan.library_offer` is its caller. When a plan card includes research, it asks `reuse_pages` for up to `LIBRARY_OFFER = 5` pages with a minimum cosine of 0.5, and waits at most `LIBRARY_WAIT = 5.0` seconds. The pages appear on the card as unticked boxes.

When the person ticks some and starts, `studio.py` reads `brief["library_picks"]`, says "reading the N Library pages you ticked", and calls `librarysearch.pages_by_evidence(picks)`. That function takes at most 12 ids, skips a page with no web address or fewer than 200 characters, and returns each with `why` set to "you ticked it in the Library on the plan card". Each page is added as a source and adopted with its existing passages, so it is not filed twice. The fresh collection still runs in full.

`secondbrain.reuse(eid, goal, ...)` is the older form of the same idea and now only calls `reuse_pages` (`REUSE_MAX_PAGES = 4`); until 3 Dec it also asked HiC's `chunks-by-goal`. A failure is logged as `second_brain_reuse_skipped` and returns []. A comment in `studio.py` dated 27 Nov says the run no longer calls it or `library.seed_sources`.

## How a question is answered from passages: answers.py

`answers.answer(eid, question, ledger, given, source_ids, quick)` answers a question about an engagement in one model call, with a source and a checked sentence on every point.

When it runs: `agent.py` sends a message here when `plan.is_question` or `plan.is_data_ask` says it is a question and an engagement is in focus. It passes `quick=True` and any file ids the question names.

The steps:

1. Passages are loaded with `studiokit.load_material`, with a budget of `CHAT_BUDGET_CHARS` when `quick`, else `BUDGET_CHARS`. If the engagement has no analysed material, the result is `None`.
2. One call goes to the `orchestration` seat (`qwen3.8:27b-q4_K_M`, the model already in memory during a conversation) with `effort="low"` and a JSON schema: `answer`, and one to six `points`, each with `text`, `source_id` and `quote`. The limit is `CHAT_MAX_TOKENS = 1500` tokens when `quick`, else 2,500. Each passage is shown up to 1,800 characters.
3. Code checks each point. The quote must be at least 20 characters and must appear, after normalizing spaces and quote marks, inside a passage of the named source. A point that fails is dropped and counted in `dropped`.
4. Figures are kept out of the model's own words. `_figures` finds numbers other than years. A lead sentence with a figure is removed. A point's own sentence with a figure is not shown; the quote stands alone under the source's title.
5. For spoken sources, `evidencequality` cleans filler from a quote. If no clean sentence inside the quote can be found in the source, the point is shown without a quote.
6. When the model repeats the quote as its "own" sentence (the first 60 normalized characters match), only the quote is shown, attributed.
7. The reply is the lead, the points with `[S#]` markers and the quoted sentence beneath, then a "Sources" list. The event `question_answered` records points, sources and dropped.

If every point was dropped, the reply says the sources did not give a point that could be tied to an exact sentence.

`answers.ask(eid, question, source_ids, subject)` is the same answer for the reading panel while work is running. `answers.held` gathers passages straight from `store.evidence_for` (pieces of 1,500 characters, ranked by counts of the question's words, budget 24,000 characters), so sources a running task has only just read can be asked about. The call is marked urgent (`lanes.URGENT`). If the studio is busy and the conversation model is not loaded, it runs on the processor (`providers.ON_PROCESSOR`), so the running work is not stopped. The route is `POST /api/engagements/{eid}/ask`.

## Source guides and the passage behind a citation

`secondbrain.guide(eid, sid, force=False)` makes a short guide for one source: a summary, key topics and suggested questions. It marks the guide "reading" in `results/source_guides.json`, gets the source's path through `archive`, and posts to `/api/sources/guide`. That route is answered on this machine by `localhic._guide`, which asks the `fast` seat for the guide from the first 14,000 characters of the source's text. The entry is saved as "ready" or "failed" with the error.

`guide` always sends the source's own text (up to 14,000 characters) with the request. When a caller sends no text, `localhic._library_text` reads the page from the Library (a `lib/` pointer or an old wiki path, through `library_meta.wiki_path`). Before 30 Nov 2026 a `lib/...` path was sent to HiC, which does not hold it; since 3 Dec HiC is never asked.

`secondbrain.overview(eid)` is the Sources panel's data: every source with its origin (upload, pack, named, reused, web, library), publisher, date, length, whether the map holds a path for it, its guide, a `same_as` id when two sources share an address, and up to four media items. Reddit listening appears as one grouped row. `secondbrain.coverage(eid)` counts sources, filed sources, kept chunks, and filed pages whose Library passages still have no vector (`waiting_for_embedder`; the idle pass's `libraryview.backfill` embeds them).

`secondbrain.passage(eid, pointer, source_id)` opens the passage behind a citation. With a pointer it looks in the map's cached chunks first, then in the Library for a `lib/` pointer, then in the Library's copy of an old HiC wiki pointer. A pointer that belongs to no source of the engagement raises an error, which the route returns as 404. With only a source id it returns the source's details, its first 1,200 characters, and the verified quotes from `results/findings.json`.

`secondbrain.as_prompt(chunks)` writes sources for a builder prompt as `<source>` blocks with `<chunk pointer="...">` inside.

## Vectors for newly filed passages

A page filed by `file_locally` is searchable by words at once; its passages get vectors on the idle pass (`libraryview.backfill` calls `librarysearch.embed_pending`). Until 3 Dec `secondbrain.embed_pending` asked HiC to re-embed pages its own embedder had missed, every ten minutes from the scheduler; it was removed with the rest of the HiC link.

## The Library panel: libraryview.py

### Search and filters

`libraryview.search(q, engagement, pack, publisher, period, limit, kind, collection, project)` returns `{"items", "facets", "total", "matched", "seconds"}`.

1. `_match` turns up to eight words into an FTS5 query joined with `AND`: each word as a prefix, a hyphenated term as a phrase. With words, rows come from `evidence_fts` by rank with a snippet that marks matches with `[[` and `]]`. With no words, rows are listed newest first by date.
2. With words, `by_meaning` adds pages close by meaning, and `librarysearch.search(q, k=150, kinds=(), per_page=1)` gives the order: pages it ranked come first, then the other word matches. Up to 160 pages found only by meaning or ranking are added.
3. Rows are de-duplicated by address. Each item gets its publisher, date, data pack, kind and label, collection ("HiC library" or "Collected here"), projects, a period bucket and `by_meaning`.
4. Facets count what the unfiltered matches hold for pack, publisher, period, engagement, kind, collection and project. The filters are then applied to give `total`.

The period buckets are in `PERIODS`: last 7 days, last 30 days, last 90 days, older, undated.

`libraryview.by_meaning(q, limit=40)` reads `librarysearch.page_scores` and keeps pages at or above `MEANING_FLOOR = 0.45`. If that gives nothing, it falls back to comparing the question with the page vectors in `evidence_extra`.

`libraryview.item(evidence_id)` returns one source with up to 60,000 characters of text and its details. `matching_ids` returns up to `SELECT_MAX = 1000` ids for "Select all matching".

### Add to engagement

`libraryview.add(evidence_ids, engagement_id)` copies picked sources into an engagement, at most `ADD_MAX = 100` per call. It skips a source that is already in that engagement or whose address the engagement already holds. Each added source gets the next `S` number, the whole stored text, `untrusted: True`, and a `from_library` record with the engagement, source id, evidence id, wiki path and document address it came from. The row is written to `results/sources.json` and to `evidence`, the event `library_added` is logged, and `secondbrain.adopt` attaches the page's existing passages so builders cite them and the page is not filed twice.

### Backfill

`libraryview.backfill(limit=96)` gives stored sources what they lack. It calls `librarysearch.index_missing(limit)` and `librarysearch.embed_pending(limit * 4)`. Then, for up to `limit` rows with no `evidence_extra` row or no vector, it reads a date from the address or the opening text, embeds the title plus the first `VEC_MODEL_CHARS = 900` characters in batches of 32, and stores both. When the embedder is away, dates are kept and vectors wait. The scheduler's idle pass runs it as the step "library dates" when no task is running or queued. `POST /api/library/backfill` runs it on request.

## Downloads from the Library: librarydownload.py

`librarydownload.one(evidence_id, fmt)` returns one source as a file in `txt`, `md`, `docx` or `pdf`. `source` loads the whole text, not the reader's first 60,000 characters. Every format opens with the title and the facts from `_facts`: publisher, date, kind, address, the document actually read when it differs, and "From the earlier research library" or "Collected in <engagement>". A page of kind "analysis" carries a note that it was written by the earlier system's models and is never cited as evidence. The source's own words follow unchanged, so a transcript keeps its time marks.

- `as_docx` uses python-docx, with Markdown headings as level 2 headings.
- `as_pdf` builds a US Letter HTML page (`document_html`) and prints it with `career.pdf_bytes`.
- `filename` makes a name from the title, at most 80 characters.

`librarydownload.bundle(evidence_ids)` returns a zip of up to `MAX_BUNDLE = 1000` sources: one Markdown file each, with numbered names when two titles collide, and `sources.csv` listing title, publisher, date, address, engagement and file. The zip is named `library-<n>-sources.zip`.

## The first import: library.py

`library.import_tree(root)` was the first, one-time copy of HiC's wiki, run from the command line (`python -m ia_next.library <folder>`). It walks the folder for `.md` files, reads frontmatter with `parse_page`, strips comments, images and link markup with `clean`, skips pages under `MIN_CHARS = 300`, and stores up to `MAX_CHARS = 12000` characters of each page as an `evidence` row with source id `L:<path>`. The rows belong to a hidden engagement titled `LIBRARY_TITLE = "HiC research library (imported)"`. `app.py` hides that engagement from the engagement list unless asked.

The module also holds helpers other modules use: `key_terms` (up to eight key terms, hyphenated compounds kept whole), `STOP`, `is_primary` with `PRIMARY_DIRS` and `MODEL_WRITTEN`, and `seed_sources` with `model_pick`. `seed_sources` kept a page only when it covered at least `MIN_COVER = 0.6` of the goal's weighted terms; research runs no longer call it.

## Migrating HiC's second brain into the Library: hicmigrate.py

`hicmigrate.py` rebuilt the Library from HiC's wiki pages on disk (`WIKI_DIR`, from `IA_NEXT_HIC_WIKI`). It never read HiC's old vector store. The import ran on 26 Nov and was finished on 5 Dec 2026 (24,933 pages read, 18,945 kept after duplicates, 932 pages added and 14 updated that day); then, at the owner's word ("Finish, then remove"), the wiki mount and the `POST /api/library/migrate` route were removed, so neither run mode reads HiC's files. `start(phases)` still runs phases in a background thread, one migration at a time (`_RUN` lock): the restore, retry and video phases work on the Library alone, and the import reads the wiki only when `IA_NEXT_HIC_WIKI` is set by hand for a one-off run.

### Phase "import"

1. `scan` walks every `.md` file. `classify` decides the kind from the path. Operational pages stay in HiC: paths under `SKIP_PREFIX` (engagements, feedback, user-selections, chunk-maps, eval, design-system, brand, exemplars), `index.md`, `log.md`, lint and compile reports, alias pages, and files over 25 MB.
2. Kinds: "analysis" for model-written folders (`ANALYSIS_PREFIX`), "reference" for frameworks and similar (`REFERENCE_PREFIX`), "document" for uploads, "reddit" for social posts, "transcript", "article", and "video" for a YouTube address.
3. `clean_body` removes reader preambles, a repeated title, "Source:" lines and link markup, and `fix_mojibake` repairs text decoded with the wrong code page.
4. Flags are set: "cut at 10,000 characters", "snippet" (an article of 700 characters or fewer), "bot wall or error page", "navigation boilerplate" (over half the text is links), "near empty" (under 50 words), "model summary of a page", "not transcribed yet".
5. `dedupe` groups pages by canonical address (`canon_url`: https, no www, no tracking parameters) or, for documents with no address, by a hash of the text. The best copy wins: a collected copy over a model summary, an undamaged one over a damaged one, then the longest. The other copies' paths and all projects are kept.
6. `_canonical_publishers` gives each publisher one spelling. `write` stores each winner as an `evidence` row plus a `library_meta` row with `collection = "HiC library"`, and calls `index_page`. A page whose `sha` has not changed is left alone. `is_evidence` is 1 only for the kinds in `EVIDENCE` (article, reddit, document, transcript, video).

### Phase "embed"

Calls `librarysearch.embed_pending(640)` in a loop until no passage lacks a vector.

### Phase "restore"

`restore` reads every migrated article with a real address again with the deep page reader (`pagetext.read(url, deep=True)`), damaged pages first, with 24 workers and one request at a time per site. `restore_one` keeps the stored copy for YouTube videos, Reddit posts, and home or section pages. The fresh text replaces the stored text only when `same_document` says it is the same page (at least 55% of the stored text's 40 most common long words appear in it, or 60% of the title's words when the stored text was junk) and it is clearly longer (at least 15% and 300 characters more), or the stored text was junk. The outcome is written to `library_restore` and `library_meta.restored`. Passages are embedded alongside in a second thread.

### Other phases

| Phase | What it does |
|---|---|
| `retry` | Tries again, with 8 workers, pages a site refused or that led to a different page. |
| `videos` | Replaces a video's description with its transcript from published captions. Stops at once when YouTube refuses the machine. |
| `videos-whisper` | Replaces a captions transcript with one made by Whisper on this machine. |
| `tidy` | Fixes tags, tracking parameters in links, project names, and Reddit posts or videos filed as articles; reverts home pages a restore replaced. |

### Background kinds and foreground_busy

`hicmigrate.foreground_busy(ttl=2.0)` answers one question: is the person's own work in flight? It is true when any task is queued, running or stopping and its kind is not in `BACKGROUND_KINDS = ("dreaming", "skill_check", "model_check")`, or a plan has status "running", or `lanes.model_call_active()` is true. The answer is cached for two seconds. The three background kinds are the system's own idle work, so they do not count as the person's.

`yield_to_foreground` makes the migration wait, polling every five seconds, logs `library_migration_paused` and `library_migration_resumed`, and adds the wait to `STATE["paused"]`. Other modules use `foreground_busy` for the same purpose: `secondbrain.embed_pending`, and `app.py` for model and skill checks.

`hicmigrate.status()` returns the state (running, phase, progress, done, error, paused) with `librarysearch.stats()`.

## The Library flyout in the page: web/app.js

The Library opens from the "Library" button in the left rail (`data-panel="library"`), which calls `openPanel('library')` and then `openLibrary()`. It is a sheet titled "Library" with two panes: results on the left, a reader on the right.

- Search box. Typing waits 120 milliseconds, then calls `GET /api/library/search`. A sequence number drops a reply that arrives after a newer search. The count line reads "N sources" or "N of M sources".
- Filters. `libMenu` draws one menu per facet that has values: Kind, Collection, Period, Data pack, Project, Engagement, Publisher. A menu with more than eight rows has a find-as-you-type box. "Clear filters" resets them.
- Rows. Each row has a checkbox, publisher and date, a title cleaned by `libTitle`, a snippet with the matched words marked (`libSnippet`), and tags for kind, "Full text restored", project or engagement. Arrow keys move, Enter opens, Space ticks.
- Paging. The list shows 60 rows, "Show more" adds 60 up to 200, then asks the person to narrow the search.
- Select all. One row selects every source shown or none. When all shown are picked and more match, "Select all N matching" calls `GET /api/library/ids` (up to 1,000).
- Selection bar. It shows "N picked", Clear, Download (a zip from `POST /api/library/download`), and "Add to <engagement>". Adding sends the ids to `POST /api/library/add` in turns of 100 with progress on the button. With no engagement open, a message asks the person to open one first.
- Reader. Clicking a row calls `GET /api/library/item/{id}` and shows the kind, publisher, date, title, notes (model-written analysis, restored text, transcript method), links to the original and to the document read, the add button (absent when `is_evidence` is false), four download buttons (Text, Markdown, Word, PDF), tags and the text with search words marked (`libMarks`). In a video transcript each time mark is a link that opens the video at that moment.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `BUDGET_CHARS` | `budget_chars("artifact")`, about 59,800 | `secondbrain.py` | Evidence characters for one builder call. |
| `LOCAL_CHUNK_CHARS` | 1,500 | `secondbrain.py` | Size of fallback local chunks. |
| `MAP_REL` | `results/second_brain.json` | `secondbrain.py` | The per-engagement pointer map. |
| `GUIDES_REL` | `results/source_guides.json` | `secondbrain.py` | Where source guides are kept. |
| `REUSE_MAX_PAGES` | 4 | `secondbrain.py` | Pages `reuse` asks `reuse_pages` for (`REUSE_MIN_SCORE` is kept in the signature and unused). |
| `EMBED_MODEL` / `localrank.MODEL` | `qwen3-embedding:0.6b` | `librarysearch.py`, `localrank.py` | The embedding model. |
| `EMBED_CHARS` | 2,000 | `librarysearch.py` | Passage characters embedded after the header. |
| `EMBED_OPTIONS`, `EMBED_KEEP` | `{"num_ctx": 2048}`, `"10m"` | `localrank.py` | One context size for every embedding call; how long the model stays loaded. |
| `RRF_K` | 60 | `librarysearch.py` | The constant in reciprocal rank fusion. |
| `EVIDENCE_KINDS` | article, reddit, document, transcript, video, collected | `librarysearch.py` | Kinds returned as evidence by default. |
| `candidates`, `per_page` | 120, 2 | `librarysearch.search` defaults | Candidates per method; passages per page in results. |
| `TARGET`, `MAX_CHARS`, `MIN_CHARS` | 1,400, 1,800, 250 | `chunking.py` | Passage sizes. |
| `MEANING_FLOOR` | 0.45 | `libraryview.py` | Cosine at which a page joins panel results by meaning. |
| `VEC_MODEL_CHARS` | 900 | `libraryview.py` | Opening characters used for a page vector. |
| `SELECT_MAX`, `ADD_MAX` | 1,000, 100 | `libraryview.py` | Ids for "select all matching"; sources added per call. |
| `MAX_BUNDLE` | 1,000 | `librarydownload.py` | Sources in one zip. |
| `LIBRARY_OFFER`, `LIBRARY_WAIT` | 5, 5.0 s | `plan.py` | Pages suggested on a plan card; how long the card waits. |
| `BUDGET_CHARS`, `CHAT_BUDGET_CHARS`, `CHAT_MAX_TOKENS` | about 58,900, about 29,400, 1,500 | `answers.py` | Evidence and reply size for answers. |
| `MIN_CHARS`, `MAX_CHARS`, `MIN_COVER` | 300, 12,000, 0.6 | `library.py` | First import limits; term cover for seeding. |
| `BACKGROUND_KINDS` | dreaming, skill_check, model_check | `hicmigrate.py` | Task kinds that do not count as the person's work. |
| `WIKI_DIR` | `/hic-wiki` (`IA_NEXT_HIC_WIKI`) | `hicmigrate.py` | Where the old wiki is read from in a one-off run (no longer mounted). |
| `LIBRARY_FILING` | on (`IA_NEXT_LIBRARY_FILING`) | `studio.py` | File in the Library during the run (off: `archive_all` after collection). |
| `TICK_SECONDS`, `EMBED_RETRY_TICKS` | 30, 20 | `schedule.py` | The idle pass (dates, vectors, the pack index) runs every ten minutes. |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/api/library/search` | `libraryview.search`. The query is cut to 200 characters; `limit` is clamped to 1 to 200. |
| GET | `/api/library/item/{ev}` | One source in full; 404 when absent. |
| GET | `/api/library/item/{ev}/download/{fmt}` | One source as txt, md, docx or pdf. 400 for another format, 502 when the file cannot be made. |
| POST | `/api/library/download` | A zip of the picked sources. |
| GET | `/api/library/ids` | Ids of every match, up to 1,000, with `capped`. |
| POST | `/api/library/add` | Copies picked sources into an engagement; 404 for an unknown engagement. |
| GET | `/api/library/migration` | Migration state and Library counts. |
| POST | `/api/library/backfill` | Runs `libraryview.backfill`; `limit` 1 to 500. |
| GET | `/api/engagements/{eid}/sources` | `secondbrain.overview` and `coverage`. |
| POST | `/api/engagements/{eid}/sources/{sid}/guide` | Remakes one source guide. |
| GET | `/api/engagements/{eid}/passage` | The passage for `pointer`, or a source's details for `source`. 404 for a pointer outside the engagement or one no longer held on this machine. |
| POST | `/api/engagements/{eid}/ask` | `answers.ask`; the question is cut to 600 characters, with up to 12 source ids. |

## Known limits and failure handling

- The embedder is away. `librarysearch.search` still returns word matches. `backfill` stores dates and leaves vectors for a later pass. New passages wait with `vec` NULL and are found by words only until embedded.
- HiC is not running, or not installed. Nothing here depends on it (3 Dec): `hic._forward` refuses every route that is not answered on this machine.
- A source guide is written from the source's own text on this machine. `material` uses cached or local chunks and reports `via: "local"`. `recall` falls back to `local_recall`. `guide` saves a "failed" entry with the error when the source is too short or the model call fails.
- A filing error for one source is logged as `library_file_skipped` and does not stop the run.
- `unfile` removes only rows added during the run (`added >= since`), so a page the engagement held before the run stays.
- A period filter in `search` drops undated passages, because a page with no date cannot be shown to be inside the period.
- `search` returns at most two passages per page by default, so one long page cannot fill the results.
- `libraryview.item` shows at most 60,000 characters; downloads and "add" use the whole text.
- The first import (`library.import_tree`) stored at most 12,000 characters per page. The migration (`hicmigrate.write`) stores pages whole.
- Background embedding waits up to an hour per batch for model calls to finish. The migration waits without limit while the person's work runs and says so in its progress line.
- `rerank` and `expand` return their input unchanged or an empty list when the fast model fails.
- An answer with no verifiable quote is not given from the sources; the reply says so.
- The vector matrix is held in memory and rebuilt when the number of vectors changes.

## Questions this chapter answers

**What is the second brain?** It is everything the system has already read and can use again: the Library on this machine (which holds a copy of HiC's old wiki), and each engagement's pointer map in `results/second_brain.json`.

**What is the Library?** It is the local store of every source collected or migrated, held in the `evidence`, `library_chunks`, `library_meta` and `evidence_extra` tables, searchable by words and by meaning.

**What is a pointer?** It is the address of one passage. `lib/<path>#c<n>` is a Library passage; `<wikiPath>#cN` is an old pointer into HiC's wiki, opened from the Library's copy.

**Does the system use RAG to write decks and reports?** No. `secondbrain.material` reads the sources the person selected for the engagement, all of their passages when they fit the budget, and uses no embedding search.

**Then where is similarity search used?** In the Library panel, the chat's `recall` tool, the plan card's suggested Library pages, and relevance checks on fresh sources.

**Can an old Library page slip into a new research run?** No. `studio.py` reads Library pages only from `brief["library_picks"]`, and `plan.apply_options` accepts only ids the card offered.

**How are words and meaning combined in a Library search?** `librarysearch.search` takes the top 120 passages from FTS5 and the top 120 by cosine and adds `1 / (60 + position)` for each list a passage appears in.

**Which model makes the vectors?** `qwen3-embedding:0.6b` through Ollama, with a context of 2,048 tokens for every call.

**Which model reranks recalled passages?** The `fast` seat, MiniCPM5 2B, in one call that scores each passage from 0 to 3.

**How big is a passage?** About 1,400 characters, never more than 1,800, built from whole paragraphs and split only at sentence ends.

**What happens when a builder's sources do not fit the context?** `material` ranks chunks by weighted word overlap with the objective, keeps the requested sources' chunks first, and returns the kept chunks in document order with `full_coverage: False`.

**How many characters of evidence can one builder call carry?** About 59,800 for the artifact seat, worked out by `budget_chars` from the model's 32,768-token context.

**How does a chat question about an engagement get answered?** `answers.answer` makes one call to the conversation model and code keeps only points whose quoted sentence is found in the named source.

**Why does an answer sometimes show only a quote under a source title?** The model's own sentence stated a figure or just repeated the quote, so only the checked sentence is shown.

**What does `file_locally` do?** It stores a new source as evidence, cuts it into passages, and records `lib/` pointers in the engagement's map, in seconds and without HiC.

**Do new pages still reach HiC's wiki?** No. Since 3 Dec 2026 nothing is sent to HiC; pages stay in the Library on this machine.

**What does `unfile` do?** It removes from the Library the pages a run filed early and then dropped as off its subject, so later chat cannot quote them.

**What is `foreground_busy`?** It reports whether the person's task, plan or model call is in flight, so migration and embedding retries wait.

**Which task kinds are background kinds?** `dreaming`, `skill_check` and `model_check`.

**How do I get a source out of the Library as a file?** Open it in the Library and choose Text, Markdown, Word or PDF, or tick several and press Download for a zip with `sources.csv`.

**How do I use a Library source in my engagement?** Tick it and press "Add to <engagement>"; `libraryview.add` copies it with its passages and records where it came from.

**Are model-written pages from the old system used as evidence?** No. Their kind is "analysis", `is_evidence` is 0, and `librarysearch.search` (which feeds recall and the plan card) leaves them out by default. The Library panel still lists them for reading, with a note, and its reader shows no add button for them.

**What does the migration's restore phase do?** It reads each migrated article again from its address and replaces the stored text only when the fresh read is the same document and clearly longer.

**What keeps the Library's dates and vectors up to date?** `libraryview.backfill`, run by the scheduler's idle pass when no task is running or queued.
