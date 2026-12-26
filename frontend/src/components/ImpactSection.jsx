import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { fetchImpact } from "../api";
import SupportCard from "./SupportCard";

export const BADGE_ICONS = {
  first_sighting: "📸",
  spotter: "🔭",
  scout: "🧭",
  confirmer: "✅",
  tipster: "💬",
  search_party: "🔍",
  namer: "🏷️",
  caretaker: "🧡",
  devoted: "🍽️",
  reunion_helper: "🏠",
  hero: "🦸",
};

const STATS = [
  "spotted",
  "tips",
  "search_marks",
  "confirmations",
  "reunions_helped",
  "caring_for",
  "hearts_received",
];

/** "Your impact": what this account has done on CatMap, plus badges. */
export default function ImpactSection() {
  const { t } = useTranslation();
  const [data, setData] = useState(null);

  useEffect(() => {
    const ctrl = new AbortController();
    fetchImpact(ctrl.signal)
      .then(setData)
      .catch(() => {});
    return () => ctrl.abort();
  }, []);

  if (!data) return null;
  const earned = data.badges.filter((b) => b.earned).length;

  return (
    <section className="settings-section impact-section" aria-labelledby="impact-title">
      <h3 id="impact-title">{t("impact.title")}</h3>
      <dl className="stat-tiles impact-stats">
        {STATS.map((key) => (
          <div className="stat-tile" key={key}>
            <dd>{data.stats[key] ?? 0}</dd>
            <dt>{t(`impact.stats.${key}`)}</dt>
          </div>
        ))}
      </dl>

      <h4 className="impact-badges-title">
        {t("impact.badges", { earned, total: data.badges.length })}
      </h4>
      <ul className="badge-grid">
        {data.badges.map((b) => (
          <li key={b.id} className={`badge ${b.earned ? "badge--earned" : ""}`}>
            <span className="badge-icon" aria-hidden="true">
              {BADGE_ICONS[b.id] || "⭐"}
            </span>
            <span className="badge-name">{t(`impact.badge.${b.id}.name`)}</span>
            <span className="badge-desc">{t(`impact.badge.${b.id}.desc`)}</span>
            {!b.earned && (
              <span className="badge-progress">
                <span className="sr-only">{t("impact.progress")}: </span>
                {b.progress}/{b.target}
              </span>
            )}
            {b.earned && <span className="sr-only">{t("impact.earned")}</span>}
          </li>
        ))}
      </ul>
      <SupportCard placement="impact" dismissible />
    </section>
  );
}
