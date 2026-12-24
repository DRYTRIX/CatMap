"""Store and compare photo embeddings for posts (see cat_match for the model)."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from . import cat_match
from .models import Photo, Sighting

logger = logging.getLogger("catmap")

# Stored for a photo that was processed but has no usable cat in it, so it
# isn't re-processed on every request.
UNUSABLE = b"\x00"


def _ensure(obj: Sighting | Photo) -> bytes | None:
    """Embedding for one stored photo, computing and caching it if needed."""
    if obj.embedding is None:
        raw = cat_match.embed_bytes(obj.photo)
        obj.embedding = raw or UNUSABLE
    return obj.embedding if obj.embedding != UNUSABLE else None


def post_embeddings(db: Session, sighting: Sighting, *, compute: bool = True) -> list[bytes]:
    """Usable embeddings for every photo of a post (primary first).

    With ``compute`` (and the model available) missing ones are computed and
    stored; the caller commits. Without the model nothing is stored, so posts
    are processed once it becomes available.
    """
    can_compute = compute and cat_match.get_match_status() == "ready"
    out: list[bytes] = []
    for obj in [sighting, *sorted(sighting.photos, key=lambda p: p.position)]:
        if obj.embedding is None and not can_compute:
            continue
        emb = _ensure(obj) if can_compute else (
            obj.embedding if obj.embedding != UNUSABLE else None
        )
        if emb:
            out.append(emb)
    return out


def index_post(sighting_id: str) -> None:
    """Background task: compute embeddings for a new post or new photos."""
    from .database import SessionLocal

    if cat_match.get_match_status() != "ready":
        return
    db = SessionLocal()
    try:
        sighting = db.get(Sighting, sighting_id)
        if sighting is not None:
            post_embeddings(db, sighting)
            db.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Indexing photos for matching failed.")
        db.rollback()
    finally:
        db.close()


def match_score(db: Session, a: Sighting, b: Sighting, *, compute: bool = True) -> float | None:
    """How alike two posts look (best photo pair), or None if unknown."""
    return cat_match.best_similarity(
        post_embeddings(db, a, compute=compute), post_embeddings(db, b, compute=compute)
    )


def scores_for(
    db: Session, target: Sighting, ids: list[str], *, compute_budget: int = 5
) -> dict[str, float | None]:
    """Similarity of ``target`` to each post in ``ids`` (None when unknown).

    Reads stored embeddings with a light query; posts that have none yet are
    computed on the spot, at most ``compute_budget`` per call so a list stays
    fast (the background backfill covers the rest).
    """
    from sqlalchemy import select

    if not ids:
        return {}
    target_embs = post_embeddings(db, target)
    if not target_embs:
        return dict.fromkeys(ids)

    stored: dict[str, list[bytes | None]] = {i: [] for i in ids}
    for sid, emb in db.execute(
        select(Sighting.id, Sighting.embedding).where(Sighting.id.in_(ids))
    ):
        stored[sid].append(emb)
    for sid, emb in db.execute(
        select(Photo.sighting_id, Photo.embedding).where(Photo.sighting_id.in_(ids))
    ):
        stored[sid].append(emb)

    ready = cat_match.get_match_status() == "ready"
    out: dict[str, float | None] = {}
    for sid in ids:
        embs = stored[sid]
        if any(e is None for e in embs) and ready and compute_budget > 0:
            compute_budget -= 1
            post = db.get(Sighting, sid)
            embs = post_embeddings(db, post) if post is not None else []
        usable = [e for e in embs if e and e != UNUSABLE]
        out[sid] = cat_match.best_similarity(target_embs, usable)
    return out


def backfill(db: Session, limit: int = 100) -> int:
    """Compute embeddings for posts that have none yet; returns posts done."""
    from sqlalchemy import or_, select

    if cat_match.get_match_status() != "ready":
        return 0
    pending = db.scalars(
        select(Sighting)
        .outerjoin(Photo, Photo.sighting_id == Sighting.id)
        .where(
            Sighting.status.in_(("active", "found", "pending")),
            or_(Sighting.embedding.is_(None), Photo.embedding.is_(None) & Photo.id.is_not(None)),
        )
        .distinct()
        .order_by(Sighting.created_at.desc())
        .limit(limit)
    ).all()
    for post in pending:
        post_embeddings(db, post)
        db.commit()
    return len(pending)
