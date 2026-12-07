"""Build the gallery of page materials: every deliverable in every Hallmark theme, in every brand (2 Dec 2026).

    python scripts/materials_gallery.py plans/hallmark-gallery-2026-12-02 [folder of proof pictures]

Writes the page ia_next/themepreview.py builds (the app serves the same page at /design/) as index.html, and copies
beside it the theme kits, the drawn pictures and Hallmark's own picture of each theme, so the fitted page can be read against the original. The deliverables shown are specimens:
each has the anatomy of the real one (a deck slide, the journey map, a report page and so on) with sample content, set
only in the tokens ia_next/materials.py produces. Nothing here calls a model."""
import json
import re
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ia_next import materials, themepreview  # noqa: E402

def main(out, pictures=""):
    os.makedirs(os.path.join(out, "hallmark"), exist_ok=True)
    os.makedirs(os.path.join(out, "pictures"), exist_ok=True)
    os.makedirs(os.path.join(out, "kits"), exist_ok=True)
    for t in materials.listing():                    # Hallmark's own page of each theme, to read the fitted one against
        jpg = os.path.join(materials.HERE, "pictures", t["id"] + ".jpg")
        if os.path.isfile(jpg):
            shutil.copyfile(jpg, os.path.join(out, "hallmark", t["id"] + ".jpg"))
    if pictures and os.path.isdir(pictures):
        for n in os.listdir(pictures):
            if n.endswith(".png"):
                shutil.copyfile(os.path.join(pictures, n), os.path.join(out, "pictures", n))
    _, _, kits, _ = themepreview.data()
    for k in kits:
        shutil.copyfile(os.path.join(materials.HERE, "kits", k + ".css"), os.path.join(out, "kits", k + ".css"))
    page = themepreview.page()
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8", newline=chr(10)) as fh:
        fh.write(page)
    pics = [n for n in os.listdir(os.path.join(out, "pictures")) if n.endswith(".png")]
    print(f"{len(materials.listing())} themes, {len(kits)} kits, {len(pics)} pictures, {len(page) // 1024} KB: {os.path.join(out, 'index.html')}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
