"""The job finder (owner, 28 Nov 2026: "Build a job finder"): searches from the resume's titles, skills and place, keeps
single postings, reads them, scores fit 1 to 5 with reasons and gaps; nothing is applied for. No network, no model."""
import json
import os

from ia_next import career, jobsearch, router, store

REC = {"basics": {"name": "Jordan Avery", "label": "Marketing Coordinator", "email": "j@example.com", "phone": "", "location": "Chicago, IL",
                  "url": "", "summary": "", "profiles": []},
       "work": [{"ref": "W1", "company": "Brightline Foods", "position": "Marketing Coordinator", "location": "Chicago", "start": "2023", "end": "",
                 "highlights": ["Managed Instagram and LinkedIn accounts", "Produced monthly email newsletters for 12,000 subscribers"]},
                {"ref": "W2", "company": "Lakeshore", "position": "Marketing Intern", "location": "", "start": "2022", "end": "2023", "highlights": []}],
       "volunteer": [], "education": [], "projects": [], "skills": [{"name": "Tools", "keywords": ["Mailchimp", "Canva", "Hootsuite"]}],
       "certificates": [], "awards": [], "languages": [], "voice": []}


def test_searches_come_from_the_resume_and_the_persons_own_place():
    qs = jobsearch.queries(REC, "Find marketing jobs that fit my resume in Boston")
    assert qs[0] == '"Marketing Coordinator" job Boston' and all("Intern" not in q for q in qs) and len(qs) <= jobsearch.QUERIES
    assert "remote" in jobsearch.queries(REC, "remote only please")[0]
    assert "Chicago, IL" in jobsearch.queries(REC, "")[0]                    # no place said: the resume's own


def test_only_single_postings_are_kept():
    keep = [{"url": "https://boards.greenhouse.io/acme/jobs/123", "title": "Marketing Coordinator"},
            {"url": "https://jobs.lever.co/brand/abc", "title": "Social Media Manager"},
            {"url": "https://www.acme.com/careers/marketing-coordinator", "title": "Marketing Coordinator | Acme careers"}]
    drop = [{"url": "https://www.indeed.com/q-marketing-coordinator-jobs.html", "title": "Marketing Coordinator Jobs"},
            {"url": "https://www.glassdoor.com/Salaries/marketing-coordinator-salary.htm", "title": "Salary"},
            {"url": "https://news.example/marketing-trends", "title": "Marketing trends in 2026"}]
    assert all(jobsearch.looks_like_posting(x) for x in keep) and not any(jobsearch.looks_like_posting(x) for x in drop)
    got = jobsearch.search(["q1", "q2"], find=lambda q: keep + drop)
    assert [g["url"] for g in got] == [k["url"] for k in keep]               # one per address, in search order


def test_postings_are_read_scored_and_ranked_best_fit_first():
    posts = jobsearch.read([{"url": "https://jobs.lever.co/a/1", "title": "Email Marketing Coordinator"},
                            {"url": "https://jobs.lever.co/b/2", "title": "Data Engineer"}],
                           reader=lambda u: ("Email marketing coordinator, Mailchimp, newsletters. " * 20) if u.endswith("/1") else "")
    assert posts[0]["read"] and not posts[1]["read"]

    def ask(system, msg, schema, ledger, max_tokens=900):
        if "/1" in msg:
            return {"is_posting": True, "title": "Email Marketing Coordinator", "company": "Acme", "location": "Chicago", "fit": 9,
                    "reasons": ["Produced monthly email newsletters for 12,000 subscribers"], "gaps": ["HubSpot"]}
        return {"is_posting": True, "title": "Data Engineer", "company": "Beta", "location": "", "fit": 1, "reasons": [], "gaps": ["SQL", "Spark"]}
    ranked = jobsearch.rank(REC, career.record_text(REC), posts, None, ask=ask)
    assert [j["title"] for j in ranked] == ["Email Marketing Coordinator", "Data Engineer"] and ranked[0]["fit"] == 5   # clamped


def test_the_career_task_runs_the_search_and_saves_the_page(monkeypatch):
    eid = store.create_engagement("Job search test", "jobs")
    tid, _ = store.create_task(eid, "career_doc", {"kind": "resume", "mode": "find_jobs"}, 0.5, f"jobs-{os.urandom(3).hex()}")
    monkeypatch.setattr(jobsearch, "search", lambda qs: [{"url": "https://jobs.lever.co/a/1", "title": "Marketing Coordinator"}])
    monkeypatch.setattr(jobsearch, "read", lambda found: [dict(found[0], text="posting", read=True)])
    monkeypatch.setattr(jobsearch, "rank", lambda rec, txt, read, ledger: [{"url": "https://jobs.lever.co/a/1", "title": "Marketing Coordinator",
                                                                           "company": "Acme", "location": "Chicago", "fit": 4, "reasons": ["r"], "gaps": [],
                                                                           "read": True, "found_by": "Brave Search API", "publisher": "lever.co"}])
    hp, summary = career._find_jobs(eid, tid, {"notes": "in Chicago"}, REC, None, 1)
    assert "strong fit" in summary and "nothing was applied for" in summary
    saved = json.load(open(store.safe_path(eid, f"results/tasks/{tid}/career.json"), encoding="utf-8"))
    assert saved["mode"] == "find_jobs" and saved["jobs"][0]["fit"] == 4 and "Fit 4 of 5" in open(hp, encoding="utf-8").read()


def test_the_request_routes_to_the_job_finder():
    assert router.career_ask("Find jobs that fit my resume") == "resume" and router.career_mode("Find jobs that fit my resume") == "find_jobs"
    assert router.career_mode("Improve my resume") == "improve"


def test_the_plan_card_shows_the_job_finders_steps_and_what_leaves_the_machine():
    from ia_next import plan
    eid = store.create_engagement("Job search card", "jobs")
    steps, label = plan.build_steps("start_career_doc", {"engagement_id": eid, "kind": "resume", "mode": "find_jobs"}, {"request": "Find jobs that fit my resume"})
    assert label == "Job search" and [s["name"] for s in steps] == ["Career Parser", "Job Finder", "Posting Reader", "Fit Scorer"]
    rows = plan.understood("start_career_doc", {"engagement_id": eid, "kind": "resume", "mode": "find_jobs"}, "Find jobs that fit my resume", eid)
    leaves = next(r for r in rows if r["label"] == "Leaves this machine")
    assert "never sent" in leaves["value"] and "nothing is applied for" in leaves["value"]


def test_tailor_to_this_one_carries_the_postings_link():
    eid = store.create_engagement("Tailor from the finder", "jobs")
    said = "Tailor my resume to this job posting: https://jobs.lever.co/impact/123."
    got = router.fill(router.route(said), eid, said)
    assert got["mode"] == "tailor" and got["job_url"] == "https://jobs.lever.co/impact/123"
