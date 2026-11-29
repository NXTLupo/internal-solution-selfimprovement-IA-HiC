# Scheduled deep research that runs while you sleep: plan (29 Nov 2026)

Owner's goal: analyze the loop-engineering research in `.claude/research/new research`, find what the scheduled-work
pipeline has not implemented, and build the plan that makes scheduled work in IA Next Local useful: scheduled research,
settings you can manage, notice when a run finishes, a guard against overloading the GPU and CPU, and runs at night
while you sleep.

## What the research says (read in full where it bears on scheduling)

**Harness Engineering (Barbaste et al., arXiv 2609.00006, 83 pages, eleven production harnesses).** Its "scheduling"
is mostly tool-call scheduling inside a turn, but its loop patterns are exactly the ones unattended work needs:
- Log-as-queue loop (OpenCode): the work queue is persisted, so the loop resumes across restarts.
- Leased jobs with retry backoff (Codex's background memory pipeline).
- Budgeted loop with stop-guards and eleven enumerated exit reasons (Hermes); cheap caps on wall-clock time and
  malformed responses even in the 100-line floor (Mini-SWE-Agent); Recommendation 18 says ship the cheap caps.
- Outer verification loop (OpenHands `/goal` judge, Hermes verify-on-stop): a judge outside the loop decides done.
- Background work returns a handle and re-enters as a fresh turn through a completion queue (Hermes); background
  results arrive as synthetic messages (OpenCode); workers report by notification (Claude Code).
- Headless runs auto-reject every ask (OpenCode); background agents' would-be prompts resolve to denials (Claude Code).
- Safety-partitioned scheduling (Gemini CLI): read-only work in parallel, mutations in sequence; rate limits per
  channel (OpenClaw).
- Model routing as runtime scheduling (Gemini CLI): the cheapest sufficient model per request, now including an
  on-device runtime.
- Policy as data with a floor that survives the most permissive mode (Hermes's hardline patterns, Recommendation 11).
- Multi-channel delivery (OpenClaw, Hermes: Telegram, Slack, Discord, WhatsApp...).

**The context-engineering talk (Anthropic Applied AI, transcript in the same folder)**: dreaming runs out of band, on
a schedule, over the day's work; memory is reviewed, not silently rewritten.

## Market check (29 Nov 2026)
- ChatGPT scheduled tasks (June 2026 redesign): a Scheduled page with next run, pause, resume, edit, delete; one-off
  and recurring; "check for changes and notify when there is a meaningful update"; push and email.
- Perplexity Tasks: recurring searches; email with a short summary and a link to the full thread; saved to history;
  ten tasks on Pro.
- Gemini scheduled actions: ten active; push notifications; pause without deleting.
- Manus Scheduled Tasks 2.0 (May 2026): daily, weekdays, weekly, monthly, custom and cron; recurring runs keep the
  task's context and a Project's files, skills and instructions; run history in a side panel and a calendar.
None of them has to share one graphics card with the person, none runs on the person's own computer at night, and
none researches only what is new since the last run. Those are the openings for a local deep-research agent.

## What exists today, and what is missing
Today (`ia_next/schedule.py`, 145 lines): a schedule is a stored tool call plus an interval of at least 15 minutes;
the next run is advanced before the call fires; failures back off 2, 4, 8 ... minutes and pause after five; creating
one needs an approval; the panel lists schedules with Pause and Resume only; the only way to create one is to ask the
model, which writes the tool's arguments as JSON.

Missing, checked in code on 29 Nov:
1. No times of day, days of the week or time zone: "every Monday at 2 am" or "tonight" cannot be expressed.
2. No idea of the person's night: nothing runs "while I sleep", and a missed run fires the moment the app starts.
3. No resource check: a due schedule fires while the person works, while a deck renders, or while the GPU is busy with
   another program. Measured at 20:25 UTC: the RTX 5090 Laptop GPU at 91 to 94 % and 86 °C, 98 W, with IA Next's
   own task list empty: Ollama's model server held 92 % (IA Next's idle pass was running a model call that
   `/api/busy` does not count), and ComfyUI and the ChatGPT app also held the card.
4. The container cannot see the host GPU (no nvidia-smi, and Windows processes are outside the Docker VM).
5. No run history: `last_result` keeps the start of the call, not how the work ended.
6. No notice when scheduled work finishes: the result is a task id; the Updates panel counts finished tasks without
   saying which were scheduled or what they found.
7. No "what is new since last time": a weekly refresh re-researches the same 30 days.
8. A scheduled call that needs an approval would wait at 3 am with nobody there.
9. No way to create, edit, run now or delete a schedule from the panel; no settings.
10. A defect found while reading: the scheduler's idle pass has failed every ten minutes since 28 Nov 06:45 UTC (244
    times, "unhashable type: 'dict'"). `verify.judge_vs_code` builds a set from `judge_failing`, which the report
    writer fills with whole judge items; the idle pass is one try block, so the six steps after it (conversation-note
    expiry, suggestion expiry, skill re-checks, the model-server check) have not run since.

## Verbalized sampling, round 1 (full distribution: what an assistant would usually build)
| Candidate | p |
|---|---|
| A cron-style form (frequency and time) and a list with pause, edit, delete | 0.30 |
| Email or push notification when a run completes | 0.22 |
| "Notify only when something meaningful changed" monitoring | 0.12 |
| A daily briefing preset (news on your topics each morning) | 0.10 |
| A calendar view of past and upcoming runs | 0.06 |

## Round 2 (deep tail, each under 0.05, distinct from round 1)
| Candidate | p | Differs by |
|---|---|---|
| A resource governor that reads the host GPU per process (Windows counters), VRAM, temperature, CPU and the person's activity, and defers heavy runs with a stated reason | 0.04 | mechanism: the machine itself, not the clock |
| A sleep window: runs marked "while I sleep" fire only in it; missed runs wait for the next window | 0.04 | time scope: the person's night |
| Delta research: each refresh researches only since the last good run, and the notice says what is new | 0.03 | data: only new evidence |
| Runs as leased, event-sourced records with enumerated exit reasons (done, nothing new, deferred, failed, needs your OK) | 0.03 | loop engineering: the paper's exits |
| Headless rule: an unattended run never waits on an approval; it is reported as "needs your OK" in the morning | 0.02 | safety floor |
| A morning digest: the first message after the sleep window names what ran overnight | 0.02 | delivery: a fresh turn, per Hermes |
| Keep the computer awake only while a scheduled run needs it (host script), never on battery | 0.02 | stakeholder: the laptop |
| Thermal guard for a laptop GPU (defer above a temperature) | 0.02 | stakeholder: the hardware |

## The anchored second pass (reinforcement inference)
Signals on round 1 + 2 as written: (a) the GPU guard depends on data the container cannot read; (b) a laptop sleeps,
so "midnight runs" fail silently unless the machine stays awake; (c) notification "when the page is closed" is not
possible from a local web page without a push service; (d) a schedule created by the model needs an approval, which
nobody grants at 3 am; (e) delta research could starve a run of evidence when little is new.
Revisions, kept or changed against each signal:
- (a) Keep the governor, and add a host probe: a small PowerShell script writes GPU totals, temperature, AC power and
  the top GPU processes (Windows "GPU Engine" counters) to a folder mounted read-only into the container. Without the
  probe the governor still uses what it can read (Ollama's loaded models, the picture engine's queue, IA Next's own
  model calls, container CPU) and says which sources it used.
- (b) Keep the sleep window; add a keep-awake host script that holds the computer awake only while IA Next reports a
  scheduled run due or running, on AC power only; registering it at logon is the owner's call.
- (c) Deliver where it can work: notices in the app (a toast and the Updates panel), browser notifications when the
  page is open in any tab, and the morning digest in the first small talk after the window. Email stays behind the
  approval floor (sending is an approval class).
- (d) A schedule the person creates on the panel or by asking in plain words is their own action and is active at
  once; a schedule the model proposes still needs an approval. Every unattended run is headless: an approval request
  becomes "needs your OK" on the run, never a wait.
- (e) Delta windows have a floor: the window is "since the last good run", at least one day; when too little is new,
  the run says so ("nothing meaningful since Monday") instead of failing.

## The plan (built in this order)
1. Fix the idle pass: `judge_vs_code` reads either shape; each idle step gets its own guard and its own error event.
2. Schedules with a calendar: once, daily, weekdays, weekly on chosen days, monthly, every N hours; a local time and
   the person's time zone (sent by the page); "while I sleep" runs in the sleep window. Kinds: research refresh (an
   engagement), topic watch (a subject with packs and the web), Reddit listening refresh, reminder, and any tool.
3. Runs as records (the paper's event-sourced, leased loop): queued, deferred (with the reason), running (task id),
   done, nothing new, failed, needs your OK, skipped (missed). A run left running across a restart is resolved from
   its task.
4. The resource governor for heavy kinds: IA Next's own work and background model calls, the picture engine queue,
   Ollama's loaded models, host GPU utilization, VRAM and temperature from the probe, container CPU, the person's
   activity (a message in the last few minutes); one heavy scheduled run at a time; deferral every few minutes with
   the reason shown, up to a deadline, then "skipped: the computer stayed busy".
5. Delta research: a refresh's window starts at the last good run; the notice counts new sources and themes.
6. Notices: a notices table, the toast and browser notification on the page, the Updates panel, and the morning
   digest in small talk.
7. Settings as data with a floor: sleep window, run-only-when-idle, GPU busy and temperature limits, CPU limit,
   catch-up policy for missed runs, night depth, browser notifications. Floor: unattended runs never send, delete,
   spend or change memory.
8. Plain-words creation in code: "every Monday at 2am refresh the research for X", "every night research Y while I
   sleep", "remind me tomorrow at 9 to review the deck"; the reply is a card with when it runs next and an edit link.
9. The Scheduled work panel: the live resource strip (what is using the GPU now), schedules with next run in local
   time, last outcome, history, Run now, Pause, Edit, Delete; New schedule; Settings.
10. Host scripts: the GPU probe and the keep-awake helper, with the compose mount for the probe folder.

## How we will know
- A due heavy run does not start while the GPU is above the limit, while a deck renders, or while the person chats;
  it starts when they clear, and the panel says why it waited.
- A "while I sleep" schedule never fires outside the window; a missed run waits for the next window.
- A refresh's window starts at the last good run; its notice names what is new.
- An unattended run never leaves a pending approval waiting; it reports "needs your OK".
- Every run has an exit reason; the idle pass reports each step separately; the 244-times error is gone.

## Build log (29 Nov)
Built, in the plan's order:
1. Idle pass fixed: `verify.judge_vs_code` reads whole judge items or criterion names; `schedule.idle_pass` runs each
   of the eleven steps under its own guard, logs a failing step by name, and keeps the last result
   (`/api/schedules/idle`). Live after the rebuild: all eleven steps "ok"; the 244-times error stopped.
2. `ia_next/schedparse.py`: rules (once, daily, weekdays, weekly on days, monthly, every N hours), local times across
   daylight changes, the sleep window (wrapping past midnight), plain descriptions, and reading requests in plain words.
3. `ia_next/schedule.py` rebuilt: kinds research_refresh, topic_watch, listening_refresh, reminder and tool; runs as
   records with exit reasons (queued, deferred, running, done, nothing_new, failed, needs_ok, stopped, skipped); the
   original form (the model's schedule_task, with its approval) still fires as before and now leaves a run record.
4. `ia_next/governor.py`: IA Next's own work and background model calls, the picture queue, Ollama's loaded models,
   the host GPU (utilization, temperature, battery, top processes) from the probe, container CPU, and the person's
   last message; reasons in plain words; sources it could not read are named. One heavy run at a time; deferral every
   five minutes up to max_defer_hours, then "skipped" with a notice.
5. Delta research: a refresh's window starts on the day of its last good run (pages already held are skipped);
   too little new evidence is "nothing new", not a failure; a run over max_minutes is stopped.
6. Notices: a table, a toast through the page's event stream, a browser notification when allowed and not held for the
   night, the morning digest in small talk (told once).
7. Settings as data: time zone (synced from the page), sleep window, idle-only, GPU busy and temperature limits, CPU,
   battery, missed-run policy, night depth, notifications. Floor: send, forget, delete and purge never run unattended.
8. Plain words in the conversation, in code: "every Monday at 2am research X while I sleep", "tonight research ...",
   "refresh the research for this engagement every week", "remind me tomorrow at 9 to ...".
9. The Scheduled work panel: the live resource strip (refreshed every 15 s), schedules with next run in local time,
   the last outcome or why it waits, Run now, Pause, Delete with a second tap, history; New schedule; Settings.
10. Host scripts: `scripts/gpu_probe.ps1` (one reading every 20 s to D:/ia-next-local-models/host-probe/gpu.json,
    mounted read-only at /host-probe), `scripts/keep_awake_for_schedules.ps1` (holds the computer awake only while a
    scheduled run is due or running, on AC unless allowed on battery), `scripts/register_schedule_helpers.ps1`
    (logon tasks under \IA Next\, optional nightly wake timer, -Unregister removes them).

Live checks: the probe read the RTX 5090 Laptop GPU (78.7 % average, 86.7 C, llama-server 95 % on top); the governor
held heavy work while IA Next's own background model call ran and named it; a reminder set for a minute ahead fired
and left its notice; a "while I sleep" research schedule moved to 11:00 PM and did not run early. QA schedules were
deleted, their notice marked told, and the QA engagement archived. Screenshots: panel, form, settings at 1280 and
400 px (no horizontal overflow after the fix), and the chat card.
Found during the build: a daily refresh got a one-day window that would miss pages published the evening after a run
(now the window includes that day); the settings column overflowed the sheet (grid min-content; fixed with
minmax(0, 1fr)); a reply lowercased "Monday" and "AM".
Tests: `tests/test_schedparse.py` (5), `tests/test_scheduled_work.py` (17); full suite 1119 passed, 24 skipped.
Open, the owner's call: registering the two helpers at logon (and the optional nightly wake timer).

### Owner, 29 Nov: "that deep research must extract themes, and fill the wiki/manifest/registry/library like any other"
Checked in code: scheduled runs (and the deep research that follows a web answer) call `agent.launch_research`, the
same path a plan card's research step takes, with no shortcut flag (collect_only, evidence_only, from_evidence,
analyse_only). So each run collects with the selected packs and the web, pulls findings, groups them into themes
(`studio.update_live_themes`), writes the themes into the engagement's memory (`remember_run`), files every new
source in the Library as passages with pointers (`secondbrain.file_locally`, vectors on the Library's embedding pass)
and sends them to HiC's wiki after the run (`archive_hic_later`: the wiki article, its manifest and URL index).
Added: the run record keeps the themes and how many pages it filed; the notice and the morning digest name the themes;
the panel's run line shows them. Tests pin the pipeline (no shortcut flags, Library filing on) and the themes in the
notice. Full suite 1121 passed, 24 skipped.

### End-to-end check on the owner's machine (29 Nov, after the helpers were registered)
- Helpers registered under Task Scheduler \IA Next\ (GPU probe and keep-awake running at logon, a 12:55 AM wake timer;
  Windows allows wake timers on AC). After the restart the panel read the GPU live (a 7 s old reading).
- A real one-off scheduled research run (PP405 hair loss drug clinical trials, the Men's Health pack) started on time
  through the governor (clear), ran 12 minutes and wrote its report: 27 findings from 14 sources, 6 verification checks
  passed. While it ran /api/schedules/awake said yes and the keep-awake helper reported holding the computer awake
  (its own status file; Windows lists power requests to administrators only); after the run it released it.
- Filing: the 14 kept sources became Library passages with pointers and all 14 went to HiC's wiki (its manifest and
  URL index); the engagement's memory got the run's themes; the notice named them.

Found by that run and fixed (each applies to every research run, not only scheduled ones):
- Themes: 25 of 27 findings counted as "stating a figure" because of product and trial codes (PP405, JXL069), phase
  and grade labels (Phase 2/3, Norwood IV-V) and calendar dates, so 7 of 8 themes had no allowed title and only one
  was shown. Names are no longer counted as figures; a theme whose claims all carry a statistic is titled by the
  claim's opening before it; titles never end on a connector or a half-said plan. The run now shows five themes.
- Library: the early reader files pages as they arrive, before the relevance check; the 15 pages the check then dropped
  as off the subject (prostate screening, a Bayer drug, GLP-1 warnings) stayed in the engagement's Library where chat
  could quote them. `secondbrain.unfile` now removes every source a run indexed and then dropped (evidence row,
  passages, Library card, pointer; only rows this run added). The live run was corrected with the same code: the
  engagement holds exactly the 14 kept sources; its themes, run record, notice and memory note were re-titled.
- The notice now says "N pages read and filed in the Library" (it said "29 new sources" beside "14 sources").
- The owner's terminal registration failed because the panel showed a relative script path; it now shows the full host
  path (IA_NEXT_HOST_DIR in the compose file) and says when the helpers are already running; the panel's live box shows
  what the keep-awake helper is doing.
Tests: full suite 1126 passed, 24 skipped (new: tests/test_library_unfile.py; more in tests/test_scheduled_work.py).
