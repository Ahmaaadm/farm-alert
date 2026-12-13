// Offline mode: a small "server" that runs inside the browser.
//
// When the Flask back end isn't running, client.ts sends every request here instead.
// - Forecasts, maps and districts are read from the files in public/data/
//   (copied from the real database with: python -m backend.export_frontend_data).
// - The farm check builds the advice from the crop rules, the same way the back end
//   does when no AI key is set (this is a copy of backend/app/services/rules.py).
// - Accounts, farms and history are kept in this browser only (localStorage).
//   This is just for the demo, it is not real security.
import type {
  AuthResponse, DistrictResponse, Driver, Farm, FarmInput, HistoryDetail, HistoryItem, Level, MapResponse, Meta,
  Neighbour, PointResponse, Recommendation, RecommendRequest, RecommendResponse, User,
} from "../types";
import { loadDistrictsGeoJson } from "../components/DistrictMap";

// Same error type as the real server uses (status 400, 401, 404...).
export class OfflineError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

// reading the data files

async function readFile<T>(path: string): Promise<T> {
  const res = await fetch(`/data/${path}`);
  // if a file is missing, the dev server answers with the home page instead of JSON
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw new OfflineError(404, "Not found");
  return data as T;
}

export const getMeta = () => readFile<Meta>("meta.json");

export async function getMap(month?: string): Promise<MapResponse> {
  const m = month ?? (await getMeta()).latest_target_month;
  return readFile<MapResponse>(`map/${m}.json`);
}

export async function getDistrict(code: string): Promise<DistrictResponse> {
  try {
    return await readFile<DistrictResponse>(`districts/${encodeURIComponent(code)}.json`);
  } catch {
    throw new OfflineError(404, `Unknown district '${code}'`);
  }
}

export async function getPoint(id: string): Promise<PointResponse> {
  try {
    return await readFile<PointResponse>(`points/${encodeURIComponent(id)}.json`);
  } catch {
    throw new OfflineError(404, `Unknown point '${id}'`);
  }
}

// What the farm check needs for each point (see backend/export_frontend_data.py).
interface CheckPoint {
  point_id: string; name: string; district: string; district_code: string; lat: number; lon: number;
  forecast: { target_month: string; level: Level; z_score: number; ndvi_pred: number; ndvi_normal: number;
              drivers: { en: Driver[]; ar: Driver[] } };
  similar: { stressed: number; watch_or_stress: number; items: Neighbour[] };
}
type CropRule = Record<string, string | null>;
interface CheckData { model_version: string; points: CheckPoint[]; crop_rules: Record<string, CropRule> }

let checkData: Promise<CheckData> | null = null;
const getCheckData = () => (checkData ??= readFile<CheckData>("check.json"));

// where is the farm? (copy of services/geo.py)

const KM_PER_DEGREE = 111;
const BORDER_TOLERANCE_KM = 2;   // some points are ~1-2 km outside the district shapes
const FAR_POINT_KM = 15;         // further than this from any point -> show a warning
const FAR_WARNING = "No monitored farmland near this location; results are from the nearest point.";

function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const rad = Math.PI / 180;
  const dp = (lat2 - lat1) * rad;
  const dl = (lon2 - lon1) * rad;
  const a = Math.sin(dp / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dl / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(a));
}

type Ring = number[][];   // a list of [lon, lat] corners

// is the point inside this shape? (the usual "ray casting" test)
function insideRing(x: number, y: number, shape: Ring): boolean {
  let inside = false;
  for (let i = 0, j = shape.length - 1; i < shape.length; j = i++) {
    const [xi, yi] = shape[i];
    const [xj, yj] = shape[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

// shortest distance (in degrees) from the point to the edge of this shape
function distanceToRing(x: number, y: number, shape: Ring): number {
  let best = Infinity;
  for (let i = 0; i < shape.length - 1; i++) {
    const [x1, y1] = shape[i];
    const [x2, y2] = shape[i + 1];
    const dx = x2 - x1, dy = y2 - y1;
    const len = dx * dx + dy * dy;
    const t = len ? Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / len)) : 0;
    best = Math.min(best, Math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)));
  }
  return best;
}

// Lebanon = all district shapes, plus 2 km around the border (like the back end).
async function insideLebanon(lat: number, lon: number): Promise<boolean> {
  const shapes = await loadDistrictsGeoJson();
  let nearestEdge = Infinity;
  for (const feature of shapes.features) {
    const g = feature.geometry;
    const polygons = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
    for (const [outer, ...holes] of polygons as Ring[][]) {
      if (insideRing(lon, lat, outer) && !holes.some((h) => insideRing(lon, lat, h))) return true;
      nearestEdge = Math.min(nearestEdge, distanceToRing(lon, lat, outer));
    }
  }
  return nearestEdge <= BORDER_TOLERANCE_KM / KM_PER_DEGREE;
}

// nearest monitored point, its distance (km, 2 decimals) and a warning if it's far
async function locate(lat: number, lon: number) {
  if (!(await insideLebanon(lat, lon))) throw new OfflineError(400, "Location is outside Lebanon");
  const { points } = await getCheckData();
  let point = points[0];
  let km = Infinity;
  for (const p of points) {
    const d = haversineKm(lat, lon, p.lat, p.lon);
    if (d < km) { km = d; point = p; }
  }
  return { point, km: Math.round(km * 100) / 100, warning: km > FAR_POINT_KM ? FAR_WARNING : null };
}

async function cropRule(crop: string): Promise<CropRule> {
  const { crop_rules } = await getCheckData();
  const rule = crop_rules[crop];
  if (!rule) throw new OfflineError(400, `Unknown crop '${crop}'. Choose one of: ${Object.keys(crop_rules).sort().join(", ")}`);
  return rule;
}

// the advice (copy of services/rules.py)

type Lang = "en" | "ar";
const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];

const DISCLAIMER = {
  en: "Decision support only. Please confirm with a local agronomist before acting.",
  ar: "هذه أداة لدعم القرار فقط. يُرجى التأكد مع مهندس زراعي محلي قبل اتخاذ أي إجراء.",
};
const TEXT = {
  en: {
    summary: { normal: "Vegetation is expected to stay close to normal next month.",
               watch: "Vegetation may fall below normal next month; keep a close watch.",
               stress: "Vegetation is expected to be under drought stress next month." },
    monitor: "Keep monitoring the crop and soil moisture as usual",
    monitorReason: "The forecast is normal, so only light monitoring is needed",
    ruleReason: (crop: string, level: string) => `Crop guidance for ${crop} at the ${level} level`,
    irrigReason: "You said the field is irrigated",
    evidence: (s: number, w: number, t: number) =>
      `${s} of ${t} similar past seasons in this district turned into stress the next month (${w} of ${t} watch or stress).`,
    noEvidence: "No similar past seasons are available for this month.",
    sensitive: (crop: string, months: string) => `The forecast month falls in the sensitive period of ${crop} (${months}).`,
  },
  ar: {
    summary: { normal: "من المتوقع أن يبقى الغطاء النباتي قريبًا من المعدل الطبيعي الشهر المقبل.",
               watch: "قد ينخفض الغطاء النباتي عن المعدل الطبيعي الشهر المقبل؛ تابع الوضع عن كثب.",
               stress: "من المتوقع أن يتعرض الغطاء النباتي لإجهاد الجفاف الشهر المقبل." },
    monitor: "واصل مراقبة المحصول ورطوبة التربة كالمعتاد",
    monitorReason: "التوقع طبيعي، لذلك تكفي المراقبة الخفيفة",
    ruleReason: (crop: string, level: string) => `إرشادات المحصول (${crop}) لمستوى ${level}`,
    irrigReason: "ذكرت أن الحقل مروي",
    evidence: (s: number, w: number, t: number) =>
      `${s} من أصل ${t} مواسم سابقة مشابهة في هذا القضاء تحولت إلى إجهاد في الشهر التالي (${w} من أصل ${t} مراقبة أو إجهاد).`,
    noEvidence: "لا توجد مواسم سابقة مشابهة متاحة لهذا الشهر.",
    sensitive: (crop: string, months: string) => `شهر التوقع يقع ضمن الفترة الحساسة لمحصول ${crop} (${months}).`,
  },
};
const LEVEL_AR: Record<Level, string> = { normal: "طبيعي", watch: "مراقبة", stress: "إجهاد" };
const CROP_AR: Record<string, string> = {
  wheat: "القمح", olives: "الزيتون", potatoes: "البطاطا", apples: "التفاح", grapes: "العنب",
  citrus: "الحمضيات", vegetables: "الخضار", "fruit trees": "الأشجار المثمرة",
};

function monthIndex(word: string): number | null {
  const i = MONTHS.indexOf(word.trim().toLowerCase().slice(0, 3));
  return i === -1 ? null : i + 1;
}

// Is the forecast month in the crop's sensitive period? ("Feb-May", "Apr-Jun and Sep-Oct", "All year")
// true / false, or null when the text can't be read (e.g. "Depends on planting").
function inSensitivePeriod(sensitiveMonths: string | null, targetMonth: string): boolean | null {
  if (!sensitiveMonths) return null;
  const text = sensitiveMonths.trim().toLowerCase();
  const month = Number(targetMonth.slice(5, 7));
  if (text === "all year" || text === "whole year") return true;
  const parts = text.split(/\band\b|,/).map((p) => p.trim()).filter(Boolean);
  let found = false;
  for (const part of parts) {
    const range = part.match(/^([a-z]{3,})\s*-\s*([a-z]{3,})$/);
    if (range) {
      const a = monthIndex(range[1]);
      const b = monthIndex(range[2]);
      if (a === null || b === null) return null;
      found = true;
      const inRange = a <= b ? month >= a && month <= b : month >= a || month <= b;   // Nov-Feb wraps around
      if (inRange) return true;
    } else if (monthIndex(part) && part.length <= 9) {
      found = true;
      if (monthIndex(part) === month) return true;
    } else {
      return null;
    }
  }
  return found ? false : null;
}

// "do this; do that." -> ["Do this", "Do that"]
function splitActions(text: string | null): string[] {
  return (text ?? "").split(";")
    .filter((a) => a.trim())
    .map((a) => a.trim().replace(/\.+$/, ""))
    .map((a) => a.charAt(0).toUpperCase() + a.slice(1));
}

// how much the similar past seasons agree with the forecast
function confidence(level: Level, stressed: number, watchOrStress: number): "low" | "medium" | "high" {
  if (level === "stress") return stressed >= 3 ? "high" : watchOrStress === 0 ? "low" : "medium";
  if (level === "watch") return watchOrStress >= 3 ? "high" : watchOrStress === 0 ? "low" : "medium";
  return watchOrStress === 0 ? "high" : stressed >= 3 ? "low" : "medium";
}

// one sentence per reason, like the back end's driver_sentences()
function driverSentences(drivers: Driver[]): string[] {
  return drivers.map((d) => {
    const normal = d.normal_text ? ` (${d.normal_text})` : "";
    return `${d.label}: ${d.value_text}${normal} - ${d.toward} (${d.strength_text})`;
  });
}

function buildAdvice(p: CheckPoint, rule: CropRule, cropKey: string, irrigated: boolean, lang: Lang): Recommendation {
  const T = TEXT[lang];
  const level = p.forecast.level;
  const crop = lang === "ar" ? CROP_AR[cropKey] ?? cropKey : cropKey;
  const levelName = lang === "ar" ? LEVEL_AR[level] : level;

  // actions: light monitoring when normal, otherwise the crop rule for watch / stress
  let actions: { action: string; reason: string }[];
  if (level === "normal") {
    actions = [{ action: T.monitor, reason: T.monitorReason }];
  } else {
    const ruleText = level === "stress" ? rule.action_if_stress : rule.action_if_watch;
    actions = splitActions(ruleText).map((a) => ({ action: a, reason: T.ruleReason(crop, levelName) }));
  }
  if (irrigated && rule.note_if_irrigated) {
    actions.push({ action: rule.note_if_irrigated.trim().replace(/\.+$/, ""), reason: T.irrigReason });
  }
  actions = actions.slice(0, level === "normal" ? 2 : 3);

  // why: the model's reasons (+ a line if the month is in the crop's sensitive period)
  const sentences = driverSentences(p.forecast.drivers[lang]).slice(0, 3);
  let why = sentences.length ? sentences : [T.summary[level]];
  if (inSensitivePeriod(rule.sensitive_months, p.forecast.target_month)) {
    why = [...why, T.sensitive(crop, String(rule.sensitive_months))].slice(0, 3);
  }

  const sim = p.similar;
  const total = sim.items.length;
  return {
    level,
    summary: T.summary[level],
    why,
    evidence: total ? T.evidence(sim.stressed, sim.watch_or_stress, total) : T.noEvidence,
    actions,
    confidence: confidence(level, sim.stressed, sim.watch_or_stress),
    disclaimer: DISCLAIMER[lang],
  };
}

// accounts (kept in this browser)

interface StoredUser extends User { password: string }
interface StoredFarm extends FarmInput { id: number; user_id: number }
interface StoredCheck { id: number; user_id: number; created_at: string; lat: number; lon: number; crop: string;
                        irrigated: boolean; lang: Lang; point_id: string; district: string; target_month: string;
                        level: Level; result: RecommendResponse }

// tiny helpers to save / load lists in localStorage
function load<T>(key: string): T[] {
  try {
    return JSON.parse(globalThis.localStorage?.getItem(`offline_${key}`) ?? "[]");
  } catch {
    return [];
  }
}
function store<T>(key: string, rows: T[]): void {
  try {
    globalThis.localStorage?.setItem(`offline_${key}`, JSON.stringify(rows));
  } catch { /* browser storage is blocked: nothing is remembered */ }
}
const nextId = (rows: { id: number }[]) => Math.max(0, ...rows.map((r) => r.id)) + 1;

// not real encryption, just so the password isn't saved as plain text
function scramble(password: string): string {
  let h = 2166136261;
  for (const ch of `farm-alert:${password}`) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0;
  return h.toString(16);
}

const publicUser = (u: StoredUser): User => ({ id: u.id, name: u.name, email: u.email });
const tokenFor = (u: StoredUser) => `offline-${u.id}`;

// who is logged in (the token is "offline-<user id>")
function currentUser(token: string | null): StoredUser {
  const id = Number(token?.replace("offline-", ""));
  const user = load<StoredUser>("users").find((u) => u.id === id);
  if (!user) throw new OfflineError(401, "Please log in or register to test a farm.");
  return user;
}

export async function register(name: string, email: string, password: string): Promise<AuthResponse> {
  const users = load<StoredUser>("users");
  const cleanEmail = email.trim().toLowerCase();
  if (users.some((u) => u.email === cleanEmail)) {
    throw new OfflineError(409, "An account with this e-mail already exists. Please log in.");
  }
  if (password.length < 8) throw new OfflineError(400, "The password needs at least 8 characters.");
  const user = { id: nextId(users), name: name.trim(), email: cleanEmail, password: scramble(password) };
  store("users", [...users, user]);
  return { token: tokenFor(user), user: publicUser(user) };
}

export async function login(email: string, password: string): Promise<AuthResponse> {
  const user = load<StoredUser>("users").find((u) => u.email === email.trim().toLowerCase());
  if (!user || user.password !== scramble(password)) throw new OfflineError(401, "Wrong e-mail or password.");
  return { token: tokenFor(user), user: publicUser(user) };
}

export async function getMe(token: string | null): Promise<{ user: User }> {
  return { user: publicUser(currentUser(token)) };
}

// farm check (POST /recommend)

export async function postRecommend(token: string | null, body: RecommendRequest): Promise<RecommendResponse> {
  const user = currentUser(token);
  const { point, km, warning } = await locate(body.lat, body.lon);
  const rule = await cropRule(body.crop);
  const lang: Lang = body.lang === "ar" ? "ar" : "en";
  const fc = point.forecast;

  // the back end says "saved answer" when the same check was already made for this forecast
  const { model_version } = await getCheckData();
  const key = [point.point_id, fc.target_month, body.crop, body.irrigated, lang, model_version].join("|");
  const seen = load<string>("answered");
  const cached = seen.includes(key);
  if (!cached) store("answered", [...seen, key]);

  const result: RecommendResponse = {
    point: { point_id: point.point_id, name: point.name, district: point.district,
             district_code: point.district_code, distance_km: km },
    forecast: { target_month: fc.target_month, level: fc.level, z_score: fc.z_score,
                ndvi_pred: fc.ndvi_pred, ndvi_normal: fc.ndvi_normal, drivers: fc.drivers[lang] },
    similar_seasons: { stressed: point.similar.stressed, total: point.similar.items.length, items: point.similar.items },
    recommendation: buildAdvice(point, rule, body.crop, body.irrigated, lang),
    source: "fallback",
    cached,
    warning,
  };

  // save it in the history
  const checks = load<StoredCheck>("checks");
  store("checks", [...checks, {
    id: nextId(checks), user_id: user.id, created_at: new Date().toISOString(), lat: body.lat, lon: body.lon,
    crop: body.crop, irrigated: body.irrigated, lang, point_id: point.point_id, district: point.district,
    target_month: fc.target_month, level: fc.level, result,
  }]);
  return result;
}

// my farms

async function farmJson(f: StoredFarm): Promise<Farm> {
  const { point, km, warning } = await locate(f.lat, f.lon);
  return {
    id: f.id, name: f.name, lat: f.lat, lon: f.lon, crop: f.crop, irrigated: f.irrigated,
    point: { point_id: point.point_id, district: point.district, distance_km: km },
    warning,
    forecast: { target_month: point.forecast.target_month, level: point.forecast.level, z_score: point.forecast.z_score },
  };
}

async function checkFarm(f: FarmInput): Promise<void> {
  await locate(f.lat, f.lon);   // error if outside Lebanon
  await cropRule(f.crop);       // error if the crop is unknown
}

export async function getFarms(token: string | null): Promise<{ farms: Farm[] }> {
  const user = currentUser(token);
  const mine = load<StoredFarm>("farms").filter((f) => f.user_id === user.id);
  return { farms: await Promise.all(mine.map(farmJson)) };
}

export async function addFarm(token: string | null, farm: FarmInput): Promise<Farm> {
  const user = currentUser(token);
  await checkFarm(farm);
  const farms = load<StoredFarm>("farms");
  if (farms.filter((f) => f.user_id === user.id).length >= 50) throw new OfflineError(400, "You can save at most 50 farms.");
  const saved = { ...farm, name: farm.name.trim(), id: nextId(farms), user_id: user.id };
  store("farms", [...farms, saved]);
  return farmJson(saved);
}

export async function updateFarm(token: string | null, id: number, farm: FarmInput): Promise<Farm> {
  const user = currentUser(token);
  const farms = load<StoredFarm>("farms");
  if (!farms.some((f) => f.id === id && f.user_id === user.id)) throw new OfflineError(404, "Farm not found");
  await checkFarm(farm);
  const saved = { ...farm, name: farm.name.trim(), id, user_id: user.id };
  store("farms", farms.map((f) => (f.id === id ? saved : f)));
  return farmJson(saved);
}

export async function deleteFarm(token: string | null, id: number): Promise<void> {
  const user = currentUser(token);
  const farms = load<StoredFarm>("farms");
  if (!farms.some((f) => f.id === id && f.user_id === user.id)) throw new OfflineError(404, "Farm not found");
  store("farms", farms.filter((f) => f.id !== id));
}

// my history

function summary(c: StoredCheck): HistoryItem {
  return {
    id: c.id, created_at: c.created_at, lat: c.lat, lon: c.lon, crop: c.crop, irrigated: c.irrigated,
    lang: c.lang, point_id: c.point_id, district: c.district, target_month: c.target_month, level: c.level,
    summary: c.result.recommendation?.summary ?? null, source: c.result.source ?? null,
  };
}

export async function getHistory(token: string | null): Promise<{ total: number; items: HistoryItem[] }> {
  const user = currentUser(token);
  const mine = load<StoredCheck>("checks").filter((c) => c.user_id === user.id)
    .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id);   // newest first
  return { total: mine.length, items: mine.slice(0, 200).map(summary) };
}

export async function getHistoryItem(token: string | null, id: number): Promise<HistoryDetail> {
  const user = currentUser(token);
  const c = load<StoredCheck>("checks").find((x) => x.id === id && x.user_id === user.id);
  if (!c) throw new OfflineError(404, "History entry not found");
  return { ...summary(c), result: c.result };
}

export async function deleteHistoryItem(token: string | null, id: number): Promise<void> {
  const user = currentUser(token);
  const checks = load<StoredCheck>("checks");
  if (!checks.some((c) => c.id === id && c.user_id === user.id)) throw new OfflineError(404, "History entry not found");
  store("checks", checks.filter((c) => c.id !== id));
}

export async function clearHistory(token: string | null): Promise<void> {
  const user = currentUser(token);
  store("checks", load<StoredCheck>("checks").filter((c) => c.user_id !== user.id));
}

// "Get advice" needs the AI, which lives on the server, so offline we can only say so.
export async function getQuestions(): Promise<never> {
  throw new OfflineError(503, "The advice assistant needs the Farm Alert server. It is not available in offline mode.");
}
