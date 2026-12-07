"""Page themes (ia_next/materials.py): every Hallmark theme fitted to every brand stays readable, keeps the brand's
accent, and every theme kit keeps the kit contract (ia_next/hallmark/kits/README.md)."""
import os
import re

import pytest

from ia_next import materials

BRANDS = ("nxt", "nu", "deciem")
SLUGS = [t["id"] for t in materials.listing()]
KITS = os.path.join(materials.HERE, "kits")


def test_fifty_themes_and_the_brand_choice():
    assert len(SLUGS) == 50
    assert materials.choices()[0] == materials.BRAND
    assert materials.clean("Blueprint") == "blueprint" and materials.clean("nope") == ""


@pytest.mark.parametrize("brand", BRANDS)
def test_every_theme_reads_in_every_brand(brand):
    accent = materials._TOKENS[brand]["color"]["accent"].upper()
    for slug in SLUGS:
        for stretch in (True, False):
            f = materials.fit(slug, brand, stretch)
            assert materials.contrast(f["--color-ink"], f["--color-paper"]) >= 7, (slug, brand, stretch)
            assert materials.contrast(f["--color-accent-text"], f["--color-paper"]) >= 4.4, (slug, brand, stretch)
            assert f["--color-accent"].upper() == accent, (slug, brand)
            assert materials.contrast(f["--color-on-accent"], f["--color-accent"]) >= 4.4, (slug, brand)


def test_stretched_keeps_the_themes_paper_and_strict_moves_it():
    assert materials.fit("blueprint", "nxt")["--color-paper"] == materials.fit("blueprint", "nu")["--color-paper"]
    assert materials.fit("blueprint", "nxt", False)["--color-paper"] != materials.fit("blueprint", "nxt")["--color-paper"]


def test_css_and_brief():
    css = materials.css("riso", "deciem")
    assert "--color-paper:" in css and "--font-display:" in css
    assert chr(0x2014) not in materials.brief("riso")
    assert materials.brief("riso").startswith("Page material: Riso")
    assert materials.deal("a timber frame architecture studio", "x")[0] == "blueprint"


def test_kits_keep_the_contract():
    assert materials.kit("blueprint") and materials.kit("nope") == ""
    for name in sorted(os.listdir(KITS)):
        if not name.endswith(".css"):
            continue
        slug, text = name[:-4], open(os.path.join(KITS, name), encoding="utf-8").read()
        assert slug in SLUGS, name
        body = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        body = re.sub(r'^\s*(?:@import url\("https://fonts\.googleapis\.com/[^"]+"\);\s*)+', "", body)   # extra weights of its faces
        assert body.strip().startswith(f'.stage[data-theme="{slug}"]'), name
        paint = re.sub(r"(?:-webkit-)?mask(?:-image)?:[^;}]*", "", body)     # a mask's black is opacity, not a colour
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|rgba|hsl|oklch|oklab)\(", paint), f"{name}: a literal colour"
        assert chr(0x2014) not in text, name
