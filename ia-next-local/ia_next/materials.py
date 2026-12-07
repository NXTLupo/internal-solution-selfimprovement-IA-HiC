"""The page materials a deliverable can be set in: Hallmark's fifty themes, in the three brands (2 Dec 2026).

Owner, 2 Dec: "reverse engineer Hallmark themes for IA Next Local ... Each hallmark theme must be able to work within
the NXT, NU, and Deciem brands ... but don't be afraid to really stretch them to enhance the visual aesthetic".

A Hallmark theme (github.com/Nutlope/hallmark, MIT; the files are in ia_next/hallmark, unchanged) is a material: paper,
ink, faces, rules, radius, depth and one or two signals, written as CSS tokens and a few paragraphs. It is a second
choice beside the picture style (worlds.py): the material sets the page, the world draws the pictures.

Fitting a theme to a brand keeps what makes the theme itself (how light or dark each surface is, how much colour it
carries, its faces, corners, rules and shadows) and changes the inks: every colour keeps its lightness, the neutral
surfaces take the brand's own neutral hue, the theme's signal becomes the brand's accent, and its other colours become
the brand's other colours in order. The theme's main signal is the brand's accent exactly; text set in it is darkened or
lightened until it reads. Nothing here calls a model.
"""
import contextlib
import hashlib
import json
import math
import os
import re
import threading

HERE = os.path.join(os.path.dirname(__file__), "hallmark")
_INDEX = json.load(open(os.path.join(HERE, "index.json"), encoding="utf-8"))["themes"]
_BY = {t["slug"]: t for t in _INDEX}
BRAND = "brand"                    # the value that means "no theme: the brand's own page style"
from . import brands as _brands      # (3 Dec) brands as data: the shipped three and any added in the Looks gallery
_TOKENS = _brands.tokens()

# The brand's inks, in the order a theme's colours are given them (brands.py keeps them with each brand).
BRAND_INKS = _brands.inks()
# (3 Dec, owner: "there needs to be a pure theme selection option for the branding too!") A brand id for the theme as
# Hallmark drew it: its own colours and faces, nothing re-inked, no brand mark. Where no theme is in force it falls back
# to the NXT page values without the mark.
PURE = "theme"
_TOKENS[PURE] = {k: v for k, v in _TOKENS["nxt"].items() if k != "logo"}
BRAND_INKS[PURE] = BRAND_INKS["nxt"]


def _refresh_brands():
    """(3 Dec) A brand was added, changed, made live or removed (brands.reload): the tables are refilled in place."""
    _TOKENS.clear()
    _TOKENS.update(_brands.tokens())
    _TOKENS[PURE] = {k: v for k, v in _TOKENS["nxt"].items() if k != "logo"}
    BRAND_INKS.clear()
    BRAND_INKS.update(_brands.inks())
    BRAND_INKS[PURE] = BRAND_INKS["nxt"]
GROUND = ("paper", "ink", "muted", "rule", "well", "card", "shade", "light", "fog", "slot", "day", "line", "stock", "sheet")
# faces that are not on Google Fonts, and the open face of the same class used in their place
FACE_SWAP = {"General Sans": "Hanken Grotesk", "Switzer": "Inter Tight", "Sentient": "Newsreader", "Ranade": "Figtree",
             "Chillax": "Outfit", "Boska": "Fraunces", "Cabinet Grotesk": "Bricolage Grotesque", "Mona Sans": "Hanken Grotesk",
             "Geist": "Geist", "Host Grotesk": "Host Grotesk"}


# ---- colour ------------------------------------------------------------------------------------------------------
def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gam(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def hex_to_oklch(h):
    h = h.lstrip("#")
    r, g, b = (_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))
    l_ = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m_ = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    bb = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return L, math.hypot(a, bb), math.degrees(math.atan2(bb, a)) % 360


def _rgb(L, C, H):
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
            -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
            -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)


def oklch_to_hex(L, C, H):
    """The nearest sRGB colour: chroma is lowered until the colour is one a screen can show."""
    L = min(1.0, max(0.0, L))
    for _ in range(40):
        rgb = _rgb(L, C, H)
        if all(-0.0005 <= c <= 1.0005 for c in rgb):
            break
        C *= 0.93
    return "#" + "".join(f"{round(255 * min(1, max(0, _gam(min(1, max(0, c)))))):02X}" for c in _rgb(L, C, H))


def luminance(h):
    h = h.lstrip("#")
    r, g, b = (_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def readable(colour, ground, want=4.5):
    """`colour` moved lighter or darker, hue kept, until it reads on `ground`."""
    L, C, H = hex_to_oklch(colour)
    step = -0.02 if contrast(ground, "#000000") >= contrast(ground, "#FFFFFF") else 0.02
    out = colour
    for _ in range(50):
        if contrast(out, ground) >= want:
            return out
        L += step
        out = oklch_to_hex(L, C, H)
    return out


# ---- the catalog -------------------------------------------------------------------------------------------------
def listing():
    return [{"id": t["slug"], "label": t["name"], "genre": t["genre"], "posture": t["posture"], "band": t["paper"]["band"],
             "display": t["display"]["class"], "material": t["material"]} for t in _INDEX]


def choices():
    return [BRAND] + [t["slug"] for t in _INDEX]


def labels():
    return {t["slug"]: t["name"] for t in _INDEX} | {BRAND: "Brand standard"}


def clean(value):
    v = str(value or "").strip().lower()
    return v if v in _BY else ""


def get(slug):
    return _BY.get(clean(slug))


def text(slug):
    with open(os.path.join(HERE, "themes", slug + ".md"), encoding="utf-8") as fh:
        return fh.read()


def sections(slug):
    """A theme file's sections by heading: {"Type": "...", "Surfaces": "...", ...}."""
    body = text(slug).split("---", 2)[2]
    parts = re.split(r"^## (.+)$", body, flags=re.M)
    return {parts[i].strip(): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}


_TOKEN = re.compile(r"(--[a-z0-9-]+):\s*([^;]+);")
_OKLCH = re.compile(r"oklch\(\s*([\d.]+)%?\s+([\d.]+)\s+([\d.]+)\s*(?:/\s*([\d.]+%?))?\s*\)")


def tokens(slug):
    """The theme's own tokens, as written: {name: value}."""
    block = re.search(r"```css(.*?)```", text(slug), re.S).group(1)
    return dict((k, v.strip()) for k, v in _TOKEN.findall(block))


def _hue_gap(a, b):
    return abs((a - b + 180) % 360 - 180)


def fit(slug, brand="nxt", stretch=True):
    """The theme's tokens re-inked for a brand: {name: value}. Lightness and structure are the theme's; hues are the
    brand's. Stretched (the owner, 2 Dec: "don't be afraid to really stretch them"), the theme keeps its own paper, stock
    and neutral colours, so a cream newsprint stays cream and a blueprint stays blue, and only the inks become the
    brand's; unstretched, every colour is moved into the brand's hues. Adds --color-accent-text (the accent made readable on the paper) and --color-on-accent."""
    t, src = _BY[slug], tokens(slug)
    if brand not in BRAND_INKS:
        brand = "nxt"
    b, kit = BRAND_INKS[brand], _TOKENS[brand]["color"]
    if brand == PURE:                               # the theme's own colours, as written
        return _finish({name: _OKLCH.sub(_as_written, value) if "oklch(" in value else value for name, value in src.items()},
                       kit, brand)
    inks = [hex_to_oklch(kit[k]) for k in b["inks"]]
    n_hue, n_share = hex_to_oklch(kit[b["neutral"][0]])[2], b["neutral"][1]
    deep = hex_to_oklch(kit[b["deep"]])
    t_hue, t_share = hex_to_oklch(kit[b["tint"][0]])[2], b["tint"][1]
    a_hue = float(t["accent"]["hue"])
    a_src = _OKLCH.search(src.get("--color-accent", ""))
    a_c = float(a_src.group(2)) if a_src else 0.12
    clusters = []                                   # the theme's other hues, in the order they appear

    def slot(h):
        for i, c in enumerate(clusters):
            if _hue_gap(c, h) <= 32:
                return i
        clusters.append(h)
        return len(clusters) - 1

    def one(name, m):
        L, C, H = float(m.group(1)) / 100, float(m.group(2)), float(m.group(3))
        alpha = m.group(4)
        ground = any(g in name for g in GROUND) and "accent" not in name
        if name == "--color-accent":                # the brand's accent, exactly, even where the theme's signal is a neutral
            L, C2, H2 = inks[0]
        elif stretch and "accent" not in name and (ground or C < 0.045):       # the theme's own paper, stock and neutrals, as written
            C2, H2 = C, H
        elif C < 0.012:                               # a true neutral stays the brand's neutral
            C2, H2 = C * n_share, n_hue
        elif C < 0.045 or (ground and C < 0.06):    # a tinted stock keeps its tint, in the brand's own deep hue
            C2, H2 = C * t_share, t_hue
        elif ground:                                # a coloured paper: the brand's deep colour carries it
            C2, H2 = min(C, max(deep[1], 0.05) * 1.2), deep[2]
        elif "accent" in name and "accent-2" not in name or _hue_gap(H, a_hue) <= 32 and "accent-2" not in name:
            ink = inks[0]
            C2, H2 = min(0.37, C * ink[1] / max(a_c, 0.03)), ink[2]
            if name == "--color-accent":
                L, C2 = ink[0], ink[1]              # the brand's accent, exactly: fills are the brand's own colour
        else:
            ink = inks[1 + slot(H) % (len(inks) - 1)]
            C2, H2 = min(0.37, max(C, 0.6 * ink[1]) if ink[1] > 0.02 else C * 0.3), ink[2]
        if alpha:
            a = float(alpha.rstrip("%")) / (100 if alpha.endswith("%") else 1)
            r, g, bl = (round(255 * min(1, max(0, _gam(min(1, max(0, c)))))) for c in _rgb(*hex_to_oklch(oklch_to_hex(L, C2, H2))))
            return f"rgb({r} {g} {bl} / {a:g})"
        return oklch_to_hex(L, C2, H2)

    out = {}
    for name, value in src.items():
        out[name] = _OKLCH.sub(lambda m, n=name: one(n, m), value) if "oklch(" in value else value
    return _finish(out, kit, brand)


def _as_written(m):
    """One oklch() colour of a theme's tokens as hex (or rgb with its alpha), unchanged."""
    L, C, H, alpha = float(m.group(1)) / 100, float(m.group(2)), float(m.group(3)), m.group(4)
    if alpha:
        a = float(alpha.rstrip("%")) / (100 if alpha.endswith("%") else 1)
        r, g, bl = (round(255 * min(1, max(0, _gam(min(1, max(0, c)))))) for c in _rgb(*hex_to_oklch(oklch_to_hex(L, C, H))))
        return f"rgb({r} {g} {bl} / {a:g})"
    return oklch_to_hex(L, C, H)


def _finish(out, kit, brand):
    """The derived tokens every fitted theme carries: the accent as readable type, the type on the accent, the logo
    colour and an ink that reads at 7:1."""
    paper = out.get("--color-paper", "#FFFFFF")
    accent = out.get("--color-accent", kit["accent"])
    if not re.fullmatch(r"#[0-9A-F]{6}", paper):
        paper = "#FFFFFF"
    if not re.fullmatch(r"#[0-9A-F]{6}", accent):
        accent = kit["accent"]
    out["--color-accent-text"] = readable(accent, paper)
    out["--color-on-accent"] = "#0D0D0D" if contrast(accent, "#0D0D0D") >= contrast(accent, "#FFFFFF") else "#FFFFFF"
    out["--color-accent-ink"] = out["--color-on-accent"]
    logo = _TOKENS[brand].get("logo", {}).get("fill") or ""
    out["--color-logo"] = logo if re.fullmatch(r"#[0-9A-Fa-f]{6}", logo) and contrast(logo, paper) >= 3 else "currentColor"
    ink = out.get("--color-ink", "")
    if re.fullmatch(r"#[0-9A-F]{6}", ink) and contrast(ink, paper) < 7:
        out["--color-ink"] = readable(ink, paper, 7)
    return out


def faces(slug):
    """The families the theme sets type in, with stand-ins for faces that are not openly hosted: [name, ...]."""
    found = []
    for k, v in tokens(slug).items():
        if k.startswith("--font-"):
            m = re.match(r'\s*"([^"]+)"', v)
            if m and m.group(1) not in found:
                found.append(m.group(1))
    return [FACE_SWAP.get(f, f) for f in found]


def css(slug, brand="nxt", brand_type=False, stretch=True, look=None):
    """The declarations that put a page in this theme and brand: "--color-paper:#...;--font-display:...;". `look` is
    the person's own backgrounds and type (clean_look)."""
    vals = fit(slug, brand, stretch)
    look = clean_look(look)
    vals = _apply_look(vals, look)
    if brand_type or look.get("type") == "brand":
        vals.update(brand_faces(brand))
    else:
        for k in list(vals):
            if k.startswith("--font-"):
                for a, b2 in FACE_SWAP.items():
                    vals[k] = vals[k].replace(f'"{a}"', f'"{b2}"')
    return "".join(f"{k}:{v};" for k, v in vals.items())


def _brand_vals(brand="nxt"):
    """The brand's own page as theme declarations ({name: value}), for "Brand standard"."""
    c, f = _TOKENS[brand]["color"], _TOKENS[brand]["font"]
    paper, ink = c["paper"], c["ink"]
    return {"--color-paper": paper, "--color-paper-2": c.get("panel", paper), "--color-paper-3": c.get("ecru", c.get("panel", paper)),
            "--color-ink": ink, "--color-ink-2": c.get("body", ink), "--color-muted": readable(c.get("secondary", ink), paper),
            "--color-rule": c.get("hairline", ink), "--color-rule-2": c.get("rule-mid", c.get("hairline", ink)),
            "--color-accent": c["accent"], "--color-accent-ink": c["on-accent"], "--color-on-accent": c["on-accent"],
            "--color-accent-text": readable(c["accent"], paper), "--color-focus": c.get("teal", ink),
            "--color-logo": c.get("rail", ink), **brand_faces(brand),
            "--radius-card": "3px", "--radius-pill": "3px", "--shadow-card": "none"}


def brand_css(brand="nxt", look=None):
    """The brand's own page in the same declarations a theme gives (css()), for "Brand standard" in the preview."""
    vals = _apply_look(_brand_vals(brand), clean_look(look))
    return "".join(f"{k}:{v};" for k, v in vals.items())


def brand_faces(brand="nxt"):
    """Every face token a theme or kit reads, set to the brand's faces (2 Dec, owner: "the brand fonts are switching
    across themes EVEN though I have Brand fonts selected"): display and body, and the third face most themes carry
    (--font-outlier: labels, tables, figures), its code and second-display variants."""
    f = _TOKENS[brand]["font"]
    d, b = f'"{f["display"]}", sans-serif', f'"{f["body"]}", sans-serif'
    m = f'"{f.get("mono") or f["body"]}", ui-monospace, monospace'
    return {"--font-display": d, "--font-display-2": d, "--font-body": b, "--font-outlier": m, "--font-code": m}


# ---- the person's own adjustments to a look (2 Dec) ----------------------------------------------------------------
# Owner, 2 Dec: "make sure that background colors on each panel and background of each deliverable can be modified by
# the user instead of just the defaults for each theme", and "the ability to set default themes for each deliverable
# separately". A look is a theme, a picture style and these adjustments; the text colours follow the backgrounds.
_HEX = re.compile(r"#[0-9A-F]{6}")


# (3 Dec, owner: "select regions, text, images, etc., by clicking on them, to be able to intelligently change their
# colors, type size and weight, and image styles") A look's adjustments, by the role an element plays: the page
# (paper), panels (panel), body text (ink), headings (head colour, head_size, head_weight), accents (accent). Sizes
# are steps from the theme's own, so they hold in every theme and brand; 1 is the theme's and is not stored.
LOOK_COLOURS = ("paper", "panel", "ink", "head", "accent")
HEAD_SIZES = (0.9, 1.1, 1.2)
HEAD_WEIGHTS = (400, 500, 600, 700, 800)
BODY_SIZES = (1.08, 1.15)


def clean_look(value):
    """{"paper", "panel", "ink", "head", "accent": "#RRGGBB", "head_size", "head_weight", "body_size", "type": "brand"}
    from what was sent; anything else dropped."""
    out = {}
    if isinstance(value, dict):
        for k in LOOK_COLOURS:
            v = str(value.get(k) or "").strip().upper()
            v = v if v.startswith("#") else "#" + v
            if _HEX.fullmatch(v):
                out[k] = v
        for k, allowed in (("head_size", HEAD_SIZES), ("head_weight", HEAD_WEIGHTS), ("body_size", BODY_SIZES)):
            try:
                n = float(value.get(k))
            except (TypeError, ValueError):
                continue
            hit = next((a for a in allowed if abs(a - n) < 1e-6), None)
            if hit is not None:
                out[k] = hit
        if value.get("type") == "brand":
            out["type"] = "brand"
    return out


def _apply_look(vals, look):
    """The declarations with the person's colours in place (recolour), or as they were when none is set."""
    if any(look.get(k) for k in ("paper", "panel", "ink", "accent")):
        return recolour(vals, look.get("paper"), look.get("panel"), look.get("ink"), look.get("accent"))
    return vals


def look_rules(look, paper, scope="", heads="h1,h2,h3"):
    """The type adjustments as CSS rules, for pages (deck.brand_kit) and the preview: heading size and weight, body
    size, and the heading colour. The colour reaches only headings that would otherwise be in dark ink: a heading on
    a dark band inherits light type and keeps it (relative colour syntax on the inherited colour), so a dark heading
    colour never lands on a dark panel. The colour is fitted to read on the page first. "" when nothing is set."""
    look, out, sel = clean_look(look), [], f"{scope} :is({heads})".strip()
    if look.get("head_size"):
        out.append(f"{sel}{{zoom:{look['head_size']:g}}}")
    if look.get("head_weight"):
        out.append(f"{sel}{{font-weight:{look['head_weight']}!important}}")
    if look.get("head"):
        r, g, b = (int(x, 16) for x in (readable(look["head"], paper or "#FFFFFF", 4.5)[i:i + 2] for i in (1, 3, 5)))
        t = "clamp(0, (r + g + b - 382) * 1000, 1)"           # 1 where the inherited type is light (a dark band)
        out.append(f"{sel}{{color:rgb(from currentColor calc({t} * r + (1 - {t}) * {r}) calc({t} * g + (1 - {t}) * {g}) "
                   f"calc({t} * b + (1 - {t}) * {b}))}}")
    if look.get("body_size"):
        out.append(f"{scope} :is(p,li,dd,blockquote,figcaption){{zoom:{look['body_size']:g}}}".strip())
    return "\n".join(out)


def ink_swatches(brand="nxt"):
    """Colours offered for type and accents: the brand's inks, darks and accents, each named."""
    c = _TOKENS[brand]["color"]
    keys = ("ink", "rail", "teal", "teal-dark", "accent", "accent-bright", "cyan", "kicker", "rust", "warn", "pink",
            "purple", "orange", "gold", "graphite", "extra-1", "extra-2", "extra-3")
    seen, out = set(), []
    for h in [c.get(k) for k in keys] + ["#FFFFFF"]:
        h = str(h or "").upper()
        if _HEX.fullmatch(h) and h not in seen:
            seen.add(h)
            out.append({"hex": h, "name": colour_name(h)})
    return out[:12]


def recolour(vals, paper=None, panel=None, own_ink=None, own_accent=None):
    """Theme declarations on the person's own page and panel backgrounds. The backgrounds are theirs; every text colour
    is moved, hue kept, until it reads: ink at 7:1 on the page, the panel kept light or dark enough for that ink at
    4.5:1, secondary text and the accent's text colour at 4.5:1, rules visible."""
    out = dict(vals)
    hexv = lambda k: str(out.get(k) or "").upper() if _HEX.fullmatch(str(out.get(k) or "").upper()) else ""
    was_paper = hexv("--color-paper") or "#FFFFFF"
    if paper:
        out["--color-paper"] = paper
    p = hexv("--color-paper") or "#FFFFFF"
    ink = hexv("--color-ink") or "#141414"
    if own_ink:                                    # (3 Dec) the person's text colour, moved only until it reads (4.5:1)
        ink = readable(own_ink, p, 4.5)
    elif contrast(ink, p) < 7:                       # the theme's own paper becomes the type on a page turned dark (or light)
        ink = next((c for c in (was_paper, readable(ink, p, 7)) if contrast(c, p) >= 7),
                   "#0D0D0D" if contrast("#0D0D0D", p) >= contrast("#FFFFFF", p) else "#FFFFFF")
    out["--color-ink"] = ink
    pan = panel or hexv("--color-paper-2")
    if pan:                                        # the panels carry the same type, so they stay where it reads
        pan = readable(pan, ink, 4.5)
        L, C, H = hex_to_oklch(pan)
        out["--color-paper-2"] = pan
        if panel or hexv("--color-paper-3"):
            out["--color-paper-3"] = readable(oklch_to_hex(L - 0.04 if L > 0.5 else L + 0.04, C, H), ink, 4.5) if panel                 else readable(hexv("--color-paper-3"), ink, 4.5)
    for k in ("--color-ink-2", "--color-muted"):
        if hexv(k):
            out[k] = readable(hexv(k), p, 4.5)
    for k, want in (("--color-rule", 1.6), ("--color-rule-2", 1.25)):
        if hexv(k) and contrast(hexv(k), p) < want:
            out[k] = readable(hexv(k), p, want)
    if own_accent:                                 # (3 Dec) the person's accent; type on it is black or white, whichever reads
        out["--color-accent"] = own_accent
        on = "#0D0D0D" if contrast("#0D0D0D", own_accent) >= contrast("#FFFFFF", own_accent) else "#FFFFFF"
        out["--color-on-accent"] = out["--color-accent-ink"] = on
    if hexv("--color-accent"):
        out["--color-accent-text"] = readable(hexv("--color-accent"), p)
    if hexv("--color-logo") and contrast(hexv("--color-logo"), p) < 3:
        out["--color-logo"] = "currentColor"
    return out


def swatches(brand="nxt"):
    """Backgrounds offered beside "the theme's own": the brand's papers, tints and darks, then plain neutrals, each
    named. A person can also type any colour."""
    c = _TOKENS[brand]["color"]
    keys = ("paper", "pale", "ecru", "panel", "accent-pale", "wash-cool", "wash-warn", "teal", "teal-dark", "rail", "ink")
    seen, out = set(), []
    for h in [c.get(k) for k in keys] + ["#F7F4EC", "#EEF0F2", "#1E2328"]:
        h = str(h or "").upper()
        if _HEX.fullmatch(h) and h not in seen:
            seen.add(h)
            out.append({"hex": h, "name": colour_name(h)})
    return out[:12]


# Every deliverable a look can be set for (owner, 2 Dec: "I want the user to be able to set defaults for every
# deliverable inside this gallery picker and be able to apply them"): (id, label, group, the specimen slides that show
# it in the preview). A task's kind is its id; a document is "artifact:<its kind>". Every builder renders through
# deck.use_brand / deck.brand_kit, so a default reaches any of them through current() and current_look().
_DELIVERABLES = [
    ("deck", "Deck", "Decks, maps and pictures", "cover,ins,info,per,chr"),
    ("journey_map", "Journey map", "Decks, maps and pictures", "jm,per"),
    ("diagram", "Diagram and infographic", "Decks, maps and pictures", "info,mm,jm"),
    # (3 Dec, owner) drawn as diagrams, not documents; a task's kind is diagram:<family> (kind_of)
    ("diagram:architecture", "Architecture map", "Decks, maps and pictures", "mm"),
    ("diagram:org-chart", "Org chart", "Decks, maps and pictures", "mm"),
    ("diagram:blueprint", "Service blueprint", "Decks, maps and pictures", "jm"),
    ("diagram:systems-map", "Technology audit (systems map)", "Decks, maps and pictures", "gap"),
    ("prototype", "Prototype", "Decks, maps and pictures", "proto"),
    ("research_report", "Research report", "Reports and tables", "rep,chr,gap"),
    ("datatable", "Data table", "Reports and tables", "gap,rep"),
]
_DOC_PREVIEW = {"personas": "per", "gap": "gap", "competitive": "gap", "tech-audit": "gap", "heuristic-ux": "gap",
                "studyguide": "sg", "flashcards": "sg", "quiz": "sg", "faq": "sg", "chronology": "chr", "roadmap": "chr",
                "mindmap": "mm", "arch": "mm", "org": "mm", "blueprint": "jm", "recommendations": "ins,rep",
                "strategy": "ins,rep"}
TOOL_KIND = {"start_deck": "deck", "start_diagram": "diagram", "start_journey_map": "journey_map"}


def deliverables():
    """[{id, label, group, only}] for the Looks gallery: the studio's own kinds, then every document kind."""
    out = [{"id": i, "label": l, "group": g, "only": o} for i, l, g, o in _DELIVERABLES]
    try:
        from . import artifacts
        for k, v in artifacts.KINDS.items():
            if k in artifacts.DIAGRAM_KINDS:         # drawn as diagrams since 3 Dec: listed above
                continue
            label = (v.get("label") if isinstance(v, dict) else str(v)) or k
            out.append({"id": f"artifact:{k}", "label": label[:1].upper() + label[1:], "group": "Documents",
                        "only": _DOC_PREVIEW.get(k, "rep")})
    except Exception:
        pass
    return out


def kind_of(task):
    """The deliverable id of a task: its kind, a document's "artifact:<kind>"."""
    task = task or {}
    k = str(task.get("kind") or "")
    fam = (task.get("brief") or {}).get("family") or ""
    if k == "diagram" and fam in ("architecture", "org-chart", "blueprint", "systems-map"):
        return f"diagram:{fam}"                  # (3 Dec) its own default, else the diagram's (_default_for)
    return f"artifact:{(task.get('brief') or {}).get('kind') or ''}" if k == "artifact" else k


def _default_for(kind):
    """The saved default for a deliverable id; a named diagram (diagram:<family>) falls back to the diagram's."""
    d = defaults()
    return d.get(kind) or (d.get(kind.split(":", 1)[0]) if kind.startswith("diagram:") else None) or {}


def chosen(value):
    """A theme picked on purpose: a theme's id, or BRAND for the brand's own pages ("" when nothing was picked, so the
    deliverable's default applies)."""
    return BRAND if str(value or "").strip().lower() == BRAND else clean(value)


LOOK_SCHEMA = {"type": "object", "additionalProperties": False, "description": (
    "only when the person asks for their own background colours or the brand's fonts; leave it out otherwise"),
    "properties": {"paper": {"type": "string", "description": "page background colour, #RRGGBB"},
                   "panel": {"type": "string", "description": "panel and card background colour, #RRGGBB"},
                   "ink": {"type": "string", "description": "body text colour, #RRGGBB"},
                   "head": {"type": "string", "description": "heading colour, #RRGGBB"},
                   "accent": {"type": "string", "description": "accent colour (bars, rules, highlights), #RRGGBB"},
                   "head_size": {"type": "number", "enum": list(HEAD_SIZES), "description": "headings smaller or larger than the theme's"},
                   "head_weight": {"type": "integer", "enum": list(HEAD_WEIGHTS), "description": "heading weight"},
                   "body_size": {"type": "number", "enum": list(BODY_SIZES), "description": "body text larger than the theme's"},
                   "type": {"type": "string", "enum": ["theme", "brand"], "description": "brand: the brand's own fonts"}}}


_DEFAULTS = {"at": 0.0, "v": None}


def defaults():
    """{deliverable id: {"theme", "pictures", "look"}}: the look each deliverable starts with, as the person set it in
    the Looks gallery or on a plan card. Empty until they set one; nothing is chosen for them."""
    import time
    if _DEFAULTS["v"] is not None and time.time() - _DEFAULTS["at"] < 2:
        return _DEFAULTS["v"]
    from . import store
    try:
        c = store.conn()
        c.execute("CREATE TABLE IF NOT EXISTS prefs (k TEXT PRIMARY KEY, v TEXT)")
        r = c.execute("SELECT v FROM prefs WHERE k = 'look_defaults'").fetchone()
        saved = json.loads(r[0]) if r else {}
    except (ValueError, Exception):
        saved = {}
    ids = {d["id"] for d in deliverables()}
    v = {k: x for k, x in saved.items() if k in ids and isinstance(x, dict)}
    _DEFAULTS.update(at=time.time(), v=v)
    return v


def set_default(kind, theme="", pictures="", look=None):
    """Keep (or, with no theme, pictures or adjustments, clear) the starting look for one deliverable, or for every one
    with kind "*"; returns defaults()."""
    from . import store, worlds
    ids = [d["id"] for d in deliverables()]
    if kind != "*" and kind not in ids:
        raise ValueError("not a deliverable a look can be set for")
    d = dict(defaults())
    t, w, lk = chosen(theme), worlds.clean(pictures), clean_look(look)
    for k in (ids if kind == "*" else [kind]):
        if t or w or lk:
            d[k] = {"theme": t or BRAND, "pictures": w, "look": lk}
        else:
            d.pop(k, None)
    c = store.conn()
    c.execute("CREATE TABLE IF NOT EXISTS prefs (k TEXT PRIMARY KEY, v TEXT)")
    c.execute("INSERT OR REPLACE INTO prefs (k, v) VALUES ('look_defaults', ?)", (json.dumps(d),))
    c.commit()
    _DEFAULTS.update(at=0.0, v=None)
    return defaults()


def brief(slug, limit=1800):
    """The theme as a reference a composer reads before it writes: the material, then its Type, Surfaces, Range, Voice
    and Do-nots, trimmed. Hallmark's own words."""
    t = _BY[slug]
    sec = sections(slug)
    parts = [f"Page material: {t['name']} ({t['genre']}, {t['posture']}). {t['material']}."]
    for h in ("Type", "Surfaces", "Range", "Voice", "Do-nots"):
        if sec.get(h):
            parts.append(f"{h}: " + " ".join(sec[h].split())[: limit // 5])
    return "\n".join(parts).replace(chr(0x2014), ",")


def _plain(text):
    """Hallmark's markdown as plain sentences: no bold marks, code ticks or list dashes."""
    text = re.sub(r"```.*?```", "", str(text or ""), flags=re.S)
    text = text.replace("**", "").replace("`", "")
    return " ".join(re.sub(r"(?m)^\s*-\s+", "", text).split())


def reference(slug=None, limit=1400):
    """(2 Dec, the goal: the Hallmark themes as references for the composers, beside Impeccable's craft floor) The page
    theme in force as a writer reads it: its material, the voice its words take, the forms its pages use and what it
    never does, in Hallmark's own words, then the picture style the piece is drawn in. Tokens, type and surfaces are
    applied by code, so they are left out. "" on the brand's own pages, so a run with no theme asks exactly as before
    (tests/test_builder.py replays those byte for byte)."""
    slug = clean(slug) if slug is not None else current()
    if not slug:
        return ""
    t, sec = _BY[slug], sections(slug)
    lines = [f"The page theme for this piece is {t['name']}: {t['material']}. The pages are built in it by code; your "
             "words and the forms you choose should suit it."]
    for h, cap in (("Voice", limit // 4), ("Range", limit // 2), ("Do-nots", limit // 4)):
        if sec.get(h):
            text = _plain(sec[h])
            if len(text) > cap:                    # whole sentences only
                text = text[:cap]
                text = text[: text.rfind(". ") + 1] if ". " in text else text.rsplit(" ", 1)[0] + "."
            lines.append(f"Its {h.lower() if h != 'Do-nots' else 'do-nots'}: " + text)
    try:
        # (3 Dec, the goal: the full Hallmark repo as the composers' reference) the theme's signature devices, read from
        # its site (hallmark/skins/<slug>.json), where they sit on parts a writer shapes: titles, quotes, figures, tables,
        # charts. The skin draws the type, rules and surfaces; the writer gives the devices something to hold.
        from . import skins
        held = {"title", "head", "subhead", "kicker", "lead", "quote", "num", "table", "chart"}
        dev = []
        for d in (skins.load(slug) or {}).get("devices") or []:
            text = str(d.get("device") if isinstance(d, dict) else d or "").strip().rstrip(".")
            if text and (not isinstance(d, dict) or held & set(d.get("hosts") or [])):
                dev.append(text if len(text) <= 170 else text[:170].rsplit(" ", 1)[0])
        if dev:
            lines.append("Its signature devices, from its own site: "
                         + "; ".join(dev[:4]) + ". Shape the content so they have something to hold (a title that "
                         "states the finding as a short sentence, a quote worth pulling, steps that read as numbered "
                         "clauses); never describe the devices in the text.")
    except Exception:
        pass
    try:
        from . import worlds
        w = worlds.current()
        if w["id"] == worlds.HALLMARK:
            lines.append("Pictures follow the theme's own picture direction, so ask for subjects it can draw.")
        elif w["id"] != worlds.NONE:
            lines.append(f"Pictures are drawn as {w['label']}" + (f" ({w['lineage']})" if w.get("lineage") else "")
                         + ", so ask for subjects that style can draw.")
        if w["id"] != worlds.NONE:
            # (3 Dec, the goal: the gallery's examples as few-shot references) the slide and picture pairs every example
            # picture in the Looks gallery was drawn from (themepreview.SUBJECTS), so the composer sees how a picture
            # is matched to its slide; the style wording is added by code (deckstudio.picture_request).
            from .themepreview import SUBJECTS
            lines.append("Examples from this look's gallery, each picture matched to its slide: "
                         + "; ".join(f'the slide "{s}" has the picture "{p}"' for s, p in SUBJECTS.values())
                         + ". Match each picture you ask for to its own slide in the same way; do not reuse these subjects.")
    except Exception:
        pass
    lines.append("The theme shapes word choice and form only. Every rule above about evidence, quotes, numbers and "
                 "titles still decides each claim; where the theme's voice names prices or figures, they appear only "
                 "inside a cited quote. A title is still a complete sentence stating a conclusion, never a topic label. "
                 f"Never use the theme's name ({t['name']}) or its material in a title, a product name or a persona.")
    return "\n\n" + "\n".join(lines).replace(chr(0x2014), ",")


_NOW = threading.local()


@contextlib.contextmanager
def use(slug, look=None):
    """Set pages in this theme for the calls inside (BRAND or "" for the brand's own pages), with the person's own
    backgrounds and type (clean_look), whatever task the thread last worked on."""
    was, was_look = getattr(_NOW, "theme", None), getattr(_NOW, "look", None)
    _NOW.theme, _NOW.look = clean(slug) or BRAND, clean_look(look)
    try:
        yield
    finally:
        _NOW.theme, _NOW.look = was, was_look


def current_look():
    """The adjustments in force: those set by use(), else the working task's (its brief's "look"), else {}."""
    v = getattr(_NOW, "look", None)
    if v is None:
        v = _task_choice("look", {})
    return clean_look(v)


def current():
    """The theme in force: the one set by use(), else the working task's (its brief's "theme"), else "" (the brand's
    own pages). (Owner, 2 Dec: any picture style with any theme, hand-picked on the plan card.)"""
    t = getattr(_NOW, "theme", None)
    if t is None:
        t = _task_choice("theme", "")
    return clean(t)


def _task_choice(field, empty):
    """The working task's own choice of `field`, else the default for its kind of deliverable (2 Dec), else `empty`."""
    try:
        from . import store
        tid, _ = store.current_task()
        task = store.get_task(tid) if tid else None
        if not task:
            return empty
        brief = task.get("brief") or {}
        if field in brief:
            return brief[field] or empty
        if field == "look":
            return default_look(kind_of(task), brief.get("theme") or "") or empty
        return _default_for(kind_of(task)).get(field) or empty
    except Exception:
        return empty


def default_look(kind, theme=""):
    """The adjustments saved for a kind of deliverable, for the theme in force ("" = the saved theme). (3 Dec, owner:
    "none of the theme's own styles work!") Colours belong to the theme they were saved with: a deck default of white
    paper and teal ink, saved with the brand's pages, was laid over every theme a run picked, so each came out teal on
    white. With another theme only the type adjustments carry; the gallery (web/looks.js) drops colours the same way."""
    d = _default_for(kind)
    lk = clean_look(d.get("look"))
    if theme and (chosen(theme) or BRAND) != (chosen(d.get("theme")) or BRAND):
        lk = {k: v for k, v in lk.items() if k not in LOOK_COLOURS}
    return lk


def deck_roles(slug, brand="nxt", look=None):
    """The deck renderer's colour and face roles (deck.py: RAIL, TEAL, ACCENT, INK, PAPER, ...) filled from the theme
    fitted to the brand, so a deck, its pictures and every page built from deck.brand_kit take the theme. Hex without
    "#". RAIL and TEAL stay dark (they carry light type on covers and panels), INK reads on PAPER at 7:1. `look` is the
    person's own backgrounds and type; on the brand's own pages (BRAND) only those change."""
    look = clean_look(look)
    if slug not in _BY:
        f = _apply_look(_brand_vals(brand), look)
        paper = f["--color-paper"]
        out = {}
        if any(look.get(k) for k in ("paper", "panel", "ink")):
            out = {k: v.lstrip("#").upper() for k, v in {
                "PAPER": paper, "BAND": f["--color-paper-2"], "INK": f["--color-ink"],
                "MUTED": readable(f["--color-muted"], paper, 4.5), "CYAN": f["--color-accent-text"]}.items()}
        if look.get("accent"):
            out |= {k: f[v].lstrip("#").upper() for k, v in (("ACCENT", "--color-accent"), ("ON_ACCENT", "--color-on-accent"),
                                                              ("CYAN", "--color-accent-text"))}
        return out | _type_roles(look, paper)
    f = _apply_look(fit(slug, brand), look)
    hx = {k[8:]: v for k, v in f.items() if k.startswith("--color-") and re.fullmatch(r"#[0-9A-F]{6}", v)}
    paper, ink = hx.get("paper", "#FFFFFF"), hx.get("ink", "#141414")
    accent = f.get("--color-accent", "#B8B800")
    # (3 Dec) RAIL and TEAL have two jobs in every deck renderer: the strong surfaces (cover, closing, table header,
    # quote panel), with the PAPER colour as type on them, and the ink of titles, numbers and statements on the page.
    # Both jobs need RAIL and TEAL to contrast with PAPER. On a dark page the strong surfaces are therefore drawn in the
    # ink family and their type in the page's dark paper (inverted panels); until 3 Dec RAIL was the dark paper itself,
    # so 15 dark themes drew titles and cover type at 1:1 (the owner's Manifesto and Brutal screenshots).
    if luminance(paper) < luminance(ink):
        rail = ink
        deep = next((hx[k] for k in ("accent", "accent-2", "ink-2", "muted") if k in hx and hx[k] != ink
                     and contrast(hx[k], paper) >= 4.5), readable(accent, paper, 4.5))
    else:
        rail = ink if luminance(ink) < 0.06 else readable(ink, "#FFFFFF", 12)
        deep = next((hx[k] for k in ("paper-3", "ink-2", "accent-2", "muted") if k in hx and contrast(hx[k], "#FFFFFF") >= 7), rail)
        rail, deep = readable(rail, paper, 4.5), readable(deep, paper, 4.5)
    band = hx.get("paper-2", paper)
    line = hx.get("rule-2") or hx.get("rule") or hx.get("muted") or ink
    muted = hx.get("muted") or hx.get("ink-2") or ink
    faces_ = [] if look.get("type") == "brand" else faces(slug)          # brand type: the brand's own faces stay
    return {k: v.lstrip("#").upper() for k, v in {
        "RAIL": rail, "TEAL": deep, "ACCENT": accent, "ON_ACCENT": f.get("--color-on-accent", "#0D0D0D"),
        "CYAN": f.get("--color-accent-text", accent), "INK": ink, "MUTED": readable(muted, paper, 4.5),
        # (3 Dec) LIGHT is the deck's pale tone: type on the dark cover and closing panels, hairlines on light slides
        # (the brands' E4E4DC). The theme's rule colour is moved lighter, hue kept, until it reads on both dark panels;
        # Carnival in DECIEM had given a dark red at 1.9:1 on the cover.
        "LIGHT": readable(readable(line, rail, 4.5), deep, 4.5), "PAPER": paper, "BAND": band}.items()} | {
        "DISPLAY_FONT": faces_[0] if faces_ else "", "BODY_FONT": faces_[1] if len(faces_) > 1 else (faces_[0] if faces_ else "")
    } | _type_roles(look, paper)


def _type_roles(look, paper):
    """The deck renderer's type adjustments (deck._font): heading colour (fitted to the page; only titles drawn in the
    page's ink take it), heading size and weight, body size. Only what the person set."""
    out = {}
    if look.get("head"):
        out["HEAD_INK"] = readable(look["head"], paper, 4.5).lstrip("#").upper()
    if look.get("head_size"):
        out["HEAD_SCALE"] = look["head_size"]
    if look.get("head_weight"):
        out["HEAD_WEIGHT"] = look["head_weight"]
    if look.get("body_size"):
        out["BODY_SCALE"] = look["body_size"]
    return out


def kit(slug):
    """The theme's kit: the stylesheet that draws its surfaces, rules, tables, controls, marks and pictures on a page
    whose root carries data-theme="<slug>" (ia_next/hallmark/kits/README.md has the contract). "" when none is written."""
    try:
        with open(os.path.join(HERE, "kits", clean(slug) + ".css"), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


# ---- the theme's pictures ----------------------------------------------------------------------------------------
# Hallmark directs a photograph for every theme (the front matter's photo: line and the Surfaces "Photographs" note):
# what it shows, how it is lit and framed, and how it is printed (duotone, mono, warm, tint). IA Next Local draws
# illustrations, never photographs (owner, 1 Dec), so the direction is carried over to a drawing: the same subject
# matter and framing, printed the same way, in the theme's colours fitted to the brand.
_PHOTO_WORDS = ((r"\bphotographs?\b", "pictures"), (r"\bphotos?\b", "pictures"), (r"\bshot\b", "drawn"),
                (r"\bheld to the lens\b", "held up close"), (r"\blens\b", "eye"), (r"\bcamera\b", "eye"),
                (r"\bfilm's grain\b", "grain of the print"), (r"\bprinted as cyanotypes\b", "printed like a cyanotype"))
_FRAME_NOISE = re.compile(r"(radius|caption|keyline|scrim|hairline|\bpx\b|type (?:over|crosses|never)|thumbnail|mat\b|"
                          r"die-cut|tilted|full-bleed|columns|tag may|"
                          # (3 Dec) words set on or beside a picture: drawn, they come out as made-up lettering
                          r"\bfacts?\b|\btype\b|\bhead\b|measurements|\bmono\b|phone screen|\bfigure may|\bname\b|state tag|"
                          # hands as the subject: drawn large in the foreground (Carnival's "the bottle in a hand")
                          r"^hands\b)", re.I)


def _frame_subjects_out(note):
    """(3 Dec) The theme gives a picture its framing, light and print; the slide gives its subject. Hallmark's photo notes
    list the theme's own example subjects after a colon or in brackets ("one subject filling the frame: the bottle in a
    hand, the fruit cut open"), and drawn beside the slide's subject they took the picture over (a hand and a bottle in
    the foreground of an empty ticket hall). Each sentence keeps what comes before its colon; brackets go."""
    note = re.sub(r"\s*\([^)]*\)", "", note)
    return " ".join(re.sub(r"(?<!\d):(?!\d)[^.;]*([.;]|$)", r"\1", s) for s in re.split(r"(?<=[.;])\s+", note))


def colour_name(h):
    """A plain name for a colour, for a picture engine that reads words better than codes: "deep blue", "cream"."""
    L, C, H = hex_to_oklch(h)
    if L < 0.22:
        return "near-black"
    if C < (0.015 if L > 0.85 else 0.035):
        if L > 0.93:
            return "cream" if 50 <= H <= 110 and C > 0.008 else "white"
        return "light grey" if L > 0.7 else ("dark grey" if L < 0.4 else "grey")
    names = ((20, "pink"), (45, "red"), (70, "orange"), (100, "yellow"), (125, "chartreuse"), (160, "green"),
             (195, "teal"), (225, "cyan"), (270, "blue"), (310, "purple"), (345, "magenta"), (361, "pink"))
    base = next(n for top, n in names if H < top)
    if L > 0.8:
        return "pale " + base if C < 0.09 else "light " + base
    return ("deep " + base) if L < 0.45 else base


def _named(h):
    return f"{colour_name(h)} ({h})"


def picture(slug, brand="nxt"):
    """The theme's picture direction as a drawing style, in the same shape as a world record (worlds.json): opening,
    law, people, avoid. worlds.request(subject, who, {}, picture(slug, brand)) gives the full request."""
    t, f = _BY[slug], fit(slug, brand)
    hexes = {k[8:]: v for k, v in f.items() if k.startswith("--color-") and re.fullmatch(r"#[0-9A-F]{6}", v)}
    paper, ink = hexes.get("paper", "#FFFFFF"), hexes.get("ink", "#141414")
    accent, a2 = hexes.get("accent", ink), hexes.get("accent-2") or hexes.get("ink-2") or hexes.get("muted") or ink
    words = str(t.get("photo") or "natural").split()
    mode, args = words[0], [w for w in words[1:] if "=" not in w]
    adj = dict(w.split("=", 1) for w in words[1:] if "=" in w)
    num = lambda k: float(adj.get(k, 0) or 0)
    if mode == "duotone":
        a, b = (hexes.get(args[0], ink), hexes.get(args[1], paper)) if len(args) >= 2 else (ink, paper)
        dark, light = sorted((a, b), key=luminance)
        treat = (f"Printed in exactly two inks, like a two-colour print: {_named(dark)} for every line, shadow and dark "
                 f"area, {_named(light)} for the light areas and the ground. No third colour anywhere.")
        avoid = "full colour, third colour, gradients"
    elif mode == "mono":
        treat = (f"One ink only: {_named(ink)} lines and hatching on {_named(paper)} paper, shadows built from dense "
                 "cross-hatching. No colour, no grey wash.")
        avoid = "colour, colour wash, grey gradient"
    elif mode == "tint":
        treat = (f"Fine {_named(ink)} line work with one flat tint of {_named(accent)} laid over the main shapes, like a "
                 "single spot colour. No other colour.")
        avoid = "full colour, gradients"
    elif mode == "warm":
        treat = (f"Fine ink line work with warm, sunlit flat washes on {_named(paper)} paper; the colour comes from "
                 f"{_named(accent)} and {_named(a2)}, softened and warm.")
        if num("sepia") > 0:
            treat = f"Sepia ink line work and sepia washes on {_named(paper)} paper, a touch of {_named(accent)}."
        avoid = "cold blue cast, neon, gradients"
    elif mode == "muted":
        treat = (f"Fine {_named(ink)} line work with soft, greyed flat washes; colour held low, a little "
                 f"{_named(accent)} for one detail, on {_named(paper)} paper.")
        avoid = "saturated colour, neon, gradients"
    else:
        treat = (f"Fine {_named(ink)} line work with flat, true-to-life colour washes, restrained; {_named(accent)} and "
                 f"{_named(a2)} appear as small accents, on {_named(paper)} paper.")
        avoid = "neon, gradients"
    tone = []
    if max(num("con"), 0) >= 20:
        tone.append("strong contrast, deep darks and clean lights")
    if num("sat") <= -12:
        tone.append("colour held back")
    if num("vib") >= 15:
        tone.append("colour lively but true")
    if num("exp") <= -8:
        tone.append("a little dark overall")
    note = next((ln for ln in sections(slug).get("Surfaces", "").splitlines()
                 if re.match(r"^- (\*\*)?Photographs", ln.strip())), "")
    note = _frame_subjects_out(re.sub(r"^- (\*\*)?Photographs:?(\*\*)?:?\s*", "", note.strip()))
    keep = []                                       # page furniture (radius, captions, frames) is dropped clause by clause
    for sentence in re.split(r"(?<=[.;])\s+", note):
        parts = [c.strip(" .;") for c in re.split(r",\s+(?![^()]*\))", sentence) if c.strip(" .;")]
        parts = [c for c in parts if not _FRAME_NOISE.search(c)]
        if parts:
            keep.append(", ".join(parts) + ".")
    frame = " ".join(keep)[:380]
    for pat, rep in _PHOTO_WORDS:
        frame = re.sub(pat, rep, frame, flags=re.I)
    frame = re.sub(r"\([^)]*`[^)]*\)|`[^`]*`", "", frame).replace(chr(0x2014), ",")
    law = (f"an illustration drawn and printed for a page in the {t['name']} manner, never a photograph. "
           f"{treat} {'; '.join(tone).capitalize() + '.' if tone else ''} "
           f"{('What the picture shows and how it is framed: ' + frame) if frame else ''}").strip()
    return {"id": "theme-" + slug, "label": t["name"], "opening": "An illustration of this scene, seen whole",
            "law": " ".join(law.split()), "people": "small", "avoid": avoid + ", photograph, photorealistic, 3d render"}


def deal(text_, seed="", n=3):
    """The themes whose keywords the request names, best first; the seed orders ties. Always the same for the same input."""
    words = str(text_ or "").lower()
    scored = []
    for t in _INDEX:
        hits = sum(1 for k in t["keywords"] if k in words)
        tie = int(hashlib.sha256(f"{seed}{t['slug']}".encode()).hexdigest(), 16) % 1000
        scored.append((-hits, tie, t["slug"]))
    return [s for _, _, s in sorted(scored)[:n]]
