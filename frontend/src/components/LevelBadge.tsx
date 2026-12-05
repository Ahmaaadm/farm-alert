// =====================================================================================
// LevelBadge.tsx - THE COLOURED PILL that shows a level:  ▲ Stress   ● Watch   ✓ Normal
// It always shows a symbol + the word (never colour alone), so colour-blind users can read it.
// Usage:   <LevelBadge level="stress" />    or bigger:   <LevelBadge level="stress" large />
// =====================================================================================
import { useTranslation } from "react-i18next";
import { levelColor } from "../levels";
import type { Level } from "../types";

// The small symbol in front of each level's name.
const SYMBOL: Record<Level, string> = { stress: "▲", watch: "●", normal: "✓" };

interface Props {
  level: Level | null | undefined;   // null/undefined = "No data" (grey)
  large?: boolean;
}

export default function LevelBadge({ level, large = false }: Props) {
  const { t } = useTranslation();
  const size = large ? "px-4 py-1.5 text-lg" : "px-2.5 py-0.5 text-sm";
  return (
    <span
      data-testid="level-badge"
      className={`inline-flex items-center gap-1.5 rounded-full font-semibold text-white ${size}`}
      style={{ backgroundColor: levelColor(level) }}
    >
      <span aria-hidden>{level ? SYMBOL[level] : "–"}</span>
      {t(`level.${level ?? "nodata"}`)}
    </span>
  );
}
