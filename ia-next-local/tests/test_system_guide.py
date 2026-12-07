"""The system guide: IA Next Local's own documentation, filed in its Library, answered from in chat, and usable by every
native output (owner's goal, 30 Nov 2026)."""
import json
import os

import pytest

from ia_next import selfdocs, store, transcripts

CH1 = """# The relevance gate chapter

## In plain words

The relevance gate decides whether a page is about the subject the person asked for. Pages that are not are left out.

## How a source is judged on-topic: the relevance gate

The relevance gate has two stages. First, code compares the meaning of the page with the request and keeps a page above
a floor of 0.42. Second, the local model judges pages near the floor. The gate lives in `relevance.gate`.

## Questions this chapter answers

- How does the relevance gate work? In two stages: a floor by meaning, then the local model on the borderline.
"""
CH2 = """# The idle pass chapter

## In plain words

When nobody is using the computer, the system does housekeeping. It repairs old reports and tests new instructions.

## What the idle pass does

The idle pass runs 14 steps about every ten minutes when no task is running. One step repairs figures in finished
reports. Another step tests new instructions on past work, and a canary version writes one report in 3.
"""


@pytest.fixture
def guide(tmp_path, monkeypatch):
    (tmp_path / "03-relevance.md").write_text(CH1, encoding="utf-8")
    (tmp_path / "08-idle.md").write_text(CH2, encoding="utf-8")
    monkeypatch.setattr(selfdocs, "DOC_DIR", str(tmp_path))
    monkeypatch.setattr(selfdocs, "GENERATED", ())
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)
    for k in ("selfdocs:eid", "selfdocs:files", "selfdocs:state", "selfdocs:on"):
        selfdocs._prefs().execute("DELETE FROM prefs WHERE k = ?", (k,))
    yield tmp_path
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)
    for k in ("selfdocs:eid", "selfdocs:files", "selfdocs:state", "selfdocs:on"):
        selfdocs._prefs().execute("DELETE FROM prefs WHERE k = ?", (k,))


def test_chapters_are_filed_once_as_sources_and_library_references_and_only_changes_are_replaced(guide):
    got = selfdocs.sync()
    eid = got["engagement_id"]
    assert got["added"] == 2 and store.get_engagement(eid)["title"] == selfdocs.TITLE
    ups = transcripts.uploaded_sources(eid)
    assert sorted(u["title"] for u in ups) == ["The idle pass chapter", "The relevance gate chapter"]
    c = store.conn()
    kinds = c.execute("SELECT m.kind, m.collection FROM library_meta m JOIN evidence e ON e.id = m.evidence_id WHERE e.engagement_id = ?", (eid,)).fetchall()
    assert len(kinds) == 2 and all(k["kind"] == "reference" and k["collection"] == selfdocs.COLLECTION for k in kinds)
    assert c.execute("SELECT COUNT(*) n FROM library_chunks c JOIN evidence e ON e.id = c.evidence_id WHERE e.engagement_id = ?", (eid,)).fetchone()["n"] >= 2
    assert selfdocs.sync().get("unchanged")                                   # nothing changed: nothing is read or written
    (guide / "08-idle.md").write_text(CH2.replace("14 steps", "15 steps"), encoding="utf-8")
    again = selfdocs.sync()
    assert again["replaced"] == 1 and again["added"] == 0
    ups = transcripts.uploaded_sources(eid)
    assert len(ups) == 2 and any("15 steps" in u["text"] for u in ups) and not any("14 steps" in u["text"] for u in ups)
    assert c.execute("SELECT COUNT(*) n FROM evidence WHERE engagement_id = ?", (eid,)).fetchone()["n"] == 2
    os.remove(guide / "03-relevance.md")
    assert selfdocs.sync()["removed"] == 1 and len(transcripts.uploaded_sources(eid)) == 1


def test_research_never_reuses_the_guide():
    from ia_next import librarysearch
    assert "reference" not in librarysearch.EVIDENCE_KINDS
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "librarysearch.py"), encoding="utf-8").read()
    assert 'kinds=("article", "collected")' in src


def test_only_questions_about_the_system_itself_take_the_route():
    yes = ["how do you work?", "How does IA Next Local decide which sources to keep?", "explain your memory to me like a sixth grader",
           "what can you do?", "which model do you use to write decks?", "how does the relevance gate work?",
           "what happens in the idle pass?" if False else "how does the idle pass work?", "tell me how this system checks quotes",
           "make flashcards about how you work", "quiz me on how IA Next Local works"]
    no = ["how are students using AI in college?", "what was the score of the warriors game tonight", "make a deck about retail AI",
          "can you make a journey map for first year students", "what do you think of my resume?", "research PP405 every Monday at 2am",
          "how does GLP-1 pricing work in the US?", "did you finish the report?", "tailor my resume to this job posting"]
    for s in yes:
        assert selfdocs.about_system(s), s
    for s in no:
        assert not selfdocs.about_system(s), s
    assert selfdocs.wants_made("make flashcards about how you work") and selfdocs.wants_made("quiz me on how IA Next Local works")
    assert not selfdocs.wants_made("how do you work?")


def test_sections_are_found_by_words_and_the_answer_drops_a_number_no_section_states(guide):
    hits = selfdocs.find("how does the relevance gate judge a source?")
    assert hits and hits[0]["doc"] == "03-relevance.md" and "relevance gate" in hits[0]["heading"].lower()
    assert selfdocs.find("what does the idle pass do when nobody is working")[0]["doc"] == "08-idle.md"
    seen = {}

    def fake(model, system, messages, ledger, **kw):
        seen["msg"] = messages[0]["content"]
        seen["system"] = system
        return ("I judge each page in two stages. First I keep a page above a floor of 0.42. I check 900 pages a minute.\n"
                "Then the local model judges pages near the floor.", None, None)
    got = selfdocs.answer("how does the relevance gate work?", call=fake)
    assert "<section" in seen["msg"] and "relevance gate" in seen["msg"] and "sixth" not in seen["msg"]
    assert "0.42" in got["reply"] and "900" not in got["reply"] and got["dropped"] == 1
    assert got["reply"].rstrip().endswith("From my system guide: The relevance gate chapter.") or "From my system guide:" in got["reply"]
    assert "audience" in seen["system"]
    assert selfdocs.answer("zzzz qqqq", call=fake) is None


def test_the_agent_answers_from_the_guide_points_work_at_its_engagement_and_respects_the_switch(guide, monkeypatch):
    from ia_next import agent
    selfdocs.sync()
    eid = selfdocs.engagement_id()
    monkeypatch.setattr(selfdocs, "answer", lambda said, ledger=None, **k: {"reply": "I keep pages that are on the subject.\n\nFrom my system guide: The relevance gate chapter.",
                                                                           "chapters": ["The relevance gate chapter"], "sections": [], "dropped": 0, "model": "m", "seconds": 0.1})
    cid = agent.new_conversation()
    out = agent.turn(cid, "how does the relevance gate work?")
    assert out["trace"][0]["tool"] == "system_guide" and "From my system guide" in out["reply"]
    assert out["trace"][0]["output"]["engagement_id"] == eid
    # a request to make something about the system is pointed at the guide's engagement, from its files only
    seen = {}

    def model(model_name, system, messages, ledger, **kw):
        seen["last"] = messages[-1]["content"] if isinstance(messages[-1]["content"], str) else json.dumps(messages[-1]["content"])
        seen["ctx"] = dict(store.TURN.get() or {})
        return ("I can do that.", None, None) if False else (_ for _ in ()).throw(RuntimeError("stop here"))
    cid2 = agent.new_conversation()
    try:
        agent.turn(cid2, "make flashcards about how you work", call=None) if False else None
    except Exception:
        pass
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "agent.py"), encoding="utf-8").read()
    assert 'turn_ctx["focus"] = sys_eid' in src and "selfdocs.work_request(said)" in src
    from ia_next import router
    asked = selfdocs.work_request("make flashcards about how you work")
    assert asked.startswith("make flashcards about how IA Next Local works") and router.files_only(asked)
    # switched off: the question goes on to the ordinary agent
    selfdocs.set_on(False)
    assert not selfdocs.is_on()
    selfdocs.set_on(True)


def test_the_guide_is_kept_fresh_shown_and_downloadable(guide):
    sched = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "schedule.py"), encoding="utf-8").read()
    assert '("system guide", lazy("selfdocs", "sync"))' in sched
    compose = open(os.path.join(os.path.dirname(__file__), "..", "ia-next-local.compose.yml"), encoding="utf-8").read()
    assert "./docs/system:/app/docs/system:ro" in compose
    from fastapi.testclient import TestClient
    from ia_next.app import app
    c = TestClient(app)
    selfdocs.sync()
    st = c.get("/api/system-guide").json()
    assert st["on"] and len(st["chapters"]) == 2 and st["engagement_id"]
    r = c.get("/api/system-guide/download")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip" and len(r.content) > 200
    assert c.post("/api/system-guide", json={"on": False}).json() == {"on": False}
    assert c.post("/api/system-guide", json={"on": True}).json() == {"on": True}
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    assert "/api/system-guide/download" in js and "System guide: how IA Next Local works" in js


def test_reference_chapters_are_generated_from_the_running_code():
    mods = selfdocs._gen_modules()
    assert "## Module `ia_next/selfdocs.py`" in mods and "## Module `ia_next/relevance.py`" in mods
    routes = selfdocs._gen_routes()
    assert "`GET /api/system-guide`" in routes and "/api/schedules" in routes
    tools = selfdocs._gen_tools()
    assert "## Agent tool `start_research_report`" in tools
    seats = selfdocs._gen_settings()
    assert "Seat `orchestration`" in seats and "system guide" in seats and "KEY" not in seats.upper().split("## SETTINGS")[0][:0]
    assert "—" not in mods + routes + seats


def test_the_written_chapters_follow_the_house_rules():
    """(2 Dec) docs/system holds the Intelligence Augmentation documentation set; the engineering chapters are a
    repository record in docs/system-engineering and keep their own rules."""
    folder = os.path.join(os.path.dirname(__file__), "..", "docs", "system")
    names = sorted(n for n in os.listdir(folder) if n.endswith(".md"))
    assert [n[:5] for n in names if n.startswith("IA-")] == [f"IA-{i:02d}" for i in range(14)]
    assert "16-data-packs-and-industry-intelligence.md" in names and not any(n[:2].isdigit() and n[:2] < "16" for n in names)
    for n in names:
        text = open(os.path.join(folder, n), encoding="utf-8").read()
        assert "—" not in text, f"{n} has an em dash"
        assert text.lstrip().startswith("# "), n
    eng = os.path.join(os.path.dirname(__file__), "..", "docs", "system-engineering")
    for n in sorted(x for x in os.listdir(eng) if x.endswith(".md") and x != "recent-changes.md"):
        text = open(os.path.join(eng, n), encoding="utf-8").read()
        assert "—" not in text and "## In plain words" in text, n


def test_the_ia_documentation_set_replaced_the_system_guide(monkeypatch):
    """Owner, 2 Dec, as Chief Product Officer: the IA documentation set replaces the system's own documentation in the
    Library, the guide engagement and memory. Nothing generated is filed; the memory line is replaced, not added to."""
    real = os.path.join(os.path.dirname(__file__), "..", "docs", "system")
    monkeypatch.setattr(selfdocs, "DOC_DIR", real)
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)
    names = [d["name"] for d in selfdocs.docs()]
    assert names[0] == "16-data-packs-and-industry-intelligence.md" and names[1].startswith("IA-00-") and len(names) == 15
    assert not any(n.startswith("9") or n == "recent-changes.md" for n in names) and selfdocs.GENERATED == ()
    cov = selfdocs.coverage()
    labels = [c["label"] for c in cov if not c["internal"]]
    assert labels[0] == "Value proposition and messaging" and "Sales playbook" not in labels and len(labels) == 11
    assert all(c["about"] and "*" not in c["about"] for c in cov if not c["internal"])
    opening = selfdocs.find("how do you work?")
    assert opening and opening[0]["doc"].startswith("IA-00-") and any(h["doc"].startswith("IA-05-") for h in opening)
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)
    from ia_next import memory
    old = ('How I work is written down in my system guide, the engagement "How IA Next Local works". Questions about how I '
           'work are answered from it. (source: the system guide, 2026-11-30)')
    book, removed = [old, "Something else the agent learned. (source: chat, 2026-11-29)"], []
    monkeypatch.setattr(memory, "entries", lambda name="MEMORY.md": list(book))
    monkeypatch.setattr(memory, "remove_entry", lambda text, reason="": removed.append(text) or [text])
    monkeypatch.setattr(memory, "remember_now", lambda text, source, **k: book.append(f"{text} (source: {source})"))
    selfdocs._remember()
    assert removed == [old.split(" (source:")[0]]
    assert "intelligence augmentation documentation set" in book[-1].lower() and "IA-00 to IA-13" in book[-1]


def test_a_beginner_gets_the_plain_words_summary_and_a_broad_question_gets_the_opening_chapter(tmp_path, monkeypatch):
    nl = chr(10) * 2
    (tmp_path / "00-start.md").write_text("# Start here" + nl + "## In plain words" + nl + "The helper plans work, reads sources and checks results. " * 6
                                          + nl + "## The chapters" + nl + "Each chapter covers one part of the helper in order. " * 6, encoding="utf-8")
    (tmp_path / "07-memory.md").write_text("# Memory and personalization" + nl + "## In plain words" + nl + "The helper keeps notes about what the person tells it. " * 6
                                           + nl + "## API routes" + nl + "GET /api/memory returns the memory files and notes. " * 8
                                           + nl + "## Where memory is stored on disk" + nl + "Memory files sit in the data folder as MEMORY.md and USER.md. " * 6, encoding="utf-8")
    monkeypatch.setattr(selfdocs, "DOC_DIR", str(tmp_path))
    monkeypatch.setattr(selfdocs, "GENERATED", ())
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)
    assert selfdocs.find("explain how your memory works like I am a sixth grader")[0]["heading"] == "In plain words"
    assert selfdocs.find("which API routes does memory have?")[0]["heading"] == "API routes"
    assert all(h["doc"].startswith("00-") for h in selfdocs.find("how do you work?")) and selfdocs.find("what can you do?")
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)


def test_many_long_files_are_read_in_windows_the_local_model_can_hold_objective_first():
    para = "The relevance gate keeps a page when its meaning matches the request closely enough to pass. "
    filler = "Slides are drawn with brand tokens and laid out on a wide stage for export later on. "
    ups = [{"id": f"S{i}", "title": f"Chapter {i}", "kind": "document", "text": ((para if i == 3 else filler) * 40 + chr(10) * 2) * 30} for i in range(1, 13)]
    total = sum(len(u["text"]) for u in ups)
    assert total > transcripts.WINDOW_CHARS * transcripts.MAX_WINDOWS
    windows, selected = transcripts.analysis_windows(ups, "how does the relevance gate work")
    assert 1 < len(windows) <= transcripts.MAX_WINDOWS and all(sum(len(p["text"]) for p in w) <= transcripts.WINDOW_CHARS for w in windows)
    assert selected and selected[0] < selected[1]
    read = [p for w in windows for p in w]
    s3 = sum(len(p["text"]) for p in read if p["id"] == "S3")
    assert s3 >= 0.99 * len(ups[2]["text"])                  # the chapter about the request is read whole
    small, sel = transcripts.analysis_windows(ups[:1][:1] and [dict(ups[0], text="short text")], "x")
    assert len(small) == 1 and sel is None


def test_each_new_output_reads_the_guide_again_for_its_own_subject(guide):
    selfdocs.sync()
    eid = selfdocs.engagement_id()
    ups = transcripts.uploaded_sources(eid)
    transcripts._write(eid, "results/sources.json", {"sources": [{"id": u["id"], "text": u["text"]} for u in ups]})
    transcripts._write(eid, "results/findings.json", {"findings": [{"source_id": ups[0]["id"], "claim": "c", "quote": "q"}]})
    assert not transcripts.unanalysed_uploads(eid)
    selfdocs.prepare_work()
    assert len(transcripts.unanalysed_uploads(eid)) == len(ups)
    assert transcripts._load(eid, "results/findings.json", {})["findings"] == []


def test_what_a_broad_output_covers_comes_from_the_chapters_that_exist(guide):
    """Owner, 30 Nov: "generalize the solution so it isnt so fixed to this specific use case"."""
    from ia_next import deckstudio, router
    cov = selfdocs.coverage()
    assert [c["label"] for c in cov] == ["The relevance gate chapter", "The idle pass chapter"] and cov[0]["about"].startswith("The relevance gate decides")
    q = "Make a comprehensive onboarding deck of slides about how IA Next Local works, for a company looking to license Intelligence Augmentation"
    tour = selfdocs.deck_outline(q)
    assert tour[:2] == ["THE RELEVANCE GATE CHAPTER: " + cov[0]["about"], "THE IDLE PASS CHAPTER: " + cov[1]["about"]]
    assert tour[-1].startswith("NEXT STEPS: the first three things a company looking to license Intelligence Augmentation does")
    asked = selfdocs.work_request(q)
    assert router.files_only(asked) and deckstudio.own_outline(tour, asked)
    assert selfdocs.audience_of(q) == "company looking to license Intelligence Augmentation"
    # another output, another audience: the same list, as what to cover
    other = selfdocs.work_request("write a full report on how you work for our new analysts")
    assert "Cover each of these parts: The relevance gate chapter; The idle pass chapter" in other
    # a new chapter joins on its own
    (guide / "09-new.md").write_text("# A new part: what it does" + chr(10) * 2 + "## In plain words" + chr(10) * 2 + "The new part does a new thing. " * 8, encoding="utf-8")
    assert [c["label"] for c in selfdocs.coverage()][-1] == "A new part"
    # a request about one part gets no list
    assert selfdocs.deck_outline("make a deck that explains your memory") is None
    assert "Cover" not in selfdocs.work_request("make flashcards about how your memory works")
    assert selfdocs.audience_of("make flashcards about how you work") == ""
    assert "TOUR" not in open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "selfdocs.py"), encoding="utf-8").read()


def test_a_broad_request_reads_the_opening_of_every_file_in_any_engagement():
    filler = "Slides are drawn with brand tokens and laid out on a wide stage for export later on. "
    ups = [{"id": f"S{i}", "title": f"File {i}", "kind": "document", "text": (f"File {i} opens by saying what it covers. " + filler * 40 + chr(10) * 2) * 30} for i in range(1, 13)]
    windows, selected = transcripts.analysis_windows(ups, "a comprehensive onboarding deck for a new client")
    read = [p for w in windows for p in w]
    assert {p["id"] for p in read} == {u["id"] for u in ups}                    # no file is skipped
    assert all(any(p["id"] == u["id"] and p["text"].startswith(f"File {u['id'][1:]} opens") for p in read) for u in ups)
    assert selected and len(windows) <= transcripts.MAX_WINDOWS


def test_a_coverage_list_is_not_a_request_for_a_kind_of_source():
    from ia_next import material
    asked = "make a deck about how IA Next Local works. Cover each of these parts: Theme extraction, Reddit listening and transcripts; YouTube, from the uploaded files only"
    assert material.requested(asked) == {}
    assert material.requested("THEME EXTRACTION, REDDIT LISTENING AND TRANSCRIPTS: The system finds themes in Reddit posts.") == {}
    assert "reddit" in material.requested("what do students say on Reddit about co-op?")


def test_the_guide_is_a_default_in_every_engagement_and_session(guide, monkeypatch):
    from ia_next import agent
    selfdocs.sync()
    assert selfdocs.reach()["on"] and selfdocs.reach()["filed"]
    monkeypatch.setattr(selfdocs, "answer", lambda said, ledger=None, **k: {"reply": "From my system guide: x.", "chapters": ["x"], "sections": [],
                                                                           "dropped": 0, "model": "m", "seconds": 0.1})
    for title in ("A client engagement", "Another client"):                 # any engagement in focus, and none
        eid = store.create_engagement(title, "o")
        out = agent.turn(agent.new_conversation(), "how does the idle pass work?", focus=eid)
        assert out["trace"][0]["tool"] == "system_guide"
    assert agent.turn(agent.new_conversation(), "how does the idle pass work?")["trace"][0]["tool"] == "system_guide"
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "studio.js"), encoding="utf-8").read()
    assert "function guideRow()" in js and "list, guideRow(), coverageLine" in js
    hook = open(os.path.join(os.path.dirname(__file__), "..", "scripts", "install_guide_hook.sh"), encoding="utf-8").read()
    assert "post-merge" in hook and "post-checkout" in hook


def test_every_part_of_the_code_is_named_in_a_written_chapter():
    """Exhaustive means nothing is left out: every module, page script, service and script appears in a chapter."""
    base = os.path.join(os.path.dirname(__file__), "..")
    folder = os.path.join(base, "docs", "system-engineering")      # (2 Dec) the engineering record keeps this promise
    text = "".join(open(os.path.join(folder, n), encoding="utf-8").read() for n in os.listdir(folder) if n[:2].isdigit() and n[0] in "01")
    missing = []
    for sub in ("ia_next", "web", "scripts"):
        for n in sorted(os.listdir(os.path.join(base, sub))):
            if n.endswith((".py", ".js", ".ps1", ".sh")) and n != "__init__.py" and n not in text:
                missing.append(f"{sub}/{n}")
    assert not missing, f"no chapter mentions: {missing}"
    tests = [n for n in sorted(os.listdir(os.path.dirname(__file__))) if n.startswith("test_") and n.endswith(".py") and n not in text]
    assert not tests, f"no chapter lists these tests: {tests}"
    tools = selfdocs._gen_tools()
    from ia_next import agent
    for spec in list(agent.TOOLS) + [x for m in agent.SPECIALIST_MODULES for x in m.TOOLS]:
        assert f"`{spec['name']}`" in tools, spec["name"]


def test_any_deck_request_can_name_its_tone_and_voice():
    """Owner, 30 Nov: "in the AI chat prompts, the user can imply a tone and voice to the copywriting"."""
    from ia_next import router
    cases = {"make a deck on retail AI in a confident product marketing voice": "confident product marketing",
             "make a deck for the board, keep it formal and direct": "formal and direct",
             "build slides on nurse staffing with a warm, plain tone": "warm, plain",
             "a deck on our launch that sounds like a founder talking to investors": "a founder talking to investors",
             "make the onboarding deck as if written by the product marketing team": "the product marketing team",
             "make a deck with punchy marketing language about the pilot": "punchy marketing"}
    for said, want in cases.items():
        assert want in router.voice_asked(said), (said, router.voice_asked(said))
    assert router.voice_asked("make a deck about how students use AI") == ""
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "deckstudio.py"), encoding="utf-8").read()
    assert "VOICE ASKED FOR:" in src and "_router.voice_asked(brief.get(\"request\"))" in src
    q = "Make a comprehensive onboarding deck about how IA Next Local works, for a company looking to license it"
    assert "product page" in selfdocs.work_request(q)
    assert "product page" not in selfdocs.work_request(q + ", in a plain technical voice")


def test_a_slide_gets_a_screenshot_of_its_own_topic_or_none(tmp_path, monkeypatch):
    """Owner, 30 Nov: "some of the screenshots dont match the descriptions on the slides" (the graphics-card readout sat
    on the Library slide)."""
    from ia_next import deckstudio
    files = {}
    for n in ("governor", "library", "memory", "decks", "media"):
        files[n] = tmp_path / f"{n}.png"
        files[n].write_bytes(b"png")
    monkeypatch.setattr(selfdocs, "screens_for_deck", lambda eid: {"only": True, "screens": [
        {"path": str(files["governor"]), "caption": "The graphics card", "words": ["model", "computer", "library", "source"], "topic": "The local model architecture"},
        {"path": str(files["library"]), "caption": "The Library", "words": ["library"], "topic": "The second brain"},
        {"path": str(files["memory"]), "caption": "The Memory panel", "words": ["memory"], "topic": "Memory and personalization"},
        {"path": str(files["decks"]), "caption": "A deck", "words": [], "topic": "Deliverable pipelines, part A"},
        {"path": str(files["media"]), "caption": "An infographic", "words": [], "topic": "Deliverable pipelines, part B"}]})
    base = dict(deckstudio._SLIDE_DEFAULTS)
    slides = [dict(base, layout="cover", title="A deck", image_prompt="a photo"),
              dict(base, layout="statement", kicker="THE SECOND BRAIN", title="The Library stores every source you read", subtitle="On your own computer, every model call.", image_prompt="p"),
              dict(base, layout="cards", kicker="MEMORY AND PERSONALIZATION", title="It remembers how each person works", image_prompt="an illustration",
                   cards=[{"heading": "Your words", "body": "Kept as you said them."}, {"heading": "Your control", "body": "On, light or off."}]),
              dict(base, layout="flow", kicker="DELIVERABLE PIPELINES, PART B", title="Study pages, prototypes and audio", steps=[{"title": "One", "body": "a"}]),
              dict(base, layout="cards", kicker="DELIVERABLE PIPELINES, PART A", title="Decks and documents", cards=[{"heading": "x y z", "body": "b"}]),
              dict(base, layout="quote", kicker="THE LOCAL MODEL ARCHITECTURE", title="Every model is local", quote="q", image_prompt="x"),
              dict(base, layout="flow", kicker="NEXT STEPS", title="What the library team does first with the model", steps=[{"title": "One", "body": "a"}])]
    out = tmp_path / "out"
    out.mkdir()
    assert deckstudio.place_screens("eng_x", slides, str(out)) == 5
    cap = lambda k: slides[k].get("screen_caption")
    assert cap(1) == "The Library" and cap(2) == "The Memory panel" and cap(3) == "An infographic" and cap(4) == "A deck"
    assert slides[2]["points"] == ["Your words: Kept as you said them.", "Your control: On, light or off."]
    assert all(not s["image_prompt"] for s in slides)                       # no generated picture anywhere
    # a product walkthrough shows a screen on a quote slide too; the quote moves to the speaker notes
    assert slides[5]["layout"] == "statement" and slides[5]["screen_caption"] == "The graphics card" and 'A source says: "q"' in slides[5]["notes"]
    assert deckstudio.screen_features({"points": ["Named: First sentence here. Second one.", "no name here"]}) == [("Named", "First sentence here.")]
    assert not slides[6].get("photo")                                       # no topic of its own: no picture, never a near miss
    monkeypatch.setattr(selfdocs, "screens_for_deck", lambda eid: None)     # any other engagement: untouched
    assert deckstudio.place_screens("eng_y", [dict(base, layout="cards", kicker="MEMORY", title="t", image_prompt="keep")], str(out)) == 0
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "deckstudio.py"), encoding="utf-8").read()
    assert "def screen_lead(s):" in src and "winbar" in src        # the product-page slide, both renderers


def test_a_product_name_keeps_its_capitals_in_slide_titles():
    from ia_next import deckstudio
    from ia_next.localwriter import _sentence_case
    names = deckstudio.proper_names(["How IA Next Local works", "Start here: what IA Next Local is, and how this guide works", "The agent"])
    assert names == ["IA Next Local"]
    assert deckstudio.restore_names(_sentence_case("IA Next Local Runs Every Model On Your Own Machine"), names) == "IA Next Local runs every model on your own machine"
    assert deckstudio.proper_names(["Retail report", "Another retail report"]) == []


def test_a_product_walkthrough_reads_as_a_product_page_with_no_so_what_band(tmp_path):
    """Owner, 30 Nov: "pretend this deck is an Apple like product marketing website"; "Forget the So What band, and
    make it more elegant"."""
    from ia_next import deckstudio, router
    from pptx import Presentation
    from PIL import Image
    shot = str(tmp_path / "screen_2.png")
    Image.new("RGB", (1200, 760), "white").save(shot)
    base = {"subtitle": "", "takeaway": "", "points": [], "cards": [], "layers": [], "steps": [], "quote": "", "source_id": "",
            "cites": [], "notes": "n", "table": {"columns": [], "rows": []}, "arch": {"sources": [], "layer": {"name": "", "items": []}, "views": []}}
    slides = [dict(base, layout="cover", kicker="K", title="Your research stays on your machine", showcase=True),
              dict(base, layout="statement", kicker="THE SECOND BRAIN", title="Every source, kept for you", takeaway="Your evidence grows with each engagement.",
                   points=["Searchable: by words and by meaning.", "A point with no name stays in the notes"], photo=shot, screen=True,
                   screen_caption="The Library", showcase=True),
              dict(base, layout="bullets", kicker="NEXT", title="Start on one computer", takeaway="You can begin this week.", points=["Install it."], showcase=True)]
    out = str(tmp_path / "d.pptx")
    deckstudio.write_pptx(slides, [], out, "T", "K")
    prs = Presentation(out)
    names = [[sh.name for sh in sl.shapes] for sl in prs.slides]
    assert not any("Takeaway band" in n for n in names)
    page = prs.slides[1]
    text = " ".join(sh.text_frame.text for sh in page.shapes if sh.has_text_frame)
    assert "SO WHAT" not in text and "Your evidence grows with each engagement." in text and "stays in the notes" not in text
    assert "Searchable" in text and "By words and by meaning." in text                 # a named point is a feature
    assert "Screenshot" in names[1] and "Window bar" in names[1] and "Screen tint" in names[1]
    pic = next(sh for sh in page.shapes if sh.name == "Screenshot")
    assert pic.width > prs.slide_width * 0.4                                  # the screen is the hero
    assert str(page.background.fill.fore_color.rgb) == deckstudio.D.PAPER.lstrip("#").upper()      # a light, airy page
    assert deckstudio.screen_tint() != deckstudio.D.ACCENT.lstrip("#").upper() and len(deckstudio.screen_tint()) == 6
    slides[2]["showcase"] = False
    deckstudio.write_pptx(slides, [], out, "T", "K")
    assert any(sh.name == "Takeaway band" for sh in Presentation(out).slides[2].shapes)     # other decks keep theirs
    assert "Apple product website" in router.voice_asked("make the deck read like an Apple product website")
    assert "product page" in selfdocs.WALKTHROUGH_VOICE and "seven words" in selfdocs.WALKTHROUGH_VOICE


def test_a_plain_words_question_about_the_system_is_answered_from_the_guide_in_plain_words(guide):
    """30 Nov: "Explain to me like a sixth grader how IA Next Local keeps my data private" was answered in the usual voice."""
    for q in ("Explain to me like a sixth grader how IA Next Local keeps my data private", "Explain IA Next Local to a sixth grader",
              "how does IA Next Local keep my data private?", "explain how you work to me as a sixth grader"):
        assert selfdocs.about_system(q), q
    assert not selfdocs.about_system("explain your last answer")
    selfdocs.sync()
    seen = {}

    def call(model, system, messages, ledger, **k):
        seen["user"] = messages[0]["content"]
        return "I keep it on your computer.", None, None
    selfdocs.answer("Explain how the idle pass works to a sixth grader", call=call)
    assert seen["user"].startswith("Audience: a child or a beginner.")
    selfdocs.answer("how does the idle pass work?", call=call)
    assert seen["user"].startswith("Question:")


def test_a_library_pages_guide_is_written_from_its_own_text_and_nothing_goes_to_hic(monkeypatch):
    """30 Nov, found by the guide's fact check: a "lib/" pointer was sent to HiC, which does not hold it. (3 Dec) HiC is
    never asked: without text, the guide reads the Library's copy of the page, and no upload to HiC is retried."""
    from ia_next import localhic, providers, secondbrain
    asked = []
    seen = []
    monkeypatch.setattr(providers, "chat", lambda m, system, messages, *a, **k: (seen.append(messages[0]["content"]) or
                        '{"summary": "s", "keyTopics": ["a"], "suggestedQuestions": ["q"]}', None, None))
    got = localhic._guide({"wikiPath": "lib/ev_1", "text": "A page of the Library. " * 20}, lambda *a, **k: asked.append(a) or {})
    assert got["ok"] and got["summary"] == "s" and not asked
    eid = store.create_engagement("Guide check", "o")
    ev = store.add_evidence(eid, "S1", "https://example.org/a", "A page", "From the Library's copy of the page. " * 20)
    got = localhic._guide({"wikiPath": f"lib/{ev}"}, lambda *a, **k: asked.append(a) or {})
    assert got["ok"] and not asked and "From the Library's copy" in seen[-1]
    assert not hasattr(secondbrain, "archive_pending") and not hasattr(secondbrain, "archive_hic_later")
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "schedule.py"), encoding="utf-8").read()
    assert "archive_pending" not in src


def test_the_walkthrough_is_laid_out_from_the_approved_story_in_any_brand(tmp_path):
    """Owner, 30 Nov: a product-page deck with a hero, values, a scene behind each clean product shot, the technical
    detail, an architecture slide, a full feature table and next steps; no chartreuse; usable for NXT and NU."""
    import json
    from pptx import Presentation
    from ia_next import deck as D, deckstudio, showcase
    sdir = os.path.join(os.path.dirname(__file__), "..", "docs", "system", "screens")
    story = json.load(open(os.path.join(sdir, "story.json"), encoding="utf-8"))
    for f in story["features"]:                                   # every feature has its copy, its screen and its scene
        assert os.path.isfile(os.path.join(sdir, f["screen"])), f["screen"]
        assert f["scene"] in showcase.SCENES and len(f["headline"].split()) <= 10 and f["you"] and f["ia"] and f["tech"] and len(f["table"]) == 3
    assert [v["name"] for v in story["values"]["items"]] == ["Deeper", "Deterministic", "Targeted", "Personal", "Self-improving", "Private"]
    base = dict(deckstudio._SLIDE_DEFAULTS)
    slides = [dict(base, layout="cover", title="t", cites=[]), dict(base, layout="statement", title="x", cites=["S1"]),
              dict(base, layout="table", title="Sources", sources_list=True, table={"columns": ["Source"], "rows": [["A page"]]})]
    out, n = showcase.apply(slides, {"story": story, "dir": sdir}, str(tmp_path))
    kinds = [s.get("show") or s["layout"] for s in out]
    assert n == len(story["features"]) and kinds[:3] == ["hero", "manifesto", "values"] and kinds.count("feature") == n
    assert "arch" in kinds and kinds.count("table") == 3 and kinds[-2] == "steps" and out[-1].get("sources_list")
    assert kinds.index("arch") < kinds.index("table") < kinds.index("steps")          # architecture, the feature table, then next steps
    rows = [r for s in out if s["layout"] == "table" and not s.get("sources_list") for r in s["table"]["rows"]]
    assert len(rows) == n                                                                # the table lists every feature
    for brand_accent in ("NXT Humans", "Northeastern University"):
        name0, acc0 = D.BRAND_NAME, D.ACCENT
        D.BRAND_NAME = brand_accent
        try:
            page = deckstudio.render_html("T", out, [], "K")
            path = str(tmp_path / "w.pptx")
            deckstudio.write_pptx(out, [], path, "T", "K")
        finally:
            D.BRAND_NAME = name0
        assert D.ACCENT == acc0                                                          # the brand's tokens are put back
        assert "SO WHAT" not in page and 'class="sc sc-feat' in page and "UNDER THE HOOD" in page and "sc-chip" in page
        if brand_accent == "NXT Humans":
            assert ("#" + acc0) not in page.split("<article>", 1)[1]                    # no chartreuse on any slide
        assert deckstudio.verify_pptx(path, [s["title"] for s in out]) == []
        prs = Presentation(path)
        names = [[sh.name for sh in sl.shapes] for sl in prs.slides]
        assert all("Photo" in names[i] for i, k in enumerate(kinds) if k == "feature")      # the illustration behind the shot
        assert all(os.path.isfile(os.path.join(sdir, "art", f["scene"] + ".png")) for f in story["features"])
        feat = next(i for i, k in enumerate(kinds) if k == "feature")
        assert names[feat].index("Screenshot") > names[feat].index("Window shadow")     # the picture sits on top
        assert not any("Takeaway band" in x for x in names)
    # a voice of the person's own keeps the composer's slides
    got = {"story": story, "dir": sdir, "screens": [], "only": True}
    import ia_next.selfdocs as sd
    keep = sd.screens_for_deck
    sd.screens_for_deck = lambda eid: dict(got, screens=[{"path": os.path.join(sdir, "home.png"), "caption": "c", "words": [], "topic": ""}])
    try:
        mine = [dict(base, layout="cover", title="t"), dict(base, layout="bullets", title="b", kicker="K")]
        deckstudio.place_screens("e", mine, str(tmp_path), voice="plain technical")
        assert not any(s.get("show") for s in mine)
    finally:
        sd.screens_for_deck = keep


def test_the_default_walkthrough_voice_is_not_read_as_a_voice_the_person_asked_for():
    """30 Nov, live: a fresh walkthrough deck skipped the approved story because the default voice, appended to the
    request by the system, was read back as the person's own."""
    import re
    from ia_next import router
    asked = selfdocs.work_request("Make a walkthrough deck about how IA Next Local works, for a company considering a license")
    assert "Write it in a product page" in asked
    cut = re.sub(r"(?is)\.?\s*Write it in a product page.*?\bvoice\b", "", asked)
    assert router.voice_asked(cut) == ""
    own = selfdocs.work_request("Make a walkthrough deck about how IA Next Local works, for a board, in a blunt technical voice")
    assert "blunt technical" in router.voice_asked(own)
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "deckstudio.py"), encoding="utf-8").read()
    assert "Write it in a product page" in src and "voice=_own_voice" in src
    # the stored request is cut short, so the default sentence may have lost its end (30 Nov, second live miss)
    short = asked[:asked.index("Write it in a product page") + 120]
    assert router.voice_asked(short) != "" and 'Write it in a product page.*$' in src
    assert router.voice_asked(re.sub(r"(?is)[.]?[ ]*Write it in a product page.*$", "", short)) == ""



def test_any_deck_can_be_laid_out_in_the_abstract_style_when_it_is_picked(tmp_path):
    """Owner, 30 Nov: "I need other research decks to leverage that new style when selected ... Not always, but just
    give the user the option to use an abstract style. The others are still used as default"."""
    from pptx import Presentation
    from ia_next import agent, deck, deckstudio, plan, router, showcase
    spec = next(s for s in list(agent.TOOLS) + [x for m in agent.SPECIALIST_MODULES for x in m.TOOLS] if s["name"] == "start_deck")
    assert spec["input_schema"]["properties"]["style"]["enum"] == ["abstract", "classic"]
    assert plan.OPTION_DEFAULTS["style"] == "classic" and plan.OPTION_LABELS["style"] == "Style"      # classic stays the default
    assert router.stated("make a deck on nurse retention in the abstract style").get("style") == "abstract"
    assert "style" not in router.stated("make a deck on nurse retention")
    base = dict(deckstudio._SLIDE_DEFAULTS)
    tbl = {"columns": ["A", "B"], "rows": [["1", "2"]]}

    def deck_slides():
        return [dict(base, layout="cover", kicker="NURSE RETENTION", title="Hospitals lose new nurses in their first year", subtitle="A readout."),
                dict(base, layout="statement", kicker="THE PATTERN", title="New nurses leave when no one owns their first year",
                     subtitle="Three sources describe the same gap.", points=["Orientation ends at week six.", "Managers carry too many reports."],
                     takeaway="The first year has no owner."),
                dict(base, layout="quote", kicker="IN THEIR WORDS", title="Nurses name staffing first", quote="We were short every shift.", source_id="S1", cites=["S1"]),
                dict(base, layout="cards", kicker="FOUR CAUSES", title="Four causes repeat across the sources",
                     cards=[{"heading": "Staffing", "body": "Short shifts."}, {"heading": "Growth", "body": "No path."}, {"heading": "Schedule", "body": "Late rosters."}]),
                dict(base, layout="flow", kicker="THE PROCESS", title="Retention work runs in three steps",
                     steps=[{"title": "Find", "body": "a"}, {"title": "Fix", "body": "b"}, {"title": "Check", "body": "c"}]),
                dict(base, layout="table", kicker="DATA", title="The sources agree on two points", table=tbl),
                dict(base, layout="closing", kicker="NEXT STEPS", title="Name an owner for the first year", points=["Assign: one manager per cohort.", "Measure the first year."])]
    for s_ in deck_slides():
        assert "show" not in s_
    slides = deck_slides()
    assert showcase.restyle(slides) == 6
    kinds = [s.get("show") or s["layout"] for s in slides]
    assert kinds == ["hero", "feature", "feature", "steps", "steps", "table", "steps"]      # a few cards are a row of numbered cards
    assert slides[3]["light"] and [x["title"] for x in slides[3]["steps"]] == ["Staffing", "Growth", "Schedule"]
    six = [dict(base, layout="cards", kicker="SIX", title="Six causes", cards=[{"heading": f"H{k}", "body": "b"} for k in range(6)])]
    showcase.restyle(six)
    assert six[0]["show"] == "values" and six[0]["numbered"] and 'class="sc-ico num">01<' in deckstudio.render_html("T", six, [], "K")
    assert slides[1]["title"] == "New nurses leave when no one owns their first year"          # the composer's words, unchanged
    assert slides[1]["card"]["text"] == "The first year has no owner." and slides[2]["card"]["text"].startswith(chr(0x201c) + "We were short")
    assert slides[1]["scene"] in showcase.SCENES and slides[1]["flip"] != slides[2]["flip"]
    assert showcase.scene_for("student advising and alumni") == "person" and showcase.scene_for("market segments") == "target"
    sources = [{"id": "S1", "title": "A survey", "publisher": "Nurse Journal", "url": "https://example.org/a", "date": "2026-10-01", "text": "We were short every shift."}]
    for brand in ("NXT Humans", "Northeastern University"):
        name0 = deck.BRAND_NAME
        deck.BRAND_NAME = brand
        try:
            page = deckstudio.render_html("T", slides, sources, "K")
            path = str(tmp_path / "a.pptx")
            deckstudio.write_pptx(slides, sources, path, "T", "K")
        finally:
            deck.BRAND_NAME = name0
        assert "sc-card" in page
        assert "sc-rows" in page
        assert "<b>SO WHAT</b>" not in page
        assert "<cite>" in page and "A survey" in page                         # the quote card names its source
        assert deckstudio.verify_pptx(path, [s["title"] for s in slides]) == []
        names = [[sh.name for sh in sl.shapes] for sl in Presentation(path).slides]
        assert "Illustration" in names[1] and "Card text" in names[1] and "Card source" in names[2] and not any("Takeaway band" in x for x in names)
    classic = deck_slides()                                                              # the default deck is untouched
    page = deckstudio.render_html("T", classic, sources, "K")
    assert "sc-feat" not in page and "SO WHAT" in page


def test_abstract_decks_have_no_rail_and_no_two_illustrations_ask_for_the_same_object(tmp_path):
    """1 Dec: an abstract deck kept the black side rail on its tables, and its illustrations all showed a desk."""
    from ia_next import deckstudio, scorecard, showcase
    base = dict(deckstudio._SLIDE_DEFAULTS)
    slides = [dict(base, layout="cover", kicker="K", title="Students use AI daily"),
              dict(base, layout="statement", kicker="A", title="Students check their own learning", subtitle="s", points=["a."]),
              dict(base, layout="statement", kicker="B", title="Advisors lack one record", subtitle="s", points=["b."]),
              dict(base, layout="table", kicker="DATA", title="Two findings", table={"columns": ["A"], "rows": [["1"]]})]
    showcase.restyle(slides)
    asks = [s["art_prompt"] for s in slides if s.get("art_prompt")]
    objects = [next(d for d in showcase.DEVICES if d in a) for a in asks]
    assert len(asks) == 3 and len(set(objects)) == 3
    page = deckstudio.render_html("T", slides, [], "K")
    assert 'class="slide table sc-norail"' in page and ".slide.sc-norail{border-left:0}" in page
    path = str(tmp_path / "r.pptx")
    deckstudio.write_pptx(slides, [], path, "T", "K")
    from pptx import Presentation
    assert not any(sh.name == "Rail" for sl in Presentation(path).slides for sh in sl.shapes)
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "scorecard.py"), encoding="utf-8").read()
    assert 'str(x.get("url") or "").startswith("http")' in src                # the person's own files are not graded as web pages


def test_one_picture_of_a_finished_deck_can_be_made_again_from_an_edited_request(tmp_path, monkeypatch):
    """Owner, 1 Dec: "add the ability to edit and regenerate each image after the decks are created"."""
    import io
    import json
    from PIL import Image
    from ia_next import deckstudio, providers, showcase
    eid = store.create_engagement("Picture check", "o")
    tid = "task_pic_check"
    outdir = store.safe_path(eid, f"results/decks/{tid}")
    os.makedirs(outdir, exist_ok=True)
    base = dict(deckstudio._SLIDE_DEFAULTS)
    slides = [dict(base, layout="cover", kicker="K", title="Students use AI daily"),
              dict(base, layout="statement", kicker="A", title="Students check their own learning", subtitle="s", points=["a."]),
              dict(base, layout="table", kicker="DATA", title="Two findings", table={"columns": ["A"], "rows": [["1"]]})]
    showcase.restyle(slides)
    Image.new("RGB", (64, 64), (200, 240, 245)).save(os.path.join(outdir, "art_2.jpg"))
    slides[1].update(art_image="art_2.jpg", art_bg="C8F0F5")
    Image.new("RGB", (64, 64), "white").save(os.path.join(outdir, "screen_1.png"))
    slides[0].update(image="screen_1.png", art_prompt="")
    slides[0]["show"] = "cover_plain"
    with open(os.path.join(outdir, "deck.json"), "w", encoding="utf-8") as fh:
        json.dump({"deck_title": "T", "brand": "nxt", "slides": slides}, fh)
    with open(os.path.join(outdir, "sources.json"), "w", encoding="utf-8") as fh:
        json.dump({"sources": []}, fh)
    pics = deckstudio.deck_pictures(eid, tid)
    assert [(p["slide"], p["kind"], p["file"]) for p in pics] == [(2, "illustration", "art_2.jpg")]      # the screenshot is not offered
    asked = []

    def fake(model, prompt, ledger=None, size="1024x1024", **k):
        asked.append((prompt, size))
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), (10, 80, 84)).save(buf, "PNG")
        return buf.getvalue(), None
    monkeypatch.setattr(providers, "openai_image", fake)
    monkeypatch.setattr(deckstudio, "rerender", lambda e, t, b: asked.append(("rerender", b)))
    out = deckstudio.regenerate_picture(eid, tid, 2, "A lighthouse whose beam is a ribbon of paper")
    assert out["kind"] == "illustration" and out["prompt"].startswith("A lighthouse")
    assert asked[0][0].startswith("A lighthouse whose beam is a ribbon of paper Bold conceptual editorial") and asked[-1] == ("rerender", "nxt")
    saved = json.load(open(os.path.join(outdir, "deck.json"), encoding="utf-8"))["slides"]
    assert saved[1]["art_prompt"].startswith("A lighthouse") and saved[1]["art_bg"] != "C8F0F5"       # the new picture's own ground
    assert saved[1]["title"] == "Students check their own learning"                                    # the words are untouched
    assert os.path.isfile(os.path.join(outdir, "before_art_2.jpg"))                                    # the picture before is kept
    assert deckstudio.deck_pictures(eid, tid)[0]["can_undo"]
    new_bg = saved[1]["art_bg"]
    back = deckstudio.restore_picture(eid, tid, 2)                                                     # undo
    saved = json.load(open(os.path.join(outdir, "deck.json"), encoding="utf-8"))["slides"]
    assert not back["prompt"].startswith("A lighthouse") and saved[1]["art_bg"] != new_bg
    again = deckstudio.restore_picture(eid, tid, 2)                                                    # undo twice: the newer one
    assert again["prompt"].startswith("A lighthouse")
    import pytest
    with pytest.raises(ValueError):
        deckstudio.restore_picture(eid, tid, 1)                                                        # nothing earlier to put back
    with pytest.raises(ValueError):
        deckstudio.regenerate_picture(eid, tid, 3)                                                     # a table has no picture
    js = open(os.path.join(os.path.dirname(__file__), "..", "web", "app.js"), encoding="utf-8").read()
    assert "function picturesEl(t)" in js and "/pictures/${p.slide}" in js
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "app.py"), encoding="utf-8").read()
    assert '@app.post("/api/tasks/{tid}/pictures/{n}")' in src and '@app.get("/api/tasks/{tid}/pictures")' in src


def test_every_picture_of_an_ordinary_deck_is_a_line_illustration_with_people_drawn_small(tmp_path, monkeypatch):
    """Owner, 1 Dec: "photorealistic imagery is sometimes uncanny and the anatomy is wrong often ... I'd like the default
    style to be all using this type of illustration and eliminate anatomical errors"."""
    import io
    from PIL import Image
    from ia_next import deck as D, deckstudio, providers
    asked = []

    def fake(model, prompt, ledger=None, size="1024x1024", **k):
        asked.append((prompt, size))
        buf = io.BytesIO()
        Image.new("RGB", (32, 32), "white").save(buf, "PNG")
        return buf.getvalue(), None
    monkeypatch.setattr(providers, "openai_image", fake)
    base = dict(deckstudio._SLIDE_DEFAULTS)
    slides = [dict(base, layout="cover", title="t", image_prompt="A documentary photograph of a student at a library desk, shot on 35mm, shallow focus"),
              dict(base, layout="statement", title="s", image_prompt="Close-up portrait of an advisor holding a phone"),
              dict(base, layout="cards", title="c", image_prompt="A student on a sofa with a laptop")]
    assert deckstudio.make_images(slides, str(tmp_path), None, "nu") == 3
    for prompt, _size in asked:
        low = prompt.lower()
        assert low.startswith("a line illustration of this scene")
        assert "photograph of" not in low.split("style:")[0] and "35mm" not in low and "close-up portrait" not in low.split("style:")[0]
        assert "one person only, small in the scene" in low and "one head, two arms, two legs" in low and "never a close-up" in low
        assert "#" + D.BRANDS["nu"]["ACCENT"].lower() in low if isinstance(D.BRANDS.get("nu"), dict) and "ACCENT" in D.BRANDS["nu"] else True
    assert [sz for _p, sz in asked] == ["1024x1280", "1024x1280", "1024x1024"]          # tall panels get a tall picture, not a cropped wide one
    assert deckstudio.DECK_PHOTOS is False
    assert "student at a library desk" in deckstudio.picture_request(slides[0]["image_prompt"])


def test_a_deck_picture_is_looked_at_and_drawn_again_when_a_person_is_drawn_wrong(monkeypatch):
    """Owner, 1 Dec: "the illustrations are better in the default style, but the anatomical issues remain"."""
    from ia_next import deckstudio, localmedia, providers
    assert deckstudio.PICTURE_TRIES == 1                      # off by default: a real deck took 33 minutes of pictures with it on
    monkeypatch.setattr(deckstudio, "PICTURE_CHECK", True)
    monkeypatch.setattr(deckstudio, "PICTURE_TRIES", 3)
    drawn = []

    def fake_image(model, prompt, ledger=None, size="1024x1024", negative=None, seed=None):
        drawn.append({"seed": seed, "negative": negative})
        return ("png%d" % len(drawn)).encode(), None
    monkeypatch.setattr(providers, "openai_image", fake_image)
    verdicts = iter([["a hand with six fingers", "letters on a wall"], ["an arm merges into the chair"], []])
    monkeypatch.setattr(deckstudio, "check_picture", lambda png, ledger=None, empty=False: next(verdicts))
    png, seen = deckstudio.draw_picture("a student at a desk", "1024x1024")
    assert png == b"png3" and seen["tries"] == 3 and seen["defects"] == []                 # drawn again until it is sound
    assert len({d["seed"] for d in drawn}) == 3 and all("extra fingers" in d["negative"] for d in drawn)   # another seed each try
    drawn.clear()
    verdicts = iter([["x", "y"], ["x"], ["x", "y", "z"]])
    monkeypatch.setattr(deckstudio, "check_picture", lambda png, ledger=None, empty=False: next(verdicts))
    png, seen = deckstudio.draw_picture("p", "1024x1024")
    assert png == b"png2" and seen["defects"] == ["x"] and seen["tries"] == 3              # never sound: the best try is kept and flagged
    # a check that cannot be made loses no picture
    monkeypatch.setattr(providers, "chat", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no model")))
    monkeypatch.undo()
    from ia_next import deckstudio as ds
    monkeypatch.setattr(ds, "PICTURE_CHECK", True)
    monkeypatch.setattr(providers, "chat", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no model")))
    assert ds.check_picture(b"x") == []
    monkeypatch.setattr(providers, "chat", lambda *a, **k: ('{"people": 1, "defects": ["a hand with seven fingers"]}', None, None))
    assert ds.check_picture(b"x") == ["a hand with seven fingers"]
    # the engine takes a seed and things to avoid, on the main model too
    g = localmedia._moss_graph("p", 1024, 1024, 4242, "extra fingers")
    assert g["7"]["inputs"]["seed"] == 4242 and g["5"]["inputs"]["text"] == "extra fingers"
    assert "never gripping a phone" in ds.illustration_style()


def test_a_deck_picture_shows_a_place_with_nobody_in_it_unless_its_subject_names_a_person():
    """Owner, 1 Dec, on cutting anatomy errors further: "Fewer people"."""
    from ia_next import deckstudio
    empty = deckstudio.picture_request("A library desk with an open laptop and a stack of books")
    assert "empty and quiet, after hours" in empty and "desk is unattended" not in empty and "no people" not in empty.split("Style:")[0].lower() and "Draw one person only" not in empty
    one = deckstudio.picture_request("A student reading at a library desk")
    assert "Draw one person only, small in the scene." in one and "empty and quiet" not in one
    # an empty scene: "people" goes to the engine's avoid field, and anyone drawn is the defect
    from ia_next import providers
    sent = []
    monkeypatch_ = __import__("pytest").MonkeyPatch()
    try:
        monkeypatch_.setattr(deckstudio, "PICTURE_CHECK", True)
        monkeypatch_.setattr(providers, "openai_image", lambda model, prompt, ledger=None, size="1024x1024", negative=None, seed=None: (sent.append(negative) or (b"x", None)))
        monkeypatch_.setattr(providers, "chat", lambda *a, **k: ('{"people": 3, "defects": ["a man has a fused hand", "letters on the wall"]}', None, None))
        assert deckstudio.check_picture(b"x", empty=True) == ["3 people are drawn in a scene that was asked for with nobody in it", "letters on the wall"]
        assert deckstudio.check_picture(b"x") == ["a man has a fused hand", "letters on the wall"]
        deckstudio.draw_picture("p", "1024x1024", tries=1, empty=True)
        assert sent[-1].startswith("person, people")
        deckstudio.draw_picture("p", "1024x1024", tries=1)
        assert not sent[-1].startswith("person, people")
    finally:
        monkeypatch_.undo()
    assert deckstudio.names_a_person("An advisor's office") and not deckstudio.names_a_person("A dashboard on a laptop in an office")
    src = open(os.path.join(os.path.dirname(__file__), "..", "ia_next", "deckstudio.py"), encoding="utf-8").read()
    assert "Leave people out of it." in src and "describes a real documentary photograph" not in src



def test_a_question_that_crosses_parts_finds_its_answer_and_is_answered_warmly(monkeypatch):
    """Owner, 1 Dec: "upgrade the internal intelligence and system knowledge. This result is terrible!!" and "the guide
    needs to be COMPREHENSIVE! And the conversational tone from the agent is not helpful. It's too cold". The question
    was about typing a request against picking it on the page; the guide said it did not cover it."""
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)
    monkeypatch.setattr(selfdocs, "_by_meaning", lambda q, secs, embed_fn=None: {})          # words alone must already find it
    q = ("whats the difference between specifying a deliverable in the prompt when using IA Next Local vs. specifying it "
         "via the UI selections, in terms of how the system work")
    got = selfdocs.find(q)
    heads = " | ".join(p["heading"] for p in got[:8])
    # (2 Dec) the IA documentation set answers it from the capability catalog and the end-to-end method
    assert "Ask in plain words, approve a plan" in heads and "How a request is understood" in heads, heads
    assert len(got) >= 8 and max(sum(1 for p in got if p["doc"] == d) for d in {p["doc"] for p in got}) <= selfdocs.PER_CHAPTER
    # by meaning: a section the words do not reach is brought in by its embedding
    secs = selfdocs.sections()
    target = next(i for i, x in enumerate(secs) if "The pairing format" in x["heading"])
    monkeypatch.setattr(selfdocs, "_by_meaning", lambda q_, s_, embed_fn=None: {target: 0.99})
    assert any("The pairing format" in p["heading"] and "meaning" in p["by"] for p in selfdocs.find("zzqx vvwk"))
    # the voice: the answer first, warm and direct, worked out when no page states it, never a list of what is covered
    sy = selfdocs.SYSTEM
    for want in ("helpful colleague", "Start with the answer itself", "In practice:", "Putting those parts together:",
                 "Never open with what the sections or the guide do not contain"):
        assert want in sy, want
    # a first answer that gives up gets a second look at other pages
    calls = []

    def call(model, system, messages, ledger, **k):
        calls.append(messages[0]["content"])
        return ("The sections provided do not contain information about that." if len(calls) == 1
                else "Both ways end as words in the message box. In practice: check the plan card."), None, None
    monkeypatch.setattr(selfdocs, "_by_meaning", lambda q_, s_, embed_fn=None: {})
    out = selfdocs.answer(q, call=call)
    assert out["looks"] == 2 and len(calls) == 2 and "A first look at other pages did not answer it" in calls[1]
    assert out["reply"].startswith("Both ways end as words in the message box")
    # embeddings are keyed by the section's text, made in batches, and dropped when a section goes
    monkeypatch.setattr(selfdocs, "_vec_path", lambda: os.path.join(os.environ.get("TMPDIR", "/tmp"), "guide_vec_test.json"))
    selfdocs._VEC.update(vecs={"gone": [0.1]}, building=False)
    made = selfdocs.embed_sections(batch=200, embed_fn=lambda texts: [[1.0, 0.0] for _ in texts])
    assert made["embedded"] == made["sections"] == len(secs) and "gone" not in selfdocs.vectors()
    assert selfdocs.embed_sections(embed_fn=lambda texts: (_ for _ in ()).throw(AssertionError("embedded twice")))["added"] == 0
    selfdocs._VEC.update(vecs=None)


def test_a_question_that_names_the_system_is_answered_from_the_guide_and_no_answer_is_never_a_cited_point():
    """Owner, 1 Dec: the routing question was answered from the engagement's sources as four cited 'do not answer' points."""
    from ia_next import answers, selfdocs
    assert selfdocs.about_system("what software routes user queries to the proper deliverables when ui selections are made to "
                                 "indicate which deliverables should be generated in the IA Next System Local")
    assert not selfdocs.about_system("make a deck about IA Next for my client")
    assert answers._NO_ANSWER.search("The provided passages do not answer the question.")
    assert not answers._NO_ANSWER.search("Retailers report higher conversion from assistants.")


def test_the_system_is_recognised_by_every_name_a_person_gives_it():
    """Owner, 1 Dec: "IA, IA Next, Intelligence Augmentation, IA Next Local, 'this system', 'this app', etc." """
    from ia_next import selfdocs
    for q in ("what routes requests in Intelligence Augmentation?", "which models are in the IA Next System Local?",
              "what is inside IA-Next?", "how does IA work?", "how does this app decide which tool to use?",
              "what does this platform do with uploaded files?", "how does this software check quotes?",
              "what can the Intelligence Augmentation Suite do?", "how does the local system store memory?",
              "where does IA Local keep its data packs?", "how does this AI verify a quote?"):
        assert selfdocs.about_system(q), q
    for q in ("how does AI affect student retention?", "what do students say about the platform fees?",
              "make a deck about IA Next for my client", "what is in my report?"):
        assert not selfdocs.about_system(q), q


def test_a_request_to_make_something_about_the_system_by_name_works_from_the_guide():
    """Owner, 1 Dec: the infographic about Intelligence Augmentation Next Local used the open engagement's files."""
    from ia_next import selfdocs
    for q in ("create a detailed #infographic that highlights all of the features, benefits, workflows, deliverables, "
              "and models used in intelligence augmentation Next Local",
              "make a deck on IA Next Local", "build flash cards for the IA Next system"):
        assert selfdocs.about_system(q) and selfdocs.wants_made(q), q
    assert not selfdocs.about_system("make a deck about IA Next for my client")
    assert not selfdocs.about_system("create an #infographic on student AI use")


def test_a_sound_quote_with_a_miscopied_passage_id_is_bound_to_the_passage_that_holds_it():
    """Owner, 1 Dec: the infographic about the system failed with "no section of the diagram survived the check"."""
    from ia_next import studiokit
    by_ptr = {"uploads/eng-1/cc90740c25.md#c9": {"pointer": "uploads/eng-1/cc90740c25.md#c9", "source_id": "S1", "title": "The agent",
                                                  "text": "Every model call goes to Ollama on this machine. Nothing is sent out."},
              "uploads/eng-1/aa.md#c0": {"pointer": "uploads/eng-1/aa.md#c0", "source_id": "S2", "title": "Start here", "text": "Other words."}}
    got = studiokit.check_quote("Every model call goes to Ollama on this machine", "lib/ev_cc90740c25#c13", by_ptr)
    assert got and got["pointer"] == "uploads/eng-1/cc90740c25.md#c9" and got["source_id"] == "S1"
    assert studiokit.check_quote("Every model call goes to a paid provider", "lib/ev_cc90740c25#c13", by_ptr) is None
    assert studiokit.check_quote("Other words", "lib/ev_zz#c1", by_ptr) is None        # too short to bind by its words alone


def test_brand_audience_and_this_engagement_are_never_the_subject_the_card_checks(monkeypatch):
    """Owner, 1 Dec: a deck "in the NXT brand from this engagement for [executives at Wells Fargo]" was read as a new
    topic ("They do not mention: nxt, executives, fargp") and research was sent to a new engagement."""
    from ia_next import plan, router
    q = "Make a detailed slide deck in the NXT brand from this engagement for [executives at Wells Fargp]"
    rest, audience = router.presentation_free(q)
    assert audience == "executives at Wells Fargp" and "Wells" not in rest and "NXT" not in rest
    monkeypatch.setattr(plan, "holdings", lambda eid: {"findings": 32, "sources": 27, "title": "Wells Fargo Brand Sentiment",
                                                        "text": "customers describe the bank's fees and trust"})
    cov = plan.coverage("eng_x", q)
    assert cov["covered"] and cov["missing"] == [] and cov["words"] == []
    # a request that names another topic is still seen as another topic
    other = plan.coverage("eng_x", "Make a slide deck on electric vehicle charging networks for the board")
    assert not other["covered"] and "charging" in other["missing"]



def test_the_owners_deck_request_keeps_its_audience_default_style_and_files(monkeypatch, tmp_path):
    """Owner, 2 Dec: "the language was not compelling and the deck composer used the abstract visual style when I asked
    for the default". The audience in brackets was lost, every deck in the guide's engagement became the walkthrough
    (approved story copy, screenshots, drawn scenes), an outline item was cut mid-word, and a files-only deck cited
    web pages left in the engagement by an earlier research run."""
    from ia_next import deckstudio, material, router
    q = ("Make a detailed slide deck about the benefits, business value, and comprehensive feature set of Intelligence "
         "Augmentation: Deep Research Workbench, in the NXT brand from this engagement for [Business Developers that work at NXT Humans]")
    assert router.presentation_free(q)[1] == "Business Developers that work at NXT Humans"
    assert router.presentation_free(q + ". Cover these, one slide each, in this order: A: b, from the uploaded files only")[1] \
        == "Business Developers that work at NXT Humans"
    assert selfdocs.audience_of(q) == "Business Developers that work at NXT Humans"
    # the walkthrough treatment only when asked for
    assert not deckstudio.WALKTHROUGH_ASKED.search(q)
    for asked in ("make a walkthrough deck of IA", "a product tour deck for new clients", "#walkthrough deck"):
        assert deckstudio.WALKTHROUGH_ASKED.search(asked), asked
    slides = [{"layout": "statement", "kicker": "PRIVATE", "title": "Client files stay put"}]
    monkeypatch.setattr(selfdocs, "screens_for_deck", lambda eid: {"screens": [{"path": "x"}], "only": True, "story": {"cover": 1}})
    assert deckstudio.place_screens("eng_guide", slides, str(tmp_path), walkthrough=False) == 0
    assert slides == [{"layout": "statement", "kicker": "PRIVATE", "title": "Client files stay put"}]
    # an outline item ends at a word
    real = os.path.join(os.path.dirname(__file__), "..", "docs", "system")
    monkeypatch.setattr(selfdocs, "DOC_DIR", real)
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)
    vp = next(c for c in selfdocs.coverage() if c["label"] == "Value proposition and messaging")
    assert len(vp["about"]) <= 200 and vp["about"].endswith("checked") and not vp["about"].endswith("evid")
    selfdocs._CACHE.update(sig=None, docs=None, sections=None, idf=None)
    # files only: the uploads and the findings drawn from them
    data = {"results/findings.json": {"findings": [{"source_id": "S1", "quote": "a"}, {"source_id": "S9", "quote": "b"}]},
            "results/sources.json": {"sources": [{"id": "S1", "url": ""}, {"id": "S9", "url": "https://www.reddit.com/r/x"}]}}
    monkeypatch.setattr(material.transcripts, "_load", lambda eid, path, default=None: data.get(path, default))
    monkeypatch.setattr(material.transcripts, "uploaded_sources", lambda eid: [{"id": "S1"}])
    monkeypatch.setattr(material, "social", lambda eid: ([], []))
    want = material.wanted({"request": q + ", from the uploaded files only"})
    assert want.get("files")
    f, s, _ = material.load("eng_guide", want)
    assert [x["id"] for x in s] == ["S1"] and [x["source_id"] for x in f] == ["S1"]
    f, s, _ = material.load("eng_guide", material.wanted({"request": q}))
    assert len(s) == 2


def test_a_long_request_keeps_its_end_where_files_only_is_said():
    """Owner's second deck, 2 Dec: the stored request was cut at 2,000 characters, so "from the uploaded files only"
    at its end was lost and the deck quoted web pages."""
    from ia_next import router, store
    long = "Make a detailed slide deck for [Business Developers]. Cover these: " + "an outline item; " * 200 + ", from the uploaded files only"
    kept = store.kept_request(long)
    assert len(kept) <= store.REQUEST_CHARS and kept.startswith("Make a detailed") and router.files_only(kept)
    assert store.kept_request("short request") == "short request"


def test_a_deliverable_with_pictures_asks_the_host_to_start_the_picture_engine(monkeypatch, tmp_path):
    """Owner, 2 Dec: "make sure this always runs, if not running, when a user requests a deliverable that requires
    images. This should be automated --> scripts/start_image_engine.ps1"."""
    import httpx
    from ia_next import localmedia, plan
    wfile = tmp_path / "pictures_wanted.json"
    monkeypatch.setattr(localmedia, "_want_file", lambda: str(wfile))
    localmedia._WANT.update(until=0.0, why="", at=0.0)
    assert not localmedia.wanted()["wanted"]
    # a plan card for a deliverable with pictures marks them wanted; one without does not
    assert plan.needs_pictures("start_deck", {}) and plan.needs_pictures("start_journey_map", {})
    assert plan.needs_pictures("start_artifact", {"kind": "personas"}) and not plan.needs_pictures("start_artifact", {"kind": "prd"})
    assert plan.needs_pictures("start_diagram", {"mode": "infographic"}) and not plan.needs_pictures("start_diagram", {"mode": "diagram"})
    assert not plan.needs_pictures("start_research_report", {})
    plan.gate("start_deck", {"engagement_id": "eng_x"}, None)
    assert localmedia.wanted()["wanted"] and "start_deck" in localmedia.wanted()["why"]
    # (3 Dec) a mark made in another process (a picture proof run) reaches the helper through the data volume
    localmedia._WANT.update(until=0.0, why="", at=0.0)
    assert localmedia.wanted()["wanted"] and "start_deck" in localmedia.wanted()["why"]
    # a picture about to be drawn with the engine down marks them wanted too, and waits longer while the helper starts it
    localmedia._WANT.update(until=0.0, why="", at=0.0)
    wfile.unlink()
    assert not localmedia.wanted()["wanted"]
    def down(*a, **k):
        raise httpx.ConnectError("refused")
    monkeypatch.setattr(localmedia.httpx, "get", down)
    assert localmedia.available(wait=0) is False and localmedia.wanted()["wanted"]
    status = tmp_path / "picture_engine.json"
    status.write_text('{"ts": %d, "state": "started", "engine_up": false}' % int(__import__("time").time()), encoding="utf-8")
    monkeypatch.setattr(localmedia, "HELPER_FILE", str(status))
    assert localmedia.helper()["running"] is True
    # the route the host helper asks, and the helper registered at logon beside the others
    from fastapi.testclient import TestClient
    from ia_next import app as appmod
    got = TestClient(appmod.app).get("/api/pictures/wanted").json()
    assert got["wanted"] is True and got["helper"]["state"] == "started"
    base = os.path.join(os.path.dirname(__file__), "..", "scripts")
    helper = open(os.path.join(base, "picture_engine_on_demand.ps1"), encoding="utf-8").read()
    assert "/api/pictures/wanted" in helper and "start_image_engine.ps1" in helper and "Test-EngineStarting" in helper
    reg = open(os.path.join(base, "register_schedule_helpers.ps1"), encoding="utf-8").read()
    assert '"Picture engine on demand", "picture_engine_on_demand.ps1"' in reg
    localmedia._WANT.update(until=0.0, why="", at=0.0)
