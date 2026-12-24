import { expect, test } from "@playwright/test";
import { SIGHTING_ID, dismissOnboarding, mockSightingApi, sightingFixture } from "./helpers";

test("the missing poster has tear-off strips and downloads as a PDF", async ({ page }) => {
  await mockSightingApi(
    page,
    sightingFixture({ kind: "missing", cat_name: "Luna", is_mine: true, color: "tuxedo", contact: "" }),
  );
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  await page.getByRole("button", { name: /^poster$/i }).click();
  const dialog = page.getByRole("dialog", { name: "Missing cat poster" });

  // No phone yet: explain why there are no strips.
  await expect(dialog.getByLabel("Tear-off strips with your phone number")).toBeChecked();
  await expect(dialog.getByText("Add a phone number above to print tear-off strips.")).toBeVisible();
  await expect(dialog.getByTestId("tear-offs")).toHaveCount(0);

  await dialog.getByLabel("Extra phone").fill("+32 470 12 34 56");
  await expect(dialog.getByTestId("tear-offs").getByText("+32 470 12 34 56")).toHaveCount(9);
  await expect(dialog.getByText("Tuxedo").first()).toBeVisible(); // translated colour

  await dialog.getByLabel("Tear-off strips with your phone number").uncheck();
  await expect(dialog.getByTestId("tear-offs")).toHaveCount(0);

  const download = page.waitForEvent("download");
  await dialog.getByRole("button", { name: "Download PDF" }).click();
  expect((await download).suggestedFilename()).toBe("missing-luna.pdf");
});
