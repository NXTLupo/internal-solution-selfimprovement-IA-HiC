"""The editable PowerPoint and the PDF of a visual artifact, laid out as slides (owner, 20 Nov: "keep the native output
... as you had them and only reformat the editable pptx version in a reformatted template").

The page a person reads on screen is unchanged. Its slides are the same checked data laid out again as 16:9 slides that
each do one job: a persona set gets an overview, a comparison and two slides per persona (who they are; what they do
and need), a journey an overview and one slide per phase, an architecture its zones, its connections, its weak points
and its changes, a competitive analysis its organizations, matrix, evidence, one case per slide and its gaps.

22 Nov, the owner: the persona and architecture slides were "illegible", with "text wrapping issues and illogical slide
breaks". The type was 9 to 10 points in PowerPoint and half of each slide was empty. The scale here is set for a room:
on the 1920 by 1080 stage 1 px is half a point, so body text is 28 px (14 pt), titles 60 px (30 pt), labels and table
text never under 22 px (11 pt). What goes on a slide is chosen by count and by length so it fits at that size; nothing
is cut inside a sentence, and what does not fit stays on the page. The condensed display face is used only for slide
titles; smaller headings use the body face, which PowerPoint substitutes without squeezing.

Each slide is a `section.stage`; the exporter reads it into native, editable text (the same path the decks use) and
the PDF is printed from the same slides.
"""
import html
import re

from . import deck


def e(s):
    return html.escape(re.sub(r"\s*\[S\d+\]", "", str(s or "")).strip(), quote=True)


def _clip(s, n):
    """Text that fits a budget: whole when it fits, else its leading whole sentences that fit, else its first sentence
    trimmed at a word with an ellipsis (22 Nov: a first sentence longer than the budget left a table cell or a card
    empty). A full stop after a capital ("U.S.") does not end a sentence."""
    s = " ".join(str(s or "").split())
    if len(s) <= n:
        return s
    kept = ""
    for part in re.split(r"(?<=[a-z0-9)\]'’”\"][.!?])\s+(?=[A-Z“\"])", s):
        if len(kept) + len(part) + 1 > n:
            break
        kept = (kept + " " + part).strip()
    if kept:
        return kept
    # One sentence longer than the budget. It ends at its last clause boundary inside the budget and closes as a
    # sentence; a mark of omission is never printed (24 Nov: two journey maps were marked "Needs review
    # (no_cut_sentences)" for it). With no boundary to end on it ends at a word, still without the mark.
    cut = s[:max(1, n - 1)]
    best = max((m.start() for m in re.finditer(r"[,;:]\s|\s(?:and|but|because|which|while|so that|when)\s", cut)), default=-1)
    if best >= int(n * 0.55):
        return cut[:best].rstrip(",;:- ") + "."
    cut = cut[:cut.rfind(" ")] if " " in cut else cut
    cut = re.sub(r"\s+(?:a|an|the|of|to|in|on|for|and|or|with|by|at|from|that|as)$", "", cut.rstrip(",;:- "))
    return cut + "."


def _whole(s, n):
    """Text whole when it fits n characters, else its first sentence when that fits, else "": for a line that may be
    left out rather than shown cut."""
    s = " ".join(str(s or "").split())
    if len(s) <= n:
        return s
    kept = ""                                 # the leading whole sentences that fit; "" when even the first does not
    for part in re.split(r"(?<=[a-z0-9)\]'’”\"][.!?])\s+(?=[A-Z“\"])", s):
        if len(kept) + len(part) + 1 > n:
            break
        kept = (kept + " " + part).strip()
    return kept


def _lead(s, n):
    """An optional line (a standfirst, a lead, a key point, a box's description) whole, or its leading whole sentences,
    within a little more than its budget; otherwise left out. Never cut with an ellipsis: 23 Nov, the scorecard caught
    an architecture slide whose 177-character standfirst ended "uneven learning…" against a budget of 170."""
    return _whole(s, int(n * 1.4))


def _fit(items, chars, most):
    """The leading items that fit a text budget, whole."""
    out, used = [], 0
    for it in items or []:
        s = re.sub(r"\s*\[S\d+\]", "", str(it or "")).strip()
        if not s:
            continue
        if out and (used + len(s) > chars or len(out) >= most):
            break
        if not out and len(s) > chars:
            s = _whole(s, int(chars * 1.25)) or _clip(s, chars)     # a first item a little long stays whole
        out.append(s)
        used += len(s)
    return out


def _ul(items, chars=420, most=4):
    got = _fit(items, chars, most)
    return "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in got) + "</ul>" if got else ""


def _name(title):
    """The publication's short name under a quote, whole: a long source title wraps under its panel in PowerPoint."""
    from . import illustrated
    t = " ".join(str(title or "").split())
    head = t.split(": ")[0]
    return head if ": " in t and len(head) <= 32 else illustrated._publication(t)


def _q(q, titles, chars=230, cls=""):
    if not isinstance(q, dict) or not str(q.get("text") or "").strip() or len(str(q["text"])) > chars:
        return ""
    text = " ".join(str(q["text"]).split()).strip('"' + chr(0x201c) + chr(0x201d))
    src = _name((titles or {}).get(q.get("source_id"), ""))
    return (f'<div class="quote {cls}"><p class="qt">{chr(0x201c)}{html.escape(text)}{chr(0x201d)}</p>'
            + (f'<p class="qc">{html.escape(src)}</p>' if src else "") + "</div>")


PAD = chr(0xa0) * 8                  # spare width after a label, measured into its text box


def _label(text):
    return f'<p class="k">{html.escape(text)}{PAD}</p>'


def _stage(kicker, title, body, kit, foot="", band=""):
    mark = f'<span class="mark">{kit["mark"]}</span>' if kit.get("mark") else f'<span>{html.escape(kit["name"])}</span>'
    if band:                                 # "label|text": the label is its own line, so PowerPoint keeps its bold capitals
        label, _, text = band.partition("|")
        band = f'<div class="band"><p class="bk">{label}{PAD}</p><p>{text}</p></div>' if text else f'<div class="band"><p>{label}</p></div>'
    return (f'<section class="stage"><div class="rail"><i></i></div><div class="main"><p class="kicker">{html.escape(kicker)}{PAD}</p>'
            f'<h1>{e(_clip(title, 110) or title)}</h1><div class="body">{body}</div>{band}'
            f'<div class="foot"><span>{html.escape(foot)}</span>{mark}</div></div></section>')


def _doc(title, stages, kit):
    return (f'<!doctype html><html lang="en" data-brand="{html.escape(kit["brand"])}"><head><meta charset="utf-8"><title>{e(title)}</title>'
            f'<style>{kit["fonts_css"]}\n{kit["css"]}\n{CSS}</style></head><body>{"".join(stages)}</body></html>')


def _col(name, inner, cls=""):
    return f'<div class="col {cls}">{_label(name)}{inner}</div>' if inner else ""


def _photo(p, cls=""):
    img = str((p or {}).get("image") or "")
    return f'<figure class="{cls}"><img src="{html.escape(img)}" alt=""></figure>' if img.startswith("data:image/") else ""


def _table(cols, rows, most=7, chars=150, cls="", widths=None):
    style = [f' style="width:{w}%"' for w in widths] if widths else [""] * len(cols)
    head = "".join(f"<th{style[i] if i < len(style) else ''}>{html.escape(str(c))}</th>" for i, c in enumerate(cols))
    body = ""
    for r in rows[:most]:
        cells = ""
        for c in r:
            if isinstance(c, tuple):                       # (text, class) for a coloured cell
                cells += f'<td class="{c[1]}">{_clip(e(c[0]), chars)}</td>'
            else:
                cells += f"<td>{_clip(e(c), chars)}</td>"
        body += f"<tr>{cells}</tr>"
    return f'<table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def _part(label, text, chars):
    """A labelled paragraph, or nothing when there is no text: a label with nothing under it reads as a mistake
    (22 Nov: a case study showed "What changed" over an empty space)."""
    body = _clip(e(text), chars)
    return f'{_label(label)}<p>{body}</p>' if body else ""


# ---- journey map -----------------------------------------------------------------------------------------------------
def _w(s, n):
    """Whole text, or its first sentence, or (only when even that is too long) the sentence trimmed at a word."""
    return _whole(s, n) or _clip(s, n)


def _t(s):
    """A sentence whole, without its source markers: the slides of a journey show everything the map shows."""
    return e(" ".join(str(s or "").split()))


def _rows(s, per_line):
    return max(1, -(-len(" ".join(str(s or "").split())) // max(1, per_line)))


def _groups(items, cost, budget):
    """The items in order, in groups whose summed cost fits the budget; a group always holds at least one."""
    out, cur, used = [], [], 0
    for it in items:
        c = cost(it)
        if cur and used + c > budget:
            out.append(cur)
            cur, used = [], 0
        cur.append(it)
        used += c
    if cur:
        out.append(cur)
    return out


_Y = {"very high": 12, "high": 30, "neutral": 50, "low": 70, "very low": 88}
BODY = 640                           # the height a slide's body can hold under a one-line title, in stage pixels


def _kind(p):
    hard = any(str(x.get("severity")).lower() == "high" for x in p.get("pains") or [] if isinstance(x, dict))
    return "truth" if str(p.get("moment_of_truth") or "").strip() else "friction" if hard else "plain"


def _curve(ph, at=None, tall=False):
    """The experience curve the map draws, for a slide: one line through a point per phase, the point of the phase in
    hand enlarged, and under each point the feeling in a word. Drawn by code from the same levels as the map."""
    n = len(ph) or 1
    pts = [_Y.get(str(p.get("level") or "neutral").lower(), 50) for p in ph]
    line = " ".join(f"{(i + 0.5) * 100 / n:.2f},{v}" for i, v in enumerate(pts))
    cols = f"grid-template-columns:repeat({n},minmax(0,1fr))"
    dots = "".join(f'<div class="cd"><span class="cdot k-{_kind(p)}{" on" if i == at else ""}" style="top:{pts[i]}%"></span></div>' for i, p in enumerate(ph))
    words = "".join(f'<p class="{"on" if i == at else ""}">{e(p.get("emotion"))}</p>' for i, p in enumerate(ph))
    return (f'<div class="curve{" tall" if tall else ""}"><div class="cw"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
            f'<line x1="0" y1="50" x2="100" y2="50" class="mid"/><polygon points="0,50 {line} 100,50" class="area"/><polyline points="{line}" class="path"/></svg>'
            f'<div class="cds" style="{cols}">{dots}</div></div><div class="cls" style="{cols}">{words}</div></div>')


def _chapter(kicker, title, sub, body, kit, big="", picture=""):
    """A chapter slide on the dark ground: where a business presentation pauses to say what comes next. With a
    picture (an illustration from the deck's pipeline, or the persona's photograph) it fills a panel on the right."""
    mark = f'<span class="mark">{kit["mark"]}</span>' if kit.get("mark") else f'<span>{html.escape(kit["name"])}</span>'
    pic = str(picture or "")
    art = f'<figure class="art"><img src="{html.escape(pic)}" alt=""></figure>' if pic.startswith("data:image/") else ""
    return (f'<section class="stage chapter{" pic" if art else ""}">{art}<div class="rail"><i></i></div><div class="main"><p class="kicker">{html.escape(kicker)}{PAD}</p>'
            + (f'<p class="big">{html.escape(big)}</p>' if big else "") + f'<h1>{e(_clip(title, 96) or title)}</h1>'
            + (f'<p class="sub">{sub}</p>' if sub else "") + f'<div class="body">{body}</div><div class="foot"><span></span>{mark}</div></div></section>')


def _cell(label, inner):
    return f'<div class="cell">{_label(label)}{inner}</div>' if inner else ""


def _jq(q, titles, cls=""):
    """A quote whole with its publication; a long one is set a little smaller, never left out."""
    if not isinstance(q, dict) or not str(q.get("text") or "").strip():
        return ""
    return _q(q, titles, 10 ** 6, (cls + (" long" if len(str(q["text"])) > 300 else "")).strip())


def _items(items, cls=""):
    got = [_t(x) for x in items or [] if str(x or "").strip()]
    return (f'<ul class="{cls}">' + "".join(f"<li>{x}</li>" for x in got) + "</ul>") if got else ""


def _evidence_cards(rows, titles, room):
    """Cards two to a row, in groups that fit a slide: a heading, a sentence, and the quote behind it when it is short
    enough to sit on a card (a longer quote is never trimmed; the card names its publication instead)."""
    cards = []
    for r in rows:
        q = r.get("quote")
        short = isinstance(q, dict) and 0 < len(str(q.get("text") or "")) <= 190
        src = _name((titles or {}).get((q or {}).get("source_id") if isinstance(q, dict) else "", "") or r.get("source_title") or "")
        body = (f'<h3>{_t(r.get("head"))}</h3>' if r.get("head") else "") + (f'<p>{_t(r.get("text"))}</p>' if r.get("text") else "")
        body += _jq(q, titles) if short else (f'<p class="from">{html.escape(src)}</p>' if src else "")
        cost = ((_rows(r.get("head"), 54) * 36 if r.get("head") else 0) + (_rows(r.get("text"), 74) * 34 if r.get("text") else 0)
                + (_rows(q.get("text"), 76) * 31 + 70 if short else 34) + 46)
        cards.append((f'<div class="card ev"><p class="num">{len(cards) + 1:02d}</p>{body}</div>', cost + 46, r))
    pairs = [cards[k:k + 2] for k in range(0, len(cards), 2)]
    return [["".join(c[0] for pr in g for c in pr), g[0][0][2]] for g in _groups(pairs, lambda pr: max(c[1] for c in pr) + 22, room)]


def _slice_note(key, ph):
    """One line under a slice of the map saying what stands out in it, read from the journey's own data."""
    names = lambda ps: ", ".join(_t(p.get("name")) for p in ps)
    if key == "slice0" and len(ph) >= 2 and str(ph[0].get("mindset") or "").strip() and str(ph[-1].get("mindset") or "").strip():
        return f"The mindset moves from {chr(0x201c)}{_t(ph[0].get('mindset'))}{chr(0x201d)} to {chr(0x201c)}{_t(ph[-1].get('mindset'))}{chr(0x201d)}"
    if key == "slice2":
        seen = {}
        for p in ph:
            for t in {str(x).strip().lower(): str(x).strip() for x in p.get("touchpoints") or [] if str(x).strip()}.values():
                seen.setdefault(t.lower(), [t, 0])[1] += 1
        again = [v[0] for v in seen.values() if v[1] >= 2][:3]
        return ("Touchpoints that return in more than one phase: " + ", ".join(e(x) for x in again)) if again else ""
    if key == "slice3":
        lv = [_Y.get(str(p.get("level") or "neutral").lower(), 50) for p in ph]
        if lv and min(lv) != max(lv):
            return (f"Highest in {names([p for p, v in zip(ph, lv) if v == min(lv)])}; lowest in {names([p for p, v in zip(ph, lv) if v == max(lv)])}")
        return ""
    if key == "slice4":
        high = [_t(x.get("pain")) for p in ph for x in p.get("pains") or [] if isinstance(x, dict) and str(x.get("severity") or "").lower() == "high"][:2]
        return ("High severity: " + "; ".join(high)) if high else ""
    return ""


def journey(j, sources, brand="nxt", context=None, art=None):
    """Every lane of the map, whole (2 Dec, owner: the slides kept a summary of the pain points and lost the mindset,
    what they do, the touchpoints, what goes well, the highs and lows and the quotes, and with them the map's visual
    aids). An overview with the persona's goals; the journey at a glance, with the experience curve; then for each
    phase what happens (mindset, touchpoints, every action), how it feels (the curve with this phase marked, the
    emotional read, the moment of truth, what goes well), the pain points (two to a slide, each with its severity,
    how often and its quote), and in their words beside where to act; then the pains that persist, the opportunities
    with what each addresses and its owner, and the sources. Nothing is trimmed: a lane too long for one slide
    continues on the next."""
    kit = deck.brand_kit(brand)
    titles = {s["id"]: " ".join(str(s.get("title") or "").split()) for s in sources}
    per = j.get("persona") if isinstance(j.get("persona"), dict) else {}
    # (2 Dec, owner: "get rid of the photorealism and stick to the illustrative line art style for all graphics") the
    # persona is shown as a line illustration from the deck's pipeline, never as a photograph
    per = dict(per, image=str((art or {}).get("persona") or "") if isinstance(art, dict) else "")
    ph = [p for p in j.get("phases") or [] if isinstance(p, dict)]
    n = len(ph) or 1
    cols = f"grid-template-columns:repeat({n},minmax(0,1fr))"
    photo = _photo(per)
    goals = _items(per.get("goals"))
    first = (f'<div class="who {"life" if photo else ""}">{photo}<div>{_label("The persona")}<h3>{e(per.get("name"))}</h3>'
             f'<p>{_t(per.get("who"))}</p>{_jq(per.get("quote"), titles)}</div></div>'
             + (f'<div class="col">{_label("What they are trying to do")}{goals}</div>' if goals else ""))
    who = str(per.get("name") or "").strip()
    # (2 Dec, owner: "more structure and narrative ... chapter slides/title slides for each phase, a summary of the phase
    # objectives, an intro to the personas, and more overall cohesion ... in the context of a business presentation")
    # A cover, what the journey shows and how the deck runs, the persona, the journey at a glance, a chapter slide before
    # each phase with its objective, mood, hardest pain and first action, and a chapter before the synthesis.
    art = art if isinstance(art, dict) else {}
    out = [_chapter("Journey map", j.get("title"), _t(j.get("standfirst")),
                    f'<p class="by">Following {e(who)} through {len(ph)} phases</p>' if who and ph else "", kit,
                    picture=str(per.get("image") or ""))]
    ctx = context if isinstance(context, dict) else {}
    cited_ids = {q.get("source_id") for q in [per.get("quote")] + [x.get("quote") for p in ph for x in (p.get("pains") or []) if isinstance(x, dict)]
                 + [q for p in ph for q in (p.get("quotes") or [])] if isinstance(q, dict)}
    found = [f for f in ctx.get("findings") or [] if isinstance(f, dict) and str(f.get("claim") or "").strip()]
    found.sort(key=lambda f: (f.get("source_id") not in cited_ids, str(f.get("claim_type") or "") != "SUPPORTED_FACT"))
    seen_src, top = set(), []
    for f in found:                              # the strongest findings, one a publication first
        if f.get("source_id") not in seen_src and len(top) < 6:
            seen_src.add(f.get("source_id"))
            top.append({"text": f.get("claim"), "quote": {"text": f.get("quote"), "source_id": f.get("source_id")}})
    from . import journeyart
    themes = journeyart.top_themes(ctx)              # the same themes, in the same order, as their illustrations
    themed = [{"head": t.get("name"), "text": t.get("insight"), "source_title": t.get("source_title"),
               "quote": {"text": t.get("quote"), "source_id": t.get("source_id")}} for t in themes]
    others = [x for x in ctx.get("personas") or [] if isinstance(x, dict) and str(x.get("name") or "").strip()][:6]
    agenda = ((["The evidence: what the research found" + (" and the themes the sources share" if themed else "")] if top or themed else [])
              + [f"Meet {who}" if who else "The persona", "The journey at a glance"]
              + [f"Phase {i:02d}: {' '.join(str(p.get('name') or '').split())}" for i, p in enumerate(ph, 1)]
              + ["Across the whole journey: the pains that persist", "Where to act, and who owns it"])
    finding = _t(j.get("takeaway")) or _t(j.get("standfirst"))
    out.append(_stage("The finding", j.get("title"),
                      '<div class="dense"><div class="cols c2">'
                      + _col("The finding", f'<p class="find">{finding}</p>' if finding else "")
                      + _col("Contents", '<ol class="agenda">' + "".join(f"<li>{e(x)}</li>" for x in agenda) + "</ol>") + "</div></div>", kit))
    # (2 Dec, owner: "you have all the research, themes, and persona materials to inform a more report like format")
    # The evidence chapter: what the engagement's research found and the themes its sources share, from the checked
    # findings and the themes already made in this engagement. No model is called; nothing is written here.
    if top or themed:
        out.append(_chapter("The evidence", (themed[0].get("head") if themed else "") or top[0].get("text"), _t(ctx.get("goal")),
                            '<p class="by">' + " and ".join(x for x in ("findings" if top else "", "the themes the sources share" if themed else "") if x).capitalize()
                            + ", each with its publication</p>", kit, picture=art.get("evidence", "")))
        for k, part in enumerate(_evidence_cards(top, titles, BODY + 70)):
            out.append(_stage("The evidence: findings" + (", continued" if k else ""), part[1].get("text"),
                              f'<div class="dense"><div class="grid2">{part[0]}</div></div>', kit))
        # (2 Dec, owner: "elegantly visualizing each theme") a slide a theme: its illustration, its name, what it
        # says and the quote that carries it. Without illustrations yet, the themes share card slides.
        if any(art.get(f"theme{n}") for n in range(1, len(themed) + 1)):
            for n, th in enumerate(themed, 1):
                pic = str(art.get(f"theme{n}") or "")
                fig = f'<figure><img src="{html.escape(pic)}" alt=""></figure>' if pic.startswith("data:image/") else ""
                out.append(_stage(f"The evidence: theme {n:02d} of {len(themed):02d}", th.get("head"),
                                  f'<div class="theme{"" if fig else " nofig"}">{fig}<div class="dense"><p class="num">{n:02d}</p><p class="find">{_t(th.get("text"))}</p>'
                                  f'<div class="col words">{_jq(th.get("quote"), titles)}</div></div></div>', kit))
        else:
            for k, part in enumerate(_evidence_cards(themed, titles, BODY + 70)):
                out.append(_stage("The evidence: themes" + (", continued" if k else ""), part[1].get("head") or part[1].get("text"),
                                  f'<div class="dense"><div class="grid2">{part[0]}</div></div>', kit))
        out.append(_chapter("The journey", _whole(j.get("standfirst"), 96) or j.get("title"), "",
                            '<p class="by">' + " · ".join(_t(p.get("name")) for p in ph) + "</p>", kit,
                            picture=str(per.get("image") or "")))
    out.append(_stage("The persona", _whole(per.get("who"), 110) or (f"Meet {who}" if who else "The persona"), f'<div class="dense">{first}</div>', kit))
    if others:
        cards = "".join(f'<div class="card deep"><h3>{_t(x.get("name"))}</h3><p>{_t(x.get("who"))}</p></div>' for x in others)
        out.append(_stage("The persona", "The wider set of personas in this engagement",
                          f'<div class="dense"><div class="grid{3 if len(others) > 4 else 2}">{cards}</div></div>', kit))
    strip = "".join(f'<div class="ph"><p class="n">Phase {i:02d}</p><h3>{_t(p.get("name"))}</h3><p class="w">{_t(p.get("window"))}</p></div>'
                    for i, p in enumerate(ph, 1))
    legend = ('<p class="legend"><span class="cdot k-truth"></span>Moment of truth' + PAD + '<span class="cdot k-friction"></span>Friction point' + PAD
              + '<span class="cdot k-plain"></span>Activity</p>')
    moods = [str(p.get("emotion") or "").strip().lower() for p in ph if str(p.get("emotion") or "").strip()]
    out.append(_stage("The journey at a glance", ("From " + " to ".join(moods)) if len(moods) > 1 else "How each phase feels",
                      f'<div class="glance"><div class="strip" style="{cols}">{strip}</div>{_curve(ph, tall=True)}{legend}</div>', kit,
                      e(_whole(j.get("standfirst"), 170))))
    from . import journeyart as _ja
    for key, title in _ja.SLICE_TITLES:          # the map itself, a lane group to a slide; the title says what the slice shows
        pic = str(art.get(key) or "")
        if pic.startswith("data:image/"):
            note = _slice_note(key, ph)
            out.append(_stage("The map", title.format(who=who or "the persona"),
                              f'<div class="mapfig"><div class="mapwin"><figure><img src="{html.escape(pic)}" alt=""></figure></div>'
                              + (f'<p class="mapnote">{note}</p>' if note else "") + "</div>", kit))
    for i, p in enumerate(ph, 1):
        name = p.get("name")
        tag = f"Phase {i:02d} of {len(ph):02d}"
        room = BODY - 70                             # an insight headline may run to two lines
        # the chapter slide: what the person is trying to do here, how the mood moves, the hardest part, the first move
        goal = str(p.get("goal") or "").strip()
        before = str(ph[i - 2].get("emotion") or "").strip() if i > 1 else ""
        now = str(p.get("emotion") or "").strip()
        mood = (f"From {before.lower()} to {now.lower()}" if before and now and before.lower() != now.lower() else now)
        hard = sorted([x for x in (p.get("pains") or []) if isinstance(x, dict) and str(x.get("pain") or "").strip()],
                      key=lambda x: {"high": 0, "medium": 1, "low": 2}.get(str(x.get("severity") or "").lower(), 3))
        firstact = next((x for x in p.get("opportunities") or [] if str(x or "").strip()), "")
        cells = (_cell("What they are trying to do", f"<p>{_t(goal)}</p>") if goal else
                 _cell("What they are thinking", f'<p>{chr(0x201c)}{_t(p.get("mindset"))}{chr(0x201d)}</p>' if str(p.get("mindset") or "").strip() else ""))
        cells += _cell("How it feels", (f'<p class="feel">{e(mood)}</p>' if mood else "") + (f'<p>{_t(p.get("reason"))}</p>' if str(p.get("reason") or "").strip() else ""))
        cells += _cell("The hardest part", f'<p>{_t(hard[0].get("pain"))}</p>' if hard else "")
        long = len(str(p.get("mindset") or goal)) + len(str(p.get("reason") or "")) + len(str(hard[0].get("pain")) if hard else "") + len(str(firstact))
        if not (art.get(f"phase{i}") and long > 470):     # beside a picture the column is narrow; the first move is on the phase's own "where to act" slide
            cells += _cell("Where to act first", f"<p>{_t(firstact)}</p>" if firstact else "")
        out.append(_chapter(f"Phase {i:02d} of {len(ph):02d}", name, _t(p.get("window")), f'<div class="cells">{cells}</div>', kit, big=f"{i:02d}",
                            picture=art.get(f"phase{i}", "")))
        # what happens: the mindset, the touchpoints and every action
        chips = "".join(f'<span class="chip">{_t(t)}</span>' for t in p.get("touchpoints") or [] if str(t or "").strip())
        top = ((f'<p class="mind">{chr(0x201c)}{_t(p.get("mindset"))}{chr(0x201d)}</p>' if str(p.get("mindset") or "").strip() else "")
               + (f'<div>{_label("Touchpoints")}<div class="chips">{chips}</div></div>' if chips else ""))
        used = (_rows(p.get("mindset"), 92) * 42 + 30 if str(p.get("mindset") or "").strip() else 0) + (130 if chips else 0)
        acts = [a for a in p.get("actions") or [] if str(a or "").strip()]
        pairs = [acts[k:k + 2] for k in range(0, len(acts), 2)]
        parts = _groups(pairs, lambda pr: max(_rows(x, 72) for x in pr) * 38 + 16, max(200, room - used - 60)) or [[]]
        for k, part in enumerate(parts):
            grid = "".join(f"<li>{_t(x)}</li>" for pr in part for x in pr)
            body = (top if k == 0 else "") + (f'<div class="col">{_label("What they do")}<ul class="two">{grid}</ul></div>' if grid else "")
            out.append(_stage(f"{tag} · {_t(name)}: what happens" + (", continued" if k else ""),
                              str(p.get("goal") or "").strip() or (acts[0] if acts else name), f'<div class="dense">{body}</div>', kit))
        # how it feels: the curve with this phase marked, the emotional read, the moment of truth, what goes well
        truth = (f'{_label("Moment of truth")}<p>{_t(p.get("moment_of_truth"))}</p>' if str(p.get("moment_of_truth") or "").strip() else "")
        feels = f'<p class="feel">{e(p.get("emotion"))}</p><p>{_t(p.get("reason"))}</p>'
        well = _items(p.get("highs"))
        left = 70 + _rows(p.get("reason"), 72) * 38 + 22 + (62 + _rows(p.get("moment_of_truth"), 72) * 38 if truth else 0)
        if truth and left > room - 250:          # a long read: the moment of truth moves under what goes well
            well = (well or "") + f'<div class="under">{truth}</div>'
        else:
            feels += truth
        out.append(_stage(f"{tag} · {_t(name)}: how it feels", ": ".join(x for x in (str(p.get("emotion") or "").strip(), str(p.get("reason") or "").strip()) if x) or name,
                          f'<div class="dense">{_curve(ph, at=i - 1)}<div class="cols c2">{_col("Emotional read", feels)}{_col("What goes well", well, "good")}</div></div>', kit))
        # the pain points, two to a slide, each whole
        pains = [x for x in (p.get("pains") or []) if isinstance(x, dict) and str(x.get("pain") or "").strip()]

        def pain(x):
            sev = str(x.get("severity") or "").strip().lower()
            return (f'<div class="col warn"><p class="pt">{_t(x.get("pain"))}</p>'
                    + (f'<p class="sev"><span class="pill s-{e(sev)}">{e(sev.capitalize())} severity{chr(0xa0) * 4}</span></p>' if sev else "")
                    + (f'<p class="freq">{_t(x.get("frequency"))}</p>' if str(x.get("frequency") or "").strip() else "")
                    + _jq(x.get("quote"), titles) + "</div>")

        def tall(x, w):                           # the height of one pain in a column w pixels wide
            q = x.get("quote") if isinstance(x.get("quote"), dict) else {}
            return (_rows(x.get("pain"), w / 10.8) * 40 + 58 + (_rows(x.get("frequency"), w / 8.4) * 31 + 8 if x.get("frequency") else 0)
                    + (_rows(q.get("text"), (w - 60) / (8.6 if len(str(q.get("text") or "")) > 300 else 9.7)) * 36 + 90 if q.get("text") else 0))
        if len(pains) == 3 and max(tall(x, 545) for x in pains) <= room - 20:
            sets = [pains]
        else:
            sets = []
            for k in range(0, len(pains), 2):
                pair = pains[k:k + 2]
                sets += [pair] if max(tall(x, 838) for x in pair) <= room - 20 else [[x] for x in pair]
        for k, group in enumerate(sets):
            cls = {1: "c1n", 2: "c2", 3: "c3"}[len(group)]
            out.append(_stage(f"{tag} · {_t(name)}: pain points" + (", continued" if k else ""), group[0].get("pain") or name,
                              f'<div class="dense"><div class="cols {cls}">{"".join(pain(x) for x in group)}</div></div>', kit))
        # in their words, beside where to act
        quotes = [q for q in p.get("quotes") or [] if isinstance(q, dict) and str(q.get("text") or "").strip()]
        opps = _items(p.get("opportunities"))
        qparts = _groups(quotes, lambda q: _rows(q.get("text"), 78) * 37 + 96, room - 60) or [[]]
        for k, part in enumerate(qparts):
            said = "".join(_jq(q, titles) for q in part)
            body = "".join(x for x in (_col("In their words", said, "words"), _col("Where to act", opps, "act") if k == 0 else "") if x)
            if body:
                both = bool(said) and bool(opps) and k == 0
                out.append(_stage(f"{tag} · {_t(name)}: in their words and where to act" + (", continued" if k else ""), firstact or name,
                                  f'<div class="dense"><div class="cols {"c2" if both else "c1"}">{body}</div></div>', kit))
    cross = [x for x in (j.get("overall_pains") or []) if isinstance(x, dict) and str(x.get("pain") or "").strip()]
    if cross or j.get("opportunities"):
        out.append(_chapter("Across the whole journey", _whole(j.get("takeaway"), 96) or j.get("title"), "",
                            '<p class="by">The pains that persist from phase to phase, then where to act and who owns it</p>', kit,
                            picture=art.get("close", "")))
    for k in range(0, len(cross), 4):
        cut = "".join(f'<div class="card warn"><h3>{_t(x.get("pain"))}</h3><p>{_t(x.get("why"))}</p></div>' for x in cross[k:k + 4])
        out.append(_stage("Across the whole journey: the pains that persist" + (", continued" if k else ""), cross[k].get("pain"),
                          f'<div class="dense"><div class="grid2">{cut}</div></div>', kit))
    acts = [x for x in (j.get("opportunities") or []) if isinstance(x, dict) and str(x.get("opportunity") or "").strip()]
    for k in range(0, len(acts), 4):
        opp = "".join(f'<div class="card deep"><h3>{_t(x.get("opportunity"))}</h3>'
                      + (f'<p><b>Addresses:</b> {_t(x.get("addresses"))}</p>' if str(x.get("addresses") or "").strip() else "")
                      + (f'<p><b>Owner:</b> {e(x.get("owner"))}</p>' if str(x.get("owner") or "").strip() else "") + "</div>" for x in acts[k:k + 4])
        last = k + 4 >= len(acts)
        out.append(_stage("Where to act" + (", continued" if k else ""), "Each persistent pain has an owner and a first move",
                          f'<div class="dense"><div class="grid2">{opp}</div></div>', kit,
                          band=("The takeaway|" + _t(j.get("takeaway"))) if last and str(j.get("takeaway") or "").strip() else ""))
    if acts:
        moves = "".join(_cell(e(x.get("owner")) or "Next step", f'<p>{_t(x.get("opportunity"))}</p>') for x in acts[:4])
        out.append(_chapter("Next steps", acts[0].get("opportunity"), "", f'<div class="cells">{moves}</div>', kit))
    cited = []
    for q in [per.get("quote")] + [x.get("quote") for p in ph for x in (p.get("pains") or []) if isinstance(x, dict)] + [q for p in ph for q in (p.get("quotes") or [])]:
        sid = q.get("source_id") if isinstance(q, dict) else None
        if sid in titles and titles[sid] and sid not in cited:
            cited.append(sid)
    for k in range(0, len(cited), 12):
        rows = "".join(f"<li>{e(titles[c])}</li>" for c in cited[k:k + 12])
        out.append(_stage("Sources", "The publications quoted" + (", continued" if k else ""),
                          f'<div class="dense"><ol class="srcs" start="{k + 1}">{rows}</ol></div>', kit))
    # the journey's slides carry their own class, so their heavier headlines do not change the other slide pages
    return _doc(j.get("title") or "Journey map", [s.replace('<section class="stage', '<section class="stage jd', 1) for s in out], kit)


# ---- persona set -----------------------------------------------------------------------------------------------------
_LEAN = {1: "Strongly: {low}", 2: "Leans: {low}", 3: "Between the two", 4: "Leans: {high}", 5: "Strongly: {high}"}


def _where(p, d):
    """Where a persona sits on a dimension, in words."""
    for pos in p.get("positions") or []:
        if isinstance(pos, dict) and str(pos.get("dimension") or "").strip().lower() == str(d.get("name") or "").strip().lower():
            try:
                v = max(1, min(5, int(round(float(pos.get("value"))))))
            except (TypeError, ValueError):
                return ""
            return _LEAN[v].format(low=str(d.get("low") or "low"), high=str(d.get("high") or "high"))
    return ""


def personas(doc, titles, brand="nxt"):
    kit = deck.brand_kit(brand)
    dims = [d for d in doc.get("dimensions") or [] if isinstance(d, dict) and str(d.get("name") or "").strip()][:5]
    people = [p for p in doc.get("personas") or [] if isinstance(p, dict) and str(p.get("name") or "").strip()][:4]
    n = len(people)
    cards = "".join(
        f'<div class="pcard">{_photo(p, "wide")}<p class="n">Persona {i:02d}</p><h3>{e(p.get("name"))}</h3>'
        f'<p>{e(_w(p.get("who"), 190 if n <= 3 else 130))}</p>'
        + (f'<p class="traits">{", ".join(e(t) for t in (p.get("traits") or [])[:3] if str(t).strip())}</p>' if p.get("traits") else "") + "</div>"
        for i, p in enumerate(people, 1))
    lead = f'<p class="lead">{e(_w(doc.get("standfirst"), 240))}</p>' if str(doc.get("standfirst") or "").strip() else ""
    out = [_stage("Personas", doc.get("title"), f'{lead}<div class="cols" style="grid-template-columns:repeat({n or 1},minmax(0,1fr))">{cards}</div>', kit)]
    if dims and people:
        rows = [[(d.get("name"), "strong")] + [_where(p, d) or "Not shown" for p in people] for d in dims]
        out.append(_stage("What separates one persona from the next", "Where each persona sits",
                          '<p class="lead">' + html.escape(" ".join(str(d.get("name")) + ": from " + str(d.get("low")) + " to " + str(d.get("high")) + "." for d in dims[:3])) + "</p>"
                          + _table(["Dimension"] + [str(p.get("name")) for p in people], rows, 5, 90, "grid"), kit))
    for i, p in enumerate(people, 1):
        photo = _photo(p, "tall")
        traits = ", ".join(e(t) for t in (p.get("traits") or [])[:4] if str(t).strip())
        tools = ", ".join(_fit(p.get("tools"), 90, 6))
        left = (photo or "") + _q(p.get("quote"), titles, 170)
        right = (f'<p class="lead">{_lead(e(p.get("who")), 240)}</p>' + (f'<p class="traits">{traits}</p>' if traits else "")
                 + f'{_label("Goals")}{_ul(p.get("goals"), 330, 3)}' + (f'{_label("Tools they use")}<p>{html.escape(tools)}</p>' if tools else ""))
        out.append(_stage(f"Persona {i:02d} of {n:02d}: who they are", p.get("name"),
                          f'<div class="cols c2p">{f"""<div class="col plain">{left}</div>""" if left else ""}<div class="col plain">{right}</div></div>', kit))
        imp = _fit(p.get("implications"), 170, 1)
        out.append(_stage(f"Persona {i:02d} of {n:02d}: what they do and need", p.get("name"),
                          f'<div class="cols c3">{_col("What they do", _ul(p.get("behaviours"), 330, 3))}{_col("What blocks them", _ul(p.get("frustrations"), 330, 3), "warn")}'
                          f'{_col("What they need", _ul(p.get("needs"), 330, 3))}</div>', kit,
                          band=("Design for this persona|" + html.escape(imp[0])) if imp else ""))
    return _doc(doc.get("title") or "Personas", out, kit)


# ---- competitive gap analysis ----------------------------------------------------------------------------------------
def org_summary(doc, org):
    """An organization's summary; when the model left it empty (22 Nov: San Jose State's card was blank), the first
    reason the matrix gives for one of its ratings, or what its case study says it did, with its citation."""
    if str(org.get("summary") or "").strip():
        return str(org["summary"])
    name = str(org.get("name") or "").strip().lower()
    for r in doc.get("matrix") or []:
        for c in (r.get("cells") or []) if isinstance(r, dict) else []:
            if isinstance(c, dict) and str(c.get("who") or "").strip().lower() == name and str(c.get("evidence") or "").strip() \
                    and str(c.get("rating") or "").lower() in ("leads", "on par", "behind"):
                return str(c["evidence"])
    for c in doc.get("case_studies") or []:
        if isinstance(c, dict) and str(c.get("organization") or "").strip().lower() == name and str(c.get("what_they_did") or "").strip():
            return str(c["what_they_did"])
    return ""


_RATE = {"leads": ("Leads", "r-lead"), "on par": ("On par", "r-par"), "behind": ("Behind", "r-behind")}   # never "lead": .lead is the standfirst style


def competitive(doc, titles, brand="nxt"):
    kit = deck.brand_kit(brand)
    subj = doc.get("subject") if isinstance(doc.get("subject"), dict) else {}
    comps = [c for c in doc.get("competitors") or [] if isinstance(c, dict) and str(c.get("name") or "").strip()][:5]
    names = [str(subj.get("name") or "The subject")] + [str(c.get("name")) for c in comps]
    out = [_stage("Competitive gap analysis", doc.get("title"),
                  (f'<p class="lead">{_lead(e(doc.get("standfirst")), 220)}</p>' if _lead(e(doc.get("standfirst")), 220) else "")
                  + _col("The points to take away", _ul(doc.get("takeaways"), 560, 4), "wide"), kit)]
    who = "".join(f'<div class="card {"deep" if i == 0 else ""}"><p class="n">{e("Whose position this is" if i == 0 else (c.get("kind") or "Compared with"))}</p>'
                  f'<h3>{e(c.get("name") or names[0])}</h3><p>{e(_w(org_summary(doc, c), 240))}</p></div>' for i, c in enumerate([subj] + comps))
    out.append(_stage("Who is compared", "The subject and the organizations it is compared with", f'<div class="grid3">{who}</div>', kit))
    rows = []
    for r in doc.get("matrix") or []:
        if isinstance(r, dict) and str(r.get("capability") or "").strip():
            by = {str(c.get("who") or "").strip().lower(): c for c in r.get("cells") or [] if isinstance(c, dict)}
            rows.append([(r["capability"], "strong")] + [_RATE.get(str((by.get(n.lower()) or {}).get("rating")).lower(), ("Not shown", "r-none")) for n in names])
    for k in range(0, len(rows), 6):
        out.append(_stage("Capability by capability", "Where each one stands", _table(["Capability"] + names, rows[k:k + 6], 6, 60, "grid matrix"), kit))
    # the matrix says who leads; this table says why, one rating to a row with what its source shows (owner, 20 Nov:
    # "Tables must be used with evidence")
    proof = []
    for r in doc.get("matrix") or []:
        for c in (r.get("cells") or []) if isinstance(r, dict) else []:
            rating = str((c or {}).get("rating") or "").lower() if isinstance(c, dict) else ""
            if rating in _RATE and str(c.get("evidence") or "").strip():
                ids = re.findall(r"\[(S\d+)\]", str(c["evidence"]))
                src = _name(titles.get(ids[0], "")) if ids and isinstance(titles, dict) else ""
                proof.append([(r.get("capability"), "strong"), c.get("who"), _RATE[rating], c["evidence"], src])
    for k in range(0, len(proof), 3):
        out.append(_stage("The evidence behind each rating", "Why each one is rated as it is",
                          _table(["Capability", "Organization", "Rating", "What the source shows", "Source"], proof[k:k + 3], 3, 340, "grid",
                                 [14, 14, 8, 43, 21]), kit))       # a web address in Source needs the room
    cases = [c for c in doc.get("case_studies") or [] if isinstance(c, dict) and str(c.get("organization") or "").strip()]
    for k, c in enumerate(cases, 1):
        left = (_part("What they did", c.get("what_they_did"), 220) + _part("What changed", c.get("what_changed"), 200)
                + _part("What transfers", c.get("what_transfers"), 200))
        quote = _q(c.get("quote"), titles, 260, "big")
        out.append(_stage(f"Case study {k:02d} of {len(cases):02d}", c["organization"],
                          f'<div class="cols {"c2w" if quote else "c1"}"><div class="col plain">{left}</div>' + (f'<div class="col plain">{quote}</div>' if quote else "") + "</div>", kit))
    gaps = [[(g.get("gap"), "strong"), g.get("today"), g.get("leaders_do"), g.get("close_it_by"), str(g.get("priority") or "").capitalize()]
            for g in doc.get("gaps") or [] if isinstance(g, dict) and str(g.get("gap") or "").strip()]
    # whole sentences: a gap's cells run long, so three rows a slide when they are short and two when any is long
    per = 3 if all(len(str(c[0] if isinstance(c, tuple) else c)) <= 170 for g in gaps for c in g) else 2
    for k in range(0, len(gaps), per):
        out.append(_stage("What to close", "The gaps, in the order to close them",
                          _table(["Gap", "Where the subject is today", "What the leaders do", "How to close it", "When"], gaps[k:k + per], per, 260, "grid",
                                 [15, 25, 25, 27, 8]), kit))
    return _doc(doc.get("title") or "Competitive gap analysis", out, kit)


# ---- architecture ----------------------------------------------------------------------------------------------------
def architecture(doc, titles, brand="nxt"):
    kit = deck.brand_kit(brand)
    zones = [z for z in doc.get("zones") or [] if isinstance(z, dict) and str(z.get("name") or "").strip()][:5]
    comps = [c for c in doc.get("components") or [] if isinstance(c, dict) and str(c.get("name") or "").strip()]
    zhtml = ""
    for z in zones:
        mine = [c for c in comps if str(c.get("zone") or "").strip().lower() == str(z["name"]).strip().lower()][:5]
        brief = len(mine) > 3 or len(zones) > 4               # many boxes: names only, so every box stays readable
        boxes = "".join(f'<div class="box"><h3>{e(c.get("name"))}</h3>' + ("" if brief or not _lead(e(c.get("does")), 70) else f'<p>{_lead(e(c.get("does")), 70)}</p>') + "</div>" for c in mine)
        role = _whole(z.get("role"), 120)
        zhtml += f'<div class="zone"><p class="n">{e(z["name"])}</p>' + (f'<p class="w">{e(role)}</p>' if role else "") + f'<div class="stack">{boxes}</div></div>'
    out = [_stage("Architecture", doc.get("title"), f'<div class="zones" style="grid-template-columns:repeat({len(zones) or 1},minmax(0,1fr))">{zhtml}</div>', kit,
                  _lead(e(doc.get("standfirst")), 170))]
    flows = [[(f.get("source"), "strong"), f.get("target"), f.get("carries")] for f in doc.get("flows") or [] if isinstance(f, dict) and str(f.get("source") or "").strip()]
    for k in range(0, len(flows), 9):
        out.append(_stage(f"Every connection{f' ({k // 9 + 1} of {(len(flows) + 8) // 9})' if len(flows) > 9 else ''}", "What each system sends, and to which",
                          _table(["From", "To", "What moves"], flows[k:k + 9], 9, 90, "grid", [30, 30, 40]), kit))
    fails = "".join(f'<div class="col warn">{_label("Weak point")}' + (f'<p class="small where">{e(_whole(x.get("where"), 110))}</p>' if _whole(x.get("where"), 110) else "")
                    + f'<h3>{e(_w(x.get("what_fails"), 170))}</h3>'
                    + (f'<p><b>Who it hurts:</b> {e(_whole(x.get("who_it_hurts"), 170))}</p>' if _whole(x.get("who_it_hurts"), 170) else "")
                    + f'{_q(x.get("quote"), titles, 230)}</div>' for x in (doc.get("failures") or [])[:3] if isinstance(x, dict))
    if fails:
        out.append(_stage("Where it fails the people who use it", "The weak points", f'<div class="cols c3">{fails}</div>', kit))
    tgt = "".join(f'<div class="card deep"><h3>{e(_w(x.get("change"), 200))}</h3><p>Owner: {e(x.get("owner"))}</p></div>' for x in (doc.get("target") or [])[:4] if isinstance(x, dict))
    if tgt:
        out.append(_stage("What to change, and who owns it", "The changes to make", f'<div class="grid2">{tgt}</div>', kit))
    return _doc(doc.get("title") or "Architecture", out, kit)


# ---- any other document ----------------------------------------------------------------------------------------------
def document(doc, label, titles, brand="nxt"):
    kit = deck.brand_kit(brand)
    out = [_stage(label, doc.get("title"), (f'<p class="lead">{_lead(e(doc.get("standfirst")), 220)}</p>' if _lead(e(doc.get("standfirst")), 220) else "")
                  + _col("The points to take away", _ul(doc.get("takeaways"), 560, 4), "wide"), kit)]
    for i, s in enumerate(doc.get("sections") or [], 1):
        if not isinstance(s, dict):
            continue
        quotes = "".join(_q(q, titles, 240, "big") for q in (s.get("quotes") or [])[:1])
        paras = "".join(f"<p>{html.escape(x)}</p>" for x in _fit(s.get("paragraphs"), 560 if quotes else 820, 3))
        key = f'<p class="lead">{_lead(e(s.get("key_point")), 170)}</p>' if _lead(e(s.get("key_point")), 170) else ""
        out.append(_stage(f"{label} {i:02d}", s.get("heading"), key + f'<div class="cols {"c2w" if quotes else "c1"}"><div class="col plain">{paras}</div>'
                          + (f'<div class="col plain">{quotes}</div>' if quotes else "") + "</div>", kit))
        t = s.get("table") or {}
        cols = [c for c in t.get("columns") or [] if str(c).strip()][:5]
        rows = [list(r)[:len(cols)] for r in t.get("rows") or [] if isinstance(r, list)]
        for k in range(0, len(rows) if cols else 0, 6):
            out.append(_stage(f"{label} {i:02d}", s.get("heading"), _table(cols, rows[k:k + 6], 6, 120, "grid"), kit))
    return _doc(doc.get("title") or label, out, kit)


CSS = """
*{box-sizing:border-box}html,body{margin:0;padding:0;background:var(--paper,#FFFFFF)}
.stage{width:1920px;height:1080px;overflow:hidden;display:grid;grid-template-columns:46px 1fr;font-family:var(--font-body);color:var(--ink);background:var(--paper,#FFFFFF);page-break-after:always;break-after:page}
.rail{background:var(--rail);position:relative}.rail i{position:absolute;left:14px;top:62px;width:18px;height:18px;background:var(--accent)}
.main{display:grid;grid-template-rows:auto auto minmax(0,1fr) auto auto;padding:52px 84px 34px 74px;min-height:0;min-width:0}
/* 1 px here is half a point in PowerPoint. Labels are one short line; every block keeps room beneath it, so a line that
   wraps a little wider in PowerPoint's substitute face lands in space and not on the next block. */
.kicker{margin-bottom:30px!important}
.kicker,.k,.n{font:600 20px/1.3 var(--font-body);letter-spacing:.06em;text-transform:uppercase;color:var(--deep);margin:0 0 14px;white-space:nowrap;display:block;width:100%}
h1{font:600 60px/1.14 var(--font-display);margin:0;max-width:1640px;text-transform:var(--title-transform)}
h3{font:600 30px/1.22 var(--font-body);margin:0 0 12px;padding-right:4%}
p{font:400 28px/1.38 var(--font-body);margin:0 0 22px;padding-right:5%}
.body{min-height:0;padding-top:34px;display:grid;align-content:start;gap:26px}
.lead{font-size:30px;line-height:1.36;color:var(--muted);max-width:1560px;margin:0}
.small{font-size:22px;color:var(--muted);margin:0}
.cols{display:grid;gap:40px;min-height:0;align-items:start}.c2{grid-template-columns:repeat(2,minmax(0,1fr))}.c3{grid-template-columns:repeat(3,minmax(0,1fr))}
.c1{grid-template-columns:minmax(0,1400px)}.c2w{grid-template-columns:minmax(0,1.25fr) minmax(0,1fr)}.c2p{grid-template-columns:600px minmax(0,1fr);gap:56px}
.col{border-top:5px solid var(--deep);padding-top:18px;min-width:0}.col.warn{border-top-color:var(--warn)}.col.plain{border-top:0;padding-top:0}.col.wide{max-width:1500px}
ul{margin:0 0 26px;padding-left:30px;display:grid;gap:18px}li{font:400 28px/1.36 var(--font-body);padding-right:5%}
.quote{margin:6px 0 0;padding:18px 22px;background:var(--panel);border-left:6px solid var(--cool)}
.quote .qt{font:italic 400 26px/1.4 var(--font-body);margin:0 0 18px;padding-right:6%}
.quote.big .qt{font-size:32px;line-height:1.36}
.quote .qc{font:400 20px/1.3 var(--font-body);color:var(--muted);margin:0;white-space:nowrap}
.stack{display:grid;gap:16px}.grid2{display:grid;gap:22px;grid-template-columns:repeat(2,minmax(0,1fr))}.grid3{display:grid;gap:22px;grid-template-columns:repeat(3,minmax(0,1fr))}
.card{border:2px solid var(--line);border-left:7px solid var(--accent);padding:18px 22px;border-radius:3px;min-width:0}.card.deep{border-left-color:var(--deep)}
.card p{font-size:26px;margin:0 0 6px}.card h3{font-size:28px}
.pcard{min-width:0}.pcard h3{font-size:32px}.pcard p{font-size:26px;margin-bottom:14px}
figure{margin:0 0 18px;border-radius:4px;overflow:hidden;border-bottom:6px solid var(--accent)}figure img{display:block;width:100%;height:100%;object-fit:cover}
figure.wide{aspect-ratio:16/9}figure.tall{aspect-ratio:4/3}
.traits{font-weight:600;color:var(--deep)}
.sev{font-size:22px;color:var(--muted);margin:0 0 10px}.feel{font:600 32px/1.2 var(--font-body);color:var(--deep);margin:0 0 10px}.pt{font-weight:600;margin:0 0 6px}
.pn+.pn{margin-top:18px;padding-top:16px;border-top:2px dashed var(--line)}
.who{display:grid;grid-template-columns:minmax(0,1fr);gap:36px;align-items:center}.who.life{grid-template-columns:400px minmax(0,1fr)}.who figure{aspect-ratio:3/2;margin:0}
.strip{display:grid;gap:16px}.ph{background:var(--rail);color:#FFFFFF;border-top:6px solid var(--accent);padding:18px 20px;border-radius:3px;min-width:0}
.ph .n{color:var(--accent);margin-bottom:10px}.ph h3{font-size:26px;color:#FFFFFF}.ph p{font-size:22px;margin:0 0 10px;color:#FFFFFF}.ph .w{opacity:.8}.ph .feel{font-size:26px;color:var(--accent);margin:0}
.zones{display:grid;gap:28px;min-height:0;align-items:start}.zone .n{white-space:normal}.where{margin-bottom:12px}.zone{border:3px dashed var(--deep);border-radius:6px;padding:18px;min-width:0}.zone .w{font-size:22px;color:var(--muted);margin-bottom:16px}
.box{background:#FFFFFF;border:2px solid var(--line);border-left:7px solid var(--accent);padding:12px 16px;border-radius:3px}.box h3{font-size:26px;margin:0 0 6px}.box p{font-size:24px;margin:0}
table{border-collapse:collapse;width:100%;table-layout:fixed}th,td{overflow-wrap:break-word;word-break:break-word;font:400 24px/1.32 var(--font-body);text-align:left;vertical-align:top;padding:14px 16px;border-bottom:2px solid var(--line)}
th{font-weight:600;font-size:22px;background:var(--panel)}td.strong{font-weight:600}
td.r-lead{color:var(--deep);font-weight:600}td.r-behind{color:var(--warn);font-weight:600}td.r-par{color:var(--ink)}td.r-none{color:var(--muted)}
.band{margin-top:22px;background:var(--accent);padding:20px 28px;border-radius:3px}.band p{font:400 26px/1.35 var(--font-body);color:var(--on-accent,var(--ink));margin:0}.band .bk{font:600 20px/1.3 var(--font-body);text-transform:uppercase;letter-spacing:.06em;margin:0 0 8px;white-space:nowrap}
.foot{display:flex;justify-content:space-between;align-items:center;gap:24px;margin-top:16px;font:400 20px/1.3 var(--font-body);color:var(--muted)}
.foot .mark{height:26px;display:inline-flex;color:var(--ink);flex:none}.foot .mark svg{height:26px;width:auto}
"""

# the journey map's slides (2 Dec): denser text, the experience curve, chips and severity pills
JOURNEY_CSS = """
.stage.chapter{background:var(--rail);color:#FFFFFF}.chapter .rail{background:var(--accent)}.chapter .rail i{background:var(--rail)}
.chapter .main{display:flex;flex-direction:column}.chapter .body{flex:1 1 auto}
.chapter .kicker{color:var(--accent)}.chapter h1{color:#FFFFFF;font-size:76px;max-width:1500px}
.chapter .big{font:600 150px/1 var(--font-display);color:var(--accent);margin:0 0 6px;padding:0}
.chapter .sub{font:400 32px/1.36 var(--font-body);color:#FFFFFF;opacity:.86;margin:22px 0 0;max-width:1400px}
.chapter .by{font:400 26px/1.36 var(--font-body);color:var(--accent);margin:0}
.chapter .foot .mark{color:#FFFFFF}
.cells{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px 44px;align-content:start}
.cell{border-top:4px solid var(--accent);padding-top:14px;min-width:0}.cell .k{color:var(--accent);margin-bottom:8px}
.cell p{font:400 25px/1.36 var(--font-body);color:#FFFFFF;margin:0 0 6px}.cell .feel{font:600 30px/1.2 var(--font-body);color:#FFFFFF;margin:0 0 6px}
.find{font:400 34px/1.36 var(--font-body)!important;margin:0}
.jd h1{font-weight:800;font-size:58px;line-height:1.1;letter-spacing:-.01em}
.jd.chapter h1{font-weight:800;font-size:92px;line-height:1.03;letter-spacing:-.015em;max-width:1560px}
.jd.chapter.pic h1{font-size:72px}
/* a brand whose kit carries one weight (Northeastern's Lato) still gets a heavy headline: the stroke thickens the
   letters on the page and in the PDF; PowerPoint sets the same words bold */
.jd h1{-webkit-text-stroke:1px currentColor}.jd.chapter h1{-webkit-text-stroke:2.4px currentColor}.jd.chapter .big{-webkit-text-stroke:3px currentColor}
/* (2 Dec, owner: "there should be no red text on black. Make that text white!") every word on a dark ground is white;
   the accent stays in rules and bars only */
.jd.chapter .kicker,.jd.chapter .by,.jd.chapter .big,.jd .cell .k,.jd .ph .n,.jd .ph .feel{color:#FFFFFF!important}
.jd.chapter .kicker,.jd .cell .k{opacity:.86}.jd.chapter .by{font-size:28px;opacity:.9}
.stage{position:relative}
.chapter .art{position:absolute;right:0;top:0;width:700px;height:1080px;margin:0;border:0;border-radius:0;overflow:hidden;background:#FFFFFF}
.chapter .art img{display:block;width:100%;height:100%;object-fit:cover}
.chapter.pic .main{padding-right:760px}.chapter.pic h1{font-size:62px}.chapter.pic .cells{grid-template-columns:minmax(0,1fr);gap:16px}
.chapter.pic .big{font-size:96px}.chapter.pic .cell p{font-size:22px}.chapter.pic .cell .feel{font-size:26px}.chapter.pic .sub{margin-top:12px;font-size:28px}.chapter.pic .body{padding-top:22px}.chapter.pic .foot .mark{visibility:hidden}
.glance .strip{gap:0}.glance .ph{clip-path:polygon(0 0,calc(100% - 30px) 0,100% 50%,calc(100% - 30px) 100%,0 100%,30px 50%);padding:18px 44px 18px 52px;border-top:0;border-radius:0}
.glance .ph:first-child{clip-path:polygon(0 0,calc(100% - 30px) 0,100% 50%,calc(100% - 30px) 100%,0 100%);padding-left:26px}
.mapfig{display:grid;gap:18px}.mapwin{background:var(--panel);border-radius:10px;padding:26px 34px;display:flex;justify-content:center}
.mapwin figure{margin:0;border:0;border-radius:8px;overflow:hidden;background:#FFFFFF;box-shadow:0 10px 28px rgba(13,13,13,.13);max-height:520px;display:flex}
.mapwin img{display:block;max-width:100%;max-height:520px;width:auto;height:auto;object-fit:contain}
.mapnote{font:400 26px/1.36 var(--font-body)!important;margin:0!important;padding:2px 0 2px 18px;border-left:6px solid var(--accent);color:var(--ink);max-width:1560px}
.card.ev{background:var(--panel);border:0;border-top:6px solid var(--accent);border-radius:0}.card .num{font:600 40px/1 var(--font-display)!important;color:var(--deep);margin:0 0 10px!important}
.card.ev .quote{background:#FFFFFF}
.col.words .quote{background:var(--rail);border-left:8px solid var(--accent);padding:20px 24px}.col.words .quote .qt{color:#FFFFFF}.col.words .quote .qc{color:#FFFFFF;opacity:.8}
.col.words .quote+.quote{margin-top:14px}
.theme{display:grid;grid-template-columns:520px minmax(0,1fr);gap:56px;align-items:start}.theme.nofig{grid-template-columns:minmax(0,1100px)}
.theme figure{margin:0;height:610px;border:0;border-bottom:8px solid var(--accent);border-radius:4px;overflow:hidden}.theme figure img{width:100%;height:100%;object-fit:cover}
.theme .num{font:600 64px/1 var(--font-display)!important;color:var(--accent);margin:0!important}.theme .col.words{border-top:0;padding-top:0}
.card.ev{border-left-color:var(--cool)}.dense .card.ev p{font-size:25px}.dense .card .from{font-size:21px;color:var(--muted);margin:6px 0 0}
.dense .card .quote{margin-top:10px;padding:12px 16px}.dense .card .quote .qt{font-size:23px;margin-bottom:8px}
ol.agenda{margin:0;padding-left:44px;display:grid;gap:10px}ol.agenda li{font:400 26px/1.32 var(--font-body)}
.dense{display:grid;gap:24px;align-content:start;min-height:0}
.dense p,.dense li{font-size:28px;line-height:1.36}.dense ul{gap:14px;margin:0}
.dense h3{font-size:28px}
.dense .quote .qt{font-size:26px;margin-bottom:12px}.dense .quote.long .qt{font-size:23px;line-height:1.36}.dense .quote .qc{white-space:normal;font-size:20px}
ul.two{grid-template-columns:repeat(2,minmax(0,1fr));column-gap:44px}
.mind{font:italic 400 30px/1.36 var(--font-body)!important;color:var(--deep);margin:0;max-width:1640px}
.chips{display:flex;gap:10px;flex-wrap:wrap}.chip{border:2px solid var(--line);border-radius:99px;padding:6px 18px;font:400 22px/1.3 var(--font-body);background:var(--panel);white-space:nowrap}
.col.good{border-top-color:var(--success)}.col.act{border-top-color:var(--deep)}
.cols.c1n{grid-template-columns:minmax(0,1100px)}
.pill{display:inline-block;border-radius:99px;padding:5px 26px 5px 20px;border:2px solid var(--line);font:600 20px/1.5 var(--font-body);color:var(--ink);background:var(--panel)}
.pill.s-high{background:color-mix(in srgb,var(--warn) 22%,#FFFFFF);border-color:var(--warn)}
.dense .sev{margin:0 0 8px}.dense .freq{font-size:23px;color:var(--muted);margin:0 0 6px}.dense .pt{font-size:29px;margin:0 0 10px}.under{margin-top:8px}.cols.c3{gap:34px}
.card.warn{border-left-color:var(--warn)}.dense .card p{font-size:25px;line-height:1.36;margin:0 0 6px}.dense .card h3{font-size:28px}
.glance{display:grid;gap:22px;align-content:start}.glance .ph h3{font-size:26px;margin:0 0 8px}.glance .ph .w{margin:0}
.curve .cw{position:relative;height:130px;border-radius:4px;background:linear-gradient(to bottom,color-mix(in srgb,var(--success) 14%,#FFFFFF),#FFFFFF 50%,color-mix(in srgb,var(--warn) 15%,#FFFFFF))}
.curve.tall .cw{height:330px}
.cw svg{position:absolute;inset:0;width:100%;height:100%}
.cw .mid{stroke:var(--line);stroke-width:2;stroke-dasharray:8 8;vector-effect:non-scaling-stroke}
.cw .path{fill:none;stroke:var(--rail);stroke-width:5;vector-effect:non-scaling-stroke}
.cw .area{fill:color-mix(in srgb,var(--accent) 22%,transparent)}
.cds{position:absolute;inset:0;display:grid}.cd{position:relative}
.cdot{position:absolute;left:50%;transform:translate(-50%,-50%);box-sizing:border-box;width:24px;height:24px;border-radius:50%;background:#FFFFFF;border:4px solid var(--rail)}
.cdot.k-truth{background:var(--rail);border-color:var(--accent)}.cdot.k-friction{background:var(--warn);border-color:var(--warn)}
.cdot.on{width:40px;height:40px;box-shadow:0 0 0 9px color-mix(in srgb,var(--accent) 38%,transparent)}
.cls{display:grid;margin-top:10px}.cls p{font:600 23px/1.25 var(--font-body)!important;text-align:center;margin:0;padding:0 8px;color:var(--muted)}.cls p.on{color:var(--deep)}
.curve.tall .cls p{font-size:28px!important;color:var(--deep)}
.legend{display:flex;align-items:center;gap:12px;font:400 22px/1.3 var(--font-body)!important;color:var(--muted);margin:0}
.legend .cdot{position:static;transform:none;flex:none;display:inline-block}
ol.srcs{margin:0;padding-left:44px;display:grid;gap:10px}ol.srcs li{font:400 23px/1.34 var(--font-body)}
figure.whole{margin:0;height:100%;display:flex;align-items:center;justify-content:center;min-height:0}figure.whole img{max-width:100%;max-height:800px;object-fit:contain}
"""
CSS = CSS + JOURNEY_CSS


# ---- a diagram's report deck (3 Dec 2026, owner: an architecture map, org chart, service blueprint or technology audit
# is a diagram, and it downloads as a report deck) ----------------------------------------------------------------------
REPORT_FAMILIES = ("architecture", "org-chart", "blueprint", "systems-map")
_PART = {"org-chart": "Level", "systems-map": "Tier", "architecture": "Layer"}


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def _said(it):
    ev = (it.get("evidence") or [{}])[0]
    return {"text": ev.get("quote"), "source_id": "s"}, {"s": ev.get("title", "")}


def diagram_report(out, brand="nxt", picture_uri=""):
    """The slides that follow a diagram: one for each layer, level or tier (one for each step of a service blueprint),
    every box with what the material says about it and a sentence quoted from its passage. The title of each slide is
    a checked sentence from that part (a detail with no figure in it), else the diagram's heading. With picture_uri the
    diagram itself comes first, as the PDF's first page; the PowerPoint draws that slide natively from the spec."""
    kit = deck.brand_kit(brand)
    s = (out.get("sections") or [{}])[0]
    fam, items = s.get("family"), s.get("items") or []
    stages = []
    if picture_uri:
        stages.append(_stage(s.get("spec", {}).get("kicker") or "Diagram", s.get("heading") or out.get("title"),
                             f'<figure class="whole"><img src="{html.escape(picture_uri)}" alt=""></figure>', kit))
    if fam == "blueprint":
        steps = [it for it in items if str(it.get("group")).lower() == "step"]
        for n, st in enumerate(steps, 1):
            def lane(name):
                return [it["label"] for it in items if str(it.get("group")).lower() == name and _norm(it.get("value")) == _norm(st["label"])]
            cols = "".join(_col(title, _ul(lane(name), 240, 3)) for name, title in (
                ("frontstage", "What the customer sees"), ("backstage", "What staff do out of sight"),
                ("support", "Systems and processes behind it"), ("pain", "Where it breaks")))
            q, titles = _said(st)
            stages.append(_stage(f"Step {n} of {len(steps)}", st["label"],
                                 f'<div class="cols c2w"><div class="grid2">{cols}</div><div class="col plain">{_q(q, titles, 230, "big")}</div></div>', kit))
    else:
        groups = list(dict.fromkeys(it.get("group") for it in items if it.get("group")))
        for g in groups[:5]:
            mine = [it for it in items if it.get("group") == g][:5]
            pick = sorted(mine, key=lambda it: -len({e.get("pointer") for e in it.get("evidence") or []}))
            title = next((it["detail"] for it in pick if it.get("detail") and not re.search(r"\d", it["detail"])), "") or s.get("heading") or out.get("title")
            rows = []
            for it in mine:
                q = ((it.get("evidence") or [{}])[0].get("quote") or "").strip()
                src = _name((it.get("evidence") or [{}])[0].get("title", ""))
                rows.append([(it["label"], "strong"), it.get("detail") or "", f"{chr(0x201c)}{q}{chr(0x201d)} ({src})" if q else ""])
            stages.append(_stage(f"{_PART.get(fam, 'Part')}: {g}", title,
                                 _table(["Name", "What it does", "In the source's words"], rows, 5, 170, "grid", [22, 36, 42]), kit))
    return _doc(out.get("title") or "Diagram", stages, kit)
