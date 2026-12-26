import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { fetchPartners } from "../api";
import { track } from "../analytics";

const DEFAULT_TIPS = ["tracker", "chip", "catflap", "tag"].map((key) => ({ key }));
const ICONS = { tracker: "📡", chip: "🔖", catflap: "🚪", tag: "🏷️" };

/**
 * "Keep them safe from now on": prevention tips, each with an affiliate
 * partner link when one is configured on the server (GET /partners).
 * The disclosure is shown whenever a link is.
 */
export default function SafetyTips({ placement, title }) {
  const { t } = useTranslation();
  const [tips, setTips] = useState(DEFAULT_TIPS);

  useEffect(() => {
    let live = true;
    fetchPartners().then((list) => {
      if (live && list.length) setTips(list);
    });
    return () => {
      live = false;
    };
  }, []);

  const hasLinks = tips.some((tip) => tip.url);

  return (
    <section className="safety-tips" aria-labelledby={`safety-${placement}`}>
      <h3 id={`safety-${placement}`}>{title || t("safety.title")}</h3>
      <ul>
        {tips.map((tip) => (
          <li key={tip.key}>
            <span className="safety-icon" aria-hidden="true">
              {ICONS[tip.key] || "🐾"}
            </span>
            <span>
              <strong>{t(`safety.tips.${tip.key}.title`)}</strong>{" "}
              {t(`safety.tips.${tip.key}.text`)}
              {tip.url && (
                <>
                  {" "}
                  <a
                    className="safety-link"
                    href={tip.url}
                    target="_blank"
                    rel="sponsored noopener noreferrer"
                    onClick={() => track("partner_click", { partner: tip.key, placement })}
                  >
                    {t("safety.see", { name: tip.name || t(`safety.tips.${tip.key}.product`) })}
                  </a>
                </>
              )}
            </span>
          </li>
        ))}
      </ul>
      {hasLinks && <p className="safety-note">{t("safety.disclosure")}</p>}
    </section>
  );
}
