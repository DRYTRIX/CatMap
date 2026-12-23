import { expect, test } from "@playwright/test";
import { dismissOnboarding } from "./helpers";

test("opening the add-sighting wizard shows the photo requirements as pending", async ({ page }) => {
  await page.goto("/");
  await dismissOnboarding(page);

  const addButton = page.getByRole("button", { name: "Add cat" });
  await expect(addButton).toBeVisible();
  await addButton.click();

  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("heading", { name: /add a cat sighting/i })).toBeVisible();

  // No photo selected yet: can't proceed, and every requirement is pending.
  await expect(dialog.getByRole("button", { name: "Next" })).toBeDisabled();
  await expect(dialog.getByLabel("Photo added: pending")).toBeVisible();
  await expect(dialog.getByLabel("Photos analyzed: pending")).toBeVisible();
  await expect(dialog.getByLabel("Cat detected: pending")).toBeVisible();

  // Escape closes the wizard.
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
});

test("a photo without a detectable cat can still be posted, and the pin shows a street name", async ({ page }) => {
  test.setTimeout(60000);
  await page.route("**/nominatim.openstreetmap.org/reverse**", (route) =>
    route.fulfill({
      json: { address: { road: "Kerkstraat", city: "Ghent" }, display_name: "Kerkstraat, Ghent" },
    }),
  );
  await page.goto("/");
  await dismissOnboarding(page);
  await page.getByRole("button", { name: "Add cat" }).click();
  const dialog = page.getByRole("dialog");

  await dialog
    .locator('input[type="file"]')
    .first()
    .setInputFiles(new URL("./fixtures/not-a-cat.jpg", import.meta.url).pathname);
  // Not a blocker: it is queued for review, so the warning says so and Next works.
  // (CI has no detection model, which shows the "reviewed after posting" variant.)
  await expect(
    dialog.getByText(/a moderator will check it|reviewed after posting/i),
  ).toBeVisible({ timeout: 30000 });
  await dialog.getByRole("button", { name: "Next" }).click();

  const map = dialog.locator(".leaflet-container");
  await expect(map).toBeVisible();
  const box = await map.boundingBox();
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(dialog.getByText("Near Kerkstraat, Ghent")).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Next" })).toBeEnabled();
  await expect(map.locator(".leaflet-control-attribution")).not.toContainText("Leaflet");
});
