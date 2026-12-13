"""Reading the forecasts: things several routes need.

- which months have forecasts, which model made them
- the 287 monitored points, and the one nearest to a farm (locate)
- a point's latest saved forecast (for lists like My farms; one farm is forecast live)
- the advice rules of a crop
"""
from functools import lru_cache

from flask import current_app
from sqlalchemy import select

from backend.app.database import db, ym
from backend.app.errors import BadRequest, NotFound
from backend.app.models import CropRule, District, DistrictSummary, ModelMetrics, Point, Prediction
from backend.app.services.location import nearest_point
from backend.app.services.reasons import format_drivers

OUTSIDE = "Location is outside Lebanon"
FAR_WARNING = "No monitored farmland near this location; results are from the nearest point."


def latest_target_month() -> str | None:
    """The newest forecast month, e.g. "2026-10"."""
    return ym(db().scalar(select(Prediction.target_month).order_by(Prediction.target_month.desc()).limit(1)))


def available_months() -> list[str]:
    """Every month the national map can show."""
    months = db().scalars(select(DistrictSummary.target_month).distinct().order_by(DistrictSummary.target_month))
    return [ym(m) for m in months]


def model_version() -> str | None:
    return db().scalar(select(ModelMetrics.model_version).order_by(ModelMetrics.trained_at.desc()).limit(1))


@lru_cache(maxsize=1)
def all_points() -> tuple[dict, ...]:
    """The 287 points with their district name. Kept in memory: they only change when
    the data pipeline runs again (then restart the back end)."""
    rows = db().execute(select(Point, District.name_en)
                        .join(District, District.code == Point.district_code)
                        .order_by(Point.point_id))
    return tuple({"point_id": p.point_id, "name": p.name, "lat": p.lat, "lon": p.lon,
                  "assumed_main_crop": p.assumed_main_crop, "district_code": p.district_code,
                  "district": district}
                 for p, district in rows)


def get_point(point_id: str) -> dict:
    for p in all_points():
        if p["point_id"] == point_id:
            return dict(p)
    raise NotFound(f"Unknown point '{point_id}'")


def locate(lat: float, lon: float) -> tuple[dict, float, str | None]:
    """For a farm's location: (the nearest monitored point, its distance in km, a warning or None).
    Stops with an error if the location is outside Lebanon."""
    if not current_app.extensions["lebanon"].contains(lat, lon):
        raise BadRequest(OUTSIDE)
    point, km = nearest_point(lat, lon, list(all_points()))
    too_far = km > current_app.config["SETTINGS"].far_point_km
    return dict(point), round(km, 2), FAR_WARNING if too_far else None


def latest_prediction(point_id: str) -> Prediction:
    pred = db().scalar(select(Prediction).where(Prediction.point_id == point_id)
                       .order_by(Prediction.target_month.desc()).limit(1))
    if pred is None:
        raise NotFound(f"No forecast for point '{point_id}'")
    return pred


def forecast_json(pred: Prediction, lang: str = "en") -> dict:
    """A forecast as the API sends it (numbers rounded, reasons written out in en or ar)."""
    return {"base_month": ym(pred.base_month), "target_month": ym(pred.target_month),
            "level": pred.level, "z_score": round(pred.z_score, 2),
            "ndvi_pred": round(pred.ndvi_pred, 3), "ndvi_normal": round(pred.ndvi_normal, 3),
            "top_drivers": format_drivers(pred.top_drivers, lang),
            "out_of_sample": pred.out_of_sample, "model_version": pred.model_version}


def crop_rule(crop: str) -> dict:
    """The advice rules of one crop, as a dict. Stops with an error if the crop is unknown."""
    rule = db().get(CropRule, crop)
    if rule is None:
        crops = db().scalars(select(CropRule.crop).order_by(CropRule.crop))
        raise BadRequest(f"Unknown crop '{crop}'. Choose one of: {', '.join(crops)}")
    return {column.key: getattr(rule, column.key) for column in CropRule.__table__.columns}


def crop_names() -> list[str]:
    return list(db().scalars(select(CropRule.crop).order_by(CropRule.crop)))
