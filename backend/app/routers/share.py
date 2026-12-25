"""Server-rendered share pages with Open Graph tags for social crawlers."""

import html
import re

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Cat, Sighting

router = APIRouter(tags=["share"])
settings = get_settings()

_MAX_DESC = 200
_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def _site_base() -> str:
    return settings.public_site_url.rstrip("/")


def _share_description(sighting: Sighting) -> str:
    text = (sighting.description or "").strip()
    if sighting.status == "found":
        base = "This missing cat was reunited"
    elif sighting.kind == "found":
        base = "Found cat — do you know its owner?"
    elif sighting.kind == "missing":
        base = "Missing cat — can you help?"
    else:
        base = "A cat was spotted on CatMap"
    if not text:
        return base
    if len(text) > _MAX_DESC:
        text = text[: _MAX_DESC - 1] + "…"
    return f"{base}: {text}"


def _share_title(sighting: Sighting) -> str:
    if sighting.status == "found":
        return "Missing cat found on CatMap"
    if sighting.kind == "missing":
        return "Missing cat on CatMap — can you help?"
    if sighting.kind == "found":
        return "Found cat on CatMap — is it yours?"
    return "Cat sighting on CatMap"


def _share_html(sighting: Sighting) -> str:
    site = _site_base()
    return _page_html(
        title=_share_title(sighting),
        description=_share_description(sighting),
        share_url=f"{site}/s/{sighting.id}",
        app_url=f"/?s={sighting.id}",
        image_url=f"{site}/api/sightings/{sighting.id}/thumbnail",
        link_text="Open this cat sighting in CatMap",
    )


def _page_html(
    *, title: str, description: str, share_url: str, app_url: str, image_url: str, link_text: str
) -> str:
    esc = html.escape
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="CatMap" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(share_url)}" />
  <meta property="og:image" content="{esc(image_url)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(title)}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{esc(image_url)}" />
  <meta http-equiv="refresh" content="0;url={esc(app_url)}" />
  <link rel="canonical" href="{esc(share_url)}" />
</head>
<body>
  <p><a href="{esc(app_url)}">{esc(link_text)}</a></p>
</body>
</html>"""


def _cat_share_html(cat: Cat, sightings: list[Sighting]) -> str:
    site = _site_base()
    name = (cat.name or "").strip()
    latest = sightings[-1]  # oldest first
    missing = any(s.kind == "missing" and s.status == "active" for s in sightings)
    count = len(sightings)
    times = "once" if count == 1 else f"{count} times"
    if missing:
        title = f"{name or 'A cat'} is missing — can you help?"
        description = f"{name or 'This cat'} has been reported missing on CatMap. Seen {times}."
    else:
        title = f"{name or 'A neighbourhood cat'} on CatMap"
        description = f"{name or 'This cat'} has been spotted {times} on CatMap."
    return _page_html(
        title=title,
        description=description,
        share_url=f"{site}/c/{cat.id}",
        app_url=f"/?c={cat.id}",
        image_url=f"{site}/api/sightings/{latest.id}/thumbnail",
        link_text="Open this cat in CatMap",
    )


def _gone_html(app_url: str, what: str = "cat sighting") -> str:
    """Landing page for a link whose sighting (or cat) was removed or hidden.

    Still a 404 (so crawlers drop it), but people who tap an old shared link
    are sent into the app, which explains in their language that the cat is
    no longer listed, instead of seeing a raw JSON error.
    """
    esc_app = html.escape(app_url)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Not found · CatMap</title>
  <meta name="robots" content="noindex" />
  <meta http-equiv="refresh" content="0;url={esc_app}" />
</head>
<body>
  <p>This {html.escape(what)} is no longer on CatMap. <a href="{esc_app}">Open the map</a></p>
</body>
</html>"""


@router.get("/s/{sighting_id}", response_class=HTMLResponse)
def share_page(sighting_id: str, db: Session = Depends(get_db)) -> HTMLResponse:
    """HTML share landing page with OG tags; redirects humans to the SPA."""
    if not _UUID_RE.match(sighting_id):
        return HTMLResponse(content=_gone_html("/"), status_code=404)

    sighting = db.get(Sighting, sighting_id)
    if sighting is None or sighting.status not in ("active", "found"):
        # The app shows its own translated "not found" for this id.
        return HTMLResponse(content=_gone_html(f"/?s={sighting_id}"), status_code=404)

    return HTMLResponse(content=_share_html(sighting))


@router.get("/c/{cat_id}", response_class=HTMLResponse)
def cat_share_page(cat_id: str, db: Session = Depends(get_db)) -> HTMLResponse:
    """Share landing page for a cat profile (OG tags; redirects humans to the SPA)."""
    from .cats import _active_sightings

    if not _UUID_RE.match(cat_id):
        return HTMLResponse(content=_gone_html("/", "cat"), status_code=404)
    cat = db.get(Cat, cat_id)
    sightings = _active_sightings(db, cat_id) if cat is not None else []
    if not sightings:
        return HTMLResponse(content=_gone_html(f"/?c={cat_id}", "cat"), status_code=404)
    return HTMLResponse(content=_cat_share_html(cat, sightings))
