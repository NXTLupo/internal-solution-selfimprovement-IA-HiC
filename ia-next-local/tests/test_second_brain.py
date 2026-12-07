"""The second brain (plan Part 2): sources filed in IA Next Local's Library and read back as passage pointers, whole
when they fit. (3 Dec) Nothing is sent to HiC: hic._call is replaced with one that fails the test if asked."""
import json
import os
import sys
import time
import urllib.parse

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ia_next import config, hic, secondbrain, store, transcripts  # noqa: E402


@pytest.fixture(autouse=True)
def fresh(tmp_path):
    store.reset_for_tests(str(tmp_path / "t.sqlite3"))
    config.ensure_dirs()
    yield


def _long_brief():
    paras = [f"Paragraph {i}: Annual Giving needs cohort retention for segment {i} without manual Excel joins." * 6 for i in range(40)]
    paras.append("Data architecture: Ascend, Snowflake, Cvent and Marketing Cloud feed one governed layer.")   # the end of the file
    return "\n\n".join(paras)


def _no_hic(*a, **k):
    raise AssertionError("HiC was asked")


def test_a_long_source_is_read_whole(monkeypatch):
    """17 Nov: the deck composer saw the first 12,000 characters of each source; the Product Brief was 14,750."""
    monkeypatch.setattr(hic, "_call", _no_hic)
    eid = store.create_engagement("e", "o")
    text = _long_brief()
    assert len(text) > 14_000
    chunks, report = secondbrain.material(eid, [{"id": "S4", "title": "Product brief", "url": "", "text": text}], "data architecture")
    assert report["full_coverage"] and report["via"]["S4"] == "manifest"
    joined = "\n\n".join(c["text"] for c in chunks)
    assert "Ascend, Snowflake, Cvent and Marketing Cloud" in joined                  # the end of the document is there
    assert all(c["pointer"].startswith("lib/") for c in chunks)
    # when the Library cannot take a source, plain local chunks still carry the whole text
    local = secondbrain._local_chunks({"id": "S4", "title": "Product brief", "text": text})
    assert "Ascend, Snowflake" in local[-1]["text"] and all(len(c["text"]) <= secondbrain.LOCAL_CHUNK_CHARS for c in local)


def test_sources_are_filed_once_and_read_as_library_passages(monkeypatch):
    from ia_next import librarysearch
    monkeypatch.setattr(hic, "_call", _no_hic)
    cut = []
    real = librarysearch.index_page
    monkeypatch.setattr(librarysearch, "index_page", lambda *a, **k: cut.append(a[0]) or real(*a, **k))
    eid = store.create_engagement("e", "o")
    src = {"id": "S2", "title": "02_Solution_Vision.docx", "url": "", "text": "Annual Giving cannot see retention by cohort. Ascend feeds Snowflake."}
    chunks, report = secondbrain.material(eid, [src], "retention")
    assert chunks and all(c["pointer"].startswith("lib/") for c in chunks)
    assert report["via"] == {"S2": "manifest"} and report["full_coverage"]
    assert "Annual Giving cannot see retention by cohort." in chunks[0]["text"]
    prompt = secondbrain.as_prompt(chunks)
    assert f'<chunk pointer="{chunks[0]["pointer"]}">' in prompt and '<source id="S2" title="02_Solution_Vision.docx">' in prompt
    again, _ = secondbrain.material(eid, [src], "retention")
    assert len(cut) == 1 and [c["pointer"] for c in again] == [c["pointer"] for c in chunks]   # kept here: not cut again
    mapping = json.load(open(store.safe_path(eid, secondbrain.MAP_REL), encoding="utf-8"))
    assert mapping["S2"]["wiki_path"].startswith("lib/")
    # the passage behind a citation opens from the Library
    got = secondbrain.passage(eid, pointer=chunks[0]["pointer"])
    assert got["source_id"] == "S2" and "retention by cohort" in got["text"]


def test_over_budget_keeps_the_chunks_that_speak_to_the_objective():
    eid = store.create_engagement("e", "o")
    filler = [{"id": f"S{i}", "title": f"t{i}", "url": "", "text": ("Catering menus and parking for the gala. " * 30)} for i in range(2, 6)]
    target = {"id": "S9", "title": "arch", "url": "", "text": "The data architecture joins Ascend, Snowflake and Cvent in one governed layer."}
    chunks, report = secondbrain.material(eid, filler + [target], "data architecture Ascend Snowflake", budget=1500)
    assert not report["full_coverage"] and any(c["source_id"] == "S9" for c in chunks)
    assert sum(len(c["text"]) for c in chunks) <= 1500


def test_new_uploads_count_as_unanalysed_until_the_analysis_has_read_them():
    """17 Nov live run: an older analysis task updated after the uploads made the time check skip three new documents."""
    eid = store.create_engagement("e", "o")
    transcripts.add_text_source(eid, "old interview", "The partner said researchers use AI to build the longlist.", "transcript")
    with open(store.safe_path(eid, "results/sources.json"), "w", encoding="utf-8") as fh:
        json.dump({"sources": [{"id": "S1", "title": "old interview", "url": "", "text": "x"}]}, fh)
    sid = transcripts.add_text_source(eid, "01_Product_Brief.docx", "Annual Giving cannot see donor retention by cohort.", "document")
    old, _ = store.create_task(eid, "transcript", {"objective": "o"}, 1.0)
    time.sleep(0.01)
    store.update_task(old, status="done")                                            # touched after the upload arrived
    assert [u["id"] for u in transcripts.unanalysed_uploads(eid)] == [sid]
