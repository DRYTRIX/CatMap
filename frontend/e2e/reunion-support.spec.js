import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { SIGHTING_ID, dismissOnboarding, mockSightingApi, sightingFixture } from "./helpers";

const mine = sightingFixture({ kind: "missing", cat_name: "Luna", is_mine: true });

async function setup(page, partners) {
  await mockSightingApi(page, mine);
  await page.route(`**/api/sightings/${SIGHTING_ID}/nearby-since`, (r) => r.fulfill({ json: [] }));
  await page.route(`**/api/sightings/${SIGHTING_ID}/search`, (r) =>
    r.fulfill({
      json: { marks: [], counts: {}, helpers: 0, last_at: null, can_add: true, can_moderate: true },
    }),
  );
  await page.route("**/api/partners", (r) => r.fulfill({ json: { tips: partners } }));
  let found = null;
  await page.route(`**/api/sightings/${SIGHTING_ID}/found`, (r) => {
    found = r.request().postData();
    r.fulfill({ json: { ...mine, status: "found", found_outcome: "returned_home" } });
  });
  return () => found;
}

test("marking a cat home celebrates, with safety tips and a coffee", async ({ page }) => {
  const sent = await setup(page, [
    { key: "tracker", url: "https://partner.example/tracker", name: "Tracky" },
    { key: "chip" },
    { key: "catflap" },
    { key: "tag" },
  ]);
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);

  await page.getByRole("dialog").getByRole("button", { name: "Mark as found" }).click();
  await page.getByRole("button", { name: "Mark found" }).click();

  const party = page.getByRole("dialog", { name: "Welcome home, Luna!" });
  await expect(party).toBeVisible();
  expect(sent()).toContain("returned_home");
  await expect(party.getByRole("button", { name: "Share the good news" })).toBeVisible();
  await expect(party.getByRole("link", { name: "Buy us a coffee" })).toHaveAttribute(
    "href",
    "https://buymeacoffee.com/drytrix",
  );
  const tracker = party.getByRole("link", { name: "See Tracky" });
  await expect(tracker).toHaveAttribute("rel", "sponsored noopener noreferrer");
  await expect(party.getByText(/Affiliate links: CatMap may earn/)).toBeVisible();

  const results = await new AxeBuilder({ page }).include(".reunion-sheet").analyze();
  expect(results.violations).toEqual([]);

  await party.getByRole("button", { name: "Done" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("a sad ending gets no celebration", async ({ page }) => {
  await setup(page, []);
  await page.goto(`/?s=${SIGHTING_ID}`);
  await dismissOnboarding(page);
  await page.getByRole("dialog").getByRole("button", { name: "Mark as found" }).click();
  await page.getByLabel("What happened?").selectOption("deceased");
  await page.getByRole("button", { name: "Mark found" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.locator(".reunion-sheet")).toHaveCount(0);
});
