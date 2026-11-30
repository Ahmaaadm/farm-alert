import { Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useTranslation } from "react-i18next";
import { formatMonth } from "../levels";

export interface RainRow { month: string; rain: number | null; normal: number | null }

/** Monthly rain (bars) vs. normal monthly rain (line). */
export default function RainChart({ rows }: { rows: RainRow[] }) {
  const { t, i18n } = useTranslation();
  const fmt = (m: string) => formatMonth(m, i18n.language);
  return (
    <div dir="ltr" style={{ width: "100%", height: 260 }}>
      <ResponsiveContainer>
        <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
          <CartesianGrid stroke="#e4e3df" vertical={false} />
          <XAxis dataKey="month" tickFormatter={fmt} tick={{ fontSize: 11 }} minTickGap={24} />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip labelFormatter={(m) => fmt(String(m))} formatter={(v) => (typeof v === "number" ? `${v.toFixed(1)} mm` : v)} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Bar isAnimationActive={false} dataKey="rain" name={t("district.rain")} fill="#2a78d6" radius={[3, 3, 0, 0]} />
          <Line isAnimationActive={false} dataKey="normal" name={t("district.normal")} stroke="#52514e" strokeDasharray="4 4" dot={false} strokeWidth={1.5} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
