# Data packs and industry intelligence: what each pack holds, how it is applied, and what it is worth for market research and social listening

## In plain words

A data pack is the reading list an experienced industry analyst would keep, already built and wired in. Each pack names the trade press, regulators, government data services, research databases, company newsrooms, professional bodies, YouTube channels and Reddit communities that matter for one industry or theme. IA Next Local has 19 packs. When a person asks for research and ticks a pack (or lets the system pick one), every source in that pack is searched alongside the open web, each item is dated and checked against the subject, and what survives is numbered, quoted and filed. Reports, decks, infographics, quizzes and audio overviews are then made from that evidence.

For a business, a pack lets a person start a market study or a listening program on day one with the sources a specialist would read, including the ones a web search buries: regulator feeds, public data services, trade newsletters and the communities where customers and practitioners talk. Every source in every pack is free and public, and every model that reads them runs on this computer, so the research costs no subscription and no paid AI service sees the question.

Chapter 03 (Data packs and collection) describes the collection mechanics in code-level detail. Chapter 05 covers Reddit listening and themes, chapter 09 scheduled research. This chapter is the business reference: the catalog of packs, what each one holds, where packs are applied in each workflow, and why they matter.

## Where this lives

| File | What it holds |
|---|---|
| `ia_next/hic.py` | The 17 packs copied from HiC (`hic.PACKS`), the pack search (`pack_items`), automatic pack choice (`quick_packs`, `pick_packs`) and the plan card's pack choice (`packs_for_choice`). |
| `ia_next/local_packs.json` | The two packs that live in IA Next Local itself, Men's Health and FinTech: their sources, subreddits and trigger terms. |
| `ia_next/localpacks.py` | Reads the local packs' feeds, news searches and research APIs on this machine. |
| `ia_next/pack_registry.json` | HiC's source registry (kind, address, site of each source), copied once and IA Next Local's own since 5 Dec 2026. |
| `ia_next/pack_subreddits.json` | The vetted subreddit list for each of HiC's 17 packs, made on 26 Nov 2026. |
| `ia_next/packsources.py` | Reaches the source kinds a feed search cannot read: site searches, landing-page crawls, YouTube channel feeds. |
| `ia_next/packsocial.py` | Searches each pack's subreddits through Reddit's API. |
| `ia_next/packindex.py` | The local pack index: every pack item ever read, kept in SQLite and searched at once, even when a live feed hangs. |
| `ia_next/web/packs.js` | The Data packs picker in the workspace page. |
| `scripts/pack_market_queries.py` | The 30 market-research questions per pack that were used to choose each pack's subreddits. |
| `plans/qa-2026-11-25/PACK-SOURCES.md`, `PACK-SUBREDDITS.md` | The written audit of every pack's sources and the subreddit record. |

## What a data pack is, in business terms

A data pack answers the first question of any market study: where should we look? It is a named, curated set of public sources for one industry (Insurance, Energy, Higher Ed) or one theme that cuts across industries (AI Trends, Creative AI, Social Listening).

A pack mixes source types on purpose, because each type answers a different question:

| Source type in a pack | What it contributes to research | How IA Next Local reaches it |
|---|---|---|
| Trade press and newsletters (RSS) | What happened this week in the industry, as the industry's own reporters saw it. | Feed read on this machine by `localpacks`. |
| Regulators and government agencies | Rules, enforcement actions, approvals, official statistics. The primary record. | Feeds, agency newsrooms crawled for article links, and data APIs. |
| Public data services and research APIs | Records a person can cite as fact: openFDA approvals and adverse events, ClinicalTrials.gov studies, SEC EDGAR filings, the Federal Register, FDIC BankFind, OpenAlex and Crossref papers, BLS and Census series, open data portals. | REST, CKAN and Socrata calls through HiC, or `localpacks._api_items` for local packs. |
| Journals and preprints | Peer-reviewed and early research findings. | Journal tables of contents by RSS, arXiv, bioRxiv, Europe PMC. |
| Company newsrooms and investor pages | Product launches, partnerships, funding, results. Useful for what a company announced; ranked lowest as independent evidence. | Landing page crawled: its feed if it declares one, else its newest article links. |
| Professional bodies, think tanks, consultancies | Surveys, frameworks, benchmark reports. | Landing-page crawl or a `site:` search with IA Next's own search engine. |
| YouTube channels | Practitioners, clinicians, analysts and companies speaking on camera. Read as transcripts. | The channel's public feed; transcripts from captions or local Whisper. |
| Reddit communities | The customer's and the practitioner's own words: complaints, questions, comparisons, workarounds. | Reddit's API, 25 subreddits per request, ranked by meaning against the research objective. |
| Publisher news searches (local packs) | Coverage from a fixed set of named outlets for the question asked. | A Google News RSS search limited to those outlets' sites. |

The open web is searched on every research run as well. A pack adds the sources an analyst trusts and a search engine tends to rank low: feeds, data services, association pages and trade outlets with little search traffic.

## The 19 data packs at a glance

Counts are from the live pack list (`GET /api/packs`) and the local pack index on 2 Dec 2026. "Indexed items" is how many articles, posts and records from that pack the local pack index already holds, ready to search at once.

| Pack | Kind | Sources | Subreddits | Indexed items | What it covers |
|---|---|---|---|---|---|
| Advancement & Fundraising | industry | 211 | 34 | 225 | University advancement, philanthropy, donor and giving technology |
| Agriculture & Agribusiness | industry | 200 | 29 | 718 | Farm and ag trade press, USDA and global regulators, commodity markets, ag-tech |
| Energy & Utilities | industry | 254 | 38 | 340 | Utility and grid press, EIA, FERC, NRC, DOE, IEA, renewables, oil and gas |
| Executive Search & Leadership Advisory | industry | 189 | 31 | 199 | Search-firm press, board and CEO succession research, executive pay, HR tech |
| Financial Services | industry | 55 | 38 | 306 | Payments, checkout, banking press, economic and market data |
| Government & Policy | industry | 73 | 34 | 98 | Open data portals, federal rules and filings, statistical agencies |
| Healthcare & Life Sciences | industry | 200 | 43 | 578 | FDA, CDC, WHO, journals and preprints, pharma, medtech, digital health |
| Higher Ed | industry | 105 | 46 | 233 | Higher-education news, education data, co-op and career services, alumni |
| Insurance | industry | 200 | 37 | 250 | P&C, life and health trade press, NAIC and state regulators, actuarial bodies |
| Retail & Commerce | industry | 499 | 50 | 2,113 | Retail and marketing press, commerce platforms, consumer and retail data |
| Social Clubs & Membership Organizations | industry | 260 | 27 | 266 | Private clubs, service clubs, veterans and civic associations, club trade press |
| Travel, Tourism & Museums | industry | 264 | 44 | 223 | Airlines, hotels, cruise, attractions, museums, tourism statistics |
| Workforce & Careers | industry | 199 | 50 | 92 | Labor-market data, future-of-work research, career advice, HR platforms |
| Men's Health (local) | industry | 150 | 21 | 2,062 | Urology, sexual health, hair loss, testosterone, prostate, men's mental health |
| FinTech (local) | industry | 181 | 32 | 1,096 | Payments, open banking, digital banking, lending, crypto, regtech and policy |
| AI Trends | theme | 109 | 41 | 419 | AI labs, AI research (arXiv), AI policy institutes, AI trade press |
| Academic & Analyst | theme | 56 | 37 | 216 | Scholarly databases, consultancy research, nonprofit sector research |
| Creative AI | theme | 189 | 50 | 190 | Design, generative image and video tools, creative industry press |
| Social Listening | theme | 94 | 50 | 62 | Social and news firehoses, review and app-data publishers, community feeds |

Beyond the packs, 12 registry sources sit in no pack (news wires, GDELT, Hacker News, Bluesky and similar). They are searched on every research run under the name `general`, and the index holds 132 items from them. The live pack list reports 3,019 distinct sources inside packs; a source can belong to more than one pack, so the per-pack counts add up to more. The local pack index held 9,818 items from 2,135 publishers on 2 Dec 2026.

## What each data pack holds, pack by pack

The source names below are real entries in the pack. Each pack's subreddits are listed in `ia_next/pack_subreddits.json` (or `local_packs.json` for the local packs) with the reason each was chosen and its member count.

### Advancement & Fundraising (`fundraising`)

University advancement offices, nonprofit fundraising and giving technology. 211 sources: 106 landing pages crawled for news (The Agitator / DonorVoice, BCG Customer Insight, Beam Impact), 67 feeds (Alliance Magazine, CASE Advancement News, Blackbaud ENGAGE Higher Education, university news offices such as ASU, Brown and Arizona), 23 sites searched by `site:` (Boston College, Carnegie Mellon, The Fund Raising School at Indiana University), the ProPublica Nonprofit Explorer and Every.org nonprofit search, and three charity regulators' open data (Australia's ACNC, Ireland's Charities Regulator, Canada's CRA T3010). The registry copy also attaches 97 university and fundraising-platform YouTube channels (Stanford, ASU Foundation, CASE, Fundraise Up, Virtuous) to this pack and to Higher Ed. Subreddits include r/nonprofit, r/grants, r/grantwriting, r/kickstarter, r/salesforceadmin and r/studentaffairs. Good for: donor behavior, giving-platform adoption, AI in advancement offices, campaign benchmarks.

### Agriculture & Agribusiness (`agriculture`)

200 sources: 128 trade and agency pages (AgWeb, AGDAILY, the Association of Equipment Manufacturers, ABARES in Australia, the Agricultural & Applied Economics Association), 50 feeds (AgFunderNews, Agriculture Dive, AgriBusiness Global, Agriculture & Agri-Food Canada) and 10 data services searched by site (USDA ERS Data API, USDA AMS Market News, FAOSTAT, the US Drought Monitor, CFTC Commitments of Traders, USDA Cropland Data Layer). Subreddits include r/farming, r/Agriculture, r/PrecisionAg, r/Ranching, r/dairyfarming and r/righttorepair. Good for: ag-tech adoption, input and commodity price pressure, equipment and right-to-repair, grower sentiment.

### Energy & Utilities (`energy`)

254 sources, the most regulator-heavy pack: 206 agency, association and trade pages (ACER, the Australian Energy Regulator, AEMO, ACEEE, AFPM, 4C Offshore), 33 feeds (Carbon Brief, CleanTechnica, Charged EVs, Daily Energy Insider, the UK Department for Energy Security and Net Zero) and two data platforms (EIA Open Data, ENTSO-E Transparency Platform). Subreddits include r/energy, r/solar, r/RenewableEnergy, r/nuclear, r/heatpumps, r/electricvehicles, r/Lineman and r/oilandgasworkers. Good for: grid and rate cases, the energy transition, utility customer experience, workforce views from line workers and electricians.

### Executive Search & Leadership Advisory (`executive_search`)

189 sources: 141 pages (the AESC, the 30% Club, 50/50 Women on Boards, ADP Research Institute, retained-search firms' insight pages), 40 feeds (Chief Executive, Chief Learning Officer, Catalyst, Axios Pro Rata, relationship-intelligence blogs) and five data services (BLS JOLTS and CPS series, FRED labor series, SEC EDGAR DEF 14A proxy statements for executive pay, Federal Register and Regulations.gov dockets on AI in hiring). Subreddits include r/recruiting, r/humanresources, r/executivecoaching, r/Leadership and r/recruitinghell. Good for: CEO and board succession, executive compensation, AI recruiting tools and their regulation, candidate experience.

### Financial Services (`financial_services`)

55 sources, a narrow pack centered on payments: feeds from American Banker Payments, Payments Dive, Digital Transactions, Mobile Payments Today and Retail Banker International; newsrooms of Adyen, Affirm, American Express, Checkout.com and The Clearing House; and 20 federal data services (BEA, BLS, Census retail and e-commerce series, api.data.gov) plus the World Bank. Its 38 subreddits are broad: r/personalfinance, r/Banking, r/fintech, r/Scams, r/Compliance, r/FinancialPlanning. Pair it with the FinTech pack for banking, lending, crypto and regulation.

### Government & Policy (`government`)

73 sources, mostly data rather than news: CKAN portals (Data.gov for the US, Australia, Canada and the UK), Socrata portals (California, Chicago, Los Angeles, New York City, San Francisco, Texas), the Federal Register and SEC EDGAR APIs, Congress.gov, BLS and BEA series, EU Open Data and the NIST AI Standards feed. Subreddits include r/fednews, r/PublicAdministration, r/civictech, r/localgovernment and r/law. Good for: public-sector service delivery, rules in progress, public datasets to anchor a claim.

### Healthcare & Life Sciences (`healthcare`)

200 sources with the strongest primary-evidence mix: 103 feeds (Annals of Internal Medicine, AHRQ, the American Hospital Association, Becker's Health IT, arXiv quantitative biology), 11 research APIs (ClinicalTrials.gov, openFDA device clearances, approvals and adverse events, Europe PMC, Crossref, the Federal Register for FDA, CDC and HHS rules), 20 data services by site (CMS data, CDC open data, bioRxiv, ChemRxiv, Eurostat health), and 42 association and analyst pages (AdvaMed, AHIP, the AMA, the ACR Data Science Institute). Its 43 subreddits reach clinicians and patients: r/nursing, r/medicine, r/Residency, r/pharmacy, r/Radiology, r/AskDocs, r/biotech. Good for: clinical AI adoption, device and drug approvals, payer and provider pressures, clinician sentiment.

### Higher Ed (`higher_ed`)

105 sources: feeds from EdSurge, Campus Technology, eCampus News, and the Chronicle of Higher Education and Diverse Issues through Google News; career-center pages (UC Berkeley, Brown CareerLAB, Boston College), CEIA for co-op education; data from College Scorecard, ERIC and the Urban Institute's IPEDS data; alumni magazines searched by site. It shares the 97 university YouTube channels with Advancement. Its 46 subreddits are where students speak: r/college, r/ApplyingToCollege, r/GradSchool, r/cscareerquestions, r/EngineeringStudents, r/resumes, r/careerguidance. Good for: student behavior and expectations, enrollment and retention, career outcomes, campus technology.

### Insurance (`insurance`)

200 sources: 132 pages (the American Academy of Actuaries, ACLI, AHIP, AM Best free items, AgentSync, agent forums), 49 feeds (Claims Journal, BenefitsPRO, Artemis on catastrophe bonds, Becker's Payer Issues, CMS Marketplace news, APRA in Australia) and federal rule and filing searches (Federal Register, Regulations.gov, SEC EDGAR). Subreddits span buyers and the trade: r/Insurance, r/HealthInsurance, r/InsuranceClaims, r/actuary, r/InsuranceAgent, r/adjusters, r/InsurTech. Good for: claims experience, underwriting and pricing with AI, agent distribution, policyholder complaints.

### Retail & Commerce (`retail`)

The largest pack: 499 sources. 180 feeds (Ad Age, Adweek, Adobe Experience Cloud, Ahrefs, American Shipper), 211 pages (Adobe Digital Economy Index, commerce and payment-provider newsrooms), 53 analyst and data sources by site (Bain, BCG and Accenture retail practices, BEA, BLS CPI, Census retail data) and 55 Reddit feeds. Its 50 subreddits cover shoppers and operators: r/Frugal, r/ecommerce, r/shopify, r/smallbusiness, r/SkincareAddiction, r/femalefashionadvice, r/malefashionadvice, r/DigitalMarketing. Its index is the deepest, at 2,113 items. Good for: AI shopping assistants, commerce platform choices, marketing performance, shopper sentiment by category.

### Social Clubs & Membership Organizations (`social_clubs`)

260 sources, almost all landing pages of clubs and associations crawled for their newest articles: private clubs (Annabel's, The Arts Club, the Army and Navy Club), service and civic organizations (Rotary, Altrusa, The American Legion, AMVETS), the American Culinary Federation, and the trade feeds Club + Resort Business, Golfdom and Rotary Voices. Subreddits follow member activities: r/golf, r/tennis, r/Pickleball, r/sailing, r/Rotary, r/Toastmasters, r/CMA. Good for: membership growth and retention, the member experience, club operations.

### Travel, Tourism & Museums (`travel_tourism`)

264 sources: 216 pages (American Alliance of Museums, AAMD, AASLH, ABTA, ACI World, Accor's press room, AeroTime), 17 feeds (Cranky Flier, Blooloop, Cruise Hive, Hyperallergic, Attractions Magazine) and five statistical services (BEA travel accounts, BTS airline data, NPS visitor statistics, UN Tourism eLibrary, Cornell's Center for Hospitality Research). Its 44 subreddits are the traveler's voice: r/travel, r/solotravel, r/TravelHacks, r/aviation, r/digitalnomad, r/AirBnB, airline communities. Good for: AI trip planning, loyalty programs, museum visitor experience, traveler complaints.

### Workforce & Careers (`workforce`)

199 sources: 117 pages (Adecco Group research, ADP Research Institute, the Aspen Institute's Future of Work initiative, career writers), 41 feeds (BLS Employment Situation and JOLTS releases, Brookings, AEI, BambooHR, Built In) and 41 Reddit feeds. Its 50 subreddits include r/jobs, r/careerguidance, r/cscareerquestions, r/FinancialCareers, r/resumes and r/recruitinghell. Good for: hiring and layoffs, AI's effect on roles, job-seeker experience, skills in demand.

### Men's Health (`mens_health`, local)

Built in IA Next Local on 28 Nov 2026. 150 sources: 78 feeds (FDA MedWatch alerts, FDA press announcements, the International Journal of Impotence Research, Nature Reviews Urology, Andrology), 11 research APIs (openFDA drug labels, adverse events, recalls and device clearances, ClinicalTrials.gov), 35 society and agency pages (the American Urological Association, the European Association of Urology and its guidelines, the American Academy of Dermatology, the EMA, MedlinePlus), 18 YouTube channels (Peter Attia MD, Doctor Gary Linkov, Urology Care Foundation, hims), and Google News searches across a fixed set of men's health publishers. Its 21 subreddits include r/tressless, r/Hairloss, r/HairlossResearch, r/alopecia_areata, r/Dermatology, r/erectiledysfunction and r/PelvicFloor. Its 19 trigger terms (FDA approval, 510(k) clearance, Phase 3, topline results, finasteride, minoxidil, JAK inhibitor, deuruxolitinib and others) push an item up the ranking when it names one. Good for: treatment pipelines, direct-to-consumer telehealth brands, patient experience with treatments.

### FinTech (`fintech`, local)

Built in IA Next Local on 28 Nov 2026. 181 sources: 98 feeds (American Banker, ABA Banking Journal, Banking Dive, the Atlanta Fed's Take On Payments, BIS speeches and Financial Stability Institute papers), 50 newsrooms and associations (the American Bankers Association, the American Fintech Council, ASIC, the BIS Innovation Hub, Adyen, American Express), seven APIs (FDIC BankFind, SEC EDGAR full-text search, the Federal Register, arXiv quantitative finance, Crossref, GDELT, Hacker News search), 17 YouTube channels (Stripe, Plaid, CNBC, CoinDesk, Bankless) and Google News searches across named fintech publishers. Its 32 subreddits name the products customers use: r/payments, r/stripe, r/paypal, r/venmo, r/CashApp, r/zelle, r/wise, r/smallbusiness. Its 14 trigger terms (stablecoin, GENIUS Act, open banking, Section 1033, bank charter, enforcement action, consent order, CFPB, funding round, IPO) flag regulatory and deal news. Good for: bank and fintech brand perception, payments adoption, regulation and enforcement, funding activity.

### AI Trends (`ai_trends`, theme)

109 sources: 19 arXiv category feeds (CS.AI, CS.CL, CS.LG, CS.CV, CS.HC, CS.IR, CS.RO), 37 feeds from labs, policy institutes and AI press (Apple ML Research, Amazon Science, the Ada Lovelace Institute, the AI Now Institute, Ars Technica AI) and 53 lab and conference sites searched by site (Anthropic, Allen AI, Adobe Research, AAAI, the ACL Anthology). Subreddits include r/MachineLearning, r/LocalLLaMA, r/artificial, r/ChatGPT, r/cybersecurity and r/sysadmin. Add it to any industry pack when the question is about AI adoption in that industry.

### Academic & Analyst (`academic`, theme)

56 sources: six scholarly databases (OpenAlex, Crossref, Semantic Scholar, DOAJ, Europe PMC, DataCite), consultancy retail research (AlixPartners, Capgemini, Cognizant, the EY Future Consumer Index) and nonprofit-sector research (Candid, Bridgespan, the Council on Foundations, Independent Sector). Subreddits include r/Economics, r/AcademicPsychology, r/Professors and r/librarians. Add it when a study needs peer-reviewed or analyst evidence behind its claims.

### Creative AI (`creative_ai`, theme)

189 sources: 80 feeds (Adobe Blog, Creative Bloq, Abduzeedo, Brand New, arXiv graphics and computer vision, a16z consumer AI) and 109 pages (Adobe Firefly, Adobe creative and stock trend reports, Spline, design-tool newsrooms). Its 50 subreddits are where creative professionals and hobbyists trade work and opinions: r/graphic_design, r/Design, r/photography, r/midjourney, r/StableDiffusion, r/blender, r/gamedev. Good for: creative tool adoption, designers' views on generative AI, brand and design trends.

### Social Listening (`social_listening`, theme)

94 sources built for hearing the public rather than the press: 24 open firehoses and search services (Bluesky's AT Protocol, GDELT Global News, the Guardian Open Platform, the Hacker News API, Common Crawl), 18 review, app and employer-data publishers (Bazaarvoice, Comscore, data.ai and Apptopia retail apps, Glassdoor Economic Research, Indeed Hiring Lab), 24 community feeds (Indie Hackers, subreddit feeds) and 26 Reddit feeds. Two Invidious video connectors in it are dead and never asked. Its 50 subreddits are broad public forums: r/technology, r/ChatGPT, r/Entrepreneur, r/smallbusiness, r/jobs, r/Teachers. Add it to an industry pack for a sentiment or brand-perception study.

## How data packs are chosen for a piece of work

A pack reaches a piece of work in one of five ways. Packs the person ticks always win.

1. **Ticked in the Data packs picker.** The Data packs button in the message box opens the picker, grouped as Industries and Themes, with each pack's live source count. Ticked packs travel with every message. When an engagement is focused, the choice is saved as that engagement's default (`POST /api/engagements/{id}/settings`), so the next session in the same engagement starts with the same packs.
2. **Named by the agent.** The conversation model may pass packs when it starts research, for example when the request says "using the FinTech pack".
3. **Saved on the engagement.** Work started inside an engagement with saved packs uses them when nothing is ticked and the agent named none.
4. **Chosen on the plan card.** Work that rests on evidence shows a Data packs choice on its plan card: Auto, one named pack, or No data pack.
5. **Auto.** With nothing chosen, `hic.quick_packs` matches the request's words against each pack's word list in code, with no model call, and picks at most two packs so the plan card appears in under a second. When a research run still has no pack at that point, `hic.pick_packs` asks the small local model to choose one to three packs from the live list.

A person who knows the industry should tick the packs. Auto is a sensible default for a quick question; it cannot know that a brand study of a bank also needs the Social Listening pack.

## How data packs are applied in each workflow

### Deep research and research reports

A research run is where packs do most of their work. The Research Lead step collects in a fixed order (chapter 03 lists every step): the person's ticked Library pages and named publications first, then the packs, then YouTube, then the packs' subreddits, then the open web.

- **Every source in the pack is read on a deep run.** With packs chosen, `packindex.read_whole` and `packsources.read_other_kinds` read every source of the packs, each by the route that works for its kind, within four minutes (`config.DEEP_PACK_SECONDS = 240`).
- **The best matches are kept.** `hic.pack_items` scores items by how many of the question's distinctive words they carry, then the relevance gate keeps only items about the subject, judged by meaning with a local embedding model and, for borderline items, a local judge.
- **Packs bring their own YouTube and Reddit.** YouTube is searched once in each chosen pack's industry (2 videos per pack, 4 on a deep run), and each pack's subreddits are searched through Reddit's API (6 posts per pack, 20 on a deep run), ranked by meaning against the research objective.
- **Caps keep one pack or publisher from crowding the rest.** A run keeps up to 10 pack items, 20 when the person chose the packs, and 60 on a deep whole-pack run, with at most 2 to 4 items from any one publisher.
- **Strong sources are favored.** Pack items count as publisher sources (tier 2), regulators and journals as primary sources (tier 1). The rebalance removes the weakest open-web pages until tiers 1 and 2 make up at least 60 percent of the collection.

The task card shows each pack's contribution live, and the summary line reads like "9 kept from data packs (Higher Ed 6, Workforce 3)". The "How this was made" panel names the packs, who chose them, how each source kind was reached and how many items each pack kept.

### Social listening

Packs feed listening in two ways.

- **Inside every research run with packs**, each pack's vetted subreddits are searched and the posts join the evidence as kind `social`, with their top comments, date, score and pictures. A study of a market therefore hears its customers without a separate request.
- **A Reddit listening task** (the Social Analyst, chapter 05) reads up to 50 posts with their top comments from the subreddits the person names, finds 4 to 8 themes carried by verbatim quotes that code checks against each post, and labels every post's sentiment. A pack's subreddit list is a vetted place to start: each entry records why it was chosen and its member count, so a person who does not know which communities to name can take three to ten from the pack.

The Social Listening theme pack adds the public beyond Reddit: Bluesky, GDELT's global news stream, Hacker News, the Guardian, and review and app-data publishers.

### Web questions in chat

A quick question such as "what is the news on stablecoins today" is answered in chat from news feeds and web search in seconds. When a pack is ticked, the answer still shows first, and then IA Next Local offers "Deep research with <pack names>". When the message asks for research, studies, evidence or trials, the research plan with those packs starts on a card straight away, and the pages behind the web answer are filed into the engagement.

### Scheduled research and topic watches

A schedule such as "every Monday at 2 AM, research what is new on open banking rules" keeps the packs that were ticked when it was made, or uses the engagement's saved packs. Each scheduled run looks only at what is new since the last good run (the first run looks back 30 days), runs while the person sleeps by default, and leaves a notice. Because the same packs are read each time, one week's findings can be compared with the next. Chapter 09 covers the schedule mechanics.

### Keeping packs warm while the computer is idle

The idle pass refreshes the local pack index at most every six hours: the packs in recent use, each engagement's default packs, and three other packs in rotation so every pack's index fills over time. A feed that hangs is asked again on its own; if it hangs again it is set aside for a week, so one broken feed does not slow every run. The index is why research still finds pack items when a live feed is slow or down.

### The Library and the second brain

Every pack source a run keeps is filed in the Library on this machine with its publisher, date and pack. The Library's Data pack filter shows everything collected from one pack across all engagements. A later run reuses a Library page only when the person ticks it on the plan card, so old pack items never slip into new work unasked.

### Deliverables made from pack evidence

Every output (report, slide deck, infographic, journey map, data table, quiz, flash cards, study page, audio overview) loads its material from the engagement's sources, which include the pack items research kept. Each quote is checked in code against its source and carries its publisher's name. The Files tab shows each source's origin as "Data pack", and a person can switch any source off before making an output.

## What data packs are worth for deep industry market research

**A specialist's reading list on day one.** A new market study usually spends its first days working out which trade outlets, regulators and data services to read. A pack holds that list already, for 15 industries and 4 cross-industry themes, and a run reads every source in it in minutes.

**Sources a web search misses.** Search engines favor pages with traffic. A pack reaches regulator feeds, public data APIs, open data portals, association newsrooms and small trade newsletters directly, and reads landing pages for their newest articles. The 12 general sources (news wires, GDELT, Hacker News, Bluesky) add breaking coverage to every run.

**Evidence a partner can cite.** Packs are weighted toward primary records: openFDA approvals and adverse events, ClinicalTrials.gov studies, SEC filings, Federal Register rules, FDIC data, BLS and Census series, peer-reviewed journals. Code ranks those sources first and pushes self-published pages and press releases to the bottom. A report built on a pack cites regulators, data agencies and trade reporters ahead of marketing blogs.

**Current by construction.** Every item is dated as it is read, and anything outside the requested period is left out. The local packs' trigger terms move regulatory and deal news (an FDA approval, a consent order, a funding round) to the top of the ranking.

**Repeatable and comparable.** The same pack reads the same sources every time, so a quarterly study or a weekly scheduled watch compares like with like, and "what is new since last time" has a precise answer.

**Knowledge that accumulates.** The local pack index (9,818 items from 2,135 publishers on 2 Dec 2026) and the Library grow with every run and every idle pass. Research keeps working from the index when a feed is unavailable.

**No subscription, no paid model, no data leaving for an AI vendor.** Every pack source is free and public, and every model that plans, reads, ranks and writes runs on this computer. The only traffic out is the searches themselves, sent to public feeds, Reddit's API, news search and the search engines behind IA Next Local's own search service.

**Every source shown.** Each kept item has a number, a publisher, a date and a pack, and the "How this was made" panel shows which packs were read and what each contributed. A reader can open any quote's original.

## What data packs are worth for social listening

**Vetted communities for each industry.** Each pack carries 21 to 50 subreddits chosen for the questions a market researcher would ask about that industry. Each name was checked with Reddit's own API: public, not marked adult or quarantined, at least 1,000 members. The record keeps why each community was chosen.

**The customer next to the authority.** In one evidence set, a Federal Register rule on payments sits beside small-business owners on r/smallbusiness describing what the change does to them, and an FDA approval sits beside patients on r/tressless describing their results. Decks and reports can set what the industry announces against what its customers and staff say.

**Quotes that are real.** Every quote in a theme or a finding is matched in code against the post it came from, so a listening result never puts words in a customer's mouth. Sentiment is counted per post, and themes appear on the task card while the run is still collecting.

**Voices on video.** Pack YouTube channels (clinicians, analysts, company channels) and the per-pack video search are read as transcripts and quoted like any other source.

**Media kept for the deliverable.** Reddit posts keep their pictures and video frames, so a deck about customer sentiment can show what customers posted.

## Worked examples of data packs in use

These show which sources each run asks. What is kept depends on what those sources published in the period and on the relevance check.

**Brand sentiment for a national retail bank.** Tick Financial Services, FinTech and Social Listening, and ask for deep research on how customers talk about the bank over the last quarter. The run reads American Banker, Banking Dive and Payments Dive, FDIC BankFind and SEC EDGAR full-text search, CFPB and enforcement items flagged by FinTech's trigger terms, Bluesky and GDELT through Social Listening, and posts from r/personalfinance, r/Banking and r/fintech. For a focused listening read, follow with a Reddit listening task on the communities that carried the most discussion. A deck on the result then pairs regulatory and press coverage with customers' own words.

**Hair-loss treatment market.** Tick Men's Health and ask for deep research on new hair-loss treatments since the summer. The run reaches openFDA labels and adverse events, ClinicalTrials.gov studies, FDA announcements, dermatology societies, the trigger terms for JAK inhibitors, finasteride and minoxidil, Doctor Gary Linkov's channel as transcripts, and patients on r/tressless, r/Hairloss and r/HairlossResearch.

**Student AI behavior for a university.** Tick Higher Ed, Workforce and AI Trends. The run reads EdSurge, Campus Technology and the Chronicle through Google News, College Scorecard, ERIC and IPEDS data, BLS JOLTS releases, arXiv human-computer interaction papers, and students on r/college, r/GradSchool, r/cscareerquestions and r/ApplyingToCollege.

**A standing watch.** With FinTech ticked, type "every Monday at 2 AM, research what is new on stablecoin regulation". Each Monday's run reads only what appeared since the last good run and leaves a notice when it finds something new.

## Limits of the data packs, stated plainly

- **HiC's packs are a copy.** Since 3 Dec 2026 all 19 packs are read on this machine, and HiC need not be running. Since 5 Dec 2026 the registry is IA Next Local's own: a change made to a pack inside HiC does not reach it.
- **Free sources only.** No pack reaches paid research databases or paywalled journals. A paywalled article contributes what its free page shows.
- **Packs are uneven.** Financial Services holds 55 sources centered on payments; pair it with FinTech. Government & Policy is mostly data portals and agencies with little news. Social Clubs is mostly club and association pages crawled for their newest articles.
- **Some connectors fail.** The two Invidious video connectors are dead and never asked. When YouTube refuses this machine, channel feeds and video search are skipped until it allows requests again. Feeds that hang are set aside for a week.
- **Reddit needs credentials.** Pack subreddits and listening need `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` in the workbench `.env`. Reddit's rate limit can delay a run.
- **A run keeps a capped number of pack items** (10, 20 when packs are chosen, 60 on a deep whole-pack run). A pack informs the run; it does not dump every matching article into the report.
- **The relevance gate outranks the pack.** An item from a chosen pack is dropped when it is not about the subject.
- **Company newsrooms are announcements, not proof.** Press releases are ranked lowest and join only when strong sources are scarce.
- **The subreddit lists are dated.** They were made on 26 Nov 2026 from 30 market-research questions per pack (`scripts/pack_market_queries.py`). HiC's "Suggest from goal" proposed the names; that feature runs on Gemini inside HiC and was run once, at build time. IA Next Local only reads the saved list and calls no model for it. Communities change, so refresh the lists from time to time.
- **Pack choice is saved per browser and per engagement.** Another browser starts from the engagement's saved packs, or Auto.

## How to add or change a data pack

- **A local pack** (like Men's Health or FinTech): add it to `ia_next/local_packs.json`, with a `packs` entry (name, description, industries, subreddits, trigger terms) and its sources under `sources` (name, kind, address, site, packs, section). The file is baked into the image, so rebuild IA Next Local when no task is running.
- **A pack that began in HiC**: change it in `ia_next/pack_registry.json`, IA Next Local's own copy.
- **A pack's subreddits**: `scripts/suggest_pack_subreddits.py` proposes names from the pack's market questions, `scripts/verify_pack_subreddits.py` checks each with Reddit's API inside the container (no model, no cost), and `scripts/build_pack_subreddits.py` writes `ia_next/pack_subreddits.json` and the record in `plans/qa-2026-11-25/PACK-SUBREDDITS.md`.
- **Check the change** by asking a research question with the pack ticked and opening "How this was made": it lists how many sources of each kind were reached and how many items the pack kept.

## Questions this chapter answers

**What is a data pack?** A curated list of public sources for one industry or theme: trade press, regulators, data services, journals, company newsrooms, YouTube channels and Reddit communities. Research searches every source in the chosen packs beside the open web.

**How many data packs are there?** Nineteen: 13 HiC industry packs, 4 HiC theme packs (AI Trends, Academic & Analyst, Creative AI, Social Listening) and 2 local packs (Men's Health, FinTech).

**Which pack has the most sources?** Retail & Commerce, with 499. Its local index is also the deepest, at 2,113 items.

**Which pack should I use for a bank or a fintech company?** FinTech and Financial Services together, plus Social Listening for brand sentiment.

**Which pack should I use for healthcare questions?** Healthcare & Life Sciences for the industry at large; Men's Health for urology, sexual health, hair loss, hormones and prostate health.

**Do data packs cost anything?** No. Every source is free and public, and every model that reads them runs on this computer.

**What does a data pack add over a web search?** Regulator feeds, public data APIs, open data portals, trade newsletters and association pages that search engines rank low, plus each industry's vetted subreddits and YouTube channels, all dated and checked against the subject.

**How do data packs help social listening?** Each pack carries 21 to 50 vetted subreddits that every research run with that pack searches, and the Social Listening pack adds Bluesky, GDELT, Hacker News and review and app-data sources. Quotes are checked word for word against their posts.

**What happens when I pick no pack?** Auto: code picks up to two packs from the words of the request, and the plan card lets the person change the choice or choose No data pack.

**What happens to data packs when HiC is not running?** Nothing: every pack is read on this machine from the copied registry (`ia_next/pack_registry.json`), and IA Next Local never calls HiC.

**Can a scheduled research watch use data packs?** Yes. The packs ticked when the schedule is made, or the engagement's saved packs, are read on every run, and each run looks only at what is new.

**How do I see which packs a report used?** Open "How this was made" on the task card: it lists the packs, who chose them, how each was reached and how many items each kept. The Files tab marks each pack source as "Data pack".

**How were the pack subreddits chosen?** From 30 market-research questions per pack, through HiC's "Suggest from goal" (Gemini, inside HiC, run once on 26 Nov 2026), then checked one by one with Reddit's API. IA Next Local reads the saved list and calls no model for it.

**How do I add a new pack?** Add it to `ia_next/local_packs.json` and restart the app (or rebuild, the Docker way).
