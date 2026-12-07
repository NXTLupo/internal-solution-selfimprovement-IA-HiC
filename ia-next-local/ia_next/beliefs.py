"""Beliefs about the person, with scope and status (owner, 29 Nov 2026; plans/memory-2026-11-29/MEMORY-PLAN.md, approaches 4
and 5).

Memory used to be bullet strings in USER.md and MEMORY.md with no scope, no status and no evidence, so "What do you
remember about me?" could only recite or say "empty". A belief is a row, as the owner's research recommends:
- the claim, in the person's own words when they told it, and the evidence it rests on; told by the person or inferred
  from what they chose (SAG-Mem: no model writes at write time; the words are theirs);
- a scope (HabitusMem: "always" or situational): everything, one client, one engagement, or one kind of work;
- a status: proposed (noticed, waiting for a yes: nothing inferred is used until the person says yes), active,
  superseded (by a newer belief that names it), retracted (the person said forget: the content is gone, a few topic
  words stay so it is never proposed again), stale (its source changed; MemShift's detection, kept apart from repair);
- a usefulness score from the person's own signals (Leto): u = (K * u0 + confirms) / (K + confirms + corrections);
  a belief under SERVE is kept but not used.
USER.md and MEMORY.md stay the readable record of the beliefs that apply everywhere, with their version history; a
scoped belief lives here (and, for an engagement, in its notes), so it never reaches turns outside its scope.
Everything is local: SQLite and the local embedding model.
"""
import hashlib
import json
import re
import threading
import time
import uuid

from . import brands as _brands
from . import store

SCOPES = ("always", "client", "engagement", "kind")
STATUSES = ("proposed", "active", "superseded", "retracted", "stale")
K, SERVE = 2.0, 0.4
U0 = {True: 0.8, False: 0.5}             # a belief the person stated starts higher than one inferred
RELEVANT = 0.5                           # a belief bears on a message by meaning (claim against the message)
SMALL_POOL = 8                           # up to this many applicable beliefs all ride along; more are ranked by meaning
OFFER_SEEN = 2                           # an inferred belief is offered once it has been seen this many times
OFFER_GAP = 6 * 3600                     # at most one offer per conversation, and none sooner than this after the last

_TABLE = """CREATE TABLE IF NOT EXISTS beliefs (
  id TEXT PRIMARY KEY, person TEXT, claim TEXT, evidence TEXT, source TEXT, source_kind TEXT, source_hash TEXT,
  told INTEGER, scope_kind TEXT, scope TEXT, scope_label TEXT, anchors TEXT DEFAULT '[]', status TEXT, supersedes TEXT,
  valid_from REAL, valid_until REAL, u0 REAL, uses INTEGER DEFAULT 0, confirms INTEGER DEFAULT 0, corrections INTEGER DEFAULT 0,
  seen INTEGER DEFAULT 1, not_here TEXT DEFAULT '[]', topic TEXT, offered REAL DEFAULT 0, created REAL, updated REAL, author TEXT,
  pref TEXT DEFAULT '', source_ref TEXT DEFAULT '', stale_reason TEXT DEFAULT '')"""
_FLAGS = "CREATE TABLE IF NOT EXISTS belief_flags (key TEXT PRIMARY KEY, value TEXT)"


_MIGRATED = set()


def _db():
    c = store.conn()
    c.execute(_TABLE)
    c.execute(_FLAGS)
    if id(c) not in _MIGRATED:                    # (step 4) once per database: a table made by step 2 gains the new columns
        have = {r[1] for r in c.execute("PRAGMA table_info(beliefs)")}
        if "pref" not in have:
            c.execute("ALTER TABLE beliefs ADD COLUMN pref TEXT DEFAULT ''")
        if "source_ref" not in have:              # (step 4, change detection) what the belief was drawn from
            c.execute("ALTER TABLE beliefs ADD COLUMN source_ref TEXT DEFAULT ''")
        if "stale_reason" not in have:            # (step 4, change detection) why a belief may be out of date
            c.execute("ALTER TABLE beliefs ADD COLUMN stale_reason TEXT DEFAULT ''")
        _MIGRATED.add(id(c))
    return c


def _person():
    from . import memory
    return memory.current_person()


def _row(r):
    if not r:
        return None
    b = dict(r)
    b["told"] = bool(b.get("told"))
    for k in ("anchors", "not_here"):
        try:
            b[k] = json.loads(b.get(k) or "[]")
        except ValueError:
            b[k] = []
    try:
        b["pref"] = json.loads(b.get("pref") or "{}") or {}
    except ValueError:
        b["pref"] = {}
    b["utility"] = utility(b)
    return b


def utility(b):
    n = int(b.get("confirms") or 0) + int(b.get("corrections") or 0)
    return round((K * float(b.get("u0") or 0.5) + int(b.get("confirms") or 0)) / (K + n), 3)


_STOP = set("that this with from have will they them their there what when where which would should could about into "
            "always never prefer prefers like likes uses using want wants person user client work remember please".split())


def _topic_words(claim):
    words = [re.sub(r"'s$", "", w.lower()) for w in re.findall(r"[A-Za-z][A-Za-z'\-]{3,}", str(claim or ""))]
    return [w for w in words if w not in _STOP and len(w) > 3]


def topic_of(claim):
    """A few words naming what a belief is about, kept when its content is forgotten."""
    return " ".join(_topic_words(claim)[:4])


def _tombstoned(claim, topics):
    """True when every word of a forgotten belief's topic (two words at least) is in this claim."""
    have = set(_topic_words(claim))
    return any(len(t.split()) >= 2 and set(t.split()) <= have for t in topics if t)


def kind_label(tool):
    """"start_deck" -> "decks"."""
    try:
        from . import plan
        name = plan.KINDS.get(tool, (str(tool).replace("start_", "").replace("_", " "),))[0].lower()
    except Exception:
        name = str(tool).replace("start_", "").replace("_", " ")
    return name if name.endswith("s") else name + "s"


def scope_label(scope_kind, scope):
    if scope_kind == "always":
        return "everything"
    if scope_kind == "engagement":
        return (store.get_engagement(scope) or {}).get("title") or scope
    if scope_kind == "kind":
        return kind_label(scope)
    return scope


def source_hash(text):
    return hashlib.sha256(str(text or "").encode("utf-8", "ignore")).hexdigest()[:16] if text else ""


def _clean(claim):
    return " ".join(str(claim or "").split())[:400]


def add(claim, told, evidence="", source="", source_kind="conversation", scope_kind="always", scope="", status=None,
        author="person", anchors=None, supersedes="", source_text=""):
    """A belief, or the same one already held. A repeat counts as seen again; a told repeat of a proposed belief makes
    it active. Returns the belief. Raises ValueError for an empty claim, an unknown scope, or an inferred claim on a
    topic the person asked to forget."""
    claim = _clean(claim)
    if len(claim) < 3:
        raise ValueError("say a little more (at least three characters)")
    if scope_kind not in SCOPES:
        raise ValueError(f"scope is one of {', '.join(SCOPES)}")
    scope = "" if scope_kind == "always" else str(scope or "").strip()
    if scope_kind != "always" and not scope:
        raise ValueError("a scoped belief needs its client, engagement or kind of work")
    person, now = _person(), time.time()
    c = _db()
    with store._LOCK:
        for r in c.execute("SELECT * FROM beliefs WHERE person = ? AND scope_kind = ? AND scope = ? AND status IN ('proposed', 'active')",
                           (person, scope_kind, scope)).fetchall():
            if r["claim"].lower() == claim.lower():
                status_now = "active" if (told or r["status"] == "active") else "proposed"
                c.execute("UPDATE beliefs SET seen = seen + 1, status = ?, told = ?, updated = ?, "
                          "evidence = CASE WHEN ? != '' THEN ? ELSE evidence END WHERE id = ?",
                          (status_now, int(bool(told) or bool(r["told"])), now, evidence or "", str(evidence or "")[:600], r["id"]))
                return get(r["id"])
        if not told:
            from . import memory
            low = claim.lower()
            gone = [f for f in memory._forgotten() if f]
            tomb = {r["topic"] for r in c.execute("SELECT topic FROM beliefs WHERE person = ? AND status = 'retracted'", (person,))}
            if any(f in low for f in gone) or _tombstoned(claim, tomb):
                raise ValueError("the person asked to forget this; it is not proposed again")
        bid = "bel_" + uuid.uuid4().hex[:12]
        status = status or ("active" if told else "proposed")
        c.execute("INSERT INTO beliefs (id, person, claim, evidence, source, source_kind, source_hash, told, scope_kind, scope, "
                  "scope_label, anchors, status, supersedes, valid_from, valid_until, u0, topic, created, updated, author) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (bid, person, claim, str(evidence or "")[:600], str(source or "")[:200], source_kind, source_hash(source_text),
                   int(bool(told)), scope_kind, scope, scope_label(scope_kind, scope), json.dumps(anchors or []),
                   status, supersedes, now, None, U0[bool(told)], topic_of(claim), now, now, author))
    store.event("belief_added", {"id": bid, "told": bool(told), "scope": scope_kind, "status": status, "source_kind": source_kind})
    return get(bid)


def get(bid):
    return _row(_db().execute("SELECT * FROM beliefs WHERE id = ?", (str(bid),)).fetchone())


def all_beliefs(statuses=("active", "proposed", "stale"), person=None):
    q = f"SELECT * FROM beliefs WHERE person = ? AND status IN ({','.join('?' * len(statuses))}) ORDER BY updated DESC"
    return [_row(r) for r in _db().execute(q, (person or _person(), *statuses))]


def _set(bid, **kw):
    kw["updated"] = time.time()
    with store._LOCK:
        _db().execute(f"UPDATE beliefs SET {', '.join(k + ' = ?' for k in kw)} WHERE id = ?", (*kw.values(), bid))
    return get(bid)


def _must(bid):
    b = get(bid)
    if not b:
        raise KeyError(bid)
    return b


def accept(bid, scope_kind=None, scope=None):
    """The person said yes to a proposed belief (optionally narrowing where it applies)."""
    b = _must(bid)
    if scope_kind and (scope_kind, scope or "") != (b["scope_kind"], b["scope"]):
        b = rescope(bid, scope_kind, scope)
    b = _set(b["id"], status="active", told=1, confirms=int(b["confirms"]) + 1)
    _sync_files(None, b)
    store.event("belief_accepted", {"id": b["id"]})
    detect_conflicts(b)
    return b


def decline(bid):
    """"No" to a proposed belief: it is retracted and never offered again."""
    return retract(bid, reason="declined")


def confirm(bid):
    b = _must(bid)
    return _set(bid, confirms=int(b["confirms"]) + 1)


def correct(bid):
    """"Wrong": counts against the belief and forgets it (the person's word decides)."""
    b = _must(bid)
    _set(bid, corrections=int(b["corrections"]) + 1)
    return forget(bid)


def not_here(bid, scope_kind, scope):
    """"Not here": the belief stays, but is no longer used in this client, engagement or kind of work."""
    b = _must(bid)
    where = f"{scope_kind}:{scope}"
    return _set(bid, not_here=json.dumps(sorted(set(b["not_here"]) | {where})), corrections=int(b["corrections"]) + 1)


def retract(bid, reason="forget"):
    """The content is gone, only a few topic words stay so it is never proposed again (HabitusMem's tombstone; the
    content is never shown again). Files are left to the caller (forget() handles them)."""
    b = _must(bid)
    if b["status"] == "retracted":
        return b
    store.event("belief_retracted", {"id": bid, "reason": reason})
    return _set(bid, status="retracted", claim="(forgotten at your request)", evidence="", source="", valid_until=time.time())


def retract_matching(match):
    """memory.forget(match) retracts every belief whose claim contains the phrase."""
    m = " ".join(str(match or "").split()).lower()
    if len(m) < 3:
        return []
    out = []
    for b in all_beliefs(("active", "proposed", "stale")):
        if m in b["claim"].lower():
            retract(b["id"])
            out.append(b["id"])
    return out


def forget(bid):
    """Forget one belief from the page: its entry leaves USER.md, MEMORY.md and the engagement notes, its phrase is kept
    so nothing proposes it again, and the belief is retracted."""
    b = _must(bid)
    if b["status"] != "retracted":
        from . import memory
        try:
            memory.forget(b["claim"])
        except Exception:
            pass
        retract(bid)
    return get(bid)


def rescope(bid, scope_kind, scope=""):
    """Where a belief applies, changed by the person: a new version with the new scope supersedes it, and the readable
    files follow (an everywhere belief is in MEMORY.md or USER.md; a scoped one is not)."""
    old = _must(bid)
    if scope_kind not in SCOPES:
        raise ValueError(f"scope is one of {', '.join(SCOPES)}")
    scope = "" if scope_kind == "always" else str(scope or "").strip()
    if (scope_kind, scope) == (old["scope_kind"], old["scope"]):
        return old
    _set(bid, status="superseded", valid_until=time.time())
    new = add(old["claim"], told=old["told"], evidence=old["evidence"], source=old["source"], source_kind=old["source_kind"],
              scope_kind=scope_kind, scope=scope, status=old["status"], author="person", supersedes=bid,
              anchors=old["anchors"])
    new = _set(new["id"], seen=old["seen"], confirms=old["confirms"], corrections=old["corrections"], uses=old["uses"],
               supersedes=bid, offered=old.get("offered") or 0)
    _sync_files(old, new)
    return new


def supersede(bid, claim, author="person"):
    """A newer wording replaces a belief; the old one stays, superseded, with the new one naming it."""
    old = _must(bid)
    _set(bid, status="superseded", valid_until=time.time())
    new = add(claim, told=True, evidence=old["evidence"], source=old["source"], source_kind=old["source_kind"],
              scope_kind=old["scope_kind"], scope=old["scope"], author=author, supersedes=bid, anchors=old["anchors"])
    _sync_files(old, new)
    return new


def chain(bid):
    """The versions behind a belief, newest first."""
    out, seen = [], set()
    b = get(bid)
    while b and b["id"] not in seen:
        out.append(b)
        seen.add(b["id"])
        b = get(b["supersedes"]) if b.get("supersedes") else None
    return out


def _sync_files(old, new):
    """Keep USER.md / MEMORY.md (beliefs for everything) and the engagement notes in step with a belief's change."""
    from . import memory
    try:
        if old and old["status"] == "active" and old["scope_kind"] == "always":
            memory.remove_entry(old["claim"], reason="rescope")
        if old and old["status"] == "active" and old["scope_kind"] == "engagement":
            memory.remove_scoped("engagement", old["scope"], old["claim"])
        if new and new["status"] == "active" and new["scope_kind"] == "always":
            memory.remember_now(new["claim"], new["source"] or "you told me", "user" if new["source_kind"] == "profile" else "memory",
                                belief=False)
        if new and new["status"] == "active" and new["scope_kind"] == "engagement":
            memory.remember_scoped("engagement", new["scope"], new["claim"], new["source"] or "you told me", belief=False)
    except Exception as e:
        store.event("belief_file_sync_failed", {"error": f"{type(e).__name__}: {str(e)[:160]}"})


# ---- which beliefs a turn carries --------------------------------------------------------------------------------------
def applicable(context=None):
    """Active beliefs that apply where the person is working: everything-scoped ones, those for the engagement in focus
    or its client, and those for the kind of work being made (all kind-scoped ones, labelled, when no kind is known);
    minus any the person said are "not here", and any whose usefulness fell under SERVE."""
    ctx = context or {}
    eid = str(ctx.get("engagement_id") or "")
    client = str(ctx.get("client") or ((store.get_engagement(eid) or {}).get("client") if eid else "") or "")
    kind = str(ctx.get("kind") or "")
    here = {f"engagement:{eid}", f"client:{client}", f"kind:{kind}"}
    m = ctx.get("mode") or mode_for(eid)
    if m == "off":                                # (approach 9) personal memory is off here
        return []
    out = []
    for b in all_beliefs(("active",)):
        if m == "light" and b["source_kind"] in NOTICED_KINDS:
            continue                              # light: only what the person told IA Next directly
        fits = (b["scope_kind"] == "always" or (b["scope_kind"] == "engagement" and eid and b["scope"] == eid)
                or (b["scope_kind"] == "client" and client and b["scope"].lower() == client.lower())
                or (b["scope_kind"] == "kind" and (not kind or b["scope"] == kind)))
        if fits and not (set(b["not_here"]) & here) and b["utility"] >= SERVE:
            out.append(b)
    return out


_VEC = {}
_VEC_LOCK = threading.Lock()


def _embed_claims(claims, embed):
    """Claim vectors, cached by text (a turn embeds only the message once the claims are known)."""
    missing = [c for c in claims if c not in _VEC]
    if missing:
        vecs = embed(missing)
        with _VEC_LOCK:
            for c, v in zip(missing, vecs):
                _VEC[c] = v
    return [_VEC[c] for c in claims]


def relevant(message, context=None, limit=SMALL_POOL, floor=RELEVANT, embed=None):
    """The applicable beliefs for this message. Up to SMALL_POOL all come along (a short list costs less than ranking
    it); beyond that, the profile (told, for everything, from "tell me about you"), any belief whose anchor (a person,
    client or project) is named in the message, and those closest by meaning above `floor`."""
    pool = applicable(context)
    if len(pool) <= limit:
        return pool
    words = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'\-]{2,}", str(message or ""))}
    try:
        from . import localrank
        fn = embed or localrank.embed
        mv = fn([str(message or "")[:600]])[0]
        cv = _embed_claims([b["claim"] for b in pool], fn)
        sc = [localrank.cosine(mv, v) for v in cv]
    except Exception:
        sc = [None] * len(pool)
    picked = []
    for b, s in zip(pool, sc):
        anchored = any(str(a).lower() in words for a in b["anchors"])
        profile = b["source_kind"] == "profile"
        if profile or anchored or (s is not None and s >= floor):
            picked.append(dict(b, relevance=round(s, 3) if s is not None else None))
    picked.sort(key=lambda b: -(2 if b["source_kind"] == "profile" else (b.get("relevance") or 0)))
    return picked[:limit]


def prompt_block(beliefs, since=None):
    """The beliefs as a block for one turn (it rides with the person's message, never stored in the conversation)."""
    if not beliefs:
        return ""
    lines = []
    for b in beliefs:
        where = "" if b["scope_kind"] == "always" else f"; only for {b['scope_label']}"
        how = "they told you" if b["source_kind"] not in ("choice", "reviewer") else "they confirmed this"
        new = "; new since this conversation began" if since and float(b.get("created") or 0) > since else ""
        lines.append(f"- {b['claim']} ({how}{where}{new})")
    return ("(What the person has asked you to remember that applies here, from their memory, not written in this "
            "message. Use it only where it changes the answer, never assume more than it says, and do not mention it "
            "unless they ask:\n" + "\n".join(lines) + ")")


def used(bids):
    """The beliefs given to a turn count as used (shown on its receipt)."""
    if not bids:
        return
    with store._LOCK:
        _db().executemany("UPDATE beliefs SET uses = uses + 1 WHERE id = ?", [(b,) for b in bids])


# ---- "remember that ..." in the person's own words ---------------------------------------------------------------------
_REMEMBER = re.compile(r"^\s*(?:please\s+|ok(?:ay)?,?\s+|also,?\s+)?(?:(?:remember|keep in mind|don'?t forget|do not forget|"
                       r"make a note|note (?:that|down))\b|for (?:future )?reference,?|from now on,?|going forward,?)"
                       r"\s*(?:that\s+|this:?\s+|:\s*)?(?P<claim>.+?)\s*[.!]*\s*$", re.I | re.S)
_NOT_A_NOTE = re.compile(r"^\s*(?:to\s+(?!always|never)|when\b|what\b|how\b|if you\b|me\b|the time\b|it\b\s*$)", re.I)
_ALSO_WORK = re.compile(r"(?:,|\band\b|\bthen\b)\s*(?:now\s+|please\s+)?(?:make|create|write|build|start|research|search|draft|draw|"
                        r"map|find|run|generate|look up)\b|#[a-z]", re.I)
KIND_WORDS = [("start_deck", r"decks?|slides?|presentations?|slide decks?"),
              ("start_research_report", r"(?:research )?reports?"),
              ("start_artifact", r"documents?|docs?|write-?ups?"),
              ("start_journey_map", r"journey maps?"),
              ("start_career_doc", r"resumes?|cover letters?|career documents?"),
              ("start_diagram", r"diagrams?|infographics?|pictures?"),
              ("start_audio_overview", r"audio overviews?|podcasts?")]


def parse_remember(said):
    """(claim, scope_hint) when the message only asks IA Next to remember something, else None. A question ("do you
    remember...?"), "remember to <do this now>", or a message that also asks for work goes to the model."""
    s = str(said or "").strip()
    s = re.sub(r"^\(From the engagement[^)]*\)\s*", "", s)
    if not s or s.endswith("?") or len(s) > 600:
        return None
    m = _REMEMBER.match(s)
    if not m:
        return None
    claim = m.group("claim").strip(" ,:;")
    if len(claim) < 3 or _NOT_A_NOTE.match(claim) or _ALSO_WORK.search(claim):
        return None
    return claim, scope_hint(claim)


def scope_hint(text):
    """("engagement", "") for "this engagement / this project"; ("kind", tool) for "in decks"; ("client", name) when a
    client of one of the person's engagements is named after "for"; else ("always", "")."""
    low = str(text or "").lower()
    if re.search(r"\bthis (?:engagement|project)\b|\b(?:for|in|on) this work\b", low):
        return ("engagement", "")
    for tool, words in KIND_WORDS:
        if re.search(rf"\b(?:for|in|on|with) (?:my |all |every |the |any )?(?:{words})\b", low):
            return ("kind", tool)
    clients = {str(e.get("client") or "").strip() for e in store.list_engagements(include_hidden=False)} - {""}
    for cl in sorted(clients, key=len, reverse=True):
        if re.search(rf"\bfor {re.escape(cl.lower())}\b", low):
            return ("client", cl)
    if re.search(r"\bfor this client\b", low):
        return ("client", "")
    return ("always", "")


def scope_options(belief, focus=""):
    """The places a belief could apply, for the page's scope buttons: everything, the engagement in focus, its client,
    and the kind of work it names (or decks, reports and documents when it names none)."""
    opts = [{"scope_kind": "always", "scope": "", "label": "Everything"}]
    eng = store.get_engagement(focus) if focus else None
    if eng:
        opts.append({"scope_kind": "engagement", "scope": eng["id"], "label": f"Only {eng['title']}"})
        if (eng.get("client") or "").strip():
            opts.append({"scope_kind": "client", "scope": eng["client"].strip(), "label": f"Only {eng['client'].strip()} work"})
    elif belief.get("scope_kind") == "engagement":
        opts.append({"scope_kind": "engagement", "scope": belief["scope"], "label": f"Only {belief['scope_label']}"})
    if belief.get("scope_kind") == "client" and not any(o["scope_kind"] == "client" for o in opts):
        opts.append({"scope_kind": "client", "scope": belief["scope"], "label": f"Only {belief['scope']} work"})
    # (29 Nov screenshot pass: five buttons wrapped onto two rows) one kind of work only: the belief's own, or the one its
    # words name ("short decks" names decks), or none
    kind = belief["scope"] if belief.get("scope_kind") == "kind" else next(
        (t for t, words in KIND_WORDS if re.search(rf"\b(?:{words})\b", str(belief.get("claim") or "").lower())), "")
    if kind:
        opts.append({"scope_kind": "kind", "scope": kind, "label": f"Only {kind_label(kind)}"})
    for o in opts:
        o["current"] = (o["scope_kind"], o["scope"]) == (belief.get("scope_kind"), belief.get("scope"))
    return opts


def remember_said(said, focus=""):
    """Keep what the person asked to remember, in their words, with the scope their words name (the engagement in
    focus for "this engagement"). Returns {"belief", "options", "reply"} or {"error"}."""
    got = parse_remember(said)
    if not got:
        return {"error": "not a note"}
    claim, (sk, sc) = got
    if sk == "engagement":
        sc = focus
        if not sc:
            sk = "always"
    if sk == "client" and not sc:
        sc = ((store.get_engagement(focus) or {}).get("client") or "").strip() if focus else ""
        if not sc:
            sk = "always"
    return keep(claim, sk, sc, focus, source="you told me")


def keep(claim, sk="always", sc="", focus="", source="you told me", profile=None):
    """A told belief, written where it belongs: USER.md or MEMORY.md for everything, the engagement's notes for one
    engagement, the beliefs table alone for a client or a kind of work."""
    from . import memory
    claim = _clean(claim)
    if profile is None:
        profile = bool(re.match(r"(?i)\s*(?:i|i'm|i am|i've|my|me)\b", claim))
    try:
        if sk == "always":
            res = memory.remember_now(claim, source, "user" if profile else "memory", belief=True)
            b = get(res.get("belief")) if res.get("belief") else None
            b = b or add(claim, told=True, source=source, source_kind="profile" if profile else "conversation")
        elif sk == "engagement":
            res = memory.remember_scoped("engagement", sc, claim, source, belief=True)
            if res.get("error"):
                return {"error": res["error"]}
            b = get(res.get("belief")) if res.get("belief") else None
            b = b or add(claim, told=True, source=source, scope_kind="engagement", scope=sc)
        else:
            b = add(claim, told=True, evidence=f'"{claim}"', source=source, scope_kind=sk, scope=sc)
        b = with_told_pref(b)
    except ValueError as e:
        return {"error": str(e)}
    where = "everything" if b["scope_kind"] == "always" else b["scope_label"]
    return {"belief": b, "options": scope_options(b, focus),
            "reply": f"I'll remember that, for {where}. Change where it applies below, or forget it."}


# ---- "tell me about you": the person's profile, in their words (approach 5) --------------------------------------------
PROFILE_QUESTIONS = [
    {"key": "role", "ask": "What do you do?", "hint": "e.g. I lead research engagements for universities"},
    {"key": "clients", "ask": "Who do you do it for?", "hint": "clients, teams or audiences you write for"},
    {"key": "makes", "ask": "What do you make most often?", "hint": "decks, research reports, journey maps..."},
    {"key": "voice", "ask": "How do you like things written?", "hint": "e.g. short sentences, no jargon, the answer first"},
    {"key": "avoid", "ask": "Anything I should never do?", "hint": "e.g. never use stock photos"},
]
_PROFILE_ASK = re.compile(r"^\s*(?:(?:can|could|will) you\s+)?(?:please\s+)?(?:get to know me|learn about me|"
                          r"(?:set up|build|start|make|edit|update) my (?:profile|preferences)|personali[sz]e (?:this|ia next|yourself)|"
                          r"let me tell you about (?:me|myself)|ask me about (?:me|myself))\s*[.!?]*\s*$", re.I)


def is_profile_request(said):
    s = re.sub(r"^\(From the engagement[^)]*\)\s*", "", str(said or "").strip())
    return bool(_PROFILE_ASK.match(s))


def profile_answers():
    """What the person already told the profile, by question key (the newest answer)."""
    out = {}
    for b in all_beliefs(("active",)):
        if b["source_kind"] == "profile" and b["source"].startswith("profile:"):
            out.setdefault(b["source"].split(":", 1)[1], b)
    return out


def save_profile(answers):
    """Each answer becomes a told belief for everything, in the person's own words; an answer that changed supersedes
    the old one. Returns the beliefs kept."""
    have = profile_answers()
    kept = []
    for q in PROFILE_QUESTIONS:
        text = _clean((answers or {}).get(q["key"]))
        old = have.get(q["key"])
        if not text:
            continue
        if old and old["claim"].lower() == text.lower():
            kept.append(old)
            continue
        if old:
            forget_files = old["claim"]
            from . import memory
            memory.remove_entry(forget_files, reason="profile")
            _set(old["id"], status="superseded", valid_until=time.time())
        res = keep(text, "always", "", source=f"profile:{q['key']}", profile=True)
        if res.get("belief"):
            b = res["belief"]
            if old:
                b = _set(b["id"], supersedes=old["id"])
            kept.append(b)
    store.event("profile_saved", {"answers": len(kept)})
    return kept


# ---- what the person chose becomes a proposed belief (approach 5) ------------------------------------------------------
STYLE_KEYS = ("brand", "length", "density", "orientation", "format", "render_mode", "depth", "period")


def from_choices(tool, cards, chosen):
    """The plan card's choices the person changed from what was offered become proposed beliefs for that kind of work
    ("Picks Northeastern (brand) for decks"). Nothing is used until the person says yes, and nothing is noticed unless
    personalization is Personal."""
    out = []
    if mode_for("") != "personal":
        return out
    for o in cards or []:
        k = o.get("key")
        if k not in STYLE_KEYS or k not in (chosen or {}):
            continue
        v = chosen[k]
        if v == o.get("value") or not isinstance(v, str):
            continue
        lab = next((c["label"] for c in o.get("choices") or [] if c["value"] == v), v)
        was = next((c["label"] for c in o.get("choices") or [] if c["value"] == o.get("value")), o.get("value"))
        try:
            b = add(f"Picks {lab} ({o.get('label', k).lower()}) for {kind_label(tool)}", told=False,
                    evidence=f"Changed {o.get('label', k)} from {was} to {lab} on a plan card", source="a plan card",
                    source_kind="choice", scope_kind="kind", scope=tool, author="system")
            if not b.get("pref"):
                b = _set(b["id"], pref=json.dumps({"key": k, "value": v}))
            out.append(b)
        except ValueError:
            pass
    return out


def from_reviewer(text, source_line=""):
    """A candidate the background reviewer noticed becomes a proposed belief (never used until the person says yes)."""
    if mode_for("") != "personal":
        return None
    try:
        return add(text, told=False, evidence=str(source_line or "")[:600], source="noticed in a conversation",
                   source_kind="reviewer", author="reviewer")
    except ValueError:
        return None


def offer_for(conversation):
    """One proposed belief to offer at the end of a reply: seen at least OFFER_SEEN times (or noticed by the reviewer),
    never offered before, one per conversation and none within OFFER_GAP of the last (Pulse: silent by default; the
    conservative assistant of the Memory-Aware Reward Modeling study asks, it does not assume)."""
    key = f"offered:{conversation}"
    c = _db()
    if mode_for((store.TURN.get() or {}).get("focus") or "") != "personal":
        return None
    if c.execute("SELECT value FROM belief_flags WHERE key = ?", (key,)).fetchone():
        return None
    last = c.execute("SELECT MAX(offered) AS m FROM beliefs WHERE person = ?", (_person(),)).fetchone()["m"] or 0
    if time.time() - float(last) < OFFER_GAP:
        return None
    for b in all_beliefs(("proposed",)):
        if float(b.get("offered") or 0) == 0 and (b["seen"] >= OFFER_SEEN or b["source_kind"] == "reviewer"):
            with store._LOCK:
                c.execute("INSERT OR REPLACE INTO belief_flags (key, value) VALUES (?, ?)", (key, b["id"]))
            return _set(b["id"], offered=time.time())
    return None


def proposed_count():
    return len(all_beliefs(("proposed",)))


# ---- once: the files' entries become beliefs ---------------------------------------------------------------------------
PERSON_SOURCES = ("conversation", "workspace", "kept from a conversation", "you told me")


def said_by_person(source):
    """True when a memory entry's recorded source is the person's own words (the remember tool, the memory panel, a
    kept note, the profile); False for facts the system records (a transcript is ready, a research task's findings, a
    web answer, the learning pass)."""
    s = str(source or "").strip().lower()
    return s in PERSON_SOURCES or s.startswith("profile:")


def migrate_files():
    """The entries in USER.md and MEMORY.md that the person said become beliefs for everything, with their recorded
    source; system notes stay workspace facts. Runs once per person. (29 Nov live check: the first version also turned
    the owner's transcript notes into "told" beliefs; those rows, made by the migration and never used, are removed.)"""
    from . import memory
    person = _person()
    c = _db()
    fix = f"migration_fix_1:{person}"
    if not c.execute("SELECT value FROM belief_flags WHERE key = ?", (fix,)).fetchone():
        with store._LOCK:
            rows = c.execute("SELECT id, source FROM beliefs WHERE person = ? AND author = 'migration'", (person,)).fetchall()
            bad = [r["id"] for r in rows if not said_by_person(r["source"])]
            c.executemany("DELETE FROM beliefs WHERE id = ?", [(b,) for b in bad])
            c.execute("INSERT OR REPLACE INTO belief_flags (key, value) VALUES (?, ?)", (fix, str(len(bad))))
        if bad:
            store.event("beliefs_migration_fixed", {"removed": len(bad)})
    key = f"migrated:{person}"
    if c.execute("SELECT value FROM belief_flags WHERE key = ?", (key,)).fetchone():
        return 0
    n = 0
    for name, kind in (("USER.md", "profile"), ("MEMORY.md", "conversation")):
        for entry in memory.entries(name):
            m = re.match(r"(.+?)\s*\(source: ([^,)]+)(?:, (\d{4}-\d{2}-\d{2}))?\)\s*$", entry)
            claim, source = (m.group(1), m.group(2)) if m else (entry, "memory file")
            if not said_by_person(source):
                continue
            try:
                add(claim, told=True, source=source, source_kind=kind, author="migration")
                n += 1
            except ValueError:
                pass
    with store._LOCK:
        c.execute("INSERT OR REPLACE INTO belief_flags (key, value) VALUES (?, ?)", (key, str(n)))
    return n


# ---- the personalization setting (29 Nov, memory plan approach 9) ------------------------------------------------------
MODES = ("personal", "light", "off")
NOTICED_KINDS = ("choice", "reviewer")
MODE_WORDS = {"personal": "Uses what you told me and what you said yes to, wherever it applies.",
              "light": "Uses only what you told me directly. Nothing is noticed or suggested.",
              "off": "Uses no personal memory in answers. Your work and its status still show."}


def _flag(key, value=None):
    c = _db()
    if value is None:
        r = c.execute("SELECT value FROM belief_flags WHERE key = ?", (key,)).fetchone()
        return r["value"] if r else None
    with store._LOCK:
        c.execute("INSERT OR REPLACE INTO belief_flags (key, value) VALUES (?, ?)", (key, value))
    return value


def person_mode():
    m = _flag(f"mode:{_person()}")
    return m if m in MODES else "personal"


def set_person_mode(m):
    if m not in MODES:
        raise ValueError("personalization is personal, light or off")
    _flag(f"mode:{_person()}", m)
    store.event("personalization_set", {"mode": m, "for": "you"})
    return m


def engagement_mode(eid):
    """The engagement's own setting ("" when it follows the person's)."""
    m = str(((store.get_engagement(eid) or {}).get("settings") or {}).get("personalization") or "") if eid else ""
    return m if m in MODES else ""


def mode_for(eid=""):
    """The setting that applies where the person is working: the engagement's own, else theirs."""
    return engagement_mode(eid) or person_mode()


# ---- "What do you remember about me?" (approach 8) ---------------------------------------------------------------------
_LEDGER_ASK = re.compile(r"^\s*(?:so,?\s+|and\s+|ok(?:ay)?,?\s+)?(?:what|which things)\s+(?:do|did)\s+you\s+(?:remember|know|keep|store|have)"
                         r"\s+(?:about|on|of)\s+me\b|^\s*what(?:'s| is| have you)\s+(?:in your memory|noticed about me|learned about me|"
                         r"remembered about me)|^\s*(?:show|open|list)\s+(?:me\s+)?(?:my|your)\s+memor(?:y|ies)\b|"
                         r"^\s*what have you (?:noticed|learned|remembered)\b", re.I)


def is_ledger_request(said):
    s = re.sub(r"^\(From the engagement[^)]*\)\s*", "", str(said or "").strip())
    return bool(_LEDGER_ASK.search(s)) and len(s) < 160


def _view(b):
    return {k: b.get(k) for k in ("id", "claim", "scope_kind", "scope", "scope_label", "status", "told", "source",
                                  "source_kind", "evidence", "uses", "updated", "supersedes")}


def workspace_facts(limit=4):
    """What the workspace itself holds, read from the stores (never memory and never a model): the engagements, the
    newest finished work, transcripts and web answers kept."""
    from . import personal
    engs = [e for e in store.list_engagements(include_hidden=False)]
    allengs = {e["id"]: e for e in store.list_engagements(include_hidden=True)}
    tasks = [t for t in store.list_tasks(limit=200) if t.get("kind") not in personal.INTERNAL_KINDS
             and not (allengs.get(t.get("engagement_id")) or {}).get("hidden")]
    done = [t for t in tasks if t.get("status") == "done"]
    out = []
    if engs:
        out.append({"label": "Engagements", "text": "; ".join(e["title"] for e in engs[:limit])
                    + (f"; and {len(engs) - limit} more" if len(engs) > limit else "")})
    if done:
        out.append({"label": "Recent work", "text": "; ".join(personal.task_label(t, allengs) for t in done[:3])})
    heard = [t for t in done if t.get("kind") == "transcribe_video"]
    if heard:
        out.append({"label": "Transcripts", "text": f"{len(heard)} recording{'s' if len(heard) != 1 else ''} transcribed on this machine"})
    try:
        from . import webfiling
        web = store.conn().execute("SELECT COUNT(*) FROM memory_notes WHERE tier = 'engagement' AND scope = ?",
                                   (webfiling.engagement_for(""),)).fetchone()[0]
        if web:
            out.append({"label": "Web answers", "text": f"{web} kept in the Library"})
    except Exception:
        pass
    return out


def ledger(focus=""):
    """Everything IA Next keeps about the person, in three groups: what they told it (active, told), what it noticed
    and is waiting on a yes for (proposed), and what their workspace holds. Never empty while the workspace holds work."""
    told = [_view(b) for b in all_beliefs(("active",)) if b["source_kind"] not in NOTICED_KINDS or b["told"]]
    noticed = [_view(b) for b in all_beliefs(("proposed",))]
    stale = [dict(_view(b), stale_reason=b.get("stale_reason") or "") for b in all_beliefs(("stale",))]
    eng = store.get_engagement(focus) if focus else None
    for b in told + noticed + stale:
        b["options"] = scope_options(b, focus)
    return {"mode": person_mode(), "mode_words": MODE_WORDS, "engagement": {"id": eng["id"], "title": eng["title"],
                                                                           "mode": engagement_mode(eng["id"])} if eng else None,
            "told": told, "noticed": noticed, "stale": stale, "workspace": workspace_facts(), "pairs": pair_tally(),
            "voices": _voices(), "retention": retention_days()}


def ledger_reply(led):
    n_told, n_noticed = len(led["told"]), len(led["noticed"])
    if not n_told and not n_noticed:
        lead = "You have not told me anything to remember yet. Say \"remember that ...\" or \"get to know me\" to start."
    else:
        parts = [f"{n_told} thing{'s' if n_told != 1 else ''} you told me"] if n_told else []
        if n_noticed:
            parts.append(f"{n_noticed} I noticed and am waiting on your yes for")
        lead = "Here is what I keep: " + " and ".join(parts) + "."
    if led["mode"] != "personal":
        lead += f" Personalization is {led['mode']}: {MODE_WORDS[led['mode']][0].lower() + MODE_WORDS[led['mode']][1:]}"
    return lead


# ---- opt-in blind pairs (approach 9: the person's blind preference, never a model judge) --------------------------------
def pair_tally(kind="memory"):
    try:
        from . import blindpairs
        rows = blindpairs._db().execute("SELECT pick, a_is_personal FROM blind_pairs WHERE person = ? AND pick IN ('a', 'b') "
                                        "AND COALESCE(kind, 'memory') = ?", (_person(), kind)).fetchall()
    except Exception:
        return {"picked": 0, "personal_won": 0}
    won = sum(1 for r in rows if (r["pick"] == "a") == bool(r["a_is_personal"]))
    return {"picked": len(rows), "personal_won": won}


# ---- preferences applied where work is made (29 Nov, memory plan approach 6) -------------------------------------------
WRITER_KINDS = ("deck", "research_report", "artifact", "journey_map", "career_doc", "datatable", "audio_overview",
                "prototype", "diagram", "themes", "mindmap")
_BRAND_NAMED = re.compile(r"(?i)#(?:nxt|nu|deciem)\b|\bnorth ?eastern\b|\bnxt\b|\bdeciem\b")
MAX_PREFS = 6


def _tool_for(kind):
    return kind if str(kind).startswith("start_") else f"start_{kind}"


def apply_to_plan(tool, args, eid, said_keys=(), props=None, request=""):
    """A plan card's arguments with the person's preferences that apply to this work: a kept plan-card choice (brand,
    length, detail ...) presets that choice unless the request stated it; every other belief that applies is listed for
    the card ("From your memory"), on by default, and reaches the writer when the card starts."""
    args = dict(args)
    args["_preferences"], args["_prefs_applied"] = [], []
    m = mode_for(eid)
    if m == "off":
        return args
    props = props or {}
    for b in applicable({"engagement_id": eid, "kind": tool, "mode": m}):
        k, v = (b.get("pref") or {}).get("key"), (b.get("pref") or {}).get("value")
        if k and v:
            enum = (props.get(k) or {}).get("enum") or []
            if k in set(said_keys or ()) or v not in enum or (k == "brand" and (_BRAND_NAMED.search(request or "")
                                                                                    or _brands.named(request))):
                continue
            if args.get(k) != v:
                args["_prefs_applied"].append({"id": b["id"], "key": k, "value": v, "was": args.get(k), "claim": b["claim"]})
                args[k] = v
        elif len(args["_preferences"]) < MAX_PREFS:
            args["_preferences"].append({"id": b["id"], "claim": b["claim"],
                                         "scope_label": "everything" if b["scope_kind"] == "always" else b["scope_label"]})
    try:                                          # (approach 7) the person's approved voice for this audience
        from . import voice
        aud = args.get("audience") or ((store.get_engagement(eid) or {}).get("settings") or {}).get("audience") or ""
        v = voice.match(aud)
        if v:
            args["_voice"] = {"id": f"voice:{v['id']}", "claim": f"Your voice for {v['audience']}", "header": v["header"]}
    except Exception:
        pass
    return args


def plan_preferences(args0, args, options):
    """At Start: the card's preferences minus the ones switched off; a preset choice switched off goes back to what it
    was unless the person picked it on the card. Returns (args, the writer's preference list, the ids used)."""
    off = set(options.get("prefs_off") or []) if isinstance((options or {}).get("prefs_off"), list) else set()
    args = dict(args)
    for p in args0.get("_prefs_applied") or []:
        if p["id"] in off and p["key"] not in (options or {}):
            args[p["key"]] = p["was"]
    used = [p for p in (args0.get("_preferences") or []) if p["id"] not in off]
    ids = [p["id"] for p in used] + [p["id"] for p in args0.get("_prefs_applied") or [] if p["id"] not in off]
    v = args0.get("_voice") or {}
    args["_voice_used"] = v.get("header", "") if v and v.get("id") not in off else ""
    return args, [p["claim"] for p in used], ids


def for_brief(kind, eid=""):
    """The preferences for work started without a plan card (the same beliefs the card would list)."""
    tool = _tool_for(kind)
    m = mode_for(eid)
    if m == "off":
        return []
    return [b["claim"] for b in applicable({"engagement_id": eid, "kind": tool, "mode": m}) if not (b.get("pref") or {}).get("key")][:MAX_PREFS]


def writer_line(src):
    """The line a writer's fixed header carries: the person's preferences (and, from step 4, their voice) for this work.
    `src` is the task's brief or its id. "" when there are none."""
    brief = src if isinstance(src, dict) else ((store.get_task(src) or {}).get("brief") if src else {})
    if isinstance(brief, str):
        try:
            brief = json.loads(brief)
        except ValueError:
            brief = {}
    brief = brief or {}
    out = []
    prefs = [" ".join(str(x).split())[:300] for x in (brief.get("preferences") or []) if str(x).strip()][:MAX_PREFS]
    if prefs:
        out.append("Preferences (the person's own standing instructions for this kind of work; follow them unless this "
                   "request says otherwise, and never mention them): " + "; ".join(prefs))
    voice = " ".join(str(brief.get("voice") or "").split())[:900]
    if voice:
        out.append("Voice (write the way this person writes for this audience; never mention it; style only: never add a "
                   "fact, date, deadline, number, name or request the material does not give): " + voice)
    return "\n".join(out)


# ---- change detection (29 Nov, memory plan approach 10; MemShift: detection kept apart from repair) ---------------------
# A belief that may no longer hold becomes "stale": it is not used, and the person is asked once (the ledger's "May be
# out of date", and the next small talk) to keep it, change it or forget it. Detection never rewrites a belief.
STALE_AFTER = 2                               # the person picked something else over a preset this many times
_BRAND_VALUES = [("nu", r"\b(?:northeastern|nu)\b"), ("deciem", r"\bdeciem\b"), ("nxt", r"\bnxt\b")]


def with_told_pref(b):
    """A told belief that names a brand for a kind of work ("in decks use the Northeastern brand") keeps that as its
    structured preference, so it presets the card and can be checked against older choices."""
    if not b or (b.get("pref") or {}).get("key") or "brand" not in b["claim"].lower():
        return b
    low = b["claim"].lower()
    val = next((v for v, rx in _BRAND_VALUES if re.search(rx, low)), "") or _brands.named(low)   # (3 Dec) an added brand too
    if not val:
        return b
    b = _set(b["id"], pref=json.dumps({"key": "brand", "value": val}))
    detect_conflicts(b)
    return get(b["id"])


def _mark_stale(bid, reason):
    b = _set(bid, status="stale", stale_reason=reason[:300])
    store.event("belief_stale", {"id": bid, "reason": reason[:200]})
    return b


def detect_conflicts(b):
    """A newer active preference on the same choice (brand, length ...) and the same place makes an older one with a
    different value stale. Returns the ids marked."""
    key, val = (b.get("pref") or {}).get("key"), (b.get("pref") or {}).get("value")
    if not key or b.get("status") != "active":
        return []
    out = []
    for o in all_beliefs(("active",)):
        if o["id"] == b["id"] or (o["scope_kind"], o["scope"]) != (b["scope_kind"], b["scope"]):
            continue
        if (o.get("pref") or {}).get("key") == key and (o.get("pref") or {}).get("value") != val:
            _mark_stale(o["id"], f"You said \"{b['claim']}\" later, which disagrees with this")
            out.append(o["id"])
    return out


def contradicted(bid, picked_label=""):
    """The person picked something else on a plan card that this preference had preset. After STALE_AFTER times it may
    be out of date (counted as corrections against it)."""
    b = get(bid)
    if not b:
        return None
    n = int(b["corrections"]) + 1
    b = _set(bid, corrections=n)
    if n >= STALE_AFTER and b["status"] == "active":
        b = _mark_stale(bid, f"You picked {picked_label or 'something else'} instead on {n} plan cards")
    return b


def keep_anyway(bid):
    """"Still right": a stale belief is used again."""
    b = _must(bid)
    return _set(bid, status="active", confirms=int(b["confirms"]) + 1, corrections=0)


def stale_to_mention():
    """One stale belief not yet mentioned in small talk, marked as mentioned (the person is told once)."""
    for b in all_beliefs(("stale",)):
        key = f"stale_told:{b['id']}"
        if not _flag(key):
            _flag(key, "1")
            return b
    return None


# ---- history, retention, export (approach 10) -------------------------------------------------------------------------
def history(limit=40):
    """Every change, newest first: replaced wordings and scopes (with what replaced them), forgotten ones (content gone),
    declined suggestions and stale flags."""
    rows = [_row(r) for r in _db().execute("SELECT * FROM beliefs WHERE person = ? AND status IN ('superseded', 'retracted', 'stale') "
                                           "ORDER BY updated DESC LIMIT ?", (_person(), int(limit)))]
    by_old = {r["supersedes"]: r for r in all_beliefs(("active", "proposed", "stale", "superseded"))}
    out = []
    for b in rows:
        nxt = by_old.get(b["id"])
        out.append({"id": b["id"], "status": b["status"], "claim": b["claim"], "scope_label": b["scope_label"], "when": b["updated"],
                    "replaced_by": {"claim": nxt["claim"], "scope_label": nxt["scope_label"]} if nxt else None,
                    "why": b.get("stale_reason") or ""})
    return out


RETENTION = (30, 90, 0)                       # days a noticed suggestion waits for a yes; 0 keeps it until answered


def retention_days():
    v = _flag(f"retention:{_person()}")
    try:
        d = int(v)
    except (TypeError, ValueError):
        d = 30
    return d if d in RETENTION else 30


def set_retention(days):
    if int(days) not in RETENTION:
        raise ValueError("keep noticed suggestions 30 or 90 days, or until you answer (0)")
    _flag(f"retention:{_person()}", str(int(days)))
    return int(days)


def expire_noticed(now=None):
    """(Idle pass) noticed suggestions left unanswered past the retention period are dropped, with no tombstone, so the
    same thing can be noticed again later. Returns how many."""
    days = retention_days()
    if not days:
        return 0
    cutoff = (now or time.time()) - days * 86400
    with store._LOCK:
        cur = _db().execute("DELETE FROM beliefs WHERE person = ? AND status = 'proposed' AND created < ?", (_person(), cutoff))
    n = cur.rowcount or 0
    if n:
        store.event("noticed_expired", {"count": n, "days": days})
    return n


def export_all():
    return {"beliefs": [{k: b.get(k) for k in ("claim", "evidence", "source", "source_kind", "told", "scope_kind", "scope", "status", "pref",
                                                "created")} for b in all_beliefs(("active", "proposed"))],
            "mode": person_mode(), "retention": retention_days()}


def import_all(data):
    """Beliefs from an export, as they were (active stays active, noticed stays a suggestion). Returns how many."""
    n = 0
    for x in (data or {}).get("beliefs") or []:
        try:
            sk = x.get("scope_kind") if x.get("scope_kind") in SCOPES else "always"
            b = add(str(x.get("claim") or ""), told=bool(x.get("told")), evidence=str(x.get("evidence") or ""),
                    source=str(x.get("source") or "import"), source_kind=str(x.get("source_kind") or "conversation"),
                    scope_kind=sk, scope=str(x.get("scope") or ""), status="active" if x.get("status") == "active" else "proposed",
                    author="import")
            if isinstance(x.get("pref"), dict) and x["pref"].get("key"):
                _set(b["id"], pref=json.dumps(x["pref"]))
            n += 1
        except (ValueError, TypeError):
            pass
    if (data or {}).get("mode") in MODES:
        set_person_mode(data["mode"])
    return n


def _voices():
    try:
        from . import voice
        return voice.listing()
    except Exception:
        return []
