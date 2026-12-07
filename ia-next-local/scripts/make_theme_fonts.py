"""Fetch the Latin WOFF2 subset of every typeface the 50 Hallmark themes set type in (materials.faces), at the weights
and styles each theme's own site loads (site/themes/<slug>/index.html in the Hallmark repo), into ia_next/fonts/themes/
and list them in ia_next/fonts/themes.json. deck.font_faces_css embeds them like the brand faces, so a themed page shows
its theme's type on any machine, in the prototype sandbox and in the render container, which has no internet.

All are open-licensed Google Fonts (SIL OFL or Apache). A face not on Google Fonts (a Fontshare face with no stand-in)
is reported and skipped. Run once from the ia-next-local folder:
    python scripts/make_theme_fonts.py [hallmark repo folder, default D:/tmp/hallmark/repo]"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ia_next import materials  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ia_next", "fonts")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def site_weights(repo):
    """{family: {(weight, style)}} from every theme site's Google Fonts link."""
    out = {}
    root = os.path.join(repo, "site", "themes")
    for slug in os.listdir(root):
        p = os.path.join(root, slug, "index.html")
        if not os.path.exists(p):
            continue
        html = open(p, encoding="utf-8").read().replace("&amp;", "&")
        for link in re.findall(r"fonts\.googleapis\.com/css2\?([^\"']+)", html):
            for fam in re.findall(r"family=([^&]+)", link):
                name, _, spec = urllib.parse.unquote_plus(fam).partition(":")
                got = out.setdefault(name, set())
                if not spec:
                    got.add((400, "normal"))
                    continue
                axes, _, vals = spec.partition("@")
                axes = axes.split(",")
                for tup in vals.split(";"):
                    parts = dict(zip(axes, tup.split(",")))
                    style = "italic" if parts.get("ital") == "1" else "normal"
                    w = parts.get("wght", "400")
                    if ".." in w:
                        lo, hi = (int(float(x)) for x in w.split(".."))
                        ws = [x for x in (400, 500, 600, 700, 800) if lo <= x <= hi] or [lo]
                    else:
                        ws = [int(float(w))]
                    for x in ws:
                        got.add((x, style))
    return out


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main(repo):
    want = sorted({f for t in materials.listing() for f in materials.faces(t["id"])})
    weights = site_weights(repo)
    os.makedirs(os.path.join(OUT, "themes"), exist_ok=True)
    faces, skipped = [], []
    for fam in want:
        combos = sorted(weights.get(fam) or {(400, "normal"), (700, "normal")})
        for w, style in combos:
            q = f"{fam}:ital,wght@{1 if style == 'italic' else 0},{w}"
            url = "https://fonts.googleapis.com/css2?family=" + urllib.parse.quote_plus(q, safe=":@,") + "&display=swap"
            try:
                css = fetch(url).decode("utf-8")
            except Exception:
                try:                                   # a single-weight family takes no axis list
                    css = fetch("https://fonts.googleapis.com/css2?family=" + urllib.parse.quote_plus(fam) + "&display=swap").decode("utf-8")
                except Exception as err:
                    skipped.append(f"{fam} {w} {style}: {err}")
                    continue
            m = re.search(r"/\* latin \*/\s*@font-face\s*\{[^}]*?src:\s*url\(([^)]+)\)", css)
            if not m:
                skipped.append(f"{fam} {w} {style}: no latin subset")
                continue
            name = f"{fam.replace(' ', '')}-{w}{'i' if style == 'italic' else ''}.woff2"
            path = os.path.join(OUT, "themes", name)
            if not os.path.exists(path):
                with open(path, "wb") as fh:
                    fh.write(fetch(m.group(1)))
            faces.append({"family": fam, "weight": w, "style": style, "file": f"themes/{name}"})
    with open(os.path.join(OUT, "themes.json"), "w", encoding="utf-8") as fh:
        json.dump({"note": "Latin subsets of the Hallmark themes' faces, from Google Fonts (open licences), made by "
                           "scripts/make_theme_fonts.py", "faces": faces}, fh, indent=1)
    size = sum(os.path.getsize(os.path.join(OUT, f["file"])) for f in faces)
    print(f"{len(faces)} faces, {len({f['family'] for f in faces})} families, {size // 1024} KB; skipped: {skipped or 'none'}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "D:/tmp/hallmark/repo")
