"""Owners of a missing cat hear about sightings near their report automatically."""

import json
from datetime import UTC, datetime, timedelta

import app.database as db
from app.models import Sighting
from tests.conftest import create_sighting

OWNER = "owner-missing-01"


def _h(token):
    return {"X-Device-Token": token}


def _notes(client, token):
    return client.get("/api/notifications", headers=_h(token)).json()


def _missing(client, token=OWNER, lat=40.0, lng=-3.0, name="Luna"):
    res = create_sighting(client, token, lat=lat, lng=lng, kind="missing", cat_name=name)
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_owner_alerted_about_sighting_near_missing_report(client):
    missing_id = _missing(client)
    spotted = create_sighting(client, "spotter-0001", lat=40.01, lng=-3.0).json()["id"]

    notes = _notes(client, OWNER)
    assert [n["type"] for n in notes] == ["missing_match"]
    note = notes[0]
    assert note["sighting_id"] == spotted
    payload = json.loads(note["payload_json"])
    assert payload["missing_sighting_id"] == missing_id
    assert payload["cat_name"] == "Luna"
    assert 1.0 <= payload["distance_km"] <= 1.2
    assert "Luna" in payload["title"]


def test_far_away_or_own_sightings_do_not_alert(client):
    _missing(client)
    create_sighting(client, "spotter-0002", lat=40.1, lng=-3.0)  # ~11 km away
    create_sighting(client, OWNER, lat=40.0, lng=-3.0)  # the owner's own post
    assert _notes(client, OWNER) == []


def test_resolved_or_stale_reports_do_not_alert(client):
    found_id = _missing(client, token="owner-found-01")
    stale_id = _missing(client, token="owner-stale-01")
    session = db.SessionLocal()
    session.get(Sighting, found_id).status = "found"
    session.get(Sighting, stale_id).created_at = datetime.now(UTC) - timedelta(days=200)
    session.commit()
    session.close()

    create_sighting(client, "spotter-0003", lat=40.0, lng=-3.0)
    assert _notes(client, "owner-found-01") == []
    assert _notes(client, "owner-stale-01") == []


def test_owner_gets_one_alert_not_the_generic_nearby_one_too(client):
    # Two reports by the same owner and an area watch of theirs around both.
    _missing(client, name="Luna")
    _missing(client, lat=40.02, name="Milo")
    client.post(
        "/api/watches/areas",
        headers=_h(OWNER),
        data={"lat": "40.0", "lng": "-3.0", "radius_km": "5", "label": "Home"},
    )
    create_sighting(client, "spotter-0004", lat=40.019, lng=-3.0)

    notes = _notes(client, OWNER)
    assert [n["type"] for n in notes] == ["missing_match"]
    assert json.loads(notes[0]["payload_json"])["cat_name"] == "Milo"  # the nearer one


def test_new_missing_report_does_not_trigger_owner_alerts(client):
    _missing(client)
    _missing(client, token="other-owner-01", lat=40.001)
    assert [n["type"] for n in _notes(client, OWNER)] == []


def test_nearby_since_lists_sightings_after_the_cat_went_missing(client):
    before = create_sighting(client, "early-spotter", lat=40.001, lng=-3.0).json()["id"]
    session = db.SessionLocal()
    session.get(Sighting, before).created_at = datetime.now(UTC) - timedelta(days=2)
    session.commit()
    session.close()

    missing_id = _missing(client)
    near = create_sighting(client, "spotter-0005", lat=40.009, lng=-3.0).json()["id"]
    nearer = create_sighting(client, "spotter-0006", lat=40.002, lng=-3.0).json()["id"]
    create_sighting(client, "spotter-0007", lat=40.2, lng=-3.0)  # ~22 km: out
    _missing(client, token="other-owner-02", lat=40.001)  # another missing post: out

    res = client.get(f"/api/sightings/{missing_id}/nearby-since")
    assert res.status_code == 200
    body = res.json()
    assert [d["id"] for d in body] == [nearer, near]  # newest first, before excluded
    assert body[0]["distance_km"] == 0.2 and body[1]["distance_km"] == 1.0

    plain = client.get(f"/api/sightings/{near}/nearby-since")
    assert plain.status_code == 404  # only for missing reports
