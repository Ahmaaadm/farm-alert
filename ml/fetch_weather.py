"""
Download monthly weather (rain + temperature) from the NASA POWER API
and save it as data/raw/weather_monthly.csv.

How it works:
- NASA POWER weather data sits on a grid of 0.5 deg latitude x 0.625 deg longitude.
  Every point inside the same grid cell gets exactly the same values.
- So we group our points by grid cell and make ONE API call per cell
  (using the coordinates of the first point in that cell), then copy the
  result to every point in that cell.
- Coordinates come from the NDVI file (they are the final, corrected ones).

Run with:  python -m ml.fetch_weather
"""
import calendar
import math
import json
import time
import urllib.request
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
NDVI_FILE = next(RAW.glob("*-MOD13Q1-061-results.csv"))
OUT_FILE = RAW / "weather_monthly.csv"

API = "https://power.larc.nasa.gov/api/temporal/monthly/point"
START, END = 2005, 2026
LAT_STEP, LON_STEP = 0.5, 0.625  # NASA POWER (MERRA-2) grid size


def grid_cell(lat, lon):
    """Return the index of the NASA POWER grid cell a coordinate falls in.
    The grid is centred on multiples of 0.5 (lat) and 0.625 (lon),
    so we round to the nearest centre. A point exactly on a cell edge
    (e.g. lat 34.25) belongs to the cell ABOVE it in NASA POWER, so we round
    half up with floor(x + 0.5). (Python's round() would round 68.5 down to 68
    - "banker's rounding" - which put such points in the wrong cell.)"""
    return (math.floor(lat / LAT_STEP + 0.5), math.floor(lon / LON_STEP + 0.5))


def call_power(lat, lon, retries=4):
    """Call the NASA POWER API once, retrying a few times if it fails."""
    url = (f"{API}?parameters=PRECTOTCORR,T2M&community=AG"
           f"&longitude={lon}&latitude={lat}&start={START}&end={END}&format=JSON")
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "farm-alert-student-project"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.load(resp)
        except Exception as err:  # network error, timeout, HTTP error...
            print(f"  attempt {attempt} failed: {err}")
            time.sleep(5 * attempt)
    raise RuntimeError(f"NASA POWER call failed after {retries} tries: {url}")


def parse_response(data):
    """Turn the JSON answer into a table: month, rain_mm, temp_c."""
    params = data["properties"]["parameter"]
    rain, temp = params["PRECTOTCORR"], params["T2M"]
    rows = []
    for key in rain:                      # keys look like "200501" ... "200513"
        year, mon = int(key[:4]), int(key[4:])
        if mon == 13:                     # month 13 = annual value -> skip
            continue
        r, t = rain[key], temp.get(key, -999)
        if r == -999 or t == -999:        # -999 = not published yet -> skip
            continue
        days = calendar.monthrange(year, mon)[1]
        rows.append({"month": f"{year}-{mon:02d}",
                     "rain_mm": r * days,  # mm/day  ->  mm per month
                     "temp_c": t})
    return pd.DataFrame(rows)


def main():
    # One row per point, with the coordinates and district from the NDVI file
    pts = (pd.read_csv(NDVI_FILE, usecols=["ID", "Category", "Latitude", "Longitude"])
             .drop_duplicates("ID")
             .rename(columns={"ID": "point_id", "Category": "district"}))
    pts["cell"] = [grid_cell(a, b) for a, b in zip(pts.Latitude, pts.Longitude)]
    cells = pts.groupby("cell")
    print(f"{len(pts)} points fall into {cells.ngroups} NASA POWER grid cells")

    # One API call per cell, cached in a dict
    cache = {}
    for i, (cell, group) in enumerate(cells, 1):
        lat, lon = group.iloc[0][["Latitude", "Longitude"]]
        print(f"[{i}/{cells.ngroups}] cell {cell}: {len(group)} points, calling at ({lat}, {lon})")
        cache[cell] = parse_response(call_power(lat, lon))
        time.sleep(1)  # be polite to the API

    # Copy each cell's weather to every point in it
    parts = []
    for _, p in pts.iterrows():
        w = cache[p.cell].copy()
        w.insert(0, "point_id", p.point_id)
        w.insert(1, "district", p.district)
        parts.append(w)
    out = pd.concat(parts).sort_values(["point_id", "month"])
    out.to_csv(OUT_FILE, index=False, float_format="%.3f")
    print(f"Saved {len(out)} rows to {OUT_FILE}")


if __name__ == "__main__":
    main()
