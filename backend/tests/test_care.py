"""Caretakers, the care log, the cat_sighting alert and "your impact"."""

from tests.conftest import create_sighting


def _signup(client, device, email):
    res = client.post(
        "/api/auth/signup",
        data={"email": email, "password": "password123"},
        headers={"X-Device-Token": device},
    )
    assert res.status_code == 201, res.text
    return {"X-Device-Token": device, "Authorization": f"Bearer {res.json()['session_token']}"}


def _cat(client, device, name="Tiger"):
    sid = create_sighting(client, device).json()["id"]
    res = client.post(
        "/api/cats", headers={"X-Device-Token": device}, data={"sighting_ids": sid, "name": name}
    )
    return res.json()["id"]


def test_caretaking_needs_an_account(client):
    cat = _cat(client, "care-owner-001")
    res = client.post(f"/api/cats/{cat}/care", headers={"X-Device-Token": "care-anon-0001"})
    assert res.status_code == 401
    public = client.get(f"/api/cats/{cat}/care").json()
    assert public == {"caretakers_count": 0, "is_caretaker": False, "last_fed_at": None, "log": []}


def test_caretaker_logs_care_and_follows_the_cat(client):
    cat = _cat(client, "care-owner-002")
    me = _signup(client, "care-dev-0002", "carer2@example.com")

    care = client.post(f"/api/cats/{cat}/care", headers=me).json()
    assert care["caretakers_count"] == 1 and care["is_caretaker"] is True
    # Twice is fine, still one caretaker.
    assert client.post(f"/api/cats/{cat}/care", headers=me).json()["caretakers_count"] == 1
    watches = client.get("/api/watches", headers=me).json()
    assert any(w["target_type"] == "cat" and w["target_id"] == cat for w in watches)

    fed = client.post(f"/api/cats/{cat}/care/log", headers=me, data={"kind": "fed"})
    assert fed.status_code == 201 and fed.json()["by_me"] is True
    client.post(
        f"/api/cats/{cat}/care/log", headers=me, data={"kind": "vet", "note": "Ear tipped, healthy"}
    )
    assert client.post(f"/api/cats/{cat}/care/log", headers=me, data={"kind": "note"}).status_code == 422
    assert client.post(f"/api/cats/{cat}/care/log", headers=me, data={"kind": "party"}).status_code == 422

    public = client.get(f"/api/cats/{cat}/care").json()
    assert [e["kind"] for e in public["log"]] == ["vet", "fed"]
    assert public["log"][0]["note"] == "Ear tipped, healthy"
    assert public["last_fed_at"] is not None
    assert not any(e["by_me"] for e in public["log"])  # anonymous reader

    # Only the author removes an entry; others can't write at all.
    other = _signup(client, "care-dev-0003", "other3@example.com")
    entry = fed.json()["id"]
    assert client.delete(f"/api/cats/{cat}/care/log/{entry}", headers=other).status_code == 403
    assert client.post(f"/api/cats/{cat}/care/log", headers=other, data={"kind": "fed"}).status_code == 403
    assert client.delete(f"/api/cats/{cat}/care/log/{entry}", headers=me).status_code == 204

    stopped = client.delete(f"/api/cats/{cat}/care", headers=me).json()
    assert stopped["caretakers_count"] == 0 and len(stopped["log"]) == 1


def test_followers_hear_about_new_sightings_of_a_cat(client):
    owner = "care-owner-004"
    cat = _cat(client, owner, name="Mochi")
    me = _signup(client, "care-dev-0004", "carer4@example.com")
    client.post(f"/api/cats/{cat}/care", headers=me)

    sid = create_sighting(client, owner).json()["id"]
    res = client.post(
        f"/api/cats/{cat}/link", headers={"X-Device-Token": owner}, data={"sighting_id": sid}
    )
    assert res.status_code == 200
    inbox = client.get("/api/notifications", headers=me).json()
    items = inbox["items"] if isinstance(inbox, dict) else inbox
    note = next(n for n in items if n["type"] == "cat_sighting")
    assert note["sighting_id"] == sid
    # The owner who linked it is not alerted about their own post.
    owner_inbox = client.get("/api/notifications", headers={"X-Device-Token": owner}).json()
    owner_items = owner_inbox["items"] if isinstance(owner_inbox, dict) else owner_inbox
    assert not any(n["type"] == "cat_sighting" for n in owner_items)


def test_impact_counts_and_badges(client):
    me = _signup(client, "impact-dev-01", "impact@example.com")
    assert client.get("/api/auth/impact", headers={"X-Device-Token": "impact-dev-01"}).status_code == 401

    create_sighting(client, "impact-dev-01")
    cat = _cat(client, "impact-dev-01", name="Pip")
    client.post(f"/api/cats/{cat}/care", headers=me)
    client.post(f"/api/cats/{cat}/care/log", headers=me, data={"kind": "fed"})

    # A tip on someone's missing cat that later came home.
    missing = create_sighting(client, "impact-owner-1", kind="missing", cat_name="Luna").json()["id"]
    client.post(f"/api/sightings/{missing}/comments", headers=me, data={"text": "Saw her by the bakery"})
    client.post(
        f"/api/sightings/{missing}/found",
        headers={"X-Device-Token": "impact-owner-1"},
        data={"outcome": "returned_home"},
    )

    data = client.get("/api/auth/impact", headers=me).json()
    s = data["stats"]
    assert s["spotted"] == 2  # the sighting plus the one behind the cat profile
    assert s["tips"] == 1 and s["cats_named"] == 1
    assert s["caring_for"] == 1 and s["care_entries"] == 1
    assert s["reunions_helped"] == 1
    earned = {b["id"] for b in data["badges"] if b["earned"]}
    assert {"first_sighting", "namer", "caretaker", "reunion_helper", "tipster"} - earned == {"tipster"}
    spotter = next(b for b in data["badges"] if b["id"] == "spotter")
    assert spotter == {"id": "spotter", "earned": False, "progress": 2, "target": 10}


def test_export_and_delete_cover_care(client):
    cat = _cat(client, "care-owner-005")
    me = _signup(client, "care-dev-0005", "carer5@example.com")
    client.post(f"/api/cats/{cat}/care", headers=me)
    client.post(f"/api/cats/{cat}/care/log", headers=me, data={"kind": "fed", "note": "tuna"})
    data = client.get("/api/auth/export", headers=me).json()
    assert data["caring_for"][0]["cat_id"] == cat
    assert data["care_log"][0]["note"] == "tuna"

    client.request("DELETE", "/api/auth/account", headers=me, data={"delete_content": "true"})
    care = client.get(f"/api/cats/{cat}/care").json()
    assert care["caretakers_count"] == 0 and care["log"] == []


def test_merging_profiles_keeps_caretakers_and_log(client):
    owner = "care-owner-006"
    keep = _cat(client, owner, name="Ginger")
    drop = _cat(client, owner, name="")
    me = _signup(client, "care-dev-0006", "carer6@example.com")
    for cat in (keep, drop):
        client.post(f"/api/cats/{cat}/care", headers=me)
    client.post(f"/api/cats/{drop}/care/log", headers=me, data={"kind": "vaccinated"})

    res = client.post(
        f"/api/cats/{keep}/merge-suggestions",
        headers={"X-Device-Token": owner},
        data={"from_cat_id": drop},
    )
    assert res.json()["merged"] is True
    care = client.get(f"/api/cats/{keep}/care", headers=me).json()
    assert care["caretakers_count"] == 1 and care["is_caretaker"] is True
    assert [e["kind"] for e in care["log"]] == ["vaccinated"]
