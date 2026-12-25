import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const loader = readFileSync(resolve(__dirname, "../public/umami.js"), "utf8");
const runLoader = () => new Function(loader)();

describe("Umami", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.stubEnv("DEV", false);
    document.head.querySelectorAll("script[data-website-id]").forEach((s) => s.remove());
    delete window.umami;
    delete window.__umamiQueue;
    window.__CATMAP_ENV__ = {};
  });
  afterEach(() => vi.unstubAllEnvs());

  it("loads nothing without a website id", () => {
    runLoader();
    expect(document.querySelector("script[data-website-id]")).toBeNull();
    expect(window.__umamiQueue).toBeUndefined();
  });

  it("loads the script once, cookieless and respecting Do Not Track", () => {
    window.__CATMAP_ENV__ = {
      umamiWebsiteId: "abc-123",
      umamiScriptUrl: "https://umami.example/script.js",
      umamiDomains: "catmap.drytrix.com",
    };
    runLoader();
    runLoader();
    const scripts = document.querySelectorAll("script[data-website-id]");
    expect(scripts).toHaveLength(1);
    expect(scripts[0].src).toBe("https://umami.example/script.js");
    expect(scripts[0].dataset.websiteId).toBe("abc-123");
    expect(scripts[0].dataset.doNotTrack).toBe("true");
    expect(scripts[0].dataset.domains).toBe("catmap.drytrix.com");
  });

  it("queues events until the script loads, then sends them", async () => {
    window.__CATMAP_ENV__ = { umamiWebsiteId: "abc", umamiScriptUrl: "https://u.example/s.js" };
    runLoader();
    const { track } = await import("./analytics");
    track("app_open");
    track("add_sighting_complete", { photo_count: 2 });

    const sent = [];
    window.umami = { track: (name, data) => sent.push([name, data]) };
    document.querySelector("script[data-website-id]").onload();
    expect(sent).toEqual([
      ["app_open", undefined],
      ["add_sighting_complete", { photo_count: 2 }],
    ]);

    track("donate_click");
    expect(sent.at(-1)).toEqual(["donate_click", undefined]);
  });

  it("never throws when Umami fails", async () => {
    window.umami = {
      track: () => {
        throw new Error("blocked");
      },
    };
    const { track } = await import("./analytics");
    expect(() => track("app_open")).not.toThrow();
  });
});
