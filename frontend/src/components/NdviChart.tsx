// =====================================================================================
// NdviChart.tsx - THE GREENNESS (NDVI) LINE CHART (district page + under a farm result).
//
//   dark line         = the real greenness, month by month (from the satellite)
//   grey dashed line  = the normal greenness for each month
//   coloured dot      = the forecast for next month (in the colour of its level)
// =====================================================================================
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useTranslation } from "react-i18next";
import { formatMonth, levelColor } from "../levels";
import type { Level } from "../types";

// One month on the chart.
export interface NdviRow { month: string; ndvi: number | null; normal: number | null; forecast?: number | null }

interface Props {
  rows: NdviRow[];                                                                       // past months
  forecast?: { month: string; ndvi: number; normal: number; level: Level } | null;     // next month (optional)
  ndviLabel?: string;                                                                    // name of the dark line
}

export default function NdviChart({ rows, forecast, ndviLabel }: Props) {
  const { t, i18n } = useTranslation();
  const formatMonthLabel = (m: string) => formatMonth(m, i18n.language);

  // Copy the rows, then add the forecast month at the end.
  const data: NdviRow[] = rows.map((r) => ({ ...r }));
  if (forecast) {
    // the forecast line starts at the last real month, so the two lines are connected
    if (data.length) data[data.length - 1].forecast = data[data.length - 1].ndvi;
    data.push({ month: forecast.month, ndvi: null, normal: forecast.normal, forecast: forecast.ndvi });
  }

  return (
    <div dir="ltr" style={{ width: "100%", height: 280 }}>
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
          <CartesianGrid stroke="#e4e3df" vertical={false} />
          <XAxis dataKey="month" tickFormatter={formatMonthLabel} tick={{ fontSize: 11 }} minTickGap={24} />
          <YAxis domain={["auto", "auto"]} tick={{ fontSize: 11 }} />
          {/* box shown when the mouse is over a month: values with 3 decimals */}
          <Tooltip labelFormatter={(m) => formatMonthLabel(String(m))}
                   formatter={(v) => (typeof v === "number" ? v.toFixed(3) : v)} />
          <Legend wrapperStyle={{ fontSize: 12 }} />

          {/* grey dashed: normal */}
          <Line isAnimationActive={false} dataKey="normal" name={t("district.normal")} stroke="#52514e"
                strokeDasharray="4 4" dot={false} strokeWidth={1.5} connectNulls />
          {/* dark: real greenness */}
          <Line isAnimationActive={false} dataKey="ndvi" name={ndviLabel ?? t("district.ndvi")} stroke="#1f2a20"
                dot={false} strokeWidth={2} />
          {/* coloured: forecast */}
          {forecast && (
            <Line isAnimationActive={false} dataKey="forecast" name={t("check.forecast")} stroke={levelColor(forecast.level)}
                  strokeWidth={2} strokeDasharray="2 3"
                  dot={{ r: 5, fill: levelColor(forecast.level), stroke: "#fff", strokeWidth: 2 }} />
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
