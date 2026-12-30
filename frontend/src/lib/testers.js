import { isNativePlatform } from "./platform";

/**
 * Android closed testing (Google Play asks new apps for 12 testers who stay
 * opted in for 14 days). The Google Group link comes from the runtime config
 * (TESTER_GROUP_URL on the frontend service); the Play links are fixed.
 */
export const PLAY_PACKAGE = "com.drytrix.catmap";
export const PLAY_OPT_IN_URL = `https://play.google.com/apps/testing/${PLAY_PACKAGE}`;
export const PLAY_STORE_URL = `https://play.google.com/store/apps/details?id=${PLAY_PACKAGE}`;

const BANNER_KEY = "catmap_tester_banner_dismissed_until";
const BANNER_SNOOZE_DAYS = 30;

/** The tester Google Group's join page, or "" when none is configured. */
export function testerGroupUrl() {
  const raw = (typeof window !== "undefined" && window.__CATMAP_ENV__?.testerGroupUrl) || "";
  return /^https:\/\/[^\s"<>]+$/.test(raw) ? raw : "";
}

/** Recruiting runs while a tester group is configured. */
export function testerProgramActive() {
  return Boolean(testerGroupUrl());
}

function isNative() {
  try {
    return isNativePlatform();
  } catch {
    return false;
  }
}

/** A phone browser on Android (not the app itself): the people we can recruit. */
export function isAndroidBrowser(ua = typeof navigator !== "undefined" ? navigator.userAgent : "") {
  return /android/i.test(ua) && !isNative();
}

export function testerBannerSnoozed(now = Date.now()) {
  try {
    return Number(localStorage.getItem(BANNER_KEY) || 0) > now;
  } catch {
    return false;
  }
}

export function snoozeTesterBanner(now = Date.now()) {
  try {
    localStorage.setItem(BANNER_KEY, String(now + BANNER_SNOOZE_DAYS * 86_400_000));
  } catch {
    /* private mode: the banner just comes back */
  }
}

/** Show the "become a tester" banner on this device? */
export function shouldShowTesterBanner(ua) {
  return testerProgramActive() && isAndroidBrowser(ua) && !testerBannerSnoozed();
}
