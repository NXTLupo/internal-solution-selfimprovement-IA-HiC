"""How a piece of work was made, shown to the person (owner, 28 Nov 2026: "I expect full transparency with each deep
research stage and model handling each tool call and skill named in the process of every prompt, web search, data pack
used, skill used, model orchestration and tool call, etc. ... in the ui").

account(tid) puts together what the run already records, in one place:
- each stage (the task's nodes): who did it, on which model, how long, what it reported;
- the steps inside each stage (step_timed lines) with every model call placed in the step it ran in (the spend table:
  model, tokens in and out, seconds, model load and prompt time);
- the sources: the web queries searched, the data packs (chosen by whom, coverage, how each was read and what it gave),
  Reddit (subreddits searched and posts kept), YouTube (the videos picked on the plan card, transcribed or not), the
  Library pages ticked, the period and how it was filled, and the sources kept by kind;
- the skills used (agent skill packages and specialist prompts, with their versions and who chose them);
- the plan card choices the person made.
Nothing here calls a model; it reads records.
"""
import json
import os
import re

from . import store


def _sources_record(t):
    eid, tid = t["engagement_id"], t["id"]
    for rel in (f"results/tasks/{tid}/sources.json", "results/sources.json"):
        try:
            p = store.safe_path(eid, rel)
            if os.path.isfile(p):
                with open(p, encoding="utf-8") as fh:
                    return json.load(fh)
        except (OSError, ValueError, PermissionError):
            continue
    return {}


def _kind(s):
    if s.get("video"):
        return "YouTube video (transcribed)"
    if s.get("kind") == "social":
        return "Reddit post"
    if str(s.get("origin") or "") in ("upload", "file"):
        return "your file"
    if s.get("reused"):
        return "Library page you ticked"
    if s.get("pack"):
        return "data pack source"
    return "web or news page"


def _calls(tid):
    c = store.conn()
    cols = {r[1] for r in c.execute("PRAGMA table_info(spend)")}
    if "label" not in cols:
        return []
    keep = [k for k in ("ts", "model", "input_tokens", "output_tokens", "seconds", "load_seconds", "prompt_seconds", "num_ctx")
            if k in cols]
    return [dict(r) for r in c.execute(f"SELECT {', '.join(keep)} FROM spend WHERE label = ? ORDER BY ts", (tid,))]


def _steps(tid):
    rows = store.conn().execute("SELECT ts, data FROM events WHERE task_id = ? AND kind = 'step_timed' ORDER BY id", (tid,)).fetchall()
    out = []
    for r in rows:
        d = json.loads(r["data"])
        out.append({"specialist": d.get("specialist") or "", "doing": d.get("doing") or "", "seconds": float(d.get("seconds") or 0),
                    "end": float(r["ts"]), "start": float(r["ts"]) - float(d.get("seconds") or 0), "calls": []})
    return out


def _tick_key(doing):
    """Progress lines of one step ("question 1 of 3: 20 of 179 asked", "... 40 of 179 asked") share the words before
    the last colon; without a colon, the words with the numbers taken out."""
    return doing.rsplit(":", 1)[0] if ":" in doing else re.sub(r"\d+", "#", doing)


def _merge_ticks(steps):
    """Consecutive progress lines of one step become one line: the last line's words, the time added up, every model
    call kept (28 Nov, live page: one pack read showed as fifteen steps)."""
    out = []
    for s in steps:
        last = out[-1] if out else None
        if last and last["specialist"] == s["specialist"] and _tick_key(last["doing"]) == _tick_key(s["doing"]):
            last.update(doing=s["doing"], seconds=round(last["seconds"] + s["seconds"], 1), end=s["end"])
            last["calls"].extend(s["calls"])
            last["ticks"] = last.get("ticks", 1) + 1
        else:
            out.append(dict(s, calls=list(s["calls"])))
    return out


def _skills(tid):
    rows = store.conn().execute("SELECT data FROM events WHERE task_id = ? AND kind = 'skill_used' ORDER BY id", (tid,)).fetchall()
    seen, out = set(), []
    for r in rows:
        d = json.loads(r["data"])
        key = (d.get("skill"), d.get("version"))
        if key in seen:
            continue
        seen.add(key)
        out.append({"skill": d.get("skill"), "version": d.get("version"), "chosen_by": d.get("chosen_by") or "code",
                    "kind": d.get("kind") or "specialist"})
    return out


def _notes(tid):
    """The run's other recorded decisions, in plain words."""
    words = {"sources_off_topic": "Pages left out as off the subject", "period_filled": "Period filled with older pages",
             "early_reader_used": "Sources read while still collecting", "packs_skipped": "Data packs skipped",
             "youtube_skipped": "YouTube skipped", "library_picks_skipped": "Ticked Library pages could not be read",
             "relevance_gate": "Relevance to the request"}
    rows = store.conn().execute(f"SELECT kind, data FROM events WHERE task_id = ? AND kind IN ({','.join('?' * len(words))}) ORDER BY id",
                                (tid, *words)).fetchall()
    out = []
    for r in rows:
        d = {k: v for k, v in json.loads(r["data"]).items() if k != "trace"}
        if r["kind"] == "sources_off_topic":
            d = {"left out": len(d.get("dropped") or []), "examples": [x.get("title") for x in (d.get("dropped") or [])[:3]]}
        elif r["kind"] == "relevance_gate":                # (28 Nov) each relevance test: what it kept, judged and left out
            from . import relevance
            d = {"stage": d.get("stage") or "", "result": relevance.describe(d), "subject": d.get("subject") or "",
                 "examples left out": (d.get("examples") or [])[:3]}
        out.append({"what": words[r["kind"]], "detail": d})
    return out


def account(tid):
    t = store.get_task(tid)
    if not t:
        return None
    calls = _calls(tid)
    steps = _steps(tid)
    for call in calls:                                   # each model call goes under the step it ran in
        ts = float(call.get("ts") or 0)
        host = next((s for s in steps if s["start"] - 1 <= ts <= s["end"] + 1), None)
        (host["calls"] if host else []).append(call)
    loose = [c for c in calls if not any(c in s["calls"] for s in steps)]
    steps = _merge_ticks(steps)
    stages = []
    for n in t.get("nodes") or []:
        mine = [s for s in steps if s["specialist"] == n["specialist"]]
        started, finished = n.get("started"), n.get("finished")
        stages.append({"specialist": n["specialist"], "model": n.get("model") or "", "state": n.get("state"),
                       "seconds": round((finished or 0) - (started or 0), 1) if started and finished else None,
                       "summary": n.get("summary") or n.get("error") or "",
                       "steps": [{k: s[k] for k in ("doing", "seconds", "calls")} for s in mine]})
    rec =_sources_record(t) if t["kind"] == "research_report" else {}
    srcs = rec.get("sources") or []
    by_kind = {}
    for s in srcs:
        by_kind[_kind(s)] = by_kind.get(_kind(s), 0) + 1
    packs = rec.get("data_packs") or {}
    b = t.get("brief") or {}
    try:
        from . import hic
        pack_names = {p: str(hic.PACKS.get(p) or p) for p in set(packs.get("chosen") or []) | set((packs.get("reddit") or {}).get("by_pack") or {})}
    except Exception:
        pack_names = {}
    research = {
        "queries": [q for q in (rec.get("queries") or []) if q],
        "window": {k: (rec.get("window") or {}).get(k) for k in ("label", "since", "until", "why")} if rec.get("window") else None,
        "fill": rec.get("fill"),
        "packs": {"chosen": packs.get("chosen") or [], "chosen_by": packs.get("chosen_by") or "",
                  "coverage": packs.get("coverage"), "query": packs.get("query") or "", "names": pack_names},
        "reddit": packs.get("reddit"), "youtube": packs.get("youtube"),
        "sources_by_kind": by_kind, "sources": len(srcs),
        "publishers": sorted({str(s.get("publisher") or "") for s in srcs if s.get("publisher")})[:60],
    } if rec else None
    choices = {k: b.get(k) for k in ("packs", "selected_packs", "period", "depth", "required_sources", "publications",
                                     "library_picks", "video_picks", "video_offered", "audience") if b.get(k) not in (None, "", [])}
    return {"task_id": tid, "kind": t["kind"], "status": t["status"], "stages": stages, "unplaced_calls": loose,
            "models": sorted({c.get("model") for c in calls if c.get("model")} | {s["model"] for s in stages if s["model"]}),
            "calls": len(calls), "tokens_in": sum(int(c.get("input_tokens") or 0) for c in calls),
            "tokens_out": sum(int(c.get("output_tokens") or 0) for c in calls),
            "skills": _skills(tid), "research": research, "notes": _notes(tid), "choices": choices}
