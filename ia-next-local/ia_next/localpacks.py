"""Data packs that live in IA Next Local itself (owner, 28 Nov 2026: a Men's Health pack "in exactly the same manner as
the other industry and AI data packs", and FinTech, which HiC folds into Financial Services with 55 sources).

HiC's 17 packs come from its registry (pack_registry.json is a read-only copy). A pack here is declared in
local_packs.json in the same shape (sources with a name, kind, address and packs; a pack's name, description and
subreddits) and answered at IA Next's HiC call layer, so every part of IA Next that reads packs works unchanged:

- GET /api/source-packs lists HiC's packs and these;
- GET /api/source-packs/<local pack> returns its source ids;
- GET /api/multi-search answers local sources on this machine (and sends the rest to HiC): an RSS or Atom feed is read
  and its items matching the question come first; a news-search template (Google News RSS) and a research API
  (ClinicalTrials.gov, Europe PMC, OpenAlex, GDELT, openFDA, PubMed) are asked with the question itself;
- static_url sources are crawled by packsources.py like HiC's, and the subreddits are searched by packsocial.py.

Everything read goes into the local pack index as usual, so dates, relevance and reading treat it as any pack item. No
key is needed for any source here, and no paid service is called.
"""
import json
import os
import re
import threading
import time
from urllib.parse import quote_plus, urlparse

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "local_packs.json")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
      "Accept": "application/rss+xml, application/atom+xml, application/json, text/xml, text/html;q=0.8, */*;q=0.5"}
TIMEOUT = 12
WORKERS = 8
FEED_CACHE_SECONDS = 1800             # a feed is fetched at most every half hour, whatever the questions
_CACHE, _FEEDS = {}, {}
_LOCK = threading.Lock()


def load():
    """{"packs": {id: {name, description, subreddits}}, "sources": {id: {...}}}; empty when the file is missing."""
    if "data" not in _CACHE:
        try:
            with open(PATH, encoding="utf-8") as fh:
                d = json.load(fh) or {}
        except (OSError, ValueError):
            d = {}
        d.setdefault("packs", {})
        d.setdefault("sources", {})
        _CACHE["data"] = d
    return _CACHE["data"]


def reset():
    _CACHE.clear()


def names():
    return {pid: p.get("name") or pid for pid, p in load()["packs"].items()}


def is_local(pid):
    return pid in load()["packs"]


def source_ids(pid):
    return [sid for sid, s in load()["sources"].items() if pid in (s.get("packs") or [])]


def sources():
    """The local sources in pack_registry.json's shape (for packsources.registry), each marked local."""
    return {sid: dict(s, local=True) for sid, s in load()["sources"].items()}


def subreddits():
    """{pack id: [{"name", "subscribers", "from"}]} for packsocial.py."""
    out = {}
    for pid, p in load()["packs"].items():
        out[pid] = [{"name": r.get("name"), "subscribers": r.get("subscribers") or 0, "from": "local pack",
                     "signal": "high", "rationale": r.get("rationale") or ""} for r in p.get("subreddits") or [] if r.get("name")]
    return out


def pack_listing():
    """The local packs as HiC's /api/source-packs lists its own."""
    out = []
    for pid, p in load()["packs"].items():
        out.append({"id": pid, "name": p.get("name") or pid, "kind": "industry", "industries": p.get("industries") or [],
                    "description": p.get("description") or "", "sourceCount": len(source_ids(pid)), "local": True})
    return out


# ---- the HiC call layer -----------------------------------------------------------------------------------------------
def intercept(method, path, timeout, kw, forward):
    """The local answer for a pack route, or None to let the call go to HiC unchanged."""
    if method != "GET" or not load()["packs"]:
        return None
    if path == "/api/source-packs":
        try:
            got = forward(method, path, timeout, **kw) or {}
        except Exception:
            got = {"packs": []}                    # HiC down: the local packs are still listed and searchable
        have = {p.get("id") for p in got.get("packs") or []}
        return dict(got, packs=list(got.get("packs") or []) + [p for p in pack_listing() if p["id"] not in have])
    if path.startswith("/api/source-packs/"):
        pid = path.rsplit("/", 1)[1]
        if is_local(pid):
            return {"id": pid, "sourceIds": source_ids(pid)}
        return None
    if path == "/api/multi-search":
        params = dict(kw.get("params") or {})
        ids = [s for s in str(params.get("sources") or "").split(",") if s]
        mine = [s for s in ids if s in load()["sources"]]
        if not mine:
            return None
        q = str(params.get("q") or "")
        limit = int(params.get("limit") or 3)
        local = search_sources(mine, q, limit)
        theirs = [s for s in ids if s not in load()["sources"]]
        hic_results = {}
        if theirs:
            try:
                out = forward(method, path, timeout, **dict(kw, params=dict(params, sources=",".join(theirs)))) or {}
                for sid, res in zip(theirs, out.get("results") or []):
                    hic_results[sid] = res
            except Exception:
                pass                               # HiC's half failed: the local half still answers
        return {"results": [local.get(s) or hic_results.get(s) or {"source": s, "items": []} for s in ids], "local": len(mine)}
    return None


# ---- reading one local source -----------------------------------------------------------------------------------------
def _get(url):
    import httpx
    try:
        r = httpx.get(url, headers=UA, timeout=TIMEOUT, follow_redirects=True)
        return r.status_code, r.content, r.headers.get("content-type", "")
    except Exception:
        return 0, b"", ""


def _words(q):
    return [w for w in re.findall(r"[a-z0-9][a-z0-9\-]{2,}", str(q or "").lower())
            if w not in {"the", "and", "for", "with", "from", "that", "this", "what", "how", "are", "new", "last", "days"}]


def _rank(items, q, limit, triggers=()):
    """Items carrying more of the question's words first, then the newest; a feed's items are its own topic, so an
    item with none of the words still counts when the feed has nothing better (the caller's relevance check decides).
    An item that names one of its pack's trigger terms ("FDA approval", "Phase 3"...) is flagged and counts double for
    each (the instructions file's ingestion notes: "keyword triggers to auto-flag high-relevance content")."""
    words = set(_words(q))

    def score(it):
        text = f"{it.get('title', '')} {it.get('content', '')}".lower()
        hits = [t for t in triggers if t in text]
        if hits:
            it["flags"] = hits[:5]
        return (sum(1 for w in words if w in text) + 2 * len(hits), it.get("date") or "")
    return sorted(dedupe(items), key=score, reverse=True)[:limit]


def dedupe(items):
    """One item per (publisher domain, canonical title): the instructions file's de-dupe key, since a feed can carry
    the same story under several addresses (tracking parameters, syndication paths)."""
    seen, out = set(), []
    for it in items:
        host = urlparse(str(it.get("url") or "")).netloc.lower()
        host = host[4:] if host.startswith("www.") else host
        key = (host, re.sub(r"[^a-z0-9]+", " ", str(it.get("title") or "").lower()).strip())
        if key[1] and key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def triggers_for(sid):
    """The trigger terms of the packs a local source belongs to (local_packs.json, per pack), lower-cased."""
    s = load()["sources"].get(sid) or {}
    return [t.lower() for p in s.get("packs") or [] for t in (load()["packs"].get(p) or {}).get("triggers") or []]


def _feed(url):
    """A feed's items, read at most every FEED_CACHE_SECONDS."""
    with _LOCK:
        hit = _FEEDS.get(url)
    if hit and time.time() - hit[0] < FEED_CACHE_SECONDS:
        return hit[1]
    status, body, _ = _get(url)
    items = []
    if status == 200 and body:
        from . import packsources
        items = packsources.feed_items(body, url)
    with _LOCK:
        _FEEDS[url] = (time.time(), items)
        if len(_FEEDS) > 2000:
            _FEEDS.pop(next(iter(_FEEDS)))
    return items


def _template(url, q):
    words = " ".join(_words(q)[:8]) or str(q or "")[:80]
    return url.replace("{q}", quote_plus(words))


# (owner, 28 Nov: "use legitimate routes") GDELT asks for one request every 5 seconds and answered 429 even to a single
# request: its calls are spaced on this machine, cached, and paused after a 429 instead of retried.
GDELT_SPACING, GDELT_PAUSE, GDELT_MAX_WAIT = 6.0, 900, 20.0
_GDELT = {"next": 0.0, "pause_until": 0.0, "cache": {}}
_GDELT_LOCK = threading.Lock()


def _gdelt_turn():
    """True when a GDELT call may go now (after waiting its turn); False while paused after a 429, or when the queue is
    longer than GDELT_MAX_WAIT (the run goes on without it rather than wait)."""
    with _GDELT_LOCK:
        now = time.time()
        if now < _GDELT["pause_until"]:
            return False
        wait = max(0.0, _GDELT["next"] - now)
        if wait > GDELT_MAX_WAIT:
            return False
        _GDELT["next"] = max(now, _GDELT["next"]) + GDELT_SPACING
    time.sleep(wait)
    return True


def _gdelt_items(url, q):
    from . import currency
    target = _template(url, q)
    with _GDELT_LOCK:
        hit = _GDELT["cache"].get(target)
    if hit and time.time() - hit[0] < FEED_CACHE_SECONDS:
        return hit[1]
    if not _gdelt_turn():
        return []
    status, body, _ = _get(target)
    if status == 429:
        with _GDELT_LOCK:
            _GDELT["pause_until"] = time.time() + GDELT_PAUSE
        return []
    try:
        arts = json.loads(body.decode("utf-8", "replace")).get("articles") or [] if status == 200 and body else []
    except ValueError:
        arts = []
    out = []
    for a in arts:
        seen = str(a.get("seendate") or "")
        day = f"{seen[:4]}-{seen[4:6]}-{seen[6:8]}" if len(seen) >= 8 and seen[:8].isdigit() else ""
        if str(a.get("url") or "").startswith("http") and a.get("title"):
            out.append({"title": a["title"], "url": a["url"], "date": currency.parse_date(day) or "", "content": "",
                        "publisher": str(a.get("domain") or "")})
    with _GDELT_LOCK:
        _GDELT["cache"][target] = (time.time(), out)
    return out


def _site_items(s, q):
    """A "news_sites" source: its sites' recent stories for the question from Google News's public RSS, several sites per
    query (owner, 28 Nov: these publishers refuse this machine; no spoofed headers, no getting around blocks). Each item
    keeps the outlet Google News names; items from other sites are left out."""
    sites = [x for x in s.get("sites") or [] if x.get("host")]
    if not sites:
        return []
    query = "(" + " OR ".join(f"site:{x['host']}" for x in sites) + ")"
    url = _template(s.get("url") or "", q).replace("{sites}", quote_plus(query))
    names = {x["host"]: x.get("name") or x["host"] for x in sites}
    out = []
    for it in _feed(url):
        host = (urlparse(it.get("outlet_url") or "").hostname or "").lower().removeprefix("www.")
        mine = next((h for h in names if host == h or host.endswith("." + h)), None) if host else None
        if host and not mine:
            continue
        out.append(dict(it, publisher=it.get("outlet") or names.get(mine) or s.get("name") or ""))
    return out


def _api_items(url, q):
    """Items from a research API asked with the question: ClinicalTrials.gov v2, Europe PMC, OpenAlex, GDELT, openFDA,
    PubMed E-utilities (esearch then esummary), or any JSON list of objects with a title and a link."""
    from . import currency
    if "gdeltproject.org" in urlparse(url).netloc.lower():
        return _gdelt_items(url, q)
    status, body, ctype = _get(_template(url, q))
    if status != 200 or not body:
        return []
    host = urlparse(url).netloc.lower()
    text = body.decode("utf-8", "replace")
    if "eutils.ncbi.nlm.nih.gov" in host:
        ids = re.findall(r"<Id>(\d+)</Id>", text)[:10]
        if not ids:                                # (28 Nov) the verified source asks for JSON: retmode=json
            try:
                ids = [str(i) for i in ((json.loads(text).get("esearchresult") or {}).get("idlist") or [])][:10]
            except ValueError:
                ids = []
        if not ids:
            return []
        s2, b2, _ = _get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&retmode=json&id=" + ",".join(ids))
        try:
            res = json.loads(b2.decode("utf-8")).get("result") or {}
        except ValueError:
            return []
        return [{"title": res[i].get("title") or "", "url": f"https://pubmed.ncbi.nlm.nih.gov/{i}/",
                 "date": currency.parse_date(res[i].get("sortpubdate") or res[i].get("pubdate") or "") or "",
                 "content": f"{res[i].get('fulljournalname') or res[i].get('source') or ''}. "
                            + ", ".join(a.get("name", "") for a in (res[i].get("authors") or [])[:4])}
                for i in ids if isinstance(res.get(i), dict)]
    if text.lstrip()[:1] == "<":                   # an Atom or RSS answer (arXiv's API): read as a feed
        from . import packsources
        return packsources.feed_items(body, url)
    try:
        d = json.loads(text)
    except ValueError:
        return []
    out = []
    if "crossref.org" in host:
        for r in ((d.get("message") or {}).get("items") or []):
            parts = ((r.get("published") or r.get("issued") or {}).get("date-parts") or [[]])[0]
            when = "-".join(f"{int(x):02d}" if i else str(x) for i, x in enumerate(parts[:3])) if parts else ""
            out.append({"title": " ".join(r.get("title") or []), "url": r.get("URL") or (f"https://doi.org/{r['DOI']}" if r.get("DOI") else ""),
                        "date": currency.parse_date(when) or "",
                        "content": f"{' '.join(r.get('container-title') or [])}. {re.sub(r'<[^>]+>', ' ', r.get('abstract') or '')}"[:3000]})
        return [x for x in out if str(x.get("url") or "").startswith("http")]
    if "federalregister.gov" in host:
        for r in d.get("results") or []:
            out.append({"title": r.get("title") or "", "url": r.get("html_url") or "", "date": currency.parse_date(r.get("publication_date") or "") or "",
                        "content": f"{', '.join(a.get('name', '') for a in r.get('agencies') or [] if isinstance(a, dict))}. {r.get('abstract') or ''}"[:3000]})
        return [x for x in out if str(x.get("url") or "").startswith("http")]
    if "efts.sec.gov" in host:
        for h in ((d.get("hits") or {}).get("hits") or []):
            s, hid = h.get("_source") or {}, str(h.get("_id") or "")
            adsh, _, fname = hid.partition(":")
            cik = (s.get("ciks") or [""])[0]
            if not (adsh and fname and cik):
                continue
            out.append({"title": f"{(s.get('display_names') or [''])[0]}: {s.get('form') or 'filing'} ({s.get('file_date') or ''})".strip(),
                        "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{adsh.replace('-', '')}/{fname}",
                        "date": currency.parse_date(s.get("file_date") or "") or "", "content": s.get("file_description") or s.get("form") or ""})
        return out
    if "clinicaltrials.gov" in host:
        for st in d.get("studies") or []:
            p = st.get("protocolSection") or {}
            idm, stat, desc = p.get("identificationModule") or {}, p.get("statusModule") or {}, p.get("descriptionModule") or {}
            nct = idm.get("nctId") or ""
            if nct:
                out.append({"title": f"{idm.get('briefTitle') or nct} ({stat.get('overallStatus', '').replace('_', ' ').lower()})",
                            "url": f"https://clinicaltrials.gov/study/{nct}",
                            "date": currency.parse_date(((stat.get("lastUpdatePostDateStruct") or {}).get("date")) or "") or "",
                            "content": (desc.get("briefSummary") or "")[:3000]})
    elif "europepmc" in host or "europepmc" in url:          # served from www.ebi.ac.uk/europepmc
        for r in ((d.get("resultList") or {}).get("result") or []):
            link = (f"https://doi.org/{r['doi']}" if r.get("doi") else
                    f"https://europepmc.org/article/{r.get('source', 'MED')}/{r.get('id', '')}")
            out.append({"title": r.get("title") or "", "url": link, "date": currency.parse_date(r.get("firstPublicationDate") or "") or "",
                        "content": f"{r.get('journalTitle') or ''}. {r.get('authorString') or ''}. {r.get('abstractText') or ''}"[:3000]})
    elif "openalex.org" in host:
        for r in d.get("results") or []:
            link = r.get("doi") or r.get("id") or ""
            out.append({"title": r.get("display_name") or r.get("title") or "", "url": link,
                        "date": currency.parse_date(r.get("publication_date") or "") or "",
                        "content": f"{((r.get('primary_location') or {}).get('source') or {}).get('display_name') or ''}. Cited {r.get('cited_by_count', 0)} times."})
    elif "gdeltproject.org" in host:
        for a in d.get("articles") or []:
            out.append({"title": a.get("title") or "", "url": a.get("url") or "", "content": a.get("domain") or "",
                        "date": currency.parse_date((a.get("seendate") or "")[:8]) or ""})
    elif "api.fda.gov" in host:
        for r in d.get("results") or []:
            k = r.get("k_number") or r.get("pma_number") or ""
            drugs = [x.get("medicinalproduct") for x in ((r.get("patient") or {}).get("drug") or []) if isinstance(x, dict) and x.get("medicinalproduct")]
            name = (r.get("device_name") or r.get("trade_name") or ((r.get("openfda") or {}).get("brand_name") or [""])[0]
                    or str(r.get("product_description") or "")[:120] or (f"Adverse event report: {', '.join(drugs[:3])}" if drugs else ""))
            when = r.get("decision_date") or r.get("effective_time") or r.get("report_date") or r.get("receivedate") or ""
            set_id = r.get("set_id") or ""
            url_ = (f"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID={k}" if k else
                    f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}" if set_id else "https://open.fda.gov/")
            if not name:
                continue
            when = str(when)
            when = when[:10] if "-" in when else (f"{when[:4]}-{when[4:6]}-{when[6:8]}" if len(when) >= 8 and when[:8].isdigit() else when)
            out.append({"title": f"{name} {('(' + k + ')') if k else ''}".strip(), "url": url_,
                        "date": currency.parse_date(when) or "",
                        "content": f"{r.get('applicant') or r.get('recalling_firm') or ''}. {r.get('decision_description') or r.get('reason_for_recall') or r.get('statement_or_summary') or ''}"[:2000]})
    else:
        rows = d if isinstance(d, list) else next((v for v in d.values() if isinstance(v, list)), []) if isinstance(d, dict) else []
        for r in rows:
            link = (r.get("url") or r.get("link") or r.get("html_url")) if isinstance(r, dict) else ""
            if isinstance(r, dict) and link and r.get("title"):
                out.append({"title": r["title"], "url": link, "content": str(r.get("summary") or r.get("abstract") or "")[:2000],
                            "date": currency.parse_date(str(r.get("date") or r.get("published") or r.get("created_at")
                                                            or r.get("publication_date") or "")) or ""})
    return [x for x in out if str(x.get("url") or "").startswith("http")]


def read_source(sid, q, limit=3):
    """One local source's items for a question, in multi-search's shape."""
    s = load()["sources"].get(sid) or {}
    kind, url = s.get("kind") or "", s.get("url") or ""
    items = []
    trig = triggers_for(sid)
    try:
        if kind == "rss":
            items = _rank(_feed(url), q, limit, trig)
        elif kind == "news_query":
            items = _rank(_feed(_template(url, q)), q, limit, trig)
        elif kind == "api":
            items = _rank(_api_items(url, q), q, limit, trig)
        elif kind == "news_sites":               # several sites per query: more items than one feed's share
            items = _rank(_site_items(s, q), q, limit * max(1, len(s.get("sites") or []) // 2), trig)
    except Exception:
        items = []
    return {"source": s.get("name") or sid, "items": items, "credibilityTier": int(s.get("tier") or 2), "local": True}


def search_sources(ids, q, limit=3):
    """{source id: result} for local sources, read side by side, with stories two independent outlets carry marked
    (corroborate)."""
    from concurrent.futures import ThreadPoolExecutor
    readable = [s for s in ids if (load()["sources"].get(s) or {}).get("kind") in ("rss", "news_query", "api", "news_sites")]
    out = {}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for sid, res in zip(readable, ex.map(lambda s: read_source(s, q, limit), readable)):
            out[sid] = res
    corroborate(out)
    return out


def _day(d):
    import datetime as _dt
    try:
        return _dt.date.fromisoformat(str(d or "")[:10])
    except ValueError:
        return None


def corroborate(results, share=0.4, days=1):
    """Breakthrough detection from the instructions file: "anything that appears in 2+ independent feeds within 24
    hours is almost certainly a real event worth surfacing". An item whose title shares at least 40% of the two titles'
    words with an item from another publisher's domain, dated within a day of it (or either undated), gets "corroborated_by" (the
    other publishers) and the flag "corroborated", and moves to the front of its source's items."""
    rows = []
    for sid, res in results.items():
        for it in res.get("items") or []:
            host = urlparse(str(it.get("url") or "")).netloc.lower()
            host = host[4:] if host.startswith("www.") else host
            words = {w for w in re.findall(r"[a-z0-9]{4,}", str(it.get("title") or "").lower())}
            rows.append((it, host, words, _day(it.get("date")), res.get("source") or sid))
    for i, (a, ha, wa, da, pa) in enumerate(rows):
        for b, hb, wb, db, pb in rows[i + 1:]:
            if len(wa) < 3 or len(wb) < 3 or ha == hb:          # a short title matches too much to count
                continue
            if da and db and abs((da - db).days) > days:
                continue
            # shared words over both titles' words (28 Nov, live: measured against the shorter title, two different
            # Black Friday sale headlines matched on "black friday sale")
            if len(wa & wb) / len(wa | wb) >= share:
                for it, other in ((a, pb), (b, pa)):
                    it.setdefault("corroborated_by", [])
                    if other not in it["corroborated_by"]:
                        it["corroborated_by"].append(other)
                    flags = it.setdefault("flags", [])
                    if "corroborated" not in flags:
                        flags.insert(0, "corroborated")
    for res in results.values():
        res["items"] = sorted(res.get("items") or [], key=lambda it: 0 if it.get("corroborated_by") else 1)
    return results
