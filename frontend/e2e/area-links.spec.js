import { expect, test } from "@playwright/test";
import { dismissOnboarding } from "./helpers";

// Links from the server-rendered town pages (/lost-cats/{town}) into the app.

test("?add=missing opens the report wizard on 'My cat is missing'", async ({ page }) => {
  await page.goto("/?add=missing&at=51.0259,4.4776,13");
  await dismissOnboarding(page);
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("heading", { name: /Report a missing cat/ })).toBeVisible();
  await expect(dialog.getByRole("radio", { name: "My cat is missing" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  // The parameter is consumed, so a reload doesn't reopen the wizard.
  await expect(page).not.toHaveURL(/add=/);
  await expect(page).toHaveURL(/at=51\.0259/);
});

test("?at= opens the map on that town instead of locating the visitor", async ({ page }) => {
  const asked = [];
  await page.route("**/api/sightings/clusters**", (route) => {
    asked.push(new URL(route.request().url()).searchParams);
    route.fulfill({ json: [] });
  });
  await page.route("**/api/sightings?**", (route) => {
    asked.push(new URL(route.request().url()).searchParams);
    route.fulfill({ json: [] });
  });
  await page.goto("/?at=51.0259,4.4776,13");
  await dismissOnboarding(page);
  await expect.poll(() => asked.length).toBeGreaterThan(0);
  const q = asked.at(-1);
  const lat = (Number(q.get("min_lat")) + Number(q.get("max_lat"))) / 2;
  const lng = (Number(q.get("min_lng")) + Number(q.get("max_lng"))) / 2;
  expect(lat).toBeCloseTo(51.0259, 1);
  expect(lng).toBeCloseTo(4.4776, 1);
});
