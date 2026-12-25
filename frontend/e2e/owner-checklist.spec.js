import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { SIGHTING_ID, dismissOnboarding, mockSightingApi, sightingFixture } from "./helpers";

const mine = sightingFixture({ kind: "missing", cat_name: "Luna", is_mine: true });

test("the owner of a missing cat gets a checklist that is remembered", async ({ page }) => {
  await mockSightingApi(page, mine);
  await page.route(`**/api/sightings/${SIGHTING_ID}/nearby-since`, (r) => r.fulfill({ json: [] }));
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  const list = page.getByRole("dialog").locator(".owner-checklist");
  await expect(list.getByText("What to do now")).toBeVisible();
  await expect(list).toContainText("0 of 9 done");

  await list.getByRole("checkbox", { name: /Ask the neighbours/ }).check();
  await expect(list).toContainText("1 of 9 done");
  await expect(list.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "1");

  // "Make a poster" opens the poster and ticks the step.
  await list.getByRole("button", { name: "Make a poster" }).click();
  await expect(page.getByRole("dialog", { name: /poster/i })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(list).toContainText("2 of 9 done");

  const results = await new AxeBuilder({ page }).include(".owner-checklist").analyze();
  expect(results.violations).toEqual([]);

  await page.reload();
  await expect(page.getByRole("dialog").locator(".owner-checklist")).toContainText("2 of 9 done");
});

test("helpers don't see the owner's checklist", async ({ page }) => {
  await mockSightingApi(page, { ...mine, is_mine: false });
  await page.route(`**/api/sightings/${SIGHTING_ID}/nearby-since`, (r) => r.fulfill({ json: [] }));
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  await expect(page.getByRole("dialog").locator(".missing-card, .card-desc").first()).toBeVisible();
  await expect(page.locator(".owner-checklist")).toHaveCount(0);
});
