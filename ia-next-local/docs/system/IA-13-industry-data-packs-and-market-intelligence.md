# IA-13 Industry data packs: the intelligence advantage for market research and social listening

> Audience: business developers, insights and strategy buyers, and AI agents explaining why IA's research is more targeted than a web search or a general AI assistant.
> Source of truth: system guide chapter 16 (Data packs and industry intelligence) and chapter 03 (collection mechanics). Counts are from the live pack list and local index on 2 December 2026; refresh them before quoting in a proposal dated later.

## The promise

**A specialist's reading list on day one.**

Every market study starts with the same question: where should we look? A senior analyst answers it from years in the industry: which trade reporters break news first, which regulator feeds carry the enforcement actions, which public data services anchor a claim, and which online communities say what customers really think. IA ships that knowledge already built and wired in, for 15 industries and 4 cross-industry themes. Tick a pack, ask a question, and every source on that list is searched beside the open web, dated, checked against your subject, quoted word for word and filed.

## Why this matters to a business

| The usual problem | What a data pack changes |
|---|---|
| The first days of a market study go to working out which outlets, regulators and data services to read. | The list exists before the question is asked. A deep run reads every source in the chosen packs within a four-minute collection budget. |
| Search engines rank pages by traffic. Regulator feeds, data APIs, association newsrooms and small trade newsletters sit low or never appear. | Packs reach those sources directly, by the route that works for each: feed, API, site search, landing-page crawl, channel feed, subreddit search. |
| General AI assistants decide for themselves which pages to read. | The firm decides which body of sources a study rests on, and can show a client exactly what it was. |
| Press coverage and customer sentiment are researched separately, often by different teams. | Each pack carries its industry's vetted Reddit communities and YouTube channels, so the authority and the customer arrive in one evidence set. |
| A quarterly study reads different sources each time, so changes cannot be compared. | The same pack reads the same sources every run. "What is new since last time" has a precise answer. |
| Research databases and AI services add subscription and usage costs. | Every pack source is free and public, and every model that reads them runs on the firm's own computer. |

## By the numbers (2 December 2026)

| Measure | Figure |
|---|---|
| Data packs | 19: 13 industry packs and 4 theme packs served through NXT's HiC suite, plus 2 local industry packs (Men's Health, FinTech) |
| Coverage | 15 industries and 4 cross-industry themes |
| Distinct sources inside packs | 3,019 (a source can sit in more than one pack, so per-pack counts add up to more) |
| General sources searched on every run | 12 (news wires, GDELT, Hacker News, Bluesky and similar) |
| Sources per pack | From 55 (Financial Services, centred on payments) to 499 (Retail and Commerce) |
| Vetted subreddits per pack | 21 to 50, each public, not adult or quarantined, with at least 1,000 members, and recorded with the reason it was chosen |
| Items already in the local pack index | 9,818 articles, posts and records from 2,135 publishers |
| Largest pack index | Retail and Commerce, 2,113 items; Men's Health, 2,062 |
| Cost per source | None: every pack source is free and public |

## What a pack is made of, and what each part answers

A pack mixes source types on purpose, because each answers a different business question.

| Source type | The question it answers | Examples from the packs |
|---|---|---|
| **Trade press and newsletters** | What happened this week, as the industry's own reporters saw it? | Claims Journal, BenefitsPRO, American Banker, Payments Dive, AgWeb, EdSurge, Ad Age, Carbon Brief |
| **Regulators and government agencies** | What are the rules, approvals and enforcement actions? The primary record. | FDA, CDC, NAIC and state insurance regulators, FERC, NRC, EIA, USDA, APRA, ASIC, the EMA |
| **Public data services and research APIs** | What can we cite as fact? | openFDA approvals and adverse events, ClinicalTrials.gov, SEC EDGAR filings, the Federal Register, FDIC BankFind, BLS and Census series, College Scorecard, IPEDS, OpenAlex, Crossref, open data portals |
| **Journals and preprints** | What does peer-reviewed and early research find? | Annals of Internal Medicine, Nature Reviews Urology, arXiv, bioRxiv, Europe PMC |
| **Professional bodies, think tanks, consultancies** | What do surveys, frameworks and benchmarks say? | American Academy of Actuaries, AESC, Aspen Institute, Brookings, Bain, BCG and Accenture retail practices, Candid, Bridgespan |
| **Company newsrooms and investor pages** | What did companies announce? (Ranked lowest as independent evidence.) | Adyen, Affirm, American Express, Accor, commerce-platform newsrooms |
| **YouTube channels** | What are practitioners, clinicians and analysts saying on camera? Read as transcripts. | University channels, Peter Attia MD, Urology Care Foundation, Stripe, Plaid, CNBC, CoinDesk |
| **Reddit communities** | What do customers, patients, students and practitioners say in their own words? | r/HealthInsurance, r/nursing, r/college, r/smallbusiness, r/farming, r/Lineman, r/tressless, r/personalfinance |
| **Publisher news searches** (local packs) | What did a fixed set of named outlets publish on this question? | News searches limited to named men's health and fintech publishers |

## Diagram 1: how a pack feeds a piece of work

```mermaid
flowchart TD
    CH{"Which packs?"} --> T1["Ticked by the person (always wins)"]
    CH --> T2["Named in the request, e.g. using the FinTech pack"]
    CH --> T3["Saved on the engagement"]
    CH --> T4["Chosen on the plan card: Auto, one pack, or none"]
    CH --> T5["Auto: code matches the request's words, up to 2 packs"]
    T1 --> READ
    T2 --> READ
    T3 --> READ
    T4 --> READ
    T5 --> READ
    READ["Read every source in the packs, by the route that fits each kind:<br/>feeds, research APIs, site searches, landing-page crawls, YouTube channels, subreddits"]
    IDX[("Local pack index<br/>9,818 items, refreshed while idle")] --> READ
    READ --> SCORE["Score by the question's distinctive words"]
    SCORE --> GATE["Relevance gate by meaning; local judge for borderline items"]
    GATE --> CAP["Caps: 10 pack items, 20 when packs were chosen, 60 on a deep whole-pack run;<br/>2 to 4 per publisher"]
    CAP --> TIER["Quality tiers: regulators and journals first, press releases last"]
    TIER --> EV[("Engagement evidence, each item numbered, dated, quoted and labelled with its pack")]
    EV --> OUT["Report, deck, journey map, data table, themes, quiz, audio"]
    EV --> LIB[("Library: filterable by data pack across all engagements")]
```

## How packs work in every workflow

| Workflow | What the pack contributes |
|---|---|
| **Deep research** | Every source in the chosen packs is read within a four-minute budget; each pack's YouTube channels (2 videos per pack, 4 on a deep run) and subreddits (6 posts per pack, 20 on a deep run) join automatically. The task card shows each pack's contribution live ("9 kept from data packs: Higher Ed 6, Workforce 3"). |
| **Social listening** | Every research run with packs hears that industry's customers through its vetted subreddits. A dedicated Reddit listening task reads up to 50 posts with top comments, finds 4 to 8 themes carried by code-verified quotes, and labels every post's sentiment. The Social Listening theme pack adds Bluesky, GDELT's global news stream, Hacker News, the Guardian, and review and app-data publishers. |
| **Quick questions in chat** | The web answer arrives in seconds; with a pack ticked, IA offers "Deep research with <pack>" or starts it straight away when the question asks for research, studies, evidence or trials. |
| **Scheduled watches** | A watch keeps its packs, reads only what is new since the last good run, and runs overnight. Because the same sources are read each time, week-over-week change is real change. |
| **Idle upkeep** | The pack index is refreshed at most every six hours (packs in use, engagement defaults and three others in rotation). A feed that hangs is set aside for a week so one broken feed never slows a run. |
| **The Library** | Every kept pack source is filed with its publisher, date and pack; the Library's Data pack filter shows everything collected from one pack across all engagements. |
| **Deliverables** | Every output loads the engagement's sources, including pack items; each quote is checked in code and carries its publisher's name. The Files tab marks each source's origin as "Data pack" and any source can be switched off. |

## The pack catalogue

Each profile gives the buyer it serves, what it reads, whose voices it carries, the questions it answers best, and what to pair it with.

### Industry packs

**Advancement and Fundraising** (211 sources, 34 subreddits, 225 indexed)
- **For:** university advancement offices, nonprofit development teams, fundraising-technology vendors.
- **Reads:** CASE Advancement News, Alliance Magazine, Blackbaud ENGAGE Higher Education, The Agitator, university news offices, the Fund Raising School at Indiana University, ProPublica Nonprofit Explorer, charity regulators' open data in Australia, Ireland and Canada; 97 university and fundraising-platform YouTube channels shared with Higher Ed.
- **Voices:** r/nonprofit, r/grants, r/grantwriting, r/studentaffairs.
- **Best for:** donor behaviour, giving-platform adoption, AI in advancement offices, campaign benchmarks.
- **Pair with:** Higher Ed; Academic and Analyst for sector research.

**Agriculture and Agribusiness** (200 sources, 29 subreddits, 718 indexed)
- **For:** ag-input and equipment companies, agri-lenders, ag-tech firms.
- **Reads:** AgWeb, AGDAILY, AgFunderNews, Agriculture Dive, the Association of Equipment Manufacturers, ABARES; USDA ERS and AMS Market News, FAOSTAT, the US Drought Monitor, CFTC Commitments of Traders, the USDA Cropland Data Layer.
- **Voices:** r/farming, r/Agriculture, r/PrecisionAg, r/Ranching, r/dairyfarming, r/righttorepair.
- **Best for:** ag-tech adoption, input and commodity price pressure, equipment and right-to-repair, grower sentiment.

**Energy and Utilities** (254 sources, 38 subreddits, 340 indexed): the most regulator-heavy pack
- **For:** utilities, energy developers, grid-technology and EV companies, energy consultancies.
- **Reads:** ACER, the Australian Energy Regulator, AEMO, ACEEE, Carbon Brief, CleanTechnica, Daily Energy Insider, the UK energy department; EIA Open Data and the ENTSO-E Transparency Platform.
- **Voices:** r/energy, r/solar, r/RenewableEnergy, r/nuclear, r/heatpumps, r/electricvehicles, r/Lineman, r/oilandgasworkers.
- **Best for:** grid and rate cases, the energy transition, utility customer experience, the workforce's own view.
- **Pair with:** Government and Policy for rules in progress.

**Executive Search and Leadership Advisory** (189 sources, 31 subreddits, 199 indexed)
- **For:** search firms, board advisors, HR and compensation consultants.
- **Reads:** the AESC, the 30% Club, 50/50 Women on Boards, ADP Research Institute, Chief Executive, Catalyst, Axios Pro Rata; BLS JOLTS and CPS, FRED labour series, SEC proxy statements for executive pay, federal dockets on AI in hiring.
- **Voices:** r/recruiting, r/humanresources, r/executivecoaching, r/Leadership, r/recruitinghell.
- **Best for:** CEO and board succession, executive compensation, AI recruiting tools and their regulation, candidate experience.

**Financial Services** (55 sources, 38 subreddits, 306 indexed): a narrow pack centred on payments
- **For:** banks, payment providers, card and checkout companies.
- **Reads:** American Banker Payments, Payments Dive, Digital Transactions, Retail Banker International; newsrooms of Adyen, Affirm, American Express, Checkout.com and The Clearing House; BEA, BLS and Census retail and e-commerce series, the World Bank.
- **Voices:** r/personalfinance, r/Banking, r/fintech, r/Scams, r/Compliance, r/FinancialPlanning.
- **Pair with:** FinTech for banking, lending, crypto and regulation; Social Listening for brand perception.

**FinTech** (181 sources, 32 subreddits, 1,096 indexed; local pack)
- **For:** banks, fintechs, payment and lending companies, compliance teams, investors.
- **Reads:** American Banker, ABA Banking Journal, Banking Dive, the Atlanta Fed's Take On Payments, BIS speeches and Financial Stability Institute papers, ASIC, the American Fintech Council; FDIC BankFind, SEC EDGAR full-text search, the Federal Register, arXiv quantitative finance, GDELT; YouTube from Stripe, Plaid, CNBC, CoinDesk, Bankless.
- **Voices:** r/payments, r/stripe, r/paypal, r/venmo, r/CashApp, r/zelle, r/wise, r/smallbusiness.
- **Signals:** 14 trigger terms push regulatory and deal news up the ranking: stablecoin, GENIUS Act, open banking, Section 1033, bank charter, enforcement action, consent order, CFPB, funding round, IPO and others.
- **Best for:** bank and fintech brand perception, payments adoption, regulation and enforcement, funding activity.

**Government and Policy** (73 sources, 34 subreddits, 98 indexed): mostly data, little news
- **For:** public-sector consultancies, civic-tech firms, policy teams.
- **Reads:** Data.gov portals for the US, Australia, Canada and the UK; open data portals for California, Chicago, Los Angeles, New York City, San Francisco and Texas; the Federal Register, SEC EDGAR, Congress.gov, BLS and BEA, EU Open Data, the NIST AI Standards feed.
- **Voices:** r/fednews, r/PublicAdministration, r/civictech, r/localgovernment, r/law.
- **Best for:** public-service delivery, rules in progress, public datasets that anchor a claim.

**Healthcare and Life Sciences** (200 sources, 43 subreddits, 578 indexed): the strongest primary-evidence mix
- **For:** health systems, payers, pharma, medtech, digital-health companies.
- **Reads:** Annals of Internal Medicine, AHRQ, the American Hospital Association, Becker's Health IT; ClinicalTrials.gov, openFDA device clearances, approvals and adverse events, Europe PMC, Crossref, Federal Register rules from FDA, CDC and HHS; CMS and CDC open data, bioRxiv; AdvaMed, AHIP, the AMA.
- **Voices:** r/nursing, r/medicine, r/Residency, r/pharmacy, r/Radiology, r/AskDocs, r/biotech.
- **Best for:** clinical AI adoption, device and drug approvals, payer and provider pressures, clinician sentiment.

**Higher Ed** (105 sources, 46 subreddits, 233 indexed)
- **For:** universities (enrolment, student success, co-op and career services, alumni relations), edtech companies.
- **Reads:** EdSurge, Campus Technology, eCampus News, the Chronicle of Higher Education and Diverse Issues; career centres at UC Berkeley, Brown and Boston College; CEIA for co-op education; College Scorecard, ERIC, the Urban Institute's IPEDS data; alumni magazines.
- **Voices:** r/college, r/ApplyingToCollege, r/GradSchool, r/cscareerquestions, r/EngineeringStudents, r/resumes, r/careerguidance.
- **Best for:** student behaviour and expectations, enrolment and retention, career outcomes, campus technology.
- **Pair with:** Workforce and Careers; Advancement and Fundraising; AI Trends.

**Insurance** (200 sources, 37 subreddits, 250 indexed)
- **For:** carriers, brokers and benefits consultants, insurtechs.
- **Reads:** the American Academy of Actuaries, ACLI, AHIP, AM Best free items, AgentSync; Claims Journal, BenefitsPRO, Artemis on catastrophe bonds, Becker's Payer Issues, CMS Marketplace news, APRA; Federal Register, Regulations.gov and SEC EDGAR searches.
- **Voices:** r/Insurance, r/HealthInsurance, r/InsuranceClaims, r/actuary, r/InsuranceAgent, r/adjusters, r/InsurTech.
- **Best for:** claims experience, underwriting and pricing with AI, agent distribution, policyholder complaints.

**Men's Health** (150 sources, 21 subreddits, 2,062 indexed; local pack)
- **For:** telehealth brands, pharma and dermatology companies, men's health clinics.
- **Reads:** FDA MedWatch alerts and announcements, the International Journal of Impotence Research, Nature Reviews Urology, Andrology; openFDA labels, adverse events, recalls and device clearances, ClinicalTrials.gov; the American Urological Association, the European Association of Urology, the American Academy of Dermatology, the EMA, MedlinePlus; YouTube from Peter Attia MD, Doctor Gary Linkov, Urology Care Foundation, hims.
- **Voices:** r/tressless, r/Hairloss, r/HairlossResearch, r/alopecia_areata, r/Dermatology, r/erectiledysfunction, r/PelvicFloor.
- **Signals:** 19 trigger terms such as FDA approval, 510(k) clearance, Phase 3, topline results, finasteride, minoxidil, JAK inhibitor.
- **Best for:** treatment pipelines, direct-to-consumer telehealth brands, patients' experience with treatments.

**Retail and Commerce** (499 sources, 50 subreddits, 2,113 indexed): the largest pack
- **For:** retailers, brands, commerce platforms, marketing agencies.
- **Reads:** Ad Age, Adweek, the Adobe Digital Economy Index, commerce and payment-provider newsrooms; Bain, BCG and Accenture retail practices; BEA, BLS CPI and Census retail data.
- **Voices:** r/Frugal, r/ecommerce, r/shopify, r/smallbusiness, r/SkincareAddiction, r/femalefashionadvice, r/malefashionadvice, r/DigitalMarketing.
- **Best for:** AI shopping assistants, commerce platform choices, marketing performance, shopper sentiment by category.

**Social Clubs and Membership Organizations** (260 sources, 27 subreddits, 266 indexed)
- **For:** private clubs, service and civic associations, club management firms.
- **Reads:** club and association pages crawled for their newest articles (private clubs, Rotary, Altrusa, The American Legion, AMVETS, the American Culinary Federation); Club + Resort Business, Golfdom, Rotary Voices.
- **Voices:** r/golf, r/tennis, r/Pickleball, r/sailing, r/Rotary, r/Toastmasters.
- **Best for:** membership growth and retention, the member experience, club operations.

**Travel, Tourism and Museums** (264 sources, 44 subreddits, 223 indexed)
- **For:** airlines, hotels, cruise lines, attractions, museums, destination marketers.
- **Reads:** the American Alliance of Museums, AAMD, AASLH, ABTA, ACI World, Accor's press room; Cranky Flier, Blooloop, Cruise Hive, Hyperallergic; BEA travel accounts, BTS airline data, NPS visitor statistics, UN Tourism, Cornell's Center for Hospitality Research.
- **Voices:** r/travel, r/solotravel, r/TravelHacks, r/aviation, r/digitalnomad, r/AirBnB.
- **Best for:** AI trip planning, loyalty programmes, museum visitor experience, traveller complaints.

**Workforce and Careers** (199 sources, 50 subreddits, 92 indexed)
- **For:** HR leaders, staffing firms, workforce boards, university career services.
- **Reads:** Adecco Group research, ADP Research Institute, the Aspen Institute's Future of Work initiative, Brookings, AEI, BLS Employment Situation and JOLTS releases.
- **Voices:** r/jobs, r/careerguidance, r/cscareerquestions, r/FinancialCareers, r/resumes, r/recruitinghell.
- **Best for:** hiring and layoffs, AI's effect on roles, the job-seeker experience, skills in demand.

### Theme packs: add to any industry pack

**AI Trends** (109 sources, 41 subreddits, 419 indexed): 19 arXiv category feeds, AI labs' research blogs, policy institutes (Ada Lovelace Institute, AI Now Institute), AI press, and 53 lab and conference sites. Voices: r/MachineLearning, r/LocalLLaMA, r/artificial, r/ChatGPT, r/cybersecurity, r/sysadmin. **Add it** whenever the question is about AI adoption in an industry.

**Academic and Analyst** (56 sources, 37 subreddits, 216 indexed): OpenAlex, Crossref, Semantic Scholar, DOAJ, Europe PMC, DataCite; consultancy research (AlixPartners, Capgemini, Cognizant, the EY Future Consumer Index); nonprofit-sector research (Candid, Bridgespan, Council on Foundations, Independent Sector). **Add it** when a study needs peer-reviewed or analyst evidence behind its claims.

**Creative AI** (189 sources, 50 subreddits, 190 indexed): Adobe, Creative Bloq, Abduzeedo, Brand New, arXiv graphics and vision, a16z consumer AI, design-tool newsrooms. Voices: r/graphic_design, r/Design, r/photography, r/midjourney, r/StableDiffusion, r/blender, r/gamedev. **Best for** creative-tool adoption, designers' views on generative AI, brand and design trends.

**Social Listening** (94 sources, 50 subreddits, 62 indexed): built to hear the public rather than the press: Bluesky, GDELT Global News, the Guardian Open Platform, the Hacker News API, Common Crawl; review, app and employer-data publishers (Bazaarvoice, Comscore, data.ai, Apptopia, Glassdoor Economic Research, Indeed Hiring Lab); community feeds. **Add it** to any industry pack for a sentiment or brand-perception study.

## Pack recipes: proven combinations

| Study | Tick | Why |
|---|---|---|
| Brand sentiment for a bank | Financial Services + FinTech + Social Listening | Trade press and payments data, regulation and enforcement signals, and the public's voice |
| AI adoption in an industry | That industry's pack + AI Trends | Industry reporting beside AI research and policy |
| Evidence-heavy white paper | Industry pack + Academic and Analyst | Peer-reviewed and analyst support behind each claim |
| Student and graduate outcomes | Higher Ed + Workforce and Careers + AI Trends | Campus news and data, labour-market series, students' own words |
| Donor and alumni strategy | Advancement and Fundraising + Higher Ed | Shared university channels, giving platforms, advancement press |
| Patient experience with a treatment | Healthcare and Life Sciences or Men's Health | Approvals and trials beside patient communities |
| Energy policy impact | Energy and Utilities + Government and Policy | Regulators and dockets beside grid and customer reporting |
| Benefits market scan | Insurance + Workforce and Careers | Payer and benefits press beside employer and employee perspectives |

Guidance: a person who knows the industry should tick the packs. Auto is a sensible default for a quick question; it cannot know that a bank's brand study also needs Social Listening.

## What packs are worth for market research

1. **A specialist's reading list on day one.** No ramp-up spent finding sources.
2. **Sources a web search misses.** Regulator feeds, public data APIs, open data portals, association newsrooms and small trade newsletters, reached directly.
3. **Evidence a partner can cite.** Packs are weighted toward primary records, and code ranks regulators and journals first and press releases last.
4. **Current by construction.** Every item is dated as it is read; anything outside the period is left out. Trigger terms lift approvals, consent orders and funding rounds to the top.
5. **Repeatable and comparable.** The same sources every run, so quarterly studies and weekly watches compare like with like.
6. **Knowledge that accumulates.** The pack index and the Library grow with every run and every idle pass, and research keeps working from the index when the pack service is slow.
7. **No subscription, no paid model.** Every source is free and public; every model runs locally. Only search requests leave the machine.
8. **Every source shown.** Each kept item has a number, a publisher, a date and a pack; "How this was made" shows what each pack contributed.

## What packs are worth for social listening

1. **Vetted communities for each industry.** 21 to 50 subreddits per pack, chosen from 30 market-research questions per pack and checked one by one with Reddit's own API.
2. **The customer next to the authority.** A Federal Register payments rule sits beside small-business owners on r/smallbusiness describing what it does to them; an FDA approval sits beside patients on r/tressless describing their results. Decks can set what an industry announces against what its customers and staff say.
3. **Quotes that are real.** Every quote in a theme or finding is matched in code against the post it came from. A listening result never puts words in a customer's mouth.
4. **Voices on video.** Pack YouTube channels are read as transcripts and quoted like any other source.
5. **Media kept for the deliverable.** Reddit posts keep their pictures and video frames, so a sentiment deck can show what customers posted.

## Packs compared with the alternatives

| | Open web search | General AI assistant deep research | IA data packs |
|---|---|---|---|
| Who decides what is read | The search engine's ranking | The assistant | The firm, through a curated, inspectable list |
| Regulator feeds, data APIs, open data portals | Rarely surfaced | Sometimes, if they rank | Read directly by the right route |
| Customer communities | Separate effort | Sometimes | Built in: vetted subreddits per industry |
| Dating and period control | Manual | Varies | Every item dated; out-of-period items left out |
| Repeatability across runs | Low | Low | Same sources every run |
| Evidence trail | Links | Citations | Numbered, dated, pack-labelled sources with verified quotes |
| Cost | Analyst time | Seats and usage | Free public sources, local models |

## Worked examples

**Brand sentiment for a national retail bank.** Tick Financial Services, FinTech and Social Listening; ask for deep research on how customers talk about the bank over the last quarter. The run reads American Banker, Banking Dive and Payments Dive, FDIC BankFind and SEC EDGAR full-text search, enforcement items flagged by FinTech's trigger terms, Bluesky and GDELT, and posts from r/personalfinance, r/Banking and r/fintech. Follow with a Reddit listening task on the communities that carried most discussion, then a deck pairing regulatory and press coverage with customers' own words.

**Hair-loss treatment market.** Tick Men's Health; ask for deep research on new treatments since the summer. The run reaches openFDA labels and adverse events, ClinicalTrials.gov, FDA announcements, dermatology societies, trigger terms for JAK inhibitors, finasteride and minoxidil, Doctor Gary Linkov's YouTube channel as transcripts, and patients on r/tressless, r/Hairloss and r/HairlossResearch.

**Student AI behaviour for a university.** Tick Higher Ed, Workforce and Careers, and AI Trends. The run reads EdSurge, Campus Technology and the Chronicle, College Scorecard, ERIC and IPEDS data, BLS JOLTS releases, arXiv human-computer interaction papers, and students on r/college, r/GradSchool, r/cscareerquestions and r/ApplyingToCollege.

**A standing watch.** With FinTech ticked, type "every Monday at 2 AM, research what is new on stablecoin regulation". Each Monday's run reads only what appeared since the last good run and leaves a notice when it finds something new.

These show which sources a run asks. What is kept depends on what those sources published in the period and on the relevance check.

## Selling with packs

**Lead the demo with the prospect's pack.** Open the Data packs picker, show the live source count for their industry, tick it, and ask a question they care about. Then open "How this was made" to show how many items each pack contributed.

**Pack-led discovery questions:**
1. Which five publications, regulators or data services would your best analyst read first on this topic?
2. Where do your customers or members talk among themselves online?
3. Which regulatory signals (approvals, enforcement, rules) would change your client's plans if you missed them?
4. Which topics do you research every quarter, and would you compare the results across quarters?

**Custom packs as a service.** When a client's industry or niche is not covered, NXT Humans builds a pack: a curated source registry (NXT's registries run 200 to 250 sources per domain), vetted subreddits chosen from the client's market questions and checked against Reddit's API, trigger terms for the signals that matter, and YouTube channels. A local pack is added to the build and works without the HiC suite.

## Limits, stated plainly

- **Seventeen packs need the HiC suite for a live search.** Without it, research still searches those packs' items in the local index, plus the web and Reddit; Men's Health and FinTech always work.
- **Free sources only.** No pack reaches paid research databases or paywalled journals; a paywalled article contributes what its free page shows.
- **Packs are uneven.** Financial Services is 55 payments-centred sources (pair it with FinTech); Government and Policy is mostly data portals; Social Clubs is mostly club and association pages.
- **Some connectors fail.** Two dead video connectors are never asked; YouTube can refuse the machine for a period; hanging feeds are set aside for a week.
- **Reddit needs the client's free API credentials,** and Reddit's rate limit can delay a run.
- **A run keeps a capped number of pack items** (10, 20 when packs are chosen, 60 on a deep whole-pack run). A pack informs the research; it does not dump every matching article into the report.
- **Relevance outranks the pack.** An item from a chosen pack is dropped when it is not about the subject.
- **Company newsrooms are announcements, not proof.** Press releases rank lowest and join only when strong sources are scarce.
- **Subreddit lists are dated** (26 November 2026) and should be refreshed from time to time. They were proposed once, at build time, by a feature of the HiC suite that runs on Gemini, then checked one by one with Reddit's API. IA itself reads the saved list and calls no model for it.

## Questions buyers ask

**What is a data pack?** A curated list of public sources for one industry or theme: trade press, regulators, data services, journals, company newsrooms, YouTube channels and Reddit communities. Research searches every source in the chosen packs beside the open web.

**Do packs cost anything?** No. Every source is free and public, and every model that reads them runs on the firm's computer.

**What does a pack add over a web search?** The sources a search engine ranks low (regulator feeds, data APIs, open data portals, trade newsletters, association pages), plus vetted communities and channels, all dated and checked against the subject.

**Can we see what a pack contributed?** Yes. "How this was made" lists the packs, who chose them, how each source kind was reached and how many items each kept. The Files tab marks each pack source.

**Can a pack be built for our niche?** Yes, as an NXT Humans service. A local pack runs on the client's machine without the HiC suite.

## Related documents

- IA-01 Value proposition (reason 2)
- IA-04 Capability catalog (section 2)
- IA-10 Automation
- IA-12 Approved facts
