# Farm Alert – Machine Learning Part

This folder contains the machine learning part of **Farm Alert**, an early-warning
system for crop drought stress in Lebanon. For **287 farm points**, it predicts
**next month's vegetation greenness (NDVI)**. It then turns that prediction into a
stress level, **normal / watch / stress**, and finds the **5 most similar past
seasons** as supporting evidence.

Everything is tabular data from CSV files, and everything runs on a normal laptop CPU.
The full pipeline takes about one minute. It uses only two models: **LightGBM** for
the forecast and **k-Nearest Neighbours** for the similar seasons.

---

## 1. How to run it

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt

python -m ml.inspect_data      # Step 0: check the raw data (prints a report)
python -m ml.fetch_weather     # download weather from NASA POWER (only needed once)
python -m ml.run_pipeline      # all steps, ending with loading PostgreSQL (see README.md)
python -m ml.run_pipeline --skip-train   # monthly update: reuse the saved model
python -m ml.run_pipeline --no-db        # everything except the database
python -m pytest -q            # unit tests

# Test your own "what if?" case (see ml/test_case.py for all options)
python -m ml.test_case --point P001 --month 2026-04 --rain3 -70 --rain6 -50 --temp 2.5 --ndvi 0.30
```

## 2. The data

| File (in `data/raw/`) | What it is |
|---|---|
| `lebanon-ndvi-fulldata-MOD13Q1-061-results.csv` | NDVI from NASA MODIS (product MOD13Q1, version 061), one value every 16 days per point, Dec 2004 – Sep 2026. Downloaded with NASA AppEEARS. |
| `points_appeears.csv` | The list of the 287 points (ID, hand-typed district, latitude, longitude). |
| `weather_monthly.csv` | Monthly rain (mm) and mean temperature (°C) per point, from the NASA POWER API, Jan 2005 – Sep 2026. Created by `ml/fetch_weather.py`. |
| `lbn_admbnda_adm2_cdr_20241113.json` | Official district polygons (OCHA COD-AB, 26 districts). Used to give each point its **official district** (Step 1b). |
| `crop_rules.csv` | Crop knowledge for the AI advisor. **Not used by the models.** |
| `points_metadata.csv` *(not provided)* | Point names and main crops. Without it, a point's name is its ID and its crop is empty. |

**What is NDVI?** NDVI is a number between about −0.2 and 1 that measures how green
the vegetation is: bare soil is about 0.1, and dense healthy crops are about 0.6–0.9.
A drop in NDVI compared with what is normal for that time of year is a sign of stress.

### What the Step 0 inspection found

- All 287 points are in all three files. There are no duplicate (point, date) rows,
  and every point has all 501 NDVI dates.
- NDVI quality flags: 88.6% good, 8.4% marginal, 0.5% snow/ice, 2.5% cloudy. One row
  holds an empty "no data" value (−3000).
- The weather is coarse. NASA POWER uses grid cells of 0.5° × 0.625° (roughly 55 km),
  so the 287 points share only **8 different weather series**. The yearly rain totals
  (312–545 mm per district) look low for Lebanon and differ little between districts.
  Because of this, we only use rain as **"wetter or drier than normal for this
  place"** (an anomaly), never as an absolute amount.
- Summer 2026 NDVI is unusually high (June–September mean 0.39, against 0.32–0.36 in
  all other years). The weather data shows 2026 was also very wet, so this looks like
  a real wet year, but it makes 2026 harder to predict (see Section 6).

---

## 3. The pipeline, step by step

### Step 1 – Clean NDVI and make it monthly (`ml/clean.py`)

1. **Quality filter.** Keep only observations marked *good* (0) or *marginal* (1),
   and with NDVI between −0.2 and 1.0. Snow, cloud and empty values are removed
   (4,360 rows removed, 139,427 kept).
2. **Monthly average.** Average the one or two 16-day values in each calendar month.
   `n_obs` records how many values were averaged.
3. **Full calendar.** Every point gets one row for every month (262 months). If a
   point is missing NDVI for **one or two months in a row**, we fill the gap with a
   straight line between the months before and after (linear interpolation). Longer
   gaps stay empty, because guessing over 3+ months would be inventing data.
   The flag `ndvi_interpolated` marks filled months. 592 months were filled and 143
   stay empty.
   Saved as `data/processed/ndvi_monthly.parquet`.
4. **Add the weather.** Inner join of rain and temperature by point and month (this
   drops Dec 2004, which has no weather). Saved as `data/processed/monthly.parquet`.

Every raw file is **validated on load** (`ml/load_raw.py`): expected columns, types and
sizes. A wrong file stops the pipeline with a clear message instead of a wrong result.

### Step 1b – Official districts (`ml/districts.py`)

The district names in the point list were typed by hand and often differ from the
official names ("Tyre" vs. "Sour", "Matn" vs. "El Meten"). Some points even lie in a
different district from the one typed. So we never join on names. Instead, each point
is placed **by its coordinates** inside the official district polygons (a *spatial join*):

- a point inside a polygon gets that district;
- a point outside every polygon gets the **nearest** district. Four Akkar points lie
  1–1.7 km outside the simplified northern border polygon.

Result: the 287 points fall in **24 of the 26 official districts**. Beirut has no
farmland, and the two "Tripoli" points are inside El Koura. The official p-code
(`district_code`, e.g. `LB25` = Zahle) is used everywhere: model feature, kNN index,
database, map. Saved as `data/processed/points.parquet`.

### Step 2 – Features (`ml/features.py`)

**Year split (by time, never random):**

| Split | Years of the target month | Used for |
|---|---|---|
| Training | 2005 – 2020 | learning the model, computing "normal" values |
| Validation | 2021 – 2022 | choosing the number of trees (early stopping) |
| Test | 2023 – Sep 2026 | final, one-time score |

A row is placed in a split by the year of the month it predicts. So a December 2020
row, which predicts January 2021, is a validation row. This way no training target
falls inside the validation or test years.

**Climatology ("normal" values).** For each point and each calendar month
(January…December), we compute from the **training years only**:
normal NDVI (`ndvi_normal`), its standard deviation (`ndvi_std`, never below 0.02),
normal 3- and 6-month rain totals (`rain3_normal`, `rain6_normal`) and normal
temperature (`temp_normal`). Saved in `artifacts/climatology.parquet`.

**Features for point p at the end of month t (to predict month t+1):**

| Feature | Meaning |
|---|---|
| `ndvi_now` | NDVI this month |
| `ndvi_prev` | NDVI last month |
| `ndvi_last_year` | NDVI in the same month last year |
| `ndvi_anomaly` | NDVI this month minus its normal |
| `rain_1m` | rain this month (mm) |
| `rain_3m_anomaly` | (rain in the last 3 months − normal) / normal (normal at least 5 mm) |
| `rain_6m_anomaly` | the same for 6 months |
| `temp_anomaly` | temperature this month minus its normal (°C) |
| `month_num`, `month_sin`, `month_cos` | time of year (sin/cos make December and January close) |
| `district_code` | official district p-code (categorical) |
| `z_now` *(v2)* | NDVI anomaly divided by the normal variation for this month |
| `ndvi_change` *(v2)* | NDVI this month minus last month (rising or falling) |
| `ndvi_normal_next` *(v2)* | normal NDVI for next month |
| `ndvi_std_next` *(v2)* | normal year-to-year variation of NDVI for next month |
| `normal_change` *(v2)* | normal next month minus normal this month (the usual seasonal move) |
| **target `ndvi_next`** | NDVI next month |

The five *(v2)* features were added in version 2 (see Section 4). The normals for
next month are allowed as features because the climatology is a fixed table built
from 2005–2020. It is known in advance for any future month, and only next month's
*actual* NDVI is unknown.

**No-leakage guards.** Every feature uses only information known at the end of month
t. One subtle case: if month t's NDVI was filled by interpolation, the fill was
computed from month t+1, which is the answer we want to predict. So `ndvi_now` and
the target always use **real observations only**. A unit test changes month t+1 and
checks that no feature of month t changes. When the code was deliberately broken,
this test failed, so it really does catch leaks.

Rows with a missing feature or target are dropped for training, but the latest month
(September 2026) is kept for the live forecast. The result is 70,478 rows:
50,622 training, 6,789 validation, 12,780 test and 287 live. Saved in
`data/processed/features.parquet`.

### Step 3 – Model 1: LightGBM forecast (`ml/train.py`)

LightGBM is a gradient-boosted decision tree model. It builds many small decision
trees, and each new tree corrects the errors of the previous ones.

- Settings: 2000 trees maximum, learning rate 0.03, 31 leaves, at least 40 rows per
  leaf, 80% of rows and features sampled per tree, random seed 42.
- **Early stopping:** while training on 2005–2020, we watch the error on 2021–2022.
  It stopped improving after **122 trees** (validation MAE 0.0321).
- **Final model:** retrained on 2005–2022 with 122 trees, then scored on the test
  years. Nothing was tuned on the test years. Saved as `artifacts/lgbm_model.txt`.

### Step 4 – Stress level and explanations

```
z = (predicted NDVI − normal NDVI for month t+1) / std of NDVI for month t+1
level = normal  if z ≥ −0.5
        watch   if −1.0 ≤ z < −0.5
        stress  if z < −1.0
```

The z-score says how many "normal variations" the forecast is below the usual value
for that point and month. This rule, applied to the **actual** NDVI, defines the
**true level** used for evaluation, and it never changes.

**Learned cut-offs for the forecast (version 2).** A forecasting model is cautious:
it pulls its predictions towards the average, so the spread of its predicted
z-scores is only about 0.58, against 0.95 for the real z-scores. With the −0.5 / −1.0
rule, it therefore rarely says "stress". So the *predicted* z-score gets its own
cut-offs, learned from the **training years only**:

1. Split 2005–2020 into 4 blocks of 4 years. For each block, train on the other
   three and predict that block. This gives honest, unseen predictions for every
   training year ("out-of-fold" predictions).
2. Try every pair of cut-offs on a 0.05 grid and keep the pair that gives the best
   **macro F1** (the average F1 of normal, watch and stress) against the true levels.

Result: **watch if predicted z < −0.15, stress if predicted z < −0.55** (training-years
macro F1 0.510, against 0.417 with −0.5 / −1.0). On the validation years the stress F1
rises from 0.277 to 0.482. Saved in `artifacts/level_cutoffs.json`.
Predictions, levels and explanations are made by `ml/predict.py` from the saved model.

**Explanations (SHAP).** For every prediction, SHAP splits the predicted value into
the contribution of each feature. We store the 3 strongest **condition** features
(greenness now, its anomaly, rain, temperature…), each with a readable label, the
feature value, the effect, and whether it raises or lowers NDVI. "Context" features
(next month's normal, the usual seasonal change, month, district) stay in the model,
but they are not shown as drivers, because "this place is usually green in October"
does not explain stress. As a check, the SHAP values add up exactly to each
prediction (error < 1e-14).

### Step 5 – Model 2: kNN similar seasons (`ml/knn.py`)

k-Nearest Neighbours finds the past situations that look most like today.

- It compares 6 features: rain 3- and 6-month anomaly, temperature anomaly, NDVI
  anomaly and time of year (sin/cos). They are standardised (StandardScaler, fitted on
  training years) so that each feature counts equally.
- There is one index per district, so the model compares only with places that have a
  similar climate.
- When asking "what is similar to point p in month t?":
  - rows from the same year as t are excluded,
  - only past situations whose outcome was already known at the end of month t are
    allowed (no looking into the future),
  - and at most **one neighbour per past month**. Nearby points share identical
    weather, so without this rule the "5 similar seasons" were often the same month
    at 5 nearby points.
- For each neighbour we return the point, month, rain and temperature anomaly, its
  actual level the next month, and the distance (smaller = more similar). We also
  return `stressed_count` (how many of the 5 turned into stress) and
  `watch_or_stress_count`.
- Saved in `artifacts/knn_indexes.joblib`.

---

## 4. Results on the test years (Jan 2023 – Sep 2026, 12,780 forecasts)

All numbers come from `artifacts/metrics.json`. Charts are in `reports/`.

### How version 2 was chosen (without touching the test years)

Version 1 used only the 10 original features and the fixed −0.5 / −1.0 rule. Its
forecast error was good, but it caught only 28% of real stress months on the test
years. We compared several changes on the **validation years (2021–2022) only**,
using models trained on 2005–2020:

| Variant (validation years) | MAE | Stress recall | Stress F1 |
|---|---|---|---|
| Persistence (baseline) | 0.0439 | 0.57 | 0.50 |
| v1: original model | 0.0349 | 0.27 | 0.35 |
| + 5 extra features | 0.0321 | 0.18 | 0.28 |
| + predict the z-score instead of NDVI | 0.0329 | 0.06 | 0.12 |
| + z-score target + extra weight on stress months | 0.0329 | 0.31 | 0.39 |
| v1 model + learned cut-offs | 0.0349 | 0.38 | 0.41 |
| **+ 5 extra features + learned cut-offs (v2, chosen)** | **0.0321** | **0.46** | **0.48** |

Version 2 was then scored on the test years. Version 1 had already been scored on the
test years once; that result was reported and did not influence the choice, which was
made on the validation numbers above.

This comparison was made while the district feature still used the hand-typed names.
The final model uses the same recipe with the official district codes (Step 1b). Its
cut-offs were learned again, automatically, from the training years. All numbers below
are for this final model (`lgbm-v2`).

### Forecast error

| Model | MAE (NDVI) | R² |
|---|---|---|
| **LightGBM v2 (final)** | **0.0364** | **0.873** |
| LightGBM v1 | 0.0386 | 0.855 |
| Persistence (next month = this month) | 0.0481 | 0.764 |
| Climatology (next month = normal) | 0.0496 | 0.772 |

**LightGBM beats both baselines**: its error is 24% lower than persistence and 27%
lower than climatology, and it is better than both in every one of the 24 official districts with points.
Charts: `reports/mae_bars.png` and `reports/pred_vs_actual.png`.

### Stress levels

About 79% of real months are normal, 11% watch and 10% stress.

| | Accuracy | Stress precision | Stress recall | Stress F1 |
|---|---|---|---|---|
| **LightGBM v2 (final)** | 0.745 | **0.424** | **0.479** | **0.450** |
| LightGBM v1 | 0.767 | 0.435 | 0.275 | 0.337 |
| Persistence (same rule) | 0.750 | 0.373 | 0.506 | 0.429 |
| Climatology | 0.795 | – | 0 | 0 |

Confusion matrix for v2 (`reports/confusion_matrix.png`), rows = actual, columns = predicted:

| actual \ predicted | normal | watch | stress |
|---|---|---|---|
| normal | 8455 | 1184 | 515 |
| watch | 591 | 452 | 311 |
| stress | 291 | 372 | 609 |

**Early warning (lead-time backtest):** of the 1,272 months that really were stress,
**77.1%** were flagged watch or stress by the forecast made one month earlier
(v1: 58.2%), and 47.9% were flagged stress (v1: 27.5%).

**How to read this:** version 2 is now the best model on every measure that matters.
It has the lowest error, and the best stress F1 and precision. Persistence still
finds slightly more stress months (recall 0.51 against 0.48), but it raises more false
alarms (precision 0.37 against 0.42). Climatology has the highest accuracy only
because it always says "normal", and it never detects stress. Accuracy is misleading
when most months are normal, so F1 is the fairer score.

**At-risk detection** (watch or stress counted together, the first question an early-warning
system answers):

| | At-risk months caught | At-risk F1 | Stress months forecast as "normal" |
|---|---|---|---|
| **LightGBM v2 (final)** | **66.4%** | **0.575** | **22.9%** |
| Persistence | 60.2% | 0.549 | 31.2% |

The worst mistake, telling a farmer "normal" when the month turns out to be stress,
happens in 23% of stress months, against 31% for persistence.

**What else was tried (and rejected on the validation years).** Every idea was trained on
2005–2020 and scored on 2021–2022 only; the test years were not used to choose anything.
The final model scores stress F1 **0.482** on validation.

| Idea | Validation stress F1 |
|---|---|
| **Final model (kept)** | **0.482** |
| *More information* | |
| + district context (average stress of the district this month) | 0.437 |
| + stress trend over the last 2–3 months | 0.452 |
| + all 5 extra features (district, trend, last year's next month) | 0.461 |
| *Other model settings* | |
| average of 5 models (different random seeds) | 0.470 |
| slower learning (rate 0.01) | 0.472 |
| bigger trees (63 leaves) / smaller trees (15 leaves) | 0.473 / 0.432 |
| Huber loss | 0.424 |
| *A LightGBM classifier predicting the level directly* | |
| no class weights / weights ^0.5 / balanced weights | 0.469 / 0.475 / 0.452 |
| *Other data preparation* (all 33 columns of the NDVI file were checked) | |
| stricter quality flags (good-quality MODLAND only, no nearby cloud, shadow or high aerosol) | 0.458 |
| monthly **maximum** instead of mean (classic cloud-removal technique) | 0.458 |
| stricter flags + maximum / reliability 0 only + maximum | 0.438 / 0.430 |

*(For the data-preparation rows, the score is against the current "true" levels, on the same months,
so every row is compared fairly.)*

**Making the explanations logical (final version).** In the first version, about **22%** of the
reasons shown to users were illogical, e.g. *"Rain this month: 19 mm (normal 6 mm) - pushes toward
stress"*. Two causes, two fixes:

1. **SHAP compares with the average over all of Lebanon and all months, not with this place's normal.**
   19 mm is below the national average (about 33 mm), so SHAP called it negative, while the page compared
   it with the local normal (6 mm). Fix: each reason is now measured as **"what if this factor were
   normal?"**: effect = forecast now - forecast with that factor set to its normal for this place and
   month. Positive effect = pushes toward normal, negative = pushes toward stress.
2. **The model had learned small, illogical rain patterns from noise.** Fix: **monotonic constraints**
   (a standard LightGBM option): more rain (this month, 3 months, 6 months) can never lower the forecast.

| Version (validation years) | MAE | Stress F1 | Illogical reasons |
|---|---|---|---|
| Before (SHAP reasons, no rules) | 0.0321 | 0.482 | 22% |
| Rules on rain and greenness + what-if reasons | 0.0319 | 0.458 | about 0% |
| **Rules on rain + what-if reasons (kept)** | **0.0320** | **0.468** | **about 0%** |

On all 19,856 forecasts, **0** rain reasons and 16 greenness reasons (0.04%) are illogical; an automatic
test (`tests/test_reasons.py`) fails if rain above normal is ever shown as pushing toward stress. On the
test years the final model has MAE **0.0361** (before 0.0364), R² 0.875, stress F1 0.442 (before 0.450,
baseline 0.429) and 75% early warning. The reasons "greenness last month / last year" are no longer shown
(they mixed level and trend and were confusing).

**kNN weights.** With all 6 features counting equally, the unusual 2026 rain pulled kNN to unrelated
seasons (e.g. "0 of 5 became stress" for a field 4 months below normal). Greenness now counts double and
"greenness in normal variations" was added. Validation AUC of "stressed similar seasons" for real stress
next month: **0.682 -> 0.729**.

**What the quality columns showed.** Besides the pixel reliability we already use, the NDVI file has
detailed quality flags. On the rows we keep: 93% are "VI produced with good quality", only 1.6% have an
adjacent cloud, 1.6% a possible shadow, and none have mixed clouds or snow. The data we use is already
clean; removing the doubtful rows loses about 9% of the months and makes the model worse.

None of these ideas beat the final model, so none was kept. The limit is the data, not the model:

- the "actual" level comes from one noisy monthly NDVI value per point, so even a perfect
  forecast of the trend cannot match every month;
- the weather is coarse: 8 NASA POWER cells for the whole country;
- for irrigated plains (Zahle, West Bekaa), greenness depends on farmers' decisions that no
  dataset here records.

Better inputs, not a bigger model, are the way to stronger results: finer rainfall (CHIRPS,
about 5 km), soil moisture (SMAP or ERA5-Land) and real crop maps.

### kNN reliability

If more of the 5 similar past seasons turned into stress, is stress really more
likely? Yes, clearly:

| stressed_count (out of 5) | number of cases | observed % stress next month |
|---|---|---|
| 0 | 8378 | 5.0% |
| 1 | 2833 | 13.9% |
| 2 | 1129 | 24.2% |
| 3 | 332 | 40.7% |
| 4 | 99 | 46.5% |
| 5 | 9 | 77.8% |

The average stress rate is 10%. So when 3 or more neighbours were stressed, the
risk is about 4× higher. The similar seasons are useful evidence for the AI agent.

### Where the model is weaker

- **By district** (MAE): the worst are Zahle (0.051), West Bekaa (0.043) and El Batroun
  (0.042); the best are El Hermel (0.022) and Rachaya (0.031). Zahle and West Bekaa are
  irrigated Bekaa plains: NDVI peaks in late summer, when it does not rain, so
  irrigation and planting decisions matter more than the weather.
- **By year** (MAE): 2023 0.035, 2024 0.034, 2025 0.032, **2026 0.047**. 2026 was an
  unusually wet and green year, outside what the model saw in training.

### What drives the forecast

Mean |SHAP| (`reports/shap_importance.png`): the strongest input is next month's
normal NDVI. It tells the model the usual seasonal level (grey bar: context). Then
come the current conditions (blue bars): greenness this month, how far it is from
normal, and rain this month. The rain and temperature anomalies have a small effect.
This is expected because the weather data is coarse (8 grid cells for the whole
country), so it carries little local detail.

`reports/example_series.png` shows actual vs. forecast NDVI for P001 (Akkar),
P076 (Zahle) and P229 (Tyre).

---

## 5. Outputs: database and files

`ml/load_db.py` (the last pipeline step) writes everything to PostgreSQL. The map and
district pages read these tables. When someone checks one farm (or opens one point), the
Flask back end runs the saved models live (`backend/app/services/live_forecast.py`): it builds
that point's features from `monthly_data` with the same code (`ml/features.py`), then LightGBM
predicts and kNN searches. A test checks that the live answer equals the saved one for all
287 points (`tests/test_live_forecast.py`).

| Table | Content |
|---|---|
| `districts`, `points` | the 26 official districts; the 287 points with their official district |
| `monthly_data` | monthly NDVI, rain, temperature, normals and anomalies per point |
| `predictions` | one row per point and target month, from Jan 2021 to the **live forecast (Oct 2026)**: predicted NDVI, normal, z-score, level, top 3 drivers (JSON), actual NDVI and level when known, `out_of_sample`, `model_version` |
| `similar_seasons` | the 5 similar past seasons (JSON) + `stressed_count`, `watch_or_stress_count`, for the latest 24 target months |
| `district_summary` | per district and target month: `n_points, pct_normal, pct_watch, pct_stress, level, mean_rain_3m_anomaly`. The district is *stress* if ≥ 40% of its points are stress; otherwise *watch* if watch + stress ≥ 40%; otherwise *normal* |
| `crop_rules` | `crop_rules.csv` as-is (the crop list in the app comes from here) |
| `model_metrics` | `metrics.json` of the current model |
| `recommendations` | cache of AI answers (kept between pipeline runs; answers from an older model version are deleted) |

The same tables are also written as CSV in `data/processed/` (`predictions.csv`,
`similar_seasons.csv`, `district_summary.csv`) so they can be opened in a spreadsheet.

`out_of_sample` is true for test-year rows and the live forecast, which the final
model never saw. Rows for 2021–2022 were part of the final model's training data,
so they are in-sample.

**Live forecast (Oct 2026):** 268 points normal, 10 watch and 9 stress; every district is normal.

---

## 6. Limitations and next steps

1. **Stress detection is better, but not perfect.** Stress F1 is 0.450, and about
   half of the real stress months are still missed as "stress" (although 77% get
   at least a "watch"). Possible next steps, always chosen on the validation years:
   giving stress months more weight in training, or using finer weather data (point 2).
2. **Coarse weather.** Only 8 weather cells cover all 287 points, and the absolute
   rain totals look low. Finer data (for example, CHIRPS rainfall at about 5 km) would
   probably make the rain features more useful.
3. **Live kNN matches are weak.** September 2026 was extremely wet for the season
   (3-month rain more than 7× the normal in some districts), so even the closest past
   seasons are far away: median distance 4.9, against 0.6 for earlier months. The back
   end could warn "no close past season" when the distance is large (for example,
   above 2).
4. **Most recent data may change.** The latest NASA POWER months can be revised, and
   September 2026 NDVI comes from a single 16-day image instead of two.
5. **`points_metadata.csv` was not available**, so point names and crops are not
   included yet (governorates come from the official boundaries). `ml/load_raw.py` picks
   the file up automatically when it is added to `data/raw/`; then re-run the pipeline.

---

## 7. Tests

Run with `python -m pytest -q` (65 tests).

| File | Checks that… |
|---|---|
| `tests/test_clean.py` | reliability 2 (snow) and 3 (cloud) and out-of-range NDVI are dropped; the monthly mean is correct; gaps of 1–2 months are filled, a 3-month gap stays empty, edges are never extrapolated |
| `tests/test_features.py` | climatology uses training years only; changing month t+1 (NDVI, rain, temperature) changes no feature of month t, even next to an interpolated month; the rain anomaly formula on a hand-made example; the stress and district level rules on hand-made values |
| `tests/test_api.py` | `/api/map` shape; outside-Lebanon coordinates give 400; the nearest point is correct for a known point; every monitored point counts as inside Lebanon |
| `tests/test_live_forecast.py` | the API's live LightGBM + kNN forecast equals the saved one for all 287 points (forecast, Z, level, reasons, similar seasons); the point page and "Check my farm" really call the models |
| `tests/test_agent.py` | the number check rejects invented numbers; a level mismatch is rejected; one retry, then fallback; fallback without an API key; the cache returns the same answer without calling the LLM |

The API and agent-cache tests need the loaded database and are skipped otherwise.

## 8. Files

```
ml/config.py         settings, paths, thresholds, readable labels, level rule
ml/load_raw.py       read + validate the raw files
ml/inspect_data.py   Step 0 data report
ml/fetch_weather.py  download NASA POWER weather (one call per grid cell)
ml/clean.py          Step 1: NDVI QA filter, monthly mean, gap fill, merge with weather
ml/districts.py      Step 1b: spatial join points -> official districts
ml/features.py       Step 2: climatology, anomalies, lags, target
ml/train.py          Step 3: LightGBM + learned level cut-offs
ml/predict.py        Step 4: predictions, z-scores, levels, SHAP drivers
ml/knn.py            Step 5: similar seasons
ml/evaluate.py       Step 6: metrics.json + charts in reports/
ml/export.py         Step 7: output tables (+ CSV copies)
ml/load_db.py        write everything to PostgreSQL
ml/run_pipeline.py   runs all steps in order (--skip-train, --no-db)
ml/test_case.py      "what if?" tester from the command line
```
