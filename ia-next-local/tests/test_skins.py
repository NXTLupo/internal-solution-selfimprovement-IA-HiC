"""Hallmark theme skins (3 Dec, owner: "selecting a theme doesn't at all dramatically change the deck appearance or any of
the deliverables appearances ... Some themes just change font colors to something barely legible!")."""
import re

from ia_next import deck, materials, skins

BRANDS = ("nxt", "nu", "deciem", "theme")
LITERAL = re.compile(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\boklch\(")


def _themes():
    return [t["id"] for t in materials.listing() if skins.load(t["id"])]


def test_every_theme_has_a_skin_written_only_on_its_own_tokens():
    names = _themes()
    assert len(names) >= 40                              # the analysis of the full Hallmark repo, theme by theme
    for slug in names:
        sk = skins.load(slug)
        assert sk["roles"] and sk["deck"], slug
        for role, fields in sk["roles"].items():
            for f, v in fields.items():
                assert skins.ok(v, skins.FIELDS[role][f]), (slug, role, f, v)
                if not v.startswith('url("data:'):
                    assert not LITERAL.search(v), (slug, role, f, v)
        for role, decls in sk["extra"].items():
            for p, v in decls.items():
                assert skins.ok(v, skins.EXTRA[p]) and not LITERAL.search(v), (slug, role, p, v)


def test_every_surface_and_every_kind_of_text_on_it_reads_in_every_theme_and_brand():
    for slug in _themes():
        sk = skins.load(slug)
        for b in BRANDS:
            tok = skins.tokens(slug, b)
            surf = skins.surfaces(sk, tok)
            for name, (bg, fg) in surf.items():
                assert materials.contrast(fg, bg) >= 4.5, (slug, b, name, fg, bg)
            for role in skins.TEXT:
                for on in surf:
                    if on == "th":
                        continue
                    c = skins._text_colour(role, on, sk, tok, surf)
                    assert materials.contrast(c, surf[on][0]) >= 4.5, (slug, b, role, on, c)


def test_the_stylesheet_gives_every_role_its_treatment_in_resolved_colours():
    els = [{"selector": f".x-{r}-{on}", "role": r, "on": on} for r in skins.ROLES if r != "mark"
           for on in ("page", "panel", "strong")]
    for slug in ("sticker", "terminal", "halftone"):
        if not skins.load(slug):
            continue
        for b in BRANDS:
            css = skins.rules(slug, b, None, elements=els)
            assert "var(--color-" not in css and "!important" in css, (slug, b)
            assert ".x-panel-page" in css and ".x-title-strong" in css
    assert skins.rules("", "nxt", None, elements=els) == ""


def test_a_theme_reaches_the_page_through_the_kit_and_the_brand_page_is_untouched():
    plain = deck.brand_kit("nu", "journey")["css"]
    assert "hallmark skin" not in plain
    if skins.composition().get("journey") and skins.load("sticker"):
        with materials.use("sticker"):
            css = deck.brand_kit("nu", "journey")["css"]
        assert "hallmark skin: sticker" in css


def test_a_themed_page_embeds_its_theme_faces():
    face = materials.faces("halftone")[0]
    assert f"font-family:'{face}'" in deck.font_faces_css([face])


def test_the_composition_names_every_form_and_puts_each_element_on_the_surface_it_sits_on():
    # 3 Dec legibility audit: a section mapped as a control (Broadside filled the PRD in ink), a quote's cite declared
    # on the panel under the quote (Dusk), footnote links coloured for the page inside cards
    comp = skins.composition()
    from ia_next import lookpreview
    forms = {lookpreview.form(d["id"]) for d in materials.deliverables()} - {""}
    assert forms <= set(comp), forms - set(comp)
    by = {(k, e["selector"]): e for k, v in comp.items() for e in v}
    assert by[("document", "details.sec")]["role"] == "rule"
    assert by[("study:faq", ".study blockquote cite")]["on"] == "quote"
    assert by[("personas", "sup.fn a")]["on"] == "inherit"
    assert by[("deck", "section.slide.cover > footer, section.slide.closing > footer")]["on"] == "strong"


def test_a_themed_page_is_drawn_on_the_themes_own_ground_with_its_faces():
    from ia_next import lookpreview
    with materials.use("manifesto"):
        paper = materials.fit("manifesto", "nxt")["--color-paper"]
    for kind in ("journey_map", "artifact:prd", "artifact:quiz", "diagram", "datatable"):
        page = lookpreview.render(kind, "nxt", "manifesto", "typographic")
        assert "background:#FFFFFF" not in page.replace(" ", ""), kind      # no surface left in literal white
        assert "@font-face" in page and "hallmark skin" in page, kind
    assert lookpreview.render("journey_map", "nxt") != lookpreview.render("journey_map", "nxt", "manifesto")
    assert paper


def test_the_decks_mark_follows_the_ground_it_is_drawn_on():
    from ia_next import deckstudio
    with materials.use("manifesto"), deck.use_brand("nxt"):
        assert deckstudio._dark_ground("cover", html=True)       # the skin paints the cover with the dark strong surface
        assert deckstudio._dark_ground("statement")              # the dark theme's paper
    with materials.use("brand"), deck.use_brand("nxt"):
        assert deckstudio._dark_ground("cover") and not deckstudio._dark_ground("statement")


def test_a_surface_drops_the_page_texture_so_its_own_fill_shows():
    # 3 Dec, the contact sheet: Hum's dot grain sits on an opaque cream base; on a deck cover (a section.slide, so both
    # page and strong surface) it hid the dark fill and the light title vanished
    css = skins.rules("hum", "nu", {}, "deck")
    cover = [b for b in css.split("}") if "section.cover" in b and "background-color" in b]
    assert cover and all("background-image:none" in b.replace(" ", "") for b in cover)
    page = [b for b in css.split("}") if "section.slide)" in b and "radial-gradient" in b]
    assert page                                            # the page keeps its grain


def test_small_text_on_a_plain_brand_page_reads_from_a_darker_token_of_the_same_brand():
    # 3 Dec, owner chose "Darker brand token": NXT's cyan kicker read 2.5:1 on white, DECIEM's pink 3.1:1, Northeastern's
    # grey source lines 4.1:1 on its panel and its red numbers 2.7 to 3.1:1 on navy
    brands = deck.load_brands()
    for name, b in brands.items():
        assert deck.contrast(b["KICKER_ON_LIGHT"], b["PAPER"]) >= 4.5, name
        assert min(deck.contrast(b["MUTED"], b["PAPER"]), deck.contrast(b["MUTED"], b["BAND"])) >= 4.5, name
        assert deck.contrast(b["ACCENT_ON_DARK"], b["RAIL"]) >= 4.5, name
        assert deck.contrast(b["ACCENT_ON_DEEP"], b["TEAL"]) >= 3.0, name
    assert brands["nxt"]["KICKER_ON_LIGHT"] == brands["nxt"]["TEAL"]           # the brand's own darker token
    assert brands["nxt"]["ACCENT_ON_DARK"] == brands["nxt"]["ACCENT"]          # chartreuse already reads on the rail
    assert brands["nu"]["KICKER_ON_LIGHT"] == brands["nu"]["CYAN"]             # NU red reads on white: unchanged
    assert brands["nu"]["MUTED"] == brands["nu"]["INK"]
    assert "--accent-on-dark:" in deck.brand_kit("nu")["css"]


def test_the_powerpoint_cover_takes_the_page_covers_ground_and_its_type_reads(tmp_path):
    # 3 Dec, owner chose "Match the dark cover": in a dark theme the web cover is dark and the PowerPoint cover was light
    import io
    from pptx import Presentation
    from ia_next import deckstudio
    with materials.use("manifesto"), deck.use_brand("nxt"):
        ground, ink = deckstudio._cover_ground()
        assert deckstudio._dark_ground("cover") and deckstudio._dark_ground("cover", html=True)
        assert deck.contrast(ink, ground) >= 4.5
        slides = deckstudio.normalize([{"layout": "cover", "kicker": "", "title": "Riders give up at the ticket machine",
                                        "subtitle": "The zone map hangs on the far wall", "takeaway": "", "points": [],
                                        "cards": [], "table": {"columns": [], "rows": []}, "steps": [],
                                        "arch": {"sources": [], "layer": {"name": "", "items": []}, "views": []},
                                        "quote": "", "source_id": "", "cites": [], "image_prompt": "", "notes": "n"}], [])
        out = str(tmp_path / "dark.pptx")
        deckstudio.write_pptx(slides, [], out, "Riders", "Riders")
    cover = Presentation(out).slides[0]
    assert str(cover.background.fill.fore_color.rgb) == ground
    title = next(sh for sh in cover.shapes if sh.has_text_frame and "ticket machine" in sh.text_frame.text)
    colour = str(title.text_frame.paragraphs[0].runs[0].font.color.rgb)
    assert deck.contrast(colour, ground) >= 4.5
    with materials.use("brand"), deck.use_brand("nxt"):
        assert deckstudio._cover_ground() == (deck.RAIL, deck.PAPER)          # the brand's own cover is unchanged


def test_the_deciem_lockup_reads_on_a_dark_theme_cover(tmp_path):
    # 3 Dec: in a dark theme the paper is dark too, and the lockup drawn in paper colour vanished on both covers
    from pptx import Presentation
    from ia_next import deckstudio
    with materials.use("manifesto"), deck.use_brand("deciem"):
        ground, _ = deckstudio._cover_ground()
        svg = deckstudio.brand_mark_svg("mark", True)
        slides = deckstudio.normalize([{"layout": "cover", "kicker": "", "title": "Riders give up at the ticket machine",
                                        "subtitle": "", "takeaway": "", "points": [], "cards": [],
                                        "table": {"columns": [], "rows": []}, "steps": [],
                                        "arch": {"sources": [], "layer": {"name": "", "items": []}, "views": []},
                                        "quote": "", "source_id": "", "cites": [], "image_prompt": "", "notes": "n"}], [])
        out = str(tmp_path / "d.pptx")
        deckstudio.write_pptx(slides, [], out, "Riders", "Riders")
        light = max((deck.PAPER, deck.INK), key=lambda c: materials.luminance("#" + c))
    assert f"#{light}" in svg and deck.contrast(light, ground) >= 4.5
    box = next(sh for sh in Presentation(out).slides[0].shapes if sh.name == "Brand lockup")
    assert deck.contrast(str(box.text_frame.paragraphs[-1].runs[0].font.color.rgb), ground) >= 4.5
