# IA-09 Trust, verification and governance: how IA proves its work and improves under control

> Audience: buyers who must defend deliverables, compliance and risk reviewers, and AI agents answering "how do we know it is right?".
> Source of truth: system guide chapters 02, 04 and 08.

## The trust model in one sentence

IA does not ask you to trust a model; it asks models to do narrow jobs, then has code verify the result, a second model from a different maker review deep work, people give the final verdict, and every change to the system's own behaviour is tested before it is kept.

## Diagram 1: five layers of assurance

```mermaid
flowchart TD
    L1["Layer 1: Evidence<br/>curated sources, dated pages, relevance gate, quality tiers"] --> L2["Layer 2: Extraction<br/>quotes copied by code and checked against the source"]
    L2 --> L3["Layer 3: Writing<br/>writer may cite only verified ledger entries; code inserts quotes; no figures in its own words"]
    L3 --> L4["Layer 4: Verification<br/>code checks on the finished text; figure repair; second-maker review on deep runs; code overrides the reviewer"]
    L4 --> L5["Layer 5: Scorecard and people<br/>hard and soft checks on every output; Needs review label; Good or Needs work verdicts"]
    L5 -. "repairs and verdicts" .-> LEARN["Measured self-improvement"]
    LEARN -.-> L3
```

## The three rules code enforces

| Rule | Where it is enforced | What happens on failure |
|---|---|---|
| **A quote must be in its source** | When a finding is extracted; in the finished text; in the scorecard | The finding is dropped; a quote in a document is replaced by the source's exact sentence (0.85 match) or loses its quotation marks; the task is marked Needs review |
| **A number must sit inside a verified quote** | Writer's block check; finished-text check; figure repair | The sentence is replaced by the source's own sentence as a quote, a group count loses its number, an unsupported figure's sentence is removed, or the point is flagged open |
| **Code outranks models where code knows** | Reviewer verdicts on quote support and on plain language | The code's result replaces the reviewer's; the reviewer's own answer is kept for calibration |

**Why rule 3 exists.** In a planted-defect test on real reports, the reviewing model alone caught 1 of 4 invented quotes and 2 of 4 cases of banned wording. Code caught all of them. Anchoring the verdict to code made the result 4 of 4 on both.

## The code checks on a finished report

| Check | What it catches |
|---|---|
| Quote not in source | Any quoted span of 12 to 600 characters not found in the source cited next to it |
| Unknown citation | A source reference that was never collected |
| No citations | A report with sources but no references |
| Naked number | A figure, in digits or words, outside a quote (dates, codes, phase labels and source titles are not counted as figures) |
| Banned wording | 34 cliché and filler phrases and 12 phrases that talk about the document instead of the subject |
| Em-dash | Em-dash characters in the writer's own words |

## Independent review

On deep research runs, a model from a different publisher than the writer scores the draft against a checklist: does the opening answer the goal, is every claim supported by a cited passage, does it name who acts, does it state uncertainty by narrowing claims, is the language plain, plus up to five of the brief's own criteria. To keep the person moving, a deep report is delivered after the code checks and the review runs in the background; the card updates when it finishes, and a repaired version is kept only if it scores higher.

**The reviewer is itself measured.** IA compares the reviewer's verdicts with the code on the same drafts and with the person's Good or Needs work verdicts. If agreement falls under 70 percent on five or more cases, a problem report is filed.

## The scorecard

Every finished task is scored by named checks written in code. A failed **hard** check labels the task "Needs review". Soft checks are reported and feed the improvement loop.

| Hard checks (11) | Soft checks |
|---|---|
| Page well formed; footnotes close; slides fit their page; slide text at least 10 pt; no cut sentences; no repeated slides; PowerPoint text at least 10 pt; quotes in sources; sources inside the requested period; no internal text visible to the reader; transcript files present | No empty blocks; repeated titles; figures inside quotes; source quality (at least 60 percent strong, at most two weak); every selected data pack used; findings about the right population; spread across sources |

When a deck fails a hard check that code can repair (repeated slides, small text), it is repaired once and scored again; the better version is kept. When checks change, older failed scorecards are rescored automatically.

## Diagram 2: measured self-improvement

```mermaid
flowchart TD
    FL["Writer's first draft flagged by code<br/>(for example a number outside a quote)"] --> RP["Code repairs the sentence<br/>with the source's own words"]
    RP --> EX["Repair saved as a worked example"]
    EX --> LS["Lesson shown to the writer on later reports"]
    LS --> MS{"After 3 reports: fewer flags than the baseline of the 5 before?"}
    MS -- "Yes" --> KEEP["Lesson kept and still watched"]
    MS -- "No" --> ESC["Lesson retired; new writer instructions drafted"]
    REJ["Repeated failures or rejections by the person"] --> ESC
    ESC --> LINT["Lint: required rules kept, no em-dash, sensible length"]
    LINT --> TEST["Held-out test while idle: candidate vs current version on past work<br/>must never be worse and must beat the noise band"]
    TEST -- "Pass" --> CAN["Canary: writes one task in three"]
    TEST -- "Fail" --> RET["Retired"]
    CAN --> CR{"After 3 tasks: no more hard failures, rejections or draft problems?"}
    CR -- "Yes" --> ACT["Becomes the version in use; old version kept for Roll back"]
    CR -- "No" --> RET
```

**Governance features of the loop:**

- A candidate never takes effect when written; it must pass a test and a trial.
- The **noise band** is measured by running the current version twice with different seeds; a candidate must beat the current version by more than that difference and never lose on a case.
- Tests run only when the governor says the machine is free, inside the sleep window or after the person has been away 45 minutes, and stop within about a second if the person writes.
- Thirteen specialists have governed instructions: writers, journey and deck composers, prototypers, analysts, theme namer, information designer, table analyst and audio producer.
- Repeated failures that only a code change can fix become attention items for NXT Humans engineers instead of instruction changes.

## Human controls

| Control | Where | Effect |
|---|---|---|
| Plan card | Before any work | Nothing starts until Start; steps and choices can be changed |
| Approvals | Spending, sending, deleting, learning | Bound to a hash of the exact action; a different action asks again; two clicks cannot both launch |
| Stop | Any running task | Ends after the step in flight; work done so far is kept |
| Good / Needs work | Every finished task | Feeds improvement, canary reviews and reviewer calibration |
| Fix these points / Undo | Research reports | Runs or reverses the figure repair |
| Turn a lesson off / on | Learning on its own panel | Immediate |
| Stop / Roll back an instruction version | Learning on its own panel | Retires a trial, or restores the version it replaced |
| Autonomy mode | Settings | Ask (default), auto-research, or auto; never bypasses approvals |
| Memory ledger | "What do you remember about me?" | Read, rescope, edit or forget any item; Personal, Light or Off |

## Guards around the agent

Before and after every tool call, code-level handlers enforce policy:

- No secrets in tool arguments (a floor that cannot be turned off).
- Owner-defined deny rules.
- The same call twice is not run again; a third time ends the turn.
- A memory note cannot be copied from web or tool content the person did not say.
- A reply that claims work started without a tool result behind it is corrected.
- Web answers are written by code from the sources, not reworded by the model.

## Related documents

- IA-04 Capability catalog
- IA-07 The local model pipeline
- IA-10 Automation
- IA-12 Claim guardrails and known limits
