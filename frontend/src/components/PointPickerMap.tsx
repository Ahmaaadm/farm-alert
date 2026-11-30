import { useEffect, useState } from "react";
import { CircleMarker, GeoJSON, MapContainer, TileLayer, useMap, useMapEvents } from "react-leaflet";
import type { FeatureCollection } from "geojson";
import { LEBANON_CENTER, LEVEL_COLOR } from "../levels";
import { loadDistrictsGeoJson } from "./DistrictMap";

interface Props {
  value: { lat: number; lon: number } | null;
  onPick: (lat: number, lon: number) => void;
  nearest?: { lat: number; lon: number } | null;
}

function ClickHandler({ onPick }: { onPick: Props["onPick"] }) {
  useMapEvents({ click: (e) => onPick(Number(e.latlng.lat.toFixed(4)), Number(e.latlng.lng.toFixed(4))) });
  return null;
}

function Recenter({ value }: { value: Props["value"] }) {
  const map = useMap();
  useEffect(() => { if (value) map.panTo([value.lat, value.lon]); }, [value, map]);
  return null;
}

/** Click the map to choose a farm location. */
export default function PointPickerMap({ value, onPick, nearest }: Props) {
  const [shapes, setShapes] = useState<FeatureCollection | null>(null);
  useEffect(() => { loadDistrictsGeoJson().then(setShapes); }, []);
  return (
    <div dir="ltr" className="rounded-xl overflow-hidden cursor-crosshair" style={{ height: 420 }}>
      <MapContainer center={LEBANON_CENTER} zoom={8} minZoom={7} style={{ height: "100%", width: "100%" }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                   url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {shapes && <GeoJSON data={shapes} style={{ fill: false, color: "#2F5233", weight: 1, opacity: 0.6 }} interactive={false} />}
        <ClickHandler onPick={onPick} />
        <Recenter value={value} />
        {nearest && (
          <CircleMarker center={[nearest.lat, nearest.lon]} radius={6}
                        pathOptions={{ color: "#fff", weight: 2, fillColor: LEVEL_COLOR.watch, fillOpacity: 1 }} />
        )}
        {value && (
          <CircleMarker center={[value.lat, value.lon]} radius={9}
                        pathOptions={{ color: "#fff", weight: 3, fillColor: LEVEL_COLOR.normal, fillOpacity: 1 }} />
        )}
      </MapContainer>
    </div>
  );
}
