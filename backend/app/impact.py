"""A signed-in user's contribution to CatMap, and the badges it earns."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .models import (
    CareLogEntry,
    Cat,
    CatCaretaker,
    Comment,
    Confirmation,
    SearchMark,
    Sighting,
)
from .routers.stats import _reunited

VISIBLE = ("active", "found", "gone")

# (badge id, stat it counts, how many it takes), in display order.
BADGES: list[tuple[str, str, int]] = [
    ("first_sighting", "spotted", 1),
    ("spotter", "spotted", 10),
    ("scout", "spotted", 50),
    ("confirmer", "confirmations", 10),
    ("tipster", "tips", 5),
    ("search_party", "search_marks", 5),
    ("namer", "cats_named", 1),
    ("caretaker", "caring_for", 1),
    ("devoted", "care_entries", 30),
    ("reunion_helper", "reunions_helped", 1),
    ("hero", "reunions_helped", 5),
]


def _count(db: Session, stmt) -> int:
    return int(db.execute(stmt).scalar() or 0)


def compute_impact(db: Session, *, tokens: frozenset[str], user_id: str) -> dict:
    mine = Sighting.creator_token.in_(tokens)
    visible = Sighting.status.in_(VISIBLE)

    # Missing cats that came home after this person helped: a visible tip or a
    # confirmation on someone else's post that ended well.
    tipped = select(Comment.sighting_id).where(
        Comment.device_token.in_(tokens), Comment.status == "visible"
    )
    confirmed = select(Confirmation.sighting_id).where(Confirmation.device_token.in_(tokens))
    searched = select(SearchMark.sighting_id).where(SearchMark.device_token.in_(tokens))
    reunions_helped = _count(
        db,
        select(func.count(Sighting.id)).where(
            *_reunited(),
            ~mine,
            or_(
                Sighting.id.in_(tipped),
                Sighting.id.in_(confirmed),
                Sighting.id.in_(searched),
            ),
        ),
    )

    stats = {
        "spotted": _count(
            db, select(func.count(Sighting.id)).where(mine, visible, Sighting.kind != "missing")
        ),
        "confirmations": _count(
            db,
            select(func.count(Confirmation.id)).where(Confirmation.device_token.in_(tokens)),
        ),
        "tips": _count(
            db,
            select(func.count(Comment.id)).where(
                Comment.device_token.in_(tokens), Comment.status == "visible"
            ),
        ),
        "search_marks": _count(
            db,
            select(func.count(SearchMark.id)).where(SearchMark.device_token.in_(tokens)),
        ),
        "cats_named": _count(
            db,
            select(func.count(Cat.id)).where(Cat.creator_token.in_(tokens), Cat.name.is_not(None)),
        ),
        "caring_for": _count(
            db, select(func.count(CatCaretaker.id)).where(CatCaretaker.user_id == user_id)
        ),
        "care_entries": _count(
            db, select(func.count(CareLogEntry.id)).where(CareLogEntry.user_id == user_id)
        ),
        "hearts_received": _count(
            db, select(func.coalesce(func.sum(Sighting.hearts_count), 0)).where(mine, visible)
        ),
        "reunions_helped": reunions_helped,
    }
    badges = [
        {
            "id": badge_id,
            "earned": stats[stat] >= target,
            "progress": min(stats[stat], target),
            "target": target,
        }
        for badge_id, stat, target in BADGES
    ]
    return {"stats": stats, "badges": badges}
