import { beforeEach, describe, expect, it } from "vitest";
import { CHECKLIST, getChecklist, setChecklistItem } from "./checklist";

describe("missing-cat checklist", () => {
  beforeEach(() => localStorage.clear());

  it("remembers steps per post", () => {
    expect(getChecklist("a").size).toBe(0);
    setChecklistItem("a", "home", true);
    setChecklistItem("a", "chip", true);
    setChecklistItem("b", "vets", true);
    setChecklistItem("a", "home", false);
    expect([...getChecklist("a")]).toEqual(["chip"]);
    expect([...getChecklist("b")]).toEqual(["vets"]);
  });

  it("keeps only the newest 20 posts and survives bad data", () => {
    for (let i = 0; i < 25; i++) setChecklistItem(`p${i}`, "home", true);
    const stored = JSON.parse(localStorage.getItem("catmap_checklist"));
    expect(Object.keys(stored)).toHaveLength(20);
    localStorage.setItem("catmap_checklist", "not json");
    expect(getChecklist("p1").size).toBe(0);
  });

  it("has unique step ids", () => {
    expect(new Set(CHECKLIST.map((s) => s.id)).size).toBe(CHECKLIST.length);
  });
});
