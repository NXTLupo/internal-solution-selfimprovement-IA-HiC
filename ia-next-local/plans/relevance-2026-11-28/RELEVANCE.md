# Relevance to the request: HiC compared with IA Next Local (28 Nov 2026)

Owner, 28 Nov: a deck "from this engagement" with No data pack offered five pack-channel YouTube videos (a rocket club,
a donor gala) for "trends in incoming student usage of AI"; "even if the industry data pack is selected, the videos need
to be relevant to the prompt request"; "analyze the relevance logic of HiC's research objectives and look at how IA Next
Local weighs the user's prompt request's relevance against deep research pulls and theme extraction".

## What HiC does (objective first, at every stage)
- Rule: "Relevance is the objective, not the source type" (`.claude/skills/hic-unified-vision/SKILL.md`).
- Collection: an LLM judge scores every item 0-100 on title + 600 characters of body (`researchFabricOrchestrator.ts`
  `filterAndScoreItems`); `collectionAdmission.ts` drops anything under 40 and anything unscored, unless the scorer was
  down for most items (fail open, said). Long items are re-scored on full text.
- Retrieval: objective-seeded manifest search, a keyword pre-rank, then an LLM rerank of the top 40.
- Themes: items under `max(0.12, 0.55 x best)` cosine to the goal are dropped before clustering; an LLM domain gate after
  clustering; themes graded against the goal and its sub-questions; 50 is the line for deliverables.
- YouTube: a keyword score on title + description (threshold 3), then the transcript passes the same 40 judge.
- Design worth copying: two stages (a cheap recall gate, then a judge on the survivors), judge on title + body, an
  anchored rubric ("judge the subject and the problem, not a shared buzzword"), fail open honestly.

## What IA Next Local does today (weaker, uneven)
| Path | Relevance test | Gap |
|---|---|---|
| Plan card video offer (before this fix) | none; any one query word in a pack-channel title | fixed 28 Nov, below |
| Data-pack items, standard depth | word overlap for some; the rest of a selected pack admitted on membership | no meaning check until the end |
| Data-pack items, deep | embedding line `min(0.45, 0.62 x best)`, or 0.38 for selected packs | the line drops under the measured off-subject band |
| Web and news (`localsearch.grounded`) | none; period and publisher tier only | relevance does not decide what the cap of 24 cuts |
| YouTube inside research | `max(0.3, 0.8 x best)` on title | relative only |
| Reddit | meaning used to sort, no floor | |
| Final gate (`localrank.on_topic`) | `min(0.45, 0.62 x best)`, at least 6 kept | relative line can admit off-subject sources |
| Themes (`evidencequality.on_subject`, `themes.py`) | floor 0.22-0.40; off-subject themes dropped only while more than 3 remain | |
| Findings and quotes | no check against the subject | |
| Subject string | research uses `router.subject_of`; the card offers used the weaker `plan.subject` | fixed for the card offers |

## Done on 28 Nov (videos)
- One subject for the card's offers: `plan.video_subject` (router.subject_of), so "slide deck" no longer goes to YouTube.
- One test for every offered video, search or pack channel: `youtube.relevant`, title against subject by meaning,
  floor `VIDEO_FLOOR = 0.52` (measured: fitting titles 0.52-0.70, misfits 0.28-0.51, the card's five 0.28-0.36); word
  fallback when the embedder is down. Fewer than ten is normal; no padding.
- The offer follows the card: none while research is off; a new offer for a changed period or Data packs choice
  (`POST /api/plans/{pid}/videos`, kept per choice); "No data pack" searches no pack channel.
- The card's Data packs choice is kept at Start (`apply_options` now gets the request).

## Local models only
HiC runs on paid cloud models. IA Next Local borrows only HiC's METHOD (judge by subject and problem, a 0-100 scale, 40
as the line); it calls neither HiC nor any paid service for relevance. The meaning scores come from qwen3-embedding 0.6B
and the borderline judge is Qwen 3.8 27B, both open-weight models in Ollama on this machine. Verified on the live run
task_d82af7b9d78a: 10 model calls, all qwen3.8:27b-q4_K_M, 0.00 USD; providers refuses every metered model host.

## Built on 28 Nov after the owner's go-ahead ("Build it across research")
`ia_next/relevance.py`: one subject (`relevance.subject_of`: router.subject_of without "Deep research on" or the pack
clause), stage 1 by meaning with absolute floors, stage 2 the resident model judging the band (HiC's rubric, 40 of 100,
batched, cached), fail open with the reason in the report. Floors measured on real runs that day:

| Compared | Keep from | Drop under | Judged between | Measured |
|---|---|---|---|---|
| Source (title + 600 characters) | 0.52 | 0.36 | yes | on the subject 0.42 to 0.79; off it 0.37 to 0.45 in the same runs |
| Video title | 0.52 | 0.40 | offer only | fits 0.52 to 0.70; misfits 0.28 to 0.51 |
| Finding (claim + quote) | 0.45 | 0.30 | yes | on the subject from 0.35 |
| Theme (name + insight) | 0.45 | 0.25 | yes | on the subject from 0.32; off it 0.20 |

Applied in: the final source gate (replaces `localrank.on_topic` and the 0.38 selected-pack rescue), pack items at every
depth before reading (stage 1), web and news before the cap (`localsearch.grounded`, stage 1, then tier and meaning),
YouTube inside research (`youtube.search`, the title floor), the plan card's offer (floor and judge), themes (replaces
the 0.25 line that held only while more than three remained), and findings (after the population check). Picked or named
items are never judged. Each gate writes a `relevance_gate` event shown on the "How this was made" panel.

Before and after on six stored runs (the stored sources are what the old gate kept): hair-loss runs 53 to 40, 53 to 39,
51 to 39, 51 to 39, 13 to 11 (hormone and weight-loss blogs, prostate and pancreatic cancer, BPH, sperm genetics, body
trimmers left out); a student co-op run 27 to 23 (career-centre pages, an institutional AI-infrastructure survey). Judge
time 3 to 24 seconds per run. Known strictness: a case report of oral-minoxidil side effects scored 15 to 35 although the
subject asked about side effects. Findings on two runs: 62 of 62 kept (all on the subject); themes: 21 of 21 kept on an
AI-news page, "Mental health remains top student barrier" dropped from a page on how students use AI.

Not changed: the passage filter before clustering (`evidencequality.on_subject`, relative, the better half kept); the
theme gate catches what it lets through. `hic.pack_items`' loose rest is now cut by the stage-1 gate that follows it.

## The proposal as approved (built above)
One shared "relevant to the request" gate, built on HiC's two-stage design, applied in every path:
1. Subject: `router.subject_of(outputs=True)` everywhere (studio planner keywords, themes, findings scope).
2. Stage 1, cheap: embedding cosine of title + first 600 characters against the subject, with an ABSOLUTE floor (no
   relative line that sinks with a weak best), calibrated per text length on this machine's embedder.
3. Stage 2, borderline band only: the resident local model judges subject and problem with HiC's anchored rubric
   (batched, temperature 0, cached per subject and item). Seen today in the video band 0.46-0.52, which mixes "Should we
   let students use ChatGPT?" (fits) with "101 Ways To Use AI In Your Daily Life" (does not).
4. Apply in: `hic.pack_items` (the membership-only rest), `packsources.channel_items` / `crawl_items` / `site_items`,
   `localsearch.grounded` (before the tier sort and cap), `packsocial.search_names`, `youtube.search`,
   `librarysearch.reuse_pages`, `localrank.on_topic` (absolute floor), `studio.analyst` (findings), `themes.build`.
5. Keep the person's explicit picks (ticked videos, named publications, attached files) protected, and say on the
   "How this was made" panel how many items each gate dropped and why.
