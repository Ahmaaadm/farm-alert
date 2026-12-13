"""Monitored points.

GET /api/points/nearest?lat=33.32&lon=35.47   the monitored point nearest to a place
GET /api/points/P253                          one point: its last 24 months, and a live forecast
                                              (LightGBM) with its similar seasons (kNN)
"""
from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select

from backend.app.database import db, ym
from backend.app.models import MonthlyData
from backend.app.schemas import LatLon
from backend.app.services.forecasts import forecast_json, get_point, locate
from backend.app.services.live_forecast import forecast_point

bp = Blueprint("points", __name__)


def _round(value, digits):
    return None if value is None else round(value, digits)


@bp.get("/points/nearest")
def nearest():
    query = LatLon.model_validate(request.args.to_dict())
    point, km, warning = locate(query.lat, query.lon)
    return jsonify({**point, "distance_km": km, "warning": warning})


@bp.get("/points/<point_id>")
def point_detail(point_id: str):
    point = get_point(point_id)
    pred, sim = forecast_point(current_app.extensions["models"], point)      # run the models now
    months = db().scalars(select(MonthlyData).where(MonthlyData.point_id == point_id)
                          .order_by(MonthlyData.month.desc()).limit(24)).all()
    lang = "ar" if request.args.get("lang") == "ar" else "en"
    return jsonify({
        "point": point,
        "history": [{"month": ym(m.month), "ndvi": _round(m.ndvi, 3), "ndvi_normal": _round(m.ndvi_normal, 3),
                     "ndvi_interpolated": m.ndvi_interpolated,
                     "rain_mm": _round(m.rain_mm, 1), "rain_normal": _round(m.rain_normal, 1)}
                    for m in reversed(months)],                       # oldest first
        "forecast": forecast_json(pred, lang),
        "similar_seasons": None if sim is None else {"stressed_count": sim.stressed_count,
                                                     "watch_or_stress_count": sim.watch_or_stress_count,
                                                     "neighbours": sim.neighbours},
    })
