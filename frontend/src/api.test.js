import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  assetUrl,
  confirmSighting,
  fetchSighting,
  fetchStats,
  reverseGeocode,
  shortPlace,
  syncLanguagePreference,
} from "./api";

describe("api", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("assetUrl returns backend-relative paths unchanged when no API base is set", () => {
    expect(assetUrl("/api/sightings/1/photo")).toBe("/api/sightings/1/photo");
  });

  it("fetchStats resolves with the parsed JSON body", async () => {
    fetch.mockResolvedValue({ ok: true, json: async () => ({ total: 5 }) });

    await expect(fetchStats()).resolves.toEqual({ total: 5 });
    expect(fetch).toHaveBeenCalledWith(expect.stringContaining("/api/stats"));
  });

  it("fetchSighting rejects with the server's error detail", async () => {
    fetch.mockResolvedValue({ ok: false, status: 404, json: async () => ({ detail: "Not found" }) });

    await expect(fetchSighting("missing")).rejects.toThrow("Not found");
  });

  it("fetchSighting falls back to a generic message when there's no detail", async () => {
    fetch.mockResolvedValue({ ok: false, status: 500, json: async () => ({}) });

    await expect(fetchSighting("oops")).rejects.toThrow("Request failed (500)");
  });

  it("confirmSighting sends the device token header", async () => {
    fetch.mockResolvedValue({ ok: true, json: async () => ({ confirmations_count: 1 }) });

    await confirmSighting("abc");

    const [url, init] = fetch.mock.calls[0];
    expect(url).toContain("/api/sightings/abc/confirm");
    expect(init.headers["X-Device-Token"]).toBeTruthy();
  });

  it("reverseGeocode queries Nominatim and returns display_name", async () => {
    fetch.mockResolvedValue({ ok: true, json: async () => ({ display_name: "Antwerp, Belgium" }) });

    await expect(reverseGeocode(51.2, 4.4)).resolves.toBe("Antwerp, Belgium");
    const [url] = fetch.mock.calls[0];
    expect(url).toContain("nominatim.openstreetmap.org/reverse");
    expect(url).toContain("lat=51.2");
    expect(url).toContain("lon=4.4");
  });

  it("reverseGeocode prefers a short street, town label in the requested language", async () => {
    fetch.mockResolvedValue({
      ok: true,
      json: async () => ({
        display_name: "12, Sint-Michielsstraat, Papegaai, Gent, Oost-Vlaanderen, 9000, België / Belgique / Belgien",
        address: { house_number: "12", road: "Sint-Michielsstraat", suburb: "Papegaai", city: "Gent" },
      }),
    });
    await expect(reverseGeocode(51.05, 3.72, undefined, "nl")).resolves.toBe("Sint-Michielsstraat, Gent");
    expect(fetch.mock.calls[0][0]).toContain("accept-language=nl");
  });

  it("shortPlace never includes house numbers and falls back to wider areas", () => {
    expect(shortPlace({ house_number: "4", road: "Main St", town: "Ely" })).toBe("Main St, Ely");
    expect(shortPlace({ suburb: "Papegaai", city: "Gent" })).toBe("Papegaai, Gent");
    expect(shortPlace({ village: "Oostkamp" })).toBe("Oostkamp");
    expect(shortPlace({ state: "Vlaanderen" })).toBe("Vlaanderen");
    expect(shortPlace({})).toBeNull();
    expect(shortPlace(undefined)).toBeNull();
  });

  it("reverseGeocode returns null on failure instead of throwing", async () => {
    fetch.mockRejectedValue(new Error("network"));
    await expect(reverseGeocode(0, 0)).resolves.toBeNull();

    fetch.mockResolvedValue({ ok: false, status: 429, json: async () => ({}) });
    await expect(reverseGeocode(0, 0)).resolves.toBeNull();
  });

  it("syncLanguagePreference posts once per language, only for known devices", async () => {
    fetch.mockResolvedValue({ ok: true });
    await syncLanguagePreference("nl");
    expect(fetch).not.toHaveBeenCalled(); // first-time visitor: nothing to update

    localStorage.setItem("catmap_device_token", "device-1");
    document.documentElement.lang = "nl";
    await syncLanguagePreference("nl");
    await syncLanguagePreference("nl");
    expect(fetch).toHaveBeenCalledTimes(1);
    const [url, init] = fetch.mock.calls[0];
    expect(url).toContain("/api/preferences/language");
    expect(init.body.get("language")).toBe("nl");
    expect(init.headers["X-CatMap-Language"]).toBe("nl");

    await syncLanguagePreference("fr");
    expect(fetch).toHaveBeenCalledTimes(2);
    document.documentElement.lang = "en";
  });
});

describe("place search (Photon)", () => {
  it("maps Photon features to the UI shape and biases to the map", async () => {
    const { geocode, photonToPlace } = await import("./api");
    const feature = {
      geometry: { coordinates: [4.4, 51.22] },
      properties: {
        osm_type: "R",
        osm_id: 59518,
        name: "Antwerp",
        state: "Antwerp",
        country: "Belgium",
        extent: [4.21, 51.37, 4.5, 51.14],
      },
    };
    expect(photonToPlace(feature)).toEqual({
      place_id: "R59518",
      display_name: "Antwerp, Belgium",
      lat: 51.22,
      lon: 4.4,
      boundingbox: [51.14, 51.37, 4.21, 4.5],
    });

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response(JSON.stringify({ features: [feature, feature] }), { status: 200 }),
      );
    const results = await geocode("antw", undefined, { lat: 51.2, lng: 4.42, lang: "nl" });
    const url = fetchMock.mock.calls[0][0];
    expect(url).toContain("photon.komoot.io/api/");
    expect(url).toContain("q=antw");
    expect(url).toContain("lat=51.2000");
    expect(url).toContain("lon=4.4200");
    expect(url).not.toContain("lang="); // Photon has no Dutch: local names
    expect(results).toHaveLength(1); // duplicates collapsed
    fetchMock.mockRestore();
  });
});
