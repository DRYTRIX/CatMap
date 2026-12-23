import { expect, test } from "@playwright/test";

// The header packs nine controls into one or two rows; long translations used
// to push "Add cat" off-screen on phones. Every control must stay fully visible.
const WIDTHS = [320, 375, 412, 600, 768, 1024];
const LANGUAGES = ["en", "nl", "de", "fr"];

for (const lang of LANGUAGES) {
  test(`header controls fit the screen in ${lang}`, async ({ page }) => {
    await page.addInitScript((l) => {
      localStorage.setItem("catmap_lang", l);
      localStorage.setItem("catmap_onboarding_dismissed", "1");
    }, lang);
    for (const width of WIDTHS) {
      await page.setViewportSize({ width, height: 800 });
      await page.goto("/");
      await expect(page.locator(".header-actions")).toBeVisible();
      const problems = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth;
        const out = [];
        for (const el of document.querySelectorAll(".site-header button, .site-header input")) {
          const r = el.getBoundingClientRect();
          if (r.left < -1 || r.right > vw + 1) out.push(`${el.getAttribute("aria-label") || el.className} ${Math.round(r.left)}..${Math.round(r.right)}`);
        }
        for (const label of document.querySelectorAll(".add-btn-label")) {
          if (label.offsetWidth && label.scrollWidth > label.clientWidth) out.push(`truncated "${label.textContent}"`);
        }
        return out;
      });
      expect(problems, `at ${width}px`).toEqual([]);
    }
  });
}
