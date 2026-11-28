"""Success criteria about form never drive the reflection round or the judge (timed run 28 Nov 2026: "Every finding is
quoted verbatim and cited to a source" and "Shopper quotes are real, verbatim and attributed" sent the reflection round
searching the web for 5.8 minutes and failed a draft into a full rewrite, 7.8 minutes). Quoting and citing are checked in
code and by the judge's fixed checklist items."""
from ia_next import studio, verify

FORM = ["Every finding is quoted verbatim and cited to a source", "Shopper quotes are real, verbatim and attributed",
        "Each claim carries a citation", "Written in plain language"]
SUBJECT = ["Names the retailers that report higher conversion from assistants",
           "Explains where shoppers and retailers disagree about trust"]


def test_form_criteria_are_dropped_and_subject_criteria_kept():
    assert verify.subject_criteria(FORM + SUBJECT) == SUBJECT
    assert verify.subject_criteria(None) == []


def test_the_judge_checklist_keeps_only_subject_criteria():
    items = verify.checklist_for({"success": FORM + SUBJECT})
    assert all(f not in items for f in FORM) and all(s in items for s in SUBJECT)
    assert any("cited source passage" in i for i in items)            # citing is still judged, by the fixed item


def test_the_reflection_round_never_searches_for_a_form_rule(monkeypatch):
    seen = []
    monkeypatch.setattr(studio, "uncovered", lambda criteria, findings: seen.append(list(criteria)) or [])
    studio.reflect("e", {"goal": "g", "scope": "", "success": FORM + SUBJECT}, [], [], None, None, None)
    assert seen == [SUBJECT]


def test_report_as_a_verb_does_not_split_a_request_into_two_plans():
    """28 Nov, live: "Make a detailed landscape infographic ... what retailers report about adoption ..." became a
    picture plan and a research-report plan, because "report" (a verb there) matched the report output."""
    from ia_next import router
    one = router.split("Make a detailed landscape infographic for a retail leadership team: how shoppers and retailers "
                       "are experiencing AI shopping assistants. Show what retailers report about adoption and trust.")
    assert [r["tool"] for r in one] in ([], ["start_diagram"])
    two = router.split("Make a deck and a research report on AI tutors for the provost")
    assert {r["tool"] for r in two} == {"start_deck", "start_research_report"}
    also = router.split("Write a report on AI tutors and draw a mind map of it")
    assert {r["tool"] for r in also} == {"start_research_report", "start_diagram"}
    verb = router.split("Make an infographic of what the retailers report about adoption")
    assert [r["tool"] for r in verb] in ([], ["start_diagram"])
    board = router.split("Make a deck and a board report on freight pricing")
    assert {r["tool"] for r in board} == {"start_deck", "start_research_report"}
