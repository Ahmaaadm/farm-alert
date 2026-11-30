"""
Step 6: evaluate on the TEST years only (target month in 2023 or later).

- MAE and R² for LightGBM vs. two baselines (persistence, climatology)
- Confusion matrix of stress levels, precision / recall / F1 for "stress", accuracy
- Early-warning check
- kNN reliability (stressed_count 0..5 -> observed % of stress)
- MAE per district and per year
Saves artifacts/metrics.json and PNG charts in reports/.
"""
import json
import logging

import matplotlib
matplotlib.use("Agg")                      # draw to files, no window
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, confusion_matrix, mean_absolute_error,
                             precision_recall_fscore_support, r2_score)

from ml import config as C
from ml.districts import load_points_table

log = logging.getLogger("ml.evaluate")

# Chart colours (fixed order, colour-blind-checked defaults)
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({"axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
                     "axes.axisbelow": True, "font.size": 10, "figure.dpi": 130})


def load_predictions():
    p = pd.read_parquet(C.PREDICTIONS_FILE)
    p["month"] = pd.PeriodIndex(p["month"], freq="M")
    p["target_month"] = pd.PeriodIndex(p["target_month"], freq="M")
    return p


def regression_table(test):
    """MAE / R² for the model and the two baselines."""
    preds = {"LightGBM": test["ndvi_pred"],
             "Persistence (next = now)": test["ndvi_now"],
             "Climatology (next = normal)": test["ndvi_normal_next"]}
    y = test[C.TARGET]
    return {name: {"MAE": float(mean_absolute_error(y, p)), "R2": float(r2_score(y, p))}
            for name, p in preds.items()}


def level_scores(actual, predicted):
    cm = confusion_matrix(actual, predicted, labels=C.LEVELS)
    p, r, f, _ = precision_recall_fscore_support(actual, predicted, labels=["stress"],
                                                 zero_division=0)
    # "At risk" = watch or stress, the question an early-warning system answers first.
    a_risk = pd.Series(actual).isin(["watch", "stress"]).to_numpy()
    p_risk = pd.Series(predicted).isin(["watch", "stress"]).to_numpy()
    rp, rr, rf, _ = precision_recall_fscore_support(a_risk, p_risk, average="binary", zero_division=0)
    stress_rows = cm[2].sum()
    return {"accuracy": float(accuracy_score(actual, predicted)),
            "stress_precision": float(p[0]), "stress_recall": float(r[0]), "stress_f1": float(f[0]),
            "risk_precision": float(rp), "risk_recall": float(rr), "risk_f1": float(rf),
            # the worst error: a real stress month forecast as "normal"
            "stress_missed_as_normal": float(cm[2, 0] / stress_rows) if stress_rows else None,
            "confusion_matrix": {"labels_rows_actual_cols_predicted": C.LEVELS,
                                 "matrix": cm.tolist()}}


def levels_for(test, col):
    z = (test[col] - test["ndvi_normal_next"]) / test["ndvi_std_next"]
    return z.map(C.level_from_z)


# ------------------------------------------------------------------ charts
def chart_scatter(test, path):
    fig, ax = plt.subplots(figsize=(5.2, 5))
    ax.scatter(test[C.TARGET], test["ndvi_pred"], s=4, alpha=0.25, color=BLUE, linewidths=0)
    lo, hi = 0, max(test[C.TARGET].max(), test["ndvi_pred"].max()) + 0.02
    ax.plot([lo, hi], [lo, hi], color=INK2, lw=1, ls="--")
    ax.text(hi * 0.97, hi * 0.92, "perfect forecast", color=INK2, ha="right", fontsize=9)
    ax.set(xlim=(lo, hi), ylim=(lo, hi), xlabel="Actual NDVI (month t+1)",
           ylabel="Predicted NDVI", title="LightGBM: predicted vs. actual NDVI (test years)")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def chart_mae(table, path):
    names = list(table)
    vals = [table[n]["MAE"] for n in names]
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    bars = ax.barh(names[::-1], vals[::-1], color=[AQUA, ORANGE, BLUE], height=0.55)
    for b, v in zip(bars, vals[::-1]):
        ax.text(v + max(vals) * 0.01, b.get_y() + b.get_height() / 2, f"{v:.4f}",
                va="center", color=INK, fontsize=9)
    ax.set(xlabel="Mean absolute error in NDVI (lower is better)",
           title="Forecast error on test years: model vs. baselines")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(vals) * 1.18)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def chart_confusion(cm, path):
    cm = np.array(cm)
    share = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(5, 4.3))
    ax.imshow(share, cmap="Blues", vmin=0, vmax=1)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{cm[i, j]}\n({share[i, j]:.0%})", ha="center", va="center",
                    color="white" if share[i, j] > 0.55 else INK, fontsize=9)
    ax.set_xticks(range(3), C.LEVELS); ax.set_yticks(range(3), C.LEVELS)
    ax.set(xlabel="Predicted level", ylabel="Actual level",
           title="Stress levels on test years\n(count and % of each actual level)")
    ax.grid(False)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def chart_shap(importance, path):
    s = pd.Series(importance).sort_values()
    labels = [C.FEATURE_LABELS.get(k, k) for k in s.index]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    colors = [INK2 if k in C.CONTEXT_FEATURES else BLUE for k in s.index]
    ax.barh(labels, s.values, color=colors, height=0.6)
    ax.text(0.98, 0.04, "blue = current conditions\ngrey = place / season context",
            transform=ax.transAxes, ha="right", va="bottom", color=INK2, fontsize=9)
    ax.set(xlabel="Mean |SHAP| (average effect on predicted NDVI)",
           title="What drives the forecast (test years)")
    ax.grid(axis="y", visible=False)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def chart_series(preds, point_ids, path):
    fig, axes = plt.subplots(len(point_ids), 1, figsize=(9, 2.6 * len(point_ids)), sharex=True)
    for ax, pid in zip(np.atleast_1d(axes), point_ids):
        d = preds[preds.point_id == pid].sort_values("target_month")
        x = d["target_month"].dt.to_timestamp()
        ax.plot(x, d["ndvi_normal_next"], color=INK2, lw=1, ls=":", label="Normal (2005–2020)")
        ax.plot(x, d[C.TARGET], color=INK, lw=2, label="Actual")
        ax.plot(x, d["ndvi_pred"], color=BLUE, lw=2, label="LightGBM forecast")
        stress = d["level"] == "stress"
        ax.scatter(x[stress], d["ndvi_pred"][stress], s=40, color=ORANGE, zorder=3,
                   edgecolor="white", linewidth=1.5, label="Forecast = stress")
        test_start = pd.Timestamp(f"{C.TEST_START}-01-01")
        ax.axvline(test_start, color=INK2, lw=0.8)
        ax.set_title(f"{pid} ({d['district_name'].iloc[0]})", loc="left", fontsize=10)
        ax.set_ylabel("NDVI")
    axes[0].text(pd.Timestamp(f"{C.TEST_START}-02-01"), axes[0].get_ylim()[1], "test years →",
                 va="top", color=INK2, fontsize=9)
    axes[0].legend(ncol=4, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.15), frameon=False)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def run():
    preds = load_predictions()
    test = preds[(preds.split == "test") & preds[C.TARGET].notna()].copy()
    names = load_points_table()[["point_id", "district_name"]]
    preds = preds.merge(names, on="point_id", how="left")
    test = test.merge(names, on="point_id", how="left")
    log.info("test rows: %d (target months %s to %s)", len(test), test.target_month.min(),
             test.target_month.max())
    info = json.loads(C.TRAIN_INFO_FILE.read_text())
    metrics = {"model_version": info["model_version"], "trained_at": info["trained_at"],
               "features": C.LGBM_FEATURES,
               "split_years": {"train": list(C.TRAIN_YEARS), "validation": list(C.VAL_YEARS),
                               "test": [C.TEST_START, int(test.target_month.max().year)]},
               "level_rule": {"actual": {"watch_z": C.WATCH_Z, "stress_z": C.STRESS_Z},
                              "forecast_learned": {k: info["level_cutoffs"][k] for k in ["watch_z", "stress_z"]}},
               "test_rows": len(test),
               "test_period": [str(test.target_month.min()), str(test.target_month.max())],
               "train_info": info}

    # 1. Regression
    metrics["regression"] = regression_table(test)

    # 2. Stress levels: model, plus the same rule applied to the baselines for comparison
    metrics["levels"] = {"LightGBM": level_scores(test.level_actual, test.level)}
    for name, col in [("Persistence", "ndvi_now"), ("Climatology", "ndvi_normal_next")]:
        metrics["levels"][name] = level_scores(test.level_actual, levels_for(test, col))
    metrics["actual_level_share"] = test.level_actual.value_counts(normalize=True).round(4).to_dict()

    # 3. Early warning: actual stress in month M -> did the forecast issued at the
    #    end of month M-1 (one month earlier) already say watch or stress?
    st = test[test.level_actual == "stress"]
    metrics["early_warning"] = metrics["lead_time_backtest"] = {
        "definition": "Of target months with actual level = stress, % where the forecast made "
                      "one month earlier (at the end of month t) said watch or stress",
        "n_stress_months": len(st),
        "pct_warned_watch_or_stress": float((st.level.isin(["watch", "stress"])).mean() * 100),
        "pct_warned_stress": float((st.level == "stress").mean() * 100)}

    # 4. kNN reliability
    sim = pd.read_parquet(C.SIMILAR_FILE)
    sim["month"] = pd.PeriodIndex(sim["month"], freq="M")
    tk = test.merge(sim[["point_id", "month", "stressed_count", "watch_or_stress_count"]],
                    on=["point_id", "month"], how="inner")
    rel = (tk.groupby("stressed_count")
             .apply(lambda g: pd.Series({"n": len(g),
                                         "pct_stress_next_month": (g.level_actual == "stress").mean() * 100}),
                    include_groups=False)
             .reindex(range(C.KNN_K + 1)))
    metrics["knn_reliability"] = {
        "overall_pct_stress": float((tk.level_actual == "stress").mean() * 100),
        "by_stressed_count": {int(k): {"n": None if pd.isna(v.n) else int(v.n),
                                       "pct_stress_next_month": None if pd.isna(v.pct_stress_next_month)
                                       else round(float(v.pct_stress_next_month), 1)}
                              for k, v in rel.iterrows()}}

    # 5. By district and by year
    err = test.assign(e_model=(test.ndvi_pred - test[C.TARGET]).abs(),
                      e_persist=(test.ndvi_now - test[C.TARGET]).abs(),
                      e_clim=(test.ndvi_normal_next - test[C.TARGET]).abs())
    by_d = err.groupby(["district_code", "district_name"], observed=True)[["e_model", "e_persist", "e_clim"]].mean()
    by_d.columns = ["MAE_LightGBM", "MAE_persistence", "MAE_climatology"]
    by_d = by_d.sort_values("MAE_LightGBM", ascending=False).round(4).reset_index()
    metrics["by_district"] = {r.district_code: {"name": r.district_name, "MAE_LightGBM": r.MAE_LightGBM,
                                                "MAE_persistence": r.MAE_persistence,
                                                "MAE_climatology": r.MAE_climatology}
                              for r in by_d.itertuples()}
    by_y = err.groupby(err.target_month.dt.year)[["e_model", "e_persist", "e_clim"]].mean()
    by_y.columns = ["MAE_LightGBM", "MAE_persistence", "MAE_climatology"]
    metrics["by_year"] = {int(k): v for k, v in by_y.round(4).to_dict("index").items()}

    # 6. SHAP importance on test rows
    sv = np.load(C.SHAP_FILE)
    test_mask = ((preds.split == "test") & preds[C.TARGET].notna()).to_numpy()
    imp = dict(zip(C.LGBM_FEATURES, np.abs(sv[test_mask]).mean(axis=0).round(5).tolist()))
    metrics["shap_mean_abs"] = dict(sorted(imp.items(), key=lambda kv: -kv[1]))
    metrics["feature_importance"] = [{"feature": k, "label": C.FEATURE_LABELS.get(k, k), "mean_abs_shap": v,
                                      "context": k in C.CONTEXT_FEATURES}
                                     for k, v in metrics["shap_mean_abs"].items()]

    C.METRICS_FILE.write_text(json.dumps(metrics, indent=2))
    log.info("saved %s", C.METRICS_FILE.relative_to(C.ROOT))

    # Charts
    C.REPORTS.mkdir(exist_ok=True)
    chart_scatter(test, C.REPORTS / "pred_vs_actual.png")
    chart_mae(metrics["regression"], C.REPORTS / "mae_bars.png")
    chart_confusion(metrics["levels"]["LightGBM"]["confusion_matrix"]["matrix"],
                    C.REPORTS / "confusion_matrix.png")
    chart_shap(imp, C.REPORTS / "shap_importance.png")
    hist = preds[preds[C.TARGET].notna()]
    chart_series(hist, ["P001", "P076", "P229"], C.REPORTS / "example_series.png")
    log.info("charts saved in %s/", C.REPORTS.relative_to(C.ROOT))
    return metrics


def print_summary(m: dict) -> None:
    """Log the key test-year numbers."""
    lines = ["Regression (test years)"]
    for k, v in m["regression"].items():
        lines.append(f"  {k:<30} MAE {v['MAE']:.4f}   R2 {v['R2']:.3f}")
    lines.append("Stress levels (test years)")
    for k, v in m["levels"].items():
        lines.append(f"  {k:<12} acc {v['accuracy']:.3f}  stress P {v['stress_precision']:.3f} "
                     f"R {v['stress_recall']:.3f} F1 {v['stress_f1']:.3f}")
    ew = m["early_warning"]
    lines.append(f"Early warning: {ew['pct_warned_watch_or_stress']:.1f}% of {ew['n_stress_months']} "
                 f"stress months flagged watch/stress one month ahead")
    lines.append("kNN reliability: " + ", ".join(
        f"{k}->{v['pct_stress_next_month']}%" for k, v in m["knn_reliability"]["by_stressed_count"].items()))
    log.info("\n".join(lines))


if __name__ == "__main__":
    C.setup_logging()
    print_summary(run())
