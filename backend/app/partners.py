"""Affiliate partner links for the "keep your cat safe" tips.

Configured per slot with PARTNER_<SLOT>_URL / PARTNER_<SLOT>_NAME. A slot
without a valid https URL is left out: its tip is still shown, without a link.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from .config import get_settings

# Tip order, also used by the app and the town pages. "chip" never has a
# partner: checking the registration is free advice.
TIPS = ("tracker", "chip", "catflap", "tag")
SLOTS = ("tracker", "catflap", "tag")

# Buy Me a Coffee page (also in the app: frontend/src/lib/support.js).
DONATE_URL = "https://buymeacoffee.com/drytrix"


def _valid(url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme == "https" and bool(parts.netloc) and " " not in url


def partner_links() -> dict[str, dict[str, str]]:
    """Configured partners by slot: {"tracker": {"url": ..., "name": ...}}."""
    settings = get_settings()
    out: dict[str, dict[str, str]] = {}
    for slot in SLOTS:
        url = (getattr(settings, f"partner_{slot}_url", "") or "").strip()
        if not _valid(url):
            continue
        name = (getattr(settings, f"partner_{slot}_name", "") or "").strip()[:40]
        out[slot] = {"url": url, "name": name}
    return out
