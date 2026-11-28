"""The model's new_research_confirmed is checked against the person's words (27 Nov, from the skill trials: the model
set it on a plain request for a report, with the research skill and without it)."""
import json
import os

from ia_next import agent, plan, store


def _engagement_with_findings():
    eid = store.create_engagement("flag check", "o")
    p = store.safe_path(eid, "results/findings.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"findings": [{"id": "F1", "quote": "q"}]}, fh)
    return eid


def _args(eid, flag):
    return {"engagement_id": eid, "goal": "g", "audience": "a", "scope": "s", "structure": "x", "constraints": "c",
            "success": ["one"], "budget_usd": 0, "new_research_confirmed": flag, "packs": []}


def _with(said, conv="conv_flag", from_plan=False):
    return agent.SAID.set(said), agent._CONV.set(conv), plan.FROM_PLAN.set(from_plan)


def _reset(toks):
    agent.SAID.reset(toks[0]), agent._CONV.reset(toks[1]), plan.FROM_PLAN.reset(toks[2])


def test_a_plain_report_request_does_not_count_the_flag():
    eid = _engagement_with_findings()
    toks = _with("Put together a report on AI shopping assistants for the merchandising team", conv="conv_plain")
    try:
        assert not agent._new_research_asked(_args(eid, True))
        out = agent._start_research(_args(eid, True))
        assert out.get("needs_confirmation") and out["existing_findings"] == 1
    finally:
        _reset(toks)


def test_the_persons_words_or_their_answer_count():
    eid = _engagement_with_findings()
    toks = _with("Run new research on AI shopping assistants", conv="conv_new")
    try:
        assert agent._new_research_asked(_args(eid, True))
    finally:
        _reset(toks)
    toks = _with("Put together a report on AI shopping assistants", conv="conv_answer")
    try:
        assert agent._start_research(_args(eid, True)).get("needs_confirmation")      # told: the engagement has findings
    finally:
        _reset(toks)
    toks = _with("yes, new research please", conv="conv_answer")
    try:
        assert agent._new_research_asked(_args(eid, True))
    finally:
        _reset(toks)
    toks = _with("yes", conv="conv_answer")
    try:
        assert agent._new_research_asked(_args(eid, True))                             # a yes right after being told
    finally:
        _reset(toks)


def test_plans_scripts_and_a_false_flag():
    eid = _engagement_with_findings()
    toks = _with("Put together a report", conv="conv_plan", from_plan=True)
    try:
        assert agent._new_research_asked(_args(eid, True))                             # the person pressed Start
    finally:
        _reset(toks)
    toks = _with(None, conv="conv_script")
    try:
        assert agent._new_research_asked(_args(eid, True))                             # no person's message to check
        assert not agent._new_research_asked(_args(eid, False))
    finally:
        _reset(toks)
