"""The composer's Web search toggle (owner, 27 Nov 2026): when it is on, a question or lookup is answered from live web
results even when its wording names no web search; a request to make something still goes to its own tool. The
wording route ("search the web", "latest news") works with the toggle off. Nothing reaches a model server or the web."""
import os
import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ia_next import agent, app as app_module, providers, webanswer  # noqa: E402


def test_allowed_is_any_question_that_asks_for_no_deliverable():
    assert webanswer.allowed("Who founded Patagonia?")
    assert webanswer.allowed("what do my interviews say about advisors")
    assert not webanswer.allowed("Make a deck on AI shopping assistants")
    assert not webanswer.allowed("#themes on student AI use")
    assert not webanswer.allowed("")
    # the wording route still needs a web word
    assert webanswer.wants("search the web for Patagonia's founder") and not webanswer.wants("Who founded Patagonia?")


def _setup(monkeypatch):
    asked, model_calls = [], []
    monkeypatch.setattr(webanswer, "answer", lambda q, ledger=None, call=None, on_processor=False: asked.append(q) or {
        "reply": "1. Yvon Chouinard founded Patagonia (Patagonia, 1973): https://www.patagonia.com/company-history/",
        "items": [{"title": "Company history", "url": "https://www.patagonia.com/company-history/", "publisher": "Patagonia",
                   "date": "", "via": "search"}],
        "window": {"label": "any date"}, "seconds": 1.0, "found": 1, "kept": 1, "topic": "Patagonia", "model": "m"})

    def fake(model, system, messages, ledger, **kw):
        model_calls.append(messages)
        return "A plain reply.", None, SimpleNamespace(stop_reason="end_turn", content=[])
    monkeypatch.setattr(providers, "claude", fake)
    monkeypatch.setattr(agent, "studio_busy", lambda model: None)
    return asked, model_calls


def test_with_the_toggle_on_a_plain_question_is_answered_from_the_web(monkeypatch):
    asked, _ = _setup(monkeypatch)
    out = agent.turn(agent.new_conversation(), "Who founded Patagonia?", web=True)
    assert asked == ["Who founded Patagonia?"]
    assert out["reply"].startswith("1. Yvon Chouinard") and out["trace"][0]["tool"] == "web_answer"


def test_with_the_toggle_on_a_request_to_make_something_still_goes_to_the_model(monkeypatch):
    asked, model_calls = _setup(monkeypatch)
    agent.turn(agent.new_conversation(), "Make a deck on AI shopping assistants for the board", web=True)
    assert asked == [] and model_calls
    first_user = model_calls[0][0]["content"]
    text = first_user if isinstance(first_user, str) else " ".join(b.get("text", "") for b in first_user)
    assert "Web search is switched on for this message" in text                      # the model is told


def test_the_endpoint_passes_the_toggle_to_the_agent(monkeypatch):
    seen = []
    monkeypatch.setattr(agent, "turn", lambda cid, text, **kw: seen.append(kw) or {"reply": "ok", "trace": [], "usd": 0})
    client = TestClient(app_module.app)
    assert client.post("/api/conversations/conv_w/messages", json={"text": "Who founded Patagonia?", "web": True}).status_code == 200
    assert client.post("/api/conversations/conv_w/messages", json={"text": "Who founded Patagonia?"}).status_code == 200
    assert seen[0].get("web") is True and "web" not in seen[1]


def test_the_page_has_the_toggle_and_sends_it():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    html = open(os.path.join(root, "web", "index.html"), encoding="utf-8").read()
    js = open(os.path.join(root, "web", "app.js"), encoding="utf-8").read()
    assert 'id="webBtn"' in html and 'aria-pressed="false"' in html.split('id="webBtn"')[1][:200]
    assert "if (S.web) body.web = true;" in js and "LS.set('web', S.web)" in js
