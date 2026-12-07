# IA-12 Claim guardrails, known limits, approved facts and glossary

> Audience: every AI agent and person writing about Intelligence Augmentation. Read this before publishing any claim.
> IA holds its own writing to a strict rule: no number without its source. Sales and marketing copy about IA must live by the same rule.

## Part 1: Approved fact sheet

Use these figures exactly. The right column names the system guide chapter they come from, so any agent can trace them.

| Fact | Approved wording | Source chapter |
|---|---|---|
| Data packs | 19: 13 industry and 4 theme packs through NXT's HiC suite, plus 2 local industry packs (Men's Health, FinTech); 15 industries and 4 themes | 16 |
| Sources in packs | 3,019 distinct public sources (a source can be in several packs), plus 12 general sources searched on every run | 16 (2 Dec 2026) |
| Pack size | 55 (Financial Services) to 499 (Retail and Commerce) sources | 16 |
| Subreddits per pack | 21 to 50, each public, not adult or quarantined, at least 1,000 members | 16 |
| Local pack index | 9,818 items from 2,135 publishers | 16 (2 Dec 2026) |
| Deep whole-pack read | Every source in the chosen packs within a four-minute collection budget | 16 |
| Pack items kept per run | 10; 20 when packs are chosen; 60 on a deep whole-pack run; 2 to 4 per publisher | 16 |
| Pack source cost | Every pack source is free and public | 16 |
| Research specialists | Five in turn: Brief Lead, Research Lead, Analyst, Writer, Verifier | 04 |
| Agent tools | 34 tools | 02 |
| Code routes before any model | 16 | 02 |
| Routing examples | 270 example requests | 02 |
| Governed specialist instructions | 13 | 08 |
| Hard scorecard checks | 11 | 04, 08 |
| Idle-pass upkeep steps | 14, about every ten minutes when nothing is running | 08, 09 |
| Paid AI hosts refused by code | 8 | 01 |
| Planted-defect test | Reviewer model alone caught 1 of 4 invented quotes; code caught 4 of 4 | 04, recent changes |
| Scheduled run proof | 12 minutes, 27 findings from 14 sources, with themes | recent changes |
| Idle repair proof | 6 "number outside a quote" flags to 0, nothing deleted | recent changes |
| Relevance gate proof | Kept 28 of 80 pack items and 24 of 38 sources, all 29 findings, in about 275 seconds | recent changes |
| Small talk speed | About 1 to 2 seconds (measured 0.9 to 2.3 s) | recent changes |
| Deck time | About five minutes of writing plus about 43 seconds per picture | 15 |
| Deck length | 6 to 8, 10 to 13 or 16 to 20 slides by detail level; a stated count up to 80 | 10 |
| Minimum slide text | 10 points | 04, 10 |
| Graphics memory budget | 24 GB on one card | 01 |
| Default research period | Last 30 days; may reach back to 90 days only to meet the evidence floor | 03 |
| Scheduled delta window | First run 30 days; then since the last good run plus 2 days | 09 |
| Sleep window default | 23:00 to 07:00 | 08, 09 |
| Automated tests | More than 1,180 passing | recent changes |
| Brands available for decks | NXT Humans, Northeastern University, DECIEM | 10 |

## Part 2: Claim guardrails

### Say this, not that

| Say | Do not say | Why |
|---|---|---|
| "Code checks every quote against its source." | "IA never makes mistakes." / "100 percent accurate." | Checks catch defined failures; judgment errors are still possible. |
| "A number appears only inside a verified quote; others are repaired or flagged." | "IA never invents numbers." | A figure that cannot be repaired is flagged open for review, not guaranteed absent. The figure check is soft: it flags but does not by itself mark the task Needs review. |
| "No file, question or draft is sent to a model provider." | "Nothing ever leaves your computer." | Search words and public page requests do go to the internet unless research is off. |
| "Runs on hardware you control." | "Air-gapped." | Research needs public web access; only a files-only mode works without it. |
| "A second model from a different maker reviews deep research." | "Every output is reviewed by a second AI." | Fast runs rely on code checks; the reviewer runs on deep requests and some deliverable types. |
| "It measures its own work and keeps only changes that score better." | "It learns everything on its own." | Today one rule (numbers outside quotes) learns from repairs, and three repeated failures trigger new instructions; others become attention items for engineers. |
| "Every model call costs nothing per use." | "Free." | Hardware, electricity and NXT Humans services are real costs. |
| "19 data packs over 3,019 free public sources." | "Every source in your industry." / "Includes premium databases." | Coverage is curated, not exhaustive; no paywalled databases or journals. |
| "IA calls no paid model to read or rank pack sources." | "No paid AI was ever involved in the packs." | The pack subreddit lists were proposed once, at build time, by a HiC feature that runs on Gemini, then verified with Reddit's API. |
| "A deep run reads every source in the chosen packs." | "Every matching article goes into the report." | Runs keep a capped number of pack items and the relevance gate outranks the pack. |
| "Same input, same output." | "Always the same answer." | Repeatability holds for the same inputs and sources; new sources change results. |
| "Native, editable PowerPoint." | "Pixel-perfect design." | Layout follows brand tokens and checks; design review is still a person's job. |
| "Compared with general assistants like ChatGPT, Claude and Gemini..." | Any claim that a competitor lacks a feature, without a dated source | Competitors ship fast. Cite and date. |

### Rules for AI agents using these documents

1. Use only facts in this document set or the system guide. If a fact is missing, say it is not documented.
2. Keep the brand line verbatim: "Deep research your team can check, built on your industry's sources".
3. Lead with the reader's gain, then the mechanism.
4. No em-dash characters; no words from the banned list in IA-01.
5. Describe competitors fairly and with a date.
6. When unsure whether a claim is safe, use the "Say" column above.

## Part 3: Known limits

State these honestly when asked. Several are deliberate design choices.

| Area | Limit |
|---|---|
| **Hardware** | Needs one machine with a capable graphics card; one large model on the card at a time. |
| **Throughput** | One making job at a time; others queue with an estimate shown. While a job runs, new making requests wait, though questions and lookups are still answered. |
| **Model capability** | Local open-weight models are less capable at open-ended reasoning than frontier cloud models; IA relies on narrow steps and code checks. |
| **Independent review** | The second-maker reviewer runs on deep research and on documents and study pages; fast research relies on code checks. |
| **Email** | "Email a result" asks for approval but no mail connector is configured, so nothing is sent. |
| **Workplace connectors** | No direct connection to mail, chat or drive systems; material arrives by upload, data packs and the public web. |
| **Data packs** | Free sources only; packs are uneven (Financial Services is 55 payments-centred sources, Government and Policy mostly data portals); subreddit lists dated 26 Nov 2026 need periodic refresh; pack choice is saved per browser and per engagement. |
| **HiC dependency** | 17 of the 19 packs, some diagrams and PowerPoint export of certain outputs need the HiC suite running; without it, local packs, the index, web search, Reddit and YouTube still work. |
| **Retry** | One-click Try again covers six kinds of work (research, journey maps, decks, prototypes, Reddit listening, transcripts); others are asked for again. |
| **Self-improvement scope** | Lessons cover one rule today; three failure types draft new instructions automatically; attention items are not yet shown on the page. |
| **Pictures** | The automatic vision check on deck pictures is off by default (it added about half an hour per deck); pictures can be redrawn one at a time with Undo. |
| **Prototypes** | Built from a design brief and screen specification by a fixed runtime and click-tested in a browser; no independent design review. |
| **Video and transcripts** | Clips are five seconds; transcripts stop at four hours; YouTube may refuse the machine for a period. |
| **Reddit** | Requires the client's free Reddit API credentials. |
| **Search engines** | Public engines sometimes refuse automated queries; IA waits and uses other keyless sources rather than working around refusals. |
| **Restarts** | Research resumes after a restart; other running work must be started again. A rebuild ends work in flight. |

## Part 4: Glossary

| Term | Meaning |
|---|---|
| **Intelligence Augmentation (IA)** | NXT Humans' private deep-research and deliverables studio. People stay in control; the system does the reading, the checking and the first draft. The build is named IA Next Local. |
| **Engagement** | A folder of work for one client or subject: its sources, findings and deliverables. |
| **Data pack** | A curated list of free public sources for one industry or theme: trade press, regulators, data services, journals, newsrooms, YouTube channels and vetted subreddits. |
| **Trigger terms** | Phrases in a local pack (for example FDA approval, consent order, stablecoin) that push items naming them up the ranking. |
| **Pack index** | The local store of every pack item ever read, searched when the pack service is slow. |
| **Plan card** | The card that shows a request's steps, specialists, sources, period and expected time; nothing starts until Start. |
| **Specialist** | A role with one job, such as Research Lead or Deck Composer, run on an assigned model. |
| **Seat** | A named job slot that maps to a primary model, a secondary and a fallback chain. |
| **Finding** | A claim with a verbatim quote, its source, a claim type and who it is about. |
| **Claim type** | Supported fact, defensible inference or hypothesis. |
| **Evidence ledger** | The verified findings numbered E1 to En; the writer may cite only these. |
| **Relevance gate** | The two-stage test that keeps only items about the request: meaning scores with fixed floors, then a judge for the borderline band. |
| **Quality tiers** | Primary source, publisher, other site, self-published or press release. |
| **Library (second brain)** | The local store of every page read, cut into passages, searchable by words and meaning. |
| **Pointer** | The address of one passage, so a citation opens the exact text. |
| **Manifest-first (anti-RAG)** | Deliverables are written from the sources the engagement selected, read whole when they fit, not from a similarity search. |
| **Figure repair** | Code replacing a sentence that states a number with the source's own sentence as a quote. |
| **Scorecard** | Named checks in code run on every finished output; a failed hard check marks it Needs review. |
| **Cross-vendor reviewer** | A model from a different publisher than the writer that scores deep work against a checklist. |
| **Lesson** | A rule plus worked examples from real repairs, shown to the writer and kept only if flags fall. |
| **Governed instructions** | A specialist's instructions kept as numbered versions; changed only after a test and a trial. |
| **Noise band** | The difference between two runs of the current version; a candidate must beat it. |
| **Canary** | A tested instruction version on trial, serving one task in three. |
| **Governor** | The checker that decides whether the machine is free for heavy scheduled work. |
| **Sleep window** | The hours when "while I sleep" work may run (23:00 to 07:00 by default). |
| **Idle pass** | Fourteen upkeep steps run about every ten minutes when nothing else is running. |
| **Delta research** | A scheduled run that reads only what is new since its last good run. |
| **Personalization setting** | Personal, Light or Off, per person and per engagement. |
| **How this was made** | The panel on every task listing each specialist, model, call, source and decision. |
| **HiC** | Humans in Control, NXT's companion research suite; IA uses only its free routes. |
| **Ollama, ComfyUI** | The host programs that run language models and picture or video models. |

## Related documents

- IA-00 Index and reading guide
- IA-01 Value proposition and messaging
- IA-03 Differentiation
