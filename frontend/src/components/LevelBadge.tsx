import { useTranslation } from "react-i18next";
import { levelColor } from "../levels";
import type { Level } from "../types";

/** Coloured pill with the level name (colour + text, never colour alone). */
export default function LevelBadge({ level, large = false }: { level: Level | null | undefined; large?: boolean }) {
  const { t } = useTranslation();
  return (
    <span
      data-testid="level-badge"
      className={`inline-flex items-center gap-1.5 rounded-full font-semibold text-white ${large ? "px-4 py-1.5 text-lg" : "px-2.5 py-0.5 text-sm"}`}
      style={{ backgroundColor: levelColor(level) }}
    >
      <span aria-hidden>{level === "stress" ? "▲" : level === "watch" ? "●" : level === "normal" ? "✓" : "–"}</span>
      {t(`level.${level ?? "nodata"}`)}
    </span>
  );
}
