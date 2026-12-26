import { isNativePlatform } from "./platform";

/** Buy Me a Coffee page (the town pages use the same, backend/app/partners.py). */
export const DONATE_URL = "https://buymeacoffee.com/drytrix";

const SNOOZE_KEY = "catmap_support_snoozed_until";
const SNOOZE_DAYS = 60;

/**
 * Donation prompts are web only: app stores don't allow tips to the
 * developer through an outside payment page.
 */
export function canAskForSupport() {
  try {
    return !isNativePlatform();
  } catch {
    return true;
  }
}

/** True while "Not now" on a support card is in effect. */
export function supportSnoozed(now = Date.now()) {
  try {
    return Number(localStorage.getItem(SNOOZE_KEY) || 0) > now;
  } catch {
    return false;
  }
}

export function snoozeSupport(now = Date.now()) {
  try {
    localStorage.setItem(SNOOZE_KEY, String(now + SNOOZE_DAYS * 86_400_000));
  } catch {
    /* private mode: the card just comes back */
  }
}
