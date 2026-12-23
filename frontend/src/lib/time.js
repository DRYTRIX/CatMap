// Format in the app's language (i18n mirrors it on <html lang>), not the
// browser's: a Dutch UI in an English browser must not say "3 hours ago".
const formatters = new Map();
function relativeFormat() {
  const lang = (typeof document !== "undefined" && document.documentElement.lang) || "en";
  if (!formatters.has(lang)) {
    let rtf;
    try {
      rtf = new Intl.RelativeTimeFormat(lang, { numeric: "auto" });
    } catch {
      rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
    }
    formatters.set(lang, rtf);
  }
  return formatters.get(lang);
}

const UNITS = [
  ["year", 60 * 60 * 24 * 365],
  ["month", 60 * 60 * 24 * 30],
  ["week", 60 * 60 * 24 * 7],
  ["day", 60 * 60 * 24],
  ["hour", 60 * 60],
  ["minute", 60],
];

/** Human-friendly relative time, e.g. "just now", "3 hours ago", "2 days ago". */
export function timeAgo(isoString) {
  const then = new Date(isoString).getTime();
  if (Number.isNaN(then)) return "";
  const diffSeconds = Math.round((then - Date.now()) / 1000); // negative = past

  const rtf = relativeFormat();
  const abs = Math.abs(diffSeconds);
  if (abs < 45) return rtf.format(0, "second"); // "now" / "nu" / "jetzt" / "maintenant"

  for (const [unit, secondsInUnit] of UNITS) {
    if (abs >= secondsInUnit) {
      const value = Math.round(diffSeconds / secondsInUnit);
      return rtf.format(value, unit);
    }
  }
  return rtf.format(0, "second");
}
