"""AI agent tests: guardrails, fallback and cache. No real LLM call is made:
a fake client returns hand-written answers."""
import json
from types import SimpleNamespace

import pytest

from backend.app.services.ai import farm_advice as agent
from backend.app.services.ai.provider import OpenAIChat, make_llm
from backend.app.services.ai.fallback import fallback_recommendation, in_sensitive_period

CONTEXT = {
    "language": "en",
    "location": {"point": "P256", "district": "Marjaayoun", "distance_km": 3.1},
    "user": {"crop": "olives", "irrigated": False},
    "forecast": {"target_month": "2026-11", "level": "stress", "z_score": -1.4, "ndvi_pred": 0.31, "ndvi_normal": 0.42},
    "drivers": ["Rain over the last 3 months vs. normal: -45% (pushes toward stress)",
                "Temperature this month vs. normal (°C): +1.6 °C (pushes toward stress)"],
    "similar_seasons": {"stressed": 4, "watch_or_stress": 5, "total": 5, "months": ["2014-10", "2008-10"]},
    "crop_rule": {"crop": "olives", "action_if_watch": "Avoid heavy pruning; delay fertilizer until rain",
                  "action_if_stress": "Give one supplementary irrigation before flowering; delay heavy pruning; "
                                      "no fertilizer until rain; remove weeds that compete for water",
                  "note_if_irrigated": "Prioritise irrigation before flowering", "sensitive_months": "Apr-Jun and Sep-Oct"},
    "in_sensitive_period": False,
}


def answer(**over) -> str:
    out = {"level": "stress", "summary": "Olive trees are likely to be stressed next month.",
           "why": ["Rain over the last 3 months was 45% below normal."],
           "evidence": "4 of 5 similar past seasons turned into stress.",
           "actions": [{"action": "Give one supplementary irrigation", "reason": "Rain is far below normal"}],
           "confidence": "medium", "disclaimer": "Decision support only; confirm with a local agronomist."}
    out.update(over)
    return json.dumps(out)


class FakeLLM:
    """Stands in for any provider: returns the given replies in order and counts calls."""
    name = "fake"

    def __init__(self, *replies: str):
        self.replies, self.calls, self.last_messages = list(replies), 0, None

    def complete(self, system: str, messages: list[dict]) -> str:
        self.calls += 1
        self.last_messages = messages
        return self.replies.pop(0)


def fake_openai(content: str | None = None, finish_reason: str = "stop", refusal: str | None = None,
                error: Exception | None = None):
    """A stand-in for openai.OpenAI() with the chat.completions.create shape."""
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        if error:
            raise error
        msg = SimpleNamespace(content=content, refusal=refusal)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason=finish_reason)])

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))), calls


# ------------------------------------------------------------------ number check
def test_number_check_accepts_numbers_from_context():
    out = json.loads(answer(why=["Temperature was +1.6 °C above normal and rain -45%.", "z = -1.4"]))
    assert agent.unknown_numbers(out, CONTEXT) == []


def test_number_check_rejects_invented_numbers():
    out = json.loads(answer(actions=[{"action": "Apply 30 kg of fertilizer per dunum", "reason": "x"}]))
    assert agent.unknown_numbers(out, CONTEXT) == ["30"]
    with pytest.raises(agent.AgentRejected):
        agent.validate_output(json.dumps(out), CONTEXT)


def test_number_check_reads_arabic_digits():
    out = {"summary": "٤ من ٥ مواسم", "why": ["٧٥ ملم"]}
    assert agent.unknown_numbers(out, CONTEXT) == ["75"]


# ------------------------------------------------------------------ level mismatch
def test_level_mismatch_is_rejected():
    with pytest.raises(agent.AgentRejected, match="level"):
        agent.validate_output(answer(level="normal"), CONTEXT)


def test_valid_answer_is_used():
    fake = FakeLLM(answer())
    out, source = agent.recommend(CONTEXT, CONTEXT["crop_rule"], fake)
    assert source == "llm" and out["level"] == "stress" and fake.calls == 1


def test_retry_once_then_fallback():
    fake = FakeLLM(answer(level="normal"), "not json at all")
    out, source = agent.recommend(CONTEXT, CONTEXT["crop_rule"], fake)
    assert fake.calls == 2 and source == "fallback" and out["level"] == "stress"


def test_retry_can_fix_the_answer():
    fake = FakeLLM(answer(level="watch"), answer())
    out, source = agent.recommend(CONTEXT, CONTEXT["crop_rule"], fake)
    assert fake.calls == 2 and source == "llm"
    assert "rejected" in fake.last_messages[-1]["content"]      # the error was sent back


# ------------------------------------------------------------------ OpenAI provider
def test_openai_adapter_returns_the_json_text():
    client, calls = fake_openai(content=answer())
    llm = OpenAIChat("key", "gpt-5.4-mini", 20, client=client)
    out, source = agent.recommend(CONTEXT, CONTEXT["crop_rule"], llm)
    assert source == "llm" and out["level"] == "stress"
    sent = calls[0]
    assert sent["model"] == "gpt-5.4-mini" and sent["response_format"] == {"type": "json_object"}
    assert sent["messages"][0] == {"role": "system", "content": agent.SYSTEM_PROMPT}
    assert json.loads(sent["messages"][1]["content"]) == CONTEXT       # only the context is sent


def test_openai_refusal_and_cutoff_are_rejected():
    for kwargs in ({"refusal": "I can't help with that"}, {"content": '{"level": "str', "finish_reason": "length"}):
        client, calls = fake_openai(**kwargs)
        out, source = agent.recommend(CONTEXT, CONTEXT["crop_rule"], OpenAIChat("key", "m", 20, client=client))
        assert source == "fallback" and len(calls) == 2                 # retried once, then fallback


def test_openai_timeout_goes_straight_to_fallback():
    import httpx2 as httpx
    import openai
    err = openai.APITimeoutError(request=httpx.Request("POST", "https://api.openai.com"))
    client, calls = fake_openai(error=err)
    out, source = agent.recommend(CONTEXT, CONTEXT["crop_rule"], OpenAIChat("key", "m", 20, client=client))
    assert source == "fallback" and len(calls) == 1


def test_make_llm_without_key_means_offline_fallback():
    assert make_llm("openai", None, openai_key=None, anthropic_key=None, timeout_s=20) is None
    llm = make_llm("openai", None, openai_key="sk-test", anthropic_key=None, timeout_s=20)
    assert isinstance(llm, OpenAIChat) and llm.model == "gpt-5.4-mini"
    with pytest.raises(ValueError):
        make_llm("other", None, "k", "k", 20)


# ------------------------------------------------------------------ fallback
def test_fallback_used_when_no_api_key():
    out, source = agent.recommend(CONTEXT, CONTEXT["crop_rule"], None)
    assert source == "fallback"
    assert out["level"] == "stress" and 1 <= len(out["actions"]) <= 3
    assert out["actions"][0]["action"].startswith("Give one supplementary irrigation")


def test_fallback_normal_and_irrigated():
    ctx = {**CONTEXT, "forecast": {**CONTEXT["forecast"], "level": "normal"},
           "user": {"crop": "olives", "irrigated": True}}
    out = fallback_recommendation(ctx, ctx["crop_rule"])
    assert out["level"] == "normal" and len(out["actions"]) <= 2
    assert any("irrigation" in a["action"].lower() for a in out["actions"])


def test_sensitive_period_parser():
    assert in_sensitive_period("Feb-May", "2026-03") is True
    assert in_sensitive_period("Feb-May", "2026-08") is False
    assert in_sensitive_period("Apr-Jun and Sep-Oct", "2026-10") is True
    assert in_sensitive_period("Nov-Feb", "2026-01") is True
    assert in_sensitive_period("All year", "2026-07") is True
    assert in_sensitive_period("Depends on planting (about 4-10 weeks after planting)", "2026-07") is None


# ------------------------------------------------------------------ cache (needs the database)
def test_cache_returns_same_output(app, client, make_user):
    from sqlalchemy import text
    from backend.app.database import engine
    fake = FakeLLM()                          # would fail if called
    app.config["LLM_CLIENT"] = fake
    body = {"lat": 33.82, "lon": 35.91, "crop": "grapes", "irrigated": True, "lang": "en"}
    try:
        with engine().begin() as conn:        # start from an empty cache for this request
            conn.execute(text("DELETE FROM recommendations WHERE point_id = 'P076' AND crop = 'grapes'"))
        level = client.get("/api/points/P076").get_json()["forecast"]["level"]
        fake.replies = [answer(level=level, evidence="Similar seasons were checked.",
                               why=["Greenness is the main driver."])]
        h = make_user()["headers"]
        first = client.post("/api/recommend", json=body, headers=h).get_json()
        second = client.post("/api/recommend", json=body, headers=h).get_json()
        assert first["source"] == "llm" and fake.calls == 1          # second call did not hit the LLM
        assert second["cached"] is True and second["recommendation"] == first["recommendation"]
    finally:
        app.config.pop("LLM_CLIENT", None)
        with engine().begin() as conn:
            conn.execute(text("DELETE FROM recommendations WHERE point_id = 'P076' AND crop = 'grapes'"))


def test_crop_rule_answers_are_not_cached(app, client, make_user):
    """If the AI is off or too slow, the crop-rule answer is shown but not saved,
    so the next check of the same farm asks the AI again."""
    from sqlalchemy import text
    from backend.app.database import engine
    body = {"lat": 33.82, "lon": 35.91, "crop": "wheat", "irrigated": False, "lang": "en"}
    h = make_user()["headers"]
    first = client.post("/api/recommend", json=body, headers=h).get_json()     # tests have no AI
    second = client.post("/api/recommend", json=body, headers=h).get_json()
    assert first["source"] == second["source"] == "fallback"
    assert first["cached"] is False and second["cached"] is False
    with engine().connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM recommendations WHERE source = 'fallback'")).scalar() == 0
