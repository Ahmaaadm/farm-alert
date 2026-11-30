import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { addFarm, getMeta, getPoint, postRecommend } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import NdviChart from "../components/NdviChart";
import PointPickerMap from "../components/PointPickerMap";
import Icon from "../components/Icon";
import ResultCard from "../components/ResultCard";
import { ErrorBox, Loading } from "../components/Status";

/** Read a farm from the URL (?lat=..&lon=..&crop=..&irrigated=1&auto=1), e.g. from "My farms". */
function fromUrl(params: URLSearchParams) {
  const lat = Number(params.get("lat")), lon = Number(params.get("lon"));
  const ok = params.has("lat") && params.has("lon") && Number.isFinite(lat) && Number.isFinite(lon);
  return { loc: ok ? { lat, lon } : null, crop: params.get("crop") ?? "",
           irrigated: params.get("irrigated") === "1", auto: params.get("auto") === "1" };
}

export default function CheckFarm() {
  const { t, i18n } = useTranslation();
  const { user, ready } = useAuth();
  const location = useLocation();
  const [params] = useSearchParams();
  const initial = useRef(fromUrl(params)).current;
  const qc = useQueryClient();
  const meta = useQuery({ queryKey: ["meta"], queryFn: getMeta });
  const [loc, setLoc] = useState<{ lat: number; lon: number } | null>(initial.loc);
  const [crop, setCrop] = useState(initial.crop);
  const [irrigated, setIrrigated] = useState(initial.irrigated);
  const [farmName, setFarmName] = useState("");
  const rec = useMutation({ mutationFn: postRecommend, onSuccess: () => qc.invalidateQueries({ queryKey: ["history"] }) });
  const save = useMutation({ mutationFn: addFarm, onSuccess: () => qc.invalidateQueries({ queryKey: ["farms"] }) });
  const pointId = rec.data?.point.point_id;
  const point = useQuery({ queryKey: ["point", pointId], queryFn: () => getPoint(pointId!), enabled: !!pointId });

  const crops = meta.data?.crops ?? [];
  const chosenCrop = crop || crops[0] || "";
  const lang = i18n.language === "ar" ? "ar" : "en";
  const analyze = () => {
    if (loc && chosenCrop && user) { save.reset(); rec.mutate({ ...loc, crop: chosenCrop, irrigated, lang }); }
  };
  const setCoord = (k: "lat" | "lon", v: string) => {
    const n = Number(v);
    if (!Number.isNaN(n)) setLoc({ lat: k === "lat" ? n : loc?.lat ?? 33.9, lon: k === "lon" ? n : loc?.lon ?? 35.85 });
  };

  // Opened from "My farms": analyze straight away (once the login and crop list are known).
  const autoDone = useRef(false);
  useEffect(() => {
    if (initial.auto && !autoDone.current && ready && user && crops.length && loc) {
      autoDone.current = true;
      analyze();
    }
  });   // eslint-disable-line react-hooks/exhaustive-deps

  if (meta.isError) return <ErrorBox error={meta.error} />;
  if (meta.isLoading) return <Loading />;
  const loginLink = `/login?next=${encodeURIComponent(location.pathname + location.search)}`;
  const registerLink = `/register?next=${encodeURIComponent(location.pathname + location.search)}`;

  const steps: [string, string, string][] = [
    ["pin", t("check.step1"), t("check.step1Text")],
    ["leaf", t("check.step2"), t("check.step2Text")],
    ["spark", t("check.step3"), t("check.step3Text")],
  ];

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div className="space-y-4">
        <div>
          <h1 className="text-2xl lg:text-3xl font-bold text-ink">{t("check.title")}</h1>
          <p className="text-black/60 mt-1">{t("check.hint")}</p>
        </div>
        <div className="card !p-3">
          <PointPickerMap value={loc} onPick={(lat, lon) => setLoc({ lat, lon })}
                          nearest={point.data ? { lat: point.data.point.lat, lon: point.data.point.lon } : null} />
        </div>
        <div className="card grid grid-cols-2 gap-4">
          <label className="label">{t("check.lat")}
            <input type="number" step="0.0001" className="input" dir="ltr"
                   value={loc?.lat ?? ""} onChange={(e) => setCoord("lat", e.target.value)} /></label>
          <label className="label">{t("check.lon")}
            <input type="number" step="0.0001" className="input" dir="ltr"
                   value={loc?.lon ?? ""} onChange={(e) => setCoord("lon", e.target.value)} /></label>
          <label className="label">{t("check.crop")}
            <select className="input" value={chosenCrop} onChange={(e) => setCrop(e.target.value)}>
              {crops.map((c) => <option key={c} value={c}>{t(`crops.${c}`, { defaultValue: c })}</option>)}
            </select></label>
          <fieldset className="label">
            <legend>{t("check.irrigated")}</legend>
            <div className="mt-1 inline-flex rounded-xl border border-black/10 overflow-hidden">
              {[true, false].map((v) => (
                <button key={String(v)} type="button" onClick={() => setIrrigated(v)} aria-pressed={irrigated === v}
                        className={`px-5 py-2 ${irrigated === v ? "bg-brand text-white" : "bg-white hover:bg-brand-light"}`}>
                  {v ? t("check.yes") : t("check.no")}
                </button>
              ))}
            </div>
          </fieldset>

          {user ? (
            <button onClick={analyze} disabled={!loc || rec.isPending} className="btn-primary col-span-2 py-3 text-base">
              <Icon name="spark" />{rec.isPending ? t("check.analyzing") : t("check.analyze")}
            </button>
          ) : (
            <div className="col-span-2 rounded-xl bg-brand-light border border-brand/15 p-4 text-sm space-y-3" data-testid="login-gate">
              <p className="inline-flex items-center gap-2 font-medium"><Icon name="lock" />{t("check.loginNote")}</p>
              <div className="flex gap-2">
                <Link to={loginLink} className="btn-primary">{t("nav.login")}</Link>
                <Link to={registerLink} className="btn-ghost text-brand">{t("nav.register")}</Link>
              </div>
            </div>
          )}
          {user && !loc && <p className="col-span-2 text-xs text-black/50">{t("check.pickFirst")}</p>}
        </div>

        {/* Save the checked location as one of my farms */}
        {user && rec.data && loc && (
          <form className="card space-y-3" onSubmit={(e) => {
            e.preventDefault();
            save.mutate({ name: farmName.trim(), lat: loc.lat, lon: loc.lon, crop: chosenCrop, irrigated });
          }}>
            <h2 className="card-title !mb-0"><Icon name="farm" />{t("check.saveTitle")}</h2>
            {save.isSuccess ? (
              <p className="text-sm text-brand">✓ {t("check.saved")} <Link to="/farms" className="underline">{t("nav.farms")}</Link></p>
            ) : (
              <div className="flex gap-2">
                <input required maxLength={80} value={farmName} onChange={(e) => setFarmName(e.target.value)}
                       placeholder={t("farms.namePlaceholder")} className="input !mt-0 flex-1" />
                <button type="submit" disabled={save.isPending} className="btn-primary">{t("farms.save")}</button>
              </div>
            )}
            {save.isError && <ErrorBox error={save.error} />}
          </form>
        )}
      </div>

      <div className="space-y-5">
        {rec.isError && <ErrorBox error={rec.error} />}
        {rec.isPending && <Loading />}
        {!rec.data && !rec.isPending && (
          <div className="card h-full min-h-[420px] flex flex-col justify-center">
            <h2 className="text-xl font-bold text-ink">{t("check.howTitle")}</h2>
            <p className="text-black/60 mt-1 mb-5">{t("check.howText")}</p>
            <ol className="space-y-3">
              {steps.map(([icon, title, text], i) => (
                <li key={i} className="flex gap-4 rounded-2xl bg-brand-light p-4">
                  <span className="grid place-items-center h-11 w-11 shrink-0 rounded-xl bg-brand text-white"><Icon name={icon} size={22} /></span>
                  <span><span className="block font-semibold">{i + 1}. {title}</span><span className="block text-sm text-black/60">{text}</span></span>
                </li>
              ))}
            </ol>
          </div>
        )}
        {rec.data && <ResultCard data={rec.data} />}
        {rec.data && point.data && (
          <section className="card">
            <h2 className="card-title"><Icon name="chart" />{t("check.chartTitle")}</h2>
            <NdviChart
              rows={point.data.history.map((h) => ({ month: h.month, ndvi: h.ndvi, normal: h.ndvi_normal }))}
              forecast={{ month: point.data.forecast.target_month, ndvi: point.data.forecast.ndvi_pred,
                          normal: point.data.forecast.ndvi_normal, level: point.data.forecast.level }} />
          </section>
        )}
      </div>
    </div>
  );
}
