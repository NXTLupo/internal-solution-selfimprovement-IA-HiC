"""Web search that stays up (owner, 28 Nov 2026: "does web search even work?").

The free engines behind the local search service (Brave, DuckDuckGo, Startpage, Google CSE) refused this machine all
afternoon: "too many requests" and CAPTCHAs. Nothing here gets around a refusal (no proxy, no IP rotation, no browser
pretending to be a person). Instead, ported from D:\\nxt-ai-capabilities (apps/agent-console: provider-health.mjs,
engine-scheduler.mjs, search-cache.mjs), where the same blocks were measured:
- every provider has a health record: a refusal (401, 403, 429, a CAPTCHA page) cools it down for 45 seconds, then 10
  minutes for each refusal after, up to an hour; an error or a timeout cools it down for minutes. A provider cooling
  down is not asked, so the blocks can lift;
- the search service's general engines are tracked one by one from its own report (unresponsive_engines): a query asks
  only the engines that are not cooling down, and none at all when every one is;
- searches through the search service are spaced (SEARX_GAP seconds) and every answer is cached for half an hour;
- keyless sources the owner chose (28 Nov): Wiby's JSON API (an independent web index), Hacker News search (Algolia),
  Internet Archive search, the DuckDuckGo Instant Answer API, and Reddit searched site-wide through the app's own Reddit
  API access (the one social listening and the packs use);
- key slots: Marginalia's search API (MARGINALIA_API_KEY) and Brave's Search API (BRAVE_API_KEY) answer only when the
  person has put a key in the root .env; IA Next never writes one.
Every source returns items in one shape: {"title", "url", "publisher", "date", "snippet", "via", "thumbnail"}.
"""
import os
import re
import threading
import time
import urllib.parse

import httpx

from . import currency

UA = {"User-Agent": "ia-next-local/0.1 (local research assistant)"}
TIMEOUT = 10.0
CACHE_SECONDS, EMPTY_CACHE_SECONDS = 1800, 300
SEARX_GAP = 1.5
SEARX_GENERAL = ("brave", "duckduckgo", "google cse", "startpage", "wikipedia")
# (failures before a cooldown, first cooldown s, each later cooldown s, cap s): provider-health.mjs's table
COOLDOWNS = {"refused": (1, 45, 600, 3600), "error": (1, 60, 300, 1800), "timeout": (2, 120, 300, 1800)}
_REFUSAL = re.compile(r"(?i)captcha|too many requests|rate.?limit|access denied|forbidden|unusual traffic|are you a robot|"
                      r"verify you are human|automated (?:queries|requests)|daily limit|quota|suspended")

_LOCK = threading.Lock()
_HEALTH = {}        # provider -> {"fails": n, "kind": str, "until": ts, "last": str, "ok": ts}
_CACHE = {}
_GAP = {"next": 0.0}


# ---- health ------------------------------------------------------------------------------------------------------------
def classify(status=0, text="", exc=None):
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if status in (401, 403, 429) or _REFUSAL.search(str(text or "")[:2000]):
        return "refused"
    return "error"


def ready(provider, now=None):
    with _LOCK:
        h = _HEALTH.get(provider)
        return not h or (now or time.time()) >= h.get("until", 0)


def record(provider, ok, kind="", why="", now=None):
    now = now or time.time()
    with _LOCK:
        h = _HEALTH.setdefault(provider, {"fails": 0, "kind": "", "until": 0.0, "last": "", "ok": 0.0})
        if ok:
            h.update(fails=0, kind="", until=0.0, last="", ok=now)
            return
        if h["kind"] != kind:
            h["fails"] = 0
        h["fails"] += 1
        h["kind"], h["last"] = kind, str(why or kind)[:160]
        need, first, later, cap = COOLDOWNS.get(kind, COOLDOWNS["error"])
        if h["fails"] >= need:
            n = h["fails"] - need
            h["until"] = now + (first if n == 0 else min(cap, later * n))


def status(now=None):
    """Every provider's state, for the page: [{"provider", "state", "seconds_left", "why"}]."""
    now = now or time.time()
    with _LOCK:
        rows = [{"provider": p, "state": "cooling down" if h["until"] > now else ("answering" if h["ok"] else "refused before"),
                 "seconds_left": max(0, int(h["until"] - now)), "why": h["last"]} for p, h in sorted(_HEALTH.items())]
    return rows


def _cached(key, fn):
    with _LOCK:
        hit = _CACHE.get(key)
        if hit and time.time() - hit[0] < (CACHE_SECONDS if hit[1] else EMPTY_CACHE_SECONDS):
            return hit[1]
    got = fn()
    with _LOCK:
        _CACHE[key] = (time.time(), got)
        if len(_CACHE) > 2000:
            _CACHE.pop(next(iter(_CACHE)))
    return got


OFFLINE = False      # the tests' guard sets it: no call leaves the machine unless a test passes its own fetcher


# (28 Nov, live check) Brave's free plan: x-ratelimit-policy "1;w=1, 2000;w=2592000", one request a second and 2,000 a
# month. Calls 1.1 s apart still got HTTP 429 and 3 s apart never did; 2 s keeps clear of the window's edge.
PROVIDER_GAP = {"brave-api": 2.0, "marginalia": 0.5}


def _pace(provider):
    gap = PROVIDER_GAP.get(provider)
    if not gap:
        return
    with _LOCK:
        key = f"next:{provider}"
        wait = max(0.0, _GAP.get(key, 0.0) - time.time())
        _GAP[key] = max(time.time(), _GAP.get(key, 0.0)) + gap
    if wait:
        time.sleep(wait)


def _get_json(provider, url, params=None, headers=None, get=None):
    """One call through the provider's health: None when it is cooling down or failed (the failure is recorded)."""
    if (OFFLINE and get is None) or not ready(provider):
        return None
    if get is None:
        _pace(provider)
    try:
        r = (get or httpx.get)(url, params=params, headers=dict(UA, **(headers or {})), timeout=TIMEOUT, follow_redirects=True)
    except httpx.HTTPError as e:
        record(provider, False, classify(exc=e), type(e).__name__)
        return None
    if r.status_code != 200:
        record(provider, False, classify(r.status_code, getattr(r, "text", "")), f"HTTP {r.status_code}")
        return None
    try:
        data = r.json()
    except ValueError:
        record(provider, False, classify(200, getattr(r, "text", "")), "not JSON")
        return None
    record(provider, True)
    return data


def _host(url):
    return (urllib.parse.urlparse(url or "").hostname or "").lower().removeprefix("www.")


def _item(title, url, via, date="", snippet="", publisher="", thumbnail=""):
    return {"title": " ".join(str(title or "").split())[:220], "url": url, "publisher": publisher or _host(url),
            "date": currency.parse_date(date) or "" if date else "", "snippet": " ".join(str(snippet or "").split())[:320],
            "via": via, "thumbnail": thumbnail if str(thumbnail or "").startswith("https://") else ""}


# ---- the search service, engine by engine ------------------------------------------------------------------------------
def searx_engines():
    """The search service's general engines that are not cooling down."""
    return [e for e in SEARX_GENERAL if ready(f"searx:{e}")]


def searx_pace():
    with _LOCK:
        wait = max(0.0, _GAP["next"] - time.time())
        _GAP["next"] = max(time.time(), _GAP["next"]) + SEARX_GAP
    if wait:
        time.sleep(wait)


def searx_report(data):
    """Record what the search service says about each engine: those in unresponsive_engines refused or failed."""
    bad = {}
    for row in (data or {}).get("unresponsive_engines") or []:
        if isinstance(row, (list, tuple)) and row:
            bad[str(row[0]).lower()] = str(row[1] if len(row) > 1 else "")
    for e, why in bad.items():
        record(f"searx:{e}", False, "refused" if _REFUSAL.search(why) else ("timeout" if "timeout" in why.lower() else "error"), why)
    return bad


# ---- keyless sources -----------------------------------------------------------------------------------------------------
def wiby(q, get=None):
    """Wiby's JSON API: an independent index of plain pages; its terms ask for a link back, carried as via."""
    def run():
        d = _get_json("wiby", "https://wiby.me/json/", {"q": q}, get=get) or []
        return [_item(r.get("Title"), r.get("URL"), "Wiby (wiby.me)", snippet=r.get("Snippet")) for r in d[:10]
                if isinstance(r, dict) and str(r.get("URL") or "").startswith("http")]
    return _cached(("wiby", q), run)


def hackernews(q, w=None, get=None):
    """Hacker News stories through Algolia's public search API, inside the period when there is one."""
    params = {"query": q, "tags": "story", "hitsPerPage": 10}
    since = (w or {}).get("since")
    if since:
        try:
            params["numericFilters"] = f"created_at_i>{int(time.mktime(time.strptime(since, '%Y-%m-%d')))}"
        except ValueError:
            pass

    def run():
        d = _get_json("hackernews", "https://hn.algolia.com/api/v1/search", params, get=get) or {}
        out = []
        for h in d.get("hits") or []:
            hn = f"https://news.ycombinator.com/item?id={h.get('objectID')}"
            url = h.get("url") or hn
            if str(url).startswith("http") and h.get("title"):
                out.append(_item(h["title"], url, "Hacker News", h.get("created_at"),
                                 f"{h.get('points') or 0} points, {h.get('num_comments') or 0} comments on Hacker News",
                                 _host(url) if h.get("url") else "Hacker News"))
        return out
    return _cached(("hn", q, params.get("numericFilters", "")), run)


def archive(q, get=None):
    """Internet Archive's advanced search: books, reports, papers and saved media matching the words."""
    params = [("q", q), ("fl[]", "identifier"), ("fl[]", "title"), ("fl[]", "date"), ("fl[]", "description"),
              ("rows", "8"), ("output", "json")]

    def run():
        d = _get_json("archive", "https://archive.org/advancedsearch.php", params, get=get) or {}
        out = []
        for doc in ((d.get("response") or {}).get("docs") or []):
            ident = doc.get("identifier")
            desc = doc.get("description")
            desc = " ".join(desc) if isinstance(desc, list) else desc
            if ident and doc.get("title"):
                out.append(_item(doc["title"], f"https://archive.org/details/{ident}", "Internet Archive", doc.get("date"),
                                 re.sub(r"<[^>]+>", " ", str(desc or "")), "Internet Archive"))
        return out
    return _cached(("archive", q), run)


def instant_answer(q, get=None):
    """The DuckDuckGo Instant Answer API (official, keyless): an encyclopedia-style summary and related topics."""
    def run():
        d = _get_json("ddg-instant", "https://api.duckduckgo.com/", {"q": q, "format": "json", "no_html": 1, "skip_disambig": 1},
                      get=get) or {}
        out = []
        if d.get("AbstractText") and str(d.get("AbstractURL") or "").startswith("http"):
            img = str(d.get("Image") or "")
            img = ("https://duckduckgo.com" + img) if img.startswith("/") else img
            out.append(_item(d.get("Heading") or q, d["AbstractURL"], "DuckDuckGo Instant Answer", snippet=d["AbstractText"],
                             publisher=d.get("AbstractSource") or _host(d["AbstractURL"]), thumbnail=img))
        for t in (d.get("RelatedTopics") or [])[:4]:
            if isinstance(t, dict) and t.get("Text") and str(t.get("FirstURL") or "").startswith("http"):
                out.append(_item(t["Text"].split(" - ")[0], t["FirstURL"], "DuckDuckGo Instant Answer", snippet=t["Text"]))
        return out
    return _cached(("ddg-ia", q), run)


_REDDIT_TOKEN = {"token": "", "until": 0.0}


def reddit(q, w=None, token_fn=None, get=None):
    """The question searched across all of Reddit through the app's own Reddit API access (owner, 28 Nov: "the user's
    query is searched across reddit"): posts, newest relevant first inside the period, each with its subreddit, its
    text and its picture."""
    from . import providers, social
    if OFFLINE and get is None:
        return []
    try:
        cid, secret, ua = social.credentials()
    except providers.ProviderError:                # no Reddit app configured: this source is simply absent
        return []
    if not ready("reddit"):
        return []
    days = (w or {}).get("days") or 0
    t = "day" if 0 < days <= 1 else "week" if 0 < days <= 7 else "month" if 0 < days <= 31 else "year" if 0 < days <= 366 else "all"

    def run():
        try:
            if time.time() >= _REDDIT_TOKEN["until"]:
                _REDDIT_TOKEN.update(token=(token_fn or social._token)(cid, secret, ua), until=time.time() + 3000)
            d = (get or social._get)(_REDDIT_TOKEN["token"], ua, "/search", {"q": q, "sort": "relevance", "t": t, "limit": 12,
                                                                             "type": "link"})
        except providers.ProviderError as e:
            record("reddit", False, "refused" if re.search(r"(?i)rate|401|refused", str(e)) else "error", str(e))
            return []
        except Exception as e:                     # social._Skip and the like: an odd answer, not a refusal
            record("reddit", False, "error", str(e))
            return []
        record("reddit", True)
        out = []
        for p in social._posts(d):
            media = social.post_media(p)
            pic = next((m.get("thumb") or m.get("url") for m in media if m.get("type") in ("image", "video", "link")), "")
            out.append(_item(p.get("title"), "https://www.reddit.com" + p["permalink"], "Reddit search",
                             time.strftime("%Y-%m-%d", time.gmtime(float(p.get("created_utc") or 0))) if p.get("created_utc") else "",
                             p.get("selftext") or f"{p.get('score', 0)} points, {p.get('num_comments', 0)} comments",
                             f"Reddit r/{p.get('subreddit')}", pic))
        return out
    return _cached(("reddit", q, t), run)


_THREAD = re.compile(r"(?i)reddit\.com/r/[^/]+/comments/([a-z0-9]{1,12})\b")


def reddit_thread(url, chars=2000, get=None, token_fn=None):
    """(6 Dec, owner: "can you search reddit as part of the standard web search?") A Reddit post's own text and its top
    comments, read through the app's Reddit API access, since Reddit refuses a plain page read. "" when there is no
    access, the address is not a thread, or Reddit does not answer."""
    from . import providers, social
    m = _THREAD.search(url or "")
    if not m or (OFFLINE and get is None):
        return ""
    try:
        cid, secret, ua = social.credentials()
    except providers.ProviderError:
        return ""
    if not ready("reddit"):
        return ""

    def run():
        try:
            if time.time() >= _REDDIT_TOKEN["until"]:
                _REDDIT_TOKEN.update(token=(token_fn or social._token)(cid, secret, ua), until=time.time() + 3000)
            d = (get or social._get)(_REDDIT_TOKEN["token"], ua, f"/comments/{m.group(1).lower()}",
                                     {"sort": "top", "limit": social.COMMENTS_PER_POST + 5, "depth": 1})
        except providers.ProviderError as e:
            record("reddit", False, "refused" if re.search(r"(?i)rate|401|refused", str(e)) else "error", str(e))
            return ""
        except Exception as e:
            record("reddit", False, "error", str(e))
            return ""
        record("reddit", True)
        if not isinstance(d, list) or len(d) < 2:
            return ""
        post = next((c.get("data") or {} for c in ((d[0] or {}).get("data") or {}).get("children") or []), {})
        parts = [" ".join(str(post.get("selftext") or "").split())[:700]]
        said = []
        for ch in ((d[1] or {}).get("data") or {}).get("children") or []:
            c = ch.get("data") or {}
            body = " ".join(str(c.get("body") or "").split())
            if ch.get("kind") != "t1" or not body or body in ("[deleted]", "[removed]") or c.get("author") == "AutoModerator" or c.get("stickied"):
                continue
            said.append(f"- {body[:400]}")
            if len(said) >= social.COMMENTS_PER_POST:
                break
        if said:
            parts += ["Top comments:"] + said
        text = "\n".join(p for p in parts if p)
        return text[:chars].rsplit(" ", 1)[0] if len(text) > chars else text
    return _cached(("reddit_thread", m.group(1).lower()), run)


# ---- key slots (off until the person adds a key to .env) ----------------------------------------------------------------
# (28 Nov) the owner's .env names them BRAVE_API_KEY and MARGINALIA_API_KEY; the first names are read too
def _key(*names):
    return next((os.environ.get(n, "").strip().strip('"') for n in names if os.environ.get(n, "").strip()), "")


def brave_key():
    return _key("BRAVE_API_KEY", "BRAVE_SEARCH_KEY")


def marginalia_key():
    return _key("MARGINALIA_API_KEY", "MARGINALIA_KEY")


def keys():
    return {"marginalia": bool(marginalia_key()), "brave": bool(brave_key())}


def marginalia(q, get=None):
    key = marginalia_key()
    if not key:
        return []

    def run():
        d = _get_json("marginalia", "https://api2.marginalia-search.com/search", {"query": q, "count": 10},
                      headers={"API-Key": key}, get=get) or {}
        if isinstance(d, dict) and _REFUSAL.search(str(d.get("error") or d.get("message") or "")):
            record("marginalia", False, "refused", str(d.get("error") or d.get("message"))[:120])   # a quota answer with 200
            return []
        return [_item(r.get("title"), r.get("url"), "Marginalia", snippet=r.get("description")) for r in (d.get("results") or [])
                if str(r.get("url") or "").startswith("http")]
    return _cached(("marginalia", q), run)


def brave(q, w=None, get=None):
    key = brave_key()
    if not key:
        return []
    days = (w or {}).get("days") or 0
    params = {"q": q, "count": 10}
    fresh = "pd" if 0 < days <= 1 else "pw" if 0 < days <= 7 else "pm" if 0 < days <= 31 else "py" if 0 < days <= 366 else ""
    if fresh:
        params["freshness"] = fresh

    def run():
        d = _get_json("brave-api", "https://api.search.brave.com/res/v1/web/search", params,
                      headers={"X-Subscription-Token": key, "Accept": "application/json"}, get=get) or {}
        return [_item(r.get("title"), r.get("url"), "Brave Search API", r.get("page_age") or "", re.sub(r"<[^>]+>", "", str(r.get("description") or "")),
                      thumbnail=(r.get("thumbnail") or {}).get("src") or "")
                for r in ((d.get("web") or {}).get("results") or []) if str(r.get("url") or "").startswith("http")]
    return _cached(("brave", q, fresh), run)


def general(q, w=None):
    """The open web without the search service: the key slots first (when keys exist), then Wiby."""
    return brave(q, w) + marginalia(q) + wiby(q)
