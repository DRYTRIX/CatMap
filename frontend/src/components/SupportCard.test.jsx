import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";

const native = vi.hoisted(() => ({ value: false }));
vi.mock("../lib/platform", () => ({ isNativePlatform: () => native.value }));
const tracked = vi.hoisted(() => []);
vi.mock("../analytics", () => ({ track: (...args) => tracked.push(args) }));
const partners = vi.hoisted(() => ({ list: [] }));
vi.mock("../api", () => ({ fetchPartners: () => Promise.resolve(partners.list) }));

import SupportCard from "./SupportCard";
import SafetyTips from "./SafetyTips";
import { DONATE_URL, snoozeSupport, supportSnoozed } from "../lib/support";

beforeEach(() => {
  localStorage.clear();
  native.value = false;
  tracked.length = 0;
  partners.list = [];
});
afterEach(() => vi.useRealTimers());

describe("support snooze", () => {
  it("lasts 60 days", () => {
    const now = Date.UTC(2026, 0, 1);
    expect(supportSnoozed(now)).toBe(false);
    snoozeSupport(now);
    expect(supportSnoozed(now + 59 * 86_400_000)).toBe(true);
    expect(supportSnoozed(now + 61 * 86_400_000)).toBe(false);
  });
});

describe("SupportCard", () => {
  it("links to the coffee page and tracks the placement", () => {
    render(<SupportCard placement="impact" />);
    const link = screen.getByRole("link", { name: "Buy us a coffee" });
    expect(link).toHaveAttribute("href", DONATE_URL);
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    link.addEventListener("click", (e) => e.preventDefault());
    act(() => link.click());
    expect(tracked).toContainEqual(["support_coffee", { placement: "impact" }]);
    expect(screen.queryByRole("button", { name: "Not now" })).toBeNull();
  });

  it("never shows in the native apps", () => {
    native.value = true;
    const { container } = render(<SupportCard placement="impact" />);
    expect(container).toBeEmptyDOMElement();
  });

  it("'Not now' hides dismissible cards for a while", () => {
    const { unmount } = render(<SupportCard placement="impact" dismissible />);
    act(() => screen.getByRole("button", { name: "Not now" }).click());
    expect(screen.queryByText("Buy us a coffee")).toBeNull();
    expect(supportSnoozed()).toBe(true);
    unmount();
    const again = render(<SupportCard placement="reunited_feed" dismissible />);
    expect(again.container).toBeEmptyDOMElement();
    again.unmount();
    // The once-per-reunion card ignores the snooze.
    render(<SupportCard placement="reunion_owner" />);
    expect(screen.getByText("Buy us a coffee")).toBeInTheDocument();
  });
});

describe("SafetyTips", () => {
  it("shows the tips without links or disclosure when no partner is set", async () => {
    render(<SafetyTips placement="reunion" />);
    expect(screen.getByText("GPS tracker.")).toBeInTheDocument();
    expect(screen.getByText("Microchip registration.")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("link")).toBeNull());
    expect(screen.queryByText(/Affiliate links/)).toBeNull();
  });

  it("adds partner links marked sponsored, with the disclosure", async () => {
    partners.list = [
      { key: "tracker", url: "https://partner.example/t", name: "Tracky" },
      { key: "chip" },
      { key: "tag", url: "https://partner.example/tags", name: "" },
    ];
    render(<SafetyTips placement="reunion" />);
    const link = await screen.findByRole("link", { name: "See Tracky" });
    expect(link).toHaveAttribute("rel", "sponsored noopener noreferrer");
    expect(link).toHaveAttribute("target", "_blank");
    expect(screen.getByRole("link", { name: "See ID tags" })).toBeInTheDocument();
    expect(screen.getByText(/Affiliate links: CatMap may earn/)).toBeInTheDocument();
    expect(screen.queryByText("Microchip cat flap.")).toBeNull(); // server order wins
    link.addEventListener("click", (e) => e.preventDefault());
    act(() => link.click());
    expect(tracked).toContainEqual(["partner_click", { partner: "tracker", placement: "reunion" }]);
  });
});
