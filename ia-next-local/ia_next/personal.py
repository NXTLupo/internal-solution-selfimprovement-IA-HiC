"""What IA Next Local knows about the person, used to personalize what it says (owner, 29 Nov 2026: "Focus on untapped
potential in stored memory and personalization"; plans/memory-2026-11-29/MEMORY-PLAN.md).

Personalization here follows the research the owner supplied: the person's standing context is composed from what the
workspace holds (Leto's "standing context that the next conversation starts with"), and a personal item is used when it
bears on the message (the Memory-Aware Reward Modeling study: relevance is what people reward; force-fitted context is
what they do not). Everything runs on this machine: the local embedding model in Ollama and SQLite.
"""
import re

from . import store

HIDDEN_TITLES = {"Web answers"}          # the hidden engagement that files web answers is not an interest
FOR_YOU = 0.55                           # story to engagement, by meaning (title + summary against title + objective)
INTERESTS = 12                           # the most recently active engagements count as the person's interests


SEARCHES = 8                             # the person's recent web questions on a subject count as interests too
_GENERIC = re.compile(r"(?i)^(top\s+)?(stories|news|headlines)$|^today'?s?\b|^what'?s going on")


def interests(limit=INTERESTS):
    """The person's live interests: their most recently active engagements, with what each is about, and the subjects
    of their recent web questions (29 Nov: a story on ambient AI scribes matched a student-AI engagement by meaning,
    while the person had searched for ambient AI scribes the day before).
    [{"id", "title", "client", "kind": "engagement" | "search", "text"}]"""
    out = []
    for e in store.list_engagements():
        if e.get("title") in HIDDEN_TITLES or e.get("archived"):
            continue
        out.append({"id": e["id"], "title": e.get("title") or "", "client": e.get("client") or "", "kind": "engagement",
                    "text": f"{e.get('title') or ''}. {e.get('objective') or ''}"[:500]})
        if len(out) >= limit:
            break
    return out + recent_searches()


def recent_searches(limit=SEARCHES):
    """The subjects of the person's recent web questions, newest first, generic news asks left out."""
    from . import memory, webanswer, webfiling
    scope = next((e["id"] for e in store.list_engagements(include_hidden=True) if e.get("title") == webfiling.WEB_ENGAGEMENT), "")
    if not scope:
        return []
    seen, out = set(), []
    for n in memory.scoped_notes("engagement", scope, limit=200):
        m = re.match(r'Web answer to "([^"]+)"', n.get("text") or "")
        if not m or n.get("source") != "web answer":
            continue
        subject = (webanswer.topic(m.group(1)) or "").strip()
        if not subject or _GENERIC.search(subject) or subject.lower() in seen:
            continue
        seen.add(subject.lower())
        out.append({"id": "", "title": subject, "client": "", "kind": "search", "text": subject})
        if len(out) >= limit:
            break
    return out


FINISHED_HOURS = 36                      # finished work this recent counts as news to the person
KIND_WORDS = {"video_transcript": "transcript", "research_report": "research report", "deck": "deck", "diagram": "picture",
              "journey_map": "journey map", "artifact": "document", "themes": "themes page", "datatable": "data table",
              "audio_overview": "audio overview", "prototype": "prototype", "social": "Reddit listening",
              "transcript": "analysis of your files", "career_doc": "career document", "research": "research"}
INTERNAL_KINDS = {"dreaming", "learning", "skill_eval", "review", "reviewer"}
APPROVAL_WORDS = {"apply_dream": "a note the learning pass proposes to keep in your memory",
                  "evaluate_skill": "a skill check", "generate_video": "a video to make",
                  "approve_schedule": "a schedule to start", "start_research_report": "new research to pay for"}
_NAME = re.compile(r"(?i)\b(?:my name is|name is|call me|goes by|i am called|the person is called)\s+([A-Z][a-z'\-]+)")


def ago(seconds):
    s = max(0, int(seconds))
    if s < 90:
        return "just now"
    if s < 3600:
        return f"{s // 60} minutes ago"
    if s < 2 * 3600:
        return "an hour ago"
    if s < 20 * 3600:
        return f"{s // 3600} hours ago"
    return "yesterday" if s < 48 * 3600 else f"{s // 86400} days ago"


def person_name():
    """The name the person gave, from their memory; "" when they have not given one (it is never guessed)."""
    from . import memory
    for name in ("USER.md", "MEMORY.md"):
        try:
            for entry in memory.entries(name):
                m = _NAME.search(str(entry))
                if m:
                    return m.group(1)
        except Exception:
            continue
    return ""


def task_label(t, engagements):
    """A piece of work as the person would name it: its own title, else what it is and which engagement holds it."""
    if t.get("title"):
        return str(t["title"])
    what = KIND_WORDS.get(t.get("kind"), "work")
    eng = (engagements.get(t.get("engagement_id")) or {}).get("title") or ""
    return f"{what} for {eng}" if eng else what


def standing(now=None):
    """The person's standing context, composed in code from what the workspace holds (Leto's standing context; the
    facts are read from the stores, never guessed by a model): the name they gave, work running, work finished in the
    last FINISHED_HOURS, how many approvals wait on them, and their live interests."""
    import time
    from . import control
    now = now or time.time()
    engs = {e["id"]: e for e in store.list_engagements(include_hidden=True)}
    # (29 Nov live check) the learning pass and automated test runs live in hidden engagements: they are not the person's
    # work, so they are never "finished recently" or "running" in what IA Next tells them
    tasks = [t for t in store.list_tasks(limit=120) if t.get("kind") not in INTERNAL_KINDS
             and not (engs.get(t.get("engagement_id")) or {}).get("hidden")]
    running = [{"label": task_label(t, engs), "kind": t["kind"], "task_id": t["id"]}
               for t in tasks if t.get("status") in ("running", "queued")][:3]
    finished = []
    for t in tasks:
        when = float(t.get("updated") or 0)
        if t.get("status") == "done" and now - when <= FINISHED_HOURS * 3600:
            finished.append({"label": task_label(t, engs), "kind": t["kind"], "task_id": t["id"], "ago": ago(now - when),
                             "engagement": (engs.get(t.get("engagement_id")) or {}).get("title") or ""})
        if len(finished) >= 3:
            break
    try:
        pending = control.pending()
    except Exception:
        pending = []
    kinds = {}
    for a in pending:                          # what each approval is, so a reply never links it to the wrong work
        word = APPROVAL_WORDS.get(a.get("tool"), "a step that needs your yes")
        kinds[word] = kinds.get(word, 0) + 1
    # (29 Nov, memory plan approach 2: idle replay) after a gap, what finished while the person was away, however long ago
    away, since = last_visit_gap(now), []
    if away >= AWAY_HOURS * 3600:
        for t in tasks:
            when = float(t.get("updated") or 0)
            if t.get("status") == "done" and now - when <= away:
                since.append({"label": task_label(t, engs), "kind": t["kind"], "task_id": t["id"], "ago": ago(now - when)})
            if len(since) >= 3:
                break
    return {"name": person_name(), "running": running, "finished": finished, "waiting": len(pending),
            "waiting_what": [f"{n} x {w}" if n > 1 else w for w, n in kinds.items()],
            "interests": [i["title"] for i in interests() if i["kind"] == "engagement"][:3],
            "away": ago(away) if away >= AWAY_HOURS * 3600 else "", "since_away": since}


AWAY_HOURS = 4


def last_visit_gap(now=None):
    """Seconds between the person's previous message and now (0 when there is none). The current message is already
    recorded when this runs, so the previous one is the second newest."""
    import time
    try:
        rows = store.conn().execute("SELECT ts FROM events WHERE kind = 'user_message' ORDER BY id DESC LIMIT 2").fetchall()
    except Exception:
        return 0
    if len(rows) < 2:
        return 0
    return max(0.0, (now or time.time()) - float(rows[1]["ts"] or 0))


def context_lines(ctx):
    """The standing context as short lines for a prompt (about a few hundred tokens)."""
    lines = [f"Their name: {ctx['name']}" if ctx.get("name") else "Their name: not given (do not use or guess a name)"]
    if ctx.get("finished"):
        lines.append("Finished recently: " + "; ".join(f"{f['label']} ({f['ago']})" for f in ctx["finished"]))
    if ctx.get("running"):
        lines.append("Running now: " + "; ".join(r["label"] for r in ctx["running"]))
    if ctx.get("waiting"):
        lines.append(f"Waiting on their approval ({ctx['waiting']}): " + "; ".join(ctx.get("waiting_what") or [])
                     + " (these are separate from the finished work above)")
    if ctx.get("interests"):
        lines.append("Their engagements: " + "; ".join(ctx["interests"]))
    if ctx.get("scheduled"):
        lines.append("Scheduled work that finished since they last looked (mention it first, briefly): "
                     + "; ".join(f"{n['title']}" + (f" ({n['body']})" if n.get("body") else "") for n in ctx["scheduled"]))
    if ctx.get("stale"):
        lines.append(f"One thing they asked you to remember may be out of date ({ctx['stale']['why']}): "
                     f"\"{ctx['stale']['claim']}\". Ask once, briefly, whether it still holds.")
    if ctx.get("away"):
        lines.append(f"They were last here {ctx['away']}"
                     + (": since then, finished " + "; ".join(f"{f['label']} ({f['ago']})" for f in ctx["since_away"])
                        if ctx.get("since_away") else ""))
    return "\n".join(lines)


def for_you(texts, embed=None):
    """For each text, {"engagement", "engagement_id", "score"} when it is close by meaning to one of the person's
    engagements, else None. [None, ...] when the embedder does not answer: nothing is claimed as personal then."""
    texts = [str(t or "") for t in texts]
    try:                                       # (approach 9) "For you" is personal: only with personalization Personal
        from . import beliefs
        if beliefs.mode_for("") != "personal":
            return [None] * len(texts)
    except Exception:
        pass
    mine = interests()
    if not mine or not texts:
        return [None] * len(texts)
    from . import localrank
    try:
        vecs = (embed or localrank.embed)([m["text"] for m in mine] + texts)
    except Exception:
        return [None] * len(texts)
    ev, tv = vecs[:len(mine)], vecs[len(mine):]
    out = []
    for v in tv:
        score, m = max(((localrank.cosine(v, e), m) for e, m in zip(ev, mine)), key=lambda x: x[0])
        if score < FOR_YOU:
            out.append(None)
            continue
        label = f"your search: {m['title']}" if m["kind"] == "search" else m["title"]
        out.append({"label": label, "kind": m["kind"], "engagement": m["title"] if m["kind"] == "engagement" else "",
                    "engagement_id": m["id"], "score": round(score, 3)})
    return out
