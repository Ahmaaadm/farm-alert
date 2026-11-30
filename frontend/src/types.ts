// All API response types (mirror backend/app/routes/*).

export type Level = "normal" | "watch" | "stress";

export interface Meta {
  latest_target_month: string;
  available_months: string[];
  crops: string[];
  model_version: string;
}

export interface DistrictMapItem {
  code: string;
  name: string;
  level: Level | null;
  pct_normal: number | null;
  pct_watch: number | null;
  pct_stress: number | null;
  n_points: number;
  mean_rain_3m_anomaly: number | null;
}

export interface MapResponse {
  target_month: string;
  districts: DistrictMapItem[];
  national: { n_points: number; pct_stress: number; pct_watch: number; top_districts: string[] };
}

export interface DistrictHistory {
  month: string;
  ndvi_mean: number | null;
  ndvi_normal: number | null;
  rain_mm: number | null;
  rain_normal: number | null;
}

export interface DistrictPoint {
  point_id: string;
  name: string;
  lat: number;
  lon: number;
  level: Level | null;
  z_score: number | null;
  ndvi_pred: number | null;
  ndvi_normal: number | null;
}

export interface DistrictResponse {
  code: string;
  name: string;
  governorate: string | null;
  target_month: string;
  history: DistrictHistory[];
  trend: { target_month: string; level: Level; pct_normal: number; pct_watch: number; pct_stress: number }[];
  points: DistrictPoint[];
}

/** One reason of the forecast. "Why" always has 2 toward stress + 1 toward normal. */
export interface Driver {
  feature: string;
  label: string;
  value: number | null;
  normal: number | null;
  value_text: string;              // e.g. "0.22" or "55 mm"
  normal_text: string | null;      // e.g. "normal for September here: 0.26"
  direction: "positive" | "negative";
  toward: string;                  // "pushes toward stress" / "pushes toward normal"
  strength: "strong" | "moderate" | "small";
  strength_text: string;
}

export interface Neighbour {
  point_id: string;
  month: string;
  rain_3m_anomaly: number;
  temp_anomaly: number;
  next_level: Level;
  distance: number;
}

export interface PointInfo {
  point_id: string;
  name: string;
  lat: number;
  lon: number;
  district: string;
  district_code: string;
  assumed_main_crop: string | null;
}

export interface PointResponse {
  point: PointInfo;
  history: { month: string; ndvi: number | null; ndvi_normal: number | null; ndvi_interpolated: boolean;
             rain_mm: number | null; rain_normal: number | null }[];
  forecast: {
    base_month: string; target_month: string; level: Level; z_score: number;
    ndvi_pred: number; ndvi_normal: number; top_drivers: Driver[];
    out_of_sample: boolean; model_version: string;
  };
  similar_seasons: { stressed_count: number; watch_or_stress_count: number; neighbours: Neighbour[] } | null;
}

export interface Recommendation {
  level: Level;
  summary: string;
  why: string[];
  evidence: string;
  actions: { action: string; reason: string }[];
  confidence: "low" | "medium" | "high";
  disclaimer: string;
}

export interface RecommendRequest {
  lat: number;
  lon: number;
  crop: string;
  irrigated: boolean;
  lang: "en" | "ar";
}

export interface RecommendResponse {
  point: { point_id: string; name: string; district: string; district_code: string; distance_km: number };
  forecast: { target_month: string; level: Level; z_score: number; ndvi_pred: number; ndvi_normal: number;
              drivers: Driver[] };
  similar_seasons: { stressed: number; total: number; items: Neighbour[] };
  recommendation: Recommendation;
  source: "llm" | "fallback";
  cached: boolean;
  warning: string | null;
}

export interface LevelScores {
  accuracy: number;
  stress_precision: number;
  stress_recall: number;
  stress_f1: number;
  risk_precision: number;
  risk_recall: number;
  risk_f1: number;
  stress_missed_as_normal: number;
  confusion_matrix: { labels_rows_actual_cols_predicted: Level[]; matrix: number[][] };
}

export interface Metrics {
  model_version: string;
  trained_at: string;
  features: string[];
  split_years: { train: number[]; validation: number[]; test: number[] };
  level_rule: { actual: { watch_z: number; stress_z: number }; forecast_learned: { watch_z: number; stress_z: number } };
  test_rows: number;
  test_period: string[];
  regression: Record<string, { MAE: number; R2: number }>;
  levels: Record<string, LevelScores>;
  lead_time_backtest: { definition: string; n_stress_months: number; pct_warned_watch_or_stress: number;
                        pct_warned_stress: number };
  knn_reliability: { overall_pct_stress: number;
                     by_stressed_count: Record<string, { n: number | null; pct_stress_next_month: number | null }> };
  feature_importance: { feature: string; label: string; mean_abs_shap: number; context: boolean }[];
}

// ---------------------------------------------------------------- accounts and farms
export interface User {
  id: number;
  name: string;
  email: string;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface FarmInput {
  name: string;
  lat: number;
  lon: number;
  crop: string;
  irrigated: boolean;
}

export interface Farm extends FarmInput {
  id: number;
  point: { point_id: string; district: string; distance_km: number };
  warning: string | null;
  forecast: { target_month: string; level: Level; z_score: number } | null;
}

// ---------------------------------------------------------------- history
export interface HistoryItem {
  id: number;
  created_at: string;           // ISO date-time
  lat: number;
  lon: number;
  crop: string;
  irrigated: boolean;
  lang: "en" | "ar";
  point_id: string;
  district: string | null;
  target_month: string;
  level: Level;
  summary: string | null;
  source: "llm" | "fallback" | null;
}

export interface HistoryDetail extends HistoryItem {
  result: RecommendResponse;
}
