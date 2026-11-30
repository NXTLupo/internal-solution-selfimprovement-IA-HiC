"""Instructions change on their own when they need to, behind the held-out test and the canary, visible under Scheduled
work (owner, 29 Nov: "sometimes skills and expert instructions would need to get updated, RIGHT"; on promotion: "yes,
and will those be visible in the Scheduled tab?")."""
import json
import os
import time

import pytest

from ia_next import governor, improve, lessons, schedule, skills, store

SKILL = "audio_producer"


@pytest.fixture
def clean():
    skills.seed(SKILL, skills.default_text(SKILL))
    yield
    db = skills._db()
    db.execute("DELETE FROM skill_versions WHERE skill = ? AND reason != 'seed'", (SKILL,))
    db.execute("UPDATE skill_versions SET status = 'active' WHERE skill = ? AND reason = 'seed'", (SKILL,))
    skills._AUTO.update(thread=None, candidate=None)


def _cand(reason="from 2 audio_overview tasks failing quotes_in_sources; tasks: t1, t2", extra=" Every claim names its source."):
    got = skills.propose(SKILL, skills.default_text(SKILL) + extra, reason)
    assert got["accepted"], got
    return got["id"]


def test_only_untested_candidates_the_system_drafted_wait_for_a_test(clean):
    a = _cand()
    b = _cand("typed by a person", " A person's edit.")
    ids = [c["id"] for c in skills.auto_pending()]
    assert a in ids and b not in ids


def test_a_test_starts_only_when_the_computer_is_free(clean, monkeypatch):
    _cand()
    monkeypatch.setattr(governor, "check", lambda *a, **k: {"clear": False, "reasons": ["the GPU is 80% busy"]})
    got = skills.auto_step()
    assert got.get("waiting") and "GPU" in got["why"][0]


def test_a_passing_version_is_tried_on_one_report_in_three_and_a_failing_one_is_retired(clean, monkeypatch):
    good = _cand()
    def fake_eval(cid, *a, **k):              # as the real one: the result is saved with the version
        ev = {"passed": True, "cases": [{}, {}], "mean_gain": 0.12, "noise_band": 0.03}
        skills._db().execute("UPDATE skill_versions SET eval_json = ? WHERE id = ?", (json.dumps(ev), cid))
        return ev
    monkeypatch.setattr(skills, "evaluate", fake_eval)
    skills._run_auto(dict(skills._db().execute("SELECT * FROM skill_versions WHERE id = ?", (good,)).fetchone()))
    assert skills._db().execute("SELECT status FROM skill_versions WHERE id = ?", (good,)).fetchone()["status"] == "canary"
    assert any("being tried" in n["title"] for n in schedule.notices())
    bad = _cand(extra=" A worse rule.")
    monkeypatch.setattr(skills, "evaluate", lambda *a, **k: {"passed": False, "cases": [{}], "mean_gain": -0.2, "noise_band": 0.03})
    skills._run_auto(dict(skills._db().execute("SELECT * FROM skill_versions WHERE id = ?", (bad,)).fetchone()))
    row = skills._db().execute("SELECT status, eval_json FROM skill_versions WHERE id = ?", (bad,)).fetchone()
    assert row["status"] == "retired" and "did not score better" in json.loads(row["eval_json"])["retired_why"]


def test_a_kept_canary_records_what_it_replaced_so_roll_back_puts_it_back_and_stop_retires_one(clean, monkeypatch):
    seed_id = skills._db().execute("SELECT id FROM skill_versions WHERE skill = ? AND status = 'active'", (SKILL,)).fetchone()["id"]
    c = _cand()
    skills._db().execute("UPDATE skill_versions SET status = 'canary', eval_json = ? WHERE id = ?", (json.dumps({"passed": True}), c))
    monkeypatch.setattr(skills, "_served_tasks", lambda skill, version, since: ["a", "b", "c"])
    monkeypatch.setattr(skills, "_outcome_full", lambda tids: (0.0, 0, 3, 1.0))
    out = [d for d in skills.review_canaries() if d["skill"] == SKILL]
    assert out and out[0]["kept"]
    ev = json.loads(skills._db().execute("SELECT eval_json FROM skill_versions WHERE id = ?", (c,)).fetchone()["eval_json"])
    assert ev["replaced"] == seed_id
    view = [x for x in skills.changes() if x["id"] == c][0]
    assert view["state"] == "In use" and view["can_roll_back"] and view["added"] == ["Every claim names its source."]
    skills.rollback(c)
    assert skills._db().execute("SELECT status FROM skill_versions WHERE id = ?", (seed_id,)).fetchone()["status"] == "active"
    d = _cand(extra=" Another rule.")
    assert skills.stop(d)["stopped"] == d


def test_a_canary_whose_first_drafts_have_more_problems_is_retired(clean, monkeypatch):
    c = _cand()
    skills._db().execute("UPDATE skill_versions SET status = 'canary' WHERE id = ?", (c,))
    monkeypatch.setattr(skills, "_served_tasks", lambda skill, version, since: ["a", "b", "c"] if version > 1 else ["d", "e"])
    calls = iter([(0.0, 0, 3, 4.0), (0.0, 0, 2, 1.0)])
    monkeypatch.setattr(skills, "_outcome_full", lambda tids: next(calls))
    out = [d for d in skills.review_canaries() if d["skill"] == SKILL]
    assert out and not out[0]["kept"]


def test_an_evaluation_skips_the_approval_card_when_auto_and_pauses_when_the_person_returns(clean):
    c = _cand()
    got = skills.evaluate(c, lambda *a: ("", ""), cases=[{"id": "x", "engagement_id": "e", "brief": "{}"}], auto=True,
                          keep_going=lambda: False)
    assert got.get("paused") or got.get("cases") is not None
    assert skills._db().execute("SELECT eval_json FROM skill_versions WHERE id = ?", (c,)).fetchone()["eval_json"] is None


def test_the_governor_counts_a_running_test_as_heavy_background_work(monkeypatch):
    monkeypatch.setattr(skills, "eval_running", lambda: "skill_x")
    assert any(w["kind"] == "skill_test" for w in governor.ia_work())


def test_a_lesson_that_did_not_help_drafts_new_instructions(monkeypatch):
    rule, kind = "naked-number", "research_report"
    monkeypatch.setattr(improve, "draft", lambda skill, failures, call=None: skills.default_text(skill) + " Keep every figure inside its quote.")
    got = lessons.escalate(rule, kind, 4.0, 4.5, ["t1", "t2", "t3"])
    try:
        assert got.get("id") and got.get("version")
        row = skills._db().execute("SELECT reason, skill FROM skill_versions WHERE id = ?", (got["id"],)).fetchone()
        assert row["skill"] == improve.SKILL_FOR_KIND[kind] and row["reason"].startswith("lesson:")
        assert got["id"] in [c["id"] for c in skills.auto_pending()]
    finally:
        skills._db().execute("DELETE FROM skill_versions WHERE id = ?", (got.get("id"),))


def test_improve_proposes_without_an_approval_card_in_the_local_build():
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "improve.py"), encoding="utf-8").read()
    assert "if got.get(\"accepted\") and skills.AUTO:" in src
    sched = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "schedule.py"), encoding="utf-8").read()
    assert '("instruction tests", lazy("skills", "auto_step"))' in sched


def test_the_panel_shows_instruction_changes_and_the_route_is_reachable():
    app_js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    for s in ("function instructionRows(", "/api/skills/changes", "Roll back", "What changes", "one report in three"):
        assert s in app_js, s
    from fastapi.testclient import TestClient
    from ia_next.app import app
    r = TestClient(app).get("/api/skills/changes")
    assert r.status_code == 200 and "changes" in r.json()


def test_between_cases_a_test_waits_for_a_hot_graphics_card_and_stops_when_the_person_returns(monkeypatch):
    temps = iter([88.0, 86.0, 80.0])
    monkeypatch.setattr(governor, "host_probe", lambda *a, **k: {"temp_c": next(temps)})
    monkeypatch.setattr(governor, "person_active", lambda minutes: False)
    slept = []
    assert skills._keep_testing(sleep=lambda s: slept.append(s), now=lambda: 0.0) is True
    assert len(slept) == 2                                   # waited twice, then the card was cool enough
    monkeypatch.setattr(governor, "person_active", lambda minutes: True)
    assert skills._keep_testing(sleep=lambda s: None, now=lambda: 0.0) is False


def test_a_background_call_gives_the_card_back_when_the_person_writes(monkeypatch):
    from ia_next import providers
    assert issubclass(providers.Yielded, Exception)
    token = providers.YIELD_IF.set(lambda: True)
    try:
        import pytest as _pt
        with _pt.raises(providers.Yielded):
            providers.claude("qwen3.8:27b-q4_K_M", "s", [{"role": "user", "content": "hi"}], providers.Ledger(), max_tokens=10)
    finally:
        providers.YIELD_IF.reset(token)
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "skills.py"), encoding="utf-8").read()
    assert "providers.YIELD_IF.set(_person_since(started))" in src and "except providers.Yielded:" in src


def test_tests_start_only_while_the_person_sleeps_or_after_a_long_absence(clean, monkeypatch):
    _cand()
    monkeypatch.setattr(governor, "check", lambda *a, **k: {"clear": True, "reasons": []})
    monkeypatch.setattr(governor, "person_active", lambda minutes: minutes >= skills.AUTO_AWAY_MINUTES)
    from ia_next import schedparse
    monkeypatch.setattr(schedparse, "in_window", lambda *a, **k: False)
    got = skills.auto_step()
    assert got.get("waiting") and "while you sleep" in got["why"][0]


def test_a_live_result_question_is_a_web_question():
    from ia_next import webanswer
    for said in ("what was the score of the warriors game tonight", "who won the game last night", "what's the weather today",
                 "when is shopify's next earnings call"):
        assert webanswer.wants(said), said
    for said in ("make a deck about game design", "score this resume", "what is a good final slide"):
        assert not webanswer.wants(said), said
