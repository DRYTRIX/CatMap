"""Caretakers for cat profiles and a shared care log.

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-24

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cat_caretakers",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("cat_id", sa.String(36), sa.ForeignKey("cats.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("cat_id", "user_id", name="uq_caretaker_once"),
    )
    op.create_index("ix_cat_caretakers_cat_id", "cat_caretakers", ["cat_id"])
    op.create_index("ix_cat_caretakers_user_id", "cat_caretakers", ["user_id"])
    op.create_table(
        "care_log",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("cat_id", sa.String(36), sa.ForeignKey("cats.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("note", sa.String(280), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_care_log_cat_time", "care_log", ["cat_id", "created_at"])
    op.create_index("ix_care_log_user_id", "care_log", ["user_id"])


def downgrade() -> None:
    op.drop_table("care_log")
    op.drop_table("cat_caretakers")
