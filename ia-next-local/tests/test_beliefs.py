"""Beliefs with scope and status, and memory that grows from what the person says and chooses (owner, 29 Nov: "is your
plan implementing more personalization AS I INSTRUCTED AND GAVE YOU RESEARCH TO DO?"; plans/memory-2026-11-29/
MEMORY-PLAN.md, approaches 2, 4 and 5). Each test runs as its own person, so memory files and beliefs never mix."""
import os
import time
import uuid
from types import SimpleNamespace

import pytest

from ia_next import agent, beliefs, memory, personal, plan, providers, store


@pytest.fixture
def person():
    with memory.as_person(f"t-{uuid.uuid4().hex[:10]}") as key:
        yield key


# ---- "remember that ..." --------------------------------------------------------------------------------------------
def test_a_note_to_remember_is_recognized_and_everything_else_goes_to_the_model():
    assert beliefs.parse_remember("remember that I prefer short decks")[0] == "I prefer short decks"
    assert beliefs.parse_remember("Please remember: our client is Northeastern.")[0] == "our client is Northeastern"
    assert beliefs.parse_remember("from now on, put the answer first in decks") == ("put the answer first in decks", ("kind", "start_deck"))
    assert beliefs.parse_remember("keep in mind that this engagement is for the board")[1] == ("engagement", "")
    for s in ("do you remember my brand?", "what do you remember about me?", "remember to add citations",
              "remember that I prefer NU and make a deck on retail AI", "remember when we made the deck", "note", "notes from the meeting are attached", "Note: slide two is wrong", "how are you?"):
        assert beliefs.parse_remember(s) is None, s


def test_a_note_for_everything_is_a_told_belief_and_a_line_in_the_memory_file(person):
    got = beliefs.remember_said("remember that I write for university leaders")
    b = got["belief"]
    assert b["status"] == "active" and b["told"] and b["scope_kind"] == "always" and b["source_kind"] == "profile"
    assert any("I write for university leaders" in e for e in memory.entries("USER.md"))
    assert [o["label"] for o in got["options"]][:1] == ["Everything"] and got["options"][0]["current"]


def test_a_note_for_one_engagement_stays_out_of_the_files_every_conversation_reads(person):
    eid = store.create_engagement(f"Board pack {person}", "o")
    b = beliefs.remember_said("remember that this engagement is for the board, keep it formal", focus=eid)["belief"]
    assert (b["scope_kind"], b["scope"]) == ("engagement", eid)
    assert any("for the board" in n["text"] for n in memory.scoped_notes("engagement", eid))
    assert not any("for the board" in e for e in memory.entries("MEMORY.md") + memory.entries("USER.md"))
    assert [x["id"] for x in beliefs.applicable({"engagement_id": eid})] == [b["id"]] and beliefs.applicable({"engagement_id": "other"}) == []


def test_moving_a_belief_keeps_its_history_and_the_files_follow(person):
    b = beliefs.remember_said("remember that I like the answer first")["belief"]
    assert any("answer first" in e for e in memory.entries("USER.md"))
    moved = beliefs.rescope(b["id"], "kind", "start_deck")
    assert moved["scope_label"] == "decks" and moved["supersedes"] == b["id"]
    assert not any("answer first" in e for e in memory.entries("USER.md"))        # no longer read by every conversation
    assert [x["id"] for x in beliefs.chain(moved["id"])] == [moved["id"], b["id"]] and beliefs.get(b["id"])["status"] == "superseded"
    assert not any("answer first" in f for f in memory._forgotten())               # moved, not forgotten
    back = beliefs.rescope(moved["id"], "always")
    assert any("answer first" in e for e in memory.entries("USER.md")) and back["status"] == "active"


def test_forgetting_removes_the_words_everywhere_and_nothing_proposes_them_again(person):
    b = beliefs.remember_said("remember that my manager is Dana Reyes")["belief"]
    gone = beliefs.forget(b["id"])
    assert gone["status"] == "retracted" and "Dana" not in gone["claim"] and gone["evidence"] == ""
    assert not any("Dana" in e for e in memory.entries("USER.md") + memory.entries("MEMORY.md"))
    with pytest.raises(ValueError):
        beliefs.add("My manager is Dana Reyes", told=False, source_kind="reviewer")
    assert beliefs.from_reviewer("the person's manager is Dana Reyes") is None


def test_forget_by_phrase_retracts_the_beliefs_that_hold_it(person):
    a = beliefs.remember_said("remember that we use the Northeastern brand")["belief"]
    memory.forget("Northeastern brand")
    assert beliefs.get(a["id"])["status"] == "retracted"


# ---- what the person chose, and what the reviewer noticed: proposed, never used before a yes -----------------------------
def _cards():
    return [{"key": "brand", "label": "Brand", "value": "nxt", "choices": [{"value": "nxt", "label": "NXT"}, {"value": "nu", "label": "Northeastern"}]},
            {"key": "files_set", "label": "Files", "value": "a", "choices": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}]}]


def test_a_changed_plan_card_choice_is_noticed_but_not_used_until_the_person_says_yes(person):
    got = beliefs.from_choices("start_deck", _cards(), {"brand": "nu", "files_set": "b"})
    assert [b["claim"] for b in got] == ["Picks Northeastern (brand) for decks"]       # the file choice is about the work, not a taste
    b = got[0]
    assert b["status"] == "proposed" and not b["told"] and b not in beliefs.applicable({"kind": "start_deck"})
    assert beliefs.from_choices("start_deck", _cards(), {"brand": "nxt"}) == []       # left as offered: nothing noticed
    again = beliefs.from_choices("start_deck", _cards(), {"brand": "nu"})[0]
    assert again["id"] == b["id"] and again["seen"] == 2 and again["status"] == "proposed"
    kept = beliefs.accept(b["id"])
    assert kept["status"] == "active" and [x["id"] for x in beliefs.applicable({"kind": "start_deck"})] == [b["id"]]
    assert beliefs.applicable({"kind": "start_research_report"}) == []


def test_one_noticed_thing_is_offered_once_per_conversation(person, monkeypatch):
    monkeypatch.setattr(beliefs, "OFFER_GAP", 0)
    beliefs.from_choices("start_deck", _cards(), {"brand": "nu"})
    assert beliefs.offer_for(f"c1-{person}") is None                                  # seen once: not yet
    beliefs.from_choices("start_deck", _cards(), {"brand": "nu"})
    first = beliefs.offer_for(f"c1-{person}")
    assert first and first["claim"].startswith("Picks Northeastern")
    assert beliefs.offer_for(f"c1-{person}") is None and beliefs.offer_for(f"c2-{person}") is None   # never twice
    declined = beliefs.decline(first["id"])
    assert declined["status"] == "retracted"


def test_a_strong_reviewer_candidate_becomes_a_proposed_belief_and_a_weak_one_does_not(person):
    memory.propose("The person prefers Saira headings in decks", 0.9, "said: use Saira for headings")
    memory.propose("The person maybe likes blue", 0.2, "guess")
    claims = [b["claim"] for b in beliefs.all_beliefs(("proposed",))]
    assert "The person prefers Saira headings in decks" in claims and "The person maybe likes blue" not in claims


# ---- which beliefs a turn carries ------------------------------------------------------------------------------------
def test_not_here_and_low_usefulness_keep_a_belief_out_of_a_turn(person):
    b = beliefs.remember_said("remember that charts use our teal")["belief"]
    eid = store.create_engagement(f"Teal-free {person}", "o")
    beliefs.not_here(b["id"], "engagement", eid)
    assert beliefs.applicable({"engagement_id": eid}) == [] and len(beliefs.applicable({})) == 1
    c = beliefs.remember_said("remember that I like long titles")["belief"]
    beliefs._set(c["id"], corrections=6)
    assert c["id"] not in [x["id"] for x in beliefs.applicable({})]


def test_a_long_list_is_ranked_by_meaning_and_the_profile_always_comes(person):
    beliefs.save_profile({"role": "I lead research engagements for universities"})
    for i in range(10):
        beliefs.add(f"Unrelated habit number {i} about spreadsheets", told=True)
    beliefs.add("Decks use the Northeastern brand", told=True)

    def fake_embed(texts):
        return [[1.0, 0.0] if ("deck" in t.lower() or "brand" in t.lower()) else [0.0, 1.0] for t in texts]
    got = [b["claim"] for b in beliefs.relevant("make a deck on retail", embed=fake_embed)]
    assert got[0] == "I lead research engagements for universities" and "Decks use the Northeastern brand" in got
    assert not any("spreadsheets" in c for c in got)


# ---- the profile, in the person's words ------------------------------------------------------------------------------
def test_profile_answers_are_kept_in_the_persons_words_and_a_change_supersedes(person):
    kept = beliefs.save_profile({"role": "I run research for universities", "voice": "Short sentences, the answer first"})
    assert {b["claim"] for b in kept} == {"I run research for universities", "Short sentences, the answer first"}
    assert all(b["source_kind"] == "profile" and b["status"] == "active" for b in kept)
    assert any("I run research for universities" in e for e in memory.entries("USER.md"))
    again = beliefs.save_profile({"role": "I run research for hospitals"})
    assert again[0]["supersedes"] and beliefs.profile_answers()["role"]["claim"] == "I run research for hospitals"
    assert not any("for universities" in e for e in memory.entries("USER.md"))
    assert beliefs.is_profile_request("get to know me") and beliefs.is_profile_request("Set up my profile")
    assert not beliefs.is_profile_request("make a profile deck for Northeastern")


def test_the_files_entries_the_person_said_become_beliefs_once_and_system_notes_do_not(person):
    memory.remember_now("I am based in Boston", "conversation", "user", belief=False)
    memory.remember_now('The recording "a.MOV" (01:00) is transcribed and held in the engagement "X"', "video transcript")
    assert beliefs.all_beliefs() == []                                                 # a system note is a workspace fact
    assert beliefs.migrate_files() == 1 and beliefs.migrate_files() == 0
    assert [b["claim"] for b in beliefs.all_beliefs(("active",))] == ["I am based in Boston"]
    eid = store.create_engagement(f"Web notes {person}", "o")
    memory.remember_scoped("engagement", eid, 'Web answer to "retail AI": a story', "web answer")
    assert beliefs.applicable({"engagement_id": eid}) == [b for b in beliefs.applicable({})]   # no new belief from it


# ---- the agent: the route, the per-turn block, the refreshed prompt -------------------------------------------------------
def _no_model(*a, **k):
    raise AssertionError("no model call expected")


def test_remember_that_is_kept_by_code_with_no_model_call(person, monkeypatch):
    monkeypatch.setattr(providers, "claude", _no_model)
    conv = agent.Conversation(f"conv_rem_{person}")
    tok = store.TURN.set({"request": "remember that I prefer short decks", "focus": ""})
    try:
        out = agent._turn(conv.id, conv, "remember that I prefer short decks", providers.claude)
    finally:
        store.TURN.reset(tok)
    t = out["trace"][0]
    assert t["tool"] == "remember" and t["output"]["belief"]["claim"] == "I prefer short decks"
    assert t["output"]["belief"]["scope_kind"] == "always" and out["reply"].startswith("I'll remember that, for everything")


def test_scoped_beliefs_ride_with_this_turn_only_and_the_conversation_keeps_the_message_as_written(person, monkeypatch):
    eid = store.create_engagement(f"Freshman journey {person}", "o")
    beliefs.keep("Interviews here are confidential; never quote names", "engagement", eid)
    seen = []

    def fake(model, system, messages, ledger, tools=None, **kw):
        seen.append(messages[-1]["content"])
        return "Done.", None, SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Done.",
                                                                                             model_dump=lambda exclude_none=True: {"type": "text", "text": "Done."})])
    monkeypatch.setattr(providers, "claude", fake)
    monkeypatch.setattr(providers, "is_loaded", lambda m: True)
    from ia_next import reviewer, routing
    monkeypatch.setattr(reviewer, "after_turn", lambda *a, **k: None)
    monkeypatch.setattr(routing, "select", lambda said, k=None, exclude=(), use_embedder=True: [])
    conv = agent.Conversation(f"conv_blk_{person}")
    conv.messages.append({"role": "user", "content": "summarize the interviews"})
    tok = store.TURN.set({"request": "summarize the interviews", "focus": eid, "conversation": conv.id})
    try:
        agent._steps(conv.id, conv, providers.claude, "m", agent.TOOLS, conv.system, 1000, False, [],
                     providers.Ledger(limit_usd=1.0, purpose="test"))
    finally:
        store.TURN.reset(tok)
    assert "never quote names" in seen[0] and "only for Freshman journey" in seen[0]
    assert conv.messages[0]["content"] == "summarize the interviews"                  # history does not grow with it


def test_the_prompts_memory_follows_a_change_made_during_the_conversation(person):
    conv = agent.Conversation(f"conv_ref_{person}")
    conv.system += "\n\n(summary of earlier turns)"
    assert conv.refresh_memory() is False
    memory.remember_now("I prefer the Quillfeather typeface", "conversation", "user")
    assert conv.refresh_memory() is True
    assert "I prefer the Quillfeather typeface" in conv.system and conv.system.endswith("(summary of earlier turns)")
    memory.forget("Quillfeather typeface")
    conv.refresh_memory()
    assert "Quillfeather" not in conv.system                                                # a forgotten fact leaves the prompt at once


def test_coming_back_after_a_gap_names_what_finished_while_away(person):
    c = store.conn()
    with store._LOCK:
        c.execute("INSERT INTO events (ts, kind, data) VALUES (?, 'user_message', '{}')", (time.time() - 3 * 86400,))
        c.execute("INSERT INTO events (ts, kind, data) VALUES (?, 'user_message', '{}')", (time.time(),))
    ctx = personal.standing()
    assert ctx["away"] == "3 days ago" and "They were last here 3 days ago" in personal.context_lines(ctx)


def test_the_page_draws_memory_cards_and_the_profile():
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    assert "function memoryCard(m, mode)" in js and "function profileCard(p)" in js
    assert "tr.tool === 'memory_offer'" in js and "beliefs_used: 'Memory used'" in js
    assert "plan.start" not in js and "/api/beliefs/" in js


def test_a_real_turn_offers_one_noticed_thing_at_its_end(person, monkeypatch):
    # (29 Nov live check) the offer ran only under the test seam; a real turn passes call=None
    from ia_next import channels
    monkeypatch.setattr(beliefs, "OFFER_GAP", 0)
    cards = [{"key": "brand", "label": "Brand", "value": "nxt", "choices": [{"value": "nxt", "label": "NXT"}, {"value": "nu", "label": "Northeastern"}]}]
    beliefs.from_choices("start_deck", cards, {"brand": "nu"})
    beliefs.from_choices("start_deck", cards, {"brand": "nu"})
    cid = channels.conversation_for(person, "qa", agent.new_conversation)
    out = agent.turn(cid, "thanks!")
    offer = [t for t in out["trace"] if t["tool"] == "memory_offer"]
    assert offer and offer[0]["output"]["belief"]["claim"] == "Picks Northeastern (brand) for decks"
    assert [t["tool"] for t in agent.turn(cid, "thanks again!")["trace"]] == ["small_talk"]     # once per conversation


def test_the_scope_choice_stays_short(person):
    # (29 Nov screenshot pass) five buttons wrapped onto two rows: everything, the engagement and its client, one kind
    eid = store.create_engagement(f"Short choice {person}", "o")
    b = beliefs.keep("I prefer short decks", "always", "", focus=eid)["belief"]
    assert [o["label"] for o in beliefs.scope_options(b, eid)] == ["Everything", f"Only Short choice {person}", "Only decks"]
    c = beliefs.keep("Cite every number", "always")["belief"]
    assert [o["label"] for o in beliefs.scope_options(c)] == ["Everything"]
