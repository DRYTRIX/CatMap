import { useTranslation } from "react-i18next";
import { seenTime } from "../lib/seenAt";
import { assetUrl } from "../api";
import { timeAgo } from "../lib/time";
import { sightingTitle } from "../lib/sightingTitle";

/**
 * Scrollable feed of sightings in the current map view, as an alternative to
 * the cluster map. Reuses the same dots already fetched by MapView.
 */
export default function SightingList({
  dots,
  loadedOnce,
  onSelect,
  hasMore = false,
  loadingMore = false,
  onLoadMore,
}) {
  const { t } = useTranslation();

  if (loadedOnce && dots.length === 0) {
    return <div className="sighting-list-empty">{t("map.emptyArea")}</div>;
  }

  return (
    <div className="sighting-list" role="list">
      {dots.map((d) => (
        <div key={d.id} role="listitem">
        <button
          type="button"
          className="sighting-list-item"
          onClick={() => onSelect?.(d.id)}
        >
          <img
            className="sighting-list-thumb"
            src={assetUrl(d.thumbnail_url)}
            alt=""
            loading="lazy"
          />
          <div className="sighting-list-body">
            <p className="sighting-list-desc">
              {d.kind === "missing" && (
                <span className="kind-badge kind-badge--missing kind-badge--sm">
                  {t("sighting.missingBadge")}
                </span>
              )}
              {sightingTitle(d, t)}
            </p>
            <p className="sighting-list-meta">
              🐱 {timeAgo(seenTime(d))} · {t("common.confirmations", { count: d.confirmations_count })}
              {d.hearts_count > 0 ? ` · ♥ ${d.hearts_count}` : ""}
            </p>
          </div>
        </button>
        </div>
      ))}
      {hasMore && onLoadMore && (
        <button
          type="button"
          className="btn btn-ghost sighting-list-more"
          onClick={onLoadMore}
          disabled={loadingMore}
        >
          {t("common.loadMore")}
        </button>
      )}
    </div>
  );
}
