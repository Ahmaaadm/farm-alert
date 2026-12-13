-- Farm Alert database schema (PostgreSQL 15+).
-- Safe to run many times: tables are only created when missing.
-- ml/load_db.py runs this file, then reloads every table except recommendations.

CREATE TABLE IF NOT EXISTS districts (
  code            TEXT PRIMARY KEY,          -- p-code from GeoJSON (ADM2_PCODE)
  name_en         TEXT NOT NULL,
  governorate     TEXT
);

CREATE TABLE IF NOT EXISTS points (
  point_id          TEXT PRIMARY KEY,
  name              TEXT NOT NULL,
  district_code     TEXT NOT NULL REFERENCES districts(code),
  lat               DOUBLE PRECISION NOT NULL,
  lon               DOUBLE PRECISION NOT NULL,
  assumed_main_crop TEXT
);

CREATE TABLE IF NOT EXISTS monthly_data (
  point_id          TEXT REFERENCES points(point_id),
  month             DATE NOT NULL,           -- first day of month
  ndvi              REAL,
  ndvi_interpolated BOOLEAN DEFAULT FALSE,
  rain_mm           REAL,
  temp_c            REAL,
  ndvi_normal       REAL,
  rain_3m_anomaly   REAL,
  temp_anomaly      REAL,
  rain_normal       REAL,                    -- addition: normal monthly rain (for charts)
  PRIMARY KEY (point_id, month)
);

CREATE TABLE IF NOT EXISTS predictions (
  point_id        TEXT REFERENCES points(point_id),
  base_month      DATE NOT NULL,             -- month t (data used)
  target_month    DATE NOT NULL,             -- month t+1 (forecast)
  ndvi_pred       REAL NOT NULL,
  ndvi_normal     REAL NOT NULL,
  z_score         REAL NOT NULL,
  level           TEXT NOT NULL CHECK (level IN ('normal','watch','stress')),
  top_drivers     JSONB NOT NULL,
  ndvi_actual     REAL,                      -- filled when known
  level_actual    TEXT,
  out_of_sample   BOOLEAN NOT NULL,
  model_version   TEXT NOT NULL,
  PRIMARY KEY (point_id, target_month)
);

CREATE TABLE IF NOT EXISTS similar_seasons (
  point_id              TEXT REFERENCES points(point_id),
  target_month          DATE NOT NULL,
  neighbours            JSONB NOT NULL,
  stressed_count        INT NOT NULL,
  watch_or_stress_count INT NOT NULL,
  PRIMARY KEY (point_id, target_month)
);

CREATE TABLE IF NOT EXISTS district_summary (
  district_code        TEXT REFERENCES districts(code),
  target_month         DATE NOT NULL,
  n_points             INT NOT NULL,
  pct_normal           REAL NOT NULL,
  pct_watch            REAL NOT NULL,
  pct_stress           REAL NOT NULL,
  level                TEXT NOT NULL,
  mean_rain_3m_anomaly REAL,
  PRIMARY KEY (district_code, target_month)
);

CREATE TABLE IF NOT EXISTS crop_rules (
  crop TEXT PRIMARY KEY, growing_months TEXT, sensitive_stage TEXT,
  sensitive_months TEXT, water_need TEXT, action_if_watch TEXT,
  action_if_stress TEXT, note_if_irrigated TEXT
);

CREATE TABLE IF NOT EXISTS recommendations (
  id            BIGSERIAL PRIMARY KEY,
  cache_key     TEXT UNIQUE NOT NULL,        -- point|target_month|crop|irrigated|lang|model_version
  point_id      TEXT REFERENCES points(point_id),
  target_month  DATE NOT NULL,
  crop          TEXT NOT NULL,
  irrigated     BOOLEAN NOT NULL,
  lang          TEXT NOT NULL,
  context       JSONB NOT NULL,
  output        JSONB NOT NULL,
  source        TEXT NOT NULL CHECK (source IN ('llm','fallback')),
  created_at    TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS model_metrics (
  model_version TEXT PRIMARY KEY,
  trained_at    TIMESTAMPTZ NOT NULL,
  metrics       JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS predictions_target_idx ON predictions (target_month);
CREATE INDEX IF NOT EXISTS monthly_month_idx ON monthly_data (month);

-- ------------------------------------------------------------------ accounts
-- Users and their saved farms. Not touched by ml/load_db.py reloads.
CREATE TABLE IF NOT EXISTS users (
  id            BIGSERIAL PRIMARY KEY,
  email         TEXT UNIQUE NOT NULL,          -- stored in lower case
  name          TEXT NOT NULL,
  password_hash TEXT NOT NULL,                 -- never the password itself
  created_at    TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS farms (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name       TEXT NOT NULL,
  lat        DOUBLE PRECISION NOT NULL,
  lon        DOUBLE PRECISION NOT NULL,
  crop       TEXT NOT NULL,
  irrigated  BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS farms_user_idx ON farms (user_id);

-- Every farm check a logged-in user makes, with a snapshot of the full result
-- (forecasts change each month, so the user can see exactly what they were told).
CREATE TABLE IF NOT EXISTS checks (
  id           BIGSERIAL PRIMARY KEY,
  user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  lat          DOUBLE PRECISION NOT NULL,
  lon          DOUBLE PRECISION NOT NULL,
  crop         TEXT NOT NULL,
  irrigated    BOOLEAN NOT NULL,
  lang         TEXT NOT NULL,
  point_id     TEXT NOT NULL,
  district     TEXT,
  target_month DATE NOT NULL,
  level        TEXT NOT NULL,
  result       JSONB NOT NULL,
  created_at   TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS checks_user_idx ON checks (user_id, created_at DESC);

-- "Get advice" page: short farming questions and the AI's answers.
-- qkey is the question in lower case without extra spaces, so the same question
-- (from anyone) is answered from here instead of asking the AI again.
CREATE TABLE IF NOT EXISTS questions (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  question   TEXT NOT NULL,
  qkey       TEXT NOT NULL,
  lang       TEXT NOT NULL,
  on_topic   BOOLEAN NOT NULL,
  answer     TEXT,                 -- empty when the question was not about farming
  from_ai    BOOLEAN NOT NULL,     -- false = reused a saved answer (free)
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS questions_user_idx ON questions (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS questions_qkey_idx ON questions (qkey, lang);
