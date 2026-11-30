"""
Read and VALIDATE the raw input files (data/raw/).
Every loader checks the expected columns, types and sizes, and stops with a
clear message (DataError) if something is wrong. Only needed columns are read.
"""
import json
import logging

import pandas as pd

from ml import config as C

log = logging.getLogger("ml.load_raw")


class DataError(Exception):
    """A raw file is missing or does not look as expected."""


def _require_file(path) -> None:
    if not path.exists():
        raise DataError(f"Missing input file: {path.relative_to(C.ROOT)}")


def _require_columns(df: pd.DataFrame, cols: list[str], name: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise DataError(f"{name}: missing columns {missing}. Found: {list(df.columns)}")


def ndvi_file():
    """The configured NDVI file, or the only *-MOD13Q1-061-results.csv in data/raw."""
    if C.NDVI_FILE.exists():
        return C.NDVI_FILE
    files = sorted(C.RAW.glob("*-MOD13Q1-061-results.csv"))
    if len(files) != 1:
        raise DataError(f"Expected one *-MOD13Q1-061-results.csv in data/raw, found {len(files)}. "
                        f"Set NDVI_FILE in ml/config.py.")
    return files[0]


def load_ndvi() -> pd.DataFrame:
    """Raw 16-day NDVI observations: point_id, district, lat, lon, date, ndvi, reliability."""
    path = ndvi_file()
    cols = ["ID", "Category", "Latitude", "Longitude", "Date", C.NDVI_COL, C.RELIABILITY_COL]
    header = pd.read_csv(path, nrows=0)
    _require_columns(header, cols, path.name)
    df = pd.read_csv(path, usecols=cols)
    df["Date"] = pd.to_datetime(df["Date"], format="%Y-%m-%d", errors="coerce")
    if df["Date"].isna().any():
        raise DataError(f"{path.name}: {df['Date'].isna().sum()} rows have an unreadable Date")
    for c in [C.NDVI_COL, C.RELIABILITY_COL, "Latitude", "Longitude"]:
        if not pd.api.types.is_numeric_dtype(df[c]):
            raise DataError(f"{path.name}: column {c} is not numeric")
    lo, hi = C.EXPECTED_NDVI_ROWS
    if not lo <= len(df) <= hi:
        log.warning("NDVI rows = %d, outside the expected %d-%d", len(df), lo, hi)
    log.info("NDVI file %s: %d rows, %d points, %s to %s", path.name, len(df), df.ID.nunique(),
             df.Date.min().date(), df.Date.max().date())
    return df.rename(columns={"ID": "point_id", "Category": "district", "Latitude": "lat",
                              "Longitude": "lon", "Date": "date", C.NDVI_COL: "ndvi",
                              C.RELIABILITY_COL: "reliability"})


def load_weather() -> pd.DataFrame:
    """Monthly weather: point_id, month (Period), rain_mm, temp_c."""
    _require_file(C.WEATHER_FILE)
    df = pd.read_csv(C.WEATHER_FILE)
    _require_columns(df, ["point_id", "month", "rain_mm", "temp_c"], C.WEATHER_FILE.name)
    try:
        df["month"] = pd.PeriodIndex(df["month"], freq="M")
    except Exception as err:
        raise DataError(f"{C.WEATHER_FILE.name}: month must be YYYY-MM ({err})") from err
    if (df["rain_mm"] < 0).any():
        raise DataError(f"{C.WEATHER_FILE.name}: negative rain values")
    if df.duplicated(["point_id", "month"]).any():
        raise DataError(f"{C.WEATHER_FILE.name}: duplicate (point_id, month) rows")
    log.info("weather: %d rows, %d points, %s to %s", len(df), df.point_id.nunique(),
             df.month.min(), df.month.max())
    return df[["point_id", "month", "rain_mm", "temp_c"]]


def load_points() -> pd.DataFrame:
    """One row per point: point_id, name, lat, lon, hand_district, governorate, assumed_main_crop.
    Coordinates come from the NDVI file (the trusted source). If points_metadata.csv
    exists it adds name / governorate / crop; otherwise name = point_id and
    the crop stays empty (we never invent data)."""
    nd = load_ndvi()
    pts = (nd.drop_duplicates("point_id")[["point_id", "district", "lat", "lon"]]
             .rename(columns={"district": "hand_district"}))
    if C.POINTS_METADATA_FILE.exists():
        meta = pd.read_csv(C.POINTS_METADATA_FILE)
        _require_columns(meta, ["point_id", "name", "assumed_main_crop"], C.POINTS_METADATA_FILE.name)
        keep = [c for c in ["point_id", "name", "governorate", "assumed_main_crop"] if c in meta]
        pts = pts.merge(meta[keep], on="point_id", how="left")
        log.info("points metadata: %d rows merged", len(meta))
    else:
        log.warning("points_metadata.csv not found: name = point_id, crop left empty")
        pts["name"] = pts["point_id"]
        pts["governorate"] = None
        pts["assumed_main_crop"] = None
    pts["name"] = pts["name"].fillna(pts["point_id"])
    if len(pts) != C.EXPECTED_POINTS:
        log.warning("%d points found, expected %d", len(pts), C.EXPECTED_POINTS)
    return pts.sort_values("point_id").reset_index(drop=True)


def load_crop_rules() -> pd.DataFrame:
    """The crop knowledge table, loaded as-is."""
    _require_file(C.CROP_RULES_FILE)
    df = pd.read_csv(C.CROP_RULES_FILE)
    cols = ["crop", "growing_months", "sensitive_stage", "sensitive_months", "water_need",
            "action_if_watch", "action_if_stress", "note_if_irrigated"]
    _require_columns(df, cols, C.CROP_RULES_FILE.name)
    if len(df) != C.EXPECTED_CROPS:
        log.warning("crop_rules.csv has %d crops, expected %d", len(df), C.EXPECTED_CROPS)
    return df[cols]


def load_districts_geojson() -> dict:
    """The districts GeoJSON as a dict, with its property names checked."""
    _require_file(C.DISTRICTS_GEOJSON)
    gj = json.loads(C.DISTRICTS_GEOJSON.read_text(encoding="utf-8"))
    if gj.get("type") != "FeatureCollection" or not gj.get("features"):
        raise DataError(f"{C.DISTRICTS_GEOJSON.name} is not a GeoJSON FeatureCollection")
    props = list(gj["features"][0]["properties"])
    log.info("districts GeoJSON: %d features, properties: %s", len(gj["features"]), props)
    for f in [C.DISTRICT_NAME_FIELD, C.DISTRICT_CODE_FIELD]:
        if f not in props:
            raise DataError(f"GeoJSON has no property '{f}'. Available: {props}. "
                            f"Update DISTRICT_NAME_FIELD / DISTRICT_CODE_FIELD in ml/config.py.")
    return gj
