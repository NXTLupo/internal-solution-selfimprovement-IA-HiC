"""A data pack and Web search selected together (owner, 29 Nov: "what happens when both a data pack and web search are
selected with a user query? It seems the web tool was prioritized. Maybe the web results should show first, then the deep
research should begin? Everything should get stored/chunked/wiki/manifested/remembered")."""
import time
from types import SimpleNamespace

from ia_next import agent, plan, providers, store, webanswer, webfiling

GOT = {"reply": "Research pp405 news, the last 7 days:\n\n1. PP405 trial [Pub](https://x.example/a)", "items": [
    {"title": "Is PP405 Safe?", "url": "https://x.example/a", "publisher": "X", "date": "2026-11-24"}],
       "media": [], "window": {}, "stories": [{"title": "Is PP405 Safe?", "url": "https://x.example/a"}], "videos": [],
       "head": "Research pp405 news, the last 7 days", "foot": "Read 53 results."}


def test_research_words_start_deep_research_and_lookups_do_not():
    for s in ("give me the latest research on pp405", "what do the clinical trials say about PP405?", "studies on minoxidil",
              "evidence for low-dose finasteride"):
        assert webanswer.research_intent(s), s
    for s in ("what's the weather in Boston", "today's top stories", "latest news on the election", "bitcoin price"):
        assert not webanswer.research_intent(s), s


def test_with_a_pack_the_web_answer_is_followed_by_deep_research_built_on_its_pages(monkeypatch):
    calls, order = [], []
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: calls.append((name, dict(args))) or
                        {"plan": "proposed", "plan_id": "plan_deep1", "started": False})
    monkeypatch.setattr(webfiling, "keep", lambda said, got, focus="", conversation="", archive=True: order.append(("filed", focus)))
    monkeypatch.setattr(plan, "get", lambda pid: {"status": "proposed"})
    monkeypatch.setattr(plan, "start", lambda pid, **k: order.append(("started", pid)))
    held = []
    got = dict(GOT)
    out = agent.deep_after_web("c1", "give me the latest research on pp405", "give me the latest research on pp405", got,
                               {"packs": ["mens_health"], "focus": ""}, begin=held.append)
    name, args = calls[0]
    assert name == "start_research_report" and args["packs"] == ["mens_health"] and out["plan_id"] == "plan_deep1"
    eng = store.get_engagement(out["eid"])
    assert eng and eng["settings"].get("packs") == ["mens_health"]                       # a new engagement keeps the pack
    assert "Deep research with Men's Health begins on the card below" in got["foot"]
    held[0]()                                                                           # the background step, run here
    assert order == [("filed", out["eid"]), ("started", "plan_deep1")]                  # pages filed first, then the run


def test_a_card_already_started_is_left_as_it_is(monkeypatch):
    started = []
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: {"plan": "started", "plan_id": "plan_deep2", "started": True})
    monkeypatch.setattr(webfiling, "keep", lambda *a, **k: None)
    monkeypatch.setattr(plan, "get", lambda pid: {"status": "running"})
    monkeypatch.setattr(plan, "start", lambda pid, **k: started.append(pid))
    held = []
    eid = store.create_engagement(f"Focus {time.time_ns()}", "o")
    out = agent.deep_after_web("c2", "studies on minoxidil", "studies on minoxidil", dict(GOT), {"packs": ["mens_health"], "focus": eid},
                               begin=held.append)
    held[0]()
    assert out["eid"] == eid and started == []                                          # the focused engagement, no second start


def test_a_lookup_with_a_pack_gets_a_one_tap_offer_and_no_pack_changes_nothing(monkeypatch):
    monkeypatch.setattr(agent, "execute_tool", lambda *a: (_ for _ in ()).throw(AssertionError("no plan expected")))
    out = agent.deep_after_web("c3", "latest on pp405", "latest on pp405", dict(GOT), {"packs": ["mens_health"], "focus": ""})
    assert out["suggest"] == [{"label": "Deep research with Men's Health", "text": "#research latest on pp405", "send": True}]
    assert agent.deep_after_web("c3", "studies on pp405", "studies on pp405", dict(GOT), {"packs": [], "focus": ""}) is None


def test_the_turn_shows_the_web_answer_then_the_research_card(monkeypatch):
    monkeypatch.setattr(providers, "claude", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model call expected")))
    monkeypatch.setattr(webanswer, "answer", lambda q, ledger=None, **kw: dict(GOT))
    monkeypatch.setattr(agent, "execute_tool", lambda name, args: {"plan": "proposed", "plan_id": "plan_deep3", "started": False})
    monkeypatch.setattr(webfiling, "keep", lambda *a, **k: None)
    monkeypatch.setattr(webfiling, "keep_later", lambda *a, **k: (_ for _ in ()).throw(AssertionError("filed by the deep step")))
    monkeypatch.setattr(plan, "get", lambda pid: None)
    conv = agent.Conversation(f"conv_deep_{time.time_ns()}")
    said = "give me the latest research on pp405"
    tok = store.TURN.set({"request": said, "focus": "", "packs": ["mens_health"], "web": True, "conversation": conv.id})
    try:
        out = agent._turn(conv.id, conv, said, providers.claude)
    finally:
        store.TURN.reset(tok)
    assert [t["tool"] for t in out["trace"]] == ["web_answer", "start_research_report"]
    assert out["trace"][1]["output"]["plan_id"] == "plan_deep3" and "begins on the card below" in out["trace"][0]["output"]["foot"]
    assert out["trace"][1]["output"]["begins"] is True
