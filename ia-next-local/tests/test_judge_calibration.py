"""The judge checked against the owner's verdicts (harness WS-H15, Uber item 44: a model judge anchored to human
grades): agreement over tasks with both a judge score and an owner verdict, the disagreements listed, a plain note when
nothing is graded yet, and a papercut once enough work is graded and agreement falls below the floor."""
from ia_next import papercuts, store, verify


def _graded(eid, judge, verdict):
    tid, _ = store.create_task(eid, "research_report", {"goal": "g"}, 0.0)
    store.update_task(tid, status="done")
    store.event("scorecard", {"hard_failed": [], "judge": judge}, eid, tid)
    if verdict:
        store.event("task_feedback", {"verdict": verdict, "text": "", "kind": "research_report"}, eid, tid)
    return tid


def test_nothing_graded_says_so():
    store.conn().execute("DELETE FROM events WHERE kind IN ('scorecard', 'task_feedback')")
    cal = verify.judge_calibration()
    assert cal["graded"] == 0 and cal["agreement"] is None and "Accept or reject" in cal["note"]


def test_agreement_counts_matches_and_lists_disagreements():
    store.conn().execute("DELETE FROM events WHERE kind IN ('scorecard', 'task_feedback')")
    eid = store.create_engagement("judge calibration", "o")
    _graded(eid, 0.8, "accept")
    _graded(eid, 0.2, "reject")
    wrong = _graded(eid, 1.0, "reject")                 # the judge passed what the owner rejected
    _graded(eid, 0.4, None)                             # judged, never graded: not counted
    cal = verify.judge_calibration()
    assert cal["graded"] == 3 and cal["agreement"] == round(2 / 3, 3)
    assert [d["task"] for d in cal["disagreements"]] == [wrong]


def test_low_agreement_on_enough_work_files_a_papercut():
    store.conn().execute("DELETE FROM events WHERE kind IN ('scorecard', 'task_feedback')")
    eid = store.create_engagement("judge calibration low", "o")
    for _ in range(5):
        _graded(eid, 1.0, "reject")
    before = sum(p["count"] for p in papercuts.grouped() if p["area"] == "judge")
    cal = verify.check_calibration()
    assert cal["agreement"] == 0.0
    assert sum(p["count"] for p in papercuts.grouped() if p["area"] == "judge") == before + 1


def test_high_agreement_files_nothing():
    store.conn().execute("DELETE FROM events WHERE kind IN ('scorecard', 'task_feedback')")
    eid = store.create_engagement("judge calibration high", "o")
    for _ in range(5):
        _graded(eid, 0.8, "accept")
    before = sum(p["count"] for p in papercuts.grouped() if p["area"] == "judge")
    assert verify.check_calibration()["agreement"] == 1.0
    assert sum(p["count"] for p in papercuts.grouped() if p["area"] == "judge") == before



def _verified(eid, items, first_failing, first_findings, final_findings):
    import json as _json
    import os as _os
    tid, _ = store.create_task(eid, "research_report", {"goal": "g"}, 0.0)
    folder = store.safe_path(eid, f"results/tasks/{tid}")
    _os.makedirs(folder, exist_ok=True)
    rp = _os.path.join(folder, "report.md")
    open(rp, "w", encoding="utf-8").write("r")
    with open(_os.path.join(folder, "verification.json"), "w", encoding="utf-8") as fh:
        _json.dump({"score": 1.0, "judge": {"items": items}, "deterministic_findings": final_findings,
                    "first_draft": {"judge_failing": first_failing, "deterministic_findings": first_findings}}, fh)
    store.update_task(tid, status="done", result_path=rp)
    store.event("scorecard", {"hard_failed": [], "judge": 1.0}, eid, tid)
    return tid


def test_the_judge_is_measured_against_the_code_checks():
    """27 Nov: the code is ground truth on two narrow questions the judge also answers (quotes in their sources, banned
    wording), so the judge is calibrated without human grades."""
    store.conn().execute("DELETE FROM events WHERE kind IN ('scorecard', 'task_feedback')")
    eid = store.create_engagement("judge vs code", "o")
    sup = "Every factual claim is supported by a cited source passage"
    lang = "Plain, literal business language with no metaphors or slogans"
    # agrees on both drafts: the judge passed and the code found nothing
    _verified(eid, [{"criterion": sup, "pass": True}, {"criterion": lang, "pass": True}], [], [], [])
    # the first draft had an unsupported quote the judge failed (agreement); the final draft passed a slop phrase (miss)
    _verified(eid, [{"criterion": sup, "pass": True}, {"criterion": lang, "pass": True}], [sup],
              [{"rule": "quote-not-in-source"}], [{"rule": "slop"}])
    out = verify.judge_vs_code()
    s, l = out["by_criterion"]["support"], out["by_criterion"]["language"]
    assert s["drafts"] == 4 and s["agree"] == 4 and s["code_found"] == 1
    assert l["drafts"] == 4 and l["agree"] == 3 and l["judge_passed_code_found"] == 1
    assert out["drafts_compared"] == 8 and out["agreement"] == round(7 / 8, 3)
    assert verify.judge_calibration()["against_code"]["drafts_compared"] == 8



def test_the_planted_defect_run_is_reported(tmp_path, monkeypatch):
    import json as _json
    from ia_next import config
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    assert verify.planted_defects() is None
    (tmp_path / "judge_faults.json").write_text(_json.dumps({"summary": {"support_defect_caught": {"caught": 3, "of": 4}}}))
    assert verify.judge_calibration()["planted_defects"]["support_defect_caught"] == {"caught": 3, "of": 4}



def test_code_checkable_criteria_take_the_codes_verdict():
    """27 Nov, planted defects: the judge passed an invented quote 3 of 3 times; the code caught it every time."""
    sources = [{"id": "S1", "title": "Survey", "text": "Most shoppers compare prices before they buy."}]
    items = [{"criterion": "Every factual claim is supported by a cited source passage", "pass": True},
             {"criterion": "Plain, literal business language with no metaphors or slogans", "pass": True},
             {"criterion": "Answers the stated goal directly in the opening paragraph", "pass": False}]
    bad = 'In today\'s rapidly evolving landscape, this is a game-changer. "Every shopper distrusts assistants" [S1].'
    out = verify.anchor_to_code(items, bad, sources)
    sup, lang, goal = out
    assert sup["pass"] is False and sup["judge_said"] is True and sup["anchored"] == "code"
    assert lang["pass"] is False and lang["judge_said"] is True
    assert goal["pass"] is False and "judge_said" not in goal          # the judge still decides what code cannot
    good = '"Most shoppers compare prices before they buy" [S1].'
    assert all(i["pass"] for i in verify.anchor_to_code(items[:2], good, sources))


def test_a_recheck_never_compares_scores_made_two_ways():
    from ia_next import skills
    assert skills.SCORER_VERSION >= 2
