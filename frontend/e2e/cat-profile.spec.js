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
