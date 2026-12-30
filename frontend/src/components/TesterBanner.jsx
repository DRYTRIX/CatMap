import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faXmark } from "@fortawesome/free-solid-svg-icons";
import BrandMark from "./BrandMark";
import { track } from "../analytics";
import { shouldShowTesterBanner, snoozeTesterBanner } from "../lib/testers";

/**
 * Android phone browsers only, while recruiting: "Help us launch the Android
 * app". Opens the tester screen; "x" hides it for 30 days.
 */
export default function TesterBanner({ onOpen }) {
  const { t } = useTranslation();
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    // After the map has settled, so it doesn't compete with the first view.
    const timer = setTimeout(() => setVisible(shouldShowTesterBanner()), 3000);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (visible) track("tester_banner_view");
  }, [visible]);

  if (!visible) return null;

  function close() {
    snoozeTesterBanner();
    setVisible(false);
    track("tester_banner_dismiss");
  }

  return (
    <aside className="install-banner tester-banner" aria-label={t("testers.bannerLabel")}>
      <span className="install-icon">
        <BrandMark size={30} />
      </span>
      <div className="install-text">
        <strong>{t("testers.bannerTitle")}</strong>
        <span>{t("testers.bannerText")}</span>
      </div>
      <button
        type="button"
        className="btn btn-primary install-action"
        onClick={() => {
          track("tester_banner_click");
          setVisible(false);
          onOpen();
        }}
      >
        {t("testers.bannerAction")}
      </button>
      <button type="button" className="install-close" aria-label={t("testers.bannerDismiss")} onClick={close}>
        <FontAwesomeIcon icon={faXmark} />
      </button>
    </aside>
  );
}
