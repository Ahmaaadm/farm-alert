// =====================================================================================
// StatCard.tsx - A WHITE BOX WITH ONE BIG NUMBER, an icon and a coloured line on top.
// Used for the 4 numbers at the top of the map, district, farms and history pages.
// Example:   <StatCard label="In stress" value="12%" icon="alert" color="#A8432F" />
// =====================================================================================
import type { ReactNode } from "react";
import Icon from "./Icon";

interface Props {
  label: string;        // small text above the number
  value: ReactNode;     // the big number
  hint?: ReactNode;     // optional small text under the number
  icon: string;         // icon name (see Icon.tsx)
  color: string;        // colour of the number, icon and top line
}

export default function StatCard({ label, value, hint, icon, color }: Props) {
  return (
    <div className="card relative overflow-hidden">
      {/* coloured line on top */}
      <div className="absolute inset-x-0 top-0 h-1" style={{ background: color }} />
      <div className="flex items-start gap-3">
        {/* icon on a light square of the same colour ("1A" = 10% opacity) */}
        <div className="rounded-xl p-2.5" style={{ background: `${color}1A`, color }}>
          <Icon name={icon} size={22} />
        </div>
        <div className="min-w-0">
          <div className="text-sm text-black/60">{label}</div>
          <div className="text-3xl font-bold leading-tight" style={{ color }}>{value}</div>
          {hint && <div className="text-xs text-black/50 mt-0.5 leading-snug">{hint}</div>}
        </div>
      </div>
    </div>
  );
}
