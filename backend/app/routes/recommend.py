"""POST /api/recommend  (requires login: Authorization: Bearer <token>)

validate -> nearest point -> latest prediction -> similar seasons -> crop rule
-> cache lookup -> agent (or fallback) -> validate -> save -> return.
"""
import json

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import text

from backend.app.db import engine, fetch_one, ym
from backend.app.routes.points import forecast_json, locate
from backend.app.schemas import RecommendRequest
from backend.app.services import agent
from backend.app.services.auth import login_required
from backend.app.services.data import BadRequest, crop_rule, latest_prediction, similar_seasons
from backend.app.services.drivers import driver_sentences
from backend.app.services.rules import in_sensitive_period

bp = Blueprint("recommend", __name__)


def build_context(req: RecommendRequest, point: dict, km: float, pred: dict, sim: dict | None, rule: dict) -> dict:
    """The facts sent to the LLM (spec 8.1). Nothing else is sent."""
    target = ym(pred["target_month"])
    neighbours = (sim or {}).get("neighbours") or []
    return {
        "language": req.lang,
        "location": {"point": point["name"], "district": point["district"], "distance_km": km},
        "user": {"crop": req.crop, "irrigated": req.irrigated},
        "forecast": {"target_month": target, "level": pred["level"], "z_score": round(pred["z_score"], 2),
                     "ndvi_pred": round(pred["ndvi_pred"], 2), "ndvi_normal": round(pred["ndvi_normal"], 2)},
        "drivers": driver_sentences(pred["top_drivers"], req.lang),
        "similar_seasons": {"stressed": (sim or {}).get("stressed_count", 0),
                            "watch_or_stress": (sim or {}).get("watch_or_stress_count", 0),
                            "total": len(neighbours),
                            "months": [n["month"] for n in neighbours]},
        "crop_rule": {k: v for k, v in rule.items()},
        "in_sensitive_period": in_sensitive_period(rule.get("sensitive_months"), target),
    }


def cache_key(point_id: str, target: str, crop: str, irrigated: bool, lang: str, version: str) -> str:
    return f"{point_id}|{target}|{crop}|{str(irrigated).lower()}|{lang}|{version}"


@bp.post("/recommend")
@login_required          # anyone can browse; testing a farm needs an account
def recommend():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise BadRequest("Send a JSON body: {lat, lon, crop, irrigated, lang}")
    req = RecommendRequest.model_validate(body)
    point, km, warning = locate(req.lat, req.lon)
    pred = latest_prediction(point["point_id"])
    sim = similar_seasons(point["point_id"], pred["target_month"])
    rule = crop_rule(req.crop)
    target = ym(pred["target_month"])
    key = cache_key(point["point_id"], target, req.crop, req.irrigated, req.lang, pred["model_version"])

    cached = fetch_one("SELECT output, source FROM recommendations WHERE cache_key = :k", k=key)
    if cached:
        output, source = cached["output"], cached["source"]
    else:
        context = build_context(req, point, km, pred, sim, rule)
        # tests can inject a fake LLM via app.config["LLM_CLIENT"]
        llm = current_app.config.get("LLM_CLIENT") or current_app.extensions.get("llm")
        output, source = agent.recommend(context, rule, llm)
        with engine().begin() as conn:
            conn.execute(text("""INSERT INTO recommendations
                                   (cache_key, point_id, target_month, crop, irrigated, lang, context, output, source)
                                 VALUES (:k, :p, :m, :c, :i, :l, CAST(:ctx AS JSONB), CAST(:out AS JSONB), :s)
                                 ON CONFLICT (cache_key) DO NOTHING"""),
                         {"k": key, "p": point["point_id"], "m": pred["target_month"], "c": req.crop,
                          "i": req.irrigated, "l": req.lang, "ctx": json.dumps(context, ensure_ascii=False),
                          "out": json.dumps(output, ensure_ascii=False), "s": source})

    fc = forecast_json(pred, req.lang)
    neighbours = (sim or {}).get("neighbours") or []
    result = {
        "point": {"point_id": point["point_id"], "name": point["name"], "district": point["district"],
                  "district_code": point["district_code"], "distance_km": km},
        "forecast": {"target_month": target, "level": fc["level"], "z_score": fc["z_score"],
                     "ndvi_pred": fc["ndvi_pred"], "ndvi_normal": fc["ndvi_normal"],
                     # "Why": 2 reasons toward stress + 1 toward normal, each with its normal value
                     "drivers": fc["top_drivers"]},
        "similar_seasons": {"stressed": (sim or {}).get("stressed_count", 0), "total": len(neighbours),
                            "items": neighbours},
        "recommendation": output,
        "source": source,
        "cached": bool(cached),
        "warning": warning,
    }
    # The user's history: a snapshot of what he was told for this check
    with engine().begin() as conn:
        result["history_id"] = conn.execute(text("""
            INSERT INTO checks (user_id, lat, lon, crop, irrigated, lang, point_id, district, target_month, level, result)
            VALUES (:u, :la, :lo, :c, :i, :l, :p, :d, :m, :lv, CAST(:r AS JSONB)) RETURNING id"""),
            {"u": g.user["id"], "la": req.lat, "lo": req.lon, "c": req.crop, "i": req.irrigated, "l": req.lang,
             "p": point["point_id"], "d": point["district"], "m": pred["target_month"], "lv": fc["level"],
             "r": json.dumps(result, ensure_ascii=False)}).scalar_one()
    return jsonify(result)
