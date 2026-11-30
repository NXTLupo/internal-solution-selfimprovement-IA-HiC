"""Figures stated in the writer's own words are moved into the source's own words by code, on its own, and the writer
learns from each repair while the measured flags keep falling (owner, 29 Nov: "the idea is that the system gets
smarter over time, not so that YOU re-run and repair the report")."""
import json
import os
import time

from ia_next import figurefix, lessons, store, studiokit, verify

SOURCES = [
    {"id": "S1", "title": "Pelage starts AWAKEN trial", "url": "https://example.com/a", "date": "2026-11-20",
     "publisher": "Example News",
     "text": ("Pelage Pharmaceuticals began the AWAKEN study this month. The planned enrollment is approximately 600 men "
              "aged 18 to 55 with Norwood IV-V hair loss across sites in the United States and Canada. Results are "
              "expected at the end of 2027.")},
    {"id": "S2", "title": "Phase 2a results for PP405", "url": "https://example.com/b", "date": "2026-11-10",
     "publisher": "Derm Weekly",
     "text": ("In the Phase 2a study of 78 adults, 31% of treated men with advanced loss saw a greater than 20% increase in "
              "hair density by week eight, compared with 0% on placebo. The gel was applied once daily.")},
]

REPORT = """# PP405 trials

## Pelage is testing PP405 in a large trial of men

The AWAKEN trial is recruiting men with advanced hair loss, with a target of approximately six hundred men. Pelage runs it across the United States and Canada. [S1]

In a Phase 2a trial involving 78 adults, 31% of treated men achieved a greater than 20% increase in hair density. The early signal came from a subgroup. [S2]

The registry posted the results on 22 September 2026, and both trials measure hair count at week 24. [S1]

A rival claimed that 45% of users stopped early. The claim came from a forum. [S1]

## Sources

- [S1] Pelage starts AWAKEN trial (20 Nov 2026) https://example.com/a
- [S2] Phase 2a results for PP405 (10 Nov 2026) https://example.com/b
"""


def test_labels_dates_and_timepoints_are_not_figures_and_spelled_hundreds_read_right():
    assert not studiokit.has_figure("The registry posted results on 22 September 2026 for the Phase 2a study.")
    assert not studiokit.has_figure("Both trials measure hair count at week 24 in men with Norwood IV-V loss.")
    assert not studiokit.has_figure("PP405 was presented in Q3 and on 2026-09-22.")
    assert studiokit.has_figure("The treatment lasts 24 weeks.")
    assert studiokit.spelled_figures("approximately six hundred men")[0][1] == "600"
    assert studiokit.spelled_figures("one hundred million dollars")[0][1] == "100000000"
    det = verify.deterministic(REPORT, SOURCES)
    naked = [f for f in det if f["rule"] == "naked-number"]
    # the date and week 24 line is no longer flagged; each flag names the sentence that holds its figure
    assert not any("22 September" in f["detail"] for f in naked)
    assert any(f["detail"].startswith("The AWAKEN trial is recruiting") and "six hundred" in f["detail"] for f in naked)
    assert all(f.get("figure") for f in naked)


def test_code_moves_each_figure_into_its_sources_own_words_and_nothing_else():
    new, rep = figurefix.repair_markdown(REPORT, SOURCES)
    assert new != REPORT
    before = [f for f in verify.deterministic(REPORT, SOURCES) if f["rule"] == "naked-number"]
    after = verify.deterministic(new, SOURCES)
    assert len([f for f in after if f["rule"] == "naked-number"]) < len(before)
    assert not [f for f in after if f["rule"] == "quote-not-in-source"]          # every inserted quote is verbatim
    # the spelled-out figure is carried by the source sentence that holds 600, attributed and cited
    assert '"The planned enrollment is approximately 600 men aged 18 to 55' in new and "Example News" in new
    assert "six hundred" not in new
    assert "Pelage runs it across the United States and Canada. [S1]" in new                # the rest of the paragraph stays
    assert '"In the Phase 2a study of 78 adults, 31% of treated men' in new and "[S2]" in new
    # a figure no source holds goes when its paragraph keeps another sentence
    assert "45%" not in new and "The claim came from a forum. [S1]" in new
    assert [x["before"] for x in rep["fixed"]] and rep["removed"]
    assert "## Sources" in new and new.count("- [S1]") == 1


def test_a_lone_unsupported_figure_stays_open_and_a_worse_result_is_never_kept():
    md = "# R\n\nSomething grew 45% in a year. [S1]\n\n## Sources\n\n- [S1] x https://example.com/a\n"
    new, rep = figurefix.repair_markdown(md, SOURCES)
    assert new == md and rep["open"]
    assert not figurefix._better([{"rule": "naked-number"}, {"rule": "quote-not-in-source"}], [{"rule": "naked-number"}] * 3)
    assert figurefix._better([{"rule": "naked-number"}], [{"rule": "naked-number"}] * 3)


def _task(eid, report, findings, first=None, created=None):
    tid, _ = store.create_task(eid, "research_report", {"goal": "PP405"}, 0.1, f"fx-{time.time_ns()}")
    folder = store.safe_path(eid, f"results/tasks/{tid}")
    os.makedirs(folder, exist_ok=True)
    for name, data in (("report.md", report), ("sources.json", {"sources": SOURCES}),
                       ("verification.json", {"score": 0.7, "deterministic_findings": findings, "judge": {"items": [], "score": 1.0},
                                              "first_draft": {"deterministic_findings": first if first is not None else findings}})):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
            fh.write(data if isinstance(data, str) else json.dumps(data))
    store.update_task(tid, status="done", result_path=os.path.join(folder, "report.md"),
                      summary="Report ready: 2 findings from 2 sources; 4 open verification findings.")
    if created:
        store.conn().execute("UPDATE tasks SET created = ? WHERE id = ?", (created, tid))
    return tid, folder


def test_the_idle_pass_repairs_finished_reports_on_its_own_keeps_the_version_before_and_undo_puts_it_back():
    eid = store.create_engagement(f"Figure repair {time.time_ns()}", "o")
    tid, folder = _task(eid, REPORT, verify.deterministic(REPORT, SOURCES))
    got = figurefix.idle_repair(limit=50)
    assert got["looked"] >= 1 and got["fixed"] >= 3
    v = json.load(open(os.path.join(folder, "verification.json"), encoding="utf-8"))
    assert v["figure_fix_version"] == figurefix.FIX_VERSION and v["repairs"][-1]["by"] == "idle"
    assert os.path.isfile(os.path.join(folder, "report.before-repair.md"))
    assert "six hundred" not in open(os.path.join(folder, "report.md"), encoding="utf-8").read()
    assert f"{len(v['deterministic_findings'])} open verification findings" in store.get_task(tid)["summary"]
    from ia_next import schedule
    assert any(n.get("task_id") == tid and n["title"].startswith("Fixed ") for n in schedule.notices())
    assert figurefix.idle_repair(limit=50)["looked"] == 0 or tid not in str(figurefix.idle_repair(limit=50))  # not again
    # the repair is a worked example the writer is shown next time
    assert any(e["task_id"] == tid for e in lessons.examples("naked-number", "research_report", 60))
    text, used = lessons.writer_lines("research_report")
    assert "naked-number" in used and "Written before:" in text
    # Undo puts the writer's version back, and the idle pass leaves it alone afterwards
    assert figurefix.undo(tid)["undone"]
    assert "six hundred" in open(os.path.join(folder, "report.md"), encoding="utf-8").read()
    assert not os.path.isfile(os.path.join(folder, "report.before-repair.md"))
    assert figurefix.repair_task(tid, by="idle") and json.load(open(os.path.join(folder, "verification.json")))["undone"]


def test_a_lesson_is_kept_only_when_the_writers_own_drafts_get_better():
    rule, kind = "naked-number", "research_report"
    eid = store.create_engagement(f"Lesson judge {time.time_ns()}", "o")
    store.conn().execute("DELETE FROM prefs WHERE k = ?", (f"lesson:{rule}:{kind}",))
    t0 = time.time() - 10_000
    flag = {"rule": rule, "detail": "x"}
    for i in range(3):                                  # before the lesson: four figures per first draft
        _task(eid, REPORT, [flag] * 4, [flag] * 4, created=t0 + i)
    lessons.record(rule, kind, "A trial enrolled 600 men.", "", "> x", "fx-seed", now=t0 + 100)
    st = lessons.state(rule, kind)
    assert st["status"] == "trying" and st["baseline"] and st["baseline"] >= 3.0
    for i in range(3):                                  # written with the lesson: one figure per first draft
        tid, folder = _task(eid, REPORT, [flag], [flag], created=t0 + 200 + i)
        p = os.path.join(folder, "verification.json")
        v = json.load(open(p))
        v["lessons"] = [rule]
        json.dump(v, open(p, "w"))
    lessons.evaluate()
    assert lessons.state(rule, kind)["status"] == "kept"
    assert "with it" in lessons.state(rule, kind)["why"]
    # switched off by the person: the writer is not shown it
    lessons.set_on(rule, kind, False)
    assert rule not in lessons.writer_lines(kind)[1]
    lessons.set_on(rule, kind, True)
    store.conn().execute("DELETE FROM prefs WHERE k = ?", (f"lesson:{rule}:{kind}",))


def test_the_run_repairs_in_code_before_any_model_rewrite_and_records_what_the_writer_produced():
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "studio.py"), encoding="utf-8").read()
    assert "f0 = verify.deterministic(draft, sources)" in src and "draft, fx = fix_figures(draft)" in src
    assert '"first_draft": {"deterministic_findings": f0}' in src and "figurefix._better(f2, f1)" in src
    sched = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "schedule.py"), encoding="utf-8").read()
    assert '("report repairs", lazy("figurefix", "idle_repair"))' in sched and '("lessons", lazy("lessons", "evaluate"))' in sched
    lw = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "localwriter.py"), encoding="utf-8").read()
    assert "learned = _lessons()" in lw


def test_the_card_names_who_flagged_and_offers_the_repair():
    web = os.path.join(os.path.dirname(__file__), "..", "web")
    plain = open(os.path.join(web, "plain.js"), encoding="utf-8").read()
    assert "The reviewing model flagged" not in plain and "The checks in code" in plain
    app = open(os.path.join(web, "app.js"), encoding="utf-8").read()
    for s in ("function repairEl(", "Fix these points", "/repair/undo", "function learningEl(", "Learning on its own"):
        assert s in app, s


def test_the_routes_exist():
    from fastapi.testclient import TestClient
    from ia_next.app import app
    c = TestClient(app)
    r = c.get("/api/lessons")
    assert r.status_code == 200 and "lessons" in r.json()
    assert c.post("/api/tasks/no-such-task/repair").status_code == 400


def test_quotes_are_clean_stay_with_their_study_and_a_group_count_keeps_its_sentence():
    src = [dict(SOURCES[1], text=SOURCES[1]["text"] + " - Only adults aged 18 to 65 with visible thinning took part in the study."
                + " The whole trial used a 0.05% gel for four weeks of once-daily use before measuring.")]
    md = ("# R\n\nIn a Phase 2a trial involving 78 adults, 31% of treated men saw a greater than 20% increase. The data does "
          "not report outcomes for women or for the entire cohort of 78 participants, which limits it. Only adults aged "
          "18 to 65 took part. [S2]\n\n## Sources\n\n- [S2] x https://example.com/b\n")
    new, rep = figurefix.repair_markdown(md, src)
    assert "or for the entire cohort of participants, which limits it." in new          # the qualifier stays, count-free
    assert '"Only adults aged 18 to 65' in new and '"- Only' not in new                  # no list marker in a quote
    assert new.count('"In the Phase 2a study of 78 adults') == 1                        # the study's own quote, once
    assert not [f for f in verify.deterministic(new, src) if f["rule"] in ("naked-number", "quote-not-in-source")]


def test_a_quote_that_shares_only_the_number_never_carries_the_claim():
    """29 Nov, live: a sentence about Visa testing shopping assistants "below ninety percent" got a quote about traffic
    "converting 90% better" from another source. The carrier must be about the same thing."""
    src = [{"id": "S1", "title": "Holiday ecommerce outlook", "url": "https://example.com/c", "publisher": "Common Thread Collective",
            "text": ("For ecommerce brands, this means AI-referred traffic is already converting 90% better than other channels, "
                     "and the brands that optimize for machine discoverability now will compound that advantage.")},
           {"id": "S2", "title": "Visa agent tests", "url": "https://example.com/v", "publisher": "Payments Dive",
            "text": "Visa tested twenty two assistants on shopping tasks across many retailers and products last month."}]
    md = ("# R\n\nVisa testing of twenty-two AI shopping assistants found many failed, with the best still below ninety percent "
          "success. More than half of the failed runs bought the wrong product. [S2]\n\n## Sources\n\n- [S2] x https://example.com/v\n")
    new, rep = figurefix.repair_markdown(md, src)
    assert "converting 90% better" not in new
    assert figurefix._same_subject("The AWAKENING trial plans to recruit approximately 200 adult female participants.",
                                   "They plan to recruit 200 adult female participants with androgenetic alopecia.",
                                   {"title": "Reddit r/tressless: AWAKENING posted"}, True)


def test_a_quote_drops_page_furniture_and_stray_marks():
    assert figurefix._clean_quote("By Colleen Flaherty 12 min read Nearly seven in 10 administrators see potential") == \
        "Nearly seven in 10 administrators see potential"
    assert figurefix._clean_quote("'We know that there are close to 3,000 vacant nursing and midwifery posts.") == \
        "We know that there are close to 3,000 vacant nursing and midwifery posts."
    assert figurefix._clean_quote("He said 'yes' to 3,000 posts.") == "He said 'yes' to 3,000 posts."
