import { afterEach, describe, expect, it } from "vitest";
import { timeAgo } from "./time";

const ago = (seconds) => new Date(Date.now() - seconds * 1000).toISOString();

describe("timeAgo", () => {
  afterEach(() => {
    document.documentElement.lang = "en";
  });

  it("follows the app language on <html lang>, not the browser's", () => {
    document.documentElement.lang = "nl";
    expect(timeAgo(ago(3 * 3600))).toBe("3 uur geleden");
    document.documentElement.lang = "de";
    expect(timeAgo(ago(2 * 86400))).toBe("vorgestern");
    document.documentElement.lang = "en";
    expect(timeAgo(ago(3 * 3600))).toBe("3 hours ago");
  });

  it("says 'now' in the app language for the last few seconds", () => {
    document.documentElement.lang = "fr";
    expect(timeAgo(ago(5))).toBe("maintenant");
    expect(timeAgo("not a date")).toBe("");
  });
});
