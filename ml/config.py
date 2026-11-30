"""
All settings for the Farm Alert ML pipeline in one place:
file paths, year split, model settings, stress thresholds and readable labels.
No other module hard-codes a path.
"""
import logging
import os
from datetime import date
from pathlib import Path

# ------------------------------------------------------------------ paths
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
ARTIFACTS = ROOT / "artifacts"
REPORTS = ROOT / "reports"

NDVI_FILE = RAW / "lebanon-ndvi-fulldata-MOD13Q1-061-results.csv"
WEATHER_FILE = RAW / "weather_monthly.csv"
POINTS_METADATA_FILE = RAW / "points_metadata.csv"     # optional (name, governorate, crop)
POINTS_LIST_FILE = RAW / "points_appeears.csv"         # point list used when metadata is missing
CROP_RULES_FILE = RAW / "crop_rules.csv"
DISTRICTS_GEOJSON = Path(os.getenv("DISTRICTS_GEOJSON", RAW / "lbn_admbnda_adm2_cdr_20241113.json"))
FRONTEND_GEOJSON = ROOT / "frontend" / "public" / "lebanon_districts.geojson"

# Property names inside the districts GeoJSON (checked and logged by ml/districts.py)
DISTRICT_NAME_FIELD = "ADM2_EN"
DISTRICT_CODE_FIELD = "ADM2_PCODE"
GOVERNORATE_FIELD = "ADM1_EN"

# Expected sizes, used to validate the raw files on load
EXPECTED_POINTS = 287
EXPECTED_NDVI_ROWS = (130_000, 150_000)
EXPECTED_CROPS = 8

NDVI_MONTHLY_FILE = PROCESSED / "ndvi_monthly.parquet"
POINTS_FILE = PROCESSED / "points.parquet"
MONTHLY_FILE = PROCESSED / "monthly.parquet"
FEATURES_FILE = PROCESSED / "features.parquet"
CLIMATOLOGY_FILE = ARTIFACTS / "climatology.parquet"
MODEL_FILE = ARTIFACTS / "lgbm_model.txt"
KNN_FILE = ARTIFACTS / "knn_indexes.joblib"
METRICS_FILE = ARTIFACTS / "metrics.json"

TRAIN_INFO_FILE = ARTIFACTS / "train_info.json"
PREDICTIONS_FILE = ARTIFACTS / "predictions_all.parquet"
SIMILAR_FILE = ARTIFACTS / "similar_all.parquet"
SHAP_FILE = ARTIFACTS / "shap_values.npy"

MODEL_FAMILY = "lgbm-v2"   # v2 = extra features + learned cut-offs (README section 4)


def new_model_version() -> str:
    """Version string written when a model is trained, e.g. 'lgbm-v2-2026-11-06'."""
    return f"{MODEL_FAMILY}-{date.today().isoformat()}"


SIMILAR_SEASONS_MONTHS = 24      # store similar seasons for the latest 24 target months
FIRST_FORECAST_YEAR = 2021       # forecasts are written from 2021-01 onward

# ------------------------------------------------------------------ raw NDVI columns
NDVI_COL = "MOD13Q1_061__250m_16_days_NDVI"
RELIABILITY_COL = "MOD13Q1_061__250m_16_days_pixel_reliability"
GOOD_RELIABILITY = [0, 1]      # 0 = good, 1 = marginal. 2 = snow/ice, 3 = cloudy are dropped.
NDVI_MIN, NDVI_MAX = -0.2, 1.0
MAX_INTERP_GAP = 2             # fill gaps of at most 2 missing months

# ------------------------------------------------------------------ time split
# A row belongs to the split of its TARGET month (t+1), so no training target
# ever falls inside a validation or test year.
TRAIN_YEARS = (2005, 2020)
VAL_YEARS = (2021, 2022)
TEST_START = 2023

NDVI_STD_FLOOR = 0.02          # avoids dividing by ~0 in the z-score
RAIN_NORMAL_FLOOR = 5.0        # mm, avoids huge % anomalies in dry months

# ------------------------------------------------------------------ model 1: LightGBM
LGBM_FEATURES = ["ndvi_now", "ndvi_prev", "ndvi_last_year", "ndvi_anomaly", "rain_1m",
                 "rain_3m_anomaly", "rain_6m_anomaly", "temp_anomaly", "month_num", "district_code",
                 # version 2 additions (chosen on validation years, see README section 4)
                 "z_now", "ndvi_change", "ndvi_normal_next", "ndvi_std_next", "normal_change"]
TARGET = "ndvi_next"
LGBM_PARAMS = dict(n_estimators=2000, learning_rate=0.03, num_leaves=31,
                   min_child_samples=40, subsample=0.8, subsample_freq=1,
                   colsample_bytree=0.8, random_state=42, verbose=-1)
EARLY_STOPPING_ROUNDS = 100

# Agronomic rules the model must obey (LightGBM "monotonic constraints"):
# more rain - this month, over 3 months or over 6 months - can NEVER lower the forecast.
# Without them the model learned small, illogical patterns from noise (e.g. "more rain
# than normal pushes toward stress"). Chosen on the validation years (README_ML section 4).
MONOTONE_INCREASING = ["rain_1m", "rain_3m_anomaly", "rain_6m_anomaly"]
LGBM_PARAMS["monotone_constraints"] = [1 if c in MONOTONE_INCREASING else 0 for c in LGBM_FEATURES]
LGBM_PARAMS["monotone_constraints_method"] = "advanced"

# ------------------------------------------------------------------ model 2: kNN
KNN_FEATURES = ["rain_3m_anomaly", "rain_6m_anomaly", "temp_anomaly", "ndvi_anomaly", "z_now",
                "month_sin", "month_cos"]
KNN_K = 5
# Greenness counts double in the distance: it is the strongest signal, and with equal weights the
# unusual rain of 2026 pulled kNN to unrelated seasons. Validation AUC of "stressed similar seasons"
# for real stress next month: 0.682 (equal weights) -> 0.729 (README_ML section 4).
KNN_WEIGHTS: dict[str, float] = {"ndvi_anomaly": 2.0, "z_now": 2.0}
# Points close together share the same weather, so without this the 5 neighbours
# are often the SAME past month at 5 nearby points. We keep at most one
# neighbour per past month, so the 5 neighbours are 5 different seasons.
KNN_ONE_PER_MONTH = True

# ------------------------------------------------------------------ stress level
# z = (ndvi - ndvi_normal) / ndvi_std   for the target month
WATCH_Z = -0.5     # z below this -> at least "watch"
STRESS_Z = -1.0    # z below this -> "stress"
LEVELS = ["normal", "watch", "stress"]

# Cut-offs for the PREDICTED z-score.
# The forecast is cautious: its z-scores are squeezed (about half the real spread),
# so with -0.5 / -1.0 it rarely says "stress". We therefore learn separate cut-offs
# for the predicted z from the TRAINING years only (out-of-fold predictions, 4
# blocks of 4 years), picking the pair that maximises macro F1 over the 3 levels.
# The TRUE level of actual NDVI always uses WATCH_Z / STRESS_Z above.
CUTOFF_CV_BLOCKS = [(2005, 2008), (2009, 2012), (2013, 2016), (2017, 2020)]
CUTOFF_FILE = ARTIFACTS / "level_cutoffs.json"

# District level from the share of its points in each level (in %)
DISTRICT_STRESS_PCT = 40
DISTRICT_WATCH_PCT = 40


def level_from_z(z, watch_z=WATCH_Z, stress_z=STRESS_Z):
    """Turn a z-score into a stress level. NaN z gives None."""
    if z is None or z != z:          # z != z is True only for NaN
        return None
    if z >= watch_z:
        return "normal"
    if z >= stress_z:
        return "watch"
    return "stress"


def levels_array(z, watch_z=WATCH_Z, stress_z=STRESS_Z) -> list:
    """level_from_z for a whole column."""
    return [level_from_z(v, watch_z, stress_z) for v in z]


# Features that describe WHERE / WHEN (the usual seasonal level), not the current
# conditions. They stay in the model, but they are not shown as "top drivers",
# because "this place is usually green in October" does not explain stress.
CONTEXT_FEATURES = ["ndvi_normal_next", "ndvi_std_next", "normal_change", "month_num", "district_code"]

# ------------------------------------------------------------------ reasons shown to people
# Several model features describe the same fact (e.g. greenness now, greenness vs.
# normal, and the same in normal variations). For explanations they are grouped
# into one "reason", whose push is the SUM of their SHAP values (SHAP is additive).
REASON_GROUPS = {
    "greenness_now": ["ndvi_now", "ndvi_anomaly", "z_now", "ndvi_change"],
    "rain_month": ["rain_1m"],
    "rain_3m": ["rain_3m_anomaly"],
    "rain_6m": ["rain_6m_anomaly"],
    "temperature": ["temp_anomaly"],
}
REASON_LABELS = {
    "greenness_now": "Greenness this month",
    "rain_month": "Rain this month",
    "rain_3m": "Rain over the last 3 months",
    "rain_6m": "Rain over the last 6 months",
    "temperature": "Temperature this month",
}
N_STRESS_REASONS = 2    # "Why" always shows the 2 strongest pushes toward stress ...
N_NORMAL_REASONS = 1    # ... and the strongest push toward normal

# ------------------------------------------------------------------ readable labels
FEATURE_LABELS = {
    "ndvi_now": "Greenness (NDVI) this month",
    "ndvi_prev": "Greenness (NDVI) last month",
    "ndvi_last_year": "Greenness (NDVI) same month last year",
    "ndvi_anomaly": "Greenness this month vs. normal",
    "rain_1m": "Rain this month (mm)",
    "rain_3m_anomaly": "Rain over the last 3 months vs. normal",
    "rain_6m_anomaly": "Rain over the last 6 months vs. normal",
    "temp_anomaly": "Temperature this month vs. normal (°C)",
    "month_num": "Time of year (month)",
    "district_code": "District",
    "z_now": "Greenness this month vs. normal (in normal variations)",
    "ndvi_change": "Change in greenness since last month",
    "ndvi_normal_next": "Normal greenness for next month",
    "ndvi_std_next": "Normal year-to-year variation for next month",
    "normal_change": "Usual seasonal change into next month",
}


# ------------------------------------------------------------------ logging
def setup_logging(level: int = logging.INFO) -> None:
    """One simple log format for the whole pipeline."""
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")
