"""Public positions: blur every post and comment location on the public map.

Adds public_lat/public_lng to sightings and comments and fills them for existing rows
with a random offset (see app/location_privacy.py). Each existing row gets its own
offset, drawn once here.

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-28

"""

import math
import os
import secrets
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0030"
down_revision: str | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_rng = secrets.SystemRandom()


def _blur(lat: float, lng: float, radius: float) -> tuple[float, float]:
    # Same formula as app/location_privacy.blur_point, kept here so the migration
    # doesn't change if the app code does.
    if radius <= 0:
        return lat, lng
    distance = math.sqrt(_rng.uniform(1 / 9, 1.0)) * radius
    bearing = _rng.uniform(0.0, 2 * math.pi)
    dlat = distance * math.cos(bearing) / 111_320.0
    dlng = distance * math.sin(bearing) / (111_320.0 * max(math.cos(math.radians(lat)), 0.01))
    return (
        round(max(-90.0, min(90.0, lat + dlat)), 5),
        round(((lng + dlng + 180.0) % 360.0) - 180.0, 5),
    )


def _backfill(table: str, radius: float) -> None:
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(f"SELECT id, lat, lng FROM {table} WHERE lat IS NOT NULL AND lng IS NOT NULL")
    ).all()
    for row in rows:
        plat, plng = _blur(row.lat, row.lng, radius)
        conn.execute(
            sa.text(f"UPDATE {table} SET public_lat = :plat, public_lng = :plng WHERE id = :id"),
            {"plat": plat, "plng": plng, "id": row.id},
        )


def upgrade() -> None:
    radius = float(os.environ.get("LOCATION_BLUR_METERS", "250") or 0)

    op.add_column("sightings", sa.Column("public_lat", sa.Float(), nullable=True))
    op.add_column("sightings", sa.Column("public_lng", sa.Float(), nullable=True))
    op.add_column("comments", sa.Column("public_lat", sa.Float(), nullable=True))
    op.add_column("comments", sa.Column("public_lng", sa.Float(), nullable=True))

    _backfill("sightings", radius)
    _backfill("comments", radius)

    with op.batch_alter_table("sightings") as batch:
        batch.alter_column("public_lat", existing_type=sa.Float(), nullable=False)
        batch.alter_column("public_lng", existing_type=sa.Float(), nullable=False)
    op.create_index("ix_sightings_public_lat", "sightings", ["public_lat"])
    op.create_index("ix_sightings_public_lng", "sightings", ["public_lng"])


def downgrade() -> None:
    op.drop_index("ix_sightings_public_lng", table_name="sightings")
    op.drop_index("ix_sightings_public_lat", table_name="sightings")
    with op.batch_alter_table("comments") as batch:
        batch.drop_column("public_lng")
        batch.drop_column("public_lat")
    with op.batch_alter_table("sightings") as batch:
        batch.drop_column("public_lng")
        batch.drop_column("public_lat")
