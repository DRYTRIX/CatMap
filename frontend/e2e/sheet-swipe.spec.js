import { expect, test } from "@playwright/test";
import { dismissOnboarding, mockEmptyListApis } from "./helpers";

test.use({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 760 } });

/** Synthesize a vertical one-finger drag inside the dialog. */
async function swipe(page, fromY, toY) {
  await page.evaluate(
    ([fromY, toY]) => {
      const el = document.querySelector('[role="dialog"]');
      const x = el.getBoundingClientRect().left + 40;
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
    [fromY, toY],
  );
}

test("a sheet closes with a downward swipe from its top, but not from its content", async ({ page }) => {
  await mockEmptyListApis(page);
  await page.goto("/?screen=settings");
  await dismissOnboarding(page);
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  const top = (await dialog.boundingBox()).y;

  // A short drag snaps back.
  await swipe(page, top + 20, top + 60);
  await page.waitForTimeout(300);
  await expect(dialog).toBeVisible();

  // Dragging from the middle of the content does nothing (that's scrolling).
  await swipe(page, top + 250, top + 500);
  await page.waitForTimeout(300);
  await expect(dialog).toBeVisible();

  // A long drag from the handle closes it.
  await swipe(page, top + 20, top + 260);
  await expect(dialog).toBeHidden();
});
