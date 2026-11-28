"""Routing rules and the 250 few-shot examples (owner, 27 Nov 2026): every example names a real tool with arguments its
schema accepts, none repeats a held-out evaluation case, the closest examples ride in the person's message for one turn
without growing the stored conversation, and a web ask has a web_search tool. Nothing reaches a model server."""
import importlib.util
import json
import os
from types import SimpleNamespace

from ia_next import agent, providers, routing, store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _tools():
    return {t["name"]: t for t in agent.TOOLS}


def _calls(e):
    return [(e["tool"], e.get("args") or {})] + [(c["tool"], c.get("args") or {}) for c in e.get("also") or []]


def test_two_hundred_seventy_examples_with_unique_ids_and_requests():
    # 250 on 27 Nov; 20 more on 28 Nov for career documents, copy editing and the Men's Health and FinTech packs
    ex = routing.load()
    assert len(ex) == 270
    assert sorted(e["id"] for e in ex) == list(range(1, 271))
    assert len({e["request"].strip().lower() for e in ex}) == 270
    assert all(e.get("why") for e in ex)
    tools = {e["tool"] for e in ex}                     # every tool a person can ask for has examples
    assert {"web_search", "start_research_report", "start_deck", "revise_slide", "rebrand_deck", "start_journey_map",
            "start_artifact", "start_themes", "start_diagram", "start_datatable", "start_audio_overview",
            "render_audio_overview", "start_social_analysis", "analyze_uploads", "transcribe_video", "start_prototype",
            "generate_image", "generate_video", "recall", "task_status", "stop_task", "retry_task", "read_report",
            "list_engagements", "schedule_task", "remember", "forget", "send_email", "start_career_doc", "edit_copy", ""} <= tools


def test_every_example_calls_a_real_tool_with_arguments_its_schema_accepts():
    tools = _tools()
    for e in routing.load():
        if not e["tool"]:
            assert e.get("reply"), e["id"]              # the no-tool example says what to ask
            continue
        for name, args in _calls(e):
            assert name in tools, (e["id"], name)
            props = tools[name]["input_schema"].get("properties", {})
            for k, v in args.items():
                assert k in props, (e["id"], name, k)
                enum = props[k].get("enum")
                if enum:
                    assert v in enum, (e["id"], k, v)


def test_every_pack_named_is_a_pack_the_research_tool_lists():
    desc = _tools()["start_research_report"]["description"]
    listed = {p.strip(" .") for p in desc.split("by id:", 1)[1].split(". Use them", 1)[0].split(",")}
    named = {p for e in routing.load() for _n, a in _calls(e) for p in a.get("packs") or []}
    assert named and named <= listed, named - listed
    assert all(p in routing.RULES for p in listed)      # the rules name every pack the tool takes


def test_no_example_repeats_a_held_out_case():
    cases = set()
    for script in ("bakeoff_tools.py", "bakeoff_routing.py"):
        path = os.path.join(ROOT, "scripts", script)
        if not os.path.exists(path):
            continue
        spec = importlib.util.spec_from_file_location(script[:-3], path)
        src = open(path, encoding="utf-8").read()
        for name in ("CASES", "HELD_OUT"):
            if name + " = [" in src:
                block = src.split(name + " = [", 1)[1].split("\n]", 1)[0]
                cases |= {line.split('"')[1].strip().lower() for line in block.splitlines() if line.strip().startswith('("')}
        del spec
    assert cases, "the held-out cases could not be read"
    pool = {e["request"].strip().lower() for e in routing.load()}
    assert not (pool & cases), pool & cases


def test_rules_and_examples_have_no_em_dash():
    assert "—" not in routing.RULES
    assert "—" not in open(routing.PATH, encoding="utf-8").read()


def test_selection_by_words_caps_each_tool_and_honours_exclusions():
    got = routing.select("make a deck for the board on donor retention", k=8, use_embedder=False)
    assert len(got) == 8
    tools = [e["tool"] for e in got]
    assert max(tools.count(t) for t in set(tools)) <= routing.PER_TOOL
    assert tools[0] == "start_deck"
    first = got[0]["id"]
    again = routing.select("make a deck for the board on donor retention", k=8, exclude=[first], use_embedder=False)
    assert first not in [e["id"] for e in again]
    assert routing.select("", k=8, use_embedder=False) == [] and routing.select("anything", k=0, use_embedder=False) == []


def test_the_block_names_its_origin_and_lists_one_line_per_example():
    text = routing.block("transcribe https://youtu.be/abc", k=3, use_embedder=False)
    assert text.startswith("(Routing examples for this request, chosen by IA Next, not written by the person.")
    assert text.count("\n- ") == 3 and "transcribe_video(" in text
    clarify = routing.line([e for e in routing.load() if not e["tool"]][0])
    assert "no tool, reply:" in clarify
    several = routing.line([e for e in routing.load() if e.get("also")][0])
    assert " then " in several


def test_with_block_copies_the_message_and_leaves_the_stored_one_alone():
    m = {"role": "user", "content": "make a deck"}
    out = routing.with_block(m, "(examples)")
    assert out["content"] == "make a deck\n\n(examples)" and m["content"] == "make a deck"
    blocks = {"role": "user", "content": [{"type": "text", "text": "hi"}]}
    out2 = routing.with_block(blocks, "(examples)")
    assert len(out2["content"]) == 2 and len(blocks["content"]) == 1
    assert routing.with_block(m, "") is m


def test_the_system_prompt_carries_the_rules_once():
    conv = agent.Conversation("conv_rules_test")
    assert conv.system.count("Choosing what to do with a request (routing rules)") == 1
    assert "For new research, start a research report task" in agent.SYSTEM
    assert "or a written deliverable, start a research report" not in agent.SYSTEM


def test_web_search_tool_returns_codes_answer_or_says_nothing_was_found(monkeypatch):
    assert "web_search" in _tools()
    assert agent._execute_tool("web_search", {"query": ""}).get("error")
    from ia_next import webanswer
    monkeypatch.setattr(webanswer, "answer", lambda q, ledger=None, **kw: {"reply": "1. Story (Publisher, 27 Nov): link",
                                                                         "items": [{"url": "https://x"}], "window": "today"})
    got = agent._execute_tool("web_search", {"query": "latest AI news"})
    assert got["answer"].startswith("1. Story") and got["items"] and "as written" in got["note"]
    monkeypatch.setattr(webanswer, "answer", lambda q, ledger=None, **kw: None)
    assert agent._execute_tool("web_search", {"query": "latest AI news"})["found"] == 0


def _block(**kw):
    ns = SimpleNamespace(**kw)
    ns.model_dump = lambda exclude_none=True: {k: v for k, v in kw.items() if v is not None}
    return ns


def test_examples_ride_in_the_turn_message_but_not_in_the_stored_conversation(monkeypatch):
    seen = []

    def fake(model, system, messages, ledger, tools=None, **kw):
        seen.append(json.loads(json.dumps(messages, default=str)))
        return "Done.", None, SimpleNamespace(stop_reason="end_turn", content=[_block(type="text", text="Done.")])
    monkeypatch.setattr(providers, "claude", fake)
    monkeypatch.setattr(providers, "is_loaded", lambda m: True)
    from ia_next import reviewer
    monkeypatch.setattr(reviewer, "after_turn", lambda *a, **k: None)
    monkeypatch.setattr(routing, "select", lambda said, k=None, exclude=(), use_embedder=True: [routing.load()[19]])
    conv = agent.Conversation("conv_examples_test")
    conv.messages.append({"role": "user", "content": "make a deck for the store managers"})
    tok = store.TURN.set({"request": "make a deck for the store managers", "conversation": "conv_examples_test"})
    try:
        agent._steps("conv_examples_test", conv, providers.claude, "m", agent.TOOLS, conv.system, 1000, False, [],
                     providers.Ledger(limit_usd=1.0, purpose="test"))
    finally:
        store.TURN.reset(tok)
    sent = seen[0][0]["content"]
    assert sent.startswith("make a deck for the store managers\n\n(Routing examples")
    assert "start_deck(" in sent
    assert conv.messages[0]["content"] == "make a deck for the store managers"      # history keeps what the person wrote
    row = store.conn().execute("SELECT data FROM events WHERE kind = 'routing_examples' ORDER BY rowid DESC LIMIT 1").fetchone()
    assert json.loads(row["data"])["ids"] == [20]
