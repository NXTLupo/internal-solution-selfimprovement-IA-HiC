"""The Looks gallery shows each deliverable as itself, drawn by the code a real run uses.

Owner, 3 Dec, on the gallery's journey map: "this is not a journey map it is a deck format of a journey map! Editing
the style of a journeymap should be done on the deliverable not the pptx form of that deliverable!"

Every deliverable whose own form is a page is drawn here by the renderer its run uses (journeymap.page, docpage's
document, persona, competitive and architecture pages, localstudy.render, illustrated.page, the research report page in
exporter, datatable.render_html, and the deck's own HTML, deckstudio.render_html), from one sample engagement kept in look_samples.json (a transit agency's first-time
riders, the subject the example pictures show), inside the theme, picture style and look being previewed. Those
renderers take the theme and the person's adjustments through deck.brand_kit, so the preview is what the run produces.
The prototype keeps its specimen in themepreview.py: a model writes each prototype's screen, so no code draws one.

`dress` adds two things to the page for the picker: a stage document (the infographic) is scaled to the frame, and in
edit mode a click picks the role of what was clicked (the page, panels, text, headings, the accent or pictures),
outlines every element in that role and tells the picker, as the specimen page does (themepreview).
"""
import base64
import copy
import functools
import json
import os

from . import config, materials, worlds

HERE = os.path.dirname(__file__)
PICTURE_DIRS = ("design_previews", "themes_proof", "worlds_proof")       # as app.design_picture reads them
# The example pictures each page carries, by the subject each shows (themepreview.SUBJECTS): the drawn pictures match.
SLOTS = {"journey": "per", "personas": "per", "infographic": "info,cover,per", "deck": "cover,info,per"}


@functools.lru_cache(maxsize=1)
def samples():
    with open(os.path.join(HERE, "look_samples.json"), encoding="utf-8") as fh:
        return json.load(fh)


def form(kind):
    """The page a deliverable id is drawn as, or "" when its own form is a specimen (a prototype)."""
    kind = str(kind or "")
    fixed = {"deck": "deck", "journey_map": "journey", "diagram": "infographic", "research_report": "report", "datatable": "datatable"}
    if kind in fixed:
        return fixed[kind]
    if kind.startswith("diagram:") and kind.split(":", 1)[1] in samples().get("diagrams", {}):
        return kind                                  # (3 Dec) an architecture map, org chart, blueprint or systems map
    if kind.startswith("artifact:"):
        from . import localartifact, localstudy
        k = kind.split(":", 1)[1]
        if k in localstudy.LABELS:
            return "study:" + k
        if k in localartifact.SHAPED:
            return localartifact.SHAPED[k][2]                       # personas, competitive, architecture: docpage's pages
        return "document"
    return ""


def picture(key, brand, theme, style, sample=None):
    """The drawn example picture for one subject as a data URI, the same file the specimen page would show; "" when
    none is drawn yet (the page then shows its own form without a picture, as a run without pictures does)."""
    p = picture_path(key, brand, theme, style, sample)
    if not p:
        return ""
    with open(p, "rb") as fh:
        return "data:image/png;base64," + base64.b64encode(fh.read()).decode()


def picture_path(key, brand, theme, style, sample=None):
    """The file of that picture (the deck's renderer reads its pictures from disk), or ""."""
    sample = sample or {}
    own = style == worlds.HALLMARK
    names = [sample[key]] if sample.get(key) else []
    if own and theme and theme != materials.BRAND:
        names.append(f"theme_{brand}_{theme}_{key}.png")
        if brand == materials.PURE:                    # Theme's own: the theme's picture drawn for NXT until its own is drawn
            names.append(f"theme_nxt_{theme}_{key}.png")
    base = "architect-line" if own else style
    names += [f"{brand}_{base}_{key}.png", f"nxt_{base}_{key}.png"]
    for n in names:
        for d in PICTURE_DIRS:
            p = os.path.join(config.DATA_DIR, d, os.path.basename(n))
            if os.path.isfile(p):
                return p
    return ""


def render(kind, brand="nxt", theme="", style="", look=None, sample=None):
    """The deliverable's own page, drawn from the sample engagement in the theme, picture style and look; "" for a
    deliverable shown by a specimen."""
    f = form(kind)
    if not f:
        return ""
    from . import artifacts, datatable, deck, deckstudio, docpage, exporter, illustrated, journeymap, localstudy
    brand, theme = deck.brand_id(brand), materials.chosen(theme) or materials.BRAND
    style = worlds.clean(style) or worlds.DEFAULT
    S = copy.deepcopy(samples())
    titles = {s["id"]: s["title"] for s in S["sources"]}
    pic = (lambda key: "") if style == worlds.NONE else (lambda key: picture(key, brand, theme, style, sample))
    label = artifacts.label(kind.split(":", 1)[1]).capitalize() if kind.startswith("artifact:") else ""
    with materials.use(theme, materials.clean_look(look or {})), worlds.use(style):
        if f == "journey":
            j = S["journey"]
            j["persona"]["image"] = pic("per")
            return journeymap.page(j, S["sources"], brand)
        if f == "document":
            return docpage.document(S["document"], label, brand, titles)
        if f in ("personas", "competitive", "architecture"):
            doc = S[f]
            if f == "personas":
                doc["personas"][0]["image"] = pic("per")
            return getattr(docpage, f)(doc, label, brand, titles)
        if f.startswith("study:"):
            k = f.split(":", 1)[1]
            return localstudy.render(k, S["study"][k], brand, titles)
        if f == "infographic":
            spec = S["infographic"]
            for g in spec["groups"]:
                for n in g["nodes"]:
                    n["image"] = pic(n.pop("picture", "")) if n.get("picture") else ""
            return illustrated.page(spec, brand)
        if f == "report":
            lines = S["report_md"].split("\n")
            title = lines[0].lstrip("# ").strip()
            cited = sorted({s["id"] for s in S["sources"] if f"[{s['id']}]" in S["report_md"]})
            return exporter._doc_page(title, "Research report", exporter.md_html("\n".join(lines[1:])), brand,
                                      [(c, titles[c]) for c in cited])
        if f == "deck":
            d = S["deck"]
            slides = deckstudio.normalize(d["slides"], S["sources"])
            want = {deckstudio.normalize([r], S["sources"])[0]["title"]: r.get("picture") for r in d["slides"]}
            if style != worlds.NONE:
                for s in slides:
                    if want.get(s["title"]):
                        s["photo"] = picture_path(want[s["title"]], brand, theme, style, sample)
            with deck.use_brand(brand):
                return deckstudio.render_html(d["title"], slides, S["sources"], d["kicker"])
        if f == "datatable":
            return datatable.render_html(dict(S["datatable"], brand=brand), "")
        if f.startswith("diagram:"):                 # drawn by the render container, in the theme's colours (hic.theme_palette)
            from . import diagram, studiokit
            sec = S["diagrams"][f.split(":", 1)[1]]
            spec = diagram.family_spec(sec)
            try:
                png = diagram.render(dict(spec, title=sec["heading"], takeaway=sec["takeaway"]), brand) if spec else None
            except Exception:                        # the render container is down: say so rather than show nothing
                png = None
            if not png:
                return ('<!doctype html><html><head><meta charset="utf-8"></head><body><p>The diagram renderer is not '
                        'running, so this example cannot be drawn. Start the render service of IA Next Local and reload.</p></body></html>')
            out = {"mode": "diagram", "brand": brand, "title": sec["heading"], "standfirst": "", "picture": "diagram.png",
                   "drawn_by": "hic", "sections": [dict(sec, spec=spec)],
                   "sources": studiokit.sources_used([it["evidence"] for it in sec["items"]])}
            return diagram.render_html(out, png, S["_about"] if isinstance(S.get("_about"), str) else "")
    return ""


def fitted_note(brand, theme, look):
    """What the picker says about colours moved so the text reads, as the run will draw them (deck's roles)."""
    from . import deck
    lk = materials.clean_look(look or {})
    if not any(lk.get(k) for k in ("panel", "ink", "head")):
        return ""
    with materials.use(materials.chosen(theme) or materials.BRAND, lk), deck.use_brand(brand):
        used = {"panel": deck.BAND, "ink": deck.INK, "head": deck.HEAD_INK}
    names = {"panel": "Panels", "ink": "Text", "head": "Headings"}
    moved = [f"{names[k]} shown as #{used[k].upper()}" for k in ("panel", "ink", "head")
             if lk.get(k) and used[k] and used[k].upper() != lk[k].lstrip("#").upper()]
    return f"{'; '.join(moved)}, so they stay readable." if moved else ""


EDIT_CSS = (".lk-edit,.lk-edit *{cursor:pointer}.lk-hov{outline:1px dashed #1E6FFF!important;outline-offset:2px}"
            ".lk-sel{outline:2px solid #1E6FFF!important;outline-offset:2px}")

# The page's own colour variables (deck.brand_kit) tell the roles apart: what has the page's paper behind it is the
# page, the ink colour behind it is a band drawn in ink (Text), the accent is the accent, any other fill is a panel.
EDIT_JS = r"""(() => {
const Q = new URLSearchParams(location.search), NOTE = __NOTE__;
const root = document.querySelector('.page') || document.getElementById('stage') || document.body;
const stage = document.getElementById('stage');
if (stage && stage.offsetWidth > innerWidth) document.body.style.zoom = String(innerWidth / stage.offsetWidth);
const Y = +Q.get('y') || 0;                                   // the place the person was editing, after a redraw
if (Y) { scrollTo(0, Y); addEventListener('load', () => scrollTo(0, Y)); }
if (parent !== window) parent.postMessage({type: 'look:fitted', note: NOTE}, '*');
if (!Q.get('edit')) return;
let SEL = Q.get('sel') || '';
const probe = (n) => { const i = document.createElement('i'); i.style.cssText = `display:none;color:var(${n})`; root.appendChild(i); const c = getComputedStyle(i).color; i.remove(); return c; };
const C = {paper: probe('--paper'), ink: probe('--ink'), accent: probe('--accent'), cool: probe('--cool')};
const clear = (c) => !c || c === 'transparent' || /rgba\(.*,\s*0\)$/.test(c);
const ownText = (el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
const onText = (el, x, y) => x == null || [...el.childNodes].some((n) => {
  if (n.nodeType !== 3 || !n.textContent.trim()) return false;
  const r = document.createRange(); r.selectNodeContents(n);
  return [...r.getClientRects()].some((b) => x >= b.left - 2 && x <= b.right + 2 && y >= b.top - 2 && y <= b.bottom + 2);
});
const HEADS = 'h1,h2,h3,h4', PICS = 'img,figure,picture';
const bgRole = (bg) => bg === C.accent ? 'accent' : bg === C.ink ? 'ink' : bg === C.paper ? 'page' : 'panel';
function roleOf(el, x, y) {
  if (el.closest(PICS)) return 'pictures';
  if (el.closest(HEADS)) return 'head';
  const cs = getComputedStyle(el);
  if (ownText(el) && onText(el, x, y)) return cs.color === C.accent || cs.color === C.cool ? 'accent' : 'ink';
  for (let n = el; n && n !== document.documentElement; n = n.parentElement) {
    const xs = getComputedStyle(n), bg = xs.backgroundColor;
    if (n === el && !el.textContent.trim() && (xs.borderTopColor === C.accent || xs.borderLeftColor === C.accent)) return 'accent';
    if (!clear(bg)) return bgRole(bg);
  }
  return 'page';
}
function mark(role) {
  document.querySelectorAll('.lk-sel').forEach((x) => x.classList.remove('lk-sel'));
  if (!role) return;
  if (role === 'page') { root.classList.add('lk-sel'); return; }
  root.querySelectorAll('*').forEach((el) => {
    if (el.closest('.lk-sel')) return;
    const bg = getComputedStyle(el).backgroundColor;
    const hit = role === 'pictures' ? el.matches(PICS) && !el.parentElement.closest(PICS)
      : role === 'head' ? el.matches(HEADS)
      : role === 'panel' ? !clear(bg) && bgRole(bg) === 'panel'
      : (ownText(el) || !clear(bg)) && !el.closest(HEADS) && roleOf(el) === role;
    if (hit) el.classList.add('lk-sel');
  });
}
document.documentElement.classList.add('lk-edit');
let hov = null;
document.addEventListener('mouseover', (e) => { if (hov) hov.classList.remove('lk-hov'); hov = e.target; if (hov && hov !== document.body) hov.classList.add('lk-hov'); });
document.addEventListener('click', (e) => {
  e.preventDefault(); e.stopPropagation();
  SEL = roleOf(e.target, e.clientX, e.clientY); mark(SEL);
  parent.postMessage({type: 'look:pick', role: SEL}, '*');
}, true);
addEventListener('message', (e) => { const m = e.data || {}; if (m.type === 'look:select') { SEL = m.role || ''; mark(SEL); } });
mark(SEL);
})();"""


def dress(page, note=""):
    """The page with the picker's fitting and click-to-change script (edit mode is switched on by the address)."""
    add = f"<style>{EDIT_CSS}</style><script>{EDIT_JS.replace('__NOTE__', json.dumps(note))}</script>"
    i = page.rfind("</body>")
    return page[:i] + add + page[i:] if i >= 0 else page + add
