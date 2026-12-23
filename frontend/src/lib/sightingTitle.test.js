import { describe, expect, it } from "vitest";
import { sightingTitle } from "./sightingTitle";

const t = (key) => ({ "sighting.titleMissing": "Missing cat", "common.catSighting": "Cat sighting" })[key];

describe("sightingTitle", () => {
  it("prefers the cat's name", () => {
    expect(sightingTitle({ cat_name: "Bizou", description: "Black cat", kind: "missing" }, t)).toBe("Bizou");
  });
  it("falls back to the description, without stray leading punctuation", () => {
    expect(sightingTitle({ cat_name: " ", description: ", grijze Britse korthaar" }, t)).toBe("grijze Britse korthaar");
  });
  it("uses a generic label per kind when there is no text", () => {
    expect(sightingTitle({ description: "", kind: "missing" }, t)).toBe("Missing cat");
    expect(sightingTitle({ kind: "sighting" }, t)).toBe("Cat sighting");
  });
});
