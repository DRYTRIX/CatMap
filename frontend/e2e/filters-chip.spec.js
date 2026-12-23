import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { dismissOnboarding } from "./helpers";

test("a remembered filter is visible on the map and can be cleared", async ({ page }) => {
  await page.addInitScript(() => {
    if (!sessionStorage.getItem("seeded")) {
      localStorage.setItem("catmap_filters", JSON.stringify({ kind: "missing", color: "black" }));
      sessionStorage.setItem("seeded", "1");
    }
    localStorage.setItem("catmap_map_view", JSON.stringify({ lat: 51.05, lng: 3.72, zoom: 14 }));
  });
  const requests = [];
  await page.route("**/api/sightings?**", (route) => {
    requests.push(route.request().url());
    return route.fulfill({ json: [] });
  });
  await page.goto("/");
  await dismissOnboarding(page);

  const chip = page.locator(".filters-chip");
  await expect(chip).toContainText("2 filters on");
  await expect(page.getByText("No cats match your filters here.")).toBeVisible();
  const axe = await new AxeBuilder({ page }).include(".filters-chip").analyze();
  expect(axe.violations).toEqual([]);

  // The chip opens the filter panel...
  await chip.getByRole("button", { name: /2 filters on/ }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");

  // ...and clears everything in one tap.
  await chip.getByRole("button", { name: "Clear filters" }).click();
  await expect(chip).toHaveCount(0);
  await expect.poll(() => requests.at(-1)).not.toContain("kind=missing");
  await expect(page.getByText(/No cats spotted in this area yet/)).toBeVisible();
  const stored = await page.evaluate(() => JSON.parse(localStorage.getItem("catmap_filters")));
  expect(stored.kind).toBe("");
});
