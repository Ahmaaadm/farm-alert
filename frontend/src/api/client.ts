// All the requests the website makes are in this file.
//
// Pages never talk to the server directly, they call the small functions at the bottom
// (getMap, postRecommend, ...).
//
// Two ways to run:
// - with the Flask back end: requests go to VITE_API_URL (default http://localhost:5000/api)
// - without it: the answers come from offline.ts, which uses the data saved in public/data/
// We check once, when the page opens, whether the server answers.
import type {
  AskResponse, AuthResponse, DistrictResponse, Farm, FarmInput, HistoryDetail, HistoryItem, MapResponse, Meta, PointResponse,
  QuestionList, RecommendRequest, RecommendResponse, User,
} from "../types";
import * as offline from "./offline";

export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:5000/api";

// An error from the server, with its status code (401 = not logged in, 404 = not found...)
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

// server or offline?

let serverCheck: Promise<boolean> | null = null;

// true if the Flask server answers (we only ask once, and wait at most 4 seconds)
export function serverIsUp(): Promise<boolean> {
  serverCheck ??= fetch(`${API_URL}/meta`, { signal: AbortSignal.timeout(4000) })
    .then(async (res) => res.ok && "latest_target_month" in (await res.json()))
    .catch(() => false);
  return serverCheck;
}

// login token (saved in the browser)

const TOKEN_KEY = "dw_token";

export function getToken(): string | null {
  try {
    return globalThis.localStorage?.getItem(TOKEN_KEY) ?? null;
  } catch {
    return null;   // storage blocked (private mode for example)
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) globalThis.localStorage?.setItem(TOKEN_KEY, token);
    else globalThis.localStorage?.removeItem(TOKEN_KEY);
  } catch { /* storage unavailable: you stay logged in for this tab only */ }
}

// AuthProvider gives us a function to call when the login is no longer valid
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: (() => void) | null): void {
  onUnauthorized = fn;
}

// sending a request

// Sends one request to the Flask server and returns its JSON answer.
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Is the back end running?");
  }
  if (res.status === 204) return undefined as T;   // 204 = done, nothing to send back
  const body = await res.json().catch(() => ({}));
  if (res.status === 401 && token && onUnauthorized) onUnauthorized();   // token expired, log out
  if (!res.ok) throw new ApiError(res.status, body.error ?? `Request failed (${res.status})`);
  return body as T;
}

// Uses the server if it's running, otherwise the offline version.
async function either<T>(fromServer: () => Promise<T>, fromOffline: () => Promise<T>): Promise<T> {
  if (await serverIsUp()) return fromServer();
  try {
    return await fromOffline();
  } catch (err) {
    // same as the server: a refused login token logs the user out
    if (err instanceof offline.OfflineError && err.status === 401 && getToken() && onUnauthorized) onUnauthorized();
    throw err;
  }
}

// options for a request that sends JSON (POST / PUT)
const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

// public data (no login needed)

export const getMeta = () => either(() => request<Meta>("/meta"), offline.getMeta);

export const getMap = (month?: string) =>
  either(() => request<MapResponse>(`/map${month ? `?month=${month}` : ""}`), () => offline.getMap(month));

export const getDistrict = (code: string) =>
  either(() => request<DistrictResponse>(`/districts/${encodeURIComponent(code)}`), () => offline.getDistrict(code));

export const getPoint = (id: string) =>
  either(() => request<PointResponse>(`/points/${encodeURIComponent(id)}`), () => offline.getPoint(id));

// farm check (needs login)

export const postRecommend = (body: RecommendRequest) =>
  either(() => request<RecommendResponse>("/recommend", json("POST", body)),
         () => offline.postRecommend(getToken(), body));

// accounts

export const register = (name: string, email: string, password: string) =>
  either(() => request<AuthResponse>("/auth/register", json("POST", { name, email, password })),
         () => offline.register(name, email, password));

export const login = (email: string, password: string) =>
  either(() => request<AuthResponse>("/auth/login", json("POST", { email, password })),
         () => offline.login(email, password));

export const getMe = () => either(() => request<{ user: User }>("/auth/me"), () => offline.getMe(getToken()));

// my farms (needs login)

export const getFarms = () => either(() => request<{ farms: Farm[] }>("/farms"), () => offline.getFarms(getToken()));

export const addFarm = (farm: FarmInput) =>
  either(() => request<Farm>("/farms", json("POST", farm)), () => offline.addFarm(getToken(), farm));

export const updateFarm = (id: number, farm: FarmInput) =>
  either(() => request<Farm>(`/farms/${id}`, json("PUT", farm)), () => offline.updateFarm(getToken(), id, farm));

export const deleteFarm = (id: number) =>
  either(() => request<void>(`/farms/${id}`, { method: "DELETE" }), () => offline.deleteFarm(getToken(), id));

// my history (needs login)

export const getHistory = () =>
  either(() => request<{ total: number; items: HistoryItem[] }>("/history"), () => offline.getHistory(getToken()));

export const getHistoryItem = (id: number) =>
  either(() => request<HistoryDetail>(`/history/${id}`), () => offline.getHistoryItem(getToken(), id));

export const deleteHistoryItem = (id: number) =>
  either(() => request<void>(`/history/${id}`, { method: "DELETE" }), () => offline.deleteHistoryItem(getToken(), id));

export const clearHistory = () =>
  either(() => request<void>("/history", { method: "DELETE" }), () => offline.clearHistory(getToken()));

// get advice (needs login, and the server: the AI is not in the offline version)

export const getQuestions = () =>
  either(() => request<QuestionList>("/ask"), offline.getQuestions);

export const askQuestion = (question: string, lang: string) =>
  either(() => request<AskResponse>("/ask", json("POST", { question, lang })), offline.getQuestions);
