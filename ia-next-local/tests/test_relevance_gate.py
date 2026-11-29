"""One relevance test for everything research keeps (owner, 28 Nov: "even if the industry data pack is selected, the
videos need to be relevant to the prompt request"; "analyze the relevance logic of HiC's research objectives"). The
scores below were measured that day on this machine's embedding model and judge, on real hair-loss runs."""
import json

from ia_next import config, localsearch, providers, relevance, studio, youtube

SUBJECT = "what new hair loss treatments men are actually trying, what they report about results and side effects"
# title + opening against the subject (embedding), and the local model's verdict (judge), from task_2270ed1d76c5
REAL = [("Veradermics Reports Sustained Hair Growth With VDPHL01 at 1 Year", 0.516, 95),
        ("Men's Health: I Used the iRestore Laser Therapy Hair Growth System for Eight Months", 0.476, 95),
        ("Rugby player Alun Wyn Jones on his hair transplant", 0.434, 80),
        ("Alpha Hormones blog: Bioidentical vs. synthetic hormones", 0.372, 15),
        ("Grand Rounds in Urology: Updates in Metastatic Prostate Cancer Therapy", 0.380, 0),
        ("Journal of the EADV: Targeted therapies for psoriasis", 0.381, 10),
        ("A hair loss study that clears the keep line", 0.640, None),
        ("A cosmetics fair in Milan", 0.300, None)]


def _scores(goal, texts):
    by = {t: s for t, s, _ in REAL}
    return [next(s for k, s in by.items() if t.startswith(k)) for t in texts]


def _judge(system, msg, schema, ledger):
    verdict = {t: j for t, _, j in REAL if j is not None}
    rows = []
    for line in msg.splitlines():
        if line.startswith("<source id="):
            n = line.split('"')[1]
            body = line.split(">", 1)[1]
            rows.append({"id": n, "score": next(v for k, v in verdict.items() if body.startswith(k))})
    return {"scores": rows}


def _items():
    return [{"title": t, "text": ""} for t, _, _ in REAL]


def test_clear_fits_stay_clear_misses_go_and_the_band_is_judged():
    out = relevance.gate(SUBJECT, _items(), "source", scores=_scores, ask=_judge)
    kept = [i["title"] for i in out["kept"]]
    assert "A hair loss study that clears the keep line" in kept                       # 0.64: kept without a judge
    assert "A cosmetics fair in Milan" in [i["title"] for i in out["dropped"]]           # 0.30: a clear miss
    assert {k for k in kept if not k.startswith("A ")} == {                              # the band, as the judge read it
        "Veradermics Reports Sustained Hair Growth With VDPHL01 at 1 Year",
        "Men's Health: I Used the iRestore Laser Therapy Hair Growth System for Eight Months",
        "Rugby player Alun Wyn Jones on his hair transplant"}
    r = out["report"]
    assert r["judged"] == 6 and r["judge_dropped"] == 3 and r["kept"] == 4 and r["judge"] == "answered"
    assert "6 borderline judged by the local model, 3 of them dropped" in relevance.describe(r)


def test_what_the_person_picked_is_never_judged_or_dropped():
    items = _items()
    items[3]["requested"] = True                                                          # the hormone blog, named by the person
    out = relevance.gate(SUBJECT, items, "source", scores=_scores, ask=_judge, protect=lambda i: bool(i.get("requested")))
    assert items[3] in out["kept"] and "judged" not in items[3] and out["report"]["protected"] == 1


def test_it_fails_open_and_says_so():
    out = relevance.gate(SUBJECT, _items(), "source", scores=lambda g, t: None)
    assert len(out["kept"]) == len(REAL) and "did not answer" in out["report"]["embedder"]
    def broken(*a):
        raise RuntimeError("model away")
    relevance._CACHE.clear()
    out = relevance.gate(SUBJECT, _items(), "source", scores=_scores, ask=broken)
    assert len(out["dropped"]) == 1 and out["report"]["judge"] == "did not answer; the band was kept"   # only the clear miss


def test_a_verdict_is_asked_once_per_subject_and_item():
    relevance._CACHE.clear()
    calls = []
    relevance.judge(SUBJECT, ["Rugby player Alun Wyn Jones on his hair transplant"], ask=lambda *a: calls.append(1) or _judge(*a))
    relevance.judge(SUBJECT, ["Rugby player Alun Wyn Jones on his hair transplant"], ask=lambda *a: calls.append(1) or _judge(*a))
    assert len(calls) == 1


def test_the_run_compares_against_the_subject_without_its_labels():
    brief = {"goal": "Deep research on new hair loss treatments men are trying, using the Men's Health pack",
             "scope": "New and recently launched hair loss treatments men are trying"}
    subj = studio.research_subject(brief)
    assert "Deep research" not in subj and "pack" not in subj.lower() and "hair loss treatments" in subj
    # 28 Nov live run: a scope that repeats the goal is not appended (it came back as "Year university students ...")
    subj = studio.research_subject({"goal": "How first-year university students use AI for their coursework",
                                    "scope": "first-year university students and AI for coursework"})
    assert subj == "How first-year university students use AI for their coursework"
    subj = studio.research_subject({"goal": "Hair loss treatments men try", "scope": "pricing of telehealth subscriptions and refunds"})
    assert subj.endswith("(pricing of telehealth subscriptions and refunds)")                 # a scope that adds is kept


def test_the_card_offer_judges_titles_in_the_band_and_leaves_out_what_the_judge_does_not_pass():
    pool = [{"id": "a", "title": "Should we let students use ChatGPT?"}, {"id": "b", "title": "101 Ways To Use AI In Your Daily Life"},
            {"id": "c", "title": "Gen Z Students and AI: What Universities Need to Know"}, {"id": "d", "title": "Rocket club"}]
    sc = {"a": 0.479, "b": 0.477, "c": 0.664, "d": 0.36}
    relevance._CACHE.clear()
    verdicts = {"Should we let students use ChatGPT?": 80, "101 Ways To Use AI In Your Daily Life": 15}
    ask = lambda s, msg, schema, led: {"scores": [{"id": l.split('"')[1], "score": verdicts[l.split(">", 1)[1].split("</source>")[0].strip(". ")]}
                                                 for l in msg.splitlines() if l.startswith("<source id=")]}
    got = youtube.relevant("incoming student usage of AI", pool, lambda g, t: [sc[e["id"]] for e in pool], judge_band=True, ask=ask)
    assert [e["id"] for e in got] == ["c", "a"]
    got = youtube.relevant("incoming student usage of AI", pool, lambda g, t: [sc[e["id"]] for e in pool])
    assert [e["id"] for e in got] == ["c"]                                                # research search: no judge, floor only


def test_web_results_leave_by_meaning_before_the_cap(monkeypatch):
    monkeypatch.setattr(providers, "chat", lambda *a, **k: (json.dumps({"queries": ["hair loss treatments men"]}),
                                                           providers.Usage(config.QWEN), None))
    monkeypatch.setattr(localsearch, "search", lambda q, limit=10, **k: [
        {"url": "https://a.example/1", "title": "Oral minoxidil results in men", "snippet": "hair regrowth"},
        {"url": "https://b.example/2", "title": "Pancreatic cancer drug trial", "snippet": "KRAS"}])
    monkeypatch.setattr(localsearch, "_dated_news", lambda q, w: [])
    from ia_next import localrank
    monkeypatch.setattr(localrank, "scores", lambda g, t: [0.62 if "minoxidil" in x else 0.21 for x in t])
    _, _, raw = providers.gemini_generate(config.SEATS["search"]["primary"], "Research hair loss", search=True,
                                          window={"since": "", "label": "any period", "subject": SUBJECT})
    uris = [c["web"]["uri"] for c in raw["candidates"][0]["groundingMetadata"]["groundingChunks"]]
    assert uris == ["https://a.example/1"]
