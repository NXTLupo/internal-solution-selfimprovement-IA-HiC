"""The picture styles a deliverable can be drawn in (worlds.py, 2 Dec 2026)."""
from ia_next import deck, deckstudio, plan, worlds


def test_the_default_world_is_the_line_illustration_word_for_word():
    with deck.use_brand("nxt"):
        assert deckstudio.picture_request("a library desk").endswith(deckstudio.illustration_style())
        with worlds.use("no-such-world"):
            assert deckstudio.picture_request("a library desk").endswith(deckstudio.illustration_style())


def test_another_world_changes_the_request_and_keeps_the_guards():
    with deck.use_brand("nxt"), worlds.use("riso-poster"):
        ask = deckstudio.picture_request("a photograph of an advising office")
    assert ask.startswith("A conceptual editorial poster illustration of this idea: an advising office.")
    assert "risograph" in ask and "No text anywhere" in ask and "Not a photograph" in ask
    assert "{" not in ask and deckstudio.D.TEAL in ask                  # brand colours by token, none left unfilled
    with deck.use_brand("deciem"), worlds.use("riso-poster"):
        assert deckstudio.picture_request("an advising office") != ask


def test_every_world_can_be_hand_picked_and_approval_only_orders_them():
    # owner, 2 Dec: "give the user the ability to hand select any image style with any theme"
    ids = [w["id"] for w in worlds.listing()]
    assert ids[0] == worlds.DEFAULT and ids[-1] == worlds.NONE and len(ids) == 16
    assert worlds.get("patent-drawing")["label"] == "Patent drawing" and worlds.clean("Patent-Drawing") == "patent-drawing"
    assert worlds.clean("riso-poster") == "riso-poster" and worlds.clean("not-a-style") == ""
    for w in worlds._CAT["worlds"]:                                # every record is complete and carries no literal colour
        assert w["lineage"] and w["people"] in worlds.PEOPLE and w["ground"] in ("light", "dark")
        assert "#" not in w["law"].replace("#{", "") and "—" not in w["law"]


def test_the_deal_is_the_same_every_time(monkeypatch):
    monkeypatch.setenv("IA_NEXT_WORLDS_ALL", "1")
    a = worlds.deal("the onboarding journey of a first-year student, phase by phase", "task_1")
    assert a == worlds.deal("the onboarding journey of a first-year student, phase by phase", "task_1") and a != worlds.NONE
    assert worlds.deal("", "x") == worlds.DEFAULT
    assert worlds.of({"pictures": "riso-poster"}) == "riso-poster" and worlds.of({}) == worlds.DEFAULT


def test_the_plan_card_offers_the_picture_style_and_no_picture_draws_none():
    from ia_next import agent
    tool = next(t for t in deck.TOOLS if t["name"] == "start_deck") if hasattr(deck, "TOOLS") else None
    if tool:
        assert tool["input_schema"]["properties"]["pictures"]["enum"] == worlds.choices()
    assert plan.OPTION_LABELS["pictures"] == "Pictures" and plan.VALUE_LABELS["architect-line"] == "Architect's line"
    with worlds.use(worlds.NONE):
        assert not worlds.draws()
    assert worlds.draws(worlds.DEFAULT)


def test_a_picked_style_holds_for_the_engagement(monkeypatch, tmp_path):
    from ia_next import store
    monkeypatch.setattr(store, "safe_path", lambda eid, rel: str(tmp_path / f"{eid}_{rel}"))
    assert worlds.kept("eng_a") == "" and worlds.of({}, "t", "eng_a") == worlds.DEFAULT
    worlds.remember("eng_a", "riso-poster")
    assert worlds.of({}, "t", "eng_a") == "riso-poster" and worlds.of({}, "t", "eng_b") == worlds.DEFAULT
    assert worlds.of({"pictures": worlds.DEFAULT}, "t", "eng_a") == worlds.DEFAULT      # a pick for this task still wins
    worlds.remember("eng_a", "not-a-style")
    assert worlds.kept("eng_a") == "riso-poster"

