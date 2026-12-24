"""When the cat was actually seen (or went missing), separate from posting time.

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-24

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "sightings", sa.Column("seen_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("sightings", "seen_at")
