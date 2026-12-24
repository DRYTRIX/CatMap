import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import MissingPoster, { tearFontSize } from "./MissingPoster";

const t = (key, opts) => (key === "poster.tearName" ? `Missing: ${opts.name}` : key);

describe("MissingPoster tear-off strips", () => {
  it("prints strips with the extra phone, else the post contact", () => {
    render(<MissingPoster t={t} catName="Luna" contact="a@b.c" phone="+32 470" tearOffs />);
    expect(screen.getAllByText("+32 470")).toHaveLength(10); // footer + 9 strips
    expect(screen.getAllByText("Missing: Luna")).toHaveLength(9);
  });

  it("falls back to the contact, and prints nothing without any way to call", () => {
    const { rerender } = render(<MissingPoster t={t} contact="a@b.c" tearOffs />);
    expect(screen.getAllByText("a@b.c").length).toBe(10); // footer + 9 strips
    rerender(<MissingPoster t={t} tearOffs />);
    expect(screen.queryByTestId("tear-offs")).toBeNull();
  });

  it("uses the short label for long names and shrinks long contacts", () => {
    render(<MissingPoster t={t} catName="Sir Reginald Whiskerton" phone="1" tearOffs />);
    expect(screen.getAllByText("poster.banner").length).toBeGreaterThanOrEqual(9);
    expect(tearFontSize("+32 470 12 34 56", 14)).toBe(12);
    expect(tearFontSize("1", 14)).toBe(14);
    expect(tearFontSize("x".repeat(60), 14)).toBe(8);
  });
});
