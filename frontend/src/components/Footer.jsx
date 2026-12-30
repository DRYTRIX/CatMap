import { useTranslation } from "react-i18next";
import { isNativePlatform } from "../lib/platform";
import { track } from "../analytics";
import { DONATE_URL, canAskForSupport } from "../lib/support";

const SITE_URL = "https://drytrix.com";
const GITHUB_URL = "https://github.com/DRYTRIX/CatMap";

/** Attribution strip below the map (in document flow — does not overlay the map). */
export default function Footer() {
  const { t } = useTranslation();

  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <span>
          {t("footer.by")}{" "}
          <a href={SITE_URL} target="_blank" rel="noopener noreferrer" className="site-footer-brand">
            <img src="/drytrix-mark.svg" alt="" width="16" height="16" />
            DryTrix
          </a>
        </span>
        <span className="site-footer-sep" aria-hidden="true">
          ·
        </span>
        <a href="/about">{t("footer.about")}</a>
        <span className="site-footer-sep" aria-hidden="true">
          ·
        </span>
        <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer">
          {t("footer.github")}
        </a>
        <span className="site-footer-sep" aria-hidden="true">
          ·
        </span>
        <a href="/privacy.html">{t("footer.privacy")}</a>
        {!isNativePlatform() && (
          <>
            <span className="site-footer-sep" aria-hidden="true">
              ·
            </span>
            <a href="/testers">{t("footer.android")}</a>
          </>
        )}
        {canAskForSupport() && (
          <>
            <span className="site-footer-sep" aria-hidden="true">
              ·
            </span>
            <a
              href={DONATE_URL}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => track("footer_coffee")}
            >
              {t("footer.support")}
            </a>
          </>
        )}
        {/* Hidden on phones: the consent banner and privacy page say the same. */}
        <span className="site-footer-sep site-footer-wide" aria-hidden="true">
          ·
        </span>
        <span className="site-footer-privacy site-footer-wide">{t("footer.analytics")}</span>
        <span className="site-footer-sep" aria-hidden="true">
          ·
        </span>
        <span>
          {t("footer.mapCopyright")}{" "}
          <a
            href="https://www.openstreetmap.org/copyright"
            target="_blank"
            rel="noopener noreferrer"
          >
            OpenStreetMap
          </a>
        </span>
      </div>
    </footer>
  );
}
