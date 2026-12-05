// =====================================================================================
// DistrictMap.tsx - THE NATIONAL MAP on the home page.
//
// Each district is coloured by its level (green / orange / red, grey = no points).
// Moving the mouse over a district shows a small box (tooltip) with its numbers;
// clicking it opens the district page.
//
// The district shapes come from public/lebanon_districts.geojson; the levels come from
// the server. Both use the same district code (e.g. "LB44") to be matched together.
// =====================================================================================
import { useEffect, useMemo, useState } from "react";
import { GeoJSON, MapContainer, TileLayer } from "react-leaflet";
import type { Feature, FeatureCollection } from "geojson";
import type { Layer, PathOptions } from "leaflet";
import { useTranslation } from "react-i18next";
import { DISTRICT_CODE_FIELD, DISTRICT_NAME_AR_FIELD, DISTRICT_NAME_FIELD, LEBANON_CENTER, levelColor } from "../levels";
import type { DistrictMapItem } from "../types";

// The district shapes file is downloaded only once, then reused by every map.
let geojsonCache: Promise<FeatureCollection> | null = null;
export function loadDistrictsGeoJson(): Promise<FeatureCollection> {
  geojsonCache ??= fetch("/lebanon_districts.geojson").then((r) => r.json());
  return geojsonCache;
}

interface Props {
  districts: DistrictMapItem[];          // the levels from the server
  onSelect: (code: string) => void;      // what to do when a district is clicked
  height?: number;                       // map height in pixels
}

export default function DistrictMap({ districts, onSelect, height = 520 }: Props) {
  const { t, i18n } = useTranslation();

  // load the district shapes
  const [shapes, setShapes] = useState<FeatureCollection | null>(null);
  useEffect(() => { loadDistrictsGeoJson().then(setShapes); }, []);

  // quick lookup: district code -> its data from the server
  const byCode = useMemo(() => new Map(districts.map((d) => [d.code, d])), [districts]);

  // Colour of one district shape (grey when the district has no monitored points).
  const style = (shape?: Feature): PathOptions => {
    const d = byCode.get(String(shape?.properties?.[DISTRICT_CODE_FIELD]));
    const color = levelColor(d?.n_points ? d.level : null);
    return { fillColor: color, fillOpacity: 0.68, color: "#ffffff", weight: 1.5 };
  };

  // For each district shape: add the tooltip, and the click (only if it has points).
  const onEach = (shape: Feature, layer: Layer) => {
    const code = String(shape.properties?.[DISTRICT_CODE_FIELD]);
    const d = byCode.get(code);
    const arabicName = i18n.language === "ar" ? shape.properties?.[DISTRICT_NAME_AR_FIELD] : null;
    const name = arabicName ?? shape.properties?.[DISTRICT_NAME_FIELD];

    let tooltip = `<b>${name}</b><br/>${t("home.noPoints")}`;
    if (d?.n_points) {
      tooltip = `<b>${name}</b><br/>${t(`level.${d.level}`)}<br/>`
        + `${t("level.stress")}: ${d.pct_stress}% · ${t("level.watch")}: ${d.pct_watch}%<br/>`
        + `${d.n_points} ${t("home.points")}`;
    }
    layer.bindTooltip(tooltip, { sticky: true });
    if (d?.n_points) layer.on("click", () => onSelect(code));
  };

  // "key" changes when the levels or the language change, which forces the map to redraw.
  const redrawKey = `${districts.map((d) => d.level).join()}-${i18n.language}`;

  return (
    <div dir="ltr" className="rounded-xl overflow-hidden" style={{ height }}>
      <MapContainer center={LEBANON_CENTER} zoom={8} minZoom={7} style={{ height: "100%", width: "100%" }}>
        {/* the background map (streets, towns) from OpenStreetMap */}
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                   url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {/* the coloured districts on top */}
        {shapes && <GeoJSON key={redrawKey} data={shapes} style={style} onEachFeature={onEach} />}
      </MapContainer>
    </div>
  );
}
