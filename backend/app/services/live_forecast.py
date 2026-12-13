"""Live forecast: the API runs the two trained models when someone checks a farm.

At start-up we load the trained models from artifacts/ (made by python -m ml.run_pipeline):
- LightGBM (lgbm_model.txt) and its Watch / Stress cut-offs (level_cutoffs.json)
- the kNN search indexes, one per district (knn_indexes.joblib)
- the "normal" values of every point and month (climatology.parquet)

Then, for one point:
1. read its monthly history (greenness, rain, temperature) from the database
2. build the 15 features, with the same code the pipeline uses (ml/features.py)
3. LightGBM predicts next month's greenness -> Z score -> Normal / Watch / Stress
4. "what if normal?" for each factor -> the reasons ("Why")
5. kNN finds the 5 most similar past seasons and what happened after them
"""
import json
from dataclasses import dataclass

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sqlalchemy import func, select

from backend.app.database import db
from backend.app.errors import NotFound
from backend.app.models import MonthlyData, Prediction, SimilarSeason
from ml import config as C
from ml import knn
from ml.features import build_features
from ml.predict import drivers_from_effects, reason_effects


@dataclass
class TrainedModels:
    lgbm: lgb.Booster
    cutoffs: dict
    knn_indexes: dict
    normals: pd.DataFrame
    version: str


def load_models() -> TrainedModels:
    """Read the trained models from artifacts/ (once, when the back end starts)."""
    needed = [C.MODEL_FILE, C.CUTOFF_FILE, C.KNN_FILE, C.CLIMATOLOGY_FILE, C.TRAIN_INFO_FILE]
    missing = [f.name for f in needed if not f.exists()]
    if missing:
        raise RuntimeError(f"Missing model files in artifacts/: {', '.join(missing)}. "
                           "Run the pipeline first: python -m ml.run_pipeline --skip-train")
    return TrainedModels(
        lgbm=lgb.Booster(model_file=str(C.MODEL_FILE)),
        cutoffs=json.loads(C.CUTOFF_FILE.read_text()),
        knn_indexes=joblib.load(C.KNN_FILE),
        normals=pd.read_parquet(C.CLIMATOLOGY_FILE),
        version=json.loads(C.TRAIN_INFO_FILE.read_text())["model_version"],
    )


def newest_month():
    """The newest month with satellite data: the forecast is made from it."""
    return db().scalar(select(func.max(MonthlyData.month)).where(MonthlyData.ndvi.is_not(None)))


def _two_decimals(value):
    return None if value is None else round(value, 2)


def point_features(models: TrainedModels, point: dict, base_month) -> pd.Series:
    """The model inputs of one point for base_month (one row, like the pipeline's)."""
    # the whole history of the point (about 260 months): the rain sums then come out exactly
    # like the pipeline's, to the last decimal
    rows = db().scalars(select(MonthlyData).where(MonthlyData.point_id == point["point_id"],
                                                  MonthlyData.month <= base_month)
                        .order_by(MonthlyData.month)).all()
    if not rows or rows[-1].month != base_month:
        raise NotFound(f"No data for point '{point['point_id']}' in {base_month:%Y-%m}")
    months = pd.DataFrame({
        "point_id": point["point_id"], "district_code": point["district_code"],
        "month": [pd.Period(r.month, "M") for r in rows],
        "ndvi": [r.ndvi for r in rows], "ndvi_interpolated": [bool(r.ndvi_interpolated) for r in rows],
        # NASA gives rain and temperature with 2 decimals; the database keeps them in a smaller
        # number type, so we round back to the exact original values
        "rain_mm": [_two_decimals(r.rain_mm) for r in rows], "temp_c": [_two_decimals(r.temp_c) for r in rows],
        "n_obs": None,
    })
    normals = models.normals[models.normals.point_id == point["point_id"]]
    features = build_features(months, normals).iloc[-1]          # the row of base_month
    # the normals each reason is shown next to ("Rain this month: 12 mm, normal 40 mm")
    this_month = normals[normals.cal_month == base_month.month].iloc[0]
    for name in ["rain_normal", "rain3_normal", "rain6_normal", "temp_normal"]:
        features[name] = this_month[name]
    return features


def forecast_point(models: TrainedModels, point: dict) -> tuple[Prediction, SimilarSeason]:
    """Run LightGBM and kNN for one point. Returns the forecast and the similar seasons
    (the same shapes as the database rows, so the routes can use either)."""
    base_month = newest_month()
    row = point_features(models, point, base_month)

    # LightGBM: next month's greenness
    X = pd.DataFrame([row[C.LGBM_FEATURES]])
    X["district_code"] = pd.Categorical(X["district_code"], categories=models.lgbm.pandas_categorical[0])
    X = X.astype({c: float for c in C.LGBM_FEATURES if c != "district_code"})
    ndvi_pred = float(models.lgbm.predict(X)[0])

    # how unusual is it for this place and month -> the level
    z = (ndvi_pred - row["ndvi_normal_next"]) / row["ndvi_std_next"]
    level = C.level_from_z(z, models.cutoffs["watch_z"], models.cutoffs["stress_z"])

    # the reasons: forecast now vs forecast if each factor were normal
    full = pd.DataFrame([row])
    effects = reason_effects(models.lgbm, X, full).iloc[0]
    reasons = drivers_from_effects(row, effects)

    forecast = Prediction(point_id=point["point_id"], base_month=base_month,
                          target_month=(row["target_month"]).to_timestamp().date(),
                          # rounded like the pipeline (numpy rounding), so live and saved are identical
                          ndvi_pred=float(np.round(ndvi_pred, 4)), ndvi_normal=float(np.round(row["ndvi_normal_next"], 4)),
                          z_score=float(np.round(z, 3)), level=level, top_drivers=reasons,
                          ndvi_actual=None, level_actual=None, out_of_sample=True,
                          model_version=models.version)

    # kNN: the 5 most similar past seasons in the same district
    found = knn.query(models.knn_indexes, point["district_code"], pd.DataFrame([row]))[0]
    similar = SimilarSeason(point_id=point["point_id"], target_month=forecast.target_month,
                            neighbours=found["neighbours"], stressed_count=found["stressed_count"],
                            watch_or_stress_count=found["watch_or_stress_count"])
    return forecast, similar
