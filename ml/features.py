"""
Step 2: build the climatology ("normal" values) and the model features.

Time rule: a row (point p, month t) uses only what is known at the END of month t.
Its target is the NDVI of month t+1.

Leakage guards:
- Climatology is computed from TRAINING years only (2005-2020).
- A row is assigned to train/val/test by the year of its TARGET month, so no
  training target lies inside a validation or test year.
- ndvi_now must be a REAL observation. An interpolated value at month t was
  computed from month t+1 (the target), so it would leak the answer.
  ndvi_prev may be interpolated: its right-hand neighbour is month t, which is
  known. ndvi_last_year (t-12) is entirely in the past.
- The target ndvi_next is also a real observation only (we score against real data).
"""
import logging

import numpy as np
import pandas as pd

from ml import config as C
from ml.districts import load_points_table

log = logging.getLogger("ml.features")


def split_of_year(year: int) -> str:
    """train / val / test from a (target) year."""
    if C.TRAIN_YEARS[0] <= year <= C.TRAIN_YEARS[1]:
        return "train"
    if C.VAL_YEARS[0] <= year <= C.VAL_YEARS[1]:
        return "val"
    if year >= C.TEST_START:
        return "test"
    return "none"   # e.g. Dec 2004, before the first training year


def add_rolling_rain(df: pd.DataFrame) -> pd.DataFrame:
    """3- and 6-month rain sums ending at month t (t-2..t and t-5..t)."""
    df = df.sort_values(["point_id", "month"]).copy()
    g = df.groupby("point_id")["rain_mm"]
    df["rain_3m"] = g.transform(lambda s: s.rolling(3, min_periods=3).sum())
    df["rain_6m"] = g.transform(lambda s: s.rolling(6, min_periods=6).sum())
    return df


def compute_climatology(df: pd.DataFrame, years: tuple[int, int] = C.TRAIN_YEARS) -> pd.DataFrame:
    """Normal values per (point, calendar month), from the given years ONLY.
    df must already contain rain_3m and rain_6m."""
    yr = df["month"].dt.year
    hist = df[(yr >= years[0]) & (yr <= years[1])]
    clim = (hist.groupby(["point_id", hist["month"].dt.month.rename("cal_month")])
                .agg(ndvi_normal=("ndvi", "mean"),
                     ndvi_std=("ndvi", "std"),
                     rain3_normal=("rain_3m", "mean"),
                     rain6_normal=("rain_6m", "mean"),
                     rain_normal=("rain_mm", "mean"),      # monthly rain, for the charts
                     temp_normal=("temp_c", "mean"),
                     n_years=("ndvi", "count"))
                .reset_index())
    clim["ndvi_std"] = clim["ndvi_std"].fillna(C.NDVI_STD_FLOOR).clip(lower=C.NDVI_STD_FLOOR)
    return clim


def rain_anomaly(rain_sum, rain_normal):
    """(rain sum - normal) / max(normal, 5 mm). A fraction: -0.45 = 45% below normal."""
    return (rain_sum - rain_normal) / np.maximum(rain_normal, C.RAIN_NORMAL_FLOOR)


def build_features(monthly: pd.DataFrame, clim: pd.DataFrame) -> pd.DataFrame:
    """One row per (point, month t) with all features, the target, and helpers."""
    df = monthly.sort_values(["point_id", "month"]).copy()
    if "rain_3m" not in df:
        df = add_rolling_rain(df)
    g = df.groupby("point_id")

    # NDVI that is a real observation (not filled by interpolation)
    df["ndvi_real"] = df["ndvi"].where(~df["ndvi_interpolated"])

    df["ndvi_now"] = df["ndvi_real"]
    df["ndvi_prev"] = g["ndvi"].shift(1)
    df["ndvi_last_year"] = g["ndvi"].shift(12)
    df["rain_1m"] = df["rain_mm"]

    # Target and target month
    df["ndvi_next"] = df.groupby("point_id")["ndvi_real"].shift(-1)
    df["target_month"] = df["month"] + 1

    # Join the normals for month t ...
    df["cal_month"] = df["month"].dt.month
    df = df.merge(clim[["point_id", "cal_month", "ndvi_normal", "ndvi_std", "rain3_normal",
                        "rain6_normal", "temp_normal"]],
                  on=["point_id", "cal_month"], how="left")
    # ... and for month t+1. The normal of NEXT month is known in advance (it is a
    # fixed table from the training years), so it is allowed as a feature: it tells
    # the model what is usual for the month being predicted.
    nxt = clim[["point_id", "cal_month", "ndvi_normal", "ndvi_std"]].rename(
        columns={"cal_month": "target_cal_month", "ndvi_normal": "ndvi_normal_next",
                 "ndvi_std": "ndvi_std_next"})
    df["target_cal_month"] = df["target_month"].dt.month
    df = df.merge(nxt, on=["point_id", "target_cal_month"], how="left")

    # Anomalies (how far from normal)
    df["ndvi_anomaly"] = df["ndvi_now"] - df["ndvi_normal"]
    df["rain_3m_anomaly"] = rain_anomaly(df["rain_3m"], df["rain3_normal"])
    df["rain_6m_anomaly"] = rain_anomaly(df["rain_6m"], df["rain6_normal"])
    df["temp_anomaly"] = df["temp_c"] - df["temp_normal"]

    # Extra features (version 2), all known at the end of month t
    df["z_now"] = df["ndvi_anomaly"] / df["ndvi_std"]                  # anomaly in "normal variations"
    df["ndvi_change"] = df["ndvi_now"] - df["ndvi_prev"]               # rising or falling this month
    df["normal_change"] = df["ndvi_normal_next"] - df["ndvi_normal"]   # usual seasonal move t -> t+1

    # Calendar features
    df["month_num"] = df["cal_month"]
    df["month_sin"] = np.sin(2 * np.pi * df["month_num"] / 12)
    df["month_cos"] = np.cos(2 * np.pi * df["month_num"] / 12)

    df["split"] = df["target_month"].dt.year.map(split_of_year)

    keep = (["point_id", "district_code", "month", "target_month", "split"]
            + [c for c in C.LGBM_FEATURES if c != "district_code"]
            + ["month_sin", "month_cos", C.TARGET, "ndvi_normal_next", "ndvi_std_next",
               "ndvi_interpolated", "n_obs"])
    keep = list(dict.fromkeys(keep))          # drop duplicate column names, keep order
    return df[keep].sort_values(["point_id", "month"]).reset_index(drop=True)


def finalize(feat: pd.DataFrame, latest_month: pd.Period) -> pd.DataFrame:
    """Keep complete rows (all features + target) for training/evaluation,
    plus every row of the latest month (no target yet) for the live forecast."""
    needed = [c for c in C.LGBM_FEATURES + C.KNN_FEATURES if c != "district_code"]
    complete = feat[needed].notna().all(axis=1)
    has_target = feat[C.TARGET].notna()
    is_live = feat["month"] == latest_month
    out = feat[(complete & has_target) | is_live].copy()
    out["is_live"] = out["month"] == latest_month
    out["district_code"] = pd.Categorical(out["district_code"], categories=sorted(feat["district_code"].unique()))
    return out


def run() -> tuple[pd.DataFrame, pd.DataFrame]:
    monthly = pd.read_parquet(C.MONTHLY_FILE)
    monthly["month"] = pd.PeriodIndex(monthly["month"], freq="M")
    # official district per point (from the spatial join)
    monthly = monthly.merge(load_points_table()[["point_id", "district_code"]], on="point_id", how="left")
    monthly = add_rolling_rain(monthly)

    clim = compute_climatology(monthly)
    log.info("climatology: %d rows (points x 12 months) from %d-%d; min years per cell: %d",
             len(clim), *C.TRAIN_YEARS, clim.n_years.min())

    feat = build_features(monthly, clim)
    latest = monthly.loc[monthly["ndvi"].notna(), "month"].max()
    out = finalize(feat, latest)
    log.info("all rows: %d, kept: %d (live month %s: %d rows)", len(feat), len(out), latest, out.is_live.sum())
    log.info("rows per split: %s", out[~out.is_live].split.value_counts().to_dict())

    C.ARTIFACTS.mkdir(parents=True, exist_ok=True)
    clim.to_parquet(C.CLIMATOLOGY_FILE, index=False)
    save = out.assign(month=out["month"].astype(str), target_month=out["target_month"].astype(str))
    save.to_parquet(C.FEATURES_FILE, index=False)
    log.info("saved %s and %s", C.FEATURES_FILE.relative_to(C.ROOT), C.CLIMATOLOGY_FILE.relative_to(C.ROOT))
    return out, clim


def load_features() -> pd.DataFrame:
    """Read features.parquet back with proper types (Period months, categorical district)."""
    df = pd.read_parquet(C.FEATURES_FILE)
    df["month"] = pd.PeriodIndex(df["month"], freq="M")
    df["target_month"] = pd.PeriodIndex(df["target_month"], freq="M")
    # Fixed, sorted category list so LightGBM always sees the same district codes
    names = df["district_code"].astype(str)
    df["district_code"] = pd.Categorical(names, categories=sorted(names.unique()))
    return df


if __name__ == "__main__":
    C.setup_logging()
    run()
