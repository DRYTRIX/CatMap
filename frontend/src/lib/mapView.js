// Where the map opens: the last view a visitor used, or — on a first visit
// without location access — the area where most cats are, instead of an
// ocean-centred world map.

const KEY = "catmap_map_view";
export const WORLD_VIEW = { center: [20, 0], zoom: 3 };

export function loadSavedView(storage = globalThis.localStorage) {
  try {
    const v = JSON.parse(storage?.getItem(KEY) || "null");
    if (
      v &&
      Number.isFinite(v.lat) &&
      Number.isFinite(v.lng) &&
      Number.isFinite(v.zoom) &&
      Math.abs(v.lat) <= 90 &&
      v.zoom >= 2 &&
      v.zoom <= 19
    ) {
      return { center: [v.lat, v.lng], zoom: v.zoom };
    }
  } catch {
    /* corrupt or unavailable storage: fall back */
  }
  return null;
}

/**
 * A view from the link itself: "?at=51.02,4.47,13" (lat, lng, zoom), used by
 * the area pages' "Open the map" button. Wins over the saved view.
 */
export function viewFromUrl(search = globalThis.location?.search || "") {
  const at = new URLSearchParams(search).get("at");
  if (!at) return null;
  const [lat, lng, zoom = 13] = at.split(",").map(Number);
  if (![lat, lng, zoom].every(Number.isFinite)) return null;
  if (Math.abs(lat) > 90 || Math.abs(lng) > 180) return null;
  return { center: [lat, lng], zoom: Math.min(18, Math.max(3, Math.round(zoom))) };
}

export function saveView(center, zoom, storage = globalThis.localStorage) {
  try {
    // Normalise longitude: worldCopyJump can report values outside ±180.
    const lng = ((((center.lng + 180) % 360) + 360) % 360) - 180;
    storage?.setItem(
      KEY,
      JSON.stringify({
        lat: Number(center.lat.toFixed(5)),
        lng: Number(lng.toFixed(5)),
        zoom: Math.round(zoom),
      }),
    );
  } catch {
    /* private mode / quota: not worth surfacing */
  }
}

/**
 * Bounds covering the busiest clusters (at least `share` of all cats), so a
 * few far-flung sightings don't stretch the view across an ocean.
 * Returns [[south, west], [north, east]] or null.
 */
export function busiestBounds(clusters, share = 0.7) {
  const usable = (clusters || []).filter((c) => c.count > 0 && Number.isFinite(c.lat));
  if (!usable.length) return null;
  const total = usable.reduce((sum, c) => sum + c.count, 0);
  const sorted = [...usable].sort((a, b) => b.count - a.count);
  let south = 90;
  let west = 180;
  let north = -90;
  let east = -180;
  let covered = 0;
  for (const c of sorted) {
    south = Math.min(south, c.min_lat ?? c.lat);
    west = Math.min(west, c.min_lng ?? c.lng);
    north = Math.max(north, c.max_lat ?? c.lat);
    east = Math.max(east, c.max_lng ?? c.lng);
    covered += c.count;
    if (covered >= total * share) break;
  }
  return [
    [south, west],
    [north, east],
  ];
}
