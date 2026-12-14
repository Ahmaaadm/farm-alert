# Farm Alert – Lebanon Crop Drought Early Warning System

Farm Alert forecasts vegetation stress (Normal / Watch / Stress) **one month ahead** for 287
farm points across Lebanon. It explains each forecast, finds similar past seasons, and uses an
AI agent to turn the results into short, crop-specific advice.

- **ML** (`ml/`): LightGBM forecast + k-Nearest-Neighbours "similar seasons". Runs offline on a laptop CPU.
  Details and results: [README_ML.md](README_ML.md).
- **Database**: PostgreSQL (`db/schema.sql`).
- **Back end** (`backend/`): Flask JSON API + AI agent (OpenAI by default, Anthropic optional) with guardrails and an offline fallback.
- **Front end** (`frontend/`): React + TypeScript, Leaflet maps, Recharts, English and Arabic (RTL).

![Farm Alert – national map](docs/screenshots/home.png)

## Quick start (any computer: Windows, macOS or Linux)

**1. Install these three programs** (once):

| Program | Download | Note |
|---|---|---|
| Python **3.13** (3.12-3.14 also work) | https://www.python.org/downloads/ | Windows: tick **"Add python.exe to PATH"** in the installer |
| Node.js 20 or newer (LTS) | https://nodejs.org/ | keep the default options |
| PostgreSQL 15 or newer | https://www.postgresql.org/download/ | **remember the password** you give the `postgres` user; keep port 5432 |

**2. Get the project:** on GitHub click **Code -> Download ZIP** and unzip it, or `git clone <repo link>`.

**3. Start it:**

- **Windows:** double-click **`start-windows.bat`** in the project folder.
  (If Windows shows "Windows protected your PC", click *More info -> Run anyway*.)
- **macOS / Linux:** open a terminal in the project folder and run `python3 start.py`.

The first time it creates the settings file, installs the Python and website packages, asks once
for the PostgreSQL `postgres` password to create the database, and fills it with the forecasts of the
included trained model (about 5-10 minutes in total). Then the website opens in the browser.
Next times it starts in a few seconds. To stop it, press **Ctrl+C** in its black window (or close the window).

Windows tips: if Windows Firewall asks about Python or Node.js, click *Allow* (the website only runs on this computer).
If `python` opens the Microsoft Store, Python is not installed yet (or "Add python.exe to PATH" was not ticked).

Optional: put an OpenAI key in `.env` (`OPENAI_API_KEY=...`) for AI-written advice; without it the
app uses its rule-based advice and works offline. Ready-made examples to try: [docs/DEMO_EXAMPLES.md](docs/DEMO_EXAMPLES.md).

## Results (test years 2023–2026, never seen during training)

| | Farm Alert (LightGBM) | Baseline "next month = this month" |
|---|---|---|
| Forecast error (MAE, NDVI) | **0.0361** | 0.0481 |
| R² | **0.875** | 0.764 |
| Stress F1 | **0.442** | 0.429 |
| Stress months warned one month ahead (watch or stress) | **75%** | – |

Full evaluation, honest limits and every experiment tried: [README_ML.md](README_ML.md).

## Project structure

```
ml/            machine-learning pipeline (clean -> districts -> features -> train -> predict -> kNN -> evaluate -> database)
backend/       Flask API (see below: settings, database, models, routes/, services/ai/)
frontend/      React + TypeScript website (pages/, components/, i18n/ en + ar)
db/schema.sql  PostgreSQL tables
start.py       one command to set up and run everything (start-windows.bat: double-click version)
artifacts/     the trained model (the pipeline adds its other outputs here)
data/raw/      input data (NASA MODIS NDVI, NASA POWER weather, district boundaries, crop rules)
tests/         65 automated tests (pytest); frontend tests with Vitest
reports/       evaluation charts
docs/          guides (PDF), demo examples, screenshots and the scripts that build them
```

### The back end

```
backend/wsgi.py               starting point: flask --app backend.wsgi run --port 5000
backend/app/__init__.py       builds the app and connects the pieces below
backend/app/settings.py       every setting, read from .env (database address, AI key and model...)
backend/app/database.py       the connection to PostgreSQL (one session per request)
backend/app/models.py         the 13 database tables as Python classes (SQLAlchemy)
backend/app/schemas.py        what each request must look like (pydantic)
backend/app/errors.py         the API's errors and their HTTP codes
backend/app/routes/           one file per part of the website (map, districts, points, auth,
                              recommend, farms, history, ask, metrics)
backend/app/services/         the work behind the routes: forecasts, accounts, location, reasons
backend/app/services/live_forecast.py   runs the trained LightGBM + kNN for one farm, live
backend/app/services/ai/      everything that uses AI: provider (the model), farm_advice
                              ("Check my farm"), fallback (crop rules), questions ("Get advice")
backend/notebooks/            1_lightgbm.ipynb and 2_knn.ipynb: each model step by step
                              (load, clean, split, train, results). Only read files.
```

## Documentation

- [docs/Farm_Alert_Explained.pdf](docs/Farm_Alert_Explained.pdf) – how the whole project works, from zero
- [docs/Farm_Alert_Requests_Explained.pdf](docs/Farm_Alert_Requests_Explained.pdf) – how each user request is handled, with real examples
- [docs/DEMO_EXAMPLES.md](docs/DEMO_EXAMPLES.md) – ready-made Normal / Watch / Stress examples for a demo
- [README_ML.md](README_ML.md) – the machine learning in detail

## Manual setup (what start.py does, step by step)

Requirements:

- Python 3.11+ (tested with 3.14)
- PostgreSQL 15+ (tested with 18), installed locally. Docker is **not** needed.
- Node.js 20+ and npm (for the front end only)


```bash
# 1. database (once): create the user and database in your local PostgreSQL
sudo -u postgres psql -c "CREATE USER drought WITH PASSWORD 'drought';" \
                      -c "CREATE DATABASE drought OWNER drought;"

# 2. settings
cp .env.example .env            # then set SECRET_KEY (any long random text); OPENAI_API_KEY is optional
python -c "import secrets; print(secrets.token_hex(32))"   # prints a good SECRET_KEY

# 3. python env
python -m venv .venv && source .venv/bin/activate      # fish: source .venv/bin/activate.fish
pip install -r backend/requirements.txt

# 4. pipeline: clean, districts, features, train, predict, kNN, evaluate, load DB (~1-2 min)
python -m ml.run_pipeline

# 5. back end  (http://localhost:5000/api)
flask --app backend.wsgi run --port 5000

# 6. front end (http://localhost:5180), in a second terminal
cd frontend && npm install && npm run dev
```

The tables are created automatically by step 4 (`ml/load_db.py` runs `db/schema.sql`).
The front end runs on port **5180** (not Vite's default 5173), so it does not clash with other
projects. If you change it, also change `CORS_ORIGIN` in `.env`.

**Website only:** the `frontend/` folder also runs on its own, without the back end
(`npm install && npm run dev`). It then uses the data saved in `frontend/public/data/`.
See [frontend/README.md](frontend/README.md). After retraining, refresh that data with
`python -m backend.export_frontend_data` while the back end is running.

**Monthly update:** add the new NDVI/weather rows to `data/raw/` (weather: `python -m ml.fetch_weather`), then
`python -m ml.run_pipeline --skip-train`. Retrain (without `--skip-train`) once a year.

### Tests

```bash
python -m pytest -q          # ML + API + agent (API tests need the loaded database, else skipped)
cd frontend && npm test      # light front-end tests (Vitest)
```

## AI agent

`POST /api/recommend` sends **only** the facts of the forecast (level, drivers, similar seasons,
crop rule) to the AI model. The provider is set in `.env`:

| Setting | Meaning |
|---|---|
| `LLM_PROVIDER=openai` (default) | uses `OPENAI_API_KEY`; model `LLM_MODEL`, default `gpt-5.4-mini` |
| `LLM_PROVIDER=anthropic` | uses `ANTHROPIC_API_KEY`; model `LLM_MODEL`, default `claude-sonnet-5-5` |
| Google Gemini (free tier) | `LLM_PROVIDER=openai`, the Gemini key in `OPENAI_API_KEY`, `OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`, `LLM_MODEL=gemini-3.5-flash-lite` |

All providers sit behind the same small interface (`backend/app/services/ai/provider.py`), so the
guardrails below are identical. The answer is checked:

1. it must be valid JSON in the agreed schema;
2. its `level` must equal the forecast level;
3. every number it writes must appear in the facts it was given.

If a check fails, the agent retries once with the error; if it fails again, or the call times out
(20 s), or there is no API key, the app uses a **rule-based fallback** built from
`crop_rules.csv`. The app therefore works fully offline. Answers are cached in the
`recommendations` table, so identical requests return instantly and cost nothing.
With OpenAI the reply is requested in JSON mode; a refusal or a cut-off reply counts as a
rejected answer (one retry, then fallback). With Anthropic, the server-side refusal fallback is
enabled (`fallbacks: "default"`).

## API

| Endpoint | Returns |
|---|---|
| `GET /api/meta` | latest forecast month, available months, crops, model version |
| `GET /api/map?month=YYYY-MM` | every district's level and shares, national summary |
| `GET /api/districts/<code>` | 60-month NDVI and rain history, level trend, points |
| `GET /api/points/nearest?lat=..&lon=..` | nearest monitored point (400 outside Lebanon) |
| `GET /api/points/<point_id>` | point info, 24-month history, and a live forecast: LightGBM + reasons, kNN similar seasons |
| `POST /api/recommend` 🔒 | live forecast (the API runs LightGBM and kNN for the farm's point) + AI (or fallback) advice |
| `POST /api/auth/register`, `POST /api/auth/login` | create an account / log in, returns a token |
| `GET /api/auth/me` 🔒 | the logged-in user |
| `GET/POST /api/farms`, `PUT/DELETE /api/farms/<id>` 🔒 | the user's saved farms, each with its latest forecast |
| `GET /api/history`, `GET/DELETE /api/history/<id>`, `DELETE /api/history` 🔒 | the user's past farm checks, each with the exact saved answer |
| `GET /api/ask`, `POST /api/ask` 🔒 | "Get advice": a short farming question answered by the AI (off-topic questions get no answer; 20 new questions per user per day; repeated questions reuse the saved answer) |
| `GET /api/model/metrics` | test-year evaluation of the current model |

🔒 = needs `Authorization: Bearer <token>` (401 otherwise).
Errors are returned as `{"error": "<message>"}` with status 400, 401, 404 or 409.

## Accounts and saved farms

- **Anyone can browse** the national map and the district pages without an account.
- **Testing a farm needs a free account.** On "Check my farm" a visitor sees the form, but the
  Analyze button is replaced by "Log in / Register"; the API refuses `POST /api/recommend` without a token.
- **My farms** (`/farms`): a farmer saves several lands (name, location, crop, irrigated), sees each one's
  latest level, edits or deletes them, and opens "Check this farm" in one click. After a check, the place can
  be saved with "Save this farm".
- **Security:** passwords are stored only as salted hashes (werkzeug, scrypt); login tokens are signed with
  `SECRET_KEY` (set it in `.env`) and expire after 7 days; a user can only see and change their own farms;
  the login error is the same for an unknown e-mail and a wrong password.
- **My history** (`/history`): every check a logged-in user makes is saved with a snapshot of the full
  answer (forecasts change monthly, so the user sees exactly what he was told). He can reopen any past
  check, run it again with the latest forecast, delete one entry or clear all.
- Tables `users`, `farms` and `checks` are never emptied by `ml/load_db.py`.

## Differences from the build specification (and why)

| Spec | What was built | Why |
|---|---|---|
| Docker Compose for PostgreSQL | Local PostgreSQL; no `docker-compose.yml` | Project owner does not use Docker |
| Vite on port 5173 | Port 5180 | Avoids a clash with another project on the same machine |
| `points_metadata.csv` (names, crops) | Point name = point ID; crop empty | The file was not provided; we do not invent data. Add it to `data/raw/` and re-run the pipeline |
| `lebanon_districts.geojson` | The provided `lbn_admbnda_adm2_cdr_20241113.json` (same OCHA COD-AB data) | Path set in `.env` / `ml/config.py` |
| 10 LightGBM features, cut-offs −0.5 / −1.0 for the forecast | 5 extra features (all known at month t) + forecast cut-offs learned from training years; actual levels still use −0.5 / −1.0 | Raises stress F1 on test years from 0.34 to 0.45 (chosen on validation years only, see README_ML.md §4) |
| SHAP top-3 drivers | "What if this factor were normal?" reasons + monotonic rain rules in LightGBM; 2 toward stress + 1 toward normal | SHAP compares with the national average, which gave illogical reasons (e.g. more rain "pushing toward stress") in 22% of cases; now about 0% |
| kNN: 6 equally weighted features | + "greenness in normal variations"; greenness counts double | Validation AUC 0.682 -> 0.729; the rain of 2026 no longer dominates |
| AI agent with the Anthropic SDK | OpenAI by default (`LLM_PROVIDER`), Anthropic still supported | Requested by the project owner |
| `max_tokens=800` | 4000 output tokens | Current models reason before answering; 800 tokens could cut the JSON off |
| `monthly_data` columns | + `rain_normal` | Needed for the "rain vs. normal" district chart |
| "Location outside Lebanon" by point-in-polygon | Polygon + 2 km tolerance | 4 monitored Akkar points lie 1–1.7 km outside the simplified border polygon |

## Data sources and acknowledgements

- **NDVI:** MODIS MOD13Q1 v061 (NASA LP DAAC), accessed via AppEEARS.
- **Weather:** These data were obtained from the NASA Langley Research Center POWER Project funded through the NASA Earth Science Directorate Applied Science Program.
- **Boundaries:** Lebanon Subnational Administrative Boundaries (COD-AB), Council for Development and Reconstruction (CDR), via OCHA HDX.
- **Map tiles:** © OpenStreetMap contributors.
- **Crop rules:** written by the project team from FAO crop information; general guidance.

*Decision support only; confirm with a local agronomist.*
