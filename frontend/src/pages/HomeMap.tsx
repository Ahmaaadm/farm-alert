// =====================================================================================
// HomeMap.tsx - THE HOME PAGE: NATIONAL MAP   (address: /)
//
// From top to bottom:
//   1. title + the "Forecast for" month list (latest month by default)
//   2. 4 numbers: % of points in stress, in watch, normal, and districts at risk
//   3. the map of districts (click one to open it) + the ranking list on the right
//      (districts sorted from most stressed to least)
//
// Server requests: GET /meta (list of months) and GET /map?month=... (the levels).
// =====================================================================================
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getMap, getMeta } from "../api/client";
import DistrictMap from "../components/DistrictMap";
import Icon from "../components/Icon";
import LevelBadge from "../components/LevelBadge";
import StatCard from "../components/StatCard";
import { ErrorBox, Loading } from "../components/Status";
import { formatMonth, LEVEL_COLOR } from "../levels";
import type { DistrictMapItem } from "../types";

/** One row of the ranking: name, number of points, level, and a bar split into red/orange/green. */
function DistrictRow({ d }: { d: DistrictMapItem }) {
  const { t } = useTranslation();
  const stress = d.pct_stress ?? 0;
  const watch = d.pct_watch ?? 0;
  const normal = d.pct_normal ?? 0;
  return (
    <Link to={`/district/${d.code}`} className="block rounded-xl px-3 py-2.5 hover:bg-brand-light transition">
      <div className="flex items-center gap-2">
        <span className="font-medium truncate me-auto">{d.name}</span>
        <span className="text-xs text-black/50">{d.n_points} {t("home.points")}</span>
        <LevelBadge level={d.level} />
      </div>
      {/* the bar: each part is as wide as its percentage */}
      <div className="mt-1.5 flex h-2 overflow-hidden rounded-full bg-black/5" dir="ltr"
           title={`${t("level.stress")} ${stress}% · ${t("level.watch")} ${watch}% · ${t("level.normal")} ${normal}%`}>
        <div style={{ width: `${stress}%`, background: LEVEL_COLOR.stress }} />
        <div style={{ width: `${watch}%`, background: LEVEL_COLOR.watch }} />
        <div style={{ width: `${normal}%`, background: LEVEL_COLOR.normal, opacity: 0.55 }} />
      </div>
    </Link>
  );
}

/** Most stressed districts first; when equal, the one with more "watch" first. */
function sortByRisk(districts: DistrictMapItem[]): DistrictMapItem[] {
  return [...districts].sort((a, b) =>
    (b.pct_stress ?? 0) - (a.pct_stress ?? 0) || (b.pct_watch ?? 0) - (a.pct_watch ?? 0));
}

export default function HomeMap() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();

  // The chosen month. Until the user picks one, we show the latest month.
  const meta = useQuery({ queryKey: ["meta"], queryFn: getMeta });
  const [month, setMonth] = useState<string | undefined>();
  const selected = month ?? meta.data?.latest_target_month;

  // The levels of every district for that month.
  const map = useQuery({ queryKey: ["map", selected], queryFn: () => getMap(selected), enabled: !!selected });

  if (meta.isError) return <ErrorBox error={meta.error} />;
  if (meta.isLoading || !meta.data) return <Loading />;

  const months = [...meta.data.available_months].reverse();               // newest month first in the list
  const withData = (map.data?.districts ?? []).filter((d) => d.n_points > 0);   // districts with monitored points
  const ranked = sortByRisk(withData);
  const atRisk = withData.filter((d) => d.level === "watch" || d.level === "stress").length;
  const nat = map.data?.national;                                          // numbers for all of Lebanon
  // % normal = what is left after stress and watch (1 decimal, never below 0)
  const pctNormal = nat ? Math.max(0, Math.round((100 - nat.pct_stress - nat.pct_watch) * 10) / 10) : 0;

  return (
    <div className="space-y-5">
      {/* ---------- 1. title + month */}
      <div className="flex flex-wrap items-end gap-4">
        <div className="me-auto">
          <h1 className="text-2xl lg:text-3xl font-bold text-ink">{t("home.title")}</h1>
          <p className="text-black/60 mt-1">{t("home.subtitle")}</p>
        </div>
        <label className="text-sm">
          <span className="label">{t("common.forecastFor")}</span>
          <select className="input !mt-1 min-w-[180px] font-semibold" value={selected} onChange={(e) => setMonth(e.target.value)}>
            {months.map((m) => <option key={m} value={m}>{formatMonth(m, i18n.language)}</option>)}
          </select>
        </label>
      </div>

      {map.isError && <ErrorBox error={map.error} />}
      {map.isLoading && <Loading />}
      {map.data && nat && (
        <>
          {/* ---------- 2. the 4 numbers */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label={t("home.pctStress")} value={`${nat.pct_stress}%`} icon="alert" color={LEVEL_COLOR.stress}
                      hint={`${nat.n_points} ${t("home.points")}`} />
            <StatCard label={t("home.pctWatch")} value={`${nat.pct_watch}%`} icon="eye" color={LEVEL_COLOR.watch} />
            <StatCard label={t("home.pctNormal")} value={`${pctNormal}%`} icon="check" color={LEVEL_COLOR.normal} />
            <StatCard label={t("home.districtsAtRisk")} value={`${atRisk} / ${withData.length}`} icon="layers" color="#2a78d6"
                      hint={nat.top_districts.join(" · ") || t("home.none")} />
          </div>

          {/* ---------- 3. map (left) + ranking (right) */}
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
            <div className="card !p-3">
              <DistrictMap districts={map.data.districts} onSelect={(code) => navigate(`/district/${code}`)} height={620} />
              {/* legend under the map */}
              <div className="flex flex-wrap items-center gap-2 text-sm px-2 pt-3">
                <LevelBadge level="normal" /><LevelBadge level="watch" /><LevelBadge level="stress" /><LevelBadge level={null} />
                <span className="ms-auto inline-flex items-center gap-1 text-black/55"><Icon name="arrow" size={14} />{t("home.clickHint")}</span>
              </div>
            </div>
            <aside className="card !p-3 flex flex-col">
              <h2 className="card-title px-2 pt-1 !mb-1"><Icon name="layers" />{t("home.ranking")}</h2>
              <p className="px-2 text-xs text-black/50 mb-2">{formatMonth(map.data.target_month, i18n.language)}</p>
              <div className="flex-1 overflow-y-auto max-h-[600px] -mx-1 px-1 divide-y divide-black/5">
                {ranked.map((d) => <DistrictRow key={d.code} d={d} />)}
              </div>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
