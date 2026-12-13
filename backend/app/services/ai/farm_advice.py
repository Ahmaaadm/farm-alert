"""The AI advice of "Check my farm".

How one farm check is turned into advice:
1. build_context(): we collect the facts: the forecast, its reasons, the similar past seasons,
   the crop's rules. Only these facts are sent to the AI, nothing else (no name, no e-mail).
2. The AI writes the advice as JSON (SYSTEM_PROMPT says exactly how).
3. We check the answer before showing it (validate_output):
   - it has the right fields (AgentOutput in schemas.py),
   - its level is the same as the forecast's level,
   - every number in it really is in the facts (so the AI can't invent numbers).
4. If the answer is rejected, we tell the AI why and ask once more.
5. If it fails again, or the AI can't be reached, the crop rules write the advice (fallback.py).
"""
import json
import logging
import re
from typing import Any

from pydantic import ValidationError

from backend.app.database import ym
from backend.app.models import Prediction, SimilarSeason
from backend.app.schemas import AgentOutput, RecommendRequest
from backend.app.services.ai.fallback import fallback_recommendation, in_sensitive_period
from backend.app.services.ai.provider import AgentRejected, LLMClient, LLMUnavailable
from backend.app.services.reasons import driver_sentences

log = logging.getLogger("backend.farm_advice")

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


# The facts sent to the AI

def build_context(req: RecommendRequest, point: dict, km: float, pred: Prediction,
                  sim: SimilarSeason | None, rule: dict) -> dict:
    """Everything the AI is allowed to know about this farm check."""
    neighbours = sim.neighbours if sim else []
    return {
        "language": req.lang,
        "location": {"point": point["name"], "district": point["district"], "distance_km": km},
        "user": {"crop": req.crop, "irrigated": req.irrigated},
        "forecast": {"target_month": ym(pred.target_month), "level": pred.level,
                     "z_score": round(pred.z_score, 2), "ndvi_pred": round(pred.ndvi_pred, 2),
                     "ndvi_normal": round(pred.ndvi_normal, 2)},
        "drivers": driver_sentences(pred.top_drivers, req.lang),
        "similar_seasons": {"stressed": sim.stressed_count if sim else 0,
                            "watch_or_stress": sim.watch_or_stress_count if sim else 0,
                            "total": len(neighbours),
                            "months": [n["month"] for n in neighbours]},
        "crop_rule": dict(rule),
        "in_sensitive_period": in_sensitive_period(rule.get("sensitive_months"), ym(pred.target_month)),
    }


def cache_key(point_id: str, target: str, crop: str, irrigated: bool, lang: str, version: str) -> str:
    """The same farm check always gets the same key, so its advice can be saved and reused."""
    return f"{point_id}|{target}|{crop}|{str(irrigated).lower()}|{lang}|{version}"


# Checking the AI's answer: no invented numbers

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


# Checking the AI's answer: the right shape and level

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


# The whole thing

def recommend(context: dict, crop_rule: dict, llm: LLMClient | None) -> tuple[dict, str]:
    """Return (advice, source): source is "llm" (written by the AI) or "fallback" (by the crop rules)."""
    if llm is None:                                   # no AI key: use the crop rules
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
