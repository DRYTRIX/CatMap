import { useEffect, useState } from "react";
import { seenTime } from "../lib/seenAt";
import { useTranslation } from "react-i18next";
import { assetUrl, fetchNearbySinceMissing } from "../api";
import { sightingTitle } from "../lib/sightingTitle";
import { timeAgo } from "../lib/time";

/**
 * On a missing-cat post: every sighting within the alert radius since the cat
 * went missing (plus look-alikes further away), so owners and helpers can
 * check each one. Photos that look like the cat come first, then newest.
 */
export default function MissingNearby({ sightingId, catName, mine, onSelect }) {
  const { t } = useTranslation();
  const [items, setItems] = useState(null);

  useEffect(() => {
    const ctrl = new AbortController();
    setItems(null);
    fetchNearbySinceMissing(sightingId, ctrl.signal)
      // Stable sort: look-alikes first, otherwise keep the server's newest-first.
      .then((rows) => setItems([...rows].sort((a, b) => b.looks_alike - a.looks_alike)))
      .catch((e) => e?.name !== "AbortError" && setItems([]));
    return () => ctrl.abort();
  }, [sightingId]);

  return (
    <section className="missing-nearby" aria-labelledby="missing-nearby-title">
      <h3 id="missing-nearby-title" className="missing-nearby-title">
        {t("missingNearby.title")}
      </h3>
      {items === null && <div className="skeleton skeleton-line" />}
      {items?.length === 0 && (
        <p className="hint">{mine ? t("missingNearby.emptyMine") : t("missingNearby.empty")}</p>
      )}
      {items?.length > 0 && (
        <div className="sighting-list" role="list">
          {items.map((d) => (
            <div key={d.id} role="listitem">
            <button
              type="button"
              className="sighting-list-item"
              onClick={() => onSelect?.(d.id)}
            >
              <img className="sighting-list-thumb" src={assetUrl(d.thumbnail_url)} alt="" loading="lazy" />
              <div className="sighting-list-body">
                <p className="sighting-list-desc">
                  {d.looks_alike && (
                    <span className="match-badge">
                      {catName
                        ? t("missingNearby.looksLikeNamed", { name: catName })
                        : t("missingNearby.looksLike")}
                    </span>
                  )}
                  {sightingTitle(d, t)}
                </p>
                <p className="sighting-list-meta">
                  {t("missingNearby.distance", { distance: d.distance_km })} · {timeAgo(seenTime(d))}
                </p>
              </div>
            </button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
