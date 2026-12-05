// =====================================================================================
// MyFarms.tsx - "MY FARMS"   (address: /farms, logged-in users only)
//
// From top to bottom:
//   1. title + 4 numbers: number of farms, and how many are in stress / watch / normal
//   2. LEFT : form to add a farm (or edit one): map, name, latitude, longitude, crop, irrigated
//      RIGHT: one card per saved farm with its current level and 3 buttons:
//             "Check this farm" (opens Check my farm, already filled in), "Edit", "Delete"
//
// Server requests: GET /meta (crops), GET /farms, POST /farms (add),
//                  PUT /farms/<id> (edit), DELETE /farms/<id>.
// =====================================================================================
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { addFarm, deleteFarm, getFarms, getMeta, updateFarm } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import Icon from "../components/Icon";
import LevelBadge from "../components/LevelBadge";
import PointPickerMap from "../components/PointPickerMap";
import StatCard from "../components/StatCard";
import { ErrorBox, Loading } from "../components/Status";
import { formatMonth, LEVEL_COLOR, levelColor } from "../levels";
import type { Farm, FarmInput } from "../types";

// An empty form (NaN = no latitude/longitude chosen yet).
const EMPTY: FarmInput = { name: "", lat: NaN, lon: NaN, crop: "", irrigated: false };

/** Address that opens "Check my farm" with this farm filled in and analyzed at once (auto=1). */
export function checkLink(f: FarmInput): string {
  const q = new URLSearchParams({
    lat: String(f.lat),
    lon: String(f.lon),
    crop: f.crop,
    irrigated: f.irrigated ? "1" : "0",
    auto: "1",
  });
  return `/check?${q.toString()}`;
}

export default function MyFarms() {
  const { t, i18n } = useTranslation();
  const { user } = useAuth();
  const queryClient = useQueryClient();

  // ---------- data from the server
  const meta = useQuery({ queryKey: ["meta"], queryFn: getMeta });     // crop list
  const farms = useQuery({ queryKey: ["farms"], queryFn: getFarms });  // my saved farms

  // ---------- the form
  const [form, setForm] = useState<FarmInput>(EMPTY);
  const [editing, setEditing] = useState<number | null>(null);   // id of the farm being edited (null = adding)
  const crops = meta.data?.crops ?? [];
  const crop = form.crop || crops[0] || "";                         // first crop of the list by default
  const hasPlace = Number.isFinite(form.lat) && Number.isFinite(form.lon);

  /** Empty the form and leave edit mode. */
  const reset = () => {
    setForm(EMPTY);
    setEditing(null);
  };

  // "Save farm": add a new farm, or save the changes of the farm being edited
  const save = useMutation({
    mutationFn: (f: FarmInput) => (editing ? updateFarm(editing, f) : addFarm(f)),
    onSuccess: () => {
      reset();
      queryClient.invalidateQueries({ queryKey: ["farms"] });   // reload the list
    },
  });

  // "Delete"
  const remove = useMutation({
    mutationFn: deleteFarm,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["farms"] }),
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();   // stop the browser from reloading the page
    if (hasPlace) save.mutate({ ...form, crop, name: form.name.trim() });
  };

  /** "Edit" button: copy the farm into the form and scroll up to it. */
  const edit = (f: Farm) => {
    setEditing(f.id);
    setForm({ name: f.name, lat: f.lat, lon: f.lon, crop: f.crop, irrigated: f.irrigated });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  /** "Delete" button: ask first, then delete. */
  const confirmAndDelete = (f: Farm) => {
    if (window.confirm(t("farms.confirmDelete", { name: f.name }))) remove.mutate(f.id);
  };

  /** Typing in the latitude or longitude box (empty box = not chosen). */
  const setCoord = (which: "lat" | "lon", text: string) =>
    setForm({ ...form, [which]: text === "" ? NaN : Number(text) });

  const list = farms.data?.farms ?? [];
  const count = (level: string) => list.filter((f) => f.forecast?.level === level).length;

  return (
    <div className="space-y-5">
      {/* ---------- 1. title + 4 numbers */}
      <div>
        <h1 className="text-2xl lg:text-3xl font-bold text-ink">{t("farms.title", { name: user?.name })}</h1>
        <p className="text-black/60 mt-1">{t("farms.subtitle")}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label={t("farms.total")} value={list.length} icon="farm" color="#2a78d6" />
        <StatCard label={t("level.stress")} value={count("stress")} icon="alert" color={LEVEL_COLOR.stress} />
        <StatCard label={t("level.watch")} value={count("watch")} icon="eye" color={LEVEL_COLOR.watch} />
        <StatCard label={t("level.normal")} value={count("normal")} icon="check" color={LEVEL_COLOR.normal} />
      </div>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        {/* ---------- 2a. LEFT: add / edit form */}
        <form onSubmit={submit} className="card space-y-4 self-start lg:sticky lg:top-24">
          <h2 className="card-title !mb-0"><Icon name={editing ? "farm" : "plus"} />{editing ? t("farms.editTitle") : t("farms.addTitle")}</h2>
          <p className="text-sm text-black/60">{t("farms.hint")}</p>
          <PointPickerMap value={hasPlace ? { lat: form.lat, lon: form.lon } : null}
                          onPick={(lat, lon) => setForm({ ...form, lat, lon })} />
          <div className="grid grid-cols-2 gap-4">
            <label className="label col-span-2">{t("farms.name")}
              <input required maxLength={80} value={form.name} placeholder={t("farms.namePlaceholder")}
                     onChange={(e) => setForm({ ...form, name: e.target.value })} className="input" /></label>
            <label className="label">{t("check.lat")}
              <input type="number" step="0.0001" dir="ltr" className="input"
                     value={Number.isFinite(form.lat) ? form.lat : ""} onChange={(e) => setCoord("lat", e.target.value)} /></label>
            <label className="label">{t("check.lon")}
              <input type="number" step="0.0001" dir="ltr" className="input"
                     value={Number.isFinite(form.lon) ? form.lon : ""} onChange={(e) => setCoord("lon", e.target.value)} /></label>
            <label className="label">{t("check.crop")}
              <select className="input" value={crop} onChange={(e) => setForm({ ...form, crop: e.target.value })}>
                {crops.map((c) => <option key={c} value={c}>{t(`crops.${c}`, { defaultValue: c })}</option>)}
              </select></label>
            <label className="label flex items-end gap-2 pb-2.5">
              <input type="checkbox" className="h-4 w-4 accent-[#2F5233]" checked={form.irrigated}
                     onChange={(e) => setForm({ ...form, irrigated: e.target.checked })} />
              {t("farms.irrigated")}</label>
          </div>
          {save.isError && <ErrorBox error={save.error} />}
          <div className="flex gap-2">
            <button type="submit" disabled={!hasPlace || save.isPending} className="btn-primary flex-1 py-3">
              {save.isPending ? t("common.loading") : editing ? t("farms.saveChanges") : t("farms.save")}
            </button>
            {editing && <button type="button" onClick={reset} className="btn-ghost">{t("farms.cancel")}</button>}
          </div>
          {!hasPlace && <p className="text-xs text-black/50">{t("check.pickFirst")}</p>}
        </form>

        {/* ---------- 2b. RIGHT: my farms */}
        <section className="space-y-3">
          {farms.isLoading && <Loading />}
          {farms.isError && <ErrorBox error={farms.error} />}

          {/* no farms yet */}
          {farms.data && list.length === 0 && (
            <div className="card text-center py-12 text-black/60">
              <span className="mx-auto mb-3 grid place-items-center h-14 w-14 rounded-2xl bg-brand-light text-brand"><Icon name="farm" size={28} /></span>
              {t("farms.empty")}
            </div>
          )}

          {/* one card per farm; the coloured line on the side = its current level */}
          {list.map((f) => {
            const c = levelColor(f.forecast?.level);
            return (
              <article key={f.id} className="card relative overflow-hidden space-y-2" data-testid="farm-card">
                <div className="absolute inset-y-0 start-0 w-1.5" style={{ background: c }} />
                {/* name + level */}
                <div className="flex flex-wrap items-center gap-3 ps-2">
                  <span className="grid place-items-center h-10 w-10 rounded-xl" style={{ background: `${c}1A`, color: c }}><Icon name="farm" /></span>
                  <h3 className="font-semibold text-lg me-auto">{f.name}</h3>
                  <LevelBadge level={f.forecast?.level} />
                </div>
                {/* small grey labels: crop, irrigated, district, nearest point, forecast month */}
                <div className="flex flex-wrap gap-2 ps-2 text-xs">
                  <span className="rounded-full bg-brand-light px-2.5 py-1">{t(`crops.${f.crop}`, { defaultValue: f.crop })}</span>
                  <span className="rounded-full bg-brand-light px-2.5 py-1">{f.irrigated ? t("farms.irrigatedShort") : t("farms.rainfed")}</span>
                  <span className="rounded-full bg-brand-light px-2.5 py-1">{f.point.district}</span>
                  <span className="rounded-full bg-brand-light px-2.5 py-1">{t("check.nearest")} {f.point.point_id} · {f.point.distance_km} {t("check.km")}</span>
                  {f.forecast && <span className="rounded-full bg-black/5 px-2.5 py-1">{t("common.forecastFor")} {formatMonth(f.forecast.target_month, i18n.language)}</span>}
                </div>
                {/* e.g. "the farm is far from any monitored point" */}
                {f.warning && <p className="ps-2 text-xs text-watch">⚠ {f.warning}</p>}
                {/* buttons */}
                <div className="flex flex-wrap gap-2 pt-1 ps-2">
                  <Link to={checkLink(f)} className="btn-primary !py-1.5 text-sm"><Icon name="spark" size={16} />{t("farms.check")}</Link>
                  <button onClick={() => edit(f)} className="btn-ghost !py-1.5 text-sm">{t("farms.edit")}</button>
                  <button onClick={() => confirmAndDelete(f)}
                          className="btn !py-1.5 text-sm border border-stress/30 text-stress hover:bg-stress/5">{t("farms.delete")}</button>
                </div>
              </article>
            );
          })}
        </section>
      </div>
    </div>
  );
}
