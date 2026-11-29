"""Live check for memory step 3 (ledger, setting, blind pair), run inside the container as a QA person so the owner's
memory is never touched. Prints timings and results; cleans up after itself."""
import json
import shutil
import time

from ia_next import agent, beliefs, blindpairs, channels, memory, store

QA = "qa-memory-step3-29nov"
out = {}
cid = channels.conversation_for(QA, "qa", agent.new_conversation)
try:
    t0 = time.time()
    agent.turn(cid, "remember that I write for university leaders")
    agent.turn(cid, "remember that in decks I want the answer on the first slide")
    r = agent.turn(cid, "what do you remember about me?")
    out["ledger"] = {"seconds": round(time.time() - t0, 2), "reply": r["reply"], "tools": [t["tool"] for t in r["trace"]],
                     "told": [b["claim"] for b in r["trace"][0]["output"]["told"]],
                     "workspace": r["trace"][0]["output"]["workspace"]}
    with memory.as_person(QA):
        beliefs.set_person_mode("off")
    conv = agent.get_conversation(cid)
    r = agent.turn(cid, "hi there")
    out["off_small_talk"] = {"reply": r["reply"], "memory_in_prompt": "university leaders" in conv.system}
    with memory.as_person(QA):
        beliefs.set_person_mode("personal")
    r = agent.turn(cid, "What should the opening slide of a deck for a provost say about student AI use?")
    out["model_turn"] = {"reply": r["reply"][:300], "memory_in_prompt": "university leaders" in agent.get_conversation(cid).system}
    with memory.as_person(QA):
        t1 = time.time()
        pair = blindpairs.make(cid)
        out["pair"] = {"seconds": round(time.time() - t1, 1), **{k: pair.get(k) for k in ("question", "a", "b", "error")}}
        if pair.get("id"):
            res = blindpairs.pick(pair["id"], "a")
            out["pair"]["personal_was"] = res["personal"]
            out["pair"]["tally"] = res["tally"]
finally:
    with memory.as_person(QA):
        with store._LOCK:
            c = store.conn()
            c.execute("DELETE FROM beliefs WHERE person = ?", (QA,))
            c.execute("DELETE FROM belief_flags WHERE key IN (?, ?)", (f"offered:{cid}", f"mode:{QA}"))
            c.execute("DELETE FROM blind_pairs WHERE person = ?", (QA,))
            c.execute("DELETE FROM channel_links WHERE person_key = ?", (QA,))
            for table, col in (("conversation_state", "id"), ("transcripts", "conversation")):
                try:
                    c.execute(f"DELETE FROM {table} WHERE {col} = ?", (cid,))
                except Exception:
                    pass
        d = memory._dir()
        if "people" in d:
            shutil.rmtree(d, ignore_errors=True)
    out["cleaned"] = True
print(json.dumps(out, indent=1, ensure_ascii=False))
