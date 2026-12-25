"""Which town each post is in, for the public area pages (/lost-cats/{slug}).

Looked up once per post with OpenStreetMap's Nominatim at town level and
stored on the post. Only coarse place names leave the server's database; the
lookup sends the post's coordinates, as the app itself already does when it
shows an address.
"""

from __future__ import annotations

import logging
import re
import time
import unicodedata
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import Sighting

logger = logging.getLogger("catmap.places")

USER_AGENT = "CatMap/1.0 (+https://catmap.drytrix.com)"
# Nominatim's usage policy: at most one request per second.
MIN_INTERVAL_S = 1.1
RETRY_AFTER = timedelta(days=3)
_PLACE_KEYS = ("city", "town", "village", "municipality", "suburb", "county")
_last_call = 0.0


def slugify(name: str, country: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:80] or "place"
    return f"{base}-{country.lower()}" if country else base


def lookup(lat: float, lng: float, client: httpx.Client | None = None) -> tuple[str, str] | None:
    """(town name, ISO country code) for a point, or None when unknown."""
    global _last_call
    settings = get_settings()
    wait = MIN_INTERVAL_S - (time.monotonic() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.monotonic()
    params = {"format": "jsonv2", "lat": f"{lat:.4f}", "lon": f"{lng:.4f}", "zoom": 10}
    own = client is None
    client = client or httpx.Client(timeout=10, headers={"User-Agent": USER_AGENT})
    try:
        res = client.get(f"{settings.nominatim_url.rstrip('/')}/reverse", params=params)
        res.raise_for_status()
        address = res.json().get("address") or {}
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("place lookup failed: %s", exc)
        return None
    finally:
        if own:
            client.close()
    name = next((address[k] for k in _PLACE_KEYS if address.get(k)), None)
    country = (address.get("country_code") or "").lower()[:2]
    if not name or not country:
        return None
    return name.strip()[:100], country


def assign(db: Session, sighting: Sighting) -> bool:
    """Look up and store the post's town. Returns whether a place was found."""
    sighting.place_checked_at = datetime.now(UTC)
    found = lookup(sighting.lat, sighting.lng)
    if found:
        name, country = found
        sighting.place_name = name
        sighting.place_country = country
        sighting.place_slug = slugify(name, country)
    db.commit()
    return found is not None


def place_post(sighting_id: str) -> None:
    """Background task after a post is created."""
    if not get_settings().places_enabled:
        return
    from .database import SessionLocal

    db = SessionLocal()
    try:
        sighting = db.get(Sighting, sighting_id)
        if sighting is not None and sighting.place_slug is None:
            assign(db, sighting)
    except Exception:
        logger.exception("placing post %s failed", sighting_id)
        db.rollback()
    finally:
        db.close()


def backfill(db: Session, limit: int = 50) -> int:
    """Place posts that have no town yet (newest first); slow by design (1/s)."""
    if not get_settings().places_enabled:
        return 0
    retry_before = datetime.now(UTC) - RETRY_AFTER
    rows = db.execute(
        select(Sighting)
        .where(
            Sighting.place_slug.is_(None),
            or_(Sighting.place_checked_at.is_(None), Sighting.place_checked_at < retry_before),
        )
        .order_by(Sighting.created_at.desc())
        .limit(limit)
    ).scalars().all()
    return sum(1 for s in rows if assign(db, s))
