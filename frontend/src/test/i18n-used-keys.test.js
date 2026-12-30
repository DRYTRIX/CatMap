import { describe, expect, it } from "vitest";
import en from "../locales/en.json";

// Every literal t("a.b") key in the code must exist, so a locale change that
// drops or renames a key can't make the UI show "search.placeholder" again.
const sources = import.meta.glob(["../**/*.{js,jsx}", "!../**/*.test.{js,jsx}"], {
  query: "?raw",
  import: "default",
  eager: true,
});

function has(obj, key) {
  let node = obj;
  for (const part of key.split(".")) {
    if (!node || typeof node !== "object" || !(part in node)) return false;
    node = node[part];
  }
  return true;
}

describe("i18n keys used in code", () => {
  it("all exist in en.json", () => {
    const missing = [];
    for (const [file, text] of Object.entries(sources)) {
      for (const m of text.matchAll(/\bt\(\s*"([a-zA-Z]\w*(?:\.\w+)+)"/g)) {
        const key = m[1];
        if (!has(en, key) && !has(en, `${key}_one`) && !has(en, `${key}_other`)) {
          missing.push(`${key} (${file})`);
        }
      }
    }
    expect(Object.keys(sources).length).toBeGreaterThan(50);
    expect(missing).toEqual([]);
  });
});
