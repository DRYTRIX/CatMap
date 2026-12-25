"""'I found a cat' posts: contact the finder, alert owners, count reunions."""

import json

from tests.conftest import create_sighting

OWNER = "found-owner-01"
FINDER = "found-finder-1"


def _h(token):
    return {"X-Device-Token": token}


def _notes(client, token):
    return client.get("/api/notifications", headers=_h(token)).json()


def _found(client, token=FINDER, lat=40.0, lng=-3.0, **kw):
    res = create_sighting(
        client, token, lat=lat, lng=lng, kind="found",
        contact="finder@example.com", contact_public="true", **kw,
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_found_post_carries_contact_and_tag_name(client):
    post = _found(client, cat_name="Tigger")
    assert post["kind"] == "found"
    detail = client.get(f"/api/sightings/{post['id']}").json()
    assert detail["contact"] == "finder@example.com" and detail["cat_name"] == "Tigger"


def test_found_cat_alerts_owners_further_away_than_a_sighting(client):
    create_sighting(client, OWNER, lat=40.0, lng=-3.0, kind="missing", cat_name="Luna")
    # ~6 km: a plain sighting is too far without a photo match...
    create_sighting(client, "found-spot-001", lat=40.055, lng=-3.0)
    assert _notes(client, OWNER) == []
    # ...but a found cat (someone has it safe) is worth checking.
    found = _found(client, lat=40.055, lng=-3.0)["id"]
    notes = _notes(client, OWNER)
    assert [n["type"] for n in notes] == ["missing_match"]
    payload = json.loads(notes[0]["payload_json"])
    assert payload["found"] is True and notes[0]["sighting_id"] == found
    assert "found" in payload["title"] and "Luna" in payload["title"]


def test_found_nearby_type_for_area_watchers(client):
    client.post(
        "/api/watches/areas", headers=_h("found-watch-01"),
        data={"lat": "40.0", "lng": "-3.0", "radius_km": "2", "label": "Home"},
    )
    _found(client, lat=40.001, lng=-3.0)
    assert [n["type"] for n in _notes(client, "found-watch-01")] == ["found_nearby"]


def test_missing_post_lists_found_cats_within_ten_km(client):
    missing = create_sighting(
        client, OWNER, lat=40.0, lng=-3.0, kind="missing", cat_name="Luna"
    ).json()["id"]
    found = _found(client, lat=40.055, lng=-3.0)["id"]
    near = client.get(f"/api/sightings/{missing}/nearby-since").json()
    assert [d["id"] for d in near] == [found]


def test_finder_can_close_with_owner_found_and_it_counts_as_reunion(client):
    post = _found(client)["id"]
    message = client.post(
        f"/api/sightings/{post}/message", headers=_h("found-owner-02"), data={"text": "That's my cat!"}
    )
    assert message.status_code == 200
    bad = client.post(f"/api/sightings/{post}/found", headers=_h(FINDER), data={"outcome": "deceased"})
    assert bad.status_code == 400
    # Older clients send the missing-cat default; it means the owner was found.
    res = client.post(f"/api/sightings/{post}/found", headers=_h(FINDER), data={"outcome": "returned_home"})
    assert res.json()["found_outcome"] == "owner_found"
    assert client.get("/api/stats").json()["reunited"] == 1

    shelter = _found(client, token="found-finder-2")["id"]
    client.post(f"/api/sightings/{shelter}/found", headers=_h("found-finder-2"), data={"outcome": "shelter"})
    assert client.get("/api/stats").json()["reunited"] == 1  # a shelter isn't a reunion
