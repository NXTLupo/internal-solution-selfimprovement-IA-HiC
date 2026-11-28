"""The overlap (owner's choice 27 Nov 2026): EarlyReader pulls findings from sources while the Research Lead is still
fetching; the Analyst step keeps the findings of the sources that stayed through collection's filters, drops the rest,
and reads only what was not read yet. Nothing reaches a model server."""
import json
import time

from ia_next import providers, secondbrain, store, studio


def _text(tag, n=24000):
    body = f"{tag} buyers trust assistants that cite sources. " + "Retail teams tested assistants in stores this year. " * (n // 52)
    return body[:n]


def _fake_findings(model, system, messages, ledger, **kw):
    msg = messages[0]["content"]
    out = []
    for sid in ("S1", "S2", "S3"):
        if f'id="{sid}"' in msg or f"[{sid}]" in msg or f"source_id=\"{sid}\"" in msg or f"{sid}:" in msg:
            out.append({"claim": f"{sid} claim", "quote_start": f"{sid} buyers trust assistants that cite", "sentences": 1,
                        "source_id": sid, "claim_type": "SUPPORTED_FACT", "about": "retail buyers"})
    return json.dumps({"findings": out}), None, None


def test_full_windows_are_read_in_the_background_and_handed_over(monkeypatch):
    monkeypatch.setattr(providers, "claude", _fake_findings)
    eid = store.create_engagement("Retail", "o")
    srcs = []
    for i in (1, 2):
        s = {"id": f"S{i}", "title": f"Page {i}", "url": f"https://x.example/{i}", "text": _text(f"S{i}")}
        store.add_evidence(eid, s["id"], s["url"], s["title"], s["text"])
        secondbrain.file_locally(eid, [s])
        srcs.append(s)
    r = studio.EarlyReader(eid, {"goal": "AI assistants in retail", "scope": ""}, providers.Ledger(limit_usd=1.0), None)
    r.offer(srcs[0])
    r.offer(srcs[1])                              # pushes the first window (S1) to the queue
    r.offer({"id": "S9", "kind": "social", "text": "x"})               # social posts are left to the Analyst step
    t0 = time.time()
    while r.windows < 1 and time.time() - t0 < 20:
        time.sleep(0.05)
    got = r.finish(wait=20)
    assert got["windows"] == 1 and got["covered"] == {"S1"}            # S2's partial window is left to the Analyst step
    assert got["findings"][0]["quote"].startswith("S1 buyers trust assistants that cite sources.")
    assert all(c["source_id"] == "S1" for c in got["chunks"])


def test_the_analyst_keeps_early_findings_of_kept_sources_and_reads_only_the_rest(monkeypatch):
    eid = store.create_engagement("Retail", "o")
    s1 = {"id": "S1", "title": "Page 1", "url": "https://x.example/1", "text": _text("S1", 3000)}
    s2 = {"id": "S2", "title": "Page 2", "url": "https://x.example/2", "text": _text("S2", 3000)}
    early_chunks = [{"source_id": "S1", "title": "Page 1", "pointer": "lib/ev1#c0", "text": s1["text"]},
                    {"source_id": "S3", "title": "Page 3", "pointer": "lib/ev3#c0", "text": "S3 dropped page."}]

    class Done:
        def finish(self, wait=900):
            return {"covered": {"S1", "S3"}, "windows": 1, "chunks": early_chunks,
                    "findings": [{"claim": "S1 claim", "quote": "S1 buyers trust assistants that cite sources.", "source_id": "S1",
                                  "claim_type": "SUPPORTED_FACT", "about": "retail buyers"},
                                 {"claim": "S3 claim", "quote": "S3 dropped page.", "source_id": "S3",
                                  "claim_type": "SUPPORTED_FACT", "about": "x"}]}
    studio._EARLY["task_early"] = Done()
    asked = []

    def material(e, srcs, objective="", budget=0, prefer=None):
        asked.append([s["id"] for s in srcs])
        return ([{"source_id": "S2", "title": "Page 2", "pointer": "lib/ev2#c0", "text": s2["text"]}],
                {"full_coverage": True, "chunks_used": 1, "chunks_available": 1})
    monkeypatch.setattr(secondbrain, "material", material)
    monkeypatch.setattr(providers, "claude", _fake_findings)
    monkeypatch.setattr("ia_next.config.SCOPE_CHECK", False, raising=False)
    monkeypatch.setattr(store, "check_stop", lambda *a, **k: None)
    _, _summary, kept = studio.analyst(eid, {"goal": "AI assistants in retail", "scope": ""}, [s1, s2],
                                       providers.Ledger(limit_usd=1.0), tid="task_early")
    assert asked == [["S2"]]                                          # S1 was read early, so only S2 is read now
    by = {f["source_id"]: f for f in kept}
    assert set(by) == {"S1", "S2"}                                     # S3 left collection, so its finding is dropped
    assert by["S1"]["pointer"] == "lib/ev1#c0" and by["S2"]["pointer"] == "lib/ev2#c0"
    assert "task_early" not in studio._EARLY


def test_a_failed_run_stops_its_reader():
    r = studio.EarlyReader("e", {"goal": "g", "scope": ""}, providers.Ledger(limit_usd=1.0), "task_fail_x")
    studio._EARLY["task_fail_x"] = r
    left = studio.take_early_reader("task_fail_x")
    assert left is r and left.finish(wait=5)["windows"] == 0 and not left.thread.is_alive()
