"""Web search that stays up (owner, 28 Nov 2026): provider health with cooldowns, engines skipped while they cool down,
a cache, the keyless sources (Wiby, Hacker News, Internet Archive, DuckDuckGo Instant Answer, Reddit site-wide), the key
slots, and web answers the model cannot rewrite. Nothing reaches the network: each source gets a canned fetcher."""
from ia_next import agent, websources


class R:
    def __init__(self, data, status=200, text=""):
        self._d, self.status_code, self.text = data, status, text

    def json(self):
        return self._d


def test_a_refusal_cools_a_provider_down_and_it_comes_back():
    websources.record("wiby", False, "refused", "HTTP 429", now=1000)
    assert not websources.ready("wiby", now=1010) and websources.ready("wiby", now=1046)        # 45 s first
    websources.record("wiby", False, "refused", "HTTP 429", now=1050)
    assert not websources.ready("wiby", now=1050 + 599) and websources.ready("wiby", now=1050 + 601)   # then 10 min
    websources.record("wiby", True, now=2000)
    assert websources.ready("wiby", now=2000)
    assert websources.classify(403) == "refused" and websources.classify(200, "Please solve this CAPTCHA") == "refused"


def test_the_search_service_asks_only_engines_that_are_not_cooling_down():
    websources.searx_report({"unresponsive_engines": [["brave", "too many requests"], ["duckduckgo", "CAPTCHA"]]})
    assert "brave" not in websources.searx_engines() and "duckduckgo" not in websources.searx_engines()
    assert "startpage" in websources.searx_engines()
    websources.searx_report({"unresponsive_engines": [[e, "CAPTCHA"] for e in websources.SEARX_GENERAL]})
    from ia_next import webanswer
    assert webanswer.searx("Shopify earnings", None) == []                 # every engine cooling down: not asked at all


def test_keyless_sources_parse_into_one_shape_and_are_cached():
    calls = []

    def get(url, **kw):
        calls.append(url)
        if "wiby" in url:
            return R([{"URL": "https://example.org/a", "Title": "Shopify history", "Snippet": "A page."}])
        if "algolia" in url:
            return R({"hits": [{"objectID": "1", "title": "Shopify Q3 results", "url": "https://news.example/q3", "points": 120,
                                "num_comments": 40, "created_at": "2026-11-05T10:00:00Z"}]})
        if "archive.org" in url:
            return R({"response": {"docs": [{"identifier": "shop-report", "title": "Shopify annual report", "date": "2025-02-01T00:00:00Z"}]}})
        return R({"Heading": "Shopify", "AbstractText": "Shopify Inc. is a Canadian e-commerce company.", "AbstractURL": "https://en.wikipedia.org/wiki/Shopify",
                  "AbstractSource": "Wikipedia", "Image": "/i/shopify.png", "RelatedTopics": [{"Text": "Shopify Plus - enterprise plan", "FirstURL": "https://duckduckgo.com/Shopify_Plus"}]})
    w = websources.wiby("Shopify", get=get)
    h = websources.hackernews("Shopify", get=get)
    a = websources.archive("Shopify", get=get)
    d = websources.instant_answer("Shopify", get=get)
    assert w[0]["via"] == "Wiby (wiby.me)" and w[0]["publisher"] == "example.org"
    assert h[0]["url"] == "https://news.example/q3" and h[0]["date"] == "2026-11-05" and "120 points" in h[0]["snippet"]
    assert a[0]["url"] == "https://archive.org/details/shop-report" and a[0]["publisher"] == "Internet Archive"
    assert d[0]["publisher"] == "Wikipedia" and d[0]["thumbnail"] == "https://duckduckgo.com/i/shopify.png" and len(d) == 2
    n = len(calls)
    websources.wiby("Shopify", get=get)
    assert len(calls) == n                                                    # cached


def test_reddit_is_searched_site_wide_through_the_apps_own_access(monkeypatch):
    from ia_next import social
    monkeypatch.setattr(social, "credentials", lambda: ("id", "secret", "ua"))
    seen = {}

    def get(token, ua, path, params):
        seen.update(path=path, params=params, token=token)
        return {"data": {"children": [{"kind": "t3", "data": {"title": "Finasteride after 6 months", "permalink": "/r/tressless/comments/x/",
                                                               "subreddit": "tressless", "created_utc": 1795800000, "selftext": "My results so far.",
                                                               "score": 50, "num_comments": 12}}]}}
    got = websources.reddit("finasteride results", {"days": 30}, token_fn=lambda *a: "tok", get=get)
    assert seen["path"] == "/search" and seen["params"]["t"] == "month" and seen["params"]["q"] == "finasteride results"
    assert got[0]["publisher"] == "Reddit r/tressless" and got[0]["url"] == "https://www.reddit.com/r/tressless/comments/x/"


def test_a_reddit_thread_in_a_web_answer_is_read_with_its_top_comments(monkeypatch):
    # (6 Dec, owner: "can you search reddit as part of the standard web search?") Reddit refuses a plain page read, so
    # the thread is read through the API: the post's text, then its top comments, AutoModerator and deleted ones left out
    from ia_next import social, webanswer
    monkeypatch.setattr(social, "credentials", lambda: ("id", "secret", "ua"))
    seen = {}

    def get(token, ua, path, params):
        seen["path"] = path

        def c(body, author="someone"):
            return {"kind": "t1", "data": {"body": body, "author": author}}
        return [{"data": {"children": [{"kind": "t3", "data": {"selftext": "Six months on finasteride, photos attached."}}]}},
                {"data": {"children": [c("Rules reminder.", "AutoModerator"), c("[deleted]"), c("Same here, shedding stopped by month four."),
                                       c("My dermatologist added minoxidil at month three.")]}}]
    got = websources.reddit_thread("https://www.reddit.com/r/tressless/comments/Ab12cd/six_months/", get=get, token_fn=lambda *a: "tok")
    assert seen["path"] == "/comments/ab12cd"
    assert got.startswith("Six months on finasteride") and "Top comments:\n- Same here, shedding stopped by month four." in got
    assert "Rules reminder" not in got and "[deleted]" not in got and "minoxidil" in got
    assert websources.reddit_thread("https://www.reddit.com/r/tressless/", get=get) == ""          # not a thread

    # in a web answer: a Reddit thread cut from the 24 items by stories many outlets carry still joins, and is read
    items = [{"title": f"Finasteride study{i:02d} findings{i:02d}", "url": f"https://news{i}.example/s{i}", "publisher": f"Outlet {i}",
              "date": "", "snippet": "", "via": "web search"} for i in range(30)]
    items.append({"title": "Finasteride after 6 months", "url": "https://www.reddit.com/r/tressless/comments/ab12cd/x/",
                  "publisher": "Reddit r/tressless", "date": "", "snippet": "My results so far.", "via": "Reddit search"})
    monkeypatch.setattr(webanswer, "gather", lambda q, w, news: list(items))
    monkeypatch.setattr(webanswer, "media", lambda *a, **k: [])
    monkeypatch.setattr(websources, "reddit_thread", lambda url, chars=2000: "My results so far.\nTop comments:\n- Shedding stopped.")
    sent = {}

    def call(model, system, messages, ledger, **kw):
        sent["user"], sent["system"] = messages[0]["content"], system
        return '{"stories": []}', None, None
    webanswer.answer("finasteride results", call=call)
    assert "Reddit r/tressless" in sent["user"] and "Top comments:\n- Shedding stopped." in sent["user"]
    assert "naming the subreddit" in sent["system"]


def test_key_slots_are_off_until_a_key_exists_and_read_their_api_when_it_does(monkeypatch):
    for k in ("BRAVE_SEARCH_KEY", "MARGINALIA_KEY", "BRAVE_API_KEY", "MARGINALIA_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert websources.brave("x", get=lambda *a, **k: 1 / 0) == [] and websources.marginalia("x", get=lambda *a, **k: 1 / 0) == []
    monkeypatch.setenv("BRAVE_API_KEY", "test-key")                           # the owner's name for it
    sent = {}

    def get(url, params=None, headers=None, **kw):
        sent.update(url=url, headers=headers, params=params)
        return R({"web": {"results": [{"url": "https://ir.shopify.com/q4", "title": "Shopify to report Q4 results", "description": "On <b>February 11</b>."}]}})
    got = websources.brave("Shopify earnings date", {"days": 7}, get=get)
    assert got[0]["url"] == "https://ir.shopify.com/q4" and got[0]["snippet"] == "On February 11." and sent["params"]["freshness"] == "pw"
    assert sent["headers"]["X-Subscription-Token"] == "test-key"
    monkeypatch.setenv("MARGINALIA_KEY", "m-key")
    quota = websources.marginalia("q", get=lambda *a, **k: R({"error": "Daily Limit Exceeded"}))
    assert quota == [] and not websources.ready("marginalia")                # a quota answer with 200 is a refusal


def test_a_web_answer_is_the_one_code_built_not_the_models_rewrite():
    state = {"trace": [{"tool": "web_search", "input": {"query": "EU AI Act"}, "output": {"answer": "1. The next deadline is 2 December 2026. [note, 22 Nov 2026](https://note.example/a)"}}]}
    out = agent.web_answers_are_codes("Yes. It has already passed (it is still ahead by about a week).", state)
    assert out.reply.startswith("1. The next deadline is 2 December 2026.")
    mixed = {"trace": state["trace"] + [{"tool": "start_research_report", "input": {}, "output": {"started": True}}]}
    from ia_next import hooks
    assert agent.web_answers_are_codes("A research report has started.", mixed) is hooks.ALLOW


def test_brave_calls_are_spaced_to_its_one_a_second_plan(monkeypatch):
    slept = []
    monkeypatch.setattr(websources.time, "sleep", lambda s: slept.append(s))
    websources._GAP.pop("next:brave-api", None)
    websources._pace("brave-api")
    websources._pace("brave-api")
    assert slept and 1.9 <= slept[-1] <= 2.0
