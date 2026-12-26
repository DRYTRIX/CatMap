import { useState } from "react";
import { useTranslation } from "react-i18next";
import { track } from "../analytics";
import { DONATE_URL, canAskForSupport, snoozeSupport, supportSnoozed } from "../lib/support";

/**
 * A friendly "buy us a coffee" card. Web only (see lib/support.js). With
 * `dismissible`, "Not now" hides every dismissible card for 60 days; the
 * reunion card isn't dismissible because it only shows once per post.
 */
export default function SupportCard({ placement, dismissible = false, message }) {
  const { t } = useTranslation();
  const [hidden, setHidden] = useState(() => dismissible && supportSnoozed());

  if (hidden || !canAskForSupport()) return null;

  return (
    <aside className="support-card" aria-label={t("support.label")}>
      <span className="support-card-icon" aria-hidden="true">
        ☕
      </span>
      <div className="support-card-body">
        <p>{message || t("support.text")}</p>
        <div className="support-card-actions">
          <a
            className="btn btn-primary"
            href={DONATE_URL}
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => track("support_coffee", { placement })}
          >
            {t("support.button")}
          </a>
          {dismissible && (
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => {
                snoozeSupport();
                setHidden(true);
                track("support_dismiss", { placement });
              }}
            >
              {t("support.notNow")}
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
