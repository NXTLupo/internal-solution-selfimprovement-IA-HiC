# Data pack audit: HiC against IA Next Local (28 Nov 2026)

The owner's ask: "Audit and implement any remaining data packs from HiC that haven't been implemented into IA Next
Local. I see there are many that haven't been yet, like Agriculture, for instance, and FinTech!!"

## Method

1. HiC's packs: `SOURCE_PACKS` in `humans-in-control-research/proxy/app.py` (line 9812) is the only definition; HiC's
   own selector (`components/SourcePackSelector.tsx`) loads `/api/source-packs`, so the proxy table is the whole set.
2. Live comparison, run inside the ia-next-local container (`scratchpad/pack_audit.py`): HiC's `/api/source-packs`
   and each pack's `/api/source-packs/<id>` (asked of HiC directly) against what IA Next Local's HiC layer answers, its
   source registry (`packsources.registry`), `hic.PACKS`, the pack words, the subreddit lists, the routing rules and
   the research tool's description.
3. The surfaces a person sees: the composer's pack picker (opened in the running page) and the local pack index
   (`/api/packs/index`), which holds what has actually been collected on this machine.

## What the registry comparison found

HiC has 17 packs. Every one is in IA Next Local with the same source ids (none missing), in the registry, `hic.PACKS`,
the routing rules and the research tool, with its own subreddits. FinTech is not a HiC pack (HiC folds payments into
Financial Services, 55 sources), so it was added here, with Men's Health.

| Pack | Id | HiC sources | IA Next Local sources | Missing | Subreddits |
|---|---|---|---|---|---|
| Academic & Analyst | academic | 56 | 56 | 0 | 37 |
| Agriculture & Agribusiness | agriculture | 200 | 200 | 0 | 29 |
| AI Trends | ai_trends | 109 | 109 | 0 | 41 |
| Creative AI | creative_ai | 189 | 189 | 0 | 50 |
| Energy & Utilities | energy | 254 | 254 | 0 | 38 |
| Executive Search & Leadership Advisory | executive_search | 189 | 189 | 0 | 31 |
| Financial Services | financial_services | 55 | 55 | 0 | 38 |
| FinTech | fintech | not a HiC pack | 156 | 0 | 7 |
| Advancement & Fundraising | fundraising | 211 | 211 | 0 | 34 |
| Government & Policy | government | 73 | 73 | 0 | 34 |
| Healthcare & Life Sciences | healthcare | 200 | 200 | 0 | 43 |
| Higher Ed | higher_ed | 105 | 105 | 0 | 46 |
| Insurance | insurance | 200 | 200 | 0 | 37 |
| Men's Health | mens_health | not a HiC pack | 125 | 0 | 14 |
| Retail & Commerce | retail | 499 | 499 | 0 | 50 |
| Social Clubs & Membership Organizations | social_clubs | 260 | 260 | 0 | 27 |
| Social Listening | social_listening | 94 | 94 | 0 | 50 |
| Travel, Tourism & Museums | travel_tourism | 264 | 264 | 0 | 44 |
| Workforce & Careers | workforce | 199 | 199 | 0 | 50 |

The composer's picker, opened in the running page, lists all 19: 15 industries and 4 themes.

## What was really missing: the packs' collected data

The local pack index (what a research run searches first, on this machine, instantly) held items for only four
packs: Retail 2,086, Healthcare 548, AI Trends 342, Higher Ed 172 (and 106 general). Agriculture and the twelve other
HiC packs, and the two local packs, held nothing. The cause was a design choice in `packindex.maybe_ingest`: the idle
pass read only the packs someone's work had already used, so a pack nobody had researched never filled. Those packs
existed in name; a run on one of them waited on live feed calls and found only each feed's latest items.

Fixed:
- The idle pass now also rotates through every pack, never-read first, three per pass beside the used ones
  (`packindex.rotation`), with a per-pack timestamp; test `test_the_idle_pass_also_rotates_through_packs_nobody_has_used`.
- The fifteen empty packs were read into the index now, one at a time (results below).
- Academic and Social Listening had no words, so a plan card never picked them from a request; each now has narrow
  words that name the theme ("peer-reviewed", "journals", "social media", "sentiment"), never words most requests use
  as a source ("research", "youtube"). Men's Health and FinTech joined the YouTube query table.

## The index after the fill

Each empty pack was read once through `POST /api/packs/index/ingest` (five minutes at most per pack, one HiC request
at a time, skipped if the person's work was running). The thin ones were read again after the fill learned to ask a
silent source a second time with the pack's own topic words (`packindex.topic_queries`; the Academic pack's sources
answered nothing to "Academic Analyst" but answer a real subject).

| Pack | Items before | Items after | Newest item |
|---|---|---|---|
| Retail & Commerce | 2,086 | 2,083 | 2026-11-28 |
| FinTech | 0 | 967 | 2026-11-28 |
| Men's Health | 0 | 747 | 2026-11-28 |
| Healthcare & Life Sciences | 548 | 548 | 2026-11-28 |
| AI Trends | 342 | 342 | 2026-11-24 |
| Energy & Utilities | 0 | 308 | 2026-11-28 |
| Social Clubs | 0 | 235 | 2026-11-27 |
| Insurance | 0 | 222 | 2026-11-28 |
| Advancement & Fundraising | 0 | 197 | 2026-11-25 |
| Travel, Tourism & Museums | 0 | 194 | 2026-11-28 |
| Executive Search | 0 | 170 | 2026-11-27 |
| Higher Ed | 172 | 169 | 2026-11-25 |
| Creative AI | 0 | 162 | 2026-11-28 |
| Agriculture & Agribusiness | 0 | 102 | 2026-11-28 |
| Government & Policy | 0 | 68 | 2026-11-27 |
| Workforce & Careers | 0 | 78 (with Reddit) | 2026-11-28 |
| Academic & Analyst | 0 | 62 (with Reddit) | 2026-11-28 |
| Financial Services | 0 | 48 (with Reddit) | 2026-11-28 |
| Social Listening | 0 | 25 (Reddit, see below) | 2026-11-17 |

(Retail and Higher Ed lost a few items to de-duplication by address.) A search of the Agriculture index for "drought
crop prices farmers" now returns AgriBusiness Global, Farm Progress and CropLife items from this month.

Still thin, and why:
- **Social Listening (25, all from Reddit).** Of its 94 HiC sources, the 26 Reddit feeds time out because reddit.com
  refuses plain fetches from this machine (HiC sees the same; so did the source-check agent), the 24 "web_search"
  sources are YouTube channel names that HiC's search returns nothing for, and its 24 RSS feeds answer but held nothing
  on the questions tried. The fill now reads a pack's own subreddits through IA Next's Reddit app access when its
  sources give fewer than ten items (`packindex.reddit_fill`), which is how research runs read Reddit anyway; that
  gave Social Listening its 25 items.
- **Academic, Financial Services, Workforce (32, 18 and 49 after the first fill).** Their sources are mostly research
  and data APIs that answer a specific question, and some Workforce feeds have not published since September. A pack
  that holds fewer than 60 items now also reads its own subreddits on each fill (`packindex.THIN_PACK`); that took them
  to 62, 48 and 78. A research run also asks their sources live with its own question and keeps what they return.

## Re-run against HiC's live catalogue (28 Nov 2026, night)

Each pack in HiC's catalogue (`/api/source-packs`, 19 with IA Next Local's two) against IA Next Local: sources HiC lists,
sources present in IA Next's registry, items in the local pack index and the newest item.

| Pack | HiC lists | In IA Next | Indexed items | Newest | Note |
|---|---|---|---|---|---|
| academic | 56 | 56 | 199 | 2026-11-27 | |
| agriculture | 200 | 200 | 632 | 2026-11-28 | live collection: 64 of 127 crawled sites (259 items), 7 of 10 site searches (50) |
| ai_trends | 109 | 109 | 367 | 2026-11-24 | |
| creative_ai | 189 | 189 | 162 | 2026-11-28 | |
| energy | 254 | 254 | 333 | 2026-11-28 | |
| executive_search | 189 | 189 | 195 | 2026-11-27 | |
| financial_services | 55 | 55 | 48 | 2026-11-23 | |
| fintech (IA Next Local) | 181 | 181 | 1,093 | 2026-11-28 | GDELT shared with Men's Health; 69 refusing publishers read through Google News site searches |
| fundraising | 211 | 211 | 197 | 2026-11-25 | |
| government | 73 | 73 | 68 | 2026-11-27 | |
| healthcare | 200 | 200 | 573 | 2026-11-28 | |
| higher_ed | 105 | 105 | 193 | 2026-11-25 | |
| insurance | 200 | 200 | 222 | 2026-11-28 | |
| mens_health (IA Next Local) | 150 | 150 | 2,002 | 2026-11-28 | |
| retail | 499 | 499 | 2,108 | 2026-11-28 | 49 sources shared with financial_services |
| social_clubs | 260 | 260 | 235 | 2026-11-27 | |
| social_listening | 94 | 94 | 52 | 2026-11-27 | 22 shared with creative_ai; 2 dead Invidious connectors skipped by design |
| travel_tourism | 264 | 264 | 194 | 2026-11-28 | |
| workforce | 199 | 199 | 78 | 2026-11-19 | 67 shared with higher_ed |

Every source HiC lists is in IA Next Local; no pack is missing. A source in two packs is read for both (the pack's own
source list comes from HiC at run time); an earlier count by single owner made three packs look short.
