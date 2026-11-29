"""Live check for memory step 2 (beliefs, remember, profile, offer, per-turn block), run inside the container as a QA
person so the owner's memory is never touched. Prints timings and what each turn carried; cleans up after itself."""
import json
import time

from ia_next import agent, beliefs, channels, memory, store

QA = "qa-memory-step2-29nov"
out = {}


def turn(cid, text):
    t0 = time.time()
    r = agent.turn(cid, text)
    secs = round(time.time() - t0, 1)
    evs = [dict(e) for e in store.conn().execute(
        "SELECT kind, data FROM events WHERE kind IN ('beliefs_used', 'belief_offered', 'memory_refreshed') AND id > ? ORDER BY id",
        (turn.last,))]
    turn.last = store.conn().execute("SELECT MAX(id) FROM events").fetchone()[0]
    return {"said": text, "seconds": secs, "reply": r["reply"][:400], "tools": [t["tool"] for t in r.get("trace") or []],
            "trace_out": [{k: (t.get("output") or {}).get(k) for k in ("belief", "options", "questions") if (t.get("output") or {}).get(k)}
                          for t in r.get("trace") or []], "events": [{"kind": e["kind"], "data": json.loads(e["data"])} for e in evs]}


turn.last = store.conn().execute("SELECT MAX(id) FROM events").fetchone()[0]
cid = channels.conversation_for(QA, "qa", agent.new_conversation)
try:
    out["remember_kind"] = turn(cid, "remember that in decks I want the answer on the first slide")
    out["remember_always"] = turn(cid, "remember that I write for university leaders")
    out["profile"] = turn(cid, "get to know me")
    out["model_turn"] = turn(cid, "In one sentence: what should the first slide of my next deck on retail AI say?")
    with memory.as_person(QA):
        cards = [{"key": "brand", "label": "Brand", "value": "nxt",
                  "choices": [{"value": "nxt", "label": "NXT"}, {"value": "nu", "label": "Northeastern"}]}]
        beliefs.from_choices("start_deck", cards, {"brand": "nu"})
        beliefs.from_choices("start_deck", cards, {"brand": "nu"})
    out["offer"] = turn(cid, "thanks!")
    with memory.as_person(QA):
        out["beliefs"] = [{k: b[k] for k in ("claim", "status", "scope_label", "told", "source_kind", "uses")} for b in beliefs.all_beliefs()]
        out["user_md"] = memory.entries("USER.md")
finally:
    with memory.as_person(QA):                       # clean up: the QA person's beliefs, memory files and channel link
        import os
        import shutil
        with store._LOCK:
            c = store.conn()
            c.execute("DELETE FROM beliefs WHERE person = ?", (QA,))
            c.execute("DELETE FROM belief_flags WHERE key = ?", (f"offered:{cid}",))
            c.execute("DELETE FROM channel_links WHERE person_key = ?", (QA,))
            for table, col in (("conversation_state", "id"), ("transcripts", "conversation")):
                try:
                    c.execute(f"DELETE FROM {table} WHERE {col} = ?", (cid,))
                except Exception:
                    pass
        d = memory._dir()
        if QA in d or "people" in d:
            shutil.rmtree(d, ignore_errors=True)
    out["cleaned"] = True
print(json.dumps(out, indent=1, ensure_ascii=False))
