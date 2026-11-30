// Level colours (spec section 9), used everywhere: map, badges, charts.
import type { Level } from "./types";

export const LEVEL_COLOR: Record<Level, string> = {
  normal: "#2F5233",
  watch: "#C8811A",
  stress: "#A8432F",
};
export const NO_DATA_COLOR = "#B8BDB5";
export const DISTRICT_CODE_FIELD = "ADM2_PCODE";
export const DISTRICT_NAME_FIELD = "ADM2_EN";
export const DISTRICT_NAME_AR_FIELD = "ADM2_AR";
export const LEBANON_CENTER: [number, number] = [33.9, 35.85];

export function levelColor(level: Level | null | undefined): string {
  return level ? LEVEL_COLOR[level] : NO_DATA_COLOR;
}

/** "2026-10" -> "Oct 2026" (or the Arabic month name). */
export function formatMonth(month: string, lang: string): string {
  const [y, m] = month.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, 1)).toLocaleDateString(lang === "ar" ? "ar-LB" : "en-GB", {
    month: "short", year: "numeric", timeZone: "UTC",
  });
}
