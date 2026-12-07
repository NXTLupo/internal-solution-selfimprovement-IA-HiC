"""The product walkthrough: a deck that presents a product the way its own marketing site would.

(30 Nov, owner, over one afternoon: "pretend this deck is an Apple like product marketing website"; "The crops on the
screenshots are poor. The headlines are not compelling. The title page is weak"; "Add illustrations in the backgrounds
of each slide behind the screenshots that abstractly represent these values"; "The copy has to be high-impact and
support the business narrative, with accompanying technical details"; "a full feature table at the end"; "a technical
architecture slide".)

The copy and the pictures are approved material kept with the system guide (docs/system/screens/story.json and the
screenshots beside it), the way a brand keeps its messaging. This module lays that story out: a hero, a statement of
why the product exists, its values, one page per feature (a business headline, who does what, the technical detail,
the product's own screen with callouts, and a drawn scene behind it that stands for the value), the architecture, a
feature table and the next steps. Every slide is drawn twice from the same data: as a page and as native, editable
PowerPoint shapes. Colors come from the brand tokens in deck.py, never from a literal.
"""
import base64
import html as H
import math
import os
import shutil

from . import deck as D

SW, SH = 13.333, 7.5          # the slide, in inches
FIELD_W = 7.45                # the color field behind a feature's screen
REGION = (0.20, 0.36, 0.94, 0.93)     # where the product window sits in the field (left, top, right, bottom)


# ---- color ----------------------------------------------------------------------------------------------------------
def mix(a, b, t):
    """Color a moved a share t toward color b (hex without '#')."""
    a, b = a.lstrip("#"), b.lstrip("#")
    return "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02X}" for i in (0, 2, 4))


def mist():
    """The light field: the accent, mostly paper."""
    return mix(D.PAPER, D.ACCENT, 0.16)


def roles(field):
    """The colors a scene is drawn in on one field: f the field, a the strong mark, b the second, c the quiet one."""
    if field == "mist":
        return {"f": mist(), "a": D.TEAL, "b": D.ACCENT, "c": mix(mist(), D.TEAL, 0.14)}
    if field == "accent":
        return {"f": D.ACCENT, "a": D.RAIL, "b": D.PAPER, "c": mix(D.ACCENT, D.RAIL, 0.16)}
    if field == "teal":
        return {"f": D.TEAL, "a": D.ACCENT, "b": D.PAPER, "c": mix(D.TEAL, D.PAPER, 0.14)}
    if field == "paper":
        return {"f": D.PAPER, "a": D.RAIL, "b": D.ACCENT, "c": mix(D.PAPER, D.RAIL, 0.10)}
    return {"f": D.RAIL, "a": D.ACCENT, "b": D.PAPER, "c": mix(D.RAIL, D.PAPER, 0.16)}


def dark_field(field):
    return field in ("rail", "teal")


# ---- scenes ---------------------------------------------------------------------------------------------------------
# A scene is a short list of shapes in a unit square (x right, y down). The product window covers the lower right, so a
# scene lives along the top and the left and passes behind the window. Shapes: ("c", cx, cy, r, role) a disc;
# ("o", cx, cy, r, role, w) a ring; ("r", x, y, w, h, role) a block; ("l", x1, y1, x2, y2, role, w) a line;
# ("p", [(x, y), ...], role) a filled outline. Widths are in hundredths of the field.
def _stars(spots, role="b"):
    return [("c", x, y, r, role) for x, y, r in spots]


def _scene_house():
    # the product inside your own walls: a house around the window, a lock on it, and the cloud outside struck through
    s = [("p", [(.5, .03), (.97, .27), (.97, 1.0), (.03, 1.0), (.03, .27)], "c"), ("r", .76, .08, .07, .13, "c"),
         ("r", .455, .2, .09, .075, "a"), ("o", .5, .2, .032, "a", .9), ("r", .492, .225, .016, .03, "f"),
         ("c", .1, .1, .035, "b"), ("c", .145, .085, .045, "b"), ("c", .19, .1, .035, "b"), ("r", .1, .1, .09, .035, "b"),
         ("l", .06, .16, .23, .03, "a", .8)]
    return s + [("c", .09, .46 + .1 * k, .012, "b") for k in range(5)]


def _scene_steps():
    # two runs of the same steps arriving at the same end, beside a ruler
    s = []
    for y, role in ((.1, "a"), (.22, "b")):
        s.append(("l", .06, y, .86, y, role, .5))
        s += [("c", .06 + .2 * k, y, .022, role) for k in range(5)]
        s.append(("r", .9, y - .03, .06, .06, role))
    s.append(("l", .09, .36, .09, .95, "b", .5))
    s += [("l", .09, .38 + .057 * k, .16 if k % 3 == 0 else .13, .38 + .057 * k, "b", .4) for k in range(11)]
    return s + [("c", .09, .608, .022, "a")]


def _scene_target():
    # one industry picked out of a skyline of many
    s = [("l", .03, .31, .97, .31, "b", .5)]
    for x, w, h in ((.05, .07, .13), (.13, .05, .2), (.2, .09, .1), (.33, .06, .24), (.55, .06, .19), (.63, .09, .11),
                    (.74, .05, .22), (.81, .08, .14), (.9, .06, .09)):
        s.append(("r", x, .31 - h, w, h, "c"))
    s.append(("p", [(.2, .21), (.23, .17), (.23, .21), (.26, .17), (.26, .21), (.29, .17), (.29, .21)], "c"))
    s += [("r", .42, .16, .1, .15, "b"), ("r", .46, .2, .02, .07, "f"), ("r", .435, .225, .07, .02, "f"),
          ("o", .47, .235, .11, "a", .9), ("o", .47, .235, .065, "a", .6),
          ("l", .47, .08, .47, .15, "a", .6), ("l", .31, .235, .39, .235, "a", .6), ("l", .55, .235, .63, .235, "a", .6)]
    s += [("c", .09, .45 + .09 * k, .018, "a" if k == 2 else "c") for k in range(6)]
    return s


def _scene_depth():
    # a line dropped from the surface through layer after layer, with the find at the bottom
    s = [("r", 0, .2, 1, .2, "c"), ("r", 0, .6, 1, .2, "c"), ("l", 0, .085, 1, .085, "b", .5),
         ("p", [(.08, .085), (.2, .085), (.17, .12), (.11, .12)], "a"), ("l", .14, .085, .14, .03, "a", .5),
         ("p", [(.14, .03), (.19, .05), (.14, .07)], "a"), ("l", .14, .12, .14, .9, "a", .5)]
    s += [("l", .14, y, .19, y, "b", .4) for y in (.2, .4, .6, .8)]
    s += [("c", .14, .9, .028, "a"), ("o", .14, .9, .05, "a", .4)]
    return s + [("r", .32, .145, .06, .012, "b"), ("r", .5, .12, .08, .012, "b"), ("r", .72, .15, .05, .012, "b"),
                ("r", .86, .27, .07, .012, "b"), ("r", .4, .29, .05, .012, "b")]


def _scene_constellation():
    # patterns found among many points
    s = _stars([(.4, .05, .008), (.5, .24, .01), (.46, .14, .007), (.9, .28, .009), (.97, .12, .008), (.36, .27, .008),
                (.03, .3, .009), (.17, .4, .008), (.04, .64, .008), (.16, .72, .009), (.1, .96, .008), (.55, .04, .007)])
    for pts, links in (([(.07, .08), (.16, .16), (.27, .07), (.3, .2)], [(0, 1), (1, 2), (1, 3)]),
                       ([(.6, .1), (.7, .2), (.82, .08), (.93, .2)], [(0, 1), (1, 2), (2, 3)]),
                       ([(.06, .5), (.13, .6), (.07, .78), (.15, .88)], [(0, 1), (1, 2), (2, 3)])):
        s += [("l", pts[i][0], pts[i][1], pts[j][0], pts[j][1], "a", .4) for i, j in links]
        s += [("c", x, y, .017, "a") for x, y in pts]
    return s + [("o", .18, .13, .17, "c", .5), ("o", .77, .14, .2, "c", .5)]


def _scene_shelves():
    # a shelf that keeps filling
    s = [("l", .03, .31, .97, .31, "b", .7)]
    x = .05
    for i, (w, h) in enumerate(((.035, .2), (.045, .16), (.03, .22), (.05, .18), (.04, .13), (.035, .21), (.05, .15),
                                (.04, .23), (.03, .17), (.045, .2), (.04, .12), (.05, .19), (.035, .22), (.045, .14),
                                (.04, .2), (.03, .16), (.05, .21), (.04, .18))):
        s.append(("r", x, .31 - h, w, h, "a" if i in (3, 12) else "b" if i % 3 == 0 else "c"))
        x += w + .008
    for k in range(7):
        s.append(("r", .04 + (.012 if k % 2 else 0), .9 - .06 * k, .13, .045, "a" if k == 6 else "b" if k % 2 else "c"))
    return s


def _scene_person():
    # a person, with what the system keeps about them in orbit
    s = [("o", .3, .2, .16, "c", .5), ("o", .3, .2, .27, "c", .5),
         ("c", .13, .11, .06, "a"), ("p", [(.03, .31), (.06, .21), (.2, .21), (.23, .31)], "a")]
    for x, y, role in ((.36, .07, "b"), (.53, .2, "b"), (.7, .06, "b"), (.86, .2, "a"), (.05, .52, "b"), (.08, .74, "b")):
        s += [("r", x, y, .1, .065, role), ("r", x + .015, y + .016, .05, .008, "f"), ("r", x + .015, y + .036, .07, .008, "f")]
    return s


def _scene_improve():
    # measured results that rise, inside a loop that repeats
    s = [("l", .05, .31, .62, .31, "b", .5)]
    hs = (.05, .08, .12, .17, .24)
    for k, h in enumerate(hs):
        s.append(("r", .07 + .1 * k, .31 - h, .06, h, "a" if k == 4 else "c"))
    s += [("l", .1 + .1 * k, .31 - hs[k] - .02, .2 + .1 * k, .31 - hs[k + 1] - .02, "b", .4) for k in range(4)]
    s += [("o", .82, .17, .12, "a", 1.1), ("p", [(.9, .15), (.98, .15), (.94, .22)], "a"),
          ("l", .77, .17, .81, .21, "a", .9), ("l", .81, .21, .88, .12, "a", .9),
          ("o", .09, .5, .04, "c", .5), ("o", .09, .66, .05, "c", .5), ("o", .09, .84, .06, "b", .5)]
    return s


def _scene_night():
    # work done overnight: a moon, a sky, and the sun coming up on finished pages
    s = [("c", .14, .14, .09, "a"), ("c", .18, .11, .075, "f")]
    s += _stars([(.34, .06, .009), (.45, .2, .012), (.52, .08, .008), (.7, .16, .01), (.8, .05, .009), (.92, .22, .012),
                 (.88, .1, .007), (.3, .27, .008), (.04, .34, .009), (.16, .44, .008), (.06, .58, .01), (.62, .28, .007)])
    s += [("l", .6, .07, .6, .15, "a", .5), ("l", .56, .11, .64, .11, "a", .5),
          ("c", .1, .84, .06, "b"), ("l", .1, .74, .1, .7, "b", .5), ("l", .19, .84, .23, .84, "b", .5),
          ("l", .17, .77, .2, .74, "b", .5), ("l", .03, .77, 0, .74, "b", .5), ("l", 0, .93, .23, .93, "b", .5)]
    return s


def _scene_fan():
    # one body of evidence fanning out into a slide, a document, a table and a map
    s = [("l", .09, .12, .3, .12, "c", .5), ("l", .09, .12, .53, .1, "c", .5), ("l", .09, .12, .72, .12, "c", .5),
         ("l", .09, .12, .09, .9, "c", .5), ("c", .09, .12, .055, "a"), ("o", .09, .12, .085, "a", .5),
         ("r", .3, .07, .16, .1, "b"), ("r", .32, .09, .07, .012, "f"), ("r", .32, .12, .1, .008, "f"),
         ("r", .53, .04, .09, .14, "b"), ("r", .545, .07, .06, .008, "f"), ("r", .545, .095, .06, .008, "f"),
         ("r", .545, .12, .04, .008, "f")]
    s += [("r", .72 + .045 * i, .06 + .045 * j, .035, .035, "a" if (i, j) == (1, 1) else "b") for i in range(3) for j in range(3)]
    s += [("l", .93, .1, .96, .18, "b", .4), ("l", .96, .18, .92, .26, "b", .4), ("c", .93, .1, .014, "b"),
          ("c", .96, .18, .014, "b"), ("c", .92, .26, .016, "a"),
          ("c", .09, .45, .02, "b"), ("c", .09, .65, .02, "b"), ("c", .09, .85, .022, "a")]
    return s


def _scene_formats():
    # the same material as sound, as moving picture and as cards
    hs = (.04, .09, .15, .07, .2, .12, .05, .17, .24, .1, .06, .16, .09, .19, .07, .13, .05, .1, .04, .08, .03)
    s = [("r", .05 + .043 * k, .17 - h / 2, .02, h, "a" if k % 4 == 0 else "b") for k, h in enumerate(hs)]
    s += [("c", .1, .52, .065, "a"), ("p", [(.08, .48), (.08, .56), (.14, .52)], "f"),
          ("r", .04, .72, .13, .09, "c"), ("r", .055, .745, .13, .09, "b"), ("r", .07, .77, .13, .09, "a")]
    return s


def _scene_augment():
    # a person and a machine, joined: the person in front, the network behind, one lens over both
    s = [("o", .42, .3, .3, "a", 1.2), ("c", .2, .2, .08, "b"), ("p", [(.06, .46), (.1, .31), (.3, .31), (.34, .46)], "b")]
    pts = [(.62, .1), (.78, .18), (.9, .08), (.7, .3), (.88, .32)]
    s += [("l", pts[i][0], pts[i][1], pts[j][0], pts[j][1], "a", .4) for i, j in ((0, 1), (1, 2), (1, 3), (1, 4), (3, 4))]
    s += [("l", .28, .2, .62, .1, "a", .4)] + [("c", x, y, .02, "a") for x, y in pts]
    return s + [("c", .07, .62 + .1 * k, .012, "c") for k in range(4)]


SCENES = {"house": _scene_house, "steps": _scene_steps, "target": _scene_target, "depth": _scene_depth,
          "constellation": _scene_constellation, "shelves": _scene_shelves, "person": _scene_person,
          "improve": _scene_improve, "night": _scene_night, "fan": _scene_fan, "formats": _scene_formats,
          "augment": _scene_augment}


def scene(name):
    return SCENES.get(name, _scene_augment)()


def scene_svg(name, field, cls="sc-art"):
    r = roles(field)
    out = []
    for p in scene(name):
        k = p[0]
        if k == "c":
            out.append(f'<circle cx="{p[1] * 100:g}" cy="{p[2] * 100:g}" r="{p[3] * 100:g}" fill="#{r[p[4]]}"/>')
        elif k == "o":
            out.append(f'<circle cx="{p[1] * 100:g}" cy="{p[2] * 100:g}" r="{p[3] * 100:g}" fill="none" stroke="#{r[p[4]]}" stroke-width="{p[5]:g}"/>')
        elif k == "r":
            out.append(f'<rect x="{p[1] * 100:g}" y="{p[2] * 100:g}" width="{p[3] * 100:g}" height="{p[4] * 100:g}" fill="#{r[p[5]]}"/>')
        elif k == "l":
            out.append(f'<line x1="{p[1] * 100:g}" y1="{p[2] * 100:g}" x2="{p[3] * 100:g}" y2="{p[4] * 100:g}" stroke="#{r[p[5]]}" stroke-width="{p[6]:g}"/>')
        elif k == "p":
            pts = " ".join(f"{x * 100:g},{y * 100:g}" for x, y in p[1])
            out.append(f'<polygon points="{pts}" fill="#{r[p[2]]}"/>')
    return f'<svg class="{cls}" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">{"".join(out)}</svg>'


def scene_pptx(slide, name, field, x0, y0, w, h):
    """The same scene as native shapes inside the box (x0, y0, w, h), in inches."""
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Emu, Inches, Pt
    r = roles(field)
    u = min(w, h)

    def solid(shape, color):
        shape.name = "Illustration"
        shape.fill.solid()
        shape.fill.fore_color.rgb = D._rgb(color)
        shape.line.fill.background()
        shape.shadow.inherit = False
        return shape

    for p in scene(name):
        k = p[0]
        if k == "c":
            solid(slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x0 + p[1] * w - p[3] * u), Inches(y0 + p[2] * h - p[3] * u),
                                         Inches(2 * p[3] * u), Inches(2 * p[3] * u)), r[p[4]])
        elif k == "o":
            sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x0 + p[1] * w - p[3] * u), Inches(y0 + p[2] * h - p[3] * u),
                                        Inches(2 * p[3] * u), Inches(2 * p[3] * u))
            sh.name = "Illustration"
            sh.fill.background()
            sh.line.color.rgb = D._rgb(r[p[4]])
            sh.line.width = Pt(max(0.75, p[5] * u * 0.72))
            sh.shadow.inherit = False
        elif k == "r":
            solid(slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x0 + p[1] * w), Inches(y0 + p[2] * h),
                                         Inches(max(0.01, p[3] * w)), Inches(max(0.01, p[4] * h))), r[p[5]])
        elif k == "l":
            ax, ay, bx, by = x0 + p[1] * w, y0 + p[2] * h, x0 + p[3] * w, y0 + p[4] * h
            length, thick = math.hypot(bx - ax, by - ay), max(0.012, p[6] * u / 100)
            sh = solid(slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches((ax + bx) / 2 - length / 2), Inches((ay + by) / 2 - thick / 2),
                                              Inches(length), Inches(thick)), r[p[5]])
            sh.rotation = math.degrees(math.atan2(by - ay, bx - ax))
        elif k == "p":
            pts = [(int(Inches(x0 + x * w)), int(Inches(y0 + y * h))) for x, y in p[1]]
            fb = slide.shapes.build_freeform(pts[0][0], pts[0][1], scale=1.0)
            fb.add_line_segments(pts[1:], close=True)
            solid(fb.convert_to_shape(), r[p[2]])


# ---- illustrations ------------------------------------------------------------------------------------------------
# (30 Nov, owner, on the drawn scenes: "a little too abstract and geometric. They look childish. I want more
# sophistication", with a board of editorial illustration; then, on a first set of people at laptops: "can we be more
# inventive than these". The picture is one visual idea at surreal scale, in print texture and pattern.) The scene behind a
# product shot is an illustration made by the local picture engine in that style, in the brand's own colors. The drawn
# scenes above stay as the fallback when no illustration exists, and as the small marks on the values slide.
def art_style():
    """The style every illustration is asked for, with the brand's colors by token."""
    warm = getattr(D, "WARN", "")              # the brand's warm token (NXT: rust), used sparingly
    return ("Bold conceptual editorial poster illustration, the kind commissioned for a newspaper opinion section: one clear "
            "visual idea, surreal scale, flat hand-cut shapes, exaggerated proportions with long limbs and small heads, areas "
            "filled with dot and stripe patterns, risograph print grain and slight misregistration, asymmetric composition with "
            f"confident negative space. Strict limited palette: #{D.TEAL}, #{D.ACCENT}, #{D.RAIL}, white"
            + (f", and small accents of #{warm}" if warm else "") + f", on a plain pale background #{mist()} that fills the frame "
            "edge to edge. Inventive, witty and grown-up. No text anywhere: no words, letters, numbers, digits, labels, brand "
            "marks or logos. No gradients, no 3D, no photorealism, no stock-illustration office scene, not childish.")


def art_ground(path):
    """The illustration's own background color (its corner), so the field around it matches exactly."""
    from PIL import Image
    with Image.open(path) as im:
        r, g, b = im.convert("RGB").getpixel((3, 3))
    return f"{r:02X}{g:02X}{b:02X}"


def keep_art(src, dst):
    """Copy an illustration beside the deck as a JPEG. Returns {"art", "art_image", "art_bg"}, or {} when it is missing."""
    from PIL import Image
    if not src or not os.path.isfile(src):
        return {}
    with Image.open(src) as im:
        im.convert("RGB").save(dst, "JPEG", quality=88)
    return {"art": dst, "art_image": os.path.basename(dst), "art_bg": art_ground(dst)}


def has_art(s):
    return bool(s.get("art")) and os.path.isfile(str(s["art"]))


def make_art(slides, outdir, ledger, limit=8):
    """Illustrations for an ordinary deck laid out in this style: one for each slide that asked for one, up to the
    limit, from the slide's own subject. A slide whose illustration fails keeps its drawn scene. Returns how many."""
    from . import config, providers
    made = 0
    was = enter(slides)
    try:
        style = art_style()
        for i, s in enumerate(slides):
            if made >= limit or not s.get("art_prompt") or s.get("photo"):
                continue
            try:
                png, _ = providers.openai_image(config.SEATS["image"]["primary"], f"{str(s['art_prompt']).strip()} {style}", ledger, size="1024x1024")
            except providers.BudgetExceeded:
                raise
            except Exception as e:
                s["image_error"] = str(e)[:160]
                continue
            raw = os.path.join(outdir, f"art_{i + 1}.png")
            with open(raw, "wb") as fh:
                fh.write(png)
            s.update(keep_art(raw, os.path.join(outdir, f"art_{i + 1}.jpg")))
            os.remove(raw)
            made += 1
    finally:
        leave(was)
    return made


def _art_img(s):
    with open(s["art"], "rb") as fh:
        return f'<img class="sc-artimg" alt="" src="data:image/jpeg;base64,{base64.b64encode(fh.read()).decode()}">'


def _field_html(s, field, scene_name):
    """The field's color and what is drawn on it: the illustration when there is one, else the drawn scene."""
    if has_art(s):
        return s.get("art_bg") or roles(field)["f"], _art_img(s)
    return roles(field)["f"], scene_svg(scene_name, field)


def _field_pptx(slide, s, fx, field, w=FIELD_W):
    from pptx.util import Inches
    if has_art(s):
        _block(slide, fx, 0, w, SH, s.get("art_bg") or roles(field)["f"], "Field")
        pic = slide.shapes.add_picture(s["art"], Inches(fx + 0.12), Inches(0.12), Inches(w * 0.66))
        pic.name = "Photo"
        return
    if field != "none":
        _block(slide, fx, 0, w, SH, roles(field)["f"], "Field")
    scene_pptx(slide, s.get("scene", ""), "rail" if field == "none" else field, fx, 0, w, SH)


# ---- the story ------------------------------------------------------------------------------------------------------
FIELDS = ("rail", "mist", "teal")
TOKENS = {"cyan": "CYAN", "teal": "TEAL", "accent": "ACCENT", "rail": "RAIL"}


def enter(slides, story=None):
    """(30 Nov, owner: "I'm over the chartreuse! It's old looking") A walkthrough is drawn with the accent its story
    names, a token of the same brand (cyan by default), for every slide of the deck: the tables and the mark too.
    Returns what to hand to leave(), or None when the deck is not a walkthrough."""
    if not any(s.get("showcase") for s in slides):
        return None
    # which token is the accent, per brand: NXT moves off chartreuse to cyan; a brand whose accent is its identity keeps it
    brand = next((k for k, v in D.BRAND_NAMES.items() if v == D.BRAND_NAME), "nxt")
    name = next((s.get("accent") for s in slides if s.get("accent")), None) or ("cyan" if brand in ("", "nxt") else "accent")
    was = (D.ACCENT, D.ON_ACCENT)
    D.ACCENT = getattr(D, TOKENS.get(name, "CYAN"), D.CYAN)
    D.ON_ACCENT = D.RAIL
    return was


def leave(was):
    if was:
        D.ACCENT, D.ON_ACCENT = was


def apply(slides, got, outdir):
    """The walkthrough's slides, built from the approved story. `slides` is what the composer wrote: its notes and
    cited sources are kept where a slide of the same order exists, and its pages of sources stay at the end."""
    from . import deckstudio
    story, sdir = got["story"], got["dir"]
    base = dict(deckstudio._SLIDE_DEFAULTS)
    written = [s for s in slides if s["layout"] not in ("cover", "closing", "table") and not s.get("sources_list")]
    keep_sources = [s for s in slides if s.get("sources_list")]
    cover_cites = next((s.get("cites") or [] for s in slides if s["layout"] == "cover"), [])
    out, n = [], 0

    def new(**kw):
        s = dict(base)
        s.update(cards=[], layers=[], steps=[], points=[], cites=[], table={"columns": [], "rows": []},
                 arch={"sources": [], "layer": {"name": "", "items": []}, "views": []}, image_prompt="", showcase=True)
        s.update(kw)
        return s

    def art(scene_name, i):
        return keep_art(os.path.join(sdir, "art", f"{scene_name}.png"), os.path.join(outdir, f"art_{i}.jpg"))

    def shot(name, i):
        src = os.path.join(sdir, os.path.basename(str(name or "")))
        if not os.path.isfile(src):
            return {}
        dst = os.path.join(outdir, f"screen_{i}.png")
        shutil.copyfile(src, dst)
        return {"photo": dst, "image": os.path.basename(dst), "screen": True}

    c = story["cover"]
    out.append(new(layout="cover", show="hero", kicker=c["label"], title=c["headline"], subtitle=c["sub"], scene=c.get("scene", "augment"),
                   callouts=list(c.get("callouts") or [])[:2], values=[v["name"] for v in story["values"]["items"]],
                   cites=list(cover_cites), notes=c["sub"], **shot(c.get("screen"), 1), **art(c.get("scene", "augment"), 1)))
    m = story["manifesto"]
    out.append(new(layout="statement", show="manifesto", kicker=m["label"], title=m["headline"], subtitle=m["sub"], notes=m["sub"]))
    v = story["values"]
    out.append(new(layout="cards", show="values", kicker=v["label"], title=v["headline"],
                   cards=[{"heading": x["name"], "body": x["line"]} for x in v["items"]], scenes=[x.get("scene", "") for x in v["items"]],
                   notes=" ".join(f"{x['name']}: {x['line']}" for x in v["items"])))
    for i, f in enumerate(story["features"]):
        like = written[i] if i < len(written) else {}
        n += 1
        out.append(new(layout="statement", show="feature", kicker=f["value"], title=f["headline"], subtitle=f["lead"],
                       points=[f"You: {f['you']}", f"IA: {f['ia']}", f"Under the hood: {f['tech']}"],
                       you=f["you"], ia=f["ia"], tech=f["tech"], callouts=list(f.get("callouts") or [])[:2],
                       scene=f.get("scene", ""), field=f.get("field") or FIELDS[i % 3], flip=bool(i % 2),
                       cites=list(like.get("cites") or []), notes=f"{f['lead']} {f['tech']}", **shot(f.get("screen"), len(out) + 1),
                       **art(f.get("scene", ""), len(out) + 1)))
    out.append(new(layout="statement", show="arch", kicker="ARCHITECTURE", title="Everything inside the line runs on your computer",
                   subtitle="One app, local engines and your own data on one machine. A guard in the code refuses any paid model host.",
                   arch_cols=ARCH, notes="The architecture of IA Next Local: the page, the app, the local engines and your data, all on one computer."))
    t = story["table"]
    rows = [f["table"] for f in story["features"] if f.get("table")]
    for k in range(0, len(rows), 6):
        out.append(new(layout="table", kicker=t["label"], title=t["headline"] + (", continued" if k else ""),
                       subtitle="Each row is one feature of IA Next Local.",        # no empty line under the title (scorecard: no_empty_blocks)
                       table={"columns": list(t["columns"]), "rows": [list(r) for r in rows[k:k + 6]]},
                       notes="The features of IA Next Local, what each one gives the customer and how it works."))
    z = story["close"]
    out.append(new(layout="closing", show="steps", kicker=z["label"], title=z["headline"], subtitle=z.get("line", ""),
                   steps=[{"title": x["name"], "body": x["line"]} for x in z["steps"]],
                   notes=" ".join(f"{x['name']}: {x['line']}" for x in z["steps"])))
    return out + keep_sources, n


ARCH = [
    {"name": "You", "items": ["The page in your browser", "Your files and questions"], "arrow": "requests"},
    {"name": "The app (Docker)", "items": ["Agent and code routes", "Plan cards and tasks", "Studio specialists", "Verifier and scorecard"],
     "arrow": "model calls"},
    {"name": "Local engines", "items": ["Ollama: Qwen language models", "Embedding model", "Picture, speech and video", "Page renderer and search"],
     "arrow": "reads and writes"},
    {"name": "Your data", "items": ["Task store (SQLite)", "The Library and its passages", "Memory notebook", "Files and results"], "arrow": ""},
]


# ---- the page -------------------------------------------------------------------------------------------------------
CSS = """
.slide:has(.sc),.slide.sc-norail{border-left:0}
.sc{position:absolute;inset:0;font-family:"@BODY",sans-serif;color:#@INK}
.sc h2{font:700 3.5cqw/1.04 "@DISPLAY",sans-serif;color:#@RAIL;margin:1.3cqw 0 0;text-wrap:balance;letter-spacing:0}
.sc-feat{display:grid;grid-template-columns:44% 56%} .sc-feat.flip{grid-template-columns:56% 44%} .sc-feat.flip .sc-field{order:-1}
.sc-field{position:relative;overflow:hidden;min-width:0} .sc-art{position:absolute;inset:0;width:100%;height:100%}
.sc-artimg{position:absolute;left:1.5%;top:1.5%;width:66%;height:auto;display:block;max-width:none}
.sc-winwrap{position:absolute;left:20%;right:6%;top:36%;bottom:7%;display:flex;align-items:center;justify-content:center}
.sc-winbox{position:relative;display:flex}
.sc-win{display:flex;flex-direction:column;border-radius:.6cqw;overflow:hidden;box-shadow:0 2cqw 4.6cqw rgba(0,0,0,.38),0 0 0 1px rgba(0,0,0,.12);background:#fff}
.sc-bar{display:flex;gap:.4cqw;padding:.5cqw .75cqw;background:#@RAIL} .sc-bar i{width:.5cqw;height:.5cqw;border-radius:50%;background:#fff;display:block}
.sc-bar.light{background:#F1F2EC} .sc-bar.light i{background:#C9CCC2} .sc-bar.light i:first-child{background:#@ACCENT}
.sc-win img{display:block;max-width:40cqw;max-height:29.5cqw;width:auto;height:auto}
.sc-chip{position:absolute;background:#fff;color:#@RAIL;font:700 1.02cqw/1 "@BODY",sans-serif;padding:.8cqw 1.1cqw;border-radius:.5cqw;box-shadow:0 .9cqw 2.2cqw rgba(0,0,0,.28);display:flex;gap:.6cqw;align-items:center;white-space:nowrap}
.sc-chip::before{content:"";width:.7cqw;height:.7cqw;border-radius:50%;background:#@ACCENT;flex:none}
.sc-chip.c1{top:-1.9cqw;left:-3.6cqw} .sc-chip.c2{bottom:2.4cqw;right:-2.4cqw}
.sc-text{display:flex;flex-direction:column;justify-content:center;padding:0 4.2cqw 0 6cqw;min-width:0} .sc-feat.flip .sc-text{padding:0 6cqw 0 4.2cqw}
.sc-pill{align-self:flex-start;background:#@RAIL;color:#fff;font:600 .8cqw/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.16em;padding:.55cqw .85cqw;border-radius:.3cqw}
.sc-pill.on{background:#@ACCENT;color:#@ONACCENT}
.sc-lead{font-size:1.26cqw;line-height:1.5;margin:1.2cqw 0 0;color:#@INK}
.sc-pair{margin:1.5cqw 0 0;border-top:1px solid #@LIGHT} .sc-pair p{display:flex;gap:1cqw;align-items:baseline;margin:0;padding:.72cqw 0;border-bottom:1px solid #@LIGHT;font-size:1.06cqw;line-height:1.4}
.sc-pair b{flex:0 0 3.3cqw;font:700 .74cqw/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.12em;text-align:center;padding:.38cqw 0;border-radius:.25cqw}
.sc-pair b.you{background:#@RAIL;color:#fff} .sc-pair b.ia{background:#@ACCENT;color:#@ONACCENT}
.sc-tech{font:400 .9cqw/1.5 "IBM Plex Mono",ui-monospace,monospace;color:#@MUTED;margin:1.2cqw 0 0} .sc-tech b{display:block;color:#@TEAL;letter-spacing:.14em;font-size:.72cqw;margin-bottom:.35cqw}
.sc-no{position:absolute;right:3cqw;bottom:1.3cqw;font-size:.8cqw;color:#@MUTED} .sc-no.on{color:#fff;opacity:.75}
.sc-rows p{align-items:flex-start} .sc-rows i{flex:0 0 .6cqw;height:.6cqw;margin-top:.5cqw;background:#@ACCENT;border-radius:50%}
.sc-card{background:#fff;border-top:.4cqw solid #@ACCENT;border-radius:.7cqw;padding:2.4cqw 2.6cqw;max-width:38cqw;box-shadow:0 2cqw 4.6cqw rgba(0,0,0,.22),0 0 0 1px rgba(0,0,0,.06)}
.sc-card p{font:700 2.1cqw/1.18 "@DISPLAY",sans-serif;color:#@RAIL;margin:0;text-wrap:balance} .sc-card cite{display:block;font-style:normal;font-size:.95cqw;line-height:1.4;color:#@MUTED;margin-top:1.2cqw}
.sc-win.plain .sc-bar{display:none}
.sc-steps.light{background:#@PAPER} .sc-steps.light h2{color:#@RAIL} .sc-steps.light .sc-cards div{background:#@MIST}
.sc-steps.light .sc-cards b{color:#@TEAL} .sc-steps.light .sc-cards h3{color:#@RAIL} .sc-steps.light .sc-cards p{color:#@INK}
.sc-cards.n4{grid-template-columns:repeat(4,1fr)} .sc-cards.n2{grid-template-columns:repeat(2,1fr)}
.sc-hero{display:grid;grid-template-columns:46% 54%;background:#@RAIL}
.sc-hero .sc-text{padding:9cqw 2cqw 0 6.5cqw;justify-content:flex-start} .sc-hero h2{color:#fff;font-size:4.2cqw;line-height:1.02;margin-top:1.6cqw}
.sc-hero .sc-lead{color:#@LIGHT;font-size:1.3cqw;max-width:34cqw} .sc-vals{display:flex;flex-wrap:wrap;gap:.6cqw;margin-top:2.2cqw}
.sc-vals span{font:600 .78cqw/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.12em;text-transform:uppercase;color:#@ACCENT;border:1px solid #@ACCENT;padding:.5cqw .7cqw;border-radius:.3cqw}
.sc-man{background:#@TEAL;display:flex;flex-direction:column;justify-content:center;padding:0 30cqw 0 6.5cqw} .sc-man h2{font-size:5.2cqw;line-height:1;color:#fff;margin-top:2cqw}
.sc-man .sc-lead{font-size:1.45cqw;color:#@LIGHT;max-width:52cqw;margin-top:2cqw} .sc-man .sc-art{left:auto;right:3cqw;top:13cqw;width:30cqw;height:30cqw;inset:13cqw 3cqw auto auto}
.sc-values{background:#@PAPER;padding:0 6cqw 0 6.5cqw;display:flex;flex-direction:column;justify-content:center} .sc-values h2{font-size:3.6cqw;margin-top:1.2cqw}
.sc-values .sc-pill{align-self:flex-start} .sc-ico.num{display:flex;align-items:center;justify-content:center;background:#@MIST;font:700 3.2cqw/1 "@DISPLAY",sans-serif;color:#@TEAL}
.sc-steps.light{padding:0 6cqw 0 6.5cqw;display:flex;flex-direction:column;justify-content:center} .sc-steps.light .sc-pill{align-self:flex-start}
.sc-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:3.4cqw 2.6cqw;margin-top:4cqw}
.sc-tile{display:flex;gap:1.4cqw;align-items:flex-start;min-width:0} .sc-ico{flex:0 0 8.6cqw;height:8.6cqw;position:relative;overflow:hidden;border-radius:.6cqw}
.sc-tile h3{font:700 2.2cqw/1.1 "@DISPLAY",sans-serif;color:#@RAIL;margin:.3cqw 0 .6cqw} .sc-tile p{font-size:1.12cqw;line-height:1.45;margin:0;color:#@INK}
.sc-arch{background:#@PAPER;padding:5.4cqw 5cqw 0 6.5cqw} .sc-arch h2{font-size:3.3cqw;margin-top:1.1cqw} .sc-arch .sc-lead{max-width:64cqw;margin-top:.9cqw}
.sc-dia{display:flex;align-items:stretch;gap:0;margin-top:3.4cqw} .sc-line{flex:1;display:flex;border:.16cqw dashed #@RAIL;border-radius:.6cqw;padding:1.5cqw 1.2cqw;position:relative}
.sc-line>em{position:absolute;top:-.75cqw;left:1.4cqw;background:#@PAPER;padding:0 .6cqw;font:600 .78cqw/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.14em;font-style:normal;color:#@RAIL}
.sc-col{flex:1;min-width:0} .sc-col h4{font:700 1.7cqw/1.1 "@DISPLAY",sans-serif;margin:.4cqw 0 1.1cqw;color:#@RAIL}
.sc-col div{background:#@MIST;border-left:.3cqw solid #@ACCENT;padding:1.15cqw .9cqw;margin-bottom:.8cqw;font-size:1.08cqw;line-height:1.3}
.sc-line{padding:2cqw 1.4cqw 1.6cqw!important}
.sc-arr{flex:0 0 7.4cqw;display:flex;flex-direction:column;align-items:center;justify-content:center;font:500 .76cqw/1.3 "IBM Plex Mono",ui-monospace,monospace;color:#@TEAL;text-align:center}
.sc-arr::after{content:"";width:5.4cqw;height:.14cqw;background:#@TEAL;margin-top:.5cqw} .sc-arr i{width:0;height:0;border-left:.7cqw solid #@TEAL;border-top:.4cqw solid transparent;border-bottom:.4cqw solid transparent;order:3;margin:-.47cqw 0 0 5cqw}
.sc-out{flex:0 0 13cqw;margin-left:1.6cqw;display:flex;flex-direction:column;justify-content:center;gap:.6cqw}
.sc-out div{border:.14cqw solid #@MUTED;color:#@MUTED;padding:.8cqw;font-size:.98cqw;line-height:1.3;text-decoration:line-through;border-radius:.4cqw}
.sc-out p{font:500 .8cqw/1.4 "IBM Plex Mono",ui-monospace,monospace;color:#@TEAL;margin:0}
.sc-steps{background:#@RAIL;padding:9cqw 6cqw 0 6.5cqw} .sc-steps h2{color:#fff;font-size:4.2cqw;margin-top:1.6cqw}
.sc-cards{display:grid;grid-template-columns:repeat(3,1fr);gap:2cqw;margin-top:4.4cqw} .sc-cards div{border-top:.3cqw solid #@ACCENT;background:#@STEP;padding:2.4cqw 2.2cqw 3cqw}
.sc-cards b{display:block;font:700 4.2cqw/1 "@DISPLAY",sans-serif;color:#@ACCENT} .sc-cards h3{font:700 2cqw/1.15 "@DISPLAY",sans-serif;color:#fff;margin:1.4cqw 0 .8cqw}
.sc-cards p{color:#@LIGHT;font-size:1.2cqw;line-height:1.5;margin:0} .sc-sign{font:600 1cqw/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.16em;text-transform:uppercase;color:#@ACCENT;margin-top:3cqw}
"""


def css():
    out = CSS
    for k, v in (("@DISPLAY", D.DISPLAY_FONT), ("@BODY", D.BODY_FONT), ("@ONACCENT", D.ON_ACCENT), ("@ACCENT", D.ACCENT), ("@RAIL", D.RAIL),
                 ("@TEAL", D.TEAL), ("@INK", D.INK), ("@MUTED", D.MUTED), ("@LIGHT", D.LIGHT), ("@PAPER", D.PAPER), ("@BAND", D.BAND),
                 ("@STEP", mix(D.RAIL, D.PAPER, 0.09)), ("@MIST", mist())):
        out = out.replace(k, v)
    return f"<style>{out}</style>"


def _window(s, field):
    if not s.get("photo") or not os.path.isfile(s["photo"]):
        return ""
    with open(s["photo"], "rb") as fh:
        src = base64.b64encode(fh.read()).decode()
    chips = "".join(f'<span class="sc-chip c{i + 1}">{H.escape(str(c))}</span>' for i, c in enumerate((s.get("callouts") or [])[:2]))
    bar = "sc-bar light" if dark_field(field) else "sc-bar"
    return (f'<div class="sc-winwrap"><div class="sc-winbox"><div class="sc-win{" plain" if s.get("plain") else ""}"><div class="{bar}"><i></i><i></i><i></i></div>'
            f'<img alt="" src="data:image/png;base64,{src}"></div>{chips}</div></div>')


def mark_dark(s):
    """True when the brand mark (top right) and the page number sit on a dark ground."""
    k = s.get("show")
    if k in ("hero", "steps", "manifesto"):
        return True
    if k == "feature":
        return (not s.get("flip")) and dark_field(s.get("field") or "rail")
    return False


def _field_piece(s, field):
    """What sits on the field over the scene: the picture in a window, else a card with the slide's statement."""
    e = H.escape
    if s.get("photo") and os.path.isfile(s["photo"]):
        return _window(s, field)
    c = s.get("card") or {}
    if not c.get("text"):
        return ""
    return (f'<div class="sc-winwrap"><div class="sc-card"><p>{e(c["text"])}</p>'
            + (f'<cite>{e(c["sub"])}</cite>' if c.get("sub") else "") + "</div></div>")


def _feature_html(s):
    e = H.escape
    field = s.get("field") or "mist"
    pill = f'<span class="sc-pill">{e(s["kicker"])}</span>' if s.get("kicker") else ""
    lead = f'<p class="sc-lead">{e(s["subtitle"])}</p>' if s.get("subtitle") else ""
    if s.get("you") or s.get("ia"):
        rows = (f'<div class="sc-pair"><p><b class="you">YOU</b><span>{e(s.get("you", ""))}</span></p>'
                f'<p><b class="ia">IA</b><span>{e(s.get("ia", ""))}</span></p></div>')
    else:
        pts = [str(x) for x in (s.get("points") or [])[:3] if str(x).strip()]
        rows = ('<div class="sc-pair sc-rows">' + "".join(f"<p><i></i><span>{e(x)}</span></p>" for x in pts) + "</div>") if pts else ""
    tech = f'<p class="sc-tech"><b>UNDER THE HOOD</b>{e(s["tech"])}</p>' if s.get("tech") else ""
    ground, drawn = _field_html(s, field, s.get("scene", ""))
    return (f'<div class="sc sc-feat{" flip" if s.get("flip") else ""}"><div class="sc-text">{pill}<h2>{e(s["title"])}</h2>{lead}{rows}{tech}</div>'
            f'<div class="sc-field" style="background:#{ground}">{drawn}{_field_piece(s, "mist" if has_art(s) else field)}</div></div>')


def html_body(s, n, first):
    e = H.escape
    k = s["show"]
    head = css() if first else ""
    no = f'<span class="sc-no{" on" if mark_dark(s) and not (k == "hero" and has_art(s)) else ""}">{n}</span>'
    if k == "feature":
        return head + _feature_html(s) + no
    if k == "steps" and s.get("light"):
        cards = "".join(f'<div><b>{i + 1:02d}</b><h3>{e(x["title"])}</h3><p>{e(x["body"])}</p></div>' for i, x in enumerate((s.get("steps") or [])[:4]))
        return (head + f'<div class="sc sc-steps light"><span class="sc-pill">{e(s["kicker"])}</span><h2>{e(s["title"])}</h2>'
                f'<div class="sc-cards n{min(4, len(s.get("steps") or []))}">{cards}</div></div>' + no)
    if k == "feature":
        field = s.get("field") or "rail"
        body = (f'<div class="sc sc-feat{" flip" if s.get("flip") else ""}"><div class="sc-text"><span class="sc-pill">{e(s["kicker"])}</span>'
                f'<h2>{e(s["title"])}</h2><p class="sc-lead">{e(s["subtitle"])}</p>'
                f'<div class="sc-pair"><p><b class="you">YOU</b><span>{e(s.get("you", ""))}</span></p>'
                f'<p><b class="ia">IA</b><span>{e(s.get("ia", ""))}</span></p></div>'
                f'<p class="sc-tech"><b>UNDER THE HOOD</b>{e(s.get("tech", ""))}</p></div>'
                f'<div class="sc-field" style="background:#{roles(field)["f"]}">{scene_svg(s.get("scene", ""), field)}{_window(s, field)}</div></div>')
    elif k == "hero":
        vals = "".join(f"<span>{e(v)}</span>" for v in s.get("values") or [])
        body = (f'<div class="sc sc-hero"><div class="sc-text"><span class="sc-pill on">{e(s["kicker"])}</span><h2>{e(s["title"])}</h2>'
                f'<p class="sc-lead">{e(s["subtitle"])}</p><div class="sc-vals">{vals}</div></div>'
                + (f'<div class="sc-field" style="background:#{s.get("art_bg") or mist()}">{_art_img(s)}{_window(s, "mist")}</div></div>' if has_art(s)
                   else f'<div class="sc-field">{scene_svg(s.get("scene", "augment"), "rail")}{_window(s, "rail")}</div></div>'))
    elif k == "manifesto":
        body = (f'<div class="sc sc-man">{scene_svg("augment", "teal")}<span class="sc-pill on">{e(s["kicker"])}</span>'
                f'<h2>{e(s["title"])}</h2><p class="sc-lead">{e(s["subtitle"])}</p></div>')
    elif k == "values":
        tiles = "".join(
            (f'<div class="sc-tile"><div class="sc-ico num">{i + 1:02d}</div>' if s.get("numbered") else
             f'<div class="sc-tile"><div class="sc-ico" style="background:#{roles(FIELDS[i % 3])["f"]}">{scene_svg((s.get("scenes") or [""] * 9)[i], FIELDS[i % 3])}</div>')
            +
            f'<div><h3>{e(c["heading"])}</h3><p>{e(c["body"])}</p></div></div>' for i, c in enumerate(s["cards"][:6]))
        body = (f'<div class="sc sc-values"><span class="sc-pill">{e(s["kicker"])}</span><h2>{e(s["title"])}</h2>'
                f'<div class="sc-grid">{tiles}</div></div>')
    elif k == "arch":
        cols = s.get("arch_cols") or ARCH
        inner = ""
        for i, c in enumerate(cols[1:]):
            inner += f'<div class="sc-col"><h4>{e(c["name"])}</h4>' + "".join(f"<div>{e(x)}</div>" for x in c["items"]) + "</div>"
            if c.get("arrow"):
                inner += f'<div class="sc-arr">{e(c["arrow"])}<i></i></div>'
        you = cols[0]
        body = (f'<div class="sc sc-arch"><span class="sc-pill">{e(s["kicker"])}</span><h2>{e(s["title"])}</h2><p class="sc-lead">{e(s["subtitle"])}</p>'
                f'<div class="sc-dia"><div class="sc-line"><em>YOUR COMPUTER</em><div class="sc-col"><h4>{e(you["name"])}</h4>'
                + "".join(f"<div>{e(x)}</div>" for x in you["items"]) + f'</div><div class="sc-arr">{e(you["arrow"])}<i></i></div>{inner}</div>'
                '<div class="sc-out"><div>Paid model hosts</div><p>Refused by a guard in the code. No request leaves for one.</p></div></div></div>')
    else:                                           # steps
        cards = "".join(f'<div><b>{i + 1:02d}</b><h3>{e(x["title"])}</h3><p>{e(x["body"])}</p></div>' for i, x in enumerate(s.get("steps") or []))
        body = (f'<div class="sc sc-steps"><span class="sc-pill on">{e(s["kicker"])}</span><h2>{e(s["title"])}</h2>'
                f'<div class="sc-cards">{cards}</div><p class="sc-sign">{e(s.get("subtitle", ""))}</p></div>')
    return head + body + no


# ---- the PowerPoint -------------------------------------------------------------------------------------------------
def _T(slide, x, y, w, h, name, text, size, color, **kw):
    from . import deckstudio
    return deckstudio._txt(slide, x, y, w, h, name, [text] if isinstance(text, str) else text, max(deckstudio.MIN_PT, size), color, **kw)


def _block(slide, x, y, w, h, color, name, text="", size=10, tcolor=None, bold=True, face=None, radius=False):
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.name = name
    if radius:
        sh.adjustments[0] = 0.18
    sh.fill.solid()
    sh.fill.fore_color.rgb = D._rgb(color)
    sh.line.fill.background()
    sh.shadow.inherit = False
    if text:
        tf = D._frame(sh.text_frame, MSO_ANCHOR.MIDDLE)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = text
        D._font(r, face or D.BODY_FONT, max(10, size), tcolor or D.PAPER, bold=bold, panose=D.PANOSE_ARIAL)
    return sh


def _pill(slide, x, y, text, on=False):
    w = 0.3 + len(text) * 0.105
    _block(slide, x, y, w, 0.3, D.ACCENT if on else D.RAIL, "Label", text, 10, D.ON_ACCENT if on else D.PAPER)
    return w


def _title(slide, text, x, y, w, size, color, lines_max=4):
    from pptx.enum.text import MSO_ANCHOR
    from . import deckstudio
    n = min(lines_max, deckstudio._wrap_lines(text, max(8, int(w / (size * D.TITLE_WIDTH) * 0.9))))
    h = n * size / 72 * 1.12 + 0.15
    D._set_title(slide, text, x, y, w, h, size, color, MSO_ANCHOR.TOP)
    return h


def _para_h(text, size, w, spacing=1.4):
    return max(1, math.ceil(len(text) * size * 0.0072 / w)) * size / 72 * spacing + 0.12


def _window_pptx(slide, s, fx, field):
    """The product window in the field that starts at fx, with its callouts. Returns nothing."""
    from pptx.util import Inches, Pt
    if not s.get("photo") or not os.path.isfile(s["photo"]):
        return
    l, t, r, b = REGION
    bx, by, bw, bh, bar = fx + l * FIELD_W, t * SH, (r - l) * FIELD_W, (b - t) * SH, 0.2
    from PIL import Image
    with Image.open(s["photo"]) as im:              # sized first: the picture is added last, so it sits on top
        iw, ih = im.size
    w = bw
    h = w * ih / iw
    if h > bh - bar:
        h = bh - bar
        w = h * iw / ih
    x, y = bx + (bw - w) / 2, by + (bh - (h + bar)) / 2
    darkf = dark_field(field)
    _block(slide, x + 0.05, y + 0.08, w, h + bar, mix(roles(field)["f"], D.RAIL, 0.45), "Window shadow")
    _block(slide, x, y, w, bar, "F1F2EC" if darkf else D.RAIL, "Window bar")
    for k in range(3):
        from pptx.enum.shapes import MSO_SHAPE
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.09 + k * 0.13), Inches(y + 0.065), Inches(0.07), Inches(0.07))
        dot.name = "Window dot"
        dot.fill.solid()
        dot.fill.fore_color.rgb = D._rgb((D.ACCENT if k == 0 else "C9CCC2") if darkf else D.PAPER)
        dot.line.fill.background()
    pic = slide.shapes.add_picture(s["photo"], Inches(x), Inches(y + bar), Inches(w), Inches(h))
    pic.name = "Screenshot"
    spots = ((x - 0.48, y - 0.26), (None, y + bar + h - 0.62))
    for i, c in enumerate((s.get("callouts") or [])[:2]):
        cw = 0.55 + len(str(c)) * 0.088
        cx = spots[i][0] if spots[i][0] is not None else min(x + w + 0.32, fx + FIELD_W - 0.12) - cw
        cx = max(fx + 0.12, cx)
        chip = _block(slide, cx, spots[i][1], cw, 0.42, D.PAPER, "Callout", "   " + str(c), 11, D.RAIL, radius=True)
        from pptx.enum.shapes import MSO_SHAPE
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx + 0.14), Inches(spots[i][1] + 0.16), Inches(0.1), Inches(0.1))
        dot.name = "Callout dot"
        dot.fill.solid()
        dot.fill.fore_color.rgb = D._rgb(D.ACCENT)
        dot.line.fill.background()
        del chip


def _feature_pptx(slide, s):
    """A general feature page: label, headline, sentence, up to three points; the field with its scene and, on it, the
    slide's picture or a card with its statement."""
    from pptx.enum.text import MSO_ANCHOR
    field = s.get("field") or "mist"
    flip = bool(s.get("flip"))
    fx = 0.0 if flip else SW - FIELD_W
    tx, tw = (FIELD_W + 0.55, SW - FIELD_W - 1.25) if flip else (0.85, SW - FIELD_W - 1.4)
    title = s["title"]
    size = 30 if len(title) <= 46 else 26 if len(title) <= 80 else 22
    th = deckstudio_lines(title, tw, size) * size / 72 * 1.12 + 0.15
    lead = str(s.get("subtitle") or "")
    lh = _para_h(lead, 13, tw) if lead else 0
    pts = [str(x) for x in (s.get("points") or [])[:3] if str(x).strip()]
    ph = [max(0.5, _para_h(x, 12, tw - 0.35, 1.3) + 0.1) for x in pts]
    total = (0.45 if s.get("kicker") else 0) + th + 0.1 + lh + (0.2 + sum(ph) if pts else 0)
    y = max(0.75, (SH - total) / 2)
    if s.get("kicker"):
        _pill(slide, tx, y, s["kicker"])
        y += 0.45
    D._set_title(slide, title, tx, y, tw, th, size, D.RAIL, MSO_ANCHOR.TOP)
    y += th + 0.1
    if lead:
        _T(slide, tx, y, tw, lh, "Lead", lead, 13, D.INK, space=0)
        y += lh
    if pts:
        y += 0.2
        for x, h in zip(pts, ph):
            _block(slide, tx, y, tw, 0.012, D.LIGHT, "Rule")
            _block(slide, tx, y + 0.2, 0.1, 0.1, D.ACCENT, "Point mark")
            _T(slide, tx + 0.3, y + 0.06, tw - 0.3, h, "Point", x, 12, D.INK, space=0)
            y += h
        _block(slide, tx, y, tw, 0.012, D.LIGHT, "Rule")
    _field_pptx(slide, s, fx, field)
    if has_art(s):
        field = "mist"
    if s.get("photo") and os.path.isfile(s["photo"]):
        _window_pptx(slide, s, fx, field)
        return
    c = s.get("card") or {}
    if c.get("text"):
        l, t, r, b = REGION
        cw, text = (r - l) * FIELD_W - 0.5, str(c["text"])
        csize = 22 if len(text) <= 90 else 18 if len(text) <= 170 else 15
        chh = max(1, math.ceil(len(text) * csize * 0.0062 / (cw - 0.7))) * csize / 72 * 1.2 + 0.2
        subh = 0.5 if c.get("sub") else 0
        ch = chh + subh + 0.6
        cx, cy = fx + l * FIELD_W + 0.25, t * SH + ((b - t) * SH - ch) / 2
        _block(slide, cx + 0.05, cy + 0.08, cw, ch, mix(roles(field)["f"], D.RAIL, 0.3), "Card shadow")
        _block(slide, cx, cy, cw, ch, D.PAPER, "Card")
        _block(slide, cx, cy, cw, 0.06, D.ACCENT, "Card mark")
        _T(slide, cx + 0.35, cy + 0.3, cw - 0.7, chh, "Card text", text, csize, D.RAIL, bold=True, face=D.DISPLAY_FONT, space=0)
        if c.get("sub"):
            _T(slide, cx + 0.35, cy + 0.3 + chh, cw - 0.7, subh, "Card source", str(c["sub"]), 10, D.MUTED, space=0)


# ---- any deck in the abstract style ---------------------------------------------------------------------------------
# Which scene stands for a slide: the first whose words appear in the slide's label and headline. A slide that names
# none of them takes the next scene in turn, so a deck never shows one scene twice in a row.
SCENE_WORDS = [
    ("house", "privacy private secure security trust risk safe protect confidential compliance governance policy consent"),
    ("target", "target segment market audience industry competitor competitive position focus priority niche customer"),
    ("depth", "research evidence depth insight analysis finding data study source diagnosis root cause"),
    ("constellation", "pattern theme trend cluster signal connection network relationship community link"),
    ("shelves", "knowledge library content learning archive portfolio catalog curriculum course record history"),
    ("person", "student people person user employee talent advisor alumni patient member persona human staff donor"),
    ("improve", "growth improve performance increase revenue outcome result measure metric progress gain return"),
    ("night", "time schedule future roadmap timeline year quarter horizon plan phase next"),
    ("fan", "channel deliver output product service offer option recommendation action initiative"),
    ("formats", "media voice communication message social content campaign brand story experience"),
    ("steps", "process step workflow journey stage method standard system operation procedure"),
    ("augment", "partner ai collaboration team organization technology platform tool automation capability"),
]


def scene_for(text, turn=0):
    import re
    words = set(re.findall(r"[a-z]{3,}", str(text or "").lower()))
    words |= {w[:-1] for w in words if w.endswith("s")}
    best, hits = None, 0
    for name, vocab in SCENE_WORDS:
        n = len(words & set(vocab.split()))
        if n > hits:
            best, hits = name, n
    return best or SCENE_WORDS[turn % len(SCENE_WORDS)][0]


def _step(text, i):
    name, sep, line = str(text).partition(":")
    if sep and len(name.split()) <= 7 and line.strip():
        return {"title": name.strip(), "body": line.strip()}
    return {"title": f"Step {i + 1}", "body": str(text).strip()}


# One central object for each illustration in turn. (1 Dec: three illustrations of one deck all came out as a person
# at a desk, because each was asked only for "a visual metaphor" of its slide's title.)
DEVICES = ("an enormous hand holding a magnifying lens", "a lighthouse whose beam is a ribbon of paper", "a bridge being built from both banks",
           "a tiny figure on a tall ladder against a giant open book", "a tightrope walker carrying a long balance pole",
           "a giant key and a small door", "a gardener watering a tree that grows documents", "a telescope pointed at a patterned sky",
           "a figure rowing a boat made of a folded page", "a huge clock whose hands are pencils", "a staircase that turns into a road",
           "two figures passing a glowing lantern between them")


def restyle(slides):
    """Lay an ordinary deck out in the abstract style: the composer's words, unchanged, on these pages. Slides this
    style has no page for (tables, layers, architecture, pages of figures and sources) keep their own layout and
    take the style's accent. Returns how many slides were laid out."""
    n = feats = 0
    for i, s in enumerate(slides):
        s["showcase"] = True
        if s.get("sources_list") or s.get("figures"):
            continue
        L = s["layout"]
        seed = f"{s.get('kicker', '')} {s.get('title', '')}"
        # the picture is one visual idea for the slide's claim, not a scene of people at desks
        subject = (f"A conceptual image built around {DEVICES[(n + feats) % len(DEVICES)]}, with a small human figure in it, "
                   f"expressing this idea: {s.get('title', '')}. {s.get('subtitle', '')}").strip()
        if L == "cover":
            s.update(show="hero", scene=scene_for(seed, 11), callouts=[], values=[], plain=True, art_prompt=subject, image_prompt="")
        elif L in ("statement", "bullets", "quote"):
            card = None
            if L == "quote" and s.get("quote"):
                card = {"text": chr(0x201c) + str(s["quote"]).strip(chr(0x201c) + chr(0x201d) + chr(34)) + chr(0x201d), "sub": s.get("attribution", "")}
            elif s.get("takeaway") and not s.get("photo"):
                card = {"text": str(s["takeaway"]), "sub": ""}
            if not card and s.get("subtitle") and s.get("points"):
                card = None
            elif not card:
                card = {"text": str(s.get("takeaway") or s.get("subtitle") or ""), "sub": ""} if (s.get("takeaway") or s.get("subtitle")) else None
            s.update(show="feature", field="mist", flip=bool(feats % 2), scene=scene_for(seed, feats), card=card, plain=True, callouts=[],
                     art_prompt=subject, image_prompt="")
            feats += 1
        elif L == "cards" and 2 <= len(s.get("cards") or []) <= 4:
            # (1 Dec) three tiles with small drawn marks left half the slide empty: a few cards are a row of numbered cards
            s.update(show="steps", light=True, image_prompt="",
                     steps=[{"title": str(c.get("heading") or ""), "body": str(c.get("body") or "")} for c in s["cards"]])
        elif L == "cards" and 5 <= len(s.get("cards") or []) <= 6:
            s.update(show="values", numbered=True, scenes=[], image_prompt="")
        elif L == "flow" and 2 <= len(s.get("steps") or []) <= 4:
            s.update(show="steps", light=True, image_prompt="")
        elif L == "closing" and s.get("points"):
            s.update(show="steps", steps=[_step(p, k) for k, p in enumerate(s["points"][:3])])
        else:
            s["image_prompt"] = "" if L in ("cards", "layers") else s.get("image_prompt", "")
            continue
        n += 1
    return n


def background(s):
    k = s.get("show")
    return {"hero": D.RAIL, "steps": D.RAIL, "manifesto": D.TEAL}.get(k, D.PAPER)


def pptx(slide, s, n):
    """Draw one walkthrough slide. The slide's title placeholder carries the headline."""
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    k = s["show"]
    mono = "IBM Plex Mono"
    if k == "feature" and not (s.get("you") or s.get("ia")):
        _feature_pptx(slide, s)
    elif k == "steps" and s.get("light"):
        _pill(slide, 0.9, 1.15, s["kicker"]) if s.get("kicker") else None
        th = _title(slide, s["title"], 0.9, 1.6, 11.5, 32, D.RAIL, lines_max=2)
        steps = (s.get("steps") or [])[:4]
        cw = (11.55 - 0.3 * (len(steps) - 1)) / max(1, len(steps))
        top = 1.6 + th + 0.45
        for i, x_ in enumerate(steps):
            x = 0.9 + i * (cw + 0.3)
            _block(slide, x, top, cw, 3.2, mist(), "Step")
            _block(slide, x, top, cw, 0.05, D.ACCENT, "Step mark")
            _T(slide, x + 0.25, top + 0.2, cw - 0.5, 0.6, "Step number", f"{i + 1:02d}", 28, D.TEAL, bold=True, face=D.DISPLAY_FONT, space=0)
            _T(slide, x + 0.25, top + 0.9, cw - 0.5, 0.8, "Step name", x_["title"], 15, D.RAIL, bold=True, face=D.DISPLAY_FONT, space=0)
            _T(slide, x + 0.25, top + 1.75, cw - 0.5, 1.3, "Step line", x_["body"], 11, D.INK, space=0)
    elif k == "feature":
        field = s.get("field") or "rail"
        flip = bool(s.get("flip"))
        fx = 0.0 if flip else SW - FIELD_W
        tx, tw = (FIELD_W + 0.55, SW - FIELD_W - 1.25) if flip else (0.85, SW - FIELD_W - 1.4)
        size = 30 if len(s["title"]) <= 46 else 27
        th = deckstudio_lines(s["title"], tw, size) * size / 72 * 1.12 + 0.15
        lead, lsize = s["subtitle"], 13
        lh = _para_h(lead, lsize, tw)
        tech = s.get("tech", "")
        teh = _para_h(tech, 10, tw, 1.45) + 0.22
        total = 0.45 + th + 0.1 + lh + 0.15 + 1.25 + 0.15 + teh
        y = max(0.75, (SH - total) / 2)
        _pill(slide, tx, y, s["kicker"])
        from pptx.enum.text import MSO_ANCHOR as A
        D._set_title(slide, s["title"], tx, y + 0.45, tw, th, size, D.RAIL, A.TOP)
        y += 0.45 + th + 0.1
        _T(slide, tx, y, tw, lh, "Lead", lead, lsize, D.INK, space=0)
        y += lh + 0.15
        for label, text, fill, tc in (("YOU", s.get("you", ""), D.RAIL, D.PAPER), ("IA", s.get("ia", ""), D.ACCENT, D.ON_ACCENT)):
            _block(slide, tx, y, tw, 0.012, D.LIGHT, "Rule")
            _block(slide, tx, y + 0.16, 0.62, 0.28, fill, "Role", label, 10, tc)
            _T(slide, tx + 0.77, y + 0.08, tw - 0.77, 0.5, "Role text", text, 12, D.INK, anchor=MSO_ANCHOR.MIDDLE, space=0)
            y += 0.62
        _block(slide, tx, y, tw, 0.012, D.LIGHT, "Rule")
        y += 0.16
        _T(slide, tx, y, tw, 0.24, "Detail label", "UNDER THE HOOD", 10, D.TEAL, bold=True, face=mono, space=0)
        _T(slide, tx, y + 0.24, tw, teh, "Detail", tech, 10, D.MUTED, face=mono, space=0)
        _field_pptx(slide, s, fx, field)
        _window_pptx(slide, s, fx, "mist" if has_art(s) else field)
    elif k == "hero":
        fx = SW - 7.1
        _pill(slide, 0.9, 1.3, s["kicker"], on=True)
        th = _title(slide, s["title"], 0.9, 1.8, 5.5, 38 if len(s["title"]) <= 64 else 34, D.PAPER)
        y = 1.8 + th + 0.15
        lh = _para_h(s["subtitle"], 13, 5.3)
        _T(slide, 0.9, y, 5.3, lh, "Subtitle", s["subtitle"], 13, D.LIGHT, space=0)
        y += lh + 0.25
        x = 0.9
        for v in s.get("values") or []:
            w = 0.3 + len(v) * 0.1
            if x + w > 6.3:
                x, y = 0.9, y + 0.4
            from pptx.util import Inches, Pt
            chip = _block(slide, x, y, w, 0.3, D.RAIL, "Value", v.upper(), 10, D.ACCENT, face=mono)
            chip.line.color.rgb = D._rgb(D.ACCENT)
            chip.line.width = Pt(0.75)
            x += w + 0.1
        _field_pptx(slide, s, fx, "none", w=7.1)
        _window_pptx(slide, s, fx - (FIELD_W - 7.1), "mist" if has_art(s) else "rail")
    elif k == "manifesto":
        _pill(slide, 0.9, 1.5, s["kicker"], on=True)
        th = _title(slide, s["title"], 0.9, 2.05, 8.9, 50, D.PAPER)
        _T(slide, 0.9, 2.05 + th + 0.25, 7.6, 2.2, "Statement", s["subtitle"], 15, D.LIGHT, space=0)
        scene_pptx(slide, "augment", "teal", SW - 3.9, 1.6, 3.9, 3.9)
    elif k == "values":
        _pill(slide, 0.9, 0.7, s["kicker"])
        _title(slide, s["title"], 0.9, 1.1, 11.5, 30, D.RAIL, lines_max=1)
        for i, c in enumerate(s["cards"][:6]):
            col, row = i % 3, i // 3
            x, y = 0.9 + col * 3.95, 2.45 + row * 2.2
            f = FIELDS[i % 3]
            if s.get("numbered"):
                _block(slide, x, y, 0.95, 0.95, mist(), "Value field", f"{i + 1:02d}", 24, D.TEAL, face=D.DISPLAY_FONT)
            else:
                _block(slide, x, y, 0.95, 0.95, roles(f)["f"], "Value field")
                scene_pptx(slide, (s.get("scenes") or [""] * 9)[i], f, x, y, 0.95, 0.95)
            _T(slide, x + 1.12, y - 0.05, 2.55, 0.4, "Value name", c["heading"], 18, D.RAIL, bold=True, face=D.DISPLAY_FONT, space=0)
            _T(slide, x + 1.12, y + 0.36, 2.55, 1.4, "Value line", c["body"], 11, D.INK, space=0)
    elif k == "arch":
        _pill(slide, 0.9, 0.6, s["kicker"])
        _title(slide, s["title"], 0.9, 1.0, 11.5, 28, D.RAIL, lines_max=1)
        _T(slide, 0.9, 1.62, 9.6, 0.6, "Lead", s["subtitle"], 12, D.INK, space=0)
        cols = s.get("arch_cols") or ARCH
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches, Pt
        x0, y0, bw, bh = 0.9, 2.55, 9.75, 4.1
        frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x0), Inches(y0), Inches(bw), Inches(bh))
        frame.name = "Boundary"
        frame.fill.background()
        frame.line.color.rgb = D._rgb(D.RAIL)
        frame.line.width = Pt(1.25)
        frame.line.dash_style = 4
        frame.shadow.inherit = False
        _block(slide, x0 + 0.2, y0 - 0.14, 1.75, 0.28, D.PAPER, "Boundary label", "YOUR COMPUTER", 10, D.RAIL, face=mono)
        cw, gap = 1.72, 0.9
        for i, c in enumerate(cols):
            cx = x0 + 0.22 + i * (cw + gap)
            _T(slide, cx, y0 + 0.3, cw, 0.32, "Column", c["name"], 14, D.RAIL, bold=True, face=D.DISPLAY_FONT, space=0)
            for j, item in enumerate(c["items"]):
                yy = y0 + 0.75 + j * 0.78
                _block(slide, cx, yy, 0.05, 0.64, D.ACCENT, "Box mark")
                box = _block(slide, cx + 0.05, yy, cw - 0.05, 0.64, D.BAND, "Box", item, 10, D.INK, bold=False)
                del box
            if c.get("arrow"):
                ax = cx + cw + 0.08
                _T(slide, ax - 0.12, y0 + 1.5, gap + 0.08, 0.55, "Arrow label", c["arrow"], 10, D.TEAL, face=mono, align=PP_ALIGN.CENTER, space=0)
                _block(slide, ax, y0 + 2.12, gap - 0.3, 0.02, D.TEAL, "Arrow")
                head = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Inches(ax + gap - 0.34), Inches(y0 + 2.06), Inches(0.14), Inches(0.14))
                head.name = "Arrow head"
                head.rotation = 90
                head.fill.solid()
                head.fill.fore_color.rgb = D._rgb(D.TEAL)
                head.line.fill.background()
        ox = x0 + bw + 0.3
        out = _block(slide, ox, y0 + 1.3, 1.6, 0.7, D.PAPER, "Outside", "Paid model hosts", 11, D.MUTED, bold=False)
        out.line.color.rgb = D._rgb(D.MUTED)
        out.line.width = Pt(1)
        _T(slide, ox, y0 + 2.1, 1.7, 1.2, "Outside note", "Refused by a guard in the code. No request leaves for one.", 10, D.TEAL, face=mono, space=0)
    else:                                           # steps
        _pill(slide, 0.9, 0.95, s["kicker"], on=True)
        _title(slide, s["title"], 0.9, 1.4, 11.5, 34, D.PAPER, lines_max=2)
        step = mix(D.RAIL, D.PAPER, 0.09)
        for i, x_ in enumerate((s.get("steps") or [])[:3]):
            x = 0.9 + i * 3.95
            _block(slide, x, 3.0, 3.6, 2.85, step, "Step")
            _block(slide, x, 3.0, 3.6, 0.05, D.ACCENT, "Step mark")
            _T(slide, x + 0.25, 3.2, 3.1, 0.6, "Step number", f"{i + 1:02d}", 30, D.ACCENT, bold=True, face=D.DISPLAY_FONT, space=0)
            _T(slide, x + 0.25, 3.9, 3.1, 0.45, "Step name", x_["title"], 16, D.PAPER, bold=True, face=D.DISPLAY_FONT, space=0)
            _T(slide, x + 0.25, 4.4, 3.1, 1.3, "Step line", x_["body"], 11, D.LIGHT, space=0)
        if s.get("subtitle"):
            _T(slide, 0.9, 6.25, 6, 0.3, "Sign off", s["subtitle"].upper(), 11, D.ACCENT, bold=True, face=mono, space=0)
    from . import deckstudio
    deckstudio._txt(slide, 11.6, 6.86, 0.9, 0.36, "Slide number", [str(n)], 10,
                    D.PAPER if mark_dark(s) and not (k == "hero" and has_art(s)) else D.MUTED,
                    anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT, space=0)


def deckstudio_lines(text, w, size):
    from . import deckstudio
    return deckstudio._wrap_lines(text, max(8, int(w / (size * D.TITLE_WIDTH) * 0.9)))
