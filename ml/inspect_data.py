"""
Step 0: inspect the raw files before building anything.
Prints counts, date ranges, quality flags, mismatches between files,
and a few example NDVI time series. Changes nothing on disk.

Run with:  python -m ml.inspect_data
"""
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
NDVI_COL = "MOD13Q1_061__250m_16_days_NDVI"
REL_COL = "MOD13Q1_061__250m_16_days_pixel_reliability"

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)


def title(text):
    print("\n" + "=" * 70 + f"\n{text}\n" + "=" * 70)


# ---------------------------------------------------------------- load
ndvi_file = next(RAW.glob("*-MOD13Q1-061-results.csv"))
ndvi = pd.read_csv(ndvi_file, usecols=["ID", "Category", "Latitude", "Longitude",
                                       "Date", NDVI_COL, REL_COL],
                   parse_dates=["Date"])
pts = pd.read_csv(RAW / "points_appeears.csv")
wx = pd.read_csv(RAW / "weather_monthly.csv")
meta_file = RAW / "points_metadata.csv"
meta = pd.read_csv(meta_file) if meta_file.exists() else None

# ---------------------------------------------------------------- 1. basic counts
title("1. Row counts, date ranges, unique points")
print(f"NDVI     : {len(ndvi):>7} rows | {ndvi.Date.min().date()} -> {ndvi.Date.max().date()}"
      f" | {ndvi.ID.nunique()} points | {ndvi.Date.nunique()} distinct dates")
print(f"Points   : {len(pts):>7} rows | {pts.ID.nunique()} unique IDs")
print(f"Weather  : {len(wx):>7} rows | {wx.month.min()} -> {wx.month.max()}"
      f" | {wx.point_id.nunique()} points | {wx.month.nunique()} months")
print(f"Metadata : {'MISSING (points_metadata.csv not found)' if meta is None else len(meta)}")

per_point = ndvi.groupby("ID").size()
print(f"\nNDVI rows per point: min {per_point.min()}, max {per_point.max()}, "
      f"median {per_point.median():.0f}")
print("\nPoints per district (NDVI 'Category'):")
print(ndvi.drop_duplicates("ID").Category.value_counts().to_string())

# ---------------------------------------------------------------- 2. reliability
title("2. NDVI rows by pixel reliability")
labels = {-1: "fill/no data", 0: "good", 1: "marginal", 2: "snow/ice", 3: "cloudy"}
rel = ndvi[REL_COL].value_counts().sort_index()
for k, n in rel.items():
    print(f"  {k:>2} {labels.get(k, '?'):<13} {n:>7} rows  {100 * n / len(ndvi):5.1f}%")

# ---------------------------------------------------------------- 3. mismatches
title("3. Points present in one file but missing from another")
sets = {"NDVI": set(ndvi.ID), "points_appeears": set(pts.ID), "weather": set(wx.point_id)}
if meta is not None:
    sets["metadata"] = set(meta.point_id)
names = list(sets)
for a in names:
    for b in names:
        if a < b:
            only_a, only_b = sorted(sets[a] - sets[b]), sorted(sets[b] - sets[a])
            print(f"  {a} vs {b}: only in {a}: {only_a or 'none'} | only in {b}: {only_b or 'none'}")

# District labels: NDVI Category vs points list
d = (ndvi.drop_duplicates("ID")[["ID", "Category", "Latitude", "Longitude"]]
     .merge(pts, on="ID", suffixes=("_ndvi", "_list")))
bad_d = d[d.Category_ndvi != d.Category_list]
print(f"\n  District name differs between NDVI and points list: {len(bad_d)} points")
if len(bad_d):
    print(bad_d[["ID", "Category_ndvi", "Category_list"]].to_string(index=False))

# Coordinates: NDVI (trusted) vs points list
d["dlat"] = (d.Latitude_ndvi - d.Latitude_list).abs()
d["dlon"] = (d.Longitude_ndvi - d.Longitude_list).abs()
moved = d[(d.dlat > 1e-6) | (d.dlon > 1e-6)]
print(f"  Coordinates differ between NDVI and points list: {len(moved)} points "
      f"(max shift {max(d.dlat.max(), d.dlon.max()):.4f} deg)")
if len(moved):
    print(moved[["ID", "Latitude_ndvi", "Latitude_list", "Longitude_ndvi",
                 "Longitude_list"]].head(15).to_string(index=False))

# Does each point have a single coordinate inside the NDVI file?
multi = ndvi.groupby("ID")[["Latitude", "Longitude"]].nunique().max(axis=1)
print(f"  Points with more than one coordinate inside the NDVI file: {(multi > 1).sum()}")

# Duplicate coordinates (two IDs on the same spot)
dup_xy = d[d.duplicated(["Latitude_ndvi", "Longitude_ndvi"], keep=False)]
print(f"  Point IDs sharing identical NDVI coordinates: {len(dup_xy)}")
if len(dup_xy):
    print(dup_xy[["ID", "Category_ndvi", "Latitude_ndvi", "Longitude_ndvi"]].to_string(index=False))

# ---------------------------------------------------------------- 4. range + duplicates
title("4. NDVI out of range [-0.2, 1.0] and duplicate (point, date) rows")
v = ndvi[NDVI_COL]
oor = ndvi[(v < -0.2) | (v > 1.0)]
print(f"  NDVI min {v.min():.4f}, max {v.max():.4f}, missing (NaN) {v.isna().sum()}")
print(f"  Out of range: {len(oor)} rows")
if len(oor):
    print(oor.groupby(REL_COL)[NDVI_COL].describe().to_string())
dups = ndvi[ndvi.duplicated(["ID", "Date"], keep=False)]
print(f"  Duplicate (point, date) rows: {len(dups)}")
if len(dups):
    print(dups.sort_values(["ID", "Date"]).head(10).to_string(index=False))

# Gaps in the 16-day cycle
dates = pd.Series(sorted(ndvi.Date.unique()))
gaps = dates.diff().dt.days.value_counts().sort_index()
print(f"  Spacing between consecutive dates (days: count): {gaps.to_dict()}")

# ---------------------------------------------------------------- 5. weather
title("5. Weather checks")
print(wx[["rain_mm", "temp_c"]].describe().round(2).to_string())
print(f"\n  Missing values: rain {wx.rain_mm.isna().sum()}, temp {wx.temp_c.isna().sum()}")
print(f"  Negative rain: {(wx.rain_mm < 0).sum()}")
print(f"  Duplicate (point, month) rows: {wx.duplicated(['point_id', 'month']).sum()}")
months_per_point = wx.groupby("point_id").month.nunique()
print(f"  Months per point: min {months_per_point.min()}, max {months_per_point.max()}")
full = pd.period_range(wx.month.min(), wx.month.max(), freq="M").astype(str)
missing_months = sorted(set(full) - set(wx.month))
print(f"  Months missing inside the range: {missing_months or 'none'}")
# Distinct weather series = number of grid cells actually used
sig = wx.groupby("point_id").rain_mm.apply(lambda s: round(s.sum(), 1))
print(f"  Distinct weather series across points: {sig.nunique()}")
# Mean annual rain per district (2005-2024 full years) as a sanity check
wx["year"] = wx.month.str[:4].astype(int)
ann = (wx[wx.year <= 2024].groupby(["district", "point_id", "year"]).rain_mm.sum()
       .groupby("district").mean().round(0))
print("\n  Mean annual rain (mm/yr, 2005-2024) by district:")
print(ann.sort_values().to_string())

# ---------------------------------------------------------------- 6. examples
title("6. Example monthly NDVI series (reliability 0/1 only, monthly mean)")
good = ndvi[ndvi[REL_COL].isin([0, 1])].copy()
good["month"] = good.Date.dt.to_period("M")


def show(district):
    ids = sorted(ndvi.loc[ndvi.Category == district, "ID"].unique())
    if not ids:
        print(f"  (no point in district '{district}')")
        return
    pid = ids[0]
    s = good[good.ID == pid].groupby("month")[NDVI_COL].mean()
    s.index = s.index.to_timestamp()
    tab = s.groupby([s.index.year, s.index.month]).mean().unstack().round(2)
    print(f"\n  {pid} ({district}) - rows = year, columns = month")
    print(tab.to_string())


districts = sorted(ndvi.Category.unique())
south = [x for x in ["Tyre", "Sour", "Saida", "Sidon", "Nabatieh", "Bint Jbeil",
                     "Marjayoun", "Hasbaya"] if x in districts]
for dist in ["Akkar", "Zahle", south[0] if south else None]:
    if dist:
        show(dist)
print("\nAll districts in NDVI file:", districts)
