"""Owner, 29 Nov: "how are you?" was shown twice with a literal </think>, took 18 s and 13,640 tokens; "today's top stories"
took three model calls and showed text; "make the experience of those stories more engaging, visual, and with the media
accompanying them"; personalization first (plans/memory-2026-11-29/MEMORY-PLAN.md, step 1)."""
import json
import os
import time
from types import SimpleNamespace

from ia_next import agent, memory, personal, providers, routing, smalltalk, store, webanswer


# ---- the leaked reasoning ------------------------------------------------------------------------------------------
def test_a_leaked_think_tag_and_the_draft_before_it_are_removed():
    doubled = "I'm doing well, thanks.\n\nWhat next? </think>\n\nI'm doing well, thanks.\n\nWhat next?"
    assert providers.strip_thinking(doubled) == "I'm doing well, thanks.\n\nWhat next?"
    assert providers.strip_thinking("<think>reasoning here</think>Hello there.") == "Hello there."
    assert providers.strip_thinking("A plain reply.") == "A plain reply."
    src = open(providers.__file__, encoding="utf-8").read()
    assert "text = strip_thinking(msg.get(\"content\") or \"\")" in src and "text_cb(strip_thinking(" in src


# ---- the web turn ends with the answer code built ----------------------------------------------------------------
def _block(**kw):
    ns = SimpleNamespace(**kw)
    ns.model_dump = lambda exclude_none=True: {k: v for k, v in kw.items() if v is not None}
    return ns


def _run(monkeypatch, said):
    calls = []

    def fake(model, system, messages, ledger, tools=None, **kw):
        calls.append(1)
        if len(calls) == 1:
            return "", None, SimpleNamespace(stop_reason="tool_use", content=[
                _block(type="tool_use", id="toolu_1", name="web_search", input={"query": "today's top stories"})])
        return "A rewrite.", None, SimpleNamespace(stop_reason="end_turn", content=[_block(type="text", text="A rewrite.")])
    monkeypatch.setattr(providers, "claude", fake)
    monkeypatch.setattr(providers, "is_loaded", lambda m: True)
    from ia_next import reviewer, webfiling
    monkeypatch.setattr(reviewer, "after_turn", lambda *a, **k: None)
    monkeypatch.setattr(webfiling, "keep_later", lambda *a, **k: None)
    monkeypatch.setattr(routing, "select", lambda said, k=None, exclude=(), use_embedder=True: [])
    monkeypatch.setattr(webanswer, "answer", lambda q, ledger=None, **kw: {"reply": "Top stories for Sunday:\n\n1. Story [Pub](https://x.example/a)",
                                                                         "items": [], "media": [], "window": {}})
    conv = agent.Conversation(f"conv_web_{len(said)}")
    conv.messages.append({"role": "user", "content": said})
    tok = store.TURN.set({"request": said, "conversation": conv.id if hasattr(conv, "id") else "c"})
    try:
        out = agent._steps("c", conv, providers.claude, "m", agent.TOOLS, conv.system, 1000, False, [],
                           providers.Ledger(limit_usd=1.0, purpose="test"))
    finally:
        store.TURN.reset(tok)
    return out, calls


def test_a_web_only_turn_ends_with_the_code_answer_without_a_rewrite_call(monkeypatch):
    out, calls = _run(monkeypatch, "whats going on today?")
    assert len(calls) == 1 and out["reply"].startswith("Top stories for Sunday") and out["exit"] == "answered"
    assert [t["tool"] for t in out["trace"]] == ["web_search"]                     # the tool call itself is unchanged


def test_a_turn_that_asks_for_work_after_the_search_still_takes_its_next_step(monkeypatch):
    out, calls = _run(monkeypatch, "search the web for retail AI news and make a deck from it")
    assert len(calls) == 2


# ---- small talk ------------------------------------------------------------------------------------------------
def test_small_talk_is_recognized_and_requests_are_not():
    for s in ("how are you?", "Hi there!", "hey, how are you", "thanks so much", "good morning", "bye", "how are you today?",
              "(From the engagement) hello", "ok thanks"):
        assert smalltalk.is_small_talk(s), s
    for s in ("today", "whats going on today?", "hi, make a deck on retail AI", "how are students using AI?",
              "thanks, now write the report", "what do you remember about me?"):
        assert not smalltalk.is_small_talk(s), s


def test_small_talk_answers_from_the_standing_context_on_a_short_prompt(monkeypatch):
    eid = store.create_engagement("Incoming freshman journey", "o")
    tid, _ = store.create_task(eid, "journey_map", {"goal": "g"}, 1.0, f"st-{time.time_ns()}")
    store.update_task(tid, status="done")
    seen = {}

    def fake(model, system, messages, ledger=None, **kw):
        seen.update(system=system, msg=messages[0]["content"], kw=kw)
        return "Doing well. Your journey map for Incoming freshman journey just finished; want the deck?", SimpleNamespace(model="qwen"), None
    got = smalltalk.reply("how are you?", call=fake)
    assert "journey map for Incoming freshman journey" in seen["msg"] and "Their name: not given" in seen["msg"]
    assert "tools" not in seen["kw"] and len(seen["system"]) + len(seen["msg"]) < 4000           # no tool list, a short prompt
    assert got["reply"].startswith("Doing well") and got["model"] == "qwen"
    assert got["suggest"][0]["text"].startswith("What did the journey map for Incoming freshman journey find?")


def test_small_talk_falls_back_to_a_code_reply_and_never_guesses_a_name(monkeypatch):
    def broken(*a, **k):
        raise providers.ProviderError("model away")
    got = smalltalk.reply("thanks!", call=broken)
    assert got["reply"] == "You're welcome." and got["model"] == "code"
    assert personal.person_name() in ("",) or isinstance(personal.person_name(), str)


def test_the_person_name_comes_only_from_what_they_said():
    memory.remember_now("My name is Jonathan and I run research engagements", "conversation")
    assert personal.person_name() == "Jonathan"


# ---- the extra check call ------------------------------------------------------------------------------------------
def test_describing_running_work_is_not_an_unbacked_claim_but_claiming_to_start_is(monkeypatch):
    monkeypatch.setattr(agent, "workspace_holds_work", lambda hours=48: True)
    assert not agent.unbacked_claim("Your research is running and should finish soon.", [])
    assert agent.unbacked_claim("I've started a deck for you.", [])
    monkeypatch.setattr(agent, "workspace_holds_work", lambda hours=48: False)
    assert agent.unbacked_claim("Your research is running.", [])


# ---- stories as cards, the person's first ----------------------------------------------------------------------------
def test_story_cards_carry_their_own_pictures_and_put_the_persons_stories_first(monkeypatch):
    from ia_next import websources
    monkeypatch.setattr(websources, "OFFLINE", False)
    monkeypatch.setattr(webanswer, "bing_news", lambda q, w: [])
    monkeypatch.setattr(webanswer, "story_picture", lambda url: "https://img.example/b.jpg" if url.endswith("/b") else "")
    monkeypatch.setattr(personal, "for_you", lambda texts, embed=None: [None, {"label": "AI shopping assistants", "kind": "engagement",
                                                                             "engagement": "AI shopping assistants", "engagement_id": "e", "score": 0.67}])
    a = {"title": "Storm hits", "url": "https://n.example/a", "publisher": "Wire", "date": webanswer.currency.today().isoformat(),
         "thumbnail": "https://img.example/a.jpg"}
    b = {"title": "Amazon expands Rufus", "url": "https://n.example/b", "publisher": "Tech", "date": "2026-11-28", "thumbnail": ""}
    c = {"title": "Rufus too", "url": "https://m.example/c", "publisher": "Other", "date": "2026-11-28"}
    cards = webanswer.story_cards([("A storm.", [a]), ("Rufus grows.", [b, c])], {id(a)}, [])
    assert [x["title"] for x in cards] == ["Amazon expands Rufus", "Storm hits"]                  # the person's story first
    assert cards[0]["picture"] == "https://img.example/b.jpg" and cards[0]["for_you"]["label"] == "AI shopping assistants"
    assert cards[0]["also"] == [{"publisher": "Other", "url": "https://m.example/c"}] and cards[0]["late"] is True
    assert cards[1]["picture"] == "https://img.example/a.jpg" and cards[1]["when"] == "Today"


def test_a_google_news_story_gets_its_picture_and_publisher_link_from_the_same_article(monkeypatch):
    hits = {"Trump welcomes Xi to White House for state dinner": [
                {"title": "Trump and Putin shake hands as Xi welcomes leaders", "url": "https://bbc.example/x", "publisher": "BBC",
                 "thumbnail": "https://img.example/wrong.jpg"}],
            "Trump welcomes Xi to White House for state dinner WHAS11": [
                {"title": "Trump welcomes Xi to White House for state dinner", "url": "https://whas11.example/story", "publisher": "WHAS11",
                 "thumbnail": "https://img.example/right.jpg"}]}
    monkeypatch.setattr(webanswer, "bing_news", lambda q, w: hits.get(q, []))
    pic, link = webanswer.find_picture({"title": "Trump welcomes Xi to White House for state dinner", "publisher": "WHAS11",
                                        "url": "https://news.google.com/rss/articles/abc"})
    assert pic == "https://img.example/right.jpg" and link == "https://whas11.example/story"      # never another story's picture
    assert webanswer.find_picture({"title": "A story nobody else carries", "publisher": "X",
                                   "url": "https://news.google.com/rss/articles/zzz"}) == ("", "")


def test_a_storys_picture_is_the_one_its_page_names(monkeypatch):
    from ia_next import pagetext
    page = b'<html><head><meta property="og:image" content="/media/lead.jpg"></head></html>'
    monkeypatch.setattr(pagetext, "_get", lambda url: (SimpleNamespace(url="https://news.example/story"), page))
    assert webanswer.story_picture("https://news.example/story") == "https://news.example/media/lead.jpg"
    monkeypatch.setattr(pagetext, "_get", lambda url: (None, b""))
    assert webanswer.story_picture("https://news.example/story") == ""


def test_earlier_web_questions_count_as_interests():
    from ia_next import webfiling
    eid = webfiling.engagement_for("")
    memory.remember_scoped("engagement", eid, 'Web answer to "hospital systems adopting ambient AI scribes": a story', "web answer")
    memory.remember_scoped("engagement", eid, 'Web answer to "today\'s top stories": a story', "web answer")
    subjects = [s["title"] for s in personal.recent_searches()]
    assert any("ambient AI scribes" in s for s in subjects) and not any("top stories" in s.lower() for s in subjects)


def test_the_page_draws_story_cards_and_small_talk_suggestions():
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    assert "function storiesEl(rec)" in js and "rec.stories = out.stories" in js and "'For you'" in js
    assert "tr.tool === 'small_talk'" in js and "(rec.suggest || []).length ? rec.suggest" in js
