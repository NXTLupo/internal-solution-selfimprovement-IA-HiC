"""Web answers kept (owner, 28 Nov 2026): the pages behind a web answer are read, stored, cut into Library passages, listed
with the engagement's sources, noted in its memory, and found again when chat recalls the subject."""
from ia_next import librarysearch, secondbrain, store, webfiling

ANSWER = {"reply": "1. Shopify will report its fourth-quarter results on February 11. [Reuters, 20 Nov 2026](https://news.example/shop)",
          "items": [{"title": "Shopify to report fourth-quarter results on February 11", "url": "https://news.example/shop",
                     "publisher": "Reuters", "date": "2026-11-20", "snippet": "Shopify said it will report results on February 11."},
                    {"title": "Shopify investor day recap", "url": "https://news.example/recap", "publisher": "CNBC",
                     "date": "2026-11-18", "snippet": "Shopify's merchant tools and earnings outlook."}]}
PAGE = ("Shopify Inc said on Thursday it will report its fourth-quarter and full-year results on February 11, before the "
        "market opens, followed by a conference call with analysts. The commerce software company also said merchants on its "
        "platform set a holiday sales record. ") * 3


def _read(url):
    return {"ok": True, "text": PAGE} if url.endswith("/shop") else {"ok": False, "text": ""}


def test_a_web_answers_pages_are_filed_indexed_listed_and_noted():
    eid = store.create_engagement("Commerce watch", "Shopify")
    got = webfiling.keep("When is Shopify's next earnings call?", ANSWER, focus=eid, read=_read, archive=False)
    assert got == {"engagement": eid, "filed": 2, "read_in_full": 1, "already": 0}
    hits = store.search_evidence("Shopify fourth-quarter results conference call", engagement_id=eid)
    assert hits and hits[0]["url"] == "https://news.example/shop" and "conference call" in hits[0]["text"]     # the page itself
    ev = hits[0]["id"]
    assert librarysearch.page_chunks(ev)                                                    # cut into Library passages
    listed = {s["id"]: s for s in secondbrain.all_sources(eid)}
    assert listed[webfiling.source_id("https://news.example/shop")]["web_answer"] is True   # in the engagement's sources
    notes = [r["text"] for r in store.conn().execute("SELECT text FROM memory_notes WHERE tier = 'engagement' AND scope = ?", (eid,))]
    assert any("Shopify" in n and "Web answer" in n for n in notes)                         # and its memory
    again = webfiling.keep("When is Shopify's next earnings call?", ANSWER, focus=eid, read=_read, archive=False)
    assert again["filed"] == 0 and again["already"] == 2                                    # asked twice: kept once


def test_with_no_engagement_in_focus_the_pages_go_to_web_answers():
    got = webfiling.keep("Shopify earnings date", ANSWER, focus="", read=_read, archive=False)
    e = store.get_engagement(got["engagement"])
    assert e["title"] == webfiling.WEB_ENGAGEMENT and got["filed"] + got["already"] == 2
    assert webfiling.engagement_for("") == got["engagement"]                                # one such engagement, reused


def test_chat_recall_finds_a_kept_web_answer(monkeypatch):
    from ia_next import agent
    from ia_next import attachments
    eid = store.create_engagement("Commerce watch 2", "Shopify")
    webfiling.keep("When is Shopify's next earnings call?", ANSWER, focus=eid, read=_read, archive=False)
    monkeypatch.setattr(attachments, "current", lambda: {"selection": None, "focus": eid, "files": []})
    monkeypatch.setattr(secondbrain, "recall", lambda q, engagement="": [])
    out = agent._recall({"query": "Shopify fourth-quarter results date"})
    assert any(e["url"] == "https://news.example/shop" for e in out["evidence"])


def test_a_reply_that_corrects_itself_shows_only_the_correction():
    from ia_next import agent
    reply = ("Yes. The next EU AI Act deadline, December 2, 2026, has already passed (today is November 28, 2026, so it is "
             "still ahead by about a week).\n\nWait, let me correct that: today is November 28, 2026, so the December 2, 2026 "
             "deadline has not passed yet.\n\nSources:\n- [Tech Times, 11 Nov 2026](https://news.example/a)")
    out = agent.drop_self_correction(reply, {})
    assert out.reply.startswith("Today is November 28, 2026, so the December 2, 2026 deadline has not passed yet.")
    assert "already passed" not in out.reply and "Wait" not in out.reply and "Sources:" in out.reply
    assert agent.drop_self_correction("Walmart began rolling out a shopping assistant.\n\nActually useful detail.", {}) is None


def test_this_weeks_leaves_no_stray_letter_in_the_topic():
    from ia_next import webanswer
    assert webanswer.topic("Search the web for this week's announcements about agentic checkout.") == "announcements agentic checkout"


def test_recall_returns_the_note_of_an_earlier_web_answer(monkeypatch):
    from ia_next import agent, attachments
    webfiling.keep("When is Shopify's next earnings call?", ANSWER, focus="", read=_read, archive=False)
    monkeypatch.setattr(attachments, "current", lambda: {"selection": None, "focus": "", "files": []})
    monkeypatch.setattr(secondbrain, "recall", lambda q, engagement="": [])
    out = agent._recall({"query": "Shopify earnings call date"})
    assert any("Shopify" in n["text"] and n["when"] for n in out["earlier_web_answers"])
