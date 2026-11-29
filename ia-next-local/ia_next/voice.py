"""The person's own voice, per audience (29 Nov 2026, memory plan approach 7; the hypernetwork-LoRA paper's "a style
profile per audience", done at the prompt on this machine).

The person gives up to three passages they wrote for one audience (the board, students, a client). IA Next measures them
in code (sentence length, how often they say "we" or "you", contractions, questions, lists) and the local model writes
four to six short style rules from them. The person reads the header and approves it; only an approved voice is used.
When work is made for that audience, the writer's fixed header carries it. A blind compare rewrites a paragraph the
person pastes with and without the voice, in a random order, and the person picks.
"""
import json
import random
import re
import time
import uuid

from . import config, memory, providers, store

_TABLE = """CREATE TABLE IF NOT EXISTS voice_profiles (id TEXT PRIMARY KEY, person TEXT, audience TEXT, passages TEXT,
  stats TEXT, rules TEXT, status TEXT, created REAL, updated REAL)"""
MAX_PASSAGES = 3
MIN_WORDS = 40
RULES_SYSTEM = ("You describe how one person writes, from passages they wrote. Return JSON {\"rules\": [...]} with four "
                "to six short rules another writer can follow to sound like them: sentence shape, word choice, how they "
                "open and close, what they avoid. Each rule is one plain sentence under 20 words. Describe only what the "
                "passages show; never their topics, names or facts. A rule is about form only: it never asks the writer "
                "to add anything (a deadline, a request, a call to action, a number), since that would invent facts.")
# (29 Nov live check: a rule "close with a call to action or a deadline" made the rewrite invent "Please vote by Friday")
NO_NEW_FACTS = ("Style only: never add a fact, date, deadline, number, name or request that the text or material does not "
                "already give.")
_FACT = re.compile(r"(?i)\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|may|june|"
                   r"july|august|september|october|november|december|deadline|vote|approv\w*|sign[- ]off|due|"
                   r"please|need (?:your|you to)|by (?:end of|tomorrow|next)|\d[\d,.%]*)\b")


# (29 Nov live check, second run) the reader still wrote "Close with a concrete next step or a specific deadline"
_ADDS_CONTENT = re.compile(r"(?i)\b(?:deadline|call to action|next step|due date|ask (?:for|the reader)|request)s?\b")


def no_new_facts(original, rewrite):
    """Sentences of a rewrite that bring a date, number, deadline or request the original does not hold are dropped."""
    have = {m.group(0).lower() for m in _FACT.finditer(str(original or ""))}
    parts = re.split(r"(?<=[.!?])\s+", str(rewrite or "").strip())
    kept = [p for p in parts if not ({m.group(0).lower() for m in _FACT.finditer(p)} - have)]
    return " ".join(kept).strip()


SCHEMA = {"type": "object", "properties": {"rules": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 6}},
          "required": ["rules"]}


def _db():
    c = store.conn()
    c.execute(_TABLE)
    return c


def _row(r):
    if not r:
        return None
    v = dict(r)
    for k in ("passages", "stats", "rules"):
        try:
            v[k] = json.loads(v.get(k) or ("[]" if k != "stats" else "{}"))
        except ValueError:
            v[k] = [] if k != "stats" else {}
    v["header"] = header(v)
    return v


def measure(passages):
    """What code can see in the passages: average sentence length, the share of sentences opening with "I", "we" or
    "you", contractions, questions and list lines."""
    text = "\n".join(passages)
    sents = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.split()) >= 3]
    words = re.findall(r"[A-Za-z']+", text)
    n = max(1, len(sents))
    first = lambda pat: round(sum(1 for s in sents if re.match(pat, s.strip(), re.I)) / n, 2)
    return {"sentences": len(sents), "avg_words": round(len(words) / n, 1),
            "we": first(r"(?:we|our)\b"), "i": first(r"i\b"), "you": first(r"(?:you|your)\b"),
            "contractions": round(len(re.findall(r"\b\w+'(?:s|re|ve|ll|d|t|m)\b", text, re.I)) / max(1, len(words)) * 100, 1),
            "questions": round(text.count("?") / n, 2), "list_lines": sum(1 for ln in text.splitlines() if re.match(r"\s*(?:[-*•]|\d+[.)])\s", ln))}


def stats_line(st):
    if not st:
        return ""
    bits = [f"sentences average about {round(st.get('avg_words') or 0)} words"]
    who = max((("we", st.get("we", 0)), ("I", st.get("i", 0)), ("you", st.get("you", 0))), key=lambda x: x[1])
    if who[1] >= 0.15:
        bits.append(f"often opens with \"{who[0]}\"")
    bits.append("uses contractions" if (st.get("contractions") or 0) >= 1.0 else "rarely uses contractions")
    if (st.get("questions") or 0) >= 0.1:
        bits.append("asks questions")
    if st.get("list_lines"):
        bits.append("uses short lists")
    return "; ".join(bits)


def header(v):
    rules = [str(r).strip() for r in (v.get("rules") or []) if str(r).strip()][:6]
    st = stats_line(v.get("stats") or {})
    return (" ".join(r if r.endswith(".") else r + "." for r in rules) + (f" Measured: {st}." if st else "")).strip()


def create(audience, passages, call=None):
    """A draft voice for one audience from up to three passages (each at least MIN_WORDS words). Returns the profile."""
    audience = " ".join(str(audience or "").split())[:80]
    if len(audience) < 2:
        raise ValueError("name the audience (for example: the board, first-year students)")
    texts = [str(p or "").strip()[:4000] for p in passages or [] if len(str(p or "").split()) >= MIN_WORDS][:MAX_PASSAGES]
    if not texts:
        raise ValueError(f"paste at least one passage of {MIN_WORDS} words or more that you wrote for this audience")
    st = measure(texts)
    rules = []
    try:
        got, _, _ = (call or providers.chat)(config.SEATS["orchestration"]["primary"], RULES_SYSTEM,
                                             [{"role": "user", "content": "\n\n---\n\n".join(texts)}],
                                             providers.Ledger(limit_usd=1.0, purpose="voice"), max_tokens=500,
                                             json_schema=SCHEMA, effort="low")
        rules = [str(r).strip()[:160] for r in (providers.parse_json(providers.strip_thinking(got)) or {}).get("rules") or []][:6]
    except Exception:
        rules = []
    rules = [r for r in rules if not _ADDS_CONTENT.search(r)]     # form only: a rule never asks for invented content
    vid = "voice_" + uuid.uuid4().hex[:10]
    now = time.time()
    with store._LOCK:
        _db().execute("INSERT INTO voice_profiles VALUES (?,?,?,?,?,?,?,?,?)",
                      (vid, memory.current_person(), audience, json.dumps(texts), json.dumps(st), json.dumps(rules), "draft", now, now))
    store.event("voice_drafted", {"id": vid, "audience": audience, "passages": len(texts), "rules": len(rules)})
    return get(vid)


def get(vid):
    return _row(_db().execute("SELECT * FROM voice_profiles WHERE id = ? AND person = ?", (vid, memory.current_person())).fetchone())


def listing():
    return [{k: v[k] for k in ("id", "audience", "status", "header", "rules", "updated")} | {"passages": len(v["passages"])}
            for v in (_row(r) for r in _db().execute("SELECT * FROM voice_profiles WHERE person = ? AND status != 'retired' "
                                                     "ORDER BY updated DESC", (memory.current_person(),)))]


def _set(vid, **kw):
    kw["updated"] = time.time()
    with store._LOCK:
        _db().execute(f"UPDATE voice_profiles SET {', '.join(k + ' = ?' for k in kw)} WHERE id = ? AND person = ?",
                      (*kw.values(), vid, memory.current_person()))
    return get(vid)


def approve(vid, rules=None):
    """The person read the header and approved it (optionally with their own edits to the rules)."""
    if not get(vid):
        raise KeyError(vid)
    kw = {"status": "active"}
    if isinstance(rules, list):
        kw["rules"] = json.dumps([" ".join(str(r).split())[:160] for r in rules if str(r).strip()][:6])
    store.event("voice_approved", {"id": vid})
    return _set(vid, **kw)


def retire(vid):
    if not get(vid):
        raise KeyError(vid)
    return _set(vid, status="retired")


def match(audience):
    """The approved voice for this audience: the same words either way round ("the board" and "board members"), else a
    voice named for everyone. None when there is none."""
    a = set(re.findall(r"[a-z]{3,}", str(audience or "").lower())) - {"the", "and", "for", "who", "this", "people"}
    best, everyone = None, None
    for r in _db().execute("SELECT * FROM voice_profiles WHERE person = ? AND status = 'active' ORDER BY updated DESC",
                           (memory.current_person(),)):
        v = _row(r)
        words = set(re.findall(r"[a-z]{3,}", v["audience"].lower())) - {"the", "and", "for", "who", "this", "people"}
        if v["audience"].lower() in ("everyone", "everybody", "anyone", "all audiences"):
            everyone = everyone or v
        elif a and words and (words <= a or a <= words or len(words & a) >= 2):
            best = best or v
    return best or everyone


def for_brief(audience, eid=""):
    """The voice header for work made for this audience ("" when none applies or personalization is off here)."""
    try:
        from . import beliefs
        if beliefs.mode_for(eid) == "off":
            return ""
    except Exception:
        pass
    v = match(audience)
    return v["header"] if v else ""


def compare(vid, text, call=None, busy=False):
    """A blind pair: the pasted paragraph rewritten with and without the voice, in a random order."""
    v = get(vid)
    if not v:
        raise KeyError(vid)
    text = str(text or "").strip()[:2000]
    if len(text.split()) < 15:
        raise ValueError("paste a paragraph of at least 15 words to rewrite")
    base = ("Rewrite the paragraph for the audience named. Keep every fact; change only the wording. "
            + NO_NEW_FACTS + " Return only the paragraph.")
    model = config.SEATS["fast"]["primary"] if busy else config.SEATS["orchestration"]["primary"]
    fn = call or providers.chat
    led = providers.Ledger(limit_usd=1.0, purpose="voice compare")
    msg = [{"role": "user", "content": f"Audience: {v['audience']}\n\n{text}"}]
    mine, _, _ = fn(model, base + "\n\nWrite this way (never mention it): " + v["header"], msg, led, max_tokens=600, effort="low")
    plain, _, _ = fn(model, base, msg, led, max_tokens=600, effort="low")
    mine, plain = (re.sub(r"\s+", " ", providers.strip_thinking(x or "")).strip() for x in (mine, plain))
    mine, plain = no_new_facts(text, mine), no_new_facts(text, plain)
    if not mine or not plain:
        raise ValueError("the model returned an empty rewrite; try again")
    from . import blindpairs
    return blindpairs.store_pair(f"voice:{v['audience']}", text, mine, plain, model, kind="voice")


def export_all():
    return [{"audience": v["audience"], "passages": v["passages"], "rules": v["rules"], "status": v["status"]}
            for v in (_row(r) for r in _db().execute("SELECT * FROM voice_profiles WHERE person = ? AND status != 'retired'",
                                                     (memory.current_person(),)))]


def import_all(items):
    n = 0
    for x in items or []:
        try:
            vid = "voice_" + uuid.uuid4().hex[:10]
            now = time.time()
            texts = [str(p)[:4000] for p in x.get("passages") or []][:MAX_PASSAGES]
            with store._LOCK:
                _db().execute("INSERT INTO voice_profiles VALUES (?,?,?,?,?,?,?,?,?)",
                              (vid, memory.current_person(), str(x.get("audience") or "")[:80], json.dumps(texts),
                               json.dumps(measure(texts) if texts else {}), json.dumps(list(x.get("rules") or [])[:6]),
                               "active" if x.get("status") == "active" else "draft", now, now))
            n += 1
        except Exception:
            pass
    return n
