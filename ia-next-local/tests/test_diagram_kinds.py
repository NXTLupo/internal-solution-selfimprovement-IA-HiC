"""An architecture map, org chart, service blueprint and technology audit are diagrams (3 Dec 2026, owner: "I thought
the architecture map was a diagram NOT A DECK!" and "its not even an option in the Make panel!"). Pure functions: the
checked section becomes the renderer's connector diagram or swimlane, and the request reaches start_diagram with its
family set in code. No model or renderer is called."""
from ia_next import diagram, router


def _it(label, group, value="", detail="", quote="The passage says so in these exact words", title="Advising notes"):
    return {"label": label, "detail": detail, "group": group, "value": value,
            "evidence": [{"quote": quote, "pointer": "S1#p1", "title": title}]}


def _sec(family, items, edges=()):
    return {"heading": "h", "family": family, "hub": "", "takeaway": "", "items": items, "edges": list(edges)}


def test_an_org_chart_is_drawn_as_levels_with_reporting_lines():
    spec = diagram.family_spec(_sec("org-chart", [
        _it("Dean of students", "Leadership", detail="Sets advising policy"),
        _it("Director of advising", "Directors"), _it("Co-op coordinators", "Teams"), _it("Peer mentors", "Teams")],
        [{"from": "Dean of students", "to": "Director of advising", "label": "advising policy"},
         {"from": "Director of advising", "to": "Co-op coordinators", "label": "placements"}]))
    assert spec["kind"] == "architecture" and spec["kicker"] == "Organisation"
    assert [ly["name"] for ly in spec["layers"]] == ["Leadership", "Directors", "Teams"]          # top level first
    assert len(spec["layers"][2]["nodes"]) == 2 and spec["layers"][0]["nodes"][0]["type"] == "team"
    assert len(spec["connections"]) == 2


def test_a_systems_map_types_each_system_and_keeps_the_integrations():
    spec = diagram.family_spec(_sec("systems-map", [
        _it("Ascend CRM", "Applications", "application", "Gift officers re-enter event data by hand"),
        _it("Snowflake", "Data", "data store"), _it("Cvent", "Applications", "application")],
        [{"from": "Cvent", "to": "Snowflake", "label": "nightly export"},
         {"from": "Ascend CRM", "to": "Ascend CRM", "label": "a loop is not a connection"}]))
    assert spec["kicker"] == "Systems Map"
    types = {n["name"]: n["type"] for ly in spec["layers"] for n in ly["nodes"]}
    assert types == {"Ascend CRM": "application", "Cvent": "application", "Snowflake": "data store"}
    assert spec["connections"] == [{"from": "Cvent", "to": "Snowflake", "label": "nightly export"}]
    assert diagram.family_spec(_sec("systems-map", [_it("Ascend CRM", "Applications"), _it("Snowflake", "Data")])) is None


def test_an_architecture_map_uses_the_connector_form_and_a_data_architecture_keeps_its_tiers():
    m = diagram.family_spec(_sec("architecture", [_it("Student portal", "Channels"), _it("Banner", "Data", "data store")],
                                 [{"from": "Student portal", "to": "Banner", "label": "enrolment records"}]))
    assert m["layers"] and m["connections"] and m["kicker"] == "System Architecture"
    tiers = diagram.family_spec({**_sec("architecture", [_it("Banner", "source"), _it("Dashboard", "view")]), "hub": "One layer"})
    assert tiers["sources"] and tiers["views"] and "layers" not in tiers


def test_a_service_blueprint_places_each_lane_under_its_step_and_quotes_each_step():
    spec = diagram.family_spec(_sec("blueprint", [
        _it("Student books an advisor", "step", quote="I booked through the portal and waited a week"),
        _it("Student meets the advisor", "step"),
        _it("Portal shows open slots", "frontstage", "Student books an advisor"),
        _it("Coordinator confirms by email", "backstage", "Student books an advisor"),
        _it("Calendar sync with Outlook", "support", "Student meets the advisor"),
        _it("No reminder before the meeting", "pain", "Student meets the advisor"),
        _it("Orphan row", "backstage", "A step that does not exist")]))
    assert spec["kind"] == "blueprint" and [p["name"] for p in spec["phases"]] == ["Student books an advisor", "Student meets the advisor"]
    lanes = {ln["actor"]: ln["cells"] for ln in spec["lanes"]}
    assert lanes == {"Frontstage": ["Portal shows open slots", ""], "Backstage": ["Coordinator confirms by email", ""],
                     "Support": ["", "Calendar sync with Outlook"]}
    assert spec["phases"][1]["pains"] == ["No reminder before the meeting"]
    assert spec["phases"][0]["quote"] == {"text": "I booked through the portal and waited a week", "source": "Advising notes"}
    assert diagram.family_spec(_sec("blueprint", [_it("One step", "step"), _it("x", "frontstage", "One step")])) is None


def test_the_four_are_whole_page_diagrams_never_poster_cells_or_documents():
    from ia_next import artifacts
    assert all(f in diagram.FAMILIES for f in ("org-chart", "blueprint", "systems-map"))
    assert not set(diagram.POSTER_FAMILIES) & {"org-chart", "blueprint", "systems-map", "mindmap"}
    described = next(t for t in artifacts.TOOLS if t["name"] == "start_artifact")["description"]
    assert "#arch or architecture -> arch" not in described and "service blueprint, " not in described.split("Map the")[0]
    for said, fam in (("Draw it #orgchart", "org-chart"), ("an org chart of the office", "org-chart"),
                      ("map our systems map", "systems-map"), ("a data architecture diagram", "architecture")):
        assert router.diagram_family(said) == fam, said


def test_two_named_diagrams_in_one_request_get_a_card_each():
    routes = router.split("Make an architecture map and an org chart of the advising office")
    assert {r["kind"] for r in routes if r["tool"] == "start_diagram"} == {"architecture", "org-chart"}
    args = [a for _, a in router.fill_many(routes, "eng_x", "Make an architecture map and an org chart of the advising office")]
    assert {a.get("family") for a in args} == {"architecture", "org-chart"} and all(a["mode"] == "diagram" for a in args)


def test_a_named_diagram_has_its_own_look_and_falls_back_to_the_diagrams(monkeypatch):
    from ia_next import materials, plan
    t = {"kind": "diagram", "brief": {"family": "org-chart"}}
    assert materials.kind_of(t) == "diagram:org-chart" and materials.kind_of({"kind": "diagram", "brief": {}}) == "diagram"
    assert plan._look_kind("start_diagram", {"family": "blueprint"}) == "diagram:blueprint"
    monkeypatch.setattr(materials, "defaults", lambda: {"diagram": {"theme": "carnival"}})
    assert materials._default_for("diagram:org-chart") == {"theme": "carnival"}         # the diagram's default
    monkeypatch.setattr(materials, "defaults", lambda: {"diagram": {"theme": "carnival"}, "diagram:org-chart": {"theme": "almanac"}})
    assert materials._default_for("diagram:org-chart") == {"theme": "almanac"}          # its own wins
    ids = [d["id"] for d in materials.deliverables()]
    assert all(f"diagram:{f}" in ids for f in ("architecture", "org-chart", "blueprint", "systems-map"))
    assert not {"artifact:arch", "artifact:org", "artifact:blueprint", "artifact:tech-audit"} & set(ids)


def test_a_theme_in_force_colours_the_renderer_and_the_brands_own_pages_do_not(monkeypatch):
    from ia_next import deck, hic, materials
    with materials.use("brand", {}):
        assert hic.theme_palette("nxt") == {}
    with materials.use("manifesto", {}):
        pal = hic.theme_palette("nxt")
    r = deck.themed("nxt", "manifesto", {})
    assert pal["paper"] == "#" + r["PAPER"] and pal["ink"] == "#" + r["INK"] and pal["wash_cool"] == "#" + r["BAND"]
    assert deck.contrast(pal["kicker"].lstrip("#"), pal["paper"].lstrip("#")) >= 4.5
    sent = {}

    class R:
        status_code = 200
        def json(self):
            return {"dataUri": ""}
    monkeypatch.setattr(hic.httpx, "post", lambda url, json, timeout: sent.update(json) or R())
    with materials.use("carnival", {}):
        hic._call("POST", "/api/ai/diagram", 5, json={"spec": {"kind": "architecture"}, "brand": "nu"})
    assert sent["palette"]["paper"] == "#" + deck.themed("nu", "carnival", {})["PAPER"]


def test_the_report_deck_has_a_slide_for_each_part_with_its_words_quoted():
    import json as _json
    from ia_next import exporter, lookpreview, slidepage
    S = lookpreview.samples()
    for fam, n in (("architecture", 3), ("org-chart", 3), ("systems-map", 3), ("blueprint", 3)):
        sec = dict(S["diagrams"][fam])
        sec["spec"] = __import__("ia_next.diagram", fromlist=["x"]).family_spec(sec)
        src = {"title": sec["heading"], "brand": "nxt", "sections": [sec]}
        page = exporter._report_deck(src)
        assert page.count('<section class="stage">') == n, fam
        assert "“" in page and "—" not in page
        assert slidepage.diagram_report({"title": "t", "sections": [sec]}, "nxt", "data:image/png;base64,AAAA").count('<section class="stage">') == n + 1
    tiers = {"title": "t", "brand": "nxt", "sections": [{"family": "architecture", "spec": {"sources": [1], "views": [1]}, "items": []}]}
    assert exporter._report_deck(tiers) == ""                 # a data architecture's tier view stays one slide


def test_the_page_names_the_kind_of_diagram_above_its_title():
    out = {"mode": "diagram", "brand": "nxt", "title": "t", "standfirst": "", "drawn_by": "hic", "sources": [],
           "sections": [{"family": "org-chart", "heading": "h", "takeaway": "", "items": []}]}
    assert '<p class="kicker">Org chart</p>' in diagram.render_html(out, b"", "e")
    out["sections"][0]["family"] = "flowchart"
    assert '<p class="kicker">Diagram</p>' in diagram.render_html(out, b"", "e")


def test_a_layout_added_to_the_deciem_template_never_takes_the_masters_id():
    # 3 Dec: the DECIEM template numbers its master right after its last layout, so the exporter's new layout took
    # the master's id and PowerPoint refused every DECIEM diagram download as corrupt
    import os
    import sys
    from pptx import Presentation
    from pptx.oxml.ns import qn
    base = os.path.join(os.path.dirname(__file__), "..", "render")
    sys.path.insert(0, os.path.join(base, "engine"))
    try:
        import gold_pptx_export as g
    finally:
        sys.path.pop(0)
    prs = Presentation(os.path.join(base, "design-system", "deciem", "deciem-template.pptx"))
    for n in range(3):
        g._clone_blank_layout(prs, f"chrome {n}", blank_idx=0)
    ids = [int(x.get("id")) for x in prs.part._element.findall(".//" + qn("p:sldMasterId"))]
    ids += [int(x.get("id")) for m in prs.slide_masters for x in m._element.findall(".//" + qn("p:sldLayoutId"))]
    assert len(ids) == len(set(ids))


def test_a_themed_deck_embeds_the_theme_faces_it_uses_and_no_others(tmp_path):
    # 5 Dec (owner: "Embed theme fonts"): a Carnival deck named Big Shoulders Display, PowerPoint lacked it and drew a
    # wider face that wrapped titles into the table; the theme faces are built to TrueType and embedded per deck
    import json
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "render"))
    try:
        import theme_fonts as tf
    finally:
        sys.path.pop(0)
    assert tf.slots([400, 700]) == {"regular": 400, "bold": 700}
    assert tf.slots([800]) == {"regular": 800, "bold": 800}             # a display face drawn only heavy
    assert tf.slots([300, 500]) == {"regular": 300}                     # nearest 400, lighter wins a tie; no bold
    assert tf.families(["Anton"], out=str(tmp_path)) == []               # fonts never built: nothing embedded
    (tmp_path / "index.json").write_text(json.dumps([{"typeface": "Anton", "regular": "Anton-Regular.ttf"},
                                                     {"typeface": "Golos Text", "regular": "GolosText-Regular.ttf",
                                                      "bold": "GolosText-Bold.ttf"}]))
    got = tf.families(["Anton", "Golos Text", "Archivo"], have=["Golos Text"], out=str(tmp_path))
    assert [e["typeface"] for e in got] == ["Anton"]
    assert got[0]["regular"] == os.path.join(str(tmp_path), "Anton-Regular.ttf") and "bold" not in got[0]
