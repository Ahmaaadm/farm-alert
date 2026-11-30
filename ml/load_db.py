"""
Write everything to PostgreSQL.

1. Run db/schema.sql (creates missing tables).
2. Empty and reload every table EXCEPT recommendations (the AI answer cache).
   Districts and points are upserted, because cached recommendations point to them.
3. Delete cached recommendations made with an older model version.

Connection: DATABASE_URL from the environment or the .env file.
"""
import json
import logging
import os

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Connection, Engine

from ml import config as C
from ml.districts import districts_gdf, load_points_table
from ml.export import build_all
from ml.features import add_rolling_rain, rain_anomaly
from ml.load_raw import load_crop_rules

log = logging.getLogger("ml.load_db")
SCHEMA_FILE = C.ROOT / "db" / "schema.sql"


def get_engine() -> Engine:
    load_dotenv(C.ROOT / ".env")
    url = os.getenv("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set (copy .env.example to .env)")
    return create_engine(url)


def apply_schema(conn: Connection) -> None:
    for stmt in SCHEMA_FILE.read_text().split(";"):
        body = "\n".join(l for l in stmt.splitlines() if not l.strip().startswith("--")).strip()
        if body:
            conn.execute(text(body))


def month_to_date(s: pd.Series) -> pd.Series:
    """'YYYY-MM' -> first day of that month (a date)."""
    return pd.PeriodIndex(s.astype(str), freq="M").to_timestamp().date


def monthly_table() -> pd.DataFrame:
    """monthly_data rows: NDVI + weather + normals and anomalies."""
    m = pd.read_parquet(C.MONTHLY_FILE)
    m["month"] = pd.PeriodIndex(m["month"], freq="M")
    m = add_rolling_rain(m)
    m["cal_month"] = m["month"].dt.month
    clim = pd.read_parquet(C.CLIMATOLOGY_FILE)
    m = m.merge(clim[["point_id", "cal_month", "ndvi_normal", "rain3_normal", "temp_normal", "rain_normal"]],
                on=["point_id", "cal_month"], how="left")
    m["rain_3m_anomaly"] = rain_anomaly(m["rain_3m"], m["rain3_normal"])
    m["temp_anomaly"] = m["temp_c"] - m["temp_normal"]
    m["month"] = m["month"].dt.to_timestamp().dt.date
    return m[["point_id", "month", "ndvi", "ndvi_interpolated", "rain_mm", "temp_c", "ndvi_normal",
              "rain_3m_anomaly", "temp_anomaly", "rain_normal"]]


def upsert(conn: Connection, table: str, df: pd.DataFrame, key: str) -> None:
    cols = list(df.columns)
    sets = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols if c != key)
    sql = text(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)}) "
               f"ON CONFLICT ({key}) DO UPDATE SET {sets}")
    conn.execute(sql, df.astype(object).where(df.notna(), None).to_dict("records"))


def insert(conn: Connection, table: str, df: pd.DataFrame, json_cols: tuple = ()) -> None:
    dtype = {c: JSONB for c in json_cols}
    df.to_sql(table, conn, if_exists="append", index=False, method="multi", chunksize=2000, dtype=dtype)
    log.info("%-17s %7d rows", table, len(df))


def run() -> None:
    pred, sim, summ = build_all()
    info = json.loads(C.TRAIN_INFO_FILE.read_text())
    metrics = json.loads(C.METRICS_FILE.read_text())
    version = info["model_version"]

    gdf = districts_gdf()
    districts = pd.DataFrame({"code": gdf["district_code"], "name_en": gdf["district_name"],
                              "governorate": gdf.get("district_governorate")})
    pts = load_points_table()
    points = pts[["point_id", "name", "district_code", "lat", "lon", "assumed_main_crop"]]

    pred_db = pred.drop(columns=["district_code", "is_live", "rain_3m_anomaly"]).copy()
    pred_db["top_drivers"] = pred_db["top_drivers"].map(json.loads)
    for c in ["base_month", "target_month"]:
        pred_db[c] = month_to_date(pred_db[c])
    sim_db = sim.copy()
    sim_db["neighbours"] = sim_db["neighbours"].map(json.loads)
    sim_db["target_month"] = month_to_date(sim_db["target_month"])
    summ_db = summ.copy()
    summ_db["target_month"] = month_to_date(summ_db["target_month"])

    engine = get_engine()
    with engine.begin() as conn:                      # one transaction: all or nothing
        apply_schema(conn)
        conn.execute(text("TRUNCATE monthly_data, predictions, similar_seasons, district_summary, "
                          "crop_rules, model_metrics"))
        upsert(conn, "districts", districts, "code")
        upsert(conn, "points", points, "point_id")
        log.info("districts %d, points %d (upserted)", len(districts), len(points))
        insert(conn, "monthly_data", monthly_table())
        insert(conn, "predictions", pred_db, json_cols=("top_drivers",))
        insert(conn, "similar_seasons", sim_db, json_cols=("neighbours",))
        insert(conn, "district_summary", summ_db)
        insert(conn, "crop_rules", load_crop_rules())
        insert(conn, "model_metrics", pd.DataFrame([{"model_version": version, "trained_at": pd.Timestamp(info["trained_at"]),
                                                     "metrics": metrics}]), json_cols=("metrics",))
        gone = conn.execute(text("DELETE FROM recommendations WHERE cache_key NOT LIKE :v"),
                            {"v": f"%|{version}"}).rowcount
        log.info("deleted %d cached recommendations from older model versions", gone)
    log.info("database loaded (model %s)", version)


if __name__ == "__main__":
    C.setup_logging()
    run()
