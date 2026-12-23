import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { MapContainer, Marker, TileLayer, useMapEvents } from "react-leaflet";
import { defaultIcon } from "../leafletIcon";
import { OSM_TILE_PROPS } from "../lib/osmTiles";
import { reverseGeocode } from "../api";
import { getPosition, locateErrorKey } from "../lib/geolocate";
import { useToast } from "./Toast";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faLocationDot, faSpinner } from "@fortawesome/free-solid-svg-icons";
function ClickCapture({ onPick }) {
  useMapEvents({
    click(e) {
      onPick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

const WORLD_VIEW = { lat: 20, lng: 0, zoom: 2 };

/**
 * `fallbackView` ({lat, lng, zoom}) is where to open when there is no pin yet,
 * typically the main map's view, so users start from the area they browse.
 */
export default function LocationPicker({ value, onChange, fallbackView = null }) {
  const { t, i18n } = useTranslation();
  const toast = useToast();
  const [map, setMap] = useState(null);
  const [place, setPlace] = useState(null);
  const [locating, setLocating] = useState(false);
  const start = value ? { ...value, zoom: 13 } : fallbackView || WORLD_VIEW;

  // MapContainer only reads center/zoom on mount: follow a pin that is set
  // later (device location arriving, "Add one here") when it is off-screen.
  useEffect(() => {
    if (!map || !value) return;
    if (!map.getBounds().contains([value.lat, value.lng])) {
      map.setView([value.lat, value.lng], Math.max(map.getZoom(), 13));
    }
  }, [map, value]);

  function useMyLocation() {
    setLocating(true);
    getPosition({ highAccuracy: true })
      .then((pos) => {
        const { latitude, longitude } = pos.coords;
        onChange({ lat: latitude, lng: longitude });
        if (map) map.setView([latitude, longitude], 15);
      })
      .catch((err) => toast.error(t(locateErrorKey(err))))
      .finally(() => setLocating(false));
  }

  // The small map has no room for Leaflet's "Leaflet 🇺🇦" prefix; keep the
  // required OpenStreetMap credit only.
  useEffect(() => {
    map?.attributionControl?.setPrefix(false);
  }, [map]);

  // Show the pin as a street name ("Near Kerkstraat, Ghent"). Debounced so
  // dragging the pin doesn't hammer Nominatim (1 request/second policy).
  useEffect(() => {
    setPlace(null);
    if (!value) return undefined;
    const ctrl = new AbortController();
    const timer = setTimeout(() => {
      reverseGeocode(value.lat, value.lng, ctrl.signal, i18n.resolvedLanguage).then(
        (name) => !ctrl.signal.aborted && setPlace(name),
      );
    }, 700);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [value?.lat, value?.lng, i18n.resolvedLanguage]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <p className="hint">{t("locationPicker.hint")}</p>
        <button
          type="button"
          className="btn btn-ghost"
          onClick={useMyLocation}
          disabled={locating}
        >
          {locating ? (
            <>
              <FontAwesomeIcon icon={faSpinner} spin /> {t("locationPicker.locating")}
            </>
          ) : (
            <>
              <FontAwesomeIcon icon={faLocationDot} /> {t("locationPicker.myLocation")}
            </>
          )}
        </button>
      </div>
      <div className="picker-map">
        <MapContainer
          center={[start.lat, start.lng]}
          zoom={start.zoom}
          style={{ height: "100%", width: "100%" }}
          ref={setMap}
        >
          <TileLayer {...OSM_TILE_PROPS} />
          <ClickCapture onPick={(lat, lng) => onChange({ lat, lng })} />
          {value && (
            <Marker
              position={[value.lat, value.lng]}
              draggable
              icon={defaultIcon}
              eventHandlers={{
                dragend(e) {
                  const { lat, lng } = e.target.getLatLng();
                  onChange({ lat, lng });
                },
              }}
            />
          )}
        </MapContainer>
      </div>
      {value && (
        <p className="hint picker-place" aria-live="polite">
          <FontAwesomeIcon icon={faLocationDot} aria-hidden="true" />{" "}
          {place
            ? t("sighting.near", { place })
            : t("locationPicker.selected", {
                lat: value.lat.toFixed(5),
                lng: value.lng.toFixed(5),
              })}
        </p>
      )}
    </div>
  );
}
