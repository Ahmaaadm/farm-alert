"""GET /api/meta and GET /api/map"""
from flask import Blueprint, jsonify, request

from backend.app.db import fetch_all, fetch_one, month_date, ym
from backend.app.schemas import MapQuery
from backend.app.services.data import NotFound, available_months, latest_target_month, model_version

bp = Blueprint("map", __name__)


@bp.get("/meta")
def meta():
    crops = [r["crop"] for r in fetch_all("SELECT crop FROM crop_rules ORDER BY crop")]
    return jsonify({"latest_target_month": latest_target_month(), "available_months": available_months(),
                    "crops": crops, "model_version": model_version()})


@bp.get("/map")
def national_map():
    q = MapQuery.model_validate(request.args.to_dict())
    month = q.month or latest_target_month()
    if month not in available_months():
        raise NotFound(f"No forecast for month {month}")
    d = month_date(month)
    rows = fetch_all("""SELECT d.code, d.name_en AS name, s.level, s.pct_normal, s.pct_watch, s.pct_stress,
                               COALESCE(s.n_points, 0) AS n_points, s.mean_rain_3m_anomaly
                        FROM districts d
                        LEFT JOIN district_summary s ON s.district_code = d.code AND s.target_month = :m
                        ORDER BY d.name_en""", m=d)
    nat = fetch_one("""SELECT count(*) AS n,
                              100.0 * avg((level = 'stress')::int) AS pct_stress,
                              100.0 * avg((level = 'watch')::int)  AS pct_watch
                       FROM predictions WHERE target_month = :m""", m=d)
    ranked = sorted([r for r in rows if r["n_points"] and (r["pct_stress"] + r["pct_watch"]) > 0],
                    key=lambda r: (-r["pct_stress"], -r["pct_watch"]))
    return jsonify({
        "target_month": month,
        "districts": [{**r, "mean_rain_3m_anomaly": None if r["mean_rain_3m_anomaly"] is None
                       else round(r["mean_rain_3m_anomaly"], 3)} for r in rows],
        "national": {"n_points": nat["n"], "pct_stress": round(float(nat["pct_stress"] or 0), 1),
                     "pct_watch": round(float(nat["pct_watch"] or 0), 1),
                     "top_districts": [r["name"] for r in ranked[:3]]},
    })
