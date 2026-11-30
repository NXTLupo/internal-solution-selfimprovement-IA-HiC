"""Figures the writer stated in its own words, moved into the source's own words (29 Nov 2026).

The rule: a number reaches the reader only inside a verbatim quote with its source. A scheduled PP405 report kept four
paragraphs with figures in the writer's words ("approximately 600 men", "78 adults, 31%", "six hundred" spelled out to
get past the check). Its one repair round asked the model to rewrite whole sections: it cleared three and wrote three
new ones. Code does this repair now, sentence by sentence, with no model call:

- a sentence whose figures all appear in one or two sentences of a source the paragraph cites (else of any source the
  run read) is replaced by those source sentences, shown as quotes under the paragraph, each introduced by who
  reported it and followed by its [S#], so a correct figure is kept and carried by its source;
- a sentence whose figure appears in no source is removed when its paragraph keeps another sentence, and left for
  review otherwise;
- nothing else changes, and the result is kept only when the checks in code then find fewer problems and no new kind.

It runs in three places: right after the writer, on every finished report while the computer is idle (FIX_VERSION
marks what was already looked at), and when the person presses "Fix these points". Every repair is recorded as a
worked example (lessons.py), which the writer is shown on later reports while the measured flags keep falling.
"""
import json
import os
import re
import time

FIX_VERSION = 2          # 2: a carrier must match the claim's subject, not only its number (29 Nov)
KINDS = ("research_report",)
QUOTE_MIN, QUOTE_MAX = 40, 320
IDLE_PER_PASS = 4
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(\[])")
_TRAIL_CITES = re.compile(r"^(.*?)((?:\s*\[S\d+\])+)\s*$", re.S)


def _figures(sentence, sources):
    """The figures a sentence states in its own words, as digits (the same reading as verify's naked-number rule)."""
    from . import studiokit, verify
    bare = verify.strip_references(verify.QUOTE_RE.sub(" ", re.sub(r"https?://\S+", " ", sentence)), sources)
    bare = studiokit.without_labels(bare)
    out = []
    for m in verify.NUM_RE.finditer(bare):
        n = m.group(1)
        if len(n) == 4 and n.startswith(("19", "20")) and not m.group(2):
            continue
        if re.fullmatch(r"\d", n) and not m.group(2):
            continue
        out.append(_digits(n))
    out += [_digits(d) for _, d in studiokit.spelled_figures(bare)]
    return list(dict.fromkeys(x for x in out if x))


def _digits(n):
    """A figure as bare digits: "31%", "1,200" and "0.05" compare as 31, 1200 and 0.05."""
    return re.sub(r"[^0-9.]", "", str(n)).strip(".")


def _have(text):
    from . import studiokit
    return {_digits(n) for n in studiokit.numbers(text) if _digits(n)}


_STOP = {"that", "with", "from", "this", "these", "those", "which", "their", "there", "have", "been", "were", "more",
         "than", "also", "into", "over", "after", "about", "while", "where", "when", "they", "them", "what", "such", "only",
         "most", "some", "other", "between", "within", "across", "still", "found", "shows", "show", "said", "says", "report",
         "reported", "according", "approximately", "around", "nearly", "percent", "number"}
# (29 Nov) a carrier must be about the same thing as the claim: a live repair put a quote about AI-referred traffic
# converting "90% better" under a sentence about Visa testing shopping assistants "below ninety percent", because only
# the number was matched. That broke the scope rule: the cited passage must support the claim's actual wording.
CITED_OVERLAP, UNCITED_OVERLAP, MIN_SHARED = 0.2, 0.35, 2
_GENERIC = {"AI", "US", "UK", "EU", "The", "This", "That", "These", "Those", "In", "On", "A", "An", "It", "Its", "For",
            "And", "But", "With", "As", "At", "By", "Of", "One", "Another", "Multiple", "Both", "Early", "New"}


def _stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def _words(text):
    return {_stem(w) for w in re.findall(r"[a-z]{4,}", str(text or "").lower()) if w not in _STOP}


def _entities(sentence):
    """Names the sentence states (Visa, AWAKEN, Dermatology Times), not its first word or generic capitals."""
    toks = re.findall(r"\b[A-Z][A-Za-z0-9&'-]+\b", sentence)
    first = re.match(r"\s*([A-Z][A-Za-z0-9&'-]+)", sentence)
    if first and toks and toks[0] == first.group(1) and not first.group(1).isupper():
        toks = toks[1:]
    return {t for t in toks if t not in _GENERIC and len(t) >= 2}


def _same_subject(sentence, quote, source, cited):
    """True when the quote is about what the sentence claims: shared words, and the sentence's named entity."""
    sw, qw = _words(sentence), _words(quote)
    shared = sw & qw
    if len(shared) < MIN_SHARED or len(shared) / max(1, len(sw)) < (CITED_OVERLAP if cited else UNCITED_OVERLAP):
        return False
    ents = _entities(sentence)
    if ents:
        hay = " ".join([quote, str(source.get("title") or ""), str(source.get("publisher") or ""), str(source.get("url") or ""),
                        str(source.get("text") or "")]).lower()
        if not any(e.lower() in hay for e in ents):
            return False
    return True


def _spans(text):
    """(start, end) of each sentence of a source text, on the original string."""
    t = str(text or "")
    out, start = [], 0
    for m in re.finditer(r"(?<=[.!?])\s+|\n+", t):
        if m.start() > start:
            out.append((start, m.start()))
        start = m.end()
    if start < len(t):
        out.append((start, len(t)))
    return out


def _trim(text, a, b, figs):
    """A verbatim span of text[a:b] no longer than QUOTE_MAX that still holds `figs`: the shortest run of clauses."""
    s = text[a:b].strip()
    if len(s) <= QUOTE_MAX:
        return s
    cuts = [0] + [m.end() for m in re.finditer(r"[;,:]\s+", s)] + [len(s)]
    best = None
    for i in range(len(cuts) - 1):
        for j in range(i + 1, len(cuts)):
            piece = s[cuts[i]:cuts[j]].strip(" ,;:")
            if len(piece) > QUOTE_MAX:
                break
            if all(f in _have(piece) for f in figs) and len(piece.split()) >= 8 and (best is None or len(piece) < len(best)):
                best = piece
    return best


# page furniture a scraped article puts in front of its first sentence (29 Nov dry run over every finished report:
# "By Colleen Flaherty 12 min read Nearly seven in 10 ...")
_CHROME = re.compile(r"^(?:By\s+(?:[A-Z][\w.'\u2019-]*\s+){1,4}(?:and\s+(?:[A-Z][\w.'\u2019-]*\s+){1,4})?)?"
                     r"(?:\d+\s+min(?:ute)?s?\s+read\s+)|^(?:Updated|Published|Posted)\b[^.]{0,40}?\d{4}\s+")


def _clean_quote(q):
    """A verbatim span without a leading list marker, page furniture, a stray opening quotation mark or extra
    spaces ("- Only men (18-55 years old) ...", "'We know that ..."). What is left is still a span of the source."""
    t = re.sub(r"^[\s\-\u2022*\u00b7]+", "", str(q or "")).strip()
    t = _CHROME.sub("", t).strip()
    for mark in ("'", '"', "\u2018", "\u201c", "\u2019", "\u201d"):
        if t.startswith(mark) and t.count(mark) % 2 == 1:
            t = t[1:].strip()
        if t.endswith(mark) and t.count(mark) % 2 == 1:
            t = t[:-1].strip()
    return t


def _usable(q):
    return (q and QUOTE_MIN <= len(q) <= QUOTE_MAX and not re.search(r"https?://|\||\[\d|#{1,}|\{|\}", q)
            and len(q.split()) >= 6)


def _carriers(sentence, figs, cited, sources, prefer=()):
    """[(source, quote)] covering every figure, from at most two source sentences; None when they cannot be covered.
    A quote in `prefer` (already placed under this paragraph) wins a tie, so the early study's figures stay with the
    early study's sentence instead of a later trial's (29 Nov dry run on the PP405 report)."""
    want = set(figs)
    sw = _words(sentence)
    order = [s for s in sources if s.get("id") in cited] + [s for s in sources if s.get("id") not in cited]
    cands = []
    for rank, s in enumerate(order):
        text = str(s.get("text") or "")
        if not text:
            continue
        for a, b in _spans(text):
            piece = text[a:b]
            have = _have(piece) & want
            if not have:
                continue
            q = _clean_quote(_trim(text, a, b, sorted(have)))
            if not _usable(q) or not _same_subject(sentence, q, s, s.get("id") in cited):
                continue
            overlap = len(sw & _words(q)) / max(1, len(sw))
            cands.append((len(have), q in prefer, s.get("id") in cited, overlap, -rank, s, q, have))
    cands.sort(key=lambda c: (c[0], c[1], c[2], c[3], c[4]), reverse=True)
    chosen, left = [], set(want)
    for c in cands:
        if not left:
            break
        if c[7] & left and all(c[6] != q for _, q in chosen):
            chosen.append((c[5], c[6]))
            left -= c[7]
        if len(chosen) == 2 and left:
            return None
    return chosen if not left else None


def _group_count_free(sentence, sources):
    """The sentence without counts that only name a group already described ("the entire cohort of 78 participants",
    "all 78 adults", "the 600 men"), or None when a figure would still be left. The count is carried by the quote."""
    from . import studiokit
    num = r"(?:\d[\d,]*|" + studiokit._NUMWORDS + r")"
    group = (r"(?i)\b(the(?:\s+(?:entire|whole|full))?\s+(?:cohort|group|sample|panel|population)\s+of|all|the)\s+"
             + num + r"\s+(participants|adults|patients|people|respondents|users|subjects|students|men|women|volunteers)\b")
    out = re.sub(group, lambda m: f"{m.group(1)} {m.group(2)}", sentence)
    if out == sentence or _figures(out, sources):
        return None
    return re.sub(r"\s{2,}", " ", out).strip()


def _in_any(figs, sources):
    """True when every figure appears somewhere in the texts the run read (so it is never deleted to clear the rule)."""
    pool = [_have(s.get("text") or "") for s in sources]
    return all(any(f in have for have in pool) for f in figs)


def _quote_line(source, quote):
    from . import localwriter
    inner = " ".join(quote.split()).replace('"', "'").replace("“", "'").replace("”", "'")
    return f"> {localwriter._reported_by(source)}\"{inner}\" [{source['id']}]"


def _source_line(s):
    from . import currency, evidencequality
    when = currency.show(s.get("date")) if currency.parse_date(s.get("date")) else "undated"
    kind = f", {s['quality_label']}" if evidencequality.weak(s) else ""
    return f"- [{s['id']}] {s.get('title', '')} ({when}{kind}) {s.get('url', '')}".rstrip()


def _better(after, before):
    """Fewer problems in total, and no kind of problem more often than before."""
    from collections import Counter
    a, b = Counter(f.get("rule") for f in after), Counter(f.get("rule") for f in before)
    return sum(a.values()) < sum(b.values()) and all(a[k] <= b[k] for k in a)


def repair_markdown(md, sources):
    """(markdown, report). report: {"fixed": [{"before", "quotes", "after"}], "removed": [sentence], "open": [sentence]}.
    The markdown comes back unchanged when nothing was improved."""
    from . import verify
    report = {"fixed": [], "removed": [], "open": []}
    lines = str(md or "").split("\n")
    by_id = {s.get("id"): s for s in sources}
    out, in_sources, add_sources = [], False, []
    for idx, ln in enumerate(lines):
        # the quotes already directly under this line: one shown there is not shown twice (one shown elsewhere, as in
        # "The figures at a glance", is shown again here, beside the paragraph that talks about it)
        shown = set()
        for nxt in lines[idx + 1:]:
            if nxt.startswith("> "):
                shown.add(nxt.strip())
            elif nxt.strip():
                break
        st = ln.strip()
        if re.match(r"(?i)^#{1,6}\s*sources\s*$", st):
            in_sources = True
        if in_sources or not st or st.startswith(("#", ">", "|", "- [S")) or not _figures(st, sources):
            out.append(ln)
            continue
        m = _TRAIL_CITES.match(st)
        body, cites = (m.group(1).strip(), m.group(2).strip()) if m else (st, "")
        cited = set(re.findall(r"\[(S\d+)\]", cites or st))
        sents = [x for x in _SENT.split(body) if x.strip()]
        keep, quotes, new_srcs, line_fixed, line_removed, line_open, placed = [], [], [], [], [], [], []
        for s in sents:
            figs = _figures(s, sources)
            if not figs:
                keep.append(s)
                continue
            light = _group_count_free(s, sources)
            if light:
                # a count that only names a group already described ("the entire cohort of 78 participants") goes, and
                # the sentence's point stays; no quote is needed, since the count was never the claim
                keep.append(light)
                line_fixed.append({"before": s.strip(), "quotes": [], "kept_as": light})
                continue
            got = _carriers(s, figs, cited, sources, prefer=[q for _, q in placed])
            if got:
                qs = [_quote_line(src, q) for src, q in got]
                quotes += [q for q in qs if q not in shown and q not in quotes]
                placed += [(src, q) for src, q in got if (src, q) not in placed]
                new_srcs += [src.get("id") for src, _ in got if src.get("id") not in cited]
                line_fixed.append({"before": s.strip(), "quotes": qs})
            elif len(sents) > 1 and not _in_any(figs, sources):
                line_removed.append(s.strip())         # a figure no source holds: taken out
            elif len(sents) > 1:
                line_open.append(s.strip())            # a source holds it but no clean sentence carries it: for review
                keep.append(s)
            else:
                line_open.append(s.strip())
                keep.append(s)
        new_body = " ".join(k.strip() for k in keep).strip()
        report["open"] += line_open
        if not (line_fixed or line_removed) or (not new_body and not quotes) or (not new_body and not cites):
            # nothing changed, or nothing would be left to stand on: the line stays as written, its points stay open
            report["open"] += [x["before"] for x in line_fixed] + line_removed
            out.append(ln)
            continue
        report["fixed"] += [dict(x, after=new_body) for x in line_fixed]
        report["removed"] += line_removed
        add_sources += [x for x in new_srcs if x not in add_sources]
        if new_body:
            out.append(f"{new_body} {cites}".rstrip())
        for q in quotes:
            out += ["", q]
    new = "\n".join(out)
    if add_sources:                              # a carrier the paragraph did not cite joins the Sources list
        listed = set(re.findall(r"^- \[(S\d+)\]", new, re.M))
        extra = [_source_line(by_id[sid]) for sid in add_sources if sid not in listed and sid in by_id]
        if extra:
            new = new.rstrip("\n") + "\n" + "\n".join(extra) + "\n"
    if not (report["fixed"] or report["removed"]):
        return md, report
    before = verify.deterministic(md, sources)
    after = verify.deterministic(new, sources)
    if not _better(after, before):
        report["rejected"] = f"{len(after)} problems after the repair against {len(before)} before"
        return md, report
    return new, report


# ---- where it runs ----------------------------------------------------------------------------------------------------
def in_run(md, sources, tid=None, kind="research_report"):
    """Right after the writer: (markdown, counts). Each repair becomes a worked example for the writer."""
    try:
        new, rep = repair_markdown(md, sources)
    except Exception as e:                       # the repair never breaks the report it repairs
        return md, {"error": f"{type(e).__name__}: {str(e)[:160]}"}
    if new != md:
        _learn(rep, kind, tid)
    return new, {"fixed": len(rep["fixed"]) if new != md else 0, "removed": len(rep["removed"]) if new != md else 0,
                 "open": len(rep["open"]), **({"rejected": rep["rejected"]} if rep.get("rejected") else {})}


def _learn(rep, kind, tid):
    try:
        from . import lessons
        for f in rep["fixed"]:
            lessons.record("naked-number", kind, f["before"], f.get("kept_as") or "", " ".join(f["quotes"]), tid)
    except Exception:
        pass


def _paths(t):
    folder = os.path.dirname(t.get("result_path") or "")
    return folder, os.path.join(folder, "report.md"), os.path.join(folder, "verification.json"), os.path.join(folder, "sources.json")


def _read_json(p, default):
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _write(p, data):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        if isinstance(data, str):
            fh.write(data)
        else:
            json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _open_count(v):
    return len(v.get("deterministic_findings") or []) + sum(1 for i in (v.get("judge") or {}).get("items") or [] if not i.get("pass"))


def repair_task(tid, by="idle"):
    """Repair a finished report in place, keeping the version before the first repair. by: idle | person.
    Returns {"fixed", "removed", "open", "cleared", "changed"} or {"error"}."""
    from . import store, verify
    t = store.get_task(tid)
    if not t or t.get("kind") not in KINDS or t.get("status") != "done":
        return {"error": "only a finished research report can be repaired"}
    folder, rp, vp, sp = _paths(t)
    if not (os.path.isfile(rp) and os.path.isfile(sp)):
        return {"error": "the report or its sources could not be found"}
    with open(rp, encoding="utf-8") as fh:
        md = fh.read()
    sources = (_read_json(sp, {}) or {}).get("sources") or []
    v = _read_json(vp, {}) or {}
    old = list(v.get("deterministic_findings") or [])
    new, rep = repair_markdown(md, sources)
    after = verify.deterministic(new, sources)
    changed = new != md
    cleared = max(0, len(old) - len(verify.deterministic(md, sources)))     # gone because the rule itself changed
    if changed:
        for name, src in (("report.before-repair.md", md), ("verification.before-repair.json", v)):
            if not os.path.isfile(os.path.join(folder, name)):
                _write(os.path.join(folder, name), src)
        _write(rp, new)
        _learn(rep, t["kind"], tid)
    entry = {"at": time.time(), "by": by, "fixed": len(rep["fixed"]) if changed else 0,
             "removed": len(rep["removed"]) if changed else 0, "open": len(after), "cleared_by_rule": cleared,
             "version": FIX_VERSION}
    v.update({"deterministic_findings": after, "figure_fix_version": FIX_VERSION,
              "repairs": list(v.get("repairs") or []) + ([entry] if (changed or cleared) else [])})
    if v.get("judge") is not None and (changed or cleared):
        v["score"] = verify.score(after, v["judge"])
    _write(vp, v)
    if changed or cleared:
        n_open = _open_count(v)
        summary = str(t.get("summary") or "")
        summary2 = re.sub(r"\b\d+ open (verification )?findings\b", f"{n_open} open verification findings", summary)
        if summary2 != summary:
            _set_summary(tid, summary2)
        try:
            from . import studio
            studio._publish(t["engagement_id"], tid, ("verification.json", "report.md"))
        except Exception:
            pass
        store.event("report_repaired", dict(entry, task=tid), t["engagement_id"], tid)
        try:
            from . import scorecard
            scorecard.run(tid)
        except Exception:
            pass
        if by == "idle" and (entry["fixed"] or entry["removed"] or cleared):
            from . import schedule
            title = _title(md) or "a report"
            done = entry["fixed"] + entry["removed"] + cleared
            schedule.notice(None, None, "info", f"Fixed {done} point{'s' if done != 1 else ''} in “{title[:70]}”",
                            _notice_body(entry), task_id=tid)
    return {"fixed": entry["fixed"], "removed": entry["removed"], "open": len(after), "cleared": cleared, "changed": changed}


def _set_summary(tid, summary):
    """The open count changes; when the work was made does not (update_task would stamp it as just finished)."""
    from . import store
    with store._LOCK:
        store.conn().execute("UPDATE tasks SET summary = ? WHERE id = ?", (summary, tid))


def _title(md):
    m = re.search(r"^#\s+(.+)$", str(md or ""), re.M)
    return m.group(1).strip() if m else ""


def _notice_body(e):
    parts = []
    if e["fixed"]:
        parts.append(f"{e['fixed']} figure{'s' if e['fixed'] != 1 else ''} now shown in the source's own words")
    if e["removed"]:
        parts.append(f"{e['removed']} sentence{'s' if e['removed'] != 1 else ''} with a figure no source holds taken out")
    if e["cleared_by_rule"]:
        parts.append(f"{e['cleared_by_rule']} flag{'s' if e['cleared_by_rule'] != 1 else ''} on dates or timepoints, "
                     "which are not figures, closed")
    tail = f" {e['open']} still open." if e["open"] else " Nothing is open now."
    return ("While the computer was idle: " + "; ".join(parts) + "." + tail + " The version before is kept; Undo on the "
            "report puts it back.")


def undo(tid):
    """Put back the version before the first repair."""
    from . import store
    t = store.get_task(tid)
    if not t:
        return {"error": "no such task"}
    folder, rp, vp, _ = _paths(t)
    bm, bv = os.path.join(folder, "report.before-repair.md"), os.path.join(folder, "verification.before-repair.json")
    if not os.path.isfile(bm):
        return {"error": "this report has no earlier version to put back"}
    with open(bm, encoding="utf-8") as fh:
        _write(rp, fh.read())
    v = _read_json(bv, {}) or {}
    v.update({"figure_fix_version": FIX_VERSION, "undone": time.time()})   # the idle pass leaves an undone report alone
    _write(vp, v)
    for p in (bm, bv):
        try:
            os.remove(p)
        except OSError:
            pass
    try:
        from . import lessons
        lessons.mark_undone(tid)
    except Exception:
        pass
    n_open = _open_count(v)
    summary = str(t.get("summary") or "")
    _set_summary(tid, re.sub(r"\b\d+ open (verification )?findings\b", f"{n_open} open verification findings", summary))
    try:
        from . import studio
        studio._publish(t["engagement_id"], tid, ("verification.json", "report.md"))
    except Exception:
        pass
    store.event("report_repair_undone", {"task": tid}, t["engagement_id"], tid)
    return {"undone": True, "open": n_open}


def idle_repair(limit=IDLE_PER_PASS):
    """The idle pass's step: finished reports not looked at by this version of the repair, newest first."""
    from . import store
    rows = store.conn().execute("SELECT id FROM tasks WHERE kind IN (%s) AND status = 'done' ORDER BY created DESC LIMIT 200"
                                % ",".join("?" * len(KINDS)), KINDS).fetchall()
    looked, fixed = 0, 0
    for r in rows:
        if looked >= limit:
            break
        t = store.get_task(r["id"]) or {}
        _, rp, vp, _ = _paths(t)
        if not os.path.isfile(vp) or not os.path.isfile(rp):
            continue
        v = _read_json(vp, {}) or {}
        if int(v.get("figure_fix_version") or 0) >= FIX_VERSION or v.get("undone"):
            continue
        looked += 1
        got = repair_task(r["id"], by="idle")
        fixed += int(got.get("fixed") or 0) + int(got.get("removed") or 0) + int(got.get("cleared") or 0)
    return {"looked": looked, "fixed": fixed}
