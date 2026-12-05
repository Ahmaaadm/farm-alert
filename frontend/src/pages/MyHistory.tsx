// =====================================================================================
// MyHistory.tsx - "HISTORY"   (address: /history, logged-in users only)
//
// Every farm check the user makes is saved with its full result (forecasts change each
// month, so the user can see exactly what they were told and when).
//
// From top to bottom:
//   1. title + "Clear history" button
//   2. 4 numbers: number of checks, and how many were stress / watch / normal
//   3. LEFT : the list of past checks (newest first); click one to see it
//      RIGHT: the saved result of the selected check, with "Check again" and "Delete"
//
// Server requests: GET /history, GET /history/<id>, DELETE /history/<id>, DELETE /history.
// =====================================================================================
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { clearHistory, deleteHistoryItem, getHistory, getHistoryItem } from "../api/client";
import Icon from "../components/Icon";
import LevelBadge from "../components/LevelBadge";
import ResultCard from "../components/ResultCard";
import StatCard from "../components/StatCard";
import { ErrorBox, Loading } from "../components/Status";
import { formatMonth, LEVEL_COLOR, levelColor } from "../levels";
import { checkLink } from "./MyFarms";

/** A date and time like "12 Nov 2026, 14:05" in the page language. */
function when(iso: string, lang: string): string {
  const locale = lang === "ar" ? "ar-LB" : "en-GB";
  return new Date(iso).toLocaleString(locale,
    { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export default function MyHistory() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const queryClient = useQueryClient();

  // ---------- the list of past checks
  const hist = useQuery({ queryKey: ["history"], queryFn: getHistory });
  const items = hist.data?.items ?? [];

  // ---------- the selected check (the newest one until the user clicks another)
  const [selected, setSelected] = useState<number | null>(null);
  const current = selected ?? items[0]?.id ?? null;
  const detail = useQuery({
    queryKey: ["history", current],
    queryFn: () => getHistoryItem(current!),
    enabled: current != null,
  });

  // ---------- delete one check / clear all; then reload the list
  const reload = () => queryClient.invalidateQueries({ queryKey: ["history"] });
  const afterDelete = () => {
    setSelected(null);
    reload();
  };
  const remove = useMutation({ mutationFn: deleteHistoryItem, onSuccess: afterDelete });
  const clear = useMutation({ mutationFn: clearHistory, onSuccess: afterDelete });

  const confirmAndClear = () => {
    if (window.confirm(t("history.confirmClear"))) clear.mutate();
  };
  const confirmAndDelete = (id: number) => {
    if (window.confirm(t("history.confirmDelete"))) remove.mutate(id);
  };

  const count = (level: string) => items.filter((i) => i.level === level).length;

  return (
    <div className="space-y-5">
      {/* ---------- 1. title + "Clear history" */}
      <div className="flex flex-wrap items-end gap-3">
        <div className="me-auto">
          <h1 className="text-2xl lg:text-3xl font-bold text-ink">{t("history.title")}</h1>
          <p className="text-black/60 mt-1">{t("history.subtitle")}</p>
        </div>
        {items.length > 0 && (
          <button className="btn !py-2 text-sm border border-stress/30 text-stress hover:bg-stress/5"
                  onClick={confirmAndClear}>
            {t("history.clear")}
          </button>
        )}
      </div>

      {/* ---------- 2. the 4 numbers */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label={t("history.total")} value={hist.data?.total ?? 0} icon="chart" color="#2a78d6"
                  hint={items[0] ? `${t("history.last")}: ${when(items[0].created_at, lang)}` : undefined} />
        <StatCard label={t("level.stress")} value={count("stress")} icon="alert" color={LEVEL_COLOR.stress} />
        <StatCard label={t("level.watch")} value={count("watch")} icon="eye" color={LEVEL_COLOR.watch} />
        <StatCard label={t("level.normal")} value={count("normal")} icon="check" color={LEVEL_COLOR.normal} />
      </div>

      {hist.isLoading && <Loading />}
      {hist.isError && <ErrorBox error={hist.error} />}

      {/* no checks yet: a button to go to "Check my farm" */}
      {hist.data && items.length === 0 && (
        <div className="card text-center py-14">
          <span className="mx-auto mb-3 grid place-items-center h-14 w-14 rounded-2xl bg-brand-light text-brand"><Icon name="chart" size={28} /></span>
          <p className="text-black/60">{t("history.empty")}</p>
          <Link to="/check" className="btn-primary mt-4">{t("nav.check")}</Link>
        </div>
      )}

      {items.length > 0 && (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          {/* ---------- 3a. LEFT: list of past checks (the selected one is highlighted) */}
          <section className="card !p-2 self-start">
            <ul className="divide-y divide-black/5">
              {items.map((it) => {
                const active = it.id === current;
                return (
                  <li key={it.id} data-testid="history-item">
                    <button onClick={() => setSelected(it.id)}
                            className={`w-full text-start rounded-xl px-3 py-3 transition ${active ? "bg-brand-light ring-1 ring-brand/20" : "hover:bg-black/[0.03]"}`}>
                      <div className="flex items-center gap-3">
                        {/* small coloured bar = level of that check */}
                        <span className="h-9 w-1.5 rounded-full shrink-0" style={{ background: levelColor(it.level) }} />
                        <span className="min-w-0 me-auto">
                          <span className="block font-medium truncate">
                            {it.district ?? it.point_id} · {t(`crops.${it.crop}`, { defaultValue: it.crop })}
                            <span className="text-black/45 font-normal"> · {it.irrigated ? t("farms.irrigatedShort") : t("farms.rainfed")}</span>
                          </span>
                          <span className="block text-xs text-black/50">
                            {when(it.created_at, lang)} · {t("common.forecastFor")} {formatMonth(it.target_month, lang)}
                          </span>
                        </span>
                        <LevelBadge level={it.level} />
                      </div>
                      {it.summary && <p className="text-sm text-black/65 mt-1.5 ps-[18px] line-clamp-2">{it.summary}</p>}
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>

          {/* ---------- 3b. RIGHT: the saved result of the selected check */}
          <section className="space-y-3">
            {detail.isLoading && <Loading />}
            {detail.isError && <ErrorBox error={detail.error} />}
            {detail.data && (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm text-black/60 me-auto inline-flex items-center gap-1.5">
                    <Icon name="chart" size={16} />{t("history.savedOn")} {when(detail.data.created_at, lang)}
                  </span>
                  {/* "Check again": the same farm with today's forecast */}
                  <Link to={checkLink({ name: "", lat: detail.data.lat, lon: detail.data.lon, crop: detail.data.crop,
                                        irrigated: detail.data.irrigated })} className="btn-primary !py-1.5 text-sm">
                    <Icon name="spark" size={16} />{t("history.again")}
                  </Link>
                  <button className="btn !py-1.5 text-sm border border-stress/30 text-stress hover:bg-stress/5"
                          onClick={() => confirmAndDelete(detail.data.id)}>
                    {t("farms.delete")}
                  </button>
                </div>
                {/* the result exactly as it was shown then ("cached: false" hides the "saved answer" note) */}
                <ResultCard data={{ ...detail.data.result, cached: false }} />
              </>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
