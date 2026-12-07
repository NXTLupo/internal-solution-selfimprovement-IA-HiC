"""The picture styles ("worlds") a deliverable can be drawn in (2 Dec 2026).

Owner, 2 Dec: "I'm not satisfied with the visual illustrations and graphics options ... give the user a more robust
range of illustrative options, that are not AI cliche and slop, and can be applied to EVERY deliverable."

Until now every picture was asked for in one of two fixed strings (deckstudio.illustration_style, showcase.art_style).
The method here is Impeccable's (github.com/pbakaus/impeccable, Apache 2.0), rebuilt on the local picture engine: a
world is a real drawing or print tradition written as two to four sentences of visual law, the picture request names
the subject first and carries only what the engine cannot know, and one world holds across a deliverable. The catalog
is ia_next/worlds.json, written for IA Next Local. A world reaches the person only when the owner has approved it
from pictures drawn on this machine (scripts/worlds_proof.py); IA_NEXT_WORLDS_ALL=1 shows the rest for that proof.

Every drawing module already asks deckstudio.picture_request for its request, so the world is read there: from the
task the thread is working on (its brief's "pictures"), or from worlds.use(...) around a call made outside a task.
"""
import contextlib
import hashlib
import json
import os
import re
import threading

_PATH = os.path.join(os.path.dirname(__file__), "worlds.json")
_NOW = threading.local()
NONE = "typographic"           # the world that draws no picture
AUTO = "auto"                  # chosen from the subject (deal)
HALLMARK = "hallmark"          # the picture Hallmark directs for the page theme (materials.picture), drawn as illustration


def _load():
    with open(_PATH, encoding="utf-8") as fh:
        return json.load(fh)


_CAT = _load()
_BY_ID = {w["id"]: w for w in _CAT["worlds"]}
DEFAULT = _CAT["default"]


def show_all():
    return os.environ.get("IA_NEXT_WORLDS_ALL", "") == "1"


def get(wid):
    """The world record, or the default's when the id is unknown. Owner, 2 Dec: "I want to be able to hand select (and
    give the user the ability to hand select) any image style with any theme", so a picked style is honoured whether or
    not it is approved; approval now decides only what is dealt by subject (deal) and listed first. HALLMARK is the
    theme's own picture direction, in the theme in force, and the default when no theme is."""
    wid = str(wid or "")
    if wid == HALLMARK:
        from . import deck, materials
        theme = materials.current()
        if theme:
            brand = next((k for k, v in deck.BRAND_NAMES.items() if v == getattr(deck, "BRAND_NAME", "")), "nxt")
            return materials.picture(theme, brand) | {"id": HALLMARK, "family": "theme", "lineage": "", "tags": [], "approved": True, "ground": "light"}
        return _BY_ID[DEFAULT]
    return _BY_ID.get(wid) or _BY_ID[DEFAULT]


def listing():
    """Every world a person may pick: the default first, then the approved ones, then the rest, "No picture" last."""
    rows = sorted(_CAT["worlds"], key=lambda w: (w["id"] != DEFAULT, w["id"] == NONE, not w["approved"]))
    return [{"id": w["id"], "label": w["label"], "family": w["family"], "lineage": w["lineage"], "approved": w["approved"]}
            for w in rows]


def choices():
    """The values a tool's "pictures" argument takes. "auto" joins them once the owner has switched dealing on."""
    ids = [w["id"] for w in listing()]
    return ([AUTO] if _CAT.get("deal_by_subject") else []) + ids + [HALLMARK]


def labels():
    return {w["id"]: w["label"] for w in _CAT["worlds"]} | {AUTO: "Chosen for the subject", HALLMARK: "The theme's own"}


def clean(value):
    """A picked value as a world id, or "" when nothing valid was picked."""
    v = str(value or "").strip().lower()
    return v if v in choices() else ""


def deal(text, seed=""):
    """The world for a subject nobody picked one for: the approved worlds whose tags the text names, the seed choosing
    among the best. The same text and seed always give the same world."""
    words = set(re.findall(r"[a-z]{4,}", str(text or "").lower()))
    scored = []
    for w in _CAT["worlds"]:
        if w["id"] == NONE or not (w["approved"] or show_all()):
            continue
        hits = sum(1 for t in w["tags"] if t in words or any(x.startswith(t) for x in words))
        scored.append((hits, w["id"]))
    best = max((h for h, _ in scored), default=0)
    if best == 0:
        return DEFAULT
    top = sorted(i for h, i in scored if h == best)
    return top[int(hashlib.sha256(str(seed).encode()).hexdigest(), 16) % len(top)]


def _record(eid):
    from . import store
    return store.safe_path(eid, "design.json")


def kept(eid):
    """The world this engagement's deliverables are drawn in, once one was picked: "" when none was."""
    try:
        with open(_record(eid), encoding="utf-8") as fh:
            return clean(json.load(fh).get("pictures"))
    except (OSError, ValueError, PermissionError, TypeError, AttributeError):
        return ""


def remember(eid, wid):
    """A style picked for one deliverable holds for the engagement's later ones, so a deck, its journey map and its
    infographic share one picture voice (Impeccable keeps the same record as DESIGN.md)."""
    wid = clean(wid)
    if not eid or not wid or wid == AUTO:
        return
    try:
        with open(_record(eid), "w", encoding="utf-8") as fh:
            json.dump({"pictures": wid}, fh)
    except (OSError, PermissionError):
        pass


def of(brief, seed="", eid="", kind=""):
    """The world a task draws in: the one its brief asks for, else the engagement's, else the one set for its kind of
    deliverable in the Looks gallery (2 Dec), else the default."""
    brief = brief or {}
    picked = clean(brief.get("pictures"))
    if picked == AUTO:
        return deal(" ".join(str(brief.get(k) or "") for k in ("goal", "request", "audience", "persona", "scope")), seed)
    if not picked and kind:
        try:
            from . import materials
            picked = clean(materials._default_for(kind).get("pictures"))
        except Exception:
            picked = ""
    return clean(brief.get("pictures")) or (kept(eid) if eid else "") or picked or DEFAULT


@contextlib.contextmanager
def use(wid):
    """Draw in this world for the calls inside, whatever task the thread last worked on."""
    was = getattr(_NOW, "world", None)
    _NOW.world = get(wid)["id"]
    try:
        yield
    finally:
        _NOW.world = was


def current():
    """The world record in force: the one set by use(), else the working task's, else the default."""
    wid = getattr(_NOW, "world", None)
    if not wid:
        try:
            from . import store
            tid, _ = store.current_task()
            t = store.get_task(tid) if tid else None
            from . import materials
            wid = of((t or {}).get("brief"), tid or "", (t or {}).get("engagement_id") or "", materials.kind_of(t)) if t else DEFAULT
        except Exception:
            wid = DEFAULT
    return get(wid)


def draws(wid=None):
    """False for the world that carries a deliverable on type alone."""
    return (get(wid) if wid else current())["id"] != NONE


PEOPLE = {
    "none": "There are no figures in the picture.",
    "small": ("People, when the scene has any: at most one, small and seen from a distance, in a simple natural pose, with "
              "correct anatomy and natural proportions. Hands are small, plain and empty, or hidden behind an object."),
    "figure": ("People, when the picture has any: one or two simplified figures shown whole, with correct anatomy: one head, "
               "two arms, two legs. Hands are plain and empty. Never a close-up of a face or of hands."),
}
GUARD = ("No text anywhere: no words, letters, numbers, labels, captions, signage, logos or watermarks; screens, pages and "
         "signs are blank. Not a photograph, no photorealism, no 3D render, not futuristic, no glowing effects.")


def law(w, tokens):
    """A world's visual law with the brand's colours in place, then the guards every world keeps."""
    text = w["law"]
    for k, v in tokens.items():
        text = text.replace("{" + k + "}", str(v))
    return f"Style: {text} {PEOPLE[w['people']]} {GUARD}"


def request(subject, who, tokens, w=None):
    """The full request for one picture in a world other than the default: the subject first, then the law."""
    w = w or current()
    return f"{w['opening']}: {subject}. {who if w['people'] != 'none' else ''}".strip() + f"\n\n{law(w, tokens)}"
