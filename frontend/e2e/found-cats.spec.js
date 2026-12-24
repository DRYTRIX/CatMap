import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { SIGHTING_ID, dismissOnboarding, mockSightingApi, sightingFixture } from "./helpers";

const foundCat = (overrides = {}) =>
  sightingFixture({
    kind: "found",
    cat_name: "Tigger",
    contact: "+32 470 12 34 56",
    contact_public: true,
    description: "Friendly ginger tom, blue collar",
    ...overrides,
  });

test("someone's found cat: contact the finder, no 'still there' button", async ({ page }) => {
  await mockSightingApi(page, foundCat());
  let message = null;
  await page.route(`**/api/sightings/${SIGHTING_ID}/message`, (route) => {
    message = route.request().postData();
    route.fulfill({ json: { sent: true } });
  });
  await page.route(`**/api/sightings/${SIGHTING_ID}/missing-matches`, (r) => r.fulfill({ json: [] }));
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  const sheet = page.getByRole("dialog");

  await expect(sheet.getByRole("heading", { name: /Found cat/ })).toBeVisible();
  await expect(sheet.locator(".kind-badge--foundcat")).toHaveText("Found cat");
  await expect(sheet.getByRole("link", { name: /\+32 470 12 34 56/ })).toBeVisible();
  await expect(sheet.locator(".btn-confirm")).toHaveCount(0);

  await sheet.getByRole("button", { name: "This is my cat! Message the finder" }).click();
  await sheet.getByPlaceholder(/Describe your cat/).fill("White tip on his tail, chipped");
  await sheet.getByRole("button", { name: "Send tip" }).click();
  await expect.poll(() => message).toContain("White tip on his tail");

  const results = await new AxeBuilder({ page }).include(".missing-card").analyze();
  expect(results.violations).toEqual([]);
});

test("the finder closes their post with 'Back with its owner'", async ({ page }) => {
  await mockSightingApi(page, foundCat({ is_mine: true }));
  await page.route(`**/api/sightings/${SIGHTING_ID}/missing-matches`, (r) => r.fulfill({ json: [] }));
  let sent = null;
  await page.route(`**/api/sightings/${SIGHTING_ID}/found`, (route) => {
    sent = route.request().postData();
    route.fulfill({ json: foundCat({ is_mine: true, status: "found", found_outcome: "owner_found" }) });
  });
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);

  await page.getByRole("button", { name: "Close post" }).click();
  const dialog = page.getByRole("dialog", { name: "Close this post?" });
  const outcome = dialog.getByLabel("What happened?");
  await expect(outcome).toHaveValue("owner_found");
  await expect(outcome.locator("option")).toHaveText([
    "Back with its owner",
    "Brought to a shelter or vet",
    "Found a new home",
  ]);
  await dialog.getByRole("button", { name: "Close post" }).click();
  await expect.poll(() => sent).toMatch(/name="outcome"\r\n\r\nowner_found/);
});

test("the report wizard offers 'I found a cat'", async ({ page }) => {
  await page.goto("/");
  await dismissOnboarding(page);
  await page.getByRole("button", { name: /add|post|report/i }).first().click();
  const wizard = page.getByRole("dialog");
  await wizard.getByRole("radio", { name: "I found a cat" }).click();
  await expect(wizard.getByRole("heading", { name: "🏠 I found a cat" })).toBeVisible();
});
