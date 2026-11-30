import { useEffect, useMemo, useState } from "react";
import { GeoJSON, MapContainer, TileLayer } from "react-leaflet";
import type { Feature, FeatureCollection } from "geojson";
import type { Layer, PathOptions } from "leaflet";
import { useTranslation } from "react-i18next";
import { DISTRICT_CODE_FIELD, DISTRICT_NAME_AR_FIELD, DISTRICT_NAME_FIELD, LEBANON_CENTER, levelColor } from "../levels";
import type { DistrictMapItem } from "../types";

let geojsonCache: Promise<FeatureCollection> | null = null;
export function loadDistrictsGeoJson(): Promise<FeatureCollection> {
  geojsonCache ??= fetch("/lebanon_districts.geojson").then((r) => r.json());
  return geojsonCache;
}

interface Props {
  districts: DistrictMapItem[];
  onSelect: (code: string) => void;
  height?: number;
}

/** National map: districts filled by level, joined on the p-code. */
export default function DistrictMap({ districts, onSelect, height = 520 }: Props) {
  const { t, i18n } = useTranslation();
  const [shapes, setShapes] = useState<FeatureCollection | null>(null);
  useEffect(() => { loadDistrictsGeoJson().then(setShapes); }, []);
  const byCode = useMemo(() => new Map(districts.map((d) => [d.code, d])), [districts]);

  const style = (f?: Feature): PathOptions => {
    const d = byCode.get(String(f?.properties?.[DISTRICT_CODE_FIELD]));
    return { fillColor: levelColor(d?.n_points ? d.level : null), fillOpacity: 0.68, color: "#ffffff", weight: 1.5 };
  };

  const onEach = (f: Feature, layer: Layer) => {
    const code = String(f.properties?.[DISTRICT_CODE_FIELD]);
    const d = byCode.get(code);
    const name = (i18n.language === "ar" ? f.properties?.[DISTRICT_NAME_AR_FIELD] : null) ?? f.properties?.[DISTRICT_NAME_FIELD];
    const body = d?.n_points
      ? `<b>${name}</b><br/>${t(`level.${d.level}`)}<br/>${t("level.stress")}: ${d.pct_stress}% · ${t("level.watch")}: ${d.pct_watch}%<br/>${d.n_points} ${t("home.points")}`
      : `<b>${name}</b><br/>${t("home.noPoints")}`;
    layer.bindTooltip(body, { sticky: true });
    if (d?.n_points) layer.on("click", () => onSelect(code));
  };

  return (
    <div dir="ltr" className="rounded-xl overflow-hidden" style={{ height }}>
      <MapContainer center={LEBANON_CENTER} zoom={8} minZoom={7} style={{ height: "100%", width: "100%" }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                   url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {shapes && (
          // key forces a re-render when the data or language changes
          <GeoJSON key={`${districts.map((d) => d.level).join()}-${i18n.language}`} data={shapes} style={style} onEachFeature={onEach} />
        )}
      </MapContainer>
    </div>
  );
}
