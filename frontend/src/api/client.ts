// =====================================================================================
// api/client.ts - EVERY REQUEST TO THE SERVER (the Flask back end) IS IN THIS FILE.
//
// Pages never call the server directly; they call one of the small functions at the
// bottom of this file, e.g.  getMap("2026-10")  or  postRecommend({...}).
// The server address comes from VITE_API_URL in .env (default http://localhost:5000/api).
// If the user is logged in, the login token is sent as "Authorization: Bearer <token>".
// =====================================================================================
import type {
  AuthResponse, DistrictResponse, Farm, FarmInput, HistoryDetail, HistoryItem, MapResponse, Meta, PointResponse,
  RecommendRequest, RecommendResponse, User,
} from "../types";

export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:5000/api";

/** An error from the server, with its HTTP status (401 = not logged in, 404 = not found, ...). */
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

// ---------------------------------------------------------------- the login token (saved in the browser)
const TOKEN_KEY = "dw_token";

export function getToken(): string | null {
  try {
    return globalThis.localStorage?.getItem(TOKEN_KEY) ?? null;
  } catch {
    return null;   // browser storage is blocked (e.g. private mode)
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) globalThis.localStorage?.setItem(TOKEN_KEY, token);
    else globalThis.localStorage?.removeItem(TOKEN_KEY);
  } catch { /* storage unavailable: stay logged in for this page only */ }
}

// Called when the server says the token is no longer valid (set by AuthProvider).
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: (() => void) | null): void {
  onUnauthorized = fn;
}

// ---------------------------------------------------------------- the one function that talks to the server
/** Sends a request to the server and returns its JSON answer (or throws an ApiError). */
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
  if (res.status === 204) return undefined as T;           // 204 = done, nothing to return
  const body = await res.json().catch(() => ({}));
  if (res.status === 401 && token && onUnauthorized) onUnauthorized();   // token expired -> log out
  if (!res.ok) throw new ApiError(res.status, body.error ?? `Request failed (${res.status})`);
  return body as T;
}

/** Options for a request that sends JSON data (POST / PUT). */
const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

// ---------------------------------------------------------------- public data (no login needed)
export const getMeta = () => request<Meta>("/meta");                       // months + crop list
export const getMap = (month?: string) => request<MapResponse>(`/map${month ? `?month=${month}` : ""}`);
export const getDistrict = (code: string) => request<DistrictResponse>(`/districts/${encodeURIComponent(code)}`);
export const getPoint = (id: string) => request<PointResponse>(`/points/${encodeURIComponent(id)}`);

// ---------------------------------------------------------------- farm check (needs login)
export const postRecommend = (body: RecommendRequest) => request<RecommendResponse>("/recommend", json("POST", body));

// ---------------------------------------------------------------- accounts
export const register = (name: string, email: string, password: string) =>
  request<AuthResponse>("/auth/register", json("POST", { name, email, password }));
export const login = (email: string, password: string) =>
  request<AuthResponse>("/auth/login", json("POST", { email, password }));
export const getMe = () => request<{ user: User }>("/auth/me");

// ---------------------------------------------------------------- my farms (needs login)
export const getFarms = () => request<{ farms: Farm[] }>("/farms");
export const addFarm = (farm: FarmInput) => request<Farm>("/farms", json("POST", farm));
export const updateFarm = (id: number, farm: FarmInput) => request<Farm>(`/farms/${id}`, json("PUT", farm));
export const deleteFarm = (id: number) => request<void>(`/farms/${id}`, { method: "DELETE" });

// ---------------------------------------------------------------- my history (needs login)
export const getHistory = () => request<{ total: number; items: HistoryItem[] }>("/history");
export const getHistoryItem = (id: number) => request<HistoryDetail>(`/history/${id}`);
export const deleteHistoryItem = (id: number) => request<void>(`/history/${id}`, { method: "DELETE" });
export const clearHistory = () => request<void>("/history", { method: "DELETE" });
