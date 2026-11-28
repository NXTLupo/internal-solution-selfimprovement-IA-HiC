"""Themes as they are uncovered (owner, restated 28 Nov 2026: long research runs are acceptable only if themes are shown
as soon as they are uncovered and the evidence is stored for immediate chat). Findings pulled so far are grouped by
meaning (words when the embedder is away), each theme titled by its most central finding, written to the live card,
carried into the conversation's context and kept as an engagement note. Nothing reaches a model server."""
import json

from ia_next import agent, memory, store, studio

F = [{"claim": "Shoppers keep final approval of purchases on retailer sites", "quote": "q1", "source_id": "S1", "source": "A"},
     {"claim": "Retailers report higher conversion from AI referral traffic", "quote": "q2", "source_id": "S2", "source": "B"},
     {"claim": "Shoppers keep final approval before paying on retailer sites", "quote": "q3", "source_id": "S3", "source": "C"},
     {"claim": "Retailers report higher conversion and order value from AI referral traffic", "quote": "q4", "source_id": "S4", "source": "D"},
     {"claim": "Shoppers want final approval of purchases kept on retailer sites", "quote": "q5", "source_id": "S5", "source": "E"},
     {"claim": "Retailers see conversion gains from AI referral traffic this season", "quote": "q6", "source_id": "S6", "source": "F"}]


def _vecs(texts):
    """A stand-in embedder: shopper-approval claims and retailer-conversion claims point two ways."""
    return [[1.0, 0.1] if "approval" in t else [0.1, 1.0] for t in texts]


def test_findings_group_into_themes_titled_by_a_finding():
    st = studio.group_findings(F, None, _vecs)
    view = studio.themes_view(F, st)
    assert len(view) == 2 and {v["passages"] for v in view} == {3}
    assert all(v["name"] in [f["claim"] for f in F] for v in view)
    assert sorted(len(v["sources"]) for v in view) == [3, 3] and view[0]["quotes"]


def test_grouping_is_incremental_and_works_by_words_without_the_embedder():
    st = studio.group_findings(F[:2], None, None)
    assert st["done"] == 2
    st = studio.group_findings(F, st, None)
    assert st["done"] == 6 and sum(len(t["members"]) for t in st["themes"]) == 6
    assert len(st["themes"]) < 6                         # similar claims share a theme even by words


def test_the_live_card_gets_the_themes_and_chat_gets_them_at_once(monkeypatch):
    eid = store.create_engagement("Retail AI", "o")
    tid, _ = store.create_task(eid, "research_report", {"goal": "AI shopping assistants"}, 0, "k-live-themes")
    for f in F:
        studio.live(eid, tid, finding=f)
    studio.update_live_themes(eid, tid, vec_fn=_vecs)
    d = json.load(open(store.safe_path(eid, studio._task_rel(tid, "live.json")), encoding="utf-8"))
    assert len(d["themes"]) == 2
    store.update_task(tid, status="running")
    t = store.get_task(tid)
    got = studio.live_summary(t)
    assert got["findings"] == 6 and len(got["themes"]) == 2
    note = agent._live_note(t)
    assert note.startswith(" So far: 6 checked findings") and "themes so far:" in note
    assert "themes so far:" in agent.focus_context(eid)


def test_the_run_leaves_its_themes_in_engagement_memory():
    eid = store.create_engagement("Retail AI", "o")
    tid, _ = store.create_task(eid, "research_report", {"goal": "AI shopping assistants"}, 0, "k-remember")
    for f in F:
        studio.live(eid, tid, finding=f)
    out = studio.remember_run(eid, tid, {"goal": "How shoppers and retailers experience AI shopping assistants"})
    assert out and out.get("ok")
    notes = memory.scoped_notes("engagement", eid)
    assert notes and "Themes:" in notes[-1]["text"] and "How shoppers and retailers" in notes[-1]["text"]


def test_theme_titles_are_whole_words_and_never_a_bare_figure():
    long = ("Shopify enabled agentic checkout for ChatGPT by default for eligible stores, creating a new sales channel where "
            "AI agents can complete purchases without a browser")
    name = studio.theme_name(long)
    assert name == "Shopify enabled agentic checkout for ChatGPT by default for eligible stores"
    fig = [{"claim": "62% of shoppers are willing to let AI make some purchases", "quote": "q", "source_id": "S1"},
           {"claim": "Shoppers are willing to let AI handle price tracking and coupons", "quote": "q", "source_id": "S2"}]
    st = studio.group_findings(fig, None, lambda t: [[1.0, 0.0], [0.99, 0.05]])
    assert [v["name"] for v in studio.themes_view(fig, st)] == ["Shoppers are willing to let AI handle price tracking and coupons"]


def test_the_busy_reply_carries_the_themes_so_far():
    """28 Nov, live: "How is the research going?" during a run got the busy reply, which did not name what was found."""
    eid = store.create_engagement("Retail AI", "o")
    tid, _ = store.create_task(eid, "research_report", {"goal": "AI shopping assistants"}, 0, "k-desk-themes")
    for f in F:
        studio.live(eid, tid, finding=f)
    studio.update_live_themes(eid, tid, vec_fn=_vecs)
    store.update_task(tid, status="running")
    reply = agent.desk_reply([store.get_task(tid)], "How is the research going?")
    assert "So far: 6 checked findings" in reply and "Themes so far:" in reply
