"""Caretakers of community cats and their shared care log (accounts only)."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import no_cache
from ..identity import Identity, optional_identity, require_user
from ..models import CareLogEntry, Cat, CatCaretaker, Watch
from ..ratelimit import limiter
from ..schemas import CareEntryOut, CareOut

router = APIRouter(prefix="/cats", tags=["care"])
settings = get_settings()

CARE_KINDS = ("fed", "vet", "neutered", "vaccinated", "medicine", "note")
MAX_NOTE = 280
LOG_LIMIT = 50


def _get_cat(db: Session, cat_id: str) -> Cat:
    cat = db.get(Cat, cat_id)
    if cat is None:
        raise HTTPException(status_code=404, detail="Cat profile not found.")
    return cat


def _caretaker(db: Session, cat_id: str, user_id: str | None) -> CatCaretaker | None:
    if not user_id:
        return None
    return db.execute(
        select(CatCaretaker).where(CatCaretaker.cat_id == cat_id, CatCaretaker.user_id == user_id)
    ).scalar_one_or_none()


def _entry(e: CareLogEntry, user_id: str | None) -> dict:
    return {
        "id": e.id,
        "kind": e.kind,
        "note": e.note,
        "created_at": e.created_at,
        "by_me": bool(user_id) and e.user_id == user_id,
    }


def _care(db: Session, cat_id: str, user_id: str | None) -> dict:
    count = db.execute(
        select(func.count(CatCaretaker.id)).where(CatCaretaker.cat_id == cat_id)
    ).scalar_one()
    rows = db.execute(
        select(CareLogEntry)
        .where(CareLogEntry.cat_id == cat_id)
        .order_by(CareLogEntry.created_at.desc())
        .limit(LOG_LIMIT)
    ).scalars().all()
    last_fed = db.execute(
        select(func.max(CareLogEntry.created_at)).where(
            CareLogEntry.cat_id == cat_id, CareLogEntry.kind == "fed"
        )
    ).scalar()
    return {
        "caretakers_count": count,
        "is_caretaker": _caretaker(db, cat_id, user_id) is not None,
        "last_fed_at": last_fed,
        "log": [_entry(e, user_id) for e in rows],
    }


@router.get("/{cat_id}/care", response_model=CareOut, dependencies=[Depends(no_cache)])
def get_care(
    cat_id: str,
    ident: Identity | None = Depends(optional_identity),
    db: Session = Depends(get_db),
) -> dict:
    """Who looks after this cat and the shared care log. Public to read."""
    _get_cat(db, cat_id)
    return _care(db, cat_id, ident.user_id if ident else None)


@router.post("/{cat_id}/care", response_model=CareOut)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def become_caretaker(
    request: Request,
    cat_id: str,
    ident: Identity = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict:
    """Say you look after this cat; you also follow it for alerts."""
    _get_cat(db, cat_id)
    if _caretaker(db, cat_id, ident.user_id) is None:
        db.add(CatCaretaker(cat_id=cat_id, user_id=ident.user_id))
        followed = db.execute(
            select(Watch.id).where(
                Watch.device_token.in_(ident.tokens),
                Watch.target_type == "cat",
                Watch.target_id == cat_id,
            )
        ).first()
        if followed is None:
            db.add(Watch(device_token=ident.device_token, target_type="cat", target_id=cat_id))
        try:
            db.commit()
        except IntegrityError:  # a double tap: already a caretaker
            db.rollback()
    return _care(db, cat_id, ident.user_id)


@router.delete("/{cat_id}/care", response_model=CareOut)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def stop_caretaking(
    request: Request,
    cat_id: str,
    ident: Identity = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict:
    """Stop being a caretaker. Your log entries stay; you keep following the cat."""
    _get_cat(db, cat_id)
    row = _caretaker(db, cat_id, ident.user_id)
    if row is not None:
        db.delete(row)
        db.commit()
    return _care(db, cat_id, ident.user_id)


@router.post("/{cat_id}/care/log", response_model=CareEntryOut, status_code=201)
@limiter.shared_limit(settings.rate_limit_comment, scope="comment")
def add_care_entry(
    request: Request,
    cat_id: str,
    kind: str = Form(...),
    note: str = Form(""),
    ident: Identity = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict:
    """Log care for a cat you look after."""
    _get_cat(db, cat_id)
    if _caretaker(db, cat_id, ident.user_id) is None:
        raise HTTPException(status_code=403, detail="Only caretakers can add to the care log.")
    if kind not in CARE_KINDS:
        raise HTTPException(status_code=422, detail="Unknown kind of care.")
    text = (note or "").strip()
    if kind == "note" and not text:
        raise HTTPException(status_code=422, detail="Write a note.")
    if len(text) > MAX_NOTE:
        raise HTTPException(status_code=422, detail=f"Keep it under {MAX_NOTE} characters.")
    entry = CareLogEntry(
        cat_id=cat_id,
        user_id=ident.user_id,
        kind=kind,
        note=text or None,
        created_at=datetime.now(UTC),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _entry(entry, ident.user_id)


@router.delete("/{cat_id}/care/log/{entry_id}", status_code=204)
@limiter.shared_limit(settings.rate_limit_mutate, scope="mutate")
def delete_care_entry(
    request: Request,
    cat_id: str,
    entry_id: str,
    ident: Identity = Depends(require_user),
    db: Session = Depends(get_db),
) -> None:
    """Remove one of your own care log entries."""
    entry = db.get(CareLogEntry, entry_id)
    if entry is None or entry.cat_id != cat_id:
        raise HTTPException(status_code=404, detail="Entry not found.")
    if entry.user_id != ident.user_id:
        raise HTTPException(status_code=403, detail="Not your entry.")
    db.delete(entry)
    db.commit()
