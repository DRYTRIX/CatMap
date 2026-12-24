import { useEffect, useState } from "react";
import { seenTime } from "../lib/seenAt";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faXmark } from "@fortawesome/free-solid-svg-icons";
import { assetUrl, fetchSighting } from "../api";
import { getFavorites, onFavoritesChanged, removeFavorite } from "../lib/hearts";
import { timeAgo } from "../lib/time";
import Modal from "./Modal";
import { sightingTitle } from "../lib/sightingTitle";

/**
 * Bottom sheet listing the sightings saved to favorites (localStorage).
 * Fetches each sighting's current details; drops any that no longer exist.
 *
 * Props: onClose, onSelect(id) — opens that sighting's detail sheet.
 */
export default function FavoritesModal({ onClose, onSelect }) {
  const { t } = useTranslation();
  const [items, setItems] = useState(null);

  useEffect(() => {
    let active = true;

    async function load() {
      const ids = [...getFavorites()].filter((id) => !String(id).startsWith("cat:"));
      const results = await Promise.all(
        ids.map(async (id) => {
          try {
            return await fetchSighting(id);
          } catch {
            removeFavorite(id);
            return null;
          }
        })
      );
      if (active) setItems(results.filter(Boolean));
    }

    load();
    const off = onFavoritesChanged(load);
    return () => {
      active = false;
      off();
    };
  }, []);

  return (
    <Modal onClose={onClose} labelledBy="favorites-title" className="sheet">
      <div className="sheet-handle" aria-hidden="true" />
      <div className="wizard-head">
        <h2 id="favorites-title">❤️ {t("favorites.title")}</h2>
        <button className="icon-btn" aria-label={t("common.close")} onClick={onClose}>
          <FontAwesomeIcon icon={faXmark} />
        </button>
      </div>

      {items === null && (
        <>
          <div className="skeleton skeleton-line" />
          <div className="skeleton skeleton-line short" />
        </>
      )}

      {items?.length === 0 && (
        <div className="sighting-list-empty">{t("favorites.empty")}</div>
      )}

      {items && items.length > 0 && (
        <div className="sighting-list" role="list">
          {items.map((d) => (
            <div key={d.id} role="listitem">
            <button
              type="button"
              className="sighting-list-item"
              onClick={() => onSelect(d.id)}
            >
              <img
                className="sighting-list-thumb"
                src={assetUrl(d.thumbnail_url)}
                alt=""
                loading="lazy"
              />
              <div className="sighting-list-body">
                <p className="sighting-list-desc">{sightingTitle(d, t)}</p>
                <p className="sighting-list-meta">
                  🐱 {timeAgo(seenTime(d))} · {t("common.confirmations", { count: d.confirmations_count })}
                </p>
              </div>
            </button>
            </div>
          ))}
        </div>
      )}
    </Modal>
  );
}
