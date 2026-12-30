import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const native = vi.hoisted(() => ({ value: false }));
vi.mock("./platform", () => ({ isNativePlatform: () => native.value }));

import {
  PLAY_OPT_IN_URL,
  isAndroidBrowser,
  shouldShowTesterBanner,
  snoozeTesterBanner,
  testerGroupUrl,
} from "./testers";

const ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/131 Mobile";
const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15";

beforeEach(() => {
  localStorage.clear();
  native.value = false;
  window.__CATMAP_ENV__ = { testerGroupUrl: "https://groups.google.com/g/catmap-testers" };
});
afterEach(() => {
  window.__CATMAP_ENV__ = {};
});

describe("testers", () => {
  it("uses the Play testing link for the app", () => {
    expect(PLAY_OPT_IN_URL).toBe("https://play.google.com/apps/testing/com.drytrix.catmap");
  });

  it("only accepts an https group link", () => {
    expect(testerGroupUrl()).toBe("https://groups.google.com/g/catmap-testers");
    window.__CATMAP_ENV__ = { testerGroupUrl: "javascript:alert(1)" };
    expect(testerGroupUrl()).toBe("");
    window.__CATMAP_ENV__ = {};
    expect(testerGroupUrl()).toBe("");
  });

  it("recruits on Android browsers only, never in the app", () => {
    expect(isAndroidBrowser(ANDROID)).toBe(true);
    expect(isAndroidBrowser(IPHONE)).toBe(false);
    native.value = true;
    expect(isAndroidBrowser(ANDROID)).toBe(false);
  });

  it("shows the banner while recruiting, until snoozed", () => {
    expect(shouldShowTesterBanner(ANDROID)).toBe(true);
    expect(shouldShowTesterBanner(IPHONE)).toBe(false);
    snoozeTesterBanner();
    expect(shouldShowTesterBanner(ANDROID)).toBe(false);
    localStorage.clear();
    window.__CATMAP_ENV__ = {};
    expect(shouldShowTesterBanner(ANDROID)).toBe(false); // no group: no recruiting
  });
});
