"""IA Next Local's diagram renderer and editable PowerPoint exporter (3 Dec 2026, owner: "Why do we have to be coupled
to HiC's containers?"; 5 Dec: IA Next Local's own, native first). It runs in the render service: natively in WSL
(scripts/setup_native_render.sh) or in IA Next Local's own render container.

engine/ began as a copy of HiC's proxy modules (nxt_diagram_render, gold_pptx_export, pptx_export, brand_fonts,
render_sandbox) with their fonts and Mermaid, and is now maintained here; nothing refreshes it from HiC.
design-system/ beside this file holds the brand tokens, icon glyphs and the DECIEM template it reads. A brand
IA Next Local adds (brands.py) sends its own colours and faces as `palette`.

Routes (mounted by app.py):
- POST /diagram        {spec, brand, canvas, palette?}             -> {"dataUri": "data:image/png;base64,..."} or {"dataUri": ""}
- POST /diagram-pptx   {items: [{spec}|{html}], brand, palette?}   -> an editable .pptx (native shapes and text)
- POST /stages-pptx    {slides: [#stage html, ...]}               -> an editable .pptx
"""
import base64
import json
import os
import sys
import tempfile

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "engine"))
TOKENS = os.path.join(HERE, "design-system", "figma-tokens.json")
BRANDS = ("nxt", "nu", "deciem")
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
router = APIRouter()


def norm_brand(brand):
    b = str(brand or "nxt").strip().lower()
    return b if b in BRANDS else "nxt"


def tokens():
    try:
        with open(TOKENS, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def palette(brand, canvas="light"):
    """HiC's _diagram_palette (proxy/app.py), copied: the GOLD exhibit's colours and faces from the brand tokens."""
    b = norm_brand(brand)
    c = "dark" if str(canvas).lower() == "dark" else "light"
    bt = tokens().get(b.upper(), {}) or {}
    toks = bt.get("color", {}) or {}
    fonts = bt.get("font", {}) or {}

    def hx(role, fb):
        v = toks.get(role)
        return v if isinstance(v, str) and v.startswith("#") else fb
    accent = hx("accent", "#B8B800" if b == "nxt" else "#C8102E")
    ink = hx("ink", "#141414" if b == "nxt" else "#16233C")
    cyan = hx("cyan", "#00B7C3" if b == "nxt" else "#1D6E64")
    rail = hx("rail", "#0D0D0D" if b == "nxt" else "#0E1626")
    paper = hx("paper", "#FFFFFF")
    return {"accent": accent, "ink": ink, "cyan": cyan, "rail": rail, "paper": paper,
            "kicker": hx("kicker", cyan), "warn": hx("warn", "#CC6644" if b == "nxt" else "#C8102E"),
            "wash_warn": hx("wash-warn", "#FAF1EC"), "wash_cool": hx("wash-cool", "#EBF7F8"),
            "band": hx("band", accent), "band_text": hx("band-text", "#0D0D0D" if b == "nxt" else "#FFFFFF"),
            "grey": hx("grey", "#73757A"), "hairline": hx("hairline", "#DDDDD6"),
            "title_face": fonts.get("title") or ("Archivo" if b == "nxt" else "Lato"),
            "body_face": fonts.get("body") or ("Archivo" if b == "nxt" else "Lato"),
            "mono_face": fonts.get("mono") or ("IBM Plex Mono" if b == "nxt" else "Lato"),
            "disp_face": fonts.get("display") or ("Saira Condensed" if b == "nxt" else "Lato"),
            "bg": rail if c == "dark" else paper, "fg": paper if c == "dark" else ink,
            **({"css_body": "'DECIEM Body'", "css_title": "'DECIEM Display'",
                "css_disp": "'DECIEM Display'", "css_mono": "'DECIEM Label'",
                "label_weight": "700", "label_transform": "uppercase",
                "rail_chrome": False,
                "title_transform": fonts.get("title-transform") or "none"} if b == "deciem" else {})}


def _pal(body):
    """The brand's palette, with the colours a caller sends for a brand of its own laid over it."""
    pal = palette(body.get("brand"), body.get("canvas") or "light")
    extra = body.get("palette")
    if isinstance(extra, dict):
        pal.update({k: v for k, v in extra.items() if isinstance(v, (str, bool, int))})
    return pal


INFO_KINDS = frozenset((
    "stat-row", "process-flow", "comparison", "ranked-bars", "composition", "funnel", "pyramid", "nested",
    "concept-cluster", "concept_cluster", "cluster", "data-architecture", "architecture", "arch"))


def _has_content(spec):
    """HiC's _diagram_spec_has_content (proxy/app.py), copied: diagram shapes carry labels, nodes, phases, lanes or
    layers; a flowchart needs three nodes and two edges; the infographic families carry their own lists."""
    if not isinstance(spec, dict):
        return False
    if spec.get("labels") or spec.get("nodes") or spec.get("phases") or spec.get("lanes") or spec.get("layers"):
        return True
    if str(spec.get("kind") or "") == "flowchart":
        return len([n for n in (spec.get("nodes") or []) if n]) >= 3 and len([e for e in (spec.get("edges") or []) if e]) >= 2
    if str(spec.get("kind") or "").lower() in INFO_KINDS:
        if any(spec.get(k) for k in ("steps", "stats", "segments", "bars", "items", "stages", "bands", "rings", "groups")):
            return True
        if spec.get("left") and spec.get("right"):
            return True
        return bool(spec.get("sources") and spec.get("views"))
    return False


@router.post("/diagram")
def diagram(body: dict):
    import nxt_diagram_render as ndr
    spec = body.get("spec") if isinstance(body.get("spec"), dict) else None
    if not _has_content(spec):
        raise HTTPException(400, "spec content required")
    try:
        png = ndr.render_diagram_png(spec, _pal(body))
    except Exception as e:                      # native or nothing: never a picture from an image model
        raise HTTPException(500, f"the diagram could not be drawn: {str(e)[:200]}")
    if not png:
        return {"dataUri": ""}
    return {"dataUri": "data:image/png;base64," + base64.b64encode(png).decode()}


def _pptx_from(stages, name):
    from gold_pptx_export import html_list_to_editable_pptx
    out = os.path.join(tempfile.mkdtemp(prefix="ia-pptx-"), name)
    html_list_to_editable_pptx(stages, out, "")
    with open(out, "rb") as fh:
        return fh.read()


@router.post("/diagram-pptx")
def diagram_pptx(body: dict):
    import nxt_diagram_render as ndr
    items = [it for it in body.get("items") or [] if isinstance(it, dict) and (
        _has_content(it.get("spec")) or (isinstance(it.get("html"), str) and 'id="stage"' in it["html"]))]
    if not items or len(items) > 40:
        raise HTTPException(400, "one to forty diagrams or #stage pages")
    brand = norm_brand(body.get("brand"))
    pal = _pal(body)
    try:
        stages = [it["html"] if isinstance(it.get("html"), str) else ndr.diagram_stage_html(it["spec"], pal, brand) for it in items]
        data = _pptx_from(stages, "diagram.pptx")
    except Exception as e:
        raise HTTPException(500, f"the PowerPoint file could not be made: {str(e)[:200]}")
    return Response(data, media_type=PPTX)


@router.post("/stages-pptx")
def stages_pptx(body: dict):
    stages = body.get("slides")
    if not isinstance(stages, list) or not stages or not all(isinstance(s, str) and s.strip() for s in stages):
        raise HTTPException(400, "slides must be a list of #stage pages")
    try:
        data = _pptx_from(stages, "slides.pptx")
    except Exception as e:
        raise HTTPException(500, f"the PowerPoint file could not be made: {str(e)[:200]}")
    return Response(data, media_type=PPTX)
