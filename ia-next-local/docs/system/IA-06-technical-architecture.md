# IA-06 Technical architecture: what runs where, and why it is built that way

> Audience: solution architects, client IT and security reviewers, and AI agents answering architecture questions.
> Source of truth: IA system guide chapters 00 and 01 (the local model architecture). Product name in the code: IA Next Local.

## Architecture in one paragraph

IA runs on one Windows computer with a capable graphics card. A FastAPI application in a Docker container serves the workspace page on a local address only (`127.0.0.1:9460`). Language models run in Ollama on the host; pictures and video run in ComfyUI on the host. Three helper containers sit beside the app: a Chromium renderer for exports and prototype checks (no internet route), a Chromium reader for public pages that need a browser, and a self-hosted SearXNG search service. All state lives in one Docker volume: a SQLite database, each engagement's files, and memory. A guard in code refuses any request to a paid AI service.

## Design principles

| Principle | Architectural decision | Business reason |
|---|---|---|
| **Private by architecture** | Every model runs on the host; no provider key exists; a code guard refuses eight paid AI hosts | Client data never reaches a model provider |
| **Code before models** | Routing, checks, quotes, citations, rendering and scheduling are code | Repeatable behaviour and verifiable output |
| **One card, used well** | Queues (lanes) give the graphics card to one heavy call at a time; prompt order is fixed so the model server reuses cached work | Predictable speed on affordable hardware |
| **Least privilege containers** | Renderer on an internal-only network; reader and renderer read-only with no keys and no volume | A web page cannot reach the app or other containers |
| **Fail visibly** | Health checks name what is down and what that disables; substitutions and repairs are logged events | No silent degradation |
| **Self-describing** | The system guide is mounted read-only and reference chapters are generated from running code | Documentation stays true to the build |

## Diagram 1: deployment

```mermaid
flowchart TB
    subgraph HOST["Windows host computer with GPU (24 GB graphics memory budget)"]
        OLL["Ollama<br/>language and embedding models<br/>port 11434"]
        CUI["ComfyUI<br/>pictures and video<br/>port 8189, loopback only"]
        GP["Host helpers<br/>GPU probe, keep-awake"]
        subgraph DOCKER["Docker compose project ia-next-local"]
            APP["ia-next-local app<br/>FastAPI + workspace page<br/>127.0.0.1:9460"]
            REN["Renderer<br/>Chromium for PDF, PowerPoint layout, screenshots"]
            RDR["Reader<br/>Chromium for JavaScript pages"]
            SRX["SearXNG<br/>self-hosted search"]
            VOL[("Volume /data<br/>SQLite, engagements, memory, audio")]
        end
        HIC["HiC research suite (optional)<br/>data packs proxy, port 5012"]
    end
    USER["Person in a browser on the same machine"] --> APP
    APP --> OLL
    APP --> CUI
    APP --> REN
    APP --> RDR
    APP --> SRX
    APP --> VOL
    APP --> HIC
    GP --> APP
    RDR --> WEB["Public web pages"]
    SRX --> ENG["Public search engines"]
    HIC --> FEEDS["Public feeds, APIs, sites"]
```

## The components

| Component | Runs as | Job | Network exposure |
|---|---|---|---|
| **App** (`ia-next-local`) | Docker container, Python 3.11, non-root user | Agent, routing, research pipeline, builders, checks, scheduler, Library, memory, API and page | Published on `127.0.0.1:9460` only |
| **Renderer** (`ia-next-local-render`) | Docker container, read-only, no volume | Opens model-written pages in Chromium for PDF, slide layout measurement, screenshots, prototype click-tests | Internal network only: no route to the internet |
| **Reader** (`ia-next-local-reader`) | Docker container, read-only, no volume | Renders public pages a plain fetch cannot read; clicks cookie gates; refuses private and loopback addresses | Public internet only, no published port |
| **Search** (`ia-next-local-search`) | SearXNG container | Queries public search engines without accounts or keys | App network only, no published port |
| **Ollama** | Host program | Serves open-weight language and embedding models on the graphics card | Host loopback, reached from the app |
| **ComfyUI** | Host program, loopback only, no paid API nodes | Pictures (MOSS-Image, Stable Diffusion 3.5 fallback) and video (Kandinsky 6) | Host loopback |
| **Speech** | Inside the app, on the processor | Kokoro or Piper voices; faster-whisper and Whisper large-v3 transcription | None |
| **HiC suite** (optional) | Separate system on the same host | Serves 17 data packs, source registry, wiki; only its free routes are used | Host port 5012 |

## Networks

Three Docker networks separate duties:

- `ia-next-local-net` joins the app and the search container.
- `ia-next-local-render` is marked internal: the renderer cannot reach the internet.
- `ia-next-local-reader` lets the reader reach public pages, and the reader refuses any private, loopback or single-label address.

## Storage

One writable volume, `ia-next-local-data`, mounted at `/data`, holds everything the system keeps:

| Path | Contents |
|---|---|
| `/data/ia_next.sqlite3` | Engagements, tasks, steps, events, approvals, evidence and passages, Library index, memory beliefs, schedules, plans, transcripts of turns, model-call ledger |
| `/data/engagements/<id>/` | Each engagement's sources and results: reports, decks, maps, verification and scorecard files |
| `/data/memory/` | The person's readable memory files and archive |
| `/data/speech/` | Rendered audio |

Every other mount is read-only: model weights for voices and transcription, the HiC wiki for migration, and the host GPU probe file.

## Sharing one graphics card: the three lanes

A single card can hold one large model at a time. Three queues keep work from colliding.

```mermaid
flowchart LR
    subgraph STUDIO["Studio lane: 1 making job at a time"]
        S1["Report"] --- S2["Deck"] --- S3["Journey map"]
    end
    subgraph CARD["Card lane: 1 generating call or picture at a time"]
        C1["Model call"] --- C2["Picture"] --- C3["Embedding batch may share"]
    end
    subgraph NET["Network lane: 12 page reads at once"]
        N1["Page reads never wait for the card"]
    end
    STUDIO --> CARD
```

- **Studio lane:** one making job at a time; shortest waiting job first. Measured: a deck and a journey map run side by side took 17.2 and 14.0 minutes, against 9.2 and 5.3 one after the other, because the model server keeps one prompt cache.
- **Card lane:** one generating call or one picture at a time; an embedding batch may run beside a call when memory allows. The card stays with the job that is writing for two seconds after each call, so its cached prompt survives. A reader's urgent question goes to the front.
- **Network lane:** up to 12 page reads at once, independent of the card.

## Efficiency techniques in the model layer

- **Fixed prompt order** so the model server reuses its cached reading: a repeated 1,819-token prompt evaluated in 0.005 seconds instead of 0.306.
- **One resident context window per model** to avoid reloads; the window grows only when a call cannot fit.
- **The conversation model is pinned in memory**; other models are released when room is needed.
- **A speed watch** detects when another program is holding graphics memory and moves work to a smaller copy of the same model for 15 minutes.
- **Background work yields** within about a second when the person sends a message.

## Health and resilience

`GET /health/deep` runs eight checks and says, in plain words, what each outage disables:

| Check | Outage disables |
|---|---|
| Models (Ollama and every seat's model) | Every written artifact and the chat |
| Pictures (ComfyUI) | Deck pictures, persona and journey images, illustrated infographics |
| Renderer | PDF, PowerPoint and picture downloads; prototype screenshots |
| Search (SearXNG) | Web research |
| HiC | HiC data packs, PowerPoint export, part of the second brain |
| Embedder | Search by meaning; new pages wait for vectors |
| Transcription | Video and long-recording transcription |
| Speed | The speed of every report, deck and document |

Other resilience features: research tasks resume from their last finished step after a restart; a missing model is replaced by the next in its chain and the substitution is logged; a model-server update triggers a contract check before it is trusted; `GET /api/busy` lists everything a rebuild would interrupt.

## Startup

`scripts/start_all.ps1` starts Ollama, then the picture engine, then the containers, and reports what is up. It is safe to run again. Models are installed once with `scripts/pull_models.ps1`.

## Reference hardware

The reference build budgets 24 GB of graphics memory on one card. The main model file is about 18 GB; a smaller copy of about 14 GB is the fallback when memory is tight. Speech and transcription run on the processor. NXT Humans specifies the exact machine for each client deployment.

## Code map (top level)

| Area | Main modules |
|---|---|
| Agent and routing | `agent.py`, `router.py`, `routing.py`, `plan.py`, `control.py`, `hooks.py` |
| Model layer | `providers.py`, `config.py`, `lanes.py`, `prompts.py`, `modelserver.py`, `health.py` |
| Collection | `hic.py`, `localpacks.py`, `packindex.py`, `packsources.py`, `packsocial.py`, `localsearch.py`, `websources.py`, `pagetext.py`, `youtube.py`, `currency.py`, `relevance.py`, `evidencequality.py` |
| Research pipeline | `studio.py`, `localwriter.py`, `verify.py`, `figurefix.py`, `studiokit.py`, `scorecard.py` |
| Second brain | `secondbrain.py`, `librarysearch.py`, `libraryview.py`, `chunking.py`, `answers.py` |
| Deliverables | `deck.py`, `deckstudio.py`, `artifacts.py`, `localartifact.py`, `builder.py`, `journeymap.py`, `datatable.py`, `localstudy.py`, `prototype.py`, `protokit.py`, `diagram.py`, `audio.py`, `localmedia.py`, `localspeech.py`, `career.py` |
| Memory | `memory.py`, `beliefs.py`, `voice.py`, `personal.py`, `reviewer.py`, `dreaming.py` |
| Automation and learning | `schedule.py`, `governor.py`, `improve.py`, `skills.py`, `lessons.py` |
| Self-documentation | `selfdocs.py`, `showcase.py` |

## Related documents

- IA-07 The local model pipeline
- IA-08 Data flow, storage and the privacy boundary
- IA-10 Automation
