"""Copy the forecasts into the frontend, so the website also works without the back end.

Run it with the back end running (after each monthly update of the model):
    python -m backend.export_frontend_data

It asks our own API for every answer the website needs and saves them as JSON files in
frontend/public/data/. When the website can't reach the server, it reads these files instead.
"""
import json
import os
import shutil
import urllib.request
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "public" / "data"
API = os.getenv("EXPORT_API", "http://localhost:5000/api")


def get(path: str):
    with urllib.request.urlopen(API + path, timeout=60) as r:
        return json.loads(r.read())


def save(rel: str, data) -> None:
    f = OUT / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def crop_rules() -> dict:
    """The crop rules exactly as the back end uses them (from the database)."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM crop_rules ORDER BY crop")).mappings().all()
    return {r["crop"]: dict(r) for r in rows}


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    meta = get("/meta")
    save("meta.json", meta)

    # the national map, one file per month
    for month in meta["available_months"]:
        save(f"map/{month}.json", get(f"/map?month={month}"))

    # every district page
    codes = [d["code"] for d in get("/map")["districts"] if d["n_points"] > 0]
    for code in codes:
        save(f"districts/{code}.json", get(f"/districts/{code}"))

    # every monitored point: its chart (points/P253.json), plus what the farm check needs (check.json)
    points = []
    district_of = {}
    for code in codes:
        d = get(f"/districts/{code}")
        for p in d["points"]:
            district_of[p["point_id"]] = (code, d["name"])
    for point_id in sorted(district_of):
        en = get(f"/points/{point_id}")
        ar = get(f"/points/{point_id}?lang=ar")
        save(f"points/{point_id}.json", en)
        fc, sim = en["forecast"], en["similar_seasons"] or {}
        points.append({
            "point_id": point_id,
            "name": en["point"]["name"],
            "district": en["point"]["district"],
            "district_code": en["point"]["district_code"],
            "lat": en["point"]["lat"],
            "lon": en["point"]["lon"],
            "forecast": {"target_month": fc["target_month"], "level": fc["level"], "z_score": fc["z_score"],
                         "ndvi_pred": fc["ndvi_pred"], "ndvi_normal": fc["ndvi_normal"],
                         "drivers": {"en": fc["top_drivers"], "ar": ar["forecast"]["top_drivers"]}},
            "similar": {"stressed": sim.get("stressed_count", 0),
                        "watch_or_stress": sim.get("watch_or_stress_count", 0),
                        "items": sim.get("neighbours") or []},
        })
    save("check.json", {"model_version": meta["model_version"], "points": points, "crop_rules": crop_rules()})

    size = sum(f.stat().st_size for f in OUT.rglob("*.json")) / 1e6
    print(f"saved {len(meta['available_months'])} months, {len(codes)} districts, {len(points)} points "
          f"to {OUT.relative_to(ROOT)} ({size:.1f} MB)")


if __name__ == "__main__":
    main()
