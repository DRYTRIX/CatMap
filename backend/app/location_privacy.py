"""Public positions: protect cats (and the people posting) from being found to the metre.

Every post and every comment with a location gets a second, *public* position: the real
spot moved a random distance (between a third of ``LOCATION_BLUR_METERS`` and the full
radius, 250 m by default) in a random direction. The map, lists, exports, town pages,
cat profiles and nearby alerts only ever use the public position; the real one is kept
for the poster (``is_mine``), moderators, and the missing-cat matching that runs on the
server.

The offset is drawn once, when the post is created or its location is edited, and
stored. Drawing it again on every request would let someone average many responses back
to the real spot.
"""

from __future__ import annotations

import math
import secrets

from sqlalchemy import event, inspect

from .config import get_settings

_rng = secrets.SystemRandom()
_METERS_PER_DEGREE = 111_320.0


def blur_point(lat: float, lng: float, radius_m: float | None = None) -> tuple[float, float]:
    """Return a random point between radius/3 and radius metres from (lat, lng)."""
    radius = get_settings().location_blur_meters if radius_m is None else radius_m
    if radius <= 0:
        return lat, lng
    inner = 1 / 3
    # Uniform over the ring's area, not bunched at the inner edge.
    distance = math.sqrt(_rng.uniform(inner * inner, 1.0)) * radius
    bearing = _rng.uniform(0.0, 2 * math.pi)
    dlat = distance * math.cos(bearing) / _METERS_PER_DEGREE
    dlng = (
        distance
        * math.sin(bearing)
        / (_METERS_PER_DEGREE * max(math.cos(math.radians(lat)), 0.01))
    )
    out_lat = max(-90.0, min(90.0, lat + dlat))
    out_lng = ((lng + dlng + 180.0) % 360.0) - 180.0
    return round(out_lat, 5), round(out_lng, 5)


def _location_changed(target) -> bool:
    state = inspect(target)
    return state.attrs.lat.history.has_changes() or state.attrs.lng.history.has_changes()


def _set_public(target) -> None:
    if target.lat is None or target.lng is None:
        target.public_lat = None
        target.public_lng = None
    else:
        target.public_lat, target.public_lng = blur_point(target.lat, target.lng)


def register(*models) -> None:
    """Keep ``public_lat``/``public_lng`` in step with ``lat``/``lng`` on these models."""
    for model in models:

        @event.listens_for(model, "before_insert")
        def _on_insert(_mapper, _conn, target):
            if target.public_lat is None or _location_changed(target):
                _set_public(target)

        @event.listens_for(model, "before_update")
        def _on_update(_mapper, _conn, target):
            if _location_changed(target):
                _set_public(target)


def shown_position(obj, *, is_mine: bool = False) -> tuple[float | None, float | None]:
    """The position to show: the real one to its poster, the public one to everyone else."""
    if is_mine:
        return obj.lat, obj.lng
    return obj.public_lat, obj.public_lng
