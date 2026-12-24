import { beforeAll, describe, expect, it } from "vitest";
import i18next from "i18next";
import en from "../locales/en.json";
import nl from "../locales/nl.json";
import { notificationText } from "./notificationText";

const i18n = i18next.createInstance();
beforeAll(() =>
  i18n.init({
    lng: "nl",
    fallbackLng: "en",
    resources: { en: { translation: en }, nl: { translation: nl } },
    interpolation: { escapeValue: false },
  })
);
const text = (type, payload) => notificationText(type, payload, i18n.t.bind(i18n), i18n);

describe("notificationText", () => {
  it("translates by type instead of showing the server's English", () => {
    expect(text("sighting_confirmed", { title: "Someone confirmed your sighting" }).title).toBe(
      "Iemand heeft je melding bevestigd"
    );
  });

  it("names the missing cat and formats the distance for the locale", () => {
    const { title, body } = text("missing_match", { cat_name: "Luna", distance_km: 1.2 });
    expect(title).toBe("Kat gezien waar Luna vermist raakte");
    expect(body).toBe("1,2 km van je melding. Zou het Luna kunnen zijn?");
    expect(text("missing_match", { distance_km: 0.4 }).title).toBe("Kat gezien bij je vermiste kat");
  });

  it("says 'looks like' when the photos match", () => {
    const { title, body } = text("missing_match", {
      cat_name: "Luna",
      distance_km: 6.5,
      looks_alike: true,
    });
    expect(title).toBe("Kat gezien die op Luna lijkt");
    expect(body).toBe("6,5 km van je melding. Bekijk de foto — zou het Luna kunnen zijn?");
    expect(text("missing_match", { distance_km: 1, looks_alike: true }).title).toBe(
      "Kat gezien die op je vermiste kat lijkt",
    );
  });

  it("uses plural forms and the post kind", () => {
    expect(text("photo_added", { photo_count: 1 }).body).toMatch(/^Er is 1 nieuwe foto/);
    expect(text("photo_added", { photo_count: 3 }).body).toMatch(/^Er zijn 3 nieuwe foto's/);
    expect(text("comment_posted", { kind: "missing" }).title).toBe("Nieuwe tip over een vermiste kat");
  });

  it("keeps the poster's own words, else a translated default", () => {
    expect(text("sighting_nearby", { description: "Rode kater bij de bakker" }).body).toBe(
      "Rode kater bij de bakker"
    );
    expect(text("sighting_nearby", { description: "" }).body).toBe("Iemand heeft een kat gezien in je buurt.");
    expect(text("private_tip", { message: "Gezien in de Veldstraat" }).body).toBe("Gezien in de Veldstraat");
  });

  it("falls back to the stored text for unknown types", () => {
    expect(text("brand_new_type", { title: "Hello", body: "World" })).toEqual({ title: "Hello", body: "World" });
  });
});
