# IA-05 How it works, end to end: from a question to a checked deliverable

> Audience: business developers explaining the method, solution architects, and AI agents describing the workflow.
> This document tells the story once, in business language, then shows the same flow as diagrams and a step table. Architecture is in IA-06, models in IA-07, data in IA-08.

## The method in seven moves

Intelligence Augmentation follows the same seven moves for every piece of evidence-based work. The moves mirror how a senior research team works, with code holding the standards.

1. **Understand.** Read the request, decide what it asks for, and show a plan.
2. **Gather.** Collect sources from industry packs, the web, forums, videos and the firm's files.
3. **Filter.** Keep what is on the subject, inside the period, and from credible publishers.
4. **Extract.** Pull findings, each tied to a verbatim quote that code confirms.
5. **Synthesize.** Write from the findings only, with code inserting every quote and citation.
6. **Verify.** Check quotes, figures, wording and sources in code; repair; review with a second model on deep work.
7. **Deliver and learn.** Build the deliverable, score it, keep the sources, and learn from every repair.

## Diagram 1: the whole journey

```mermaid
flowchart TD
    A["Person asks in plain words, picks a tile, or uses a hashtag"] --> B{"Can code answer or route it?"}
    B -- "Status, memory, schedule, small talk, quick web lookup, question about held material" --> C["Answered in chat, with sources and checks"]
    B -- "Request to make something" --> D["Plan card: steps, specialists, sources, period, expected time"]
    B -- "Unclear" --> M["Local model chooses from a fixed tool list"] --> D
    D -- "Person presses Start" --> E["GATHER: Research Lead collects from data packs, web, Reddit, YouTube, named publications, uploads"]
    E --> F["FILTER: date check, relevance gate, quality rebalance"]
    F --> L[("Library: every kept page filed by passage")]
    F --> G["EXTRACT: Analyst pulls findings; code copies and checks each verbatim quote"]
    G --> H["SYNTHESIZE: Writer writes from the evidence ledger; code inserts quotes and citations"]
    H --> I["VERIFY: code checks, figure repair, cross-vendor review on deep runs"]
    I --> J["DELIVER: report, deck, journey map, table, study aids, audio"]
    J --> K["SCORE: scorecard of code checks on every output"]
    K --> N["LEARN: lessons from repairs, tested instruction changes"]
    N -.-> H
    L -.-> E
```

## Diagram 2: one research run, specialist by specialist

```mermaid
flowchart LR
    BL["Brief Lead<br/>checks five brief fields"] --> RL["Research Lead<br/>plans searches, collects and reads sources"]
    RL --> AN["Analyst<br/>findings with verbatim quotes, claim type, who it is about"]
    AN --> RF{"Deep run and criteria uncovered?"}
    RF -- "Yes, up to two criteria" --> RL2["Research Lead again, Analyst again"] --> WR
    RF -- "No" --> WR["Writer<br/>plans sections, writes blocks from ledger entries"]
    WR --> VE["Verifier<br/>code checks, figure repair, second-maker review"]
    VE --> OUT["report.md, findings, sources, verification record"]
```

While the Research Lead is still collecting, an **early reader** already pulls findings from the sources that have arrived, and the task card shows sources, findings and "Themes so far" live.

## Diagram 3: one evidence base, many deliverables

```mermaid
flowchart TD
    EV[("Checked evidence for an engagement:<br/>sources, passages, findings with verified quotes")]
    EV --> R["Research report"]
    EV --> DK["Slide deck, native PowerPoint, in brand"]
    EV --> JM["Journey map and personas"]
    EV --> DOC["PRD, roadmap, strategy, gap analysis, brief, white paper"]
    EV --> DT["Data table with Sources column"]
    EV --> TH["Themes page"]
    EV --> ST["Study guide, FAQ, quiz, flashcards, timeline"]
    EV --> VI["Mind map, infographic, prototype"]
    EV --> AU["Two-voice audio and video overview"]
```

All of these read the same engagement evidence, run the same quote checks, and cite the same sources. Several outputs asked for in one message share one research run.

## The step table

| Move | What the person sees | What happens underneath | Who or what does it |
|---|---|---|---|
| Understand | A plan card with steps, times and choices (brand, length, period, packs, depth, style) | Code routes tried in order; hashtags and named outputs routed in code; plan gate writes the card; remembered preferences preset choices | Agent, router, plan gate |
| Gather | "Planning searches", sources appearing on the card | Search planner writes queries; packs searched in batches; pages read in full; PDFs behind landing pages followed; videos read as transcripts | Research Lead, pack search, page reader, Whisper |
| Filter | "N kept, M left out as off the subject" | Dates parsed from page metadata; relevance gate by meaning, with a judge for borderline items; quality tiers; rebalance toward primary and publisher sources | Relevance gate, quality grader |
| Extract | Findings with quotes appear live | Analyst points to a quote; code copies whole sentences and checks them against the source; scope check on who each finding is about | Analyst, code checks |
| Synthesize | Draft sections | Findings numbered as an evidence ledger; the model may cite only ledger entries; code inserts quotes and citations | Writer |
| Verify | "Checked by code", repairs listed, review state | Quote, citation, figure, wording and em-dash checks; figure repair; cross-vendor reviewer on deep runs, delivered first and reviewed after | Verifier, code, second model |
| Deliver and learn | Finished card, downloads, "How this was made", Good or Needs work | Brand-token rendering; scorecard; repair; lessons; scheduled improvement tests while idle | Builders, scorecard, lessons, skills |

## How a request is understood

Most messages never need a model's judgment. Code recognizes them first, in this order: a question about running or finished work, a memory request, a schedule in plain words, small talk, a quick web question, a question about the engagement's material. A request that opens with a making verb ("make", "build", "draft", "write") and names an output ("deck", "journey map") or carries a hashtag (`#deck`, `#journey`, `#themes`, `#research`) is routed to its tool in code, so it lands the same way every time. Only what remains goes to the local model, which chooses from a fixed list of tools with the help of the eight most similar examples from a set of 270.

**Business meaning:** predictable behaviour. The more exactly a request names its output, the more of the decision is made by code.

## How the work stays honest

Three rules hold across every output:

1. **A quote must be in its source.** Checked when a finding is extracted, again in the finished text, and again in the scorecard.
2. **A number must be inside a quote.** The writer may not state figures in its own words; code repairs or flags any that slip through.
3. **Code outranks models.** Where code can decide (quote support, banned wording), the code's verdict replaces any model's.

## What the person controls along the way

- **Before:** the plan card's steps and choices; which sources, packs, Library pages and videos are used.
- **During:** live steps and findings; Stop at any time, keeping work done so far; questions to the material while work runs.
- **After:** Good or Needs work; revise a slide, rebrand, redraw a picture; Fix these points; Undo; download in several formats.

## How long things take

Estimates on the plan card come from the median of the last three real runs of each step on that machine. Typical reference points from the build records:

- Small talk: about 1 to 2 seconds.
- A quick web answer: seconds.
- A scheduled research run on a clinical topic: 12 minutes for 27 findings from 14 sources.
- A deck: about five minutes of writing plus about 43 seconds per picture.

## Related documents

- IA-06 Technical architecture
- IA-07 The local model pipeline
- IA-08 Data flow, storage and the privacy boundary
- IA-09 Trust, verification and governance
