"""Papercut 10 (owner's choice 27 Nov 2026: code check plus targeted repair). A deck's storyline is checked in code before
any slide is written: figures outside quotation marks (digits or words; years are not figures) and instructions to the
writer are found, only those lines go back to the model, and a line that still fails loses its failing sentence, so
nothing flagged reaches the slides. Titles are also judged for figures spelled out in words."""
from ia_next import deck, deckstudio


def test_figures_outside_quotes_and_writer_notes_are_flagged():
    flag = deckstudio.plan_line_problems
    assert flag("Completion rates above 80 percent hide a weak first term")
    assert flag("Only seventeen percent of buyers trust the assistant")
    assert flag("Students reach advisors nearly four times as often online")
    assert flag("Open by naming the gap directly") == ["an instruction to the writer, not a claim about the subject"]
    assert flag("The deck should lead with the cost of churn")
    assert flag("Anchor the messaging on trust")


def test_clean_claims_quotes_and_years_pass():
    ok = deckstudio.plan_line_problems
    assert ok("Most students use AI tools every week for coursework") == []
    assert ok('A student says "I applied to 60 co-ops and heard back from 4." about the search') == []
    assert ok("In 2026 retailers added AI assistants to customer service") == []
    assert ok("About half of shoppers compare products with an assistant first") == []
    assert ok("Three recommendations close the deck with owners and dates") == []


def test_only_flagged_lines_are_rewritten_and_failures_are_cut():
    story = {"deck_title": "Retail AI assistants", "answer": "Shoppers trust assistants that cite sources. Rates above 80 percent prove it.",
             "slides": [{"layout": "cover", "title": "Shoppers trust assistants that cite their sources", "purpose": "the answer"},
                        {"layout": "statement", "title": "Only seventeen percent of buyers trust the assistant",
                         "purpose": "Open by naming the gap directly. Show the trust gap with the survey quote."},
                        {"layout": "cards", "title": "Retailers that cite sources keep more repeat buyers",
                         "purpose": "Three named retailers and what each did."}]}
    sent = []

    def ask_small(system, message, schema, max_tokens):
        sent.append(message)
        return {"lines": [{"n": 1, "text": "Shoppers trust assistants that cite sources. Most buyers say so in the interviews."},
                          {"n": 2, "text": "A small share of buyers trust the assistant"},
                          {"n": 3, "text": "Open with the trust gap, then show the survey quote."}]}     # still a writer's note
    done, removed = deckstudio.fix_story(story, ask_small)
    assert len(sent) == 1 and sent[0].count("\n") == 4          # the instruction line, a blank line and three flagged lines
    assert "Three named retailers" not in sent[0] and "keep more repeat buyers" not in sent[0]   # clean lines are not sent
    assert done == 2 and removed == 1
    assert story["answer"] == "Shoppers trust assistants that cite sources. Most buyers say so in the interviews."
    assert story["slides"][1]["title"] == "A small share of buyers trust the assistant"
    assert story["slides"][1]["purpose"] == "Show the trust gap with the survey quote."        # the failing sentence was cut
    assert all(not deckstudio.plan_line_problems(v) for s in story["slides"] for v in (s["title"], s["purpose"]))


def test_a_title_that_still_fails_is_left_empty_for_the_slide_writer():
    story = {"deck_title": "", "answer": "", "slides": [{"title": "Rates above 80 percent hide a weak first term", "purpose": "x"}]}
    done, removed = deckstudio.fix_story(story, lambda *a: {"lines": [{"n": 1, "text": "Rates above 80 percent remain"}]})
    assert (done, removed) == (0, 1) and story["slides"][0]["title"] == ""


def test_a_clean_storyline_makes_no_model_call():
    calls = []
    story = {"deck_title": "Clean", "answer": "Most students use AI weekly.", "slides": [{"title": "Advisors reach students online", "purpose": "A quote."}]}
    assert deckstudio.fix_story(story, lambda *a: calls.append(a) or {}) == (0, 0) and calls == []


def test_titles_with_figures_in_words_fail_the_title_check():
    assert any("in words" in p for p in deck.title_problems("Only seventeen percent of buyers trust the assistant"))
    assert not any("in words" in p for p in deck.title_problems("About half of shoppers compare products with an assistant"))
    assert any("digit" in p for p in deck.title_problems("Only 17 percent of buyers trust the assistant"))
