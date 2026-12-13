"""Locations: is a place inside Lebanon, and which monitored point is nearest to it.

Lebanon's shape comes from the district map file (GeoJSON), loaded once when the app starts.
Distances use the haversine formula (the real distance on the Earth's surface, in km).
"""
import json
import math
from pathlib import Path

from shapely.geometry import Point as GeoPoint, shape
from shapely.ops import unary_union
from shapely.prepared import prep

KM_PER_DEGREE = 111.0


class LebanonShape:
    """Union of the district polygons, with a small tolerance around the border."""

    def __init__(self, geojson_path: Path, tolerance_km: float):
        data = json.loads(Path(geojson_path).read_text(encoding="utf-8"))
        union = unary_union([shape(f["geometry"]) for f in data["features"]])
        # Some monitored points lie ~1-2 km outside the simplified polygons
        # (northern border), so we accept a small buffer around the country.
        self._area = prep(union.buffer(tolerance_km / KM_PER_DEGREE))

    def contains(self, lat: float, lon: float) -> bool:
        return self._area.contains(GeoPoint(lon, lat))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_point(lat: float, lon: float, points: list[dict]) -> tuple[dict, float]:
    """The closest monitored point and its distance in km."""
    best = min(points, key=lambda p: haversine_km(lat, lon, p["lat"], p["lon"]))
    return best, haversine_km(lat, lon, best["lat"], best["lon"])
