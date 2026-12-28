import math
from datetime import UTC, datetime, timedelta

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..cat_detection import detect_cat, get_detection_status
from ..config import get_settings
from ..database import get_db
from ..deps import no_cache
from ..identity import Identity, identity, optional_identity, writable_identity
from ..images import InvalidImageError, extract_gps, process_upload
from ..location_privacy import shown_position
from ..matching import index_post
from ..models import Confirmation, Heart, Photo, Report, Sighting, Watch
from ..notifications import notify_sighting_created, notify_sighting_reported
from ..places import place_post
from ..ratelimit import limiter
from ..schemas import (
    ConfirmResult,
    CreateSightingResult,
    MissingMatch,
    NearbyDot,
    PhotoOut,
    PrivateMessageResult,
    ReportResult,
    SightingCluster,
    SightingDetail,
    SightingDot,
)

router = APIRouter(prefix="/sightings", tags=["sightings"])
settings = get_settings()

MAX_DESCRIPTION = 1000
MAX_COLOR = 30
MAX_CAT_NAME = 50
MAX_CONTACT = 200
MAX_PHOTOS_PER_SIGHTING = 6

# Reasons accepted by the report endpoint (empty string = unspecified).
ALLOWED_REPORT_REASONS = {"not_a_cat", "spam", "wrong_location", "duplicate", "other"}

# Post types: spotted cat vs lost-cat seeking help.
ALLOWED_KINDS = {"sighting", "missing", "found"}
# Posts with an owner/finder to contact: "my cat is missing", "I found a cat".
CONTACT_KINDS = ("missing", "found")

# Statuses that are still fetchable by id / photo (map only shows "active").
VIEWABLE_STATUSES = {"active", "found"}

# How a missing-cat post ended (POST /{id}/found).
FOUND_OUTCOMES = {"returned_home", "found_by_others", "deceased"}
# How an "I found a cat" post ends.
FINDER_OUTCOMES = {"owner_found", "shelter", "rehomed"}

# Creator can still open their own posts that are off the public map.
OWNER_VIEWABLE_STATUSES = {"active", "found", "pending", "gone", "hidden"}

# Statuses listed in "My cats".
MINE_STATUSES = ("active", "found", "pending", "gone", "hidden")


def _photo_url(sighting_id: str) -> str:
    return f"/api/sightings/{sighting_id}/photo"


def _thumb_url(sighting_id: str) -> str:
    return f"/api/sightings/{sighting_id}/thumbnail"


def _photos(s: Sighting) -> list[PhotoOut]:
    items = [
        PhotoOut(
            id="primary",
            position=0,
            photo_url=_photo_url(s.id),
            thumbnail_url=_thumb_url(s.id),
        )
    ]
    for p in s.photos:
        items.append(
            PhotoOut(
                id=p.id,
                position=p.position,
                photo_url=f"/api/sightings/{s.id}/photos/{p.id}",
                thumbnail_url=f"/api/sightings/{s.id}/photos/{p.id}/thumbnail",
            )
        )
    return items


def _last_seen(s: Sighting) -> datetime:
    """Effective last-seen time (falls back to creation for pre-migration rows)."""
    return s.last_seen_at or s.created_at


# How far back a "seen at" / "missing since" time may go.
MAX_SEEN_AGE_DAYS = 365


def _aware(dt: datetime) -> datetime:
    """Treat naive datetimes (SQLite in tests) as UTC."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _effective_seen(s: Sighting) -> datetime:
    """When the cat was seen / went missing (falls back to posting time)."""
    return s.seen_at or s.created_at


def _parse_seen_at(value: str | None) -> datetime | None:
    """Parse an ISO-8601 'seen at' time from a form field.

    Empty means "when posted" (None). Times without an offset are taken as UTC.
    A few minutes ahead (clock skew) is clamped to now; further in the future,
    or older than MAX_SEEN_AGE_DAYS, is rejected.
    """
    if value is None or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid date and time.") from exc
    dt = _aware(dt).astimezone(UTC)
    now = datetime.now(UTC)
    if dt > now + timedelta(minutes=10):
        raise HTTPException(status_code=400, detail="That time is in the future.")
    if dt < now - timedelta(days=MAX_SEEN_AGE_DAYS):
        raise HTTPException(status_code=400, detail="That time is more than a year ago.")
    return min(dt, now)


def _is_stale(last_seen: datetime) -> bool:
    """True when a sighting hasn't been confirmed within the staleness window."""
    if settings.stale_after_days <= 0:
        return False
    # created_at/last_seen_at may be naive when read back from SQLite in tests.
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=UTC)
    return last_seen < datetime.now(UTC) - timedelta(days=settings.stale_after_days)


def _detail(
    s: Sighting,
    *,
    tokens: frozenset[str] | None = None,
    watching: bool | None = None,
    hearted: bool | None = None,
    db: Session | None = None,
) -> dict:
    last_seen = _last_seen(s)
    is_mine = bool(tokens and s.creator_token in tokens)
    contact_public = bool(getattr(s, "contact_public", False))
    # Hide contact from the public unless the owner opted in; always show to owner.
    contact = s.contact if (is_mine or contact_public) else None
    # Only the poster sees the real spot; everyone else the blurred public one.
    lat, lng = shown_position(s, is_mine=is_mine)
    return {
        "id": s.id,
        "lat": lat,
        "lng": lng,
        "description": s.description,
        "confirmations_count": s.confirmations_count,
        "created_at": s.created_at,
        "last_seen_at": last_seen,
        "seen_at": s.seen_at,
        "stale": _is_stale(last_seen),
        "photo_url": _photo_url(s.id),
        "thumbnail_url": _thumb_url(s.id),
        "photos": _photos(s),
        "color": s.color,
        "is_ear_tipped": s.is_ear_tipped,
        "is_stray": s.is_stray,
        "cat_id": s.cat_id,
        "kind": s.kind,
        "status": s.status,
        "cat_name": s.cat_name,
        "contact": contact,
        "contact_public": contact_public,
        "is_mine": is_mine,
        "watching": bool(watching) if watching is not None else False,
        "hearted": bool(hearted) if hearted is not None else False,
        "hearts_count": int(getattr(s, "hearts_count", 0) or 0),
        "found_outcome": s.found_outcome,
        "found_story": s.found_story,
        "story_public": bool(getattr(s, "story_public", False)),
        "resolved_at": s.resolved_at,
    }


def _is_watching(
    db: Session, tokens: frozenset[str] | None, target_type: str, target_id: str
) -> bool:
    if not tokens:
        return False
    row = db.execute(
        select(Watch.id).where(
            Watch.device_token.in_(tokens),
            Watch.target_type == target_type,
            Watch.target_id == target_id,
        )
    ).scalar_one_or_none()
    return row is not None


def _is_hearted(
    db: Session,
    tokens: frozenset[str] | None,
    user_id: str | None,
    target_type: str,
    target_id: str,
) -> bool:
    if user_id:
        row = db.execute(
            select(Heart.id).where(
                Heart.user_id == user_id,
                Heart.target_type == target_type,
                Heart.target_id == target_id,
            )
        ).scalar_one_or_none()
        if row:
            return True
    if not tokens:
        return False
    row = db.execute(
        select(Heart.id).where(
            Heart.device_token.in_(tokens),
            Heart.target_type == target_type,
            Heart.target_id == target_id,
        )
    ).scalar_one_or_none()
    return row is not None


def _bbox_filter_conditions(
    min_lat: float,
    max_lat: float,
    min_lng: float,
    max_lng: float,
    since: datetime | None,
    until: datetime | None,
    color: str | None,
    is_ear_tipped: bool | None,
    is_stray: bool | None,
    min_confidence: float | None,
    kind: str | None = None,
) -> list:
    """Build the active-status + bounding-box + discovery-filter WHERE clauses.

    Shared by ``list_sightings`` and ``cluster_sightings`` so the map applies the
    same filters whether it's showing exact dots (zoomed in) or grid clusters
    (zoomed out).
    """
    conditions = [
        Sighting.status == "active",
        Sighting.public_lat >= min_lat,
        Sighting.public_lat <= max_lat,
    ]
    if min_lng <= max_lng:
        conditions.extend(
            [
                Sighting.public_lng >= min_lng,
                Sighting.public_lng <= max_lng,
            ]
        )
    else:
        # View crosses the antimeridian (e.g. Fiji / Pacific): lng is in
        # [min_lng, 180] ∪ [-180, max_lng].
        conditions.append(or_(Sighting.public_lng >= min_lng, Sighting.public_lng <= max_lng))
    if since is not None:
        # Date filters go by when the cat was seen, not when it was posted.
        conditions.append(func.coalesce(Sighting.seen_at, Sighting.created_at) >= since)
    if until is not None:
        conditions.append(func.coalesce(Sighting.seen_at, Sighting.created_at) <= until)
    if color is not None:
        conditions.append(Sighting.color == color)
    if is_ear_tipped is not None:
        conditions.append(Sighting.is_ear_tipped == is_ear_tipped)
    if is_stray is not None:
        conditions.append(Sighting.is_stray == is_stray)
    if min_confidence is not None:
        conditions.append(Sighting.cat_confidence >= min_confidence)
    if kind is not None:
        conditions.append(Sighting.kind == kind)
    return conditions


def _normalize_kind(kind: str | None) -> str:
    value = (kind or "sighting").strip().lower()
    if value not in ALLOWED_KINDS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid kind (expected one of: {', '.join(sorted(ALLOWED_KINDS))}).",
        )
    return value


def _get_viewable_sighting(
    db: Session, sighting_id: str, tokens: frozenset[str] | None = None
) -> Sighting:
    """Fetch a sighting that is still viewable (active/found), or the owner's off-map post."""
    sighting = db.get(Sighting, sighting_id)
    if sighting is None:
        raise HTTPException(status_code=404, detail="Sighting not found.")
    if sighting.status in VIEWABLE_STATUSES:
        return sighting
    if (
        tokens
        and sighting.creator_token in tokens
        and sighting.status in OWNER_VIEWABLE_STATUSES
    ):
        return sighting
    raise HTTPException(status_code=404, detail="Sighting not found.")


@router.get("", response_model=list[SightingDot])
def list_sightings(
    min_lat: float,
    max_lat: float,
    min_lng: float,
    max_lng: float,
    since: datetime | None = None,
    until: datetime | None = None,
    color: str | None = None,
    is_ear_tipped: bool | None = None,
    is_stray: bool | None = None,
    min_confidence: float | None = None,
    kind: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> list[SightingDot]:
    """Return lightweight dots within the given bounding box."""
    if min_lat > max_lat:
        raise HTTPException(status_code=400, detail="Invalid bounding box.")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be >= 0.")
    if kind is not None and kind not in ALLOWED_KINDS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid kind (expected one of: {', '.join(sorted(ALLOWED_KINDS))}).",
        )

    effective_limit = settings.max_dots_per_query
    if limit is not None:
        if limit < 1:
            raise HTTPException(status_code=400, detail="limit must be >= 1.")
        effective_limit = min(limit, settings.max_dots_per_query)

    conditions = _bbox_filter_conditions(
        min_lat, max_lat, min_lng, max_lng,
        since, until, color, is_ear_tipped, is_stray, min_confidence, kind,
    )

    stmt = (
        select(
            Sighting.id,
            Sighting.public_lat.label("lat"),
            Sighting.public_lng.label("lng"),
            Sighting.confirmations_count,
            Sighting.description,
            Sighting.created_at,
            Sighting.seen_at,
            Sighting.last_seen_at,
            Sighting.kind,
            Sighting.hearts_count,
        )
        .where(*conditions)
        .order_by(Sighting.created_at.desc())
        .limit(effective_limit)
        .offset(offset)
    )
    rows = db.execute(stmt).all()
    return [
        SightingDot(
            id=r.id,
            lat=r.lat,
            lng=r.lng,
            confirmations_count=r.confirmations_count,
            description=r.description,
            created_at=r.created_at,
            seen_at=r.seen_at,
            thumbnail_url=_thumb_url(r.id),
            stale=_is_stale(r.last_seen_at or r.created_at),
            kind=r.kind,
            hearts_count=int(r.hearts_count or 0),
        )
        for r in rows
    ]


@router.get("/clusters", response_model=list[SightingCluster])
def cluster_sightings(
    min_lat: float,
    max_lat: float,
    min_lng: float,
    max_lng: float,
    zoom: int = Query(..., ge=0, le=22),
    since: datetime | None = None,
    until: datetime | None = None,
    color: str | None = None,
    is_ear_tipped: bool | None = None,
    is_stray: bool | None = None,
    min_confidence: float | None = None,
    kind: str | None = None,
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> list[SightingCluster]:
    """Aggregate active sightings into a grid so zoomed-out views never drop dots.

    Unlike ``list_sightings`` (which caps at ``max_dots_per_query``), this counts
    *every* sighting in the box by binning to a zoom-dependent grid. ``round`` is
    used for the grid key because it exists on both SQLite and PostgreSQL. Honors
    the same discovery filters as ``list_sightings`` so filtering works at every
    zoom level.
    """
    if min_lat > max_lat:
        raise HTTPException(status_code=400, detail="Invalid bounding box.")
    if kind is not None and kind not in ALLOWED_KINDS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid kind (expected one of: {', '.join(sorted(ALLOWED_KINDS))}).",
        )

    cell = settings.cluster_base_degrees / (2**zoom)
    lat_key = func.round(Sighting.public_lat / cell)
    lng_key = func.round(Sighting.public_lng / cell)

    conditions = _bbox_filter_conditions(
        min_lat, max_lat, min_lng, max_lng,
        since, until, color, is_ear_tipped, is_stray, min_confidence, kind,
    )

    # Group into a zoom-dependent grid for binning, but return each cluster at the
    # centroid of its cats (avg lat/lng) — not the grid node — so the marker sits
    # on the real sightings and clicking flies to the right place.
    stmt = (
        select(
            func.avg(Sighting.public_lat).label("c_lat"),
            func.avg(Sighting.public_lng).label("c_lng"),
            func.count().label("n"),
            func.min(Sighting.public_lat).label("min_lat"),
            func.max(Sighting.public_lat).label("max_lat"),
            func.min(Sighting.public_lng).label("min_lng"),
            func.max(Sighting.public_lng).label("max_lng"),
        )
        .where(*conditions)
        .group_by(lat_key, lng_key)
    )
    rows = db.execute(stmt).all()
    # Counts are exact — nothing is silently dropped.
    return [
        SightingCluster(
            lat=r.c_lat,
            lng=r.c_lng,
            count=r.n,
            min_lat=r.min_lat,
            max_lat=r.max_lat,
            min_lng=r.min_lng,
            max_lng=r.max_lng,
        )
        for r in rows
    ]


def _normalize_color(color: str | None) -> str | None:
    if color is None:
        return None
    color = color.strip()[:MAX_COLOR]
    return color or None


def _normalize_cat_name(name: str | None) -> str | None:
    if name is None:
        return None
    name = name.strip()[:MAX_CAT_NAME]
    return name or None


def _normalize_contact(contact: str | None) -> str | None:
    if contact is None:
        return None
    contact = contact.strip()[:MAX_CONTACT]
    return contact or None


@router.post("", response_model=CreateSightingResult, status_code=201)
@limiter.limit(settings.rate_limit_create)
async def create_sighting(
    request: Request,
    background_tasks: BackgroundTasks,
    image: UploadFile | None = File(None),
    images: list[UploadFile] = File(default=[]),
    description: str = Form(""),
    lat: float | None = Form(None),
    lng: float | None = Form(None),
    color: str | None = Form(None),
    is_ear_tipped: bool | None = Form(None),
    is_stray: bool | None = Form(None),
    kind: str = Form("sighting"),
    cat_name: str | None = Form(None),
    contact: str | None = Form(None),
    contact_public: bool = Form(False),
    seen_at: str | None = Form(None),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Create a sighting (one or more photos). Coordinates come from the form,
    or EXIF as a fallback (taken from the first photo that has GPS data)."""
    post_kind = _normalize_kind(kind)
    seen = _parse_seen_at(seen_at)
    files = [f for f in images if f is not None and f.filename] or (
        [image] if image is not None else []
    )
    if not files:
        raise HTTPException(status_code=400, detail="No image provided.")
    if len(files) > MAX_PHOTOS_PER_SIGHTING:
        raise HTTPException(
            status_code=400,
            detail=f"Too many photos (max {MAX_PHOTOS_PER_SIGHTING}).",
        )

    raw_list: list[bytes] = []
    for f in files:
        raw = await f.read()
        if len(raw) == 0:
            raise HTTPException(status_code=400, detail="Empty upload.")
        if len(raw) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Image exceeds {settings.max_upload_mb} MB limit.",
            )
        raw_list.append(raw)

    # Prefer client-supplied coordinates; fall back to EXIF GPS from any photo.
    if lat is None or lng is None:
        gps = None
        for raw in raw_list:
            gps = extract_gps(raw)
            if gps is not None:
                break
        if gps is None:
            raise HTTPException(
                status_code=400,
                detail="No location provided and none found in the photo.",
            )
        lat, lng = gps

    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(status_code=400, detail="Coordinates out of range.")

    processed: list[tuple[bytes, bytes, str]] = []
    for raw in raw_list:
        try:
            processed.append(
                await run_in_threadpool(
                    process_upload,
                    raw,
                    settings.image_max_edge,
                    settings.thumbnail_max_edge,
                    settings.max_image_pixels,
                )
            )
        except InvalidImageError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if (
        settings.cat_detection_enabled
        and settings.cat_detection_strict
        and get_detection_status() == "unavailable"
    ):
        raise HTTPException(
            status_code=503,
            detail="Cat detection is temporarily unavailable. Please try again later.",
        )

    results = await run_in_threadpool(
        lambda: [detect_cat(main_bytes) for main_bytes, _, _ in processed]
    )
    valid_results = [r for r in results if r is not None]
    best_score = max((r.cat_score for r in valid_results), default=None)
    pending = False
    if settings.cat_detection_enabled and settings.cat_detection_strict:
        # No valid score (every photo failed inference) is treated the same as a
        # low score: fail safe into review rather than silently publishing.
        if best_score is None or best_score < settings.cat_detection_threshold:
            pending = True

    primary_main, primary_thumb, primary_mime = processed[0]
    sighting = Sighting(
        lat=lat,
        lng=lng,
        description=(description or "").strip()[:MAX_DESCRIPTION],
        photo=primary_main,
        thumbnail=primary_thumb,
        photo_mime=primary_mime,
        creator_token=ident.device_token,
        cat_confidence=best_score,
        color=_normalize_color(color),
        is_ear_tipped=is_ear_tipped,
        is_stray=is_stray,
        kind=post_kind,
        cat_name=_normalize_cat_name(cat_name) if post_kind in CONTACT_KINDS else None,
        contact=_normalize_contact(contact) if post_kind in CONTACT_KINDS else None,
        contact_public=bool(contact_public) if post_kind in CONTACT_KINDS else False,
        status="pending" if pending else "active",
        seen_at=seen,
    )
    if seen is not None:
        # An older sighting starts out as old as it is (drives "stale").
        sighting.last_seen_at = seen
    for position, (main_bytes, thumb_bytes, mime) in enumerate(processed[1:], start=1):
        sighting.photos.append(
            Photo(photo=main_bytes, thumbnail=thumb_bytes, photo_mime=mime, position=position)
        )

    db.add(sighting)
    db.commit()
    db.refresh(sighting)
    # Describe the photos for missing-cat matching first: the alerts below use it.
    background_tasks.add_task(index_post, sighting.id)
    background_tasks.add_task(place_post, sighting.id)
    background_tasks.add_task(
        notify_sighting_created,
        sighting_id=sighting.id,
        lat=sighting.lat,
        lng=sighting.lng,
        description=sighting.description,
        cat_confidence=sighting.cat_confidence,
        photo_count=1 + len(sighting.photos),
        pending=pending,
    )
    if not pending:
        from ..user_notifications import notify_nearby_sighting

        background_tasks.add_task(
            notify_nearby_sighting,
            sighting_id=sighting.id,
            # Area alerts go by the public spot, like everything else people can see.
            lat=sighting.public_lat,
            lng=sighting.public_lng,
            description=sighting.description,
            kind=post_kind,
            exclude_tokens=ident.tokens,
        )
    result = _detail(sighting, tokens=ident.tokens)
    result["pending"] = pending
    return result


# NOTE: these literal paths must precede "/{sighting_id}" so the path param
# doesn't capture "recent" / "mine".
@router.get("/recent", response_model=list[SightingDetail])
def recent_sightings(
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    sort: str = Query("recent", pattern="^(recent|confirmed)$"),
    kind: str | None = None,
    q: str | None = None,
    status: str = Query("active", pattern="^(active|found)$"),
    exclude_outcome: str | None = Query(None, pattern="^(returned_home|found_by_others|deceased)$"),
    near_lat: float | None = None,
    near_lng: float | None = None,
    radius_km: float | None = Query(None, ge=0.1, le=500),
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> list[dict]:
    """Browse sightings as a feed — newest first, or most-confirmed."""
    if kind is not None and kind not in ALLOWED_KINDS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid kind (expected one of: {', '.join(sorted(ALLOWED_KINDS))}).",
        )
    if (near_lat is None) ^ (near_lng is None):
        raise HTTPException(status_code=400, detail="Provide both near_lat and near_lng.")
    if radius_km is not None and (near_lat is None or near_lng is None):
        raise HTTPException(status_code=400, detail="radius_km requires near_lat and near_lng.")

    order = (
        (Sighting.confirmations_count.desc(), Sighting.created_at.desc())
        if sort == "confirmed"
        else (Sighting.created_at.desc(),)
    )
    conditions = [Sighting.status == status]
    if exclude_outcome:
        # Legacy rows have no outcome (NULL); keep them.
        conditions.append(
            or_(Sighting.found_outcome.is_(None), Sighting.found_outcome != exclude_outcome)
        )
    if kind is not None:
        conditions.append(Sighting.kind == kind)
    if q:
        needle = f"%{q.strip()[:100]}%"
        conditions.append(
            or_(
                Sighting.description.ilike(needle),
                Sighting.cat_name.ilike(needle),
            )
        )
    if near_lat is not None and near_lng is not None and radius_km:
        deg = radius_km / 111.0
        conditions.extend([
            Sighting.public_lat >= near_lat - deg,
            Sighting.public_lat <= near_lat + deg,
            Sighting.public_lng >= near_lng - deg,
            Sighting.public_lng <= near_lng + deg,
        ])

    stmt = (
        select(Sighting)
        .where(*conditions)
        .options(selectinload(Sighting.photos))
        .order_by(*order)
        .offset(offset)
        .limit(limit)
    )
    rows = list(db.execute(stmt).scalars().all())

    if near_lat is not None and near_lng is not None and radius_km:
        from ..user_notifications import _haversine_km

        rows = [
            s
            for s in rows
            if _haversine_km(near_lat, near_lng, s.public_lat, s.public_lng) <= radius_km
        ]

    return [_detail(s) for s in rows]


EXPORT_CSV_FIELDS = [
    "id", "lat", "lng", "description", "kind", "color", "is_ear_tipped", "is_stray",
    "confirmations_count", "created_at", "seen_at", "last_seen_at",
]


def _csv_safe(value):
    """Neutralise spreadsheet formula injection in user-supplied text."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


@router.get("/export")
@limiter.limit(settings.rate_limit_export)
def export_sightings(
    request: Request,
    min_lat: float,
    max_lat: float,
    min_lng: float,
    max_lng: float,
    format: str = Query("geojson", pattern="^(geojson|csv)$"),
    since: datetime | None = None,
    until: datetime | None = None,
    color: str | None = None,
    is_ear_tipped: bool | None = None,
    is_stray: bool | None = None,
    min_confidence: float | None = None,
    kind: str | None = None,
    db: Session = Depends(get_db),
):
    """Download public sightings in a bounding box as GeoJSON or CSV.

    Only public fields are exported (no contact details or identity), capped at
    ``max_export_rows`` newest sightings.
    """
    import csv
    import io

    if min_lat > max_lat:
        raise HTTPException(status_code=400, detail="Invalid bounding box.")
    if kind is not None and kind not in ALLOWED_KINDS:
        raise HTTPException(status_code=400, detail="Invalid kind.")
    conditions = _bbox_filter_conditions(
        min_lat, max_lat, min_lng, max_lng,
        since, until, color, is_ear_tipped, is_stray, min_confidence, kind,
    )
    rows = db.execute(
        select(Sighting)
        .where(*conditions)
        .order_by(Sighting.created_at.desc())
        .limit(settings.max_export_rows)
    ).scalars().all()

    def props(s: Sighting) -> dict:
        return {
            "id": s.id,
            "lat": s.public_lat,
            "lng": s.public_lng,
            "description": s.description,
            "kind": s.kind,
            "color": s.color,
            "is_ear_tipped": s.is_ear_tipped,
            "is_stray": s.is_stray,
            "confirmations_count": s.confirmations_count,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "seen_at": s.seen_at.isoformat() if s.seen_at else None,
            "last_seen_at": _last_seen(s).isoformat() if _last_seen(s) else None,
        }

    if format == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=EXPORT_CSV_FIELDS)
        writer.writeheader()
        for s in rows:
            writer.writerow({k: _csv_safe(v) for k, v in props(s).items()})
        return Response(
            buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="catmap-sightings.csv"'},
        )

    features = []
    for s in rows:
        p = props(s)
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [p.pop("lng"), p.pop("lat")]},
                "properties": p,
            }
        )
    return JSONResponse(
        {"type": "FeatureCollection", "features": features},
        media_type="application/geo+json",
        headers={"Content-Disposition": 'attachment; filename="catmap-sightings.geojson"'},
    )


@router.get("/mine", response_model=list[SightingDetail])
def my_sightings(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    ident: Identity = Depends(identity),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Sightings owned by the calling identity (all statuses), newest first."""
    stmt = (
        select(Sighting)
        .where(
            Sighting.creator_token.in_(ident.tokens),
            Sighting.status.in_(MINE_STATUSES),
        )
        .options(selectinload(Sighting.photos))
        .order_by(Sighting.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return [
        _detail(
            s,
            tokens=ident.tokens,
            watching=_is_watching(db, ident.tokens, "sighting", s.id),
            hearted=_is_hearted(db, ident.tokens, ident.user_id, "sighting", s.id),
        )
        for s in db.execute(stmt).scalars().all()
    ]


# ~300 m in degrees (approximate; sufficient for "same cat?" suggestions).
SIMILAR_RADIUS_DEG = 0.003


@router.get("/{sighting_id}/similar", response_model=list[SightingDot])
def similar_sightings(
    sighting_id: str,
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> list[SightingDot]:
    """Nearby active sightings that might be the same cat (creator linking aid)."""
    sighting = db.get(Sighting, sighting_id)
    if sighting is None or sighting.status != "active":
        raise HTTPException(status_code=404, detail="Sighting not found.")

    conditions = [
        Sighting.status == "active",
        Sighting.id != sighting_id,
        Sighting.public_lat >= sighting.public_lat - SIMILAR_RADIUS_DEG,
        Sighting.public_lat <= sighting.public_lat + SIMILAR_RADIUS_DEG,
        Sighting.public_lng >= sighting.public_lng - SIMILAR_RADIUS_DEG,
        Sighting.public_lng <= sighting.public_lng + SIMILAR_RADIUS_DEG,
    ]
    if sighting.color:
        conditions.append(Sighting.color == sighting.color)

    stmt = (
        select(
            Sighting.id,
            Sighting.public_lat.label("lat"),
            Sighting.public_lng.label("lng"),
            Sighting.confirmations_count,
            Sighting.description,
            Sighting.created_at,
            Sighting.seen_at,
            Sighting.last_seen_at,
            Sighting.kind,
            Sighting.hearts_count,
        )
        .where(*conditions)
        .order_by(Sighting.created_at.desc())
        .limit(20)
    )
    rows = db.execute(stmt).all()
    return [
        SightingDot(
            id=r.id,
            lat=r.lat,
            lng=r.lng,
            confirmations_count=r.confirmations_count,
            description=r.description,
            created_at=r.created_at,
            seen_at=r.seen_at,
            thumbnail_url=_thumb_url(r.id),
            stale=_is_stale(r.last_seen_at or r.created_at),
            kind=r.kind,
            hearts_count=int(r.hearts_count or 0),
        )
        for r in rows
    ]


NEARBY_SINCE_LIMIT = 30


@router.get("/{sighting_id}/nearby-since", response_model=list[NearbyDot])
def nearby_since_missing(
    sighting_id: str,
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> list[NearbyDot]:
    """Sightings near a missing report since the cat went missing, newest first.

    Same rules as the owner alerts, so the list is everything those alerts
    covered plus whatever was already posted before the report: every sighting
    within MISSING_MATCH_RADIUS_KM, and look-alikes up to
    MISSING_LOOKALIKE_RADIUS_KM.
    """
    from ..user_notifications import (
        MISSING_LOOKALIKE_RADIUS_KM,
        MISSING_MATCH_RADIUS_KM,
        _haversine_km,
    )

    missing = db.get(Sighting, sighting_id)
    if missing is None or missing.kind != "missing" or missing.status not in ("active", "found"):
        raise HTTPException(status_code=404, detail="Sighting not found.")

    dlat = MISSING_LOOKALIKE_RADIUS_KM / 111.0
    dlng = dlat / max(math.cos(math.radians(missing.lat)), 0.01)
    rows = db.execute(
        select(
            Sighting.id,
            Sighting.lat,
            Sighting.lng,
            Sighting.confirmations_count,
            Sighting.description,
            Sighting.created_at,
            Sighting.seen_at,
            Sighting.last_seen_at,
            Sighting.kind,
            Sighting.hearts_count,
            Sighting.public_lat.label("plat"),
            Sighting.public_lng.label("plng"),
        )
        .where(
            Sighting.kind.in_(("sighting", "found")),
            Sighting.status == "active",
            func.coalesce(Sighting.seen_at, Sighting.created_at)
            >= _effective_seen(missing),
            Sighting.lat.between(missing.lat - dlat, missing.lat + dlat),
            Sighting.lng.between(missing.lng - dlng, missing.lng + dlng),
        )
        .order_by(func.coalesce(Sighting.seen_at, Sighting.created_at).desc())
    ).all()

    from ..cat_match import MATCH_STRONG
    from ..matching import scores_for

    dist_of = {r.id: _haversine_km(missing.lat, missing.lng, r.lat, r.lng) for r in rows}
    near = [r for r in rows if dist_of[r.id] <= MISSING_MATCH_RADIUS_KM][:NEARBY_SINCE_LIMIT]
    far = [
        r for r in rows if MISSING_MATCH_RADIUS_KM < dist_of[r.id] <= MISSING_LOOKALIKE_RADIUS_KM
    ][:NEARBY_SINCE_LIMIT]
    scores = scores_for(db, missing, [r.id for r in near + far])
    db.commit()  # keep embeddings computed on the way

    def _alike(r) -> bool:
        score = scores.get(r.id)
        return score is not None and score >= MATCH_STRONG

    # A found cat (safe with someone) is worth a look anywhere in range.
    keep = {r.id for r in near} | {r.id for r in far if _alike(r) or r.kind == "found"}
    out: list[NearbyDot] = []
    for r in rows:  # still newest first
        if r.id not in keep:
            continue
        score = scores.get(r.id)
        # Matching uses the real spots; what we show uses the public ones, so the
        # distance can't be used to work out where the cat really is.
        dist = _haversine_km(missing.public_lat, missing.public_lng, r.plat, r.plng)
        out.append(
            NearbyDot(
                id=r.id,
                lat=r.plat,
                lng=r.plng,
                confirmations_count=r.confirmations_count,
                description=r.description,
                created_at=r.created_at,
                seen_at=r.seen_at,
                thumbnail_url=_thumb_url(r.id),
                stale=_is_stale(r.last_seen_at or r.created_at),
                kind=r.kind,
                hearts_count=int(r.hearts_count or 0),
                distance_km=round(dist, 1),
                similarity=score,
                looks_alike=score is not None and score >= MATCH_STRONG,
            )
        )
    return out


MISSING_MATCH_LIMIT = 5


@router.get("/{sighting_id}/missing-matches", response_model=list[MissingMatch])
def missing_matches(
    sighting_id: str,
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> list[MissingMatch]:
    """Open missing-cat reports nearby that this sighting's photo looks like.

    Helps the person who spotted a cat: "could this be Luna, missing 2 km
    away?". Only reports of cats that went missing before this sighting, and
    only photo matches (empty without the matching model).
    """
    from ..cat_match import MATCH_POSSIBLE, MATCH_STRONG
    from ..matching import scores_for
    from ..user_notifications import (
        MISSING_LOOKALIKE_RADIUS_KM,
        MISSING_MATCH_WINDOW,
        _haversine_km,
    )

    spotted = db.get(Sighting, sighting_id)
    if spotted is None or spotted.kind not in ("sighting", "found") or spotted.status != "active":
        raise HTTPException(status_code=404, detail="Sighting not found.")

    seen = _aware(_effective_seen(spotted))
    dlat = MISSING_LOOKALIKE_RADIUS_KM / 111.0
    dlng = dlat / max(math.cos(math.radians(spotted.lat)), 0.01)
    rows = db.execute(
        select(
            Sighting.id,
            Sighting.lat,
            Sighting.lng,
            Sighting.public_lat.label("plat"),
            Sighting.public_lng.label("plng"),
            Sighting.cat_name,
            Sighting.created_at,
            Sighting.seen_at,
        ).where(
            Sighting.kind == "missing",
            Sighting.status == "active",
            Sighting.created_at >= datetime.now(UTC) - MISSING_MATCH_WINDOW,
            Sighting.lat.between(spotted.lat - dlat, spotted.lat + dlat),
            Sighting.lng.between(spotted.lng - dlng, spotted.lng + dlng),
        )
    ).all()
    near = []
    for r in rows:
        dist = _haversine_km(spotted.lat, spotted.lng, r.lat, r.lng)
        missing_since = _aware(r.seen_at or r.created_at)
        # Seen (well) before the cat went missing: can't be it.
        if dist <= MISSING_LOOKALIKE_RADIUS_KM and missing_since <= seen + timedelta(days=1):
            near.append((r, dist))
    near.sort(key=lambda x: x[1])
    scores = scores_for(db, spotted, [r.id for r, _ in near[:20]])
    db.commit()

    out = [
        MissingMatch(
            id=r.id,
            cat_name=r.cat_name,
            thumbnail_url=_thumb_url(r.id),
            # Shown distance between the public spots (matching above used the real ones).
            distance_km=round(
                _haversine_km(spotted.public_lat, spotted.public_lng, r.plat, r.plng), 1
            ),
            similarity=score,
            looks_alike=score >= MATCH_STRONG,
            created_at=r.created_at,
            seen_at=r.seen_at,
        )
        for r, dist in near
        if (score := scores.get(r.id)) is not None and score >= MATCH_POSSIBLE
    ]
    out.sort(key=lambda m: -m.similarity)
    return out[:MISSING_MATCH_LIMIT]


@router.get("/{sighting_id}", response_model=SightingDetail)
def get_sighting(
    sighting_id: str,
    ident: Identity | None = Depends(optional_identity),
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> dict:
    tokens = ident.tokens if ident else None
    user_id = ident.user_id if ident else None
    sighting = _get_viewable_sighting(db, sighting_id, tokens)
    return _detail(
        sighting,
        tokens=tokens,
        watching=_is_watching(db, tokens, "sighting", sighting.id),
        hearted=_is_hearted(db, tokens, user_id, "sighting", sighting.id),
    )


@router.get("/{sighting_id}/photo")
def get_photo(
    sighting_id: str,
    ident: Identity | None = Depends(optional_identity),
    db: Session = Depends(get_db),
) -> Response:
    tokens = ident.tokens if ident else None
    sighting = _get_viewable_sighting(db, sighting_id, tokens)
    return Response(
        content=sighting.photo,
        media_type=sighting.photo_mime,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.get("/{sighting_id}/thumbnail")
def get_thumbnail(
    sighting_id: str,
    ident: Identity | None = Depends(optional_identity),
    db: Session = Depends(get_db),
) -> Response:
    tokens = ident.tokens if ident else None
    sighting = _get_viewable_sighting(db, sighting_id, tokens)
    return Response(
        content=sighting.thumbnail,
        media_type=sighting.photo_mime,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


def _get_extra_photo(db: Session, sighting_id: str, photo_id: str) -> Photo:
    _get_viewable_sighting(db, sighting_id)
    photo = db.get(Photo, photo_id)
    if photo is None or photo.sighting_id != sighting_id:
        raise HTTPException(status_code=404, detail="Photo not found.")
    return photo


@router.get("/{sighting_id}/photos/{photo_id}")
def get_extra_photo(sighting_id: str, photo_id: str, db: Session = Depends(get_db)) -> Response:
    photo = _get_extra_photo(db, sighting_id, photo_id)
    return Response(
        content=photo.photo,
        media_type=photo.photo_mime,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.get("/{sighting_id}/photos/{photo_id}/thumbnail")
def get_extra_thumbnail(
    sighting_id: str, photo_id: str, db: Session = Depends(get_db)
) -> Response:
    photo = _get_extra_photo(db, sighting_id, photo_id)
    return Response(
        content=photo.thumbnail,
        media_type=photo.photo_mime,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.post("/{sighting_id}/photos", response_model=SightingDetail)
@limiter.limit(settings.rate_limit_add_photo)
async def add_photos(
    request: Request,
    sighting_id: str,
    background_tasks: BackgroundTasks,
    images: list[UploadFile] = File(default=[]),
    image: UploadFile | None = File(None),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Add one or more photos to an existing sighting.

    Community contribution: any device may add to an active sighting (not just
    the creator). The sighting's status is never changed; uploads that don't
    look like a cat are rejected rather than queued for review.
    """
    sighting = db.get(Sighting, sighting_id)
    if sighting is None or sighting.status != "active":
        raise HTTPException(status_code=404, detail="Sighting not found.")

    files = [f for f in images if f is not None and f.filename] or (
        [image] if image is not None else []
    )
    if not files:
        raise HTTPException(status_code=400, detail="No image provided.")

    remaining = MAX_PHOTOS_PER_SIGHTING - (1 + len(sighting.photos))  # 1 = primary photo
    if remaining <= 0:
        raise HTTPException(
            status_code=400,
            detail=f"This sighting already has the maximum {MAX_PHOTOS_PER_SIGHTING} photos.",
        )
    if len(files) > remaining:
        raise HTTPException(
            status_code=400,
            detail=f"Only {remaining} more photo(s) can be added.",
        )

    raw_list: list[bytes] = []
    for f in files:
        raw = await f.read()
        if len(raw) == 0:
            raise HTTPException(status_code=400, detail="Empty upload.")
        if len(raw) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Image exceeds {settings.max_upload_mb} MB limit.",
            )
        raw_list.append(raw)

    processed: list[tuple[bytes, bytes, str]] = []
    for raw in raw_list:
        try:
            processed.append(
                await run_in_threadpool(
                    process_upload,
                    raw,
                    settings.image_max_edge,
                    settings.thumbnail_max_edge,
                    settings.max_image_pixels,
                )
            )
        except InvalidImageError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if settings.cat_detection_enabled and settings.cat_detection_strict:
        if get_detection_status() == "unavailable":
            raise HTTPException(
                status_code=503,
                detail="Cat detection is temporarily unavailable. Please try again later.",
            )
        results = await run_in_threadpool(
            lambda: [detect_cat(main_bytes) for main_bytes, _, _ in processed]
        )
        valid_results = [r for r in results if r is not None]
        if not valid_results:
            raise HTTPException(
                status_code=400,
                detail="That photo doesn't look like a cat.",
            )
        best_animal = max(r.animal_score for r in valid_results)
        if best_animal < settings.cat_detection_animal_threshold:
            raise HTTPException(
                status_code=400,
                detail="That photo doesn't look like a cat.",
            )

    start = max((p.position for p in sighting.photos), default=0) + 1
    for offset, (main_bytes, thumb_bytes, mime) in enumerate(processed):
        sighting.photos.append(
            Photo(
                photo=main_bytes,
                thumbnail=thumb_bytes,
                photo_mime=mime,
                position=start + offset,
                contributor_token=ident.device_token,
            )
        )

    db.commit()
    db.refresh(sighting)
    background_tasks.add_task(index_post, sighting.id)

    if sighting.creator_token and sighting.creator_token not in ident.tokens:
        from ..user_notifications import notify_photo_added

        background_tasks.add_task(
            notify_photo_added,
            sighting_id=sighting.id,
            creator_token=sighting.creator_token,
            contributor_token=ident.device_token,
            photo_count=len(processed),
        )

    return _detail(
        sighting,
        tokens=ident.tokens,
        watching=_is_watching(db, ident.tokens, "sighting", sighting.id),
        hearted=_is_hearted(db, ident.tokens, ident.user_id, "sighting", sighting.id),
    )


@router.delete("/{sighting_id}/photos/{photo_id}", status_code=204)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def delete_extra_photo(
    request: Request,
    sighting_id: str,
    photo_id: str,
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an extra photo — creator or the photo contributor only."""
    sighting = db.get(Sighting, sighting_id)
    if sighting is None:
        raise HTTPException(status_code=404, detail="Sighting not found.")

    photo = db.get(Photo, photo_id)
    if photo is None or photo.sighting_id != sighting_id:
        raise HTTPException(status_code=404, detail="Photo not found.")

    is_creator = sighting.creator_token in ident.tokens
    is_contributor = bool(photo.contributor_token and photo.contributor_token in ident.tokens)
    if not is_creator and not is_contributor:
        raise HTTPException(status_code=403, detail="Not allowed to delete this photo.")

    db.delete(photo)
    db.commit()
    return Response(status_code=204)


@router.post("/{sighting_id}/confirm", response_model=ConfirmResult)
@limiter.limit(settings.rate_limit_confirm)
def confirm_sighting(
    request: Request,
    sighting_id: str,
    background_tasks: BackgroundTasks,
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> ConfirmResult:
    """Confirm a sighting once per device (idempotent)."""
    sighting = db.get(Sighting, sighting_id)
    if sighting is None or sighting.status != "active":
        raise HTTPException(status_code=404, detail="Sighting not found.")

    confirmation = Confirmation(sighting_id=sighting_id, device_token=ident.device_token)
    db.add(confirmation)
    try:
        # Flush to trigger the unique constraint before mutating the counter.
        db.flush()
    except IntegrityError:
        db.rollback()
        # Already confirmed by this device — return the current count unchanged.
        current = db.get(Sighting, sighting_id)
        return ConfirmResult(
            confirmations=current.confirmations_count, already_confirmed=True
        )

    sighting.confirmations_count += 1
    sighting.last_seen_at = datetime.now(UTC)  # a fresh confirmation = recently seen
    creator = sighting.creator_token
    db.commit()
    if creator and creator not in ident.tokens:
        from ..user_notifications import notify_sighting_confirmed

        background_tasks.add_task(
            notify_sighting_confirmed,
            sighting_id=sighting_id,
            creator_token=creator,
        )
    return ConfirmResult(
        confirmations=sighting.confirmations_count, already_confirmed=False
    )


@router.post("/{sighting_id}/report", response_model=ReportResult)
@limiter.limit(settings.rate_limit_report)
def report_sighting(
    request: Request,
    sighting_id: str,
    background_tasks: BackgroundTasks,
    reason: str = Form(""),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> ReportResult:
    """Report a sighting once per device; auto-hide once enough reports accrue."""
    sighting = db.get(Sighting, sighting_id)
    if sighting is None or sighting.status != "active":
        raise HTTPException(status_code=404, detail="Sighting not found.")

    reason = (reason or "").strip()
    if reason and reason not in ALLOWED_REPORT_REASONS:
        raise HTTPException(status_code=400, detail="Invalid report reason.")

    report = Report(
        sighting_id=sighting_id,
        device_token=ident.device_token,
        reason=reason[:280],
    )
    db.add(report)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return ReportResult(reported=False, hidden=sighting.status == "hidden")

    sighting.reports_count += 1
    auto_hidden = False
    if sighting.reports_count >= settings.auto_hide_threshold:
        sighting.status = "hidden"
        auto_hidden = True
    db.commit()

    background_tasks.add_task(
        notify_sighting_reported,
        sighting_id=sighting_id,
        reason=reason,
        reports_count=sighting.reports_count,
        hidden=auto_hidden,
    )
    if auto_hidden and sighting.creator_token:
        from ..user_notifications import notify_sighting_moderated

        background_tasks.add_task(
            notify_sighting_moderated,
            sighting_id=sighting_id,
            creator_token=sighting.creator_token,
            approved=False,
        )

    return ReportResult(reported=True, hidden=sighting.status == "hidden")


def _get_own_sighting(db: Session, sighting_id: str, ident: Identity) -> Sighting:
    """Fetch a sighting the calling identity owns, or raise 404/403."""
    sighting = db.get(Sighting, sighting_id)
    if sighting is None:
        raise HTTPException(status_code=404, detail="Sighting not found.")
    if sighting.creator_token not in ident.tokens:
        raise HTTPException(status_code=403, detail="Not your sighting.")
    return sighting


@router.patch("/{sighting_id}", response_model=SightingDetail)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def update_sighting(
    request: Request,
    sighting_id: str,
    description: str | None = Form(None),
    color: str | None = Form(None),
    is_ear_tipped: bool | None = Form(None),
    is_stray: bool | None = Form(None),
    lat: float | None = Form(None),
    lng: float | None = Form(None),
    cat_name: str | None = Form(None),
    contact: str | None = Form(None),
    contact_public: bool | None = Form(None),
    seen_at: str | None = Form(None),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Edit a sighting's description/attributes/location — creator-only."""
    sighting = _get_own_sighting(db, sighting_id, ident)
    if sighting.status != "active":
        raise HTTPException(status_code=404, detail="Sighting not found.")

    if description is not None:
        sighting.description = description.strip()[:MAX_DESCRIPTION]
    if color is not None:
        sighting.color = _normalize_color(color)
    if is_ear_tipped is not None:
        sighting.is_ear_tipped = is_ear_tipped
    if is_stray is not None:
        sighting.is_stray = is_stray
    if lat is not None or lng is not None:
        if lat is None or lng is None:
            raise HTTPException(status_code=400, detail="Provide both lat and lng.")
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise HTTPException(status_code=400, detail="Coordinates out of range.")
        sighting.lat = lat
        sighting.lng = lng
        # Its town may have changed: the daily place job looks it up again.
        sighting.place_name = sighting.place_country = sighting.place_slug = None
        sighting.place_checked_at = None
    if seen_at is not None:
        new_seen = _parse_seen_at(seen_at)
        if new_seen is not None and new_seen >= _aware(sighting.created_at):
            # Not before it was posted: that's the default, stored as NULL.
            new_seen = None
        sighting.seen_at = new_seen
        if sighting.confirmations_count == 0:
            sighting.last_seen_at = new_seen or sighting.created_at
    if sighting.kind in CONTACT_KINDS:
        if cat_name is not None:
            sighting.cat_name = _normalize_cat_name(cat_name)
        if contact is not None:
            sighting.contact = _normalize_contact(contact)
        if contact_public is not None:
            sighting.contact_public = bool(contact_public)

    db.commit()
    db.refresh(sighting)
    return _detail(
        sighting,
        tokens=ident.tokens,
        watching=_is_watching(db, ident.tokens, "sighting", sighting.id),
        hearted=_is_hearted(db, ident.tokens, ident.user_id, "sighting", sighting.id),
    )


@router.post("/{sighting_id}/gone", response_model=SightingDetail)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def mark_gone(
    request: Request,
    sighting_id: str,
    background_tasks: BackgroundTasks,
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Mark your own sighting as 'gone' — the cat has moved on (off the map)."""
    sighting = _get_own_sighting(db, sighting_id, ident)
    sighting.status = "gone"
    db.commit()
    db.refresh(sighting)

    from ..user_notifications import notify_sighting_status_changed

    background_tasks.add_task(
        notify_sighting_status_changed,
        sighting_id=sighting.id,
        actor_token=ident.device_token,
        status="gone",
    )
    return _detail(sighting, tokens=ident.tokens)


@router.post("/{sighting_id}/relist", response_model=SightingDetail)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def relist_sighting(
    request: Request,
    sighting_id: str,
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Put your own 'gone' or 'found' post back on the map (undo a mistake, or
    the cat is missing / back again). Moderation-hidden posts can't be relisted."""
    sighting = _get_own_sighting(db, sighting_id, ident)
    if sighting.status not in ("gone", "found"):
        raise HTTPException(status_code=400, detail="Only gone or found posts can be relisted.")
    sighting.status = "active"
    sighting.found_outcome = None
    sighting.found_story = None
    sighting.resolved_at = None
    sighting.last_seen_at = datetime.now(UTC)
    db.commit()
    db.refresh(sighting)
    return _detail(sighting, tokens=ident.tokens)


@router.post("/{sighting_id}/found", response_model=SightingDetail)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def mark_found(
    request: Request,
    sighting_id: str,
    background_tasks: BackgroundTasks,
    outcome: str = Form("returned_home"),
    story: str | None = Form(None),
    story_public: bool = Form(False),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Resolve your own missing-cat or found-cat post (off the map, still in /mine)."""
    sighting = _get_own_sighting(db, sighting_id, ident)
    if sighting.kind not in CONTACT_KINDS:
        raise HTTPException(
            status_code=400,
            detail="Only missing-cat posts can be marked as found.",
        )
    if sighting.kind == "found" and outcome == "returned_home":
        outcome = "owner_found"  # older clients send the missing-cat default
    allowed = FINDER_OUTCOMES if sighting.kind == "found" else FOUND_OUTCOMES
    if outcome not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid outcome (expected one of: {', '.join(sorted(allowed))}).",
        )
    if sighting.status not in ("active", "pending"):
        raise HTTPException(status_code=404, detail="Sighting not found.")
    sighting.status = "found"
    sighting.found_outcome = outcome
    sighting.found_story = (story or "").strip()[:500] or None
    # Only happy endings are featured, and only when the owner says so.
    sighting.story_public = bool(story_public) and outcome != "deceased"
    sighting.resolved_at = datetime.now(UTC)
    db.commit()
    db.refresh(sighting)

    from ..user_notifications import notify_sighting_status_changed

    background_tasks.add_task(
        notify_sighting_status_changed,
        sighting_id=sighting.id,
        actor_token=ident.device_token,
        status="found",
    )
    return _detail(sighting, tokens=ident.tokens)


@router.post("/{sighting_id}/message", response_model=PrivateMessageResult)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def private_message(
    request: Request,
    sighting_id: str,
    background_tasks: BackgroundTasks,
    text: str = Form(...),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> PrivateMessageResult:
    """Send a private tip to the missing-cat owner (not shown publicly on the map)."""
    sighting = _get_viewable_sighting(db, sighting_id, ident.tokens)
    if sighting.kind not in CONTACT_KINDS:
        raise HTTPException(
            status_code=400, detail="Private tips are only for missing-cat posts."
        )
    if sighting.status not in ("active", "found"):
        raise HTTPException(status_code=404, detail="Sighting not found.")
    if sighting.creator_token in ident.tokens:
        raise HTTPException(status_code=400, detail="Cannot message yourself.")

    body = (text or "").strip()[:500]
    if not body:
        raise HTTPException(status_code=400, detail="Message required.")

    from ..user_notifications import notify_private_tip

    background_tasks.add_task(
        notify_private_tip,
        sighting_id=sighting.id,
        creator_token=sighting.creator_token,
        author_token=ident.device_token,
        message=body,
    )
    return PrivateMessageResult(sent=True)


@router.delete("/{sighting_id}", status_code=204)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def delete_sighting(
    request: Request,
    sighting_id: str,
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a sighting — only the device that created it may do so."""
    sighting = _get_own_sighting(db, sighting_id, ident)
    db.delete(sighting)  # cascades to confirmations and reports
    db.commit()
    return Response(status_code=204)
