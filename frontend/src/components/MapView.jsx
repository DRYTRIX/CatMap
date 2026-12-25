import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  MapContainer,
  Marker,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";
import MarkerClusterGroupImport from "react-leaflet-cluster";

// Vite 8 + "type":"module" can resolve CJS default exports as the module namespace.
const MarkerClusterGroup =
  MarkerClusterGroupImport?.default ?? MarkerClusterGroupImport;
import { DOTS_PAGE_SIZE, fetchClusters, fetchDots } from "../api";
import { useDebouncedCallback } from "../hooks/useDebouncedCallback";
import { getPosition } from "../lib/geolocate";
import { busiestBounds, loadSavedView, saveView, viewFromUrl, WORLD_VIEW } from "../lib/mapView";
import { catIcon, clusterIcon, serverClusterIcon } from "../lib/markers";
import { OSM_TILE_PROPS } from "../lib/osmTiles";
import SightingList from "./SightingList";
import { useToast } from "./Toast";
import { sightingTitle } from "../lib/sightingTitle";

// Below this zoom the server aggregates into a grid (counts everything, never
// drops dots); at or above it we fetch exact dots and cluster them client-side.
const CLUSTER_ZOOM = 12;

function BoundsWatcher({ onChange, onUserMove }) {
  const map = useMapEvents({
    moveend: () => {
      emit();
      saveView(map.getCenter(), map.getZoom());
    },
    zoomend: () => emit(),
    dragstart: () => onUserMove?.(),
  });
  function emit() {
    const b = map.getBounds();
    onChange(
      {
        minLat: b.getSouth(),
        maxLat: b.getNorth(),
        minLng: b.getWest(),
        maxLng: b.getEast(),
      },
      map.getZoom()
    );
  }
  useEffect(() => emit(), []); // eslint-disable-line
  return null;
}

// One-shot geolocate on first load to center on the user. Defined at module
// scope so it isn't remounted (and re-triggered) on every MapView render.
function GeolocateOnce({ onLocated }) {
  const map = useMap();
  useEffect(() => {
    getPosition({ highAccuracy: false })
      .then((pos) => {
        onLocated?.();
        map.setView([pos.coords.latitude, pos.coords.longitude], 13);
      })
      .catch(() => {});
  }, [map]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

export default function MapView({
  refreshKey,
  filters,
  viewMode = "map",
  onMapReady,
  onCountChange,
  onSelect,
  onAddHere,
  filtersActive = false,
  onClearFilters,
  locateOnStart = true,
}) {
  const [dots, setDots] = useState([]);
  const [clusters, setClusters] = useState([]);
  const [loadedOnce, setLoadedOnce] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const viewRef = useRef(null); // { bbox, zoom }
  const abortRef = useRef(null);
  const mapRef = useRef(null);
  // Returning visitors reopen where they left off; first-timers get located,
  // or failing that, shown where most cats are (see busiestBounds).
  const [savedView] = useState(
    () => viewFromUrl() || (locateOnStart ? loadSavedView() : null),
  );
  const autoFitRef = useRef(locateOnStart && !savedView);
  const toast = useToast();
  const { t } = useTranslation();

  const load = useCallback(
    async (bbox, zoom) => {
      if (!bbox) return;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      try {
        // The list view always needs individual sightings; the map aggregates
        // into server-side clusters when zoomed out so no dots are dropped.
        if (viewMode !== "list" && zoom < CLUSTER_ZOOM) {
          const data = await fetchClusters(bbox, zoom, filters, controller.signal);
          if (autoFitRef.current) {
            autoFitRef.current = false;
            const bounds = busiestBounds(data);
            if (bounds && mapRef.current) {
              // The move reloads for the new view; show what we have meanwhile.
              mapRef.current.fitBounds(bounds, { padding: [40, 40], maxZoom: 12 });
            }
          }
          setClusters(data);
          setDots([]);
          onCountChange?.(data.reduce((sum, c) => sum + c.count, 0));
        } else {
          const data = await fetchDots(bbox, filters, controller.signal);
          setDots(data);
          setClusters([]);
          onCountChange?.(data.length);
        }
        setLoadedOnce(true);
        setLoadError(false);
      } catch (err) {
        // Ignore aborts; keep existing markers on transient errors.
        // The banner (role="status") reports it; no duplicate toast.
        if (err.name !== "AbortError") setLoadError(true);
      }
    },
    [filters, viewMode, onCountChange]
  );

  async function loadMore() {
    if (!viewRef.current || loadingMore) return;
    setLoadingMore(true);
    try {
      const more = await fetchDots(viewRef.current.bbox, filters, undefined, {
        offset: dots.length,
      });
      const seen = new Set(dots.map((d) => d.id));
      const merged = [...dots, ...more.filter((d) => !seen.has(d.id))];
      setDots(merged);
      onCountChange?.(merged.length);
    } catch {
      toast.error(t("map.fetchError"));
    } finally {
      setLoadingMore(false);
    }
  }

  function retryLoad() {
    if (viewRef.current) load(viewRef.current.bbox, viewRef.current.zoom);
  }

  const debouncedLoad = useDebouncedCallback(load, 350);

  // Reload immediately when a new sighting is posted, or when filters change.
  useEffect(() => {
    if (refreshKey > 0 && viewRef.current) {
      load(viewRef.current.bbox, viewRef.current.zoom);
    }
  }, [refreshKey, load]);

  // Reload when filters change or the map/list view toggles.
  useEffect(() => {
    if (viewRef.current) load(viewRef.current.bbox, viewRef.current.zoom);
  }, [filters, viewMode]); // eslint-disable-line react-hooks/exhaustive-deps

  // Refetch when the tab regains visibility/focus, so changes made elsewhere
  // (e.g. an admin deleting a cat on /admin, or a sighting added in another tab)
  // are reflected without a manual reload.
  useEffect(() => {
    function refreshIfVisible() {
      if (document.visibilityState === "visible" && viewRef.current) {
        load(viewRef.current.bbox, viewRef.current.zoom);
      }
    }
    document.addEventListener("visibilitychange", refreshIfVisible);
    window.addEventListener("focus", refreshIfVisible);
    return () => {
      document.removeEventListener("visibilitychange", refreshIfVisible);
      window.removeEventListener("focus", refreshIfVisible);
    };
  }, [load]);

  const isEmpty = loadedOnce && dots.length === 0 && clusters.length === 0;

  return (
    <>
      <MapContainer
        center={(savedView || WORLD_VIEW).center}
        zoom={(savedView || WORLD_VIEW).zoom}
        worldCopyJump
        zoomControl={false}
        attributionControl={false}
        style={{ height: "100%", width: "100%" }}
        ref={(m) => {
          mapRef.current = m;
          onMapReady?.(m);
        }}
      >
        <TileLayer {...OSM_TILE_PROPS} />
        {locateOnStart && !savedView && (
          <GeolocateOnce onLocated={() => (autoFitRef.current = false)} />
        )}
        <BoundsWatcher
          onUserMove={() => (autoFitRef.current = false)}
          onChange={(bbox, zoom) => {
            viewRef.current = { bbox, zoom };
            debouncedLoad(bbox, zoom);
          }}
        />

        {clusters.length > 0 &&
          clusters.map((c) => (
            <Marker
              key={`c-${c.lat}-${c.lng}`}
              position={[c.lat, c.lng]}
              icon={serverClusterIcon(c.count)}
              title={t("map.clusterCount", { count: c.count })}
              alt={t("map.clusterCount", { count: c.count })}
              eventHandlers={{
                click: () => {
                  const map = mapRef.current;
                  if (!map) return;
                  // Zoom to fit the cats in this cell so the result is predictable;
                  // fall back to a centroid drill-in if bounds are missing.
                  if (c.min_lat != null) {
                    map.flyToBounds(
                      [
                        [c.min_lat, c.min_lng],
                        [c.max_lat, c.max_lng],
                      ],
                      { padding: [40, 40], maxZoom: 17 }
                    );
                  } else {
                    const next = Math.min(map.getZoom() + 3, CLUSTER_ZOOM + 2);
                    map.flyTo([c.lat, c.lng], next);
                  }
                },
              }}
            />
          ))}

        {dots.length > 0 && (
          <MarkerClusterGroup
            chunkedLoading
            showCoverageOnHover={false}
            maxClusterRadius={50}
            iconCreateFunction={clusterIcon}
          >
            {dots.map((d) => {
              const label = sightingTitle(d, t);
              return (
                <Marker
                  key={d.id}
                  position={[d.lat, d.lng]}
                  icon={catIcon(d.confirmations_count, d.stale, d.kind)}
                  title={label}
                  alt={label}
                  eventHandlers={{ click: () => onSelect?.(d.id) }}
                />
              );
            })}
          </MarkerClusterGroup>
        )}
      </MapContainer>

      {loadError && (
        <div className="map-error-banner" role="status">
          <span>{t("map.fetchError")}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={retryLoad}>
            {t("map.retryLoad")}
          </button>
        </div>
      )}

      {viewMode === "list" ? (
        <SightingList
          dots={dots}
          loadedOnce={loadedOnce}
          onSelect={onSelect}
          hasMore={dots.length >= DOTS_PAGE_SIZE}
          loadingMore={loadingMore}
          onLoadMore={loadMore}
        />
      ) : (
        isEmpty && (
          <div className="empty-hint">
            {filtersActive ? t("map.emptyFiltered") : t("map.emptyArea")}
            {filtersActive && onClearFilters ? (
              <button type="button" className="empty-hint-cta" onClick={onClearFilters}>
                {t("map.clearFilters")}
              </button>
            ) : onAddHere && (
              <button type="button" className="empty-hint-cta" onClick={onAddHere}>
                {t("map.addFirstHere")}
              </button>
            )}
          </div>
        )
      )}
    </>
  );
}
