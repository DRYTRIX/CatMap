"""The shared search map on missing-cat posts."""

import json

from tests.conftest import create_sighting
from tests.test_care import _signup

OWNER = {"X-Device-Token": "search-owner-01"}
HELPER = {"X-Device-Token": "search-helper-1"}


def _missing(client, owner=OWNER, **kw):
    return create_sighting(
        client, owner["X-Device-Token"], lat=51.03, lng=4.48, kind="missing", cat_name="Luna", **kw
    ).json()["id"]


def _mark(client, sid, headers=HELPER, **data):
    data = {"kind": "searched", "lat": 51.031, "lng": 4.481, **data}
    return client.post(f"/api/sightings/{sid}/search", headers=headers, data=data)


def _inbox(client, headers):
    res = client.get("/api/notifications", headers=headers).json()
    return res["items"] if isinstance(res, dict) else res


def test_helpers_mark_the_search_and_the_owner_hears_once(client):
    sid = _missing(client)
    assert client.get(f"/api/sightings/{sid}/search").json() == {
        "marks": [],
        "counts": {"searched": 0, "poster": 0, "asked": 0},
        "helpers": 0,
        "last_at": None,
        "can_add": True,
        "can_moderate": False,
    }

    res = _mark(client, sid, note="Checked the sheds on Kerkstraat")
    assert res.status_code == 201, res.text
    _mark(client, sid, kind="poster", lat=51.029)
    _mark(client, sid, headers={"X-Device-Token": "search-helper-2"}, kind="asked")

    data = client.get(f"/api/sightings/{sid}/search", headers=HELPER).json()
    assert data["counts"] == {"searched": 1, "poster": 1, "asked": 1}
    assert data["helpers"] == 2
    assert [m["is_mine"] for m in data["marks"]] == [False, True, True]
    assert data["marks"][2]["note"] == "Checked the sheds on Kerkstraat"
    assert "device_token" not in data["marks"][0]

    # One alert for a busy afternoon, not three.
    notes = [n for n in _inbox(client, OWNER) if n["type"] == "search_help"]
    assert len(notes) == 1 and notes[0]["sighting_id"] == sid
    payload = json.loads(notes[0]["payload_json"])
    assert payload["cat_name"] == "Luna" and payload["search_kind"] == "searched"


def test_owner_marks_do_not_notify_and_bad_input_is_refused(client):
    sid = _missing(client, owner={"X-Device-Token": "search-owner-02"})
    owner = {"X-Device-Token": "search-owner-02"}
    assert _mark(client, sid, headers=owner).status_code == 201
    assert not any(n["type"] == "search_help" for n in _inbox(client, owner))

    assert _mark(client, sid, kind="party").status_code == 422
    assert _mark(client, sid, lat=51.2).status_code == 422  # ~19 km away
    assert _mark(client, sid, note="x" * 141).status_code == 422

    sighting = create_sighting(client, "search-spotter1").json()["id"]
    assert _mark(client, sighting).status_code == 404  # only missing posts
    assert client.get(f"/api/sightings/{sighting}/search").status_code == 404


def test_delete_rules_and_closed_posts(client):
    sid = _missing(client, owner={"X-Device-Token": "search-owner-03"})
    owner = {"X-Device-Token": "search-owner-03"}
    mine = _mark(client, sid).json()["marks"][0]["id"]
    other = _mark(client, sid, headers={"X-Device-Token": "search-helper-3"}).json()["marks"][0]["id"]

    assert client.delete(f"/api/sightings/{sid}/search/{other}", headers=HELPER).status_code == 403
    assert client.delete(f"/api/sightings/{sid}/search/{mine}", headers=HELPER).status_code == 200
    # The owner can tidy any mark on their post.
    res = client.delete(f"/api/sightings/{sid}/search/{other}", headers=owner)
    assert res.status_code == 200 and res.json()["can_moderate"] is True
    assert res.json()["marks"] == []

    _mark(client, sid)
    client.post(f"/api/sightings/{sid}/found", headers=owner, data={"outcome": "returned_home"})
    data = client.get(f"/api/sightings/{sid}/search").json()
    assert data["can_add"] is False and data["helpers"] == 1  # history stays readable
    assert _mark(client, sid).status_code == 409

    client.delete(f"/api/sightings/{sid}", headers=owner)
    assert client.get(f"/api/sightings/{sid}/search").status_code == 404


def test_search_counts_toward_impact_export_and_delete(client):
    me = _signup(client, "search-dev-001", "searcher@example.com")
    sid = _missing(client, owner={"X-Device-Token": "search-owner-04"})
    for kind in ("searched", "poster", "asked", "poster", "searched"):
        _mark(client, sid, headers=me, kind=kind)
    client.post(
        f"/api/sightings/{sid}/found",
        headers={"X-Device-Token": "search-owner-04"},
        data={"outcome": "returned_home"},
    )

    impact = client.get("/api/auth/impact", headers=me).json()
    assert impact["stats"]["search_marks"] == 5
    assert impact["stats"]["reunions_helped"] == 1
    assert {"search_party", "reunion_helper"} <= {b["id"] for b in impact["badges"] if b["earned"]}

    export = client.get("/api/auth/export", headers=me).json()
    assert len(export["search_marks"]) == 5 and export["search_marks"][0]["sighting_id"] == sid

    client.request("DELETE", "/api/auth/account", headers=me, data={"delete_content": "true"})
    assert client.get(f"/api/sightings/{sid}/search").json()["helpers"] == 0
