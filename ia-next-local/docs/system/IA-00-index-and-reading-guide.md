# IA-00 Intelligence Augmentation documentation set: index and reading guide

> Owner: NXT Humans. Version: December 2026.
> This set is the business and architecture layer for Intelligence Augmentation (IA). It sits above the engineering system guide (chapters 00 to 16 and 90 to 93, generated from the code), which remains the technical source of truth.

## What IA is, in two sentences

Intelligence Augmentation is a private deep-research and deliverables studio: it reads your industry's own sources, proves every claim against the sentence it came from, and turns one body of checked evidence into consulting-grade work. People stay in control; IA does the reading, the checking and the first draft.

**Brand line:** Deep research your team can check, built on your industry's sources.

## The documents

| # | Document | Read it to | Primary readers |
|---|---|---|---|
| IA-00 | Index and reading guide | Find the right document | Everyone |
| IA-01 | Value proposition and messaging | Learn the promise, the nine reasons to buy, pitches, voice rules, boilerplate | Sales, marketing, agents |
| IA-02 | Business benefits and outcomes | Explain outcomes by role, industry and workflow; build an ROI case | Sales, buyers |
| IA-03 | Differentiation from ChatGPT, Claude and Gemini | Compare fairly; explain why IA for client work | Sales, buyers, agents |
| IA-04 | Capability catalog | Answer "can IA do X?" with headline, pairing, mechanism and limits | Sales, solution architects, agents |
| IA-05 | How it works, end to end | Tell the method story with workflow diagrams | Everyone |
| IA-06 | Technical architecture | Explain containers, networks, storage, GPU sharing, health | Architects, IT, security |
| IA-07 | The local model pipeline | Explain seats, models, the life of a model call, specialist pipelines | Architects, technical buyers |
| IA-08 | Data flow, storage and the privacy boundary | Answer "where does our data go?" | IT, security, compliance |
| IA-09 | Trust, verification and governance | Explain how work is proven, scored, reviewed and improved under control | Buyers, risk, agents |
| IA-10 | Automation | Explain scheduled research, the governor and idle-time work | Buyers, operations |
| IA-11 | Sales playbook | Qualify, discover, demo, handle objections, run a pilot | Sales |
| IA-12 | Claim guardrails, known limits, facts and glossary | Check any claim before it is published | Everyone, especially agents |
| IA-13 | Industry data packs and market intelligence | Sell and explain the 19 packs: catalogue, recipes, market research and social listening value, custom packs | Sales, insights buyers, agents |

## Diagram: how the set fits together

```mermaid
flowchart TD
    IDX["IA-00 Index"] --> WHY["WHY: business layer"]
    IDX --> HOW["HOW: architecture layer"]
    IDX --> SELL["USE: sales layer"]
    WHY --> D1["IA-01 Value proposition"]
    WHY --> D2["IA-02 Benefits and outcomes"]
    WHY --> D3["IA-03 Differentiation"]
    WHY --> D4["IA-04 Capability catalog"]
    WHY --> D13["IA-13 Industry data packs"]
    HOW --> D5["IA-05 How it works"]
    HOW --> D6["IA-06 Technical architecture"]
    HOW --> D7["IA-07 Model pipeline"]
    HOW --> D8["IA-08 Data flow and privacy"]
    HOW --> D9["IA-09 Trust and governance"]
    HOW --> D10["IA-10 Automation"]
    SELL --> D11["IA-11 Sales playbook"]
    SELL --> D12["IA-12 Guardrails, facts, glossary"]
    D12 -. "checks every claim in" .-> D1
    D12 -.-> D11
    GUIDE[("Engineering system guide<br/>chapters 00 to 16, 90 to 93")] -. "source of truth for" .-> HOW
```

## Question finder

| If you are asked... | Go to |
|---|---|
| "What is IA, in one line?" | IA-01, The idea in one sentence |
| "Why should we buy it?" | IA-01, Nine reasons; IA-02 |
| "Why not just use ChatGPT, Claude or Gemini?" | IA-03 |
| "What can it make?" | IA-04, sections 9 and 10 |
| "What are the industry data packs?" | IA-13 |
| "Which pack fits this client?" | IA-13, pack catalogue and recipes |
| "How does IA help social listening?" | IA-13; IA-04 section 5 |
| "How does it know a quote is real?" | IA-09, the three rules |
| "Walk me through how a report is made." | IA-05, diagrams 1 and 2 |
| "Which AI models does it use?" | IA-07 |
| "Does our data leave the building?" | IA-08 |
| "How does it improve over time?" | IA-09, diagram 2 |
| "Can it research overnight?" | IA-10 |
| "What hardware do we need?" | IA-06, reference hardware |
| "How do we start?" | IA-11, the pilot |
| "What can't it do?" | IA-12, known limits |
| "Is this number safe to quote?" | IA-12, approved fact sheet |

## Reading paths

- **New business developer (60 minutes):** IA-01, IA-03, IA-13, IA-11, IA-12.
- **Preparing a demo:** IA-04, IA-05, IA-11 demo section.
- **Security review with a client:** IA-06, IA-08, IA-09.
- **Writing a proposal:** IA-01 boilerplate, IA-02, IA-11 proposal language, IA-12 fact sheet.

## Instructions for AI agents using this set as context

1. Treat IA-12 as binding: use only the approved facts and the "Say" wording.
2. For marketing or sales writing, follow IA-01's voice rules: gain first, then mechanism; no em-dash characters; no banned words.
3. For technical questions, answer from IA-05 to IA-10, and say when a detail is only in the engineering system guide.
4. For competitor comparisons, use IA-03 and keep its fairness rule and dates.
5. When a fact is not documented here, say so rather than guessing.

## Relationship to the engineering system guide

The original chapters (00 Start here through 15 Questions that span several parts, chapter 16 Data packs and industry intelligence (filed as claude/16-data-packs-and-industry-intelligence.md), recent changes, and generated references 90 to 93) describe IA Next Local function by function, written from and checked against the code. They remain the authority on exact behaviour, settings and routes. This IA set reorganizes that knowledge around why it matters to a business and how the pieces connect, and does not change any product fact.
