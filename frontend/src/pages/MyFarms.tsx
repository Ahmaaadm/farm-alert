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

const EMPTY: FarmInput = { name: "", lat: NaN, lon: NaN, crop: "", irrigated: false };

/** Link that opens "Check my farm" with this farm filled in and analyzed at once. */
export function checkLink(f: FarmInput): string {
  const q = new URLSearchParams({ lat: String(f.lat), lon: String(f.lon), crop: f.crop,
                                  irrigated: f.irrigated ? "1" : "0", auto: "1" });
  return `/check?${q.toString()}`;
}

export default function MyFarms() {
  const { t, i18n } = useTranslation();
  const { user } = useAuth();
  const qc = useQueryClient();
  const meta = useQuery({ queryKey: ["meta"], queryFn: getMeta });
  const farms = useQuery({ queryKey: ["farms"], queryFn: getFarms });
  const [form, setForm] = useState<FarmInput>(EMPTY);
  const [editing, setEditing] = useState<number | null>(null);
  const crops = meta.data?.crops ?? [];
  const crop = form.crop || crops[0] || "";
  const hasPlace = Number.isFinite(form.lat) && Number.isFinite(form.lon);

  const reset = () => { setForm(EMPTY); setEditing(null); };
  const save = useMutation({
    mutationFn: (f: FarmInput) => (editing ? updateFarm(editing, f) : addFarm(f)),
    onSuccess: () => { reset(); qc.invalidateQueries({ queryKey: ["farms"] }); },
  });
  const remove = useMutation({
    mutationFn: deleteFarm,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["farms"] }),
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (hasPlace) save.mutate({ ...form, crop, name: form.name.trim() });
  };
  const edit = (f: Farm) => {
    setEditing(f.id);
    setForm({ name: f.name, lat: f.lat, lon: f.lon, crop: f.crop, irrigated: f.irrigated });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const setCoord = (k: "lat" | "lon", v: string) => setForm({ ...form, [k]: v === "" ? NaN : Number(v) });

  const list = farms.data?.farms ?? [];
  const count = (lvl: string) => list.filter((f) => f.forecast?.level === lvl).length;

  return (
    <div className="space-y-5">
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
        {/* ---------------- add / edit form */}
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

        {/* ---------------- my farms */}
        <section className="space-y-3">
          {farms.isLoading && <Loading />}
          {farms.isError && <ErrorBox error={farms.error} />}
          {farms.data && list.length === 0 && (
            <div className="card text-center py-12 text-black/60">
              <span className="mx-auto mb-3 grid place-items-center h-14 w-14 rounded-2xl bg-brand-light text-brand"><Icon name="farm" size={28} /></span>
              {t("farms.empty")}
            </div>
          )}
          {list.map((f) => {
            const c = levelColor(f.forecast?.level);
            return (
              <article key={f.id} className="card relative overflow-hidden space-y-2" data-testid="farm-card">
                <div className="absolute inset-y-0 start-0 w-1.5" style={{ background: c }} />
                <div className="flex flex-wrap items-center gap-3 ps-2">
                  <span className="grid place-items-center h-10 w-10 rounded-xl" style={{ background: `${c}1A`, color: c }}><Icon name="farm" /></span>
                  <h3 className="font-semibold text-lg me-auto">{f.name}</h3>
                  <LevelBadge level={f.forecast?.level} />
                </div>
                <div className="flex flex-wrap gap-2 ps-2 text-xs">
                  <span className="rounded-full bg-brand-light px-2.5 py-1">{t(`crops.${f.crop}`, { defaultValue: f.crop })}</span>
                  <span className="rounded-full bg-brand-light px-2.5 py-1">{f.irrigated ? t("farms.irrigatedShort") : t("farms.rainfed")}</span>
                  <span className="rounded-full bg-brand-light px-2.5 py-1">{f.point.district}</span>
                  <span className="rounded-full bg-brand-light px-2.5 py-1">{t("check.nearest")} {f.point.point_id} · {f.point.distance_km} {t("check.km")}</span>
                  {f.forecast && <span className="rounded-full bg-black/5 px-2.5 py-1">{t("common.forecastFor")} {formatMonth(f.forecast.target_month, i18n.language)}</span>}
                </div>
                {f.warning && <p className="ps-2 text-xs text-watch">⚠ {f.warning}</p>}
                <div className="flex flex-wrap gap-2 pt-1 ps-2">
                  <Link to={checkLink(f)} className="btn-primary !py-1.5 text-sm"><Icon name="spark" size={16} />{t("farms.check")}</Link>
                  <button onClick={() => edit(f)} className="btn-ghost !py-1.5 text-sm">{t("farms.edit")}</button>
                  <button onClick={() => { if (window.confirm(t("farms.confirmDelete", { name: f.name }))) remove.mutate(f.id); }}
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
