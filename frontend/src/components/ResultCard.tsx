// =====================================================================================
// ResultCard.tsx - THE RESULT OF A FARM CHECK (on "Check my farm" and "History").
//
// From top to bottom:
//   1. coloured header: level, forecast month, summary sentence, 3 numbers
//      (Forecast greenness, Normal greenness, z = how far below/above normal)
//   2. notes: e.g. "the AI was not available, this advice comes from the crop rules"
//   3. Why: the reasons from the model (▼ red pushes toward stress, ▲ green toward normal)
//   4. Evidence: similar past seasons and what happened the month after
//   5. Recommended actions
//   6. Confidence + disclaimer
// =====================================================================================
import { useTranslation } from "react-i18next";
import { formatMonth, levelColor } from "../levels";
import type { RecommendResponse } from "../types";
import Icon from "./Icon";
import LevelBadge from "./LevelBadge";

// Colour of the confidence pill: high = green, medium = orange, low = red.
const CONFIDENCE_COLOR = {
  high: levelColor("normal"),
  medium: levelColor("watch"),
  low: levelColor("stress"),
};

/** "+1.20" for positive numbers, "-1.38" for negative ones. */
function withSign(n: number): string {
  return n > 0 ? `+${n.toFixed(2)}` : n.toFixed(2);
}

/** One of the 3 number boxes in the coloured header. */
function NumberBox({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-white/15 px-2 py-2">
      <div className="text-[11px] uppercase tracking-wide text-white/75">{label}</div>
      <div className="text-xl font-bold">{value}</div>
    </div>
  );
}

export default function ResultCard({ data }: { data: RecommendResponse }) {
  const { t, i18n } = useTranslation();
  const advice = data.recommendation;   // the advice (summary, why, actions...)
  const forecast = data.forecast;       // the numbers from the model
  const color = levelColor(advice.level);
  const confidenceColor = CONFIDENCE_COLOR[advice.confidence] ?? levelColor("watch");
  const isRuleBased = data.source === "fallback";   // advice from the crop rules (no AI)

  return (
    <div className="card !p-0 overflow-hidden" data-testid="result-card">
      {/* ---------- 1. coloured header */}
      <div className="p-5 text-white" style={{ background: `linear-gradient(135deg, ${color}, ${color}d9)` }}>
        <div className="flex flex-wrap items-center gap-3">
          <span className="rounded-full bg-white/95 px-1 py-0.5"><LevelBadge level={advice.level} large /></span>
          <span className="text-sm text-white/85">
            {t("common.forecastFor")} <b>{formatMonth(forecast.target_month, i18n.language)}</b>
          </span>
        </div>
        <p className="mt-3 text-xl font-semibold leading-snug">{advice.summary}</p>
        <div className="mt-4 grid grid-cols-3 gap-2 text-center" dir="ltr">
          <NumberBox label={t("check.forecast")} value={forecast.ndvi_pred.toFixed(2)} />
          <NumberBox label={t("district.normal")} value={forecast.ndvi_normal.toFixed(2)} />
          <NumberBox label="z" value={withSign(forecast.z_score)} />
        </div>
        <p className="mt-3 text-xs text-white/80 inline-flex items-center gap-1">
          <Icon name="pin" size={13} />{t("check.nearest")}: {data.point.name} ({data.point.district}), {data.point.distance_km} {t("check.km")}
        </p>
      </div>

      <div className="p-5 space-y-5">
        {/* ---------- 2. notes (only shown when there is something to say) */}
        {(data.warning || isRuleBased || data.cached) && (
          <div className="space-y-1 text-sm">
            {data.warning && <p className="rounded-xl bg-watch/10 text-watch px-3 py-2">⚠ {data.warning}</p>}
            {isRuleBased && (
              <p className="rounded-xl bg-black/[0.04] px-3 py-2 inline-flex gap-2"><Icon name="spark" size={16} />{t("check.fallbackNote")}</p>
            )}
            {data.cached && <p className="text-xs text-black/45">{t("check.cachedNote")}</p>}
          </div>
        )}

        {/* ---------- 3. Why */}
        <section data-testid="why">
          <h3 className="card-title"><Icon name="chart" />{t("check.why")}</h3>
          <ul className="space-y-2">
            {forecast.drivers.map((reason, i) => {
              const towardStress = reason.direction === "negative";
              const c = towardStress ? levelColor("stress") : levelColor("normal");
              return (
                <li key={i} className="flex gap-3 rounded-xl border border-black/5 px-3 py-2.5" style={{ borderInlineStartColor: c, borderInlineStartWidth: 4 }}>
                  <span aria-hidden className="mt-0.5 font-bold" style={{ color: c }}>{towardStress ? "▼" : "▲"}</span>
                  <span className="min-w-0">
                    <span className="font-medium">{reason.label}: {reason.value_text}</span>
                    {reason.normal_text && <span className="text-black/55"> ({reason.normal_text})</span>}
                    <span className="block text-xs mt-0.5" style={{ color: c }}>{reason.toward} · {reason.strength_text}</span>
                  </span>
                </li>
              );
            })}
            {/* rule-based answers may add one more line, e.g. "this month is in the crop's sensitive period" */}
            {isRuleBased && advice.why.slice(forecast.drivers.length).map((line, i) => (
              <li key={`x${i}`} className="flex gap-3 rounded-xl bg-brand-light px-3 py-2.5"><span aria-hidden>•</span><span>{line}</span></li>
            ))}
          </ul>
          {/* when the AI wrote the advice, its own explanation is shown under the reasons */}
          {data.source === "llm" && advice.why.length > 0 && (
            <div className="mt-2 rounded-xl bg-brand-light px-3 py-2 text-sm">
              <div className="text-xs text-black/50 mb-1">{t("check.aiExplains")}</div>
              <ul className="list-disc ps-5 space-y-0.5">{advice.why.map((line, i) => <li key={i}>{line}</li>)}</ul>
            </div>
          )}
        </section>

        {/* ---------- 4. Evidence: similar past seasons (chip colour = what happened next) */}
        <section>
          <h3 className="card-title"><Icon name="layers" />{t("check.evidence")}</h3>
          <p className="text-black/80">{advice.evidence}</p>
          <div className="flex flex-wrap gap-1.5 mt-2">
            {data.similar_seasons.items.map((season, i) => (
              <span key={i} className="text-xs rounded-full px-2.5 py-1 text-white" style={{ background: levelColor(season.next_level) }}
                    title={`${season.point_id} · rain 3m ${(season.rain_3m_anomaly * 100).toFixed(0)}% · ${season.temp_anomaly.toFixed(1)} °C`}>
                {formatMonth(season.month, i18n.language)} → {t(`level.${season.next_level}`)}
              </span>
            ))}
          </div>
        </section>

        {/* ---------- 5. Recommended actions (numbered 1, 2, 3...) */}
        <section>
          <h3 className="card-title"><Icon name="check" />{t("check.actions")}</h3>
          <ol className="space-y-2">
            {advice.actions.map((a, i) => (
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

        {/* ---------- 6. Confidence + disclaimer */}
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm border-t border-black/5 pt-4">
          <span className="inline-flex items-center gap-2">{t("check.confidence")}:
            <b className="rounded-full px-2.5 py-0.5 text-white text-xs" style={{ background: confidenceColor }}>{t(`confidence.${advice.confidence}`)}</b>
          </span>
          <span className="text-black/55 italic">{advice.disclaimer}</span>
        </div>
      </div>
    </div>
  );
}
