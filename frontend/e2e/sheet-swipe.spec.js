import { expect, test } from "@playwright/test";
import { dismissOnboarding, mockEmptyListApis } from "./helpers";

test.use({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 760 } });

/** Synthesize a one-finger drag, offsets relative to the dialog's current top. */
async function swipe(page, fromOffset, toOffset) {
  await page.evaluate(
    ([fromOffset, toOffset]) => {
      const el = document.querySelector('[role="dialog"]');
      const rect = el.getBoundingClientRect();
      const x = rect.left + 40;
      const fromY = rect.top + fromOffset;
      const toY = rect.top + toOffset;
      const at = (y) => new Touch({ identifier: 1, target: el, clientX: x, clientY: y });
      const fire = (type, y) =>
        el.dispatchEvent(
          new TouchEvent(type, {
            bubbles: true,
            cancelable: true,
            touches: type === "touchend" ? [] : [at(y)],
            changedTouches: [at(y)],
          }),
        );
      fire("touchstart", fromY);
      for (let i = 1; i <= 8; i++) fire("touchmove", fromY + ((toY - fromY) * i) / 8);
      fire("touchend", toY);
    },
    [fromOffset, toOffset],
  );
}

test("a sheet closes with a downward swipe from its top, but not from its content", async ({ page }) => {
  await mockEmptyListApis(page);
  await page.goto("/?screen=settings");
  await dismissOnboarding(page);
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  // Let the slide-in animation finish so the sheet is where the touch lands.
  await dialog.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));

  // A short drag snaps back.
  await swipe(page, 20, 60);
  await page.waitForTimeout(300);
  await expect(dialog).toBeVisible();

  // Dragging from the middle of the content does nothing (that's scrolling).
  await swipe(page, 250, 500);
  await page.waitForTimeout(300);
  await expect(dialog).toBeVisible();

  // A long drag from the handle closes it.
  await swipe(page, 20, 260);
  await expect(dialog).toBeHidden();
});
