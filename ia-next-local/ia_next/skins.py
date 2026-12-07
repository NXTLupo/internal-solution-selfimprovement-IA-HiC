"""Hallmark theme skins (3 Dec 2026). The owner: "selecting a theme doesn't at all dramatically change the deck appearance
or any of the deliverables appearances ... Some themes just change font colors to something barely legible!", then
"MAKE SURE YOU ANALYZE THE FULL HALLMARK REPO" and "audit theme visual elements in their entirety against EVERY
deliverable's EXACT composition elements".

Until 3 Dec a theme reached a deliverable as colours and two faces (deck.brand_kit). A skin is the rest of the theme:
how it draws each COMPOSITION ROLE (panel, strong band, table, chip, quote, picture frame, kicker, title, rule ...),
read from the theme's whole Hallmark site (site/themes/<slug>/style.css, index.html, tokens.css and its theme note) into
hallmark/skins/<slug>.json by scripts/build_hallmark_skins.py. hallmark/composition.json names every element of every
deliverable with the role it plays and the surface it sits on, so css() can give each element its role's treatment.

Every value in a skin is written on the theme's tokens (var(--color-*), var(--font-*)), never a literal colour, so it is
re-inked for NXT, Northeastern and DECIEM like the rest of the theme. css() resolves the tokens for the brand in force
and moves any text colour that would read under 4.5:1 on its surface until it reads: a theme can change how a
deliverable looks as much as its site does, and never how well it reads."""
import functools
import json
import os
import re

from . import materials

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hallmark")
SKINS = os.path.join(HERE, "skins")
COMPOSITION = os.path.join(HERE, "composition.json")

ROLES = ("page", "title", "head", "subhead", "kicker", "label", "lead", "body", "panel", "strong", "accent_field", "rule",
         "quote", "cite", "table", "chip", "num", "pic", "marker", "chart", "foot", "control", "mark")
TEXT = ("title", "head", "subhead", "kicker", "label", "lead", "body", "cite", "num", "foot")
SURFACES = ("panel", "strong", "accent_field", "quote", "chip", "control", "pic")
FILLED = ("strong", "accent_field", "chip", "control")    # surfaces that bring their own type colour

# ---- the value grammar: what a skin may say -----------------------------------------------------------------------
_V = r"var\(--color-[a-z0-9-]+(?:, ?var\(--color-[a-z0-9-]+\))?\)"   # a theme-only token may carry a fallback
_C1 = rf"(?:{_V}|transparent|currentColor)"
_MIX = rf"color-mix\(in (?:srgb|oklch), ?{_C1}(?: \d{{1,3}}(?:\.\d+)?%)?, ?{_C1}(?: \d{{1,3}}(?:\.\d+)?%)?\)"
COLOR = rf"(?:{_MIX}|{_C1})"
_N = r"-?(?:\d+(?:\.\d+)?|\.\d+)"
LEN = rf"(?:{_N}(?:px|em|rem)|0)"
_STYLE = r"(?:solid|dashed|dotted|double)"
# a grain texture: an SVG noise filter as a data URI, numbers only (no colour literal, link or script inside)
_GRAIN = r"url\(\"data:image/svg\+xml,[^\"]+\"\)"
_GRAIN_BAD = re.compile(r"%23[0-9a-fA-F]{6}|%23[0-9a-fA-F]{3}(?![0-9a-zA-Z])|#[0-9a-fA-F]{3,6}\b|rgb|hsl|oklch|script|href|javascript|"
                        r"https?:(?!//www\.w3\.org/2000/svg)", re.I)
GRAMMAR = {
    "color": COLOR,
    "font": r"var\(--font-[a-z0-9-]+(?:, ?var\(--font-[a-z0-9-]+\))?\)",
    "weight": r"(?:[1-9]00|normal|bold)",
    "transform": r"(?:none|uppercase|lowercase|capitalize)",
    "tracking": rf"(?:{LEN}|normal)",
    "leading": r"(?:\d(?:\.\d+)?|normal)",
    "style": r"(?:normal|italic|oblique)",
    "scale": r"\d(?:\.\d+)?",
    "border": rf"(?:none|0|{LEN} {_STYLE} {COLOR})",
    "radius": rf"(?:{LEN}|{_N}%)(?: (?:{LEN}|{_N}%)){{0,3}}",
    "shadow": rf"(?:none|(?:inset )?{LEN} {LEN}(?: {LEN}){{0,2}} {COLOR}(?:, ?(?:inset )?{LEN} {LEN}(?: {LEN}){{0,2}} {COLOR})*)",
    "padding": rf"{LEN}(?: {LEN}){{0,3}}",
    "filter": rf"(?:none|(?:(?:saturate|contrast|grayscale|sepia|brightness)\({_N}%?\)|hue-rotate\({_N}deg\))(?: (?:(?:saturate|contrast|grayscale|sepia|brightness)\({_N}%?\)|hue-rotate\({_N}deg\)))*)",
    "rotate": rf"(?:0|{_N}deg)",
    "blend": r"(?:normal|multiply|screen|overlay|darken|lighten|luminosity|color-burn|soft-light)",
    "texture": rf"(?:none|{_GRAIN}|(?:repeating-)?(?:linear|radial)-gradient\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)(?:, ?(?:repeating-)?(?:linear|radial)-gradient\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))*)",
    "size2": rf"(?:auto|(?:{LEN}|{_N}%)(?: (?:{LEN}|{_N}%))?(?:, ?(?:{LEN}|{_N}%)(?: (?:{LEN}|{_N}%))?)*)",
    "shape": r"(?:square|disc|bar|none|ring|diamond)",
    "glyph": "[\u201c\u201d\u00ab\u00bb\u2018\u2019\"\u00b6\u00a7\u2192\u2022\u25a0\u25cf\u25c6\u25b2\u2605\u2731/|\u00b7#*+\u00d7]{1,2}",
    "dash": r"(?:none|\d+(?: \d+)*)",
    "textdec": rf"(?:none|(?:underline|overline|line-through)(?: {_STYLE}| wavy)?(?: {COLOR})?(?: {LEN})?)",
    "stroke": rf"{LEN} {COLOR}",
    "fvn": r"(?:normal|tabular-nums|oldstyle-nums|lining-nums|slashed-zero|small-caps)(?: (?:tabular-nums|oldstyle-nums|lining-nums|slashed-zero))*",
    "synthesis": r"(?:none|weight|style)",
    "len": LEN,
}

# each role's fields and the grammar each one obeys (the schema the analysis wrote, D:/tmp/hallmark/analysis/SCHEMA.md)
FIELDS = {
    "page": {"bg": "color", "texture": "texture", "texture_size": "size2", "texture_where": r"(?:all|corner|bands)"},
    "panel": {"bg": "color", "fg": "color", "border": "border", "radius": "radius", "shadow": "shadow"},
    "strong": {"bg": "color", "fg": "color", "border": "border", "radius": "radius", "shadow": "shadow"},
    "accent_field": {"bg": "color", "fg": "color", "border": "border", "radius": "radius", "shadow": "shadow"},
    "rule": {"line": "border", "heavy": "border"},
    "quote": {"font": "font", "weight": "weight", "style": "style", "transform": "transform", "bg": "color", "fg": "color",
              "border": "border", "radius": "radius", "mark": "glyph", "mark_color": "color"},
    "cite": {"font": "font", "weight": "weight", "transform": "transform", "color": "color"},
    "table": {"border": "border", "th_bg": "color", "th_fg": "color", "th_font": "font", "th_weight": "weight",
              "th_transform": "transform", "td_rule": "border", "row_alt": "color"},
    "chip": {"bg": "color", "fg": "color", "border": "border", "radius": "radius", "font": "font", "weight": "weight",
             "transform": "transform", "shadow": "shadow"},
    "num": {"font": "font", "weight": "weight", "color": "color"},
    "pic": {"border": "border", "radius": "radius", "shadow": "shadow", "filter": "filter", "rotate": "rotate",
            "blend": "blend", "bg": "color", "padding": "padding"},
    "marker": {"shape": "shape"},
    "chart": {"stroke": "color", "stroke_width": "len", "node_bg": "color", "node_border": "border", "dash": "dash"},
    "foot": {"font": "font", "color": "color"},
    "control": {"bg": "color", "fg": "color", "border": "border", "radius": "radius", "shadow": "shadow",
                "active_bg": "color", "active_fg": "color"},
}
for _r in ("title", "head", "subhead", "kicker", "label", "lead", "body"):
    FIELDS[_r] = {"font": "font", "weight": "weight", "transform": "transform", "tracking": "tracking", "style": "style",
                  "color": "color", **({"leading": "leading"} if _r in ("title", "head") else {})}

# declarations a theme may add beyond its role fields (from a field's "extra" note or a signature device's css), by
# the grammar each obeys; anything else in a note is prose and is not read
EXTRA = {"text-shadow": "shadow", "-webkit-text-stroke": "stroke", "text-decoration": "textdec",
         "text-decoration-color": "color", "text-decoration-thickness": "len", "text-underline-offset": "len",
         "outline": "border", "outline-offset": "len", "border-top": "border", "border-bottom": "border",
         "border-left": "border", "border-right": "border", "border-block": "border", "font-variant-numeric": "fvn", "font-synthesis": "synthesis",
         "font-style": "style", "letter-spacing": "tracking", "text-transform": "transform", "box-shadow": "shadow",
         "border-radius": "radius", "border": "border", "outline-color": "color"}
# where an extra declaration is safe: borders and shadows on surfaces and pictures, type details on type
_EXTRA_FOR = {
    "surface": {"border-top", "border-bottom", "border-left", "border-right", "border-block", "outline", "outline-offset", "box-shadow",
                "border-radius", "border", "outline-color"},
    "text": {"text-shadow", "-webkit-text-stroke", "text-decoration", "text-decoration-color", "text-decoration-thickness",
             "text-underline-offset", "font-variant-numeric", "font-synthesis", "font-style", "letter-spacing",
             "text-transform", "border-bottom", "border-top", "border-left"},
}


def ok(value, kind):
    """`value` is a whole value of grammar `kind` (a GRAMMAR key or a regex)."""
    if not isinstance(value, str):
        return False
    v = " ".join(value.split())
    if kind == "texture" and v.startswith('url("data:') and _GRAIN_BAD.search(v):
        return False
    if kind == "texture" and re.match(r"(?:repeating-)?(?:linear|radial|conic)-gradient\(", v):
        return all(_gradient_ok(g) for g in _split_top(v))
    pat = GRAMMAR.get(kind, kind)
    return bool(v) and re.fullmatch(pat, v) is not None


_GRAD_WORDS = {"linear", "radial", "conic", "repeating", "gradient", "to", "at", "from", "in", "srgb", "oklch", "circle",
               "ellipse", "closest", "farthest", "side", "corner", "left", "right", "top", "bottom", "center", "deg", "turn",
               "px", "em", "rem", "transparent"}


def _split_top(v):
    """A comma list split at the top level only (commas inside brackets stay)."""
    out, depth, cur = [], 0, ""
    for ch in v:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return out + [cur.strip()] if cur.strip() else out


def _gradient_ok(g):
    """One gradient whose colours are all theme tokens (or mixes of them) and whose other words are geometry."""
    if g.count("(") != g.count(")") or not re.match(r"(?:repeating-)?(?:linear|radial|conic)-gradient\(", g):
        return False
    rest = g
    for _ in range(4):                                  # nested mixes and fallbacks, innermost first
        rest = re.sub(COLOR, " ", rest)
    if re.search(r"#|rgb|hsl|oklch|url|var\(", rest, re.I):
        return False
    return all(w in _GRAD_WORDS for w in re.findall(r"[a-z]+", rest.lower()))


def _decls(text):
    """The top-level `property: value` declarations in a note or a signature's css (inside braces is skipped)."""
    text = re.sub(r"\{[^{}]*\}", " ", str(text or ""))
    out = []
    for m in re.finditer(r"(?<![\w-])(-?-?[a-z][a-z-]*)\s*:\s*([^;{}\n]+?)\s*(?=;|$|\n|\))", text):
        prop, val = m.group(1), " ".join(m.group(2).split()).rstrip(".,")
        if prop in EXTRA and ok(val, EXTRA[prop]):
            out.append((prop, val))
    return out


def clean(raw):
    """A theme breakdown (the analysis JSON) reduced to what a page may use: {slug, posture, roles: {role: {field:
    value}}, extra: {role: {property: value}}, deck: {...}, devices: [...], never: [...]}. A value outside its grammar
    is dropped, never repaired."""
    roles_in = raw.get("roles") or {}
    roles, extra = {}, {}
    for role, fields in FIELDS.items():
        src = roles_in.get(role) or {}
        got = {}
        for f, kind in fields.items():
            v = src.get(f)
            if isinstance(v, (int, float)) and kind in ("weight", "scale"):
                v = str(v)
            if isinstance(v, str):
                v = " ".join(v.split())
                if f in ("border", "line", "heavy", "td_rule", "node_border") and ";" in v and not v.startswith("border"):
                    head, tail = v.split(";", 1)            # "0; border-top: 2px solid ...": no box, a side rule
                    if f == "border":
                        for prop, val in _decls(tail):
                            if prop in ("border-top", "border-bottom", "border-left", "border-right", "border-block"):
                                extra.setdefault(role, {}).setdefault(prop, val)
                    v = head.strip()
                if f in ("border", "line", "heavy", "td_rule", "node_border") and v.startswith("border"):
                    m = re.match(r"border(?:-(top|bottom|left|right))?\s*:\s*([^;]+)", v)
                    if m and ok(m.group(2), "border"):
                        side = m.group(1)
                        if side and f == "border":
                            extra.setdefault(role, {})[f"border-{side}"] = m.group(2).strip()
                            continue
                        v = m.group(2).strip()
                if kind == "color" and "gradient(" in v and not ok(v, kind):
                    m = re.search(COLOR, v.split("gradient(", 1)[1])   # a lit or graded ground: its first colour reads as the ground
                    v = m.group(0) if m else v
                if kind == "len" and not ok(v, kind):
                    if re.fullmatch(r"\d+(?:\.\d+)?", v):     # a bare stroke width is in px
                        v += "px"
                    m = re.match(rf"({LEN})\b", v)
                    v = m.group(1) if m else v
                if ok(v, kind):
                    got[f] = v
        if got:
            roles[role] = got
        allowed = _EXTRA_FOR["text"] if role in TEXT or role == "quote" else _EXTRA_FOR["surface"]
        for prop, val in _decls(src.get("extra")):
            if prop in allowed:
                extra.setdefault(role, {}).setdefault(prop, val)
    devices = []
    for sig in raw.get("signatures") or []:
        hosts = [h for h in (sig.get("host_roles") or []) if h in FIELDS and h != "page"]
        found = _decls(sig.get("css"))
        used = []
        for h in hosts:
            allowed = _EXTRA_FOR["text"] if h in TEXT or h == "quote" else _EXTRA_FOR["surface"]
            for prop, val in found:
                if prop in allowed and prop not in extra.get(h, {}):
                    extra.setdefault(h, {})[prop] = val
                    used.append(prop)
        devices.append({"device": str(sig.get("device") or "")[:240], "hosts": hosts, "applied": sorted(set(used))})
    deck = {}
    for k, kind in (("title_caps", bool), ("quote_caps", bool), ("strong_inverted", bool), ("title_scale", float),
                    ("panel_edge_pt", float), ("shadow_offset_pt", float), ("radius_pt", float), ("rule_pt", float),
                    ("pic_frame_pt", float), ("pic_tilt_deg", float)):
        v = (raw.get("deck") or {}).get(k)
        if isinstance(v, bool) and kind is bool:
            deck[k] = v
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and kind is float:
            deck[k] = round(max(-6.0, min(6.0, float(v))), 2) if k != "title_scale" else round(max(0.8, min(1.8, float(v))), 2)
    ps = (raw.get("deck") or {}).get("panel_shadow")
    if ps in ("none", "hard", "soft"):
        deck["panel_shadow"] = ps
    return {"slug": raw.get("slug"), "posture": raw.get("posture") if raw.get("posture") in ("light", "dark") else "",
            "material": " ".join(str(raw.get("material") or "").split())[:400], "roles": roles, "extra": extra,
            "deck": deck, "devices": devices, "never": [str(x)[:240] for x in (raw.get("never") or [])][:8],
            "sources": [str(x) for x in (raw.get("sources_read") or [])][:12]}


@functools.lru_cache(maxsize=None)
def load(slug):
    """The theme's skin, or {} (no skin: the theme reaches pages as colours and faces only)."""
    try:
        with open(os.path.join(SKINS, f"{slug}.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


@functools.lru_cache(maxsize=None)
def composition():
    """{deliverable kind: [{"selector", "role", "on"}, ...]}: every element of every deliverable and the role it plays."""
    try:
        with open(COMPOSITION, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    out = {k: [e for e in v if e.get("role") in ROLES and e.get("role") != "mark"] for k, v in data.items() if isinstance(v, list)}
    for fam in DIAGRAM_PAGES:                      # (3 Dec) the four named diagrams share one page: diagram.render_html
        out.setdefault("diagram:" + fam, out.get("diagram", []))
    return out


DIAGRAM_PAGES = ("architecture", "org-chart", "blueprint", "systems-map")


# ---- resolving tokens for the brand in force ----------------------------------------------------------------------
def _hex(v):
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9A-F]{6}", v.upper()) else None


def _mix(a, b, t):
    """`a` with `t` of `b` mixed in, in sRGB."""
    pa, pb = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(pa, pb))


def resolve(value, tok, under=None, fg=None):
    """A colour value as #RRGGBB for these tokens; `under` stands for transparent (the surface beneath) and `fg` for
    currentColor. None when it cannot be resolved."""
    v = " ".join(str(value or "").split())
    m = re.fullmatch(r"var\(--color-([a-z0-9-]+)(?:, ?var\(--color-([a-z0-9-]+)\))?\)", v)
    if m:
        return _hex(tok.get(f"--color-{m.group(1)}")) or (_hex(tok.get(f"--color-{m.group(2)}")) if m.group(2) else None)
    if v == "transparent":
        return under
    if v == "currentColor":
        return fg
    m = re.fullmatch(rf"color-mix\(in (?:srgb|oklch), ?({_C1})(?: (\d+(?:\.\d+)?)%)?, ?({_C1})(?: (\d+(?:\.\d+)?)%)?\)", v)
    if m:
        a, b = resolve(m.group(1), tok, under, fg), resolve(m.group(3), tok, under, fg)
        if not (a and b):
            return a or b
        pa = float(m.group(2)) if m.group(2) else (100 - float(m.group(4)) if m.group(4) else 50)
        return _mix(a, b, 1 - pa / 100)
    return None


def _swap_colours(text, tok, under, fg):
    """A border or shadow value with each colour in it resolved to hex (the brand's own inks)."""
    def one(m):
        return resolve(m.group(0), tok, under, fg) or m.group(0)
    return re.sub(COLOR, one, text)


def tokens(slug, brand, look=None):
    """The theme's fitted tokens for the brand with the person's adjustments: {"--color-paper": "#...", ...}."""
    look = materials.clean_look(look)
    vals = materials._apply_look(materials.fit(slug, brand), look)
    if look.get("type") == "brand":                   # the brand's faces hold (owner, 2 Dec)
        vals.update(materials.brand_faces(brand))
    return vals


# ---- the stylesheet ---------------------------------------------------------------------------------------------
def surfaces(skin, tok):
    """Each surface role's ground and type colour, resolved and made to read: {role: (bg, fg)}."""
    paper = _hex(tok.get("--color-paper")) or "#FFFFFF"
    ink = _hex(tok.get("--color-ink")) or "#141414"
    R = skin.get("roles") or {}
    page_bg = resolve((R.get("page") or {}).get("bg"), tok) or paper
    out = {"page": (page_bg, ink)}
    defaults = {"panel": ("var(--color-paper-2)", "var(--color-ink)"), "strong": ("var(--color-ink)", "var(--color-paper)"),
                "accent_field": ("var(--color-accent)", "var(--color-on-accent)"), "quote": ("transparent", "var(--color-ink)"),
                "chip": ("transparent", "var(--color-ink)"), "control": ("var(--color-paper)", "var(--color-ink)"),
                "pic": ("transparent", "var(--color-ink)")}
    for role, (dbg, dfg) in defaults.items():
        r = R.get(role) or {}
        bg = resolve(r.get("bg") or dbg, tok, under=page_bg) or page_bg
        fg = resolve(r.get("fg") or dfg, tok, fg=ink) or ink
        out[role] = (bg, materials.readable(fg, bg, 4.5) if materials.contrast(fg, bg) < 4.5 else fg)
    t = R.get("table") or {}
    th_bg = resolve(t.get("th_bg") or "transparent", tok, under=page_bg) or page_bg
    th_fg = resolve(t.get("th_fg") or "var(--color-ink)", tok, fg=ink) or ink
    out["th"] = (th_bg, th_fg if materials.contrast(th_fg, th_bg) >= 4.5 else materials.readable(th_fg, th_bg, 4.5))
    return out


def _text_colour(role, on, skin, tok, surf, head=None):
    """The type colour for an element of `role` on the surface `on`: the role's own colour where it reads at 4.5:1
    (the accent as type only on the page itself), else the surface's own type colour, moved until it reads. `head` is
    the person's own heading colour (a look's adjustment), which wins over the theme's on the page and panels."""
    bg, sfg = surf.get(on) or surf["page"]
    if on in FILLED:
        return sfg
    if head and role in ("title", "head", "subhead"):
        return materials.readable(head, bg, 4.5)
    want = ((skin.get("roles") or {}).get(role) or {}).get("color")
    c = resolve(want, tok, fg=sfg) if want else None
    if c and "accent" in (want or "") and on != "page":
        c = None
    if c and materials.contrast(c, bg) >= 4.5:
        return c
    return materials.readable(sfg, bg, 4.5) if materials.contrast(sfg, bg) < 4.5 else sfg


def font(value, tok):
    """A face token as a font-family list for these tokens (open stand-ins for faces that are not openly hosted)."""
    m = re.fullmatch(r"var\((--font-[a-z0-9-]+)(?:, ?var\((--font-[a-z0-9-]+)\))?\)", " ".join(str(value or "").split()))
    v = (tok.get(m.group(1)) or (tok.get(m.group(2)) if m.group(2) else None)) if m else None
    if not v:
        return None
    for a, b in materials.FACE_SWAP.items():
        v = v.replace(f'"{a}"', f'"{b}"')
    return v


def _type_decls(r, extra, tok, under, fg):
    out = []
    for f, prop in (("font", "font-family"), ("weight", "font-weight"), ("transform", "text-transform"),
                    ("tracking", "letter-spacing"), ("style", "font-style"), ("leading", "line-height")):
        v = r.get(f)
        if v and f == "font":
            v = font(v, tok)
        if v:
            out.append((prop, v))
    return out + [(p, _swap_colours(v, tok, under, fg)) for p, v in extra.items()]


def _box_decls(r, tok, under, fg):
    out = []
    if r.get("border"):
        out.append(("border", _swap_colours(r["border"], tok, under, fg)))
    if r.get("radius"):
        out.append(("border-radius", r["radius"]))
    if r.get("shadow"):
        out.append(("box-shadow", _swap_colours(r["shadow"], tok, under, fg)))
    return out


def _block(selectors, decls):
    if not selectors or not decls:
        return ""
    body = ";".join(f"{p}:{v} !important" for p, v in decls)
    return ":is(" + ",".join(selectors) + "){" + body + "}"


def rules(slug, brand, look=None, kind=None, elements=None):
    """The skin's stylesheet for one deliverable (its elements from composition.json, or `elements`), in the brand in
    force: each element gets its role's treatment, and every text colour reads at 4.5:1 on the surface it sits on.
    "" when the theme has no skin or the deliverable no composition."""
    skin = load(slug) if slug else {}
    els = elements if elements is not None else composition().get(kind or "", [])
    if not skin or not els:
        return ""
    tok = tokens(slug, brand, look)
    surf = surfaces(skin, tok)
    R, X = skin.get("roles") or {}, skin.get("extra") or {}
    page_bg, ink = surf["page"]
    groups = {}

    def add(sel, decls):
        key = tuple(decls)
        groups.setdefault(key, []).append(sel)

    for e in els:
        sel, role, on = e["selector"], e["role"], e.get("on") or "page"
        inherit = on == "inherit"                # an inline mark (a footnote link) that sits in text on any surface
        if on not in surf:
            on = "page"
        r, x = R.get(role) or {}, X.get(role) or {}
        decls = []
        if role in TEXT:
            colour = _text_colour(role, on, skin, tok, surf, materials.clean_look(look).get("head"))
            decls = _type_decls(r, x, tok, surf[on][0], colour) + [("color", "inherit" if inherit else colour)]
        elif role in SURFACES:
            bg, fg = surf[role]
            decls = [("background-color", bg), ("color", fg)] + _box_decls(r, tok, surf[on][0], fg)
            decls += [(p, _swap_colours(v, tok, surf[on][0], fg)) for p, v in x.items()]
            if not any(p in ("background", "background-image") for p, _ in decls):
                # (3 Dec) a surface that is also the page element (a deck's cover and closing are section.slide) drops
                # the page texture: Hum's dot grain is drawn on an opaque cream base and hid its dark cover, so the
                # light title vanished (the contact sheet, Northeastern deck)
                decls.append(("background-image", "none"))
            if role in ("quote", "chip"):
                decls += _type_decls({k: r[k] for k in ("font", "weight", "style", "transform") if k in r}, {}, tok, bg, fg)
            if role == "pic":
                # the frame, corners, shadow and tilt are the theme's; its photo filter and blend are not applied, because
                # IA Next Local's pictures are drawn in the theme's own colours already (hallmark/pictures)
                decls = [d for d in decls if d[0] not in ("color", "background-color")]
                if r.get("rotate") and r["rotate"] != "0":
                    decls.append(("rotate", r["rotate"]))
                if r.get("padding"):
                    decls.append(("padding", r["padding"]))
        elif role == "rule":
            line = r.get("line")
            if line:
                m = re.match(rf"({LEN}) ({_STYLE}) (.+)", line)
                if m:
                    decls = [("border-color", resolve(m.group(3), tok, page_bg, ink) or ink)]
        elif role == "table":
            th_bg, th_fg = surf["th"]
            th = [("background-color", th_bg), ("color", th_fg)] + [(p, font(v, tok) if f == "th_font" else v)
                  for f, p in (("th_font", "font-family"), ("th_weight", "font-weight"), ("th_transform", "text-transform"))
                  if (v := r.get(f)) and (f != "th_font" or font(v, tok))]
            add(f"{sel} th", th)
            if r.get("td_rule"):
                add(f"{sel} td", [("border-bottom", _swap_colours(r["td_rule"], tok, page_bg, ink))])
            if r.get("border"):
                decls = [("border-top", _swap_colours(r["border"], tok, page_bg, ink)),
                         ("border-bottom", _swap_colours(r["border"], tok, page_bg, ink))]
            for p, v in x.items():
                decls.append((p, _swap_colours(v, tok, page_bg, ink)))
        elif role == "marker":
            shape = r.get("shape")
            if shape in ("square", "bar", "diamond"):
                decls = [("border-radius", "0")]
            elif shape in ("disc", "ring"):
                decls = [("border-radius", "50%")]
        elif role == "chart":
            if r.get("stroke"):
                decls.append(("stroke", resolve(r["stroke"], tok, page_bg, ink) or ink))
            if r.get("stroke_width"):
                decls.append(("stroke-width", r["stroke_width"]))
        elif role == "page":
            decls = [("background-color", page_bg), ("color", ink)]
            p = R.get("page") or {}
            if p.get("texture") and p.get("texture") != "none" and p.get("texture_where") == "all":
                decls += [("background-image", _swap_colours(p["texture"], tok, page_bg, ink)),
                          ("background-size", p.get("texture_size") or "auto")]
        if decls:
            add(sel, decls)
    return "\n".join(_block(sels, list(d)) for d, sels in groups.items())
