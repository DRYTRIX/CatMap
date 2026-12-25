"""Town of each post, for the public area pages.

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-24

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sightings", sa.Column("place_name", sa.String(100), nullable=True))
    op.add_column("sightings", sa.Column("place_country", sa.String(2), nullable=True))
    op.add_column("sightings", sa.Column("place_slug", sa.String(120), nullable=True))
    op.add_column(
        "sightings", sa.Column("place_checked_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index("ix_sightings_place_slug", "sightings", ["place_slug"])


def downgrade() -> None:
    op.drop_index("ix_sightings_place_slug", table_name="sightings")
    for col in ("place_checked_at", "place_slug", "place_country", "place_name"):
        op.drop_column("sightings", col)
