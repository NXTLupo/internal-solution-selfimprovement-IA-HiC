"""Managing outputs (owner, 28 Nov 2026: "I need a way to manage outputs, like renaming, deleting, etc."): rename, delete
with restore, delete for good from Recently deleted; deleted work leaves every list and does not block asking again."""
import os

from fastapi.testclient import TestClient

from ia_next import app as app_module
from ia_next import store


def _done(eid, key):
    tid, _ = store.create_task(eid, "research_report", {"goal": "g"}, 0.5, key)
    os.makedirs(store.safe_path(eid, f"results/tasks/{tid}"), exist_ok=True)
    open(store.safe_path(eid, f"results/tasks/{tid}/report.md"), "w").write("# r")
    store.update_task(tid, status="done")
    return tid


def test_rename_delete_restore_and_delete_for_good():
    c = TestClient(app_module.app)
    eid = store.create_engagement("Manage outputs", "o")
    tid = _done(eid, f"manage-{os.urandom(3).hex()}")
    assert c.patch(f"/api/tasks/{tid}", json={"title": "  Q4 hair loss report  "}).json()["title"] == "Q4 hair loss report"
    assert store.get_task(tid)["title"] == "Q4 hair loss report"
    assert any(t["id"] == tid and t["title"] == "Q4 hair loss report" for t in c.get(f"/api/tasks?engagement_id={eid}").json()["tasks"])
    assert c.delete(f"/api/tasks/{tid}?forever=true").status_code == 409            # only from Recently deleted
    assert c.delete(f"/api/tasks/{tid}").json()["deleted"] is True
    assert not any(t["id"] == tid for t in c.get(f"/api/tasks?engagement_id={eid}").json()["tasks"])
    assert [t["id"] for t in c.get(f"/api/tasks?deleted=true&engagement_id={eid}").json()["tasks"]] == [tid]
    eng = next(e for e in store.list_engagements(include_hidden=True) if e["id"] == eid)
    assert eng.get("task_count", 0) == 0                                               # counts leave it out
    c.post(f"/api/tasks/{tid}/restore")
    assert any(t["id"] == tid for t in c.get(f"/api/tasks?engagement_id={eid}").json()["tasks"])
    c.delete(f"/api/tasks/{tid}")
    assert c.delete(f"/api/tasks/{tid}?forever=true").json()["purged"] is True
    assert store.get_task(tid) is None and not os.path.isdir(store.safe_path(eid, f"results/tasks/{tid}"))


def test_running_work_cannot_be_deleted_and_a_deleted_request_can_be_made_again():
    c = TestClient(app_module.app)
    eid = store.create_engagement("Manage outputs 2", "o")
    key = f"same-request-{os.urandom(3).hex()}"
    tid, _ = store.create_task(eid, "research_report", {"goal": "g"}, 0.5, key)
    store.update_task(tid, status="running")
    assert c.delete(f"/api/tasks/{tid}").status_code == 409
    store.update_task(tid, status="done")
    c.delete(f"/api/tasks/{tid}")
    again, _ = store.create_task(eid, "research_report", {"goal": "g"}, 0.5, key)
    assert again != tid                                                                # the deleted one is not returned
