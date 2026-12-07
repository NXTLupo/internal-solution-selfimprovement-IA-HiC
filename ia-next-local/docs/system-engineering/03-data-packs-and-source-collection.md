# Data packs and collection: where sources come from and how pages are fetched, dated and judged

## In plain words

IA Next Local answers research questions from real pages, posts and videos, never from the model's memory. A data pack is a named list of trusted places to look for one industry or theme: news feeds, journals, government data, company sites, Reddit communities and YouTube channels. When a person asks for research, code searches the chosen packs and the open web, reads each page in full, works out when it was published, and throws away anything too old or off the subject. A small local model helps only at the edges: it plans the search queries and judges borderline items. Everything that survives is numbered, stored and shown on the task card while the run is still going. A quick question such as "what is the news on X today" skips all of that and is answered in chat from news feeds and web search in a few seconds.

## Where this lives

| File | What it does |
|---|---|
| `ia_next/hic.py` | Keeps HiC's route names as the call surface and answers them on this machine (`_call`: render container, `localpacks`, `localhic`, then `_forward`, which refuses). Lists packs, searches pack sources (`pack_items`), picks packs for a request (`quick_packs`, `pick_packs`), fetches named publications through `localpacks.named`. Raises `HicUnavailable` when a route cannot be answered here. |
| `ia_next/localpacks.py` | Packs that live inside IA Next Local. Answers pack routes on this machine (`intercept`) and reads their feeds, news searches and research APIs. |
| `ia_next/local_packs.json` | The two local packs (Men's Health, FinTech): 330 sources, their subreddits and trigger terms. |
| `ia_next/pack_registry.json` | A read-only copy of HiC's source registry: 3,130 sources with kind, address and site. Copied once; IA Next Local's own since 5 Dec 2026 (nothing refreshes it from HiC). |
| `ia_next/pack_subreddits.json` | The subreddit list for each of HiC's 17 packs (27 to 50 per pack). |
| `ia_next/packindex.py` | The local pack index: a SQLite full-text table of every pack item ever read, the idle-time ingestion, and the feed probe. |
| `ia_next/packsources.py` | Decides the route for each source kind and reads the kinds a feed search cannot: site searches, landing-page crawls, YouTube channel feeds. |
| `ia_next/packsocial.py` | Searches each pack's subreddits through Reddit's API. |
| `ia_next/localsearch.py` | The web search step of research: a local model writes queries, SearXNG finds pages (`grounded`, `search`). |
| `search/settings.yml` | Settings for the self-hosted SearXNG container `ia-next-local-search`. |
| `ia_next/websources.py` | Health record per search provider, pacing, cache, and the keyless web sources (Wiby, Hacker News, Internet Archive, DuckDuckGo Instant Answer, Reddit search) plus two optional key slots (Brave, Marginalia). |
| `ia_next/wikipedia.py` | Wikipedia through the MediaWiki API. |
| `ia_next/webanswer.py` | A web question answered in chat: decides if a message is a web question, gathers items, has a model pick and word the stories, builds story cards. |
| `ia_next/webfiling.py` | Files the pages behind a web answer into the Library and the engagement's memory. |
| `ia_next/youtube.py` | YouTube search, the plan card's video picker, transcripts from captions or Whisper. |
| `ia_next/pagetext.py` | Reads one web address in full: main text, PDFs, doorway pages followed to the real document. |
| `reader/app.py` | The reader container (`ia-next-local-reader`, port 9510): Chromium for pages a plain fetch cannot read. |
| `ia_next/currency.py` | Dates and the research period: reads the period a request implies, parses every date format, dates a fetched page. |
| `ia_next/relevance.py` | The two-stage relevance gate: meaning scores with fixed floors, then a local judge for the borderline band. |
| `ia_next/localrank.py` | The embedding call behind every meaning score (`qwen3-embedding:0.6b`). |
| `ia_next/evidencequality.py` | Source quality tiers, the rebalance toward publishers and primary sources, readable-text checks. |
| `ia_next/studio.py` | `research_lead`: the collection step of a research run. `EarlyReader`: reads sources while collection continues. |
| `ia_next/web/packs.js` | The Data packs picker in the page. |

## What a data pack is and how many there are

A data pack is a named set of sources for one industry or theme. IA Next Local knows 19 packs. Seventeen were copied from HiC (the separate research suite on the same machine) into `ia_next/pack_registry.json` and are named in `hic.PACKS`: Advancement and Fundraising, Agriculture and Agribusiness, Energy and Utilities, Executive Search and Leadership Advisory, Financial Services, Government and Policy, Healthcare and Life Sciences, Higher Ed, Insurance, Retail and Commerce, Social Clubs and Membership Organizations, Travel Tourism and Museums, Workforce and Careers, AI Trends, Academic and Analyst, Creative AI, and Social Listening. Two packs live in IA Next Local itself and are added to `hic.PACKS` at import time from `localpacks.names()`: Men's Health (`mens_health`) and FinTech (`fintech`).

The registry also holds sources that sit in no pack: news wires, GDELT, Hacker News, Bluesky and similar. `hic.general_source_ids()` reads them from the registry (`/api/sources`, answered by `localpacks.intercept`), leaves out any id in a pack and any id starting with `wayback`, and caches the list for one hour. These general sources are searched on every research run under the pack name `general`.

### The structure of local_packs.json

`ia_next/local_packs.json` has two main keys. `packs` maps a pack id to its name, description, industries, subreddits and trigger terms. `sources` maps a source id to its name, kind, address (`url`), site (`domain`), the packs it belongs to and a section label.

| Pack | Sources | Subreddits | Trigger terms |
|---|---|---|---|
| Men's Health (`mens_health`) | 150 | 21 | 19 |
| FinTech (`fintech`) | 181 | 32 | 14 |

The file holds 330 sources in total. By kind: 176 `rss`, 85 `static_url`, 35 `youtube_channel`, 17 `api`, 13 `news_sites`, 4 `news_query`. A trigger term is a phrase such as "FDA approval" or "stablecoin"; an item that contains one is flagged and ranked higher (`localpacks._rank` adds 2 to the item's score for each trigger found).

### The structure of HiC's registry copy

`ia_next/pack_registry.json` holds 3,130 HiC sources. By kind: 1,735 `static_url`, 750 `rss`, 244 `web_search`, 238 `reddit_feed`, 97 `youtube_channel`, 49 `rest`, 7 `ckan`, 6 `socrata`, 2 `invidious`, 1 `gdelt`, 1 `jina`. `packsources.registry()` loads this file once and merges the local packs' sources into it, each marked `local`.

## How HiC's route names are answered on this machine: hic._call and HicUnavailable

Until 3 Dec 2026 `hic.py` called HiC's research proxy on the host (port 5012) with the token HiC publishes. On 3 Dec the owner asked "Why do we have to be coupled to HiC's containers?" and chose to bring all of it into IA Next Local: the data packs, the diagram renderer and PowerPoint exporters, and the second brain. The callers still say `hic._call(method, path, ...)` with HiC's route names, so nothing upstream changed, but no request leaves this machine for HiC. The proxy token, its runtime-config mount and `IA_NEXT_HIC_URL` were removed from the code and the compose file.

**The call path.** `hic._call(method, path, timeout, **kw)` tries four things in order:

1. `RENDER_ROUTES`: `/api/ai/diagram`, `/api/ai/diagram-pptx` and `/api/gold/export-pptx-multi` go to IA Next Local's render container (`render/diagrams.py`, chapter 11). A brand added in IA Next Local (`brands.py`) sends its own colours as `palette`.
2. `localpacks.intercept`: every pack and source route, answered from the copied registry (below).
3. `localhic.intercept`: HiC's paid routes, answered here (guides, uploads, themes, speech, documents) or refused.
4. `hic._forward`: refuses. It raises `HicUnavailable("IA Next Local does not call HiC, and nothing here answers <method> <path>")`. `hic.call_bytes` does the same for any file route that is not a render route.

**HicUnavailable** keeps its name from when these calls went to HiC. It now means a route could not be answered here: the render container is down ("IA Next's renderer is not running: start it with docker compose -f ia-next-local.compose.yml up -d ia-next-local-render"), it could not do the job, a paid route was refused, or a file had no text.

**The routes and who answers them.**

| Route | Used by | Answered by |
|---|---|---|
| `GET /api/source-packs` | `/api/packs`, `pick_packs` | `localpacks.intercept`: `{"packs", "totalSources"}`, every pack in the registry, industry packs first, with live source counts. |
| `GET /api/source-packs/<id>` | `pack_items`, `packindex`, `packsources` | `localpacks.intercept`: `{id, name, sourceIds, sourceCount}`. |
| `GET /api/sources` | `general_source_ids` | `localpacks.intercept`: the registry by category. |
| `GET /api/multi-search` | `pack_items`, `packindex.ingest`, `read_whole`, `probe` | `localpacks.intercept`: each readable source read here (`read_source`), results in the order asked. |
| `POST /api/sources/named` (no longer called) | `hic.named_publications` | `localpacks.named`, called directly (below). |
| `POST /api/parse-upload` | `parse_upload` | `localhic._parse_upload`: pictures and scanned PDFs by the local vision model, PDF text with PyMuPDF, Word, PowerPoint and Excel by `localhic.read_office` (python-docx, python-pptx, openpyxl). |

**The copied registry.** HiC's pack registry was copied into `ia_next/pack_registry.json` on 26 Nov 2026 (the copy script was deleted on 5 Dec; the file is IA Next Local's own): `{"packs": {...}, "sources": {...}}`, 17 packs and 3,130 sources on 3 Dec. It reads each pack's membership from HiC's `/api/source-packs/<id>` and each source's definition from HiC's proxy code by parsing it (`ast`), so a definition spread over several lines is read whole (the earlier regular expression missed 517 addresses). It keeps `KEEP` fields only (address, domain, base URL, query and limit parameters, results path, category, tier, default dataset). Run it by hand when HiC's packs change; the app never calls HiC for them. `localpacks.registry()`, `all_packs()` and `all_sources()` merge it with the local packs (Men's Health, FinTech).

**How each kind of source is read** (`localpacks.READABLE`): `rss` and `reddit_feed` as feeds, `news_query` as a feed with the query filled in, `api` through the known APIs, `news_sites` through Google News site queries, `rest` through `rest_template` and `_rest_items` (arXiv's subject class is upper-cased, `cat:cs.AI`; HiC had the same slip), `ckan` through `package_search`, `socrata` through the public catalog, `gdelt` through the GDELT document API. `static_url`, `web_search` and `youtube_channel` sources are reached by `packsources` (crawl, site search, channel feeds).

**Named publications.** `localpacks.named(names, query, per_name=3)` replaces HiC's `/api/sources/named`. For each name (up to eight): `resolve_name` matches registry sources whose name starts with it or holds it as a phrase, or whose domain is it; the publication's own feed or API is read for the query; a `site:` search on its domain fills the rest (`localsearch`); a name in neither the registry nor an address is looked for on the open web, keeping only a result whose host spells the name. Each page is read in full (`pagetext.read`, no browser) and kept when it has at least 400 characters. The status is `found`, `nothing` (known publication, no readable page) or `unresolved`.

**Measured on 3 Dec.** Pack search through HiC took about three minutes on Retail with timeouts; on this machine Higher Education took 2.6 s and Retail's 180 feeds 16 to 18 s. `PACK_BATCH = 25` and `PACK_WORKERS = 8` in `hic.py` set how many sources one multi-search asks and how many run at once.

## What the person picks: the Data packs picker

The Data packs picker is `ia_next/web/packs.js`. It opens in the right-hand flyout from the Data packs button (`#packBtn`). On load it calls `GET /api/packs` and receives the pack list, `general_sources` (how many registry sources sit in no pack), `pack_sources` (distinct sources inside packs) and `available`.

The flyout shows a filter box, two groups ("Industries" for packs of kind `industry`, "Themes" for kind `theme`), one row per pack with a checkbox, name, description and live source count, an "Auto" button and a "Done" button. The local packs are listed as kind `industry`. The row's description drops a stale leading count such as "250 free sources:" because the row shows the live count.

The choice is saved in the browser per engagement under the key `packs:<engagement id>` (or `packs:none`). An empty list means Auto. The button reads "Data packs: Auto", the single pack's name, or "N data packs". The chosen ids are sent with every message in the `packs` field of the message body. When the registry cannot be read the flyout says "The data packs could not be listed. Research still searches the web."

## How packs are chosen when the person picks none

Pack choice for a research run follows a fixed order in `studio.research_lead`: the packs the person selected (`brief["selected_packs"]`) win; else the packs the agent named (`brief["packs"]`); else `hic.pick_packs` chooses. If the plan card says "No data pack" (`brief["no_packs"]`), none is picked.

- `hic.quick_packs(text, limit=2)` runs in code with no model call so a plan card can appear in under a second. It strips presentation words from the request, joins multi-word terms ("higher education" becomes `higher-ed`), then counts how many words of the request appear in each pack's word list in `hic.PACK_WORDS`. It returns the packs with the most hits, at most two.
- `hic.pick_packs(text, ledger)` asks the fast seat's secondary model (`config.SEATS["fast"]["secondary"]`, MiniCPM) to choose one to three packs from the registry's pack listing, with a JSON schema that only allows real pack ids. It returns an empty list when the model does not answer.
- `hic.packs_for_choice(choice, text, picked)` turns the plan card's "Data packs" choice into packs: `auto`, `only:<pack id>`, or `none`.

## Every source kind and the path that reaches it

Each pack source has a kind, and `packsources.route(sid)` decides how that source is reached. The multi-search (`localpacks.intercept`) reads feeds and APIs; `packsources` reads the kinds it cannot.

| Kind | Route | Who reads it and how |
|---|---|---|
| `rss`, `rest`, `ckan`, `socrata`, `gdelt`, `jina`, and unknown ids | `multi` | `/api/multi-search`, answered by `localpacks.read_source`. |
| `web_search` | `site` | `packsources.site_items`: a `site:<host>` search with IA Next's own engine for up to 2 of the run's questions, 8 results each, 4 workers, 90 s budget. Only `https` results on that host and inside the period are kept. Tier 2. |
| `static_url` | `crawl` | `packsources.crawl_items`: reads the landing page. If the page declares an RSS or Atom feed, the feed is read and up to `PER_FEED = 10` entries that carry the question's words are kept. With no feed, `landing_links` takes same-site links that look like articles (a headline of 4 to 30 words, a path at least two segments deep) and keeps up to `PER_PAGE = 5`. 12 workers, 150 s budget. The feed address found is remembered per source in the index state key `feeds`. |
| `reddit_feed` | `reddit` | Not fetched as a feed. The subreddit is searched through Reddit's API by `packsocial.py`. |
| `youtube_channel` | `channel` | `packsources.channel_items`: the channel's public RSS feed, up to 3 videos per channel whose titles carry the question's words and whose dates sit in the period. Skipped while YouTube is refusing this machine. |
| `invidious` | `skip` | A dead connector. Never asked. |
| Local `news_query` | `multi` (local) | A Google News RSS search template; `{q}` is replaced with up to 8 words of the question. |
| Local `news_sites` | `multi` (local) | One Google News RSS search across several publisher sites (`site:a OR site:b`). Items from other sites are dropped; each item keeps the outlet Google News names. |
| Local `api` | `multi` (local) | A research API asked with the question (see below). |

`packsources.read_other_kinds(pack_ids, call, queries, window, budget_seconds)` runs the `site`, `crawl` and `channel` routes side by side in three threads for the chosen packs, with up to 3 queries, and stores everything found in the local pack index. It runs during a deep research run with packs chosen.

### How a local pack source is read

`localpacks.read_source(sid, q, limit)` reads one local source by kind. Feeds are fetched with `localpacks._feed`, which caches each feed for `FEED_CACHE_SECONDS = 1800` (half an hour) and parses it with `packsources.feed_items` (lxml in recovery mode, so broken markup still parses). `localpacks._api_items` knows the answer shapes of ClinicalTrials.gov, Europe PMC, OpenAlex, GDELT, openFDA, PubMed E-utilities (a search call, then a summary call for up to 10 ids), Crossref, the Federal Register and SEC EDGAR full-text search. An API that answers with XML is read as a feed. Any other JSON list of objects with a title and a link is accepted.

GDELT gets special handling because it allows one request every five seconds: calls are spaced `GDELT_SPACING = 6.0` seconds apart, a call that would wait more than `GDELT_MAX_WAIT = 20.0` seconds is skipped, and an HTTP 429 pauses GDELT for `GDELT_PAUSE = 900` seconds.

`localpacks.search_sources` reads up to `WORKERS = 8` sources at once, then calls `corroborate`. Corroboration marks a story that two different publishers carry: two items from different hosts, dated within one day of each other (or undated), whose titles share at least 40 percent of their combined words. Both get the flag `corroborated` and move to the front of their source's items. `localpacks.dedupe` keeps one item per (publisher host, normalized title).

## How a pack search runs: hic.pack_items

`hic.pack_items(pack_ids, query, keep, report, extra_ids, loose, queries, live)` returns the most relevant recent items from the chosen packs. It works in these steps.

1. **Collect source ids.** Every source of each chosen pack, plus `extra_ids` (the general sources), up to `MAX_PACK_SOURCES = 1500`.
2. **Keep only the multi route.** `packsources.multi_only` removes site-search, crawl, Reddit and channel sources; they are reached elsewhere.
3. **Drop set-aside feeds.** Feeds that hung when asked alone (`packindex.set_aside`) are left out of the live search.
4. **Order by recent productivity.** Feeds that most recently returned items (`packindex.productive`) are asked first.
5. **Search live in batches.** Batches of `PACK_BATCH = 10` sources, `PACK_WORKERS = 3` at a time, each with a `PACK_BATCH_TIMEOUT = 40` second timeout. Each feed is asked for 2 items, or 5 when its pack is in `loose` (a pack the person selected). The whole live search stops at `PACK_SEARCH_BUDGET = 75` seconds; batches not finished are counted in `left_to_index`.
6. **Search the local index.** `packindex.search` is asked with the query and every extra query, for the chosen packs plus `general`. This answers at once, even when a live feed hangs.
7. **Record.** New items go into the index (`packindex.remember`). Feeds in a failed batch become suspects when at least one other batch answered.
8. **Score.** Each query word is weighted by how rare it is among the candidates: `log((n + 1) / (df + 0.5))`. A word is distinctive when it appears in at most 30 percent of the items. An item with no distinctive word scores 0. If no word is distinctive (every item is on the subject), all query words count.
9. **Keep.** Items scoring above 0 and at least half the top score are kept. Items from `loose` packs follow, best match then newest. The first `keep` items are returned.

`pack_items` raises `HicUnavailable` only when every batch failed and the local index also held nothing. The `report` dict is filled with `sources`, `searched`, `answered`, `skipped`, `skipped_batches`, `local`, `set_aside`, `left_to_index` and `by_route`.

## The local pack index: what it stores and how it is searched

The local pack index is a cache of every item any pack search has returned, kept in the app's SQLite database by `packindex.py`. It lets a research run use pack items at once, even when a live feed is slow or down.

| Table | Contents |
|---|---|
| `pack_items` | `url` (primary key), `title`, `date`, `content`, `publisher`, `pack`, `tier`, `fetched`. |
| `pack_items_fts` | An FTS5 full-text index over title and content, kept in step by insert and delete triggers. |
| `pack_index_state` | Key and JSON value pairs: `packs` (packs recently used), `last_ingest`, `ingested` (per-pack time stamps), `whole`, `suspects`, `slow`, `productive`, `feeds`. |

`packindex.remember(items)` stores an item only when its address starts with `https://` and it names a pack. An item already held is replaced only when the new text is longer. Titles are cut to 300 characters, content to 60,000.

`packindex.search(pack_ids, query, since, limit=60)` takes up to 10 words of four or more characters from the query, matches any of them with FTS5, restricts to the chosen packs, and orders by BM25 with the title weighted 3.0 and the content 1.0. `since` leaves out items dated earlier; undated items stay.

`packindex.used(pack_ids)` notes which packs a person's work uses, for 30 days, so the idle pass keeps them current.

### Ingestion in the idle pass

The idle pass is background work that runs only when nothing else does. The scheduler loop in `schedule.py` ticks every 30 seconds; every 20th tick (about every ten minutes) it runs `idle_pass()` if no task is running or queued. Two of its steps belong to packs: "pack feed probe" and "pack index".

`packindex.maybe_ingest(call, idle)` runs at most every `INGEST_HOURS = 6` hours. It gathers the packs in recent use, each visible engagement's default packs, and `ROTATE = 3` other packs chosen by `rotation` (the packs read longest ago, never-read first), so every pack's index fills over time.

`packindex.ingest(pack_ids, call)` then, for each pack, within `INGEST_BUDGET_SECONDS = 300`:

1. Asks every source through `/api/multi-search` in batches of 3, for `PER_SOURCE = 10` items, first with the pack's own name as the query and then with up to 2 single topic words from `hic.PACK_WORDS`. Later queries go only to sources that have not answered yet.
2. Reads the still-silent RSS feeds directly from their addresses (`direct_feeds`): up to `DIRECT_FEEDS = 60` feeds per pass, 6 workers, keeping items from the last `FEED_DAYS = 120` days. Reddit feed addresses are skipped.
3. If the pack gained fewer than `REDDIT_FILL_BELOW = 10` items or holds fewer than `THIN_PACK = 60` in all, searches the pack's subreddits (`reddit_fill`, up to `REDDIT_FILL_POSTS = 25` posts per query) until the pack holds 60 items.

It records the event `pack_index_ingested`.

### Reading a whole pack for a deep run

`packindex.read_whole(pack_ids, call, queries, budget_seconds=240, per_source, workers=4, batch=2)` asks every multi-route source of the chosen packs for up to `per_source` items, once per query, for at most 3 queries. Sources are asked two at a time on four lines, because one hanging feed fails its whole batch. A (pack, query) pair read in the last 6 hours is not read again. Later queries go only to feeds that answered the first. The result says whether the first query reached every source (`complete`); when it did, the later `pack_items` call skips its live search (`live=False`) and works from the index alone. `studio.per_source_for(window)` sets `per_source`: 10 for a period up to 31 days, 20 up to 92 days, 30 beyond.

### The feed probe

A batch fails when one feed in it hangs, so good feeds are lost with it. The feed probe sorts the guilty from the innocent. Feeds of a failed batch become suspects (`packindex.suspects`). In the idle pass, `packindex.probe(call, owner, budget_seconds=240)` asks each suspect alone with the query "news" and a `PROBE_TIMEOUT = 45` second timeout. A feed that answers is cleared and its items kept. A feed that hangs is set aside for `RETRY_SLOW_DAYS = 7` days: live searches leave it out, and the index still serves whatever it published earlier. `hic.pack_owner()` supplies the map from feed id to pack. The event is `pack_feeds_probed`.

## Per-pack subreddits: how Reddit joins every pack

Every pack has its own list of subreddits, and a research run with packs chosen searches them. `packsocial.lists()` loads `pack_subreddits.json` and adds the local packs' subreddits. No model is called here. Reddit is read through app-only OAuth with the credentials `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` from the root `.env` (`social.credentials`); these two names are the only values from that file the compose file passes for Reddit.

`packsocial.search_names(subs, query, window, limit, objective, ...)` does the work:

1. Subreddits are joined 25 to a request (`PER_REQUEST = 25`, Reddit's combined-subreddit search). With no list, all of Reddit is searched.
2. Two query forms are tried: the first 8 words, and the first 3 words (Reddit's search wants every word present).
3. Each request asks for 100 posts sorted by relevance, with Reddit's time filter set from the period (`day`, `week`, `month`, `year`, `all`).
4. Posts created outside the period are counted as `older` and left out.
5. If there are more posts than the limit and an objective is given, posts are ranked by meaning against the objective (`localrank.scores`). Otherwise they are ranked by score plus twice the comment count.
6. The kept posts are read with their top comments and returned with subreddit, date, score, author and media.

`POSTS_PER_PACK = 6` posts per pack on a normal run and `POSTS_PER_PACK_DEEP = 20` on a deep run. `search_packs` reuses one Reddit token for all packs and pauses half a second between packs.

## Web search for research: the planner and SearXNG

Web search in a research run is done by `localsearch.grounded`, reached through `providers.gemini_generate(..., search=True)`. A local model proposes queries; code owns the pages, addresses and dates.

1. **Plan.** The search seat's model (`config.SEATS["search"]["primary"]`, Qwen 27B) receives `QUERY_SYSTEM`, which includes today's date (`currency.stamp()`) and the period label, and returns three to five queries as JSON (six to eight on a deep run). Each is cut to 160 characters. No queries means `ProviderError("the local search planner returned no queries")`.
2. **Search.** For each query, `_dated_news` reads Bing News RSS (only when the run has a period) and `localsearch.search` asks SearXNG at `config.SEARCH_URL + "/search"` with `format=json`, `language=en`, `safesearch=1` and the period's time range. News items and engine results are interleaved.
3. **Filter.** A result dated outside the period is dropped. Hosts in `SKIP_HOSTS` (YouTube, Facebook, Instagram, TikTok, Pinterest, X, Twitter) are dropped, except a YouTube video, which is kept and later read as its transcript. At most `PER_HOST = 2` results per host.
4. **Relevance first.** With a subject, stage 1 of the relevance gate (no judge) scores each result's title and snippet and drops clear misses.
5. **Order and cap.** Results are sorted by quality tier, then by meaning score, and cut to `MAX_RESULTS = 24` (48 on a deep run).
6. **Return.** The result has the shape the Research Lead expects: a text summary plus `groundingChunks`, each `{"web": {"uri", "title", "date", "publisher"}}`, and `webSearchQueries`.

### The SearXNG service and provider health

SearXNG is free software that queries public search engines. It runs as the container `ia-next-local-search` on the app's Docker network with no published port, no key and no account. `search/settings.yml` turns on JSON output, sets safe search to 1 and turns the rate limiter off.

Public engines often refuse automated requests. `websources.py` never works around a refusal; it waits. Every provider has a health record. `websources.classify` sorts a failure into `refused` (HTTP 401, 403, 429, or text such as "captcha" or "too many requests"), `timeout`, or `error`. `websources.record` applies the cooldown table:

| Failure | Failures before a cooldown | First cooldown | Each later cooldown | Cap |
|---|---|---|---|---|
| `refused` | 1 | 45 s | 600 s times the count | 3,600 s |
| `error` | 1 | 60 s | 300 s times the count | 1,800 s |
| `timeout` | 2 | 120 s | 300 s times the count | 1,800 s |

SearXNG's five general engines (`SEARX_GENERAL`: brave, duckduckgo, google cse, startpage, wikipedia) are tracked one by one from its own `unresponsive_engines` report. A query asks only the engines that are not cooling down. When all are cooling down, `localsearch.search` falls back to `websources.general`: Brave's API and Marginalia when keys exist, then Wiby. Calls to SearXNG are spaced `SEARX_GAP = 1.5` seconds apart. Answers are cached 1,800 seconds, empty answers 300 seconds.

### The other web sources

| Source | Function | Notes |
|---|---|---|
| Wiby | `websources.wiby` | An independent index of plain pages. Keyless. |
| Hacker News | `websources.hackernews` | Algolia's public search API, limited to the period. |
| Internet Archive | `websources.archive` | Advanced search, 8 rows. |
| DuckDuckGo Instant Answer | `websources.instant_answer` | A summary and up to 4 related topics. |
| Reddit, site-wide | `websources.reddit` | Through the app's Reddit API access; absent when no Reddit app is configured. |
| Brave Search API | `websources.brave` | Only when `BRAVE_API_KEY` is in the root `.env`. Paced 2.0 s apart. |
| Marginalia | `websources.marginalia` | Only when `MARGINALIA_API_KEY` is set. Paced 0.5 s apart. |
| Wikipedia | `wikipedia.search` | MediaWiki API: opening paragraphs (1,200 characters), lead picture, last edit date. Calls spaced 0.25 s, cached 1,800 s. |

Every source returns items in one shape: `title`, `url`, `publisher`, `date`, `snippet`, `via`, `thumbnail`.

## Web questions answered in chat

A web question is a lookup, a news question or a live result that is answered in the conversation, with no engagement, plan card or artifact. `webanswer.py` handles it.

### How a message is recognized as a web question: allowed() and wants()

`webanswer.allowed(said)` is true when the message is at most 400 characters and asks for no deliverable: it matches none of the words in `_WORK` (report, deck, slides, themes, persona, deep research, data pack, any hashtag and so on). The composer's Web search toggle uses `allowed` alone.

`webanswer.wants(said)` is true when `allowed` is true and either the message carries a web word (`_WEB`: "search the web", "look up", "news", "headlines", "what's new", "latest on", "current price" and similar), or it names a live result (`_LIVE`: score, who won, weather, stock price, election results) together with a time word (`_NOW`: tonight, today, yesterday, right now, latest, next).

In `agent.py`, a turn is answered by the web path when the toggle is on and `allowed` passes, or when `wants` passes. The agent's `web_search` tool calls the same `webanswer.answer`.

### Gathering the items

`webanswer.answer(said, ledger, on_processor)` runs these steps.

1. **Period.** A news question (`_NEWS` matches) defaults to the last 7 days; a plain lookup has no period. A word such as "today" makes the window strict.
2. **Topic.** `webanswer.topic` strips the words that only say "search" or "today" and returns the subject (at most 120 characters), or "top stories".
3. **Gather.** `webanswer.gather(q, w, news)` runs every source in parallel. A lookup (no news words, no period) asks SearXNG's general engines, Wikipedia, Wiby, DuckDuckGo Instant Answer, Reddit, Hacker News, the Internet Archive, Brave and Marginalia. A news or dated question asks SearXNG's general engines, Bing News RSS, Google News RSS, SearXNG's news category, Reddit, Hacker News and Brave. When a lookup gets fewer than `LOOKUP_MIN = 5` open-web items, the two news feeds are read too, with no date limit. Each feed has a `FEED_TIMEOUT = 8.0` second timeout; Google News and Bing News are asked a second time when the first reply is empty. Items are deduplicated by address and by normalized headline.
4. **Filter.** A site's front page (an address with no path) is not a story. A lookup keeps only items that name its subject (`about`). With a period, only items dated inside it stay. On a strict "today" window with fewer than `MIN_TODAY = 5` items, items dated yesterday are kept separately and labelled.
5. **Cluster.** `webanswer.cluster` groups items that report the same story (at least 3 headline words in common and at least half of the shorter headline's words), and orders groups by number of outlets, then by date. At most `MAX_ITEMS = 24` groups go to the model, plus Reddit threads cut by that limit, so that up to `REDDIT_SLOTS = 3` Reddit threads always join (a post is one outlet, so it used to sort under stories many outlets carry).
6. **Read the pages.** `webanswer.read_pages` opens the top `READ_PAGES = 8` items' pages with `pagetext.read` (no browser, no doorway following) and up to three Reddit threads with `websources.reddit_thread`, which reads the post and its top five comments through the app's Reddit API access, since Reddit refuses a plain page read. All reads run in parallel and are waited for at most `READ_SECONDS = 12`; a slow site is left behind. A page's main text, cut to `PAGE_CHARS = 1600` characters, replaces the feed's snippet when it says at least 200 characters more. Google News redirects and videos are not opened. On the processor (a studio task running) only 4 pages are read, at 900 characters each.

If nothing remains, `answer` returns `None` and the agent's model replies instead.

### Wording the answer

One short model call picks and words the stories. The model is the orchestration seat's primary (Qwen 27B), or the fast seat's primary (MiniCPM) when a studio task is running (`on_processor=True`), so the answer never waits for a running task. The model sees numbered items (outlet, date, outlet count, headline, and the page's opening text or the feed's summary) and returns up to `MAX_STORIES = 8` stories for news, or up to `LOOKUP_POINTS = 8` points for a lookup, each two or three sentences of at most 75 words with the item numbers it rests on (`max_tokens=2400`). A Reddit item is worded as what people in the named subreddit report, never as fact. Code drops any item number the model invents, drops a line that talks about "the provided items", replaces em-dash characters, and writes every link and date itself as `[outlet, date](address)`. When every item a point rests on carries only its headline (`_thin`: no page was read and the snippet only repeats the headline and outlet, as with most Google News items), code keeps the point's first sentence, because the model padded such points with background the items never stated. If the model fails, the dated headlines are used as the stories.

Until 6 December the model saw only a 320-character snippet per item and wrote one sentence of at most 32 words; the owner found the answers too shallow. A live check that day: a lookup took 35 seconds (10 pages read, Reddit comments quoted), a news question 28 seconds.

The reply ends with a count ("Read N results from news feeds and web search; M carry today's date. Opened K of the pages to read their text.") and links to Bing News and Google News for more. The `web_answer` event records `pages_read`.

### Story cards and pictures

`webanswer.story_cards` turns each chosen story into a card: summary, headline, outlet, "Today" or "Yesterday" or a date, up to two other outlets that carried it, a picture, whether it is from late yesterday, and why it is the person's (`personal.for_you`). The person's stories sort first. A story whose feed gave no picture gets one from `find_picture`: the headline is looked up in Bing News, and a result sharing at least 60 percent of the headline's words gives its picture and the publisher's own link; otherwise the story's page names its picture (`og:image`). All picture lookups together wait at most `PICTURE_SECONDS = 8.0`.

`webanswer.media` adds up to 12 images and 6 videos from SearXNG's image and video categories. It leaves out ads and trackers (`_AD_HOSTS`), shop listings (`_SHOP`), icon libraries (`_ICONS`), a list of engines that never show the subject (`_MEDIA_ENGINES_OFF`), and any picture whose title does not carry the question's words. Videos are held to `youtube.relevant` with the judge band on.

### Filing a web answer to the Library

After a web answer is sent, `webfiling.keep_later` starts a background thread that calls `webfiling.keep`. No model is called. For each item behind the answer that the engagement does not already hold:

1. The page is read in full with `pagetext.read(url, deep=True, browser=False)`, 4 at a time (`READ_WORKERS = 4`). If the page cannot be read, the headline and summary are kept instead.
2. The source gets the id `web_` plus the first 12 hex characters of the SHA-1 of its address, the kind `article`, and `web_answer: True`.
3. `secondbrain.file_locally` stores it as evidence and cuts it into passages.
4. The engagement's `results/sources.json` gains the source.
5. The engagement's memory gains one note: the question and the first lines of the answer (up to `NOTE_CHARS = 600`), with the source label "web answer".

The pages go to the engagement in focus, or to a hidden engagement titled "Web answers" (`WEB_ENGAGEMENT`), created the first time it is needed. `webfiling.notes_matching` lets chat's recall find earlier web answers by shared words. The event is `web_answer_filed`.

### A web question with a data pack selected

`agent.deep_after_web` handles a web answer when a pack is selected. If the message asks for research (`webanswer.research_intent`: research, studies, evidence, trials, papers and similar), the web answer shows first, its pages are filed into the engagement, and a research plan with those packs starts on a card. Any other question gets a one-tap offer "Deep research with <pack names>".

## YouTube: the video picker, transcripts and Whisper

A YouTube video joins research as its transcript. `youtube.py` runs every step on this machine at no cost.

### Searching and filtering videos

`youtube._search_entries` uses yt-dlp's YouTube search (no key), asking for `SEARCH_POOL = 24` results. When the period is a year or less, a second search uses YouTube's own upload-date filter (`uploaded_filter`), and those results are read first. Videos shorter than `MIN_SECONDS = 60` or longer than `MAX_SECONDS = 7200` (two hours) are left out. `youtube.relevant` keeps a video only when its title scores at least `VIDEO_FLOOR = 0.52` by meaning against the subject; with `judge_band` on, titles between 0.40 and 0.52 are judged by the local model and kept at 40 or above. When the embedding model does not answer, a title must carry two of the subject's words (one when the subject has fewer than three).

`youtube._probe` reads each candidate's page for its upload date and length, 3 at a time (`PROBE_WORKERS = 3`), and remembers the result per video.

### The plan card's video picker

`youtube.candidates(queries, window, n=PICKS, objective, packs)` builds the list a plan card offers before anything is transcribed: up to `PICKS = 10` videos, each with id, address, title, channel, run time, date, thumbnail and where it came from ("search" or "pack channel"). It searches up to 4 queries, adds recent videos from the selected packs' own YouTube channels (`_channel_videos`, up to 40 channels), applies `relevant` with the judge band, and keeps only videos inside the period. `plan.py` builds the queries with `youtube.topic_query` (the subject's words, without "Research how" or a pack clause) and `youtube.pack_query` (the subject in the pack's industry). `POST /api/plans/{pid}/videos` refreshes the offer when the card's period or pack choice changes.

When the card offered videos (`brief["video_offered"]`), the run reads only the ticked ones (`brief["video_picks"]`, at most 10) through `studio.picked_videos`. `studio.video_allowed` blocks every other route from carrying a video. A ticked video is kept whatever its date, marked `requested`.

### Transcripts and Whisper

`youtube.transcript(url, whisper, whisper_limit)` returns the text of one video.

1. A live stream is refused. A video longer than `videotranscript.MAX_SECONDS` (four hours) is refused.
2. The video's published captions are tried first (`videotranscript.captions`, English).
3. With no captions, Whisper large-v3 on this machine transcribes the sound when allowed: `whisper="auto"` allows it for videos up to `whisper_limit` seconds (`QUICK_WHISPER = 480`, eight minutes, by default); `"always"` tries Whisper first; `"never"` uses captions only. The sound is downloaded to a temporary folder that is deleted afterwards.
4. The text is cut into timestamped paragraphs, so a citation can open the video at that minute (`youtube.moment`).

A general research search uses captions only (`whisper_limit=0`) unless the person asked for YouTube. A video the person ticked may use Whisper up to two hours. A transcript shorter than 400 characters is not kept by a search.

`pagetext.read` hands any YouTube address to `youtube.as_page`, so every reader of pages reads videos as transcripts.

### When YouTube refuses

If YouTube answers with its sign-in check, page reads stop for `COOL_SECONDS = 600`. If a captions request fails with `IpBlocked`, `RequestBlocked` or `TooManyRequests`, nothing is asked of YouTube for `BLOCK_SECONDS = 3600`, and a papercut (a logged friction record) is filed. `youtube.refusing()` is checked before every search, probe and captions read.

## Fetching and cleaning a page: pagetext and the reader service

`pagetext.read(url, deep=True, browser=True, video="auto")` returns the fullest genuine text behind one address.

1. **Plain fetch.** `_read_one` fetches with an honest user agent (`ia-next-local/0.2; research reader`), an 18 second timeout, and size limits of 8 MB for HTML and 40 MB for a PDF. A PDF is read page by page with PyMuPDF, block by block, with hyphenated line ends mended. HTML goes through trafilatura, which keeps the main text with paragraphs, lists and tables and leaves out menus and footers. If trafilatura finds under 200 characters, a tag-stripping fallback is used. `drop_notices` removes short paragraphs that are cookie banners or ad-blocker requests.
2. **Wall check.** `is_blocked` marks a short text (under 6,000 characters) whose opening matches bot-wall, paywall or error wording. Such a page is never kept as evidence.
3. **Browser, when needed.** `wants_browser` sends the page to the reader service when the plain fetch was refused or failed, or when the page has under 800 characters of text and looks built by JavaScript. It never does so for a PDF or for HTTP 402, 404, 410 or 429.
4. **Doorway following.** `looks_like_doorway` is true when the text is under `DOORWAY_CHARS = 2500` characters, ends in a teaser such as "read more", or the page declares a PDF and has under 8,000 characters. `follow_links` then tries up to `FOLLOW = 3` links: the declared PDF (`citation_pdf_url`), an arXiv abstract's PDF, links ending in `.pdf`, and links labelled "download", "full report", "full text" or "read more". A home page or section index (`is_index`) follows only a declared PDF. A second doorway behind the first may be followed too, within `BUDGET = 5` addresses in total.
5. **Same subject.** A followed article (not a declared PDF) is kept only when `about_the_same` passes: at least 40 percent of the landing page's title words appear in the followed page's title or opening.
6. **Longest genuine text wins.** A followed document replaces the page only when it is clearly longer (`_clearly_more`: more than 1.3 times the length and at least 400 characters more).

The result names the document read (`url`), the address asked for (`landing`), how it was reached (`via`: page, pdf, linked article, linked PDF, video transcript), the addresses tried (`followed`), and a plain `reason` when it failed.

### The reader service

The reader is a separate container, `ia-next-local-reader`, built from `reader/` (FastAPI and Playwright Chromium on port 9510, user `reader`, read-only file system, no volume, no keys, no published port). `POST /read {url, wait_ms}` opens the page in a fresh browser context, waits, clicks one cookie, age or disclaimer gate if it finds one (`GATE_SELECTORS`, then `GATE_TEXTS`), and returns the rendered HTML (up to 8,000,000 characters). It does not scroll, because a site that appends the next story on scroll would hand back the wrong story. It blocks images, media and fonts, and refuses every request to a private, loopback or single-label address (`public_host`), so a page cannot reach other containers. It does not solve bot checks: a page showing one is reported with the reason "the site showed a bot check; the reader does not get past those". It renders 4 pages at a time; `pagetext` holds the same 4 slots (`READER_SLOTS = 4`) and waits up to 60 seconds per page.

## Dates and the research period

`currency.py` decides the research period and dates every source, all in code. Dates are `YYYY-MM-DD` in the owner's time zone (`IA_NEXT_TZ`, default `America/New_York`).

### How the period is read from a request

`currency.window(text, default_days)` returns `{days, since, until, label, why, strict}`. It checks, in order:

| The request says | Days | Label |
|---|---|---|
| today, tonight, this morning | 1 (strict) | today |
| yesterday, last 24 hours, overnight | 2 | since yesterday |
| this week, past few days | 7 | the last 7 days |
| this month | 30 | the last 30 days |
| this quarter | 91 | the last 3 months |
| this year, year to date | 365 | the last 12 months |
| "last 90 days", "past three months", "going back 90 days", "a 90-day window" | the number times the unit | the last N days or months |
| "since 2023", "in 2024" | days since 1 January of that year | since YEAR |
| history, timeline, decades, over time | none | any date |
| nothing | `RESEARCH_DAYS = 30` | the last 30 days |

`strict` marks a calendar-day request, where every item must carry that date. The plan card offers the choices in `PERIOD_CHOICES` (1, 7, 30, 90, 365, any); `currency.for_choice` turns a choice into a window. `currency.search_range` maps a window to a search engine's time range: day (up to 2 days), week, month, or year. `currency.stamp()` is the sentence every planning prompt carries: "Today's date is ...".

### How a source gets a date

`currency.parse_date(raw)` accepts ISO dates with or without a time, RFC 2822 feed dates, "23 November 2026", "Nov 23, 2026", `2026/10/05`, US-style `06/02/2026`, and epoch seconds or milliseconds. A timestamp with a zone is converted to the owner's zone, except midnight, which is how feeds write a date with no time. A date before 1990 or more than two days in the future is rejected.

`currency.page_date(raw_html, url, headers)` dates a fetched page and names the basis: page metadata tags (24 keys such as `article:published_time`), JSON-LD `datePublished`, a `<time>` element, a date in the address, a byline in the opening text ("Published November 20, 2026"), and last the `Last-Modified` header. `studio._page_text` discards a date whose only basis is `last modified`, since that says when a file changed, not when it was published.

`currency.inside(date, window)` returns True, False (older), or None (undated). `currency.spread` counts a collection against a window. `currency.tier` labels each source `current`, `background` or `undated`.

## How a source is judged on-topic: the relevance gate

The relevance gate in `relevance.py` is one test for everything research keeps: an item stays because it is about what the person asked, never because of where it came from. HiC's method is used here with local models: a meaning score first, then a judge with HiC's 0 to 100 rubric for the uncertain cases.

**The subject.** `relevance.subject_of(request)` returns the request's subject without a research label ("Deep research on") or a pack clause ("using the Men's Health pack"). `studio.research_subject(brief)` adds the scope when it adds new words.

**Stage 1, by meaning.** `localrank.scores` embeds the subject and each item's title plus the first `OPENING = 600` characters of its text with the local embedding model `qwen3-embedding:0.6b` (Ollama `/api/embed`, context 2,048) and returns the cosine similarity. Fixed floors decide:

| Kind of item | Kept at or above (`KEEP`) | Dropped below (`DROP`) |
|---|---|---|
| source (title and opening) | 0.52 | 0.36 |
| title (a video title) | 0.52 | 0.40 |
| finding | 0.45 | 0.30 |
| theme | 0.45 | 0.25 |

**Stage 2, the borderline band.** Items between the two floors are judged by `relevance.judge`. The analysis seat's primary model (`config.SEATS["analysis"]["primary"]`, Qwen 27B) scores up to `JUDGE_BATCH = 20` items per call from 0 to 100 using `JUDGE_SYSTEM`: 90 to 100 answers the subject directly, 70 to 89 is closely on it, 40 to 69 is tangential but informs it, 0 to 39 is off the subject. An item under `JUDGE_FLOOR = 40` is dropped. Verdicts are cached per (subject, text).

**Fail open.** When the embedding model does not answer, nothing is dropped. When the judge does not answer for an item, the item is kept. The report says which happened.

**Protected items.** The `protect` function names items that are never judged. In a research run these are the person's own Reddit listening, named publications, ticked videos (`requested`) and ticked Library pages (`reused`).

`relevance.gate` returns `{kept, dropped, report}`. Each item gains `relevance` (its meaning score) and, when judged, `judged`. `relevance.describe(report)` writes the line for the "How this was made" panel, for example "18 of 24 kept as on the subject; 5 borderline judged by the local model, 2 of them dropped".

## Source quality labels and the rebalance

`evidencequality.grade(url, pack, pack_tier, kind)` gives every source a tier from its address and its pack.

| Tier | Label | Rule |
|---|---|---|
| 1 | primary source | A host ending in `.gov`, `.edu`, `.mil`, `.int`, `.ac.uk` and similar, or in `PRIMARY_HOSTS` (journals, survey bodies, international organizations). |
| 2 | publisher | A host in `PUBLISHER_HOSTS`, or any item from a named pack (not `general`), or a pack tier of 2 or better. |
| 3 | other site | Everything else. |
| 4 | self-published or press release | A host in `SELF_HOSTS` (Medium, Substack, LinkedIn and similar) or `RELEASE_HOSTS` (PR Newswire, Business Wire and similar), or an address containing `/press-release`. |
| 0 | no label | Social listening and the person's own files. |

`evidencequality.stamp(source)` writes `quality` and `quality_label` once. `evidencequality.mix(sources)` reports the share from tiers 1 and 2.

`evidencequality.rebalance(sources, protect)` removes the least relevant tier 3 and 4 sources until tiers 1 and 2 make up `STRONG_SHARE = 0.6` of the collection. It never removes a protected source, never more than half of the unranked sites, and does nothing when the collection has fewer than six strong sources.

`evidencequality.readable(text)` is false when at least half of a fetched page is page furniture (menus, sign-up prompts) or scrambled text. Such a page is not a source.

## The Research Lead step: collection in order

`studio.research_lead(eid, brief, ledger, tid)` is the collection step of a research run. It produces the numbered source list the Analyst reads. The steps, in the order they run:

1. **Requested sources.** `material.requested` finds sources the person asked for (Reddit, YouTube). Reddit listening already in the engagement is taken, up to `MAX_SOCIAL_SOURCES = 24` posts; if there is none, the run will read Reddit itself.
2. **The period.** The window from the plan card, or `currency.window` of the request. When no period was named anywhere, the run collects up to `FILL_DAYS = 90` days back but keeps the last 30 days first (see step 14).
3. **Plan and search the web.** `providers.gemini_generate(search=True)` runs `localsearch.grounded` on the search seat. The card says "planning searches for sources published in <period>".
4. **The early reader starts** (see below).
5. **Ticked Library pages.** Pages the person ticked on the plan card (`brief["library_picks"]`) join first, marked `reused`. No Library page joins on its own.
6. **Named publications.** `_collect_named` calls `hic.named_publications`; pages with under 400 characters of content are skipped; each is marked `requested`.
7. **Packs.** The chosen packs and the registry's general sources are searched with a keyword query built by `studio.keywords` from the planner's queries (up to 10 distinct subject words, without years and filler). On a deep run with packs chosen (`config.DEEP_WHOLE_PACK`), `packindex.read_whole` and `packsources.read_other_kinds` first read every source of the packs within `config.DEEP_PACK_SECONDS = 240`. Then `hic.pack_items` returns candidates, stage 1 of the relevance gate drops clear misses, and candidates with under 1,500 characters of content are read in full, 10 pages at a time. An item is kept when it is inside the period, has at least 400 characters, and its publisher has not reached its cap.
8. **YouTube.** The ticked videos, or `youtube.search_packs`: one search on the subject at large and one in each pack's industry.
9. **Pack subreddits.** `packsocial.search_packs`, and the named subreddits or all of Reddit when the person asked for Reddit. Posts join with kind `social`.
10. **Web pages.** The planner's pages are read side by side, 10 at a time, through `pagetext.read`. A page is dropped when it has under 400 characters, resolves to a redirect host (`REDIRECT_HOSTS`: Google, Bing, DuckDuckGo and aggregators), is not `readable`, or is older than the period. Tier 4 pages are held back and join only when the collection has fewer than `MIN_STRONG_BEFORE_WEAK = 10` sources, at most `MAX_WEAK_SOURCES = 2` of them.
11. **Relevance gate, both stages**, over every source. If the gate would leave no collected source, the three nearest stay and the report says so. Events: `relevance_gate`, `sources_off_topic`.
12. **Rebalance** toward publishers and primary sources. Event: `sources_rebalanced`.
13. **Unfile.** Pages the early reader filed and the checks then dropped are taken out of the Library again (`secondbrain.unfile`).
14. **Period fill and currency bar.** With no named period, `apply_fill` keeps older pages, newest first, only until the evidence floor of the run's detail level is met, each marked with its age. The floor comes from `studio.fill_floor`: the source count of `depthlevel.need("start_deck", level)`, which is 4 for concise, 10 for standard and 30 for detailed (the matching finding counts are 6, 14 and 40), and never under `MIN_CURRENT_SOURCES = 4`. With a period, undated pages leave until the share inside the period reaches `currency.RESEARCH_BAR = 0.8` (1.0 for a strict "today" window).
15. **File and write.** New sources are filed in the Library on this machine (`secondbrain.file_locally`). The step writes `sources.json`.

### Caps on what a run keeps

| Constant | Value | Meaning |
|---|---|---|
| `MAX_PACK_SOURCES` | 10 | Pack items kept per run. |
| `MAX_SELECTED_PACK_SOURCES` | 20 | Pack items kept when the person chose the packs. |
| `config.DEEP_PACK_SOURCES` | 60 | Pack items a deep whole-pack run may keep. |
| `MAX_PER_PUBLISHER` | 2 | Items from one publisher (3 from a selected pack; `config.DEEP_PER_PUBLISHER = 4` on a deep whole-pack run). |
| `MAX_WEB_SOURCES` | 14 | Web pages kept (28 on a deep run). |
| `MAX_UNDATED` | 2 | Undated pages a dated run keeps from packs, and again from the web (6 from packs on a deep whole-pack run). |
| `MAX_YOUTUBE`, `MAX_YOUTUBE_DEEP`, `MAX_YOUTUBE_ASKED` | 2, 4, 8 | Videos on the subject at large: always, deep, asked for. |
| `MAX_YOUTUBE_PER_PACK`, `MAX_YOUTUBE_PER_PACK_DEEP` | 2, 4 | Videos per selected pack. |
| `MIN_CURRENT_SOURCES` | 4 | Fewer sources inside the period than this stops the run. |
| `PAGE_CHARS` | 120,000 | Characters of a page kept. |

### What is stored and what the person sees

Every kept source is numbered `S<n>` after the engagement's highest existing number, so a run never overwrites an upload. `store.add_evidence` indexes it. `studio.live` adds it to the task's live view at `/data/engagements/<id>/results/tasks/<tid>/live.json` (title, publisher, date, pack, address), which the task card reads while the run goes on.

The step writes `/data/engagements/<id>/results/tasks/<tid>/sources.json` with: `summary`, `sources` (earlier ones plus new), `queries`, `reused_from_second_brain`, `requested_publications`, `data_packs` (chosen packs, who chose them, coverage, the pack query, YouTube and Reddit reports, kept counts per pack), `window`, `currency` (the spread and what was left out), `fill`, `quality` and `archived`. The engagement-level `results/sources.json` is the latest successful copy, published only on success.

The step's summary line on the card reads like: "22 sources collected and read (18 from the last 30 days, 2 older ...); 9 kept from data packs (Higher Ed 6, ...); 2 YouTube videos read as transcripts; 6 Reddit posts ...; 3 collected items left out as off the subject".

### The early reader

`studio.EarlyReader` lets the Analyst's reading begin while sources are still arriving. It starts when `EARLY_READER` and `LIBRARY_FILING` are on and the task has an id. Each source the Research Lead adds (except social posts) is filed in the Library at once and offered to the reader. The reader fills windows of `LOCAL_WINDOW_CHARS = 42,000` characters of passages; a background thread sends each full window to the analysis seat's model and asks for the 6 strongest findings (8 on a deep run), at most three from one source. Each finding appears in the live view, and live themes update. A source longer than one window is left to the Analyst step. When collection ends, the Analyst keeps the findings of sources that stayed and reads only what was not read yet.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `MAX_UPLOAD_BYTES` | 18 MB | `hic.py` | Largest file read into text. |
| `MAX_PACK_SOURCES` | 1,500 | `hic.py` | Sources one pack search may ask. |
| `PACK_BATCH`, `PACK_WORKERS`, `PACK_BATCH_TIMEOUT`, `PACK_SEARCH_BUDGET` | 10, 3, 40 s, 75 s | `hic.py` | Shape of the live pack search. |
| `FEED_CACHE_SECONDS` | 1,800 | `localpacks.py` | How long a local feed is cached. |
| `TIMEOUT`, `WORKERS` | 12 s, 8 | `localpacks.py` | Local source fetch timeout and parallel reads. |
| `GDELT_SPACING`, `GDELT_PAUSE`, `GDELT_MAX_WAIT` | 6 s, 900 s, 20 s | `localpacks.py` | GDELT pacing. |
| `INGEST_HOURS`, `PER_SOURCE`, `INGEST_BUDGET_SECONDS` | 6, 10, 300 | `packindex.py` | Idle ingestion. |
| `FEED_DAYS`, `DIRECT_FEEDS` | 120, 60 | `packindex.py` | Direct feed reads. |
| `REDDIT_FILL_BELOW`, `THIN_PACK`, `REDDIT_FILL_POSTS` | 10, 60, 25 | `packindex.py` | When a thin pack is filled from its subreddits. |
| `ROTATE` | 3 | `packindex.py` | Unused packs read per idle pass. |
| `RETRY_SLOW_DAYS`, `PROBE_TIMEOUT` | 7, 45 s | `packindex.py` | The feed probe. |
| `PER_FEED`, `PER_PAGE` | 10, 5 | `packsources.py` | Items kept per crawled feed or landing page. |
| `PER_REQUEST`, `POSTS_PER_PACK`, `POSTS_PER_PACK_DEEP` | 25, 6, 20 | `packsocial.py` | Reddit search shape. |
| `SEARCH_URL` | `http://ia-next-local-search:8080` | `config.py`, env `IA_NEXT_SEARCH_URL` | SearXNG address. |
| `MAX_RESULTS`, `PER_HOST` | 24, 2 | `localsearch.py` | Web candidates per run and per host. |
| `CACHE_SECONDS`, `EMPTY_CACHE_SECONDS`, `SEARX_GAP` | 1,800, 300, 1.5 s | `websources.py` | Search cache and spacing. |
| `COOLDOWNS` | see table above | `websources.py` | Provider cooldowns. |
| `PROVIDER_GAP` | brave-api 2.0 s, marginalia 0.5 s | `websources.py` | Key-slot pacing. |
| `MAX_ITEMS`, `MAX_STORIES`, `MIN_TODAY`, `LOOKUP_MIN`, `FEED_TIMEOUT`, `PICTURE_SECONDS` | 24, 8, 5, 5, 8 s, 8 s | `webanswer.py` | Web answers. |
| `WEB_ENGAGEMENT`, `READ_WORKERS`, `NOTE_CHARS` | "Web answers", 4, 600 | `webfiling.py` | Filing web answers. |
| `SEARCH_POOL`, `MIN_SECONDS`, `MAX_SECONDS`, `QUICK_WHISPER`, `PROBE_WORKERS`, `PICKS`, `VIDEO_FLOOR` | 24, 60, 7,200, 480, 3, 10, 0.52 | `youtube.py` | Video search and transcripts. |
| `COOL_SECONDS`, `BLOCK_SECONDS` | 600, 3,600 | `youtube.py` | Pauses after YouTube refuses. |
| `DOORWAY_CHARS`, `FOLLOW`, `BUDGET` | 2,500, 3, 5 | `pagetext.py` | Doorway following. |
| `MAX_HTML_BYTES`, `MAX_PDF_BYTES` | 8 MB, 40 MB | `pagetext.py` | Page size limits. |
| `READER_URL` | `http://ia-next-local-reader:9510` | env `IA_NEXT_READER_URL` (compose) | The reader service. |
| `READER_SLOTS` | 4 | `pagetext.py` | Pages rendered at once. |
| `TZ_NAME` | `America/New_York` | `currency.py`, env `IA_NEXT_TZ` | The owner's time zone. |
| `RESEARCH_DAYS`, `RESEARCH_BAR` | 30, 0.8 | `currency.py` | Default period; share that must be inside it. |
| `KEEP`, `DROP`, `JUDGE_FLOOR`, `JUDGE_BATCH`, `OPENING` | see the gate section; 40, 20, 600 | `relevance.py` | The relevance gate. |
| `STRONG_SHARE` | 0.6 | `evidencequality.py` | Rebalance target. |
| `FILL_DAYS` | 90 | `studio.py`, env `IA_NEXT_FILL_DAYS` | How far back a run with no period may fill. |
| `DEEP_WHOLE_PACK`, `DEEP_PACK_SOURCES`, `DEEP_PER_PUBLISHER`, `DEEP_PACK_SECONDS` | on, 60, 4, 240 | `config.py` | Deep whole-pack reading. |
| `EARLY_READER` | on | `studio.py`, env `IA_NEXT_EARLY_READER` | Reading while collecting. |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/api/packs` | The pack list for the picker, the count of general sources and of sources inside packs. `{"available": false, "reason"}` when the registry cannot be read. |
| GET | `/api/packs/index` | What the local pack index holds: total items, and per pack the count and newest date. |
| POST | `/api/packs/index/probe` | Runs the feed probe now (`budget` 30 to 540 seconds). Returns what was cleared and set aside. |
| POST | `/api/packs/index/ingest` | Reads one to four named packs into the index now (`packs`, comma-separated ids). |
| GET | `/api/search-health` | Each search provider's state (answering, cooling down, seconds left, why), the SearXNG engines being asked, and which key slots are on. |
| POST | `/api/plans/{pid}/videos` | Refreshes a plan card's YouTube offer for its current period and pack choice. |
| POST | `/read` (reader container) | Renders one page in Chromium and returns its HTML. |
| GET | `/health` (reader container) | The reader's health check. |

## Known limits and failure handling

- **HiC down or not installed.** Nothing changes: packs, named publications and the pack index are all on this machine. `pack_items` raises `HicUnavailable` only when every live batch failed and the index held nothing; the run then notes "data packs skipped" with the reason and carries on with the web.
- **A selected pack returns nothing.** If every pack the person selected contributed no source although the search ran, the run stops with a message naming the packs and how many sources answered. If only some were empty, the run goes on and names them.
- **Too few current sources.** Fewer than 4 sources inside the period (counting what the engagement already holds) stops the run with advice to choose a longer period. The run never widens a named period on its own.
- **Search engines refuse.** Engines cool down and are not asked; nothing gets around a refusal. If SearXNG is unreachable, `localsearch.search` raises `ProviderError("the local search service is not answering ...; start ia-next-local-search")`; the run fails only when every query failed and no news item came back.
- **Pages that cannot be read.** Bot walls, paywalls and error pages are reported with a reason and filed as a papercut; they are never kept as evidence. The reader does not solve CAPTCHAs.
- **YouTube refuses.** All YouTube requests pause for ten minutes or an hour. A video with no captions that is too long for the run is left out with a reason.
- **Embedding model down.** The relevance gate drops nothing and says so. Video relevance falls back to a word test.
- **Judge does not answer.** The borderline band is kept.
- **Reddit not configured.** `websources.reddit` returns nothing; pack subreddit search fails inside its own guard and the run carries on (event `pack_reddit_skipped`).
- **Feed dates.** `currency.inside` compares a date only against the window's start, so a date up to two days ahead of today (the most `parse_date` allows) counts as inside.
- **Index scope.** `packindex.remember` keeps only `https` addresses; an item on plain `http` is not indexed.
- **Web answers.** A web answer is a bonus path: any failure falls through to the agent's own reply. The web search tool tells the model to say plainly that nothing was found and not to answer from memory.

## Questions this chapter answers

1. **What is a data pack?** A named set of sources for one industry or theme: feeds, APIs, sites, subreddits and YouTube channels. Research searches every source in the packs chosen.
2. **How many data packs are there?** Nineteen: 17 copied from HiC into `pack_registry.json` (`hic.PACKS`) and 2 that were made in IA Next Local, Men's Health and FinTech (`local_packs.json`, 330 sources).
3. **Does IA Next Local need HiC to do research?** No. Since 3 Dec 2026 every pack is read on this machine from the copied registry, and `hic._forward` refuses any route that would have gone to HiC.
4. **Does IA Next Local still hold HiC's proxy token?** No. The token, its runtime-config mount and `IA_NEXT_HIC_URL` were removed on 3 Dec 2026.
5. **What does HicUnavailable mean?** A route could not be answered on this machine: the render container is down or failed, a paid route was refused, or a file had no text. The message says which in plain words.
6. **How are packs chosen when I pick none?** `hic.quick_packs` matches the request's words against each pack's word list with no model call. If that finds nothing, `hic.pick_packs` asks the fast model to pick one to three packs.
7. **Why does the system keep a local pack index?** A live pack search can be slow when one feed hangs. The index holds every pack item ever read and answers by full-text search in SQLite at once.
8. **When is the pack index refreshed?** In the idle pass, at most every 6 hours, when no task is running. It reads the packs in use plus three others in rotation.
9. **What happens to a feed that keeps timing out?** It becomes a suspect, is asked alone in the idle pass, and if it hangs is set aside for 7 days. The index still serves its earlier items.
10. **How does a pack's static web page become articles?** `packsources.crawl_items` reads the landing page, uses its declared RSS feed if it has one, and otherwise takes its newest same-site article links that carry the question's words.
11. **How is Reddit part of a data pack?** Each pack has its own list of subreddits. `packsocial.py` searches them 25 at a time through Reddit's API with the run's keywords and keeps the posts most about the goal, with their top comments.
12. **Which search engine does research use?** A self-hosted SearXNG container. A local model (the search seat, Qwen 27B) writes three to five queries; code fetches and owns the pages.
13. **What happens when the search engines block this machine?** Each engine cools down (45 seconds first, then longer, up to an hour) and is not asked meanwhile. Wiby and, when keys exist, Brave and Marginalia stand in. Nothing evades a block.
14. **How does the system know a message is a web question?** `webanswer.wants` checks that the message asks for no deliverable and carries a web word ("news", "look up") or names a live result with a time word ("score tonight").
15. **Which model words a web answer?** The orchestration model (Qwen 27B), or the small fast model (MiniCPM) when a studio task is running. Code writes every link and date and drops any item number the model invents.
16. **Are web answers saved?** Yes. `webfiling.keep` reads each page in full, files it in the Library, adds it to the engagement's source list, and writes a memory note. With no engagement in focus, a hidden "Web answers" engagement holds them.
17. **How are YouTube videos used?** Each video is read as its transcript: published captions first, otherwise Whisper large-v3 on this machine when the video is short enough or the person ticked it. Passages carry timestamps.
18. **What is the video picker?** The plan card offers up to 10 videos on the subject, inside the period, with run times. Only the ones the person ticks are transcribed.
19. **How does the reader get past a landing page?** `pagetext.read` follows the page's declared PDF, PDF links and "full report" or "read more" links, up to 5 addresses, and keeps the longest text that is about the same thing.
20. **What is the reader service?** A Chromium container for pages that need JavaScript or have a cookie gate. It clicks the gate, returns the rendered page, refuses private addresses and does not solve bot checks.
21. **What period does research use when I name none?** The last 30 days. A run may reach back up to 90 days, newest first, only to meet the evidence floor of its detail level.
22. **How is a page dated?** From its metadata, JSON-LD, a `<time>` element, a date in its address, or a byline in its opening text. A `Last-Modified` header alone does not count.
23. **How does the relevance gate work?** Stage 1 scores each item against the subject by meaning: 0.52 and above is kept, under 0.36 is dropped (for a source). Stage 2 sends the band between to the local judge, which scores 0 to 100 and drops anything under 40.
24. **Is an item from a pack I selected kept even if it is off-topic?** No. A pack item is held to the same relevance test as any other. Only what the person named or ticked is never judged.
25. **What do the source quality labels mean?** Tier 1 is a primary source (government, university, journal), tier 2 a publisher or pack publication, tier 3 another site, tier 4 self-published or a press release. The rebalance keeps tiers 1 and 2 at 60 percent of a collection when it can.
