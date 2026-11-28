# Checked against the instructions file (28 Nov 2026)

The owner's goal named `.claude/research/new research/new_tools_and_data.md` as the instructions to analyse and follow.
It has two deliverables: an implementation blueprint for resume, cover letter and portfolio tools (Deliverable 1) and a
200-source Men's Health directory with ingestion notes (Deliverable 2). Each item below is the file's own wording,
then what IA Next Local does. The standing constraint that shapes several answers: IA Next Local runs local models
only, and nothing the person gives it leaves the machine (owner, repeated).

## Deliverable 1: the implementation blueprint

| The file says | In IA Next Local | Where |
|---|---|---|
| JSON Resume schema as the single source of truth | The Career Parser fills a JSON Resume record; every renderer reads it; a JSON Resume file downloads | `career.RESUME_SCHEMA`, `check_record`, `json_resume` |
| Editor UI (fork Reactive-Resume) for structured editing | Built on the owner's choice (28 Nov): "Edit fields" on a finished document's card shows its record as plain fields (contact, summary, roles with bullets, education, skills, projects; a letter's paragraphs; a portfolio's cases); Save runs the checks again and remakes Word, PDF and the other files. Beside it: "Advice on the writing and layout" (about the person's own resume, from code) and "Changes to approve" (each proposed change against the person's words, used or kept one by one, then Word and PDF made from the approved version). Chat (`edit_copy`) and the Word file still work | `career.fields/save_fields/advise/changes/apply_changes`; `/api/tasks/{tid}/career-fields`, `/career-changes`; `web/app.js` careerEls |
| Resume ingestion: parse uploaded PDF resumes into JSON Resume (open-resume) | Uploads (PDF, Word, text) are read to text on this machine; the Career Parser maps them to JSON Resume and a code check keeps only roles, schools and bullets the text holds | upload route; `career.parse`, `check_record` |
| ATS scoring + JD matching (Resume-Matcher): a similarity score, keyword gaps, a tailored draft | The Job Analyst lists the posting's exact keywords; code counts coverage and splits gaps into "your material shows it" and "your material does not"; the match with the posting is the cosine of the two texts on the local embedder, before and after, out of 100 | `career.check_job`, `audit`, `match_score` |
| LLM rewrite layer: drafter/reviewer pair (ai-job-search), provider abstraction with Ollama | Career Writer drafts, Recruiter Reviewer critiques against the posting and the checks, the Writer revises, one more pass on what the checks still find; all on the local Qwen | `career.write`, `review`, `checked_edits`, `build` |
| Cover letter: two agents, draft then refine for style and tone (CoverPilot) | The same drafter and reviewer pair with a letter brief: 250 to 380 words, the person's voice samples, the posting's needs | `career.WRITER_SYSTEM["cover_letter"]` |
| Humanization: sentence-length variation; validate with textstat (Flesch-Kincaid grade spread) | Cadence (sentence-length spread), repeated openings and reading grade are measured in code and fed back to the writer; the copy editor reports words and grade before and after | `career.audit`, `reading_grade`, `edit_copy` |
| Humanization: style transfer from 3 to 5 of the person's own bullets | The parser copies up to five of the person's own sentences as voice samples; the writer matches them | `career.PARSER_SYSTEM` (voice), `write` |
| Humanization: "one minor imperfection a human would leave" | Left out on the owner's decision (28 Nov, "Keep it out"): a planted error costs a candidate more with a recruiter than any detector | design note in `career.py` |
| AI-detector gauntlet (GPTZero, Originality) during development | Left out on the owner's decision (28 Nov: local checks only; text never leaves the machine); the file itself calls detectors unreliable | design note in `career.py` |
| Portfolio generation: devb.io's GitHub-to-bio, or devportfolio with AI bios | A portfolio page (headline, intro, cases with problem, what I did, outcome, about, skills) from the person's material; a GitHub profile link adds the person's public repositories as material | `career.WRITER_SYSTEM["portfolio"]`, `github_material` |
| Visual formatting: HTML + CSS to PDF via headless Chromium | The document page printed by the render service as text on US Letter pages with real margins | `career.document_html`, `pdf_bytes` |
| Secondary: rendercv / LaTeX (Awesome-CV, sb2nov) | A resume also downloads as a self-contained LaTeX file (one column, compiles with pdflatex) and as rendercv's YAML input (`rendercv render`) | `career.latex`, `rendercv_yaml` |
| DOCX via python-docx from the same JSON Resume source | python-docx 1.1.2 added; the Word file is built from the same record | `career.docx_bytes`, `requirements.txt` |
| ATS rules: extractable text, no two-column layouts | Single column, text only, standard headings; PDF text verified extractable | `career.DOC_CSS`, `render_body` |
| ATS rules: exact-match JD keywords in a Core Competencies section | The writer uses the job's exact keyword wherever the material shows that skill, in Core Competencies | `career.WRITER_SYSTEM["resume"]` |
| ATS rules: validate before export | The Auditor runs before the Renderer; its checks are shown under the document | `career.build` |
| Auto-apply (AIHawk, ApplyPilot), opt-in only | Not built, on the owner's decision (28 Nov, "Keep it out"): the file calls it legally fraught; IA Next writes and tailors per job and never submits anything | `career-documents` skill, If something goes wrong |
| Privacy: local Ollama as a first-class option | The only option: every model call is local | `config.SEATS` |
| Job matcher / scraper (AIHawk, ai-job-search): discover postings, score fit 1 to 5 | Built on the owner's choice (28 Nov, "Build a job finder"): "Find jobs that fit my resume" (mode find_jobs) searches the web from the resume's recent titles, top skills and the place the person names (only those words leave the machine), keeps single postings (applicant-tracking systems, career pages, single board postings), reads up to 8 on this machine, and scores each 1 to 5 on the local model with reasons from the resume and the gaps; the card lists them with "Tailor my resume to this one", which starts a tailoring plan with that posting. Nothing is applied for, no logged-in board is scraped. Live: Marketing Coordinator in Chicago, 11 found, 3 scored, 2 at 4 of 5 (Renovo Financial, The Impact Firm) | `jobsearch.py`, `career._find_jobs`, `router.career_mode`, `plan.JOB_STEPS`; `/api/tasks/{tid}/career-jobs`; `web/app.js` jobsEl |
| Required API keys (Anthropic, OpenAI, Gemini, Groq; Ollama local) | Not used: IA Next Local runs local models only (the owner's standing rule); every model call goes to Ollama on this machine and a guard refuses paid model hosts | `config.METERED_HOSTS`, `providers` |
| Data layer: Postgres, pgvector, S3 | The same jobs on this machine: SQLite for tasks and records, the Library's passage vectors for semantic matching, files in the engagement folders | `store.py`, `librarysearch.py` |

Also built for the goal: the truthfulness audit (every figure, name and job keyword in the output must be in the
person's material), the `edit_copy` chat tool, plan card choices, routing in code and few-shot examples, two skill
packages, downloads in the page, and tests (`tests/test_career.py`).

## Deliverable 2: the Men's Health directory and its ingestion notes

| The file says | In IA Next Local | Where |
|---|---|---|
| 200 free sources in 15 sections | Every URL fetched live on 28 Nov and kept only on HTTP 200: 125 kept (49 of them working replacements for dead links), with what was dropped and why | `local_packs.json`, `LOCAL-PACKS-AUDIT.json` |
| Same field convention and same treatment as the other packs | Declared like HiC's packs and answered at IA Next's HiC layer: picker, plan card, research, crawling, subreddits, YouTube, routing rules, the local index (747 items) | `localpacks.py`, `PACK-AUDIT.md` |
| openFDA, ClinicalTrials.gov v2, PubMed E-utilities, Europe PMC, RxNav APIs, no key | Read with the question on each run (openFDA six endpoints, ClinicalTrials.gov, PubMed esearch then esummary, Europe PMC); RxNav returns no articles and is kept only as a source | `localpacks._api_items` |
| PubMed "Create RSS" templates | PubMed blocks the RSS generator from this machine; the same searches run through E-utilities | `mh_pubmed_esearch` |
| Google News / Bing News RSS templates | Two news-search sources asked with the question | `mh_google_news`, `mh_bing_news` |
| GDELT DOC API, OpenAlex | GDELT is back (owner, 28 Nov: "use legitimate routes"): one request every 6 s or more on this machine, cached, paused 15 minutes after a 429 (it still answers 429 today and resumes on its own). OpenAlex stays out: its free tier wants a contact email with each request | `LOCAL-PACKS-AUDIT.json` |
| Ingestion: RSS polled every 30 to 60 minutes | A feed is fetched at most every 30 minutes | `localpacks.FEED_CACHE_SECONDS` |
| Ingestion: keyword triggers to auto-flag high-relevance content (the file's list) | The file's 19 trigger terms are the pack's triggers; an item naming one is flagged and ranked first (live: 93 items flagged on one question) | `local_packs.json` triggers, `localpacks._rank` |
| Ingestion: de-dupe on (source domain, canonical title) | Done when a source's items are read | `localpacks.dedupe` |
| Ingestion: rate-limit discipline (openFDA 240/min, PubMed 3/sec) | One request per source per question; the 30-minute feed cache; PubMed is one source | `localpacks.read_source` |
| Reddit as signal: r/tressless, r/HairTransplants, r/Alopecia, r/Testosterone, r/trt, r/ProstateCancer | Checked through the Reddit API: all kept except r/trt (marked adult), plus eight more checked the same way (14 in all) | `local_packs.json` subreddits |
| Journal paywall caveat: RSS gives titles and abstracts | The journal feeds are read for their titles and abstracts; full text is not fetched | `localpacks._feed` |
| Breakthrough detection: the same event in 2+ independent feeds within 24 hours | An item whose title shares 40% of the words with an item from another publisher's domain, within a day, is marked corroborated (with the other outlets) and comes first; live: an FDA approval carried by FDA and Everyday Health, a stablecoin bank approval by three outlets | `localpacks.corroborate` |

## What stays out, and why

- PubMed's "Create RSS" feeds: PubMed refuses the RSS generator from this machine; the same searches run through
  E-utilities, which the file lists too (the owner, 28 Nov: "E-utilities is enough").
- Auto-apply (AIHawk, ApplyPilot): the file calls it legally fraught and opt-in only, LinkedIn's terms forbid it, and it
  would submit on the person's behalf; IA Next never sends anything. The owner chose to keep it out on 28 Nov.
- The AI-detector gauntlet: the owner's decision on 28 Nov (local checks only); the text would leave the machine.
- "One minor imperfection a human would leave": a planted error costs a candidate with a recruiter (the owner: "Keep it out").

## The third ask: the rest of HiC's packs

See `PACK-AUDIT.md`: all 17 HiC packs are in IA Next Local with identical sources; the local index now holds items for
all 19 packs (it held 4 before), the idle pass rotates through every pack, and FinTech was added since HiC has no
FinTech pack.

## Publishers that refuse this machine (owner, 28 Nov: "use legitimate routes")

The 69 publisher rows that answered 403 (and Examine.com's 429) are read through Google News's public RSS with a
`site:` query, six sites per query, last 90 days; each story keeps the outlet Google News names (`localpacks._site_items`,
13 `news_sites` sources; the list is in `LOCAL-PACKS-AUDIT.json` under `restored_28_nov`). No spoofed headers and no
getting around a block. Live, 28 Nov: the FinTech pack's search returned 60 items, 17 of them from these publishers
(Fintech Singapore, Coinbase, Electronic Payments International, Mastercard, Finextra); Men's Health 20, 3 from them.
Reddit rows are read through Reddit's API (`packsocial`), so they need nothing more.
