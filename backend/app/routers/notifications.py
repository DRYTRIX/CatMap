"""User notification inbox and push subscription management."""

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import no_cache
from ..identity import Identity, identity, writable_identity
from ..models import Notification, PushSubscription, User
from ..notification_text import normalize_language, request_language
from ..ratelimit import limiter
from ..schemas import (
    MessageOut,
    NotificationOut,
    PushAlertPrefs,
    PushSubscribeResult,
    UnreadCountResult,
)
from ..user_notifications import mark_notifications_read, unread_count

router = APIRouter(tags=["notifications"])
settings = get_settings()

ALLOWED_PLATFORMS = {"webpush", "fcm"}


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    ident: Identity = Depends(identity),
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> list[NotificationOut]:
    stmt = (
        select(Notification)
        .where(Notification.recipient_token.in_(ident.tokens))
        .order_by(Notification.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = db.execute(stmt).scalars().all()
    return [
        NotificationOut(
            id=n.id,
            type=n.type,
            sighting_id=n.sighting_id,
            comment_id=n.comment_id,
            payload_json=n.payload_json,
            created_at=n.created_at,
            read_at=n.read_at,
        )
        for n in rows
    ]


@router.get("/notifications/unread-count", response_model=UnreadCountResult)
def get_unread_count(
    ident: Identity = Depends(identity),
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> UnreadCountResult:
    return UnreadCountResult(count=unread_count(db, ident.tokens))


@router.post("/notifications/read")
def read_notifications(
    ids: str = Form(""),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    id_list = [s.strip() for s in ids.split(",") if s.strip()] if ids.strip() else None
    marked = mark_notifications_read(db, ident.tokens, id_list)
    return {"marked": marked}


@router.delete("/notifications/{notification_id}")
def delete_notification(
    notification_id: str,
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Delete one notification from the caller's inbox."""
    row = db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_token.in_(ident.tokens),
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}


@router.get("/push/vapid-public-key")
def vapid_public_key() -> dict:
    key = settings.vapid_public_key
    if not key:
        raise HTTPException(status_code=404, detail="Web push not configured.")
    return {"public_key": key}


@router.get("/push/alerts", response_model=PushAlertPrefs)
def get_alert_prefs(
    ident: Identity = Depends(identity),
    db: Session = Depends(get_db),
    _: None = Depends(no_cache),
) -> PushAlertPrefs:
    """Return nearby-alert prefs from any subscription for this identity."""
    rows = db.execute(
        select(PushSubscription)
        .where(PushSubscription.device_token.in_(ident.tokens))
        .order_by(PushSubscription.created_at.desc())
    ).scalars().all()
    if not rows:
        return PushAlertPrefs(has_subscription=False)
    chosen = next((r for r in rows if r.alert_lat is not None), rows[0])
    return PushAlertPrefs(
        has_subscription=True,
        alert_lat=chosen.alert_lat,
        alert_lng=chosen.alert_lng,
        alert_radius_km=chosen.alert_radius_km,
    )


@router.post("/push/subscribe", response_model=PushSubscribeResult)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def subscribe_push(
    request: Request,
    platform: str = Form(...),
    subscription: str = Form(...),
    alert_lat: float | None = Form(None),
    alert_lng: float | None = Form(None),
    alert_radius_km: float | None = Form(None),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> PushSubscribeResult:
    plat = platform.strip().lower()
    if plat not in ALLOWED_PLATFORMS:
        raise HTTPException(status_code=400, detail="Invalid platform.")

    sub_text = subscription.strip()
    if not sub_text:
        raise HTTPException(status_code=400, detail="Subscription required.")

    if (alert_lat is None) ^ (alert_lng is None):
        raise HTTPException(status_code=400, detail="Provide both alert_lat and alert_lng.")
    if alert_radius_km is not None and alert_radius_km <= 0:
        raise HTTPException(status_code=400, detail="alert_radius_km must be > 0.")

    existing = db.execute(
        select(PushSubscription).where(
            PushSubscription.device_token == ident.device_token,
            PushSubscription.subscription == sub_text,
        )
    ).scalar_one_or_none()

    language = request_language(request.headers)
    if existing:
        existing.platform = plat
        existing.language = language or existing.language
        existing.alert_lat = alert_lat
        existing.alert_lng = alert_lng
        existing.alert_radius_km = alert_radius_km
        db.commit()
        return PushSubscribeResult(subscribed=True, id=existing.id)

    row = PushSubscription(
        device_token=ident.device_token,
        platform=plat,
        subscription=sub_text,
        language=language,
        alert_lat=alert_lat,
        alert_lng=alert_lng,
        alert_radius_km=alert_radius_km,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return PushSubscribeResult(subscribed=True, id=row.id)


@router.delete("/push/subscribe")
def unsubscribe_push(
    subscription: str = Form(...),
    ident: Identity = Depends(writable_identity),
    db: Session = Depends(get_db),
) -> dict:
    sub_text = subscription.strip()
    row = db.execute(
        select(PushSubscription).where(
            PushSubscription.device_token == ident.device_token,
            PushSubscription.subscription == sub_text,
        )
    ).scalar_one_or_none()
    if row:
        db.delete(row)
        db.commit()
    return {"removed": bool(row)}


@router.post("/preferences/language", response_model=MessageOut)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def set_language(
    request: Request,
    language: str = Form(...),
    ident: Identity = Depends(identity),
    db: Session = Depends(get_db),
) -> MessageOut:
    """Remember the app language for push (this device) and email (account).

    The app calls this when the language changes, so alerts arrive in it.
    """
    lang = normalize_language(language)
    if lang is None:
        raise HTTPException(status_code=400, detail="Unsupported language.")
    for sub in db.scalars(
        select(PushSubscription).where(PushSubscription.device_token == ident.device_token)
    ):
        sub.language = lang
    if ident.user is not None:
        user = db.get(User, ident.user.id)
        if user is not None:
            user.language = lang
    db.commit()
    return MessageOut(ok=True)
