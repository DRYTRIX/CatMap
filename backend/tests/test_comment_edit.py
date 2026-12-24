"""Authors can fix the text of their own comments."""

from tests.conftest import create_sighting

AUTHOR = "comment-author-01"
OTHER = "comment-other-001"


def _h(token):
    return {"X-Device-Token": token}


def _setup(client):
    sid = create_sighting(client, "comment-owner-001").json()["id"]
    res = client.post(f"/api/sightings/{sid}/comments", headers=_h(AUTHOR), data={"text": "Seen at the bakkery"})
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["edited_at"] is None
    return sid, body["id"]


def test_author_can_edit_comment(client):
    sid, cid = _setup(client)
    res = client.patch(
        f"/api/sightings/{sid}/comments/{cid}", headers=_h(AUTHOR), data={"text": " Seen at the bakery "}
    )
    assert res.status_code == 200, res.text
    assert res.json()["text"] == "Seen at the bakery"
    assert res.json()["edited_at"] is not None
    listed = client.get(f"/api/sightings/{sid}/comments").json()
    assert listed[0]["text"] == "Seen at the bakery" and listed[0]["edited_at"]


def test_unchanged_text_is_not_marked_edited(client):
    sid, cid = _setup(client)
    res = client.patch(
        f"/api/sightings/{sid}/comments/{cid}", headers=_h(AUTHOR), data={"text": "Seen at the bakkery"}
    )
    assert res.json()["edited_at"] is None


def test_only_the_author_can_edit(client):
    sid, cid = _setup(client)
    url = f"/api/sightings/{sid}/comments/{cid}"
    assert client.patch(url, headers=_h(OTHER), data={"text": "spam"}).status_code == 403
    # Not even the post owner, who may only delete.
    assert client.patch(url, headers=_h("comment-owner-001"), data={"text": "x"}).status_code == 403


def test_edit_validates_text(client):
    sid, cid = _setup(client)
    url = f"/api/sightings/{sid}/comments/{cid}"
    assert client.patch(url, headers=_h(AUTHOR), data={"text": "   "}).status_code == 400
    assert client.patch(url, headers=_h(AUTHOR), data={"text": "x" * 501}).status_code == 400
    assert (
        client.patch(f"/api/sightings/{sid}/comments/nope", headers=_h(AUTHOR), data={"text": "a"}).status_code
        == 404
    )
