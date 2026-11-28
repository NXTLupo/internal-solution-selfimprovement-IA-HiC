"""Wikipedia through the MediaWiki API (owner, 28 Nov 2026: "include the wikipedia api free"): free, keyless, cached and
paced; a lookup in chat reads it beside the open web. No network: the API's answer is canned."""
from ia_next import webanswer, wikipedia

ANSWER = {"query": {"pages": [
    {"index": 2, "title": "Northeastern University – London", "extract": "A campus in London.", "revisions": [{"timestamp": "2026-10-01T10:00:00Z"}]},
    {"index": 1, "title": "Northeastern University", "extract": "Northeastern University is a private research university in Boston. Tuition is set each year.",
     "thumbnail": {"source": "https://upload.wikimedia.org/nu.jpg"}, "revisions": [{"timestamp": "2026-11-20T08:00:00Z"}]}]}}


class R:
    status_code = 200

    def json(self):
        return ANSWER


def test_search_returns_articles_best_first_with_their_opening_paragraphs():
    calls = []
    wikipedia._CACHE.clear()
    got = wikipedia.search("Northeastern University tuition", get=lambda url, **k: (calls.append(k["params"]), R())[1])
    assert [g["title"] for g in got] == ["Northeastern University", "Northeastern University – London"]
    assert got[0]["url"] == "https://en.wikipedia.org/wiki/Northeastern_University" and got[0]["date"] == "2026-11-20"
    assert got[0]["publisher"] == "Wikipedia" and got[0]["thumbnail"].startswith("https://upload.wikimedia.org/")
    assert calls[0]["generator"] == "search" and calls[0]["format"] == "json"
    wikipedia.search("Northeastern University tuition", get=lambda url, **k: (calls.append(1), R())[1])
    assert len(calls) == 1                                                           # cached


def test_a_lookup_reads_wikipedia_beside_the_web(monkeypatch):
    monkeypatch.setattr(webanswer, "searx", lambda q, w, news=False: [])
    monkeypatch.setattr(webanswer, "bing_news", lambda q, w: [])
    monkeypatch.setattr(webanswer, "google_news", lambda q, w: [])
    monkeypatch.setattr(wikipedia, "search", lambda q, limit=3, get=None: [{"title": "Northeastern University", "url": "https://en.wikipedia.org/wiki/Northeastern_University",
                                                                         "snippet": "Tuition is set each year.", "date": "2026-11-20", "publisher": "Wikipedia", "thumbnail": "", "via": "Wikipedia"}])
    got = webanswer.gather("tuition Northeastern University", None, False)
    assert got and got[0]["publisher"] == "Wikipedia"
    assert webanswer.gather("Northeastern news", {"days": 7, "since": "2026-11-21"}, True) == []   # news asks stay on dated feeds
