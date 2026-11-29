"""Live check for memory step 4 (preferences on a real tool schema, the voice reader and voice compare on the local
model), run inside the container as a QA person so the owner's memory is never touched. Cleans up after itself."""
import json
import shutil
import time

from ia_next import agent, beliefs, blindpairs, memory, store, voice

QA = "qa-memory-step4-29nov"
PASSAGES = [
    "We met the provost on Tuesday and agreed on one thing: students already use AI every week, so our job is to shape "
    "how, not to stop it. We will publish one rule for coursework this term. We'll test it with two departments first, "
    "then decide in March. You will see the draft before it goes out.",
    "Short version: the pilot worked. Advisers answered twice as many questions, and students said so. We are not "
    "buying a new system. We are giving the advisers we have a better first draft. Next step is the budget line, which "
    "we need from you by Friday.",
]
out = {}
with memory.as_person(QA):
    try:
        props = (next(s for s in agent.TOOLS if s["name"] == "start_deck"))["input_schema"]["properties"]
        cards = [{"key": "brand", "label": "Brand", "value": "nxt",
                  "choices": [{"value": "nxt", "label": "NXT"}, {"value": "nu", "label": "Northeastern"}]}]
        b = beliefs.accept(beliefs.from_choices("start_deck", cards, {"brand": "nu"})[0]["id"])
        beliefs.keep("In decks I want the answer on the first slide", "kind", "start_deck")
        args = beliefs.apply_to_plan("start_deck", {"brand": "nxt", "audience": "the board"}, "", (), props, "make a deck on retail AI")
        out["plan"] = {"brand_enum": (props.get("brand") or {}).get("enum"), "brand_now": args.get("brand"),
                       "applied": args["_prefs_applied"], "listed": args["_preferences"]}
        t0 = time.time()
        v = voice.create("the board", PASSAGES)
        out["voice"] = {"seconds": round(time.time() - t0, 1), "rules": v["rules"], "stats": v["stats"], "header": v["header"]}
        voice.approve(v["id"])
        t1 = time.time()
        pr = voice.compare(v["id"], "The committee will consider the establishment of a policy regarding the utilization of "
                                    "artificial intelligence tools in coursework during the current academic term.")
        out["compare"] = {"seconds": round(time.time() - t1, 1), "a": pr["a"], "b": pr["b"]}
        res = blindpairs.pick(pr["id"], "a")
        out["compare"]["with_voice_was"] = res["personal"]
        args2 = beliefs.apply_to_plan("start_deck", {"brand": "nxt", "audience": "board members"}, "", (), props, "make a deck")
        out["plan_voice"] = args2.get("_voice", {}).get("claim")
    finally:
        with store._LOCK:
            c = store.conn()
            c.execute("DELETE FROM beliefs WHERE person = ?", (QA,))
            c.execute("DELETE FROM voice_profiles WHERE person = ?", (QA,))
            c.execute("DELETE FROM blind_pairs WHERE person = ?", (QA,))
            c.execute("DELETE FROM belief_flags WHERE key LIKE ?", (f"%{QA}%",))
        d = memory._dir()
        if "people" in d:
            shutil.rmtree(d, ignore_errors=True)
        out["cleaned"] = True
print(json.dumps(out, indent=1, ensure_ascii=False))
