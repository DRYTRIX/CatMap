"""Shared search map on missing-cat posts.

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-25

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "search_marks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "sighting_id",
            sa.String(36),
            sa.ForeignKey("sightings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("device_token", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("note", sa.String(140), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_search_marks_sighting_time", "search_marks", ["sighting_id", "created_at"]
    )
    op.create_index("ix_search_marks_device_token", "search_marks", ["device_token"])


def downgrade() -> None:
    op.drop_table("search_marks")
