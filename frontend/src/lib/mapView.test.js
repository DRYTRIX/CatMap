import { describe, expect, it } from "vitest";
import { busiestBounds, loadSavedView, saveView } from "./mapView";

function memoryStorage() {
  const data = new Map();
  return {
    getItem: (k) => (data.has(k) ? data.get(k) : null),
    setItem: (k, v) => data.set(k, String(v)),
  };
}

describe("saved map view", () => {
  it("round-trips the last view and normalises wrapped longitudes", () => {
    const s = memoryStorage();
    saveView({ lat: 51.054321, lng: 363.7 }, 13.4, s);
    expect(loadSavedView(s)).toEqual({ center: [51.05432, 3.7], zoom: 13 });
  });

  it("ignores missing or corrupt values", () => {
    const s = memoryStorage();
    expect(loadSavedView(s)).toBeNull();
    s.setItem("catmap_map_view", "{nope");
    expect(loadSavedView(s)).toBeNull();
    s.setItem("catmap_map_view", JSON.stringify({ lat: 200, lng: 0, zoom: 5 }));
    expect(loadSavedView(s)).toBeNull();
  });
});

describe("busiestBounds", () => {
  it("frames where most cats are and skips lone outliers", () => {
    const clusters = [
      { lat: 51, lng: 4, count: 30, min_lat: 50.8, min_lng: 3.7, max_lat: 51.3, max_lng: 4.5 },
      { lat: 50.5, lng: 5, count: 8, min_lat: 50.4, min_lng: 4.9, max_lat: 50.6, max_lng: 5.2 },
      { lat: 40.7, lng: -74, count: 1 },
    ];
    expect(busiestBounds(clusters)).toEqual([
      [50.8, 3.7],
      [51.3, 4.5],
    ]);
    expect(busiestBounds(clusters, 0.9)).toEqual([
      [50.4, 3.7],
      [51.3, 5.2],
    ]);
  });

  it("returns null without cats", () => {
    expect(busiestBounds([])).toBeNull();
    expect(busiestBounds([{ lat: 1, lng: 1, count: 0 }])).toBeNull();
  });
});
