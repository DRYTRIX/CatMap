"""In-app user notifications, push, and optional email dispatch."""

from __future__ import annotations

import json
import logging
import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database import SessionLocal
from .email import send_notification_email
from .models import (
    Cat,
    Comment,
    Confirmation,
    Notification,
    PushSubscription,
    Sighting,
    User,
    UserDevice,
    Watch,
)
from .notification_text import email_chrome, render_notification
from .push import submit_push

logger = logging.getLogger(__name__)

EARTH_RADIUS_KM = 6371.0
EMAIL_THROTTLE = timedelta(hours=6)

# A new sighting this close to an active missing report alerts its owner.
MISSING_MATCH_RADIUS_KM = 3.0
# A sighting whose photo looks like the missing cat alerts the owner from
# further away too (cats roam; a look-alike is worth a longer walk).
MISSING_LOOKALIKE_RADIUS_KM = 10.0
# Missing reports older than this no longer trigger owner alerts.
MISSING_MATCH_WINDOW = timedelta(days=90)

_NEARBY_COPY = {
    "missing": ("Missing cat near you", "A cat was reported missing nearby."),
    "sighting": ("Cat sighted near you", "Someone spotted a cat nearby."),
    "found": ("Cat found near you", "Someone found a cat nearby and is looking for its owner."),
}

# Notification type → email preference category.
EMAIL_CATEGORY = {
    "sighting_confirmed": "activity",
    "comment_posted": "activity",
    "photo_added": "activity",
    "private_tip": "activity",
    "watch_confirmed": "following",
    "sighting_found": "following",
    "sighting_gone": "following",
    "cat_sighting": "following",
    "search_help": "activity",
    "missing_nearby": "nearby",
    "missing_match": "activity",
    "sighting_nearby": "nearby",
    "found_nearby": "nearby",
    "sighting_approved": "moderation",
    "sighting_hidden": "moderation",
    "comment_hidden": "moderation",
}


def _session() -> Session:
    return SessionLocal()


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    rlat1, rlng1, rlat2, rlng2 = map(math.radians, (lat1, lng1, lat2, lng2))
    dlat = rlat2 - rlat1
    dlng = rlng2 - rlng1
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _engaged_tokens(
    db: Session,
    *,
    sighting_id: str,
    exclude: str | None = None,
) -> set[str]:
    """Devices that commented on, confirmed, or watch a sighting (excluding one token)."""
    recipients: set[str] = set()
    for token in db.scalars(
        select(Comment.device_token)
        .where(Comment.sighting_id == sighting_id, Comment.status == "visible")
        .distinct()
    ).all():
        if token:
            recipients.add(token)
    for token in db.scalars(
        select(Confirmation.device_token)
        .where(Confirmation.sighting_id == sighting_id)
        .distinct()
    ).all():
        if token:
            recipients.add(token)

    sighting = db.get(Sighting, sighting_id)
    if sighting and sighting.cat_id:
        for token in db.scalars(
            select(Watch.device_token).where(
                Watch.target_type == "cat",
                Watch.target_id == sighting.cat_id,
            )
        ).all():
            if token:
                recipients.add(token)

    for token in db.scalars(
        select(Watch.device_token).where(
            Watch.target_type == "sighting",
            Watch.target_id == sighting_id,
        )
    ).all():
        if token:
            recipients.add(token)

    if exclude:
        recipients.discard(exclude)
    return recipients


def _create_notification(
    db: Session,
    *,
    recipient_token: str,
    ntype: str,
    sighting_id: str | None = None,
    comment_id: str | None = None,
    payload: dict | None = None,
) -> Notification:
    note = Notification(
        recipient_token=recipient_token,
        type=ntype,
        sighting_id=sighting_id,
        comment_id=comment_id,
        payload_json=json.dumps(payload or {}),
    )
    db.add(note)
    db.flush()
    return note


def _localized(
    ntype: str | None, payload: dict | None, language: str | None, title: str, body: str
) -> tuple[str, str]:
    """Title/body in the recipient's language; the stored English otherwise."""
    if ntype:
        rendered = render_notification(ntype, payload, language)
        if rendered is not None:
            return rendered
    return title, body


def _note_payload(db: Session, notification_id: str | None) -> dict | None:
    if not notification_id:
        return None
    note = db.get(Notification, notification_id)
    if note is None:
        return None
    try:
        return json.loads(note.payload_json or "{}")
    except ValueError:
        return None


def _dispatch_push(
    recipient_token: str,
    title: str,
    body: str,
    url: str | None = None,
    *,
    ntype: str | None = None,
    payload: dict | None = None,
) -> None:
    db = _session()
    try:
        subs = db.execute(
            select(PushSubscription).where(PushSubscription.device_token == recipient_token)
        ).scalars().all()
        for sub in subs:
            sub_title, sub_body = _localized(ntype, payload, sub.language, title, body)
            submit_push(sub, title=sub_title, body=sub_body, url=url)
    except Exception:
        logger.exception("push dispatch failed for token prefix=%s", recipient_token[:8])
    finally:
        db.close()


def _user_for_token(db: Session, token: str) -> User | None:
    link = db.execute(
        select(UserDevice).where(UserDevice.device_token == token)
    ).scalar_one_or_none()
    if link is None:
        return None
    return db.get(User, link.user_id)


def _email_allowed(user: User, ntype: str) -> bool:
    if not user.email_enabled or user.email_verified_at is None or not user.email:
        return False
    category = EMAIL_CATEGORY.get(ntype)
    if category == "activity":
        return user.email_activity
    if category == "following":
        return user.email_following
    if category == "nearby":
        return user.email_nearby
    if category == "moderation":
        return user.email_moderation
    return False


def _recently_emailed(
    db: Session,
    *,
    recipient_token: str,
    ntype: str,
    sighting_id: str | None,
) -> bool:
    cutoff = datetime.now(UTC) - EMAIL_THROTTLE
    stmt = select(Notification.id).where(
        Notification.recipient_token == recipient_token,
        Notification.type == ntype,
        Notification.email_sent_at.is_not(None),
        Notification.email_sent_at >= cutoff,
    )
    if sighting_id:
        stmt = stmt.where(Notification.sighting_id == sighting_id)
    return db.execute(stmt.limit(1)).scalar_one_or_none() is not None


def _dispatch_email(
    *,
    recipient_token: str,
    ntype: str,
    title: str,
    body: str,
    url: str | None,
    sighting_id: str | None,
    notification_id: str | None,
    payload: dict | None = None,
) -> None:
    db = _session()
    try:
        user = _user_for_token(db, recipient_token)
        if user is None or not _email_allowed(user, ntype):
            return
        if _recently_emailed(
            db, recipient_token=recipient_token, ntype=ntype, sighting_id=sighting_id
        ):
            return
        category = EMAIL_CATEGORY.get(ntype, "activity")
        if payload is None:
            payload = _note_payload(db, notification_id)
        email_title, email_body = _localized(ntype, payload, user.language, title, body)
        sent = send_notification_email(
            to=user.email,
            name=user.name,
            title=email_title,
            body=email_body,
            url=url,
            unsubscribe_token=user.unsubscribe_token,
            category=category,
            language=user.language,
        )
        if sent and notification_id:
            note = db.get(Notification, notification_id)
            if note is not None:
                note.email_sent_at = datetime.now(UTC)
                db.commit()
    except Exception:
        db.rollback()
        logger.exception("email dispatch failed for token prefix=%s", recipient_token[:8])
    finally:
        db.close()


def _dispatch_channels(
    *,
    recipient_token: str,
    ntype: str,
    title: str,
    body: str,
    url: str | None = None,
    sighting_id: str | None = None,
    notification_id: str | None = None,
) -> None:
    payload = None
    if notification_id:
        db = _session()
        try:
            payload = _note_payload(db, notification_id)
        finally:
            db.close()
    _dispatch_push(recipient_token, title, body, url=url, ntype=ntype, payload=payload)
    _dispatch_email(
        recipient_token=recipient_token,
        ntype=ntype,
        title=title,
        body=body,
        url=url,
        sighting_id=sighting_id,
        notification_id=notification_id,
        payload=payload,
    )


def notify_inbox_and_push(
    *,
    recipient_token: str,
    ntype: str,
    title: str,
    body: str,
    sighting_id: str | None = None,
    comment_id: str | None = None,
    payload: dict | None = None,
    url: str | None = None,
) -> None:
    if not recipient_token:
        return
    note_id: str | None = None
    db = _session()
    try:
        note = _create_notification(
            db,
            recipient_token=recipient_token,
            ntype=ntype,
            sighting_id=sighting_id,
            comment_id=comment_id,
            payload={"title": title, "body": body, **(payload or {})},
        )
        db.commit()
        note_id = note.id
    except Exception:
        db.rollback()
        logger.exception("failed to create notification")
        return
    finally:
        db.close()
    _dispatch_channels(
        recipient_token=recipient_token,
        ntype=ntype,
        title=title,
        body=body,
        url=url,
        sighting_id=sighting_id,
        notification_id=note_id,
    )


def notify_sighting_confirmed(*, sighting_id: str, creator_token: str) -> None:
    notify_inbox_and_push(
        recipient_token=creator_token,
        ntype="sighting_confirmed",
        title="Someone confirmed your sighting",
        body="Your cat sighting was just confirmed on CatMap.",
        sighting_id=sighting_id,
        url=f"/?s={sighting_id}",
    )
    db = _session()
    try:
        sighting = db.get(Sighting, sighting_id)
        watchers: set[str] = set()
        for token in db.scalars(
            select(Watch.device_token).where(
                Watch.target_type == "sighting",
                Watch.target_id == sighting_id,
            )
        ).all():
            if token:
                watchers.add(token)
        if sighting and sighting.cat_id:
            for token in db.scalars(
                select(Watch.device_token).where(
                    Watch.target_type == "cat",
                    Watch.target_id == sighting.cat_id,
                )
            ).all():
                if token:
                    watchers.add(token)
        watchers.discard(creator_token)
        title = "Watched cat confirmed"
        body = "A cat you're watching was just confirmed."
        note_ids: list[tuple[str, str]] = []
        for token in watchers:
            note = _create_notification(
                db,
                recipient_token=token,
                ntype="watch_confirmed",
                sighting_id=sighting_id,
                payload={"title": title, "body": body},
            )
            note_ids.append((token, note.id))
        db.commit()
        for token, note_id in note_ids:
            _dispatch_channels(
                recipient_token=token,
                ntype="watch_confirmed",
                title=title,
                body=body,
                url=f"/?s={sighting_id}",
                sighting_id=sighting_id,
                notification_id=note_id,
            )
    except Exception:
        db.rollback()
        logger.exception("notify watchers on confirm failed")
    finally:
        db.close()


def notify_private_tip(
    *,
    sighting_id: str,
    creator_token: str,
    author_token: str,
    message: str,
) -> None:
    """Private tip to a missing-cat owner (not a public comment)."""
    if not creator_token or creator_token == author_token:
        return
    preview = (message or "").strip()
    if len(preview) > 120:
        preview = preview[:117] + "…"
    notify_inbox_and_push(
        recipient_token=creator_token,
        ntype="private_tip",
        title="Private tip about your missing cat",
        body=preview or "Someone sent you a private tip.",
        sighting_id=sighting_id,
        payload={"message": message},
        url=f"/?s={sighting_id}",
    )


def notify_comment_posted(
    *,
    comment_id: str,
    sighting_id: str,
    author_token: str,
    sighting_creator_token: str,
) -> None:
    db = _session()
    try:
        sighting = db.get(Sighting, sighting_id)
        if sighting is None:
            return

        recipients: set[str] = set()
        if sighting_creator_token and sighting_creator_token != author_token:
            recipients.add(sighting_creator_token)

        prior = db.scalars(
            select(Comment.device_token)
            .where(
                Comment.sighting_id == sighting_id,
                Comment.id != comment_id,
                Comment.status == "visible",
            )
            .distinct()
        ).all()
        for token in prior:
            if token and token != author_token:
                recipients.add(token)

        title = (
            "New tip on a missing cat"
            if sighting.kind == "missing"
            else "New comment on your sighting"
        )
        body = "Someone left a tip — open CatMap to read it."

        note_ids: list[tuple[str, str]] = []
        for token in recipients:
            note = _create_notification(
                db,
                recipient_token=token,
                ntype="comment_posted",
                sighting_id=sighting_id,
                comment_id=comment_id,
                payload={"title": title, "body": body, "kind": sighting.kind},
            )
            note_ids.append((token, note.id))
        db.commit()

        for token, note_id in note_ids:
            _dispatch_channels(
                recipient_token=token,
                ntype="comment_posted",
                title=title,
                body=body,
                url=f"/?s={sighting_id}",
                sighting_id=sighting_id,
                notification_id=note_id,
            )
    except Exception:
        db.rollback()
        logger.exception("notify_comment_posted failed")
    finally:
        db.close()


def notify_sighting_moderated(
    *, sighting_id: str, creator_token: str, approved: bool
) -> None:
    if approved:
        title = "Your sighting was approved"
        body = "It's now live on the map."
        ntype = "sighting_approved"
    else:
        title = "Your sighting was hidden"
        body = "A moderator hid your post. Contact support if this was a mistake."
        ntype = "sighting_hidden"
    notify_inbox_and_push(
        recipient_token=creator_token,
        ntype=ntype,
        title=title,
        body=body,
        sighting_id=sighting_id,
        url=f"/?s={sighting_id}",
    )


def notify_photo_added(
    *,
    sighting_id: str,
    creator_token: str,
    contributor_token: str,
    photo_count: int,
) -> None:
    """Notify the sighting creator when someone else adds photos."""
    if not creator_token or creator_token == contributor_token:
        return
    count = max(1, photo_count)
    body = (
        f"{count} new photo{'s' if count != 1 else ''} were added to your sighting."
    )
    notify_inbox_and_push(
        recipient_token=creator_token,
        ntype="photo_added",
        title="New photo on your sighting",
        body=body,
        sighting_id=sighting_id,
        payload={"photo_count": count},
        url=f"/?s={sighting_id}",
    )


def notify_sighting_status_changed(
    *,
    sighting_id: str,
    actor_token: str,
    status: str,
) -> None:
    """Notify engaged devices when a sighting is marked found or gone."""
    if status == "found":
        title = "Missing cat marked as found"
        body = "Good news — the owner marked this missing cat as found."
        ntype = "sighting_found"
    elif status == "gone":
        title = "Sighting marked as gone"
        body = "The poster marked this cat as no longer there."
        ntype = "sighting_gone"
    else:
        return

    db = _session()
    try:
        recipients = _engaged_tokens(db, sighting_id=sighting_id, exclude=actor_token)
        note_ids: list[tuple[str, str]] = []
        for token in recipients:
            note = _create_notification(
                db,
                recipient_token=token,
                ntype=ntype,
                sighting_id=sighting_id,
                payload={"title": title, "body": body},
            )
            note_ids.append((token, note.id))
        db.commit()
        for token, note_id in note_ids:
            _dispatch_channels(
                recipient_token=token,
                ntype=ntype,
                title=title,
                body=body,
                url=f"/?s={sighting_id}",
                sighting_id=sighting_id,
                notification_id=note_id,
            )
    except Exception:
        db.rollback()
        logger.exception("notify_sighting_status_changed failed")
    finally:
        db.close()


def notify_comment_hidden(*, comment_id: str, author_token: str, sighting_id: str) -> None:
    notify_inbox_and_push(
        recipient_token=author_token,
        ntype="comment_hidden",
        title="Your comment was hidden",
        body="Enough reports were filed — your comment is no longer visible.",
        sighting_id=sighting_id,
        comment_id=comment_id,
        url=f"/?s={sighting_id}",
    )


def notify_missing_owners(
    *,
    sighting_id: str,
    lat: float,
    lng: float,
    exclude_tokens: frozenset[str] | set[str] | None = None,
    now: datetime | None = None,
    found: bool = False,
) -> set[str]:
    """A cat was spotted (or found): tell owners of active missing reports close by.

    A found cat (someone has it safe) alerts owners up to
    MISSING_LOOKALIKE_RADIUS_KM whatever it looks like: worth checking.

    Owners don't have to set up an area watch or push area for this; posting a
    missing report is enough. Within MISSING_MATCH_RADIUS_KM every sighting
    counts; up to MISSING_LOOKALIKE_RADIUS_KM only ones whose photo looks like
    the missing cat. One alert per owner (a look-alike first, then nearest).
    Returns the device tokens alerted, so generic nearby alerts can skip them.
    """
    from .cat_match import MATCH_STRONG
    from .matching import match_score

    now = now or datetime.now(UTC)
    exclude = set(exclude_tokens or ())
    # Cheap bounding box first (1° lat ~ 111 km), exact distance below.
    dlat = MISSING_LOOKALIKE_RADIUS_KM / 111.0
    dlng = dlat / max(math.cos(math.radians(lat)), 0.01)
    db = _session()
    # owner -> (rank key, distance, similarity, missing post)
    alerted: dict[str, tuple[tuple, float, float | None, Sighting]] = {}
    try:
        spotted = db.get(Sighting, sighting_id)
        candidates = db.scalars(
            select(Sighting).where(
                Sighting.kind == "missing",
                Sighting.status == "active",
                Sighting.id != sighting_id,
                Sighting.created_at >= now - MISSING_MATCH_WINDOW,
                Sighting.lat.between(lat - dlat, lat + dlat),
                Sighting.lng.between(lng - dlng, lng + dlng),
            )
        ).all()
        for missing in candidates:
            owner = missing.creator_token
            if not owner or owner in exclude:
                continue
            dist = _haversine_km(missing.lat, missing.lng, lat, lng)
            if dist > MISSING_LOOKALIKE_RADIUS_KM:
                continue
            score = match_score(db, spotted, missing) if spotted is not None else None
            looks_alike = score is not None and score >= MATCH_STRONG
            if dist > MISSING_MATCH_RADIUS_KM and not (looks_alike or found):
                continue
            rank = (0 if looks_alike else 1, dist)
            if owner not in alerted or rank < alerted[owner][0]:
                alerted[owner] = (rank, dist, score, missing)
        db.commit()  # keep embeddings computed for older posts
        targets = [
            (owner, round(dist, 1), score, missing.id, missing.cat_name)
            for owner, (_rank, dist, score, missing) in alerted.items()
        ]
    finally:
        db.close()

    for owner, dist, score, missing_id, cat_name in targets:
        name = (cat_name or "").strip()
        looks_alike = score is not None and score >= MATCH_STRONG
        if found:
            title = (
                f"A cat that looks like {name or 'your missing cat'} was found"
                if looks_alike
                else f"A cat was found near where {name} went missing"
                if name
                else "A cat was found near your missing cat"
            )
            body = (
                f"{dist} km from your report. Someone has it safe — "
                f"could it be {name or 'your cat'}?"
            )
        elif looks_alike:
            title = f"A cat that looks like {name or 'your missing cat'} was spotted"
            body = (
                f"{dist} km from your report. "
                f"Check the photo — could it be {name or 'your cat'}?"
            )
        else:
            title = f"Cat spotted near where {name} went missing" if name else (
                "Cat spotted near your missing cat"
            )
            body = f"{dist} km from your report. Could it be {name or 'your cat'}?"
        notify_inbox_and_push(
            recipient_token=owner,
            ntype="missing_match",
            title=title,
            body=body,
            sighting_id=sighting_id,
            payload={
                "distance_km": dist,
                "missing_sighting_id": missing_id,
                "cat_name": name or None,
                "similarity": score,
                "looks_alike": looks_alike,
                "found": found,
            },
            url=f"/?s={sighting_id}",
        )
    return set(alerted)


def notify_nearby_sighting(
    *,
    sighting_id: str,
    lat: float,
    lng: float,
    description: str,
    kind: str = "missing",
    exclude_tokens: frozenset[str] | set[str] | None = None,
) -> None:
    """Alert devices about a new nearby sighting of any kind.

    Covers push subscriptions with a nearby-alert area and area watches
    (``exclude_tokens`` — usually the poster — is skipped for area watches).
    A plain sighting first alerts owners of nearby missing reports, who then
    don't also get the generic "cat near you" alert for it.
    """
    owners: set[str] = set()
    if kind in ("sighting", "found"):
        try:
            owners = notify_missing_owners(
                sighting_id=sighting_id,
                lat=lat,
                lng=lng,
                exclude_tokens=exclude_tokens,
                found=kind == "found",
            )
        except Exception:
            logger.exception("notify_missing_owners failed")
    db = _session()
    try:
        subs = db.execute(
            select(PushSubscription).where(
                PushSubscription.alert_radius_km.is_not(None),
                PushSubscription.alert_lat.is_not(None),
                PushSubscription.alert_lng.is_not(None),
            )
        ).scalars().all()

        title, default_body = _NEARBY_COPY.get(
            kind, ("Cat near you", "A cat was reported nearby.")
        )
        desc = (description or "").strip()[:120] or default_body
        ntype = {"missing": "missing_nearby", "found": "found_nearby"}.get(kind, "sighting_nearby")
        nearby_payload = {"kind": kind, "description": (description or "").strip()[:120]}

        note_ids: list[tuple[str, str]] = []
        notified: set[str] = set()
        for sub in subs:
            radius = sub.alert_radius_km or 0
            if radius <= 0 or sub.device_token in owners:
                continue
            dist = _haversine_km(sub.alert_lat, sub.alert_lng, lat, lng)
            if dist > radius:
                continue
            if sub.device_token:
                note = _create_notification(
                    db,
                    recipient_token=sub.device_token,
                    ntype=ntype,
                    sighting_id=sighting_id,
                    payload={
                        "title": title,
                        "body": desc,
                        "distance_km": round(dist, 1),
                        "kind": kind,
                        "description": (description or "").strip()[:120],
                    },
                )
                note_ids.append((sub.device_token, note.id))
                notified.add(sub.device_token)
                push_title, push_body = _localized(
                    ntype, nearby_payload, sub.language, title, desc
                )
                submit_push(sub, title=push_title, body=push_body, url=f"/?s={sighting_id}")

        # Area watches: work without a push subscription (inbox + email), and
        # never double-notify a device already alerted through its push area.
        skip = notified | owners | set(exclude_tokens or ())
        area_pushes: list[str] = []
        for watch in db.scalars(select(Watch).where(Watch.target_type == "area")).all():
            if watch.device_token in skip or not watch.radius_km:
                continue
            dist = _haversine_km(watch.lat, watch.lng, lat, lng)
            if dist > watch.radius_km:
                continue
            skip.add(watch.device_token)
            note = _create_notification(
                db,
                recipient_token=watch.device_token,
                ntype=ntype,
                sighting_id=sighting_id,
                payload={
                    "title": title,
                    "body": desc,
                    "distance_km": round(dist, 1),
                    "kind": kind,
                    "description": (description or "").strip()[:120],
                    "area": watch.label,
                },
            )
            note_ids.append((watch.device_token, note.id))
            area_pushes.append(watch.device_token)

        db.commit()
        for token in area_pushes:
            _dispatch_push(
                token, title, desc, url=f"/?s={sighting_id}", ntype=ntype, payload=nearby_payload
            )
        for token, note_id in note_ids:
            _dispatch_email(
                recipient_token=token,
                ntype=ntype,
                title=title,
                body=desc,
                url=f"/?s={sighting_id}",
                sighting_id=sighting_id,
                notification_id=note_id,
            )
    except Exception:
        db.rollback()
        logger.exception("notify_nearby_sighting failed")
    finally:
        db.close()


def mark_notifications_read(
    db: Session, tokens: frozenset[str] | set[str] | str, ids: list[str] | None
) -> int:
    if isinstance(tokens, str):
        token_set = {tokens}
    else:
        token_set = set(tokens)
    now = datetime.now(UTC)
    stmt = select(Notification).where(
        Notification.recipient_token.in_(token_set),
        Notification.read_at.is_(None),
    )
    if ids:
        stmt = stmt.where(Notification.id.in_(ids))
    rows = db.execute(stmt).scalars().all()
    for row in rows:
        row.read_at = now
    db.commit()
    return len(rows)


def unread_count(db: Session, tokens: frozenset[str] | set[str] | str) -> int:
    if isinstance(tokens, str):
        token_set = {tokens}
    else:
        token_set = set(tokens)
    return int(
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_token.in_(token_set),
                Notification.read_at.is_(None),
            )
        )
        or 0
    )


def send_missing_reminders(now: datetime | None = None) -> int:
    """Nudge owners of long-running missing-cat posts ("still missing?").

    A post qualifies when it is active, and both its last activity
    (created/last seen) and its previous reminder are older than
    ``missing_reminder_days``. Returns the number of reminders sent. Meant to be
    run periodically (see docs/operations.md).
    """
    from .config import get_settings

    now = now or datetime.now(UTC)
    cutoff = now - timedelta(days=get_settings().missing_reminder_days)
    db = _session()
    try:
        rows = db.execute(
            select(Sighting.id, Sighting.creator_token, Sighting.cat_name).where(
                Sighting.kind == "missing",
                Sighting.status == "active",
                Sighting.created_at < cutoff,
                func.coalesce(Sighting.last_seen_at, Sighting.created_at) < cutoff,
                (Sighting.last_reminded_at.is_(None)) | (Sighting.last_reminded_at < cutoff),
            )
        ).all()
        for row in rows:
            db.execute(
                Sighting.__table__.update()
                .where(Sighting.id == row.id)
                .values(last_reminded_at=now)
            )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("send_missing_reminders failed")
        return 0
    finally:
        db.close()

    for row in rows:
        name = f" {row.cat_name}" if row.cat_name else ""
        notify_inbox_and_push(
            recipient_token=row.creator_token,
            ntype="missing_reminder",
            title="Still missing?",
            body=f"Is your cat{name} still missing? Update or close the post.",
            sighting_id=row.id,
            payload={"cat_name": row.cat_name or None},
            url=f"/?s={row.id}",
        )
    return len(rows)


DIGEST_INTERVAL = timedelta(days=6)
DIGEST_WINDOW = timedelta(days=7)
DIGEST_MAX_LISTED = 5


def send_weekly_digest(now: datetime | None = None) -> int:
    """Email opted-in, verified users a summary of new cats in their watched areas.

    Skipped when nothing is new or a digest went out in the last 6 days, so
    running the job more often than weekly is harmless. Returns emails sent.
    """
    now = now or datetime.now(UTC)
    since = now - DIGEST_WINDOW
    sent = 0
    db = _session()
    try:
        users = db.scalars(
            select(User).where(
                User.email_enabled.is_(True),
                User.email_digest.is_(True),
                User.email_verified_at.is_not(None),
                User.blocked_at.is_(None),
            )
        ).all()
        for user in users:
            if user.last_digest_at is not None:
                last = user.last_digest_at
                if last.tzinfo is None:
                    last = last.replace(tzinfo=UTC)
                if now - last < DIGEST_INTERVAL:
                    continue
            tokens = list(
                db.scalars(select(UserDevice.device_token).where(UserDevice.user_id == user.id))
            )
            if not tokens:
                continue
            watches = db.scalars(
                select(Watch).where(Watch.device_token.in_(tokens), Watch.target_type == "area")
            ).all()
            if not watches:
                continue

            recent = db.execute(
                select(
                    Sighting.id,
                    Sighting.public_lat.label("lat"),
                    Sighting.public_lng.label("lng"),
                    Sighting.kind,
                    Sighting.description,
                )
                .where(Sighting.status == "active", Sighting.created_at >= since)
                .order_by(Sighting.created_at.desc())
            ).all()

            lang = user.language
            lines: list[str] = []
            for w in watches:
                near = [
                    r for r in recent if _haversine_km(w.lat, w.lng, r.lat, r.lng) <= w.radius_km
                ]
                if not near:
                    continue
                missing = sum(1 for r in near if r.kind == "missing")
                name = w.label or f"{w.lat:.2f}, {w.lng:.2f}"
                line = f"{name}: {email_chrome(lang, 'digestNew', count=len(near))}"
                if missing:
                    line += f" ({email_chrome(lang, 'digestMissing', count=missing)})"
                lines.append(line)
                for r in near[:DIGEST_MAX_LISTED]:
                    label = (r.description or "").strip() or email_chrome(lang, "digestUntitled")
                    lines.append(f"  - {label[:80]}")
            if not lines:
                continue

            ok = send_notification_email(
                to=user.email,
                name=user.name,
                title=email_chrome(lang, "digestSubject"),
                body="\n".join(lines),
                url="/",
                unsubscribe_token=user.unsubscribe_token,
                category="digest",
                language=lang,
            )
            if ok:
                user.last_digest_at = now
                db.commit()
                sent += 1
    except Exception:
        db.rollback()
        logger.exception("send_weekly_digest failed")
    finally:
        db.close()
    return sent


def notify_cat_sighting(*, cat_id: str, sighting_id: str, exclude_tokens: frozenset[str]) -> None:
    """Followers (incl. caretakers) of a cat profile: a new sighting was added to it."""
    db = _session()
    try:
        cat = db.get(Cat, cat_id)
        if cat is None:
            return
        name = cat.name or ""
        recipients = {
            t
            for t in db.scalars(
                select(Watch.device_token).where(
                    Watch.target_type == "cat", Watch.target_id == cat_id
                )
            ).all()
            if t and t not in exclude_tokens
        }
    finally:
        db.close()
    title = f"New sighting of {name}" if name else "New sighting of a cat you follow"
    for token in recipients:
        notify_inbox_and_push(
            recipient_token=token,
            ntype="cat_sighting",
            title=title,
            body="Open CatMap to see where they were spotted.",
            sighting_id=sighting_id,
            payload={"cat_name": name, "cat_id": cat_id},
            url=f"/?c={cat_id}",
        )


# At most one "someone is helping search" alert per post in this window, so a
# busy search afternoon doesn't buzz the owner for every poster.
SEARCH_HELP_QUIET = timedelta(hours=3)


def notify_search_help(*, sighting_id: str, search_kind: str) -> None:
    """Tell the owner of a missing cat that someone is helping search."""
    db = _session()
    try:
        sighting = db.get(Sighting, sighting_id)
        if sighting is None or not sighting.creator_token:
            return
        recent = db.execute(
            select(Notification.id).where(
                Notification.sighting_id == sighting_id,
                Notification.type == "search_help",
                Notification.created_at >= datetime.now(UTC) - SEARCH_HELP_QUIET,
            )
        ).first()
        if recent is not None:
            return
        name = (sighting.cat_name or "").strip()
        title = (
            f"Someone is helping search for {name}"
            if name
            else "Someone is helping search for your cat"
        )
        body = {
            "searched": "They searched an area near where your cat was last seen.",
            "poster": "They put up a poster.",
            "asked": "They asked the neighbours.",
        }.get(search_kind, "Open CatMap to see the search map.")
        creator = sighting.creator_token
    finally:
        db.close()
    notify_inbox_and_push(
        recipient_token=creator,
        ntype="search_help",
        title=title,
        body=body,
        sighting_id=sighting_id,
        payload={"cat_name": name, "search_kind": search_kind},
        url=f"/?s={sighting_id}",
    )
