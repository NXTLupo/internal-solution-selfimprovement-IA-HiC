"""Is the computer free for heavy scheduled work? (29 Nov 2026, plans/schedule-2026-11-29/SCHEDULE-PLAN.md, plan step 4)

Measured that afternoon: the RTX 5090 Laptop GPU at 91 to 94 % and 86 C, 98 W, while IA Next's task list was empty;
Ollama's model server held 92 % of it (an IA Next idle-pass model call that /api/busy does not count), with ComfyUI and
the ChatGPT app also on the card. A due research run started then would have queued behind it and heated the laptop
further. So before a heavy scheduled run starts, every source this container can read is checked:
- IA Next's own work: tasks, running plans, approved media, reviews, and any model call holding the card (lanes);
- the picture engine's queue (ComfyUI);
- the models Ollama has loaded;
- the host GPU, from the host probe (scripts/gpu_probe.ps1 writes utilization, memory, temperature, power source
  and the top GPU processes from Windows' "GPU Engine" counters to a folder mounted read-only at /host-probe), used
  only while its reading is fresh;
- the container's CPU;
- the person: a message in the last few minutes means they are working.
`check()` returns {"clear", "reasons", "readings", "sources"}; the reasons are said in plain words on the panel and the
run waits. A reading this container cannot make is left out and named, never guessed.
"""
import json
import os
import time

import httpx

from . import config, store

PROBE_DIR = os.environ.get("IA_NEXT_HOST_PROBE", "/host-probe")
PROBE_FRESH = 180                     # seconds a host reading stays usable
_CACHE = {"at": 0.0, "value": None}


def host_probe(path=None, now=None):
    """The host's latest GPU reading, or None when there is none or it is stale."""
    p = path or os.path.join(PROBE_DIR, "gpu.json")
    try:
        with open(p, encoding="utf-8-sig") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    age = (now or time.time()) - float(d.get("ts") or 0)
    if age > PROBE_FRESH:
        return None
    d["age_s"] = round(age)
    return d


def awake_helper(path=None, now=None):
    """What the host keep-awake helper (scripts/keep_awake_for_schedules.ps1) is doing: {"held", "wanted", "age_s"},
    or None when it is not running (its file is missing or older than PROBE_FRESH)."""
    p = path or os.path.join(PROBE_DIR, "awake.json")
    try:
        with open(p, encoding="utf-8-sig") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    age = (now or time.time()) - float(d.get("ts") or 0)
    if age > PROBE_FRESH:
        return None
    return {"held": bool(d.get("held")), "wanted": bool(d.get("wanted")), "age_s": round(age)}


def _picture_queue():
    try:
        r = httpx.get(config.COMFY_URL + "/queue", timeout=3)
        d = r.json()
        return len(d.get("queue_running") or []) + len(d.get("queue_pending") or [])
    except Exception:
        return None


def _ollama_loaded():
    try:
        r = httpx.get(config.OLLAMA_URL + "/api/ps", timeout=3)
        return [{"name": m.get("name"), "vram_gb": round((m.get("size_vram") or 0) / 1e9, 1)} for m in r.json().get("models") or []]
    except Exception:
        return None


def _cpu():
    try:
        import psutil
        return round(psutil.cpu_percent(interval=0.4))
    except Exception:
        return None


def ia_work():
    """IA Next's own work in flight: [{"what", "kind"}]."""
    out = []
    try:
        from . import hicmigrate
        for t in store.list_tasks(limit=200):
            if t["status"] in ("queued", "running", "stopping"):
                out.append({"what": f"{t['kind'].replace('_', ' ')} ({t['status']})", "kind": t["kind"],
                            "background": t["kind"] in hicmigrate.BACKGROUND_KINDS})
    except Exception:
        pass
    try:
        from . import plan
        if plan._db().execute("SELECT 1 FROM plans WHERE status = 'running' LIMIT 1").fetchone():
            out.append({"what": "a plan card running", "kind": "plan", "background": False})
    except Exception:
        pass
    try:
        from . import media
        if media.inflight():
            out.append({"what": "an approved picture or video", "kind": "media", "background": False})
    except Exception:
        pass
    try:
        from . import skills
        cand = skills.eval_running()
        if cand:                               # (29 Nov) a held-out test of new instructions is heavy work: one at a time
            out.append({"what": "testing new instructions on past work", "kind": "skill_test", "background": True})
    except Exception:
        pass
    try:
        from . import lanes
        snap = lanes.snapshot()
        running = [k for k in (snap.get("card") or {}).get("running") or [] if k != "embed"]
        if running and not any(not w["background"] for w in out):
            out.append({"what": f"a model call ({', '.join(running)})", "kind": "model_call", "background": True})
    except Exception:
        pass
    return out


def person_active(minutes):
    """True when the person sent a message in the last `minutes`."""
    try:
        r = store.conn().execute("SELECT MAX(ts) AS t FROM events WHERE kind = 'user_message'").fetchone()
        return bool(r and r["t"] and time.time() - float(r["t"]) < minutes * 60)
    except Exception:
        return False


def readings(probe=None, picture=None, loaded=None, cpu=None, work=None, cache_seconds=20):
    """Everything readable now (cached for a few seconds so the panel and the scheduler share one reading)."""
    if all(x is None for x in (probe, picture, loaded, cpu, work)) and time.time() - _CACHE["at"] < cache_seconds and _CACHE["value"]:
        return _CACHE["value"]
    out = {"gpu": probe if probe is not None else host_probe(), "picture_queue": picture if picture is not None else _picture_queue(),
           "ollama": loaded if loaded is not None else _ollama_loaded(), "cpu_pct": cpu if cpu is not None else _cpu(),
           "ia_work": work if work is not None else ia_work(), "at": time.time()}
    _CACHE.update(at=time.time(), value=out)
    return out


def check(settings, read=None, active=None):
    """{"clear", "reasons", "readings", "sources", "missing"} for a heavy scheduled run under these settings."""
    r = read or readings()
    s = settings or {}
    reasons, sources, missing = [], ["IA Next's own work"], []
    work = r.get("ia_work") or []
    fg = [w for w in work if not w.get("background")]
    if fg:
        reasons.append("IA Next is busy with " + ", ".join(w["what"] for w in fg[:3]))
    elif work:
        reasons.append("IA Next's background work is using the model (" + ", ".join(w["what"] for w in work[:2]) + ")")
    if r.get("picture_queue") is None:
        missing.append("the picture engine")
    else:
        sources.append("the picture engine's queue")
        if r["picture_queue"]:
            reasons.append(f"the picture engine has {r['picture_queue']} job{'s' if r['picture_queue'] != 1 else ''} queued")
    g = r.get("gpu")
    if not g:
        missing.append("the host GPU (start scripts/gpu_probe.ps1 to let IA Next see it)")
    else:
        sources.append("the host GPU probe")
        util, temp = g.get("util_pct"), g.get("temp_c")
        top = ", ".join(f"{p.get('name')} {round(p.get('pct') or 0)}%" for p in (g.get("top") or [])[:3] if (p.get("pct") or 0) >= 5)
        if util is not None and util >= float(s.get("gpu_busy_pct", 60)):
            reasons.append(f"the GPU is {round(util)}% busy" + (f" ({top})" if top else ""))
        if temp is not None and temp >= float(s.get("gpu_temp_c", 85)):
            reasons.append(f"the GPU is at {round(temp)} C")
        if g.get("on_battery") and not s.get("run_on_battery"):
            reasons.append("the computer is on battery")
    if r.get("cpu_pct") is None:
        missing.append("the CPU")
    else:
        sources.append("the CPU")
        if r["cpu_pct"] >= float(s.get("cpu_pct", 85)):
            reasons.append(f"the CPU is {r['cpu_pct']}% busy")
    if s.get("idle_only", True):
        sources.append("your activity")
        is_active = person_active(int(s.get("active_minutes", 10))) if active is None else active
        if is_active:
            reasons.append(f"you sent a message in the last {int(s.get('active_minutes', 10))} minutes")
    return {"clear": not reasons, "reasons": reasons, "readings": r, "sources": sources, "missing": missing}
