import { describe, expect, it } from "vitest";
import { searchBounds } from "./SearchSection";

describe("searchBounds", () => {
  it("covers the 500 m circle around the last-seen spot", () => {
    const [[s, w], [n, e]] = searchBounds(51, 4);
    expect(n - 51).toBeCloseTo(0.00517, 4);
    expect(51 - s).toBeCloseTo(n - 51, 8);
    // Longitude degrees are shorter away from the equator: the box is wider.
    expect(e - 4).toBeGreaterThan(n - 51);
    expect(4 - w).toBeCloseTo(e - 4, 8);
  });

  it("grows to include marks outside the circle", () => {
    const [[s, w], [n, e]] = searchBounds(51, 4, [{ lat: 51.02, lng: 3.99 }]);
    expect(n).toBe(51.02);
    expect(w).toBe(3.99);
    expect(s).toBeLessThan(51);
    expect(e).toBeGreaterThan(4);
  });
});
