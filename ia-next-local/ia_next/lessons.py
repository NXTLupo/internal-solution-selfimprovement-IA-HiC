"""What the writer learns from the repairs of its own earlier work, kept only while it measurably helps (29 Nov 2026).

The owner, 29 Nov: "the idea is that the system gets smarter over time, not so that YOU re-run and repair the report."
The repair in code (figurefix.py) fixes a report after the fact; this module makes the next report need less fixing:

- every repair code makes is a worked example: the sentence the writer wrote, and the source's own words that now
  carry its figure (record);
- the writer is shown the newest examples of each rule it keeps breaking, from this person's own reports, in the
  fixed head of every section it writes (writer_lines);
- each lesson is measured, never assumed: when it starts, the rule's flags in the writer's first drafts are averaged
  over the reports before it (the baseline); after MIN_REPORTS reports written with it, the average with it is
  compared, and the lesson is kept when the flags fell and retired when they did not (evaluate, in the idle pass);
- the person sees each lesson, its examples and its numbers, and can turn it off or on.
Lessons are data shown to the writer, so a retired or switched-off lesson changes nothing else; the governed skills
(skills.py, improve.py) remain the path for changing the writer's instructions.
"""
import json
import os
import time

from . import store

MIN_REPORTS = 3          # reports written with a lesson before it is judged
BASELINE_N = 5           # reports before a lesson that set its baseline
EXAMPLES_SHOWN = 2
RULES = {
    "naked-number": {
        "name": "Figures written into the writer's own sentences",
        "lesson": ("Corrections made to earlier reports, so you do not repeat them: these sentences stated a figure in "
                   "the writer's own words, and each was replaced by the source's own sentence, shown as a quote. Describe "
                   "the pattern in words instead, and add the entry whose quote carries the figure to quote_ids. A figure "
                   "spelled out in words is still a figure."),
    },
}


def _db():
    c = store.conn()
    c.execute("CREATE TABLE IF NOT EXISTS lesson_examples (id INTEGER PRIMARY KEY AUTOINCREMENT, rule TEXT, kind TEXT, "
              "before TEXT, after TEXT, quote TEXT, task_id TEXT, created REAL, undone INTEGER DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS prefs (k TEXT PRIMARY KEY, v TEXT)")
    return c


def _state_key(rule, kind):
    return f"lesson:{rule}:{kind}"


def state(rule, kind):
    r = _db().execute("SELECT v FROM prefs WHERE k = ?", (_state_key(rule, kind),)).fetchone()
    try:
        return json.loads(r["v"]) if r else None
    except ValueError:
        return None


def _save(rule, kind, st):
    with store._LOCK:
        _db().execute("INSERT OR REPLACE INTO prefs (k, v) VALUES (?, ?)", (_state_key(rule, kind), json.dumps(st)))


def _reports(kind, since=None, until=None):
    """[(task_id, created, verification)] for finished work of `kind`, oldest first."""
    q = "SELECT id, created, result_path FROM tasks WHERE kind = ? AND status = 'done'"
    args = [kind]
    if since is not None:
        q += " AND created >= ?"
        args.append(since)
    if until is not None:
        q += " AND created < ?"
        args.append(until)
    out = []
    for r in store.conn().execute(q + " ORDER BY created", args).fetchall():
        p = os.path.join(os.path.dirname(r["result_path"] or ""), "verification.json")
        try:
            with open(p, encoding="utf-8") as fh:
                out.append((r["id"], r["created"], json.load(fh)))
        except (OSError, ValueError):
            continue
    return out


def first_draft_count(v, rule):
    """How often the writer broke `rule` before any repair (verification.json first_draft, else what is recorded)."""
    fd = (v.get("first_draft") or {}).get("deterministic_findings")
    found = fd if fd is not None else v.get("deterministic_findings") or []
    return sum(1 for f in found if f.get("rule") == rule)


def record(rule, kind, before, after, quote, task_id, now=None):
    """One worked example from a repair; the first one for a rule starts its lesson."""
    if rule not in RULES or not str(before or "").strip():
        return
    now = now or time.time()
    with store._LOCK:
        _db().execute("INSERT INTO lesson_examples (rule, kind, before, after, quote, task_id, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (rule, kind, str(before)[:600], str(after or "")[:600], str(quote or "")[:900], task_id, now))
    if state(rule, kind) is None:
        prior = _reports(kind, until=now)[-BASELINE_N:]
        counts = [first_draft_count(v, rule) for _, _, v in prior]
        _save(rule, kind, {"status": "trying", "since": now, "baseline": round(sum(counts) / len(counts), 2) if counts else None,
                           "baseline_n": len(counts), "measured": None, "with_n": 0,
                           "why": f"Started from a repair. Judged after {MIN_REPORTS} reports written with it."})
        store.event("lesson_started", {"rule": rule, "kind": kind, "baseline": counts and sum(counts) / len(counts)})


def mark_undone(task_id):
    with store._LOCK:
        _db().execute("UPDATE lesson_examples SET undone = 1 WHERE task_id = ?", (task_id,))


def examples(rule, kind, limit=EXAMPLES_SHOWN):
    """The newest examples, one per report, that the person did not undo."""
    rows = _db().execute("SELECT * FROM lesson_examples WHERE rule = ? AND kind = ? AND undone = 0 ORDER BY created DESC LIMIT 60",
                         (rule, kind)).fetchall()
    out, seen = [], set()
    for r in rows:
        if r["task_id"] in seen:
            continue
        seen.add(r["task_id"])
        out.append(dict(r))
        if len(out) >= limit:
            break
    return out


def active(kind):
    """Rules whose lesson the writer is shown now: started or kept, not retired or switched off, with an example."""
    rows = _db().execute("SELECT DISTINCT rule FROM lesson_examples WHERE kind = ? AND undone = 0", (kind,)).fetchall()
    return [r["rule"] for r in rows if (state(r["rule"], kind) or {}).get("status") in ("trying", "kept")]


def writer_lines(kind):
    """(text for the writer's head, [rules used]). Empty when there is nothing to learn from."""
    parts, used = [], []
    for rule in active(kind):
        ex = examples(rule, kind)
        if not ex:
            continue
        used.append(rule)
        lines = [RULES[rule]["lesson"]]
        for e in ex:
            lines.append(f"- Written before: {' '.join(e['before'].split())[:300]}")
        parts.append("\n".join(lines))
    return ("\n\n".join(parts), used)


def evaluate(now=None):
    """The idle pass's step: judge each lesson on the reports written with it. Returns what changed."""
    changed = []
    rows = _db().execute("SELECT k, v FROM prefs WHERE k LIKE 'lesson:%'").fetchall()
    for r in rows:
        try:
            st = json.loads(r["v"])
        except ValueError:
            continue
        _, rule, kind = r["k"].split(":", 2)
        if st.get("status") not in ("trying", "kept"):
            continue
        with_it = [(tid, v) for tid, _, v in _reports(kind, since=st.get("since") or 0) if rule in (v.get("lessons") or [])]
        if st.get("status") == "kept":
            with_it = with_it[-2 * MIN_REPORTS:]          # a kept lesson is watched on its recent reports
        st["with_n"] = len(with_it)
        if len(with_it) < MIN_REPORTS:
            _save(rule, kind, st)
            continue
        mean = sum(first_draft_count(v, rule) for _, v in with_it) / len(with_it)
        st["measured"] = round(mean, 2)
        base = st.get("baseline")
        name = RULES.get(rule, {}).get("name", rule).lower()
        if base is None:
            st["baseline"], st["status"], st["why"] = round(mean, 2), "trying", "no reports before it to compare with; this is the baseline now"
        elif mean < base:
            new = "kept"
            st["why"] = f"{name}: {base:g} per report before the lesson, {mean:.1f} with it, over {len(with_it)} reports"
            if st.get("status") != new:
                changed.append({"rule": rule, "kind": kind, "status": new})
            st["status"] = new
        else:
            st["status"] = "retired"
            st["why"] = (f"no fewer {name}: {base:g} per report before the lesson, {mean:.1f} with it, over {len(with_it)} "
                         "reports; the writer is no longer shown it")
            changed.append({"rule": rule, "kind": kind, "status": "retired"})
            # (29 Nov) examples did not change what the writer does, so its instructions need changing: a new version
            # is drafted and goes through the held-out test and the canary (skills.py)
            got = escalate(rule, kind, base, mean, [tid for tid, _ in with_it])
            if got.get("id"):
                st["candidate"] = got["id"]
                st["why"] += f"; new instructions drafted (version {got.get('version')}) and waiting to be tested"
        _save(rule, kind, st)
        if changed and changed[-1]["rule"] == rule:
            store.event("lesson_judged", {"rule": rule, "kind": kind, "status": st["status"], "why": st["why"]})
    return {"changed": changed}


def escalate(rule, kind, base, mean, tids, call=None):
    """A draft of new instructions for the specialist that writes `kind`, from this lesson's worked examples."""
    try:
        from . import improve, skills
        skill = improve.SKILL_FOR_KIND.get(kind)
        if not skill or skill not in skills.REGISTRY:
            return {}
        failures = [f"{RULES[rule]['name']}: {base:g} per report before examples were shown, {mean:.1f} after"]
        failures += [f"written: {e['before'][:240]}" for e in examples(rule, kind, 6)]
        text = improve.draft(skill, failures, call)
        if not text:
            return {}
        got = skills.propose(skill, text, f"lesson: {RULES[rule]['name']} did not fall with examples ({base:g} before, "
                                          f"{mean:.1f} with); tasks: {', '.join(tids[:20])}")
        store.event("lesson_escalated", {"rule": rule, "kind": kind, "skill": skill, "candidate": got.get("id"),
                                         "accepted": got.get("accepted"), "why": got.get("why")})
        return got if got.get("accepted") else {}
    except Exception as e:
        store.event("lesson_escalated", {"rule": rule, "kind": kind, "error": f"{type(e).__name__}: {str(e)[:200]}"})
        return {}


def set_on(rule, kind, on):
    """The person's switch: off stops the lesson at once; on starts it measuring again from now."""
    st = state(rule, kind) or {"baseline": None, "baseline_n": 0}
    if on:
        prior = _reports(kind, until=time.time())[-BASELINE_N:]
        counts = [first_draft_count(v, rule) for _, _, v in prior]
        st.update({"status": "trying", "since": time.time(), "with_n": 0, "measured": None,
                   "baseline": round(sum(counts) / len(counts), 2) if counts else st.get("baseline"),
                   "why": f"Turned on by you. Judged again after {MIN_REPORTS} reports written with it."})
    else:
        st.update({"status": "off", "why": "Turned off by you. The writer is not shown it."})
    _save(rule, kind, st)
    return st


def view():
    """Every lesson for the panel: what it is, its status in words, its numbers and its newest examples."""
    out = []
    rows = _db().execute("SELECT rule, kind, COUNT(*) AS n, MAX(created) AS last FROM lesson_examples WHERE undone = 0 "
                         "GROUP BY rule, kind").fetchall()
    for r in rows:
        st = state(r["rule"], r["kind"]) or {}
        out.append({"rule": r["rule"], "kind": r["kind"], "name": RULES.get(r["rule"], {}).get("name", r["rule"]),
                    "status": st.get("status", "trying"), "why": st.get("why", ""), "baseline": st.get("baseline"),
                    "measured": st.get("measured"), "with_n": st.get("with_n", 0), "needed": MIN_REPORTS,
                    "examples": r["n"], "last": r["last"],
                    "recent": [{"before": e["before"], "after": e["after"], "quote": e["quote"], "task_id": e["task_id"]}
                               for e in examples(r["rule"], r["kind"], 3)]})
    return out
