/**
 * Build a turn-by-turn directions link to a sighting.
 * Apple devices get Apple Maps (opens the native app); everything else gets
 * Google Maps, which opens the app on Android and the website elsewhere.
 */
export function directionsUrl(lat, lng, userAgent = globalThis.navigator?.userAgent || "") {
  if (lat == null || lng == null) return null;
  const dest = `${Number(lat).toFixed(6)},${Number(lng).toFixed(6)}`;
  if (/iPhone|iPad|iPod|Macintosh/.test(userAgent)) {
    return `https://maps.apple.com/?daddr=${dest}&dirflg=w`;
  }
  return `https://www.google.com/maps/dir/?api=1&destination=${dest}&travelmode=walking`;
}
