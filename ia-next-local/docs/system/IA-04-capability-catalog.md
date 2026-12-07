# IA-04 Capability catalog: every capability, why it matters, and how it works

> Audience: business developers preparing demos and proposals, and AI agents answering "can IA do X?".
> Each entry gives the business headline, why it matters, the You / IA pairing, how it works in brief, and its limits. Technical detail is in IA-05 to IA-10.

## The specialist team at a glance

IA works like a small research consultancy in which every role is a specialist with one job. Each specialist runs on an assigned local model and passes structured, checked output to the next.

| Team | Specialists | What they produce |
|---|---|---|
| **Research** | Brief Lead, Research Lead, Analyst, Writer, Verifier | Cited research reports and the findings every other output uses |
| **Analysis** | Theme Namer, Social Analyst, Transcript Analyst, Table Analyst, relevance judge | Themes, Reddit sentiment, interview findings, data tables |
| **Design and story** | Deck Composer, Journey Cartographer, Information Designer, Creative Director, Prototyper | Decks, journey maps, diagrams and infographics, clickable prototypes |
| **Media** | Audio Producer, picture, video and speech engines | Two-voice audio briefings, video overviews, illustrations, clips, transcripts |
| **Career** | Career Parser, Job Analyst, Career Writer, Recruiter Reviewer, Auditor, Renderer, Job Finder, Fit Scorer | Resumes, cover letters, portfolios, job matches |
| **Quality** | Code checks, scorecard, cross-vendor reviewer, figure repair, lessons | Verification, repair and measured improvement |

---

## 1. Ask in plain words, approve a plan

**Headline:** Nothing starts until you approve the plan.

**Why it matters.** AI that starts work on a misunderstanding wastes time and erodes trust. A visible plan turns the request into an agreement.

| You | IA |
|---|---|
| Ask in plain words, pick a tile, or use a hashtag such as `#deck` or `#journey`. | Reads the request in code first, shows a plan card with steps, specialists, sources, period and expected time, and starts when you press Start. |

**How it works.** Code tries 16 routes before any model is asked: status questions, memory requests, schedules, small talk, web lookups, questions about held material, and requests that name an output. Only what code cannot place goes to the model, which chooses from a fixed list of 34 tools. A request naming several outputs ("a report, a deck and a journey map") gets one plan card each, sharing one research run. Time estimates come from the median of the last three real runs of each step on that machine.

**Limits.** While a long job runs, new making requests wait for the studio; questions and lookups are still answered.

---

## 2. Industry data packs

**Headline:** A specialist's reading list on day one.

**Why it matters.** Every market study starts with "where should we look?". Search engines rank by traffic, so regulator feeds, public data APIs and small trade newsletters stay buried, and customer voices are researched separately if at all. A pack holds the reading list an experienced industry analyst would keep, already wired in.

| You | IA |
|---|---|
| Tick the packs (or let IA pick), set the period. | Reads every source in the packs by the route that fits each kind, dates every item, keeps what is on your subject, ranks regulators and journals first, and labels each kept item with its pack. |

**What is in the packs.** 19 packs over 3,019 free public sources: 15 industries (Advancement and Fundraising, Agriculture, Energy and Utilities, Executive Search, Financial Services, FinTech, Government and Policy, Healthcare and Life Sciences, Higher Ed, Insurance, Men's Health, Retail and Commerce, Social Clubs, Travel Tourism and Museums, Workforce and Careers) and 4 themes to add to any of them (AI Trends, Academic and Analyst, Creative AI, Social Listening). Each mixes trade press, regulators, research APIs (openFDA, ClinicalTrials.gov, SEC EDGAR, the Federal Register, FDIC BankFind, BLS and Census), journals, professional bodies, company newsrooms, YouTube channels and 21 to 50 vetted subreddits.

**How it works.** Pack choice: ticked, named in the request, saved on the engagement, chosen on the plan card, or Auto (code matches the request's words). A deep run reads every source in the chosen packs within a four-minute budget, plus each pack's YouTube channels and subreddits. A local index of 9,818 items from 2,135 publishers answers even when the pack service is slow, and is refreshed while the machine is idle. Local packs carry trigger terms (FDA approval, consent order, stablecoin) that push regulatory and deal news up. Stories carried by two publishers are flagged as corroborated.

**Where packs show up.** Deep research, Reddit listening, quick questions ("Deep research with <pack>"), scheduled watches (same sources every run), the Library (filter by pack), and every deliverable (sources marked "Data pack").

**Limits.** Free sources only; 17 packs are served through NXT's HiC suite (the index, the web, Reddit and the two local packs still work without it); runs keep a capped number of pack items and relevance outranks the pack. Full catalogue, recipes and examples: **IA-13**.

---

## 3. Deep research reports

**Headline:** Every finding comes with the quote behind it.

**Why it matters.** A report is only as good as its weakest citation. IA makes the evidence trail the backbone of the report, not an appendix.

| You | IA |
|---|---|
| Set the question and open any finding to check it. | Five specialists collect, extract, write and verify; code inserts and checks every quote. |

**How it works.** Brief Lead checks the brief has audience, goal, scope, structure and constraints. Research Lead plans searches and collects from packs, named publications, YouTube, Reddit and the web, reading whole pages and following links to the full PDF. Analyst pulls findings, each with a verbatim quote, a source and a claim type (supported fact, defensible inference, hypothesis), and checks who each finding is about. Writer writes from a numbered evidence ledger and may only cite entries that exist. Verifier runs code checks, repairs figures, and on deep runs a model from a different maker reviews. Deep runs also search again for criteria no finding covers. Findings appear on the task card while the run is still going.

**Limits.** Fast depth relies on code checks alone; the independent reviewer runs on deep requests.

---

## 4. Quick answers and today's news

**Headline:** Lookups in seconds, with every link and date written by code.

| You | IA |
|---|---|
| Ask a quick question or "what's the news on X today?". | Gathers from news feeds and web sources in parallel, groups stories carried by several outlets, and writes visual story cards with pictures. |

**How it works.** A web question is recognized in code and answered without a plan card. The model picks and words the stories; code writes every link and date and drops any item the model invents. Pages behind the answer are filed in the Library. With a data pack selected and a research question, the web answer shows first and deep research with that pack begins on a plan card.

---

## 5. Themes, social listening, transcripts and video

**Headline:** It names the themes that several sources share.

**Why it matters.** Patterns across many voices are where insight lives. IA finds them at scale and shows the evidence for each.

| You | IA |
|---|---|
| Decide which themes matter for the client. | Groups hundreds of passages by meaning, names each theme, and attaches a verified quote and its sources. |

**How it works.** Themes: passages are grouped by meaning with a local embedding model; a theme needs several passages; each named theme carries a quote code has found in its passage; themes about another population are removed. Reddit listening: posts and top comments from chosen subreddits, four to eight themes with verified quotes, a sentiment label on every post, and a CSV download. Transcripts: uploaded interviews become numbered sources and quoted findings. Video: a YouTube link or recording is transcribed on the same machine with Whisper large-v3, with timestamps that open the video at the cited moment.

**Limits.** Reddit needs the firm's free Reddit API credentials. Transcripts stop at four hours per recording.

---

## 6. The Library: the firm's second brain

**Headline:** Your firm keeps every page it has read.

**Why it matters.** Research is usually rebuilt from zero for each engagement. A Library turns every engagement's reading into a lasting asset.

| You | IA |
|---|---|
| Search, pick sources, add them to an engagement, download them. | Files each page by passage, finds it again by words and meaning, and points every citation to its exact passage. |

**How it works.** Each source is cut into passages of about 1,400 characters at paragraph and sentence ends and embedded locally. Search fuses word matches and meaning matches. Deliverables are written from the sources the engagement selected, read whole when they fit, never from whatever a similarity search happens to return. Library pages join a new research run only when a person ticks them on the plan card. Pages a run rejected are removed again. Any source downloads as text, Markdown, Word or PDF, or many as a zip with a sources list.

---

## 7. Answers from your material

**Headline:** Ask your engagement anything, and see the sentence behind each point.

| You | IA |
|---|---|
| Ask a question about an engagement's files and findings. | Answers in one call, keeping only points whose quoted sentence is found in the named source. |

**How it works.** Points that fail the check are dropped; figures stay inside the quote. Questions can be asked even while a research run is still working.

---

## 8. Memory and personalization

**Headline:** You decide what it remembers about you.

| You | IA |
|---|---|
| Say "remember that...", answer five profile questions, or set the level per client. | Applies your notes where they fit and asks before keeping anything it noticed. |

**How it works.** Each remembered item is a belief with a scope: everything, one client, one engagement, or one kind of work. Only the person's own words become lasting notes; anything noticed waits for a Keep. Personalization is Personal, Light or Off, per person and per engagement. Kept plan-card choices preset future cards. A writing voice per audience is measured from passages the person wrote, turned into style rules, and used only after approval. "What do you remember about me?" shows the full ledger; every item can be edited, rescoped or forgotten, and memory can be exported and imported.

---

## 9. Consulting deliverables, part A: decks, documents, maps and tables

**Headline:** One set of findings feeds every client deliverable.

| You | IA |
|---|---|
| Pick the output, the brand and the audience. | Writes from the checked findings, then code draws the page and the PowerPoint from checked data in the brand's colors and fonts. |

**Slide decks.** Native, editable PowerPoint with real text boxes, shapes and tables, plus an HTML preview, PDF and slide images. A story plan sets every slide's layout and purpose before any slide is written. Quotes are checked; slide text carries no figure outside a quote; text is never set below 10 points. Length follows the detail level (6 to 8, 10 to 13, or 16 to 20 slides) or a stated count up to 80. Revise one slide, rebrand the whole deck with no rewriting (NXT Humans, Northeastern University and DECIEM brands exist), or redraw one picture. Styles: Classic or Abstract (editorial illustrations).

**Documents.** PRD, roadmap, recommendations, strategy, executive brief, service blueprint, personas, competitive analysis, competitive gap analysis, architecture map, org chart, technology audit, written mind map, case study, report, white paper, explainer, heuristic UX review and research plan. Each is planned first, then written section by section from only the sources its plan line named, then reviewed by a model from a different maker.

**Journey maps.** Persona and phases, one call per phase, then the synthesis; pain points carry verified quotes.

**Personas.** Behavioural dimensions first, then one call per persona, with an illustration each.

**Data tables.** Rows of named things with attributes, a Sources column, and a CSV download; each cell's quote is checked against its passage.

**Career documents.** Resumes, cover letters and portfolios: improve, tailor to a posting, review; a truth check keeps every figure, name and keyword in the person's own material; Word, PDF, Markdown, JSON Resume and more. A job finder reads open postings and scores fit from 1 to 5.

---

## 10. Consulting deliverables, part B: learning, visuals, prototypes and media

**Headline:** The same findings reach each audience in its own format.

| You | IA |
|---|---|
| Ask for the format in plain words. | Builds it on the same machine and checks it before you see it. |

- **Study aids:** study guide, FAQ, chronology, flashcards and quiz. Every item carries a source; quiz questions never ask the reader to recall a number.
- **Mind maps and infographics:** drawn by a native renderer; every label is checked against evidence; illustrated infographics use the local picture engine.
- **Clickable prototypes:** a design brief and a screen specification, drawn by a fixed, tested runtime, then opened in a real browser that clicks every screen. A page with script errors, empty screens or dead buttons is not shipped.
- **Audio overviews:** a two-voice script in which every factual turn is cited, spoken by local voices, downloadable as MP3; a video overview plays it over the deck's slides.
- **Pictures and clips:** illustrations in the brand's colors and five-second video clips with sound, made locally; clips need approval first.
- **Downloads:** PDF, PowerPoint and images for every output.

---

## 11. Scheduled research and automation

**Headline:** It researches overnight and reports in the morning.

| You | IA |
|---|---|
| Set the schedule and your sleep window, in plain words or a form. | Runs the research when the machine is free, reads only what is new, files the pages, names the themes, and leaves a morning note. |

**How it works.** Rules in the person's time zone: once, daily, weekdays, weekly on chosen days, monthly, every N hours. Kinds: research refresh, topic research, Reddit listening, reminders, or any tool. A governor holds heavy work while the graphics card is busy or hot, the laptop is on battery, or the person is active. Night runs use deep research by default. Runs end with a clear outcome: done, nothing new, deferred, needs your OK, failed or stopped. See IA-10.

---

## 12. Self-improvement

**Headline:** It scores its own work and keeps what scores better.

| You | IA |
|---|---|
| Mark work Good or Needs work; turn any lesson off; roll back any change. | Scores every output, repairs what it can, learns from each repair, and tests every instruction change on past work before it goes live. |

See IA-09 for the full loop.

---

## 13. Transparency and control

**Headline:** See how every answer and every deliverable was made.

- **"How this was made"** on every task: each specialist, model, model call, tokens, web query, data pack, source kept or dropped, skill, plan choice and recorded decision.
- **"How this answer was made"** on every chat reply, including which memory items it used, each with Not here and Wrong.
- **Approvals** bound to the exact action for spending, sending, deleting and learning.
- **Stop** on any running task; work done so far is kept. **Try again** for failed or stopped work.
- **Undo** for repairs, picture changes and memory edits; **Roll back** for instruction changes.

---

## 14. A system that explains itself

**Headline:** Ask IA how it works, and get the answer from its own guide.

IA keeps a guide to itself in its Library, written from its code. Questions about the system are answered from that guide, and the guide can become a quiz, flashcards, a deck or an audio overview, which makes onboarding and sales enablement self-serve. The walkthrough deck uses real product screenshots and approved copy.

## Related documents

- IA-05 How it works, end to end
- IA-07 The local model pipeline
- IA-09 Trust, verification and governance
- IA-10 Automation
- IA-12 Claim guardrails and known limits
