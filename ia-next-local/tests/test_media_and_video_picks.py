"""Pictures, thumbnails and media with web answers and Reddit posts, and YouTube videos chosen on the plan card before
anything is transcribed (owner, 28 Nov 2026). Nothing reaches the network: every fetch is a canned answer."""
import json

from ia_next import app as app_module
from ia_next import plan, secondbrain, social, store, studio, webanswer, youtube


def test_a_reddit_post_keeps_its_gallery_video_image_and_link_thumbnail():
    gallery = {"is_gallery": True, "gallery_data": {"items": [{"media_id": "a"}, {"media_id": "b"}]},
               "media_metadata": {"a": {"s": {"u": "https://preview.redd.it/a.jpg?width=800&amp;s=1"}, "p": [{"u": "https://preview.redd.it/a-s.jpg"}]},
                                  "b": {"s": {"u": "https://preview.redd.it/b.jpg"}}}}
    got = social.post_media(gallery)
    assert [m["type"] for m in got] == ["image", "image"] and got[0]["url"].endswith("width=800&s=1")      # &amp; unescaped
    video = {"secure_media": {"reddit_video": {"fallback_url": "https://v.redd.it/x/DASH_720.mp4"}},
             "preview": {"images": [{"source": {"url": "https://preview.redd.it/x.jpg"}, "resolutions": [{"url": "https://preview.redd.it/x-s.jpg"}]}]}}
    assert social.post_media(video)[0] == {"type": "video", "url": "https://v.redd.it/x/DASH_720.mp4", "thumb": "https://preview.redd.it/x-s.jpg"}
    image = {"url_overridden_by_dest": "https://i.redd.it/abc.png"}
    assert social.post_media(image)[0]["url"] == "https://i.redd.it/abc.png"
    link = {"url_overridden_by_dest": "https://www.youtube.com/watch?v=abc", "secure_media": {"oembed": {"thumbnail_url": "https://i.ytimg.com/vi/abc/hq.jpg"}}}
    assert social.post_media(link)[0]["type"] == "link"
    assert social.post_media(dict(image, promoted=True)) == []                    # an advertisement carries nothing
    assert social.post_media({"title": "text post", "thumbnail": "self"}) == []


def test_web_answers_bring_images_and_videos_without_ads(monkeypatch):
    class R:
        def __init__(self, rows):
            self.status_code, self._rows = 200, rows

        def json(self):
            return {"results": self._rows}

    def get(url, params=None, **kw):
        if params["categories"] == "images":
            return R([{"img_src": "https://cdn.example/fda-approval.jpg", "url": "https://news.example/fda", "title": "FDA approval"},
                      {"img_src": "https://ad.doubleclick.net/banner.jpg", "url": "https://ads.example/x", "title": "Ad"},
                      {"thumbnail_src": "//cdn.example/second.jpg", "url": "https://news.example/two", "title": "Second"}])
        return R([{"thumbnail": "https://i.ytimg.com/vi/v1/hqdefault.jpg", "url": "https://www.youtube.com/watch?v=v1",
                   "title": "Doctor explains finasteride", "length": "12:04"}])
    monkeypatch.setattr(webanswer.httpx, "get", get)
    got = webanswer.media("FDA approval of finasteride")
    assert [m["src"] for m in got if m["type"] == "image"] == ["https://cdn.example/fda-approval.jpg"]   # "Second" names nothing asked
    vid = [m for m in got if m["type"] == "video"][0]
    assert vid["duration"] == "12:04" and vid["url"].endswith("v=v1")


def test_icon_pictures_and_unrelated_results_are_left_out(monkeypatch):
    # 28 Nov, live page: "accessibility" and "armchair" icons and a video about aircraft came back for a minoxidil question
    class R:
        status_code = 200

        def __init__(self, rows):
            self._rows = rows

        def json(self):
            return {"results": self._rows}
    rows = [{"img_src": "https://cdn.jsdelivr.net/icons/accessibility.png", "url": "https://cdn.jsdelivr.net/x", "title": "minoxidil accessibility"},
            {"img_src": "https://cdn.example/armchair.jpg", "url": "https://shop.example/a", "title": "armchair"},
            {"img_src": "https://cdn.example/minox.jpg", "url": "https://clinic.example/m", "title": "Minoxidil before and after"}]
    monkeypatch.setattr(webanswer.httpx, "get", lambda url, params=None, **kw: R(rows if params["categories"] == "images" else []))
    assert [m["src"] for m in webanswer.media("minoxidil hair loss")] == ["https://cdn.example/minox.jpg"]


def test_shop_listing_pictures_are_left_out(monkeypatch):
    # 28 Nov, live page: six of eighteen pictures for a finasteride question were IndiaMART and online pharmacy listings
    class R:
        status_code = 200

        def __init__(self, rows):
            self._rows = rows

        def json(self):
            return {"results": self._rows}
    rows = [{"img_src": "https://img.example/1.jpg", "url": "https://www.indiamart.com/proddetail/minoxidil-finasteride-2857836686748.html", "title": "Minoxidil Finasteride"},
            {"img_src": "https://img.example/2.jpg", "url": "https://dir.indiamart.com/impcat/minoxidil-finasteride.html", "title": "Minoxidil finasteride"},
            {"img_src": "https://img.example/3.jpg", "url": "https://www.thehairfront.com/product/2-5mg-minoxidil-finasteride-1mg-capsules/", "title": "Minoxidil Finasteride Capsules"},
            {"img_src": "https://img.example/4.jpg", "url": "https://www.premiumrxdrugs.com/blog/minoxidil-vs-finasteride/", "title": "Minoxidil vs finasteride"},
            {"img_src": "https://img.example/5.jpg", "url": "https://www.msn.com/en-gb/news/other/hair-loss/ar-AA2i1BVh", "title": "Finasteride and hair loss"}]
    monkeypatch.setattr(webanswer.httpx, "get", lambda url, params=None, **kw: R(rows if params["categories"] == "images" else []))
    got = [m["url"] for m in webanswer.media("finasteride minoxidil news")]
    assert got == ["https://www.premiumrxdrugs.com/blog/minoxidil-vs-finasteride/", "https://www.msn.com/en-gb/news/other/hair-loss/ar-AA2i1BVh"]


def test_a_lookup_question_searches_its_subject_and_falls_back_to_the_news_feeds(monkeypatch):
    # 28 Nov, few-shot check: six of seventeen web examples came back empty (the search service's general engines
    # refused), and "When is Shopify's next earnings call?" was searched as "When Shopify s next earnings call"
    assert webanswer.topic("When is Shopify's next earnings call?") == "Shopify next earnings call"
    assert webanswer.topic("Quick lookup: how many stores does Ulta operate right now?") == "stores does Ulta operate"
    assert webanswer.topic("What did Target announce about generative AI at its investor day?").startswith("Target announce")
    assert webanswer.topic("What's the latest news on Walmart's AI shopping assistant?") == "Walmart AI shopping assistant"
    item = {"title": "Shopify to report Q4 results on February 11", "url": "https://news.example/shop", "publisher": "Reuters",
            "date": "2026-11-20", "snippet": ""}
    monkeypatch.setattr(webanswer, "searx", lambda q, w, news=False: [])
    monkeypatch.setattr(webanswer, "bing_news", lambda q, w: [item] if w is None else [])
    monkeypatch.setattr(webanswer, "google_news", lambda q, w: [])
    assert webanswer.gather("Shopify next earnings call", None, False) == [item]


def test_a_bing_news_item_keeps_its_picture(monkeypatch):
    feed = ('<rss><channel><item><title>New ED drug clears Phase 3</title><link>https://news.example/a</link>'
            '<pubDate>Thu, 27 Nov 2026 10:00:00 GMT</pubDate><News:Image>http://www.bing.com/th?id=OVF.abc&amp;pid=News</News:Image>'
            '</item></channel></rss>')

    class R:
        status_code, text = 200, feed
    monkeypatch.setattr(webanswer.httpx, "get", lambda *a, **k: R())
    item = webanswer._rss("https://www.bing.com/news/search?q=x&format=rss", "Bing News")[0]
    assert item["thumbnail"] == "https://www.bing.com/th?id=OVF.abc&pid=News"


def test_ten_videos_are_recommended_with_headline_run_time_and_thumbnail():
    results = [{"id": f"v{i}", "title": f"Hair loss video {i}", "channel": "Dr X", "duration": 300 + i} for i in range(14)]
    results.append({"id": "short", "title": "A short", "channel": "c", "duration": 20})
    got = youtube.candidates(["hair loss treatment"], None, 10, objective="hair loss", search=lambda q, n: results,
                             probe=lambda url: {"upload_date": "20261120"}, channel_videos=lambda p, q: [],
                             scores=lambda obj, texts: [1.0 - i / 100 for i in range(len(texts))])
    assert len(got) == 10 and got[0]["thumb"] == "https://i.ytimg.com/vi/v0/mqdefault.jpg"
    assert got[0]["duration"] == 300 and got[0]["date"] == "2026-11-20" and "short" not in [v["id"] for v in got]


def test_a_recent_period_searches_the_periods_uploads_with_the_subjects_words():
    # 28 Nov, live card: "Research how men are using ... from the last 30 days, using the Men's Health pack" was sent to
    # YouTube as written, relevance-ranked, and 39 of 40 videos were older than the period: the card offered none.
    # Now the subject's words go to YouTube with its own upload-date filter for the period
    req = "Research how men are using topical finasteride and oral minoxidil for hair loss, from the last 30 days, using the Men's Health pack"
    assert youtube.topic_query(req) == "men topical finasteride oral minoxidil hair loss"
    asked = []

    def search(q, n, within_days=None):
        asked.append((q, within_days))
        if within_days:
            return [{"id": "new1", "title": "Topical finasteride vs oral minoxidil: my results", "channel": "c", "duration": 600},
                    {"id": "junk", "title": "Morning hair routine", "channel": "c", "duration": 600}]
        return [{"id": f"old{i}", "title": f"Finasteride minoxidil explained {i}", "channel": "c", "duration": 600} for i in range(20)]
    dates = {"new1": "20261120"}
    w = {"since": "2026-10-29", "until": "2026-11-28", "days": 30}
    got = youtube.candidates(["men topical finasteride oral minoxidil hair loss"], w, 10, search=search,
                             probe=lambda url: {"upload_date": dates.get(url.rsplit("=", 1)[-1], "20240101")}, channel_videos=lambda p, q: [])
    assert [v["id"] for v in got] == ["new1"] and ("men topical finasteride oral minoxidil hair loss", 30) in asked
    assert not youtube._about("Morning hair routine", "men topical finasteride oral minoxidil hair loss")


def test_the_card_offers_videos_and_only_ticked_ones_go_to_the_run():
    offer = [{"id": "v1", "url": youtube.watch_url("v1"), "title": "A"}, {"id": "v2", "url": youtube.watch_url("v2"), "title": "B"}]
    got = plan.video_offer({"goal": "hair loss treatments"}, {"request": "Research hair loss treatments"},
                           find=lambda qs, w, n, objective, packs: offer if qs and objective else [])
    assert got == offer
    args = plan.apply_options("start_research_report", {"_video_offer": offer}, {"video_picks": ["v2", "nope"]})
    assert args["video_picks"] == ["v2"] and args["video_offered"] is True
    none = plan.apply_options("start_research_report", {"_video_offer": offer}, {})
    assert none["video_picks"] == [] and none["video_offered"] is True             # asked, nothing ticked: none is read


def test_videos_follow_the_research_period(monkeypatch):
    # owner: data stays current; a period the person names is always used, otherwise the last 30 days come first
    from ia_next import currency
    seen = {}

    def find(qs, w, n, objective, packs):
        seen["w"], seen["n"] = w, n
        return [{"id": "old", "date": "2026-09-30"}, {"id": "new", "date": currency.today().isoformat()}]
    got = plan.video_offer({}, {"request": "Research hair loss treatments"}, find=find)
    assert [v["id"] for v in got] == ["new", "old"] and seen["n"] == 20      # newest first; 90 days only to fill
    plan.video_offer({}, {"request": "Research hair loss treatments from the last 7 days"}, find=find)
    assert seen["n"] == 10 and seen["w"]["days"] <= 8                        # a named period is the period


def test_the_run_reads_only_the_picked_videos(monkeypatch):
    monkeypatch.setattr(store, "say", lambda *a, **k: None)
    asked = []

    def transcribe(url, whisper="auto", whisper_limit=0):
        asked.append((url, whisper_limit))
        return {"ok": url.endswith("v1"), "url": url, "text": "words " * 100, "title": "t", "channel": "c", "date": "", "duration": 600,
                "method": "captions", "reason": "no captions"}
    vids, rep = studio.picked_videos(["v1", "v2"], transcribe=transcribe)
    assert [v["url"] for v in vids] == [youtube.watch_url("v1")] and rep["picked"]["failed"][0]["id"] == "v2"
    assert asked[0][1] == youtube.MAX_SECONDS                                   # chosen videos may run up to two hours


def test_a_picked_video_outside_the_period_is_kept():
    # 28 Nov, live run: both picked videos were transcribed, then dropped as older than the run's window
    brief = {"window": {"since": "2026-08-31", "until": "2026-11-28", "days": 90}}
    picked = {"url": "https://www.youtube.com/watch?v=a", "date": "2026-05-19", "video": {"duration": 600},
              "requested": "YouTube, picked on the plan card"}
    current = [{"url": f"https://news.example/{i}", "date": "2026-11-20"} for i in range(12)]
    assert picked in studio.in_period(brief, current + [picked])


def test_no_other_route_reads_a_video_once_the_card_has_asked():
    # 28 Nov, third live run: a pack channel read a picked video and an unticked one before the picked step ran
    asked = {"video_offered": True, "video_picks": ["9sI-I_3xS9s"]}
    assert not studio.video_allowed(asked, "https://www.youtube.com/watch?v=QGF75EXUjV4")      # unticked
    assert not studio.video_allowed(asked, "https://www.youtube.com/watch?v=9sI-I_3xS9s")      # ticked: the picked step reads it
    assert studio.video_allowed(asked, "https://news.example/a")
    assert studio.video_allowed({}, "https://www.youtube.com/watch?v=QGF75EXUjV4")            # no card: as before


def test_sources_show_their_media_and_a_youtube_thumbnail():
    reddit = {"url": "https://www.reddit.com/r/x/1", "media": [{"type": "image", "url": "https://i.redd.it/a.jpg", "thumb": ""}]}
    assert secondbrain.source_media(reddit)[0]["url"] == "https://i.redd.it/a.jpg"
    yt = {"url": "https://www.youtube.com/watch?v=abc123def45"}
    assert secondbrain.source_media(yt)[0]["thumb"] == "https://i.ytimg.com/vi/abc123def45/mqdefault.jpg"
    assert secondbrain.source_media({"url": "https://news.example/a"}) == []


def test_the_start_button_accepts_lists_of_ticked_items():
    # 28 Nov: options were dict[str, str], so a card with a Library page ticked could not start
    body = app_module.PlanStart(skip=[], options={"library_picks": ["ev1", "ev2"], "video_picks": ["v1"], "period": "30"})
    assert app_module._card_option(body.options["library_picks"]) == ["ev1", "ev2"]
    assert app_module._card_option(body.options["period"]) == "30"


def test_the_upload_filter_covers_the_period():
    assert youtube.uploaded_filter(1) == "EgIIAg==" and youtube.uploaded_filter(7) == "EgIIAw=="
    assert youtube.uploaded_filter(30) == "EgIIBA==" and youtube.uploaded_filter(90) == "EgIIBQ==" and youtube.uploaded_filter(800) == ""


def test_a_research_runs_youtube_search_reads_the_periods_uploads_first(monkeypatch):
    asked = []

    def entries(q, n, within_days=None):
        asked.append(within_days)
        if within_days:
            return [{"id": "new1", "title": "Finasteride minoxidil results this month", "channel": "c", "duration": 600}]
        return [{"id": f"old{i}", "title": f"Finasteride minoxidil explained {i}", "channel": "c", "duration": 600} for i in range(10)]
    monkeypatch.setattr(youtube, "_search_entries", entries)
    monkeypatch.setattr(youtube, "_probe", lambda url: {"upload_date": "20261120" if url.endswith("new1") else "20240101"})
    monkeypatch.setattr(youtube, "transcript", lambda url, **k: {"ok": True, "url": url, "text": "words " * 200, "title": "t", "channel": "c"})
    w = {"since": "2026-10-29", "until": "2026-11-28", "days": 30}
    vids, rep = youtube.search("finasteride minoxidil", w, limit=1, scores=lambda o, t: [1.0] * len(t), objective="x")
    assert asked == [None, 30] and [v["url"] for v in vids] == [youtube.watch_url("new1")] and rep["uploaded_in_period"] == 1


def test_pictures_from_icon_stock_and_museum_engines_and_one_word_matches_are_left_out(monkeypatch):
    # 28 Nov, few-shot check: "Flask in the Shape of a Date (1st century)" from a museum collection for a Shopify earnings
    # question; icon sets and stock photos made up most of the image results
    class R:
        status_code = 200

        def __init__(self, rows):
            self._rows = rows

        def json(self):
            return {"results": self._rows}
    rows = [{"engine": "artic", "img_src": "https://img.example/a.jpg", "url": "https://www.artic.edu/a", "title": "Shopify next earnings"},
            {"engine": "lucide", "img_src": "https://img.example/b.jpg", "url": "https://lucide.example/b", "title": "Shopify earnings call"},
            {"engine": "bing images", "img_src": "https://img.example/c.jpg", "url": "https://news.example/c", "title": "Flask in the shape of a date"},
            {"engine": "bing images", "img_src": "https://img.example/d.jpg", "url": "https://news.example/d", "title": "Shopify earnings call preview"}]
    monkeypatch.setattr(webanswer.httpx, "get", lambda url, params=None, **kw: R(rows if params["categories"] == "images" else []))
    assert [m["url"] for m in webanswer.media("Shopify next earnings call")] == ["https://news.example/d"]


def test_a_reply_never_says_what_its_items_do_not_contain(monkeypatch):
    item = {"title": "Apple sets September event for the next iPhone release", "url": "https://news.example/i", "publisher": "Reuters",
            "date": "2026-11-20", "snippet": ""}
    dictionary = {"title": "RELEASE | English meaning - Cambridge Dictionary", "url": "https://dictionary.example/release",
                  "publisher": "", "date": "", "snippet": ""}
    monkeypatch.setattr(webanswer, "gather", lambda q, w, news: [dictionary, item])
    monkeypatch.setattr(webanswer, "media", lambda *a, **k: [])
    seen = {}

    def call(model, system, msgs, ledger, **kw):
        seen["items"] = msgs[0]["content"]
        return json.dumps({"stories": [{"text": "The provided items do not contain information about the release date.", "items": [1]}]}), None, None
    got = webanswer.answer("Google the release date of the next iPhone.", call=call)
    assert "Cambridge Dictionary" not in seen["items"]                       # a dictionary page is not about the question
    assert "do not contain" not in got["reply"] and "next iPhone release" in got["reply"]
