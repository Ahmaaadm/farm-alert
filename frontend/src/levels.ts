// =====================================================================================
// levels.ts - SHARED SETTINGS AND SMALL HELPERS used by many files:
//   - the colour of each level (map, badges, charts all use the same colours)
//   - the names of the fields inside the district map file (GeoJSON)
//   - the centre of Lebanon for the maps
//   - formatMonth(): turns "2026-10" into "Oct 2026"
// =====================================================================================
import type { Level } from "./types";

// Colour of each level: green = normal, orange = watch, red = stress.
export const LEVEL_COLOR: Record<Level, string> = {
  normal: "#2F5233",
  watch: "#C8811A",
  stress: "#A8432F",
};

// Grey: used when there is no data (for example a district with no monitored points).
export const NO_DATA_COLOR = "#B8BDB5";

// Field names inside public/lebanon_districts.geojson (the district shapes).
export const DISTRICT_CODE_FIELD = "ADM2_PCODE";   // e.g. "LB44"
export const DISTRICT_NAME_FIELD = "ADM2_EN";      // English name
export const DISTRICT_NAME_AR_FIELD = "ADM2_AR";   // Arabic name

// Where the maps start: the middle of Lebanon [latitude, longitude].
export const LEBANON_CENTER: [number, number] = [33.9, 35.85];

/** The colour of a level, or grey when there is no level. */
export function levelColor(level: Level | null | undefined): string {
  if (!level) return NO_DATA_COLOR;
  return LEVEL_COLOR[level];
}

/** "2026-10" -> "Oct 2026" (or the Arabic month name when the page is in Arabic). */
export function formatMonth(month: string, lang: string): string {
  const [year, monthNumber] = month.split("-").map(Number);
  const date = new Date(Date.UTC(year, monthNumber - 1, 1));
  const locale = lang === "ar" ? "ar-LB" : "en-GB";
  return date.toLocaleDateString(locale, { month: "short", year: "numeric", timeZone: "UTC" });
}
