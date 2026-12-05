// =====================================================================================
// CheckFarm.tsx - "CHECK MY FARM"   (address: /check)
//
// LEFT side:
//   1. title
//   2. map: click to choose the farm location
//   3. form: latitude, longitude, crop, irrigated yes/no, and the "Analyze" button
//      (visitors who are not logged in see "Log in / Register" instead of the button)
//   4. after a result: "Save as one of my farms"
// RIGHT side:
//   5. before Analyze: "How it works" in 3 steps
//      after Analyze : the result (ResultCard) + the greenness chart of the nearest point
//
// The page can also be opened with the farm already filled in, e.g. from "My farms":
//   /check?lat=33.32&lon=35.47&crop=olives&irrigated=0&auto=1   (auto=1 = analyze at once)
//
// Server requests: GET /meta (crop list), POST /recommend (Analyze),
//                  GET /points/<id> (chart), POST /farms (save the farm).
// =====================================================================================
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

/** Read a farm from the address (?lat=..&lon=..&crop=..&irrigated=1&auto=1), e.g. from "My farms". */
function fromUrl(params: URLSearchParams) {
  const lat = Number(params.get("lat"));
  const lon = Number(params.get("lon"));
  const hasPlace = params.has("lat") && params.has("lon") && Number.isFinite(lat) && Number.isFinite(lon);
  return {
    loc: hasPlace ? { lat, lon } : null,
    crop: params.get("crop") ?? "",
    irrigated: params.get("irrigated") === "1",
    auto: params.get("auto") === "1",
  };
}

export default function CheckFarm() {
  const { t, i18n } = useTranslation();
  const { user, ready } = useAuth();
  const location = useLocation();
  const [params] = useSearchParams();
  const queryClient = useQueryClient();
  const initial = useRef(fromUrl(params)).current;   // read the address only once, when the page opens

  // ---------- what the user chose (filled from the address if given)
  const [loc, setLoc] = useState<{ lat: number; lon: number } | null>(initial.loc);
  const [crop, setCrop] = useState(initial.crop);
  const [irrigated, setIrrigated] = useState(initial.irrigated);
  const [farmName, setFarmName] = useState("");

  // ---------- server requests
  const meta = useQuery({ queryKey: ["meta"], queryFn: getMeta });   // crop list
  // "rec" = the Analyze request; after it, the history list must be reloaded
  const rec = useMutation({
    mutationFn: postRecommend,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["history"] }),
  });
  // "save" = the "Save farm" request; after it, the farms list must be reloaded
  const save = useMutation({
    mutationFn: addFarm,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["farms"] }),
  });
  // after a result: load the nearest point's history for the chart
  const pointId = rec.data?.point.point_id;
  const point = useQuery({ queryKey: ["point", pointId], queryFn: () => getPoint(pointId!), enabled: !!pointId });

  const crops = meta.data?.crops ?? [];
  const chosenCrop = crop || crops[0] || "";              // first crop of the list by default
  const lang = i18n.language === "ar" ? "ar" : "en";      // the advice is written in the page language

  /** "Analyze" button: send the farm to the server. */
  const analyze = () => {
    if (loc && chosenCrop && user) {
      save.reset();   // hide the "Saved." message of a previous farm
      rec.mutate({ ...loc, crop: chosenCrop, irrigated, lang });
    }
  };

  /** Typing in the latitude or longitude box (the other value is kept, or a default in Lebanon). */
  const setCoord = (which: "lat" | "lon", text: string) => {
    const n = Number(text);
    if (Number.isNaN(n)) return;
    const lat = which === "lat" ? n : loc?.lat ?? 33.9;
    const lon = which === "lon" ? n : loc?.lon ?? 35.85;
    setLoc({ lat, lon });
  };

  // Opened with auto=1 (from "My farms"): analyze straight away, once, as soon as
  // the login and the crop list are known.
  const autoDone = useRef(false);
  useEffect(() => {
    if (initial.auto && !autoDone.current && ready && user && crops.length && loc) {
      autoDone.current = true;
      analyze();
    }
  });   // eslint-disable-line react-hooks/exhaustive-deps

  if (meta.isError) return <ErrorBox error={meta.error} />;
  if (meta.isLoading) return <Loading />;

  // login / register links that come back to this page (with the same farm) afterwards
  const here = encodeURIComponent(location.pathname + location.search);
  const loginLink = `/login?next=${here}`;
  const registerLink = `/register?next=${here}`;

  // the 3 "How it works" steps: [icon, title, text]
  const steps: [string, string, string][] = [
    ["pin", t("check.step1"), t("check.step1Text")],
    ["leaf", t("check.step2"), t("check.step2Text")],
    ["spark", t("check.step3"), t("check.step3Text")],
  ];

  // the nearest monitored point, shown as an orange dot on the map
  const nearest = point.data ? { lat: point.data.point.lat, lon: point.data.point.lon } : null;

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      {/* ================= LEFT side */}
      <div className="space-y-4">
        {/* ---------- 1. title */}
        <div>
          <h1 className="text-2xl lg:text-3xl font-bold text-ink">{t("check.title")}</h1>
          <p className="text-black/60 mt-1">{t("check.hint")}</p>
        </div>

        {/* ---------- 2. map */}
        <div className="card !p-3">
          <PointPickerMap value={loc} onPick={(lat, lon) => setLoc({ lat, lon })} nearest={nearest} />
        </div>

        {/* ---------- 3. form */}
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

          {/* irrigated: two buttons "Yes" / "No"; the chosen one is green */}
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

          {/* logged in: the Analyze button. Not logged in: a note with Log in / Register */}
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

        {/* ---------- 4. save the checked location as one of my farms (after a result) */}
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

      {/* ================= RIGHT side */}
      <div className="space-y-5">
        {rec.isError && <ErrorBox error={rec.error} />}
        {rec.isPending && <Loading />}

        {/* ---------- 5a. before Analyze: "How it works" */}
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

        {/* ---------- 5b. after Analyze: the result + the greenness chart */}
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
