"""The Look picker (2 Dec): any page theme with any picture style, chosen on the plan card and previewed first."""
import re
import pytest

from fastapi.testclient import TestClient

from ia_next import app as appmod
from ia_next import deck, deckstudio, materials, plan, themepreview, worlds

client = TestClient(appmod.app)


def test_the_preview_page_and_its_parts_are_served():
    r = client.get("/design/")
    assert r.status_code == 200 and "const T = [" in r.text and "__THEMES__" not in r.text
    assert client.get("/design/kits/blueprint.css").status_code == 200
    assert client.get("/design/kits/not-a-theme.css").status_code == 404
    assert client.get("/design/hallmark/riso.jpg").status_code == 200
    assert client.get("/design/pictures/..%2Fsecret.png").status_code == 404
    assert client.get("/design/pictures/never_drawn_place.png").status_code == 404


def test_every_theme_and_every_picture_style_can_be_combined():
    j = client.get("/api/design/looks").json()
    assert len(j["themes"]) == 51 and j["themes"][0]["id"] == materials.BRAND and j["default_theme"] == materials.BRAND
    ids = [p["id"] for p in j["pictures"]]
    assert ids[0] == worlds.DEFAULT and worlds.HALLMARK in ids and len(ids) == 17
    assert worlds.get("patent-drawing")["id"] == "patent-drawing"            # a hand-picked style is honoured


def test_no_picture_draws_no_sample():
    assert client.post("/api/design/sample", json={"brand": "nu", "theme": "riso", "pictures": worlds.NONE}).json() == {"name": ""}


def test_the_plan_card_offers_theme_and_pictures_for_every_picture_maker():
    for tool in ("start_deck", "start_diagram", "start_journey_map"):
        keys = {o["key"]: o for o in plan.options_for(tool, {}, "")}
        assert keys["theme"]["value"] == materials.BRAND and len(keys["theme"]["choices"]) == 51
        assert keys["pictures"]["value"] == worlds.DEFAULT


def test_a_theme_sets_the_render_roles_and_the_pictures_follow():
    with deck.use_brand("nu"):
        plain = (deck.PAPER, deck.DISPLAY_FONT)
    with materials.use("riso"), deck.use_brand("nu"):
        assert (deck.PAPER, deck.DISPLAY_FONT) != plain and deck.ACCENT == "C8102E"      # the brand accent stays
        with worlds.use("linocut"):
            ask = deckstudio.picture_request("an advising office")
        assert deck.ACCENT in ask and "gouge" in ask
        with worlds.use(worlds.HALLMARK):
            assert "Riso manner" in deckstudio.picture_request("an advising office")
    with deck.use_brand("nu"):
        assert (deck.PAPER, deck.DISPLAY_FONT) == plain                            # and leaves with the task
    with worlds.use(worlds.HALLMARK), deck.use_brand("nxt"):                          # no theme: the default picture
        assert deckstudio.picture_request("a desk").endswith(deckstudio.illustration_style())


def test_every_example_picture_shows_what_its_slide_is_about():
    # owner, 2 Dec: "make sure the images match the content so that the AI doesn't get confused ... with few shot"
    page = themepreview.PAGE
    words = lambda t: {w for w in re.findall(r"[a-z]{4,}", t.lower())} - {"with", "that", "from", "their", "beside", "away"}
    used = set(re.findall(r"pic\('([a-z]+)'\)", page))
    assert used == set(themepreview.SUBJECTS)
    for key, (slide, what) in themepreview.SUBJECTS.items():
        markup = next(x for x in page.split("\n '") if f"pic('{key}')" in x)
        assert len(words(what) & words(markup)) >= 2, (key, words(what) & words(markup))
    assert deckstudio.names_a_person(themepreview.SUBJECTS["per"][1])
    assert not deckstudio.names_a_person(themepreview.SUBJECTS["cover"][1])
    assert "desk" not in deckstudio.picture_request(themepreview.SUBJECTS["cover"][1])       # no office in a station


def test_own_backgrounds_keep_every_text_readable():
    for slug in ("riso", "blueprint", "newsprint"):
        for look in ({"paper": "#16233C"}, {"panel": "#115054"}, {"paper": "#0D0D0D", "panel": "#F5F5C8"}, {"paper": "#FFFFFF"}):
            f = materials.recolour(materials.fit(slug, "nu"), look.get("paper"), look.get("panel"))
            assert materials.contrast(f["--color-ink"], f["--color-paper"]) >= 7, (slug, look)
            assert materials.contrast(f["--color-ink"], f["--color-paper-2"]) >= 4.4, (slug, look)
            assert materials.contrast(f["--color-accent-text"], f["--color-paper"]) >= 4.4, (slug, look)
            if look.get("paper"):
                assert f["--color-paper"] == look["paper"]                      # the page is exactly theirs
    j = client.get("/api/design/css", params={"theme": "riso", "brand": "nxt", "paper": "0D0D0D", "panel": "F5F5C8"}).json()
    assert j["paper"] == "#0D0D0D" and j["panel"] != "#F5F5C8"                  # moved so the type reads, and said so
    assert "--color-paper:#FFFFFF" in client.get("/api/design/css", params={"brand": "nu", "paper": "ffffff"}).json()["css"]


def test_the_brand_faces_replace_every_theme_face():
    # owner, 2 Dec: "the brand fonts are switching across themes EVEN though I have Brand fonts selected"
    for b in ("nxt", "nu", "deciem"):
        f = materials._TOKENS[b]["font"]
        mine = {f["display"], f["body"], f.get("mono") or f["body"]}
        for t in materials.listing():
            faces = set(re.findall(r'--font-[a-z0-9-]+:"([^"]+)"', materials.css(t["id"], b, brand_type=True)))
            assert faces <= mine, (b, t["id"], faces - mine)
    with materials.use("riso", {"type": "brand"}), deck.use_brand("nu"):
        assert deck.DISPLAY_FONT == "Lato"
    with materials.use("riso", {"paper": "#16233C"}), deck.use_brand("nxt"):
        assert deck.PAPER == "16233C"
    with materials.use(materials.BRAND, {"paper": "#0D0D0D"}), deck.use_brand("nxt"):
        assert deck.PAPER == "0D0D0D" and materials.contrast("#" + deck.INK, "#0D0D0D") >= 7


def test_each_kind_of_work_keeps_its_own_starting_look():
    # owner, 2 Dec: "i want the ability to set default themes for each deliverable separately", set in the Looks gallery
    assert client.put("/api/design/defaults", json={"kind": "not_a_deliverable", "theme": "riso"}).status_code == 400
    j = client.get("/api/design/looks").json()
    ids = {d["id"] for d in j["deliverables"]}
    assert {"deck", "diagram", "journey_map", "artifact:report"} <= ids and j["tool_kind"]["start_deck"] == "deck"
    try:
        r = client.put("/api/design/defaults", json={"kind": "deck", "theme": "riso", "pictures": "linocut",
                                                     "look": {"paper": "#F7F4EC", "type": "brand"}}).json()["defaults"]
        assert r["deck"] == {"theme": "riso", "pictures": "linocut", "look": {"paper": "#F7F4EC", "type": "brand"}}
        deck_opts = {o["key"]: o["value"] for o in plan.options_for("start_deck", {}, "")}
        journey = {o["key"]: o["value"] for o in plan.options_for("start_journey_map", {}, "")}
        assert deck_opts["theme"] == "riso" and deck_opts["pictures"] == "linocut"
        assert journey["theme"] == materials.BRAND and journey["pictures"] == worlds.DEFAULT       # its own, untouched
        assert {o["key"]: o["value"] for o in plan.options_for("start_deck", {"theme": "blueprint"}, "")}["theme"] == "blueprint"
        assert "look" not in plan.apply_options("start_deck", {}, {}, "")      # the default applies when the task renders
        assert client.get("/api/design/looks").json()["defaults"]["deck"]["theme"] == "riso"
        every = client.put("/api/design/defaults", json={"kind": "*", "theme": "blueprint"}).json()["defaults"]
        assert len(every) == len(ids) and every["artifact:report"]["theme"] == "blueprint"
    finally:
        assert client.put("/api/design/defaults", json={"kind": "*"}).json()["defaults"] == {}


def test_a_task_with_no_look_of_its_own_draws_in_its_kinds_default(monkeypatch):
    from ia_next import store
    task = {"kind": "deck", "brief": {"goal": "a deck"}}
    monkeypatch.setattr(store, "current_task", lambda: ("t_look", None))
    monkeypatch.setattr(store, "get_task", lambda tid: task)
    try:
        materials.set_default("deck", "riso", "linocut", {"paper": "#F7F4EC"})
        assert materials.current() == "riso" and materials.current_look() == {"paper": "#F7F4EC"}
        assert worlds.current()["id"] == "linocut"
        task["brief"] = {"goal": "a deck", "theme": materials.BRAND, "pictures": worlds.DEFAULT, "look": {}}
        assert materials.current() == "" and materials.current_look() == {}       # picked on purpose: Brand standard
        assert worlds.current()["id"] == worlds.DEFAULT
        task.update(kind="artifact", brief={"kind": "report"})
        assert materials.kind_of(task) == "artifact:report" and materials.current() == ""   # no default for documents
    finally:
        materials.set_default("deck")


def test_saved_colours_stay_with_the_theme_they_were_saved_with(monkeypatch):
    # 3 Dec, owner: "none of the theme's own styles work!" A deck default of white paper and teal ink, saved with the
    # brand's pages, was laid over every theme a run picked; only the type adjustments may carry to another theme.
    from ia_next import plan, store
    task = {"kind": "deck", "brief": {"goal": "a deck"}}
    monkeypatch.setattr(store, "current_task", lambda: ("t_look", None))
    monkeypatch.setattr(store, "get_task", lambda tid: task)
    saved = {"paper": "#FFFFFF", "ink": "#115054", "accent": "#115054", "head_size": 1.2, "head_weight": 500}
    try:
        materials.set_default("deck", materials.BRAND, "", saved)
        assert materials.current_look() == materials.clean_look(saved)              # the saved theme: all of it
        task["brief"] = {"goal": "a deck", "theme": "hedgerow"}                      # a theme picked elsewhere
        assert materials.current() == "hedgerow" and materials.current_look() == {"head_size": 1.2, "head_weight": 500}
        assert materials.default_look("deck", "hedgerow") == {"head_size": 1.2, "head_weight": 500}
        assert materials.default_look("deck", materials.BRAND) == materials.clean_look(saved)
        card = plan.options_for("start_deck", {"theme": "hedgerow"}, "")
        assert any(o["key"] == "theme" and o["value"] == "hedgerow" for o in card)
    finally:
        materials.set_default("deck")


def test_the_theme_in_force_is_the_composers_reference():
    # the goal (2 Dec): the Hallmark themes as references for the composers, beside Impeccable's craft floor
    from ia_next import builder
    assert materials.reference(materials.BRAND) == "" and materials.reference() == ""
    with materials.use("riso"), worlds.use("linocut"):
        ref = materials.reference()
    assert ref.startswith("\n\nThe page theme for this piece is Riso") and "Its voice:" in ref and "Its do-nots:" in ref
    assert "Linocut" in ref and "inside a cited quote" in ref and "```" not in ref and "**" not in ref
    # (3 Dec) the gallery's slide and picture pairs are the composer's worked examples
    assert all(f'the slide "{s}" has the picture "{p}"' in ref for s, p in themepreview.SUBJECTS.values())
    with materials.use("riso"), worlds.use(worlds.NONE):
        assert "has the picture" not in materials.reference()                    # no pictures, no picture examples
    for t in materials.listing():
        r = materials.reference(t["id"])
        assert "Its voice:" in r and r.count("\n") >= 4 and len(r) < 3800, t["id"]
        assert "Its signature devices, from its own site:" in r, t["id"]           # (3 Dec) from the full Hallmark repo
    seen = []
    spec = builder.Spec("x", system="SYSTEM", what="x", steps=[builder.Step("one", "msg", {"type": "object"}, required=True)])
    ask = lambda system, message, schema, **o: seen.append(system) or {}
    builder.run(spec, "", ask, "m")
    with materials.use("riso"):
        builder.run(spec, "", ask, "m")
    assert seen[0] == "SYSTEM" and seen[1].startswith("SYSTEM\n\nThe page theme for this piece is Riso")
    # (3 Dec) the journey map's ask dropped the system prompt, so the theme never reached its model
    from ia_next import journeymap
    sent = []

    def jm_ask(model, msg, schema, ledger, system=None):
        sent.append(system)
        raise RuntimeError("stop after the first step")
    for theme in ("", "riso"):
        with materials.use(theme), pytest.raises(Exception):
            journeymap.compose("a first-year student", "the first month", "material", "m", ask=jm_ask)
    assert sent[0] is None                                                   # no theme: the request is as before
    assert sent[1].startswith(journeymap.SYSTEM + "\n\nThe page theme for this piece is Riso")


def test_a_click_changes_one_role_everywhere_and_text_still_reads():
    # owner, 3 Dec: "select regions, text, images, etc., by clicking on them, to be able to intelligently change their
    # colors, type size and weight, and image styles"
    from pptx import Presentation
    from pptx.util import Pt
    got = materials.clean_look({"ink": "f5f5c8", "head": "#C8102E", "accent": "nope", "head_size": "1.2",
                                "head_weight": 650, "body_size": 1.08, "brand": "nu"})
    assert got == {"ink": "#F5F5C8", "head": "#C8102E", "head_size": 1.2, "body_size": 1.08}     # brand is never kept
    f = materials.recolour(materials.fit("riso", "nxt"), "#FFFFFF", None, "#F5F5C8", "#FB48C4")
    assert materials.contrast(f["--color-ink"], "#FFFFFF") >= 4.5                    # a pale text colour moved until it reads
    assert f["--color-accent"] == "#FB48C4"
    assert materials.contrast(f["--color-on-accent"], "#FB48C4") >= 4.5
    assert materials.look_rules({}, "#FFFFFF") == ""
    rules = materials.look_rules({"head": "#C8102E", "head_size": 1.1, "head_weight": 700, "body_size": 1.15}, "#FFFFFF",
                                 scope=".stage", heads="h1,h2,h3,.d")
    assert ".stage :is(h1,h2,h3,.d){zoom:1.1}" in rules and "font-weight:700!important" in rules
    assert "rgb(from currentColor" in rules and ":is(p,li,dd,blockquote,figcaption){zoom:1.15}" in rules
    look = {"head": "#C8102E", "head_size": 1.2, "head_weight": 400, "body_size": 1.15}
    with materials.use("riso", look), deck.use_brand("nxt"):
        assert (deck.HEAD_SCALE, deck.HEAD_WEIGHT, deck.BODY_SCALE) == (1.2, 400, 1.15) and deck.HEAD_INK
        run = Presentation().slides.add_slide(Presentation().slide_layouts[6]).shapes.add_textbox(0, 0, 9, 9).text_frame.paragraphs[0].add_run()
        deck._font(run, deck.DISPLAY_FONT, 20, deck.INK, bold=True)
        assert run.font.size == Pt(23) and run.font.bold is False and str(run.font.color.rgb) == deck.HEAD_INK
        deck._font(run, deck.DISPLAY_FONT, 20, "FFFFFF")
        assert str(run.font.color.rgb) == "FFFFFF"                                  # a light title on a dark band keeps its type
        deck._font(run, deck.BODY_FONT, 10, deck.INK)
        assert run.font.size == Pt(11.5)
    with materials.use("riso", look):                     # brand_kit takes the brand itself (use_brand's lock is not re-entrant)
        assert "rgb(from currentColor" in deck.brand_kit("nxt")["css"]
    with materials.use(materials.BRAND, {"accent": "#FB48C4"}), deck.use_brand("nxt"):
        assert deck.ACCENT == "FB48C4"
    with deck.use_brand("nxt"):
        assert (deck.HEAD_SCALE, deck.HEAD_WEIGHT, deck.HEAD_INK) == (1.0, 0, "")     # nothing set, nothing changes
    j = client.get("/api/design/css", params={"theme": "riso", "brand": "nu", "look": '{"head": "#FFFFFF", "head_size": 1.2}'}).json()
    assert ".stage :is(h1,h2,h3,.d){zoom:1.2}" in j["rules"] and j["head"] != "#FFFFFF"   # white headings on a pale page are moved
    assert client.get("/api/design/looks").json()["ink_swatches"]["deciem"]


def test_the_document_and_prototype_writers_carry_the_theme_reference(monkeypatch):
    """(3 Dec, composer check) The page theme rides beside the craft floor in every writer that has one. The document
    writer (PRD, roadmap, strategy, report ...) and the prototype's spec writer call the model directly, outside
    builder.run, and never saw it; without a theme they ask exactly as before."""
    from ia_next import localartifact, materials, protokit, providers
    seen = []

    def chat(model, system, msgs, *a, **k):
        seen.append(system)
        raise providers.ProviderError("stop here")
    monkeypatch.setattr(providers, "chat", chat)
    corpus = '<source id="S1" title="Rider interviews">I stood at the machine for ages.</source>'
    for theme in (materials.BRAND, "carnival"):
        with materials.use(theme, {}):
            try:
                localartifact.generate("prd", "nxt", "First-time riders", corpus)
            except Exception:
                pass
    assert "page theme for this piece" not in seen[0]
    assert "page theme for this piece is Carnival" in seen[-1] and seen[-1].startswith(seen[0])
    import inspect
    assert "SPEC_SYSTEM + materials.reference()" in inspect.getsource(protokit)


def test_a_theme_picture_takes_its_subject_from_the_slide():
    """(3 Dec) The theme gives a picture its framing, light and print; the slide gives the subject. Carnival's photo note
    ("one subject filling the frame: the bottle in a hand ... a flat accent block with a fact may overlap a corner")
    drew a hand and a bottle over an empty ticket hall, with made-up lettering. No theme's direction carries its own
    example subjects, hands as a subject, or words set on the picture."""
    from ia_next import materials
    for t in materials.listing():
        law = materials.picture(t["id"])["law"]
        frame = law.split("What the picture shows and how it is framed: ", 1)[-1] if "framed: " in law else ""
        assert ":" not in frame.replace("21:9", ""), (t["id"], frame)
        assert not re.search(r"\b(facts?|hands?|bottle|type|name)\b", frame, re.I), (t["id"], frame)
    assert "21:9" in materials.picture("lumen")["law"]
