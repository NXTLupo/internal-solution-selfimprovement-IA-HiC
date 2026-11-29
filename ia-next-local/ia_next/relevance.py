"""Relevance to the request: one test for everything research keeps (owner, 28 Nov 2026).

The owner's rule: an item is kept because it is about what the person asked, never because of where it came from
("even if the industry data pack is selected, the videos need to be relevant to the prompt request"). HiC's version of
the rule (hic-unified-vision: "relevance is the objective, not the source type") scores every collected item against
the objective with a judge and admits nothing under 40 of 100. This module is that design on this machine:

1. One subject: the request's subject as research states it (router.subject_of), never the words that ordered the work.
2. Stage 1, by meaning: the local embedding model scores each item's title and opening against the subject. Clear fits
   are kept and clear misses dropped by ABSOLUTE floors (the old line, min(0.45, 0.62 x best), sank with a weak best
   and let a pancreatic-cancer drug and hormone-therapy blogs into hair-loss research).
3. Stage 2, the borderline band only: the resident local model judges subject and problem with HiC's anchored rubric
   (0 to 100; under 40 is dropped). Measured 28 Nov on four hair-loss runs: between 0.36 and 0.52 sat both a
   laser hair-growth device (0.42, on the subject) and a cancer drug (0.45, off it), so meaning alone cannot decide.
4. Fail open, honestly: when the embedder or the judge does not answer, nothing is dropped by that stage and the report
   says so. What the person picked or named is never judged.
"""
import hashlib
import json
import re
import threading

from . import config

# Floors by what is compared (title and opening of a source, a video title, a finding, a theme), measured on this
# machine's qwen3-embedding (see the module notes and tests/test_relevance_gate.py).
# Measured 28 Nov: sources (title + opening) on the subject 0.42 to 0.79, off it 0.37 to 0.45 in the same runs; findings
# (claim + quote) on the subject from 0.35; themes on the subject from 0.32, the off-subject one measured 24 Nov at 0.20.
KEEP = {"source": 0.52, "title": 0.52, "finding": 0.45, "theme": 0.45}
DROP = {"source": 0.36, "title": 0.40, "finding": 0.30, "theme": 0.25}
JUDGE_FLOOR = 40                 # HiC's COLLECTION_RELEVANCE_FLOOR: under 40 of 100 is off the subject
JUDGE_BATCH = 20
OPENING = 600                    # characters of an item's text read with its title, as HiC's judge reads them

_CACHE, _LOCK = {}, threading.Lock()


_LEAD = re.compile(r"(?i)^\s*(please\s+)?((do|run)\s+)?((deep|new|fresh|more)\s+)?research(\s+(on|into|about|for))?\s+")
_PACKS = re.compile(r"(?i)[,;]?\s*\b(using|with|from|in)\s+(the\s+)?[\w'&\- ]{2,40}?\s+(data\s+)?packs?\b")


def subject_of(request, engagement_id=""):
    """The request's subject, as the research step states it, without a research label ("Deep research on") or a pack
    clause ("using the Men's Health pack"): what is searched for is the subject, not how."""
    from . import router
    s = re.sub(r"[\[\]]", "", router.subject_of(str(request or ""), engagement_id or "", outputs=True) or "").strip()
    s = _LEAD.sub("", _PACKS.sub("", s)).strip(" ,;")
    return s[:1].upper() + s[1:] if s else s


def text_of(item):
    """The words an item is judged on: its title and the opening of its text."""
    return f"{item.get('title') or ''}. {str(item.get('text') or item.get('content') or '')[:OPENING]}".strip()


JUDGE_SYSTEM = (
    "You decide whether research items (sources, findings or themes) are about the research subject. Judge each item by "
    "its SUBJECT and the PROBLEM it addresses, never by a shared word: an item that only mentions the same word "
    "(students, health, AI, treatment) while being about something else is off the subject. Score each from 0 to 100: "
    "90 to 100 answers the subject directly; 70 to 89 is closely on it; 40 to 69 is tangential but informs it (an "
    "adjacent population, a cause, a side effect, an analogue in another industry); 0 to 39 is off the subject. Be "
    "strict: an item that shares only a buzzword scores under 40. Return every id exactly once.")
JUDGE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["scores"],
                "properties": {"scores": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["id", "score"],
                    "properties": {"id": {"type": "string"}, "score": {"type": "integer", "minimum": 0, "maximum": 100}}}}}}


def _key(subject, text):
    return hashlib.sha256(f"{subject}\n{text}".encode("utf-8", "ignore")).hexdigest()[:24]


def judge(subject, texts, ledger=None, ask=None):
    """{index: score 0-100} from the local model for each text, in batches; cached per (subject, text). Texts the model
    did not answer for are left out (the caller keeps them: fail open)."""
    out, todo = {}, []
    for i, t in enumerate(texts):
        k = _key(subject, t)
        with _LOCK:
            hit = _CACHE.get(k)
        if hit is not None:
            out[i] = hit
        else:
            todo.append(i)
    for b in range(0, len(todo), JUDGE_BATCH):
        part = todo[b:b + JUDGE_BATCH]
        listing = "\n".join(f"<source id=\"{n}\">{_clean(texts[i])[:OPENING + 160]}</source>" for n, i in enumerate(part))
        msg = f"<subject>{_clean(subject)[:600]}</subject>\n<sources>\n{listing}\n</sources>"
        try:
            got = (ask or _ask)(JUDGE_SYSTEM, msg, JUDGE_SCHEMA, ledger)
        except Exception:
            continue
        for row in (got or {}).get("scores") or []:
            try:
                n, s = int(str(row.get("id")).strip()), int(row.get("score"))
            except (TypeError, ValueError):
                continue
            if 0 <= n < len(part):
                out[part[n]] = max(0, min(100, s))
                with _LOCK:
                    _CACHE[_key(subject, texts[part[n]])] = out[part[n]]
    return out


def _clean(s):
    return re.sub(r"(?i)</?\s*(source|sources|subject)\b[^>]*>", " ", str(s or "")).replace("\x00", " ")


def _ask(system, msg, schema, ledger):
    from . import providers
    model = config.SEATS["analysis"]["primary"]
    text, _, _ = providers.claude(model, system, [{"role": "user", "content": msg}], ledger, max_tokens=1600,
                                  effort="low", json_schema=schema)
    return providers.parse_json(text)


def gate(subject, items, kind="source", text=text_of, protect=lambda it: False, use_judge=True, ledger=None,
         scores=None, ask=None):
    """Split `items` by relevance to `subject`. Returns {"kept", "dropped", "report"}; every item gets "relevance"
    (its meaning score) and, when judged, "judged" (0-100). Order of `kept` follows `items`."""
    report = {"kind": kind, "subject": subject[:200], "items": len(items), "kept": 0, "dropped": 0, "protected": 0,
              "judged": 0, "judge_dropped": 0, "embedder": "answered", "judge": "not needed"}
    if not items or not str(subject or "").strip():
        report.update(kept=len(items), embedder="not asked")
        return {"kept": list(items), "dropped": [], "report": report}
    if scores is None:
        from . import localrank
        scores = localrank.scores
    texts = [text(it) for it in items]
    sc = scores(subject, texts)
    if not sc:                                           # the embedder did not answer: nothing is removed by it
        report.update(kept=len(items), embedder="did not answer; nothing was dropped")
        return {"kept": list(items), "dropped": [], "report": report}
    keep_line, drop_line = KEEP[kind], DROP[kind]
    decision, band = {}, []
    for i, (it, s) in enumerate(zip(items, sc)):
        it["relevance"] = s
        if protect(it):
            decision[i] = True
            report["protected"] += 1
        elif s >= keep_line:
            decision[i] = True
        elif s < drop_line:
            decision[i] = False
        else:
            band.append(i)
    if band and use_judge and getattr(config, "RELEVANCE_JUDGE", True):
        verdicts = judge(subject, [texts[i] for i in band], ledger, ask)
        report["judged"] = len(verdicts)
        report["judge"] = "answered" if len(verdicts) == len(band) else (
            f"answered for {len(verdicts)} of {len(band)}; the rest were kept" if verdicts else "did not answer; the band was kept")
        for n, i in enumerate(band):
            v = verdicts.get(n)
            if v is not None:
                items[i]["judged"] = v
            decision[i] = v is None or v >= JUDGE_FLOOR
            report["judge_dropped"] += int(v is not None and v < JUDGE_FLOOR)
    else:
        for i in band:                                   # no judge: the band is kept (the clear misses are already out)
            decision[i] = True
        if band:
            report["judge"] = "off; the band was kept"
    kept = [it for i, it in enumerate(items) if decision[i]]
    dropped = [it for i, it in enumerate(items) if not decision[i]]
    report.update(kept=len(kept), dropped=len(dropped))
    return {"kept": kept, "dropped": dropped, "report": report}


def describe(report):
    """One plain line for the "How this was made" panel."""
    r = report or {}
    if not r.get("items"):
        return ""
    line = f"{r['kept']} of {r['items']} kept as on the subject"
    if r.get("judged"):
        line += f"; {r['judged']} borderline judged by the local model, {r.get('judge_dropped', 0)} of them dropped"
    if r.get("embedder") not in ("answered", None):
        line += f"; relevance scoring {r['embedder']}"
    return line
