"""GET /api/points/nearest and GET /api/points/<point_id>"""
from flask import Blueprint, current_app, jsonify, request

from backend.app.db import fetch_all, ym
from backend.app.schemas import LatLon
from backend.app.services.data import (BadRequest, all_points, get_point, latest_prediction,
                                       similar_seasons)
from backend.app.services.drivers import format_drivers
from backend.app.services.geo import nearest_point

bp = Blueprint("points", __name__)
OUTSIDE = "Location is outside Lebanon"
FAR_WARNING = "No monitored farmland near this location; results are from the nearest point."


def locate(lat: float, lon: float) -> tuple[dict, float, str | None]:
    """Validate a location and return (nearest point, distance km, warning)."""
    settings = current_app.config["SETTINGS"]
    if not current_app.extensions["lebanon"].contains(lat, lon):
        raise BadRequest(OUTSIDE)
    point, km = nearest_point(lat, lon, list(all_points()))
    warning = FAR_WARNING if km > settings.far_point_km else None
    return dict(point), round(km, 2), warning


def forecast_json(pred: dict, lang: str = "en") -> dict:
    return {"base_month": ym(pred["base_month"]), "target_month": ym(pred["target_month"]),
            "level": pred["level"], "z_score": round(pred["z_score"], 2),
            "ndvi_pred": round(pred["ndvi_pred"], 3), "ndvi_normal": round(pred["ndvi_normal"], 3),
            "top_drivers": format_drivers(pred["top_drivers"], lang),
            "out_of_sample": pred["out_of_sample"], "model_version": pred["model_version"]}


@bp.get("/points/nearest")
def nearest():
    q = LatLon.model_validate(request.args.to_dict())
    point, km, warning = locate(q.lat, q.lon)
    return jsonify({**point, "distance_km": km, "warning": warning})


@bp.get("/points/<point_id>")
def point_detail(point_id: str):
    point = get_point(point_id)
    pred = latest_prediction(point_id)
    hist = fetch_all("""SELECT month, ndvi, ndvi_normal, ndvi_interpolated, rain_mm, rain_normal
                        FROM monthly_data WHERE point_id = :p ORDER BY month DESC LIMIT 24""", p=point_id)
    sim = similar_seasons(point_id, pred["target_month"])
    return jsonify({
        "point": point,
        "history": [{"month": ym(h["month"]), "ndvi": None if h["ndvi"] is None else round(h["ndvi"], 3),
                     "ndvi_normal": None if h["ndvi_normal"] is None else round(h["ndvi_normal"], 3),
                     "ndvi_interpolated": h["ndvi_interpolated"],
                     "rain_mm": None if h["rain_mm"] is None else round(h["rain_mm"], 1),
                     "rain_normal": None if h["rain_normal"] is None else round(h["rain_normal"], 1)}
                    for h in reversed(hist)],
        "forecast": forecast_json(pred, "ar" if request.args.get("lang") == "ar" else "en"),
        "similar_seasons": None if not sim else {"stressed_count": sim["stressed_count"],
                                                 "watch_or_stress_count": sim["watch_or_stress_count"],
                                                 "neighbours": sim["neighbours"]},
    })
