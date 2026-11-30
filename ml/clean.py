"""
Step 1: clean the 16-day NDVI and turn it into one value per point per month.

1. Quality filter: keep reliability 0 (good) or 1 (marginal), NDVI in [-0.2, 1.0].
2. Monthly mean NDVI per (point, month), with n_obs = number of 16-day values used.
3. Full monthly calendar per point. Short gaps (<= 2 months) are filled by
   straight-line interpolation inside each point; longer gaps stay empty.
4. Save data/processed/ndvi_monthly.parquet, inner-join monthly weather on
   (point_id, month) and save data/processed/monthly.parquet.
"""
import logging

import numpy as np
import pandas as pd

from ml import config as C
from ml.load_raw import load_ndvi, load_weather

log = logging.getLogger("ml.clean")


def qa_filter(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only trustworthy NDVI observations."""
    ok = df["reliability"].isin(C.GOOD_RELIABILITY) & df["ndvi"].between(C.NDVI_MIN, C.NDVI_MAX)
    return df[ok].copy()


def to_monthly(df: pd.DataFrame) -> pd.DataFrame:
    """Average the 16-day values that fall in each calendar month."""
    df = df.assign(month=df["date"].dt.to_period("M"))
    return (df.groupby(["point_id", "month"])
              .agg(ndvi=("ndvi", "mean"), n_obs=("ndvi", "size"))
              .reset_index())


def interpolate_short_gaps(s: pd.Series, max_gap: int = C.MAX_INTERP_GAP) -> pd.Series:
    """Linear interpolation of a single point's monthly series, but ONLY for gaps
    of at most `max_gap` months that have a real value on both sides.
    (pandas' interpolate(limit=2) would still fill the first 2 months of a
    longer gap, which we do not want, so we check each gap's length ourselves.)"""
    s = s.copy()
    is_nan = s.isna().to_numpy()
    filled = s.interpolate(method="linear", limit_area="inside")
    i, n = 0, len(s)
    while i < n:
        if is_nan[i]:
            j = i
            while j < n and is_nan[j]:
                j += 1
            gap_len = j - i
            inside = i > 0 and j < n            # has a value before and after
            if inside and gap_len <= max_gap:
                s.iloc[i:j] = filled.iloc[i:j]
            i = j
        else:
            i += 1
    return s


def build_calendar(monthly: pd.DataFrame) -> pd.DataFrame:
    """One row for every point and every month between the first and last month."""
    months = pd.period_range(monthly["month"].min(), monthly["month"].max(), freq="M")
    full = pd.MultiIndex.from_product([sorted(monthly["point_id"].unique()), months],
                                      names=["point_id", "month"]).to_frame(index=False)
    out = full.merge(monthly, on=["point_id", "month"], how="left")
    out["n_obs"] = out["n_obs"].fillna(0).astype(int)
    out["ndvi_raw"] = out["ndvi"]
    out["ndvi"] = out.groupby("point_id")["ndvi"].transform(interpolate_short_gaps)
    out["ndvi_interpolated"] = out["ndvi_raw"].isna() & out["ndvi"].notna()
    return out.drop(columns="ndvi_raw")


def run() -> pd.DataFrame:
    """Clean NDVI -> monthly calendar -> inner-join weather. Saves two parquet files."""
    raw = load_ndvi()
    good = qa_filter(raw)
    log.info("after QA filter: %d rows (dropped %d)", len(good), len(raw) - len(good))

    cal = build_calendar(to_monthly(good))
    log.info("monthly calendar: %d rows (%d points x %d months); real %d, interpolated %d, missing %d",
             len(cal), cal.point_id.nunique(), cal.month.nunique(), (cal.n_obs > 0).sum(),
             cal.ndvi_interpolated.sum(), cal.ndvi.isna().sum())
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    cal.assign(month=cal["month"].astype(str)).to_parquet(C.NDVI_MONTHLY_FILE, index=False)

    weather = load_weather()
    monthly = cal.merge(weather, on=["point_id", "month"], how="inner")
    log.info("inner join with weather: %d rows (%d NDVI months had no weather)",
             len(monthly), len(cal) - len(monthly))
    cols = ["point_id", "month", "ndvi", "n_obs", "ndvi_interpolated", "rain_mm", "temp_c"]
    monthly = monthly[cols]
    monthly.assign(month=monthly["month"].astype(str)).to_parquet(C.MONTHLY_FILE, index=False)
    log.info("saved %s and %s", C.NDVI_MONTHLY_FILE.relative_to(C.ROOT), C.MONTHLY_FILE.relative_to(C.ROOT))
    return monthly


if __name__ == "__main__":
    C.setup_logging()
    run()
