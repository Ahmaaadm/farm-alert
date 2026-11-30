"""Tests for ml/clean.py (QA filter, monthly mean, interpolation). Run: python -m pytest -q"""
import numpy as np
import pandas as pd

from ml.clean import build_calendar, interpolate_short_gaps, qa_filter, to_monthly


# ------------------------------------------------------------------ 1. QA filter
def test_qa_filter_drops_snow_and_cloud():
    df = pd.DataFrame({"reliability": [0, 1, 2, 3, -1, 0],
                       "ndvi": [0.5, 0.4, 0.3, 0.2, -3000, 1.5]})
    kept = qa_filter(df)
    assert set(kept["reliability"]) <= {0, 1}
    assert 2 not in kept["reliability"].values and 3 not in kept["reliability"].values
    assert len(kept) == 2            # the 1.5 NDVI (out of range) is also dropped


# ------------------------------------------------------------------ 2. interpolation limit
def test_interpolation_fills_gaps_up_to_two_months():
    s = pd.Series([0.1, np.nan, np.nan, 0.4])
    out = interpolate_short_gaps(s)
    assert np.allclose(out, [0.1, 0.2, 0.3, 0.4])


def test_interpolation_stops_after_two_missing_months():
    s = pd.Series([0.1, np.nan, np.nan, np.nan, 0.5])
    out = interpolate_short_gaps(s)
    assert out.iloc[1:4].isna().all()          # the whole 3-month gap stays empty


def test_interpolation_never_extrapolates_edges():
    s = pd.Series([np.nan, 0.2, 0.3, np.nan])
    out = interpolate_short_gaps(s)
    assert np.isnan(out.iloc[0]) and np.isnan(out.iloc[3])


def test_build_calendar_flags_interpolated_months():
    m = pd.DataFrame({"point_id": ["P001"] * 3,
                      "month": pd.PeriodIndex(["2020-01", "2020-03", "2020-04"], freq="M"),
                      "ndvi": [0.2, 0.4, 0.5], "n_obs": [2, 2, 2]})
    cal = build_calendar(m)
    feb = cal[cal.month == pd.Period("2020-02", "M")].iloc[0]
    assert feb.ndvi_interpolated and np.isclose(feb.ndvi, 0.3) and feb.n_obs == 0




def test_monthly_mean_is_correct():
    df = pd.DataFrame({"point_id": ["P001"] * 3 + ["P002"],
                       "date": pd.to_datetime(["2020-01-01", "2020-01-17", "2020-02-02", "2020-01-01"]),
                       "ndvi": [0.2, 0.4, 0.5, 0.7]})
    m = to_monthly(df).set_index(["point_id", "month"])
    jan = m.loc[("P001", pd.Period("2020-01", "M"))]
    assert np.isclose(jan.ndvi, 0.3) and jan.n_obs == 2
    assert m.loc[("P001", pd.Period("2020-02", "M"))].n_obs == 1
    assert np.isclose(m.loc[("P002", pd.Period("2020-01", "M"))].ndvi, 0.7)
