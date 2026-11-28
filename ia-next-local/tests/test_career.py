"""Career documents and copy editing (owner, 28 Nov 2026, goal part 1). Every model call is replaced by canned JSON:
the checks under test are the code's (parse check, truthfulness, keyword coverage, voice, format, files), never the
model's own claims. Nothing reaches a model server or the render service."""
import io
import json
import os
import zipfile

import pytest

from ia_next import career, plan, router, store, transcripts

RESUME = """Jordan Rivera
jordan.rivera@example.com | (555) 010-2233 | Boston, MA

SUMMARY
Data analyst who turns messy operational data into dashboards that managers use every week.

EXPERIENCE
Senior Data Analyst, Northwind Logistics, Boston, MA    Mar 2021 - Present
- Built Tableau dashboards for 14 regional warehouses, used in the weekly operations review
- Cut monthly reporting time from 5 days to 2 days by automating SQL extracts
- Trained 6 analysts on Python and pandas

Data Analyst, Contoso Retail, Providence, RI    Jun 2018 - Feb 2021
- Wrote SQL queries for merchandising reports
- Helped with the move from Excel reports to Power BI

EDUCATION
B.S. Statistics, University of Rhode Island, 2018

SKILLS
SQL, Python, pandas, Tableau, Power BI, Excel
"""

JOB = """Senior Analytics Engineer at Fabrikam Health
About the role: we are looking for an analyst who can own our reporting layer.
Responsibilities: build dbt models, maintain Tableau dashboards, write SQL, partner with finance.
Requirements: SQL, Python, Tableau, dbt, Snowflake, stakeholder management.
Nice to have: Airflow. Benefits: remote friendly. Equal opportunity employer. Apply now.
"""

PARSED = {
    "basics": {"name": "Jordan Rivera", "label": "", "email": "jordan.rivera@example.com", "phone": "(555) 010-2233",
               "location": "Boston, MA", "url": "", "profiles": [],
               "summary": "Data analyst who turns messy operational data into dashboards that managers use every week."},
    "work": [
        {"company": "Northwind Logistics", "position": "Senior Data Analyst", "location": "Boston, MA", "start": "Mar 2021",
         "end": "Present", "highlights": [
             "Built Tableau dashboards for 14 regional warehouses, used in the weekly operations review",
             "Cut monthly reporting time from 5 days to 2 days by automating SQL extracts",
             "Trained 6 analysts on Python and pandas"]},
        {"company": "Contoso Retail", "position": "Data Analyst", "location": "Providence, RI", "start": "Jun 2018",
         "end": "Feb 2021", "highlights": ["Wrote SQL queries for merchandising reports",
                                           "Helped with the move from Excel reports to Power BI"]},
        {"company": "Initech Global", "position": "VP of Data", "location": "", "start": "2016", "end": "2018",
         "highlights": ["Ran a 40 person data team"]}],              # invented: not in the material
    "education": [{"institution": "University of Rhode Island", "area": "Statistics", "studyType": "B.S.", "start": "",
                   "end": "2018", "score": ""}],
    "skills": [{"name": "Tools", "keywords": ["SQL", "Python", "pandas", "Tableau", "Power BI", "Excel", "Kubernetes"]}],
    "projects": [], "certificates": [], "awards": [], "volunteer": [], "languages": [],
    "voice": ["Data analyst who turns messy operational data into dashboards that managers use every week."],
    "job_start": "", "job_end": ""}

JOB_RAW = {"title": "Senior Analytics Engineer", "company": "Fabrikam Health", "seniority": "senior",
           "must_have": ["SQL", "Python", "Tableau", "dbt"], "nice_to_have": ["Airflow"],
           "keywords": ["SQL", "Python", "Tableau", "dbt", "Snowflake", "stakeholder management", "machine learning"],
           "responsibilities": ["build dbt models", "maintain Tableau dashboards"]}

DRAFT = {"summary": "Data analyst who builds Tableau dashboards and SQL pipelines that operations managers use weekly. "
                    "Grew revenue by 40% at Northwind Logistics.",
         "competencies": ["SQL", "Python", "Tableau", "dbt", "Power BI"],
         "roles": [{"ref": "W1", "highlights": [
             "Built Tableau dashboards for 14 regional warehouses, used in the weekly operations review",
             "Spearheaded the automation of SQL extracts, cutting monthly reporting from 5 days to 2",
             "Trained 6 analysts on Python and pandas",
             "Built dbt models in Snowflake for 30 finance reports"]},
             {"ref": "W2", "highlights": ["Wrote SQL queries for merchandising reports",
                                          "Moved merchandising reporting from Excel to Power BI"]}],
         "projects": [], "skills": [{"name": "Tools", "keywords": ["SQL", "Python", "Tableau", "Snowflake"]}]}

REVIEW = {"verdict": "revise", "strengths": ["Concrete scope in the dashboard bullet"],
          "edits": [{"where": "W1.2", "problem": "Stock verb", "fix": "Open with the result."}]}


@pytest.fixture
def fake_models(monkeypatch):
    calls = []

    def ask(system, msg, schema, ledger, max_tokens=6000, role="career"):
        calls.append(system.split(".")[0])
        if system.startswith("You are the Career Parser"):
            return json.loads(json.dumps(PARSED))
        if system.startswith("You are the Job Analyst"):
            return dict(JOB_RAW)
        if system.startswith("You are the Recruiter Reviewer"):
            return dict(REVIEW)
        if system.startswith("You are the Copy Editor"):
            return {"edited": "We cut reporting time in half. Our team of 12 now ships every Friday.",
                    "changes": ["Shorter sentences"]}
        return json.loads(json.dumps(DRAFT))
    monkeypatch.setattr(career, "_ask", ask)
    monkeypatch.setattr(career, "pdf_bytes", lambda html: b"%PDF-1.4 fake")
    return calls


def test_a_posting_and_a_resume_are_told_apart():
    assert career.looks_like_job(JOB) and not career.looks_like_resume(JOB)
    assert career.looks_like_resume(RESUME) and not career.looks_like_job(RESUME)


def test_the_parse_check_keeps_only_what_the_material_holds():
    rec, dropped = career.check_record(PARSED, RESUME)
    assert [r["company"] for r in rec["work"]] == ["Northwind Logistics", "Contoso Retail"]     # Initech is invented
    assert [r["ref"] for r in rec["work"]] == ["W1", "W2"]
    assert "Kubernetes" not in rec["skills"][0]["keywords"]
    assert dropped >= 1 and rec["basics"]["email"] == "jordan.rivera@example.com"


def test_a_claim_beyond_the_material_is_found():
    t = career.Truth(RESUME, JOB, ["dbt", "Snowflake", "SQL"])
    assert any(k == "figure" and "40" in v for k, v in t.problems("Grew revenue by 40% at Northwind Logistics."))
    assert any(k == "skill" for k, _ in t.problems("Built dbt models in Snowflake"))
    assert any(k == "name" for k, _ in t.problems("Led the Kubernetes migration"))
    assert t.problems("Built Tableau dashboards for 14 regional warehouses") == []
    assert t.problems("Trained six analysts on Python") == []       # "six" is 6, which the material states


def test_a_skill_at_the_end_of_a_sentence_is_still_caught():
    # 28 Nov, live letter: "...my experience with SQL, Python, and Snowflake." passed as "nothing added"
    t = career.Truth(RESUME, JOB, ["Snowflake", "dbt models", "SQL"], letter=True)
    assert ("skill", "Snowflake") in t.problems("I bring experience with SQL, Python, and Snowflake.")
    assert ("skill", "dbt models") in t.problems("I can build dbt models for your team.")     # a claim, even about the team
    assert t.problems("Your team is moving its reporting to dbt models.") == []             # about the employer
    a = career.audit("cover_letter", {"paragraphs": ["I write SQL."], "greeting": "", "closing": ""},
                     career.check_record(PARSED, RESUME)[0], {"keywords": ["SQL"], "company": ""}, t)
    assert a["ats"]["covered"] == ["SQL"]                                                    # sentence-final keyword counts


def test_a_letter_whose_close_was_a_claim_still_asks_for_the_talk():
    rec, _ = career.check_record(PARSED, RESUME)
    t = career.Truth(RESUME, JOB, ["Snowflake"], letter=True)
    draft, rep = career._repair("cover_letter", {"greeting": "Dear Hiring Manager,", "closing": "Sincerely,", "paragraphs": [
        "I built Tableau dashboards for 14 regional warehouses at Northwind Logistics.",
        "I am ready to talk about my Snowflake work."]}, rec, t)
    assert draft["paragraphs"][-1] == "I would welcome the chance to talk about the role." and rep


def test_a_possessive_is_the_name_it_belongs_to():
    t = career.Truth(RESUME, JOB, [], letter=True)
    assert t.problems("I would like to talk about Fabrikam Health's reporting layer.") == []


def test_a_fact_said_twice_is_flagged():
    rec, _ = career.check_record(PARSED, RESUME)
    t = career.Truth(RESUME, JOB, [], letter=True)
    letter = {"greeting": "Dear Hiring Manager,", "closing": "Sincerely,", "paragraphs": [
        "At Northwind Logistics I built Tableau dashboards for 14 regional warehouses.",
        "I built Tableau dashboards for 14 regional warehouses at Northwind Logistics, and trained analysts."]}
    a = career.audit("cover_letter", letter, rec, None, t)
    assert a["voice"]["repeats"] and any("repeats a fact" in n for n in career.audit_notes(a))


def test_the_target_role_may_be_named_in_a_resume():
    t = career.Truth(RESUME, JOB, [], job_title="Senior Analytics Engineer")
    assert t.problems("Data analyst going for Analytics Engineer roles.") == []


def test_repair_puts_back_the_persons_own_bullet_and_drops_invented_ones():
    rec, _ = career.check_record(PARSED, RESUME)
    job = career.check_job(JOB_RAW, JOB)
    t = career.Truth(RESUME, JOB, job["keywords"])
    draft, report = career.repair_resume(json.loads(json.dumps(DRAFT)), rec, t)
    w1 = draft["roles"][0]["highlights"]
    assert not any("dbt" in b for b in w1)                         # dbt and Snowflake are not the person's
    assert "40%" not in draft["summary"] and draft["summary"].startswith("Data analyst")
    assert any("Spearheaded" in b for b in DRAFT["roles"][0]["highlights"]) and not any("pearhead" in b for b in w1)
    assert "dbt" not in draft["competencies"] and "Snowflake" not in draft["skills"][0]["keywords"]
    assert any(r["action"] in ("left out", "restored your wording") for r in report)


def test_skills_and_bullets_the_rewrite_dropped_come_back():
    # 28 Nov, live runs: a tailored resume lost the Power BI bullet, and Power BI and Excel vanished from the page
    rec, _ = career.check_record(PARSED, RESUME)
    t = career.Truth(RESUME, JOB, [])
    draft = {"summary": "Data analyst.", "competencies": ["Tableau", "SQL", "Python"], "projects": [], "skills": [],
             "roles": [{"ref": "W1", "highlights": rec["work"][0]["highlights"]},
                       {"ref": "W2", "highlights": ["Wrote SQL queries for merchandising reports"]}]}
    fixed, report = career.repair_resume(draft, rec, t)
    w2 = fixed["roles"][1]["highlights"]
    assert any("Power BI" in b for b in w2)                          # the dropped bullet, in the person's words
    shown = career.doc_text("resume", fixed)
    assert "Excel" in shown and "pandas" in shown
    assert {r.get("kind") for r in report} == {"restored"}


def test_the_audit_counts_coverage_gaps_voice_and_format():
    rec, _ = career.check_record(PARSED, RESUME)
    job = career.check_job(JOB_RAW, JOB)
    assert "machine learning" not in job["keywords"]                # not words the posting uses
    t = career.Truth(RESUME, JOB, job["keywords"])
    draft = {"summary": "Analyst.", "competencies": [], "projects": [], "skills": [],
             "roles": [{"ref": "W1", "highlights": ["Built dashboards", "Built extracts", "Built a model", "I trained analysts"]}]}
    a = career.audit("resume", draft, rec, job, t)
    assert "Python" in a["ats"]["missing_supported"]                # the material shows it, the draft does not
    assert "dbt" in a["ats"]["gaps"] and "Snowflake" in a["ats"]["gaps"]
    assert "built" in a["voice"]["repeated_openers"] and a["voice"]["first_person"] == 1
    rec["basics"]["email"] = rec["basics"]["phone"] = ""
    assert "no email address or phone number" in career.audit("resume", draft, rec, job, t)["format"]["problems"]


def test_a_reviewer_claim_that_the_material_disproves_is_set_aside():
    rec, _ = career.check_record(PARSED, RESUME)
    edits = [{"where": "W1.2", "problem": "Unsubstantiated 'automating'", "fix": "Change 'automating SQL extracts' to 'streamlining SQL extracts'."},
             {"where": "summary", "problem": "Unsubstantiated 'Senior' title", "fix": "Change 'Senior Data Analyst' to 'Data Analyst'."},
             {"where": "competencies", "problem": "Unsubstantiated 'Data automation'", "fix": "Remove 'Data automation'."},
             {"where": "W2.2", "problem": "Banned wording 'helped with'", "fix": "Open with the action."}]
    kept, wrong = career.checked_edits(edits, career.record_text(rec))
    assert [e["where"] for e in wrong] == ["W1.2", "summary"]       # the resume says both
    assert [e["where"] for e in kept] == ["competencies", "W2.2"]


def test_skills_without_keywords_become_one_list_and_are_not_repeated():
    groups = [{"name": "SQL", "keywords": []}, {"name": "Python", "keywords": []}, {"name": "Cloud", "keywords": ["AWS"]}]
    assert career.flat_skills(groups) == [{"name": "", "keywords": ["SQL", "Python"]}, {"name": "Cloud", "keywords": ["AWS"]}]
    rec, _ = career.check_record(PARSED, RESUME)
    m = career.merged("resume", {"summary": "s", "competencies": ["SQL", "Python", "pandas", "Tableau", "Power BI", "Excel"],
                                 "skills": rec["skills"], "roles": [], "projects": []}, rec)
    assert m["skills"] == []                                         # every skill is already a competency
    assert "SKILLS" not in career.render_text("resume", {"summary": "s", "competencies": ["SQL", "Python", "pandas", "Tableau",
                                                                                          "Power BI", "Excel"], "skills": rec["skills"]}, rec)


def test_printed_pages_keep_their_margins():
    # 28 Nov, live run: the PDF's text ran to the paper's edge, because the render service's print mode sets
    # @page margin 0 after the document's own rule; an important page margin wins (measured: 40 pt left, 35 pt top)
    for css in (career.DOC_CSS, career.PORTFOLIO_CSS):
        assert "@page{size:816px 1056px;margin:" in css and "!important}" in css.split("@page", 1)[1].split("\n", 1)[0]


def test_the_word_after_an_abbreviation_keeps_its_case():
    from ia_next import prose
    assert prose.scrub("I hold a B.S. in Statistics. it works, e.g. the dashboards.") == \
        "I hold a B.S. in Statistics. It works, e.g. the dashboards."


def test_the_match_with_the_posting_is_a_cosine_out_of_100():
    # the instructions file, step 3: Resume-Matcher's "JD to resume similarity score", here on the local embedder
    vecs = {"resume": [1.0, 0.0], "posting": [0.6, 0.8]}
    embed = lambda xs: [vecs["resume" if "SQL" in xs[0] else "posting"], vecs["posting"]]
    assert career.match_score("I write SQL.", "We need dbt.", embed) == 60
    assert career.match_score("", "posting", embed) is None and career.match_score("x", "", embed) is None
    assert career.match_score("x", "y", lambda xs: (_ for _ in ()).throw(OSError("down"))) is None


def test_a_github_profile_becomes_portfolio_material():
    # the instructions file, step 7: devb.io's portfolio from GitHub activity
    assert career.github_user("Make a portfolio from https://github.com/octocat please") == "octocat"
    assert career.github_user("see github.com/orgs/acme") == ""
    pages = {"https://api.github.com/users/octocat": {"login": "octocat", "name": "The Octocat", "bio": "Builds demos",
                                                      "location": "San Francisco"},
             "https://api.github.com/users/octocat/repos?sort=pushed&per_page=30": [
                 {"name": "hello-world", "description": "My first repository", "language": "Python", "stargazers_count": 12,
                  "pushed_at": "2026-11-01T00:00:00Z", "html_url": "https://github.com/octocat/hello-world", "fork": False},
                 {"name": "forked-thing", "fork": True}]}
    text = career.github_material("octocat", get=pages.get)
    assert "The Octocat" in text and "hello-world; My first repository; written in Python" in text and "forked-thing" not in text
    assert career.github_material("nobody", get=lambda url: {"message": "Not Found"}) == ""


def test_a_portfolio_keeps_repository_names_and_shows_no_empty_sections():
    # 28 Nov, live GitHub portfolio: "git-consortium" came out "Git-consortium"; About and Skills printed empty
    material = "PROJECTS (public GitHub repositories)\n- git-consortium; written in Python\n- Spoon-Knife; a demo"
    rec, _ = career.check_record({"basics": {}, "work": [], "education": [], "skills": [], "projects": [
        {"name": "git-consortium", "description": "", "highlights": [], "url": ""}], "certificates": [], "awards": [],
        "volunteer": [], "languages": [], "voice": [], "job_start": "", "job_end": ""}, material)
    t = career.Truth(material)
    draft, _ = career._repair("portfolio", {"headline": "Builds demos", "intro": "I build demos.", "about": "", "skills": [],
                                            "cases": [{"ref": "P1", "title": "git-consortium", "problem": "",
                                                       "approach": "Wrote the git-consortium code in Python.", "outcome": ""}]}, rec, t)
    assert draft["cases"][0]["title"] == "git-consortium"
    body, text = career.render_body("portfolio", draft, rec), career.render_text("portfolio", draft, rec)
    assert "About" not in body and "Skills" not in body and "About" not in text and "Skills:" not in text


def test_a_resume_also_comes_as_latex_and_as_rendercv_input():
    # the instructions file's secondary path: LaTeX (sb2nov / Awesome-CV style) and rendercv's YAML intermediate
    rec, _ = career.check_record(PARSED, RESUME)
    draft = career._from_record("resume", rec)
    draft["roles"][0]["highlights"].append("Saved 15% & cut costs_fast")
    tex = career.latex("resume", draft, rec)
    assert tex.startswith(r"\documentclass") and tex.rstrip().endswith(r"\end{document}")
    assert r"15\% \& cut costs\_fast" in tex and "Northwind Logistics" in tex
    assert tex.count(r"\begin{itemize}") == tex.count(r"\end{itemize}")
    y = career.rendercv_yaml("resume", draft, rec)
    assert y.startswith('cv:\n  name: "Jordan Rivera"') and "    experience:\n      - company: \"Northwind Logistics\"" in y
    assert 'end_date: "present"' in y and 'start_date: "2021-03"' in y and "design:\n  theme: classic" in y
    assert "phone:" not in y                                        # (555) 010-2233 is not the international form


def test_dates_become_json_resume_dates():
    assert career.iso_date("Mar 2021") == "2021-03"
    assert career.iso_date("03/2019") == "2019-03"
    assert career.iso_date("2018") == "2018"
    assert career.iso_date("Present") == ""


def test_a_whole_resume_is_built_checked_and_saved(fake_models):
    eid = store.create_engagement("Job search", "Get interviews")
    rid = transcripts.add_text_source(eid, "resume.pdf", RESUME, "document")
    jid = transcripts.add_text_source(eid, "posting.txt", JOB, "document")
    brief = {"kind": "resume", "mode": "improve", "source_ids": [rid, jid], "job_source_ids": [], "length": "one_page"}
    tid, _ = store.create_task(eid, "career_doc", brief, 0.5, "career-test-1")
    hp, summary = career.build(eid, tid, brief, None)
    assert "Career Parser" in fake_models[0] and any("Job Analyst" in c for c in fake_models)
    nodes = store.get_task(tid)["nodes"]          # every step hands over a file, so no step reads as failed
    assert [n["specialist"] for n in nodes][:2] == ["Career Parser", "Job Analyst"]
    assert all(n["state"] == "available" for n in nodes), [(n["specialist"], n["state"], n.get("error")) for n in nodes]
    folder = os.path.dirname(hp)
    for name in ("document.html", "document.pdf", "document.md", "document.txt", "resume.json", "career.json", "resume.tex",
                 "resume_cv.yaml"):
        assert os.path.isfile(os.path.join(folder, name)), name
    saved = json.load(open(os.path.join(folder, "career.json"), encoding="utf-8"))
    assert saved["mode"] == "tailor"                                 # a posting turns improve into tailor
    doc = open(os.path.join(folder, "document.html"), encoding="utf-8").read()
    assert "Jordan Rivera" in doc and "Initech" not in doc and "40%" not in doc and "—" not in doc
    assert "of 6 job keywords used" in summary and "dbt" in summary
    page = open(hp, encoding="utf-8").read()
    assert "<details" in page and "The job asks for these" in page
    jr = json.load(open(os.path.join(folder, "resume.json"), encoding="utf-8"))
    assert jr["work"][0]["name"] == "Northwind Logistics" and jr["work"][0]["startDate"] == "2021-03"
    assert "endDate" not in jr["work"][0]                            # Present: no end date


def test_the_word_file_is_a_real_docx(fake_models):
    pytest.importorskip("docx")
    rec, _ = career.check_record(PARSED, RESUME)
    data = career.docx_bytes("resume", career._from_record("resume", rec), rec)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        body = z.read("word/document.xml").decode("utf-8")
    assert "Northwind Logistics" in body and "University of Rhode Island" in body


def test_a_review_writes_no_document(fake_models):
    eid = store.create_engagement("Review", "o")
    rid = transcripts.add_text_source(eid, "resume.txt", RESUME, "document")
    brief = {"kind": "resume", "mode": "review", "source_ids": [rid], "job_source_ids": [], "job": JOB}
    tid, _ = store.create_task(eid, "career_doc", brief, 0.5, "career-test-2")
    hp, summary = career.build(eid, tid, brief, None)
    assert summary.startswith("reviewed your resume") and "Recruiter" in open(hp, encoding="utf-8").read()
    assert not os.path.isfile(os.path.join(os.path.dirname(hp), "document.html"))
    assert not any("Career Writer" in c for c in fake_models)


def test_two_engagements_with_the_same_file_ids_get_their_own_tasks(monkeypatch):
    # 28 Nov, live run: both engagements called their uploads S1 and S2, and the second got the first one's resume
    monkeypatch.setattr(career, "run_career_task", lambda tid: None)
    tids = []
    for n in range(2):
        eid = store.create_engagement(f"Same ids {n}", "o")
        sid = transcripts.add_text_source(eid, "resume.txt", RESUME + f"\nRevision {n}", "document")
        out = career.execute("start_career_doc", {"engagement_id": eid, "kind": "resume", "mode": "improve", "source_ids": [sid]})
        assert out["started"] is True, out
        tids.append(out["task_id"])
    assert tids[0] != tids[1]


def test_no_material_is_a_plain_refusal(fake_models):
    eid = store.create_engagement("Empty", "o")
    out = career.execute("start_career_doc", {"engagement_id": eid, "kind": "resume", "mode": "improve"})
    assert "attach their resume" in out["error"]


def test_copy_edit_keeps_facts_and_says_what_it_checked(fake_models):
    original = ("We cut reporting time in half. The team ships every Friday now, and nobody waits on the "
                "Monday numbers any more because the dashboards refresh overnight.")
    got = career.edit_copy(original, "humanize this", None)
    assert "12" not in got["edited"]                                 # a figure the text never had goes back
    assert got["checks"]["reverted"] and "Checks:" in got["reply"]


def test_an_effect_the_text_never_states_is_left_out():
    original = ("I spearheaded the development of Tableau dashboards for 14 regional warehouses, fostering a data-driven "
                "culture. I am a dynamic team player.")
    edited = ("I created Tableau dashboards for 14 regional warehouses. This gave warehouse managers a clear view of their "
              "daily operations. I work well with others.")
    text, dropped = career.drop_new_effects(edited, original)
    assert dropped == ["This gave warehouse managers a clear view of their daily operations."]
    assert "I work well with others." in text and "14 regional warehouses" in text


def test_a_letter_loses_an_effect_the_resume_never_states():
    rec, _ = career.check_record(PARSED, RESUME)
    t = career.Truth(RESUME, JOB, [], letter=True)
    draft, rep = career._repair("cover_letter", {"greeting": "", "closing": "", "paragraphs": [
        "I cut monthly reporting time from 5 days to 2 days by automating SQL extracts. This change freed up time for "
        "the weekly operations review.", "I would welcome a conversation."]}, rec, t)
    assert "freed up" not in " ".join(draft["paragraphs"]) and "automating SQL extracts" in draft["paragraphs"][0]
    assert any("effect" in r["added"][0] for r in rep)


def test_a_portfolio_case_shows_only_the_rows_the_material_states():
    rec, _ = career.check_record(PARSED, RESUME)
    draft = {"headline": "Data analyst", "intro": "I build dashboards.", "about": "", "skills": ["SQL"],
             "cases": [{"ref": "W1", "title": "Warehouse dashboards", "problem": "", "approach": "Built Tableau dashboards.",
                        "outcome": ""}]}
    body = career.render_body("portfolio", draft, rec)
    assert "What I did" in body and "Problem" not in body and "Outcome" not in body
    fixed, _ = career._repair("portfolio", draft, rec, career.Truth(RESUME, JOB, []))
    assert fixed["cases"][0]["title"] == "Warehouse dashboards"          # a title gets no closing period
    assert "Problem:" not in career.render_text("portfolio", draft, rec)


def test_a_letter_loses_commentary_announcements_and_a_doubled_close():
    paras = ["I trained 6 analysts on Python and pandas, which shows I can work with the language and teach others. "
             "The posting asks for Python.",
             "I want to talk about how I can help Fabrikam Health. I look forward to discussing how my SQL can support "
             "Fabrikam Health's analytics goals."]
    out = career.tidy_letter(paras)
    assert out[0] == "I trained 6 analysts on Python and pandas."
    assert out[1].startswith("I look forward to discussing") and "I want to talk" not in out[1]


def test_which_messages_are_copy_edits():
    para = "Our platform helps teams move faster. It is fast, efficient, and reliable for every customer we serve today."
    assert career.copy_request(f"Humanize this:\n{para}")["text"] == para
    assert career.copy_request(f"tighten this: {para}")["instruction"].lower().startswith("tighten")
    assert career.copy_request(f"Improve my resume\n{RESUME}") is None              # a whole resume is a document
    assert career.copy_request(f"Polish these resume bullets:\n{para}") is not None  # a part of one is copy
    assert career.copy_request("Humanize this") is None                             # nothing pasted


def test_pasted_material_and_postings_land_in_the_right_fields(monkeypatch):
    eid = store.create_engagement("Paste", "o")
    args = {"engagement_id": eid, "kind": "resume", "mode": "tailor"}
    tok = store.TURN.set({"request": f"Tailor my resume to this job:\n{JOB * 2}"})
    try:
        career.prepare(args)
    finally:
        store.TURN.reset(tok)
    assert "Fabrikam" in args.get("job", "") and "text" not in args


def test_the_router_places_career_requests_and_leaves_market_research_alone():
    assert router.career_ask("Improve my resume") == "resume"
    assert router.career_ask("Write a cover letter for the analyst role at Fabrikam") == "cover_letter"
    assert router.career_ask("Make a portfolio page from my resume") == "portfolio"      # the resume is the material
    assert router.career_ask("Turn my resume into a portfolio page #portfolio") == "portfolio"
    assert router.career_ask("Write a cover letter from my resume") == "cover_letter"
    assert router.route("Turn my resume into a portfolio page #portfolio")["kind"] == "portfolio"
    assert router.career_ask("Build my portfolio site") == "portfolio"
    assert router.career_ask("Analyse the product portfolio of Unilever") == ""
    assert router.career_ask("Review the portfolio companies of a16z") == ""
    assert router.career_ask("How should I format my resume?") == ""
    r = router.route("Tailor my CV to this posting")
    assert r["tool"] == "start_career_doc" and r["kind"] == "resume"
    assert router.route("#coverletter for Fabrikam")["tool"] == "start_career_doc"
    assert router.career_mode("tailor my resume to this job") == "tailor"
    assert router.career_mode("review my resume") == "review"
    assert router.career_mode("make my cover letter sound more human") == "humanize"
    assert router.career_mode("reformat my resume") == "reformat"
    assert router.career_mode("improve my resume") == "improve"
    args = router.fill(r, "eng1", "Tailor my CV to this posting, two pages")
    assert args == {"engagement_id": "eng1", "kind": "resume", "mode": "tailor", "length": "two_pages"}


def test_a_polite_career_ask_is_work_not_a_question():
    assert not plan.is_question("Can you tailor my resume to this job?")
    assert plan.is_question("What do recruiters look for?")


def test_the_card_offers_document_work_and_length():
    opts = {o["key"]: o for o in plan.options_for("start_career_doc", {"kind": "resume", "mode": "tailor"})}
    assert opts["kind"]["label"] == "Document" and opts["mode"]["value"] == "tailor"
    assert {c["label"] for c in opts["length"]["choices"]} == {"One page", "Two pages"}
    letter = {o["key"] for o in plan.options_for("start_career_doc", {"kind": "cover_letter", "mode": "write"})}
    assert "length" not in letter
