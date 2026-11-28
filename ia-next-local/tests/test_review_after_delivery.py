"""The independent review after delivery (owner's choice 28 Nov 2026): a deep report reaches the person as soon as it is
written and checked in code; the second model's review runs straight after, repairs once when it fails something, keeps
the better version (the delivered one stays as report.v1.md) and updates the card. While it runs /api/busy lists it, so
a rebuild never ends it. Nothing reaches a model server."""
import io
import json
import threading

from fastapi.testclient import TestClient

from ia_next import app as app_module, store, studio, verify


def _setup(monkeypatch, verdicts):
    calls = {"judge": 0, "writer": 0}

    def judge(text, brief, sources, author, ledger):
        calls["judge"] += 1
        return verdicts[min(calls["judge"], len(verdicts)) - 1]
    monkeypatch.setattr(verify, "judge", judge)
    monkeypatch.setattr(verify, "deterministic", lambda text, sources: [])
    monkeypatch.setattr(studio, "writer", lambda *a, **k: (calls.__setitem__("writer", calls["writer"] + 1) or "Repaired report.", "qwen"))
    monkeypatch.setattr("ia_next.scorecard.run", lambda tid: None)
    eid = store.create_engagement("Retail AI", "o")
    tid, _ = store.create_task(eid, "research_report", {"goal": "g"}, 0, "k-review-later")
    store.update_task(tid, status="done", summary="Report ready: checked in code, review running")
    return eid, tid, calls


FAIL = {"items": [{"criterion": "Answers the goal", "pass": False, "reason": "no"}], "score": 0.5, "judge_model": "nemotron"}
PASS = {"items": [{"criterion": "Answers the goal", "pass": True, "reason": "yes"}], "score": 1.0, "judge_model": "nemotron"}


def test_a_failed_review_is_repaired_and_the_delivered_version_kept_aside(monkeypatch):
    eid, tid, calls = _setup(monkeypatch, [FAIL, PASS])
    studio.review_later(eid, tid, {"goal": "g"}, [{"claim": "c"}], [], None, text="Delivered report.", author="qwen",
                        fnd=[], rounds=0, f1=[], background=False)
    assert calls == {"judge": 2, "writer": 1}
    rd = lambda name: io.open(store.safe_path(eid, studio._task_rel(tid, name)), encoding="utf-8").read()
    assert rd("report.md") == "Repaired report." and rd("report.v1.md") == "Delivered report."
    v = json.loads(rd("verification.json"))
    assert v["review"] == "done" and v["kept"] == "repaired after review" and v["score"] > 0
    t = store.get_task(tid)
    assert "reviewed by nemotron, repaired after the review" in t["summary"] and t["status"] == "done"
    assert tid not in studio.reviews_running()


def test_a_passing_review_keeps_the_delivered_report(monkeypatch):
    eid, tid, calls = _setup(monkeypatch, [PASS])
    studio.review_later(eid, tid, {"goal": "g"}, [], [], None, text="Delivered report.", author="qwen", fnd=[], rounds=0,
                        f1=[], background=False)
    assert calls == {"judge": 1, "writer": 0}
    assert "reviewed by nemotron; 0 open findings" in store.get_task(tid)["summary"]


def test_a_running_review_keeps_the_app_busy(monkeypatch):
    gate, started = threading.Event(), threading.Event()
    eid, tid, _ = _setup(monkeypatch, [PASS])
    monkeypatch.setattr(verify, "judge", lambda *a, **k: (started.set(), gate.wait(5), PASS)[2])
    th = studio.review_later(eid, tid, {"goal": "g"}, [], [], None, text="r", author="qwen", fnd=[], rounds=0, f1=[])
    assert started.wait(5)
    got = TestClient(app_module.app).get("/api/busy").json()
    assert got["busy"] and tid in got["reviews"]
    gate.set()
    th.join(5)
    assert tid not in studio.reviews_running()
