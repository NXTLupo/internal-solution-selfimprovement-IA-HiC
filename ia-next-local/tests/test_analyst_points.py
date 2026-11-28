"""Speed (owner's choice 27 Nov 2026, "overlap and cut typing"): the Analyst names where a quote starts (its first words)
and how many whole sentences it runs, and code copies the quote from the passage. On this card the model writes about
22 tokens a second and the quotes were about half of what it wrote. Old-style findings that carry a full quote are
taken as before. Nothing reaches a model server."""
import json

from ia_next import providers, secondbrain, store, studio

PASSAGE = ("Intro to the survey. Partners keep the final slate decision in every search we studied. They review AI "
           "rankings weekly. Dr. Lee said the U.S. firms moved first. End of the passage.")


def test_the_quote_runs_from_its_first_words_for_the_sentences_named():
    assert studio.expand_quote("Partners keep the final slate", 1, [PASSAGE]) == \
        "Partners keep the final slate decision in every search we studied."
    assert studio.expand_quote("partners  keep the FINAL slate", 2, ["other text.", PASSAGE]) == \
        "Partners keep the final slate decision in every search we studied. They review AI rankings weekly."


def test_words_from_inside_a_sentence_give_the_whole_sentence():
    assert studio.expand_quote("the final slate decision in", 1, [PASSAGE]).startswith("Partners keep")


def test_a_start_no_passage_holds_gives_nothing():
    assert studio.expand_quote("AI replaces every partner", 1, [PASSAGE]) == ""
    assert studio.expand_quote("too short", 1, [PASSAGE]) == ""
    assert studio.expand_quote("Partners keep the final slate", "x", [PASSAGE]).endswith("we studied.")   # bad count: one


def test_the_schema_asks_for_a_start_not_a_quote():
    item = studio.ANALYST_POINT_SCHEMA["properties"]["findings"]["items"]
    assert "quote" not in item["properties"] and {"quote_start", "sentences", "about"} <= set(item["required"])
    assert item["properties"]["sentences"]["enum"] == [1, 2, 3]


def test_the_analyst_copies_each_quote_from_the_passage(monkeypatch):
    eid = store.create_engagement("Search", "o")
    src = {"id": "S1", "title": "Hunt Scanlon", "url": "https://huntscanlon.com/ai", "text": PASSAGE}
    chunks = [{"source_id": "S1", "title": "Hunt Scanlon", "pointer": "lib/ev1#c0", "text": PASSAGE}]
    monkeypatch.setattr(secondbrain, "material", lambda e, s, o, budget: (chunks, {"full_coverage": True, "chunks_used": 1, "chunks_available": 1}))
    monkeypatch.setattr("ia_next.config.SCOPE_CHECK", False, raising=False)
    seen = {}

    def fake(model, system, messages, ledger, **kw):
        seen["schema"] = kw.get("json_schema")
        seen["system"] = system
        return json.dumps({"findings": [
            {"claim": "Partners own the slate", "quote_start": "Partners keep the final slate decision", "sentences": 1,
             "source_id": "S1", "claim_type": "SUPPORTED_FACT", "about": "search partners"},
            {"claim": "Invented", "quote_start": "AI replaces every partner in search", "sentences": 1,
             "source_id": "S1", "claim_type": "SUPPORTED_FACT", "about": "partners"}]}), None, None
    monkeypatch.setattr(providers, "claude", fake)
    _, _summary, kept = studio.analyst(eid, {"goal": "g", "scope": "s"}, [src], providers.Ledger(limit_usd=1))
    assert seen["schema"] is studio.ANALYST_POINT_SCHEMA and "quote_start" in seen["system"]
    assert len(kept) == 1 and kept[0]["quote"] == "Partners keep the final slate decision in every search we studied."
    assert kept[0]["pointer"] == "lib/ev1#c0" and "quote_start" not in kept[0] and "sentences" not in kept[0]


def test_new_sources_are_filed_in_the_library_with_passage_pointers():
    eid = store.create_engagement("Search", "o")
    text = "Partners keep the final slate decision.\n\n" + "Firms review AI rankings weekly. " * 60
    store.add_evidence(eid, "S1", "https://x.example/a", "A page", text)
    got = secondbrain.file_locally(eid, [{"id": "S1", "title": "A page", "text": text, "url": "https://x.example/a"}])
    assert got["S1"].startswith("lib/")
    chunks, report = secondbrain.material(eid, [{"id": "S1", "title": "A page", "text": text, "url": "https://x.example/a"}])
    assert report["via"]["S1"] == "manifest" and chunks and chunks[0]["pointer"].startswith("lib/")
    hit = secondbrain.passage(eid, chunks[0]["pointer"])
    assert hit["text"] == chunks[0]["text"]                                  # a citation opens its passage


def test_reddit_posts_read_in_a_run_are_filed_in_the_library_not_sent_to_hic(monkeypatch):
    """Timed run 28 Nov: 26 Reddit posts were left out of the Library filing, so the Analyst step sent each to HiC one by
    one (196 s, card idle). A post with no evidence row yet gets one and is filed with passage pointers."""
    from ia_next import hic
    calls = []
    monkeypatch.setattr(hic, "_call", lambda method, path, timeout, **kw: calls.append(path) or {})
    eid = store.create_engagement("Retail", "o")
    post = {"id": "S5", "kind": "social", "title": "r/retail: AI assistant ruined my order", "url": "https://reddit.com/r/retail/x",
            "text": "The assistant picked the wrong size twice and support could not see the chat. " * 20}
    got = secondbrain.file_locally(eid, [post])
    assert got["S5"].startswith("lib/") and secondbrain.known(eid, post)
    chunks, report = secondbrain.material(eid, [post])
    assert report["via"]["S5"] == "manifest" and chunks[0]["pointer"].startswith("lib/")
    assert not any("write-article" in p for p in calls)
