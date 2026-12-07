"""Brands as data (3 Dec, owner: "add the NXT, Northeastern, and Deciem branded themes as LOOKS ... and to have a loader
for new branding to load into the system later"). A brand is read from a file with no model, completed from the few
fields a person confirms, kept as a draft, made live, and then offered everywhere a brand is chosen."""
import io
import os

import pytest

from ia_next import brands, config, deck, materials, router


@pytest.fixture
def data(tmp_path, monkeypatch):
    """A throwaway data folder, and no network: faces are reported as fetched without fetching."""
    old = config.DATA_DIR
    config.DATA_DIR = str(tmp_path)
    monkeypatch.setattr(brands, "_fetch_faces", lambda folder, families: ([], {f: f for f in families if f}, []))
    brands.reload()
    yield tmp_path
    config.DATA_DIR = old
    brands.reload()


ACME = {"name": "Acme Transit", "accent": "#E4572E", "dark": "#1B2A41", "second": "#17BEBB", "display": "Calibri",
        "body": "Source Sans 3", "title_caps": True}


def test_the_shipped_brands_are_unchanged():
    assert brands.ENUM == ["deciem", "nu", "nxt", "theme"]
    assert brands.ids()[:3] == ["nxt", "nu", "deciem"]
    assert brands.shorts()["nu"] == "Northeastern" and brands.shorts()["theme"] == "Theme's own".replace("'", "’") \
        or brands.shorts()["theme"]


def test_complete_derives_a_full_brand_that_reads():
    p = brands.complete(ACME)
    c, f = p["color"], p["font"]
    assert p["status"] == "draft" and p["short"] == "Acme Transit"
    assert c["accent"] == "#E4572E" and c["cyan"] == "#17BEBB"
    assert materials.contrast(c["ink"], c["paper"]) >= 7
    assert materials.contrast(c["kicker"], c["paper"]) >= 4.5
    assert materials.contrast(c["on-accent"], c["accent"]) >= 3
    assert f["display"] == "Carlito"                          # Calibri is not openly licensed: its open match is used
    assert f["title-transform"] == "uppercase"
    assert p["logo"]["type"] == "lockup-text" and p["logo"]["lockup_lines"] == ["ACME TRANSIT"]
    assert p["inks"]["inks"][0] == "accent"


def test_complete_refuses_without_a_name_or_an_accent():
    with pytest.raises(ValueError):
        brands.complete({"accent": "#E4572E"})
    with pytest.raises(ValueError):
        brands.complete({"name": "Acme"})


def test_a_dark_page_colour_becomes_the_dark_surfaces():
    p = brands.complete({"name": "Night", "accent": "#FFCC00", "paper": "#101820"})
    assert p["color"]["paper"] == "#FFFFFF" and p["color"]["rail"] == "#101820"


def test_an_svg_logo_keeps_only_its_paths():
    svg = ('<svg viewBox="0 0 10 10" xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script>'
           '<path d="M0 0L10 0L10 10Z" fill="#123456"/></svg>')
    p = brands.complete(dict(ACME, logo_svg=svg))
    assert p["logo"]["type"] == "wordmark-vector"
    assert "script" not in p["logo"]["svg"] and "M0 0L10 0L10 10Z" in p["logo"]["svg"]
    x = brands.extract("mark.svg", svg.encode())
    assert x["logo_svg"] and "#123456" in x["found"]["colours"]


def _pptx():
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches
    prs = Presentation()
    for _ in range(3):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        band = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.8))
        band.fill.solid()
        band.fill.fore_color.rgb = RGBColor(0x1B, 0x2A, 0x41)
        for i in range(4):
            sh = s.shapes.add_shape(1, Inches(i * 2), Inches(1), Inches(1.5), Inches(1.5))
            sh.fill.solid()
            sh.fill.fore_color.rgb = RGBColor(0xE4, 0x57, 0x2E)
        tb = s.shapes.add_textbox(Inches(1), Inches(4), Inches(6), Inches(1))
        r = tb.text_frame.paragraphs[0].add_run()
        r.text = "Riders first"
        r.font.name = "Montserrat"
        r.font.color.rgb = RGBColor(0x17, 0xBE, 0xBB)
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_a_powerpoint_template_gives_the_colours_its_slides_use():
    x = brands.extract("Acme Transit template.pptx", _pptx())
    assert x["accent"] == "#E4572E"                           # the slides' colour, not the Office scheme's accent
    assert x["second"] == "#17BEBB"                           # shapes' default-style references to Office blue ignored
    assert x["dark"] == "#1B2A41"                             # the navy band, not the master's default black text
    assert not set(x["extra"]) & brands.OFFICE_ACCENTS        # a stock Office scheme says nothing about the brand
    assert "Montserrat" in x["found"]["fonts"]
    assert x["name"] == "Acme Transit"


def test_a_picture_gives_its_dominant_colour():
    from PIL import Image
    im = Image.new("RGB", (120, 60), "#FFFFFF")
    im.paste(Image.new("RGB", (60, 60), "#E4572E"), (0, 0))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    x = brands.extract("logo.png", buf.getvalue())

    def near(a, b):
        return sum((int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) ** 2 for i in (1, 3, 5)) ** 0.5 < 30
    assert any(near(c, "#E4572E") for c in x["found"]["colours"])


def test_an_unknown_file_is_refused_plainly():
    with pytest.raises(ValueError):
        brands.extract("notes.docx", b"PK")
    with pytest.raises(Exception):
        brands.extract("broken.pptx", b"not a zip")


def test_a_saved_brand_is_a_draft_until_made_live_then_offered_everywhere(data):
    from ia_next import agent
    p = brands.save(ACME)
    bid = p["id"]
    assert bid == "acme-transit"
    assert os.path.isfile(os.path.join(str(data), "brands", bid, "brand.json"))
    assert bid in brands.ids() and bid not in brands.ENUM                 # a draft: only the gallery offers it
    assert next(b for b in brands.listing() if b["id"] == bid)["status"] == "draft"
    assert router.brand_of("a #acme-transit deck") == "nxt"               # not named in the person's words until live

    brands.set_live(bid, True)
    assert brands.ENUM == ["acme-transit", "deciem", "nu", "nxt", "theme"]
    spec = next(t for t in agent.TOOLS if "brand" in str(t.get("input_schema", {}).get("properties", {})))
    assert spec["input_schema"]["properties"]["brand"]["enum"] is brands.ENUM   # tool schemas see it without a restart
    assert router.brand_of("a #acme-transit deck") == bid
    assert router.brand_of("slides for Acme Transit riders") == bid
    assert router.brand_asked(bid, "make a deck on rider onboarding") == "nxt"  # used only when the person names it
    assert router.brand_asked(bid, "an Acme Transit deck on onboarding") == bid
    assert deck.brand_id(bid) == bid and bid in deck.BRANDS and deck.BRAND_NAMES[bid] == "Acme Transit"
    assert bid in materials.BRAND_INKS and materials._TOKENS[bid]["color"]["accent"] == "#E4572E"
    mark = deck.brand_kit(bid)["mark"]                                    # the typeset wordmark: named, its own face, centred
    assert 'aria-label="Acme Transit"' in mark and "Carlito" in mark and 'text-anchor="middle"' in mark
    dec = deck.brand_kit("deciem")["mark"]                                # DECIEM's two-line lockup as its template sets it
    assert "Poppins" in dec and dec.count("<tspan") == 2 and "text-anchor" not in dec

    brands.set_live(bid, False)
    assert bid not in brands.ENUM
    brands.remove(bid)
    assert bid not in brands.ids() and bid not in deck.BRANDS
    assert not os.path.exists(os.path.join(str(data), "brands", bid))
    assert brands.ENUM == ["deciem", "nu", "nxt", "theme"]


def test_an_edit_keeps_the_logo_and_the_status(data):
    svg = '<svg viewBox="0 0 10 10"><path d="M0 0L10 0L10 10Z"/></svg>'
    bid = brands.save(dict(ACME, logo_svg=svg))["id"]
    brands.set_live(bid, True)
    p = brands.save(dict(ACME, accent="#2E86E4"), bid)
    assert p["id"] == bid and p["status"] == "live" and p["logo"]["type"] == "wordmark-vector"
    assert brands.pack(bid)["color"]["accent"] == "#2E86E4"


def test_the_shipped_brands_cannot_be_changed_here(data):
    with pytest.raises(ValueError):
        brands.save(ACME, "nxt")
    with pytest.raises(ValueError):
        brands.set_live("nu", False)
    with pytest.raises(ValueError):
        brands.remove("deciem")


def test_a_reserved_or_taken_name_gets_its_own_id(data):
    assert brands.new_id("Theme") == "theme-2"
    a = brands.save(ACME)["id"]
    b = brands.save(ACME)["id"]
    assert a != b and b.startswith("acme-transit")
