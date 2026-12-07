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


REGISTRY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pack_registry.json")
# GDELT's document search, for HiC's GDELT source (its definition names no address)
GDELT_DOC = "https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=artlist&format=json&maxrecords=25&sort=datedesc"


def registry():
    """HiC's 17 packs and their sources, copied into IA Next Local (pack_registry.json, IA Next Local's
    own copy since 5 Dec 2026): {"packs": {id: {name, kind, industries, description}}, "sources": {id: {...}}}.
    (3 Dec, owner: IA Next Local never needs HiC's containers; HiC restarting once made 17 packs vanish from the panel.)"""
    if "reg" not in _CACHE:
        try:
            with open(REGISTRY, encoding="utf-8") as fh:
                d = json.load(fh) or {}
        except (OSError, ValueError):
            d = {}
        d.setdefault("packs", {})
        d.setdefault("sources", {})
        _CACHE["reg"] = d
    return _CACHE["reg"]


def all_packs():
    """{id: pack} for HiC's packs and the local ones."""
    return dict(registry()["packs"], **{pid: dict(p, local=True) for pid, p in load()["packs"].items()})


def all_sources():
    """{id: source} for every source of every pack (and HiC's few sources outside every pack)."""
    return dict(registry()["sources"], **sources())


def source_ids(pid):
    return [sid for sid, s in all_sources().items() if pid in (s.get("packs") or [])]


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
    """Every pack as HiC's /api/source-packs listed them (industry packs first, then themes, each by name), with the
    number of sources IA Next searches for it."""
    count = {}
    for s in all_sources().values():
        for pid in s.get("packs") or []:
            count[pid] = count.get(pid, 0) + 1
    out = [{"id": pid, "name": p.get("name") or pid, "kind": p.get("kind") or "industry", "industries": p.get("industries") or [],
            "description": p.get("description") or "", "sourceCount": count.get(pid, 0), **({"local": True} if p.get("local") else {})}
           for pid, p in all_packs().items()]
    return sorted(out, key=lambda p: (p["kind"] != "industry", p["name"]))


# ---- the HiC call layer -----------------------------------------------------------------------------------------------
def intercept(method, path, timeout, kw, forward):
    """The answer for every pack route, made on this machine (3 Dec, owner: IA Next Local is self-contained; nothing
    here goes to HiC). None for any other route."""
    if method != "GET":
        return None
    if path == "/api/source-packs":
        return {"packs": pack_listing(), "totalSources": len(all_sources())}
    if path.startswith("/api/source-packs/"):
        pid = path.rsplit("/", 1)[1]
        p = all_packs().get(pid)
        ids = source_ids(pid) if p else []
        return {"id": pid, "name": (p or {}).get("name") or pid, "sourceIds": ids, "sourceCount": len(ids)}
    if path == "/api/sources":
        cats = {}
        for sid, s in all_sources().items():
            cats.setdefault(s.get("category") or "Other", {"sources": []})["sources"].append(
                {"id": sid, "name": s.get("name") or sid, "type": s.get("type") or s.get("kind") or "", "packs": s.get("packs") or []})
        return {"categories": cats, "total": len(all_sources())}
    if path == "/api/multi-search":
        params = dict(kw.get("params") or {})
        ids = [s for s in str(params.get("sources") or "").split(",") if s]
        found = search_sources(ids, str(params.get("q") or ""), int(params.get("limit") or 3))
        every = all_sources()
        return {"results": [found.get(s) or {"source": (every.get(s) or {}).get("name") or s, "items": []} for s in ids],
                "local": len(ids)}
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


# ---- HiC's own connector kinds, read here (3 Dec; HiC's method in its multi-search, on this machine) ------------------
_KNOWN_API = ("openalex.org", "crossref.org", "europepmc", "ebi.ac.uk", "clinicaltrials.gov", "api.fda.gov",
              "federalregister.gov", "efts.sec.gov", "eutils.ncbi", "gdeltproject.org", "arxiv.org")


def _text(v):
    """A field as plain text (HiC's to_str): dicts give their English or text value, lists their first items."""
    if v is None:
        return ""
    if isinstance(v, dict):
        return str(v.get("en") or v.get("text") or next(iter(v.values()), ""))
    if isinstance(v, list):
        return ", ".join(str(x) for x in v[:5])
    return str(v)


def rest_template(s, limit=3, sid=""):
    """The address of a HiC REST source with {q} where the question goes: its base address, fixed parameters, query
    parameter and limit parameter, as HiC's connector builds them. "" when it has no address."""
    from urllib.parse import urlencode
    base = s.get("base_url") or s.get("url") or ""
    if not base:
        return ""
    n = str(min(max(limit * 3, 10), 50))
    if "arxiv.org" in base:                       # an arxiv_cs_ai source searches its own category, as in HiC
        arch, _, sub = sid[len("arxiv_"):].partition("_") if sid.startswith("arxiv_") else ("", "", "")
        cat = f"{arch}.{sub.upper()}" if sub else arch          # arXiv's categories are case-sensitive: cs.AI
        where = f"cat:{cat}+AND+all:{{q}}" if cat else "all:{q}"
        return f"https://export.arxiv.org/api/query?search_query={where}&sortBy=relevance&sortOrder=descending&max_results={n}"
    params = {k: str(v) for k, v in (s.get("params") or {}).items()}
    if s.get("limit_param"):
        params[s["limit_param"]] = n
    qp = s.get("query_param")
    if qp == "_query_":                            # the question is part of the path (DOAJ)
        return base.rstrip("/") + "/{q}" + ("?" + urlencode(params) if params else "")
    if qp:
        params[qp] = "QQQ"
    return base + (("&" if "?" in base else "?") + urlencode(params).replace("QQQ", "{q}") if params else "")


def _path(d, path):
    for part in str(path or "").split("."):
        if part:
            d = d.get(part) if isinstance(d, dict) else None
    return d


def _rest_items(s, q, limit, sid=""):
    from . import currency
    url = rest_template(s, limit, sid)
    if not url:
        return []
    if any(h in urlparse(url).netloc.lower() for h in _KNOWN_API):
        return _api_items(url, q)
    status, body, _ = _get(_template(url, q))
    if status != 200 or not body:
        return []
    try:
        d = json.loads(body.decode("utf-8", "replace"))
    except ValueError:
        return []
    rows = _path(d, s.get("results_path")) if s.get("results_path") else d
    out = []
    for r in (rows if isinstance(rows, list) else [rows] if isinstance(rows, dict) else []):
        if not isinstance(r, dict):
            continue
        if isinstance(r.get("data"), dict) and "title" in r["data"]:          # Reddit's {data: {...}}
            r = r["data"]
        link = _text(r.get("url") or r.get("doi") or r.get("link") or r.get("URL") or r.get("permalink") or r.get("html_url"))
        link = "https://www.reddit.com" + link if link.startswith("/r/") else "https://doi.org/" + link if link.startswith("10.") else link
        title = _text(r.get("title") or r.get("name") or r.get("story_title"))
        if title and link.startswith("http"):
            out.append({"title": title, "url": link,
                        "content": _text(r.get("abstract") or r.get("description") or r.get("snippet") or r.get("selftext")
                                         or r.get("body") or r.get("story_text"))[:3000],
                        "date": currency.parse_date(_text(r.get("date") or r.get("published") or r.get("publication_date")
                                                          or r.get("created_at") or r.get("lastModified"))) or ""})
    return out


def _ckan_items(s, q, limit):
    """A CKAN open-data portal's datasets for the question (package_search)."""
    from . import currency
    base = s.get("base_url") or ""
    if not base:
        return []
    status, body, _ = _get(_template(base + ("&" if "?" in base else "?") + f"q={{q}}&rows={max(limit * 2, 5)}", q))
    try:
        rows = ((json.loads(body.decode("utf-8", "replace")).get("result") or {}).get("results") or []) if status == 200 else []
    except ValueError:
        rows = []
    site = "{0.scheme}://{0.netloc}".format(urlparse(base))
    return [{"title": r.get("title") or r.get("name"), "url": f"{site}/dataset/{r['name']}",
             "content": str(r.get("notes") or "")[:3000], "date": currency.parse_date(str(r.get("metadata_modified") or "")) or ""}
            for r in rows if isinstance(r, dict) and r.get("name")]


def _socrata_items(s, q, limit):
    """A Socrata open-data portal's datasets for the question (the public Discovery API)."""
    from . import currency
    dom = s.get("domain") or ""
    if not dom:
        return []
    status, body, _ = _get(_template(f"https://api.us.socrata.com/api/catalog/v1?domains={dom}&q={{q}}&limit={max(limit * 2, 5)}", q))
    try:
        rows = json.loads(body.decode("utf-8", "replace")).get("results") or [] if status == 200 else []
    except ValueError:
        rows = []
    out = []
    for r in rows:
        res = r.get("resource") or {}
        link = r.get("link") or r.get("permalink") or ""
        if res.get("name") and str(link).startswith("http"):
            out.append({"title": res["name"], "url": link, "content": str(res.get("description") or "")[:3000],
                        "date": currency.parse_date(str(res.get("updatedAt") or "")) or ""})
    return out


READABLE = ("rss", "reddit_feed", "news_query", "api", "news_sites", "rest", "ckan", "socrata", "gdelt")


def read_source(sid, q, limit=3):
    """One source's items for a question, in multi-search's shape: the local packs' sources and HiC's, read here."""
    s = all_sources().get(sid) or {}
    kind, url = s.get("kind") or "", s.get("url") or ""
    items = []
    trig = triggers_for(sid)
    try:
        if kind in ("rss", "reddit_feed"):
            items = _rank(_feed(url), q, limit, trig)
        elif kind == "rest":
            items = _rank(_rest_items(s, q, limit, sid), q, limit, trig)
        elif kind == "ckan":
            items = _rank(_ckan_items(s, q, limit), q, limit, trig)
        elif kind == "socrata":
            items = _rank(_socrata_items(s, q, limit), q, limit, trig)
        elif kind == "gdelt":
            items = _rank(_gdelt_items(url or GDELT_DOC, q), q, limit, trig)
        elif kind == "news_query":
            items = _rank(_feed(_template(url, q)), q, limit, trig)
        elif kind == "api":
            items = _rank(_api_items(url, q), q, limit, trig)
        elif kind == "news_sites":               # several sites per query: more items than one feed's share
            items = _rank(_site_items(s, q), q, limit * max(1, len(s.get("sites") or []) // 2), trig)
    except Exception:
        items = []
    return {"source": s.get("name") or sid, "items": items, "credibilityTier": int(s.get("tier") or 2),
            "category": s.get("category") or "", "local": True}


def search_sources(ids, q, limit=3):
    """{source id: result} for the sources asked, read side by side, with stories two independent outlets carry marked
    (corroborate)."""
    from concurrent.futures import ThreadPoolExecutor
    every = all_sources()
    readable = [s for s in dict.fromkeys(ids) if (every.get(s) or {}).get("kind") in READABLE]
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


# ---- publications the person named (3 Dec: HiC's /api/sources/named before; IA Next Local is self-contained) --------
def _squash(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def _host(s):
    return (s.get("domain") or urlparse(s.get("url") or "").netloc or "").lower().removeprefix("www.").split("/")[0]


def resolve_name(name):
    """The registry sources that are this publication: [(source id, source)], best first. A name matches a source whose
    name starts with it or holds it as a whole phrase, or whose domain is it ("Higher Ed Dive", "highereddive.com")."""
    want, sq = str(name or "").strip().lower(), _squash(name)
    if len(sq) < 3:
        return []
    hits = []
    for sid, s in all_sources().items():
        nm = str(s.get("name") or "").lower()
        host = _host(s)
        if nm.startswith(want) or re.search(r"(^|\W)" + re.escape(want) + r"(\W|$)", nm):
            hits.append((0 if nm.startswith(want) else 1, sid, s))
        elif host and _squash(host.rsplit(".", 1)[0]) == sq:
            hits.append((2, sid, s))
    return [(sid, s) for _r, sid, s in sorted(hits, key=lambda h: (h[0], h[1]))]


def _safe(fn, *a):
    try:
        got = fn(*a)
    except Exception:
        return {}
    return got if isinstance(got, dict) else {}


def named(names, query, per_name=3, search=None, read=None):
    """Pages about the query from each named publication, found on this machine: [{"name", "status": found|nothing|
    unresolved, "host", "registry": [{"id", "name"}], "note", "items": [{"title", "url", "published", "content"}]}].
    The publication's own feed or API in the registry is read first (read_source); a `site:` search on its domain fills
    the rest (localsearch); each page is then read in full (pagetext.read, no browser), since a builder needs the text."""
    from concurrent.futures import ThreadPoolExecutor
    if search is None:
        from . import localsearch
        search = localsearch.search
    if read is None:
        from . import pagetext
        read = lambda u: pagetext.read(u, deep=True, browser=False)      # noqa: E731
    out = []
    for name in [str(n).strip() for n in names or [] if str(n or "").strip()][:8]:
        regs = resolve_name(name)
        hosts = list(dict.fromkeys(h for h in (_host(s) for _sid, s in regs) if h))
        if not hosts and "." in name and " " not in name:
            hosts = [name.lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").split("/")[0]]
        found = []
        for sid, s in regs[:3]:
            if s.get("kind") in READABLE:
                found += [{"title": it.get("title") or "", "url": it.get("url") or "", "published": it.get("date") or it.get("published") or ""}
                          for it in read_source(sid, query, per_name * 2).get("items") or []]
        if not hosts and not regs:                # not in the registry and not an address: its own site on the open web
            sq = _squash(name)
            for r in _safe_list(search, f'"{name}" {query}', 12):
                h = (urlparse(r.get("url") or "").hostname or "").lower().removeprefix("www.")
                if sq and sq in _squash(h):
                    hosts = [h]
                    break
        for h in hosts[:2]:
            if len(found) >= per_name * 2:
                break
            for r in _safe_list(search, f"site:{h} {query}", 8):
                u = str(r.get("url") or "")
                rh = (urlparse(u).hostname or "").lower().removeprefix("www.")
                if u.startswith("http") and (rh == h or rh.endswith("." + h)):
                    found.append({"title": r.get("title") or "", "url": u, "published": r.get("date") or ""})
        todo = list({it["url"]: it for it in found if str(it["url"]).startswith("http")}.values())[:per_name * 2]
        with ThreadPoolExecutor(max_workers=4) as ex:
            pages = list(ex.map(lambda it: _safe(read, it["url"]), todo))
        items = []
        for it, pg in zip(todo, pages):
            text = str(pg.get("text") or "").strip()
            if pg.get("ok") and len(text) >= 400 and len(items) < per_name:
                items.append({"title": pg.get("title") or it["title"], "url": it["url"], "content": text,
                              "published": it["published"] or str(pg.get("date") or "")[:10]})
        known = bool(hosts or regs)
        out.append({"name": name, "status": "found" if items else ("nothing" if known else "unresolved"),
                    "host": hosts[0] if hosts else "",
                    "note": "" if items else ("no page on the subject could be read" if known else "not in the source registry or found on the web"),
                    "registry": [{"id": sid, "name": s.get("name") or sid} for sid, s in regs[:3]], "items": items})
    return out


def _safe_list(search, q, limit):
    try:
        return search(q, limit=limit) or []
    except Exception:
        return []
