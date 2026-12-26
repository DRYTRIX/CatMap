import { useEffect, useState } from "react";
import { seenTime } from "../lib/seenAt";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faXmark } from "@fortawesome/free-solid-svg-icons";
import { assetUrl, fetchRecent, fetchStats } from "../api";
import { getPosition, locateErrorKey } from "../lib/geolocate";
import { timeAgo } from "../lib/time";
import Modal from "./Modal";
import { useToast } from "./Toast";
import { sightingTitle } from "../lib/sightingTitle";
import KindBadge from "./KindBadge";
import SupportCard from "./SupportCard";

const TABS = [
  { id: "all", kind: "", status: "active" },
  { id: "sightings", kind: "sighting", status: "active" },
  { id: "missing", kind: "missing", status: "active" },
  { id: "found", kind: "found", status: "active" },
  { id: "reunited", kind: "missing", status: "found", exclude_outcome: "deceased" },
];

/** Whole days a missing cat was gone (from when it went missing to found). */
function daysMissing(d) {
  if (!d.resolved_at) return null;
  const start = new Date(d.seen_at || d.created_at).getTime();
  const days = Math.floor((new Date(d.resolved_at).getTime() - start) / 864e5);
  return Number.isFinite(days) ? Math.max(0, days) : null;
}

function initialTab() {
  const tab = new URLSearchParams(window.location.search).get("tab");
  return TABS.some((x) => x.id === tab) ? tab : "all";
}

export default function RecentFeedModal({ onClose, onSelect }) {
  const { t } = useTranslation();
  const toast = useToast();
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  const [sort, setSort] = useState("recent");
  const [tab, setTab] = useState(initialTab);
  const [reunited, setReunited] = useState(null);
  const [query, setQuery] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [nearMe, setNearMe] = useState(false);
  const [nearCoords, setNearCoords] = useState(null);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const PAGE = 30;

  useEffect(() => {
    const tmr = setTimeout(() => setDebouncedQ(query.trim()), 300);
    return () => clearTimeout(tmr);
  }, [query]);

  useEffect(() => {
    if (!nearMe) {
      setNearCoords(null);
      return;
    }
    getPosition({ highAccuracy: false })
      .then((pos) =>
        setNearCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude })
      )
      .catch((err) => {
        setNearMe(false);
        toast.error(t(locateErrorKey(err)));
      });
  }, [nearMe, toast, t]);

  useEffect(() => {
    setOffset(0);
  }, [sort, tab, debouncedQ, nearCoords]);

  // Keep the tab in the URL so "/?screen=recent&tab=reunited" can be shared.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("screen") !== "recent") return;
    if (tab === "all") params.delete("tab");
    else params.set("tab", tab);
    window.history.replaceState(window.history.state, "", `/?${params}`);
  }, [tab]);

  useEffect(() => {
    if (tab !== "reunited" || reunited !== null) return;
    fetchStats()
      .then((s) => setReunited(s.reunited ?? 0))
      .catch(() => {});
  }, [tab, reunited]);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    if (offset === 0) {
      setItems(null);
      setError(null);
    }

    const tabCfg = TABS.find((x) => x.id === tab) || TABS[0];
    const params = {
      limit: PAGE,
      offset,
      sort,
      kind: tabCfg.kind || undefined,
      status: tabCfg.status,
      exclude_outcome: tabCfg.exclude_outcome,
      q: debouncedQ || undefined,
    };
    if (nearCoords) {
      params.near_lat = nearCoords.lat;
      params.near_lng = nearCoords.lng;
      params.radius_km = 10;
    }

    fetchRecent(params, controller.signal)
      .then((data) => {
        if (!active) return;
        setHasMore(data.length >= PAGE);
        setItems((prev) => (offset === 0 ? data : [...(prev || []), ...data]));
      })
      .catch((err) => {
        if (active && err.name !== "AbortError") {
          setError(err.message || t("recentFeed.loadError"));
          if (offset === 0) setItems([]);
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [sort, tab, debouncedQ, nearCoords, offset, t]);

  return (
    <Modal onClose={onClose} labelledBy="recent-feed-title" className="sheet">
      <div className="sheet-handle" aria-hidden="true" />
      <div className="wizard-head">
        <h2 id="recent-feed-title">🌍 {t("recentFeed.title")}</h2>
        <button className="icon-btn" aria-label={t("common.close")} onClick={onClose}>
          <FontAwesomeIcon icon={faXmark} />
        </button>
      </div>

      <div className="recent-feed-tabs" role="tablist">
        {TABS.map((x) => (
          <button
            key={x.id}
            type="button"
            role="tab"
            className={`btn btn-sm ${tab === x.id ? "btn-primary" : "btn-ghost"}`}
            aria-selected={tab === x.id}
            onClick={() => setTab(x.id)}
          >
            {t(`recentFeed.tabs.${x.id}`)}
          </button>
        ))}
      </div>

      <input
        type="search"
        className="recent-feed-search"
        placeholder={t("recentFeed.searchPlaceholder")}
        aria-label={t("recentFeed.searchPlaceholder")}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />

      <div className="recent-feed-sort" role="group" aria-label={t("recentFeed.sortLabel")}>
        <button
          type="button"
          className={`btn btn-sm ${sort === "recent" ? "btn-primary" : "btn-ghost"}`}
          aria-pressed={sort === "recent"}
          onClick={() => setSort("recent")}
        >
          {t("recentFeed.recent")}
        </button>
        <button
          type="button"
          className={`btn btn-sm ${sort === "confirmed" ? "btn-primary" : "btn-ghost"}`}
          aria-pressed={sort === "confirmed"}
          onClick={() => setSort("confirmed")}
        >
          {t("recentFeed.confirmed")}
        </button>
        <label className="checkbox-row near-me-toggle">
          <input type="checkbox" checked={nearMe} onChange={(e) => setNearMe(e.target.checked)} />
          {t("recentFeed.nearMe")}
        </label>
      </div>

      {tab === "reunited" && reunited > 0 && (
        <p className="reunited-banner">
          <span aria-hidden="true">🏠 </span>
          {t("recentFeed.reunitedCount", { count: reunited })}
        </p>
      )}
      {tab === "reunited" && reunited > 0 && (
        <SupportCard placement="reunited_feed" dismissible message={t("support.reunited")} />
      )}

      {items === null && (
        <>
          <div className="skeleton skeleton-line" />
          <div className="skeleton skeleton-line short" />
        </>
      )}

      {error && <p className="error">{error}</p>}

      {items?.length === 0 && !error && (
        <div className="sighting-list-empty">{t("recentFeed.empty")}</div>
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
                <p className="sighting-list-desc">
                  <KindBadge kind={d.kind} status={d.status} />
                  {sightingTitle(d, t)}
                </p>
                {d.kind === "missing" && d.status === "found" ? (
                  <>
                    <p className="sighting-list-meta">
                      {t(`sighting.outcome.${d.found_outcome || "returned_home"}`)}
                      {daysMissing(d) !== null && (
                        <> · {t("recentFeed.missingFor", { count: daysMissing(d) })}</>
                      )}
                    </p>
                    {d.story_public && d.found_story && (
                      <p className="reunion-story">“{d.found_story}”</p>
                    )}
                  </>
                ) : (
                  <p className="sighting-list-meta">
                    🐱 {timeAgo(seenTime(d))} ·{" "}
                    {t("common.confirmations", { count: d.confirmations_count })}
                  </p>
                )}
              </div>
            </button>
            </div>
          ))}
        </div>
      )}

      {hasMore && items && items.length > 0 && (
        <button
          type="button"
          className="btn btn-ghost btn-block"
          onClick={() => setOffset((o) => o + PAGE)}
        >
          {t("recentFeed.loadMore")}
        </button>
      )}
    </Modal>
  );
}
