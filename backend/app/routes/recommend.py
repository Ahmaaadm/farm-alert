"""Check my farm: the forecast and advice for one field (needs a login).

POST /api/recommend    {lat, lon, crop, irrigated, lang}

Step by step:
1. find the monitored point nearest to the farm (and stop if it's outside Lebanon)
2. run the models for that point: LightGBM forecasts next month, kNN finds similar
   past seasons (services/live_forecast.py); and read the crop's rules
3. get the advice: reuse the saved one if this exact check was already done,
   otherwise ask the AI (services/ai/farm_advice.py) and save its answer
   (crop-rule answers, used when the AI is off or slow, are not saved)
4. save the whole result in the user's history, and send it back
"""
from flask import Blueprint, current_app, g, jsonify
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from backend.app.database import db, ym
from backend.app.models import Check, Recommendation
from backend.app.schemas import RecommendRequest, read_json
from backend.app.services.accounts import login_required
from backend.app.services.ai import farm_advice
from backend.app.services.forecasts import crop_rule, forecast_json, locate
from backend.app.services.live_forecast import forecast_point

bp = Blueprint("recommend", __name__)


@bp.post("/recommend")
@login_required          # anyone can look at the maps; checking a farm needs an account
def recommend():
    req = read_json(RecommendRequest, "Send a JSON body: {lat, lon, crop, irrigated, lang}")

    # 1-2. the facts
    point, km, warning = locate(req.lat, req.lon)
    pred, sim = forecast_point(current_app.extensions["models"], point)      # run the models now
    rule = crop_rule(req.crop)
    target = ym(pred.target_month)

    # 3. the advice: saved, or new
    key = farm_advice.cache_key(point["point_id"], target, req.crop, req.irrigated, req.lang, pred.model_version)
    saved = db().scalar(select(Recommendation).where(Recommendation.cache_key == key))
    if saved:
        advice, source = saved.output, saved.source
    else:
        context = farm_advice.build_context(req, point, km, pred, sim, rule)
        # the tests put a fake AI in app.config["LLM_CLIENT"]; normally it's the one made at start-up
        llm = current_app.config.get("LLM_CLIENT") or current_app.extensions.get("llm")
        advice, source = farm_advice.recommend(context, rule, llm)
        # save only the AI's answers: if the AI was slow or off, the crop-rule answer is not saved,
        # so the next check of this farm asks the AI again ("do nothing" if two requests for the
        # same check arrive at the same time)
        if source == "llm":
            db().execute(insert(Recommendation).values(
                cache_key=key, point_id=point["point_id"], target_month=pred.target_month, crop=req.crop,
                irrigated=req.irrigated, lang=req.lang, context=context, output=advice, source=source,
            ).on_conflict_do_nothing(index_elements=["cache_key"]))
            db().commit()

    # 4. the result the website shows
    forecast = forecast_json(pred, req.lang)
    neighbours = sim.neighbours if sim else []
    result = {
        "point": {"point_id": point["point_id"], "name": point["name"], "district": point["district"],
                  "district_code": point["district_code"], "distance_km": km},
        "forecast": {"target_month": target, "level": forecast["level"], "z_score": forecast["z_score"],
                     "ndvi_pred": forecast["ndvi_pred"], "ndvi_normal": forecast["ndvi_normal"],
                     # the "Why": 2 reasons toward stress + 1 toward normal, each with its normal value
                     "drivers": forecast["top_drivers"]},
        "similar_seasons": {"stressed": sim.stressed_count if sim else 0, "total": len(neighbours),
                            "items": neighbours},
        "recommendation": advice,
        "source": source,
        "cached": bool(saved),
        "warning": warning,
    }

    # the user's history keeps a copy of exactly what they were shown
    check = Check(user_id=g.user.id, lat=req.lat, lon=req.lon, crop=req.crop, irrigated=req.irrigated,
                  lang=req.lang, point_id=point["point_id"], district=point["district"],
                  target_month=pred.target_month, level=forecast["level"], result=dict(result))
    db().add(check)
    db().commit()
    result["history_id"] = check.id
    return jsonify(result)
