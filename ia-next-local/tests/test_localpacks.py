"""IA Next Local's own data packs (owner, 28 Nov 2026, goal parts 2 and 3: Men's Health "in exactly the same manner as
the other industry and AI data packs", and FinTech). The packs answer at the HiC call layer, so every part of IA Next
that reads packs sees them. Nothing here reaches the network: the readers are fed canned feed and API bodies."""
import json

from ia_next import hic, localpacks, packsocial, routing


def test_both_packs_are_declared_with_sources_and_subreddits():
    localpacks.reset()
    assert localpacks.names() == {"mens_health": "Men's Health", "fintech": "FinTech"} or \
        {"mens_health", "fintech"} <= set(localpacks.names())
    assert len(localpacks.source_ids("mens_health")) >= 100 and len(localpacks.source_ids("fintech")) >= 100
    subs = localpacks.subreddits()
    assert "tressless" in [s["name"] for s in subs["mens_health"]] and "fintech" in [s["name"] for s in subs["fintech"]]
    kinds = {s["kind"] for s in localpacks.load()["sources"].values()}
    assert kinds <= {"rss", "static_url", "api", "news_query", "youtube_channel", "news_sites"}
    # (28 Nov) like HiC's packs: subreddits from HiC's Suggest from goal (Men's Health filtered to its focus areas) and
    # YouTube channels resolved and checked on YouTube
    assert len(subs["mens_health"]) >= 15 and len(subs["fintech"]) >= 25
    assert all(s.get("focus") for s in localpacks.load()["packs"]["mens_health"]["subreddits"])
    for pid in ("mens_health", "fintech"):
        chans = [s for s in localpacks.load()["sources"].values() if s["kind"] == "youtube_channel" and pid in s["packs"]]
        assert len(chans) >= 15 and all(c["url"].startswith("https://www.youtube.com/feeds/videos.xml?channel_id=UC") for c in chans)
    assert all(s.get("url", "").startswith("http") for s in localpacks.load()["sources"].values())


def test_the_packs_join_hic_packs_words_rules_and_reddit():
    assert hic.PACKS["mens_health"] == "Men's Health" and hic.PACKS["fintech"] == "FinTech"
    assert "mens_health" in routing.RULES and "fintech" in routing.RULES
    assert packsocial.subreddits("mens_health") and packsocial.subreddits("fintech")
    assert "mens_health" in hic.quick_packs("hair loss treatments men are buying online")
    assert "fintech" in hic.quick_packs("stablecoin payments and open banking in 2026")


def test_every_pack_can_be_picked_from_a_request_and_searched_on_youtube():
    # 28 Nov pack audit: Academic and Social Listening had no words, so the plan card never picked them
    from ia_next import youtube
    assert "academic" in hic.quick_packs("what peer reviewed journals say about AI tutoring")
    assert "social_listening" in hic.quick_packs("social media sentiment about the new iPhone")
    assert "social_listening" not in hic.quick_packs("research AI shopping assistants, use YouTube too")
    assert set(hic.PACKS) <= set(hic.PACK_WORDS) and set(hic.PACKS) <= set(youtube.PACK_WORDS)


def test_every_pack_route_answers_on_this_machine_and_nothing_goes_to_hic(monkeypatch):
    """3 Dec (owner): HiC restarting made Higher Ed, Retail and 15 more packs vanish from the panel. The pack list, each
    pack's sources, the source catalogue and search are answered here from the copied registry; HiC is never asked."""
    def forward(*a, **k):
        raise AssertionError("a pack route went to HiC")
    got = localpacks.intercept("GET", "/api/source-packs", 10, {}, forward)
    ids = [p["id"] for p in got["packs"]]
    assert {"higher_ed", "retail", "fundraising", "healthcare", "ai_trends", "mens_health", "fintech"} <= set(ids)
    assert len(ids) == len(localpacks.registry()["packs"]) + len(localpacks.load()["packs"]) >= 19
    kinds = [p["kind"] for p in got["packs"]]
    assert kinds == sorted(kinds, key=lambda k: k != "industry")                 # industries first, as HiC listed them
    assert all(p["sourceCount"] > 0 for p in got["packs"])
    retail = localpacks.intercept("GET", "/api/source-packs/retail", 10, {}, forward)
    assert retail["sourceIds"] == localpacks.source_ids("retail") and len(retail["sourceIds"]) > 100
    assert localpacks.intercept("GET", "/api/source-packs/fintech", 10, {}, forward)["sourceIds"] == localpacks.source_ids("fintech")
    cats = localpacks.intercept("GET", "/api/sources", 10, {}, forward)["categories"]
    assert sum(len(c["sources"]) for c in cats.values()) == len(localpacks.all_sources())
    hic_rss = next(s for s in localpacks.source_ids("higher_ed") if localpacks.all_sources()[s]["kind"] == "rss")
    mine = next(s for s in localpacks.source_ids("mens_health") if localpacks.load()["sources"][s]["kind"] == "rss")
    monkeypatch.setattr(localpacks, "search_sources", lambda ids, q, limit: {i: {"source": i, "items": [{"title": i}]} for i in ids})
    out = localpacks.intercept("GET", "/api/multi-search", 10, {"params": {"q": "enrollment", "sources": f"{hic_rss},{mine}"}}, forward)
    assert [r["items"][0]["title"] for r in out["results"]] == [hic_rss, mine]


def test_hics_connector_kinds_are_read_here(monkeypatch):
    """HiC's REST sources (address, query and limit parameters, results path), CKAN and Socrata portals, read with
    HiC's method on this machine."""
    import json as _json
    reg = localpacks.all_sources()
    assert all(s.get("url") or s.get("domain") or s.get("base_url") for s in reg.values()
               if s.get("kind") in ("rss", "rest", "ckan", "socrata", "static_url"))      # every readable source has an address
    t = localpacks.rest_template({"base_url": "https://api.example.org/search", "params": {"sort": "new"},
                                  "query_param": "query", "limit_param": "n"}, 3)
    assert t.startswith("https://api.example.org/search?") and "query={q}" in t and "n=10" in t and "sort=new" in t
    assert "cat:cs.AI" in localpacks.rest_template({"base_url": "http://export.arxiv.org/api/query"}, 3, "arxiv_cs_ai")
    asked = []

    def fake_get(url):
        asked.append(url)
        if "hn.example" in url:
            return 200, _json.dumps({"hits": [{"title": "Student loans story", "url": "https://n.example/a", "created_at": "2026-12-01T10:00:00Z"}]}).encode(), "application/json"
        if "package_search" in url:
            return 200, _json.dumps({"result": {"results": [{"name": "enrolments", "title": "Enrolments", "notes": "By school."}]}}).encode(), ""
        if "socrata.com" in url:
            return 200, _json.dumps({"results": [{"resource": {"name": "School report cards", "updatedAt": "2026-11-02T00:00:00Z"},
                                                  "link": "https://data.example.gov/d/abcd"}]}).encode(), ""
        return 404, b"", ""
    monkeypatch.setattr(localpacks, "_get", fake_get)
    hn = localpacks._rest_items({"base_url": "https://hn.example/api/search", "query_param": "query", "results_path": "hits"}, "student loans", 3)
    assert hn[0]["url"] == "https://n.example/a" and hn[0]["date"].startswith("2026-12-01") and "query=student+loans" in asked[-1]
    ck = localpacks._ckan_items({"base_url": "https://catalog.example.gov/api/3/action/package_search"}, "enrolment", 3)
    assert ck[0]["url"] == "https://catalog.example.gov/dataset/enrolments"
    so = localpacks._socrata_items({"domain": "data.example.gov"}, "schools", 3)
    assert so[0]["title"] == "School report cards" and "domains=data.example.gov" in asked[-1]


FEED = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Urology Times</title>
<item><title>New data on finasteride and hair loss</title><link>https://example.org/a</link><pubDate>Mon, 24 Nov 2026 10:00:00 GMT</pubDate><description>Study of 400 men.</description></item>
<item><title>Prostate screening guidance</title><link>https://example.org/b</link><pubDate>Fri, 21 Nov 2026 10:00:00 GMT</pubDate><description>Guidance.</description></item>
</channel></rss>"""


def test_a_feed_is_read_and_ranked_by_the_question(monkeypatch):
    localpacks._FEEDS.clear()
    monkeypatch.setattr(localpacks, "_get", lambda url: (200, FEED, "application/rss+xml"))
    sid = next(s for s in localpacks.source_ids("mens_health") if localpacks.load()["sources"][s]["kind"] == "rss")
    res = localpacks.read_source(sid, "finasteride hair loss", limit=2)
    assert res["items"][0]["title"].startswith("New data on finasteride") and res["local"] is True


def test_trigger_terms_flag_and_lift_an_item_and_duplicates_go(monkeypatch):
    # the instructions file's ingestion notes: keyword triggers, and de-dupe by (source domain, canonical title)
    feed = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Feed</title>
<item><title>Men's grooming trends this winter</title><link>https://www.example.org/a</link><pubDate>Tue, 25 Nov 2026 10:00:00 GMT</pubDate></item>
<item><title>Topical finasteride wins FDA approval</title><link>https://www.example.org/b?utm=1</link><pubDate>Mon, 24 Nov 2026 10:00:00 GMT</pubDate></item>
<item><title>Topical Finasteride Wins FDA Approval</title><link>https://example.org/b</link><pubDate>Mon, 24 Nov 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""
    localpacks._FEEDS.clear()
    monkeypatch.setattr(localpacks, "_get", lambda url: (200, feed, "application/rss+xml"))
    sid = next(s for s in localpacks.source_ids("mens_health") if localpacks.load()["sources"][s]["kind"] == "rss")
    res = localpacks.read_source(sid, "men's health news", limit=5)
    assert res["items"][0]["title"] == "Topical finasteride wins FDA approval"
    assert set(res["items"][0]["flags"]) >= {"fda approval", "finasteride"}
    assert len(res["items"]) == 2                                       # the same story twice is one item
    assert "phase 3" in localpacks.triggers_for(sid)


def test_a_story_two_independent_outlets_carry_is_marked_and_comes_first():
    # the instructions file: "anything that appears in 2+ independent feeds within 24 hours is almost certainly a real event"
    results = {
        "a": {"source": "BioPharma Dive", "items": [
            {"title": "Quarterly earnings roundup for pharma", "url": "https://www.biopharmadive.com/x", "date": "2026-11-25"},
            {"title": "FDA approves topical finasteride spray for male pattern hair loss", "url": "https://www.biopharmadive.com/y", "date": "2026-11-25"}]},
        "b": {"source": "Fierce Pharma", "items": [
            {"title": "FDA approves first topical finasteride spray for hair loss", "url": "https://www.fiercepharma.com/z", "date": "2026-11-26"}]},
        "c": {"source": "BioPharma Dive again", "items": [
            {"title": "FDA approves topical finasteride spray for male pattern hair loss", "url": "https://biopharmadive.com/y2", "date": "2026-11-25"}]},
        "d": {"source": "Old news", "items": [
            {"title": "FDA approves topical finasteride spray for hair loss", "url": "https://old.example.com/q", "date": "2026-10-01"}]}}
    localpacks.corroborate(results)
    first = results["a"]["items"][0]
    assert first["title"].startswith("FDA approves topical") and "Fierce Pharma" in first["corroborated_by"]
    assert "corroborated" in first["flags"] and "Old news" not in first["corroborated_by"]      # a month apart: not one event
    assert "BioPharma Dive" not in results["c"]["items"][0].get("corroborated_by", [])           # same outlet: not independent
    assert not results["a"]["items"][1].get("corroborated_by")
    sales = {"m": {"source": "Men's Health", "items": [{"title": "Black Friday Dress Shoe Sale: Our Editor-Tested Favorites Are Up to 64% Off",
                                                        "url": "https://www.menshealth.com/a", "date": "2026-11-27"}]},
             "g": {"source": "GQ", "items": [{"title": "The Gap Black Friday Sale Is a Holiday Miracle", "url": "https://www.gq.com/b",
                                              "date": "2026-11-27"}]}}
    localpacks.corroborate(sales)                                   # two different sales are not one event (live, 28 Nov)
    assert not sales["m"]["items"][0].get("corroborated_by")


def test_a_pack_whose_sources_give_nothing_reads_its_subreddits_into_the_index():
    # 28 Nov pack audit: Social Listening's Reddit feeds time out from this machine; its subreddits are read through
    # IA Next's own Reddit access instead
    from ia_next import packindex
    seen = {}

    def search(pid, query, limit):
        seen.update(pid=pid, query=query)
        return [{"url": "https://www.reddit.com/r/socialmedia/comments/1/x", "title": "Brands chase TikTok sentiment",
                 "text": "Post text", "subreddit": "socialmedia", "date": "2026-11-26"}], {}
    n = packindex.reddit_fill("social_listening", "social media", search=search)
    assert n == 1 and seen == {"pid": "social_listening", "query": "social media"}
    got = packindex.search(["social_listening"], "TikTok sentiment")
    assert got and got[0]["publisher"] == "Reddit r/socialmedia"


def test_research_apis_are_parsed(monkeypatch):
    ct = {"studies": [{"protocolSection": {"identificationModule": {"nctId": "NCT01", "briefTitle": "Topical finasteride"},
                                           "statusModule": {"overallStatus": "RECRUITING", "lastUpdatePostDateStruct": {"date": "2026-11-20"}},
                                           "descriptionModule": {"briefSummary": "A trial."}}}]}
    epmc = {"resultList": {"result": [{"title": "Minoxidil review", "doi": "10.1/x", "firstPublicationDate": "2026-11-01",
                                       "journalTitle": "JAAD", "authorString": "Lee A"}]}}
    cross = {"message": {"items": [{"title": ["Stablecoin runs"], "DOI": "10.2/y", "URL": "https://doi.org/10.2/y",
                                    "published": {"date-parts": [[2026, 11, 3]]}, "container-title": ["J Fin"]}]}}
    fr = {"results": [{"title": "Open banking rule", "html_url": "https://www.federalregister.gov/d/1", "publication_date": "2026-11-12",
                       "agencies": [{"name": "CFPB"}], "abstract": "Rule."}]}
    esearch = {"esearchresult": {"idlist": ["111"]}}
    esummary = {"result": {"111": {"title": "TRT outcomes", "sortpubdate": "2026/11/10 00:00", "fulljournalname": "J Urol", "authors": []}}}
    atom = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Payments paper</title>
<link href="http://arxiv.org/abs/1"/><updated>2026-11-15T00:00:00Z</updated><summary>Abstract.</summary></entry></feed>"""
    bodies = {"clinicaltrials.gov": json.dumps(ct).encode(), "europepmc": json.dumps(epmc).encode(),
              "crossref.org": json.dumps(cross).encode(), "federalregister.gov": json.dumps(fr).encode(),
              "esearch": json.dumps(esearch).encode(), "esummary": json.dumps(esummary).encode(), "arxiv.org": atom}

    def get(url):
        for k, b in bodies.items():
            if k in url:
                return 200, b, "application/json"
        return 404, b"", ""
    monkeypatch.setattr(localpacks, "_get", get)
    assert localpacks._api_items("https://clinicaltrials.gov/api/v2/studies?query.term={q}", "finasteride")[0]["url"].endswith("NCT01")
    assert localpacks._api_items("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&format=json", "minoxidil")[0]["title"] == "Minoxidil review"
    assert localpacks._api_items("https://api.crossref.org/works?query={q}", "stablecoin")[0]["date"].startswith("2026-11")
    assert localpacks._api_items("https://www.federalregister.gov/api/v1/documents.json?conditions%5Bterm%5D={q}", "open banking")[0]["title"] == "Open banking rule"
    pm = localpacks._api_items("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term={q}&retmode=json", "trt")
    assert pm and pm[0]["url"] == "https://pubmed.ncbi.nlm.nih.gov/111/"
    ax = localpacks._api_items("https://export.arxiv.org/api/query?search_query=all:{q}", "payments")
    assert ax and ax[0]["title"] == "Payments paper"


def test_blocked_publishers_come_back_through_google_news_with_their_own_names(monkeypatch):
    # owner, 28 Nov: "use legitimate routes" for the publishers that answer 403 to this machine
    from ia_next import localpacks
    srcs = localpacks.load()["sources"]
    batches = [s for s in srcs.values() if s.get("kind") == "news_sites"]
    hosts = {x["host"] for s in batches for x in s["sites"]}
    assert len(batches) >= 10 and {"finextra.com", "fiercepharma.com", "consumerfinance.gov"} <= hosts
    assert all(len(s["sites"]) <= 6 and "when%3A90d" in s["url"] for s in batches)
    feed = ('<rss><channel><item><title>PNC launches stablecoin payments</title><link>https://news.google.com/rss/articles/a</link>'
            '<pubDate>Mon, 10 Nov 2026 10:00:00 GMT</pubDate><source url="https://www.finextra.com">Finextra Research</source></item>'
            '<item><title>Unrelated site story</title><link>https://news.google.com/rss/articles/b</link>'
            '<pubDate>Mon, 10 Nov 2026 10:00:00 GMT</pubDate><source url="https://other.example">Other</source></item></channel></rss>')
    asked = []

    def get(url):
        asked.append(url)
        return 200, feed.encode(), "application/rss+xml"
    monkeypatch.setattr(localpacks, "_get", get)
    localpacks._FEEDS.clear()
    s = {"name": "FinTech publishers", "url": batches[0]["url"], "sites": [{"host": "finextra.com", "name": "Finextra"}]}
    got = localpacks._site_items(s, "stablecoin payments")
    assert [i["publisher"] for i in got] == ["Finextra Research"] and "site%3Afinextra.com" in asked[0]


def test_gdelt_is_paced_cached_and_paused_after_a_429(monkeypatch):
    from ia_next import localpacks
    calls = []
    monkeypatch.setattr(localpacks.time, "sleep", lambda s: None)
    localpacks._GDELT.update(next=0.0, pause_until=0.0, cache={})
    body = b'{"articles": [{"url": "https://news.example/a", "title": "Stablecoin rules", "seendate": "20261127T101500Z", "domain": "news.example"}]}'
    monkeypatch.setattr(localpacks, "_get", lambda url: (calls.append(url), (200, body, "application/json"))[1])
    url = localpacks.load()["sources"]["gdelt_doc"]["url"]
    first = localpacks._api_items(url, "stablecoin payments")
    assert first[0]["date"] == "2026-11-27" and first[0]["publisher"] == "news.example"
    assert localpacks._api_items(url, "stablecoin payments") == first and len(calls) == 1      # cached
    monkeypatch.setattr(localpacks, "_get", lambda url: (calls.append(url), (429, b"", ""))[1])
    localpacks._GDELT.update(next=0.0)
    assert localpacks._api_items(url, "open banking rules") == [] and localpacks._GDELT["pause_until"] > localpacks.time.time()
    n = len(calls)
    assert localpacks._api_items(url, "another question") == [] and len(calls) == n                # paused: not asked
