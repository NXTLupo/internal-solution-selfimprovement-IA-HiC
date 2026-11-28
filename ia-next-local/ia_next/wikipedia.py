"""Wikipedia through the MediaWiki API (owner, 28 Nov 2026: "whatever you put in the plan ALSO include the wikipedia api
free").

The API is free, needs no key or account, and is meant for automated use; from this machine it answered in under a
second while the free web engines behind the local search service were refusing (Brave and Google CSE "too many
requests", DuckDuckGo and Startpage CAPTCHA). One call returns the matching articles with their opening paragraphs as
plain text, their lead picture and their last edit. Answers are cached for half an hour and calls are spaced, so a busy
session never hammers the service.
"""
import threading
import time
import urllib.parse

import httpx

API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "ia-next-local/0.1 (local research assistant; MediaWiki API)"}
TIMEOUT = 10.0
CACHE_SECONDS = 1800
SPACING = 0.25                       # seconds between calls from this machine: polite, well under the API's limits
_CACHE, _LOCK, _NEXT = {}, threading.Lock(), [0.0]


def _call(params, get=None):
    key = tuple(sorted(params.items()))
    with _LOCK:
        hit = _CACHE.get(key)
        if hit and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1]
        wait = max(0.0, _NEXT[0] - time.time())
        _NEXT[0] = max(time.time(), _NEXT[0]) + SPACING
    if wait:
        time.sleep(wait)
    try:
        r = (get or httpx.get)(API, params=dict(params, format="json", formatversion=2), headers=UA, timeout=TIMEOUT)
        data = r.json() if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        data = {}
    with _LOCK:
        _CACHE[key] = (time.time(), data)
        if len(_CACHE) > 500:
            _CACHE.pop(next(iter(_CACHE)))
    return data


def search(q, limit=3, get=None):
    """The articles that match: [{"title", "url", "snippet" (the opening paragraphs, plain text), "date" (last edit),
    "publisher": "Wikipedia", "thumbnail", "via"}], best match first; [] when the API does not answer."""
    q = " ".join(str(q or "").split())[:200]
    if not q:
        return []
    d = _call({"action": "query", "generator": "search", "gsrsearch": q, "gsrlimit": max(1, min(int(limit), 10)),
               "prop": "extracts|pageimages|revisions", "exintro": 1, "explaintext": 1, "exchars": 1200,
               "piprop": "thumbnail", "pithumbsize": 400, "rvprop": "timestamp"}, get=get)
    pages = sorted(((d.get("query") or {}).get("pages") or []), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        title = str(p.get("title") or "")
        if not title or p.get("missing"):
            continue
        rev = (p.get("revisions") or [{}])[0]
        thumb = str((p.get("thumbnail") or {}).get("source") or "")
        out.append({"title": title, "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                    "snippet": " ".join(str(p.get("extract") or "").split())[:1200], "date": str(rev.get("timestamp") or "")[:10],
                    "publisher": "Wikipedia", "thumbnail": thumb if thumb.startswith("https://") else "", "via": "Wikipedia"})
    return out
