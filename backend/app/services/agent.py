"""AI recommendation agent: one LLM call that turns the forecast facts into
crop-specific advice, with guardrails and a rule-based fallback (spec section 8).

Flow: build context -> call LLM -> validate (JSON schema, level match, number check)
-> on failure retry ONCE with the error -> on failure again use the fallback.
Without an API key the fallback is always used (the app works offline).
The LLM provider (OpenAI by default, or Anthropic) is chosen in services/llm.py.
"""
import json
import logging
import re
from typing import Any

from pydantic import ValidationError

from backend.app.schemas import AgentOutput
from backend.app.services.llm import AgentRejected, LLMClient, LLMUnavailable
from backend.app.services.rules import fallback_recommendation

log = logging.getLogger("backend.agent")

SYSTEM_PROMPT = """You are an agricultural decision-support assistant for farmers in Lebanon.
Use ONLY the facts in the provided JSON context. Do not invent numbers, chemicals,
doses, prices, dates or places. Base your actions on crop_rule, adapted to the
forecast level, the user's irrigation answer and the similar-season evidence.
If the level is "normal", give at most 2 light monitoring actions.
Give at most 3 actions, each with a short reason. Be honest about uncertainty.
Write in the language given in language ("en" or "ar").
Reply with a single JSON object matching the schema. No text outside the JSON.

Schema:
{"level": "normal|watch|stress",          // must equal forecast.level
 "summary": "string (1 sentence)",
 "why": ["string"],                        // 1-3 items
 "evidence": "string",
 "actions": [{"action": "string", "reason": "string"}],   // 1-3 items
 "confidence": "low|medium|high",
 "disclaimer": "string"}                   // decision support only; confirm with a local agronomist"""

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


# ------------------------------------------------------------------ number check
def extract_numbers(text: str) -> list[str]:
    """All numbers in a text (Arabic-Indic digits normalised), as strings."""
    return _NUMBER.findall(text.translate(_ARABIC_DIGITS))


def _walk(obj: Any):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _walk(v)
    else:
        yield obj


def context_numbers(context: dict) -> set[float]:
    """Every number that appears in the context, plus x100 and /100 variants,
    so '-45%' matches -0.45 and '0.45' matches '45%'. Signs are ignored."""
    values: set[float] = set()
    for v in _walk(context):
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, (int, float)):
            values.add(abs(float(v)))
        elif isinstance(v, str):
            values.update(abs(float(n)) for n in extract_numbers(v))
    return values | {v * 100 for v in values} | {v / 100 for v in values}


def unknown_numbers(output: dict, context: dict) -> list[str]:
    """Numbers in the output text that do not appear in the context
    (allowing rounding to the precision written, e.g. 1.6 for 1.58)."""
    allowed = context_numbers(context)
    bad = []
    for value in _walk(output):
        if not isinstance(value, str):
            continue
        for n in extract_numbers(value):
            decimals = len(n.split(".")[1]) if "." in n else 0
            tol = 0.5 * 10 ** (-decimals) + 1e-9
            if not any(abs(float(n) - a) <= tol for a in allowed):
                bad.append(n)
    return bad


# ------------------------------------------------------------------ validation
def parse_json(text: str) -> dict:
    """The JSON object in the reply (tolerates ``` fences)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise AgentRejected("The reply did not contain a JSON object.")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as err:
        raise AgentRejected(f"Invalid JSON: {err}") from err


def validate_output(text: str, context: dict) -> dict:
    """Schema + level match + number check. Returns the clean dict or raises AgentRejected."""
    data = parse_json(text)
    try:
        out = AgentOutput.model_validate(data).model_dump()
    except ValidationError as err:
        raise AgentRejected(f"Schema error: {err.errors(include_url=False)}") from err
    if out["level"] != context["forecast"]["level"]:
        raise AgentRejected(f"level must be '{context['forecast']['level']}', got '{out['level']}'.")
    bad = unknown_numbers(out, context)
    if bad:
        raise AgentRejected(f"These numbers are not in the context: {bad}. Use only numbers from the context.")
    return out


# ------------------------------------------------------------------ the agent
def recommend(context: dict, crop_rule: dict, llm: LLMClient | None) -> tuple[dict, str]:
    """Return (recommendation, source) where source is 'llm' or 'fallback'."""
    if llm is None:                                   # no API key: offline mode
        return fallback_recommendation(context, crop_rule), "fallback"
    messages = [{"role": "user", "content": json.dumps(context, ensure_ascii=False)}]
    for attempt in (1, 2):
        text = None
        try:
            text = llm.complete(SYSTEM_PROMPT, messages)
            return validate_output(text, context), "llm"
        except AgentRejected as err:
            log.warning("LLM answer rejected (attempt %d): %s", attempt, err)
            if attempt == 1:
                if text:
                    messages.append({"role": "assistant", "content": text})
                messages.append({"role": "user", "content": f"Your answer was rejected: {err} "
                                                            f"Reply again with the corrected JSON object only."})
        except LLMUnavailable as err:
            log.warning("LLM unavailable (%s): using fallback", err)
            break
    return fallback_recommendation(context, crop_rule), "fallback"
