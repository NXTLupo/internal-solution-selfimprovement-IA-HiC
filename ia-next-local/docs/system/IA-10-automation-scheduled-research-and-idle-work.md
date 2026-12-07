# IA-10 Automation: scheduled research, the governor and idle-time work

> Audience: buyers who want always-current intelligence, operations leads, and AI agents explaining automation.
> Source of truth: system guide chapters 08 and 09.

## The business promise

**Set the question once. Read what changed over breakfast.**

IA turns research from a task someone must remember into a standing service. A topic watch runs on a schedule, reads only what is new since the last good run, files every new page in the Library, names the themes, and leaves a morning notice. While the machine is otherwise idle, IA also maintains its source index, repairs past reports and tests improvements to its own instructions. None of this adds usage cost.

## What can be scheduled

| Kind | What it does | Example request |
|---|---|---|
| Research refresh | Re-runs an engagement's research for the period since the last good run | "Refresh my latest research every Monday and tell me what changed" |
| Topic research | Researches a named topic with chosen data packs | "Every Monday and Thursday at 2 AM research retail AI news while I sleep" |
| Reddit listening refresh | Re-reads chosen subreddits for the new period | "Every Friday check r/college for what students say about AI" |
| Reminder | Leaves a notice at a set time | "Remind me tomorrow at 9 to check the pack" |
| Any tool | Runs another tool on a schedule | A weekly deck refresh from an engagement |

**Timing rules,** in the person's own time zone: once, daily, weekdays, weekly on chosen days, monthly, or every N hours. "While I sleep" keeps a run inside the sleep window (23:00 to 07:00 by default). Schedules can be made in plain words in the conversation (read by code, no model) or with a form in the Scheduled work panel.

## Diagram 1: one scheduled run

```mermaid
flowchart TD
    T["Scheduler tick every 30 seconds"] --> DUE{"Schedule due?"}
    DUE -- "No" --> T
    DUE -- "Yes" --> SW{"Marked while I sleep and outside the sleep window?"}
    SW -- "Yes" --> WAIT["Deferred to the window"]
    SW -- "No" --> GOV{"Governor: is the computer free?"}
    GOV -- "No: GPU busy or hot, on battery, person active, other work running" --> DEF["Run waits; reason shown in the panel"]
    DEF --> GOV
    GOV -- "Yes" --> WIN["Window: since the last good run plus 2 days (first run: 30 days)"]
    WIN --> FIRE["Full research pipeline, unattended<br/>packs, web, Reddit, YouTube, relevance gate, findings, themes"]
    FIRE --> FILE["New pages filed in the Library; engagement memory note"]
    FILE --> RES{"Outcome"}
    RES --> DONE["Done: findings and themes"]
    RES --> NN["Nothing new"]
    RES --> OK["Needs your OK: did not run"]
    RES --> FAIL["Failed or stopped (time limit 120 minutes)"]
    DONE --> NOTE["Notice: toast, browser notification, morning digest, panel history"]
    NN --> NOTE
    OK --> NOTE
    FAIL --> NOTE
```

## Delta research: only what is new

A scheduled research run looks only at the period since its last good run. The first run uses the last 30 days; later runs use the days since the last good run plus two, so a page published the evening after a run is not missed. Pages already held are not filed again. A run that finds too little new evidence ends as **nothing new**, not as a failure.

**Business meaning:** each morning's notice is about change, not a repeat of last week.

## The governor: research that respects the machine and the person

Before heavy scheduled work starts, the governor reads:

| Signal | Default limit |
|---|---|
| IA's own work: tasks, plan cards, approved media, instruction tests, model calls | Must be idle |
| Picture engine queue | Must be empty |
| Host graphics card utilization | Below 60 percent |
| Host graphics card temperature | Below 85 degrees C |
| Battery | On power, unless allowed |
| Container processor | Below 85 percent |
| The person's activity | No message in the last 10 minutes (when idle-only is on) |

The graphics reading comes from a small host script that writes a probe file every 20 seconds; a reading older than three minutes is not trusted. A second host helper keeps the computer awake while a run needs it, and an optional nightly wake timer can be registered at logon.

Only one heavy scheduled run happens at a time. "Run now" fires at once, because the person asked. Unattended runs never sit waiting on an approval: work that needs one ends as **needs your OK** with a notice.

**Depth at night:** runs marked "while I sleep" use deep research by default; other scheduled research uses fast depth.

## The idle pass: fourteen upkeep steps

About every ten minutes, when no task is running or queued, IA runs these steps in order. Each step has its own guard, so one failure does not stop the rest.

| # | Step | Business value |
|---|---|---|
| 1 | Library dates | Every stored source gets a date and a meaning vector |
| 2 | Pack feed probe | Slow feeds are tested alone and set aside for a week if they hang, so packs stay fast |
| 3 | Pack index | Data packs in use, plus three others in rotation, are re-read at most every 6 hours |
| 4 | Dreaming | A review of recent conversations proposes memory notes as approval cards |
| 5 | Skill canaries | Instruction versions on trial are kept or retired |
| 6 | Scorecard rescore | Older failed scorecards are scored again when checks change |
| 7 | Reviewer calibration | The reviewing model is compared with code and with people |
| 8 | Conversation notes | Expired notes are dropped |
| 9 | Noticed suggestions | Unanswered suggestions expire |
| 10 | Report repairs | Up to four finished reports per pass have figures moved into their sources' own words, with Undo |
| 11 | Lessons | Each lesson is judged on the reports written with it |
| 12 | Instruction tests | One waiting candidate is tested on past work when the machine is free |
| 13 | Skill re-check | Specialists are re-checked when their model changes |
| 14 | Model server check | A model-server update is checked before it is trusted |

## Diagram 2: who gets the graphics card

```mermaid
flowchart LR
    P["Person sends a message"] --> Y["Background call stops within about 1 second and gives the card back"]
    Y --> R["Person's reply runs first"]
    R --> Q{"Machine free again?"}
    Q -- "Yes" --> B["Background work starts again on a later idle pass"]
    Q -- "No" --> W["Background work keeps waiting"]
```

This rule was added after a live question waited 14 minutes behind a background instruction test. It now steps aside at once.

## What the person sees

The **Scheduled work** panel shows a live resource strip (what is using the computer and why work is waiting), every schedule with its next run in plain words, run history with outcomes and themes, a new-schedule form, settings (sleep window, governor limits, catch-up behaviour, night depth), and the **Learning on its own** section with lessons and instruction versions. A greeting the next morning mentions scheduled work that finished overnight.

## Proof point

The first real end-to-end scheduled research run, on a clinical topic, took 12 minutes and produced 27 findings from 14 sources with themes. The next idle pass repaired its report's six "number outside a quote" flags to zero on its own, with nothing deleted.

## Related documents

- IA-04 Capability catalog
- IA-09 Trust, verification and governance
