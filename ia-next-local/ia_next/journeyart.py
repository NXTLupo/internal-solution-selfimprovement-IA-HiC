"""Pictures for a journey map's presentation (owner, 2 Dec 2026: "use some of the templates and layouts and illustration
pipeline from the #slides #deck deliverables", "make sure you USE visuals from the actual JOURNEYMAP", "it has to be
best of both worlds").

The journey's slides (slidepage.journey) keep every lane and every visual element of the map. This module adds the two
kinds of picture they show:
- line illustrations from the deck's own illustration pipeline (deckstudio.picture_request and draw_picture, the
  brand's strokes): one for the evidence chapter, one for each phase's chapter slide, one for the closing chapter;
- the journey map itself as the app draws it, in slide-shaped pieces cut between lines (the renderer's "flow" mode).

Everything is kept in the task's own folder (deck_art/), so it is drawn once. A journey map made from now on draws its
illustrations as a step of its own task. For a map made earlier, the first PowerPoint or PDF download draws them in the
background when nothing else is running, and the next download has them; a download never waits for the picture engine.
"""
import base64
import io
import json
import os
import re
import threading

import httpx

from . import config, deck as D, store

MAP_WIDTH = 2400                   # the whole map's picture on a slide, in pixels
_LOCK = threading.Lock()
_DRAWING = set()


def folder(t):
    return os.path.join(os.path.dirname(t.get("result_path") or ""), "deck_art")


def _journey(t):
    with io.open(os.path.join(os.path.dirname(t["result_path"]), "journey.json"), encoding="utf-8") as fh:
        return json.load(fh)


THEMES = 6                         # the themes a presentation shows, each with its own illustration


def top_themes(ctx):
    """The engagement's themes a journey's presentation shows: the ones the most passages carry, in that order."""
    ts = [x for x in (ctx or {}).get("themes") or [] if isinstance(x, dict) and str(x.get("name") or "").strip()]
    return sorted(ts, key=lambda x: -int(x.get("passages") or 0))[:THEMES]


def wanted(j, ctx=None):
    """[(key, the scene to draw)] for a journey: the evidence, each theme, each phase, the close."""
    c = lambda s: re.sub(r"\s*\[S\d+\]", "", " ".join(str(s or "").split())).strip()
    ph = [p for p in j.get("phases") or [] if isinstance(p, dict)]
    per = j.get("persona") if isinstance(j.get("persona"), dict) else {}
    out = []
    if per:                                        # the persona as a line illustration (2 Dec: no photograph in the deck)
        out.append(("persona", "one person, " + (c(per.get("portrait")) or c(per.get("who")) or "at a desk with a laptop and a notebook")))
    out.append(("evidence", "a research desk with open reports, marked-up articles, a laptop and a notebook"))
    for i, p in enumerate(ph):
        things = ", ".join(c(x) for x in (p.get("touchpoints") or [])[:3] if c(x))
        out.append((f"phase{i + 1}", c(p.get("name")) + (f", with {things}" if things else "")))
    for k, th in enumerate(top_themes(ctx), 1):      # (2 Dec, owner: "elegantly visualizing each theme")
        out.append((f"theme{k}", c(th.get("name")) + ": " + c(th.get("insight"))))
    out.append(("close", "a meeting table with a printed plan, sticky notes in rows and a few pens, ready for a team to decide"))
    return out


def held(t):
    """{key: path} for the pictures already drawn (a picture kept for "Put the earlier one back" is not one of them)."""
    d = folder(t)
    return {n.rsplit(".", 1)[0]: os.path.join(d, n) for n in (os.listdir(d) if os.path.isdir(d) else [])
            if n.endswith(".jpg") and not n.startswith("before_")}


def _prompts(t):
    try:
        with io.open(os.path.join(folder(t), "prompts.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _keep_prompts(t, d):
    os.makedirs(folder(t), exist_ok=True)
    with io.open(os.path.join(folder(t), "prompts.json"), "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=1, ensure_ascii=False)


LABELS = {"persona": "The persona", "evidence": "The evidence chapter", "close": "The closing chapter"}


def _label(key, j, ctx):
    if key.startswith("phase"):
        ph = [p for p in j.get("phases") or [] if isinstance(p, dict)]
        i = int(key[5:]) - 1
        return f"Phase {i + 1:02d}: " + " ".join(str(ph[i].get("name") or "").split()) if i < len(ph) else key
    if key.startswith("theme"):
        ts = top_themes(ctx)
        i = int(key[5:]) - 1
        return "Theme: " + " ".join(str(ts[i].get("name") or "").split()) if i < len(ts) else key
    return LABELS.get(key, key)


def _all(t):
    from . import exporter
    j = _journey(t)
    ctx = exporter.journey_context(t["engagement_id"])
    return j, ctx, wanted(j, ctx)


def _one(t, key, scene, ledger=None):
    """Draw one picture with the deck's illustration pipeline and keep it; the one it replaces stays for Undo."""
    from . import deckstudio as ds, providers
    if ledger is None and hasattr(providers, "Ledger"):
        ledger = providers.Ledger(5.0)
    brand = D.brand_id((t.get("brief") or {}).get("brand"))
    from . import worlds
    w = getattr(worlds._NOW, "world", None) or worlds.of(t.get("brief"), t.get("id") or "", t.get("engagement_id") or "")     # a style asked for this picture wins
    with D.use_brand(brand), worlds.use(w):
        png, _ = ds.draw_picture(ds.picture_request(scene), "1024x1280", ledger, empty=not ds.names_a_person(scene))
    path = os.path.join(folder(t), key + ".jpg")
    if os.path.isfile(path):
        os.replace(path, os.path.join(folder(t), "before_" + key + ".jpg"))
    _save(png, path)
    return path


def pictures(t):
    """The illustrations of a journey map's presentation, for the "Change a picture" panel: [{"slide", "title", "file",
    "prompt", "can_undo"}], as a deck lists its pictures (owner, 2 Dec: "the ability to regenerate all graphics later,
    just as they are able to in the deck")."""
    j, ctx, want = _all(t)
    have, said = held(t), _prompts(t)
    return [{"slide": n, "title": _label(k, j, ctx), "label": _label(k, j, ctx), "kind": "illustration", "defects": [],
             "file": (k + ".jpg") if k in have else "", "prompt": said.get(k) or scene,
             "can_undo": os.path.isfile(os.path.join(folder(t), "before_" + k + ".jpg"))} for n, (k, scene) in enumerate(want, 1)]


def regenerate(t, n, prompt=""):
    """Make picture n again, from `prompt` when given, else from the scene it was made from. The map's Scene row and
    the slides take the new picture on their next view or download."""
    j, ctx, want = _all(t)
    if not 1 <= n <= len(want):
        raise ValueError("there is no picture with that number")
    key, scene = want[n - 1]
    said = _prompts(t)
    ask = " ".join(str(prompt or "").split()) or said.get(key) or scene
    _one(t, key, ask)
    said["before_" + key], said[key] = said.get(key) or scene, ask
    _keep_prompts(t, said)
    refresh_page(t, force=True)
    return {"slide": n, "kind": "illustration", "prompt": ask, "file": key + ".jpg",
            "message": f"{_label(key, j, ctx)}: the picture was drawn again. The map and the next download use it."}


def restore(t, n):
    """Put back the picture n had before it was last made again."""
    j, ctx, want = _all(t)
    if not 1 <= n <= len(want):
        raise ValueError("there is no picture with that number")
    key, scene = want[n - 1]
    now, old = os.path.join(folder(t), key + ".jpg"), os.path.join(folder(t), "before_" + key + ".jpg")
    if not os.path.isfile(old):
        raise ValueError("there is no earlier picture to put back")
    os.replace(old, now)
    said = _prompts(t)
    said[key] = said.pop("before_" + key, None) or scene
    _keep_prompts(t, said)
    refresh_page(t, force=True)
    return {"slide": n, "kind": "illustration", "prompt": said[key], "file": key + ".jpg",
            "message": f"{_label(key, j, ctx)}: the earlier picture is back."}


def data(t):
    """{key: data URI} for the slides."""
    out = {}
    for k, p in held(t).items():
        try:
            with open(p, "rb") as fh:
                out[k] = "data:image/jpeg;base64," + base64.b64encode(fh.read()).decode("ascii")
        except OSError:
            pass
    return out


def _save(png, path, width=None):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(io.BytesIO(png)).convert("RGB")
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path, "JPEG", quality=88)


# (2 Dec, owner: '"The Whole Journey Map, as the app shows it" is slop writing. Just emphasize WHAT insights are being
# displayed on each slice of the journey') The map is cut by lane group, so each slide's title says what it shows.
SLICES = (("slice0", ("scene", "mindset")), ("slice1", ("actions",)), ("slice2", ("touch", "highs")), ("slice3", ("curve", "feel")),
          ("slice4", ("pains",)), ("slice5", ("voice",)), ("slice6", ("opps",)))
SLICE_TITLES = (("slice0", "What {who} is thinking in each phase"), ("slice1", "What {who} does in each phase"), ("slice2", "The touchpoints {who} meets, and what goes well"),
                ("slice3", "How each phase feels, and where the moments of truth fall"), ("slice4", "What hurts in each phase, and how badly"),
                ("slice5", "What people say in each phase"), ("slice6", "Where to act in each phase"))
MAP_CSS = ".hero,.who,.block,.masthead,.toolrow{display:none!important}.mapsec{margin-top:0!important}.page{padding-top:12px!important;padding-bottom:12px!important}"


def map_pages(t):
    """The journey map itself as the app draws it, one lane group to a picture, under the phase headers, made once:
    [path, ...]. [] when it cannot be made."""
    from . import exporter
    d = folder(t)
    have = [os.path.join(d, k + ".jpg") for k, _ in SLICES if os.path.isfile(os.path.join(d, k + ".jpg"))]
    if have:
        return have
    out = []
    try:
        page = exporter._read(os.path.join(os.path.dirname(t["result_path"]), "journey.html"))
        w = exporter.whole_width(page)
        for key, lanes in SLICES:
            if not any(f'data-lane="{x}"' in page for x in lanes):
                continue
            keep = "".join(f':not([data-lane="{x}"])' for x in lanes)
            css = (exporter.WHOLE_CSS + MAP_CSS + f".map [data-lane]{keep}{{display:none!important}}"
                   + ("" if "curve" in lanes else ".curvewrap{display:none!important}"))
            r = httpx.post(config.RENDER_URL.rstrip("/") + "/pages", timeout=600,
                           json={"html": page, "mode": "slides", "selector": ".mapsec .scroll", "css": css + ".scroll{border:0!important}",
                                 "width": w, "out_width": w, "want": ["png"]})          # the lanes alone, cut tight
            r.raise_for_status()
            path = os.path.join(d, key + ".jpg")
            _save(base64.b64decode(r.json()["pages"][0]), path, MAP_WIDTH)
            out.append(path)
    except (httpx.HTTPError, OSError, ValueError, KeyError, IndexError):
        pass
    return out


def draw(t, ledger=None, say=None):
    """Draw the illustrations this journey does not have yet, with the deck's illustration pipeline. Returns how many
    were drawn. A picture that fails is left out; the slides are whole without it."""
    from . import deckstudio as ds, providers
    brand = D.brand_id((t.get("brief") or {}).get("brand"))
    from . import worlds
    if not worlds.draws(worlds.of(t.get("brief"), t.get("id") or "", t.get("engagement_id") or "")):       # the "No picture" style
        return 0
    have = held(t)
    from . import exporter
    todo = [(k, scene) for k, scene in wanted(_journey(t), exporter.journey_context(t["engagement_id"])) if k not in have]
    if ledger is None and hasattr(providers, "Ledger"):
        ledger = providers.Ledger(5.0)
    made = 0
    said = _prompts(t)
    for n, (k, scene) in enumerate(todo, 1):
        if say:
            say(f"drawing picture {n} of {len(todo)}")
        try:
            _one(t, k, said.get(k) or scene, ledger)
            made += 1
        except providers.BudgetExceeded:
            raise
        except Exception as e:
            store.event("journey_art_error", {"task": t.get("id"), "picture": k, "error": f"{type(e).__name__}: {str(e)[:160]}"}, t.get("engagement_id"))
    return made


def ensure(t):
    """For a download: the map's picture now (a few seconds, once), and the illustrations in the background when some
    are missing and nothing else is running. Returns {"pictures", "wanted", "drawing"}."""
    with _LOCK:
        map_pages(t)
    try:
        from . import exporter
        want = len(wanted(_journey(t), exporter.journey_context(t["engagement_id"])))
    except (OSError, ValueError):
        want = 0
    have = len([k for k in held(t) if not k.startswith(("map", "slice"))])
    if have < want and t["id"] not in _DRAWING:
        try:
            from . import app as _app
            idle = not _app.busy().get("busy")
        except Exception:
            idle = False
        if idle:
            _DRAWING.add(t["id"])

            def run():
                try:
                    from . import localmedia
                    if localmedia.available(wait=localmedia.ENGINE_WAIT):
                        n = draw(t)
                        refresh_page(t)
                        store.event("journey_art_drawn", {"task": t["id"], "pictures": n}, t["engagement_id"])
                except Exception as e:
                    store.event("journey_art_error", {"task": t["id"], "error": f"{type(e).__name__}: {str(e)[:200]}"}, t["engagement_id"])
                finally:
                    _DRAWING.discard(t["id"])
            threading.Thread(target=run, daemon=True, name="journey-art").start()
    return {"pictures": have, "wanted": want, "drawing": t["id"] in _DRAWING}


def refresh_page(t, j=None, sources=None, brand=None, persona_image=None, force=False):
    """Write the journey's page again with its Scene row, once the phase illustrations exist. The map's words are the
    saved ones; only the pictures are new. True when the page was written."""
    from . import exporter, journeymap
    base = os.path.dirname(t["result_path"])
    art = data(t)
    if not any(k.startswith("phase") for k in art):
        return False
    old = exporter._read(t["result_path"])
    if 'data-lane="scene"' in old and not force:
        return False
    j = json.loads(json.dumps(j)) if j else _journey(t)
    if sources is None:
        sources = [{"id": k, "title": v} for k, v in exporter._source_titles(t["engagement_id"], base).items()]
    pics = exporter._photos(old)
    per = j.get("persona") if isinstance(j.get("persona"), dict) else {}
    if per and (persona_image or pics):
        per["image"] = persona_image or pics[0]
    doc = journeymap.page(j, sources, D.brand_id(brand or (t.get("brief") or {}).get("brand")), art=art)
    with io.open(t["result_path"], "w", encoding="utf-8", newline=chr(10)) as fh:
        fh.write(doc)
    for n in os.listdir(folder(t)):                     # the map's slide pieces are cut again from the new page
        if n.startswith(("map", "slice")) and n.endswith(".jpg"):
            os.remove(os.path.join(folder(t), n))
    return True
