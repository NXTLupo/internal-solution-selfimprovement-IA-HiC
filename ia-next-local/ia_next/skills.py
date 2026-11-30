"""Self-improvement behind a held-out gate (plan 6.6; Hermes and OpenClaw's failures in 3.5).

A specialist's instructions are a versioned skill. Edits, whether the person's or the system's, are
CANDIDATES and never take effect on write. A candidate moves only through:
  1. a lint (no em-dash, within size, keeps the rules every version must keep);
  2. an evaluation on held-out past work: for each finished research task in the held-out split, the
     Writer runs with the incumbent and with the candidate on the same findings, and both drafts go
     through the deterministic rung and the cross-vendor judge. The candidate passes only if it scores
     at least as well on every case and better on average. Running it spends, so it needs approval;
  3. the person's promotion. Every version is kept; rolling back is promoting an earlier one.
Model-written skill edits gave no measured gain in the literature (plan 4.1), so nothing here
proposes edits on its own. Since the uplift plan of 23 Nov, improve.py drafts candidates from repeated scorecard
failures and the owner's rejections; they pass through exactly this gate (lint, approved held-out evaluation, the
owner's promotion), so a model-written edit that does not measure better never takes effect.
"""
import json
import re
import threading
import time

from . import config, control, providers, store, verify

SCHEMA = """CREATE TABLE IF NOT EXISTS skill_versions (
  id TEXT PRIMARY KEY, skill TEXT, version INTEGER, text TEXT, status TEXT, reason TEXT, created REAL, eval_json TEXT)"""

# One governed expert skill per creator (plan Part 8, P7). Each entry names the default instructions in code (the
# seed), the reply schema its builder asks for, and the rules every version must keep. A builder reads the ACTIVE
# version through active_text(), and records the exact message it sent (record_prompt), so a candidate is evaluated
# by replaying held-out messages under the incumbent and the candidate (evaluate below).
REGISTRY = {
    "writer": {"seed": ("studio", "WRITER_SYSTEM"), "schema": None, "keep": ["cite", "quote", "em-dash"]},
    # (harness WS-H10, 26 Nov) IA Next Local's writer: the model writes JSON blocks naming its evidence and code inserts the
    # quotes (localwriter.py). It read no governed skill, so a promoted "writer" version never reached a local report.
    "local_writer": {"seed": ("localwriter", "SYSTEM"), "schema": None, "keep": ["evidence", "quote", "em-dash"]},
    "local_journey": {"seed": ("journeymap", "SYSTEM"), "schema": None, "keep": ["verbatim", "quote", "evidence"]},
    "deck_composer": {"seed": ("deckstudio", "SYSTEM"), "schema": ("deckstudio", "SCHEMA"), "keep": ["quote", "em-dash"]},
    "prototyper": {"seed": ("prototype", "PROTOTYPER_SYSTEM"), "schema": None, "keep": ["brand", "screen", "em-dash"]},
    "creative_director": {"seed": ("prototype", "DIRECTOR_SYSTEM"), "schema": ("prototype", "DIRECTION_SCHEMA"), "keep": ["brand", "screen"]},
    "journey_cartographer": {"seed": ("journey", "JOURNEY_SYSTEM"), "schema": ("journey", "JOURNEY_SCHEMA"), "keep": ["verbatim", "quote"]},
    "social_analyst": {"seed": ("social", "ANALYST_SYSTEM"), "schema": ("social", "SOCIAL_SCHEMA"), "keep": ["quote"]},
    "transcript_analyst": {"seed": ("transcripts", "ANALYST_SYSTEM"), "schema": ("transcripts", "TRANSCRIPT_FINDINGS_SCHEMA"), "keep": ["quote", "verbatim"]},
    "theme_namer": {"seed": ("themes", "NAMER_SYSTEM"), "schema": ("themes", "NAME_SCHEMA"), "keep": ["quote"]},
    # The studio outputs (plan Part 6: S8 infographic and S4 mind map, S7 data table, S1 audio overview).
    "information_designer": {"seed": ("diagram", "DESIGNER_SYSTEM"), "schema": ("diagram", "SPEC_SCHEMA"), "keep": ["quote", "pointer"]},
    "table_analyst": {"seed": ("datatable", "TABLE_SYSTEM"), "schema": ("datatable", "TABLE_SCHEMA"), "keep": ["quote", "pointer"]},
    "audio_producer": {"seed": ("audio", "SCRIPT_SYSTEM"), "schema": ("audio", "SCRIPT_SCHEMA"), "keep": ["quote", "pointer"]},
}
EDITABLE = set(REGISTRY)
MUST_KEEP = {k: v["keep"] for k, v in REGISTRY.items()}


def _attr(ref):
    import importlib
    return getattr(importlib.import_module(f"ia_next.{ref[0]}"), ref[1]) if ref else None


def default_text(skill):
    return _attr(REGISTRY[skill]["seed"])


def seed_all():
    for k in REGISTRY:
        seed(k, default_text(k))


def record_prompt(eid, tid, skill, model, msg, max_tokens, effort):
    """Keep the exact message a builder sent, so a candidate skill can be evaluated on it later. Never breaks a build."""
    if not (eid and tid and skill in REGISTRY):
        return
    try:
        import os
        p = store.safe_path(eid, f"results/tasks/{tid}/prompts/{skill}.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"skill": skill, "task_id": tid, "model": model, "msg": msg, "max_tokens": max_tokens,
                       "effort": effort, "at": time.time()}, fh, ensure_ascii=False)
    except Exception:
        pass


def prompt_cases(skill, limit=5):            # uplift plan WS-1 step 4: at least five held-out cases per kind
    """Recorded messages of finished tasks for `skill`, oldest first: the held-out split for a candidate."""
    import os
    out = []
    for r in store.conn().execute("SELECT id, engagement_id FROM tasks WHERE status = 'done' AND COALESCE(deleted, 0) = 0 ORDER BY created").fetchall():
        try:
            p = store.safe_path(r["engagement_id"], f"results/tasks/{r['id']}/prompts/{skill}.json")
        except Exception:
            continue
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as fh:
                out.append(dict(json.load(fh), engagement_id=r["engagement_id"]))
        if len(out) >= limit:
            break
    return out


PASSAGE_RE = re.compile(r'<passage pointer="([^"]*)" source="([^"]*)" title="([^"]*)">(.*?)</passage>', re.S)


def _passages(msg):
    """The passages a recorded message showed the model, by pointer (exactly the text it saw)."""
    import html
    out = {}
    for m in PASSAGE_RE.finditer(msg or ""):
        p = html.unescape(m.group(1))
        out[p] = {"pointer": p, "source_id": html.unescape(m.group(2)), "title": html.unescape(m.group(3)), "text": m.group(4)}
    return out


def _table_score(raw, msg):
    """A data table scored only by its own check in code (datatable.check_rows): the share of cells whose quote is in its
    passage and whose number the quote carries, times the share of rows about an entity the passages name (an invented entity costs its row). 27 Nov, two
    root causes found on the same case: the prose rules counted every number in every cell as a naked number (123 of
    124 findings), and the prose judge failed all five of its criteria on the better table (90 of 90 cells supported)
    because its checklist asks for an opening paragraph and it reads only the first 30,000 characters of a 70,000-character
    table. Neither instrument measures a table; the cell check is the table's contract."""
    from . import datatable, studiokit
    by_ptr = _passages(msg)
    try:
        data = providers.parse_json(raw)
    except Exception:
        return 0.0
    all_text = " ".join(studiokit.norm(c["text"]) for c in by_ptr.values())
    _, rows, n = datatable.check_rows(data if isinstance(data, dict) else {}, by_ptr, all_text)
    tried = n["cells"] + n["emptied"]
    cells = n["cells"] / tried if tried else 0.0
    seen = len(rows) + n["dropped_rows"]
    named = (seen - n.get("unnamed_rows", 0)) / seen if seen else 0.0
    return round(cells * named, 4)


# skills whose output has its own check in code; every other prompt skill goes through the prose rules and the judge
CODE_SCORED = {"table_analyst": _table_score}


def score_reply(skill, raw, case, sources, model, ledger):
    """One number for a prompt skill's reply: a skill with its own check in code is scored by that check alone; every
    other prompt skill by the prose rules and the cross-vendor judge."""
    if skill in CODE_SCORED:
        return CODE_SCORED[skill](raw, case.get("msg") or "")
    text = _reply_text(raw)
    verdict = verify.judge(text, {"goal": f"the {skill.replace('_', ' ')}'s output"}, sources, model, ledger)
    return verify.score(verify.deterministic(text, sources), verdict)


def _reply_text(raw):
    """The words of a reply for scoring: the string values of a JSON reply, or the visible text of HTML."""
    try:
        data = providers.parse_json(raw)
        parts = []

        def walk(x):
            if isinstance(x, str):
                parts.append(x)
            elif isinstance(x, dict):
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(data)
        return "\n".join(parts)
    except ValueError:
        from .artifacts import visible_text
        return visible_text(raw)


def _db():
    c = store.conn()
    c.execute(SCHEMA)
    return c


def seed(skill, default_text):
    if not _db().execute("SELECT 1 FROM skill_versions WHERE skill = ?", (skill,)).fetchone():
        _db().execute("INSERT INTO skill_versions VALUES (?,?,?,?,?,?,?,?)",
                      (store.new_id("skill"), skill, 1, default_text, "active", "seed", time.time(), None))


CANARY_EVERY = 3                              # (WS-H9) a canary version serves one call in three
CANARY_MIN_TASKS = 3


def active_text(skill, default_text):
    seed(skill, default_text)
    r = _db().execute("SELECT text, version FROM skill_versions WHERE skill = ? AND status = 'active' ORDER BY version DESC LIMIT 1", (skill,)).fetchone()
    can = _db().execute("SELECT text, version, created FROM skill_versions WHERE skill = ? AND status = 'canary' ORDER BY version DESC LIMIT 1", (skill,)).fetchone()
    canary = False
    if can:                                   # Uber: canary a skill change before it serves everyone
        served = store.conn().execute("SELECT COUNT(*) AS n FROM events WHERE kind = 'skill_used' AND json_extract(data, '$.skill') = ? "
                                      "AND ts >= ?", (skill, can["created"])).fetchone()["n"]
        if served % CANARY_EVERY == 0:
            r, canary = can, True
    try:                                      # the live view shows the skill on the step that loaded it; never blocks the work
        tid, eid = store.current_task()
        if tid:
            store.event("skill_used", {"skill": skill, "version": r["version"] if r else 0, "canary": canary,
                                       "chosen_by": "code", "kind": "specialist"}, eid, tid)
    except Exception:
        pass
    return r["text"] if r else default_text


def _served_tasks(skill, version, since):
    rows = store.conn().execute("SELECT DISTINCT task_id FROM events WHERE kind = 'skill_used' AND task_id IS NOT NULL AND ts >= ? "
                                "AND json_extract(data, '$.skill') = ? AND json_extract(data, '$.version') = ?", (since, skill, version))
    return [r["task_id"] for r in rows]


def _outcome(tids):
    """(mean hard check failures, rejections) over finished tasks."""
    got = _outcome_full(tids)
    return got[0], got[1], got[2]


def _outcome_full(tids):
    """(mean hard check failures, rejections, tasks, mean problems in the writer's first drafts or None). The last is
    read from each report's check record (29 Nov), so a writer canary is judged on what it writes, before any repair."""
    import os
    from . import scorecard
    fails, rejects, n, drafts, dn = 0, 0, 0, 0, 0
    for tid in tids:
        t = store.get_task(tid)
        if not t or t.get("status") != "done":
            continue
        n += 1
        sc = scorecard.read(t) or {}
        fails += len(sc.get("hard_failed") or [])
        rejects += store.conn().execute("SELECT COUNT(*) AS n FROM events WHERE kind = 'task_feedback' AND task_id = ? "
                                        "AND json_extract(data, '$.verdict') = 'reject'", (tid,)).fetchone()["n"]
        try:
            with open(os.path.join(os.path.dirname(t.get("result_path") or ""), "verification.json"), encoding="utf-8") as fh:
                v = json.load(fh)
            fd = (v.get("first_draft") or {}).get("deterministic_findings")
            drafts += len(fd if fd is not None else v.get("deterministic_findings") or [])
            dn += 1
        except (OSError, ValueError):
            pass
    return (fails / n if n else None), rejects, n, (drafts / dn if dn else None)


def review_canaries():
    """Each canary that has shaped enough finished work is kept (made active) when its work is no worse than the active
    version's over the same period, on hard check failures and the owner's rejections; otherwise it is retired. Called
    by the idle pass. Returns the decisions."""
    out = []
    for c in _db().execute("SELECT * FROM skill_versions WHERE status = 'canary'").fetchall():
        act = _db().execute("SELECT version FROM skill_versions WHERE skill = ? AND status = 'active' ORDER BY version DESC LIMIT 1",
                            (c["skill"],)).fetchone()
        cf, cr, cn, cd = _outcome_full(_served_tasks(c["skill"], c["version"], c["created"]))
        if cn < CANARY_MIN_TASKS:
            continue
        af, ar, an, ad = _outcome_full(_served_tasks(c["skill"], act["version"], c["created"])) if act else (None, 0, 0, None)
        keep = af is None or (cf <= af and (cr / cn) <= ((ar / an) if an else 0)
                              and (cd is None or ad is None or cd <= ad))
        name = SKILL_NAMES.get(c["skill"], c["skill"])
        if keep:
            act_row = _db().execute("SELECT id FROM skill_versions WHERE skill = ? AND status = 'active' ORDER BY version DESC LIMIT 1",
                                    (c["skill"],)).fetchone()
            _db().execute("UPDATE skill_versions SET status = 'retired' WHERE skill = ? AND status = 'active'", (c["skill"],))
            _db().execute("UPDATE skill_versions SET status = 'active' WHERE id = ?", (c["id"],))
            _merge_eval(c["id"], {"replaced": act_row["id"] if act_row else None, "kept_at": time.time()})
            _notify(f"New {name} instructions are in use",
                    f"Version {c['version']} wrote {cn} reports with no more problems than the version before"
                    + (f" (first-draft problems {cd:.1f} against {ad:.1f})" if cd is not None and ad is not None else "")
                    + ". Roll back under Scheduled work, Learning on its own.")
        else:
            _db().execute("UPDATE skill_versions SET status = 'retired' WHERE id = ?", (c["id"],))
            _merge_eval(c["id"], {"retired_why": "its reports had more problems than the version in use", "retired_at": time.time()})
            _notify(f"New {name} instructions were retired",
                    f"Version {c['version']} wrote {cn} reports with more problems than the version in use, so it was taken out.")
        d = {"skill": c["skill"], "version": c["version"], "kept": keep, "canary_tasks": cn, "canary_failures": cf,
             "active_failures": af, "canary_rejections": cr, "active_rejections": ar, "canary_draft_problems": cd,
             "active_draft_problems": ad}
        store.event("skill_canary_reviewed", d)
        out.append(d)
    return out


# ---- (29 Nov) instruction changes on their own: tested while the computer is free, then a canary ---------------------
# The owner: "sometimes skills and expert instructions would need to get updated, RIGHT", then chose that a version which
# passes its held-out test goes into use on its own (one report in three first, kept only when those reports are no
# worse), visible under Scheduled work with Roll back. Until then a candidate waited for an approval card, ran at once
# even while the person worked, and no screen could promote it, so no instruction ever changed.
AUTO = bool(getattr(config, "LOCAL", False))
AUTO_CASES = 3
AUTO_AWAY_MINUTES = 45        # outside the sleep window a test starts only after the person has been away this long
SKILL_NAMES = {"writer": "report writer", "local_writer": "report writer", "local_journey": "journey map writer",
               "deck_composer": "deck composer", "prototyper": "prototype builder", "creative_director": "creative director",
               "journey_cartographer": "journey map writer", "social_analyst": "Reddit analyst",
               "transcript_analyst": "transcript analyst", "theme_namer": "theme namer",
               "information_designer": "diagram designer", "table_analyst": "table analyst", "audio_producer": "audio producer"}
_AUTO = {"thread": None, "candidate": None, "started": 0.0}


def _merge_eval(vid, extra):
    r = _db().execute("SELECT eval_json FROM skill_versions WHERE id = ?", (vid,)).fetchone()
    try:
        ev = json.loads(r["eval_json"] or "{}") if r else {}
    except ValueError:
        ev = {}
    ev.update(extra)
    _db().execute("UPDATE skill_versions SET eval_json = ? WHERE id = ?", (json.dumps(ev), vid))


def _notify(title, body):
    try:
        from . import schedule
        schedule.notice(None, None, "info", title, body)
    except Exception:
        pass


def system_drafted(row):
    """A candidate the system wrote (from repeated failures, a lesson, or a re-check), not one a person typed."""
    reason = str((row["reason"] if not isinstance(row, dict) else row.get("reason")) or "")
    return reason.startswith(("from ", "lesson:", "re-check"))


def auto_pending():
    """System-drafted candidates not tested yet, oldest first."""
    rows = _db().execute("SELECT * FROM skill_versions WHERE status = 'candidate' AND eval_json IS NULL ORDER BY created").fetchall()
    return [dict(r) for r in rows if system_drafted(r) and r["skill"] in REGISTRY]


def eval_running():
    """The candidate being tested now, or None (the governor counts it as IA Next's own background work)."""
    t = _AUTO.get("thread")
    return _AUTO.get("candidate") if t is not None and t.is_alive() else None


def _auto_cases(cand):
    """Recent finished reports with their evidence on disk, never the ones the candidate was drafted from."""
    if cand["skill"] not in ("writer", "local_writer"):
        return None                                  # creator skills replay their recorded prompts
    skip = set(drafted_from(cand))
    rows = store.conn().execute("SELECT * FROM tasks WHERE kind = 'research_report' AND status = 'done' AND COALESCE(deleted, 0) = 0 "
                                "ORDER BY created DESC LIMIT 60").fetchall()
    out = []
    for r in rows:
        if r["id"] in skip:
            continue
        f, s = _case_evidence(r["engagement_id"], r["id"])
        if f and s:
            out.append(dict(r))
        if len(out) >= AUTO_CASES:
            break
    return out


def _writer_fn(eid, brief, findings, sources, ledger, system):
    from . import studio
    return studio.writer(eid, brief, findings, sources, ledger, system=system)


COOL_WAIT_SECONDS = 900


def _keep_testing(sleep=time.sleep, now=time.time):
    """Asked between test cases: stop (to start again later) when the person is back; while the graphics card is over
    the temperature limit the person set, wait for it to cool first, up to COOL_WAIT_SECONDS (29 Nov: a test ran the
    card at 87 C against a limit of 85, which only governed starting work)."""
    from . import governor, schedule
    limit = float(schedule.settings().get("gpu_temp_c") or 85)
    until = now() + COOL_WAIT_SECONDS
    while True:
        if governor.person_active(5):
            return False
        temp = ((governor.host_probe() or {}).get("temp_c"))
        if temp is None or float(temp) <= limit - 3 or now() >= until:
            return True
        store.event("skill_test_cooling", {"temp_c": temp, "limit": limit})
        sleep(30)


def _person_since(started):
    """A callable: True once the person has sent a message after `started` (the test then gives the card back)."""
    def back():
        r = store.conn().execute("SELECT MAX(ts) AS t FROM events WHERE kind = 'user_message'").fetchone()
        return bool(r and r["t"] and float(r["t"]) > started)
    return back


def _run_auto(cand):
    name = SKILL_NAMES.get(cand["skill"], cand["skill"])
    started = time.time()
    token = providers.YIELD_IF.set(_person_since(started))      # every model call in this test yields to the person
    try:
        ev = evaluate(cand["id"], _writer_fn, cases=_auto_cases(cand), auto=True, keep_going=_keep_testing)
        if ev.get("paused") or ev.get("error"):
            return
        if ev.get("passed") and ev.get("cases"):
            got = promote(cand["id"], canary=True)
            if got.get("error"):
                store.event("skill_auto_error", {"id": cand["id"], "error": got["error"]})
                return
            _notify(f"New {name} instructions are being tried",
                    f"Version {cand['version']} scored better than the version in use on {len(ev['cases'])} past reports "
                    f"(by {ev.get('mean_gain', 0):g}, above run-to-run noise of {ev.get('noise_band', 0):g}). It now writes one "
                    f"report in three; it is kept only if those reports are no worse.")
        else:
            _db().execute("UPDATE skill_versions SET status = 'retired' WHERE id = ?", (cand["id"],))
            _merge_eval(cand["id"], {"retired_why": "did not score better than the version in use on past reports"
                                     if ev.get("cases") else "no past work of this kind to test it on", "retired_at": time.time()})
    except providers.Yielded:
        store.event("skill_evaluation_paused", {"id": cand["id"], "why": "the person sent a message; the test gave the "
                                                "graphics card back and starts again later"})
    except Exception as e:
        store.event("skill_auto_error", {"id": cand["id"], "error": f"{type(e).__name__}: {str(e)[:200]}"})
    finally:
        providers.YIELD_IF.reset(token)
        _AUTO.update(candidate=None)


def auto_step(idle=lambda: True):
    """The idle pass's step: start testing one waiting candidate in the background when the computer is free."""
    if not AUTO:
        return {"skipped": "approval cards decide in this build"}
    running = eval_running()
    if running:
        return {"testing": running}
    pending = auto_pending()
    if not pending:
        return {"waiting": 0}
    from . import governor, schedparse, schedule
    st = schedule.settings()
    chk = governor.check(st)
    if not chk.get("clear"):
        return {"waiting": len(pending), "why": (chk.get("reasons") or [])[:2]}
    # (29 Nov) a test takes an hour or more of the graphics card: only while the person sleeps, or after a long absence
    import datetime as _dt
    local = _dt.datetime.now(schedparse.zone(st.get("tz") or "UTC"))
    asleep = schedparse.in_window(local, st.get("sleep_start") or "23:00", st.get("sleep_end") or "07:00")
    if not asleep and governor.person_active(AUTO_AWAY_MINUTES):
        return {"waiting": len(pending), "why": [f"tests start while you sleep or after {AUTO_AWAY_MINUTES} minutes away"]}
    cand = pending[0]
    th = threading.Thread(target=_run_auto, args=(cand,), daemon=True, name=f"skill-test-{cand['id']}")
    _AUTO.update(thread=th, candidate=cand["id"], started=time.time())
    th.start()
    store.event("skill_auto_started", {"id": cand["id"], "skill": cand["skill"], "version": cand["version"]})
    return {"started": cand["id"]}


def _diff(old, new):
    """What a version adds and drops, sentence by sentence."""
    import difflib
    sp = lambda t: [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", str(t or "")) if x.strip()]
    a, b = sp(old), sp(new)
    added, dropped = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op in ("replace", "delete"):
            dropped += a[i1:i2]
        if op in ("replace", "insert"):
            added += b[j1:j2]
    return added[:12], dropped[:12]


def changes(days=60):
    """Every system-drafted version of the last `days`, for the Scheduled work panel: where it stands, in words."""
    since = time.time() - days * 86400
    rows = _db().execute("SELECT * FROM skill_versions WHERE created >= ? ORDER BY created DESC", (since,)).fetchall()
    out = []
    for r in rows:
        if not system_drafted(r):
            continue
        try:
            ev = json.loads(r["eval_json"] or "{}")
        except ValueError:
            ev = {}
        base = _db().execute("SELECT text FROM skill_versions WHERE id = ?", (ev.get("replaced"),)).fetchone() if ev.get("replaced") else None
        if base is None:
            base = _db().execute("SELECT text FROM skill_versions WHERE skill = ? AND version < ? AND status IN ('active', 'retired') "
                                 "ORDER BY version DESC LIMIT 1", (r["skill"], r["version"])).fetchone()
        added, dropped = _diff(base["text"] if base else "", r["text"])
        served = len(_served_tasks(r["skill"], r["version"], r["created"])) if r["status"] == "canary" else None
        if eval_running() == r["id"]:
            state = "Testing on past work now"
        elif r["status"] == "candidate" and not r["eval_json"]:
            state = "Waiting for a free computer to be tested"
        elif r["status"] == "candidate":
            state = "Tested; did not pass" if not ev.get("passed") else "Passed its test"
        elif r["status"] == "canary":
            state = f"Writing one report in three: {served} of {CANARY_MIN_TASKS} so far"
        elif r["status"] == "active":
            state = "In use"
        else:
            state = "Retired: " + (ev.get("retired_why") or "replaced by a later version")
        out.append({"id": r["id"], "skill": r["skill"], "name": SKILL_NAMES.get(r["skill"], r["skill"]), "version": r["version"],
                    "status": r["status"], "state": state, "reason": r["reason"], "created": r["created"],
                    "test": {k: ev.get(k) for k in ("passed", "mean_gain", "noise_band", "at", "auto")} if ev.get("cases") is not None else None,
                    "cases": len(ev.get("cases") or []), "added": added, "dropped": dropped,
                    "can_roll_back": r["status"] == "active" and bool(ev.get("replaced")),
                    # a version that already failed its test is out of the running; only one being tried or waiting can be stopped
                    "can_stop": (r["status"] == "canary" or (r["status"] == "candidate" and not r["eval_json"]))
                                and eval_running() != r["id"]})
    return out


def rollback(vid):
    """Put back the version this one replaced."""
    r = _db().execute("SELECT * FROM skill_versions WHERE id = ?", (vid,)).fetchone()
    if not r:
        return {"error": "no such version"}
    try:
        prev = json.loads(r["eval_json"] or "{}").get("replaced")
    except ValueError:
        prev = None
    if not prev:
        return {"error": "this version replaced nothing that can be put back"}
    got = promote(prev)
    _merge_eval(vid, {"retired_why": "rolled back by you", "retired_at": time.time()})
    _notify(f"{SKILL_NAMES.get(r['skill'], r['skill']).capitalize()} instructions rolled back",
            f"Version {r['version']} is out; the version before it is in use again.")
    return got


def stop(vid):
    """Take a version that is being tried, or waits to be tested, out of the running."""
    r = _db().execute("SELECT * FROM skill_versions WHERE id = ?", (vid,)).fetchone()
    if not r or r["status"] not in ("canary", "candidate"):
        return {"error": "only a version being tried or waiting to be tested can be stopped"}
    if eval_running() == vid:
        return {"error": "it is being tested now; stop it when the test ends"}
    _db().execute("UPDATE skill_versions SET status = 'retired' WHERE id = ?", (vid,))
    _merge_eval(vid, {"retired_why": "stopped by you", "retired_at": time.time()})
    return {"stopped": vid}


def versions(skill):
    return [dict(r) for r in _db().execute("SELECT id, skill, version, status, reason, created, eval_json FROM skill_versions WHERE skill = ? ORDER BY version", (skill,))]


def lint(skill, text):
    why = []
    if skill not in EDITABLE:
        why.append(f"skill {skill} is not editable")
    if "\u2014" in text:
        why.append("contains an em-dash")
    top = max(6000, int(1.5 * len(default_text(skill) or ""))) if skill in REGISTRY else 6000
    if not 200 <= len(text) <= top:
        why.append(f"length must be 200 to {top:,} characters")
    for k in MUST_KEEP.get(skill, []):
        if k not in text.lower():
            why.append(f"drops the required rule about '{k}'")
    return why


def propose(skill, text, reason):
    why = lint(skill, text)
    if why:
        return {"accepted": False, "why": why}
    v = (_db().execute("SELECT MAX(version) m FROM skill_versions WHERE skill = ?", (skill,)).fetchone()["m"] or 0) + 1
    sid = store.new_id("skill")
    _db().execute("INSERT INTO skill_versions VALUES (?,?,?,?,?,?,?,?)", (sid, skill, v, text, "candidate", reason, time.time(), None))
    store.event("skill_candidate", {"id": sid, "skill": skill, "version": v, "reason": reason})
    return {"accepted": True, "id": sid, "version": v, "status": "candidate"}


def held_out_cases(limit=2, exclude=()):
    """Finished research tasks, oldest first, as the held-out split: never the tasks whose failures the candidate was
    drafted from (harness WS-H10: the split used to include them, so a candidate was scored on its own training work)."""
    skip = set(exclude or ())
    rows = store.conn().execute("SELECT * FROM tasks WHERE kind = 'research_report' AND status = 'done' AND COALESCE(deleted, 0) = 0 ORDER BY created").fetchall()
    return [dict(r) for r in rows if r["id"] not in skip][:limit]


def drafted_from(cand):
    """The task ids a candidate was drafted from, as recorded in its reason ("...; tasks: t1, t2")."""
    m = re.search(r"tasks:\s*([A-Za-z0-9_,\s]+)$", str(cand["reason"] if not isinstance(cand, dict) else cand.get("reason") or ""))
    return [t.strip() for t in m.group(1).split(",") if t.strip()] if m else []


# (harness WS-H15, from the Uber article) Two identical runs differ. The incumbent is run a second time on each case and
# the mean difference between its two scores is the noise band; a candidate passes only when it is never worse on a case
# and better on average by more than that band. Without it, a candidate could pass on run-to-run noise alone.
NOISE_RUNS = True
# (27 Nov) raise when the way a reply is scored changes (2: the judge's verdict on code-checkable criteria is the code's),
# so a re-check never compares scores made two different ways; an evaluation from an older scorer becomes a new baseline
SCORER_VERSION = 2


def _verdict(results):
    """(passed, noise band, mean gain) from rows {incumbent, candidate, incumbent_again?}."""
    if not results:
        return False, 0.0, 0.0
    again = [abs(r["incumbent"] - r["incumbent_again"]) for r in results if "incumbent_again" in r]
    noise = round(sum(again) / len(again), 4) if again else 0.0
    gain = round(sum(r["candidate"] - r["incumbent"] for r in results) / len(results), 4)
    passed = all(r["candidate"] >= r["incumbent"] for r in results) and gain > noise
    return passed, noise, gain


def evaluate(candidate_id, writer_fn, cases=None, ledger=None, auto=False, keep_going=None):
    """Score incumbent and candidate on the held-out cases. `writer_fn(eid, brief, findings, sources, ledger, system)`
    returns (text, model). Needs a spend approval for this exact evaluation, except `auto` (29 Nov: the local build
    tests a system-drafted candidate on its own while the computer is free; it costs no money). `keep_going()` is asked
    before each case; when it says no, the evaluation pauses and records nothing, to start again later."""
    cand = _db().execute("SELECT * FROM skill_versions WHERE id = ?", (candidate_id,)).fetchone()
    if not cand or cand["status"] != "candidate":
        return {"error": "no such candidate"}
    spec = {"evaluate_skill": candidate_id}
    if not auto and control.status_for("evaluate_skill", spec) != "approved":
        a = control.request("spend", "evaluate_skill", spec, f"Evaluate {cand['skill']} v{cand['version']} on held-out work")
        return {"approval": a["status"], "approval_id": a["id"]}
    if cand["skill"] not in ("writer", "local_writer"):
        return _evaluate_replay(cand, cases, ledger, keep_going=keep_going, auto=auto)
    incumbent = active_text(cand["skill"], default_text(cand["skill"]))
    ledger = ledger or providers.Ledger(limit_usd=4.0)
    results = []
    for t in (cases if cases is not None else held_out_cases(exclude=drafted_from(cand))):
        if keep_going is not None and not keep_going():
            store.event("skill_evaluation_paused", {"id": candidate_id, "after_cases": len(results)})
            return {"paused": True, "cases_done": len(results)}
        eid, brief = t["engagement_id"], json.loads(t["brief"]) if isinstance(t["brief"], str) else t["brief"]
        findings, sources = _case_evidence(eid, t["id"])
        if not findings or not sources:
            continue
        row = {"task": t["id"]}
        runs = (("incumbent", incumbent), ("candidate", cand["text"])) + ((("incumbent_again", incumbent),) if NOISE_RUNS else ())
        for label, system in runs:
            with providers.seed_as(8 if label == "incumbent_again" else 7):   # the noise band is variation across seeds
                text, author = writer_fn(eid, brief, findings, sources, ledger, system)
                f = verify.deterministic(text, sources)
                v = verify.judge(text, brief, sources, author, ledger)
            row[label] = verify.score(f, v)
            row[label + "_problems"] = len(f)
        results.append(row)
    passed, noise, gain = _verdict(results)
    ev = {"cases": results, "passed": passed, "noise_band": noise, "mean_gain": gain, "spent_usd": ledger.spent_usd, "at": time.time(),
          "scorer": SCORER_VERSION, "auto": bool(auto),
          "model": config.SEATS["artifact"]["primary"]}             # (WS-H9) the model this version was judged on
    _db().execute("UPDATE skill_versions SET eval_json = ? WHERE id = ?", (json.dumps(ev), candidate_id))
    store.event("skill_evaluated", {"id": candidate_id, "passed": passed})
    return ev


def _case_evidence(eid, tid):
    """(findings, sources) a held-out report was written from: its own files first, else the engagement's latest."""
    out = []
    for name, key in (("findings.json", "findings"), ("sources.json", "sources")):
        got = []
        for rel in (f"results/tasks/{tid}/{name}", f"results/{name}"):
            try:
                with open(store.safe_path(eid, rel), encoding="utf-8") as fh:
                    got = json.load(fh).get(key) or []
                break
            except (OSError, ValueError, KeyError):
                continue
        out.append(got)
    return out[0], out[1]


def _evaluate_replay(cand, cases=None, ledger=None, keep_going=None, auto=False):
    """A creator skill's held-out evaluation: each recorded message is sent again under the incumbent and under the
    candidate, on the same model and settings; both replies go through the deterministic rung and the cross-vendor
    judge against that engagement's sources. Same pass rule as the Writer: never worse on a case, better on average."""
    skill = cand["skill"]
    incumbent = active_text(skill, default_text(skill))
    schema = _attr(REGISTRY[skill]["schema"])
    ledger = ledger or providers.Ledger(limit_usd=6.0)
    results, models = [], []
    for c in (cases if cases is not None else prompt_cases(skill)):
        if keep_going is not None and not keep_going():
            store.event("skill_evaluation_paused", {"id": cand["id"], "after_cases": len(results)})
            return {"paused": True, "cases_done": len(results)}
        models.append(c.get("model") or "")
        try:
            sources = json.load(open(store.safe_path(c["engagement_id"], "results/sources.json"), encoding="utf-8"))["sources"]
        except (FileNotFoundError, ValueError):
            sources = []
        row = {"task": c.get("task_id")}
        for label, system in (("incumbent", incumbent), ("candidate", cand["text"])) + ((("incumbent_again", incumbent),) if NOISE_RUNS else ()):
            with providers.seed_as(8 if label == "incumbent_again" else 7):   # the noise band is variation across seeds
                raw, _, _ = providers.claude(c["model"], system, [{"role": "user", "content": c["msg"]}], ledger,
                                             max_tokens=int(c.get("max_tokens") or 16000), effort=c.get("effort") or "medium",
                                             json_schema=schema)
            row[label] = score_reply(skill, raw, c, sources, c["model"], ledger)
        results.append(row)
    passed, noise, gain = _verdict(results)
    ev = {"cases": results, "passed": passed, "noise_band": noise, "mean_gain": gain, "spent_usd": ledger.spent_usd, "at": time.time(),
          "scorer": SCORER_VERSION, "auto": bool(auto),
          "model": max(set(models), key=models.count) if models else "",
          "note": "" if results else "no finished work of this kind has a recorded message yet"}
    _db().execute("UPDATE skill_versions SET eval_json = ? WHERE id = ?", (json.dumps(ev), cand["id"]))
    store.event("skill_evaluated", {"id": cand["id"], "passed": passed})
    return ev


# ---- (harness WS-H9, from the Uber article) a skill's quality and the model it was judged on ---------------------------
def current_model(skill):
    """The model the skill's work runs on now: the writing seat for the writers, else the model of its newest recorded
    message."""
    if skill in ("writer", "local_writer", "local_journey"):
        return config.SEATS["artifact"]["primary"]
    try:
        cases = prompt_cases(skill)
    except Exception:
        cases = []
    return (cases[0].get("model") if cases else "") or ""


def quality(skill):
    """{version, held_out, evaluated_on, model_now, recheck, uses, accepted, rejected} for the active version: its
    held-out score (the candidate's mean when it was promoted), how often it shaped work, the owner's verdicts on that
    work, and whether the model changed since it was judged (Uber: skills are compiled per model and re-checked when the
    model changes)."""
    vs = versions(skill)
    act = next((v for v in reversed(vs) if v["status"] == "active"), None)
    if not act:
        return {"version": None}
    ev = json.loads(act.get("eval_json") or "{}")
    cases = ev.get("cases") or []
    held = round(sum(c.get("candidate", 0) for c in cases) / len(cases), 3) if cases else None
    c = store.conn()
    uses = c.execute("SELECT COUNT(*) AS n FROM events WHERE kind = 'skill_used' AND json_extract(data, '$.skill') = ? "
                     "AND json_extract(data, '$.version') = ?", (skill, act["version"])).fetchone()["n"]
    tasks = [r["task_id"] for r in c.execute("SELECT DISTINCT task_id FROM events WHERE kind = 'skill_used' AND task_id IS NOT NULL "
                                             "AND json_extract(data, '$.skill') = ?", (skill,))]
    verdicts = {}
    if tasks:
        q = ",".join("?" * len(tasks))
        for r in c.execute(f"SELECT json_extract(data, '$.verdict') AS v, COUNT(*) AS n FROM events WHERE kind = 'task_feedback' "
                           f"AND task_id IN ({q}) GROUP BY v", tasks):
            verdicts[r["v"]] = r["n"]
    judged_on, now = ev.get("model") or "", current_model(skill)
    return {"version": act["version"], "held_out": held, "evaluated_on": judged_on, "model_now": now,
            "recheck": bool(judged_on and now and judged_on != now), "uses": uses,
            "accepted": verdicts.get("accept", 0), "rejected": verdicts.get("reject", 0)}


# ---- (harness WS-H9, Uber: compile per model; re-check when the model changes) ------------------------------------------
# A version is judged on a model. When the seat's model changes, or a version has never been judged, the idle pass scores
# the active version on the model its work runs on now: twice on each held-out case (the two scores give the noise band),
# against the score it earned when it was judged. The check measures; it never promotes or retires a version. A drop
# beyond the noise band files a papercut and an event, so the owner decides. Locally the cost is time on an idle machine.
RECHECK_CASES = 2
WRITER_SKILLS = ("writer", "local_writer", "local_journey")
_RECHECK_LOCK = threading.Lock()
RECHECK_PAUSE = {"until": 0.0}                # POST /api/skills/recheck/pause: a measurement or the owner holds the card


def recheck_paused():
    return time.time() < RECHECK_PAUSE["until"]


def pause_rechecks(minutes):
    RECHECK_PAUSE["until"] = time.time() + max(0.0, float(minutes)) * 60
    store.event("skill_recheck_paused", {"minutes": float(minutes)})
    return {"paused_until": RECHECK_PAUSE["until"]}


def _active_row(skill):
    return _db().execute("SELECT * FROM skill_versions WHERE skill = ? AND status = 'active' ORDER BY version DESC LIMIT 1",
                         (skill,)).fetchone()


def recheck_due():
    """The skills whose active version needs a check on today's model: the model changed since it was judged (recheck),
    or it was never judged and has recorded work to replay (a baseline). Cheapest replies first."""
    due = []
    for skill in REGISTRY:
        try:
            q = quality(skill)
        except Exception:
            continue
        if q.get("version") is None:
            continue
        act = _active_row(skill)
        ev = json.loads((act["eval_json"] if act else None) or "{}")
        if q.get("recheck") or (not ev.get("model") and skill not in WRITER_SKILLS and prompt_cases(skill, limit=1)):
            due.append(skill)
    budget = {c.get("skill"): int(c.get("max_tokens") or 16000) for sk in due for c in prompt_cases(sk, limit=1)}
    return sorted(due, key=lambda sk: budget.get(sk, 99999))


def _score_writer(text, brief, sources, author, ledger):
    return verify.score(verify.deterministic(text, sources), verify.judge(text, brief, sources, author, ledger))


def recheck(skill, cases=None, ledger=None, idle=lambda: True, writer_fn=None, say=lambda line: None):
    """Score the active version of `skill` on the model its work runs on now (see the block comment). Returns the record,
    or {"skipped": why} / {"paused": True} when the person's work started between runs."""
    act = _active_row(skill)
    if not act:
        return {"skipped": "no active version"}
    ev = json.loads(act["eval_json"] or "{}")
    now, before = current_model(skill), ev.get("model") or ""
    ledger = ledger or providers.Ledger(limit_usd=6.0, purpose="skill_recheck")
    rows = []
    if skill in WRITER_SKILLS:
        if writer_fn is None:
            return {"skipped": "a writer is re-checked through its held-out reports, which need the writer function"}
        for t in (cases if cases is not None else held_out_cases(limit=RECHECK_CASES)):
            if not idle():
                return {"paused": True}
            eid, brief = t["engagement_id"], json.loads(t["brief"]) if isinstance(t["brief"], str) else t["brief"]
            findings = json.load(open(store.safe_path(eid, "results/findings.json"), encoding="utf-8"))["findings"]
            sources = json.load(open(store.safe_path(eid, "results/sources.json"), encoding="utf-8"))["sources"]
            row = {"task": t["id"]}
            for label in ("now", "now_again"):
                with providers.seed_as(7 if label == "now" else 8):       # the band is variation across seeds
                    text, author = writer_fn(eid, brief, findings, sources, ledger, act["text"])
                    row[label] = _score_writer(text, brief, sources, author, ledger)
            rows.append(row)
            say(f"case {len(rows)}: scored {row['now']:.2f}, then {row['now_again']:.2f} on the second run")
    else:
        schema = _attr(REGISTRY[skill]["schema"])
        for c in (cases if cases is not None else prompt_cases(skill, limit=RECHECK_CASES)):
            if not idle():
                return {"paused": True}
            try:
                sources = json.load(open(store.safe_path(c["engagement_id"], "results/sources.json"), encoding="utf-8"))["sources"]
            except (FileNotFoundError, ValueError):
                sources = []
            row = {"task": c.get("task_id")}
            for label in ("now", "now_again"):
                with providers.seed_as(7 if label == "now" else 8):       # the band is variation across seeds
                    raw, _, _ = providers.claude(now or c["model"], act["text"], [{"role": "user", "content": c["msg"]}], ledger,
                                                 max_tokens=int(c.get("max_tokens") or 16000), effort=c.get("effort") or "medium",
                                                 json_schema=schema)
                row[label] = score_reply(skill, raw, c, sources, now or c["model"], ledger)
            rows.append(row)
            say(f"case {len(rows)}: scored {row['now']:.2f}, then {row['now_again']:.2f} on the second run")
    if not rows:
        return {"skipped": "no held-out work to score"}
    score_now = round(sum(r["now"] for r in rows) / len(rows), 4)
    noise = round(sum(abs(r["now"] - r["now_again"]) for r in rows) / len(rows), 4)
    judged = (ev.get("cases") or []) if ev.get("scorer", 1) == SCORER_VERSION else []
    score_before = round(sum(c.get("candidate", 0) for c in judged) / len(judged), 4) if judged else None
    holds = score_before is None or score_now >= score_before - noise
    say(f"{score_now:.2f} on {now}" + (f" against {score_before:.2f} when judged, noise band {noise:.2f}: "
                                         + ("holds" if holds else "dropped") if score_before is not None
                                         else f", recorded as this version's baseline (noise band {noise:.2f})"))
    rec = {"model": now, "against": before, "score": score_now, "score_before": score_before, "noise_band": noise,
           "scorer": SCORER_VERSION,
           "holds": holds, "baseline": score_before is None, "at": time.time(), "cases": rows}
    ev.setdefault("model_checks", []).append(rec)
    if holds:
        ev["model"] = now                     # judged on today's model now: the recheck flag clears
    _db().execute("UPDATE skill_versions SET eval_json = ? WHERE id = ?", (json.dumps(ev), act["id"]))
    store.event("skill_model_checked", {"skill": skill, "version": act["version"], **{k: rec[k] for k in
                ("model", "against", "score", "score_before", "noise_band", "holds", "baseline")}})
    if not holds:
        from . import papercuts
        papercuts.file(f"skill {skill}", f"re-checked version {act['version']} on {now}",
                       f"at least {score_before - noise:.2f} (its judged score less the noise band)",
                       f"scored {score_now:.2f} on {now}, against {score_before:.2f} when judged on {before or 'an earlier model'}",
                       fix="evaluate a candidate written for this model, or move the seat back", filed_by="skill recheck")
    return rec


def run_recheck(skill, idle=lambda: True, writer_fn=None):
    """The re-check as a task with a visible stage (the owner's rule: every loop step shows in the page)."""
    from . import dreaming
    eid = dreaming._engagement()
    model = current_model(skill) or "the seat's model"
    tid, _ = store.create_task(eid, "skill_check", {"goal": f"re-check the {skill.replace('_', ' ')} skill on {model}", "skill": skill},
                               0.0, idem_key=f"recheck-{skill}-{int(time.time())}")
    store.update_task(tid, status="running")
    try:
        with store.stage(tid, f"Scoring the {skill.replace('_', ' ')} skill on today's model", model) as st:
            rec = recheck(skill, idle=idle, writer_fn=writer_fn, say=st.say)
        if rec.get("paused"):
            summary = "Paused for your work; it runs again when the machine is idle"
        elif rec.get("skipped"):
            summary = "Not checked: " + rec["skipped"]
        elif rec.get("baseline"):
            summary = f"Baseline recorded: {rec['score']:.2f} on {rec['model']} (noise band {rec['noise_band']:.2f})"
        else:
            summary = (f"{'Holds' if rec['holds'] else 'Dropped'}: {rec['score']:.2f} on {rec['model']} against "
                       f"{rec['score_before']:.2f} when judged (noise band {rec['noise_band']:.2f})"
                       + ("" if rec["holds"] else "; a papercut is filed for you"))
        store.update_task(tid, status="done", summary=summary)
        return dict(rec, task_id=tid)
    except Exception as e:
        store.update_task(tid, status="failed", error=f"{type(e).__name__}: {str(e)[:300]}")
        raise


def recheck_pass(idle):
    """(Idle pass) re-check one due skill in the background, at most one at a time. Returns the skill started or None."""
    if recheck_paused():
        return None
    due = recheck_due()
    if not due or not idle() or not _RECHECK_LOCK.acquire(blocking=False):
        return None

    def go(skill):
        try:
            writer_fn = None
            if skill in WRITER_SKILLS:
                from . import studio
                writer_fn = lambda eid, brief, f, s_, led, system: studio.writer(eid, brief, f, s_, led, system=system)
            run_recheck(skill, idle=lambda: idle() and not recheck_paused(), writer_fn=writer_fn)
        except Exception as e:
            store.event("scheduler_error", {"error": f"skill recheck {skill}: {str(e)[:240]}"})
        finally:
            _RECHECK_LOCK.release()
    threading.Thread(target=go, args=(due[0],), daemon=True, name=f"skill-recheck-{due[0]}").start()
    return due[0]


def promote(version_id, canary=False):
    """The person's decision. A candidate needs a passing evaluation; any earlier version may be restored. With canary,
    the version serves one call in CANARY_EVERY first and the idle pass keeps or retires it (review_canaries)."""
    r = _db().execute("SELECT * FROM skill_versions WHERE id = ?", (version_id,)).fetchone()
    if not r:
        return {"error": "no such version"}
    if r["status"] == "candidate":
        ev = json.loads(r["eval_json"] or "{}")
        if not ev.get("passed"):
            return {"error": "the candidate has not passed its held-out evaluation"}
    if canary:
        _db().execute("UPDATE skill_versions SET status = 'retired' WHERE skill = ? AND status = 'canary'", (r["skill"],))
        _db().execute("UPDATE skill_versions SET status = 'canary', created = ? WHERE id = ?", (time.time(), version_id))
        store.event("skill_canary", {"id": version_id, "skill": r["skill"], "version": r["version"]})
        return {"canary": version_id, "skill": r["skill"], "version": r["version"]}
    _db().execute("UPDATE skill_versions SET status = 'retired' WHERE skill = ? AND status = 'active'", (r["skill"],))
    _db().execute("UPDATE skill_versions SET status = 'active' WHERE id = ?", (version_id,))
    store.event("skill_promoted", {"id": version_id, "skill": r["skill"], "version": r["version"]})
    return {"promoted": version_id, "skill": r["skill"], "version": r["version"]}
