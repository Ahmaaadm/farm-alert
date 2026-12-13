"""The "Get advice" page (/api/ask). A fake AI is used, so no real requests are spent."""
import json
import uuid

import pytest

from backend.app.routes import ask as ask_route
from backend.app.services.ai.provider import LLMUnavailable


class FakeAI:
    """Answers farming questions, refuses anything with 'football' in it, counts its calls."""

    def __init__(self, fail=False):
        self.calls, self.fail, self.kwargs = 0, fail, {}

    def complete(self, system, messages, **kwargs):
        self.calls += 1
        self.kwargs = kwargs
        if self.fail:
            raise LLMUnavailable("down")
        q = messages[-1]["content"]
        if "football" in q:
            return json.dumps({"ok": False})
        lang = "Arabic" if "written in Arabic" in system else "English"
        return json.dumps({"ok": True, "answer": f"[{lang}] Water early in the morning."})


@pytest.fixture()
def ai(app):
    fake = FakeAI()
    app.config["LLM_CLIENT"] = fake
    yield fake
    app.config.pop("LLM_CLIENT", None)


def q(text="When should I water my olive trees"):
    return f"{text} ({uuid.uuid4().hex[:6]})?"      # a new question each time (answers are shared)


def test_needs_login(client):
    assert client.post("/api/ask", json={"question": "hello there"}).status_code == 401
    assert client.get("/api/ask").status_code == 401


def test_answer_and_my_list(client, make_user, ai):
    h = make_user()["headers"]
    r = client.post("/api/ask", json={"question": q(), "lang": "en"}, headers=h)
    assert r.status_code == 200
    body = r.get_json()
    assert body["on_topic"] and body["answer"] == "[English] Water early in the morning."
    assert body["cached"] is False and body["left_today"] == ask_route.DAILY_LIMIT - 1
    assert ai.kwargs == {"max_tokens": 1200, "light": True}        # the cheap mode
    ar = client.post("/api/ask", json={"question": q(), "lang": "ar"}, headers=h).get_json()
    assert ar["answer"].startswith("[Arabic]")
    mine = client.get("/api/ask", headers=h).get_json()
    assert [i["id"] for i in mine["items"]] == [ar["id"], body["id"]]   # newest first
    assert mine["left_today"] == ask_route.DAILY_LIMIT - 2


def test_off_topic_gets_no_answer(client, make_user, ai):
    h = make_user()["headers"]
    body = client.post("/api/ask", json={"question": q("Who won the football cup")}, headers=h).get_json()
    assert body["on_topic"] is False and body["answer"] is None


def test_same_question_is_free_the_second_time(client, make_user, ai):
    a, b = make_user()["headers"], make_user()["headers"]
    question = q()
    client.post("/api/ask", json={"question": question}, headers=a)
    again = client.post("/api/ask", json={"question": "  " + question.upper().rstrip("?") + " "}, headers=b)
    assert again.get_json()["cached"] is True and ai.calls == 1
    assert again.get_json()["left_today"] == ask_route.DAILY_LIMIT        # saved answers don't count
    other_lang = client.post("/api/ask", json={"question": question, "lang": "ar"}, headers=b).get_json()
    assert other_lang["cached"] is False and ai.calls == 2


def test_bad_questions_never_reach_the_ai(client, make_user, ai):
    h = make_user()["headers"]
    assert client.post("/api/ask", json={"question": " ? "}, headers=h).status_code == 400
    assert client.post("/api/ask", json={"question": "x" * 301}, headers=h).status_code == 400
    assert ai.calls == 0


def test_daily_limit(client, make_user, ai, monkeypatch):
    monkeypatch.setattr(ask_route, "DAILY_LIMIT", 2)
    h = make_user()["headers"]
    assert client.post("/api/ask", json={"question": q()}, headers=h).status_code == 200
    assert client.post("/api/ask", json={"question": q()}, headers=h).status_code == 200
    r = client.post("/api/ask", json={"question": q()}, headers=h)
    assert r.status_code == 429 and "limit" in r.get_json()["error"] and ai.calls == 2


def test_ai_down(client, make_user, app):
    app.config["LLM_CLIENT"] = FakeAI(fail=True)
    try:
        h = make_user()["headers"]
        r = client.post("/api/ask", json={"question": q()}, headers=h)
        assert r.status_code == 503
        assert client.get("/api/ask", headers=h).get_json()["items"] == []    # nothing saved
    finally:
        app.config.pop("LLM_CLIENT", None)


def test_a_body_that_is_not_json_is_400(client, make_user, ai):
    h = make_user()["headers"]
    for body in ("just text", ["a", "list"], 42):
        r = client.post("/api/ask", json=body, headers=h)
        assert r.status_code == 400 and "JSON" in r.get_json()["error"]
    assert ai.calls == 0
