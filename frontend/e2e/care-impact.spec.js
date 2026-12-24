import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { CAT_ID, catProfileFixture, dismissOnboarding, mockCatProfileApi } from "./helpers";

const USER = {
  id: "u1",
  email: "carer@example.com",
  email_verified: true,
  name: null,
  has_password: true,
  providers: [],
  email_prefs: { enabled: true, activity: true, following: true, nearby: true, moderation: true, digest: false },
  device_claimed: true,
  created_at: new Date().toISOString(),
};

async function signIn(page) {
  await page.addInitScript(() => localStorage.setItem("catmap_session", "test-session"));
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: USER }));
}

/** A tiny in-memory care API for one cat. */
async function mockCare(page, { caretaker = false } = {}) {
  const state = { caretakers_count: 1, is_caretaker: caretaker, last_fed_at: null, log: [] };
  const posted = [];
  await page.route(`**/api/cats/${CAT_ID}/care`, (route) => {
    const method = route.request().method();
    if (method === "POST") {
      state.is_caretaker = true;
      state.caretakers_count += 1;
    } else if (method === "DELETE") {
      state.is_caretaker = false;
      state.caretakers_count -= 1;
    }
    route.fulfill({ json: state });
  });
  await page.route(`**/api/cats/${CAT_ID}/care/log`, (route) => {
    const body = route.request().postData() || "";
    const kind = /name="kind"\r\n\r\n([a-z]+)/.exec(body)[1];
    const note = /name="note"\r\n\r\n([^\r]*)/.exec(body)?.[1] || null;
    posted.push({ kind, note });
    const entry = { id: `e${posted.length}`, kind, note, created_at: new Date().toISOString(), by_me: true };
    state.log.unshift(entry);
    if (kind === "fed") state.last_fed_at = entry.created_at;
    route.fulfill({ status: 201, json: entry });
  });
  return posted;
}

test("signed out: the care log is visible and invites signing in", async ({ page }) => {
  await mockCatProfileApi(page, catProfileFixture());
  await mockCare(page);
  await page.goto(`/?c=${CAT_ID}`);
  await dismissOnboarding(page);
  const care = page.getByRole("region", { name: "Care" });
  await expect(care).toContainText("Looked after by 1 neighbour");
  await care.getByRole("button", { name: /Sign in to look after this cat/ }).click();
  await expect(page.getByRole("dialog", { name: /account/i })).toBeVisible();
});

test("a caretaker logs feeding and a vet visit", async ({ page }) => {
  await signIn(page);
  await mockCatProfileApi(page, catProfileFixture());
  const posted = await mockCare(page);
  await page.goto(`/?c=${CAT_ID}`);
  await dismissOnboarding(page);
  const care = page.getByRole("region", { name: "Care" });

  await care.getByRole("button", { name: /I look after this cat/ }).click();
  await expect(care).toContainText("Looked after by 2 neighbours");

  // "Fed" is preselected: one tap to log a feeding.
  await care.getByRole("button", { name: "Add to care log" }).click();
  await expect(care).toContainText("last fed");

  await care.getByRole("radio", { name: /Vet visit/ }).click();
  await care.getByLabel("Add a note (optional)").fill("Ear tipped, all healthy");
  await care.getByRole("button", { name: "Add to care log" }).click();
  await expect(care.getByRole("listitem").first()).toContainText("Vet visit — Ear tipped, all healthy");
  expect(posted).toEqual([
    { kind: "fed", note: null },
    { kind: "vet", note: "Ear tipped, all healthy" },
  ]);

  const results = await new AxeBuilder({ page }).include(".care-section").analyze();
  expect(results.violations).toEqual([]);
});

test("the account screen shows your impact and badges", async ({ page }) => {
  await signIn(page);
  const badges = [
    ["first_sighting", true, 1, 1],
    ["spotter", false, 4, 10],
    ["reunion_helper", true, 1, 1],
  ].map(([id, earned, progress, target]) => ({ id, earned, progress, target }));
  await page.route("**/api/auth/impact", (route) =>
    route.fulfill({
      json: {
        stats: { spotted: 4, tips: 3, confirmations: 7, reunions_helped: 1, caring_for: 2, hearts_received: 5 },
        badges,
      },
    }),
  );
  await page.goto("/?screen=account");
  await dismissOnboarding(page);
  const impact = page.getByRole("region", { name: "Your impact" });
  await expect(impact.getByText("Reunions helped")).toBeVisible();
  await expect(impact).toContainText("Badges · 2 of 3");
  await expect(impact.locator(".badge").nth(1)).toContainText("4/10");

  for (const theme of ["light", "dark"]) {
    await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
    const results = await new AxeBuilder({ page }).include(".impact-section").analyze();
    expect(results.violations, theme).toEqual([]);
  }
});
