import { createSighting } from "../api";

const DB_NAME = "catmap_offline";
const STORE = "pending_sightings";

function openDb() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => {
      req.result.createObjectStore(STORE, { keyPath: "id", autoIncrement: true });
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function queueSighting(payload) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).add({ ...payload, queuedAt: Date.now() });
    tx.oncomplete = () => resolve(true);
    tx.onerror = () => reject(tx.error);
  });
}

/** Abandoned queue entries older than this are dropped (privacy + storage hygiene). */
export const QUEUE_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;

/**
 * Pure helper: pick the entries whose `queuedAt` is older than maxAgeMs relative
 * to `now`. Rows created before that field existed (no `queuedAt`) are expired.
 */
export function selectExpired(items, now, maxAgeMs = QUEUE_MAX_AGE_MS) {
  const cutoff = now - maxAgeMs;
  return items.filter((item) => (item.queuedAt ?? 0) < cutoff);
}

/**
 * Delete queued sightings older than maxAgeMs. Returns the number removed.
 */
export async function purgeExpired(maxAgeMs = QUEUE_MAX_AGE_MS) {
  const db = await openDb();
  const items = await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readonly");
    const req = tx.objectStore(STORE).getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => reject(req.error);
  });

  const stale = selectExpired(items, Date.now(), maxAgeMs);
  if (stale.length === 0) return 0;

  await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    const store = tx.objectStore(STORE);
    for (const item of stale) store.delete(item.id);
    tx.oncomplete = resolve;
    tx.onerror = () => reject(tx.error);
  });
  return stale.length;
}

export async function pendingCount() {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readonly");
    const req = tx.objectStore(STORE).count();
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function listPending() {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readonly");
    const req = tx.objectStore(STORE).getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => reject(req.error);
  });
}

export async function removePending(id) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).delete(id);
    tx.oncomplete = () => resolve(true);
    tx.onerror = () => reject(tx.error);
  });
}

export async function flushQueue({ onProgress, onItemStart, onItemDone, onItemFailed } = {}) {
  await purgeExpired().catch(() => {});
  const db = await openDb();
  const items = await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readonly");
    const req = tx.objectStore(STORE).getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => reject(req.error);
  });

  for (const item of items) {
    onItemStart?.(item);
    const files = item.files.map((blob, i) => new File([blob], `photo-${i}.jpg`, { type: blob.type }));
    try {
      const created = await createSighting({
        files,
        lat: item.lat,
        lng: item.lng,
        description: item.description,
        color: item.color,
        isEarTipped: item.isEarTipped,
        isStray: item.isStray,
        kind: item.kind,
        catName: item.catName,
        contact: item.contact,
        contactPublic: item.contactPublic,
        seenAt: item.seenAt,
        onProgress: onProgress ? (pct) => onProgress(item.id, pct) : undefined,
      });
      await new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, "readwrite");
        tx.objectStore(STORE).delete(item.id);
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error);
      });
      onItemDone?.(created);
    } catch (err) {
      // Network/offline errors: stop and keep the item to retry when back online.
      if (isNetworkError(err)) break;
      // Non-retryable failures (e.g. 4xx: rejected photo, invalid coords): drop
      // the item so it can't poison the queue and block everything behind it.
      await new Promise((resolve) => {
        const tx = db.transaction(STORE, "readwrite");
        tx.objectStore(STORE).delete(item.id);
        tx.oncomplete = resolve;
        tx.onerror = resolve;
      });
      onItemFailed?.(err, item);
    }
  }
}

export function isNetworkError(err) {
  const msg = String(err?.message || err || "");
  return (
    !navigator.onLine ||
    msg.includes("Network error") ||
    msg.includes("Failed to fetch")
  );
}

export async function serializeFiles(fileList) {
  const blobs = [];
  for (const f of fileList) {
    blobs.push(f instanceof Blob ? f : new Blob([await f.arrayBuffer()]));
  }
  return blobs;
}
