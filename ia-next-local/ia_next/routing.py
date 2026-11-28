"""Routing rules and few-shot examples for the conversation model (owner, 27 Nov 2026).

The owner asked for a detailed set of rules that tell Qwen what to do with the common market-research requests, and the
top IA Next use cases as few-shot examples (100, then 150 more the same day). RULES go into the system prompt once
(byte-stable, so Ollama keeps it in its prompt cache). The examples live in routing_examples.json; each turn shows the
model only the K closest to the request (by the embedding model already on the card, words when it is unavailable),
because all 250 would take over 11,000 tokens of a 32K window on every turn. The examples ride in the turn's own message for that turn only
(agent._steps), so the conversation history does not grow with them.

block(said) -> the examples text for one request, or "". select(said, k, exclude) -> the chosen examples.
"""
import hashlib
import io
import json
import math
import os
import re
import threading

from . import config

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "routing_examples.json")
K = int(os.environ.get("IA_NEXT_ROUTING_EXAMPLES", "8"))      # 0 turns the examples off; the rules stay
PER_TOOL = 3                                                  # at most this many examples of one tool, so contrasts show

RULES = """Choosing what to do with a request (routing rules)

Decide what the person wants first, then call the one tool for it. Read the whole message, with the files, checked Library pages and hashtags listed at the top of it.

1. A question about outside, current facts (news, "latest", "what happened", "search the web", a price, a date, a release) goes to web_search with the question. Give its answer as it comes back: the links and dates are written by code. Never answer these from recall, and never start a research report for them unless the person asks for a report or for deep research.
2. A question about material already here (the Library, an engagement's files and findings, earlier work: "what do my interviews say", "what does my Library hold on X") goes to recall; a finished report the person names goes to read_report. Recall never stands in for new research or for web search.
3. New research (research, investigate, study the market, a market scan, deep research, an evidence base, a named data pack or publication, YouTube or Reddit as evidence for a report) goes to start_research_report. Each pack named, and the pack of each industry named, goes in packs: retail, higher_ed, healthcare, financial_services, insurance, travel_tourism, workforce, fundraising, government, energy, agriculture, executive_search, social_clubs, ai_trends, academic, creative_ai, social_listening. Outlets named go in publications, exactly as written. new_research_confirmed is true when the person asked for research in so many words.
4. The person chooses the sources. Files they attached and pages they checked in the Library are the evidence: pass their ids in source_ids and use nothing else, unless they also ask for fresh data or the packs. Never pull earlier Library pages into new work on your own.
5. A named output is made by its own tool, never by a research report in its place. When the engagement holds no findings yet, call the output's tool anyway: its plan card adds the research step.
   - deck, slides, presentation, pitch: start_deck (outline is the slides they listed, in their words; otherwise empty)
   - change one slide (slide 3 as a table, a shorter title): revise_slide; the same deck in another brand: rebrand_deck
   - journey map, customer or student journey, "map the experience of" a person: start_journey_map
   - personas, competitive analysis, gap analysis, executive brief or one-pager, strategy, recommendations, roadmap, PRD, service blueprint, case study, white paper, explainer, FAQ, research plan, UX review, technology audit, org chart, architecture map, timeline of events, study guide, flashcards, quiz: start_artifact with that kind (render_mode slides when they want it as slides)
   - a report written from the material already here, with no new research asked for: start_artifact kind report
   - themes, "what are the themes", topics across the sources, clustering answers: start_themes
   - mind map, diagram, flowchart, process flow, "visualize", infographic, poster: start_diagram (mode infographic for an infographic or a poster)
   - table, comparison grid, spreadsheet, "compare X across Y", entities with attributes: start_datatable (columns are the attributes named)
   - audio overview, podcast, something to listen to: start_audio_overview (debate and critique are formats); voices for a finished script: render_audio_overview
   - Reddit listening, social listening, what people say on Reddit, sentiment in a subreddit: start_social_analysis (subreddit names without r/; the period as asked)
   - analyse uploaded interviews, transcripts or documents: analyze_uploads
   - a link to a video or recording, or transcribe: transcribe_video with the link exactly as given
   - prototype, mockup, clickable screens, a concept to test: start_prototype (several screens are one prototype, listed in must_include)
   - a photo or illustration: generate_image; a short video clip: generate_video (it asks for approval); a video overview: start_audio_overview first
   - the person's resume, CV, cover letter or portfolio to improve, tailor to a job, write, reformat, humanize or review: start_career_doc (kind and mode; attached files in source_ids, an attached job posting also in job_source_ids; text pasted in the message is read by the tool, never copied into the call)
   - text pasted in the chat to humanize, tighten, proofread, shorten or change the tone of (a paragraph, a bio, an email, a few bullets): edit_copy with the ask as instruction; its reply is given as written
6. Several outputs in one message: one call per output, in the order named.
7. Work already running or done: is it finished, how far along: task_status; stop: stop_task; try again: retry_task; read or summarize a finished report: read_report; my engagements, what we have done: list_engagements; repeat it every week or month: schedule_task; email something to someone: send_email (it asks for approval).
8. Memory: remember only when asked (kind user for the person's own preferences, engagement for a client's terms); forget when asked.
9. Brand is nu for Northeastern, NU or #nu; deciem for DECIEM; otherwise nxt. Audience is who will read or hear the work, in the person's words.
10. Ask one short question and call no tool only when the answer would change the work (no output and no subject named). Thanks and small talk get a short reply and no tool.

Examples of requests close to the person's message come after it, marked as routing examples. They are not from the person; follow their pattern."""

try:                                    # (28 Nov) the packs that live in IA Next Local join the rule's pack list
    from . import localpacks as _lp
    if _lp.names():
        RULES = RULES.replace("ai_trends, academic, creative_ai, social_listening.",
                              "ai_trends, academic, creative_ai, social_listening, " + ", ".join(_lp.names()) + ".")
except Exception:
    pass

_LOCK = threading.Lock()
_CACHE = {}


def load():
    """The examples, as a list of dicts (id, category, request, tool, args, why, optional also and reply)."""
    with io.open(PATH, encoding="utf-8") as fh:
        return json.load(fh)["examples"]


def _digest():
    with io.open(PATH, "rb") as fh:
        return hashlib.sha1(fh.read()).hexdigest()[:12]


_WORD = re.compile(r"[a-z0-9#][a-z0-9'-]{1,}")
_STOP = set("the a an and or of to for in on at by with from this that these those our my your their is are be it its as "
            "me us we you i can could would please make give".split())


def _words(text):
    return [w for w in _WORD.findall(str(text or "").lower()) if w not in _STOP]


def _by_words(said, pool):
    """Fallback ranking when the embedder cannot be reached: shared words, rarer words counting more."""
    docs = [set(_words(e["request"])) for e in pool]
    q = set(_words(said))
    idf = {w: math.log(1 + len(docs) / (1 + sum(1 for d in docs if w in d))) for w in q}
    return [sum(idf[w] for w in q if w in d) for d in docs]


def _vectors(pool):
    """Example vectors from the Library's embedding model, computed once per file version (kept in memory)."""
    key = _digest()
    with _LOCK:
        got = _CACHE.get(key)
    if got is not None:
        return got
    from . import librarysearch
    vecs = librarysearch.embed([e["request"] for e in pool], background=False)
    with _LOCK:
        _CACHE.clear()
        _CACHE[key] = vecs
    return vecs


WAIT_SECONDS = 4.0          # a turn never waits longer than this for the embedder (the card may hold a picture job)
_POOL = None


def _by_meaning(said, pool):
    """Request-to-request similarity (symmetric: no retrieval instruction on either side). Runs in a worker so a busy
    card costs the turn at most WAIT_SECONDS; a slow first call still finishes and fills the cache for the next turn."""
    global _POOL
    from concurrent.futures import ThreadPoolExecutor
    from . import librarysearch

    def work():
        vecs = _vectors(pool)
        return vecs, librarysearch.embed([said], background=False)[0]
    with _LOCK:
        if _POOL is None:
            _POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="routing-embed")
    vecs, q = _POOL.submit(work).result(timeout=WAIT_SECONDS)

    def cos(a, b):
        num = sum(x * y for x, y in zip(a, b))
        den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1.0
        return num / den
    return [cos(q, v) for v in vecs]


def select(said, k=None, exclude=(), use_embedder=True):
    """The k examples closest to the request, at most PER_TOOL of one tool, best first. exclude: example ids to leave
    out (the routing evaluation leaves each example's own entry out)."""
    k = K if k is None else k
    said = str(said or "").strip()
    if not said or k <= 0:
        return []
    examples = load()
    pool = [e for e in examples if e["id"] not in set(exclude)]
    scores = None
    if use_embedder and config.LOCAL:
        try:                                      # ranked on the full set (its vectors are cached), excluded ids dropped
            full = _by_meaning(said, examples)
            keep = {e["id"] for e in pool}
            scores = [s for e, s in zip(examples, full) if e["id"] in keep]
        except Exception:
            scores = None
    if scores is None:
        scores = _by_words(said, pool)
    ranked = sorted(zip(pool, scores), key=lambda p: -p[1])
    out, per = [], {}
    for e, _s in ranked:
        t = e.get("tool") or "(no tool)"
        if per.get(t, 0) >= PER_TOOL:
            continue
        per[t] = per.get(t, 0) + 1
        out.append(e)
        if len(out) >= k:
            break
    return out


def _call_text(tool, args):
    shown = {a: v for a, v in (args or {}).items() if v not in ("", None, [])}
    return f"{tool}({json.dumps(shown, ensure_ascii=False)})" if shown else f"{tool}()"


def line(e):
    """One example as one line: the request, the call(s) it gets, and the rule it shows."""
    if not e.get("tool"):
        act = f'no tool, reply: "{e.get("reply", "")}"'
    else:
        act = " then ".join(_call_text(c["tool"], c.get("args")) for c in [e] + list(e.get("also") or []))
    return f'"{e["request"]}" -> {act}  ({e.get("why", "")})'


def block(said, k=None, exclude=(), use_embedder=True):
    """The routing examples for one request, as the text appended to the person's message for this turn, or ""."""
    return text_for(select(said, k, exclude, use_embedder))


def text_for(chosen):
    if not chosen:
        return ""
    return ("(Routing examples for this request, chosen by IA Next, not written by the person. Pick the tool the way "
            "these do:\n" + "\n".join("- " + line(e) for e in chosen) + ")")


def with_block(message, text):
    """A copy of a user message with the examples appended; the stored conversation is left as it was."""
    if not text:
        return message
    content = message.get("content")
    if isinstance(content, str):
        return dict(message, content=content + "\n\n" + text)
    if isinstance(content, list):
        return dict(message, content=list(content) + [{"type": "text", "text": text}])
    return message
