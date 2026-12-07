"""Brands as data (3 Dec, owner: "add the NXT, Northeastern, and Deciem branded themes as LOOKS to add to the selectable
gallery and to have a loader for new branding to load into the system later").

A brand is a pack: the token block every renderer reads (colours, faces and the mark, the same shape as a brand block
in brand_tokens.json), the order its colours ink a Hallmark theme (materials.fit), its names and whether it is live.
NXT Humans, Northeastern and DECIEM ship in brand_tokens.json (IA Next's read-only copy of HiC's design system) with
their inks below. A brand added in the Looks gallery is kept in the data volume, DATA_DIR/brands/<id>/brand.json, with
its faces beside it (Latin WOFF2 subsets from Google Fonts, embedded like the shipped faces by deck.font_faces_css), so
it survives a rebuild. It starts as a draft, offered only in the gallery's "Preview in" row so every deliverable can be
checked in it first; made live, it is offered wherever a brand is chosen: tool arguments, hashtags (#<id> or its name),
plan cards and engagement settings.

Every list of brands reads from here: ids(), ENUM (the tool schemas' brand enum, changed in place when a brand is added
so tool specs built at import see it), names(), named() (an added brand named in the person's words). reload() pushes a
change into materials and deck without a restart.

`extract` proposes a brand from a file with no model at all: a PowerPoint template's colour and font scheme plus the
faces and colours its slides use, a PDF's embedded faces and the colours it fills and writes with, an image's dominant
colours, an SVG's fills and paths. `complete` turns the few colours and faces the person confirms into the full block,
every derived colour checked to read where it is used.
"""
import io
import json
import os
import re
import shutil
import sys
import threading
import urllib.parse
import urllib.request
import zipfile
from collections import Counter

from . import config

PURE = "theme"                      # the theme as drawn, unbranded (materials.PURE)
SHIPPED = ("nxt", "nu", "deciem")
_HERE = os.path.dirname(os.path.abspath(__file__))
_TOKENS_PATH = os.path.join(_HERE, "brand_tokens.json")
# The brand's inks, in the order a theme's colours are given them: the accent, then the others. `neutral` is the hue
# and the share of a theme's chroma its neutral surfaces keep (DECIEM's neutrals are true black, grey and white).
_SHIPPED_INKS = {
    "nxt": {"inks": ["accent", "cyan", "teal", "rust"], "neutral": ["ecru", 0.7], "deep": "teal", "tint": ["teal", 1.0]},
    "nu": {"inks": ["accent", "source", "gold", "ink"], "neutral": ["ink", 0.8], "deep": "ink", "tint": ["ink", 1.0]},
    "deciem": {"inks": ["accent", "cyan", "purple", "orange"], "neutral": ["purple", 0.12], "deep": "purple", "tint": ["accent", 0.55]},
}
_SHIPPED_NAMES = {"nxt": ("NXT Humans", "NXT"), "nu": ("Northeastern University", "Northeastern"), "deciem": ("DECIEM", "DECIEM")}
_SHIPPED_ALIASES = {"nxt": ["nxt humans", "nxt-humans"], "nu": ["northeastern", "northeastern university", "neu", "huskies"],
                    "deciem": ["the abnormal beauty company"]}
RESERVED = set(SHIPPED) | {PURE, "brand", "pure", "none", "default", "new", "extract"}
_HEXRX = re.compile(r"#[0-9A-F]{6}")

_LOCK = threading.Lock()
_PACKS = {}
ENUM = []                           # the tool schemas' brand enum: the live brands, then "theme"


def _dir():
    return os.path.join(config.DATA_DIR, "brands")


def _load():
    try:
        with open(_TOKENS_PATH, encoding="utf-8") as fh:
            blocks = json.load(fh)["brands"]
    except (OSError, ValueError, KeyError):
        blocks = {}
    packs = {}
    for b in SHIPPED:
        block = blocks.get(b)
        if not isinstance(block, dict):
            if b == "deciem":
                continue                                    # DECIEM exists only in the token copy
            block = {}
        packs[b] = {"id": b, "name": _SHIPPED_NAMES[b][0], "short": _SHIPPED_NAMES[b][1], "status": "live", "shipped": True,
                    "aliases": _SHIPPED_ALIASES[b], "inks": _SHIPPED_INKS[b],
                    **{k: block.get(k) or {} for k in ("color", "font", "logo")}}
    d = _dir()
    for bid in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = os.path.join(d, bid, "brand.json")
        if bid in RESERVED or not os.path.isfile(p):
            continue
        try:
            with open(p, encoding="utf-8") as fh:
                pack = json.load(fh)
        except (OSError, ValueError):
            continue
        if isinstance(pack, dict) and _HEXRX.fullmatch(str((pack.get("color") or {}).get("accent") or "")):
            pack.update(id=bid, shipped=False)
            packs[bid] = pack
    return packs


def reload():
    """Read the packs again and push them into materials and deck (their brand tables, caches and the enum)."""
    with _LOCK:
        _PACKS.clear()
        _PACKS.update(_load())
        ENUM[:] = sorted(ids(live=True)) + [PURE]
    for mod in ("materials", "deck"):
        m = sys.modules.get(f"{__package__}.{mod}")
        if m is not None and hasattr(m, "_refresh_brands"):
            m._refresh_brands()


def ids(live=False):
    """Brand ids, the shipped three first, then added ones (drafts too unless `live`)."""
    return [b for b, p in _PACKS.items() if not live or p.get("status") == "live"]


def pack(bid):
    return _PACKS.get(bid)


def names():
    return {b: p["name"] for b, p in _PACKS.items()} | {PURE: ""}


def shorts():
    return {b: p.get("short") or p["name"] for b, p in _PACKS.items()} | {PURE: "Theme's own"}


def tokens():
    return {b: {k: p.get(k) or {} for k in ("color", "font", "logo")} for b, p in _PACKS.items()}


def inks():
    return {b: p.get("inks") or _SHIPPED_INKS["nxt"] for b, p in _PACKS.items()}


def aliases():
    """{a word a person or a model may write: brand id}, from every brand's names."""
    out = {}
    for b, p in _PACKS.items():
        for w in [p["name"], p.get("short") or ""] + list(p.get("aliases") or []):
            w = str(w).strip().lower()
            if w and w not in RESERVED:
                out.setdefault(w, b)
    return out


def named(text, live=True):
    """An added brand the words name (#<id>, or its name as a whole word), else "". The shipped brands keep their own
    tuned patterns (router.brand_of, router.brand_asked, beliefs)."""
    t = str(text or "")
    for b, p in _PACKS.items():
        if p.get("shipped") or (live and p.get("status") != "live"):
            continue
        if re.search(rf"(?i)#{re.escape(b)}(?![\w-])", t):
            return b
        for w in {b, str(p.get("name") or ""), str(p.get("short") or "")} | set(p.get("aliases") or []):
            if len(w) > 2 and re.search(rf"(?i)(?<![\w#]){re.escape(w)}(?!\w)", t):
                return b
    return ""


def listing():
    """What the gallery and the engagement settings show for each brand."""
    out = []
    for b, p in _PACKS.items():
        c, f = p.get("color") or {}, p.get("font") or {}
        out.append({"id": b, "name": p["name"], "short": p.get("short") or p["name"], "status": p.get("status", "live"),
                    "shipped": bool(p.get("shipped")), "rail": c.get("rail", ""), "accent": c.get("accent", ""),
                    "paper": c.get("paper", ""), "second": c.get("cyan", ""), "on_accent": c.get("on-accent", ""),
                    "display": f.get("display", ""), "body": f.get("body", ""), "caps": f.get("title-transform") == "uppercase",
                    "core": p.get("core") or {}, "notes": p.get("font_notes") or []})
    return out


def font_faces():
    """[{family, weight, style, path}] of the added brands' embedded faces."""
    out = []
    for b, p in _PACKS.items():
        for f in p.get("faces") or []:
            path = os.path.join(_dir(), b, os.path.basename(str(f.get("file") or "")))
            if os.path.isfile(path):
                out.append({"family": f["family"], "weight": int(f.get("weight") or 400), "style": f.get("style") or "normal",
                            "path": path})
    return out


# ---- colour helpers ------------------------------------------------------------------------------------------------
def _norm(h):
    h = str(h or "").strip().upper()
    h = h if h.startswith("#") else "#" + h
    return h if _HEXRX.fullmatch(h) else ""


def _mix(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02X}" for i in (0, 2, 4))


def _at(h, L, cmul=1.0):
    from . import materials as M
    _, C, H = M.hex_to_oklch(h)
    return M.oklch_to_hex(L, C * cmul, H)


def _gap(a, b):
    return abs((a - b + 180) % 360 - 180)


# ---- faces ---------------------------------------------------------------------------------------------------------
# Faces a template or a guide names that are not openly licensed, and the open face of the same build used in their
# place (metric matches where one exists: Carlito for Calibri, Arimo for Arial, Tinos for Times New Roman).
FACE_SWAP = {"Calibri": "Carlito", "Calibri Light": "Carlito", "Cambria": "Caladea", "Arial": "Arimo", "Arial Narrow": "Archivo Narrow",
             "Helvetica": "Inter", "Helvetica Neue": "Inter", "Segoe UI": "Noto Sans", "Century Gothic": "Questrial",
             "Futura": "Jost", "Futura PT": "Jost", "Avenir": "Nunito Sans", "Avenir Next": "Nunito Sans",
             "Proxima Nova": "Montserrat", "Gotham": "Montserrat", "Times New Roman": "Tinos", "Times": "Tinos",
             "Georgia": "Gelasio", "Garamond": "EB Garamond", "Franklin Gothic": "Libre Franklin", "Verdana": "Noto Sans",
             "Tahoma": "Noto Sans", "Trebuchet MS": "Fira Sans", "Aptos": "Inter", "Aptos Display": "Inter Tight",
             "Graphik": "Inter", "Circular": "DM Sans", "Brandon Grotesque": "Josefin Sans", "Univers": "Roboto",
             "Myriad Pro": "PT Sans", "Minion Pro": "Crimson Pro", "Baskerville": "Libre Baskerville", "Didot": "Playfair Display",
             "Bodoni": "Bodoni Moda", "Akzidenz-Grotesk": "Inter", "Neue Haas Grotesk": "Inter", "SF Pro": "Inter"}
_STYLE_WORDS = r"(?:Bold|Semi ?Bold|Demi ?Bold|Extra ?Bold|Ultra ?Bold|Black|Heavy|Medium|Regular|Book|Roman|Light|Extra ?Light|" \
               r"Ultra ?Light|Thin|Hairline|Italic|Oblique|Condensed Bold|MT|PS|Std|Pro Regular|LT)"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def face_name(raw):
    """A face as a family name: "ABCDEF+JosefinSans-Bold" is "Josefin Sans"."""
    n = re.sub(r"^[A-Z]{6}\+", "", str(raw or "").strip()).split(",")[0]
    n = re.split(r"[-_]", n)[0] if re.search(r"[-_]", n) else n
    n = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n)
    n = re.sub(rf"(\s+{_STYLE_WORDS})+$", "", n, flags=re.I).strip()
    return " ".join(n.split())[:48]


def _open_face(name):
    from . import materials as M
    n = face_name(name)
    return M.FACE_SWAP.get(n) or FACE_SWAP.get(n) or n


def _embedded_families():
    fams = set()
    for name in ("fonts.json", "themes.json"):
        try:
            with open(os.path.join(_HERE, "fonts", name), encoding="utf-8") as fh:
                fams |= {f["family"] for f in json.load(fh)["faces"]}
        except (OSError, ValueError, KeyError):
            pass
    return fams


def _fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def _fetch_faces(folder, families):
    """Fetch the Latin WOFF2 subset of each family the shipped fonts do not carry, at 400, 600 and 700, into the pack's
    folder. Returns (faces, {family: family used}, notes)."""
    have, faces, used, notes = _embedded_families(), [], {}, []
    for fam in dict.fromkeys(f for f in families if f):
        if fam in have:
            used[fam] = fam
            continue
        got = []
        for w in (400, 600, 700):
            q = urllib.parse.quote_plus(f"{fam}:wght@{w}", safe=":@,")
            try:
                css = _fetch(f"https://fonts.googleapis.com/css2?family={q}&display=swap").decode("utf-8")
            except Exception:
                continue
            m = re.search(r"/\* latin \*/\s*@font-face\s*\{[^}]*?src:\s*url\(([^)]+)\)", css)
            if not m:
                continue
            file = f"{re.sub(r'[^A-Za-z0-9]', '', fam)}-{w}.woff2"
            try:
                data = _fetch(m.group(1))
            except Exception:
                continue
            with open(os.path.join(folder, file), "wb") as fh:
                fh.write(data)
            got.append({"family": fam, "weight": w, "style": "normal", "file": file})
        if got:
            faces += got
            used[fam] = fam
        else:
            used[fam] = "Archivo"
            notes.append(f"{fam} could not be fetched from Google Fonts, so pages set it in Archivo. Type a Google Fonts "
                         "family to use another.")
    return faces, used, notes


# ---- a brand from the few things a person confirms -------------------------------------------------------------------
def _safe_svg(svg):
    """The mark as paths only (no scripts, links or styles): (svg, viewbox, single fill colour or "")."""
    svg = str(svg or "")
    vb = (re.search(r'viewBox="([-\d.\s,]+)"', svg) or [None, ""])[1].replace(",", " ").strip()
    paths = [d for d in re.findall(r'<path[^>]*?\sd="([^"]+)"', svg) if re.fullmatch(r"[MmLlHhVvCcSsQqTtAaZz0-9eE.,\s+-]+", d)]
    if not paths or len(vb.split()) != 4:
        return "", "", ""
    fills = {_norm(x) for x in re.findall(r'fill(?:="|:\s*)(#[0-9A-Fa-f]{6})', svg)} - {"", "#FFFFFF"}
    clean = f'<svg viewBox="{vb}" xmlns="http://www.w3.org/2000/svg">' + "".join(f'<path d="{d}"/>' for d in paths[:400]) + "</svg>"
    return clean, vb, (fills.pop() if len(fills) == 1 else "")


def complete(core):
    """The full brand from what the person confirmed: name, accent, and optionally a second colour, a dark colour, the
    page and text colours, up to three more colours, the heading and body faces, titles in capitals, and the mark (an
    SVG's paths, or the name typeset as a lockup). Pages stay light: a dark colour given for the page becomes the dark
    surfaces. Every derived colour is moved until it reads where it is used."""
    from . import materials as M
    name = " ".join(str(core.get("name") or "").split())[:60]
    accent = _norm(core.get("accent"))
    if not name:
        raise ValueError("a brand needs a name")
    if not accent:
        raise ValueError("a brand needs an accent colour, as #RRGGBB")
    paper = _norm(core.get("paper")) or "#FFFFFF"
    dark = _norm(core.get("dark"))
    if M.luminance(paper) < 0.6:
        dark, paper = dark or paper, "#FFFFFF"
    second = _norm(core.get("second"))
    extras = [x for x in dict.fromkeys(_norm(v) for v in (core.get("extra") or [])[:3]) if x and x not in (accent, second, dark)]
    pool = [c for c in [dark, second, accent] + extras if c]
    if not dark:
        dark = min(pool, key=M.luminance)
    rail = dark if M.luminance(dark) < 0.03 else _at(dark, 0.2, 0.8)          # cover and closing ground: light type reads
    teal = dark if M.luminance(dark) < 0.12 else _at(dark, 0.32)               # dark panels
    ink = M.readable(_norm(core.get("ink")) or _at(rail, 0.2, 0.35), paper, 7)
    second = second or (extras[0] if extras else teal)
    on_accent = "#0D0D0D" if M.contrast(accent, "#0D0D0D") >= M.contrast(accent, "#FFFFFF") else "#FFFFFF"
    warm = next((c for c in extras + [second, accent] if 15 <= M.hex_to_oklch(c)[2] <= 70 and M.hex_to_oklch(c)[1] > 0.08), "#CC6644")
    colour = {"rail": rail, "ink": ink, "accent": accent, "cyan": second, "teal": teal, "rust": warm, "warn": warm,
              "success": "#0CCE6B", "error": "#D8132D", "paper": paper, "pale": _mix(paper, teal, 0.02),
              "panel": _mix(paper, teal, 0.05), "ecru": _mix(paper, teal, 0.08), "hairline": _mix(paper, teal, 0.16),
              "rule-mid": _mix(paper, teal, 0.26), "rule-warm": _mix(paper, teal, 0.3),
              "kicker": M.readable(second, paper, 4.5), "source": M.readable(second, paper, 4.5), "on-accent": on_accent,
              "muted": M.readable(_mix(ink, paper, 0.5), paper, 3), "secondary": M.readable(_mix(ink, paper, 0.4), paper, 4.5),
              "grey": M.readable(_mix(ink, paper, 0.45), paper, 4.5), "body": M.readable(_mix(ink, paper, 0.1), paper, 7),
              "accent-bright": accent, "accent-pale": _mix(paper, accent, 0.14), "wash-cool": _mix(paper, second, 0.1),
              "wash-warn": _mix(paper, warm, 0.1), "teal-dark": _at(teal, max(0.12, M.hex_to_oklch(teal)[0] - 0.08)),
              "graphite": ink, "slate": teal, "band": accent, "band-text": on_accent}
    for i, x in enumerate(extras, 1):
        colour[f"extra-{i}"] = x
    display = _open_face(core.get("display")) or "Archivo"
    body = _open_face(core.get("body")) or display
    weight = str(core.get("title_weight") or "700")
    weight = weight if weight in ("400", "500", "600", "700", "800") else "700"
    caps = bool(core.get("title_caps"))
    font = {"display": display, "title": display, "title-weight": weight, "body": body, "mono": body, "label": display}
    if caps:
        font.update({"title-transform": "uppercase", "label-transform": "uppercase"})
    svg, vb, fill = _safe_svg(core.get("logo_svg"))
    lockup = [" ".join(str(x).split())[:40] for x in (core.get("lockup") or []) if str(x).strip()][:3]
    if svg:
        mono = fill if fill and M.contrast(fill, paper) >= 3 else ""
        logo = {"type": "wordmark-vector", "wordmark": name, "svg": svg, "svg_viewbox": vb, "on_light": mono or ink,
                "on_dark": "#FFFFFF", **({"fill": mono} if mono else {})}
    else:
        logo = {"type": "lockup-text", "wordmark": name, "lockup_lines": lockup or [name.upper() if caps else name],
                "font": display, "weight": "700", "on_light": ink, "on_dark": "#FFFFFF"}
    keys = ["accent", "cyan", "teal"] + [f"extra-{i}" for i in range(1, len(extras) + 1)]
    inks_ = {"inks": (keys + ["rust"])[:4], "neutral": ["ecru", 0.7], "deep": "teal", "tint": ["teal", 1.0]}
    short = " ".join(str(core.get("short") or "").split())[:24] or (name if len(name) <= 18 else name.split()[0])
    kept = {k: core.get(k) for k in ("name", "short", "accent", "second", "dark", "paper", "ink", "extra", "display", "body",
                                     "title_weight", "title_caps", "lockup") if core.get(k) not in (None, "", [])}
    kept["has_logo"] = bool(svg)
    return {"name": name, "short": short, "status": "draft", "color": colour, "font": font, "logo": logo, "inks": inks_,
            "aliases": [a.strip().lower() for a in (core.get("aliases") or []) if str(a).strip()][:6], "core": kept}


def new_id(name):
    base = re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")[:24] or "brand"
    bid, n = base, 2
    while bid in RESERVED or bid in _PACKS or os.path.exists(os.path.join(_dir(), bid)):
        bid, n = f"{base}-{n}", n + 1
    return bid


def save(core, bid=""):
    """Keep a brand (a new draft, or changes to an added one), fetch its faces, and reload. Returns the pack."""
    old = _PACKS.get(bid) if bid else None
    if old is not None and old.get("shipped"):
        raise ValueError("the shipped brands come from the design system and are not changed here")
    if old is not None and not core.get("logo_svg") and not core.get("drop_logo") and (old.get("core") or {}).get("has_logo"):
        core = dict(core, logo_svg=(old.get("logo") or {}).get("svg") or "")      # an edit keeps the mark it had
    p = complete(core)
    bid = bid if old is not None else new_id(p["name"])
    folder = os.path.join(_dir(), bid)
    os.makedirs(folder, exist_ok=True)
    if old is not None:
        p["status"] = old.get("status", "draft")
    faces, used, notes = _fetch_faces(folder, [p["font"]["display"], p["font"]["body"]])
    for k in ("display", "title", "label"):
        p["font"][k] = used.get(p["font"][k], p["font"][k])
    for k in ("body", "mono"):
        p["font"][k] = used.get(p["font"][k], p["font"][k])
    if p["logo"].get("font"):
        p["logo"]["font"] = p["font"]["display"]
    p["faces"], p["font_notes"] = faces, notes
    with open(os.path.join(folder, "brand.json"), "w", encoding="utf-8") as fh:
        json.dump(p, fh, indent=1)
    reload()
    return dict(p, id=bid)


def set_live(bid, live=True):
    p = _PACKS.get(bid)
    if p is None or p.get("shipped"):
        raise ValueError("not an added brand")
    path = os.path.join(_dir(), bid, "brand.json")
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    data["status"] = "live" if live else "draft"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    reload()


def remove(bid):
    p = _PACKS.get(bid)
    if p is None or p.get("shipped"):
        raise ValueError("not an added brand")
    shutil.rmtree(os.path.join(_dir(), bid), ignore_errors=True)
    reload()


# ---- a brand proposed from a file, with no model --------------------------------------------------------------------
# the accents and second dark and light of PowerPoint's stock themes (2007-2010, 2013-2022, 2023 on)
OFFICE_ACCENTS = {"#4F81BD", "#C0504D", "#9BBB59", "#8064A2", "#4BACC6", "#F79646", "#4472C4", "#ED7D31", "#A5A5A5",
                  "#FFC000", "#5B9BD5", "#70AD47", "#156082", "#E97132", "#196B24", "#0F9ED5", "#A02B93", "#4EA72E",
                  "#1F497D", "#EEECE1", "#44546A", "#E7E6E6", "#0E2841", "#E8E8E8"}
GENERIC_FACES = {"Arial", "Calibri", "Calibri Light", "Aptos", "Aptos Display", "Helvetica", "Times New Roman", "Cambria",
                 "Symbol", "Wingdings", "Courier New"}


def _ranked(counter):
    out = []
    for h, w in counter.most_common(80):
        h = _norm(h)
        if not h:
            continue
        r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
        if any(abs(r - int(c[1:3], 16)) + abs(g - int(c[3:5], 16)) + abs(b - int(c[5:7], 16)) < 40 for c, _ in out):
            continue
        out.append((h, w))
    return out


def _roles(ranked):
    """The colours a file uses, by weight, given roles: the accent is the most used vivid colour, the second one at a
    clearly different hue, the dark the most used near-black, the page the most used near-white."""
    from . import materials as M
    info = [(h, w) + M.hex_to_oklch(h) for h, w in ranked]
    vivid = sorted([x for x in info if x[3] >= 0.06 and 0.25 < x[2] < 0.93], key=lambda x: -(x[1] ** 0.5) * x[3])
    accent = vivid[0][0] if vivid else ""
    second = next((x[0] for x in vivid[1:] if _gap(x[4], vivid[0][4]) > 40), "")
    extras = [x[0] for x in vivid[1:] if x[0] != second][:3]
    darks = [x for x in info if M.luminance(x[0]) < 0.06]
    lights = [x for x in info if M.luminance(x[0]) > 0.85]
    # a tinted dark (a navy cover) is the brand's choice; plain black is often only the default text colour
    top = max((x[1] for x in darks), default=0)
    tinted = [x for x in darks if x[3] >= 0.02 and x[1] * 3 >= top]
    return {"accent": accent, "second": second, "extra": extras,
            "dark": max(tinted or darks, key=lambda x: x[1])[0] if darks else "",
            "paper": max(lights, key=lambda x: x[1])[0] if lights else "#FFFFFF"}


def _guess_name(filename):
    n = os.path.splitext(os.path.basename(str(filename or "")))[0]
    n = re.sub(r"(?i)\b(template|brand(ing)?|guide(lines)?|deck|master|final|v\d+|copy|logo)\b", " ", re.sub(r"[_\-.]+", " ", n))
    return " ".join(n.split())[:40]


def _from_pptx(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    colours, faces, notes, scheme = Counter(), Counter(), [], {}
    major = minor = ""
    theme = next((n for n in sorted(names) if re.fullmatch(r"ppt/theme/theme\d+\.xml", n)), None)
    if theme:
        x = z.read(theme).decode("utf-8", "ignore")
        cs = re.search(r"<a:clrScheme.*?</a:clrScheme>", x, re.S)
        for tag, body in re.findall(r"<a:(dk1|lt1|dk2|lt2|accent[1-6])>(.*?)</a:\1>", cs.group(0) if cs else "", re.S):
            m = re.search(r'(?:srgbClr val|lastClr)="([0-9A-Fa-f]{6})"', body)
            if m:                                   # the scheme counts a little; what the slides use counts more
                scheme[tag] = "#" + m.group(1).upper()
                if tag != "dk1" and tag != "lt1" and scheme[tag] in OFFICE_ACCENTS:
                    continue                        # Office's stock colours, never changed, say nothing of the brand
                colours[scheme[tag]] += 4 if tag.startswith("accent") else 2
        mj = re.search(r'<a:majorFont>\s*<a:latin typeface="([^"]*)"', x)
        mn = re.search(r'<a:minorFont>\s*<a:latin typeface="([^"]*)"', x)
        major, minor = (mj.group(1) if mj else ""), (mn.group(1) if mn else "")
    for n in names:
        if re.fullmatch(r"ppt/(slides|slideLayouts|slideMasters)/[^/]+\.xml", n):
            # a shape's <p:style> names the scheme colours it falls back on, and a master's <p:txStyles> the default text
            # colour; neither is a choice the brand made (every shape PowerPoint adds would otherwise vote for Office
            # blue, every master for its text colour), so their references are not counted
            x = re.sub(r"<p:(style|txStyles)>.*?</p:\1>", "", z.read(n).decode("utf-8", "ignore"), flags=re.S)
            for f in re.findall(r'<a:latin typeface="([^"+][^"]*)"', x):
                faces[face_name(f)] += 1
            for c in re.findall(r'<a:srgbClr val="([0-9A-Fa-f]{6})"', x):
                colours["#" + c.upper()] += 3            # a colour set by hand is a deliberate choice
            ref = {"tx1": "dk1", "bg1": "lt1", "tx2": "dk2", "bg2": "lt2"}
            for c in re.findall(r'<a:schemeClr val="(\w+)"', x):
                if scheme.get(ref.get(c, c)):
                    colours[scheme[ref.get(c, c)]] += 1
    svg = ""
    for n in names:
        if n.startswith("ppt/media/") and n.lower().endswith(".svg"):
            s = z.read(n).decode("utf-8", "ignore")
            if _safe_svg(s)[0]:
                svg = s
                break
    used = [f for f, _ in faces.most_common() if f not in GENERIC_FACES]
    display = major if major and major not in GENERIC_FACES and not major.startswith("+") else (used[0] if used else major)
    body = minor if minor and minor not in GENERIC_FACES and not minor.startswith("+") else (
        next((f for f in used if f != display), "") or display)
    if not svg:
        notes.append("No vector logo in the template: the name is typeset as the mark. Add an SVG logo to use the artwork.")
    return colours, [display, body], [f for f, _ in faces.most_common(8)], svg, notes


def _from_pdf(data):
    import fitz
    doc = fitz.open(stream=data, filetype="pdf")
    colours, chars, biggest = Counter(), Counter(), {}
    for page in list(doc)[:12]:
        for dr in page.get_drawings()[:3000]:
            for key, share in (("fill", 1.0), ("color", 0.2)):
                c = dr.get(key)
                if c and len(c) == 3:
                    rect = dr.get("rect")
                    area = max(1.0, rect.width * rect.height) if rect else 1.0
                    colours["#" + "".join(f"{round(v * 255):02X}" for v in c)] += area * share / 400
        for b in page.get_text("dict").get("blocks", []):
            for line in b.get("lines", []):
                for s in line.get("spans", []):
                    n = face_name(s.get("font"))
                    k = len(s.get("text", "").strip())
                    if not n or not k:
                        continue
                    chars[n] += k
                    biggest[n] = max(biggest.get(n, 0), float(s.get("size") or 0))
                    colours[f"#{int(s.get('color') or 0):06X}"] += k * 2
    common = [f for f, n in chars.most_common() if f not in GENERIC_FACES and n >= 3]
    body = common[0] if common else ""
    display = max(common, key=lambda f: biggest.get(f, 0)) if common else ""
    return colours, [display, body], [f for f, _ in chars.most_common(8)], "", []


def _from_image(data):
    from PIL import Image
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((240, 240))
    q = img.quantize(colors=14, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    colours = Counter()
    for count, idx in q.getcolors() or []:
        colours["#" + "".join(f"{v:02X}" for v in pal[idx * 3: idx * 3 + 3])] += count
    return colours, ["", ""], [], "", ["Pictures give colours only: choose the faces."]


def _from_svg(data):
    s = data.decode("utf-8", "ignore")
    colours = Counter(_norm(x) for x in re.findall(r'(?:fill|stroke)(?:="|:\s*)(#[0-9A-Fa-f]{6})', s))
    return colours, ["", ""], [], s if _safe_svg(s)[0] else "", ([] if _safe_svg(s)[0] else
                                                               ["This SVG has no path shapes. Save it with outlines to use it as the mark."])


def extract(filename, data):
    """A proposed brand from a file: {name, accent, second, dark, paper, extra, display, body, logo_svg, found: {colours,
    fonts}, notes}. The person confirms or changes every field before anything is kept."""
    ext = os.path.splitext(str(filename or "").lower())[1]
    if ext in (".pptx", ".potx"):
        colours, (display, body), fonts, svg, notes = _from_pptx(data)
    elif ext == ".pdf":
        colours, (display, body), fonts, svg, notes = _from_pdf(data)
    elif ext in (".png", ".jpg", ".jpeg", ".webp"):
        colours, (display, body), fonts, svg, notes = _from_image(data)
    elif ext == ".svg":
        colours, (display, body), fonts, svg, notes = _from_svg(data)
    else:
        raise ValueError("a brand is read from a PowerPoint template (.pptx, .potx), a PDF brand guide, a picture or an SVG logo")
    ranked = _ranked(colours)
    out = _roles(ranked)
    swaps = [f"{face_name(f)} is not openly licensed; {_open_face(f)}, its open match, is used."
             for f in (display, body) if f and _open_face(f) != face_name(f)]
    out.update(name=_guess_name(filename), display=_open_face(display) if display else "",
               body=_open_face(body) if body else "", logo_svg=_safe_svg(svg)[0] if svg else "",
               found={"colours": [h for h, _ in ranked[:12]], "fonts": [f for f in dict.fromkeys(fonts) if f][:8]},
               notes=list(dict.fromkeys(notes + swaps)))
    return out


reload()
