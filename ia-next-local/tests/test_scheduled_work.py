"""Scheduled deep research that runs while you sleep (29 Nov 2026, plans/schedule-2026-11-29/SCHEDULE-PLAN.md): calendar
rules in the person's time zone, runs as records with exit reasons, the resource governor, the sleep window, delta
research, headless approvals, notices and the morning digest, the isolated idle pass."""
import datetime as dt
import json
import os
import time
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from ia_next import agent, app as app_module, config, control, governor, providers, schedule, smalltalk, store, verify

TZ = "America/Los_Angeles"
Z = ZoneInfo(TZ)
CLEAR = lambda st: {"clear": True, "reasons": [], "readings": {}, "sources": [], "missing": []}       # noqa: E731
BUSY = lambda st: {"clear": False, "reasons": ["the GPU is 92% busy (llama-server 92%)"], "readings": {}, "sources": [], "missing": []}  # noqa: E731


@pytest.fixture(autouse=True)
def fresh(tmp_path):
    store.reset_for_tests(str(tmp_path / "t.sqlite3"))
    config.ensure_dirs()
    schedule.set_settings({"tz": TZ, "sleep_start": "23:00", "sleep_end": "07:00"})
    yield


def at(y, mo, d, h, mi=0):
    return dt.datetime(y, mo, d, h, mi, tzinfo=Z).timestamp()


SUNDAY_3PM = at(2026, 11, 29, 15)


def _fake_launch(monkeypatch, calls):
    def launch(args):
        calls.append({"args": dict(args), "turn": dict(store.TURN.get() or {})})
        eid = args["engagement_id"]
        tid, _ = store.create_task(eid, "research_report", {"goal": args["goal"]}, 1.0, f"r-{time.time_ns()}")
        return {"task_id": tid, "engagement_id": eid, "started": True}
    monkeypatch.setattr(agent, "launch_research", launch)


def test_a_topic_watch_runs_when_due_with_its_packs_headless_and_only_since_the_last_good_run(monkeypatch):
    calls = []
    _fake_launch(monkeypatch, calls)
    v = schedule.make("topic_watch", {"freq": "daily", "time": "2:00 PM"}, args={"topic": "PP405 hair loss trials", "packs": ["mens_health"]},
                      now=SUNDAY_3PM - 3600 * 2)
    assert v["when"] == "Every day at 2:00 PM" and store.get_engagement(v["engagement_id"])["settings"]["packs"] == ["mens_health"]
    fired = schedule.tick(lambda *a: {}, now=SUNDAY_3PM, check=CLEAR)
    assert fired == [v["id"]]
    a = calls[0]["args"]
    assert a["packs"] == ["mens_health"] and a["window"]["days"] == 30 and a["depth"] == "fast" and calls[0]["turn"]["headless"] is True
    run = schedule.runs(v["id"])[0]
    assert run["status"] == "running" and run["task_id"]
    # the task finishes with two new pages: the run is done, with a notice
    store.add_evidence(v["engagement_id"], "S1", "https://x.example/1", "One", "text one")
    store.add_evidence(v["engagement_id"], "S2", "https://x.example/2", "Two", "text two")
    store.update_task(run["task_id"], status="done", summary="Two new trial reports")
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM + 60, check=CLEAR)
    done = schedule.get_run(run["id"])
    assert done["status"] == "done" and done["outcome"]["new_sources"] == 2
    n = schedule.notices()[0]
    assert n["level"] == "done" and "2 pages from the last 30 days read and filed in the Library" in n["body"] and n["task_id"] == run["task_id"]
    # the next day's run researches only since this one
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM + 86400, check=CLEAR)
    assert calls[1]["args"]["window"]["days"] == 2 and "since the last scheduled run" in calls[1]["args"]["window"]["why"]


def test_heavy_work_waits_while_the_computer_is_busy_and_says_why_then_gives_up(monkeypatch):
    calls = []
    _fake_launch(monkeypatch, calls)
    v = schedule.make("topic_watch", {"freq": "daily", "time": "2:00 PM"}, args={"topic": "GLP-1 pricing"}, now=SUNDAY_3PM - 7200)
    assert schedule.tick(lambda *a: {}, now=SUNDAY_3PM, check=BUSY) == []
    run = schedule.runs(v["id"])[0]
    assert run["status"] == "deferred" and "GPU is 92% busy (llama-server" in run["reason"] and not calls
    late = SUNDAY_3PM + 7 * 3600
    schedule.tick(lambda *a: {}, now=late, check=BUSY)
    assert schedule.get_run(run["id"])["status"] == "skipped" and "stayed busy" in schedule.notices()[0]["body"]


def test_a_while_i_sleep_run_never_starts_outside_the_sleep_window(monkeypatch):
    calls = []
    _fake_launch(monkeypatch, calls)
    v = schedule.make("topic_watch", {"freq": "daily", "time": "3:00 PM"}, args={"topic": "PP405"}, asleep=True, now=SUNDAY_3PM - 3600)
    first = dt.datetime.fromtimestamp(v["next_run"], Z)
    assert (first.hour, first.minute) == (23, 0)                          # 3 pm moved into the window that night
    schedule.tick(lambda *a: {}, now=v["next_run"] - 60, check=CLEAR)
    assert not calls
    schedule.tick(lambda *a: {}, now=v["next_run"] + 30, check=CLEAR)
    assert len(calls) == 1 and calls[0]["args"]["depth"] == "deep"          # night runs go deep


def test_one_heavy_scheduled_run_at_a_time(monkeypatch):
    calls = []
    _fake_launch(monkeypatch, calls)
    a = schedule.make("topic_watch", {"freq": "daily", "time": "2:00 PM"}, args={"topic": "PP405"}, now=SUNDAY_3PM - 7200)
    b = schedule.make("topic_watch", {"freq": "daily", "time": "2:00 PM"}, args={"topic": "minoxidil"}, now=SUNDAY_3PM - 7200)
    schedule.tick(lambda *x: {}, now=SUNDAY_3PM, check=CLEAR)
    assert len(calls) == 1
    waiting = [r for r in schedule.runs() if r["status"] == "deferred"]
    assert waiting and waiting[0]["reason"] == "another scheduled run is running"
    assert {a["id"], b["id"]} >= {r["schedule_id"] for r in schedule.runs()}


def test_missed_runs_follow_the_catch_up_setting(monkeypatch):
    calls = []
    _fake_launch(monkeypatch, calls)
    schedule.set_settings({"catch_up": "skip"})
    v = schedule.make("topic_watch", {"freq": "daily", "time": "9:00 AM"}, args={"topic": "PP405"}, now=at(2026, 11, 29, 8))
    schedule.tick(lambda *x: {}, now=at(2026, 11, 29, 14), check=CLEAR)     # the computer was off at 9
    assert schedule.runs(v["id"])[0]["status"] == "skipped" and not calls
    schedule.set_settings({"catch_up": "next_window"})
    w = schedule.make("topic_watch", {"freq": "daily", "time": "1:00 AM"}, args={"topic": "minoxidil"}, asleep=True, now=at(2026, 11, 29, 0))
    schedule.tick(lambda *x: {}, now=at(2026, 11, 29, 12), check=CLEAR)
    r = schedule.runs(w["id"])[0]
    assert r["status"] == "deferred" and dt.datetime.fromtimestamp(r["next_try"], Z).hour == 23


def test_an_unattended_run_never_waits_on_an_approval():
    v = schedule.make("reminder", {"freq": "daily", "time": "2:00 PM"}, args={"text": "a deck"}, now=SUNDAY_3PM - 7200)
    s = schedule.get(v["id"])
    with store._LOCK:
        schedule._db().execute("UPDATE schedules SET kind = 'tool', tool = 'start_deck', rule = ? WHERE id = ?", (s["rule"], v["id"]))
    schedule.tick(lambda tool, args: {"approval": "pending", "approval_id": "appr_1"}, now=SUNDAY_3PM, check=CLEAR)
    run = schedule.runs(v["id"])[0]
    assert run["status"] == "needs_ok" and schedule.get(v["id"])["failures"] == 0
    assert schedule.notices()[0]["level"] == "ask"


def test_reminders_and_the_morning_digest():
    v = schedule.make("reminder", {"freq": "once", "date": "2026-11-30", "time": "9:00 AM"}, args={"text": "review the deck"}, now=SUNDAY_3PM)
    schedule.tick(lambda *a: {}, now=at(2026, 11, 30, 9, 1), check=CLEAR)
    assert schedule.runs(v["id"])[0]["status"] == "done" and schedule.get(v["id"])["status"] == "done"     # a one-off ends
    seen = {}

    def fake(model, system, messages, ledger=None, **kw):
        seen["msg"] = messages[0]["content"]
        return "Morning.", None, None
    smalltalk.reply("good morning", call=fake)
    assert "Scheduled work that finished since they last looked" in seen["msg"] and "review the deck" in seen["msg"]
    assert schedule.overnight() == []                                      # told once


def test_too_little_new_evidence_is_nothing_new_not_a_failure(monkeypatch):
    calls = []
    _fake_launch(monkeypatch, calls)
    v = schedule.make("topic_watch", {"freq": "daily", "time": "2:00 PM"}, args={"topic": "PP405"}, now=SUNDAY_3PM - 7200)
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM, check=CLEAR)
    run = schedule.runs(v["id"])[0]
    store.update_task(run["task_id"], status="failed", error="only 1 source published in the last 30 days could be read on this subject, which is too few to build on.")
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM + 60, check=CLEAR)
    assert schedule.get_run(run["id"])["status"] == "nothing_new" and schedule.get(v["id"])["failures"] == 0


def test_a_run_over_its_time_is_stopped(monkeypatch):
    calls = []
    _fake_launch(monkeypatch, calls)
    schedule.set_settings({"max_minutes": 30})
    v = schedule.make("topic_watch", {"freq": "daily", "time": "2:00 PM"}, args={"topic": "PP405"}, now=SUNDAY_3PM - 7200)
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM, check=CLEAR)
    run = schedule.runs(v["id"])[0]
    store.update_task(run["task_id"], status="running")
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM + 31 * 60, check=CLEAR)
    assert schedule.get_run(run["id"])["status"] == "stopped" and store.get_task(run["task_id"])["status"] == "stopping"


def test_the_idle_pass_runs_every_step_even_when_one_fails():
    ran = []
    out = schedule.idle_pass([("one", lambda: ran.append(1)), ("broken", lambda: {}[0]), ("three", lambda: ran.append(3))])
    assert ran == [1, 3] and out["one"] == "ok" and out["broken"].startswith("KeyError") and schedule.idle_last()["steps"] == out


def test_the_calibration_check_reads_whole_judge_items(tmp_path, monkeypatch):
    eid = store.create_engagement("Cal", "o")
    tid, _ = store.create_task(eid, "research_report", {"goal": "g"}, 1.0, "cal-1")
    rp = tmp_path / "report.md"
    rp.write_text("x")
    (tmp_path / "verification.json").write_text(json.dumps({"judge": {"items": [{"criterion": "Every claim cites a source", "pass": True}]},
                                                            "deterministic_findings": [],
                                                            "first_draft": {"judge_failing": [{"criterion": "Every claim cites a source", "pass": False}]}}))
    store.update_task(tid, status="done", result_path=str(rp))
    store.event("scorecard", {"judge": {}}, eid, tid)
    assert isinstance(verify.judge_vs_code(), dict)                        # 244 failures since 28 Nov: "unhashable type: 'dict'"


def test_the_governor_names_what_is_using_the_computer():
    st = schedule.settings()
    read = {"gpu": {"util_pct": 92, "temp_c": 87, "on_battery": True, "top": [{"name": "llama-server", "pct": 92}, {"name": "chrome", "pct": 24}]},
            "picture_queue": 1, "ollama": [], "cpu_pct": 20, "ia_work": [{"what": "a model call (writer)", "kind": "model_call", "background": True}]}
    g = governor.check(st, read=read, active=False)
    assert not g["clear"]
    text = " | ".join(g["reasons"])
    assert "GPU is 92% busy (llama-server 92%, chrome 24%)" in text and "87 C" in text and "on battery" in text
    assert "background work" in text and "picture engine has 1 job" in text
    blind = governor.check(st, read={"gpu": None, "picture_queue": None, "ollama": None, "cpu_pct": None, "ia_work": []}, active=True)
    assert any("host GPU" in m for m in blind["missing"]) and any("sent a message" in r for r in blind["reasons"])


def test_the_host_probe_is_used_only_while_fresh(tmp_path):
    p = tmp_path / "gpu.json"
    p.write_text(json.dumps({"ts": time.time() - 30, "util_pct": 10}), encoding="utf-8-sig")
    assert governor.host_probe(str(p))["util_pct"] == 10
    p.write_text(json.dumps({"ts": time.time() - 900, "util_pct": 10}), encoding="utf-8")
    assert governor.host_probe(str(p)) is None


def test_the_panel_api(monkeypatch):
    c = TestClient(app_module.app)
    eid = store.create_engagement("Hair loss research", "o")
    r = c.post("/api/schedules", json={"kind": "research_refresh", "rule": {"freq": "weekly", "days": [0], "time": "1:00 AM"},
                                       "engagement_id": eid, "asleep": True})
    assert r.status_code == 200
    sv = r.json()["schedule"]
    assert sv["when"] == "Every Monday at 1:00 AM, while you sleep" and sv["created_by"] == "person"
    assert c.post("/api/schedules", json={"kind": "research_refresh", "rule": {"freq": "weekly", "time": "25:99"}, "engagement_id": eid}).status_code == 400
    assert c.post(f"/api/schedules/{sv['id']}/edit", json={"rule": {"freq": "daily", "time": "2:30 AM"}}).json()["schedule"]["when"] == "Every day at 2:30 AM, while you sleep"
    assert c.post(f"/api/schedules/{sv['id']}/pause").json()["schedule"]["status"] == "paused"
    assert c.post("/api/schedules/settings", json={"gpu_busy_pct": 5}).status_code == 400
    assert c.post("/api/schedules/settings", json={"sleep_start": "10:30 PM"}).json()["sleep_start"] == "22:30"
    monkeypatch.setattr(governor, "readings", lambda **k: {"gpu": None, "picture_queue": 0, "ollama": [], "cpu_pct": 5, "ia_work": []})
    res = c.get("/api/schedules/resources").json()
    assert "sleep" in res and isinstance(res["reasons"], list)
    assert c.get("/api/schedules/awake").json()["awake"] is False
    assert c.post(f"/api/schedules/{sv['id']}/delete").json() == {"ok": True}
    assert c.get(f"/api/schedules/{sv['id']}").status_code == 404


def test_a_schedule_asked_for_in_plain_words_is_made_by_code(monkeypatch):
    monkeypatch.setattr(providers, "claude", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model call expected")))
    conv = agent.Conversation(f"conv_sched_{time.time_ns()}")
    said = "every Monday at 2am research GLP-1 pricing news while I sleep"
    tok = store.TURN.set({"request": said, "focus": "", "packs": ["mens_health"]})
    try:
        out = agent._turn(conv.id, conv, said, providers.claude)
    finally:
        store.TURN.reset(tok)
    t = out["trace"][0]
    assert t["tool"] == "schedule_created" and t["output"]["schedule"]["when"] == "Every Monday at 2:00 AM, while you sleep"
    assert t["output"]["schedule"]["args"]["packs"] == ["mens_health"] and out["reply"].startswith("The research is scheduled")


def test_the_model_proposed_schedule_still_needs_approval_and_the_legacy_form_still_fires():
    first = schedule.create("task_status", {"task_id": "x"}, 15)
    assert first["approval"] == "pending"
    control.decide(first["approval_id"], True)
    s = schedule.create("task_status", {"task_id": "x"}, 15)
    calls = []
    assert schedule.tick(lambda tool, args: calls.append(tool) or {"ok": True}, now=s["next_run"] + 1) == [s["id"]] and calls == ["task_status"]
    assert schedule.runs(s["id"])[0]["status"] == "done"


def test_the_page_has_the_panel_the_card_and_notices():
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    for fn in ("async function paintSchedules(body)", "function resourceStrip(res)", "function scheduleCard(sv)",
               "async function scheduleNoticeShown(e)", "async function syncScheduleTz()"):
        assert fn in js, fn
    assert "e.kind === 'schedule_notice'" in js and "tr.tool === 'schedule_created'" in js


def test_a_scheduled_run_is_the_full_research_pipeline_that_files_everywhere(monkeypatch):
    # (owner, 29 Nov: "that deep research must extract themes, and fill the wiki/manifest/registry/library like any other")
    from ia_next import studio
    seen = {}

    def start(eid, brief, budget, idem):
        seen.update(eid=eid, brief=dict(brief))
        return "task_sched_full", True
    monkeypatch.setattr(studio, "start_research_task", start)
    v = schedule.make("topic_watch", {"freq": "daily", "time": "2:00 PM"}, args={"topic": "PP405 hair loss trials", "packs": ["mens_health"]},
                      now=SUNDAY_3PM - 7200)
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM, check=CLEAR)
    b = seen["brief"]
    assert seen["eid"] == v["engagement_id"] and b["packs"] == ["mens_health"] and b["window"]["days"] == 30 and b["goal"]
    for shortcut in ("collect_only", "evidence_only", "from_evidence", "analyse_only"):
        assert not b.get(shortcut), shortcut                                # it researches, groups themes and writes the report
    assert studio.LIBRARY_FILING is True                                    # new sources go to the Library, then HiC's wiki


def test_the_runs_themes_reach_the_run_record_and_the_notice(monkeypatch):
    calls = []
    _fake_launch(monkeypatch, calls)
    from ia_next import studio
    v = schedule.make("topic_watch", {"freq": "daily", "time": "2:00 PM"}, args={"topic": "PP405"}, now=SUNDAY_3PM - 7200)
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM, check=CLEAR)
    run = schedule.runs(v["id"])[0]
    monkeypatch.setattr(studio, "live_summary", lambda t: {"sources": 3, "findings": 5, "themes": ["Phase 2 trial results due", "Stem cell activation"]})
    store.add_evidence(v["engagement_id"], "S1", "https://x.example/1", "One", "text one")
    store.update_task(run["task_id"], status="done", summary="Report written")
    schedule.tick(lambda *a: {}, now=SUNDAY_3PM + 60, check=CLEAR)
    out = schedule.get_run(run["id"])["outcome"]
    assert out["themes"] == ["Phase 2 trial results due", "Stem cell activation"] and out["filed"]["library"] == 1
    assert "Themes: Phase 2 trial results due; Stem cell activation" in schedule.notices()[0]["body"]


def test_the_helper_command_carries_the_scripts_full_host_path(monkeypatch):
    # (owner, 29 Nov: "I tried to register the helper in the terminal") a relative path failed from the main repo folder
    monkeypatch.setenv("IA_NEXT_HOST_DIR", "D:/NXT-HUMANS_AI_CX_WORKBENCH-ia-next-local/ia-next-local")
    cmd = schedule.helper_command()
    assert cmd == ('powershell -ExecutionPolicy Bypass -File "D:' + chr(92) + "NXT-HUMANS_AI_CX_WORKBENCH-ia-next-local" + chr(92)
                   + "ia-next-local" + chr(92) + "scripts" + chr(92) + 'register_schedule_helpers.ps1" -WakeAt 00:55')


def test_the_keep_awake_helpers_report_is_read_while_fresh(tmp_path):
    p = tmp_path / "awake.json"
    p.write_text(json.dumps({"ts": time.time() - 20, "held": True, "wanted": True}), encoding="utf-8-sig")
    assert governor.awake_helper(str(p))["held"] is True
    p.write_text(json.dumps({"ts": time.time() - 900, "held": True}), encoding="utf-8")
    assert governor.awake_helper(str(p)) is None


def test_theme_titles_treat_names_as_names_and_never_end_mid_phrase():
    # (29 Nov, a scheduled PP405 run: 25 of 27 findings "stated a figure" because of PP405, Phase 2/3 and dates, so one
    # theme of eight could be titled)
    from ia_next import studio
    assert not studio._has_figure("Pelage began dosing in the Phase 2/3 AWAKEN trial for PP405 on 22 September 2026")
    assert not studio._has_figure("Men with Norwood IV-V hair loss and GLP-1 users in Q3")
    assert studio._has_figure("The trial enrolls 600 men") and studio._has_figure("31% saw denser hair")
    assert studio._head_before_figure("The AWAKEN trial is a randomized, double-blind, vehicle-controlled study planned to enroll 600 men") \
        == "The AWAKEN trial is a randomized, double-blind, vehicle-controlled study"
    assert studio._head_before_figure("In 31% of men") == ""
    assert studio.theme_name("Pelage Pharmaceuticals began dosing participants in the Phase 2/3 AWAKEN trial for PP405 in men in October 2026 across sites") \
        .endswith("for PP405 in men")


def test_a_scheduled_runs_verdict_names_the_checks_that_failed():
    """30 Nov: the verdict read keys the scorecard event never wrote, so it never named a failing check."""
    from ia_next import schedule, store
    eid = store.create_engagement("Verdict check", "o")
    tid = store.create_task(eid, "deck", {"request": "t"}, 0)
    tid = tid[0] if isinstance(tid, tuple) else tid["id"] if isinstance(tid, dict) else tid
    store.event("scorecard", {"hard_failed": ["no_internal_text"], "soft_failed": ["reads_well"], "passed": 4, "checks": 6, "judge": None}, eid, tid)
    assert schedule._verdict(tid) == {"passed": False, "failing": ["no_internal_text", "reads_well"]}
    store.event("scorecard", {"hard_failed": [], "soft_failed": [], "passed": 6, "checks": 6, "judge": None}, eid, tid)
    assert schedule._verdict(tid) == {"passed": True, "failing": []}

