import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { SIGHTING_ID, dismissOnboarding, mockSightingApi, sightingFixture } from "./helpers";

const LUNA_ID = "22222222-2222-4222-8222-222222222222";

async function openSightingWithMatch(page) {
  await mockSightingApi(page, sightingFixture());
  await page.route(`**/api/sightings/${SIGHTING_ID}/missing-matches`, (route) =>
    route.fulfill({
      json: [
        {
          id: LUNA_ID,
          cat_name: "Luna",
          thumbnail_url: `/api/sightings/${LUNA_ID}/thumbnail`,
          distance_km: 2.4,
          similarity: 0.81,
          looks_alike: true,
          created_at: new Date(Date.now() - 2 * 864e5).toISOString(),
          seen_at: null,
        },
      ],
    }),
  );
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  return page.getByRole("dialog").filter({ hasText: "Cat sighting" });
}

test("a sighting that looks like a missing cat suggests it", async ({ page }) => {
  const dialog = await openSightingWithMatch(page);
  const section = dialog.getByRole("region", { name: "Could this be Luna?" });
  await expect(section).toBeVisible();
  await expect(section).toContainText("Looks very alike");
  await expect(section).toContainText("Missing · 2.4 km away");

  // Tapping it opens the missing-cat post.
  const opened = page.waitForRequest((r) => r.url().endsWith(`/api/sightings/${LUNA_ID}`));
  await section.getByRole("listitem").getByRole("button").click();
  await opened;
});

test("sightings without a look-alike show no suggestion", async ({ page }) => {
  await mockSightingApi(page, sightingFixture());
  await page.route(`**/api/sightings/${SIGHTING_ID}/missing-matches`, (route) =>
    route.fulfill({ json: [] }),
  );
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  const dialog = page.getByRole("dialog").filter({ hasText: "Cat sighting" });
  await expect(dialog.locator(".card-meta")).toBeVisible();
  await expect(dialog.locator(".missing-matches")).toHaveCount(0);
});

for (const colorScheme of ["light", "dark"]) {
  test.describe(`${colorScheme} mode`, () => {
    test.use({ colorScheme });
    test("the suggestion has no accessibility violations", async ({ page }) => {
      const dialog = await openSightingWithMatch(page);
      await expect(dialog.locator(".missing-matches")).toBeVisible();
      const results = await new AxeBuilder({ page }).include(".missing-matches").analyze();
      expect(results.violations).toEqual([]);
    });
  });
}
