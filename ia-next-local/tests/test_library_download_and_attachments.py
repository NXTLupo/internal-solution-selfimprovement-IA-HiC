"""Owner, 28 Nov: "Where did the files I selected go? They aren't appearing in my chat message as attached" and "I want
the ability to download articles, transcripts of videos, etc., directly from the library"."""
import csv
import io
import json
import os
import zipfile

import pytest
from fastapi.testclient import TestClient

from ia_next import app as app_mod
from ia_next import attachments, librarydownload, libraryview, store, transcripts


# ---- attachments: a file attached again is fresh, and the cap never drops the newest files -------------------------
def test_a_repeated_file_is_kept_once_and_marked_fresh_if_any_copy_is():
    got = attachments._merged([{"engagement_id": "e1", "source_id": "s1", "fresh": False},
                               {"engagement_id": "e1", "source_id": "S2", "fresh": False},
                               {"engagement_id": "e1", "source_id": "S1", "fresh": True},
                               {"engagement_id": "e1", "source_id": "bad"}, "not a dict"])
    assert got == [("e1", "S1", True), ("e1", "S2", False)]


def test_the_cap_keeps_fresh_files_first_then_the_latest_of_the_rest():
    old = [{"engagement_id": "e1", "source_id": f"S{i}", "fresh": False} for i in range(1, 41)]
    new = [{"engagement_id": "e1", "source_id": f"S{i}", "fresh": True} for i in range(100, 105)]
    got = attachments._merged(old + new)
    assert len(got) == attachments.MAX_FILES
    assert [s for _, s, f in got if f] == ["S100", "S101", "S102", "S103", "S104"]     # the files just attached
    kept_old = [s for _, s, f in got if not f]
    assert kept_old == [f"S{i}" for i in range(16, 41)]                                 # the latest of the earlier ones


def test_verified_keeps_a_newly_attached_file_in_a_long_conversation():
    eid = store.create_engagement("Interviews (attach)", "o")
    ids = [transcripts.add_text_source(eid, f"student {i}.txt", f"Student {i} drafts with an assistant and checks every source.",
                                       "document") for i in range(35)]
    raw = [{"engagement_id": eid, "source_id": s, "fresh": False} for s in ids[:34]] + \
          [{"engagement_id": eid, "source_id": ids[0], "fresh": True}, {"engagement_id": eid, "source_id": ids[34], "fresh": True}]
    out = attachments.verified(raw)
    fresh = {f["source_id"] for f in out if f["fresh"]}
    assert fresh == {ids[0], ids[34]} and len(out) <= attachments.MAX_FILES
    assert len({f["source_id"] for f in out}) == len(out)                                # each file once


# ---- the Library: one source as txt, md, docx, pdf; picked sources as a zip ---------------------------------------
def _source(title="Students check AI answers against the textbook", text=None, url="https://ihe.example/check"):
    eid = store.create_engagement("Library downloads", "o")
    p = store.safe_path(eid, "results/sources.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    body = text or ("Transcript of studentE.MOV.\n\n[00:00] I use it to teach me a math concept, then I check my answers in the book.\n\n"
                    "[01:28] I take a picture of the problem and upload it.")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"sources": [{"id": "S1", "url": url, "title": title, "text": body, "publisher": "Inside Higher Ed",
                                "date": "2026-11-20", "pack": "higher_ed"}]}, fh)
    store.add_evidence(eid, "S1", url, title, body)
    ev = store.conn().execute("SELECT id FROM evidence WHERE engagement_id = ? AND source_id = 'S1'", (eid,)).fetchone()["id"]
    return eid, ev, body


def test_text_and_markdown_open_with_the_origin_and_keep_the_words_and_time_marks():
    _, ev, body = _source()
    data, name, media = librarydownload.one(ev, "txt")
    txt = data.decode("utf-8")
    assert name == "Students-check-AI-answers-against-the-textbook.txt" and media.startswith("text/plain")
    lines = txt.splitlines()
    assert lines[0] == "Students check AI answers against the textbook"
    assert "Inside Higher Ed · 2026-11-20" in lines[1] and "https://ihe.example/check" in txt and "Collected in Library downloads" in txt
    assert "[00:00] I use it to teach me a math concept, then I check my answers in the book." in txt     # unchanged, marks kept
    md = librarydownload.one(ev, "md")[0].decode("utf-8")
    assert md.startswith("# Students check AI answers against the textbook\n") and "<https://ihe.example/check>" in md
    assert "[01:28] I take a picture of the problem and upload it." in md


def test_the_whole_text_is_downloaded_not_the_reading_panes_first_60000_characters():
    long = "\n\n".join(f"Paragraph {i}: " + "words " * 40 for i in range(400))
    _, ev, _ = _source(title="A very long report", text=long, url="https://long.example/r")
    assert len(libraryview.item(ev)["text"]) == 60_000
    txt = librarydownload.one(ev, "txt")[0].decode("utf-8")
    assert "Paragraph 399:" in txt


def test_word_reopens_with_the_title_and_paragraphs():
    from docx import Document
    _, ev, _ = _source()
    data, name, media = librarydownload.one(ev, "docx")
    assert name.endswith(".docx") and "wordprocessingml" in media
    d = Document(io.BytesIO(data))
    texts = [p.text for p in d.paragraphs]
    assert texts[0] == "Students check AI answers against the textbook"
    assert any(t.startswith("[00:00] I use it to teach me") for t in texts)


def test_pdf_prints_the_page_through_the_renderer(monkeypatch):
    from ia_next import career
    seen = {}
    monkeypatch.setattr(career, "pdf_bytes", lambda doc: seen.setdefault("html", doc) and b"%PDF-1.7 fake")
    _, ev, _ = _source()
    data, name, media = librarydownload.one(ev, "pdf")
    assert data.startswith(b"%PDF") and name.endswith(".pdf") and media == "application/pdf"
    assert "@page{size:816px 1056px" in seen["html"] and "[00:00] I use it to teach me" in seen["html"]
    assert "<script" not in seen["html"].lower()


def test_an_unknown_format_or_source_is_refused():
    _, ev, _ = _source()
    with pytest.raises(ValueError):
        librarydownload.one(ev, "exe")
    with pytest.raises(librarydownload.NotFound):
        librarydownload.one("ev_missing", "txt")


def test_picked_sources_download_as_a_zip_of_markdown_files_with_an_index():
    _, a, _ = _source(title="Same title", url="https://a.example/1")
    _, b, _ = _source(title="Same title", url="https://b.example/2")
    data, name = librarydownload.bundle([a, b, a, "ev_missing"])
    assert name == "library-2-sources.zip"
    z = zipfile.ZipFile(io.BytesIO(data))
    files = sorted(z.namelist())
    assert files == ["Same-title-2.md", "Same-title.md", "sources.csv"]                 # no file overwrites another
    rows = list(csv.reader(io.StringIO(z.read("sources.csv").decode("utf-8"))))
    assert rows[0][:3] == ["title", "publisher", "date"] and len(rows) == 3
    assert {r[3] for r in rows[1:]} == {"https://a.example/1", "https://b.example/2"}
    with pytest.raises(ValueError):
        librarydownload.bundle([])


def test_the_endpoints_serve_files_with_their_names():
    _, ev, _ = _source()
    c = TestClient(app_mod.app)
    r = c.get(f"/api/library/item/{ev}/download/md")
    assert r.status_code == 200 and "attachment;" in r.headers["content-disposition"]
    assert "Students-check-AI-answers-against-the-textbook.md" in r.headers["content-disposition"]
    assert c.get(f"/api/library/item/{ev}/download/exe").status_code == 400
    assert c.get("/api/library/item/ev_missing/download/txt").status_code == 404
    assert c.get(f"/api/library/item/{ev}/download/pdf").status_code == 502                # no renderer in tests: said, not a 500
    z = c.post("/api/library/download", json={"ids": [ev]})
    assert z.status_code == 200 and z.headers["content-type"] == "application/zip"
    assert c.post("/api/library/download", json={"ids": ["ev_missing"]}).status_code == 404


# ---- Select all / Select none (owner, 28 Nov: "because there are so many files") ----------------------------------
def _many(n, word):
    eid = store.create_engagement(f"Many {word}", "o")
    p = store.safe_path(eid, "results/sources.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    rows = [{"id": f"S{i}", "url": f"https://{word}.example/{i}", "title": f"{word} page {i}", "text": f"{word} body text {i}. " * 10,
             "publisher": "Pub", "date": "2026-11-20", "pack": ""} for i in range(1, n + 1)]
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"sources": rows}, fh)
    for s in rows:
        store.add_evidence(eid, s["id"], s["url"], s["title"], s["text"])
    return eid


def test_select_all_matching_returns_every_match_not_just_the_rows_shown():
    _many(75, "zebracoop")
    shown = libraryview.search("zebracoop", limit=60)
    assert len(shown["items"]) == 60 and shown["total"] == 75
    got = libraryview.matching_ids("zebracoop")
    assert len(got["ids"]) == 75 and got["total"] == 75 and got["capped"] is False
    assert set(got["ids"]) >= {it["id"] for it in shown["items"]}
    r = TestClient(app_mod.app).get("/api/library/ids", params={"q": "zebracoop"})
    assert r.status_code == 200 and len(r.json()["ids"]) == 75


def test_adding_more_than_forty_keeps_every_pick_in_one_call():
    _many(55, "quaggacoop")
    target = store.create_engagement("Target for many", "o")
    ids = libraryview.matching_ids("quaggacoop")["ids"]
    out = libraryview.add(ids, target)
    assert len(out["added"]) == 55 and out["skipped"] == 0                    # the old cap kept 40 and said nothing


def test_the_library_page_has_a_select_all_toggle_and_adds_in_turns():
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    lib = js[js.index("function openLibrary()"):]
    assert "selWord.textContent = all ? 'Select none' : 'Select all';" in lib and "selBox.indeterminate" in lib
    assert "/api/library/ids?" in lib and "Select all ${" in lib
    assert "ids.slice(i, i + 100)" in lib                                      # a large pick goes in turns of 100


# ---- the page: waiting files are drawn in the message box --------------------------------------------------------
def test_the_page_draws_waiting_files_in_the_message_box_and_downloads_from_the_library():
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    assert "function paintAttached()" in js and "function detachFile(" in js and "function showSentFiles()" in js
    # recordAttachments paints the chips; a file still waiting is not attached twice
    rec = js[js.index("function recordAttachments("):js.index("function detachFile(")]
    assert "paintAttached()" in rec and "waiting.has(" in rec
    # an unsent files item is a hidden placeholder in the conversation, its line appears when sent
    fe = js[js.index("function filesEl(item)"):js.index("function showSentFiles()")]
    assert "every((f) => f.fresh)" in fe and "hidden: true" in fe
    send = js[js.index("const sent = files.filter((f) => f.fresh);"):js.index("// ---- composer")]
    assert "showSentFiles()" in send and "f.fresh = true" in send                          # put back if the message fails
    assert "/api/library/item/${encodeURIComponent(d.id)}/download/${fmt}" in js and "'/api/library/download'" in js
