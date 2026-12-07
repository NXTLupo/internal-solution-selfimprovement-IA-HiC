"""Theme faces travel inside a themed PowerPoint (5 Dec 2026, owner: "Embed theme fonts").

Only the brand faces were embedded, so a deck in a Hallmark theme named a face PowerPoint did not have (Carnival's Big
Shoulders Display) and PowerPoint drew a wider substitute that wrapped titles onto the table below.

    python theme_fonts.py build <fonts dir holding themes.json and themes/> <out dir>     (image build time)

`build` turns each theme web font (ia_next/fonts/themes, Latin subsets) into a TrueType file PowerPoint can embed: a
variable font is pinned to its listed weight, and each family keeps two files named as one family with a Regular and
a Bold member, so the face a slide names is the face PowerPoint finds. `families(used, have)` gives the embed entries
for the theme families a deck's text uses (gold_pptx_export._embed_gold_fonts adds them for that export only).
"""
import json
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "theme-fonts")


def slots(weights):
    """{"regular": weight, "bold": weight} for one family's weights: the regular is the weight nearest 400, the bold
    the heaviest from 600 up; a family drawn only heavy (a display face) uses its one weight for both."""
    ws = sorted({int(w) for w in weights})
    if not ws:
        return {}
    regular = min(ws, key=lambda w: (abs(w - 400), w))
    heavy = [w for w in ws if w >= 600]
    bold = heavy[-1] if heavy else None
    if bold is None and regular >= 600:
        bold = regular
    return {"regular": regular, **({"bold": bold} if bold else {})}


def families(used, have=(), out=OUT):
    """Embed entries ({"typeface", "regular", "bold"}, absolute TTF paths) for each theme family in `used` that is not
    already embedded (`have`); [] when the theme fonts were not built into this image."""
    try:
        with open(os.path.join(out, "index.json"), encoding="utf-8") as fh:
            index = json.load(fh)
    except (OSError, ValueError):
        return []
    have = set(have)
    # pitchFamily 2: variable pitch, any family (PowerPoint matches the embedded face by its typeface name)
    return [dict(e, pitchFamily=2, charset=0, **{k: os.path.join(out, e[k]) for k in ("regular", "bold") if e.get(k)})
            for e in index if e.get("typeface") in set(used or ()) - have]


def _member(src, family, weight, style):
    """One TrueType file from a web font: pinned to `weight` if variable, named `family` `style` (Regular or Bold)."""
    from fontTools.ttLib import TTFont
    f = TTFont(src)
    f.flavor = None
    if "fvar" in f:
        from fontTools.varLib import instancer
        pins = {a.axisTag: (min(max(weight, a.minValue), a.maxValue) if a.axisTag == "wght" else a.defaultValue)
                for a in f["fvar"].axes}
        f = instancer.instantiateVariableFont(f, pins)
    bold = style == "Bold"
    ps = (family.replace(" ", "") + "-" + style)[:63]
    name = f["name"]
    for nid in (16, 17, 21, 22):
        name.removeNames(nameID=nid)
    for nid, value in ((1, family), (2, style), (3, ps), (4, f"{family} {style}" if bold else family), (6, ps)):
        name.setName(value, nid, 3, 1, 0x409)
        name.setName(value, nid, 1, 0, 0)
    os2 = f["OS/2"]
    os2.usWeightClass = int(weight)
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | (0b100000 if bold else 0b1000000)
    f["head"].macStyle = (f["head"].macStyle & ~1) | (1 if bold else 0)
    return f


def build(src, out=OUT):
    with open(os.path.join(src, "themes.json"), encoding="utf-8") as fh:
        faces = [x for x in json.load(fh)["faces"] if x.get("style", "normal") == "normal"]
    os.makedirs(out, exist_ok=True)
    by = {}
    for x in faces:
        by.setdefault(x["family"], {})[int(x["weight"])] = os.path.join(src, x["file"])
    index = []
    for family, files in sorted(by.items()):
        entry = {"typeface": family}
        for slot, w in slots(files).items():
            style = "Bold" if slot == "bold" else "Regular"
            fn = f"{family.replace(' ', '')}-{style}.ttf"
            _member(files[w], family, w, style).save(os.path.join(out, fn))
            entry[slot] = fn
        index.append(entry)
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=1)
    print(f"{len(index)} theme families, {sum(len(e) - 1 for e in index)} files in {out}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else OUT)
    else:
        sys.exit(__doc__)
