"""Write ia_next/hallmark/skins/<slug>.json (each Hallmark theme's treatment of every composition role) and
ia_next/hallmark/composition.json (every element of every deliverable, with its role and the surface it sits on) from
the 3 Dec analysis of the full Hallmark repo (default D:/tmp/hallmark/analysis: one <slug>.json per theme, written to
its SCHEMA.md from site/themes/<slug>/style.css, index.html, tokens.css and the theme note, plus _composition.json).

Values are kept only where they pass ia_next.skins' grammar (theme tokens only, no literal colours); nothing is
repaired or invented. Run from the ia-next-local folder:  python scripts/build_hallmark_skins.py [analysis folder]"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ia_next import skins  # noqa: E402

# Elements the inventory placed on one surface that a layout also puts on another (3 Dec, seen in the legibility audit:
# the deck footer is on the page on body slides and on the strong surface on the cover and the closing). More specific
# than the inventory's own selector, so they win where both match.
SUPPLEMENT = {"deck": [
    {"selector": "section.slide.cover > footer, section.slide.closing > footer", "role": "foot", "on": "strong",
     "what": "sources line on the cover and the closing"},
    {"selector": "section.slide.cover > footer > span:last-child, section.slide.closing > footer > span:last-child",
     "role": "num", "on": "strong", "what": "slide number on the cover and the closing"},
], "journey": [
    {"selector": "blockquote.q.big cite", "role": "cite", "on": "quote", "what": "source under the persona's quote card"},
]}

# Inventory corrections (3 Dec, legibility audit): a folding section or a study card is a container, not a control. As
# a control, a theme whose buttons are ink-filled (Broadside) filled the whole PRD section with ink under dark prose.
REMAP = {
    "document": {"details.sec": {"role": "rule"}},
    "deck": {"article > details": {"role": "rule"}},           # the speaker notes under each slide, on the viewer ground
    "study:": {"details.item": {"role": "panel"}, "details.item.card": {"role": "panel"}, ".ans p": {"on": "panel"}},
}

# Inline marks that sit inside text on any surface take their colour from that text (skins.rules: on "inherit").
INHERIT = re.compile(r"(^|\s)sup\.fn a$|(^|\s)\.fn a$|(^|\s)sup\.cite$")


def _steps(sel):
    """The compound selectors of a descendant chain, combinators dropped: ".study > blockquote cite" -> [.study, blockquote, cite]."""
    return [t for t in re.split(r"\s+|>|\+|~", sel.strip()) if t]


def _same(anc, desc):
    """A step of an ancestor's selector covers the same step of a descendant's when every class and attribute of the
    ancestor's is in the descendant's and the tags agree where both name one: ".big" covers "blockquote.big", but
    "section.block.take" does not cover "section.block" (that h2 is in every block, not only the takeaway)."""
    def parts(t):
        ps = re.findall(r"[.#]?[A-Za-z0-9_-]+|\[[^\]]*\]", t.split(":")[0])
        tag = ps[0] if ps and ps[0][0] not in ".#[" else ""
        return tag, {p for p in ps if p != tag}
    (ta, ca), (tb, cb) = parts(anc), parts(desc)
    if ta and tb != ta and not (not tb and ca):         # a bare "summary" never covers ".prose"
        return False
    return bool(ta or ca) and ca <= cb


def _surface_from_ancestors(els):
    """An element inside another inventory element that is a surface (a quote, a card, a strong band) sits on that
    surface, whatever the hand-entered "on" says (3 Dec, audit: a quote's cite was declared on the panel the quote sits
    on, and Dusk's light quote card put pale cite text on it). The nearest such ancestor wins."""
    surf = [(e, _steps(e["selector"])) for e in els if e["role"] in skins.SURFACES and "," not in e["selector"]]
    for e in els:
        if "," in e["selector"] or e.get("on") == "inherit":
            continue
        mine, best = _steps(e["selector"]), None
        for a, steps in surf:
            if a is not e and len(steps) < len(mine) and all(_same(x, y) for x, y in zip(steps, mine))                     and (best is None or len(steps) > len(best[1])):
                best = (a, steps)
        if best:
            e["on"] = best[0]["role"]
    return els

_SELECTOR = re.compile(r"^[A-Za-z0-9_\-\.\#\[\]=\"' :>+~(),*^$|]+$")


def main(src):
    os.makedirs(skins.SKINS, exist_ok=True)
    index = json.load(open(os.path.join(skins.HERE, "index.json"), encoding="utf-8"))
    slugs = [t["slug"] for t in (index.get("themes") if isinstance(index, dict) else index)]
    wrote, missing = 0, []
    for slug in slugs:
        p = os.path.join(src, f"{slug}.json")
        if not os.path.exists(p):
            missing.append(slug)
            continue
        raw = json.load(open(p, encoding="utf-8"))
        raw["slug"] = slug
        with open(os.path.join(skins.SKINS, f"{slug}.json"), "w", encoding="utf-8") as fh:
            json.dump(skins.clean(raw), fh, ensure_ascii=False, indent=1)
        wrote += 1
    comp = os.path.join(src, "_composition.json")
    kinds = 0
    if os.path.exists(comp):
        data = json.load(open(comp, encoding="utf-8"))
        from ia_next import lookpreview                              # the inventory is keyed by deliverable id; renderers ask by form
        out = {}
        for kind, d in data.items():
            if not isinstance(d, dict) or kind.startswith("_") or d.get("same_as"):
                continue
            kind = lookpreview.form(kind)
            if not kind:
                continue
            els = out.get(kind, [])
            for e in d.get("elements") or []:
                sel, role, on = str(e.get("selector") or "").strip(), e.get("role"), e.get("on") or "page"
                if role not in skins.ROLES or role == "mark" or not sel or not _SELECTOR.match(sel) or "{" in sel:
                    continue
                for prefix, fixes in REMAP.items():
                    if kind == prefix or (prefix.endswith(":") and kind.startswith(prefix)):
                        fix = fixes.get(sel) or {}
                        role, on = fix.get("role", role), fix.get("on", on)
                if INHERIT.search(sel):
                    on = "inherit"
                els.append({"selector": sel, "role": role, "on": on if on in skins.ROLES or on == "inherit" else "page",
                            "what": str(e.get("what") or "")[:120]})
            if els:
                kinds += kind not in out
                out[kind] = _surface_from_ancestors(els)
        for kind, extra in SUPPLEMENT.items():
            if kind in out:
                out[kind] += extra
        with open(skins.COMPOSITION, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"skins written: {wrote}; missing: {missing or 'none'}; deliverables in composition: {kinds}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "D:/tmp/hallmark/analysis")
