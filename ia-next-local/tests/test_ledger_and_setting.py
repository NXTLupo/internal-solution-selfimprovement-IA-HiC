"""The memory ledger, receipts, the personalization setting and blind pairs (29 Nov, memory plan step 3: approaches 8
and 9). Each test runs as its own person, so settings, memory files and beliefs never mix."""
import os
import time
import uuid

import pytest
from fastapi.testclient import TestClient

from ia_next import agent, app as app_module, beliefs, blindpairs, memory, personal, providers, smalltalk, store


@pytest.fixture
def person():
    with memory.as_person(f"t-{uuid.uuid4().hex[:10]}") as key:
        yield key


def _cards():
    return [{"key": "brand", "label": "Brand", "value": "nxt", "choices": [{"value": "nxt", "label": "NXT"}, {"value": "nu", "label": "Northeastern"}]}]


# ---- the ledger ------------------------------------------------------------------------------------------------------
def test_memory_questions_are_recognized():
    for s in ("What do you remember about me?", "what do you know about me", "what's in your memory?", "show my memory",
              "What have you noticed about me?", "(From the engagement) what do you remember about me?"):
        assert beliefs.is_ledger_request(s), s
    for s in ("what do you remember about the retail deck?", "remember that I like teal", "what do you know about AI scribes?"):
        assert not beliefs.is_ledger_request(s), s


def test_the_ledger_groups_what_was_told_noticed_and_held(person):
    beliefs.keep("I write for university leaders")
    beliefs.from_choices("start_deck", _cards(), {"brand": "nu"})
    store.create_engagement(f"Ledger work {person}", "o")
    led = beliefs.ledger()
    assert [b["claim"] for b in led["told"]] == ["I write for university leaders"]
    assert [b["claim"] for b in led["noticed"]] == ["Picks Northeastern (brand) for decks"]
    assert led["workspace"] and led["workspace"][0]["label"] == "Engagements"           # never empty while work exists
    assert led["told"][0]["options"][0]["label"] == "Everything" and led["mode"] == "personal"
    assert beliefs.ledger_reply(led).startswith("Here is what I keep: 1 thing you told me and 1 I noticed")


def test_what_do_you_remember_is_answered_by_code(person, monkeypatch):
    def no_model(*a, **k):
        raise AssertionError("no model call expected")
    monkeypatch.setattr(providers, "claude", no_model)
    beliefs.keep("I prefer the answer first")
    conv = agent.Conversation(f"conv_led_{person}")
    tok = store.TURN.set({"request": "what do you remember about me?", "focus": ""})
    try:
        out = agent._turn(conv.id, conv, "what do you remember about me?", providers.claude)
    finally:
        store.TURN.reset(tok)
    assert out["trace"][0]["tool"] == "memory_ledger" and out["trace"][0]["output"]["told"][0]["claim"] == "I prefer the answer first"


# ---- receipts ---------------------------------------------------------------------------------------------------------
def test_not_here_and_wrong_from_a_receipt(person):
    eid = store.create_engagement(f"Receipt {person}", "o")
    client = TestClient(app_module.app)
    a = beliefs.keep("Charts use our teal")["belief"]
    r = client.post(f"/api/beliefs/{a['id']}/not_here", json={"scope_kind": "engagement", "scope": eid})
    assert r.status_code == 200 and beliefs.applicable({"engagement_id": eid}) == []
    assert client.post(f"/api/beliefs/{a['id']}/not_here", json={"scope_kind": "always", "scope": ""}).status_code == 400
    b = beliefs.keep("I like long titles")["belief"]
    assert client.post(f"/api/beliefs/{b['id']}/wrong").json()["belief"]["status"] == "retracted"
    assert beliefs.get(b["id"])["corrections"] == 1


# ---- the setting ------------------------------------------------------------------------------------------------------
def test_light_uses_only_what_was_told_and_off_uses_nothing(person):
    told = beliefs.keep("I write for university leaders")["belief"]
    noticed = beliefs.from_choices("start_deck", _cards(), {"brand": "nu"})[0]
    beliefs.accept(noticed["id"])
    assert len(beliefs.applicable({})) == 2
    beliefs.set_person_mode("light")
    assert [b["id"] for b in beliefs.applicable({})] == [told["id"]]
    assert beliefs.from_choices("start_deck", _cards(), {"brand": "nu"}) == []        # nothing is noticed in light
    beliefs.set_person_mode("off")
    assert beliefs.applicable({}) == [] and beliefs.offer_for(f"c-{person}") is None
    with pytest.raises(ValueError):
        beliefs.set_person_mode("loud")


def test_an_engagement_can_turn_personalization_off_for_itself(person):
    beliefs.keep("I write for university leaders")
    eid = store.create_engagement(f"Confidential client {person}", "o")
    client = TestClient(app_module.app)
    assert client.post("/api/personalization", json={"mode": "off", "engagement_id": eid}).json()["effective"] == "off"
    assert beliefs.applicable({"engagement_id": eid}) == [] and len(beliefs.applicable({})) == 1
    assert client.post("/api/personalization", json={"mode": "loud", "engagement_id": eid}).status_code == 400
    assert client.post("/api/personalization", json={"mode": "", "engagement_id": eid}).json()["effective"] == "personal"


def test_off_takes_the_memory_out_of_the_prompt_and_personal_puts_it_back(person):
    memory.remember_now("I prefer the Quillfeather typeface", "conversation", "user")
    conv = agent.Conversation(f"conv_off_{person}")
    assert "Quillfeather" in conv.system
    assert conv.refresh_memory("off") is True and "Quillfeather" not in conv.system and "personal memory is off" in conv.system
    assert conv.refresh_memory("off") is False
    assert conv.refresh_memory("personal") is True and "Quillfeather" in conv.system


def test_off_small_talk_never_uses_the_name_and_stories_are_not_matched(person):
    memory.remember_now("My name is Jordan", "conversation", "user")
    seen = {}

    def fake(model, system, messages, ledger=None, **kw):
        seen["msg"] = messages[0]["content"]
        return "Hi.", None, None
    smalltalk.reply("hi", call=fake, mode="off")
    assert "Jordan" not in seen["msg"] and "not given" in seen["msg"]
    beliefs.set_person_mode("light")
    assert personal.for_you(["a story"], embed=lambda t: [[1.0]] * len(t)) == [None]


# ---- blind pairs ------------------------------------------------------------------------------------------------------
def test_a_blind_pair_answers_with_and_without_memory_and_keeps_the_pick(person):
    beliefs.keep("I write for university leaders")
    cid = f"conv_pair_{person}"
    store.save_transcript(store.new_trace(), cid, person, "What should my next deck open with?", [], "r", "answered", 1.0)
    systems = []

    def fake(model, system, messages, ledger=None, **kw):
        systems.append(system)
        return ("Open with what leaders decide." if "university leaders" in system else "Open with the main finding."), None, None
    got = blindpairs.make(cid, call=fake)
    assert got["question"] == "What should my next deck open with?" and {got["a"], got["b"]} == {"Open with what leaders decide.", "Open with the main finding."}
    assert sum("university leaders" in s for s in systems) == 1                       # one answer with memory, one without
    personal_key = "a" if got["a"] == "Open with what leaders decide." else "b"
    res = blindpairs.pick(got["id"], personal_key)
    assert res["personal"] == personal_key and res["tally"] == {"picked": 1, "personal_won": 1}
    assert beliefs.ledger()["pairs"] == {"picked": 1, "personal_won": 1}
    with pytest.raises(ValueError):
        blindpairs.pick(got["id"], "c")


def test_a_blind_pair_needs_a_question_and_some_memory(person):
    assert "Ask a question first" in blindpairs.make(f"conv_none_{person}")["error"]
    cid = f"conv_nomem_{person}"
    store.save_transcript(store.new_trace(), cid, person, "What is new in retail?", [], "r", "answered", 1.0)
    assert "nothing in your memory" in blindpairs.make(cid)["error"]


def test_the_page_draws_the_ledger_and_receipts():
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    assert "function ledgerCard(led, opts = {})" in js and "function memoryReceipt(d)" in js
    assert "tr.tool === 'memory_ledger'" in js and "/api/personalization/compare" in js


def test_a_personal_answer_never_points_at_the_memory(person):
    # (29 Nov live check) "This aligns with your preference for the answer on the first slide." gave the pair away
    beliefs.keep("In decks I want the answer on the first slide")
    cid = f"conv_tell_{person}"
    store.save_transcript(store.new_trace(), cid, person, "What should my deck open with?", [], "r", "answered", 1.0)
    systems = []

    def fake(model, system, messages, ledger=None, **kw):
        systems.append(system)
        if "first slide" in system:
            return "Open with the decision you want. This aligns with your preference for the answer on the first slide.", None, None
        return "Open with the main finding.", None, None
    got = blindpairs.make(cid, call=fake)
    assert "Open with the decision you want." in (got["a"], got["b"])
    assert not any("preference" in x for x in (got["a"], got["b"])) and "Never mention it" in systems[0]
