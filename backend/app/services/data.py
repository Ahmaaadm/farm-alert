"""Read-only queries shared by several routes."""
from functools import lru_cache

from backend.app.db import fetch_all, fetch_one, ym


class NotFound(Exception):
    """Maps to HTTP 404."""


class BadRequest(Exception):
    """Maps to HTTP 400."""


class Unauthorized(Exception):
    """Maps to HTTP 401 (not logged in, or wrong password)."""


class Conflict(Exception):
    """Maps to HTTP 409 (e.g. e-mail already registered)."""


def latest_target_month() -> str | None:
    row = fetch_one("SELECT max(target_month) AS m FROM predictions")
    return ym(row["m"]) if row else None


def available_months() -> list[str]:
    return [ym(r["m"]) for r in fetch_all("SELECT DISTINCT target_month AS m FROM district_summary ORDER BY m")]


def model_version() -> str | None:
    row = fetch_one("SELECT model_version FROM model_metrics ORDER BY trained_at DESC LIMIT 1")
    return row["model_version"] if row else None


@lru_cache(maxsize=1)
def all_points() -> tuple[dict, ...]:
    """The 287 points with their district (cached: they only change when the pipeline reruns)."""
    rows = fetch_all("""SELECT p.point_id, p.name, p.lat, p.lon, p.assumed_main_crop,
                               p.district_code, d.name_en AS district
                        FROM points p JOIN districts d ON d.code = p.district_code
                        ORDER BY p.point_id""")
    return tuple(rows)


def get_point(point_id: str) -> dict:
    for p in all_points():
        if p["point_id"] == point_id:
            return dict(p)
    raise NotFound(f"Unknown point '{point_id}'")


def latest_prediction(point_id: str) -> dict:
    row = fetch_one("""SELECT * FROM predictions WHERE point_id = :p
                       ORDER BY target_month DESC LIMIT 1""", p=point_id)
    if not row:
        raise NotFound(f"No forecast for point '{point_id}'")
    return row


def similar_seasons(point_id: str, target_month) -> dict | None:
    return fetch_one("""SELECT neighbours, stressed_count, watch_or_stress_count FROM similar_seasons
                        WHERE point_id = :p AND target_month = :m""", p=point_id, m=target_month)


def crop_rule(crop: str) -> dict:
    row = fetch_one("SELECT * FROM crop_rules WHERE crop = :c", c=crop)
    if not row:
        crops = [r["crop"] for r in fetch_all("SELECT crop FROM crop_rules ORDER BY crop")]
        raise BadRequest(f"Unknown crop '{crop}'. Choose one of: {', '.join(crops)}")
    return row
