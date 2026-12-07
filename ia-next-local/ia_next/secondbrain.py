"""The second brain: every source IA Next Local builds from is filed in its own Library (librarysearch.py), cut into
passages on this machine and embedded by the local embedding model, so later work reuses it. Builders read evidence back
as passage pointers (`lib/<page>#cN`) instead of the first few thousand characters of each source.

Why (17 Nov owner failure): a product vision deck asked to use three attached documents saw only the first 12,000
characters of each source, alongside an old test interview. With chunks, a named source is read whole when it fits the
budget, and the rest of the engagement is never mixed in (source_ids select the pages, as a manifest selection).

History: until 3 Dec 2026 pages went to HiC's wiki through its proxy (/api/wiki/write-article, chunks-by-goal,
read-article). HiC's wiki was copied into the Library on 26 Nov (hicmigrate.py), and on 3 Dec the owner asked for IA Next
Local to stand on its own ("Why do we have to be coupled to HiC's containers?"), so nothing here calls HiC any more. An
old pointer into HiC's wiki (`articles/...#cN`) is read from the Library's copy of that page.
"""
import hashlib
import json
import math
import re
import threading
import urllib.parse

from . import config, hic, providers, store

def budget_chars(seat="artifact", evidence_tokens=None, max_out=12000, reserve_tokens=4000, ctx=None):
    """Evidence characters one call may carry and still fit its model's fixed context (uplift plan WS-5 step 1): the
    context less the reply's room (capped as providers.context_for caps it), the head (system, instructions, schema:
    reserve_tokens) and a margin, at the model's measured characters per token with a tenth spare. `evidence_tokens`
    asks for less than fits. Before 23 Nov this was a flat 60,000 characters, counted at three per token, which sent
    a full builder call over the 32k floor and reloaded the model."""
    model = config.SEATS[seat]["primary"]
    ctx = ctx or config.CTX_FLOOR.get(model, 32768)
    cpt = config.CHARS_PER_TOKEN.get(model, 3.0) * 0.9
    tokens = ctx - min(int(max_out), 12000) - 512 - int(reserve_tokens)
    if evidence_tokens:
        tokens = min(tokens, int(evidence_tokens))
    return max(12_000, int(tokens * cpt))


BUDGET_CHARS = budget_chars("artifact")   # evidence handed to one builder call: Qwen at 32,768 holds about 59,800
LOCAL_CHUNK_CHARS = 1_500
MAP_REL = "results/second_brain.json"
_LOCK = threading.Lock()


def _sha(text):
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _map(eid):
    try:
        with open(store.safe_path(eid, MAP_REL), encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, ValueError):
        return {}


def _save_map(eid, m):
    p = store.safe_path(eid, MAP_REL)
    import os
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(m, fh, indent=1, ensure_ascii=False)


def archive(eid, src):
    """File one source in IA Next Local's Library and return its page pointer ("lib/..."). Re-files only when the text
    changed; a source an older run archived in HiC's wiki is filed in the Library the first time it is used again.
    (3 Dec, owner: IA Next Local is self-contained; sources used to go to HiC's wiki through its proxy.)"""
    text = src.get("text") or ""
    if len(text) < 40:
        return ""
    digest = _sha(text)
    with _LOCK:
        known = _map(eid).get(src["id"])
    if known and known.get("sha256") == digest and str(known.get("wiki_path") or "").startswith("lib/"):
        return known["wiki_path"]
    return file_locally(eid, [src]).get(src["id"]) or ""


def archive_upload_later(eid, sid):
    """Archive a new upload in the background (the upload does not wait for it). A failure is left alone: the source
    is archived when work is next built from it, and that build's evidence report says which path served it."""
    import os
    if os.environ.get("IA_NEXT_KEEP_READY", "1") == "0":   # under test: a late thread on a database being reset crashes the run
        return
    def run():
        try:
            from . import transcripts
            src = next((u for u in transcripts.uploaded_sources(eid) if u["id"] == sid), None)
            if src:
                archive(eid, src)
                guide(eid, sid)                   # N1: every source gets its guide on add, with no button
        except Exception:
            pass
    threading.Thread(target=run, daemon=True, name=f"archive-{sid}").start()


def _manifest_chunks(eid, src):
    """The source's Library passages, in document order: [{source_id, title, pointer, text}]. The passages are kept in
    the engagement's map, so an unchanged source is never cut again."""
    path = archive(eid, src)
    if not path:
        return []
    digest = _sha(src.get("text") or "")
    with _LOCK:
        entry = _map(eid).get(src["id"]) or {}
    cached = entry.get("chunks") if entry.get("sha256") == digest and entry.get("wiki_path") == path else None
    if not cached:                                # filed before its passages were kept here: file it again, once
        file_locally(eid, [src])
        with _LOCK:
            cached = (_map(eid).get(src["id"]) or {}).get("chunks") or []
    return [{"source_id": src["id"], "title": src.get("title") or src["id"], "pointer": c["pointer"], "text": c["text"]}
            for c in cached]


def _local_chunks(src):
    """Paragraph-packed chunks of the whole text, so a long source is read in full when the Library cannot take it."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", src.get("text") or "") if p.strip()]
    out, cur = [], ""
    for p in paras:
        while len(p) > LOCAL_CHUNK_CHARS:              # one huge paragraph: split it on sentence ends
            cut = p.rfind(". ", 0, LOCAL_CHUNK_CHARS)
            cut = cut + 1 if cut > LOCAL_CHUNK_CHARS // 3 else LOCAL_CHUNK_CHARS
            if cur:
                out.append(cur)
                cur = ""
            out.append(p[:cut].strip())
            p = p[cut:].strip()
        if cur and len(cur) + len(p) + 2 > LOCAL_CHUNK_CHARS:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        out.append(cur)
    return [{"source_id": src["id"], "title": src.get("title") or src["id"], "pointer": "", "text": t} for t in out if t]


_WORD = re.compile(r"[a-z][a-z0-9]{2,}")


def _rank(chunks, objective):
    """Chunks ordered by how much of the objective they speak to: term overlap weighted by rarity across the chunks."""
    terms = set(_WORD.findall((objective or "").lower()))
    if not terms:
        return list(chunks)
    docs = [set(_WORD.findall(c["text"].lower())) for c in chunks]
    n = len(docs)
    idf = {t: math.log(1 + n / (1 + sum(1 for d in docs if t in d))) for t in terms}
    scored = [(sum(idf[t] for t in terms if t in d), -i) for i, d in enumerate(docs)]
    order = sorted(range(n), key=lambda i: scored[i], reverse=True)
    return [chunks[i] for i in order]


def material(eid, sources, objective="", budget=BUDGET_CHARS, prefer=None):
    """Evidence for one builder call from the given sources (already scoped to what the person named). Returns
    (chunks in document order, report). Every chunk of every source is included when they fit the budget; otherwise
    the chunks that speak most to the objective, keeping document order. `prefer` holds the ids of the sources the
    person asked for: their chunks are kept before any other source's (18 Nov, material.py)."""
    chunks, via = [], {}
    for s in sources:
        got = None
        try:
            got = _manifest_chunks(eid, s)
        except Exception as e:                      # the Library could not take it: plain local chunks below
            via.setdefault("_reason", str(e)[:200])
        if got:
            via[s["id"]] = "manifest"
        else:
            got = _local_chunks(s)
            via[s["id"]] = "local"
        chunks += got
    total = sum(len(c["text"]) for c in chunks)
    report = {"sources": len(sources), "chunks_available": len(chunks), "chars_available": total, "via": via}
    if total <= budget:
        report.update(chunks_used=len(chunks), full_coverage=True)
        return chunks, report
    keep, used = set(), 0
    ranked = _rank(chunks, objective)
    if prefer:
        ranked = [c for c in ranked if c["source_id"] in prefer] + [c for c in ranked if c["source_id"] not in prefer]
    for c in ranked:
        if used + len(c["text"]) <= budget:
            keep.add(id(c))
            used += len(c["text"])
    picked = [c for c in chunks if id(c) in keep]
    report.update(chunks_used=len(picked), full_coverage=False)
    return picked, report


def expand(query, call=None):
    """Up to two other phrasings of a broad question, from the fast model (uplift plan WS-3 step 4); [] for a narrow
    one (more than eight words or quoting a phrase) or when the model is unavailable."""
    q = (query or "").strip()
    if len(q.split()) > 8 or '"' in q:
        return []
    call = call or providers.claude
    schema = {"type": "object", "additionalProperties": False, "required": ["variants"],
              "properties": {"variants": {"type": "array", "maxItems": 2, "items": {"type": "string", "maxLength": 120}}}}
    try:
        text, _, _ = call(config.SEATS["fast"]["primary"], "You rephrase a research question two other ways, each naming "
                          "different words a source might use. Return only the variants.", [{"role": "user", "content": q}],
                          providers.Ledger(limit_usd=0.5, purpose="recall"), max_tokens=200, effort="low", json_schema=schema)
        out = [str(v).strip() for v in (providers.parse_json(text).get("variants") or []) if str(v).strip()]
        # a variant must use other words (23 Nov, live: the small model answered "AI detectors (alternative phrasing)")
        own = set(_WORD.findall(q.lower()))
        fresh = lambda v: (lambda w: bool(w) and len(w & own) / len(w | own) < 0.7 and "phrasing" not in v.lower())(set(_WORD.findall(v.lower())))
        return [v for v in out if fresh(v)][:2]
    except Exception:
        return []


def rerank(query, items, call=None):
    """The candidates ordered by how directly each answers the question, scored 0 to 3 by the fast model in one call
    (uplift plan WS-3 step 4: rerank after the manifest has seeded the candidates). The input order is kept when the
    model is unavailable or answers badly."""
    if len(items) < 3:
        return items
    call = call or providers.claude
    listing = "\n".join(f'<c n="{i}">{it["excerpt"][:500]}</c>' for i, it in enumerate(items))
    # the grammar fixes the count: asked in words, the small model returned 11 scores for 12 passages (23 Nov, live)
    schema = {"type": "object", "additionalProperties": False, "required": ["scores"],
              "properties": {"scores": {"type": "array", "minItems": len(items), "maxItems": len(items),
                                        "items": {"type": "integer", "minimum": 0, "maximum": 3}}}}
    try:
        text, _, _ = call(config.SEATS["fast"]["primary"], "Score how directly each passage answers the question: 3 answers it, "
                          "2 is about it, 1 mentions it, 0 is unrelated. One score per passage, in order.",
                          [{"role": "user", "content": f"Question: {query}\n\n{listing}"}],
                          providers.Ledger(limit_usd=0.5, purpose="recall"), max_tokens=300, effort="low", json_schema=schema)
        sc = [int(x) for x in providers.parse_json(text).get("scores") or []]
        if len(sc) != len(items):
            return items
        order = sorted(range(len(items)), key=lambda i: (-sc[i], i))
        return [dict(items[i], relevance=sc[i]) for i in order]
    except Exception:
        return items


def local_recall(query, engagement, k=5):
    """When the Library finds nothing for the question: the engagement's own sources, chunked here and ranked by term
    overlap. Each passage keeps its pointer when this engagement has one for it."""
    if not engagement:
        return []
    chunks = []
    for s in all_sources(engagement):
        with _LOCK:
            entry = _map(engagement).get(s["id"]) or {}
        cached = entry.get("chunks") if entry.get("sha256") == _sha(s.get("text") or "") else None
        if cached:
            chunks += [{"source_id": s["id"], "title": s.get("title") or s["id"], "pointer": c["pointer"], "text": c["text"]} for c in cached]
        else:
            chunks += _local_chunks(s)
    top = _rank(chunks, query)[:k]
    return [{"pointer": c.get("pointer") or f"local:{c['source_id']}", "title": c.get("title") or c["source_id"],
             "excerpt": c["text"][:900], "via": "this engagement's sources (nothing in the Library matched)"} for c in top]


def recall(query, engagement="", k=5, call=None):
    """Passages from the whole second brain (uplift plan WS-3 step 4): the Library, searched by words and meaning on
    this machine and reranked by the fast model; when it has nothing, the engagement's own sources answer, and each
    passage says so."""
    q = (query or "").strip()
    if not q:
        return []
    # (26 Nov) The Library holds the old second brain and every source collected here, cut into passages and searched by
    # words and meaning on this machine in well under a second.
    try:
        from . import librarysearch
        lib = librarysearch.recall(q, k, call=call)
        if lib:
            return lib
    except Exception:
        pass
    # (3 Dec, owner: IA Next Local is self-contained) HiC's wiki is no longer asked: the Library holds its copy
    return local_recall(q, engagement, k)


def coverage(eid):
    """How much of the engagement the second brain holds (uplift plan WS-3 step 3): sources, pages filed in the
    Library, passages kept here, and filed pages whose passages still wait for a vector (findable by words, not yet by
    meaning; the Library's idle embedding pass gives them one, libraryview.backfill)."""
    m = _map(eid)
    srcs = all_sources(eid)
    archived = [m[s["id"]] for s in srcs if (m.get(s["id"]) or {}).get("wiki_path")]
    pages = list({str(e["wiki_path"])[4:] for e in archived if str(e["wiki_path"]).startswith("lib/")})
    waiting = 0
    if pages:
        try:
            from . import librarysearch
            c = librarysearch.ensure_schema()
            marks = ",".join("?" * len(pages))
            waiting = c.execute(
                "SELECT COUNT(DISTINCT c.evidence_id) AS n FROM library_chunks c LEFT JOIN library_meta l ON l.evidence_id = c.evidence_id "
                f"WHERE c.vec IS NULL AND (c.evidence_id IN ({marks}) OR l.wiki_path IN ({marks}))", pages + pages).fetchone()["n"]
        except Exception:
            waiting = 0
    return {"sources": len(srcs), "archived": len(archived),
            "chunks": sum(len(e.get("chunks") or []) for e in archived),
            "waiting_for_embedder": int(waiting)}


def as_prompt(chunks, esc=lambda s: s):
    """Sources for a builder prompt: each source with its chunks, the manifest pointer on each chunk."""
    by, order = {}, []
    for c in chunks:
        if c["source_id"] not in by:
            by[c["source_id"]] = []
            order.append(c["source_id"])
        by[c["source_id"]].append(c)
    parts = []
    for sid in order:
        title = esc(by[sid][0]["title"])
        lines = []
        for c in by[sid]:
            attr = ' pointer="' + c["pointer"] + '"' if c["pointer"] else ""
            lines.append("<chunk" + attr + ">\n" + c["text"] + "\n</chunk>")
        parts.append('<source id="' + sid + '" title="' + title + '">\n' + "\n".join(lines) + "\n</source>")
    return "\n\n".join(parts)


REUSE_MAX_PAGES = 4
REUSE_MIN_SCORE = 0.45


def reuse(eid, goal, known_urls=(), max_pages=REUSE_MAX_PAGES, min_score=REUSE_MIN_SCORE, window=None):
    """Phase 2 of the Unified Vision (collect from the cached second brain, not only fresh searches): pages the Library
    already holds that answer this goal (librarysearch.reuse_pages: collected articles only, never model-written pages,
    inside the run's period). Returns [{"title", "url", "text", "publisher", "date", "wiki_path", "chunks": [(pointer,
    text)], "score", "why"}], best first; [] when nothing clears the bar. Reuse is a bonus: collection carries on
    without it."""
    q = (goal or "").strip()
    if not q:
        return []
    try:
        from . import librarysearch
        local = librarysearch.reuse_pages(q, known_urls=known_urls, max_pages=max_pages, window=window)
    except Exception as e:
        store.event("second_brain_reuse_skipped", {"error": str(e)[:200]}, eid or None)
        return []
    for pg in local:
        store.event("second_brain_reused", {"url": pg["url"], "score": pg["score"], "via": "library"}, eid or None)
    return local


def adopt(eid, src, wiki_path, chunks):
    """Record a source whose page is already in the Library (a reused page, or one filed while collecting it), so
    material() reads its passages without filing it again."""
    with _LOCK:
        m = _map(eid)
        m[src["id"]] = {"wiki_path": wiki_path, "sha256": _sha(src.get("text") or ""), "title": src.get("title") or "",
                        "chunks": [{"pointer": p, "text": t} for p, t in chunks] if chunks else None}
        if not m[src["id"]]["chunks"]:
            m[src["id"]].pop("chunks")
        _save_map(eid, m)


def file_locally(eid, sources):
    """(Speed, owner's choice 27 Nov) File a run's new sources in IA Next Local's own Library instead of waiting for HiC:
    each page is cut into passages on this machine (chunking.py, seconds for a whole run) and adopted with "lib/" pointers,
    so the Analyst reads exact passages and every citation opens its passage. Their vectors follow on the Library's own
    embedding pass. Returns {source_id: "lib/<evidence id>" or ""}."""
    from . import librarysearch
    out = {}
    c = store.conn()
    for s in sources:
        try:
            if len(s.get("text") or "") < 40:
                out[s["id"]] = ""
                continue
            q = "SELECT id FROM evidence WHERE engagement_id = ? AND source_id = ? ORDER BY added DESC LIMIT 1"
            row = c.execute(q, (eid, s["id"])).fetchone()
            if not row:                          # a source never indexed (a Reddit post read in this run): index it now
                store.add_evidence(eid, s["id"], s.get("url") or "", s.get("title") or s["id"], s.get("text") or "")
                row = c.execute(q, (eid, s["id"])).fetchone()
            if not row:
                out[s["id"]] = ""
                continue
            librarysearch.index_page(row["id"], s.get("title") or s["id"], s.get("text") or "")
            chunks = librarysearch.page_chunks(row["id"])
            if not chunks:
                out[s["id"]] = ""
                continue
            path = chunks[0][0].split("#")[0]
            adopt(eid, s, path, chunks)
            out[s["id"]] = path
        except Exception as e:                  # material() falls back to plain local chunks for this one
            store.event("library_file_skipped", {"source": s.get("id"), "error": str(e)[:200]}, eid)
            out[s["id"]] = ""
    return out


def unfile(eid, source_ids, since=0.0):
    """Take pages out of an engagement's Library that a run filed early and then dropped as off its subject (29 Nov: a
    scheduled PP405 run left 14 off-topic pages, prostate screening and GLP-1 warnings among them, in the engagement's
    Library, where later chat could quote them). Only rows this run added (added >= `since`) are removed: the evidence
    row, its passages, its Library card and its pointer. Returns how many pages left."""
    from . import librarysearch
    ids = [str(x) for x in source_ids or [] if str(x)]
    if not ids:
        return 0
    c = librarysearch.ensure_schema()
    gone, removed = 0, set()
    with store._LOCK:
        for sid in ids:
            rows = c.execute("SELECT id FROM evidence WHERE engagement_id = ? AND source_id = ? AND added >= ?",
                             (eid, sid, float(since or 0))).fetchall()
            for r in rows:
                for table, col in (("library_chunks", "evidence_id"), ("library_meta", "evidence_id"), ("evidence_extra", "id")):
                    c.execute(f"DELETE FROM {table} WHERE {col} = ?", (r["id"],))
                c.execute("DELETE FROM evidence WHERE id = ?", (r["id"],))
                gone += 1
                removed.add(sid)
    with _LOCK:
        m = _map(eid)
        changed = False
        for sid in removed:                       # only the pages removed here lose their pointer
            e = m.get(sid)
            if e and str(e.get("wiki_path") or "").startswith("lib/") and not e.get("hic_path"):
                m.pop(sid, None)
                changed = True
        if changed:
            _save_map(eid, m)
    if gone:
        store.event("library_unfiled", {"pages": gone, "why": "dropped as off the subject after early filing", "sources": ids[:20]}, eid)
    return gone


def archive_all(eid, sources, workers=3):
    """File every collected source in the Library now (Unified Vision phase 2: knowledge compounds across runs). Returns
    {source_id: page pointer or ""}; a source the Library cannot take is left for the next build, whose evidence report
    says which path served it."""
    from concurrent.futures import ThreadPoolExecutor
    def one(s):
        try:
            return s["id"], archive(eid, s)
        except Exception as e:                  # left for the next build, whose evidence report names the path used
            store.event("second_brain_archive_skipped", {"source": s.get("id"), "error": str(e)[:200]}, eid)
            return s["id"], ""
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        return dict(ex.map(one, sources))


def known(eid, src):
    """True when this exact text of the source is already filed (in the Library, or adopted from it)."""
    with _LOCK:
        entry = _map(eid).get(src.get("id")) or {}
    return bool(entry.get("wiki_path")) and entry.get("sha256") == _sha(src.get("text") or "")


# ---- the Sources panel: every source with its guide, and the passage behind a citation (plan Part 6 N1, C1, C2) ----
GUIDES_REL = "results/source_guides.json"


def _read_json(eid, rel, default):
    try:
        with open(store.safe_path(eid, rel), encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, ValueError, PermissionError):
        return default


def _write_json(eid, rel, data):
    import os
    p = store.safe_path(eid, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, p)


def all_sources(eid):
    """Every source the engagement holds, uploads first, as stored: [{id, title, url, text, ...}]."""
    from . import transcripts
    out, seen = [], set()
    for s in transcripts.uploaded_sources(eid):
        if s.get("id") and s["id"] not in seen:
            seen.add(s["id"])
            out.append(dict(s, origin="upload"))
    for s in _read_json(eid, "results/sources.json", {}).get("sources") or []:
        if s.get("id") and s["id"] not in seen:
            seen.add(s["id"])
            origin = ("reused" if s.get("reused") else "named" if s.get("requested") else "pack" if s.get("pack")
                      else "library" if s.get("library") else "upload" if not s.get("url") else "web")
            out.append(dict(s, origin=origin))
    return out


def guide(eid, sid, force=False):
    """The source guide (summary, key topics, suggested questions) for one source, written by the fast local model from
    the source's text (localhic._guide) and kept here: {"status": "ready"|"failed", ...}. The source is filed in the
    Library first when it is not there yet."""
    src = next((s for s in all_sources(eid) if s["id"] == sid), None)
    if not src:
        raise ValueError(f"no source {sid} in this engagement")
    with _LOCK:
        guides = _read_json(eid, GUIDES_REL, {})
        guides[sid] = {"status": "reading"}
        _write_json(eid, GUIDES_REL, guides)
    try:
        path = archive(eid, src)
        if not path:
            raise hic.HicUnavailable("this source is too short to guide")
        body = {"wikiPath": path, "force": bool(force), "text": str(src.get("text") or "")[:14000]}
        got = hic._call("POST", "/api/sources/guide", 120, json=body)
        if not got.get("ok"):
            raise hic.HicUnavailable(str(got.get("error") or "no guide")[:200])
        entry = {"status": "ready", "summary": got.get("summary", ""), "key_topics": got.get("keyTopics") or [],
                 "questions": got.get("suggestedQuestions") or [], "wiki_path": path}
    except Exception as e:
        entry = {"status": "failed", "error": str(e)[:200]}
    with _LOCK:
        guides = _read_json(eid, GUIDES_REL, {})
        guides[sid] = entry
        _write_json(eid, GUIDES_REL, guides)
    return entry


def guide_later(eid, sid):
    threading.Thread(target=lambda: guide(eid, sid), daemon=True, name=f"guide-{sid}").start()


def _readable_title(s):
    """A page stored under its bare domain ("huntnewsnu.com") gets a title from its address, so seven rows from one
    publication can be told apart: "huntnewsnu.com: Students weigh AI tools in class"."""
    title, url = str(s.get("title") or "").strip(), str(s.get("url") or "")
    host = urllib.parse.urlparse(url).netloc.lower().removeprefix("www.") if url else ""
    if not host or title.lower().removeprefix("www.") not in (host, "", str(s.get("publisher") or "").lower()):
        return title or s.get("id", "")
    slug = [p for p in urllib.parse.urlparse(url).path.split("/") if p and not p.isdigit()]
    words = urllib.parse.unquote(slug[-1]).rsplit(".", 1)[0].replace("-", " ").replace("_", " ").strip() if slug else ""
    return f"{host}: {words[:1].upper() + words[1:]}" if len(words) > 3 else (title or host)


def _social_row(eid):
    """The engagement's Reddit listening as one row: its posts are quoted by every deck and report here, but they are
    a collection, not single sources to switch on and off."""
    got = _read_json(eid, "results/social_sources.json", {}) or {}
    posts = got.get("sources") or []
    if not posts:
        return None
    subs = ", ".join(f"r/{x}" for x in got.get("subreddits") or []) or "Reddit"
    window = " to ".join(x for x in (got.get("start"), got.get("end")) if x)
    engine = got.get("engine") or ""
    page = ""
    if engine == "social-research":
        page = (_read_json(eid, "results/social.json", {}).get("engine") or {}).get("page") or ""
    summary = ("Themes and sentiment from Social Research." if engine == "social-research"
               else "Themes from IA Next's analyst.") + " Decks and reports here quote these posts."
    return {"id": "REDDIT", "title": f"Reddit listening: {subs}", "url": page, "origin": "reddit", "publisher": subs,
            "date": window, "chars": 0, "in_second_brain": False, "group": True, "count": len(posts),
            "guide": {"status": "group", "summary": summary}}


def source_media(s):
    """The pictures a source carries, for the Sources panel (28 Nov, owner): a Reddit post's images and video, a YouTube
    video's thumbnail, a page's own picture. [{"type", "url", "thumb"}], at most four."""
    out = [m for m in (s.get("media") or []) if isinstance(m, dict) and str(m.get("url") or "").startswith("https://")]
    if not out:
        from . import youtube
        vid = youtube.video_id(s.get("url") or "")
        if vid:
            out = [{"type": "video", "url": youtube.watch_url(vid), "thumb": youtube.thumb(vid)}]
        elif str(s.get("image") or "").startswith("https://"):
            out = [{"type": "image", "url": s["image"], "thumb": s["image"]}]
    return out[:4]


def overview(eid):
    """The Sources panel: [{id, title, url, origin, publisher, date, chars, in_second_brain, guide, same_as}] in source
    order, then the engagement's Reddit listening as one grouped row."""
    guides = _read_json(eid, GUIDES_REL, {})
    m = _map(eid)
    out, by_url = [], {}
    for s in all_sources(eid):
        entry = m.get(s["id"]) or {}
        url = (s.get("url") or "").split("#")[0].rstrip("/")
        same = by_url.get(url) if url else None
        if url and not same:
            by_url[url] = s["id"]
        out.append({"id": s["id"], "title": _readable_title(s), "url": s.get("url") or "", "origin": s["origin"],
                    "publisher": s.get("publisher") or "", "date": s.get("date") or "", "chars": len(s.get("text") or ""),
                    "in_second_brain": bool(entry.get("wiki_path")), "guide": guides.get(s["id"]) or {"status": "none"},
                    "same_as": same or "", "media": source_media(s)})
    row = _social_row(eid)
    return out + ([row] if row else [])


def passage(eid, pointer="", source_id=""):
    """The passage behind a citation. With a pointer: that chunk's verbatim text, from the chunks kept here or from
    the Library (an old pointer into HiC's wiki, "articles/...#cN", is read from the Library's copy of that page). With
    only a source id: the source's details and the verified quotes taken from it, each with its pointer."""
    srcs = {s["id"]: s for s in all_sources(eid)}
    if pointer:
        m = _map(eid)
        for sid, entry in m.items():
            for c in entry.get("chunks") or []:
                if c.get("pointer") == pointer:
                    s = srcs.get(sid) or {}
                    return {"pointer": pointer, "text": c["text"], "source_id": sid, "title": s.get("title") or entry.get("title") or "",
                            "url": s.get("url") or "", "publisher": s.get("publisher") or "", "date": s.get("date") or ""}
        page = pointer.split("#")[0]
        sid = next((k for k, v in m.items() if v.get("wiki_path") == page), "")
        from . import librarysearch
        if pointer.startswith("lib/"):           # a passage of the Library (recall cites these): read it here
            got = librarysearch.passage(pointer)
            if got:
                s = srcs.get(sid) or {}
                return dict(got, source_id=sid, title=s.get("title") or got["title"])
        if not sid:
            raise ValueError("that passage does not belong to this engagement's sources")
        got = librarysearch.passage("lib/" + pointer) or {}      # an old HiC wiki pointer: the Library's copy
        if not got.get("text"):
            raise ValueError("that passage is no longer held on this machine")
        s = srcs.get(sid) or {}
        return {"pointer": pointer, "text": got["text"], "source_id": sid, "title": s.get("title") or got.get("title") or "",
                "url": s.get("url") or got.get("url") or "", "publisher": s.get("publisher") or got.get("publisher") or "",
                "date": s.get("date") or got.get("date") or ""}
    s = srcs.get(source_id)
    if not s:
        raise ValueError(f"no source {source_id} in this engagement")
    quotes = [{"quote": f.get("quote", ""), "claim": f.get("claim", ""), "pointer": f.get("pointer", "")}
              for f in _read_json(eid, "results/findings.json", {}).get("findings") or [] if f.get("source_id") == source_id]
    return {"source_id": source_id, "title": s.get("title") or source_id, "url": s.get("url") or "",
            "publisher": s.get("publisher") or "", "date": s.get("date") or "", "quotes": quotes,
            "excerpt": (s.get("text") or "")[:1200]}
