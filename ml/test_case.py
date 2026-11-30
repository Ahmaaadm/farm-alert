"""
Test your own case ("what if?").

Take a real point and month, change some conditions, and see what the model
forecasts for the NEXT month. The real case and your case are shown side by side.

Examples:
    # Real case only (no changes)
    python -m ml.test_case --point P001

    # Drought scenario: very dry 3 and 6 months, hot, low greenness
    python -m ml.test_case --point P001 --month 2026-04 --rain3 -70 --rain6 -50 --temp 2.5 --ndvi 0.30

    # Wet scenario in Zahle
    python -m ml.test_case --point P076 --month 2025-03 --rain3 80 --rain6 50

Options (all optional):
    --point   point id, e.g. P001                          (default P001)
    --month   base month YYYY-MM, the forecast is for the month after
              (default: the latest month = live forecast)
    --ndvi    greenness (NDVI) this month, e.g. 0.35
    --ndvi_prev  greenness last month
    --rain1   rain this month in mm
    --rain3   rain over the last 3 months vs. normal, in %  (e.g. -60 = 60% below normal)
    --rain6   rain over the last 6 months vs. normal, in %
    --temp    temperature vs. normal in °C (e.g. 2 = 2 °C hotter than normal)
"""
import argparse
import json

import joblib
import lightgbm as lgb
import pandas as pd
import shap

from ml import config as C
from ml.features import load_features
from ml.knn import query


def load_row(point_id, month):
    feat = load_features()
    rows = feat[feat.point_id == point_id]
    if rows.empty:
        raise SystemExit(f"Unknown point {point_id}. Use P001 ... P287.")
    if month is None:
        row = rows.sort_values("month").iloc[[-1]]
    else:
        row = rows[rows.month == pd.Period(month, "M")]
        if row.empty:
            first, last = rows.month.min(), rows.month.max()
            raise SystemExit(f"No complete data for {point_id} in {month} "
                             f"(available {first} to {last}, some months have gaps).")
    return row.copy()


def apply_changes(row, args, clim):
    """Overwrite the chosen inputs and recompute the features that depend on them."""
    r = row.copy()
    cal = r.month.iloc[0].month
    c = clim[(clim.point_id == r.point_id.iloc[0]) & (clim.cal_month == cal)].iloc[0]
    if args.ndvi is not None:
        r["ndvi_now"] = args.ndvi
    if args.ndvi_prev is not None:
        r["ndvi_prev"] = args.ndvi_prev
    if args.rain1 is not None:
        r["rain_1m"] = args.rain1
    if args.rain3 is not None:
        r["rain_3m_anomaly"] = args.rain3 / 100
    if args.rain6 is not None:
        r["rain_6m_anomaly"] = args.rain6 / 100
    if args.temp is not None:
        r["temp_anomaly"] = args.temp
    # Derived features (same formulas as ml/features.py)
    r["ndvi_anomaly"] = r["ndvi_now"] - c.ndvi_normal
    r["z_now"] = r["ndvi_anomaly"] / c.ndvi_std
    r["ndvi_change"] = r["ndvi_now"] - r["ndvi_prev"]
    return r


def forecast_row(r, model, cuts, explainer, indexes):
    X = r[C.LGBM_FEATURES]
    pred = float(model.predict(X)[0])
    z = (pred - r.ndvi_normal_next.iloc[0]) / r.ndvi_std_next.iloc[0]
    level = C.level_from_z(z, cuts["watch_z"], cuts["stress_z"])
    sv = explainer.shap_values(X)[0]
    drivers = sorted([(n, X.iloc[0][n], s) for n, s in zip(C.LGBM_FEATURES, sv)
                      if n not in C.CONTEXT_FEATURES], key=lambda t: -abs(t[2]))[:3]
    sim = query(indexes, str(r.district_code.iloc[0]), r)[0]
    return {"pred": pred, "z": z, "level": level, "drivers": drivers, "similar": sim}


def show(title, r, res):
    print(f"\n--- {title} ---")
    print(f"  inputs: NDVI now {r.ndvi_now.iloc[0]:.3f} | NDVI last month {r.ndvi_prev.iloc[0]:.3f} | "
          f"rain this month {r.rain_1m.iloc[0]:.0f} mm | rain 3m {r.rain_3m_anomaly.iloc[0] * 100:+.0f}% | "
          f"rain 6m {r.rain_6m_anomaly.iloc[0] * 100:+.0f}% | temp {r.temp_anomaly.iloc[0]:+.1f} °C")
    print(f"  forecast NDVI {res['pred']:.3f}  (normal {r.ndvi_normal_next.iloc[0]:.3f})  "
          f"z = {res['z']:+.2f}  ->  LEVEL: {res['level'].upper()}")
    print("  top reasons:")
    for name, val, s in res["drivers"]:
        arrow = "raises" if s > 0 else "lowers"
        print(f"    - {C.FEATURE_LABELS[name]} = {val:.3f}  ({arrow} NDVI by {abs(s):.3f})")
    sim = res["similar"]
    print(f"  similar past seasons: {sim['stressed_count']}/5 became stress, "
          f"{sim['watch_or_stress_count']}/5 watch or stress")
    for n in sim["neighbours"]:
        print(f"    - {n['point_id']} {n['month']}: rain 3m {n['rain_3m_anomaly'] * 100:+.0f}%, "
              f"temp {n['temp_anomaly']:+.1f} °C -> next month {n['next_level']} (distance {n['distance']})")


def main():
    ap = argparse.ArgumentParser(description="Test a what-if case with the Farm Alert model")
    ap.add_argument("--point", default="P001")
    ap.add_argument("--month", default=None)
    for name in ["ndvi", "ndvi_prev", "rain1", "rain3", "rain6", "temp"]:
        ap.add_argument(f"--{name}", type=float, default=None)
    args = ap.parse_args()

    model = lgb.Booster(model_file=str(C.MODEL_FILE))
    cuts = json.loads(C.CUTOFF_FILE.read_text())
    explainer = shap.TreeExplainer(model)
    indexes = joblib.load(C.KNN_FILE)
    clim = pd.read_parquet(C.CLIMATOLOGY_FILE)

    real = load_row(args.point, args.month)
    base_m, target_m = real.month.iloc[0], real.target_month.iloc[0]
    print(f"Point {args.point} (district {real.district_code.iloc[0]}): data of {base_m} -> forecast for {target_m}")

    res_real = forecast_row(real, model, cuts, explainer, indexes)
    show("REAL case", real, res_real)
    actual = real[C.TARGET].iloc[0]
    if pd.notna(actual):
        za = (actual - real.ndvi_normal_next.iloc[0]) / real.ndvi_std_next.iloc[0]
        print(f"  what really happened: NDVI {actual:.3f}, z = {za:+.2f} -> {C.level_from_z(za).upper()}")

    changed = any(getattr(args, k) is not None for k in ["ndvi", "ndvi_prev", "rain1", "rain3", "rain6", "temp"])
    if changed:
        mine = apply_changes(real, args, clim)
        show("YOUR case", mine, forecast_row(mine, model, cuts, explainer, indexes))


if __name__ == "__main__":
    main()
