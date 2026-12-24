import { describe, expect, it } from "vitest";
import {
  fromLocalInput,
  isSeenInputValid,
  prefillFromCapture,
  seenTime,
  toLocalInput,
} from "./seenAt";

const NOW = new Date(2026, 11, 24, 12, 0);

describe("seenAt helpers", () => {
  it("round-trips a datetime-local value", () => {
    const d = new Date(2026, 11, 20, 8, 5);
    const v = toLocalInput(d);
    expect(v).toBe("2026-12-20T08:05");
    expect(new Date(fromLocalInput(v)).getTime()).toBe(d.getTime());
    expect(fromLocalInput("")).toBe("");
  });

  it("only pre-fills capture times that are clearly in the past", () => {
    expect(prefillFromCapture(new Date(NOW.getTime() - 5 * 60e3), NOW)).toBeNull();
    const twoDays = new Date(NOW.getTime() - 2 * 864e5);
    expect(prefillFromCapture(twoDays, NOW)).toBe(twoDays);
    expect(prefillFromCapture(new Date(NOW.getTime() - 400 * 864e5), NOW)).toBeNull();
    expect(prefillFromCapture(null, NOW)).toBeNull();
  });

  it("validates the accepted window", () => {
    expect(isSeenInputValid("", NOW)).toBe(true);
    expect(isSeenInputValid("2026-12-23T10:00", NOW)).toBe(true);
    expect(isSeenInputValid("2026-12-25T10:00", NOW)).toBe(false);
    expect(isSeenInputValid("2025-01-01T10:00", NOW)).toBe(false);
  });

  it("prefers seen_at over created_at", () => {
    expect(seenTime({ created_at: "b", seen_at: "a" })).toBe("a");
    expect(seenTime({ created_at: "b", seen_at: null })).toBe("b");
  });
});
