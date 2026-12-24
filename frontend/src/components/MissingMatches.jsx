import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { assetUrl, fetchMissingMatches } from "../api";

/**
 * On a sighting: open missing-cat reports nearby whose photos look like this
 * cat ("Could this be Luna?"). Renders nothing when there are none, so most
 * sightings look the same as before.
 */
export default function MissingMatches({ sightingId, onSelect }) {
  const { t } = useTranslation();
  const [items, setItems] = useState([]);

  useEffect(() => {
    const ctrl = new AbortController();
    setItems([]);
    fetchMissingMatches(sightingId, ctrl.signal)
      .then(setItems)
      .catch(() => {});
    return () => ctrl.abort();
  }, [sightingId]);

  if (items.length === 0) return null;
  return (
    <section className="missing-matches" aria-labelledby="missing-matches-title">
      <h3 id="missing-matches-title" className="missing-nearby-title">
        {items.length === 1 && items[0].cat_name
          ? t("missingMatches.titleNamed", { name: items[0].cat_name })
          : t("missingMatches.title")}
      </h3>
      <p className="hint">{t("missingMatches.hint")}</p>
      <div className="sighting-list" role="list">
        {items.map((m) => (
          <div key={m.id} role="listitem">
          <button
            type="button"
            className="sighting-list-item"
            onClick={() => onSelect?.(m.id)}
          >
            <img className="sighting-list-thumb" src={assetUrl(m.thumbnail_url)} alt="" loading="lazy" />
            <div className="sighting-list-body">
              <p className="sighting-list-desc">
                <span className="match-badge">
                  {m.looks_alike ? t("missingMatches.veryAlike") : t("missingMatches.alike")}
                </span>
                {m.cat_name || t("missingMatches.unnamed")}
              </p>
              <p className="sighting-list-meta">
                {t("missingMatches.meta", { distance: m.distance_km })}
              </p>
            </div>
          </button>
          </div>
        ))}
      </div>
    </section>
  );
}
