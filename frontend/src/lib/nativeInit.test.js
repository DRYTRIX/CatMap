import { beforeEach, describe, expect, it, vi } from "vitest";

const native = vi.hoisted(() => ({ value: true, setStyle: vi.fn(() => Promise.resolve()) }));
vi.mock("./platform", () => ({ isNativePlatform: () => native.value }));
vi.mock("@capacitor/core", () => ({
  SystemBars: { setStyle: native.setStyle },
  SystemBarsStyle: { Dark: "DARK", Light: "LIGHT" },
}));
vi.mock("@capacitor/app", () => ({ App: { addListener: vi.fn() } }));
vi.mock("@capacitor/splash-screen", () => ({ SplashScreen: { hide: vi.fn() } }));

import { applyTheme } from "./theme";

beforeEach(() => {
  native.value = true;
  native.setStyle.mockClear();
});

describe("system bars follow the app theme", () => {
  it("uses dark icons over the light header and light icons in dark mode", () => {
    applyTheme("light");
    expect(native.setStyle).toHaveBeenLastCalledWith({ style: "LIGHT" });
    applyTheme("dark");
    expect(native.setStyle).toHaveBeenLastCalledWith({ style: "DARK" });
  });

  it("does nothing on the website", () => {
    native.value = false;
    applyTheme("dark");
    expect(native.setStyle).not.toHaveBeenCalled();
  });
});
