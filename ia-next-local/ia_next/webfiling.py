"""Web answers kept (owner, 28 Nov 2026: "make sure that results, even from web searches, are chunked, stored, indexed into
second brain, wiki, library, and are retrievable context placed in engagement memory and accessible in AI chat when asked
about related info").

After a web answer is sent, a background thread files the pages it rests on the way a research run files its sources:
- each page is read in full where it can be (pagetext.read, the deep reader; a page that cannot be read keeps its
  headline and summary), stored as evidence, cut into passages with "lib/" pointers and embedded on the Library's pass
  (secondbrain.file_locally), then sent to HiC's wiki after the fact (secondbrain.archive_hic_later);
- the engagement in focus holds them, or, with none in focus, the hidden "Web answers" engagement, so they are in the
  Library either way and the person can use them in any engagement (owner, 25 Nov: material is the person's);
- the engagement's source list gains them (results/sources.json, marked web_answer), and its memory gains one note:
  the question, the date and the answer's first lines, so chat's recall finds what was asked and what came back.
Nothing here calls a model.
"""
import contextvars
import hashlib
import os
import threading

from . import store

WEB_ENGAGEMENT = "Web answers"
READ_WORKERS = 4
NOTE_CHARS = 600


def engagement_for(focus=""):
    """The engagement in focus, or the hidden "Web answers" engagement (made the first time it is needed)."""
    if focus and store.get_engagement(focus):
        return focus
    for e in store.list_engagements(include_hidden=True):
        if e.get("title") == WEB_ENGAGEMENT:
            return e["id"]
    return store.create_engagement(WEB_ENGAGEMENT, "The pages behind answers to web questions asked in chat, kept so later "
                                   "questions and work can use them", hidden=True)


def source_id(url):
    return "web_" + hashlib.sha1(str(url or "").encode("utf-8")).hexdigest()[:12]


def _text(item, read):
    """(text, read_in_full): the page's own text when the deep reader gets it, else the headline and summary."""
    fallback = " ".join(x for x in (item.get("title"), item.get("snippet")) if x).strip()
    try:
        got = read(item["url"])
    except Exception:
        got = {}
    text = str((got or {}).get("text") or "").strip()
    if (got or {}).get("ok") and len(text) > len(fallback) + 200:
        return text, True
    return fallback, False


def keep(said, got, focus="", conversation="", read=None, archive=True):
    """File one web answer's sources. Returns {"engagement", "filed", "read_in_full", "already"}."""
    from concurrent.futures import ThreadPoolExecutor

    from . import memory, secondbrain
    if read is None:
        from . import pagetext
        read = lambda url: pagetext.read(url, deep=True, browser=False)      # noqa: E731  (no browser: seconds, not minutes)
    items, seen = [], set()
    for it in (got or {}).get("items") or []:
        if str(it.get("url") or "").startswith("http") and it["url"] not in seen:
            seen.add(it["url"])
            items.append(it)
    if not items:
        return {"engagement": "", "filed": 0, "read_in_full": 0, "already": 0}
    eid = engagement_for(focus)
    have = {r["url"] for r in store.conn().execute("SELECT url FROM evidence WHERE engagement_id = ?", (eid,))}
    todo = [it for it in items if it["url"] not in have]
    with ThreadPoolExecutor(max_workers=READ_WORKERS) as ex:
        texts = list(ex.map(lambda it: _text(it, read), todo))
    sources = []
    for it, (text, full) in zip(todo, texts):
        if len(text) < 40:
            continue
        sources.append({"id": source_id(it["url"]), "url": it["url"], "title": it.get("title") or it["url"],
                        "publisher": it.get("publisher") or "", "date": it.get("date") or "", "text": text,
                        "kind": "article", "web_answer": True, "read_in_full": full, "thumbnail": it.get("thumbnail") or "",
                        "asked": str(said or "")[:300]})
    filed = secondbrain.file_locally(eid, sources) if sources else {}
    if sources:
        rec = secondbrain._read_json(eid, "results/sources.json", {})
        known = {s.get("id") for s in rec.get("sources") or []}
        rec["sources"] = (rec.get("sources") or []) + [dict(s) for s in sources if s["id"] not in known]
        secondbrain._write_json(eid, "results/sources.json", rec)
        if archive:
            secondbrain.archive_hic_later(eid, sources)
    cap = min(NOTE_CHARS, int(getattr(memory, "TIER_NOTE_CAP", NOTE_CHARS + 220)) - 220)    # memory caps a note too
    first = " ".join(str((got or {}).get("reply") or "").split())[:max(120, cap)]
    memory.remember_scoped("engagement", eid, f"Web answer to \"{' '.join(str(said or '').split())[:200]}\": {first}", "web answer")
    out = {"engagement": eid, "filed": sum(1 for s in sources if filed.get(s["id"])),
           "read_in_full": sum(1 for s in sources if s["read_in_full"]), "already": len(items) - len(todo)}
    store.event("web_answer_filed", dict(out, conversation=conversation, sources=[s["id"] for s in sources]), eid)
    return out


def notes_matching(query, focus="", limit=5):
    """The memory notes of earlier web answers (the engagement in focus, else "Web answers") that share words with the
    query, best first: [{"text", "when"}]. Read by chat's recall, so a question about an earlier search finds it."""
    import datetime
    import re

    from . import memory
    scope = focus if focus and store.get_engagement(focus) else next(
        (e["id"] for e in store.list_engagements(include_hidden=True) if e.get("title") == WEB_ENGAGEMENT), "")
    if not scope:
        return []
    words = {w for w in re.findall(r"[a-z0-9]{4,}", str(query or "").lower())}
    scored = []
    for n in memory.scoped_notes("engagement", scope, limit=200):
        if n.get("source") != "web answer":
            continue
        hit = len(words & set(re.findall(r"[a-z0-9]{4,}", n["text"].lower())))
        if hit:
            scored.append((hit, n["ts"], {"text": n["text"], "when": datetime.date.fromtimestamp(n["ts"]).isoformat()}))
    return [x for _h, _t, x in sorted(scored, key=lambda s: (-s[0], -s[1]))[:limit]]


def keep_later(said, got):
    """keep() in the background, with the turn's focus and trace (so "How this answer was made" shows the filing)."""
    turn = store.TURN.get() or {}
    ctx = contextvars.copy_context()

    def run():
        try:
            keep(said, got, focus=turn.get("focus") or "", conversation=turn.get("conversation") or "",
                 archive=os.environ.get("IA_NEXT_KEEP_READY", "1") != "0")          # under test: nothing sent to HiC
        except Exception as e:
            store.event("web_answer_filing_failed", {"error": str(e)[:300]})
    t = threading.Thread(target=lambda: ctx.run(run), daemon=True, name="web-answer-filing")
    t.start()
    return t
