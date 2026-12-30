import L from "leaflet";

// A divIcon renders identical HTML for a given (count, stale, kind) variant, and
// Leaflet builds a fresh DOM node per marker from the shared instance — so we can
// cache instances by variant key and avoid rebuilding icon HTML on every render
// for large dot sets. Only a few dozen distinct variants ever exist.
const catIconCache = new Map();
const clusterIconCache = new Map();

// The brand mark (frontend/public/favicon.svg) as a map marker: a pin with cat
// ears. Drawn twice: a white outline underneath, then the coloured shape.
const PIN_SHAPE =
  '<path d="M14 20 L15 3 L28 11 Z M50 20 L49 3 L36 11 Z"/>' +
  '<path d="M32 61 C32 61 9 39 9 27 C9 14 19 7 32 7 C45 7 55 14 55 27 C55 39 32 61 32 61 Z"/>';
const PIN_SVG =
  '<svg class="cat-pin-svg" viewBox="0 0 64 64" aria-hidden="true">' +
  `<g class="cat-pin-outline">${PIN_SHAPE}</g>` +
  `<g class="cat-pin-fill">${PIN_SHAPE}</g>` +
  '<ellipse class="cat-pin-eye" cx="24.5" cy="27" rx="3.2" ry="4.4"/>' +
  '<ellipse class="cat-pin-eye" cx="39.5" cy="27" rx="3.2" ry="4.4"/>' +
  "</svg>";

/**
 * Cat-pin marker with an optional confirmation-count badge, coloured by kind
 * via CSS (`.cat-pin--missing`, `.cat-pin--found`). Missing pins also get a
 * "!" flag and found pins a check, so they differ by more than colour.
 */
export function catIcon(count = 0, stale = false, kind = "sighting") {
  const badgeText = count > 99 ? "99+" : count;
  const isMissing = kind === "missing";
  const isFound = kind === "found";
  const key = `${badgeText}|${stale ? 1 : 0}|${isMissing ? 1 : isFound ? 2 : 0}`;
  const cached = catIconCache.get(key);
  if (cached) return cached;

  const badge =
    count > 0 ? `<span class="cat-pin-badge">${badgeText}</span>` : "";
  const alert = isMissing
    ? `<span class="cat-pin-alert" aria-hidden="true">!</span>`
    : isFound
      ? `<span class="cat-pin-alert cat-pin-alert--found" aria-hidden="true">✓</span>`
      : "";
  const classes = ["cat-pin"];
  if (isMissing) classes.push("cat-pin--missing");
  if (isFound) classes.push("cat-pin--found");
  if (stale) classes.push("cat-pin--stale");
  const icon = L.divIcon({
    className: "cat-pin-wrap",
    html: `<div class="${classes.join(" ")}">${PIN_SVG}${alert}${badge}</div>`,
    iconSize: [36, 40],
    iconAnchor: [18, 39],
    popupAnchor: [0, -36],
  });
  catIconCache.set(key, icon);
  return icon;
}

function clusterBubble(count) {
  let size = "sm";
  if (count >= 100) size = "lg";
  else if (count >= 10) size = "md";
  const label = count > 999 ? "999+" : count;
  const key = `${size}|${label}`;
  const cached = clusterIconCache.get(key);
  if (cached) return cached;

  const icon = L.divIcon({
    className: "cat-cluster-wrap",
    html: `<div class="cat-cluster cat-cluster-${size}"><span>${label}</span></div>`,
    iconSize: [44, 44],
    iconAnchor: [22, 22],
  });
  clusterIconCache.set(key, icon);
  return icon;
}

/** Cluster bubble for client-side (react-leaflet-cluster) clusters. */
export function clusterIcon(cluster) {
  return clusterBubble(cluster.getChildCount());
}

/** Cluster bubble for server-aggregated grid cells (zoomed-out views). */
export function serverClusterIcon(count) {
  return clusterBubble(count);
}
