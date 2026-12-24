"""Posts can say when the cat was seen (or went missing), not just when posted."""

from datetime import UTC, datetime, timedelta

from tests.conftest import create_sighting


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat()


def _parse(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def test_seen_at_defaults_to_posting_time(client):
    body = create_sighting(client, "seen-device-01").json()
    assert body["seen_at"] is None


def test_seen_at_is_stored_and_ages_the_sighting(client):
    when = datetime.now(UTC) - timedelta(days=40)
    res = create_sighting(client, "seen-device-02", seen_at=_iso(when))
    assert res.status_code == 201, res.text
    body = res.json()
    assert abs((_parse(body["seen_at"]) - when).total_seconds()) < 1
    # An old sighting starts out as old as it is.
    assert abs((_parse(body["last_seen_at"]) - when).total_seconds()) < 1
    assert body["stale"] is True


def test_seen_at_rejects_future_and_ancient_times(client):
    future = datetime.now(UTC) + timedelta(days=1)
    assert create_sighting(client, "seen-device-03", seen_at=_iso(future)).status_code == 400
    old = datetime.now(UTC) - timedelta(days=400)
    assert create_sighting(client, "seen-device-03", seen_at=_iso(old)).status_code == 400
    assert create_sighting(client, "seen-device-03", seen_at="yesterday").status_code == 400
    # A little clock skew is fine.
    skew = datetime.now(UTC) + timedelta(minutes=2)
    assert create_sighting(client, "seen-device-03", seen_at=_iso(skew)).status_code == 201


def test_seen_at_can_be_edited_and_cleared(client):
    sid = create_sighting(client, "seen-device-04").json()["id"]
    h = {"X-Device-Token": "seen-device-04"}
    when = datetime.now(UTC) - timedelta(hours=5)
    res = client.patch(f"/api/sightings/{sid}", headers=h, data={"seen_at": _iso(when)})
    assert res.status_code == 200, res.text
    assert abs((_parse(res.json()["seen_at"]) - when).total_seconds()) < 1

    # Clearing: a time at or after posting means "when posted" (stored as NULL).
    # (An empty form field reaches FastAPI as "not sent", so it can't clear.)
    posted = res.json()["created_at"]
    res = client.patch(f"/api/sightings/{sid}", headers=h, data={"seen_at": posted})
    assert res.status_code == 200, res.text
    assert res.json()["seen_at"] is None


def test_missing_since_counts_sightings_posted_before_the_report(client):
    # Cat went missing 3 days ago, but the owner only posts today.
    since = datetime.now(UTC) - timedelta(days=3)
    early = create_sighting(
        client, "seen-spotter-01", lat=40.001, seen_at=_iso(since + timedelta(days=1))
    ).json()["id"]
    too_early = create_sighting(
        client, "seen-spotter-02", lat=40.001, seen_at=_iso(since - timedelta(days=1))
    ).json()["id"]
    missing = create_sighting(
        client, "seen-owner-01", kind="missing", cat_name="Luna", seen_at=_iso(since)
    ).json()
    assert missing["seen_at"] is not None

    ids = [d["id"] for d in client.get(f"/api/sightings/{missing['id']}/nearby-since").json()]
    assert early in ids
    assert too_early not in ids


def test_export_includes_seen_at(client):
    when = datetime.now(UTC) - timedelta(days=2)
    create_sighting(client, "seen-device-05", seen_at=_iso(when))
    res = client.get(
        "/api/sightings/export",
        params={"format": "csv", "min_lat": 39, "max_lat": 41, "min_lng": -4, "max_lng": -2},
    )
    assert res.status_code == 200, res.text
    assert "seen_at" in res.text.splitlines()[0]


def test_date_filters_go_by_seen_time(client):
    old = create_sighting(
        client, "seen-device-06", lat=7.0, seen_at=_iso(datetime.now(UTC) - timedelta(days=10))
    ).json()["id"]
    fresh = create_sighting(client, "seen-device-06", lat=7.001).json()["id"]
    bbox = {"min_lat": 6, "max_lat": 8, "min_lng": -4, "max_lng": -2}

    since = _iso(datetime.now(UTC) - timedelta(days=5))
    ids = [d["id"] for d in client.get("/api/sightings", params={**bbox, "since": since}).json()]
    assert fresh in ids and old not in ids

    until = _iso(datetime.now(UTC) - timedelta(days=5))
    ids = [d["id"] for d in client.get("/api/sightings", params={**bbox, "until": until}).json()]
    assert ids == [old]
