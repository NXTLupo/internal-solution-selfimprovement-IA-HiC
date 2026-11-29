"""(29 Nov) Bring the live scheduled PP405 run in line with the fixed code: its off-topic early-filed pages leave the
engagement's Library (secondbrain.unfile), its themes are titled again (studio's new figure rule), and its run record,
notice and engagement memory note name those themes. Run inside the container."""
import json

from ia_next import memory, process, schedule, secondbrain, store, studio

TID = "task_e2167cf7bb06"
t = store.get_task(TID)
eid = t["engagement_id"]
kept = {s["id"] for s in (process._sources_record(t) or {}).get("sources") or []}
extra = sorted(set(secondbrain._map(eid)) - kept)
gone = secondbrain.unfile(eid, extra, since=float(t["created"]))
print("unfiled", gone, "off-topic pages:", extra)
studio._THEME_STATE.pop(TID, None)
with open(store.safe_path(eid, studio._task_rel(TID, "live.json")), encoding="utf-8") as fh:
    studio._LIVE[TID] = json.load(fh)              # a finished run's live view, from its saved file
studio.update_live_themes(eid, TID)
themes = studio.live_summary(t)["themes"]
print("themes now", themes)
run = [r for r in schedule.runs() if r.get("task_id") == TID][0]
out = dict(run["outcome"], themes=themes[:6],
           new_sources=store.conn().execute("SELECT COUNT(DISTINCT url) n FROM evidence WHERE engagement_id = ? AND added >= ?",
                                            (eid, float(t["created"]))).fetchone()["n"])
schedule._set_run(run["id"], outcome=out)
body = (f"{out['new_sources']} pages from {run.get('window_since') or 'the period'} read and filed in the Library. "
        f"Themes: {'; '.join(themes[:4])}. {out.get('summary', '')}").strip()
with store._LOCK:
    schedule._db().execute("UPDATE schedule_notices SET body = ? WHERE run_id = ?", (body, run["id"]))
for n in memory.scoped_notes("engagement", eid):
    if n["text"].startswith("Research of ") and str(TID) in str(n.get("source") or ""):
        memory.drop_note(n["id"], reason="themes re-titled")
studio.remember_run(eid, TID, t["brief"])
print("memory", [n["text"][:300] for n in memory.scoped_notes("engagement", eid)])
print("notice", body[:400])
