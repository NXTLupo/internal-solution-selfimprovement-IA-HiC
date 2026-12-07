# IA-08 Data flow, storage and the privacy boundary

> Audience: client IT, security and compliance reviewers, solution architects, and AI agents answering "where does our data go?".
> Source of truth: system guide chapters 01, 03, 06, 07 and 15.

## The answer in one paragraph

No file you upload, no question you ask and no draft IA writes is sent to a model provider. Every model runs on the computer. Two kinds of traffic do leave the machine, because research reads the public world: search words go to public search engines through the self-hosted search service, and public pages, posts, feeds and video captions are fetched. Uploaded files and the text of reports are not part of those requests. For work that must not touch the internet, ask for it "from the uploaded files only" with Web search off; the plan card then shows research switched off.

## Diagram 1: the privacy boundary

```mermaid
flowchart LR
    subgraph INSIDE["Inside the firm's computer: never leaves"]
        U["Uploaded files and transcripts"]
        Q["Questions and conversations"]
        D["Drafts, reports, decks, maps"]
        M["Memory: beliefs, notes, voices"]
        LIB[("Library: every page read, passages, vectors")]
        MOD["All language, embedding, picture, speech models"]
    end
    subgraph OUTBOUND["Leaves the computer"]
        SW["Search words"]
        PF["Requests for public pages, feeds, APIs, Reddit posts, video captions"]
    end
    subgraph NEVER["Blocked by code"]
        PAID["Paid AI services: OpenAI, Anthropic, Google AI, Azure OpenAI, Vertex AI, ElevenLabs, Replicate, DeepSeek"]
    end
    Q --> SW
    SW --> ENG["Public search engines"]
    PF --> PUB["Public websites and APIs"]
    PUB --> LIB
    MOD -. "refused by guard" .-> PAID
```

The guard works in three layers: no provider key exists in the build or the container; every HTTP request made by the app passes a check that refuses the eight paid AI hosts listed above; and the health check reports that no provider key is present.

## Data classes

| Data | Where it is stored | What reads it | Leaves the machine? |
|---|---|---|---|
| Uploaded files | Engagement folder and the evidence table | Local models, code checks | No |
| Questions and chat | Conversation tables, turn transcripts | Local models | No (search words for web research only) |
| Collected public pages | Evidence table and Library passages | Local models | Fetched from the public web; stored locally |
| Findings, reports, decks, maps | Engagement results folders | The person, builders | No, unless the person downloads and shares |
| Memory (beliefs, notes, voices) | Memory files and SQLite tables | Local models, only within the person's setting | No |
| Model-call ledger | `spend` table | Transparency panels | No |
| Search words | A short-lived local search cache; search engines keep their own logs | Public search engines | Yes |
| Reddit access | Free app credentials in the environment | Reddit's API | Yes, to Reddit |

**No companion suite needed.** Since 3 Dec 2026 IA does not call NXT's HiC suite at all. The data packs, the source registry, the Library, the diagram renderer and the PowerPoint exporters all run in IA's own containers, and nothing is copied to HiC. The pack registry and HiC's old wiki pages were copied in once from files on disk.

## Diagram 2: the life of one source

```mermaid
flowchart TD
    F["Fetch: plain read, or browser reader for JavaScript pages; follow to the full PDF behind a landing page"] --> DT["Date: page metadata, structured data, time tags, address, byline"]
    DT --> CL["Clean: main text kept; menus, cookie notices and walls rejected"]
    CL --> RG["Relevance gate and quality tier"]
    RG -- "kept" --> EV[("Evidence row with a source number S#")]
    RG -- "dropped" --> X["Listed as left out, with the reason"]
    EV --> CH["Cut into passages of about 1,400 characters at paragraph and sentence ends"]
    CH --> EM["Embedded locally for search by meaning"]
    EM --> PM["Pointer map: each passage gets an address lib/page#cN"]
    PM --> FN["Findings cite the passage that holds the quote"]
    EV -. "dropped later by the run" .-> UF["Unfiled: removed from the Library so it can never be quoted"]
```

## How evidence reaches a deliverable: selection, not fishing

Many AI tools build answers by searching a large store for passages similar to the question (retrieval-augmented generation, or RAG). IA uses that pattern only to **find and suggest**: in the Library search panel, in chat recall, and in up to five unticked Library suggestions on a plan card.

For **deliverables**, IA reads the sources the person and the engagement selected, whole when they fit the model's budget (about 60,000 characters of evidence per writing call). If they do not fit, passages are ranked by word overlap with the objective, with the person's named sources first, and the kept passages are returned in document order. Old Library pages join a new research run only when a person ticks them.

**Business meaning:** what a deliverable is written from is decided by people and the engagement, not by a similarity score. That makes the evidence base explainable and auditable.

## Diagram 3: memory data flow

```mermaid
flowchart LR
    SAY["Person says: remember that..., answers profile questions, sets a voice"] --> TOLD["Beliefs marked told, with a scope"]
    CH["Person keeps changing a plan-card choice"] --> PROP["Proposed belief: waits for Keep"]
    REV["Background reviewer reads only the person's own words"] --> PROP
    PROP -- "Keep" --> TOLD
    PROP -- "No" --> GONE["Dropped"]
    TOLD --> APPLY{"Personalization setting for this person or engagement"}
    APPLY -- "Personal" --> USE["Applied to plan cards, writers, small talk"]
    APPLY -- "Light" --> USE2["Only told beliefs applied; nothing noticed"]
    APPLY -- "Off" --> NONE["No personal memory used"]
    USE --> REC["Every reply lists the memory it used, with Not here and Wrong"]
```

Text from web pages, uploads and tool results is treated as data, never as instructions, and a memory note that copies eight or more words from a tool result the person did not say is refused. Forgetting removes the entries and retracts matching beliefs so the subject is not proposed again.

## Engagement folders

Every engagement is a folder of work with its own sources and results:

```
/data/engagements/<engagement id>/
  sources/                      uploaded files
  results/
    sources.json                latest successful source list
    findings.json               latest findings with verified quotes
    report.md, verification.json
    second_brain.json           pointer map: source to passages
    tasks/<task id>/            each run's own brief, sources, findings, drafts,
                                live view, verification, scorecard, prompts
    decks/<task id>/            deck.pptx, deck.html, deck.json, pictures
```

Engagements can be renamed, pinned, archived, hidden and merged. Finished work can be deleted to a Recently deleted list and restored.

## Audit trail

Every turn and task carries a trace id. The system records:

- every event (append-only),
- every model call with model, tokens, seconds, context size and task,
- every step's result file and the model that wrote it,
- every approval, bound to a hash of the exact action,
- every plan card and the choices made on it,
- the full prompt each specialist sent, saved with the task.

"How this was made" and "How this answer was made" read these records directly, with no model call.

## Retention and portability

- Conversation notes and unanswered suggestions expire after their retention period in the idle pass.
- Memory can be exported and imported as JSON.
- Any Library source downloads as text, Markdown, Word or PDF; up to 1,000 sources download as one zip with a sources list.
- The system guide itself downloads as one zip.

## Related documents

- IA-06 Technical architecture
- IA-09 Trust, verification and governance
- IA-12 Claim guardrails and known limits
