import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { dismissOnboarding, sightingFixture } from "./helpers";

const day = 864e5;
function found(id, overrides) {
  return sightingFixture({
    id,
    kind: "missing",
    status: "found",
    found_outcome: "returned_home",
    created_at: new Date(Date.now() - 10 * day).toISOString(),
    seen_at: new Date(Date.now() - 12 * day).toISOString(),
    resolved_at: new Date(Date.now() - 2 * day).toISOString(),
    ...overrides,
  });
}

async function mockReunions(page) {
  let lastQuery = null;
  await page.route("**/api/sightings/recent**", (route) => {
    lastQuery = new URL(route.request().url()).searchParams;
    route.fulfill({
      json: [
        found("11111111-0000-4000-8000-000000000001", {
          cat_name: "Luna",
          found_story: "A neighbour spotted her on CatMap!",
          story_public: true,
        }),
        found("11111111-0000-4000-8000-000000000002", {
          cat_name: "Milo",
          found_outcome: "found_by_others",
          found_story: "Not for sharing",
          story_public: false,
        }),
      ],
    });
  });
  await page.route("**/api/stats", (route) => route.fulfill({ json: { total_cats: 5, reunited: 2 } }));
  return () => lastQuery;
}

test("the Reunited tab celebrates found cats, with stories only when shared", async ({ page }) => {
  const query = await mockReunions(page);
  await page.goto("/?screen=recent&tab=reunited");
  await dismissOnboarding(page);
  const dialog = page.getByRole("dialog");

  await expect(dialog.getByRole("tab", { name: "Reunited" })).toHaveAttribute("aria-selected", "true");
  await expect(dialog.getByText("2 cats reunited through CatMap")).toBeVisible();
  expect(query().get("status")).toBe("found");

  const items = dialog.locator(".sighting-list-item");
  await expect(items.nth(0)).toContainText("Returned home · after 10 days");
  await expect(items.nth(0)).toContainText("“A neighbour spotted her on CatMap!”");
  await expect(items.nth(1)).toContainText("Found by someone else");
  await expect(items.nth(1)).not.toContainText("Not for sharing");

  // Switching tabs keeps the URL shareable.
  await dialog.getByRole("tab", { name: "Missing" }).click();
  await expect(page).not.toHaveURL(/tab=reunited/);
  await dialog.getByRole("tab", { name: "Reunited" }).click();
  await expect(page).toHaveURL(/tab=reunited/);

  const results = await new AxeBuilder({ page }).include('[role="dialog"]').analyze();
  // aria-allowed-role: list buttons, fixed separately (#159).
  expect(results.violations.filter((v) => v.id !== "aria-allowed-role")).toEqual([]);
});

test("statistics link to the reunion stories", async ({ page }) => {
  await mockReunions(page);
  await page.route("**/api/stats/detail**", (route) =>
    route.fulfill({
      json: {
        total_cats: 5, missing_active: 1, reunited: 2, confirmations_total: 3,
        ear_tipped_share: null, stray_share: null, sightings_by_day: [],
      },
    }),
  );
  await page.goto("/?screen=stats");
  await dismissOnboarding(page);
  await page.getByRole("button", { name: "Read their stories" }).click();
  await expect(page.getByText("2 cats reunited through CatMap")).toBeVisible();
  await expect(page).toHaveURL(/screen=recent&tab=reunited/);
});

test("the mark-as-found dialog is fully on screen, also from a scrolled sheet", async ({ page }) => {
  const { SIGHTING_ID, mockSightingApi } = await import("./helpers");
  await page.setViewportSize({ width: 390, height: 844 });
  await mockSightingApi(page, sightingFixture({ kind: "missing", cat_name: "Luna", is_mine: true }));
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  const markFound = page.getByRole("button", { name: /mark as found/i });
  await markFound.scrollIntoViewIfNeeded();
  await markFound.click();

  const heading = page.getByRole("heading", { name: "Mark as found?" });
  await expect(heading).toBeInViewport({ ratio: 1 });
  // Nothing may cover or clip it: the heading itself is what's drawn there.
  await page.waitForTimeout(400); // open animation
  const onTop = await heading.evaluate((el) => {
    const r = el.getBoundingClientRect();
    const hit = document.elementFromPoint(r.left + 4, r.top + 2);
    return el.contains(hit);
  });
  expect(onTop).toBe(true);
  await expect(page.getByRole("button", { name: "Mark found" })).toBeInViewport({ ratio: 1 });
  await expect(page.getByLabel("Feature our story on CatMap's “Reunited” page")).toBeChecked();
});
