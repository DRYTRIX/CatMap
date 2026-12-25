import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { SIGHTING_ID, dismissOnboarding, mockSightingApi, sightingFixture } from "./helpers";

const missing = sightingFixture({ kind: "missing", cat_name: "Luna", contact: null });
const empty = {
  marks: [],
  counts: { searched: 0, poster: 0, asked: 0 },
  helpers: 0,
  last_at: null,
  can_add: true,
  can_moderate: false,
};

test("helpers mark where they searched on a missing cat's search map", async ({ page }) => {
  await mockSightingApi(page, missing);
  await page.route(`**/api/sightings/${SIGHTING_ID}/nearby-since`, (r) => r.fulfill({ json: [] }));
  let state = empty;
  let posted = null;
  await page.route(`**/api/sightings/${SIGHTING_ID}/search**`, async (route) => {
    const req = route.request();
    if (req.method() === "POST") {
      posted = req.postData();
      const now = new Date().toISOString();
      state = {
        ...empty,
        marks: [
          { id: "m1", kind: "poster", lat: 40.401, lng: -3.7, note: "Bakery window", created_at: now, is_mine: true },
        ],
        counts: { searched: 0, poster: 1, asked: 0 },
        helpers: 1,
        last_at: now,
      };
      return route.fulfill({ status: 201, json: state });
    }
    if (req.method() === "DELETE") {
      state = empty;
      return route.fulfill({ json: state });
    }
    return route.fulfill({ json: state });
  });

  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  const sheet = page.getByRole("dialog");
  const section = sheet.locator(".search-section");
  await expect(section.getByRole("heading", { name: "Search together" })).toBeVisible();
  await expect(section).toContainText("No one has marked a search yet");
  await expect(section).toContainText("where Luna was last seen");

  await section.getByRole("button", { name: "I helped search" }).click();
  const save = section.getByRole("button", { name: "Add to the map" });
  await expect(save).toBeDisabled(); // no spot yet
  await section.getByRole("radio", { name: /Put up a poster/ }).click();
  await section.locator(".leaflet-container").click({ position: { x: 120, y: 80 } });
  await expect(section).toContainText("Spot set");
  await section.getByPlaceholder(/Note \(optional\)/).fill("Bakery window");
  await save.click();

  await expect.poll(() => posted).toContain("poster");
  expect(posted).toContain("Bakery window");
  await expect(section).toContainText("1 person helping");
  await expect(section.locator(".search-counts")).toContainText("1 poster");
  await expect(section.locator(".search-recent")).toContainText("Bakery window");

  const results = await new AxeBuilder({ page }).include(".search-section").analyze();
  expect(results.violations).toEqual([]);

  await section.getByRole("button", { name: "Remove" }).click();
  await expect(section).toContainText("No one has marked a search yet");
});

test("a found cat's search map stays readable but closed", async ({ page }) => {
  await mockSightingApi(page, { ...missing, status: "found", found_outcome: "returned_home" });
  const now = new Date().toISOString();
  await page.route(`**/api/sightings/${SIGHTING_ID}/search**`, (r) =>
    r.fulfill({
      json: {
        ...empty,
        can_add: false,
        marks: [{ id: "m1", kind: "searched", lat: 40.4, lng: -3.7, note: null, created_at: now, is_mine: false }],
        counts: { searched: 1, poster: 0, asked: 0 },
        helpers: 1,
        last_at: now,
      },
    }),
  );
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  const section = page.getByRole("dialog").locator(".search-section");
  await expect(section.locator(".search-counts")).toContainText("1 spot searched");
  await expect(section.getByRole("button", { name: "I helped search" })).toHaveCount(0);
  await expect(section.getByRole("button", { name: "Remove" })).toHaveCount(0);
});
