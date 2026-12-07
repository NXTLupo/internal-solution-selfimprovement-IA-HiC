# Scheduled work: research on a schedule, the sleep window, the governor and notices

## In plain words

IA Next Local can do work at a set time without anyone asking again. A person can say "every Monday at 2am research retail AI news while I sleep", or fill in a small form, and the app saves a schedule. Every 30 seconds a background loop looks for schedules that are due. Before it starts heavy work such as research, a checker called the governor looks at the computer: is the graphics card busy or hot, is the laptop on battery, is the person typing, is other work running. If the computer is not free, the run waits and says why. When a run finishes, the app leaves a notice so the person can read what was found.

## Where this lives

| File | What it does |
|---|---|
| `ia_next/schedparse.py` | Time rules as data. Works out the next run time in the person's time zone, describes a rule in plain words, tests the sleep window, and reads a plain-words request such as "remind me tomorrow at 9". All in code. No model reads a time. |
| `ia_next/schedule.py` | The scheduler. Tables, settings, making and editing schedules, runs and their outcomes, the 30 second tick, catch-up of missed runs, notices, the morning digest, the resources view, the keep-awake answer, the idle pass and the background loop. |
| `ia_next/governor.py` | Decides whether the computer is free for a heavy scheduled run. Reads the host GPU probe file, the picture engine queue, the models Ollama holds, the container CPU, IA Next's own work and the person's recent messages. |
| `scripts/gpu_probe.ps1` | A Windows PowerShell script on the host. Writes the GPU reading to `gpu.json` every 20 seconds. |
| `scripts/keep_awake_for_schedules.ps1` | A host script. Asks the app every 60 seconds whether to keep the computer awake, holds it awake while needed, and writes `awake.json`. |
| `scripts/register_schedule_helpers.ps1` | Registers the two helper scripts as Windows Task Scheduler tasks at logon, with an optional nightly wake timer. |
| `ia_next/agent.py` (`_schedule_from_words`, `schedule_task` tool) | Turns a plain-words request in chat into a schedule at once. Also holds the model's `schedule_task` tool, which needs approval. |
| `ia_next/app.py` | The `/api/schedules...` routes, and the startup call `schedule.start_background(agent.execute_tool)`. |
| `ia_next/smalltalk.py`, `ia_next/personal.py` | Read `schedule.overnight()` so a greeting mentions scheduled work that finished. |
| `web/app.js` | The Scheduled work panel: `paintSchedules`, `resourceStrip`, `scheduleRow`, `newScheduleForm`, `scheduleSettings`, `scheduleCard`, `scheduleNoticeShown`, `syncScheduleTz`. |
| `ia-next-local.compose.yml` | Mounts `D:/ia-next-local-models/host-probe` read-only at `/host-probe` and sets `IA_NEXT_HOST_DIR`. |

## What a schedule is: the kinds of scheduled work

A schedule in IA Next Local is a kind of work plus a rule for when it runs. `schedule.KINDS` lists five kinds.

| Kind | What a run does | Tool behind it | Heavy |
|---|---|---|---|
| `research_refresh` | Researches an existing engagement again, only for the days since the last good run. | `start_research_report` | Yes |
| `topic_watch` | Researches a named subject on a schedule, in its own engagement, with the data packs chosen. | `start_research_report` | Yes |
| `listening_refresh` | Runs the engagement's last Reddit listening again for the days since the last run. | `start_social_analysis` | Yes |
| `reminder` | Leaves a notice. No work runs. | `reminder` (no tool call) | No |
| `tool` | Any agent tool with stored arguments, every N minutes. The original form, made by the model's `schedule_task`. | The stored tool | Only when the tool is in `HEAVY_TOOLS` |

"Heavy" means the run uses the local models for a long time. `schedule.HEAVY_KINDS` holds the three research kinds. `schedule.HEAVY_TOOLS` lists the heavy tools: `start_research_report`, `start_social_analysis`, `start_deck`, `start_journey_map`, `start_artifact`, `start_themes`, `start_prototype`, `start_audio_overview`, `start_datatable`, `start_diagram`. The function `_is_heavy` applies this test.

Some tools never run unattended. `schedule.NEVER_SCHEDULED` is `schedule_task`, `send_email`, `forget`, `delete_task`, `purge_task`. `_fire` marks a run of any of these as failed with the reason "<tool> never runs unattended". The agent's `schedule_task` handler also refuses `schedule_task`, `send_email` and `forget` with "cannot be scheduled".

## How a schedule rule works: frequencies, days and times

A schedule rule is a small dictionary defined in `schedparse.py`. The field `freq` is one of `schedparse.FREQS`: `once`, `daily`, `weekdays`, `weekly`, `monthly`, `hours`.

| Field | Used by | Meaning |
|---|---|---|
| `freq` | all | How often. |
| `time` | all except `hours` | "HH:MM" in 24 hour form. |
| `days` | `weekly` | A list of day numbers, Monday is 0, Sunday is 6. |
| `day` | `monthly` | Day of the month, 1 to 28. |
| `every` | `hours` | Run every N hours, 1 to 24. |
| `date` | `once` | "YYYY-MM-DD". |

`schedule.clean_rule` checks and normalizes a rule before it is saved. It rejects an unknown `freq`. It passes the time through `schedparse.parse_time`, so "1:00 AM" becomes "01:00". It keeps only valid weekly days and falls back to Monday. It clamps `every` to 1 through 24 and `day` to 1 through 28. It rejects a `once` rule whose date is not an ISO date with "a date such as 2026-12-01".

### How a typed time is read: parse_time

`schedparse.parse_time` reads a time from text and returns "HH:MM" or `None`. It checks in this order: the word "midnight" gives "00:00"; "noon" or "midday" gives "12:00"; a 12 hour time such as "2am", "2:30 pm" or "2 p.m."; a 24 hour time such as "14:05"; and last, "at 9" with no am or pm, read as 09:00, unless the number is followed by "days", "hours", "minutes" or "%".

### How the next run time is worked out: next_after

`schedparse.next_after(rule, tz, after_ts)` returns the next run strictly after a moment, as epoch seconds.

- For `hours`, it adds `every` times 3,600 seconds to the moment given.
- For `once`, it builds the date and time in the time zone and returns it only when it is still in the future. Otherwise it returns `None`.
- For the other frequencies it steps forward one day at a time, up to 400 days, from today's date at the rule's time. It returns the first candidate that is in the future and matches: any day for `daily`, Monday to Friday for `weekdays`, a listed day for `weekly`, the right day of the month for `monthly`.

The candidate is rebuilt as a wall-clock time in the zone on each step, so a 2:00 AM schedule stays at 2:00 AM across a daylight saving change. When a rule has no time, the default is "09:00".

### How a rule is described in plain words: describe and local_text

`schedparse.describe(rule, asleep)` writes the rule for the panel: "Every 6 hours", "Once, 2026-12-01 at 9:00 AM", "Every day at 1:00 AM", "Weekdays at 8:00 AM", "Every Monday, Thursday at 2:00 AM", "Monthly on day 1 at 1:00 AM". When the schedule is marked "while I sleep" it adds ", while you sleep". `schedparse.local_text(ts, tz)` writes the next run as "Today, 2:00 AM", "Tomorrow, 2:00 AM" or a short date such as "Mon Dec 7, 2:00 AM".

## How time zones work for schedules

Schedules run in the person's own time zone. `schedparse.zone(tz)` turns a zone name into a `ZoneInfo` and falls back to UTC when the name is unknown. The setting `tz` defaults to "UTC". When the page loads, `syncScheduleTz` in `web/app.js` reads the browser's zone from `Intl.DateTimeFormat().resolvedOptions().timeZone` and posts it to `/api/schedules/settings` when it differs from the saved one. `schedule.set_settings` accepts only a real IANA zone name such as America/Los_Angeles. Each schedule also stores the zone it was made in, in its own `tz` column. The new-schedule form sends the browser's zone with the request.

## The sleep window: runs "while I sleep"

The sleep window is the part of the night when the person lets heavy work run. The settings `sleep_start` and `sleep_end` default to "23:00" and "07:00". A schedule with `asleep` set runs only inside this window.

- `schedparse.in_window(local_dt, start, end)` returns true when a local time is inside the window. It handles a window that passes midnight.
- `schedparse.window_start_after(after_ts, tz, start, end)` returns the same moment when it is already inside the window, or the next moment the window opens.
- `schedule._into_window` wraps that function with the saved settings.

The window is applied in three places. When a schedule is made or edited, its first run time is moved into the window. When the tick advances `next_run`, the new time is moved into the window. When a pending run is about to start and the time is outside the window, the run becomes `deferred` with the reason "waiting for your sleep window" and its next try is set to the window's opening.

The sleep window also sets research depth. In `_call_for`, a research run of a schedule marked `asleep` uses the setting `night_depth` (default "deep"). A research run not marked `asleep` uses "fast".

## How a plain-words request becomes a schedule

A person can make a schedule by typing it in the conversation. `agent._schedule_from_words(said, turn_ctx)` runs early in a turn, before any model is called. It calls `schedparse.parse` with the saved time zone and the title of the engagement in focus. No model seat takes part: the request is read by regular expressions.

### What schedparse.parse accepts

`schedparse.parse(said, tz, now_ts, focus_title)` returns `None` for an empty message, a message over 300 characters, or a message that ends with a question mark. So "can you research this every Monday?" is not scheduled. It then decides the kind.

1. A message that starts with "remind me" is a `reminder`. The timing words are removed from the text and what is left becomes the reminder. A reminder is never marked `asleep`. The title is "Reminder: <text>".
2. Otherwise the message must contain a work word from `_WORK`: research, refresh, re-run, update, watch, monitor, track, check for, check on, look for, listen, scan or follow. Without one, nothing is scheduled.
3. The message must carry timing words. `rule_from` returns `None` when it finds no recurrence and no day.
4. When the message matches `_REFRESH` ("refresh the research", "update the report", "this engagement") and an engagement is in focus, the kind is `research_refresh`.
5. Otherwise `_subject` strips the timing words, day names, clock times and filler words. What is left is the topic of a `topic_watch`. When fewer than three characters are left and an engagement is in focus, the kind falls back to `research_refresh`.

### How timing words become a rule: rule_from

`schedparse.rule_from` reads the timing words.

- "Sleep" words (`_ASLEEP`): "while I sleep", "overnight", "at night", "nightly", "every night", "tonight" and similar set `asleep`.
- "every 6 hours" gives `hours` with that number, clamped to 1 through 24. "every hour" or "hourly" gives every 1 hour.
- "every weekday" or "weekdays" gives `weekdays`, default time 08:00.
- "every week" or "weekly" gives `weekly` on the listed days, or Monday.
- "every month" or "monthly" gives `monthly` on day 1.
- "every Monday" gives `weekly` on that day plus any other days in the same list.
- "every day", "daily", "every night", "every morning", "every evening" give `daily`. Morning defaults to 07:00 and evening to 18:00.
- With no recurrence, a day word such as "today", "tonight", "tomorrow", "on Friday" or "next Monday" gives a `once` rule. "Tonight at 1am" is read as after midnight, so the date is tomorrow.
- A time plus a sleep word with no day ("at 2am while I sleep") is read as tonight.

When no time is named, the default is 01:00 for a sleep schedule, 08:00 for a recurring day schedule and 09:00 for a one-off.

### How day lists are read

The days of a weekly rule come only from the timing phrase. `_DAY_LIST` matches "every Monday and Thursday" or "on Mon, Wed and Fri", and `_list_days` returns the day numbers. A code comment records why: before this, any word that started like a day counted, so "SAT scores", "satisfaction" or "monitor" added a day. `_DAY_WORDS` then removes full day names from the subject, so a watch on "retail AI news" every Monday and Thursday does not research "retail AI news Thursday". Abbreviations such as "SAT" or "Sun" stay in the subject because they can name a real topic.

### What the person sees after a plain-words schedule

`_schedule_from_words` calls `schedule.make` with `created_by="person"`. For a `topic_watch` it passes the data packs selected in the turn. The reply names the schedule, for example "The research is scheduled. Every Monday at 2:00 AM, while you sleep; next: Mon Dec 7, 2:00 AM." For research kinds it adds that each run looks only at what is new, waits while the computer is busy and leaves a notice. The chat shows a card (`scheduleCard` in `web/app.js`) with the title, the rule, the next run, a "Scheduled work" button and "Turn it off", which pauses the schedule. When `make` raises an error, the reply is "I could not schedule that: <reason>."

## How a schedule is made: make and create

There are two ways to make a schedule, and they differ in who acts.

### A schedule the person makes: schedule.make

`schedule.make` serves the panel form (`POST /api/schedules`) and plain words in chat. The schedule is active at once, because it is the person's own act. The steps:

1. The kind must be one of the four person kinds. `tool` is rejected.
2. `clean_rule` checks the rule.
3. For `research_refresh` and `listening_refresh`, the engagement must exist, or the error is "pick the engagement to refresh". For `listening_refresh`, the engagement must hold a finished `social` task, or the error is "this engagement has no Reddit listening to run again yet".
4. For `topic_watch`, the topic is trimmed to 160 characters and must be at least 3. When no engagement is given, a new one is created with the topic as its title and objective, and up to 8 chosen packs are saved in its settings.
5. For `reminder`, the text must be at least 2 characters.
6. `schedparse.next_after` gives the first run. When it is `None` the error is "that time has already passed". When `asleep` is set, the first run moves into the sleep window.
7. A row is inserted in `schedules` with status `active`, and a `schedule_created` event is logged.

### A schedule the model proposes: schedule.create and schedule_task

The agent has a tool named `schedule_task` with the inputs `tool`, `args_json` and `every_minutes`. It calls `schedule.create`. The interval is raised to at least 15 minutes. `create` asks `control.status_for("create_schedule", spec)`. Unless that exact schedule is already approved, it files an approval request of class `spend` with the text "Run <tool> every N minutes" and returns the pending approval. When the person approves it, the approval handler in `app.py` calls `schedule.create` again and the row is inserted with kind `tool`, no rule, and the title "<tool> every N minutes".

## What happens every 30 seconds: the tick

`schedule.tick(execute, now, check)` is the scheduler's main step. The background loop calls it every `TICK_SECONDS = 30`. It runs under a lock, in three parts.

### Part 1: settle running runs

`tick` first calls `_resolve`, which closes runs whose task has finished. This is covered below under outcomes. An error here is logged as a `scheduler_error` event and the tick continues.

### Part 2: turn due schedules into runs

`tick` selects every schedule with status `active` and `next_run` at or before now. For each one:

1. It advances `next_run` first. A code comment states the reason: a crash after this line cannot fire the same run twice. A rule schedule gets `next_after`, moved into the sleep window when `asleep`. A `once` schedule has no next time, so its status becomes `done`. A `tool` schedule gets now plus `every_minutes`.
2. A `tool` schedule fires at once, as in the first version, with no governor check.
3. For a rule schedule, the tick measures how late it is. Over `MISSED_GRACE` (30 minutes) late means the app or the computer was off. The catch-up setting then applies (next section).
4. When the schedule already has a run that is `queued`, `deferred` or `running`, a new run is recorded as `skipped` with the reason "the previous run had not finished".
5. Otherwise a new `queued` run is recorded.

### Part 3: start pending runs

`tick` then takes every `queued` or `deferred` run whose `next_try` has come, oldest due first.

1. When the schedule is paused or deleted, the run becomes `skipped`.
2. When the schedule is `asleep` and the time is outside the sleep window, the run is deferred to the window's opening.
3. For a heavy run, three more checks apply in order:
   - When more than `max_defer_hours` (default 6) have passed since the run was due, the run becomes `skipped` and a quiet notice says the computer stayed busy and it runs next time.
   - When another heavy scheduled run is running, the run is deferred for `DEFER_SECONDS` (5 minutes) with the reason "another scheduled run is running". One heavy run at a time.
   - The governor is asked. When it is not clear, the run is deferred for 5 minutes with the reason "waiting: " followed by the governor's reasons. The first deferral logs a `schedule_deferred` event.
4. A run that passes every check is fired by `_fire`.

## What happens to a run missed while the computer was off: catch-up

A run is "missed" when the tick finds it more than 30 minutes late (`MISSED_GRACE`). The setting `catch_up` decides what happens. It has three values, listed in `schedule.CATCH_UP`.

| Value | Panel label | What the tick does |
|---|---|---|
| `next_window` (default) | Runs in the next sleep window | For a schedule marked `asleep`, a `deferred` run is recorded with its next try at the next sleep window and the reason "missed while the computer was off: it runs in the next sleep window". A schedule not marked `asleep` is queued as normal. |
| `once` | Runs once when it can | The run is queued as normal and starts when the checks pass. |
| `skip` | Is skipped | A `skipped` run is recorded with the reason "missed while the computer or the app was off". |

Because `next_run` is advanced before anything else, several missed occurrences collapse into one. The schedule's next time is computed from now, not from each missed time.

## How one run starts: _call_for and _fire

`_fire(s, run, execute, now)` starts one run of a schedule. It first asks `_call_for` for the tool, the arguments and a label for the period. It then sets the run to `running` and records the label in `window_since`.

### What _call_for builds for each kind

For `research_refresh` and `topic_watch`, `_call_for` builds a full research brief:

- the goal: the stored topic, or the engagement's objective, or its title;
- the scope: "<goal>: what is new <period label>";
- the structure: "What is new first, then findings grouped by theme, each with its quoted evidence";
- the constraints: "Only what the sources say; every claim carries its source";
- the packs: the schedule's own packs, or the engagement's;
- the window: the period to research, from `currency.window("in the last N days")`;
- the depth: `night_depth` for a sleep schedule, "fast" otherwise;
- `budget_usd`: `config.TASK_SPEND_APPROVAL_USD` (3.00 by default);
- `new_research_confirmed: True`.

For `listening_refresh` it copies the brief of the engagement's last finished `social` task (query, subreddits, objective, limit, brand) and sets `start_date` and `end_date` to the new period. For `reminder` it returns the stored text. For `tool` it returns the stored tool and arguments.

### Delta research: only what is new since the last good run

A scheduled research run looks only at the period since the schedule's last good run. `_window_since(s, now)` returns the number of days. The first run uses 30 days. Later runs use the whole days since `last_good`, plus 2, with a minimum of 2. The extra days cover the day of the last run itself, so a page published the evening after a run is not missed. The window's `why` field says "since the last scheduled run" or "the first scheduled run: the last 30 days".

What the window changes in the pipeline: `agent.launch_research` copies a `window` that has a `since` date into the brief. `studio.research_lead` then uses that window as given and does not read a period from the words of the goal. The 90 day reach-back (`FILL_DAYS`) is off, because it applies only when no period was named. The window goes to the search planner through `providers.gemini_generate(window=...)`: `localsearch.grounded` tells the planner the date and the period, asks the search engine for the matching time range (`currency.search_range`) and drops dated results older than `since`. Dated pages and feed items older than `since` are left out as they are read (`currency.inside`). Undated pages are removed until the share of sources inside the window meets `currency.RESEARCH_BAR` (0.8). The Analyst's `in_period` reads only sources inside the same window. `currency.inside` compares a date with `since` only, so the window's `until` date is not checked. Pages the engagement already holds are not filed again (`secondbrain.known`), and `schedule._sources_of` counts only the new ones, which is how a run ends as `nothing_new`.

### What _fire does with the call

1. A tool in `NEVER_SCHEDULED` fails the run at once.
2. A reminder writes a notice of level `reminder` with the schedule's title and text, and the run is `done`.
3. For other work, `_fire` sets the turn context `store.TURN` to `{"request": "Scheduled: <title>", "packs": [...], "headless": True, "schedule": <id>}` for the length of the call.
4. For the two research kinds it calls `agent.launch_research(args)` directly. That starts the same research task a plan card starts. Other kinds go through `execute(tool, args)`, the agent's tool layer.
5. An exception becomes an error result.

Then `_fire` reads the result:

- A result with `approval: "pending"` makes the run `needs_ok`. The run does not wait. A notice of level `ask` says "<title> needs your OK. It did not run. Approve it in Approvals and it will start."
- A result with `error` goes to `_fail`.
- A result with a `task_id` leaves the run `running` with that task attached. `_resolve` closes it later. A `schedule_fired` event is logged.
- Any other result finishes the run as `done` at once.

On a good start, the schedule's `failures` count is reset to 0 and the result is saved in `last_result` (first 2,000 characters).

### Run now

The "Run now" button calls `schedule.run_now`. It makes a run with `heavy=False` and fires it at once. The code comment states the rule: it is the person's own act, so there is no idle or window check.

## Which models do scheduled work

The scheduler itself calls no model. `schedparse` reads times with regular expressions, and `schedule.tick`, the governor and notices are plain code. The work a run starts uses the same model seats as the same work started by hand. A scheduled research run is the standard research pipeline (`agent.launch_research`, then `studio`), which uses the seats in `config.SEATS` as described in the research chapter. The only model call in this area is the greeting that mentions finished scheduled work: `smalltalk.reply` uses `SEATS["orchestration"]["primary"]`, or `SEATS["fast"]["primary"]` when the app is busy.

## Run outcomes: how a run ends

Every firing of a schedule is a run, a row in `schedule_runs` with one status. `RUN_WORDS` in `web/app.js` gives the words shown on the panel.

| Status | Shown as | Meaning |
|---|---|---|
| `queued` | Waiting to start | Due, not yet checked or started. |
| `deferred` | Waiting | Waiting, with the reason: sleep window, another run, or the governor's reasons. |
| `running` | Running | Started. For task work, the task id is attached. |
| `done` | Finished | Finished with something to report. |
| `nothing_new` | Nothing new | Finished, and the period held nothing new. |
| `failed` | Did not finish | The call or its task failed. |
| `needs_ok` | Needs your OK | The call asked for an approval. It did not run. |
| `stopped` | Stopped | Stopped by the person, or stopped for running over the time limit. |
| `skipped` | Skipped | Missed, overlapped, paused, deleted, or waited longer than `max_defer_hours`. |

### How a finished task closes its run: _resolve

`_resolve(now)` runs at the start of every tick. It looks at each `running` run that has a task.

- When the task no longer exists, the run fails with "its task is gone".
- When the task is still queued or running and the run started more than the cap ago, `_resolve` calls `store.request_stop` on the task, marks the run `stopped` and leaves a notice. The cap is the schedule's `max_minutes`, or the setting `max_minutes` (default 120).
- When the task is `done`, `_resolve` builds the outcome: `sources` (the sources the task kept), `new_sources` (distinct URLs added to the engagement's `evidence` table since the task was created), `summary` (first 300 characters), `verdict` (from the task's last `scorecard` event: `passed` is true when no hard check failed, and `failing` names up to three failed checks), `themes` (up to 6 from `studio.live_summary`), and `filed` (the count of evidence rows added, plus any `library_file_skipped`, `second_brain_archive_skipped` or `stage_failed` events).
- A finished research report with zero new sources ends as `nothing_new`, with a quiet notice "<title>: nothing new".
- Any other finished task ends as `done`. The notice body says how many pages were read and filed in the Library, names up to 4 themes, then gives the summary.
- When the task failed with an error containing "too few to build on" or "could be read on this subject", the run ends as `nothing_new` and the notice says it tries again next time. This counts as a good run.
- A task the person stopped ends the run as `stopped`. Any other failure goes to `_fail` with a notice "<title> did not finish".

`_finish` with `good=True` sets the schedule's `last_good` to now and resets `failures`. `last_good` is what the next run's delta window is measured from.

## What happens when a run fails: _fail and backoff

`_fail(s, run, error, now)` counts failures in a row on the schedule.

- At `MAX_FAILURES = 5` in a row, the schedule's status becomes `paused`, a `schedule_paused` event is logged, and a notice says "<title> paused. It failed 5 times in a row: <error>. Resume it on Scheduled work."
- Below that, the backoff is `min(60, 2 ** failures)` minutes: 2, 4, 8, then 16. For a `tool` schedule (no rule), `next_run` is set to now plus the backoff. A rule schedule keeps its calendar time: its next run is the next time the rule names. A `schedule_failed` event records the retry delay.
- The run is marked `failed` with the first 400 characters of the error.

Resuming a paused schedule (`set_status(sid, "active")`) resets `failures` to 0. A resumed rule schedule is rescheduled to its next rule time. It does not run at once.

## The governor: is the computer free for heavy work

The governor is the check that decides whether a heavy scheduled run may start now. It lives in `ia_next/governor.py`. The module's header records why it exists: on the afternoon it was written, the laptop's GPU was measured at 91 to 94 percent busy and 86 C while IA Next's task list was empty. A research run started then would have queued behind other programs and heated the laptop more.

`governor.readings()` gathers six readings and caches them for 20 seconds, so the panel and the scheduler share one reading.

### The host GPU probe reading

The app runs in a Docker container, which cannot see the Windows GPU. `governor.host_probe()` reads `/host-probe/gpu.json`, the file written by `scripts/gpu_probe.ps1`. The folder can be changed with the environment variable `IA_NEXT_HOST_PROBE`. A reading older than `PROBE_FRESH = 180` seconds is treated as missing. The function adds `age_s`, the age of the reading in seconds.

### The keep-awake helper's status

`governor.awake_helper()` reads `/host-probe/awake.json`, written by `scripts/keep_awake_for_schedules.ps1`. It returns `held`, `wanted` and `age_s`, or `None` when the file is missing or older than 180 seconds. This is shown on the panel. It is not part of the decision.

### The picture engine queue

`governor._picture_queue()` asks ComfyUI at `config.COMFY_URL + "/queue"` with a 3 second timeout. It returns the count of running plus pending jobs, or `None` when the engine cannot be reached.

### The models Ollama holds

`governor._ollama_loaded()` asks `config.OLLAMA_URL + "/api/ps"` and returns each loaded model's name and video memory in GB. The panel shows this as "Models loaded". `check` does not turn it into a reason to wait.

### The container CPU

`governor._cpu()` uses `psutil.cpu_percent(interval=0.4)`. This measures the CPU inside IA Next's container, and the panel says so. `psutil` is not listed in `requirements.txt`, and the `Dockerfile` installs only that file. So unless another package brings `psutil` in, the import fails, `_cpu()` catches the error and returns `None`, and the CPU is listed as not visible. The CPU reading is never a reason to wait.

### IA Next's own work: ia_work

`governor.ia_work()` lists the app's own work in flight. Each item is marked foreground or background.

| Source | Item | Background |
|---|---|---|
| Tasks with status `queued`, `running` or `stopping` | "<kind> (<status>)" | Only for the kinds in `hicmigrate.BACKGROUND_KINDS`: `dreaming`, `skill_check`, `model_check` |
| A plan with status `running` | "a plan card running" | No |
| `media.inflight()` | "an approved picture or video" | No |
| `skills.eval_running()` | "testing new instructions on past work" | Yes |
| `lanes.snapshot()` card lane, excluding `embed` | "a model call (...)" | Yes. Added only when no foreground item is listed. |

### The person's recent activity: person_active

`governor.person_active(minutes)` reads the newest `user_message` event. It returns true when the person sent a message within the last `minutes`.

### How check decides, and the reasons it gives

`governor.check(settings)` returns `clear`, `reasons`, `readings`, `sources` and `missing`. A run may start only when `reasons` is empty. The reasons are written in plain words and shown on the panel and on the waiting run.

| Condition | Reason text |
|---|---|
| Foreground work in `ia_work` | "IA Next is busy with ..." (up to 3 items) |
| Only background work | "IA Next's background work is using the model (...)" |
| Picture queue above zero | "the picture engine has N jobs queued" |
| GPU utilization at or above `gpu_busy_pct` (60) | "the GPU is N% busy (top processes)" |
| GPU temperature at or above `gpu_temp_c` (85) | "the GPU is at N C" |
| On battery and `run_on_battery` is off | "the computer is on battery" |
| CPU at or above `cpu_pct` (85) | "the CPU is N% busy" |
| `idle_only` is on and the person wrote within `active_minutes` (10) | "you sent a message in the last N minutes" |

The top GPU processes named in the reason are up to three with at least 5 percent each. A reading the container cannot make is never guessed. It is added to `missing` with its name: "the picture engine", "the host GPU (start scripts/gpu_probe.ps1 to let IA Next see it)" or "the CPU". A missing reading does not block a run.

## The host helper scripts

Three PowerShell scripts run on the Windows host, outside Docker.

### scripts/gpu_probe.ps1: the GPU reading

This script writes one JSON file, `gpu.json`, to `D:\ia-next-local-models\host-probe` every 20 seconds (`-IntervalSeconds`). It reads `nvidia-smi` three times 400 ms apart and averages the utilization. It records `ts`, `util_pct`, `mem_used_mb`, `mem_total_mb`, `temp_c`, `power_w`, the card's name, `on_battery`, `battery_pct`, and `top`: the five processes using the GPU most, from Windows' "GPU Engine" performance counters. It writes to a temporary file and then moves it into place, so the container never reads a half-written file. `-Once` writes a single reading and exits. The script's header says it reads nothing else and sends nothing anywhere.

### scripts/keep_awake_for_schedules.ps1: awake only while needed

A laptop that sleeps at night runs nothing at night. Every 60 seconds this script calls `GET http://127.0.0.1:9460/api/schedules/awake`. When the answer says `awake` is true, and the computer is on power or `on_battery_too` is true, it calls the Windows function `SetThreadExecutionState` with `ES_CONTINUOUS` and `ES_SYSTEM_REQUIRED`. That keeps the system awake. The screen may still turn off. When nothing is due it releases the hold and the computer sleeps as usual. When the app cannot be reached, it does not hold the computer awake. Each loop it writes `awake.json` with `ts`, `held` and `wanted`.

`schedule.awake_needed` gives the answer. It is true when any run is `running` or `queued`, when a `deferred` run's next try is within 20 minutes, or when an active schedule that is not a reminder is due within 20 minutes.

### scripts/register_schedule_helpers.ps1: start the helpers at logon

This script registers Task Scheduler tasks in the folder `\IA Next\` for the current user, with limited rights and no administrator rights. "GPU probe" and "Keep awake for scheduled work" start at logon, hidden, and are started at once. With `-WakeAt 00:55` it adds "Wake for scheduled work", a daily task with the wake-to-run setting that starts the keep-awake script at that time, with an 8 hour limit. The script notes that Windows wakes the computer only on AC power when "Allow wake timers" is on. `-Unregister` removes all three tasks.

`schedule.helper_command()` builds the command the panel shows. It uses the environment variable `IA_NEXT_HOST_DIR` so the script path is the full host path, with `-WakeAt 00:55`.

## Notices: how the person learns that scheduled work finished

A notice is a row in `schedule_notices` written by `schedule.notice(s, run, level, title, body, task_id)`. The title is cut to 200 characters and the body to 600. Each notice also logs a `schedule_notice` event.

| Level | Written when |
|---|---|
| `done` | A run finished with results. |
| `quiet` | Nothing new, or a run skipped after waiting too long. |
| `failed` | A run did not finish, was stopped for running over time, or the schedule was paused after 5 failures. |
| `ask` | A run needs the person's approval. |
| `reminder` | A reminder fired. |

### What the page does with a notice

The page listens to the event stream. For a `schedule_notice` event newer than the page load, `scheduleNoticeShown` fetches the notice from `/api/schedules/notices` and shows a toast with the title. The toast's button is "Open" when the notice has a task, or "Scheduled work" otherwise. It also shows a browser notification when four things hold: the setting `notify_browser` is on, the server does not report `quiet`, the browser has granted permission, and the page is not visible. `quiet` is true when `quiet_notices_at_night` is on and the local time is inside the sleep window.

A notice shows in three places only: the toast, the browser notification and the next greeting. The page keeps no list of notices. The Updates panel (`paintUpdates`, fed by `GET /api/digest`) does not show them: its rows are finished work, work that did not finish, approvals waiting, paused schedules and memory notes to review. The Scheduled work panel shows each run's outcome on the schedule's card and in its History, read from `schedule_runs`, not from the notices. The page never calls `POST /api/schedules/notices/seen`, so the `seen` column stays 0 unless another client sets it. A notice raised while the page was closed gets no toast later, since `scheduleNoticeShown` acts only on events newer than the page load.

### The overnight digest in a greeting

`schedule.overnight()` returns up to 6 notices that have not yet been told in a conversation, leaving out level `ask`, and marks them as told. `smalltalk.reply` calls it when personalization is not off. `personal.context_lines` adds the line "Scheduled work that finished since they last looked (mention it first, briefly)" with each title and body. So the first greeting after a night of runs mentions them once. `GET /api/digest` does not return notices. It lists paused schedules (`paused_schedules`), and the Updates panel shows them as one row, "N schedules paused", with a "Review" button that opens the Scheduled work panel.

## The Scheduled work panel in the page

The Scheduled work panel is drawn by `paintSchedules` in `web/app.js`. It loads `/api/schedules` and `/api/schedules/resources` together and builds five parts.

### The live resource strip: resourceStrip

The top of the panel shows what is using the computer. Its headline is "Clear: a scheduled run could start now" or "A scheduled run would wait: <first reason>", with other reasons after "Also:". Below are rows: GPU (percent busy, temperature, memory used of total, top processes, "on battery"), CPU, IA Next's own work, Pictures, Models loaded, the Sleep window with its time zone and ", now" when inside it, and Keep awake ("holding the computer awake for scheduled work", "ready; nothing scheduled is due" or "the helper is not running"). Readings the app cannot make appear after "Not visible:". The strip refreshes every 15 seconds while the panel is open.

### One card per schedule: scheduleRow

Each schedule is a card with its kind (`KIND_WORDS`), "Next: <local time>" or "Paused" or "Finished", the title, the rule in words, and a status line. The status line shows the pending run and its reason when there is one, or "Last: <outcome>" with the count of new sources and up to three themes. The buttons are "Run now" (or "Run again" for a finished one-off), "Pause" or "Resume", and "Delete", which asks "Delete it?" and needs a second click within 4 seconds. "History" loads the last 20 runs from `/api/schedules/{id}` when opened. Each run with a task has an "Open" button.

### The new schedule form: newScheduleForm

The form offers "Research a subject", "Refresh an engagement", "Reddit listening" and "Reminder". It then asks how often (Once, Every day, Weekdays, Weekly, Monthly, Every few hours), the days for weekly, the interval for hours (1, 3, 6 or 12), the time (default "1:00 AM") and a date for a one-off (default tomorrow). The switch "Only while I sleep" is on by default and hidden for reminders. A monthly schedule made on the form runs on day 1. "Schedule it" posts to `/api/schedules` with the browser's time zone and, for a subject, the packs selected on the page.

### Settings: scheduleSettings

The Settings section saves each change to `/api/schedules/settings` as soon as it is made. It holds the sleep window's start and end, the idle-only switch, GPU busy limit (40, 60, 80 or 95 percent), GPU temperature limit (80, 85 or 90 C), what happens to a missed run, night research depth, browser notifications (the page asks the browser for permission first), holding notifications during the sleep window, and running on battery. It also shows the helper command with a Copy button and a line that says whether the GPU probe is running and how old its reading is.

### Learning on its own

The last section, drawn by `learningEl`, reports the idle pass from `/api/schedules/idle`: when it last ran and how many steps ran. The lessons and instruction changes it lists belong to the self-improvement chapters.

## The idle pass, in summary

The idle pass is the app's own upkeep, run by the same background loop when no task is running or queued. `schedule._idle_steps` lists 14 named steps: library dates, pack feed probe, pack index, dreaming, skill canaries, scorecard rescore, judge calibration, conversation notes, noticed suggestions, report repairs, lessons, instruction tests, skill re-check and model server check. `schedule.idle_pass` runs each step inside its own guard. A step that fails is logged by name as a `scheduler_error` event and the rest still run. A code comment records why: one guard around all the steps once hid a failing calibration check for 36 hours, and the steps after it never ran. The result of the last pass is saved in the `prefs` table under `idle_pass_last` and served by `GET /api/schedules/idle`. What each step does is covered in the chapters on its own module.

## The background loop and its timing

`schedule.start_background(execute)` is called once at app startup from `app.py` with `agent.execute_tool`. It starts one daemon thread named `ia-next-scheduler`. The loop:

1. calls `tick`, and logs any error as `scheduler_error`;
2. counts the tick;
3. on every 20th tick (`EMBED_RETRY_TICKS`, about every ten minutes) calls `secondbrain.embed_pending`, which retries pages archived while the embedder was down;
4. on the tick after that (count modulo 20 equals 1, which includes the very first tick), runs `idle_pass` when no task is `running` or `queued`;
5. sleeps 30 seconds.

A second call to `start_background` does nothing.

## What is stored and where

Scheduled work is stored in the app's SQLite database (the same `store.conn()` as tasks), not in engagement folders.

| Table | Columns that matter | What it holds |
|---|---|---|
| `schedules` | `id`, `kind`, `title`, `tool`, `args_json`, `rule`, `tz`, `asleep`, `engagement_id`, `every_minutes`, `next_run`, `status`, `failures`, `last_error`, `last_result`, `last_good`, `created_by`, `max_minutes` | One row per schedule. Status is `active`, `paused`, `done` or `deleted`. A deleted schedule keeps its row. |
| `schedule_runs` | `id`, `schedule_id`, `status`, `reason`, `due`, `next_try`, `started`, `finished`, `task_id`, `window_since`, `outcome`, `deferrals`, `heavy` | One row per firing. `outcome` is JSON. |
| `schedule_notices` | `id`, `ts`, `schedule_id`, `run_id`, `level`, `title`, `body`, `task_id`, `seen`, `told` | One row per notice. `seen` is set by the page, `told` by the greeting. |
| `prefs` | key `schedule_settings`, key `idle_pass_last` | The saved settings and the last idle pass result, as JSON. |

`schedule._db` creates the tables when needed and adds the newer columns to a `schedules` table made by the first version. The files a run produces (reports, sources, evidence) are stored by the task it starts, as described in the research chapter. Two files sit on the host and are read by the container: `gpu.json` and `awake.json` in `D:\ia-next-local-models\host-probe`, mounted read-only at `/host-probe`.

Events logged by this area: `schedule_created`, `schedule_updated`, `schedule_active`, `schedule_paused`, `schedule_deleted`, `schedule_settings`, `schedule_fired`, `schedule_deferred`, `schedule_failed`, `schedule_notice` and `scheduler_error`.

## Settings and constants

Settings are saved by `schedule.set_settings`, which accepts only known keys and checks each one. The defaults are in `schedule.SETTINGS_DEFAULT`.

| Setting | Default | Allowed | What it decides |
|---|---|---|---|
| `tz` | "UTC" | An IANA zone name | The time zone rules and the sleep window use. Set by the page from the browser. |
| `sleep_start` | "23:00" | Any time `parse_time` reads | When the sleep window opens. |
| `sleep_end` | "07:00" | Any time `parse_time` reads | When the sleep window closes. |
| `idle_only` | true | true or false | Heavy runs wait while the person is active. |
| `active_minutes` | 10 | 0 to 120 | How recent a message counts as active. |
| `gpu_busy_pct` | 60 | 10 to 100 | GPU utilization at or above this makes a run wait. |
| `gpu_temp_c` | 85 | 60 to 100 | GPU temperature at or above this makes a run wait. |
| `cpu_pct` | 85 | 10 to 100 | Container CPU at or above this makes a run wait. |
| `run_on_battery` | false | true or false | Allows heavy runs, and the keep-awake hold, on battery. |
| `catch_up` | "next_window" | `next_window`, `once`, `skip` | What happens to a run missed while the computer was off. |
| `night_depth` | "deep" | `fast`, `deep` | Research depth for sleep schedules. |
| `max_defer_hours` | 6 | 1 to 24 | How long a heavy run waits before it is skipped. |
| `max_minutes` | 120 | 10 to 600 | How long a scheduled task may run before it is stopped. |
| `notify_browser` | false | true or false | Browser notifications for notices. |
| `quiet_notices_at_night` | true | true or false | Holds browser notifications during the sleep window. |

| Constant | Value | Where | What it decides |
|---|---|---|---|
| `TICK_SECONDS` | 30 | `schedule.py` | Seconds between ticks. |
| `MAX_FAILURES` | 5 | `schedule.py` | Failures in a row before a schedule is paused. |
| `EMBED_RETRY_TICKS` | 20 | `schedule.py` | Ticks between embed retries and between idle passes (about ten minutes). |
| `MISSED_GRACE` | 1,800 s | `schedule.py` | Lateness beyond which a run counts as missed. |
| `DEFER_SECONDS` | 300 s | `schedule.py` | Wait before a deferred heavy run is checked again. |
| Minimum interval | 15 minutes | `schedule.create` | Shortest interval for a model-proposed `tool` schedule. |
| Backoff | `min(60, 2 ** failures)` minutes | `schedule._fail` | Retry delay for a failed `tool` schedule. |
| First window | 30 days | `schedule._window_since` | Period of a schedule's first research run. |
| Later windows | days since last good run + 2, minimum 2 | `schedule._window_since` | Period of each later run. |
| `ahead_minutes` | 20 | `schedule.awake_needed` | How far ahead a due run keeps the computer awake. |
| `PROBE_FRESH` | 180 s | `governor.py` | How long a host reading stays usable. |
| `PROBE_DIR` | `/host-probe` (`IA_NEXT_HOST_PROBE`) | `governor.py` | Where the container reads the host files. |
| `cache_seconds` | 20 | `governor.readings` | How long one set of readings is reused. |
| HTTP timeouts | 3 s | `governor._picture_queue`, `_ollama_loaded` | Timeout for the picture engine and Ollama calls. |
| `IntervalSeconds` | 20 | `gpu_probe.ps1` | Seconds between GPU readings. |
| `IntervalSeconds` | 60 | `keep_awake_for_schedules.ps1` | Seconds between keep-awake checks. |
| `-WakeAt` | 00:55 in the panel's command | `schedule.helper_command` | The nightly wake time. |
| Request length | 300 characters | `schedparse.parse` | Longest message read as a schedule request. |
| Strip refresh | 15 s | `paintSchedules` | How often the panel's live strip reloads. |

## API routes

| Method | Path | What it does |
|---|---|---|
| GET | `/api/schedules` | Every schedule that is not deleted (as `schedule.view`), the settings, and the four person kinds. |
| POST | `/api/schedules` | Makes a schedule from the panel (`schedule.make`, active at once). Body: `kind`, `rule`, `title`, `args`, `asleep`, `engagement_id`, `tz`. Returns 400 with the reason on a bad request. |
| GET | `/api/schedules/settings` | The settings. |
| POST | `/api/schedules/settings` | Changes settings. Unknown keys are ignored. A bad value returns 400. |
| GET | `/api/schedules/resources` | The governor's reading: `clear`, `reasons`, `sources`, `missing`, `readings`, the sleep window, the helper command and the keep-awake status. |
| GET | `/api/schedules/notices?after=&unseen=` | Up to 30 notices newer than an id, plus `quiet` and `notify_browser`. |
| POST | `/api/schedules/notices/seen` | Marks up to 200 notice ids as seen. An empty list marks every unseen notice. |
| GET | `/api/schedules/awake` | For the host helper: `awake` and `on_battery_too`. |
| GET | `/api/schedules/idle` | The last idle pass: time, each step's result, and what steps reported. |
| GET | `/api/schedules/{sid}` | One schedule and its last 20 runs. 404 when missing or deleted. |
| POST | `/api/schedules/{sid}/edit` | Changes `title`, `rule`, `asleep` or `args` (only `topic`, `packs`, `text`). A new rule or `asleep` value reschedules the next run. |
| POST | `/api/schedules/{sid}/pause` | Pauses the schedule. |
| POST | `/api/schedules/{sid}/resume` | Makes it active, resets failures, sets the next run from the rule. |
| POST | `/api/schedules/{sid}/run` | Runs it now, with no governor or window check. Returns the schedule and its last 3 runs. |
| POST | `/api/schedules/{sid}/delete` | Marks it deleted and skips its queued and deferred runs. |
| GET | `/api/digest` | Not under `/api/schedules`, but lists paused schedules for the "since you last looked" summary. |

## Known limits and failure handling

- **A crash cannot fire a run twice.** The tick advances `next_run` before it records or fires a run.
- **One error does not stop the loop.** An error in `tick`, in `_resolve`, in the embed retry or in an idle step is logged as a `scheduler_error` event and the loop continues.
- **Overlap is skipped, not queued.** When a schedule's last run is still queued, deferred or running at its next time, the new occurrence is recorded as `skipped`.
- **Heavy runs go one at a time.** A second heavy run waits in 5 minute steps.
- **A long wait ends in a skip.** A heavy run that has not started `max_defer_hours` after it was due is skipped with a notice. The count starts from the run's original due time. A missed run that was deferred to a sleep window opening later than that limit is therefore skipped by the same check when the window opens.
- **Missing readings do not block.** When the GPU probe is not running, the governor cannot see the GPU, lists it as not visible, and decides from the other readings. The same holds for the picture engine and the CPU.
- **The CPU reading is the container's**, not the whole computer's. `psutil` is not in `requirements.txt`. Whether another package installs it in the image cannot be settled from this repository, so the CPU row may always read "not visible".
- **Loaded models are shown, not judged.** The Ollama list appears on the panel. It is not a reason to wait.
- **"Run now" skips the checks.** It ignores the governor and the sleep window.
- **`tool` schedules skip the governor.** A model-proposed interval schedule fires at once when due, even for a heavy tool.
- **Unattended runs never wait on a prompt.** A call that needs approval becomes `needs_ok` with a notice. Tools in `NEVER_SCHEDULED` never run.
- **Repeated failure pauses a schedule.** Five failures in a row pause it until the person resumes it. The backoff delay applies only to `tool` schedules.
- **A run has a time limit.** A scheduled task still going after `max_minutes` is asked to stop and its run is marked `stopped`.
- **The computer must be awake.** Night runs need the keep-awake helper, and waking from sleep needs the wake timer and AC power. With the app off or the computer asleep, the run is handled by the catch-up setting at the next tick.
- **Plain-words requests are narrow by design.** A message over 300 characters, a question, or a message without a work word and a timing word is not read as a schedule. It goes on to the normal conversation.
- **Monthly schedules stop at day 28**, and the form always uses day 1.
- **Time zone fallback.** An unknown zone name is read as UTC by `schedparse.zone`. The settings route rejects such a name.

## Questions this chapter answers

**How do I schedule research in plain words?**
Type a request with a work word and a time, such as "every Monday at 2am research retail AI news while I sleep". `agent._schedule_from_words` reads it with `schedparse.parse` and makes the schedule at once, with no model call.

**What kinds of scheduled work are there?**
Five: `research_refresh`, `topic_watch`, `listening_refresh`, `reminder` and `tool`. The first three are heavy and wait for the governor.

**How often does the scheduler look for due work?**
Every 30 seconds (`TICK_SECONDS`). The loop is a background thread started at app startup by `schedule.start_background`.

**What is the sleep window?**
The hours when heavy work may run for schedules marked "while I sleep", 23:00 to 07:00 by default. A run due outside it waits with the reason "waiting for your sleep window".

**What is the governor?**
`governor.check` in `ia_next/governor.py`. It decides whether the computer is free for a heavy scheduled run and gives its reasons in plain words.

**Why is my scheduled run waiting?**
The run's reason says why: your sleep window, another scheduled run, or the governor's reasons such as "the GPU is 91% busy" or "you sent a message in the last 10 minutes". The panel's top strip shows the same reasons live.

**How does the app in Docker see the GPU?**
It cannot see it directly. The host script `scripts/gpu_probe.ps1` writes `gpu.json` every 20 seconds to a folder mounted read-only at `/host-probe`, and the governor uses the reading while it is under 180 seconds old.

**What happens when the GPU probe is not running?**
The governor lists the host GPU as not visible and decides from the other readings. It never guesses a reading.

**Does a scheduled refresh research everything again?**
No. `_window_since` limits the run to the days since the last good run plus 2, and the first run uses the last 30 days. Pages the engagement already holds are skipped.

**What does "nothing new" mean on a run?**
The research finished with zero new sources in the period, or failed because too little new evidence could be read. It counts as a good run, and the next window starts from it.

**What happens when the computer was off at the scheduled time?**
A run more than 30 minutes late is missed. The `catch_up` setting decides: run in the next sleep window (the default for sleep schedules), run once when possible, or skip.

**What happens when a scheduled run fails?**
The schedule counts the failure. After 5 failures in a row it is paused and a notice says so. Resuming it resets the count.

**Can a scheduled run send email or delete things?**
No. `schedule.NEVER_SCHEDULED` blocks `schedule_task`, `send_email`, `forget`, `delete_task` and `purge_task`. A call that needs approval is reported as "Needs your OK" and does not run.

**Does the model need my approval to schedule something?**
Yes. The model's `schedule_task` tool files an approval of class `spend`. A schedule you make yourself on the panel or in plain words is active at once.

**How do I know a night run finished?**
The run leaves a notice. The page shows a toast, a browser notification when allowed and not held for the night, and the next greeting mentions it once through `schedule.overnight`.

**How does the laptop stay awake for night runs?**
`scripts/keep_awake_for_schedules.ps1` asks `/api/schedules/awake` every 60 seconds and holds the computer awake only while a run is running, queued or due within 20 minutes. On battery it holds only when "Run heavy work on battery" is on.

**How do I install the host helpers?**
Run the command shown under Settings on the Scheduled work panel. It runs `scripts/register_schedule_helpers.ps1 -WakeAt 00:55`, which registers the GPU probe, the keep-awake helper and a nightly wake timer for your user.

**Which model reads the time in my request?**
None. `schedparse.parse_time` and `rule_from` use regular expressions. The scheduler and the governor call no model.

**How deep is research that runs at night?**
A schedule marked "while I sleep" uses the `night_depth` setting, "deep" by default. Other scheduled research uses "fast".

**How long can a scheduled run take?**
Up to `max_minutes`, 120 by default. After that `_resolve` asks the task to stop and marks the run stopped.

**Does "Run now" wait for the computer to be free?**
No. `schedule.run_now` fires at once with no governor or sleep window check, because the person asked for it.

**Where are schedules stored?**
In the SQLite tables `schedules`, `schedule_runs` and `schedule_notices`. Settings are in the `prefs` table under `schedule_settings`.

**What is the idle pass?**
Fourteen upkeep steps that `schedule.idle_pass` runs about every ten minutes when no task is running or queued. Each step has its own guard, and the last result is at `/api/schedules/idle`.

**Why did "every Monday and Thursday" once research the wrong subject?**
Earlier code left "Thursday" in the subject and treated words like "SAT" as days. Now `_DAY_LIST` takes days only from the timing phrase and `_DAY_WORDS` removes full day names from the subject.
