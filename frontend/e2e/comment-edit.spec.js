import { expect, test } from "@playwright/test";
import { SIGHTING_ID, dismissOnboarding, mockSightingApi, sightingFixture } from "./helpers";

test("you can fix a typo in your own comment, and it shows as edited", async ({ page }) => {
  await mockSightingApi(page, sightingFixture());
  let comment = {
    id: "c1",
    sighting_id: SIGHTING_ID,
    text: "Seen at the bakkery",
    lat: null,
    lng: null,
    created_at: new Date(Date.now() - 3600e3).toISOString(),
    edited_at: null,
    is_mine: true,
  };
  let sent = null;
  await page.route(`**/api/sightings/${SIGHTING_ID}/comments**`, async (route) => {
    const req = route.request();
    if (req.method() === "PATCH") {
      sent = req.postDataBuffer().toString();
      comment = { ...comment, text: "Seen at the bakery", edited_at: new Date().toISOString() };
      await route.fulfill({ json: comment });
      return;
    }
    await route.fulfill({ json: [comment] });
  });

  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  const dialog = page.getByRole("dialog").filter({ hasText: "Cat sighting" });
  const item = dialog.locator(".comment-item");
  await expect(item).toContainText("Seen at the bakkery");
  // Your own comment: edit and delete, no report.
  await expect(item.getByRole("button", { name: "Report" })).toHaveCount(0);

  await item.getByRole("button", { name: "Edit" }).click();
  const box = item.getByRole("textbox", { name: "Edit your comment" });
  await expect(box).toBeFocused();
  await expect(item.getByRole("button", { name: "Save" })).toBeDisabled();
  await box.fill("Seen at the bakery");
  await item.getByRole("button", { name: "Save" }).click();

  await expect(item.locator(".comment-text")).toHaveText("Seen at the bakery");
  await expect(item.locator(".comment-meta")).toContainText("edited");
  expect(sent).toContain("Seen at the bakery");
});
