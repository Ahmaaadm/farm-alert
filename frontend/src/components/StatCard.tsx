import type { ReactNode } from "react";
import Icon from "./Icon";

/** A headline number with an icon and a coloured accent. */
export default function StatCard({ label, value, hint, icon, color }: {
  label: string; value: ReactNode; hint?: ReactNode; icon: string; color: string;
}) {
  return (
    <div className="card relative overflow-hidden">
      <div className="absolute inset-x-0 top-0 h-1" style={{ background: color }} />
      <div className="flex items-start gap-3">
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
