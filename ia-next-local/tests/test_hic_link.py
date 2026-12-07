"""Offline tests for what was IA Next's link to HiC. Since 3 Dec 2026 (owner: "Why do we have to be coupled to HiC's
containers?") every route is answered on this machine and nothing is ever sent to HiC. No network: httpx is replaced."""
import io
import os
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ia_next import app as app_module, config, hic, store, transcripts  # noqa: E402


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    store.reset_for_tests(str(tmp_path / "t.sqlite3"))
    config.ensure_dirs()
    yield


def test_no_route_is_ever_sent_to_hic(monkeypatch):
    sent = []
    monkeypatch.setattr(httpx, "request", lambda *a, **k: sent.append(a) or (_ for _ in ()).throw(AssertionError("network")))
    for method, path in (("GET", "/api/wiki/read-article/articles/x.md"), ("POST", "/api/wiki/write-article"),
                         ("GET", "/api/manifest/chunks-by-goal"), ("POST", "/api/sources/named"), ("GET", "/health")):
        with pytest.raises(hic.HicUnavailable, match="does not call HiC"):
            hic._call(method, path, 5)
    with pytest.raises(hic.HicUnavailable, match="does not call HiC"):
        hic.call_bytes("POST", "/api/some/file", 5)
    assert sent == []
    # the packs, the paid routes and the renderer are answered here, never forwarded
    assert hic._call("GET", "/api/source-packs", 5)["packs"]
    assert not hasattr(hic, "HIC_URL") and not hasattr(hic, "available")


def test_office_files_are_read_on_this_machine():
    import docx
    from pptx import Presentation
    from pptx.util import Inches
    d = docx.Document()
    d.add_paragraph("Quarterly giving fell among recent graduates.")
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Segment", "Recent graduates"
    buf = io.BytesIO()
    d.save(buf)
    out = hic.parse_upload("brief.docx", buf.getvalue())
    assert "Quarterly giving fell" in out["text"] and "Segment | Recent graduates" in out["text"] and "local" in out["method"]
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[5])
    slide.shapes.title.text = "Donor retention dropped"
    slide.notes_slide.notes_text_frame.text = "Say the cohort name."
    slide.shapes.add_textbox(Inches(1), Inches(2), Inches(4), Inches(1)).text_frame.text = "Second-year giving"
    buf = io.BytesIO()
    deck.save(buf)
    out = hic.parse_upload("deck.pptx", buf.getvalue())
    assert "Slide 1" in out["text"] and "Donor retention dropped" in out["text"] and "Notes: Say the cohort name." in out["text"]
    with pytest.raises(ValueError, match="older Office format"):
        hic.parse_upload("old.doc", b"DOCFILE")
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.active.title = "Gifts"
    wb.active.append(["Year", "Donors"])
    wb.active.append([2026, 412])
    buf = io.BytesIO()
    wb.save(buf)
    out = hic.parse_upload("gifts.xlsx", buf.getvalue())
    assert "Sheet Gifts" in out["text"] and "2026 | 412" in out["text"]


def test_documents_and_images_upload_and_become_sources(monkeypatch):
    client = TestClient(app_module.app)
    eid = store.create_engagement("Advancement", "o")
    monkeypatch.setattr(hic, "parse_upload", lambda name, data, mime="": {"text": f"Text read from {name}.", "method": "docx"})
    r = client.post(f"/api/engagements/{eid}/uploads", files={"file": ("brief.docx", b"PK..", "application/octet-stream")})
    assert r.status_code == 200 and r.json()["read_by"] == "this machine"
    src = transcripts.uploaded_sources(eid)
    assert src[-1]["text"] == "Text read from brief.docx." and src[-1]["kind"] == "document"


def test_a_document_that_cannot_be_read_says_why_and_text_still_works(monkeypatch):
    client = TestClient(app_module.app)
    eid = store.create_engagement("Advancement", "o")

    def down(*a, **k):
        raise hic.HicUnavailable("the local vision model is not answering")
    monkeypatch.setattr(hic, "parse_upload", down)
    r = client.post(f"/api/engagements/{eid}/uploads", files={"file": ("scan.pdf", b"%PDF-", "application/pdf")})
    assert r.status_code == 503 and "vision model" in r.json()["detail"] and "still work" in r.json()["detail"]
    r = client.post(f"/api/engagements/{eid}/uploads", files={"file": ("notes.txt", b"Donors want fewer asks.", "text/plain")})
    assert r.status_code == 200
    monkeypatch.setattr(hic, "parse_upload", lambda *a, **k: (_ for _ in ()).throw(ValueError("no readable text")))
    assert client.post(f"/api/engagements/{eid}/uploads", files={"file": ("blank.png", b"\x89PNG", "image/png")}).status_code == 422
    assert client.post(f"/api/engagements/{eid}/uploads", files={"file": ("app.exe", b"MZ", "application/octet-stream")}).status_code == 415


# ---- data packs (Part 2) ------------------------------------------------------------------------------------
LONG = " ".join(["Nurse staffing ratios and retention bonuses shaped hospital turnover in 2026."] * 30)


def _fake_hic(calls):
    def call(method, path, timeout, **kw):
        calls.append(path)
        if path == "/api/source-packs/healthcare":
            return {"sourceIds": ["hc_aha_news", "hc_ama_news", "hc_misc"]}
        if path == "/api/multi-search":
            return {"results": [
                {"source": "AHA News", "credibilityTier": 1, "items": [
                    {"title": "Hospitals expand nurse retention programs", "url": "https://www.aha.org/news/1", "date": "2026-10-02", "content": LONG}]},
                {"source": "AMA News", "credibilityTier": 2, "items": [
                    {"title": "Physician pay update", "url": "https://www.ama-assn.org/x", "date": "2026-09-01", "content": "Pay scales."}]},
                {"source": "Misc", "credibilityTier": 3, "items": [{"title": "Nurse staffing", "url": "http://insecure.example/x", "content": LONG}]},
            ]}
        raise AssertionError(path)
    return call


def test_pack_items_are_ranked_by_relevance_and_keep_only_secure_links(monkeypatch):
    calls = []
    monkeypatch.setattr(hic, "_call", _fake_hic(calls))
    items = hic.pack_items(["healthcare", "not_a_pack"], "nurse staffing retention")
    assert [i["url"] for i in items] == ["https://www.aha.org/news/1"]          # irrelevant and http:// items are left out
    assert items[0]["publisher"] == "AHA News" and items[0]["pack"] == "healthcare" and items[0]["date"] == "2026-10-02"
    assert calls == ["/api/source-packs/healthcare", "/api/multi-search"]


def test_research_collects_from_the_chosen_packs_before_the_web(monkeypatch):
    from ia_next import providers, studio
    calls = []
    monkeypatch.setattr(hic, "_call", _fake_hic(calls))
    monkeypatch.setattr(providers, "gemini_generate", lambda *a, **k: ("summary", None, {"candidates": [{"groundingMetadata": {
        "groundingChunks": [{"web": {"uri": "https://news.example/a", "title": "Web article"}}]}}]}))
    monkeypatch.setattr(studio, "_page_text", lambda url: (LONG, url))
    monkeypatch.setattr("ia_next.library.seed_sources", lambda *a, **k: [])
    eid = store.create_engagement("Nursing", "o")
    brief = {"goal": "nurse staffing retention", "scope": "US hospitals 2026", "audience": "CNO", "packs": ["healthcare"]}
    _, summary, sources = studio.research_lead(eid, brief, providers.Ledger(limit_usd=1))
    assert sources[0]["title"] == "AHA News: Hospitals expand nurse retention programs" and sources[0]["pack"] == "healthcare"
    assert sources[1]["url"] == "https://news.example/a" and "1 kept from data packs (Healthcare & Life Sciences 1; chosen by the agent; 3 of 3 sources searched" in summary


def test_research_without_hic_skips_the_packs_and_still_searches_the_web(monkeypatch):
    from ia_next import providers, studio

    def down(*a, **k):
        raise hic.HicUnavailable("HiC is not running, so this needs the suite")
    monkeypatch.setattr(hic, "_call", down)
    monkeypatch.setattr(providers, "gemini_generate", lambda *a, **k: ("summary", None, {"candidates": [{"groundingMetadata": {
        "groundingChunks": [{"web": {"uri": "https://news.example/a", "title": "Web article"}}]}}]}))
    monkeypatch.setattr(studio, "_page_text", lambda url: (LONG, url))
    monkeypatch.setattr("ia_next.library.seed_sources", lambda *a, **k: [])
    eid = store.create_engagement("Nursing", "o")
    _, summary, sources = studio.research_lead(eid, {"goal": "g", "scope": "s", "audience": "a", "packs": ["healthcare"]},
                                               providers.Ledger(limit_usd=1))
    assert [s["url"] for s in sources] == ["https://news.example/a"] and "data packs skipped: HiC is not running" in summary


def test_the_research_tool_passes_known_packs_into_the_brief(monkeypatch):
    from ia_next import agent, studio
    started = []
    monkeypatch.setattr(studio, "start_research_task", lambda eid, brief, budget, idem: (started.append(brief) or ("task_x", True)))
    args = {"engagement_title": "t", "engagement_id": "", "audience": "a", "goal": "g", "scope": "s", "structure": "st",
            "constraints": "c", "success": [], "budget_usd": 1.0, "new_research_confirmed": False, "packs": ["healthcare", "made_up"]}
    agent.execute_tool("start_research_report", args)
    assert started[0]["packs"] == ["healthcare"]
    spec = next(t for t in agent.TOOLS if t["name"] == "start_research_report")
    assert "packs" in spec["input_schema"]["required"] and "healthcare" in spec["description"]


def test_a_pack_whose_items_are_all_on_the_subject_still_returns_them(monkeypatch):
    # 28 Nov: every FinTech item named "stablecoin", "payments" and "banks", so no query word was "distinctive", every
    # score was 0 and the pack returned nothing; an item may also name its own outlet (a Google News site search)
    def call(method, path, timeout, **kw):
        if path.startswith("/api/source-packs/"):
            return {"sourceIds": ["hc_a", "hc_b"]}
        if path == "/api/multi-search":
            return {"results": [
                {"source": "Publishers via Google News", "credibilityTier": 2, "items": [
                    {"title": f"Banks test stablecoin payments {i}", "url": f"https://news.example/{i}", "date": "2026-11-2{i}",
                     "content": "stablecoin payments banks", "publisher": "Finextra Research"} for i in range(4)]},
                {"source": "B", "credibilityTier": 2, "items": [
                    {"title": "Stablecoin payments reach banks", "url": "https://news.example/b", "date": "2026-11-20",
                     "content": "stablecoin payments banks"}]}]}
        raise AssertionError(path)
    monkeypatch.setattr(hic, "_call", call)
    items = hic.pack_items(["healthcare"], "stablecoin payments banks", keep=10)
    assert len(items) == 5 and {i["publisher"] for i in items} == {"Finextra Research", "B"}
