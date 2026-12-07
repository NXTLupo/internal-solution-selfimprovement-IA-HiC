"""Screenshot one Hallmark theme's kit on all eleven sample deliverables (2 Dec 2026).

    python scripts/kit_shot.py blueprint [nxt|nu|deciem] [out.png]

Copies ia_next/hallmark/kits/<slug>.css into the gallery folder and photographs the gallery's one-theme view with a
headless browser. The gallery must be served: python -m http.server 9471 --bind 127.0.0.1 (from the gallery folder).
The page lists a kit only after scripts/materials_gallery.py has been rebuilt with the kit file present, so this script
passes the kit in by name instead (kitfile=1).
"""
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GALLERY = os.path.join(HERE, "plans", "hallmark-gallery-2026-12-02")


def main(slug, brand="nxt", out=""):
    src = os.path.join(HERE, "ia_next", "hallmark", "kits", slug + ".css")
    os.makedirs(os.path.join(GALLERY, "kits"), exist_ok=True)
    shutil.copyfile(src, os.path.join(GALLERY, "kits", slug + ".css"))
    exe = sorted(glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "ms-playwright", "chromium-*", "chrome-win", "chrome.exe")))[-1]
    out = out or os.path.join(os.environ.get("TEMP", "."), f"kit_{slug}_{brand}.png")
    url = f"http://127.0.0.1:9471/index.html?view=one&theme={slug}&brand={brand}&bare=1&force={slug}"
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1900,3420",
                    "--virtual-time-budget=9000", f"--user-data-dir={os.path.join(os.environ.get('TEMP', '.'), 'kitshot-' + slug)}",
                    f"--screenshot={out}", url], check=True, capture_output=True, timeout=120)
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
