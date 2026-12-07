"""Scheduled and standing work (plan 6.3, from Hermes, OpenClaw and Kortix in 3.5; rebuilt 29 Nov 2026 from the
Harness Engineering study's loop patterns, plans/schedule-2026-11-29/SCHEDULE-PLAN.md).

A schedule is a kind of work plus a rule for when it runs, in the person's time zone:
- kinds: research_refresh (an engagement's research, only what is new since the last good run), topic_watch (a
  subject researched on a schedule in its own engagement, with the data packs chosen), listening_refresh (the
  engagement's Reddit listening again, for the days since the last run), reminder (a notice, no work), and tool (any
  agent tool with stored arguments, the original form);
- the rule (schedparse.py): once, daily, weekdays, weekly on chosen days, monthly, every N hours; "while I sleep" keeps
  a run inside the sleep window.
Every firing is a RUN, a record with an enumerated outcome (the study's eleven exit reasons, Hermes): queued, deferred
(with the reason), running (with its task), done, nothing_new, failed, needs_ok, stopped, skipped. Rules kept from the
first version: the next run is advanced BEFORE anything fires, so a crash never runs it twice; failures back off and
pause the schedule after MAX_FAILURES. New rules:
- heavy work starts only when the governor finds the computer free (governor.py), one heavy run at a time, and waits
  with its reason shown, up to max_defer_hours;
- unattended runs are headless (OpenCode, Claude Code background agents): a call that asks for an approval becomes
  "needs your OK" on the run and a notice, never a wait at 3 am; the approval floor stays (no send, delete or forget);
- a finished run leaves a notice (the study's completion queue: the result re-enters as something new to read), shown
  as a toast, a browser notification when allowed, the Updates panel and the morning small talk;
- a schedule the person makes on the panel or in plain words is their own act and is active at once; one the model
  proposes (schedule_task) still needs the person's approval (class `spend`).
"""
import json
import threading
import time

from . import config, control, store

MAX_FAILURES = 5
TICK_SECONDS = 30
EMBED_RETRY_TICKS = 20            # every ten minutes: the idle pass (the Library's dates and vectors, the pack index)
MISSED_GRACE = 30 * 60            # a run more than this late (the app was off) is a missed run
DEFER_SECONDS = 5 * 60
_started = False
_LOCK = threading.Lock()

KINDS = ("research_refresh", "topic_watch", "listening_refresh", "reminder", "tool")
HEAVY_KINDS = ("research_refresh", "topic_watch", "listening_refresh")
HEAVY_TOOLS = ("start_research_report", "start_social_analysis", "start_deck", "start_journey_map", "start_artifact",
               "start_themes", "start_prototype", "start_audio_overview", "start_datatable", "start_diagram")
NEVER_SCHEDULED = ("schedule_task", "send_email", "forget", "delete_task", "purge_task")      # the headless floor

SCHEMA = """CREATE TABLE IF NOT EXISTS schedules (
  id TEXT PRIMARY KEY, tool TEXT, args_json TEXT, every_minutes INTEGER, next_run REAL, status TEXT,
  failures INTEGER DEFAULT 0, last_error TEXT, last_result TEXT, created REAL, approval_id TEXT,
  kind TEXT DEFAULT 'tool', title TEXT DEFAULT '', rule TEXT DEFAULT '', tz TEXT DEFAULT '', asleep INTEGER DEFAULT 0,
  engagement_id TEXT DEFAULT '', last_good REAL DEFAULT 0, created_by TEXT DEFAULT 'model', max_minutes INTEGER DEFAULT 0,
  updated REAL DEFAULT 0)"""
_NEW_COLS = (("kind", "TEXT DEFAULT 'tool'"), ("title", "TEXT DEFAULT ''"), ("rule", "TEXT DEFAULT ''"), ("tz", "TEXT DEFAULT ''"),
             ("asleep", "INTEGER DEFAULT 0"), ("engagement_id", "TEXT DEFAULT ''"), ("last_good", "REAL DEFAULT 0"),
             ("created_by", "TEXT DEFAULT 'model'"), ("max_minutes", "INTEGER DEFAULT 0"), ("updated", "REAL DEFAULT 0"))
RUNS = """CREATE TABLE IF NOT EXISTS schedule_runs (
  id TEXT PRIMARY KEY, schedule_id TEXT, status TEXT, reason TEXT DEFAULT '', due REAL, next_try REAL, started REAL,
  finished REAL, task_id TEXT DEFAULT '', window_since TEXT DEFAULT '', outcome TEXT DEFAULT '{}', deferrals INTEGER DEFAULT 0,
  heavy INTEGER DEFAULT 0, created REAL)"""
NOTICES = """CREATE TABLE IF NOT EXISTS schedule_notices (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, schedule_id TEXT, run_id TEXT, level TEXT, title TEXT, body TEXT,
  task_id TEXT DEFAULT '', seen INTEGER DEFAULT 0, told INTEGER DEFAULT 0)"""
_MIGRATED = set()

SETTINGS_DEFAULT = {"tz": "UTC", "sleep_start": "23:00", "sleep_end": "07:00", "idle_only": True, "active_minutes": 10,
                    "gpu_busy_pct": 60, "gpu_temp_c": 85, "cpu_pct": 85, "run_on_battery": False, "catch_up": "next_window",
                    "night_depth": "deep", "max_defer_hours": 6, "max_minutes": 120, "notify_browser": False,
                    "quiet_notices_at_night": True}
CATCH_UP = ("next_window", "once", "skip")


def _db():
    c = store.conn()
    c.execute(SCHEMA)
    c.execute(RUNS)
    c.execute(NOTICES)
    c.execute("CREATE TABLE IF NOT EXISTS prefs (k TEXT PRIMARY KEY, v TEXT)")
    key = (id(c), str(getattr(store.config, "DB_PATH", "")))
    if key not in _MIGRATED:                     # a table made by the first version gains the new columns
        have = {r[1] for r in c.execute("PRAGMA table_info(schedules)")}
        for col, kind in _NEW_COLS:
            if col not in have:
                c.execute(f"ALTER TABLE schedules ADD COLUMN {col} {kind}")
        _MIGRATED.add(key)
    return c


# ---- settings (policy as data, the study's Recommendation 11) ------------------------------------------------------------
def settings():
    r = _db().execute("SELECT v FROM prefs WHERE k = 'schedule_settings'").fetchone()
    try:
        saved = json.loads(r["v"]) if r else {}
    except ValueError:
        saved = {}
    return {**SETTINGS_DEFAULT, **{k: v for k, v in saved.items() if k in SETTINGS_DEFAULT}}


def set_settings(changes):
    """Only known keys, each checked; returns the settings."""
    from . import schedparse
    s = settings()
    for k, v in (changes or {}).items():
        if k not in SETTINGS_DEFAULT:
            continue
        if k == "tz":
            if schedparse.zone(v).key != str(v):
                raise ValueError("an IANA time zone, for example America/Los_Angeles")
        elif k in ("sleep_start", "sleep_end"):
            hm = schedparse.parse_time(str(v))
            if not hm:
                raise ValueError("a time such as 11:00 PM or 23:00")
            v = hm
        elif k == "catch_up":
            if v not in CATCH_UP:
                raise ValueError("missed runs: next_window, once or skip")
        elif k == "night_depth":
            if v not in ("fast", "deep"):
                raise ValueError("night depth is fast or deep")
        elif isinstance(SETTINGS_DEFAULT[k], bool):
            v = bool(v)
        elif isinstance(SETTINGS_DEFAULT[k], int):
            v = int(v)
            lo, hi = {"gpu_busy_pct": (10, 100), "gpu_temp_c": (60, 100), "cpu_pct": (10, 100), "active_minutes": (0, 120),
                      "max_defer_hours": (1, 24), "max_minutes": (10, 600)}.get(k, (0, 10 ** 6))
            if not lo <= v <= hi:
                raise ValueError(f"{k} is between {lo} and {hi}")
        s[k] = v
    with store._LOCK:
        _db().execute("INSERT OR REPLACE INTO prefs (k, v) VALUES ('schedule_settings', ?)", (json.dumps(s),))
    store.event("schedule_settings", {k: s[k] for k in (changes or {}) if k in s})
    return s


# ---- schedules -----------------------------------------------------------------------------------------------------------
def create(tool, args, every_minutes, first_run_in_minutes=0):
    """(The model's schedule_task.) Returns the schedule, or a pending approval when the person has not approved this
    exact schedule."""
    every_minutes = max(15, int(every_minutes))
    spec = {"tool": tool, "args": args, "every_minutes": every_minutes}
    st = control.status_for("create_schedule", spec)
    if st != "approved":
        a = control.request("spend", "create_schedule", spec, f"Run {tool} every {every_minutes} minutes")
        return {"approval": a["status"], "approval_id": a["id"]}
    sid = store.new_id("sched")
    _db().execute("INSERT INTO schedules (id, tool, args_json, every_minutes, next_run, status, created, kind, title, updated) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (sid, tool, json.dumps(args, sort_keys=True), every_minutes, time.time() + 60 * first_run_in_minutes, "active",
                   time.time(), "tool", f"{tool} every {every_minutes} minutes", time.time()))
    store.event("schedule_created", {"id": sid, "tool": tool, "every_minutes": every_minutes})
    return get(sid)


def make(kind, rule, title="", args=None, asleep=False, engagement_id="", tz=None, created_by="person", now=None):
    """A schedule the person made (the panel or plain words): active at once. Returns the schedule's view."""
    from . import schedparse
    if kind not in KINDS or kind == "tool":
        raise ValueError(f"kind is one of {', '.join(k for k in KINDS if k != 'tool')}")
    rule = clean_rule(rule)
    args = dict(args or {})
    s = settings()
    tz = tz or s["tz"]
    if kind in ("research_refresh", "listening_refresh"):
        engagement_id = engagement_id or args.get("engagement_id") or ""
        if not store.get_engagement(engagement_id):
            raise ValueError("pick the engagement to refresh")
        if kind == "listening_refresh" and not _last_social(engagement_id):
            raise ValueError("this engagement has no Reddit listening to run again yet")
    if kind == "topic_watch":
        topic = " ".join(str(args.get("topic") or "").split())[:160]
        if len(topic) < 3:
            raise ValueError("name the subject to research")
        args["topic"] = topic
        if not store.get_engagement(engagement_id):
            engagement_id = store.create_engagement(topic[:1].upper() + topic[1:80], topic)
            if args.get("packs"):
                try:
                    store.update_engagement(engagement_id, {"settings": {"packs": list(args["packs"])[:8]}})
                except ValueError:
                    pass
    if kind == "reminder" and len(str(args.get("text") or "").strip()) < 2:
        raise ValueError("say what to remind you of")
    now = now or time.time()
    first = schedparse.next_after(rule, tz, now)
    if first is None:
        raise ValueError("that time has already passed")
    if asleep:
        first = _into_window(first, tz, s)
    title = title or _default_title(kind, args, engagement_id)
    sid = store.new_id("sched")
    tool = {"research_refresh": "start_research_report", "topic_watch": "start_research_report",
            "listening_refresh": "start_social_analysis", "reminder": "reminder"}[kind]
    with store._LOCK:
        _db().execute("INSERT INTO schedules (id, tool, args_json, every_minutes, next_run, status, created, kind, title, rule, tz, "
                      "asleep, engagement_id, created_by, updated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (sid, tool, json.dumps(args, sort_keys=True), 0, first, "active", now, kind, title[:160], json.dumps(rule), tz,
                       int(bool(asleep)), engagement_id or "", created_by, now))
    store.event("schedule_created", {"id": sid, "kind": kind, "title": title[:160], "next_run": first, "by": created_by}, engagement_id or None)
    return view(get(sid))


def clean_rule(rule):
    """A rule checked and normalized: a time as typed ("1:00 AM") becomes "01:00"; days, hours and dates are checked."""
    import datetime as _dt
    from . import schedparse
    r = dict(rule or {})
    if r.get("freq") not in schedparse.FREQS:
        raise ValueError(f"how often: {', '.join(schedparse.FREQS)}")
    if r["freq"] != "hours":
        hm = schedparse.parse_time(str(r.get("time") or "09:00"))
        if not hm:
            raise ValueError("a time such as 2:00 AM or 14:30")
        r["time"] = hm
    if r["freq"] == "weekly":
        days = sorted({int(d) for d in (r.get("days") or [0]) if str(d).lstrip("-").isdigit() and 0 <= int(d) <= 6})
        r["days"] = days or [0]
    if r["freq"] == "hours":
        r["every"] = max(1, min(24, int(r.get("every") or 1)))
    if r["freq"] == "monthly":
        r["day"] = max(1, min(28, int(r.get("day") or 1)))
    if r["freq"] == "once":
        try:
            _dt.date.fromisoformat(str(r.get("date")))
        except ValueError:
            raise ValueError("a date such as 2026-12-01")
    return {k: r[k] for k in ("freq", "time", "days", "every", "day", "date") if k in r}


def _default_title(kind, args, eid):
    eng = (store.get_engagement(eid) or {}).get("title") or ""
    return {"research_refresh": f"Research refresh: {eng}", "topic_watch": f"Research: {args.get('topic', '')}",
            "listening_refresh": f"Reddit listening: {eng}", "reminder": f"Reminder: {args.get('text', '')}"}[kind][:160]


def _into_window(ts, tz, s):
    """A time moved into the sleep window when it falls outside it."""
    from . import schedparse
    return schedparse.window_start_after(ts, tz, s["sleep_start"], s["sleep_end"])


def get(sid):
    r = _db().execute("SELECT * FROM schedules WHERE id = ?", (sid,)).fetchone()
    return dict(r) if r else None


def list_all():
    return [dict(r) for r in _db().execute("SELECT * FROM schedules WHERE status != 'deleted' ORDER BY created DESC")]


def set_status(sid, status):
    _db().execute("UPDATE schedules SET status = ?, failures = CASE WHEN ? = 'active' THEN 0 ELSE failures END, updated = ? WHERE id = ?",
                  (status, status, time.time(), sid))
    store.event("schedule_" + status, {"id": sid})
    s = get(sid)
    if status == "active" and s and s.get("rule"):          # a resumed schedule runs at its next time, not at once
        _reschedule(s)
    return get(sid)


def update(sid, changes):
    """Change a schedule the person made: title, rule, asleep, args (topic, packs, text). Returns its view."""
    from . import schedparse
    s = get(sid)
    if not s:
        raise KeyError(sid)
    sets = {}
    if "title" in changes:
        sets["title"] = " ".join(str(changes["title"] or "").split())[:160] or s["title"]
    if "rule" in changes:
        sets["rule"] = json.dumps(clean_rule(changes["rule"]))
    if "asleep" in changes:
        sets["asleep"] = int(bool(changes["asleep"]))
    if "args" in changes:
        a = json.loads(s["args_json"] or "{}")
        a.update({k: v for k, v in (changes["args"] or {}).items() if k in ("topic", "packs", "text")})
        sets["args_json"] = json.dumps(a, sort_keys=True)
    if not sets:
        return view(s)
    sets["updated"] = time.time()
    with store._LOCK:
        _db().execute(f"UPDATE schedules SET {', '.join(k + ' = ?' for k in sets)} WHERE id = ?", (*sets.values(), sid))
    if "rule" in sets or "asleep" in sets:
        _reschedule(get(sid))
    store.event("schedule_updated", {"id": sid, "changed": sorted(sets)})
    return view(get(sid))


def delete(sid):
    if not get(sid):
        raise KeyError(sid)
    with store._LOCK:
        _db().execute("UPDATE schedules SET status = 'deleted', updated = ? WHERE id = ?", (time.time(), sid))
        _db().execute("UPDATE schedule_runs SET status = 'skipped', reason = 'the schedule was deleted' WHERE schedule_id = ? "
                      "AND status IN ('queued', 'deferred')", (sid,))
    store.event("schedule_deleted", {"id": sid})
    return {"ok": True}


def _reschedule(s, now=None):
    from . import schedparse
    now = now or time.time()
    rule = json.loads(s.get("rule") or "{}")
    nxt = schedparse.next_after(rule, s.get("tz") or settings()["tz"], now)
    if nxt and s.get("asleep"):
        nxt = _into_window(nxt, s.get("tz") or settings()["tz"], settings())
    _db().execute("UPDATE schedules SET next_run = ?, status = CASE WHEN ? IS NULL THEN 'done' ELSE status END WHERE id = ?",
                  (nxt or 0, nxt, s["id"]))


def run_now(sid, execute, now=None):
    """The person pressed Run now: a run is made and fired at once (their own act: no idle or window check)."""
    s = get(sid)
    if not s or s["status"] == "deleted":
        raise KeyError(sid)
    run = _new_run(s, now or time.time(), heavy=False)
    return _fire(s, run, execute, now or time.time())


# ---- runs ---------------------------------------------------------------------------------------------------------------
def _is_heavy(s):
    return s.get("kind") in HEAVY_KINDS or (s.get("kind") == "tool" and s.get("tool") in HEAVY_TOOLS)


def _new_run(s, due, heavy=None, status="queued", next_try=None, reason=""):
    rid = store.new_id("run")
    with store._LOCK:
        _db().execute("INSERT INTO schedule_runs (id, schedule_id, status, reason, due, next_try, created, heavy) VALUES (?,?,?,?,?,?,?,?)",
                      (rid, s["id"], status, reason, due, next_try if next_try is not None else due, time.time(),
                       int(_is_heavy(s) if heavy is None else heavy)))
    return get_run(rid)


def get_run(rid):
    r = _db().execute("SELECT * FROM schedule_runs WHERE id = ?", (rid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    try:
        d["outcome"] = json.loads(d.get("outcome") or "{}")
    except ValueError:
        d["outcome"] = {}
    return d


def runs(sid=None, limit=20):
    q = "SELECT id FROM schedule_runs" + (" WHERE schedule_id = ?" if sid else "") + " ORDER BY created DESC LIMIT ?"
    return [get_run(r["id"]) for r in _db().execute(q, ((sid, int(limit)) if sid else (int(limit),)))]


def _set_run(rid, **kw):
    if "outcome" in kw and not isinstance(kw["outcome"], str):
        kw["outcome"] = json.dumps(kw["outcome"])
    with store._LOCK:
        _db().execute(f"UPDATE schedule_runs SET {', '.join(k + ' = ?' for k in kw)} WHERE id = ?", (*kw.values(), rid))
    return get_run(rid)


def _window_since(s, now):
    """A refresh researches only since its last good run, counting that run's own day too (a page published the evening
    after a run is not missed; pages already held are skipped); the first run uses the last 30 days."""
    days = 30
    if s.get("last_good"):
        days = max(2, int((now - float(s["last_good"])) // 86400) + 2)
    return days


def _last_social(eid):
    for t in store.list_tasks(engagement_id=eid, limit=100):
        if t["kind"] == "social" and t["status"] == "done":
            return store.get_task(t["id"])
    return None


def _call_for(s, now):
    """(tool, args, window note) for one firing of a schedule."""
    from . import currency
    kind = s.get("kind") or "tool"
    args = json.loads(s.get("args_json") or "{}")
    st = settings()
    if kind in ("research_refresh", "topic_watch"):
        eng = store.get_engagement(s.get("engagement_id") or "") or {}
        days = _window_since(s, now)
        w = dict(currency.window(f"in the last {days} days"),
                 why=("since the last scheduled run" if s.get("last_good") else "the first scheduled run: the last 30 days"))
        goal = args.get("topic") or eng.get("objective") or eng.get("title") or s.get("title")
        packs = list(args.get("packs") or (eng.get("settings") or {}).get("packs") or [])
        out = {"engagement_id": eng.get("id") or "", "engagement_title": eng.get("title") or goal[:80],
               "audience": (eng.get("settings") or {}).get("audience") or "The person who asked for this work", "goal": goal,
               "scope": f"{goal}: what is new {w['label']}", "structure": "What is new first, then findings grouped by theme, each with its quoted evidence",
               "constraints": "Only what the sources say; every claim carries its source", "success": [],
               "budget_usd": config.TASK_SPEND_APPROVAL_USD,
               "new_research_confirmed": True, "packs": packs, "window": w,
               "depth": st["night_depth"] if s.get("asleep") else "fast"}
        return "start_research_report", out, w["label"]
    if kind == "listening_refresh":
        last = _last_social(s.get("engagement_id") or "") or {}
        b = dict(last.get("brief") or {})
        days = _window_since(s, now)
        w = currency.window(f"in the last {days} days")
        out = {"engagement_id": s.get("engagement_id"), "engagement_title": (store.get_engagement(s.get("engagement_id")) or {}).get("title", ""),
               "query": b.get("query") or "", "subreddits": b.get("subreddits") or [], "objective": b.get("objective") or s.get("title"),
               "limit": int(b.get("limit") or 25), "budget_usd": config.TASK_SPEND_APPROVAL_USD, "brand": b.get("brand") or "nxt",
               "start_date": w["since"], "end_date": w["until"]}
        return "start_social_analysis", out, w["label"]
    if kind == "reminder":
        return "reminder", args, ""
    return s["tool"], args, ""


def _fire(s, run, execute, now):
    """Start one run. Returns the schedule id."""
    tool, args, label = _call_for(s, now)
    _set_run(run["id"], status="running", started=now, window_since=label, reason="")
    if tool in NEVER_SCHEDULED:
        _finish(s, run, "failed", f"{tool} never runs unattended", now)
        return s["id"]
    if tool == "reminder":
        notice(s, run, "reminder", s.get("title") or "Reminder", str(args.get("text") or ""))
        _finish(s, run, "done", "", now, good=True)
        return s["id"]
    tok = store.TURN.set({"request": f"Scheduled: {s.get('title') or tool}", "packs": list(args.get("packs") or []),
                          "headless": True, "schedule": s["id"]})
    try:
        if tool == "start_research_report" and s.get("kind") in ("research_refresh", "topic_watch"):
            from . import agent
            out = agent.launch_research(args)
        else:
            out = execute(tool, args)
    except Exception as e:
        out = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
    finally:
        store.TURN.reset(tok)
    if isinstance(out, dict) and out.get("approval") == "pending":
        # headless (the study: unattended runs never wait on a prompt): reported, not waited on
        _set_run(run["id"], status="needs_ok", finished=now, reason="this run needs your OK; the approval is waiting in Approvals")
        notice(s, run, "ask", f"{s.get('title') or tool} needs your OK", "It did not run. Approve it in Approvals and it will start.")
        return s["id"]
    if isinstance(out, dict) and out.get("error"):
        _fail(s, run, str(out["error"]), now)
        return s["id"]
    tid = (out or {}).get("task_id") if isinstance(out, dict) else None
    with store._LOCK:
        _db().execute("UPDATE schedules SET failures = 0, last_error = NULL, last_result = ? WHERE id = ?",
                      (json.dumps(out)[:2000], s["id"]))
    if tid:
        _set_run(run["id"], task_id=tid)
        store.event("schedule_fired", {"id": s["id"], "run": run["id"], "task_id": tid, "result": out})
    else:
        _finish(s, run, "done", "", now, good=True, outcome={"result": out})
        store.event("schedule_fired", {"id": s["id"], "run": run["id"], "result": out})
    return s["id"]


def _fail(s, run, error, now):
    f = int(s.get("failures") or 0) + 1
    if f >= MAX_FAILURES:
        _db().execute("UPDATE schedules SET failures = ?, last_error = ?, status = 'paused' WHERE id = ?", (f, error[:500], s["id"]))
        store.event("schedule_paused", {"id": s["id"], "error": error[:300], "failures": f})
        notice(s, run, "failed", f"{s.get('title') or s['tool']} paused", f"It failed {f} times in a row: {error[:200]}. Resume it on Scheduled work.")
    else:
        backoff = min(60, 2 ** f)
        upd = "UPDATE schedules SET failures = ?, last_error = ?" + (", next_run = ?" if not s.get("rule") else "") + " WHERE id = ?"
        _db().execute(upd, (f, error[:500], now + 60 * backoff, s["id"]) if not s.get("rule") else (f, error[:500], s["id"]))
        store.event("schedule_failed", {"id": s["id"], "error": error[:300], "retry_in_minutes": backoff})
    _set_run(run["id"], status="failed", finished=now, reason=error[:400])


def _finish(s, run, status, reason, now, good=False, outcome=None):
    _set_run(run["id"], status=status, finished=now, reason=reason[:400], outcome=outcome or {})
    if good:
        with store._LOCK:
            _db().execute("UPDATE schedules SET last_good = ?, failures = 0 WHERE id = ?", (now, s["id"]))


def _sources_of(t, since):
    """How many sources the run's task holds, and how many pages the engagement gained while it ran (new evidence)."""
    from . import process
    try:
        kept = len((process._sources_record(t) or {}).get("sources") or [])
    except Exception:
        kept = 0
    try:
        new = store.conn().execute("SELECT COUNT(DISTINCT url) AS n FROM evidence WHERE engagement_id = ? AND added >= ?",
                                   (t["engagement_id"], float(since or 0))).fetchone()["n"]
    except Exception:
        new = 0
    return kept, int(new or 0)


def _resolve(now, execute=None):
    """Runs whose task finished (or ran over its time) get their outcome and a notice."""
    for r in _db().execute("SELECT id FROM schedule_runs WHERE status = 'running' AND task_id != ''").fetchall():
        run = get_run(r["id"])
        s = get(run["schedule_id"]) or {"id": run["schedule_id"], "title": "Scheduled work"}
        t = store.get_task(run["task_id"])
        if not t:
            _finish(s, run, "failed", "its task is gone", now)
            continue
        cap = int(s.get("max_minutes") or settings()["max_minutes"])
        if t["status"] in ("queued", "running") and run["started"] and now - run["started"] > cap * 60:
            store.request_stop(t["id"])
            _finish(s, run, "stopped", f"stopped: it ran over {cap} minutes", now)
            notice(s, run, "failed", f"{s.get('title')} was stopped", f"It ran over {cap} minutes, the limit for a scheduled run.", t["id"])
            continue
        if t["status"] == "done":
            kept, new = _sources_of(t, t.get("created") or run.get("started"))
            summary = " ".join(str(t.get("summary") or "").split())[:300]
            verdict = _verdict(t["id"])
            # (29 Nov, owner: "that deep research must extract themes, and fill the wiki/manifest/registry/library like
            # any other") the run is the same research pipeline as a plan card's: its themes are named here, in the run
            # record, the notice and the morning digest
            themes = _themes_of(t)
            outcome = {"sources": kept, "new_sources": new, "summary": summary, "verdict": verdict, "themes": themes,
                       "filed": _filed_of(t)}
            if t["kind"] in ("research_report",) and new == 0:
                _finish(s, run, "nothing_new", "nothing new in the period", now, good=True, outcome=outcome)
                notice(s, run, "quiet", f"{s.get('title')}: nothing new", f"Nothing new {run.get('window_since') or 'since the last run'}.", t["id"])
            else:
                _finish(s, run, "done", "", now, good=True, outcome=outcome)
                body = ((f"{new} page{'s' if new != 1 else ''} from {run.get('window_since') or 'the period'} read and filed in the Library. "
                         if t["kind"] == "research_report" else "")
                        + (f"Themes: {'; '.join(themes[:4])}. " if themes else "") + summary)
                notice(s, run, "done", f"{s.get('title')} finished", body.strip(), t["id"])
        elif t["status"] in ("failed", "stopped"):
            err = str(t.get("error") or t["status"])
            if "too few to build on" in err or "could be read on this subject" in err:
                _finish(s, run, "nothing_new", "too little new evidence in the period", now, good=True,
                        outcome={"summary": err[:300]})
                notice(s, run, "quiet", f"{s.get('title')}: nothing new", f"Too little new {run.get('window_since') or ''} to write about; it tries again next time.", t["id"])
            elif t["status"] == "stopped":
                _finish(s, run, "stopped", "stopped", now)
            else:
                _fail(s, run, err, now)
                notice(s, run, "failed", f"{s.get('title')} did not finish", err[:240], t["id"])


def _themes_of(t):
    """The themes the run's findings were grouped into (studio's live themes, the same as any research run's)."""
    try:
        from . import studio
        return [x for x in (studio.live_summary(t).get("themes") or []) if x][:6]
    except Exception:
        return []


def _filed_of(t):
    """Where the run's new sources went: the Library (passages with pointers) and HiC's wiki (the run files both, like
    any research run); counted from the run's own records."""
    out = {"library": 0, "events": []}
    try:
        rows = store.conn().execute("SELECT kind FROM events WHERE task_id = ? AND kind IN ('library_file_skipped', "
                                    "'second_brain_archive_skipped', 'stage_failed')", (t["id"],)).fetchall()
        out["events"] = sorted({r["kind"] for r in rows})
        out["library"] = store.conn().execute("SELECT COUNT(*) AS n FROM evidence WHERE engagement_id = ? AND added >= ?",
                                              (t["engagement_id"], float(t.get("created") or 0))).fetchone()["n"]
    except Exception:
        pass
    return out


def _verdict(tid):
    try:
        r = store.conn().execute("SELECT data FROM events WHERE kind = 'scorecard' AND task_id = ? ORDER BY id DESC LIMIT 1", (tid,)).fetchone()
        d = json.loads(r["data"]) if r else {}
        if not d:
            return {}
        # (30 Nov) the scorecard event names its failed checks in hard_failed and soft_failed, and "passed" there is a
        # count; this read keys the event never wrote, so a run's verdict never named a failing check
        hard = [str(x) for x in d.get("hard_failed") or []]
        return {"passed": not hard, "failing": (hard + [str(x) for x in d.get("soft_failed") or []])[:3]}
    except Exception:
        return {}


# ---- the tick -------------------------------------------------------------------------------------------------------------
def tick(execute, now=None, check=None):
    """Fire what is due. `execute(tool, args) -> dict` is the agent's tool layer; `check(settings) -> governor result`
    decides whether heavy work may start (governor.check by default). Returns the schedule ids fired."""
    from . import schedparse
    now = now or time.time()
    fired = []
    with _LOCK:
        try:
            _resolve(now)
        except Exception as e:
            store.event("scheduler_error", {"error": f"resolve: {str(e)[:280]}"})
        st = settings()
        due = [dict(r) for r in _db().execute("SELECT * FROM schedules WHERE status = 'active' AND next_run > 0 AND next_run <= ?", (now,))]
        for s in due:
            rule = json.loads(s.get("rule") or "{}") if s.get("rule") else None
            # advance first: a crash after this line cannot fire the same run twice
            if rule:
                nxt = schedparse.next_after(rule, s.get("tz") or st["tz"], now)
                if nxt and s.get("asleep"):
                    nxt = _into_window(nxt, s.get("tz") or st["tz"], st)
                _db().execute("UPDATE schedules SET next_run = ?, status = CASE WHEN ? = 0 THEN 'done' ELSE status END WHERE id = ?",
                              (nxt or 0, 1 if nxt else 0, s["id"]))
            else:
                _db().execute("UPDATE schedules SET next_run = ? WHERE id = ?", (now + 60 * s["every_minutes"], s["id"]))
            if not rule:                     # the original form: fire at once, as before
                run = _new_run(s, s["next_run"], heavy=False)
                try:
                    fired.append(_fire(s, run, execute, now))
                except Exception as e:
                    _fail(s, run, str(e), now)
                    fired.append(s["id"])
                continue
            late = now - float(s["next_run"])
            if late > MISSED_GRACE:          # the app or the computer was off at the time
                if st["catch_up"] == "skip":
                    _new_run(s, s["next_run"], status="skipped", reason="missed while the computer or the app was off")
                    continue
                if st["catch_up"] == "next_window" and s.get("asleep"):
                    _new_run(s, s["next_run"], status="deferred", next_try=_into_window(now, s.get("tz") or st["tz"], st),
                             reason="missed while the computer was off: it runs in the next sleep window")
                    continue
            if _db().execute("SELECT 1 FROM schedule_runs WHERE schedule_id = ? AND status IN ('queued', 'deferred', 'running')",
                             (s["id"],)).fetchone():
                _new_run(s, s["next_run"], status="skipped", reason="the previous run had not finished")
                continue
            _new_run(s, s["next_run"])
        # pending runs: the window, one heavy run at a time, and the governor
        for r in _db().execute("SELECT id FROM schedule_runs WHERE status IN ('queued', 'deferred') AND next_try <= ? ORDER BY due",
                               (now,)).fetchall():
            run = get_run(r["id"])
            s = get(run["schedule_id"])
            if not s or s["status"] in ("paused", "deleted"):
                _set_run(run["id"], status="skipped", reason="the schedule was paused or deleted")
                continue
            tz = s.get("tz") or st["tz"]
            if s.get("asleep"):
                import datetime as _dt
                if not schedparse.in_window(_dt.datetime.fromtimestamp(now, schedparse.zone(tz)), st["sleep_start"], st["sleep_end"]):
                    _set_run(run["id"], status="deferred", next_try=_into_window(now, tz, st), reason="waiting for your sleep window")
                    continue
            if run["heavy"]:
                if now - float(run["due"]) > float(st["max_defer_hours"]) * 3600:
                    _set_run(run["id"], status="skipped", finished=now,
                             reason=f"the computer stayed busy for {st['max_defer_hours']} hours: {run.get('reason') or ''}".strip(": "))
                    notice(s, run, "quiet", f"{s.get('title')} was skipped", f"The computer stayed busy for {st['max_defer_hours']} hours; it runs next time.")
                    continue
                if _db().execute("SELECT 1 FROM schedule_runs WHERE status = 'running' AND heavy = 1").fetchone():
                    _set_run(run["id"], status="deferred", next_try=now + DEFER_SECONDS, deferrals=run["deferrals"] + 1,
                             reason="another scheduled run is running")
                    continue
                if check is None:
                    from . import governor
                    g = governor.check(st)
                else:
                    g = check(st)
                if not g["clear"]:
                    _set_run(run["id"], status="deferred", next_try=now + DEFER_SECONDS, deferrals=run["deferrals"] + 1,
                             reason="waiting: " + "; ".join(g["reasons"])[:380])
                    if run["deferrals"] == 0:
                        store.event("schedule_deferred", {"id": s["id"], "run": run["id"], "reasons": g["reasons"]})
                    continue
            fired.append(_fire(s, run, execute, now))
    return fired


# ---- notices (the study's completion queue: a finished run re-enters as something new to read) ----------------------------
def notice(s, run, level, title, body, task_id=""):
    with store._LOCK:
        cur = _db().execute("INSERT INTO schedule_notices (ts, schedule_id, run_id, level, title, body, task_id) VALUES (?,?,?,?,?,?,?)",
                            (time.time(), (s or {}).get("id", ""), (run or {}).get("id", ""), level, str(title)[:200], str(body)[:600], task_id or ""))
    store.event("schedule_notice", {"id": cur.lastrowid, "level": level, "title": str(title)[:200], "task_id": task_id or ""}, None, task_id or None)
    return cur.lastrowid


def notices(after=0, unseen_only=False, limit=30):
    q = "SELECT * FROM schedule_notices WHERE id > ?" + (" AND seen = 0" if unseen_only else "") + " ORDER BY id DESC LIMIT ?"
    return [dict(r) for r in _db().execute(q, (int(after), int(limit)))]


def mark_seen(ids=None):
    with store._LOCK:
        if ids:
            _db().executemany("UPDATE schedule_notices SET seen = 1 WHERE id = ?", [(int(i),) for i in ids])
        else:
            _db().execute("UPDATE schedule_notices SET seen = 1 WHERE seen = 0")
    return {"ok": True}


def overnight(since_ts=None):
    """Notices not yet told in a conversation (the morning digest); marked as told."""
    rows = [dict(r) for r in _db().execute("SELECT * FROM schedule_notices WHERE told = 0 AND level != 'ask' "
                                           + ("AND ts >= ? " if since_ts else "") + "ORDER BY id LIMIT 6",
                                           ((since_ts,) if since_ts else ()))]
    if rows:
        with store._LOCK:
            _db().executemany("UPDATE schedule_notices SET told = 1 WHERE id = ?", [(r["id"],) for r in rows])
    return rows


# ---- views ---------------------------------------------------------------------------------------------------------------
def view(s):
    from . import schedparse
    if not s:
        return None
    st = settings()
    tz = s.get("tz") or st["tz"]
    rule = json.loads(s.get("rule") or "{}") if s.get("rule") else None
    last = runs(s["id"], limit=1)
    pending = _db().execute("SELECT id FROM schedule_runs WHERE schedule_id = ? AND status IN ('queued', 'deferred', 'running') "
                            "ORDER BY created DESC LIMIT 1", (s["id"],)).fetchone()
    return {"id": s["id"], "kind": s.get("kind") or "tool", "title": s.get("title") or s["tool"], "status": s["status"],
            "rule": rule, "asleep": bool(s.get("asleep")), "engagement_id": s.get("engagement_id") or "",
            "when": schedparse.describe(rule, bool(s.get("asleep"))) if rule else f"Every {s['every_minutes']} minutes",
            "next_run": s["next_run"], "next_local": schedparse.local_text(s["next_run"], tz) if s["status"] == "active" else "",
            "args": json.loads(s.get("args_json") or "{}"), "tool": s["tool"], "created_by": s.get("created_by") or "model",
            "failures": s.get("failures") or 0, "last_error": s.get("last_error") or "", "tz": tz,
            "last_run": last[0] if last else None, "pending": get_run(pending["id"]) if pending else None,
            "heavy": _is_heavy(s)}


def resources():
    """What the panel's live strip shows: the governor's reading, the sleep window, and whether a heavy run could start."""
    import datetime as _dt
    from . import governor, schedparse
    st = settings()
    g = governor.check(st)
    now_local = _dt.datetime.now(schedparse.zone(st["tz"]))
    return {"clear": g["clear"], "reasons": g["reasons"], "sources": g["sources"], "missing": g["missing"],
            "helper_command": helper_command(), "awake_helper": governor.awake_helper(),
            "readings": {k: v for k, v in g["readings"].items() if k != "at"},
            "sleep": {"start": st["sleep_start"], "end": st["sleep_end"], "inside": schedparse.in_window(now_local, st["sleep_start"], st["sleep_end"]),
                      "tz": st["tz"], "local_now": now_local.strftime("%H:%M")}}


def helper_command(wake_at="00:55"):
    """The command that registers the host helpers, with the script's full path on the host (29 Nov: a relative path
    shown on the panel failed when the person ran it from the main repo folder)."""
    import os
    base = os.environ.get("IA_NEXT_HOST_DIR", "").replace("/", chr(92)).rstrip(chr(92))
    rel = chr(92).join(["scripts", "register_schedule_helpers.ps1"])
    script = (base + chr(92) + rel) if base else rel
    return f'powershell -ExecutionPolicy Bypass -File "{script}" -WakeAt {wake_at}'


def awake_needed(now=None, ahead_minutes=20):
    """For the host keep-awake helper: True while a scheduled run is running or due in the next few minutes."""
    now = now or time.time()
    if _db().execute("SELECT 1 FROM schedule_runs WHERE status IN ('running', 'queued') LIMIT 1").fetchone():
        return True
    if _db().execute("SELECT 1 FROM schedule_runs WHERE status = 'deferred' AND next_try <= ? LIMIT 1", (now + ahead_minutes * 60,)).fetchone():
        return True
    return bool(_db().execute("SELECT 1 FROM schedules WHERE status = 'active' AND next_run > 0 AND next_run <= ? AND kind != 'reminder' LIMIT 1",
                              (now + ahead_minutes * 60,)).fetchone())


# ---- the background loop ---------------------------------------------------------------------------------------------------
def _idle_steps():
    """The idle pass's steps, each with its own guard (29 Nov: one try block around all of them hid a failure in the
    calibration check for 36 hours, 244 times, and the six steps after it never ran)."""
    from . import hic, hicmigrate, libraryview, packindex

    def idle_now():
        return not store.conn().execute("SELECT COUNT(*) AS n FROM tasks WHERE status IN ('running', 'queued')").fetchone()["n"]

    def pack_probe():
        if packindex.suspects():                 # feeds of failed batches, asked one at a time
            packindex.probe(hic._call, owner=hic.pack_owner())

    def lazy(mod, fn, *a, **k):
        def run():
            m = __import__(f"ia_next.{mod}", fromlist=[fn])
            return getattr(m, fn)(*a, **k)
        return run
    return [("library dates", lambda: libraryview.backfill(limit=96)),
            ("pack feed probe", pack_probe),
            ("pack index", lambda: packindex.maybe_ingest(hic._call, idle=idle_now)),
            ("dreaming", lazy("dreaming", "maybe_run")),
            ("skill canaries", lazy("skills", "review_canaries")),
            ("scorecard rescore", lazy("scorecard", "rescore_stale")),
            ("judge calibration", lazy("verify", "check_calibration")),
            ("conversation notes", lazy("memory", "purge_scratch")),
            ("noticed suggestions", lazy("beliefs", "expire_noticed")),
            ("system guide", lazy("selfdocs", "sync")),
            ("report repairs", lazy("figurefix", "idle_repair")),
            ("lessons", lazy("lessons", "evaluate")),
            ("instruction tests", lazy("skills", "auto_step")),
            ("skill re-check", lazy("skills", "recheck_pass", lambda: not hicmigrate.foreground_busy())),
            ("model server check", lazy("modelserver", "check", idle=lambda: not hicmigrate.foreground_busy()))]


def idle_pass(steps=None):
    """Run every idle step; one that fails is logged by name and the rest still run. Returns {step: "ok" | error}."""
    out, results = {}, {}
    for name, fn in (steps if steps is not None else _idle_steps()):
        try:
            got = fn()
            out[name] = "ok"
            if isinstance(got, dict):              # (29 Nov) what a step did, for the panel ("looked at 4 reports")
                results[name] = got
        except Exception as e:
            out[name] = f"{type(e).__name__}: {str(e)[:200]}"
            store.event("scheduler_error", {"error": f"idle work, {name}: {str(e)[:260]}", "step": name})
    try:
        with store._LOCK:
            _db().execute("INSERT OR REPLACE INTO prefs (k, v) VALUES ('idle_pass_last', ?)",
                          (json.dumps({"ts": time.time(), "steps": out, "results": results}, default=str),))
    except Exception:
        pass
    return out


def idle_last():
    r = _db().execute("SELECT v FROM prefs WHERE k = 'idle_pass_last'").fetchone()
    try:
        return json.loads(r["v"]) if r else {"ts": 0, "steps": {}}
    except ValueError:
        return {"ts": 0, "steps": {}}


def start_background(execute):
    global _started
    if _started:
        return
    _started = True

    def loop():
        n = 0
        while True:
            try:
                tick(execute)
            except Exception as e:
                store.event("scheduler_error", {"error": str(e)[:300]})
            n += 1
            if n % EMBED_RETRY_TICKS == 1:          # idle work: the local pack index and the Library's dates and vectors
                try:
                    busy = store.conn().execute("SELECT COUNT(*) AS n FROM tasks WHERE status IN ('running', 'queued')").fetchone()["n"]
                except Exception:
                    busy = 1
                if not busy:
                    idle_pass()
            time.sleep(TICK_SECONDS)

    threading.Thread(target=loop, daemon=True, name="ia-next-scheduler").start()
