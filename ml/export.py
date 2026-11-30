"""
Step 7: build the output tables (used by ml/load_db.py) and also write them
as CSV files in data/processed/ for inspection:

- predictions.csv      one row per (point, target month) from 2021-01 to the live forecast
- similar_seasons.csv  kNN similar past seasons for the latest 24 target months
- district_summary.csv share of points per level, per official district and target month
"""
import logging

import pandas as pd

from ml import config as C
from ml.districts import load_points_table
from ml.evaluate import load_predictions

log = logging.getLogger("ml.export")


def district_level(pct_watch: float, pct_stress: float) -> str:
    """District rule: stress if >= 40% of points are stress; otherwise watch if
    watch + stress >= 40%; otherwise normal."""
    if pct_stress >= C.DISTRICT_STRESS_PCT:
        return "stress"
    if pct_watch + pct_stress >= C.DISTRICT_WATCH_PCT:
        return "watch"
    return "normal"


def build_predictions(p: pd.DataFrame) -> pd.DataFrame:
    """The predictions table (one row per point and target month)."""
    out = pd.DataFrame({
        "point_id": p["point_id"],
        "district_code": p["district_code"].astype(str),
        "base_month": p["month"].astype(str),
        "target_month": p["target_month"].astype(str),
        "ndvi_pred": p["ndvi_pred"].round(4),
        "ndvi_normal": p["ndvi_normal_next"].round(4),
        "z_score": p["z_score"].round(3),
        "level": p["level"],
        "top_drivers": p["top_drivers"],
        "ndvi_actual": p[C.TARGET].round(4),
        "level_actual": p["level_actual"],
        "out_of_sample": p["out_of_sample"],
        "is_live": p["is_live"],
        "model_version": p["model_version"],
        "rain_3m_anomaly": p["rain_3m_anomaly"],     # base month, for the district summary
    })
    return out.sort_values(["point_id", "target_month"]).reset_index(drop=True)


def build_similar(latest_target: pd.Period, months: int = C.SIMILAR_SEASONS_MONTHS) -> pd.DataFrame:
    """Similar seasons for every forecast row of the latest `months` target months."""
    sim = pd.read_parquet(C.SIMILAR_FILE)
    sim["target_month"] = pd.PeriodIndex(sim["target_month"], freq="M")
    sim = sim[sim["target_month"] >= latest_target - (months - 1)]
    sim = sim.assign(target_month=sim["target_month"].astype(str))
    cols = ["point_id", "target_month", "neighbours", "stressed_count", "watch_or_stress_count"]
    return sim[cols].sort_values(["point_id", "target_month"]).reset_index(drop=True)


def build_district_summary(pred: pd.DataFrame) -> pd.DataFrame:
    """Per official district and target month: share of points per level."""
    rows = []
    for (code, month), g in pred.dropna(subset=["level"]).groupby(["district_code", "target_month"]):
        share = g["level"].value_counts(normalize=True) * 100
        pw, ps = float(share.get("watch", 0.0)), float(share.get("stress", 0.0))
        rows.append({"district_code": code, "target_month": month, "n_points": len(g),
                     "pct_normal": round(float(share.get("normal", 0.0)), 1), "pct_watch": round(pw, 1),
                     "pct_stress": round(ps, 1), "level": district_level(pw, ps),
                     "mean_rain_3m_anomaly": round(float(g["rain_3m_anomaly"].mean()), 3)})
    return pd.DataFrame(rows).sort_values(["district_code", "target_month"]).reset_index(drop=True)


def build_all() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    p = load_predictions()
    pred = build_predictions(p)
    sim = build_similar(p["target_month"].max())
    summ = build_district_summary(pred)
    return pred, sim, summ


def run() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    pred, sim, summ = build_all()
    names = load_points_table()[["point_id", "district_name"]]
    pred.merge(names, on="point_id").to_csv(C.PROCESSED / "predictions.csv", index=False)
    sim.to_csv(C.PROCESSED / "similar_seasons.csv", index=False)
    summ.to_csv(C.PROCESSED / "district_summary.csv", index=False)
    live = pred[pred.is_live]
    log.info("predictions.csv %d rows (live %s, %d points), similar_seasons.csv %d rows, "
             "district_summary.csv %d rows", len(pred), live.target_month.iloc[0], len(live),
             len(sim), len(summ))
    return pred, sim, summ


if __name__ == "__main__":
    C.setup_logging()
    run()
