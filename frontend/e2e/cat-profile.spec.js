import { expect, test } from "@playwright/test";
import { catProfileFixture, mockCatProfileApi, sightingFixture } from "./helpers";

test("cat profile traits are translated and the mini map credits OpenStreetMap", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("catmap_lang", "nl");
    localStorage.setItem("catmap_onboarding_dismissed", "1");
  });
  const cat = catProfileFixture({
    sighting_count: 1,
    color: "orange",
    is_ear_tipped: true,
    sightings: [sightingFixture()],
  });
  await mockCatProfileApi(page, cat);
  await page.goto(`/?c=${cat.id}`);

  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("Oranje · Oortip: Ja", { exact: true })).toBeVisible();
  const credit = dialog.locator(".cat-profile-map .leaflet-control-attribution");
  await expect(credit).toContainText("OpenStreetMap");
  await expect(credit).not.toContainText("Leaflet");
});

test("a cat profile can be shared as a /c/ link", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.addInitScript(() => {
    localStorage.setItem("catmap_onboarding_dismissed", "1");
    // No OS share sheet in CI: exercise the copy-link fallback.
    Object.defineProperty(navigator, "share", { value: undefined });
  });
  const cat = catProfileFixture({ sighting_count: 1, sightings: [sightingFixture()] });
  await mockCatProfileApi(page, cat);
  await page.goto(`/?c=${cat.id}`);

  await page.getByRole("dialog").getByRole("button", { name: "Share" }).click();
  await expect(page.getByText("Link copied to clipboard.")).toBeVisible();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toMatch(new RegExp(`/c/${cat.id}$`));
});
