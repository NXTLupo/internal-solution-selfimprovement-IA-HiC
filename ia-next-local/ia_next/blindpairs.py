"""Opt-in blind pairs: does personal memory make IA Next's answers better for this person? (29 Nov 2026, memory plan
approach 9; "How we will know": the person's blind preference, never a model judge.)

When the person asks for a comparison, their last question is answered twice on the local model: once with what they
asked IA Next to remember that applies there, once without any personal memory. The two answers come back as A and B in
a random order; the person picks the one that reads better for them, and the pick is kept. The tally ("you preferred the
personal answer 7 of 9 times") sits in the memory ledger. Nothing runs unless the person presses Compare.
"""
import random
import re
import time
import uuid

from . import config, memory, providers, store

_TABLE = """CREATE TABLE IF NOT EXISTS blind_pairs (id TEXT PRIMARY KEY, person TEXT, conversation TEXT, question TEXT,
  a_text TEXT, b_text TEXT, a_is_personal INTEGER, pick TEXT DEFAULT '', model TEXT, seconds REAL, created REAL, picked REAL,
  kind TEXT DEFAULT 'memory')"""
SYSTEM = ("You are IA Next, a research partner. Answer the person's question in at most five short sentences, plainly, "
          "the way a knowledgeable colleague would. No lists, no markdown, no emoji. Never state a number unless it is in "
          "the question.")


_MIGRATED = set()


def _db():
    c = store.conn()
    c.execute(_TABLE)
    if id(c) not in _MIGRATED:                # (step 4) memory pairs and voice pairs are counted apart (once per database)
        if "kind" not in {r[1] for r in c.execute("PRAGMA table_info(blind_pairs)")}:
            c.execute("ALTER TABLE blind_pairs ADD COLUMN kind TEXT DEFAULT 'memory'")
        _MIGRATED.add(id(c))
    return c


def store_pair(conversation, question, with_it, without_it, model, kind="memory", seconds=0.0):
    """Keep one blind pair; the order is random and only the server knows it. Returns {"id", "question", "a", "b"}."""
    a_with = random.random() < 0.5
    pid = "pair_" + uuid.uuid4().hex[:12]
    a, b = (with_it, without_it) if a_with else (without_it, with_it)
    with store._LOCK:
        _db().execute("INSERT INTO blind_pairs (id, person, conversation, question, a_text, b_text, a_is_personal, model, seconds, created, kind) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?)", (pid, memory.current_person(), conversation, question, a, b, int(a_with), model,
                                                         round(seconds, 1), time.time(), kind))
    store.event("blind_pair_made", {"id": pid, "kind": kind, "model": model, "seconds": round(seconds, 1)})
    return {"id": pid, "question": question, "a": a, "b": b, "kind": kind}


def last_question(conversation):
    """The person's own words in their newest turn of this conversation (from the turn records, never the page note)."""
    r = store.conn().execute("SELECT said FROM transcripts WHERE conversation = ? AND person = ? ORDER BY ts DESC LIMIT 1",
                             (conversation, memory.current_person())).fetchone()
    said = re.sub(r"^\([^)]*\)\s*", "", str((r["said"] if r else "") or "")).strip()
    return said[:1200]


def _memory_text(question, focus):
    from . import beliefs
    lines = [f"- {b['claim']}" + ("" if b["scope_kind"] == "always" else f" (for {b['scope_label']})")
             for b in beliefs.relevant(question, {"engagement_id": focus, "mode": "personal"})]
    # (29 Nov live check: the personal answer said "This aligns with your preference for ...", which gave the pair away and
    # announced the memory) the memory shapes the answer silently
    return ("What this person has asked you to remember. Let it shape the answer only where it changes it. Never mention "
            "it, never say you remember or know anything about them, and never refer to their preferences:\n"
            + "\n".join(lines)) if lines else ""


_TELL = re.compile(r"(?i)\b(?:your (?:preference|preferences|memory|profile)|you (?:told me|mentioned|said you|prefer)|as you (?:like|prefer|asked)|"
                   r"i remember|i know you|aligns with your|based on (?:your|what you))\b")


def _drop_tells(text):
    """Sentences that point at the person's memory leave a personal answer, so the pair stays blind."""
    parts = re.split(r"(?<=[.!?])\s+", text)
    kept = [p for p in parts if not _TELL.search(p)]
    return " ".join(kept).strip() or text


def make(conversation, focus="", call=None, busy=False):
    """{"id", "question", "a", "b"} or {"error"}. Two local calls; the order is random and only the server knows it."""
    q = last_question(conversation)
    if len(q) < 3:
        return {"error": "Ask a question first; the comparison answers your newest one."}
    mem = _memory_text(q, focus)
    if not mem:
        return {"error": "There is nothing in your memory that applies to that question yet, so both answers would be the same."}
    model = config.SEATS["fast"]["primary"] if busy else config.SEATS["orchestration"]["primary"]
    tok = providers.ON_PROCESSOR.set(True) if busy else None
    t0 = time.time()
    try:
        fn = call or providers.chat
        ledger = providers.Ledger(limit_usd=1.0, purpose="blind pair")
        personal, _, _ = fn(model, SYSTEM + "\n\n" + mem, [{"role": "user", "content": q}], ledger, max_tokens=400, effort="low")
        plain, _, _ = fn(model, SYSTEM, [{"role": "user", "content": q}], ledger, max_tokens=400, effort="low")
    except Exception as e:
        return {"error": f"The model did not answer ({type(e).__name__}). Try again in a moment."}
    finally:
        if tok is not None:
            providers.ON_PROCESSOR.reset(tok)
    personal, plain = (re.sub(r"\s+", " ", providers.strip_thinking(x or "")).strip() for x in (personal, plain))
    personal = _drop_tells(personal)
    if not personal or not plain:
        return {"error": "The model returned an empty answer. Try again in a moment."}
    return store_pair(conversation, q, personal, plain, model, kind="memory", seconds=time.time() - t0)


def pick(pid, choice):
    """The person's pick ("a" or "b"); returns which one used their memory, and the running tally."""
    if choice not in ("a", "b"):
        raise ValueError("pick a or b")
    r = _db().execute("SELECT * FROM blind_pairs WHERE id = ? AND person = ?", (pid, memory.current_person())).fetchone()
    if not r:
        raise KeyError(pid)
    if not r["pick"]:
        with store._LOCK:
            _db().execute("UPDATE blind_pairs SET pick = ?, picked = ? WHERE id = ?", (choice, time.time(), pid))
        store.event("blind_pair_picked", {"id": pid, "personal_won": (choice == "a") == bool(r["a_is_personal"])})
    from . import beliefs
    kind = (dict(r).get("kind") or "memory")
    return {"personal": "a" if r["a_is_personal"] else "b", "kind": kind, "tally": beliefs.pair_tally(kind)}
