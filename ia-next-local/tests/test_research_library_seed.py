"""Library pages in a research run (owner's rule, 27 Nov 2026): earlier Library data enters a run only when the person
ticked it on the plan card. Nothing from the firm's imported library or the second brain joins on its own; the fresh web
collection runs in full either way; a ticked page joins with its passages (never archived twice). The 26 Nov regression
this file first guarded (a Library page's passages overwrote the web results' variable) is still covered: the ticked
page and the web results both join."""
from ia_next import plan, providers, store, studio

RAW = {"candidates": [{"groundingMetadata": {"groundingChunks": [{"web": {"uri": "https://www.retaildive.com/ai-assistants", "title": "retaildive.com"}}]}}]}
LIB = {"url": "https://www.grocerydive.com/news/ai-shopping", "title": "Grocery Dive: AI shopping assistants",
       "text": "Grocers said shoppers used AI assistants to plan baskets. " * 20, "library": "L:articles/grocery-dive/a1.md",
       "publisher": "Grocery Dive", "date": "2026-11-10"}


def _common(monkeypatch):
    monkeypatch.setattr(providers, "gemini_generate", lambda *a, **k: ("summary", None, RAW))
    monkeypatch.setattr(studio, "_fetch", lambda uri: ("Retailers are adding AI assistants to customer service desks. " * 20, uri, "AI assistants at retailers"))
    monkeypatch.setattr("ia_next.secondbrain.archive_all", lambda *a, **k: {})
    monkeypatch.setattr("ia_next.secondbrain.known", lambda *a, **k: False)
    # if either automatic path were still called, its page would join the run
    monkeypatch.setattr("ia_next.library.seed_sources", lambda *a, **k: [dict(LIB)])
    monkeypatch.setattr("ia_next.secondbrain.reuse", lambda *a, **k: [dict(LIB, url="https://www.example.org/reused", wiki_path="lib/x.md", chunks=[], why="auto")])


def _brief(**kw):
    return dict({"goal": "AI shopping assistants in retail", "scope": "", "audience": "leadership",
                 "window": {"since": "", "until": "", "label": "any time"}}, **kw)


def test_no_library_page_joins_a_run_unless_the_person_ticked_it(monkeypatch):
    _common(monkeypatch)
    eid = store.create_engagement("Retail AI", "o")
    _, _summary, sources = studio.research_lead(eid, _brief(), providers.Ledger(limit_usd=1.0))
    urls = {s["url"] for s in sources}
    assert "https://www.retaildive.com/ai-assistants" in urls                   # fresh collection ran
    assert LIB["url"] not in urls and "https://www.example.org/reused" not in urls


def test_a_ticked_library_page_and_the_web_results_both_join(monkeypatch):
    _common(monkeypatch)
    page = {"title": LIB["title"], "url": LIB["url"], "text": LIB["text"], "publisher": "Grocery Dive", "date": "2026-11-10",
            "wiki_path": "articles/grocery-dive/a1.md", "evidence_id": "ev_lib1", "why": "you ticked it",
            "chunks": [("lib/articles/grocery-dive/a1.md#c0", "Grocers said shoppers used AI.")]}
    asked = []
    monkeypatch.setattr("ia_next.librarysearch.pages_by_evidence", lambda ids: asked.append(list(ids)) or [dict(page)])
    adopted = []
    monkeypatch.setattr("ia_next.secondbrain.adopt", lambda eid, src, path, chunks: adopted.append((path, chunks)))
    eid = store.create_engagement("Retail AI", "o")
    _, _summary, sources = studio.research_lead(eid, _brief(library_picks=["ev_lib1"]), providers.Ledger(limit_usd=1.0))
    urls = {s["url"] for s in sources}
    assert asked == [["ev_lib1"]]
    assert LIB["url"] in urls and "https://www.retaildive.com/ai-assistants" in urls
    assert adopted and adopted[0][0] == "lib/articles/grocery-dive/a1.md"
    assert next(s for s in sources if s["url"] == LIB["url"])["reused"] == "you ticked it"


def test_only_offered_pages_can_be_ticked_and_ticks_reach_the_research_brief():
    args = {"engagement_id": "e1", "_library_offer": [{"id": "ev1", "title": "A"}, {"id": "ev2", "title": "B"}]}
    out = plan.apply_options("start_research_report", args, {"library_picks": ["ev2", "ev9"]})
    assert out["library_picks"] == ["ev2"]
    assert "library_picks" not in plan.apply_options("start_research_report", args, {})      # nothing ticked, nothing used
    research = plan._research_args(dict(out, goal="AI in retail"), {}, "make a deck on AI in retail")
    assert research["library_picks"] == ["ev2"]


def test_an_empty_library_offers_nothing_without_searching(monkeypatch):
    called = []
    monkeypatch.setattr("ia_next.librarysearch.reuse_pages", lambda *a, **k: called.append(1) or [])
    assert plan.library_offer({"goal": "AI in retail"}, {"request": "research AI in retail"}) == []
    assert called == []
