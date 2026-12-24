"""Appearance embeddings per photo, for matching sightings to missing cats.

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-24

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sightings", sa.Column("embedding", sa.LargeBinary(), nullable=True))
    op.add_column("photos", sa.Column("embedding", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column("photos", "embedding")
    op.drop_column("sightings", "embedding")
