import { useTranslation } from "react-i18next";
import { formatMonth, levelColor } from "../levels";
import type { RecommendResponse } from "../types";
import Icon from "./Icon";
import LevelBadge from "./LevelBadge";

/** The recommendation: level, summary, why, evidence, actions, confidence, disclaimer. */
export default function ResultCard({ data }: { data: RecommendResponse }) {
  const { t, i18n } = useTranslation();
  const r = data.recommendation;
  const color = levelColor(r.level);
  const fc = data.forecast;
  const confColor = r.confidence === "high" ? levelColor("normal") : r.confidence === "low" ? levelColor("stress") : levelColor("watch");

  return (
    <div className="card !p-0 overflow-hidden" data-testid="result-card">
      {/* ---------- coloured header */}
      <div className="p-5 text-white" style={{ background: `linear-gradient(135deg, ${color}, ${color}d9)` }}>
        <div className="flex flex-wrap items-center gap-3">
          <span className="rounded-full bg-white/95 px-1 py-0.5"><LevelBadge level={r.level} large /></span>
          <span className="text-sm text-white/85">
            {t("common.forecastFor")} <b>{formatMonth(fc.target_month, i18n.language)}</b>
          </span>
        </div>
        <p className="mt-3 text-xl font-semibold leading-snug">{r.summary}</p>
        <div className="mt-4 grid grid-cols-3 gap-2 text-center" dir="ltr">
          {[[t("check.forecast"), fc.ndvi_pred.toFixed(2)], [t("district.normal"), fc.ndvi_normal.toFixed(2)],
            ["z", fc.z_score > 0 ? `+${fc.z_score.toFixed(2)}` : fc.z_score.toFixed(2)]].map(([k, v]) => (
            <div key={k} className="rounded-xl bg-white/15 px-2 py-2">
              <div className="text-[11px] uppercase tracking-wide text-white/75">{k}</div>
              <div className="text-xl font-bold">{v}</div>
            </div>
          ))}
        </div>
        <p className="mt-3 text-xs text-white/80 inline-flex items-center gap-1">
          <Icon name="pin" size={13} />{t("check.nearest")}: {data.point.name} ({data.point.district}), {data.point.distance_km} {t("check.km")}
        </p>
      </div>

      <div className="p-5 space-y-5">
        {(data.warning || data.source === "fallback" || data.cached) && (
          <div className="space-y-1 text-sm">
            {data.warning && <p className="rounded-xl bg-watch/10 text-watch px-3 py-2">⚠ {data.warning}</p>}
            {data.source === "fallback" && (
              <p className="rounded-xl bg-black/[0.04] px-3 py-2 inline-flex gap-2"><Icon name="spark" size={16} />{t("check.fallbackNote")}</p>
            )}
            {data.cached && <p className="text-xs text-black/45">{t("check.cachedNote")}</p>}
          </div>
        )}

        <section data-testid="why">
          <h3 className="card-title"><Icon name="chart" />{t("check.why")}</h3>
          <ul className="space-y-2">
            {fc.drivers.map((d, i) => {
              const stress = d.direction === "negative";
              const c = stress ? levelColor("stress") : levelColor("normal");
              return (
                <li key={i} className="flex gap-3 rounded-xl border border-black/5 px-3 py-2.5" style={{ borderInlineStartColor: c, borderInlineStartWidth: 4 }}>
                  <span aria-hidden className="mt-0.5 font-bold" style={{ color: c }}>{stress ? "▼" : "▲"}</span>
                  <span className="min-w-0">
                    <span className="font-medium">{d.label}: {d.value_text}</span>
                    {d.normal_text && <span className="text-black/55"> ({d.normal_text})</span>}
                    <span className="block text-xs mt-0.5" style={{ color: c }}>{d.toward} · {d.strength_text}</span>
                  </span>
                </li>
              );
            })}
            {/* rule-based answers may add one more line, e.g. "this month is in the crop's sensitive period" */}
            {data.source === "fallback" && r.why.slice(fc.drivers.length).map((w, i) => (
              <li key={`x${i}`} className="flex gap-3 rounded-xl bg-brand-light px-3 py-2.5"><span aria-hidden>•</span><span>{w}</span></li>
            ))}
          </ul>
          {data.source === "llm" && r.why.length > 0 && (
            <div className="mt-2 rounded-xl bg-brand-light px-3 py-2 text-sm">
              <div className="text-xs text-black/50 mb-1">{t("check.aiExplains")}</div>
              <ul className="list-disc ps-5 space-y-0.5">{r.why.map((w, i) => <li key={i}>{w}</li>)}</ul>
            </div>
          )}
        </section>

        <section>
          <h3 className="card-title"><Icon name="layers" />{t("check.evidence")}</h3>
          <p className="text-black/80">{r.evidence}</p>
          <div className="flex flex-wrap gap-1.5 mt-2">
            {data.similar_seasons.items.map((n, i) => (
              <span key={i} className="text-xs rounded-full px-2.5 py-1 text-white" style={{ background: levelColor(n.next_level) }}
                    title={`${n.point_id} · rain 3m ${(n.rain_3m_anomaly * 100).toFixed(0)}% · ${n.temp_anomaly.toFixed(1)} °C`}>
                {formatMonth(n.month, i18n.language)} → {t(`level.${n.next_level}`)}
              </span>
            ))}
          </div>
        </section>

        <section>
          <h3 className="card-title"><Icon name="check" />{t("check.actions")}</h3>
          <ol className="space-y-2">
            {r.actions.map((a, i) => (
              <li key={i} className="flex gap-3 rounded-xl bg-brand-light px-3 py-2.5">
                <span className="grid place-items-center h-7 w-7 shrink-0 rounded-full bg-brand text-white text-sm font-bold">{i + 1}</span>
                <span>
                  <span className="block font-medium">{a.action}</span>
                  <span className="block text-sm text-black/55">{a.reason}</span>
                </span>
              </li>
            ))}
          </ol>
        </section>

        <div className="flex flex-wrap items-center justify-between gap-2 text-sm border-t border-black/5 pt-4">
          <span className="inline-flex items-center gap-2">{t("check.confidence")}:
            <b className="rounded-full px-2.5 py-0.5 text-white text-xs" style={{ background: confColor }}>{t(`confidence.${r.confidence}`)}</b>
          </span>
          <span className="text-black/55 italic">{r.disclaimer}</span>
        </div>
      </div>
    </div>
  );
}
