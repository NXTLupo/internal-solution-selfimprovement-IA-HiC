# Small talk that knows you: memory and personalization plan (29 Nov 2026, revised)

Owner, 29 Nov: "come up with 10 dynamic, low-latency, innovative, expressive, and useful response approaches, for
simple conversation like the attached. Focus on untapped potential in stored memory and personalization, setting it,
customizing it, and managing it", informed by `.claude/research/new research/Research Local AI Memory.pdf` and the
papers it cites. Lenses: marketer, enterprise product owner, creative director, CMO, UX designer, AI engineer.
Method: verbalized sampling (two rounds) and reinforcement inference (an anchored second pass).

Owner's review of the first version: "Do all 10, but for the 'top stories from today' do NOT change the tool call. Web
search was the right thing to do, change the display to make the experience of those stories more engaging, visual,
and with the media accompanying them. Also, is your plan implementing more personalization AS I INSTRUCTED ... It seems
like you are skipping it." He was right: the first second pass leaned on one study's warning about force-fitted memory
and cut personalization back. This version is personalization-first; restraint applies only where the evidence shows
harm (memory that does not fit the message, guesses about mood or schedule).

Everything runs on this machine's open-weight models only: Qwen 3.8 27B and qwen3-embedding 0.6B in Ollama, with
SQLite. No paid model and no HiC call is involved.

## What the screenshots show, and why

| Turn | What happened | Cause (file:line) |
|---|---|---|
| "how are you?" | The reply printed twice with a literal `</think>` between; 18 s; 13,640 tokens in | Nothing strips think tags. With `think: false` the model still drafts; its template opened `<think>` so Ollama does not split it (providers.py:507-518, 669-672). Stored in history and replayed (agent.py:2146) |
| "whats going on today?" | A web search for top stories, shown as text; 3 model calls, the last (1 minute) thrown away | Web search is the right call (owner). The third call writes a reply that `web_answers_are_codes` discards (agent.py:1971-1980). The display shows no story pictures or video |
| "What do you remember about me?" | "My memory is empty" | USER.md and MEMORY.md are empty; inferred notes almost never promote (memory.py:453-515); engagements, episodes and notes are not "memory" to the model |
| Every small-talk turn | 13 to 15 thousand tokens in | 34 tool definitions on every turn (agent.py:186-192); repeated context stored in history and resent |

## What the research says (ten papers, read in full)

Two of the PDF's links point to lookalike domains (`arcxiv.org`, `arxiv.cnoctave.top`); those papers were read from
arxiv.org instead.

| Paper | What it adds to personalization here |
|---|---|
| Leto, 2611.33005 | "Replay" between conversations composes "the standing context that the next conversation starts with": a profile rewritten from current facts, open tasks, session summaries, "placed in every item". A utility score from confirmations and corrections decides what is served |
| HabitusMem, 2611.25855 | Beliefs about the person: `claim | evidence | scope | status`, scope "always" or situational (a client, a deliverable), status active, superseded or retracted; the writer keeps "only the claims that bear on the request" |
| Pulse, 2611.00988 | Streaming personalization: a memory agent watches the work and "Supplements" a preference at the moment it becomes relevant. User memory and project memory apart; an explicit request beats a habit; candidates committed when the conversation closes |
| The PDF itself | Retrieve preferences "when the decision is being made": at the brief, at asset selection, at final QA. Treat writing style as its own experiment with three approved passages per audience |
| LoRA hypernetworks, 2609.24979 | Durable persona and style personalization from about eight of the person's own accepted outputs; one profile per audience (formal with clients, informal with friends). Locally: a style header, not an adapter |
| HiVe-Mem, 2611.12872 | Anchors (people, clients, projects, topics) link related memories that share no words: "the Northeastern thing" finds the right work |
| SAG-Mem, 2611.33124 | Raw turns kept and searchable with no model at write time; corrections appended with dates; relative dates rendered at read time |
| MemShift, 2611.02338 | Tested on our exact models. Memories keyed to their sources so a change is detected and repaired; personal categories ("my important clients") computed by rules, not re-guessed |
| Memory-Aware Reward Modeling, 2610.31272 | People preferred memory when it was RELEVANT (+0.386) and proportionate (+0.323); force-fitted memory and unwarranted assumptions lost (-0.201). Model judges over-reward memory, so the person judges |
| Composing distilled policies, 2611.30230; DPPM, 2610.11776 | Write memory in the background, test writing and recall together; keep an evidence log plus a current state |

## Round 1 (verbalized sampling, full distribution)

| # | Approach | Probability |
|---|---|---|
| A1 | A fast lane: greetings answered without tools | 0.35 |
| A2 | "What do you remember about me?" answered from everything stored | 0.25 |
| A3 | "What's going on?" answered as a workspace status | 0.20 |
| A4 | "Remember that ..." plus editing in the Memory panel | 0.18 |
| A5 | Greet the person by name and mention their latest work | 0.15 |

## Round 2 (deep tail, each under 0.05, distinct from round 1)

| # | Approach | Probability |
|---|---|---|
| B1 | Standing context compiled while idle (Leto replay) | 0.04 |
| B2 | Beliefs with scope you can correct in conversation (HabitusMem) | 0.04 |
| B3 | Receipts: a reply names the memory it used (Leto utility) | 0.03 |
| B4 | A personalization setting with blind side-by-side checks (reward study) | 0.03 |
| B5 | Memory that notices its source changed (MemShift) | 0.02 |
| B6 | Personal categories computed by rules ("today", "my clients") (MemShift) | 0.03 |
| B7 | Noticed preferences offered at the end of a conversation (Pulse) | 0.04 |
| B8 | Preferences applied at the moment work is made (Pulse, the PDF) | 0.05 |
| B9 | People, clients and projects as anchors, so references resolve (HiVe-Mem) | 0.02 |
| B10 | A writing style per audience from approved passages (hypernetwork paper) | 0.02 |

## The anchored second pass, redone after the owner's review

| Signal | Applies to | Outcome |
|---|---|---|
| Owner: personalization was being skipped | A5, B8, B9, B10 | RESTORED and expanded: personal greetings (1), preferences at decision points (6), anchors inside beliefs (4), style per audience (7) |
| Owner: web search for today's stories was right | A3 | KEPT the tool call; the work moves to the display: visual story cards with media, ordered for the person (3) |
| Evidence: force-fitted memory and mood guesses lose | all | KEPT as a guard inside each approach, not as a separate approach |
| Overlap | A4, B2, B3 | MERGED into the ledger and receipts (8) and the studio (10) |
| Bugs are prerequisites | think tags, discarded third call, extra check call | MOVED to Foundation fixes |

## The 10 approaches (personalization-first)

Lenses: M marketer, P product owner, C creative director, X CMO, U UX designer, E AI engineer.

1. **Personal small talk in about a second.** "how are you?" answers warmly, by name once the person has given it,
   with the one thing that matters to them right now ("Your journey map finished an hour ago; want the deck version?")
   and a next-step chip shaped by what they usually do next. No tool list, no web detour: code recognizes small talk
   and answers from the standing context on a short prompt. Research: Leto, Pulse. Lenses: U, M, E.
2. **The personal standing brief.** While the machine is idle, replay composes the person's context: who they are as
   they described it, their clients and engagements, what is running, what finished since they were last here, what
   changed in their packs, what waits on them, what they usually ask for at this time. It feeds greetings, suggestions
   and every reply. Personal categories (my clients, due today, finished since yesterday) are computed by rules over the
   stores, never guessed. Research: Leto, MemShift, SAG-Mem dates. Lenses: X, P, U.
3. **Today's stories, made visual and made personal.** "What's going on today?" still runs the web search. The answer
   becomes story cards: picture or video, headline, outlet, time, one-line why; a "For you" row first with stories that
   touch the person's engagements, clients and packs, then the day's top stories; one line from their own workspace.
   Research: Pulse (relevance at the moment), Leto (profile). Lenses: C, M, X, U.
4. **Beliefs with scope, anchored to people, clients and projects.** Memory becomes rows: claim, evidence (source id
   and quote), told or inferred, scope (you, a client, an engagement, a kind of document), status (active, superseded,
   retracted), what it supersedes, usefulness. People, clients and projects are anchors, so "the Northeastern thing" or
   "Jordan's resume" resolves. "Forget X" leaves a marker that blocks reuse and never shows the content. Research:
   HabitusMem, HiVe-Mem, MemShift. Lenses: E, P.
5. **Memory that grows from what the person says and does.** "Remember that ..." saves at once and confirms its scope
   in one line. A short "tell me about you" conversation sets name, role, clients and standing preferences. Choices the
   person makes (a brand picked, a resume change approved, a length chosen) become proposed beliefs; what the assistant
   noticed is offered once at the end of a conversation with its quote; nothing is kept without a yes. Research: Pulse,
   HabitusMem. Lenses: U, M, P.
6. **Preferences applied when work is made.** At the brief, asset and final-check stages of a deck, resume, report or
   journey map, the person's scoped preferences are retrieved and applied, and the plan card shows them as toggles
   ("Using your preferences: Northeastern brand for Northeastern work; one-page resumes"). An explicit request in the
   message always wins. Research: the PDF (retrieve at the decision), Pulse (supplement). Lenses: P, X, C.
7. **The person's own voice.** Three approved passages per audience (client, internal, personal) become a style header
   for writing; memory on and off is compared on the same brief, and the person's blind pick decides whether it stays.
   Research: the PDF (style experiment), hypernetwork paper (one profile per audience). Lenses: C, M.
8. **"What do you remember about me?" as a ledger, and receipts on replies.** The ledger: what you told me, what I
   inferred (with the quote), what I can see in your workspace, each line with Edit, Change scope, Forget. Receipts:
   any reply that used memory names it in "How this answer was made", with "Not here" and "Wrong"; each tap feeds the
   usefulness score. Research: HabitusMem, Leto, the owner's transparency rule. Lenses: U, X, E.
9. **A personalization setting, judged by the person.** Personal (the default), Light, or Off, per person and per
   engagement. Personal uses every belief that bears on the message; it never forces in one that does not, and never
   guesses mood or schedule. When the person opts in, a reply now and then shows two unlabelled versions, with memory
   and without; their picks tune how much memory is used. Research: the reward study. Lenses: M, X, U.
10. **A memory studio that notices change.** The Memory panel on the one-visual-system rule: Beliefs, Candidates,
    History; filters by scope; edit in place; the supersede chain; export and import as local files; retention shown
    plainly. Beliefs keyed to their sources: when a brief is re-uploaded or a preference contradicted, the brief and
    the next greeting say so once ("Your brief changed; update the audience?"). Research: MemShift, HabitusMem, Leto.
    Lenses: U, P, C.

## Foundation fixes (first)
- Strip a leaked `</think>` and the draft before it from replies, the live stream, history and transcripts.
- The web path's third model call is discarded today; the code-written answer is shown without it. The web_search
  tool call itself does not change.
- `verify_on_stop` must not fire on a reply that only repeats workspace notes.
- Repeated context sent with the message, not stored and replayed in history.
- The memory snapshot refreshed when memory changes.

## How we will know
Sixty held-out prompts from real use (small talk, today's stories, memory questions, preference revision, scope across
two clients, work made with preferences), three conditions (memory off, beliefs only, beliefs plus standing brief).
Measured: time to first word and total (cold and warm), tokens in, correct source versus correct answer, cross-client
leakage, and the person's blind preference, never a model judge. Targets: small talk under 2 s warm and under 2,000
tokens in; "what do you remember" never empty while the workspace holds work; zero cross-client leakage.

## Build order
1. Foundation fixes, approach 1 (personal small talk) and approach 3 (visual, personal stories).
2. Approaches 4, 5 and 2 (beliefs, setting, the standing brief).
3. Approaches 8 and 9 (ledger and receipts, the setting).
4. Approaches 6, 7 and 10 (preferences in work, the person's voice, the studio and change detection).

## Build log

### Step 1 (committed ab97bd5ed)
Foundation fixes 1 to 3, personal small talk (0.9 to 2.3 s live, from 18 s), today's stories as cards with pictures,
the person's stories first. The web_search tool call is unchanged.

### Step 2 (29 Nov): beliefs, memory that grows from what the person says and chooses, the standing brief
Built (`ia_next/beliefs.py`, hooks in `memory.py`, `agent.py`, `plan.py`, `personal.py`, `app.py`; page `memoryCard`,
`profileCard`):
- A beliefs table: claim in the person's words, evidence, told or noticed, scope (everything, one engagement, one client,
  one kind of work), status (proposed, active, superseded, retracted, stale), a supersede chain, usefulness from the
  person's own signals (Leto's formula), a tombstone on forget so nothing proposes it again.
- "Remember that ..." is kept by code with no model call, with the scope its words name; the reply carries a card with
  where it applies (everything, the engagement, its client, the kind of work it names) and Forget.
- "Get to know me" opens five questions; each answer is kept in the person's words; a changed answer supersedes.
- A plan-card choice changed from what was offered (brand, length, density, shape, format, layout, depth, period) is
  noticed as a proposed belief for that kind of work. A strong reviewer candidate is too. Nothing noticed is used until
  the person says yes; one is offered at the end of a reply that started no work, once per conversation.
- Each turn carries the scoped beliefs that apply (this engagement, its client, the kind of work named) and anything
  told since the conversation began, with the message only, never stored in history. Beliefs for everything are in the
  prompt's memory, which is now re-read on the next turn whenever the person changes it (a forgotten fact left the
  prompt at once; before, it stayed until the conversation ended).
- Idle replay: after four hours away, small talk names what finished while the person was gone.
- "How this answer was made" lists the memory a turn used.

Found and fixed during the build:
- The first migration turned the owner's MEMORY.md transcript notes into "told" beliefs. Only the person's own words
  become beliefs now (the remember tool, the memory panel, a kept note, the profile); notes the system writes (a
  transcript is ready, a research task's findings, a web answer) stay workspace facts. The 11 wrong rows were removed
  by a one-time fix; the owner's beliefs start empty because the files hold no entry in their own words yet.
- The end-of-reply offer ran only under the test seam; real turns pass no seam. Fixed, with a test through agent.turn.
- Five scope buttons wrapped onto two rows: now everything, the engagement and its client, and one kind of work. A
  noticed belief's suggested scope is outlined, not filled, until the person picks.

Live check (QA person inside the container, cleaned up after): remember routes in code (0 s); the profile card opens;
the prompt's memory refreshed after a change; a model turn on Qwen 3.8 27B carried both beliefs (31.5 s, one recall).
That model reply opened with "Based on what the retail AI engagements already hold" and bold text: the general chat
voice, not memory; noted for the step 4 writer work.

Tests: `tests/test_beliefs.py` (20). Full suite 1064 passed, 24 skipped (the paid-provider tests this build never runs).
Pre-existing and not touched: at 400 px the composer's tool row and suggestion row make the page 491 px wide.

### Step 2 committed e042b3b49.

### Step 3 (29 Nov): the ledger, receipts, the setting and blind pairs
Built (`beliefs.py` ledger and setting, new `blindpairs.py`, hooks in `agent.py`, `smalltalk.py`, `personal.py`,
`store.py`, `app.py`; page `ledgerCard`, `memoryReceipt`):
- "What do you remember about me?" (and "show my memory", "what have you noticed about me") is answered by code in
  about 0.2 s with the ledger: the setting, what the person told IA Next (one line each; a row opens to change where it
  applies, edit its words or forget it), what it noticed and waits on a yes for (Keep, No), and what the workspace holds
  (engagements, recent work, transcripts, web answers kept), read from the stores. Never empty while work exists.
- Receipts: "How this answer was made" lists the memory a reply used, each line with Not here (stop using it in this
  engagement, or for this kind of work) and Wrong (forget it; counts against it).
- Personalization: Personal (default), Light (only what the person told directly; nothing noticed or suggested), Off (no
  personal memory in answers: the prompt's memory is left out, small talk never uses the name, no "For you" stories, no
  noticing or offers; work status still shows). Per person, and per engagement ("Same as you", Light, Off) for a
  confidential client. "Remember that" still keeps the note when Off and says it will not be used until it is on.
- Opt-in blind pairs inside the ledger: the newest question answered twice on the local model, with and without the
  person's memory, in a random order; the person picks; the tally ("You preferred the answer that used your memory 3 of
  4 times") is the measure the plan named, never a model judge.

Found and fixed: the live pair's personal answer said "This aligns with your preference for ...", which gave the pair
away; the prompt now forbids pointing at the memory and a code check drops any sentence that does.

Live check (QA person, cleaned up): ledger 0.22 s; Off removed the memory from the prompt; a model turn with memory
followed "answer on the first slide"; the blind pair took 5.9 s for both answers and neither mentions the memory.
Tests: `tests/test_ledger_and_setting.py` (12). Full suite 1076 passed, 24 skipped.

### Step 3 committed 05e5d1372.

### Step 4 (29 Nov): preferences in the work, the person's voice, the memory studio, change detection
Built (`beliefs.py`, new `voice.py`, `blindpairs.py` kinds, hooks in `plan.py`, `store.py`, `deckstudio.py`,
`studio.py`, `localartifact.py`, `journeymap.py`, `schedule.py`, `memory.py`, `personal.py`, `smalltalk.py`, `app.py`;
page `plan.js` memory row, the studio in the Memory flyout):
- Approach 6, preferences where work is made: a kept plan-card choice presets that picker on the next card for the same
  kind of work, unless the request names it. Every other belief that applies shows on the card under "From your memory"
  as a switch, on by default; switched off, it stays out of the work and a preset goes back. The writer's fixed header
  carries the preferences (deck composer, report writer, documents, journey maps). Work started without a card gets the
  same list. Picking something else over a preset counts against it.
- Approach 7, the person's voice per audience: up to three passages they wrote; code measures sentence length, "we",
  "I", "you", contractions, questions, lists; the local model writes four to six rules about form. Used only after the
  person approves it, for work whose audience matches, as a switch on the card. A blind "Try it blind" rewrites a
  pasted paragraph with and without the voice; voice pairs are counted apart from memory pairs.
- Approach 10, the memory studio (Memory flyout): Remembered (the setting, told rows that open to rescope, edit or
  forget, noticed with Keep or No, "May be out of date" with Still right or Forget, Add something with a scope, how long
  suggestions wait (30 days, 90 days, until answered), export and import of memory with beliefs and voices), Notes (the
  workspace's notes), Voice, History (what changed, never the words of a forgotten memory; file versions with Restore).
  The old browser-default select is gone.
- Change detection (MemShift: detection apart from repair): a newer told or accepted preference on the same choice and
  place makes the older one stale; picking something else over a preset on two cards makes it stale. A stale belief is
  not used, shows in the ledger, and small talk asks about it once. Unanswered suggestions expire in the idle pass
  without a tombstone.

Found and fixed during the build:
- The voice rewrite invented "We need your approval. Please vote by Friday." because a rule said "close with a call to
  action or a deadline". The rule reader now writes form-only rules, a code filter drops rules that ask for content,
  the writer's voice line forbids new facts, and a code check drops rewrite sentences that add a date, number, deadline
  or request.
- The new columns were added once per process, so a database swapped by the tests never got them; now once per
  connection, and the columns are in the CREATE statements.
- `.studio__add` collided with the existing Studio panel's add button (my rule would have restyled it); the memory
  studio's classes are `memstudio__*`. The pane also shrank inside the sheet's flex column; it keeps its height now.
- My step 4 tests left queued tasks that later tests counted as the person's work; the test fixture closes them.

Live check (QA person inside the container, cleaned up): the deck card preset moved Brand from NXT to Northeastern on the
real deck schema and listed "In decks I want the answer on the first slide"; the voice reader took 3 s; the blind voice
rewrite took 2 s and, after the fix, adds no facts. The owner's beliefs are still empty: nothing in their files was said
in their own words, so the studio starts from "remember that ..." or "get to know me".
Tests: `tests/test_memory_step4.py` (16). Full suite 1092 passed, 24 skipped.
