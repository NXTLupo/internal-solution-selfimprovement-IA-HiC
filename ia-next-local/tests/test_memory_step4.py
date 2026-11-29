"""Memory plan step 4 (29 Nov): preferences applied where work is made (approach 6), the person's voice per audience
(approach 7), the memory studio and change detection (approach 10). Each test runs as its own person."""
import json
import os
import time
import uuid

import pytest

from ia_next import beliefs, blindpairs, memory, store, voice


@pytest.fixture
def person():
    """Its own person; any task a test queued is closed after it, so later tests never count it as the person's work."""
    before = {t["id"] for t in store.list_tasks(limit=500)}
    with memory.as_person(f"t-{uuid.uuid4().hex[:10]}") as key:
        yield key
    for t in store.list_tasks(limit=500):
        if t["id"] not in before and t.get("status") in ("queued", "running"):
            store.update_task(t["id"], status="done")


CARDS = [{"key": "brand", "label": "Brand", "value": "nxt", "choices": [{"value": "nxt", "label": "NXT"}, {"value": "nu", "label": "Northeastern"}]}]
PROPS = {"brand": {"enum": ["nxt", "nu", "deciem"]}, "length": {"enum": ["short", "default", "long"]}}
PASSAGE = ("We met the provost on Tuesday and agreed on one thing: students already use AI every week, so our job is to "
           "shape how. We will publish one rule for coursework this term. We'll test it with two departments first, then "
           "decide in March. You will see the draft before it goes out.")


def _kept_brand():
    b = beliefs.from_choices("start_deck", CARDS, {"brand": "nu"})[0]
    return beliefs.accept(b["id"])


# ---- approach 6: preferences on the plan card and in the writer --------------------------------------------------------
def test_a_kept_choice_presets_the_card_unless_the_request_names_it(person):
    kept = _kept_brand()
    beliefs.keep("In decks I want the answer on the first slide")
    args = beliefs.apply_to_plan("start_deck", {"brand": "nxt", "audience": "the board"}, "", (), PROPS, "make a deck on retail AI")
    assert args["brand"] == "nu" and args["_prefs_applied"][0]["id"] == kept["id"] and args["_prefs_applied"][0]["was"] == "nxt"
    assert [p["claim"] for p in args["_preferences"]] == ["In decks I want the answer on the first slide"]
    named = beliefs.apply_to_plan("start_deck", {"brand": "nxt"}, "", (), PROPS, "make a #nxt deck on retail AI")
    assert named["brand"] == "nxt" and named["_prefs_applied"] == []
    stated = beliefs.apply_to_plan("start_deck", {"brand": "nxt"}, "", ("brand",), PROPS, "make a deck")
    assert stated["brand"] == "nxt"
    beliefs.set_person_mode("off")
    assert beliefs.apply_to_plan("start_deck", {"brand": "nxt"}, "", (), PROPS, "make a deck")["_preferences"] == []


def test_switching_a_preference_off_on_the_card_keeps_it_out_of_the_work(person):
    kept = _kept_brand()
    note = beliefs.keep("In decks I want the answer on the first slide")["belief"]
    args0 = beliefs.apply_to_plan("start_deck", {"brand": "nxt"}, "", (), PROPS, "make a deck")
    args, prefs, ids = beliefs.plan_preferences(args0, dict(args0), {"prefs_off": [kept["id"], note["id"]]})
    assert args["brand"] == "nxt" and prefs == [] and ids == []                         # the preset went back
    args, prefs, ids = beliefs.plan_preferences(args0, dict(args0, brand="deciem"), {"prefs_off": [kept["id"]], "brand": "deciem"})
    assert args["brand"] == "deciem" and prefs == ["In decks I want the answer on the first slide"]   # the card's pick wins


def test_a_task_carries_the_cards_preferences_or_its_own(person):
    beliefs.keep("In decks I want the answer on the first slide")
    eid = store.create_engagement(f"Prefs {person}", "o")
    tok = store.TURN.set({"request": "make a deck", "preferences": []})
    try:
        tid, _ = store.create_task(eid, "deck", {"goal": "g"}, 1.0, f"p1-{time.time_ns()}")
    finally:
        store.TURN.reset(tok)
    assert store.get_task(tid)["brief"]["preferences"] == []                            # switched off on the card
    tid2, _ = store.create_task(eid, "deck", {"goal": "g"}, 1.0, f"p2-{time.time_ns()}")
    assert store.get_task(tid2)["brief"]["preferences"] == ["In decks I want the answer on the first slide"]
    line = beliefs.writer_line(tid2)
    assert line.startswith("Preferences (the person's own standing instructions") and "answer on the first slide" in line
    tid3, _ = store.create_task(eid, "social", {"goal": "g"}, 1.0, f"p3-{time.time_ns()}")
    assert "preferences" not in store.get_task(tid3)["brief"]                            # not a writer


def test_the_writers_read_the_preferences_line():
    here = os.path.join(os.path.dirname(__file__), "..", "ia_next")
    for f in ("deckstudio.py", "studio.py", "localartifact.py", "journeymap.py"):
        assert "writer_line(" in open(os.path.join(here, f), encoding="utf-8").read(), f
    src = open(os.path.join(here, "plan.py"), encoding="utf-8").read()
    assert "beliefs.apply_to_plan(" in src and "beliefs.plan_preferences(" in src and '"preferences": [p for p in' in src


def test_a_journey_maps_fixed_head_carries_the_preferences(person):
    from ia_next import journeymap
    beliefs.keep("Journey maps name the actor in every step", "kind", "start_journey_map")
    eid = store.create_engagement(f"JM {person}", "o")
    tid, _ = store.create_task(eid, "journey_map", {"goal": "g"}, 1.0, f"jm-{time.time_ns()}")
    seen = []

    def ask(model, msg, schema, ledger):
        seen.append(msg)
        raise RuntimeError("stop after the first step")
    with pytest.raises(Exception):
        journeymap.compose("a first-year student", "the first month", "material", "m", None, tid, ask)
    assert seen and "name the actor in every step" in seen[0]


# ---- approach 10: change detection ---------------------------------------------------------------------------------------
def test_a_newer_told_brand_makes_the_older_choice_stale(person):
    old = _kept_brand()
    new = beliefs.remember_said("remember that in decks I use the NXT brand")["belief"]
    assert new["pref"] == {"key": "brand", "value": "nxt"} and new["scope_kind"] == "kind"
    o = beliefs.get(old["id"])
    assert o["status"] == "stale" and "NXT brand" in o["stale_reason"]
    assert old["id"] not in [b["id"] for b in beliefs.applicable({"kind": "start_deck"})]    # not used while it may be wrong
    assert [b["id"] for b in beliefs.ledger()["stale"]] == [old["id"]]


def test_picking_something_else_over_a_preset_twice_asks_whether_it_still_holds(person):
    kept = _kept_brand()
    assert beliefs.contradicted(kept["id"], "nxt")["status"] == "active"
    b = beliefs.contradicted(kept["id"], "nxt")
    assert b["status"] == "stale" and "2 plan cards" in b["stale_reason"]
    assert beliefs.stale_to_mention()["id"] == kept["id"] and beliefs.stale_to_mention() is None    # told once
    back = beliefs.keep_anyway(kept["id"])
    assert back["status"] == "active" and back["corrections"] == 0


def test_history_shows_changes_and_never_the_words_of_a_forgotten_memory(person):
    a = beliefs.keep("I like the answer first")["belief"]
    beliefs.rescope(a["id"], "kind", "start_deck")
    c = beliefs.keep("My manager is Dana Reyes")["belief"]
    beliefs.forget(c["id"])
    h = beliefs.history()
    assert any(x["replaced_by"] and x["replaced_by"]["scope_label"] == "decks" for x in h)
    assert not any("Dana" in json.dumps(x) for x in h) and any(x["status"] == "retracted" for x in h)


def test_noticed_suggestions_expire_after_the_retention_period(person):
    b = beliefs.from_choices("start_deck", CARDS, {"brand": "nu"})[0]
    beliefs._set(b["id"], created=time.time() - 40 * 86400)
    keep = beliefs.keep("Short sentences")["belief"]
    assert beliefs.expire_noticed() == 1 and beliefs.get(b["id"]) is None and beliefs.get(keep["id"])
    beliefs.set_retention(0)
    beliefs.from_choices("start_deck", CARDS, {"brand": "nu"})
    assert beliefs.expire_noticed(now=time.time() + 400 * 86400) == 0
    with pytest.raises(ValueError):
        beliefs.set_retention(7)


def test_memory_travels_in_an_export_and_comes_back(person):
    beliefs.keep("In decks I want the answer on the first slide", "kind", "start_deck")
    _kept_brand()
    data = memory.export_memory()
    assert len(data["beliefs"]) == 2 and data["mode"] == "personal"
    with memory.as_person(f"t-{uuid.uuid4().hex[:10]}"):
        got = memory.import_memory(data)
        assert got["beliefs"] == 2
        claims = {b["claim"]: b for b in beliefs.all_beliefs(("active",))}
        assert claims["Picks Northeastern (brand) for decks"]["pref"] == {"key": "brand", "value": "nu"}


# ---- approach 7: the person's voice ----------------------------------------------------------------------------------
def _fake_rules(model, system, messages, ledger=None, **kw):
    return json.dumps({"rules": ["Open with the decision.", "Use we for the team.", "Short sentences, plain words."]}), None, None


def test_a_voice_is_read_from_passages_and_used_only_once_approved(person):
    v = voice.create("the board", [PASSAGE], call=_fake_rules)
    assert v["status"] == "draft" and v["rules"][0] == "Open with the decision." and v["stats"]["we"] > 0
    assert "Measured: sentences average about" in v["header"]
    assert voice.match("the board") is None                                             # a draft is not used
    voice.approve(v["id"])
    assert voice.match("board members")["id"] == v["id"] and voice.match("first-year students") is None
    assert voice.for_brief("The Board") == voice.get(v["id"])["header"]
    beliefs.set_person_mode("off")
    assert voice.for_brief("the board") == ""
    with pytest.raises(ValueError):
        voice.create("the board", ["too short"], call=_fake_rules)


def test_a_task_for_that_audience_carries_the_voice(person):
    v = voice.approve(voice.create("the board", [PASSAGE], call=_fake_rules)["id"])
    eid = store.create_engagement(f"Voice {person}", "o")
    tid, _ = store.create_task(eid, "deck", {"goal": "g", "audience": "the board"}, 1.0, f"v-{time.time_ns()}")
    brief = store.get_task(tid)["brief"]
    assert brief["voice"] == v["header"] and "Voice (write the way this person writes" in beliefs.writer_line(brief)
    args = beliefs.apply_to_plan("start_deck", {"brand": "nxt", "audience": "the board"}, eid, (), PROPS, "make a deck")
    assert args["_voice"]["claim"] == "Your voice for the board"
    a2, _, _ = beliefs.plan_preferences(args, dict(args), {"prefs_off": [args["_voice"]["id"]]})
    assert a2["_voice_used"] == ""                                                      # switched off on the card


def test_the_voice_compare_is_blind_and_counted_apart(person):
    v = voice.approve(voice.create("the board", [PASSAGE], call=_fake_rules)["id"])

    def fake(model, system, messages, ledger=None, **kw):
        return ("We decide one rule this term." if "Write this way" in system else "A single rule will be decided this term."), None, None
    pr = voice.compare(v["id"], "The committee will consider establishing a policy regarding the usage of AI in coursework this term.", call=fake)
    mine = "a" if pr["a"] == "We decide one rule this term." else "b"
    res = blindpairs.pick(pr["id"], mine)
    assert res["kind"] == "voice" and res["tally"] == {"picked": 1, "personal_won": 1}
    assert beliefs.pair_tally("memory") == {"picked": 0, "personal_won": 0}
    with pytest.raises(ValueError):
        voice.compare(v["id"], "too short", call=fake)


def test_the_page_has_the_studio_and_the_cards_memory_row():
    web = os.path.join(os.path.dirname(__file__), "..", "web")
    js = open(os.path.join(web, "app.js"), encoding="utf-8").read()
    for fn in ("async function paintRemembered(pane)", "async function paintNotes(pane)", "async function paintVoice(pane)", "function beliefHistory()"):
        assert fn in js, fn
    assert "/api/memory/retention" in js and "Export my memory" in js and "May be out of date" in js
    pj = open(os.path.join(web, "plan.js"), encoding="utf-8").read()
    assert "From your memory" in pj and "prefs_off" in pj and "p.voice" in pj


def test_a_voice_rewrite_never_adds_a_deadline_or_a_request():
    # (29 Nov live check) "close with a call to action or a deadline" made the rewrite say "Please vote by Friday."
    original = "The committee will consider establishing a policy on AI in coursework this term."
    rewrite = "This term, we will draft an AI policy. It covers coursework. We need your approval. Please vote by Friday."
    assert voice.no_new_facts(original, rewrite) == "This term, we will draft an AI policy. It covers coursework."
    assert voice.no_new_facts("Meet on Friday at 3.", "We meet Friday at 3.") == "We meet Friday at 3."
    assert "never asks the writer to add anything" in voice.RULES_SYSTEM
    assert "never add a fact, date, deadline" in beliefs.writer_line({"voice": "Short sentences."})


def test_a_rule_that_asks_for_content_is_dropped(person):
    def fake(model, system, messages, ledger=None, **kw):
        return json.dumps({"rules": ["Use short sentences.", "Close with a concrete next step or a specific deadline for the reader.",
                                     "Open with the decision."]}), None, None
    v = voice.create("the board", [PASSAGE], call=fake)
    assert v["rules"] == ["Use short sentences.", "Open with the decision."]
