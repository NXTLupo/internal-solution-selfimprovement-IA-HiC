"""The local journey map: the standalone Journey Mapper's method in steps, quotes checked by code, a drawn curve."""
import json
import os

from ia_next import artifacts, journeymap, providers

SOURCES = [{"id": "S1", "title": "r/college: Tips for syllabus week", "url": "", "text": "I read the syllabus twice before I open the chatbot. Honestly the rule is different in every class I take."},
           {"id": "S2", "title": "Higher Ed Dive: How to navigate AI adoption", "url": "", "text": "Students said they were never told how to disclose what the tool did. Faculty asked for examples."}]
PHASES = [{"name": "Reading the course rule", "window": "The first week of term", "mindset": "I need to know what I am allowed to do.", "level": "low", "emotion": "Wary", "reason": "each course states a different rule"},
          {"name": "Drafting with the tool open", "window": "The night before", "mindset": "I just need an outline.", "level": "neutral", "emotion": "Focused", "reason": "the tool explains the reading"},
          {"name": "Submitting and disclosing", "window": "Deadline day", "mindset": "Do I have to say I used it?", "level": "very low", "emotion": "Anxious", "reason": "nobody said how to disclose"}]
DETAIL = {"actions": ["The student reads the syllabus rule before opening the tool [S1].", "The student asks a classmate what the instructor allows [S1].", "The student saves the rule to check later [S1]."],
          "touchpoints": ["The syllabus", "ChatGPT"], "highs": ["The tool explains the reading in plain words [S2]."],
          "pains": [{"pain": "Each course states a different rule", "severity": "high", "frequency": "Every student in more than one course, every term",
                     "quote": {"text": "Honestly the rule is different in every class I take.", "source_id": "S2"}},
                    {"pain": "A made-up pain", "severity": "low", "frequency": "Rarely", "quote": {"text": "This sentence appears in no source at all anywhere.", "source_id": "S1"}}],
          "quotes": [{"text": "I read the syllabus twice before I open the chatbot.", "source_id": "S1"}],
          "moment_of_truth": "", "opportunities": ["The provost's office publishes one disclosure standard [S2]."]}


def _ask(model, msg, schema, ledger):
    keys = set(schema["properties"])
    assert msg.startswith("<material>")
    if "phases" in keys:
        return {"title": "Students cannot find the rule they are asked to follow", "standfirst": "The rule changes by course [S1].",
                "persona": {"name": "The rule-checking first-year", "who": "A first-year in a writing course.", "goals": ["Stay inside the rule [S1]."],
                            "quote": {"text": "I read the syllabus twice before I open the chatbot.", "source_id": "S1"}, "portrait": "A student at a library table."},
                "phases": json.loads(json.dumps(PHASES))}
    if "actions" in keys:
        if "Drafting with the tool open" in msg.split("for one phase only")[1]:
            raise providers.ProviderError("down")
        d = json.loads(json.dumps(DETAIL))
        if "Submitting and disclosing" in msg.split("for one phase only")[1]:
            d["moment_of_truth"] = "The student decides whether to say the tool was used [S2]."
        return d
    return {"overall_pains": [{"pain": "Rules differ by course", "why": "Each instructor writes their own [S1]."}],
            "opportunities": [{"opportunity": "One disclosure standard", "addresses": "Rules differ by course", "owner": "The provost's office"}], "takeaway": "Publish one rule [S2]."}


def test_the_journey_is_written_in_steps_checked_and_drawn():
    j = journeymap.compose("The rule-checking first-year", "AI in coursework", "corpus", "m", ask=_ask)
    assert [p["name"] for p in j["phases"]] == ["Reading the course rule", "Submitting and disclosing"]      # the failed phase is left out
    j, kept, dropped = journeymap.check(j, SOURCES)
    assert (kept, dropped) == (5, 2)
    first = j["phases"][0]["pains"]
    assert first[0]["quote"]["source_id"] == "S1"                 # found in another source: the id is corrected
    assert first[1]["quote"] is None and first[1]["pain"] == "A made-up pain"
    page = journeymap.page(j, SOURCES, "nxt")
    assert artifacts.unverified_quotes(page, SOURCES) == []
    assert page.count('class="phase"') == 2 and "<polyline" in page and 'class="dot k-friction"' in page and 'class="dot k-truth"' in page
    for lane in ("Mindset", "What they do", "Touchpoints", "What goes well", "Experience", "Emotional read", "Pain points", "In their words", "Opportunities"):
        assert lane in page
    assert "High severity" in page and "Moment of truth" in page and "The pains that persist" in page and 'id="src-S1"' in page
    assert "—" not in page


def test_a_repeated_citation_is_settled_and_moments_of_truth_are_two_at_most():
    from ia_next import localartifact
    assert localartifact.calm("because policies vary by instructor [S78]. [S83]. [S84]. [S84]. [S84]. [S84].") == "because policies vary by instructor [S78] [S83]."
    assert localartifact.calm("One rule [S1] and another [S2].") == "One rule [S1] and another [S2]."
    ph = [dict(p, moment_of_truth="A decisive moment.", pains=[{"pain": "x", "severity": "high" if i == 2 else "low", "frequency": "f", "quote": None}],
               emotion="quietly anxious today", reason="nobody said how to disclose [S2]. [S2]. [S2]. And more.") for i, p in enumerate(json.loads(json.dumps(PHASES)))]
    j, _, _ = journeymap.check({"persona": {"name": "n"}, "phases": ph}, SOURCES)
    assert [bool(p["moment_of_truth"]) for p in j["phases"]].count(True) == 2 and j["phases"][2]["moment_of_truth"]
    assert j["phases"][0]["emotion"] == "Quietly anxious" and j["phases"][0]["reason"] == "nobody said how to disclose [S2]."


def test_the_editable_powerpoint_is_whole_slides_and_the_page_is_unchanged():
    from ia_next import slidepage
    import test_docpage as D
    j = journeymap.compose("p", "s", "corpus", "m", ask=_ask)
    j, _, _ = journeymap.check(j, SOURCES)
    before = journeymap.page(json.loads(json.dumps(j)), SOURCES, "nxt")
    slides = slidepage.journey(j, SOURCES, "nxt")
    # (2 Dec, owner: the slides kept the pain points and lost the mindset, what they do, the touchpoints, what goes
    # well, the highs and lows and the quotes, and the map's visual aids) Every lane of the map is on the slides, whole.
    import html as _html
    plain = _html.unescape(slides)
    said = lambda x: " ".join(__import__("re").sub(r"\s*\[S\d+\]", "", str(x)).split())
    for ph in j["phases"]:
        for lane in ("actions", "touchpoints", "highs", "opportunities"):
            for item in ph.get(lane) or []:
                assert said(item) in plain, (lane, item)
        for field in ("mindset", "reason", "moment_of_truth", "emotion"):
            if str(ph.get(field) or "").strip():
                assert said(ph[field]) in plain, field
        for x in ph.get("pains") or []:
            assert said(x["pain"]) in plain and (not x.get("quote") or said(x["quote"]["text"]).strip('"') in plain)
        for q in ph.get("quotes") or []:
            assert said(q["text"]).strip('"') in plain
    for label in ("What they do", "Touchpoints", "What goes well", "Emotional read", "In their words", "Where to act", "The journey at a glance"):
        assert label in slides, label
    assert slides.count('class="curve') == 1 + len(j["phases"]) and "<polyline" in slides     # the experience curve, at a glance and on each phase
    assert slides.count('<section class="stage jd">') >= 2 + 4 * len(j["phases"])
    # (2 Dec, owner: chapter slides for each phase, a summary of the phase objectives, an intro to the persona, cohesion)
    assert slides.count('<section class="stage jd chapter">') == 1 + len(j["phases"]) + 2          # cover, one a phase, the synthesis, next steps
    for bad in ("this journey", "this presentation", "this deck", "as the app shows"):         # a slide names its subject, never itself
        assert bad not in slides.lower(), bad
    for label in ("The finding", "Contents", "The persona", "The hardest part", "Where to act first", "How it feels"):
        assert label in slides, label
    with_goal = json.loads(json.dumps(j))
    with_goal["phases"][0]["goal"] = "Find out which uses of the assistant the course allows."
    again = slidepage.journey(with_goal, SOURCES, "nxt")
    assert "What they are trying to do" in again and "Find out which uses of the assistant the course allows." in again
    assert "goal" in journeymap.FRAME["properties"]["phases"]["items"]["required"]
    assert chr(0x2026) not in slides                                                           # every sentence whole
    assert "Phase 01 of 02" in slides and "pain points" in slides and "[S1]" not in slides and "<script" not in slides
    assert journeymap.page(json.loads(json.dumps(j)), SOURCES, "nxt") == before
    assert slidepage.personas(json.loads(json.dumps(D.PERSONAS)), D.TITLES, "nxt").count('<section class="stage">') == 6      # overview, where each sits, two slides a persona
    assert slidepage.competitive(json.loads(json.dumps(D.COMPETITIVE)), D.TITLES, "nxt").count('<section class="stage">') == 7      # title, who is compared, matrix, evidence, cases, gaps
    assert slidepage.architecture(json.loads(json.dumps(D.ARCH)), D.TITLES, "nu").count('<section class="stage">') == 4      # zones, connections, weak points, changes
    assert slidepage.document(json.loads(json.dumps(D.DOCUMENT)), "Recommendations", D.TITLES, "nxt").count('<section class="stage">') == 5


def test_a_powerpoint_text_box_cannot_rewrap_in_another_face():
    import io as _io, zipfile
    from ia_next import exporter
    one = ('<p:sp><p:spPr><a:xfrm><a:off x="1" y="1"/><a:ext cx="366270" cy="132714"/></a:xfrm></p:spPr><p:txBody><a:bodyPr wrap="square" anchor="t" lIns="0"/>'
           '<a:p><a:pPr><a:lnSpc><a:spcPts val="844"/></a:lnSpc></a:pPr><a:r><a:rPr sz="800" b="1"/><a:t>GOALS</a:t></a:r></a:p></p:txBody></p:sp>')
    many = ('<p:sp><p:spPr><a:xfrm><a:off x="1" y="9"/><a:ext cx="2793930" cy="363220"/></a:xfrm></p:spPr><p:txBody><a:bodyPr wrap="square" anchor="t" lIns="0"/>'
            '<a:p><a:pPr><a:lnSpc><a:spcPts val="1329"/></a:lnSpc></a:pPr><a:r><a:rPr sz="950"/><a:t>Complete all assigned coursework efficiently without spending excessive time.</a:t></a:r></a:p></p:txBody></p:sp>')
    buf = _io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ppt/slides/slide1.xml", "<p:sld>" + one + many + "</p:sld>")
        z.writestr("ppt/presentation.xml", "<p/>")
    data, locked, fitted = exporter.steady(buf.getvalue())
    x = zipfile.ZipFile(_io.BytesIO(data)).read("ppt/slides/slide1.xml").decode()
    assert (locked, fitted) == (1, 1)
    assert x.count('wrap="none"') == 1 and "GOALS" in x.split('wrap="none"')[1][:400]          # the one-line label never wraps
    assert '<a:normAutofit fontScale="90000"/></a:bodyPr>' in x and x.count('wrap="square"') == 1  # the paragraph keeps its box and fits


def test_an_outline_the_agent_invented_does_not_shorten_the_deck():
    from ia_next import deckstudio
    req = "Make a slide deck for a provost: how college students use AI today and what the university should do about it #slides"
    invented = ["Current state of AI use by college students in coursework", "Key findings from research on AI use in academic work",
                "University response strategies and policy recommendations", "Implementation priorities for AI integration",
                "Future outlook and governance framework"]
    assert not deckstudio.own_outline(invented, req)
    mine = "Make a deck: 1. Where students use AI in coursework 2. What faculty policies say 3. Three actions for the provost"
    assert deckstudio.own_outline(["Where students use AI in coursework", "What faculty policies say", "Three actions for the provost"], mine)
    assert deckstudio.own_outline(["Anything"], "")          # no record of the request: the outline is kept


def test_slides_are_set_in_type_a_room_can_read():
    import re as _re
    from ia_next import slidepage
    import test_docpage as D
    html_ = slidepage.personas(json.loads(json.dumps(D.PERSONAS)), D.TITLES, "nxt")
    css = html_[html_.index(slidepage.CSS[:40]):]
    sizes = [int(x) for x in _re.findall(r"font:[^;]*?(\d+)px", slidepage.CSS)] + [int(x) for x in _re.findall(r"font-size:(\d+)px", slidepage.CSS)]
    assert min(sizes) >= 20 and "font:400 28px" in slidepage.CSS                              # body 14 pt, nothing under 10 pt
    assert slidepage._clip("A majority of U.S. students report it. More.", 30) == "A majority of U.S. students…" or         slidepage._clip("A majority of U.S. students report it. More.", 40) == "A majority of U.S. students report it."


def test_a_video_index_moves_in_front_of_its_media_with_offsets_moved():
    from ia_next import narrated
    def box(typ, body):
        return (8 + len(body)).to_bytes(4, "big") + typ + body
    media = b"X" * 100
    stco = box(b"stco", b"\0\0\0\0" + (1).to_bytes(4, "big") + (40).to_bytes(4, "big"))       # one chunk at offset 40
    moov = box(b"moov", box(b"trak", box(b"mdia", box(b"minf", box(b"stbl", stco)))))
    ftyp = box(b"ftyp", b"isom" + b"\0" * 12)
    data = ftyp + box(b"mdat", media) + moov
    out = narrated.faststart(data)
    assert out.find(b"moov") < out.find(b"mdat") and len(out) == len(data)
    i = out.find(b"stco")
    assert int.from_bytes(out[i + 12:i + 16], "big") == 40 + len(moov)                           # the chunk moved with the media
    assert narrated.faststart(out) == out                                                        # already in front: unchanged


def test_a_journey_map_image_is_the_whole_map_and_its_pdf_is_the_slide_deck(monkeypatch):
    """Owner, 2 Dec: "I also do NOT understand why the full journey cannot be completely represented, intact, in the
    image download. It would just be a very large .png", then "the pdf would be the pdf of that slide deck and the
    image would be the large image of the deliverable (the full journeymap)"."""
    import base64
    from ia_next import exporter
    page = '<html><body><div class="page jm">' + '<button type="button" class="phase" data-col="0"></button>' * 6 + "</div></body></html>"
    assert exporter.whole_width(page) == 132 + 348 * 6 + 88 and exporter.whole_width("") >= 1600
    calls = []

    def render(src, want):
        calls.append((src.get("mode"), src.get("width"), src.get("out_width"), tuple(want), src.get("css") or "", src.get("html")))
        return {"pages": [base64.b64encode(b"PNG").decode()], "pdf": base64.b64encode(b"%PDF-" + src.get("mode", "").encode()).decode()}
    monkeypatch.setattr(exporter, "_render", render)
    src = {"kind": "page", "html": page, "brand": "nxt", "title": "t", "whole": {"width": 2308}, "slides_html": "<section class=stage></section>"}
    data, ext = exporter._build({}, src, "png", "stem")
    assert (data, ext) == (b"PNG", "png") and calls[-1][:4] == ("whole", 2308, 4616, ("png",)) and ".scroll{overflow:visible" in calls[-1][4]
    data, ext = exporter._build({}, src, "pdf", "stem")
    assert (data, ext) == (b"%PDF-print", "pdf") and calls[-1][0] == "print" and calls[-1][5] == src["slides_html"]      # the deck, a slide a page
    rd = open(os.path.join(os.path.dirname(__file__), "..", "render", "app.py"), encoding="utf-8").read()
    assert 'r.mode == "whole"' in rd and "full_page=True" in rd and "WHOLE_PIXELS" in rd


def test_the_journey_deck_reads_as_a_report_on_the_engagements_research_themes_and_personas():
    """Owner, 2 Dec: "you have all the research, themes, and persona materials to inform a more report like format"."""
    from ia_next import slidepage
    j = journeymap.compose("p", "s", "corpus", "m", ask=_ask)
    j, _, _ = journeymap.check(j, SOURCES)
    plain = slidepage.journey(j, SOURCES, "nxt")
    ctx = {"goal": "How first-year students use assistants for coursework",
           "findings": [{"claim": "Students ask an assistant to explain hard readings before class.", "quote": "I ask it to explain the reading.", "source_id": SOURCES[0]["id"], "claim_type": "SUPPORTED_FACT"}],
           "themes": [{"name": "Rules differ from course to course", "insight": "Each instructor sets a different rule, so students guess.", "quote": "Every syllabus says something different.",
                       "source_id": SOURCES[0]["id"], "source_title": SOURCES[0]["title"], "passages": 7}],
           "personas": [{"name": "The careful rule reader", "who": "A student who checks every syllabus first."}, {"name": "The pragmatist", "who": "A student who uses whatever works."}]}
    full = slidepage.journey(j, SOURCES, "nxt", context=ctx)
    assert full.count('<section class="stage') > plain.count('<section class="stage')
    for want in ("The evidence: findings", "Students ask an assistant to explain hard readings before class.",
                 "The evidence: themes", "Rules differ from course to course", "The wider set of personas in this engagement", "The careful rule reader",
                 "The evidence: what the research found and the themes the sources share"):
        assert want in full, want
    assert "The evidence: findings" not in plain and "wider set of personas" not in plain


def test_illustrations_reach_the_map_and_its_presentation():
    """Owner, 2 Dec: chapter slides for each phase "with the illustration engine generating an image representing each
    phase of the journey and elegantly visualizing each theme", the map's own visuals in the deck ("best of both
    worlds"), and illustrations on the journey itself (a Scene row)."""
    from ia_next import journeyart, slidepage
    j = journeymap.compose("p", "s", "corpus", "m", ask=_ask)
    j, _, _ = journeymap.check(j, SOURCES)
    pic = "data:image/jpeg;base64,AAAA"
    ctx = {"themes": [{"name": "Rules differ from course to course", "insight": "Each instructor sets a different rule.", "quote": "Every syllabus says something different.",
                       "source_id": SOURCES[0]["id"], "passages": 7}], "findings": [], "personas": []}
    want = [k for k, _ in journeyart.wanted(j, ctx)]
    assert want == ["persona", "evidence"] + [f"phase{i}" for i in range(1, len(j["phases"]) + 1)] + ["theme1", "close"]
    art = {k: pic for k in want} | {"slice1": pic, "slice4": pic}
    slides = slidepage.journey(j, SOURCES, "nxt", context=ctx, art=art)
    assert slides.count('class="stage jd chapter pic"') >= len(j["phases"]) + 2            # every phase chapter, the evidence, the close
    assert "The evidence: theme 01 of 01" in slides and 'class="theme"' in slides
    assert "does in each phase" in slides and "What hurts in each phase, and how badly" in slides and "as the app shows" not in slides
    assert ">Next steps" in slides and "color:#FFFFFF!important" in slides          # the close; white words on the dark ground
    plain = journeymap.page(json.loads(json.dumps(j)), SOURCES, "nxt")
    with_art = journeymap.page(json.loads(json.dumps(j)), SOURCES, "nxt", art=art)
    assert 'data-lane="scene"' not in plain and with_art.count('<figure class="scene">') == len(j["phases"]) and 'data-toggle="scene"' in with_art
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "journeyart.py"), encoding="utf-8").read()
    assert "draw_picture" in src and "picture_request" in src and "def refresh_page" in src


def test_every_generated_picture_of_a_journey_and_an_infographic_can_be_made_again(monkeypatch, tmp_path):
    """Owner, 2 Dec: "make sure the user has the ability to regenerate all graphics later, just as they are able to in
    the deck/slides deliverable output", and line art only: the persona is an illustration, never a photograph."""
    from ia_next import illustrated, journeyart, slidepage
    j = journeymap.compose("p", "s", "corpus", "m", ask=_ask)
    j, _, _ = journeymap.check(j, SOURCES)
    pic = "data:image/jpeg;base64,AAAA"
    j["persona"]["image"] = "data:image/jpeg;base64,PHOTO"
    slides = slidepage.journey(j, SOURCES, "nxt", art={"persona": pic})
    assert "PHOTO" not in slides and slides.count(pic) >= 2                       # the cover and the persona slide: the illustration
    assert "PHOTO" not in slidepage.journey(j, SOURCES, "nxt")                    # no illustration yet: still no photograph
    # an illustrated infographic keeps its pictures and draws one again
    folder = tmp_path / "info"
    folder.mkdir()
    spec = {"title": "T", "subtitle": "S", "takeaway": "", "sources": [], "cover": "data:image/png;base64,QUFB",
            "groups": [{"heading": "g", "nodes": [{"label": "One", "caption": "c", "subject": "a desk with a lamp", "image": "data:image/png;base64,QUFB"}]}]}
    illustrated.keep_art(str(folder), spec, "landscape", "nxt")
    rows = illustrated.pictures(str(folder))
    assert [r["title"] for r in rows] == ["The title panel", "01: One"] and all(r["file"] for r in rows) and not rows[1]["can_undo"]
    monkeypatch.setattr(illustrated, "_line_art", lambda subject, brand, size="1024x1024": b"NEW")
    monkeypatch.setattr(illustrated, "draw", lambda spec, brand, orientation="landscape": (b"POSTER", "<html></html>"))
    out = illustrated.regenerate(str(folder), 2, "a desk with two lamps")
    assert out["prompt"] == "a desk with two lamps" and (folder / "art" / "n01.png").read_bytes() == b"NEW"
    assert (folder / "infographic.png").read_bytes() == b"POSTER" and illustrated.pictures(str(folder))[1]["can_undo"]
    back = illustrated.restore(str(folder), 2)
    assert back["prompt"] == "a desk with a lamp" and (folder / "art" / "n01.png").read_bytes() == b"AAA"
    app_src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "app.py"), encoding="utf-8").read()
    assert 'journeyart.regenerate(t, n' in app_src and "illustrated.regenerate(" in app_src and "journeyart.restore(t, n)" in app_src
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    assert "t.kind === 'journey_map' || t.kind === 'diagram')) row.append(picturesEl(t))" in js

