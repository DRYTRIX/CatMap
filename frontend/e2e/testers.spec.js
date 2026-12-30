import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { dismissOnboarding } from "./helpers";

const GROUP = "https://groups.google.com/g/catmap-testers";

async function withGroup(page) {
  await page.route("**/env-config.js", (r) =>
    r.fulfill({
      contentType: "application/javascript",
      body: `window.__CATMAP_ENV__={testerGroupUrl:"${GROUP}"};`,
    }),
  );
}

test("/testers explains how to join the Android test, step by step", async ({ page }) => {
  await withGroup(page);
  await page.goto("/testers");
  await dismissOnboarding(page);
  const dialog = page.getByRole("dialog", { name: "Help us launch CatMap on Android" });
  await expect(dialog).toBeVisible();
  await expect(page).toHaveURL(/\?screen=testers$/);
  await expect(dialog.getByRole("link", { name: "Join the group" })).toHaveAttribute("href", GROUP);
  await expect(dialog.getByRole("link", { name: "Become a tester" })).toHaveAttribute(
    "href",
    "https://play.google.com/apps/testing/com.drytrix.catmap",
  );
  await expect(dialog.getByText("Keep it for 14 days")).toBeVisible();

  const results = await new AxeBuilder({ page }).include(".testers-sheet").analyze();
  expect(results.violations).toEqual([]);

  // Closing goes back to the map, not away from CatMap.
  await dialog.getByRole("button", { name: "Close" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("without a tester group the page skips the group step", async ({ page }) => {
  await page.goto("/?screen=testers");
  await dismissOnboarding(page);
  const dialog = page.getByRole("dialog", { name: "Help us launch CatMap on Android" });
  await expect(dialog.getByRole("link", { name: "Become a tester" })).toBeVisible();
  await expect(dialog.getByRole("link", { name: "Join the group" })).toHaveCount(0);
});

test.describe("on an Android phone", () => {
  test.use({
    userAgent: "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/131 Mobile Safari/537.36",
    viewport: { width: 412, height: 860 },
  });

  test("a banner invites Android visitors to become testers", async ({ page }) => {
    await withGroup(page);
    await page.goto("/");
    await dismissOnboarding(page);
    const banner = page.getByRole("complementary", { name: "Become a tester for the Android app" });
    await expect(banner).toBeVisible({ timeout: 8000 });
    await banner.getByRole("button", { name: "I'll help" }).click();
    await expect(page.getByRole("dialog", { name: "Help us launch CatMap on Android" })).toBeVisible();
  });
});
