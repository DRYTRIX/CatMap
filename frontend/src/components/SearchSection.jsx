import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Circle, MapContainer, Marker, Popup, TileLayer, useMapEvents } from "react-leaflet";
import L from "leaflet";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faLocationDot, faSpinner, faTrashCan } from "@fortawesome/free-solid-svg-icons";
import { addSearchMark, deleteSearchMark, fetchSearch } from "../api";
import { getPosition, locateErrorKey } from "../lib/geolocate";
import { OSM_TILE_PROPS } from "../lib/osmTiles";
import { timeAgo } from "../lib/time";
import { track } from "../analytics";
import OsmCredit from "./OsmCredit";
import { useToast } from "./Toast";

export const SEARCH_KINDS = ["searched", "poster", "asked"];
export const SEARCH_ICONS = { searched: "🔍", poster: "📄", asked: "🚪" };
// Most cats that get out are found within a few hundred metres of home.
const SEARCH_RADIUS_M = 500;
const RECENT = 5;

function markIcon(kind, draft = false) {
  return L.divIcon({
    className: "search-mark",
    html: `<span class="search-dot search-dot--${kind}${draft ? " is-draft" : ""}">${SEARCH_ICONS[kind]}</span>`,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });
}

const pinIcon = L.divIcon({
  className: "tip-marker tip-marker--pin",
  html: '<span class="tip-marker-pin"></span>',
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

/** Map view covering the search circle and every mark (all within 5 km). */
export function searchBounds(lat, lng, marks = []) {
  const dLat = (SEARCH_RADIUS_M * 1.15) / 111_320;
  const dLng = dLat / Math.max(Math.cos((lat * Math.PI) / 180), 0.2);
  let [s, w, n, e] = [lat - dLat, lng - dLng, lat + dLat, lng + dLng];
  for (const m of marks) {
    s = Math.min(s, m.lat);
    n = Math.max(n, m.lat);
    w = Math.min(w, m.lng);
    e = Math.max(e, m.lng);
  }
  return [
    [s, w],
    [n, e],
  ];
}

function ClickToPlace({ enabled, onPick }) {
  useMapEvents({
    click(e) {
      if (enabled) onPick({ lat: e.latlng.lat, lng: e.latlng.lng });
    },
  });
  return null;
}

/**
 * On a missing-cat post: a shared map of where people searched, put up
 * posters or asked the neighbours, so helpers spread out instead of all
 * checking the same streets. Anyone can add to it; you can remove your own
 * marks and the owner can tidy any mark on their post.
 */
export default function SearchSection({ sightingId, lat, lng, catName }) {
  const { t } = useTranslation();
  const toast = useToast();
  const [data, setData] = useState(null);
  const [adding, setAdding] = useState(false);
  const [kind, setKind] = useState("searched");
  const [spot, setSpot] = useState(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [locating, setLocating] = useState(false);

  const load = useCallback(
    (signal) =>
      fetchSearch(sightingId, signal)
        .then(setData)
        .catch((e) => e?.name !== "AbortError" && setData(null)),
    [sightingId],
  );

  useEffect(() => {
    const ctrl = new AbortController();
    setData(null);
    setAdding(false);
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  if (!data || (!data.can_add && data.marks.length === 0)) return null;

  function useMyLocation() {
    setLocating(true);
    getPosition({ highAccuracy: true })
      .then((pos) => setSpot({ lat: pos.coords.latitude, lng: pos.coords.longitude }))
      .catch((err) => toast.error(t(locateErrorKey(err))))
      .finally(() => setLocating(false));
  }

  async function onSave(e) {
    e.preventDefault();
    if (!spot || busy) return;
    setBusy(true);
    try {
      const next = await addSearchMark(sightingId, { kind, ...spot, note });
      track("search_mark_add", { kind });
      setData(next);
      setAdding(false);
      setSpot(null);
      setNote("");
      toast.success(t("search.added"));
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function onDelete(markId) {
    setBusy(true);
    try {
      setData(await deleteSearchMark(sightingId, markId));
      toast.success(t("search.removed"));
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  }

  const total = SEARCH_KINDS.reduce((n, k) => n + (data.counts[k] || 0), 0);
  const name = catName?.trim();

  return (
    <section className="search-section" aria-labelledby="search-title">
      <h3 id="search-title">{t("search.title")}</h3>
      <p className="hint">
        {data.helpers > 0
          ? <>
              {t("search.helpers", { count: data.helpers })}
              {data.last_at && <> · {t("search.last", { ago: timeAgo(data.last_at) })}</>}
            </>
          : t("search.empty")}
      </p>
      {total > 0 && (
        <ul className="search-counts" aria-label={t("search.countsLabel")}>
          {SEARCH_KINDS.filter((k) => data.counts[k] > 0).map((k) => (
            <li key={k}>
              <span aria-hidden="true">{SEARCH_ICONS[k]} </span>
              {t(`search.count.${k}`, { count: data.counts[k] })}
            </li>
          ))}
        </ul>
      )}

      <div className={`search-map ${adding ? "is-placing" : ""}`}>
        <MapContainer
          bounds={searchBounds(lat, lng, data.marks)}
          zoomControl={false}
          style={{ height: 220, width: "100%", borderRadius: 12 }}
        >
          <TileLayer {...OSM_TILE_PROPS} />
          <OsmCredit />
          <ClickToPlace enabled={adding} onPick={setSpot} />
          <Circle
            center={[lat, lng]}
            radius={SEARCH_RADIUS_M}
            pathOptions={{ color: "#2a6f6f", weight: 2, dashArray: "6 6", fillOpacity: 0.05 }}
            interactive={false}
          />
          <Marker position={[lat, lng]} icon={pinIcon} interactive={false} keyboard={false} />
          {data.marks.map((m) => (
            <Marker
              key={m.id}
              position={[m.lat, m.lng]}
              icon={markIcon(m.kind)}
              title={t(`search.kinds.${m.kind}`)}
            >
              <Popup>
                <strong>{t(`search.kinds.${m.kind}`)}</strong>
                <br />
                {timeAgo(m.created_at)}
                {m.is_mine && <> · {t("search.byYou")}</>}
                {m.note && <p className="search-popup-note">{m.note}</p>}
              </Popup>
            </Marker>
          ))}
          {adding && spot && (
            <Marker
              position={[spot.lat, spot.lng]}
              icon={markIcon(kind, true)}
              interactive={false}
              keyboard={false}
            />
          )}
        </MapContainer>
      </div>
      <p className="hint search-radius-hint">
        {name
          ? t("search.radiusNamed", { name, distance: SEARCH_RADIUS_M })
          : t("search.radius", { distance: SEARCH_RADIUS_M })}
      </p>

      {data.can_add && !adding && (
        <button
          type="button"
          className="btn btn-primary btn-block"
          onClick={() => setAdding(true)}
        >
          {t("search.add")}
        </button>
      )}

      {adding && (
        <form className="care-form search-form" onSubmit={onSave}>
          <div className="care-kinds" role="radiogroup" aria-label={t("search.kindLabel")}>
            {SEARCH_KINDS.map((k) => (
              <button
                key={k}
                type="button"
                role="radio"
                aria-checked={kind === k}
                className={`care-chip ${kind === k ? "is-active" : ""}`}
                onClick={() => setKind(k)}
              >
                <span aria-hidden="true">{SEARCH_ICONS[k]} </span>
                {t(`search.kinds.${k}`)}
              </button>
            ))}
          </div>
          <div className="row search-place-row">
            <p className="hint" aria-live="polite">
              {spot ? t("search.placed") : t("search.tapMap")}
            </p>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={useMyLocation}
              disabled={locating}
            >
              <FontAwesomeIcon icon={locating ? faSpinner : faLocationDot} spin={locating} />{" "}
              {t("locationPicker.myLocation")}
            </button>
          </div>
          <label className="sr-only" htmlFor="search-note">
            {t("search.notePlaceholder")}
          </label>
          <input
            id="search-note"
            type="text"
            maxLength={140}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t("search.notePlaceholder")}
          />
          <div className="row">
            <button type="submit" className="btn btn-primary" disabled={busy || !spot}>
              {t("search.save")}
            </button>
            <button
              type="button"
              className="link-btn"
              onClick={() => {
                setAdding(false);
                setSpot(null);
              }}
            >
              {t("common.cancel")}
            </button>
          </div>
        </form>
      )}

      {data.marks.length > 0 && (
        <ul className="care-log search-recent" aria-label={t("search.recent")}>
          {data.marks.slice(0, RECENT).map((m) => (
            <li key={m.id}>
              <span className="care-log-icon" aria-hidden="true">
                {SEARCH_ICONS[m.kind]}
              </span>
              <div className="care-log-body">
                <strong>{t(`search.kinds.${m.kind}`)}</strong>
                {m.note && <span> — {m.note}</span>}
                <div className="care-log-meta">
                  {timeAgo(m.created_at)}
                  {m.is_mine && <> · {t("search.byYou")}</>}
                </div>
              </div>
              {(m.is_mine || data.can_moderate) && (
                <button
                  type="button"
                  className="icon-btn"
                  aria-label={t("search.remove")}
                  onClick={() => onDelete(m.id)}
                  disabled={busy}
                >
                  <FontAwesomeIcon icon={faTrashCan} />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
