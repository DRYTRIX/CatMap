"""Shared search map on missing-cat posts: where helpers searched, put up
posters or asked the neighbours."""

from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import no_cache
from ..identity import Identity, optional_identity, writable_identity
from ..models import SearchMark, Sighting
from ..ratelimit import limiter
from ..schemas import SearchOut
from ..user_notifications import _haversine_km, notify_search_help

router = APIRouter(prefix="/sightings", tags=["search"])
settings = get_settings()

SEARCH_KINDS = ("searched", "poster", "asked")
MAX_NOTE = 140
# Marks must be near the post: nobody searches 20 km away for a house cat.
MAX_DISTANCE_KM = 5.0
SHOWN = 300


def _missing_post(db: Session, sighting_id: str) -> Sighting:
    sighting = db.get(Sighting, sighting_id)
    if sighting is None or sighting.kind != "missing" or sighting.status not in (
        "active",
        "found",
    ):
        raise HTTPException(status_code=404, detail="Missing-cat post not found.")
    return sighting


def _search(db: Session, sighting: Sighting, ident: Identity | None) -> dict:
    tokens = ident.tokens if ident else frozenset()
    rows = db.execute(
        select(SearchMark)
        .where(SearchMark.sighting_id == sighting.id)
        .order_by(SearchMark.created_at.desc())
        .limit(SHOWN)
    ).scalars().all()
    counts = dict(
        db.execute(
            select(SearchMark.kind, func.count(SearchMark.id))
            .where(SearchMark.sighting_id == sighting.id)
            .group_by(SearchMark.kind)
        ).all()
    )
    helpers = db.execute(
        select(func.count(func.distinct(SearchMark.device_token))).where(
            SearchMark.sighting_id == sighting.id
        )
    ).scalar_one()
    return {
        "marks": [
            {
                "id": m.id,
                "kind": m.kind,
                "lat": m.lat,
                "lng": m.lng,
                "note": m.note,
                "created_at": m.created_at,
                "is_mine": m.device_token in tokens,
            }
            for m in rows
        ],
        "counts": {k: int(counts.get(k, 0)) for k in SEARCH_KINDS},
        "helpers": int(helpers),
        "last_at": rows[0].created_at if rows else None,
        "can_add": sighting.status == "active",
        "can_moderate": sighting.creator_token in tokens,
    }


@router.get("/{sighting_id}/search", response_model=SearchOut, dependencies=[Depends(no_cache)])
def get_search(
    sighting_id: str,
    ident: Identity | None = Depends(optional_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Where people have searched for this missing cat. Public to read."""
    return _search(db, _missing_post(db, sighting_id), ident)


@router.post("/{sighting_id}/search", response_model=SearchOut, status_code=201)
@limiter.shared_limit(settings.rate_limit_comment, scope="comment")
def add_search_mark(
    request: Request,
    background_tasks: BackgroundTasks,
    sighting_id: str,
    kind: str = Form(...),
    lat: float = Form(..., ge=-90, le=90),
    lng: float = Form(..., ge=-180, le=180),
    note: str = Form(""),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Mark a spot you searched, put up a poster or asked around."""
    sighting = _missing_post(db, sighting_id)
    if sighting.status != "active":
        raise HTTPException(status_code=409, detail="This cat has been found.")
    if kind not in SEARCH_KINDS:
        raise HTTPException(status_code=422, detail="Unknown kind of search.")
    # Measured from the public spot: helpers only know that one, and measuring from
    # the real spot would let someone narrow it down by trial and error.
    if _haversine_km(sighting.public_lat, sighting.public_lng, lat, lng) > MAX_DISTANCE_KM:
        raise HTTPException(
            status_code=422,
            detail=f"Pick a spot within {MAX_DISTANCE_KM:g} km of where the cat went missing.",
        )
    text = (note or "").strip()
    if len(text) > MAX_NOTE:
        raise HTTPException(status_code=422, detail=f"Keep it under {MAX_NOTE} characters.")
    db.add(
        SearchMark(
            sighting_id=sighting.id,
            device_token=ident.device_token,
            kind=kind,
            lat=round(lat, 5),
            lng=round(lng, 5),
            note=text or None,
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    if sighting.creator_token not in ident.tokens:
        background_tasks.add_task(
            notify_search_help, sighting_id=sighting.id, search_kind=kind
        )
    return _search(db, sighting, ident)


@router.delete("/{sighting_id}/search/{mark_id}", response_model=SearchOut)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def delete_search_mark(
    request: Request,
    sighting_id: str,
    mark_id: str,
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Remove your own mark; the cat's owner can remove any mark on their post."""
    sighting = _missing_post(db, sighting_id)
    mark = db.get(SearchMark, mark_id)
    if mark is None or mark.sighting_id != sighting.id:
        raise HTTPException(status_code=404, detail="Mark not found.")
    if mark.device_token not in ident.tokens and sighting.creator_token not in ident.tokens:
        raise HTTPException(status_code=403, detail="Not your mark.")
    db.delete(mark)
    db.commit()
    return _search(db, sighting, ident)
