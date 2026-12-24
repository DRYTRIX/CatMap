"""Photo matching between sightings and missing-cat reports."""

import io
import json

import numpy as np
import pytest
from PIL import Image

import app.cat_match as cat_match
import app.database as db
from app.matching import UNUSABLE
from app.models import Sighting

ORANGE = (230, 130, 40)
BLACK = (25, 25, 30)
OWNER = "match-owner-0001"


def _fake_embed(image_bytes: bytes) -> bytes | None:
    """Stand-in for the model: the photo's average colour, centred."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = np.asarray(img.convert("RGB"), dtype=np.float32).reshape(-1, 3).mean(0) / 255
    vec = np.concatenate([rgb - 0.5, [0.05]])
    return cat_match.pack(vec / np.linalg.norm(vec))


@pytest.fixture
def matching(monkeypatch):
    monkeypatch.setattr(cat_match, "get_match_status", lambda: "ready")
    monkeypatch.setattr(cat_match, "embed_bytes", _fake_embed)


def _photo(color):
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), color).save(buf, "JPEG")
    return buf.getvalue()


def _post(client, token, color, lat, lng=-3.0, **extra):
    res = client.post(
        "/api/sightings",
        headers={"X-Device-Token": token},
        files={"image": ("cat.jpg", _photo(color), "image/jpeg")},
        data={"lat": str(lat), "lng": str(lng), "description": "cat", **extra},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _missing(client, color=ORANGE, lat=40.0, token=OWNER, name="Luna"):
    return _post(client, token, color, lat, kind="missing", cat_name=name)


def _alerts(client, token=OWNER):
    notes = client.get("/api/notifications", headers={"X-Device-Token": token}).json()
    return [json.loads(n["payload_json"]) for n in notes if n["type"] == "missing_match"]


KM = 1 / 111.0  # degrees latitude per km


def test_similarity_helpers():
    a = cat_match.pack(np.array([1.0, 0.0], dtype=np.float32))
    b = cat_match.pack(np.array([0.6, 0.8], dtype=np.float32))
    assert cat_match.similarity(a, a) == 1.0
    assert cat_match.similarity(a, b) == pytest.approx(0.6, abs=1e-3)
    assert cat_match.similarity(a, None) is None
    assert cat_match.similarity(a, UNUSABLE) is None
    assert cat_match.best_similarity([a], [b, a]) == 1.0
    assert cat_match.best_similarity([], [a]) is None


def test_matching_is_off_without_the_model(client):
    # Tests run with CAT_MATCH_ENABLED=false: nothing is computed or stored.
    assert cat_match.get_match_status() == "disabled"
    sid = _post(client, "plain-device-001", ORANGE, 40.0)
    session = db.SessionLocal()
    assert session.get(Sighting, sid).embedding is None
    session.close()
    assert client.get("/healthz").json()["cat_matching"] == "disabled"


def test_lookalike_alerts_the_owner_from_further_away(client, matching):
    _missing(client)
    _post(client, "spotter-far-orng", ORANGE, 40.0 + 7 * KM)  # 7 km, looks alike
    _post(client, "spotter-far-blck", BLACK, 40.0 + 7 * KM)  # 7 km, different cat
    alerts = _alerts(client)
    assert len(alerts) == 1
    assert alerts[0]["looks_alike"] is True and alerts[0]["distance_km"] == 7.0
    assert alerts[0]["similarity"] > cat_match.MATCH_STRONG


def test_nearby_sightings_still_alert_without_a_photo_match(client, matching):
    _missing(client)
    _post(client, "spotter-near-blk", BLACK, 40.0 + 1 * KM)
    (alert,) = _alerts(client)
    assert alert["looks_alike"] is False and alert["distance_km"] == 1.0


def test_nearby_since_ranks_by_look(client, matching):
    missing_id = _missing(client)
    alike = _post(client, "spotter-list-orn", ORANGE, 40.0 + 1 * KM)
    other = _post(client, "spotter-list-blk", BLACK, 40.0 + 1.5 * KM)
    rows = {r["id"]: r for r in client.get(f"/api/sightings/{missing_id}/nearby-since").json()}
    assert rows[alike]["looks_alike"] is True
    assert rows[other]["looks_alike"] is False
    assert rows[alike]["similarity"] > rows[other]["similarity"]


def test_a_sighting_suggests_missing_cats_it_looks_like(client, matching):
    luna = _missing(client, ORANGE, lat=40.0, name="Luna")
    _missing(client, BLACK, lat=40.0 + 0.5 * KM, token="match-owner-0002", name="Shadow")
    spotted = _post(client, "spotter-sugg-orn", ORANGE, 40.0 + 4 * KM)

    matches = client.get(f"/api/sightings/{spotted}/missing-matches").json()
    assert [m["id"] for m in matches] == [luna]
    assert matches[0]["cat_name"] == "Luna" and matches[0]["looks_alike"] is True
    assert matches[0]["distance_km"] == 4.0

    # Only sightings get suggestions.
    assert client.get(f"/api/sightings/{luna}/missing-matches").status_code == 404


def test_no_suggestion_for_a_cat_seen_before_it_went_missing(client, matching):
    from datetime import UTC, datetime, timedelta

    spotted = _post(
        client, "spotter-early-or", ORANGE, 40.0 + 1 * KM,
        seen_at=(datetime.now(UTC) - timedelta(days=10)).isoformat(),
    )
    _missing(client, ORANGE)
    assert client.get(f"/api/sightings/{spotted}/missing-matches").json() == []


def test_unusable_photos_are_remembered(client, monkeypatch):
    calls = []
    monkeypatch.setattr(cat_match, "get_match_status", lambda: "ready")
    monkeypatch.setattr(cat_match, "embed_bytes", lambda b: calls.append(1))  # always None
    sid = _post(client, "blurry-device-01", ORANGE, 41.0)
    assert len(calls) == 1
    session = db.SessionLocal()
    assert session.get(Sighting, sid).embedding == UNUSABLE
    session.close()


def test_backfill_job_indexes_older_posts(client, monkeypatch):
    sid = _post(client, "old-post-device1", ORANGE, 42.0)  # matching off: not indexed
    monkeypatch.setattr(cat_match, "get_match_status", lambda: "ready")
    monkeypatch.setattr(cat_match, "embed_bytes", _fake_embed)
    res = client.post("/api/admin/jobs/index-photos", headers={"X-Admin-Token": "test-admin"})
    assert res.status_code == 200, res.text
    assert res.json()["indexed"] >= 1
    session = db.SessionLocal()
    assert cat_match.unpack(session.get(Sighting, sid).embedding) is not None
    session.close()
    again = client.post("/api/admin/jobs/index-photos", headers={"X-Admin-Token": "test-admin"})
    assert again.json()["indexed"] == 0


def test_nearby_since_includes_far_lookalikes_only(client, matching):
    missing_id = _missing(client)
    far_alike = _post(client, "spotter-far-ali1", ORANGE, 40.0 + 7 * KM)
    _post(client, "spotter-far-oth1", BLACK, 40.0 + 7 * KM)
    ids = [r["id"] for r in client.get(f"/api/sightings/{missing_id}/nearby-since").json()]
    assert ids == [far_alike]
