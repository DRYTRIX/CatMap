import { useEffect } from "react";
import { useMap } from "react-leaflet";

/**
 * Small maps inside sheets cover the site footer, so they carry the
 * OpenStreetMap credit themselves — without Leaflet's own prefix.
 * Use with <MapContainer attributionControl> (the default).
 */
export default function OsmCredit() {
  const map = useMap();
  useEffect(() => {
    map.attributionControl?.setPrefix(false);
  }, [map]);
  return null;
}
