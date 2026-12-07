# The workspace page: what the person sees and does, screen by screen

## In plain words

IA Next Local has one web page. On the left is a list of engagements, which are folders of work. In the middle is a conversation with the agent, and at the bottom is a message box with five buttons. When you ask for something big, the agent first shows a plan card with steps you can switch on or off, and nothing starts until you press Start. While the work runs, a task card shows which specialist is working and what it has found so far. Every other screen (your files, the Library, memory, schedules, a finished report) slides in from the right as one panel, and closes again with Escape.

## Where this lives

The page is plain JavaScript modules with no framework. The server sends `web/index.html` at `/` and the scripts from `/static/`.

| File | What it does |
|---|---|
| `web/index.html` | The fixed frame: the sidebar (`#rail`), the top bar, the conversation (`#thread`), the home page (`#home`), the message box (`#composer`), one right-hand panel (`#sheet`), one toast (`#toast`), the drop zone and the icon set. |
| `web/app.js` | Everything that moves: state `S`, sending a message (`send`), cards, the right-hand panel (`openSheet`), uploads, the Library, Memory, Scheduled work, Spend, and all polling. About 4,700 lines. |
| `web/catalog.js` | The one list of what the system can make: `CAPS` (17 capability tiles in 3 groups), `OPTIONS` (steering choices), `DOCS` (23 document kinds), `ASK_EXAMPLES`, and the coaching rules (`coach`). |
| `web/make.js` | The Make menu in the message box (`openMake`). It draws `CAPS` as a list. |
| `web/packs.js` | The Data packs picker (`openPacks`, `selectedPacks`, `packsLabel`). |
| `web/studio.js` | An engagement's Files tab: its sources, on and off switches, source guides, and the panel a citation opens (`openCitation`). |
| `web/engagements.js` | The engagement manager (`openManager`), merge, and one engagement's settings (`openSettings`). |
| `web/plan.js` | The plan card (`planCard`). |
| `web/orchestra.js` | The live step view: one chat turn (`turnScene`, `turnSteps`) and one piece of studio work (`taskFlow`). |
| `web/plain.js` | Plain words for every status, outcome, failure, approval and next step. No task id or raw error reaches the main view. |
| `web/md.js` | A small Markdown renderer that escapes HTML first (`renderMarkdown`), and turns `[S3]` into a citation button. |
| `web/mindtree.js` | The mind map a person can open branch by branch (`mindTree`). |
| `INFORMATION_ARCHITECTURE.md` | The intent: minimal, detail on demand, one place to make things, one panel style. |
| `ia_next/router.py` | The server rules that turn a hashtag or a named output into a tool (`HASHTAG_TOOLS`, `HASHTAG_KINDS`, `NAMED_OUTPUTS`). |

## The design rules the workspace page follows

The workspace page follows six rules written in `INFORMATION_ARCHITECTURE.md`. Minimal: few words on screen, no paragraphs on the page. Detail on demand: panels expand only when asked. No duplicates: one place to make things. No status clutter: counts sit behind one sidebar item. One panel style: every panel opens as the right-hand flyout, which the code calls the sheet. One place per thing: an engagement holds its work, its chats and its files.

Three safety rules sit at the top of `web/app.js`. Text from models, web pages and uploads is set as text (`textContent`), or passes through `renderMarkdown`, which escapes HTML before it formats. A prototype is only shown through `/api/tasks/{id}/view`, a wrapper page written by the server that puts the prototype in its own sandboxed frame. Journey maps, decks and other exhibits are framed with a sandbox, so no page written by a model gets the rights of the app's own page.

## The page layout: sidebar, top bar, conversation and message box

The workspace page has four fixed parts, all defined in `web/index.html`.

| Part | Element | What it holds |
|---|---|---|
| Sidebar | `#rail` | The logo, **New conversation**, the **Engagements** list with **Manage**, and five items at the foot: **Updates**, **Library**, **Memory**, **Schedules**, **Spend today**. On a narrow screen it opens from the menu button (`#menuBtn`). |
| Top bar | `.topbar` | The title "Intelligence Augmentation: Deep Research Workbench", the approvals chip (`#pendingBar`), the status word (`#statusWord`), and two spend chips: "This conversation" and "Today". |
| Middle | `#scroll` | The home page (`#home`) when the conversation is empty, else the conversation (`#thread`). `showView()` switches between them. |
| Message box | `#dock` | Attached-file chips, suggestion buttons, the text box, the coaching line, and the tool buttons: engagement, **Make**, **Files**, **Data packs**, **Web search**, the microphone, and Send. |

A thin bar (`#healthBar`) appears above the top bar only when a service is down. `refreshHealth()` reads `GET /health/deep` once a minute and prints each failed service's detail and what it disables, with a link to `GET /api/harness`.

### What the status word in the top bar means

The status word in the top bar comes from `updatePresence()`. It says **Thinking** while a message is being answered, **Working on N tasks** while studio work is running, and **Ready** otherwise. It says **Service unreachable** when both `GET /api/tasks` and `GET /api/engagements` fail in the same refresh.

### What the spend chips show

The spend chips in the top bar show cost. `plain.usd()` prints a zero as "no cost", because every model in IA Next Local runs on this computer. "This conversation" adds the cost of each reply and of each task the conversation started (`updateConvCost`). "Today" comes from `GET /api/spend` and opens the Spend panel.

## The sidebar and engagements

An engagement is a body of work: its files, its findings and everything made from them. The sidebar lists engagements only (`renderRail`).

| Control | What it does | Route |
|---|---|---|
| **New conversation** | Empties the conversation, clears the focused engagement, and sets data packs back to Auto. Files uploaded but not yet sent stay attached, and the new conversation opens in their engagement. | none (browser state) |
| **Everything** | Opens the right-hand panel with all work and all chats. | `GET /api/conversations` for the Chats tab |
| An engagement row | Focuses that engagement and opens its panel. | none until a tab loads |
| **Show N hidden engagements** | Shown only when some are hidden. Toggles them into the list. | `GET /api/engagements?include_hidden=1` |
| **Manage** | Opens the engagement manager. | `GET /api/engagements?include_hidden=1` |

### What focusing an engagement does

Focusing an engagement means the conversation works inside it. `setFocus(eid)` stores the id in the browser, repaints the sidebar, puts the engagement's name on the first button of the message box, loads its sources, switches the Data packs picker to that engagement's packs, and changes the text box placeholder to "Ask about <title>, or start new work in it". Every message then carries `engagement_id`.

### The engagement picker in the message box

The engagement picker opens from the first button in the message box (`#engBtn`, labelled with the focused engagement or "New engagement"). `openEngagementPicker()` shows a search box and the list. Choosing a row focuses it. "New engagement, named from my request" clears the focus, so the agent starts one when work begins. Typing a name of at least three letters and pressing **Create** calls `POST /api/engagements` with `{title, objective}` and focuses the new one. A link at the top opens the manager.

### The engagement manager: search, tag, pin, archive, merge

The engagement manager (`engagements.openManager`) lists every engagement with a search box and tag chips. Ticking rows shows a bar with **Archive** or **Restore**, **Pin**, **Unpin**, a tag box with **Add tag**, and **Merge** when two or more are ticked. Nothing here deletes anything: archive hides, and a merge can be undone.

| Action | Route | Body |
|---|---|---|
| Create | `POST /api/engagements` | `{title, objective}` |
| Archive, restore, pin, unpin, tag | `POST /api/engagements/bulk` | `{ids, archived}` or `{ids, pinned}` or `{ids, add_tags}` |
| Merge | `POST /api/engagements/merge` | `{ids, into, title}`. `into` is the engagement that remains, or empty for a new one named by `title`. |
| Separate a merged one | `POST /api/engagements/{id}/unmerge` | none |

### Engagement settings: defaults for new work

Engagement settings (`engagements.openSettings`) hold the name, client, description and tags, and the defaults new work starts from. **Save** calls `POST /api/engagements/{id}/settings`.

| Field | Choices |
|---|---|
| Evidence from (`period`) | Decide from each request, Today, the last 7, 30 or 90 days, the last 12 months, Any date. A period named in a request still wins. |
| Depth (`depth`) | Decide from each request, "Fast: one writer, checks in code", "Deep: more sources and a second review". |
| Brand (`brand`) | NXT Humans, Northeastern (`nu`), DECIEM (`deciem`). |
| Written for (`audience`) | Free text. |
| Data packs (`packs`) | Tick boxes read from `GET /api/packs`. |

Depth has no button in the message box. A person sets it here per engagement, picks it on a plan card when the plan offers it, or names it in the request.

## The home page: what do you want to make?

The home page shows when the conversation is empty (`renderHome`). It has one heading, three tabs, a row of tiles, three links and up to four recent work cards.

The tabs are the three groups in `catalog.CAPS`: **01 Gather evidence**, **02 Make a deliverable**, **03 Keep it going**. The page opens on the Make tab. A tile opens the capability panel. The links are **How to ask** (three worked requests split into four labelled parts: what you want, about, for whom, from which data), **Where the evidence comes from** (a table of the six kinds of source), and **Everything in one list** (the Make menu). **Recent work** shows the four newest items from `workItems()`; **See all** opens the Everything panel.

### Every capability tile in the catalog

Every capability tile comes from `catalog.CAPS`. The home page and the Make menu both read it, so a capability added there appears in both.

| Group | Tile | Hashtag shown | Request the tile puts in the message box |
|---|---|---|---|
| Gather | Researched report | none | Write a researched, cited report on [topic] for [audience] |
| Gather | Reddit listening | none | What are people on r/[subreddit] saying about [topic]? |
| Gather | Your files | none | Analyze the uploaded files in this engagement (plus an **Add files** button) |
| Make | Slide deck | none | Make a slide deck from this engagement for [audience] |
| Make | Journey map | none | Map the journey of [persona] from this engagement |
| Make | Themes | `#themes` | Find the themes in this engagement #themes |
| Make | Mind map or infographic | `#mindmap` | Draw a mind map of [subject] from this engagement #mindmap |
| Make | Data table | `#datatable` | Build a table of the [things] named in this engagement, with [attributes] #datatable |
| Make | Audio overview | `#audio` | Make a short audio overview of this engagement #audio. Also: a debate with `#podcast`. |
| Make | Resume, cover letter or portfolio | `#resume` | Tailor my resume to this job: [paste the posting] #resume. Also: a cover letter with `#coverletter`. |
| Make | Clickable prototype | none | Build a clickable prototype of [product] for [audience] |
| Make | Images | none | Make a cover image of [scene] |
| Make | Short video clip | none | Make a 6-second clip of [scene] |
| Make | Documents | `#prd` | Opens the 23 document chips listed below |
| Keep | Scheduled watch | none | Refresh my latest research every Monday and tell me what changed |
| Keep | Memory | none | Remember that [something about you or your work]. Also: "What do you remember about me?", sent at once. |
| Keep | Email a result | none | Email [the finished work] to [address] |

### The capability panel and its steering options

The capability panel (`capDetail`) shows what the capability does, which specialists do it, the engagement it will go to with a **Change** link, and its example requests. Five capabilities also have steering options from `catalog.OPTIONS`. Pressing **Start** writes the chosen values into a request and puts it in the message box. It does not send it.

| Capability | Options |
|---|---|
| Slide deck | style: Detailed or Presenter. brand: NXT, Northeastern or DECIEM. |
| Audio overview | format: Deep dive, Brief, Critique or Debate (Debate adds `#podcast`, the others `#audio`). length: Default, Short or Long. |
| Mind map or infographic | kind: Mind map or Infographic. orientation: Landscape, Portrait or Square. detail: Standard, Concise or Detailed. An infographic adds `#infographic`. |
| Data table | compare: free text, optional. |
| Clickable prototype | for: free text, optional. |

### The 23 document kinds under Documents

The Documents tile lists the kinds in `catalog.DOCS`. Each chip writes "Write <a kind> from this engagement for [audience] #<id>" (`docAsk`).

`#prd` Product requirements, `#roadmap` Roadmap, `#recommendations` Recommendations, `#strategy` Strategy, `#brief` Executive brief, `#blueprint` Service blueprint, `#personas` Personas, `#competitive` Competitive analysis, `#gap` Gap analysis, `#arch` Architecture map, `#org` Org chart, `#tech-audit` Technology audit, `#case-study` Case study, `#report` Report, `#whitepaper` White paper, `#explainer` Explainer, `#heuristic-ux` Heuristic UX review, `#research-plan` Research plan, `#studyguide` Study guide, `#faq` FAQ, `#chronology` Timeline, `#flashcards` Flashcards, `#quiz` Quiz.

## The message box and its buttons

The message box is where every request starts. Enter sends, and Shift+Enter makes a new line. The box grows to 220 pixels high, then scrolls.

| Button | What it does |
|---|---|
| Engagement (`#engBtn`) | Opens the engagement picker. |
| **Make** (`#makeBtn`) | Opens the Make menu: every tile in one list, each with its short line and hashtag. A row opens the same capability panel as a home tile. |
| **Files** (`#attachBtn`) | Opens **Your files**: every file the person has uploaded, from any engagement. |
| **Data packs** (`#packBtn`) | Opens the Data packs picker. The label reads "Data packs: Auto", the one pack's name, or "3 data packs". |
| **Web search** (`#webBtn`) | A switch kept in this browser. While on, each message carries `web: true`, and questions are answered from live web results. Words such as "search the web" still trigger a web answer when it is off. |
| Microphone (`#micBtn`) | Dictation through the browser's own speech recognition. Hidden when the browser has none. |
| Send (`#sendBtn`) | Disabled while the box is empty or an answer is being written. |

### Bracketed slots in a request template

A request from a tile or a suggestion can hold slots in square brackets, such as `[audience]`. `fillComposer()` selects the first slot. Tab and Shift+Tab move between slots. The coaching line under the box lists the slots still to fill under "Type over". Pressing Enter with a slot unfilled shows a toast naming the placeholder and selects it. A second Enter on the same text sends it as written.

### The coaching line while typing

The coaching line appears once a request of at least 8 characters asks for an output that `catalog.coach()` knows (a deck, a document, a journey map, a picture, a data table, an audio overview, a career document, a prototype, themes, research, a report, media). It says "Asking for <output>". For outputs that need a reader it shows a tick for **Audience** or a button that adds "for [audience]". For data it shows a tick when the text names data, when data packs are chosen, or when an engagement is focused. Otherwise it offers "from [my files, r/subreddit or an industry]". It warns "Focus an engagement first" when the text says "this engagement" and none is focused.

### The Data packs picker

The Data packs picker (`packs.openPacks`) lists the industry and theme source collections that research searches. The list comes live from `GET /api/packs` and shows each pack's source count, under two headings, **Industries** and **Themes**, with a filter box. Ticking packs saves the choice per engagement in the browser. **Auto** clears the choice, so the system picks packs from the question. When an engagement is focused, the choice is also saved as its default with `POST /api/engagements/{id}/settings` (`{settings: {packs}}`). Each message carries the chosen ids as `packs`. If the pack service is not running, the panel says so and adds that research still searches the web.

### Your files: uploading, attaching and removing

Files belong to the person, not to one engagement. **Your files** (`openFilePicker`) reads `GET /api/files` and lists each file with its engagement and age.

| Action | What happens | Route |
|---|---|---|
| **Upload from this computer** | Opens the browser file dialog. | `POST /api/engagements/{id}/uploads` (one request per file, with a progress bar) |
| Tick files, then **Attach to my next message** | The files become chips above the text box. A file from another engagement is copied into the target engagement first. | `POST /api/engagements/{target}/files/use` |
| **Remove**, clicked twice within 4 seconds | Takes the file out of Your files. Work already made from it keeps it. | `POST /api/engagements/{id}/files/{source}/remove` |
| Drop files anywhere on the page | Same as upload. The drop zone names the engagement they will join. | same upload route |

With no engagement focused, `addFiles()` first creates one named after the first file (`POST /api/engagements`). Attached files wait as chips, each with a cross to take it off, and a **Clear all** link when there are several. They go with the next message as `attachments`, and a line "Attached to <engagement>: <names>" joins the conversation. That line offers **Use a new engagement for these files**, which calls `POST /api/engagements/{id}/uploads/new-engagement`.

Accepted types are text and subtitles (`.txt .md .vtt .srt .csv`), documents and images (`.pdf .docx .doc .pptx .ppt .xlsx .xls .json .xml .png .jpg .jpeg .gif .webp`), audio, and video. A video, or an audio file over 25 MB, is not read during the upload. It becomes a transcription task with its own card, and the conversation shows "Attached to transcribe: ..." with one card per recording. When a transcript finishes it is attached to the conversation for the next message.

## Sending a message: what the page sends and what comes back

Sending a message is done by `send(text)` in `web/app.js`. The steps are these.

1. The person's text is added to the conversation and the status turns to Thinking.
2. `ensureConv()` creates a conversation with `POST /api/conversations` if there is none.
3. The page posts to `POST /api/conversations/{id}/messages`.
4. While it waits, it reads `GET /api/events?after=<last id>` every 700 ms to draw live steps, and `GET /api/conversations/{id}/live` every 700 ms to show the reply as the model writes it.
5. The reply arrives. `normalizeTurn()` sorts the tool results into cards. The live text is replaced by the checked reply.

| Field in the message body | When it is sent | Meaning |
|---|---|---|
| `text` | always | The request. |
| `engagement_id` | an engagement is focused | Where the work goes. |
| `notes` | things happened outside the conversation | Up to 8 short notes of at most 300 characters (an upload failed, an approval was decided on a card, work finished or was stopped). They are cleared once sent. |
| `attachments` | files are attached | `{engagement_id, source_id, fresh}` for each file of the conversation. |
| `selected_sources` | some sources are switched off in the Files tab | The ids that are still on. |
| `packs` | data packs are chosen | The pack ids. |
| `web` | the Web search switch is on | `true`. |

The conversation is kept twice: the last 60 items in the browser, and on the server through `PUT /api/conversations/{id}/items`, sent 1.2 seconds after each change. That is why a past chat can be reopened from another browser.

If the message fails, an error line appears with **Try again** and a Details disclosure. Files that were attached go back to the message box.

## The conversation and its cards

The conversation shows the person's messages and the agent's replies. A reply (`agentEl`) can hold, in this order: chips, the reply text or story cards, media, a memory card, a profile card, the memory ledger, a schedule card, approval cards, plan cards, task cards, work cards, and the "How this answer was made" panel. After the newest reply, up to three suggestion buttons sit above the message box.

### Chips: what the agent did

Chips are small labels at the top of a reply, one per tool the agent used, written by `plain.toolChip()`. Examples: "Started a research report", "Searched the web", "Wrote a plan for you to review", "Asked for your approval", "Found the same work already under way", "Not done: you declined it". Duplicate chips are removed.

### Story cards and found media

Story cards appear when a web answer returns stories (`storiesEl`). Stories close to the person's own work come first under **For you**, then a lead story with a large picture, then a grid, then compact rows for stories with no picture, then videos. **Read as a list** shows the same answer as text. A YouTube video found by a web answer has a **Transcribe** button that sends "Transcribe <link>".

### The live step view while the agent answers

The live step view is drawn by `orchestra.turnScene()` from server events. It shows You, then Agent with the name of the model answering, then one branch per tool call as it happens. Under it a caption says what is going on: "Reading your request", "Deciding what to do", "Searching the web", "Waiting for your approval", or "Loading <model> into memory (about a minute and a half)". Steps the harness takes also appear as branches: "Repaired arguments", "Skipped a repeat", "Stopped a loop", "Summing up", "Made room on the card", "Blocked by a rule", "Routed in code", "Matched similar requests", "Condensed earlier turns", "Fitted a result to the window". Clicking a branch opens what went in and what came back, cut at 1,600 characters per value.

### "How this answer was made"

"How this answer was made" is a closed disclosure on each reply (`turnProcessEl`). Opening it shows the still copy of the live steps, then loads `GET /api/traces/{trace}` and lists: the models used, the count of model calls and tokens in, what happened in order (routing, tools, skills, web search results read and kept, pages filed in the Library, memory used), each tool call with its input and output, each model call, and the work started. A "Memory used" line gives each memory two buttons: **Not here** (`POST /api/beliefs/{id}/not_here`) and **Wrong** (`POST /api/beliefs/{id}/wrong`).

### The plan card: steps, switches and Start

The plan card (`plan.planCard`) appears before an artifact is made. It reads `GET /api/plans/{id}` and shows:

- a heading "Plan · <label>" with the request, and the total expected time of the steps that are on;
- the brief (for example a deck's outline or a journey's persona);
- option pickers the plan offers. The server builds them in `plan.options_for` (`ia_next/plan.py`) and the page only draws what it is sent. A tool gets a picker for each of these arguments that its schema lists with two or more values (`OPTION_LABELS`): Kind (`mode`), Shape (`orientation`), Detail (`density`), Format (`format`), Length (`length`), Layout (`render_mode`), Brand (`brand`), Period (`time_window`) and Order (`sort`). A career document gets Document (`kind`), Work (`mode`) and, for a resume only, Length (`CAREER_OPTIONS`). `_files_option` adds Files (`files_set`) when the engagement holds more than one set of uploads. `_evidence_options` adds Data packs (`pack_choice`), Evidence from (`period`) and Depth (`depth`) for work that rests on evidence;
- **From your memory**: the preferences that apply, each a switch, on unless switched off;
- **In your Library**: pages already held from this period, used only if ticked;
- **YouTube**: videos to choose from, with thumbnail and run time. Only ticked ones are transcribed;
- the steps. A required step says "Required". An optional step has a switch. Each step shows "about N min", measured as the middle value of finished runs on this machine, or "not yet timed".

**Start** calls `POST /api/plans/{id}/start` with `{skip, options}`. **Not now** calls `POST /api/plans/{id}/dismiss`. Changing the period, the pack choice or the research switch asks for a fresh video offer through `POST /api/plans/{id}/videos` after 600 ms. Once started, the same rows show progress, the card reloads every 3 seconds, and the task cards of the work it started appear beneath it. The heading word changes to In progress, Finished, Did not finish or Set aside.

### The task card: a piece of work, live and finished

The task card (`taskCard`, painted by `paintTask`) follows one piece of studio work. It reads `GET /api/tasks/{id}`, and the page polls every unfinished task every 3 seconds.

While running, the card shows the title, a status pill, the cost so far, and the specialist steps from `orchestra.taskFlow()`: Agent "handed off", then each specialist with the model answering, any governed skill it loaded, the time spent so far and "of about N" when a measured expectation exists, and a line with what the step has done so far. A **Stop** button calls `POST /api/tasks/{id}/stop`; the card then says "Stopping after the current step. What it has written so far is kept."

A research report or themes task also shows a live feed (`liveEl`), read every 4 seconds from the task's own files `live.json` or `themes.json` under `/api/engagements/{eid}/files/results/tasks/{task}/`. It lists themes so far, subjects that recur across sources, findings checked so far, and sources read so far. Each row opens a reading panel while the run carries on.

| Status in the data | Pill on the card (`plain.taskState`) |
|---|---|
| `queued` | Waiting to start |
| `running` | Working |
| `stopping` | Stopping |
| `done` | Ready |
| `failed` | Did not finish |
| `stopped` | Stopped |

When finished, the card shows "<kind> ready." and one sentence from `plain.outcome()`, such as "12 findings from 30 sources, every quote checked against its source." Then come the checks, the result, the actions, a rating row, and "What next" suggestions from `plain.nextAfterTask()`.

A failed or stopped card shows one plain sentence from `plain.failure()` (for example "This report did not finish. The source search took too long to answer.") and **Try again**, which calls `POST /api/tasks/{id}/retry`. That either starts a new task with the same budget or returns an approval card.

### Checks, the scorecard and the verdict Good or Needs work

Checks appear on a finished card in two places.

For a research report or a document, `checksEl` reads `GET /api/tasks/{id}/verification` and shows one of three labels from `plain.checkLevel()`: **Checks passed** (score at least 0.85 and nothing open), **Needs your review** (score under 0.6), or **Points to review** (anything between). **See every check** lists each one in plain words, open points first. If a figure is flagged, **Fix these points** calls `POST /api/tasks/{id}/repair`, and a repair that was made can be reversed with **Undo** (`POST /api/tasks/{id}/repair/undo`).

For every kind, `paintReview` adds the scorecard computed in code a moment after the work finishes. Its summary reads "All N checks passed", "N of M checks passed; K to look at", "Needs review: N checks failed" or "Not checked: no automatic check applies to this kind of work". A failed hard check adds a **Needs review** pill.

Next to the scorecard is **Your verdict**. **Good** sends `POST /api/tasks/{id}/feedback` with `{verdict: "accept"}`. **Needs work** asks "What is wrong with it?" and sends `{verdict: "reject", text}`. A rejection, with the scorecard, becomes a failure case the improvement loop learns from.

Lower on the card, "Was this useful?" offers **Useful** and **Not right** with an optional reason. It sends `POST /api/tasks/{id}/label` with `{label: "approved" | "rejected", reason}` and is remembered in the browser so it is asked once.

### Downloads and other actions on a finished card

Downloads are built by `actionsEl`. Every finished kind in `EXPORT_KINDS` has three buttons: **Image**, **PDF** and **PowerPoint**, each calling `GET /api/tasks/{id}/export/{png|pdf|pptx}`. The button reads "Preparing" until the file arrives.

| Kind | Extra actions |
|---|---|
| Deck | **Switch to Northeastern brand** or back to NXT Humans: `POST /api/tasks/{id}/rebrand`. Same slides, no model call. |
| Reddit listening | **Download posts (CSV)**: `GET /api/tasks/{id}/posts.csv`. |
| Data table | **Download CSV** (`datatable.csv` from the task folder). |
| Video transcript | **Use in my next message**, and the transcript as TXT, Markdown, SRT and VTT. |
| Career document | Word, PDF, Markdown, Text. A resume adds JSON Resume, LaTeX and rendercv. |
| Audio overview | **Make the audio** (`POST /api/tasks/{id}/audio`), then a player, **Download the audio**, and **Video overview** (`/api/tasks/{id}/video`). |
| Document (artifact) | **Download the HTML**: `GET /api/tasks/{id}/artifact/download`. |
| Most kinds | **Open in a new tab**: `GET /api/tasks/{id}/view`. |

A finished resume also has a "Review and edit" strip with three tabs: **Advice**, **Changes to approve** (each change is Keep mine or Use the change, then **Make Word and PDF**, `POST /api/tasks/{id}/career-changes`), and **Edit fields** (`PUT /api/tasks/{id}/career-fields`). A mind map has an "Explore the map" tree under its picture, read from `GET /api/tasks/{id}/mindmap`, with Open all, Close all, zoom, and **Ask about this** on every node.

### "How this was made" on a task card

"How this was made" is a closed disclosure at the foot of every task card (`processEl`). Opening it loads `GET /api/tasks/{id}/process` and shows: the models, the count of model calls and tokens; each stage with its specialist, model, time and the model calls inside it; for research, the sources kept by kind, the period, the web searches, the data packs and how they were reached, Reddit and YouTube counts, and the publishers; the skills used; decisions recorded; and the person's own choices. Inside it sit **Where the time went** (`GET /api/tasks/{id}/timeline`) and **Details**, the raw step list with the task id.

### Approval cards

An approval card (`approvalCard`) asks before work that costs money, sends something out, repeats, or changes memory. Its words come from `plain.approvalText()`. It has **Approve** and **Decline**, which call `POST /api/approvals/{id}` with `{approve: true | false}`. The outcome replaces the buttons: "Approved. The work has started." or "Declined. Nothing was done." After approving a video, the page checks `GET /api/approvals/{id}/video` and the engagement's media every 5 seconds for up to an hour, then adds the clip to the conversation. The chip in the top bar ("N approvals waiting") opens all pending approvals from `GET /api/approvals`.

### Memory cards, the profile card and the ledger

A memory card (`memoryCard`) appears when the agent kept or noticed something about the person.

- **Kept in memory** shows the claim in the person's words, a row of choices for where it applies (everything, the engagement, its client, a kind of work), and **Forget**. Changing the place calls `POST /api/beliefs/{id}/scope`. Forget calls `POST /api/beliefs/{id}/forget`.
- **Noticed** shows something the agent inferred. Nothing inferred is used before a yes. Picking a place calls `POST /api/beliefs/{id}/accept`. **No** calls `POST /api/beliefs/{id}/decline`.

"Get to know me" brings a profile card with short questions and **Keep these** (`POST /api/profile`). "What do you remember about me?" brings the ledger, the same card the Memory panel shows.

### Schedule cards

A schedule card (`scheduleCard`) appears when a schedule was made in plain words. It shows the kind, the title, when it runs and the next run, with **Scheduled work** (opens the panel) and **Turn it off** (`POST /api/schedules/{id}/pause`).

## The right-hand panel (the sheet) and the full view of a piece of work

The sheet is the single right-hand panel every screen opens in (`openSheet`). It has a title, an optional subtitle, action buttons and a body. Escape, the cross, or a click outside closes it. Tab stays inside it while it is open. It comes in four widths: default, `work` (820 px), `wide` (1,180 px) and `library` (1,440 px).

**Open** on any card calls `openTask()`, which shows the same task card in the wide sheet with `full: true`. A report then shows in full with a contents list built from its headings, instead of its first 26 lines. A findings list shows every finding instead of three. Citations such as `[S3]` in a report are buttons. Clicking one opens that source (`studio.openCitation`, `GET /api/engagements/{id}/passage?source=S3`) with its verified quotes, and **Show the passage** loads the exact passage with the quote marked.

### Reading a source, a subject or a theme while work runs

Reading panels open from the live feed and from findings. A source opens in full from `GET /api/engagements/{id}/reading?source=`. A subject lists the sentences that mention it from `GET /api/engagements/{id}/mentions?subject=`. Each panel has an ask box that posts to `POST /api/engagements/{id}/ask` with `{question, source_ids, subject}`. The answer appears in the panel, and the running work is not interrupted.

## The engagement panel: Work, Chats and Files

The engagement panel (`openEngagement`) opens from a sidebar row. Its actions are **Settings**, **Hide from the list** (`POST /api/engagements/{id}/hidden`, with Undo in the toast) and **Stop focusing**. "Everything" has only Work and Chats.

**Work** shows a card for each task and each image or video. A card has a preview, the title, a status pill, **Open**, and a small menu with **Rename** (`PATCH /api/tasks/{id}` with `{title}`) and **Delete** (`DELETE /api/tasks/{id}`, with Undo). Running work cannot be deleted until stopped. **Recently deleted** at the foot lists deleted work with **Restore** (`POST /api/tasks/{id}/restore`) and **Delete for good**, which needs a second click and calls `DELETE /api/tasks/{id}?forever=true`.

**Chats** lists the conversations that worked in the engagement, from `GET /api/conversations`. One click reopens a chat (`GET /api/conversations/{id}`).

**Files** is drawn by `web/studio.js` from `GET /api/engagements/{id}/sources`. Each source has a tick box. Sources switched off are left out of answers and outputs; the switches are kept in this browser, and the server checks every id it receives. **All on** and **All off** set them together. Opening a row shows its origin (Your file, Data pack, Named publication, Second brain, Web, Library, Reddit), any pictures, its guide (a summary, key topics and questions that send themselves when clicked), **Quotes and passages** and **Open the original**. **Write a guide for this source** calls `POST /api/engagements/{id}/sources/{source}/guide`. Reddit listening shows as one grouped row. **Add files** and the **Data packs** button sit above the list.

## The five sidebar panels: Updates, Library, Memory, Schedules, Spend

The five sidebar panels open through `openPanel(name)`.

### Updates

Updates shows what changed since the person last looked, from `GET /api/digest` and the events since then. It has at most four rows: N finished, N did not finish, N approvals waiting, N schedules paused, N notes to review. The sidebar badge shows the number of rows. **Mark as read** calls `POST /api/digest/seen`.

### Library

The Library (`openLibrary`) searches every source the system has collected, across all engagements.

| Control | What it does | Route |
|---|---|---|
| Search box | Searches 120 ms after typing stops. | `GET /api/library/search` |
| Filter menus | Kind, Collection, Period, Data pack, Project, Engagement, Publisher. Shown when they have values. | same route, as query fields |
| A result row | Opens the source beside the results, with the searched words marked. A video transcript's time marks open the video at that moment. | `GET /api/library/item/{id}` |
| Tick boxes, **Select all**, **Select all N matching** | Pick sources. "All matching" is capped at 1,000. | `GET /api/library/ids` |
| **Add to <engagement>** | Adds picked sources to the focused engagement, 100 at a time. | `POST /api/library/add` |
| **Download** (picked) | One zip with a Markdown file per source and a list. | `POST /api/library/download` |
| **Download** (one source) | Text, Markdown, Word or PDF. | `GET /api/library/item/{id}/download/{fmt}` |
| **System guide** row | A switch for answering questions about the system from its own guide, **Show**, **Open** and **Download all**. | `GET` and `POST /api/system-guide`, `GET /api/system-guide/download` |

Results start at 60 and grow by 60 with **Show more**, up to 200.

### Memory

Memory ("What I remember", `paintMemory`) has four tabs.

- **Remembered**: the ledger from `GET /api/memory/ledger`. It holds the Personalization setting (Personal, Light, Off, through `POST /api/personalization`), the same setting for the focused engagement, "You told me", "Noticed, waiting on your yes", "May be out of date", "From your workspace", and a blind comparison of two answers with and without memory (`POST /api/personalization/compare`). Below it: **Add something** (`POST /api/beliefs`), how long a noticed suggestion waits (30 days, 90 days, Until I answer, `POST /api/memory/retention`), **Export my memory** (`GET /api/memory/export`) and **Import** (`POST /api/memory/import`).
- **Notes**: notes for the engagement, for the conversation, and about the person's work, from `GET /api/memory`, each with **Forget**.
- **Voice**: how the person writes for one audience. **Read my voice** (`POST /api/voice`), **Use this voice**, **Try it blind**, **Retire**.
- **History**: what changed (`GET /api/beliefs-history`) and memory file versions with **Restore** (`POST /api/memory/rollback`).

### Schedules

Scheduled work (`paintSchedules`) reads `GET /api/schedules` and `GET /api/schedules/resources`. At the top a strip says "Clear: a scheduled run could start now" or "A scheduled run would wait: <reason>", with the GPU, CPU, loaded models, sleep window and keep-awake readings. It refreshes every 15 seconds. Each schedule has **Run now**, **Pause** or **Resume**, **Delete** (two clicks) through `POST /api/schedules/{id}/{action}`, and a **History** of runs. **New schedule** offers four kinds (Research a subject, Refresh an engagement, Reddit listening, Reminder) and six frequencies (Once, Every day, Weekdays, Weekly, Monthly, Every few hours), and posts to `POST /api/schedules`. **Settings** saves through `POST /api/schedules/settings`. **Learning on its own** lists lessons and instruction changes with Turn off, Roll back and Stop.

### Spend

Spend (`paintSpend`) reads `GET /api/spend` and shows Today and Last 7 days with the count of model calls, and a bar per model for the week.

## Toasts and notices

A toast is the small message at the bottom of the page (`toast`). It stays 4.2 seconds, or 7 seconds when it carries an action button such as Undo or Open. Only one shows at a time.

The page raises a toast when work finishes ("Report ready: <title>") or fails, when a transcript is ready, when a setting is saved, and when an action cannot be done. A finished scheduled run arrives as a `schedule_notice` event: the page shows a toast with **Open**, and a browser notification when the person allowed it, the tab is not visible, and quiet hours do not hold it.

## How to ask for each kind of work

A request can be plain words, a hashtag, or both. On the server, `router.route()` reads the message by rules before any model sees it. A hashtag in `HASHTAG_TOOLS` picks the tool directly. For a document, `HASHTAG_KINDS` picks which document. Without a hashtag, a request that opens with a making verb (build, make, create, draft, write, draw, map and others) and names an output in plain words is placed by the `NAMED` list. After the model chooses, `NAMED_OUTPUTS` checks that a named output was not planned as a research report. A request the rules cannot place is left to the model. In every case the person still gets a plan card first.

| To get | Hashtags (`HASHTAG_TOOLS`) | Tool | Example request |
|---|---|---|---|
| A researched report | `#report` `#research` | `start_research_report` | Write a researched, cited report on [topic] for [audience] |
| Reddit listening | `#reddit` `#social` | `start_social_analysis` | What are people on r/[subreddit] saying about [topic]? |
| A transcript | `#transcribe` `#transcript` `#transcription`, or any video or recording link | `transcribe_video` | Transcribe https://youtu.be/... |
| A slide deck | `#slides` `#deck` | `start_deck` | Make a detailed slide deck in the NXT brand from this engagement for [audience] |
| A journey map | `#journey` | `start_journey_map` | Map the journey of [persona] from this engagement |
| Themes | `#themes` | `start_themes` | Find the themes in this engagement #themes |
| A mind map, diagram or infographic | `#mindmap` `#diagram` `#infographic` | `start_diagram` | Draw a mind map of [subject] from this engagement #mindmap |
| A data table | `#datatable` `#table` | `start_datatable` | Build a table of the [things] named in this engagement, with [attributes] #datatable |
| An audio overview | `#audio` `#podcast` | `start_audio_overview` | Make a short audio overview of this engagement #audio |
| A prototype | `#proto` `#prototype` | `start_prototype` | Build a clickable prototype of [product] for [audience] |
| A resume, cover letter or portfolio | `#resume` `#cv` `#coverletter` `#cover-letter` `#portfolio` | `start_career_doc` | Tailor my resume to this job: [paste the posting] #resume |
| A document | see the next table | `start_artifact` | Write a product requirements document for [product] from this engagement #prd |

### Document hashtags and the kind each one makes

Document hashtags all go to `start_artifact`. `HASHTAG_KINDS` turns the hashtag into the kind.

| Hashtag | Kind |
|---|---|
| `#prd` | prd |
| `#roadmap` | roadmap |
| `#strategy` | strategy |
| `#brief` | brief |
| `#personas`, `#persona` | personas |
| `#blueprint` | blueprint |
| `#competitive` | competitive |
| `#gap` | gap |
| `#arch`, `#architecture` | arch |
| `#org` | org |
| `#audit` | tech-audit |
| `#whitepaper` | whitepaper |
| `#explainer` | explainer |
| `#recs`, `#recommendations` | recommendations |
| `#case-study` | case-study |
| `#quiz` | quiz |
| `#faq` | faq |
| `#flashcards` | flashcards |
| `#studyguide` | studyguide |
| `#chronology`, `#timeline` | chronology |

Three chips in the page's Documents list use hashtags that `HASHTAG_TOOLS` does not hold. `#tech-audit` is still placed by rule, because the chip's sentence says "technology audit" and `KIND_WORDS` matches those words. `#heuristic-ux` and `#research-plan` match no rule in `router.route()`, so the model chooses the tool for them. No code in `agent.py` handles these two: `router.hashtag_tool` returns nothing for them, so the `hashtag_called` stop check, which tells the model once when a hashtag's tool was not called, does not apply. What guides the model is the `start_artifact` tool itself. Its `kind` argument lists `heuristic-ux` and `research-plan` (`artifacts.py`), and its description maps "#heuristic or UX review" to `heuristic-ux` and "research plan" to `research-plan`. The chip's sentence also carries the plain words ("heuristic UX review", "research plan") from `catalog.js`. When the model calls `start_artifact`, the plan card follows as for any document. When it does not, nothing in code corrects it. The **Report** chip writes `#report`, which `HASHTAG_TOOLS` sends to the research report writer, not to the document builder.

### Plain words that name an output

Plain words work without a hashtag when the request opens with a making verb. `router.NAMED` tries them in this order: journey map, mind map, infographic, deck or slides or presentation, prototype, podcast or audio overview, data table, themes, transcribe. Next, `KIND_WORDS` names a document: gap analysis, competitive analysis, personas, architecture, technology audit, roadmap, service blueprint, product requirements, executive brief, recommendations, case study, white paper, explainer, study guide, flash cards, quiz, FAQ, chronology, strategy. A request that asks for a "report" and names none of these goes to the research report. A request that names two or more outputs is split by `router.split()` into one plan card per output.

`NAMED_OUTPUTS` is the list checked after a model's choice: prototype, deck or slides or presentation, mind map or infographic or diagram, journey map, podcast or audio overview, quiz or flashcards or study guide or FAQ ("a study page"), data table or comparison table, and one-pager, memo, PRD, case study, gap analysis, roadmap or personas ("a document").

### Requests that need no hashtag

| To do | Say |
|---|---|
| Analyze uploads | Analyze the uploaded files in this engagement |
| Get an image | Make a cover image of [scene] |
| Get a video clip (asks for approval) | Make a 6-second clip of [scene] |
| Schedule work | Refresh my latest research every Monday and tell me what changed |
| Save a memory | Remember that [something about you or your work] |
| See memory | What do you remember about me? |
| Email a result (asks for approval) | Email [the finished work] to [address] |
| Answer from the web | Switch **Web search** on, or say "search the web" |
| Use another brand | Name it: "in the Northeastern brand" or "in the DECIEM brand". `router.brand_asked()` uses a brand other than the house one only when the person's words name it. |

A good request names four things, as the **How to ask** panel shows: what you want, about what, for whom, and from which data. Example: "Make a slide deck on how regional banks use AI chatbots for the chief operating officer from my uploads and the Financial Services data pack".

## How the page stays up to date

The page has no push channel. It polls.

| Timer | Interval | What it reads |
|---|---|---|
| `refreshAll` | 15 s | `GET /api/tasks`, `/api/engagements`, `/api/approvals`, `/api/spend`, `/api/digest`, then new events |
| `pollTasks` | 3 s | `GET /api/tasks/{id}` for each unfinished task and each visible card |
| `pollEvents` while a message is being answered | 700 ms | `GET /api/events?after=` |
| `showLiveText` while a message is being answered | 700 ms | `GET /api/conversations/{id}/live` |
| Plan card while running or finding videos | 3 s | `GET /api/plans/{id}` |
| Live feed on a running report or themes card | 4 s | `live.json` or `themes.json` in the task folder |
| Files tab while a guide is being read | 4 s (8 s after an error) | `GET /api/engagements/{id}/sources` |
| Scheduled work strip while open | 15 s | `GET /api/schedules/resources` |
| `refreshHealth` | 60 s | `GET /health/deep` |
| `tickClocks` | 1 s | nothing: it advances the elapsed-time counters on screen |

On start, `init()` reads `GET /api/seats` for the approval limit, tells the server this computer's time zone (`POST /api/schedules/settings` with `{tz}`), and redraws the saved conversation.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `S.threshold` | 3 USD by default | `GET /api/seats` (`config.TASK_SPEND_APPROVAL_USD`, env `IA_NEXT_TASK_SPEND_APPROVAL_USD`) | The limit quoted on approval cards. |
| `CHECK_STRONG` | 0.85 | `web/plain.js` | Score needed, with nothing open, for "Checks passed". |
| `CHECK_WEAK` | 0.6 | `web/plain.js` | Below this the label is "Needs your review". |
| Saved conversation length | 60 items | `saveConversation` | How much of a chat is kept in the browser and on the server. |
| Server save delay | 1.2 s | `saveConversation` | Wait before `PUT .../items`. |
| Notes for the agent | 8 notes, 300 characters each | `noteForAgent` | What rides with the next message. |
| Toast time | 4.2 s, or 7 s with an action | `toast` | How long a toast stays. |
| `SLOT` | `[...]` of 1 to 48 characters | `web/app.js` | What counts as a slot in a template. |
| Coaching minimum | 8 characters | `catalog.coach` | When the coaching line starts. |
| Upload limit | 25 MB for documents, text and audio read at upload | `uploadOne` | Larger audio becomes a transcription task. |
| `MAX_VIDEO_BYTES` | 4 GB | `web/app.js` | Largest recording that can be transcribed. |
| Report preview | 26 lines | `resultEl` | What a card shows before **Read the full report**. |
| Findings preview | 3 | `resultEl` | Findings shown before **See all N findings**. |
| Recent work | 4 cards | `updateRecent` | Cards on the home page. |
| Updates rows | 4 | `digestRows` | Most rows in Updates. |
| Library page size | 60, up to 200 | `openLibrary` | Results shown. |
| Library add batch | 100 | `addTo` | Sources sent per request. |
| Library "all matching" cap | 1,000 | `paintSelAll` | Most sources one pick can hold. |
| Video wait | 5 s steps, up to 60 minutes | `awaitNewVideo` | How long an approved clip is followed. |
| `ZOOMS` | 0.8, 0.9, 1, 1.15, 1.3 | `web/mindtree.js` | Mind map zoom steps. |
| `SYNC_S` | 4.8 s | `web/orchestra.js` | The shared period of the step animations. |

What the browser keeps for one viewer (localStorage, prefix `ianext.`): `conv` (the conversation), `focus` (the focused engagement), `packs:<engagement>` (chosen packs), `web` (the Web search switch), `rated` (tasks already rated), `notes`, `showHidden`, `memtab`. Sources switched off are kept under `ia-next:sources-off:<engagement>`.

## API routes

These are the routes the page calls, checked against `ia_next/app.py`.

| Method and path | What it does for the page |
|---|---|
| `POST /api/conversations` | Starts a conversation. |
| `GET /api/conversations`, `GET /api/conversations/{id}` | Lists chats; reopens one. |
| `PUT /api/conversations/{id}/items` | Saves the conversation's items. |
| `POST /api/conversations/{id}/messages` | Sends a message and returns the reply with its tool trace. |
| `GET /api/conversations/{id}/live` | The reply text as it is being written. |
| `GET /api/events?after=` | New events, up to 200 per page. |
| `GET /api/engagements`, `POST /api/engagements` | Lists and creates engagements. |
| `GET` and `POST /api/engagements/{id}/settings` | Reads and saves settings. |
| `POST /api/engagements/bulk`, `/merge`, `/{id}/unmerge`, `/{id}/rename`, `/{id}/hidden` | Manage engagements. |
| `GET /api/engagements/{id}/sources`, `POST .../sources/{sid}/guide` | The Files tab; write a source guide. |
| `GET /api/engagements/{id}/passage`, `/reading`, `/mentions`, `POST .../ask` | Citation and reading panels. |
| `GET /api/engagements/{id}/files/{path}`, `GET .../media` | Task files, images and videos. |
| `POST /api/engagements/{id}/uploads`, `POST .../uploads/new-engagement` | Upload; move files to a new engagement. |
| `GET /api/files`, `POST /api/engagements/{id}/files/use`, `POST .../files/{sid}/remove` | Your files. |
| `GET /api/packs` | The data packs. |
| `GET /api/plans/{id}`, `POST .../start`, `/videos`, `/dismiss` | The plan card. |
| `GET /api/tasks`, `GET /api/tasks/{id}`, `PATCH`, `DELETE`, `POST .../restore` | List, follow, rename, delete and restore work. |
| `GET /api/tasks/{id}/report`, `/view`, `/mindmap`, `/verification`, `/process`, `/timeline` | Results, checks and how it was made. |
| `POST /api/tasks/{id}/stop`, `/retry`, `/rebrand`, `/audio`, `/repair`, `/repair/undo` | Actions on work. |
| `POST /api/tasks/{id}/feedback`, `POST /api/tasks/{id}/label` | The verdict; the rating. |
| `GET /api/tasks/{id}/export/{fmt}`, `/posts.csv`, `/artifact/download`, `/video` | Downloads. |
| `GET` and `PUT /api/tasks/{id}/career-fields`, `GET` and `POST .../career-changes`, `GET .../career-jobs` | Career documents. |
| `GET /api/approvals`, `POST /api/approvals/{id}`, `GET /api/approvals/{id}/video` | Approvals. |
| `GET /api/traces/{trace}` | How a chat answer was made. |
| `GET /api/digest`, `POST /api/digest/seen` | Updates. |
| `GET /api/library/search`, `/ids`, `/item/{id}`, `/item/{id}/download/{fmt}`, `POST /api/library/add`, `/download` | The Library. |
| `GET` and `POST /api/system-guide`, `GET /api/system-guide/download` | The system guide switch and download. |
| `GET /api/memory`, `/memory/ledger`, `/memory/export`, `/memory/versions`, `POST /api/memory/import`, `/forget`, `/retention`, `/rollback`, notes keep and delete | Memory. |
| `POST /api/beliefs`, `POST /api/beliefs/{id}/scope`, `/accept`, `/decline`, `/edit`, `/forget`, `/keep`, `/not_here`, `/wrong`, `GET /api/beliefs-history` | Things remembered. |
| `POST /api/personalization`, `/personalization/compare`, `/personalization/pairs/{id}`, `POST /api/profile`, `GET` and `POST /api/voice` and its `approve`, `retire`, `compare` | Personalization, profile and voice. |
| `GET` and `POST /api/schedules`, `/schedules/settings`, `GET /api/schedules/resources`, `/notices`, `/idle`, `/{id}`, `POST /api/schedules/{id}/{action}` | Scheduled work. |
| `GET /api/lessons`, `POST /api/lessons/{rule}/{kind}/{on|off}`, `GET /api/skills/changes`, `POST /api/skills/versions/{id}/rollback`, `/stop` | Learning on its own. |
| `GET /api/spend`, `GET /api/seats`, `GET /health/deep`, `GET /api/harness` | Spend, the approval limit, service health. |

## Known limits and failure handling

- **No push updates.** The page polls. A finished task can take up to 3 seconds to show, and lists up to 15 seconds.
- **One answer at a time.** `send()` returns at once while `S.busy` is true, and the Send button is disabled. Studio work keeps running and its cards keep updating.
- **Service unreachable.** A failed message shows "I could not reach the IA Next service. Check that it is running, then try again." with **Try again**. Attached files go back to the message box.
- **A task that no longer exists.** A 404 from `GET /api/tasks/{id}` replaces the card with "This work is no longer available."
- **Upload errors** are worded by `uploadErr`: 413 over 25 MB, 415 unsupported type, 422 no readable text (the server's own reason is shown when it gives one), 502 could not be transcribed, 503 reading this kind of file needs the document service running.
- **Data packs unavailable.** The picker says the pack service is not running; research still searches the web. Engagement settings keep the saved choice.
- **Browser storage blocked.** Every read and write of localStorage is wrapped, so the page still works for the visit; choices are not remembered.
- **Dictation** depends on the browser. Without speech recognition the microphone button stays hidden.
- **Switched-off sources and pack choices are per browser.** Another browser starts with all sources on. Packs are also saved to the engagement's settings when one is focused, and a new browser starts from those.
- **Three document chips** (`#heuristic-ux`, `#research-plan`, and `#tech-audit` as a hashtag) have no entry in `HASHTAG_TOOLS`. See "Document hashtags" above for how each is placed.
- **A diagram that will not draw.** A Mermaid block in a reply that fails shows its source instead of an empty frame.
- **Renaming an engagement from its panel** uses the browser's own prompt dialog, as does the "Needs work" reason.

## Questions this chapter answers

**What are the buttons in the message box?** The engagement picker, Make, Files, Data packs, Web search, a microphone where the browser supports dictation, and Send.

**How do I choose which engagement my request goes to?** Click the first button in the message box and pick one, or click an engagement in the sidebar. The choice is called the focus and every message carries it.

**What does "Data packs: Auto" mean?** No pack is chosen, so the system picks packs from the question. Tick packs in the picker to search every source in those packs.

**What does the Web search button do?** While on, each message is sent with `web: true` and questions are answered from live web results. It stays on in this browser until switched off.

**Is there a depth button?** No. Depth (Fast or Deep) is set in an engagement's settings, chosen on a plan card when the plan offers it, or named in the request.

**Why did I get a plan card and no result?** Every artifact starts as a plan. Nothing runs until you press Start. Not now sets the plan aside.

**Can I switch off a step in a plan?** Yes, any step that is not marked Required has a switch. The total time on the card changes with it.

**How do I see which model did the work?** Open "How this was made" on a task card, or "How this answer was made" on a reply. Running steps also show the model's short name.

**What do Checks passed, Points to review and Needs your review mean?** They are set by the reviewer's score and the open points: at least 0.85 with nothing open, between, and under 0.6.

**What is the difference between Good / Needs work and Useful / Not right?** Good and Needs work is the verdict sent to `/feedback`, and a Needs work reason becomes a failure case the system learns from. Useful and Not right is a rating sent to `/label`.

**How do I download a deck as PowerPoint?** Open the finished card and press PowerPoint in the Download group. Every finished kind also offers Image and PDF.

**How do I stop work that is running?** Press Stop on its card. It stops after the current step and keeps what it has written.

**How do I retry failed work?** Press Try again on the failed card. It starts the same task with the same budget, or asks for approval first.

**Where are my old chats?** In an engagement's panel under Chats, or under Everything in the sidebar. One click reopens a chat.

**How do I leave a source out of an answer?** Open the engagement, go to Files, and untick the source. Sources switched off are left out of answers and outputs.

**How do I attach a file I uploaded before?** Press Files, tick it in Your files, and press Attach to my next message. It is copied into the focused engagement if it came from another one.

**What file types can I upload?** Text and subtitles, PDF, Word, PowerPoint, Excel, JSON, XML, images, audio and video. Files read at upload can be 25 MB; recordings to transcribe can be 4 GB.

**Which hashtag makes which thing?** `#slides` or `#deck` a deck, `#journey` a journey map, `#themes` themes, `#mindmap` `#diagram` `#infographic` a picture, `#datatable` a table, `#audio` `#podcast` an audio overview, `#proto` a prototype, `#report` a research report, `#resume` `#coverletter` `#portfolio` a career document, and document hashtags such as `#prd`, `#roadmap`, `#personas`, `#gap`, `#quiz`.

**Do I have to use hashtags?** No. A request that opens with a making verb and names the output in plain words is routed by rule too, for example "Build a clickable prototype of a booking app for nurses".

**What happens if I ask for several things at once?** The server splits the request and the reply carries one plan card per output.

**How do I see what the system remembers about me?** Open Memory in the sidebar, or ask "What do you remember about me?". Each memory can be moved to a narrower place, edited or forgotten.

**How do I schedule research?** Ask in plain words ("every Monday at 2am research ... while I sleep") or open Schedules and fill in New schedule.

**Why does the page say "no cost"?** Every model runs on this computer, so a zero cost is printed as "no cost".

**What does the number next to Updates mean?** The count of rows in Updates: finished work, failed work, approvals waiting, paused schedules and notes to review since you last pressed Mark as read.
