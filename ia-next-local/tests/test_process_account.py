"""How a piece of work was made, shown in the page (owner, 28 Nov 2026: "full transparency with each deep research stage
and model handling each tool call and skill ... in the ui"). The account reads only the run's own records."""
import json
import os
import time

from ia_next import process, providers, store


def _run():
    eid = store.create_engagement("Process account test", "men's hair loss treatments")
    brief = {"goal": "hair loss treatments", "video_offered": True, "video_picks": ["abc123def45"], "selected_packs": ["mens_health"]}
    tid, _ = store.create_task(eid, "research_report", brief, 0.5, f"process-test-{time.time()}")
    nid = store.start_node(tid, "researcher", "qwen3.8:27b", 1, progress=False)
    c = store.conn()
    providers._spend_table(c)
    c.execute("INSERT INTO spend (ts, model, input_tokens, output_tokens, cache_read_tokens, usd, seconds, label) "
              "VALUES (?,?,?,?,?,?,?,?)", (time.time(), "qwen3.8:27b", 9000, 700, 0, 0.0, 41.0, tid))
    store.event("step_timed", {"specialist": "researcher", "doing": "reading the sources", "seconds": 5.0}, eid, tid)
    store.event("skill_used", {"skill": "researcher", "version": 3, "chosen_by": "code", "kind": "specialist"}, eid, tid)
    store.event("skill_used", {"skill": "researcher", "version": 3, "chosen_by": "code", "kind": "specialist"}, eid, tid)
    store.event("sources_off_topic", {"dropped": [{"title": "Armchair sale"}, {"title": "Black Friday deals"}]}, eid, tid)
    store.finish_node(nid, summary="53 sources kept")
    rec = {"queries": ["finasteride 2026", ""], "window": {"label": "last 30 days", "since": "2026-10-29", "until": "2026-11-28", "why": "default"},
           "data_packs": {"chosen": ["mens_health"], "chosen_by": "the plan card", "query": "hair loss",
                          "coverage": {"other_kinds": {"by_route": {"crawl": 4, "channel": 2}, "kept": 18}},
                          "reddit": {"kept": 20, "by_pack": {"mens_health": 20}},
                          "youtube": {"kept": 1, "searches": {"picked": {"asked": 1, "kept": 1, "failed": []}}}},
           "sources": [{"url": "https://www.youtube.com/watch?v=abc123def45", "video": {"duration": 600}, "publisher": "YouTube"},
                       {"url": "https://www.reddit.com/r/tressless/1", "kind": "social", "publisher": "Reddit"},
                       {"url": "https://news.example/a", "pack": "mens_health", "publisher": "Medscape"},
                       {"url": "https://news.example/b", "publisher": "Reuters"}]}
    p = store.safe_path(eid, f"results/tasks/{tid}/sources.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    return tid


def test_the_account_names_every_stage_model_call_source_route_skill_and_choice():
    a = process.account(_run())
    assert a["calls"] == 1 and a["tokens_in"] == 9000 and a["tokens_out"] == 700 and a["models"] == ["qwen3.8:27b"]
    stage = a["stages"][0]
    assert stage["specialist"] == "researcher" and stage["model"] == "qwen3.8:27b" and stage["summary"] == "53 sources kept"
    assert stage["steps"][0]["doing"] == "reading the sources" and stage["steps"][0]["calls"][0]["input_tokens"] == 9000
    assert a["unplaced_calls"] == []                                   # the call sits in the step it ran in
    r = a["research"]
    assert r["queries"] == ["finasteride 2026"] and r["window"]["label"] == "last 30 days"
    assert r["packs"]["chosen"] == ["mens_health"] and r["packs"]["coverage"]["other_kinds"]["by_route"]["crawl"] == 4
    assert r["sources_by_kind"] == {"YouTube video (transcribed)": 1, "Reddit post": 1, "data pack source": 1, "web or news page": 1}
    assert r["youtube"]["searches"]["picked"]["kept"] == 1 and r["reddit"]["kept"] == 20
    assert a["skills"] == [{"skill": "researcher", "version": 3, "chosen_by": "code", "kind": "specialist"}]   # once, not twice
    assert a["notes"][0]["what"] == "Pages left out as off the subject" and a["notes"][0]["detail"]["left out"] == 2
    assert a["choices"]["video_picks"] == ["abc123def45"] and a["choices"]["selected_packs"] == ["mens_health"]


def test_the_page_reads_it_and_an_unknown_task_is_404():
    from fastapi.testclient import TestClient
    from ia_next import app as appmod
    tid = _run()
    client = TestClient(appmod.app)
    got = client.get(f"/api/tasks/{tid}/process").json()
    assert got["task_id"] == tid and got["stages"]
    assert client.get("/api/tasks/task_nope/process").status_code == 404


def test_the_page_has_both_disclosures():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "web", "app.js"), encoding="utf-8") as fh:
        js = fh.read()
    assert "How this was made" in js and "/process`" in js                 # on every task card
    assert "How this answer was made" in js and "/api/traces/" in js        # on every chat answer with a trace


def test_progress_lines_of_one_step_show_as_one_line():
    # 28 Nov, live page: one pack read showed as fifteen steps ("20 of 179 asked", "40 of 179 asked", ...)
    def s(doing, sec, calls=()):
        return {"specialist": "Research Lead", "doing": doing, "seconds": sec, "start": 0, "end": 0, "calls": list(calls)}
    got = process._merge_ticks([s("planning searches", 11, [{"model": "q"}]),
                                s("reading the packs, question 1 of 3: 20 of 179 asked, 9 answered", 6),
                                s("reading the packs, question 1 of 3: 40 of 179 asked, 17 answered", 5, [{"model": "q"}]),
                                s("reading the packs, question 3 of 3: 20 of 91 asked, 91 answered", 2),
                                s("reading 48 web pages; 80 sources kept so far", 60)])
    assert [x["doing"] for x in got] == ["planning searches", "reading the packs, question 1 of 3: 40 of 179 asked, 17 answered",
                                        "reading the packs, question 3 of 3: 20 of 91 asked, 91 answered",
                                        "reading 48 web pages; 80 sources kept so far"]
    assert got[1]["seconds"] == 11 and len(got[1]["calls"]) == 1
