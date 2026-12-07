# IA-07 The local model pipeline: which models do which jobs, and how every call is made

> Audience: solution architects, technical buyers and AI agents explaining the model layer.
> Source of truth: system guide chapters 01, 02, 04, 10 and 11. Model names are those configured in the December 2026 build.

## The idea: seats, not models

IA never hard-codes a model into a job. Each job has a **seat**: a named slot with a primary model, a secondary model and a fallback chain. Code asks for "the analysis seat", and the seat decides which installed model answers.

**Business meaning:** models can be upgraded or swapped without rewriting the product, and when a model changes, the system re-checks the quality of every specialist that depends on it.

## The models

All are open-weight models that anyone may download and run. None is a paid service.

| Model | Publisher | Role |
|---|---|---|
| Qwen 3.8 27B (`qwen3.8:27b-q4_K_M`) | Alibaba | Conversation, search planning, analysis, writing. Pinned in memory. |
| Qwen 3.8 27B smaller file (about 14 GB) | Alibaba | Fallback when graphics memory is tight |
| NVIDIA Nemotron 3.5 Lightning 30B | NVIDIA | Independent verifier (a different maker than the writer) |
| Ornith 1.5 35B | Ornith | Prototype seat (hand-written prototype path) |
| MiniCPM5 2B | OpenBMB | Fast small jobs: pack choice, reranking, summaries, workers, replies while the studio is busy |
| Qwen 3.5 9B, Qwen 3 4B | Alibaba | Late fallbacks |
| Qwen3 Embedding 0.6B | Alibaba | Meaning scores, themes, Library search |
| MOSS-Image SFT; Stable Diffusion 3.5 Large | Various | Pictures (in ComfyUI) |
| Kandinsky 6.0 Lite Distill | Various | Five-second video clips with sound |
| Kokoro; Piper | Various | Speech |
| Whisper large-v3; faster-whisper | OpenAI (open weights) | Transcription on the processor |

## The seat table

| Seat | Primary | Used for |
|---|---|---|
| `orchestration` | Qwen 27B | Conversation turns, tool choice, answers from held evidence, memory review |
| `search` | Qwen 27B | Research Lead search planning; scope checks |
| `analysis` | Qwen 27B | Analyst findings, relevance judge, theme naming, transcript, table, social and journey analysis |
| `artifact` | Qwen 27B | Writer, Deck Composer, documents, journey maps, study aids, audio scripts, drafting new instructions |
| `verifier` | Nemotron 30B | Independent review of drafts |
| `fast` | MiniCPM 2B | Small, quick jobs and replies while the studio is busy |
| `vision` | Qwen 27B (needs vision capability) | Reading pictures and scanned PDF pages |
| `prototype` | Ornith 35B | Hand-written prototypes |
| `image`, `video` | ComfyUI engines | Pictures and clips |

One large model fills most seats on purpose: with one resident model, chat and the studio share the same loaded file and no time is lost swapping 18 GB models on one card.

## Independence by publisher

A check is only independent if the checker is not the author. IA compares model publishers: the Writer is Qwen (Alibaba), so the reviewer is Nemotron (NVIDIA). If the reviewer seat's primary shares the author's publisher, its secondary is used. For prototypes, where two models are involved, the first verifier from a third publisher is chosen.

## Diagram 1: the life of one model call

```mermaid
sequenceDiagram
    participant S as Specialist step
    participant P as providers.chat
    participant L as Card lane
    participant O as Ollama on the host
    participant LG as Ledger
    S->>P: seat, instructions, messages, schema
    P->>P: Yield check (has the person written?)
    P->>P: Resolve seat to an installed model with the needed capabilities
    P->>P: Size the prompt and keep the resident context window if it fits
    P->>L: Wait for the graphics card
    L-->>P: Card granted
    P->>O: Request: temperature 0.2, fixed seed, never truncate, JSON schema if any
    O-->>P: Reply (streamed when progress or yield checks are needed)
    P->>P: Too long? Retry once with a larger window
    P->>P: Cut-off JSON or tool call? Retry once with twice the room, then repair it
    P->>P: Strip private reasoning text
    P->>LG: Record model, tokens, seconds, window, cost 0.00
    P-->>S: Text or structured result
```

**Key behaviours:**

- **Repeatable.** Every call samples at temperature 0.2 with a fixed seed, so the same prompt gives the same reply.
- **Never silently truncated.** Requests forbid the server from cutting prompts; an oversized prompt is retried at the next window size, up to 65,536 tokens.
- **Structured output.** Most specialist calls return JSON constrained by a schema; a cut-off reply is retried, and partial JSON is repaired to its last complete value.
- **Substitution is logged.** A missing model is replaced by the next in its chain and the event is recorded once.
- **Every call is metered.** Model, tokens, seconds, load time and window are recorded per task, at zero cost.

## Diagram 2: the research pipeline with models

```mermaid
flowchart TD
    BR["Brief Lead<br/>code rule, no model"] --> RL["Research Lead<br/>search seat: Qwen writes 3 to 5 queries (6 to 8 deep)"]
    RL --> COL["Collection in code<br/>SearXNG, data packs, Reddit API, YouTube captions or Whisper, page reader"]
    COL --> GATE["Relevance gate<br/>embedding scores with fixed floors; analysis seat judges the borderline band"]
    GATE --> AN["Analyst<br/>analysis seat: Qwen reads passage windows, points to quotes"]
    AN --> QC["Quote check in code<br/>quote must be inside its source"]
    QC --> SC["Scope check<br/>search seat: who is each finding about?"]
    SC --> WR["Writer<br/>artifact seat: Qwen plans sections, then writes each from its ledger entries"]
    WR --> DC["Code checks and figure repair"]
    DC --> RV{"Deep run?"}
    RV -- "Yes" --> NV["Verifier seat: Nemotron reviews against a checklist<br/>code overrides on quotes and wording"]
    RV -- "No" --> DONE["Report delivered"]
    NV --> DONE
```

### What each specialist does with its model

| Specialist | Model seat | Model's job | Code's job |
|---|---|---|---|
| Brief Lead | none | none | Checks audience, goal, scope, structure, constraints |
| Research Lead | search | Writes search queries with today's date and the period | Runs searches, reads pages, dates sources, filters, files the Library |
| Relevance judge | analysis | Scores borderline items 0 to 100 | Embedding scores with fixed floors; drops under 40; fails open |
| Analyst | analysis | Names each finding's claim, the first words of its quote, a sentence count, a claim type, who it is about | Copies whole sentences, checks the quote, trims, drops failures |
| Scope check | search | Places each group as inside, beside or outside the population asked about | Removes outside findings; caps beside findings at a third |
| Writer | artifact | Plans 5 to 8 sections, writes 3 to 5 sentence blocks naming ledger ids | Lists valid ids in the schema, inserts quotes and citations, renders Markdown |
| Verifier | verifier | Scores a checklist with reasons (deep runs) | Runs the code checks, repairs figures, overrides the model where code knows |

### Reading in windows

The Analyst reads passages in windows of about 42,000 characters (about 14,000 tokens), sized for a 32K context on a 24 GB card. A source's passages stay together. Findings asked for: 26 on a fast run, 14 for a short report, and on a deep run 1.5 per source between 26 and 90, with no more than three from one source while another relevant source has none.

## The deliverable pipeline pattern

Every deliverable builder follows one pattern, run by a shared builder engine:

```mermaid
flowchart LR
    M["Load the engagement's selected evidence<br/>(whole sources when they fit)"] --> PL["Plan call<br/>outline, story, sections, layouts"]
    PL --> ST["Step calls<br/>one section, phase, persona or 3 slides at a time"]
    ST --> CK["Code checks<br/>quotes in sources, no figures outside quotes, titles, sizes"]
    CK --> RP["Repair or remove what fails"]
    RP --> RD["Code renders<br/>page, PowerPoint, PDF, images in brand tokens"]
    RD --> SCO["Scorecard"]
```

The same evidence block is sent first in every step's message, so the model server reuses its cached reading and each step is fast.

| Deliverable | Plan step | Step calls | Code-specific checks |
|---|---|---|---|
| Deck | Story plan: every slide's layout, purpose and sources | Slides three at a time | Quotes in sources; no figures in slide text; no repeated slides; text at least 10 pt; PowerPoint re-opened and verified |
| Document | Title, standfirst, takeaways, sections | One section per call from only its named sources | Quote repair to the exact sentence (0.85 match) or quotation marks removed; second-maker review |
| Journey map | Persona and phases | One call per phase, then synthesis | Pain quotes checked; at least four stages |
| Personas | Behavioural dimensions and persona list | One call per persona | Quotes checked; illustration per persona |
| Data table | Entities and attributes | Cells with quote and passage pointer | Each cell's quote in its passage |
| Study aids | Item plan | Items, then top-up passes | Every item sourced; no figures in own words |
| Prototype | Creative direction and screen specification | Fixed runtime draws it | Opened in Chromium, every screen clicked; errors block shipping |
| Audio | Two-voice script | Script turns | Every factual turn cited; fails if under half pass |

## Small and fast work

Not everything needs the large model. Small talk, web answers and voice rewrites move to the small model on the processor while the studio is busy, so a quick reply never waits behind a long write. Background work (instruction tests, re-checks) gives the graphics card back within about a second when the person writes.

## When models change

When the model behind a seat changes, the idle pass re-checks each affected specialist's instructions on the new model, twice on two past cases. If quality drops beyond the run-to-run noise band, the system files a problem report rather than changing anything on its own. A model-server update triggers a contract check that long prompts are still refused rather than cut.

## Related documents

- IA-05 How it works, end to end
- IA-06 Technical architecture
- IA-09 Trust, verification and governance
