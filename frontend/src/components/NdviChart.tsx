import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useTranslation } from "react-i18next";
import { formatMonth, levelColor } from "../levels";
import type { Level } from "../types";

export interface NdviRow { month: string; ndvi: number | null; normal: number | null; forecast?: number | null }

interface Props {
  rows: NdviRow[];
  forecast?: { month: string; ndvi: number; normal: number; level: Level } | null;
  ndviLabel?: string;
}

/** NDVI (actual) vs. normal, plus the forecast point for next month. */
export default function NdviChart({ rows, forecast, ndviLabel }: Props) {
  const { t, i18n } = useTranslation();
  const data: NdviRow[] = rows.map((r) => ({ ...r }));
  if (forecast) {
    if (data.length) data[data.length - 1].forecast = data[data.length - 1].ndvi;   // connect the line
    data.push({ month: forecast.month, ndvi: null, normal: forecast.normal, forecast: forecast.ndvi });
  }
  const fmt = (m: string) => formatMonth(m, i18n.language);
  return (
    <div dir="ltr" style={{ width: "100%", height: 280 }}>
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
          <CartesianGrid stroke="#e4e3df" vertical={false} />
          <XAxis dataKey="month" tickFormatter={fmt} tick={{ fontSize: 11 }} minTickGap={24} />
          <YAxis domain={["auto", "auto"]} tick={{ fontSize: 11 }} />
          <Tooltip labelFormatter={(m) => fmt(String(m))} formatter={(v) => (typeof v === "number" ? v.toFixed(3) : v)} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line isAnimationActive={false} dataKey="normal" name={t("district.normal")} stroke="#52514e" strokeDasharray="4 4" dot={false} strokeWidth={1.5} connectNulls />
          <Line isAnimationActive={false} dataKey="ndvi" name={ndviLabel ?? t("district.ndvi")} stroke="#1f2a20" dot={false} strokeWidth={2} />
          {forecast && (
            <Line isAnimationActive={false} dataKey="forecast" name={t("check.forecast")} stroke={levelColor(forecast.level)} strokeWidth={2}
                  strokeDasharray="2 3" dot={{ r: 5, fill: levelColor(forecast.level), stroke: "#fff", strokeWidth: 2 }} />
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
