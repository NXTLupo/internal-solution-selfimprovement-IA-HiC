"""Owner, 28 Nov: a deck "from this engagement" with "No data pack" chosen offered five pack-channel videos (a rocket club,
a donor gala) for "trends in incoming student usage of AI", and "even if the industry data pack is selected, the videos
need to be relevant to the prompt request"."""
import json
import time

from ia_next import plan, youtube

DECK = ("Make a detailed slide deck in the NU brand from this engagement for [stakeholders of a university to understand "
        "trends in incoming student usage of AI as well as first year university students]")
CARD_FIVE = ["Meet the Student Club Sending Rockets Into Space", "Building Climate and Energy Resilience through Education Live Webcast",
             "USC President Surprises Crowd by Performing with Students", "Leadership Conversations 01/26 - Advancing Education in Complex Times",
             "Students celebrate being at 2026 USC Leslie and William McMorrow NAI Gala"]
# measured on this machine's embedding model (28 Nov), title against the request's subject
MEASURED = dict(zip(CARD_FIVE, [0.363, 0.280, 0.331, 0.277, 0.329]))
MEASURED.update({"First Year Students Move-In Day 2026": 0.507, "How College Freshmen Are Using ChatGPT": 0.524,
                 "Gen Z Students and AI: What Universities Need to Know": 0.664})


def _measured(obj, texts):
    return [MEASURED.get(t, 0.0) for t in texts]


def test_only_videos_that_fit_the_subject_are_kept_best_first():
    pool = [{"id": t[:8], "title": t} for t in MEASURED]
    got = [e["title"] for e in youtube.relevant("trends in incoming student usage of AI", pool, _measured)]
    assert got == ["Gen Z Students and AI: What Universities Need to Know", "How College Freshmen Are Using ChatGPT"]


def test_without_the_embedding_model_a_title_needs_two_of_the_subjects_words():
    pool = [{"id": "a", "title": "Meet the Student Club Sending Rockets Into Space"},
            {"id": "b", "title": "How first-year students use AI for homework"}]
    got = youtube.relevant("trends in incoming student usage of AI as well as first year university students", pool, lambda o, t: None)
    assert [e["id"] for e in got] == ["b"]


def test_a_packs_own_channel_is_held_to_the_same_test_as_a_search():
    pack = [{"id": f"p{i}", "title": t, "channel": "USC (Institution + Campaign for USC)", "duration": 0, "date": "2026-11-17"}
            for i, t in enumerate(CARD_FIVE)]
    found = [{"id": "s1", "title": "Gen Z Students and AI: What Universities Need to Know", "channel": "c", "duration": 600}]
    got = youtube.candidates(["incoming student usage AI"], None, 10, objective="trends in incoming student usage of AI",
                             search=lambda q, n: found, probe=lambda url: {"upload_date": "20261120", "duration": 600},
                             channel_videos=lambda p, q: pack, scores=_measured)
    assert [v["id"] for v in got] == ["s1"]                         # none of the card's five survives, with a pack or not


def test_the_offer_searches_the_subject_not_the_words_that_ordered_the_deck():
    seen = {}

    def find(qs, w, n, objective, packs):
        seen.update(qs=qs, objective=objective, packs=packs)
        return []
    plan.video_offer({}, {"request": DECK, "packs": []}, find=find, choices={"pack_choice": "none", "period": "1"})
    assert "deck" not in " ".join(seen["qs"]).lower() and "slide" not in seen["objective"].lower()
    assert seen["objective"].lower().startswith("trends in incoming student usage of ai")
    assert seen["packs"] == []                                      # "No data pack": no pack channel is searched
    plan.video_offer({}, {"request": DECK, "packs": []}, find=find, choices={"pack_choice": "only:higher_ed", "period": "1"})
    assert seen["packs"] == ["higher_ed"] and any(q.startswith("higher education") for q in seen["qs"])


def test_the_card_keeps_its_data_pack_choice_at_start():
    args = {"engagement_id": "", "source_ids": ["S1"]}
    kept = plan.apply_options("start_deck", args, {"pack_choice": "none"}, DECK.splitlines()[-1])
    assert kept["pack_choice"] == "none"
    assert plan._choice(kept, DECK) == ([], True)
    assert "pack_choice" not in plan.apply_options("start_deck", args, {"pack_choice": "none"})     # the old call lost it


def _plan_row(args, steps):
    pid = f"plan_test_{time.time_ns()}"
    plan._db().execute("INSERT INTO plans VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (pid, "", "", "start_deck", json.dumps(args), json.dumps({"request": DECK}), json.dumps(steps),
                        "proposed", "", "", "", time.time(), time.time()))
    return pid


def test_the_offer_follows_the_research_switch_and_the_cards_choices(monkeypatch):
    started = []
    monkeypatch.setattr(plan, "_find_videos_later", lambda pid, args, turn, choices=None: started.append(choices))
    steps = [{"key": "material", "name": "Check", "does": "", "required": True, "on": True},
             {"key": "research", "name": "Research", "does": "", "required": False, "on": False}]
    cached = [{"id": "v1", "title": "Gen Z Students and AI"}]
    pid = _plan_row({"_video_status": "off", "_video_offer": [], "_video_cache": {"1|none": cached}}, steps)
    assert plan.refresh_videos(pid, {"period": "1", "pack_choice": "none"}, research=False)["video_status"] == "off"
    got = plan.refresh_videos(pid, {"period": "1", "pack_choice": "none"}, research=True)
    assert got["video_status"] == "ready" and [v["id"] for v in got["videos"]] == ["v1"] and not started   # from the cache
    got = plan.refresh_videos(pid, {"period": "7", "pack_choice": "none"}, research=True)
    assert got["video_status"] == "finding" and got["videos"] == [] and started == [{"period": "7", "pack_choice": "none"}]


def test_a_card_without_a_research_step_never_searches_youtube(monkeypatch):
    started = []
    monkeypatch.setattr(plan, "_find_videos_later", lambda *a, **k: started.append(a))
    pid = _plan_row({}, [{"key": "material", "name": "Check", "does": "", "required": True, "on": True}])
    assert plan.refresh_videos(pid, {"period": "1"}, research=True)["video_status"] == "" and not started


def test_the_page_asks_for_a_new_offer_when_the_card_changes():
    js = open(__file__.replace("tests", "web").replace("test_video_offer_relevance.py", "plan.js"), encoding="utf-8").read()
    assert "function refreshVideos()" in js and "/videos`" in js
    assert "if (s.key === 'research') refreshVideos();" in js and "if (VIDEO_KEYS.includes(o.key)) refreshVideos();" in js
    assert "proposed && !researchOn ? null" in js                   # research off: no videos shown, nothing would read them
