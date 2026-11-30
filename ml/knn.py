"""
Step 5: Model 2 - k-Nearest Neighbours "similar past seasons".

For a (point p, month t) we look for the 5 past situations in the SAME district
whose conditions (rain, temperature and greenness anomalies, time of year) were
the most similar, and report what happened to them the month after.

- One index per district, built from history rows that have a known target.
- Features are standardised (StandardScaler). The scaler is fitted on the
  training years only.
- Honesty rules when querying month t:
    * rows from the same calendar year as t are excluded (as required), and
    * only neighbours whose outcome month (t'+1) is at or before t are allowed,
      i.e. outcomes that were already known at the end of month t, and
    * at most one neighbour per past month (see KNN_ONE_PER_MONTH in config).
"""
import json
import logging

import joblib
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from ml import config as C
from ml.features import load_features

log = logging.getLogger("ml.knn")


def knn_weights() -> np.ndarray:
    """How much each kNN feature counts in the distance (after standardising); 1 = equal."""
    return np.array([C.KNN_WEIGHTS.get(f, 1.0) for f in C.KNN_FEATURES])


def actual_levels(df: pd.DataFrame) -> pd.Series:
    z = (df[C.TARGET] - df["ndvi_normal_next"]) / df["ndvi_std_next"]
    return z.map(C.level_from_z)


def build_indexes(feat: pd.DataFrame) -> dict:
    """Return {district: {"scaler", "nn", "rows"}} built from rows with a target."""
    hist = feat[~feat["is_live"] & feat[C.TARGET].notna()].copy()
    hist = hist.dropna(subset=C.KNN_FEATURES)
    hist["next_level"] = actual_levels(hist)
    indexes = {}
    for district, rows in hist.groupby("district_code", observed=True):
        rows = rows.reset_index(drop=True)
        scaler = StandardScaler().fit(rows.loc[rows.split == "train", C.KNN_FEATURES])
        nn = NearestNeighbors(n_neighbors=C.KNN_K).fit(scaler.transform(rows[C.KNN_FEATURES]) * knn_weights())
        meta = rows[["point_id", "month", "target_month", "rain_3m_anomaly",
                     "temp_anomaly", "next_level"]].copy()
        indexes[str(district)] = {"scaler": scaler, "nn": nn, "rows": meta}
    return indexes


def query(indexes: dict, district: str, queries: pd.DataFrame, k: int = C.KNN_K) -> list[dict]:
    """Find k similar past seasons for each row of `queries` (same district).
    Returns a list of dicts (one per query row)."""
    idx = indexes[str(district)]
    rows, nn = idx["rows"], idx["nn"]
    Xq = idx["scaler"].transform(queries[C.KNN_FEATURES]) * knn_weights()
    n_total = len(rows)
    years = rows["month"].dt.year.to_numpy()
    target_m = rows["target_month"].to_numpy()

    results = []
    n_try = min(n_total, 400)
    dist, ind = nn.kneighbors(Xq, n_neighbors=n_try)
    for qi, (_, q) in enumerate(queries.iterrows()):
        d, i = dist[qi], ind[qi]
        ok = (years[i] != q["month"].year) & (target_m[i] <= q["month"])
        enough = len(set(rows["month"].to_numpy()[i[ok]])) >= k if C.KNN_ONE_PER_MONTH else ok.sum() >= k
        if not enough and n_try < n_total:          # rare: look through the whole index
            d, i = nn.kneighbors(Xq[qi:qi + 1], n_neighbors=n_total)
            d, i = d[0], i[0]
            ok = (years[i] != q["month"].year) & (target_m[i] <= q["month"])
        d, i = d[ok], i[ok]
        if C.KNN_ONE_PER_MONTH:                         # keep the closest row of each past month
            _, first = np.unique(rows["month"].to_numpy()[i].astype(str), return_index=True)
            keep = np.sort(first)
            d, i = d[keep], i[keep]
        d, i = d[:k], i[:k]
        neigh = []
        for dd, ii in zip(d, i):
            r = rows.iloc[ii]
            neigh.append({"point_id": r.point_id, "month": str(r.month),
                          "rain_3m_anomaly": round(float(r.rain_3m_anomaly), 3),
                          "temp_anomaly": round(float(r.temp_anomaly), 2),
                          "next_level": r.next_level, "distance": round(float(dd), 3)})
        levels = [n["next_level"] for n in neigh]
        results.append({"neighbours": neigh,
                        "stressed_count": levels.count("stress"),
                        "watch_or_stress_count": levels.count("stress") + levels.count("watch")})
    return results


def similar_for(indexes: dict, df: pd.DataFrame) -> pd.DataFrame:
    """Run `query` for every row of df, district by district. Returns a DataFrame."""
    out = []
    df = df.dropna(subset=C.KNN_FEATURES)
    for district, q in df.groupby("district_code", observed=True):
        res = query(indexes, district, q)
        out.append(pd.DataFrame({
            "point_id": q["point_id"].to_numpy(), "month": q["month"].to_numpy(),
            "target_month": q["target_month"].to_numpy(),
            "neighbours": [json.dumps(r["neighbours"]) for r in res],
            "stressed_count": [r["stressed_count"] for r in res],
            "watch_or_stress_count": [r["watch_or_stress_count"] for r in res]}))
    return pd.concat(out, ignore_index=True)


def run() -> pd.DataFrame:
    feat = load_features()
    indexes = build_indexes(feat)
    sizes = {d: len(v["rows"]) for d, v in indexes.items()}
    log.info("%d district indexes, rows per index: min %d, max %d", len(indexes),
             min(sizes.values()), max(sizes.values()))
    joblib.dump(indexes, C.KNN_FILE)
    log.info("saved scalers + indexes to %s", C.KNN_FILE.relative_to(C.ROOT))

    # Similar seasons for test years and the live month (used by evaluation and export)
    q = feat[(feat["target_month"].dt.year >= C.TEST_START)]
    sim = similar_for(indexes, q)
    sim.assign(month=sim["month"].astype(str), target_month=sim["target_month"].astype(str)) \
       .to_parquet(C.SIMILAR_FILE, index=False)
    log.info("similar seasons computed for %d rows (target %d onward)", len(sim), C.TEST_START)
    return sim


if __name__ == "__main__":
    C.setup_logging()
    run()
