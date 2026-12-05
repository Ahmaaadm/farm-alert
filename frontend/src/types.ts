// =====================================================================================
// types.ts - THE SHAPE OF THE DATA the server sends (no code runs here).
//
// TypeScript uses these descriptions to check our code: for example, if a page reads
// forecast.z_scor (typo), the build fails instead of the website showing nothing.
// They mirror the answers of the back end (backend/app/routes/*).
// =====================================================================================

// The 3 levels of a forecast.
export type Level = "normal" | "watch" | "stress";

// GET /meta - general info: forecast months and the crop list.
export interface Meta {
  latest_target_month: string;
  available_months: string[];
  crops: string[];
  model_version: string;
}

// ---------------------------------------------------------------- national map
// One district on the national map (GET /map).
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

// GET /map?month=2026-10 - all districts + national numbers for one month.
export interface MapResponse {
  target_month: string;
  districts: DistrictMapItem[];
  national: { n_points: number; pct_stress: number; pct_watch: number; top_districts: string[] };
}

// ---------------------------------------------------------------- district page
// One month of a district: average greenness (NDVI) and rain, with their normals.
export interface DistrictHistory {
  month: string;
  ndvi_mean: number | null;
  ndvi_normal: number | null;
  rain_mm: number | null;
  rain_normal: number | null;
}

// One monitored point inside a district, with its forecast.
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

// GET /districts/LB44 - everything shown on the district page.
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
// ---------------------------------------------------------------- farm check
// One reason in the "Why" section (e.g. greenness this month vs. normal).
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

// One similar past season (the "Evidence" chips).
export interface Neighbour {
  point_id: string;
  month: string;
  rain_3m_anomaly: number;
  temp_anomaly: number;
  next_level: Level;
  distance: number;
}

// A monitored point (one of the 287 places the model follows).
export interface PointInfo {
  point_id: string;
  name: string;
  lat: number;
  lon: number;
  district: string;
  district_code: string;
  assumed_main_crop: string | null;
}

// GET /points/P253 - history + forecast of one point (the chart under the result).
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

// The advice: from the AI, or from the crop rules when the AI is not available.
export interface Recommendation {
  level: Level;
  summary: string;
  why: string[];
  evidence: string;
  actions: { action: string; reason: string }[];
  confidence: "low" | "medium" | "high";
  disclaimer: string;
}

// What "Analyze" sends to POST /recommend.
export interface RecommendRequest {
  lat: number;
  lon: number;
  crop: string;
  irrigated: boolean;
  lang: "en" | "ar";
}

// What POST /recommend answers: the full result card.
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

// ---------------------------------------------------------------- accounts and farms
// A logged-in user.
export interface User {
  id: number;
  name: string;
  email: string;
}

// The answer of login / register: the token + the user.
export interface AuthResponse {
  token: string;
  user: User;
}

// What the user types to save a farm.
export interface FarmInput {
  name: string;
  lat: number;
  lon: number;
  crop: string;
  irrigated: boolean;
}

// A saved farm, with its nearest point and current forecast (GET /farms).
export interface Farm extends FarmInput {
  id: number;
  point: { point_id: string; district: string; distance_km: number };
  warning: string | null;
  forecast: { target_month: string; level: Level; z_score: number } | null;
}

// ---------------------------------------------------------------- history
// One past check in the history list (GET /history).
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

// One past check with its full saved result (GET /history/3).
export interface HistoryDetail extends HistoryItem {
  result: RecommendResponse;
}
