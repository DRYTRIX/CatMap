import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faXmark } from "@fortawesome/free-solid-svg-icons";
import { flushQueue, listPending, removePending } from "../lib/offlineQueue";
import Modal from "./Modal";
import { useToast } from "./Toast";

/** Manage offline sighting uploads waiting to sync. */
export default function OfflineQueueModal({ onClose, onFlushed }) {
  const { t } = useTranslation();
  const toast = useToast();
  const [items, setItems] = useState(null);
  const [busy, setBusy] = useState(false);
  const [activeId, setActiveId] = useState(null);
  const [progress, setProgress] = useState(0);
  const [failures, setFailures] = useState({});

  function reload() {
    listPending()
      .then(setItems)
      .catch(() => setItems([]));
  }

  useEffect(() => {
    reload();
  }, []);

  async function onRetry() {
    setBusy(true);
    setFailures({});
    try {
      await flushQueue({
        onItemStart: (item) => {
          setActiveId(item.id);
          setProgress(0);
        },
        // flushQueue processes one item at a time, so any progress event
        // during this call always belongs to the item onItemStart just set.
        onProgress: (_id, pct) => setProgress(pct),
        onItemDone: () => onFlushed?.(),
        onItemFailed: (err, item) => {
          setFailures((f) => ({ ...f, [item.id]: err.message }));
          toast.error(err.message);
        },
      });
      reload();
      toast.success(t("offline.retryDone"));
      onFlushed?.();
    } catch (e) {
      toast.error(e.message);
    } finally {
      setActiveId(null);
      setProgress(0);
      setBusy(false);
    }
  }

  async function onRemove(id) {
    setBusy(true);
    try {
      await removePending(id);
      setFailures((f) => {
        if (!(id in f)) return f;
        const next = { ...f };
        delete next[id];
        return next;
      });
      reload();
      onFlushed?.();
    } catch (e) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal onClose={onClose} labelledBy="offline-queue-title" className="sheet">
      <div className="sheet-handle" aria-hidden="true" />
      <div className="wizard-head">
        <h2 id="offline-queue-title">{t("offline.queueTitle")}</h2>
        <button className="icon-btn" aria-label={t("common.close")} onClick={onClose}>
          <FontAwesomeIcon icon={faXmark} />
        </button>
      </div>

      <p className="hint">{t("offline.queueHint")}</p>

      {items === null && <div className="skeleton skeleton-line" />}

      {items?.length === 0 && (
        <div className="sighting-list-empty">{t("offline.queueEmpty")}</div>
      )}

      {items && items.length > 0 && (
        <>
          <ul className="comment-list">
            {items.map((item) => (
              <li key={item.id} className="comment-item">
                <p className="comment-text">
                  {item.description || t("common.catSighting")}
                </p>
                <p className="comment-meta">
                  {item.kind === "missing"
                    ? t("sighting.missingBadge")
                    : item.kind === "found"
                      ? t("sighting.foundCatBadge")
                      : t("common.catSighting")}
                  {item.queuedAt ? ` · ${new Date(item.queuedAt).toLocaleString(document.documentElement.lang || undefined)}` : ""}
                </p>

                {item.id === activeId && (
                  <div className="progress" aria-label={t("addSighting.uploadProgress")}>
                    <div className="progress-bar" style={{ width: `${progress}%` }} />
                    <span className="progress-label">{progress}%</span>
                  </div>
                )}

                {failures[item.id] && (
                  <p className="comment-meta offline-item-error">{failures[item.id]}</p>
                )}

                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => onRemove(item.id)}
                  disabled={busy}
                >
                  {t("common.remove")}
                </button>
              </li>
            ))}
          </ul>
          <button
            type="button"
            className="btn btn-primary btn-block"
            onClick={onRetry}
            disabled={busy || !navigator.onLine}
          >
            {t("offline.retryAll")}
          </button>
        </>
      )}
    </Modal>
  );
}
