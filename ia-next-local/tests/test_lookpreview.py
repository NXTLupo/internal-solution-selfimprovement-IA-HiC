"""The Looks gallery shows each deliverable as itself (3 Dec, owner: "this is not a journey map it is a deck format of a
journey map! Editing the style of a journeymap should be done on the deliverable not the pptx form of that
deliverable!")."""
from fastapi.testclient import TestClient

from ia_next import app as appmod
from ia_next import lookpreview, materials

client = TestClient(appmod.app)


def test_every_deliverable_but_the_prototype_is_drawn_by_its_own_renderer():
    for d in materials.deliverables():
        f = lookpreview.form(d["id"])
        if d["id"] == "prototype":
            assert f == ""                                   # a model writes each prototype's screen: the specimen
            continue
        page = lookpreview.render(d["id"], "deciem", "riso", "architect-line", {"head": "#C8102E"})
        assert page.startswith("<!doctype html") and "</body>" in page, d["id"]
    jm = lookpreview.render("journey_map", "nxt")
    assert 'class="map"' in jm and 'class="phase"' in jm and "Dana, a new commuter" in jm   # the map, not its slides
    assert 'id="stage"' not in jm
    dk = lookpreview.render("deck", "nu", "riso")                 # the deck as its run writes deck.html, in the theme
    assert dk.count("<article") == 7 and "it was the machine that beat me" in dk and dk != lookpreview.render("deck", "nu")


def test_type_on_the_decks_dark_panels_reads_in_every_theme_and_brand():
    # 3 Dec, seen in the real deck preview: Carnival in DECIEM set the cover subtitle and kicker at 1.9:1
    from ia_next import deck
    for t in materials.listing():
        for b in ("nxt", "nu", "deciem", "theme"):
            with materials.use(t["id"]), deck.use_brand(b):
                for ground in (deck.RAIL, deck.TEAL):
                    assert materials.contrast("#" + deck.LIGHT, "#" + ground) >= 4.5, (t["id"], b)
                    # the paper is the type on the strong surfaces, and RAIL and TEAL are the ink of titles on the page
                    assert materials.contrast("#" + deck.PAPER, "#" + ground) >= 4.5, (t["id"], b, "paper")
                assert materials.contrast("#" + deck.KICKER_ON_DARK, "#" + deck.RAIL) >= 4.5, (t["id"], b)


def test_the_theme_and_the_look_reach_the_deliverable_as_a_run_draws_it():
    plain = lookpreview.render("journey_map", "nu")
    assert lookpreview.render("journey_map", "nu", "riso") != plain
    assert "zoom:1.2" in lookpreview.render("journey_map", "nu", "riso", "", {"head_size": 1.2})
    assert "zoom:1.2" not in plain
    assert "shown as" in lookpreview.fitted_note("nxt", "brand", {"head": "#FFFFFF"})          # white on white is moved


def test_the_preview_route_serves_the_real_page_with_click_to_change():
    r = client.get("/design/real", params={"kind": "artifact:personas", "brand": "nu", "theme": "brand", "edit": "1", "sel": "head"})
    assert r.status_code == 200 and "look:pick" in r.text and "Dana, the returning commuter" in r.text
    assert client.get("/design/real", params={"kind": "prototype"}).status_code == 404
    kinds = {d["id"]: d for d in client.get("/api/design/looks").json()["deliverables"]}
    assert kinds["journey_map"]["real"] and kinds["journey_map"]["slots"] == "per"
    assert kinds["deck"]["real"] and kinds["deck"]["slots"] == "cover,info,per" and not kinds["prototype"]["real"]


def test_every_sample_quote_is_copied_from_its_source():
    s = lookpreview.samples()
    text = {x["id"]: x["text"] for x in s["sources"]}
    by_title = {x["title"]: x["text"] for x in s["sources"]}
    found = []

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("text"), str) and o.get("source_id") in text:
                found.append((o["text"], text[o["source_id"]]))
            if isinstance(o.get("quote"), str) and o.get("source_id") in text:
                found.append((o["quote"], text[o["source_id"]]))
            if isinstance(o.get("quote"), str) and o.get("source") in by_title:
                found.append((o["quote"], by_title[o["source"]]))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk({k: v for k, v in s.items() if k != "sources"})
    assert len(found) > 30
    for q, src in found:
        assert q in src, q


def test_the_theme_can_be_drawn_unbranded_in_its_own_colours():
    # 3 Dec, owner: "there needs to be a pure theme selection option for the branding too!"
    from ia_next import deck, router
    own = materials.tokens("riso")["--color-accent"]
    assert materials.fit("riso", "theme")["--color-accent"] != materials.fit("riso", "nxt")["--color-accent"]
    assert "oklch" in own or own.startswith("#")
    kit = deck.brand_kit("theme")
    assert kit["mark"] == "" and kit["name"] == ""
    assert deck.brand_id("Theme’s own".replace("’", "'")) == "theme" and deck.brand_id("unbranded") == "theme"
    page = lookpreview.render("artifact:personas", "theme", "riso")
    assert "NXT Humans" not in page and "Northeastern" not in page
    assert router.brand_asked("theme", "make a deck for the board") == "nxt"          # never chosen for the person
    assert router.brand_asked("theme", "an unbranded deck in the theme") == "theme"
    assert client.get("/api/design/looks").json()["swatches"]["theme"]
