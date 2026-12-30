import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faXmark } from "@fortawesome/free-solid-svg-icons";
import { track } from "../analytics";
import { isNativePlatform } from "../lib/platform";
import { isAndroidBrowser, testerProgramActive } from "../lib/testers";
import { useFocusTrap } from "../hooks/useFocusTrap";
import BrandMark from "./BrandMark";

const DISMISS_KEY = "catmap_install_dismissed";

function isIos() {
  return /iphone|ipad|ipod/i.test(navigator.userAgent);
}
function isStandalone() {
  return (
    window.matchMedia("(display-mode: standalone)").matches ||
    window.navigator.standalone === true
  );
}

/** Custom install banner: native prompt on Android/desktop, hint on iOS. */
export default function InstallPrompt() {
  const { t } = useTranslation();
  const panelRef = useRef(null);
  const [deferred, setDeferred] = useState(null);
  const [visible, setVisible] = useState(false);
  const [iosHint, setIosHint] = useState(false);
  useFocusTrap(panelRef, visible);

  useEffect(() => {
    if (isNativePlatform() || localStorage.getItem(DISMISS_KEY) || isStandalone()) return undefined;
    // While Android testers are being recruited, Android browsers get the
    // "become a tester" banner (the real app) instead of the web-app install.
    if (testerProgramActive() && isAndroidBrowser()) return undefined;

    function onBeforeInstall(e) {
      e.preventDefault();
      setDeferred(e);
      setVisible(true);
    }
    window.addEventListener("beforeinstallprompt", onBeforeInstall);

    // iOS never fires the event — show a one-time hint instead.
    let t;
    if (isIos()) {
      t = setTimeout(() => {
        setIosHint(true);
        setVisible(true);
      }, 4000);
    }
    return () => {
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
      clearTimeout(t);
    };
  }, []);

  function dismiss() {
    track("pwa_dismiss");
    setVisible(false);
    localStorage.setItem(DISMISS_KEY, "1");
  }

  async function install() {
    if (!deferred) return;
    deferred.prompt();
    const { outcome } = await deferred.userChoice;
    track("pwa_install", { outcome });
    setDeferred(null);
    dismiss();
  }

  useEffect(() => {
    if (visible) track("pwa_prompt", { platform: iosHint ? "ios" : "other" });
  }, [visible, iosHint]);

  if (!visible) return null;

  return (
    <div
      ref={panelRef}
      className="install-banner"
      role="dialog"
      aria-modal="true"
      aria-label={t("install.ariaLabel")}
      tabIndex={-1}
    >
      <span className="install-icon"><BrandMark size={30} /></span>
      <div className="install-text">
        <strong>{t("install.title")}</strong>
        <span>{iosHint ? t("install.iosHint") : t("install.body")}</span>
      </div>
      {!iosHint && (
        <button className="btn btn-primary install-action" onClick={install}>
          {t("install.action")}
        </button>
      )}
      <button className="install-close" aria-label={t("install.dismiss")} onClick={dismiss}>
        <FontAwesomeIcon icon={faXmark} />
      </button>
    </div>
  );
}
