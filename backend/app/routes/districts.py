"""GET /api/districts/<code> : 60-month history, level trend and current points."""
from flask import Blueprint, jsonify

from backend.app.db import fetch_all, fetch_one, ym
from backend.app.services.data import NotFound, latest_target_month
from backend.app.db import month_date

bp = Blueprint("districts", __name__)


def _r(v, n=3):
    return None if v is None else round(float(v), n)


@bp.get("/districts/<code>")
def district(code: str):
    d = fetch_one("SELECT code, name_en, governorate FROM districts WHERE code = :c", c=code)
    if not d:
        raise NotFound(f"Unknown district '{code}'")
    hist = fetch_all("""SELECT m.month, avg(m.ndvi) AS ndvi_mean, avg(m.ndvi_normal) AS ndvi_normal,
                               avg(m.rain_mm) AS rain_mm, avg(m.rain_normal) AS rain_normal
                        FROM monthly_data m JOIN points p ON p.point_id = m.point_id
                        WHERE p.district_code = :c GROUP BY m.month ORDER BY m.month DESC LIMIT 60""", c=code)
    trend = fetch_all("""SELECT target_month, level, pct_normal, pct_watch, pct_stress FROM district_summary
                         WHERE district_code = :c ORDER BY target_month DESC LIMIT 24""", c=code)
    latest = latest_target_month()
    pts = fetch_all("""SELECT p.point_id, p.name, p.lat, p.lon, pr.level, pr.z_score, pr.ndvi_pred, pr.ndvi_normal
                       FROM points p LEFT JOIN predictions pr
                         ON pr.point_id = p.point_id AND pr.target_month = :m
                       WHERE p.district_code = :c ORDER BY p.point_id""", c=code, m=month_date(latest))
    return jsonify({
        "code": d["code"], "name": d["name_en"], "governorate": d["governorate"],
        "target_month": latest,
        "history": [{"month": ym(h["month"]), "ndvi_mean": _r(h["ndvi_mean"]), "ndvi_normal": _r(h["ndvi_normal"]),
                     "rain_mm": _r(h["rain_mm"], 1), "rain_normal": _r(h["rain_normal"], 1)}
                    for h in reversed(hist)],
        "trend": [{"target_month": ym(t["target_month"]), "level": t["level"], "pct_normal": t["pct_normal"],
                   "pct_watch": t["pct_watch"], "pct_stress": t["pct_stress"]} for t in reversed(trend)],
        "points": [{"point_id": p["point_id"], "name": p["name"], "lat": p["lat"], "lon": p["lon"],
                    "level": p["level"], "z_score": _r(p["z_score"], 2), "ndvi_pred": _r(p["ndvi_pred"]),
                    "ndvi_normal": _r(p["ndvi_normal"])} for p in pts],
    })
