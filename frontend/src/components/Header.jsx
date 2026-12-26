import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import SearchBar from "./SearchBar";
import { fetchStats } from "../api";
import { track } from "../analytics";
import { getTheme, setTheme, watchSystemTheme } from "../lib/theme";
import LanguageSwitcher from "./LanguageSwitcher";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faPlus, faPiggyBank, faSun, faMoon, faBell, faGear } from "@fortawesome/free-solid-svg-icons";
import { canAskForSupport } from "../lib/support";

/** Solid site header: brand + counts, search, and the Add action. */
export default function Header({
  count,
  map,
  onAdd,
  donateURL,
  refreshKey = 0,
  unreadCount = 0,
  queueCount = 0,
  onNotifications,
  onSettings,
  onQueue,
  onSelectSighting,
}) {
  const { t } = useTranslation();
  const [globalTotal, setGlobalTotal] = useState(null);
  const [theme, setThemeState] = useState(getTheme);

  // Re-fetch when refreshKey changes (after a create/delete) so the worldwide
  // total stays in sync instead of going stale after the initial load.
  useEffect(() => {
    let active = true;
    fetchStats()
      .then((data) => active && setGlobalTotal(data.total_cats))
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [refreshKey]);

  useEffect(() => watchSystemTheme(setThemeState), []);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    setThemeState(next);
    track("theme_toggle", { theme: next });
  }

  return (
    <header className="site-header">
      <div className="brand">
        <span className="brand-badge" aria-hidden="true">
          🐱
        </span>
        <h1 className="brand-name">{t("header.brand")}</h1>
        {globalTotal !== null && (
          <span className="brand-count brand-count-global">
            {t("header.worldwide", { count: globalTotal })}
          </span>
        )}
        {count !== null && (
          <span className="brand-count">{t("header.inView", { count })}</span>
        )}
      </div>

      <SearchBar map={map} onSelectSighting={onSelectSighting} />
      <div className="header-actions">
        {queueCount > 0 && (
          <button
            type="button"
            className="queue-badge"
            title={t("header.pendingUploads")}
            aria-label={t("header.pendingUploads")}
            onClick={onQueue}
          >
            {queueCount}
          </button>
        )}
        <button
          type="button"
          className="icon-btn"
          aria-label={t("notifications.title")}
          onClick={onNotifications}
        >
          <FontAwesomeIcon icon={faBell} />
          {unreadCount > 0 && <span className="notif-badge">{unreadCount}</span>}
        </button>
        <button
          type="button"
          className="icon-btn"
          aria-label={t("settings.title")}
          onClick={onSettings}
        >
          <FontAwesomeIcon icon={faGear} />
        </button>
        <LanguageSwitcher />
        <button
          type="button"
          className="icon-btn theme-toggle"
          aria-label={t("header.toggleTheme")}
          onClick={toggleTheme}
        >
          <FontAwesomeIcon icon={theme === "dark" ? faSun : faMoon} />
        </button>
        {donateURL && canAskForSupport() && (
          <button
            type="button"
            className="btn btn-primary add-btn donate-btn"
            aria-label={t("header.donate")}
            onClick={() => {
              track("donate_click", { placement: "header" });
              window.open(donateURL, "_blank", "noopener,noreferrer");
            }}
          >
            <span className="add-btn-plus" aria-hidden="true">
              <FontAwesomeIcon icon={faPiggyBank} />
            </span>
            <span className="add-btn-label">{t("header.donate")}</span>
          </button>
        )}
        <button
          type="button"
          className="btn btn-primary add-btn"
          aria-label={t("header.addCat")}
          onClick={onAdd}
        >
          <span className="add-btn-plus" aria-hidden="true">
            <FontAwesomeIcon icon={faPlus} />
          </span>
          <span className="add-btn-label add-btn-label-full">{t("header.addCat")}</span>
          <span className="add-btn-label add-btn-label-short" aria-hidden="true">
            {t("header.addCatShort")}
          </span>
        </button>
      </div>
    </header>
  );
}
