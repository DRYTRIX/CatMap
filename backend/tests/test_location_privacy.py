"""Public positions: only the poster (and moderators) see the real spot of a post."""

import csv
import io
import math
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.config import get_settings
from app.location_privacy import blur_point
from tests.conftest import create_sighting

REAL = (51.2194, 4.4025)
POSTER = "privacy-poster-01"
OTHER = {"X-Device-Token": "privacy-other-001"}
RADIUS = 250


def _meters(a, b) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(
        (lng2 - lng1) / 2
    ) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def _assert_blurred(lat, lng):
    d = _meters(REAL, (lat, lng))
    assert RADIUS / 3 - 2 <= d <= RADIUS + 2, d


@pytest.fixture
def blur(monkeypatch):
    monkeypatch.setattr(get_settings(), "location_blur_meters", RADIUS)


def _post(client, **extra) -> str:
    res = create_sighting(client, POSTER, lat=REAL[0], lng=REAL[1], **extra)
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _box(around, deg):
    return {
        "min_lat": around[0] - deg,
        "max_lat": around[0] + deg,
        "min_lng": around[1] - deg,
        "max_lng": around[1] + deg,
    }


def test_blur_point_stays_in_the_ring():
    for _ in range(500):
        d = _meters(REAL, blur_point(*REAL, radius_m=RADIUS))
        assert RADIUS / 3 - 2 <= d <= RADIUS + 2
    assert blur_point(*REAL, radius_m=0) == REAL


def test_poster_sees_the_real_spot_everyone_else_the_public_one(client, blur):
    sid = _post(client)
    mine = client.get(f"/api/sightings/{sid}", headers={"X-Device-Token": POSTER}).json()
    assert (mine["lat"], mine["lng"]) == REAL

    public = client.get(f"/api/sightings/{sid}", headers=OTHER).json()
    _assert_blurred(public["lat"], public["lng"])
    # The public spot is drawn once: asking again gives the same answer.
    again = client.get(f"/api/sightings/{sid}").json()
    assert (again["lat"], again["lng"]) == (public["lat"], public["lng"])

    dots = client.get("/api/sightings", params=_box(REAL, 0.05)).json()
    assert [(d["lat"], d["lng"]) for d in dots] == [(public["lat"], public["lng"])]

    clusters = client.get("/api/sightings/clusters", params={**_box(REAL, 0.05), "zoom": 3}).json()
    assert len(clusters) == 1
    for key in ("lat", "min_lat", "max_lat"):
        assert clusters[0][key] == pytest.approx(public["lat"])
    for key in ("lng", "min_lng", "max_lng"):
        assert clusters[0][key] == pytest.approx(public["lng"])

    recent = client.get("/api/sightings/recent").json()
    assert (recent[0]["lat"], recent[0]["lng"]) == (public["lat"], public["lng"])


def test_a_tiny_box_around_the_real_spot_finds_nothing(client, blur):
    _post(client)
    # 10 m around the real spot: the public spot is at least ~83 m away.
    assert client.get("/api/sightings", params=_box(REAL, 0.0001)).json() == []
    clusters = client.get(
        "/api/sightings/clusters", params={**_box(REAL, 0.0001), "zoom": 18}
    ).json()
    assert clusters == []


def test_exports_use_the_public_spot(client, blur):
    _post(client)
    geo = client.get("/api/sightings/export", params=_box(REAL, 0.05)).json()
    lng, lat = geo["features"][0]["geometry"]["coordinates"]
    _assert_blurred(lat, lng)

    res = client.get("/api/sightings/export", params={**_box(REAL, 0.05), "format": "csv"})
    row = next(csv.DictReader(io.StringIO(res.text)))
    _assert_blurred(float(row["lat"]), float(row["lng"]))


def test_moving_a_post_draws_a_new_public_spot_and_other_edits_keep_it(client, blur):
    sid = _post(client)
    first = client.get(f"/api/sightings/{sid}").json()

    headers = {"X-Device-Token": POSTER}
    res = client.patch(f"/api/sightings/{sid}", headers=headers, data={"description": "tabby"})
    assert res.status_code == 200, res.text
    kept = client.get(f"/api/sightings/{sid}").json()
    assert (kept["lat"], kept["lng"]) == (first["lat"], first["lng"])

    moved = (REAL[0] + 0.01, REAL[1])
    res = client.patch(
        f"/api/sightings/{sid}", headers=headers, data={"lat": moved[0], "lng": moved[1]}
    )
    assert res.status_code == 200, res.text
    assert (res.json()["lat"], res.json()["lng"]) == moved  # the poster's own view
    now = client.get(f"/api/sightings/{sid}").json()
    d = _meters(moved, (now["lat"], now["lng"]))
    assert RADIUS / 3 - 2 <= d <= RADIUS + 2


def test_tip_locations_are_blurred_for_everyone_but_their_author(client, blur):
    sid = _post(client, kind="missing", cat_name="Luna")
    author = {"X-Device-Token": "privacy-tipper-01"}
    res = client.post(
        f"/api/sightings/{sid}/comments",
        headers=author,
        data={"text": "Saw her by the bakery", "lat": REAL[0], "lng": REAL[1]},
    )
    assert res.status_code in (200, 201), res.text
    assert (res.json()["lat"], res.json()["lng"]) == REAL

    public = client.get(f"/api/sightings/{sid}/comments", headers=OTHER).json()
    _assert_blurred(public[0]["lat"], public[0]["lng"])
    own = client.get(f"/api/sightings/{sid}/comments", headers=author).json()
    assert (own[0]["lat"], own[0]["lng"]) == REAL


def test_turned_off_shows_the_real_spot(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "location_blur_meters", 0)
    sid = _post(client)
    public = client.get(f"/api/sightings/{sid}", headers=OTHER).json()
    assert (public["lat"], public["lng"]) == REAL


def test_migration_fills_public_spots_for_existing_posts(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCATION_BLUR_METERS", str(RADIUS))
    url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "0029")

    engine = create_engine(url)
    required = [
        c
        for c in inspect(engine).get_columns("sightings")
        if not c["nullable"] and c.get("default") is None and c["name"] not in ("lat", "lng")
    ]
    values = {"lat": REAL[0], "lng": REAL[1]}
    for c in required:
        kind = str(c["type"]).upper()
        if c["name"] == "id":
            values["id"] = "old-post"
        elif "BLOB" in kind or "BINARY" in kind:
            values[c["name"]] = b"x"
        elif "INT" in kind or "FLOAT" in kind or "REAL" in kind or "BOOL" in kind:
            values[c["name"]] = 0
        elif "DATE" in kind or "TIME" in kind:
            values[c["name"]] = "2026-12-01 10:00:00"
        else:
            values[c["name"]] = "x"
    cols = ", ".join(values)
    params = ", ".join(f":{k}" for k in values)
    with engine.begin() as conn:
        conn.execute(text(f"INSERT INTO sightings ({cols}) VALUES ({params})"), values)
    engine.dispose()

    command.upgrade(cfg, "head")
    engine = create_engine(url)
    with engine.connect() as conn:
        lat, lng = conn.execute(
            text("SELECT public_lat, public_lng FROM sightings WHERE id = 'old-post'")
        ).one()
    engine.dispose()
    _assert_blurred(lat, lng)
