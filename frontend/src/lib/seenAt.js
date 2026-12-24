import exifrImport from "exifr";

const exifr = exifrImport?.default ?? exifrImport;

/** How far back a "seen at" time may go (matches the backend). */
export const MAX_SEEN_AGE_DAYS = 365;
/** A photo taken longer ago than this pre-fills "when" instead of "now". */
const PREFILL_AFTER_MS = 15 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

const pad = (n) => String(n).padStart(2, "0");

/** Date -> value for <input type="datetime-local"> (local time, minutes). */
export function toLocalInput(date) {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) return "";
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}

/** datetime-local value -> ISO string for the API ("" when empty/invalid). */
export function fromLocalInput(value) {
  if (!value) return "";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "" : d.toISOString();
}

/** Bounds for the input, as datetime-local strings. */
export function seenInputBounds(now = new Date()) {
  return {
    min: toLocalInput(new Date(now.getTime() - MAX_SEEN_AGE_DAYS * DAY_MS + 60 * 1000)),
    max: toLocalInput(now),
  };
}

/** True when a datetime-local value is inside the accepted window. */
export function isSeenInputValid(value, now = new Date()) {
  if (!value) return true;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return false;
  const t = d.getTime();
  return t <= now.getTime() + 5 * 60 * 1000 && t > now.getTime() - MAX_SEEN_AGE_DAYS * DAY_MS;
}

/**
 * A photo's capture time worth pre-filling, or null: only when it's clearly
 * older than "just now" and inside the accepted window.
 */
export function prefillFromCapture(date, now = new Date()) {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) return null;
  const age = now.getTime() - date.getTime();
  if (age < PREFILL_AFTER_MS) return null;
  if (age >= MAX_SEEN_AGE_DAYS * DAY_MS) return null;
  return date;
}

/** Read when a photo was taken from the ORIGINAL file (call before compression). */
export async function readCaptureTime(file) {
  try {
    const tags = await exifr.parse(file, ["DateTimeOriginal", "CreateDate"]);
    const d = tags?.DateTimeOriginal || tags?.CreateDate;
    return d instanceof Date && !Number.isNaN(d.getTime()) ? d : null;
  } catch {
    return null;
  }
}

/** The time to show for a post: when the cat was seen, else when posted. */
export function seenTime(item) {
  return item?.seen_at || item?.created_at;
}
