"""
Predictions, z-scores, stress levels and SHAP drivers, from the saved model.

For every row whose target month is 2021-01 or later (validation, test and the
live month):
    ndvi_pred  = LightGBM forecast of NDVI at t+1
    z_score    = (ndvi_pred - ndvi_normal[t+1]) / ndvi_std[t+1]
    level      = from z_score with the LEARNED cut-offs (artifacts/level_cutoffs.json)
    level_actual = from the ACTUAL NDVI with the fixed rule (-0.5 / -1.0)
    top_drivers  = 2 reasons toward stress + 1 toward normal, each with its normal value;
                   a reason's effect = forecast now - forecast if that factor were normal
Saves artifacts/predictions_all.parquet and artifacts/shap_values.npy.
"""
import json
import logging

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap

from ml import config as C
from ml.features import load_features

log = logging.getLogger("ml.predict")


def load_model() -> lgb.Booster:
    return lgb.Booster(model_file=str(C.MODEL_FILE))


def load_cutoffs() -> dict:
    return json.loads(C.CUTOFF_FILE.read_text())


def add_levels(df: pd.DataFrame, cuts: dict, pred_col: str = "ndvi_pred") -> pd.DataFrame:
    """z-score and level for the prediction (learned cut-offs) and for the
    actual NDVI (fixed rule)."""
    df["z_score"] = (df[pred_col] - df["ndvi_normal_next"]) / df["ndvi_std_next"]
    df["level"] = C.levels_array(df["z_score"], cuts["watch_z"], cuts["stress_z"])
    df["z_actual"] = (df[C.TARGET] - df["ndvi_normal_next"]) / df["ndvi_std_next"]
    df["level_actual"] = C.levels_array(df["z_actual"])
    return df


def select_reasons(push: dict[str, float]) -> list[str]:
    """The 2 strongest pushes toward stress (negative) and the strongest push toward
    normal (positive). If one side has too few, the other side fills the slots."""
    neg = sorted((k for k, v in push.items() if v < 0), key=lambda k: push[k])
    pos = sorted((k for k, v in push.items() if v > 0), key=lambda k: -push[k])
    chosen = neg[:C.N_STRESS_REASONS] + pos[:C.N_NORMAL_REASONS]
    want = C.N_STRESS_REASONS + C.N_NORMAL_REASONS
    rest = neg[C.N_STRESS_REASONS:] + pos[C.N_NORMAL_REASONS:]
    rest.sort(key=lambda k: -abs(push[k]))
    chosen += rest[: max(0, want - len(chosen))]
    # stress reasons first, then normal ones, each by strength
    return sorted(chosen, key=lambda k: (push[k] > 0, -abs(push[k])))


def what_if_normal(X: pd.DataFrame, full: pd.DataFrame, group: str) -> pd.DataFrame:
    """A copy of the model inputs where one reason is set to its NORMAL value for that place
    and month (e.g. this month's rain = the usual rain of this month here)."""
    X = X.copy()
    if group == "greenness_now":
        normal = full["ndvi_now"] - full["ndvi_anomaly"]
        X["ndvi_now"], X["ndvi_anomaly"], X["z_now"] = normal, 0.0, 0.0
        X["ndvi_change"] = normal - X["ndvi_prev"]
    elif group == "rain_month":
        X["rain_1m"] = full["rain_normal"]
    elif group == "rain_3m":
        X["rain_3m_anomaly"] = 0.0
    elif group == "rain_6m":
        X["rain_6m_anomaly"] = 0.0
    elif group == "temperature":
        X["temp_anomaly"] = 0.0
    return X


def reason_effects(model: lgb.Booster, X: pd.DataFrame, full: pd.DataFrame) -> pd.DataFrame:
    """Effect of each reason = forecast now - forecast if that reason were normal ("what if normal?").
    > 0: this factor (compared with normal) raises next month's greenness -> pushes toward normal.
    < 0: it lowers it -> pushes toward stress. Because more rain can never lower the forecast
    (monotonic rules), rain above normal can never be shown as pushing toward stress."""
    base = model.predict(X)
    return pd.DataFrame({g: base - model.predict(what_if_normal(X, full, g)) for g in C.REASON_GROUPS}, index=X.index)


def reason_facts(row: pd.Series) -> dict[str, dict]:
    """For each reason: its value, its normal for this place and month, unit and month."""
    m = int(row["month_num"])
    floor = C.RAIN_NORMAL_FLOOR
    rain3 = row["rain_3m_anomaly"] * max(row["rain3_normal"], floor) + row["rain3_normal"]
    rain6 = row["rain_6m_anomaly"] * max(row["rain6_normal"], floor) + row["rain6_normal"]
    return {
        "greenness_now": dict(value=row["ndvi_now"], normal=row["ndvi_now"] - row["ndvi_anomaly"], unit="ndvi", month=m, span=1),
        "rain_month": dict(value=row["rain_1m"], normal=row["rain_normal"], unit="mm", month=m, span=1),
        "rain_3m": dict(value=rain3, normal=row["rain3_normal"], unit="mm", month=m, span=3),
        "rain_6m": dict(value=rain6, normal=row["rain6_normal"], unit="mm", month=m, span=6),
        "temperature": dict(value=row["temp_anomaly"] + row["temp_normal"], normal=row["temp_normal"], unit="c", month=m, span=1),
    }


def drivers_from_effects(row: pd.Series, effects: pd.Series) -> list[dict]:
    """The reasons shown to people: 2 toward stress + 1 toward normal, with normals."""
    push = {g: float(effects[g]) for g in C.REASON_GROUPS}
    facts = reason_facts(row)
    items = []
    for g in select_reasons(push):
        f = facts[g]
        rnd = 3 if f["unit"] == "ndvi" else 1
        items.append({"feature": g, "label": C.REASON_LABELS[g],
                      "value": None if pd.isna(f["value"]) else round(float(f["value"]), rnd),
                      "normal": None if pd.isna(f["normal"]) else round(float(f["normal"]), rnd),
                      "unit": f["unit"], "month": f["month"], "span": f["span"],
                      "shap": round(push[g], 4), "direction": "positive" if push[g] > 0 else "negative"})
    return items


def add_normals(rows: pd.DataFrame) -> pd.DataFrame:
    """Normals needed to show each reason next to its usual value."""
    clim = pd.read_parquet(C.CLIMATOLOGY_FILE)
    cur = clim[["point_id", "cal_month", "rain_normal", "rain3_normal", "rain6_normal", "temp_normal"]]
    out = rows.assign(cal_month=rows["month_num"].astype(int)).merge(cur, on=["point_id", "cal_month"], how="left")
    out.index = rows.index
    return out


def explain(model: lgb.Booster, X: pd.DataFrame, rows: pd.DataFrame) -> tuple[list[str], np.ndarray, float]:
    """Reasons per row ("what if normal?") as JSON strings, plus SHAP values for the
    feature-importance chart of the evaluation."""
    full = add_normals(rows)
    eff = reason_effects(model, X, full)
    drivers = [json.dumps(drivers_from_effects(full.iloc[i], eff.iloc[i])) for i in range(len(X))]
    explainer = shap.TreeExplainer(model)
    sv = explainer.shap_values(X)
    return drivers, sv, float(np.ravel(explainer.expected_value)[0])


def run() -> pd.DataFrame:
    model, cuts = load_model(), load_cutoffs()
    info = json.loads(C.TRAIN_INFO_FILE.read_text())
    feat = load_features()
    rows = feat[feat["target_month"].dt.year >= C.FIRST_FORECAST_YEAR].copy()
    X = rows[C.LGBM_FEATURES]
    rows["ndvi_pred"] = model.predict(X)
    rows = add_levels(rows, cuts)
    rows["top_drivers"], sv, base = explain(model, X, rows)
    # Data the final model never saw: test years and the live month
    rows["out_of_sample"] = rows["split"].eq("test") | rows["is_live"]
    rows["model_version"] = info["model_version"]

    gap = np.abs(sv.sum(axis=1) + base - rows["ndvi_pred"]).max()
    log.info("SHAP check: max |sum(SHAP)+base - prediction| = %.2e", gap)
    live = rows[rows.is_live]
    log.info("predictions: %d rows from %d-01; live forecast %s for %d points: %s", len(rows),
             C.FIRST_FORECAST_YEAR, live.target_month.iloc[0], len(live),
             pd.Series(live.level).value_counts().to_dict())

    save = rows.assign(month=rows["month"].astype(str), target_month=rows["target_month"].astype(str))
    save.to_parquet(C.PREDICTIONS_FILE, index=False)
    np.save(C.SHAP_FILE, sv)
    return rows


if __name__ == "__main__":
    C.setup_logging()
    run()
