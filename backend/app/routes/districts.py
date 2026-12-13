"""One district's page.

GET /api/districts/LB44    the district's history (5 years), its level month by month,
                           and its monitored points with their latest forecast
"""
from flask import Blueprint, jsonify
from sqlalchemy import and_, func, select

from backend.app.database import db, month_date, ym
from backend.app.errors import NotFound
from backend.app.models import District, DistrictSummary, MonthlyData, Point, Prediction
from backend.app.services.forecasts import latest_target_month

bp = Blueprint("districts", __name__)


def _round(value, digits=3):
    return None if value is None else round(float(value), digits)


@bp.get("/districts/<code>")
def district(code: str):
    d = db().get(District, code)
    if d is None:
        raise NotFound(f"Unknown district '{code}'")

    # the last 60 months: average greenness and rain of all the district's points
    history = db().execute(
        select(MonthlyData.month,
               func.avg(MonthlyData.ndvi).label("ndvi_mean"), func.avg(MonthlyData.ndvi_normal).label("ndvi_normal"),
               func.avg(MonthlyData.rain_mm).label("rain_mm"), func.avg(MonthlyData.rain_normal).label("rain_normal"))
        .join(Point, Point.point_id == MonthlyData.point_id)
        .where(Point.district_code == code)
        .group_by(MonthlyData.month).order_by(MonthlyData.month.desc()).limit(60)
    ).all()

    # the district's level, month by month (last 24)
    trend = db().scalars(select(DistrictSummary).where(DistrictSummary.district_code == code)
                         .order_by(DistrictSummary.target_month.desc()).limit(24)).all()

    # its points, each with the newest forecast
    latest = latest_target_month()
    points = db().execute(
        select(Point, Prediction)
        .outerjoin(Prediction, and_(Prediction.point_id == Point.point_id,
                                    Prediction.target_month == month_date(latest)))
        .where(Point.district_code == code).order_by(Point.point_id)
    ).all()

    return jsonify({
        "code": d.code, "name": d.name_en, "governorate": d.governorate,
        "target_month": latest,
        "history": [{"month": ym(h.month), "ndvi_mean": _round(h.ndvi_mean), "ndvi_normal": _round(h.ndvi_normal),
                     "rain_mm": _round(h.rain_mm, 1), "rain_normal": _round(h.rain_normal, 1)}
                    for h in reversed(history)],                       # oldest first
        "trend": [{"target_month": ym(t.target_month), "level": t.level, "pct_normal": t.pct_normal,
                   "pct_watch": t.pct_watch, "pct_stress": t.pct_stress} for t in reversed(trend)],
        "points": [{"point_id": p.point_id, "name": p.name, "lat": p.lat, "lon": p.lon,
                    "level": pred.level if pred else None,
                    "z_score": _round(pred.z_score, 2) if pred else None,
                    "ndvi_pred": _round(pred.ndvi_pred) if pred else None,
                    "ndvi_normal": _round(pred.ndvi_normal) if pred else None}
                   for p, pred in points],
    })
