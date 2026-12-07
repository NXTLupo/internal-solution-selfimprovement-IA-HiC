# Theme extraction, Reddit listening and transcripts: how themes are found, named and checked

## In plain words

A theme is a point that several passages of the person's material make together. IA Next Local finds themes in two ways. While research is still running, code groups the findings pulled so far and shows them on the task card as "Themes so far". When the person asks for themes (`#themes`), a full themes task cuts the material into passages, groups the passages by meaning with an embedding model, and asks the local language model to name each group and copy one quote from it. Code then checks that the quote is really in the passage. The same kind of check runs on Reddit posts (social listening) and on uploaded files and recordings (transcripts). Nothing in this area is sent to a paid model: speech is turned into text by Whisper on this machine, and every model call goes to Ollama on the host.

## Where this lives

| File | What it does |
|---|---|
| `ia_next/themes.py` | The themes task: loads material, filters passages, asks for clusters, names them with the theme namer, checks quotes, drops off-subject themes, groups themes, writes `themes.json` and `themes.html`. Also the `start_themes` tool. |
| `ia_next/localhic.py` | Answers the topic-model route on this machine: `topics_two_level` and `topics` (embeddings, UMAP, k-means or HDBSCAN, term weights). `hic._call` hands every request to `localhic.intercept` first. |
| `ia_next/localrank.py` | The embedding call (`embed`), `cosine`, and `scores(goal, texts)`: how close each text is to a goal. Model `qwen3-embedding:0.6b`. |
| `ia_next/studio.py` | Live themes during research: `live`, `group_findings`, `themes_view`, `theme_name`, `_has_figure`, `update_live_themes`, `themes_soon`, `live_summary`, `remember_run`, plus the recurring "subjects" (`subjects`, `recurring`). |
| `ia_next/social.py` | Reddit listening: `collect` (Reddit's app-only OAuth), the attempt at the shared Social Research engine, the local Social Analyst (`analyze`), quote and sentiment checks, the page (`render_html`), the CSV (`posts_csv`), the `start_social_analysis` tool. |
| `ia_next/material.py` | One loader for everything a builder works from: `load` (research findings, upload findings, Reddit listening), `requested` (which sources the person named), `shared_themes`, `instruction`, `coverage`, `missing_themes`. |
| `ia_next/transcripts.py` | Uploads as numbered sources (`add_text_source`), short audio transcription (`transcribe_audio`), the Transcript Analyst (`analyze_transcripts`, `check_findings`), the uploads-first rule (`run_uploads_first`), the `analyze_uploads` tool. Also the shared file helpers `_write`, `_load`, `wrap_sources`. |
| `ia_next/videotranscript.py` | Video and long audio: fetch sound with yt-dlp, transcribe with Whisper large-v3, write transcript files, store the transcript as a source, record chunk times. The `transcribe_video` tool. |
| `ia_next/youtube.py` | YouTube inside research: search, relevance by title, captions first, Whisper for short videos, refusal pauses. `transcript`, `as_page`, `search`, `search_packs`, `candidates`. |
| `ia_next/localspeech.py` | `transcribe(path, size="small")`: faster-whisper "small" on the processor, used for short audio uploads. |
| `web/studio.js` | The Sources panel (the Files tab of the engagement flyout): source rows, on/off checkboxes, guides, media, the Reddit group row, and the sheet that opens the passage behind a citation. |
| `web/app.js` | The live feed on a running task card (`liveEl`), which polls `live.json` or `themes.json`, and the theme sheet (`openTheme`). |

## Which model seat does what in this area

A seat is a named job in `config.SEATS` that points at an Ollama model. This area uses these seats.

| Step | Seat | Model (primary) |
|---|---|---|
| Theme namer (`themes._name_batch`), group namer (`themes._name_groups`) | `analysis` | `qwen3.8:27b-q4_K_M` (`config.QWEN`) |
| Who-is-it-about check in themes (`evidencequality.scope` through `ask`) | `search` | `qwen3.8:27b-q4_K_M` |
| Social Analyst (`social.analyze`) | `analysis` | `qwen3.8:27b-q4_K_M` |
| Transcript Analyst (`transcripts.analyze_transcripts`) | `analysis` | `qwen3.8:27b-q4_K_M` |
| Passage and title relevance scores, clustering vectors | not a seat | `qwen3-embedding:0.6b` (`localrank.MODEL`) |
| Short audio upload | not a seat | faster-whisper `small` (`localspeech.transcribe`) |
| Video, long audio, YouTube sound | not a seat | faster-whisper `large-v3` (`videotranscript.WHISPER_MODEL`) |

The code calls `providers.claude(...)`. The name is kept from IA Next. In this build it calls `providers.chat`, which sends the request to the local Ollama server.

## How live themes appear on the task card while research runs

Live themes are the "Themes so far" list on a running research card. They exist so the person sees what the run is finding before the report is written. No extra language-model call makes them. Code groups the findings by meaning with the embedding model, in the background.

### Step 1: research writes each source and finding to live.json

`studio.live(eid, tid, source=None, finding=None, note=None)` adds one item to the task's live view. The view is a dictionary in memory, `studio._LIVE[tid]`, with the keys `sources`, `findings`, `note`, `updated`, `subjects` and later `themes`. Every call also writes the whole dictionary to `results/tasks/<tid>/live.json` in the engagement folder. `_LIVE` holds at most 40 tasks; the oldest entry is removed when a 41st arrives. `live` never raises: the view is a courtesy and a failure in it must not stop research.

- A source is stored as title (160 characters), publisher (80), date (10), pack, id and url (400).
- A finding is stored as claim (300 characters), quote (400), source title (120) and source id.
- The research step calls `live(..., note="Planning the searches")` at the start, so the file exists from the first second.

In the Analyst step a finding goes to the live view only after its quote is found in its source: the code compares `verify._norm(quote)` with `verify._norm(source text)`. `verify._norm` lowers the case, folds curly quotes and dashes, and collapses spaces, so the words must match and the shape of a quote mark need not.

### Step 2: recurring subjects (keywords, not themes)

When a source arrives, `studio.subjects` takes the two-word terms from its title and its opening prose, leaving out everyday words (`_SUBJECT_STOP`) and web page furniture such as "getty images" or "main content" (`_FURNITURE`). `studio.recurring(tid)` keeps terms named by two or more sources, most shared first, at most 8. The card shows them as "Subjects recurring across the sources so far". These are keywords made in code within the first minute. They are not the themes.

### Step 3: findings are grouped by meaning

After each reading window the research code calls `studio.themes_soon(eid, tid)`. When `IA_NEXT_KEEP_READY` is not `0` (the default), it starts a background thread named `live-themes-<tid>` that runs `update_live_themes`, so reading never waits. When it is `0`, grouping runs inline and by words only.

`update_live_themes(eid, tid, vec_fn)` does this:

1. Copies the findings from `_LIVE[tid]`. With none, it returns.
2. Calls `group_findings(findings, state, vec_fn)`. The state is kept per task in `_THEME_STATE` (at most 40 tasks) and remembers how many findings are already grouped (`done`), so each pass only places the new ones.
3. Gets vectors for the new claims from `_theme_vectors`, which calls the Library's embedder (`librarysearch.embed`) with an 8 second timeout. On timeout or error it returns `None`.
4. For each new finding, finds the theme whose centre is closest by cosine. If the similarity is at least `THEME_JOIN` (0.74, env `IA_NEXT_THEME_JOIN`), the finding joins that theme and the centre is recomputed as the mean of the members' vectors. Otherwise the finding starts a new theme.
5. Without vectors, it compares word sets instead (`_content_words`: the first six letters of each word of four letters or more that is not a stop word). The score is twice the Jaccard overlap, compared with the same 0.74 line.
6. Calls `themes_view` to make the list the card shows, stores it as `d["themes"]`, and rewrites `live.json`.

`update_live_themes` catches every exception and never raises.

### Step 4: how a live theme gets its name (theme_name and the no-figure rule)

A live theme's name is a sentence taken from one of its own findings. `themes_view(findings, st)` sorts themes by number of members, largest first, and for each one:

1. Orders the members by closeness to the theme's centre.
2. Picks the most central claim that states no figure. `_has_figure(text)` calls `studiokit.has_figure`, which looks for numbers typed in digits or spelled out, after labels and dates that are names and not statistics are taken out. This follows the owner's rule that a number may appear only inside a cited quote, never as a bare title.
3. If every claim states a figure, it tries `_head_before_figure`: the opening words of a claim up to its first figure, kept only when that opening has at least 5 words. If no claim gives one, the theme is not shown.
4. Passes the text through `theme_name(claim, most=16)`: whole words only, at most 16 words, cut at a clause break (", ", "; ", " while ", " with ", " because ") when the claim is longer and the break comes after at least six words. `_tidy_title` then removes a trailing connector ("in", "of", "with") or a half-said plan ("planned to enroll").

Each theme row holds `id` (`live0`, `live1`, ...), `name`, `passages` (the number of findings behind it), `sources` (distinct source ids) and up to 4 `quotes` (300 characters each, with source id and source title). If at least 3 themes have two or more findings, only those are shown; otherwise all are. At most `THEMES_SHOWN` (8) are returned.

### Step 5: what the person sees, and how chat uses it

`web/app.js` `liveEl(t)` builds a live feed for tasks of kind `research_report` and `themes`. It polls every 4 seconds (first poll after 0.6 seconds) and stops when the task ends. For research it reads `live.json` and draws, top down: the note, "Themes so far" (name, number of findings, number of sources), the recurring subjects, findings ("N findings checked against their sources so far") and sources ("N sources read so far"). A theme row opens `openTheme`: a sheet with the theme's name, its quotes, buttons to open each source, and an "Ask about this theme" box that posts to `/api/engagements/{eid}/ask` with the theme's source ids (at most 12).

`studio.live_summary(t)` returns `{"sources": n, "findings": n, "themes": [names]}` from memory, or from `live.json` when the app restarted. `agent.py` uses it in three places so the conversation knows what a running research task has found: the first six theme names go into the context each message carries, and status replies list the first five. `schedule.py` reads it for scheduled work. When research ends, `studio.remember_run` runs one last grouping and writes a short note with up to 5 theme names into the engagement's memory.

## How the themes task finds, names and checks themes (#themes)

The themes task is the full method. The agent starts it with the `start_themes` tool when the person asks for themes. It writes `themes.json` and a branded page `themes.html`.

### What starts it

`themes.execute("start_themes", args)` checks the engagement exists, cleans `source_ids` (`deck.clean_source_ids`), and refuses the call when files were attached with the message but left out of `source_ids` (`attachments.unnamed_fresh`), unless `whole_engagement` is true. The idempotency key is the SHA-256 of the arguments, so the same call twice reports the first task. `start_themes_task` creates a task of kind `themes` with a budget of `BUDGET_USD` (1.0; local calls cost 0.00) and starts the thread `run_themes_task`.

### Step 1: uploads are analysed first

`run_themes_task` calls `transcripts.run_uploads_first(tid, eid, goal, ledger)` before anything else. If the engagement holds uploads that the analysed findings do not cover, a visible "Transcript Analyst" step reads them first (see the uploads-first section). If that analysis fails, the themes task fails with "the attached files could not be analysed, so no themes were found".

Then it opens the step "Theme Analyst (HiC topic model)" with the `analysis` seat and calls `themes.build`.

### Step 2: the material is loaded and cut into passages

`themes.build(eid, brief, ledger, tid)`:

1. Loads findings and sources with `material.load`. When the brief names `source_ids`, only those are kept (`deck.scope_material`). When the person asked for Reddit ("themes in r/NAME"), only the Reddit posts are kept (`info["required_ids"]`).
2. Takes the goal from the brief, or from the engagement's objective.
3. Calls `secondbrain.material(eid, sources, goal, budget=400_000)`. This returns the sources' passages (chunks). Each source's chunks come from HiC's manifest when HiC is running, and from `secondbrain._local_chunks` otherwise (paragraphs packed to about 1,500 characters), so themes work without HiC.
4. Fewer than `MIN_PASSAGES` (8) passages raises "themes need at least 8 passages of material".
5. Strips header lines from each passage (lines that start with `#`, `Source:`, `URL:`, `Published:`, `Date:`, `Author:`). Left in, these lines cluster together across sources and come back as a theme whose quote is a headline. A passage shorter than 60 characters after this is dropped.
6. Gives each passage an id: its manifest pointer, or `<source id>#local<i>`.

### Step 3: passages that are not prose or not on the goal are left out

`evidencequality.on_subject(goal, items, localrank.scores, ...)` keeps passages that read as sentences (`prose_like`) and speak to the goal. `localrank.scores` embeds the goal (with the instruction prefix `INSTRUCT`) and the first 1,400 characters of each passage, and returns the cosine of each to the goal. The floor is `max(0.22, min(0.40, 0.72 x the score at the top quarter))` (`PASSAGE_FLOOR_MIN`, `PASSAGE_FLOOR`, `FLOOR_OF_TOP_QUARTER`), and the better half always stays (`KEEP_AT_LEAST = 0.5`). When the embedding model does not answer, only the prose test applies. The filtered set is used only if at least 8 passages remain. The passages left out are logged as the event `passages_left_out` with four examples.

### Step 4: clustering by meaning, on this machine

Clustering means putting passages that say similar things into the same group. `themes.cluster(items, goal, tid, spent)` posts to `/api/topic-model/analyze` with `min_cluster_size = max(3, min(5, len(items) // 12))` and `levels: 2`, then polls `/api/topic-model/status/<job>` every `POLL_SECONDS` (4) for at most `MAX_WAIT_SECONDS` (10 minutes), checking for a stop request on each poll.

In this build that route never reaches HiC. `hic._call` passes it to `localhic.intercept`, which starts a local job (`local_tm_<id>`) running `localhic.topics_two_level(items)`:

1. With fewer than 12 passages it falls back to `localhic.topics(items, 2)` (HDBSCAN, at most 12 clusters).
2. Embeds "title + content" of each passage with `qwen3-embedding:0.6b`, 32 at a time, 6,000 characters each, and normalises the vectors.
3. When there are at least 3 sources, subtracts `SOURCE_PULL` (0.7) times each source's own mean vector from that source's passages. Passages of one article sit close together whatever they say; without this step the result was one theme per article.
4. Reduces the vectors with UMAP (`n_neighbors = min(15, n-1)`, `n_components = min(5, n-2)`, cosine, `random_state=42`).
5. Runs k-means with `k = max(6, min(28, round(n / 5)))`: about one theme per five passages. Every passage is placed; none is set aside as noise.
6. Folds a cluster of one passage into its nearest neighbour.
7. Groups the themes' centres again with k-means into `max(2, min(7, round(themes / 3.5)))` groups when there are at least 4 themes.
8. Computes the top 10 terms per theme with TF-IDF (unigrams and bigrams, English stop words).

It returns `topics` (each with `id`, `group`, `post_ids`, `top_terms`, `size`), `groups`, and `engine: "local: qwen3-embedding, UMAP (seed 42), k-means twice (themes, then groups)"`. The fixed seed means the same passages give the same clusters.

### Step 5: the theme namer names each cluster and copies one quote

Clusters are named `NAME_BATCH` (5) at a time so the first themes exist within about a minute. `_name_batch` builds one `<cluster>` block per cluster: its top 8 terms and up to 5 passages, each inside `<passage pointer=... source=...>` tags, 1,100 characters each. The system prompt is the governed skill `theme_namer` (`skills.active_text("theme_namer", NAMER_SYSTEM)`, so an improved version can be served, one call in three while it is a canary) plus `NAMER_EXTRA`. It asks for, per cluster: a name of at most eight words that states a finding and not a topic label; one plain sentence of insight that names who acts and does not restate the quote; and one quote copied character for character from one of the cluster's passages, with that passage's pointer. The call uses the `analysis` seat, `max_tokens=4000`, `effort="low"`, and the JSON schema `NAME_SCHEMA`. A reply that does not parse gives an empty batch; clusters with no name are skipped.

### Step 6: code owns the counts and checks the quote

`themes._theme(t, n, by_id, src_by_id, total)` builds the theme record. The model supplies only the name, insight and quote. Code supplies the rest:

- The quote passes through `verify.narrow_table_quote` (a quote across a table row keeps its longest cell). Then `themes._norm` (lower case, single spaces, edge punctuation stripped) of the quote must be found inside `_norm` of one of the cluster's passages. If it is, the theme keeps the quote, that passage's pointer, source id, title, url and date. If it is not, the theme keeps its name and insight and shows no quote.
- `passages` is the number of passages in the cluster; `share` is that number divided by all clustered passages.
- `sources` is the sorted list of distinct source ids; `single_source` is true when there is only one.
- `packs`, `newest` and `oldest` come from the sources' records.
- `evidence` holds the first 6 passages (700 characters each) with their links and dates.
- Name and insight pass through `prose.scrub`.

After each batch, `save()` writes `themes.json` with `partial: true`. The task card's live feed reads this file and shows "N of M themes named so far".

### Step 7: off-subject themes and themes about another population are dropped

Two checks run after naming.

**The relevance gate.** `relevance.gate(subject, themes, "theme", ...)` scores "name. insight" of each theme against the request's subject with the embedding model. For themes the lines are `relevance.KEEP["theme"] = 0.45` and `relevance.DROP["theme"] = 0.25`: at or above 0.45 a theme stays, under 0.25 it goes, and between the two the local judge scores it from 0 to 100 and it stays at `JUDGE_FLOOR` (40) or more. If the embedder or the judge does not answer, nothing is dropped by it. If every theme would go, the three nearest stay and the report records `kept_to_reach_three`. Dropped themes are logged as `themes_off_subject`, and the gate's report as the event `relevance_gate` with `stage: "themes"`.

**The scope check.** When `config.SCOPE_CHECK` is on (default) and more than 4 themes remain, one short call on the `search` seat (`max_tokens=1200`, `effort="low"`) asks `evidencequality.scope` who each theme is about, compared with who the goal is about. A theme about a different population leaves, but only if at least 4 themes remain. The event is `themes_other_population`.

### Step 8: groups are named and the page is written

`_name_groups` makes one call on the `analysis` seat (`GROUP_SYSTEM`, `max_tokens=1500`) when there is more than one group: a name of at most seven words and one sentence per group. Names are set to sentence case. If the call fails, a group takes the name of its largest theme. Groups are sorted by number of sources, then passages; themes are sorted by group, then sources, then passages. `save(groups, partial=False)` writes the final `themes.json`, and `render_html` writes `themes.html`.

The summary on the task reads like: "N themes in G groups, from P passages in S sources; Q with a verbatim quote; K rest on one source and are labelled".

### The themes page the person sees

`themes.render_html` writes a static page in the overview-page style (`pagestyle.CSS`) with the brand kit (`deck.brand_kit`). It has a masthead, a hero with the engagement title, the goal, and a line "N themes in G groups" plus the date spread. Each group is a section with "Group 01", its name and its sentence. Each theme is a card with:

- "Theme 01" and, when one source carries it, a "One source" label;
- the name and the insight;
- a bar whose width is the theme's share of passages relative to the largest theme (minimum 4 percent);
- "N passages · N sources · newest <date>";
- the verified quote with a linked, dated source title;
- "Read the passages": a disclosure with up to 6 passages and their links.

### Files the themes task writes

| File | Content |
|---|---|
| `results/tasks/<tid>/themes.json` | `goal`, `themes`, `groups`, `partial`, `clusters`, `topic_model` (job id, engine), `evidence` (the second brain's report), `brand`, `built`, `currency` |
| `results/tasks/<tid>/themes.html` | The page; the task's `result_path` |

## How Reddit listening collects and analyses posts

Reddit listening (the Social Analyst) reads public Reddit posts on a query, finds themes carried by verbatim quotes, and labels each post's sentiment. The agent starts it with the `start_social_analysis` tool.

### What starts it and what is checked first

`social.execute` requires a query, validates subreddit names (`normalize_subreddits`: strips `r/`, 2 to 21 letters, digits or underscores, at most 10 names), and calls `credentials()` before any task exists. Credentials are `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` from the environment (the compose file passes only these two names from the workbench `.env`). When one is missing the tool returns an error that names the missing variable, never its value. There is no scraping fallback. A budget above `config.TASK_SPEND_APPROVAL_USD` (3.00) asks for the person's approval. `start_social_task` creates the engagement if none was given, builds the brief (query, subreddits, objective, limit 1 to 50, brand, time window, sort, start and end dates), and starts `run_social_task`.

### The shared-engine attempt, and why this build falls back to the local method

`run_social_task` first resolves the period with `resolve_window`: the person's dates when given, else the time window counted back from today (`WINDOW_DAYS`: hour 1, day 1, week 7, month 31, year 365; "all" means no limit).

The code still holds IA Next's unified Reddit approach, in which the Social Research service runs the one canonical analysis. In IA Next Local that service is not used, because its analysis calls a paid model. `SHARED_URL` defaults to `http://127.0.0.1:9`, an address nothing answers on, and the compose file does not set `IA_NEXT_SOCIAL_RESEARCH_URL`. So the steps run like this:

1. With exactly one subreddit, a step "Social Research (shared engine)" calls `shared_run`. The connection fails, `SharedUnavailable` is raised, the step is marked failed, and the event `social_shared_engine_skipped` is logged.
2. "Social Collector" (`collect`) reads the posts from Reddit.
3. "Social Research method" calls `shared_themes_for`. It fails the same way; event `social_shared_method_skipped`.
4. "Social Analyst (language model)" runs `analyze` on the `analysis` seat. The result gets `engine = {"name": "local", "reason": ...}` and the task summary starts "Social analysis ready WITHOUT Social Research".

The person sees the failed shared steps on the card, followed by the collector and the analyst.

### How posts are collected

`social.collect(eid, query, subreddits, limit, time_window, sort, start, end)`:

1. Gets an app-only token from `https://www.reddit.com/api/v1/access_token` (`grant_type=client_credentials`, 20 second timeout).
2. Searches `https://oauth.reddit.com/r/<sub>/search` with `restrict_sr=1` for each subreddit, or `/search` across Reddit. Parameters: the query (512 characters), `sort` (relevance, top, new, comments), `t` (hour, day, week, month, year, all), `type=link`.
3. Keeps only link posts (`kind == "t3"`) that are not marked over 18 and have a title and permalink.
4. When exact dates were given, keeps posts whose `created_utc` falls inside them (Reddit's search only knows named windows).
5. Interleaves the subreddits' results with `_round_robin`, so one busy subreddit does not crowd out the rest, up to the limit (`DEFAULT_POSTS` 25, `MAX_POSTS` 50).
6. Reads up to `COMMENTS_PER_POST` (5) top comments per post, skipping deleted, removed, stickied and AutoModerator comments; each comment is cut at `COMMENT_CHARS` (1,500).
7. Builds each post's text: title, body (up to `SELFTEXT_CHARS`, 6,000), then "Top comments:" and the comments.
8. Under `store._LOCK`, gives each post the engagement's next source number (`S<n>`, from `transcripts.last_source_number`). A post already stored in this engagement keeps its id. The text goes into the `evidence` table (`store.add_evidence`).
9. Records the post's pictures and video with `post_media` (gallery images, an image post, Reddit-hosted video with its poster frame, a linked page's thumbnail; at most 10; none for a promoted post).
10. Writes `results/social_sources.json` with the query, subreddits, window, sort, `engine: "local"`, skipped subreddits and the sources.

A subreddit Reddit will not serve (private, missing) is skipped and named in the summary. HTTP 429 raises "Reddit rate limited the app; try again in a minute". No posts at all raises "Reddit returned no posts for this query".

### How the local Social Analyst finds themes and checks quotes

`social.analyze(eid, objective, ledger, brand, tid)` loads up to 50 collected posts and wraps them in `<source>` tags with `transcripts.wrap_sources`. Every post reaches the model: the per-post share is `min(5000, 180_000 // number of posts)` characters and the total is 180,000. The system prompt is the governed skill `social_analyst` (default `ANALYST_SYSTEM`). The message asks for "4 to 8 themes and a sentiment label for every post". The call uses the `analysis` seat, `max_tokens=16000`, `effort="medium"`, and `SOCIAL_SCHEMA`.

Code then checks the reply:

- `check_themes(themes, sources)`: a quote is kept only when its source id is known, its normalised text is at least `MIN_QUOTE_CHARS` (12) long, and it appears in the normalised text of the post it cites (`verify._norm`). Repeats are dropped and a theme keeps at most `MAX_QUOTES` (4). A theme with no verified quote is dropped. A theme sentiment outside positive, neutral, mixed, negative becomes "mixed".
- If no theme keeps a quote, `social.json` is still written for diagnosis and the step fails with "no theme kept a verbatim quote from its post".

### How sentiment is counted

Sentiment is counted from labels, never asserted by the model as a total. The model gives one label per post (positive, neutral or negative). `post_labels` keeps the first label for each known post id. `sentiment_split` counts the posts per label and adds `unclassified` for posts with no label, so the counts always sum to the number of posts. Each theme also carries its own verdict, where "mixed" means the theme is split both ways.

### The topic map

`social.topic_map` runs the same clustering as the themes task (`themes.cluster`, answered locally) over the posts, when there are at least 8. Each cluster shows its top 6 terms, its posts and its sentiment mix counted from the labels. No model names the clusters. If clustering fails, the event `social_topic_map_skipped` is logged and the analysis stands without the map.

### The page and the CSV

`render_html` writes a page with no script: a hero (subreddits searched, query, "N posts from <window>, <order>, with their top comments"), a note on the method, a sentiment bar, one column of theme cards per sentiment with quotes and `[S#]` links, a list of cited posts, the topic map, and "Every post read, by sentiment": one collapsible table per sentiment (negative open by default), newest first, with date, subreddit, score, comments, a media thumbnail and the linked title.

`posts_csv` writes one row per post: `source_id, date, subreddit, score, comments, sentiment, themes, title, url`. "themes" lists the themes that quote the post.

When the page is served (`GET /api/tasks/{tid}/view`), `social.labelled_page` adds a sticky banner to any listening whose engine is not `social-research`: "Local method, not comparable with Social Research." In this build that is every listening.

| File | Content |
|---|---|
| `results/social_sources.json` | The latest collection's posts |
| `results/tasks/<tid>/social.json`, `results/social.json` | Themes, sentiment split, post labels, topic map, dropped counts |
| `results/tasks/<tid>/social.html`, `results/social.html` | The page |
| `results/tasks/<tid>/posts.csv`, `results/posts.csv` | The CSV |

## How an output decides what material to load (material.py)

`material.load` is the one loader that decks, documents, journeys, themes and studio outputs use, so a finished Reddit listening or an analysed upload counts as evidence exactly like web research.

### What load returns

`material.load(eid, want)` returns `(findings, sources, info)`:

1. Reads `results/findings.json` and `results/sources.json` (written by research and by the Transcript Analyst).
2. Calls `material.social(eid)`: every finished listening (`results/social.json` and each `results/tasks/*/social.json`, duplicates removed) becomes findings and sources. Each theme's verified quote becomes a finding with `claim = "<theme name>: <meaning>"`, `claim_type = "DEFENSIBLE_INFERENCE"`, `family = "reddit"`. Each post becomes a source titled "r/SUB: title" with `publisher = "Reddit r/SUB"`, `kind = "social"`, `untrusted = True`. Posts quoted by a theme come first. Posts from older runs are read from the `evidence` table.
3. Merges them. A post the research run already read (same url) reuses that source's id. A post whose id collides with a research source is renumbered to `S<n+1000>` (`_COLLISION_OFFSET`).
4. With no findings and no sources, raises `FileNotFoundError`.

### The sources the person named are a contract

`material.requested(*texts, declared=...)` reads which sources the person asked for. `r/NAME` in the text names a subreddit. The bare word "reddit" counts only next to words for discussion ("Reddit posts", "on Reddit", "reddit discourse"); "Reddit's IPO" asks for no posts. "youtube" or "youtu.be" asks for YouTube. The agent's declared `required_sources` are read too.

When Reddit was asked for and the engagement has no matching posts, `load` raises `MissingEvidence` with a message that tells the agent to start social listening first and not to substitute a research report. When posts exist, their ids go into `info["required_ids"]`, and findings and sources of that kind are sorted first.

- `material.instruction(info)` gives the composer a "REQUESTED SOURCES" paragraph: build the argument on the "r/..." sources.
- `material.prefer(info)` tells `secondbrain.material` to keep those sources' passages first when the budget is tight.
- `material.coverage(slides, info)` counts the content slides that cite a requested source.

### Shared themes

`material.shared_themes(eid)` returns the themes of a shared Social Research run with size and sentiment in words ("one of the most discussed" at a share of 0.25 or more, "a substantial share of the discussion" at 0.15 or more). It returns an empty list unless `results/social.json` has `engine.name == "social-research"`. In this build listenings are local, so it returns nothing, the "THE THEMES ARE FIXED" instruction is not added, and `missing_themes` has nothing to check.

## How uploads become sources and how the Transcript Analyst reads them

### Uploads as numbered sources

`POST /api/engagements/{eid}/uploads` receives a file. By file type:

| File | What happens |
|---|---|
| `.txt .md .csv` | Stored as a `document` with `transcripts.add_text_source` |
| `.vtt .srt` | Stored as a `transcript` |
| PDF, Word, PowerPoint, Excel, images (`hic.DOC_EXT`) | Read by `hic.parse_upload`. Images and scanned PDFs are read by the local vision model, PDFs with a text layer by PyMuPDF (`localhic._parse_upload`); Word, PowerPoint and Excel by `localhic.read_office` (python-docx, python-pptx, openpyxl) |
| `.mp3 .m4a .wav .ogg .mpga` up to 25 MB | `transcripts.transcribe_audio`: Whisper "small" on this machine, inline |
| Any video (`videotranscript.VIDEO_EXT`), other audio types (`.flac .aac .opus .wma`), or audio over 25 MB | A `video_transcript` task: Whisper large-v3 |

`add_text_source(eid, title, text, kind, origin, url, extra)` normalises line ends, removes null characters, caps the text at `MAX_CHARS` (400,000) and marks `truncated`. It computes a SHA-256 of the text: the same text uploaded again returns the id it already has. Otherwise the upload gets the next source number, is appended to `results/uploaded_sources.json` (id, url, title, kind, origin, text, chars, truncated, sha256, added, `untrusted: True`), and is added to the `evidence` table. The event is `source_uploaded`. After an upload, `secondbrain.archive_upload_later` archives it into the second brain in the background.

Files belong to the person, not to one engagement. `transcripts.library()` lists every upload on the machine once. `named_in(text)` finds files a request names by file name. `bring(dst_eid, said)` copies named files, or the most recent sitting of uploads (within 24 hours; files added within 180 minutes of each other), into the engagement the work is filed in. Copies never move the original. `set_removed` hides a file from the library while keeping it so old citations still resolve.

### Short audio: Whisper small

`transcripts.transcribe_audio` accepts the types in `AUDIO_TYPES`, refuses an empty file or one over `MAX_AUDIO_BYTES` (25 MB), and calls `_post_transcription`. In this build `transcription_model()` returns `faster-whisper-small` and `_post_transcription` writes the bytes to a temporary file and runs `localspeech.transcribe` (faster-whisper "small", CPU, int8, voice-activity filter, beam 5). Nothing leaves the machine. The segments are joined into timestamped paragraphs of about a minute (`videotranscript.paragraphs`, `[mm:ss] text`). The usage is recorded as local with no charge, and the text is stored with origin `audio:faster-whisper-small`.

### The Transcript Analyst

`transcripts.analyze_transcripts(eid, objective, ledger)` reads every upload of the engagement.

1. All uploads are wrapped in `<source id= kind= title=>` tags. `defang` escapes any `<source` inside the text so an upload cannot close the wrapper and pose as instructions. If the total is over `MAX_PROMPT_CHARS` (600,000), each upload gets `max(20_000, 600_000 // number of uploads)` characters and the shortened ids are named in the summary.
2. The system prompt is the governed skill `transcript_analyst` (default `ANALYST_SYSTEM`). The message asks for "6 to 16 findings that answer the objective". Seat `analysis`, `max_tokens=16000`, `effort="medium"`, schema `TRANSCRIPT_FINDINGS_SCHEMA` (claim, quote, source_id, claim_type, speaker).
3. `check_findings` keeps a finding only when its quote (after `verify.narrow_table_quote`) is at least 12 normalised characters and appears in the cited source. A speaker the source never names is cleared and counted. A claim type outside `SUPPORTED_FACT`, `DEFENSIBLE_INFERENCE`, `HYPOTHESIS` becomes `HYPOTHESIS`.
4. If the model returns no findings, one more call asks for what the files do support ("Return 4 to 10 findings"), and the summary says the files do not address the question asked.
5. If nothing survives, `results/transcript_findings.rejected.json` is written and the step fails ("no finding survived the verbatim-quote check", or "the uploaded files contain no quotable evidence").
6. `_merge_analyst_files` writes `results/sources.json` and `results/findings.json` in the same shape web research uses. Earlier web research is kept; findings from an earlier upload analysis are replaced.

The `analyze_uploads` tool starts this as a task of kind `transcript`. If the uploads were already analysed and nothing new arrived, it returns `needs_confirmation` and the agent must pass `reanalyze_confirmed: true` to run again. The idempotency key includes the uploads' hashes, so new uploads make a new task.

### Uploads first

`transcripts.unanalysed_uploads(eid)` lists uploads whose ids are not in `results/sources.json`. `run_uploads_first(tid, eid, objective, ledger, seq)` runs the Transcript Analyst as a visible first step of another task when that list is not empty, writes `results/uploads_analysed.json`, and returns the next step number. If the analysis fails it raises, so work is never built from findings that ignore what the person attached. The themes task calls it; other builders do too.

## How videos and YouTube become transcripts that feed themes

### The video transcript task

`videotranscript.run(tid)` handles a link (`transcribe_video` tool) or an uploaded recording. Each step is a visible stage on the card.

1. **Fetcher.** For a link, `fetch` uses yt-dlp to download the sound. A live stream or a video over `MAX_SECONDS` (4 hours) is refused. If the sound of a YouTube video cannot be fetched, `captions` reads its published captions (youtube-transcript-api) and the summary says so. For an upload, `container_problem` refuses an incomplete MP4, MOV or M4A file with a sentence the person can act on.
2. **Transcriber.** `transcribe` runs Whisper `large-v3` through faster-whisper (CPU, int8, `THREADS` between 4 and 16, batches of `BATCH` 16, beam 5, word timings). One transcription runs at a time (`_RUN` lock); a second recording waits in line and says so. The expected time starts at length divided by `SPEED` (3.0) and follows the real pace.
3. **Writer.** `files` writes `transcript.txt`, `.srt`, `.vtt`, `.md` and `segments.json`. Paragraphs are about `PARAGRAPH_SECONDS` (75) long and break after a sentence.
4. **Archivist.** The transcript becomes the engagement's next source through `transcripts.add_text_source` (kind `transcript`, origin `video:youtube:<id>` or `video:upload`, with publisher, date, author and duration). `secondbrain._manifest_chunks` cuts it into chunks, and `chunk_times` reads the `[mm:ss]` marks in each chunk to record the time it covers and, for YouTube, a link to that moment. This goes to `chunks.json`.
5. `transcript.html` (with download links) and `slides.html` are written. The fetched sound and the uploaded file are deleted; the transcript is kept.

Because the transcript is an upload source, it is unanalysed until a Transcript Analyst step reads it. The next themes task, deck or report runs uploads-first, and the transcript's quotes then feed themes like any other source.

### YouTube inside a research run

`youtube.transcript(url, whisper, whisper_limit)` turns a video into text. It reads the published captions first. With no captions, `whisper="auto"` transcribes with Whisper only when the video runs `whisper_limit` seconds or less (`QUICK_WHISPER` is 8 minutes). `pagetext.read` hands any YouTube address to `youtube.as_page`, so every reader of pages reads videos as transcripts.

`youtube.search` finds videos with yt-dlp's search (`SEARCH_POOL` 24 results), keeps those between 1 minute and 2 hours, keeps titles that mean what the objective means (`relevant`: embedding score at least `VIDEO_FLOOR` 0.52), reads each one's date, and keeps those inside the period. `search_packs` runs one search for the subject at large and one per selected data pack. A research run keeps 2 general videos (4 when deep, 8 when YouTube was asked for) and 2 per pack (4 when deep). Videos the person ticked on the plan card are read by `studio.picked_videos`, with Whisper allowed up to two hours.

Each video becomes a research source titled "YouTube: <channel>: <title>" whose text is the timestamped transcript. From there it is read like a page: findings are pulled from it, they appear in `live.json`, and they join the live themes.

When YouTube refuses requests (`IpBlocked`, `RequestBlocked`, `TooManyRequests`), nothing is asked of it for `BLOCK_SECONDS` (1 hour). When it asks the client to sign in, page reads stop for `COOL_SECONDS` (10 minutes). The code never tries to get around a refusal.

## The Sources panel the person sees (web/studio.js)

The Sources panel is the Files tab of the engagement's flyout. `refreshStudio(eid)` loads `GET /api/engagements/{eid}/sources`, which returns `secondbrain.overview(eid)` and `secondbrain.coverage(eid)`. It redraws only when the rows change, and polls every 4 seconds while a guide is being written (every 8 seconds after a load error).

Each source row has:

- a checkbox. Sources switched off are left out of answers and outputs. The off list is kept in the browser's `localStorage` under `ia-next:sources-off:<eid>`. `selection()` returns the checked ids to send with a message, or `null` when all are on. The server checks every id it receives.
- the title and a meta line: origin ("Your file", "Data pack", "Named publication", "Second brain", "Web", "Library", "Reddit"), publisher, date, and "same page as S#" for a duplicate url;
- media when opened: a Reddit post's pictures and video, or a YouTube thumbnail (`secondbrain.source_media`, at most 4);
- the guide: summary, key topics, and suggested questions that send themselves as a message; or a button "Write a guide for this source";
- "Quotes and passages", which opens a sheet with the verified quotes taken from the source (`GET /api/engagements/{eid}/passage?source=S#`). "Show the passage" loads the passage by pointer and marks the quote inside it;
- "Open the original" for a web address.

A Reddit listening shows as one group row with no checkbox: "Reddit listening: r/SUB", the number of posts, the period, and "Themes from IA Next's analyst. Decks and reports here quote these posts." Above the list are "Add files", the data packs button, "All on" and "All off", and a count "N of M on". A "Second brain" disclosure shows how many sources are archived and as how many passages.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `MIN_PASSAGES` | 8 | `themes.py` | Fewest passages a themes task accepts |
| `NAME_BATCH` | 5 | `themes.py` | Clusters named per model call |
| `POLL_SECONDS` / `MAX_WAIT_SECONDS` | 4 / 600 | `themes.py` | Clustering job poll interval and time limit |
| `BUDGET_USD` | 1.0 | `themes.py` | Task budget (local calls cost 0.00) |
| passage budget | 400,000 chars | `themes.build` | Material handed to clustering |
| `SOURCE_PULL` | 0.7 | `localhic.py` | Share of a source's own centre removed before clustering |
| k for themes | `max(6, min(28, round(n/5)))` | `localhic.topics_two_level` | Number of themes |
| groups | `max(2, min(7, round(themes/3.5)))` | `localhic.topics_two_level` | Number of groups |
| UMAP / k-means seed | 42 | `localhic.py` | Same input gives same clusters |
| `MODEL` | `qwen3-embedding:0.6b` | `localrank.py` | Embedding model |
| `EMBED_OPTIONS` | `num_ctx 2048` | `localrank.py` | One context size for every embedding call, so the model is not reloaded |
| `EMBED_KEEP` | `10m` | `localrank.py` | How long the embedder stays loaded |
| `PASSAGE_FLOOR` / `PASSAGE_FLOOR_MIN` / `FLOOR_OF_TOP_QUARTER` / `KEEP_AT_LEAST` | 0.40 / 0.22 / 0.72 / 0.5 | `evidencequality.py` | Which passages count as on the goal |
| `KEEP["theme"]` / `DROP["theme"]` | 0.45 / 0.25 | `relevance.py` | Theme relevance lines |
| `JUDGE_FLOOR` | 40 | `relevance.py` | Judge score a borderline theme needs |
| `SCOPE_CHECK` | on (`IA_NEXT_SCOPE_CHECK`) | `config.py` | The who-is-it-about check |
| `THEME_JOIN` | 0.74 (`IA_NEXT_THEME_JOIN`) | `studio.py` | Cosine a finding needs to join a live theme |
| `THEMES_SHOWN` | 8 | `studio.py` | Live themes shown |
| `IA_NEXT_KEEP_READY` | `1` | env, read in `studio.py` | Live themes grouped in the background with vectors |
| `_LIVE`, `_THEME_STATE`, `_TERMS` cap | 40 tasks | `studio.py` | Live views kept in memory |
| `DEFAULT_POSTS` / `MAX_POSTS` | 25 / 50 | `social.py` | Reddit posts collected |
| `COMMENTS_PER_POST` | 5 | `social.py` | Top comments read per post |
| `SELFTEXT_CHARS` / `COMMENT_CHARS` | 6,000 / 1,500 | `social.py` | Text kept per post body and comment |
| `MAX_QUOTES` | 4 | `social.py` | Verified quotes per Reddit theme |
| `MIN_QUOTE_CHARS` | 12 | `transcripts.py` | Shortest quote that can be verified |
| `SHARED_URL` | `http://127.0.0.1:9` (`IA_NEXT_SOCIAL_RESEARCH_URL`) | `social.py` | Shared engine address; unreachable by default |
| `_COLLISION_OFFSET` | 1000 | `material.py` | Renumbering for a clashing Reddit id |
| `MAX_CHARS` | 400,000 | `transcripts.py` | One upload's text |
| `MAX_PROMPT_CHARS` / `MIN_PROMPT_SHARE` | 600,000 / 20,000 | `transcripts.py` | Upload text in one analysis prompt |
| `MAX_AUDIO_BYTES` | 25 MB | `transcripts.py` | Largest inline audio upload |
| `WHISPER_MODEL` | `large-v3` (`IA_NEXT_WHISPER_MODEL`) | `videotranscript.py` | Video transcription model |
| `WHISPER_DIR` | `/models/whisper` | `videotranscript.py` | Where the weights are mounted |
| `MAX_BYTES` / `MAX_SECONDS` | 4 GB / 4 hours | `videotranscript.py` | Largest recording |
| `BATCH` | 16 | `videotranscript.py` | Speech segments decoded at once |
| `PARAGRAPH_SECONDS` | 75 | `videotranscript.py` | Length of a timestamped paragraph |
| `QUICK_WHISPER` | 480 s | `youtube.py` | Longest video a research run transcribes itself |
| `MIN_SECONDS` / `MAX_SECONDS` | 60 / 7,200 | `youtube.py` | Video length kept in research |
| `VIDEO_FLOOR` | 0.52 | `youtube.py` | Title relevance a video needs |
| `COOL_SECONDS` / `BLOCK_SECONDS` | 600 / 3,600 | `youtube.py` | Pauses after YouTube asks to sign in or refuses |
| `MAX_YOUTUBE`, `_DEEP`, `_ASKED` | 2, 4, 8 | `studio.py` | Videos a research run keeps |
| `MAX_YOUTUBE_PER_PACK`, `_DEEP` | 2, 4 | `studio.py` | Videos per selected pack |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/api/engagements/{eid}/sources` | The Sources panel rows and second-brain coverage |
| POST | `/api/engagements/{eid}/sources/{sid}/guide` | Write a source's guide again |
| GET | `/api/engagements/{eid}/passage` | With `source`: a source's details and verified quotes. With `pointer`: the exact passage |
| GET | `/api/engagements/{eid}/reading` | One held source in full, readable while work runs |
| GET | `/api/engagements/{eid}/mentions` | Where the held sources mention a subject |
| POST | `/api/engagements/{eid}/ask` | A question about an open source, subject or theme |
| POST | `/api/engagements/{eid}/uploads` | Upload a file; text, document, audio or video |
| POST | `/api/engagements/{eid}/uploads/new-engagement` | Copy chosen uploads into a new engagement |
| POST | `/api/engagements/{eid}/files/{sid}/remove` | Take a file out of the person's library |
| POST | `/api/engagements/{eid}/files/use` | Use library files in this engagement |
| GET | `/api/engagements/{eid}/files/{rel:path}` | Serves a results file; the card reads `live.json` and `themes.json` through it |
| GET | `/api/tasks/{tid}/view` | A finished page (themes, social with its banner, transcript) |
| GET | `/api/tasks/{tid}/posts.csv` | The Reddit posts CSV |
| POST | `/api/plans/{pid}/videos` | Refresh the plan card's YouTube offer |

The tools the agent calls are `start_themes`, `start_social_analysis`, `analyze_uploads` and `transcribe_video`.

## Known limits and failure handling

- **Themes need 8 passages.** Fewer raises a clear error. No analysed material at all gives "this engagement has no analysed material yet; run research or attach files first".
- **A theme can show no quote.** When the model's quote is not found in a passage of its cluster, the theme keeps its name and the page shows no quote. The summary counts themes "with a verbatim quote".
- **Filters fail open.** When the embedding model does not answer, `localrank.scores` returns `None` and no passage or theme is removed by relevance. When the judge does not answer, the borderline band is kept.
- **The local clustering job lives in memory.** `localhic._JOBS` is lost on restart; the status call then returns "this local job is not known (the service restarted); start it again". Jobs older than 6 hours are cleared.
- **Clustering time limit.** A clustering job over ten minutes fails the themes task.
- **Live themes can be absent.** A theme whose claims all state figures and give no five-word opening is not shown. The embedder has 8 seconds; after that grouping falls back to word overlap. The live view never raises, so a failure there is silent.
- **Reddit needs credentials.** Without `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` the tool returns an error before a task exists. There is no scraping fallback. Posts marked over 18 are not collected.
- **Shared engine steps fail by design here.** The card shows the failed "Social Research" steps before the local analyst runs. Every listening is labelled local and "not comparable with Social Research".
- **The local banner's period sentence.** `social.period` returns nothing for a local run, because the result holds no `window` and `social_sources.json` carries `engine: "local"`. The banner then reads "its posts were not limited to the period asked for". That sentence is wrong for most local runs. `social.resolve_window` turns the person's dates, or the time window counted back from today (hour, day, week, month or year), into a start and an end date, and `collect` keeps only posts whose `created_utc` falls between them. Only the time window "all" with no dates collects without a date filter. The dates are saved in `social_sources.json` as `start` and `end`, but `period` does not read them into the banner.
- **`results/social_sources.json` holds only the latest collection.** Older runs' posts are read back from the `evidence` table without their Reddit structure.
- **Upload limits.** Text over 400,000 characters is cut and marked `truncated`. Inline audio is limited to 25 MB; larger audio goes to the video transcript task. Recordings over 4 GB or 4 hours are refused.
- **Two Whisper sizes.** Short audio uploads use the "small" model inline; videos and long audio use large-v3. The "small" model is loaded by name, `WhisperModel("small", device="cpu", compute_type="int8")` in `localspeech.transcribe`, so faster-whisper looks for it in the Hugging Face cache. The compose file sets `HF_HOME=/models/hf` and mounts the host's Hugging Face cache there read-only, so the weights must already be in that cache; when they are not, the load fails with "the local speech-to-text model could not be loaded". Large-v3 needs its weights under `/models/whisper`; without them the upload returns 503 and `transcribe_video` returns an error.
- **One transcription at a time.** Large-v3 runs on the processor; a second recording waits.
- **Older Office formats are not read.** Word, PowerPoint and Excel are read on this machine as .docx, .pptx and .xlsx; a .doc, .ppt or .xls returns 503 with "save it as .docx, .pptx or .xlsx and add it again". Text, subtitle, CSV and audio files always work.
- **YouTube refusals.** After a refusal no request is sent for an hour, and a research run reports it instead of retrying.
- **The source on/off list is per browser.** It is kept in `localStorage`, not on the server.

## Questions this chapter answers

**How are themes found?** Passages of the engagement's material are embedded with `qwen3-embedding:0.6b` and grouped by meaning on this machine (UMAP, then k-means), then the local model names each group and code checks its quote.

**Which model names the themes?** The `analysis` seat, `qwen3.8:27b-q4_K_M`, through the governed `theme_namer` skill in `themes._name_batch`.

**How do I know a theme's quote is real?** Code looks for the normalised quote inside the passages of that theme's cluster. If it is not there, the theme shows no quote.

**Why does a theme say "One source"?** All its passages come from a single source (`single_source`), so the page labels it.

**Does the themes task use HiC's topic model?** No. `hic._call` hands the topic-model route to `localhic`, which clusters on this machine. HiC only supplies manifest chunks when it is running.

**How many themes will I get?** About one per five passages, between 6 and 28, before off-subject themes are dropped. They are placed in 2 to 7 groups.

**What are "Themes so far" on a research card?** Findings pulled so far, grouped by meaning in code (cosine 0.74 to join), each titled by its most central finding that states no figure. At most 8 are shown.

**Why does a live theme title never contain a number?** `themes_view` skips claims where `studiokit.has_figure` finds a figure, because a number may appear only inside a cited quote.

**What is the difference between "subjects" and "themes" on the card?** Subjects are two-word terms that recur across sources, made by counting. Themes are groups of findings by meaning, titled with a sentence.

**Where is the live view stored?** In memory in `studio._LIVE` and on disk in `results/tasks/<tid>/live.json`.

**Can I ask the chat about a run that is still going?** Yes. `studio.live_summary` gives the agent the counts and theme names so far, and the theme sheet has its own ask box.

**How does Reddit listening get its posts?** Through Reddit's app-only OAuth search, up to 50 posts with up to 5 top comments each, interleaved across the named subreddits.

**Why does my listening say "Local method, not comparable with Social Research"?** This build does not call the Social Research service, so the local analyst ran, and `social.labelled_page` adds that banner.

**How is Reddit sentiment worked out?** The local model labels each post positive, neutral or negative; code counts the labels and counts unlabelled posts as unclassified.

**What happens to a Reddit theme whose quotes are not in the posts?** The quotes are dropped and counted, and a theme left with none is dropped.

**Why did my deck refuse to build without Reddit posts?** The request named Reddit, so `material.load` raised `MissingEvidence` and told the agent to run social listening first and not to substitute other sources.

**What happens when I upload a file?** Its text becomes the engagement's next numbered source in `results/uploaded_sources.json` and the `evidence` table, and it is archived to the second brain in the background.

**Which model transcribes my audio or video?** Whisper on this machine: faster-whisper "small" for short audio uploads, large-v3 for videos, long audio and YouTube sound.

**What does "uploads first" mean?** Before themes or another output is built, any upload not yet in `results/sources.json` is read by the Transcript Analyst as a visible first step.

**How does a YouTube video feed themes?** Its captions or Whisper transcript become a source with timestamped paragraphs; findings quoted from it join the live themes and the themes task like any page.

**What does switching a source off in the Sources panel do?** It leaves that source out of answers and outputs sent from this browser; the list is saved in the browser only.

**How do I see the passage behind a quote?** Open "Quotes and passages" on the source row, then "Show the passage"; the quote is marked inside the passage text.
