// =====================================================================================
// RainChart.tsx - THE RAIN CHART on the district page.
//   blue bars         = the rain of each month (mm)
//   grey dashed line  = the normal rain for that month
// =====================================================================================
import { Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useTranslation } from "react-i18next";
import { formatMonth } from "../levels";

// One month on the chart.
export interface RainRow { month: string; rain: number | null; normal: number | null }

export default function RainChart({ rows }: { rows: RainRow[] }) {
  const { t, i18n } = useTranslation();
  const formatMonthLabel = (m: string) => formatMonth(m, i18n.language);

  return (
    <div dir="ltr" style={{ width: "100%", height: 260 }}>
      <ResponsiveContainer>
        <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
          <CartesianGrid stroke="#e4e3df" vertical={false} />
          <XAxis dataKey="month" tickFormatter={formatMonthLabel} tick={{ fontSize: 11 }} minTickGap={24} />
          <YAxis tick={{ fontSize: 11 }} />
          {/* box shown when the mouse is over a month: "12.3 mm" */}
          <Tooltip labelFormatter={(m) => formatMonthLabel(String(m))}
                   formatter={(v) => (typeof v === "number" ? `${v.toFixed(1)} mm` : v)} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Bar isAnimationActive={false} dataKey="rain" name={t("district.rain")} fill="#2a78d6" radius={[3, 3, 0, 0]} />
          <Line isAnimationActive={false} dataKey="normal" name={t("district.normal")} stroke="#52514e"
                strokeDasharray="4 4" dot={false} strokeWidth={1.5} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
