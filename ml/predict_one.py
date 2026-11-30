"""
forecast(point_id) -> dict with the latest (live) forecast for one point.
This is the function the Flask back end calls. It reads the CSV files written
by the pipeline (python -m ml.run_pipeline), so it is fast and needs no model.

Example:
    from ml.predict_one import forecast
    forecast("P001")
"""
import json
from functools import lru_cache

import pandas as pd

from ml import config as C


@lru_cache(maxsize=1)
def _tables():
    """Load the output files once and keep them in memory."""
    pred = pd.read_csv(C.PROCESSED / "predictions.csv")
    sim = pd.read_csv(C.PROCESSED / "similar_seasons.csv")
    return pred, sim


def reload():
    """Call after re-running the pipeline so new files are picked up."""
    _tables.cache_clear()


def _clean(v):
    """NaN -> None, numpy numbers -> plain Python (so the dict is JSON-safe)."""
    if pd.isna(v):
        return None
    return v.item() if hasattr(v, "item") else v


def forecast(point_id):
    pred, sim = _tables()
    rows = pred[pred["point_id"] == point_id]
    if rows.empty:
        raise KeyError(f"Unknown point_id: {point_id}")
    latest = rows.sort_values("target_month").iloc[-1]

    s = sim[(sim["point_id"] == point_id) & (sim["target_month"] == latest["target_month"])]
    similar = None
    if not s.empty:
        s = s.iloc[0]
        similar = {"neighbours": json.loads(s["neighbours"]),
                   "stressed_count": int(s["stressed_count"]),
                   "watch_or_stress_count": int(s["watch_or_stress_count"])}

    return {
        "point_id": point_id,
        "district": latest["district_name"],
        "district_code": latest["district_code"],
        "base_month": latest["base_month"],        # last month with data
        "target_month": latest["target_month"],    # month being forecast
        "is_live": bool(latest["is_live"]),
        "ndvi_pred": _clean(latest["ndvi_pred"]),
        "ndvi_normal": _clean(latest["ndvi_normal"]),
        "z_score": _clean(latest["z_score"]),
        "level": _clean(latest["level"]),
        "top_drivers": json.loads(latest["top_drivers"]),
        "similar_seasons": similar,
        "model_version": latest["model_version"],
    }


if __name__ == "__main__":
    import sys
    print(json.dumps(forecast(sys.argv[1] if len(sys.argv) > 1 else "P001"), indent=2,
                     ensure_ascii=False))
