import { App } from "@capacitor/app";
import { SystemBars, SystemBarsStyle } from "@capacitor/core";
import { SplashScreen } from "@capacitor/splash-screen";
import { isNativePlatform } from "./platform";

/**
 * Match the phone's status and navigation bar icons to the app's theme. The app
 * draws edge to edge (Android 15+ forces it), so the bars sit over the cream
 * header in light mode (dark icons) and over navy in dark mode (light icons).
 */
export function syncSystemBars(theme) {
  if (!isNativePlatform()) return;
  const style = theme === "dark" ? SystemBarsStyle.Dark : SystemBarsStyle.Light;
  SystemBars.setStyle({ style }).catch(() => {
    /* plugin unavailable */
  });
}

/** Configure system bars, splash screen, and Android hardware back button. */
export function initNativeApp({ onBackButton }) {
  if (!isNativePlatform()) return undefined;

  syncSystemBars(document.documentElement.getAttribute("data-theme"));
  SplashScreen.hide().catch(() => {
    /* plugin unavailable */
  });

  const listener = App.addListener("backButton", ({ canGoBack }) => {
    if (onBackButton?.()) return;
    if (canGoBack) {
      window.history.back();
      return;
    }
    App.minimizeApp();
  });

  return () => {
    void listener.then((handle) => handle.remove());
  };
}
