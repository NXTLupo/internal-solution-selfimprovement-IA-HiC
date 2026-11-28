"""Two defects read on a detailed landscape poster (28 Nov 2026): one blog carried five of nine ideas, and a quotation
box grew over its card's caption without making the card taller, so the fit step never ran. The picker now takes at most
two ideas per source when others are on offer, and the fit step also treats overlapping parts of a card as overflow."""
from ia_next import illustrated


def _item(label, src, group=""):
    return {"label": label, "detail": f"{label} happens because retailers changed how assistants answer shoppers today",
            "group": group, "evidence": [{"source_id": src, "quote": "Retailers changed how assistants answer shoppers.",
                                          "title": f"{src}: page", "pointer": f"lib/{src}#c0"}]}


def test_one_source_gives_at_most_two_ideas_when_others_are_on_offer():
    sec = {"heading": "Shopper side", "items": [_item("Idea one", "A"), _item("Idea two", "A"), _item("Idea three", "A"),
                                                _item("Idea four", "A"), _item("Idea five", "B"), _item("Idea six", "C"),
                                                _item("Idea seven", "D"), _item("Idea eight", "E"), _item("Idea nine", "F"),
                                                _item("Idea ten", "G")]}
    got = illustrated.pick([sec], "detailed")
    nodes = [n for g in got for n in g["nodes"]]
    srcs = [illustrated._source_key(n) for n in nodes]
    assert len(nodes) == 8 and srcs.count("A") == 2                 # eight ideas, two of them from A


def test_a_thin_offer_still_fills_the_canvas():
    sec = {"heading": "Shopper side", "items": [_item(f"Idea {w}", "A") for w in ("one", "two", "three", "four", "five", "six")]}
    nodes = [n for g in illustrated.pick([sec], "detailed") for n in g["nodes"]]
    assert len(nodes) == 6                                            # no other source: the ideas stay


def test_a_named_part_keeps_its_first_idea():
    a = {"heading": "Shoppers", "items": [_item("Idea one", "A"), _item("Idea two", "A"), _item("Idea five", "B")]}
    b = {"heading": "Where they disagree", "items": [_item("Idea three", "A"), _item("Idea four", "A")]}
    got = illustrated.pick([a, b], "detailed")
    assert [g["heading"] for g in got] == ["Shoppers", "Where they disagree"]


def test_the_fit_step_is_on_every_poster_and_checks_overlap():
    spec = {"title": "Shoppers trust AI research but reject AI checkout", "subtitle": "s", "takeaway": "t", "sources": [],
            "groups": [{"heading": "", "nodes": [{"label": "One", "caption": "A caption of some length here.", "proof": None}]}]}
    doc = illustrated.page(spec, "nxt", "landscape")
    assert "function over(c)" in doc and "blockquote.proof" in doc and "classList.contains('hero')" in doc and doc.rstrip().endswith("</body></html>")


def test_every_section_reaches_the_canvas_when_splitting_would_crowd_it():
    """Live 28 Nov: three sections, two of them split into two named groups each, made five groups; the canvas kept four
    and the third part the request named ("where the two sides disagree") was left off."""
    s1 = {"heading": "Shoppers", "items": [_item("Idea one", "A", "Gains"), _item("Idea two", "B", "Limits"), _item("Idea three", "C", "Gains")]}
    s2 = {"heading": "Retailers", "items": [_item("Idea four", "D", "Conversion"), _item("Idea five", "E", "Loyalty")]}
    s3 = {"heading": "Where they disagree", "items": [_item("Idea six", "F"), _item("Idea seven", "G")]}
    heads = [g["heading"] for g in illustrated.pick([s1, s2, s3], "detailed")]
    assert heads == ["Shoppers", "Retailers", "Where they disagree"]
    two = [g["heading"] for g in illustrated.pick([s1], "detailed")]
    assert two == ["Gains", "Limits"]                                  # one section alone still splits by its groups
