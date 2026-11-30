"""Tests for ml/features.py and the level rules. Run: python -m pytest -q"""
import numpy as np
import pandas as pd

from ml import config as C
from ml.clean import build_calendar
from ml.features import add_rolling_rain, build_features, compute_climatology, rain_anomaly


# ------------------------------------------------------------------ helpers
def synthetic_monthly(n_years=20, start="2005-01", seed=0):
    """A clean monthly table for 2 points with a seasonal NDVI curve and weather."""
    rng = np.random.default_rng(seed)
    months = pd.period_range(start, periods=12 * n_years, freq="M")
    rows = []
    for pid, district in [("P001", "LB51"), ("P002", "LB25")]:
        for m in months:
            rows.append({"point_id": pid, "district_code": district, "month": m,
                         "ndvi": 0.4 + 0.1 * np.sin(2 * np.pi * m.month / 12) + rng.normal(0, 0.02),
                         "n_obs": 2, "ndvi_interpolated": False,
                         "rain_mm": max(0, 60 * np.cos(2 * np.pi * m.month / 12) + rng.normal(0, 10)),
                         "temp_c": 17 + 8 * np.sin(2 * np.pi * (m.month - 4) / 12)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ 3. climatology = train years only
def test_climatology_uses_training_years_only():
    df = add_rolling_rain(synthetic_monthly())
    clim_before = compute_climatology(df)
    # Change every value after the training period: the normals must not move
    after = df["month"].dt.year > C.TRAIN_YEARS[1]
    df2 = df.copy()
    df2.loc[after, ["ndvi", "rain_mm", "temp_c"]] = 999.0
    clim_after = compute_climatology(add_rolling_rain(df2))
    cols = ["ndvi_normal", "ndvi_std", "rain3_normal", "rain6_normal", "temp_normal"]
    pd.testing.assert_frame_equal(clim_before[cols], clim_after[cols])
    assert clim_before["ndvi_std"].min() >= C.NDVI_STD_FLOOR


# ------------------------------------------------------------------ 4. no feature uses month t+1
def test_no_feature_uses_next_month():
    """Change month t+1 and check that no feature of month t changes.
    We test months after the training years: there the climatology (normal
    values, including next month's normal) is a fixed table that month t+1
    cannot influence - exactly the situation of a real forecast."""
    base = synthetic_monthly()
    # A missing month inside the series, so interpolation is also tested for leaks
    gap = (base.point_id == "P001") & (base.month == pd.Period("2022-06", "M"))
    base.loc[gap, "ndvi"] = np.nan

    def features_of(monthly):
        cal = build_calendar(monthly[["point_id", "month", "ndvi", "n_obs"]].dropna(subset=["ndvi"]))
        cal = cal.merge(monthly[["point_id", "month", "district_code", "rain_mm", "temp_c"]],
                        on=["point_id", "month"])
        clim = compute_climatology(add_rolling_rain(cal))
        return build_features(cal, clim)

    feat_cols = [c for c in C.LGBM_FEATURES + C.KNN_FEATURES if c != "district"]
    for t in ["2022-05", "2022-06", "2023-03"]:
        t = pd.Period(t, "M")
        changed = base.copy()
        nxt = changed.month == t + 1
        changed.loc[nxt, ["ndvi", "rain_mm", "temp_c"]] *= 3     # change month t+1 only
        a, b = features_of(base), features_of(changed)
        ra = a[(a.point_id == "P001") & (a.month == t)][feat_cols]
        rb = b[(b.point_id == "P001") & (b.month == t)][feat_cols]
        pd.testing.assert_frame_equal(ra.reset_index(drop=True), rb.reset_index(drop=True))


# ------------------------------------------------------------------ 5. stress rule
def test_stress_level_rule():
    cases = {0.3: "normal", 0.0: "normal", -0.5: "normal", -0.51: "watch",
             -0.8: "watch", -1.0: "watch", -1.01: "stress", -3.0: "stress"}
    for z, expected in cases.items():
        assert C.level_from_z(z) == expected, z
    assert C.level_from_z(float("nan")) is None
    # custom cut-offs (used for the predicted z-score)
    assert C.level_from_z(-0.3, watch_z=-0.2, stress_z=-0.6) == "watch"
    assert C.level_from_z(-0.61, watch_z=-0.2, stress_z=-0.6) == "stress"
    assert C.level_from_z(-0.2, watch_z=-0.2, stress_z=-0.6) == "normal"


def test_district_level_rule():
    from ml.export import district_level
    assert district_level(pct_watch=0, pct_stress=40) == "stress"
    assert district_level(pct_watch=20, pct_stress=20) == "watch"
    assert district_level(pct_watch=39, pct_stress=0) == "normal"


def test_rain_anomaly_formula_hand_made():
    # (sum of last 3 months - normal) / max(normal, 5)
    assert np.isclose(rain_anomaly(55.0, 100.0), -0.45)      # 45% below normal
    assert np.isclose(rain_anomaly(30.0, 20.0), 0.5)
    assert np.isclose(rain_anomaly(4.0, 2.0), (4 - 2) / 5)   # normal floored at 5 mm
    df = pd.DataFrame({"point_id": ["P001"] * 4, "month": pd.period_range("2020-01", periods=4, freq="M"),
                       "rain_mm": [10.0, 20.0, 30.0, 40.0]})
    r = add_rolling_rain(df)
    assert np.isnan(r.rain_3m.iloc[1]) and r.rain_3m.iloc[2] == 60 and r.rain_3m.iloc[3] == 90
