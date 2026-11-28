"""A resume's advice, proposed changes the person approves one by one, and the form editor (owner, 28 Nov 2026: "upload a
resume, get advice on its writing and layout, have the system make recommended changes for me, have me able to approve
them, and then output a word doc and pdf version of the approved resume, in addition to the form editor options").
No model is called: a finished run's career.json is written as the pipeline writes it."""
import json
import os

from fastapi.testclient import TestClient

from ia_next import app as app_module
from ia_next import career, store

REC = {"basics": {"name": "Dana Reyes", "label": "Data Analyst", "email": "dana@example.com", "phone": "555-0100", "location": "Boston, MA",
                  "url": "", "summary": "Analyst who builds reports for the sales team.", "profiles": []},
       "work": [{"ref": "W1", "company": "Acme Corp", "position": "Data Analyst", "location": "Boston", "start": "2022", "end": "",
                 "highlights": ["Built weekly sales reports in Excel", "Cleaned customer data"]},
                {"ref": "W2", "company": "Beta LLC", "position": "Intern", "location": "", "start": "2021", "end": "2022",
                 "highlights": ["Helped with dashboards"]}],
       "volunteer": [], "education": [{"institution": "Northeastern University", "area": "Statistics", "studyType": "BS", "start": "2018",
                                        "end": "2022", "score": ""}],
       "projects": [], "skills": [{"name": "Tools", "keywords": ["Excel", "SQL"]}], "certificates": [], "awards": [], "languages": [], "voice": []}
PROPOSED = {"summary": "Data analyst who builds the weekly sales reports the Acme sales team plans from.",
            "competencies": ["Reporting", "Data cleaning"],
            "roles": [{"ref": "W1", "highlights": ["Built the weekly Excel sales reports the sales team plans from", "Cleaned customer records"]},
                      {"ref": "W2", "highlights": ["Helped with dashboards"]}],
            "projects": [], "skills": [{"name": "Tools", "keywords": ["Excel", "SQL"]}]}


def _done_resume(mode="improve"):
    eid = store.create_engagement("Career test", "resume")
    tid, _ = store.create_task(eid, "career_doc", {"kind": "resume", "mode": mode}, 0.5, f"career-approval-{os.urandom(4).hex()}")
    sub = f"results/tasks/{tid}/"
    os.makedirs(store.safe_path(eid, sub), exist_ok=True)
    review = {"verdict": "revise", "strengths": ["Clear dates"], "edits": [{"where": "Summary", "problem": "Generic", "fix": "Name the team"}]}
    with open(store.safe_path(eid, sub + "career.json"), "w", encoding="utf-8") as fh:
        json.dump({"kind": "resume", "mode": mode, "record": REC, "job": None, "draft": PROPOSED, "audit": {}, "review": review,
                   "files": {}}, fh)
    store.update_task(tid, status="done", result_path=store.safe_path(eid, sub + "career.html"))
    return eid, tid


def test_the_advice_and_each_proposed_change_are_shown_against_the_persons_own_words():
    eid, tid = _done_resume()
    got = career.changes(eid, tid)
    adv = got["advice"]                                                    # about the person's own resume, not the draft
    assert any("four sections" in s for s in adv["strengths"])
    assert any("weak verb" in w for w in adv["writing"]) and any("no scale or result" in w for w in adv["writing"])
    assert any("LinkedIn or portfolio link" in x for x in adv["layout"]) and any("under a page" in x for x in adv["layout"])
    ids = [c["id"] for c in got["changes"]]
    assert ids == ["summary", "competencies", "role:W1"]                  # W2 and the skills did not change
    w1 = got["changes"][2]
    assert w1["before"] == ["Built weekly sales reports in Excel", "Cleaned customer data"] and w1["where"] == "Data Analyst at Acme Corp"


def test_only_approved_changes_reach_the_word_and_pdf_files():
    eid, tid = _done_resume()
    out = career.apply_changes(eid, tid, ["role:W1"])
    assert out["approved"] == ["role:W1"] and out["kept"] == ["competencies", "summary"]
    assert "docx" in out["files"]                                          # Word made again (the PDF needs the render service)
    text = open(store.safe_path(eid, f"results/tasks/{tid}/document.txt"), encoding="utf-8").read()
    assert "Built the weekly Excel sales reports the sales team plans from" in text           # accepted
    assert "Analyst who builds reports for the sales team." in text and "Core competencies" not in text   # kept as written
    again = career.changes(eid, tid)
    assert [c["id"] for c in again["changes"]] == ["summary", "competencies", "role:W1"] and again["approved"] == ["role:W1"]
    career.apply_changes(eid, tid, ["summary", "competencies", "role:W1"])                    # changing one's mind works
    assert "plans from." in open(store.safe_path(eid, f"results/tasks/{tid}/document.txt"), encoding="utf-8").read()


def test_the_form_editor_edits_fields_and_remakes_the_files():
    eid, tid = _done_resume()
    f = career.fields(eid, tid)
    assert f["basics"]["name"] == "Dana Reyes" and f["work"][0]["highlights"][0].startswith("Built the weekly")
    f["basics"]["phone"] = "555-0199"
    f["work"][1]["highlights"] = ["Built two Tableau dashboards for the finance team"]       # the person's own new words
    f["skills"][0]["keywords"] = ["Excel", "SQL", "Tableau"]
    out = career.save_fields(eid, tid, f)
    text = open(store.safe_path(eid, f"results/tasks/{tid}/document.txt"), encoding="utf-8").read()
    assert "555-0199" in text and "Built two Tableau dashboards for the finance team" in text and "Tableau" in text
    assert "docx" in out["files"] and os.path.isfile(store.safe_path(eid, f"results/tasks/{tid}/career.before-edit.json"))
    assert career.fields(eid, tid)["work"][1]["highlights"] == ["Built two Tableau dashboards for the finance team"]


def test_the_page_routes():
    eid, tid = _done_resume()
    c = TestClient(app_module.app)
    assert c.get(f"/api/tasks/{tid}/career-changes").json()["changes"]
    assert c.post(f"/api/tasks/{tid}/career-changes", json={"accepted": ["summary"]}).json()["approved"] == ["summary"]
    f = c.get(f"/api/tasks/{tid}/career-fields").json()
    f["basics"]["label"] = "Senior Data Analyst"
    assert c.put(f"/api/tasks/{tid}/career-fields", json={"form": f}).status_code == 200
    assert c.get("/api/tasks/task_nope/career-fields").status_code == 404
    review_eid, review_tid = _done_resume(mode="review")
    assert c.get(f"/api/tasks/{review_tid}/career-changes").json()["changes"] == []          # a review proposes nothing
