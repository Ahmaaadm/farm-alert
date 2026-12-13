"""The home page: the national map.

GET /api/meta              basic facts: forecast months, crop list, model version
GET /api/map?month=2026-10 every district's level for one month (newest month if not given)
"""
from flask import Blueprint, jsonify, request
from sqlalchemy import and_, func, select

from backend.app.database import db, month_date
from backend.app.errors import NotFound
from backend.app.models import District, DistrictSummary, Prediction
from backend.app.schemas import MapQuery
from backend.app.services.forecasts import available_months, crop_names, latest_target_month, model_version

bp = Blueprint("national_map", __name__)


@bp.get("/meta")
def meta():
    return jsonify({"latest_target_month": latest_target_month(), "available_months": available_months(),
                    "crops": crop_names(), "model_version": model_version()})


@bp.get("/map")
def national_map():
    query = MapQuery.model_validate(request.args.to_dict())
    month = query.month or latest_target_month()
    if month not in available_months():
        raise NotFound(f"No forecast for month {month}")
    day = month_date(month)

    # every district, with its summary for that month (districts without points have none)
    rows = db().execute(
        select(District.code, District.name_en.label("name"), DistrictSummary.level,
               DistrictSummary.pct_normal, DistrictSummary.pct_watch, DistrictSummary.pct_stress,
               func.coalesce(DistrictSummary.n_points, 0).label("n_points"), DistrictSummary.mean_rain_3m_anomaly)
        .outerjoin(DistrictSummary, and_(DistrictSummary.district_code == District.code,
                                         DistrictSummary.target_month == day))
        .order_by(District.name_en)
    ).mappings().all()
    districts = [dict(r) for r in rows]
    for d in districts:
        if d["mean_rain_3m_anomaly"] is not None:
            d["mean_rain_3m_anomaly"] = round(d["mean_rain_3m_anomaly"], 3)

    # the whole country: share of points in stress and in watch
    levels = db().scalars(select(Prediction.level).where(Prediction.target_month == day)).all()
    n = len(levels)
    pct_stress = 100 * levels.count("stress") / n if n else 0
    pct_watch = 100 * levels.count("watch") / n if n else 0

    # the 3 districts in the worst state (most stress first, then most watch)
    at_risk = [d for d in districts if d["n_points"] and (d["pct_stress"] + d["pct_watch"]) > 0]
    at_risk.sort(key=lambda d: (-d["pct_stress"], -d["pct_watch"]))

    return jsonify({
        "target_month": month,
        "districts": districts,
        "national": {"n_points": n, "pct_stress": round(pct_stress, 1), "pct_watch": round(pct_watch, 1),
                     "top_districts": [d["name"] for d in at_risk[:3]]},
    })
