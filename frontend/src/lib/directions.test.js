import { describe, expect, it } from "vitest";
import { directionsUrl } from "./directions";

describe("directionsUrl", () => {
  it("uses Google Maps walking directions by default", () => {
    expect(directionsUrl(51.05, 3.7, "Mozilla/5.0 (Linux; Android 15)")).toBe(
      "https://www.google.com/maps/dir/?api=1&destination=51.050000,3.700000&travelmode=walking",
    );
  });

  it("uses Apple Maps on Apple devices", () => {
    expect(directionsUrl(51.05, 3.7, "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)")).toBe(
      "https://maps.apple.com/?daddr=51.050000,3.700000&dirflg=w",
    );
  });

  it("returns null without coordinates", () => {
    expect(directionsUrl(null, 3.7, "")).toBeNull();
  });
});
