import { expect, test } from "@playwright/test";
import { dismissOnboarding } from "./helpers";

const GHENT = { lat: 51.05, lng: 3.72 };

/** Record every map data request's bbox centre and zoom. */
async function trackMapRequests(page, clusters) {
  const seen = [];
  const record = (route) => {
    const q = new URL(route.request().url()).searchParams;
    seen.push({
      lat: (Number(q.get("min_lat")) + Number(q.get("max_lat"))) / 2,
      lng: (Number(q.get("min_lng")) + Number(q.get("max_lng"))) / 2,
      zoom: Number(q.get("zoom") || 99),
    });
  };
  await page.route("**/api/sightings/clusters?**", async (route) => {
    record(route);
    await route.fulfill({ json: clusters });
  });
  await page.route("**/api/sightings?**", async (route) => {
    record(route);
    await route.fulfill({ json: [] });
  });
  return seen;
}

const near = (a, b, tol) => Math.abs(a - b) < tol;

test("first visit without location frames where the cats are", async ({ page }) => {
  const seen = await trackMapRequests(page, [
    { lat: 51.05, lng: 3.72, count: 30, min_lat: 50.95, min_lng: 3.6, max_lat: 51.15, max_lng: 3.85 },
    { lat: 40.7, lng: -74, count: 1 },
  ]);
  await page.goto("/");
  await dismissOnboarding(page);

  await expect
    .poll(() => seen.some((v) => near(v.lat, GHENT.lat, 0.3) && near(v.lng, GHENT.lng, 0.3)))
    .toBe(true);
  const stored = await page.evaluate(() => JSON.parse(localStorage.getItem("catmap_map_view")));
  expect(near(stored.lat, GHENT.lat, 0.3) && stored.zoom >= 9).toBe(true);
});

test("returning visitors reopen their last view", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("catmap_map_view", JSON.stringify({ lat: 48.85, lng: 2.35, zoom: 14 }));
  });
  const seen = await trackMapRequests(page, []);
  await page.goto("/");
  await dismissOnboarding(page);

  await expect.poll(() => seen.length).toBeGreaterThan(0);
  expect(near(seen[0].lat, 48.85, 0.05) && near(seen[0].lng, 2.35, 0.05)).toBe(true);
});

test("shared location still wins on a first visit", async ({ page, context }) => {
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ latitude: 50.85, longitude: 4.35 });
  const seen = await trackMapRequests(page, [
    { lat: 51.05, lng: 3.72, count: 30, min_lat: 50.95, min_lng: 3.6, max_lat: 51.15, max_lng: 3.85 },
  ]);
  await page.goto("/");
  await dismissOnboarding(page);

  await expect
    .poll(() => {
      const last = seen.at(-1);
      return last ? near(last.lat, 50.85, 0.05) && near(last.lng, 4.35, 0.05) : false;
    })
    .toBe(true);
});

test("a shared link zooms to the cat even when the world view technically contains it", async ({ page }) => {
  const { mockSightingApi, sightingFixture } = await import("./helpers");
  await page.setViewportSize({ width: 1280, height: 800 });
  const sighting = sightingFixture();
  await mockSightingApi(page, sighting);
  const seen = await trackMapRequests(page, []);
  await page.goto(`/?s=${sighting.id}`);

  await expect
    .poll(() =>
      seen.some(
        (v) => v.zoom === 99 && near(v.lat, sighting.lat, 0.1) && near(v.lng, sighting.lng, 0.1),
      ),
    )
    .toBe(true);
});

test("a failed map load shows one banner that fits a small phone", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.addInitScript(() => localStorage.setItem("catmap_lang", "de"));
  await page.route("**/api/sightings/clusters?**", (route) => route.fulfill({ status: 503, json: {} }));
  await page.goto("/");
  await dismissOnboarding(page);

  const banner = page.locator(".map-error-banner");
  await expect(banner).toBeVisible();
  await expect(banner).toHaveAttribute("role", "status");
  const box = await banner.boundingBox();
  const btn = await banner.getByRole("button").boundingBox();
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(360);
  expect(btn.x + btn.width).toBeLessThanOrEqual(box.x + box.width);
  // The banner is the only error message: no duplicate toast.
  await expect(page.locator(".toast")).toHaveCount(0);
});
