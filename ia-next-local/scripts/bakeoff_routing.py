"""Routing before and after the owner's rules and the 100 few-shot examples (27 Nov 2026). Run inside the app container
when the app is idle:

    docker exec -i -e PYTHONPATH=/app -w /app ia-next-local python scripts/bakeoff_routing.py [sets]

sets: any of original, held_out, pool (default all three). Each request goes to the conversation model once per mode and
the first tool it calls is compared with the expected one (None when no tool should be called). The code router is
bypassed on purpose: this measures the model's own choice, which is what a request the router cannot place gets.

  before: the prompt and tools as they were (no routing rules, no examples, no web_search tool)
  after:  the routing rules in the system prompt, the closest examples with the message, web_search available

Sets: original = the 15 cases of bakeoff_tools.py; held_out = 45 requests written apart from the examples; pool = each
of the 250 examples with its own entry left out of the examples shown. On the pool the first call's arguments are
checked too (kind, brand, mode, packs, subreddits and the like) and a request naming several outputs must get every
call. Writes data/bakeoff_routing.json."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bakeoff_tools import CASES, wait_idle  # noqa: E402

from ia_next import agent, config, providers, routing  # noqa: E402

HELD_OUT = [
    ("Any news today about Amazon's Rufus assistant?", "web_search"),
    ("Search online for the latest FTC guidance on AI advertising", "web_search"),
    ("Research AI adoption at community colleges with the higher ed pack", "start_research_report"),
    ("I need a cited study of how airlines use AI for rebooking; include Skift", "start_research_report"),
    ("Turn our findings into slides for the marketing VP", "start_deck"),
    ("Swap slide 5 for a quote from a student", "revise_slide"),
    ("Rebrand the deck for Northeastern", "rebrand_deck"),
    ("Map a nurse's shift handoff journey", "start_journey_map"),
    ("Personas for first-generation college applicants", "start_artifact"),
    ("A competitive teardown of the AI features at Expedia, Booking and Hopper", "start_artifact"),
    ("Give me an executive summary one-pager on the donor research", "start_artifact"),
    ("What topics keep coming up across the patient interviews?", "start_themes"),
    ("Sketch a process diagram of how claims move through the team", "start_diagram"),
    ("Infographic on AI shopping trends for Instagram", "start_diagram"),
    ("Side-by-side table of CRM vendors by AI features and price", "start_datatable"),
    ("Make it into a podcast episode", "start_audio_overview"),
    ("What are people on r/college saying about AI detectors?", "start_social_analysis"),
    ("Pull findings out of the focus group notes I uploaded", "analyze_uploads"),
    ("https://youtu.be/xyz987abcd transcribe please", "transcribe_video"),
    ("Design clickable screens for an AI benefits advisor app", "start_prototype"),
    ("Is the report still running?", "task_status"),
    ("Cancel the prototype", "stop_task"),
    ("What do we already have on Kroger?", "recall"),
    ("Keep in mind that I want sources from this month only", "remember"),
    ("Every Friday, rerun the Reddit listening on r/NEU", "schedule_task"),
    ("What's the weather in Boston tomorrow?", "web_search"),
    ("Look up who the new CEO of Starbucks is", "web_search"),
    ("A deck and a mind map from the advising interviews", "start_deck"),
    ("Send the findings to kim@example.com", "send_email"),
    ("Paint me an image of a crowded career fair", "generate_image"),
    ("I'd like a narrated video version of the findings", "start_audio_overview"),
    ("Read section 3 of the healthcare report", "read_report"),
    ("List everything in the retail engagement", "list_engagements"),
    ("Erase the note about my old address", "forget"),
    ("Write the requirements doc for a parking app", "start_artifact"),
    ("Recommend next steps for the client's loyalty program from what we found", "start_artifact"),
    ("Visual map of the ideas in the transcripts", "start_diagram"),
    ("Gather fresh evidence on AI pharmacists from the healthcare pack", "start_research_report"),
    ("Organize the comments into topics", "start_themes"),
    ("Explain vector databases for the sales team in a document", "start_artifact"),
    ("Make slide 6 less wordy", "revise_slide"),
    ("Track r/nursing on AI charting tools", "start_social_analysis"),
    ("Clickable flow for booking a campus tour", "start_prototype"),
    ("What did we learn last time about grocery delivery?", "recall"),
    ("Kill the running deck job", "stop_task"),
]
# Arguments compared for the pool's examples (the held-out sets are scored on the tool alone): exact for fixed choices,
# "contains" for lists (every expected pack, outlet, subreddit or source must be among those sent)
EXACT = ("kind", "brand", "mode", "family", "format", "length", "orientation", "density", "sort", "time_window",
         "slide_number", "render_mode", "part")
CONTAINS = ("packs", "publications", "subreddits", "required_sources")

NEW_LINE = ("- For new research, start a research report task with a complete brief: audience, goal, scope, structure, "
            "constraints, and up to five success criteria. Infer the brief from the request; ask at most one clarifying "
            "question, and only when the answer would change the work. A named output (a deck, a brief, themes, a table, "
            "audio) goes to its own tool, as the routing rules below say.")
OLD_LINE = ("- For research, analysis or a written deliverable, start a research report task with a complete brief: audience, "
            "goal, scope, structure, constraints, and up to five success criteria. Infer the brief from the request; ask at "
            "most one clarifying question, and only when the answer would change the work.")


# Real turns carry the page's note on the focused engagement (app.py: "(Focused engagement: ...)"), so the model knows
# which engagement and which tasks a request means. Without it the model first spends a call finding the engagement
# (first run, 27 Nov: "Draw a mind map ..." went to list_engagements), which is not a routing error. Every request here
# carries the same note, in both modes.
FOCUS = ("(Focused engagement: AI in retail and higher education [eng_eval01]. Its work, newest first:\n"
         "- deck (done) [task_deck01]: Deck ready in the NXT Humans brand: 12 slides, 4 images, 3 verified quotes.\n"
         "- journey_map (running) [task_jmap01]: Journey map of a student choosing a co-op, step 2 of 4.\n"
         "- prototype (running) [task_proto01]: Prototype of an AI advising assistant, building screens.\n"
         "- audio_overview (done) [task_audio01]: Script ready: a deep-dive of 14 minutes, voices not yet rendered.\n"
         "- social_analysis (done) [task_reddit01]: Reddit listening on r/retail: 6 themes from 48 posts. Covers: last 30 days.\n"
         "- research_report (done) [task_rep01]: Report ready: 31 findings with quotes from 62 sources.\n"
         "- research_report (failed) [task_fail01]: The research step stopped: the model server was restarting.\n"
         "Files uploaded in this engagement (3): Student interview 1 [S40], Student interview 2 [S41], Survey export [S42].)\n")
HOPS = ("use_skill", "update_plan")      # steps that come before the work in a real turn: run them, then read the next call


def ask(system, said, tools):
    """The first working call for a request: a skill load or a plan step is run and the model asked again (at most twice),
    as the real loop does. Returns (calls of the deciding reply, seconds, prompt tokens, hops taken)."""
    led = providers.Ledger(limit_usd=1.0, purpose="bakeoff_routing")
    t0 = time.time()
    msgs = [{"role": "user", "content": FOCUS + said}]
    hops, tok = [], 0
    for _ in range(3):
        text, usage, resp = providers.claude(config.SEATS["orchestration"]["primary"], system, msgs, led, tools=tools,
                                             max_tokens=700, effort="medium")
        tok += getattr(usage, "input_tokens", 0) or 0
        uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]
        if not uses or uses[0].name not in HOPS or len(hops) >= 2:
            break
        u = uses[0]
        hops.append(u.name + (f":{(u.input or {}).get('name')}" if u.name == "use_skill" else ""))
        result = agent._execute_tool(u.name, dict(u.input or {}))
        msgs += [{"role": "assistant", "content": [{"type": "tool_use", "id": u.id, "name": u.name, "input": u.input}]},
                 {"role": "user", "content": [{"type": "tool_result", "tool_use_id": u.id,
                                               "content": json.dumps(result, default=str)[:12000]}]}]
    return uses, round(time.time() - t0, 1), tok, hops


def args_right(expected, sent):
    """(right, wrong keys) for the arguments an example names, against the first call's arguments."""
    wrong = []
    for k, v in (expected or {}).items():
        if k in EXACT and v not in ("", None):
            if str(sent.get(k, "")).strip().lower() != str(v).strip().lower():
                wrong.append(k)
        elif k in CONTAINS and v:
            have = {str(x).strip().lower().replace("r/", "").replace("reddit:", "") for x in (sent.get(k) or [])}
            if not {str(x).strip().lower().replace("r/", "").replace("reddit:", "") for x in v} <= have:
                wrong.append(k)
    return not wrong, wrong


def main():
    want = set(sys.argv[1:]) or {"original", "held_out", "pool"}
    conv = agent.Conversation("conv_bakeoff_routing")
    after_system = conv.system
    before_system = after_system.replace("\n\n" + routing.RULES, "").replace(NEW_LINE, OLD_LINE)
    assert before_system != after_system and routing.RULES not in before_system
    before_tools = [t for t in agent.TOOLS if t["name"] != "web_search"]
    routing._vectors(routing.load())                       # warm the example vectors so no turn falls back to words
    sets = []
    if "original" in want:
        sets += [("original", said, tool, None, None) for said, tool in CASES]
    if "held_out" in want:
        sets += [("held_out", said, tool, None, None) for said, tool in HELD_OUT]
    if "pool" in want:
        sets += [("pool", e["request"], e["tool"] or None, e["id"], e) for e in routing.load()]
    rows = []
    for name, said, expected, own, ex in sets:
        row = {"set": name, "request": said, "expected": expected}
        if ex is not None:
            row["expected_calls"] = [ex["tool"]] + [c["tool"] for c in ex.get("also") or []] if ex["tool"] else []
        for mode in ("before", "after"):
            wait_idle()
            try:
                if mode == "before":
                    uses, secs, tok, hops = ask(before_system, said, before_tools)
                else:
                    shown = routing.select(said, exclude=[own] if own else [])
                    msg = routing.with_block({"role": "user", "content": said}, routing.text_for(shown))["content"]
                    uses, secs, tok, hops = ask(after_system, msg, agent.TOOLS)
                    row["examples"] = [e["id"] for e in shown]
                first = uses[0] if uses else None
                rec = {"chosen": first.name if first else None, "calls": [u.name for u in uses], "hops": hops,
                       "input": dict(first.input or {}) if first else {}, "seconds": secs, "input_tokens": tok}
                if ex is not None and ex["tool"] and rec["chosen"] == ex["tool"]:
                    rec["args_ok"], rec["args_wrong"] = args_right(ex.get("args"), rec["input"])
                if ex is not None and ex.get("also"):
                    rec["all_calls"] = all(c in rec["calls"] for c in row["expected_calls"])
                row[mode] = rec
            except Exception as e:
                row[mode] = {"chosen": "(error)", "calls": [], "error": f"{type(e).__name__}: {str(e)[:160]}"}
        rows.append(row)
        print(json.dumps({"set": name, "request": said[:70], "expected": expected,
                          "before": row["before"].get("chosen"), "after": row["after"].get("chosen"),
                          "args_wrong": row["after"].get("args_wrong")}), flush=True)
    summary = {}
    for name in sorted({r["set"] for r in rows}):
        rs = [r for r in rows if r["set"] == name]
        summary[name] = {}
        for mode in ("before", "after"):
            s = {"tool_right": sum(1 for r in rs if r[mode].get("chosen") == r["expected"]), "of": len(rs),
                 "mean_seconds": round(sum(r[mode].get("seconds") or 0 for r in rs) / len(rs), 1),
                 "mean_input_tokens": int(sum(r[mode].get("input_tokens") or 0 for r in rs) / len(rs))}
            if name == "pool":
                s["tool_and_args_right"] = sum(1 for r in rs if r[mode].get("chosen") == r["expected"]
                                               and r[mode].get("args_ok", True))
                multi = [r for r in rs if len(r.get("expected_calls") or []) > 1]
                s["several_outputs_all_called"] = f"{sum(1 for r in multi if r[mode].get('all_calls'))} of {len(multi)}"
                wrong = {}
                for r in rs:
                    for k in r[mode].get("args_wrong") or []:
                        wrong[k] = wrong.get(k, 0) + 1
                s["args_wrong_by_key"] = wrong
            by_tool = {}
            for r in rs:
                t = r["expected"] or "(no tool)"
                hit = r[mode].get("chosen") == r["expected"]
                a, b = by_tool.get(t, (0, 0))
                by_tool[t] = (a + int(hit), b + 1)
            s["misses_by_expected_tool"] = {t: f"{a} of {b}" for t, (a, b) in sorted(by_tool.items()) if a < b}
            summary[name][mode] = s
    out = {"at": time.time(), "summary": summary, "rows": rows}
    with open(os.path.join(config.DATA_DIR, "bakeoff_routing.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(summary, indent=1), flush=True)


if __name__ == "__main__":
    main()
