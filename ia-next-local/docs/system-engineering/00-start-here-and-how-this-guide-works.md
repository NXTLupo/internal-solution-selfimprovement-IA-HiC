# Start here: what IA Next Local is, and how this guide works

## In plain words

IA Next Local is a research helper that runs on one computer. A person types a question or asks for a piece of work, such as a report, a slide deck or a quiz. The helper plans the work, reads sources, writes the result and checks it. Every model it uses is installed on the same computer, so nothing is sent to a paid AI service. This guide is the helper's own description of how it works. The helper reads this guide to answer questions about itself.

## What IA Next Local is made of

IA Next Local is a FastAPI application that runs in Docker at `http://127.0.0.1:9460`, on this machine only. The language models run in Ollama on the host computer. Pictures and video come from a ComfyUI engine on the host. Two small helper containers run beside the app: a Chromium renderer for screenshots, PDF and slide layout, and a SearXNG search service. All state is kept in one Docker volume, mounted at `/data`: a SQLite database, each engagement's files, and the memory files.

One agent talks to the person. The agent decides what a message asks for. Many messages never reach a model's judgment: code recognizes them and answers or routes them directly (small talk, "remember that", schedule requests, web lookups, questions about the system). Work that makes something goes through a plan card, which the person approves, and then runs as a task with visible steps.

## The chapters of this guide and what each one covers

This guide has written chapters, numbered 00 to 16, and generated reference chapters, numbered 90 and up.

| Chapter | What it covers |
|---|---|
| 00 Start here | This chapter: the whole system in brief, and how the guide itself works |
| 01 The local model architecture | Containers, model seats, how every model call is made, the guard against paid services |
| 02 The agent | How a message is handled, code routes, tools, plan cards, tasks, approvals |
| 03 Data packs and collection | Where sources come from, fetching and dating pages, the relevance gate |
| 04 The research report pipeline | Findings extraction, writing, quote and figure checks, repair, scorecards |
| 05 Themes, listening and transcripts | How themes are found and named, Reddit listening, uploaded transcripts |
| 06 The second brain | The Library, its pointer maps, retrieval patterns (anti-RAG and RAG) |
| 07 Memory and personalization | What is remembered about the person, where it is used, how they control it |
| 08 Recursive self-improvement | Scorecards, repairs, lessons, governed skills, tests and canaries |
| 09 Scheduled work | Schedules, the sleep window, the governor, notices |
| 10 Deliverables, part A | Slide decks, documents, journey maps, data tables, career documents |
| 11 Deliverables, part B | Study pages, prototypes, diagrams, infographics, audio, video, pictures, downloads |
| 12 The workspace page | What the person sees and does, screen by screen |
| 13 Scripts, tests and build records | The scripts, the test rig and where each build is recorded |
| 14 Brand, messaging and the walkthrough deck | How the product is described, and how the walkthrough deck is made |
| 15 Questions that span several parts | How the pieces fit when a question crosses chapters |
| 16 Data packs and industry intelligence | Every pack and what it holds, where packs are applied, and their value for market research and social listening |
| 90 Reference: modules | Every Python module of the running code, with its own description |
| 91 Reference: API routes | Every address the page calls |
| 92 Reference: agent tools | Every tool the agent can call, with its arguments |
| 93 Reference: seats, settings, steps | Model seats, configuration values, idle-pass steps, governed skills |

## How a request travels through the system, end to end

A request travels through IA Next Local in these steps.

1. The person types a message in the workspace page. The page sends it to `POST /api/conversations/{id}/messages` with the engagement in focus, the data packs selected, the Web search toggle and any attached files.
2. `agent.turn` builds the context for the turn. Code routes are tried first, in a fixed order: questions about the person's own work, memory requests, schedule requests, small talk, questions about the system (this guide), and web lookups. Each of these answers without the tool loop.
3. Anything else goes to the conversation model with the list of tools. Routing in code names the tool when the message contains a hashtag or names an output.
4. A tool that makes an artifact does not start at once. `plan.gate` turns it into a plan card: the steps, the expected time of each, and choices such as brand, length and period. The person starts the plan.
5. The work runs as a task. Each specialist step is a node with a model, a status and a result file. The page shows the steps live.
6. Research collects sources from data packs, news, Reddit, YouTube and the web, keeps only what is on the subject and inside the period, and files every kept page in the Library.
7. The Analyst pulls findings, each with a verbatim quote that code checks against its source. The Writer writes from those findings. Code inserts the quotes, so a quote cannot drift.
8. Checks in code run on the result: every quote is in its source, no figure stands outside a quoted source, no banned wording. Problems are repaired. A scorecard records every check.
9. The person reads the result, gives a verdict, and downloads it as PDF, PowerPoint or an image.
10. While the computer is idle, the system repairs past reports, learns from each repair, tests new instructions, and files what it learned.

## How this guide is kept, loaded and updated

The system guide is kept as Markdown files in the folder `docs/system/` of the repository. The module `ia_next/selfdocs.py` loads it.

- The folder is mounted into the app container read-only (`./docs/system:/app/docs/system:ro` in `ia-next-local.compose.yml`). A commit that changes a chapter is therefore visible to the running app without a rebuild.
- The reference chapters (90 to 93) are not files. `selfdocs.py` generates them from the running code when the app starts: it reads each module's own description, the routes in `app.py`, the agent's tool list, `config.SEATS` and the idle-pass steps. They change with every rebuild, so they always describe the code that is running.
- `selfdocs.sync()` files each chapter as a source in one built-in engagement named "How IA Next Local works", and in the Library as a Reference in the collection "System guide". It runs about 20 seconds after the app starts and again in every idle pass (the step named "system guide"). When nothing changed it reads only file sizes and dates. When a chapter changed, only that chapter is replaced.
- The Library kind "Reference" is never reused by research. A research run reuses only Library pages of the kinds "article" and "collected" (`librarysearch.reuse_pages`), so the guide cannot leak into a client report.
- One line in the agent's memory file says the guide exists. It is added again if it is ever retired.

## How a question about the system is answered

A question about the system itself is recognized by `selfdocs.about_system`. The message must refer to the system ("you", "IA Next", "this app", "the system") or name one of its parts (the relevance gate, the idle pass, the governor, the second brain) and must ask something. Requests about the person's own work, and requests to make ordinary deliverables, do not match.

The answer is made by `selfdocs.answer` in one model call:

1. `selfdocs.find` picks the sections that match the question's words. Every chapter is cut at its headings into sections of at most 2,200 characters. Matching is by word, weighted so that rare words and words in a heading count more. It runs in memory, with no model and no embedding, so it adds no waiting time.
2. Up to nine sections, at most 11,000 characters, go to the conversation model, which is already in memory. The instructions tell it to answer only from those sections and to match the audience the person names, for example a sixth grader.
3. Code checks the reply: a sentence that states a number found in no section read is dropped.
4. The reply ends by naming the chapters it was read from.

This works in every conversation and every engagement, because the route does not depend on the engagement in focus.

## How to make things about the system: quizzes, flashcards, decks, audio

A request to make something about the system ("make flashcards about how you work", "quiz me on the relevance gate", "make a deck that explains your memory") is recognized by `selfdocs.wants_made`. The agent then points the request at the built-in engagement "How IA Next Local works" and tells the tools to work from that engagement's files only, with no web search and no data packs. From there the native outputs work as they do for any uploaded file: study guide, FAQ, timeline, flashcards, quiz, slide deck, report, infographic, mind map, data table and audio overview.

The guide is far larger than one model call can read. The step that reads uploaded files (`transcripts.analyze_transcripts`) therefore reads them in windows of 80,000 characters, at most four, and reads the parts that bear on the request first. A request that names its subject ("flashcards about how your memory works") gets better results than a broad one.

### How a broad request is covered: the list comes from the chapters

A broad request about the system ("a comprehensive onboarding deck", "a full report on how you work", "an overview for new analysts") does not name a part, so nothing in its words says what to cover. `selfdocs.coverage` therefore reads the list from the guide itself: one item for each written chapter, named by the chapter and described by the first sentence of its "In plain words" section. Nothing in the list is fixed in code. A chapter added to the folder joins the list at the next sync, and the list is the same for any audience and any kind of output.

- For a deck, the list is the outline: one slide per chapter, in order, at most twelve (`selfdocs.deck_outline`). The list is written into the brief, because the deck composer keeps an outline only when its words are in the request (`deckstudio.own_outline`).
- For any other output, the brief ends with "Cover each of these parts" and the chapter names.
- The audience is taken from the person's own words after "for" (`selfdocs.audience_of`), so "for a company looking to license Intelligence Augmentation" reaches the composer whole.
- A request about one part ("a deck that explains your memory") gets no list. The model plans it from the chapters that match.

### How a deck's tone and voice follow the request, for every deck

Any deck request can name its tone and voice in the person's own words: "in a confident product marketing voice", "keep it formal and direct", "with a warm, plain tone", "sound like a founder talking to investors". `router.voice_asked` reads those words in code, so they always reach the writer. `deckstudio.build` then adds a line to the composer's brief: write every title, subtitle, takeaway, card and point in that voice, lead with what the audience gains, then how it works. The voice changes wording only. Every fact, name and quote stays as the sources state it, and nothing may be claimed that no source supports. This applies to every deck in every engagement. When a deck about the system names an audience and no voice, the guide adds a default: product marketing, written for customers (`selfdocs.WALKTHROUGH_VOICE`). The person's own words always win over that default.

### How a deck about the system shows real screenshots

A deck made in the guide's own engagement uses real screenshots of the workspace in place of generated pictures. The screenshots are files in `docs/system/screens/`, listed in `screens.json` with a caption and the guide chapter each one shows. They were captured from the running app, framed to show the product and the guide's own engagement only.

`deckstudio.place_screens` gives a slide a screenshot only of its own topic. A screenshot's topic is its chapter's name, and a slide's topic is its kicker. The two must name the same topic (singular and plural count as the same word). A slide with no matching screenshot gets no picture, never a near miss. In this deck a quote slide also becomes a screen slide, and its quote moves to the speaker notes.

A screen slide is laid out like a product page, in the web view and in the PowerPoint file (`deckstudio._screen_statement`). The canvas is light. The screenshot sits whole in a window with a dark title bar, on a soft panel tinted from the brand's accent token (`deckstudio.screen_tint`). Beside it are a small label, the headline, one sentence on what the customer gains (`screen_lead`: the takeaway, else the subtitle) and at most two short features taken from points written as "Name: what it does" (`screen_features`). The picture and the text swap sides from one slide to the next. These slides carry no "SO WHAT" band and no sources line on the slide face. The sources stay in the speaker notes. The deck has no page of figures, and its cover carries the headline alone.

When the request names no voice, a deck about the system made for an audience is written in the product page voice (`selfdocs.WALKTHROUGH_VOICE`): a short headline of at most seven words that states what the reader gains, one short sentence on that gain, one plain sentence on how the product delivers it, and no names of functions, files or tables in a title. A voice named in the request replaces it.

### How files too large for one reading are read, in any engagement

This rule is not special to the guide. In every engagement, when the uploaded files are larger than four reading windows, `transcripts.analysis_windows` reads the opening of every file first, so no file is skipped, and gives the rest of the room to the parts whose words match the request. Each new output made from the guide reads the chapters again for its own subject (`selfdocs.prepare_work`).

## How to switch the guide off, pick chapters and download them

- The Library has a row for the system guide with one switch. Off means questions about the system are no longer answered from the guide (`POST /api/system-guide` with `{"on": false}`).
- "Show" in that row lists the chapters in the Library. Each chapter can be opened, read and downloaded as text, Markdown, Word or PDF, like any Library source.
- "Download all" gives every chapter as Markdown files in one zip (`GET /api/system-guide/download`), for reading offline.
- "Open" focuses the engagement "How IA Next Local works". Its Files tab lists the chapters as sources, and each source has a switch: a chapter switched off there is left out of answers and outputs made in that engagement.

## API routes

| Method and path | What it does |
|---|---|
| `GET /api/system-guide` | The switch, the engagement id, every chapter with its word count, and when the guide was last filed |
| `POST /api/system-guide` | Turns the guide on or off |
| `POST /api/system-guide/sync` | Files the chapters again now |
| `GET /api/system-guide/download` | Every chapter as Markdown in one zip |

## Known limits and failure handling

- The written chapters describe the code as of the commit that last changed them. The reference chapters always match the running code. When the two disagree, the reference chapters and the code are right.
- Section matching is by words. A question phrased with none of the guide's words may find the wrong sections. Naming the part ("the relevance gate", "plan cards") helps.
- If no section matches, the question falls through to the normal agent.
- If the model server does not answer, the question also falls through to the normal agent.

## Questions this chapter answers

- What is IA Next Local? A research and deliverables agent that runs only on models installed on this computer.
- Does it send my files to a paid AI service? No. Every model call goes to Ollama on this machine, and a guard refuses paid hosts.
- How do you know how you work? From this system guide, which is filed in my Library and read when you ask about me.
- Where is the system guide stored? In `docs/system/` of the repository, in the engagement "How IA Next Local works", and in the Library collection "System guide".
- How does the guide stay up to date? The folder is mounted into the app, so a commit updates it; reference chapters are generated from the running code at every start.
- Can I turn the system guide off? Yes, with its switch in the Library.
- Can I download the guide? Yes: each chapter from the Library, or all of them as one zip.
- Can you quiz me about how you work? Yes. Ask for a quiz, flashcards, a study guide, a deck or an audio overview about how IA Next Local works.
- Will the guide show up in my client research? No. Research reuses only Library pages of the kinds article and collected; the guide is a Reference.
- Does answering from the guide slow anything down? No. Sections are found by word match in memory, and the answer is one call on the model already loaded.
