"""Pages a research run filed early and then dropped as off its subject leave the engagement's Library (29 Nov: a
scheduled PP405 run left 14 off-topic pages, prostate screening and GLP-1 warnings among them, where later chat could
quote them; the 14 pages it kept were the ones sent to HiC's wiki)."""
import os
import time

from ia_next import librarysearch, secondbrain, store

TEXT = "PP405 is a topical treatment for hair loss being tested in the AWAKEN trial across many clinics. " * 6
OFF = "PSMA PET scans for prostate cancer screening were compared in a randomized trial of older men. " * 6


def _file(eid, sid, text, title):
    src = {"id": sid, "url": f"https://x.example/{sid}", "title": title, "text": text}
    store.add_evidence(eid, sid, src["url"], title, text)
    secondbrain.file_locally(eid, [src])
    return src


def test_only_this_runs_dropped_pages_leave_the_library():
    eid = store.create_engagement(f"Unfile {time.time_ns()}", "o")
    old = _file(eid, "S1", TEXT, "Older PP405 study")
    since = time.time() + 0.01
    time.sleep(0.02)
    kept = _file(eid, "S2", TEXT, "Kept PP405 study")
    off = _file(eid, "S3", OFF, "Prostate screening study")
    rows = lambda sid: store.conn().execute("SELECT id FROM evidence WHERE engagement_id = ? AND source_id = ?", (eid, sid)).fetchall()
    off_ev = rows("S3")[0]["id"]
    assert librarysearch.page_chunks(off_ev)
    assert secondbrain.unfile(eid, ["S1", "S3"], since=since) == 1             # S1 was filed before this run: it stays
    assert rows("S3") == [] and rows("S1") and rows("S2")
    assert not store.conn().execute("SELECT 1 FROM library_chunks WHERE evidence_id = ?", (off_ev,)).fetchone()
    m = secondbrain._map(eid)
    assert "S3" not in m and "S2" in m and "S1" in m
    assert not [r for r in store.search_evidence("prostate screening", eid)]   # chat search no longer finds it
    assert secondbrain.unfile(eid, [], since=since) == 0
    secondbrain.unfile(eid, ["S1", "S2"], since=0)                         # leave the shared test store as it was


def test_the_research_run_unfiles_what_the_relevance_check_dropped():
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "studio.py"), encoding="utf-8").read()
    assert "dropped_early = [s for s in early_filed if s not in sources]" in src and "secondbrain.unfile(eid, dropped_ids" in src
    assert "list(off_topic or []) + list(weak_out or [])" in src
