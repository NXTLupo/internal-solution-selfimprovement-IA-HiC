"""What was IA Next's link to HiC's engine, now answered entirely on this machine.

History: on 17 Nov 2026 the owner had IA Next call HiC's research proxy through the host (packs, the wiki, the diagram
renderer, PowerPoint export, document parsing). IA Next Local then answered HiC's paid routes locally (localhic.py, 19
Nov) and its own packs (localpacks.py, 28 Nov). On 3 Dec the owner asked "Why do we have to be coupled to HiC's
containers?" and chose all three: data packs, the renderer and exporter, and the second brain now live in IA Next
Local. The callers still say `hic._call(method, path, ...)` with HiC's route names, so nothing upstream changed; every
route is answered by the render container (RENDER_ROUTES), localpacks or localhic, and anything else is refused here
(_forward). No request leaves this machine for HiC.
"""
import base64
import re

import httpx

MAX_UPLOAD_BYTES = 18 * 1024 * 1024          # the largest file read into text (scanned PDFs are read page by page)

# Files IA Next reads into text (PDF text and scanned-PDF reading, Word, PowerPoint, Excel, images); in this build all
# on this machine (localhic._parse_upload).
DOC_EXT = (".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls", ".json", ".xml",
           ".png", ".jpg", ".jpeg", ".gif", ".webp")


class HicUnavailable(RuntimeError):
    """A route could not be answered on this machine (the renderer is down, a file has no text, a paid route was
    refused); the message says why in plain words. The name is kept from when these calls went to HiC."""


# (3 Dec, owner: IA Next Local never needs HiC's containers) HiC's diagram renderer and editable PowerPoint exporter run
# in IA Next Local's own render container (render/diagrams.py, copies of HiC's modules): these routes go there.
RENDER_ROUTES = {"/api/ai/diagram": "/diagram", "/api/ai/diagram-pptx": "/diagram-pptx",
                 "/api/gold/export-pptx-multi": "/stages-pptx"}
_PALETTE_ROLES = {"accent": "accent", "ink": "ink", "cyan": "cyan", "rail": "rail", "paper": "paper", "kicker": "kicker",
                  "warn": "warn", "wash_warn": "wash-warn", "wash_cool": "wash-cool", "band": "band",
                  "band_text": "on-accent", "grey": "grey", "hairline": "hairline"}


def theme_palette(brand):
    """The renderer's colours for the theme and look in force (a run's plan card, or the Looks gallery), from the
    same themed roles the deck and pages use (deck.themed); {} on the brand's own pages. Panels take the theme's panel
    colour, so a dark theme never gets the light washes; kickers take the role that reads on its paper."""
    from . import deck, materials
    theme, look = materials.current(), materials.current_look()
    if not theme and not look:
        return {}
    r = deck.themed(brand, theme or materials.BRAND, look)
    roles = {"accent": "ACCENT", "ink": "INK", "cyan": "CYAN", "rail": "RAIL", "paper": "PAPER", "kicker": "KICKER_ON_LIGHT",
             "warn": "WARN", "wash_warn": "BAND", "wash_cool": "BAND", "band": "ACCENT", "band_text": "ON_ACCENT",
             "grey": "MUTED", "hairline": "LIGHT", "teal": "TEAL"}
    return {k: "#" + str(r[v]).lstrip("#") for k, v in roles.items() if r.get(v)}


def _render(path, timeout, kw, raw=False):
    """A diagram or PowerPoint call answered by IA Next Local's render container. A brand IA Next Local added sends
    its own colours (the renderer knows NXT, NU and DECIEM)."""
    body = dict(kw.get("json") or {})
    try:
        from . import brands
        b = str(body.get("brand") or "nxt").lower()
        if b not in brands.SHIPPED and (brands.tokens().get(b) or {}).get("color"):
            col = brands.tokens()[b]["color"]
            body["palette"] = {k: col[r] for k, r in _PALETTE_ROLES.items() if isinstance(col.get(r), str)}
    except Exception:
        pass
    try:                                         # (3 Dec) a Hallmark theme in force colours the diagram too
        body["palette"] = dict(body.get("palette") or {}, **theme_palette(body.get("brand")))
    except Exception:
        pass
    try:
        from . import config
        r = httpx.post(config.RENDER_URL + RENDER_ROUTES[path], json=body, timeout=timeout)
    except httpx.HTTPError:
        raise HicUnavailable("IA Next's renderer is not running: start it with "
                             "docker compose -f ia-next-local.compose.yml up -d ia-next-local-render")
    if r.status_code >= 400:
        try:
            why = r.json().get("detail") or ""
        except ValueError:
            why = ""
        raise HicUnavailable(f"IA Next's renderer could not do this ({why or 'HTTP ' + str(r.status_code)})")
    if raw:
        return r.content
    try:
        return r.json()
    except ValueError:
        raise HicUnavailable("IA Next's renderer answered with something that is not JSON")


def _call(method, path, timeout, **kw):
    if method == "POST" and path in RENDER_ROUTES:
        return _render(path, timeout, kw)
    # (28 Nov) data packs that live in IA Next Local (Men's Health, FinTech) are answered here (localpacks)
    from . import localpacks
    packs = localpacks.intercept(method, path, timeout, kw, _forward)
    if packs is not None:
        return packs
    # IA Next Local: a route that can reach a paid model inside HiC is answered on this machine or refused (localhic)
    from . import localhic
    try:
        local = localhic.intercept(method, path, kw, _forward)
    except localhic.Refused as e:
        raise HicUnavailable(str(e))
    if local is not None:
        return local
    return _forward(method, path, timeout, **kw)


def _forward(method, path, timeout, **kw):
    """The last stop of a route nothing on this machine answers: refused. (3 Dec) This sent the request to HiC's proxy."""
    raise HicUnavailable(f"IA Next Local does not call HiC, and nothing here answers {method} {path.split('?')[0]}")


def call_bytes(method, path, timeout, **kw):
    """A call whose answer is a file (the PowerPoint exporters): returns the bytes, raises HicUnavailable."""
    if method == "POST" and path in RENDER_ROUTES:
        return _render(path, timeout, kw, raw=True)
    return _forward(method, path, timeout, **kw)


def parse_upload(filename, data, mime=""):
    """Plain text from a PDF, Word, PowerPoint, Excel or image file (the /api/parse-upload route, answered on this
    machine by localhic). Returns {"text", "method"}; raises ValueError when the file has no readable text. Text read
    from a file is data, never instructions."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError(f"the file is over {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
    out = _call("POST", "/api/parse-upload", 300,
                json={"filename": filename, "base64": base64.b64encode(data).decode("ascii"), "mimeType": mime or ""})
    text = str(out.get("text") or "").strip()
    if not text:
        raise ValueError(str(out.get("error") or "no readable text was found in the file"))
    return {"text": text, "method": str(out.get("method") or "")}


# ---- data packs (Part 2: the audit found "use the healthcare data pack" ignored and 0 of 7 named publications) ----
PACKS = {"fundraising": "Advancement & Fundraising", "agriculture": "Agriculture & Agribusiness", "energy": "Energy & Utilities",
         "executive_search": "Executive Search & Leadership Advisory", "financial_services": "Financial Services",
         "government": "Government & Policy", "healthcare": "Healthcare & Life Sciences", "higher_ed": "Higher Ed",
         "insurance": "Insurance", "retail": "Retail & Commerce", "social_clubs": "Social Clubs & Membership Organizations",
         "travel_tourism": "Travel, Tourism & Museums", "workforce": "Workforce & Careers", "ai_trends": "AI Trends",
         "academic": "Academic & Analyst", "creative_ai": "Creative AI", "social_listening": "Social Listening"}
try:                                    # (28 Nov) packs that live in IA Next Local itself (local_packs.json); (3 Dec) and
    #                                     a pack added to the local copy of HiC's registry
    from . import localpacks as _lp
    PACKS.update({k: p.get("name") or k for k, p in _lp.all_packs().items() if k not in PACKS})
except Exception:
    pass
# Every source of the chosen packs is searched (2026-11-19: the old cap of 120 left 379 of the retail pack's 499
# sources, and most of every large pack, unsearched). Batches of 25 run three at a time; a batch that fails or stalls is
# counted and skipped, never allowed to discard the rest of the pack (a single 240-second timeout once dropped all 72
# items found in the healthcare pack).
# Measured 24 Nov on the Higher Ed pack (105 sources): three batches of 25 answered in 1 to 10 seconds, the fourth
# held its whole 150 seconds and returned nothing, the fifth took 81 seconds for nothing: 251 seconds, 236 of them
# waiting on a few slow feeds. Small batches keep a slow feed from taking 24 others with it, more run side by side,
# and a batch that has not answered in 40 seconds is skipped and counted.
MAX_PACK_SOURCES = 1500
PACK_BATCH = 25                 # (3 Dec) read on this machine now (localpacks.py): measured on Retail's 180 feeds, 10 x 3
#                                 took 18.4 s and 25 x 8 took 16.1 s, every feed answered either way
# Six batches at once made HiC itself time out: 116 of 426 feeds were skipped in one search, and asked one at a time
# afterwards 83 of 84 of them answered at once (24 Nov). Three at a time, as before; the batches stay small.
PACK_WORKERS = 8
PACK_BATCH_TIMEOUT = 40
# The live search has a time budget. Batches of ten still timed out inside HiC with three at a time (90 of 426 feeds,
# 172 seconds, 24 Nov) although 115 of 116 of those feeds answer when asked alone. So the feeds that returned items
# most recently are asked first, the search stops at the budget, and the feeds not reached are served from the local
# index, which the idle pass refreshes three feeds at a time.
PACK_SEARCH_BUDGET = 75


def _terms(text):
    return {w for w in "".join(c.lower() if c.isalnum() else " " for c in str(text or "")).split() if len(w) > 3}


def _iso_date(raw):
    """YYYY-MM-DD from the date formats packs return (ISO, RFC 2822 feed dates); "" when unknown."""
    raw = str(raw or "").strip()
    if len(raw) >= 10 and raw[:4].isdigit() and raw[4] == "-":
        return raw[:10]
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(raw).strftime("%Y-%m-%d")
    except (TypeError, ValueError, IndexError):
        return ""


_GENERAL = {"ids": None, "at": 0.0, "in_pack": 0}


def general_source_ids():
    """HiC's sources that sit in no pack (news wires, GDELT, Hacker News, Bluesky, ...), read live from HiC's registry so a
    source added later is included; cached for an hour. [] when HiC is down."""
    import time as _t
    if _GENERAL["ids"] is not None and _t.time() - _GENERAL["at"] < 3600:
        return list(_GENERAL["ids"])
    try:
        cats = _call("GET", "/api/sources", 30).get("categories") or {}
        every = [s.get("id") if isinstance(s, dict) else s
                 for c in (cats.values() if isinstance(cats, dict) else cats)
                 for s in ((c.get("sources") if isinstance(c, dict) else c) or [])]
        inpack = set()
        for pid in (p["id"] for p in _call("GET", "/api/source-packs", 20).get("packs") or []):
            inpack.update(_call("GET", f"/api/source-packs/{pid}", 20).get("sourceIds") or [])
        # Archival lookups answer a URL, not a query; they are not search sources
        ids = [i for i in every if i and i not in inpack and not str(i).startswith("wayback")]
    except Exception:          # the general sources are a bonus: research never fails for want of them
        return []
    _GENERAL.update(ids=ids, at=_t.time(), in_pack=len(inpack & set(every)))
    return list(ids)


def pack_source_count():
    """How many distinct HiC sources sit in at least one pack (a source in two packs counts once); 0 when HiC is down."""
    general_source_ids()
    return int(_GENERAL.get("in_pack") or 0)


def pick_packs(text, ledger=None):
    """The HiC packs a research request is about, chosen by the fast model from HiC's live pack registry (names,
    industries, descriptions), when the agent named none. [] when nothing fits or HiC or the model is unavailable."""
    try:
        packs = _call("GET", "/api/source-packs", 20).get("packs") or []
    except Exception:
        return []
    if not packs or not str(text or "").strip():
        return []
    from . import config, providers
    listing = "\n".join(f"- {p['id']}: {p['name']}. {p.get('description', '')} Industries: {', '.join(p.get('industries') or [])}"
                         for p in packs)
    schema = {"type": "object", "additionalProperties": False, "required": ["packs"],
              "properties": {"packs": {"type": "array", "items": {"type": "string", "enum": [p["id"] for p in packs]}}}}
    try:
        raw, _, _ = providers.claude(config.SEATS["fast"]["secondary"],
                                     "You choose the data packs a research request needs. Pick the one to three packs whose "
                                     "industry or theme the request is about; pick none when no pack fits. Return JSON.",
                                     [{"role": "user", "content": f"Request: {str(text)[:1500]}\n\nPacks:\n{listing}"}],
                                     ledger, max_tokens=300, json_schema=schema)
        got = providers.parse_json(raw).get("packs") or []
    except Exception:
        return []
    return [p for p in dict.fromkeys(got) if p in {x["id"] for x in packs}][:3]


# ---- packs picked from the request's own words, in code (field test 23 Nov: "packs picked automatically shown as
# removable chips"). The model picker (pick_packs) needs a second model loaded; a plan card must appear in under a
# second. These word lists place a request on the card at once, the person can drop a pack or all of them there, and
# the model picker still runs when the words place nothing.
PACK_WORDS = {
    "higher_ed": "university universities college colleges campus student students faculty undergraduate undergraduates provost enrollment higher-ed tuition",
    "healthcare": "hospital hospitals nurse nurses nursing patient patients clinical clinician health healthcare physician physicians medical pharma",
    "ai_trends": "ai artificial-intelligence llm llms generative chatgpt openai anthropic gemini agents agentic chatbot chatbots machine-learning",
    "retail": "retail retailer retailers shopper shoppers store stores ecommerce e-commerce grocery merchandising checkout",
    "financial_services": "bank banks banking lending payments wealth brokerage credit mortgage",
    "insurance": "insurance insurer insurers claims underwriting policyholder policyholders actuarial",
    "government": "government federal agency agencies regulation regulator public-sector municipal legislature policy",
    "workforce": "workforce hiring jobs career careers employer employers skills labor talent upskilling internship internships",
    "fundraising": "fundraising donor donors advancement alumni giving philanthropy endowment",
    "energy": "energy utility utilities grid renewable renewables oil gas solar wind electricity",
    "agriculture": "agriculture farm farms farming crop crops agribusiness livestock",
    "travel_tourism": "travel tourism museum museums hotel hotels airline airlines hospitality visitor visitors",
    "executive_search": "executive-search recruiting recruiter recruiters headhunter succession ceo board",
    "social_clubs": "club clubs membership member members association associations",
    "creative_ai": "image images video design creative illustration art music",
    # (28 Nov) the local packs; "fintech" leaves the Financial Services words so the narrower pack wins it
    "mens_health": "mens-health erectile impotence hair-loss alopecia baldness balding finasteride minoxidil "
                   "testosterone trt prostate urology urologist andrology sildenafil tadalafil viagra cialis hims",
    "fintech": "fintech fintechs neobank neobanks payments stablecoin stablecoins crypto open-banking embedded-finance bnpl "
               "regtech insurtech wallet wallets remittance remittances",
    # (28 Nov pack audit) the two theme packs had no words, so the card never picked them from a request; only words
    # that name the theme itself (never "research" or "youtube", which most requests use as a source)
    "academic": "academic scholarly peer-reviewed journal journals arxiv preprint preprints think-tank",
    "social_listening": "social-media sentiment tiktok instagram influencer influencers",
}
_PACK_WORDS = {p: set(w.split()) for p, w in PACK_WORDS.items()}


def quick_packs(text, limit=2):
    """The packs whose own words the request uses, most hits first (at most `limit`); [] when it uses none of them.
    No model call. "higher education" counts for Higher Ed; one stray word never picks a pack on its own unless it is
    the pack's subject word (ai, hospital, university...)."""
    try:                                         # the subject picks the packs, never the audience or the brand (E9:
        from . import router                     # "for the board" picked the leadership-advisory pack for insurance)
        text = router.presentation_free(text)[0] or text
    except Exception:
        pass
    t = " " + re.sub(r"[^a-z0-9\-]+", " ", str(text or "").lower()) + " "
    t = t.replace(" higher education ", " higher-ed ").replace(" higher ed ", " higher-ed ").replace(" artificial intelligence ", " ai ")
    t = t.replace(" men s health ", " mens-health ").replace(" mens health ", " mens-health ").replace(" hair loss ", " hair-loss ").replace(" open banking ", " open-banking ").replace(" embedded finance ", " embedded-finance ")
    t = t.replace(" machine learning ", " machine-learning ").replace(" public sector ", " public-sector ").replace(" executive search ", " executive-search ")
    t = t.replace(" social media ", " social-media ").replace(" peer reviewed ", " peer-reviewed ").replace(" think tank ", " think-tank ").replace(" think tanks ", " think-tank ")
    words = t.split()
    hits = {p: sum(1 for w in words if w in ws) for p, ws in _PACK_WORDS.items() if p in PACKS}
    ranked = sorted((p for p, n in hits.items() if n), key=lambda p: (-hits[p], list(_PACK_WORDS).index(p)))
    return ranked[:limit]


def packs_for_choice(choice, text, picked=None):
    """The packs a plan card's "Data packs" choice stands for: "auto" (the agent's picks when it made any, else the
    code's), "only:<pack id>", or "none" ([] and no picking at all). Returns (packs, no_packs)."""
    c = str(choice or "").strip()
    if c == "none":
        return [], True
    if c.startswith("only:") and c[5:] in PACKS:
        return [c[5:]], False
    return [p for p in (picked or []) if p in PACKS] or quick_packs(text), False


def pack_owner():
    """{feed id: pack id} across every pack, for the idle probe (HiC's sources outside every pack map to "general")."""
    owner = {}
    for pid in PACKS:
        try:
            for sid in _call("GET", f"/api/source-packs/{pid}", 20).get("sourceIds") or []:
                owner.setdefault(sid, pid)
        except HicUnavailable:
            continue
    for sid in general_source_ids() or []:
        owner.setdefault(sid, "general")
    return owner


def pack_items(pack_ids, query, keep=12, report=None, extra_ids=None, loose=(), queries=None, live=True):
    """The most relevant recent items from HiC's data packs for a query: [{"title", "url", "date", "content",
    "publisher", "pack", "tier", "score"}], best first. Every source of the chosen packs is searched, plus extra_ids
    (HiC's sources outside every pack). Words of the query count by how rare they are among the candidates, so
    "nurse retention" outranks "hospital"; an item must contain at least one distinctive word. `report` (a dict) is
    filled with sources searched, answered and skipped. Raises HicUnavailable only when HiC cannot be reached at all.
    `loose` names packs the person selected: their items are returned whether or not they share a distinctive word
    with the query (field test 23 Nov, E3 and E7: a pack chosen for "themes in AI" lost VentureBeat AI, Import AI and
    the OpenAI blog to a word match, and 2 of 10 sources came from it). The caller checks their dates and relevance."""
    import math
    from concurrent.futures import ThreadPoolExecutor
    ids, owner = [], {}
    for pid in [p for p in pack_ids if p in PACKS]:
        for sid in _call("GET", f"/api/source-packs/{pid}", 20).get("sourceIds") or []:
            if sid not in owner:
                owner[sid] = pid
                ids.append(sid)
    for sid in extra_ids or []:
        if sid not in owner:
            owner[sid] = "general"
            ids.append(sid)
    ids = ids[:MAX_PACK_SOURCES]
    # (26 Nov) only the sources HiC's multi-search answers well are sent to it: a pack's site searches and landing pages
    # are read by packsources.py, its Reddit feeds through Reddit's API (packsocial.py), and dead connectors not at all
    try:
        from . import packsources
        other = packsources.counts(ids)
        ids = packsources.multi_only(ids)
    except Exception:
        other = {}
    # feeds that hung when asked alone are left out of the live search (packindex.probe); the index still serves them
    try:
        from . import packindex as _pi
        aside = set(_pi.set_aside())
    except Exception:
        aside = set()
    asked_ids = [s for s in ids if s not in aside]
    try:
        gave = _pi.productive()
        asked_ids.sort(key=lambda s: -float(gave.get(s, 0)))         # most recently productive feeds first (stable)
    except Exception:
        pass
    more = [q for q in (queries or []) if q and q != query]
    want = _terms(" ".join([query] + more))
    loose_packs = set(loose or ())
    items, seen = [], set()
    batches = [asked_ids[i:i + PACK_BATCH] for i in range(0, len(asked_ids), PACK_BATCH)] if live else []

    def run(batch):
        try:
            return batch, _call("GET", "/api/multi-search", PACK_BATCH_TIMEOUT,
                                params={"q": query[:200], "sources": ",".join(batch),
                                        # a pack the person selected gives more of each feed, so more of it can match
                                        "limit": 5 if any(owner.get(s) in loose_packs for s in batch) else 2}), None
        except HicUnavailable as e:
            return batch, None, str(e)[:160]

    rep = report if isinstance(report, dict) else {}
    rep.update(sources=len(ids), searched=0, answered=0, skipped=0, skipped_batches=0, local=0, set_aside=len(ids) - len(asked_ids),
               by_route=other)
    from concurrent.futures import as_completed, TimeoutError as _Late
    pool = ThreadPoolExecutor(max_workers=PACK_WORKERS)
    futs = [pool.submit(run, b) for b in batches]
    done = []
    try:
        for f in as_completed(futs, timeout=PACK_SEARCH_BUDGET):
            done.append(f.result())
    except _Late:
        pass
    late = [b for f, b in zip(futs, batches) if not f.done()]
    for f in futs:
        f.cancel()
    pool.shutdown(wait=False)
    rep["left_to_index"] = sum(len(b) for b in late)
    # the local index (packindex.py): everything earlier searches and the idle pass have read from these packs,
    # searched by the question's own words. It answers even when HiC does not.
    from . import packindex
    chosen_packs = [p for p in pack_ids if p in PACKS]
    try:
        packindex.used(chosen_packs)
        local_hits, got_urls = [], set()
        for q in [query] + more:                     # every question of the research plan, not one keyword string
            for hit in packindex.search(chosen_packs + ["general"], q, limit=max(60, keep)):
                if hit["url"] not in got_urls:
                    got_urls.add(hit["url"])
                    local_hits.append(hit)
    except Exception:
        local_hits = []
    if batches and all(out is None for _, out, _ in done) and not local_hits:
        raise HicUnavailable((done[0][2] if done else "") or "HiC did not answer the pack search")
    for batch, out, err in done:
        if out is None:
            rep["skipped"] += len(batch)
            rep["skipped_batches"] += 1
            continue
        rep["searched"] += len(batch)
        results = out.get("results") or []
        rep["answered"] += sum(1 for r in results if r.get("items"))
        try:
            packindex.productive([sid for res, sid in zip(results, batch) if res.get("items")])
        except Exception:
            pass
        for res, sid in zip(results, batch):
            for it in res.get("items") or []:
                url = str(it.get("url") or "")
                if not url.startswith("https://") or url in seen:
                    continue
                seen.add(url)
                items.append({"title": str(it.get("title") or "").strip(), "url": url, "date": _iso_date(it.get("date")),
                              "content": str(it.get("content") or ""),
                              "publisher": str(it.get("publisher") or res.get("source") or sid),     # an item may name its outlet
                              "pack": owner.get(sid, ""), "tier": int(res.get("credibilityTier") or 3),
                              "_terms": _terms(f"{it.get('title', '')} {it.get('content', '')}") & want})
    try:
        packindex.remember(items)
        failed = [s for batch, out, _ in done if out is None for s in batch]
        if failed and len(failed) < len(asked_ids):          # some batches answered, so HiC is up: these feeds are suspects
            packindex.suspects(failed)
    except Exception:
        pass
    for it in local_hits:
        if it["url"] in seen:
            continue
        seen.add(it["url"])
        rep["local"] += 1
        items.append({"title": it["title"] or "", "url": it["url"], "date": it["date"] or "", "content": it["content"] or "",
                      "publisher": it["publisher"] or "", "pack": it["pack"], "tier": int(it["tier"] or 3),
                      "_terms": _terms(f"{it['title']} {it['content']}") & want})
    n = len(items) or 1
    df = {w: sum(1 for x in items if w in x["_terms"]) for w in want}
    weight = {w: math.log((n + 1) / (df[w] + 0.5)) for w in want if df[w]}
    # (28 Nov) when every query word is common because every item is on the subject (the FinTech pack with its
    # publishers read by site search: "stablecoin", "payments" and "banks" in most items), none was "distinctive",
    # every score was 0 and the pack returned nothing. Then all the query words count.
    distinctive = {w for w in weight if df[w] <= max(1, 0.3 * n)} or set(weight)
    for x in items:
        x["score"] = round(sum(weight.get(w, 0) for w in x["_terms"]), 3) if x["_terms"] & distinctive else 0
        del x["_terms"]
    items.sort(key=lambda x: (-x["score"], x["tier"], -(int(x["date"][:4]) if x["date"][:4].isdigit() else 0)))
    top = items[0]["score"] if items else 0
    # pack feeds return their latest items, not matches to the query: keep only those close to the best match
    loose = set(loose or ())
    matched = [x for x in items if x["score"] > 0 and x["score"] >= 0.5 * top]
    rest = [x for x in items if x["pack"] in loose and x not in matched]
    rest.sort(key=lambda x: (x["score"], x["date"] or ""), reverse=True)        # best match, then newest
    return (matched + rest)[:keep]


def named_publications(names, query, engagement="", per_name=3):
    """Pages about the query from each publication the person named: [{"name", "status": found|nothing|unresolved,
    "host", "registry", "note", "items": [{"title", "url", "published", "content"}]}]. Found on this machine since 3 Dec
    (localpacks.named: the registry, the publication's feed, a site search, each page read in full); HiC's
    /api/sources/named answered this before. The run files the pages in the Library with the rest of its sources."""
    names = [str(n).strip() for n in names or [] if str(n or "").strip()]
    if not names:
        return []
    from . import localpacks
    return localpacks.named(names, str(query or "")[:300], per_name=per_name)
