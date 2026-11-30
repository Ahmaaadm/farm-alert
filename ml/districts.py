"""
Assign every point to its OFFICIAL district by spatial join (not by name).

The hand-typed district names (e.g. "Tyre") do not match the official names
in the GeoJSON (e.g. "Sour"), so we never join on names:
1. point inside a district polygon  -> that district (sjoin, predicate="within")
2. point outside every polygon (coast edge) -> the nearest district (sjoin_nearest)
Saves data/processed/points.parquet and copies the GeoJSON for the front end.
"""
import logging
import shutil
import warnings

import geopandas as gpd
import pandas as pd

from ml import config as C
from ml.load_raw import DataError, load_districts_geojson, load_points

log = logging.getLogger("ml.districts")


def districts_gdf() -> gpd.GeoDataFrame:
    """District polygons with code, name and governorate columns (EPSG:4326)."""
    load_districts_geojson()                     # validates and logs the property names
    gdf = gpd.read_file(C.DISTRICTS_GEOJSON).to_crs("EPSG:4326")
    cols = {C.DISTRICT_CODE_FIELD: "district_code", C.DISTRICT_NAME_FIELD: "district_name"}
    if C.GOVERNORATE_FIELD in gdf:
        cols[C.GOVERNORATE_FIELD] = "district_governorate"
    return gdf.rename(columns=cols)[list(cols.values()) + ["geometry"]]


def assign_districts(points: pd.DataFrame, districts: gpd.GeoDataFrame) -> pd.DataFrame:
    """Add district_code / district_name to each point (inside, else nearest)."""
    gp = gpd.GeoDataFrame(points, geometry=gpd.points_from_xy(points.lon, points.lat), crs="EPSG:4326")
    inside = gpd.sjoin(gp, districts, how="left", predicate="within").drop(columns="index_right")
    inside = inside[~inside.index.duplicated()]          # a point on a shared border: keep one
    outside = inside["district_code"].isna()
    if outside.any():
        with warnings.catch_warnings():                  # distance in degrees is fine for "nearest"
            warnings.simplefilter("ignore", UserWarning)
            near = gpd.sjoin_nearest(gp[outside], districts, how="left").drop(columns="index_right")
        near = near[~near.index.duplicated()]
        for c in ["district_code", "district_name", "district_governorate"]:
            if c in near:
                inside.loc[outside, c] = near[c]
        log.info("%d points outside every polygon -> nearest district: %s", outside.sum(),
                 list(inside.loc[outside, "point_id"]))
    out = pd.DataFrame(inside.drop(columns="geometry"))
    if "district_governorate" in out:
        out["governorate"] = out["governorate"].fillna(out["district_governorate"]) \
            if "governorate" in out else out["district_governorate"]
        out = out.drop(columns="district_governorate")
    if out["district_code"].isna().any():
        raise DataError(f"Points without a district: {list(out.loc[out.district_code.isna(), 'point_id'])}")
    return out


def log_name_differences(pts: pd.DataFrame) -> None:
    """Informational: hand-typed district vs. official district."""
    pairs = (pts.groupby(["hand_district", "district_name"]).size()
                .reset_index(name="n").sort_values("hand_district"))
    for hand, rows in pairs.groupby("hand_district"):
        if len(rows) > 1 or rows.district_name.iloc[0] != hand:
            log.info("hand-typed '%s' -> official %s", hand,
                     ", ".join(f"{r.district_name} ({r.n})" for r in rows.itertuples()))


def run() -> pd.DataFrame:
    pts = assign_districts(load_points(), districts_gdf())
    log_name_differences(pts)
    log.info("%d points assigned to %d official districts", len(pts), pts.district_code.nunique())
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    pts.to_parquet(C.POINTS_FILE, index=False)
    C.FRONTEND_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(C.DISTRICTS_GEOJSON, C.FRONTEND_GEOJSON)
    log.info("saved %s and copied GeoJSON to %s", C.POINTS_FILE.relative_to(C.ROOT),
             C.FRONTEND_GEOJSON.relative_to(C.ROOT))
    return pts


def load_points_table() -> pd.DataFrame:
    """Read the points table written by run()."""
    if not C.POINTS_FILE.exists():
        raise DataError("data/processed/points.parquet missing: run python -m ml.districts first")
    return pd.read_parquet(C.POINTS_FILE)


if __name__ == "__main__":
    C.setup_logging()
    run()
