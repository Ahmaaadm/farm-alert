// =====================================================================================
// DistrictPage.tsx - ONE DISTRICT   (address: /district/LB44, opened from the map)
//
// From top to bottom:
//   1. header: district name, governorate, forecast month and the district level
//   2. 4 numbers: % points in stress, % in watch, number of points, rain of the last 12 months
//   3. "trend": one coloured box per month (the level of each past forecast)
//   4. two charts: greenness (NDVI) vs normal, and rain vs normal
//   5. table of the district's monitored points + a small map with them
//
// Server request: GET /districts/<code>
// =====================================================================================
import { useQuery } from "@tanstack/react-query";
import { CircleMarker, MapContainer, TileLayer, Tooltip } from "react-leaflet";
import { Link, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getDistrict } from "../api/client";
import Icon from "../components/Icon";
import LevelBadge from "../components/LevelBadge";
import NdviChart from "../components/NdviChart";
import RainChart from "../components/RainChart";
import StatCard from "../components/StatCard";
import { ErrorBox, Loading } from "../components/Status";
import { formatMonth, LEVEL_COLOR, levelColor } from "../levels";

/** Adds up a list of numbers. */
function sum(values: number[]): number {
  return values.reduce((total, v) => total + v, 0);
}

export default function DistrictPage() {
  const { code = "" } = useParams();   // "LB44" from the address
  const { t, i18n } = useTranslation();
  const q = useQuery({ queryKey: ["district", code], queryFn: () => getDistrict(code) });

  if (q.isError) return <ErrorBox error={q.error} />;
  if (q.isLoading || !q.data) return <Loading />;
  const d = q.data;

  // centre of the small map = the average position of the district's points
  const center: [number, number] = [
    sum(d.points.map((p) => p.lat)) / d.points.length,
    sum(d.points.map((p) => p.lon)) / d.points.length,
  ];

  // the latest forecast (last item of the trend) gives the district's current level
  const latest = d.trend[d.trend.length - 1];
  const color = levelColor(latest?.level);

  // rain of the last 12 months compared with normal, in % (e.g. -25% = 25% drier than normal)
  const last12 = d.history.slice(-12);
  const rain12 = sum(last12.map((h) => h.rain_mm ?? 0));
  const rainNorm12 = sum(last12.map((h) => h.rain_normal ?? 0));
  const rainPct = rainNorm12 ? Math.round(((rain12 - rainNorm12) / rainNorm12) * 100) : 0;

  return (
    <div className="space-y-5">
      <Link to="/" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">← {t("district.back")}</Link>

      {/* ---------- 1. header */}
      <div className="card relative overflow-hidden">
        <div className="absolute inset-y-0 start-0 w-1.5" style={{ background: color }} />
        <div className="flex flex-wrap items-center gap-4 ps-2">
          <span className="grid place-items-center h-12 w-12 rounded-2xl text-white" style={{ background: color }}>
            <Icon name="map" size={24} />
          </span>
          <div className="me-auto">
            <h1 className="text-2xl lg:text-3xl font-bold text-ink">{d.name}</h1>
            <p className="text-black/55">{d.governorate} · {t("common.forecastFor")} {formatMonth(d.target_month, i18n.language)}</p>
          </div>
          <LevelBadge level={latest?.level} large />
        </div>
      </div>

      {/* ---------- 2. the 4 numbers */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label={t("home.pctStress")} value={`${latest?.pct_stress ?? 0}%`} icon="alert" color={LEVEL_COLOR.stress} />
        <StatCard label={t("home.pctWatch")} value={`${latest?.pct_watch ?? 0}%`} icon="eye" color={LEVEL_COLOR.watch} />
        <StatCard label={t("district.points")} value={d.points.length} icon="pin" color={LEVEL_COLOR.normal} />
        <StatCard label={t("district.rain12")} value={`${rainPct > 0 ? "+" : ""}${rainPct}%`} icon="drop" color="#2a78d6"
                  hint={`${Math.round(rain12)} mm / ${t("district.normal")} ${Math.round(rainNorm12)} mm`} />
      </div>

      {/* ---------- 3. trend: one box per month, coloured by level (mouse over = details) */}
      <section className="card">
        <h2 className="card-title"><Icon name="layers" />{t("district.trend")}</h2>
        <div className="flex gap-1" dir="ltr">
          {d.trend.map((month) => (
            <div key={month.target_month} className="flex-1 h-8 rounded-md" style={{ background: levelColor(month.level) }}
                 title={`${formatMonth(month.target_month, i18n.language)}: ${t(`level.${month.level}`)} (${month.pct_stress}% / ${month.pct_watch}%)`} />
          ))}
        </div>
        {/* first and last month under the boxes */}
        <div className="flex justify-between text-xs text-black/45 mt-1.5" dir="ltr">
          <span>{d.trend[0] && formatMonth(d.trend[0].target_month, i18n.language)}</span>
          <span>{latest && formatMonth(latest.target_month, i18n.language)}</span>
        </div>
      </section>

      {/* ---------- 4. charts */}
      <div className="grid gap-5 lg:grid-cols-2">
        <section className="card">
          <h2 className="card-title"><Icon name="leaf" />{t("district.ndviTitle")}</h2>
          <NdviChart rows={d.history.map((h) => ({ month: h.month, ndvi: h.ndvi_mean, normal: h.ndvi_normal }))} />
        </section>
        <section className="card">
          <h2 className="card-title"><Icon name="drop" />{t("district.rainTitle")}</h2>
          <RainChart rows={d.history.map((h) => ({ month: h.month, rain: h.rain_mm, normal: h.rain_normal }))} />
        </section>
      </div>

      {/* ---------- 5. points table (left) + points map (right) */}
      <div className="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <section className="card overflow-x-auto">
          <h2 className="card-title"><Icon name="pin" />{t("district.points")} ({d.points.length})</h2>
          <table className="w-full text-sm">
            <thead><tr className="text-black/55 border-b border-black/5">
              <th className="text-start py-2">{t("district.point")}</th><th className="text-start">{t("district.level")}</th>
              <th className="text-end">{t("district.z")}</th></tr></thead>
            <tbody>{d.points.map((p) => (
              <tr key={p.point_id} className="border-b border-black/5 last:border-0 hover:bg-brand-light/60">
                <td className="py-2 font-medium">{p.name}</td><td><LevelBadge level={p.level} /></td>
                <td className="text-end tabular-nums">{p.z_score?.toFixed(2) ?? "–"}</td></tr>
            ))}</tbody>
          </table>
        </section>
        <section className="card !p-3">
          <div dir="ltr" className="rounded-xl overflow-hidden h-full min-h-[420px]">
            <MapContainer center={center} zoom={10} style={{ height: "100%", minHeight: 420 }}>
              <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                         url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
              {/* one dot per point, coloured by its level (mouse over = name, level, z) */}
              {d.points.map((p) => (
                <CircleMarker key={p.point_id} center={[p.lat, p.lon]} radius={8}
                              pathOptions={{ color: "#fff", weight: 2, fillColor: levelColor(p.level), fillOpacity: 1 }}>
                  <Tooltip>{p.name}: {t(`level.${p.level ?? "nodata"}`)} (z {p.z_score?.toFixed(2)})</Tooltip>
                </CircleMarker>
              ))}
            </MapContainer>
          </div>
        </section>
      </div>
    </div>
  );
}
