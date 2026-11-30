"""
Step 3 + 4: train the LightGBM forecast, turn predictions into stress levels,
and explain each prediction with SHAP.

1. Fit on training years, early-stop on validation years -> best number of trees.
2. Refit on train + validation with that number of trees (final model).
3. Learn the cut-offs for the PREDICTED z-score from the training years
   (out-of-fold predictions), because the forecast's z-scores are squeezed.
Predictions, levels and SHAP drivers are made in ml/predict.py.
The test years are never used to choose anything.
"""
import json
import logging
import warnings
from datetime import datetime, timezone

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

from ml import config as C
from ml.features import load_features

log = logging.getLogger("ml.train")

# LightGBM 4.7 warns that eval_set will be renamed; the new name does not yet
# accept pandas tables, so we keep eval_set and silence that one warning.
warnings.filterwarnings("ignore", message=".*eval_set.*deprecated.*")


def X_of(df: pd.DataFrame) -> pd.DataFrame:
    """Feature table. 'district' has pandas 'category' type, which LightGBM
    automatically treats as a categorical feature."""
    return df[C.LGBM_FEATURES]


def fit_with_early_stopping(train: pd.DataFrame, val: pd.DataFrame) -> tuple[lgb.LGBMRegressor, int]:
    """Train on train years, stop when the validation MAE stops improving."""
    model = lgb.LGBMRegressor(**C.LGBM_PARAMS)
    model.fit(X_of(train), train[C.TARGET],
              eval_set=[(X_of(val), val[C.TARGET])], eval_metric="l1",
              callbacks=[lgb.early_stopping(C.EARLY_STOPPING_ROUNDS, verbose=False)])
    return model, model.best_iteration_


def fit_final(train_val: pd.DataFrame, n_trees: int) -> lgb.LGBMRegressor:
    """Refit on train + validation with the chosen number of trees."""
    params = {**C.LGBM_PARAMS, "n_estimators": n_trees}
    model = lgb.LGBMRegressor(**params)
    model.fit(X_of(train_val), train_val[C.TARGET])
    return model


def learn_cutoffs(train: pd.DataFrame, n_trees: int) -> dict:
    """Out-of-fold predictions inside the training years: for each block of 4
    years, train on the other training years and predict that block. Then try
    every (watch, stress) cut-off pair on a 0.05 grid and keep the one with the
    best macro F1 (average F1 of normal, watch and stress) against the TRUE levels."""
    years = train["target_month"].dt.year
    z_oof = np.full(len(train), np.nan)
    for a, b in C.CUTOFF_CV_BLOCKS:
        held = ((years >= a) & (years <= b)).to_numpy()
        m = fit_final(train[~held], n_trees)
        p = m.predict(X_of(train[held]))
        z_oof[held] = (p - train.loc[held, "ndvi_normal_next"]) / train.loc[held, "ndvi_std_next"]
    z_true = (train[C.TARGET] - train["ndvi_normal_next"]) / train["ndvi_std_next"]
    y_true = C.levels_array(z_true, C.WATCH_Z, C.STRESS_Z)
    best = (-1.0, C.WATCH_Z, C.STRESS_Z)
    for s in np.round(np.arange(-1.2, -0.19, 0.05), 2):
        for w in np.round(np.arange(s + 0.05, 0.31, 0.05), 2):
            f1 = f1_score(y_true, C.levels_array(z_oof, w, s), average="macro")
            if f1 > best[0]:
                best = (f1, float(w), float(s))
    f1_default = f1_score(y_true, C.levels_array(z_oof, C.WATCH_Z, C.STRESS_Z), average="macro")
    return {"watch_z": best[1], "stress_z": best[2], "oof_macro_f1": float(best[0]),
            "oof_macro_f1_default_cuts": float(f1_default),
            "oof_pred_z_std": float(np.nanstd(z_oof)), "true_z_std": float(np.nanstd(z_true))}


def run() -> dict:
    """Train the final model and the level cut-offs. Writes lgbm_model.txt,
    level_cutoffs.json and train_info.json."""
    feat = load_features()
    hist = feat[~feat["is_live"]]
    train, val = hist[hist.split == "train"], hist[hist.split == "val"]
    log.info("train rows %d, validation rows %d", len(train), len(val))

    m1, best = fit_with_early_stopping(train, val)
    val_mae = float(np.mean(np.abs(m1.predict(X_of(val)) - val[C.TARGET])))
    log.info("early stopping: best number of trees = %d, validation MAE = %.4f", best, val_mae)

    cuts = learn_cutoffs(train, best)
    C.CUTOFF_FILE.write_text(json.dumps(cuts, indent=2))
    log.info("predicted-z spread %.2f vs true %.2f; learned cut-offs: watch if z < %s, stress if z < %s "
             "(training-years macro F1 %.3f vs %.3f with -0.5/-1.0)", cuts["oof_pred_z_std"],
             cuts["true_z_std"], cuts["watch_z"], cuts["stress_z"], cuts["oof_macro_f1"],
             cuts["oof_macro_f1_default_cuts"])

    # Honest check on validation years with the train-only model
    zv = (m1.predict(X_of(val)) - val["ndvi_normal_next"]) / val["ndvi_std_next"]
    zt = (val[C.TARGET] - val["ndvi_normal_next"]) / val["ndvi_std_next"]
    yv = C.levels_array(zt)
    val_levels = {
        "stress_f1_learned_cuts": float(f1_score(yv, C.levels_array(zv, cuts["watch_z"], cuts["stress_z"]),
                                                 labels=["stress"], average="macro")),
        "stress_f1_default_cuts": float(f1_score(yv, C.levels_array(zv), labels=["stress"], average="macro"))}
    log.info("validation stress F1: %.3f with learned cut-offs, %.3f with -0.5/-1.0",
             val_levels["stress_f1_learned_cuts"], val_levels["stress_f1_default_cuts"])

    final = fit_final(pd.concat([train, val]), best)
    final.booster_.save_model(str(C.MODEL_FILE))
    version = C.new_model_version()
    info = {"model_version": version, "trained_at": datetime.now(timezone.utc).isoformat(),
            "features": C.LGBM_FEATURES, "best_n_trees": int(best),
            "val_mae_trainonly_model": val_mae, "level_cutoffs": cuts, "val_levels": val_levels,
            "train_rows": len(train), "val_rows": len(val)}
    C.TRAIN_INFO_FILE.write_text(json.dumps(info, indent=2))
    log.info("final model %s (train+val, %d trees) saved to %s", version, best, C.MODEL_FILE.relative_to(C.ROOT))
    return info


if __name__ == "__main__":
    C.setup_logging()
    run()
