"""YouTube in deep research: videos found, transcribed, kept and cited like any other source (owner, 26 Nov 2026).

"HiC also pulls youtube videos and transcribes them! We have a transcriber in IA Next that should also transcribe
YouTube URLs. I want those as part of the deep research data packs crawlability and storage into the
library/wiki/manifest."

HiC finds videos three ways (a YouTube search source, channels registered as sources, a scheduler polling channel
feeds) and sends each one's sound to OpenAI's paid whisper-1. Here every step runs on this machine at no cost:

- search: yt-dlp's YouTube search (no key, no account); each candidate's own page is read for its upload date and
  length, so the period a run uses is honoured as it is for every other source. Shorts (under a minute), live streams
  and recordings over two hours are left out, and titles are ranked against the research goal by meaning;
- read: a video becomes its transcript. The video's published captions when it has them (about a second); otherwise
  Whisper large-v3 on this machine (videotranscript.py), when the caller has the time: a research run transcribes a
  short video itself, the Library transcribes every video in the background. The text is timestamped paragraphs, so
  every passage carries the minute it covers and a citation can open the video at that moment;
- keep: a transcript is a source like a page. pagetext.read hands a YouTube address here, so research runs, the
  Library's restore and the chat's reader all get the transcript; the Library stores it whole as a Video with its
  passages, and the second brain archives it with manifest pointers.
"""
import os
import re
import shutil
import tempfile
import time

from . import videotranscript as vt

SEARCH_POOL = 24                 # results asked of one search; the best are read
MIN_SECONDS, MAX_SECONDS = 60, 2 * 3600
QUICK_WHISPER = 8 * 60           # a research run transcribes a video with no captions only when it runs this long or less
PROBE_WORKERS = 3                # YouTube asks a client that reads many pages at once to sign in; reads stay few and paced


def video_id(url):
    return vt.youtube_id(url)


def watch_url(vid):
    return f"https://www.youtube.com/watch?v={vid}"


def moment(vid, seconds):
    """The address that opens the video at this second."""
    return f"https://www.youtube.com/watch?v={vid}&t={int(seconds or 0)}s"


def _day(meta):
    d = str((meta or {}).get("upload_date") or "")
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 and d.isdigit() else ""


_PROBED, _COOL = {}, {"until": 0.0}
COOL_SECONDS = 600               # YouTube asked this client to sign in: no page reads for ten minutes (never a way around it)
BLOCK_SECONDS = 3600             # YouTube refuses this machine's requests (too many): nothing is asked of it for an hour
BLOCKED = ("IpBlocked", "RequestBlocked", "TooManyRequests")
REFUSED = "YouTube is refusing requests from this machine for now (too many requests); it is asked again later"


def refusing():
    """True while YouTube's refusal pause runs: no search, page read or captions read is sent."""
    return time.time() < _COOL.get("blocked_until", 0.0)


def _captions(vid):
    if refusing():
        return [], True
    segs = vt.captions(vid)
    if not segs and vt.CAPTIONS_ERROR.get("name") in BLOCKED:
        _COOL["blocked_until"] = time.time() + BLOCK_SECONDS
        _COOL["until"] = max(_COOL["until"], _COOL["blocked_until"])
        try:
            from . import papercuts
            papercuts.file("youtube", "read a video's published captions", "the captions", f"YouTube refused the request ({vt.CAPTIONS_ERROR.get('name')})",
                           "wait for the refusal to lift; keep YouTube requests few and paced")
        except Exception:
            pass
        return [], True
    return segs, False


def _probe(url):
    """yt-dlp's reading of the video's page, remembered per video. When YouTube answers with its sign-in check, page
    reads stop for COOL_SECONDS: the captions still answer, and an undated video is simply not kept by a dated run."""
    vid = video_id(url)
    if vid in _PROBED:
        return dict(_PROBED[vid])
    if time.time() < _COOL["until"] or refusing():
        return {}
    try:
        meta = vt.probe(url) or {}
    except Exception as e:
        if "sign in" in str(e).lower() or "not a bot" in str(e).lower():
            _COOL["until"] = time.time() + COOL_SECONDS
        return {}
    if vid and meta:
        if len(_PROBED) > 5000:
            _PROBED.clear()
        _PROBED[vid] = dict(meta)
    return meta


def transcript(url, whisper="auto", whisper_limit=QUICK_WHISPER, known=None):
    """A YouTube video as its transcript: {ok, url, video_id, title, channel, date, duration, text, method, reason}.
    whisper: "never" (captions only), "auto" (captions, else Whisper when the video runs whisper_limit seconds or less),
    "always" (Whisper first, the captions only when the sound cannot be fetched)."""
    vid = video_id(url)
    out = {"ok": False, "url": watch_url(vid) if vid else url, "video_id": vid, "title": "", "channel": "", "date": "",
           "duration": 0.0, "text": "", "method": "", "reason": ""}
    if not vid:
        out["reason"] = "not a YouTube video address"
        return out
    if refusing():
        out.update(reason=REFUSED, refused=True)
        return out
    meta = _probe(out["url"]) or dict(known or {})
    if meta.get("is_live"):
        out["reason"] = "a live stream; it can be transcribed once the stream has ended"
        return out
    duration = float(meta.get("duration") or 0)
    if duration > vt.MAX_SECONDS:
        out["reason"] = f"the video runs {vt.stamp(duration)}, longer than the {vt.stamp(vt.MAX_SECONDS)} the transcriber takes"
        return out
    segments, method, why = [], "", ""
    if whisper != "always":
        segments, refused = _captions(vid)
        if refused:
            out.update(reason=REFUSED, refused=True)
            return out
        method = "the video's published captions" if segments else ""
    may_listen = whisper == "always" or (whisper == "auto" and duration and duration <= whisper_limit)
    if not segments and may_listen:
        if not vt.model_ready():
            why = "the Whisper weights are not on this machine"
        else:
            folder = tempfile.mkdtemp(prefix="yt-")
            try:
                path, fetched = vt.fetch(out["url"], folder)
                meta = meta or fetched
                segments, info = vt.transcribe(path)
                method = info.get("model") or f"Whisper {vt.WHISPER_MODEL} on this machine"
                duration = duration or float(info.get("duration") or 0)
            except Exception as e:
                why = f"its sound could not be transcribed ({str(e)[:120]})"
                segments = []
            finally:
                shutil.rmtree(folder, ignore_errors=True)
        if not segments and whisper == "always":
            segments, refused = _captions(vid)
            if refused:
                out.update(reason=REFUSED, refused=True)
                return out
            method = "the video's published captions (its sound could not be transcribed)" if segments else ""
    if not segments:
        if why:
            out["reason"] = f"the video has no published captions and {why}"
        elif whisper == "never" or not duration or duration > whisper_limit:
            out["reason"] = "the video has no published captions" + (
                f", and at {vt.stamp(duration)} it is too long to transcribe within this run" if duration and whisper == "auto" else "")
        else:
            out["reason"] = "no speech was found in the video"
        return out
    info = {"title": meta.get("title") or f"YouTube video {vid}", "channel": meta.get("channel") or meta.get("uploader") or "",
            "youtube_id": vid, "published": _day(meta)}
    paras = vt.paragraphs(segments)
    out.update(ok=True, title=info["title"], channel=info["channel"], date=info["published"],
               duration=round(duration or segments[-1]["end"], 1), text=vt.source_text(info, paras), method=method)
    return out


def as_page(url, whisper="auto", whisper_limit=QUICK_WHISPER):
    """transcript() in the shape pagetext.read returns, so every reader of pages reads videos too."""
    t = transcript(url, whisper=whisper, whisper_limit=whisper_limit)
    return {"ok": t["ok"], "url": t["url"], "landing": url, "via": "video transcript", "kind": "video", "text": t["text"], "refused": bool(t.get("refused")),
            "title": t["title"], "date": t["date"], "author": t["channel"], "sitename": "YouTube", "raw": "", "headers": {},
            "status": 200 if t["ok"] else 0, "reason": t["reason"], "followed": [], "rendered": False, "clicked": [],
            "method": t["method"], "duration": t["duration"], "channel": t["channel"]}


# YouTube's own upload-date filter on a results page (the "Upload date" choices). yt-dlp 2026 has no newest-first search
# and YouTube dropped its sort by upload date; this filter still works (28 Nov: "this month" gave only videos of the last
# 30 days, "this week" only the last 7).
_UPLOADED = ((1, "EgIIAg=="), (7, "EgIIAw=="), (31, "EgIIBA=="), (366, "EgIIBQ=="))


def uploaded_filter(days):
    """The narrowest YouTube upload-date filter that covers a period of `days`; "" when none does."""
    return next((sp for d, sp in _UPLOADED if days and days <= d), "")


def _search_entries(query, n, within_days=None):
    """yt-dlp's YouTube search: [{id, title, channel, duration}] (no dates: a search result does not carry one).
    within_days: only videos YouTube says were uploaded inside that many days (today, this week, month or year)."""
    import urllib.parse
    import yt_dlp
    sp = uploaded_filter(within_days) if within_days else ""
    target = (f"https://www.youtube.com/results?{urllib.parse.urlencode({'search_query': query, 'sp': sp})}" if sp
              else f"ytsearch{n}:{query}")
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True,
                           "playlistend": n, "socket_timeout": 20}) as y:
        info = y.extract_info(target, download=False)
    return [{"id": e.get("id"), "title": e.get("title") or "", "channel": e.get("channel") or e.get("uploader") or "",
             "duration": float(e.get("duration") or 0)} for e in (info.get("entries") or []) if e and e.get("id")][:n]


def _period_days(window):
    """The period's length in days when it is one YouTube's upload filter can cover (a year or less), else None."""
    if not (window and window.get("since")):
        return None
    d = int(window.get("days") or 0) or None
    return d if d and d <= 366 else None


def search(query, window=None, limit=3, objective="", known=(), say=None, whisper_limit=0, scores=None):
    """Videos about the query, inside the period, as transcripts: [{url, video_id, title, channel, date, duration, text,
    method}], best first, at most `limit`. A video with no captions is transcribed by Whisper only when it runs
    whisper_limit seconds or less (0: captions only, the default for a research run's general search).
    Returns (videos, report) where report counts what was found and why the rest were left out."""
    from . import currency
    report = {"query": query, "found": 0, "too_short_or_long": 0, "off_subject": 0, "older": 0, "undated": 0,
              "no_transcript": 0, "kept": 0}
    if refusing():
        report["error"] = REFUSED
        return [], report
    try:
        cands = _search_entries(query, SEARCH_POOL)
    except Exception as e:
        report["error"] = f"{type(e).__name__}: {str(e)[:160]}"
        return [], report
    days, ids = _period_days(window), set()
    if days:                                     # (28 Nov) the period's own uploads first: relevance alone finds old videos
        try:
            recent = [c for c in _search_entries(query, SEARCH_POOL, within_days=days) if _about(c["title"], query)]
        except Exception:
            recent = []
        ids = {c["id"] for c in recent}
        cands = recent + [c for c in cands if c["id"] not in ids]
        report["uploaded_in_period"] = len(recent)
    report["found"] = len(cands)
    known = set(known or ())
    fit = [c for c in cands if MIN_SECONDS <= c["duration"] <= MAX_SECONDS and watch_url(c["id"]) not in known]
    report["too_short_or_long"] = len(cands) - len(fit)
    if objective and fit:
        # (28 Nov) the same test as the plan card's offer: a title must mean what the subject means (the relative line,
        # max(0.3, 0.8 x best), kept off-subject videos whenever the best was weak). Before transcription, so no
        # judge: a video in the borderline band is not worth transcribing on the chance it fits.
        kept = relevant(objective, fit, scores)
        report["off_subject"] = len(fit) - len(kept)
        fit = sorted(kept, key=lambda c: 0 if c["id"] in ids else 1)    # the period's uploads first, best first within
    fit = fit[: max(limit * 2, limit)]
    if say and fit:
        say(f"reading {len(fit)} YouTube videos about \"{query}\"")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=PROBE_WORKERS) as pool:
        metas = list(pool.map(lambda c: _probe(watch_url(c["id"])), fit))
    dated = []
    for c, m in zip(fit, metas):
        c["meta"] = m
        when = _day(m)
        if window and window.get("since"):
            if not when:
                report["undated"] += 1
                continue
            if not currency.inside(when, window):
                report["older"] += 1
                continue
        dated.append(c)
    out = []
    for c in dated:
        if len(out) >= limit:
            break
        t = transcript(watch_url(c["id"]), whisper="auto" if whisper_limit else "never", whisper_limit=whisper_limit or QUICK_WHISPER,
                       known=dict(c.get("meta") or {}, title=c["title"], channel=c["channel"], duration=c["duration"]))
        if t.get("refused"):
            report["error"] = REFUSED
            break
        if not t["ok"] or len(t["text"]) < 400:
            report["no_transcript"] += 1
            continue
        out.append(dict(t, meaning=c.get("meaning")))
    report["kept"] = len(out)
    return out, report


PICKS = 10                       # videos a plan card recommends (owner, 28 Nov)


def thumb(vid):
    """YouTube's own thumbnail address for a video (no request is made to build it)."""
    return f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"


_ASK_WORDS = re.compile(r"(?i)^\s*(please\s+)?(research|find|look\s+into|investigate|analy[sz]e|study|explore|search(\s+for)?|"
                        r"tell\s+me\s+about|what\s+do\s+we\s+know\s+about)\s+")
_PACK_CLAUSE = re.compile(r"(?i)[,;]?\s*\b(using|with|from|in)\s+(the\s+)?[\w'&\- ]{2,40}?\s+(data\s+)?packs?\b")
_STOP = set("how what why when where which who whether are is was were be been being do does did the a an of to for from with "
            "about on in by at as and or into their them they its it this that these those using use used over across "
            "between than then also more most new latest recent last days weeks months year years today week month "
            "well".split())                    # "as well as" is not a subject word


def topic_query(text, limit=8):
    """A request sentence made into a YouTube search: the subject's own words, no "Research how", no period, no
    "using the Men's Health pack" (28 Nov, live card: "Research how men are using topical finasteride ... using the"
    found 39 old videos and one from the period asked for)."""
    s = re.sub(r"(?i)\b(from|in|over|during|for)?\s*(the\s+)?(last|past)\s+(\d+\s+)?(day|week|month|year)s?\b", " ", str(text or ""))
    s = re.sub(r"(?i)\b(this|today'?s?)\s*(week|month|year)?\b", " ", s)
    s = _ASK_WORDS.sub("", _PACK_CLAUSE.sub(" ", s))
    words = [w for w in re.findall(r"[A-Za-z0-9][\w'\-]*", s) if w.lower() not in _STOP and not w.isdigit()]
    return " ".join(words[:limit]) or str(text or "").strip()[:80]


def _about(title, query, need=None):
    """A newest-first result is kept only when its title carries the subject's words: two of them when the subject has
    three or more, else one. Words match by their start ("finasteride's" is about "finasteride")."""
    want = [w.lower()[:6] for w in re.findall(r"[A-Za-z][\w'\-]*", query or "") if w.lower() not in _STOP and len(w) >= 4]
    if not want:
        return True
    have = [t.lower() for t in re.findall(r"[A-Za-z][\w'\-]*", title or "")]
    hits = sum(1 for w in dict.fromkeys(want) if any(t.startswith(w) for t in have))
    return hits >= (need or (2 if len(set(want)) >= 3 else 1))


# (owner, 28 Nov: a deck card offered rocket clubs and a donor gala for "trends in incoming student usage of AI", and
# "even if the industry data pack is selected, the videos need to be relevant to the prompt request") every video, from
# a search or from a pack's own channel, is kept only when its title means what the request's subject means. Measured
# on this machine's embedding model, title against subject: titles that fit scored 0.52 to 0.70; misfits 0.28 to 0.51
# (the card's five: 0.28 to 0.36). Fewer than ten is fine; the list is never padded with videos that do not fit.
VIDEO_FLOOR = 0.52              # relevance.KEEP["title"]; under relevance.DROP["title"] a title is a clear miss


def relevant(objective, pool, scores=None, judge_band=False, ledger=None, ask=None):
    """The entries of `pool` about `objective`, best first (each gets "meaning", its score). By meaning when the
    embedding model answers; when it does not, a title must carry two of the subject's words (one when the subject has
    fewer than three). With `judge_band`, titles between the clear-miss line and VIDEO_FLOOR are judged by the local
    model (relevance.judge, HiC's rubric); one the judge does not pass, or does not answer for, is left out: an offer
    shows only what fits."""
    from . import relevance
    if scores is None:
        from . import localrank
        scores = localrank.scores
    titles = [e.get("title") or "" for e in pool]
    sc = scores(objective, titles)
    if not sc:
        return [e for e in pool if _about(e.get("title"), objective)]
    for e, s in zip(pool, sc):
        e["meaning"] = s
    keep = [i for i, s in enumerate(sc) if s >= VIDEO_FLOOR]
    band = [i for i, s in enumerate(sc) if relevance.DROP["title"] <= s < VIDEO_FLOOR]
    if judge_band and band:
        verdicts = relevance.judge(objective, [titles[i] for i in band], ledger, ask)
        keep += [i for n, i in enumerate(band) if verdicts.get(n, 0) >= relevance.JUDGE_FLOOR]
    return [pool[i] for i in sorted(keep, key=lambda i: -sc[i])]


def candidates(queries, window=None, n=PICKS, objective="", packs=(), known=(), scores=None, search=None, probe=None,
               channel_videos=None):
    """Videos to recommend before anything is transcribed (owner, 28 Nov: "10 videos being recommended on a given topic
    and a card displaying the results, headlines, and run times, with the ability for users to select which get
    transcribed"). YouTube searched with each query, plus the selected packs' own channels; ranked by meaning against the
    objective; each read for its date and run time; inside the period and between one minute and two hours.
    [{"id", "url", "title", "channel", "duration", "date", "thumb", "from"}], best first, at most n."""
    from . import currency
    if refusing():
        return []
    search = search or _search_entries
    probe = probe or _probe
    known = set(known or ())
    pool, seen = [], set()
    from concurrent.futures import ThreadPoolExecutor

    # (28 Nov, live card) YouTube ranks by relevance, so a request for the last 30 days got 39 videos older than that and
    # one inside it. A period of a year or less also searches with YouTube's upload-date filter for it (and for the last
    # month when the period is longer); those results are read first, on the subject's words.
    days = _period_days(window)

    def one_search(job):
        q, within = job
        try:
            rows = search(q, SEARCH_POOL, within_days=within) if within else search(q, SEARCH_POOL)
        except Exception:
            return []
        return [e for e in rows if not within or _about(e.get("title"), q)]
    qs = [q for q in dict.fromkeys(queries) if q][:4]
    jobs = [(q, None) for q in qs] + ([(q, days) for q in qs[:2]] if days else []) + \
        ([(qs[0], 30)] if qs and days and days > 31 else [])
    with ThreadPoolExecutor(max_workers=PROBE_WORKERS) as ex:          # the searches side by side, few at a time
        found = list(ex.map(one_search, jobs))
    newest = set()
    for (_q, within), rows in zip(jobs, found):
        for e in rows:
            if within:
                newest.add(e["id"])
            if e["id"] not in seen and watch_url(e["id"]) not in known:
                seen.add(e["id"])
                pool.append(dict(e, source="search"))
    for e in (channel_videos(packs, queries) if channel_videos else _channel_videos(packs, queries)):
        if e["id"] not in seen and watch_url(e["id"]) not in known:
            seen.add(e["id"])
            pool.append(dict(e, source="pack channel"))
    pool = [e for e in pool if not e.get("duration") or MIN_SECONDS <= e["duration"] <= MAX_SECONDS]
    if objective and pool:
        pool = relevant(objective, pool, scores, judge_band=True)
    out = []
    head = pool[: n * 2]
    if newest:                                   # the period's uploads are read first, then the most relevant
        head = [e for e in pool if e["id"] in newest][: n * 2] + [e for e in pool if e["id"] not in newest][:n]
    with ThreadPoolExecutor(max_workers=PROBE_WORKERS) as ex:          # dates and run times read three at a time
        metas = list(ex.map(lambda e: (probe(watch_url(e["id"])) or {}) if not (e.get("date") and e.get("duration")) else {}, head))
    for e, meta in zip(head, metas):
        if len(out) >= n:
            break
        day = e.get("date") or _day(meta)
        dur = float(e.get("duration") or meta.get("duration") or 0)
        if window and window.get("since") and day and not currency.inside(day, window):
            continue
        if dur and not (MIN_SECONDS <= dur <= MAX_SECONDS):
            continue
        out.append({"id": e["id"], "url": watch_url(e["id"]), "title": e["title"], "channel": e.get("channel") or meta.get("channel") or "",
                    "duration": int(dur), "date": day, "thumb": thumb(e["id"]), "from": e["source"]})
    return out


def _channel_videos(packs, queries, per_channel=3):
    """Recent videos from the selected packs' YouTube channels whose titles carry the queries' words."""
    from . import packsources
    if not packs:
        return []
    reg = packsources.registry()
    pairs = [(sid, p) for sid, s in reg.items() if (s.get("kind") or s.get("type")) == "youtube_channel"
             for p in packs if p in (s.get("packs") or [])]
    if not pairs:
        return []
    got = packsources.channel_items(pairs[:40], list(queries), None, per_channel=per_channel, budget_seconds=40)
    out = []
    for it in got:
        vid = video_id(it.get("url") or "")
        if vid:
            out.append({"id": vid, "title": it.get("title") or "", "channel": str(it.get("publisher") or "").replace("YouTube: ", ""),
                        "duration": 0, "date": it.get("date") or ""})
    return out


PACK_WORDS = {"fundraising": "fundraising philanthropy", "agriculture": "agriculture", "energy": "energy utilities",
              "executive_search": "executive search leadership", "financial_services": "financial services",
              "government": "government policy", "healthcare": "healthcare", "higher_ed": "higher education",
              "insurance": "insurance", "retail": "retail", "social_clubs": "membership clubs", "travel_tourism": "travel tourism",
              "workforce": "workforce careers", "ai_trends": "AI", "academic": "research", "creative_ai": "creative AI design",
              "social_listening": "", "mens_health": "men's health", "fintech": "fintech"}     # (28 Nov) the local packs


def pack_query(pack_id, pack_name, query):
    """The YouTube search for one data pack: the run's keywords in the pack's industry ("retail AI shopping assistants")."""
    words = PACK_WORDS.get(pack_id)
    if words is None:
        words = " ".join(w for w in str(pack_name or pack_id).replace("&", " ").replace("_", " ").split()
                         if w.lower() not in ("and", "the"))
    lead = str(words or "").lower()
    q = str(query or "").strip()
    return q if not lead or lead in q.lower() else f"{lead} {q}".strip()


def search_packs(packs, query, window=None, per_pack=2, general=2, objective="", known=(), say=None, whisper_limit=0, names=None):
    """YouTube for a run: one search in the subject at large and one in each selected pack's industry, two at a time.
    Returns ([video dict with "pack": id or "general"], {pack: report})."""
    from concurrent.futures import ThreadPoolExecutor
    jobs = [("general", query, general)] + [(p, pack_query(p, (names or {}).get(p, p), query), per_pack) for p in packs]
    jobs = [j for j in jobs if j[2] > 0 and j[1]]

    def one(job):
        pid, q, n = job
        return pid, search(q, window, limit=n, objective=objective, known=known, say=say, whisper_limit=whisper_limit)
    with ThreadPoolExecutor(max_workers=2) as pool:
        got = list(pool.map(one, jobs))
    seen, out, reports = set(known or ()), [], {}
    for pid, (vids, rep_) in got:
        reports[pid] = rep_
        for v in vids:
            if v["url"] in seen:
                continue
            seen.add(v["url"])
            out.append(dict(v, pack=pid))
    return out, reports
