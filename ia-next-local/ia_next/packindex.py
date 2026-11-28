"""HiC's data packs, kept in a local index (field test 23 Nov, S7: "pack ingestion into the local index").

A pack search asked HiC's feeds live on every run: two to five minutes, the latest two items of each feed whatever the
question, and whole batches lost to a slow feed. Measured 24 Nov: the AI Trends pack (109 feeds) returned nothing on
students for a month, because a feed's latest two items are rarely about the question.

Now every item any pack search returns is remembered here, a scheduled pass reads more of each feed while the machine
is idle, and a research run searches this index first: instant, by the question's own words, over everything the
feeds have published since the index began, not only their latest items. HiC stays the source: this is a cache of
what it returned, with the publisher, pack, date and address each item came with.
"""
import json
import re
import threading
import time

from . import store

INGEST_HOURS = 6                  # how often the idle pass runs
PER_SOURCE = 10                   # items read from each feed on the idle pass
INGEST_BUDGET_SECONDS = 300
_LOCK = threading.Lock()
_READY = None                     # the connection whose tables exist (the store reopens its file in tests)


def _db():
    global _READY
    c = store.conn()
    if _READY is not c:
        with _LOCK:
            c.executescript("""
CREATE TABLE IF NOT EXISTS pack_items (url TEXT PRIMARY KEY, title TEXT, date TEXT, content TEXT, publisher TEXT,
  pack TEXT, tier INTEGER, fetched REAL);
CREATE VIRTUAL TABLE IF NOT EXISTS pack_items_fts USING fts5(title, content, content='pack_items', content_rowid='rowid');
CREATE TRIGGER IF NOT EXISTS pack_items_ai AFTER INSERT ON pack_items BEGIN
  INSERT INTO pack_items_fts(rowid, title, content) VALUES (new.rowid, new.title, new.content); END;
CREATE TRIGGER IF NOT EXISTS pack_items_ad AFTER DELETE ON pack_items BEGIN
  INSERT INTO pack_items_fts(pack_items_fts, rowid, title, content) VALUES ('delete', old.rowid, old.title, old.content); END;
CREATE TABLE IF NOT EXISTS pack_index_state (k TEXT PRIMARY KEY, v TEXT);
""")
            _READY = c
    return c


def _get(k, default=None):
    r = _db().execute("SELECT v FROM pack_index_state WHERE k = ?", (k,)).fetchone()
    try:
        return json.loads(r["v"]) if r else default
    except ValueError:
        return default


def _set(k, v):
    with _LOCK:
        _db().execute("INSERT INTO pack_index_state (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", (k, json.dumps(v)))


def remember(items):
    """Keep what a pack search returned. An item already held keeps its first text unless the new one is longer."""
    n = 0
    c = _db()
    with _LOCK:
        for it in items or []:
            url = str(it.get("url") or "")
            if not url.startswith("https://") or not it.get("pack"):
                continue
            body = str(it.get("content") or "")
            old = c.execute("SELECT rowid, length(content) AS n FROM pack_items WHERE url = ?", (url,)).fetchone()
            if old and old["n"] >= len(body):
                continue
            if old:
                c.execute("DELETE FROM pack_items WHERE url = ?", (url,))
            c.execute("INSERT INTO pack_items (url, title, date, content, publisher, pack, tier, fetched) VALUES (?,?,?,?,?,?,?,?)",
                      (url, str(it.get("title") or "")[:300], str(it.get("date") or "")[:10], body[:60_000],
                       str(it.get("publisher") or "")[:120], str(it["pack"]), int(it.get("tier") or 3), time.time()))
            n += 1
    return n


def used(pack_ids):
    """Note the packs a person's work uses, so the idle pass keeps those current."""
    have = _get("packs", {}) or {}
    now = time.time()
    for p in pack_ids or []:
        have[p] = now
    _set("packs", {k: v for k, v in have.items() if now - v < 30 * 86400})


def count(pack_ids=None):
    if pack_ids:
        q = f"SELECT COUNT(*) AS n FROM pack_items WHERE pack IN ({','.join('?' * len(pack_ids))})"
        return int(_db().execute(q, tuple(pack_ids)).fetchone()["n"])
    return int(_db().execute("SELECT COUNT(*) AS n FROM pack_items").fetchone()["n"])


def search(pack_ids, query, since="", limit=60):
    """Items of the chosen packs that hold the question's words, best match first: [{"title", "url", "date", "content",
    "publisher", "pack", "tier", "local": True}]. `since` (YYYY-MM-DD) leaves out items dated before it; undated ones stay
    for the caller's own rule."""
    words = list(dict.fromkeys(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9]{3,}", str(query or ""))))[:10]
    packs = [p for p in pack_ids or [] if p]
    if not words or not packs:
        return []
    match = " OR ".join(f'"{w}"' for w in words)
    q = ("SELECT p.url, p.title, p.date, p.content, p.publisher, p.pack, p.tier FROM pack_items_fts f JOIN pack_items p ON p.rowid = f.rowid "
         f"WHERE pack_items_fts MATCH ? AND p.pack IN ({','.join('?' * len(packs))}) "
         + ("AND (p.date = '' OR p.date >= ?) " if since else "") + "ORDER BY bm25(pack_items_fts, 3.0, 1.0) LIMIT ?")
    args = (match, *packs) + ((since,) if since else ()) + (int(limit),)
    try:
        rows = _db().execute(q, args).fetchall()
    except Exception:
        return []
    return [dict(r, local=True) for r in map(dict, rows)]


FEED_DAYS = 120                   # items a feed read directly may be at most this old


DIRECT_FEEDS = 60                 # feeds read directly in one pass, at most (the rest come round on the next)


def direct_feeds(pid, source_ids, read=None, now=None, limit=DIRECT_FEEDS, workers=6):
    """The pack's own feeds read straight from their addresses on this machine, for sources that answered nothing to
    HiC's search (28 Nov pack audit: HiC's multi-search keeps only items holding the query's words, so a think-tank
    feed gave nothing to "Academic Analyst" though it publishes weekly). Every item from the last FEED_DAYS is kept,
    with its publisher and date. reddit.com feeds are skipped (this machine is refused; the subreddits are read through
    the Reddit app access instead). Returns the items kept."""
    import datetime as _dt
    from . import localpacks, packsources
    reg = packsources.registry()
    read = read or localpacks._feed
    since = ((_dt.date.fromtimestamp(now) if now else _dt.date.today()) - _dt.timedelta(days=FEED_DAYS)).isoformat()
    feeds = []
    for sid in source_ids:
        s = reg.get(sid) or {}
        url = str(s.get("url") or "")
        if (s.get("kind") or s.get("type")) in ("rss", "reddit_feed") and url.startswith("http") and "reddit.com" not in url:
            feeds.append((sid, s, url))
    from concurrent.futures import ThreadPoolExecutor

    def one(f):
        try:
            return f, read(f[2]) or []
        except Exception:
            return f, []
    items = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(one, feeds[:limit]))
    for (sid, s, url), got in results:
        for it in got:
            day = _iso(it.get("date"))
            if day and day < since:
                continue
            items.append({"title": it.get("title"), "url": it.get("url"), "date": day, "content": it.get("content"),
                          "publisher": s.get("name") or sid, "pack": pid, "tier": int(s.get("tier") or 2)})
    return remember(items)


REDDIT_FILL_BELOW = 10            # a pack whose sources gave fewer items than this also reads its own subreddits
THIN_PACK = 60                    # ... and so does a pack holding fewer items than this in all
REDDIT_FILL_POSTS = 25


def reddit_fill(pid, query, search=None):
    """The pack's own subreddits, searched through IA Next's Reddit app access, into the index (28 Nov pack audit: the
    Social Listening pack held nothing, because its 26 Reddit feeds time out from this machine; reddit.com refuses
    plain fetches here, and the app's own access is how research runs read Reddit). Returns the items kept."""
    from . import packsocial
    if not packsocial.subreddits(pid):
        return 0
    try:
        posts, _rep = (search or packsocial.search_pack)(pid, query, limit=REDDIT_FILL_POSTS)
    except Exception:
        return 0
    return remember([{"title": p.get("title"), "url": p.get("url"), "date": _iso(p.get("date")),
                      "content": str(p.get("text") or "")[:4000], "publisher": f"Reddit r/{p.get('subreddit') or ''}".strip(),
                      "pack": pid, "tier": 3} for p in posts or [] if p.get("url")])


def topic_queries(pid, n=2):
    """Single topic words of a pack (hic.PACK_WORDS), as further fill queries: one word each, since research APIs treat
    several words as all required."""
    try:
        from . import hic
        words = [w.replace("-", " ") for w in str(hic.PACK_WORDS.get(pid) or "").split()]
    except Exception:
        words = []
    return list(dict.fromkeys(w for w in words if len(w) >= 4))[:n]


def ingest(pack_ids, call, per_source=PER_SOURCE, budget_seconds=INGEST_BUDGET_SECONDS, batch=3):
    """Read more of each feed of the packs into the index. `call(method, path, timeout, **kw)` is hic._call. Stops at
    the time budget; a batch that fails is skipped. Returns {"packs", "sources", "items", "seconds"}."""
    t0 = time.time()
    kept = seen = 0
    for pid in pack_ids:
        from_here = kept
        try:
            pack = call("GET", f"/api/source-packs/{pid}", 20)
        except Exception:
            continue
        ids = pack.get("sourceIds") or []
        # the pack's name first, then its own topic words for the sources that answered nothing (28 Nov fill: the
        # Academic pack's 56 sources gave nothing for "Academic Analyst"; OpenAlex and its feeds answer a real subject)
        queries = [" ".join(re.findall(r"[A-Za-z]{4,}", str(pack.get("name") or pid)))[:80] or pid] + topic_queries(pid)
        silent = list(ids)
        for words in queries:
            todo, answered = silent, set()
            for i in range(0, len(todo), batch):
                if time.time() - t0 > budget_seconds:
                    break
                part = todo[i:i + batch]
                try:
                    out = call("GET", "/api/multi-search", 40, params={"q": words, "sources": ",".join(part), "limit": per_source})
                except Exception:
                    continue
                seen += len(part)
                productive([sid for res, sid in zip(out.get("results") or [], part) if res.get("items")])
                items = []
                for res, sid in zip(out.get("results") or [], part):
                    if res.get("items"):
                        answered.add(sid)
                    for it in res.get("items") or []:
                        items.append({"title": it.get("title"), "url": it.get("url"), "date": _iso(it.get("date")), "content": it.get("content"),
                                      "publisher": res.get("source") or sid, "pack": pid, "tier": res.get("credibilityTier") or 3})
                kept += remember(items)
            silent = [s for s in todo if s not in answered]
            if not silent or time.time() - t0 > budget_seconds:
                break
        if silent and time.time() - t0 <= budget_seconds:
            kept += direct_feeds(pid, silent)
        if kept - from_here < REDDIT_FILL_BELOW or count([pid]) < THIN_PACK:
            # (28 Nov) a pack whose sources answer only a specific question (Academic, Financial Services) or have gone
            # quiet (some Workforce feeds) stays thin; its subreddits fill it, one topic word at a time
            for q in (topic_queries(pid, 2) or [queries[0]]):
                kept += reddit_fill(pid, q)
                if count([pid]) >= THIN_PACK:
                    break
    out = {"packs": list(pack_ids), "sources": seen, "items": kept, "seconds": round(time.time() - t0, 1), "held": count()}
    stamps = _get("ingested", {}) or {}
    for pid in pack_ids:
        stamps[pid] = time.time()
    _set("ingested", stamps)
    store.event("pack_index_ingested", out)
    return out


def read_whole(pack_ids, call, queries, budget_seconds=240, per_source=PER_SOURCE, workers=4, batch=2, say=None):
    """Every source of the chosen packs asked for up to `per_source` items, for each query in turn, into the index
    (QA 25 Nov, E2: a pack of more than 200 sources was asked for 2 to 5 items per source with one keyword string).
    This is how HiC searches a pack: every source, ten items, once per question of the research plan. Sources are
    asked two at a time on several lines, because one hanging feed fails a whole batch. A (pack, query) pair read in
    the last INGEST_HOURS is not read again. Returns {"sources", "asked", "answered", "items", "held", "seconds",
    "complete", "fresh"}: complete when the first query reached every source that can answer."""
    from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as _Late
    t0 = time.time()
    owner, ids = {}, []
    for pid in pack_ids:
        try:
            for sid in call("GET", f"/api/source-packs/{pid}", 20).get("sourceIds") or []:
                if sid not in owner:
                    owner[sid] = pid
                    ids.append(sid)
        except Exception:
            continue
    aside = set(set_aside())
    try:                                          # (26 Nov) the kinds multi-search cannot answer are read by packsources.py
        from . import packsources
        ids = packsources.multi_only(ids)
    except Exception:
        pass
    live_ids = [s for s in ids if s not in aside]
    fresh = dict(_get("whole", {}) or {})
    out = {"sources": len(ids), "asked": 0, "answered": 0, "items": 0, "complete": False, "fresh": 0, "set_aside": len(ids) - len(live_ids)}
    answered_ids, failed = set(), []
    qs = [x for x in dict.fromkeys(" ".join(str(q or "").split())[:200] for q in queries or []) if x][:3]
    for qi, q in enumerate(qs):
        left = budget_seconds - (time.time() - t0)
        if left <= 5:
            break
        # a longer period reads further back into each feed, and is its own reading (a 30-day read does not stand in for it)
        mark = f"|{per_source}" if per_source > PER_SOURCE else ""
        todo = [s for s in live_ids if time.time() - float(fresh.get(f"{owner[s]}|{q.lower()}{mark}", 0)) > INGEST_HOURS * 3600]
        if qi == 0:
            out["fresh"] = len(live_ids) - len(todo)
        elif answered_ids:
            todo = [s for s in todo if s in answered_ids]          # later questions go to the feeds that answer
        if not todo:
            if qi == 0:
                out["complete"] = True
            continue
        parts = [todo[i:i + batch] for i in range(0, len(todo), batch)]

        def run(part, q=q):
            try:
                return part, call("GET", "/api/multi-search", 40, params={"q": q, "sources": ",".join(part), "limit": per_source})
            except Exception:
                return part, None

        pool = ThreadPoolExecutor(max_workers=workers)
        futs = [pool.submit(run, p) for p in parts]
        done_parts, asked_q = 0, 0
        try:
            for f in as_completed(futs, timeout=left):
                part, got = f.result()
                done_parts += 1
                asked_q += len(part)
                out["asked"] += len(part)
                if got is None:
                    failed.extend(part)
                    continue
                results = got.get("results") or []
                items = []
                for res, sid in zip(results, part):
                    if res.get("items"):
                        answered_ids.add(sid)
                    for it in res.get("items") or []:
                        items.append({"title": it.get("title"), "url": it.get("url"), "date": _iso(it.get("date")), "content": it.get("content"),
                                      "publisher": res.get("source") or sid, "pack": owner.get(sid, ""), "tier": res.get("credibilityTier") or 3})
                out["items"] += remember(items)
                if say and done_parts % 10 == 0:
                    try:
                        # 26 Nov: the count of every question's asks was shown against one question's total ("199 of 63")
                        say(f"reading every source of the chosen packs" + (f", question {qi + 1} of {len(qs)}" if len(qs) > 1 else "")
                            + f": {asked_q} of {len(todo)} asked, {len(answered_ids)} answered")
                    except Exception:
                        pass
        except _Late:
            pass
        for f in futs:
            f.cancel()
        pool.shutdown(wait=False)
        if done_parts == len(parts):
            now = time.time()
            for pid in pack_ids:
                fresh[f"{pid}|{q.lower()}{mark}"] = now
            if qi == 0:
                out["complete"] = True
    try:
        _set("whole", {k: v for k, v in fresh.items() if time.time() - float(v) < 7 * 86400})
        if answered_ids:
            productive(sorted(answered_ids))
            if failed:
                suspects(failed)
    except Exception:
        pass
    out.update(answered=len(answered_ids), held=count(list(pack_ids)), seconds=round(time.time() - t0, 1))
    store.event("pack_read_whole", dict(out, packs=list(pack_ids)))
    return out


def _iso(raw):
    from . import currency
    return currency.parse_date(raw) or ""


ROTATE = 3                        # packs nobody has used yet, read on each idle pass beside the used ones


def rotation(all_packs, used, k=ROTATE):
    """The k packs outside `used` read longest ago, never-read first (28 Nov audit: only the four packs anyone had used
    were ever read into the index; Agriculture and twelve other HiC packs, and the two local packs, held nothing)."""
    stamps = _get("ingested", {}) or {}
    rest = [p for p in all_packs if p not in used]
    return sorted(rest, key=lambda p: (float(stamps.get(p) or 0), p))[:k]


def maybe_ingest(call, now=None, idle=lambda: True, all_packs=None):
    """The idle pass: at most every INGEST_HOURS, only when no work is running, for the packs people's work uses
    (their engagements' default packs and the packs of recent runs) and, in rotation, every other pack, so each pack's
    index fills whether or not it has been used yet. Returns the ingest result, or None."""
    now = now or time.time()
    if now - float(_get("last_ingest", 0) or 0) < INGEST_HOURS * 3600 or not idle():
        return None
    packs = set((_get("packs", {}) or {}).keys())
    for e in store.list_engagements(include_hidden=False):
        packs.update((e.get("settings") or {}).get("packs") or [])
    if all_packs is None:
        from . import hic
        all_packs = list(hic.PACKS)
    packs.update(rotation(all_packs, packs))
    if not packs:
        return None
    _set("last_ingest", now)
    return ingest(sorted(packs), call)


# ---- feeds that do not answer (24 Nov: 60 of 226 pack sources timed out in one run) ----------------------------------
# A batch of ten fails when one feed in it hangs, so nine good feeds are lost with it and the run waits forty seconds
# for nothing. The feeds of a failed batch become suspects. The idle pass asks each suspect alone: one that answers is
# cleared (and its items kept); one that hangs is set aside. A live search leaves the set-aside feeds out, so it does
# not wait for them, and the index still serves whatever they published before. Each is tried again after a week.
RETRY_SLOW_DAYS = 7
PROBE_TIMEOUT = 45


def suspects(source_ids=None, clear=None):
    """Add feeds of a failed batch to the suspects, or clear feeds that answered. Returns the suspects."""
    have = set(_get("suspects", []) or [])
    have |= set(source_ids or [])
    have -= set(clear or [])
    _set("suspects", sorted(have))
    return sorted(have)


def set_aside(now=None):
    """{feed id: when it was set aside} for feeds that hung when asked alone, within the retry period."""
    now = now or time.time()
    return {k: v for k, v in (_get("slow", {}) or {}).items() if now - float(v) < RETRY_SLOW_DAYS * 86400}


def probe(call, owner=None, budget_seconds=240, now=None):
    """Ask each suspect feed alone. Returns {"asked", "cleared", "set_aside", "items"}."""
    now = now or time.time()
    slow = dict(_get("slow", {}) or {})
    todo = [s for s in suspects() if s not in set_aside(now)]
    t0, cleared, hung, kept = time.time(), [], [], 0
    for sid in todo:
        if time.time() - t0 > budget_seconds:
            break
        try:
            out = call("GET", "/api/multi-search", PROBE_TIMEOUT, params={"q": "news", "sources": sid, "limit": PER_SOURCE})
        except Exception:
            slow[sid] = now
            hung.append(sid)
            continue
        cleared.append(sid)
        slow.pop(sid, None)
        pack = (owner or {}).get(sid) or ""
        items = [{"title": it.get("title"), "url": it.get("url"), "date": _iso(it.get("date")), "content": it.get("content"),
                  "publisher": res.get("source") or sid, "pack": pack, "tier": res.get("credibilityTier") or 3}
                 for res in out.get("results") or [] for it in res.get("items") or []]
        kept += remember(items) if pack else 0
    _set("slow", slow)
    suspects(clear=cleared + hung)
    result = {"asked": len(cleared) + len(hung), "cleared": len(cleared), "set_aside": len(hung), "items": kept,
              "waiting": len(suspects())}
    store.event("pack_feeds_probed", dict(result, slow=hung[:20]))
    return result


def productive(source_ids=None):
    """{feed id: when it last returned items}. With ids, records that they just did."""
    have = dict(_get("productive", {}) or {})
    if source_ids:
        now = time.time()
        for s in source_ids:
            have[s] = now
        _set("productive", have)
    return have
